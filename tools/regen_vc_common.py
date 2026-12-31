#!/usr/bin/env python3
"""Shared pure-stdlib defensive core for opt-in virtual-cell & hosted bio adapters.

AI-assisted personal hobby and learning prototype for ``regen-workbench``
(``settlement-007`` Phase 1B). Mirrors the fail-closed, bounded-I/O,
no-redirect, zero-credential-leak architecture of ``tools/regen_cellgemma.py``,
``tools/regen_nvidia.py``, and ``tools/regen_boltz2.py``.

Security & epistemic guarantees:
- Pure Python standard library only (Python 3.11 + 3.12 compatible; zero
  ``torch``, ``transformers``, ``anndata``, or external ML imports).
- Reads ONLY already-injected process ``os.environ`` variables; NEVER opens
  ``.env`` or any credential file on disk.
- Strict duplicate-key-rejecting, NaN/Inf-rejecting, depth- and node-bounded
  JSON decoding (8 MiB max request, 32 MiB max response, 1,000,000 JSON nodes,
  depth 64).
- Rejects host filesystem paths (workspace, home, Users, Windows drive paths)
  in request fields.
- Rejects non-HTTPS remote URLs; allows ``http://127.0.0.1``,
  ``http://localhost``, and ``http://[::1]`` ONLY when ``allow_loopback_http``
  is explicitly enabled for a local GPU route.
- Refuses HTTP redirects (``_NoRedirect``), blocks credential echo in raw or
  decoded responses, redacts secrets from all errors/status artifacts, and sets
  ``submission_unknown=True`` on 408/429/5xx/network failures.
- Confines atomic staging strictly under
  ``$REGEN_DATA/virtual_cells/<adapter>/<run_dir>`` (rejecting symlinks and
  existing directories) and writes provenance receipts under
  ``$REGEN_DATA/provenance/{time_ns}_{action}.json`` ONLY on real live
  invocations (never on offline ``validate`` / ``status`` / ``list``).
- Hard-stamps every manifest, status artifact, validation summary, and
  provenance receipt with ``evidence_tier="in_silico_or_synthetic_only"``,
  ``confirmatory_claim_allowed=False``,
  ``clinical_or_cosmetic_intervention_authorized=False``, and
  ``scientific_review="not_established_by_this_tool"``.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import math
import os
import re
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

EVIDENCE_TIER = "in_silico_or_synthetic_only"
SCIENTIFIC_REVIEW = "not_established_by_this_tool"

MAX_REQUEST_BYTES = 8 * 1024 * 1024
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_JSON_NODES = 1_000_000
MAX_JSON_DEPTH = 64
MAX_NEGATIVE_CONTROLS = 64

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

ADAPTER_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
GENE_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,31}$")
PROTEIN_AA_RE = re.compile(r"^[ACDEFGHIKLMNPQRSTVWYX]{2,4096}$")
WINDOWS_DRIVE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")

REQUIRED_CELL_CONTEXT_KEYS = frozenset({
    "species",
    "tissue",
    "cell_type",
    "donor_or_line_id",
})

_FORBIDDEN_HOST_PREFIXES = (
    "/" + "workspace" + "/",
    "/" + "home" + "/",
    "/" + "Users" + "/",
)
_FORBIDDEN_EXACT_PATHS = frozenset({
    "/" + "workspace",
    "/" + "home",
    "/" + "Users",
})


class VirtualCellError(RuntimeError):
    """A transport, endpoint, or response error carrying zero credential text."""

    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        submission_unknown: bool = False,
        remote_job_id: str | None = None,
        polls_completed: int | None = None,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.submission_unknown = submission_unknown
        self.remote_job_id = remote_job_id
        self.polls_completed = polls_completed


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def epistemic_stamp() -> dict[str, Any]:
    """Return the mandatory non-negotiable epistemic ceiling fields."""
    return {
        "evidence_tier": EVIDENCE_TIER,
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": SCIENTIFIC_REVIEW,
    }


def _json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key: {key!r}")
        out[key] = value
    return out


def _reject_json_constant(_value: str) -> None:
    raise ValueError("nonfinite JSON number")


def check_json_bounds(
    value: Any,
    *,
    max_nodes: int = MAX_JSON_NODES,
    max_depth: int = MAX_JSON_DEPTH,
    exc_type: type[Exception] = ValueError,
    label: str = "JSON payload",
) -> None:
    """Iteratively verify JSON node count, nesting depth, and finite floats."""
    pending: list[tuple[Any, int]] = [(value, 1)]
    visited = 0
    while pending:
        item, depth = pending.pop()
        visited += 1
        if visited > max_nodes:
            raise exc_type(f"{label} exceeds maximum JSON node limit ({max_nodes})")
        if depth > max_depth:
            raise exc_type(f"{label} exceeds maximum JSON nesting depth ({max_depth})")
        if isinstance(item, dict):
            next_depth = depth + 1
            for v in item.values():
                pending.append((v, next_depth))
        elif isinstance(item, list):
            next_depth = depth + 1
            for v in item:
                pending.append((v, next_depth))
        elif isinstance(item, float) and not math.isfinite(item):
            raise exc_type(f"{label} contains a nonfinite number")


def decode_json(
    blob: bytes,
    *,
    max_bytes: int | None = None,
    max_nodes: int = MAX_JSON_NODES,
    max_depth: int = MAX_JSON_DEPTH,
    exc_type: type[Exception] = ValueError,
    label: str = "JSON payload",
) -> Any:
    """Decode bounded UTF-8 JSON rejecting duplicate keys, NaN/Inf, and excessive depth/nodes."""
    if not isinstance(blob, (bytes, bytearray)):
        raise exc_type(f"{label} must be raw bytes")
    if max_bytes is not None and len(blob) > max_bytes:
        raise exc_type(f"{label} exceeds byte limit ({max_bytes} bytes)")
    try:
        parsed = json.loads(
            blob.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_json_pairs,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise exc_type(f"invalid bounded UTF-8 JSON ({label})") from exc
    check_json_bounds(
        parsed,
        max_nodes=max_nodes,
        max_depth=max_depth,
        exc_type=exc_type,
        label=label,
    )
    return parsed


def read_request_file(path: Path, *, max_bytes: int = MAX_REQUEST_BYTES) -> Any:
    """Read and strictly decode a regular non-symlink request JSON file."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
        raise ValueError(
            f"request must be a regular non-symlink JSON file of at most {max_bytes} bytes"
        )
    with path.open("rb") as handle:
        blob = handle.read(max_bytes + 1)
    if len(blob) > max_bytes:
        raise ValueError(
            f"request must be a regular non-symlink JSON file of at most {max_bytes} bytes"
        )
    return decode_json(blob, max_bytes=max_bytes, label="request")


