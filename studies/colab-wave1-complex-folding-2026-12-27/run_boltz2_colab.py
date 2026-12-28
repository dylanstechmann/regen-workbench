#!/usr/bin/env python3
"""Reproducible Colab A100 80 GB runner for open-weight Boltz-2 Wave 1 benchmarks & BCL-xL panel.

Expected uploaded files under /content/:
  - /content/targets_manifest.json
  - /content/structure_compare.py
  - /content/pdb_refs.tar.gz
  - (optional) /content/of3_exploratory_refs.tar.gz (OpenFold3 .cif predictions for cross-model
    agreement checks on exploratory non-crystallized complexes)

Outputs written under /content/:
  - /content/boltz2_wave1_summary.json
  - /content/boltz2_wave1_results.tar.gz (contains list-shaped manifest.json, .cif structures,
    confidence/affinity JSONs, structure_compare.py reports, and summary)

Strictly permissive MIT open weights (jwohlwend/boltz) on public PDB/UniProt sequences and public
PubChem SMILES only. Predicted affinities are in-silico surrogates, never measured IC50/Ki/Kd.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import platform
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONTENT = Path("/content")
MANIFEST_PATH = CONTENT / "targets_manifest.json"
REFS_TAR = CONTENT / "pdb_refs.tar.gz"
REFS_DIR = CONTENT / "pdb_refs"
OF3_EXP_TAR = CONTENT / "of3_exploratory_refs.tar.gz"
OF3_EXP_DIR = CONTENT / "of3_exploratory_refs"
WORK_DIR = CONTENT / "boltz2-work"
BUNDLE_DIR = CONTENT / "boltz2_wave1_results"
BUNDLE_TAR = CONTENT / "boltz2_wave1_results.tar.gz"
SUMMARY_OUT = CONTENT / "boltz2_wave1_summary.json"


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}Z] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    log("RUN: " + " ".join(cmd))
    cp = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if check and cp.returncode != 0:
        log("STDOUT tail:\n" + cp.stdout[-2500:])
        log("STDERR tail:\n" + cp.stderr[-2500:])
        raise RuntimeError(f"Command failed ({cp.returncode}): {' '.join(cmd)}")
    return cp


def _safe_extract_tar(tar_path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "r:gz") as tf:
        for member in tf.getmembers():
            if (
                member.issym()
                or member.islnk()
                or not (member.isfile() or member.isdir())
                or "\\" in member.name
                or member.name.startswith("/")
                or ".." in Path(member.name).parts
            ):
                raise RuntimeError(f"Unsafe tar member in {tar_path}: {member.name}")
        if sys.version_info >= (3, 12):
            tf.extractall(dest, filter="data")
        else:
            tf.extractall(dest)


def _extract_refs(manifest: dict[str, Any]) -> dict[str, Path]:
    _safe_extract_tar(REFS_TAR, REFS_DIR)
    refs: dict[str, Path] = {}
    for target in manifest["structural_targets"]:
        ref_name = target.get("reference_cif")
        if not ref_name:
            continue
        ref_path = REFS_DIR / ref_name
        if not ref_path.is_file():
            raise RuntimeError(f"Missing extracted reference CIF: {ref_path}")
        expected_sha = target.get("reference_sha256")
        actual_sha = sha256_file(ref_path)
        if expected_sha and actual_sha != expected_sha:
            raise RuntimeError(f"Reference CIF SHA-256 mismatch for {ref_name}: {actual_sha} != {expected_sha}")
        refs[ref_name] = ref_path
    return refs


BOLTZ_VENV = CONTENT / "boltz_venv"
BOLTZ_BIN = "boltz"
BOLTZ_PYTHON = sys.executable
USE_NO_KERNELS = False


def _install_boltz2() -> dict[str, str]:
    global BOLTZ_BIN, BOLTZ_PYTHON, USE_NO_KERNELS
    # Check GPU compute capability first so we know whether cuEquivariance kernels (sm_80+) apply.
    cc_major = 8
    try:
        import torch as _t
        if _t.cuda.is_available():
            cc_major = _t.cuda.get_device_capability(0)[0]
    except Exception:
        pass
    USE_NO_KERNELS = cc_major < 8
    pkg_spec = "boltz" if USE_NO_KERNELS else "boltz[cuda]"
    log(f"GPU cc_major={cc_major} -> installing {pkg_spec} (no_kernels={USE_NO_KERNELS})")

    # Install biopython + rdkit in outer interpreter for structure_compare.py and ligand RMSD;
    # boltz requires Python <3.13, so create an isolated Python 3.12 venv via uv when on 3.13+.
    run_cmd([sys.executable, "-m", "pip", "install", "-q", "biopython", "pyyaml", "uv"])
    run_cmd([sys.executable, "-m", "pip", "install", "-q", "rdkit"], check=False)
    if sys.version_info >= (3, 13):
        log(f"Outer Python is {platform.python_version()} (>=3.13); creating Python 3.12 venv via uv for boltz...")
        run_cmd(["uv", "venv", "--python", "3.12", str(BOLTZ_VENV)])
        BOLTZ_PYTHON = str(BOLTZ_VENV / "bin" / "python")
        BOLTZ_BIN = str(BOLTZ_VENV / "bin" / "boltz")
        run_cmd(["uv", "pip", "install", "--python", BOLTZ_PYTHON, pkg_spec, "biopython", "pyyaml"])
    else:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec, "biopython", "pyyaml"])
        BOLTZ_PYTHON = sys.executable
        BOLTZ_BIN = "boltz"

    cp = run_cmd([
        BOLTZ_PYTHON,
        "-c",
        (
            "import importlib.metadata, json, platform, torch; "
            "pkgs = ('boltz', 'torch', 'biopython', 'rdkit', 'numpy', 'cuequivariance_torch'); "
            "out = {}; "
            "\nfor p in pkgs:\n"
            "  try: out[p] = importlib.metadata.version(p)\n"
            "  except importlib.metadata.PackageNotFoundError: out[p] = 'not_installed'\n"
            "out['boltz_python'] = platform.python_version(); "
            "out['torch_cuda_available'] = str(torch.cuda.is_available()); "
            "out['torch_cuda_version'] = str(torch.version.cuda); "
            "out['gpu_cc'] = str(torch.cuda.get_device_capability(0)) if torch.cuda.is_available() else 'none'; "
            "print(json.dumps(out, sort_keys=True))"
        ),
    ])
    versions: dict[str, str] = json.loads(cp.stdout.strip().splitlines()[-1])
    log("Installed boltz2 env packages: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside Boltz-2 Python environment: {versions}")
    return versions


def _yaml_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _write_boltz_yaml(
    yaml_path: Path,
    chains: list[dict[str, Any]],
    *,
    msa_mode: str = "server",
    msa_file: Path | None = None,
    affinity_binder: str | None = None,
) -> None:
    lines = ["version: 1", "sequences:"]
    for ch in chains:
        mtype = ch["molecule_type"]
        cid = ch["chain_id"]
        if mtype == "protein":
            lines.append("  - protein:")
            lines.append(f"      id: {cid}")
            lines.append(f"      sequence: {ch['sequence']}")
            if msa_mode == "empty":
                lines.append("      msa: empty")
            elif msa_file is not None:
                lines.append(f"      msa: {msa_file}")
        elif mtype == "ligand":
            lines.append("  - ligand:")
            lines.append(f"      id: {cid}")
            if "ccd" in ch:
                lines.append(f"      ccd: {ch['ccd']}")
            elif "smiles" in ch:
                lines.append(f"      smiles: {_yaml_quote(ch['smiles'])}")
    if affinity_binder:
        lines.append("properties:")
        lines.append("  - affinity:")
        lines.append(f"      binder: {affinity_binder}")
    yaml_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _compute_ligand_rmsd_in_receptor_frame(
    ref_cif: Path,
    pred_cif: Path,
    *,
    ref_chain: str,
    pred_chain: str,
    ligand_ccd: str,
    min_coverage: float,
    min_identity: float,
) -> dict[str, Any]:
    import numpy as np
    from Bio.PDB import Superimposer
    sys.path.insert(0, str(CONTENT))
    import structure_compare as sc

    _, ref_seq, ref_res, _ = sc._protein_chain(ref_cif, ref_chain, 0)
    _, pred_seq, pred_res, _ = sc._protein_chain(pred_cif, pred_chain, 0)
    _, ca_pairs = sc._align_chains(ref_seq, pred_seq, ref_res, pred_res, min_identity, min_coverage)
    sup = Superimposer()
    sup.set_atoms([p[2] for p in ca_pairs], [p[3] for p in ca_pairs])
    rot, tran = sup.rotran

    ref_struct = sc._load_structure(ref_cif)[0]
    pred_struct = sc._load_structure(pred_cif)[0]
    ref_ca_center = np.mean([p[2].get_coord() for p in ca_pairs], axis=0)

    def _find_ligands(model, resname_hint: str | None) -> list[tuple[str, Any]]:
        found = []
        for ch in model.get_chains():
            for res in ch.get_residues():
                if res.id[0] == " " or res.resname.strip() in {"HOH", "WAT"}:
                    continue
                if resname_hint is None or res.resname.strip().upper() == resname_hint.upper():
                    heavy = [a for a in res.get_atoms() if (a.element or "").strip().upper() != "H"]
                    if len(heavy) >= 5:
                        found.append((ch.id, res))
        return found

    ref_ligs = _find_ligands(ref_struct, ligand_ccd)
    if not ref_ligs:
        return {"status": "reference_ligand_not_found", "ligand_ccd": ligand_ccd}

    def _res_centroid(res) -> np.ndarray:
        coords = [a.get_coord() for a in res.get_atoms() if (a.element or "").strip().upper() != "H"]
        return np.mean(coords, axis=0)

    ref_lig_chain, ref_lig = min(ref_ligs, key=lambda item: float(np.linalg.norm(_res_centroid(item[1]) - ref_ca_center)))
    pred_ligs = _find_ligands(pred_struct, ligand_ccd) or _find_ligands(pred_struct, None)
    if not pred_ligs:
        return {"status": "predicted_ligand_not_found", "ligand_ccd": ligand_ccd}
    pred_lig_chain, pred_lig = pred_ligs[0]

    ref_atoms = {a.get_name().strip(): a.get_coord() for a in ref_lig.get_atoms() if (a.element or "").strip().upper() != "H"}
    pred_atoms = {a.get_name().strip(): (a.get_coord() @ rot + tran) for a in pred_lig.get_atoms() if (a.element or "").strip().upper() != "H"}

    common_names = sorted(set(ref_atoms) & set(pred_atoms))
    name_rmsd = None
    if len(common_names) >= 5:
        sq = [float(np.sum((ref_atoms[n] - pred_atoms[n]) ** 2)) for n in common_names]
        name_rmsd = round(math.sqrt(sum(sq) / len(sq)), 4)

    ref_center = np.mean(list(ref_atoms.values()), axis=0)
    pred_center = np.mean(list(pred_atoms.values()), axis=0)
    centroid_dist = round(float(np.linalg.norm(ref_center - pred_center)), 4)

    sym_rmsd = None
    sym_method = None
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolAlign

        def _res_to_rdkit_mol(res, transform=False):
            lines = []
            for idx, atom in enumerate(
                [a for a in res.get_atoms() if (a.element or "").strip().upper() != "H"], start=1
            ):
                coord = (atom.get_coord() @ rot + tran) if transform else atom.get_coord()
                elem = (atom.element or "C").strip().rjust(2)
                aname = atom.get_name().strip()[:4].ljust(4)
                lines.append(
                    f"HETATM{idx:5d} {aname} LIG A   1    {coord[0]:8.3f}{coord[1]:8.3f}{coord[2]:8.3f}  1.00  0.00          {elem}\n"
                )
            lines.append("END\n")
            return Chem.MolFromPDBBlock("".join(lines), sanitize=False, removeHs=True, proximityBonding=True)

        m_ref = _res_to_rdkit_mol(ref_lig, transform=False)
        m_pred = _res_to_rdkit_mol(pred_lig, transform=True)
        if m_ref is not None and m_pred is not None and m_ref.GetNumAtoms() == m_pred.GetNumAtoms():
            Chem.SanitizeMol(m_ref, sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES)
            Chem.SanitizeMol(m_pred, sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES)
            sym_rmsd = round(float(rdMolAlign.CalcRMS(m_pred, m_ref, maxMatches=10000)), 4)
            sym_method = "rdkit_proximity_bonding_symmetry_aware_in_place"
    except Exception:
        pass

    return {
        "status": "computed" if (name_rmsd is not None or sym_rmsd is not None) else "centroid_only",
        "ligand_ccd": ligand_ccd,
        "reference_ligand_chain": ref_lig_chain,
        "predicted_ligand_chain": pred_lig_chain,
        "reference_heavy_atoms": len(ref_atoms),
        "predicted_heavy_atoms": len(pred_atoms),
        "matched_atom_names": len(common_names),
        "atom_name_heavy_rmsd_angstrom": name_rmsd,
        "symmetry_aware_heavy_rmsd_angstrom": sym_rmsd,
        "symmetry_method": sym_method,
        "centroid_distance_angstrom": centroid_dist,
        "note": "Computed in reference receptor C-alpha frame without ligand alignment; geometric hypothesis check only.",
    }


def _collect_boltz_weights() -> list[dict[str, Any]]:
    cache_dir = Path.home() / ".boltz"
    weights = []
    if cache_dir.is_dir():
        for p in sorted(cache_dir.glob("*.ckpt")):
            weights.append({"filename": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    return weights


def _run_boltz_predict(
    input_path: Path,
    out_dir: Path,
    *,
    use_msa_server: bool,
    seed: int = 42,
    diffusion_samples: int = 1,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        BOLTZ_BIN,
        "predict",
        str(input_path),
        "--out_dir",
        str(out_dir),
        "--model",
        "boltz2",
        "--seed",
        str(seed),
        "--diffusion_samples",
        str(diffusion_samples),
        "--output_format",
        "mmcif",
        "--override",
    ]
    if use_msa_server:
        cmd.append("--use_msa_server")
    if USE_NO_KERNELS:
        cmd.append("--no_kernels")
    return run_cmd(cmd, check=check)


def _path_matches_stem(path: Path, stem: str) -> bool:
    return (
        stem in path.parts
        or path.stem == stem
        or path.name.startswith(f"{stem}_")
        or path.name.startswith(f"{stem}.")
        or path.name.startswith(f"confidence_{stem}_")
        or path.name.startswith(f"affinity_{stem}")
    )


def _find_boltz_outputs(out_dir: Path, stem: str) -> tuple[Path | None, Path | None, Path | None]:
    pred_dirs = sorted(p for p in out_dir.rglob(stem) if p.is_dir())
    root = pred_dirs[0] if pred_dirs else out_dir
    cifs = sorted(p for p in root.rglob("*.cif") if _path_matches_stem(p, stem))
    confs = sorted(p for p in root.rglob("confidence_*.json") if _path_matches_stem(p, stem))
    affs = sorted(p for p in root.rglob("affinity_*.json") if _path_matches_stem(p, stem))
    return (
        cifs[0] if cifs else None,
        confs[0] if confs else None,
        affs[0] if affs else None,
    )


def main() -> None:
    t_total = time.monotonic()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    refs = _extract_refs(manifest)
    of3_exp_cifs: dict[str, Path] = {}
    if OF3_EXP_TAR.is_file():
        _safe_extract_tar(OF3_EXP_TAR, OF3_EXP_DIR)
        for p in sorted(OF3_EXP_DIR.rglob("*.cif")):
            of3_exp_cifs[p.stem] = p

    versions = _install_boltz2()
    sys.path.insert(0, str(CONTENT))
    import structure_compare as sc

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    for sub in ("structures", "confidences", "comparisons", "affinity_panel"):
        (BUNDLE_DIR / sub).mkdir(parents=True, exist_ok=True)

    bundle_files: list[Path] = []
    target_results: list[dict[str, Any]] = []
    batch_timings: dict[str, float] = {}

    # --- Part 0: If OpenFold3 Wave 1 CIFs were uploaded, evaluate them against PDB refs cleanly ---
    of3_reval_results: dict[str, Any] = {}
    if of3_exp_cifs:
        log(f"Evaluating {len(of3_exp_cifs)} uploaded OpenFold3 0.5.1 predictions via patched structure_compare.py...")
        for target in manifest["structural_targets"]:
            tid = target["id"]
            of3_cif = of3_exp_cifs.get(tid)
            ref_name = target.get("reference_cif")
            if not of3_cif or not ref_name or ref_name not in refs:
                continue
            ev = target["eval"]
            ref_cif = refs[ref_name]
            entry: dict[str, Any] = {
                "openfold3_cif_sha256": sha256_file(of3_cif),
                "pdb_id": target.get("pdb_id"),
            }
            comp_kwargs: dict[str, Any] = {
                "reference_chain": ev.get("reference_chain"),
                "candidate_chain": ev.get("candidate_chain"),
                "min_identity": ev.get("min_identity", 1.0),
                "min_coverage": ev.get("min_coverage", 0.9),
            }
            if ev.get("reference_partner_chain"):
                comp_kwargs["reference_partner_chain"] = ev["reference_partner_chain"]
                comp_kwargs["candidate_partner_chain"] = ev["candidate_partner_chain"]
            try:
                comp = sc.compare(ref_cif, of3_cif, **comp_kwargs)
                comp_dst = BUNDLE_DIR / "comparisons" / f"of3_{tid}_vs_{target['pdb_id'].lower()}.json"
                comp_dst.write_text(json.dumps(comp, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                bundle_files.append(comp_dst)
                entry["structure_compare"] = comp
                alt_partners = ev.get("alt_partner_chains") or []
                if alt_partners and ev.get("reference_partner_chain"):
                    alt_reports = {}
                    for alt_ch in alt_partners:
                        try:
                            alt_comp = sc.compare(
                                ref_cif,
                                of3_cif,
                                reference_chain=ev.get("reference_chain"),
                                candidate_chain=ev.get("candidate_chain"),
                                reference_partner_chain=ev["reference_partner_chain"],
                                candidate_partner_chain=alt_ch,
                                min_identity=ev.get("min_identity", 1.0),
                                min_coverage=ev.get("min_coverage", 0.9),
                            )
                            alt_reports[f"cand_partner_{alt_ch}"] = {
                                "pose_ca_rmsd_angstrom": alt_comp["partner"]["pose_ca_rmsd_angstrom"],
                                "contacts_recovered": alt_comp["partner"]["ca_contacts"]["recovered_count"],
                                "contacts_reference": alt_comp["partner"]["ca_contacts"]["reference_count"],
                            }
                        except Exception as alt_exc:
                            alt_reports[f"cand_partner_{alt_ch}"] = {"error": str(alt_exc)}
                    entry["alt_partner_comparisons"] = alt_reports
            except Exception as exc:
                entry["structure_compare_error"] = str(exc)
            if ev.get("ligand_ccd"):
                try:
                    entry["ligand_rmsd"] = _compute_ligand_rmsd_in_receptor_frame(
                        ref_cif,
                        of3_cif,
                        ref_chain=ev["reference_chain"],
                        pred_chain=ev["candidate_chain"],
                        ligand_ccd=ev["ligand_ccd"],
                        min_coverage=ev.get("min_coverage", 0.75),
                        min_identity=ev.get("min_identity", 0.98),
                    )
                except Exception as exc:
                    entry["ligand_rmsd_error"] = str(exc)
            of3_reval_results[tid] = entry
            log(
                f"OF3-EVAL {tid} | ca_rmsd={(entry.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
                f"partner={(entry.get('structure_compare') or {}).get('partner', {}).get('pose_ca_rmsd_angstrom')} | "
                f"lig_name={(entry.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')} | "
                f"lig_sym={(entry.get('ligand_rmsd') or {}).get('symmetry_aware_heavy_rmsd_angstrom')}"
            )

    # --- Part 1: Batched structural complex benchmarks (grouped by MSA mode) ---
    batch_out_dirs: dict[bool, Path] = {}
    for use_msa in (False, True):
        group = [t for t in manifest["structural_targets"] if bool(t.get("use_msa", True)) is use_msa]
        if not group:
            continue
        label = "struct_msa" if use_msa else "struct_nomsa"
        y_dir = WORK_DIR / f"yamls_{label}"
        out_dir = WORK_DIR / f"out_{label}"
        for d in (y_dir, out_dir):
            if d.exists():
                shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
        for target in group:
            _write_boltz_yaml(
                y_dir / f"{target['id']}.yaml",
                target["chains"],
                msa_mode="server" if use_msa else "empty",
            )
        log(f"=== Boltz-2 batch ({label}): {len(group)} target(s): {[t['id'] for t in group]} ===")
        t0 = time.monotonic()
        cp = _run_boltz_predict(y_dir, out_dir, use_msa_server=use_msa, seed=42, diffusion_samples=1, check=False)
        elapsed = round(time.monotonic() - t0, 2)
        batch_timings[label] = elapsed
        log(f"Batch {label} finished in {elapsed}s (rc={cp.returncode})")
        if cp.returncode != 0:
            log("Batch stderr tail:\n" + cp.stderr[-2000:])
        batch_out_dirs[use_msa] = out_dir

    for target in manifest["structural_targets"]:
        tid = target["id"]
        use_msa = bool(target.get("use_msa", True))
        cif_src, conf_src, _ = _find_boltz_outputs(batch_out_dirs[use_msa], tid)

        retry_err = None
        if cif_src is None:
            log(f"Target {tid} missing from batch; retrying individually...")
            r_dir = WORK_DIR / f"retry_{tid}"
            if r_dir.exists():
                shutil.rmtree(r_dir)
            r_dir.mkdir(parents=True, exist_ok=True)
            ypath = r_dir / f"{tid}.yaml"
            _write_boltz_yaml(ypath, target["chains"], msa_mode="server" if use_msa else "empty")
            r_out = r_dir / "out"
            cp = _run_boltz_predict(ypath, r_out, use_msa_server=use_msa, seed=42, diffusion_samples=1, check=False)
            cif_src, conf_src, _ = _find_boltz_outputs(r_out, tid)
            if cif_src is None:
                retry_err = (cp.stderr or cp.stdout)[-1000:]

        record: dict[str, Any] = {
            "id": tid,
            "track": target["track"],
            "pdb_id": target.get("pdb_id"),
            "use_msa": use_msa,
            "exploratory_no_pdb_reference": bool(target.get("exploratory_no_pdb_reference", False)),
            "status": "pending",
        }
        if cif_src is None:
            record["status"] = "error"
            record["error"] = retry_err or "No .cif output produced"
            log(f"ERROR {tid}: {record['error'][:200]}")
            target_results.append(record)
            continue

        pred_cif_dst = BUNDLE_DIR / "structures" / f"{tid}.cif"
        shutil.copy2(cif_src, pred_cif_dst)
        bundle_files.append(pred_cif_dst)

        conf_data = None
        conf_rel = None
        if conf_src is not None:
            conf_dst = BUNDLE_DIR / "confidences" / f"{tid}_confidence.json"
            shutil.copy2(conf_src, conf_dst)
            bundle_files.append(conf_dst)
            conf_rel = conf_dst.relative_to(BUNDLE_DIR).as_posix()
            conf_data = json.loads(conf_dst.read_text(encoding="utf-8"))

        record.update({
            "status": "ok",
            "structure_file": pred_cif_dst.relative_to(BUNDLE_DIR).as_posix(),
            "structure_sha256": sha256_file(pred_cif_dst),
            "structure_bytes": pred_cif_dst.stat().st_size,
            "confidence_file": conf_rel,
            "confidence": conf_data,
        })

        ref_name = target.get("reference_cif")
        if ref_name and ref_name in refs:
            ev = target["eval"]
            ref_cif = refs[ref_name]
            comp_kwargs: dict[str, Any] = {
                "reference_chain": ev.get("reference_chain"),
                "candidate_chain": ev.get("candidate_chain"),
                "min_identity": ev.get("min_identity", 1.0),
                "min_coverage": ev.get("min_coverage", 0.9),
            }
            if ev.get("reference_partner_chain"):
                comp_kwargs["reference_partner_chain"] = ev["reference_partner_chain"]
                comp_kwargs["candidate_partner_chain"] = ev["candidate_partner_chain"]
            try:
                comp = sc.compare(ref_cif, pred_cif_dst, **comp_kwargs)
                comp_dst = BUNDLE_DIR / "comparisons" / f"{tid}_vs_{target['pdb_id'].lower()}.json"
                comp_dst.write_text(json.dumps(comp, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                bundle_files.append(comp_dst)
                record["structure_compare"] = comp
                alt_partners = ev.get("alt_partner_chains") or []
                if alt_partners and ev.get("reference_partner_chain"):
                    alt_reports = {}
                    for alt_ch in alt_partners:
                        try:
                            alt_comp = sc.compare(
                                ref_cif,
                                pred_cif_dst,
                                reference_chain=ev.get("reference_chain"),
                                candidate_chain=ev.get("candidate_chain"),
                                reference_partner_chain=ev["reference_partner_chain"],
                                candidate_partner_chain=alt_ch,
                                min_identity=ev.get("min_identity", 1.0),
                                min_coverage=ev.get("min_coverage", 0.9),
                            )
                            alt_reports[f"cand_partner_{alt_ch}"] = {
                                "pose_ca_rmsd_angstrom": alt_comp["partner"]["pose_ca_rmsd_angstrom"],
                                "contacts_recovered": alt_comp["partner"]["ca_contacts"]["recovered_count"],
                                "contacts_reference": alt_comp["partner"]["ca_contacts"]["reference_count"],
                            }
                        except Exception as alt_exc:
                            alt_reports[f"cand_partner_{alt_ch}"] = {"error": str(alt_exc)}
                    record["alt_partner_comparisons"] = alt_reports
            except Exception as comp_exc:
                record["structure_compare_error"] = str(comp_exc)

            if ev.get("ligand_ccd"):
                try:
                    record["ligand_rmsd"] = _compute_ligand_rmsd_in_receptor_frame(
                        ref_cif,
                        pred_cif_dst,
                        ref_chain=ev["reference_chain"],
                        pred_chain=ev["candidate_chain"],
                        ligand_ccd=ev["ligand_ccd"],
                        min_coverage=ev.get("min_coverage", 0.75),
                        min_identity=ev.get("min_identity", 0.98),
                    )
                except Exception as lig_exc:
                    record["ligand_rmsd_error"] = str(lig_exc)

        if target.get("exploratory_no_pdb_reference") and tid in of3_exp_cifs:
            ev = target["eval"]
            try:
                xcomp = sc.compare(
                    of3_exp_cifs[tid],
                    pred_cif_dst,
                    reference_chain=ev["receptor_chain"],
                    candidate_chain=ev["receptor_chain"],
                    reference_partner_chain=ev["partner_chain"],
                    candidate_partner_chain=ev["partner_chain"],
                    min_identity=0.98,
                    min_coverage=0.9,
                )
                xcomp_dst = BUNDLE_DIR / "comparisons" / f"{tid}_boltz2_vs_openfold3.json"
                xcomp_dst.write_text(json.dumps(xcomp, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                bundle_files.append(xcomp_dst)
                record["cross_model_vs_openfold3"] = xcomp
            except Exception as xexc:
                record["cross_model_error"] = str(xexc)

        log(
            f"EVAL {tid} | iptm={(conf_data or {}).get('iptm')} | "
            f"ca_rmsd={(record.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
            f"lig_rmsd={(record.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')}"
        )
        target_results.append(record)

    gpu_line = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    weights = _collect_boltz_weights()

    try:
        outer_biopython = importlib.metadata.version("biopython")
    except importlib.metadata.PackageNotFoundError:
        outer_biopython = versions.get("biopython")

    summary = {
        "schema_version": 1,
        "model": "boltz2",
        "batch_scope": "structural_benchmarks_and_openfold3_eval",
        "license": "MIT",
        "package_versions": versions,
        "weights_observed": weights,
        "batch_timings_seconds": batch_timings,
        "runtime_observed": {
            "gpu": gpu_line,
            "python_version": platform.python_version(),
            "boltz_version": versions.get("boltz"),
            "torch_version": versions.get("torch"),
            "biopython_version": outer_biopython,
            "boltz_venv_biopython_version": versions.get("biopython"),
        },
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_elapsed_seconds": round(time.monotonic() - t_total, 2),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "targets": target_results,
        "openfold3_pdb_evaluations": of3_reval_results,
    }
    SUMMARY_OUT.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary_in_bundle = BUNDLE_DIR / "boltz2_wave1_summary.json"
    shutil.copy2(SUMMARY_OUT, summary_in_bundle)
    bundle_files.append(summary_in_bundle)

    # Write structure_compare.py-compatible list-shaped manifest.json (ONLY 'files' key!)
    file_entries = []
    seen: set[str] = set()
    for p in sorted(bundle_files, key=lambda x: x.relative_to(BUNDLE_DIR).as_posix()):
        rel = p.relative_to(BUNDLE_DIR).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        file_entries.append({"path": rel, "sha256": sha256_file(p), "bytes": p.stat().st_size})
    bundle_manifest = {
        "schema_version": 1,
        "provider": "google_colab_adc",
        "model": "boltz2",
        "boltz_version": versions.get("boltz"),
        "weights_observed": weights,
        "created_utc": summary["created_utc"],
        "runtime_observed": summary["runtime_observed"],
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "files": file_entries,
    }
    (BUNDLE_DIR / "manifest.json").write_text(
        json.dumps(bundle_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    with tarfile.open(BUNDLE_TAR, "w:gz") as tf:
        for item in sorted(BUNDLE_DIR.rglob("*")):
            if item.is_file():
                tf.add(item, arcname=item.relative_to(BUNDLE_DIR).as_posix())

    log(f"Bundle written: {BUNDLE_TAR} ({BUNDLE_TAR.stat().st_size} B, {len(file_entries)} hashed files)")
    print("__COLAB_RUNTIME_OBSERVED__=" + json.dumps(summary["runtime_observed"], sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
