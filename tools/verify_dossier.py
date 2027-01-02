#!/usr/bin/env python3
"""Verify an exported ResearchDesk dossier archive without the workstation that made it.

The verifier uses only the Python standard library so a reviewer can run it in a
clean environment. It answers four separate questions and never merges them:

* ``bytes_verified``   — do the archived members match the inventory hashes?
* ``ancestry_resolved`` — does every archived file resolve to a declared source
  manifest or receipt entry carried inside the same archive?
* ``scientific_lineage`` — do the archived research revisions still hash to what they
  declare, do frozen-plan pins resolve to revisions inside the archive, is each
  holdout-access ledger an unbroken hash chain, and does the recorded claim state
  recompute from the archived records? It needs ``frozen_evaluation.py`` beside this
  file (also standard library only); without it the status is ``not_checked``.
* ``scientific_review`` — always ``not_established_by_this_tool``. A hash match
  is not a reviewed result.

Verification never reruns an analysis. It validates and surfaces any rerun specs the
reproduction plan declares, and can bind a supplied ``rerun_check.py`` report as a separate
reproduction status; that bound status is still not scientific review. Without a bound report,
``reproduction`` reports ``not_attempted``. Rerun-spec validation and report binding need
``rerun_check.py`` plus its sibling ``archive_collector.py`` beside this verifier; if a
compatible ``rerun_check.py`` (one exposing ``validate_record_spec``) is not loaded, the
rerun-spec status is ``not_checked``.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import math
import re
import sys
import zipfile
import zlib
from pathlib import Path, PurePosixPath


def _sibling_module(name: str):
    """Import ``name`` from beside this file, or return None.

    ``python -I`` (the isolated mode a careful reviewer uses on an untrusted archive)
    leaves this file's directory off ``sys.path``, so a plain import would quietly turn
    the lineage check into ``not_checked``. Loading the exact sibling path avoids that
    without searching the working directory.
    """
    try:
        return importlib.import_module(name)
    except ImportError:
        pass
    path = Path(__file__).resolve().with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:  # a broken sibling must not take the integrity checks down with it
        sys.modules.pop(name, None)
        return None
    return module


# The lineage checks live beside this file; the verifier still runs without them.
_fe = _sibling_module("frozen_evaluation")
_rc = _sibling_module("rerun_check")
if _rc is not None and not callable(getattr(_rc, "validate_record_spec", None)):
    _rc = None

MAX_MEMBER_BYTES = 20_000_000
MAX_TOTAL_BYTES = 100_000_000
MAX_MEMBERS = 20_000
MAX_RERUN_SPECS = 16
MAX_RERUN_SPEC_ISSUES = 200
MAX_RERUN_SPEC_ISSUE_CHARS = 500
MAX_RERUN_REPORT_BYTES = 4_000_000
RERUN_STATUSES = ("reproduced_exact", "reproduced_within_tolerance", "not_reproduced", "could_not_run")
REQUIRED_DOCUMENTS = ("archive-index.json", "dossier.json", "research_records.json", "research_dossier.md")
STATUS_NOT_REVIEWED = "not_established_by_this_tool"
DESK_FETCH_RECEIPT_NAME = re.compile(r"[0-9]{19}_desk-fetch\.json")
DESK_SNAPSHOT_PROVIDER = re.compile(r"[a-z][a-z0-9-]{0,63}")
RERUN_PINNED_PATH = re.compile(r"rerun/[0-9a-f]{32}/(?:input|receipt)/[^/]+")


class DossierVerificationError(ValueError):
    """Raised when the archive cannot be read safely enough to report on."""


def _unsafe_member_reason(name: str) -> str | None:
    """Reject names that could escape an extraction directory or hide a duplicate."""
    if not name or name.endswith("/"):
        return "empty or directory entry"
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        return "control character in archive path"
    if "\\" in name:
        return "backslash in archive path"
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return "absolute archive path"
    parts = PurePosixPath(name).parts
    if any(part in {"..", "."} for part in parts):
        return "relative traversal segment"
    if PurePosixPath(name).as_posix() != name:
        # "./a.md" and "a//b.md" resolve to a different member than they spell, so a
        # consumer could silently read one file while the inventory names another.
        return "non-canonical archive path"
    if any(part.strip() != part for part in parts):
        return "leading or trailing whitespace in a path segment"
    return None


def _member_is_symlink(info: zipfile.ZipInfo) -> bool:
    return (info.external_attr >> 16) & 0o170000 == 0o120000


def _structure_errors(index: dict, dossier: dict, plan: dict | None) -> list[str]:
    """Check the documents' shape in pure Python so no schema library is needed."""
    errors = []
    if index.get("schema_version") != 1:
        errors.append("archive-index.json schema_version must be 1")
    if not isinstance(index.get("files"), list) or not index["files"]:
        errors.append("archive-index.json must list at least one file")
    else:
        for position, row in enumerate(index["files"]):
            if not isinstance(row, dict):
                errors.append(f"archive-index.json files[{position}] must be an object")
                continue
            if not isinstance(row.get("path"), str) or not row["path"]:
                errors.append(f"archive-index.json files[{position}] needs a path")
            if not isinstance(row.get("sha256"), str) or len(row.get("sha256", "")) != 64:
                errors.append(f"archive-index.json files[{position}] needs a 64-character sha256")
            if not isinstance(row.get("bytes"), int) or row["bytes"] < 0:
                errors.append(f"archive-index.json files[{position}] needs a byte count")
    if "excluded" in index:
        excluded = index["excluded"]
        if not isinstance(excluded, list) or not all(
                isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("path", "kind", "reason"))
                for row in excluded):
            errors.append("archive-index.json excluded must be a list of objects with path, kind and reason")
        elif index.get("complete") is True and excluded:
            errors.append("archive-index.json claims to be complete but lists excluded source files")
        elif index.get("complete") is False and not excluded:
            errors.append("archive-index.json claims to be incomplete but lists no excluded source file")
    for field in ("blueprint", "campaigns", "runs", "linked_research", "exported_utc"):
        if field not in dossier:
            errors.append(f"dossier.json is missing {field}")
    if not isinstance(dossier.get("linked_research"), dict):
        errors.append("dossier.json linked_research must be an object")
    elif not all(isinstance(dossier["linked_research"].get(key), list) for key in ("experiments", "model_bundles")):
        errors.append("dossier.json linked_research needs experiments and model_bundles lists")
    if plan is not None:
        schema_version = plan.get("schema_version")
        if isinstance(schema_version, bool) or schema_version != 1:
            errors.append("reproduction-plan.json schema_version must be 1")
        for field in ("workbench_revision", "python_version", "declared_dependencies", "commands",
                      "inputs", "expected_outputs", "limits"):
            if field not in plan:
                errors.append(f"reproduction-plan.json is missing {field}")
        if "rerun_specs" in plan:
            rerun_specs = plan["rerun_specs"]
            if not isinstance(rerun_specs, list):
                errors.append("reproduction-plan.json rerun_specs must be a list")
            else:
                if len(rerun_specs) > MAX_RERUN_SPECS:
                    errors.append(
                        f"reproduction-plan.json has more than {MAX_RERUN_SPECS} rerun specs"
                    )
                if _rc is not None:
                    for position, spec in enumerate(rerun_specs[:MAX_RERUN_SPECS]):
                        try:
                            _rc.validate_record_spec(spec)
                        except _rc.RerunError as exc:
                            errors.append(
                                f"reproduction-plan.json rerun_specs[{position}] is invalid: {exc}"
                            )
        if "rerun_spec_issues" in plan:
            issues = plan["rerun_spec_issues"]
            if not isinstance(issues, list):
                errors.append("reproduction-plan.json rerun_spec_issues must be a list")
            elif len(issues) > MAX_RERUN_SPEC_ISSUES:
                errors.append(
                    f"reproduction-plan.json rerun_spec_issues has more than {MAX_RERUN_SPEC_ISSUES} entries"
                )
            else:
                for position, issue in enumerate(issues):
                    if (not isinstance(issue, dict)
                            or set(issue) != {"revision_id", "field", "kind", "detail"}):
                        errors.append(
                            f"reproduction-plan.json rerun_spec_issues[{position}] must be an object with "
                            "exactly revision_id, field, kind, detail"
                        )
                        continue
                    if not all(
                        isinstance(issue[key], str) and issue[key]
                        and len(issue[key]) <= MAX_RERUN_SPEC_ISSUE_CHARS
                        for key in ("revision_id", "field", "kind", "detail")
                    ):
                        errors.append(
                            f"reproduction-plan.json rerun_spec_issues[{position}] fields must be "
                            f"non-empty strings up to {MAX_RERUN_SPEC_ISSUE_CHARS} characters"
                        )
                        continue
                    if issue["field"] not in {"input", "receipt", "spec"}:
                        errors.append(
                            f"reproduction-plan.json rerun_spec_issues[{position}] field must be "
                            "input, receipt or spec"
                        )
    return errors


