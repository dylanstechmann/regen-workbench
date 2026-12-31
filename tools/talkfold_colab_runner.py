#!/usr/bin/env python3
"""Standalone, secret-safe Google Colab GPU runner for TalkFold (Boltz-2 v2.2.1).

Designed for the connected headless ADC **Colab MCP server**
(`colab_new` -> `colab_upload` -> `colab_exec(background=True)` ->
`colab_job_status` -> `colab_download` -> `colab_stop`), emitting
`__COLAB_RUNTIME_OBSERVED__=<json>`.

Architecture (Path A — direct `Boltz2Runner` hooks):
- `--stage cache`: runs `Boltz2Runner.dump_baseline()` on Colab GPU for all
  configured `num_samples` and writes `talkfold_cache_bundle.tar.gz`
  (`b0_sample_0.cif`, `sample_0..N-1.cif`, `x0_extra.npz`, `di0_lite.npz`,
  `token_map.json`, `meta.json`, `confidence.json`, optional `msas/*.a3m`, and
  `cache_manifest.json`).
- Host stage (NEVER run on Colab): generates and reviews `edit.json` locally
  using a non-Anthropic backend (`codex`, `agy`, `openai`, `gemini`) — zero LLM
  API keys are ever uploaded to the Colab VM.
- `--stage steer`: safely extracts `--cache-tar`, cross-checks
  `cache_manifest.json` against `--spec` and `--seed-idx`, validates
  `--edit-json` with TalkFold's `verify_edit_json()`, runs
  `Boltz2Runner.steer_and_rollout()` with locked final-recycle-only TTO
  settings, and writes `talkfold_steer_bundle.tar.gz` (`b0_sample_0.cif`,
  `sample_0..N-1.cif`, `confidence.json`, `edit.json`, `steer_manifest.json`,
  and `cache_manifest.json`).

Security, licensing & epistemic boundaries:
- Pure-Python importable offline without `torch`/`boltz`/`talkfold` installed.
- Never vendors TalkFold source code; installs pinned upstream commit
  `holymollyhao/talkfold` @ `e525e82c9171bc3074fc146f23dfa71fdc26f0be`
  (`LicenseRef-MITNC-1.0`) externally inside an isolated Python 3.12 venv.
- Unconditionally refuses `--stage agent`, rejects `claude`/`anthropic`
  backends/providers/models, and refuses non-`boltz2` backbones.
- Verifies `mols.tar` SHA-256 before prefix-confined atomic extraction and
  verifies `boltz2_conf.ckpt` byte count (`2,286,561,469`) and SHA-256 after
  extraction immediately before loading pickle-backed weights (deleting corrupt
  files on mismatch).
- All outputs remain strictly `in_silico_or_synthetic_only`
  (`confirmatory_claim_allowed=False`, `scientific_review="not_established_by_this_tool"`).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import lzma
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import Any, Sequence
import zlib

UPSTREAM_TALKFOLD_REPO = "https://github.com/holymollyhao/talkfold.git"
DEFAULT_TALKFOLD_REF = "e525e82c9171bc3074fc146f23dfa71fdc26f0be"  # SECRETS-GUARD-IGNORE
UPSTREAM_LICENSE = "LicenseRef-MITNC-1.0"  # SECRETS-GUARD-IGNORE
BOLTZ_VERSION = "2.2.1"
UV_PIN = "uv==0.9.18"
COLABFOLD_MSA_URL = "https://api.colabfold.com"

# Verified Boltz-2 v2.2.1 structure checkpoint & CCD mols archive (matched against live Colab audits)
BOLTZ2_CONF_CKPT: dict[str, Any] = {
    "filename": "boltz2_conf.ckpt",
    "url": "https://huggingface.co/boltz-community/boltz-2/resolve/main/boltz2_conf.ckpt",
    "expected_bytes": 2_286_561_469,
    "expected_sha256": "090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1",
}
BOLTZ2_MOLS_TAR: dict[str, Any] = {
    "filename": "mols.tar",
    "url": "https://huggingface.co/boltz-community/boltz-2/resolve/main/mols.tar",
    "expected_sha256": "39e076d96dbec6b4e86982bbda16f3a53a2a60c9bdc17828d88f6f9a0c7d1fd7",
}
BOLTZ2_MOLS_TAR_URL = str(BOLTZ2_MOLS_TAR["url"])

SUPPORTED_COLAB_BACKBONES = frozenset({"boltz2"})
ALLOWED_AGENT_BACKENDS = frozenset({"codex", "agy", "api"})
ALLOWED_API_PROVIDERS = frozenset({"openai", "gemini", "google-genai"})
ALLOWED_MSA_EXTENSIONS = frozenset({".a3m", ".csv"})
FORBIDDEN_BACKENDS = frozenset({"claude", "claude-code", "anthropic"})
FORBIDDEN_API_PROVIDERS = frozenset({"anthropic", "claude"})
FORBIDDEN_MODEL_SUBSTRINGS = ("claude", "anthropic")
ALLOWED_STAGES = ("cache", "steer")

DEFAULT_VENV_DIR = Path("/content/tf_boltz2_venv")
DEFAULT_BOLTZ_CACHE = Path("/content/boltz2_cache")

MAX_SPEC_BYTES = 1 * 1024 * 1024
MAX_MSA_BYTES = 12 * 1024 * 1024
MAX_TAR_MEMBERS = 60_000  # Boltz-2 CCD mols.tar contains ~45k small molecule pickles
MAX_TAR_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
MAX_CACHE_TAR_MEMBERS = 256
MAX_CACHE_TAR_BYTES = 256 * 1024 * 1024
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,79}$")
TARGET_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
CHAIN_ID_RE = re.compile(r"^[A-Za-z0-9]{1,4}$")
SAFE_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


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


def _is_safe_msa_relpath(raw: str) -> bool:
    if not _is_safe_relpath(raw):
        return False
    parts = PurePosixPath(raw).parts
    if not parts or any(part.startswith(".") for part in parts):
        return False
    return Path(raw).suffix.lower() in ALLOWED_MSA_EXTENSIONS


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{time.time_ns()}")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def safe_extract_tar(
    tar_path: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_CACHE_TAR_MEMBERS,
    max_total_bytes: int = MAX_CACHE_TAR_BYTES,
    allowed_prefix: str | None = None,
    collect_paths: bool = True,
) -> list[Path]:
    """Safely stream-extract a tar/tar.gz archive, rejecting links, escapes, and byte/member bombs."""
    if tar_path.is_symlink() or not tar_path.is_file():
        raise ColabRunnerError(f"archive must be a regular non-symlink file: {tar_path.name}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve(strict=False)
    extracted: list[Path] = []
    created_dirs: set[Path] = {dest_resolved}
    total_bytes = 0
    member_count = 0
    req_prefix = allowed_prefix.rstrip("/") + "/" if allowed_prefix else None
    req_dir = allowed_prefix.rstrip("/") if allowed_prefix else None
    try:
        with tarfile.open(tar_path, "r:*") as tf:
            for member in tf:
                member_count += 1
                if member_count > max_members:
                    raise ColabRunnerError(
                        f"archive {tar_path.name} exceeds member limit ({max_members})"
                    )
                if member.issym() or member.islnk() or member.isdev() or member.isfifo():
                    raise ColabRunnerError(
                        f"archive {tar_path.name} contains forbidden link/special member: {member.name!r}"
                    )
                norm = member.name
                while norm.startswith("./"):
                    norm = norm[2:]
                if not norm or norm == ".":
                    tf.members.clear()
                    continue
                if not _is_safe_relpath(norm):
                    raise ColabRunnerError(
                        f"archive {tar_path.name} contains unsafe member path: {member.name!r}"
                    )
                if req_prefix is not None:
                    norm_stripped = norm.rstrip("/")
                    if norm_stripped != req_dir and not norm.startswith(req_prefix):
                        raise ColabRunnerError(
                            f"archive {tar_path.name} member {member.name!r} outside allowed prefix {req_prefix!r}"
                        )
                target = (dest_resolved / norm).resolve(strict=False)
                try:
                    target.relative_to(dest_resolved)
                except ValueError as exc:
                    raise ColabRunnerError(
                        f"archive member escapes destination: {member.name!r}"
                    ) from exc
                if member.isdir():
                    if target not in created_dirs:
                        target.mkdir(parents=True, exist_ok=True)
                        created_dirs.add(target)
                    tf.members.clear()
                    continue
                if not member.isfile():
                    raise ColabRunnerError(f"unsupported tar member type: {member.name!r}")
                if member.size < 0:
                    raise ColabRunnerError(f"negative member size in {tar_path.name}: {member.name!r}")
                if target.parent not in created_dirs:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    created_dirs.add(target.parent)
                src = tf.extractfile(member)
                if src is None:
                    raise ColabRunnerError(f"failed to extract {member.name!r}")
                with src, target.open("wb") as dst:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        total_bytes += len(chunk)
                        if total_bytes > max_total_bytes:
                            raise ColabRunnerError(
                                f"archive {tar_path.name} exceeds byte limit ({max_total_bytes} B)"
                            )
                        dst.write(chunk)
                if collect_paths:
                    extracted.append(target)
                tf.members.clear()
    except (tarfile.TarError, EOFError, zlib.error, lzma.LZMAError, OSError) as exc:
        raise ColabRunnerError(f"corrupt tar archive {tar_path.name}: {exc}") from exc
    return extracted


def validate_runner_request(
    spec: Any,
    *,
    stage: str,
    talkfold_ref: str = DEFAULT_TALKFOLD_REF,
    seed_idx: int = 0,
) -> dict[str, Any]:
    """Fail-closed offline validation of stage, backbone, ref, IDs, compute bounds, and MITNC-1.0."""
    if stage == "agent":
        raise ColabRunnerError(
            "--stage agent is intentionally disallowed on Colab so LLM API keys stay on the host; "
            "run constraint generation locally or supply a reviewed edit.json to --stage steer"
        )
    if stage not in ALLOWED_STAGES:
        raise ColabRunnerError(f"invalid --stage {stage!r}; expected one of {ALLOWED_STAGES}")
    if type(seed_idx) is not int or seed_idx < 0:
        raise ColabRunnerError(f"--seed-idx must be a non-negative integer, got {seed_idx!r}")
    if not isinstance(talkfold_ref, str) or not SAFE_REF_RE.fullmatch(talkfold_ref) or ".." in talkfold_ref:
        raise ColabRunnerError(f"unsafe --talkfold-ref: {talkfold_ref!r}")
    if not isinstance(spec, dict):
        raise ColabRunnerError("steering spec must be a JSON object")
    if spec.get("schema_version") != "talkfold-steering-request/1":
        raise ColabRunnerError(
            f"unexpected spec schema_version {spec.get('schema_version')!r}; expected 'talkfold-steering-request/1'"
        )
    tid = spec.get("target_id")
    if not isinstance(tid, str) or not TARGET_ID_RE.fullmatch(tid) or tid in {".", ".."}:
        raise ColabRunnerError(f"invalid spec target_id: {tid!r}")
    backbone = spec.get("backbone")
    if backbone not in SUPPORTED_COLAB_BACKBONES:
        raise ColabRunnerError(
            f"talkfold_colab_runner.py supports backbone(s) {sorted(SUPPORTED_COLAB_BACKBONES)} only; "
            f"got {backbone!r} (use regen talkfold run-local on a local GPU for other backbones)"
        )
    ab = spec.get("agent_backend")
    if not isinstance(ab, dict):
        raise ColabRunnerError("agent_backend must be an object")
    backend = str(ab.get("backend") or "").strip().lower()
    raw_provider = ab.get("api_provider")
    api_provider = str(raw_provider).strip().lower() if raw_provider is not None else None
    if (
        backend in FORBIDDEN_BACKENDS
        or any(tok in backend for tok in FORBIDDEN_MODEL_SUBSTRINGS)
        or (api_provider is not None and (
            api_provider in FORBIDDEN_API_PROVIDERS
            or any(tok in api_provider for tok in FORBIDDEN_MODEL_SUBSTRINGS)
        ))
    ):
        raise ColabRunnerError(
            f"backend={backend!r} / api_provider={api_provider!r} is forbidden by upstream "
            f"{UPSTREAM_LICENSE} (MIT + NO CLAUDE)"
        )
    if backend not in ALLOWED_AGENT_BACKENDS:
        raise ColabRunnerError(
            f"unsupported agent_backend.backend={backend!r}; expected one of {sorted(ALLOWED_AGENT_BACKENDS)}"
        )
    if api_provider is not None and api_provider not in ALLOWED_API_PROVIDERS:
        raise ColabRunnerError(
            f"unsupported agent_backend.api_provider={api_provider!r}; expected one of {sorted(ALLOWED_API_PROVIDERS)}"
        )
    model = ab.get("model")
    if model is not None:
        if not isinstance(model, str) or not SAFE_MODEL_RE.fullmatch(model):
            raise ColabRunnerError(f"invalid agent_backend.model: {model!r}")
        if any(tok in model.lower() for tok in FORBIDDEN_MODEL_SUBSTRINGS):
            raise ColabRunnerError(
                f"agent_backend.model={model!r} is forbidden by upstream {UPSTREAM_LICENSE} (MIT + NO CLAUDE)"
            )
    st_cfg = spec.get("steering")
    if not isinstance(st_cfg, dict):
        raise ColabRunnerError("steering must be an object")
    ns = st_cfg.get("num_samples")
    if type(ns) is not int or not (1 <= ns <= 10):
        raise ColabRunnerError("steering.num_samples must be integer 1..10")
    nseeds = st_cfg.get("num_seeds", 1)
    if type(nseeds) is not int or not (1 <= nseeds <= 5):
        raise ColabRunnerError("steering.num_seeds must be integer 1..5")
    bseed = st_cfg.get("base_seed")
    if type(bseed) is not int or not (0 <= bseed <= 2_147_483_647):
        raise ColabRunnerError("steering.base_seed must be integer 0..2147483647")
    nrec = st_cfg.get("num_recycles")
    if nrec is not None and (type(nrec) is not int or not (0 <= nrec <= 10)):
        raise ColabRunnerError("steering.num_recycles must be null or integer 0..10")
    nsteps = st_cfg.get("num_sampling_steps", 200)
    if type(nsteps) is not int or not (10 <= nsteps <= 400):
        raise ColabRunnerError("steering.num_sampling_steps must be integer 10..400")
    tsteps = st_cfg.get("tto_steps", 40)
    if type(tsteps) is not int or not (1 <= tsteps <= 200):
        raise ColabRunnerError("steering.tto_steps must be integer 1..200")
    tlr = st_cfg.get("tto_lr", 0.03)
    if not isinstance(tlr, (int, float)) or isinstance(tlr, bool) or not math.isfinite(float(tlr)) or not (0.0 < float(tlr) <= 1.0):
        raise ColabRunnerError("steering.tto_lr must be finite in (0, 1]")
    arank = st_cfg.get("adapter_rank", 8)
    if type(arank) is not int or not (1 <= arank <= 64):
        raise ColabRunnerError("steering.adapter_rank must be integer 1..64")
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
    for idx, ch in enumerate(chains):
        if not isinstance(ch, dict):
            raise ColabRunnerError(f"chains[{idx}] must be an object")
        cid = ch.get("chain_id")
        if not isinstance(cid, str) or not CHAIN_ID_RE.fullmatch(cid):
            raise ColabRunnerError(f"chains[{idx}].chain_id invalid: {cid!r}")
        msa_rel = ch.get("msa_relpath")
        if msa_rel is not None and (not isinstance(msa_rel, str) or not _is_safe_msa_relpath(msa_rel)):
            raise ColabRunnerError(
                f"chains[{idx}].msa_relpath must be a non-hidden safe relative path ending in {sorted(ALLOWED_MSA_EXTENSIONS)}"
            )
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
    try:
        cp = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ColabRunnerError(f"command timed out after {timeout}s: {cmd[0]}") from exc
    except OSError as exc:
        raise ColabRunnerError(f"command failed to launch ({cmd[0]}): {exc}") from exc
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
                "-fsSL",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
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
                "--retry-all-errors",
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


def verify_mols_archive(
    mols_tar: Path,
    *,
    expected_sha256: str = str(BOLTZ2_MOLS_TAR["expected_sha256"]),
) -> str:
    """Verify SHA-256 of Boltz-2 CCD mols.tar before extracting pickles; unlink on mismatch."""
    if not SHA256_RE.fullmatch(expected_sha256.lower()):
        raise ColabRunnerError(f"invalid expected mols.tar sha256: {expected_sha256!r}")
    if mols_tar.is_symlink() or not mols_tar.is_file():
        raise ColabRunnerError(f"mols.tar missing or symlinked: {mols_tar}")
    actual_sha = sha256_file(mols_tar)
    if actual_sha != expected_sha256.lower():
        try:
            mols_tar.unlink(missing_ok=True)
        except OSError:
            pass
        raise ColabRunnerError(
            f"Boltz-2 CCD mols.tar SHA-256 mismatch before extraction: "
            f"got {actual_sha} (expected {expected_sha256.lower()})"
        )
    return actual_sha


def ensure_boltz2_cache(cache_dir: Path) -> dict[str, Any]:
    """Download, SHA-256-verify, and atomically prepare CCD mols/ + boltz2_conf.ckpt."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    mols_dir = cache_dir / "mols"
    mols_tar = cache_dir / str(BOLTZ2_MOLS_TAR["filename"])
    mols_sentinel = cache_dir / ".mols_complete.json"
    expected_mols_sha = str(BOLTZ2_MOLS_TAR["expected_sha256"])

    mols_ready = False
    mols_sha: str | None = None
    if mols_dir.is_dir() and not mols_dir.is_symlink() and mols_sentinel.is_file() and not mols_sentinel.is_symlink():
        try:
            sdoc = json.loads(mols_sentinel.read_text(encoding="utf-8"))
            if isinstance(sdoc, dict) and sdoc.get("mols_tar_sha256") == expected_mols_sha:
                mols_ready = True
                mols_sha = expected_mols_sha
        except (OSError, ValueError):
            mols_ready = False

    if not mols_ready:
        if not mols_tar.is_file():
            _log("Downloading Boltz-2 CCD mols.tar...")
            _curl_download(str(BOLTZ2_MOLS_TAR["url"]), mols_tar, timeout=900.0)
        mols_sha = verify_mols_archive(mols_tar, expected_sha256=expected_mols_sha)
        stage_root = Path(tempfile.mkdtemp(prefix=".mols_stage.", dir=cache_dir))
        try:
            _log(f"Safely extracting verified mols.tar (sha256={mols_sha[:16]}...)...")
            safe_extract_tar(
                mols_tar,
                stage_root,
                max_members=MAX_TAR_MEMBERS,
                max_total_bytes=MAX_TAR_TOTAL_BYTES,
                allowed_prefix="mols/",
                collect_paths=False,
            )
            staged_mols = stage_root / "mols"
            if not staged_mols.is_dir() or not any(staged_mols.iterdir()):
                raise ColabRunnerError("mols.tar did not contain a populated mols/ directory")
            if mols_sentinel.exists():
                mols_sentinel.unlink(missing_ok=True)
            if mols_dir.exists() or mols_dir.is_symlink():
                if mols_dir.is_symlink() or mols_dir.is_file():
                    mols_dir.unlink()
                else:
                    shutil.rmtree(mols_dir)
            os.replace(staged_mols, mols_dir)
            tmp_sent = cache_dir / f".mols_complete.tmp.{os.getpid()}"
            tmp_sent.write_bytes(
                (json.dumps({"schema_version": 1, "mols_tar_sha256": mols_sha}, sort_keys=True) + "\n").encode("utf-8")
            )
            os.replace(tmp_sent, mols_sentinel)
        finally:
            shutil.rmtree(stage_root, ignore_errors=True)

    # Always verify boltz2_conf.ckpt AFTER mols.tar extraction and immediately before loading weights
    ckpt_path = cache_dir / str(BOLTZ2_CONF_CKPT["filename"])
    exp_bytes = int(BOLTZ2_CONF_CKPT["expected_bytes"])
    if not ckpt_path.is_file() or ckpt_path.stat().st_size != exp_bytes:
        _log(f"Downloading {ckpt_path.name} ({exp_bytes:,} bytes)...")
        _curl_download(str(BOLTZ2_CONF_CKPT["url"]), ckpt_path, timeout=900.0)
    ckpt_meta = verify_checkpoint_file(
        ckpt_path,
        expected_bytes=exp_bytes,
        expected_sha256=str(BOLTZ2_CONF_CKPT["expected_sha256"]),
    )
    _log(f"Verified {ckpt_path.name}: {ckpt_meta['bytes']} B, sha256={ckpt_meta['sha256'][:16]}...")

    return {
        "boltz2_conf_ckpt": ckpt_meta,
        "mols_tar_sha256": mols_sha,
        "mols_tar_verified": True,
        "mols_dir_ready": mols_dir.is_dir(),
    }


