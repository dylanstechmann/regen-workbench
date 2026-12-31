#!/usr/bin/env python3
"""Standalone, secret-safe Google Colab GPU runner for TalkFold (Boltz-2 v2.2.1).

Designed for BOTH:
1. The connected **Colab MCP server** (`colab_new` -> `colab_upload` ->
   `colab_exec(background=True)` -> `colab_download` -> `colab_stop`), and
2. Standalone `tools/colab_dispatch.py` (emits `__COLAB_RUNTIME_OBSERVED__=<json>`).

Architecture (Path A — direct `Boltz2Runner` hooks):
- `--stage cache`: runs `Boltz2Runner.dump_baseline()` on Colab GPU and writes
  `talkfold_cache_bundle.tar.gz` (`b0_sample_0.cif`, `x0_extra.npz`,
  `di0_lite.npz`, `token_map.json`, `meta.json`, `confidence.json`, optional
  pre-fetched `msas/*.a3m`, and `cache_manifest.json`).
- Host stage (NOT run on Colab by default): generates and reviews `edit.json`
  locally using a non-Anthropic backend (`codex`, `agy`, `openai`, `gemini`) —
  zero LLM API keys are ever uploaded to the Colab VM.
- `--stage steer`: safely extracts `--cache-tar`, validates `--edit-json` with
  TalkFold's `verify_edit_json()`, runs `Boltz2Runner.steer_and_rollout()` with
  locked final-recycle-only TTO settings, and writes
  `talkfold_steer_bundle.tar.gz` (`b0_sample_0.cif`, `sample_0..N-1.cif`,
  `confidence.json`, `edit.json`, `steer_manifest.json`, and `cache_manifest.json`).

Security, licensing & epistemic boundaries:
- Pure-Python importable offline without `torch`/`boltz`/`talkfold` installed.
- Never vendors TalkFold source code; installs pinned upstream commit
  `holymollyhao/talkfold` @ `e525e82c9171bc3074fc146f23dfa71fdc26f0be`
  (`LicenseRef-MITNC-1.0`) externally inside an isolated Python 3.12 venv.
- Rejects `--stage agent` unless `--allow-remote-agent` is explicitly passed,
  rejects `claude`/`anthropic` backends, and refuses non-`boltz2` backbones.
- Verifies `boltz2_conf.ckpt` byte count (`2,286,561,469`) and SHA-256 before
  loading pickle-backed weights (deleting corrupt files on mismatch), and uses
  symlink/traversal-safe tar extraction for CCD `mols.tar` and cache bundles.
- All outputs remain strictly `in_silico_or_synthetic_only`
  (`confirmatory_claim_allowed=False`, `scientific_review="not_established_by_this_tool"`).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import Any, Sequence

UPSTREAM_TALKFOLD_REPO = "https://github.com/holymollyhao/talkfold.git"
DEFAULT_TALKFOLD_REF = "e525e82c9171bc3074fc146f23dfa71fdc26f0be"  # SECRETS-GUARD-IGNORE
UPSTREAM_LICENSE = "LicenseRef-MITNC-1.0"  # SECRETS-GUARD-IGNORE
BOLTZ_VERSION = "2.2.1"
UV_PIN = "uv==0.9.18"
COLABFOLD_MSA_URL = "https://api.colabfold.com"

# Verified Boltz-2 v2.2.1 structure checkpoint (matched against Wave 1 live audit)
BOLTZ2_CONF_CKPT: dict[str, Any] = {
    "filename": "boltz2_conf.ckpt",
    "url": "https://huggingface.co/boltz-community/boltz-2/resolve/main/boltz2_conf.ckpt",
    "expected_bytes": 2_286_561_469,
    "expected_sha256": "090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1",
}
BOLTZ2_MOLS_TAR_URL = "https://huggingface.co/boltz-community/boltz-2/resolve/main/mols.tar"

SUPPORTED_COLAB_BACKBONES = frozenset({"boltz2"})
FORBIDDEN_BACKENDS = frozenset({"claude", "claude-code", "anthropic"})
FORBIDDEN_API_PROVIDERS = frozenset({"anthropic", "claude"})
ALLOWED_STAGES = ("cache", "steer", "agent")

DEFAULT_VENV_DIR = Path("/content/tf_boltz2_venv")
DEFAULT_BOLTZ_CACHE = Path("/content/boltz2_cache")

MAX_TAR_MEMBERS = 60_000  # Boltz-2 CCD mols.tar contains ~45k small molecule pickles
MAX_TAR_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
MAX_CACHE_TAR_MEMBERS = 256
MAX_CACHE_TAR_BYTES = 256 * 1024 * 1024
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,80}$")


class ColabRunnerError(RuntimeError):
    """Fail-closed TalkFold Colab runner error."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log(msg: str) -> None:
    print(f"[talkfold-colab {_utc_now()}] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_safe_relpath(raw: str) -> bool:
    if not raw or "\x00" in raw or "\\" in raw or ":" in raw:
        return False
    p_pos = PurePosixPath(raw)
    p_win = PureWindowsPath(raw)
    if p_pos.is_absolute() or p_win.is_absolute() or bool(p_win.drive):
        return False
    return ".." not in p_pos.parts


def safe_extract_tar(
    tar_path: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_CACHE_TAR_MEMBERS,
    max_total_bytes: int = MAX_CACHE_TAR_BYTES,
) -> list[Path]:
    """Safely extract a tar/tar.gz archive, rejecting symlinks, hardlinks, and path escapes."""
    if tar_path.is_symlink() or not tar_path.is_file():
        raise ColabRunnerError(f"archive must be a regular non-symlink file: {tar_path.name}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve(strict=False)
    extracted: list[Path] = []
    total_bytes = 0
    try:
        with tarfile.open(tar_path, "r:*") as tf:
            members = tf.getmembers()
            if len(members) > max_members:
                raise ColabRunnerError(
                    f"archive {tar_path.name} exceeds member limit ({len(members)} > {max_members})"
                )
            for member in members:
                if member.issym() or member.islnk() or member.isdev() or member.isfifo():
                    raise ColabRunnerError(
                        f"archive {tar_path.name} contains forbidden link/special member: {member.name!r}"
                    )
                norm = member.name.lstrip("./") if member.name.startswith("./") else member.name
                if not norm or norm == ".":
                    continue
                if not _is_safe_relpath(norm):
                    raise ColabRunnerError(
                        f"archive {tar_path.name} contains unsafe member path: {member.name!r}"
                    )
                target = (dest_resolved / norm).resolve(strict=False)
                try:
                    target.relative_to(dest_resolved)
                except ValueError as exc:
                    raise ColabRunnerError(
                        f"archive member escapes destination: {member.name!r}"
                    ) from exc
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if not member.isfile():
                    raise ColabRunnerError(f"unsupported tar member type: {member.name!r}")
                if member.size < 0:
                    raise ColabRunnerError(f"negative member size in {tar_path.name}: {member.name!r}")
                total_bytes += member.size
                if total_bytes > max_total_bytes:
                    raise ColabRunnerError(
                        f"archive {tar_path.name} exceeds byte limit ({max_total_bytes} B)"
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(member)
                if src is None:
                    raise ColabRunnerError(f"failed to extract {member.name!r}")
                with src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst, length=65536)
                extracted.append(target)
    except tarfile.TarError as exc:
        raise ColabRunnerError(f"corrupt tar archive {tar_path.name}: {exc}") from exc
    return extracted


def validate_runner_request(
    spec: Any,
    *,
    stage: str,
    allow_remote_agent: bool = False,
    talkfold_ref: str = DEFAULT_TALKFOLD_REF,
) -> dict[str, Any]:
    """Fail-closed offline validation of stage, backbone, ref, and MITNC-1.0 boundaries."""
    if stage not in ALLOWED_STAGES:
        raise ColabRunnerError(f"invalid --stage {stage!r}; expected one of {ALLOWED_STAGES}")
    if stage == "agent" and not allow_remote_agent:
        raise ColabRunnerError(
            "--stage agent is refused on Colab by default so LLM API keys stay on the host; "
            "run constraint generation locally (or pass --allow-remote-agent explicitly)"
        )
    if not isinstance(talkfold_ref, str) or not SAFE_REF_RE.fullmatch(talkfold_ref) or ".." in talkfold_ref:
        raise ColabRunnerError(f"unsafe --talkfold-ref: {talkfold_ref!r}")
    if not isinstance(spec, dict):
        raise ColabRunnerError("steering spec must be a JSON object")
    if spec.get("schema_version") != "talkfold-steering-request/1":
        raise ColabRunnerError(
            f"unexpected spec schema_version {spec.get('schema_version')!r}; expected 'talkfold-steering-request/1'"
        )
    backbone = spec.get("backbone")
    if backbone not in SUPPORTED_COLAB_BACKBONES:
        raise ColabRunnerError(
            f"talkfold_colab_runner.py supports backbone(s) {sorted(SUPPORTED_COLAB_BACKBONES)} only; "
            f"got {backbone!r} (use regen talkfold run-local on a local GPU for other backbones)"
        )
    ab = spec.get("agent_backend")
    if isinstance(ab, dict):
        backend = str(ab.get("backend") or "").strip().lower()
        api_provider = str(ab.get("api_provider") or "").strip().lower()
        if backend in FORBIDDEN_BACKENDS or api_provider in FORBIDDEN_API_PROVIDERS:
            raise ColabRunnerError(
                f"backend={backend!r} / api_provider={api_provider!r} is forbidden by upstream "
                f"{UPSTREAM_LICENSE} (MIT + NO CLAUDE)"
            )
    ep = spec.get("epistemic_boundaries")
    if (
        not isinstance(ep, dict)
        or ep.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only"
        or ep.get("confirmatory_claim_allowed") is not False
        or ep.get("clinical_or_cosmetic_intervention_authorized") is not False
        or ep.get("scientific_review") != "not_established_by_this_tool"
        or ep.get("license_review_required") is not True
    ):
        raise ColabRunnerError("spec epistemic_boundaries invariants failed")
    chains = spec.get("chains")
    if not isinstance(chains, list) or not chains:
        raise ColabRunnerError("spec must declare at least one chain")
    return spec


def verify_checkpoint_file(
    ckpt_path: Path,
    *,
    expected_bytes: int = int(BOLTZ2_CONF_CKPT["expected_bytes"]),
    expected_sha256: str = str(BOLTZ2_CONF_CKPT["expected_sha256"]),
) -> dict[str, Any]:
    """Verify byte count and SHA-256 of a checkpoint before loading weights; unlink on mismatch."""
    if not SHA256_RE.fullmatch(expected_sha256.lower()):
        raise ColabRunnerError(f"invalid expected_sha256: {expected_sha256!r}")
    if ckpt_path.is_symlink() or not ckpt_path.is_file():
        raise ColabRunnerError(f"checkpoint file missing or symlinked: {ckpt_path}")
    actual_bytes = ckpt_path.stat().st_size
    actual_sha = sha256_file(ckpt_path)
    if actual_bytes != expected_bytes or actual_sha != expected_sha256.lower():
        try:
            ckpt_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise ColabRunnerError(
            f"Boltz-2 checkpoint SHA-256/size mismatch before loading weights: "
            f"{ckpt_path.name} bytes={actual_bytes} (expected {expected_bytes}), "
            f"sha256={actual_sha} (expected {expected_sha256.lower()})"
        )
    return {
        "filename": ckpt_path.name,
        "bytes": actual_bytes,
        "sha256": actual_sha,
        "verified_before_load": True,
    }


def _run_cmd(cmd: Sequence[str], *, timeout: float = 1200.0) -> subprocess.CompletedProcess[str]:
    _log("RUN: " + " ".join(str(c) for c in cmd))
    cp = subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if cp.returncode != 0:
        tail = (cp.stderr or cp.stdout or "")[-1200:]
        raise ColabRunnerError(f"command failed (rc={cp.returncode}): {cmd[0]}: {tail}")
    return cp


def _curl_download(url: str, dest: Path, *, timeout: float = 900.0) -> None:
    if not url.startswith("https://"):
        raise ColabRunnerError(f"download URL must use https://: {url!r}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp.{os.getpid()}")
    try:
        _run_cmd(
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
                str(tmp),
                "--",
                url,
            ],
            timeout=timeout,
        )
        os.replace(tmp, dest)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def ensure_boltz2_cache(cache_dir: Path) -> dict[str, Any]:
    """Download & SHA-256-verify boltz2_conf.ckpt and safely extract CCD mols/."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = cache_dir / str(BOLTZ2_CONF_CKPT["filename"])
    exp_bytes = int(BOLTZ2_CONF_CKPT["expected_bytes"])
    if not ckpt_path.is_file() or ckpt_path.stat().st_size != exp_bytes:
        _log(f"Downloading {ckpt_path.name} ({exp_bytes:,} bytes)...")
        _curl_download(str(BOLTZ2_CONF_CKPT["url"]), ckpt_path, timeout=900.0)
    ckpt_meta = verify_checkpoint_file(ckpt_path)
    _log(f"Verified {ckpt_path.name}: {ckpt_meta['bytes']} B, sha256={ckpt_meta['sha256'][:16]}...")

    mols_dir = cache_dir / "mols"
    mols_tar = cache_dir / "mols.tar"
    mols_sha: str | None = None
    if not mols_dir.is_dir() or not any(mols_dir.iterdir()):
        if not mols_tar.is_file():
            _log("Downloading Boltz-2 CCD mols.tar...")
            _curl_download(BOLTZ2_MOLS_TAR_URL, mols_tar, timeout=900.0)
        mols_sha = sha256_file(mols_tar)
        _log(f"Safely extracting mols.tar (sha256={mols_sha[:16]}...)...")
        safe_extract_tar(
            mols_tar,
            cache_dir,
            max_members=MAX_TAR_MEMBERS,
            max_total_bytes=MAX_TAR_TOTAL_BYTES,
        )
    elif mols_tar.is_file():
        mols_sha = sha256_file(mols_tar)
    return {
        "boltz2_conf_ckpt": ckpt_meta,
        "mols_tar_sha256": mols_sha,
        "mols_dir_ready": mols_dir.is_dir(),
    }


def _ensure_venv_and_reexec(args: argparse.Namespace) -> None:
    """Create isolated Python 3.12 venv with boltz==2.2.1 + pinned TalkFold and re-exec."""
    venv_dir = Path(args.venv_dir)
    venv_py = venv_dir / "bin" / "python"
    need_bootstrap = True
    if venv_py.is_file():
        probe = subprocess.run(
            [str(venv_py), "-c", "import boltz, talkfold, torch; print('ok')"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if probe.returncode == 0 and "ok" in probe.stdout:
            need_bootstrap = False

    if need_bootstrap:
        _log(f"Bootstrapping isolated Python 3.12 TalkFold+Boltz-2 venv at {venv_dir}...")
        if not shutil.which("uv"):
            _run_cmd([sys.executable, "-m", "pip", "install", "-q", UV_PIN], timeout=300)
        if not venv_py.is_file():
            _run_cmd(["uv", "venv", "--python", "3.12", str(venv_dir)], timeout=180)
        _run_cmd(
            [
                "uv",
                "pip",
                "install",
                "--python",
                str(venv_py),
                f"boltz=={BOLTZ_VERSION}",
                "biotite>=0.40",
                "einops",
                "gemmi",
                "tqdm",
                "pyyaml>=6.0",
            ],
            timeout=1200,
        )
        tf_src_dir = venv_dir / "_talkfold_src"
        if tf_src_dir.exists():
            shutil.rmtree(tf_src_dir)
        _run_cmd(["git", "clone", "--quiet", UPSTREAM_TALKFOLD_REPO, str(tf_src_dir)], timeout=300)
        _run_cmd(["git", "-C", str(tf_src_dir), "checkout", "--quiet", args.talkfold_ref], timeout=60)
        _run_cmd(
            ["uv", "pip", "install", "--python", str(venv_py), "--no-deps", str(tf_src_dir)],
            timeout=300,
        )
        _log("Isolated TalkFold + Boltz-2 venv ready.")

    reexec_cmd = [str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:], "--in-venv"]
    _log("Re-executing inside isolated venv...")
    proc = subprocess.run(reexec_cmd, check=False)
    raise SystemExit(proc.returncode)


def _gpu_telemetry() -> dict[str, Any]:
    info: dict[str, Any] = {
        "python_version": platform.python_version(),
        "cuda_available": False,
        "gpu_name": "none",
        "gpu_cc": None,
        "gpu_vram_gb": None,
    }
    try:
        import importlib.metadata as md
        import torch

        info["torch_version"] = torch.__version__
        info["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            info["gpu_name"] = props.name
            info["gpu_cc"] = f"{props.major}.{props.minor}"
            info["gpu_vram_gb"] = round(props.total_memory / (1024**3), 2)
        for pkg in ("boltz", "talkfold", "biotite", "numpy"):
            try:
                info[f"{pkg}_version"] = md.version(pkg)
            except md.PackageNotFoundError:
                info[f"{pkg}_version"] = "not_installed"
    except Exception as exc:
        info["probe_warning"] = f"{type(exc).__name__}: {exc}"
    return info


def _prefetch_colabfold_msas(
    spec: dict[str, Any],
    msa_dir: Path,
) -> dict[str, Path]:
    """Opt-in ColabFold MMseqs2 MSA fetch returning {chain_id: a3m_path}."""
    from boltz.data.msa.mmseqs2 import run_mmseqs2  # type: ignore[import-not-found]

    msa_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path] = {}
    for ch in spec["chains"]:
        if ch.get("entity_type") not in ("protein", "modified_protein"):
            continue
        cid = str(ch["chain_id"])
        seq = str(ch["sequence"]).strip().upper()
        _log(f"Fetching opt-in ColabFold MSA for chain {cid} ({len(seq)} aa)...")
        a3m_lines = run_mmseqs2(
            [seq],
            str(msa_dir / f"mmseqs_{cid}"),
            use_env=True,
            use_pairing=False,
            host_url=COLABFOLD_MSA_URL,
            pairing_strategy="greedy",
        )
        out_a3m = msa_dir / f"{spec['target_id']}_{cid}.a3m"
        if isinstance(a3m_lines, list) and a3m_lines:
            out_a3m.write_text(str(a3m_lines[0]), encoding="utf-8")
        else:
            raise ColabRunnerError(f"ColabFold MSA server returned empty output for chain {cid}")
        result[cid] = out_a3m
    return result


def _build_target_spec(
    spec: dict[str, Any],
    *,
    msa_map: dict[str, Path],
    spec_dir: Path,
) -> Any:
    from talkfold.types import ChainSpec, TargetSpec  # type: ignore[import-not-found]

    chain_specs = []
    for ch in spec["chains"]:
        cid = str(ch["chain_id"])
        msa_p = msa_map.get(cid)
        if msa_p is None and ch.get("msa_relpath"):
            rel = str(ch["msa_relpath"])
            if not _is_safe_relpath(rel):
                raise ColabRunnerError(f"unsafe msa_relpath: {rel!r}")
            cand = (spec_dir / rel).resolve(strict=False)
            if cand.is_file():
                msa_p = cand
        chain_specs.append(
            ChainSpec(
                chain_id=cid,
                entity_type=ch["entity_type"],
                sequence=ch.get("sequence"),
                smiles=ch.get("smiles"),
                ccd=ch.get("ccd"),
                msa_path=msa_p,
                count=int(ch.get("count", 1)),
            )
        )
    return TargetSpec(
        target_id=str(spec["target_id"]),
        chains=tuple(chain_specs),
        instruction=str(spec["instruction"]),
    )


def _pack_tar_gz(tar_path: Path, items: Sequence[tuple[Path, str]]) -> dict[str, Any]:
    tar_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tar_path.with_name(f".{tar_path.name}.tmp.{os.getpid()}")
    file_hashes: list[dict[str, Any]] = []
    with tarfile.open(tmp, "w:gz") as tf:
        for src, arcname in items:
            if not src.is_file() or src.is_symlink():
                raise ColabRunnerError(f"cannot archive missing or symlinked file: {src}")
            tf.add(src, arcname=arcname, recursive=False)
            file_hashes.append({
                "path": arcname,
                "bytes": src.stat().st_size,
                "sha256": sha256_file(src),
            })
    os.replace(tmp, tar_path)
    return {
        "archive": tar_path.name,
        "bytes": tar_path.stat().st_size,
        "sha256": sha256_file(tar_path),
        "files": file_hashes,
    }


def _emit_runtime_marker(payload: dict[str, Any]) -> None:
    line = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    print(f"__COLAB_RUNTIME_OBSERVED__={line}", flush=True)


def run_stage_cache(args: argparse.Namespace, spec: dict[str, Any], spec_sha: str) -> dict[str, Any]:
    from talkfold.backbones.boltz2 import Boltz2Runner  # type: ignore[import-not-found]

    out_dir = Path(args.out_dir)
    cache_out = out_dir / "cache"
    cache_out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.boltz_cache)
    cache_meta = ensure_boltz2_cache(cache_dir)

    use_msa_server = bool(args.use_msa_server or spec.get("use_msa_server", False))
    msa_dir = cache_out / "msas"
    msa_map = _prefetch_colabfold_msas(spec, msa_dir) if use_msa_server else {}
    target_spec = _build_target_spec(spec, msa_map=msa_map, spec_dir=Path(args.spec).resolve().parent)
    has_msa = any(ch.msa_path is not None for ch in target_spec.chains)

    st = spec["steering"]
    seed = int(st["base_seed"]) + int(args.seed_idx) * 1009
    num_recycles = st.get("num_recycles")
    num_sampling_steps = int(st.get("num_sampling_steps", 200))

    _log(f"Loading Boltz2Runner (use_msa={has_msa}, seed={seed}, recycles={num_recycles})...")
    t0 = time.monotonic()
    runner = Boltz2Runner(
        cache_dir=cache_dir,
        checkpoint=cache_dir / str(BOLTZ2_CONF_CKPT["filename"]),
        device=args.device,
        use_msa=has_msa,
    )
    baseline = runner.dump_baseline(
        target_spec,
        cache_out,
        seed=seed,
        num_sampling_steps=num_sampling_steps,
        num_recycles=num_recycles,
        num_samples=1,
    )
    elapsed = round(time.monotonic() - t0, 2)

    archive_items: list[tuple[Path, str]] = []
    for fname in ("b0_sample_0.cif", "x0_extra.npz", "di0_lite.npz", "token_map.json", "meta.json", "confidence.json"):
        p = cache_out / fname
        if p.is_file():
            archive_items.append((p, fname))
    msa_hashes: dict[str, str] = {}
    for cid, msa_p in sorted(msa_map.items()):
        arc = f"msas/{msa_p.name}"
        archive_items.append((msa_p, arc))
        msa_hashes[cid] = sha256_file(msa_p)

    manifest = {
        "schema_version": 1,
        "stage": "cache",
        "recorded_utc": _utc_now(),
        "target_id": spec["target_id"],
        "seed_idx": int(args.seed_idx),
        "seed": seed,
        "spec_sha256": spec_sha,
        "upstream_talkfold_ref": args.talkfold_ref,
        "license": UPSTREAM_LICENSE,
        "use_msa_server": use_msa_server,
        "has_msa": has_msa,
        "msa_sha256s": msa_hashes,
        "baseline_ranking_score": float(baseline.ranking_score),
        "num_tokens": len(baseline.token_map),
        "elapsed_s": elapsed,
        "cache_assets": cache_meta,
        "runtime_observed": _gpu_telemetry(),
        "evidence_tier": "in_silico_or_synthetic_only",
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": "not_established_by_this_tool",
    }
    manifest_path = cache_out / "cache_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    archive_items.append((manifest_path, "cache_manifest.json"))

    tar_meta = _pack_tar_gz(out_dir / "talkfold_cache_bundle.tar.gz", archive_items)
    status_doc = {"status": "ok", "stage": "cache", "bundle": tar_meta, "manifest": manifest}
    (out_dir / "stage_status.json").write_text(json.dumps(status_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _emit_runtime_marker({
        "stage": "cache",
        "target_id": spec["target_id"],
        "elapsed_s": elapsed,
        "gpu": manifest["runtime_observed"].get("gpu_name"),
        "bundle_sha256": tar_meta["sha256"],
    })
    return status_doc


def run_stage_steer(args: argparse.Namespace, spec: dict[str, Any], spec_sha: str) -> dict[str, Any]:
    from talkfold.agent.verifier import verify_edit_json  # type: ignore[import-not-found]
    from talkfold.backbones.boltz2 import Boltz2Runner  # type: ignore[import-not-found]
    from talkfold.types import SteeringConfig  # type: ignore[import-not-found]

    if not args.edit_json:
        raise ColabRunnerError("--stage steer requires --edit-json PATH")
    edit_src = Path(args.edit_json)
    if edit_src.is_symlink() or not edit_src.is_file():
        raise ColabRunnerError(f"edit.json missing or symlinked: {edit_src}")

    out_dir = Path(args.out_dir)
    steer_out = out_dir / "steer"
    steer_out.mkdir(parents=True, exist_ok=True)
    cache_work = out_dir / "_steer_cache_ctx"
    if cache_work.exists():
        shutil.rmtree(cache_work)
    cache_work.mkdir(parents=True, exist_ok=True)

    if args.cache_tar:
        safe_extract_tar(Path(args.cache_tar), cache_work)
    elif (out_dir / "cache" / "token_map.json").is_file():
        for p in (out_dir / "cache").iterdir():
            if p.is_file() and not p.is_symlink():
                shutil.copy2(p, cache_work / p.name)
            elif p.is_dir() and p.name == "msas" and not p.is_symlink():
                shutil.copytree(p, cache_work / "msas")
    else:
        raise ColabRunnerError("--stage steer requires --cache-tar PATH or existing <out-dir>/cache/")

    tm_path = cache_work / "token_map.json"
    base_cif = cache_work / "b0_sample_0.cif"
    di0_path = cache_work / "di0_lite.npz"
    meta_path = cache_work / "meta.json"
    if not tm_path.is_file() or not base_cif.is_file() or not di0_path.is_file():
        raise ColabRunnerError("cache context missing token_map.json, di0_lite.npz, or b0_sample_0.cif")

    token_map = json.loads(tm_path.read_text(encoding="utf-8"))
    chain_ids = [int(row["asym_id"]) for row in token_map]
    is_protein_token = [bool(row.get("is_protein", True)) for row in token_map]

    # Fail-closed validation of edit.json using TalkFold's own verifier (requires di0.npz)
    verify_dir = Path(tempfile.mkdtemp(prefix="tf_edit_verify_"))
    try:
        shutil.copy2(edit_src, verify_dir / "edit.json")
        shutil.copy2(di0_path, verify_dir / "di0.npz")
        v_status, v_rep, v_clean = verify_edit_json(verify_dir, chain_ids, is_protein_token)
        if v_status != "VALID" or v_clean is None:
            raise ColabRunnerError(
                f"edit.json failed TalkFold verify_edit_json ({v_status}): {json.dumps(v_rep)}"
            )
        clean_edit_path = steer_out / "edit.json"
        clean_edit_path.write_text(json.dumps(v_clean, indent=2) + "\n", encoding="utf-8")
    finally:
        shutil.rmtree(verify_dir, ignore_errors=True)

    # Reattach any MSAs bundled in cache tar
    msa_map: dict[str, Path] = {}
    msas_dir = cache_work / "msas"
    if msas_dir.is_dir():
        for ch in spec["chains"]:
            cid = str(ch["chain_id"])
            cand = msas_dir / f"{spec['target_id']}_{cid}.a3m"
            if cand.is_file():
                msa_map[cid] = cand

    cache_dir = Path(args.boltz_cache)
    cache_meta = ensure_boltz2_cache(cache_dir)
    target_spec = _build_target_spec(spec, msa_map=msa_map, spec_dir=Path(args.spec).resolve().parent)
    has_msa = any(ch.msa_path is not None for ch in target_spec.chains)

    st = spec["steering"]
    seed = int(st["base_seed"]) + int(args.seed_idx) * 1009
    steering_cfg = SteeringConfig(
        rank=int(st.get("adapter_rank", 8)),
        lr=float(st.get("tto_lr", 0.03)),
        steps=int(st.get("tto_steps", 40)),
        final_recycle_only=True,
        keep_weight=0.0,
        zreg_weight=0.0,
        num_recycles=st.get("num_recycles"),
        num_sampling_steps=int(st.get("num_sampling_steps", 200)),
        num_samples=int(st["num_samples"]),
        num_seeds=1,
        base_seed=seed,
        se3_randomize=bool(st.get("se3_randomize", True)),
        se3_seed=seed,
    )
    baseline_score: float | None = None
    if meta_path.is_file():
        meta_doc = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(meta_doc.get("ranking_scores"), list) and meta_doc["ranking_scores"]:
            baseline_score = float(max(meta_doc["ranking_scores"]))

    _log(
        f"Running Boltz2Runner.steer_and_rollout (samples={steering_cfg.num_samples}, "
        f"tto_steps={steering_cfg.steps}, seed={seed})..."
    )
    t0 = time.monotonic()
    runner = Boltz2Runner(
        cache_dir=cache_dir,
        checkpoint=cache_dir / str(BOLTZ2_CONF_CKPT["filename"]),
        device=args.device,
        use_msa=has_msa,
    )
    rollout = runner.steer_and_rollout(
        target_spec,
        clean_edit_path,
        steer_out,
        steering_cfg=steering_cfg,
        seed=seed,
        num_recycles=st.get("num_recycles"),
        baseline_cif_path=base_cif,
        baseline_ranking_score=baseline_score,
    )
    elapsed = round(time.monotonic() - t0, 2)

    shutil.copy2(base_cif, steer_out / "b0_sample_0.cif")
    archive_items: list[tuple[Path, str]] = [
        (steer_out / "b0_sample_0.cif", "b0_sample_0.cif"),
        (steer_out / "confidence.json", "confidence.json"),
        (clean_edit_path, "edit.json"),
    ]
    for cp in rollout.cif_paths:
        archive_items.append((Path(cp), Path(cp).name))
    if (cache_work / "cache_manifest.json").is_file():
        shutil.copy2(cache_work / "cache_manifest.json", steer_out / "cache_manifest.json")
        archive_items.append((steer_out / "cache_manifest.json", "cache_manifest.json"))

    manifest = {
        "schema_version": 1,
        "stage": "steer",
        "recorded_utc": _utc_now(),
        "target_id": spec["target_id"],
        "seed_idx": int(args.seed_idx),
        "seed": seed,
        "spec_sha256": spec_sha,
        "edit_json_sha256": sha256_file(clean_edit_path),
        "edit_verify_report": v_rep,
        "upstream_talkfold_ref": args.talkfold_ref,
        "license": UPSTREAM_LICENSE,
        "is_noop": bool(rollout.is_noop),
        "ranking_scores": [float(x) for x in rollout.ranking_scores],
        "tto_metrics": rollout.tto_metrics,
        "elapsed_s": elapsed,
        "cache_assets": cache_meta,
        "runtime_observed": _gpu_telemetry(),
        "evidence_tier": "in_silico_or_synthetic_only",
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": "not_established_by_this_tool",
    }
    manifest_path = steer_out / "steer_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    archive_items.append((manifest_path, "steer_manifest.json"))

    tar_meta = _pack_tar_gz(out_dir / "talkfold_steer_bundle.tar.gz", archive_items)
    status_doc = {"status": "ok", "stage": "steer", "bundle": tar_meta, "manifest": manifest}
    (out_dir / "stage_status.json").write_text(json.dumps(status_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _emit_runtime_marker({
        "stage": "steer",
        "target_id": spec["target_id"],
        "is_noop": bool(rollout.is_noop),
        "elapsed_s": elapsed,
        "gpu": manifest["runtime_observed"].get("gpu_name"),
        "bundle_sha256": tar_meta["sha256"],
    })
    return status_doc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="talkfold_colab_runner.py",
        description="Secret-safe Colab GPU runner for TalkFold Boltz-2 cache/steer stages.",
    )
    parser.add_argument("--stage", required=True, choices=list(ALLOWED_STAGES))
    parser.add_argument("--spec", required=True, help="Path to talkfold-steering-request/1 JSON.")
    parser.add_argument("--out-dir", default="tf_work", help="Working output directory on Colab.")
    parser.add_argument("--cache-tar", default=None, help="Cache tarball from --stage cache (for --stage steer).")
    parser.add_argument("--edit-json", default=None, help="Host-generated edit.json (for --stage steer).")
    parser.add_argument("--seed-idx", type=int, default=0)
    parser.add_argument("--use-msa-server", action="store_true", help="Opt-in ColabFold MSA fetch during cache.")
    parser.add_argument("--boltz-cache", default=str(DEFAULT_BOLTZ_CACHE))
    parser.add_argument("--venv-dir", default=str(DEFAULT_VENV_DIR))
    parser.add_argument("--talkfold-ref", default=DEFAULT_TALKFOLD_REF)
    parser.add_argument("--device", default=None)
    parser.add_argument("--allow-remote-agent", action="store_true")
    parser.add_argument("--in-venv", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    spec_path = Path(args.spec)
    if spec_path.is_symlink() or not spec_path.is_file():
        print(f"error: spec missing or symlinked: {spec_path}", file=sys.stderr)
        return 2
    raw_spec = spec_path.read_bytes()
    spec_obj = json.loads(raw_spec.decode("utf-8"))
    try:
        spec = validate_runner_request(
            spec_obj,
            stage=args.stage,
            allow_remote_agent=bool(args.allow_remote_agent),
            talkfold_ref=args.talkfold_ref,
        )
    except ColabRunnerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.stage == "agent":
        print(
            "error: remote --stage agent is not implemented in talkfold_colab_runner.py; "
            "run constraint generation on a bwrap-capable host or supply a reviewed edit.json",
            file=sys.stderr,
        )
        return 2

    if not args.in_venv:
        _ensure_venv_and_reexec(args)

    canonical_spec = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    spec_sha = hashlib.sha256(canonical_spec.encode("utf-8")).hexdigest()
    try:
        if args.stage == "cache":
            run_stage_cache(args, spec, spec_sha)
        elif args.stage == "steer":
            run_stage_steer(args, spec, spec_sha)
        return 0
    except ColabRunnerError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