def _read_bounded_member(
    archive: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    remaining_budget: int,
) -> bytes:
    if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
        raise DossierVerificationError(
            f"unsupported compression method ({info.compress_type}) for archive member: {info.filename}"
        )
    if info.file_size < 0 or info.file_size > MAX_MEMBER_BYTES:
        raise DossierVerificationError(
            f"archive member exceeds the {MAX_MEMBER_BYTES} byte limit: {info.filename}"
        )
    if info.file_size > remaining_budget:
        raise DossierVerificationError("archive members exceed the uncompressed total byte budget")
    chunks: list[bytes] = []
    total = 0
    try:
        with archive.open(info, "r") as source:
            while chunk := source.read(65536):
                total += len(chunk)
                if total > MAX_MEMBER_BYTES:
                    raise DossierVerificationError(
                        f"archive member exceeds the {MAX_MEMBER_BYTES} byte limit: {info.filename}"
                    )
                if total > remaining_budget:
                    raise DossierVerificationError(
                        "archive members exceed the uncompressed total byte budget"
                    )
                if total > info.file_size:
                    raise DossierVerificationError(
                        f"archive member uncompressed bytes exceed declared size: {info.filename}"
                    )
                chunks.append(chunk)
    except DossierVerificationError:
        raise
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, OSError) as exc:
        raise DossierVerificationError(
            f"archive member could not be read safely ({info.filename}): {type(exc).__name__}"
        ) from exc
    return b"".join(chunks)


def _finite_json_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"non-finite JSON number {token}")
    return value


def _ensure_finite_json_numbers(value) -> None:
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, float):
            if not math.isfinite(item):
                raise ValueError("rerun report contains a non-finite number")
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)


def _read_json(
    archive: zipfile.ZipFile,
    members: dict[str, zipfile.ZipInfo],
    name: str,
    errors: list[str],
    *,
    remaining_budget: list[int],
    cached_blobs: dict[str, bytes],
) -> dict | None:
    info = members.get(name)
    if info is None:
        errors.append(f"required document is missing: {name}")
        return None
    try:
        blob = cached_blobs.get(name)
        if blob is None:
            blob = _read_bounded_member(archive, info, remaining_budget[0])
            remaining_budget[0] -= len(blob)
            cached_blobs[name] = blob
        return json.loads(blob.decode("utf-8"), parse_float=_finite_json_float)
    except DossierVerificationError as exc:
        if "uncompressed total byte budget" in str(exc):
            raise
        errors.append(str(exc))
    except RecursionError:
        errors.append(f"{name} is not readable JSON: nested too deeply")
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        errors.append(f"{name} is not readable JSON: {exc}")
    return None


def _declared_ancestry(dossier: dict, plan: dict | None) -> dict[str, str]:
    """Map archive paths to the hash their source manifest, receipt or plan declares."""
    declared: dict[str, str] = {}
    linked = dossier.get("linked_research") or {}
    for group in ("experiments", "model_bundles"):
        for item in linked.get(group) or []:
            for file in item.get("files") or []:
                path, digest = file.get("archive_path"), file.get("sha256")
                if isinstance(path, str) and isinstance(digest, str):
                    declared[path] = digest
    for item in (plan or {}).get("inputs") or []:
        path, digest = item.get("archive_path"), item.get("sha256")
        if isinstance(path, str) and isinstance(digest, str):
            declared.setdefault(path, digest)
    return declared


def _expected_run_source_declarations(dossier: dict) -> tuple[dict[str, list[dict]], list[str]]:
    """Reconstruct snapshot declarations from the original run results, not their lineage summary."""
    expected: dict[str, list[dict]] = {}
    problems = []
    runs = dossier.get("runs")
    if not isinstance(runs, list):
        return expected, ["dossier runs must be a list to reconstruct run-source lineage"]
    for run in runs:
        if not isinstance(run, dict):
            problems.append("dossier run entries must be objects to reconstruct run-source lineage")
            continue
        kind = run.get("kind")
        if kind not in {"search", "compound", "neighbors"}:
            continue
        run_id = run.get("id")
        if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
            problems.append(f"run-source result has an invalid run ID: {run_id!r}")
            continue
        if run_id in expected:
            problems.append(f"dossier contains duplicate snapshot-capable run ID: {run_id}")
            continue
        result = run.get("result") if isinstance(run.get("result"), dict) else {}
        declarations = []
        if kind == "search":
            source_rows = result.get("providers", [])
            if not isinstance(source_rows, list):
                problems.append(f"run {run_id} search result providers must be a list")
                source_rows = []
            rows = [item for item in source_rows if isinstance(item, dict) and item.get("status") == "ok"]
            for item in rows:
                if item.get("receipt") is None:
                    continue
                if not isinstance(item.get("receipt"), str):
                    problems.append(f"run {run_id} has a malformed non-string receipt declaration")
                declarations.append({key: item.get(key) for key in ("provider", "file", "sha256", "receipt")})
        else:
            source_rows = result.get("snapshots", [])
            if not isinstance(source_rows, list):
                problems.append(f"run {run_id} {kind} result snapshots must be a list")
                source_rows = []
            for item in source_rows:
                if isinstance(item, dict) and isinstance(item.get("file"), str):
                    if item.get("receipt") is None:
                        continue
                    if not isinstance(item.get("receipt"), str):
                        problems.append(f"run {run_id} has a malformed non-string receipt declaration")
                    declarations.append({
                        "provider": PurePosixPath(item["file"]).stem,
                        **{key: item.get(key) for key in ("file", "sha256", "receipt")},
                    })
        expected[run_id] = declarations
    return expected, problems


