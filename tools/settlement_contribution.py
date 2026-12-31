#!/usr/bin/env python3
"""Synthetic settlement-001 contribution emitter and Research Desk coverage helper.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``) and the vendored canonical
``settlement-scenario/1`` file (``examples/settlement-001/scenario.json``) to:

1. Compute a deterministic Research Desk settlement bio/medical evidence-stream
   coverage summary (separating byte verification, artifact availability, and
   unrecorded scientific review).
2. Emit a canonical ``settlement-contribution/1`` JSON document for
   ``regen-workbench`` (``zone_id: "medical-research"``, ``site: "earth-subsurface"``).
3. Validate a ``settlement-contribution/1`` JSON document locally against the
   vendored scenario contract.

All numeric workloads are synthetic, illustrative declared assumptions
parameterized by live Research Desk catalog counts. Unmodeled physical
resources remain explicitly ``not_assessed`` and are never imputed.
``BG-001..015`` remain UNRESOLVED, ``sustainability`` remains ``not_assessed``,
and ``scientific_review`` remains ``unrecorded_in_catalog`` /
``not_established_by_this_tool``. No clinical, therapeutic, regenerative,
anti-aging, agronomic, biological, or physical actuation readiness is claimed.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import research_progress as progress  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-001" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = ROOT / "examples" / "settlement-001" / "contribution.json"

SCENARIO_SCHEMA = "settlement-scenario/1"
CONTRIBUTION_SCHEMA = "settlement-contribution/1"
COVERAGE_SUMMARY_SCHEMA = "regen-workbench/settlement-desk-coverage/1"

EXPECTED_SCENARIO_ID = "settlement-001"
EXPECTED_SCENARIO_SHA256 = (
    "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00"
)
EXPECTED_SCENARIO_BYTES = 6432

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_contribution.py emit "
    "--out examples/settlement-001/contribution.json"
)

# Explicit declared assumptions layered onto live Research Desk catalog counts.
# Over one 30-day review cycle (scenario.horizon_days):
#   - 0.60 crew-hours per curated Desk card (36 min/card/cycle)
#   - 0.15 crew-hours per pinned artifact (9 min/artifact/cycle)
#   - 0.25 kW active CPU workstation + display power during Desk crew review hours
#   - 0.05 kW continuous lightweight local Research Desk Python service host
#     (24 h/day; excludes GPU folding workloads)
CREW_HOURS_PER_CARD_PER_CYCLE = Decimal("0.60")
CREW_HOURS_PER_ARTIFACT_PER_CYCLE = Decimal("0.15")
WORKSTATION_ACTIVE_KW = Decimal("0.25")
DESK_SERVICE_IDLE_KW = Decimal("0.05")
HOURS_PER_DAY = Decimal("24")

VALID_DIRECTIONS = frozenset({"demand", "supply"})
VALID_RESOURCE_STATUSES = frozenset({"derived", "declared_assumption", "not_assessed"})
VALID_SERVICE_DIRECTIONS = frozenset({"provides", "needs"})
VALID_SERVICE_STATUSES = frozenset(
    {"derived", "declared_assumption", "not_assessed", "evidence_only", "planned"}
)

REQUIRED_CONTRIBUTION_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "scenario_sha256",
        "repo",
        "zone_id",
        "site",
        "synthetic",
        "resources",
        "services",
        "dependencies",
        "gates",
        "generated_by",
    }
)
REQUIRED_RESOURCE_KEYS = frozenset(
    {"resource", "direction", "value", "status", "basis", "source_ref"}
)
REQUIRED_SERVICE_KEYS = frozenset(
    {"service_id", "direction", "counterpart_zone", "status", "description"}
)
REQUIRED_DEPENDENCY_KEYS = frozenset({"on_repo", "reason"})

EXTENSION_SERVICE_RE = re.compile(r"^x_[a-z0-9]+(?:_[a-z0-9]+)*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# Settlement bio/medical evidence streams mapped against tools/data/research-progress.json.
SETTLEMENT_BIOMEDICAL_STREAMS: tuple[dict[str, Any], ...] = (
    {
        "service_id": "tissue_model_research",
        "zone_id": "bio-lab",
        "source_repo": "bioprinting-workbench",
        "desk_card_ids": (),
        "staged_receipt_refs": (
            "studies/cross-portfolio-receipts-2026-11-29/bioprint-slab-custody-receipt.json",
            "studies/cross-portfolio-wave4-2026-11-29/bioprint-custody-chain.json",
        ),
        "notes": (
            "Inert bioprinting slab/custody receipts are verified in cross-portfolio "
            "snapshots but remain pending explicit curation into tools/data/research-progress.json."
        ),
    },
    {
        "service_id": "oxygen_transport_modeling",
        "zone_id": "bio-lab",
        "source_repo": "organoid-oxygen-lab",
        "desk_card_ids": (),
        "staged_receipt_refs": (
            "studies/cross-portfolio-receipts-2026-11-29/oxygen-mesh-sensitivity.json",
            "studies/cross-portfolio-receipts-2026-11-29/oxygen-phenotyping-size-sensitivity.json",
        ),
        "notes": (
            "Spherical oxygen-transport mesh and size-sensitivity receipts are verified "
            "in cross-portfolio snapshots but remain pending curation into tools/data/research-progress.json."
        ),
    },
    {
        "service_id": "organoid_phenotype_readout",
        "zone_id": "bio-lab",
        "source_repo": "organoid-phenotyping",
        "desk_card_ids": (),
        "staged_receipt_refs": (
            "studies/cross-portfolio-receipts-2026-11-29/organoid-phenotyping-size-handoff.json",
        ),
        "notes": (
            "Synthetic brightfield mask size-interval handoff is staged in cross-portfolio "
            "snapshots (distinct from the published cell-line insulin card organoid-measured-function) "
            "and remains pending explicit curation into tools/data/research-progress.json."
        ),
    },
    {
        "service_id": "crop_trait_evidence",
        "zone_id": "gene-editing-evidence",
        "source_repo": "base-editing-evidence",
        "desk_card_ids": (
            "plant-agriculture-boundary",
            "editing-independent-unit-coverage",
        ),
        "staged_receipt_refs": (
            "studies/plant-agriculture-boundary-2026-12-01/plant-agriculture-rollup.json",
            "studies/independent-unit-coverage-2026-11-29/domain-rollup.json",
        ),
        "notes": (
            "Indexed in Research Desk as descriptive source-inventory boundary cards; "
            "missing denominators remain null and no agronomic efficacy is claimed."
        ),
    },
    {
        "service_id": "ocular_pharmacology_evidence",
        "zone_id": "medical-research",
        "source_repo": "iris-color-without-contacts",
        "desk_card_ids": (),
        "staged_receipt_refs": (
            "studies/cross-portfolio-wave5-2026-11-30/iris-desk-receipt.json",
            "studies/cross-portfolio-wave4-2026-11-29/iris-scenario-coverage-audit.json",
        ),
        "notes": (
            "Non-clinical paired-washout and strata-audit receipts are verified in "
            "cross-portfolio snapshots but remain pending explicit curation into tools/data/research-progress.json."
        ),
    },
    {
        "service_id": "perfusion_life_support_modeling",
        "zone_id": "neonatal-support-research",
        "source_repo": "artificial-womb-models",
        "desk_card_ids": ("habitat-support-interface",),
        "staged_receipt_refs": (
            "studies/habitat-closed-loop-2026-11-28/womb-support-interface-summary.json",
            "studies/habitat-closed-loop-2026-11-28/womb-support-interface-receipt.json",
        ),
        "notes": (
            "Indexed in Research Desk as a dimensionless support-interface shape-validation "
            "model; no biological, gestational, or life-support claim is made."
        ),
    },
)

RELATED_HABITAT_DESK_CARD_IDS: tuple[str, ...] = (
    "habitat-atmosphere-audit",
    "habitat-thermal-rejection",
    "habitat-maintenance-spares",
    "habitat-water-collection",
    "habitat-shared-electricity",
    "habitat-multilevel-construction",
)


class SettlementContributionError(ValueError):
    """Raised when settlement inputs, catalog data, or outputs fail validation."""


def canonical_json_bytes(obj: Any) -> bytes:
    """Return canonical UTF-8 LF JSON bytes with sorted keys and 2-space indent."""
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return text.encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise SettlementContributionError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_constant(token: str) -> Any:
    raise SettlementContributionError(f"non-finite JSON constant not allowed: {token}")


def _check_safe_path(path: Path, *, allow_missing: bool) -> None:
    if path.is_symlink():
        raise SettlementContributionError(f"refusing symlink path: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise SettlementContributionError(f"refusing symlink parent: {parent}")
    if not allow_missing and not path.is_file():
        raise SettlementContributionError(f"expected regular file: {path}")


def load_strict_json(path: Path) -> tuple[Any, bytes]:
    _check_safe_path(path, allow_missing=False)
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SettlementContributionError(f"{path}: invalid UTF-8: {exc}") from exc
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as exc:
        raise SettlementContributionError(f"{path}: invalid JSON: {exc}") from exc
    return parsed, raw


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_valid_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )


def _format_decimal(value: Decimal) -> str:
    normalized = value.quantize(Decimal("0.000001")).normalize()
    if normalized == Decimal(0):
        return "0"
    return format(normalized, "f")


def _decimal_to_float(value: Decimal) -> float:
    return float(round(value, 6))


def load_scenario(path: Path = DEFAULT_SCENARIO_PATH) -> tuple[dict[str, Any], str]:
    obj, raw = load_strict_json(path)
    if not isinstance(obj, dict) or obj.get("schema") != SCENARIO_SCHEMA:
        raise SettlementContributionError(
            f"{path}: expected {SCENARIO_SCHEMA!r} JSON object"
        )
    if obj.get("synthetic") is not True:
        raise SettlementContributionError(f"{path}: scenario.synthetic must be true")
    horizon = obj.get("horizon_days")
    if not isinstance(horizon, int) or isinstance(horizon, bool) or horizon <= 0:
        raise SettlementContributionError(
            f"{path}: scenario.horizon_days must be a positive integer"
        )
    for key in ("scenario_id", "default_site"):
        if not _is_non_empty_str(obj.get(key)):
            raise SettlementContributionError(f"{path}: scenario.{key} must be non-empty")
    for key in ("resources", "sites", "zones", "services"):
        if not isinstance(obj.get(key), list) or not obj[key]:
            raise SettlementContributionError(
                f"{path}: scenario.{key} must be a non-empty list"
            )
    return obj, sha256_bytes(raw)


def _regular_repo_file_exists(repo_root: Path, rel_posix: str) -> bool:
    candidate = repo_root
    for part in Path(rel_posix).parts:
        candidate = candidate / part
        if candidate.is_symlink():
            return False
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return False
    return resolved.is_relative_to(repo_root.resolve()) and resolved.is_file()


def settlement_coverage_summary(
    repo_root: Path = ROOT,
    *,
    catalog_path: Path | None = None,
    scenario_id: str = EXPECTED_SCENARIO_ID,
) -> dict[str, Any]:
    """Inspect live Research Desk catalog states and map settlement bio/medical streams.

    Preserves the strict three-state distinction from ``research_progress.catalog``:
    byte verification, artifact availability, and scientific review (always
    unrecorded in the catalog / ``not_established_by_this_tool``).
    """
    repo_root = Path(repo_root)
    desk_catalog = progress.catalog(repo_root, catalog_path=catalog_path)
    cards = desk_catalog["updates"]
    by_id = {card["id"]: card for card in cards}

    available_entries = 0
    bytes_verified_entries = 0
    pin_mismatch_entries = 0
    unavailable_entries = 0
    declared_artifacts = 0
    matched_artifacts = 0
    unrecorded_review_entries = 0

    for card in cards:
        avail_state = card["availability"]["state"]
        byte_state = card["byte_verification"]["state"]
        integrity = card["artifact_integrity"]
        declared_artifacts += integrity["declared"]
        matched_artifacts += integrity["matched"]
        if avail_state == "available":
            available_entries += 1
        elif avail_state == "pin_mismatch":
            pin_mismatch_entries += 1
        else:
            unavailable_entries += 1
        if byte_state == "bytes_verified":
            bytes_verified_entries += 1
        if card.get("scientific_review") == "unrecorded_in_catalog":
            unrecorded_review_entries += 1

    stream_records: list[dict[str, Any]] = []
    indexed_verified_streams = 0
    indexed_needs_review_streams = 0
    pending_streams = 0

    for spec in SETTLEMENT_BIOMEDICAL_STREAMS:
        declared_ids = list(spec["desk_card_ids"])
        present_ids: list[str] = []
        missing_ids: list[str] = []
        available_ids: list[str] = []
        verified_ids: list[str] = []
        pin_mismatch_ids: list[str] = []
        unavailable_ids: list[str] = []

        for cid in declared_ids:
            card = by_id.get(cid)
            if card is None:
                missing_ids.append(cid)
                continue
            present_ids.append(cid)
            avail_state = card["availability"]["state"]
            if avail_state == "available":
                available_ids.append(cid)
            elif avail_state == "pin_mismatch":
                pin_mismatch_ids.append(cid)
            else:
                unavailable_ids.append(cid)
            if card["byte_verification"]["state"] == "bytes_verified":
                verified_ids.append(cid)

        if not declared_ids:
            desk_status = "pending"
            pending_streams += 1
        elif (
            not missing_ids
            and len(available_ids) == len(declared_ids)
            and len(verified_ids) == len(declared_ids)
        ):
            desk_status = "indexed_verified"
            indexed_verified_streams += 1
        else:
            desk_status = "indexed_needs_review"
            indexed_needs_review_streams += 1

        staged_refs = list(spec["staged_receipt_refs"])
        staged_present = [
            ref for ref in staged_refs if _regular_repo_file_exists(repo_root, ref)
        ]

        stream_records.append(
            {
                "available_card_ids": available_ids,
                "bytes_verified_card_ids": verified_ids,
                "desk_card_ids": declared_ids,
                "desk_status": desk_status,
                "missing_card_ids": missing_ids,
                "notes": spec["notes"],
                "pin_mismatch_card_ids": pin_mismatch_ids,
                "present_card_ids": present_ids,
                "scientific_review": "not_established_by_this_tool",
                "service_id": spec["service_id"],
                "source_repo": spec["source_repo"],
                "staged_receipt_refs": staged_refs,
                "staged_receipts_present_count": len(staged_present),
                "unavailable_card_ids": unavailable_ids,
                "zone_id": spec["zone_id"],
            }
        )

    habitat_present: list[str] = []
    habitat_available: list[str] = []
    habitat_verified: list[str] = []
    for cid in RELATED_HABITAT_DESK_CARD_IDS:
        card = by_id.get(cid)
        if card is None:
            continue
        habitat_present.append(cid)
        if card["availability"]["state"] == "available":
            habitat_available.append(cid)
        if card["byte_verification"]["state"] == "bytes_verified":
            habitat_verified.append(cid)

    return {
        "bg_gates_status": "BG-001..015 UNRESOLVED",
        "boundary": (
            "Settlement Desk coverage reports local catalog indexing, artifact availability, "
            "and SHA-256 byte verification only. An unavailable or pin-mismatched artifact "
            "is never counted as byte-verified, and scientific_review is always "
            "not_established_by_this_tool / unrecorded_in_catalog."
        ),
        "catalog_totals": {
            "available_entry_count": available_entries,
            "bytes_verified_entry_count": bytes_verified_entries,
            "declared_artifact_count": declared_artifacts,
            "entry_count": len(cards),
            "matched_artifact_count": matched_artifacts,
            "pin_mismatch_entry_count": pin_mismatch_entries,
            "scientific_review_unrecorded_count": unrecorded_review_entries,
            "unavailable_entry_count": unavailable_entries,
        },
        "confirmatory_claim_allowed": False,
        "related_habitat_desk_cards": {
            "available_card_ids": habitat_available,
            "bytes_verified_card_ids": habitat_verified,
            "declared_card_ids": list(RELATED_HABITAT_DESK_CARD_IDS),
            "present_card_ids": habitat_present,
        },
        "repo": REPO_NAME,
        "scenario_id": scenario_id,
        "schema": COVERAGE_SUMMARY_SCHEMA,
        "scientific_review": "not_established_by_this_tool",
        "stream_counts": {
            "indexed_needs_review_streams": indexed_needs_review_streams,
            "indexed_verified_streams": indexed_verified_streams,
            "pending_streams": pending_streams,
            "total_streams": len(stream_records),
        },
        "streams": stream_records,
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": ZONE_ID,
    }


def validate_contribution(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
) -> list[str]:
    """Validate a settlement-contribution/1 object against a loaded scenario."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["contribution root must be a JSON object"]

    keys = set(obj.keys())
    missing = sorted(REQUIRED_CONTRIBUTION_KEYS - keys)
    extra = sorted(keys - REQUIRED_CONTRIBUTION_KEYS)
    if missing:
        errors.append(f"missing required top-level keys: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys: {', '.join(extra)}")

    if obj.get("schema") != CONTRIBUTION_SCHEMA:
        errors.append(f"schema must be {CONTRIBUTION_SCHEMA!r}, got {obj.get('schema')!r}")
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(
            f"scenario_id must be {scenario['scenario_id']!r}, got {obj.get('scenario_id')!r}"
        )

    sha = obj.get("scenario_sha256")
    if not isinstance(sha, str) or not SHA256_RE.match(sha):
        errors.append("scenario_sha256 must be a 64-character lowercase hex string")
    elif sha != expected_scenario_sha256:
        errors.append(
            f"scenario_sha256 mismatch: expected {expected_scenario_sha256}, got {sha}"
        )

    if obj.get("synthetic") is not True:
        errors.append("synthetic must be boolean true")

    zone_map = {z["zone_id"]: set(z["repos"]) for z in scenario["zones"]}
    zone_id = obj.get("zone_id")
    repo = obj.get("repo")
    if not _is_non_empty_str(zone_id) or zone_id not in zone_map:
        errors.append(f"zone_id {zone_id!r} is not declared in scenario.zones")
    if not _is_non_empty_str(repo):
        errors.append("repo must be a non-empty string")
    elif zone_id in zone_map and repo not in zone_map[zone_id]:
        errors.append(f"repo {repo!r} is not listed under zone {zone_id!r}")

    site = obj.get("site")
    if site not in scenario["sites"]:
        errors.append(f"site {site!r} is not in scenario.sites")

    if not _is_non_empty_str(obj.get("generated_by")):
        errors.append("generated_by must be a non-empty string")

    canonical_resources = list(scenario["resources"])
    canonical_resource_set = set(canonical_resources)
    resources = obj.get("resources")
    seen_resources: set[str] = set()
    seen_res_dir: set[tuple[str, str]] = set()
    if not isinstance(resources, list):
        errors.append("resources must be a list")
    else:
        for idx, entry in enumerate(resources):
            prefix = f"resources[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            ekeys = set(entry.keys())
            if ekeys != REQUIRED_RESOURCE_KEYS:
                errors.append(
                    f"{prefix} must have exact keys {sorted(REQUIRED_RESOURCE_KEYS)}"
                )
            res = entry.get("resource")
            if res not in canonical_resource_set:
                errors.append(f"{prefix}.resource {res!r} is not in scenario.resources")
            else:
                seen_resources.add(res)
            direction = entry.get("direction")
            if direction not in VALID_DIRECTIONS:
                errors.append(f"{prefix}.direction must be 'demand' or 'supply'")
            elif res in canonical_resource_set:
                pair = (res, direction)
                if pair in seen_res_dir:
                    errors.append(f"{prefix} duplicates resource+direction {pair}")
                seen_res_dir.add(pair)
            status = entry.get("status")
            value = entry.get("value")
            if status not in VALID_RESOURCE_STATUSES:
                errors.append(
                    f"{prefix}.status must be one of {sorted(VALID_RESOURCE_STATUSES)}"
                )
            elif status == "not_assessed":
                if value is not None:
                    errors.append(f"{prefix}.value must be null when status is 'not_assessed'")
            else:
                if value is None or not _is_valid_number(value):
                    errors.append(
                        f"{prefix}.value must be a finite non-negative number for status {status!r}"
                    )
            if not _is_non_empty_str(entry.get("basis")):
                errors.append(f"{prefix}.basis must be a non-empty string")
            if not _is_non_empty_str(entry.get("source_ref")):
                errors.append(f"{prefix}.source_ref must be a non-empty string")
        missing_res = [r for r in canonical_resources if r not in seen_resources]
        if missing_res:
            errors.append(f"resources missing canonical entries: {', '.join(missing_res)}")

    canonical_service_ids = {s["service_id"] for s in scenario["services"]}
    services = obj.get("services")
    seen_svc: set[tuple[str, str, str | None]] = set()
    if not isinstance(services, list):
        errors.append("services must be a list")
    else:
        for idx, entry in enumerate(services):
            prefix = f"services[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if set(entry.keys()) != REQUIRED_SERVICE_KEYS:
                errors.append(
                    f"{prefix} must have exact keys {sorted(REQUIRED_SERVICE_KEYS)}"
                )
            sid = entry.get("service_id")
            if not isinstance(sid, str) or (
                sid not in canonical_service_ids and not EXTENSION_SERVICE_RE.match(sid)
            ):
                errors.append(f"{prefix}.service_id {sid!r} is not valid")
            direction = entry.get("direction")
            if direction not in VALID_SERVICE_DIRECTIONS:
                errors.append(f"{prefix}.direction must be 'provides' or 'needs'")
            czone = entry.get("counterpart_zone")
            if czone is not None and czone not in zone_map:
                errors.append(f"{prefix}.counterpart_zone {czone!r} is not valid")
            status = entry.get("status")
            if status not in VALID_SERVICE_STATUSES:
                errors.append(f"{prefix}.status {status!r} is not valid")
            if not _is_non_empty_str(entry.get("description")):
                errors.append(f"{prefix}.description must be a non-empty string")
            if isinstance(sid, str) and isinstance(direction, str) and (
                czone is None or isinstance(czone, str)
            ):
                key = (sid, direction, czone)
                if key in seen_svc:
                    errors.append(f"{prefix} duplicates service entry {key}")
                seen_svc.add(key)

    dependencies = obj.get("dependencies")
    seen_deps: set[tuple[str, str]] = set()
    if not isinstance(dependencies, list):
        errors.append("dependencies must be a list")
    else:
        for idx, entry in enumerate(dependencies):
            prefix = f"dependencies[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if set(entry.keys()) != REQUIRED_DEPENDENCY_KEYS:
                errors.append(
                    f"{prefix} must have exact keys {sorted(REQUIRED_DEPENDENCY_KEYS)}"
                )
            on_repo = entry.get("on_repo")
            reason = entry.get("reason")
            if not _is_non_empty_str(on_repo) or not _is_non_empty_str(reason):
                errors.append(f"{prefix} requires non-empty on_repo and reason")
            else:
                pair = (on_repo, reason)
                if pair in seen_deps:
                    errors.append(f"{prefix} duplicates dependency {pair}")
                seen_deps.add(pair)

    gates = obj.get("gates")
    if not isinstance(gates, list) or not all(_is_non_empty_str(g) for g in gates):
        errors.append("gates must be a list of non-empty strings")
    elif len(set(gates)) != len(gates):
        errors.append("gates must not contain duplicates")

    return errors


