"""Tests pinning the vendored settlement-004 Phase 3 allocation and Phase 4 longevity evidence-depth roadmap study."""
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

STUDY_DIR = ROOT / "studies" / "settlement-004-longevity-evidence-depth-2026-12-01"
ALLOCATION_PATH = STUDY_DIR / "allocation.json"
COVERAGE_CSV_PATH = STUDY_DIR / "longevity-coverage.csv"
COUNTERFACTUAL_CSV_PATH = STUDY_DIR / "counterfactual-cap-inc.csv"
ROADMAP_PATH = STUDY_DIR / "ROADMAP.md"
PROVENANCE_PATH = STUDY_DIR / "PROVENANCE.md"
SUMMARY_PATH = STUDY_DIR / "SUMMARY.md"
DOC_S004_PATH = ROOT / "docs" / "settlement-004.md"

PINNED_HUB_COMMIT_FULL = "6bc049174d0225c6b8f4c5d6b484337808920c3a"
PINNED_HUB_COMMIT_SHORT = "6bc04917"
PINNED_LOCAL_PHASE2_COMMIT_FULL = "f2b30cd747134cbc744ecee32edd82e2d5cd8607"
PINNED_LOCAL_PHASE2_COMMIT_SHORT = "f2b30cd7"

PINNED_ALLOCATION_BYTES = 475173
PINNED_ALLOCATION_SHA256 = (
    "2ac77b6595e4fc3edaa0bf9a10736ccd14cf9977479bf31e48377c2fe329f90f"
)
PINNED_COVERAGE_CSV_BYTES = 13876
PINNED_COVERAGE_CSV_SHA256 = (
    "50fe6c5a7379c5803c39717cc62bdc82ba320baa7fa91c711a2320b43b892a86"
)
PINNED_COUNTERFACTUAL_CSV_BYTES = 6279
PINNED_COUNTERFACTUAL_CSV_SHA256 = (
    "dda2488f7ee05d3e9878482934e469fc5c8245400f486cda65e166008ebf0776"
)

