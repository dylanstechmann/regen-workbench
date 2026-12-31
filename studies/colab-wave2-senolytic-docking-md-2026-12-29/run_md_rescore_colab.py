#!/usr/bin/env python3
"""Colab GPU Wave 2 runner (Stage C): Short explicit-solvent OpenMM CUDA MD pose stability check.

Runs control-balanced explicit-solvent short MD (manifest default 5.0 ns / 2.0 fs;
overrideable via ``--production-ns``, ``--timestep-fs``, ``--hydrogen-mass-amu``)
with TIP3P + 0.15 M NaCl, AMBER ff14SB + OpenFF 2.1.0 (Gasteiger partial charges via
OpenFF Interchange SMIRNOFF XML) on verified poses produced in Stage A/B.

Intended to be executed on an ephemeral Colab GPU VM via:
  # Default manifest settings (5.0 ns / 2.0 fs) require A100 or L4 to fit the 40-45 min window:
  python3 tools/colab_dispatch.py run -s regen-w2-md-l4 --gpu L4 \\
    --max-cu-budget 15.0 \\
    --script studies/colab-wave2-senolytic-docking-md-2026-12-29/run_md_rescore_colab.py \\
    --upload studies/colab-wave2-senolytic-docking-md-2026-12-29/wave2_manifest.json:/content/wave2_manifest.json \\
    --upload data/structures/colab-wave2-docking/wave2_docking_summary.json:/content/wave2_docking_summary.json \\
    --upload data/structures/colab-wave2-docking/wave2_docking_results.tar.gz:/content/wave2_docking_results.tar.gz \\
    --download /content/wave2_md_summary.json:wave2_md_summary.json \\
    --download /content/wave2_md_results.tar.gz:wave2_md_results.tar.gz \\
    --out data/structures/colab-wave2-md

Note: ``tools/colab_dispatch.py`` runs scripts with default ``/content/*`` arguments and
cannot forward script CLI flags. Running default 5.0 ns / 2.0 fs on a T4 exceeds the
40-45 min batch window (~43-81 min per complex); on T4, invoke ``run_md_rescore_colab.py``
directly inside the Colab session with ``--production-ns 2.0 --timestep-fs 4.0
--hydrogen-mass-amu 3.0`` (plus a ``--resume`` pass if needed).

Epistemic boundary: short explicit-solvent MD checks only local steric/electrostatic
pose relaxation and gross pocket retention (in_silico_or_synthetic_only); it never
establishes experimental dG_bind, k_off, IC50/Ki/Kd, efficacy, or clinical/anti-aging benefit.
"""
from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
OPENMM_XML_REL_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)?\.xml\Z")
OPENFF_NAME_RE = re.compile(r"^openff(?:_unconstrained)?-[0-9]+\.[0-9]+\.[0-9]+(?:\.offxml)?\Z")
ALLOWED_WATER_MODELS = frozenset({"tip3p", "tip3pfb", "spce", "tip4pew", "tip5p", "opc"})
MAX_TAR_MEMBERS = 512
MAX_TAR_TOTAL_BYTES = 256 * 1024 * 1024
MAX_TAR_MEMBER_BYTES = 32 * 1024 * 1024
EQUIL_CHUNK_PS = 25.0

MD_PARAM_RESUME_KEYS = (
    "production_ns",
    "equilibration_nvt_ps",
    "equilibration_npt_ps",
    "report_interval_ps",
    "timestep_fs",
    "hydrogen_mass_amu",
    "temperature_kelvin",
    "pressure_bar",
    "ionic_strength_molar",
    "padding_nm",
    "water_model",
    "protein_forcefield",
    "water_forcefield",
    "ligand_forcefield",
    "seed",
    "stability_rmsd_threshold_angstrom",
    "contact_cutoff_angstrom",
)


