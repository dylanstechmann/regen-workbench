#!/usr/bin/env python3
"""Opt-in, pure-stdlib, receipt-generating Google Colab ADC dispatch wrapper.

Strictly manual CLI utility: NEVER exposed via tools/regen_mcp.py or
ResearchDesk. Uses the workspace's headless ``colab --auth adc`` CLI with
``COLAB_CLI_PUBLIC_API=0``, enforcing:

- Single-active-GPU preflight (fails closed if any other session is active).
- Explicit local upload allowlist plus .env/credential/symlink/traversal
  denylist and pre-upload secret content scanning (including archives).
- Named session lifecycle (new -> upload -> exec --timeout 0 -> download ->
  stop -s <session>) with automatic stop on exit/error and hard prohibition on
  ``stop --all``.
- Local wall-clock batch cap (<= 45 min) and CU balance/delta recording.
- Redacted JSON receipts and structure_compare.py-compatible list-shaped
  ``manifest.json`` verification/generation.

All outputs produced via Colab remain strictly bounded at
``evidence_tier_ceiling = "in_silico_or_synthetic_only"`` and
``scientific_review = "not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Callable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_ROOT = REPO_ROOT / "data"
DEFAULT_ALLOWED_UPLOAD_DIRS = ("studies", "examples", "notebooks", "tools", "data")
DEFAULT_COLAB_FALLBACK = Path.home() / ".local" / "bin" / "colab"

SCHEMA_ID = "regen-workbench/colab-dispatch/1"
SCHEMA_VERSION = 1
MAX_BATCH_TIMEOUT_MINUTES = 45.0
DEFAULT_MAX_CU_BUDGET = 80.0
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_SCAN_BYTES = 50 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_MANIFEST_ENTRY_BYTES = 50 * 1024 * 1024
MAX_TRANSCRIPT_CHARS = 8000
SCAN_CHUNK_BYTES = 1 << 20
SCAN_OVERLAP_CHARS = 512
SUPPORTED_GPUS = ("T4", "L4", "G4", "A100", "H100", "CPU")
HIGH_MEM_IGNORED_GPUS = frozenset({"L4"})
ARCHIVE_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")

SESSION_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}\Z")
HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
REMOTE_PATH_RE = re.compile(r"^/content(?:/[A-Za-z0-9._+-]+)+\Z")
ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

# Minimal environment allowlist forwarded to the colab CLI child process.
# Secret API keys (NVIDIA/JapanFold/OMTX/Modal/NGC/HF/GitHub/etc.) are NEVER forwarded.
SAFE_SUBPROCESS_ENV_KEYS = (
    "PATH",
    "HOME",
    "USER",
    "USERPROFILE",
    "SYSTEMROOT",
    "COMSPEC",
    "TEMP",
    "TMP",
    "APPDATA",
    "LOCALAPPDATA",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "XDG_CONFIG_HOME",
    "XDG_CACHE_HOME",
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
    re.compile(r"(?:^|[-_.])(?:secret|credential|apikey|api_key|private_key)(?:$|[-_.])", re.I),
)

SECRET_CONTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PEM private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("NVIDIA key", re.compile(r"\bnvapi-[A-Za-z0-9\-_]{20,}")),
    ("JapanFold key", re.compile(r"\bjf_(?:live|test)_[A-Za-z0-9]{16,}")),
    ("OMTX key", re.compile(r"\bomtx_[A-Za-z0-9\-_]{16,}")),
    ("Modal token", re.compile(r"\b(?:a[ks])-[A-Za-z0-9]{20,}")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("OpenAI/Anthropic key", re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{24,}|sk-ant-[A-Za-z0-9_\-]{24,})")),
    ("HuggingFace token", re.compile(r"\bhf_[A-Za-z0-9]{20,}")),
    ("S2 key", re.compile(r"\bs2k-[A-Za-z0-9]{20,}")),
    ("Jina key", re.compile(r"\bjina_[A-Za-z0-9]{20,}")),
    ("Firecrawl key", re.compile(r"\bfc-[0-9a-f]{16,}")),
    ("Brave key", re.compile(r"\bBSA[A-Za-z0-9_\-]{20,}")),
    ("NCBI key", re.compile(r"(?i)ncbi[^\n]{0,24}[0-9a-f]{32,36}")),
    ("ORCID secret", re.compile(r"(?i)orcid[^\n]{0,24}[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")),
    ("Credential URI", re.compile(r"postgres(?:ql)?(?:\+[a-z]+)?://[^:\s/]+:[^@\s]{3,}@", re.I)),
    (
        "Credential assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d)\b[\"']?\s*[:=]\s*[\"']?"
            r"(?!your|example|xxx|changeme|<|\$|\{|dummy|fake|placeholder)[A-Za-z0-9_\-/+=]{24,}"
        ),
    ),
)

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
    redacted = text
    for label, pattern in SECRET_CONTENT_PATTERNS:
        redacted = pattern.sub(f"[REDACTED:{label}]", redacted)
    return redacted


def _bounded_tail(text: str, limit: int = MAX_TRANSCRIPT_CHARS) -> str:
    cleaned = redact_secrets(text)
    if len(cleaned) <= limit:
        return cleaned
    return "...[truncated]...\n" + cleaned[-limit:]


def scrubbed_colab_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a minimal environment for ``colab --auth adc`` with ``COLAB_CLI_PUBLIC_API=0``."""
    source = os.environ if base_env is None else base_env
    env = {key: source[key] for key in SAFE_SUBPROCESS_ENV_KEYS if key in source}
    env["COLAB_CLI_PUBLIC_API"] = "0"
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
    fallback = Path.home() / ".local" / "bin" / "colab"
    if fallback.is_file():
        return str(fallback)
    if DEFAULT_COLAB_FALLBACK.is_file():
        return str(DEFAULT_COLAB_FALLBACK)
    raise ColabDispatchError(f"colab CLI binary not found on PATH or at {fallback}")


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


