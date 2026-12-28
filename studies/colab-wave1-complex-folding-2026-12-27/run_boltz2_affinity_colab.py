#!/usr/bin/env python3
"""Reproducible Colab GPU runner for Boltz-2 12-compound BCL-xL affinity-surrogate control panel.

Runs cleanly as a standalone <=40 min batch so the 12-compound control panel
(5 active_control + 5 inactive_control selective MCL-1 inhibitors + 2 candidate)
shares one deterministic BCL-xL MSA and emits a list-shaped manifest.json.

Expected uploaded files under /content/:
  - /content/targets_manifest.json

Outputs written under /content/:
  - /content/boltz2_affinity_summary.json
  - /content/boltz2_affinity_results.tar.gz

Strictly permissive MIT open weights (jwohlwend/boltz). Predicted affinities are
in-silico surrogate scores only, never measured IC50, Ki, or Kd.
"""
from __future__ import annotations

import hashlib
import json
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
BOLTZ_VENV = CONTENT / "boltz_venv"
WORK_DIR = CONTENT / "boltz2-aff-work"
BUNDLE_DIR = CONTENT / "boltz2_affinity_results"
BUNDLE_TAR = CONTENT / "boltz2_affinity_results.tar.gz"
SUMMARY_OUT = CONTENT / "boltz2_affinity_summary.json"

BOLTZ_BIN = "boltz"
BOLTZ_PYTHON = sys.executable
USE_NO_KERNELS = False


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}Z] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    log("RUN: " + " ".join(cmd))
    cp = subprocess.run(cmd, capture_output=True, text=True)
    if check and cp.returncode != 0:
        log("STDOUT tail:\n" + cp.stdout[-2000:])
        log("STDERR tail:\n" + cp.stderr[-2000:])
        raise RuntimeError(f"Command failed ({cp.returncode}): {' '.join(cmd)}")
    return cp


def _install_boltz2() -> dict[str, str]:
    global BOLTZ_BIN, BOLTZ_PYTHON, USE_NO_KERNELS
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

    run_cmd([sys.executable, "-m", "pip", "install", "-q", "uv"])
    if sys.version_info >= (3, 13):
        run_cmd(["uv", "venv", "--python", "3.12", str(BOLTZ_VENV)])
        BOLTZ_PYTHON = str(BOLTZ_VENV / "bin" / "python")
        BOLTZ_BIN = str(BOLTZ_VENV / "bin" / "boltz")
        run_cmd(["uv", "pip", "install", "--python", BOLTZ_PYTHON, pkg_spec, "pyyaml"])
    else:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec, "pyyaml"])
        BOLTZ_PYTHON = sys.executable
        BOLTZ_BIN = "boltz"

    cp = run_cmd([
        BOLTZ_PYTHON,
        "-c",
        (
            "import importlib.metadata, json, platform, torch; "
            "out = {}; "
            "\nfor p in ('boltz', 'torch', 'rdkit', 'numpy'):\n"
            "  try: out[p] = importlib.metadata.version(p)\n"
            "  except importlib.metadata.PackageNotFoundError: out[p] = 'not_installed'\n"
            "out['boltz_python'] = platform.python_version(); "
            "out['torch_cuda_available'] = str(torch.cuda.is_available()); "
            "out['torch_cuda_version'] = str(torch.version.cuda); "
            "print(json.dumps(out, sort_keys=True))"
        ),
    ])
    versions: dict[str, str] = json.loads(cp.stdout.strip().splitlines()[-1])
    log("Installed boltz2 affinity env: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside Boltz-2 env: {versions}")
    return versions


def _yaml_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _write_panel_yaml(
    yaml_path: Path,
    receptor_seq: str,
    smiles: str,
    *,
    msa_file: Path | None = None,
) -> None:
    lines = [
        "version: 1",
        "sequences:",
        "  - protein:",
        "      id: A",
        f"      sequence: {receptor_seq}",
    ]
    if msa_file is not None:
        lines.append(f"      msa: {msa_file}")
    lines.extend([
        "  - ligand:",
        "      id: B",
        f"      smiles: {_yaml_quote(smiles)}",
        "properties:",
        "  - affinity:",
        "      binder: B",
    ])
    yaml_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


HAS_DIFFUSION_SAMPLES_AFFINITY = False


