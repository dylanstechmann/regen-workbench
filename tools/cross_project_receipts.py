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
    except json.JSONDecodeError as exc:
        raise CrossProjectReceiptError(f"{label} is not valid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise CrossProjectReceiptError(f"{label} JSON root must be an object")
    _assert_finite_tree(parsed, label)
    return parsed


def _assert_finite_tree(node: Any, path: str) -> None:
    if isinstance(node, float):
        if not math.isfinite(node):
            raise CrossProjectReceiptError(f"{path} contains non-finite float")
    elif isinstance(node, dict):
        for key, value in node.items():
            _assert_finite_tree(value, f"{path}.{key}")
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _assert_finite_tree(item, f"{path}[{idx}]")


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
    if isinstance(node, dict):
        for key, value in node.items():
            lowered = key.lower()
            if lowered in FORBIDDEN_IRIS_STAT_KEYS:
                raise CrossProjectReceiptError(
                    f"Iris receipt contains forbidden pooled/Wilson statistical field at {path}.{key}"
                )
            if ("wilson" in lowered and lowered != "wilson_intervals_reported"):
                raise CrossProjectReceiptError(
                    f"Iris receipt contains forbidden Wilson statistical field at {path}.{key}"
                )
            if ("pooled" in lowered and lowered != "pooled_statistics_reported"):
                raise CrossProjectReceiptError(
                    f"Iris receipt contains forbidden pooled statistical field at {path}.{key}"
                )
            _scan_forbidden_iris_keys(value, f"{path}.{key}")
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _scan_forbidden_iris_keys(item, f"{path}[{idx}]")


def adapt_iris_desk_receipt(
    doc: dict[str, Any],
    *,
    receipt_sha256: str,
    receipt_bytes: int,
    receipt_filename: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize ``iris-color-without-contacts/desk-receipt/1``."""
    _require_exact_str(doc, "schema", "iris-color-without-contacts/desk-receipt/1", "receipt")
    _require_exact_str(doc, "project", "iris-color-without-contacts", "receipt")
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
        adapter="iris-color-without-contacts/desk-receipt/1",
        source_repo="iris-color-without-contacts",
        source_schema="iris-color-without-contacts/desk-receipt/1",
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


# --------------------------------------------------------------------------- Adapter Registry & Entry Points


ADAPTERS = {
    "baseevidence-desk-receipt/1": adapt_base_editing_receipt,
    "iris-color-without-contacts/desk-receipt/1": adapt_iris_desk_receipt,
    "organoid-oxygen-lab/mesh-sensitivity/1": adapt_oxygen_mesh_sensitivity,
    "organoid-oxygen-lab/phenotyping-size-sensitivity/1": adapt_oxygen_phenotyping_size_sensitivity,
    "bioprinting-workbench/inert-custody-receipt/1": adapt_bioprint_inert_custody,
    "humanoid-robotics/task-audit/1": adapt_humanoid_audit_receipt,
    "humanoid-robotics/readiness-audit/1": adapt_humanoid_audit_receipt,
    "humanoid-robotics/variant-audit/1": adapt_humanoid_audit_receipt,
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
    index_path.write_bytes(encoded)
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