def _scan_line_for_secrets(line: str, label: str, line_no: int) -> None:
    ignore_generic = "SECRETS-GUARD-IGNORE" in line
    for rule_label, pattern in SECRET_CONTENT_PATTERNS:
        if ignore_generic and rule_label == "Credential assignment":
            continue
        if pattern.search(line):
            raise ColabDispatchError(
                f"blocked upload payload {label}:{line_no} matching secret rule '{rule_label}' (value withheld)"
            )


def scan_bytes_for_secrets(data: bytes, label: str) -> None:
    """Fail closed if known secret patterns appear in upload payloads (never prints values)."""
    if not data:
        return
    text = data.decode("utf-8", errors="ignore")
    for line_no, line in enumerate(text.splitlines(), start=1):
        _scan_line_for_secrets(line, label, line_no)


def _scan_stream_for_secrets(
    stream: BinaryIO,
    label: str,
    *,
    max_bytes: int,
    budget_label: str = "upload payload",
) -> int:
    """Stream-scan an entire file or archive member up to ``max_bytes``, failing closed if exceeded."""
    total = 0
    line_no = 1
    carry = ""
    while True:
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
        text = carry + chunk.decode("utf-8", errors="ignore")
        if "\n" in text:
            lines = text.split("\n")
            carry = lines.pop()
            for line in lines:
                _scan_line_for_secrets(line, label, line_no)
                line_no += 1
        else:
            # Binary or long newline-free line: scan the window and retain bounded overlap
            # so a secret straddling a chunk boundary is still caught.
            _scan_line_for_secrets(text, label, line_no)
            carry = text[-SCAN_OVERLAP_CHARS:] if len(text) > SCAN_OVERLAP_CHARS else text
    if carry:
        _scan_line_for_secrets(carry, label, line_no)
    return total


def _validate_archive_member_path(raw_name: str, archive_name: str, kind: str) -> PurePosixPath:
    if "\x00" in raw_name or "\\" in raw_name:
        raise ColabDispatchError(f"unsafe {kind} member path in {archive_name}: {raw_name!r}")
    member = PurePosixPath(raw_name)
    if member.is_absolute() or ".." in member.parts:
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


def _scan_archive_for_secrets(path: Path, *, max_uncompressed_bytes: int = MAX_ARCHIVE_SCAN_BYTES) -> None:
    lower = path.name.lower()
    if lower.endswith(".zip"):
        try:
            with zipfile.ZipFile(path, "r") as zf:
                scanned = 0
                for info in zf.infolist():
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
                    if info.is_dir():
                        continue
                    remaining = max_uncompressed_bytes - scanned
                    if info.file_size > remaining:
                        raise ColabDispatchError(
                            f"zip archive uncompressed size exceeds fail-closed scan budget "
                            f"({max_uncompressed_bytes} B): {path.name}!/{info.filename}"
                        )
                    with zf.open(info, "r") as member_fh:
                        scanned += _scan_stream_for_secrets(
                            member_fh,
                            f"{path.name}!/{info.filename}",
                            max_bytes=remaining,
                            budget_label="zip archive uncompressed payload",
                        )
        except zipfile.BadZipFile as exc:
            raise ColabDispatchError(f"invalid zip archive blocked from upload: {path.name}") from exc
    elif lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        try:
            with tarfile.open(path, "r:*") as tf:
                scanned = 0
                for member_info in tf.getmembers():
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
                        scanned += _scan_stream_for_secrets(
                            extracted,
                            f"{path.name}!/{member_info.name}",
                            max_bytes=remaining,
                            budget_label="tar archive uncompressed payload",
                        )
        except tarfile.TarError as exc:
            raise ColabDispatchError(f"invalid tar archive blocked from upload: {path.name}") from exc