def _run_source_lineage(dossier: dict, results: dict[str, dict]) -> dict:
    """Independently bind run-result declarations, receipts and same-run archived snapshots.

    Historical output paths are data, never filesystem locations to open. Only their final
    basename is compared with the snapshot already archived beneath the declared run ID.
    """
    expected, problems = _expected_run_source_declarations(dossier)
    declaration = dossier.get("run_source_lineage")
    if declaration is None:
        for run_id, declarations in expected.items():
            if declarations:
                problems.append(f"run {run_id} has run-result snapshot declarations but its lineage is omitted")
        if problems:
            return {"status": "unresolved", "availability": "unavailable", "runs": [],
                    "problems": problems, "detail": "Run-result declarations are missing required lineage."}
        return {"status": "not_declared", "availability": "unavailable", "runs": [], "problems": [],
                "detail": "This legacy dossier has no Desk snapshot receipt declarations to verify."}
    rows = []
    if (not isinstance(declaration, dict) or declaration.get("schema_version") != 1
            or not isinstance(declaration.get("runs"), list)):
        return {"status": "unresolved", "availability": "unavailable", "runs": [],
                "problems": problems + ["run_source_lineage must be schema 1 with a runs list"]}
    seen_runs = set()
    declared_snapshot_count = 0
    for run_row in declaration["runs"]:
        if not isinstance(run_row, dict):
            problems.append("run_source_lineage run entries must be objects")
            continue
        run_id = run_row.get("run_id")
        output_row = {"run_id": run_id, "status": "unresolved", "snapshots": []}
        rows.append(output_row)
        if (not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id)
                or run_id not in expected or run_id in seen_runs):
            problems.append(f"run-source lineage has an unexpected, invalid or duplicate run ID: {run_id!r}")
            continue
        seen_runs.add(run_id)
        expected_declarations = expected[run_id]
        expects_declaration = bool(expected_declarations)
        if run_row.get("declaration_status") == "not_declared":
            if expects_declaration:
                problems.append(f"run {run_id} falsely claims not_declared despite original snapshot declarations")
            elif run_row.get("lineage_status") != "unavailable" or run_row.get("snapshots") != []:
                problems.append(f"run {run_id} has an inconsistent not-declared lineage record")
            else:
                output_row["status"] = "unavailable"
            continue
        if not expects_declaration:
            problems.append(f"run {run_id} declares lineage absent from the original run result")
            continue
        if run_row.get("declaration_status") != "declared" or not isinstance(run_row.get("snapshots"), list):
            problems.append(f"run {run_id} has an invalid source-lineage declaration")
            continue

        expected_by_provider = {}
        for expected_snapshot in expected_declarations:
            provider = expected_snapshot.get("provider")
            if not isinstance(provider, str):
                problems.append(f"run {run_id} original snapshot provider is not a string")
            elif provider in expected_by_provider:
                problems.append(f"run {run_id} original run result declares duplicate provider: {provider}")
            else:
                expected_by_provider[provider] = expected_snapshot
        snapshots = run_row["snapshots"]
        actual_providers = [item.get("provider") if isinstance(item, dict) else None for item in snapshots]
        comparable_actual = [provider for provider in actual_providers if isinstance(provider, str)]
        if (len(comparable_actual) != len(actual_providers)
                or sorted(comparable_actual) != sorted(expected_by_provider)):
            problems.append(f"run {run_id} lineage provider coverage does not match its original run result")

        for snapshot in snapshots:
            declared_snapshot_count += 1
            checked = {"provider": snapshot.get("provider") if isinstance(snapshot, dict) else None,
                       "status": "unresolved", "problems": []}
            output_row["snapshots"].append(checked)

            def fail(message):
                checked["problems"].append(message)
                problems.append(f"run {run_id}: {message}")

            if not isinstance(snapshot, dict):
                fail("snapshot lineage entries must be objects")
                continue
            provider = snapshot.get("provider")
            if not isinstance(provider, str) or not DESK_SNAPSHOT_PROVIDER.fullmatch(provider):
                fail("provider is not a canonical Desk snapshot provider")
                continue
            original = expected_by_provider.get(provider)
            if original is None:
                fail("snapshot provider is not declared by the original run result")
                continue
            original_digest = original.get("sha256")
            original_receipt = original.get("receipt")
            original_canonical = (
                original.get("file") == f"{provider}.json"
                and isinstance(original_digest, str) and re.fullmatch(r"[a-f0-9]{64}", original_digest)
                and isinstance(original_receipt, str) and DESK_FETCH_RECEIPT_NAME.fullmatch(original_receipt)
            )
            if not original_canonical:
                fail("original run-result snapshot/receipt declaration is not canonical")
            if snapshot.get("declared_snapshot_sha256") != original_digest:
                fail("lineage snapshot digest does not match the original run-result declaration")
            expected_receipt_name = original_receipt if isinstance(original_receipt, str) else None
            if snapshot.get("declared_receipt_name") != expected_receipt_name:
                fail("lineage receipt name does not match the original run-result declaration")

            snapshot_path = snapshot.get("archived_snapshot_path")
            receipt_path = snapshot.get("archived_receipt_path")
            receipt_name = snapshot.get("declared_receipt_name")
            expected_snapshot = f"runs/{run_id}/{provider}.json"
            if snapshot_path != expected_snapshot:
                fail("archived snapshot path does not resolve by provider basename within the declared run")
                continue
            if (not isinstance(receipt_name, str) or not DESK_FETCH_RECEIPT_NAME.fullmatch(receipt_name)
                    or receipt_path != f"run-source-lineage/{run_id}/{receipt_name}"):
                fail("archived receipt path is not a canonical desk-fetch receipt within the declared run")
                continue
            snapshot_result = results.get(snapshot_path)
            receipt_result = results.get(receipt_path)
            if not snapshot_result or not snapshot_result.get("present"):
                fail("archived redacted snapshot is missing")
                continue
            if not receipt_result or not receipt_result.get("present"):
                fail("archived desk-fetch receipt is missing")
                continue
            snapshot_digest = snapshot_result.get("sha256")
            receipt_digest = receipt_result.get("sha256")
            if snapshot.get("archived_snapshot_sha256") != snapshot_digest:
                fail("declared archived snapshot digest does not match recomputed archived bytes")
            if original_digest != snapshot_digest:
                fail("original run-result snapshot digest does not match the archived redacted snapshot")
            if snapshot.get("archived_receipt_sha256") != receipt_digest:
                fail("declared archived receipt digest does not match recomputed archived bytes")
            try:
                receipt = json.loads(archive_bytes_for_lineage(receipt_result).decode("utf-8"),
                                     parse_float=_finite_json_float)
            except (UnicodeDecodeError, json.JSONDecodeError, KeyError, RecursionError, ValueError):
                fail("archived desk-fetch receipt is not readable UTF-8 JSON")
                continue
            if not isinstance(receipt, dict) or receipt.get("action") != "desk-fetch":
                fail("archived receipt action is not desk-fetch")
                continue
            payload = receipt.get("payload")
            if not isinstance(payload, dict) or payload.get("run_id") != run_id:
                fail("receipt payload.run_id does not match the declaration")
            if not isinstance(payload, dict) or payload.get("provider") != provider:
                fail("receipt payload.provider does not match the declaration")
            outputs = receipt.get("outputs")
            if not isinstance(outputs, list) or len(outputs) != 1 or not isinstance(outputs[0], dict):
                fail("desk-fetch receipt must have exactly one output")
                continue
            output = outputs[0]
            historical_path = output.get("path")
            if not isinstance(historical_path, str) or not historical_path:
                fail("desk-fetch receipt output has no historical basename")
                continue
            basename = historical_path.replace("\\", "/").rsplit("/", 1)[-1]
            if basename != f"{provider}.json":
                fail("receipt output basename does not match the declared run snapshot")
                continue
            if output.get("missing") is True or output.get("sha256") != snapshot_digest:
                fail("receipt output digest does not identify the archived redacted snapshot")
                continue
            if not checked["problems"]:
                checked["status"] = "resolved"
        if output_row["snapshots"] and all(item["status"] == "resolved" for item in output_row["snapshots"]):
            output_row["status"] = "resolved"
        elif output_row["status"] != "unavailable":
            output_row["status"] = "unresolved"
    for run_id in sorted(set(expected) - seen_runs):
        problems.append(f"run {run_id} is omitted from run-source lineage coverage")
    status = ("unresolved" if problems or any(row["status"] == "unresolved" for row in rows)
              else ("resolved" if declared_snapshot_count else "not_declared"))
    return {"status": status, "availability": "available" if declared_snapshot_count else "unavailable",
            "runs": rows, "problems": problems}


