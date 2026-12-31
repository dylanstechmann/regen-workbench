#!/usr/bin/env python3
"""Reproducible Colab GPU runner (adaptive T4/A100) for Boltz-2 (2.2.1) BCL-xL affinity control panel.

Runs cleanly as a standalone <=38 min batch so the 12-compound control panel
(5 active_control + 5 inactive_control selective MCL-1 inhibitors + 2 candidate)
shares one deterministic BCL-xL MSA and emits a list-shaped manifest.json.

Expected uploaded files under /content/:
  - /content/targets_manifest.json

Outputs written under /content/ (atomically checkpointed):
  - /content/boltz2_affinity_summary.json
  - /content/boltz2_affinity_results.tar.gz

Strictly permissive MIT open weights (jwohlwend/boltz 2.2.1). Verifies both
boltz2_conf.ckpt and boltz2_aff.ckpt byte sizes and SHA-256 digests before loading
pickle-backed weights. Predicted affinities are in-silico surrogate scores only,
never measured IC50, Ki, or Kd.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import hashlib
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
BOLTZ_VENV = CONTENT / "boltz_venv"
BOLTZ_CACHE = CONTENT / "boltz_cache"
WORK_DIR = CONTENT / "boltz2-aff-work"
BUNDLE_DIR = CONTENT / "boltz2_affinity_results"
BUNDLE_TAR = CONTENT / "boltz2_affinity_results.tar.gz"
SUMMARY_OUT = CONTENT / "boltz2_affinity_summary.json"

BOLTZ_VERSION = "2.2.1"
PYYAML_PIN = "pyyaml>=6,<7"
UV_PIN = "uv>=0.5,<1"
SOFT_DEADLINE_SECONDS = 38 * 60
MAX_CONSECUTIVE_RETRY_FAILURES = 3
MAX_CMD_CAPTURE_CHARS = 65536
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")

# Pinned MIT Boltz-2 checkpoints verified before loading pickle-backed weights.
# (Note: upstream boltz==2.2.1 still fetches CCD mols.tar when --cache/mols is absent;
# pinning mols.tar is tracked for Wave 2.)
BOLTZ2_CHECKPOINTS = (
    {
        "filename": "boltz2_conf.ckpt",
        "url": "https://huggingface.co/boltz-community/boltz-2/resolve/main/boltz2_conf.ckpt",
        "expected_bytes": 2_286_561_469,
        "expected_sha256": "090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1",
    },
    {
        "filename": "boltz2_aff.ckpt",
        "url": "https://huggingface.co/boltz-community/boltz-2/resolve/main/boltz2_aff.ckpt",
        "expected_bytes": 2_062_139_170,
        "expected_sha256": "dcc5cd3722b1c9eaa34267e4ae32f55cbbf1963f4c19319381ccfa30fdd2ca9e",
    },
)


@dataclass(frozen=True)
class BoltzRuntime:
    bin_path: str
    python_path: str
    use_no_kernels: bool
    cache_dir: Path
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


def _detect_gpu_cc_major() -> int:
    try:
        import torch as _t
        if _t.cuda.is_available():
            return int(_t.cuda.get_device_capability(0)[0])
    except Exception as exc:  # noqa: BLE001
        log(f"WARN: outer torch CUDA capability probe failed ({exc}); trying nvidia-smi...")
    smi = shutil.which("nvidia-smi")
    if smi:
        try:
            cp = subprocess.run(
                [smi, "--query-gpu=compute_cap", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            first = cp.stdout.strip().splitlines()[0].strip() if cp.returncode == 0 and cp.stdout.strip() else ""
            if first:
                return int(first.split(".", 1)[0])
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            log(f"WARN: nvidia-smi compute_cap probe failed ({exc})")
    log("WARN: GPU compute capability unverified; defaulting safely to cc_major=7 (--no_kernels)")
    return 7


def _validate_safe_name(name: str, label: str) -> str:
    if not isinstance(name, str) or not SAFE_NAME_RE.fullmatch(name) or ".." in name:
        raise RuntimeError(f"Unsafe {label}: {name!r}")
    return name


def _validate_manifest_inputs(manifest: dict[str, Any]) -> None:
    panel = manifest.get("bclxl_affinity_panel") or {}
    for comp in panel.get("compounds") or []:
        _validate_safe_name(str(comp.get("compound_id", "")), "compound_id")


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
        log("STDOUT tail:\n" + cp.stdout[-2000:])
        log("STDERR tail:\n" + cp.stderr[-2000:])
        raise RuntimeError(f"Command failed ({cp.returncode}): {' '.join(cmd)}")
    return cp


def _download_and_verify_boltz_ckpt(spec: dict[str, Any], *, cache_dir: Path = BOLTZ_CACHE) -> dict[str, Any]:
    filename = _validate_safe_name(str(spec.get("filename", "")), "checkpoint filename")
    url = str(spec.get("url", ""))
    if not url.startswith("https://"):
        raise RuntimeError(f"Checkpoint URL must use https://: {url!r}")
    raw_bytes = spec.get("expected_bytes")
    if isinstance(raw_bytes, bool) or not isinstance(raw_bytes, int) or raw_bytes <= 0:
        raise RuntimeError(f"Checkpoint expected_bytes must be a positive integer: {raw_bytes!r}")
    expected_bytes = raw_bytes
    expected_sha256 = str(spec.get("expected_sha256", "")).lower()
    if not re.fullmatch(r"[0-9a-f]{64}\Z", expected_sha256):
        raise RuntimeError(f"Checkpoint expected_sha256 must be 64 hex characters: {expected_sha256!r}")
    cache_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = cache_dir / filename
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
    if actual_bytes != expected_bytes or actual_sha256 != expected_sha256:
        try:
            ckpt_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError(
            f"Boltz-2 checkpoint integrity mismatch before loading pickle-backed weights: "
            f"{ckpt_path.name} bytes={actual_bytes} (expected {expected_bytes}), "
            f"sha256={actual_sha256} (expected {expected_sha256})"
        )
    log(f"Verified checkpoint {ckpt_path.name}: {actual_bytes} B, sha256={actual_sha256}")
    return {
        "filename": ckpt_path.name,
        "bytes": actual_bytes,
        "sha256": actual_sha256,
        "verified_before_load": True,
    }


def _install_boltz2() -> BoltzRuntime:
    cc_major = _detect_gpu_cc_major()
    use_no_kernels = cc_major < 8
    pkg_spec = f"boltz=={BOLTZ_VERSION}" if use_no_kernels else f"boltz[cuda]=={BOLTZ_VERSION}"
    log(f"GPU cc_major={cc_major} -> installing {pkg_spec} (no_kernels={use_no_kernels})")

    run_cmd([sys.executable, "-m", "pip", "install", "-q", UV_PIN], timeout=300)
    if sys.version_info >= (3, 13):
        run_cmd(["uv", "venv", "--python", "3.12", str(BOLTZ_VENV)], timeout=180)
        boltz_python = str(BOLTZ_VENV / "bin" / "python")
        boltz_bin = str(BOLTZ_VENV / "bin" / "boltz")
        run_cmd(["uv", "pip", "install", "--python", boltz_python, pkg_spec, PYYAML_PIN], timeout=900)
    else:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec, PYYAML_PIN], timeout=900)
        boltz_python = sys.executable
        boltz_bin = _resolve_venv_bin(boltz_python, "boltz")

    cp = run_cmd(
        [
            boltz_python,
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
        ],
        timeout=120,
    )
    versions: dict[str, str] = json.loads(cp.stdout.strip().splitlines()[-1])
    log("Installed boltz2 affinity env: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside Boltz-2 env: {versions}")
    return BoltzRuntime(
        bin_path=boltz_bin,
        python_path=boltz_python,
        use_no_kernels=use_no_kernels,
        cache_dir=BOLTZ_CACHE,
        versions=versions,
    )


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


def _run_boltz(
    runtime: BoltzRuntime,
    input_path: Path,
    out_dir: Path,
    *,
    use_msa_server: bool,
    timeout: float = 1800.0,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        runtime.bin_path,
        "predict",
        str(input_path),
        "--out_dir",
        str(out_dir),
        "--cache",
        str(runtime.cache_dir),
        "--model",
        "boltz2",
        "--seed",
        "42",
        "--diffusion_samples",
        "1",
        "--diffusion_samples_affinity",
        "1",
        "--output_format",
        "mmcif",
        "--override",
    ]
    if use_msa_server:
        cmd.append("--use_msa_server")
    if runtime.use_no_kernels:
        cmd.append("--no_kernels")
    return run_cmd(cmd, check=False, timeout=timeout, stream_progress=True)


def _path_matches_stem(path: Path, stem: str) -> bool:
    if stem in path.parts or path.stem == stem or path.name.startswith(f"{stem}."):
        return True
    for prefix in ("", "confidence_", "affinity_"):
        if path.name.startswith(f"{prefix}{stem}"):
            rest = path.name[len(prefix) + len(stem):]
            if rest.startswith(".") or rest.startswith("_model"):
                return True
    return False


def _find_outputs(out_dir: Path, stem: str) -> tuple[Path | None, Path | None, Path | None]:
    pred_dirs = sorted(p for p in out_dir.rglob(stem) if p.is_dir())
    root = pred_dirs[0] if pred_dirs else out_dir
    cifs = sorted(p for p in root.rglob("*.cif") if _path_matches_stem(p, stem))
    confs = sorted(p for p in root.rglob("confidence_*.json") if _path_matches_stem(p, stem))
    affs = sorted(p for p in root.rglob("affinity_*.json") if _path_matches_stem(p, stem))
    return (cifs[0] if cifs else None, confs[0] if confs else None, affs[0] if affs else None)


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _flush_checkpoint_bundle(
    *,
    summary: dict[str, Any],
    bundle_files: list[Path],
    manifest: dict[str, Any],
) -> int:
    _atomic_write_json(SUMMARY_OUT, summary)
    summary_in_bundle = BUNDLE_DIR / "boltz2_affinity_summary.json"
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
        "model": "boltz2",
        "boltz_version": summary["package_versions"].get("boltz"),
        "weights_observed": summary["weights_observed"],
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
    if not MANIFEST_PATH.is_file():
        raise RuntimeError(
            f"Missing required uploaded file under /content/: {MANIFEST_PATH} "
            "(--upload studies/colab-wave1-complex-folding-2026-12-27/targets_manifest.json:/content/targets_manifest.json)"
        )


def main() -> None:
    t_total = time.monotonic()
    deadline = t_total + SOFT_DEADLINE_SECONDS
    _check_required_uploads()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    _validate_manifest_inputs(manifest)
    panel = manifest["bclxl_affinity_panel"]
    receptor_seq = panel["receptor_sequence"]
    compounds = panel["compounds"]

    runtime = _install_boltz2()
    verified_weights = [
        _download_and_verify_boltz_ckpt(spec, cache_dir=runtime.cache_dir) for spec in BOLTZ2_CHECKPOINTS
    ]

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    (BUNDLE_DIR / "affinity_panel").mkdir(parents=True, exist_ok=True)

    batch_timings: dict[str, float] = {}
    batch_exit_codes: dict[str, int] = {}

    # Step 1: run first compound via MSA server to capture one verified shared BCL-xL MSA
    first = compounds[0]
    p0_dir = WORK_DIR / "seed"
    p0_dir.mkdir(parents=True, exist_ok=True)
    seed_yaml = p0_dir / f"bclxl_{first['compound_id']}.yaml"
    _write_panel_yaml(seed_yaml, receptor_seq, first["smiles"], msa_file=None)
    p0_out = p0_dir / "out"
    log(f"=== BCL-xL panel seed [1/{len(compounds)}]: {first['compound_id']} ===")
    t0 = time.monotonic()
    cp0 = _run_boltz(runtime, seed_yaml, p0_out, use_msa_server=True, timeout=max(60.0, deadline - time.monotonic()))
    batch_timings["seed"] = round(time.monotonic() - t0, 2)
    batch_exit_codes["seed"] = cp0.returncode
    log(f"Seed finished in {batch_timings['seed']}s (rc={cp0.returncode})")
    if cp0.returncode != 0:
        log("Seed stderr tail:\n" + cp0.stderr[-2000:])

    cached_msa: Path | None = None
    if cp0.returncode == 0:
        msa_cands = [
            p for p in (sorted(p0_out.rglob("*.csv")) + sorted(p0_out.rglob("*.a3m")))
            if p.is_file() and p.stat().st_size > 0
        ]
        if msa_cands:
            cached_copy = WORK_DIR / f"bclxl_shared_msa{msa_cands[0].suffix}"
            shutil.copy2(msa_cands[0], cached_copy)
            cached_msa = cached_copy
            log(f"Captured shared BCL-xL MSA: {cached_msa} ({cached_msa.stat().st_size} B)")

    # Checkpoint seed compound outputs immediately before launching the 11-compound batch.
    seed_stem = f"bclxl_{first['compound_id']}"
    s_cif, s_conf, s_aff = _find_outputs(p0_out, seed_stem) if p0_out.exists() else (None, None, None)
    seed_files: list[Path] = []
    for src, suffix in ((s_cif, ".cif"), (s_conf, "_confidence.json"), (s_aff, "_affinity.json")):
        if src is not None:
            dst = BUNDLE_DIR / "affinity_panel" / f"{seed_stem}{suffix}"
            shutil.copy2(src, dst)
            seed_files.append(dst)
    if seed_files:
        _flush_checkpoint_bundle(
            summary={
                "schema_version": 1,
                "model": "boltz2",
                "checkpoint_stage": "after_seed",
                "package_versions": runtime.versions,
                "weights_observed": verified_weights,
                "batch_timings_seconds": dict(batch_timings),
                "batch_exit_codes": dict(batch_exit_codes),
                "runtime_observed": {"boltz_python": runtime.versions.get("boltz_python"), "no_kernels": runtime.use_no_kernels},
                "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "epistemic_boundaries": manifest["epistemic_boundaries"],
                "bclxl_affinity_panel": {"target_name": panel["target_name"], "compounds": []},
            },
            bundle_files=seed_files,
            manifest=manifest,
        )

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
    if time.monotonic() < deadline:
        log(f"=== BCL-xL panel rest [2..{len(compounds)}]: shared_msa={cached_msa is not None} ===")
        t0 = time.monotonic()
        cp_rest = _run_boltz(
            runtime,
            rest_y,
            rest_out,
            use_msa_server=(cached_msa is None),
            timeout=max(60.0, deadline - time.monotonic()),
        )
        batch_timings["rest_11"] = round(time.monotonic() - t0, 2)
        batch_exit_codes["rest_11"] = cp_rest.returncode
        log(f"Rest batch finished in {batch_timings['rest_11']}s (rc={cp_rest.returncode})")
        if cp_rest.returncode != 0:
            log("Rest stderr tail:\n" + cp_rest.stderr[-2000:])

    bundle_files: list[Path] = []
    panel_results: list[dict[str, Any]] = []
    consecutive_retry_failures = 0

    for idx, comp in enumerate(compounds):
        cid = comp["compound_id"]
        stem = f"bclxl_{cid}"
        search_out = p0_out if idx == 0 else rest_out
        cif_src, conf_src, aff_src = _find_outputs(search_out, stem) if search_out.exists() else (None, None, None)

        retry_elapsed: float | None = None
        retry_error: str | None = None
        if aff_src is None:
            if time.monotonic() >= deadline:
                retry_error = "retry skipped: soft_deadline_reached"
                log(f"WARN {cid}: {retry_error}")
            elif consecutive_retry_failures >= MAX_CONSECUTIVE_RETRY_FAILURES:
                retry_error = "retry skipped: retry_failure_cap_reached"
                log(f"WARN {cid}: {retry_error}")
            else:
                log(f"Compound {cid} missing affinity output; retrying individually...")
                r_dir = WORK_DIR / f"retry_{cid}"
                if r_dir.exists():
                    shutil.rmtree(r_dir)
                r_dir.mkdir(parents=True, exist_ok=True)
                ry = r_dir / f"{stem}.yaml"
                _write_panel_yaml(ry, receptor_seq, comp["smiles"], msa_file=cached_msa)
                r_out = r_dir / "out"
                t_retry = time.monotonic()
                cp_retry = _run_boltz(
                    runtime,
                    ry,
                    r_out,
                    use_msa_server=(cached_msa is None),
                    timeout=max(60.0, deadline - time.monotonic()),
                )
                retry_elapsed = round(time.monotonic() - t_retry, 2)
                r_cif, r_conf, r_aff = _find_outputs(r_out, stem)
                cif_src = r_cif or cif_src
                conf_src = r_conf or conf_src
                aff_src = r_aff
                if aff_src is None:
                    consecutive_retry_failures += 1
                    tail = (cp_retry.stderr or cp_retry.stdout)[-1000:].strip()
                    retry_error = f"retry rc={cp_retry.returncode}" + (f": {tail}" if tail else "")
                    log(f"ERROR {cid} retry failed in {retry_elapsed}s: {retry_error[:300]}")
                else:
                    consecutive_retry_failures = 0

        reused = idx > 0 and cached_msa is not None and aff_src is not None
        rec: dict[str, Any] = {
            "compound_id": cid,
            "role": comp["role"],
            "pubchem_cid": comp["pubchem_cid"],
            "assay_id": comp["assay_id"],
            "label_source": comp["label_source"],
            "reused_cached_bclxl_msa": reused,
        }
        if retry_elapsed is not None:
            rec["retry_elapsed_seconds"] = retry_elapsed
        if retry_error is not None and aff_src is None:
            rec["error"] = retry_error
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
            try:
                aff_data = json.loads(dst.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                rec["affinity_parse_error"] = f"{type(exc).__name__}: {exc}"
                log(f"WARN {cid}: failed to parse affinity JSON: {exc}")
        conf_data = None
        if conf_src is not None:
            dst = BUNDLE_DIR / "affinity_panel" / f"{stem}_confidence.json"
            shutil.copy2(conf_src, dst)
            bundle_files.append(dst)
            try:
                conf_data = json.loads(dst.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                rec["confidence_parse_error"] = f"{type(exc).__name__}: {exc}"
                log(f"WARN {cid}: failed to parse confidence JSON: {exc}")

        rec["status"] = "ok" if aff_data is not None else "missing_affinity"
        rec["affinity"] = aff_data
        rec["confidence"] = conf_data
        log(
            f"PANEL {cid:12s} ({comp['role']:16s}) | prob={(aff_data or {}).get('affinity_probability_binary')} | "
            f"pred_val={(aff_data or {}).get('affinity_pred_value')} | iptm={(conf_data or {}).get('iptm')}"
            + (f" | status={rec['status']}" if rec["status"] != "ok" else "")
        )
        panel_results.append(rec)

    gpu_line = _query_gpu_line()

    summary = {
        "schema_version": 1,
        "model": "boltz2",
        "batch_scope": "bclxl_12compound_affinity_panel",
        "diffusion_samples": 1,
        "diffusion_samples_affinity": 1,
        "seed": 42,
        "no_kernels": runtime.use_no_kernels,
        "license": "MIT",
        "package_versions": runtime.versions,
        "weights_observed": verified_weights,
        "batch_timings_seconds": batch_timings,
        "batch_exit_codes": batch_exit_codes,
        "runtime_observed": {
            "gpu": gpu_line,
            "python_version": platform.python_version(),
            "boltz_python": runtime.versions.get("boltz_python"),
            "boltz_version": runtime.versions.get("boltz"),
            "torch_version": runtime.versions.get("torch"),
            "torch_cuda_version": runtime.versions.get("torch_cuda_version"),
            "no_kernels": runtime.use_no_kernels,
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
    n_files = _flush_checkpoint_bundle(summary=summary, bundle_files=bundle_files, manifest=manifest)
    log(f"Bundle written: {BUNDLE_TAR} ({BUNDLE_TAR.stat().st_size} B, {n_files} hashed files)")
    print("__COLAB_RUNTIME_OBSERVED__=" + json.dumps(summary["runtime_observed"], sort_keys=True), flush=True)

    missing = [r["compound_id"] for r in panel_results if r.get("status") != "ok"]
    if missing:
        log(f"Affinity panel completed with missing compound(s): {missing}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