def validate_upload_path(
    local_path: Path,
    *,
    repo_root: Path = REPO_ROOT,
    allowed_roots: Sequence[Path] | None = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> Path:
    """Validate that a local upload file is allowlisted, non-escaping, non-hidden, and secret-free."""
    raw = Path(local_path)
    if "\x00" in str(raw):
        raise ColabDispatchError("null byte in upload path")

    # Inspect basename and relative components before resolving so .env/secret names fail cleanly,
    # without falsely flagging dot-directories above allowed_roots (e.g. parent workspace paths).
    _check_forbidden_name(raw.name, f"upload path '{raw.name}'")
    if not raw.is_absolute():
        for part in raw.parts:
            if part in {"", "/", ".", ".."}:
                continue
            _check_forbidden_name(part, f"upload path '{raw}'")

    candidate = raw if raw.is_absolute() else (repo_root / raw)
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise ColabDispatchError(f"upload file does not exist: {local_path}") from exc

    if not resolved.is_file():
        raise ColabDispatchError(f"upload path must be a regular file: {local_path}")

    roots = (
        [p.resolve(strict=False) for p in allowed_roots]
        if allowed_roots is not None
        else [(repo_root / name).resolve(strict=False) for name in DEFAULT_ALLOWED_UPLOAD_DIRS]
    )
    matched_root: Path | None = None
    for root in roots:
        if resolved.is_relative_to(root):
            matched_root = root
            break
    if matched_root is None:
        raise ColabDispatchError(
            f"upload path escapes allowed roots ({', '.join(str(r) for r in roots)}): {local_path}"
        )

    rel_parts = resolved.relative_to(matched_root).parts
    for part in rel_parts:
        _check_forbidden_name(part, f"resolved upload path '{resolved.name}'")

    size = resolved.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ColabDispatchError(f"upload file must be 1..{max_bytes} bytes: {local_path} ({size} B)")

    if resolved.name.lower().endswith(ARCHIVE_SUFFIXES):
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
    if not local_rel or "\\" in local_rel or "\x00" in local_rel:
        raise ColabDispatchError(f"invalid local download path: {local_rel!r}")
    rel = PurePosixPath(local_rel)
    if rel.is_absolute() or ".." in rel.parts or any(p.startswith(".") for p in rel.parts):
        raise ColabDispatchError(f"download path must be a safe relative path inside run_dir: {local_rel!r}")
    if len(rel.parts) == 1 and rel.parts[0] in reserved_root_names:
        raise ColabDispatchError(
            f"download target collides with reserved dispatch artifact at output root: {local_rel!r}"
        )
    base = output_dir.resolve(strict=False)
    dest = (base / Path(*rel.parts)).resolve(strict=False)
    if not dest.is_relative_to(base) or dest == base:
        raise ColabDispatchError(f"download path escapes output directory: {local_rel!r}")
    return dest


def validate_output_dir(
    output_dir: Path,
    *,
    allowed_output_root: Path = DEFAULT_DATA_ROOT,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Ensure output directory stays strictly inside ``allowed_output_root`` (e.g. gitignored data/)."""
    if "\x00" in str(output_dir):
        raise ColabDispatchError("null byte in output directory path")
    root = allowed_output_root.resolve(strict=False)
    raw = output_dir if output_dir.is_absolute() else (repo_root / output_dir)
    if raw.is_symlink():
        raise ColabDispatchError(f"output directory must not be a symlink: {output_dir}")
    resolved = raw.resolve(strict=False)
    if not resolved.is_relative_to(root) or resolved == root:
        raise ColabDispatchError(f"output directory must be a subdirectory under {root}: {output_dir}")
    for part in resolved.relative_to(root).parts:
        if part.startswith("."):
            raise ColabDispatchError(f"hidden component blocked in output directory: {part!r}")
    return resolved


def validate_receipt_jsonl_path(
    receipt_jsonl: Path,
    *,
    allowed_output_root: Path = DEFAULT_DATA_ROOT,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Ensure an append-only receipt JSONL log stays strictly inside ``allowed_output_root``."""
    raw_str = str(receipt_jsonl)
    if "\x00" in raw_str:
        raise ColabDispatchError("null byte in receipt_jsonl path")
    root = allowed_output_root.resolve(strict=False)
    candidate = receipt_jsonl if receipt_jsonl.is_absolute() else (repo_root / receipt_jsonl)
    if candidate.is_symlink():
        raise ColabDispatchError(f"receipt_jsonl must not be a symlink: {receipt_jsonl}")
    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root) or resolved == root:
        raise ColabDispatchError(f"receipt_jsonl must be inside {root}: {receipt_jsonl}")
    for part in resolved.relative_to(root).parts:
        if part.startswith("."):
            raise ColabDispatchError(f"hidden component blocked in receipt_jsonl path: {part!r}")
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
    combined = _strip_ansi("\n".join(part for part in (stdout, stderr) if part)).strip()
    if not combined:
        raise ColabDispatchError("colab sessions returned empty output; refusing to assume GPU pool is clear")

    lines = [line.strip() for line in combined.splitlines() if line.strip()]
    bracketed = re.findall(r"\[([A-Za-z0-9][A-Za-z0-9._-]{0,63})\]", combined)
    active_names = [name for name in bracketed if name.lower() != "colab"]

    no_active_marker = any("no active sessions" in line.lower() for line in lines)
    if no_active_marker and not active_names:
        return {"sessions_clear": True, "active_sessions": [], "raw_lines": lines}

    if active_names:
        return {"sessions_clear": False, "active_sessions": sorted(set(active_names)), "raw_lines": lines}

    # Any non-empty response lacking the explicit 'No active sessions' marker is treated as active/unsafe.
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


def parse_runtime_probe(stdout: str, marker: str = "__COLAB_RUNTIME_PROBE__=") -> dict[str, Any] | None:
    """Extract JSON payload printed by ``RUNTIME_PROBE_CODE`` or workload telemetry."""
    for line in reversed(stdout.splitlines()):
        idx = line.find(marker)
        if idx != -1:
            try:
                parsed = json.loads(line[idx + len(marker):].strip())
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue
    return None


def _assert_no_stop_all(cmd: Sequence[str]) -> None:
    """Hard runtime invariant: NEVER allow ``stop --all`` to be constructed or invoked."""
    if "stop" in cmd and "--all" in cmd:
        raise ColabDispatchError("INTERNAL GUARDRAIL VIOLATION: 'colab stop --all' is strictly prohibited")


def build_colab_cmd(colab_bin: str, *subargs: str) -> list[str]:
    cmd = [colab_bin, "--auth", "adc", *subargs]
    _assert_no_stop_all(cmd)
    return cmd


def _default_runner(
    cmd: Sequence[str],
    *,
    env: dict[str, str],
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    _assert_no_stop_all(cmd)
    return subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        check=False,
    )


def preflight_check(
    colab_bin: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess[str]] = _default_runner,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Query ``sessions`` and ``usage`` without allocating any runtime."""
    run_env = scrubbed_colab_env() if env is None else env
    sess_cp = runner(build_colab_cmd(colab_bin, "sessions"), env=run_env, timeout=60)
    sessions = parse_sessions_output(sess_cp.stdout, sess_cp.stderr, sess_cp.returncode)

    usage_cp = runner(build_colab_cmd(colab_bin, "usage"), env=run_env, timeout=60)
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
        resolved = path.resolve(strict=True)
        if not resolved.is_file() or not resolved.is_relative_to(base):
            raise ColabDispatchError(f"manifest file must be a regular file inside {base}: {path}")
        rel = resolved.relative_to(base).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        entries.append({
            "path": rel,
            "sha256": sha256_file(resolved),
            "bytes": resolved.stat().st_size,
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
    manifest_path = base / manifest_name
    manifest_path.write_text(json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return manifest_path


def verify_structure_manifest(manifest_path: Path) -> dict[str, Any]:
    """Verify a list-shaped ``manifest.json`` using the exact rules of ``tools/structure_compare.py``."""
    try:
        resolved = manifest_path.resolve(strict=True)
    except OSError as exc:
        raise ColabDispatchError(f"manifest file does not exist: {manifest_path}") from exc
    if not resolved.is_file() or resolved.suffix.lower() != ".json":
        raise ColabDispatchError(f"manifest must be a regular .json file: {manifest_path}")
    manifest_size = resolved.stat().st_size
    if manifest_size == 0 or manifest_size > MAX_MANIFEST_BYTES:
        raise ColabDispatchError(
            f"manifest size must be between 1 and {MAX_MANIFEST_BYTES} bytes: {manifest_path}"
        )
    run_dir = resolved.parent
    try:
        contents = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ColabDispatchError(f"failed to parse manifest JSON {manifest_path}: {exc}") from exc
    if not isinstance(contents, dict):
        raise ColabDispatchError("manifest must be a JSON object")
    fields = [name for name in ("output_files", "files", "outputs", "structures") if name in contents]
    if len(fields) != 1:
        raise ColabDispatchError("manifest must declare exactly one output hash list")
    files = contents[fields[0]]
    if not isinstance(files, list) or not files:
        raise ColabDispatchError("manifest output hash list must be non-empty")
    checked = 0
    seen: set[Path] = set()
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ColabDispatchError("each manifest entry needs a relative string 'path'")
        rel = entry["path"]
        if not rel or "\\" in rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ColabDispatchError(f"invalid relative path in manifest: {rel!r}")
        try:
            target = (run_dir / rel).resolve(strict=True)
        except OSError as exc:
            raise ColabDispatchError(f"manifest entry missing on disk: {rel!r}") from exc
        if not target.is_relative_to(run_dir) or not target.is_file():
            raise ColabDispatchError(f"manifest entry resolves outside run directory: {rel!r}")
        if target in seen:
            raise ColabDispatchError(f"duplicate manifest entry: {rel!r}")
        seen.add(target)
        digest = entry.get("sha256")
        if not isinstance(digest, str) or not HEX64_RE.fullmatch(digest):
            raise ColabDispatchError(f"manifest entry lacks lowercase 64-hex sha256: {rel!r}")
        target_size = target.stat().st_size
        if target_size > MAX_MANIFEST_ENTRY_BYTES:
            raise ColabDispatchError(
                f"manifest entry exceeds the {MAX_MANIFEST_ENTRY_BYTES} byte limit: {rel!r}"
            )
        if "bytes" in entry and (type(entry["bytes"]) is not int or entry["bytes"] != target_size):
            raise ColabDispatchError(f"manifest byte size mismatch for {rel!r}")
        if sha256_file(target) != digest:
            raise ColabDispatchError(f"manifest SHA-256 mismatch for {rel!r}")
        checked += 1
    return {
        "manifest_path": str(resolved),
        "manifest_sha256": sha256_file(resolved),
        "output_field": fields[0],
        "files_verified": checked,
    }


def _parse_mapping_pair(spec: str, flag_name: str, *, split_right: bool = False) -> tuple[str, str]:
    if ":" not in spec:
        raise ColabDispatchError(f"{flag_name} must use SRC:DST syntax, got {spec!r}")
    src, dst = spec.rsplit(":", 1) if split_right else spec.split(":", 1)
    if not src.strip() or not dst.strip():
        raise ColabDispatchError(f"{flag_name} must specify both source and destination: {spec!r}")
    return src.strip(), dst.strip()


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
    repo_root: Path = REPO_ROOT,
    allowed_upload_roots: Sequence[Path] | None = None,
    allowed_output_root: Path = DEFAULT_DATA_ROOT,
    receipt_jsonl: Path | None = None,
    write_manifest: bool = True,
    runner: Callable[..., subprocess.CompletedProcess[str]] = _default_runner,
) -> dict[str, Any]:
    """Execute one bounded, receipted Colab session with fail-closed safety gates."""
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

    out_dir = validate_output_dir(output_dir, allowed_output_root=allowed_output_root, repo_root=repo_root)
    if (out_dir / "dispatch_receipt.json").exists():
        raise ColabDispatchError(
            f"output directory already contains dispatch_receipt.json; choose a fresh directory: {out_dir}"
        )
    validated_jsonl: Path | None = None
    if receipt_jsonl is not None:
        validated_jsonl = validate_receipt_jsonl_path(
            receipt_jsonl, allowed_output_root=allowed_output_root, repo_root=repo_root
        )
    validated_script = validate_upload_path(
        script_path, repo_root=repo_root, allowed_roots=allowed_upload_roots
    )

    validated_uploads: list[tuple[Path, str]] = []
    seen_remote_uploads: set[str] = set()
    for local_src, remote_dst in uploads:
        resolved_src = validate_upload_path(
            local_src, repo_root=repo_root, allowed_roots=allowed_upload_roots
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

    effective_high_mem = bool(high_mem and gpu_upper not in HIGH_MEM_IGNORED_GPUS)
    notes: list[str] = []
    if high_mem and gpu_upper in HIGH_MEM_IGNORED_GPUS:
        notes.append(f"--high-mem omitted for {gpu_upper} because Colab CLI ignores it for single-shape {gpu_upper} runtimes.")

    script_record = {
        "local_path": str(validated_script),
        "sha256": sha256_file(validated_script),
        "bytes": validated_script.stat().st_size,
    }
    upload_records = [
        {
            "local_path": str(src),
            "remote_path": remote,
            "sha256": sha256_file(src),
            "bytes": src.stat().st_size,
        }
        for src, remote in validated_uploads
    ]

    started_utc = utc_now()
    t0 = time.monotonic()
    run_env = scrubbed_colab_env()

    if dry_run:
        preflight: dict[str, Any] | None = None
        if check_sessions_in_dry_run:
            resolved_bin = resolve_colab_bin(colab_bin)
            preflight = preflight_check(resolved_bin, runner=runner, env=run_env)
        out_dir.mkdir(parents=True, exist_ok=True)
        receipt: dict[str, Any] = {
            "schema_id": SCHEMA_ID,
            "schema_version": SCHEMA_VERSION,
            "mode": "dry_run",
            "dispatch_status": "planned",
            "session_name": session,
            "requested_gpu": gpu_upper,
            "high_mem_requested": high_mem,
            "high_mem_effective": effective_high_mem,
            "batch_timeout_minutes": batch_timeout_minutes,
            "max_cu_budget": max_cu_budget,
            "started_utc": started_utc,
            "finished_utc": utc_now(),
            "elapsed_wall_seconds": round(time.monotonic() - t0, 3),
            "preflight": preflight,
            "postflight": None,
            "runtime_observed": None,
            "script": script_record,
            "uploaded_files": upload_records,
            "downloaded_files": [],
            "exec_exit_code": None,
            "stdout_tail": "",
            "stderr_tail": "",
            "notes": notes,
            "epistemic_boundaries": dict(EPISTEMIC_BOUNDARIES),
        }
        receipt_path = out_dir / "dispatch_receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        if validated_jsonl is not None:
            _append_jsonl(validated_jsonl, receipt)
        receipt["receipt_path"] = str(receipt_path)
        return receipt

    resolved_bin = resolve_colab_bin(colab_bin)
    preflight = preflight_check(resolved_bin, runner=runner, env=run_env)
    if not preflight["sessions_clear"]:
        active = preflight["sessions"].get("active_sessions") or ["unknown"]
        raise ActiveSessionError(
            f"Refusing to allocate Colab GPU: active session(s) detected ({', '.join(active)}). "
            "Wait until `colab --auth adc sessions` is empty; never call `stop --all`."
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    session_created = False
    runtime_observed: dict[str, Any] | None = None
    downloaded_records: list[dict[str, Any]] = []
    exec_exit_code: int | None = None
    stdout_tail = ""
    stderr_tail = ""
    run_error: str | None = None
    session_stopped = False
    stop_error: str | None = None
    postflight: dict[str, Any] | None = None

    try:
        new_args = ["new", "-s", session]
        if gpu_upper != "CPU":
            new_args.extend(["--gpu", gpu_upper])
        if effective_high_mem:
            new_args.append("--high-mem")
        new_cp = runner(build_colab_cmd(resolved_bin, *new_args), env=run_env, timeout=300)
        if new_cp.returncode != 0:
            raise ColabDispatchError(
                f"colab new failed (exit {new_cp.returncode}): {_bounded_tail(new_cp.stderr or new_cp.stdout, 500)}"
            )
        session_created = True

        # Capture runtime telemetry before executing user workload (via -f temp file, as `colab exec` uses -f).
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
                runtime_observed = parse_runtime_probe(probe_cp.stdout)
        except subprocess.TimeoutExpired:
            notes.append("pre-script runtime probe timed out after 120s; proceeding with workload.")
        finally:
            try:
                probe_path.unlink(missing_ok=True)
            except OSError:
                pass

        for local_src, remote_dst in validated_uploads:
            up_cp = runner(
                build_colab_cmd(resolved_bin, "upload", "-s", session, "--", str(local_src), remote_dst),
                env=run_env,
                timeout=300,
            )
            if up_cp.returncode != 0:
                raise ColabDispatchError(
                    f"colab upload failed for {local_src.name} -> {remote_dst} (exit {up_cp.returncode}): "
                    f"{_bounded_tail(up_cp.stderr or up_cp.stdout, 500)}"
                )

        try:
            exec_cp = runner(
                build_colab_cmd(
                    resolved_bin,
                    "exec",
                    "-s",
                    session,
                    "--timeout",
                    "0",
                    "-f",
                    str(validated_script),
                ),
                env=run_env,
                timeout=batch_timeout_minutes * 60.0,
            )
            exec_exit_code = exec_cp.returncode
            stdout_tail = _bounded_tail(exec_cp.stdout)
            stderr_tail = _bounded_tail(exec_cp.stderr)
            extra_runtime = parse_runtime_probe(exec_cp.stdout, "__COLAB_RUNTIME_OBSERVED__=")
            if extra_runtime:
                runtime_observed = {**(runtime_observed or {}), **extra_runtime}
            if exec_cp.returncode != 0:
                run_error = f"remote script exited with code {exec_cp.returncode}"
        except subprocess.TimeoutExpired as exc:
            exec_exit_code = 124
            out_txt = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err_txt = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            stdout_tail = _bounded_tail(out_txt)
            stderr_tail = _bounded_tail(err_txt)
            run_error = f"remote script exceeded local wall-clock cap ({batch_timeout_minutes} min)"

        # Attempt downloads even if script exited non-zero so partial diagnostics/checkpoints are recovered,
        # unless exec failed before producing files (missing remote files recorded cleanly in notes).
        out_dir_resolved = out_dir.resolve(strict=True)
        for remote_src, local_dest in validated_downloads:
            local_dest.parent.mkdir(parents=True, exist_ok=True)
            dl_cp = runner(
                build_colab_cmd(resolved_bin, "download", "-s", session, "--", remote_src, str(local_dest)),
                env=run_env,
                timeout=300,
            )
            if dl_cp.returncode == 0 and local_dest.exists():
                if local_dest.is_symlink():
                    msg = f"download produced symlink (blocked): {remote_src} -> {local_dest.name}"
                    notes.append(msg)
                    if run_error is None:
                        run_error = msg
                    continue
                resolved_dl = local_dest.resolve(strict=True)
                if not resolved_dl.is_relative_to(out_dir_resolved) or not resolved_dl.is_file():
                    msg = f"download target escaped output directory or is not a regular file: {local_dest.name}"
                    notes.append(msg)
                    if run_error is None:
                        run_error = msg
                    continue
                downloaded_records.append({
                    "remote_path": remote_src,
                    "local_path": str(resolved_dl),
                    "relative_path": resolved_dl.relative_to(out_dir_resolved).as_posix(),
                    "sha256": sha256_file(resolved_dl),
                    "bytes": resolved_dl.stat().st_size,
                })
            else:
                msg = f"download failed for {remote_src} -> {local_dest.name} (exit {dl_cp.returncode})"
                notes.append(msg)
                if run_error is None:
                    run_error = msg
    except Exception as exc:
        if run_error is None:
            run_error = str(exc)
        raise
    finally:
        if session_created:
            try:
                stop_cp = runner(
                    build_colab_cmd(resolved_bin, "stop", "-s", session),
                    env=run_env,
                    timeout=120,
                )
                if stop_cp.returncode == 0:
                    session_stopped = True
                else:
                    stop_error = f"colab stop failed (exit {stop_cp.returncode}): {_bounded_tail(stop_cp.stderr or stop_cp.stdout, 300)}"
            except Exception as exc:  # noqa: BLE001
                stop_error = f"colab stop raised {type(exc).__name__}: {exc}"

            try:
                postflight = preflight_check(resolved_bin, runner=runner, env=run_env)
            except Exception as exc:  # noqa: BLE001
                notes.append(f"postflight check failed: {exc}")
                if stop_error is None:
                    stop_error = f"postflight verification failed after colab stop: {exc}"
            else:
                if not postflight["sessions_clear"]:
                    active_after = postflight["sessions"].get("active_sessions") or [
                        f"active_assignments={postflight['usage'].get('active_assignments')}"
                    ]
                    msg = (
                        "postflight detected active Colab session/assignment remaining after stop: "
                        + ", ".join(active_after)
                    )
                    notes.append(msg)
                    if stop_error is None:
                        stop_error = msg

        start_cu = preflight["usage"].get("balance_cu")
        end_cu = postflight["usage"].get("balance_cu") if postflight else None
        cu_delta = round(start_cu - end_cu, 4) if (start_cu is not None and end_cu is not None) else None
        budget_exceeded = bool(cu_delta is not None and cu_delta > max_cu_budget)
        if budget_exceeded:
            notes.append(f"CU delta ({cu_delta}) exceeded configured max_cu_budget ({max_cu_budget}).")

        dispatch_status = "succeeded" if (run_error is None and stop_error is None) else "failed"
        receipt = {
            "schema_id": SCHEMA_ID,
            "schema_version": SCHEMA_VERSION,
            "mode": "live",
            "dispatch_status": dispatch_status,
            "error": run_error,
            "stop_error": stop_error,
            "session_name": session,
            "requested_gpu": gpu_upper,
            "high_mem_requested": high_mem,
            "high_mem_effective": effective_high_mem,
            "batch_timeout_minutes": batch_timeout_minutes,
            "max_cu_budget": max_cu_budget,
            "started_utc": started_utc,
            "finished_utc": utc_now(),
            "elapsed_wall_seconds": round(time.monotonic() - t0, 3),
            "preflight": preflight,
            "postflight": {
                "session_created": session_created,
                "session_stopped": session_stopped,
                "sessions_clear_after": postflight["sessions_clear"] if postflight else None,
                "end_usage": postflight["usage"] if postflight else None,
                "cu_delta": cu_delta,
                "budget_exceeded": budget_exceeded,
            },
            "runtime_observed": runtime_observed,
            "script": script_record,
            "uploaded_files": upload_records,
            "downloaded_files": downloaded_records,
            "exec_exit_code": exec_exit_code,
            "stdout_tail": stdout_tail,
            "stderr_tail": stderr_tail,
            "notes": notes,
            "epistemic_boundaries": dict(EPISTEMIC_BOUNDARIES),
        }
        manifest_path: Path | None = None
        manifest_sha256: str | None = None
        if write_manifest and downloaded_records:
            manifest_path = write_structure_manifest(
                out_dir,
                [Path(rec["local_path"]) for rec in downloaded_records],
                metadata={
                    "provider": "google_colab_adc",
                    "session_name": session,
                    "requested_gpu": gpu_upper,
                    "created_utc": receipt["finished_utc"],
                    "runtime_observed": runtime_observed,
                },
            )
            manifest_sha256 = sha256_file(manifest_path)
            receipt["manifest_path"] = str(manifest_path)
            receipt["manifest_sha256"] = manifest_sha256
        receipt_path = out_dir / "dispatch_receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        if validated_jsonl is not None:
            _append_jsonl(validated_jsonl, receipt)
        receipt["receipt_path"] = str(receipt_path)

    if run_error is not None or stop_error is not None:
        raise ColabDispatchError(run_error or stop_error or "Colab session failed")
    return receipt


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="colab_dispatch",
        description="Opt-in, receipt-generating Google Colab ADC dispatch CLI (manual use only).",
    )
    parser.add_argument("--colab-bin", help="Explicit path to colab CLI binary")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("preflight", help="Check active Colab sessions and CU balance without allocating a runtime")

    run_p = sub.add_parser("run", help="Run a bounded, receipted script on a named Colab runtime")
    run_p.add_argument("-s", "--session", required=True, help="Named Colab session (never --all)")
    run_p.add_argument("--gpu", default="T4", choices=SUPPORTED_GPUS, help="Accelerator type (default: T4)")
    run_p.add_argument("--high-mem", action="store_true", help="Request high-RAM shape (omitted automatically for L4)")
    run_p.add_argument("--script", required=True, type=Path, help="Local Python script to run via `colab exec --timeout 0 -f`")
    run_p.add_argument("--out", required=True, type=Path, help="Output directory under gitignored data/")
    run_p.add_argument("--upload", action="append", default=[], help="Repeatable LOCAL_PATH:/content/REMOTE_PATH")
    run_p.add_argument("--download", action="append", default=[], help="Repeatable /content/REMOTE_PATH:REL_LOCAL_PATH")
    run_p.add_argument(
        "--batch-timeout-minutes",
        type=float,
        default=MAX_BATCH_TIMEOUT_MINUTES,
        help=f"Hard local wall-clock timeout in minutes (<= {int(MAX_BATCH_TIMEOUT_MINUTES)})",
    )
    run_p.add_argument("--max-cu-budget", type=float, default=DEFAULT_MAX_CU_BUDGET, help="Recorded CU ceiling")
    run_p.add_argument("--receipt-jsonl", type=Path, help="Optional append-only JSONL receipt log path")
    run_p.add_argument("--no-manifest", action="store_true", help="Skip generating structure_compare.py manifest.json")
    run_p.add_argument("--dry-run", action="store_true", help="Validate paths and write a planned receipt (0 CU)")
    run_p.add_argument("--check-sessions", action="store_true", help="In --dry-run mode, also run preflight check")

    ver_p = sub.add_parser("verify-manifest", help="Verify a structure_compare.py-compatible list-shaped manifest.json")
    ver_p.add_argument("manifest", type=Path, help="Path to manifest.json")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            resolved_bin = resolve_colab_bin(args.colab_bin)
            info = preflight_check(resolved_bin)
            print(json.dumps(info, indent=2, sort_keys=True))
            return 0 if info["sessions_clear"] else 3

        if args.command == "verify-manifest":
            result = verify_structure_manifest(args.manifest)
            print(json.dumps(result, indent=2, sort_keys=True))
            return 0

        if args.command == "run":
            uploads = [
                (Path(src), dst)
                for src, dst in (_parse_mapping_pair(item, "--upload", split_right=True) for item in args.upload)
            ]
            downloads = [_parse_mapping_pair(item, "--download") for item in args.download]
            receipt = run_managed_session(
                session_name=args.session,
                gpu=args.gpu,
                script_path=args.script,
                output_dir=args.out,
                high_mem=args.high_mem,
                uploads=uploads,
                downloads=downloads,
                batch_timeout_minutes=args.batch_timeout_minutes,
                max_cu_budget=args.max_cu_budget,
                dry_run=args.dry_run,
                check_sessions_in_dry_run=args.check_sessions,
                colab_bin=args.colab_bin,
                receipt_jsonl=args.receipt_jsonl,
                write_manifest=not args.no_manifest,
            )
            print(json.dumps({
                "dispatch_status": receipt["dispatch_status"],
                "mode": receipt["mode"],
                "session_name": receipt["session_name"],
                "receipt_path": receipt.get("receipt_path"),
                "manifest_path": receipt.get("manifest_path"),
                "cu_delta": (receipt.get("postflight") or {}).get("cu_delta"),
                "sessions_clear_after": (receipt.get("postflight") or {}).get("sessions_clear_after"),
            }, indent=2, sort_keys=True))
            return 0
    except ActiveSessionError as exc:
        print(f"colab_dispatch: {exc}", file=sys.stderr)
        return 3
    except ColabDispatchError as exc:
        print(f"colab_dispatch: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
