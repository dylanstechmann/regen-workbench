#!/usr/bin/env python3
"""Colab GPU Wave 2 runner (Stage C): Short explicit-solvent OpenMM CUDA MD pose stability check.

Runs control-balanced explicit-solvent short MD (default 5.0 ns, TIP3P + 0.15 M NaCl,
AMBER ff14SB + OpenFF 2.1.0) on active controls, matched MCL-1 inactive controls,
an exploratory candidate, and a cross-target HSP90 positive control using the
verified poses produced in Stage A/B.

Epistemic boundary: 5 ns MD checks only local steric/electrostatic pose relaxation
and gross pocket retention (in_silico_or_synthetic_only); it never establishes
experimental dG_bind, k_off, IC50/Ki/Kd, efficacy, or clinical/anti-aging benefit.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
MAX_TAR_MEMBERS = 512
MAX_TAR_TOTAL_BYTES = 256 * 1024 * 1024
MAX_TAR_MEMBER_BYTES = 32 * 1024 * 1024


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
    print(f"[{ts}] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_valid_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _safe_extract_tar(
    archive: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_total_bytes: int = MAX_TAR_TOTAL_BYTES,
    max_member_bytes: int = MAX_TAR_MEMBER_BYTES,
) -> list[Path]:
    dest_root = dest_dir.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    seen_members = 0
    total_bytes = 0
    with tarfile.open(archive, "r:*") as tf:
        for member in tf:
            seen_members += 1
            if seen_members > max_members:
                raise ValueError(f"Tar archive exceeds member cap ({max_members})")
            raw_name = member.name
            if not raw_name or "\x00" in raw_name or ":" in raw_name or "\\" in raw_name:
                raise ValueError(f"Unsafe tar member name: {raw_name!r}")
            rel = Path(raw_name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(f"Unsafe tar path traversal member: {raw_name!r}")
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"Refusing non-regular tar member (link/device): {raw_name!r}")
            target = (dest_root / rel).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise ValueError(f"Tar member escapes destination root: {raw_name!r}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported tar member type: {raw_name!r}")
            if member.size < 0 or member.size > max_member_bytes:
                raise ValueError(f"Tar member exceeds size limit ({max_member_bytes}): {raw_name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(member)
            if src is None:
                raise ValueError(f"Could not read tar member: {raw_name!r}")
            member_written = 0
            with src, target.open("wb") as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    member_written += len(chunk)
                    total_bytes += len(chunk)
                    if member_written > max_member_bytes:
                        raise ValueError(f"Streamed member exceeded byte limit: {raw_name!r}")
                    if total_bytes > max_total_bytes:
                        raise ValueError(f"Archive exceeded total extracted byte limit ({max_total_bytes})")
                    dst.write(chunk)
            extracted.append(target)
    return extracted


def _resolve_verified_pose_inputs(
    manifest: dict[str, Any],
    docking_summary: dict[str, Any],
    docking_bundle_dir: Path,
) -> list[dict[str, Any]]:
    """Resolve and SHA-256-verify receptor PDB + pose SDF for each MD panel entry."""
    redock_by_id = {r["id"]: r for r in (docking_summary.get("native_redock") or [])}
    cross_by_rec = docking_summary.get("bclxl_cross_docking") or {}
    resolved: list[dict[str, Any]] = []
    root = docking_bundle_dir.resolve()

    for entry in manifest.get("md_rescore_panel") or []:
        rec_tid = entry["receptor_target_id"]
        cid = entry["compound_id"]
        src_kind = entry["pose_source"]
        if src_kind == "native_redock":
            record = redock_by_id.get(rec_tid)
        elif src_kind == "cross_dock":
            rec_rows = {r["compound_id"]: r for r in (cross_by_rec.get(rec_tid) or [])}
            record = rec_rows.get(cid)
        else:
            raise ValueError(f"Unsupported pose_source {src_kind!r} for MD entry {entry['id']}")

        if not record or record.get("status") != "ok":
            raise ValueError(f"Docking record unavailable/failed for MD entry {entry['id']}")

        rec_rel = record.get("receptor_pdb_rel")
        pose_rel = record.get("pose_sdf_rel")
        pose_sha = record.get("pose_sdf_sha256")
        rec_sha = (
            (redock_by_id.get(rec_tid) or {}).get("preparation", {}).get("receptor_pdb_sha256")
        )
        if not rec_rel or not pose_rel or not _is_valid_hex64(pose_sha) or not _is_valid_hex64(rec_sha):
            raise ValueError(f"Missing path or 64-hex SHA-256 in docking summary for {entry['id']}")

        rec_path = (root / rec_rel).resolve()
        pose_path = (root / pose_rel).resolve()
        for path, expected, label in ((rec_path, rec_sha, "receptor_pdb"), (pose_path, pose_sha, "pose_sdf")):
            if root not in path.parents or not path.is_file() or path.is_symlink():
                raise FileNotFoundError(f"Missing verified {label} at {path} for {entry['id']}")
            actual = sha256_file(path)
            if actual != expected:
                raise ValueError(f"SHA-256 mismatch for {label} ({entry['id']}): expected {expected}, got {actual}")

        resolved.append({
            **entry,
            "receptor_pdb": rec_path,
            "receptor_pdb_sha256": rec_sha,
            "pose_sdf": pose_path,
            "pose_sdf_sha256": pose_sha,
            "pose_mode_index": int(record.get("top_pose_index", 0)),
            "docking_vina_kcal_mol": record.get("vina_affinity_kcal_mol"),
            "docking_cnn_score": record.get("cnn_score"),
            "docking_cnn_affinity": record.get("cnn_affinity"),
        })
    return resolved


def _kabsch_rmsd(coords_ref, coords_mob) -> float:
    """Superpose receptor backbone via Kabsch SVD and return RMSD (Angstrom)."""
    import numpy as np

    p = np.asarray(coords_mob, dtype=np.float64)
    q = np.asarray(coords_ref, dtype=np.float64)
    if p.shape != q.shape or p.ndim != 2 or p.shape[1] != 3 or p.shape[0] < 3:
        raise ValueError("Invalid coordinates for Kabsch superposition")
    p_c = p - p.mean(axis=0)
    q_c = q - q.mean(axis=0)
    cov = p_c.T @ q_c
    u, _s, vt = np.linalg.svd(cov)
    d = np.linalg.det(vt.T @ u.T)
    rot = vt.T @ np.diag([1.0, 1.0, -1.0 if d < 0 else 1.0]) @ u.T
    aligned = p_c @ rot.T
    diff = aligned - q_c
    return float(np.sqrt(np.mean(np.sum(diff * diff, axis=1))))


def _aligned_ligand_rmsd_and_contacts(
    rec_ref, rec_cur, lig_ref, lig_cur, pocket_ref, pocket_cur, cutoff_angstrom: float
) -> tuple[float, float, float]:
    """Align on receptor C-alpha atoms; return (rec_ca_rmsd, lig_heavy_rmsd, contact_retention)."""
    import numpy as np

    p = np.asarray(rec_cur, dtype=np.float64)
    q = np.asarray(rec_ref, dtype=np.float64)
    p_mean = p.mean(axis=0)
    q_mean = q.mean(axis=0)
    cov = (p - p_mean).T @ (q - q_mean)
    u, _s, vt = np.linalg.svd(cov)
    d = np.linalg.det(vt.T @ u.T)
    rot = vt.T @ np.diag([1.0, 1.0, -1.0 if d < 0 else 1.0]) @ u.T

    rec_aligned = (p - p_mean) @ rot.T + q_mean
    rec_rmsd = float(np.sqrt(np.mean(np.sum((rec_aligned - q) ** 2, axis=1))))

    lig_p = np.asarray(lig_cur, dtype=np.float64)
    lig_q = np.asarray(lig_ref, dtype=np.float64)
    lig_aligned = (lig_p - p_mean) @ rot.T + q_mean
    lig_rmsd = float(np.sqrt(np.mean(np.sum((lig_aligned - lig_q) ** 2, axis=1))))

    # Native pocket contact retention (heavy-atom pairs <= cutoff_angstrom)
    pk_q = np.asarray(pocket_ref, dtype=np.float64)
    pk_p = np.asarray(pocket_cur, dtype=np.float64)
    d0 = np.linalg.norm(lig_q[:, None, :] - pk_q[None, :, :], axis=2)
    native_mask = d0 <= cutoff_angstrom
    n_native = int(native_mask.sum())
    if n_native == 0:
        retention = 0.0
    else:
        dt = np.linalg.norm(lig_p[:, None, :] - pk_p[None, :, :], axis=2)
        retained = int((native_mask & (dt <= cutoff_angstrom)).sum())
        retention = float(retained / n_native)
    return rec_rmsd, lig_rmsd, retention


def _ensure_openmm_deps() -> dict[str, str]:
    """Verify OpenMM + OpenFF + PDBFixer + RDKit are installed (install via conda/pip if absent)."""
    missing = []
    for mod in ("openmm", "openmmforcefields", "openff.toolkit", "pdbfixer", "rdkit", "numpy"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        log(f"Installing MD dependencies (missing: {', '.join(missing)})")
        if shutil.which("mamba") or shutil.which("conda"):
            mgr = shutil.which("mamba") or shutil.which("conda")
            subprocess.run(
                [mgr, "install", "-y", "-q", "-c", "conda-forge",
                 "openmm", "openmmforcefields", "openff-toolkit", "pdbfixer", "rdkit"],
                check=True,
                timeout=900,
            )
        else:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--quiet",
                 "openmm", "openmmforcefields", "openff-toolkit", "pdbfixer", "rdkit==2026.3.6"],
                check=True,
                timeout=900,
            )
    import openmm
    import openff.toolkit
    from rdkit import rdBase
    return {
        "python_version": sys.version.split()[0],
        "openmm_version": openmm.__version__,
        "openff_toolkit_version": openff.toolkit.__version__,
        "rdkit_version": rdBase.rdkitVersion,
    }


def _run_single_md(
    entry: dict[str, Any],
    md_params: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Run explicit-solvent OpenMM CUDA MD for one receptor-ligand complex."""
    import numpy as np
    import openmm
    from openmm import Platform, app, unit
    from openff.toolkit.topology import Molecule
    from openmmforcefields.generators import SMIRNOFFTemplateGenerator
    from pdbfixer import PDBFixer
    from rdkit import Chem

    t0 = time.monotonic()
    cid = entry["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = int(md_params.get("seed", 42))
    prod_ns = float(md_params.get("production_ns", 5.0))
    nvt_ps = float(md_params.get("equilibration_nvt_ps", 100.0))
    npt_ps = float(md_params.get("equilibration_npt_ps", 200.0))
    report_ps = float(md_params.get("report_interval_ps", 100.0))
    dt_fs = float(md_params.get("timestep_fs", 2.0))
    temp_k = float(md_params.get("temperature_kelvin", 300.0))
    press_bar = float(md_params.get("pressure_bar", 1.0))
    ionic_m = float(md_params.get("ionic_strength_molar", 0.15))
    pad_nm = float(md_params.get("padding_nm", 1.0))
    cutoff_a = float(md_params.get("contact_cutoff_angstrom", 4.5))
    stable_thresh = float(md_params.get("stability_rmsd_threshold_angstrom", 3.0))

    # 1. Prepare receptor via PDBFixer (fill missing heavy atoms/hydrogens at pH 7.4)
    fixer = PDBFixer(filename=str(entry["receptor_pdb"]))
    fixer.findMissingResidues()
    fixer.missingResidues = {}  # Do not fabricate long unmodeled terminal loops
    fixer.findMissingAtoms()
    fixer.addMissingAtoms()
    fixer.addMissingHydrogens(7.4)

    # 2. Load selected docked ligand pose with explicit hydrogens
    suppl = Chem.SDMolSupplier(str(entry["pose_sdf"]), removeHs=False, sanitize=True)
    mode_idx = int(entry["pose_mode_index"])
    rd_mol = suppl[mode_idx]
    if rd_mol is None:
        raise ValueError(f"Could not read mode {mode_idx} from {entry['pose_sdf'].name}")
    rd_mol_h = Chem.AddHs(rd_mol, addCoords=True)
    off_mol = Molecule.from_rdkit(rd_mol_h, allow_undefined_stereo=True)
    off_mol.assign_partial_charges(partial_charge_method="gasteiger")

    # 3. Combine receptor + ligand and solvate in TIP3P + 0.15 M NaCl
    ff = app.ForceField(
        md_params.get("protein_forcefield", "amber14-all.xml"),
        md_params.get("water_forcefield", "amber14/tip3p.xml"),
    )
    smirnoff = SMIRNOFFTemplateGenerator(
        molecules=[off_mol],
        forcefield=md_params.get("ligand_forcefield", "openff-2.1.0"),
    )
    ff.registerTemplateGenerator(smirnoff.generator)

    modeller = app.Modeller(fixer.topology, fixer.positions)
    lig_top = off_mol.to_topology().to_openmm()
    lig_pos = off_mol.conformers[0].to_openmm()
    modeller.add(lig_top, lig_pos)
    modeller.addSolvent(
        ff,
        model=md_params.get("water_model", "tip3p"),
        padding=pad_nm * unit.nanometers,
        ionicStrength=ionic_m * unit.molar,
        neutralize=True,
    )

    system = ff.createSystem(
        modeller.topology,
        nonbondedMethod=app.PME,
        nonbondedCutoff=1.0 * unit.nanometers,
        constraints=app.HBonds,
        hydrogenMass=1.5 * unit.amu,
    )
    integrator = openmm.LangevinMiddleIntegrator(
        temp_k * unit.kelvin,
        1.0 / unit.picosecond,
        dt_fs * unit.femtoseconds,
    )
    integrator.setRandomNumberSeed(seed)

    try:
        platform = Platform.getPlatformByName("CUDA")
        properties = {"Precision": "mixed"}
    except Exception:
        platform = Platform.getPlatformByName("CPU")
        properties = {}

    sim = app.Simulation(modeller.topology, system, integrator, platform, properties)
    sim.context.setPositions(modeller.positions)
    sim.minimizeEnergy(maxIterations=1000)

    # Identify atom index groups (receptor C-alpha, receptor heavy atoms, ligand heavy atoms)
    rec_ca_idx: list[int] = []
    rec_heavy_idx: list[int] = []
    lig_heavy_idx: list[int] = []
    n_protein_atoms = sum(1 for _ in fixer.topology.atoms())
    n_lig_atoms = sum(1 for _ in lig_top.atoms())
    for atom in modeller.topology.atoms():
        elem = atom.element.symbol if atom.element is not None else ""
        if atom.index < n_protein_atoms:
            if atom.name == "CA":
                rec_ca_idx.append(atom.index)
            if elem != "H":
                rec_heavy_idx.append(atom.index)
        elif atom.index < n_protein_atoms + n_lig_atoms:
            if elem != "H":
                lig_heavy_idx.append(atom.index)

    # NVT equilibration
    sim.context.setVelocitiesToTemperature(temp_k * unit.kelvin, seed)
    sim.step(int(round(nvt_ps * 1000.0 / dt_fs)))

    # NPT equilibration
    barostat = openmm.MonteCarloBarostat(press_bar * unit.bar, temp_k * unit.kelvin, 25)
    barostat.setRandomNumberSeed(seed)
    system.addForce(barostat)
    sim.context.reinitialize(preserveState=True)
    sim.step(int(round(npt_ps * 1000.0 / dt_fs)))

    # Reference coordinates at production t=0
    state0 = sim.context.getState(getPositions=True, getEnergy=True)
    pos0_a = np.asarray(state0.getPositions(asNumpy=True).value_in_unit(unit.angstroms), dtype=np.float64)
    rec_ca_ref = pos0_a[rec_ca_idx]
    lig_ref = pos0_a[lig_heavy_idx]
    # Pocket atoms within 8 A of ligand at t=0
    d_init = np.linalg.norm(lig_ref[:, None, :] - pos0_a[rec_heavy_idx][None, :, :], axis=2)
    pocket_local = np.where(np.any(d_init <= 8.0, axis=0))[0]
    pocket_idx = [rec_heavy_idx[i] for i in pocket_local]
    pocket_ref = pos0_a[pocket_idx]

    steps_per_report = max(1, int(round(report_ps * 1000.0 / dt_fs)))
    n_reports = max(1, int(round(prod_ns * 1000.0 / report_ps)))
    series: list[dict[str, float]] = []

    for rep_i in range(1, n_reports + 1):
        sim.step(steps_per_report)
        st = sim.context.getState(getPositions=True, getEnergy=True)
        pe_kj = float(st.getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole))
        if not math.isfinite(pe_kj):
            raise RuntimeError(f"Non-finite potential energy at frame {rep_i}")
        pos_a = np.asarray(st.getPositions(asNumpy=True).value_in_unit(unit.angstroms), dtype=np.float64)
        rec_rmsd, lig_rmsd, contact_ret = _aligned_ligand_rmsd_and_contacts(
            rec_ca_ref, pos_a[rec_ca_idx], lig_ref, pos_a[lig_heavy_idx], pocket_ref, pos_a[pocket_idx], cutoff_a
        )
        series.append({
            "time_ns": round(rep_i * report_ps / 1000.0, 3),
            "receptor_ca_rmsd_angstrom": round(rec_rmsd, 4),
            "ligand_heavy_rmsd_angstrom": round(lig_rmsd, 4),
            "contact_retention_fraction": round(contact_ret, 4),
            "potential_energy_kj_mol": round(pe_kj, 2),
        })

    ts_csv = out_dir / f"{cid}_timeseries.csv"
    with ts_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(series[0].keys()))
        writer.writeheader()
        writer.writerows(series)

    # Summarize last 40% of trajectory (e.g., last 2 ns of 5 ns)
    tail_start = max(0, int(len(series) * 0.6))
    tail = series[tail_start:]
    lig_rmsds = [r["ligand_heavy_rmsd_angstrom"] for r in tail]
    rec_rmsds = [r["receptor_ca_rmsd_angstrom"] for r in tail]
    contacts = [r["contact_retention_fraction"] for r in tail]
    med_lig = round(float(np.median(lig_rmsds)), 4)
    max_lig = round(float(max(r["ligand_heavy_rmsd_angstrom"] for r in series)), 4)
    med_rec = round(float(np.median(rec_rmsds)), 4)
    med_contact = round(float(np.median(contacts)), 4)

    return {
        "status": "ok",
        "platform": platform.getName(),
        "elapsed_seconds": round(time.monotonic() - t0, 2),
        "production_ns": prod_ns,
        "frames_recorded": len(series),
        "timeseries_csv_rel": f"timeseries/{ts_csv.name}",
        "timeseries_csv_sha256": sha256_file(ts_csv),
        "median_ligand_rmsd_tail_angstrom": med_lig,
        "max_ligand_rmsd_angstrom": max_lig,
        "median_receptor_ca_rmsd_tail_angstrom": med_rec,
        "median_contact_retention_tail": med_contact,
        "pose_retained_below_threshold": bool(med_lig <= stable_thresh),
    }


