#!/usr/bin/env python3
"""Pure-stdlib TalkFold steering spec validator, Colab MCP planner, packager & verifier.

AI-assisted personal hobby and learning integration for ``regen-workbench``.
References upstream TalkFold (arXiv:2612.45825, holymollyhao/talkfold,
``LicenseRef-MITNC-1.0``) strictly by external contract and opt-in CLI/Colab
invocation — zero upstream TalkFold source code, prompts, or benchmark assets
are vendored into this repository.

Security, licensing & epistemic guarantees:
- Pure Python standard library only (Python 3.11 + 3.12, Windows & Linux).
- Reads ONLY already-injected process ``os.environ``; NEVER reads ``.env`` and
  NEVER exposes or logs credential values.
- Enforces upstream ``LicenseRef-MITNC-1.0`` ("MIT + NO CLAUDE"): explicitly
  rejects ``backend="claude"`` and ``api_provider="anthropic"`` in specs, CLI
  runs, and bundle receipts.
- Confines all local outputs strictly under ``$REGEN_DATA/structures/talkfold/``
  with symlink/hardlink refusal, no-overwrite semantics, and atomic staging.
- Never exposed via ``tools/regen_mcp.py`` or browser POST execution;
  ResearchDesk consumes only the fail-closed read-only verifier helpers here.
- Hard-stamps every validation summary, runbook, receipt, and provenance record
  with ``evidence_tier="in_silico_or_synthetic_only"``,
  ``confirmatory_claim_allowed=False``,
  ``clinical_or_cosmetic_intervention_authorized=False``, and
  ``scientific_review="not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import lzma
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from typing import Any, Mapping, Sequence
import zlib

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import regen_foundation_models as fmodels  # noqa: E402
import regen_vc_common as vc  # noqa: E402
import structure_compare as struct_cmp  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLUEPRINTS_PATH = ROOT / "config" / "research-blueprints.json"
DEFAULT_DATA_ROOT = Path(os.environ.get("REGEN_DATA", str(ROOT / "data")))

REQUEST_SCHEMA_VERSION = "talkfold-steering-request/1"
BUNDLE_SCHEMA_VERSION = "talkfold-run-bundle/1"
UPSTREAM_REPO = "https://github.com/holymollyhao/talkfold"
UPSTREAM_PAPER = "https://arxiv.org/abs/2612.45825"
DEFAULT_UPSTREAM_REF = "e525e82c9171bc3074fc146f23dfa71fdc26f0be"  # SECRETS-GUARD-IGNORE
UPSTREAM_LICENSE = "LicenseRef-MITNC-1.0"  # SECRETS-GUARD-IGNORE

ALLOWED_BACKBONES: tuple[str, ...] = ("boltz2", "of3", "mol1", "protenix", "esmfold2")
COLAB_SUPPORTED_BACKBONES: tuple[str, ...] = ("boltz2",)
ALLOWED_EXECUTION_MODES: tuple[str, ...] = (
    "colab_mcp_split",
    "colab_dispatch_split",
    "local_gpu",
)
ALLOWED_AGENT_BACKENDS: tuple[str, ...] = ("codex", "agy", "api")
FORBIDDEN_AGENT_BACKENDS: frozenset[str] = frozenset({"claude", "claude-code", "anthropic"})
ALLOWED_API_PROVIDERS: tuple[str, ...] = ("openai", "gemini", "google-genai")
FORBIDDEN_API_PROVIDERS: frozenset[str] = frozenset({"anthropic", "claude"})
ALLOWED_EFFORT_LEVELS: tuple[str, ...] = ("low", "medium", "high")
ALLOWED_ENTITY_TYPES: tuple[str, ...] = (
    "protein",
    "ligand",
    "dna",
    "rna",
    "ion",
    "glycan",
    "modified_protein",
)
ALLOWED_NEGATIVE_CONTROL_KINDS: tuple[str, ...] = (
    "unsteered_baseline",
    "experimental_pdb_reference",
    "reversed_or_noop_prompt",
    "non_interacting_partner",
    "custom",
)
REQUIRED_NEGATIVE_CONTROL_KINDS: frozenset[str] = frozenset({
    "unsteered_baseline",
    "reversed_or_noop_prompt",
})
ALLOWED_CONTROL_STATUSES: frozenset[str] = frozenset({
    "recorded",
    "pending",
    "not_applicable",
})
ALLOWED_LOCAL_STAGES: tuple[str, ...] = ("all", "cache", "agent", "steer")
ALLOWED_COLAB_GPUS: tuple[str, ...] = ("L4", "T4", "A100", "G4", "H100")

MAX_SPEC_BYTES = 1 * 1024 * 1024
MAX_RECEIPT_BYTES = 2 * 1024 * 1024
MAX_BUNDLE_ARTIFACT_BYTES = 12 * 1024 * 1024
MAX_MSA_BYTES = 12 * 1024 * 1024
MAX_FILES_PER_BUNDLE = 48
MAX_BUNDLE_TOTAL_BYTES = 96 * 1024 * 1024
MAX_SCAN_TOTAL_BYTES = 512 * 1024 * 1024
MAX_BUNDLES_SCANNED = 50
MAX_INSTRUCTION_CHARS = 4000
MAX_CHAINS = 8
MAX_POLYMER_LEN = 4096
MAX_TAR_MEMBERS = 256
MAX_TAR_TOTAL_BYTES = 128 * 1024 * 1024
MAX_LOCAL_LOG_TAIL_CHARS = 32_768

ALLOWED_BUNDLE_EXTENSIONS: frozenset[str] = frozenset({
    ".json",
    ".cif",
    ".mmcif",
    ".pdb",
    ".txt",
    ".log",
    ".md",
})
ALLOWED_MSA_EXTENSIONS: frozenset[str] = frozenset({".a3m", ".csv"})
FORBIDDEN_MODEL_SUBSTRINGS: tuple[str, ...] = ("claude", "anthropic")

TARGET_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SAFE_BUNDLE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SAFE_FLAT_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SAFE_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
SAFE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,79}$")
CHAIN_ID_RE = re.compile(r"^[A-Za-z0-9]{1,4}$")
PDB_ID_RE = re.compile(r"^[0-9A-Za-z]{4}$")
CCD_RE = re.compile(r"^[A-Za-z0-9]{1,5}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DNA_SEQ_RE = re.compile(r"^[ACGTUNacgtun]{2,4096}$")
RNA_SEQ_RE = re.compile(r"^[ACGUNacgun]{2,4096}$")
SECRET_LIKE_RE = re.compile(
    r"(?:sk-[A-Za-z0-9_-]{12,}|nvapi-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,}|"
    r"gh[pousr]_[A-Za-z0-9]{20,}|BEGIN [A-Z ]*PRIVATE KEY|Bearer\s+[A-Za-z0-9._-]{16,})"
)
HOST_PATH_SCRUB_RE = re.compile(
    r"(?:[A-Za-z]:[\\/][^\s'\",;:)}\]]+|/(?:home|Users|workspace|tmp|var|opt|root|etc|mnt|private)/[^\s'\",;:)}\]]+)"
)

ALLOWED_SPEC_TOP_KEYS: frozenset[str] = frozenset({
    "schema_version",
    "target_id",
    "title",
    "research_area",
    "portfolio_repo",
    "backbone",
    "execution_mode",
    "use_msa_server",
    "agent_backend",
    "instruction",
    "chains",
    "steering",
    "evaluation",
    "negative_controls",
    "epistemic_boundaries",
})
REQUIRED_SPEC_TOP_KEYS: frozenset[str] = ALLOWED_SPEC_TOP_KEYS - {"title", "evaluation", "use_msa_server"}

REQUIRED_RECEIPT_KEYS: frozenset[str] = frozenset({
    "schema_version",
    "bundle_id",
    "created_utc",
    "target_id",
    "research_area",
    "portfolio_repo",
    "backbone",
    "execution_mode",
    "backend",
    "api_provider",
    "model",
    "upstream_talkfold_ref",
    "seed_idx",
    "instruction",
    "is_noop",
    "spec_sha256",
    "colab_cu_audit",
    "structure_compare_status",
    "samples",
    "tto_metrics",
    "negative_controls",
    "files",
    "evidence_tier",
    "confirmatory_claim_allowed",
    "clinical_or_cosmetic_intervention_authorized",
    "scientific_review",
    "license",
    "license_review_required",
})

SUBPROCESS_ALLOWLIST_ENV_KEYS: tuple[str, ...] = (
    "PATH",
    "HOME",
    "USERPROFILE",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "APPDATA",
    "LOCALAPPDATA",
    "SYSTEMDRIVE",
    "TMPDIR",
    "TEMP",
    "TMP",
    "XDG_CONFIG_HOME",
    "XDG_CACHE_HOME",
    "XDG_DATA_HOME",
    "LANG",
    "LC_ALL",
    "TERM",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "PYTHONDONTWRITEBYTECODE",
    "OMP_NUM_THREADS",
    "CUDA_VISIBLE_DEVICES",
    "TALKFOLD_BOLTZ2_CACHE",
)

TRACKED_ENV_VARS: tuple[tuple[str, str], ...] = (
    ("TALKFOLD_BOLTZ2_CACHE", "Local Boltz-2 cache dir containing boltz2_conf.ckpt and mols/"),
    ("OPENAI_API_KEY", "Optional OpenAI API key for host --backend api --api-provider openai"),
    ("GEMINI_API_KEY", "Optional Gemini API key for host --backend api --api-provider gemini"),
)


class TalkFoldError(ValueError):
    """Raised on validation, confinement, licensing, or packaging errors."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _is_nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _is_strict_int(val: Any) -> bool:
    return type(val) is int


def _is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _redact(text: str) -> str:
    """Redact common API keys/tokens from error messages and log snippets."""
    if not isinstance(text, str):
        return ""
    cleaned = SECRET_LIKE_RE.sub("[REDACTED]", text)
    for key_var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "NVIDIA_API_KEY", "OMTX_API_KEY", "JAPANFOLD_API_KEY"):
        val = os.environ.get(key_var, "")
        if isinstance(val, str) and len(val.strip()) >= 8:
            cleaned = cleaned.replace(val.strip(), "[REDACTED]")
    return cleaned


