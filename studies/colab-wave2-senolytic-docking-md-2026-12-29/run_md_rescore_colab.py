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
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tarfile
import time
import xml.etree.ElementTree as ET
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
    smiles_by_cid: dict[str, str] = {}
    for t in manifest.get("native_redock_targets") or []:
        if t.get("compound_id") and t.get("ligand_smiles"):
            smiles_by_cid[t["compound_id"]] = t["ligand_smiles"]
    for c in (manifest.get("bclxl_cross_docking_panel") or {}).get("compounds") or []:
        if c.get("compound_id") and c.get("smiles"):
            smiles_by_cid[c["compound_id"]] = c["smiles"]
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
            "compound_smiles": smiles_by_cid.get(cid),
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


def _openmm_cuda_extra() -> str:
    """Choose openmm[cuda13] vs openmm[cuda12] to match the host CUDA toolkit."""
    if Path("/usr/local/cuda-13").exists() or Path("/usr/local/cuda-13.0").exists():
        return "openmm[cuda13]"
    return "openmm[cuda12]"


def _ensure_openmm_deps() -> dict[str, Any]:
    """Install OpenMM CUDA + OpenFF + Interchange + PDBFixer + RDKit into the active venv if absent."""
    missing = []
    for mod in ("openmm", "openff.toolkit", "openforcefields", "openff.interchange", "pdbfixer", "rdkit", "numpy", "tinydb"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    if missing:
        cuda_pkg = _openmm_cuda_extra()
        log(f"Installing MD dependencies via pip ({cuda_pkg}; missing: {', '.join(missing)})")
        subprocess.run(
            [
                sys.executable, "-m", "pip", "install", "--quiet",
                cuda_pkg,
                "openff-toolkit",
                "openff-forcefields",
                "openff-interchange",
                "tinydb",
                "pdbfixer",
                "rdkit==2026.3.6",
            ],
            check=True,
            timeout=900,
        )
    import openmm
    import openff.interchange
    import openff.toolkit
    from rdkit import rdBase
    platforms = [openmm.Platform.getPlatform(i).getName() for i in range(openmm.Platform.getNumPlatforms())]
    return {
        "python_version": sys.version.split()[0],
        "openmm_version": openmm.__version__,
        "openmm_platforms": platforms,
        "openff_toolkit_version": openff.toolkit.__version__,
        "openff_interchange_version": openff.interchange.__version__,
        "rdkit_version": rdBase.rdkitVersion,
    }


def _unconstrained_openff_name(ff_name: str) -> str:
    """Resolve an OpenFF Sage forcefield name to its unconstrained variant for OpenMM ForceField XML.

    Standard `openff-2.1.0.offxml` converts X-H bonds into System constraints and drops them
    from HarmonicBondForce; exporting XML from the unconstrained variant preserves all X-H
    bond equilibrium lengths so OpenMM `createSystem(..., constraints=app.HBonds)` constrains
    every ligand X-H bond cleanly.
    """
    base = ff_name.removesuffix(".offxml")
    if base.startswith("openff-") and not base.startswith("openff_unconstrained-"):
        base = "openff_unconstrained-" + base.removeprefix("openff-")
    return f"{base}.offxml"


def _ligand_system_to_openmm_xml(off_mol: Any, sys_lig: Any, resname: str = "LIG") -> str:
    """Serialize an OpenFF Interchange OpenMM System for one ligand into OpenMM ForceField XML.

    Preserves exact SMIRNOFF 1-4 scaling (coulomb14scale=1/1.2, lj14scale=0.5), all bonded
    X-H equilibrium lengths (including any constraints), and trefoil improper ordering
    (`ordering="smirnoff"`), matching Interchange vacuum potential energies to <1e-5 kJ/mol
    without requiring conda-only `openmmforcefields`.
    """
    import openmm
    from openmm import unit

    bset = (
        {(b.atom1_index, b.atom2_index) for b in off_mol.bonds}
        | {(b.atom2_index, b.atom1_index) for b in off_mol.bonds}
    )
    root = ET.Element("ForceField")
    atypes = ET.SubElement(root, "AtomTypes")
    residues = ET.SubElement(root, "Residues")
    res_el = ET.SubElement(residues, "Residue", name=resname)
    hbonds = ET.SubElement(root, "HarmonicBondForce")
    hangles = ET.SubElement(root, "HarmonicAngleForce")
    ptors = ET.SubElement(root, "PeriodicTorsionForce", ordering="smirnoff")
    nb_el = ET.SubElement(root, "NonbondedForce", coulomb14scale="0.8333333333333334", lj14scale="0.5")
    ET.SubElement(nb_el, "UseAttributeFromResidue", name="charge")

    nb_force = next(f for f in sys_lig.getForces() if isinstance(f, openmm.NonbondedForce))
    names: list[str] = []
    for i, atom in enumerate(off_mol.atoms):
        aname = f"{atom.symbol}{i}"
        atype = f"{resname}_{i}"
        names.append(aname)
        mass = sys_lig.getParticleMass(i).value_in_unit(unit.dalton)
        q, sig, eps = nb_force.getParticleParameters(i)
        ET.SubElement(atypes, "Type", name=atype, **{"class": atype}, element=atom.symbol, mass=f"{mass:.8f}")
        ET.SubElement(
            res_el, "Atom", name=aname, type=atype,
            charge=f"{q.value_in_unit(unit.elementary_charge):.10f}",
        )
        ET.SubElement(
            nb_el, "Atom", type=atype,
            sigma=f"{sig.value_in_unit(unit.nanometer):.10f}",
            epsilon=f"{eps.value_in_unit(unit.kilojoule_per_mole):.10f}",
        )
    for bond in off_mol.bonds:
        ET.SubElement(res_el, "Bond", atomName1=names[bond.atom1_index], atomName2=names[bond.atom2_index])

    emitted_bonds: set[tuple[int, int]] = set()
    for f in sys_lig.getForces():
        if isinstance(f, openmm.HarmonicBondForce):
            for idx in range(f.getNumBonds()):
                i, j, length, k = f.getBondParameters(idx)
                pair = (min(i, j), max(i, j))
                emitted_bonds.add(pair)
                ET.SubElement(
                    hbonds, "Bond", type1=f"{resname}_{i}", type2=f"{resname}_{j}",
                    length=f"{length.value_in_unit(unit.nanometer):.10f}",
                    k=f"{k.value_in_unit(unit.kilojoule_per_mole / unit.nanometer**2):.10f}",
                )
        elif isinstance(f, openmm.HarmonicAngleForce):
            for idx in range(f.getNumAngles()):
                i, j, k_idx, angle, k = f.getAngleParameters(idx)
                ET.SubElement(
                    hangles, "Angle",
                    type1=f"{resname}_{i}", type2=f"{resname}_{j}", type3=f"{resname}_{k_idx}",
                    angle=f"{angle.value_in_unit(unit.radian):.10f}",
                    k=f"{k.value_in_unit(unit.kilojoule_per_mole / unit.radian**2):.10f}",
                )
        elif isinstance(f, openmm.PeriodicTorsionForce):
            gp: dict[tuple[int, int, int, int], list[tuple[int, float, float]]] = {}
            gi: dict[tuple[int, frozenset[int]], tuple[tuple[int, int, int, int], list[tuple[int, float, float]]]] = {}
            for idx in range(f.getNumTorsions()):
                i, j, k_idx, l_idx, per, phase, k = f.getTorsionParameters(idx)
                is_proper = (i, j) in bset and (j, k_idx) in bset and (k_idx, l_idx) in bset
                term = (int(per), phase.value_in_unit(unit.radian), k.value_in_unit(unit.kilojoule_per_mole))
                if is_proper:
                    gp.setdefault((i, j, k_idx, l_idx), []).append(term)
                else:
                    key_center = (i, frozenset((j, k_idx, l_idx)))
                    first_quad, terms = gi.setdefault(key_center, ((i, j, k_idx, l_idx), []))
                    if (i, j, k_idx, l_idx) == first_quad:
                        terms.append(term)
            for tag, grouped in (("Proper", gp), ("Improper", {q: t for q, t in gi.values()})):
                for (i, j, k_idx, l_idx), terms in grouped.items():
                    attrs = {
                        "type1": f"{resname}_{i}",
                        "type2": f"{resname}_{j}",
                        "type3": f"{resname}_{k_idx}",
                        "type4": f"{resname}_{l_idx}",
                    }
                    for t_i, (per, phase, k_val) in enumerate(terms, 1):
                        attrs[f"periodicity{t_i}"] = str(per)
                        attrs[f"phase{t_i}"] = f"{phase:.10f}"
                        attrs[f"k{t_i}"] = f"{k_val:.10f}"
                    ET.SubElement(ptors, tag, **attrs)
    # Defensively emit any bond that Interchange placed into System constraints
    for c_idx in range(sys_lig.getNumConstraints()):
        i, j, dist = sys_lig.getConstraintParameters(c_idx)
        pair = (min(i, j), max(i, j))
        if pair not in emitted_bonds:
            emitted_bonds.add(pair)
            ET.SubElement(
                hbonds, "Bond", type1=f"{resname}_{i}", type2=f"{resname}_{j}",
                length=f"{dist.value_in_unit(unit.nanometer):.10f}",
                k="300000.0",
            )
    return ET.tostring(root, encoding="unicode")


def _split_pdb_chain_breaks(src_pdb: Path, dst_pdb: Path, max_cn_bond_angstrom: float = 2.0) -> int:
    """Split internal crystallographic chain breaks into distinct chain IDs for PDBFixer."""
    lines = src_pdb.read_text(encoding="utf-8", errors="ignore").splitlines()
    chain_pool = list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
    chain_idx = 0
    out_lines: list[str] = []
    prev_c: tuple[float, float, float] | None = None
    prev_res_key: tuple[str, str] | None = None
    cur_res_c: tuple[float, float, float] | None = None
    splits = 0

    for line in lines:
        if line.startswith(("ATOM  ", "HETATM")):
            atom_name = line[12:16].strip()
            res_key = (line[21:22], line[22:27])
            x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
            if res_key != prev_res_key:
                if prev_res_key is not None:
                    prev_c = cur_res_c
                cur_res_c = None
                prev_res_key = res_key
                if atom_name == "N" and prev_c is not None:
                    dist = math.dist((x, y, z), prev_c)
                    if dist > max_cn_bond_angstrom:
                        out_lines.append("TER")
                        chain_idx = min(chain_idx + 1, len(chain_pool) - 1)
                        splits += 1
            if atom_name == "C":
                cur_res_c = (x, y, z)
            ch = chain_pool[chain_idx]
            out_lines.append(line[:21] + ch + line[22:])
        elif line.startswith("TER"):
            out_lines.append("TER")
            prev_c = None
            prev_res_key = None
            cur_res_c = None
            chain_idx = min(chain_idx + 1, len(chain_pool) - 1)
        elif line.startswith("END"):
            out_lines.append("END")
    dst_pdb.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return splits


def _run_single_md(
    entry: dict[str, Any],
    md_params: dict[str, Any],
    out_dir: Path,
) -> dict[str, Any]:
    """Run explicit-solvent OpenMM CUDA MD for one receptor-ligand complex."""
    import numpy as np
    import openmm
    from openmm import Platform, app, unit
    from openff.interchange import Interchange
    from openff.toolkit import ForceField as OFFForceField, Molecule
    from openff.units.openmm import to_openmm
    from pdbfixer import PDBFixer
    from rdkit import Chem
    from rdkit.Chem import AllChem

    t0 = time.monotonic()
    cid = entry["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = int(md_params.get("seed", 42))
    prod_ns = float(md_params.get("production_ns", 5.0))
    nvt_ps = float(md_params.get("equilibration_nvt_ps", 100.0))
    npt_ps = float(md_params.get("equilibration_npt_ps", 200.0))
    report_ps = float(md_params.get("report_interval_ps", 100.0))
    dt_fs = float(md_params.get("timestep_fs", 2.0))
    hmr_amu = float(md_params.get("hydrogen_mass_amu", 1.5))
    temp_k = float(md_params.get("temperature_kelvin", 300.0))
    press_bar = float(md_params.get("pressure_bar", 1.0))
    ionic_m = float(md_params.get("ionic_strength_molar", 0.15))
    pad_nm = float(md_params.get("padding_nm", 1.0))
    cutoff_a = float(md_params.get("contact_cutoff_angstrom", 4.5))
    stable_thresh = float(md_params.get("stability_rmsd_threshold_angstrom", 3.0))

    # 1. Split internal crystal chain breaks and prepare receptor via PDBFixer (pH 7.4)
    split_pdb = out_dir / f".{cid}_split.pdb"
    _split_pdb_chain_breaks(entry["receptor_pdb"], split_pdb)
    try:
        fixer = PDBFixer(filename=str(split_pdb))
        fixer.findMissingResidues()
        fixer.missingResidues = {}  # Do not fabricate unmodeled loops
        fixer.findMissingAtoms()
        fixer.addMissingAtoms()
        fixer.addMissingHydrogens(7.4)
    finally:
        split_pdb.unlink(missing_ok=True)

    # 2. Load selected docked ligand pose and add explicit 3D hydrogens
    mode_idx = int(entry["pose_mode_index"])
    smiles = entry.get("compound_smiles")
    rd_mol = Chem.SDMolSupplier(str(entry["pose_sdf"]), removeHs=False, sanitize=True)[mode_idx]
    if rd_mol is None or any(a.GetNumRadicalElectrons() > 0 for a in rd_mol.GetAtoms()):
        suppl_raw = Chem.SDMolSupplier(str(entry["pose_sdf"]), removeHs=True, sanitize=False)
        rd_mol = suppl_raw[mode_idx]
        if rd_mol is None:
            raise ValueError(f"Could not read mode {mode_idx} from {entry['pose_sdf'].name}")
        for atom in rd_mol.GetAtoms():
            atom.SetNumRadicalElectrons(0)
            atom.SetNoImplicit(False)
        if smiles:
            tmpl = Chem.MolFromSmiles(smiles)
            if tmpl is not None:
                rd_mol = AllChem.AssignBondOrdersFromTemplate(tmpl, rd_mol)
        Chem.SanitizeMol(rd_mol)
    rd_mol_h = Chem.AddHs(rd_mol, addCoords=True)
    off_mol = Molecule.from_rdkit(rd_mol_h, allow_undefined_stereo=True)
    off_mol.assign_partial_charges(partial_charge_method="gasteiger")
    for i, atom in enumerate(off_mol.atoms):
        atom.name = f"{atom.symbol}{i}"
        atom.metadata["residue_name"] = "LIG"

    # 3. Parameterize ligand with unconstrained OpenFF via Interchange -> exact SMIRNOFF OpenMM XML,
    #    then combine with AMBER ff14SB + TIP3P + 0.15 M NaCl in OpenMM Modeller
    lig_ff_name = _unconstrained_openff_name(md_params.get("ligand_forcefield", "openff-2.1.0"))
    ic_lig = Interchange.from_smirnoff(
        OFFForceField(lig_ff_name),
        off_mol.to_topology(),
        charge_from_molecules=[off_mol],
    )
    sys_lig = ic_lig.to_openmm_system()
    lig_xml = _ligand_system_to_openmm_xml(off_mol, sys_lig, resname="LIG")

    ff = app.ForceField(
        md_params.get("protein_forcefield", "amber14-all.xml"),
        md_params.get("water_forcefield", "amber14/tip3p.xml"),
        io.StringIO(lig_xml),
    )

    modeller = app.Modeller(fixer.topology, fixer.positions)
    lig_top = off_mol.to_topology().to_openmm()
    for res in lig_top.residues():
        res.name = "LIG"
    lig_pos = to_openmm(off_mol.conformers[0])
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
        hydrogenMass=hmr_amu * unit.amu,
    )
    # Guard: every ligand hydrogen bond must be constrained under app.HBonds
    n_protein_atoms = sum(1 for _ in fixer.topology.atoms())
    n_lig_atoms = sum(1 for _ in lig_top.atoms())
    lig_h_count = sum(1 for a in lig_top.atoms() if a.element is not None and a.element.symbol == "H")
    lig_cons_count = sum(
        1 for i in range(system.getNumConstraints())
        if n_protein_atoms <= system.getConstraintParameters(i)[0] < n_protein_atoms + n_lig_atoms
    )
    if lig_h_count > 0 and lig_cons_count < lig_h_count:
        raise RuntimeError(
            f"Ligand X-H constraints incomplete ({lig_cons_count}/{lig_h_count}); refusing unstable MD"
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

    # Reference coordinates at production t=0 (unwrapped via enforcePeriodicBox=False)
    state0 = sim.context.getState(getPositions=True, getEnergy=True, enforcePeriodicBox=False)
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
        st = sim.context.getState(getPositions=True, getEnergy=True, enforcePeriodicBox=False)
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


def _load_resumable_md_records(
    summary_path: Path,
    bundle_dir: Path,
    manifest_sha: str,
    docking_sha: str,
) -> tuple[dict[str, dict[str, Any]], float]:
    """Load SHA-256-verified completed MD trajectories for deterministic --resume."""
    if not summary_path.is_file() or summary_path.is_symlink():
        return {}, 0.0
    prev = json.loads(summary_path.read_text(encoding="utf-8"))
    if prev.get("wave2_manifest_sha256") != manifest_sha:
        raise ValueError("Cannot --resume MD: wave2_manifest_sha256 mismatch")
    if prev.get("docking_summary_sha256") != docking_sha:
        raise ValueError("Cannot --resume MD: docking_summary_sha256 mismatch")

    root = bundle_dir.resolve()
    reusable: dict[str, dict[str, Any]] = {}
    for row in prev.get("trajectories") or []:
        tid = row.get("id")
        ts_rel = row.get("timeseries_csv_rel")
        ts_sha = row.get("timeseries_csv_sha256")
        if tid and row.get("status") == "ok" and isinstance(ts_rel, str) and _is_valid_hex64(ts_sha):
            ts_path = (root / ts_rel).resolve()
            if root in ts_path.parents and ts_path.is_file() and not ts_path.is_symlink() and sha256_file(ts_path) == ts_sha:
                reusable[tid] = row
    return reusable, float(prev.get("elapsed_seconds") or 0.0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Colab Wave 2 OpenMM CUDA explicit-solvent MD runner")
    parser.add_argument("--manifest", default="/content/wave2_manifest.json")
    parser.add_argument("--docking-summary", default="/content/wave2_docking_summary.json")
    parser.add_argument("--docking-bundle", default="/content/wave2_docking_results.tar.gz")
    parser.add_argument("--work-dir", default="/content/wave2_md_work")
    parser.add_argument("--summary-out", default="/content/wave2_md_summary.json")
    parser.add_argument("--bundle-out", default="/content/wave2_md_results.tar.gz")
    parser.add_argument("--production-ns", type=float, default=None)
    parser.add_argument("--timestep-fs", type=float, default=None)
    parser.add_argument("--hydrogen-mass-amu", type=float, default=None)
    parser.add_argument("--resume", action="store_true", help="Reuse SHA-256-verified completed trajectories from --summary-out")
    parser.add_argument("--max-wall-seconds", type=int, default=None)
    args = parser.parse_args(argv)

    start_mono = time.monotonic()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha256_file(manifest_path)
    docking_summary_path = Path(args.docking_summary).resolve()
    docking_summary = json.loads(docking_summary_path.read_text(encoding="utf-8"))
    docking_sha = sha256_file(docking_summary_path)

    work_dir = Path(args.work_dir).resolve()
    dock_extract = work_dir / "docking_bundle"
    bundle_dir = work_dir / "bundle"
    ts_dir = bundle_dir / "timeseries"
    ts_dir.mkdir(parents=True, exist_ok=True)

    _safe_extract_tar(Path(args.docking_bundle).resolve(), dock_extract)
    # Confirm uploaded docking summary matches bundle's internal summary byte-for-byte
    bundle_dock_sum = dock_extract / "wave2_docking_summary.json"
    if not bundle_dock_sum.is_file() or sha256_file(bundle_dock_sum) != docking_sha:
        raise ValueError("Uploaded wave2_docking_summary.json does not match bundle internal summary byte-for-byte")

    resolved_entries = _resolve_verified_pose_inputs(manifest, docking_summary, dock_extract)
    versions = _ensure_openmm_deps()

    summary_path = Path(args.summary_out).resolve()
    prev_md: dict[str, dict[str, Any]] = {}
    prev_elapsed = 0.0
    if args.resume:
        prev_md, prev_elapsed = _load_resumable_md_records(summary_path, bundle_dir, manifest_sha, docking_sha)
        if prev_md:
            log(f"Resume mode: verified {len(prev_md)} prior Stage C trajectory(ies)")

    md_params = dict(manifest.get("md_params") or {})
    if args.production_ns is not None:
        if args.production_ns <= 0 or not math.isfinite(args.production_ns):
            raise ValueError("--production-ns must be positive and finite")
        md_params["production_ns"] = float(args.production_ns)
    if args.timestep_fs is not None:
        if args.timestep_fs <= 0 or args.timestep_fs > 4.0 or not math.isfinite(args.timestep_fs):
            raise ValueError("--timestep-fs must be in (0, 4.0]")
        md_params["timestep_fs"] = float(args.timestep_fs)
    if args.hydrogen_mass_amu is not None:
        if args.hydrogen_mass_amu < 1.0 or args.hydrogen_mass_amu > 4.0 or not math.isfinite(args.hydrogen_mass_amu):
            raise ValueError("--hydrogen-mass-amu must be in [1.0, 4.0]")
        md_params["hydrogen_mass_amu"] = float(args.hydrogen_mass_amu)
    max_wall = int(args.max_wall_seconds or md_params.get("max_wall_seconds", 2400))

    results: list[dict[str, Any]] = []
    reused_count = 0
    for entry in resolved_entries:
        if entry["id"] in prev_md:
            results.append(prev_md[entry["id"]])
            reused_count += 1
            log(f"[Stage C] Reusing verified trajectory for {entry['id']}")
            continue
        if time.monotonic() - start_mono > max_wall:
            results.append({"id": entry["id"], "role": entry["role"], "status": "skipped_wall_budget"})
            continue
        log(f"[Stage C] Running {md_params['production_ns']} ns explicit-solvent MD for {entry['id']} ({entry['role']})")
        try:
            res = _run_single_md(entry, md_params, ts_dir)
            log(
                f"[Stage C] Done {entry['id']}: platform={res.get('platform')} "
                f"elapsed={res.get('elapsed_seconds')}s "
                f"med_lig_rmsd={res.get('median_ligand_rmsd_tail_angstrom')}A "
                f"contact_ret={res.get('median_contact_retention_tail')}"
            )
        except Exception as exc:
            res = {"status": "error", "error": f"{type(exc).__name__}: {exc}"[:400]}
            log(f"[Stage C] ERROR {entry['id']}: {res['error']}")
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

    run_elapsed = round(time.monotonic() - start_mono, 2)
    summary = {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "md_openmm_cuda",
        "completed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(prev_elapsed + run_elapsed, 2) if reused_count else run_elapsed,
        "wave2_manifest_sha256": manifest_sha,
        "docking_summary_sha256": docking_sha,
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "runtime_observed": {
            **versions,
            "resumed_from_previous_run": bool(reused_count > 0),
            "reused_trajectory_count": reused_count,
        },
        "md_params": md_params,
        "trajectories": results,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True, allow_nan=False) + "\n", encoding="utf-8")
    bundle_sha = _pack_md_bundle(bundle_dir, summary_path, Path(args.bundle_out).resolve())
    log(f"Done! MD summary={summary_path} Bundle={args.bundle_out} (sha256={bundle_sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