def archive_bytes_for_lineage(result: dict) -> bytes:
    """Return retained bytes supplied by the caller's bounded archive read."""
    return result["archived_bytes"]


def _lineage(
    archive: zipfile.ZipFile,
    members: dict,
    *,
    remaining_budget: list[int] | None = None,
    cached_blobs: dict[str, bytes] | None = None,
) -> dict:
    """Check the archived research revisions without the Desk that wrote them."""
    if "research_records.json" not in members:
        return {"status": "not_applicable", "n_records": 0, "freezes": [], "problems": []}
    if _fe is None:
        return {"status": "not_checked", "n_records": None, "freezes": [], "problems": [],
                "detail": "frozen_evaluation.py was not found next to the verifier (or could not be "
                          "loaded), so research revisions were not re-hashed."}
    budget = remaining_budget if remaining_budget is not None else [MAX_TOTAL_BYTES]
    cache = cached_blobs if cached_blobs is not None else {}
    try:
        blob = cache.get("research_records.json")
        if blob is None:
            blob = _read_bounded_member(archive, members["research_records.json"], budget[0])
            budget[0] -= len(blob)
            cache["research_records.json"] = blob
        payload = json.loads(blob.decode("utf-8"), parse_float=_finite_json_float)
        records = payload["records"]
        if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
            raise ValueError("records must be a list of objects")
    except DossierVerificationError as exc:
        if "uncompressed total byte budget" in str(exc):
            raise
        return {"status": "unresolved", "n_records": 0, "freezes": [],
                "problems": [f"research_records.json is not readable: {exc}"]}
    except RecursionError:
        return {"status": "unresolved", "n_records": 0, "freezes": [],
                "problems": ["research_records.json is not readable: nested too deeply"]}
    except (KeyError, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"status": "unresolved", "n_records": 0, "freezes": [],
                "problems": [f"research_records.json is not readable: {exc}"]}

    problems, local = [], []
    for item in records:
        item = dict(item)
        try:
            recomputed = _fe.record_hash(item["record_type"], item["title"], item["content"])
        except (KeyError, TypeError, ValueError):
            recomputed = None
        item["content_integrity_valid"] = recomputed is not None and recomputed == item.get("content_sha256")
        if not item["content_integrity_valid"]:
            problems.append(f"research revision {item.get('revision_id')} does not hash to its declared "
                            "content_sha256")
        local.append(item)
    by_id = {item.get("revision_id"): item for item in local}
    freezes = []
    for freeze in (item for item in local if item.get("record_type") == "plan_freeze"):
        identifier = freeze.get("revision_id")
        row = {"revision_id": identifier, "pins_resolve": True, "claim_status": None,
               "claim_status_matches_export": None}
        try:
            pins = freeze["content"]["pins"]
            wanted = [(pins["plan"], "analysis_plan"), (pins["question"], "question"),
                      *[(pin, "dataset_card") for pin in pins["datasets"]]]
            for pin, record_type in wanted:
                found = by_id.get(pin["revision_id"])
                if found is None or found.get("record_type") != record_type:
                    row["pins_resolve"] = False
                    problems.append(f"freeze {identifier} pins {record_type} {pin['revision_id']}, which is "
                                    "absent from the archive")
                elif found["content_sha256"] != pin["content_sha256"] or not found["content_integrity_valid"]:
                    row["pins_resolve"] = False
                    problems.append(f"freeze {identifier} pins {record_type} {pin['revision_id']}, whose "
                                    "archived content differs from the pinned hash")
            split = freeze["content"]["split"]
            expected = _fe._canonical_sha256({key: split[key] for key in (
                "grouping_unit", "development_group_ids", "final_test_group_ids")})
            if split.get("split_sha256") != expected:
                problems.append(f"freeze {identifier} split does not hash to its declared split_sha256")
            events = [item for item in local if item.get("record_type") == "holdout_access"
                      and item.get("content", {}).get("freeze_revision_id") == identifier]
            bindings = [item for item in local if item.get("record_type") == "evaluation_binding"
                        and item.get("content", {}).get("freeze_revision_id") == identifier]
            for item in bindings:
                if item["content"].get("freeze_content_sha256") != freeze["content_sha256"]:
                    problems.append(f"binding {item.get('revision_id')} is bound to different freeze content")
            assessment = _fe.assess_freeze(freeze, events, bindings)
            row["claim_status"] = assessment["claim_status"]
            row["ledger_chain_valid"] = assessment["ledger"]["chain_valid"]
            for problem in assessment["ledger"]["chain_problems"]:
                problems.append(f"freeze {identifier} ledger: {problem}")
            exported = freeze.get("freeze_assessment")
            if isinstance(exported, dict):
                row["claim_status_matches_export"] = (
                    exported.get("claim_status") == assessment["claim_status"]
                    and exported.get("record_supports_confirmatory_claim")
                    == assessment["record_supports_confirmatory_claim"])
                if not row["claim_status_matches_export"]:
                    problems.append(f"freeze {identifier} exported claim state "
                                    f"{exported.get('claim_status')!r} differs from the recomputed "
                                    f"{assessment['claim_status']!r}")
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            row["pins_resolve"] = False
            problems.append(f"freeze {identifier} could not be checked: {exc!r}")
        freezes.append(row)
    status = "unresolved" if problems else ("resolved" if freezes or local else "no_research_records")
    return {"status": status, "n_records": len(local), "freezes": freezes, "problems": problems}