def _check_no_secrets_recursive(obj: Any, prefix: str) -> None:
    if isinstance(obj, str):
        if SECRET_LIKE_RE.search(obj):
            raise TalkFoldError(f"{prefix} appears to contain a credential or secret token")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and SECRET_LIKE_RE.search(k):
                raise TalkFoldError(f"{prefix} contains a key matching a credential or secret pattern")
            safe_k = k if isinstance(k, str) and len(k) <= 64 else "[key]"
            _check_no_secrets_recursive(v, f"{prefix}.{safe_k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _check_no_secrets_recursive(item, f"{prefix}[{i}]")


def _is_safe_relative_path(raw: str) -> bool:
    if not raw or "\x00" in raw or "\\" in raw or ":" in raw:
        return False
    p_posix = PurePosixPath(raw)
    p_win = PureWindowsPath(raw)
    if p_posix.is_absolute() or p_win.is_absolute() or bool(p_win.drive):
        return False
    return ".." not in p_posix.parts


def _is_safe_msa_relpath(raw: str) -> bool:
    if not _is_safe_relative_path(raw):
        return False
    parts = PurePosixPath(raw).parts
    if not parts or any(part.startswith(".") for part in parts):
        return False
    return Path(raw).suffix.lower() in ALLOWED_MSA_EXTENSIONS


def _has_allowed_bundle_extension(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_BUNDLE_EXTENSIONS


def _validate_model_name(model: Any, *, field: str = "agent_backend.model") -> str | None:
    if model is None:
        return None
    if not isinstance(model, str) or not SAFE_MODEL_RE.fullmatch(model):
        return f"{field} must match {SAFE_MODEL_RE.pattern} (no leading '-' or control characters)"
    low = model.lower()
    if any(tok in low for tok in FORBIDDEN_MODEL_SUBSTRINGS):
        return f"{field}={model!r} is forbidden by upstream {UPSTREAM_LICENSE} (MIT + NO CLAUDE)"
    return None


def _basename_cross_platform(raw: str) -> str:
    if "\\" in raw or (len(raw) >= 2 and raw[1] == ":"):
        return PureWindowsPath(raw).name or "[path]"
    return PurePosixPath(raw).name or "[path]"


def _sanitize_error_paths(text: str, known_paths: Sequence[Path | None] = ()) -> str:
    cleaned = _redact(text)
    for kp in known_paths:
        if kp is None:
            continue
        for candidate in (str(kp), str(kp.resolve(strict=False))):
            if candidate and candidate != kp.name:
                cleaned = cleaned.replace(candidate, kp.name)
    cleaned = HOST_PATH_SCRUB_RE.sub(lambda m: _basename_cross_platform(m.group(0)), cleaned)
    if vc.contains_host_path(cleaned):
        cleaned = re.sub(r"/(?:home|Users|workspace)\b", "[path]", cleaned)
        cleaned = re.sub(r"[A-Za-z]:[\\/]", "[path]", cleaned)
    return cleaned


def _read_regular_file_limited(path: Path, *, max_bytes: int, label: str = "file") -> bytes:
    """Read a regular non-symlink, non-hardlinked file with strict size cap and non-blocking FIFO guard."""
    if path.is_symlink():
        raise TalkFoldError(f"{label} must not be a symlink: {path.name}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise TalkFoldError(f"cannot open {label} {path.name}: {exc.strerror or exc}") from exc
    try:
        try:
            st = os.fstat(fd)
        except OSError as exc:
            raise TalkFoldError(f"cannot stat {label} {path.name}: {exc.strerror or exc}") from exc
        if not stat.S_ISREG(st.st_mode):
            raise TalkFoldError(f"{label} is not a regular file: {path.name}")
        if os.name == "posix" and st.st_nlink > 1:
            raise TalkFoldError(f"{label} must not be hardlinked (nlink={st.st_nlink}): {path.name}")
        if st.st_size > max_bytes:
            raise TalkFoldError(
                f"{label} {path.name} exceeds byte cap ({st.st_size} > {max_bytes})"
            )
        chunks: list[bytes] = []
        total = 0
        while True:
            try:
                chunk = os.read(fd, min(65536, max_bytes - total + 1))
            except OSError as exc:
                raise TalkFoldError(f"cannot read {label} {path.name}: {exc.strerror or exc}") from exc
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise TalkFoldError(f"{label} {path.name} exceeded byte cap ({max_bytes})")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def _hash_regular_file_limited(
    path: Path,
    *,
    max_bytes: int,
    label: str = "file",
    capture_bytes: bool = False,
) -> tuple[int, str, bytes | None]:
    """Stream-hash a regular non-symlink, non-hardlinked file in O(1) RAM (or capture bytes once)."""
    if path.is_symlink():
        raise TalkFoldError(f"{label} must not be a symlink: {path.name}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise TalkFoldError(f"cannot open {label} {path.name}: {exc.strerror or exc}") from exc
    try:
        try:
            st = os.fstat(fd)
        except OSError as exc:
            raise TalkFoldError(f"cannot stat {label} {path.name}: {exc.strerror or exc}") from exc
        if not stat.S_ISREG(st.st_mode):
            raise TalkFoldError(f"{label} is not a regular file: {path.name}")
        if os.name == "posix" and st.st_nlink > 1:
            raise TalkFoldError(f"{label} must not be hardlinked (nlink={st.st_nlink}): {path.name}")
        if st.st_size > max_bytes:
            raise TalkFoldError(
                f"{label} {path.name} exceeds byte cap ({st.st_size} > {max_bytes})"
            )
        hasher = hashlib.sha256()
        captured: list[bytes] | None = [] if capture_bytes else None
        total = 0
        while True:
            try:
                chunk = os.read(fd, min(65536, max_bytes - total + 1))
            except OSError as exc:
                raise TalkFoldError(f"cannot read {label} {path.name}: {exc.strerror or exc}") from exc
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise TalkFoldError(f"{label} {path.name} exceeded byte cap ({max_bytes})")
            hasher.update(chunk)
            if captured is not None:
                captured.append(chunk)
        return total, hasher.hexdigest(), (b"".join(captured) if captured is not None else None)
    finally:
        os.close(fd)


def _check_no_symlink_components(path: Path, *, stop_at: Path) -> None:
    cur = path
    stop_res = stop_at.resolve(strict=False)
    while True:
        if cur.is_symlink():
            raise TalkFoldError(f"symlink forbidden in output path: {cur.name}")
        if cur.resolve(strict=False) == stop_res:
            break
        parent = cur.parent
        if parent == cur:
            break
        cur = parent


def _resolve_confined_out_dir(
    out_dir: Path,
    *,
    data_root: Path | None = None,
    subdir: str = "talkfold",
    allow_existing: bool = False,
    require_existing: bool = False,
) -> Path:
    if ".." in out_dir.parts:
        raise TalkFoldError("output directory must not contain '..' path segments")
    base_data = Path(data_root) if data_root is not None else Path(
        os.environ.get("REGEN_DATA", str(ROOT / "data"))
    )
    allowed_root = base_data / "structures" / subdir
    if base_data.is_symlink() or (base_data / "structures").is_symlink() or allowed_root.is_symlink():
        raise TalkFoldError(f"talkfold output root ({subdir}) must not be a symlink")
    candidate = out_dir if out_dir.is_absolute() else (Path.cwd() / out_dir)
    if candidate.is_symlink():
        raise TalkFoldError("output directory must not be a symlink")
    resolved_root = allowed_root.resolve(strict=False)
    resolved_cand = candidate.resolve(strict=False)
    try:
        rel = resolved_cand.relative_to(resolved_root)
    except ValueError as exc:
        raise TalkFoldError(
            f"output directory must stay strictly inside $REGEN_DATA/structures/{subdir}/<run-id>"
        ) from exc
    if not rel.parts or len(rel.parts) != 1:
        raise TalkFoldError(
            f"output directory must be a direct child <run-id> under $REGEN_DATA/structures/{subdir}/"
        )
    run_id = rel.parts[0]
    if run_id in {".", ".."} or not SAFE_BUNDLE_ID_RE.fullmatch(run_id):
        raise TalkFoldError(f"invalid run directory name: {run_id!r}")
    _check_no_symlink_components(candidate, stop_at=base_data)
    if resolved_cand.is_symlink():
        raise TalkFoldError("output directory must not be a symlink")
    exists = candidate.exists() or resolved_cand.exists()
    if require_existing:
        if not exists or not resolved_cand.is_dir():
            raise TalkFoldError(f"expected existing working directory for stage resumption: {run_id}")
    elif not allow_existing and exists:
        raise TalkFoldError(f"refusing to overwrite existing output directory: {run_id}")
    return resolved_cand


def _safe_extract_tar(
    tar_path: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_total_bytes: int = MAX_TAR_TOTAL_BYTES,
) -> list[Path]:
    if tar_path.is_symlink() or not tar_path.is_file():
        raise TalkFoldError(f"tar archive must be a regular non-symlink file: {tar_path.name}")
    dest_resolved = dest_dir.resolve(strict=False)
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    created_dirs: set[Path] = {dest_resolved}
    total_bytes = 0
    member_count = 0
    try:
        with tarfile.open(tar_path, "r:*") as tf:
            for m in tf:
                member_count += 1
                if member_count > max_members:
                    raise TalkFoldError(f"tar archive exceeds member cap ({max_members})")
                if m.issym() or m.islnk() or m.isdev() or m.isfifo():
                    raise TalkFoldError(f"tar archive contains forbidden link/special member: {m.name!r}")
                norm_name = m.name
                while norm_name.startswith("./"):
                    norm_name = norm_name[2:]
                if not norm_name or norm_name == ".":
                    tf.members.clear()
                    continue
                if not _is_safe_relative_path(norm_name):
                    raise TalkFoldError(f"tar archive contains unsafe path: {m.name!r}")
                target = (dest_resolved / norm_name).resolve(strict=False)
                try:
                    target.relative_to(dest_resolved)
                except ValueError as exc:
                    raise TalkFoldError(f"tar member escapes destination: {m.name!r}") from exc
                if m.isdir():
                    if target not in created_dirs:
                        target.mkdir(parents=True, exist_ok=True)
                        created_dirs.add(target)
                    tf.members.clear()
                    continue
                if not m.isfile():
                    raise TalkFoldError(f"unsupported tar member type: {m.name!r}")
                if m.size < 0 or m.size > MAX_BUNDLE_ARTIFACT_BYTES:
                    raise TalkFoldError(
                        f"tar member {m.name!r} exceeds artifact byte limit ({m.size})"
                    )
                if target.parent not in created_dirs:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    created_dirs.add(target.parent)
                src = tf.extractfile(m)
                if src is None:
                    raise TalkFoldError(f"unable to read tar member: {m.name!r}")
                with src, target.open("wb") as dst:
                    written = 0
                    while True:
                        buf = src.read(65536)
                        if not buf:
                            break
                        written += len(buf)
                        total_bytes += len(buf)
                        if written > MAX_BUNDLE_ARTIFACT_BYTES:
                            raise TalkFoldError(f"tar member {m.name!r} exceeded declared size")
                        if total_bytes > max_total_bytes:
                            raise TalkFoldError(
                                f"tar archive exceeds total extracted byte limit ({max_total_bytes})"
                            )
                        dst.write(buf)
                extracted.append(target)
                tf.members.clear()
    except (tarfile.TarError, EOFError, zlib.error, lzma.LZMAError, OSError) as exc:
        raise TalkFoldError(f"invalid tar archive {tar_path.name}: {exc}") from exc
    return extracted


# ---------- 1. Steering Spec Validation (talkfold-steering-request/1) ----------


def validate_steering_spec(
    payload: Any,
    *,
    blueprints_path: Path | None = DEFAULT_BLUEPRINTS_PATH,
) -> dict[str, Any]:
    """Strictly validate a talkfold-steering-request/1 JSON object offline."""
    if not isinstance(payload, dict):
        raise TalkFoldError("steering spec root must be a JSON object")
    vc.check_no_host_paths_recursive(payload, "steering_spec")
    _check_no_secrets_recursive(payload, "steering_spec")

    errors: list[str] = []
    missing = sorted(REQUIRED_SPEC_TOP_KEYS - set(payload.keys()))
    if missing:
        errors.append(f"missing required keys: {', '.join(missing)}")
    extra = sorted(set(payload.keys()) - ALLOWED_SPEC_TOP_KEYS)
    if extra:
        errors.append(f"unexpected keys: {', '.join(extra)}")

    if payload.get("schema_version") != REQUEST_SCHEMA_VERSION:
        errors.append(f"schema_version must be {REQUEST_SCHEMA_VERSION!r}")

    tid = payload.get("target_id")
    if not isinstance(tid, str) or tid in {".", ".."} or ".." in tid or not TARGET_ID_RE.fullmatch(tid):
        errors.append("target_id must match ^[A-Za-z0-9._-]{1,64}$ without '..'")

    if "title" in payload and not _is_nonempty_str(payload.get("title")):
        errors.append("title must be a non-empty string when provided")

    area = payload.get("research_area")
    if not _is_nonempty_str(area):
        errors.append("research_area must be a non-empty string")
    elif blueprints_path is not None and blueprints_path.is_file():
        valid_areas = fmodels.load_blueprint_area_ids(blueprints_path)
        if area not in valid_areas:
            errors.append(f"research_area {area!r} is not a valid Research Desk blueprint area")

    repo = payload.get("portfolio_repo")
    if not isinstance(repo, str) or not vc.REPO_RE.fullmatch(repo):
        errors.append("portfolio_repo must be a valid repository slug")

    backbone = payload.get("backbone")
    if backbone not in ALLOWED_BACKBONES:
        errors.append(f"backbone must be one of {list(ALLOWED_BACKBONES)}")

    exec_mode = payload.get("execution_mode")
    if exec_mode not in ALLOWED_EXECUTION_MODES:
        errors.append(f"execution_mode must be one of {list(ALLOWED_EXECUTION_MODES)}")

    use_msa_server = payload.get("use_msa_server", False)
    if type(use_msa_server) is not bool:
        errors.append("use_msa_server must be a boolean")

    # Agent backend (strict LicenseRef-MITNC-1.0 non-Anthropic enforcement)
    ab = payload.get("agent_backend")
    if not isinstance(ab, dict):
        errors.append("agent_backend must be an object")
    else:
        allowed_ab_keys = {"backend", "api_provider", "model", "effort"}
        ab_extra = sorted(set(ab.keys()) - allowed_ab_keys)
        if ab_extra:
            errors.append(f"agent_backend unexpected keys: {', '.join(ab_extra)}")
        backend = ab.get("backend")
        if isinstance(backend, str) and backend.strip().lower() in FORBIDDEN_AGENT_BACKENDS:
            errors.append(
                f"agent_backend.backend={backend!r} is forbidden by upstream {UPSTREAM_LICENSE} (MIT + NO CLAUDE); use codex, agy, or api (openai/gemini)"
            )
        elif backend not in ALLOWED_AGENT_BACKENDS:
            errors.append(f"agent_backend.backend must be one of {list(ALLOWED_AGENT_BACKENDS)}")
        api_provider = ab.get("api_provider")
        if isinstance(api_provider, str) and api_provider.strip().lower() in FORBIDDEN_API_PROVIDERS:
            errors.append(
                f"agent_backend.api_provider={api_provider!r} is forbidden by upstream {UPSTREAM_LICENSE} (MIT + NO CLAUDE); use openai or gemini"
            )
        elif backend == "api":
            if api_provider not in ALLOWED_API_PROVIDERS:
                errors.append(
                    f"agent_backend.api_provider must be one of {list(ALLOWED_API_PROVIDERS)} when backend='api'"
                )
            if not _is_nonempty_str(ab.get("model")):
                errors.append("agent_backend.model is required when backend='api'")
            else:
                model_err = _validate_model_name(ab.get("model"))
                if model_err:
                    errors.append(model_err)
        else:
            if api_provider is not None:
                errors.append("agent_backend.api_provider must be null unless backend='api'")
            if ab.get("model") is not None:
                model_err = _validate_model_name(ab.get("model"))
                if model_err:
                    errors.append(model_err)
        effort = ab.get("effort", "medium")
        if effort not in ALLOWED_EFFORT_LEVELS:
            errors.append(f"agent_backend.effort must be one of {list(ALLOWED_EFFORT_LEVELS)}")

    # Natural-language steering instruction
    instr = payload.get("instruction")
    if not _is_nonempty_str(instr):
        errors.append("instruction must be a non-empty natural-language steering prompt")
    elif len(instr) > MAX_INSTRUCTION_CHARS:
        errors.append(f"instruction exceeds {MAX_INSTRUCTION_CHARS} characters")

    # Chains
    chains = payload.get("chains")
    seen_chain_ids: set[str] = set()
    if not isinstance(chains, list) or not (1 <= len(chains) <= MAX_CHAINS):
        errors.append(f"chains must be a list of 1..{MAX_CHAINS} entries")
    else:
        allowed_chain_keys = {
            "chain_id",
            "entity_type",
            "sequence",
            "smiles",
            "ccd",
            "msa_relpath",
            "count",
            "source",
        }
        for idx, ch in enumerate(chains):
            pfx = f"chains[{idx}]"
            if not isinstance(ch, dict):
                errors.append(f"{pfx} must be an object")
                continue
            ch_extra = sorted(set(ch.keys()) - allowed_chain_keys)
            if ch_extra:
                errors.append(f"{pfx} unexpected keys: {', '.join(ch_extra)}")
            cid = ch.get("chain_id")
            if not isinstance(cid, str) or not CHAIN_ID_RE.fullmatch(cid):
                errors.append(f"{pfx}.chain_id must match {CHAIN_ID_RE.pattern}")
            elif cid in seen_chain_ids:
                errors.append(f"duplicate chain_id {cid!r}")
            else:
                seen_chain_ids.add(cid)
            etype = ch.get("entity_type")
            if etype not in ALLOWED_ENTITY_TYPES:
                errors.append(f"{pfx}.entity_type must be one of {list(ALLOWED_ENTITY_TYPES)}")
            cnt = ch.get("count", 1)
            if not _is_strict_int(cnt) or not (1 <= cnt <= 8):
                errors.append(f"{pfx}.count must be integer 1..8")
            seq = ch.get("sequence")
            smiles = ch.get("smiles")
            ccd = ch.get("ccd")
            if etype in ("protein", "modified_protein"):
                if not isinstance(seq, str) or not vc.PROTEIN_AA_RE.fullmatch(seq.strip().upper()):
                    errors.append(f"{pfx}.sequence must be a valid amino-acid sequence (2..{MAX_POLYMER_LEN} aa)")
            elif etype == "dna":
                if not isinstance(seq, str) or not DNA_SEQ_RE.fullmatch(seq.strip()):
                    errors.append(f"{pfx}.sequence must be a valid DNA sequence")
            elif etype == "rna":
                if not isinstance(seq, str) or not RNA_SEQ_RE.fullmatch(seq.strip()):
                    errors.append(f"{pfx}.sequence must be a valid RNA sequence")
            elif etype in ("ligand", "ion", "glycan"):
                if not (_is_nonempty_str(smiles) or _is_nonempty_str(ccd)):
                    errors.append(f"{pfx} ({etype}) requires non-empty smiles or ccd")
                if ccd is not None and (not isinstance(ccd, str) or not CCD_RE.fullmatch(ccd.strip())):
                    errors.append(f"{pfx}.ccd must match {CCD_RE.pattern}")
            msa_rel = ch.get("msa_relpath")
            if msa_rel is not None:
                if not isinstance(msa_rel, str) or not _is_safe_msa_relpath(msa_rel):
                    errors.append(
                        f"{pfx}.msa_relpath must be a safe non-hidden relative path ending in "
                        f"{sorted(ALLOWED_MSA_EXTENSIONS)}"
                    )

    # Steering config (locked TalkFold invariants)
    st_cfg = payload.get("steering")
    if not isinstance(st_cfg, dict):
        errors.append("steering must be an object")
    else:
        allowed_st_keys = {
            "num_samples",
            "num_seeds",
            "base_seed",
            "num_recycles",
            "num_sampling_steps",
            "se3_randomize",
            "final_recycle_only",
            "keep_weight",
            "zreg_weight",
            "tto_steps",
            "tto_lr",
            "adapter_rank",
        }
        st_extra = sorted(set(st_cfg.keys()) - allowed_st_keys)
        if st_extra:
            errors.append(f"steering unexpected keys: {', '.join(st_extra)}")
        ns = st_cfg.get("num_samples")
        if not _is_strict_int(ns) or not (1 <= ns <= 10):
            errors.append("steering.num_samples must be integer 1..10")
        nseeds = st_cfg.get("num_seeds")
        if not _is_strict_int(nseeds) or not (1 <= nseeds <= 3):
            errors.append("steering.num_seeds must be integer 1..3")
        bseed = st_cfg.get("base_seed")
        if not _is_strict_int(bseed) or not (0 <= bseed <= 2**31 - 1):
            errors.append("steering.base_seed must be non-negative 32-bit int")
        nrec = st_cfg.get("num_recycles")
        if nrec is not None and (not _is_strict_int(nrec) or not (0 <= nrec <= 20)):
            errors.append("steering.num_recycles must be null or integer 0..20")
        nsteps = st_cfg.get("num_sampling_steps", 200)
        if not _is_strict_int(nsteps) or not (10 <= nsteps <= 500):
            errors.append("steering.num_sampling_steps must be integer 10..500")
        if type(st_cfg.get("se3_randomize", True)) is not bool:
            errors.append("steering.se3_randomize must be boolean")
        if st_cfg.get("final_recycle_only") is not True:
            errors.append("steering.final_recycle_only must be boolean true")
        if not _is_finite_number(st_cfg.get("keep_weight", 0.0)) or float(st_cfg.get("keep_weight", 0.0)) != 0.0:
            errors.append("steering.keep_weight must be 0.0 (locked TalkFold standard)")
        if not _is_finite_number(st_cfg.get("zreg_weight", 0.0)) or float(st_cfg.get("zreg_weight", 0.0)) != 0.0:
            errors.append("steering.zreg_weight must be 0.0 (locked TalkFold standard)")
        tto_steps = st_cfg.get("tto_steps", 40)
        if not _is_strict_int(tto_steps) or not (1 <= tto_steps <= 200):
            errors.append("steering.tto_steps must be integer 1..200")
        tto_lr = st_cfg.get("tto_lr", 0.03)
        if not _is_finite_number(tto_lr) or not (0.0 < float(tto_lr) <= 1.0):
            errors.append("steering.tto_lr must be finite float in (0, 1]")
        rank = st_cfg.get("adapter_rank", 8)
        if not _is_strict_int(rank) or not (1 <= rank <= 64):
            errors.append("steering.adapter_rank must be integer 1..64")

    # Optional evaluation selectors for structure_compare.py
    ev = payload.get("evaluation")
    if ev is not None:
        if not isinstance(ev, dict):
            errors.append("evaluation must be an object when provided")
        else:
            allowed_ev_keys = {
                "receptor_chain",
                "partner_chain",
                "reference_chain",
                "reference_partner_chain",
                "reference_pdb_id",
                "ligand_ccd",
                "min_identity",
                "min_coverage",
            }
            ev_extra = sorted(set(ev.keys()) - allowed_ev_keys)
            if ev_extra:
                errors.append(f"evaluation unexpected keys: {', '.join(ev_extra)}")
            for ck in ("receptor_chain", "partner_chain", "reference_chain", "reference_partner_chain"):
                cval = ev.get(ck)
                if cval is not None and (not isinstance(cval, str) or not CHAIN_ID_RE.fullmatch(cval)):
                    errors.append(f"evaluation.{ck} must match {CHAIN_ID_RE.pattern}")
            if ev.get("receptor_chain") and seen_chain_ids and ev["receptor_chain"] not in seen_chain_ids:
                errors.append(f"evaluation.receptor_chain {ev['receptor_chain']!r} not in chains")
            if ev.get("partner_chain") and seen_chain_ids and ev["partner_chain"] not in seen_chain_ids:
                errors.append(f"evaluation.partner_chain {ev['partner_chain']!r} not in chains")
            if ev.get("reference_pdb_id") is not None and (
                not isinstance(ev["reference_pdb_id"], str)
                or not PDB_ID_RE.fullmatch(ev["reference_pdb_id"])
            ):
                errors.append("evaluation.reference_pdb_id must be a 4-character PDB ID")
            if ev.get("ligand_ccd") is not None and (
                not isinstance(ev["ligand_ccd"], str)
                or not CCD_RE.fullmatch(ev["ligand_ccd"])
            ):
                errors.append("evaluation.ligand_ccd must match ^[A-Za-z0-9]{1,5}$")
            for frac_k in ("min_identity", "min_coverage"):
                fv = ev.get(frac_k)
                if fv is not None and (not _is_finite_number(fv) or not (0.0 <= float(fv) <= 1.0)):
                    errors.append(f"evaluation.{frac_k} must be finite float in [0, 1]")

    # Negative controls
    neg = payload.get("negative_controls")
    if not isinstance(neg, list) or not (2 <= len(neg) <= vc.MAX_NEGATIVE_CONTROLS):
        errors.append("negative_controls must be a list of at least 2 structured control records")
    else:
        seen_kinds: set[str] = set()
        for idx, item in enumerate(neg):
            pfx = f"negative_controls[{idx}]"
            if not isinstance(item, dict):
                errors.append(f"{pfx} must be an object")
                continue
            kind = item.get("kind")
            if kind not in ALLOWED_NEGATIVE_CONTROL_KINDS:
                errors.append(f"{pfx}.kind must be one of {list(ALLOWED_NEGATIVE_CONTROL_KINDS)}")
            else:
                seen_kinds.add(kind)
            if not _is_nonempty_str(item.get("description")):
                errors.append(f"{pfx}.description must be a non-empty string")
            pdb_id = item.get("pdb_id")
            if pdb_id is not None and (not isinstance(pdb_id, str) or not PDB_ID_RE.fullmatch(pdb_id)):
                errors.append(f"{pfx}.pdb_id must be null or a 4-character PDB ID")
        missing_controls = sorted(REQUIRED_NEGATIVE_CONTROL_KINDS - seen_kinds)
        if missing_controls:
            errors.append(
                f"negative_controls must declare required control kind(s): {', '.join(missing_controls)}"
            )

    # Epistemic boundaries
    ep = payload.get("epistemic_boundaries")
    if not isinstance(ep, dict):
        errors.append("epistemic_boundaries must be an object")
    else:
        if ep.get("evidence_tier_ceiling") != vc.EVIDENCE_TIER:
            errors.append(f"epistemic_boundaries.evidence_tier_ceiling must be {vc.EVIDENCE_TIER!r}")
        if ep.get("confirmatory_claim_allowed") is not False:
            errors.append("epistemic_boundaries.confirmatory_claim_allowed must be boolean false")
        if ep.get("clinical_or_cosmetic_intervention_authorized") is not False:
            errors.append(
                "epistemic_boundaries.clinical_or_cosmetic_intervention_authorized must be boolean false"
            )
        if ep.get("scientific_review") != vc.SCIENTIFIC_REVIEW:
            errors.append(f"epistemic_boundaries.scientific_review must be {vc.SCIENTIFIC_REVIEW!r}")
        if ep.get("license_review_required") is not True:
            errors.append("epistemic_boundaries.license_review_required must be boolean true")

    if errors:
        raise TalkFoldError("; ".join(errors))
    return payload


def load_and_validate_spec(
    spec_path: Path,
    *,
    blueprints_path: Path | None = DEFAULT_BLUEPRINTS_PATH,
) -> tuple[dict[str, Any], str]:
    raw = _read_regular_file_limited(spec_path, max_bytes=MAX_SPEC_BYTES, label="steering spec")
    parsed = vc.decode_json(raw, label=spec_path.name)
    validated = validate_steering_spec(parsed, blueprints_path=blueprints_path)
    canonical = json.dumps(validated, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return validated, _sha256_bytes(canonical.encode("utf-8"))


# ---------- 2. Environment & bwrap Runtime Status (Never reads .env) ----------


def probe_bwrap_namespaces(timeout_s: float = 5.0) -> dict[str, Any]:
    """Actively probe whether bubblewrap can create unprivileged user/net namespaces."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return {
            "binary_found": False,
            "namespaces_supported": False,
            "detail": "bwrap executable not found on PATH",
        }
    if os.name != "posix":
        return {
            "binary_found": True,
            "namespaces_supported": False,
            "detail": "bwrap namespace isolation is POSIX/Linux only",
        }
    true_bin = "/bin/true" if Path("/bin/true").exists() else "/usr/bin/true"
    cmd: list[str] = [bwrap, "--unshare-net", "--die-with-parent"]
    for sys_dir in ("/usr", "/bin", "/lib", "/lib64"):
        if Path(sys_dir).exists():
            cmd.extend(["--ro-bind", sys_dir, sys_dir])
    cmd.extend(["--", true_bin])
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "binary_found": True,
            "namespaces_supported": False,
            "detail": _redact(f"bwrap probe failed: {type(exc).__name__}")[:240],
        }
    if proc.returncode == 0:
        return {
            "binary_found": True,
            "namespaces_supported": True,
            "detail": "bwrap unprivileged network/user namespace preflight passed",
        }
    err_line = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip().splitlines()
    summary = _redact(err_line[0] if err_line else f"exit {proc.returncode}")[:240]
    return {
        "binary_found": True,
        "namespaces_supported": False,
        "detail": summary,
    }


def _probe_talkfold_cli(talkfold_python: Path | None = None) -> dict[str, Any]:
    if talkfold_python is not None:
        py = Path(talkfold_python)
        if not py.is_file():
            return {"installed": False, "detail": "specified --talkfold-python not found"}
        try:
            proc = subprocess.run(
                [str(py), "-c", "import talkfold; print(getattr(talkfold, '__version__', 'installed'))"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"installed": False, "detail": f"probe error: {type(exc).__name__}"}
        if proc.returncode == 0:
            return {"installed": True, "version": proc.stdout.strip()[:64]}
        return {"installed": False, "detail": "talkfold package not importable in specified python"}
    exe = shutil.which("talkfold")
    if exe:
        return {"installed": True, "entrypoint": "talkfold"}
    return {"installed": False, "detail": "talkfold CLI not found on PATH (external install required; never vendored)"}


def env_and_runtime_status(
    environ: Mapping[str, str] | None = None,
    *,
    talkfold_python: Path | None = None,
    probe_bwrap: bool = True,
) -> dict[str, Any]:
    """Presence-only env & local runtime readiness (NEVER opens .env)."""
    env = os.environ if environ is None else environ
    env_vars: dict[str, dict[str, Any]] = {}
    for var_name, description in TRACKED_ENV_VARS:
        raw_val = env.get(var_name, "")
        configured = isinstance(raw_val, str) and bool(raw_val.strip())
        env_vars[var_name] = {
            "configured": configured,
            "configured_not_verified": True,
            "description": description,
        }
    bwrap_info = probe_bwrap_namespaces() if probe_bwrap else {
        "binary_found": bool(shutil.which("bwrap")),
        "namespaces_supported": None,
        "detail": "probe skipped",
    }
    tf_info = _probe_talkfold_cli(talkfold_python)
    if bwrap_info.get("namespaces_supported"):
        recommended_agent_mode = "host_bwrap_agent_or_reviewed_edit_json"
    else:
        recommended_agent_mode = (
            "reviewed_edit_json_handoff_or_bare_metal_linux_host "
            "(container denies bwrap user namespaces)"
        )
    return {
        "schema_version": "talkfold-status/1",
        "upstream_repo": UPSTREAM_REPO,
        "upstream_paper": UPSTREAM_PAPER,
        "pinned_upstream_ref": DEFAULT_UPSTREAM_REF,
        "license": UPSTREAM_LICENSE,
        "license_review_required": True,
        "non_anthropic_backends_only": True,
        "allowed_backends": list(ALLOWED_AGENT_BACKENDS),
        "allowed_api_providers": list(ALLOWED_API_PROVIDERS),
        "env_vars": env_vars,
        "talkfold_local": tf_info,
        "bwrap": bwrap_info,
        "recommended_workflow": "colab_mcp_split",
        "recommended_agent_mode": recommended_agent_mode,
        "remote_execution_via_desk_allowed": False,
        "remote_execution_via_mcp_allowed": False,
        **vc.epistemic_stamp(),
    }


# ---------- 3. Offline Colab MCP Split-Stage Planner ----------


def build_colab_mcp_plan(
    spec_path: Path,
    *,
    gpu: str = "L4",
    session: str | None = None,
    out_dir: str | None = None,
    use_msa_server: bool | None = None,
    blueprints_path: Path | None = DEFAULT_BLUEPRINTS_PATH,
) -> dict[str, Any]:
    """Generate a deterministic, secret-safe Colab MCP split-stage execution plan."""
    gpu_norm = gpu.strip().upper()
    if gpu_norm not in ALLOWED_COLAB_GPUS:
        raise TalkFoldError(f"unsupported Colab GPU {gpu!r}; expected one of {list(ALLOWED_COLAB_GPUS)}")
    spec, spec_sha = load_and_validate_spec(spec_path, blueprints_path=blueprints_path)
    if spec["backbone"] not in COLAB_SUPPORTED_BACKBONES:
        raise TalkFoldError(
            f"tools/talkfold_colab_runner.py supports {list(COLAB_SUPPORTED_BACKBONES)} only; "
            f"spec requests backbone={spec['backbone']!r} (use regen talkfold run-local on a local GPU)"
        )
    slug = re.sub(r"[^a-z0-9-]+", "-", spec["target_id"].lower()).strip("-")[:24] or "target"
    eff_session = session or f"regen-tf-{slug}"
    eff_out = out_dir or f"data/structures/talkfold/{slug}-seed0"
    eff_work = f"data/structures/talkfold_work/{slug}-seed0"
    eff_msa = spec.get("use_msa_server", False) if use_msa_server is None else bool(use_msa_server)
    msa_py_arg = ", '--use-msa-server'" if eff_msa else ""
    try:
        spec_rel = spec_path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        spec_rel = spec_path.name
    ref_pdb_id = (spec.get("evaluation") or {}).get("reference_pdb_id")
    ref_pdb_hint = f" [--reference-pdb data/structures/{str(ref_pdb_id).lower()}.cif]" if ref_pdb_id else ""

    steps = [
        {
            "step": 1,
            "phase": "preflight",
            "tool": "colab_sessions + colab_usage",
            "description": "Confirm no conflicting GPU sessions and record starting Colab CU balance.",
        },
        {
            "step": 2,
            "phase": "allocate_gpu",
            "tool": "colab_new",
            "arguments": {
                "session": eff_session,
                "gpu": gpu_norm,
                "project": "regen-workbench",
                "owner": "talkfold",
                "idle_ttl_minutes": 60,
                "vm_policy": "auto",
            },
            "description": f"Allocate Colab {gpu_norm} session (24 GB L4 recommended for Boltz-2 bfloat16 TTO).",
        },
        {
            "step": 3,
            "phase": "upload_inputs",
            "tool": "colab_upload",
            "uploads": [
                {"local_path": "tools/talkfold_colab_runner.py", "remote_path": "talkfold_colab_runner.py"},
                {"local_path": spec_rel, "remote_path": "steering_spec.json"},
            ],
            "description": "Upload single-file Colab runner and validated steering spec (NEVER upload .env or LLM API keys).",
        },
        {
            "step": 4,
            "phase": "stage_cache_gpu",
            "tool": "colab_exec + colab_job_status",
            "arguments": {
                "session": eff_session,
                "background": True,
                "code": (
                    "import subprocess, sys\n"
                    f"cmd = [sys.executable, 'talkfold_colab_runner.py', '--stage', 'cache', "
                    f"'--spec', 'steering_spec.json', '--out-dir', 'tf_work'{msa_py_arg}]\n"
                    "subprocess.run(cmd, check=True)\n"
                ),
            },
            "description": (
                "Run Boltz2Runner.dump_baseline() with SHA-256-verified boltz2_conf.ckpt & mols.tar -> "
                f"tf_work/talkfold_cache_bundle.tar.gz (msa_server={eff_msa}); poll colab_job_status until exit 0."
            ),
        },
        {
            "step": 5,
            "phase": "download_cache",
            "tool": "colab_download",
            "arguments": {
                "session": eff_session,
                "remote_path": "tf_work/talkfold_cache_bundle.tar.gz",
                "local_path": f"{eff_work}_cache.tar.gz",
            },
            "description": "Download unsteered baseline CIF(s), x0_extra.npz, di0_lite.npz, token_map.json, and cache_manifest.json.",
        },
        {
            "step": 6,
            "phase": "host_constraints_no_colab_llm_keys",
            "tool": "host_cli_or_reviewed_edit_json",
            "command": (
                f"Generate & review {eff_work}_edit.json locally from {eff_work}_cache.tar.gz using a "
                f"non-Anthropic backend ({spec['agent_backend']['backend']}) — zero LLM keys uploaded to Colab. "
                "For a no-op negative control, supply {\"clauses\": [], \"free_residues\": []} per upstream verify_edit_json."
            ),
            "description": (
                "Run TalkFold --stage agent on a bwrap-capable Linux host or draft/verify edit.json "
                "locally against token_map.json and di0_lite.npz (never upload LLM API keys to Colab)."
            ),
        },
        {
            "step": 7,
            "phase": "upload_edit_json_and_steer_gpu",
            "tool": "colab_upload + colab_exec + colab_job_status",
            "arguments": {
                "session": eff_session,
                "upload_edit_local": f"{eff_work}_edit.json",
                "upload_edit_remote": "edit.json",
                "background": True,
                "code": (
                    "import subprocess, sys\n"
                    "cmd = [sys.executable, 'talkfold_colab_runner.py', '--stage', 'steer', "
                    "'--spec', 'steering_spec.json', '--cache-tar', 'tf_work/talkfold_cache_bundle.tar.gz', "
                    "'--edit-json', 'edit.json', '--out-dir', 'tf_work']\n"
                    "subprocess.run(cmd, check=True)\n"
                ),
            },
            "description": (
                "Verify edit.json with TalkFold's verify_edit_json() and run Boltz2Runner.steer_and_rollout() -> "
                "tf_work/talkfold_steer_bundle.tar.gz; poll colab_job_status until exit 0. "
                "(If starting a fresh VM, also re-upload talkfold_colab_runner.py, steering_spec.json, and talkfold_cache_bundle.tar.gz.)"
            ),
        },
        {
            "step": 8,
            "phase": "download_steer_and_stop_vm",
            "tool": "colab_download + colab_stop + colab_usage",
            "arguments": {
                "session": eff_session,
                "remote_path": "tf_work/talkfold_steer_bundle.tar.gz",
                "local_path": f"{eff_work}_steer.tar.gz",
            },
            "description": "Download steered CIF bundle, immediately call colab_stop(session=...), and record postflight CU delta.",
        },
        {
            "step": 9,
            "phase": "package_and_verify_for_desk",
            "tool": "regen talkfold package",
            "command": (
                f"python3 tools/regen.py talkfold package {eff_work}_steer.tar.gz "
                f"--spec {spec_rel} --out {eff_out}{ref_pdb_hint} "
                f"[--colab-cu-json {eff_work}_cu_audit.json]"
            ),
            "description": "Run structure_compare.py, emit SHA-256-verified talkfold-run-bundle/1 receipt, and refresh ResearchDesk Models & tools.",
        },
    ]
    return {
        "schema_version": "talkfold-colab-mcp-plan/1",
        "target_id": spec["target_id"],
        "research_area": spec["research_area"],
        "portfolio_repo": spec["portfolio_repo"],
        "backbone": spec["backbone"],
        "gpu": gpu_norm,
        "session": eff_session,
        "use_msa_server": eff_msa,
        "spec_sha256": spec_sha,
        "pinned_upstream_ref": DEFAULT_UPSTREAM_REF,
        "license": UPSTREAM_LICENSE,
        "license_review_required": True,
        "llm_keys_uploaded_to_colab": False,
        "steps": steps,
        "negative_controls": spec["negative_controls"],
        **vc.epistemic_stamp(),
    }


# ---------- 4. Opt-in Local Runner Wrapper (External TalkFold Only) ----------


def _build_scrubbed_subprocess_env(
    spec: dict[str, Any],
    *,
    stage: str,
    cache_dir: Path | None = None,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    src = os.environ if base_env is None else base_env
    env: dict[str, str] = {}
    for key in SUBPROCESS_ALLOWLIST_ENV_KEYS:
        val = src.get(key)
        if val is not None:
            env[key] = str(val)
    if cache_dir is not None:
        env["TALKFOLD_BOLTZ2_CACHE"] = str(cache_dir)
    if stage in ("agent", "all") and spec["agent_backend"]["backend"] == "api":
        provider = spec["agent_backend"].get("api_provider")
        if provider == "openai" and src.get("OPENAI_API_KEY"):
            env["OPENAI_API_KEY"] = str(src["OPENAI_API_KEY"])
        elif provider in ("gemini", "google-genai") and src.get("GEMINI_API_KEY"):
            env["GEMINI_API_KEY"] = str(src["GEMINI_API_KEY"])
    # Explicitly strip any Anthropic credentials per LicenseRef-MITNC-1.0
    env.pop("ANTHROPIC_API_KEY", None)
    return env


def _write_provenance_receipt(
    action: str,
    payload: dict[str, Any],
    *,
    output_files: Sequence[Path] = (),
    data_root: Path | None = None,
) -> Path:
    base_data = Path(data_root) if data_root is not None else Path(
        os.environ.get("REGEN_DATA", str(ROOT / "data"))
    )
    if base_data.is_symlink() or (base_data / "provenance").is_symlink():
        raise TalkFoldError("provenance directory must not be a symlink")
    prov_dir = base_data / "provenance"
    prov_dir.mkdir(parents=True, exist_ok=True)
    base_res = base_data.resolve(strict=False)
    outputs: list[dict[str, Any]] = []
    for fpath in output_files:
        if fpath.is_file() and not fpath.is_symlink():
            size_b, digest, _ = _hash_regular_file_limited(
                fpath, max_bytes=MAX_BUNDLE_ARTIFACT_BYTES, label=fpath.name
            )
            try:
                rel_p = fpath.resolve(strict=True).relative_to(base_res).as_posix()
            except (ValueError, OSError):
                rel_p = fpath.name
            outputs.append({"path": rel_p, "bytes": size_b, "sha256": digest})
    full_payload = {
        "schema_version": 1,
        **payload,
        **vc.epistemic_stamp(),
    }
    vc.check_no_host_paths_recursive(full_payload, "provenance.payload")
    record = {
        "action": action,
        "when": _utc_now(),
        "payload": full_payload,
        "outputs": outputs,
    }
    vc.check_no_host_paths_recursive(record, "provenance_receipt")
    ts_ns = time.time_ns()
    while (prov_dir / f"{ts_ns}_{action}.json").exists():
        ts_ns += 1
    filename = f"{ts_ns}_{action}.json"
    out_path = prov_dir / filename
    tmp = prov_dir / f".{filename}.tmp.{os.getpid()}"
    try:
        tmp.write_bytes(
            (json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        )
        os.replace(tmp, out_path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return out_path


def _resolve_local_msa_relpath(spec_dir: Path, rel: str) -> str:
    if not _is_safe_msa_relpath(rel):
        raise TalkFoldError(
            f"unsafe or unsupported msa_relpath {rel!r} (must be non-hidden and end in {sorted(ALLOWED_MSA_EXTENSIONS)})"
        )
    base_res = spec_dir.resolve(strict=True)
    cur = spec_dir
    for part in PurePosixPath(rel).parts:
        cur = cur / part
        if cur.is_symlink():
            raise TalkFoldError(f"msa_relpath must not traverse symlinks: {rel!r}")
    if not cur.is_file():
        raise TalkFoldError(f"declared msa_relpath not found: {rel!r}")
    resolved = cur.resolve(strict=True)
    try:
        resolved.relative_to(base_res)
    except ValueError as exc:
        raise TalkFoldError(f"msa_relpath escapes spec directory: {rel!r}") from exc
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(resolved), flags)
    except OSError as exc:
        raise TalkFoldError(f"cannot open msa_relpath {rel!r}: {exc.strerror or exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise TalkFoldError(f"msa_relpath is not a regular file: {rel!r}")
        if os.name == "posix" and st.st_nlink > 1:
            raise TalkFoldError(f"msa_relpath must not be hardlinked: {rel!r}")
        if st.st_size > MAX_MSA_BYTES:
            raise TalkFoldError(f"msa_relpath exceeds byte cap ({st.st_size} > {MAX_MSA_BYTES}): {rel!r}")
    except OSError as exc:
        raise TalkFoldError(f"cannot stat msa_relpath {rel!r}: {exc.strerror or exc}") from exc
    finally:
        os.close(fd)
    return str(resolved)


def _run_subprocess_bounded(
    cmd: Sequence[str],
    *,
    env: Mapping[str, str],
    timeout_s: int,
) -> tuple[int, str]:
    """Run subprocess in its own process group with bounded rolling log tail and group kill on timeout."""
    popen_kwargs: dict[str, Any] = {
        "env": dict(env),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True
    tail_buf: deque[str] = deque()
    tail_lock = threading.Lock()
    tail_len = 0

    with subprocess.Popen(list(cmd), **popen_kwargs) as proc:
        def _drain() -> None:
            nonlocal tail_len
            stream = proc.stdout
            if stream is None:
                return
            try:
                for chunk in iter(lambda: stream.read(4096), ""):
                    with tail_lock:
                        tail_buf.append(chunk)
                        tail_len += len(chunk)
                        while tail_len > MAX_LOCAL_LOG_TAIL_CHARS and len(tail_buf) > 1:
                            removed = tail_buf.popleft()
                            tail_len -= len(removed)
            except (OSError, ValueError):
                pass

        reader = threading.Thread(target=_drain, daemon=True)
        reader.start()

        def _kill_group() -> None:
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except OSError:
                    pass
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                # Always escalate SIGKILL to any surviving child processes in the group
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError:
                    pass
            else:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    try:
                        proc.kill()
                    except OSError:
                        pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

        try:
            try:
                rc = proc.wait(timeout=timeout_s)
            except BaseException:
                _kill_group()
                reader.join(timeout=2)
                raise
            reader.join(timeout=5)
            if reader.is_alive() and os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                reader.join(timeout=1)
        finally:
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except OSError:
                    pass
        with tail_lock:
            tail_text = "".join(tail_buf)[-MAX_LOCAL_LOG_TAIL_CHARS:]
        return rc, tail_text


def run_local(
    spec_path: Path,
    *,
    out_dir: Path,
    stage: str = "all",
    talkfold_python: Path | None = None,
    cache_dir: Path | None = None,
    timeout_s: int = 1800,
    data_root: Path | None = None,
) -> dict[str, Any]:
    """Opt-in local subprocess wrapper invoking externally installed talkfold CLI.

    Writes mutable raw TalkFold outputs under ``$REGEN_DATA/structures/talkfold_work/<run-id>``
    (separate from ResearchDesk's immutable verified bundle root ``data/structures/talkfold/``).
    Stages ``agent`` and ``steer`` resume an existing working directory created by ``cache``.
    """
    if stage not in ALLOWED_LOCAL_STAGES:
        raise TalkFoldError(f"invalid --stage {stage!r}; expected one of {list(ALLOWED_LOCAL_STAGES)}")
    if not _is_strict_int(timeout_s) or not (10 <= timeout_s <= 14400):
        raise TalkFoldError("timeout_s must be integer 10..14400")
    spec, spec_sha = load_and_validate_spec(spec_path)
    resuming = stage in ("agent", "steer")
    confined_out = _resolve_confined_out_dir(
        out_dir,
        data_root=data_root,
        subdir="talkfold_work",
        allow_existing=resuming,
        require_existing=resuming,
    )

    if stage in ("agent", "all"):
        bwrap_check = probe_bwrap_namespaces()
        if not bwrap_check.get("namespaces_supported"):
            raise TalkFoldError(
                f"local --stage {stage} requires bwrap user namespaces ({bwrap_check.get('detail')}); "
                "use the split Colab MCP workflow with a locally reviewed edit.json or a bare-metal Linux host"
            )

    if talkfold_python is not None:
        tf_py = Path(talkfold_python)
        if not tf_py.is_file() or not os.access(tf_py, os.X_OK):
            raise TalkFoldError(f"--talkfold-python must be an existing executable file: {tf_py.name}")
        # Keep tf_py unresolved so PEP 405 virtual environments detect pyvenv.cfg via argv[0]
        exe_cmd = [str(tf_py), "-m", "talkfold.cli"]
    else:
        tf_bin = shutil.which("talkfold")
        if not tf_bin:
            raise TalkFoldError(
                "external talkfold CLI not found on PATH; install holymollyhao/talkfold externally "
                "(never vendored) or pass --talkfold-python"
            )
        exe_cmd = [tf_bin]

    spec_dir = spec_path.resolve().parent
    tf_chains: list[dict[str, Any]] = []
    for ch in spec["chains"]:
        entry: dict[str, Any] = {
            k: v
            for k, v in {
                "chain_id": ch["chain_id"],
                "entity_type": ch["entity_type"],
                "sequence": ch.get("sequence"),
                "smiles": ch.get("smiles"),
                "ccd": ch.get("ccd"),
                "count": ch.get("count", 1),
            }.items()
            if v is not None
        }
        if ch.get("msa_relpath"):
            entry["msa_path"] = _resolve_local_msa_relpath(spec_dir, str(ch["msa_relpath"]))
        tf_chains.append(entry)

    created_dir = False
    if not resuming:
        confined_out.parent.mkdir(parents=True, exist_ok=True)
        confined_out.mkdir(parents=True, exist_ok=False)
        created_dir = True

    target_json = confined_out / "_talkfold_target_input.json"
    if target_json.is_symlink() or (target_json.exists() and not target_json.is_file()):
        raise TalkFoldError("refusing to overwrite symlinked or non-regular _talkfold_target_input.json")
    tf_target_payload = {
        "target_id": spec["target_id"],
        "instruction": spec["instruction"],
        "chains": tf_chains,
    }
    tmp_target = confined_out / f"._talkfold_target_input.tmp.{os.getpid()}.{time.time_ns()}"
    try:
        tmp_target.write_bytes((json.dumps(tf_target_payload, indent=2) + "\n").encode("utf-8"))
        os.replace(tmp_target, target_json)
    except Exception:
        try:
            tmp_target.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    ab = spec["agent_backend"]
    st = spec["steering"]
    cmd = [
        *exe_cmd,
        "predict",
        str(target_json),
        "--backbone",
        spec["backbone"],
        "--backend",
        ab["backend"],
        "--effort",
        ab.get("effort", "medium"),
        "--out-dir",
        str(confined_out),
        "--stage",
        stage,
        "--seeds",
        str(st["num_seeds"]),
        "--samples",
        str(st["num_samples"]),
        "--base-seed",
        str(st["base_seed"]),
    ]
    if ab.get("api_provider"):
        cmd.extend(["--api-provider", ab["api_provider"]])
    if ab.get("model"):
        cmd.extend(["--model", ab["model"]])
    if st.get("num_recycles") is not None:
        cmd.extend(["--num-recycles", str(st["num_recycles"])])
    if not st.get("se3_randomize", True):
        cmd.append("--no-se3")
    if cache_dir is not None:
        cmd.extend(["--cache-dir", str(cache_dir)])

    child_env = _build_scrubbed_subprocess_env(spec, stage=stage, cache_dir=cache_dir)
    started = time.monotonic()
    try:
        rc, output_tail = _run_subprocess_bounded(cmd, env=child_env, timeout_s=timeout_s)
    except subprocess.TimeoutExpired as exc:
        elapsed = round(time.monotonic() - started, 2)
        _write_provenance_receipt(
            "talkfold_run_local",
            {
                "status": "timeout",
                "target_id": spec["target_id"],
                "stage": stage,
                "spec_sha256": spec_sha,
                "run_id": confined_out.name,
                "elapsed_s": elapsed,
            },
            data_root=data_root,
        )
        raise TalkFoldError(f"talkfold run-local timed out after {timeout_s}s") from exc
    except OSError as exc:
        if created_dir:
            shutil.rmtree(confined_out, ignore_errors=True)
        raise TalkFoldError(f"failed to launch talkfold CLI: {exc}") from exc

    elapsed = round(time.monotonic() - started, 2)
    status_str = "ok" if rc == 0 else "failed"
    _write_provenance_receipt(
        "talkfold_run_local",
        {
            "status": status_str,
            "returncode": rc,
            "target_id": spec["target_id"],
            "stage": stage,
            "backbone": spec["backbone"],
            "backend": ab["backend"],
            "spec_sha256": spec_sha,
            "run_id": confined_out.name,
            "elapsed_s": elapsed,
        },
        data_root=data_root,
    )
    if rc != 0:
        err_snip = _redact(output_tail.strip())[-800:]
        raise TalkFoldError(f"talkfold run-local failed (exit {rc}): {err_snip}")
    return {
        "status": "ok",
        "run_id": confined_out.name,
        "stage": stage,
        "target_id": spec["target_id"],
        "spec_sha256": spec_sha,
        "elapsed_s": elapsed,
        "next_step": (
            f"Package verified Desk bundle once steering finishes: "
            f"regen talkfold package data/structures/talkfold_work/{confined_out.name} "
            f"--spec {spec_path.name} --out data/structures/talkfold/{confined_out.name}"
        ),
        **vc.epistemic_stamp(),
    }


# ---------- 5. Packaging & Fail-Closed Receipt Verification (talkfold-run-bundle/1) ----------


def _locate_seed_dir(raw_root: Path, seed_idx: int) -> Path:
    seed_sub = raw_root / f"seed_{seed_idx:02d}"
    if seed_sub.is_dir() and not seed_sub.is_symlink():
        return seed_sub
    return raw_root


def _find_first_regular(search_dirs: Sequence[Path], rel_candidates: Sequence[str]) -> Path | None:
    for base in search_dirs:
        for rel in rel_candidates:
            cand = base / rel
            if cand.is_file() and not cand.is_symlink():
                return cand
    return None


def _load_optional_colab_cu_audit(colab_cu_json: Path | None) -> dict[str, Any] | None:
    if colab_cu_json is None:
        return None
    raw = _read_regular_file_limited(colab_cu_json, max_bytes=MAX_SPEC_BYTES, label="colab_cu_json")
    doc = vc.decode_json(raw, label=colab_cu_json.name)
    if not isinstance(doc, dict):
        raise TalkFoldError("colab_cu_json must be a JSON object")
    vc.check_no_host_paths_recursive(doc, "colab_cu_audit")
    _check_no_secrets_recursive(doc, "colab_cu_audit")
    allowed = {
        "session_name",
        "gpu",
        "start_balance_cu",
        "end_balance_cu",
        "cu_delta",
        "sessions_clear_after",
        "elapsed_wall_seconds",
    }
    out = {k: doc[k] for k in sorted(allowed) if k in doc}
    if not out:
        raise TalkFoldError(
            "colab_cu_json contained none of the recognized flat audit keys: "
            + ", ".join(sorted(allowed))
        )
    for num_k in ("start_balance_cu", "end_balance_cu", "cu_delta", "elapsed_wall_seconds"):
        if num_k in out and out[num_k] is not None and not _is_finite_number(out[num_k]):
            raise TalkFoldError(f"colab_cu_audit.{num_k} must be finite")
    if "sessions_clear_after" in out and type(out["sessions_clear_after"]) is not bool:
        raise TalkFoldError("colab_cu_audit.sessions_clear_after must be boolean")
    return out


def _sanitize_tto_metrics(raw_tto: Any) -> dict[str, Any]:
    if not isinstance(raw_tto, dict):
        return {}
    out: dict[str, Any] = {}
    for key, val in sorted(raw_tto.items()):
        if not isinstance(key, str) or len(key) > 64:
            continue
        if isinstance(val, bool) or val is None:
            out[key] = val
        elif _is_finite_number(val):
            out[key] = round(float(val), 6) if isinstance(val, float) else val
        elif isinstance(val, str) and len(val) <= 300:
            cleaned = _redact(val)
            if key == "copied_from" or vc.contains_host_path(cleaned):
                cleaned = _basename_cross_platform(cleaned)
            if len(cleaned) <= 200 and not vc.contains_host_path(cleaned):
                out[key] = cleaned
    vc.check_no_host_paths_recursive(out, "tto_metrics")
    return out


def _run_structure_comparisons(
    baseline_cif: Path,
    sample_cifs: Sequence[tuple[int, Path]],
    *,
    reference_pdb: Path | None,
    eval_cfg: Mapping[str, Any],
) -> tuple[str, dict[int, dict[str, Any]], dict[str, Any]]:
    """Run tools/structure_compare.py offline when Biopython + NumPy are installed."""
    try:
        import Bio  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        return (
            "biopython_not_installed",
            {},
            {
                "status": "biopython_not_installed",
                "note": "Install Biopython + NumPy to compute C-alpha RMSD and interface contact deltas.",
            },
        )

    rec_chain = eval_cfg.get("receptor_chain")
    part_chain = eval_cfg.get("partner_chain")
    ref_chain = eval_cfg.get("reference_chain") or rec_chain
    ref_part_chain = eval_cfg.get("reference_partner_chain") or part_chain
    ligand_ccd = eval_cfg.get("ligand_ccd")
    min_id = float(eval_cfg.get("min_identity", 0.9))
    min_cov = float(eval_cfg.get("min_coverage", 0.75))

    per_sample: dict[int, dict[str, Any]] = {}
    raw_reports: list[dict[str, Any]] = []
    any_ok = False
    for s_idx, s_cif in sample_cifs:
        entry: dict[str, Any] = {
            "sample_idx": s_idx,
            "rmsd_vs_baseline_ca": None,
            "rmsd_vs_reference_ca": None,
            "contact_delta_vs_baseline": None,
        }
        detail: dict[str, Any] = {"sample_idx": s_idx, "sample_file": s_cif.name}
        try:
            base_rep = struct_cmp.compare(
                baseline_cif,
                s_cif,
                reference_chain=rec_chain,
                candidate_chain=rec_chain,
                reference_partner_chain=part_chain,
                candidate_partner_chain=part_chain,
                min_identity=min_id,
                min_coverage=min_cov,
                ligand_ccd=ligand_ccd,
            )
            align = base_rep.get("alignment") if isinstance(base_rep.get("alignment"), dict) else {}
            rmsd_val = align.get("ca_rmsd_angstrom")
            if _is_finite_number(rmsd_val):
                entry["rmsd_vs_baseline_ca"] = round(float(rmsd_val), 4)
                any_ok = True
            partner = base_rep.get("partner") if isinstance(base_rep.get("partner"), dict) else None
            ca_contacts = (
                partner.get("ca_contacts")
                if isinstance(partner, dict) and isinstance(partner.get("ca_contacts"), dict)
                else None
            )
            if ca_contacts is not None:
                ref_c = ca_contacts.get("reference_count")
                cand_c = ca_contacts.get("candidate_count")
                if _is_strict_int(ref_c) and _is_strict_int(cand_c):
                    entry["contact_delta_vs_baseline"] = int(cand_c) - int(ref_c)
            vs_base: dict[str, Any] = {
                "ca_rmsd_angstrom": entry["rmsd_vs_baseline_ca"],
                "matched_ca_atoms": align.get("matched_ca_atoms"),
                "paired_residues": align.get("paired_residues"),
                "contact_delta": entry["contact_delta_vs_baseline"],
                "partner": partner,
            }
            if isinstance(base_rep.get("ligand"), dict):
                vs_base["ligand"] = base_rep["ligand"]
            detail["vs_baseline"] = vs_base
        except Exception as exc:
            detail["vs_baseline_error"] = _sanitize_error_paths(
                f"{type(exc).__name__}: {exc}", (baseline_cif, s_cif)
            )[:240]

        if reference_pdb is not None:
            try:
                ref_rep = struct_cmp.compare(
                    reference_pdb,
                    s_cif,
                    reference_chain=ref_chain,
                    candidate_chain=rec_chain,
                    reference_partner_chain=ref_part_chain,
                    candidate_partner_chain=part_chain,
                    min_identity=min_id,
                    min_coverage=min_cov,
                    ligand_ccd=ligand_ccd,
                )
                ref_align = ref_rep.get("alignment") if isinstance(ref_rep.get("alignment"), dict) else {}
                ref_rmsd = ref_align.get("ca_rmsd_angstrom")
                if _is_finite_number(ref_rmsd):
                    entry["rmsd_vs_reference_ca"] = round(float(ref_rmsd), 4)
                    any_ok = True
                vs_ref: dict[str, Any] = {
                    "ca_rmsd_angstrom": entry["rmsd_vs_reference_ca"],
                    "matched_ca_atoms": ref_align.get("matched_ca_atoms"),
                    "paired_residues": ref_align.get("paired_residues"),
                }
                if isinstance(ref_rep.get("partner"), dict):
                    vs_ref["partner"] = ref_rep["partner"]
                if isinstance(ref_rep.get("ligand"), dict):
                    vs_ref["ligand"] = ref_rep["ligand"]
                detail["vs_reference"] = vs_ref
            except Exception as exc:
                detail["vs_reference_error"] = _sanitize_error_paths(
                    f"{type(exc).__name__}: {exc}", (reference_pdb, s_cif)
                )[:240]

        per_sample[s_idx] = entry
        raw_reports.append(detail)

    status = "computed" if any_ok else "comparison_error"
    cmp_doc = {
        "schema_version": 1,
        "status": status,
        "baseline_file": baseline_cif.name,
        "reference_included": reference_pdb is not None,
        "samples": raw_reports,
        **vc.epistemic_stamp(),
    }
    vc.check_no_host_paths_recursive(cmp_doc, "structure_compare")
    return status, per_sample, cmp_doc


def package_talkfold_run(
    raw_source: Path,
    *,
    spec_path: Path,
    out_dir: Path,
    seed_idx: int = 0,
    reference_pdb: Path | None = None,
    colab_cu_json: Path | None = None,
    receptor_chain: str | None = None,
    partner_chain: str | None = None,
    reference_chain: str | None = None,
    reference_partner_chain: str | None = None,
    ligand_ccd: str | None = None,
    upstream_ref: str | None = None,
    data_root: Path | None = None,
) -> dict[str, Any]:
    """Package raw local/Colab TalkFold outputs into a verified talkfold-run-bundle/1."""
    if not _is_strict_int(seed_idx) or seed_idx < 0:
        raise TalkFoldError("seed_idx must be a non-negative integer")
    spec, spec_sha = load_and_validate_spec(spec_path)
    confined_out = _resolve_confined_out_dir(out_dir, data_root=data_root)
    colab_cu_audit = _load_optional_colab_cu_audit(colab_cu_json)

    eval_cfg: dict[str, Any] = dict(spec.get("evaluation") or {})
    for key, override in (
        ("receptor_chain", receptor_chain),
        ("partner_chain", partner_chain),
        ("reference_chain", reference_chain),
        ("reference_partner_chain", reference_partner_chain),
        ("ligand_ccd", ligand_ccd),
    ):
        if override is not None:
            eval_cfg[key] = override

    ref_pdb_path: Path | None = None
    if reference_pdb is not None:
        if reference_pdb.is_symlink() or not reference_pdb.is_file():
            raise TalkFoldError(f"reference PDB/CIF must be a regular non-symlink file: {reference_pdb.name}")
        ref_pdb_path = reference_pdb

    with tempfile.TemporaryDirectory(prefix="tf_extract_") as extract_tmp:
        if raw_source.is_file() and (
            raw_source.name.endswith(".tar.gz")
            or raw_source.name.endswith(".tgz")
            or raw_source.name.endswith(".tar")
        ):
            _safe_extract_tar(raw_source, Path(extract_tmp))
            raw_root = Path(extract_tmp)
        elif raw_source.is_dir() and not raw_source.is_symlink():
            raw_root = raw_source
        else:
            raise TalkFoldError(
                f"raw_source must be a regular directory or .tar/.tar.gz archive: {raw_source.name}"
            )

        raw_root_res = raw_root.resolve(strict=True)

        def _safe_search_dirs(candidates: Sequence[Path]) -> list[Path]:
            valid: list[Path] = []
            for d in candidates:
                if d.is_symlink() or not d.is_dir():
                    continue
                try:
                    d_res = d.resolve(strict=True)
                    d_res.relative_to(raw_root_res)
                except (OSError, ValueError):
                    continue
                valid.append(d)
            return valid

        seed_dir = _locate_seed_dir(raw_root, seed_idx)
        steer_dirs = _safe_search_dirs([seed_dir, seed_dir / "steer", raw_root, raw_root / "steer"])
        baseline_dirs = _safe_search_dirs(
            [seed_dir, seed_dir / "steer", seed_dir / "cache", raw_root, raw_root / "steer", raw_root / "cache"]
        )
        baseline_src = _find_first_regular(baseline_dirs, ("b0_sample_0.cif",))
        if baseline_src is None:
            raise TalkFoldError("raw TalkFold outputs missing required b0_sample_0.cif")
        conf_src = _find_first_regular(steer_dirs, ("confidence.json",))
        if conf_src is None:
            raise TalkFoldError(
                "raw TalkFold steer outputs missing required confidence.json "
                "(cache-only outputs cannot be packaged as steered runs)"
            )

        conf_doc = vc.decode_json(
            _read_regular_file_limited(conf_src, max_bytes=MAX_RECEIPT_BYTES, label="confidence.json"),
            label="confidence.json",
        )
        if not isinstance(conf_doc, dict):
            raise TalkFoldError("confidence.json must be a JSON object")
        raw_tto_conf = conf_doc.get("tto_metrics")
        if isinstance(raw_tto_conf, dict) and raw_tto_conf.get("is_baseline") is True:
            raise TalkFoldError(
                "refusing to package baseline cache confidence.json (tto_metrics.is_baseline=true) as a steered run"
            )
        if isinstance(conf_doc.get("target_id"), str) and conf_doc["target_id"] != spec["target_id"]:
            raise TalkFoldError(
                f"confidence.json target_id mismatch: {conf_doc['target_id']!r} != {spec['target_id']!r}"
            )
        # Sanitize copied_from host path inside confidence.json (written by upstream copy_baseline_noop)
        if isinstance(raw_tto_conf, dict) and isinstance(raw_tto_conf.get("copied_from"), str):
            raw_tto_conf["copied_from"] = _basename_cross_platform(raw_tto_conf["copied_from"])
        vc.check_no_host_paths_recursive(conf_doc, "confidence.json")
        _check_no_secrets_recursive(conf_doc, "confidence.json")

        raw_samples = conf_doc.get("samples")
        if not isinstance(raw_samples, list) or not raw_samples:
            raise TalkFoldError("confidence.json missing non-empty samples list")
        if len(raw_samples) > MAX_FILES_PER_BUNDLE:
            raise TalkFoldError(
                f"confidence.json declares too many samples ({len(raw_samples)} > {MAX_FILES_PER_BUNDLE})"
            )

        score_by_idx: dict[int, float] = {}
        for item in raw_samples:
            if not isinstance(item, dict) or not _is_strict_int(item.get("sample_idx")):
                raise TalkFoldError("confidence.json sample entry missing integer sample_idx")
            s_i = item["sample_idx"]
            sc = item.get("ranking_score")
            if not _is_finite_number(sc) or s_i in score_by_idx or s_i < 0:
                raise TalkFoldError(f"invalid or duplicate ranking_score for sample_idx={s_i}")
            score_by_idx[s_i] = round(float(sc), 6)

        sample_srcs: list[tuple[int, Path]] = []
        for s_i in sorted(score_by_idx):
            s_path = _find_first_regular(steer_dirs, (f"sample_{s_i}.cif",))
            if s_path is None:
                raise TalkFoldError(f"raw TalkFold outputs missing sample_{s_i}.cif")
            sample_srcs.append((s_i, s_path))

        optional_files: list[tuple[str, Path, bytes]] = []
        steer_manifest_doc: dict[str, Any] | None = None
        cache_manifest_doc: dict[str, Any] | None = None
        for fname, dirs in (
            ("edit.json", steer_dirs),
            ("decision_summary.json", steer_dirs),
            ("cache_manifest.json", baseline_dirs),
            ("steer_manifest.json", steer_dirs),
        ):
            found = _find_first_regular(dirs, (fname,))
            if found is None:
                continue
            raw_opt = _read_regular_file_limited(found, max_bytes=MAX_BUNDLE_ARTIFACT_BYTES, label=fname)
            opt_doc = vc.decode_json(raw_opt, label=fname)
            vc.check_no_host_paths_recursive(opt_doc, fname)
            _check_no_secrets_recursive(opt_doc, fname)
            if fname == "steer_manifest.json":
                if not isinstance(opt_doc, dict):
                    raise TalkFoldError("steer_manifest.json must be a JSON object")
                steer_manifest_doc = opt_doc
            elif fname == "cache_manifest.json":
                if not isinstance(opt_doc, dict):
                    raise TalkFoldError("cache_manifest.json must be a JSON object")
                cache_manifest_doc = opt_doc
            optional_files.append((fname, found, raw_opt))

        # Fail-closed cross-stage binding checks against steer_manifest.json / cache_manifest.json
        for m_name, m_doc in (("steer_manifest.json", steer_manifest_doc), ("cache_manifest.json", cache_manifest_doc)):
            if m_doc is None:
                continue
            if "target_id" in m_doc and m_doc["target_id"] != spec["target_id"]:
                raise TalkFoldError(f"{m_name} target_id mismatch: {m_doc['target_id']!r} != {spec['target_id']!r}")
            if "spec_sha256" in m_doc and m_doc["spec_sha256"] != spec_sha:
                raise TalkFoldError(f"{m_name} spec_sha256 mismatch against --spec")
            if "seed_idx" in m_doc and m_doc["seed_idx"] != seed_idx:
                raise TalkFoldError(f"{m_name} seed_idx mismatch: {m_doc['seed_idx']!r} != {seed_idx!r}")

        # Respect explicit --upstream-ref override; infer from steer_manifest (then cache_manifest) only when omitted
        if upstream_ref is not None:
            if not isinstance(upstream_ref, str) or not SAFE_REF_RE.fullmatch(upstream_ref) or ".." in upstream_ref:
                raise TalkFoldError(f"invalid --upstream-ref: {upstream_ref!r}")
            resolved_upstream_ref = upstream_ref
        else:
            resolved_upstream_ref = DEFAULT_UPSTREAM_REF
            for m_doc in (steer_manifest_doc, cache_manifest_doc):
                if isinstance(m_doc, dict):
                    cand_ref = m_doc.get("upstream_talkfold_ref")
                    if isinstance(cand_ref, str) and SAFE_REF_RE.fullmatch(cand_ref.strip()) and ".." not in cand_ref:
                        resolved_upstream_ref = cand_ref.strip()
                        break

        eff_is_noop = (
            bool(steer_manifest_doc["is_noop"])
            if isinstance(steer_manifest_doc, dict) and type(steer_manifest_doc.get("is_noop")) is bool
            else bool(conf_doc.get("is_noop", False))
        )
        eff_raw_tto = (
            steer_manifest_doc["tto_metrics"]
            if isinstance(steer_manifest_doc, dict) and isinstance(steer_manifest_doc.get("tto_metrics"), dict)
            else conf_doc.get("tto_metrics")
        )

        confined_out.parent.mkdir(parents=True, exist_ok=True)
        stage_parent = Path(tempfile.mkdtemp(prefix=f".{confined_out.name}.tmp.", dir=confined_out.parent))
        stage_dir = stage_parent / confined_out.name
        stage_dir.mkdir(parents=False, exist_ok=False)
        verified: dict[str, Any]
        try:
            # Copy core & optional regular files into flat bundle directory, recording digests once
            staged_digests: dict[str, tuple[int, str]] = {}
            staged_total_bytes = 0

            def _stage_bytes(name: str, data: bytes) -> Path:
                nonlocal staged_total_bytes
                if (
                    not SAFE_FLAT_FILENAME_RE.fullmatch(name)
                    or name == "receipt.json"
                    or not _has_allowed_bundle_extension(name)
                ):
                    raise TalkFoldError(f"invalid flat bundle filename: {name!r}")
                if len(data) > MAX_BUNDLE_ARTIFACT_BYTES:
                    raise TalkFoldError(f"artifact {name} exceeds 12 MiB cap")
                if len(staged_digests) + 1 > MAX_FILES_PER_BUNDLE:
                    raise TalkFoldError(f"bundle exceeds file count cap ({MAX_FILES_PER_BUNDLE})")
                if staged_total_bytes + len(data) > MAX_BUNDLE_TOTAL_BYTES:
                    raise TalkFoldError(f"bundle exceeds total byte cap ({MAX_BUNDLE_TOTAL_BYTES})")
                dst = stage_dir / name
                dst.write_bytes(data)
                staged_digests[name] = (len(data), _sha256_bytes(data))
                staged_total_bytes += len(data)
                return dst

            staged_baseline = _stage_bytes(
                "b0_sample_0.cif",
                _read_regular_file_limited(baseline_src, max_bytes=MAX_BUNDLE_ARTIFACT_BYTES, label="b0_sample_0.cif"),
            )
            _stage_bytes(
                "confidence.json",
                (json.dumps(conf_doc, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"),
            )
            staged_samples: list[tuple[int, Path]] = []
            for s_i, s_path in sample_srcs:
                staged_p = _stage_bytes(
                    f"sample_{s_i}.cif",
                    _read_regular_file_limited(s_path, max_bytes=MAX_BUNDLE_ARTIFACT_BYTES, label=s_path.name),
                )
                staged_samples.append((s_i, staged_p))

            for fname, _, raw_opt in optional_files:
                _stage_bytes(fname, raw_opt)

            _stage_bytes(
                "steering_spec.json",
                (json.dumps(spec, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"),
            )

            cmp_status, cmp_by_sample, cmp_doc = _run_structure_comparisons(
                staged_baseline,
                staged_samples,
                reference_pdb=ref_pdb_path,
                eval_cfg=eval_cfg,
            )
            _stage_bytes(
                "structure_compare.json",
                (json.dumps(cmp_doc, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"),
            )

            # Build structure_compare.py-compatible manifest.json covering all artifacts except manifest/receipt
            manifest_entries = [
                {"path": name, "bytes": staged_digests[name][0], "sha256": staged_digests[name][1]}
                for name in sorted(staged_digests)
            ]
            manifest_doc = {
                "schema_version": 1,
                "bundle_id": confined_out.name,
                "target_id": spec["target_id"],
                "files": manifest_entries,
                **vc.epistemic_stamp(),
            }
            _stage_bytes(
                "manifest.json",
                (json.dumps(manifest_doc, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"),
            )

            # Compute complete receipt files list covering every artifact (except receipt.json itself)
            receipt_files = [
                {"path": name, "bytes": staged_digests[name][0], "sha256": staged_digests[name][1]}
                for name in sorted(staged_digests)
            ]

            samples_summary = []
            for s_i, _ in staged_samples:
                c_info = cmp_by_sample.get(s_i, {})
                samples_summary.append({
                    "sample_idx": s_i,
                    "cif_filename": f"sample_{s_i}.cif",
                    "ranking_score": score_by_idx[s_i],
                    "rmsd_vs_baseline_ca": c_info.get("rmsd_vs_baseline_ca"),
                    "rmsd_vs_reference_ca": c_info.get("rmsd_vs_reference_ca"),
                    "contact_delta_vs_baseline": c_info.get("contact_delta_vs_baseline"),
                })

            neg_records = []
            for ctrl in spec["negative_controls"]:
                kind = ctrl["kind"]
                status_val = "pending"
                art_name: str | None = None
                if kind == "unsteered_baseline":
                    status_val = "recorded"
                    art_name = "b0_sample_0.cif"
                elif (
                    kind == "experimental_pdb_reference"
                    and ref_pdb_path is not None
                    and any(c.get("rmsd_vs_reference_ca") is not None for c in cmp_by_sample.values())
                ):
                    status_val = "recorded"
                    art_name = "structure_compare.json"
                elif kind == "reversed_or_noop_prompt" and eff_is_noop:
                    status_val = "recorded"
                    art_name = "confidence.json"
                neg_records.append({
                    "kind": kind,
                    "description": ctrl["description"],
                    "status": status_val,
                    "artifact_filename": art_name,
                })

            ab = spec["agent_backend"]
            receipt = {
                "schema_version": BUNDLE_SCHEMA_VERSION,
                "bundle_id": confined_out.name,
                "created_utc": _utc_now(),
                "target_id": spec["target_id"],
                "research_area": spec["research_area"],
                "portfolio_repo": spec["portfolio_repo"],
                "backbone": spec["backbone"],
                "execution_mode": spec["execution_mode"],
                "backend": ab["backend"],
                "api_provider": ab.get("api_provider"),
                "model": ab.get("model"),
                "upstream_talkfold_ref": resolved_upstream_ref,
                "seed_idx": seed_idx,
                "instruction": _redact(spec["instruction"])[:MAX_INSTRUCTION_CHARS],
                "is_noop": eff_is_noop,
                "spec_sha256": spec_sha,
                "colab_cu_audit": colab_cu_audit,
                "structure_compare_status": cmp_status,
                "samples": samples_summary,
                "tto_metrics": _sanitize_tto_metrics(eff_raw_tto),
                "negative_controls": neg_records,
                "files": receipt_files,
                "evidence_tier": vc.EVIDENCE_TIER,
                "confirmatory_claim_allowed": False,
                "clinical_or_cosmetic_intervention_authorized": False,
                "scientific_review": vc.SCIENTIFIC_REVIEW,
                "license": UPSTREAM_LICENSE,
                "license_review_required": True,
            }
            vc.check_no_host_paths_recursive(receipt, "receipt")
            _check_no_secrets_recursive(receipt, "receipt")
            receipt_bytes = (
                json.dumps(receipt, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
            ).encode("utf-8")
            if len(receipt_bytes) > MAX_RECEIPT_BYTES:
                raise TalkFoldError(f"receipt.json exceeds byte cap ({len(receipt_bytes)} > {MAX_RECEIPT_BYTES})")
            (stage_dir / "receipt.json").write_bytes(receipt_bytes)

            # Verify inside staging before atomic publish so failed bundles never pollute talkfold/
            verified = verify_talkfold_bundle(stage_dir)
            if not verified.get("verified"):
                raise TalkFoldError(f"packaged bundle failed pre-publish verification: {verified.get('error')}")

            os.replace(stage_dir, confined_out)
        finally:
            shutil.rmtree(stage_parent, ignore_errors=True)

    _write_provenance_receipt(
        "talkfold_package",
        {
            "bundle_id": confined_out.name,
            "target_id": spec["target_id"],
            "research_area": spec["research_area"],
            "backbone": spec["backbone"],
            "spec_sha256": spec_sha,
            "files_verified": len(receipt_files),
            "structure_compare_status": cmp_status,
        },
        output_files=(confined_out / "receipt.json", confined_out / "manifest.json"),
        data_root=data_root,
    )
    return verified


def _unverified_card(bundle_id: str, error: str) -> dict[str, Any]:
    return {
        "bundle_id": bundle_id,
        "verified": False,
        "error": _redact(error)[:300],
        "outputs": [],
        "evidence_tier": vc.EVIDENCE_TIER,
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": vc.SCIENTIFIC_REVIEW,
        "license": UPSTREAM_LICENSE,
        "license_review_required": True,
    }


def _verify_talkfold_bundle_with_digests(
    bundle_dir: Path,
    *,
    area_filter: str | None = None,
    repo_filter: str | None = None,
    capture_filename: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, tuple[int, str]], bytes | None, bytes | None]:
    """Internal fail-closed verifier returning (card_or_None, digests, raw_receipt, captured_blob).

    Streams artifact SHA-256 verification in O(1) memory, enforces file-count and
    cumulative-byte caps, skips non-matching bundles before hashing when
    ``area_filter`` or ``repo_filter`` is supplied, and optionally captures
    ``capture_filename`` in the same pass to eliminate double reads and TOCTOU.
    """
    bid = bundle_dir.name
    if not SAFE_BUNDLE_ID_RE.fullmatch(bid) or bid in {".", ".."}:
        return _unverified_card(bid, "invalid bundle directory name"), {}, None, None
    if bundle_dir.is_symlink() or not bundle_dir.is_dir():
        return _unverified_card(bid, "bundle path is missing or is a symlink"), {}, None, None
    receipt_path = bundle_dir / "receipt.json"
    if receipt_path.is_symlink() or not receipt_path.is_file():
        return _unverified_card(bid, "missing or symlinked receipt.json"), {}, None, None
    try:
        raw_receipt = _read_regular_file_limited(
            receipt_path, max_bytes=MAX_RECEIPT_BYTES, label="receipt.json"
        )
        receipt = vc.decode_json(raw_receipt, label="receipt.json")
    except (TalkFoldError, ValueError, OSError) as exc:
        return _unverified_card(bid, f"unreadable receipt.json: {exc}"), {}, None, None

    if not isinstance(receipt, dict):
        return _unverified_card(bid, "receipt.json root must be a JSON object"), {}, None, None
    try:
        vc.check_no_host_paths_recursive(receipt, "receipt")
        _check_no_secrets_recursive(receipt, "receipt")
    except (TalkFoldError, ValueError) as exc:
        return _unverified_card(bid, str(exc)), {}, None, None

    missing = sorted(REQUIRED_RECEIPT_KEYS - set(receipt.keys()))
    extra = sorted(set(receipt.keys()) - REQUIRED_RECEIPT_KEYS)
    if missing or extra:
        return _unverified_card(bid, f"receipt keys invalid (missing={missing}, extra={extra})"), {}, None, None
    if receipt["schema_version"] != BUNDLE_SCHEMA_VERSION:
        return _unverified_card(bid, f"unexpected schema_version {receipt['schema_version']!r}"), {}, None, None
    if receipt["bundle_id"] != bid:
        return _unverified_card(bid, "receipt bundle_id does not match folder name"), {}, None, None
    if receipt["backbone"] not in ALLOWED_BACKBONES:
        return _unverified_card(bid, f"invalid backbone {receipt['backbone']!r}"), {}, None, None
    if receipt["execution_mode"] not in ALLOWED_EXECUTION_MODES:
        return _unverified_card(bid, f"invalid execution_mode {receipt['execution_mode']!r}"), {}, None, None
    if receipt["backend"] not in ALLOWED_AGENT_BACKENDS:
        return _unverified_card(bid, f"forbidden or invalid backend {receipt['backend']!r}"), {}, None, None
    if receipt["api_provider"] is not None and receipt["api_provider"] not in ALLOWED_API_PROVIDERS:
        return _unverified_card(bid, f"forbidden or invalid api_provider {receipt['api_provider']!r}"), {}, None, None
    model_err = _validate_model_name(receipt["model"], field="receipt.model")
    if model_err:
        return _unverified_card(bid, model_err), {}, None, None
    if not _is_strict_int(receipt["seed_idx"]) or receipt["seed_idx"] < 0:
        return _unverified_card(bid, "invalid seed_idx"), {}, None, None
    if type(receipt["is_noop"]) is not bool:
        return _unverified_card(bid, "is_noop must be boolean"), {}, None, None
    if not isinstance(receipt["spec_sha256"], str) or not SHA256_RE.fullmatch(receipt["spec_sha256"]):
        return _unverified_card(bid, "invalid spec_sha256"), {}, None, None
    if (
        receipt["evidence_tier"] != vc.EVIDENCE_TIER
        or receipt["confirmatory_claim_allowed"] is not False
        or receipt["clinical_or_cosmetic_intervention_authorized"] is not False
        or receipt["scientific_review"] != vc.SCIENTIFIC_REVIEW
        or receipt["license"] != UPSTREAM_LICENSE
        or receipt["license_review_required"] is not True
    ):
        return _unverified_card(bid, "receipt epistemic or license boundary invariants failed"), {}, None, None

    # Early filter check before hashing multi-MiB artifacts on filtered list requests
    if area_filter and str(receipt.get("research_area", "")).lower() != area_filter:
        return None, {}, None, None
    if repo_filter and str(receipt.get("portfolio_repo", "")).lower() != repo_filter:
        return None, {}, None, None

    # Validate files list and stream-hash every file on disk (no symlinks, no extra unlisted files)
    files_list = receipt["files"]
    if not isinstance(files_list, list) or not files_list:
        return _unverified_card(bid, "receipt.files must be a non-empty list"), {}, None, None
    if len(files_list) > MAX_FILES_PER_BUNDLE:
        return _unverified_card(bid, f"receipt.files exceeds file cap ({MAX_FILES_PER_BUNDLE})"), {}, None, None

    try:
        bundle_resolved = bundle_dir.resolve(strict=True)
    except OSError:
        return _unverified_card(bid, "bundle directory vanished during verification"), {}, None, None

    declared_names: set[str] = set()
    verified_digests: dict[str, tuple[int, str]] = {}
    captured_blob: bytes | None = None
    total_bundle_bytes = 0
    for entry in files_list:
        if not isinstance(entry, dict):
            return _unverified_card(bid, "receipt.files entry must be an object"), {}, None, None
        fname = entry.get("path")
        fbytes = entry.get("bytes")
        fsha = entry.get("sha256")
        if (
            not isinstance(fname, str)
            or not SAFE_FLAT_FILENAME_RE.fullmatch(fname)
            or not _has_allowed_bundle_extension(fname)
            or fname in {".", "..", "receipt.json"}
            or fname in declared_names
        ):
            return _unverified_card(bid, f"invalid, disallowed, or duplicate file path {fname!r}"), {}, None, None
        if not _is_strict_int(fbytes) or fbytes < 0 or fbytes > MAX_BUNDLE_ARTIFACT_BYTES:
            return _unverified_card(bid, f"invalid declared byte count for {fname}"), {}, None, None
        total_bundle_bytes += fbytes
        if total_bundle_bytes > MAX_BUNDLE_TOTAL_BYTES:
            return _unverified_card(bid, f"bundle exceeds total byte cap ({MAX_BUNDLE_TOTAL_BYTES} B)"), {}, None, None
        if not isinstance(fsha, str) or not SHA256_RE.fullmatch(fsha):
            return _unverified_card(bid, f"invalid SHA-256 digest for {fname}"), {}, None, None
        fpath = bundle_dir / fname
        if fpath.is_symlink() or not fpath.is_file():
            return _unverified_card(bid, f"missing or symlinked artifact {fname}"), {}, None, None
        try:
            if fpath.resolve(strict=True).parent != bundle_resolved:
                return _unverified_card(bid, f"artifact escapes bundle directory: {fname}"), {}, None, None
        except OSError:
            return _unverified_card(bid, f"artifact vanished during verification: {fname}"), {}, None, None
        want_capture = capture_filename is not None and fname == capture_filename
        try:
            actual_bytes, actual_sha, blob = _hash_regular_file_limited(
                fpath,
                max_bytes=MAX_BUNDLE_ARTIFACT_BYTES,
                label=fname,
                capture_bytes=want_capture,
            )
        except (TalkFoldError, OSError) as exc:
            return _unverified_card(bid, str(exc)), {}, None, None
        if actual_bytes != fbytes:
            return _unverified_card(bid, f"byte count mismatch for {fname}"), {}, None, None
        if actual_sha != fsha:
            return _unverified_card(bid, f"SHA-256 mismatch for {fname}"), {}, None, None
        declared_names.add(fname)
        verified_digests[fname] = (fbytes, fsha)
        if want_capture:
            captured_blob = blob

    # Reject any unexpected extra files, subdirectories, or symlinks inside the bundle directory
    try:
        actual_entries = list(bundle_dir.iterdir())
    except OSError:
        return _unverified_card(bid, "bundle directory is not readable"), {}, None, None
    expected_entries = declared_names | {"receipt.json"}
    for child in actual_entries:
        if child.is_symlink() or not child.is_file() or child.name not in expected_entries:
            return _unverified_card(bid, f"unexpected or non-regular entry in bundle: {child.name}"), {}, None, None

    # Validate samples & negative_controls structural types
    samples = receipt["samples"]
    if not isinstance(samples, list) or not samples:
        return _unverified_card(bid, "receipt.samples must be a non-empty list"), {}, None, None
    for s in samples:
        if not isinstance(s, dict):
            return _unverified_card(bid, "receipt.samples item must be an object"), {}, None, None
        if s.get("cif_filename") not in declared_names:
            return _unverified_card(bid, f"sample cif_filename not verified: {s.get('cif_filename')!r}"), {}, None, None
        if not _is_finite_number(s.get("ranking_score")):
            return _unverified_card(bid, "sample ranking_score must be finite"), {}, None, None
        for opt_num in ("rmsd_vs_baseline_ca", "rmsd_vs_reference_ca"):
            if s.get(opt_num) is not None and not _is_finite_number(s[opt_num]):
                return _unverified_card(bid, f"sample {opt_num} must be null or finite"), {}, None, None
        if s.get("contact_delta_vs_baseline") is not None and not _is_strict_int(s["contact_delta_vs_baseline"]):
            return _unverified_card(bid, "sample contact_delta_vs_baseline must be null or integer"), {}, None, None

    neg_ctrls = receipt["negative_controls"]
    if not isinstance(neg_ctrls, list) or not neg_ctrls:
        return _unverified_card(bid, "receipt.negative_controls must be a non-empty list"), {}, None, None
    for ctrl in neg_ctrls:
        if (
            not isinstance(ctrl, dict)
            or ctrl.get("kind") not in ALLOWED_NEGATIVE_CONTROL_KINDS
            or ctrl.get("status") not in ALLOWED_CONTROL_STATUSES
            or not _is_nonempty_str(ctrl.get("description"))
        ):
            return _unverified_card(bid, "invalid negative_controls entry in receipt"), {}, None, None
        art = ctrl.get("artifact_filename")
        if art is not None and art not in declared_names:
            return _unverified_card(bid, f"negative control artifact not verified: {art!r}"), {}, None, None

    card = {
        "bundle_id": bid,
        "verified": True,
        "created_utc": receipt["created_utc"],
        "target_id": receipt["target_id"],
        "research_area": receipt["research_area"],
        "portfolio_repo": receipt["portfolio_repo"],
        "backbone": receipt["backbone"],
        "execution_mode": receipt["execution_mode"],
        "backend": receipt["backend"],
        "api_provider": receipt["api_provider"],
        "model": receipt["model"],
        "upstream_talkfold_ref": receipt["upstream_talkfold_ref"],
        "seed_idx": receipt["seed_idx"],
        "instruction": receipt["instruction"],
        "is_noop": receipt["is_noop"],
        "spec_sha256": receipt["spec_sha256"],
        "colab_cu_audit": receipt["colab_cu_audit"],
        "structure_compare_status": receipt["structure_compare_status"],
        "samples": samples,
        "tto_metrics": receipt["tto_metrics"],
        "negative_controls": neg_ctrls,
        "files_verified": len(declared_names),
        "outputs": sorted(declared_names | {"receipt.json"}),
        "evidence_tier": receipt["evidence_tier"],
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": receipt["scientific_review"],
        "license": receipt["license"],
        "license_review_required": True,
    }
    return card, verified_digests, raw_receipt, captured_blob


def verify_talkfold_bundle(bundle_dir: Path) -> dict[str, Any]:
    """Fail-closed SHA-256 and schema verification for one talkfold-run-bundle/1 directory."""
    card, _, _, _ = _verify_talkfold_bundle_with_digests(bundle_dir)
    assert card is not None
    return card


def list_talkfold_runs(
    root: Path | None = None,
    *,
    area: str | None = None,
    repo: str | None = None,
) -> dict[str, Any]:
    """Read-only ResearchDesk payload scanning capped TalkFold run bundles."""
    scan_root = Path(root) if root is not None else (
        Path(os.environ.get("REGEN_TALKFOLD_ROOT"))
        if os.environ.get("REGEN_TALKFOLD_ROOT")
        else (Path(os.environ.get("REGEN_DATA", str(ROOT / "data"))) / "structures" / "talkfold")
    )
    area_q = area.strip().lower() if isinstance(area, str) and area.strip() else None
    repo_q = repo.strip().lower() if isinstance(repo, str) and repo.strip() else None
    if repo_q:
        repo_q = fmodels.REPO_ALIASES.get(repo_q, repo_q)
    base_payload: dict[str, Any] = {
        "schema_version": "talkfold-desk-runs/1",
        "read_only": True,
        "remote_execution_via_desk_allowed": False,
        "remote_execution_via_mcp_allowed": False,
        "epistemic_boundary": (
            "in_silico_or_synthetic_only — TalkFold steered conformations are exploratory "
            "computational hypotheses only. Receipt SHA-256 verification confirms file integrity, "
            "not biological efficacy, affinity, or clinical authorization."
        ),
        "evidence_tier_ceiling": vc.EVIDENCE_TIER,
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": vc.SCIENTIFIC_REVIEW,
        "license": UPSTREAM_LICENSE,
        "license_review_required": True,
        "filters": {"area": area_q, "repo": repo_q},
    }
    if scan_root.is_symlink() or not scan_root.is_dir():
        return {
            **base_payload,
            "available": False,
            "total_count": 0,
            "verified_count": 0,
            "bundles": [],
            "message": (
                "No packaged TalkFold runs found under data/structures/talkfold/ yet. "
                "Use regen talkfold plan and regen talkfold package to create a verified bundle."
            ),
        }

    cards: list[dict[str, Any]] = []
    try:
        entries = sorted(
            (
                p
                for p in scan_root.iterdir()
                if not p.name.startswith(".") and p.is_dir() and not p.is_symlink()
            ),
            key=lambda p: p.name,
            reverse=True,
        )[:MAX_BUNDLES_SCANNED]
    except OSError:
        return {
            **base_payload,
            "available": False,
            "total_count": 0,
            "verified_count": 0,
            "bundles": [],
            "message": "The local TalkFold bundle directory is not readable.",
        }

    cumulative_scan_bytes = 0
    scan_truncated = False
    for path in entries:
        if cumulative_scan_bytes >= MAX_SCAN_TOTAL_BYTES:
            scan_truncated = True
            break
        card, digests, _, _ = _verify_talkfold_bundle_with_digests(
            path,
            area_filter=area_q,
            repo_filter=repo_q,
        )
        cumulative_scan_bytes += sum(b for b, _ in digests.values())
        if card is None:
            continue
        if (area_q or repo_q) and not card.get("verified"):
            continue
        cards.append(card)

    verified_count = sum(1 for c in cards if c.get("verified") is True)
    msg = "Receipt SHA-256 hashes verify file integrity; they do not establish biological validity."
    if scan_truncated:
        msg += f" Scan paused after {MAX_SCAN_TOTAL_BYTES // (1024 * 1024)} MiB cumulative hash budget."
    return {
        **base_payload,
        "available": True,
        "total_count": len(cards),
        "verified_count": verified_count,
        "scan_truncated": scan_truncated,
        "bundles": cards,
        "message": msg,
    }


def read_talkfold_artifact(
    root: Path,
    bundle_id: str,
    filename: str,
) -> tuple[bytes, str]:
    """Fail-closed single-pass TOCTOU-free read of a single artifact inside a verified TalkFold bundle."""
    if (
        not isinstance(bundle_id, str)
        or bundle_id in {".", ".."}
        or not SAFE_BUNDLE_ID_RE.fullmatch(bundle_id)
        or not isinstance(filename, str)
        or filename in {".", ".."}
        or not SAFE_FLAT_FILENAME_RE.fullmatch(filename)
        or not _has_allowed_bundle_extension(filename)
    ):
        raise FileNotFoundError("invalid bundle_id or filename")
    root_p = Path(root)
    if root_p.is_symlink() or not root_p.is_dir():
        raise FileNotFoundError("talkfold root unavailable")
    bundle = root_p / bundle_id
    if bundle.is_symlink() or not bundle.is_dir():
        raise FileNotFoundError("talkfold bundle not found")
    try:
        if bundle.resolve(strict=True).parent != root_p.resolve(strict=True):
            raise FileNotFoundError("talkfold bundle escapes root")
    except OSError as exc:
        raise FileNotFoundError("talkfold bundle unavailable") from exc
    capture = None if filename == "receipt.json" else filename
    card, _, raw_receipt, captured_blob = _verify_talkfold_bundle_with_digests(
        bundle, capture_filename=capture
    )
    if card is None or not card.get("verified") or filename not in card.get("outputs", []):
        raise FileNotFoundError("talkfold artifact not verified")
    if filename == "receipt.json":
        if raw_receipt is None:
            raise FileNotFoundError("talkfold receipt unavailable")
        return raw_receipt, "application/json; charset=utf-8"
    if captured_blob is None:
        raise FileNotFoundError("talkfold artifact unavailable")
    suffix = Path(filename).suffix.lower()
    if suffix == ".json":
        ctype = "application/json; charset=utf-8"
    elif suffix in {".cif", ".mmcif", ".pdb", ".txt", ".log", ".md"}:
        ctype = "text/plain; charset=utf-8"
    else:
        ctype = "application/octet-stream"
    return captured_blob, ctype


# ---------- 6. CLI Entrypoint (regen talkfold ...) ----------


def _emit_json(obj: Any) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))


def _cmd_status(args: argparse.Namespace) -> int:
    report = env_and_runtime_status(
        talkfold_python=Path(args.talkfold_python) if args.talkfold_python else None,
        probe_bwrap=not args.no_bwrap_probe,
    )
    if args.json:
        _emit_json(report)
        return 0
    print("# regen talkfold status (presence-only os.environ; never reads .env)")
    print(f"# license: {report['license']} (review required; non-Anthropic backends only)")
    for k, info in report["env_vars"].items():
        state = "configured (not verified)" if info["configured"] else "not set"
        print(f"- {k}: {state}")
    print(f"- talkfold CLI/pkg: {'installed' if report['talkfold_local'].get('installed') else 'not installed'} ({report['talkfold_local'].get('detail', report['talkfold_local'].get('version', 'ok'))})")
    print(f"- bwrap namespaces: {report['bwrap'].get('namespaces_supported')} ({report['bwrap'].get('detail')})")
    print(f"- recommended workflow: {report['recommended_workflow']} / {report['recommended_agent_mode']}")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        spec, sha = load_and_validate_spec(Path(args.spec))
    except (TalkFoldError, ValueError, OSError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 2
    summary = {
        "status": "valid",
        "schema_version": REQUEST_SCHEMA_VERSION,
        "target_id": spec["target_id"],
        "research_area": spec["research_area"],
        "portfolio_repo": spec["portfolio_repo"],
        "backbone": spec["backbone"],
        "execution_mode": spec["execution_mode"],
        "use_msa_server": spec.get("use_msa_server", False),
        "backend": spec["agent_backend"]["backend"],
        "api_provider": spec["agent_backend"].get("api_provider"),
        "chain_count": len(spec["chains"]),
        "negative_control_count": len(spec["negative_controls"]),
        "canonical_sha256": sha,
        "license": UPSTREAM_LICENSE,
        "license_review_required": True,
        **vc.epistemic_stamp(),
    }
    if args.json:
        _emit_json(summary)
    else:
        print(
            f"VALID: {spec['target_id']} ({spec['backbone']}, area={spec['research_area']}, "
            f"backend={spec['agent_backend']['backend']}, sha256={sha[:12]})"
        )
    return 0


def _cmd_plan(args: argparse.Namespace) -> int:
    try:
        plan = build_colab_mcp_plan(
            Path(args.spec),
            gpu=args.gpu,
            session=args.session,
            out_dir=args.out_dir,
            use_msa_server=True if args.use_msa_server else None,
        )
    except (TalkFoldError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        _emit_json(plan)
        return 0
    print(f"# TalkFold Colab MCP Split Plan: {plan['target_id']} ({plan['backbone']} on {plan['gpu']})")
    print(
        f"# Session: {plan['session']} | License: {plan['license']} | "
        f"LLM keys uploaded to Colab: False | Ceiling: {plan['evidence_tier']}"
    )
    for st in plan["steps"]:
        print(f"{st['step']}. [{st['phase']}] {st['tool']}: {st['description']}")
        if "command" in st:
            print(f"   cmd: {st['command']}")
        elif "uploads" in st:
            for up in st["uploads"]:
                print(f"   upload: {up['local_path']} -> {up['remote_path']}")
        elif isinstance(st.get("arguments"), dict):
            arg_preview = {k: v for k, v in st["arguments"].items() if k != "code"}
            if arg_preview:
                print(f"   args: {json.dumps(arg_preview, sort_keys=True)}")
    print("# Tip: pass --json for complete machine-readable Colab MCP tool arguments and Python exec blocks.")
    return 0


def _cmd_run_local(args: argparse.Namespace) -> int:
    try:
        result = run_local(
            Path(args.spec),
            out_dir=Path(args.out),
            stage=args.stage,
            talkfold_python=Path(args.talkfold_python) if args.talkfold_python else None,
            cache_dir=Path(args.cache_dir) if args.cache_dir else None,
            timeout_s=args.timeout_s,
        )
    except (TalkFoldError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _emit_json(result)
    return 0


def _cmd_package(args: argparse.Namespace) -> int:
    try:
        result = package_talkfold_run(
            Path(args.raw_source),
            spec_path=Path(args.spec),
            out_dir=Path(args.out),
            seed_idx=args.seed_idx,
            reference_pdb=Path(args.reference_pdb) if args.reference_pdb else None,
            colab_cu_json=Path(args.colab_cu_json) if args.colab_cu_json else None,
            receptor_chain=args.receptor_chain,
            partner_chain=args.partner_chain,
            reference_chain=args.reference_chain,
            reference_partner_chain=args.reference_partner_chain,
            ligand_ccd=args.ligand_ccd,
            upstream_ref=args.upstream_ref,
        )
    except (TalkFoldError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _emit_json(result)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    result = verify_talkfold_bundle(Path(args.bundle_dir))
    if args.json:
        _emit_json(result)
    else:
        if result.get("verified"):
            print(
                f"VERIFIED: {result['bundle_id']} (target={result['target_id']}, "
                f"backbone={result['backbone']}, files={result['files_verified']}, "
                f"samples={len(result['samples'])})"
            )
        else:
            print(f"UNVERIFIED: {result['bundle_id']}: {result.get('error')}", file=sys.stderr)
    return 0 if result.get("verified") else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regen talkfold",
        description=(
            "Validate TalkFold steering specs, plan secret-safe Colab MCP GPU runs, "
            "run opt-in local jobs, and package/verify ResearchDesk bundles "
            "(in_silico_or_synthetic_only; LicenseRef-MITNC-1.0 non-Anthropic backends only)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_st = sub.add_parser("status", help="Check presence-only env vars, talkfold CLI, and bwrap namespaces.")
    p_st.add_argument("--talkfold-python", default=None, help="Optional path to external TalkFold venv python binary.")
    p_st.add_argument("--no-bwrap-probe", action="store_true", help="Skip live bwrap user-namespace probe.")
    p_st.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    p_st.set_defaults(func=_cmd_status)

    p_val = sub.add_parser("validate", help="Validate one talkfold-steering-request/1 JSON file offline.")
    p_val.add_argument("spec", help="Path to talkfold-steering-request/1 JSON file.")
    p_val.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    p_val.set_defaults(func=_cmd_validate)

    p_plan = sub.add_parser("plan", help="Emit a secret-safe Colab MCP split-stage runbook offline.")
    p_plan.add_argument("spec", help="Path to talkfold-steering-request/1 JSON file.")
    p_plan.add_argument("--gpu", default="L4", choices=list(ALLOWED_COLAB_GPUS), help="Colab GPU type (default: L4).")
    p_plan.add_argument("--session", default=None, help="Named Colab session ID (default: regen-tf-<slug>).")
    p_plan.add_argument(
        "--out-dir",
        default=None,
        help="Target packaged ResearchDesk bundle path under data/structures/talkfold/<run-id>.",
    )
    p_plan.add_argument("--use-msa-server", action="store_true", help="Enable opt-in ColabFold MSA fetch during cache.")
    p_plan.add_argument("--json", action="store_true", help="Emit machine-readable JSON runbook with exec code blocks.")
    p_plan.set_defaults(func=_cmd_plan)

    p_run = sub.add_parser(
        "run-local",
        help=(
            "Opt-in local wrapper invoking external talkfold CLI into $REGEN_DATA/structures/talkfold_work/<run-id>. "
            "Follow with `regen talkfold package` to publish a verified bundle for ResearchDesk."
        ),
    )
    p_run.add_argument("spec", help="Path to talkfold-steering-request/1 JSON file.")
    p_run.add_argument(
        "--out",
        required=True,
        help="Working directory under $REGEN_DATA/structures/talkfold_work/<run-id> (existing required for agent/steer).",
    )
    p_run.add_argument(
        "--stage",
        default="all",
        choices=list(ALLOWED_LOCAL_STAGES),
        help="TalkFold stage to run locally: all, cache, agent, or steer (default: all).",
    )
    p_run.add_argument("--talkfold-python", default=None, help="External TalkFold venv python executable.")
    p_run.add_argument("--cache-dir", default=None, help="Local Boltz-2 cache directory override.")
    p_run.add_argument("--timeout-s", type=int, default=1800, help="Subprocess wall timeout in seconds (10..14400).")
    p_run.set_defaults(func=_cmd_run_local)

    p_pkg = sub.add_parser("package", help="Package raw TalkFold outputs into a verified ResearchDesk bundle.")
    p_pkg.add_argument("raw_source", help="Directory or .tar.gz archive with b0_sample_0.cif, sample_*.cif, confidence.json.")
    p_pkg.add_argument("--spec", required=True, help="Validated talkfold-steering-request/1 JSON file.")
    p_pkg.add_argument("--out", required=True, help="New output directory under data/structures/talkfold/<run-id>.")
    p_pkg.add_argument("--seed-idx", type=int, default=0, help="Zero-based seed index to package (default: 0).")
    p_pkg.add_argument("--reference-pdb", default=None, help="Optional experimental PDB/mmCIF reference for RMSD check.")
    p_pkg.add_argument(
        "--colab-cu-json",
        default=None,
        help=(
            "Optional flat JSON audit file with keys: session_name, gpu, start_balance_cu, "
            "end_balance_cu, cu_delta, sessions_clear_after, elapsed_wall_seconds."
        ),
    )
    p_pkg.add_argument("--receptor-chain", default=None, help="Override evaluation receptor chain ID.")
    p_pkg.add_argument("--partner-chain", default=None, help="Override evaluation partner chain ID.")
    p_pkg.add_argument("--reference-chain", default=None, help="Override reference PDB receptor chain ID.")
    p_pkg.add_argument("--reference-partner-chain", default=None, help="Override reference PDB partner chain ID.")
    p_pkg.add_argument("--ligand-ccd", default=None, help="Optional ligand CCD 3-letter code for ligand RMSD.")
    p_pkg.add_argument("--upstream-ref", default=None, help="Explicit upstream holymollyhao/talkfold ref/SHA override.")
    p_pkg.set_defaults(func=_cmd_package)

    p_ver = sub.add_parser("verify", help="Verify SHA-256 hashes and schema of a packaged TalkFold bundle.")
    p_ver.add_argument("bundle_dir", help="Packaged bundle directory under data/structures/talkfold/<bundle-id>.")
    p_ver.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    p_ver.set_defaults(func=_cmd_verify)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
