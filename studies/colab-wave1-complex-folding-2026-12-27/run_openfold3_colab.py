#!/usr/bin/env python3
"""Reproducible Colab A100 80 GB runner for OpenFold3 (>=0.5.0) Wave 1 complex benchmarks.

Expected uploaded files under /content/:
  - /content/targets_manifest.json
  - /content/structure_compare.py
  - /content/pdb_refs.tar.gz

Outputs written under /content/:
  - /content/of3_wave1_summary.json
  - /content/of3_wave1_results.tar.gz (contains list-shaped manifest.json, .cif structures,
    confidence JSONs, structure_compare.py reports, and summary)

Strictly permissive open weights (OpenFold3 Apache-2.0 / OpenBind-0) on public PDB/UniProt
sequences only. Fails closed on checkpoint size or SHA-256 mismatch before loading weights.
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
PARAMS_DIR = CONTENT / "of3-params"
WORK_DIR = CONTENT / "of3-work"
BUNDLE_DIR = CONTENT / "of3_wave1_results"
BUNDLE_TAR = CONTENT / "of3_wave1_results.tar.gz"
SUMMARY_OUT = CONTENT / "of3_wave1_summary.json"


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


def _extract_refs(manifest: dict[str, Any]) -> dict[str, Path]:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    with tarfile.open(REFS_TAR, "r:gz") as tf:
        for member in tf.getmembers():
            if (
                member.issym()
                or member.islnk()
                or not (member.isfile() or member.isdir())
                or "\\" in member.name
                or member.name.startswith("/")
                or ".." in Path(member.name).parts
            ):
                raise RuntimeError(f"Unsafe tar member in {REFS_TAR}: {member.name}")
        if sys.version_info >= (3, 12):
            tf.extractall(REFS_DIR, filter="data")
        else:
            tf.extractall(REFS_DIR)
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


OF3_VENV = CONTENT / "of3_venv"
OF3_BIN = "run_openfold"
OF3_PYTHON = sys.executable


def _install_openfold3(pkg_spec: str) -> dict[str, str]:
    global OF3_BIN, OF3_PYTHON
    run_cmd([sys.executable, "-m", "pip", "install", "-q", "biopython", "uv"])
    cp = run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec], check=False)
    if cp.returncode == 0:
        OF3_BIN = "run_openfold"
        OF3_PYTHON = sys.executable
    else:
        log(f"Native pip install of {pkg_spec} failed on Python {platform.python_version()}; falling back to uv Python 3.12 venv...")
        log("Native pip stderr tail:\n" + cp.stderr[-1500:])
        run_cmd(["uv", "venv", "--python", "3.12", str(OF3_VENV)])
        OF3_PYTHON = str(OF3_VENV / "bin" / "python")
        OF3_BIN = str(OF3_VENV / "bin" / "run_openfold")
        run_cmd(["uv", "pip", "install", "--python", OF3_PYTHON, pkg_spec, "biopython"])

    ver_cp = run_cmd([
        OF3_PYTHON,
        "-c",
        (
            "import importlib.metadata, json, platform, torch; "
            "pkgs = ('openfold3', 'torch', 'biopython', 'rdkit', 'biotite', 'numpy'); "
            "out = {}; "
            "\nfor p in pkgs:\n"
            "  try: out[p] = importlib.metadata.version(p)\n"
            "  except importlib.metadata.PackageNotFoundError: out[p] = 'not_installed'\n"
            "out['of3_python'] = platform.python_version(); "
            "out['torch_cuda_available'] = str(torch.cuda.is_available()); "
            "out['torch_cuda_version'] = str(torch.version.cuda); "
            "print(json.dumps(out, sort_keys=True))"
        ),
    ])
    versions: dict[str, str] = json.loads(ver_cp.stdout.strip().splitlines()[-1])
    log("Installed openfold3 env packages: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside OpenFold3 Python environment: {versions}")
    return versions


def _download_and_verify_checkpoint(ckpt_spec: dict[str, Any]) -> tuple[Path, int, str]:
    PARAMS_DIR.mkdir(parents=True, exist_ok=True)
    ckpt_path = PARAMS_DIR / ckpt_spec["filename"]
    expected_bytes = int(ckpt_spec["expected_bytes"])
    expected_sha256 = str(ckpt_spec["expected_sha256"]).lower()
    if not ckpt_path.is_file() or ckpt_path.stat().st_size != expected_bytes:
        run_cmd(["curl", "-fSL", ckpt_spec["url"], "-o", str(ckpt_path)])
    actual_bytes = ckpt_path.stat().st_size
    actual_sha256 = sha256_file(ckpt_path)
    log(f"Checkpoint {ckpt_path.name}: {actual_bytes} B, sha256={actual_sha256}")
    if actual_bytes != expected_bytes:
        raise RuntimeError(f"Checkpoint size mismatch: {actual_bytes} != {expected_bytes}")
    if len(expected_sha256) != 64 or actual_sha256 != expected_sha256:
        raise RuntimeError(
            f"Checkpoint SHA-256 mismatch before loading pickle-backed weights: {actual_sha256} != {expected_sha256}"
        )
    return ckpt_path, actual_bytes, actual_sha256


def _build_query_entry(target: dict[str, Any], *, ccd_as_list: bool = True) -> dict[str, Any]:
    chains: list[dict[str, Any]] = []
    for ch in target["chains"]:
        mtype = ch["molecule_type"]
        entry: dict[str, Any] = {
            "molecule_type": mtype,
            "chain_ids": [ch["chain_id"]],
        }
        if mtype == "protein":
            entry["sequence"] = ch["sequence"]
        elif mtype == "ligand":
            if "ccd" in ch:
                entry["ccd_codes"] = [ch["ccd"]] if ccd_as_list else ch["ccd"]
            elif "smiles" in ch:
                entry["smiles"] = ch["smiles"]
        chains.append(entry)
    return {"chains": chains}


def _detect_ccd_format() -> bool:
    """Inspect OpenFold3 query schema inside OF3_PYTHON to verify ccd_codes format."""
    probe = (
        "from openfold3.projects.of3_all_atom.config.inference_query_format import InferenceQuerySet\n"
        "try:\n"
        "    InferenceQuerySet.model_validate({'queries': {'q': {'chains': [{'molecule_type': 'ligand', 'chain_ids': ['B'], 'ccd_codes': ['ATP']}]}}})\n"
        "    print('LIST')\n"
        "except Exception:\n"
        "    InferenceQuerySet.model_validate({'queries': {'q': {'chains': [{'molecule_type': 'ligand', 'chain_ids': ['B'], 'ccd_codes': 'ATP'}]}}})\n"
        "    print('STR')\n"
    )
    cp = run_cmd([OF3_PYTHON, "-c", probe], check=False)
    if cp.returncode == 0 and "STR" in cp.stdout.splitlines():
        log("OpenFold3 schema check: ccd_codes expects str")
        return False
    log("OpenFold3 schema check: ccd_codes expects list[str]")
    return True


def _detect_gpu_and_runner_yaml(flags: set[str]) -> tuple[dict[str, Any], Path | None]:
    """Detect GPU compute capability/VRAM and emit a low_mem runner.yaml on <24 GiB or <sm_80 GPUs."""
    probe = (
        "import json, torch\n"
        "cap = torch.cuda.get_device_capability(0)\n"
        "props = torch.cuda.get_device_properties(0)\n"
        "print(json.dumps({'name': props.name, 'cc_major': cap[0], 'cc_minor': cap[1], 'vram_gib': round(props.total_memory / 2**30, 2)}))\n"
    )
    cp = run_cmd([OF3_PYTHON, "-c", probe])
    gpu = json.loads(cp.stdout.strip().splitlines()[-1])
    log("OpenFold3 GPU probe: " + json.dumps(gpu, sort_keys=True))
    runner_yaml: Path | None = None
    if (gpu["vram_gib"] < 24.0 or gpu["cc_major"] < 8) and ("--runner-yaml" in flags or "--runner_yaml" in flags):
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        runner_yaml = WORK_DIR / "runner_adaptive.yaml"
        # Use low_mem preset on <=24 GiB VRAM; use 32-true on pre-Ampere (sm_75 T4 lacks native bf16).
        lines = [
            "pl_trainer_args:",
            "  precision: 32-true",
            "model_update:",
            "  presets:",
            "    - predict",
            "    - low_mem",
        ]
        runner_yaml.write_text("\n".join(lines) + "\n", encoding="utf-8")
        log(f"Wrote adaptive low_mem runner YAML for {gpu['name']} ({gpu['vram_gib']} GiB, sm_{gpu['cc_major']}{gpu['cc_minor']})")
    return gpu, runner_yaml


def _detect_cli_flags() -> set[str]:
    cp = run_cmd([OF3_BIN, "predict", "--help"], check=False)
    help_text = cp.stdout + "\n" + cp.stderr
    flags = set()
    for token in (
        "--num-diffusion-samples",
        "--num_diffusion_samples",
        "--num-model-seeds",
        "--num_model_seeds",
        "--use-msa-server",
        "--use_msa_server",
        "--inference-ckpt-path",
        "--inference_ckpt_path",
        "--runner-yaml",
        "--runner_yaml",
    ):
        if token in help_text:
            flags.add(token)
    log("Detected run_openfold predict flags: " + ", ".join(sorted(flags)))
    return flags


def _predict_cmd(
    query_path: Path,
    out_dir: Path,
    ckpt_path: Path,
    *,
    use_msa: bool,
    flags: set[str],
    runner_yaml: Path | None = None,
) -> list[str]:
    def _pick_flag(kebab: str, snake: str) -> str:
        return kebab if kebab in flags else (snake if snake in flags else kebab)

    cmd = [
        OF3_BIN,
        "predict",
        "--query-json",
        str(query_path),
        "--output-dir",
        str(out_dir),
        _pick_flag("--inference-ckpt-path", "--inference_ckpt_path"),
        str(ckpt_path),
        f"{_pick_flag('--use-msa-server', '--use_msa_server')}={'True' if use_msa else 'False'}",
    ]
    if runner_yaml is not None:
        cmd.extend([_pick_flag("--runner-yaml", "--runner_yaml"), str(runner_yaml)])
    if "--num-diffusion-samples" in flags or "--num_diffusion_samples" in flags:
        cmd.append(f"{_pick_flag('--num-diffusion-samples', '--num_diffusion_samples')}=1")
    if "--num-model-seeds" in flags or "--num_model_seeds" in flags:
        cmd.append(f"{_pick_flag('--num-model-seeds', '--num_model_seeds')}=1")
    return cmd


def _path_matches_target(path: Path, tid: str) -> bool:
    return tid in path.parts or path.stem == tid or path.name.startswith(f"{tid}_") or path.name.startswith(f"{tid}.")


def _find_target_outputs(base_dir: Path, tid: str) -> tuple[Path | None, Path | None]:
    tdir = base_dir / tid
    search_root = tdir if tdir.is_dir() else base_dir
    cifs = sorted(p for p in search_root.rglob("*.cif") if _path_matches_target(p, tid))
    if not cifs and tdir.is_dir():
        cifs = sorted(tdir.rglob("*.cif"))
    confs = sorted(p for p in search_root.rglob("*confidences_aggregated*.json") if _path_matches_target(p, tid))
    if not confs:
        confs = sorted(p for p in search_root.rglob("*confid*.json") if _path_matches_target(p, tid))
    if not confs and tdir.is_dir():
        confs = sorted(tdir.rglob("*confid*.json"))
    return (cifs[0] if cifs else None), (confs[0] if confs else None)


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


def main() -> None:
    t_total = time.monotonic()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    refs = _extract_refs(manifest)

    ckpt_spec = manifest["openfold3_checkpoint"]
    versions = _install_openfold3(ckpt_spec["package_spec"])
    ckpt_path, ckpt_bytes, ckpt_sha256 = _download_and_verify_checkpoint(ckpt_spec)
    ccd_as_list = _detect_ccd_format()
    cli_flags = _detect_cli_flags()
    gpu_probe, runner_yaml = _detect_gpu_and_runner_yaml(cli_flags)

    sys.path.insert(0, str(CONTENT))
    import structure_compare as sc

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    (BUNDLE_DIR / "structures").mkdir(parents=True, exist_ok=True)
    (BUNDLE_DIR / "confidences").mkdir(parents=True, exist_ok=True)
    (BUNDLE_DIR / "comparisons").mkdir(parents=True, exist_ok=True)

    # Batch by MSA mode so OpenFold3 loads the 2.29 GB checkpoint into GPU VRAM only twice.
    batch_dirs: dict[bool, Path] = {}
    batch_timings: dict[str, float] = {}
    for use_msa in (False, True):
        group = [t for t in manifest["structural_targets"] if bool(t.get("use_msa", True)) is use_msa]
        if not group:
            continue
        label = "msa" if use_msa else "nomsa"
        b_work = WORK_DIR / f"batch_{label}"
        if b_work.exists():
            shutil.rmtree(b_work)
        b_work.mkdir(parents=True, exist_ok=True)
        qpath = b_work / "query.json"
        qdoc = {"queries": {t["id"]: _build_query_entry(t, ccd_as_list=ccd_as_list) for t in group}}
        qpath.write_text(json.dumps(qdoc, indent=2) + "\n", encoding="utf-8")
        out_dir = b_work / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        log(f"=== OpenFold3 batch ({label}): {len(group)} target(s): {[t['id'] for t in group]} ===")
        t0 = time.monotonic()
        cp = run_cmd(_predict_cmd(qpath, out_dir, ckpt_path, use_msa=use_msa, flags=cli_flags, runner_yaml=runner_yaml), check=False)
        elapsed = round(time.monotonic() - t0, 2)
        batch_timings[label] = elapsed
        log(f"Batch {label} finished in {elapsed}s (rc={cp.returncode})")
        if cp.returncode != 0:
            log("Batch stderr tail:\n" + cp.stderr[-2500:])
            if runner_yaml is not None and "preset" in (cp.stderr + cp.stdout).lower():
                log("Retrying batch without custom runner_yaml in case preset syntax changed...")
                runner_yaml = None
                cp = run_cmd(_predict_cmd(qpath, out_dir, ckpt_path, use_msa=use_msa, flags=cli_flags), check=False)
                batch_timings[f"{label}_retry_default_runner"] = round(time.monotonic() - t0, 2)
        batch_dirs[use_msa] = out_dir

    target_results: list[dict[str, Any]] = []
    bundle_files: list[Path] = []

    for target in manifest["structural_targets"]:
        tid = target["id"]
        use_msa = bool(target.get("use_msa", True))
        out_root = batch_dirs[use_msa]
        pred_cif_src, conf_src = _find_target_outputs(out_root, tid)

        # Fallback: retry single target individually if batch skipped/failed on it
        fallback_elapsed = None
        fallback_error = None
        if pred_cif_src is None:
            log(f"Target {tid} missing from batch output; retrying individually...")
            t_work = WORK_DIR / f"retry_{tid}"
            if t_work.exists():
                shutil.rmtree(t_work)
            t_work.mkdir(parents=True, exist_ok=True)
            qpath = t_work / "query.json"
            qpath.write_text(
                json.dumps({"queries": {tid: _build_query_entry(target, ccd_as_list=ccd_as_list)}}, indent=2) + "\n",
                encoding="utf-8",
            )
            r_out = t_work / "out"
            r_out.mkdir(parents=True, exist_ok=True)
            t0 = time.monotonic()
            cp = run_cmd(_predict_cmd(qpath, r_out, ckpt_path, use_msa=use_msa, flags=cli_flags, runner_yaml=runner_yaml), check=False)
            fallback_elapsed = round(time.monotonic() - t0, 2)
            pred_cif_src, conf_src = _find_target_outputs(r_out, tid)
            if pred_cif_src is None:
                fallback_error = (cp.stderr or cp.stdout)[-1000:]

        record: dict[str, Any] = {
            "id": tid,
            "track": target["track"],
            "pdb_id": target.get("pdb_id"),
            "use_msa": use_msa,
            "exploratory_no_pdb_reference": bool(target.get("exploratory_no_pdb_reference", False)),
            "status": "pending",
        }
        if fallback_elapsed is not None:
            record["retry_elapsed_seconds"] = fallback_elapsed

        if pred_cif_src is None:
            record["status"] = "error"
            record["error"] = fallback_error or "No .cif output produced"
            log(f"ERROR {tid}: {record['error'][:200]}")
            target_results.append(record)
            continue

        pred_cif_dst = BUNDLE_DIR / "structures" / f"{tid}.cif"
        shutil.copy2(pred_cif_src, pred_cif_dst)
        bundle_files.append(pred_cif_dst)

        conf_data = None
        conf_rel = None
        if conf_src is not None:
            conf_dst = BUNDLE_DIR / "confidences" / f"{tid}_confidence.json"
            shutil.copy2(conf_src, conf_dst)
            bundle_files.append(conf_dst)
            conf_rel = conf_dst.relative_to(BUNDLE_DIR).as_posix()
            try:
                conf_data = json.loads(conf_dst.read_text(encoding="utf-8"))
            except Exception:
                pass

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

        log(
            f"EVAL {tid} | ca_rmsd={(record.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
            f"partner_rmsd={(record.get('structure_compare') or {}).get('partner', {}).get('pose_ca_rmsd_angstrom')} | "
            f"lig_rmsd={(record.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')}"
        )
        target_results.append(record)

    gpu_line = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True,
        text=True,
    ).stdout.strip()

    try:
        outer_biopython = importlib.metadata.version("biopython")
    except importlib.metadata.PackageNotFoundError:
        outer_biopython = versions.get("biopython")

    summary = {
        "schema_version": 1,
        "model": "openfold3",
        "package_versions": versions,
        "checkpoint": {
            "filename": ckpt_path.name,
            "bytes": ckpt_bytes,
            "sha256": ckpt_sha256,
            "verified_against_expected": True,
        },
        "batch_timings_seconds": batch_timings,
        "runtime_observed": {
            "gpu": gpu_line,
            "python_version": platform.python_version(),
            "openfold3_version": versions.get("openfold3"),
            "torch_version": versions.get("torch"),
            "biopython_version": outer_biopython,
        },
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_elapsed_seconds": round(time.monotonic() - t_total, 2),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "targets": target_results,
    }
    SUMMARY_OUT.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary_in_bundle = BUNDLE_DIR / "of3_wave1_summary.json"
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
        "model": "openfold3",
        "openfold3_version": versions.get("openfold3"),
        "checkpoint": ckpt_path.name,
        "checkpoint_bytes": ckpt_bytes,
        "checkpoint_sha256": ckpt_sha256,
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