def _rerun_specs_report(plan: dict | None, members: dict, results: dict[str, dict]) -> dict:
    """Validate the plan's portable rerun specs and bind any archived input or receipt bytes."""
    block = {"status": "not_declared", "count": 0, "specs": [], "problems": [], "issues": []}
    if not isinstance(plan, dict):
        return block
    raw_issues = plan.get("rerun_spec_issues")
    if isinstance(raw_issues, list):
        block["issues"] = list(raw_issues)
    if "rerun_specs" not in plan:
        if block["issues"]:
            block["status"] = "incomplete"
        return block
    declared = plan.get("rerun_specs")
    if not isinstance(declared, list):
        block["status"] = "invalid"
        return block
    block["count"] = len(declared)
    if not declared:
        if block["issues"]:
            block["status"] = "incomplete"
        return block
    if _rc is None:
        block["status"] = "not_checked"
        block["detail"] = (
            "a compatible rerun_check.py (with validate_record_spec) was not found next to the "
            "verifier (or could not be loaded), so declared rerun specs were not validated."
        )
        return block

    specs = []
    problems = []
    invalid = False
    for position, raw_spec in enumerate(declared[:MAX_RERUN_SPECS]):
        try:
            spec = _rc.validate_record_spec(raw_spec)
        except _rc.RerunError as exc:
            invalid = True
            specs.append({"index": position, "error": str(exc)})
            continue
        summary = {
            "index": position,
            "entry_point": spec["entry_point"],
            "producer": dict(spec["producer"]),
            "arguments": dict(spec["arguments"]),
            "input": None,
            "receipt": None,
        }
        for field in ("input", "receipt"):
            item = spec[field]
            path = item["path"]
            digest = item["sha256"]
            binding = {"path": path, "sha256": digest, "in_archive": False, "resolved": None}
            if path in members:
                binding["in_archive"] = True
                result = results.get(path)
                if result is None or not result.get("present"):
                    binding["resolved"] = False
                    problems.append(
                        f"rerun spec {position} {field} names archive member {path}, "
                        "which is not listed in the inventory"
                    )
                elif not result.get("hash_match") or result.get("sha256") != digest:
                    binding["resolved"] = False
                    problems.append(
                        f"rerun spec {position} {field} does not match the archived bytes at {path}"
                    )
                else:
                    binding["resolved"] = True
            elif RERUN_PINNED_PATH.fullmatch(path):
                binding["resolved"] = False
                problems.append(
                    f"rerun spec {position} {field} declares pinned archive path {path}, "
                    "which is missing from the archive"
                )
            summary[field] = binding
        specs.append(summary)
    block["specs"] = specs
    block["problems"] = problems
    if invalid:
        block["status"] = "invalid"
    elif problems:
        block["status"] = "incomplete"
    elif specs:
        block["status"] = "incomplete" if block["issues"] else "declared"
    return block


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _read_rerun_report_file(path: Path) -> bytes:
    if path.is_symlink():
        raise DossierVerificationError(f"rerun report must be a regular non-symlink file: {path}")
    if not path.exists():
        raise DossierVerificationError(f"rerun report does not exist: {path}")
    if not path.is_file():
        raise DossierVerificationError(f"rerun report is not a regular file: {path}")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise DossierVerificationError(f"rerun report could not be inspected: {exc}") from exc
    if size > MAX_RERUN_REPORT_BYTES:
        raise DossierVerificationError(
            f"rerun report is larger than the {MAX_RERUN_REPORT_BYTES} byte limit: {size}"
        )
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise DossierVerificationError(f"rerun report could not be read: {exc}") from exc
    if len(raw) > MAX_RERUN_REPORT_BYTES:
        raise DossierVerificationError(
            f"rerun report is larger than the {MAX_RERUN_REPORT_BYTES} byte limit: {len(raw)}"
        )
    return raw


def _parse_rerun_report_json(raw: bytes):
    if _rc is not None and hasattr(_rc, "_strict_json"):
        rerun_error = getattr(_rc, "RerunError", ValueError)
        try:
            payload = _rc._strict_json(raw, "rerun report")
            _ensure_finite_json_numbers(payload)
            return payload
        except RecursionError as exc:
            raise ValueError("rerun report is not readable JSON: nested too deeply") from exc
        except (rerun_error, ValueError) as exc:
            raise ValueError(str(exc)) from exc

    def reject(constant):
        raise ValueError(f"rerun report contains the non-JSON constant {constant}")

    def unique(pairs):
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError("rerun report has a repeated object key")
        return dict(pairs)

    try:
        return json.loads(raw.decode("utf-8"), parse_constant=reject,
                          parse_float=_finite_json_float, object_pairs_hook=unique)
    except RecursionError as exc:
        raise ValueError("rerun report is not readable JSON: nested too deeply") from exc
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"rerun report is not readable JSON: {exc}") from exc


def _truncate_rerun_reason(reason) -> str | None:
    if not isinstance(reason, str):
        return None
    return reason[:500]


def _aggregate_rerun_statuses(statuses: list[str]) -> str:
    if statuses and all(status == "reproduced_exact" for status in statuses):
        return "reproduced_exact"
    if statuses and all(status.startswith("reproduced") for status in statuses):
        return "reproduced_within_tolerance"
    if any(status == "not_reproduced" for status in statuses):
        return "not_reproduced"
    return "could_not_run"