def json_bytes(value: Any) -> bytes:
    """Serialize indented canonical UTF-8 JSON with LF line endings."""
    return (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def canonical_json_bytes(value: Any, *, max_bytes: int = MAX_REQUEST_BYTES) -> bytes:
    """Serialize compact canonical UTF-8 JSON enforcing finite values and byte bounds."""
    try:
        encoded = json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise ValueError("request is not finite JSON") from None
    if len(encoded) > max_bytes:
        raise ValueError(f"request exceeds the {max_bytes} byte limit")
    return encoded


def contains_host_path(text: str) -> bool:
    """Return True if text contains a host workspace, home, Users, or Windows drive path."""
    stripped = text.strip()
    if stripped in _FORBIDDEN_EXACT_PATHS:
        return True
    for prefix in _FORBIDDEN_HOST_PREFIXES:
        if prefix in text:
            return True
    for bare in _FORBIDDEN_EXACT_PATHS:
        if stripped.endswith(bare):
            return True
    if WINDOWS_DRIVE_RE.search(text):
        return True
    return False


def check_no_host_paths_recursive(obj: Any, prefix: str = "payload") -> None:
    """Iteratively reject host filesystem paths anywhere in a nested JSON structure."""
    pending: list[tuple[Any, str]] = [(obj, prefix)]
    while pending:
        item, path_label = pending.pop()
        if isinstance(item, str):
            if contains_host_path(item):
                raise ValueError(f"{path_label} must not contain host filesystem paths")
        elif isinstance(item, dict):
            for key, value in item.items():
                if isinstance(key, str) and contains_host_path(key):
                    raise ValueError(f"{path_label} key {key!r} must not contain host filesystem paths")
                pending.append((value, f"{path_label}.{key}"))
        elif isinstance(item, list):
            for idx, elem in enumerate(item):
                pending.append((elem, f"{path_label}[{idx}]"))


def check_string(value: Any, label: str, *, max_len: int = 256) -> str:
    """Validate a bounded, non-empty, control-char-free, host-path-free string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    stripped = value.strip()
    if len(stripped) > max_len:
        raise ValueError(f"{label} exceeds {max_len} characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in stripped):
        raise ValueError(f"{label} must not contain control characters")
    if contains_host_path(stripped):
        raise ValueError(f"{label} must not contain host filesystem paths")
    return stripped


def check_identifier(value: Any, label: str, *, max_len: int = 128) -> str:
    cleaned = check_string(value, label, max_len=max_len)
    if not IDENTIFIER_RE.fullmatch(cleaned):
        raise ValueError(f"{label} must be a short ASCII identifier")
    return cleaned


def check_repo(value: Any, label: str = "target_repo") -> str:
    cleaned = check_string(value, label, max_len=128)
    if not REPO_RE.fullmatch(cleaned):
        raise ValueError(f"{label} must be a valid repository identifier")
    return cleaned


def check_object(
    value: Any,
    label: str,
    required: frozenset[str],
    optional: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{label} must be a JSON object")
    missing = sorted(required - set(value))
    if missing:
        raise ValueError(f"{label} missing required fields: {', '.join(missing)}")
    extra = sorted(set(value) - (required | optional))
    if extra:
        raise ValueError(f"{label} contains unsupported fields: {', '.join(extra)}")
    return value


def check_int(value: Any, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer between {low} and {high}")
    return value


def check_float(value: Any, label: str, low: float, high: float) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not low <= float(value) <= high
    ):
        raise ValueError(f"{label} must be a finite number between {low} and {high}")
    return float(value)


def check_bool(value: Any, label: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{label} must be a boolean")
    return value


def check_smiles(value: Any, label: str) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 4096:
        raise ValueError(f"{label} must be a 1..4096 character SMILES string")
    if any(ord(ch) < 33 or ord(ch) > 126 for ch in value):
        raise ValueError(f"{label} must contain printable non-whitespace ASCII characters")
    if contains_host_path(value):
        raise ValueError(f"{label} must not contain host filesystem paths")
    return value


def check_protein_sequence(value: Any, label: str = "protein_sequence") -> str:
    if not isinstance(value, str) or not PROTEIN_AA_RE.fullmatch(value):
        raise ValueError(
            f"{label} must be 2..4096 standard amino-acid characters (A-Z / X)"
        )
    return value


def check_gene_list(
    value: Any,
    label: str,
    *,
    min_len: int = 1,
    max_len: int = 20_000,
) -> list[str]:
    if not isinstance(value, list) or not min_len <= len(value) <= max_len:
        raise ValueError(f"{label} must be a list of {min_len}..{max_len} unique gene symbols")
    seen: set[str] = set()
    canonical: list[str] = []
    for idx, gene in enumerate(value):
        if (
            not isinstance(gene, str)
            or not GENE_SYMBOL_RE.fullmatch(gene)
            or not any("A" <= c <= "Z" for c in gene)
        ):
            raise ValueError(
                f"{label}[{idx}] must be a valid uppercase human gene symbol (got {gene!r})"
            )
        if gene in seen:
            raise ValueError(f"{label} contains duplicate symbol {gene!r}")
        seen.add(gene)
        canonical.append(gene)
    return canonical


def check_string_list(
    value: Any,
    label: str,
    *,
    min_len: int = 1,
    max_len: int = 256,
    max_item_len: int = 256,
) -> list[str]:
    if not isinstance(value, list) or not min_len <= len(value) <= max_len:
        raise ValueError(f"{label} must contain {min_len}..{max_len} unique entries")
    seen: set[str] = set()
    canonical: list[str] = []
    for idx, entry in enumerate(value):
        item = check_string(entry, f"{label}[{idx}]", max_len=max_item_len)
        if item in seen:
            raise ValueError(f"{label} contains duplicate entry {item!r}")
        seen.add(item)
        canonical.append(item)
    return canonical


def check_cell_context(value: Any, label: str = "cell_context") -> dict[str, str]:
    ctx = check_object(value, label, REQUIRED_CELL_CONTEXT_KEYS)
    return {
        key: check_string(ctx[key], f"{label}.{key}", max_len=256)
        for key in sorted(REQUIRED_CELL_CONTEXT_KEYS)
    }


def check_negative_control_panel(
    value: Any,
    label: str = "negative_control_panel",
) -> list[str]:
    return check_string_list(
        value,
        label,
        min_len=1,
        max_len=MAX_NEGATIVE_CONTROLS,
        max_item_len=512,
    )


def validate_endpoint_url(
    url: object,
    env_name: str,
    *,
    allow_loopback_http: bool = False,
) -> str:
    """Validate an opt-in endpoint URL fail-closed."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError(f"{env_name} is not configured in the process environment")
    cleaned = url.strip()
    if len(cleaned) > 2048 or any(ord(ch) <= 32 or ord(ch) >= 127 for ch in cleaned):
        raise ValueError(f"{env_name} contains invalid characters")
    parsed = urlsplit(cleaned)
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"{env_name} must not contain embedded credentials")
    if parsed.fragment:
        raise ValueError(f"{env_name} must not contain a URL fragment")
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError(f"{env_name} must include a hostname")
    if parsed.scheme == "https":
        return cleaned
    if parsed.scheme == "http" and allow_loopback_http and hostname in LOOPBACK_HOSTS:
        return cleaned
    if allow_loopback_http:
        raise ValueError(
            f"{env_name} must use https:// for remote endpoints "
            "(http:// is allowed only for loopback 127.0.0.1 / localhost / [::1])"
        )
    raise ValueError(f"{env_name} must use https:// (remote HTTPS-only route)")