def _pack_md_bundle(bundle_dir: Path, summary_path: Path, out_tar: Path) -> str:
    shutil.copyfile(summary_path, bundle_dir / summary_path.name)
    tmp_tar = out_tar.with_suffix(".tmp.tar.gz")
    with tarfile.open(tmp_tar, "w:gz") as tf:
        for fp in sorted(bundle_dir.rglob("*")):
            if fp.is_file() and not fp.is_symlink():
                tf.add(fp, arcname=fp.relative_to(bundle_dir).as_posix())
    tmp_tar.replace(out_tar)
    return sha256_file(out_tar)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Colab Wave 2 OpenMM CUDA explicit-solvent MD runner")
    parser.add_argument("--manifest", default="/content/wave2_manifest.json")
    parser.add_argument("--docking-summary", default="/content/wave2_docking_summary.json")
    parser.add_argument("--docking-bundle", default="/content/wave2_docking_results.tar.gz")
    parser.add_argument("--work-dir", default="/content/wave2_md_work")
    parser.add_argument("--summary-out", default="/content/wave2_md_summary.json")
    parser.add_argument("--bundle-out", default="/content/wave2_md_results.tar.gz")
    parser.add_argument("--production-ns", type=float, default=None)
    parser.add_argument("--max-wall-seconds", type=int, default=None)
    args = parser.parse_args(argv)

    start_mono = time.monotonic()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    docking_summary_path = Path(args.docking_summary).resolve()
    docking_summary = json.loads(docking_summary_path.read_text(encoding="utf-8"))

    work_dir = Path(args.work_dir).resolve()
    dock_extract = work_dir / "docking_bundle"
    bundle_dir = work_dir / "bundle"
    ts_dir = bundle_dir / "timeseries"
    ts_dir.mkdir(parents=True, exist_ok=True)

    _safe_extract_tar(Path(args.docking_bundle).resolve(), dock_extract)
    # Confirm uploaded docking summary matches bundle's internal summary byte-for-byte
    bundle_dock_sum = dock_extract / "wave2_docking_summary.json"
    if not bundle_dock_sum.is_file() or sha256_file(bundle_dock_sum) != sha256_file(docking_summary_path):
        raise ValueError("Uploaded wave2_docking_summary.json does not match bundle internal summary byte-for-byte")

    resolved_entries = _resolve_verified_pose_inputs(manifest, docking_summary, dock_extract)
    versions = _ensure_openmm_deps()

    md_params = dict(manifest.get("md_params") or {})
    if args.production_ns is not None:
        if args.production_ns <= 0 or not math.isfinite(args.production_ns):
            raise ValueError("--production-ns must be positive and finite")
        md_params["production_ns"] = float(args.production_ns)
    max_wall = int(args.max_wall_seconds or md_params.get("max_wall_seconds", 2400))

    results: list[dict[str, Any]] = []
    for entry in resolved_entries:
        if time.monotonic() - start_mono > max_wall:
            results.append({"id": entry["id"], "role": entry["role"], "status": "skipped_wall_budget"})
            continue
        log(f"[Stage C] Running {md_params['production_ns']} ns explicit-solvent MD for {entry['id']} ({entry['role']})")
        try:
            res = _run_single_md(entry, md_params, ts_dir)
        except Exception as exc:
            res = {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:400]}
        results.append({
            "id": entry["id"],
            "receptor_target_id": entry["receptor_target_id"],
            "compound_id": entry["compound_id"],
            "pose_source": entry["pose_source"],
            "role": entry["role"],
            "rationale": entry["rationale"],
            "receptor_pdb_sha256": entry["receptor_pdb_sha256"],
            "pose_sdf_sha256": entry["pose_sdf_sha256"],
            "docking_vina_kcal_mol": entry["docking_vina_kcal_mol"],
            "docking_cnn_score": entry["docking_cnn_score"],
            "docking_cnn_affinity": entry["docking_cnn_affinity"],
            **res,
        })

    summary = {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "md_openmm_cuda",
        "completed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(time.monotonic() - start_mono, 2),
        "wave2_manifest_sha256": sha256_file(manifest_path),
        "docking_summary_sha256": sha256_file(docking_summary_path),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "runtime_observed": versions,
        "md_params": md_params,
        "trajectories": results,
    }
    summary_path = Path(args.summary_out).resolve()
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True, allow_nan=False) + "\n", encoding="utf-8")
    bundle_sha = _pack_md_bundle(bundle_dir, summary_path, Path(args.bundle_out).resolve())
    log(f"Done! MD summary={summary_path} Bundle={args.bundle_out} (sha256={bundle_sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