def _stream_status_phrase(stream: dict[str, Any]) -> str:
    status = stream["desk_status"]
    if status == "indexed_verified":
        cards_str = ", ".join(stream["desk_card_ids"])
        return (
            f"currently indexed and bytes_verified in Research Desk "
            f"({cards_str}; scientific_review unrecorded)"
        )
    if status == "indexed_needs_review":
        return (
            "mapped to Research Desk cards that currently require pin/availability "
            "reconciliation before serving"
        )
    return (
        "staged in cross-portfolio receipts and currently pending explicit curation "
        "into tools/data/research-progress.json"
    )


def build_contribution(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    *,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and validate regen-workbench's settlement-contribution/1 object."""
    scenario, scenario_sha = load_scenario(scenario_path)
    coverage = settlement_coverage_summary(
        repo_root=repo_root,
        catalog_path=catalog_path,
        scenario_id=scenario["scenario_id"],
    )
    totals = coverage["catalog_totals"]
    stream_counts = coverage["stream_counts"]
    streams_by_id = {s["service_id"]: s for s in coverage["streams"]}

    horizon_days = Decimal(scenario["horizon_days"])
    entry_count = Decimal(totals["entry_count"])
    declared_artifacts = Decimal(totals["declared_artifact_count"])

    card_cycle_hours = entry_count * CREW_HOURS_PER_CARD_PER_CYCLE
    artifact_cycle_hours = declared_artifacts * CREW_HOURS_PER_ARTIFACT_PER_CYCLE
    total_cycle_hours = card_cycle_hours + artifact_cycle_hours
    crew_hours_per_day = total_cycle_hours / horizon_days

    active_workstation_kwh = crew_hours_per_day * WORKSTATION_ACTIVE_KW
    idle_service_kwh = DESK_SERVICE_IDLE_KW * HOURS_PER_DAY
    electricity_kwh_per_day = active_workstation_kwh + idle_service_kwh

    crew_val = _decimal_to_float(crew_hours_per_day)
    elec_val = _decimal_to_float(electricity_kwh_per_day)

    pending_service_ids = [
        s["service_id"] for s in coverage["streams"] if s["desk_status"] == "pending"
    ]
    needs_review_service_ids = [
        s["service_id"]
        for s in coverage["streams"]
        if s["desk_status"] == "indexed_needs_review"
    ]

    gates = [
        "Owner review and approval of synthetic settlement-001 Research Desk workload assumptions and coverage mapping pending.",
        "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
        "Sustainability remains not_assessed across all modeled settlement sites and Research Desk artifacts.",
        "Research Desk byte verification and artifact availability do not establish scientific_review (always unrecorded_in_catalog / not_established_by_this_tool) or confirmatory claims.",
        "No clinical, therapeutic, regenerative, anti-aging, agronomic, biological, or physical actuation readiness is claimed; synthetic/illustrative personal hobby and learning prototype only.",
    ]
    if pending_service_ids:
        gates.append(
            "Settlement bio/medical evidence streams pending explicit human-reviewed curation "
            f"into tools/data/research-progress.json: {', '.join(pending_service_ids)}."
        )
    if needs_review_service_ids:
        gates.append(
            "Indexed settlement bio/medical evidence streams requiring artifact pin or "
            f"availability reconciliation: {', '.join(needs_review_service_ids)}."
        )

    contribution = {
        "schema": CONTRIBUTION_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "site": scenario["default_site"],
        "synthetic": True,
        "resources": [
            {
                "resource": "electricity_kwh_per_day",
                "direction": "demand",
                "value": elec_val,
                "status": "declared_assumption",
                "basis": (
                    "Declared synthetic CPU-only workstation and local Research Desk service "
                    f"load parameterized by live catalog review workload "
                    f"({_format_decimal(crew_hours_per_day)} crew-hours/day * "
                    f"{_format_decimal(WORKSTATION_ACTIVE_KW)} kW active workstation = "
                    f"{_format_decimal(active_workstation_kwh)} kWh/day) plus continuous "
                    f"lightweight local Desk server baseline "
                    f"({_format_decimal(DESK_SERVICE_IDLE_KW)} kW * 24 h/day = "
                    f"{_format_decimal(idle_service_kwh)} kWh/day) = "
                    f"{_format_decimal(electricity_kwh_per_day)} kWh/day; excludes GPU folding."
                ),
                "source_ref": "tools/data/research-progress.json",
            },
            {
                "resource": "water_l_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench is a software Research Desk and Docker/MCP sidecar; "
                    "it models no wet-lab or domestic water consumption and does not impute water demand."
                ),
                "source_ref": "AGENTS.md",
            },
            {
                "resource": "floor_area_m2",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench does not model physical workstation or lab floor area; "
                    "habitat space allocation belongs to life-support and construction-yard models and is not imputed."
                ),
                "source_ref": "AGENTS.md",
            },
            {
                "resource": "crew_hours_per_day",
                "direction": "demand",
                "value": crew_val,
                "status": "declared_assumption",
                "basis": (
                    "Declared synthetic Research Desk curation and verification workload "
                    f"parameterized by the live catalog ({totals['entry_count']} curated entries, "
                    f"{totals['declared_artifact_count']} pinned artifacts; "
                    f"{totals['available_entry_count']}/{totals['entry_count']} available and "
                    f"{totals['bytes_verified_entry_count']}/{totals['entry_count']} bytes_verified, "
                    f"scientific_review unrecorded) over the {scenario['horizon_days']}-day "
                    f"settlement-001 review cycle: ({totals['entry_count']} cards * "
                    f"{_format_decimal(CREW_HOURS_PER_CARD_PER_CYCLE)} h/card + "
                    f"{totals['declared_artifact_count']} artifacts * "
                    f"{_format_decimal(CREW_HOURS_PER_ARTIFACT_PER_CYCLE)} h/artifact) / "
                    f"{scenario['horizon_days']} days = "
                    f"({_format_decimal(card_cycle_hours)} + {_format_decimal(artifact_cycle_hours)}) / "
                    f"{scenario['horizon_days']} = {_format_decimal(crew_hours_per_day)} crew-hours/day."
                ),
                "source_ref": "tools/data/research-progress.json",
            },
            {
                "resource": "robot_hours_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench excludes wet-lab robots and physical actuation "
                    "(see README.md and inert cross-portfolio custody receipts); "
                    "robot labor hours are not assessed or imputed."
                ),
                "source_ref": "README.md",
            },
            {
                "resource": "drone_flight_minutes_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench verifies aerial audit receipts read-only and does not "
                    "schedule or model drone flight minutes; aerial operations belong to drone-ops."
                ),
                "source_ref": "studies/cross-portfolio-wave4-2026-11-29/SUMMARY.md",
            },
            {
                "resource": "oxygen_kg_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench curates synthetic habitat atmosphere audits read-only "
                    "and does not model zone-specific metabolic or wet-lab oxygen demand; not imputed."
                ),
                "source_ref": "studies/habitat-occupancy-2026-11-27/atmosphere-30-cycles.json",
            },
            {
                "resource": "consumables_kg_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench tracks software artifacts and SHA-256 provenance pins only, "
                    "without physical reagents, labware, or consumable masses; not imputed."
                ),
                "source_ref": "AGENTS.md",
            },
            {
                "resource": "food_kcal_per_day",
                "direction": "demand",
                "value": None,
                "status": "not_assessed",
                "basis": (
                    "regen-workbench models no crew dietary calories or agricultural yield; "
                    "food production and caloric demand are outside Research Desk scope and not imputed."
                ),
                "source_ref": "studies/plant-agriculture-boundary-2026-12-01/plant-agriculture-rollup.json",
            },
        ],
        "services": [
            {
                "service_id": "evidence_desk",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "derived",
                "description": (
                    "Cross-study reproducible Research Desk catalog "
                    f"({totals['available_entry_count']}/{totals['entry_count']} available and "
                    f"{totals['bytes_verified_entry_count']}/{totals['entry_count']} bytes_verified "
                    f"cards, {totals['matched_artifact_count']}/{totals['declared_artifact_count']} "
                    "pinned artifacts; scientific_review unrecorded), offline SHA-256 receipt and "
                    "dossier verification, and settlement bio/medical evidence-stream coverage tracking "
                    f"({stream_counts['indexed_verified_streams']}/{stream_counts['total_streams']} "
                    f"indexed and verified, {stream_counts['pending_streams']} pending Desk curation)."
                ),
            },
            {
                "service_id": "tissue_model_research",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned inert bioprinting slab/custody receipts and vascular-supply "
                    "boundary artifacts from bioprinting-workbench for Desk review; "
                    f"{_stream_status_phrase(streams_by_id['tissue_model_research'])}."
                ),
            },
            {
                "service_id": "oxygen_transport_modeling",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned spherical mesh-convergence and size-sensitivity oxygen-transport "
                    "receipts from organoid-oxygen-lab for Desk review; "
                    f"{_stream_status_phrase(streams_by_id['oxygen_transport_modeling'])}."
                ),
            },
            {
                "service_id": "organoid_phenotype_readout",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned morphological size-interval handoff and phenotyping boundary "
                    "artifacts from organoid-phenotyping for Desk review; "
                    f"{_stream_status_phrase(streams_by_id['organoid_phenotype_readout'])}."
                ),
            },
            {
                "service_id": "crop_trait_evidence",
                "direction": "needs",
                "counterpart_zone": "gene-editing-evidence",
                "status": "evidence_only",
                "description": (
                    "Requires pinned plant/crop base-editing denominator rollups and correction "
                    "links from base-editing-evidence; "
                    f"{_stream_status_phrase(streams_by_id['crop_trait_evidence'])}."
                ),
            },
            {
                "service_id": "ocular_pharmacology_evidence",
                "direction": "needs",
                "counterpart_zone": "medical-research",
                "status": "evidence_only",
                "description": (
                    "Requires pinned non-clinical ocular pharmacology and paired-washout audit "
                    "receipts from iris-color-without-contacts; "
                    f"{_stream_status_phrase(streams_by_id['ocular_pharmacology_evidence'])}."
                ),
            },
            {
                "service_id": "perfusion_life_support_modeling",
                "direction": "needs",
                "counterpart_zone": "neonatal-support-research",
                "status": "evidence_only",
                "description": (
                    "Requires pinned dimensionless support-interface consumer summaries and receipts "
                    "from artificial-womb-models; "
                    f"{_stream_status_phrase(streams_by_id['perfusion_life_support_modeling'])}."
                ),
            },
            {
                "service_id": "power_and_water_utilities",
                "direction": "needs",
                "counterpart_zone": "life-support",
                "status": "declared_assumption",
                "description": (
                    "Requires continuous shared-bus electrical supply for the CPU-only local "
                    f"Research Desk host and review workstation ({_format_decimal(electricity_kwh_per_day)} "
                    "kWh/day declared assumption; water demand not assessed)."
                ),
            },
        ],
        "dependencies": [
            {
                "on_repo": "habitat-resource-sandbox",
                "reason": (
                    "Canonical settlement-001 scenario contract, shared-bus electrical supply context, "
                    "and curated synthetic habitat life-support Desk cards."
                ),
            },
            {
                "on_repo": "bioprinting-workbench",
                "reason": (
                    "Pinned inert bioprinting custody receipts, custody chains, and research-exchange "
                    "boundary artifacts verified by tools/bioprint_exchange.py and tools/cross_project_receipts.py."
                ),
            },
            {
                "on_repo": "organoid-oxygen-lab",
                "reason": (
                    "Pinned spherical oxygen-transport mesh-convergence and phenotyping size-sensitivity "
                    "receipts verified by tools/cross_project_receipts.py."
                ),
            },
            {
                "on_repo": "organoid-phenotyping",
                "reason": (
                    "Pinned synthetic organoid size-interval handoff and annotation import workflows "
                    "(tools/import_organoid_phenotyping.py)."
                ),
            },
            {
                "on_repo": "base-editing-evidence",
                "reason": (
                    "Pinned denominator-coverage domain rollup (editing-independent-unit-coverage) and "
                    "plant-agriculture boundary rollup (plant-agriculture-boundary)."
                ),
            },
            {
                "on_repo": "iris-color-without-contacts",
                "reason": (
                    "Pinned non-clinical paired-washout desk receipts and within-scenario coverage audits "
                    "verified by tools/cross_project_receipts.py."
                ),
            },
            {
                "on_repo": "artificial-womb-models",
                "reason": (
                    "Pinned dimensionless support-interface consumer summary and receipt curated in "
                    "Research Desk card habitat-support-interface."
                ),
            },
        ],
        "gates": gates,
        "generated_by": generated_by,
    }

    errors = validate_contribution(contribution, scenario, scenario_sha)
    if errors:
        raise SettlementContributionError(
            "built regen-workbench contribution failed validation: " + "; ".join(errors)
        )
    return contribution


