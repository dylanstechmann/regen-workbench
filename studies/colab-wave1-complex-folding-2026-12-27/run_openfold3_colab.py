#!/usr/bin/env python3
"""Reproducible Colab GPU runner (adaptive T4/A100) for OpenFold3 (0.5.1) Wave 1 complex benchmarks.

Expected uploaded files under /content/:
  - /content/targets_manifest.json
  - /content/structure_compare.py
  - /content/pdb_refs.tar.gz

Outputs written under /content/ (atomically checkpointed per stage):
  - /content/of3_wave1_summary.json
  - /content/of3_wave1_results.tar.gz (contains list-shaped manifest.json, .cif structures,
    confidence JSONs, structure_compare.py reports, and summary)

Strictly permissive open weights (OpenFold3 Apache-2.0 / OpenBind-0) on public PDB/UniProt
sequences only. Fails closed on checkpoint size or SHA-256 mismatch before loading weights.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CONTENT = Path("/content")
MANIFEST_PATH = CONTENT / "targets_manifest.json"
STRUCTURE_COMPARE_PATH = CONTENT / "structure_compare.py"
REFS_TAR = CONTENT / "pdb_refs.tar.gz"
REFS_DIR = CONTENT / "pdb_refs"
PARAMS_DIR = CONTENT / "of3-params"
OF3_VENV = CONTENT / "of3_venv"
WORK_DIR = CONTENT / "of3-work"
BUNDLE_DIR = CONTENT / "of3_wave1_results"
BUNDLE_TAR = CONTENT / "of3_wave1_results.tar.gz"
SUMMARY_OUT = CONTENT / "of3_wave1_summary.json"

BIOPYTHON_PIN = "biopython>=1.84,<2"
UV_PIN = "uv>=0.5,<1"
SOFT_DEADLINE_SECONDS = 38 * 60
MAX_CONSECUTIVE_RETRY_FAILURES = 3
MAX_CMD_CAPTURE_CHARS = 65536
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
OPENFOLD3_SPEC_RE = re.compile(r"^openfold3==[0-9]+\.[0-9]+\.[0-9]+\Z")


@dataclass(frozen=True)
class Of3Runtime:
    bin_path: str
    python_path: str
    versions: dict[str, str]


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}Z] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_venv_bin(python_path: str, bin_name: str) -> str:
    sibling = Path(python_path).parent / bin_name
    if sibling.is_file():
        return str(sibling)
    found = shutil.which(bin_name)
    return found if found else str(sibling)


def _validate_safe_name(name: str, label: str) -> str:
    if not isinstance(name, str) or not SAFE_NAME_RE.fullmatch(name) or ".." in name:
        raise RuntimeError(f"Unsafe {label}: {name!r}")
    return name


def _validate_manifest_inputs(manifest: dict[str, Any]) -> None:
    ckpt_spec = manifest.get("openfold3_checkpoint") or {}
    pkg_spec = str(ckpt_spec.get("package_spec", ""))
    if not OPENFOLD3_SPEC_RE.fullmatch(pkg_spec):
        raise RuntimeError(f"Unsupported openfold3 package_spec in manifest: {pkg_spec!r}")
    url = str(ckpt_spec.get("url", ""))
    if not url.startswith("https://"):
        raise RuntimeError(f"Checkpoint URL must use https://: {url!r}")
    _validate_safe_name(str(ckpt_spec.get("filename", "")), "checkpoint filename")
    raw_bytes = ckpt_spec.get("expected_bytes")
    if isinstance(raw_bytes, bool) or not isinstance(raw_bytes, int) or raw_bytes <= 0:
        raise RuntimeError(f"Checkpoint expected_bytes must be a positive integer: {raw_bytes!r}")
    expected_sha = ckpt_spec.get("expected_sha256")
    if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}\Z", expected_sha):
        raise RuntimeError(f"Checkpoint expected_sha256 must be 64 hex characters: {expected_sha!r}")
    for target in manifest.get("structural_targets") or []:
        _validate_safe_name(str(target.get("id", "")), "target id")
        ref_name = target.get("reference_cif")
        if ref_name is not None:
            _validate_safe_name(str(ref_name), "reference_cif")
            ref_sha = target.get("reference_sha256")
            if not isinstance(ref_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}\Z", ref_sha):
                raise RuntimeError(
                    f"Missing or invalid reference_sha256 for target {target.get('id')!r}: {ref_sha!r}"
                )
        pdb_id = target.get("pdb_id")
        if pdb_id is not None:
            _validate_safe_name(str(pdb_id), "pdb_id")


def _query_gpu_line() -> str:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return ""
    try:
        cp = subprocess.run(
            [smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return cp.stdout.strip() if cp.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _kill_proc_group(proc: subprocess.Popen[str]) -> None:
    try:
        if os.name != "nt":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except OSError:
        try:
            proc.kill()
        except OSError:
            pass


def _drain_text_stream(stream: Any, buf: deque[str], lock: threading.Lock, *, mirror: bool) -> None:
    if stream is None:
        return
    kept = 0
    try:
        for line in stream:
            if mirror:
                sys.stdout.write(line)
                sys.stdout.flush()
            with lock:
                buf.append(line)
                kept += len(line)
                while kept > MAX_CMD_CAPTURE_CHARS and len(buf) > 1:
                    kept -= len(buf.popleft())
    finally:
        try:
            stream.close()
        except OSError:
            pass


def run_cmd(
    cmd: list[str],
    *,
    check: bool = True,
    timeout: float = 1800.0,
    stream_progress: bool = False,
) -> subprocess.CompletedProcess[str]:
    log("RUN: " + " ".join(cmd))
    popen_kwargs: dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, **popen_kwargs)
    out_buf: deque[str] = deque()
    err_buf: deque[str] = deque()
    out_lock = threading.Lock()
    err_lock = threading.Lock()
    t_out = threading.Thread(
        target=_drain_text_stream, args=(proc.stdout, out_buf, out_lock), kwargs={"mirror": stream_progress}, daemon=True
    )
    t_err = threading.Thread(
        target=_drain_text_stream, args=(proc.stderr, err_buf, err_lock), kwargs={"mirror": stream_progress}, daemon=True
    )
    t_out.start()
    t_err.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_proc_group(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    except BaseException:
        _kill_proc_group(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        raise
    finally:
        t_out.join(timeout=5)
        t_err.join(timeout=5)

    with out_lock:
        stdout_txt = "".join(out_buf)[-MAX_CMD_CAPTURE_CHARS:]
    with err_lock:
        stderr_txt = "".join(err_buf)[-MAX_CMD_CAPTURE_CHARS:]
    if timed_out:
        msg = f"Command timed out after {timeout:.0f}s: {' '.join(cmd)}"
        log("WARN: " + msg)
        if check:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout, output=stdout_txt, stderr=stderr_txt)
        return subprocess.CompletedProcess(cmd, 124, stdout=stdout_txt, stderr=(stderr_txt + "\n" + msg).strip())

    cp = subprocess.CompletedProcess(cmd, proc.returncode if proc.returncode is not None else 1, stdout=stdout_txt, stderr=stderr_txt)
    if check and cp.returncode != 0:
        log("STDOUT tail:\n" + cp.stdout[-2500:])
        log("STDERR tail:\n" + cp.stderr[-2500:])
        raise RuntimeError(f"Command failed ({cp.returncode}): {' '.join(cmd)}")
    return cp


MAX_TAR_MEMBERS = 1000
MAX_TAR_BYTES = 256 * 1024 * 1024


def _safe_extract_tar(
    tar_path: Path,
    dest: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_bytes: int = MAX_TAR_BYTES,
) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    dest_root = dest.resolve()
    validated: list[tarfile.TarInfo] = []
    total_bytes = 0
    with tarfile.open(tar_path, "r:gz") as tf:
        for member in tf:
            if len(validated) >= max_members:
                raise RuntimeError(f"Tar archive {tar_path} exceeds member limit ({max_members})")
            if (
                member.issym()
                or member.islnk()
                or not (member.isfile() or member.isdir())
                or "\x00" in member.name
                or "\\" in member.name
                or ":" in member.name
                or member.name.startswith("/")
                or ".." in Path(member.name).parts
            ):
                raise RuntimeError(f"Unsafe tar member in {tar_path}: {member.name}")
            if member.size < 0:
                raise RuntimeError(f"Unsafe negative tar member size in {tar_path}: {member.name}")
            total_bytes += member.size
            if total_bytes > max_bytes:
                raise RuntimeError(f"Tar archive {tar_path} exceeds byte limit ({max_bytes} B)")
            target_path = (dest_root / member.name).resolve(strict=False)
            if not target_path.is_relative_to(dest_root):
                raise RuntimeError(f"Unsafe tar member escape in {tar_path}: {member.name}")
            validated.append(member)
        for member in validated:
            if sys.version_info >= (3, 12):
                tf.extract(member, dest_root, filter="data")
            else:
                tf.extract(member, dest_root)


def _extract_refs(manifest: dict[str, Any], *, refs_tar: Path = REFS_TAR, refs_dir: Path = REFS_DIR) -> dict[str, Path]:
    _safe_extract_tar(refs_tar, refs_dir)
    refs: dict[str, Path] = {}
    for target in manifest["structural_targets"]:
        ref_name = target.get("reference_cif")
        if not ref_name:
            continue
        ref_path = refs_dir / ref_name
        if not ref_path.is_file():
            raise RuntimeError(f"Missing extracted reference CIF: {ref_path}")
        expected_sha = target.get("reference_sha256")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}\Z", expected_sha):
            raise RuntimeError(f"Missing or invalid reference_sha256 for reference CIF {ref_name}: {expected_sha!r}")
        expected_sha = expected_sha.lower()
        actual_sha = sha256_file(ref_path)
        if actual_sha != expected_sha:
            raise RuntimeError(f"Reference CIF SHA-256 mismatch for {ref_name}: {actual_sha} != {expected_sha}")
        refs[ref_name] = ref_path
    return refs


def _install_openfold3(pkg_spec: str) -> Of3Runtime:
    run_cmd([sys.executable, "-m", "pip", "install", "-q", BIOPYTHON_PIN, UV_PIN], timeout=300)
    cp = run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec], check=False, timeout=900)
    if cp.returncode == 0:
        of3_python = sys.executable
        of3_bin = _resolve_venv_bin(of3_python, "run_openfold")
    else:
        log(f"Native pip install of {pkg_spec} failed on Python {platform.python_version()}; falling back to uv Python 3.12 venv...")
        log("Native pip stderr tail:\n" + cp.stderr[-1500:])
        run_cmd(["uv", "venv", "--python", "3.12", str(OF3_VENV)], timeout=180)
        of3_python = str(OF3_VENV / "bin" / "python")
        of3_bin = str(OF3_VENV / "bin" / "run_openfold")
        run_cmd(["uv", "pip", "install", "--python", of3_python, pkg_spec, BIOPYTHON_PIN], timeout=900)

    ver_cp = run_cmd(
        [
            of3_python,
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
        ],
        timeout=120,
    )
    versions: dict[str, str] = json.loads(ver_cp.stdout.strip().splitlines()[-1])
    log("Installed openfold3 env packages: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside OpenFold3 Python environment: {versions}")
    return Of3Runtime(bin_path=of3_bin, python_path=of3_python, versions=versions)


def _download_and_verify_checkpoint(
    ckpt_spec: dict[str, Any],
    *,
    params_dir: Path = PARAMS_DIR,
) -> tuple[Path, int, str]:
    filename = _validate_safe_name(str(ckpt_spec["filename"]), "checkpoint filename")
    url = str(ckpt_spec["url"])
    if not url.startswith("https://"):
        raise RuntimeError(f"Checkpoint URL must use https://: {url!r}")
    raw_bytes = ckpt_spec.get("expected_bytes")
    if isinstance(raw_bytes, bool) or not isinstance(raw_bytes, int) or raw_bytes <= 0:
        raise RuntimeError(f"Checkpoint expected_bytes must be a positive integer: {raw_bytes!r}")
    expected_bytes = raw_bytes
    expected_sha256 = str(ckpt_spec.get("expected_sha256", "")).lower()
    if not re.fullmatch(r"[0-9a-f]{64}\Z", expected_sha256):
        raise RuntimeError(f"Checkpoint expected_sha256 must be 64 hex characters: {expected_sha256!r}")
    params_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = params_dir / filename
    if not ckpt_path.is_file() or ckpt_path.stat().st_size != expected_bytes:
        run_cmd(
            [
                "curl",
                "-fSL",
                "--connect-timeout",
                "30",
                "--speed-time",
                "60",
                "--speed-limit",
                "10240",
                "--retry",
                "3",
                "--retry-delay",
                "5",
                "-o",
                str(ckpt_path),
                "--",
                url,
            ],
            timeout=900,
        )
    actual_bytes = ckpt_path.stat().st_size
    actual_sha256 = sha256_file(ckpt_path)
    log(f"Checkpoint {ckpt_path.name}: {actual_bytes} B, sha256={actual_sha256}")
    if actual_bytes != expected_bytes or actual_sha256 != expected_sha256:
        try:
            ckpt_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError(
            f"Checkpoint integrity mismatch before loading pickle-backed weights: "
            f"bytes={actual_bytes} (expected {expected_bytes}), sha256={actual_sha256} (expected {expected_sha256})"
        )
    return ckpt_path, actual_bytes, actual_sha256


def _build_query_entry(target: dict[str, Any]) -> dict[str, Any]:
    """Build pinned OpenFold3 0.5.1 query entry (ccd_codes is list[str])."""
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
                entry["ccd_codes"] = [ch["ccd"]]
            elif "smiles" in ch:
                entry["smiles"] = ch["smiles"]
        chains.append(entry)
    return {"chains": chains}


def _detect_gpu_and_runner_yaml(runtime: Of3Runtime) -> tuple[dict[str, Any], Path | None]:
    """Detect GPU compute capability/VRAM and emit a low_mem runner.yaml on <24 GiB or <sm_80 GPUs."""
    probe = (
        "import json, torch\n"
        "cap = torch.cuda.get_device_capability(0)\n"
        "props = torch.cuda.get_device_properties(0)\n"
        "print(json.dumps({'name': props.name, 'cc_major': cap[0], 'cc_minor': cap[1], 'vram_gib': round(props.total_memory / 2**30, 2)}))\n"
    )
    cp = run_cmd([runtime.python_path, "-c", probe], timeout=60)
    gpu = json.loads(cp.stdout.strip().splitlines()[-1])
    log("OpenFold3 GPU probe: " + json.dumps(gpu, sort_keys=True))
    runner_yaml: Path | None = None
    if gpu["vram_gib"] < 24.0 or gpu["cc_major"] < 8:
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        runner_yaml = WORK_DIR / "runner_adaptive.yaml"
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


def _predict_cmd(
    of3_bin: str,
    query_path: Path,
    out_dir: Path,
    ckpt_path: Path,
    *,
    use_msa: bool,
    runner_yaml: Path | None = None,
) -> list[str]:
    """Build exact pinned OpenFold3 0.5.1 predict CLI command."""
    cmd = [
        of3_bin,
        "predict",
        "--query-json",
        str(query_path),
        "--output-dir",
        str(out_dir),
        "--inference-ckpt-path",
        str(ckpt_path),
        f"--use-msa-server={'True' if use_msa else 'False'}",
        "--num-diffusion-samples=1",
        "--num-model-seeds=1",
    ]
    if runner_yaml is not None:
        cmd.extend(["--runner-yaml", str(runner_yaml)])
    return cmd


def _path_matches_target(path: Path, tid: str) -> bool:
    if tid in path.parts or path.stem == tid:
        return True
    if path.name.startswith(f"{tid}."):
        return True
    if path.name.startswith(f"{tid}_"):
        suffix = path.name[len(tid) + 1:]
        return suffix.startswith(("model", "seed", "confid", "sample"))
    return False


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


def _evaluate_against_ref(
    sc: Any,
    target: dict[str, Any],
    ref_cif: Path,
    pred_cif: Path,
    *,
    bundle_files: list[Path],
) -> dict[str, Any]:
    """Run structure_compare.py, alt-partner checks, and receptor-frame ligand RMSD for one prediction."""
    tid = target["id"]
    ev = target["eval"]
    out: dict[str, Any] = {}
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
        comp = sc.compare(ref_cif, pred_cif, **comp_kwargs)
        comp_dst = BUNDLE_DIR / "comparisons" / f"{tid}_vs_{target['pdb_id'].lower()}.json"
        comp_dst.write_text(json.dumps(comp, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        bundle_files.append(comp_dst)
        out["structure_compare"] = comp
        alt_partners = ev.get("alt_partner_chains") or []
        if alt_partners and ev.get("reference_partner_chain"):
            alt_reports = {}
            for alt_ch in alt_partners:
                try:
                    alt_comp = sc.compare(
                        ref_cif,
                        pred_cif,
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
                except Exception as alt_exc:  # noqa: BLE001
                    alt_reports[f"cand_partner_{alt_ch}"] = {"error": str(alt_exc)}
            out["alt_partner_comparisons"] = alt_reports
    except Exception as comp_exc:  # noqa: BLE001
        out["structure_compare_error"] = str(comp_exc)

    if ev.get("ligand_ccd"):
        try:
            out["ligand_rmsd"] = sc.compute_ligand_rmsd_in_receptor_frame(
                ref_cif,
                pred_cif,
                reference_chain=ev["reference_chain"],
                candidate_chain=ev["candidate_chain"],
                ligand_ccd=ev["ligand_ccd"],
                min_coverage=ev.get("min_coverage", 0.75),
                min_identity=ev.get("min_identity", 0.98),
            )
        except Exception as lig_exc:  # noqa: BLE001
            out["ligand_rmsd_error"] = str(lig_exc)
    return out


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _flush_checkpoint_bundle(
    *,
    summary: dict[str, Any],
    bundle_files: list[Path],
    ckpt_path: Path,
    ckpt_bytes: int,
    ckpt_sha256: str,
    manifest: dict[str, Any],
) -> int:
    _atomic_write_json(SUMMARY_OUT, summary)
    summary_in_bundle = BUNDLE_DIR / "of3_wave1_summary.json"
    shutil.copy2(SUMMARY_OUT, summary_in_bundle)

    file_entries = []
    seen: set[str] = set()
    for p in sorted([*bundle_files, summary_in_bundle], key=lambda x: x.relative_to(BUNDLE_DIR).as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(BUNDLE_DIR).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        file_entries.append({"path": rel, "sha256": sha256_file(p), "bytes": p.stat().st_size})
    bundle_manifest = {
        "schema_version": 1,
        "provider": "google_colab_adc",
        "model": "openfold3",
        "openfold3_version": summary["package_versions"].get("openfold3"),
        "checkpoint": ckpt_path.name,
        "checkpoint_bytes": ckpt_bytes,
        "checkpoint_sha256": ckpt_sha256,
        "created_utc": summary["created_utc"],
        "runtime_observed": summary["runtime_observed"],
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "files": file_entries,
    }
    _atomic_write_json(BUNDLE_DIR / "manifest.json", bundle_manifest)

    tar_tmp = BUNDLE_TAR.with_name(f"{BUNDLE_TAR.name}.tmp")
    with tarfile.open(tar_tmp, "w:gz") as tf:
        for item in sorted(BUNDLE_DIR.rglob("*")):
            if item.is_file():
                tf.add(item, arcname=item.relative_to(BUNDLE_DIR).as_posix())
    os.replace(tar_tmp, BUNDLE_TAR)
    return len(file_entries)


def _check_required_uploads() -> None:
    required = [
        (MANIFEST_PATH, "studies/colab-wave1-complex-folding-2026-12-27/targets_manifest.json:/content/targets_manifest.json"),
        (STRUCTURE_COMPARE_PATH, "tools/structure_compare.py:/content/structure_compare.py"),
        (REFS_TAR, "data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz"),
    ]
    missing = [f"{path} (--upload {spec})" for path, spec in required if not path.is_file()]
    if missing:
        raise RuntimeError("Missing required uploaded file(s) under /content/:\n  " + "\n  ".join(missing))


def main() -> None:
    t_total = time.monotonic()
    deadline = t_total + SOFT_DEADLINE_SECONDS
    _check_required_uploads()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    _validate_manifest_inputs(manifest)
    refs = _extract_refs(manifest)

    ckpt_spec = manifest["openfold3_checkpoint"]
    runtime = _install_openfold3(ckpt_spec["package_spec"])
    ckpt_path, ckpt_bytes, ckpt_sha256 = _download_and_verify_checkpoint(ckpt_spec)
    gpu_probe, runner_yaml = _detect_gpu_and_runner_yaml(runtime)

    if str(CONTENT) not in sys.path:
        sys.path.insert(0, str(CONTENT))
    import structure_compare as sc

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    (BUNDLE_DIR / "structures").mkdir(parents=True, exist_ok=True)
    (BUNDLE_DIR / "confidences").mkdir(parents=True, exist_ok=True)
    (BUNDLE_DIR / "comparisons").mkdir(parents=True, exist_ok=True)

    gpu_line = _query_gpu_line()
    try:
        outer_biopython = importlib.metadata.version("biopython")
    except importlib.metadata.PackageNotFoundError:
        outer_biopython = runtime.versions.get("biopython")

    batch_dirs: dict[bool, Path] = {}
    batch_timings: dict[str, float] = {}
    batch_exit_codes: dict[str, int] = {}
    checkpoint_files: list[Path] = []

    for use_msa in (False, True):
        if time.monotonic() >= deadline:
            log(f"Soft deadline reached before batch use_msa={use_msa}; stopping early to preserve outputs.")
            break
        group = [t for t in manifest["structural_targets"] if bool(t.get("use_msa", True)) is use_msa]
        if not group:
            continue
        label = "msa" if use_msa else "nomsa"
        b_work = WORK_DIR / f"batch_{label}"
        if b_work.exists():
            shutil.rmtree(b_work)
        b_work.mkdir(parents=True, exist_ok=True)
        qpath = b_work / "query.json"
        qdoc = {"queries": {t["id"]: _build_query_entry(t) for t in group}}
        qpath.write_text(json.dumps(qdoc, indent=2) + "\n", encoding="utf-8")
        out_dir = b_work / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        log(f"=== OpenFold3 batch ({label}): {len(group)} target(s): {[t['id'] for t in group]} ===")
        t0 = time.monotonic()
        rem = max(60.0, deadline - time.monotonic())
        cp = run_cmd(
            _predict_cmd(runtime.bin_path, qpath, out_dir, ckpt_path, use_msa=use_msa, runner_yaml=runner_yaml),
            check=False,
            timeout=rem,
            stream_progress=True,
        )
        elapsed = round(time.monotonic() - t0, 2)
        batch_timings[label] = elapsed
        batch_exit_codes[label] = cp.returncode
        log(f"Batch {label} finished in {elapsed}s (rc={cp.returncode})")
        if cp.returncode != 0:
            log("Batch stderr tail:\n" + cp.stderr[-2500:])
            combined_low = (cp.stderr + cp.stdout).lower()
            if runner_yaml is not None and ("invalid preset" in combined_low or "validationerror" in combined_low):
                log("Disabling custom runner_yaml and retrying this batch once with default runner...")
                runner_yaml = None
                shutil.rmtree(out_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                t_retry = time.monotonic()
                cp = run_cmd(
                    _predict_cmd(runtime.bin_path, qpath, out_dir, ckpt_path, use_msa=use_msa, runner_yaml=None),
                    check=False,
                    timeout=max(60.0, deadline - time.monotonic()),
                    stream_progress=True,
                )
                batch_timings[f"{label}_retry_default_runner"] = round(time.monotonic() - t_retry, 2)
                batch_exit_codes[f"{label}_retry_default_runner"] = cp.returncode
                if cp.returncode != 0:
                    log("Default-runner retry stderr tail:\n" + cp.stderr[-2500:])
        batch_dirs[use_msa] = out_dir
        # Accumulate stage outputs across batches so manifest.json retains earlier batches on mid-run timeout.
        for t in group:
            p_cif, p_conf = _find_target_outputs(out_dir, t["id"])
            if p_cif is not None:
                dst = BUNDLE_DIR / "structures" / f"{t['id']}.cif"
                shutil.copy2(p_cif, dst)
                checkpoint_files.append(dst)
            if p_conf is not None:
                dst = BUNDLE_DIR / "confidences" / f"{t['id']}_confidence.json"
                shutil.copy2(p_conf, dst)
                checkpoint_files.append(dst)
        if checkpoint_files:
            _flush_checkpoint_bundle(
                summary={
                    "schema_version": 1,
                    "model": "openfold3",
                    "checkpoint_stage": f"after_batch_{label}",
                    "package_versions": runtime.versions,
                    "batch_timings_seconds": dict(batch_timings),
                    "batch_exit_codes": dict(batch_exit_codes),
                    "runtime_observed": {
                        "gpu": gpu_line,
                        "of3_python": runtime.versions.get("of3_python"),
                        "adaptive_low_mem": runner_yaml is not None,
                    },
                    "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "epistemic_boundaries": manifest["epistemic_boundaries"],
                    "targets": [],
                },
                bundle_files=checkpoint_files,
                ckpt_path=ckpt_path,
                ckpt_bytes=ckpt_bytes,
                ckpt_sha256=ckpt_sha256,
                manifest=manifest,
            )

    target_results: list[dict[str, Any]] = []
    bundle_files: list[Path] = []
    consecutive_retry_failures = 0

    for target in manifest["structural_targets"]:
        tid = target["id"]
        use_msa = bool(target.get("use_msa", True))
        out_root = batch_dirs.get(use_msa)
        pred_cif_src, conf_src = _find_target_outputs(out_root, tid) if out_root is not None else (None, None)

        fallback_elapsed = None
        fallback_error = None
        if pred_cif_src is None:
            if time.monotonic() >= deadline:
                fallback_error = "retry skipped: soft_deadline_reached"
                log(f"WARN {tid}: {fallback_error}")
            elif consecutive_retry_failures >= MAX_CONSECUTIVE_RETRY_FAILURES:
                fallback_error = "retry skipped: retry_failure_cap_reached"
                log(f"WARN {tid}: {fallback_error}")
            else:
                log(f"Target {tid} missing from batch output; retrying individually...")
                t_work = WORK_DIR / f"retry_{tid}"
                if t_work.exists():
                    shutil.rmtree(t_work)
                t_work.mkdir(parents=True, exist_ok=True)
                qpath = t_work / "query.json"
                qpath.write_text(
                    json.dumps({"queries": {tid: _build_query_entry(target)}}, indent=2) + "\n",
                    encoding="utf-8",
                )
                r_out = t_work / "out"
                r_out.mkdir(parents=True, exist_ok=True)
                t0 = time.monotonic()
                cp = run_cmd(
                    _predict_cmd(runtime.bin_path, qpath, r_out, ckpt_path, use_msa=use_msa, runner_yaml=runner_yaml),
                    check=False,
                    timeout=max(60.0, deadline - time.monotonic()),
                    stream_progress=True,
                )
                fallback_elapsed = round(time.monotonic() - t0, 2)
                pred_cif_src, conf_src = _find_target_outputs(r_out, tid)
                if pred_cif_src is None:
                    tail = (cp.stderr or cp.stdout)[-1000:].strip()
                    fallback_error = f"retry rc={cp.returncode}" + (f": {tail}" if tail else "")
                    log(f"ERROR {tid} retry failed in {fallback_elapsed}s: {fallback_error[:300]}")
                    consecutive_retry_failures += 1
                else:
                    consecutive_retry_failures = 0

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
            except (OSError, json.JSONDecodeError) as exc:
                record["confidence_parse_error"] = f"{type(exc).__name__}: {exc}"
                log(f"WARN {tid}: failed to parse confidence JSON: {exc}")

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
            record.update(
                _evaluate_against_ref(sc, target, refs[ref_name], pred_cif_dst, bundle_files=bundle_files)
            )

        err_bits = [
            f"{k}={record[k]}"
            for k in ("structure_compare_error", "ligand_rmsd_error", "confidence_parse_error")
            if record.get(k)
        ]
        log(
            f"EVAL {tid} | ca_rmsd={(record.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
            f"partner_rmsd={(record.get('structure_compare') or {}).get('partner', {}).get('pose_ca_rmsd_angstrom')} | "
            f"lig_rmsd={(record.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')}"
            + (f" | ERRORS: {'; '.join(err_bits)}" if err_bits else "")
        )
        target_results.append(record)

    summary = {
        "schema_version": 1,
        "model": "openfold3",
        "num_diffusion_samples": 1,
        "num_model_seeds": 1,
        "adaptive_runner_yaml": str(runner_yaml.name) if runner_yaml is not None else None,
        "adaptive_precision": "32-true" if runner_yaml is not None else "bf16-mixed",
        "adaptive_low_mem": runner_yaml is not None,
        "gpu_probe": gpu_probe,
        "package_versions": runtime.versions,
        "checkpoint": {
            "filename": ckpt_path.name,
            "bytes": ckpt_bytes,
            "sha256": ckpt_sha256,
            "verified_against_expected": True,
        },
        "batch_timings_seconds": batch_timings,
        "batch_exit_codes": batch_exit_codes,
        "runtime_observed": {
            "gpu": gpu_line,
            "python_version": platform.python_version(),
            "of3_python": runtime.versions.get("of3_python"),
            "openfold3_version": runtime.versions.get("openfold3"),
            "torch_version": runtime.versions.get("torch"),
            "torch_cuda_version": runtime.versions.get("torch_cuda_version"),
            "biopython_version": outer_biopython,
            "adaptive_low_mem": runner_yaml is not None,
        },
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_elapsed_seconds": round(time.monotonic() - t_total, 2),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "targets": target_results,
    }
    n_files = _flush_checkpoint_bundle(
        summary=summary,
        bundle_files=bundle_files,
        ckpt_path=ckpt_path,
        ckpt_bytes=ckpt_bytes,
        ckpt_sha256=ckpt_sha256,
        manifest=manifest,
    )
    log(f"Bundle written: {BUNDLE_TAR} ({BUNDLE_TAR.stat().st_size} B, {n_files} hashed files)")
    print("__COLAB_RUNTIME_OBSERVED__=" + json.dumps(summary["runtime_observed"], sort_keys=True), flush=True)

    failed_targets = [
        r["id"]
        for r in target_results
        if r.get("status") != "ok" or r.get("structure_compare_error") or r.get("ligand_rmsd_error")
    ]
    if failed_targets:
        log(f"Batch completed with failed target(s): {failed_targets}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