def _run_boltz(input_path: Path, out_dir: Path, *, use_msa_server: bool) -> subprocess.CompletedProcess[str]:
    cmd = [
        BOLTZ_BIN,
        "predict",
        str(input_path),
        "--out_dir",
        str(out_dir),
        "--model",
        "boltz2",
        "--seed",
        "42",
        "--diffusion_samples",
        "1",
        "--output_format",
        "mmcif",
        "--override",
    ]
    if HAS_DIFFUSION_SAMPLES_AFFINITY:
        cmd.extend(["--diffusion_samples_affinity", "1"])
    if use_msa_server:
        cmd.append("--use_msa_server")
    if USE_NO_KERNELS:
        cmd.append("--no_kernels")
    return run_cmd(cmd, check=False)


def _path_matches_stem(path: Path, stem: str) -> bool:
    return (
        stem in path.parts
        or path.stem == stem
        or path.name.startswith(f"{stem}_")
        or path.name.startswith(f"{stem}.")
        or path.name.startswith(f"confidence_{stem}_")
        or path.name.startswith(f"affinity_{stem}")
    )


def _find_outputs(out_dir: Path, stem: str) -> tuple[Path | None, Path | None, Path | None]:
    pred_dirs = sorted(p for p in out_dir.rglob(stem) if p.is_dir())
    root = pred_dirs[0] if pred_dirs else out_dir
    cifs = sorted(p for p in root.rglob("*.cif") if _path_matches_stem(p, stem))
    confs = sorted(p for p in root.rglob("confidence_*.json") if _path_matches_stem(p, stem))
    affs = sorted(p for p in root.rglob("affinity_*.json") if _path_matches_stem(p, stem))
    return (cifs[0] if cifs else None, confs[0] if confs else None, affs[0] if affs else None)


def _collect_weights() -> list[dict[str, Any]]:
    cache = Path.home() / ".boltz"
    if not cache.is_dir():
        return []
    return [
        {"filename": p.name, "bytes": p.stat().st_size, "sha256": sha256_file(p)}
        for p in sorted(cache.glob("*.ckpt"))
    ]