PINNED_SCENARIO_S004_SHA256 = (
    "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
)
PINNED_CONTRACT_S004_SHA256 = (
    "79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47"
)
PINNED_REGEN_S004_CONTRIB_SHA256 = (
    "d3c716580c395eec6f7feabb4fe6b568e0f4b36175f162269b2c322bf72e3d5a"
)
PINNED_SCENARIO_S003_SHA256 = (
    "c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6"
)
PINNED_ALLOCATION_S003_SHA256 = (
    "03122bf6e83c49f1d98fe61b181196f859a70617f59e6a5668a1f9b4c1a41fac"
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
EXPECTED_THIN_HALLMARKS = [
    "telomere_attrition",
    "epigenetic_alterations",
    "loss_of_proteostasis",
    "disabled_macroautophagy",
    "deregulated_nutrient_sensing",
    "chronic_inflammation",
    "dysbiosis",
]
EXPECTED_HALLMARK_DEPTH_AND_THIN = {
    "genomic_instability": ("E3_in_vivo_model", False, 3),
    "telomere_attrition": ("E0_hypothesis_or_slogan", True, 1),
    "epigenetic_alterations": ("E1_in_vitro_or_correlative", True, 2),
    "loss_of_proteostasis": ("E0_hypothesis_or_slogan", True, 1),
    "disabled_macroautophagy": ("E3_in_vivo_model", True, 1),
    "deregulated_nutrient_sensing": ("E3_in_vivo_model", True, 2),
    "mitochondrial_dysfunction": ("E3_in_vivo_model", False, 6),
    "cellular_senescence": ("E3_in_vivo_model", False, 6),
    "stem_cell_exhaustion": ("E3_in_vivo_model", False, 6),
    "altered_intercellular_communication": ("E2_target_engagement", False, 5),
    "chronic_inflammation": ("E3_in_vivo_model", True, 2),
    "dysbiosis": ("E3_in_vivo_model", True, 1),
}
EXPECTED_DEPTH_GRADES = [
    "E4_human_or_lifespan",
    "E3_in_vivo_model",
    "E2_target_engagement",
    "E1_in_vitro_or_correlative",
    "E0_hypothesis_or_slogan",
    "in_silico_or_synthetic_only",
    "curriculum_only",
]
EXPECTED_NEW_LONGEVITY_REPOS = [
    "anagen",
    "geroscience-compound-atlas",
    "regen-benchmark-kit",
    "senescence-module-score",
    "senolytic-likeness-screen",
]
EXPECTED_SCENARIO_NAMES = [
    "baseline_r0",
    "post_cap_inc_same_fleet",
    "post_cap_inc_with_fleet_relief",
]
EXPECTED_CREWED_HABITATS = [
    "earth-subsurface",
    "moon-subsurface",
    "mars-subsurface",
    "earth-underwater",
    "orbital-station",
    "sky-island",
]
EXPECTED_LOPEZ_OTIN_DOI = "10.1016/j.cell.2022.11.001"
EXPECTED_SAUL_SENMAYO_DOI = "10.1038/s41467-022-32552-1"


def _dec(value: object) -> Decimal:
    return Decimal(str(value))


def _split_semicolon(field: str) -> list[str]:
    return [item for item in field.split(";") if item]


class Settlement004RoadmapTests(unittest.TestCase):
    def test_vendored_phase3_inputs_match_byte_and_sha256_pins(self) -> None:
        alloc_raw = ALLOCATION_PATH.read_bytes()
        self.assertEqual(len(alloc_raw), PINNED_ALLOCATION_BYTES)
        self.assertEqual(
            hashlib.sha256(alloc_raw).hexdigest(), PINNED_ALLOCATION_SHA256
        )
        self.assertNotIn(b"\r", alloc_raw)

        alloc_obj = json.loads(alloc_raw.decode("utf-8"))
        canonical = (
            json.dumps(alloc_obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.assertEqual(alloc_raw, canonical)

        cov_raw = COVERAGE_CSV_PATH.read_bytes()
        self.assertEqual(len(cov_raw), PINNED_COVERAGE_CSV_BYTES)
        self.assertEqual(
            hashlib.sha256(cov_raw).hexdigest(), PINNED_COVERAGE_CSV_SHA256
        )
        self.assertNotIn(b"\r", cov_raw)

        cf_raw = COUNTERFACTUAL_CSV_PATH.read_bytes()
        self.assertEqual(len(cf_raw), PINNED_COUNTERFACTUAL_CSV_BYTES)
        self.assertEqual(
            hashlib.sha256(cf_raw).hexdigest(), PINNED_COUNTERFACTUAL_CSV_SHA256
        )
        self.assertNotIn(b"\r", cf_raw)

    def test_allocation_cross_pins_local_scenario_contribution_and_upstream_waves(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))

        self.assertEqual(alloc["schema"], "settlement-operations-allocation/2")
        self.assertEqual(alloc["scenario_id"], "settlement-004")
        self.assertEqual(alloc["horizon"], "week")
        self.assertEqual(alloc["sustainability"], "not_assessed")
        self.assertIs(alloc["physical_flight_ready"], False)
        self.assertIs(alloc["habitability_assessed"], False)
        self.assertEqual(alloc["scenario_sha256"], PINNED_SCENARIO_S004_SHA256)

        local_scenario = (
            ROOT / "examples" / "settlement-004" / "scenario.json"
        ).read_bytes()
        self.assertEqual(
            hashlib.sha256(local_scenario).hexdigest(), PINNED_SCENARIO_S004_SHA256
        )
        local_contract = (ROOT / "tools" / "settlement_004_contract.py").read_bytes()
        self.assertEqual(
            hashlib.sha256(local_contract).hexdigest(), PINNED_CONTRACT_S004_SHA256
        )

        # Cross-pin all 20 contributions including regen-workbench & 5 new longevity repos
        self.assertEqual(alloc["contribution_count"], 20)
        self.assertEqual(len(alloc["contributions"]), 20)
        by_repo = {c["repo"]: c for c in alloc["contributions"]}
        for repo in EXPECTED_NEW_LONGEVITY_REPOS:
            self.assertIn(repo, by_repo)
        self.assertEqual(by_repo["regen-benchmark-kit"]["longevity_link_count"], 0)
        self.assertEqual(
            by_repo["geroscience-compound-atlas"]["longevity_link_count"], 11
        )
        self.assertEqual(by_repo["senescence-module-score"]["longevity_link_count"], 2)
        self.assertEqual(
            by_repo["senolytic-likeness-screen"]["longevity_link_count"], 1
        )
        self.assertEqual(by_repo["anagen"]["longevity_link_count"], 2)

        regen_entry = by_repo["regen-workbench"]
        local_contrib = (
            ROOT / "examples" / "settlement-004" / "operations-contribution.json"
        ).read_bytes()
        self.assertEqual(regen_entry["sha256"], PINNED_REGEN_S004_CONTRIB_SHA256)
        self.assertEqual(
            regen_entry["sha256"], hashlib.sha256(local_contrib).hexdigest()
        )
        self.assertEqual(regen_entry["bytes"], len(local_contrib))
        self.assertEqual(regen_entry["zone_id"], "medical-research")
        self.assertEqual(regen_entry["capability_count"], 1)
        self.assertEqual(regen_entry["task_count"], 2)
        self.assertEqual(regen_entry["longevity_link_count"], 6)

        # Cross-pin upstream settlement-003 scenario + allocation
        base_scen = alloc["base_scenario"]
        self.assertEqual(base_scen["scenario_id"], "settlement-003")
        self.assertEqual(base_scen["sha256"], PINNED_SCENARIO_S003_SHA256)
        self.assertEqual(
            base_scen["allocation_sha256"], PINNED_ALLOCATION_S003_SHA256
        )
        self.assertEqual(
            hashlib.sha256(
                (ROOT / "examples" / "settlement-003" / "scenario.json").read_bytes()
            ).hexdigest(),
            PINNED_SCENARIO_S003_SHA256,
        )
        self.assertEqual(
            hashlib.sha256(
                (
                    ROOT
                    / "studies"
                    / "settlement-003-longevity-roadmap-2026-12-01"
                    / "allocation.json"
                ).read_bytes()
            ).hexdigest(),
            PINNED_ALLOCATION_S003_SHA256,
        )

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

    def test_allocation_and_longevity_coverage_csv_consistency_depth_and_zero_e4(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        lc = alloc["longevity_coverage"]

        self.assertIn(EXPECTED_LOPEZ_OTIN_DOI, lc["hallmarks_citation"])
        self.assertEqual(lc["covered_hallmark_count"], 12)
        self.assertEqual(lc["research_covered_hallmark_count"], 12)
        self.assertEqual(lc["uncovered_hallmarks"], [])
        self.assertEqual(lc["research_uncovered_hallmarks"], [])
        self.assertEqual(lc["e4_claimed_hallmarks"], [])
        self.assertEqual(lc["thin_evidence_hallmark_count"], 7)
        self.assertEqual(lc["thin_evidence_hallmarks"], EXPECTED_THIN_HALLMARKS)
        self.assertEqual(lc["evidence_depth_grades"], EXPECTED_DEPTH_GRADES)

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

        # Independent recomputation of portfolio totals from task_assignments
        assignments = alloc["task_assignments"]
        self.assertEqual(len(assignments), 341)
        totals = alloc["totals"]
        self.assertEqual(totals["site_count"], 9)
        self.assertEqual(totals["task_definition_count"], 88)
        self.assertEqual(totals["task_unit_count"], 341)
        self.assertEqual(totals["capability_count"], 32)
        self.assertEqual(totals["longevity_link_count"], 35)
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
        self.assertEqual(_dec(totals["total_demand_hours"]), Decimal("911.079854"))
        self.assertEqual(_dec(totals["automated_hours"]), Decimal("401.392354"))
        self.assertEqual(_dec(totals["crew_hours"]), Decimal("509.6875"))
        self.assertEqual(_dec(totals["unallocated_hours"]), Decimal("0"))

        # Exact row-by-row JSON <-> CSV <-> task_assignments parity across all 12 hallmarks
        for jrow, crow in zip(json_rows, csv_rows):
            h = jrow["hallmark"]
            exp_depth, exp_thin, exp_non_ed = EXPECTED_HALLMARK_DEPTH_AND_THIN[h]
            with self.subTest(hallmark=h):
                self.assertEqual(crow["hallmark"], h)
                self.assertIs(jrow["covered"], True)
                self.assertIs(jrow["research_covered"], True)
                self.assertEqual(crow["covered"], "true")
                self.assertEqual(crow["research_covered"], "true")

                # Strict zero-E4 check across both JSON and CSV
                self.assertNotEqual(
                    jrow["highest_evidence_depth"], "E4_human_or_lifespan"
                )
                self.assertNotEqual(
                    jrow["highest_research_evidence_depth"], "E4_human_or_lifespan"
                )
                self.assertNotIn("E4_human_or_lifespan", jrow["evidence_depths"])
                self.assertEqual(
                    jrow["evidence_depth_counts"]["E4_human_or_lifespan"], 0
                )
                self.assertEqual(int(crow["depth_count_E4_human_or_lifespan"]), 0)

                # Depth & thin-evidence pins
                self.assertEqual(jrow["highest_research_evidence_depth"], exp_depth)
                self.assertEqual(crow["highest_research_evidence_depth"], exp_depth)
                self.assertEqual(
                    crow["highest_evidence_depth"], jrow["highest_evidence_depth"]
                )
                self.assertIs(jrow["thin_evidence_flag"], exp_thin)
                self.assertEqual(
                    crow["thin_evidence_flag"], "true" if exp_thin else "false"
                )
                self.assertEqual(
                    crow["thin_evidence_reason"], jrow["thin_evidence_reason"]
                )
                self.assertEqual(jrow["non_educational_link_count"], exp_non_ed)
                self.assertEqual(int(crow["non_educational_link_count"]), exp_non_ed)

                # All 7 depth counts match verbatim
                for grade in EXPECTED_DEPTH_GRADES:
                    self.assertEqual(
                        int(crow[f"depth_count_{grade}"]),
                        jrow["evidence_depth_counts"][grade],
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
                self.assertEqual(
                    _split_semicolon(crow["evidence_depths"]), jrow["evidence_depths"]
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

                # Recompute hours & task IDs directly from task_assignments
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

        # Verify disjoint unique longevity-tagged task portfolio totals
        longevity_units = [a for a in assignments if a["longevity_hallmarks"]]
        self.assertEqual(len({a["task_id"] for a in longevity_units}), 33)
        self.assertEqual(
            sum(_dec(a["demand_hours"]) for a in longevity_units), Decimal("453.4275")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_task_hours_per_week"]), Decimal("453.4275")
        )
        self.assertEqual(
            sum(_dec(a["automated_hours"]) for a in longevity_units), Decimal("185.24")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_automated_hours_per_week"]), Decimal("185.24")
        )
        self.assertEqual(
            sum(_dec(a["crew_hours"]) for a in longevity_units), Decimal("268.1875")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_crew_hours_per_week"]), Decimal("268.1875")
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] == "S3_crew_judgement_only"
            ),
            Decimal("118.5"),
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] != "S3_crew_judgement_only"
            ),
            Decimal("149.6875"),
        )
        self.assertEqual(
            _dec(lc["unique_longevity_s2_or_lower_crew_hours_per_week"]),
            Decimal("149.6875"),
        )

    def test_counterfactual_cap_inc_json_csv_parity_saturation_and_r0_caveats(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        cf = alloc["counterfactual_cap_inc_simulation"]

        # Strict simulation-only / R0 / sterile_fluid_path=false boundary flags
        self.assertIs(cf["counterfactual_simulation_only"], True)
        self.assertEqual(cf["readiness"], "R0")
        self.assertIs(cf["physical_operation_authorized"], False)
        self.assertIs(cf["sterile_fluid_path"], False)
        self.assertEqual(cf["gates_status"], "BG-001..015 UNRESOLVED")

        scenarios = cf["scenarios"]
        self.assertEqual(
            [s["scenario_name"] for s in scenarios], EXPECTED_SCENARIO_NAMES
        )

        with COUNTERFACTUAL_CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))

        # 3 scenarios x (9 sites + 1 PORTFOLIO_TOTAL) = 30 rows
        self.assertEqual(len(csv_rows), 30)
        by_key = {(r["scenario_name"], r["site_id"]): r for r in csv_rows}
        self.assertEqual(len(by_key), 30)

        for sc in scenarios:
            name = sc["scenario_name"]
            # Check all 9 site rows verbatim
            self.assertEqual(len(sc["sites"]), 9)
            for s in sc["sites"]:
                row = by_key[(name, s["site_id"])]
                with self.subTest(scenario=name, site=s["site_id"]):
                    self.assertEqual(row["tier"], s["tier"])
                    self.assertEqual(row["total_demand_hours"], s["total_demand_hours"])
                    self.assertEqual(row["automated_hours"], s["automated_hours"])
                    self.assertEqual(row["crew_hours"], s["crew_hours"])
                    self.assertEqual(row["unallocated_hours"], s["unallocated_hours"])
                    self.assertEqual(
                        row["automation_fraction"], s["automation_fraction"]
                    )
                    self.assertEqual(
                        row["humanoid_capacity_hours"], s["humanoid_capacity_hours"]
                    )
                    self.assertEqual(
                        row["humanoid_allocated_hours"], s["humanoid_allocated_hours"]
                    )
                    self.assertEqual(
                        row["humanoid_remaining_hours"], s["humanoid_remaining_hours"]
                    )
                    self.assertEqual(
                        row["humanoid_saturated"],
                        "true" if s["humanoid_saturated"] else "false",
                    )
                    self.assertEqual(
                        row["crew_hours_freed_vs_baseline"],
                        s["crew_hours_freed_vs_baseline"],
                    )
                    self.assertEqual(
                        row["unique_longevity_demand_hours"],
                        s["unique_longevity_demand_hours"],
                    )
                    self.assertEqual(
                        row["unique_longevity_automated_hours"],
                        s["unique_longevity_automated_hours"],
                    )
                    self.assertEqual(
                        row["unique_longevity_crew_hours"],
                        s["unique_longevity_crew_hours"],
                    )
                    self.assertEqual(
                        row["unique_longevity_automation_fraction"],
                        s["unique_longevity_automation_fraction"],
                    )
                    self.assertEqual(row["counterfactual_simulation_only"], "true")
                    self.assertEqual(row["readiness"], "R0")
                    self.assertEqual(row["physical_operation_authorized"], "false")
                    self.assertEqual(row["sterile_fluid_path"], "false")
                    self.assertEqual(row["gates_status"], "BG-001..015 UNRESOLVED")

            # Check PORTFOLIO_TOTAL row verbatim
            port = sc["portfolio"]
            prow = by_key[(name, "PORTFOLIO_TOTAL")]
            with self.subTest(scenario=name, site="PORTFOLIO_TOTAL"):
                self.assertEqual(prow["tier"], "portfolio_total")
                self.assertEqual(prow["total_demand_hours"], port["total_demand_hours"])
                self.assertEqual(prow["automated_hours"], port["automated_hours"])
                self.assertEqual(prow["crew_hours"], port["crew_hours"])
                self.assertEqual(prow["unallocated_hours"], port["unallocated_hours"])
                self.assertEqual(
                    prow["automation_fraction"], port["automation_fraction"]
                )
                self.assertEqual(
                    prow["humanoid_capacity_hours"], port["humanoid_capacity_hours"]
                )
                self.assertEqual(
                    prow["humanoid_allocated_hours"], port["humanoid_allocated_hours"]
                )
                self.assertEqual(
                    prow["humanoid_remaining_hours"], port["humanoid_remaining_hours"]
                )
                self.assertEqual(prow["humanoid_saturated"], "n/a")
                self.assertEqual(
                    prow["crew_hours_freed_vs_baseline"],
                    port["crew_hours_freed_vs_baseline"],
                )
                self.assertEqual(
                    prow["unique_longevity_demand_hours"],
                    port["unique_longevity_demand_hours"],
                )
                self.assertEqual(
                    prow["unique_longevity_automated_hours"],
                    port["unique_longevity_automated_hours"],
                )
                self.assertEqual(
                    prow["unique_longevity_crew_hours"],
                    port["unique_longevity_crew_hours"],
                )
                self.assertEqual(
                    prow["unique_longevity_automation_fraction"],
                    port["unique_longevity_automation_fraction"],
                )
                self.assertEqual(prow["counterfactual_simulation_only"], "true")
                self.assertEqual(prow["readiness"], "R0")
                self.assertEqual(prow["physical_operation_authorized"], "false")
                self.assertEqual(prow["sterile_fluid_path"], "false")
                self.assertEqual(prow["gates_status"], "BG-001..015 UNRESOLVED")

        # Verify exact unique longevity automation trajectory & habitat saturation dynamics
        by_sc = {s["scenario_name"]: s for s in scenarios}
        self.assertEqual(
            by_sc["baseline_r0"]["portfolio"]["unique_longevity_automation_fraction"],
            "0.408533",
        )
        self.assertEqual(
            [
                s["site_id"]
                for s in by_sc["baseline_r0"]["sites"]
                if s["humanoid_saturated"]
            ],
            [],
        )

        self.assertEqual(
            by_sc["post_cap_inc_same_fleet"]["portfolio"][
                "unique_longevity_automation_fraction"
            ],
            "0.638338",
        )
        self.assertEqual(
            [
                s["site_id"]
                for s in by_sc["post_cap_inc_same_fleet"]["sites"]
                if s["humanoid_saturated"]
            ],
            EXPECTED_CREWED_HABITATS,
        )

        self.assertEqual(
            by_sc["post_cap_inc_with_fleet_relief"]["portfolio"][
                "unique_longevity_automation_fraction"
            ],
            "0.728044",
        )
        self.assertEqual(
            [
                s["site_id"]
                for s in by_sc["post_cap_inc_with_fleet_relief"]["sites"]
                if s["humanoid_saturated"]
            ],
            ["orbital-station"],
        )
        self.assertEqual(
            _dec(
                by_sc["post_cap_inc_with_fleet_relief"]["portfolio"][
                    "unique_longevity_crew_hours_freed_vs_baseline"
                ]
            ),
            Decimal("144.875"),
        )
        self.assertEqual(
            _dec(
                by_sc["post_cap_inc_with_fleet_relief"]["portfolio"][
                    "unique_longevity_s2_or_lower_crew_hours"
                ]
            ),
            Decimal("4.8125"),
        )

    def test_humanoid_skill_gaps_and_settlement_002_crosscheck_invariants(self) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        gaps = alloc["humanoid_skill_gaps"]
        self.assertEqual(
            _dec(gaps["unique_s2_and_below_crew_and_unallocated_hours_per_week"]),
            Decimal("345.1875"),
        )
        self.assertEqual(
            _dec(gaps["non_disjoint_gap_sum_hours_per_week"]),
            Decimal("392.1875"),
        )

        by_skill = {g["skill_id"]: g for g in gaps["ranked_gaps"]}
        expected_longevity_gaps = {
            "instrument_operation": (1, Decimal("156.1875"), 5, Decimal("93.6875")),
            "liquid_handling": (2, Decimal("89"), 2, Decimal("45")),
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
        doc_s004 = DOC_S004_PATH.read_text(encoding="utf-8")

        for label, text in (
            ("ROADMAP.md", roadmap),
            ("PROVENANCE.md", provenance),
            ("SUMMARY.md", summary),
            ("docs/settlement-004.md", doc_s004),
        ):
            self.assertNotIn("\r", text, f"CR found in {label}")

        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        all_link_ids = sorted(
            {
                lid
                for h in alloc["longevity_coverage"]["hallmarks"]
                for lid in h["link_ids"]
            }
        )
        self.assertEqual(len(all_link_ids), 35)
        all_repo_names = sorted(c["repo"] for c in alloc["contributions"])
        self.assertEqual(len(all_repo_names), 20)

        self.assertIn("eternal youth", roadmap.lower())
        self.assertIn("eternal youth", provenance.lower())
        self.assertIn("eternal youth", summary.lower())

        required_roadmap = [
            "long-term research aspiration",
            "López-Otín",
            EXPECTED_LOPEZ_OTIN_DOI,
            "Saul et al.",
            EXPECTED_SAUL_SENMAYO_DOI,
            "BG-001..015",
            "not_assessed",
            "comparative_transit_ledger",
            "physical_flight_ready=false",
            "habitability_assessed=false",
            "R0",
            "sterile_fluid_path=false",
            "counterfactual_simulation_only=true",
            "not_established_by_this_tool",
            "confirmatory_claim_allowed",
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_COVERAGE_CSV_SHA256,
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            "12/12",
            "7/12",
            "0/12",
            "E4_human_or_lifespan",
            "Priority 1",
            "Priority 2",
            "Priority 3",
            "0/2",
            "clocks ≠ functional",
            "acarbose",
            "GSE268487",
            "40.85%",
            "0.408533",
            "63.83%",
            "0.638338",
            "72.80%",
            "0.728044",
            "baseline_r0",
            "post_cap_inc_same_fleet",
            "post_cap_inc_with_fleet_relief",
            "118.5",
            "149.6875",
            "144.875",
            "4.8125",
            "exceeds_settlement_002_surplus",
            *EXPECTED_HALLMARKS_ORDER,
            *all_link_ids,
            *all_repo_names,
        ]
        for token in required_roadmap:
            with self.subTest(doc="ROADMAP.md", token=token):
                self.assertIn(token, roadmap)

        required_provenance = [
            "habitat-resource-sandbox",
            "agy/settlement-004",
            PINNED_HUB_COMMIT_FULL,
            PINNED_HUB_COMMIT_SHORT,
            PINNED_LOCAL_PHASE2_COMMIT_FULL,
            PINNED_LOCAL_PHASE2_COMMIT_SHORT,
            "475,173",
            PINNED_ALLOCATION_SHA256,
            "13,876",
            PINNED_COVERAGE_CSV_SHA256,
            "6,279",
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            PINNED_SCENARIO_S004_SHA256,
            PINNED_CONTRACT_S004_SHA256,
            PINNED_REGEN_S004_CONTRIB_SHA256,
            PINNED_SCENARIO_S003_SHA256,
            PINNED_ALLOCATION_S003_SHA256,
            PINNED_BASE_BALANCE_S002_SHA256,
            EXPECTED_LOPEZ_OTIN_DOI,
            EXPECTED_SAUL_SENMAYO_DOI,
            "tools/data/research-progress.json",
            "29/29",
            "BG-001..015",
            "not_assessed",
            "sterile_fluid_path=false",
            "not_established_by_this_tool",
            "tests/test_public_desk.py",
            *all_repo_names,
        ]
        for token in required_provenance:
            with self.subTest(doc="PROVENANCE.md", token=token):
                self.assertIn(token, provenance)

        required_summary = [
            PINNED_HUB_COMMIT_FULL,
            PINNED_LOCAL_PHASE2_COMMIT_SHORT,
            PINNED_ALLOCATION_SHA256,
            PINNED_COVERAGE_CSV_SHA256,
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            PINNED_SCENARIO_S004_SHA256,
            PINNED_REGEN_S004_CONTRIB_SHA256,
            EXPECTED_LOPEZ_OTIN_DOI,
            EXPECTED_SAUL_SENMAYO_DOI,
            "long-term research aspiration",
            "12/12",
            "7/12",
            "0/12",
            "E4_human_or_lifespan",
            "telomere_attrition",
            "loss_of_proteostasis",
            "epigenetic_alterations",
            "dysbiosis",
            "disabled_macroautophagy",
            "deregulated_nutrient_sensing",
            "chronic_inflammation",
            "GSE268487",
            "40.85%",
            "63.83%",
            "72.80%",
            "sterile_fluid_path=false",
            "tools/data/research-progress.json",
            "29/29",
            "ROADMAP.md",
            "PROVENANCE.md",
            *EXPECTED_NEW_LONGEVITY_REPOS,
        ]
        for token in required_summary:
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

        # docs/settlement-004.md additive pointer check
        self.assertIn(
            "studies/settlement-004-longevity-evidence-depth-2026-12-01/", doc_s004
        )
        self.assertIn("tests/test_settlement_004_roadmap.py", doc_s004)
        self.assertIn(PINNED_HUB_COMMIT_SHORT, doc_s004)
        self.assertIn("counterfactual-cap-inc.csv", doc_s004)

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