def _json_values_equal(left, right) -> bool:
    try:
        return (json.dumps(left, sort_keys=True, separators=(",", ":"), allow_nan=False)
                == json.dumps(right, sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (TypeError, ValueError):
        return False


def _entry_matches_rerun_spec(entry: dict, spec: dict) -> bool:
    if entry.get("entry_point") != spec.get("entry_point"):
        return False
    if not _json_values_equal(entry.get("arguments"), spec.get("arguments")):
        return False
    input_spec = spec.get("input")
    receipt_spec = spec.get("receipt")
    producer_spec = spec.get("producer")
    if not all(isinstance(value, dict) for value in (input_spec, receipt_spec, producer_spec)):
        return False
    if entry.get("input_sha256") != input_spec.get("sha256"):
        return False
    if entry.get("receipt_sha256") != receipt_spec.get("sha256"):
        return False
    producer = entry.get("producer")
    if not isinstance(producer, dict):
        return False
    if producer.get("commit") != producer_spec.get("commit"):
        return False
    repository = producer.get("repository")
    if not isinstance(repository, str):
        return False
    expected_repository = producer_spec.get("repository")
    if not isinstance(expected_repository, str):
        return False
    basename = repository.replace("\\", "/").rsplit("/", 1)[-1]
    if basename != expected_repository:
        return False
    if "spec_index" in entry:
        spec_index = entry.get("spec_index")
        if isinstance(spec_index, bool) or not isinstance(spec_index, int):
            return False
        if spec_index != spec.get("index"):
            return False
    return True


def _empty_reproduction_report(status: str, *, report_sha256: str | None = None) -> dict:
    return {
        "status": status,
        "report_sha256": report_sha256,
        "reported_status": None,
        "matched_spec_indexes": [],
        "reruns": [],
        "problems": [],
    }


def _reproduction_report_from_bytes(raw: bytes, archive_sha256: str | None,
                                    rerun_specs: dict) -> dict:
    report_sha256 = hashlib.sha256(raw).hexdigest()
    block = _empty_reproduction_report("invalid", report_sha256=report_sha256)
    try:
        payload = _parse_rerun_report_json(raw)
    except ValueError as exc:
        block["problems"].append(str(exc))
        return block
    if not isinstance(payload, dict):
        block["problems"].append("rerun report must be a JSON object")
        return block
    dossier_shaped = "reruns" in payload or payload.get("mode") == "dossier"
    if dossier_shaped:
        if not isinstance(payload.get("reruns"), list):
            block["problems"].append("rerun report reruns must be a list")
            return block
        entries = payload["reruns"]
    elif isinstance(payload.get("rerun"), dict):
        entries = [payload]
    else:
        block["problems"].append(
            "rerun report must be a single-spec report (with a rerun object) or a dossier report "
            "(with a reruns list)"
        )
        return block

    if dossier_shaped:
        reported_archive_sha = payload.get("archive_sha256")
        if (not isinstance(reported_archive_sha, str)
                or not re.fullmatch(r"[0-9a-f]{64}", reported_archive_sha)):
            block["problems"].append(
                "rerun report archive_sha256 must be a 64-character lowercase hex digest "
                "for a dossier report"
            )
            return block
        if archive_sha256 is None or reported_archive_sha != archive_sha256:
            block["problems"].append(
                "rerun report archive_sha256 does not match the verified archive file"
            )
            return block
    elif "archive_sha256" in payload:
        if archive_sha256 is None or payload.get("archive_sha256") != archive_sha256:
            block["problems"].append(
                "rerun report archive_sha256 does not match the verified archive file"
            )
            return block

    statuses: list[str] = []
    for position, entry in enumerate(entries):
        if not isinstance(entry, dict):
            block["problems"].append(f"rerun report entry {position} must be an object")
            return block
        rerun = entry.get("rerun")
        if not isinstance(rerun, dict):
            block["problems"].append(f"rerun report entry {position} needs a rerun object")
            return block
        status = rerun.get("status")
        if not isinstance(status, str) or status not in RERUN_STATUSES:
            block["problems"].append(
                f"rerun report entry {position} has an invalid rerun.status: {status!r}"
            )
            return block
        statuses.append(status)

    if statuses:
        reported_status = _aggregate_rerun_statuses(statuses)
    else:
        top_level = payload.get("rerun")
        top_status = top_level.get("status") if isinstance(top_level, dict) else None
        reported_status = (top_status if isinstance(top_status, str) and top_status in RERUN_STATUSES
                           else None)

    spec_status = rerun_specs.get("status")
    declared_count = rerun_specs.get("count")
    if spec_status != "declared":
        if spec_status == "not_checked":
            block["problems"].append(
                "rerun report cannot be matched: declared rerun specs were not checked because "
                "a compatible rerun_check.py is unavailable"
            )
        elif spec_status == "not_declared" and not declared_count:
            block["problems"].append(
                "rerun report cannot be matched: the plan declares no rerun specs"
            )
        else:
            block["problems"].append(
                "rerun report cannot be matched: the plan's rerun specs are incomplete or invalid"
            )
        block["status"] = "unmatched"
        return block
    block["reported_status"] = reported_status

    valid_specs = [
        spec for spec in rerun_specs.get("specs", [])
        if (isinstance(spec, dict) and "entry_point" in spec and "input" in spec
            and "receipt" in spec and isinstance(spec.get("index"), int)
            and not isinstance(spec.get("index"), bool))
    ]
    if not valid_specs or declared_count != len(valid_specs):
        block["problems"].append(
            "rerun report cannot be matched: the plan's rerun specs are incomplete or invalid"
        )
        block["status"] = "unmatched"
        return block

    specs_by_index = {spec["index"]: spec for spec in valid_specs}
    used_specs: dict[int, int] = {}
    problems: list[str] = []
    for entry_position, entry in enumerate(entries):
        candidates = sorted(
            index for index, spec in specs_by_index.items()
            if _entry_matches_rerun_spec(entry, spec)
        )
        if not candidates:
            problems.append(
                f"rerun report entry {entry_position} does not match any declared rerun spec"
            )
            continue
        unused = [index for index in candidates if index not in used_specs]
        if not unused:
            problems.append(
                f"rerun report entry {entry_position} duplicates coverage of rerun spec "
                f"{candidates[0]}"
            )
            continue
        used_specs[unused[0]] = entry_position

    matched_spec_indexes = sorted(used_specs)
    for spec_index in sorted(specs_by_index):
        if spec_index not in used_specs:
            problems.append(f"rerun report does not cover declared rerun spec {spec_index}")

    reruns = []
    for spec_index in matched_spec_indexes:
        rerun = entries[used_specs[spec_index]]["rerun"]
        reruns.append({
            "spec_index": spec_index,
            "status": rerun["status"],
            "reason": _truncate_rerun_reason(rerun.get("reason")),
        })
    block["matched_spec_indexes"] = matched_spec_indexes
    block["reruns"] = reruns
    block["problems"] = problems
    if problems:
        block["status"] = "unmatched"
    else:
        block["status"] = "matched"
        block["reported_status"] = _aggregate_rerun_statuses(statuses)
    return block


def _bind_reproduction_report(raw: bytes, archive_path: Path, rerun_specs: dict) -> dict:
    try:
        archive_sha256 = _file_sha256(archive_path)
    except OSError as exc:
        raise DossierVerificationError(
            f"dossier archive could not be read to match the rerun report: {exc}"
        ) from exc
    return _reproduction_report_from_bytes(raw, archive_sha256, rerun_specs)


def verify_dossier(archive_path: Path, *, strict: bool = False, rerun_report_path=None) -> dict:
    """Return a verification report for one exported dossier archive.

    ``strict`` additionally fails the report when the archive carries members the
    inventory does not declare, or run outputs whose source hash did not match the
    run manifest at export time.
    """
    path = Path(archive_path)
    if not path.is_file():
        raise DossierVerificationError(f"dossier archive does not exist: {path}")
    if path.stat().st_size > MAX_TOTAL_BYTES:
        raise DossierVerificationError(
            f"dossier archive is larger than the {MAX_TOTAL_BYTES} byte limit: {path.stat().st_size}"
        )

    rerun_report_raw = None
    if rerun_report_path is not None:
        rerun_report_raw = _read_rerun_report_file(Path(rerun_report_path))

    errors: list[str] = []
    warnings: list[str] = []
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        raise DossierVerificationError(f"dossier archive is not a readable zip file: {exc}") from exc

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_MEMBERS:
            raise DossierVerificationError(f"dossier archive declares more than {MAX_MEMBERS} members")
        seen: set[str] = set()
        total_declared = 0
        members: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            reason = _unsafe_member_reason(info.filename)
            if reason:
                errors.append(f"unsafe archive member rejected ({reason}): {info.filename!r}")
                continue
            if _member_is_symlink(info):
                errors.append(f"archive member is a symlink: {info.filename}")
                continue
            if info.filename in seen:
                errors.append(f"duplicate archive member: {info.filename}")
                continue
            if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                errors.append(
                    f"unsupported compression method ({info.compress_type}) for archive member: {info.filename}"
                )
                continue
            if info.file_size < 0 or info.file_size > MAX_MEMBER_BYTES:
                errors.append(f"archive member exceeds the {MAX_MEMBER_BYTES} byte limit: {info.filename}")
                continue
            total_declared += info.file_size
            if total_declared > MAX_TOTAL_BYTES:
                raise DossierVerificationError("archive members exceed the uncompressed total byte budget")
            seen.add(info.filename)
            members[info.filename] = info

        for name in REQUIRED_DOCUMENTS:
            if name not in members:
                errors.append(f"required document is missing: {name}")

        remaining_budget = [MAX_TOTAL_BYTES]
        cached_blobs: dict[str, bytes] = {}
        index = (
            _read_json(
                archive, members, "archive-index.json", errors,
                remaining_budget=remaining_budget, cached_blobs=cached_blobs,
            )
            if "archive-index.json" in members
            else None
        )
        dossier = (
            _read_json(
                archive, members, "dossier.json", errors,
                remaining_budget=remaining_budget, cached_blobs=cached_blobs,
            )
            if "dossier.json" in members
            else None
        )
        plan = (
            _read_json(
                archive, members, "reproduction-plan.json", errors,
                remaining_budget=remaining_budget, cached_blobs=cached_blobs,
            )
            if "reproduction-plan.json" in members
            else None
        )
        if plan is None and "reproduction-plan.json" not in members:
            warnings.append("archive has no reproduction-plan.json; it was exported before plans were recorded")
        if index is None or dossier is None:
            rerun_specs = _rerun_specs_report(plan, members, {})
            if rerun_specs["status"] == "not_checked":
                warnings.append(rerun_specs["detail"])
            if rerun_specs.get("issues"):
                warnings.append(
                    f"reproduction plan lists {len(rerun_specs['issues'])} rerun spec issue(s); "
                    "see rerun_specs.issues"
                )
            errors.extend(rerun_specs["problems"])
            reproduction_report = None
            if rerun_report_raw is not None:
                reproduction_report = _bind_reproduction_report(rerun_report_raw, path, rerun_specs)
                if reproduction_report["status"] in {"unmatched", "invalid"}:
                    warnings.extend(reproduction_report["problems"])
            return _report(path, errors, warnings, {}, {}, None, None, None, strict,
                           rerun_specs=rerun_specs, reproduction_report=reproduction_report)
        errors.extend(_structure_errors(index, dossier, plan))

        indexed: dict[str, dict] = {}
        for row in index.get("files") or []:
            if not isinstance(row, dict) or not isinstance(row.get("path"), str):
                continue
            if row["path"] in indexed:
                errors.append(f"archive-index.json lists {row['path']} more than once")
                continue
            indexed[row["path"]] = row

        results: dict[str, dict] = {}
        run_lineage_bytes: dict[str, bytes] = {}
        for name, row in sorted(indexed.items()):
            info = members.get(name)
            if info is None:
                errors.append(f"inventory lists a file the archive does not contain: {name}")
                results[name] = {"present": False, "bytes_match": False, "hash_match": False}
                continue
            blob = cached_blobs.get(name)
            if blob is None:
                try:
                    blob = _read_bounded_member(archive, info, remaining_budget[0])
                except DossierVerificationError as exc:
                    if "uncompressed total byte budget" in str(exc):
                        raise
                    errors.append(str(exc))
                    results[name] = {"present": True, "bytes_match": False, "hash_match": False}
                    continue
                remaining_budget[0] -= len(blob)
                if name == "research_records.json":
                    cached_blobs[name] = blob
            if name.startswith("run-source-lineage/"):
                run_lineage_bytes[name] = blob
            digest = hashlib.sha256(blob).hexdigest()
            hash_match = digest == row.get("sha256")
            bytes_match = len(blob) == row.get("bytes")
            if not hash_match:
                errors.append(f"archived bytes do not match the inventory hash: {name}")
            if not bytes_match:
                errors.append(f"archived byte count does not match the inventory: {name}")
            results[name] = {"present": True, "bytes_match": bytes_match, "hash_match": hash_match,
                             "bytes": len(blob), "sha256": digest}

        undeclared = sorted(set(members) - set(indexed) - {"archive-index.json"})
        for name in undeclared:
            message = f"archive member is not listed in the inventory: {name}"
            (errors if strict else warnings).append(message)

        unmatched_runs = sorted(
            row["path"] for row in indexed.values()
            if row.get("listed_in_run_manifest") and row.get("source_matches_run_manifest") is False
        )
        for name in unmatched_runs:
            message = f"run output did not match its run manifest hash at export time: {name}"
            (errors if strict else warnings).append(message)
        unlisted_runs = sorted(
            row["path"] for row in indexed.values()
            if row["path"].startswith("runs/") and row.get("listed_in_run_manifest") is False
        )

        run_lineage_results = {
            name: ({**row, "archived_bytes": run_lineage_bytes[name]} if name in run_lineage_bytes else row)
            for name, row in results.items()
            if row.get("present")
        }
        run_source_lineage = _run_source_lineage(dossier, run_lineage_results)
        declared = _declared_ancestry(dossier, plan)
        ancestry = {"declared": len(declared), "resolved": [], "missing": [], "mismatched": []}
        for name, digest in sorted(declared.items()):
            result = results.get(name)
            if result is None or not result.get("present"):
                ancestry["missing"].append(name)
            elif result.get("sha256") != digest:
                ancestry["mismatched"].append(name)
            else:
                ancestry["resolved"].append(name)
        for name in ancestry["missing"]:
            errors.append(f"declared source file is absent from the archive: {name}")
        for name in ancestry["mismatched"]:
            errors.append(f"declared source hash does not match the archived bytes: {name}")

        rerun_specs = _rerun_specs_report(plan, members, results)
        if rerun_specs["status"] == "not_checked":
            warnings.append(rerun_specs["detail"])
        if rerun_specs.get("issues"):
            warnings.append(
                f"reproduction plan lists {len(rerun_specs['issues'])} rerun spec issue(s); "
                "see rerun_specs.issues"
            )
        errors.extend(rerun_specs["problems"])
        reproduction_report = None
        if rerun_report_raw is not None:
            reproduction_report = _bind_reproduction_report(rerun_report_raw, path, rerun_specs)
            if reproduction_report["status"] in {"unmatched", "invalid"}:
                warnings.extend(reproduction_report["problems"])

        excluded_rows = [
            {key: row[key] for key in ("path", "kind", "reason")}
            for row in (index.get("excluded") if isinstance(index.get("excluded"), list) else [])
            if isinstance(row, dict) and all(isinstance(row.get(key), str) for key in ("path", "kind", "reason"))
        ]
        if excluded_rows:
            shown = ", ".join(row["path"] for row in excluded_rows[:5])
            more = f" and {len(excluded_rows) - 5} more" if len(excluded_rows) > 5 else ""
            message = (f"archive is incomplete: {len(excluded_rows)} source file(s) were excluded when it was "
                       f"written ({shown}{more}); each is listed under excluded in archive-index.json")
            (errors if strict else warnings).append(message)

        inventory = {
            "members": len(members),
            "indexed_files": len(indexed),
            "undeclared_members": undeclared,
            "uncompressed_bytes": sum(result.get("bytes", 0) for result in results.values()),
            "run_outputs_not_in_run_manifest": unlisted_runs,
            "run_outputs_mismatched_at_export": unmatched_runs,
            "excluded_at_export": excluded_rows,
            "complete_at_export": index.get("complete"),
            "notes_included": bool(index.get("notes_included")),
        }
        lineage = _lineage(
            archive,
            members,
            remaining_budget=remaining_budget,
            cached_blobs=cached_blobs,
        )
        if lineage["status"] == "not_checked":
            warnings.append(lineage["detail"])
        if not strict:
            warnings.extend(run_source_lineage["problems"])
        return _report(path, errors, warnings, results, inventory, ancestry, plan, lineage, strict,
                       run_source_lineage, rerun_specs=rerun_specs,
                       reproduction_report=reproduction_report)


def _report(path: Path, errors: list[str], warnings: list[str], files: dict, inventory: dict,
            ancestry: dict | None, plan: dict | None, lineage: dict | None, strict: bool = False,
            run_source_lineage: dict | None = None, rerun_specs: dict | None = None,
            reproduction_report: dict | None = None) -> dict:
    if rerun_specs is None:
        rerun_specs = {"status": "not_declared", "count": 0, "specs": [], "problems": [], "issues": []}
    reproduction_report = reproduction_report or None
    if reproduction_report is not None and reproduction_report.get("status") == "matched":
        reproduction = reproduction_report.get("reported_status")
    else:
        reproduction = "not_attempted"
    if ancestry is None or (run_source_lineage or {}).get("status") == "unresolved":
        ancestry_status = "unresolved"
    elif ancestry["missing"] or ancestry["mismatched"]:
        ancestry_status = "unresolved"
    elif ancestry["declared"] == 0:
        ancestry_status = ("resolved" if (run_source_lineage or {}).get("status") == "resolved"
                           else "no_linked_sources_declared")
    else:
        ancestry_status = "resolved"
    return {
        "schema_version": 1,
        "archive": path.name,
        "bytes_verified": not errors,
        # Archive bytes and research lineage are separate questions. Under --strict an unresolved
        # lineage also fails the run, without pretending any bytes were wrong.
        "verified": (not errors
                     and not (strict and (lineage or {}).get("status") == "unresolved")
                     and not (strict and (run_source_lineage or {}).get("status") == "unresolved")),
        "ancestry_resolved": ancestry_status,
        "run_source_lineage": run_source_lineage or {"status": "not_declared", "availability": "unavailable"},
        "scientific_lineage": (lineage or {"status": "not_checked"})["status"],
        "lineage": lineage,
        "scientific_review": STATUS_NOT_REVIEWED,
        "reproduction": reproduction,
        "reproduction_report": reproduction_report,
        "reproduction_requirements": {
            "plan_present": plan is not None,
            "workbench_revision": (plan or {}).get("workbench_revision"),
            "declared_dependencies": (plan or {}).get("declared_dependencies"),
            "commands": (plan or {}).get("commands"),
            "rerun_specs": {"status": rerun_specs["status"], "count": rerun_specs["count"]},
        },
        "rerun_specs": rerun_specs,
        "inventory": inventory,
        "ancestry": ancestry,
        "files": files,
        "errors": errors,
        "warnings": warnings,
        "limits": [
            "Matching hashes establish archive integrity only. They do not establish that an analysis was "
            "correct, that an annotation was accepted, or that a biological claim is supported.",
            "Ancestry resolution compares archived bytes with the manifests and receipts carried inside the "
            "same archive. Desk-fetch receipts attest retained redacted, reserialized snapshots, not original "
            "wire bytes, source quality or scientific validity; they cannot authenticate the original acquisition.",
            "This command never reruns an analysis. A rerun additionally needs the declared revision, "
            "dependencies and any input the archive does not contain.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="verify-dossier", description=__doc__.splitlines()[0])
    parser.add_argument("archive", help="path to an exported dossier .zip")
    parser.add_argument("--strict", action="store_true",
                        help="fail on undeclared members and run outputs that did not match their manifest")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    parser.add_argument("--out", help="write the JSON report to this new file path")
    parser.add_argument("--rerun-report", dest="rerun_report", metavar="PATH",
                        help="bind a rerun_check.py report file to the plan's rerun specs")
    args = parser.parse_args(argv)

    try:
        report = verify_dossier(Path(args.archive), strict=args.strict,
                                rerun_report_path=args.rerun_report)
    except DossierVerificationError as exc:
        print(f"verify-dossier: {exc}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        if out.exists():
            print(f"verify-dossier: output path already exists: {out}", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"archive          {report['archive']}")
        print(f"bytes verified   {report['bytes_verified']}")
        print(f"ancestry         {report['ancestry_resolved']}")
        print(f"sci. lineage     {report['scientific_lineage']}")
        print(f"scientific review {report['scientific_review']}")
        print(f"reproduction     {report['reproduction']}")
        if report.get("reproduction_report"):
            reproduction_report = report["reproduction_report"]
            print(f"reproduction report  {reproduction_report['status']} "
                  f"({reproduction_report.get('reported_status') or '-'})")
        inventory = report["inventory"]
        print(f"members          {inventory.get('members', 0)} ({inventory.get('indexed_files', 0)} inventoried)")
        for warning in report["warnings"]:
            print(f"warning          {warning}")
        for error in report["errors"]:
            print(f"error            {error}")
        for problem in (report["lineage"] or {}).get("problems", []):
            print(f"lineage          {problem}")
        for problem in (report["run_source_lineage"] or {}).get("problems", []):
            print(f"run lineage      {problem}")
    return 0 if report["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
