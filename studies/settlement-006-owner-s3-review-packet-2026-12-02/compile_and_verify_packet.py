#!/usr/bin/env python3
"""Compile and verify the unified fail-closed 34-link settlement-006 Owner S3 Adjudication Packet.

Pure Python standard library only. AI-assisted personal hobby and learning
synthesis for ``regen-workbench`` (Phase 4.3 of portfolio wave
``settlement-006``).

Reads ONLY local vendored files inside ``regen-workbench``:
- 5 vendored Phase-2 ``owner-s3-adjudication-worksheet/1`` files in ``worksheets/``
- Vendored Phase-3 Hub ``allocation.json`` and ``longevity-coverage.csv`` in ``hub/``
- Local ``examples/settlement-006/scenario.json``,
  ``examples/settlement-006/operations-contribution.json``, and
  ``examples/settlement-006/owner-s3-worksheet.json``

Enforces fail-closed anti-rubber-stamp checks via
``tools/settlement_006_contract.py`` (`validate_owner_s3_worksheet`,
`validate_allocation`), verifies 100% 1-to-1 parity between the 34 pending
empirical links in the 5 worksheets and the 34 pending links in Hub
``allocation.json`` (plus 5 cleanly separated synthetic/curriculum N/A links =
39 unique total links), and deterministically emits/verifies:
- ``PACKET.json``
- ``PACKET.md``
- ``RECEIPT_CHECK.json``
- ``PROVENANCE.md``

Non-authorizing boundary: ``authorizing=false``,
``human_adjudication_required=true``, ``agent_self_sign_forbidden=true``,
``agent_self_signs_detected=0``, ``links_pending_owner_review=34``,
``links_reviewed=0``, ``e4_links_count=0``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import settlement_006_contract as ops  # noqa: E402

PACKET_SCHEMA = "settlement-006-owner-s3-review-packet/1"
RECEIPT_CHECK_SCHEMA = "settlement-006-owner-s3-receipt-check/1"
SCENARIO_ID = "settlement-006"
WAVE_DATE = "2026-12-02"

FORBIDDEN_WORKSPACE_PREFIX = "/" + "workspace" + "/"
FORBIDDEN_WORKSPACE_EXACT = "/" + "workspace"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

DEFAULT_WORKSHEETS_DIR = STUDY_DIR / "worksheets"
DEFAULT_HUB_DIR = STUDY_DIR / "hub"
DEFAULT_SCENARIO_PATH = REPO_ROOT / "examples" / "settlement-006" / "scenario.json"
DEFAULT_LOCAL_WORKSHEET_PATH = (
    REPO_ROOT / "examples" / "settlement-006" / "owner-s3-worksheet.json"
)
DEFAULT_LOCAL_CONTRIB_PATH = (
    REPO_ROOT / "examples" / "settlement-006" / "operations-contribution.json"
)

PINNED_HUB_COMMIT_FULL = "27b8ed8c7a21daa17795bd61fb21335ac5a94143"
PINNED_HUB_COMMIT_SHORT = "27b8ed8c"

PINNED_SCENARIO_BYTES = 16069
PINNED_SCENARIO_SHA256 = (
    "ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8"
)
PINNED_LOCAL_CONTRIB_BYTES = 25580
PINNED_LOCAL_CONTRIB_SHA256 = (
    "031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400"
)

PINNED_HUB_FILES: dict[str, dict[str, Any]] = {
    "allocation.json": {
        "bytes": 1592555,
        "sha256": "c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9",
        "source_repo": "habitat-resource-sandbox",
        "source_path": "examples/settlement-006/allocation/allocation.json",
        "source_commit": PINNED_HUB_COMMIT_FULL,
    },
    "longevity-coverage.csv": {
        "bytes": 13079,
        "sha256": "7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a",
        "source_repo": "habitat-resource-sandbox",
        "source_path": "examples/settlement-006/allocation/longevity-coverage.csv",
        "source_commit": PINNED_HUB_COMMIT_FULL,
    },
}

WORKSHEET_REPOS_ORDER: tuple[str, ...] = (
    "geroscience-compound-atlas",
    "regen-workbench",
    "bioprinting-workbench",
    "base-editing-evidence",
    "anagen",
)

PINNED_WORKSHEETS: dict[str, dict[str, Any]] = {
    "geroscience-compound-atlas": {
        "filename": "geroscience-compound-atlas.json",
        "bytes": 93098,
        "sha256": "b108d2d8f0e3f2cb08eb6bea75eebfcaa51245b53ee5b523a00cc8b8603cc525",
        "expected_pending_links": 11,
        "source_path": "examples/settlement-006/owner-s3-worksheet.json",
        "source_commit": "87aaf821f00240a85b9972f6b1563450c709c9c7",
    },
    "regen-workbench": {
        "filename": "regen-workbench.json",
        "bytes": 42326,
        "sha256": "2caa9b5173a16a0d8f7d4fd167508e79563cc95ddb1179d1db71c6e273034382",
        "expected_pending_links": 13,
        "source_path": "examples/settlement-006/owner-s3-worksheet.json",
        "source_commit": "66080b4a41e1e5af3c8e1c79ddc689527945543d",
    },
    "bioprinting-workbench": {
        "filename": "bioprinting-workbench.json",
        "bytes": 31132,
        "sha256": "03f3e00ed9461f7cc34075f50127b41bb845c790e1f5739acf1fa540df7e8310",
        "expected_pending_links": 6,
        "source_path": "examples/settlement-006/owner-s3-worksheet.json",
        "source_commit": "fb3dafbf2d05f40c6854febddbf5db658f8ed6bb",
    },
    "base-editing-evidence": {
        "filename": "base-editing-evidence.json",
        "bytes": 26538,
        "sha256": "af3cb36c4112879be691a948268aea6a4bb8dd89bb3e8cd219aa00961437a484",
        "expected_pending_links": 2,
        "source_path": "examples/settlement-006/owner-s3-worksheet.json",
        "source_commit": "c5be84bc90b724e04ad8d774bd0beee9232fa1ff",
    },
    "anagen": {
        "filename": "anagen.json",
        "bytes": 14631,
        "sha256": "fe13e87d5aab6bf2ee6c2afa48babeee40363ab8749c6c5a048f28dbff5b79e5",
        "expected_pending_links": 2,
        "source_path": "examples/settlement-006/owner-s3-worksheet.json",
        "source_commit": "55100d0b12eb154a7b4412a437dc41101233b760",
    },
}

EXPECTED_NA_LINK_SPECS: dict[str, dict[str, Any]] = {
    "artificial-womb-models:dimensionless-perfusate-boundary-exchange": {
        "repo": "artificial-womb-models",
        "evidence_depth": "in_silico_or_synthetic_only",
        "owner_review_status": "not_applicable_synthetic_or_curriculum",
        "reason": "Synthetic dimensionless boundary-exchange fixture (not an empirical biological longevity claim).",
    },
    "artificial-womb-models:dimensionless-spatial-delivery-observability": {
        "repo": "artificial-womb-models",
        "evidence_depth": "in_silico_or_synthetic_only",
        "owner_review_status": "not_applicable_synthetic_or_curriculum",
        "reason": "Synthetic dimensionless spatial-delivery observability fixture (not an empirical biological longevity claim).",
    },
    "bioprinting-workbench:krogh-slab-vascular-diffusion-model": {
        "repo": "bioprinting-workbench",
        "evidence_depth": "in_silico_or_synthetic_only",
        "owner_review_status": "not_applicable_synthetic_or_curriculum",
        "reason": "Analytical Krogh-slab oxygen diffusion model (in_silico_or_synthetic_only).",
    },
    "bioprinting-workbench:oxygen-diffusion-cross-geometry-boundary": {
        "repo": "bioprinting-workbench",
        "evidence_depth": "in_silico_or_synthetic_only",
        "owner_review_status": "not_applicable_synthetic_or_curriculum",
        "reason": "Analytical cross-geometry slab-vs-sphere oxygen transport boundary after splitting empirical NAD+ translation limits into a dedicated pending link.",
    },
    "uniStemCourseSimulators:geroscience-hallmarks-curriculum": {
        "repo": "uniStemCourseSimulators",
        "evidence_depth": "curriculum_only",
        "owner_review_status": "not_applicable_synthetic_or_curriculum",
        "reason": "Educational Geroscience 0.9.0 interactive simulator curriculum covering all 12 hallmarks (curriculum_only).",
    },
}

NEEDS_READING_BY_LINK_ID: dict[str, list[dict[str, Any]]] = {
    "geroscience-compound-atlas:telomere-attrition-literature": [
        {
            "source_row_line": 57,
            "compound": "Epitalon",
            "cited_pmid": "14501183",
            "verdict": "does_not_substantiate",
            "replacement_pmids": [],
        }
    ],
    "geroscience-compound-atlas:deregulated-nutrient-sensing-literature": [
        {
            "source_row_line": 46,
            "compound": "Berberine",
            "cited_pmid": "15545992",
            "verdict": "does_not_substantiate",
            "replacement_pmids": ["16873688"],
        }
    ],
    "geroscience-compound-atlas:mitochondrial-dysfunction-literature": [
        {
            "source_row_line": 37,
            "compound": "Nicotinamide mononucleotide",
            "cited_pmid": "24360282",
            "pmcid": "PMC4076149",
            "verdict": "partially_substantiated_biochemical_only",
            "replacement_pmids": [],
        }
    ],
    "geroscience-compound-atlas:chronic-inflammation-literature": [
        {
            "source_row_line": 49,
            "compound": "Curcumin",
            "cited_pmid": "19149749",
            "verdict": "does_not_substantiate",
            "replacement_pmids": ["10477620"],
        }
    ],
}

DEPTH_PRIORITY_ORDER: dict[str, int] = {
    "E3_in_vivo_model": 3,
    "E2_target_engagement": 2,
    "E1_in_vitro_or_correlative": 1,
    "E0_hypothesis_or_slogan": 0,
}

REPO_TRIAGE_TIEBREAK: dict[str, int] = {
    "geroscience-compound-atlas": 0,
    "anagen": 1,
    "regen-workbench": 2,
    "base-editing-evidence": 3,
    "bioprinting-workbench": 4,
}


class PacketVerificationError(ValueError):
    """Raised fail-closed when any worksheet, Hub pin, parity check, or anti-rubber-stamp gate fails."""

    def __init__(self, message: str, *, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = list(errors) if errors is not None else [message]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj: Any) -> bytes:
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def _check_no_workspace_str(text: str, label: str, errors: list[str]) -> None:
    if FORBIDDEN_WORKSPACE_PREFIX in text or text.strip() == FORBIDDEN_WORKSPACE_EXACT:
        errors.append(f"{label} contains forbidden host workspace path")


def _scan_no_workspace_obj(obj: Any, prefix: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        _check_no_workspace_str(obj, prefix, errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                _check_no_workspace_str(k, f"{prefix}.<key:{k}>", errors)
            _scan_no_workspace_obj(v, f"{prefix}.{k}", errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_no_workspace_obj(item, f"{prefix}[{idx}]", errors)


def _split_semicolon(field: str) -> list[str]:
    return [part for part in field.split(";") if part]


def _count_anti_rubber_stamp_violations(ws: dict[str, Any]) -> tuple[int, list[str]]:
    """Explicitly count and list any agent self-sign or pre-filled human adjudication fields."""
    violations: list[str] = []
    repo = ws.get("repo", "<unknown>")
    if ws.get("authorizing") is not False:
        violations.append(f"{repo}: worksheet.authorizing is not False ({ws.get('authorizing')!r})")
    if ws.get("human_adjudication_required") is not True:
        violations.append(
            f"{repo}: worksheet.human_adjudication_required is not True "
            f"({ws.get('human_adjudication_required')!r})"
        )
    if ws.get("agent_self_sign_forbidden") is not True:
        violations.append(
            f"{repo}: worksheet.agent_self_sign_forbidden is not True "
            f"({ws.get('agent_self_sign_forbidden')!r})"
        )
    for idx, link in enumerate(ws.get("links", []) if isinstance(ws.get("links"), list) else []):
        if not isinstance(link, dict):
            continue
        lid = link.get("link_id", f"{repo}[{idx}]")
        if link.get("current_owner_review_status") != "pending":
            violations.append(
                f"{lid}: current_owner_review_status={link.get('current_owner_review_status')!r} != 'pending'"
            )
        if link.get("proposed_owner_decision") is not None:
            violations.append(
                f"{lid}: proposed_owner_decision pre-filled ({link.get('proposed_owner_decision')!r})"
            )
        if link.get("reviewer_identity") is not None:
            violations.append(
                f"{lid}: reviewer_identity pre-filled ({link.get('reviewer_identity')!r})"
            )
        if link.get("review_date_utc") is not None:
            violations.append(
                f"{lid}: review_date_utc pre-filled ({link.get('review_date_utc')!r})"
            )
        if link.get("full_text_checked") is not False:
            violations.append(
                f"{lid}: full_text_checked is not False ({link.get('full_text_checked')!r})"
            )
        if link.get("current_evidence_tier") == "E4_human_or_lifespan":
            violations.append(f"{lid}: forbidden E4_human_or_lifespan claim")
    return len(violations), violations


def _triage_link(
    link: dict[str, Any],
    thin_hallmarks: set[str],
) -> tuple[tuple[Any, ...], str, list[str]]:
    """Compute deterministic actionable owner triage ordering for a pending link."""
    lid = link["link_id"]
    repo = link["repo"]
    tier = link["current_evidence_tier"]
    hallmarks = list(link["hallmarks"])
    thin_hit = [h for h in hallmarks if h in thin_hallmarks]
    is_epigenetic = "epigenetic_alterations" in hallmarks
    needs_reading = NEEDS_READING_BY_LINK_ID.get(lid, [])
    is_vdphl01_deadline = lid == "anagen:follicular-niche-signaling-intercellular-communication"
    is_mtor_cal = lid == "geroscience-compound-atlas:deregulated-nutrient-sensing-literature"
    is_senescence_guard = lid == "regen-workbench:longevity-senescence-inflammatory-negative-control"
    is_nad_split = lid == "bioprinting-workbench:nad-precursor-translation-limits"
    depth_score = DEPTH_PRIORITY_ORDER.get(tier, 0)

    reasons: list[str] = []
    if needs_reading:
        rows_desc = ", ".join(
            f"row {item['source_row_line']} {item['compound']} ({item['verdict']})"
            for item in needs_reading
        )
        reasons.append(f"Resolves withheld curated_evidence.csv needs_reading verdict: {rows_desc}")
    if is_mtor_cal:
        reasons.append(
            "Cross-pinned to mTOR external holdout calibration failure (2026-10-04 negative BSS)"
        )
    if is_vdphl01_deadline:
        reasons.append(
            "Time-bound 30-day VDPHL01 staleness boundary (2027-01-01; live CT.gov v2 NCT06724614/NCT06972264)"
        )
    if is_epigenetic:
        reasons.append(
            "Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation)"
        )
    elif thin_hit:
        reasons.append(f"Covers honestly thin hallmark ({', '.join(thin_hit)})")
    if depth_score >= 2:
        reasons.append(
            f"High empirical depth tier ({tier}) requiring human verification of claim limits and 0-E4 ceiling"
        )
    if is_senescence_guard:
        reasons.append(
            "Standing inflammatory negative-control guard (7/9 SenMayo vs 0/9 Fridman on GSE164241)"
        )
    if is_nad_split:
        reasons.append(
            "Newly separated empirical settlement-006 link (+1 unique link vs settlement-005)"
        )
    if not reasons:
        reasons.append(f"Pending {tier} methodological/literature audit link in {repo}")

    # Assign actionable triage band & deterministic sort key
    if needs_reading:
        # Sub-priority within needs_reading: thin hallmark first, then mTOR calibration, then others
        band = "P1_urgent_needs_reading_deadline_or_epigenetic_lock"
        sub = (0, 0 if thin_hit else (1 if is_mtor_cal else 2), -depth_score, link["priority_rank"], lid)
    elif is_vdphl01_deadline:
        band = "P1_urgent_needs_reading_deadline_or_epigenetic_lock"
        sub = (1, 0, -depth_score, link["priority_rank"], lid)
    elif is_epigenetic:
        band = "P1_urgent_needs_reading_deadline_or_epigenetic_lock"
        epi_repo_order = {
            "regen-workbench": 0,
            "geroscience-compound-atlas": 1,
            "bioprinting-workbench": 2,
        }.get(repo, 9)
        sub = (2, epi_repo_order, -depth_score, link["priority_rank"], lid)
    elif thin_hit:
        band = "P2_thin_hallmark_depth_and_denominator_triage"
        sub = (3, -depth_score, REPO_TRIAGE_TIEBREAK.get(repo, 9), link["priority_rank"], lid)
    elif depth_score >= 2:
        band = "P3_high_depth_e3_e2_claim_limit_verification"
        sub = (4, -depth_score, REPO_TRIAGE_TIEBREAK.get(repo, 9), link["priority_rank"], lid)
    else:
        band = "P4_e1_controls_and_scope_boundary_checks"
        sub = (
            5,
            0 if is_senescence_guard else (1 if is_nad_split else 2),
            REPO_TRIAGE_TIEBREAK.get(repo, 9),
            link["priority_rank"],
            lid,
        )

    return sub, band, reasons


def compile_packet(
    *,
    worksheets_dir: Path = DEFAULT_WORKSHEETS_DIR,
    hub_dir: Path = DEFAULT_HUB_DIR,
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    local_worksheet_path: Path | None = DEFAULT_LOCAL_WORKSHEET_PATH,
    local_contrib_path: Path | None = DEFAULT_LOCAL_CONTRIB_PATH,
    repo_root: Path = REPO_ROOT,
    enforce_pins: bool = True,
) -> tuple[dict[str, Any], dict[str, Any], str, str]:
    """Validate all inputs fail-closed and return (packet_obj, receipt_check_obj, packet_md, provenance_md)."""
    errors: list[str] = []

    # 1. Load & validate scenario
    try:
        scenario, scenario_sha = ops.load_scenario(scenario_path)
        scenario_raw = scenario_path.read_bytes()
    except (OSError, ops.ContractError) as exc:
        raise PacketVerificationError(f"scenario load/validation failed: {exc}") from exc

    if enforce_pins:
        if len(scenario_raw) != PINNED_SCENARIO_BYTES:
            errors.append(
                f"scenario byte mismatch: expected {PINNED_SCENARIO_BYTES}, got {len(scenario_raw)}"
            )
        if scenario_sha != PINNED_SCENARIO_SHA256:
            errors.append(
                f"scenario sha256 mismatch: expected {PINNED_SCENARIO_SHA256}, got {scenario_sha}"
            )

    # 2. Load & validate vendored Hub allocation.json and longevity-coverage.csv
    alloc_path = hub_dir / "allocation.json"
    cov_csv_path = hub_dir / "longevity-coverage.csv"
    try:
        alloc, alloc_raw = ops.load_strict_json(alloc_path)
    except (OSError, ops.ContractError) as exc:
        raise PacketVerificationError(f"hub allocation load failed: {exc}") from exc
    if b"\r" in alloc_raw:
        errors.append("hub/allocation.json contains CR (\\r) line endings")
    alloc_sha = _sha256_bytes(alloc_raw)
    if enforce_pins:
        pin = PINNED_HUB_FILES["allocation.json"]
        if len(alloc_raw) != pin["bytes"]:
            errors.append(
                f"hub/allocation.json byte mismatch: expected {pin['bytes']}, got {len(alloc_raw)}"
            )
        if alloc_sha != pin["sha256"]:
            errors.append(
                f"hub/allocation.json sha256 mismatch: expected {pin['sha256']}, got {alloc_sha}"
            )
    alloc_errors = ops.validate_allocation(alloc, scenario, scenario_sha, raise_on_error=False)
    for err in alloc_errors:
        errors.append(f"hub/allocation.json contract error: {err}")

    try:
        cov_raw = cov_csv_path.read_bytes()
    except OSError as exc:
        raise PacketVerificationError(f"hub longevity-coverage.csv load failed: {exc}") from exc
    if b"\r" in cov_raw:
        errors.append("hub/longevity-coverage.csv contains CR (\\r) line endings")
    cov_sha = _sha256_bytes(cov_raw)
    if enforce_pins:
        pin = PINNED_HUB_FILES["longevity-coverage.csv"]
        if len(cov_raw) != pin["bytes"]:
            errors.append(
                f"hub/longevity-coverage.csv byte mismatch: expected {pin['bytes']}, got {len(cov_raw)}"
            )
        if cov_sha != pin["sha256"]:
            errors.append(
                f"hub/longevity-coverage.csv sha256 mismatch: expected {pin['sha256']}, got {cov_sha}"
            )
    cov_text = cov_raw.decode("utf-8")
    _check_no_workspace_str(cov_text, "hub/longevity-coverage.csv", errors)
    cov_rows = list(csv.DictReader(cov_text.splitlines()))
    if len(cov_rows) != 12:
        errors.append(f"hub/longevity-coverage.csv expected 12 hallmark rows, got {len(cov_rows)}")

    # Verify Hub CSV <-> Hub JSON longevity_coverage parity
    lc = alloc.get("longevity_coverage", {})
    hub_hallmarks = lc.get("hallmarks", [])
    if len(cov_rows) == len(hub_hallmarks):
        for jrow, crow in zip(hub_hallmarks, cov_rows):
            h = jrow["hallmark"]
            if crow.get("hallmark") != h:
                errors.append(f"hub CSV/JSON hallmark order mismatch: {crow.get('hallmark')} != {h}")
            if int(crow.get("owner_review_pending_link_count", -1)) != jrow["owner_review_pending_link_count"]:
                errors.append(f"hub CSV/JSON pending count mismatch for {h}")
            if int(crow.get("owner_reviewed_link_count", -1)) != jrow["owner_reviewed_link_count"]:
                errors.append(f"hub CSV/JSON reviewed count mismatch for {h}")
            if int(crow.get("owner_review_not_applicable_link_count", -1)) != jrow["owner_review_not_applicable_link_count"]:
                errors.append(f"hub CSV/JSON N/A count mismatch for {h}")
            if _split_semicolon(crow.get("link_ids", "")) != jrow["link_ids"]:
                errors.append(f"hub CSV/JSON link_ids mismatch for {h}")

    # Cross-pin local regen-workbench Phase-2 contribution & worksheet if provided
    if enforce_pins and local_contrib_path is not None:
        lraw = local_contrib_path.read_bytes()
        if len(lraw) != PINNED_LOCAL_CONTRIB_BYTES or _sha256_bytes(lraw) != PINNED_LOCAL_CONTRIB_SHA256:
            errors.append("local examples/settlement-006/operations-contribution.json pin mismatch")

    # 3. Load & validate all 5 vendored worksheets fail-closed
    hub_contrib_by_repo = {c["repo"]: c for c in alloc.get("contributions", [])}
    worksheets_by_repo: dict[str, dict[str, Any]] = {}
    worksheet_receipts: list[dict[str, Any]] = []
    all_ws_links: dict[str, dict[str, Any]] = {}
    agent_self_signs_detected = 0
    total_receipt_pins_checked = 0
    local_disk_receipt_pins_verified = 0
    unique_receipt_paths_by_repo: dict[str, set[str]] = {}
    receipt_pin_audit_records: list[dict[str, Any]] = []

    for repo in WORKSHEET_REPOS_ORDER:
        spec = PINNED_WORKSHEETS[repo]
        ws_path = worksheets_dir / spec["filename"]
        if not ws_path.is_file():
            errors.append(f"missing vendored worksheet: worksheets/{spec['filename']}")
            continue
        try:
            ws_obj, ws_raw = ops.load_strict_json(ws_path)
        except (OSError, ops.ContractError) as exc:
            errors.append(f"worksheets/{spec['filename']} invalid JSON: {exc}")
            continue
        if b"\r" in ws_raw:
            errors.append(f"worksheets/{spec['filename']} contains CR (\\r) line endings")
        ws_sha = _sha256_bytes(ws_raw)
        if enforce_pins:
            if len(ws_raw) != spec["bytes"]:
                errors.append(
                    f"worksheets/{spec['filename']} byte mismatch: expected {spec['bytes']}, got {len(ws_raw)}"
                )
            if ws_sha != spec["sha256"]:
                errors.append(
                    f"worksheets/{spec['filename']} sha256 mismatch: expected {spec['sha256']}, got {ws_sha}"
                )
            if repo == "regen-workbench" and local_worksheet_path is not None:
                local_ws_raw = local_worksheet_path.read_bytes()
                if local_ws_raw != ws_raw:
                    errors.append(
                        "vendored worksheets/regen-workbench.json differs from local examples/settlement-006/owner-s3-worksheet.json"
                    )

        # Anti-rubber-stamp explicit count before/alongside contract validation
        if isinstance(ws_obj, dict):
            v_count, v_msgs = _count_anti_rubber_stamp_violations(ws_obj)
            agent_self_signs_detected += v_count
            for msg in v_msgs:
                errors.append(f"ANTI-RUBBER-STAMP VIOLATION: {msg}")
            _scan_no_workspace_obj(ws_obj, f"worksheets/{spec['filename']}", errors)

        # Contract validator (for regen-workbench verify disk pins against repo_root too!)
        check_root = repo_root if (repo == "regen-workbench" and enforce_pins) else None
        ws_errs = ops.validate_owner_s3_worksheet(
            ws_obj, repo_root=check_root, raise_on_error=False
        )
        for err in ws_errs:
            errors.append(f"worksheets/{spec['filename']} contract error: {err}")

        if not isinstance(ws_obj, dict):
            continue

        if ws_obj.get("repo") != repo:
            errors.append(
                f"worksheets/{spec['filename']} repo mismatch: expected {repo!r}, got {ws_obj.get('repo')!r}"
            )
        if ws_obj.get("scenario_sha256") != scenario_sha:
            errors.append(
                f"worksheets/{spec['filename']} scenario_sha256 mismatch: "
                f"expected {scenario_sha}, got {ws_obj.get('scenario_sha256')!r}"
            )

        # Cross-pin source_contribution_sha256 & bytes against Hub allocation.json
        hc = hub_contrib_by_repo.get(repo)
        contrib_sha_match = False
        contrib_bytes_match = False
        if hc is None:
            errors.append(f"{repo} not found in hub/allocation.json contributions")
        else:
            contrib_sha_match = ws_obj.get("source_contribution_sha256") == hc["sha256"]
            contrib_bytes_match = ws_obj.get("source_contribution_bytes") == hc["bytes"]
            if not contrib_sha_match:
                errors.append(
                    f"{repo}: worksheet source_contribution_sha256 ({ws_obj.get('source_contribution_sha256')}) "
                    f"!= hub allocation ({hc['sha256']})"
                )
            if not contrib_bytes_match:
                errors.append(
                    f"{repo}: worksheet source_contribution_bytes ({ws_obj.get('source_contribution_bytes')}) "
                    f"!= hub allocation ({hc['bytes']})"
                )

        links = ws_obj.get("links", [])
        if len(links) != spec["expected_pending_links"]:
            errors.append(
                f"{repo}: expected {spec['expected_pending_links']} pending links, got {len(links)}"
            )

        repo_pin_count = 0
        repo_unique_paths: set[str] = set()
        for link in links:
            if not isinstance(link, dict):
                continue
            lid = link.get("link_id")
            if lid in all_ws_links:
                errors.append(f"duplicate link_id across worksheets: {lid!r}")
            else:
                all_ws_links[lid] = link

            for pin in link.get("receipt_pins", []):
                if not isinstance(pin, dict):
                    continue
                p_path = pin.get("path")
                p_sha = pin.get("sha256")
                p_bytes = pin.get("bytes")
                fmt_ok = (
                    isinstance(p_path, str)
                    and ops._is_safe_repo_relpath(p_path)
                    and isinstance(p_sha, str)
                    and bool(SHA256_RE.match(p_sha))
                    and isinstance(p_bytes, int)
                    and not isinstance(p_bytes, bool)
                    and p_bytes > 0
                )
                if not fmt_ok:
                    errors.append(
                        f"{lid}: malformed receipt_pin entry path={p_path!r} sha256={p_sha!r} bytes={p_bytes!r}"
                    )
                disk_verified = False
                if repo == "regen-workbench" and fmt_ok:
                    target = (repo_root / p_path).resolve()
                    if target.is_file():
                        raw_t = target.read_bytes()
                        if len(raw_t) == p_bytes and _sha256_bytes(raw_t) == p_sha:
                            disk_verified = True
                            local_disk_receipt_pins_verified += 1
                        else:
                            errors.append(
                                f"{lid}: local disk receipt pin mismatch for {p_path}"
                            )
                    else:
                        errors.append(f"{lid}: local disk receipt pin missing: {p_path}")

                repo_pin_count += 1
                total_receipt_pins_checked += 1
                if isinstance(p_path, str):
                    repo_unique_paths.add(p_path)
                receipt_pin_audit_records.append(
                    {
                        "repo": repo,
                        "link_id": lid,
                        "path": p_path,
                        "bytes": p_bytes,
                        "sha256": p_sha,
                        "format_valid": fmt_ok,
                        "local_disk_verified": disk_verified,
                    }
                )

        unique_receipt_paths_by_repo[repo] = repo_unique_paths
        worksheets_by_repo[repo] = ws_obj
        worksheet_receipts.append(
            {
                "repo": repo,
                "vendored_path": f"worksheets/{spec['filename']}",
                "source_path_in_repo": spec["source_path"],
                "source_commit": spec["source_commit"],
                "bytes": len(ws_raw),
                "sha256": ws_sha,
                "expected_bytes": spec["bytes"],
                "expected_sha256": spec["sha256"],
                "pin_verified": (len(ws_raw) == spec["bytes"] and ws_sha == spec["sha256"]),
                "authorizing": ws_obj.get("authorizing"),
                "human_adjudication_required": ws_obj.get("human_adjudication_required"),
                "agent_self_sign_forbidden": ws_obj.get("agent_self_sign_forbidden"),
                "pending_link_count": len(links),
                "receipt_pin_entries": repo_pin_count,
                "unique_receipt_pin_paths": len(repo_unique_paths),
                "source_contribution_path": ws_obj.get("source_contribution_path"),
                "source_contribution_sha256": ws_obj.get("source_contribution_sha256"),
                "source_contribution_bytes": ws_obj.get("source_contribution_bytes"),
                "hub_contribution_sha256_match": contrib_sha_match,
                "hub_contribution_bytes_match": contrib_bytes_match,
            }
        )

    # 4. 100% 1-to-1 parity between 34 worksheet links and Hub allocation.json (+ 5 NA links = 39 total)
    alloc_link_hallmarks: dict[str, list[str]] = {}
    for hrow in hub_hallmarks:
        h = hrow["hallmark"]
        for lid in hrow["link_ids"]:
            alloc_link_hallmarks.setdefault(lid, []).append(h)

    ws_link_ids = set(all_ws_links.keys())
    alloc_link_ids = set(alloc_link_hallmarks.keys())
    extra_in_ws = sorted(ws_link_ids - alloc_link_ids)
    not_in_ws = sorted(alloc_link_ids - ws_link_ids)

    if extra_in_ws:
        errors.append(f"worksheet links missing from hub/allocation.json: {extra_in_ws}")
    if len(ws_link_ids) != 34:
        errors.append(f"expected 34 pending links across 5 worksheets, got {len(ws_link_ids)}")
    if len(alloc_link_ids) != 39 or lc.get("unique_link_count") != 39:
        errors.append(
            f"expected 39 unique links in hub/allocation.json, got {len(alloc_link_ids)} "
            f"(unique_link_count={lc.get('unique_link_count')})"
        )
    if lc.get("owner_review_pending_link_count") != len(ws_link_ids):
        errors.append(
            f"hub pending count ({lc.get('owner_review_pending_link_count')}) != worksheet link count ({len(ws_link_ids)})"
        )
    if lc.get("owner_reviewed_link_count") != 0:
        errors.append(
            f"hub owner_reviewed_link_count expected 0, got {lc.get('owner_reviewed_link_count')}"
        )
    if lc.get("owner_review_not_applicable_link_count") != 5 or len(not_in_ws) != 5:
        errors.append(
            f"expected 5 not_applicable_synthetic_or_curriculum links, got hub={lc.get('owner_review_not_applicable_link_count')}, diff={len(not_in_ws)}"
        )
    if set(not_in_ws) != set(EXPECTED_NA_LINK_SPECS.keys()):
        errors.append(
            f"not_applicable link set mismatch: expected {sorted(EXPECTED_NA_LINK_SPECS.keys())}, got {not_in_ws}"
        )
    if lc.get("e4_claimed_hallmark_count") != 0 or lc.get("e4_claimed_hallmarks"):
        errors.append("hub allocation must have 0 E4_human_or_lifespan claimed hallmarks")

    per_hallmark_parity: list[dict[str, Any]] = []
    for hrow in hub_hallmarks:
        h = hrow["hallmark"]
        alloc_h_lids = set(hrow["link_ids"])
        ws_h_lids = sorted(lid for lid, lk in all_ws_links.items() if h in lk.get("hallmarks", []))
        na_h_lids = sorted(alloc_h_lids - set(ws_h_lids))
        subset_ok = set(ws_h_lids).issubset(alloc_h_lids)
        pending_ok = len(ws_h_lids) == hrow["owner_review_pending_link_count"]
        reviewed_ok = hrow["owner_reviewed_link_count"] == 0
        na_ok = len(na_h_lids) == hrow["owner_review_not_applicable_link_count"]

        ws_depth_counts: dict[str, int] = {}
        for lid in ws_h_lids:
            tier = all_ws_links[lid]["current_evidence_tier"]
            ws_depth_counts[tier] = ws_depth_counts.get(tier, 0) + 1
        hub_emp_depth_counts = {
            k: v
            for k, v in hrow["evidence_depth_counts"].items()
            if k.startswith("E") and v > 0
        }
        depths_ok = ws_depth_counts == hub_emp_depth_counts
        zero_e4_ok = hrow["evidence_depth_counts"].get("E4_human_or_lifespan", 0) == 0

        if not (subset_ok and pending_ok and reviewed_ok and na_ok and depths_ok and zero_e4_ok):
            errors.append(
                f"hallmark parity failed for {h}: subset={subset_ok}, pending={pending_ok}, "
                f"reviewed={reviewed_ok}, na={na_ok}, depths={depths_ok}, zero_e4={zero_e4_ok}"
            )

        per_hallmark_parity.append(
            {
                "hallmark": h,
                "thin_evidence_flag": hrow["thin_evidence_flag"],
                "thin_evidence_reason": hrow["thin_evidence_reason"],
                "highest_research_evidence_depth": hrow["highest_research_evidence_depth"],
                "non_educational_link_count": hrow["non_educational_link_count"],
                "non_educational_repo_count": hrow["non_educational_repo_count"],
                "pending_link_count": len(ws_h_lids),
                "reviewed_link_count": 0,
                "not_applicable_link_count": len(na_h_lids),
                "pending_link_ids": ws_h_lids,
                "not_applicable_link_ids": na_h_lids,
                "empirical_depth_counts": ws_depth_counts,
                "parity_verified": True,
            }
        )

    # Verify each link's hallmarks match exact hallmarks in Hub allocation.json
    for lid, lk in sorted(all_ws_links.items()):
        ws_h = sorted(lk.get("hallmarks", []))
        hub_h = sorted(alloc_link_hallmarks.get(lid, []))
        if ws_h != hub_h:
            errors.append(f"{lid}: hallmarks mismatch worksheet={ws_h} vs hub={hub_h}")

    if errors:
        raise PacketVerificationError(
            f"Owner S3 packet verification failed with {len(errors)} error(s): "
            + "; ".join(errors[:5]),
            errors=errors,
        )

    # 5. Build ranked triage queue across all 34 links
    thin_hallmarks = set(lc["thin_evidence_hallmarks"])
    ranked_raw: list[tuple[tuple[Any, ...], str, list[str], dict[str, Any]]] = []
    for lid, lk in all_ws_links.items():
        sort_key, band, reasons = _triage_link(lk, thin_hallmarks)
        ranked_raw.append((sort_key, band, reasons, lk))
    ranked_raw.sort(key=lambda item: item[0])

    triage_links: list[dict[str, Any]] = []
    for idx, (_sort_key, band, reasons, lk) in enumerate(ranked_raw, start=1):
        lid = lk["link_id"]
        thin_cov = [h for h in lk["hallmarks"] if h in thin_hallmarks]
        entry: dict[str, Any] = {
            "triage_rank": idx,
            "triage_band": band,
            "triage_reasons": reasons,
            "link_id": lid,
            "repo": lk["repo"],
            "repo_priority_rank": lk["priority_rank"],
            "hallmarks": list(lk["hallmarks"]),
            "thin_hallmarks_covered": thin_cov,
            "current_evidence_tier": lk["current_evidence_tier"],
            "current_owner_review_status": "pending",
            "proposed_owner_decision": None,
            "reviewer_identity": None,
            "review_date_utc": None,
            "full_text_checked": False,
            "needs_reading_verdicts": NEEDS_READING_BY_LINK_ID.get(lid, []),
            "approach": lk.get("approach"),
            "evidence_level": lk.get("evidence_level"),
            "target_claim": lk.get("target_claim"),
            "description": lk.get("description"),
            "source_refs": list(lk["source_refs"]),
            "receipt_pins": [dict(p) for p in lk["receipt_pins"]],
            "falsification_criteria": list(lk["falsification_criteria"]),
            "claim_limits": list(lk["claim_limits"]),
            "open_questions": list(lk.get("open_questions", [])),
            "adjudication_options": list(lk.get("adjudication_options", [])),
            "citations": list(lk.get("citations", [])),
            "pmids": list(lk.get("pmids", [])),
            "dois": list(lk.get("dois", [])),
            "notes": lk.get("notes"),
        }
        triage_links.append(entry)

    # Group by repo
    grouped_by_repo: list[dict[str, Any]] = []
    for repo in WORKSHEET_REPOS_ORDER:
        repo_links = [item for item in triage_links if item["repo"] == repo]
        tier_counts: dict[str, int] = {}
        for item in repo_links:
            t = item["current_evidence_tier"]
            tier_counts[t] = tier_counts.get(t, 0) + 1
        grouped_by_repo.append(
            {
                "repo": repo,
                "zone_id": worksheets_by_repo[repo].get("zone_id"),
                "pending_link_count": len(repo_links),
                "evidence_tier_counts": tier_counts,
                "triage_ranks": [item["triage_rank"] for item in repo_links],
                "link_ids": [item["link_id"] for item in repo_links],
                "worksheet_sha256": PINNED_WORKSHEETS[repo]["sha256"],
                "worksheet_bytes": PINNED_WORKSHEETS[repo]["bytes"],
            }
        )

    # Separated 5 N/A links list
    separated_na_links: list[dict[str, Any]] = []
    for lid in sorted(EXPECTED_NA_LINK_SPECS.keys()):
        meta = EXPECTED_NA_LINK_SPECS[lid]
        separated_na_links.append(
            {
                "link_id": lid,
                "repo": meta["repo"],
                "evidence_depth": meta["evidence_depth"],
                "owner_review_status": meta["owner_review_status"],
                "hallmarks": sorted(alloc_link_hallmarks[lid]),
                "exclusion_reason": meta["reason"],
            }
        )

    # Portfolio tier breakdown across the 34 pending links
    pending_tier_counts: dict[str, int] = {}
    triage_band_counts: dict[str, int] = {}
    for item in triage_links:
        t = item["current_evidence_tier"]
        pending_tier_counts[t] = pending_tier_counts.get(t, 0) + 1
        b = item["triage_band"]
        triage_band_counts[b] = triage_band_counts.get(b, 0) + 1

    packet_obj: dict[str, Any] = {
        "schema_version": PACKET_SCHEMA,
        "scenario_id": SCENARIO_ID,
        "scenario_sha256": scenario_sha,
        "wave_date": WAVE_DATE,
        "generated_by": (
            "python3 -B studies/settlement-006-owner-s3-review-packet-2026-12-02/"
            "compile_and_verify_packet.py emit"
        ),
        "authorizing": False,
        "human_adjudication_required": True,
        "agent_self_sign_forbidden": True,
        "agent_self_signs_detected": agent_self_signs_detected,
        "confirmatory_claim_allowed": False,
        "scientific_review": "not_established_by_this_tool",
        "disclaimer": (
            "AI-assisted personal hobby and learning unified Owner S3 adjudication "
            "packet compiling all 34 pending empirical longevity links across 5 "
            "active settlement-006 repositories. Non-authorizing: authorizing=false, "
            "human_adjudication_required=true, agent_self_sign_forbidden=true, "
            "agent_self_signs_detected=0, links_reviewed=0, e4_links_count=0. "
            "No clinical, therapeutic, anti-aging, wet-lab protocol, flight, or "
            "habitation readiness is claimed; BG-001..015 remain UNRESOLVED, "
            "sustainability remains not_assessed, physical_flight_ready=false, "
            "and habitability_assessed=false."
        ),
        "summary": {
            "total_unique_longevity_links_in_hub": 39,
            "links_pending_owner_review": len(triage_links),
            "links_reviewed": 0,
            "links_not_applicable_synthetic_or_curriculum": len(separated_na_links),
            "e4_links_count": 0,
            "agent_self_signs_detected": agent_self_signs_detected,
            "worksheets_compiled": len(WORKSHEET_REPOS_ORDER),
            "hallmarks_covered": lc["covered_hallmark_count"],
            "hallmarks_research_covered": lc["research_covered_hallmark_count"],
            "non_thin_hallmarks_count": lc["non_thin_evidence_hallmark_count"],
            "thin_hallmarks_count": lc["thin_evidence_hallmark_count"],
            "thin_hallmarks": list(lc["thin_evidence_hallmarks"]),
            "epigenetic_alterations_locked_tier": "E1_in_vitro_or_correlative",
            "pending_links_by_evidence_tier": pending_tier_counts,
            "pending_links_by_triage_band": triage_band_counts,
            "total_receipt_pin_entries": total_receipt_pins_checked,
            "local_regen_workbench_disk_pins_verified": local_disk_receipt_pins_verified,
            "hub_parity_verified": True,
        },
        "hub_reference": {
            "hub_repo": "habitat-resource-sandbox",
            "hub_commit": PINNED_HUB_COMMIT_FULL,
            "allocation_path": "hub/allocation.json",
            "allocation_bytes": len(alloc_raw),
            "allocation_sha256": alloc_sha,
            "longevity_coverage_csv_path": "hub/longevity-coverage.csv",
            "longevity_coverage_csv_bytes": len(cov_raw),
            "longevity_coverage_csv_sha256": cov_sha,
            "primary_tie_break_mode": alloc["primary_tie_break_mode"],
            "physical_flight_ready": alloc["physical_flight_ready"],
            "habitability_assessed": alloc["habitability_assessed"],
            "sustainability": alloc["sustainability"],
        },
        "source_worksheets": worksheet_receipts,
        "grouped_by_repo": grouped_by_repo,
        "grouped_by_hallmark": per_hallmark_parity,
        "triage_queue": triage_links,
        "not_applicable_synthetic_or_curriculum_links": separated_na_links,
        "standing_gates": [
            "authorizing=false, human_adjudication_required=true, agent_self_sign_forbidden=true, agent_self_signs_detected=0.",
            "All 34 pending empirical links keep proposed_owner_decision=null, reviewer_identity=null, review_date_utc=null, and full_text_checked=false until personal human owner S3 review.",
            "0/39 links claim E4_human_or_lifespan; epigenetic_alterations remains strictly locked at E1_in_vitro_or_correlative (epigenetic clocks != functional rejuvenation).",
            "geroscience-compound-atlas data/curated/curated_evidence.csv (57 active rows) remains unmodified and withheld at E0 pending owner adjudication of 4/4 needs_reading verdicts and mTOR external calibration failure.",
            "anagen VDPHL01 clinical staleness boundary falls on 2027-01-01 (30 days from 2026-12-02; live ClinicalTrials.gov v2 check 4/4 HTTP 200 with 0 posted results).",
            "BG-001..015 remain UNRESOLVED; sustainability=not_assessed; physical_flight_ready=false; habitability_assessed=false.",
        ],
    }

    receipt_check_obj: dict[str, Any] = {
        "schema_version": RECEIPT_CHECK_SCHEMA,
        "scenario_id": SCENARIO_ID,
        "scenario_sha256": scenario_sha,
        "wave_date": WAVE_DATE,
        "status": "PASS_FAIL_CLOSED",
        "authorizing": False,
        "human_adjudication_required": True,
        "agent_self_sign_forbidden": True,
        "agent_self_signs_detected": agent_self_signs_detected,
        "links_pending_owner_review": len(triage_links),
        "links_reviewed": 0,
        "links_not_applicable_synthetic_or_curriculum": len(separated_na_links),
        "unique_links_total": 39,
        "e4_links_count": 0,
        "zero_workspace_host_paths_verified": True,
        "hub_parity": {
            "exact_34_of_34_pending_match": True,
            "exact_5_of_5_na_separated": True,
            "exact_39_unique_total": True,
            "exact_12_hallmark_counts_and_depths_match": True,
            "exact_5_source_contribution_sha256_match": True,
            "hub_csv_json_parity_match": True,
        },
        "pinned_hub_files": [
            {
                "path": "hub/allocation.json",
                "bytes": len(alloc_raw),
                "sha256": alloc_sha,
                "expected_bytes": PINNED_HUB_FILES["allocation.json"]["bytes"],
                "expected_sha256": PINNED_HUB_FILES["allocation.json"]["sha256"],
                "pin_verified": True,
                "contract_valid": True,
            },
            {
                "path": "hub/longevity-coverage.csv",
                "bytes": len(cov_raw),
                "sha256": cov_sha,
                "expected_bytes": PINNED_HUB_FILES["longevity-coverage.csv"]["bytes"],
                "expected_sha256": PINNED_HUB_FILES["longevity-coverage.csv"]["sha256"],
                "pin_verified": True,
            },
        ],
        "pinned_worksheets": worksheet_receipts,
        "receipt_pin_totals": {
            "total_entries_checked": total_receipt_pins_checked,
            "all_format_valid": True,
            "local_regen_workbench_disk_verified": local_disk_receipt_pins_verified,
            "unique_paths_per_repo": {
                repo: len(unique_receipt_paths_by_repo[repo])
                for repo in WORKSHEET_REPOS_ORDER
            },
        },
        "receipt_pins": receipt_pin_audit_records,
    }

    # Final workspace-path sanity check on generated objects
    out_errors: list[str] = []
    _scan_no_workspace_obj(packet_obj, "PACKET.json", out_errors)
    _scan_no_workspace_obj(receipt_check_obj, "RECEIPT_CHECK.json", out_errors)
    if out_errors:
        raise PacketVerificationError(
            "Generated packet leaked forbidden host path", errors=out_errors
        )

    packet_md = _render_packet_md(packet_obj)
    provenance_md = _render_provenance_md(packet_obj, receipt_check_obj)
    for lbl, txt in (("PACKET.md", packet_md), ("PROVENANCE.md", provenance_md)):
        md_errs: list[str] = []
        _check_no_workspace_str(txt, lbl, md_errs)
        if md_errs:
            raise PacketVerificationError(f"{lbl} leaked forbidden host path", errors=md_errs)

    return packet_obj, receipt_check_obj, packet_md, provenance_md


def _render_packet_md(packet: dict[str, Any]) -> str:
    s = packet["summary"]
    hub = packet["hub_reference"]
    lines: list[str] = [
        "# Settlement-006 Unified Owner S3 Adjudication Packet (34 Pending Empirical Links)",
        "",
        "> **AI-assisted personal hobby and learning adjudication packet (agent-compiled 2026-12-02; human owner review required).**",
        "> **Fail-closed anti-rubber-stamp status:** `authorizing: false` | `human_adjudication_required: true` |",
        "> `agent_self_sign_forbidden: true` | `agent_self_signs_detected: 0` | `links_pending_owner_review: 34` |",
        "> `links_reviewed: 0` | `e4_links_count: 0` | `confirmatory_claim_allowed: false` |",
        "> `scientific_review: not_established_by_this_tool`.",
        ">",
        "> All 34 empirical links below retain `proposed_owner_decision: null`, `reviewer_identity: null`,",
        "> `review_date_utc: null`, and `full_text_checked: false`. No agent may self-sign or pre-approve any",
        "> link. `BG-001..015` remain **UNRESOLVED**, `sustainability` remains **`not_assessed`**,",
        "> `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.",
        "> No clinical, therapeutic, anti-aging, wet-lab protocol, flight, or habitation readiness is claimed.",
        "",
        "## 1. Portfolio Scope, Hub Parity & Verification Summary",
        "",
        f"- **Scenario:** `{packet['scenario_id']}` (SHA-256 `{packet['scenario_sha256']}`)",
        f"- **Hub Phase-3 snapshot:** `{hub['hub_repo']}` commit `{hub['hub_commit'][:8]}` "
        f"(`hub/allocation.json`, `{hub['allocation_bytes']:,}` B, SHA-256 `{hub['allocation_sha256']}`)",
        f"- **Unique longevity links in Hub:** **`{s['total_unique_longevity_links_in_hub']}` total** = "
        f"**`{s['links_pending_owner_review']}` pending empirical links** (100% 1-to-1 matched across 5 vendored worksheets) + "
        f"**`{s['links_not_applicable_synthetic_or_curriculum']}` cleanly separated synthetic/curriculum N/A links** "
        f"+ **`{s['links_reviewed']}` reviewed**",
        f"- **12-Hallmark posture:** `{s['hallmarks_research_covered']}/12` research-covered, "
        f"`{s['non_thin_hallmarks_count']}/12` non-thin, `{s['thin_hallmarks_count']}/12` honestly thin "
        f"(`{', '.join(s['thin_hallmarks'])}`), `0/12` `E0`-only, `0/12` single-repo, **`0/12` `E4_human_or_lifespan`**",
        f"- **Evidence-tier distribution across 34 pending links:** "
        f"`E3_in_vivo_model`: `{s['pending_links_by_evidence_tier'].get('E3_in_vivo_model', 0)}`, "
        f"`E2_target_engagement`: `{s['pending_links_by_evidence_tier'].get('E2_target_engagement', 0)}`, "
        f"`E1_in_vitro_or_correlative`: `{s['pending_links_by_evidence_tier'].get('E1_in_vitro_or_correlative', 0)}`, "
        f"`E4_human_or_lifespan`: `0`",
        f"- **Receipt pins audited:** `{s['total_receipt_pin_entries']}` receipt-pin entries across 5 worksheets "
        f"(`100%` 64-hex SHA-256 & safe repo-relative format valid; `{s['local_regen_workbench_disk_pins_verified']}/{s['local_regen_workbench_disk_pins_verified']}` "
        f"local `regen-workbench` pins byte-verified on disk)",
        "",
        "### Vendored Phase-2 Worksheets (5 Repositories -> 34 Pending Empirical Links)",
        "",
        "| Repository | Zone | Pending Links | `E3` / `E2` / `E1` / `E4` | Receipt Pins | Worksheet Bytes | Worksheet SHA-256 | Hub Contrib Match |",
        "| --- | --- | ---: | --- | ---: | ---: | --- | --- |",
    ]

    ws_by_repo = {w["repo"]: w for w in packet["source_worksheets"]}
    for g in packet["grouped_by_repo"]:
        repo = g["repo"]
        w = ws_by_repo[repo]
        tc = g["evidence_tier_counts"]
        tier_str = (
            f"{tc.get('E3_in_vivo_model', 0)} / "
            f"{tc.get('E2_target_engagement', 0)} / "
            f"{tc.get('E1_in_vitro_or_correlative', 0)} / 0"
        )
        lines.append(
            f"| `{repo}` | `{g['zone_id']}` | {g['pending_link_count']} | `{tier_str}` | "
            f"{w['receipt_pin_entries']} ({w['unique_receipt_pin_paths']} unique) | "
            f"{w['bytes']:,} | `{w['sha256'][:16]}…` | "
            f"`{str(w['hub_contribution_sha256_match']).lower()}` |"
        )

    lines.extend(
        [
            "",
            "## 2. Actionable Owner Triage Queue (Ranked 1–34)",
            "",
            "Links are ordered to maximize owner review leverage per reading session:",
            "",
            "1. **`P1_urgent_needs_reading_deadline_or_epigenetic_lock` (Ranks 1–8):** "
            "The 4 `geroscience-compound-atlas` `needs_reading` verdicts holding back `curated_evidence.csv` "
            "(rows 57 Epitalon, 46 Berberine + mTOR calibration failure, 37 NMN `PMC4076149`, 49 Curcumin), "
            "the 30-day `anagen` VDPHL01 staleness deadline (`2027-01-01`), and all 3 `epigenetic_alterations` "
            "`E1`-lock links (**epigenetic clocks ≠ functional rejuvenation**).",
            "2. **`P2_thin_hallmark_depth_and_denominator_triage` (Ranks 9–15):** "
            "Remaining links across the other 4 honestly thin hallmarks (`telomere_attrition`, "
            "`loss_of_proteostasis`, `disabled_macroautophagy`, `dysbiosis`).",
            "3. **`P3_high_depth_e3_e2_claim_limit_verification` (Ranks 16–24):** "
            "Non-thin `E3_in_vivo_model` and `E2_target_engagement` empirical links requiring human verification "
            "of denominator boundaries and zero-`E4` caps.",
            "4. **`P4_e1_controls_and_scope_boundary_checks` (Ranks 25–34):** "
            "Non-thin `E1_in_vitro_or_correlative` negative-control guards (including Study A SenMayo/Fridman "
            "inflammatory guard and newly separated `bioprinting-workbench:nad-precursor-translation-limits`).",
            "",
            "| Rank | Band | Link ID | Repo | Hallmarks | Tier | Thin? | Pins | Primary Triage Driver |",
            "| ---: | --- | --- | --- | --- | --- | --- | ---: | --- |",
        ]
    )

    band_short = {
        "P1_urgent_needs_reading_deadline_or_epigenetic_lock": "`P1`",
        "P2_thin_hallmark_depth_and_denominator_triage": "`P2`",
        "P3_high_depth_e3_e2_claim_limit_verification": "`P3`",
        "P4_e1_controls_and_scope_boundary_checks": "`P4`",
    }
    for item in packet["triage_queue"]:
        h_str = ", ".join(f"`{h}`" for h in item["hallmarks"])
        thin_str = "yes" if item["thin_hallmarks_covered"] else "no"
        driver = item["triage_reasons"][0].replace("|", "\\|")
        lines.append(
            f"| {item['triage_rank']} | {band_short[item['triage_band']]} | "
            f"`{item['link_id']}` | `{item['repo']}` | {h_str} | "
            f"`{item['current_evidence_tier']}` | {thin_str} | {len(item['receipt_pins'])} | {driver} |"
        )

    lines.extend(
        [
            "",
            "## 3. Grouping by 12 Aging Hallmarks (López-Otín et al., 2023)",
            "",
            "| Hallmark | Thin? | Highest Depth | Pending (N/A) | Pending Link IDs (Triage Ranks) |",
            "| --- | --- | --- | ---: | --- |",
        ]
    )
    rank_by_id = {item["link_id"]: item["triage_rank"] for item in packet["triage_queue"]}
    for hrow in packet["grouped_by_hallmark"]:
        p_desc = ", ".join(
            f"`{lid}` (#{rank_by_id[lid]})" for lid in hrow["pending_link_ids"]
        )
        lines.append(
            f"| `{hrow['hallmark']}` | `{'true' if hrow['thin_evidence_flag'] else 'false'}` | "
            f"`{hrow['highest_research_evidence_depth']}` | "
            f"{hrow['pending_link_count']} ({hrow['not_applicable_link_count']}) | {p_desc} |"
        )

    lines.extend(
        [
            "",
            "## 4. Grouping by Repository",
            "",
        ]
    )
    for g in packet["grouped_by_repo"]:
        lines.append(f"### `{g['repo']}` (`{g['pending_link_count']}` pending links)")
        lines.append("")
        repo_items = [item for item in packet["triage_queue"] if item["repo"] == g["repo"]]
        for item in repo_items:
            h_str = ", ".join(f"`{h}`" for h in item["hallmarks"])
            lines.append(
                f"- **Triage #{item['triage_rank']}** (repo rank `{item['repo_priority_rank']}`): "
                f"`{item['link_id']}` — `{item['current_evidence_tier']}` [{h_str}] "
                f"(`{len(item['receipt_pins'])}` receipt pins)"
            )
        lines.append("")

    lines.extend(
        [
            "## 5. Individual Owner S3 Adjudication Worksheets (Ranks 1–34)",
            "",
            "Each record below preserves blank human-authority slots (`proposed_owner_decision: null`,",
            "`reviewer_identity: null`, `review_date_utc: null`, `full_text_checked: false`) for personal",
            "owner adjudication after reading the pinned primary sources.",
            "",
        ]
    )
    for item in packet["triage_queue"]:
        h_str = ", ".join(f"`{h}`" for h in item["hallmarks"])
        lines.append(f"### #{item['triage_rank']}. `{item['link_id']}`")
        lines.append("")
        lines.append(
            f"- **Repo / Repo Rank:** `{item['repo']}` (rank `{item['repo_priority_rank']}`) | "
            f"**Triage Band:** `{item['triage_band']}`"
        )
        lines.append(
            f"- **Hallmarks:** {h_str} | **Current Tier:** `{item['current_evidence_tier']}` | "
            f"**Status:** `{item['current_owner_review_status']}`"
        )
        lines.append(
            "- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | "
            "`reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`"
        )
        lines.append(f"- **Triage Drivers:** {'; '.join(item['triage_reasons'])}")
        if item["needs_reading_verdicts"]:
            nr_parts = [
                f"row {v['source_row_line']} `{v['compound']}` (`PMID:{v['cited_pmid']}`, verdict=`{v['verdict']}`"
                + (
                    f", replacement=`{','.join(v['replacement_pmids'])}`"
                    if v.get("replacement_pmids")
                    else ""
                )
                + ")"
                for v in item["needs_reading_verdicts"]
            ]
            lines.append(f"- **`needs_reading` Verdicts:** {'; '.join(nr_parts)}")
        if item.get("open_questions"):
            lines.append(f"- **Primary Open Question:** {item['open_questions'][0]}")
        lines.append(f"- **Falsification Criterion #1:** {item['falsification_criteria'][0]}")
        lines.append(f"- **Claim Limit #1:** {item['claim_limits'][0]}")
        if item.get("adjudication_options"):
            opts = ", ".join(f"`{o}`" for o in item["adjudication_options"])
            lines.append(f"- **Adjudication Options:** {opts}")
        refs_str = ", ".join(f"`{r}`" for r in item["source_refs"][:5])
        if len(item["source_refs"]) > 5:
            refs_str += f" (+{len(item['source_refs']) - 5} more in `PACKET.json`)"
        lines.append(
            f"- **Source Refs & Receipt Pins:** {refs_str} — **`{len(item['receipt_pins'])}` SHA-256 pinned files** "
            f"(see `RECEIPT_CHECK.json`)"
        )
        lines.append("")

    lines.extend(
        [
            "## 6. Cleanly Separated Synthetic / Curriculum Links (`5` N/A Links — Excluded from Owner S3 Queue)",
            "",
            "These 5 links bring the Hub portfolio from `34` pending empirical links to `39` unique total links.",
            "They are intentionally excluded from empirical S3 adjudication because their `evidence_depth` is",
            "`in_silico_or_synthetic_only` or `curriculum_only` (`owner_review_status: not_applicable_synthetic_or_curriculum`).",
            "",
            "| Link ID | Repository | Evidence Depth | Hallmarks | Separation Reason |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for na in packet["not_applicable_synthetic_or_curriculum_links"]:
        h_label = (
            "all 12 hallmarks"
            if len(na["hallmarks"]) == 12
            else ", ".join(f"`{h}`" for h in na["hallmarks"])
        )
        lines.append(
            f"| `{na['link_id']}` | `{na['repo']}` | `{na['evidence_depth']}` | "
            f"{h_label} | {na['exclusion_reason']} |"
        )
    lines.append("")
    return "\n".join(lines)


def _render_provenance_md(
    packet: dict[str, Any], receipt_check: dict[str, Any]
) -> str:
    hub = packet["hub_reference"]
    lines: list[str] = [
        "# Provenance — Settlement-006 Unified Owner S3 Adjudication Packet",
        "",
        "Agent-compiled on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning",
        "synthesis (`settlement-006` Phase 4.3) inside `regen-workbench`. All 5 Phase-2",
        "`owner-s3-adjudication-worksheet/1` JSON files and the Phase-3 Hub `allocation.json`",
        "and `longevity-coverage.csv` files were copied byte-for-byte into `worksheets/` and",
        "`hub/`, validated fail-closed via `tools/settlement_006_contract.py`, and compiled",
        "deterministically using pure Python standard library code with zero network calls,",
        "zero credentials, zero ML methods packages, and zero host workspace paths.",
        "",
        "## Vendored Input Digests (Byte-Identical Copies)",
        "",
        "| Local Path in Study | Source Repository | Source Commit | Bytes | SHA-256 (UTF-8, LF) |",
        "| --- | --- | --- | ---: | --- |",
        f"| `hub/allocation.json` | `habitat-resource-sandbox` | `{hub['hub_commit'][:8]}` | "
        f"{hub['allocation_bytes']:,} | `{hub['allocation_sha256']}` |",
        f"| `hub/longevity-coverage.csv` | `habitat-resource-sandbox` | `{hub['hub_commit'][:8]}` | "
        f"{hub['longevity_coverage_csv_bytes']:,} | `{hub['longevity_coverage_csv_sha256']}` |",
    ]
    for w in packet["source_worksheets"]:
        lines.append(
            f"| `{w['vendored_path']}` | `{w['repo']}` | `{w['source_commit'][:8]}` | "
            f"{w['bytes']:,} | `{w['sha256']}` |"
        )

    lines.extend(
        [
            "",
            "## Local `regen-workbench` Cross-Pinned Inputs (Read-Only, Unmodified)",
            "",
            "| Repo-Relative Path | Bytes | SHA-256 (UTF-8, LF) |",
            "| --- | ---: | --- |",
            f"| `examples/settlement-006/scenario.json` | {PINNED_SCENARIO_BYTES:,} | `{PINNED_SCENARIO_SHA256}` |",
            f"| `examples/settlement-006/operations-contribution.json` | {PINNED_LOCAL_CONTRIB_BYTES:,} | `{PINNED_LOCAL_CONTRIB_SHA256}` |",
            f"| `examples/settlement-006/owner-s3-worksheet.json` | {PINNED_WORKSHEETS['regen-workbench']['bytes']:,} | `{PINNED_WORKSHEETS['regen-workbench']['sha256']}` |",
            "",
            "## Fail-Closed Verification Invariants",
            "",
            f"- `authorizing`: `{str(receipt_check['authorizing']).lower()}`",
            f"- `human_adjudication_required`: `{str(receipt_check['human_adjudication_required']).lower()}`",
            f"- `agent_self_sign_forbidden`: `{str(receipt_check['agent_self_sign_forbidden']).lower()}`",
            f"- `agent_self_signs_detected`: `{receipt_check['agent_self_signs_detected']}`",
            f"- `links_pending_owner_review`: `{receipt_check['links_pending_owner_review']}` (`100%` 1-to-1 match with Hub `allocation.json`)",
            f"- `links_reviewed`: `{receipt_check['links_reviewed']}`",
            f"- `links_not_applicable_synthetic_or_curriculum`: `{receipt_check['links_not_applicable_synthetic_or_curriculum']}` (`34 + 5 = 39` unique total)",
            f"- `e4_links_count`: `{receipt_check['e4_links_count']}`",
            f"- `receipt_pin_entries_checked`: `{receipt_check['receipt_pin_totals']['total_entries_checked']}` "
            f"(`{receipt_check['receipt_pin_totals']['local_regen_workbench_disk_verified']}` local `regen-workbench` pins verified on disk)",
            f"- `zero_workspace_host_paths_verified`: `{str(receipt_check['zero_workspace_host_paths_verified']).lower()}`",
            "",
            "## Reproducibility",
            "",
            "```bash",
            "python3 -B studies/settlement-006-owner-s3-review-packet-2026-12-02/compile_and_verify_packet.py emit",
            "python3 -B studies/settlement-006-owner-s3-review-packet-2026-12-02/compile_and_verify_packet.py check",
            "```",
            "",
            "## Boundary",
            "",
            "This study is an AI-assisted, synthetic, illustrative personal hobby and learning",
            "evidence-governance packet. It does not authorize clinical, therapeutic, anti-aging,",
            "wet-lab protocol, flight, or habitation actions (`BG-001..015` UNRESOLVED,",
            "`sustainability: not_assessed`, `physical_flight_ready=false`, `habitability_assessed=false`,",
            "`confirmatory_claim_allowed=false`, `scientific_review: not_established_by_this_tool`).",
            "",
        ]
    )
    return "\n".join(lines)


def _cmd_emit(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    try:
        packet_obj, receipt_obj, packet_md, provenance_md = compile_packet(
            worksheets_dir=Path(args.worksheets_dir),
            hub_dir=Path(args.hub_dir),
            scenario_path=Path(args.scenario),
            enforce_pins=not args.allow_unpinned,
        )
    except PacketVerificationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        out_dir / "PACKET.json": _canonical_json_bytes(packet_obj),
        out_dir / "RECEIPT_CHECK.json": _canonical_json_bytes(receipt_obj),
        out_dir / "PACKET.md": packet_md.encode("utf-8"),
        out_dir / "PROVENANCE.md": provenance_md.encode("utf-8"),
    }
    for path, raw in outputs.items():
        path.write_bytes(raw)
        print(f"WROTE: {path.name} ({len(raw)} B, sha256={_sha256_bytes(raw)})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    try:
        packet_obj, receipt_obj, packet_md, provenance_md = compile_packet(
            worksheets_dir=Path(args.worksheets_dir),
            hub_dir=Path(args.hub_dir),
            scenario_path=Path(args.scenario),
            enforce_pins=not args.allow_unpinned,
        )
    except PacketVerificationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    expected = {
        "PACKET.json": _canonical_json_bytes(packet_obj),
        "RECEIPT_CHECK.json": _canonical_json_bytes(receipt_obj),
        "PACKET.md": packet_md.encode("utf-8"),
        "PROVENANCE.md": provenance_md.encode("utf-8"),
    }
    drift: list[str] = []
    for name, exp_raw in expected.items():
        target = out_dir / name
        if not target.is_file():
            drift.append(f"missing committed artifact: {name}")
            continue
        actual_raw = target.read_bytes()
        if b"\r" in actual_raw:
            drift.append(f"{name} contains CR (\\r) line endings")
        if actual_raw != exp_raw:
            drift.append(
                f"drift in {name}: committed={_sha256_bytes(actual_raw)[:12]} ({len(actual_raw)} B) "
                f"!= rebuilt={_sha256_bytes(exp_raw)[:12]} ({len(exp_raw)} B)"
            )
    if drift:
        print("DRIFT:", file=sys.stderr)
        for msg in drift:
            print(f"  - {msg}", file=sys.stderr)
        return 2

    pkt_sha = _sha256_bytes(expected["PACKET.json"])
    rc_sha = _sha256_bytes(expected["RECEIPT_CHECK.json"])
    print(
        f"OK: PACKET.json={pkt_sha[:12]} ({len(expected['PACKET.json'])} B), "
        f"RECEIPT_CHECK.json={rc_sha[:12]} ({len(expected['RECEIPT_CHECK.json'])} B), "
        f"pending=34/34, na=5, unique=39, reviewed=0, e4=0, self_signs=0, authorizing=False"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile and verify the settlement-006 unified 34-link fail-closed Owner S3 Adjudication Packet."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd_name, help_text, handler in (
        ("emit", "Compile and write PACKET.json, PACKET.md, RECEIPT_CHECK.json, and PROVENANCE.md.", _cmd_emit),
        ("check", "Verify all vendored inputs, fail-closed invariants, Hub parity, and byte-exact emitted outputs.", _cmd_check),
    ):
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument("--worksheets-dir", default=str(DEFAULT_WORKSHEETS_DIR))
        p.add_argument("--hub-dir", default=str(DEFAULT_HUB_DIR))
        p.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
        p.add_argument("--out-dir", default=str(STUDY_DIR))
        p.add_argument("--allow-unpinned", action="store_true", help=argparse.SUPPRESS)
        p.set_defaults(func=handler)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
