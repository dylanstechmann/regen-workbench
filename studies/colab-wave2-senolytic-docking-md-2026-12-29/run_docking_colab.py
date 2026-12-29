#!/usr/bin/env python3
"""Colab GPU Wave 2 runner (Stages A & B): Vina + GNINA CNN redocking & control-aware cross-docking.

Intended to be executed on an ephemeral Colab GPU VM via:
  python3 tools/colab_dispatch.py run -s regen-w2-docking --gpu T4 --high-mem \\
    --script studies/colab-wave2-senolytic-docking-md-2026-12-29/run_docking_colab.py \\
    --upload studies/colab-wave2-senolytic-docking-md-2026-12-29/wave2_manifest.json:/content/wave2_manifest.json \\
    --upload data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz \\
    --download /content/wave2_docking_summary.json:wave2_docking_summary.json \\
    --download /content/wave2_docking_results.tar.gz:wave2_docking_results.tar.gz \\
    --out data/structures/colab-wave2-docking

Epistemic boundary: all poses, Vina affinities, GNINA CNNscore/CNNaffinity values,
and redocking RMSDs are in_silico_or_synthetic_only hypotheses, never measured
binding affinity, IC50/Ki/Kd, efficacy, safety, or biological confirmation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
MAX_TAR_MEMBERS = 256
MAX_TAR_TOTAL_BYTES = 128 * 1024 * 1024
MAX_TAR_MEMBER_BYTES = 32 * 1024 * 1024
GNINA_DOWNLOAD_TIMEOUT = 600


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


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _validate_manifest_basics(manifest: dict[str, Any]) -> None:
    for key in ("gnina_binary", "gnina_fallback_binary"):
        entry = manifest.get(key)
        if not isinstance(entry, dict):
            raise ValueError(f"Manifest missing {key}")
        if not isinstance(entry.get("url"), str) or not entry["url"].startswith("https://"):
            raise ValueError(f"Manifest {key}.url must be an https:// URL")
        if not _is_positive_int(entry.get("expected_bytes")):
            raise ValueError(f"Manifest {key}.expected_bytes must be a positive integer")
        if not _is_valid_hex64(entry.get("expected_sha256")):
            raise ValueError(f"Manifest {key}.expected_sha256 must be lowercase 64-hex")
    targets = manifest.get("native_redock_targets") or []
    if not targets:
        raise ValueError("Manifest native_redock_targets is empty")
    for target in targets:
        if not _is_valid_hex64(target.get("reference_sha256")):
            raise ValueError(f"Target {target.get('id')} has invalid reference_sha256")
        ref_cif = target.get("reference_cif") or ""
        if not ref_cif or "/" in ref_cif or "\\" in ref_cif or ":" in ref_cif or "\x00" in ref_cif:
            raise ValueError(f"Target {target.get('id')} has invalid reference_cif: {ref_cif!r}")
    compounds = (manifest.get("bclxl_cross_docking_panel") or {}).get("compounds") or []
    if not compounds:
        raise ValueError("Manifest bclxl_cross_docking_panel.compounds is empty")


def _safe_extract_tar(
    archive: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_total_bytes: int = MAX_TAR_TOTAL_BYTES,
    max_member_bytes: int = MAX_TAR_MEMBER_BYTES,
) -> list[Path]:
    """Safely extract regular files from a tar archive with streaming member/byte caps."""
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


def _extract_and_verify_pdb_refs(archive: Path, dest_dir: Path, targets: list[dict[str, Any]]) -> dict[str, Path]:
    _safe_extract_tar(archive, dest_dir)
    verified: dict[str, Path] = {}
    for target in targets:
        fname = target["reference_cif"]
        expected = target["reference_sha256"]
        if not _is_valid_hex64(expected):
            raise ValueError(f"Invalid reference_sha256 for {target['id']}")
        candidate = (dest_dir / fname).resolve()
        if candidate.parent != dest_dir.resolve() or not candidate.is_file() or candidate.is_symlink():
            raise FileNotFoundError(f"Missing expected PDB reference {fname} for {target['id']}")
        actual = sha256_file(candidate)
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {fname}: expected {expected}, got {actual}")
        verified[target["id"]] = candidate
    return verified


def _detect_gpu_driver() -> dict[str, Any]:
    info: dict[str, Any] = {"gpu": "unknown", "driver_version": None, "driver_major": None}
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
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def _select_gnina_spec(manifest: dict[str, Any], driver_major: int | None, force_fallback: bool = False) -> dict[str, Any]:
    primary = manifest["gnina_binary"]
    fallback = manifest["gnina_fallback_binary"]
    if force_fallback:
        return fallback
    min_primary = int(primary.get("min_cuda_driver_major", 570))
    if driver_major is not None and driver_major < min_primary:
        log(f"Detected CUDA driver major {driver_major} < {min_primary}; selecting fallback GNINA {fallback['version']}")
        return fallback
    return primary


def _ensure_gnina_binary(spec: dict[str, Any], bin_dir: Path) -> tuple[Path, str]:
    """Download and verify exact byte size + 64-hex SHA-256 of pinned GNINA binary."""
    url = spec["url"]
    expected_bytes = spec["expected_bytes"]
    expected_sha256 = spec["expected_sha256"]
    if not _is_positive_int(expected_bytes) or not _is_valid_hex64(expected_sha256):
        raise ValueError("GNINA binary spec must have positive expected_bytes and 64-hex expected_sha256")
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / Path(spec["filename"]).name
    if target.is_file() and not target.is_symlink():
        if target.stat().st_size == expected_bytes and sha256_file(target) == expected_sha256:
            target.chmod(target.stat().st_mode | stat.S_IXUSR)
            log(f"Verified cached GNINA binary {target.name} ({expected_bytes} B, sha256={expected_sha256[:16]}...)")
            return target, expected_sha256

    tmp = bin_dir / f".{target.name}.download"
    if tmp.exists():
        tmp.unlink()
    log(f"Downloading GNINA {spec['version']} ({expected_bytes} B) from {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "regen-workbench-wave2/1.0"})
    written = 0
    digest = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=GNINA_DOWNLOAD_TIMEOUT) as resp, tmp.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            written += len(chunk)
            if written > expected_bytes:
                raise ValueError(f"Downloaded GNINA exceeded expected_bytes ({expected_bytes})")
            digest.update(chunk)
            fh.write(chunk)
    actual_sha = digest.hexdigest()
    if written != expected_bytes:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"GNINA byte size mismatch: expected {expected_bytes}, got {written}")
    if actual_sha != expected_sha256:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"GNINA SHA-256 mismatch: expected {expected_sha256}, got {actual_sha}")
    tmp.replace(target)
    target.chmod(target.stat().st_mode | stat.S_IXUSR)
    log(f"Verified GNINA binary {target.name} (sha256={actual_sha[:16]}...)")
    return target, actual_sha


def _ensure_python_deps() -> dict[str, str]:
    """Install RDKit and Biopython on Colab VM if absent and return exact versions."""
    needed = []
    for mod, pkg in (("rdkit", "rdkit==2026.3.6"), ("Bio", "biopython")):
        try:
            __import__(mod)
        except ImportError:
            needed.append(pkg)
    if needed:
        log(f"Installing Python packages: {', '.join(needed)}")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", *needed],
            check=True,
            timeout=600,
        )
    import Bio
    from rdkit import rdBase
    return {
        "python_version": sys.version.split()[0],
        "rdkit_version": rdBase.rdkitVersion,
        "biopython_version": Bio.__version__,
    }


def _prepare_receptor_and_native_ligand(
    cif_path: Path,
    chain_id: str,
    ligand_ccd: str,
    ligand_smiles: str,
    out_receptor_pdb: Path,
    out_native_sdf: Path,
) -> dict[str, Any]:
    """Extract clean protein chain PDB + template-bond-ordered native ligand SDF in shared frame."""
    from Bio.PDB import MMCIFParser, PDBIO, Select
    from rdkit import Chem
    from rdkit.Chem import AllChem

    parser = MMCIFParser(QUIET=True)
    structure = parser.get_structure("rec", str(cif_path))
    model = next(structure.get_models())
    if chain_id not in model:
        raise ValueError(f"Chain {chain_id!r} not found in {cif_path.name}")

    class ProteinChainSelect(Select):
        def accept_chain(self, chain):
            return chain.id == chain_id

        def accept_residue(self, residue):
            return residue.id[0] == " "

        def accept_atom(self, atom):
            return atom.get_altloc() in (" ", "A", "1")

    # Find native ligand residue matching CCD code on chain_id (or largest copy)
    lig_candidates = [
        res for res in model[chain_id]
        if res.id[0] != " " and res.get_resname().strip() == ligand_ccd
    ]
    if not lig_candidates:
        # Fallback: search any chain in model 0 if ligand assigned separate auth chain
        for ch in model:
            for res in ch:
                if res.id[0] != " " and res.get_resname().strip() == ligand_ccd:
                    lig_candidates.append(res)
    if not lig_candidates:
        raise ValueError(f"Ligand CCD {ligand_ccd!r} not found in {cif_path.name}")
    native_res = max(lig_candidates, key=lambda r: len(list(r.get_atoms())))
    native_chain_id = native_res.get_parent().id

    out_receptor_pdb.parent.mkdir(parents=True, exist_ok=True)
    io = PDBIO()
    io.set_structure(model)
    io.save(str(out_receptor_pdb), ProteinChainSelect())

    class ExactLigandSelect(Select):
        def accept_chain(self, chain):
            return chain.id == native_chain_id

        def accept_residue(self, residue):
            return residue is native_res

        def accept_atom(self, atom):
            return atom.get_altloc() in (" ", "A", "1")

    tmp_lig_pdb = out_native_sdf.with_suffix(".tmp.pdb")
    io.save(str(tmp_lig_pdb), ExactLigandSelect())
    raw_mol = Chem.MolFromPDBFile(str(tmp_lig_pdb), sanitize=False, removeHs=True)
    tmp_lig_pdb.unlink(missing_ok=True)
    if raw_mol is None:
        raise ValueError(f"RDKit failed to parse extracted native ligand {ligand_ccd} from {cif_path.name}")

    template = Chem.MolFromSmiles(ligand_smiles)
    if template is None:
        raise ValueError(f"Invalid canonical SMILES for native ligand {ligand_ccd}")
    template = Chem.RemoveHs(template)
    bond_order_assigned = False
    try:
        assigned = AllChem.AssignBondOrdersFromTemplate(template, raw_mol)
        Chem.SanitizeMol(assigned)
        mol_to_write = assigned
        bond_order_assigned = True
    except Exception:
        Chem.SanitizeMol(raw_mol)
        mol_to_write = raw_mol

    mol_to_write.SetProp("_Name", f"{cif_path.stem}_{ligand_ccd}_native")
    writer = Chem.SDWriter(str(out_native_sdf))
    writer.write(mol_to_write)
    writer.close()

    return {
        "receptor_pdb": out_receptor_pdb.name,
        "receptor_pdb_sha256": sha256_file(out_receptor_pdb),
        "native_ligand_sdf": out_native_sdf.name,
        "native_ligand_sdf_sha256": sha256_file(out_native_sdf),
        "native_ligand_heavy_atoms": int(mol_to_write.GetNumHeavyAtoms()),
        "bond_order_assigned_from_smiles": bond_order_assigned,
    }


def _smiles_to_3d_sdf(smiles: str, compound_id: str, out_sdf: Path, seed: int = 42) -> dict[str, Any]:
    """Build deterministic 3D conformer SDF + compute RDKit descriptors for MW-confounder audit."""
    from rdkit import Chem
    from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES for {compound_id}")
    descriptors = {
        "mol_weight": round(float(Descriptors.MolWt(mol)), 3),
        "exact_mol_wt": round(float(Descriptors.ExactMolWt(mol)), 3),
        "clogp": round(float(Descriptors.MolLogP(mol)), 3),
        "tpsa": round(float(Descriptors.TPSA(mol)), 3),
        "hbd": int(rdMolDescriptors.CalcNumHBD(mol)),
        "hba": int(rdMolDescriptors.CalcNumHBA(mol)),
        "rotatable_bonds": int(rdMolDescriptors.CalcNumRotatableBonds(mol)),
        "heavy_atoms": int(mol.GetNumHeavyAtoms()),
    }
    mol_h = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = int(seed)
    params.useSmallRingTorsions = True
    status = AllChem.EmbedMolecule(mol_h, params)
    if status != 0:
        params.useRandomCoords = True
        status = AllChem.EmbedMolecule(mol_h, params)
        if status != 0:
            raise RuntimeError(f"RDKit 3D embedding failed for {compound_id}")
    try:
        AllChem.MMFFOptimizeMolecule(mol_h, maxIters=500)
    except Exception:
        AllChem.UFFOptimizeMolecule(mol_h, maxIters=500)
    mol_h.SetProp("_Name", compound_id)
    out_sdf.parent.mkdir(parents=True, exist_ok=True)
    writer = Chem.SDWriter(str(out_sdf))
    writer.write(mol_h)
    writer.close()
    return {
        "input_sdf": out_sdf.name,
        "input_sdf_sha256": sha256_file(out_sdf),
        "descriptors": descriptors,
    }


def _parse_gnina_sdf_scores(docked_sdf: Path) -> list[dict[str, float]]:
    """Read minimizedAffinity (Vina), CNNscore, and CNNaffinity from docked SDF properties."""
    from rdkit import Chem

    suppl = Chem.SDMolSupplier(str(docked_sdf), removeHs=True, sanitize=True, strictParsing=False)
    modes: list[dict[str, float]] = []
    for idx, mol in enumerate(suppl):
        if mol is None:
            continue
        props = mol.GetPropsAsDict()
        entry: dict[str, Any] = {"mode_index": idx}
        for src_key, dst_key in (
            ("minimizedAffinity", "vina_affinity_kcal_mol"),
            ("CNNscore", "cnn_score"),
            ("CNNaffinity", "cnn_affinity"),
        ):
            val = props.get(src_key)
            if val is not None:
                fval = float(val)
                if math.isfinite(fval):
                    entry[dst_key] = round(fval, 6)
        modes.append(entry)
    return modes


def _compute_pose_rmsd(docked_sdf: Path, native_sdf: Path, mode_index: int = 0) -> tuple[float | None, str]:
    """Compute symmetry-aware heavy-atom in-place RMSD (shared receptor coordinate frame)."""
    from rdkit import Chem
    from rdkit.Chem import rdMolAlign

    probe_suppl = Chem.SDMolSupplier(str(docked_sdf), removeHs=True, sanitize=True)
    ref_suppl = Chem.SDMolSupplier(str(native_sdf), removeHs=True, sanitize=True)
    if mode_index >= len(probe_suppl) or len(ref_suppl) == 0:
        return None, "missing_pose_or_reference"
    probe = probe_suppl[mode_index]
    ref = ref_suppl[0]
    if probe is None or ref is None:
        return None, "invalid_sdf_record"
    for m in (probe, ref):
        for atom in m.GetAtoms():
            atom.SetAtomMapNum(0)
    try:
        rmsd = float(rdMolAlign.CalcRMS(probe, ref, maxMatches=10000))
        return round(rmsd, 4), "computed"
    except Exception as exc:
        return None, f"unavailable:{type(exc).__name__}"


def _run_gnina_dock(
    gnina_bin: Path,
    receptor_pdb: Path,
    autobox_ligand_sdf: Path,
    ligand_sdf: Path,
    out_sdf: Path,
    params: dict[str, Any],
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    out_sdf.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(gnina_bin),
        "--receptor", str(receptor_pdb),
        "--ligand", str(ligand_sdf),
        "--autobox_ligand", str(autobox_ligand_sdf),
        "--autobox_add", str(params.get("autobox_add_angstrom", 6.0)),
        "--exhaustiveness", str(params.get("exhaustiveness", 16)),
        "--num_modes", str(params.get("num_modes", 9)),
        "--seed", str(params.get("seed", 42)),
        "--cnn_scoring", str(params.get("cnn_scoring", "rescore")),
        "--out", str(out_sdf),
    ]
    t0 = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
    elapsed = round(time.monotonic() - t0, 3)
    if proc.returncode != 0 or not out_sdf.is_file() or out_sdf.stat().st_size == 0:
        err_tail = (proc.stderr or proc.stdout or "").strip()[-400:]
        return {
            "status": "error",
            "returncode": proc.returncode,
            "elapsed_seconds": elapsed,
            "error": err_tail or "gnina produced empty output",
        }
    modes = _parse_gnina_sdf_scores(out_sdf)
    if not modes:
        return {
            "status": "error",
            "returncode": proc.returncode,
            "elapsed_seconds": elapsed,
            "error": "No valid docked poses parsed from SDF",
        }
    best_vina = min(
        (m for m in modes if "vina_affinity_kcal_mol" in m),
        key=lambda m: m["vina_affinity_kcal_mol"],
        default=modes[0],
    )
    best_cnn_score = max(
        (m for m in modes if "cnn_score" in m),
        key=lambda m: m["cnn_score"],
        default=modes[0],
    )
    best_cnn_aff = max(
        (m for m in modes if "cnn_affinity" in m),
        key=lambda m: m["cnn_affinity"],
        default=modes[0],
    )
    return {
        "status": "ok",
        "elapsed_seconds": elapsed,
        "pose_sdf": out_sdf.name,
        "pose_sdf_sha256": sha256_file(out_sdf),
        "num_modes_returned": len(modes),
        "top_pose_index": int(best_cnn_score["mode_index"]),
        "vina_best_mode_index": int(best_vina["mode_index"]),
        "vina_affinity_kcal_mol": best_vina.get("vina_affinity_kcal_mol"),
        "cnn_score": best_cnn_score.get("cnn_score"),
        "cnn_affinity": best_cnn_aff.get("cnn_affinity"),
        "top_cnn_pose_vina_kcal_mol": best_cnn_score.get("vina_affinity_kcal_mol"),
        "top_cnn_pose_cnn_affinity": best_cnn_score.get("cnn_affinity"),
        "modes": modes,
    }


def _pack_results_bundle(bundle_dir: Path, summary_path: Path, out_tar: Path) -> str:
    bundle_copy = bundle_dir / summary_path.name
    shutil.copyfile(summary_path, bundle_copy)
    tmp_tar = out_tar.with_suffix(".tmp.tar.gz")
    with tarfile.open(tmp_tar, "w:gz") as tf:
        for fp in sorted(bundle_dir.rglob("*")):
            if fp.is_file() and not fp.is_symlink():
                tf.add(fp, arcname=fp.relative_to(bundle_dir).as_posix())
    tmp_tar.replace(out_tar)
    return sha256_file(out_tar)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Colab Wave 2 Vina + GNINA CNN docking runner")
    parser.add_argument("--manifest", default="/content/wave2_manifest.json")
    parser.add_argument("--pdb-refs-tar", default="/content/pdb_refs.tar.gz")
    parser.add_argument("--work-dir", default="/content/wave2_docking_work")
    parser.add_argument("--summary-out", default="/content/wave2_docking_summary.json")
    parser.add_argument("--bundle-out", default="/content/wave2_docking_results.tar.gz")
    parser.add_argument("--force-fallback-gnina", action="store_true")
    parser.add_argument("--max-wall-seconds", type=int, default=None)
    args = parser.parse_args(argv)

    start_mono = time.monotonic()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_manifest_basics(manifest)
    manifest_sha = sha256_file(manifest_path)

    docking_params = dict(manifest.get("docking_params") or {})
    max_wall = int(args.max_wall_seconds or docking_params.get("max_wall_seconds", 2400))
    work_dir = Path(args.work_dir).resolve()
    refs_dir = work_dir / "pdb_refs"
    bundle_dir = work_dir / "bundle"
    receptors_dir = bundle_dir / "receptors"
    native_dir = bundle_dir / "native_ligands"
    inputs_dir = work_dir / "ligand_inputs_3d"
    redock_dir = bundle_dir / "native_redock_poses"
    cross_dir = bundle_dir / "cross_dock_poses"
    for d in (refs_dir, receptors_dir, native_dir, inputs_dir, redock_dir, cross_dir):
        d.mkdir(parents=True, exist_ok=True)

    gpu_info = _detect_gpu_driver()
    py_versions = _ensure_python_deps()
    gnina_spec = _select_gnina_spec(manifest, gpu_info.get("driver_major"), force_fallback=args.force_fallback_gnina)
    gnina_bin, gnina_sha = _ensure_gnina_binary(gnina_spec, work_dir / "bin")
    gnina_ver_out = subprocess.run([str(gnina_bin), "--version"], capture_output=True, text=True, timeout=30, check=False)

    verified_cifs = _extract_and_verify_pdb_refs(Path(args.pdb_refs_tar).resolve(), refs_dir, manifest["native_redock_targets"])
    log(f"Verified {len(verified_cifs)} experimental PDB references from {args.pdb_refs_tar}")

    # Stage A: Prepare receptors + native ligands and run native co-crystal redocking
    prepared_receptors: dict[str, dict[str, Any]] = {}
    native_redock_results: list[dict[str, Any]] = []
    rmsd_thresh = float(docking_params.get("redock_rmsd_threshold_angstrom", 2.0))

    for target in manifest["native_redock_targets"]:
        tid = target["id"]
        if time.monotonic() - start_mono > max_wall:
            native_redock_results.append({"id": tid, "status": "skipped_wall_budget"})
            continue
        rec_pdb = receptors_dir / f"{tid}_receptor.pdb"
        nat_sdf = native_dir / f"{tid}_native.sdf"
        prep = _prepare_receptor_and_native_ligand(
            verified_cifs[tid],
            target["receptor_chain"],
            target["ligand_ccd"],
            target["ligand_smiles"],
            rec_pdb,
            nat_sdf,
        )
        prepared_receptors[tid] = {
            **prep,
            "receptor_pdb_path": rec_pdb,
            "native_sdf_path": nat_sdf,
        }
        lig_in_sdf = inputs_dir / f"{tid}_{target['compound_id']}_in.sdf"
        lig_meta = _smiles_to_3d_sdf(target["ligand_smiles"], target["compound_id"], lig_in_sdf, seed=int(docking_params.get("seed", 42)))
        out_pose_sdf = redock_dir / f"{tid}_redock.sdf"
        log(f"[Stage A] Native redocking {tid} ({target['pdb_id']} / {target['ligand_ccd']})")
        dock_res = _run_gnina_dock(gnina_bin, rec_pdb, nat_sdf, lig_in_sdf, out_pose_sdf, docking_params)
        if dock_res["status"] == "ok":
            rmsd_cnn, rmsd_cnn_status = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=dock_res["top_pose_index"])
            rmsd_vina, rmsd_vina_status = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=dock_res["vina_best_mode_index"])
            best_any = None
            for m in dock_res["modes"]:
                r_i, _ = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=int(m["mode_index"]))
                if r_i is not None and (best_any is None or r_i < best_any):
                    best_any = r_i
            dock_res.update({
                "pose_sdf_rel": f"native_redock_poses/{out_pose_sdf.name}",
                "native_sdf_rel": f"native_ligands/{nat_sdf.name}",
                "receptor_pdb_rel": f"receptors/{rec_pdb.name}",
                "rmsd_top_cnn_angstrom": rmsd_cnn,
                "rmsd_top_cnn_status": rmsd_cnn_status,
                "rmsd_top_vina_angstrom": rmsd_vina,
                "rmsd_top_vina_status": rmsd_vina_status,
                "rmsd_best_of_modes_angstrom": best_any,
                "within_2a_top_cnn": bool(rmsd_cnn is not None and rmsd_cnn <= rmsd_thresh),
                "within_2a_top_vina": bool(rmsd_vina is not None and rmsd_vina <= rmsd_thresh),
            })
        native_redock_results.append({
            "id": tid,
            "pdb_id": target["pdb_id"],
            "target_family": target["target_family"],
            "ligand_ccd": target["ligand_ccd"],
            "compound_id": target["compound_id"],
            "reference_sha256": target["reference_sha256"],
            "preparation": prep,
            "descriptors": lig_meta["descriptors"],
            **dock_res,
        })

    # Stage B: Control-aware 12-compound BCL-xL cross-docking across both 4QNQ & 2YXJ pockets
    panel = manifest["bclxl_cross_docking_panel"]
    panel_inputs: dict[str, dict[str, Any]] = {}
    for comp in panel["compounds"]:
        cid = comp["compound_id"]
        in_sdf = inputs_dir / f"panel_{cid}_in.sdf"
        meta = _smiles_to_3d_sdf(comp["smiles"], cid, in_sdf, seed=int(docking_params.get("seed", 42)))
        panel_inputs[cid] = {**meta, "sdf_path": in_sdf}

    cross_docking: dict[str, list[dict[str, Any]]] = {}
    for rec_tid in panel["receptor_target_ids"]:
        rec_info = prepared_receptors.get(rec_tid)
        if rec_info is None:
            raise RuntimeError(f"Receptor {rec_tid} was not prepared in Stage A")
        rows: list[dict[str, Any]] = []
        for comp in panel["compounds"]:
            cid = comp["compound_id"]
            if time.monotonic() - start_mono > max_wall:
                rows.append({"compound_id": cid, "role": comp["role"], "status": "skipped_wall_budget"})
                continue
            out_sdf = cross_dir / f"{rec_tid}__{cid}.sdf"
            log(f"[Stage B] Cross-docking {cid} ({comp['role']}) into {rec_tid}")
            dock_res = _run_gnina_dock(
                gnina_bin,
                rec_info["receptor_pdb_path"],
                rec_info["native_sdf_path"],
                panel_inputs[cid]["sdf_path"],
                out_sdf,
                docking_params,
            )
            if dock_res["status"] == "ok":
                dock_res["pose_sdf_rel"] = f"cross_dock_poses/{out_sdf.name}"
                dock_res["receptor_pdb_rel"] = f"receptors/{rec_info['receptor_pdb_path'].name}"
            rows.append({
                "compound_id": cid,
                "role": comp["role"],
                "pubchem_cid": comp["pubchem_cid"],
                "assay_id": comp["assay_id"],
                "label_source": comp["label_source"],
                "descriptors": panel_inputs[cid]["descriptors"],
                **dock_res,
            })
        cross_docking[rec_tid] = rows

    summary = {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "docking_vina_gnina",
        "completed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_seconds": round(time.monotonic() - start_mono, 2),
        "wave2_manifest_sha256": manifest_sha,
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "runtime_observed": {
            **gpu_info,
            **py_versions,
            "gnina_version_spec": gnina_spec["version"],
            "gnina_binary_name": gnina_spec["filename"],
            "gnina_binary_sha256": gnina_sha,
            "gnina_cli_version": (gnina_ver_out.stdout or gnina_ver_out.stderr or "").strip()[:200],
        },
        "docking_params": docking_params,
        "native_redock": native_redock_results,
        "bclxl_cross_docking": cross_docking,
    }
    summary_path = Path(args.summary_out).resolve()
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True, allow_nan=False) + "\n", encoding="utf-8")
    bundle_sha = _pack_results_bundle(bundle_dir, summary_path, Path(args.bundle_out).resolve())
    log(f"Done! Summary={summary_path} Bundle={args.bundle_out} (sha256={bundle_sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
