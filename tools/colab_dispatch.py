#!/usr/bin/env python3
"""Opt-in, pure-stdlib, receipt-generating Google Colab ADC dispatch wrapper.

Strictly manual CLI utility: NEVER exposed via tools/regen_mcp.py or
ResearchDesk. Uses the workspace's headless ``colab --auth adc`` CLI with
``COLAB_CLI_PUBLIC_API=0``, enforcing:

- Single-active-GPU preflight (fails closed if any other session or assignment
  is active, or if compute balance is depleted).
- Explicit local upload allowlist plus .env/credential/symlink/traversal
  denylist and magic-byte-aware streaming secret scanning (including zip, tar,
  and single-stream gzip/bz2/xz payloads).
- Named session lifecycle (new -> probe -> upload -> exec --timeout 0 ->
  download -> stop -s <session> -> postflight) with automatic stop retries,
  SIGTERM/SIGINT handling, and hard prohibition on ``stop --all``.
- Local wall-clock batch cap (<= 45 min), fail-closed CU balance parsing and
  postflight budget gate, and standard ``$REGEN_DATA/provenance/`` pointer
  receipt on live runs.
- Redacted JSON receipts and ``structure_compare.py``-compatible list-shaped
  ``manifest.json`` verification/generation.

Remote scripts may print ``__COLAB_RUNTIME_OBSERVED__=<json>`` on stdout to
enrich ``runtime_observed`` (finite JSON only; strings are redacted/bounded).

All outputs produced via Colab remain strictly bounded at
``evidence_tier_ceiling = "in_silico_or_synthetic_only"`` and
``scientific_review = "not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
import bz2
from collections import deque
from contextlib import contextmanager
import gzip
import hashlib
import json
import lzma
import math
import os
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
import uuid
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, BinaryIO, Callable, Sequence

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
import structure_compare as _structure_compare  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ALLOWED_UPLOAD_DIRS = ("studies", "examples", "notebooks", "tools", "data")

SCHEMA_ID = "regen-workbench/colab-dispatch/1"
SCHEMA_VERSION = 1
MAX_BATCH_TIMEOUT_MINUTES = 45.0
DEFAULT_MAX_CU_BUDGET = 80.0
DEFAULT_STOP_RETRY_BACKOFF_SECONDS: tuple[float, ...] = (1.0, 2.0)
MAX_TEARDOWN_SECONDS = 300.0
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_SCAN_BYTES = 50 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 10_000
MAX_MANIFEST_BYTES = int(_structure_compare.MAX_MANIFEST_BYTES)  # SECRETS-GUARD-IGNORE
MAX_MANIFEST_ENTRY_BYTES = int(_structure_compare.MAX_STRUCTURE_BYTES)  # SECRETS-GUARD-IGNORE
MAX_TRANSCRIPT_CHARS = 8000
MAX_STREAM_CAPTURE_BYTES = 256 * 1024
MAX_RUNTIME_PROBE_BYTES = 32 * 1024
MAX_MARKER_LINES = 16
MAX_SESSIONS_RAW_LINES = 50
MAX_SESSIONS_LINE_CHARS = 240
SCAN_CHUNK_BYTES = 1 << 20
SCAN_OVERLAP_CHARS = 512
NUL_TRANSITION_CARRY_BYTES = SCAN_OVERLAP_CHARS * 2
SUPPORTED_GPUS = ("T4", "L4", "G4", "A100", "H100", "CPU")
HIGH_MEM_IGNORED_GPUS = frozenset({"L4"})

ARCHIVE_SUFFIXES = (
    ".zip",
    ".tar",
    ".tar.gz",
    ".tgz",
    ".tar.bz2",
    ".tbz",
    ".tbz2",
    ".tar.xz",
    ".txz",
    ".gz",
    ".bz2",
    ".xz",
    ".lzma",
    ".npz",
    ".whl",
    ".jar",
    ".pt",
    ".ckpt",
    ".7z",
    ".zst",
    ".rar",
)

SESSION_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}\Z")
REMOTE_PATH_RE = re.compile(r"^/content(?:/[A-Za-z0-9._+-]+)+\Z")
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

# Minimal environment allowlist forwarded to the local ``colab --auth adc`` subprocess.
# Local ADC discovery and TLS/Windows runtime settings are preserved (never sent to the VM);
# vendor API keys (NVIDIA/JapanFold/OMTX/Modal/NGC/HF/GitHub/etc.) are NEVER forwarded.
SAFE_SUBPROCESS_ENV_KEYS = (
    "PATH",
    "PATHEXT",
    "HOME",
    "USER",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "COMSPEC",
    "TEMP",
    "TMP",
    "TMPDIR",
    "APPDATA",
    "LOCALAPPDATA",
    "LANG",
    "LC_ALL",
    "XDG_CONFIG_HOME",
    "XDG_CACHE_HOME",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "CLOUDSDK_CONFIG",
    "SSL_CERT_FILE",
    "REQUESTS_CA_BUNDLE",
    "COLAB_CLI_REQUEST_TIMEOUT",
    "COLAB_CLI_ASSIGN_RETRIES",
    "COLAB_CLI_RETRY_BACKOFF",
)

FORBIDDEN_FILENAMES = frozenset({
    ".env",
    ".netrc",
    ".mcp.json",
    "credentials.json",
    "application_default_credentials.json",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
})
FORBIDDEN_SUFFIXES = frozenset({
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".kdbx",
    ".env",
})
FORBIDDEN_NAME_PATTERNS = (
    re.compile(r"^\.env(?:\..+)?$", re.I),
    re.compile(r"^service[-_]?account.*\.json$", re.I),
    re.compile(
        r"(?:^|[-_.])(?:secrets?|credentials?|apikeys?|api[_-]?keys?|private[_-]?keys?|tokens?)(?:$|[-_.])",
        re.I,
    ),
)

# Co-located secret rules with exact lowercased literal substring cues.
# Each rule runs on a chunk ONLY if at least one of its required cues appears in
# the lowercased chunk, keeping large mmCIF/JSON uploads fast without risking drift.
_SECRET_CONTENT_RULES: tuple[tuple[str, re.Pattern[str], tuple[str, ...]], ...] = (
    (
        "PEM private key",
        re.compile(r"-----BEGIN (?:ENCRYPTED |RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
        ("private key-----",),
    ),
    (
        "Google OAuth2 access token",
        re.compile(r"\bya29\.[0-9A-Za-z\-_.]{20,}"),
        ("ya29.",),
    ),
    (
        "Google OAuth2 refresh token",
        re.compile(r"\b1//[0-9A-Za-z\-_]{20,}"),
        ("1//",),
    ),
    (
        "Google API key",
        re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"),
        ("aiza",),
    ),
    (
        "Google OAuth client secret",
        re.compile(r"\bGOCSPX-[0-9A-Za-z\-_]{20,}"),
        ("gocspx-",),
    ),
    (
        "Bearer token",
        re.compile(r"(?i)\bAuthorization\s*:\s*Bearer\s+[A-Za-z0-9\-_.~+/]{20,}=*"),
        ("bearer",),
    ),
    (
        "JWT token",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        ("eyj",),
    ),
    (
        "NVIDIA key",
        re.compile(r"\bnvapi-[A-Za-z0-9\-_]{20,}"),
        ("nvapi-",),
    ),
    (
        "JapanFold key",
        re.compile(r"\bjf_(?:live|test)_[A-Za-z0-9]{16,}"),
        ("jf_live_", "jf_test_"),
    ),
    (
        "OMTX key",
        re.compile(r"\bomtx_[A-Za-z0-9\-_]{16,}"),
        ("omtx_",),
    ),
    (
        "Modal token",
        re.compile(r"\b(?:a[ks])-[A-Za-z0-9]{20,}"),
        ("ak-", "as-"),
    ),
    (
        "GitHub token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
        ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_"),
    ),
    (
        "AWS key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        ("akia",),
    ),
    (
        "OpenAI/Anthropic key",
        re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{24,}|sk-ant-[A-Za-z0-9_\-]{24,})"),
        ("sk-",),
    ),
    (
        "HuggingFace token",
        re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
        ("hf_",),
    ),
    (
        "S2 key",
        re.compile(r"\bs2k-[A-Za-z0-9]{20,}"),
        ("s2k-",),
    ),
    (
        "Jina key",
        re.compile(r"\bjina_[A-Za-z0-9]{20,}"),
        ("jina_",),
    ),
    (
        "Firecrawl key",
        re.compile(r"\bfc-[0-9a-f]{16,}"),
        ("fc-",),
    ),
    (
        "Brave key",
        re.compile(r"\bBSA[A-Za-z0-9_\-]{20,}"),
        ("bsa",),
    ),
    (
        "NCBI key",
        re.compile(r"(?i)ncbi[^\n]{0,24}[0-9a-f]{32,36}"),
        ("ncbi",),
    ),
    (
        "ORCID secret",
        re.compile(r"(?i)orcid[^\n]{0,24}[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"),
        ("orcid",),
    ),
    (
        "Credential URI",
        re.compile(r"postgres(?:ql)?(?:\+[a-z]+)?://[^:\s/]+:[^@\s]{3,}@", re.I),
        ("postgres",),
    ),
    (
        "Credential assignment",
        re.compile(
            r"(?i)(?<![A-Za-z0-9])(?:api[_-]?key|secret|token|passw(?:or)?d)\b"
            r"[\"']?\s*[:=]\s*[\"']?"
            r"(?!your|example|xxx|changeme|<|\$|\{|dummy|fake|placeholder)[A-Za-z0-9_\-/+=.]{24,}"
        ),
        ("api_key", "api-key", "apikey", "secret", "token", "passwd", "password"),
    ),
)

SECRET_CONTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, pattern) for label, pattern, _ in _SECRET_CONTENT_RULES
)


def _chunk_may_contain_secret(text: str) -> bool:
    low = text.lower()
    for _, pattern, cues in _SECRET_CONTENT_RULES:
        if any(cue in low for cue in cues) and pattern.search(text) is not None:
            return True
    return False

EPISTEMIC_BOUNDARIES: dict[str, Any] = {
    "evidence_tier_ceiling": "in_silico_or_synthetic_only",
    "confirmatory_claim_allowed": False,
    "clinical_or_cosmetic_intervention_authorized": False,
    "scientific_review": "not_established_by_this_tool",
    "framing": (
        "Personal hobby and learning research workbench developed with AI assistance; "
        "Colab compute outputs are in-silico hypotheses only and never establish "
        "binding affinity, efficacy, safety, or biological confirmation."
    ),
}

RUNTIME_PROBE_CODE = (
    "import json, os, platform, re, shutil, subprocess\n"
    "def _cmd(args):\n"
    "    try:\n"
    "        cp = subprocess.run(args, capture_output=True, text=True, timeout=15)\n"
    "        return cp.stdout.strip() if cp.returncode == 0 else ''\n"
    "    except Exception:\n"
    "        return ''\n"
    "info = {\n"
    "    'python_version': platform.python_version(),\n"
    "    'platform': platform.platform(),\n"
    "    'nvidia_smi': _cmd(['nvidia-smi', '--query-gpu=name,memory.total,driver_version', '--format=csv,noheader']),\n"
    "    'ram_gib': round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30, 1) if hasattr(os, 'sysconf') else None,\n"
    "    'disk_free_gib': round(shutil.disk_usage('/content').free / 2**30, 1) if os.path.exists('/content') else None,\n"
    "}\n"
    "m = re.search(r'CUDA Version:\\s*([0-9.]+)', _cmd(['nvidia-smi']))\n"
    "info['cuda_driver_version'] = m.group(1) if m else ''\n"
    "print('__COLAB_RUNTIME_PROBE__=' + json.dumps(info, sort_keys=True), flush=True)\n"
)


class ColabDispatchError(RuntimeError):
    """Fail-closed validation, safety-gate, or Colab CLI error."""


class ActiveSessionError(ColabDispatchError):
    """Raised when another Colab GPU/runtime session is already active."""


class _TerminationRequested(BaseException):
    """Internal signal exception raised on SIGTERM so finally-block teardown runs."""


def default_repo_root() -> Path:
    raw = os.environ.get("REGEN_ROOT")
    return Path(raw).resolve(strict=False) if raw else REPO_ROOT


def default_data_root() -> Path:
    raw = os.environ.get("REGEN_DATA")
    if raw:
        return Path(raw).resolve(strict=False)
    return default_repo_root() / "data"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def redact_secrets(text: str) -> str:
    """Scrub known credential patterns from transcripts before logging or saving receipts."""
    if not text:
        return text
    redacted = text
    for label, pattern in SECRET_CONTENT_PATTERNS:
        redacted = pattern.sub(f"[REDACTED:{label}]", redacted)
    return redacted


def _scrub_home(text: str) -> str:
    if not text:
        return text
    try:
        home_path = Path.home()
    except RuntimeError:
        return text
    raw = str(home_path)
    if not raw:
        return text
    candidates = sorted(
        {raw, raw.replace("\\", "\\\\"), home_path.as_posix()},
        key=len,
        reverse=True,
    )
    cleaned = text
    for candidate in candidates:
        if not candidate:
            continue
        if os.name == "nt":
            cleaned = re.sub(re.escape(candidate), "~", cleaned, flags=re.IGNORECASE)
        elif candidate in cleaned:
            cleaned = cleaned.replace(candidate, "~")
    return cleaned


def _bounded_tail(text: str, limit: int = MAX_TRANSCRIPT_CHARS) -> str:
    if not text:
        return ""
    # Slice a bounded suffix window before running regex substitutions so large logs stay O(1).
    window_limit = max(limit * 2, limit + 4096)
    truncated = len(text) > window_limit
    window = text[-window_limit:] if truncated else text
    cleaned = _scrub_home(redact_secrets(window))
    if len(cleaned) <= limit and not truncated:
        return cleaned
    return "...[truncated]...\n" + cleaned[-limit:]


def _portable_path(path: Path, *, repo_root: Path, data_root: Path) -> str:
    resolved = path.resolve(strict=False)
    for base, prefix in ((data_root.resolve(strict=False), "data"), (repo_root.resolve(strict=False), "")):
        if resolved.is_relative_to(base):
            rel = resolved.relative_to(base).as_posix()
            if prefix:
                return f"{prefix}/{rel}" if rel and rel != "." else prefix
            return rel or "."
    return _scrub_home(resolved.as_posix())


def _stage_log(message: str, *, quiet: bool) -> None:
    if not quiet:
        print(f"[colab_dispatch {utc_now()}] {message}", file=sys.stderr, flush=True)


def scrubbed_colab_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a minimal environment for ``colab --auth adc`` with ``COLAB_CLI_PUBLIC_API=0``."""
    source = os.environ if base_env is None else base_env
    env = {key: source[key] for key in SAFE_SUBPROCESS_ENV_KEYS if key in source}
    env["COLAB_CLI_PUBLIC_API"] = "0"
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def resolve_colab_bin(explicit: str | None = None) -> str:
    if explicit:
        candidate = Path(explicit)
        if not candidate.is_file():
            raise ColabDispatchError(f"colab CLI binary not found: {explicit}")
        return str(candidate)
    found = shutil.which("colab")
    if found:
        return found
    bin_dir = Path.home() / ".local" / "bin"
    candidates = ("colab.exe", "colab.cmd", "colab") if os.name == "nt" else ("colab",)
    for name in candidates:
        fallback = bin_dir / name
        if fallback.is_file():
            return str(fallback)
    raise ColabDispatchError(
        f"colab CLI binary not found on PATH or under {bin_dir} (or pass --colab-bin PATH)"
    )


