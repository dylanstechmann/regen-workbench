#!/usr/bin/env python3
"""Reproducible Colab GPU runner (adaptive T4/A100) for Boltz-2 (2.2.1) Wave 1 structural benchmarks.

Scope: structural complex benchmarks plus optional PDB/cross-model evaluation of
uploaded OpenFold3 0.5.1 predictions. For the 12-compound BCL-xL affinity panel,
run ``run_boltz2_affinity_colab.py`` separately.

Expected uploaded files under /content/:
  - /content/targets_manifest.json
  - /content/structure_compare.py
  - /content/pdb_refs.tar.gz
  - (optional) /content/of3_exploratory_refs.tar.gz (all 12 OpenFold3 .cif predictions
    for PDB re-evaluation and cross-model divergence checks on exploratory complexes)

Outputs written under /content/ (atomically checkpointed per stage):
  - /content/boltz2_wave1_summary.json
  - /content/boltz2_wave1_results.tar.gz (contains list-shaped manifest.json, .cif structures,
    confidence JSONs, structure_compare.py reports, and summary)

Strictly permissive MIT open weights (jwohlwend/boltz 2.2.1) on public PDB/UniProt
sequences only. Verifies boltz2_conf.ckpt byte size and SHA-256 before loading weights.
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
OF3_EXP_TAR = CONTENT / "of3_exploratory_refs.tar.gz"
OF3_EXP_DIR = CONTENT / "of3_exploratory_refs"
BOLTZ_VENV = CONTENT / "boltz_venv"
BOLTZ_CACHE = CONTENT / "boltz_cache"
WORK_DIR = CONTENT / "boltz2-work"
BUNDLE_DIR = CONTENT / "boltz2_wave1_results"
BUNDLE_TAR = CONTENT / "boltz2_wave1_results.tar.gz"
SUMMARY_OUT = CONTENT / "boltz2_wave1_summary.json"

BOLTZ_VERSION = "2.2.1"
BIOPYTHON_PIN = "biopython>=1.84,<2"
PYYAML_PIN = "pyyaml>=6,<7"
UV_PIN = "uv>=0.5,<1"
SOFT_DEADLINE_SECONDS = 38 * 60
MAX_CONSECUTIVE_RETRY_FAILURES = 3
MAX_CMD_CAPTURE_CHARS = 65536
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")

# Pinned MIT Boltz-2 checkpoints verified before loading pickle-backed weights.
# Both checkpoints are pre-verified into BOLTZ_CACHE so `boltz predict` never fetches
# an unverified boltz2_aff.ckpt into the cache. (Note: upstream boltz==2.2.1 still fetches
# CCD mols.tar when --cache/mols is absent; pinning mols.tar is tracked for Wave 2.)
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
BOLTZ2_CONF_CKPT = BOLTZ2_CHECKPOINTS[0]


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

    run_cmd([sys.executable, "-m", "pip", "install", "-q", BIOPYTHON_PIN, PYYAML_PIN, UV_PIN], timeout=300)
    rdkit_cp = run_cmd([sys.executable, "-m", "pip", "install", "-q", "rdkit"], check=False, timeout=300)
    if rdkit_cp.returncode != 0:
        log(f"WARN: optional outer rdkit install exited {rdkit_cp.returncode}; symmetry RMSD may be unavailable.")
    if sys.version_info >= (3, 13):
        log(f"Outer Python is {platform.python_version()} (>=3.13); creating Python 3.12 venv via uv for boltz...")
        run_cmd(["uv", "venv", "--python", "3.12", str(BOLTZ_VENV)], timeout=180)
        boltz_python = str(BOLTZ_VENV / "bin" / "python")
        boltz_bin = str(BOLTZ_VENV / "bin" / "boltz")
        run_cmd(["uv", "pip", "install", "--python", boltz_python, pkg_spec, BIOPYTHON_PIN, PYYAML_PIN], timeout=900)
    else:
        run_cmd([sys.executable, "-m", "pip", "install", "-q", pkg_spec, BIOPYTHON_PIN, PYYAML_PIN], timeout=900)
        boltz_python = sys.executable
        boltz_bin = _resolve_venv_bin(boltz_python, "boltz")

    cp = run_cmd(
        [
            boltz_python,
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
        ],
        timeout=120,
    )
    versions: dict[str, str] = json.loads(cp.stdout.strip().splitlines()[-1])
    log("Installed boltz2 env packages: " + json.dumps(versions, sort_keys=True))
    if versions.get("torch_cuda_available") != "True":
        raise RuntimeError(f"CUDA not available inside Boltz-2 Python environment: {versions}")
    return BoltzRuntime(
        bin_path=boltz_bin,
        python_path=boltz_python,
        use_no_kernels=use_no_kernels,
        cache_dir=BOLTZ_CACHE,
        versions=versions,
    )


def _yaml_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _write_boltz_yaml(yaml_path: Path, chains: list[dict[str, Any]], *, msa_mode: str = "server") -> None:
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
        elif mtype == "ligand":
            lines.append("  - ligand:")
            lines.append(f"      id: {cid}")
            if "ccd" in ch:
                lines.append(f"      ccd: {ch['ccd']}")
            elif "smiles" in ch:
                lines.append(f"      smiles: {_yaml_quote(ch['smiles'])}")
    yaml_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_boltz_predict(
    runtime: BoltzRuntime,
    input_path: Path,
    out_dir: Path,
    *,
    use_msa_server: bool,
    seed: int = 42,
    diffusion_samples: int = 1,
    timeout: float = 1800.0,
    check: bool = False,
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
        str(seed),
        "--diffusion_samples",
        str(diffusion_samples),
        "--output_format",
        "mmcif",
        "--override",
    ]
    if use_msa_server:
        cmd.append("--use_msa_server")
    if runtime.use_no_kernels:
        cmd.append("--no_kernels")
    return run_cmd(cmd, check=check, timeout=timeout, stream_progress=True)


def _path_matches_stem(path: Path, stem: str) -> bool:
    if stem in path.parts or path.stem == stem or path.name.startswith(f"{stem}."):
        return True
    for prefix in ("", "confidence_", "affinity_"):
        if path.name.startswith(f"{prefix}{stem}"):
            rest = path.name[len(prefix) + len(stem):]
            if rest.startswith(".") or rest.startswith("_model"):
                return True
    return False


def _find_boltz_outputs(out_dir: Path, stem: str) -> tuple[Path | None, Path | None]:
    pred_dirs = sorted(p for p in out_dir.rglob(stem) if p.is_dir())
    root = pred_dirs[0] if pred_dirs else out_dir
    cifs = sorted(p for p in root.rglob("*.cif") if _path_matches_stem(p, stem))
    confs = sorted(p for p in root.rglob("confidence_*.json") if _path_matches_stem(p, stem))
    return (cifs[0] if cifs else None, confs[0] if confs else None)


def _evaluate_against_ref(
    sc: Any,
    target: dict[str, Any],
    ref_cif: Path,
    pred_cif: Path,
    *,
    comp_prefix: str,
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
        comp_dst = BUNDLE_DIR / "comparisons" / f"{comp_prefix}{tid}_vs_{target['pdb_id'].lower()}.json"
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
    manifest: dict[str, Any],
) -> int:
    _atomic_write_json(SUMMARY_OUT, summary)
    summary_in_bundle = BUNDLE_DIR / "boltz2_wave1_summary.json"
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
    of3_exp_cifs: dict[str, Path] = {}
    if OF3_EXP_TAR.is_file():
        _safe_extract_tar(OF3_EXP_TAR, OF3_EXP_DIR)
        for p in sorted(OF3_EXP_DIR.rglob("*.cif")):
            of3_exp_cifs[p.stem] = p

    runtime = _install_boltz2()
    verified_weights = [
        _download_and_verify_boltz_ckpt(spec, cache_dir=runtime.cache_dir) for spec in BOLTZ2_CHECKPOINTS
    ]

    if str(CONTENT) not in sys.path:
        sys.path.insert(0, str(CONTENT))
    import structure_compare as sc

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    if BUNDLE_DIR.exists():
        shutil.rmtree(BUNDLE_DIR)
    for sub in ("structures", "confidences", "comparisons"):
        (BUNDLE_DIR / sub).mkdir(parents=True, exist_ok=True)

    bundle_files: list[Path] = []
    target_results: list[dict[str, Any]] = []
    batch_timings: dict[str, float] = {}
    batch_exit_codes: dict[str, int] = {}

    # --- Part 0: Evaluate uploaded OpenFold3 0.5.1 predictions against PDB refs ---
    of3_reval_results: dict[str, Any] = {}
    if of3_exp_cifs:
        log(f"Evaluating {len(of3_exp_cifs)} uploaded OpenFold3 0.5.1 predictions via patched structure_compare.py...")
        for target in manifest["structural_targets"]:
            tid = target["id"]
            of3_cif = of3_exp_cifs.get(tid)
            ref_name = target.get("reference_cif")
            if not of3_cif or not ref_name or ref_name not in refs:
                continue
            entry: dict[str, Any] = {
                "openfold3_cif_sha256": sha256_file(of3_cif),
                "pdb_id": target.get("pdb_id"),
            }
            entry.update(
                _evaluate_against_ref(
                    sc, target, refs[ref_name], of3_cif, comp_prefix="of3_", bundle_files=bundle_files
                )
            )
            of3_reval_results[tid] = entry
            err_bits = [f"{k}={entry[k]}" for k in ("structure_compare_error", "ligand_rmsd_error") if entry.get(k)]
            log(
                f"OF3-EVAL {tid} | ca_rmsd={(entry.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
                f"partner={(entry.get('structure_compare') or {}).get('partner', {}).get('pose_ca_rmsd_angstrom')} | "
                f"lig_name={(entry.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')} | "
                f"lig_sym={(entry.get('ligand_rmsd') or {}).get('symmetry_aware_heavy_rmsd_angstrom')}"
                + (f" | ERRORS: {'; '.join(err_bits)}" if err_bits else "")
            )

    # --- Part 1: Batched Boltz-2 structural complex benchmarks (grouped by MSA mode) ---
    batch_out_dirs: dict[bool, Path] = {}
    checkpoint_files: list[Path] = list(bundle_files)
    for use_msa in (False, True):
        if time.monotonic() >= deadline:
            log(f"Soft deadline reached before Boltz-2 batch use_msa={use_msa}; stopping early.")
            break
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
        cp = _run_boltz_predict(
            runtime,
            y_dir,
            out_dir,
            use_msa_server=use_msa,
            seed=42,
            diffusion_samples=1,
            timeout=max(60.0, deadline - time.monotonic()),
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 2)
        batch_timings[label] = elapsed
        batch_exit_codes[label] = cp.returncode
        log(f"Batch {label} finished in {elapsed}s (rc={cp.returncode})")
        if cp.returncode != 0:
            log("Batch stderr tail:\n" + cp.stderr[-2000:])
        batch_out_dirs[use_msa] = out_dir
        # Accumulate stage outputs across batches so manifest.json retains earlier batches on mid-run timeout.
        for t in group:
            p_cif, p_conf = _find_boltz_outputs(out_dir, t["id"])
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
                    "model": "boltz2",
                    "checkpoint_stage": f"after_batch_{label}",
                    "package_versions": runtime.versions,
                    "weights_observed": verified_weights,
                    "batch_timings_seconds": dict(batch_timings),
                    "batch_exit_codes": dict(batch_exit_codes),
                    "runtime_observed": {"boltz_python": runtime.versions.get("boltz_python"), "no_kernels": runtime.use_no_kernels},
                    "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "epistemic_boundaries": manifest["epistemic_boundaries"],
                    "targets": [],
                    "openfold3_pdb_evaluations": of3_reval_results,
                },
                bundle_files=checkpoint_files,
                manifest=manifest,
            )

    consecutive_retry_failures = 0
    for target in manifest["structural_targets"]:
        tid = target["id"]
        use_msa = bool(target.get("use_msa", True))
        out_root = batch_out_dirs.get(use_msa)
        cif_src, conf_src = _find_boltz_outputs(out_root, tid) if out_root is not None else (None, None)

        retry_elapsed: float | None = None
        retry_err: str | None = None
        if cif_src is None:
            if time.monotonic() >= deadline:
                retry_err = "retry skipped: soft_deadline_reached"
                log(f"WARN {tid}: {retry_err}")
            elif consecutive_retry_failures >= MAX_CONSECUTIVE_RETRY_FAILURES:
                retry_err = "retry skipped: retry_failure_cap_reached"
                log(f"WARN {tid}: {retry_err}")
            else:
                log(f"Target {tid} missing from batch; retrying individually...")
                r_dir = WORK_DIR / f"retry_{tid}"
                if r_dir.exists():
                    shutil.rmtree(r_dir)
                r_dir.mkdir(parents=True, exist_ok=True)
                ypath = r_dir / f"{tid}.yaml"
                _write_boltz_yaml(ypath, target["chains"], msa_mode="server" if use_msa else "empty")
                r_out = r_dir / "out"
                t_retry = time.monotonic()
                cp = _run_boltz_predict(
                    runtime,
                    ypath,
                    r_out,
                    use_msa_server=use_msa,
                    seed=42,
                    diffusion_samples=1,
                    timeout=max(60.0, deadline - time.monotonic()),
                    check=False,
                )
                retry_elapsed = round(time.monotonic() - t_retry, 2)
                cif_src, conf_src = _find_boltz_outputs(r_out, tid)
                if cif_src is None:
                    tail = (cp.stderr or cp.stdout)[-1000:].strip()
                    retry_err = f"retry rc={cp.returncode}" + (f": {tail}" if tail else "")
                    log(f"ERROR {tid} retry failed in {retry_elapsed}s: {retry_err[:300]}")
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
        if retry_elapsed is not None:
            record["retry_elapsed_seconds"] = retry_elapsed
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
                _evaluate_against_ref(
                    sc, target, refs[ref_name], pred_cif_dst, comp_prefix="", bundle_files=bundle_files
                )
            )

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
            except Exception as xexc:  # noqa: BLE001
                record["cross_model_error"] = str(xexc)

        err_bits = [
            f"{k}={record[k]}"
            for k in ("structure_compare_error", "ligand_rmsd_error", "cross_model_error", "confidence_parse_error")
            if record.get(k)
        ]
        log(
            f"EVAL {tid} | iptm={(conf_data or {}).get('iptm')} | "
            f"ca_rmsd={(record.get('structure_compare') or {}).get('alignment', {}).get('ca_rmsd_angstrom')} | "
            f"lig_rmsd={(record.get('ligand_rmsd') or {}).get('atom_name_heavy_rmsd_angstrom')}"
            + (f" | ERRORS: {'; '.join(err_bits)}" if err_bits else "")
        )
        target_results.append(record)

    gpu_line = _query_gpu_line()
    try:
        outer_biopython = importlib.metadata.version("biopython")
    except importlib.metadata.PackageNotFoundError:
        outer_biopython = runtime.versions.get("biopython")

    summary = {
        "schema_version": 1,
        "model": "boltz2",
        "batch_scope": "structural_benchmarks_and_openfold3_eval",
        "seed": 42,
        "diffusion_samples": 1,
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
            "biopython_version": outer_biopython,
            "boltz_venv_biopython_version": runtime.versions.get("biopython"),
        },
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_elapsed_seconds": round(time.monotonic() - t_total, 2),
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "targets": target_results,
        "openfold3_pdb_evaluations": of3_reval_results,
    }
    n_files = _flush_checkpoint_bundle(summary=summary, bundle_files=bundle_files, manifest=manifest)
    log(f"Bundle written: {BUNDLE_TAR} ({BUNDLE_TAR.stat().st_size} B, {n_files} hashed files)")
    print("__COLAB_RUNTIME_OBSERVED__=" + json.dumps(summary["runtime_observed"], sort_keys=True), flush=True)

    failed = [
        r["id"]
        for r in target_results
        if r.get("status") != "ok" or r.get("structure_compare_error") or r.get("ligand_rmsd_error") or r.get("cross_model_error")
    ]
    if failed:
        log(f"Batch completed with failed target(s): {failed}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
