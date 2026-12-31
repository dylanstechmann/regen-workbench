#!/usr/bin/env python3
"""Stdlib-only cross-project provenance receipt verifier and bundler for Research Desk.

Validates and normalizes read-only receipts produced by sibling repositories without
importing sibling code, executing commands, or mutating source files:

* ``baseevidence-desk-receipt/1`` (from ``base-editing-evidence``)
* ``iris-color-without-contacts/desk-receipt/1`` (from ``iris-color-without-contacts``)
* ``organoid-oxygen-lab/mesh-sensitivity/1`` & ``organoid-oxygen-lab/phenotyping-size-sensitivity/1``
  (from ``organoid-oxygen-lab``, including the ``organoid-phenotyping`` size-interval chain)
* ``bioprinting-workbench/inert-custody-receipt/1`` (from ``bioprinting-workbench``)
* ``humanoid-robotics/task-audit/1``, ``humanoid-robotics/readiness-audit/1``, &
  ``humanoid-robotics/variant-audit/1`` (from ``humanoid-robotics``)
* ``open-construction-equipment/operating-cycles/1`` (from ``open-construction-equipment``)
* ``synthetic-farm-storm-sequence/1`` (from ``rural-florida-agriculture``)
* ``bioprinting-workbench/custody-chain/1`` (from ``bioprinting-workbench``)
* ``synthetic-aerial-review-decision/1`` (from ``aerial-workload-study``)
* ``follow-me-synthetic-fleet-coverage/1`` (from ``follow-me-drone-agent``)
* ``baseevidence-coverage-audit/1`` (from ``base-editing-evidence``)
* ``iris-scenario-coverage-audit/1`` (from ``iris-color-without-contacts``)

Provenance verification is strictly separated from scientific review. Every normalized
intake record and bundle explicitly marks:

* ``bytes_verified: true`` (exact SHA-256 of the verified receipt file)
* ``scientific_review: "not_established_by_this_tool"``
* ``confirmatory_claim_allowed: false``
* ``physical_or_clinical_authorization: false``
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from pathlib import Path, PurePosixPath
from typing import Any

INTAKE_SCHEMA = "regen-workbench/cross-project-intake/1"
BUNDLE_SCHEMA = "regen-workbench/cross-project-intake-bundle/1"
STATUS_NOT_REVIEWED = "not_established_by_this_tool"

MAX_RECEIPT_BYTES = 4 * 1024 * 1024  # 4 MiB per receipt file
MAX_BUNDLE_RECEIPTS = 64

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
HANDOFF_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{1,95}$")

FORBIDDEN_IRIS_STAT_KEYS = frozenset({
    "pooled_rate",
    "pooled_rates",
    "pooled_scenarios",
    "pooled_summary",
    "pooled_statistics",
    "pooled_ci",
    "pooled_proportion",
    "pooled_pass_rate",
    "wilson",
    "wilson_ci",
    "wilson_interval",
    "wilson_intervals",
    "wilson_lower",
    "wilson_upper",
    "binomial_ci",
    "clopper_pearson",
})

SUPPORTED_BIOPRINT_ARTIFACT_SCHEMAS = frozenset({
    "synthetic-oxygen-profile/1",
    "bioprinting-workbench/research-exchange/1",
})

REQUIRED_OXYGEN_SHAPE_ASSUMPTION = (
    "explicit_equivalent_circle_area_to_sphere_radius_assumption"
)

HUMANOID_SCHEMAS = frozenset({
    "humanoid-robotics/task-audit/1",
    "humanoid-robotics/readiness-audit/1",
    "humanoid-robotics/variant-audit/1",
})

DEFAULT_LIMITS = (
    "Receipt verification checks file integrity (SHA-256), JSON structure, finite numbers, "
    "and producer epistemic-boundary flags only.",
    "scientific_review is always 'not_established_by_this_tool': byte verification is never "
    "scientific review, biological calibration, or clinical/agronomic/physical authorization.",
    "confirmatory_claim_allowed and physical_or_clinical_authorization remain false across "
    "all normalized cross-project intake records.",
)


class CrossProjectReceiptError(ValueError):
    """Raised when a cross-project receipt or intake bundle fails fail-closed validation."""


# --------------------------------------------------------------------------- bounded file I/O & JSON


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_reparse_point(st: os.stat_result) -> bool:
    return bool(getattr(st, "st_file_attributes", 0) & 0x400)


def read_regular_file_bytes(
    path: str | Path,
    *,
    max_bytes: int = MAX_RECEIPT_BYTES,
    label: str = "receipt",
) -> bytes:
    """Read a regular, non-symlink file within a strict byte cap without following symlinks."""
    candidate = Path(path)
    if not str(candidate):
        raise CrossProjectReceiptError(f"{label} path must be non-empty")

    # Inspect path components up to and including the leaf for symlinks when relative;
    # for absolute paths check the leaf and its immediate parents inside the walk.
    parts = candidate.parts
    if candidate.is_absolute():
        cursor = Path(parts[0])
        rest = parts[1:]
    else:
        cursor = Path(".")
        rest = parts
    for part in rest:
        cursor = cursor / part
        try:
            st = cursor.lstat()
        except FileNotFoundError as exc:
            raise CrossProjectReceiptError(f"{label} does not exist: {path}") from exc
        except OSError as exc:
            raise CrossProjectReceiptError(f"{label} cannot be accessed: {exc}") from exc
        if stat.S_ISLNK(st.st_mode) or _is_reparse_point(st):
            raise CrossProjectReceiptError(
                f"{label} path must not traverse or point to a symbolic link: {cursor}"
            )

    try:
        leaf_st = candidate.lstat()
    except OSError as exc:
        raise CrossProjectReceiptError(f"{label} cannot be accessed: {exc}") from exc
    if stat.S_ISLNK(leaf_st.st_mode) or _is_reparse_point(leaf_st):
        raise CrossProjectReceiptError(f"{label} must not be a symbolic link: {path}")
    if not stat.S_ISREG(leaf_st.st_mode):
        raise CrossProjectReceiptError(f"{label} must be a regular file: {path}")
    if leaf_st.st_size <= 0 or leaf_st.st_size > max_bytes:
        raise CrossProjectReceiptError(
            f"{label} must be 1 to {max_bytes} bytes (observed {leaf_st.st_size})"
        )

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(candidate, flags)
    except OSError as exc:
        raise CrossProjectReceiptError(f"cannot open {label} safely: {exc}") from exc
    try:
        open_st = os.fstat(fd)
        if not stat.S_ISREG(open_st.st_mode):
            raise CrossProjectReceiptError(f"{label} is not a regular file")
        if open_st.st_size <= 0 or open_st.st_size > max_bytes:
            raise CrossProjectReceiptError(
                f"{label} must be 1 to {max_bytes} bytes (observed {open_st.st_size})"
            )
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(65536, max_bytes + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise CrossProjectReceiptError(
                    f"{label} exceeds maximum byte limit of {max_bytes}"
                )
            chunks.append(chunk)
        raw = b"".join(chunks)
        if not raw:
            raise CrossProjectReceiptError(f"{label} must not be empty")
        return raw
    finally:
        os.close(fd)


def parse_strict_json_bytes(
    raw: bytes,
    *,
    max_bytes: int = MAX_RECEIPT_BYTES,
    label: str = "receipt",
) -> dict[str, Any]:
    """Parse bounded UTF-8 JSON object, rejecting duplicate keys and non-finite numbers."""
    if not isinstance(raw, (bytes, bytearray)) or not raw or len(raw) > max_bytes:
        raise CrossProjectReceiptError(
            f"{label} bytes must be 1 to {max_bytes} bytes"
        )

    def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise CrossProjectReceiptError(
                    f"{label} JSON contains duplicate object key: {key!r}"
                )
            result[key] = value
        return result

    def _reject_constant(token: str) -> Any:
        raise CrossProjectReceiptError(
            f"{label} JSON must not contain non-finite constant: {token}"
        )

    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CrossProjectReceiptError(f"{label} is not valid UTF-8: {exc}") from exc

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_unique_pairs,
            parse_constant=_reject_constant,
        )
    except (json.JSONDecodeError, RecursionError) as exc:
        raise CrossProjectReceiptError(f"{label} is not valid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise CrossProjectReceiptError(f"{label} JSON root must be an object")
    _assert_finite_tree(parsed, label)
    return parsed


MAX_JSON_DEPTH = 64


def _assert_finite_tree(node: Any, path: str) -> None:
    pending: list[tuple[Any, str, int]] = [(node, path, 1)]
    while pending:
        current, current_path, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise CrossProjectReceiptError(
                f"{current_path} exceeds maximum JSON nesting depth ({MAX_JSON_DEPTH})"
            )
        if isinstance(current, float):
            if not math.isfinite(current):
                raise CrossProjectReceiptError(f"{current_path} contains non-finite float")
        elif isinstance(current, dict):
            next_depth = depth + 1
            for key, value in current.items():
                pending.append((value, f"{current_path}.{key}", next_depth))
        elif isinstance(current, list):
            next_depth = depth + 1
            for idx, item in enumerate(current):
                pending.append((item, f"{current_path}[{idx}]", next_depth))


# --------------------------------------------------------------------------- field validators


def _require_dict(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise CrossProjectReceiptError(f"{label} must be a JSON object")
    return value


def _require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise CrossProjectReceiptError(f"{label} must be a JSON list")
    return value


def _require_nonempty_str(value: Any, label: str, *, max_len: int = 2000) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise CrossProjectReceiptError(
            f"{label} must be a non-empty string of at most {max_len} characters"
        )
    return value


def _require_bool(value: Any, label: str) -> bool:
    if type(value) is not bool:
        raise CrossProjectReceiptError(f"{label} must be a JSON boolean")
    return value


def _require_exact_bool(mapping: dict[str, Any], key: str, expected: bool, context: str) -> bool:
    if key not in mapping:
        raise CrossProjectReceiptError(f"{context}.{key} is required")
    val = mapping[key]
    if val is not expected:
        raise CrossProjectReceiptError(
            f"{context}.{key} must be {json.dumps(expected)} (got {val!r})"
        )
    return expected


def _require_exact_str(mapping: dict[str, Any], key: str, expected: str, context: str) -> str:
    if key not in mapping:
        raise CrossProjectReceiptError(f"{context}.{key} is required")
    val = mapping[key]
    if val != expected:
        raise CrossProjectReceiptError(
            f"{context}.{key} must be {expected!r} (got {val!r})"
        )
    return expected


def _require_nonneg_int(value: Any, label: str) -> int:
    if type(value) is not int or value < 0:
        raise CrossProjectReceiptError(f"{label} must be a non-negative integer")
    return value


def _require_pos_int(value: Any, label: str) -> int:
    if type(value) is not int or value <= 0:
        raise CrossProjectReceiptError(f"{label} must be a positive integer")
    return value


def _require_finite_num(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise CrossProjectReceiptError(f"{label} must be a finite number")
    return float(value)


def _require_pos_finite_num(value: Any, label: str) -> float:
    val = _require_finite_num(value, label)
    if val <= 0:
        raise CrossProjectReceiptError(f"{label} must be a positive finite number")
    return val


def _require_sha256(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise CrossProjectReceiptError(f"{label} must be a 64-character lowercase hex SHA-256")
    return value


def _safe_rel_posix(name: str, label: str) -> str:
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise CrossProjectReceiptError(f"{label} must be a safe relative POSIX path")
    pure = PurePosixPath(name)
    if pure.is_absolute() or any(part in ("..", ".", "") for part in pure.parts):
        raise CrossProjectReceiptError(f"{label} must not be absolute or traverse parent directories")
    if pure.as_posix() != name:
        raise CrossProjectReceiptError(f"{label} must be canonical POSIX path")
    return name


def _base_intake(
    *,
    adapter: str,
    source_repo: str,
    source_schema: str,
    domain: str,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None,
    input_pins: dict[str, Any],
    summary: dict[str, Any],
    enforced_boundaries: dict[str, Any],
    limits: list[str] | tuple[str, ...] = DEFAULT_LIMITS,
) -> dict[str, Any]:
    return {
        "schema": INTAKE_SCHEMA,
        "adapter": adapter,
        "source_repo": source_repo,
        "source_schema": source_schema,
        "domain": domain,
        "bytes_verified": True,
        "receipt_sha256": receipt_sha256,
        "receipt_bytes": receipt_bytes,
        "receipt_filename": receipt_filename,
        "scientific_review": STATUS_NOT_REVIEWED,
        "confirmatory_claim_allowed": False,
        "physical_or_clinical_authorization": False,
        "input_pins": input_pins,
        "summary": summary,
        "enforced_boundaries": enforced_boundaries,
        "limits": list(limits),
    }


# --------------------------------------------------------------------------- Adapter 1: base-editing-evidence


def adapt_base_editing_receipt(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``baseevidence-desk-receipt/1``."""
    _require_exact_str(doc, "schema", "baseevidence-desk-receipt/1", "receipt")
    _require_nonempty_str(doc.get("status"), "receipt.status")

    boundaries = _require_dict(doc.get("epistemic_boundaries"), "receipt.epistemic_boundaries")
    _require_exact_bool(boundaries, "personal_genome_accepted", False, "epistemic_boundaries")
    _require_exact_bool(boundaries, "guide_design_provided", False, "epistemic_boundaries")
    _require_exact_bool(
        boundaries,
        "clinical_or_agronomic_efficacy_established",
        False,
        "epistemic_boundaries",
    )
    _require_exact_bool(
        boundaries,
        "human_benefit_or_rejuvenation_assessed",
        False,
        "epistemic_boundaries",
    )
    _require_exact_str(
        boundaries,
        "scientific_review",
        STATUS_NOT_REVIEWED,
        "epistemic_boundaries",
    )

    inputs = _require_dict(doc.get("inputs"), "receipt.inputs")
    outcomes_sha = _require_sha256(inputs.get("outcomes_sha256"), "inputs.outcomes_sha256")
    studies_sha = _require_sha256(inputs.get("studies_sha256"), "inputs.studies_sha256")
    plant_sha = inputs.get("plant_addendum_sha256")
    if plant_sha is not None:
        plant_sha = _require_sha256(plant_sha, "inputs.plant_addendum_sha256")

    rollup_pin = _require_dict(doc.get("rollup_pin"), "receipt.rollup_pin")
    rollup_schema = _require_nonempty_str(rollup_pin.get("schema"), "rollup_pin.schema")
    rollup_sha = _require_sha256(
        rollup_pin.get("domain_rollup_sha256"),
        "rollup_pin.domain_rollup_sha256",
    )

    raw_summary = _require_dict(doc.get("summary"), "receipt.summary")
    studies = _require_nonneg_int(raw_summary.get("studies"), "summary.studies")
    domains = _require_nonneg_int(raw_summary.get("domains"), "summary.domains")
    observations = _require_nonneg_int(raw_summary.get("observations"), "summary.observations")
    recorded_iu = _require_nonneg_int(
        raw_summary.get("observations_with_independent_unit_count"),
        "summary.observations_with_independent_unit_count",
    )
    undocumented_iu = _require_nonneg_int(
        raw_summary.get("observations_with_undocumented_independent_unit_count"),
        "summary.observations_with_undocumented_independent_unit_count",
    )
    if recorded_iu + undocumented_iu != observations:
        raise CrossProjectReceiptError(
            "summary independent-unit counts do not sum to observations "
            f"({recorded_iu} + {undocumented_iu} != {observations})"
        )
    plant_corr_count = _require_nonneg_int(
        raw_summary.get("plant_correction_link_count"),
        "summary.plant_correction_link_count",
    )
    populated_stage_count = _require_nonneg_int(
        raw_summary.get("populated_stage_count"),
        "summary.populated_stage_count",
    )
    counts_by_stage = _require_dict(raw_summary.get("counts_by_stage"), "summary.counts_by_stage")
    cleaned_stages: dict[str, int] = {}
    for stage, count in sorted(counts_by_stage.items()):
        _require_nonempty_str(stage, "summary.counts_by_stage key", max_len=100)
        cleaned_stages[stage] = _require_nonneg_int(count, f"summary.counts_by_stage[{stage}]")
    if sum(cleaned_stages.values()) != studies:
        raise CrossProjectReceiptError("summary.counts_by_stage sum does not match summary.studies")

    rv = _require_dict(doc.get("receipt_verification"), "receipt.receipt_verification")
    rv_totals = _require_dict(rv.get("totals"), "receipt_verification.totals")
    rv_receipts = _require_nonneg_int(rv_totals.get("receipts"), "receipt_verification.totals.receipts")
    rv_verified = _require_nonneg_int(rv_totals.get("verified"), "receipt_verification.totals.verified")
    rv_failed = _require_nonneg_int(rv_totals.get("failed"), "receipt_verification.totals.failed")
    if rv_failed != 0:
        raise CrossProjectReceiptError(
            f"base-editing receipt reports {rv_failed} failed provenance receipt(s)"
        )
    if rv_verified != rv_receipts:
        raise CrossProjectReceiptError(
            "base-editing receipt_verification verified count does not match receipts count"
        )

    plant_addendum = doc.get("plant_addendum")
    plant_summary: dict[str, Any] | None = None
    if plant_addendum is not None:
        pa = _require_dict(plant_addendum, "receipt.plant_addendum")
        _require_exact_bool(pa, "substitutes_for_environmental_control", False, "plant_addendum")
        _require_exact_bool(pa, "guide_design_or_protocol_provided", False, "plant_addendum")
        pa_entries = _require_nonneg_int(pa.get("addendum_entries"), "plant_addendum.addendum_entries")
        pa_with_corr = _require_nonneg_int(
            pa.get("entries_with_corrections"), "plant_addendum.entries_with_corrections"
        )
        pa_linked = _require_nonneg_int(pa.get("linked_corrections"), "plant_addendum.linked_corrections")
        if pa_linked != plant_corr_count:
            raise CrossProjectReceiptError(
                "plant_addendum.linked_corrections differs from summary.plant_correction_link_count"
            )
        corr_pmids = _require_list(pa.get("correction_pmids"), "plant_addendum.correction_pmids")
        cleaned_pmids = [
            _require_nonempty_str(p, f"plant_addendum.correction_pmids[{i}]", max_len=32)
            for i, p in enumerate(corr_pmids)
        ]
        plant_summary = {
            "schema": _require_nonempty_str(pa.get("schema"), "plant_addendum.schema"),
            "addendum_entries": pa_entries,
            "entries_with_corrections": pa_with_corr,
            "linked_corrections": pa_linked,
            "correction_pmids": cleaned_pmids,
        }

    input_pins: dict[str, Any] = {
        "outcomes_sha256": outcomes_sha,
        "studies_sha256": studies_sha,
        "domain_rollup_schema": rollup_schema,
        "domain_rollup_sha256": rollup_sha,
    }
    if plant_sha is not None:
        input_pins["plant_addendum_sha256"] = plant_sha

    return _base_intake(
        adapter="baseevidence-desk-receipt/1",
        source_repo="base-editing-evidence",
        source_schema="baseevidence-desk-receipt/1",
        domain="dna_base_editing_evidence",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins=input_pins,
        summary={
            "studies": studies,
            "populated_stage_count": populated_stage_count,
            "counts_by_stage": cleaned_stages,
            "domains": domains,
            "observations": observations,
            "observations_with_independent_unit_count": recorded_iu,
            "observations_with_undocumented_independent_unit_count": undocumented_iu,
            "plant_correction_link_count": plant_corr_count,
            "source_receipts_verified": rv_verified,
            "source_receipts_failed": rv_failed,
            "plant_addendum": plant_summary,
        },
        enforced_boundaries={
            "personal_genome_accepted": False,
            "guide_design_provided": False,
            "clinical_or_agronomic_efficacy_established": False,
            "human_benefit_or_rejuvenation_assessed": False,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 2: iris-color-without-contacts


def _scan_forbidden_iris_keys(node: Any, path: str = "$") -> None:
    pending: list[tuple[Any, str, int]] = [(node, path, 1)]
    while pending:
        current, current_path, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise CrossProjectReceiptError(
                f"Iris receipt exceeds maximum JSON nesting depth ({MAX_JSON_DEPTH}) at {current_path}"
            )
        if isinstance(current, dict):
            next_depth = depth + 1
            for key, value in current.items():
                lowered = key.lower()
                if lowered in FORBIDDEN_IRIS_STAT_KEYS:
                    raise CrossProjectReceiptError(
                        f"Iris receipt contains forbidden pooled/Wilson statistical field at {current_path}.{key}"
                    )
                if ("wilson" in lowered and lowered != "wilson_intervals_reported"):
                    raise CrossProjectReceiptError(
                        f"Iris receipt contains forbidden Wilson statistical field at {current_path}.{key}"
                    )
                if ("pooled" in lowered and lowered != "pooled_statistics_reported"):
                    raise CrossProjectReceiptError(
                        f"Iris receipt contains forbidden pooled statistical field at {current_path}.{key}"
                    )
                pending.append((value, f"{current_path}.{key}", next_depth))
        elif isinstance(current, list):
            next_depth = depth + 1
            for idx, item in enumerate(current):
                pending.append((item, f"{current_path}[{idx}]", next_depth))


def adapt_iris_desk_receipt(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``iris-color-without-contacts/desk-receipt/1`` or ``reversible-iris-color-change/desk-receipt/2``."""
    schema = doc.get("schema")
    expected_by_schema = {
        "iris-color-without-contacts/desk-receipt/1": "iris-color-without-contacts",
        "reversible-iris-color-change/desk-receipt/2": "reversible-iris-color-change",
    }
    if schema not in expected_by_schema:
        raise CrossProjectReceiptError(
            "receipt.schema must be 'iris-color-without-contacts/desk-receipt/1' "
            f"or 'reversible-iris-color-change/desk-receipt/2', got {schema!r}"
        )
    expected_project = expected_by_schema[schema]
    _require_exact_str(doc, "project", expected_project, "receipt")
    _require_exact_bool(doc, "synthetic_only", True, "receipt")

    # Enforce mandatory isotope readout, non-intervention, and non-review at both top-level and guardrails.
    _require_exact_bool(doc, "isotope_readout_mandatory", True, "receipt")
    _require_exact_bool(doc, "human_intervention_authorized", False, "receipt")
    _require_exact_bool(doc, "owner_wet_lab_gates_pending", True, "receipt")
    _require_exact_str(doc, "scientific_review", STATUS_NOT_REVIEWED, "receipt")

    guardrails = _require_dict(doc.get("guardrails"), "receipt.guardrails")
    _require_exact_bool(guardrails, "isotope_readout_mandatory", True, "guardrails")
    _require_exact_bool(guardrails, "human_intervention_authorized", False, "guardrails")
    _require_exact_bool(guardrails, "owner_wet_lab_gates_pending", True, "guardrails")
    _require_exact_bool(guardrails, "pooled_statistics_reported", False, "guardrails")
    _require_exact_bool(guardrails, "wilson_intervals_reported", False, "guardrails")
    _require_exact_str(guardrails, "scientific_review", STATUS_NOT_REVIEWED, "guardrails")
    isotope_field = _require_nonempty_str(
        guardrails.get("isotope_readout_field"), "guardrails.isotope_readout_field", max_len=128
    )

    # Reject any pooled or Wilson statistical keys anywhere in the receipt tree.
    _scan_forbidden_iris_keys(doc)

    # Verify paired-washout verification metadata and isotope requirement.
    pw = _require_dict(doc.get("paired_washout_verification"), "receipt.paired_washout_verification")
    _require_exact_bool(pw, "isotope_readout_mandatory", True, "paired_washout_verification")
    _require_exact_bool(pw, "assumptions_verified", True, "paired_washout_verification")
    _require_exact_bool(pw, "scenario_design_counts_separate", True, "paired_washout_verification")
    unknown_statuses = _require_nonneg_int(
        pw.get("unknown_decision_statuses"), "paired_washout_verification.unknown_decision_statuses"
    )
    if unknown_statuses != 0:
        raise CrossProjectReceiptError("Iris paired_washout_verification has unknown decision statuses")
    required_readouts = _require_list(
        pw.get("required_readouts"), "paired_washout_verification.required_readouts"
    )
    if isotope_field not in required_readouts:
        raise CrossProjectReceiptError(
            f"Iris paired_washout_verification.required_readouts must include {isotope_field!r}"
        )

    # Validate descriptive per-scenario counts (never pooled).
    desc = _require_dict(
        doc.get("descriptive_per_scenario_counts"), "receipt.descriptive_per_scenario_counts"
    )
    _require_exact_bool(desc, "pooled_statistics_reported", False, "descriptive_per_scenario_counts")
    _require_exact_bool(desc, "wilson_intervals_reported", False, "descriptive_per_scenario_counts")

    pw_scenarios = _require_list(
        desc.get("paired_washout_scenarios"),
        "descriptive_per_scenario_counts.paired_washout_scenarios",
    )
    if not pw_scenarios:
        raise CrossProjectReceiptError("Iris receipt must include non-empty paired_washout_scenarios")
    normalized_pw_scenarios = []
    seen_pw_ids: set[str] = set()
    for idx, row in enumerate(pw_scenarios):
        entry = _require_dict(row, f"paired_washout_scenarios[{idx}]")
        sid = _require_nonempty_str(entry.get("scenario_id"), f"paired_washout_scenarios[{idx}].scenario_id")
        if sid in seen_pw_ids:
            raise CrossProjectReceiptError(f"Duplicate paired_washout scenario_id: {sid}")
        seen_pw_ids.add(sid)
        normalized_pw_scenarios.append({
            "scenario_id": sid,
            "true_synthetic_ratio": _require_finite_num(
                entry.get("true_synthetic_ratio"), f"paired_washout_scenarios[{idx}].true_synthetic_ratio"
            ),
            "pairs_in_any_design": _require_nonneg_int(
                entry.get("pairs_in_any_design"), f"paired_washout_scenarios[{idx}].pairs_in_any_design"
            ),
            "shared_evaluable_pairs": _require_nonneg_int(
                entry.get("shared_evaluable_pairs"), f"paired_washout_scenarios[{idx}].shared_evaluable_pairs"
            ),
            "unevaluable_within_shared_pairs": _require_nonneg_int(
                entry.get("unevaluable_within_shared_pairs"),
                f"paired_washout_scenarios[{idx}].unevaluable_within_shared_pairs",
            ),
        })

    strata = _require_dict(
        desc.get("strata_reporting_audit"), "descriptive_per_scenario_counts.strata_reporting_audit"
    )
    _require_exact_bool(strata, "isotope_readout_retained", True, "strata_reporting_audit")
    strata_scenarios = _require_list(
        strata.get("per_scenario_counts"), "strata_reporting_audit.per_scenario_counts"
    )
    if not strata_scenarios:
        raise CrossProjectReceiptError("Iris strata_reporting_audit must include per_scenario_counts")
    normalized_strata = []
    seen_strata_ids: set[str] = set()
    for idx, row in enumerate(strata_scenarios):
        entry = _require_dict(row, f"strata_reporting_audit.per_scenario_counts[{idx}]")
        sid = _require_nonempty_str(entry.get("scenario_id"), f"strata[{idx}].scenario_id")
        if sid in seen_strata_ids:
            raise CrossProjectReceiptError(f"Duplicate strata scenario_id: {sid}")
        seen_strata_ids.add(sid)
        counts = _require_dict(entry.get("counts"), f"strata[{idx}].counts")
        evaluable = _require_nonneg_int(counts.get("evaluable"), f"strata[{idx}].counts.evaluable")
        unevaluable = _require_nonneg_int(counts.get("unevaluable"), f"strata[{idx}].counts.unevaluable")
        missing = _require_nonneg_int(counts.get("missing"), f"strata[{idx}].counts.missing")
        total = _require_nonneg_int(
            counts.get("total_strata_records"), f"strata[{idx}].counts.total_strata_records"
        )
        if evaluable + unevaluable + missing != total:
            raise CrossProjectReceiptError(
                f"Iris strata[{idx}] counts do not sum to total_strata_records"
            )
        normalized_strata.append({
            "scenario_id": sid,
            "compound_arm": _require_nonempty_str(entry.get("compound_arm"), f"strata[{idx}].compound_arm"),
            "counts": {
                "evaluable": evaluable,
                "unevaluable": unevaluable,
                "missing": missing,
                "total_strata_records": total,
            },
        })

    # Verify pins
    pins = _require_dict(doc.get("input_pins"), "receipt.input_pins")
    gap_sha = _require_sha256(pins.get("evidence_gap_matrix_sha256"), "input_pins.evidence_gap_matrix_sha256")
    strata_sha = _require_sha256(pins.get("strata_fixture_sha256"), "input_pins.strata_fixture_sha256")
    pw_receipt_sha = _require_sha256(
        pins.get("paired_washout_receipt_sha256"), "input_pins.paired_washout_receipt_sha256"
    )
    pw_results_sha = _require_sha256(
        pins.get("paired_washout_results_sha256"), "input_pins.paired_washout_results_sha256"
    )
    pw_assump_sha = _require_sha256(
        pins.get("paired_washout_assumptions_sha256"), "input_pins.paired_washout_assumptions_sha256"
    )
    if doc.get("evidence_gap_matrix_sha256") != gap_sha:
        raise CrossProjectReceiptError("Top-level evidence_gap_matrix_sha256 disagrees with input_pins")
    if doc.get("strata_fixture_sha256") != strata_sha:
        raise CrossProjectReceiptError("Top-level strata_fixture_sha256 disagrees with input_pins")
    if doc.get("paired_washout_receipt_sha256") != pw_receipt_sha:
        raise CrossProjectReceiptError("Top-level paired_washout_receipt_sha256 disagrees with input_pins")

    ladder = doc.get("concentration_ladder_policy")
    ladder_summary = None
    if ladder is not None:
        lad = _require_dict(ladder, "receipt.concentration_ladder_policy")
        ladder_range = _require_list(lad.get("ladder_uM"), "concentration_ladder_policy.ladder_uM")
        if len(ladder_range) != 2:
            raise CrossProjectReceiptError("concentration_ladder_policy.ladder_uM must be [low, high]")
        low_um = _require_pos_finite_num(ladder_range[0], "ladder_uM[0]")
        high_um = _require_pos_finite_num(ladder_range[1], "ladder_uM[1]")
        if low_um >= high_um:
            raise CrossProjectReceiptError("concentration_ladder_policy.ladder_uM must be increasing")
        ladder_summary = {
            "compound": _require_nonempty_str(lad.get("compound"), "concentration_ladder_policy.compound"),
            "ladder_uM": [low_um, high_um],
            "ec50_anchor_uM": _require_pos_finite_num(
                lad.get("ec50_anchor_uM"), "concentration_ladder_policy.ec50_anchor_uM"
            ),
            "upper_end_status": _require_nonempty_str(
                lad.get("upper_end_status"), "concentration_ladder_policy.upper_end_status"
            ),
        }

    return _base_intake(
        adapter=schema,
        source_repo=expected_project,
        source_schema=schema,
        domain="iris_pigment_washout_simulation",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "evidence_gap_matrix_sha256": gap_sha,
            "strata_fixture_sha256": strata_sha,
            "paired_washout_receipt_sha256": pw_receipt_sha,
            "paired_washout_results_sha256": pw_results_sha,
            "paired_washout_assumptions_sha256": pw_assump_sha,
        },
        summary={
            "synthetic_only": True,
            "pooled_statistics_reported": False,
            "wilson_intervals_reported": False,
            "paired_washout_scenario_count": len(normalized_pw_scenarios),
            "paired_washout_per_scenario_counts": normalized_pw_scenarios,
            "strata_audit_scenario_count": len(normalized_strata),
            "strata_per_scenario_counts": normalized_strata,
            "concentration_ladder_policy": ladder_summary,
        },
        enforced_boundaries={
            "isotope_readout_mandatory": True,
            "isotope_readout_field": isotope_field,
            "human_intervention_authorized": False,
            "owner_wet_lab_gates_pending": True,
            "pooled_statistics_reported": False,
            "wilson_intervals_reported": False,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 3: organoid-oxygen-lab


def adapt_oxygen_mesh_sensitivity(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``organoid-oxygen-lab/mesh-sensitivity/1``."""
    _require_exact_str(doc, "schema", "organoid-oxygen-lab/mesh-sensitivity/1", "receipt")
    _require_exact_bool(doc, "synthetic", True, "receipt")
    _require_exact_bool(doc, "biological_calibration_established", False, "receipt")
    _require_exact_str(doc, "scientific_review", STATUS_NOT_REVIEWED, "receipt")

    prov = _require_dict(doc.get("provenance"), "receipt.provenance")
    _require_exact_bool(prov, "biological_calibration_established", False, "provenance")
    _require_exact_str(prov, "scientific_review", STATUS_NOT_REVIEWED, "provenance")
    params_sha = _require_sha256(doc.get("parameters_sha256"), "receipt.parameters_sha256")
    if prov.get("parameters_sha256") != params_sha:
        raise CrossProjectReceiptError("provenance.parameters_sha256 disagrees with parameters_sha256")
    input_sha = doc.get("input_sha256")
    if input_sha is not None:
        input_sha = _require_sha256(input_sha, "receipt.input_sha256")

    boundaries = _require_dict(doc.get("boundaries"), "receipt.boundaries")
    _require_exact_bool(boundaries, "numerical_discretization_only", True, "boundaries")
    _require_exact_bool(boundaries, "not_biological_calibration", True, "boundaries")
    _require_exact_bool(boundaries, "not_physical_equivalence", True, "boundaries")
    _require_exact_bool(boundaries, "not_a_pump_flow", True, "boundaries")
    _require_exact_bool(boundaries, "threshold_not_hypoxia", True, "boundaries")
    _require_exact_bool(boundaries, "illustrative_parameters_only", True, "boundaries")

    nodes_raw = _require_list(doc.get("nodes"), "receipt.nodes")
    if len(nodes_raw) < 2:
        raise CrossProjectReceiptError("mesh-sensitivity nodes must contain at least 2 levels")
    nodes = [_require_pos_int(n, f"nodes[{i}]") for i, n in enumerate(nodes_raw)]
    if any(nodes[i] >= nodes[i + 1] for i in range(len(nodes) - 1)):
        raise CrossProjectReceiptError("mesh-sensitivity nodes must be strictly increasing")

    meshes = _require_list(doc.get("meshes"), "receipt.meshes")
    if len(meshes) != len(nodes):
        raise CrossProjectReceiptError("mesh-sensitivity meshes length does not match nodes")

    ref_mesh = _require_dict(doc.get("reference_mesh"), "receipt.reference_mesh")
    ref_nodes = _require_pos_int(ref_mesh.get("nodes"), "reference_mesh.nodes")
    if ref_nodes != nodes[-1]:
        raise CrossProjectReceiptError("reference_mesh.nodes must match the finest mesh in nodes")

    diag = _require_dict(doc.get("diagnostics"), "receipt.diagnostics")
    orders_raw = _require_list(
        doc.get("observed_convergence_orders"), "receipt.observed_convergence_orders"
    )
    cleaned_orders = []
    for idx, pair in enumerate(orders_raw):
        p = _require_dict(pair, f"observed_convergence_orders[{idx}]")
        cleaned_orders.append({
            "coarse_nodes": _require_pos_int(p.get("coarse_nodes"), f"orders[{idx}].coarse_nodes"),
            "fine_nodes": _require_pos_int(p.get("fine_nodes"), f"orders[{idx}].fine_nodes"),
            "observed_order_linf_mol_m3": (
                None if p.get("observed_order_linf_mol_m3") is None
                else _require_finite_num(p.get("observed_order_linf_mol_m3"), f"orders[{idx}].linf")
            ),
            "observed_order_l1_mol_m3": (
                None if p.get("observed_order_l1_mol_m3") is None
                else _require_finite_num(p.get("observed_order_l1_mol_m3"), f"orders[{idx}].l1")
            ),
            "observed_order_l2_mol_m3": (
                None if p.get("observed_order_l2_mol_m3") is None
                else _require_finite_num(p.get("observed_order_l2_mol_m3"), f"orders[{idx}].l2")
            ),
        })

    base_params = _require_dict(doc.get("base_parameters"), "receipt.base_parameters")
    radius_um = _require_pos_finite_num(base_params.get("radius_um"), "base_parameters.radius_um")

    return _base_intake(
        adapter="organoid-oxygen-lab/mesh-sensitivity/1",
        source_repo="organoid-oxygen-lab",
        source_schema="organoid-oxygen-lab/mesh-sensitivity/1",
        domain="organoid_oxygen_numerical_verification",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "parameters_sha256": params_sha,
            "input_sha256": input_sha,
        },
        summary={
            "geometry": _require_nonempty_str(doc.get("geometry"), "receipt.geometry", max_len=64),
            "radius_um": radius_um,
            "nodes": nodes,
            "reference_nodes": ref_nodes,
            "reference_core_oxygen_mol_m3": _require_finite_num(
                ref_mesh.get("core_oxygen_mol_m3"), "reference_mesh.core_oxygen_mol_m3"
            ),
            "reference_surface_oxygen_mol_m3": _require_finite_num(
                ref_mesh.get("surface_oxygen_mol_m3"), "reference_mesh.surface_oxygen_mol_m3"
            ),
            "linf_monotone_nonincreasing": _require_bool(
                diag.get("linf_monotone_nonincreasing"), "diagnostics.linf_monotone_nonincreasing"
            ),
            "l1_monotone_nonincreasing": _require_bool(
                diag.get("l1_monotone_nonincreasing"), "diagnostics.l1_monotone_nonincreasing"
            ),
            "l2_monotone_nonincreasing": _require_bool(
                diag.get("l2_monotone_nonincreasing"), "diagnostics.l2_monotone_nonincreasing"
            ),
            "max_surface_influx_conservation_residual": _require_finite_num(
                diag.get("max_surface_influx_conservation_residual"),
                "diagnostics.max_surface_influx_conservation_residual",
            ),
            "observed_convergence_orders": cleaned_orders,
        },
        enforced_boundaries={
            "biological_calibration_established": False,
            "numerical_discretization_only": True,
            "not_biological_calibration": True,
            "not_physical_equivalence": True,
            "not_a_pump_flow": True,
            "threshold_not_hypoxia": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


def adapt_oxygen_phenotyping_size_sensitivity(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``organoid-oxygen-lab/phenotyping-size-sensitivity/1``."""
    _require_exact_str(doc, "schema", "organoid-oxygen-lab/phenotyping-size-sensitivity/1", "receipt")
    _require_exact_bool(doc, "synthetic", True, "receipt")
    _require_exact_bool(doc, "biological_calibration_established", False, "receipt")
    _require_exact_str(doc, "scientific_review", STATUS_NOT_REVIEWED, "receipt")

    input_sha = _require_sha256(doc.get("input_sha256"), "receipt.input_sha256")
    prov = _require_dict(doc.get("provenance"), "receipt.provenance")
    _require_exact_bool(prov, "biological_calibration_established", False, "provenance")
    _require_exact_str(prov, "scientific_review", STATUS_NOT_REVIEWED, "provenance")
    _require_exact_str(prov, "shape_assumption", REQUIRED_OXYGEN_SHAPE_ASSUMPTION, "provenance")
    _require_exact_str(prov, "kinetic_parameters_status", "illustrative_uncalibrated", "provenance")
    if prov.get("input_sha256") != input_sha:
        raise CrossProjectReceiptError("provenance.input_sha256 disagrees with input_sha256")
    kinetics_sha = _require_sha256(
        prov.get("kinetic_parameters_sha256"), "provenance.kinetic_parameters_sha256"
    )
    um_per_px = _require_pos_finite_num(prov.get("um_per_px"), "provenance.um_per_px")
    scale_provenance = _require_nonempty_str(
        prov.get("scale_provenance"), "provenance.scale_provenance"
    )
    calibration_verified = _require_bool(
        prov.get("calibration_verified"), "provenance.calibration_verified"
    )
    development_only = _require_bool(
        prov.get("development_only"), "provenance.development_only"
    )

    boundaries = _require_dict(doc.get("boundaries"), "receipt.boundaries")
    _require_exact_bool(boundaries, "biological_calibration_established", False, "boundaries")
    _require_exact_bool(boundaries, "illustrative_uncalibrated_kinetics", True, "boundaries")
    _require_exact_bool(boundaries, "not_a_hypoxia_or_viability_claim", True, "boundaries")
    _require_exact_bool(boundaries, "not_a_pump_flow", True, "boundaries")
    _require_exact_bool(
        boundaries, "shape_assumption_explicit_not_verified_3d_geometry", True, "boundaries"
    )
    _require_exact_bool(boundaries, "scientific_review_established", False, "boundaries")

    rad = _require_dict(doc.get("radius_interval_um"), "receipt.radius_interval_um")
    r_min = _require_pos_finite_num(rad.get("min"), "radius_interval_um.min")
    r_med = _require_pos_finite_num(rad.get("median"), "radius_interval_um.median")
    r_max = _require_pos_finite_num(rad.get("max"), "radius_interval_um.max")
    if not (r_min <= r_med <= r_max):
        raise CrossProjectReceiptError("radius_interval_um must be monotonic (min <= median <= max)")

    ranges = _require_dict(doc.get("propagated_ranges"), "receipt.propagated_ranges")
    core = _require_dict(ranges.get("core_oxygen_mol_m3"), "propagated_ranges.core_oxygen_mol_m3")
    core_low = _require_finite_num(core.get("lower_at_max_radius"), "core_oxygen.lower_at_max_radius")
    core_med = _require_finite_num(core.get("median_radius"), "core_oxygen.median_radius")
    core_high = _require_finite_num(core.get("upper_at_min_radius"), "core_oxygen.upper_at_min_radius")
    core_span = _require_finite_num(core.get("span_mol_m3"), "core_oxygen.span_mol_m3")
    if not (core_low <= core_med + 1e-12 and core_med <= core_high + 1e-12):
        raise CrossProjectReceiptError(
            "propagated core_oxygen_mol_m3 bounds are not ordered (lower <= median <= upper)"
        )
    if core_span < -1e-12:
        raise CrossProjectReceiptError("propagated core_oxygen_mol_m3.span_mol_m3 must be non-negative")

    anox = _require_dict(
        ranges.get("fraction_volume_below_anoxic_threshold"),
        "propagated_ranges.fraction_volume_below_anoxic_threshold",
    )
    rep = _require_dict(
        ranges.get("fraction_volume_below_reporting_threshold"),
        "propagated_ranges.fraction_volume_below_reporting_threshold",
    )

    return _base_intake(
        adapter="organoid-oxygen-lab/phenotyping-size-sensitivity/1",
        source_repo="organoid-oxygen-lab",
        source_schema="organoid-oxygen-lab/phenotyping-size-sensitivity/1",
        domain="organoid_phenotyping_to_oxygen_sensitivity",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "input_schema": _require_nonempty_str(prov.get("input_schema"), "provenance.input_schema"),
            "input_sha256": input_sha,
            "kinetic_parameters_sha256": kinetics_sha,
        },
        summary={
            "um_per_px": um_per_px,
            "scale_provenance": scale_provenance,
            "shape_assumption": REQUIRED_OXYGEN_SHAPE_ASSUMPTION,
            "calibration_verified": calibration_verified,
            "development_only": development_only,
            "radius_interval_um": {"min": r_min, "median": r_med, "max": r_max},
            "core_oxygen_mol_m3": {
                "lower_at_max_radius": core_low,
                "median_radius": core_med,
                "upper_at_min_radius": core_high,
                "span_mol_m3": core_span,
            },
            "fraction_volume_below_anoxic_threshold": {
                "anoxic_threshold_mol_m3": _require_finite_num(
                    anox.get("anoxic_threshold_mol_m3"), "anoxic.anoxic_threshold_mol_m3"
                ),
                "min": _require_finite_num(anox.get("min"), "anoxic.min"),
                "median_radius": _require_finite_num(anox.get("median_radius"), "anoxic.median_radius"),
                "max": _require_finite_num(anox.get("max"), "anoxic.max"),
            },
            "fraction_volume_below_reporting_threshold": {
                "reporting_threshold_mol_m3": _require_finite_num(
                    rep.get("reporting_threshold_mol_m3"), "reporting.reporting_threshold_mol_m3"
                ),
                "min": _require_finite_num(rep.get("min"), "reporting.min"),
                "median_radius": _require_finite_num(rep.get("median_radius"), "reporting.median_radius"),
                "max": _require_finite_num(rep.get("max"), "reporting.max"),
            },
        },
        enforced_boundaries={
            "biological_calibration_established": False,
            "illustrative_uncalibrated_kinetics": True,
            "not_a_hypoxia_or_viability_claim": True,
            "not_a_pump_flow": True,
            "shape_assumption_explicit_not_verified_3d_geometry": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 4: bioprinting-workbench custody


BIOPRINT_CUSTODY_KEYS = frozenset({
    "schema",
    "canonicalization",
    "artifactSchema",
    "artifactSha256",
    "artifactBytes",
    "carrierClass",
    "biologicalMaterialPresent",
    "robotActuationAuthorized",
    "clinicalOrSurgicalRelease",
    "humanReviewRequired",
    "custodyCheckpoints",
})


def adapt_bioprint_inert_custody(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``bioprinting-workbench/inert-custody-receipt/1``."""
    extra = set(doc) - BIOPRINT_CUSTODY_KEYS
    missing = BIOPRINT_CUSTODY_KEYS - set(doc)
    if extra or missing:
        raise CrossProjectReceiptError(
            "bioprinting inert-custody receipt keys mismatch "
            f"(missing={sorted(missing)}, unexpected={sorted(extra)})"
        )

    _require_exact_str(doc, "schema", "bioprinting-workbench/inert-custody-receipt/1", "receipt")
    _require_exact_str(doc, "canonicalization", "sorted-json-lf/1", "receipt")
    artifact_schema = _require_nonempty_str(doc.get("artifactSchema"), "receipt.artifactSchema")
    if artifact_schema not in SUPPORTED_BIOPRINT_ARTIFACT_SCHEMAS:
        raise CrossProjectReceiptError(
            f"Unsupported bioprinting custody artifactSchema: {artifact_schema!r}"
        )
    artifact_sha = _require_sha256(doc.get("artifactSha256"), "receipt.artifactSha256")
    artifact_bytes = _require_pos_int(doc.get("artifactBytes"), "receipt.artifactBytes")

    # Strict inert custody flags
    _require_exact_str(doc, "carrierClass", "inert_simulation_record", "receipt")
    _require_exact_bool(doc, "biologicalMaterialPresent", False, "receipt")
    _require_exact_bool(doc, "robotActuationAuthorized", False, "receipt")
    _require_exact_bool(doc, "clinicalOrSurgicalRelease", False, "receipt")
    _require_exact_bool(doc, "humanReviewRequired", True, "receipt")

    cp = _require_dict(doc.get("custodyCheckpoints"), "receipt.custodyCheckpoints")
    cp_keys = {"producer", "handoffId", "verificationMethod"}
    if set(cp) != cp_keys:
        raise CrossProjectReceiptError("custodyCheckpoints must contain exact documented keys")
    producer = _require_nonempty_str(cp.get("producer"), "custodyCheckpoints.producer", max_len=128)
    handoff_id = _require_nonempty_str(cp.get("handoffId"), "custodyCheckpoints.handoffId", max_len=96)
    if not HANDOFF_ID_RE.fullmatch(handoff_id):
        raise CrossProjectReceiptError(f"Invalid custodyCheckpoints.handoffId: {handoff_id!r}")
    _require_exact_str(cp, "verificationMethod", "sha256", "custodyCheckpoints")

    return _base_intake(
        adapter="bioprinting-workbench/inert-custody-receipt/1",
        source_repo="bioprinting-workbench",
        source_schema="bioprinting-workbench/inert-custody-receipt/1",
        domain="bioprinting_inert_custody",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "artifact_schema": artifact_schema,
            "artifact_sha256": artifact_sha,
            "artifact_bytes": artifact_bytes,
        },
        summary={
            "canonicalization": "sorted-json-lf/1",
            "producer": producer,
            "handoff_id": handoff_id,
            "verification_method": "sha256",
            "artifact_schema": artifact_schema,
            "artifact_bytes": artifact_bytes,
        },
        enforced_boundaries={
            "carrierClass": "inert_simulation_record",
            "biologicalMaterialPresent": False,
            "robotActuationAuthorized": False,
            "clinicalOrSurgicalRelease": False,
            "humanReviewRequired": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 5: humanoid-robotics


def _extract_humanoid_evidence_pins(evidence: Any) -> tuple[dict[str, Any], int, int]:
    ev = _require_dict(evidence, "receipt.evidence")
    if not ev:
        raise CrossProjectReceiptError("humanoid audit evidence must be non-empty")
    pins: dict[str, Any] = {}
    verified_count = 0
    for key, raw_row in sorted(ev.items()):
        row = _require_dict(raw_row, f"evidence.{key}")
        project = _require_nonempty_str(row.get("project"), f"evidence.{key}.project", max_len=128)
        artifact = _require_nonempty_str(row.get("artifact"), f"evidence.{key}.artifact", max_len=500)
        expected = _require_sha256(row.get("expected_sha256"), f"evidence.{key}.expected_sha256")
        actual = row.get("actual_sha256")
        if actual is not None:
            actual = _require_sha256(actual, f"evidence.{key}.actual_sha256")
        verified = _require_bool(row.get("verified"), f"evidence.{key}.verified")
        if verified and actual != expected:
            raise CrossProjectReceiptError(
                f"evidence.{key} claims verified=true but actual_sha256 != expected_sha256"
            )
        if verified:
            verified_count += 1
        pins[key] = {
            "project": project,
            "artifact": artifact,
            "expected_sha256": expected,
            "actual_sha256": actual,
            "verified": verified,
        }
    return pins, verified_count, len(pins)


def adapt_humanoid_audit_receipt(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize humanoid-robotics task/readiness/variant audit receipts."""
    schema = _require_nonempty_str(doc.get("schema"), "receipt.schema", max_len=128)
    if schema not in HUMANOID_SCHEMAS:
        raise CrossProjectReceiptError(f"Unsupported humanoid-robotics schema: {schema!r}")

    _require_exact_bool(doc, "manufacturing_release", False, "receipt")
    _require_exact_bool(doc, "physical_operation_authorized", False, "receipt")

    robot_id = _require_nonempty_str(doc.get("robot_id"), "receipt.robot_id", max_len=128)
    status = _require_nonempty_str(doc.get("status"), "receipt.status", max_len=128)
    blockers = _require_list(doc.get("blockers"), "receipt.blockers")
    evidence_pins, verified_pins, total_pins = _extract_humanoid_evidence_pins(doc.get("evidence"))

    enforced: dict[str, Any] = {
        "manufacturing_release": False,
        "physical_operation_authorized": False,
        "inert_simulation_logistics_only": True,
        "scientific_review": STATUS_NOT_REVIEWED,
    }

    if schema == "humanoid-robotics/task-audit/1":
        task_id = _require_nonempty_str(doc.get("task_id"), "receipt.task_id", max_len=128)
        site = _require_nonempty_str(doc.get("site"), "receipt.site", max_len=128)
        zone = _require_nonempty_str(doc.get("zone"), "receipt.zone", max_len=64)
        booking = _require_dict(doc.get("booking"), "receipt.booking")
        energy = _require_dict(doc.get("energy"), "receipt.energy")
        summary: dict[str, Any] = {
            "audit_kind": "task_rehearsal",
            "task_id": task_id,
            "robot_id": robot_id,
            "site": site,
            "zone": zone,
            "status": status,
            "blocker_count": len(blockers),
            "verified_evidence_pins": verified_pins,
            "total_evidence_pins": total_pins,
            "booking": {
                "start_minute": _require_finite_num(booking.get("start_minute"), "booking.start_minute"),
                "end_minute": (
                    None if booking.get("end_minute") is None
                    else _require_finite_num(booking.get("end_minute"), "booking.end_minute")
                ),
                "scenario": _require_nonempty_str(booking.get("scenario"), "booking.scenario", max_len=128),
            },
            "energy": {
                "requested_kwh": (
                    None if energy.get("requested_kwh") is None
                    else _require_finite_num(energy.get("requested_kwh"), "energy.requested_kwh")
                ),
                "credited_kwh": (
                    None if energy.get("credited_kwh") is None
                    else _require_finite_num(energy.get("credited_kwh"), "energy.credited_kwh")
                ),
            },
        }
    elif schema == "humanoid-robotics/readiness-audit/1":
        _require_exact_str(doc, "scope", "simulation_only", "receipt")
        _require_exact_bool(doc, "eligible_for_fabrication", False, "receipt")
        check_id = _require_nonempty_str(doc.get("check_id"), "receipt.check_id", max_len=128)
        eligible_sim = _require_bool(
            doc.get("eligible_for_simulation_rehearsal"), "receipt.eligible_for_simulation_rehearsal"
        )
        blocker_count = _require_nonneg_int(doc.get("blocker_count"), "receipt.blocker_count")
        if blocker_count != len(blockers):
            raise CrossProjectReceiptError("readiness-audit blocker_count disagrees with blockers length")
        integrity_blockers = _require_list(doc.get("integrity_blockers"), "receipt.integrity_blockers")
        enforced["eligible_for_fabrication"] = False
        enforced["scope"] = "simulation_only"
        site_gates = doc.get("site_construction_gates")
        unresolved_site_gates = None
        if isinstance(site_gates, dict):
            unresolved_site_gates = _require_nonneg_int(
                site_gates.get("unresolved_count"), "site_construction_gates.unresolved_count"
            )
        summary = {
            "audit_kind": "readiness_gates",
            "check_id": check_id,
            "robot_id": robot_id,
            "status": status,
            "eligible_for_simulation_rehearsal": eligible_sim,
            "eligible_for_fabrication": False,
            "integrity_blocker_count": len(integrity_blockers),
            "blocker_count": blocker_count,
            "unresolved_site_construction_gates": unresolved_site_gates,
            "verified_evidence_pins": verified_pins,
            "total_evidence_pins": total_pins,
        }
    else:
        # humanoid-robotics/variant-audit/1
        _require_exact_str(doc, "scope", "simulation_only", "receipt")
        comparison_id = _require_nonempty_str(
            doc.get("comparison_id"), "receipt.comparison_id", max_len=128
        )
        variants = _require_list(doc.get("variants"), "receipt.variants")
        variant_ids = [
            _require_nonempty_str(
                _require_dict(v, f"variants[{i}]").get("variant_id"),
                f"variants[{i}].variant_id",
                max_len=128,
            )
            for i, v in enumerate(variants)
        ]
        comp_sum = doc.get("comparison_summary")
        all_checked_zero = None
        if isinstance(comp_sum, dict):
            all_checked_zero = _require_bool(
                comp_sum.get("all_checked_poses_zero"),
                "comparison_summary.all_checked_poses_zero",
            )
        enforced["scope"] = "simulation_only"
        summary = {
            "audit_kind": "variant_comparison",
            "comparison_id": comparison_id,
            "robot_id": robot_id,
            "status": status,
            "blocker_count": len(blockers),
            "variant_ids": variant_ids,
            "variant_count": len(variant_ids),
            "all_checked_poses_zero": all_checked_zero,
            "verified_evidence_pins": verified_pins,
            "total_evidence_pins": total_pins,
        }

    return _base_intake(
        adapter=schema,
        source_repo="humanoid-robotics",
        source_schema=schema,
        domain="humanoid_inert_logistics_simulation",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={"evidence": evidence_pins},
        summary=summary,
        enforced_boundaries=enforced,
    )


# --------------------------------------------------------------------------- shared fail-closed helpers


def _require_exact_keys(
    mapping: dict[str, Any],
    expected: frozenset[str] | set[str],
    context: str,
) -> None:
    extra = set(mapping) - set(expected)
    missing = set(expected) - set(mapping)
    if extra or missing:
        raise CrossProjectReceiptError(
            f"{context} keys mismatch (missing={sorted(missing)}, unexpected={sorted(extra)})"
        )


def _require_nonneg_finite_num(value: Any, label: str) -> float:
    val = _require_finite_num(value, label)
    if val < 0:
        raise CrossProjectReceiptError(f"{label} must be a non-negative finite number")
    return val


def _require_minute_pair(value: Any, label: str, *, max_minute: int = 1440) -> list[int]:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or any(type(bound) is not int for bound in value)
        or not 0 <= value[0] < value[1] <= max_minute
    ):
        raise CrossProjectReceiptError(
            f"{label} must be [start_minute, end_minute] with integers 0 <= start < end <= {max_minute}"
        )
    return [value[0], value[1]]


def _canonical_sorted_json_lf_bytes(node: dict[str, Any], context: str) -> bytes:
    """Canonical ``sorted-json-lf/1`` bytes for scalar-only objects (producer mirror)."""
    for key, value in node.items():
        if isinstance(value, (dict, list)):
            raise CrossProjectReceiptError(
                f"{context} canonicalization supports only scalar values (nested value at {key!r})"
            )
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise CrossProjectReceiptError(
                f"{context} canonicalization supports only string, number, boolean and null values"
            )
    text = json.dumps(
        node, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return (text + "\n").encode("utf-8")


# --------------------------------------------------------------------------- Adapter 6: open-construction-equipment operating cycles


OCE_OPERATING_CYCLES_SCHEMA = "open-construction-equipment/operating-cycles/1"
OCE_MAX_OPERATING_CYCLE_DAYS = 30
OCE_EXPECTED_HUMAN_GATE_COUNT = 15
OCE_ANONYMOUS_SITE_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,63}$")
OCE_BG_GATE_RE = re.compile(r"^BG-\d{3}$")
OCE_ALLOWED_CYCLE_DOMAINS = frozenset({"dry_yard", "agriculture_support", "utility_corridor"})
OCE_ALLOWED_CADENCE_UNITS = frozenset({"day", "week"})
OCE_OPERATING_CYCLES_KEYS = frozenset({
    "schema",
    "schema_version",
    "export_id",
    "status",
    "unit_system",
    "platform_id",
    "component_id",
    "project_id",
    "days",
    "component_manifest_pin",
    "privacy_boundary",
    "authorization_boundaries",
    "construction_authorized",
    "physical_operation_authorized",
    "physical_validation_performed",
    "one_time_construction_energy_included",
    "cumulative_operating_energy",
    "charging_window_assumptions",
    "daily_operating_ledger",
    "work_package_recurring_totals",
    "human_gate_rollup",
    "provenance",
    "notice",
})
OCE_MANIFEST_PIN_KEYS = frozenset({"export_id", "sha256", "source"})
OCE_PRIVACY_KEYS = frozenset({
    "anonymous_site_label",
    "site_known",
    "site_identity_retained",
    "fail_closed_privacy_enforced",
})
OCE_AUTHORIZATION_KEYS = frozenset({
    "construction_authorized",
    "physical_operation_authorized",
    "physical_validation_performed",
    "one_time_construction_energy_included",
})
OCE_CUMULATIVE_KEYS = frozenset({
    "ledger_scope",
    "energy_unit",
    "data_classification",
    "measured_loader_performance",
    "one_time_construction_energy_included",
    "construction_energy_ledger_mutated",
    "day_count",
    "modeled_cumulative_operating_hours",
    "modeled_cumulative_delivered_kwh",
    "modeled_cumulative_charger_input_kwh",
    "separation_notice",
})
OCE_WINDOW_KEYS = frozenset({
    "window_label",
    "data_classification",
    "charger_input_kw",
    "charging_efficiency",
    "window_duration_h",
    "preferred_source",
    "window_max_input_kwh",
    "window_max_delivered_kwh",
    "daily_window_utilization_fraction",
    "fits_single_daily_window",
    "basis",
})
OCE_DAILY_ROW_KEYS = frozenset({
    "day_index",
    "modeled_delivered_kwh",
    "modeled_operating_hours",
    "modeled_charger_input_kwh",
    "cumulative_delivered_kwh",
    "cumulative_charger_input_kwh",
})
OCE_PACKAGE_ROW_KEYS = frozenset({
    "cycle_id",
    "domain",
    "cadence_unit",
    "modeled_daily_energy_kwh",
    "modeled_daily_operating_hours",
    "modeled_cumulative_energy_kwh",
    "modeled_cumulative_operating_hours",
})
OCE_ROLLUP_KEYS = frozenset({
    "human_gates_total",
    "human_gates_resolved",
    "all_human_gates_unresolved",
    "unresolved_human_gate_ids",
    "days_reviewed",
    "rollup_notice",
})
OCE_PROVENANCE_KEYS = frozenset({
    "sourceType",
    "statement",
    "aiAuthored",
    "ownerSupplied",
    "siteSupplied",
    "physicalValidationPerformed",
})


def adapt_oce_operating_cycles(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``open-construction-equipment/operating-cycles/1``."""
    _require_exact_keys(doc, OCE_OPERATING_CYCLES_KEYS, "receipt")
    _require_exact_str(doc, "schema", OCE_OPERATING_CYCLES_SCHEMA, "receipt")
    _require_exact_str(doc, "schema_version", "1.0.0", "receipt")
    _require_exact_str(doc, "status", "SYNTHETIC_UNREVIEWED", "receipt")
    _require_exact_str(doc, "unit_system", "SI", "receipt")
    _require_exact_str(doc, "platform_id", "OCE-CTL-01", "receipt")
    _require_exact_str(doc, "component_id", "BF-001", "receipt")
    _require_exact_str(doc, "project_id", "BUNKER-01", "receipt")
    export_id = _require_nonempty_str(doc.get("export_id"), "receipt.export_id", max_len=128)
    days = _require_pos_int(doc.get("days"), "receipt.days")
    if days > OCE_MAX_OPERATING_CYCLE_DAYS:
        raise CrossProjectReceiptError(
            f"receipt.days must not exceed {OCE_MAX_OPERATING_CYCLE_DAYS}"
        )
    for key in (
        "construction_authorized",
        "physical_operation_authorized",
        "physical_validation_performed",
        "one_time_construction_energy_included",
    ):
        _require_exact_bool(doc, key, False, "receipt")

    pin = _require_dict(doc.get("component_manifest_pin"), "receipt.component_manifest_pin")
    _require_exact_keys(pin, OCE_MANIFEST_PIN_KEYS, "receipt.component_manifest_pin")
    _require_exact_str(
        pin, "export_id", "BUNKER-01-COMPONENT-MANIFEST", "component_manifest_pin"
    )
    manifest_sha = _require_sha256(pin.get("sha256"), "component_manifest_pin.sha256")
    manifest_source = _require_nonempty_str(
        pin.get("source"), "component_manifest_pin.source", max_len=128
    )

    privacy = _require_dict(doc.get("privacy_boundary"), "receipt.privacy_boundary")
    _require_exact_keys(privacy, OCE_PRIVACY_KEYS, "receipt.privacy_boundary")
    site_label = _require_nonempty_str(
        privacy.get("anonymous_site_label"), "privacy_boundary.anonymous_site_label", max_len=64
    )
    if not OCE_ANONYMOUS_SITE_LABEL_RE.fullmatch(site_label):
        raise CrossProjectReceiptError(
            "privacy_boundary.anonymous_site_label has invalid format"
        )
    _require_exact_bool(privacy, "site_known", False, "privacy_boundary")
    _require_exact_bool(privacy, "site_identity_retained", False, "privacy_boundary")
    _require_exact_bool(privacy, "fail_closed_privacy_enforced", True, "privacy_boundary")

    auth = _require_dict(doc.get("authorization_boundaries"), "receipt.authorization_boundaries")
    _require_exact_keys(auth, OCE_AUTHORIZATION_KEYS, "receipt.authorization_boundaries")
    for key in sorted(auth):
        _require_exact_bool(auth, key, False, "authorization_boundaries")

    cumulative = _require_dict(
        doc.get("cumulative_operating_energy"), "receipt.cumulative_operating_energy"
    )
    _require_exact_keys(cumulative, OCE_CUMULATIVE_KEYS, "receipt.cumulative_operating_energy")
    _require_exact_str(
        cumulative, "ledger_scope", "RECURRING_OUTDOOR_OPERATING_ONLY", "cumulative_operating_energy"
    )
    _require_exact_str(cumulative, "energy_unit", "kWh", "cumulative_operating_energy")
    _require_exact_str(
        cumulative, "data_classification", "synthetic_assumption", "cumulative_operating_energy"
    )
    _require_exact_bool(
        cumulative, "measured_loader_performance", False, "cumulative_operating_energy"
    )
    _require_exact_bool(
        cumulative, "one_time_construction_energy_included", False, "cumulative_operating_energy"
    )
    _require_exact_bool(
        cumulative, "construction_energy_ledger_mutated", False, "cumulative_operating_energy"
    )
    if cumulative.get("day_count") != days:
        raise CrossProjectReceiptError(
            "cumulative_operating_energy.day_count must equal receipt.days"
        )
    cum_hours = _require_pos_finite_num(
        cumulative.get("modeled_cumulative_operating_hours"),
        "cumulative_operating_energy.modeled_cumulative_operating_hours",
    )
    cum_delivered = _require_pos_finite_num(
        cumulative.get("modeled_cumulative_delivered_kwh"),
        "cumulative_operating_energy.modeled_cumulative_delivered_kwh",
    )
    cum_charger_input = _require_pos_finite_num(
        cumulative.get("modeled_cumulative_charger_input_kwh"),
        "cumulative_operating_energy.modeled_cumulative_charger_input_kwh",
    )
    _require_nonempty_str(
        cumulative.get("separation_notice"), "cumulative_operating_energy.separation_notice"
    )

    window = _require_dict(
        doc.get("charging_window_assumptions"), "receipt.charging_window_assumptions"
    )
    _require_exact_keys(window, OCE_WINDOW_KEYS, "receipt.charging_window_assumptions")
    window_label = _require_nonempty_str(
        window.get("window_label"), "charging_window_assumptions.window_label", max_len=128
    )
    _require_exact_str(
        window, "data_classification", "synthetic_assumption", "charging_window_assumptions"
    )
    charger_kw = _require_pos_finite_num(
        window.get("charger_input_kw"), "charging_window_assumptions.charger_input_kw"
    )
    efficiency = _require_pos_finite_num(
        window.get("charging_efficiency"), "charging_window_assumptions.charging_efficiency"
    )
    if efficiency > 1.0:
        raise CrossProjectReceiptError(
            "charging_window_assumptions.charging_efficiency must not exceed 1"
        )
    duration_h = _require_pos_finite_num(
        window.get("window_duration_h"), "charging_window_assumptions.window_duration_h"
    )
    if duration_h > 24.0:
        raise CrossProjectReceiptError(
            "charging_window_assumptions.window_duration_h must not exceed 24"
        )
    _require_nonempty_str(
        window.get("preferred_source"), "charging_window_assumptions.preferred_source"
    )
    _require_nonempty_str(window.get("basis"), "charging_window_assumptions.basis")
    window_max_input = _require_pos_finite_num(
        window.get("window_max_input_kwh"), "charging_window_assumptions.window_max_input_kwh"
    )
    window_max_delivered = _require_pos_finite_num(
        window.get("window_max_delivered_kwh"), "charging_window_assumptions.window_max_delivered_kwh"
    )
    utilization = _require_nonneg_finite_num(
        window.get("daily_window_utilization_fraction"),
        "charging_window_assumptions.daily_window_utilization_fraction",
    )
    fits_single_window = _require_bool(
        window.get("fits_single_daily_window"),
        "charging_window_assumptions.fits_single_daily_window",
    )
    if not math.isclose(window_max_input, charger_kw * duration_h, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError(
            "charging_window_assumptions.window_max_input_kwh does not reconcile with charger power"
        )
    if not math.isclose(window_max_delivered, window_max_input * efficiency, rel_tol=0, abs_tol=1e-4):
        raise CrossProjectReceiptError(
            "charging_window_assumptions.window_max_delivered_kwh does not reconcile with efficiency"
        )

    raw_daily = _require_list(doc.get("daily_operating_ledger"), "receipt.daily_operating_ledger")
    if len(raw_daily) != days:
        raise CrossProjectReceiptError(
            "receipt.daily_operating_ledger must contain exactly one row per day"
        )
    delivered_values: list[float] = []
    charger_input_values: list[float] = []
    hours_values: list[float] = []
    for index, item in enumerate(raw_daily):
        name = f"daily_operating_ledger[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, OCE_DAILY_ROW_KEYS, name)
        if row.get("day_index") != index + 1:
            raise CrossProjectReceiptError(f"{name}.day_index must be {index + 1}")
        delivered = _require_pos_finite_num(row.get("modeled_delivered_kwh"), f"{name}.modeled_delivered_kwh")
        hours = _require_pos_finite_num(row.get("modeled_operating_hours"), f"{name}.modeled_operating_hours")
        charger_input = _require_pos_finite_num(
            row.get("modeled_charger_input_kwh"), f"{name}.modeled_charger_input_kwh"
        )
        row_cumulative = _require_pos_finite_num(
            row.get("cumulative_delivered_kwh"), f"{name}.cumulative_delivered_kwh"
        )
        row_cumulative_input = _require_pos_finite_num(
            row.get("cumulative_charger_input_kwh"), f"{name}.cumulative_charger_input_kwh"
        )
        delivered_values.append(delivered)
        charger_input_values.append(charger_input)
        hours_values.append(hours)
        expected_cumulative = round(math.fsum(delivered_values), 6)
        expected_cumulative_input = round(math.fsum(charger_input_values), 6)
        if not math.isclose(row_cumulative, expected_cumulative, rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(f"{name}.cumulative_delivered_kwh does not reconcile")
        if not math.isclose(row_cumulative_input, expected_cumulative_input, rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(
                f"{name}.cumulative_charger_input_kwh does not reconcile"
            )
        if not math.isclose(charger_input, round(delivered / efficiency, 6), rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(
                f"{name}.modeled_charger_input_kwh does not reconcile with charging efficiency"
            )
    total_delivered = round(math.fsum(delivered_values), 6)
    total_hours = round(math.fsum(hours_values), 6)
    total_charger_input = round(math.fsum(charger_input_values), 6)
    if not math.isclose(cum_delivered, total_delivered, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError(
            "cumulative_operating_energy.modeled_cumulative_delivered_kwh does not reconcile with the daily ledger"
        )
    if not math.isclose(cum_hours, total_hours, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError(
            "cumulative_operating_energy.modeled_cumulative_operating_hours does not reconcile with the daily ledger"
        )
    if not math.isclose(cum_charger_input, total_charger_input, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError(
            "cumulative_operating_energy.modeled_cumulative_charger_input_kwh does not reconcile with the daily ledger"
        )

    raw_packages = _require_list(
        doc.get("work_package_recurring_totals"), "receipt.work_package_recurring_totals"
    )
    if not raw_packages:
        raise CrossProjectReceiptError(
            "receipt.work_package_recurring_totals must be a non-empty list"
        )
    seen_cycle_ids: set[str] = set()
    cycle_ids: list[str] = []
    package_daily_energy: list[float] = []
    package_daily_hours: list[float] = []
    package_cumulative_energy: list[float] = []
    package_cumulative_hours: list[float] = []
    for index, item in enumerate(raw_packages):
        name = f"work_package_recurring_totals[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, OCE_PACKAGE_ROW_KEYS, name)
        cycle_id = _require_nonempty_str(row.get("cycle_id"), f"{name}.cycle_id", max_len=64)
        if cycle_id in seen_cycle_ids:
            raise CrossProjectReceiptError(f"{name}.cycle_id is duplicated: {cycle_id!r}")
        seen_cycle_ids.add(cycle_id)
        cycle_ids.append(cycle_id)
        if row.get("domain") not in OCE_ALLOWED_CYCLE_DOMAINS:
            raise CrossProjectReceiptError(
                f"{name}.domain must be one of {', '.join(sorted(OCE_ALLOWED_CYCLE_DOMAINS))}"
            )
        if row.get("cadence_unit") not in OCE_ALLOWED_CADENCE_UNITS:
            raise CrossProjectReceiptError(
                f"{name}.cadence_unit must be one of {', '.join(sorted(OCE_ALLOWED_CADENCE_UNITS))}"
            )
        daily_energy = _require_pos_finite_num(
            row.get("modeled_daily_energy_kwh"), f"{name}.modeled_daily_energy_kwh"
        )
        daily_hours = _require_pos_finite_num(
            row.get("modeled_daily_operating_hours"), f"{name}.modeled_daily_operating_hours"
        )
        cumulative_energy = _require_pos_finite_num(
            row.get("modeled_cumulative_energy_kwh"), f"{name}.modeled_cumulative_energy_kwh"
        )
        cumulative_hours = _require_pos_finite_num(
            row.get("modeled_cumulative_operating_hours"),
            f"{name}.modeled_cumulative_operating_hours",
        )
        if not math.isclose(cumulative_energy, round(daily_energy * days, 6), rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(
                f"{name}.modeled_cumulative_energy_kwh must equal daily energy times days"
            )
        if not math.isclose(cumulative_hours, round(daily_hours * days, 6), rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(
                f"{name}.modeled_cumulative_operating_hours must equal daily hours times days"
            )
        package_daily_energy.append(daily_energy)
        package_daily_hours.append(daily_hours)
        package_cumulative_energy.append(cumulative_energy)
        package_cumulative_hours.append(cumulative_hours)
    package_daily_energy_total = round(math.fsum(package_daily_energy), 6)
    package_daily_hours_total = round(math.fsum(package_daily_hours), 6)
    package_cumulative_energy_total = round(math.fsum(package_cumulative_energy), 6)
    package_cumulative_hours_total = round(math.fsum(package_cumulative_hours), 6)
    if not math.isclose(cum_delivered, round(package_daily_energy_total * days, 6), rel_tol=0, abs_tol=1e-4):
        raise CrossProjectReceiptError(
            "work_package_recurring_totals daily energy does not reconcile with the cumulative ledger"
        )
    if not math.isclose(cum_hours, round(package_daily_hours_total * days, 6), rel_tol=0, abs_tol=1e-4):
        raise CrossProjectReceiptError(
            "work_package_recurring_totals daily hours do not reconcile with the cumulative ledger"
        )
    if not math.isclose(cum_delivered, package_cumulative_energy_total, rel_tol=0, abs_tol=1e-4):
        raise CrossProjectReceiptError(
            "work_package_recurring_totals cumulative energy does not reconcile with the cumulative ledger"
        )
    if not math.isclose(cum_hours, package_cumulative_hours_total, rel_tol=0, abs_tol=1e-4):
        raise CrossProjectReceiptError(
            "work_package_recurring_totals cumulative hours do not reconcile with the cumulative ledger"
        )

    rollup = _require_dict(doc.get("human_gate_rollup"), "receipt.human_gate_rollup")
    _require_exact_keys(rollup, OCE_ROLLUP_KEYS, "receipt.human_gate_rollup")
    total_gates = _require_pos_int(
        rollup.get("human_gates_total"), "human_gate_rollup.human_gates_total"
    )
    if total_gates != OCE_EXPECTED_HUMAN_GATE_COUNT:
        raise CrossProjectReceiptError(
            f"human_gate_rollup.human_gates_total must be {OCE_EXPECTED_HUMAN_GATE_COUNT}"
        )
    if rollup.get("human_gates_resolved") != 0:
        raise CrossProjectReceiptError("human_gate_rollup.human_gates_resolved must be 0")
    _require_exact_bool(rollup, "all_human_gates_unresolved", True, "human_gate_rollup")
    if rollup.get("days_reviewed") != days:
        raise CrossProjectReceiptError("human_gate_rollup.days_reviewed must equal receipt.days")
    gate_ids_raw = _require_list(
        rollup.get("unresolved_human_gate_ids"), "human_gate_rollup.unresolved_human_gate_ids"
    )
    if len(gate_ids_raw) != total_gates:
        raise CrossProjectReceiptError(
            "human_gate_rollup.unresolved_human_gate_ids must hold exactly human_gates_total IDs"
        )
    gate_ids: list[str] = []
    for index, raw_gate in enumerate(gate_ids_raw):
        gate_id = _require_nonempty_str(
            raw_gate, f"human_gate_rollup.unresolved_human_gate_ids[{index}]", max_len=16
        )
        if not OCE_BG_GATE_RE.fullmatch(gate_id):
            raise CrossProjectReceiptError(
                f"human_gate_rollup.unresolved_human_gate_ids[{index}] must match BG-NNN"
            )
        gate_ids.append(gate_id)
    if gate_ids != sorted(gate_ids) or len(set(gate_ids)) != len(gate_ids):
        raise CrossProjectReceiptError(
            "human_gate_rollup.unresolved_human_gate_ids must be sorted and unique"
        )
    _require_nonempty_str(rollup.get("rollup_notice"), "human_gate_rollup.rollup_notice")

    provenance = _require_dict(doc.get("provenance"), "receipt.provenance")
    _require_exact_keys(provenance, OCE_PROVENANCE_KEYS, "receipt.provenance")
    _require_exact_str(provenance, "sourceType", "SYNTHETIC_AGENT_AUTHORED", "provenance")
    _require_exact_bool(provenance, "aiAuthored", True, "provenance")
    for key in ("ownerSupplied", "siteSupplied", "physicalValidationPerformed"):
        _require_exact_bool(provenance, key, False, "provenance")
    _require_nonempty_str(provenance.get("statement"), "provenance.statement")
    _require_nonempty_str(doc.get("notice"), "receipt.notice")

    return _base_intake(
        adapter="open-construction-equipment/operating-cycles/1",
        source_repo="open-construction-equipment",
        source_schema="open-construction-equipment/operating-cycles/1",
        domain="oce_recurring_operating_ledger",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "component_manifest_sha256": manifest_sha,
            "component_manifest_export_id": "BUNKER-01-COMPONENT-MANIFEST",
            "component_manifest_source": manifest_source,
            "export_id": export_id,
            "days": days,
        },
        summary={
            "days": days,
            "export_id": export_id,
            "platform_id": "OCE-CTL-01",
            "component_id": "BF-001",
            "component_manifest_sha256": manifest_sha,
            "site_label": site_label,
            "window_label": window_label,
            "charger_input_kw": charger_kw,
            "charging_efficiency": efficiency,
            "window_duration_h": duration_h,
            "window_max_input_kwh": window_max_input,
            "window_max_delivered_kwh": window_max_delivered,
            "daily_window_utilization_fraction": utilization,
            "fits_single_daily_window": fits_single_window,
            "cumulative_operating_hours": cum_hours,
            "cumulative_delivered_kwh": cum_delivered,
            "cumulative_charger_input_kwh": cum_charger_input,
            "work_package_cycle_ids": cycle_ids,
            "human_gates_total": total_gates,
            "human_gates_resolved": 0,
            "unresolved_human_gate_ids": gate_ids,
        },
        enforced_boundaries={
            "construction_authorized": False,
            "physical_operation_authorized": False,
            "physical_validation_performed": False,
            "one_time_construction_energy_included": False,
            "all_human_gates_unresolved": True,
            "human_gates_resolved": 0,
            "site_known": False,
            "site_identity_retained": False,
            "fail_closed_privacy_enforced": True,
            "ledger_scope": "RECURRING_OUTDOOR_OPERATING_ONLY",
            "data_classification": "synthetic_assumption",
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 7: rural-florida-agriculture storm sequence


FARM_STORM_SEQUENCE_SCHEMA = "synthetic-farm-storm-sequence/1"
FARM_STORM_SEQUENCE_KEYS = frozenset({
    "schema",
    "scope",
    "below_grade_rooms",
    "physical_operation_authorized",
    "agronomic_claim_allowed",
    "measured_field_performance",
    "component",
    "base_scenario",
    "sequence",
    "state_policy",
    "backlog_policy",
    "days",
    "totals",
    "assumptions",
})
FARM_COMPONENT_KEYS = frozenset({"component_manifest_sha256", "component_id", "name", "revision"})
FARM_BASE_SCENARIO_KEYS = frozenset({"name", "version", "schema_version"})
FARM_SEQUENCE_KEYS = frozenset({"input_sha256", "day_count", "labels"})
FARM_DAY_KEYS = frozenset({
    "day_index",
    "label",
    "scenario_overrides",
    "state_carry_in",
    "state_carry_out",
    "energy_summary",
    "water_summary",
    "farm_report_sha256",
    "conflicts",
    "yard_tasks",
    "backlog",
})
FARM_OVERRIDE_KEYS = frozenset({"makeup_outage", "grid_available_override", "solar_override"})
FARM_STATE_KEYS = frozenset({"battery_charge_kwh", "water_stock_l"})
FARM_ENERGY_KEYS = frozenset({
    "solar_curtailed_kwh",
    "served_critical_kwh",
    "served_noncritical_kwh",
    "shed_critical_kwh",
    "shed_noncritical_kwh",
    "outage_intervals",
})
FARM_WATER_KEYS = frozenset({
    "recovered_l",
    "shortfall_l",
    "final_stock_l",
    "below_reserve_intervals",
})
FARM_TASK_KEYS = frozenset({
    "task_id",
    "role_class",
    "component_id",
    "zone",
    "charger_id",
    "window_minutes",
    "power_kw",
    "requested_kwh",
    "credited_kwh",
    "unserved_kwh",
    "fully_served_by_curtailed_solar",
    "intervals",
})
FARM_TASK_OPTIONAL_KEYS = frozenset({"notes"})
FARM_DAY_OPTIONAL_KEYS = frozenset({"yard_tasks_status"})
FARM_YARD_TASK_STATUSES = frozenset({"declared", "declared_empty", "missing"})
FARM_TOTALS_OPTIONAL_KEYS = frozenset({"yard_task_records_missing", "yard_totals_complete"})
FARM_INTERVAL_KEYS = frozenset({
    "interval_index",
    "start_minute",
    "end_minute",
    "grid_available",
    "available_before_task_kwh",
    "requested_kwh",
    "credited_kwh",
    "unserved_kwh",
    "interval_remaining_curtailed_after_kwh",
})
FARM_BACKLOG_KEYS = frozenset({
    "opening_kwh",
    "recredited_kwh",
    "newly_deferred_kwh",
    "closing_kwh",
    "entries",
})
FARM_BACKLOG_ENTRY_KEYS = frozenset({
    "origin_day_index",
    "task_id",
    "opening_owed_kwh",
    "recredited_kwh",
    "closing_owed_kwh",
    "intervals",
})
FARM_TOTALS_KEYS = frozenset({
    "day_count",
    "solar_curtailed_kwh",
    "shed_critical_kwh",
    "shed_noncritical_kwh",
    "yard_requested_kwh",
    "yard_credited_kwh",
    "yard_unserved_kwh",
    "backlog_recredited_kwh",
    "newly_deferred_kwh",
    "final_backlog_kwh",
    "final_battery_charge_kwh",
    "final_water_stock_l",
})
FARM_CONFLICT_KEYS = frozenset({"kind", "resource", "task_ids", "overlap_minutes"})
FARM_CONFLICT_KINDS = frozenset({"same_zone_overlap", "shared_charger_overlap"})


def _farm_optional_str(value: Any, label: str, *, max_len: int = 128) -> str | None:
    if value is None:
        return None
    return _require_nonempty_str(value, label, max_len=max_len)


def _validate_farm_intervals(value: Any, label: str) -> list[dict[str, Any]]:
    rows = _require_list(value, label)
    cleaned: list[dict[str, Any]] = []
    for index, item in enumerate(rows):
        name = f"{label}[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, FARM_INTERVAL_KEYS, name)
        interval_index = _require_nonneg_int(row.get("interval_index"), f"{name}.interval_index")
        start = _require_nonneg_int(row.get("start_minute"), f"{name}.start_minute")
        end = _require_nonneg_int(row.get("end_minute"), f"{name}.end_minute")
        if not 0 <= start < end <= 1440:
            raise CrossProjectReceiptError(
                f"{name} must satisfy 0 <= start_minute < end_minute <= 1440"
            )
        _require_bool(row.get("grid_available"), f"{name}.grid_available")
        for key in (
            "available_before_task_kwh",
            "requested_kwh",
            "credited_kwh",
            "unserved_kwh",
            "interval_remaining_curtailed_after_kwh",
        ):
            _require_nonneg_finite_num(row.get(key), f"{name}.{key}")
        requested = float(row["requested_kwh"])
        credited = float(row["credited_kwh"])
        unserved = float(row["unserved_kwh"])
        if credited > requested + 1e-6:
            raise CrossProjectReceiptError(f"{name}.credited_kwh must not exceed requested_kwh")
        if not math.isclose(unserved, requested - credited, rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(
                f"{name}.unserved_kwh must equal requested_kwh minus credited_kwh"
            )
        cleaned.append({
            "interval_index": interval_index,
            "start_minute": start,
            "end_minute": end,
            "requested_kwh": requested,
            "credited_kwh": credited,
            "unserved_kwh": unserved,
        })
    return cleaned


def adapt_farm_storm_sequence(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``synthetic-farm-storm-sequence/1``."""
    _require_exact_keys(doc, FARM_STORM_SEQUENCE_KEYS, "receipt")
    _require_exact_str(doc, "schema", FARM_STORM_SEQUENCE_SCHEMA, "receipt")
    _require_exact_str(doc, "scope", "simulation_only", "receipt")
    _require_exact_bool(doc, "below_grade_rooms", False, "receipt")
    _require_exact_bool(doc, "physical_operation_authorized", False, "receipt")
    _require_exact_bool(doc, "agronomic_claim_allowed", False, "receipt")
    _require_exact_bool(doc, "measured_field_performance", False, "receipt")

    component = _require_dict(doc.get("component"), "receipt.component")
    _require_exact_keys(component, FARM_COMPONENT_KEYS, "receipt.component")
    manifest_sha = _require_sha256(
        component.get("component_manifest_sha256"), "component.component_manifest_sha256"
    )
    _require_exact_str(component, "component_id", "BF-001", "component")
    _require_exact_str(component, "name", "OCE-CTL-01", "component")
    revision = _require_nonempty_str(component.get("revision"), "component.revision", max_len=64)

    base_scenario = _require_dict(doc.get("base_scenario"), "receipt.base_scenario")
    _require_exact_keys(base_scenario, FARM_BASE_SCENARIO_KEYS, "receipt.base_scenario")
    scenario_name = _require_nonempty_str(
        base_scenario.get("name"), "base_scenario.name", max_len=256
    )
    scenario_version = _require_nonempty_str(
        base_scenario.get("version"), "base_scenario.version", max_len=128
    )
    scenario_schema_version = _require_pos_int(
        base_scenario.get("schema_version"), "base_scenario.schema_version"
    )
    if scenario_schema_version not in (1, 2):
        raise CrossProjectReceiptError("base_scenario.schema_version must be 1 or 2")

    sequence = _require_dict(doc.get("sequence"), "receipt.sequence")
    _require_exact_keys(sequence, FARM_SEQUENCE_KEYS, "receipt.sequence")
    sequence_sha = _require_sha256(sequence.get("input_sha256"), "sequence.input_sha256")
    labels_raw = _require_list(sequence.get("labels"), "sequence.labels")
    labels = [
        _require_nonempty_str(label, f"sequence.labels[{index}]", max_len=128)
        for index, label in enumerate(labels_raw)
    ]
    if not labels:
        raise CrossProjectReceiptError("sequence.labels must not be empty")

    state_policy = _require_nonempty_str(doc.get("state_policy"), "receipt.state_policy")
    backlog_policy = _require_nonempty_str(doc.get("backlog_policy"), "receipt.backlog_policy")

    raw_days = _require_list(doc.get("days"), "receipt.days")
    if not raw_days or len(raw_days) != len(labels):
        raise CrossProjectReceiptError(
            "receipt.days must contain exactly one entry per sequence label"
        )
    if sequence.get("day_count") != len(raw_days):
        raise CrossProjectReceiptError("sequence.day_count must equal the number of days")

    seen_task_ids: set[str] = set()
    day_solar: list[float] = []
    day_shed_critical: list[float] = []
    day_shed_noncritical: list[float] = []
    day_yard_requested: list[float] = []
    day_yard_credited: list[float] = []
    day_backlog_recredited: list[float] = []
    day_newly_deferred: list[float] = []
    previous_carry_out: dict[str, float] | None = None
    last_backlog_closing = 0.0
    missing_task_days: list[dict[str, Any]] = []
    cleaned_days: list[dict[str, Any]] = []

    for day_index, item in enumerate(raw_days, start=1):
        name = f"days[{day_index - 1}]"
        day = _require_dict(item, name)
        extra = set(day) - FARM_DAY_KEYS - FARM_DAY_OPTIONAL_KEYS
        missing = FARM_DAY_KEYS - set(day)
        if extra or missing:
            raise CrossProjectReceiptError(
                f"{name} keys mismatch (missing={sorted(missing)}, unexpected={sorted(extra)})"
            )
        if day.get("day_index") != day_index:
            raise CrossProjectReceiptError(f"{name}.day_index must be {day_index}")
        label = _require_nonempty_str(day.get("label"), f"{name}.label", max_len=128)
        if label != labels[day_index - 1]:
            raise CrossProjectReceiptError(f"{name}.label disagrees with sequence.labels")
        yard_status = day.get("yard_tasks_status")
        if yard_status is not None and yard_status not in FARM_YARD_TASK_STATUSES:
            raise CrossProjectReceiptError(
                f"{name}.yard_tasks_status must be one of "
                f"{', '.join(sorted(FARM_YARD_TASK_STATUSES))}"
            )

        overrides = _require_dict(day.get("scenario_overrides"), f"{name}.scenario_overrides")
        _require_exact_keys(overrides, FARM_OVERRIDE_KEYS, f"{name}.scenario_overrides")
        makeup_outage = overrides.get("makeup_outage")
        if makeup_outage is not None:
            makeup_outage = _require_minute_pair(makeup_outage, f"{name}.scenario_overrides.makeup_outage")
        _require_bool(overrides.get("grid_available_override"), f"{name}.scenario_overrides.grid_available_override")
        _require_bool(overrides.get("solar_override"), f"{name}.scenario_overrides.solar_override")

        carry_in = _require_dict(day.get("state_carry_in"), f"{name}.state_carry_in")
        _require_exact_keys(carry_in, FARM_STATE_KEYS, f"{name}.state_carry_in")
        carry_in_values = {
            "battery_charge_kwh": _require_nonneg_finite_num(
                carry_in.get("battery_charge_kwh"), f"{name}.state_carry_in.battery_charge_kwh"
            ),
            "water_stock_l": _require_nonneg_finite_num(
                carry_in.get("water_stock_l"), f"{name}.state_carry_in.water_stock_l"
            ),
        }
        if previous_carry_out is not None and not (
            math.isclose(
                carry_in_values["battery_charge_kwh"],
                previous_carry_out["battery_charge_kwh"],
                rel_tol=0,
                abs_tol=1e-9,
            )
            and math.isclose(
                carry_in_values["water_stock_l"],
                previous_carry_out["water_stock_l"],
                rel_tol=0,
                abs_tol=1e-9,
            )
        ):
            raise CrossProjectReceiptError(
                f"{name}.state_carry_in does not match the previous day's state_carry_out"
            )
        carry_out = _require_dict(day.get("state_carry_out"), f"{name}.state_carry_out")
        _require_exact_keys(carry_out, FARM_STATE_KEYS, f"{name}.state_carry_out")
        carry_out_values = {
            "battery_charge_kwh": _require_nonneg_finite_num(
                carry_out.get("battery_charge_kwh"), f"{name}.state_carry_out.battery_charge_kwh"
            ),
            "water_stock_l": _require_nonneg_finite_num(
                carry_out.get("water_stock_l"), f"{name}.state_carry_out.water_stock_l"
            ),
        }

        energy = _require_dict(day.get("energy_summary"), f"{name}.energy_summary")
        _require_exact_keys(energy, FARM_ENERGY_KEYS, f"{name}.energy_summary")
        for key in (
            "solar_curtailed_kwh",
            "served_critical_kwh",
            "served_noncritical_kwh",
            "shed_critical_kwh",
            "shed_noncritical_kwh",
        ):
            _require_nonneg_finite_num(energy.get(key), f"{name}.energy_summary.{key}")
        _require_nonneg_int(energy.get("outage_intervals"), f"{name}.energy_summary.outage_intervals")

        water = _require_dict(day.get("water_summary"), f"{name}.water_summary")
        _require_exact_keys(water, FARM_WATER_KEYS, f"{name}.water_summary")
        for key in ("recovered_l", "shortfall_l", "final_stock_l"):
            _require_nonneg_finite_num(water.get(key), f"{name}.water_summary.{key}")
        _require_nonneg_int(water.get("below_reserve_intervals"), f"{name}.water_summary.below_reserve_intervals")
        if not math.isclose(
            float(water["final_stock_l"]), carry_out_values["water_stock_l"], rel_tol=0, abs_tol=1e-9
        ):
            raise CrossProjectReceiptError(
                f"{name}.water_summary.final_stock_l disagrees with state_carry_out.water_stock_l"
            )

        _require_sha256(day.get("farm_report_sha256"), f"{name}.farm_report_sha256")

        conflicts = _require_list(day.get("conflicts"), f"{name}.conflicts")
        for c_index, c_item in enumerate(conflicts):
            c_name = f"{name}.conflicts[{c_index}]"
            conflict = _require_dict(c_item, c_name)
            _require_exact_keys(conflict, FARM_CONFLICT_KEYS, c_name)
            if conflict.get("kind") not in FARM_CONFLICT_KINDS:
                raise CrossProjectReceiptError(
                    f"{c_name}.kind must be one of {', '.join(sorted(FARM_CONFLICT_KINDS))}"
                )
            _require_nonempty_str(conflict.get("resource"), f"{c_name}.resource", max_len=128)
            task_ids = _require_list(conflict.get("task_ids"), f"{c_name}.task_ids")
            if len(task_ids) != 2:
                raise CrossProjectReceiptError(f"{c_name}.task_ids must hold exactly two task IDs")
            for t_index, task_id in enumerate(task_ids):
                _require_nonempty_str(task_id, f"{c_name}.task_ids[{t_index}]", max_len=128)
            _require_minute_pair(conflict.get("overlap_minutes"), f"{c_name}.overlap_minutes")

        raw_tasks = _require_list(day.get("yard_tasks"), f"{name}.yard_tasks")
        if yard_status == "missing":
            if raw_tasks:
                raise CrossProjectReceiptError(
                    f"{name} declares yard_tasks_status 'missing' but also lists yard tasks"
                )
            missing_task_days.append({"day_index": day_index, "label": label})
        elif yard_status == "declared" and not raw_tasks:
            raise CrossProjectReceiptError(
                f"{name} declares yard_tasks_status 'declared' without any yard tasks"
            )
        elif yard_status == "declared_empty" and raw_tasks:
            raise CrossProjectReceiptError(
                f"{name} declares yard_tasks_status 'declared_empty' but lists yard tasks"
            )
        task_requested_total = 0.0
        task_credited_total = 0.0
        for t_index, t_item in enumerate(raw_tasks):
            t_name = f"{name}.yard_tasks[{t_index}]"
            task = _require_dict(t_item, t_name)
            extra = set(task) - FARM_TASK_KEYS - FARM_TASK_OPTIONAL_KEYS
            missing = FARM_TASK_KEYS - set(task)
            if extra or missing:
                raise CrossProjectReceiptError(
                    f"{t_name} keys mismatch (missing={sorted(missing)}, unexpected={sorted(extra)})"
                )
            task_id = _require_nonempty_str(task.get("task_id"), f"{t_name}.task_id", max_len=128)
            if task_id in seen_task_ids:
                raise CrossProjectReceiptError(f"Duplicate yard task_id across the sequence: {task_id!r}")
            seen_task_ids.add(task_id)
            _require_nonempty_str(task.get("role_class"), f"{t_name}.role_class", max_len=64)
            _farm_optional_str(task.get("component_id"), f"{t_name}.component_id")
            _farm_optional_str(task.get("zone"), f"{t_name}.zone")
            _farm_optional_str(task.get("charger_id"), f"{t_name}.charger_id")
            _require_minute_pair(task.get("window_minutes"), f"{t_name}.window_minutes")
            power_kw = _require_pos_finite_num(task.get("power_kw"), f"{t_name}.power_kw")
            requested = _require_nonneg_finite_num(task.get("requested_kwh"), f"{t_name}.requested_kwh")
            credited = _require_nonneg_finite_num(task.get("credited_kwh"), f"{t_name}.credited_kwh")
            unserved = _require_nonneg_finite_num(task.get("unserved_kwh"), f"{t_name}.unserved_kwh")
            if credited > requested + 1e-6:
                raise CrossProjectReceiptError(f"{t_name}.credited_kwh must not exceed requested_kwh")
            if not math.isclose(unserved, requested - credited, rel_tol=0, abs_tol=1e-6):
                raise CrossProjectReceiptError(
                    f"{t_name}.unserved_kwh must equal requested_kwh minus credited_kwh"
                )
            fully_served = _require_bool(
                task.get("fully_served_by_curtailed_solar"),
                f"{t_name}.fully_served_by_curtailed_solar",
            )
            if fully_served != (unserved <= 1e-9):
                raise CrossProjectReceiptError(
                    f"{t_name}.fully_served_by_curtailed_solar disagrees with unserved_kwh"
                )
            if "notes" in task:
                _require_nonempty_str(task.get("notes"), f"{t_name}.notes")
            _validate_farm_intervals(task.get("intervals"), f"{t_name}.intervals")
            task_requested_total += requested
            task_credited_total += credited

        backlog = _require_dict(day.get("backlog"), f"{name}.backlog")
        _require_exact_keys(backlog, FARM_BACKLOG_KEYS, f"{name}.backlog")
        opening = _require_nonneg_finite_num(backlog.get("opening_kwh"), f"{name}.backlog.opening_kwh")
        recredited = _require_nonneg_finite_num(backlog.get("recredited_kwh"), f"{name}.backlog.recredited_kwh")
        newly_deferred = _require_nonneg_finite_num(
            backlog.get("newly_deferred_kwh"), f"{name}.backlog.newly_deferred_kwh"
        )
        closing = _require_nonneg_finite_num(backlog.get("closing_kwh"), f"{name}.backlog.closing_kwh")
        if not math.isclose(
            closing, max(0.0, opening + newly_deferred - recredited), rel_tol=0, abs_tol=1e-6
        ):
            raise CrossProjectReceiptError(
                f"{name}.backlog.closing_kwh does not reconcile with opening, deferrals and re-credits"
            )
        raw_entries = _require_list(backlog.get("entries"), f"{name}.backlog.entries")
        for e_index, e_item in enumerate(raw_entries):
            e_name = f"{name}.backlog.entries[{e_index}]"
            entry = _require_dict(e_item, e_name)
            _require_exact_keys(entry, FARM_BACKLOG_ENTRY_KEYS, e_name)
            origin_day = _require_pos_int(entry.get("origin_day_index"), f"{e_name}.origin_day_index")
            if origin_day > day_index:
                raise CrossProjectReceiptError(
                    f"{e_name}.origin_day_index must not exceed the current day index"
                )
            _require_nonempty_str(entry.get("task_id"), f"{e_name}.task_id", max_len=128)
            owed_opening = _require_nonneg_finite_num(entry.get("opening_owed_kwh"), f"{e_name}.opening_owed_kwh")
            entry_recredited = _require_nonneg_finite_num(entry.get("recredited_kwh"), f"{e_name}.recredited_kwh")
            owed_closing = _require_nonneg_finite_num(entry.get("closing_owed_kwh"), f"{e_name}.closing_owed_kwh")
            if not math.isclose(
                owed_closing, max(0.0, owed_opening - entry_recredited), rel_tol=0, abs_tol=1e-6
            ):
                raise CrossProjectReceiptError(
                    f"{e_name}.closing_owed_kwh must equal the remaining owed energy"
                )
            _validate_farm_intervals(entry.get("intervals"), f"{e_name}.intervals")

        cleaned_day: dict[str, Any] = {
            "day_index": day_index,
            "label": label,
            "scenario_overrides": {
                "makeup_outage": makeup_outage,
                "grid_available_override": overrides["grid_available_override"],
                "solar_override": overrides["solar_override"],
            },
            "state_carry_in": carry_in_values,
            "state_carry_out": carry_out_values,
            "farm_report_sha256": day["farm_report_sha256"],
            "yard_task_count": len(raw_tasks),
            "backlog": {
                "opening_kwh": opening,
                "recredited_kwh": recredited,
                "newly_deferred_kwh": newly_deferred,
                "closing_kwh": closing,
                "entry_count": len(raw_entries),
            },
        }
        # The marker is carried only when the producer declared it, so receipts
        # without missing-record markers keep their previously recorded intake.
        if yard_status is not None:
            cleaned_day["yard_tasks_status"] = yard_status
        cleaned_days.append(cleaned_day)
        previous_carry_out = carry_out_values
        last_backlog_closing = closing
        day_solar.append(float(energy["solar_curtailed_kwh"]))
        day_shed_critical.append(float(energy["shed_critical_kwh"]))
        day_shed_noncritical.append(float(energy["shed_noncritical_kwh"]))
        day_yard_requested.append(task_requested_total)
        day_yard_credited.append(task_credited_total)
        day_backlog_recredited.append(recredited)
        day_newly_deferred.append(newly_deferred)

    totals = _require_dict(doc.get("totals"), "receipt.totals")
    extra = set(totals) - FARM_TOTALS_KEYS - FARM_TOTALS_OPTIONAL_KEYS
    missing = FARM_TOTALS_KEYS - set(totals)
    if extra or missing:
        raise CrossProjectReceiptError(
            f"receipt.totals keys mismatch (missing={sorted(missing)}, unexpected={sorted(extra)})"
        )
    if totals.get("day_count") != len(raw_days):
        raise CrossProjectReceiptError("totals.day_count must equal the number of days")

    records_missing = totals.get("yard_task_records_missing")
    totals_complete = totals.get("yard_totals_complete")
    if missing_task_days:
        if records_missing is None or totals_complete is None:
            raise CrossProjectReceiptError(
                "days marked yard_tasks_status 'missing' require totals.yard_task_records_missing and "
                "totals.yard_totals_complete so missing records are never read as a complete zero"
            )
        if totals_complete is not False:
            raise CrossProjectReceiptError(
                "totals.yard_totals_complete must be false when task records are missing"
            )
        if not isinstance(records_missing, list) or len(records_missing) != len(missing_task_days):
            raise CrossProjectReceiptError(
                "totals.yard_task_records_missing must list exactly the days whose task records are missing"
            )
        for index, raw_entry in enumerate(records_missing):
            entry_name = f"totals.yard_task_records_missing[{index}]"
            entry = _require_dict(raw_entry, entry_name)
            _require_exact_keys(entry, {"day_index", "label"}, entry_name)
            if (
                type(entry.get("day_index")) is not int
                or entry["day_index"] != missing_task_days[index]["day_index"]
                or entry.get("label") != missing_task_days[index]["label"]
            ):
                raise CrossProjectReceiptError(
                    "totals.yard_task_records_missing must list exactly the days whose task records are missing"
                )
    elif records_missing is not None or totals_complete is not None:
        raise CrossProjectReceiptError(
            "totals.yard_task_records_missing and yard_totals_complete are only valid when a "
            "day's task records are missing"
        )
    totals_checks = {
        "solar_curtailed_kwh": math.fsum(day_solar),
        "shed_critical_kwh": math.fsum(day_shed_critical),
        "shed_noncritical_kwh": math.fsum(day_shed_noncritical),
        "yard_requested_kwh": math.fsum(day_yard_requested),
        "yard_credited_kwh": math.fsum(day_yard_credited),
        "backlog_recredited_kwh": math.fsum(day_backlog_recredited),
        "newly_deferred_kwh": math.fsum(day_newly_deferred),
    }
    for key, expected in totals_checks.items():
        value = _require_nonneg_finite_num(totals.get(key), f"totals.{key}")
        if not math.isclose(value, expected, rel_tol=0, abs_tol=1e-6):
            raise CrossProjectReceiptError(f"totals.{key} does not reconcile with the daily ledger")
    yard_requested = float(totals["yard_requested_kwh"])
    yard_credited = float(totals["yard_credited_kwh"])
    yard_unserved = _require_nonneg_finite_num(totals.get("yard_unserved_kwh"), "totals.yard_unserved_kwh")
    if not math.isclose(yard_unserved, yard_requested - yard_credited, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError("totals.yard_unserved_kwh must equal requested minus credited")
    final_backlog = _require_nonneg_finite_num(totals.get("final_backlog_kwh"), "totals.final_backlog_kwh")
    if not math.isclose(final_backlog, last_backlog_closing, rel_tol=0, abs_tol=1e-6):
        raise CrossProjectReceiptError("totals.final_backlog_kwh disagrees with the last day's backlog")
    final_battery = _require_nonneg_finite_num(
        totals.get("final_battery_charge_kwh"), "totals.final_battery_charge_kwh"
    )
    final_water = _require_nonneg_finite_num(totals.get("final_water_stock_l"), "totals.final_water_stock_l")
    if previous_carry_out is None:
        raise CrossProjectReceiptError("daily ledger must contain at least one day")
    if not math.isclose(final_battery, previous_carry_out["battery_charge_kwh"], rel_tol=0, abs_tol=1e-9):
        raise CrossProjectReceiptError("totals.final_battery_charge_kwh disagrees with the last day")
    if not math.isclose(final_water, previous_carry_out["water_stock_l"], rel_tol=0, abs_tol=1e-9):
        raise CrossProjectReceiptError("totals.final_water_stock_l disagrees with the last day")

    intake_totals: dict[str, Any] = {
        "yard_requested_kwh": yard_requested,
        "yard_credited_kwh": yard_credited,
        "yard_unserved_kwh": yard_unserved,
        "final_backlog_kwh": final_backlog,
        "final_battery_charge_kwh": final_battery,
        "final_water_stock_l": final_water,
    }
    if missing_task_days:
        intake_totals["yard_totals_complete"] = False
        intake_totals["yard_task_records_missing"] = missing_task_days

    assumptions_raw = _require_list(doc.get("assumptions"), "receipt.assumptions")
    if not assumptions_raw:
        raise CrossProjectReceiptError("receipt.assumptions must not be empty")
    assumptions = [
        _require_nonempty_str(entry, f"assumptions[{index}]")
        for index, entry in enumerate(assumptions_raw)
    ]

    return _base_intake(
        adapter="synthetic-farm-storm-sequence/1",
        source_repo="rural-florida-agriculture",
        source_schema="synthetic-farm-storm-sequence/1",
        domain="rural_farm_storm_sequence_simulation",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "component_manifest_sha256": manifest_sha,
            "sequence_input_sha256": sequence_sha,
            "day_count": len(raw_days),
        },
        summary={
            "day_count": len(raw_days),
            "labels": labels,
            "component_id": "BF-001",
            "component_name": "OCE-CTL-01",
            "component_revision": revision,
            "base_scenario_name": scenario_name,
            "base_scenario_version": scenario_version,
            "base_scenario_schema_version": scenario_schema_version,
            "state_policy": state_policy,
            "backlog_policy": backlog_policy,
            "days": cleaned_days,
            "totals": intake_totals,
        },
        enforced_boundaries={
            "scope": "simulation_only",
            "below_grade_rooms": False,
            "physical_operation_authorized": False,
            "agronomic_claim_allowed": False,
            "measured_field_performance": False,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 8: bioprinting-workbench custody chain


BIOPRINT_CUSTODY_CHAIN_SCHEMA = "bioprinting-workbench/custody-chain/1"
BIOPRINT_CUSTODY_CHAIN_KEYS = frozenset({
    "schema",
    "canonicalization",
    "carrierClass",
    "biologicalMaterialPresent",
    "robotActuationAuthorized",
    "clinicalOrSurgicalRelease",
    "humanReviewRequired",
    "verificationMethod",
    "linkCount",
    "chainHeadSha256",
    "links",
})
BIOPRINT_CUSTODY_CHAIN_LINK_KEYS = frozenset({
    "position",
    "receiptSha256",
    "producer",
    "handoffId",
    "previous_link_sha256",
})
BIOPRINT_CUSTODY_CHAIN_MIN_LINKS = 2


def adapt_bioprint_custody_chain(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``bioprinting-workbench/custody-chain/1``."""
    _require_exact_keys(doc, BIOPRINT_CUSTODY_CHAIN_KEYS, "receipt")
    _require_exact_str(doc, "schema", BIOPRINT_CUSTODY_CHAIN_SCHEMA, "receipt")
    _require_exact_str(doc, "canonicalization", "sorted-json-lf/1", "receipt")
    _require_exact_str(doc, "carrierClass", "inert_simulation_record", "receipt")
    _require_exact_bool(doc, "biologicalMaterialPresent", False, "receipt")
    _require_exact_bool(doc, "robotActuationAuthorized", False, "receipt")
    _require_exact_bool(doc, "clinicalOrSurgicalRelease", False, "receipt")
    _require_exact_bool(doc, "humanReviewRequired", True, "receipt")
    _require_exact_str(doc, "verificationMethod", "sha256", "receipt")
    chain_head = _require_sha256(doc.get("chainHeadSha256"), "receipt.chainHeadSha256")

    raw_links = _require_list(doc.get("links"), "receipt.links")
    if len(raw_links) < BIOPRINT_CUSTODY_CHAIN_MIN_LINKS:
        raise CrossProjectReceiptError(
            f"receipt.links must hold at least {BIOPRINT_CUSTODY_CHAIN_MIN_LINKS} links"
        )
    if doc.get("linkCount") != len(raw_links):
        raise CrossProjectReceiptError("receipt.linkCount must equal the number of links")

    seen_handoff_ids: set[str] = set()
    cleaned_links: list[dict[str, Any]] = []
    previous_link_sha256: str | None = None
    for index, item in enumerate(raw_links):
        name = f"links[{index}]"
        link = _require_dict(item, name)
        _require_exact_keys(link, BIOPRINT_CUSTODY_CHAIN_LINK_KEYS, name)
        position = _require_nonneg_int(link.get("position"), f"{name}.position")
        if position != index:
            raise CrossProjectReceiptError(
                f"{name}.position must be {index}: chain links must be stored in order"
            )
        receipt_link_sha = _require_sha256(link.get("receiptSha256"), f"{name}.receiptSha256")
        producer = _require_nonempty_str(link.get("producer"), f"{name}.producer", max_len=128)
        handoff_id = _require_nonempty_str(link.get("handoffId"), f"{name}.handoffId", max_len=96)
        if not HANDOFF_ID_RE.fullmatch(handoff_id):
            raise CrossProjectReceiptError(f"Invalid {name}.handoffId: {handoff_id!r}")
        if handoff_id in seen_handoff_ids:
            raise CrossProjectReceiptError(
                f"{name}.handoffId duplicates an earlier link ({handoff_id})"
            )
        seen_handoff_ids.add(handoff_id)
        if index == 0:
            if link.get("previous_link_sha256") is not None:
                raise CrossProjectReceiptError(
                    f"{name}.previous_link_sha256 must be null for the first link"
                )
        else:
            declared_previous = _require_sha256(
                link.get("previous_link_sha256"), f"{name}.previous_link_sha256"
            )
            if declared_previous != previous_link_sha256:
                raise CrossProjectReceiptError(
                    f"{name}.previous_link_sha256 does not match the recomputed previous link hash"
                )
        computed_link_sha = sha256_bytes(_canonical_sorted_json_lf_bytes(link, name))
        previous_link_sha256 = computed_link_sha
        cleaned_links.append({
            "position": position,
            "receiptSha256": receipt_link_sha,
            "producer": producer,
            "handoffId": handoff_id,
            "previous_link_sha256": link.get("previous_link_sha256"),
            "link_sha256": computed_link_sha,
        })
    if chain_head != previous_link_sha256:
        raise CrossProjectReceiptError(
            "receipt.chainHeadSha256 does not match the recomputed final link hash"
        )

    return _base_intake(
        adapter="bioprinting-workbench/custody-chain/1",
        source_repo="bioprinting-workbench",
        source_schema="bioprinting-workbench/custody-chain/1",
        domain="bioprinting_inert_custody_chain",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "chain_head_sha256": chain_head,
            "link_count": len(cleaned_links),
        },
        summary={
            "canonicalization": "sorted-json-lf/1",
            "verification_method": "sha256",
            "link_count": len(cleaned_links),
            "chain_head_sha256": chain_head,
            "links": cleaned_links,
        },
        enforced_boundaries={
            "carrierClass": "inert_simulation_record",
            "biologicalMaterialPresent": False,
            "robotActuationAuthorized": False,
            "clinicalOrSurgicalRelease": False,
            "humanReviewRequired": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 9: aerial-workload-study review decision


AERIAL_REVIEW_DECISION_SCHEMA = "synthetic-aerial-review-decision/1"
AERIAL_REVIEW_DECISIONS = frozenset({"acknowledged_in_simulation", "deferred"})
AERIAL_REVIEW_MAX_MINUTE = 10080
AERIAL_IDENTIFIER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
AERIAL_REVIEW_STATUSES = frozenset({
    "confirmed_on_time",
    "confirmed_late",
    "unconfirmed",
    "no_record",
    "not_ready",
    "pending",
    "overdue",
})
AERIAL_REVIEW_DECISION_KEYS = frozenset({
    "schema",
    "job_id",
    "scenario_id",
    "queue_sha256",
    "decision",
    "as_of_minute",
    "reviewer",
    "evidence_recorded",
    "status",
    "in_review_queue",
    "human_review_still_required",
    "physical_operation_authorized",
    "resolves_human_gate",
    "synthetic",
    "notice",
})


def adapt_aerial_review_decision(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``synthetic-aerial-review-decision/1``."""
    _require_exact_keys(doc, AERIAL_REVIEW_DECISION_KEYS, "receipt")
    _require_exact_str(doc, "schema", AERIAL_REVIEW_DECISION_SCHEMA, "receipt")
    job_id = _require_nonempty_str(doc.get("job_id"), "receipt.job_id", max_len=40)
    if not AERIAL_IDENTIFIER_RE.fullmatch(job_id):
        raise CrossProjectReceiptError("receipt.job_id must be a short anonymous identifier")
    scenario_id = _require_nonempty_str(doc.get("scenario_id"), "receipt.scenario_id", max_len=40)
    if not AERIAL_IDENTIFIER_RE.fullmatch(scenario_id):
        raise CrossProjectReceiptError("receipt.scenario_id must be a short anonymous identifier")
    queue_sha = _require_sha256(doc.get("queue_sha256"), "receipt.queue_sha256")
    decision = _require_nonempty_str(doc.get("decision"), "receipt.decision", max_len=32)
    if decision not in AERIAL_REVIEW_DECISIONS:
        raise CrossProjectReceiptError(
            f"receipt.decision must be one of {', '.join(sorted(AERIAL_REVIEW_DECISIONS))}"
        )
    as_of_minute = _require_nonneg_int(doc.get("as_of_minute"), "receipt.as_of_minute")
    if as_of_minute > AERIAL_REVIEW_MAX_MINUTE:
        raise CrossProjectReceiptError(
            f"receipt.as_of_minute must not exceed {AERIAL_REVIEW_MAX_MINUTE}"
        )
    _require_exact_str(doc, "reviewer", "synthetic_simulation_only", "receipt")
    evidence_recorded = _require_bool(doc.get("evidence_recorded"), "receipt.evidence_recorded")
    status = _require_nonempty_str(doc.get("status"), "receipt.status", max_len=32)
    if status not in AERIAL_REVIEW_STATUSES:
        raise CrossProjectReceiptError(
            f"receipt.status must be one of {', '.join(sorted(AERIAL_REVIEW_STATUSES))}"
        )
    in_review_queue = _require_bool(doc.get("in_review_queue"), "receipt.in_review_queue")
    _require_exact_bool(doc, "human_review_still_required", True, "receipt")
    _require_exact_bool(doc, "physical_operation_authorized", False, "receipt")
    _require_exact_bool(doc, "resolves_human_gate", False, "receipt")
    _require_exact_bool(doc, "synthetic", True, "receipt")
    _require_nonempty_str(doc.get("notice"), "receipt.notice")

    return _base_intake(
        adapter="synthetic-aerial-review-decision/1",
        source_repo="aerial-workload-study",
        source_schema="synthetic-aerial-review-decision/1",
        domain="aerial_synthetic_review_bookkeeping",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={"queue_sha256": queue_sha},
        summary={
            "job_id": job_id,
            "scenario_id": scenario_id,
            "decision": decision,
            "as_of_minute": as_of_minute,
            "reviewer": "synthetic_simulation_only",
            "status": status,
            "evidence_recorded": evidence_recorded,
            "in_review_queue": in_review_queue,
        },
        enforced_boundaries={
            "human_review_still_required": True,
            "physical_operation_authorized": False,
            "resolves_human_gate": False,
            "synthetic": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 10: follow-me-drone-agent fleet coverage


FOLLOW_ME_FLEET_SCHEMA = "follow-me-synthetic-fleet-coverage/1"
FOLLOW_ME_VEHICLE_ID_RE = re.compile(r"^synthetic-vehicle-\d{2}$")
FOLLOW_ME_FIXTURE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FOLLOW_ME_FLEET_KEYS = frozenset({
    "schema",
    "synthetic",
    "gap_threshold_s",
    "vehicles",
    "fleet_totals",
    "controls_robot_or_flight",
    "resolves_human_gate",
    "physical_operation_authorized",
    "fleet_autonomy_validated",
    "aggregate_only_scope",
    "scope",
})
FOLLOW_ME_VEHICLE_KEYS = frozenset({
    "vehicle_id",
    "fixture_id",
    "domain_target",
    "receipt_sha256",
    "evidence_sha256",
    "gpx_sha256",
    "fixes",
    "skipped",
    "duration_s",
    "gap_threshold_s",
    "max_inter_fix_gap_s",
    "gap_count_over_threshold",
    "has_unlocated_skips",
    "coverage_confirmed",
    "aggregate_only_scope",
})
FOLLOW_ME_TOTALS_KEYS = frozenset({
    "vehicle_count",
    "fixes",
    "skipped",
    "duration_s",
    "gap_count_over_threshold",
    "max_inter_fix_gap_s",
    "vehicles_with_unlocated_skips",
    "vehicles_coverage_confirmed",
})


def adapt_follow_me_fleet_coverage(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``follow-me-synthetic-fleet-coverage/1``."""
    _require_exact_keys(doc, FOLLOW_ME_FLEET_KEYS, "receipt")
    _require_exact_str(doc, "schema", FOLLOW_ME_FLEET_SCHEMA, "receipt")
    _require_exact_bool(doc, "synthetic", True, "receipt")
    gap_threshold_s = _require_pos_finite_num(doc.get("gap_threshold_s"), "receipt.gap_threshold_s")
    _require_exact_bool(doc, "controls_robot_or_flight", False, "receipt")
    _require_exact_bool(doc, "resolves_human_gate", False, "receipt")
    _require_exact_bool(doc, "physical_operation_authorized", False, "receipt")
    _require_exact_bool(doc, "fleet_autonomy_validated", False, "receipt")
    _require_exact_bool(doc, "aggregate_only_scope", True, "receipt")
    scope = _require_nonempty_str(doc.get("scope"), "receipt.scope")

    raw_vehicles = _require_list(doc.get("vehicles"), "receipt.vehicles")
    if not raw_vehicles:
        raise CrossProjectReceiptError("receipt.vehicles must be a non-empty list")
    seen_vehicle_ids: set[str] = set()
    seen_fixture_ids: set[str] = set()
    fixes_values: list[int] = []
    skipped_values: list[int] = []
    duration_values: list[float] = []
    gap_count_values: list[int] = []
    max_gap_values: list[float] = []
    unlocated_skip_count = 0
    coverage_confirmed_count = 0
    cleaned_vehicles: list[dict[str, Any]] = []
    for index, item in enumerate(raw_vehicles):
        name = f"vehicles[{index}]"
        vehicle = _require_dict(item, name)
        _require_exact_keys(vehicle, FOLLOW_ME_VEHICLE_KEYS, name)
        vehicle_id = _require_nonempty_str(vehicle.get("vehicle_id"), f"{name}.vehicle_id", max_len=32)
        if not FOLLOW_ME_VEHICLE_ID_RE.fullmatch(vehicle_id):
            raise CrossProjectReceiptError(f"{name}.vehicle_id must match synthetic-vehicle-NN")
        if vehicle_id in seen_vehicle_ids:
            raise CrossProjectReceiptError(f"{name}.vehicle_id is duplicated: {vehicle_id!r}")
        seen_vehicle_ids.add(vehicle_id)
        fixture_id = _require_nonempty_str(vehicle.get("fixture_id"), f"{name}.fixture_id", max_len=64)
        if not FOLLOW_ME_FIXTURE_ID_RE.fullmatch(fixture_id):
            raise CrossProjectReceiptError(f"{name}.fixture_id must be a lowercase fixture identifier")
        if fixture_id in seen_fixture_ids:
            raise CrossProjectReceiptError(f"{name}.fixture_id is duplicated: {fixture_id!r}")
        seen_fixture_ids.add(fixture_id)
        domain_target = _require_nonempty_str(vehicle.get("domain_target"), f"{name}.domain_target", max_len=64)
        receipt_sha = _require_sha256(vehicle.get("receipt_sha256"), f"{name}.receipt_sha256")
        evidence_sha = _require_sha256(vehicle.get("evidence_sha256"), f"{name}.evidence_sha256")
        gpx_sha = _require_sha256(vehicle.get("gpx_sha256"), f"{name}.gpx_sha256")
        fixes = _require_pos_int(vehicle.get("fixes"), f"{name}.fixes")
        skipped = _require_nonneg_int(vehicle.get("skipped"), f"{name}.skipped")
        duration = _require_nonneg_finite_num(vehicle.get("duration_s"), f"{name}.duration_s")
        vehicle_threshold = _require_pos_finite_num(
            vehicle.get("gap_threshold_s"), f"{name}.gap_threshold_s"
        )
        if vehicle_threshold != gap_threshold_s:
            raise CrossProjectReceiptError(
                f"{name}.gap_threshold_s must equal the fleet gap_threshold_s"
            )
        max_gap = _require_nonneg_finite_num(
            vehicle.get("max_inter_fix_gap_s"), f"{name}.max_inter_fix_gap_s"
        )
        gap_count = _require_nonneg_int(
            vehicle.get("gap_count_over_threshold"), f"{name}.gap_count_over_threshold"
        )
        has_unlocated_skips = _require_bool(
            vehicle.get("has_unlocated_skips"), f"{name}.has_unlocated_skips"
        )
        if has_unlocated_skips != (skipped > 0):
            raise CrossProjectReceiptError(
                f"{name}.has_unlocated_skips must equal (skipped > 0)"
            )
        coverage_confirmed = _require_bool(
            vehicle.get("coverage_confirmed"), f"{name}.coverage_confirmed"
        )
        if coverage_confirmed != (skipped == 0):
            raise CrossProjectReceiptError(
                f"{name}.coverage_confirmed must equal (skipped == 0)"
            )
        _require_exact_bool(vehicle, "aggregate_only_scope", True, name)
        fixes_values.append(fixes)
        skipped_values.append(skipped)
        duration_values.append(duration)
        gap_count_values.append(gap_count)
        max_gap_values.append(max_gap)
        if has_unlocated_skips:
            unlocated_skip_count += 1
        if coverage_confirmed:
            coverage_confirmed_count += 1
        cleaned_vehicles.append({
            "vehicle_id": vehicle_id,
            "fixture_id": fixture_id,
            "domain_target": domain_target,
            "receipt_sha256": receipt_sha,
            "evidence_sha256": evidence_sha,
            "gpx_sha256": gpx_sha,
            "fixes": fixes,
            "skipped": skipped,
            "duration_s": duration,
            "gap_count_over_threshold": gap_count,
            "max_inter_fix_gap_s": max_gap,
            "has_unlocated_skips": has_unlocated_skips,
            "coverage_confirmed": coverage_confirmed,
        })

    totals = _require_dict(doc.get("fleet_totals"), "receipt.fleet_totals")
    _require_exact_keys(totals, FOLLOW_ME_TOTALS_KEYS, "receipt.fleet_totals")
    if totals.get("vehicle_count") != len(cleaned_vehicles):
        raise CrossProjectReceiptError("fleet_totals.vehicle_count must equal the vehicles length")
    if totals.get("fixes") != sum(fixes_values):
        raise CrossProjectReceiptError("fleet_totals.fixes does not reconcile with vehicles")
    if totals.get("skipped") != sum(skipped_values):
        raise CrossProjectReceiptError("fleet_totals.skipped does not reconcile with vehicles")
    total_duration = _require_nonneg_finite_num(totals.get("duration_s"), "fleet_totals.duration_s")
    if not math.isclose(
        total_duration, round(math.fsum(duration_values), 3), rel_tol=0, abs_tol=1e-6
    ):
        raise CrossProjectReceiptError("fleet_totals.duration_s does not reconcile with vehicles")
    if totals.get("gap_count_over_threshold") != sum(gap_count_values):
        raise CrossProjectReceiptError(
            "fleet_totals.gap_count_over_threshold does not reconcile with vehicles"
        )
    total_max_gap = _require_nonneg_finite_num(
        totals.get("max_inter_fix_gap_s"), "fleet_totals.max_inter_fix_gap_s"
    )
    if total_max_gap != max(max_gap_values):
        raise CrossProjectReceiptError(
            "fleet_totals.max_inter_fix_gap_s does not reconcile with vehicles"
        )
    if totals.get("vehicles_with_unlocated_skips") != unlocated_skip_count:
        raise CrossProjectReceiptError(
            "fleet_totals.vehicles_with_unlocated_skips does not reconcile with vehicles"
        )
    if totals.get("vehicles_coverage_confirmed") != coverage_confirmed_count:
        raise CrossProjectReceiptError(
            "fleet_totals.vehicles_coverage_confirmed does not reconcile with vehicles"
        )

    return _base_intake(
        adapter="follow-me-synthetic-fleet-coverage/1",
        source_repo="follow-me-drone-agent",
        source_schema="follow-me-synthetic-fleet-coverage/1",
        domain="follow_me_synthetic_fleet_coverage",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins={
            "gap_threshold_s": gap_threshold_s,
            "vehicle_count": len(cleaned_vehicles),
        },
        summary={
            "vehicle_count": len(cleaned_vehicles),
            "fixes": sum(fixes_values),
            "skipped": sum(skipped_values),
            "duration_s": total_duration,
            "gap_count_over_threshold": sum(gap_count_values),
            "max_inter_fix_gap_s": total_max_gap,
            "vehicles_with_unlocated_skips": unlocated_skip_count,
            "vehicles_coverage_confirmed": coverage_confirmed_count,
            "vehicles": cleaned_vehicles,
            "scope": scope,
        },
        enforced_boundaries={
            "synthetic": True,
            "controls_robot_or_flight": False,
            "resolves_human_gate": False,
            "physical_operation_authorized": False,
            "fleet_autonomy_validated": False,
            "aggregate_only_scope": True,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 11: base-editing-evidence coverage audit


BASEEVIDENCE_COVERAGE_AUDIT_SCHEMA = "baseevidence-coverage-audit/1"
BASEEVIDENCE_COVERAGE_STATUS = "descriptive_catalog_coverage_not_risk_of_bias_assessment"
BASEEVIDENCE_STAGES = frozenset({
    "human_cells",
    "animal",
    "plant",
    "human_case",
    "human_cohort",
    "human_trial",
    "synthetic",
})
BASEEVIDENCE_DOMAINS = frozenset({
    "dna_product",
    "rna_outcomes",
    "structural_dna",
    "delivery",
    "molecular_function",
    "tissue_function",
    "clinical_function",
    "survival",
    "durability",
    "adverse_events",
    "clonal_behavior",
})
BASEEVIDENCE_DESIGNS = frozenset({
    "between_groups",
    "within_subject",
    "uncontrolled_case",
    "no_comparator",
    "not_stated",
})
BASEEVIDENCE_HIERARCHIES = frozenset({
    "primary",
    "secondary",
    "post_hoc",
    "exploratory",
    "not_stated",
})
BASEEVIDENCE_SIGNAL_ROLES = frozenset({"benefit", "harm", "context", "unclear"})
BASEEVIDENCE_STATUSES = frozenset({
    "source_reports_signal",
    "source_reports_no_signal",
    "source_reports_mixed",
    "not_assessed_in_review",
})
BASEEVIDENCE_COVERAGE_KEYS = frozenset({
    "schema",
    "status",
    "descriptive_only",
    "confirmatory_claim_allowed",
    "risk_of_bias_score_emitted",
    "causal_effect_estimated",
    "functional_rescue_inferred",
    "inputs",
    "totals",
    "per_stage",
    "per_domain",
    "comparison_design_distribution",
    "endpoint_hierarchy_distribution",
    "signal_role_distribution",
    "observation_status_distribution",
    "independent_unit_coverage",
    "risk_of_bias_reporting_fields",
    "plant_correction_linkage",
    "limits",
})
BASEEVIDENCE_INPUTS_KEYS = frozenset({"outcomes_sha256", "studies_sha256"})
BASEEVIDENCE_TOTALS_KEYS = frozenset({
    "studies",
    "populated_stages",
    "domains",
    "observations",
    "observations_with_independent_unit_count",
    "observations_with_undocumented_independent_unit_count",
    "plant_studies",
    "plant_study_ids",
    "observations_with_cohort_counts",
})
BASEEVIDENCE_STAGE_ROW_KEYS = frozenset({
    "stage",
    "studies",
    "study_ids",
    "observations",
    "observations_with_independent_unit_count",
    "observations_with_undocumented_independent_unit_count",
    "observation_ids_with_independent_unit_count",
    "observation_ids_with_undocumented_independent_unit_count",
    "observations_by_status",
    "observations_by_domain",
})
BASEEVIDENCE_DOMAIN_ROW_KEYS = frozenset({
    "domain",
    "observations",
    "observations_with_independent_unit_count",
    "observations_with_undocumented_independent_unit_count",
    "observation_ids_with_independent_unit_count",
    "observation_ids_with_undocumented_independent_unit_count",
    "observations_by_status",
    "comparison_design_distribution",
    "endpoint_hierarchy_distribution",
})
BASEEVIDENCE_IUC_KEYS = frozenset({
    "observations",
    "observations_with_independent_unit_count",
    "observations_with_undocumented_independent_unit_count",
    "observation_ids_with_independent_unit_count",
    "observation_ids_with_undocumented_independent_unit_count",
})
BASEEVIDENCE_ROB_KEYS = frozenset({"blinding", "randomization", "note"})
BASEEVIDENCE_ROB_FIELD_KEYS = frozenset({
    "searched_field_names",
    "field_names_present",
    "reporting_presence",
    "observations_with_field",
    "observations_with_non_null_value",
    "observation_ids_with_field",
    "observation_ids_with_non_null_value",
})
BASEEVIDENCE_PLANT_LINKAGE_KEYS = frozenset({
    "addendum_schema",
    "addendum_sha256",
    "catalog_plant_studies",
    "addendum_entries",
    "entries_with_corrections",
    "linked_corrections",
    "correction_pmids",
    "plant_studies_with_correction_link",
    "plant_studies_without_addendum_entry",
})


def _require_str_list(value: Any, label: str, *, max_len: int = 200) -> list[str]:
    rows = _require_list(value, label)
    return [
        _require_nonempty_str(entry, f"{label}[{index}]", max_len=max_len)
        for index, entry in enumerate(rows)
    ]


def _require_count_map(
    value: Any,
    label: str,
    *,
    expected_keys: frozenset[str] | None = None,
) -> dict[str, int]:
    mapping = _require_dict(value, label)
    if expected_keys is not None:
        _require_exact_keys(mapping, expected_keys, label)
    cleaned: dict[str, int] = {}
    for key, count in sorted(mapping.items()):
        _require_nonempty_str(key, f"{label} key", max_len=64)
        cleaned[key] = _require_nonneg_int(count, f"{label}[{key}]")
    return cleaned


def _validate_baseevidence_bucket(
    row: dict[str, Any],
    label: str,
    expected_status_keys: frozenset[str],
) -> tuple[int, int, int]:
    observations = _require_nonneg_int(row.get("observations"), f"{label}.observations")
    recorded = _require_nonneg_int(
        row.get("observations_with_independent_unit_count"),
        f"{label}.observations_with_independent_unit_count",
    )
    undocumented = _require_nonneg_int(
        row.get("observations_with_undocumented_independent_unit_count"),
        f"{label}.observations_with_undocumented_independent_unit_count",
    )
    if recorded + undocumented != observations:
        raise CrossProjectReceiptError(
            f"{label} independent-unit counts do not sum to observations"
        )
    recorded_ids = _require_str_list(
        row.get("observation_ids_with_independent_unit_count"),
        f"{label}.observation_ids_with_independent_unit_count",
        max_len=128,
    )
    undocumented_ids = _require_str_list(
        row.get("observation_ids_with_undocumented_independent_unit_count"),
        f"{label}.observation_ids_with_undocumented_independent_unit_count",
        max_len=128,
    )
    if len(recorded_ids) != recorded or len(undocumented_ids) != undocumented:
        raise CrossProjectReceiptError(
            f"{label} independent-unit observation ID lists do not match the recorded counts"
        )
    if len(set(recorded_ids)) != len(recorded_ids) or len(set(undocumented_ids)) != len(undocumented_ids):
        raise CrossProjectReceiptError(f"{label} independent-unit observation ID lists contain duplicates")
    if set(recorded_ids) & set(undocumented_ids):
        raise CrossProjectReceiptError(
            f"{label} independent-unit observation ID lists must be disjoint"
        )
    status_counts = _require_count_map(
        row.get("observations_by_status"), f"{label}.observations_by_status",
        expected_keys=expected_status_keys,
    )
    if sum(status_counts.values()) != observations:
        raise CrossProjectReceiptError(f"{label}.observations_by_status does not sum to observations")
    return observations, recorded, undocumented


def adapt_baseevidence_coverage_audit(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``baseevidence-coverage-audit/1``."""
    _require_exact_keys(doc, BASEEVIDENCE_COVERAGE_KEYS, "receipt")
    _require_exact_str(doc, "schema", BASEEVIDENCE_COVERAGE_AUDIT_SCHEMA, "receipt")
    _require_exact_str(doc, "status", BASEEVIDENCE_COVERAGE_STATUS, "receipt")
    _require_exact_bool(doc, "descriptive_only", True, "receipt")
    _require_exact_bool(doc, "confirmatory_claim_allowed", False, "receipt")
    _require_exact_bool(doc, "risk_of_bias_score_emitted", False, "receipt")
    _require_exact_bool(doc, "causal_effect_estimated", False, "receipt")
    _require_exact_bool(doc, "functional_rescue_inferred", False, "receipt")

    inputs = _require_dict(doc.get("inputs"), "receipt.inputs")
    _require_exact_keys(inputs, BASEEVIDENCE_INPUTS_KEYS, "receipt.inputs")
    outcomes_sha = _require_sha256(inputs.get("outcomes_sha256"), "inputs.outcomes_sha256")
    studies_sha = _require_sha256(inputs.get("studies_sha256"), "inputs.studies_sha256")

    totals = _require_dict(doc.get("totals"), "receipt.totals")
    _require_exact_keys(totals, BASEEVIDENCE_TOTALS_KEYS, "receipt.totals")
    total_studies = _require_nonneg_int(totals.get("studies"), "totals.studies")
    populated_stages = _require_nonneg_int(totals.get("populated_stages"), "totals.populated_stages")
    domain_count = _require_nonneg_int(totals.get("domains"), "totals.domains")
    total_observations = _require_nonneg_int(totals.get("observations"), "totals.observations")
    total_recorded = _require_nonneg_int(
        totals.get("observations_with_independent_unit_count"),
        "totals.observations_with_independent_unit_count",
    )
    total_undocumented = _require_nonneg_int(
        totals.get("observations_with_undocumented_independent_unit_count"),
        "totals.observations_with_undocumented_independent_unit_count",
    )
    if total_recorded + total_undocumented != total_observations:
        raise CrossProjectReceiptError(
            "totals independent-unit counts do not sum to totals.observations"
        )
    plant_studies = _require_nonneg_int(totals.get("plant_studies"), "totals.plant_studies")
    plant_study_ids = _require_str_list(totals.get("plant_study_ids"), "totals.plant_study_ids", max_len=128)
    if len(plant_study_ids) != plant_studies:
        raise CrossProjectReceiptError("totals.plant_study_ids must hold one ID per plant study")
    _require_nonneg_int(
        totals.get("observations_with_cohort_counts"), "totals.observations_with_cohort_counts"
    )

    raw_stages = _require_list(doc.get("per_stage"), "receipt.per_stage")
    if not raw_stages:
        raise CrossProjectReceiptError("receipt.per_stage must be a non-empty list")
    seen_stages: set[str] = set()
    stage_observations_total = 0
    stage_studies_total = 0
    stage_recorded_total = 0
    stage_undocumented_total = 0
    for index, item in enumerate(raw_stages):
        name = f"per_stage[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, BASEEVIDENCE_STAGE_ROW_KEYS, name)
        stage = _require_nonempty_str(row.get("stage"), f"{name}.stage", max_len=32)
        if stage not in BASEEVIDENCE_STAGES:
            raise CrossProjectReceiptError(f"{name}.stage is not a known study stage")
        if stage in seen_stages:
            raise CrossProjectReceiptError(f"{name}.stage is duplicated: {stage!r}")
        seen_stages.add(stage)
        studies = _require_nonneg_int(row.get("studies"), f"{name}.studies")
        study_ids = _require_str_list(row.get("study_ids"), f"{name}.study_ids", max_len=128)
        if len(study_ids) != studies:
            raise CrossProjectReceiptError(f"{name}.study_ids must hold one ID per study")
        observations, recorded, undocumented = _validate_baseevidence_bucket(
            row, name, BASEEVIDENCE_STATUSES
        )
        stage_observations_total += observations
        stage_studies_total += studies
        stage_recorded_total += recorded
        stage_undocumented_total += undocumented
        domain_map = _require_count_map(
            row.get("observations_by_domain"), f"{name}.observations_by_domain",
            expected_keys=BASEEVIDENCE_DOMAINS,
        )
        if sum(domain_map.values()) != observations:
            raise CrossProjectReceiptError(f"{name}.observations_by_domain does not sum to observations")
    if populated_stages != len(raw_stages):
        raise CrossProjectReceiptError("totals.populated_stages must equal the per_stage length")
    if stage_observations_total != total_observations:
        raise CrossProjectReceiptError("per_stage observations do not sum to totals.observations")
    if stage_studies_total != total_studies:
        raise CrossProjectReceiptError("per_stage studies do not sum to totals.studies")
    if stage_recorded_total != total_recorded or stage_undocumented_total != total_undocumented:
        raise CrossProjectReceiptError(
            "per_stage independent-unit counts do not sum to totals"
        )

    raw_domains = _require_list(doc.get("per_domain"), "receipt.per_domain")
    if len(raw_domains) != len(BASEEVIDENCE_DOMAINS):
        raise CrossProjectReceiptError(
            "receipt.per_domain must cover every known outcome domain"
        )
    seen_domains: set[str] = set()
    domain_observations_total = 0
    domain_recorded_total = 0
    domain_undocumented_total = 0
    for index, item in enumerate(raw_domains):
        name = f"per_domain[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, BASEEVIDENCE_DOMAIN_ROW_KEYS, name)
        domain = _require_nonempty_str(row.get("domain"), f"{name}.domain", max_len=64)
        if domain not in BASEEVIDENCE_DOMAINS:
            raise CrossProjectReceiptError(f"{name}.domain is not a known outcome domain")
        if domain in seen_domains:
            raise CrossProjectReceiptError(f"{name}.domain is duplicated: {domain!r}")
        seen_domains.add(domain)
        observations, recorded, undocumented = _validate_baseevidence_bucket(
            row, name, BASEEVIDENCE_STATUSES
        )
        domain_observations_total += observations
        domain_recorded_total += recorded
        domain_undocumented_total += undocumented
        _require_count_map(
            row.get("comparison_design_distribution"),
            f"{name}.comparison_design_distribution",
            expected_keys=BASEEVIDENCE_DESIGNS,
        )
        _require_count_map(
            row.get("endpoint_hierarchy_distribution"),
            f"{name}.endpoint_hierarchy_distribution",
            expected_keys=BASEEVIDENCE_HIERARCHIES,
        )
    if seen_domains != BASEEVIDENCE_DOMAINS:
        raise CrossProjectReceiptError("per_domain must cover every known outcome domain exactly once")
    if domain_count != len(raw_domains):
        raise CrossProjectReceiptError("totals.domains must equal the per_domain length")
    if domain_observations_total != total_observations:
        raise CrossProjectReceiptError("per_domain observations do not sum to totals.observations")
    if domain_recorded_total != total_recorded or domain_undocumented_total != total_undocumented:
        raise CrossProjectReceiptError(
            "per_domain independent-unit counts do not sum to totals"
        )

    for key, expected_keys in (
        ("comparison_design_distribution", BASEEVIDENCE_DESIGNS),
        ("endpoint_hierarchy_distribution", BASEEVIDENCE_HIERARCHIES),
        ("signal_role_distribution", BASEEVIDENCE_SIGNAL_ROLES),
        ("observation_status_distribution", BASEEVIDENCE_STATUSES),
    ):
        distribution = _require_count_map(doc.get(key), f"receipt.{key}", expected_keys=expected_keys)
        if sum(distribution.values()) != total_observations:
            raise CrossProjectReceiptError(f"receipt.{key} does not sum to totals.observations")

    iuc = _require_dict(doc.get("independent_unit_coverage"), "receipt.independent_unit_coverage")
    _require_exact_keys(iuc, BASEEVIDENCE_IUC_KEYS, "receipt.independent_unit_coverage")
    iuc_observations = _require_nonneg_int(
        iuc.get("observations"), "independent_unit_coverage.observations"
    )
    iuc_recorded = _require_nonneg_int(
        iuc.get("observations_with_independent_unit_count"),
        "independent_unit_coverage.observations_with_independent_unit_count",
    )
    iuc_undocumented = _require_nonneg_int(
        iuc.get("observations_with_undocumented_independent_unit_count"),
        "independent_unit_coverage.observations_with_undocumented_independent_unit_count",
    )
    if iuc_recorded + iuc_undocumented != iuc_observations:
        raise CrossProjectReceiptError(
            "independent_unit_coverage counts do not sum to observations"
        )
    iuc_recorded_ids = _require_str_list(
        iuc.get("observation_ids_with_independent_unit_count"),
        "independent_unit_coverage.observation_ids_with_independent_unit_count",
        max_len=128,
    )
    iuc_undocumented_ids = _require_str_list(
        iuc.get("observation_ids_with_undocumented_independent_unit_count"),
        "independent_unit_coverage.observation_ids_with_undocumented_independent_unit_count",
        max_len=128,
    )
    if len(iuc_recorded_ids) != iuc_recorded or len(iuc_undocumented_ids) != iuc_undocumented:
        raise CrossProjectReceiptError(
            "independent_unit_coverage ID lists do not match the recorded counts"
        )
    if len(set(iuc_recorded_ids)) != len(iuc_recorded_ids) or len(
        set(iuc_undocumented_ids)
    ) != len(iuc_undocumented_ids):
        raise CrossProjectReceiptError(
            "independent_unit_coverage ID lists contain duplicates"
        )
    if set(iuc_recorded_ids) & set(iuc_undocumented_ids):
        raise CrossProjectReceiptError(
            "independent_unit_coverage ID lists must be disjoint"
        )
    if (
        iuc_observations != total_observations
        or iuc_recorded != total_recorded
        or iuc_undocumented != total_undocumented
    ):
        raise CrossProjectReceiptError(
            "independent_unit_coverage must match totals.observations counts"
        )

    rob = _require_dict(doc.get("risk_of_bias_reporting_fields"), "receipt.risk_of_bias_reporting_fields")
    _require_exact_keys(rob, BASEEVIDENCE_ROB_KEYS, "receipt.risk_of_bias_reporting_fields")
    _require_nonempty_str(rob.get("note"), "risk_of_bias_reporting_fields.note")
    for field_name in ("blinding", "randomization"):
        block = _require_dict(
            rob.get(field_name), f"risk_of_bias_reporting_fields.{field_name}"
        )
        extra = set(block) - BASEEVIDENCE_ROB_FIELD_KEYS
        missing = {"searched_field_names", "field_names_present", "reporting_presence"} - set(block)
        if extra or missing:
            raise CrossProjectReceiptError(
                f"risk_of_bias_reporting_fields.{field_name} keys mismatch "
                f"(missing={sorted(missing)}, unexpected={sorted(extra)})"
            )
        searched = _require_str_list(
            block.get("searched_field_names"),
            f"risk_of_bias_reporting_fields.{field_name}.searched_field_names",
            max_len=64,
        )
        if not searched:
            raise CrossProjectReceiptError(
                f"risk_of_bias_reporting_fields.{field_name}.searched_field_names must not be empty"
            )
        present = _require_str_list(
            block.get("field_names_present"),
            f"risk_of_bias_reporting_fields.{field_name}.field_names_present",
            max_len=64,
        )
        presence = _require_nonempty_str(
            block.get("reporting_presence"),
            f"risk_of_bias_reporting_fields.{field_name}.reporting_presence",
            max_len=32,
        )
        if presence == "not_carried_by_catalog":
            if present:
                raise CrossProjectReceiptError(
                    f"risk_of_bias_reporting_fields.{field_name} not-carried mode must not list present fields"
                )
            if block.get("observations_with_field") is not None or block.get(
                "observations_with_non_null_value"
            ) is not None:
                raise CrossProjectReceiptError(
                    f"risk_of_bias_reporting_fields.{field_name} not-carried mode must use null counts"
                )
        elif presence == "carried_by_catalog":
            if not present:
                raise CrossProjectReceiptError(
                    f"risk_of_bias_reporting_fields.{field_name} carried mode must list present fields"
                )
            _require_nonneg_int(
                block.get("observations_with_field"),
                f"risk_of_bias_reporting_fields.{field_name}.observations_with_field",
            )
            _require_nonneg_int(
                block.get("observations_with_non_null_value"),
                f"risk_of_bias_reporting_fields.{field_name}.observations_with_non_null_value",
            )
        else:
            raise CrossProjectReceiptError(
                f"risk_of_bias_reporting_fields.{field_name}.reporting_presence is unknown"
            )

    plant_linkage = doc.get("plant_correction_linkage")
    plant_summary: dict[str, Any] | None = None
    if plant_linkage is not None:
        linkage = _require_dict(plant_linkage, "receipt.plant_correction_linkage")
        _require_exact_keys(linkage, BASEEVIDENCE_PLANT_LINKAGE_KEYS, "receipt.plant_correction_linkage")
        _require_nonempty_str(
            linkage.get("addendum_schema"), "plant_correction_linkage.addendum_schema", max_len=128
        )
        addendum_sha = _require_sha256(
            linkage.get("addendum_sha256"), "plant_correction_linkage.addendum_sha256"
        )
        catalog_plant_studies = _require_nonneg_int(
            linkage.get("catalog_plant_studies"), "plant_correction_linkage.catalog_plant_studies"
        )
        addendum_entries = _require_nonneg_int(
            linkage.get("addendum_entries"), "plant_correction_linkage.addendum_entries"
        )
        entries_with_corrections = _require_nonneg_int(
            linkage.get("entries_with_corrections"),
            "plant_correction_linkage.entries_with_corrections",
        )
        linked_corrections = _require_nonneg_int(
            linkage.get("linked_corrections"), "plant_correction_linkage.linked_corrections"
        )
        correction_pmids = _require_str_list(
            linkage.get("correction_pmids"), "plant_correction_linkage.correction_pmids", max_len=32
        )
        if entries_with_corrections > addendum_entries:
            raise CrossProjectReceiptError(
                "plant_correction_linkage.entries_with_corrections must not exceed addendum_entries"
            )
        if linked_corrections != len(correction_pmids):
            raise CrossProjectReceiptError(
                "plant_correction_linkage.linked_corrections must equal the correction PMID count"
            )
        if catalog_plant_studies != plant_studies:
            raise CrossProjectReceiptError(
                "plant_correction_linkage.catalog_plant_studies disagrees with totals.plant_studies"
            )
        linked_studies = _require_str_list(
            linkage.get("plant_studies_with_correction_link"),
            "plant_correction_linkage.plant_studies_with_correction_link",
            max_len=128,
        )
        without_entries = _require_str_list(
            linkage.get("plant_studies_without_addendum_entry"),
            "plant_correction_linkage.plant_studies_without_addendum_entry",
            max_len=128,
        )
        plant_summary = {
            "addendum_schema": linkage["addendum_schema"],
            "addendum_sha256": addendum_sha,
            "catalog_plant_studies": catalog_plant_studies,
            "addendum_entries": addendum_entries,
            "entries_with_corrections": entries_with_corrections,
            "linked_corrections": linked_corrections,
            "correction_pmids": correction_pmids,
            "plant_studies_with_correction_link": linked_studies,
            "plant_studies_without_addendum_entry": without_entries,
        }

    limits = _require_str_list(doc.get("limits"), "receipt.limits")
    if not limits:
        raise CrossProjectReceiptError("receipt.limits must not be empty")

    input_pins: dict[str, Any] = {
        "outcomes_sha256": outcomes_sha,
        "studies_sha256": studies_sha,
    }
    if plant_summary is not None:
        input_pins["plant_addendum_sha256"] = plant_summary["addendum_sha256"]

    return _base_intake(
        adapter="baseevidence-coverage-audit/1",
        source_repo="base-editing-evidence",
        source_schema="baseevidence-coverage-audit/1",
        domain="dna_base_editing_coverage_audit",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins=input_pins,
        summary={
            "status": BASEEVIDENCE_COVERAGE_STATUS,
            "studies": total_studies,
            "populated_stages": populated_stages,
            "domains": domain_count,
            "observations": total_observations,
            "observations_with_independent_unit_count": total_recorded,
            "observations_with_undocumented_independent_unit_count": total_undocumented,
            "plant_studies": plant_studies,
            "plant_study_ids": plant_study_ids,
            "plant_correction_linkage": plant_summary,
            "risk_of_bias_score_emitted": False,
        },
        enforced_boundaries={
            "descriptive_only": True,
            "confirmatory_claim_allowed": False,
            "risk_of_bias_score_emitted": False,
            "causal_effect_estimated": False,
            "functional_rescue_inferred": False,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter 12: iris-color-without-contacts scenario coverage audit


IRIS_SCENARIO_COVERAGE_SCHEMA = "iris-scenario-coverage-audit/1"
IRIS_SCENARIO_COUNT_SEMANTICS = (
    "descriptive_per_scenario_only_no_pooling_no_wilson_no_confirmatory_claim"
)
IRIS_ISOTOPE_READOUT_FIELD = "old_fraction"
IRIS_SCENARIO_COVERAGE_KEYS = frozenset({
    "schema",
    "descriptive_per_scenario_only",
    "pooled_statistics_allowed",
    "confirmatory_claim_allowed",
    "synthetic_only",
    "scenario_set_match",
    "declared_scenario_count",
    "reported_scenario_count",
    "declared_scenarios",
    "reported_scenarios",
    "per_scenario_counts",
    "total_observed_records",
    "total_arm_records",
    "old_fraction_readouts_checked",
    "isotope_readout_field",
    "inputs",
    "interpretation",
    "scientific_review",
})
IRIS_SCENARIO_ROW_KEYS = frozenset({
    "scenario_id",
    "declared_half_time_ratio",
    "reported_half_time_ratio",
    "undeclared_designs",
    "designs",
    "total_observed_records",
    "total_record_status_counts",
    "total_arm_status_counts",
    "total_readouts_checked",
    "old_fraction_present_in_every_readout",
    "count_semantics",
})
IRIS_DESIGN_ROW_KEYS = frozenset({
    "observed_records",
    "record_status_counts",
    "arm_status_counts",
    "readouts_checked",
    "old_fraction_present_in_every_readout",
    "declared_expected_pairs",
    "declared_pairs_without_records",
    "records_outside_declared_design",
})
IRIS_RECORD_STATUS_KEYS = frozenset({"evaluable", "unevaluable", "missing", "total_records"})
IRIS_ARM_STATUS_KEYS = frozenset({"evaluable", "unevaluable", "missing", "total_arm_records"})
IRIS_AUDIT_ALLOWED_ATTESTATION_KEYS = frozenset({
    "pooled_statistics_reported",
    "pooled_statistics_allowed",
})


def _scan_forbidden_iris_audit_keys(node: Any, path: str = "$") -> None:
    pending: list[tuple[Any, str, int]] = [(node, path, 1)]
    while pending:
        current, current_path, depth = pending.pop()
        if depth > MAX_JSON_DEPTH:
            raise CrossProjectReceiptError(
                f"Iris scenario-coverage audit exceeds maximum JSON nesting depth "
                f"({MAX_JSON_DEPTH}) at {current_path}"
            )
        if isinstance(current, dict):
            next_depth = depth + 1
            for key, value in current.items():
                lowered = key.lower()
                if lowered in FORBIDDEN_IRIS_STAT_KEYS:
                    raise CrossProjectReceiptError(
                        f"Iris scenario-coverage audit contains forbidden pooled/Wilson statistical "
                        f"field at {current_path}.{key}"
                    )
                if "wilson" in lowered:
                    raise CrossProjectReceiptError(
                        f"Iris scenario-coverage audit contains forbidden Wilson statistical field "
                        f"at {current_path}.{key}"
                    )
                if "pooled" in lowered and lowered not in IRIS_AUDIT_ALLOWED_ATTESTATION_KEYS:
                    raise CrossProjectReceiptError(
                        f"Iris scenario-coverage audit contains forbidden pooled statistical field "
                        f"at {current_path}.{key}"
                    )
                pending.append((value, f"{current_path}.{key}", next_depth))
        elif isinstance(current, list):
            next_depth = depth + 1
            for index, item in enumerate(current):
                pending.append((item, f"{current_path}[{index}]", next_depth))


def _validate_iris_status_counts(
    value: Any,
    label: str,
    expected_keys: frozenset[str],
    total_key: str,
) -> tuple[int, dict[str, int]]:
    counts = _require_dict(value, label)
    _require_exact_keys(counts, expected_keys, label)
    cleaned: dict[str, int] = {}
    for key in sorted(expected_keys):
        cleaned[key] = _require_nonneg_int(counts.get(key), f"{label}.{key}")
    total = _require_nonneg_int(counts.get(total_key), f"{label}.{total_key}")
    status_sum = sum(count for key, count in cleaned.items() if key != total_key)
    if status_sum != total:
        raise CrossProjectReceiptError(f"{label} status counts do not sum to {total_key}")
    return total, cleaned


def _validate_iris_design_row(value: Any, label: str) -> dict[str, Any]:
    row = _require_dict(value, label)
    _require_exact_keys(row, IRIS_DESIGN_ROW_KEYS, label)
    observed = _require_nonneg_int(row.get("observed_records"), f"{label}.observed_records")
    record_total, _ = _validate_iris_status_counts(
        row.get("record_status_counts"),
        f"{label}.record_status_counts",
        IRIS_RECORD_STATUS_KEYS,
        "total_records",
    )
    if record_total != observed:
        raise CrossProjectReceiptError(
            f"{label}.record_status_counts.total_records must equal observed_records"
        )
    _validate_iris_status_counts(
        row.get("arm_status_counts"),
        f"{label}.arm_status_counts",
        IRIS_ARM_STATUS_KEYS,
        "total_arm_records",
    )
    readouts = _require_nonneg_int(row.get("readouts_checked"), f"{label}.readouts_checked")
    _require_exact_bool(row, "old_fraction_present_in_every_readout", True, label)
    for key in (
        "declared_expected_pairs",
        "declared_pairs_without_records",
        "records_outside_declared_design",
    ):
        if row.get(key) is not None:
            _require_nonneg_int(row.get(key), f"{label}.{key}")
    return {
        "observed_records": observed,
        "readouts_checked": readouts,
        "declared_expected_pairs": row.get("declared_expected_pairs"),
        "declared_pairs_without_records": row.get("declared_pairs_without_records"),
        "records_outside_declared_design": row.get("records_outside_declared_design"),
    }


def adapt_iris_scenario_coverage_audit(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``iris-scenario-coverage-audit/1``."""
    _require_exact_keys(doc, IRIS_SCENARIO_COVERAGE_KEYS, "receipt")
    _require_exact_str(doc, "schema", IRIS_SCENARIO_COVERAGE_SCHEMA, "receipt")
    _require_exact_bool(doc, "descriptive_per_scenario_only", True, "receipt")
    _require_exact_bool(doc, "pooled_statistics_allowed", False, "receipt")
    _require_exact_bool(doc, "confirmatory_claim_allowed", False, "receipt")
    _require_exact_bool(doc, "synthetic_only", True, "receipt")
    _require_exact_bool(doc, "scenario_set_match", True, "receipt")
    _require_exact_str(doc, "isotope_readout_field", IRIS_ISOTOPE_READOUT_FIELD, "receipt")
    _require_exact_str(doc, "scientific_review", STATUS_NOT_REVIEWED, "receipt")
    _require_nonempty_str(doc.get("interpretation"), "receipt.interpretation")

    # Reject any pooled or Wilson statistical keys anywhere in the audit tree.
    _scan_forbidden_iris_audit_keys(doc)

    declared_scenarios = _require_str_list(
        doc.get("declared_scenarios"), "receipt.declared_scenarios", max_len=128
    )
    reported_scenarios = _require_str_list(
        doc.get("reported_scenarios"), "receipt.reported_scenarios", max_len=128
    )
    declared_count = _require_pos_int(
        doc.get("declared_scenario_count"), "receipt.declared_scenario_count"
    )
    reported_count = _require_pos_int(
        doc.get("reported_scenario_count"), "receipt.reported_scenario_count"
    )
    if len(set(declared_scenarios)) != len(declared_scenarios):
        raise CrossProjectReceiptError("receipt.declared_scenarios contains duplicates")
    if len(set(reported_scenarios)) != len(reported_scenarios):
        raise CrossProjectReceiptError("receipt.reported_scenarios contains duplicates")
    if declared_count != len(declared_scenarios) or reported_count != len(reported_scenarios):
        raise CrossProjectReceiptError(
            "declared/reported scenario counts must match their scenario lists"
        )
    declared_scenario_set = set(declared_scenarios)
    if declared_scenario_set != set(reported_scenarios):
        raise CrossProjectReceiptError(
            "declared and reported scenario ID sets must match when scenario_set_match is true"
        )

    raw_scenarios = _require_list(doc.get("per_scenario_counts"), "receipt.per_scenario_counts")
    if not raw_scenarios:
        raise CrossProjectReceiptError("receipt.per_scenario_counts must be a non-empty list")
    seen_scenario_ids: set[str] = set()
    total_observed = 0
    total_arm = 0
    total_readouts = 0
    cleaned_scenarios: list[dict[str, Any]] = []
    for index, item in enumerate(raw_scenarios):
        name = f"per_scenario_counts[{index}]"
        row = _require_dict(item, name)
        _require_exact_keys(row, IRIS_SCENARIO_ROW_KEYS, name)
        scenario_id = _require_nonempty_str(row.get("scenario_id"), f"{name}.scenario_id", max_len=128)
        if scenario_id in seen_scenario_ids:
            raise CrossProjectReceiptError(f"{name}.scenario_id is duplicated: {scenario_id!r}")
        seen_scenario_ids.add(scenario_id)
        if scenario_id not in declared_scenario_set:
            raise CrossProjectReceiptError(
                f"{name}.scenario_id is not in the declared scenario set"
            )
        declared_ratio = _require_finite_num(
            row.get("declared_half_time_ratio"), f"{name}.declared_half_time_ratio"
        )
        reported_ratio = _require_finite_num(
            row.get("reported_half_time_ratio"), f"{name}.reported_half_time_ratio"
        )
        if declared_ratio != reported_ratio:
            raise CrossProjectReceiptError(
                f"{name} declared and reported half-time ratios must agree"
            )
        undeclared_designs = _require_str_list(
            row.get("undeclared_designs"), f"{name}.undeclared_designs", max_len=64
        )
        designs = _require_dict(row.get("designs"), f"{name}.designs")
        if not designs:
            raise CrossProjectReceiptError(f"{name}.designs must be a non-empty object")
        design_summaries: dict[str, Any] = {}
        scenario_observed = 0
        scenario_arm = 0
        scenario_readouts = 0
        for design_name, design_row in sorted(designs.items()):
            _require_nonempty_str(design_name, f"{name}.designs key", max_len=64)
            summary = _validate_iris_design_row(design_row, f"{name}.designs.{design_name}")
            arm_total = _require_nonneg_int(
                design_row["arm_status_counts"]["total_arm_records"],
                f"{name}.designs.{design_name}.arm_status_counts.total_arm_records",
            )
            scenario_observed += summary["observed_records"]
            scenario_arm += arm_total
            scenario_readouts += summary["readouts_checked"]
            design_summaries[design_name] = summary
        observed = _require_nonneg_int(
            row.get("total_observed_records"), f"{name}.total_observed_records"
        )
        if observed != scenario_observed:
            raise CrossProjectReceiptError(
                f"{name}.total_observed_records does not reconcile with its designs"
            )
        record_total, _ = _validate_iris_status_counts(
            row.get("total_record_status_counts"),
            f"{name}.total_record_status_counts",
            IRIS_RECORD_STATUS_KEYS,
            "total_records",
        )
        if record_total != observed:
            raise CrossProjectReceiptError(
                f"{name}.total_record_status_counts.total_records must equal total_observed_records"
            )
        arm_total, _ = _validate_iris_status_counts(
            row.get("total_arm_status_counts"),
            f"{name}.total_arm_status_counts",
            IRIS_ARM_STATUS_KEYS,
            "total_arm_records",
        )
        if arm_total != scenario_arm:
            raise CrossProjectReceiptError(
                f"{name}.total_arm_status_counts does not reconcile with its designs"
            )
        readouts = _require_nonneg_int(row.get("total_readouts_checked"), f"{name}.total_readouts_checked")
        if readouts != scenario_readouts:
            raise CrossProjectReceiptError(
                f"{name}.total_readouts_checked does not reconcile with its designs"
            )
        _require_exact_bool(row, "old_fraction_present_in_every_readout", True, name)
        _require_exact_str(row, "count_semantics", IRIS_SCENARIO_COUNT_SEMANTICS, name)
        total_observed += observed
        total_arm += arm_total
        total_readouts += readouts
        cleaned_scenarios.append({
            "scenario_id": scenario_id,
            "declared_half_time_ratio": declared_ratio,
            "reported_half_time_ratio": reported_ratio,
            "undeclared_designs": undeclared_designs,
            "design_names": sorted(design_summaries),
            "total_observed_records": observed,
            "total_arm_records": arm_total,
            "total_readouts_checked": readouts,
        })

    if doc.get("total_observed_records") != total_observed:
        raise CrossProjectReceiptError(
            "receipt.total_observed_records does not reconcile with per_scenario_counts"
        )
    if doc.get("total_arm_records") != total_arm:
        raise CrossProjectReceiptError(
            "receipt.total_arm_records does not reconcile with per_scenario_counts"
        )
    if doc.get("old_fraction_readouts_checked") != total_readouts:
        raise CrossProjectReceiptError(
            "receipt.old_fraction_readouts_checked does not reconcile with per_scenario_counts"
        )

    inputs = _require_dict(doc.get("inputs"), "receipt.inputs")
    mode = _require_nonempty_str(inputs.get("mode"), "inputs.mode", max_len=32)
    input_pins: dict[str, Any] = {"mode": mode}
    if mode == "files":
        _require_exact_keys(
            inputs,
            {"mode", "assumptions_path", "assumptions_sha256", "results_path", "results_sha256"},
            "receipt.inputs",
        )
        input_pins["assumptions_sha256"] = _require_sha256(
            inputs.get("assumptions_sha256"), "inputs.assumptions_sha256"
        )
        input_pins["results_sha256"] = _require_sha256(
            inputs.get("results_sha256"), "inputs.results_sha256"
        )
        input_pins["assumptions_path"] = _require_nonempty_str(
            inputs.get("assumptions_path"), "inputs.assumptions_path"
        )
        input_pins["results_path"] = _require_nonempty_str(
            inputs.get("results_path"), "inputs.results_path"
        )
    elif mode == "fixture":
        _require_exact_keys(
            inputs, {"mode", "fixture_path", "fixture_sha256"}, "receipt.inputs"
        )
        input_pins["fixture_sha256"] = _require_sha256(
            inputs.get("fixture_sha256"), "inputs.fixture_sha256"
        )
        input_pins["fixture_path"] = _require_nonempty_str(
            inputs.get("fixture_path"), "inputs.fixture_path"
        )
    elif mode == "in_memory":
        _require_exact_keys(inputs, {"mode"}, "receipt.inputs")
    else:
        raise CrossProjectReceiptError(
            f"inputs.mode must be one of files, fixture, in_memory (got {mode!r})"
        )

    return _base_intake(
        adapter="iris-scenario-coverage-audit/1",
        source_repo="iris-color-without-contacts",
        source_schema="iris-scenario-coverage-audit/1",
        domain="iris_pigment_washout_scenario_coverage",
        receipt_sha256=receipt_sha256,
        receipt_bytes=receipt_bytes,
        receipt_filename=receipt_filename,
        input_pins=input_pins,
        summary={
            "scenario_count": len(cleaned_scenarios),
            "declared_scenario_count": declared_count,
            "reported_scenario_count": reported_count,
            "scenario_ids": sorted(seen_scenario_ids),
            "per_scenario_counts": cleaned_scenarios,
            "total_observed_records": total_observed,
            "total_arm_records": total_arm,
            "old_fraction_readouts_checked": total_readouts,
            "isotope_readout_field": IRIS_ISOTOPE_READOUT_FIELD,
            "pooled_statistics_allowed": False,
            "confirmatory_claim_allowed": False,
        },
        enforced_boundaries={
            "descriptive_per_scenario_only": True,
            "pooled_statistics_allowed": False,
            "confirmatory_claim_allowed": False,
            "synthetic_only": True,
            "scenario_set_match": True,
            "isotope_readout_field": IRIS_ISOTOPE_READOUT_FIELD,
            "scientific_review": STATUS_NOT_REVIEWED,
        },
    )


# --------------------------------------------------------------------------- Adapter Registry & Entry Points


ADAPTERS = {
    "baseevidence-desk-receipt/1": adapt_base_editing_receipt,
    "iris-color-without-contacts/desk-receipt/1": adapt_iris_desk_receipt,
    "reversible-iris-color-change/desk-receipt/2": adapt_iris_desk_receipt,
    "organoid-oxygen-lab/mesh-sensitivity/1": adapt_oxygen_mesh_sensitivity,
    "organoid-oxygen-lab/phenotyping-size-sensitivity/1": adapt_oxygen_phenotyping_size_sensitivity,
    "bioprinting-workbench/inert-custody-receipt/1": adapt_bioprint_inert_custody,
    "humanoid-robotics/task-audit/1": adapt_humanoid_audit_receipt,
    "humanoid-robotics/readiness-audit/1": adapt_humanoid_audit_receipt,
    "humanoid-robotics/variant-audit/1": adapt_humanoid_audit_receipt,
    "open-construction-equipment/operating-cycles/1": adapt_oce_operating_cycles,
    "synthetic-farm-storm-sequence/1": adapt_farm_storm_sequence,
    "bioprinting-workbench/custody-chain/1": adapt_bioprint_custody_chain,
    "synthetic-aerial-review-decision/1": adapt_aerial_review_decision,
    "follow-me-synthetic-fleet-coverage/1": adapt_follow_me_fleet_coverage,
    "baseevidence-coverage-audit/1": adapt_baseevidence_coverage_audit,
    "iris-scenario-coverage-audit/1": adapt_iris_scenario_coverage_audit,
}


def verify_receipt_bytes(
    raw: bytes,
    *,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate bounded receipt bytes and return a normalized Desk intake record."""
    doc = parse_strict_json_bytes(raw, label=receipt_filename or "receipt")
    schema = doc.get("schema")
    if not isinstance(schema, str) or schema not in ADAPTERS:
        raise CrossProjectReceiptError(
            f"Unsupported or missing cross-project receipt schema: {schema!r}"
        )
    digest = sha256_bytes(raw)
    return ADAPTERS[schema](
        doc,
        receipt_sha256=digest,
        receipt_bytes=len(raw),
        receipt_filename=receipt_filename,
    )


def verify_receipt_file(path: str | Path) -> dict[str, Any]:
    """Read, validate, and normalize a single regular non-symlink cross-project receipt file."""
    file_path = Path(path)
    raw = read_regular_file_bytes(file_path, label=file_path.name or str(file_path))
    return verify_receipt_bytes(raw, receipt_filename=file_path.name)


def build_intake_bundle(
    receipt_paths: list[str | Path],
    *,
    bundle_dir: str | Path,
    index_name: str = "cross-portfolio-intake-index.json",
) -> dict[str, Any]:
    """Verify receipt files and assemble a deterministic SHA-256 pinned intake bundle index.

    Receipt paths inside the index are stored relative to ``bundle_dir`` when located
    beneath it (fail-closed if a receipt escapes ``bundle_dir``).
    """
    if not receipt_paths:
        raise CrossProjectReceiptError("At least one receipt file is required to build a bundle")
    if len(receipt_paths) > MAX_BUNDLE_RECEIPTS:
        raise CrossProjectReceiptError(
            f"Bundle exceeds maximum of {MAX_BUNDLE_RECEIPTS} receipt files"
        )

    out_dir = Path(bundle_dir)
    if out_dir.is_symlink():
        raise CrossProjectReceiptError("Bundle output directory must not be a symbolic link")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_resolved = out_dir.resolve(strict=True)

    seen_rel_paths: set[str] = set()
    entries: list[dict[str, Any]] = []
    source_repos: set[str] = set()
    schemas: set[str] = set()

    for raw_path in receipt_paths:
        src_path = Path(raw_path)
        raw = read_regular_file_bytes(src_path, label=str(src_path))
        normalized = verify_receipt_bytes(raw, receipt_filename=src_path.name)
        src_resolved = src_path.resolve(strict=True)
        try:
            rel = src_resolved.relative_to(out_resolved).as_posix()
        except ValueError as exc:
            raise CrossProjectReceiptError(
                f"Receipt file {src_path} must reside inside bundle directory {out_dir}"
            ) from exc
        rel = _safe_rel_posix(rel, "receipt_path")
        if rel in seen_rel_paths:
            raise CrossProjectReceiptError(f"Duplicate receipt path in bundle: {rel}")
        seen_rel_paths.add(rel)

        entries.append({
            "receipt_path": rel,
            "receipt_sha256": normalized["receipt_sha256"],
            "receipt_bytes": normalized["receipt_bytes"],
            "intake": normalized,
        })
        source_repos.add(normalized["source_repo"])
        schemas.add(normalized["source_schema"])

    entries.sort(key=lambda item: item["receipt_path"])

    bundle = {
        "schema": BUNDLE_SCHEMA,
        "bytes_verified": True,
        "scientific_review": STATUS_NOT_REVIEWED,
        "confirmatory_claim_allowed": False,
        "physical_or_clinical_authorization": False,
        "receipt_count": len(entries),
        "source_repos": sorted(source_repos),
        "source_schemas": sorted(schemas),
        "entries": entries,
        "limits": list(DEFAULT_LIMITS),
    }

    index_path = out_dir / index_name
    if index_path.is_symlink():
        raise CrossProjectReceiptError("Index path must not be a symbolic link")
    encoded = (json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    import tempfile

    fd, tmp_name = tempfile.mkstemp(prefix=f".{index_path.name}.", suffix=".tmp", dir=out_dir)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, index_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return bundle


def verify_intake_bundle(index_path: str | Path) -> dict[str, Any]:
    """Re-verify an intake bundle index and every pinned receipt file on disk (fail-closed)."""
    idx_path = Path(index_path)
    raw_idx = read_regular_file_bytes(idx_path, label=idx_path.name or "bundle index")
    bundle = parse_strict_json_bytes(raw_idx, label=idx_path.name or "bundle index")
    bundle_sha256 = sha256_bytes(raw_idx)

    _require_exact_str(bundle, "schema", BUNDLE_SCHEMA, "bundle")
    _require_exact_bool(bundle, "bytes_verified", True, "bundle")
    _require_exact_str(bundle, "scientific_review", STATUS_NOT_REVIEWED, "bundle")
    _require_exact_bool(bundle, "confirmatory_claim_allowed", False, "bundle")
    _require_exact_bool(bundle, "physical_or_clinical_authorization", False, "bundle")

    raw_entries = _require_list(bundle.get("entries"), "bundle.entries")
    if not raw_entries or len(raw_entries) > MAX_BUNDLE_RECEIPTS:
        raise CrossProjectReceiptError(
            f"bundle.entries must contain 1 to {MAX_BUNDLE_RECEIPTS} entries"
        )
    declared_count = _require_pos_int(bundle.get("receipt_count"), "bundle.receipt_count")
    if declared_count != len(raw_entries):
        raise CrossProjectReceiptError("bundle.receipt_count disagrees with bundle.entries length")

    bundle_root = idx_path.resolve(strict=True).parent
    seen_paths: set[str] = set()
    observed_repos: set[str] = set()
    observed_schemas: set[str] = set()
    verified_entries: list[dict[str, Any]] = []

    for i, item in enumerate(raw_entries):
        entry = _require_dict(item, f"bundle.entries[{i}]")
        rel = _safe_rel_posix(entry.get("receipt_path"), f"bundle.entries[{i}].receipt_path")
        if rel in seen_paths:
            raise CrossProjectReceiptError(f"bundle contains duplicate receipt_path: {rel}")
        seen_paths.add(rel)

        expected_sha = _require_sha256(
            entry.get("receipt_sha256"), f"bundle.entries[{i}].receipt_sha256"
        )
        expected_bytes = _require_pos_int(
            entry.get("receipt_bytes"), f"bundle.entries[{i}].receipt_bytes"
        )
        recorded_intake = _require_dict(entry.get("intake"), f"bundle.entries[{i}].intake")

        # Check every component below bundle_root for symlinks before reading.
        target = bundle_root
        for part in PurePosixPath(rel).parts:
            target = target / part
            try:
                st = target.lstat()
            except FileNotFoundError as exc:
                raise CrossProjectReceiptError(f"Pinned receipt file is missing: {rel}") from exc
            if stat.S_ISLNK(st.st_mode) or _is_reparse_point(st):
                raise CrossProjectReceiptError(f"Pinned receipt path traverses symlink: {rel}")

        if not target.resolve(strict=True).is_relative_to(bundle_root):
            raise CrossProjectReceiptError(f"Pinned receipt path escapes bundle root: {rel}")

        raw_receipt = read_regular_file_bytes(target, label=rel)
        recomputed = verify_receipt_bytes(raw_receipt, receipt_filename=target.name)

        if recomputed["receipt_sha256"] != expected_sha:
            raise CrossProjectReceiptError(
                f"SHA-256 mismatch for {rel}: expected {expected_sha}, got {recomputed['receipt_sha256']}"
            )
        if recomputed["receipt_bytes"] != expected_bytes:
            raise CrossProjectReceiptError(
                f"Byte length mismatch for {rel}: expected {expected_bytes}, got {recomputed['receipt_bytes']}"
            )
        if recorded_intake != recomputed:
            raise CrossProjectReceiptError(
                f"Recorded intake summary for {rel} does not match freshly re-verified receipt bytes"
            )

        observed_repos.add(recomputed["source_repo"])
        observed_schemas.add(recomputed["source_schema"])
        verified_entries.append({
            "receipt_path": rel,
            "source_repo": recomputed["source_repo"],
            "source_schema": recomputed["source_schema"],
            "domain": recomputed["domain"],
            "receipt_sha256": recomputed["receipt_sha256"],
            "receipt_bytes": recomputed["receipt_bytes"],
            "bytes_verified": True,
        })

    if sorted(observed_repos) != bundle.get("source_repos"):
        raise CrossProjectReceiptError("bundle.source_repos disagrees with verified entries")
    if sorted(observed_schemas) != bundle.get("source_schemas"):
        raise CrossProjectReceiptError("bundle.source_schemas disagrees with verified entries")

    return {
        "schema": "regen-workbench/cross-project-bundle-verification/1",
        "index_file": idx_path.name,
        "index_sha256": bundle_sha256,
        "bytes_verified": True,
        "scientific_review": STATUS_NOT_REVIEWED,
        "confirmatory_claim_allowed": False,
        "physical_or_clinical_authorization": False,
        "verified_receipt_count": len(verified_entries),
        "source_repos": sorted(observed_repos),
        "source_schemas": sorted(observed_schemas),
        "entries": verified_entries,
        "limits": list(DEFAULT_LIMITS),
    }


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cross-project-receipts",
        description="Verify and bundle cross-project Research Desk provenance receipts (stdlib-only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Verify and normalize one cross-project receipt JSON")
    p_verify.add_argument("file", help="Path to receipt JSON file")
    p_verify.add_argument("--json", action="store_true", help="Print full normalized intake JSON")

    p_bundle = sub.add_parser(
        "bundle",
        help="Verify receipt files and write a SHA-256 pinned intake bundle index",
    )
    p_bundle.add_argument("--out", required=True, help="Directory containing receipts and output index")
    p_bundle.add_argument(
        "--index-name",
        default="cross-portfolio-intake-index.json",
        help="Output index filename inside --out (default: cross-portfolio-intake-index.json)",
    )
    p_bundle.add_argument("files", nargs="+", help="Receipt JSON files inside --out to pin")

    p_vbundle = sub.add_parser(
        "verify-bundle",
        help="Re-verify a pinned intake bundle index and every receipt file on disk",
    )
    p_vbundle.add_argument("index", help="Path to cross-portfolio-intake-index.json")
    p_vbundle.add_argument("--json", action="store_true", help="Print full verification report JSON")

    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            record = verify_receipt_file(args.file)
            if args.json:
                print(json.dumps(record, indent=2, sort_keys=True, allow_nan=False))
            else:
                print(f"schema             {record['source_schema']}")
                print(f"source_repo        {record['source_repo']}")
                print(f"bytes_verified     {record['bytes_verified']}")
                print(f"receipt_sha256     {record['receipt_sha256']}")
                print(f"scientific_review  {record['scientific_review']}")
                print(f"confirmatory       {record['confirmatory_claim_allowed']}")
                print(f"phys/clin auth     {record['physical_or_clinical_authorization']}")
            return 0
        if args.command == "bundle":
            bundle = build_intake_bundle(
                args.files,
                bundle_dir=args.out,
                index_name=args.index_name,
            )
            print(json.dumps(bundle, indent=2, sort_keys=True, allow_nan=False))
            return 0
        if args.command == "verify-bundle":
            report = verify_intake_bundle(args.index)
            if args.json:
                print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
            else:
                print(f"index              {report['index_file']}")
                print(f"index_sha256       {report['index_sha256']}")
                print(f"bytes_verified     {report['bytes_verified']}")
                print(f"verified_receipts  {report['verified_receipt_count']}")
                print(f"source_repos       {', '.join(report['source_repos'])}")
                print(f"scientific_review  {report['scientific_review']}")
                print(f"confirmatory       {report['confirmatory_claim_allowed']}")
                print(f"phys/clin auth     {report['physical_or_clinical_authorization']}")
            return 0
    except CrossProjectReceiptError as exc:
        print(f"cross-project-receipts: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