def _cmd_emit(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None
    try:
        contribution = build_contribution(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
            generated_by=args.generated_by,
        )
        payload = canonical_json_bytes(contribution)
        if args.out:
            out_path = Path(args.out)
            _check_safe_path(out_path, allow_missing=True)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, sha256={sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_coverage(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None
    try:
        summary = settlement_coverage_summary(
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        payload = canonical_json_bytes(summary)
        if args.out:
            out_path = Path(args.out)
            _check_safe_path(out_path, allow_missing=True)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, sha256={sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.file)
    try:
        scenario, scenario_sha = load_scenario(scenario_path)
        obj, _ = load_strict_json(contrib_path)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors = validate_contribution(obj, scenario, scenario_sha)
    if errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(f"OK: {contrib_path} (repo={obj['repo']}, zone={obj['zone_id']}, site={obj['site']})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Emit and validate regen-workbench settlement-001 contributions and "
            "inspect Research Desk bio/medical settlement evidence coverage."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit",
        help="Emit regen-workbench settlement-contribution/1 JSON from the live Research Desk catalog.",
    )
    p_emit.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/1 JSON file.",
    )
    p_emit.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root containing tools/data/research-progress.json and studies/.",
    )
    p_emit.add_argument(
        "--catalog",
        default=None,
        help="Optional override path to research-progress.json.",
    )
    p_emit.add_argument(
        "--generated-by",
        default=DEFAULT_GENERATED_BY,
        help="Command string recorded in contribution.generated_by.",
    )
    p_emit.add_argument(
        "--out",
        default=None,
        help="Output path for canonical contribution JSON (omit for stdout).",
    )
    p_emit.set_defaults(func=_cmd_emit)

    p_cov = sub.add_parser(
        "coverage",
        help="Print deterministic Research Desk settlement bio/medical evidence-stream coverage JSON.",
    )
    p_cov.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root containing tools/data/research-progress.json and studies/.",
    )
    p_cov.add_argument(
        "--catalog",
        default=None,
        help="Optional override path to research-progress.json.",
    )
    p_cov.add_argument(
        "--out",
        default=None,
        help="Optional output path for canonical coverage JSON (omit for stdout).",
    )
    p_cov.set_defaults(func=_cmd_coverage)

    p_val = sub.add_parser(
        "validate",
        help="Validate a settlement-contribution/1 JSON file against the vendored scenario.",
    )
    p_val.add_argument("file", help="Path to contribution JSON file.")
    p_val.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/1 JSON file.",
    )
    p_val.set_defaults(func=_cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
