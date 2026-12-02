"""Tests pinning the vendored settlement-003 Phase 3 allocation and Phase 4 longevity roadmap study."""
from __future__ import annotations

from contextlib import redirect_stdout
import csv
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import research_progress as progress  # noqa: E402

STUDY_DIR = ROOT / "studies" / "settlement-003-longevity-roadmap-2026-12-01"
ALLOCATION_PATH = STUDY_DIR / "allocation.json"
COVERAGE_CSV_PATH = STUDY_DIR / "longevity-coverage.csv"
ROADMAP_PATH = STUDY_DIR / "ROADMAP.md"
PROVENANCE_PATH = STUDY_DIR / "PROVENANCE.md"
SUMMARY_PATH = STUDY_DIR / "SUMMARY.md"
DOC_S003_PATH = ROOT / "docs" / "settlement-003.md"

PINNED_HUB_COMMIT_FULL = "00508c633b061a24d91ae31a1419dea5dae83966"
PINNED_HUB_COMMIT_SHORT = "00508c63"
PINNED_LOCAL_PHASE2_COMMIT = "476a63c627ba61bc8ca842c123475dd666e94b56"

PINNED_ALLOCATION_BYTES = 292932
PINNED_ALLOCATION_SHA256 = (
    "03122bf6e83c49f1d98fe61b181196f859a70617f59e6a5668a1f9b4c1a41fac"
)
PINNED_COVERAGE_CSV_BYTES = 6740
PINNED_COVERAGE_CSV_SHA256 = (
    "9fe88d28799b6beafa4523c1cc2beb9bda4c499903cb1129718a43ec384fce0e"
)
PINNED_SCENARIO_S003_SHA256 = (
    "c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6"
)
PINNED_REGEN_S003_CONTRIB_SHA256 = (
    "0596b9df5a0b8b956a1df69338f9d971575ed88d21bbfcf03e80ad70a7921abe"
)
PINNED_BASE_BALANCE_S002_SHA256 = (
    "4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736"
)

EXPECTED_HALLMARKS_ORDER = [
    "genomic_instability",
    "telomere_attrition",
    "epigenetic_alterations",
    "loss_of_proteostasis",
    "disabled_macroautophagy",
    "deregulated_nutrient_sensing",
    "mitochondrial_dysfunction",
    "cellular_senescence",
    "stem_cell_exhaustion",
    "altered_intercellular_communication",
    "chronic_inflammation",
    "dysbiosis",
]
EXPECTED_UNCOVERED_HALLMARKS = ["dysbiosis"]
EXPECTED_RESEARCH_UNCOVERED_HALLMARKS = [
    "telomere_attrition",
    "loss_of_proteostasis",
    "disabled_macroautophagy",
    "chronic_inflammation",
    "dysbiosis",
]
EXPECTED_LINK_ONLY_SIBLINGS = [
    "geroscience-compound-atlas",
    "senolytic-likeness-screen",
    "senescence-module-score",
    "anagen",
    "regen-benchmark-kit",
]
EXPECTED_CITATION_DOI = "10.1016/j.cell.2022.11.001"


def _dec(value: object) -> Decimal:
    return Decimal(str(value))


def _split_semicolon(field: str) -> list[str]:
    return [item for item in field.split(";") if item]