def _uv_command_prefix() -> list[str]:
    uv_bin = shutil.which("uv")
    if uv_bin:
        return [uv_bin]
    return [sys.executable, "-m", "uv"]


def _ensure_venv_and_reexec(args: argparse.Namespace, argv_list: Sequence[str]) -> None:
    """Create isolated Python 3.12 venv with boltz==2.2.1 + pinned TalkFold and re-exec."""
    venv_dir = Path(args.venv_dir)
    venv_py = venv_dir / "bin" / "python"
    meta_file = venv_dir / ".bootstrap_meta.json"
    need_bootstrap = True
    if venv_py.is_file() and meta_file.is_file():
        try:
            bmeta = json.loads(meta_file.read_text(encoding="utf-8"))
            ref_match = (
                isinstance(bmeta, dict)
                and bmeta.get("talkfold_ref") == args.talkfold_ref
                and bmeta.get("boltz_version") == BOLTZ_VERSION
            )
            if ref_match:
                probe = subprocess.run(
                    [str(venv_py), "-c", "import boltz, talkfold, torch; print('ok')"],
                    capture_output=True,
                    text=True,
                    timeout=90,
                    check=False,
                )
                if probe.returncode == 0 and "ok" in probe.stdout:
                    need_bootstrap = False
        except (OSError, ValueError, subprocess.TimeoutExpired):
            need_bootstrap = True

    if need_bootstrap:
        _log(f"Bootstrapping isolated Python 3.12 TalkFold+Boltz-2 venv at {venv_dir}...")
        if not shutil.which("uv"):
            _run_cmd([sys.executable, "-m", "pip", "install", "-q", UV_PIN], timeout=300)
        uv_cmd = _uv_command_prefix()
        if not venv_py.is_file():
            _run_cmd([*uv_cmd, "venv", "--python", "3.12", str(venv_dir)], timeout=180)
        _run_cmd(
            [
                *uv_cmd,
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
        try:
            _run_cmd(["git", "-C", str(tf_src_dir), "checkout", "--detach", "--quiet", args.talkfold_ref], timeout=60)
            _run_cmd(
                [
                    *uv_cmd,
                    "pip",
                    "install",
                    "--python",
                    str(venv_py),
                    "--reinstall",
                    "--no-cache",
                    "--no-deps",
                    str(tf_src_dir),
                ],
                timeout=300,
            )
        finally:
            shutil.rmtree(tf_src_dir, ignore_errors=True)
        _atomic_write_bytes(
            meta_file,
            (
                json.dumps(
                    {"talkfold_ref": args.talkfold_ref, "boltz_version": BOLTZ_VERSION},
                    sort_keys=True,
                )
                + "\n"
            ).encode("utf-8"),
        )
        _log("Isolated TalkFold + Boltz-2 venv ready.")

    reexec_cmd = [str(venv_py), str(Path(__file__).resolve()), *argv_list, "--in-venv"]
    _log("Re-executing inside isolated venv...")
    if os.name == "posix":
        os.execv(str(venv_py), reexec_cmd)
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


def _a3m_first_query_sequence(path: Path) -> str | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    seq_parts: list[str] = []
    seen_header = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if seen_header:
                break
            seen_header = True
            continue
        if seen_header:
            seq_parts.append(line.replace("-", "").upper())
    return "".join(seq_parts) if seq_parts else None


def _prefetch_colabfold_msas(
    spec: dict[str, Any],
    msa_dir: Path,
) -> dict[str, Path]:
    """Opt-in ColabFold MMseqs2 MSA fetch returning {chain_id: a3m_path}, deduplicating identical sequences."""
    from boltz.data.msa.mmseqs2 import run_mmseqs2  # type: ignore[import-not-found]

    msa_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Path] = {}
    seq_cache: dict[str, Path] = {}
    for ch in spec["chains"]:
        if ch.get("entity_type") not in ("protein", "modified_protein"):
            continue
        cid = str(ch["chain_id"])
        seq = str(ch["sequence"]).strip().upper()
        out_a3m = msa_dir / f"{spec['target_id']}_{cid}.a3m"
        if (
            out_a3m.is_file()
            and not out_a3m.is_symlink()
            and out_a3m.stat().st_size > 0
            and _a3m_first_query_sequence(out_a3m) == seq
        ):
            _log(f"Reusing existing query-matched MSA for chain {cid}: {out_a3m.name}")
            seq_cache.setdefault(seq, out_a3m)
            result[cid] = out_a3m
            continue
        if seq in seq_cache:
            _atomic_write_bytes(out_a3m, seq_cache[seq].read_bytes())
            result[cid] = out_a3m
            continue
        _log(f"Fetching opt-in ColabFold MSA for chain {cid} ({len(seq)} aa)...")
        a3m_lines = run_mmseqs2(
            [seq],
            str(msa_dir / f"mmseqs_{cid}"),
            use_env=True,
            use_pairing=False,
            host_url=COLABFOLD_MSA_URL,
            pairing_strategy="greedy",
        )
        if isinstance(a3m_lines, list) and a3m_lines:
            a3m_text = str(a3m_lines[0])
            if not a3m_text.strip().startswith(">"):
                raise ColabRunnerError(f"ColabFold MSA server returned non-FASTA output for chain {cid}")
            _atomic_write_bytes(out_a3m, a3m_text.encode("utf-8"))
        else:
            raise ColabRunnerError(f"ColabFold MSA server returned empty output for chain {cid}")
        seq_cache[seq] = out_a3m
        result[cid] = out_a3m
    return result


def _resolve_confined_msa_relpath(spec_dir: Path, rel: str) -> Path:
    if not _is_safe_msa_relpath(rel):
        raise ColabRunnerError(
            f"unsafe or unsupported msa_relpath {rel!r} (must be non-hidden and end in {sorted(ALLOWED_MSA_EXTENSIONS)})"
        )
    base_res = spec_dir.resolve(strict=True)
    cur = spec_dir
    for part in PurePosixPath(rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise ColabRunnerError(f"msa_relpath must not traverse symlinks: {rel!r}")
    if not cur.is_file():
        raise ColabRunnerError(f"declared msa_relpath not found: {rel!r}")
    resolved = cur.resolve(strict=True)
    try:
        resolved.relative_to(base_res)
    except ValueError as exc:
        raise ColabRunnerError(f"msa_relpath escapes spec directory: {rel!r}") from exc
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(resolved), flags)
    except OSError as exc:
        raise ColabRunnerError(f"cannot open msa_relpath {rel!r}: {exc.strerror or exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ColabRunnerError(f"msa_relpath is not a regular file: {rel!r}")
        if os.name == "posix" and st.st_nlink > 1:
            raise ColabRunnerError(f"msa_relpath must not be hardlinked: {rel!r}")
        if st.st_size > MAX_MSA_BYTES:
            raise ColabRunnerError(f"msa_relpath exceeds byte cap ({st.st_size} > {MAX_MSA_BYTES}): {rel!r}")
    except OSError as exc:
        raise ColabRunnerError(f"cannot stat msa_relpath {rel!r}: {exc.strerror or exc}") from exc
    finally:
        os.close(fd)
    return resolved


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
            msa_p = _resolve_confined_msa_relpath(spec_dir, str(ch["msa_relpath"]))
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
    seen_arcs: set[str] = set()
    try:
        with tarfile.open(tmp, "w:gz") as tf:
            for src, arcname in items:
                if arcname in seen_arcs:
                    continue
                if not src.is_file() or src.is_symlink():
                    raise ColabRunnerError(f"cannot archive missing or symlinked file: {src}")
                tf.add(src, arcname=arcname, recursive=False)
                seen_arcs.add(arcname)
                file_hashes.append({
                    "path": arcname,
                    "bytes": src.stat().st_size,
                    "sha256": sha256_file(src),
                })
        os.replace(tmp, tar_path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return {
        "archive": tar_path.name,
        "bytes": tar_path.stat().st_size,
        "sha256": sha256_file(tar_path),
        "files": file_hashes,
    }


def _emit_runtime_marker(payload: dict[str, Any]) -> None:
    line = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    print(f"__COLAB_RUNTIME_OBSERVED__={line}", flush=True)


def _requires_cuda(device_arg: str | None) -> bool:
    if device_arg is None:
        return True
    return str(device_arg).strip().lower().startswith("cuda")


def _preflight_host_gpu_before_venv(device_arg: str | None) -> None:
    """Fast fail-closed GPU check before spending minutes installing PyTorch/Boltz-2 wheels."""
    if not _requires_cuda(device_arg):
        return
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return
    try:
        proc = subprocess.run(
            [nvidia_smi, "-L"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return
    if proc.returncode != 0 or "GPU " not in (proc.stdout or ""):
        raise ColabRunnerError(
            "CUDA GPU not detected by nvidia-smi before venv bootstrap "
            "(pass --device cpu explicitly if you intentionally want slow CPU execution)"
        )


def _preflight_gpu_telemetry(device_arg: str | None) -> dict[str, Any]:
    tele = _gpu_telemetry()
    _log(
        f"GPU preflight: cuda={tele.get('cuda_available')}, gpu={tele.get('gpu_name')}, "
        f"vram_gb={tele.get('gpu_vram_gb')}, device_arg={device_arg!r}"
    )
    if _requires_cuda(device_arg) and not tele.get("cuda_available"):
        raise ColabRunnerError(
            "CUDA GPU not detected (pass --device cpu explicitly if you intentionally want slow CPU execution)"
        )
    return tele


def run_stage_cache(args: argparse.Namespace, spec: dict[str, Any], spec_sha: str) -> dict[str, Any]:
    from talkfold.backbones.boltz2 import Boltz2Runner  # type: ignore[import-not-found]

    _preflight_gpu_telemetry(args.device)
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
    num_samples = int(st["num_samples"])

    _log(
        f"Loading Boltz2Runner (use_msa={has_msa}, seed={seed}, recycles={num_recycles}, "
        f"num_samples={num_samples})..."
    )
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
        num_samples=num_samples,
    )
    elapsed = round(time.monotonic() - t0, 2)

    archive_items: list[tuple[Path, str]] = []
    for fname in ("b0_sample_0.cif", "x0_extra.npz", "di0_lite.npz", "token_map.json", "meta.json", "confidence.json"):
        p = cache_out / fname
        if p.is_file():
            archive_items.append((p, fname))
    # Archive all generated baseline sample_0..N-1 CIFs so multi-sample NO-OP controls work from --cache-tar
    for s_idx in range(num_samples):
        sp = cache_out / f"sample_{s_idx}.cif"
        if sp.is_file():
            archive_items.append((sp, sp.name))
    msa_hashes: dict[str, str] = {}
    for ch_spec in target_spec.chains:
        if ch_spec.msa_path is not None and Path(ch_spec.msa_path).is_file():
            msa_p = Path(ch_spec.msa_path)
            arc = f"msas/{spec['target_id']}_{ch_spec.chain_id}.a3m"
            archive_items.append((msa_p, arc))
            msa_hashes[str(ch_spec.chain_id)] = sha256_file(msa_p)

    manifest = {
        "schema_version": 1,
        "stage": "cache",
        "recorded_utc": _utc_now(),
        "target_id": spec["target_id"],
        "seed_idx": int(args.seed_idx),
        "seed": seed,
        "num_samples": num_samples,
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
    manifest_path.write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    archive_items.append((manifest_path, "cache_manifest.json"))

    tar_meta = _pack_tar_gz(out_dir / "talkfold_cache_bundle.tar.gz", archive_items)
    status_doc = {"status": "ok", "stage": "cache", "bundle": tar_meta, "manifest": manifest}
    (out_dir / "stage_status.json").write_bytes((json.dumps(status_doc, indent=2, sort_keys=True) + "\n").encode("utf-8"))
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

    _preflight_gpu_telemetry(args.device)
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

    try:
        if args.cache_tar:
            safe_extract_tar(Path(args.cache_tar), cache_work)
        elif (out_dir / "cache" / "token_map.json").is_file():
            for p in (out_dir / "cache").iterdir():
                if p.is_file() and not p.is_symlink():
                    shutil.copy2(p, cache_work / p.name)
                elif p.is_dir() and p.name == "msas" and not p.is_symlink():
                    dst_msas = cache_work / "msas"
                    dst_msas.mkdir(parents=True, exist_ok=True)
                    for mf in p.iterdir():
                        if (
                            mf.is_file()
                            and not mf.is_symlink()
                            and not mf.name.startswith(".")
                            and mf.suffix.lower() in ALLOWED_MSA_EXTENSIONS
                        ):
                            shutil.copy2(mf, dst_msas / mf.name)
        else:
            raise ColabRunnerError("--stage steer requires --cache-tar PATH or existing <out-dir>/cache/")

        # Fail-closed cross-stage binding check against cache_manifest.json when present
        cache_mf_path = cache_work / "cache_manifest.json"
        if cache_mf_path.is_file() and not cache_mf_path.is_symlink():
            try:
                cmf = json.loads(cache_mf_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise ColabRunnerError(f"unreadable cache_manifest.json: {exc}") from exc
            if not isinstance(cmf, dict):
                raise ColabRunnerError("cache_manifest.json must be a JSON object")
            if cmf.get("target_id") != spec["target_id"]:
                raise ColabRunnerError(
                    f"cache_manifest target_id mismatch: {cmf.get('target_id')!r} != {spec['target_id']!r}"
                )
            if cmf.get("spec_sha256") != spec_sha:
                raise ColabRunnerError(
                    f"cache_manifest spec_sha256 mismatch: {cmf.get('spec_sha256')!r} != {spec_sha!r}"
                )
            if cmf.get("seed_idx") != int(args.seed_idx):
                raise ColabRunnerError(
                    f"cache_manifest seed_idx mismatch: {cmf.get('seed_idx')!r} != {int(args.seed_idx)!r}"
                )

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
            clean_edit_path.write_bytes((json.dumps(v_clean, indent=2) + "\n").encode("utf-8"))
        finally:
            shutil.rmtree(verify_dir, ignore_errors=True)

        # Reattach any MSAs bundled in cache tar
        msa_map: dict[str, Path] = {}
        msas_dir = cache_work / "msas"
        if msas_dir.is_dir():
            for ch in spec["chains"]:
                cid = str(ch["chain_id"])
                cand = msas_dir / f"{spec['target_id']}_{cid}.a3m"
                if cand.is_file() and not cand.is_symlink():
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
        # Ensure sample_{idx}.cif names are archived cleanly without duplicating b0_sample_0.cif
        for idx, cp in enumerate(rollout.cif_paths):
            src_p = Path(cp)
            arc_name = src_p.name
            if arc_name == "b0_sample_0.cif" or not re.fullmatch(r"sample_\d+\.cif", arc_name):
                arc_name = f"sample_{idx}.cif"
                dst_copy = steer_out / arc_name
                if src_p.resolve() != dst_copy.resolve():
                    shutil.copy2(src_p, dst_copy)
                src_p = dst_copy
            archive_items.append((src_p, arc_name))
        if cache_mf_path.is_file():
            shutil.copy2(cache_mf_path, steer_out / "cache_manifest.json")
            archive_items.append((steer_out / "cache_manifest.json", "cache_manifest.json"))

        # Sanitize any host path in rollout.tto_metrics (e.g. copy_baseline_noop copied_from)
        clean_tto: dict[str, Any] = {}
        if isinstance(rollout.tto_metrics, dict):
            for k, v in rollout.tto_metrics.items():
                if k == "copied_from" and isinstance(v, str):
                    clean_tto[k] = Path(v).name
                else:
                    clean_tto[k] = v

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
            "tto_metrics": clean_tto,
            "elapsed_s": elapsed,
            "cache_assets": cache_meta,
            "runtime_observed": _gpu_telemetry(),
            "evidence_tier": "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed": False,
            "clinical_or_cosmetic_intervention_authorized": False,
            "scientific_review": "not_established_by_this_tool",
        }
        manifest_path = steer_out / "steer_manifest.json"
        manifest_path.write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        archive_items.append((manifest_path, "steer_manifest.json"))

        tar_meta = _pack_tar_gz(out_dir / "talkfold_steer_bundle.tar.gz", archive_items)
        status_doc = {"status": "ok", "stage": "steer", "bundle": tar_meta, "manifest": manifest}
        (out_dir / "stage_status.json").write_bytes((json.dumps(status_doc, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        _emit_runtime_marker({
            "stage": "steer",
            "target_id": spec["target_id"],
            "is_noop": bool(rollout.is_noop),
            "elapsed_s": elapsed,
            "gpu": manifest["runtime_observed"].get("gpu_name"),
            "bundle_sha256": tar_meta["sha256"],
        })
        return status_doc
    finally:
        shutil.rmtree(cache_work, ignore_errors=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="talkfold_colab_runner.py",
        description=(
            "Secret-safe Colab GPU runner for TalkFold Boltz-2 cache/steer stages "
            "(LicenseRef-MITNC-1.0; LLM constraint generation stays on the host)."
        ),
    )
    parser.add_argument(
        "--stage",
        required=True,
        choices=list(ALLOWED_STAGES),
        help="Execution stage on Colab GPU: 'cache' (Boltz-2 baseline + distogram) or 'steer' (TTO + rollout).",
    )
    parser.add_argument("--spec", required=True, help="Path to talkfold-steering-request/1 JSON.")
    parser.add_argument("--out-dir", default="tf_work", help="Working output directory on Colab (default: tf_work).")
    parser.add_argument("--cache-tar", default=None, help="Cache tarball from --stage cache (for --stage steer).")
    parser.add_argument("--edit-json", default=None, help="Host-generated edit.json (for --stage steer).")
    parser.add_argument("--seed-idx", type=int, default=0, help="Zero-based seed offset index (default: 0).")
    parser.add_argument("--use-msa-server", action="store_true", help="Opt-in ColabFold MSA fetch during cache.")
    parser.add_argument(
        "--boltz-cache",
        default=str(DEFAULT_BOLTZ_CACHE),
        help=f"Directory storing verified Boltz-2 checkpoint & mols/ (default: {DEFAULT_BOLTZ_CACHE}).",
    )
    parser.add_argument(
        "--venv-dir",
        default=str(DEFAULT_VENV_DIR),
        help=f"Isolated Python 3.12 venv directory on Colab (default: {DEFAULT_VENV_DIR}).",
    )
    parser.add_argument(
        "--talkfold-ref",
        default=DEFAULT_TALKFOLD_REF,
        help=f"Pinned upstream holymollyhao/talkfold git commit SHA/ref (default: {DEFAULT_TALKFOLD_REF}).",
    )
    parser.add_argument(
        "--device",
        default=None,
        help="Optional torch device override (e.g. 'cuda', 'cpu'; default requires CUDA GPU).",
    )
    parser.add_argument("--in-venv", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    argv_list = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv_list)
    spec_path = Path(args.spec)
    if spec_path.is_symlink() or not spec_path.is_file():
        print(f"error: spec missing or symlinked: {spec_path}", file=sys.stderr)
        return 2
    try:
        if spec_path.stat().st_size > MAX_SPEC_BYTES:
            raise ColabRunnerError(f"spec exceeds byte cap ({MAX_SPEC_BYTES} B): {spec_path.name}")
        raw_spec = spec_path.read_bytes()
        if len(raw_spec) > MAX_SPEC_BYTES:
            raise ColabRunnerError(f"spec exceeds byte cap ({MAX_SPEC_BYTES} B): {spec_path.name}")
        spec_obj = json.loads(raw_spec.decode("utf-8"))
        spec = validate_runner_request(
            spec_obj,
            stage=args.stage,
            talkfold_ref=args.talkfold_ref,
            seed_idx=args.seed_idx,
        )
    except (ColabRunnerError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    canonical_spec = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    spec_sha = hashlib.sha256(canonical_spec.encode("utf-8")).hexdigest()
    try:
        if not args.in_venv:
            _preflight_host_gpu_before_venv(args.device)
            _ensure_venv_and_reexec(args, argv_list)
        if args.stage == "cache":
            run_stage_cache(args, spec, spec_sha)
        elif args.stage == "steer":
            run_stage_steer(args, spec, spec_sha)
        return 0
    except Exception as exc:
        try:
            out_p = Path(args.out_dir)
            out_p.mkdir(parents=True, exist_ok=True)
            err_doc = {
                "status": "error",
                "stage": args.stage,
                "recorded_utc": _utc_now(),
                "error_type": type(exc).__name__,
                "error": str(exc)[:600],
            }
            _atomic_write_bytes(
                out_p / "stage_status.json",
                (json.dumps(err_doc, indent=2, sort_keys=True) + "\n").encode("utf-8"),
            )
        except OSError:
            pass
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