def main() -> None:
    t_total = time.monotonic()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    panel = manifest["bclxl_affinity_panel"]
    receptor_seq = panel["receptor_sequence"]
    compounds = panel["compounds"]

    global HAS_DIFFUSION_SAMPLES_AFFINITY
    versions = _install_boltz2()
    help_cp = run_cmd([BOLTZ_BIN, "predict", "--help"], check=False)
    help_text = help_cp.stdout + help_cp.stderr
    HAS_DIFFUSION_SAMPLES_AFFINITY = bool("--diffusion_samples_affinity" in help_text)
    log(f"Boltz-2 --diffusion_samples_affinity supported: {HAS_DIFFUSION_SAMPLES_AFFINITY}")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    (BUNDLE_DIR / "affinity_panel").mkdir(parents=True, exist_ok=True)

    batch_timings: dict[str, float] = {}

    # Step 1: run first compound via MSA server to capture one shared BCL-xL MSA
    first = compounds[0]
    p0_dir = WORK_DIR / "seed"
    p0_dir.mkdir(parents=True, exist_ok=True)
    seed_yaml = p0_dir / f"bclxl_{first['compound_id']}.yaml"
    _write_panel_yaml(seed_yaml, receptor_seq, first["smiles"], msa_file=None)
    p0_out = p0_dir / "out"
    log(f"=== BCL-xL panel seed [1/{len(compounds)}]: {first['compound_id']} ===")
    t0 = time.monotonic()
    cp0 = _run_boltz(seed_yaml, p0_out, use_msa_server=True)
    batch_timings["seed"] = round(time.monotonic() - t0, 2)
    log(f"Seed finished in {batch_timings['seed']}s (rc={cp0.returncode})")
    if cp0.returncode != 0:
        log("Seed stderr tail:\n" + cp0.stderr[-2000:])

    cached_msa: Path | None = None
    msa_cands = sorted(p0_out.rglob("*.csv")) + sorted(p0_out.rglob("*.a3m"))
    if msa_cands:
        cached_copy = WORK_DIR / f"bclxl_shared_msa{msa_cands[0].suffix}"
        shutil.copy2(msa_cands[0], cached_copy)
        cached_msa = cached_copy
        log(f"Captured shared BCL-xL MSA: {cached_msa} ({cached_msa.stat().st_size} B)")

    # Step 2: run remaining 11 compounds in one batched Boltz-2 call reusing the exact same MSA
    rest_y = WORK_DIR / "rest_yamls"
    rest_out = WORK_DIR / "rest_out"
    rest_y.mkdir(parents=True, exist_ok=True)
    for comp in compounds[1:]:
        _write_panel_yaml(
            rest_y / f"bclxl_{comp['compound_id']}.yaml",
            receptor_seq,
            comp["smiles"],
            msa_file=cached_msa,
        )
    log(f"=== BCL-xL panel rest [2..{len(compounds)}]: shared_msa={cached_msa is not None} ===")
    t0 = time.monotonic()
    cp_rest = _run_boltz(rest_y, rest_out, use_msa_server=(cached_msa is None))
    batch_timings["rest_11"] = round(time.monotonic() - t0, 2)
    log(f"Rest batch finished in {batch_timings['rest_11']}s (rc={cp_rest.returncode})")
    if cp_rest.returncode != 0:
        log("Rest stderr tail:\n" + cp_rest.stderr[-2000:])

    bundle_files: list[Path] = []
    panel_results: list[dict[str, Any]] = []
    for idx, comp in enumerate(compounds):
        cid = comp["compound_id"]
        stem = f"bclxl_{cid}"
        search_out = p0_out if idx == 0 else rest_out
        cif_src, conf_src, aff_src = _find_outputs(search_out, stem)
        reused = idx > 0 and cached_msa is not None and aff_src is not None

        rec: dict[str, Any] = {
            "compound_id": cid,
            "role": comp["role"],
            "pubchem_cid": comp["pubchem_cid"],
            "assay_id": comp["assay_id"],
            "label_source": comp["label_source"],
            "reused_cached_bclxl_msa": reused,
        }
        if cif_src is not None:
            dst = BUNDLE_DIR / "affinity_panel" / f"{stem}.cif"
            shutil.copy2(cif_src, dst)
            bundle_files.append(dst)
            rec["structure_file"] = dst.relative_to(BUNDLE_DIR).as_posix()
            rec["structure_sha256"] = sha256_file(dst)
        aff_data = None
        if aff_src is not None:
            dst = BUNDLE_DIR / "affinity_panel" / f"{stem}_affinity.json"
            shutil.copy2(aff_src, dst)
            bundle_files.append(dst)
            aff_data = json.loads(dst.read_text(encoding="utf-8"))
        conf_data = None
        if conf_src is not None:
            dst = BUNDLE_DIR / "affinity_panel" / f"{stem}_confidence.json"
            shutil.copy2(conf_src, dst)
            bundle_files.append(dst)
            conf_data = json.loads(dst.read_text(encoding="utf-8"))

        rec["status"] = "ok" if aff_data is not None else "missing_affinity"
        rec["affinity"] = aff_data
        rec["confidence"] = conf_data
        log(
            f"PANEL {cid:12s} ({comp['role']:16s}) | prob={(aff_data or {}).get('affinity_probability_binary')} | "
            f"pred_val={(aff_data or {}).get('affinity_pred_value')} | iptm={(conf_data or {}).get('iptm')}"
        )
        panel_results.append(rec)

    gpu_line = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    weights = _collect_weights()

    summary = {
        "schema_version": 1,
        "model": "boltz2",
        "batch_scope": "bclxl_12compound_affinity_panel",
        "diffusion_samples": 1,
        "diffusion_samples_affinity": 1 if HAS_DIFFUSION_SAMPLES_AFFINITY else None,
        "seed": 42,
        "license": "MIT",
        "package_versions": versions,
        "weights_observed": weights,
        "batch_timings_seconds": batch_timings,
        "runtime_observed": {
            "gpu": gpu_line,
            "python_version": platform.python_version(),
            "boltz_version": versions.get("boltz"),
            "torch_version": versions.get("torch"),
        },
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_elapsed_seconds": round(time.monotonic() - t_total, 2),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "bclxl_affinity_panel": {
            "target_name": panel["target_name"],
            "shared_msa_reused": cached_msa is not None,
            "shared_msa_sha256": sha256_file(cached_msa) if cached_msa else None,
            "compounds": panel_results,
        },
    }
    SUMMARY_OUT.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary_in_bundle = BUNDLE_DIR / "boltz2_affinity_summary.json"
    shutil.copy2(SUMMARY_OUT, summary_in_bundle)
    bundle_files.append(summary_in_bundle)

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