class Settlement003RoadmapTests(unittest.TestCase):
    def test_vendored_phase3_inputs_match_byte_and_sha256_pins(self) -> None:
        alloc_raw = ALLOCATION_PATH.read_bytes()
        self.assertEqual(len(alloc_raw), PINNED_ALLOCATION_BYTES)
        self.assertEqual(hashlib.sha256(alloc_raw).hexdigest(), PINNED_ALLOCATION_SHA256)
        self.assertNotIn(b"\r", alloc_raw)

        alloc_obj = json.loads(alloc_raw.decode("utf-8"))
        canonical = (
            json.dumps(alloc_obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.assertEqual(alloc_raw, canonical)

        csv_raw = COVERAGE_CSV_PATH.read_bytes()
        self.assertEqual(len(csv_raw), PINNED_COVERAGE_CSV_BYTES)
        self.assertEqual(hashlib.sha256(csv_raw).hexdigest(), PINNED_COVERAGE_CSV_SHA256)
        self.assertNotIn(b"\r", csv_raw)

    def test_allocation_cross_pins_local_scenario_contribution_and_s002_balance(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))

        self.assertEqual(alloc["schema"], "settlement-operations-allocation/1")
        self.assertEqual(alloc["scenario_id"], "settlement-003")
        self.assertEqual(alloc["horizon"], "week")
        self.assertEqual(alloc["sustainability"], "not_assessed")
        self.assertEqual(alloc["scenario_sha256"], PINNED_SCENARIO_S003_SHA256)

        local_scenario = (ROOT / "examples" / "settlement-003" / "scenario.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(local_scenario).hexdigest(), PINNED_SCENARIO_S003_SHA256
        )

        # Cross-pin regen-workbench Phase 2 operations-contribution.json
        self.assertEqual(alloc["contribution_count"], 15)
        self.assertEqual(len(alloc["contributions"]), 15)
        regen_entry = next(
            c for c in alloc["contributions"] if c["repo"] == "regen-workbench"
        )
        local_contrib = (
            ROOT / "examples" / "settlement-003" / "operations-contribution.json"
        ).read_bytes()
        self.assertEqual(regen_entry["sha256"], PINNED_REGEN_S003_CONTRIB_SHA256)
        self.assertEqual(
            regen_entry["sha256"], hashlib.sha256(local_contrib).hexdigest()
        )
        self.assertEqual(regen_entry["bytes"], len(local_contrib))
        self.assertEqual(regen_entry["zone_id"], "medical-research")
        self.assertEqual(regen_entry["capability_count"], 1)
        self.assertEqual(regen_entry["task_count"], 2)
        self.assertEqual(regen_entry["longevity_link_count"], 6)

        # Cross-pin upstream settlement-002 multisite-balance.json
        base_bal = alloc["base_balance"]
        self.assertEqual(base_bal["scenario_id"], "settlement-002")
        self.assertEqual(base_bal["sha256"], PINNED_BASE_BALANCE_S002_SHA256)
        local_s002_bal = (
            ROOT
            / "studies"
            / "settlement-002-evidence-intake-2026-12-01"
            / "multisite-balance.json"
        ).read_bytes()
        self.assertEqual(
            hashlib.sha256(local_s002_bal).hexdigest(), PINNED_BASE_BALANCE_S002_SHA256
        )
        self.assertEqual(base_bal["bytes"], len(local_s002_bal))

    def test_allocation_and_longevity_coverage_csv_consistency_and_sums(self) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        lc = alloc["longevity_coverage"]

        self.assertIn(EXPECTED_CITATION_DOI, lc["hallmarks_citation"])
        self.assertEqual(lc["covered_hallmark_count"], 11)
        self.assertEqual(lc["research_covered_hallmark_count"], 7)
        self.assertEqual(lc["uncovered_hallmarks"], EXPECTED_UNCOVERED_HALLMARKS)
        self.assertEqual(
            lc["research_uncovered_hallmarks"], EXPECTED_RESEARCH_UNCOVERED_HALLMARKS
        )

        json_rows = lc["hallmarks"]
        self.assertEqual(
            [row["hallmark"] for row in json_rows], EXPECTED_HALLMARKS_ORDER
        )

        with COVERAGE_CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))

        self.assertEqual(len(csv_rows), 12)
        self.assertEqual(
            [row["hallmark"] for row in csv_rows], EXPECTED_HALLMARKS_ORDER
        )

        # Independent recomputation of per-hallmark hours & tasks from task_assignments
        assignments = alloc["task_assignments"]
        self.assertEqual(len(assignments), 235)
        totals = alloc["totals"]
        self.assertEqual(totals["site_count"], 9)
        self.assertEqual(totals["task_definition_count"], 62)
        self.assertEqual(totals["task_unit_count"], 235)
        self.assertEqual(totals["capability_count"], 30)
        self.assertEqual(totals["longevity_link_count"], 19)
        self.assertEqual(
            sum(_dec(a["demand_hours"]) for a in assignments),
            _dec(totals["total_demand_hours"]),
        )
        self.assertEqual(
            sum(_dec(a["automated_hours"]) for a in assignments),
            _dec(totals["automated_hours"]),
        )
        self.assertEqual(
            sum(_dec(a["crew_hours"]) for a in assignments),
            _dec(totals["crew_hours"]),
        )
        self.assertEqual(
            sum(_dec(a["unallocated_hours"]) for a in assignments),
            _dec(totals["unallocated_hours"]),
        )
        self.assertEqual(_dec(totals["total_demand_hours"]), Decimal("740.501"))
        self.assertEqual(_dec(totals["automated_hours"]), Decimal("292.8135"))
        self.assertEqual(_dec(totals["crew_hours"]), Decimal("447.6875"))
        self.assertEqual(_dec(totals["unallocated_hours"]), Decimal("0"))

        # Verify exact row-by-row JSON <-> CSV <-> task_assignments parity
        for jrow, crow in zip(json_rows, csv_rows):
            h = jrow["hallmark"]
            with self.subTest(hallmark=h):
                self.assertEqual(crow["hallmark"], h)
                self.assertEqual(crow["covered"], "true" if jrow["covered"] else "false")
                expected_research_covered = len(jrow["non_educational_repos"]) > 0
                self.assertEqual(
                    crow["research_covered"],
                    "true" if expected_research_covered else "false",
                )
                self.assertEqual(int(crow["repo_count"]), len(jrow["repos"]))
                self.assertEqual(_split_semicolon(crow["repos"]), jrow["repos"])
                self.assertEqual(
                    int(crow["non_educational_repo_count"]),
                    len(jrow["non_educational_repos"]),
                )
                self.assertEqual(
                    _split_semicolon(crow["non_educational_repos"]),
                    jrow["non_educational_repos"],
                )
                self.assertEqual(
                    _split_semicolon(crow["approaches"]), jrow["approaches"]
                )
                self.assertEqual(
                    _split_semicolon(crow["evidence_levels"]), jrow["evidence_levels"]
                )
                self.assertEqual(int(crow["link_count"]), len(jrow["link_ids"]))
                self.assertEqual(_split_semicolon(crow["link_ids"]), jrow["link_ids"])
                self.assertEqual(
                    int(crow["linked_task_count"]), len(jrow["linked_task_ids"])
                )
                self.assertEqual(
                    _split_semicolon(crow["linked_task_ids"]), jrow["linked_task_ids"]
                )
                self.assertEqual(crow["lab_hours_per_week"], jrow["lab_hours_per_week"])
                self.assertEqual(
                    crow["automated_hours_per_week"], jrow["automated_hours_per_week"]
                )
                self.assertEqual(
                    crow["crew_hours_per_week"], jrow["crew_hours_per_week"]
                )
                self.assertEqual(
                    crow["unallocated_hours_per_week"],
                    jrow["unallocated_hours_per_week"],
                )

                # Recompute directly from task_assignments
                matching = [a for a in assignments if h in a["longevity_hallmarks"]]
                self.assertEqual(
                    sorted({a["task_id"] for a in matching}), jrow["linked_task_ids"]
                )
                self.assertEqual(
                    sum((_dec(a["demand_hours"]) for a in matching), Decimal("0")),
                    _dec(jrow["lab_hours_per_week"]),
                )
                self.assertEqual(
                    sum((_dec(a["automated_hours"]) for a in matching), Decimal("0")),
                    _dec(jrow["automated_hours_per_week"]),
                )
                self.assertEqual(
                    sum((_dec(a["crew_hours"]) for a in matching), Decimal("0")),
                    _dec(jrow["crew_hours_per_week"]),
                )
                self.assertEqual(
                    sum((_dec(a["unallocated_hours"]) for a in matching), Decimal("0")),
                    _dec(jrow["unallocated_hours_per_week"]),
                )

        # Verify disjoint longevity-tagged portfolio task totals
        longevity_units = [a for a in assignments if a["longevity_hallmarks"]]
        self.assertEqual(len({a["task_id"] for a in longevity_units}), 20)
        self.assertEqual(
            sum(_dec(a["demand_hours"]) for a in longevity_units), Decimal("339.1075")
        )
        self.assertEqual(
            sum(_dec(a["automated_hours"]) for a in longevity_units), Decimal("108.92")
        )
        self.assertEqual(
            sum(_dec(a["crew_hours"]) for a in longevity_units), Decimal("230.1875")
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] == "S3_crew_judgement_only"
            ),
            Decimal("80.5"),
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] != "S3_crew_judgement_only"
            ),
            Decimal("149.6875"),
        )

    def test_humanoid_skill_gaps_and_longevity_synergy_invariants(self) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        gaps = alloc["humanoid_skill_gaps"]
        self.assertEqual(
            _dec(gaps["unique_s2_and_below_crew_and_unallocated_hours_per_week"]),
            Decimal("330.1875"),
        )

        by_skill = {g["skill_id"]: g for g in gaps["ranked_gaps"]}
        expected_longevity_gaps = {
            "instrument_operation": (1, Decimal("152.1875"), 5, Decimal("93.6875")),
            "liquid_handling": (2, Decimal("81"), 2, Decimal("45")),
            "data_review_evidence": (4, Decimal("35"), 2, Decimal("35")),
            "sterile_technique": (6, Decimal("21"), 1, Decimal("21")),
        }

        all_longevity_gap_tids: set[str] = set()
        for skill_id, (rank, total_h, lcount, lhours) in expected_longevity_gaps.items():
            with self.subTest(skill_id=skill_id):
                entry = by_skill[skill_id]
                self.assertEqual(entry["rank"], rank)
                self.assertEqual(
                    _dec(entry["crew_and_unallocated_hours_per_week"]), total_h
                )
                self.assertEqual(entry["longevity_linked_task_count"], lcount)
                self.assertEqual(len(entry["longevity_linked_task_ids"]), lcount)
                tids = set(entry["longevity_linked_task_ids"])
                all_longevity_gap_tids.update(tids)

                recomputed_lhours = sum(
                    (
                        _dec(a["crew_hours"]) + _dec(a["unallocated_hours"])
                        for a in alloc["task_assignments"]
                        if a["task_id"] in tids and a["site_id"] in entry["sites"]
                    ),
                    Decimal("0"),
                )
                self.assertEqual(recomputed_lhours, lhours)

        # Unique disjoint longevity-linked bio-lab crew hours across those 8 gap tasks
        self.assertEqual(len(all_longevity_gap_tids), 8)
        disjoint_lhours = sum(
            (
                _dec(a["crew_hours"]) + _dec(a["unallocated_hours"])
                for a in alloc["task_assignments"]
                if a["task_id"] in all_longevity_gap_tids
            ),
            Decimal("0"),
        )
        self.assertEqual(disjoint_lhours, Decimal("149.6875"))

        # Confirm settlement-002 robot-hour crosscheck exceeds flags
        xcheck = {row["site_id"]: row for row in alloc["settlement_002_crosscheck"]}
        self.assertEqual(
            xcheck["earth-subsurface"]["status"], "exceeds_settlement_002_surplus"
        )
        self.assertEqual(
            xcheck["orbital-station"]["status"], "exceeds_settlement_002_surplus"
        )

    def test_roadmap_provenance_summary_and_doc_content_pins(self) -> None:
        roadmap = ROADMAP_PATH.read_text(encoding="utf-8")
        provenance = PROVENANCE_PATH.read_text(encoding="utf-8")
        summary = SUMMARY_PATH.read_text(encoding="utf-8")
        doc_s003 = DOC_S003_PATH.read_text(encoding="utf-8")

        for label, text in (
            ("ROADMAP.md", roadmap),
            ("PROVENANCE.md", provenance),
            ("SUMMARY.md", summary),
        ):
            self.assertNotIn("\r", text, f"CR found in {label}")

        # ROADMAP.md must include citation, framing, all 12 hallmarks, all 19 link_ids,
        # gaps, humanoid skill-gap metrics, and all 5 non-wave link-only pointers.
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        all_link_ids = sorted(
            {
                lid
                for h in alloc["longevity_coverage"]["hallmarks"]
                for lid in h["link_ids"]
            }
        )
        self.assertEqual(len(all_link_ids), 19)

        self.assertIn("eternal youth", roadmap.lower())
        self.assertIn("eternal youth", provenance.lower())
        self.assertIn("eternal youth", summary.lower())

        required_roadmap = [
            "long-term research aspiration",
            "López-Otín",
            EXPECTED_CITATION_DOI,
            "BG-001..015",
            "not_assessed",
            "exploratory_deferred",
            "R0",
            "not_established_by_this_tool",
            "confirmatory_claim_allowed",
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_COVERAGE_CSV_SHA256,
            "Tier 1",
            "Tier 2",
            "Tier 3",
            "instrument_operation",
            "152.1875",
            "liquid_handling",
            "81",
            "data_review_evidence",
            "35",
            "sterile_technique",
            "21",
            "149.6875",
            "330.1875",
            "80.5",
            "exceeds_settlement_002_surplus",
            "non-wave",
            "link-only",
            *EXPECTED_HALLMARKS_ORDER,
            *all_link_ids,
            *EXPECTED_LINK_ONLY_SIBLINGS,
        ]
        for token in required_roadmap:
            with self.subTest(doc="ROADMAP.md", token=token):
                self.assertIn(token, roadmap)

        # PROVENANCE.md must record hub commit, vendored/upstream digests,
        # citation, and non-modification of tools/data/research-progress.json.
        required_provenance = [
            "habitat-resource-sandbox",
            "agy/settlement-003",
            PINNED_HUB_COMMIT_FULL,
            PINNED_HUB_COMMIT_SHORT,
            PINNED_LOCAL_PHASE2_COMMIT,
            "292,932",
            PINNED_ALLOCATION_SHA256,
            "6,740",
            PINNED_COVERAGE_CSV_SHA256,
            PINNED_SCENARIO_S003_SHA256,
            PINNED_REGEN_S003_CONTRIB_SHA256,
            PINNED_BASE_BALANCE_S002_SHA256,
            EXPECTED_CITATION_DOI,
            "tools/data/research-progress.json",
            "29/29",
            "BG-001..015",
            "not_assessed",
            "exploratory_deferred",
            "not_established_by_this_tool",
            "tests/test_public_desk.py",
        ]
        for token in required_provenance:
            with self.subTest(doc="PROVENANCE.md", token=token):
                self.assertIn(token, provenance)

        # SUMMARY.md must summarize pins, citation, tiers, humanoid gaps,
        # link-only pointers, and untouched Desk catalog.
        required_summary = [
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_COVERAGE_CSV_SHA256,
            PINNED_SCENARIO_S003_SHA256,
            PINNED_REGEN_S003_CONTRIB_SHA256,
            EXPECTED_CITATION_DOI,
            "eternal youth",
            "11/12",
            "7/12",
            "dysbiosis",
            "telomere_attrition",
            "loss_of_proteostasis",
            "disabled_macroautophagy",
            "chronic_inflammation",
            "instrument_operation",
            "152.1875",
            "liquid_handling",
            "data_review_evidence",
            "sterile_technique",
            "149.6875",
            "tools/data/research-progress.json",
            "29/29",
            "ROADMAP.md",
            "PROVENANCE.md",
            *EXPECTED_LINK_ONLY_SIBLINGS,
        ]
        for token in required_summary:
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

        # docs/settlement-003.md additive pointer check
        self.assertIn("studies/settlement-003-longevity-roadmap-2026-12-01/", doc_s003)
        self.assertIn("tests/test_settlement_003_roadmap.py", doc_s003)
        self.assertIn(PINNED_HUB_COMMIT_SHORT, doc_s003)

    def test_research_desk_catalog_remains_29_of_29_bytes_verified(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            rc = progress.main([], repo_root=ROOT)
        self.assertEqual(rc, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["entry_count"], 29)
        self.assertEqual(report["available_entry_count"], 29)
        self.assertEqual(report["bytes_verified_entry_count"], 29)
        self.assertEqual(report["unavailable_entry_count"], 0)
        self.assertEqual(report["artifact_failures"], {})
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertIs(report["confirmatory_claim_allowed"], False)

        desk = progress.catalog(ROOT)
        self.assertEqual(desk["count"], 29)
        self.assertEqual(
            sum(card["artifact_integrity"]["declared"] for card in desk["updates"]), 52
        )


if __name__ == "__main__":
    unittest.main()