def validate_api_key(value: object, env_name: str) -> str:
    """Validate an API key header value without ever echoing it in exceptions."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{env_name} is not configured in the process environment")
    if any(ord(ch) < 32 or ord(ch) > 126 for ch in value):
        raise VirtualCellError(f"{env_name} contains unsafe header characters")
    key = value.strip()
    if any(ord(ch) < 33 or ord(ch) > 126 for ch in key):
        raise VirtualCellError(f"{env_name} contains unsafe header characters")
    return key


def resolve_endpoint_and_key(
    endpoint_env: str,
    key_env: str | None,
    *,
    allow_loopback_http: bool,
    require_key: bool = True,
    environ: Mapping[str, str] | None = None,
) -> tuple[str, str | None]:
    """Read endpoint URL and optional/required API key ONLY from process os.environ.

    NEVER reads ``.env`` or any credential file on disk.
    """
    env = os.environ if environ is None else environ
    endpoint = validate_endpoint_url(
        env.get(endpoint_env, ""),
        endpoint_env,
        allow_loopback_http=allow_loopback_http,
    )
    if key_env is None:
        return endpoint, None
    raw_key = env.get(key_env, "")
    if not require_key and (not isinstance(raw_key, str) or not raw_key.strip()):
        return endpoint, None
    key = validate_api_key(raw_key, key_env)
    return endpoint, key


def check_timeout(value: object, *, min_seconds: float = 1.0) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not min_seconds <= value <= 3600
    ):
        raise ValueError(f"timeout must be between {min_seconds:g} and 3600 seconds")
    return float(value)


def _decoded_contains_credential(value: Any, credential: str) -> bool:
    if not credential:
        return False
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if credential in item:
                return True
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return False


def _redact_secret(text: str, secret: str | None) -> str:
    if secret:
        text = text.replace(secret, "[redacted]")
    return text


def sanitize_endpoint_for_manifest(endpoint: str) -> str:
    """Strip query parameters and fragments before writing endpoint URLs to manifests."""
    parsed = urlsplit(endpoint)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _send_json(
    endpoint: str,
    *,
    method: str = "POST",
    encoded: bytes | None = None,
    api_key: str | None = None,
    key_env: str = "API_KEY",
    timeout: float = 600,
    min_timeout: float = 1.0,
    allow_loopback_http: bool = False,
    accepted_statuses: tuple[int, ...] = (200,),
    opener_factory=None,
    adapter_label: str = "virtual-cell",
    extra_headers: Mapping[str, str] | None = None,
) -> tuple[dict[str, Any], bytes, int]:
    """Send one bounded JSON POST or GET, refusing redirects and credential echoes."""
    if method not in ("GET", "POST"):
        raise ValueError("HTTP method must be GET or POST")
    validated_url = validate_endpoint_url(
        endpoint,
        f"{adapter_label} endpoint",
        allow_loopback_http=allow_loopback_http,
    )
    seconds = check_timeout(timeout, min_seconds=min_timeout)

    headers = {
        "Accept": "application/json",
        "User-Agent": "regen-workbench/0.1",
    }
    if extra_headers:
        for k, v in extra_headers.items():
            headers[k] = v

    checked_key: str | None = None
    if api_key is not None:
        checked_key = validate_api_key(api_key, key_env)
        headers["Authorization"] = f"Bearer {checked_key}"

    body: bytes | None = None
    if method == "POST":
        if not isinstance(encoded, bytes) or len(encoded) > MAX_REQUEST_BYTES:
            raise ValueError("encoded request must be bounded bytes")
        if checked_key and checked_key.encode("utf-8") in encoded:
            raise ValueError("request contains credential material")
        headers["Content-Type"] = "application/json"
        body = encoded
    elif encoded is not None:
        raise ValueError("GET requests must not include a request body")

    req = Request(validated_url, data=body, headers=headers, method=method)
    opener = build_opener(_NoRedirect()) if opener_factory is None else opener_factory()
    try:
        with opener.open(req, timeout=seconds) as response:
            status = int(getattr(response, "status", response.getcode()))
            if status not in accepted_statuses:
                uncertain = status in (202, 408, 429) or 500 <= status <= 599
                suffix = "; submission status is unknown" if uncertain else ""
                raise VirtualCellError(
                    f"{adapter_label} endpoint returned HTTP {status}{suffix}",
                    http_status=status,
                    submission_unknown=uncertain,
                )
            blob = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        code = int(exc.code)
        uncertain = code in (408, 429) or 500 <= code <= 599
        exc.close()
        suffix = "; submission status is unknown" if uncertain else ""
        raise VirtualCellError(
            f"{adapter_label} endpoint returned HTTP {code}{suffix}",
            http_status=code,
            submission_unknown=uncertain,
        ) from None
    except VirtualCellError:
        raise
    except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise VirtualCellError(
            f"{adapter_label} endpoint connection failed ({type(exc).__name__}); "
            "submission status is unknown",
            submission_unknown=True,
        ) from None

    if len(blob) > MAX_RESPONSE_BYTES:
        raise VirtualCellError(f"{adapter_label} endpoint response exceeds the 32 MiB limit")
    if checked_key and checked_key.encode("utf-8") in blob:
        raise VirtualCellError(f"{adapter_label} endpoint response contained credential material")
    result = decode_json(
        blob,
        max_bytes=MAX_RESPONSE_BYTES,
        exc_type=VirtualCellError,
        label=f"{adapter_label} response",
    )
    if not isinstance(result, dict):
        raise VirtualCellError(f"{adapter_label} endpoint returned an invalid result object")
    if checked_key and _decoded_contains_credential(result, checked_key):
        raise VirtualCellError(f"{adapter_label} endpoint response contained credential material")
    return result, blob, status


def resolve_data_root() -> Path:
    return Path(os.environ.get("REGEN_DATA", Path(__file__).resolve().parents[1] / "data"))


def resolve_destination(adapter_id: str, output_dir: Path | str) -> tuple[Path, Path]:
    """Confine output strictly to a new non-symlink directory under $REGEN_DATA/virtual_cells/<adapter>."""
    if not isinstance(adapter_id, str) or not ADAPTER_SLUG_RE.fullmatch(adapter_id):
        raise ValueError("adapter_id must be a safe lowercase slug")
    raw = Path(output_dir)
    if raw.is_symlink():
        raise ValueError(
            f"--out must be a new non-symlink directory under data/virtual_cells/{adapter_id}"
        )
    data_root = resolve_data_root()
    vc_root = data_root / "virtual_cells"
    if vc_root.is_symlink():
        raise ValueError("data/virtual_cells must not be a symlink")
    allowed_raw = vc_root / adapter_id
    if allowed_raw.is_symlink():
        raise ValueError(f"data/virtual_cells/{adapter_id} must not be a symlink")
    allowed_abs = Path(os.path.abspath(allowed_raw))
    raw_abs = Path(os.path.abspath(raw))
    try:
        unresolved_rel = raw_abs.relative_to(allowed_abs)
    except ValueError:
        raise ValueError(
            f"--out must be a new directory under {allowed_raw.resolve().as_posix()}"
        ) from None
    if not unresolved_rel.parts:
        raise ValueError(
            f"--out must be a new directory under {allowed_raw.resolve().as_posix()}"
        )
    probe = allowed_abs
    for part in unresolved_rel.parts:
        probe = probe / part
        if probe.is_symlink():
            raise ValueError("--out must not traverse a symlink under virtual_cells")
    allowed = allowed_raw.resolve()
    destination = raw.resolve()
    if destination == allowed or allowed not in destination.parents:
        raise ValueError(
            f"--out must be a new directory under {allowed.as_posix()}"
        )
    if destination.exists() or destination.is_symlink():
        raise ValueError("--out must not already exist")
    rel_parts = destination.relative_to(allowed).parts
    rprobe = allowed
    for part in rel_parts[:-1]:
        rprobe = rprobe / part
        if rprobe.is_symlink():
            raise ValueError("--out must not traverse a symlink under virtual_cells")
    return allowed, destination


def write_provenance_receipt(
    action: str,
    output_dir: Path,
    request_path: Path,
    *,
    adapter_id: str,
    model_id: str,
    provider: str,
    status: str,
    files: list[Path],
    http_status: int | None = None,
    extra_payload: Mapping[str, Any] | None = None,
) -> Path:
    """Write a provenance receipt under $REGEN_DATA/provenance/ using data-root-relative POSIX paths."""
    safe_action = re.sub(r"[^A-Za-z0-9._-]+", "-", action).strip("-") or "vc-predict"
    data_root = resolve_data_root()
    data_root_resolved = data_root.resolve()
    provenance = data_root / "provenance"
    provenance.mkdir(parents=True, exist_ok=True)
    outputs = []
    for path in files:
        blob = path.read_bytes()
        try:
            rel_path = path.resolve().relative_to(data_root_resolved).as_posix()
        except ValueError:
            rel_path = path.name
        outputs.append({
            "path": rel_path,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "bytes": len(blob),
        })
    try:
        run_rel = output_dir.resolve().relative_to(data_root_resolved).as_posix()
    except ValueError:
        run_rel = output_dir.name
    payload: dict[str, Any] = {
        "adapter_id": adapter_id,
        "provider": provider,
        "model": model_id,
        "status": status,
        "request_sha256": hashlib.sha256(request_path.read_bytes()).hexdigest(),
        "http_status": http_status,
        "run_name": output_dir.name,
        "run_path": run_rel,
        "receipt_origin": "run",
        **epistemic_stamp(),
    }
    if extra_payload:
        for k, v in extra_payload.items():
            if k not in payload:
                payload[k] = v
    check_no_host_paths_recursive(payload, "provenance.payload")
    record = {
        "action": safe_action,
        "when": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
        "outputs": outputs,
    }
    receipt_path = provenance / f"{time.time_ns()}_{safe_action}.json"
    receipt_path.write_bytes(json_bytes(record))
    return receipt_path


def stage_and_publish(
    *,
    adapter_id: str,
    model_id: str,
    provider: str,
    resolved_endpoint: str,
    resolved_key: str | None,
    encoded_request: bytes,
    canonical_request: dict[str, Any],
    output_dir: Path | str,
    action: str,
    execute_fn: Callable[[], tuple[dict[str, Any], bytes, int, dict[str, Any]]],
    interpretation: str,
    raw_already_verified: bool = False,
) -> dict[str, Any]:
    """Atomically stage, execute, publish manifest/status, and write provenance receipt."""
    if resolved_key and resolved_key.encode("utf-8") in encoded_request:
        raise ValueError("request contains credential material")

    sanitized_ep = sanitize_endpoint_for_manifest(resolved_endpoint)
    check_no_host_paths_recursive(sanitized_ep, "endpoint")

    allowed, destination = resolve_destination(adapter_id, output_dir)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{adapter_id}-staging-", dir=destination.parent))
    request_path = staging / "request.json"
    request_path.write_bytes(encoded_request)
    started = time.monotonic()
    published = False
    try:
        try:
            result, raw, http_status, summary_metrics = execute_fn()
            if not raw_already_verified:
                if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE_BYTES:
                    raise VirtualCellError(f"{adapter_id} endpoint response exceeds the 32 MiB limit")
                if resolved_key and resolved_key.encode("utf-8") in raw:
                    raise VirtualCellError(f"{adapter_id} endpoint response contained credential material")
                raw_decoded = decode_json(
                    raw,
                    max_bytes=MAX_RESPONSE_BYTES,
                    exc_type=VirtualCellError,
                    label=f"{adapter_id} response",
                )
                if raw_decoded != result:
                    raise VirtualCellError(f"{adapter_id} response bytes and decoded object do not agree")
                if resolved_key and _decoded_contains_credential(result, resolved_key):
                    raise VirtualCellError(f"{adapter_id} endpoint response contained credential material")

            manifest: dict[str, Any] = {
                "schema_version": 1,
                "adapter_id": adapter_id,
                "provider": provider,
                "model": model_id,
                "endpoint": sanitized_ep,
                "status": "complete",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "elapsed_wall_seconds": round(time.monotonic() - started, 3),
                "request_id": canonical_request["request_id"],
                "request_schema_version": canonical_request["schema_version"],
                "target_repo": canonical_request["target_repo"],
                "negative_control_panel": canonical_request["negative_control_panel"],
                "response_summary": summary_metrics,
                "request": {
                    "path": "request.json",
                    "sha256": hashlib.sha256(encoded_request).hexdigest(),
                    "bytes": len(encoded_request),
                },
                "response": {
                    "path": "response.json",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                },
                **epistemic_stamp(),
                "interpretation": interpretation,
            }
            try:
                check_no_host_paths_recursive(manifest, "manifest")
            except ValueError as exc:
                remote_job_id = summary_metrics.get("remote_job_id") if isinstance(summary_metrics, dict) else None
                polls_completed = summary_metrics.get("polls_completed") if isinstance(summary_metrics, dict) else None
                raise VirtualCellError(
                    str(exc),
                    http_status=http_status,
                    submission_unknown=False,
                    remote_job_id=remote_job_id if isinstance(remote_job_id, str) else None,
                    polls_completed=polls_completed if isinstance(polls_completed, int) else None,
                ) from None
        except VirtualCellError as exc:
            message = _redact_secret(str(exc), resolved_key)[:500]
            failure: dict[str, Any] = {
                "schema_version": 1,
                "adapter_id": adapter_id,
                "provider": provider,
                "model": model_id,
                "status": "unknown" if exc.submission_unknown else "failed",
                "http_status": exc.http_status,
                "message": message,
                "request_id": canonical_request["request_id"],
                "request_sha256": hashlib.sha256(encoded_request).hexdigest(),
                "elapsed_wall_seconds": round(time.monotonic() - started, 3),
                "submission_unknown": exc.submission_unknown,
                **epistemic_stamp(),
            }
            extra_receipt_payload: dict[str, Any] = {
                "request_id": canonical_request["request_id"],
            }
            if exc.remote_job_id is not None:
                failure["remote_job_id"] = exc.remote_job_id
                extra_receipt_payload["remote_job_id"] = exc.remote_job_id
            if exc.polls_completed is not None:
                failure["polls_completed"] = exc.polls_completed
                extra_receipt_payload["polls_completed"] = exc.polls_completed
            status_path = staging / "status.json"
            status_path.write_bytes(json_bytes(failure))
            staging.replace(destination)
            published = True
            write_provenance_receipt(
                action,
                destination,
                destination / "request.json",
                adapter_id=adapter_id,
                model_id=model_id,
                provider=provider,
                status=failure["status"],
                files=[destination / "request.json", destination / "status.json"],
                http_status=exc.http_status,
                extra_payload=extra_receipt_payload,
            )
            raise VirtualCellError(
                message,
                http_status=exc.http_status,
                submission_unknown=exc.submission_unknown,
                remote_job_id=exc.remote_job_id,
                polls_completed=exc.polls_completed,
            ) from None

        response_path = staging / "response.json"
        response_path.write_bytes(raw)
        manifest_path = staging / "manifest.json"
        manifest_path.write_bytes(json_bytes(manifest))
        staging.replace(destination)
        published = True
        final_files = [
            destination / "request.json",
            destination / "response.json",
            destination / "manifest.json",
        ]
        success_extra_payload: dict[str, Any] = {
            "request_id": canonical_request["request_id"],
        }
        if isinstance(summary_metrics, dict):
            if summary_metrics.get("remote_job_id") is not None:
                success_extra_payload["remote_job_id"] = summary_metrics["remote_job_id"]
            if summary_metrics.get("polls_completed") is not None:
                success_extra_payload["polls_completed"] = summary_metrics["polls_completed"]
        receipt = write_provenance_receipt(
            action,
            destination,
            final_files[0],
            adapter_id=adapter_id,
            model_id=model_id,
            provider=provider,
            status="complete",
            files=final_files,
            http_status=http_status,
            extra_payload=success_extra_payload,
        )
        return {
            "status": "complete",
            "adapter_id": adapter_id,
            "provider": provider,
            "model": model_id,
            "request_id": canonical_request["request_id"],
            "response_summary": summary_metrics,
            **epistemic_stamp(),
            "run_name": destination.name,
            "manifest_file": "manifest.json",
            "response_file": "response.json",
            "provenance_file": receipt.name,
            "manifest": str(destination / "manifest.json"),
            "response": str(destination / "response.json"),
            "provenance": str(receipt),
            "elapsed_wall_seconds": manifest["elapsed_wall_seconds"],
        }
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)