def validate_session_name(name: str) -> str:
    if not isinstance(name, str) or not SESSION_NAME_RE.fullmatch(name):
        raise ColabDispatchError(
            "session name must be 2-64 ASCII characters matching [A-Za-z0-9][A-Za-z0-9._-]*"
        )
    if name.lower() in {"all", "--all", "colab"} or name.startswith("-"):
        raise ColabDispatchError(f"forbidden session name: {name!r}")
    return name


def validate_remote_path(remote_path: str) -> str:
    if not isinstance(remote_path, str) or not REMOTE_PATH_RE.fullmatch(remote_path):
        raise ColabDispatchError(
            f"remote path must be a canonical path strictly under /content/: {remote_path!r}"
        )
    posix = PurePosixPath(remote_path)
    if ".." in posix.parts or any(part.startswith(".") for part in posix.parts[2:]):
        raise ColabDispatchError(f"unsafe remote path: {remote_path!r}")
    return remote_path


def _check_forbidden_name(name: str, context: str) -> None:
    lowered = name.lower()
    if name.startswith("."):
        raise ColabDispatchError(f"hidden file/directory blocked in {context}: {name!r}")
    if lowered in FORBIDDEN_FILENAMES:
        raise ColabDispatchError(f"sensitive filename blocked in {context}: {name!r}")
    if Path(lowered).suffix in FORBIDDEN_SUFFIXES:
        raise ColabDispatchError(f"sensitive file extension blocked in {context}: {name!r}")
    for pattern in FORBIDDEN_NAME_PATTERNS:
        if pattern.search(name):
            raise ColabDispatchError(f"sensitive filename pattern blocked in {context}: {name!r}")


def _scan_text_block_for_secrets(text: str, label: str, line_no: int) -> None:
    """Scan a text block without losing secret patterns whose match spans newlines.

    ``SECRETS-GUARD-IGNORE`` still suppresses only a same-line generic credential
    assignment, matching the historical line-oriented ignore behavior. A multiline
    credential assignment is never suppressed by an ignore marker.
    """
    for rule_label, pattern in SECRET_CONTENT_PATTERNS:
        for match in pattern.finditer(text):
            if rule_label == "Credential assignment" and "\n" not in match.group(0):
                line_start = text.rfind("\n", 0, match.start()) + 1
                line_end = text.find("\n", match.start())
                if line_end == -1:
                    line_end = len(text)
                if "SECRETS-GUARD-IGNORE" in text[line_start:line_end]:
                    continue
            match_line = line_no + text.count("\n", 0, match.start())
            raise ColabDispatchError(
                f"blocked upload payload {label}:{match_line} matching secret rule '{rule_label}' (value withheld)"
            )


def _scan_text_stream_step(
    text: str,
    label: str,
    line_no: int,
) -> tuple[str, int]:
    if _chunk_may_contain_secret(text):
        _scan_text_block_for_secrets(text, label, line_no)
    if len(text) > SCAN_OVERLAP_CHARS:
        carry = text[-SCAN_OVERLAP_CHARS:]
        line_no += text[:len(text) - len(carry)].count("\n")
    else:
        carry = text
    return carry, line_no


def _scan_stream_for_secrets(
    stream: BinaryIO,
    label: str,
    *,
    max_bytes: int,
    budget_label: str = "upload payload",
    initial_chunk: bytes = b"",
    reject_embedded_zip: bool = False,
) -> int:
    """Stream-scan an entire file or archive member up to ``max_bytes``, failing closed if exceeded.

    Handles UTF-8 plus UTF-16/UTF-32/NUL-interleaved payloads (such as Windows PowerShell
    UTF-16LE files) so embedded ASCII credentials cannot evade scanning via NUL bytes.
    """
    total = 0
    line_no = 1
    carry = ""
    nul_carry = ""
    nul_line_no = 1
    saw_nul_mode = False
    raw_prefix_tail = b""
    raw_tail = b""
    saw_zip_local = False
    saw_zip_eocd = False
    pending: bytes | None = initial_chunk if initial_chunk else None

    while True:
        if pending is not None:
            chunk = pending
            pending = None
        else:
            remaining = max_bytes - total
            to_read = min(SCAN_CHUNK_BYTES, remaining + 1)
            chunk = stream.read(to_read)
            if not chunk:
                break
        total += len(chunk)
        if total > max_bytes:
            raise ColabDispatchError(
                f"{budget_label} exceeds maximum scannable byte budget ({max_bytes} B): {label}"
            )
        if reject_embedded_zip:
            window = raw_tail + chunk
            if b"PK\x03\x04" in window:
                saw_zip_local = True
            if b"PK\x05\x06" in window:
                saw_zip_eocd = True
            if saw_zip_local and saw_zip_eocd:
                raise ColabDispatchError(
                    f"nested embedded zip archive blocked from upload: {label}"
                )
            raw_tail = window[-4:]

        carry, line_no = _scan_text_stream_step(
            carry + chunk.decode("utf-8", errors="ignore"),
            label,
            line_no,
        )
        nul_triggered = saw_nul_mode or b"\x00" in chunk or chunk.startswith((b"\xff\xfe", b"\xfe\xff"))
        if nul_triggered:
            # On the first NUL/BOM-bearing chunk, include a bounded tail from the preceding
            # NUL-free data so a NUL-interleaved secret starting just before the boundary is not
            # truncated to its tail.
            chunk_for_nul = chunk if saw_nul_mode else raw_prefix_tail + chunk
            raw_prefix_tail = b""
            saw_nul_mode = True
            stripped = chunk_for_nul.replace(b"\x00", b"").decode("utf-8", errors="ignore").lstrip("\ufeff")
            nul_carry, nul_line_no = _scan_text_stream_step(
                nul_carry + stripped,
                label,
                nul_line_no,
            )
        else:
            raw_prefix_tail = (raw_prefix_tail + chunk)[-NUL_TRANSITION_CARRY_BYTES:]
    if carry and _chunk_may_contain_secret(carry):
        _scan_text_block_for_secrets(carry, label, line_no)
    if nul_carry and _chunk_may_contain_secret(nul_carry):
        _scan_text_block_for_secrets(nul_carry, label, nul_line_no)
    return total


def _is_tar_header(header: bytes) -> bool:
    if len(header) < 512:
        return False
    if header[257:262] == b"ustar":
        return True
    try:
        info = tarfile.TarInfo.frombuf(header[:512], encoding="utf-8", errors="surrogateescape")
    except (tarfile.HeaderError, ValueError, OSError):
        return False
    return bool(info.name)


def _detect_magic_format(header: bytes) -> str | None:
    """Identify compressed/archive container formats from leading bytes (including V7 tar)."""
    if header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return "zip"
    if header.startswith(b"\x1f\x8b"):
        return "gzip"
    if header.startswith(b"BZh"):
        return "bz2"
    if header.startswith(b"\xfd7zXZ\x00"):
        return "xz"
    if _is_tar_header(header):
        return "tar"
    if header.startswith((b"7z\xbc\xaf\x27\x1c", b"\x28\xb5\x2f\xfd", b"Rar!\x1a\x07")):
        return "unsupported_archive"
    return None


def _validate_archive_member_path(raw_name: str, archive_name: str, kind: str) -> PurePosixPath:
    if "\x00" in raw_name or "\\" in raw_name or ":" in raw_name:
        raise ColabDispatchError(f"unsafe {kind} member path in {archive_name}: {raw_name!r}")
    member = PurePosixPath(raw_name)
    win_member = PureWindowsPath(raw_name)
    if member.is_absolute() or win_member.is_absolute() or bool(win_member.drive) or ".." in member.parts:
        raise ColabDispatchError(f"unsafe {kind} member path in {archive_name}: {raw_name!r}")
    for part in member.parts:
        if part in {".", ""}:
            continue
        _check_forbidden_name(part, f"{kind} member {archive_name}!/{raw_name}")
    if raw_name.lower().endswith(ARCHIVE_SUFFIXES):
        raise ColabDispatchError(
            f"nested archive blocked from upload (unpack and scan explicitly): {archive_name}!/{raw_name}"
        )
    return member


def _scan_member_stream_no_nested(
    stream: BinaryIO,
    label: str,
    *,
    max_bytes: int,
    budget_label: str,
) -> int:
    head = stream.read(min(512, max_bytes + 1))
    if len(head) > max_bytes:
        raise ColabDispatchError(
            f"{budget_label} exceeds maximum scannable byte budget ({max_bytes} B): {label}"
        )
    nested_fmt = _detect_magic_format(head)
    if nested_fmt is not None:
        raise ColabDispatchError(
            f"nested compressed/archive payload ({nested_fmt}) blocked from upload: {label}"
        )
    return _scan_stream_for_secrets(
        stream,
        label,
        max_bytes=max_bytes,
        budget_label=budget_label,
        initial_chunk=head,
        reject_embedded_zip=True,
    )


def _scan_tar_archive(path: Path, *, max_uncompressed_bytes: int) -> None:
    try:
        with tarfile.open(path, "r:*") as tf:
            scanned = 0
            members = 0
            for member_info in tf:
                members += 1
                if members > MAX_ARCHIVE_MEMBERS:
                    raise ColabDispatchError(
                        f"tar archive exceeds maximum member count ({MAX_ARCHIVE_MEMBERS}): {path.name}"
                    )
                if member_info.issym() or member_info.islnk():
                    raise ColabDispatchError(
                        f"tar archive symlink/hardlink blocked from upload: {path.name}!/{member_info.name}"
                    )
                if not (member_info.isfile() or member_info.isdir()):
                    raise ColabDispatchError(
                        f"tar archive special file blocked from upload: {path.name}!/{member_info.name}"
                    )
                _validate_archive_member_path(member_info.name, path.name, "tar")
                if not member_info.isfile():
                    continue
                remaining = max_uncompressed_bytes - scanned
                if member_info.size > remaining:
                    raise ColabDispatchError(
                        f"tar archive uncompressed size exceeds fail-closed scan budget "
                        f"({max_uncompressed_bytes} B): {path.name}!/{member_info.name}"
                    )
                extracted = tf.extractfile(member_info)
                if extracted is None:
                    raise ColabDispatchError(
                        f"unable to read tar member for secret scan: {path.name}!/{member_info.name}"
                    )
                with extracted:
                    scanned += _scan_member_stream_no_nested(
                        extracted,
                        f"{path.name}!/{member_info.name}",
                        max_bytes=remaining,
                        budget_label="tar archive uncompressed payload",
                    )
    except (tarfile.TarError, EOFError, OSError, zlib.error, lzma.LZMAError) as exc:
        raise ColabDispatchError(f"invalid or unreadable tar archive blocked from upload: {path.name}") from exc