class _WallBudgetExceeded(RuntimeError):
    """Raised internally when a trajectory hits the remaining wall-clock deadline."""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def _validate_slug(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SAFE_SLUG_RE.fullmatch(value) or ".." in value:
        raise ValueError(f"Invalid {label}: {value!r}")
    return value


def _write_text_atomic(path: Path, text: str) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fd = -1
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        tmp.unlink(missing_ok=True)
        raise


def _copy_file_atomic(src: Path, dst: Path) -> None:
    if dst.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as in_fh:
        fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.", suffix=".tmp", dir=str(dst.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as out_fh:
                fd = -1
                for chunk in iter(lambda: in_fh.read(1 << 20), b""):
                    out_fh.write(chunk)
            os.replace(tmp, dst)
        except BaseException:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            tmp.unlink(missing_ok=True)
            raise


def _resolve_strict_no_symlink(root: Path, rel: Any) -> Path | None:
    """Resolve ``rel`` strictly inside ``root``, rejecting symlinks at every segment."""
    if not isinstance(rel, str) or not rel or "\x00" in rel or "\\" in rel or ":" in rel:
        return None
    posix = PurePosixPath(rel)
    if posix.is_absolute() or ".." in posix.parts:
        return None
    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts:
        return None
    base = root.resolve()
    probe = base
    for part in parts:
        probe = probe / part
        if probe.is_symlink():
            return None
    resolved = probe.resolve()
    if resolved == base or base not in resolved.parents:
        return None
    return resolved


def _resolve_builtin_openmm_xml(name: Any, *, data_dir: Path | None = None) -> str:
    """Resolve an OpenMM built-in forcefield XML strictly inside openmm/app/data (no CWD shadowing)."""
    if not isinstance(name, str) or not OPENMM_XML_REL_RE.fullmatch(name) or ".." in name:
        raise ValueError(f"Disallowed OpenMM forcefield XML name: {name!r}")
    if data_dir is None:
        from openmm import app as openmm_app
        base_dir = (Path(openmm_app.__file__).resolve().parent / "data").resolve()
    else:
        base_dir = data_dir.resolve()
    resolved = _resolve_strict_no_symlink(base_dir, name)
    if resolved is None or not resolved.is_file():
        raise ValueError(f"Built-in OpenMM forcefield XML not found under {base_dir}: {name!r}")
    return str(resolved)


def _resolve_builtin_openff_offxml(name: Any, *, ff_dirs: list[Path] | None = None) -> str:
    """Resolve an OpenFF Sage .offxml strictly inside installed openforcefields dirs (no CWD shadowing)."""
    norm = _unconstrained_openff_name(name)
    if ff_dirs is None:
        import openforcefields
        dirs = [Path(d) for d in openforcefields.get_forcefield_dirs_paths()]
    else:
        dirs = list(ff_dirs)
    for base in dirs:
        if not base.is_dir() or base.is_symlink():
            continue
        resolved = _resolve_strict_no_symlink(base, norm)
        if resolved is not None and resolved.is_file():
            return str(resolved)
    raise ValueError(f"Built-in OpenFF forcefield {norm!r} not found in installed openforcefields directories")


def _validate_md_manifest(manifest: dict[str, Any]) -> None:
    md_params = manifest.get("md_params") or {}
    water_model = md_params.get("water_model", "tip3p")
    if water_model not in ALLOWED_WATER_MODELS:
        raise ValueError(f"Unsupported water_model: {water_model!r}")
    for key in ("protein_forcefield", "water_forcefield"):
        val = md_params.get(key)
        if val is not None and (not isinstance(val, str) or not OPENMM_XML_REL_RE.fullmatch(val) or ".." in val):
            raise ValueError(f"Invalid {key}: {val!r}")
    lig_ff = md_params.get("ligand_forcefield", "openff-2.1.0")
    _unconstrained_openff_name(lig_ff)

    panel = manifest.get("md_rescore_panel") or []
    if not panel:
        raise ValueError("Manifest md_rescore_panel is empty")
    seen: set[str] = set()
    for entry in panel:
        mid = _validate_slug(entry.get("id"), "md_rescore_panel.id")
        if mid in seen:
            raise ValueError(f"Duplicate md_rescore_panel id: {mid!r}")
        seen.add(mid)
        _validate_slug(entry.get("receptor_target_id"), f"md entry {mid} receptor_target_id")
        _validate_slug(entry.get("compound_id"), f"md entry {mid} compound_id")


def _detect_gpu_driver() -> dict[str, Any]:
    info: dict[str, Any] = {"gpu": "none", "driver_version": None, "driver_major": None}
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            line = out.stdout.strip().splitlines()[0]
            info["gpu"] = line
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                info["driver_version"] = parts[2]
                m = re.match(r"^(\d+)", parts[2])
                if m:
                    info["driver_major"] = int(m.group(1))
        else:
            info["gpu"] = "probe_error"
    except FileNotFoundError:
        info["gpu"] = "none"
    except (OSError, subprocess.SubprocessError):
        info["gpu"] = "probe_error"
    return info


def _safe_extract_tar(
    archive: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_total_bytes: int = MAX_TAR_TOTAL_BYTES,
    max_member_bytes: int = MAX_TAR_MEMBER_BYTES,
) -> list[Path]:
    if dest_dir.is_symlink():
        raise ValueError(f"Destination directory must not be a symlink: {dest_dir}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_root = dest_dir.resolve()
    extracted: list[Path] = []
    seen_paths: set[str] = set()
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
            posix = PurePosixPath(raw_name)
            rel = Path(raw_name)
            if posix.is_absolute() or rel.is_absolute() or ".." in posix.parts or ".." in rel.parts:
                raise ValueError(f"Unsafe tar path traversal member: {raw_name!r}")
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"Refusing non-regular tar member (link/device): {raw_name!r}")
            parts = [p for p in posix.parts if p not in ("", ".")]
            if not parts:
                if member.isdir():
                    continue
                raise ValueError(f"Unsafe empty tar member path: {raw_name!r}")
            norm = "/".join(parts)
            target = _resolve_strict_no_symlink(dest_root, norm)
            if target is None:
                raise ValueError(f"Tar member traverses symlink or escapes root: {raw_name!r}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported tar member type: {raw_name!r}")
            if norm in seen_paths:
                raise ValueError(f"Duplicate tar member path: {norm!r}")
            seen_paths.add(norm)
            if member.size < 0 or member.size > max_member_bytes:
                raise ValueError(f"Tar member exceeds size limit ({max_member_bytes}): {raw_name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(member)
            if src is None:
                raise ValueError(f"Could not read tar member: {raw_name!r}")
            member_written = 0
            try:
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
            except BaseException:
                target.unlink(missing_ok=True)
                raise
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
        mid = _validate_slug(entry.get("id"), "md_rescore_panel.id")
        rec_tid = _validate_slug(entry.get("receptor_target_id"), f"md entry {mid} receptor_target_id")
        cid = _validate_slug(entry.get("compound_id"), f"md entry {mid} compound_id")
        src_kind = entry["pose_source"]
        if src_kind == "native_redock":
            record = redock_by_id.get(rec_tid)
        elif src_kind == "cross_dock":
            rec_rows = {r["compound_id"]: r for r in (cross_by_rec.get(rec_tid) or [])}
            record = rec_rows.get(cid)
        else:
            raise ValueError(f"Unsupported pose_source {src_kind!r} for MD entry {mid}")

        if not record or record.get("status") != "ok":
            raise ValueError(f"Docking record unavailable/failed for MD entry {mid}")

        rec_rel = record.get("receptor_pdb_rel")
        pose_rel = record.get("pose_sdf_rel")
        pose_sha = record.get("pose_sdf_sha256")
        rec_sha = (
            (redock_by_id.get(rec_tid) or {}).get("preparation", {}).get("receptor_pdb_sha256")
        )
        if not rec_rel or not pose_rel or not _is_valid_hex64(pose_sha) or not _is_valid_hex64(rec_sha):
            raise ValueError(f"Missing path or 64-hex SHA-256 in docking summary for {mid}")

        rec_path = _resolve_strict_no_symlink(root, rec_rel)
        pose_path = _resolve_strict_no_symlink(root, pose_rel)
        for path, expected, label in ((rec_path, rec_sha, "receptor_pdb"), (pose_path, pose_sha, "pose_sdf")):
            if path is None or not path.is_file():
                raise FileNotFoundError(f"Missing verified {label} for {mid}")
            actual = sha256_file(path)
            if actual != expected:
                raise ValueError(f"SHA-256 mismatch for {label} ({mid}): expected {expected}, got {actual}")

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


def _aligned_ligand_rmsd_and_contacts(
    rec_ref, rec_cur, lig_ref, lig_cur, pocket_ref, pocket_cur, cutoff_angstrom: float
) -> tuple[float, float, float]:
    """Align on receptor C-alpha atoms via Kabsch SVD; return (rec_ca_rmsd, lig_heavy_rmsd, contact_retention)."""
    import numpy as np

    p = np.asarray(rec_cur, dtype=np.float64)
    q = np.asarray(rec_ref, dtype=np.float64)
    if p.shape != q.shape or p.ndim != 2 or p.shape[1] != 3 or p.shape[0] < 3:
        raise ValueError("Invalid receptor C-alpha coordinates for Kabsch superposition")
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


def _openmm_cuda_extra(usr_local: Path = Path("/usr/local"), *, driver_major: int | None = None) -> str:
    """Choose openmm[cuda13] vs openmm[cuda12] matching host driver and active CUDA toolkit."""
    if driver_major is not None and driver_major < 580:
        return "openmm[cuda12]"
    active_cuda = usr_local / "cuda"
    if active_cuda.exists():
        resolved_name = active_cuda.resolve().name
        if resolved_name.startswith("cuda-13"):
            return "openmm[cuda13]"
        if resolved_name.startswith("cuda-12"):
            return "openmm[cuda12]"
    if usr_local.is_dir() and any(usr_local.glob("cuda-13*")):
        return "openmm[cuda13]"
    return "openmm[cuda12]"


def _ensure_openmm_deps(*, driver_major: int | None = None) -> dict[str, Any]:
    """Install only missing pinned OpenMM CUDA + OpenFF + Interchange + PDBFixer + RDKit packages."""
    cuda_pkg = f"{_openmm_cuda_extra(driver_major=driver_major)}>=8.2,<9"
    mod_to_pkg = (
        ("openmm", cuda_pkg),
        ("openff.toolkit", "openff-toolkit==0.19.1"),
        ("openforcefields", "openff-forcefields"),
        ("openff.interchange", "openff-interchange==0.5.5.post1"),
        ("tinydb", "tinydb"),
        ("pdbfixer", "pdbfixer==1.12.0"),
        ("rdkit", "rdkit==2026.3.6"),
        ("numpy", "numpy"),
    )
    missing_pkgs: list[str] = []
    for mod, pkg in mod_to_pkg:
        try:
            __import__(mod)
        except ImportError:
            missing_pkgs.append(pkg)
    if missing_pkgs:
        log(f"Installing missing MD dependencies via pip: {', '.join(missing_pkgs)}")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--quiet", *missing_pkgs],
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


def _unconstrained_openff_name(ff_name: Any) -> str:
    """Validate and resolve an OpenFF Sage forcefield name to its unconstrained variant."""
    if not isinstance(ff_name, str) or not OPENFF_NAME_RE.fullmatch(ff_name):
        raise ValueError(f"Disallowed OpenFF forcefield name: {ff_name!r}")
    base = ff_name.removesuffix(".offxml")
    if base.startswith("openff-") and not base.startswith("openff_unconstrained-"):
        base = "openff_unconstrained-" + base.removeprefix("openff-")
    return f"{base}.offxml"


def _select_openmm_platform(platform_cls: Any, *, allow_cpu_fallback: bool, cid: str) -> tuple[Any, dict[str, str]]:
    """Select OpenMM CUDA platform (fail-closed unless --allow-cpu-fallback is passed)."""
    try:
        return platform_cls.getPlatformByName("CUDA"), {"Precision": "mixed"}
    except Exception as exc:
        if not allow_cpu_fallback:
            raise RuntimeError(
                f"OpenMM CUDA platform unavailable ({type(exc).__name__}: {exc}); "
                "pass --allow-cpu-fallback to permit slow CPU fallback"
            ) from exc
        log(f"[Stage C] WARNING: CUDA unavailable for {cid}; falling back to CPU (--allow-cpu-fallback)")
        return platform_cls.getPlatformByName("CPU"), {}


def _ligand_system_to_openmm_xml(off_mol: Any, sys_lig: Any, resname: str = "LIG") -> str:
    """Serialize an OpenFF Interchange OpenMM System for one ligand into OpenMM ForceField XML.

    Preserves exact SMIRNOFF 1-4 scaling (coulomb14scale=1/1.2, lj14scale=0.5), all bonded
    X-H equilibrium lengths (including any constraints), and trefoil improper ordering
    (``ordering="smirnoff"``), matching Interchange vacuum potential energies to <1e-5 kJ/mol
    without requiring conda-only ``openmmforcefields``.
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
    """Split internal crystallographic chain breaks into distinct chain IDs regardless of atom order."""
    lines = src_pdb.read_text(encoding="utf-8", errors="ignore").splitlines()
    chain_pool = list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
    chain_idx = 0
    out_lines: list[str] = []
    prev_c: tuple[float, float, float] | None = None
    prev_resseq: int | None = None
    splits = 0

    cur_res_key: tuple[str, str] | None = None
    cur_res_lines: list[str] = []
    cur_res_n: tuple[float, float, float] | None = None
    cur_res_c: tuple[float, float, float] | None = None

    def _parse_resseq(res_field: str) -> int | None:
        m = re.match(r"^\s*(-?\d+)", res_field)
        return int(m.group(1)) if m else None

    def _flush_residue() -> None:
        nonlocal chain_idx, prev_c, prev_resseq, splits
        nonlocal cur_res_key, cur_res_lines, cur_res_n, cur_res_c
        if not cur_res_lines:
            return
        cur_resseq = _parse_resseq(cur_res_key[1]) if cur_res_key is not None else None
        need_split = False
        if prev_c is not None and cur_res_n is not None:
            if math.dist(cur_res_n, prev_c) > max_cn_bond_angstrom:
                need_split = True
        elif prev_resseq is not None and cur_resseq is not None and cur_resseq - prev_resseq > 1:
            need_split = True
        if need_split:
            out_lines.append("TER")
            chain_idx = min(chain_idx + 1, len(chain_pool) - 1)
            splits += 1
        ch = chain_pool[chain_idx]
        for rline in cur_res_lines:
            out_lines.append(rline[:21] + ch + rline[22:])
        prev_c = cur_res_c
        prev_resseq = cur_resseq
        cur_res_key = None
        cur_res_lines = []
        cur_res_n = None
        cur_res_c = None

    for line in lines:
        if line.startswith(("ATOM  ", "HETATM")):
            atom_name = line[12:16].strip()
            res_key = (line[21:22], line[22:27])
            x, y, z = float(line[30:38]), float(line[38:46]), float(line[46:54])
            if res_key != cur_res_key:
                _flush_residue()
                cur_res_key = res_key
            cur_res_lines.append(line)
            if atom_name == "N" and cur_res_n is None:
                cur_res_n = (x, y, z)
            elif atom_name == "C" and cur_res_c is None:
                cur_res_c = (x, y, z)
        elif line.startswith("TER"):
            _flush_residue()
            out_lines.append("TER")
            prev_c = None
            prev_resseq = None
            chain_idx = min(chain_idx + 1, len(chain_pool) - 1)
        elif line.startswith("END"):
            _flush_residue()
            out_lines.append("END")
    _flush_residue()
    _write_text_atomic(dst_pdb, "\n".join(out_lines) + "\n")
    return splits


def _step_with_deadline(sim: Any, total_steps: int, chunk_steps: int, check_deadline: Any, stage: str) -> None:
    remaining = max(0, int(total_steps))
    step_sz = max(1, int(chunk_steps))
    while remaining > 0:
        check_deadline(stage)
        batch = min(step_sz, remaining)
        sim.step(batch)
        remaining -= batch


def _run_single_md(
    entry: dict[str, Any],
    md_params: dict[str, Any],
    out_dir: Path,
    *,
    allow_cpu_fallback: bool = False,
    deadline_mono: float | None = None,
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
    cid = _validate_slug(entry["id"], "md entry id")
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
    water_model = str(md_params.get("water_model", "tip3p"))
    if water_model not in ALLOWED_WATER_MODELS:
        raise ValueError(f"Unsupported water_model: {water_model!r}")

    def _check_deadline(stage: str) -> None:
        if deadline_mono is not None and time.monotonic() > deadline_mono:
            raise _WallBudgetExceeded(f"wall-clock budget exceeded during {stage} for {cid}")

    sim = None
    system = None
    integrator = None
    try:
        _check_deadline("setup")
        # 1. Split internal crystal chain breaks and prepare receptor via PDBFixer (pH 7.4)
        split_pdb = out_dir / f".{cid}_split.pdb"
        _split_pdb_chain_breaks(entry["receptor_pdb"], split_pdb)
        try:
            fixer = PDBFixer(filename=str(split_pdb))
            fixer.findMissingResidues()
            fixer.missingResidues = {}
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

        # 3. Resolve built-in OpenFF & OpenMM forcefields strictly from installed package dirs (no CWD shadowing)
        lig_ff_path = _resolve_builtin_openff_offxml(md_params.get("ligand_forcefield", "openff-2.1.0"))
        protein_ff_xml = _resolve_builtin_openmm_xml(md_params.get("protein_forcefield", "amber14-all.xml"))
        water_ff_xml = _resolve_builtin_openmm_xml(md_params.get("water_forcefield", "amber14/tip3p.xml"))

        ic_lig = Interchange.from_smirnoff(
            OFFForceField(lig_ff_path),
            off_mol.to_topology(),
            charge_from_molecules=[off_mol],
        )
        sys_lig = ic_lig.to_openmm_system()
        lig_xml = _ligand_system_to_openmm_xml(off_mol, sys_lig, resname="LIG")
        del sys_lig, ic_lig

        ff = app.ForceField(protein_ff_xml, water_ff_xml, io.StringIO(lig_xml))

        modeller = app.Modeller(fixer.topology, fixer.positions)
        lig_top = off_mol.to_topology().to_openmm()
        for res in lig_top.residues():
            res.name = "LIG"
        lig_pos = to_openmm(off_mol.conformers[0])
        modeller.add(lig_top, lig_pos)
        modeller.addSolvent(
            ff,
            model=water_model,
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
        platform, properties = _select_openmm_platform(Platform, allow_cpu_fallback=allow_cpu_fallback, cid=cid)

        _check_deadline("energy_minimization")
        sim = app.Simulation(modeller.topology, system, integrator, platform, properties)
        sim.context.setPositions(modeller.positions)
        sim.minimizeEnergy(maxIterations=1000)

        rec_ca_idx: list[int] = []
        rec_heavy_idx: list[int] = []
        lig_heavy_idx: list[int] = []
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

        steps_per_report = max(1, int(round(report_ps * 1000.0 / dt_fs)))
        equil_chunk_steps = max(1, min(steps_per_report, int(round(EQUIL_CHUNK_PS * 1000.0 / dt_fs))))

        # NVT equilibration (chunked with deadline checks)
        _check_deadline("nvt_equilibration")
        sim.context.setVelocitiesToTemperature(temp_k * unit.kelvin, seed)
        _step_with_deadline(sim, int(round(nvt_ps * 1000.0 / dt_fs)), equil_chunk_steps, _check_deadline, "nvt_equilibration")

        # NPT equilibration (chunked with deadline checks)
        _check_deadline("npt_equilibration")
        barostat = openmm.MonteCarloBarostat(press_bar * unit.bar, temp_k * unit.kelvin, 25)
        barostat.setRandomNumberSeed(seed)
        system.addForce(barostat)
        sim.context.reinitialize(preserveState=True)
        _step_with_deadline(sim, int(round(npt_ps * 1000.0 / dt_fs)), equil_chunk_steps, _check_deadline, "npt_equilibration")

        # Reference coordinates at production t=0 (unwrapped via enforcePeriodicBox=False)
        state0 = sim.context.getState(getPositions=True, getEnergy=True, enforcePeriodicBox=False)
        pos0_a = np.asarray(state0.getPositions(asNumpy=True).value_in_unit(unit.angstroms), dtype=np.float64)
        rec_ca_ref = pos0_a[rec_ca_idx]
        lig_ref = pos0_a[lig_heavy_idx]
        d_init = np.linalg.norm(lig_ref[:, None, :] - pos0_a[rec_heavy_idx][None, :, :], axis=2)
        pocket_local = np.where(np.any(d_init <= 8.0, axis=0))[0]
        pocket_idx = [rec_heavy_idx[i] for i in pocket_local]
        pocket_ref = pos0_a[pocket_idx]

        n_reports = max(1, int(round(prod_ns * 1000.0 / report_ps)))
        series: list[dict[str, float]] = []

        for rep_i in range(1, n_reports + 1):
            _step_with_deadline(
                sim, steps_per_report, equil_chunk_steps, _check_deadline, f"production frame {rep_i}/{n_reports}"
            )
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
        if ts_csv.is_symlink():
            raise ValueError(f"Refusing symlinked timeseries path: {ts_csv}")
        fd, tmp_csv_name = tempfile.mkstemp(prefix=f".{ts_csv.name}.", suffix=".tmp", dir=str(out_dir))
        tmp_csv = Path(tmp_csv_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
                fd = -1
                writer = csv.DictWriter(fh, fieldnames=list(series[0].keys()), lineterminator="\n")
                writer.writeheader()
                writer.writerows(series)
            os.replace(tmp_csv, ts_csv)
        except BaseException:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            tmp_csv.unlink(missing_ok=True)
            raise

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
    finally:
        del sim, system, integrator
        gc.collect()


def _write_md_bundle_manifest(bundle_dir: Path, study_id: str, epistemic_boundaries: dict[str, Any]) -> Path:
    """Write a structure_compare.py-compatible list-shaped manifest.json inside ``bundle_dir``."""
    entries: list[dict[str, Any]] = []
    for fp in sorted(bundle_dir.rglob("*")):
        if not fp.is_file() or fp.is_symlink():
            continue
        rel = fp.relative_to(bundle_dir).as_posix()
        if rel == "manifest.json" or fp.name.startswith("."):
            continue
        entries.append({
            "path": rel,
            "sha256": sha256_file(fp),
            "bytes": fp.stat().st_size,
        })
    doc = {
        "schema_version": 1,
        "study_id": study_id,
        "stage": "md_openmm_cuda",
        "created_utc": utc_now(),
        "epistemic_boundaries": epistemic_boundaries,
        "files": entries,
    }
    manifest_path = bundle_dir / "manifest.json"
    _write_text_atomic(manifest_path, json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return manifest_path


def _pack_md_bundle(
    bundle_dir: Path,
    summary_path: Path,
    out_tar: Path,
    *,
    study_id: str = "",
    epistemic_boundaries: dict[str, Any] | None = None,
) -> str:
    if out_tar.is_symlink():
        raise ValueError(f"Refusing symlinked bundle output path: {out_tar}")
    _copy_file_atomic(summary_path, bundle_dir / summary_path.name)
    if study_id and epistemic_boundaries is not None:
        _write_md_bundle_manifest(bundle_dir, study_id, epistemic_boundaries)
    out_tar.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out_tar.name}.", suffix=".tmp", dir=str(out_tar.parent))
    os.close(fd)
    tmp_tar = Path(tmp_name)
    try:
        with tarfile.open(tmp_tar, "w:gz") as tf:
            for fp in sorted(bundle_dir.rglob("*")):
                if fp.is_file() and not fp.is_symlink() and not fp.name.startswith("."):
                    tf.add(fp, arcname=fp.relative_to(bundle_dir).as_posix())
        os.replace(tmp_tar, out_tar)
    except BaseException:
        tmp_tar.unlink(missing_ok=True)
        raise
    return sha256_file(out_tar)


def _normalize_effective_md_params(
    manifest: dict[str, Any],
    *,
    production_ns: float | None = None,
    timestep_fs: float | None = None,
    hydrogen_mass_amu: float | None = None,
) -> dict[str, Any]:
    """Apply CLI overrides and keep hydrogen_mass_amu and caveat consistent with executed settings."""
    md_params = dict(manifest.get("md_params") or {})
    md_params.setdefault("hydrogen_mass_amu", 1.5)
    if production_ns is not None:
        if production_ns <= 0 or not math.isfinite(production_ns):
            raise ValueError("--production-ns must be positive and finite")
        md_params["production_ns"] = float(production_ns)
    if timestep_fs is not None:
        if timestep_fs <= 0 or timestep_fs > 4.0 or not math.isfinite(timestep_fs):
            raise ValueError("--timestep-fs must be in (0, 4.0]")
        md_params["timestep_fs"] = float(timestep_fs)
    if hydrogen_mass_amu is not None:
        if hydrogen_mass_amu < 1.0 or hydrogen_mass_amu > 4.0 or not math.isfinite(hydrogen_mass_amu):
            raise ValueError("--hydrogen-mass-amu must be in [1.0, 4.0]")
        md_params["hydrogen_mass_amu"] = float(hydrogen_mass_amu)
    prod_val = float(md_params.get("production_ns", 5.0))
    md_params["caveat"] = (
        f"{prod_val:g} ns explicit-solvent MD tests local steric/electrostatic pose relaxation and "
        "gross pocket retention only; it does not estimate binding free energy (dG), k_off, "
        "experimental IC50/Ki/Kd, or biological activity."
    )
    return md_params


def _effective_epistemic_boundaries(manifest: dict[str, Any], md_params: dict[str, Any]) -> dict[str, Any]:
    eb = dict(manifest.get("epistemic_boundaries") or {})
    prod_val = float(md_params.get("production_ns", 5.0))
    if not math.isclose(prod_val, 5.0):
        eb["executed_md_note"] = (
            f"Live Stage C OpenMM CUDA MD executed at {prod_val:g} ns "
            f"({float(md_params.get('timestep_fs', 2.0)):g} fs, "
            f"{float(md_params.get('hydrogen_mass_amu', 1.5)):g} amu HMR, Gasteiger partial charges); "
            "manifest framing retains the 5.0 ns default."
        )
    return eb


def _md_resume_signature(md_params: dict[str, Any]) -> dict[str, Any]:
    sig = {k: md_params.get(k) for k in MD_PARAM_RESUME_KEYS}
    if sig.get("hydrogen_mass_amu") is None:
        sig["hydrogen_mass_amu"] = 1.5
    return sig


def _load_resumable_md_records(
    summary_path: Path,
    bundle_dir: Path,
    manifest_sha: str,
    docking_sha: str,
    expected_md_params: dict[str, Any] | None = None,
    expected_entries: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, dict[str, Any]], float]:
    """Load SHA-256-verified completed MD trajectories with canonical paths for deterministic --resume."""
    if summary_path.is_symlink() or not summary_path.is_file():
        return {}, 0.0
    prev = json.loads(summary_path.read_text(encoding="utf-8"))
    if prev.get("wave2_manifest_sha256") != manifest_sha:
        raise ValueError("Cannot --resume MD: wave2_manifest_sha256 mismatch")
    if prev.get("docking_summary_sha256") != docking_sha:
        raise ValueError("Cannot --resume MD: docking_summary_sha256 mismatch")
    if expected_md_params is not None:
        prev_params = prev.get("md_params")
        if not isinstance(prev_params, dict):
            raise ValueError("Cannot --resume MD: previous summary missing md_params")
        prev_sig = _md_resume_signature(prev_params)
        exp_sig = _md_resume_signature(expected_md_params)
        diffs = [
            f"{k} (previous={prev_sig[k]!r}, current={exp_sig[k]!r})"
            for k in MD_PARAM_RESUME_KEYS
            if prev_sig[k] != exp_sig[k]
        ]
        if diffs:
            raise ValueError(
                "Cannot --resume MD: previous md_params do not match effective MD parameters: "
                + "; ".join(diffs)
            )

    expected_by_id = {e["id"]: e for e in expected_entries} if expected_entries is not None else None
    root = bundle_dir.resolve()
    reusable: dict[str, dict[str, Any]] = {}
    for row in prev.get("trajectories") or []:
        if not isinstance(row, dict):
            continue
        tid = row.get("id")
        if not isinstance(tid, str) or not SAFE_SLUG_RE.fullmatch(tid) or ".." in tid:
            continue
        exp_ts_rel = f"timeseries/{tid}_timeseries.csv"
        ts_rel = row.get("timeseries_csv_rel")
        ts_sha = row.get("timeseries_csv_sha256")
        if row.get("status") != "ok" or ts_rel != exp_ts_rel or not _is_valid_hex64(ts_sha):
            continue
        if expected_by_id is not None:
            exp = expected_by_id.get(tid)
            if exp is None:
                continue
            if any(
                row.get(k) != exp.get(k)
                for k in ("receptor_target_id", "compound_id", "pose_source", "role", "receptor_pdb_sha256", "pose_sdf_sha256")
            ):
                continue
        ts_path = _resolve_strict_no_symlink(root, exp_ts_rel)
        if ts_path is not None and ts_path.is_file() and sha256_file(ts_path) == ts_sha:
            reusable[tid] = row

    raw_elapsed = prev.get("elapsed_seconds")
    if raw_elapsed is None or isinstance(raw_elapsed, bool) or not isinstance(raw_elapsed, (int, float)) or not math.isfinite(float(raw_elapsed)) or float(raw_elapsed) < 0.0:
        prev_elapsed = 0.0
    else:
        prev_elapsed = float(raw_elapsed)
    return reusable, prev_elapsed


def _count_unvisited_prior_md(
    manifest: dict[str, Any],
    results: list[dict[str, Any]],
    prev_md: dict[str, dict[str, Any]],
) -> int:
    seen_ids = {r.get("id") for r in results}
    return sum(
        1 for entry in (manifest.get("md_rescore_panel") or [])
        if entry["id"] not in seen_ids and entry["id"] in prev_md
    )


def _build_md_checkpoint_doc(
    *,
    manifest: dict[str, Any],
    manifest_sha: str,
    docking_sha: str,
    md_params: dict[str, Any],
    runtime_observed: dict[str, Any],
    results: list[dict[str, Any]],
    prev_md: dict[str, dict[str, Any]],
    elapsed_seconds: float,
) -> dict[str, Any]:
    """Merge current trajectories with unvisited verified prior trajectories for atomic checkpointing."""
    seen_ids = {r.get("id") for r in results}
    merged = list(results)
    for entry in manifest.get("md_rescore_panel") or []:
        mid = entry["id"]
        if mid not in seen_ids and mid in prev_md:
            merged.append(prev_md[mid])
    return {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "md_openmm_cuda",
        "completed_utc": utc_now(),
        "elapsed_seconds": elapsed_seconds,
        "wave2_manifest_sha256": manifest_sha,
        "docking_summary_sha256": docking_sha,
        "epistemic_boundaries": _effective_epistemic_boundaries(manifest, md_params),
        "runtime_observed": runtime_observed,
        "md_params": md_params,
        "trajectories": merged,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Colab Wave 2 OpenMM CUDA explicit-solvent MD runner")
    parser.add_argument("--manifest", default="/content/wave2_manifest.json", help="Path to wave2_manifest.json")
    parser.add_argument("--docking-summary", default="/content/wave2_docking_summary.json", help="Path to verified wave2_docking_summary.json")
    parser.add_argument("--docking-bundle", default="/content/wave2_docking_results.tar.gz", help="Path to verified wave2_docking_results.tar.gz")
    parser.add_argument("--work-dir", default="/content/wave2_md_work", help="Working directory for extracted poses and MD outputs")
    parser.add_argument("--summary-out", default="/content/wave2_md_summary.json", help="Output MD JSON summary path")
    parser.add_argument("--bundle-out", default="/content/wave2_md_results.tar.gz", help="Output MD results tarball path")
    parser.add_argument("--production-ns", type=float, default=None, help="Override production MD length in nanoseconds (default: 5.0 from manifest; T4 runs typically use 2.0)")
    parser.add_argument("--timestep-fs", type=float, default=None, help="Override integration timestep in femtoseconds (default: 2.0, max 4.0; pair 4.0 fs with --hydrogen-mass-amu 3.0)")
    parser.add_argument("--hydrogen-mass-amu", type=float, default=None, help="Override hydrogen mass repartitioning mass in amu [1.0, 4.0] (default: 1.5; use 3.0 with 4.0 fs timestep)")
    parser.add_argument("--resume", action="store_true", help="Reuse SHA-256-verified completed trajectories from --summary-out")
    parser.add_argument("--allow-cpu-fallback", action="store_true", help="Permit fallback to OpenMM CPU platform if CUDA is unavailable")
    parser.add_argument("--max-wall-seconds", type=int, default=None, help="Positive total wall-clock budget seconds (default: 2400 from manifest)")
    args = parser.parse_args(argv)

    start_mono = time.monotonic()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_md_manifest(manifest)
    manifest_sha = sha256_file(manifest_path)

    docking_summary_path = Path(args.docking_summary).resolve()
    docking_summary = json.loads(docking_summary_path.read_text(encoding="utf-8"))
    docking_sha = sha256_file(docking_summary_path)
    if docking_summary.get("wave2_manifest_sha256") != manifest_sha:
        raise ValueError("Uploaded docking summary wave2_manifest_sha256 does not match wave2_manifest.json")

    md_params = _normalize_effective_md_params(
        manifest,
        production_ns=args.production_ns,
        timestep_fs=args.timestep_fs,
        hydrogen_mass_amu=args.hydrogen_mass_amu,
    )
    if args.max_wall_seconds is not None:
        if args.max_wall_seconds <= 0:
            raise ValueError("--max-wall-seconds must be a positive integer")
        max_wall = int(args.max_wall_seconds)
    else:
        max_wall = int(md_params.get("max_wall_seconds", 2400))
    deadline_mono = start_mono + max_wall

    work_dir = Path(args.work_dir).resolve()
    dock_extract = work_dir / "docking_bundle"
    bundle_dir = work_dir / "bundle"
    ts_dir = bundle_dir / "timeseries"
    ts_dir.mkdir(parents=True, exist_ok=True)

    if dock_extract.is_symlink():
        raise ValueError(f"Refusing symlinked docking extraction dir: {dock_extract}")
    if dock_extract.exists():
        shutil.rmtree(dock_extract)
    extracted_dock_set = {p.resolve() for p in _safe_extract_tar(Path(args.docking_bundle).resolve(), dock_extract)}
    # Confirm uploaded docking summary matches bundle's internal summary byte-for-byte
    # (check exact filename first, falling back to canonical wave2_docking_summary.json for renamed local copies)
    bundle_dock_sum = _resolve_strict_no_symlink(dock_extract, docking_summary_path.name)
    if bundle_dock_sum is None or bundle_dock_sum not in extracted_dock_set or not bundle_dock_sum.is_file():
        bundle_dock_sum = _resolve_strict_no_symlink(dock_extract, "wave2_docking_summary.json")
    if (
        bundle_dock_sum is None
        or bundle_dock_sum not in extracted_dock_set
        or not bundle_dock_sum.is_file()
        or sha256_file(bundle_dock_sum) != docking_sha
    ):
        raise ValueError(
            f"Uploaded {docking_summary_path.name} does not match bundle internal summary byte-for-byte"
        )

    resolved_entries = _resolve_verified_pose_inputs(manifest, docking_summary, dock_extract)

    summary_path = Path(args.summary_out)
    if summary_path.is_symlink():
        raise ValueError(f"Refusing symlinked --summary-out path: {summary_path}")
    summary_path = summary_path.resolve()
    prev_md: dict[str, dict[str, Any]] = {}
    prev_elapsed = 0.0
    if args.resume:
        prev_md, prev_elapsed = _load_resumable_md_records(
            summary_path,
            bundle_dir,
            manifest_sha,
            docking_sha,
            expected_md_params=md_params,
            expected_entries=resolved_entries,
        )
        if prev_md:
            log(f"Resume mode: verified {len(prev_md)} prior Stage C trajectory(ies)")

    gpu_info = _detect_gpu_driver()
    versions = _ensure_openmm_deps(driver_major=gpu_info.get("driver_major"))

    results: list[dict[str, Any]] = []
    reused_count = 0

    def _checkpoint() -> dict[str, Any]:
        run_elapsed = round(time.monotonic() - start_mono, 2)
        unvisited = _count_unvisited_prior_md(manifest, results, prev_md)
        effective_reused = reused_count + unvisited
        total_elapsed = round(prev_elapsed + run_elapsed, 2) if (prev_elapsed and effective_reused > 0) else run_elapsed
        runtime_obs = {
            **gpu_info,
            **versions,
            "resumed_from_previous_run": bool(effective_reused > 0),
            "reused_trajectory_count": effective_reused,
        }
        doc = _build_md_checkpoint_doc(
            manifest=manifest,
            manifest_sha=manifest_sha,
            docking_sha=docking_sha,
            md_params=md_params,
            runtime_observed=runtime_obs,
            results=results,
            prev_md=prev_md,
            elapsed_seconds=total_elapsed,
        )
        _write_text_atomic(summary_path, json.dumps(doc, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
        return doc

    for entry in resolved_entries:
        if entry["id"] in prev_md:
            results.append(prev_md[entry["id"]])
            reused_count += 1
            log(f"[Stage C] Reusing verified trajectory for {entry['id']}")
            continue
        if time.monotonic() > deadline_mono:
            log(f"[Stage C] Skipping {entry['id']}: wall-clock budget ({max_wall}s) reached")
            results.append({"id": entry["id"], "role": entry["role"], "status": "skipped_wall_budget"})
            _checkpoint()
            continue
        log(f"[Stage C] Running {md_params['production_ns']} ns explicit-solvent MD for {entry['id']} ({entry['role']})")
        try:
            res = _run_single_md(
                entry,
                md_params,
                ts_dir,
                allow_cpu_fallback=args.allow_cpu_fallback,
                deadline_mono=deadline_mono,
            )
            log(
                f"[Stage C] Done {entry['id']}: platform={res.get('platform')} "
                f"elapsed={res.get('elapsed_seconds')}s "
                f"med_lig_rmsd={res.get('median_ligand_rmsd_tail_angstrom')}A "
                f"contact_ret={res.get('median_contact_retention_tail')}"
            )
        except _WallBudgetExceeded as exc:
            res = {"status": "skipped_wall_budget", "error": str(exc)[:400]}
            log(f"[Stage C] Wall budget reached mid-trajectory for {entry['id']}: {res['error']}")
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
        _checkpoint()

    final_doc = _checkpoint()
    bundle_out = Path(args.bundle_out)
    if bundle_out.is_symlink():
        raise ValueError(f"Refusing symlinked --bundle-out path: {bundle_out}")
    bundle_sha = _pack_md_bundle(
        bundle_dir,
        summary_path,
        bundle_out.resolve(),
        study_id=manifest["study_id"],
        epistemic_boundaries=final_doc["epistemic_boundaries"],
    )
    tally: dict[str, int] = {}
    for row in final_doc["trajectories"]:
        st = str(row.get("status") or "unknown")
        tally[st] = tally.get(st, 0) + 1
    print(
        "__COLAB_RUNTIME_OBSERVED__=" + json.dumps(final_doc["runtime_observed"], sort_keys=True, allow_nan=False),
        flush=True,
    )
    log(
        f"Finished MD run: tally={tally} MD summary={summary_path} "
        f"Bundle={args.bundle_out} (sha256={bundle_sha[:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
