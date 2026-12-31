#!/usr/bin/env python3
"""Opt-in CellGemma perturbation-screening request validator & endpoint adapter.

AI-assisted personal hobby and learning prototype for ``regen-workbench``.
Follows the strict fail-closed, bounded-I/O, no-redirect, zero-credential-leak
architecture of ``tools/regen_nvidia.py`` and ``tools/regen_boltz2.py``.

Security & epistemic guarantees:
- Pure Python standard library only (no torch/transformers/sglang imported).
- Opt-in CLI only (never exposed to MCP tools or Research Desk browser POST).
- Reads ONLY already-injected process environment variables
  (``CELLGEMMA_ENDPOINT_URL``, ``NVIDIA_API_KEY``, ``OMTX_API_KEY``); NEVER
  opens ``.env`` or any credential file on disk.
- Rejects non-HTTPS remote URLs (loopback ``http://127.0.0.1`` /
  ``http://localhost`` / ``http://[::1]`` permitted ONLY for ``local_sglang``).
- Uses ``_NoRedirect`` to refuse HTTP redirects; fails closed when endpoint or
  provider key is missing without writing artifacts or making network calls.
- Never echoes or persists credentials in errors, manifests, status files, or
  provenance receipts.
- Stamps every output with ``evidence_tier: "in_silico_or_synthetic_only"``,
  ``confirmatory_claim_allowed: false``,
  ``clinical_or_cosmetic_intervention_authorized: false``, and
  ``scientific_review: "not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SCHEMA_VERSION = "cellgemma-perturbation-request/1"
MODEL_ID = "google/cellgemma-e4b"
EVIDENCE_TIER = "in_silico_or_synthetic_only"
SCIENTIFIC_REVIEW = "not_established_by_this_tool"

MAX_REQUEST_BYTES = 8 * 1024 * 1024
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_JSON_NODES = 1_000_000
MAX_JSON_DEPTH = 64
MAX_GENES = 20_000
MAX_NEGATIVE_CONTROLS = 64
WINDOWS_DRIVE_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")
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

ALLOWED_PROVIDERS = ("local_sglang", "nvidia_nim", "omtx")
PROVIDER_KEY_ENV: dict[str, str | None] = {
    "local_sglang": None,
    "nvidia_nim": "NVIDIA_API_KEY",
    "omtx": "OMTX_API_KEY",
}
ALLOWED_PERTURBATION_TYPES = frozenset({
    "small_molecule",
    "crispr_ko",
    "crispr_a",
    "cytokine",
    "clinical_treatment",
})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
GENE_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9._-]{0,31}$")

REQUIRED_REQUEST_KEYS = frozenset({
    "schema_version",
    "request_id",
    "model",
    "perturbation_type",
    "perturbation_label",
    "cell_context",
    "genes",
    "decoder_dataset",
    "negative_control_panel",
    "target_repo",
})
OPTIONAL_REQUEST_KEYS = frozenset({
    "dose_or_condition",
    "notes",
})
REQUIRED_CELL_CONTEXT_KEYS = frozenset({
    "species",
    "tissue",
    "cell_type",
    "donor_or_line_id",
})


class CellGemmaError(RuntimeError):
    """A CellGemma transport or response error carrying zero credential text."""

    def __init__(
        self,
        message: str,
        *,
        http_status: int | None = None,
        submission_unknown: bool = False,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.submission_unknown = submission_unknown


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key: {key!r}")
        out[key] = value
    return out


def _reject_json_constant(_value: str) -> None:
    raise ValueError("nonfinite JSON number")


def _contains_host_path(text: str) -> bool:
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


def _check_no_host_paths_recursive(obj: Any, prefix: str = "payload") -> None:
    pending: list[tuple[Any, str]] = [(obj, prefix)]
    while pending:
        item, path_label = pending.pop()
        if isinstance(item, str):
            if _contains_host_path(item):
                raise ValueError(f"{path_label} must not contain host filesystem paths")
        elif isinstance(item, dict):
            for key, value in item.items():
                if isinstance(key, str) and _contains_host_path(key):
                    raise ValueError(f"{path_label} key {key!r} must not contain host filesystem paths")
                pending.append((value, f"{path_label}.{key}"))
        elif isinstance(item, list):
            for idx, elem in enumerate(item):
                pending.append((elem, f"{path_label}[{idx}]"))


def _check_json_bounds(
    value: Any,
    *,
    exc_type: type[Exception] = ValueError,
    label: str = "JSON payload",
) -> None:
    pending: list[tuple[Any, int]] = [(value, 1)]
    visited = 0
    while pending:
        item, depth = pending.pop()
        visited += 1
        if visited > MAX_JSON_NODES:
            raise exc_type(f"{label} exceeds maximum JSON node limit ({MAX_JSON_NODES})")
        if depth > MAX_JSON_DEPTH:
            raise exc_type(f"{label} exceeds maximum JSON nesting depth ({MAX_JSON_DEPTH})")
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


def _decode_json(blob: bytes) -> Any:
    try:
        parsed = json.loads(
            blob.decode("utf-8"),
            parse_constant=_reject_json_constant,
            object_pairs_hook=_json_pairs,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ValueError("invalid bounded UTF-8 JSON") from exc
    _check_json_bounds(parsed, exc_type=ValueError)
    return parsed


def _json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def _check_string(value: Any, label: str, *, max_len: int = 256) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    stripped = value.strip()
    if len(stripped) > max_len:
        raise ValueError(f"{label} exceeds {max_len} characters")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in stripped):
        raise ValueError(f"{label} must not contain control characters")
    if _contains_host_path(stripped):
        raise ValueError(f"{label} must not contain host filesystem paths")
    return stripped


def _object(value: Any, label: str, required: frozenset[str], optional: frozenset[str] = frozenset()) -> dict[str, Any]:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{label} must be a JSON object")
    missing = sorted(required - set(value))
    if missing:
        raise ValueError(f"{label} missing required fields: {', '.join(missing)}")
    extra = sorted(set(value) - (required | optional))
    if extra:
        raise ValueError(f"{label} contains unsupported fields: {', '.join(extra)}")
    return value


def validate_request(request: Any) -> bytes:
    """Strictly validate a bounded CellGemma perturbation request and return canonical bytes."""
    top = _object(request, "request", REQUIRED_REQUEST_KEYS, OPTIONAL_REQUEST_KEYS)

    if top["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")

    request_id = _check_string(top["request_id"], "request_id", max_len=128)
    if not IDENTIFIER_RE.fullmatch(request_id):
        raise ValueError("request_id must be a short ASCII identifier")

    if top["model"] != MODEL_ID:
        raise ValueError(f"model must be {MODEL_ID!r}")

    perturbation_type = top["perturbation_type"]
    if not isinstance(perturbation_type, str) or perturbation_type not in ALLOWED_PERTURBATION_TYPES:
        raise ValueError(
            f"perturbation_type must be one of {sorted(ALLOWED_PERTURBATION_TYPES)}"
        )

    perturbation_label = _check_string(top["perturbation_label"], "perturbation_label", max_len=256)
    decoder_dataset = _check_string(top["decoder_dataset"], "decoder_dataset", max_len=256)

    target_repo = _check_string(top["target_repo"], "target_repo", max_len=128)
    if not REPO_RE.fullmatch(target_repo):
        raise ValueError("target_repo must be a valid repository identifier")

    ctx = _object(top["cell_context"], "cell_context", REQUIRED_CELL_CONTEXT_KEYS)
    canonical_ctx = {
        key: _check_string(ctx[key], f"cell_context.{key}", max_len=256)
        for key in sorted(REQUIRED_CELL_CONTEXT_KEYS)
    }

    raw_genes = top["genes"]
    if not isinstance(raw_genes, list) or not 1 <= len(raw_genes) <= MAX_GENES:
        raise ValueError(f"genes must be a list of 1..{MAX_GENES} gene symbols")
    seen_genes: set[str] = set()
    canonical_genes: list[str] = []
    for idx, gene in enumerate(raw_genes):
        if not isinstance(gene, str) or not GENE_SYMBOL_RE.fullmatch(gene) or not any("A" <= c <= "Z" for c in gene):
            raise ValueError(
                f"genes[{idx}] must be a valid uppercase human gene symbol (got {gene!r})"
            )
        if gene in seen_genes:
            raise ValueError(f"genes contains duplicate symbol {gene!r}")
        seen_genes.add(gene)
        canonical_genes.append(gene)

    raw_controls = top["negative_control_panel"]
    if not isinstance(raw_controls, list) or not 1 <= len(raw_controls) <= MAX_NEGATIVE_CONTROLS:
        raise ValueError(
            f"negative_control_panel must contain 1..{MAX_NEGATIVE_CONTROLS} entries"
        )
    seen_controls: set[str] = set()
    canonical_controls: list[str] = []
    for idx, ctrl in enumerate(raw_controls):
        item = _check_string(ctrl, f"negative_control_panel[{idx}]", max_len=512)
        if item in seen_controls:
            raise ValueError(f"negative_control_panel contains duplicate entry {item!r}")
        seen_controls.add(item)
        canonical_controls.append(item)

    canonical: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "request_id": request_id,
        "model": MODEL_ID,
        "perturbation_type": perturbation_type,
        "perturbation_label": perturbation_label,
        "cell_context": canonical_ctx,
        "genes": canonical_genes,
        "decoder_dataset": decoder_dataset,
        "negative_control_panel": canonical_controls,
        "target_repo": target_repo,
    }
    if "dose_or_condition" in top:
        canonical["dose_or_condition"] = _check_string(
            top["dose_or_condition"], "dose_or_condition", max_len=256
        )
    if "notes" in top:
        canonical["notes"] = _check_string(top["notes"], "notes", max_len=2000)

    try:
        encoded = json.dumps(
            canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise ValueError("request is not finite JSON") from None
    if len(encoded) > MAX_REQUEST_BYTES:
        raise ValueError("request exceeds the 8 MiB limit")
    return encoded


def validate_endpoint_url(url: object, provider: str) -> str:
    """Validate an opt-in CellGemma endpoint URL fail-closed per provider."""
    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"provider must be one of {list(ALLOWED_PROVIDERS)}")
    if not isinstance(url, str) or not url.strip():
        raise ValueError("CELLGEMMA_ENDPOINT_URL is not configured in the process environment")
    cleaned = url.strip()
    if len(cleaned) > 2048 or any(ord(ch) <= 32 or ord(ch) >= 127 for ch in cleaned):
        raise ValueError("CELLGEMMA_ENDPOINT_URL contains invalid characters")
    parsed = urlsplit(cleaned)
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("CELLGEMMA_ENDPOINT_URL must not contain embedded credentials")
    if parsed.fragment:
        raise ValueError("CELLGEMMA_ENDPOINT_URL must not contain a URL fragment")
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError("CELLGEMMA_ENDPOINT_URL must include a hostname")
    if parsed.scheme == "https":
        return cleaned
    if parsed.scheme == "http" and provider == "local_sglang" and hostname in LOOPBACK_HOSTS:
        return cleaned
    raise ValueError(
        "CELLGEMMA_ENDPOINT_URL must use https:// for remote endpoints "
        "(http:// loopback is allowed only for --provider local_sglang)"
    )


def _validate_api_key(value: object, env_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{env_name} is not configured in the process environment")
    if any(ord(ch) < 32 or ord(ch) > 126 for ch in value):
        raise CellGemmaError(f"{env_name} contains unsafe header characters")
    key = value.strip()
    if any(ord(ch) < 33 or ord(ch) > 126 for ch in key):
        raise CellGemmaError(f"{env_name} contains unsafe header characters")
    return key


def resolve_provider_config(
    provider: str,
    *,
    environ: Mapping[str, str] | None = None,
) -> tuple[str, str | None]:
    """Read endpoint URL and optional provider API key ONLY from process os.environ.

    NEVER reads ``.env`` or any file on disk.
    """
    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"provider must be one of {list(ALLOWED_PROVIDERS)}")
    env = os.environ if environ is None else environ
    endpoint = validate_endpoint_url(env.get("CELLGEMMA_ENDPOINT_URL", ""), provider)
    key_env = PROVIDER_KEY_ENV[provider]
    if key_env is None:
        return endpoint, None
    key = _validate_api_key(env.get(key_env, ""), key_env)
    return endpoint, key


def _timeout(value: object) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 1 <= value <= 3600
    ):
        raise ValueError("timeout must be between 1 and 3600 seconds")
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


def _check_finite_json(value: Any) -> None:
    _check_json_bounds(
        value,
        exc_type=CellGemmaError,
        label="CellGemma endpoint response",
    )


def _redact_secret(text: str, secret: str | None) -> str:
    if secret:
        text = text.replace(secret, "[redacted]")
    return text


def _send(
    endpoint: str,
    encoded: bytes,
    api_key: str | None,
    timeout: float,
    *,
    provider: str,
    opener_factory=None,
) -> tuple[dict[str, Any], bytes]:
    """POST once to the validated CellGemma endpoint, refusing redirects and error bodies."""
    validated_url = validate_endpoint_url(endpoint, provider)
    seconds = _timeout(timeout)
    if not isinstance(encoded, bytes) or len(encoded) > MAX_REQUEST_BYTES:
        raise ValueError("encoded request must be bounded bytes")

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "regen-workbench/0.1",
    }
    if api_key is not None:
        key_env = PROVIDER_KEY_ENV.get(provider) or "API_KEY"
        checked_key = _validate_api_key(api_key, key_env)
        headers["Authorization"] = f"Bearer {checked_key}"
    else:
        checked_key = None

    req = Request(validated_url, data=encoded, headers=headers, method="POST")
    opener = build_opener(_NoRedirect()) if opener_factory is None else opener_factory()
    try:
        with opener.open(req, timeout=seconds) as response:
            status = getattr(response, "status", response.getcode())
            if status != 200:
                uncertain = status in (202, 408, 429) or 500 <= status <= 599
                suffix = "; submission status is unknown" if uncertain else ""
                raise CellGemmaError(
                    f"CellGemma {provider} endpoint returned HTTP {status}{suffix}",
                    http_status=status,
                    submission_unknown=uncertain,
                )
            blob = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        code = exc.code
        uncertain = code in (408, 429) or 500 <= code <= 599
        exc.close()
        suffix = "; submission status is unknown" if uncertain else ""
        raise CellGemmaError(
            f"CellGemma {provider} endpoint returned HTTP {code}{suffix}",
            http_status=code,
            submission_unknown=uncertain,
        ) from None
    except CellGemmaError:
        raise
    except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise CellGemmaError(
            f"CellGemma {provider} endpoint connection failed ({type(exc).__name__}); "
            "submission status is unknown",
            submission_unknown=True,
        ) from None

    if len(blob) > MAX_RESPONSE_BYTES:
        raise CellGemmaError("CellGemma endpoint response exceeds the 32 MiB limit")
    if checked_key and checked_key.encode("utf-8") in blob:
        raise CellGemmaError("CellGemma endpoint response contained credential material")
    try:
        result = _decode_json(blob)
    except ValueError:
        raise CellGemmaError("CellGemma endpoint returned invalid JSON") from None
    if not isinstance(result, dict):
        raise CellGemmaError("CellGemma endpoint returned an invalid result object")
    if checked_key and _decoded_contains_credential(result, checked_key):
        raise CellGemmaError("CellGemma endpoint response contained credential material")
    return result, blob


def validate_response(
    result: Any,
    canonical_request: dict[str, Any],
    *,
    _bounds_checked: bool = False,
) -> dict[str, Any]:
    """Validate bounded CellGemma endpoint response JSON without overclaiming."""
    if not isinstance(result, dict):
        raise CellGemmaError("CellGemma endpoint returned an invalid result object")
    if not _bounds_checked:
        _check_finite_json(result)

    req_id = canonical_request["request_id"]
    if result.get("request_id") not in (None, req_id):
        raise CellGemmaError("CellGemma response request_id does not match submission")
    if result.get("model") not in (None, MODEL_ID):
        raise CellGemmaError("CellGemma response model does not match google/cellgemma-e4b")

    predictions = result.get("predictions")
    if not isinstance(predictions, (dict, list)) or not predictions:
        raise CellGemmaError(
            "CellGemma response must contain a non-empty 'predictions' mapping or list"
        )
    if isinstance(predictions, dict):
        if len(predictions) > MAX_GENES:
            raise CellGemmaError("CellGemma response predictions exceed gene limit")
        for gene, score in predictions.items():
            if not isinstance(gene, str) or not GENE_SYMBOL_RE.fullmatch(gene):
                raise CellGemmaError(f"CellGemma response contains invalid gene key {gene!r}")
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
                raise CellGemmaError(f"CellGemma response contains invalid score for {gene!r}")
        pred_count = len(predictions)
    else:
        if len(predictions) > MAX_GENES:
            raise CellGemmaError("CellGemma response predictions exceed gene limit")
        for idx, row in enumerate(predictions):
            if not isinstance(row, dict):
                raise CellGemmaError(f"CellGemma response predictions[{idx}] must be an object")
            gene = row.get("gene")
            if not isinstance(gene, str) or not GENE_SYMBOL_RE.fullmatch(gene):
                raise CellGemmaError(f"CellGemma response predictions[{idx}] has invalid gene")
        pred_count = len(predictions)

    return {
        "prediction_count": pred_count,
        "decoder_dataset": result.get("decoder_dataset") or canonical_request["decoder_dataset"],
    }


def _destination(output_dir: object) -> tuple[Path, Path]:
    raw = Path(output_dir)
    if raw.is_symlink():
        raise ValueError(
            "--out must be a new non-symlink directory under data/virtual_cells/cellgemma"
        )
    data_root = Path(os.environ.get("REGEN_DATA", Path(__file__).resolve().parents[1] / "data"))
    vc_root = data_root / "virtual_cells"
    if vc_root.is_symlink():
        raise ValueError("data/virtual_cells must not be a symlink")
    allowed_raw = vc_root / "cellgemma"
    if allowed_raw.is_symlink():
        raise ValueError("data/virtual_cells/cellgemma must not be a symlink")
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
        raise ValueError(f"--out must be a new directory under {allowed.as_posix()}")
    if destination.exists() or destination.is_symlink():
        raise ValueError("--out must not already exist")
    return allowed, destination


def _receipt(
    output_dir: Path,
    request_path: Path,
    provider: str,
    status: str,
    files: list[Path],
    *,
    http_status: int | None = None,
    request_id: str | None = None,
) -> Path:
    data_root = Path(os.environ.get("REGEN_DATA", Path(__file__).resolve().parents[1] / "data"))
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
    if request_id is None:
        try:
            request_id = json.loads(request_path.read_bytes()).get("request_id")
        except (OSError, ValueError):
            request_id = None
    record = {
        "action": "cellgemma-predict",
        "when": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "provider": provider,
            "model": MODEL_ID,
            "status": status,
            "request_id": request_id,
            "request_sha256": hashlib.sha256(request_path.read_bytes()).hexdigest(),
            "http_status": http_status,
            "run_name": output_dir.name,
            "run_path": run_rel,
            "receipt_origin": "run",
            "evidence_tier": EVIDENCE_TIER,
            "confirmatory_claim_allowed": False,
            "clinical_or_cosmetic_intervention_authorized": False,
            "scientific_review": SCIENTIFIC_REVIEW,
        },
        "outputs": outputs,
    }
    path = provenance / f"{time.time_ns()}_cellgemma-predict.json"
    path.write_bytes(_json_bytes(record))
    return path


def predict(
    request: Any,
    output_dir: Path | str,
    *,
    provider: str = "local_sglang",
    endpoint: str | None = None,
    api_key: str | None = None,
    timeout: float = 600,
    environ: Mapping[str, str] | None = None,
    send=None,
    opener_factory=None,
) -> dict[str, Any]:
    """Submit one opt-in CellGemma perturbation request and atomically write receipts."""
    encoded = validate_request(request)
    canonical_request = json.loads(encoded.decode("utf-8"))
    seconds = _timeout(timeout)

    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"provider must be one of {list(ALLOWED_PROVIDERS)}")
    env = os.environ if environ is None else environ
    raw_endpoint = env.get("CELLGEMMA_ENDPOINT_URL", "") if endpoint is None else endpoint
    resolved_endpoint = validate_endpoint_url(raw_endpoint, provider)
    key_env = PROVIDER_KEY_ENV[provider]
    if key_env is not None:
        raw_key = env.get(key_env, "") if api_key is None else api_key
        resolved_key: str | None = _validate_api_key(raw_key, key_env)
    else:
        resolved_key = None

    if resolved_key and resolved_key.encode("utf-8") in encoded:
        raise ValueError("request contains credential material")

    parsed_ep = urlsplit(resolved_endpoint)
    sanitized_endpoint = f"{parsed_ep.scheme}://{parsed_ep.netloc}{parsed_ep.path}"
    _check_no_host_paths_recursive(sanitized_endpoint, "endpoint")

    allowed, destination = _destination(output_dir)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".cellgemma-staging-", dir=destination.parent))
    request_path = staging / "request.json"
    request_path.write_bytes(encoded)
    started = time.monotonic()
    published = False
    try:
        try:
            if send is not None:
                result, raw = send(resolved_endpoint, encoded, resolved_key, seconds)
                if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE_BYTES:
                    raise CellGemmaError("CellGemma endpoint response exceeds the 32 MiB limit")
                if resolved_key and resolved_key.encode("utf-8") in raw:
                    raise CellGemmaError("CellGemma endpoint response contained credential material")
                try:
                    raw_decoded = _decode_json(raw)
                except ValueError:
                    raise CellGemmaError("CellGemma endpoint returned invalid JSON") from None
                if raw_decoded != result:
                    raise CellGemmaError("CellGemma response bytes and decoded object do not agree")
                if resolved_key and _decoded_contains_credential(result, resolved_key):
                    raise CellGemmaError("CellGemma endpoint response contained credential material")
                validated = validate_response(result, canonical_request, _bounds_checked=True)
            else:
                result, raw = _send(
                    resolved_endpoint,
                    encoded,
                    resolved_key,
                    seconds,
                    provider=provider,
                    opener_factory=opener_factory,
                )
                validated = validate_response(result, canonical_request, _bounds_checked=True)
            manifest = {
                "schema_version": 1,
                "provider": provider,
                "model": MODEL_ID,
                "endpoint": sanitized_endpoint,
                "status": "complete",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "elapsed_wall_seconds": round(time.monotonic() - started, 3),
                "request_id": canonical_request["request_id"],
                "perturbation_type": canonical_request["perturbation_type"],
                "perturbation_label": canonical_request["perturbation_label"],
                "target_repo": canonical_request["target_repo"],
                "decoder_dataset": validated["decoder_dataset"],
                "gene_count_requested": len(canonical_request["genes"]),
                "prediction_count": validated["prediction_count"],
                "negative_control_panel": canonical_request["negative_control_panel"],
                "request": {
                    "path": "request.json",
                    "sha256": hashlib.sha256(encoded).hexdigest(),
                    "bytes": len(encoded),
                },
                "response": {
                    "path": "response.json",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                },
                "evidence_tier": EVIDENCE_TIER,
                "confirmatory_claim_allowed": False,
                "clinical_or_cosmetic_intervention_authorized": False,
                "scientific_review": SCIENTIFIC_REVIEW,
                "interpretation": (
                    "CellGemma residual-DEG / virtual-cell perturbation outputs are "
                    "in_silico_or_synthetic_only hypotheses. They require matched wet-lab "
                    "negative controls (including non-senescent inflammatory specificity "
                    "controls) and do not establish efficacy, safety, rejuvenation, or "
                    "clinical/cosmetic intervention readiness."
                ),
            }
            try:
                _check_no_host_paths_recursive(manifest, "manifest")
            except ValueError as exc:
                raise CellGemmaError(str(exc), http_status=200, submission_unknown=False) from None
        except CellGemmaError as exc:
            message = _redact_secret(str(exc), resolved_key)[:500]
            failure = {
                "schema_version": 1,
                "provider": provider,
                "model": MODEL_ID,
                "status": "unknown" if exc.submission_unknown else "failed",
                "http_status": exc.http_status,
                "message": message,
                "request_id": canonical_request["request_id"],
                "request_sha256": hashlib.sha256(encoded).hexdigest(),
                "elapsed_wall_seconds": round(time.monotonic() - started, 3),
                "submission_unknown": exc.submission_unknown,
                "evidence_tier": EVIDENCE_TIER,
                "confirmatory_claim_allowed": False,
                "clinical_or_cosmetic_intervention_authorized": False,
                "scientific_review": SCIENTIFIC_REVIEW,
            }
            status_path = staging / "status.json"
            status_path.write_bytes(_json_bytes(failure))
            staging.replace(destination)
            published = True
            _receipt(
                destination,
                destination / "request.json",
                provider,
                failure["status"],
                [destination / "request.json", destination / "status.json"],
                http_status=exc.http_status,
                request_id=canonical_request["request_id"],
            )
            raise CellGemmaError(
                message,
                http_status=exc.http_status,
                submission_unknown=exc.submission_unknown,
            ) from None

        response_path = staging / "response.json"
        response_path.write_bytes(raw)
        manifest_path = staging / "manifest.json"
        manifest_path.write_bytes(_json_bytes(manifest))
        staging.replace(destination)
        published = True
        final_files = [
            destination / "request.json",
            destination / "response.json",
            destination / "manifest.json",
        ]
        receipt = _receipt(
            destination,
            final_files[0],
            provider,
            "complete",
            final_files,
            http_status=200,
            request_id=canonical_request["request_id"],
        )
        return {
            "status": "complete",
            "provider": provider,
            "model": MODEL_ID,
            "request_id": canonical_request["request_id"],
            "prediction_count": validated["prediction_count"],
            "evidence_tier": EVIDENCE_TIER,
            "confirmatory_claim_allowed": False,
            "clinical_or_cosmetic_intervention_authorized": False,
            "scientific_review": SCIENTIFIC_REVIEW,
            "manifest": str(destination / "manifest.json"),
            "response": str(destination / "response.json"),
            "provenance": str(receipt),
            "elapsed_wall_seconds": manifest["elapsed_wall_seconds"],
        }
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def _read_request_file(path: Path) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_REQUEST_BYTES:
        raise ValueError("request must be a regular JSON file of at most 8 MiB")
    with path.open("rb") as handle:
        blob = handle.read(MAX_REQUEST_BYTES + 1)
    if len(blob) > MAX_REQUEST_BYTES:
        raise ValueError("request must be a regular JSON file of at most 8 MiB")
    return _decode_json(blob)


def validate_file(path: Path) -> dict[str, Any]:
    """Offline deterministic validation + canonical SHA-256 summary for a request JSON file."""
    raw_request = _read_request_file(path)
    encoded = validate_request(raw_request)
    canonical = json.loads(encoded.decode("utf-8"))
    return {
        "status": "valid",
        "schema_version": canonical["schema_version"],
        "request_id": canonical["request_id"],
        "model": canonical["model"],
        "perturbation_type": canonical["perturbation_type"],
        "perturbation_label": canonical["perturbation_label"],
        "target_repo": canonical["target_repo"],
        "decoder_dataset": canonical["decoder_dataset"],
        "gene_count": len(canonical["genes"]),
        "negative_control_count": len(canonical["negative_control_panel"]),
        "canonical_bytes": len(encoded),
        "canonical_sha256": hashlib.sha256(encoded).hexdigest(),
        "evidence_tier": EVIDENCE_TIER,
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": SCIENTIFIC_REVIEW,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regen cellgemma",
        description=(
            "Validate or submit bounded opt-in CellGemma perturbation-screening "
            "requests (in_silico_or_synthetic_only; reads process os.environ only)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a CellGemma request JSON file offline.")
    p_val.add_argument("request", type=Path)

    p_pred = sub.add_parser(
        "predict",
        help="Submit one explicit opt-in CellGemma request to a configured endpoint.",
    )
    p_pred.add_argument("request", type=Path)
    p_pred.add_argument(
        "--provider",
        choices=list(ALLOWED_PROVIDERS),
        default="local_sglang",
        help="Endpoint provider route (default: local_sglang).",
    )
    p_pred.add_argument("--out", required=True, type=Path)
    p_pred.add_argument("--timeout", type=float, default=600)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "validate":
            summary = validate_file(args.request)
        else:
            request = _read_request_file(args.request)
            summary = predict(
                request,
                args.out,
                provider=args.provider,
                timeout=args.timeout,
            )
    except (ValueError, CellGemmaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if args.command == "predict" and isinstance(exc, CellGemmaError):
            status_artifact = args.out / "status.json"
            if status_artifact.is_file():
                print(f"status artifact: {status_artifact}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