def _scan_zip_archive(path: Path, *, max_uncompressed_bytes: int) -> None:
    try:
        with zipfile.ZipFile(path, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_MEMBERS:
                raise ColabDispatchError(
                    f"zip archive exceeds maximum member count ({MAX_ARCHIVE_MEMBERS}): {path.name}"
                )
            scanned = 0
            if zf.comment:
                scanned += _scan_stream_for_secrets(
                    _EmptyBinaryStream(),
                    f"{path.name} (zip comment)",
                    max_bytes=max_uncompressed_bytes,
                    budget_label="zip archive metadata",
                    initial_chunk=zf.comment,
                )
            for info in infos:
                if info.flag_bits & 0x1:
                    raise ColabDispatchError(
                        f"encrypted zip entry blocked from upload (cannot scan secrets): {path.name}!/{info.filename}"
                    )
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise ColabDispatchError(
                        f"zip archive symlink blocked from upload: {path.name}!/{info.filename}"
                    )
                if mode not in {0, stat.S_IFREG, stat.S_IFDIR}:
                    raise ColabDispatchError(
                        f"zip archive special file blocked from upload: {path.name}!/{info.filename}"
                    )
                _validate_archive_member_path(info.filename, path.name, "zip")
                for meta_label, meta_bytes in (("comment", info.comment), ("extra", info.extra)):
                    if meta_bytes:
                        remaining_meta = max_uncompressed_bytes - scanned
                        scanned += _scan_stream_for_secrets(
                            _EmptyBinaryStream(),
                            f"{path.name}!/{info.filename} ({meta_label})",
                            max_bytes=remaining_meta,
                            budget_label="zip archive metadata",
                            initial_chunk=meta_bytes,
                        )
                if info.is_dir():
                    continue
                remaining = max_uncompressed_bytes - scanned
                if info.file_size > remaining:
                    raise ColabDispatchError(
                        f"zip archive uncompressed size exceeds fail-closed scan budget "
                        f"({max_uncompressed_bytes} B): {path.name}!/{info.filename}"
                    )
                with zf.open(info, "r") as member_fh:
                    scanned += _scan_member_stream_no_nested(
                        member_fh,
                        f"{path.name}!/{info.filename}",
                        max_bytes=remaining,
                        budget_label="zip archive uncompressed payload",
                    )
    except ColabDispatchError:
        raise
    except (zipfile.BadZipFile, RuntimeError, zlib.error, EOFError, OSError) as exc:
        raise ColabDispatchError(f"invalid or encrypted zip archive blocked from upload: {path.name}") from exc


class _EmptyBinaryStream:
    def read(self, _n: int = -1) -> bytes:
        return b""


def _scan_single_compressed_stream(
    path: Path,
    fmt: str,
    *,
    max_uncompressed_bytes: int,
) -> None:
    openers = {"gzip": gzip.open, "bz2": bz2.open, "xz": lzma.open}
    opener = openers[fmt]
    try:
        with opener(path, "rb") as stream:
            head = stream.read(min(512, max_uncompressed_bytes + 1))
            if len(head) > max_uncompressed_bytes:
                raise ColabDispatchError(
                    f"{fmt} payload exceeds maximum scannable byte budget ({max_uncompressed_bytes} B): {path.name}"
                )
            inner_fmt = _detect_magic_format(head)
            if inner_fmt == "tar":
                # Re-open via tarfile so member paths, links, and nested payloads are audited properly.
                pass
            elif inner_fmt is not None:
                raise ColabDispatchError(
                    f"nested compressed/archive payload ({inner_fmt}) inside {fmt} blocked from upload: {path.name}"
                )
            else:
                _scan_stream_for_secrets(
                    stream,
                    f"{path.name} ({fmt})",
                    max_bytes=max_uncompressed_bytes,
                    budget_label=f"{fmt} uncompressed payload",
                    initial_chunk=head,
                    reject_embedded_zip=True,
                )
                return
    except ColabDispatchError:
        raise
    except (OSError, EOFError, zlib.error, lzma.LZMAError) as exc:
        raise ColabDispatchError(f"invalid {fmt} compressed file blocked from upload: {path.name}") from exc
    _scan_tar_archive(path, max_uncompressed_bytes=max_uncompressed_bytes)


def _scan_archive_for_secrets(path: Path, *, max_uncompressed_bytes: int = MAX_ARCHIVE_SCAN_BYTES) -> None:
    lower = path.name.lower()
    # Reject binary PyTorch checkpoints BEFORE checking zip/tar magic (PyTorch >=1.6 .pt/.ckpt are ZIP files).
    if lower.endswith((".pt", ".ckpt")):
        raise ColabDispatchError(
            f"binary checkpoint file blocked from upload (fetch verified weights remotely instead): {path.name}"
        )
    with path.open("rb") as fh:
        header = fh.read(512)
    magic = _detect_magic_format(header)

    if magic == "unsupported_archive" or lower.endswith((".7z", ".zst", ".rar")):
        raise ColabDispatchError(f"unsupported archive format blocked from upload: {path.name}")
    if magic == "zip" or lower.endswith((".zip", ".npz", ".whl", ".jar")) or zipfile.is_zipfile(path):
        _scan_zip_archive(path, max_uncompressed_bytes=max_uncompressed_bytes)
        # Reject polyglot files (e.g. prepended script or tar/gzip + trailing ZIP EOCD)
        # whose leading bytes are not standard ZIP magic, preventing prefix/outer-archive bypasses.
        if magic != "zip":
            raise ColabDispatchError(
                f"polyglot or prepended-prefix zip archive blocked from upload: {path.name}"
            )
        return
    if magic == "tar" or lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tbz", ".tbz2", ".tar.xz", ".txz")):
        _scan_tar_archive(path, max_uncompressed_bytes=max_uncompressed_bytes)
        return
    if magic in {"gzip", "bz2", "xz"}:
        _scan_single_compressed_stream(path, magic, max_uncompressed_bytes=max_uncompressed_bytes)
        return
    if lower.endswith(".gz"):
        _scan_single_compressed_stream(path, "gzip", max_uncompressed_bytes=max_uncompressed_bytes)
        return
    if lower.endswith(".bz2"):
        _scan_single_compressed_stream(path, "bz2", max_uncompressed_bytes=max_uncompressed_bytes)
        return
    if lower.endswith((".xz", ".lzma")):
        _scan_single_compressed_stream(path, "xz", max_uncompressed_bytes=max_uncompressed_bytes)
        return


def validate_upload_path(
    local_path: Path,
    *,
    repo_root: Path | None = None,
    data_root: Path | None = None,
    allowed_roots: Sequence[Path] | None = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> Path:
    """Validate that a local upload file is allowlisted, non-escaping, non-hidden, and secret-free."""
    raw = Path(local_path)
    if "\x00" in str(raw):
        raise ColabDispatchError("null byte in upload path")

    base_repo = default_repo_root() if repo_root is None else repo_root.resolve(strict=False)
    _check_forbidden_name(raw.name, f"upload path '{raw.name}'")
    if not raw.is_absolute():
        for part in raw.parts:
            if part in {"", "/", ".", ".."}:
                continue
            _check_forbidden_name(part, f"upload path '{raw}'")

    candidate = raw if raw.is_absolute() else (base_repo / raw)
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise ColabDispatchError(f"upload file does not exist: {local_path}") from exc

    if not resolved.is_file():
        raise ColabDispatchError(f"upload path must be a regular file: {local_path}")

    # Defense in depth: never allow uploading the host's GOOGLE_APPLICATION_CREDENTIALS target file.
    gac = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if gac:
        try:
            if resolved == Path(gac).resolve(strict=False):
                raise ColabDispatchError("refusing to upload GOOGLE_APPLICATION_CREDENTIALS file")
        except OSError:
            pass

    if allowed_roots is not None:
        roots = [p.resolve(strict=False) for p in allowed_roots]
    else:
        roots = [(base_repo / name).resolve(strict=False) for name in DEFAULT_ALLOWED_UPLOAD_DIRS]
        eff_data = (
            data_root.resolve(strict=False)
            if data_root is not None
            else (default_data_root() if repo_root is None else (base_repo / "data").resolve(strict=False))
        )
        if eff_data not in roots:
            roots.append(eff_data)

    matched_root: Path | None = None
    for root in roots:
        if resolved.is_relative_to(root):
            matched_root = root
            break
    if matched_root is None:
        raise ColabDispatchError(
            f"upload path escapes allowed roots ({', '.join(str(r) for r in roots)}): {local_path}"
        )

    for part in resolved.relative_to(matched_root).parts:
        _check_forbidden_name(part, f"resolved upload path '{resolved.name}'")

    size = resolved.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ColabDispatchError(f"upload file must be 1..{max_bytes} bytes: {local_path} ({size} B)")

    with resolved.open("rb") as fh:
        magic = _detect_magic_format(fh.read(512))
    if magic is not None or resolved.name.lower().endswith(ARCHIVE_SUFFIXES) or zipfile.is_zipfile(resolved):
        _scan_archive_for_secrets(resolved)
    else:
        with resolved.open("rb") as handle:
            _scan_stream_for_secrets(handle, resolved.name, max_bytes=max_bytes)

    return resolved


def validate_download_target(
    local_rel: str,
    output_dir: Path,
    *,
    reserved_root_names: frozenset[str] = frozenset({"dispatch_receipt.json"}),
) -> Path:
    """Resolve a download target strictly inside ``output_dir`` with no traversal or symlink escape."""
    if not local_rel or "\\" in local_rel or "\x00" in local_rel or ":" in local_rel:
        raise ColabDispatchError(f"invalid local download path: {local_rel!r}")
    rel = PurePosixPath(local_rel)
    win = PureWindowsPath(local_rel)
    if (
        rel.is_absolute()
        or win.is_absolute()
        or bool(win.drive)
        or ".." in rel.parts
        or any(p.startswith(".") for p in rel.parts)
    ):
        raise ColabDispatchError(f"download path must be a safe relative path inside run_dir: {local_rel!r}")
    reserved_lower = {name.lower() for name in reserved_root_names}
    if len(rel.parts) == 1 and rel.parts[0].lower() in reserved_lower:
        hint = (
            " (use a subdirectory path or pass --no-manifest when downloading a remote manifest.json)"
            if rel.parts[0].lower() == "manifest.json"
            else " (choose a different local filename)"
        )
        raise ColabDispatchError(
            f"download target collides with reserved dispatch artifact at output root: {local_rel!r}{hint}"
        )
    base = output_dir.resolve(strict=False)
    dest = (base / Path(*rel.parts)).resolve(strict=False)
    if not dest.is_relative_to(base) or dest == base:
        raise ColabDispatchError(f"download path escapes output directory: {local_rel!r}")
    return dest


def _validate_under_output_root(
    target: Path,
    label: str,
    *,
    allowed_output_root: Path | None = None,
    repo_root: Path | None = None,
) -> tuple[Path, Path]:
    if "\x00" in str(target):
        raise ColabDispatchError(f"null byte in {label} path")
    base_repo = default_repo_root() if repo_root is None else repo_root.resolve(strict=False)
    root = (default_data_root() if allowed_output_root is None else allowed_output_root).resolve(strict=False)
    raw = target if target.is_absolute() else (base_repo / target)
    if raw.is_symlink():
        raise ColabDispatchError(f"{label} must not be a symlink: {target}")
    resolved = raw.resolve(strict=False)
    if not resolved.is_relative_to(root) or resolved == root:
        raise ColabDispatchError(f"{label} must be inside {root}: {target}")
    for part in resolved.relative_to(root).parts:
        if part.startswith("."):
            raise ColabDispatchError(f"hidden component blocked in {label} path: {part!r}")
    # Also reject intermediate symlink components inside root.
    probe = root
    for part in resolved.relative_to(root).parts:
        probe = probe / part
        if probe.is_symlink():
            raise ColabDispatchError(f"{label} must not traverse a symlink: {target}")
    return raw, resolved


def validate_output_dir(
    output_dir: Path,
    *,
    allowed_output_root: Path | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Ensure output directory is a fresh non-symlink subdirectory under ``allowed_output_root``."""
    _, resolved = _validate_under_output_root(
        output_dir,
        "output directory",
        allowed_output_root=allowed_output_root,
        repo_root=repo_root,
    )
    if resolved.exists() or resolved.is_symlink():
        raise ColabDispatchError(
            f"output directory already exists; choose a fresh directory: {output_dir}"
        )
    return resolved


def validate_receipt_jsonl_path(
    receipt_jsonl: Path,
    *,
    allowed_output_root: Path | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Ensure an append-only receipt JSONL log stays strictly inside ``allowed_output_root``."""
    _, resolved = _validate_under_output_root(
        receipt_jsonl,
        "receipt_jsonl",
        allowed_output_root=allowed_output_root,
        repo_root=repo_root,
    )
    if resolved.exists() and not resolved.is_file():
        raise ColabDispatchError(f"receipt_jsonl path must be a regular file: {receipt_jsonl}")
    return resolved


def _strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def parse_sessions_output(stdout: str, stderr: str = "", returncode: int = 0) -> dict[str, Any]:
    """Parse ``colab --auth adc sessions`` output, failing closed on errors or unknown formats."""
    if returncode != 0:
        raise ColabDispatchError(
            f"colab sessions command failed (exit {returncode}): {_bounded_tail(stderr or stdout, 400)}"
        )
    combined = _scrub_home(redact_secrets(_strip_ansi("\n".join(part for part in (stdout, stderr) if part)))).strip()
    if not combined:
        raise ColabDispatchError("colab sessions returned empty output; refusing to assume GPU pool is clear")

    lines = [line.strip()[:MAX_SESSIONS_LINE_CHARS] for line in combined.splitlines() if line.strip()][:MAX_SESSIONS_RAW_LINES]
    bracketed = re.findall(r"\[([A-Za-z0-9][A-Za-z0-9._-]{0,63})\]", combined)
    active_names = [name for name in bracketed if name.lower() != "colab"]

    no_active_marker = any("no active sessions" in line.lower() for line in lines)
    if no_active_marker and not active_names:
        return {"sessions_clear": True, "active_sessions": [], "raw_lines": lines}

    if active_names:
        return {"sessions_clear": False, "active_sessions": sorted(set(active_names)), "raw_lines": lines}

    return {
        "sessions_clear": False,
        "active_sessions": [line[:120] for line in lines[:10]],
        "raw_lines": lines,
    }


def parse_usage_output(stdout: str, stderr: str = "", returncode: int = 0) -> dict[str, Any]:
    """Parse ``colab --auth adc usage`` output into structured CU balance/rate/assignment fields."""
    if returncode != 0:
        raise ColabDispatchError(
            f"colab usage command failed (exit {returncode}): {_bounded_tail(stderr or stdout, 400)}"
        )
    combined = _strip_ansi("\n".join(part for part in (stdout, stderr) if part))
    balance_match = re.search(r"Current balance:\s*([0-9]+(?:\.[0-9]+)?)\s*compute units", combined, re.I)
    rate_match = re.search(r"Usage rate:\s*([0-9]+(?:\.[0-9]+)?)\s*/\s*hr", combined, re.I)
    assign_match = re.search(r"Active assignments:\s*([0-9]+)", combined, re.I)
    return {
        "balance_cu": float(balance_match.group(1)) if balance_match else None,
        "usage_rate_cu_hr": float(rate_match.group(1)) if rate_match else None,
        "active_assignments": int(assign_match.group(1)) if assign_match else None,
        "raw": _bounded_tail(combined.strip(), 1000),
    }


def _reject_non_finite_constant(constant: str) -> Any:
    raise ValueError(f"non-finite JSON constant rejected: {constant}")


def _sanitize_telemetry_value(value: Any, *, depth: int = 0) -> Any:
    if depth > 8:
        return "[depth-capped]"
    if isinstance(value, str):
        cleaned = _scrub_home(redact_secrets(value))
        return cleaned if len(cleaned) <= 500 else cleaned[:497] + "..."
    if isinstance(value, bool) or value is None or isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, list):
        return [_sanitize_telemetry_value(item, depth=depth + 1) for item in value[:64]]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in list(value.items())[:64]:
            if isinstance(k, str):
                out[_scrub_home(redact_secrets(k))[:128]] = _sanitize_telemetry_value(v, depth=depth + 1)
        return out
    return _scrub_home(redact_secrets(str(value)))[:200]


def parse_runtime_probe(stdout: str, marker: str = "__COLAB_RUNTIME_PROBE__=") -> dict[str, Any] | None:
    """Extract finite, redacted, size-bounded JSON payload printed by runtime telemetry hooks."""
    for line in reversed(stdout.splitlines()):
        idx = line.find(marker)
        if idx != -1:
            raw_json = line[idx + len(marker):].strip()
            if len(raw_json) > MAX_RUNTIME_PROBE_BYTES:
                continue
            try:
                parsed = json.loads(raw_json, parse_constant=_reject_non_finite_constant)
            except (json.JSONDecodeError, ValueError):
                continue
            if isinstance(parsed, dict):
                sanitized = _sanitize_telemetry_value(parsed)
                serialized = json.dumps(sanitized, sort_keys=True, allow_nan=False)
                if len(serialized) <= MAX_RUNTIME_PROBE_BYTES:
                    return sanitized
    return None


def _assert_no_stop_all(cmd: Sequence[str]) -> None:
    """Hard runtime invariant: NEVER allow ``stop --all`` to be constructed or invoked."""
    if "stop" in cmd and "--all" in cmd:
        raise ColabDispatchError("INTERNAL GUARDRAIL VIOLATION: 'colab stop --all' is strictly prohibited")


def build_colab_cmd(colab_bin: str, *subargs: str) -> list[str]:
    cmd = [colab_bin, "--auth", "adc", *subargs]
    _assert_no_stop_all(cmd)
    return cmd


def _drain_stream_bounded(
    stream: BinaryIO | None,
    max_bytes: int,
    marker_lines: deque[str] | None,
    chunks_out: deque[bytes],
    chunks_lock: threading.Lock | None = None,
) -> None:
    """Drain a subprocess pipe into a bounded byte tail while preserving bounded runtime-probe lines."""
    if stream is None:
        return
    kept = 0
    max_marker_line_bytes = MAX_RUNTIME_PROBE_BYTES + 256
    partial = b""
    in_marker = False
    drop_until_delim = False
    marker_prefix = b"__COLAB_RUNTIME_"

    def _record_marker(raw_line: bytes) -> None:
        if marker_lines is not None and len(raw_line) <= max_marker_line_bytes:
            idx = raw_line.find(marker_prefix)
            if idx != -1:
                decoded = raw_line[idx:].decode("utf-8", errors="replace")
                if chunks_lock is not None:
                    with chunks_lock:
                        marker_lines.append(decoded)
                else:
                    marker_lines.append(decoded)

    try:
        while True:
            data = stream.read(16384)
            if not data:
                break
            if chunks_lock is not None:
                with chunks_lock:
                    chunks_out.append(data)
                    kept += len(data)
                    while kept > max_bytes and len(chunks_out) > 1:
                        kept -= len(chunks_out.popleft())
            else:
                chunks_out.append(data)
                kept += len(data)
                while kept > max_bytes and len(chunks_out) > 1:
                    kept -= len(chunks_out.popleft())

            if marker_lines is None:
                continue

            if drop_until_delim:
                nl_i = data.find(b"\n")
                cr_i = data.find(b"\r")
                cuts = [i for i in (nl_i, cr_i) if i != -1]
                if not cuts:
                    continue
                data = data[min(cuts) + 1:]
                drop_until_delim = False
                partial = b""
                if not data:
                    continue

            if not in_marker:
                boundary_hit = marker_prefix in (partial + data[:len(marker_prefix)])
                if not boundary_hit and marker_prefix not in data:
                    partial = (partial + data)[-64:]
                    continue

            buf = partial + data
            segments = buf.replace(b"\r", b"\n").split(b"\n")
            tail = segments.pop()
            for seg in segments:
                if marker_prefix in seg:
                    _record_marker(seg)
            if marker_prefix in tail:
                idx = tail.find(marker_prefix)
                trimmed = tail[idx:]
                if len(trimmed) > max_marker_line_bytes:
                    partial = b""
                    in_marker = False
                    drop_until_delim = True
                else:
                    partial = trimmed
                    in_marker = True
            else:
                partial = tail[-64:]
                in_marker = False

        if marker_lines is not None and in_marker and marker_prefix in partial:
            _record_marker(partial)
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _kill_process_tree(proc: subprocess.Popen[bytes]) -> None:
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


def _default_runner(
    cmd: Sequence[str],
    *,
    env: dict[str, str],
    timeout: float | None = None,
    heartbeat_label: str | None = None,
    heartbeat_interval: float = 60.0,
) -> subprocess.CompletedProcess[str]:
    """Stream child output in UTF-8 with bounded RAM capture and process-group teardown on timeout."""
    _assert_no_stop_all(cmd)
    popen_kwargs: dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "env": env,
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True
    proc = subprocess.Popen(list(cmd), **popen_kwargs)
    out_chunks: deque[bytes] = deque()
    err_chunks: deque[bytes] = deque()
    out_lock = threading.Lock()
    err_lock = threading.Lock()
    marker_lines: deque[str] = deque(maxlen=MAX_MARKER_LINES)
    t_out = threading.Thread(
        target=_drain_stream_bounded,
        args=(proc.stdout, MAX_STREAM_CAPTURE_BYTES, marker_lines, out_chunks, out_lock),
        daemon=True,
    )
    t_err = threading.Thread(
        target=_drain_stream_bounded,
        args=(proc.stderr, MAX_STREAM_CAPTURE_BYTES, None, err_chunks, err_lock),
        daemon=True,
    )
    t_out.start()
    t_err.start()
    timed_out = False
    t_start = time.monotonic()
    deadline = (t_start + timeout) if timeout is not None else None
    try:
        if heartbeat_label and heartbeat_interval > 0:
            while True:
                wait_slice = heartbeat_interval
                if deadline is not None:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        raise subprocess.TimeoutExpired(cmd=list(cmd), timeout=timeout or 0)
                    wait_slice = min(wait_slice, rem)
                try:
                    proc.wait(timeout=wait_slice)
                    break
                except subprocess.TimeoutExpired:
                    if deadline is not None and time.monotonic() >= deadline:
                        raise
                    elapsed = time.monotonic() - t_start
                    _stage_log(f"{heartbeat_label} still running ({elapsed:.0f}s elapsed)", quiet=False)
        else:
            proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_tree(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    except BaseException:
        _kill_process_tree(proc)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        raise
    finally:
        t_out.join(timeout=5)
        t_err.join(timeout=5)

    with out_lock:
        out_bytes = b"".join(out_chunks)[-MAX_STREAM_CAPTURE_BYTES:]
        markers_snapshot = list(marker_lines)
    with err_lock:
        err_bytes = b"".join(err_chunks)[-MAX_STREAM_CAPTURE_BYTES:]
    if timed_out:
        raise subprocess.TimeoutExpired(
            cmd=list(cmd),
            timeout=timeout or 0,
            output=out_bytes,
            stderr=err_bytes,
        )
    stdout_text = out_bytes.decode("utf-8", errors="replace")
    if markers_snapshot:
        unique_markers = list(dict.fromkeys(m for m in markers_snapshot if m not in stdout_text))
        if unique_markers:
            stdout_text = "\n".join(unique_markers) + "\n" + stdout_text
    stderr_text = err_bytes.decode("utf-8", errors="replace")
    return subprocess.CompletedProcess(
        args=list(cmd),
        returncode=proc.returncode if proc.returncode is not None else 1,
        stdout=stdout_text,
        stderr=stderr_text,
    )


def _invoke_colab(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    cmd: Sequence[str],
    *,
    env: dict[str, str],
    timeout: float,
    step_label: str,
) -> subprocess.CompletedProcess[str]:
    try:
        return runner(cmd, env=env, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise ColabDispatchError(f"{step_label} timed out after {timeout:.0f}s") from exc
    except OSError as exc:
        raise ColabDispatchError(f"{step_label} failed to execute colab CLI: {_bounded_tail(str(exc), 300)}") from exc


def preflight_check(
    colab_bin: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = _default_runner,
    env: dict[str, str] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Query ``sessions`` and ``usage`` without allocating any runtime."""
    run_env = scrubbed_colab_env() if env is None else env
    sess_cp = _invoke_colab(
        runner,
        build_colab_cmd(colab_bin, "sessions"),
        env=run_env,
        timeout=timeout,
        step_label="colab sessions",
    )
    sessions = parse_sessions_output(sess_cp.stdout, sess_cp.stderr, sess_cp.returncode)

    usage_cp = _invoke_colab(
        runner,
        build_colab_cmd(colab_bin, "usage"),
        env=run_env,
        timeout=timeout,
        step_label="colab usage",
    )
    usage = parse_usage_output(usage_cp.stdout, usage_cp.stderr, usage_cp.returncode)

    assignments = usage.get("active_assignments")
    # Fail closed if active_assignments could not be parsed from `colab usage`.
    pool_clear = bool(sessions["sessions_clear"]) and assignments == 0
    return {
        "checked_utc": utc_now(),
        "sessions_clear": pool_clear,
        "sessions": sessions,
        "usage": usage,
    }


def write_structure_manifest(
    run_dir: Path,
    file_paths: Sequence[Path],
    *,
    metadata: dict[str, Any] | None = None,
    manifest_name: str = "manifest.json",
) -> Path:
    """Write a ``structure_compare.py``-compatible manifest with a single list-shaped ``files`` field."""
    base = run_dir.resolve(strict=True)
    forbidden_top = {"output_files", "outputs", "structures", "files"}
    extra_meta = dict(metadata or {})
    conflict = forbidden_top & set(extra_meta)
    if conflict:
        raise ColabDispatchError(
            f"manifest metadata must not duplicate structure_compare output list keys: {sorted(conflict)}"
        )

    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in file_paths:
        if path.is_symlink():
            raise ColabDispatchError(f"manifest file must not be a symlink: {path}")
        resolved = path.resolve(strict=True)
        if not resolved.is_file() or not resolved.is_relative_to(base):
            raise ColabDispatchError(f"manifest file must be a regular file inside {base}: {path}")
        rel = resolved.relative_to(base).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        size = resolved.stat().st_size
        if size > MAX_MANIFEST_ENTRY_BYTES:
            raise ColabDispatchError(
                f"manifest entry exceeds the {MAX_MANIFEST_ENTRY_BYTES} byte limit: {rel!r} ({size} B); "
                "pass --no-manifest for downloaded artifacts > 50 MiB"
            )
        entries.append({
            "path": rel,
            "sha256": sha256_file(resolved),
            "bytes": size,
        })
    if not entries:
        raise ColabDispatchError("manifest requires at least one file entry")

    entries.sort(key=lambda item: item["path"])
    doc: dict[str, Any] = {
        "schema_version": 1,
        **extra_meta,
        "epistemic_boundaries": dict(EPISTEMIC_BOUNDARIES),
        "files": entries,
    }
    serialized = json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(serialized.encode("utf-8")) > MAX_MANIFEST_BYTES:
        raise ColabDispatchError(
            f"serialized manifest exceeds the {MAX_MANIFEST_BYTES} byte limit"
        )
    manifest_path = base / manifest_name
    if manifest_path.is_symlink():
        raise ColabDispatchError(f"manifest target must not be a symlink: {manifest_path}")
    manifest_path.write_text(serialized, encoding="utf-8")
    return manifest_path


def verify_structure_manifest(manifest_path: Path, candidate: Path | None = None) -> dict[str, Any]:
    """Verify a list-shaped ``manifest.json`` by delegating to ``tools/structure_compare.py``.

    When ``candidate`` is given, it must also appear in the manifest's verified output list;
    this binds a file the caller is about to trust to the manifest hash list.
    """
    try:
        result = _structure_compare.verify_manifest(manifest_path, candidate=candidate)
    except (OSError, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ColabDispatchError(f"manifest verification failed for {manifest_path}: {exc}") from exc
    return {
        "manifest_path": result["manifest_path"],
        "manifest_sha256": result["sha256"],
        "output_field": result["output_field"],
        "files_verified": result["outputs_verified"],
    }


def session_was_allocated(session_rec: dict[str, Any]) -> bool:
    """Return True if a Colab runtime was or may have been allocated (fail closed on ambiguity)."""
    explicit = session_rec.get("session_created")
    if isinstance(explicit, bool):
        if explicit:
            return True
        if session_rec.get("allocation_uncertain") is True:
            return True
        if session_rec.get("session_stopped") is True:
            return True
        # An uncreated session is only safe if postflight did not flag a lingering session or stop error.
        if session_rec.get("sessions_clear_after") is False or session_rec.get("stop_error"):
            return True
        return False
    # Legacy receipts written before postflight.session_created existed: only an explicit
    # `colab new failed` with no postflight or stop attempt proves no session was allocated.
    err = str(session_rec.get("error_summary") or "")
    if (
        session_rec.get("dispatch_status") == "failed"
        and session_rec.get("session_stopped") is False
        and session_rec.get("sessions_clear_after") is None
        and session_rec.get("end_balance_cu") is None
        and session_rec.get("stop_error") is None
        and err.startswith("colab new failed")
    ):
        return False
    return True


def all_allocated_sessions_stopped_cleanly(sessions: Sequence[dict[str, Any]]) -> bool:
    """Verify at least one session ran and every allocated session stopped with sessions clear."""
    allocated = [s for s in sessions if session_was_allocated(s)]
    return bool(allocated) and all(
        s.get("session_stopped") is True and s.get("sessions_clear_after") is True
        for s in allocated
    )


def _parse_utc_sort_key(raw: Any) -> tuple[int, float, str]:
    """Parse an ISO-8601 UTC timestamp for chronological sorting, failing safely to string order."""
    text = str(raw or "")
    if text:
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return (0, dt.astimezone(timezone.utc).timestamp(), text)
        except ValueError:
            pass
    return (1, 0.0, text)


def audit_receipts(
    receipt_paths: Sequence[Path],
    *,
    cu_ceiling: float = DEFAULT_MAX_CU_BUDGET,
) -> dict[str, Any]:
    """Aggregate CU balance/delta and clean-teardown invariants across saved ``dispatch_receipt.json`` files."""
    sessions: list[dict[str, Any]] = []
    balances: list[tuple[tuple[int, float, str], int, int, float]] = []
    missing_receipts: list[str] = []
    for idx, rpath in enumerate(receipt_paths):
        if not rpath.is_file():
            missing_receipts.append(rpath.parent.name)
            continue
        doc = json.loads(rpath.read_text(encoding="utf-8"))
        pre_cu = ((doc.get("preflight") or {}).get("usage") or {}).get("balance_cu")
        post = doc.get("postflight") or {}
        post_cu = (post.get("end_usage") or {}).get("balance_cu")
        if pre_cu is not None:
            balances.append((_parse_utc_sort_key(doc.get("started_utc")), 0, idx, float(pre_cu)))
        if post_cu is not None:
            balances.append((_parse_utc_sort_key(doc.get("finished_utc")), 1, idx, float(post_cu)))
        raw_err = doc.get("error") or ""
        raw_stop_err = doc.get("stop_error") or ""
        rec: dict[str, Any] = {
            "run_dir": rpath.parent.name,
            "session_name": doc["session_name"],
            "requested_gpu": doc["requested_gpu"],
            "high_mem_effective": doc["high_mem_effective"],
            "dispatch_status": doc["dispatch_status"],
            "started_utc": doc["started_utc"],
            "finished_utc": doc["finished_utc"],
            "elapsed_wall_seconds": doc["elapsed_wall_seconds"],
            "start_balance_cu": pre_cu,
            "end_balance_cu": post_cu,
            "cu_delta": post.get("cu_delta"),
            "session_created": post.get("session_created"),
            "allocation_uncertain": post.get("allocation_uncertain"),
            "session_stopped": post.get("session_stopped"),
            "sessions_clear_after": post.get("sessions_clear_after"),
            "stop_error": _scrub_home(redact_secrets(raw_stop_err))[:180] or None,
            "error_summary": _scrub_home(redact_secrets(raw_err))[:180] or None,
            "receipt_sha256": sha256_file(rpath),
        }
        rec["session_allocated"] = session_was_allocated(rec)
        sessions.append(rec)
    balances.sort(key=lambda item: (item[0], item[1], item[2]))
    start_pool_cu = balances[0][3] if balances else None
    end_pool_cu = balances[-1][3] if balances else None
    net_cu_spent = round(start_pool_cu - end_pool_cu, 4) if (start_pool_cu is not None and end_pool_cu is not None) else None
    result: dict[str, Any] = {
        "cu_ceiling": cu_ceiling,
        "start_pool_balance_cu": start_pool_cu,
        "end_pool_balance_cu": end_pool_cu,
        "net_cu_spent": net_cu_spent,
        "within_ceiling": bool(net_cu_spent is not None and net_cu_spent <= cu_ceiling),
        "all_allocated_sessions_stopped_cleanly": all_allocated_sessions_stopped_cleanly(sessions),
        "sessions": sessions,
    }
    if missing_receipts:
        result["missing_receipt_dirs"] = missing_receipts
    return result


def _parse_mapping_pair(spec: str, flag_name: str, *, split_right: bool = False) -> tuple[str, str]:
    if ":" not in spec:
        raise ColabDispatchError(f"{flag_name} must use SRC:DST syntax, got {spec!r}")
    src, dst = spec.rsplit(":", 1) if split_right else spec.split(":", 1)
    if not src.strip() or not dst.strip():
        raise ColabDispatchError(f"{flag_name} must specify both source and destination: {spec!r}")
    return src.strip(), dst.strip()


@contextmanager
def _scoped_sigterm_handler():
    """Translate SIGTERM into a BaseException on the main thread so finally-block teardown runs."""
    if threading.current_thread() is not threading.main_thread() or not hasattr(signal, "SIGTERM"):
        yield
        return
    previous = signal.getsignal(signal.SIGTERM)

    def _on_sigterm(_signum: int, _frame: Any) -> None:
        raise _TerminationRequested("received SIGTERM")

    signal.signal(signal.SIGTERM, _on_sigterm)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


@contextmanager
def _shield_teardown_signals():
    """Defer first SIGINT/SIGTERM during bounded teardown without leaking SIG_IGN to children.

    Uses Python signal handlers (which reset to SIG_DFL across execve) and allows a
    second SIGINT to break out immediately if teardown hangs.
    """
    state: dict[str, Any] = {"signal": None, "count": 0}
    if threading.current_thread() is not threading.main_thread():
        yield state
        return
    saved: list[tuple[int, Any]] = []
    sigint = getattr(signal, "SIGINT", None)

    def _defer_handler(signum: int, _frame: Any) -> None:
        state["count"] += 1
        if state["signal"] is None:
            state["signal"] = signum
        if signum == sigint and state["count"] >= 2:
            raise KeyboardInterrupt("second SIGINT received during teardown; aborting wait")
        print(
            "[colab_dispatch] teardown in progress (stopping session and writing receipt); "
            "press Ctrl+C again to force exit.",
            file=sys.stderr,
            flush=True,
        )

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            saved.append((sig, signal.getsignal(sig)))
            signal.signal(sig, _defer_handler)
    try:
        yield state
    finally:
        for sig, handler in saved:
            signal.signal(sig, handler)


def _run_runtime_probe(
    resolved_bin: str,
    session: str,
    *,
    run_env: dict[str, str],
    runner: Callable[..., subprocess.CompletedProcess[str]],
    notes: list[str],
) -> dict[str, Any] | None:
    with tempfile.NamedTemporaryFile("w", suffix=".py", encoding="utf-8", delete=False) as probe_fh:
        probe_fh.write(RUNTIME_PROBE_CODE)
        probe_path = Path(probe_fh.name)
    try:
        probe_cp = runner(
            build_colab_cmd(resolved_bin, "exec", "-s", session, "--timeout", "0", "-f", str(probe_path)),
            env=run_env,
            timeout=120,
        )
        if probe_cp.returncode == 0:
            parsed = parse_runtime_probe(probe_cp.stdout)
            if parsed is None:
                notes.append(
                    "pre-script runtime probe exited 0 but emitted no parseable __COLAB_RUNTIME_PROBE__ JSON."
                )
            return parsed
        notes.append(
            f"pre-script runtime probe failed (exit {probe_cp.returncode}): "
            f"{_bounded_tail(probe_cp.stderr or probe_cp.stdout, 240)}"
        )
    except subprocess.TimeoutExpired as exc:
        out_txt = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_txt = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        tail = _bounded_tail(err_txt or out_txt, 200)
        notes.append(
            "pre-script runtime probe timed out after 120s; proceeding with workload."
            + (f" ({tail})" if tail else "")
        )
    except OSError as exc:
        notes.append(f"pre-script runtime probe raised OSError: {_bounded_tail(str(exc), 200)}")
    finally:
        try:
            probe_path.unlink(missing_ok=True)
        except OSError:
            pass
    return None


def _stop_and_postflight(
    resolved_bin: str,
    session: str,
    *,
    session_created: bool,
    allocation_uncertain: bool,
    run_env: dict[str, str],
    runner: Callable[..., subprocess.CompletedProcess[str]],
    notes: list[str],
    stop_retries: int,
    sleep_fn: Callable[[float], None],
    quiet: bool,
    max_teardown_seconds: float = MAX_TEARDOWN_SECONDS,
) -> tuple[bool, str | None, dict[str, Any] | None]:
    session_stopped = False
    stop_error: str | None = None
    postflight: dict[str, Any] | None = None
    teardown_deadline = time.monotonic() + max_teardown_seconds
    backoff = DEFAULT_STOP_RETRY_BACKOFF_SECONDS

    aborted_by_user = False

    def _backoff_sleep(attempt: int) -> None:
        delay = backoff[min(attempt, len(backoff) - 1)] if backoff else 0.0
        rem = teardown_deadline - time.monotonic()
        if delay > 0 and rem > 0:
            sleep_fn(min(delay, rem))

    def _attempt_stop() -> tuple[bool, str | None]:
        nonlocal aborted_by_user
        last_err: str | None = None
        attempts = max(1, stop_retries)
        for attempt in range(attempts):
            rem = teardown_deadline - time.monotonic()
            if attempt > 0 and rem <= 1.0:
                last_err = (last_err or "colab stop failed") + " (teardown deadline reached)"
                break
            try:
                stop_cp = runner(
                    build_colab_cmd(resolved_bin, "stop", "-s", session),
                    env=run_env,
                    timeout=min(120.0, max(10.0, rem)),
                )
                if stop_cp.returncode == 0:
                    return True, None
                last_err = (
                    f"colab stop failed (attempt {attempt + 1}/{attempts}, exit {stop_cp.returncode}): "
                    f"{_bounded_tail(stop_cp.stderr or stop_cp.stdout, 300)}"
                )
            except KeyboardInterrupt:
                aborted_by_user = True
                return False, "teardown aborted by second SIGINT during colab stop"
            except Exception as exc:  # noqa: BLE001
                last_err = (
                    f"colab stop raised {type(exc).__name__} (attempt {attempt + 1}/{attempts}): "
                    f"{_bounded_tail(str(exc), 300)}"
                )
            if attempt + 1 < attempts:
                try:
                    _backoff_sleep(attempt)
                except KeyboardInterrupt:
                    aborted_by_user = True
                    return False, "teardown aborted by second SIGINT during stop backoff"
        return False, last_err

    def _poll_postflight(attempts: int, *, stop_was_invoked: bool) -> tuple[dict[str, Any] | None, str | None]:
        nonlocal aborted_by_user
        pf: dict[str, Any] | None = None
        last_pf_err: str | None = None
        phase = "after colab stop" if stop_was_invoked else "after live dispatch attempt"
        for attempt in range(max(1, attempts)):
            rem = teardown_deadline - time.monotonic()
            if rem <= 1.0:
                if attempt == 0 and stop_was_invoked and not session_stopped:
                    return None, "postflight skipped: teardown deadline reached after failed stop"
                if attempt > 0:
                    break
            step_timeout = min(60.0, max(5.0, rem / 2.0))
            try:
                pf = preflight_check(resolved_bin, runner=runner, env=run_env, timeout=step_timeout)
                last_pf_err = None
            except KeyboardInterrupt:
                aborted_by_user = True
                return None, "teardown aborted by second SIGINT during postflight"
            except Exception as exc:  # noqa: BLE001
                pf = None
                last_pf_err = f"postflight verification failed {phase}: {_bounded_tail(str(exc), 300)}"
                notes.append(f"postflight attempt {attempt + 1}/{attempts} failed: {_bounded_tail(str(exc), 240)}")
            else:
                if pf["sessions_clear"] and pf["usage"].get("balance_cu") is not None:
                    return pf, None
                if pf["sessions_clear"]:
                    last_pf_err = (
                        f"postflight verification failed {phase}: compute unit balance "
                        "could not be parsed from `colab usage` output"
                    )
                    notes.append(last_pf_err)
            if attempt + 1 < attempts:
                try:
                    _backoff_sleep(attempt)
                except KeyboardInterrupt:
                    aborted_by_user = True
                    return pf, "teardown aborted by second SIGINT during postflight backoff"
        return pf, last_pf_err

    need_stop = session_created or allocation_uncertain
    if need_stop:
        _stage_log(f"stopping session {session}", quiet=quiet)
        session_stopped, stop_error = _attempt_stop()
        if aborted_by_user:
            notes.append(stop_error or "teardown aborted by second SIGINT")
            return session_stopped, stop_error, None

    # Always run postflight after any live allocation attempt (even if `colab new` exited non-zero)
    # so CU balance and pool state are observed and any unexpectedly provisioned session is stopped.
    pf_attempts = max(1, stop_retries) if session_stopped else 1
    postflight, pf_err = _poll_postflight(pf_attempts, stop_was_invoked=need_stop)
    if pf_err is not None and stop_error is None:
        stop_error = pf_err
    if aborted_by_user:
        notes.append(pf_err or "teardown aborted by second SIGINT")
        return session_stopped, stop_error, postflight

    # If `colab new` appeared to fail cleanly but the session actually appeared on the server, stop it now.
    # Unknown session-list formats also parse as not-clear, so attempt a named stop even if the parser
    # could not surface ``session`` in active_names. This never falls back to ``stop --all``.
    if postflight is not None and not postflight["sessions_clear"] and not need_stop:
        active_names = postflight["sessions"].get("active_sessions") or []
        if session in active_names:
            notes.append(f"postflight found {session!r} active despite non-zero colab new; stopping named session.")
        else:
            notes.append(
                f"postflight was not clear after non-zero colab new without naming {session!r}; "
                "attempting a fail-closed named-session stop."
            )
        need_stop = True
        session_stopped, stop_error = _attempt_stop()
        if aborted_by_user:
            notes.append(stop_error or "teardown aborted by second SIGINT")
            return session_stopped, stop_error, postflight
        if session_stopped:
            postflight, recheck_err = _poll_postflight(max(1, stop_retries), stop_was_invoked=True)
            if recheck_err is not None and stop_error is None:
                stop_error = recheck_err
            if aborted_by_user:
                notes.append(recheck_err or "teardown aborted by second SIGINT")
                return session_stopped, stop_error, postflight

    if postflight is not None and not postflight["sessions_clear"]:
        active_after = postflight["sessions"].get("active_sessions") or [
            f"active_assignments={postflight['usage'].get('active_assignments')}"
        ]
        suffix = "remaining after stop" if need_stop else "active during postflight"
        msg = f"postflight detected active Colab session/assignment {suffix}: {', '.join(active_after)}"
        notes.append(msg)
        if stop_error is None:
            stop_error = msg

    return session_stopped, stop_error, postflight


def _write_provenance_pointer(
    *,
    data_root: Path,
    repo_root: Path,
    pointer_path: Path,
    receipt_path: Path,
    manifest_path: Path | None,
    receipt: dict[str, Any],
) -> Path:
    provenance = data_root / "provenance"
    if provenance.is_symlink():
        raise ColabDispatchError(f"provenance directory must not be a symlink: {provenance}")
    provenance.mkdir(parents=True, exist_ok=True)
    if pointer_path.is_symlink():
        raise ColabDispatchError(f"provenance pointer must not be a symlink: {pointer_path}")
    outputs: list[dict[str, Any]] = []
    for path in (receipt_path, manifest_path):
        if path is not None and path.is_file():
            outputs.append({
                "path": _portable_path(path, repo_root=repo_root, data_root=data_root),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            })
    record = {
        "action": "colab-dispatch",
        "when": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "provider": "google_colab_adc",
            "dispatch_id": receipt["dispatch_id"],
            "session_name": receipt["session_name"],
            "requested_gpu": receipt["requested_gpu"],
            "dispatch_status": receipt["dispatch_status"],
            "cu_delta": (receipt.get("postflight") or {}).get("cu_delta"),
            "run_directory": receipt["output_dir"],
            "receipt_origin": "run",
            "epistemic_boundaries": dict(EPISTEMIC_BOUNDARIES),
        },
        "outputs": outputs,
    }
    pointer_path.write_text(json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return pointer_path


def _persist_receipt(
    *,
    out_dir: Path,
    receipt: dict[str, Any],
    validated_jsonl: Path | None,
    write_provenance: bool,
    provenance_target: Path | None,
    data_root: Path,
    repo_root: Path,
    manifest_abs: Path | None,
) -> Path:
    receipt_path = out_dir / "dispatch_receipt.json"
    if receipt_path.is_symlink():
        raise ColabDispatchError(f"dispatch_receipt.json must not be a symlink: {receipt_path}")

    def _write_receipt_disk() -> None:
        receipt_path.write_text(
            json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )

    _write_receipt_disk()
    provenance_written = False
    if write_provenance and provenance_target is not None:
        try:
            _write_provenance_pointer(
                data_root=data_root,
                repo_root=repo_root,
                pointer_path=provenance_target,
                receipt_path=receipt_path,
                manifest_path=manifest_abs,
                receipt=receipt,
            )
            provenance_written = True
        except Exception as exc:  # noqa: BLE001
            warn = f"failed to write provenance pointer: {_bounded_tail(str(exc), 240)}"
            receipt["provenance_path"] = None
            receipt["notes"].append(warn)
            print(f"colab_dispatch WARNING: {warn}", file=sys.stderr)
            _write_receipt_disk()

    if validated_jsonl is not None:
        try:
            _append_jsonl(validated_jsonl, receipt)
        except Exception as exc:  # noqa: BLE001
            warn = f"failed to append receipt_jsonl: {_bounded_tail(str(exc), 240)}"
            receipt["notes"].append(warn)
            print(f"colab_dispatch WARNING: {warn}", file=sys.stderr)
            _write_receipt_disk()
            if provenance_written and provenance_target is not None:
                try:
                    _write_provenance_pointer(
                        data_root=data_root,
                        repo_root=repo_root,
                        pointer_path=provenance_target,
                        receipt_path=receipt_path,
                        manifest_path=manifest_abs,
                        receipt=receipt,
                    )
                except Exception:  # noqa: BLE001
                    pass
    return receipt_path


def _validate_dispatch_inputs(
    *,
    session_name: str,
    gpu: str,
    script_path: Path,
    output_dir: Path,
    uploads: Sequence[tuple[Path, str]],
    downloads: Sequence[tuple[str, str]],
    batch_timeout_minutes: float,
    max_cu_budget: float,
    repo_root: Path | None,
    allowed_upload_roots: Sequence[Path] | None,
    allowed_output_root: Path | None,
    receipt_jsonl: Path | None,
    write_manifest: bool,
) -> dict[str, Any]:
    session = validate_session_name(session_name)
    gpu_upper = gpu.strip().upper()
    if gpu_upper not in SUPPORTED_GPUS:
        raise ColabDispatchError(f"unsupported GPU {gpu!r}; choose from {', '.join(SUPPORTED_GPUS)}")
    if (
        isinstance(batch_timeout_minutes, bool)
        or not isinstance(batch_timeout_minutes, (int, float))
        or not math.isfinite(batch_timeout_minutes)
        or not (0 < batch_timeout_minutes <= MAX_BATCH_TIMEOUT_MINUTES)
    ):
        raise ColabDispatchError(
            f"batch_timeout_minutes must be a finite number in (0, {MAX_BATCH_TIMEOUT_MINUTES}], got {batch_timeout_minutes!r}"
        )
    if (
        isinstance(max_cu_budget, bool)
        or not isinstance(max_cu_budget, (int, float))
        or not math.isfinite(max_cu_budget)
        or max_cu_budget <= 0
    ):
        raise ColabDispatchError(f"max_cu_budget must be a positive finite number, got {max_cu_budget!r}")

    base_repo = default_repo_root() if repo_root is None else repo_root.resolve(strict=False)
    base_data = default_data_root() if allowed_output_root is None else allowed_output_root.resolve(strict=False)

    out_dir = validate_output_dir(output_dir, allowed_output_root=base_data, repo_root=base_repo)
    validated_jsonl: Path | None = None
    if receipt_jsonl is not None:
        validated_jsonl = validate_receipt_jsonl_path(
            receipt_jsonl, allowed_output_root=base_data, repo_root=base_repo
        )
    validated_script = validate_upload_path(
        script_path, repo_root=base_repo, data_root=base_data, allowed_roots=allowed_upload_roots
    )

    validated_uploads: list[tuple[Path, str]] = []
    seen_remote_uploads: set[str] = set()
    for local_src, remote_dst in uploads:
        resolved_src = validate_upload_path(
            local_src, repo_root=base_repo, data_root=base_data, allowed_roots=allowed_upload_roots
        )
        clean_remote = validate_remote_path(remote_dst)
        if clean_remote in seen_remote_uploads:
            raise ColabDispatchError(f"duplicate remote upload destination: {clean_remote!r}")
        seen_remote_uploads.add(clean_remote)
        validated_uploads.append((resolved_src, clean_remote))

    reserved_root_names = (
        frozenset({"dispatch_receipt.json", "manifest.json"})
        if write_manifest
        else frozenset({"dispatch_receipt.json"})
    )
    validated_downloads: list[tuple[str, Path]] = []
    seen_local_downloads: set[Path] = set()
    for remote_src, local_rel in downloads:
        clean_remote = validate_remote_path(remote_src)
        dest_path = validate_download_target(
            local_rel, out_dir, reserved_root_names=reserved_root_names
        )
        if dest_path in seen_local_downloads:
            raise ColabDispatchError(f"duplicate local download destination: {local_rel!r}")
        seen_local_downloads.add(dest_path)
        validated_downloads.append((clean_remote, dest_path))

    return {
        "session": session,
        "gpu_upper": gpu_upper,
        "base_repo": base_repo,
        "base_data": base_data,
        "out_dir": out_dir,
        "validated_jsonl": validated_jsonl,
        "validated_script": validated_script,
        "validated_uploads": validated_uploads,
        "validated_downloads": validated_downloads,
    }


def _download_outputs(
    *,
    resolved_bin: str,
    session: str,
    validated_downloads: Sequence[tuple[str, Path]],
    out_dir_resolved: Path,
    base_repo: Path,
    base_data: Path,
    exec_timed_out: bool,
    run_env: dict[str, str],
    runner: Callable[..., subprocess.CompletedProcess[str]],
    quiet: bool,
    record_error: Callable[[str], None],
) -> tuple[list[dict[str, Any]], list[Path]]:
    downloaded_records: list[dict[str, Any]] = []
    downloaded_abs_paths: list[Path] = []
    dl_deadline = (time.monotonic() + 120.0) if exec_timed_out else None
    per_file_timeout = 60.0 if exec_timed_out else 300.0

    for remote_src, local_dest in validated_downloads:
        if dl_deadline is not None:
            remaining_dl = dl_deadline - time.monotonic()
            if remaining_dl <= 1.0:
                record_error(f"download skipped for {remote_src}: post-timeout recovery budget exhausted")
                break
            file_timeout = min(per_file_timeout, remaining_dl)
        else:
            file_timeout = per_file_timeout
        _stage_log(f"downloading {remote_src} -> {local_dest.name}", quiet=quiet)
        local_dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            dl_cp = runner(
                build_colab_cmd(resolved_bin, "download", "-s", session, "--", remote_src, str(local_dest)),
                env=run_env,
                timeout=file_timeout,
            )
        except subprocess.TimeoutExpired:
            record_error(f"download timed out for {remote_src} -> {local_dest.name} after {file_timeout:.0f}s")
            continue
        except OSError as exc:
            record_error(f"download failed for {remote_src} -> {local_dest.name}: {_bounded_tail(str(exc), 240)}")
            continue

        if dl_cp.returncode == 0 and local_dest.exists():
            if local_dest.is_symlink():
                record_error(f"download produced symlink (blocked): {remote_src} -> {local_dest.name}")
                continue
            resolved_dl = local_dest.resolve(strict=True)
            if not resolved_dl.is_relative_to(out_dir_resolved) or not resolved_dl.is_file():
                record_error(f"download target escaped output directory or is not a regular file: {local_dest.name}")
                continue
            downloaded_abs_paths.append(resolved_dl)
            downloaded_records.append({
                "remote_path": remote_src,
                "local_path": _portable_path(resolved_dl, repo_root=base_repo, data_root=base_data),
                "relative_path": resolved_dl.relative_to(out_dir_resolved).as_posix(),
                "sha256": sha256_file(resolved_dl),
                "bytes": resolved_dl.stat().st_size,
            })
        else:
            detail = _bounded_tail(dl_cp.stderr or dl_cp.stdout, 300)
            reason = "exit 0 but local file missing" if dl_cp.returncode == 0 else f"exit {dl_cp.returncode}"
            record_error(
                f"download failed for {remote_src} -> {local_dest.name} ({reason})"
                + (f": {detail}" if detail else "")
            )
    return downloaded_records, downloaded_abs_paths


def run_managed_session(
    *,
    session_name: str,
    gpu: str,
    script_path: Path,
    output_dir: Path,
    high_mem: bool = False,
    uploads: Sequence[tuple[Path, str]] = (),
    downloads: Sequence[tuple[str, str]] = (),
    batch_timeout_minutes: float = MAX_BATCH_TIMEOUT_MINUTES,
    max_cu_budget: float = DEFAULT_MAX_CU_BUDGET,
    dry_run: bool = False,
    check_sessions_in_dry_run: bool = False,
    colab_bin: str | None = None,
    repo_root: Path | None = None,
    allowed_upload_roots: Sequence[Path] | None = None,
    allowed_output_root: Path | None = None,
    receipt_jsonl: Path | None = None,
    write_manifest: bool = True,
    stop_retries: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
    quiet: bool = True,
    runner: Callable[..., subprocess.CompletedProcess[str]] = _default_runner,
) -> dict[str, Any]:
    """Execute one bounded, receipted Colab session with fail-closed safety gates."""
    validated = _validate_dispatch_inputs(
        session_name=session_name,
        gpu=gpu,
        script_path=script_path,
        output_dir=output_dir,
        uploads=uploads,
        downloads=downloads,
        batch_timeout_minutes=batch_timeout_minutes,
        max_cu_budget=max_cu_budget,
        repo_root=repo_root,
        allowed_upload_roots=allowed_upload_roots,
        allowed_output_root=allowed_output_root,
        receipt_jsonl=receipt_jsonl,
        write_manifest=write_manifest,
    )
    session: str = validated["session"]
    gpu_upper: str = validated["gpu_upper"]
    base_repo: Path = validated["base_repo"]
    base_data: Path = validated["base_data"]
    out_dir: Path = validated["out_dir"]
    validated_jsonl: Path | None = validated["validated_jsonl"]
    validated_script: Path = validated["validated_script"]
    validated_uploads: list[tuple[Path, str]] = validated["validated_uploads"]
    validated_downloads: list[tuple[str, Path]] = validated["validated_downloads"]

    effective_high_mem = bool(high_mem and gpu_upper not in HIGH_MEM_IGNORED_GPUS)
    notes: list[str] = []
    if high_mem and gpu_upper in HIGH_MEM_IGNORED_GPUS:
        notes.append(f"--high-mem omitted for {gpu_upper} because Colab CLI ignores it for single-shape {gpu_upper} runtimes.")

    started_utc = utc_now()
    t0 = time.monotonic()
    run_env = scrubbed_colab_env()
    receipt: dict[str, Any] = {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "dispatch_id": str(uuid.uuid4()),
        "mode": "dry_run" if dry_run else "live",
        "dispatch_status": "planned",
        "error": None,
        "stop_error": None,
        "session_name": session,
        "requested_gpu": gpu_upper,
        "high_mem_requested": high_mem,
        "high_mem_effective": effective_high_mem,
        "batch_timeout_minutes": batch_timeout_minutes,
        "max_cu_budget": max_cu_budget,
        "started_utc": started_utc,
        "finished_utc": started_utc,
        "elapsed_wall_seconds": 0.0,
        "output_dir": _portable_path(out_dir, repo_root=base_repo, data_root=base_data),
        "receipt_path": _portable_path(out_dir / "dispatch_receipt.json", repo_root=base_repo, data_root=base_data),
        "manifest_path": None,
        "manifest_sha256": None,
        "provenance_path": None,
        "preflight": None,
        "postflight": None,
        "runtime_observed": None,
        "script": {
            "local_path": _portable_path(validated_script, repo_root=base_repo, data_root=base_data),
            "sha256": sha256_file(validated_script),
            "bytes": validated_script.stat().st_size,
        },
        "uploaded_files": [
            {
                "local_path": _portable_path(src, repo_root=base_repo, data_root=base_data),
                "remote_path": remote,
                "sha256": sha256_file(src),
                "bytes": src.stat().st_size,
            }
            for src, remote in validated_uploads
        ],
        "downloaded_files": [],
        "exec_exit_code": None,
        "stdout_tail": "",
        "stderr_tail": "",
        "notes": [],
        "epistemic_boundaries": dict(EPISTEMIC_BOUNDARIES),
    }

    if dry_run:
        if check_sessions_in_dry_run:
            resolved_bin = resolve_colab_bin(colab_bin)
            receipt["preflight"] = preflight_check(resolved_bin, runner=runner, env=run_env)
        out_dir.mkdir(parents=True, exist_ok=False)
        receipt["finished_utc"] = utc_now()
        receipt["elapsed_wall_seconds"] = round(time.monotonic() - t0, 3)
        receipt["notes"] = [_bounded_tail(n, 1000) for n in notes]
        _persist_receipt(
            out_dir=out_dir,
            receipt=receipt,
            validated_jsonl=validated_jsonl,
            write_provenance=False,
            provenance_target=None,
            data_root=base_data,
            repo_root=base_repo,
            manifest_abs=None,
        )
        return receipt

    resolved_bin = resolve_colab_bin(colab_bin)
    _stage_log(f"preflight check for {session} ({gpu_upper})", quiet=quiet)
    preflight = preflight_check(resolved_bin, runner=runner, env=run_env)
    if not preflight["sessions_clear"]:
        active = preflight["sessions"].get("active_sessions") or [
            f"active_assignments={preflight['usage'].get('active_assignments')!r}"
        ]
        raise ActiveSessionError(
            f"Refusing to allocate Colab GPU: active session/assignment detected ({', '.join(active)}). "
            "Check `python3 tools/colab_dispatch.py preflight` "
            "(or `COLAB_CLI_PUBLIC_API=0 colab --auth adc sessions && COLAB_CLI_PUBLIC_API=0 colab --auth adc usage`) "
            "until empty; never call `stop --all`."
        )
    start_balance = preflight["usage"].get("balance_cu")
    if start_balance is None:
        raise ColabDispatchError(
            "Refusing to allocate Colab GPU: compute unit balance could not be parsed "
            "from `colab usage` output (fail closed)."
        )
    if start_balance <= 0:
        raise ColabDispatchError(
            f"Refusing to allocate Colab GPU: compute unit balance is depleted ({start_balance} CU)."
        )

    out_dir.mkdir(parents=True, exist_ok=False)
    receipt["preflight"] = preflight
    session_created = False
    allocation_uncertain = False
    runtime_observed: dict[str, Any] | None = None
    downloaded_records: list[dict[str, Any]] = []
    downloaded_abs_paths: list[Path] = []
    exec_exit_code: int | None = None
    exec_timed_out = False
    stdout_tail = ""
    stderr_tail = ""
    run_error: str | None = None
    session_stopped = False
    stop_error: str | None = None
    postflight: dict[str, Any] | None = None
    caught_interrupt: BaseException | None = None
    receipt_abs = out_dir / "dispatch_receipt.json"
    manifest_abs: Path | None = None
    budget_exceeded: bool | None = None
    cu_delta: float | None = None

    def _record_error(msg: str) -> None:
        nonlocal run_error
        notes.append(msg)
        if run_error is None:
            run_error = msg

    with _scoped_sigterm_handler():
        try:
            new_args = ["new", "-s", session]
            if gpu_upper != "CPU":
                new_args.extend(["--gpu", gpu_upper])
            if effective_high_mem:
                new_args.append("--high-mem")
            _stage_log(f"allocating Colab runtime {session} ({gpu_upper})", quiet=quiet)
            try:
                new_cp = runner(build_colab_cmd(resolved_bin, *new_args), env=run_env, timeout=300)
            except subprocess.TimeoutExpired:
                allocation_uncertain = True
                run_error = "colab new timed out after 300s (allocation state uncertain)"
                raise ColabDispatchError(run_error)
            except OSError as exc:
                run_error = f"colab new failed to execute colab CLI: {_bounded_tail(str(exc), 300)}"
                raise ColabDispatchError(run_error) from exc
            except (KeyboardInterrupt, _TerminationRequested) as exc:
                allocation_uncertain = True
                caught_interrupt = exc
                run_error = f"interrupted during colab new ({type(exc).__name__})"
                raise
            except Exception as exc:  # noqa: BLE001
                allocation_uncertain = True
                run_error = f"colab new raised {type(exc).__name__}: {_bounded_tail(str(exc), 300)}"
                raise ColabDispatchError(run_error) from exc
            if new_cp.returncode != 0:
                run_error = (
                    f"colab new failed (exit {new_cp.returncode}): "
                    f"{_bounded_tail(new_cp.stderr or new_cp.stdout, 500)}"
                )
                raise ColabDispatchError(run_error)
            session_created = True

            _stage_log(f"probing runtime {session}", quiet=quiet)
            runtime_observed = _run_runtime_probe(
                resolved_bin, session, run_env=run_env, runner=runner, notes=notes
            )

            for local_src, remote_dst in validated_uploads:
                _stage_log(f"uploading {local_src.name} -> {remote_dst}", quiet=quiet)
                up_cp = _invoke_colab(
                    runner,
                    build_colab_cmd(resolved_bin, "upload", "-s", session, "--", str(local_src), remote_dst),
                    env=run_env,
                    timeout=300,
                    step_label=f"colab upload {local_src.name}",
                )
                if up_cp.returncode != 0:
                    run_error = (
                        f"colab upload failed for {local_src.name} -> {remote_dst} (exit {up_cp.returncode}): "
                        f"{_bounded_tail(up_cp.stderr or up_cp.stdout, 500)}"
                    )
                    raise ColabDispatchError(run_error)

            _stage_log(f"executing {validated_script.name} (cap {batch_timeout_minutes} min)", quiet=quiet)
            try:
                exec_cmd = build_colab_cmd(
                    resolved_bin, "exec", "-s", session, "--timeout", "0", "-f", str(validated_script)
                )
                if runner is _default_runner and not quiet:
                    exec_cp = _default_runner(
                        exec_cmd,
                        env=run_env,
                        timeout=batch_timeout_minutes * 60.0,
                        heartbeat_label=f"executing {validated_script.name}",
                    )
                else:
                    exec_cp = runner(exec_cmd, env=run_env, timeout=batch_timeout_minutes * 60.0)
                exec_exit_code = exec_cp.returncode
                stdout_tail = _bounded_tail(exec_cp.stdout)
                stderr_tail = _bounded_tail(exec_cp.stderr)
                extra_runtime = parse_runtime_probe(exec_cp.stdout, "__COLAB_RUNTIME_OBSERVED__=")
                if extra_runtime:
                    runtime_observed = {**(runtime_observed or {}), **extra_runtime}
                if exec_cp.returncode != 0:
                    tail = _bounded_tail(exec_cp.stderr or exec_cp.stdout, 500)
                    run_error = f"remote script exited with code {exec_cp.returncode}" + (f": {tail}" if tail else "")
            except subprocess.TimeoutExpired as exc:
                exec_exit_code = 124
                exec_timed_out = True
                out_txt = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                err_txt = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                stdout_tail = _bounded_tail(out_txt)
                stderr_tail = _bounded_tail(err_txt)
                run_error = f"remote script exceeded local wall-clock cap ({batch_timeout_minutes} min)"
            except OSError as exc:
                run_error = f"colab exec failed to execute colab CLI: {_bounded_tail(str(exc), 300)}"
                raise ColabDispatchError(run_error) from exc

            # Attempt downloads even if script exited non-zero so partial diagnostics/checkpoints are recovered.
            downloaded_records, downloaded_abs_paths = _download_outputs(
                resolved_bin=resolved_bin,
                session=session,
                validated_downloads=validated_downloads,
                out_dir_resolved=out_dir.resolve(strict=True),
                base_repo=base_repo,
                base_data=base_data,
                exec_timed_out=exec_timed_out,
                run_env=run_env,
                runner=runner,
                quiet=quiet,
                record_error=_record_error,
            )
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, _TerminationRequested)):
                caught_interrupt = exc
                if run_error is None:
                    run_error = f"interrupted ({type(exc).__name__})"
            elif run_error is None:
                run_error = _bounded_tail(str(exc), 500)
        finally:
            with _shield_teardown_signals() as teardown_sig:
                session_stopped, stop_error, postflight = _stop_and_postflight(
                    resolved_bin,
                    session,
                    session_created=session_created,
                    allocation_uncertain=allocation_uncertain,
                    run_env=run_env,
                    runner=runner,
                    notes=notes,
                    stop_retries=stop_retries,
                    sleep_fn=sleep_fn,
                    quiet=quiet,
                )

                start_cu = preflight["usage"].get("balance_cu")
                end_cu = postflight["usage"].get("balance_cu") if postflight else None
                cu_delta = round(start_cu - end_cu, 4) if (start_cu is not None and end_cu is not None) else None
                budget_exceeded = bool(cu_delta > max_cu_budget) if cu_delta is not None else None
                if budget_exceeded:
                    notes.append(f"CU delta ({cu_delta}) exceeded configured max_cu_budget ({max_cu_budget}).")

                finished_utc = utc_now()
                manifest_rel: str | None = None
                manifest_sha256: str | None = None
                if write_manifest and downloaded_abs_paths:
                    try:
                        manifest_abs = write_structure_manifest(
                            out_dir,
                            downloaded_abs_paths,
                            metadata={
                                "provider": "google_colab_adc",
                                "session_name": session,
                                "requested_gpu": gpu_upper,
                                "created_utc": finished_utc,
                                "runtime_observed": runtime_observed,
                            },
                        )
                        manifest_sha256 = sha256_file(manifest_abs)
                        manifest_rel = _portable_path(manifest_abs, repo_root=base_repo, data_root=base_data)
                    except Exception as exc:  # noqa: BLE001
                        _record_error(f"manifest generation failed: {_bounded_tail(str(exc), 300)}")

                if caught_interrupt is None and teardown_sig["signal"] is not None:
                    sigterm_num = getattr(signal, "SIGTERM", None)
                    caught_interrupt = (
                        _TerminationRequested("received SIGTERM during teardown")
                        if teardown_sig["signal"] == sigterm_num
                        else KeyboardInterrupt("SIGINT received during teardown")
                    )
                    if run_error is None:
                        run_error = f"interrupted during teardown ({type(caught_interrupt).__name__})"

                prov_target = base_data / "provenance" / f"{time.time_ns()}_colab-dispatch.json"
                receipt.update({
                    "dispatch_status": (
                        "succeeded"
                        if (run_error is None and stop_error is None and budget_exceeded is not True)
                        else "failed"
                    ),
                    "error": _bounded_tail(run_error, 1000) if run_error else None,
                    "stop_error": _bounded_tail(stop_error, 1000) if stop_error else None,
                    "finished_utc": finished_utc,
                    "elapsed_wall_seconds": round(time.monotonic() - t0, 3),
                    "manifest_path": manifest_rel,
                    "manifest_sha256": manifest_sha256,
                    "provenance_path": _portable_path(prov_target, repo_root=base_repo, data_root=base_data),
                    "postflight": {
                        "session_created": session_created,
                        "allocation_uncertain": allocation_uncertain,
                        "session_stopped": session_stopped,
                        "sessions_clear_after": postflight["sessions_clear"] if postflight else None,
                        "checked_utc": postflight["checked_utc"] if postflight else None,
                        "end_sessions": postflight["sessions"] if postflight else None,
                        "end_usage": postflight["usage"] if postflight else None,
                        "cu_delta": cu_delta,
                        "budget_exceeded": budget_exceeded,
                    },
                    "runtime_observed": runtime_observed,
                    "downloaded_files": downloaded_records,
                    "exec_exit_code": exec_exit_code,
                    "stdout_tail": stdout_tail,
                    "stderr_tail": stderr_tail,
                    "notes": [_bounded_tail(n, 1000) for n in notes],
                })
                receipt_abs = _persist_receipt(
                    out_dir=out_dir,
                    receipt=receipt,
                    validated_jsonl=validated_jsonl,
                    write_provenance=True,
                    provenance_target=prov_target,
                    data_root=base_data,
                    repo_root=base_repo,
                    manifest_abs=manifest_abs,
                )

    def _emit_failure_diagnostics() -> None:
        if budget_exceeded is True:
            print(
                f"colab_dispatch WARNING: CU delta ({cu_delta}) exceeded --max-cu-budget ({max_cu_budget})",
                file=sys.stderr,
            )
        if not quiet:
            for note in receipt.get("notes") or []:
                print(f"colab_dispatch NOTE: {note}", file=sys.stderr)

    if caught_interrupt is not None:
        _emit_failure_diagnostics()
        label = "SIGTERM received" if isinstance(caught_interrupt, _TerminationRequested) else "SIGINT received"
        msg_parts = [
            label,
            f"session_stopped={session_stopped}",
            f"sessions_clear_after={postflight['sessions_clear'] if postflight else None}",
            f"receipt={receipt_abs}",
        ]
        if stop_error is not None:
            msg_parts.append(
                f"STOP/POSTFLIGHT FAILURE: {stop_error} "
                f"(verify manually and stop with: COLAB_CLI_PUBLIC_API=0 colab --auth adc stop -s {session})"
            )
        raise KeyboardInterrupt("; ".join(msg_parts)) from caught_interrupt

    if run_error is not None or stop_error is not None or budget_exceeded is True:
        _emit_failure_diagnostics()
        parts: list[str] = []
        if run_error is not None:
            parts.append(run_error)
        if stop_error is not None:
            parts.append(
                f"STOP/POSTFLIGHT FAILURE: {stop_error} "
                f"(verify manually and stop with: COLAB_CLI_PUBLIC_API=0 colab --auth adc stop -s {session})"
            )
        if budget_exceeded is True:
            parts.append(f"BUDGET EXCEEDED: cu_delta={cu_delta} > max_cu_budget={max_cu_budget}")
        parts.append(f"receipt={receipt_abs}")
        if manifest_abs is not None:
            parts.append(f"partial_manifest={manifest_abs}")
        raise ColabDispatchError("; ".join(parts))
    return receipt


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)


def _gpu_arg(value: str) -> str:
    upper = value.strip().upper()
    if upper not in SUPPORTED_GPUS:
        raise argparse.ArgumentTypeError(
            f"invalid GPU {value!r} (choose from {', '.join(SUPPORTED_GPUS)})"
        )
    return upper


def _build_parser() -> argparse.ArgumentParser:
    colab_bin_parent = argparse.ArgumentParser(add_help=False)
    colab_bin_parent.add_argument(
        "--colab-bin",
        default=argparse.SUPPRESS,
        help="Explicit path to colab CLI binary (default: PATH or ~/.local/bin/colab)",
    )

    parser = argparse.ArgumentParser(
        prog="colab_dispatch",
        description="Opt-in, receipt-generating Google Colab ADC dispatch CLI (manual use only).",
        epilog=(
            "Exit codes: 0 = succeeded/clear, 2 = validation/CLI/run error, "
            "3 = active session/assignment detected, 130 = interrupted (SIGINT/SIGTERM).\n"
            "Telemetry hook: remote scripts may print __COLAB_RUNTIME_OBSERVED__=<json> to enrich runtime_observed."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[colab_bin_parent],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "preflight",
        parents=[colab_bin_parent],
        help="Check active Colab sessions and CU balance without allocating a runtime",
    )

    run_p = sub.add_parser(
        "run",
        parents=[colab_bin_parent],
        help="Run a bounded, receipted script on a named Colab runtime",
    )
    run_p.add_argument("-s", "--session", required=True, help="Named Colab session (never --all)")
    run_p.add_argument(
        "--gpu",
        default="T4",
        type=_gpu_arg,
        help=f"Accelerator type, case-insensitive ({', '.join(SUPPORTED_GPUS)}; default: T4)",
    )
    run_p.add_argument(
        "--high-mem",
        action="store_true",
        help="Request high-RAM shape (omitted automatically for L4)",
    )
    run_p.add_argument(
        "--script",
        required=True,
        type=Path,
        help="Local Python script to run via `colab exec --timeout 0 -f`",
    )
    run_p.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Fresh output directory under gitignored data/ (or $REGEN_DATA)",
    )
    run_p.add_argument("--upload", action="append", default=[], help="Repeatable LOCAL_PATH:/content/REMOTE_PATH")
    run_p.add_argument("--download", action="append", default=[], help="Repeatable /content/REMOTE_PATH:REL_LOCAL_PATH")
    run_p.add_argument(
        "--batch-timeout-minutes",
        type=float,
        default=MAX_BATCH_TIMEOUT_MINUTES,
        help=f"Hard local wall-clock timeout in minutes (<= {int(MAX_BATCH_TIMEOUT_MINUTES)}; default: {int(MAX_BATCH_TIMEOUT_MINUTES)})",
    )
    run_p.add_argument(
        "--max-cu-budget",
        type=float,
        default=DEFAULT_MAX_CU_BUDGET,
        help=(
            "Post-run CU ceiling; the dispatch is marked failed (exit 2) if the observed "
            f"CU delta exceeds it (default: {DEFAULT_MAX_CU_BUDGET})"
        ),
    )
    run_p.add_argument(
        "--receipt-jsonl",
        type=Path,
        help="Optional append-only JSONL receipt log path strictly under gitignored data/ (or $REGEN_DATA)",
    )
    run_p.add_argument(
        "--no-manifest",
        action="store_true",
        help="Skip generating structure_compare.py manifest.json (use when downloading artifacts > 50 MiB or a remote manifest.json)",
    )
    run_p.add_argument("--dry-run", action="store_true", help="Validate paths and write a planned receipt (0 CU)")
    run_p.add_argument(
        "--check-sessions",
        action="store_true",
        help="In --dry-run mode, also run preflight check (exits 3 if another GPU session is active)",
    )
    run_p.add_argument(
        "--quiet",
        action="store_true",
        default=False,
        help="Suppress timestamped stage progress lines and periodic heartbeats on stderr",
    )

    ver_p = sub.add_parser(
        "verify-manifest",
        help="Verify a structure_compare.py-compatible list-shaped manifest.json (offline; no colab CLI or ADC needed)",
    )
    ver_p.add_argument("manifest", type=Path, help="Path to manifest.json")

    return parser


def _anchor_cli_path(path: Path) -> Path:
    return path if path.is_absolute() else (Path.cwd() / path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    colab_bin = getattr(args, "colab_bin", None)
    quiet = bool(getattr(args, "quiet", False))
    try:
        if args.command == "preflight":
            resolved_bin = resolve_colab_bin(colab_bin)
            info = preflight_check(resolved_bin)
            print(json.dumps(info, indent=2, sort_keys=True))
            return 0 if info["sessions_clear"] else 3

        if args.command == "verify-manifest":
            result = verify_structure_manifest(args.manifest)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0

        if args.command == "run":
            uploads = [
                (_anchor_cli_path(Path(src)), dst)
                for src, dst in (_parse_mapping_pair(item, "--upload", split_right=True) for item in args.upload)
            ]
            downloads = [_parse_mapping_pair(item, "--download") for item in args.download]
            receipt = run_managed_session(
                session_name=args.session,
                gpu=args.gpu,
                script_path=_anchor_cli_path(args.script),
                output_dir=_anchor_cli_path(args.out),
                high_mem=args.high_mem,
                uploads=uploads,
                downloads=downloads,
                batch_timeout_minutes=args.batch_timeout_minutes,
                max_cu_budget=args.max_cu_budget,
                dry_run=args.dry_run,
                check_sessions_in_dry_run=args.check_sessions,
                colab_bin=colab_bin,
                receipt_jsonl=_anchor_cli_path(args.receipt_jsonl) if args.receipt_jsonl else None,
                write_manifest=not args.no_manifest,
                quiet=quiet,
            )
            post = receipt.get("postflight") or {}
            pre = receipt.get("preflight") or {}
            summary: dict[str, Any] = {
                "dispatch_id": receipt["dispatch_id"],
                "dispatch_status": receipt["dispatch_status"],
                "mode": receipt["mode"],
                "session_name": receipt["session_name"],
                "receipt_path": receipt.get("receipt_path"),
                "manifest_path": receipt.get("manifest_path"),
                "provenance_path": receipt.get("provenance_path"),
                "cu_delta": post.get("cu_delta"),
                "max_cu_budget": receipt.get("max_cu_budget"),
                "budget_exceeded": post.get("budget_exceeded"),
                "sessions_clear_after": post.get("sessions_clear_after"),
            }
            if receipt["mode"] == "dry_run" and args.check_sessions:
                summary["preflight_sessions_clear"] = pre.get("sessions_clear")
                summary["active_sessions"] = (pre.get("sessions") or {}).get("active_sessions")
                summary["balance_cu"] = (pre.get("usage") or {}).get("balance_cu")
            print(json.dumps(summary, indent=2, sort_keys=True))
            if post.get("budget_exceeded") is True:
                print(
                    f"colab_dispatch WARNING: CU delta ({post.get('cu_delta')}) exceeded --max-cu-budget ({receipt.get('max_cu_budget')})",
                    file=sys.stderr,
                )
            for note in receipt.get("notes") or []:
                if not quiet:
                    print(f"colab_dispatch NOTE: {note}", file=sys.stderr)
            if receipt["mode"] == "dry_run" and args.check_sessions and not pre.get("sessions_clear"):
                return 3
            return 0
    except KeyboardInterrupt as exc:
        detail = f": {exc}" if str(exc) else ""
        print(
            f"colab_dispatch: interrupted{detail}. Check `python3 tools/colab_dispatch.py preflight` "
            "to confirm no Colab GPU session remains active.",
            file=sys.stderr,
        )
        return 130
    except ActiveSessionError as exc:
        print(f"colab_dispatch: {exc}", file=sys.stderr)
        return 3
    except ColabDispatchError as exc:
        print(f"colab_dispatch: {exc}", file=sys.stderr)
        return 2
    except (subprocess.TimeoutExpired, OSError) as exc:
        print(f"colab_dispatch: {_bounded_tail(str(exc), 400)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
