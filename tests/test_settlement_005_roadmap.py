"""Tests pinning the vendored settlement-005 Phase 3 allocation and Phase 4.4 longevity evidence-depth roadmap study."""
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

STUDY_DIR = ROOT / "studies" / "settlement-005-longevity-evidence-depth-2026-12-02"
ALLOCATION_PATH = STUDY_DIR / "allocation.json"
COVERAGE_CSV_PATH = STUDY_DIR / "longevity-coverage.csv"
COUNTERFACTUAL_CSV_PATH = STUDY_DIR / "counterfactual-cap-inc.csv"
ENERGY_THERMAL_CSV_PATH = STUDY_DIR / "energy-thermal-overlay.csv"
ROADMAP_PATH = STUDY_DIR / "ROADMAP.md"
PROVENANCE_PATH = STUDY_DIR / "PROVENANCE.md"
SUMMARY_PATH = STUDY_DIR / "SUMMARY.md"

PINNED_HUB_COMMIT_FULL = "77cce813e8e77cc1556fadc1c169bbdbab8464cf"
PINNED_HUB_COMMIT_SHORT = "77cce813"
PINNED_LOCAL_PHASE2_COMMIT_FULL = "7e810d479a366d9d286de4d89ec922292e7ea11c"
PINNED_LOCAL_PHASE2_COMMIT_SHORT = "7e810d47"

PINNED_ALLOCATION_BYTES = 1468270
PINNED_ALLOCATION_SHA256 = (
    "9fb0aadcd290c60f155ef4da096dcb9b797b63fb6bf743c3ead6e6d26f18d178"
)
PINNED_COVERAGE_CSV_BYTES = 12990
PINNED_COVERAGE_CSV_SHA256 = (
    "1f3e23633b55df264e8c5c1dd777913d514c9b32d3394ad0c54a3a315c875bd6"
)
PINNED_COUNTERFACTUAL_CSV_BYTES = 9175
PINNED_COUNTERFACTUAL_CSV_SHA256 = (
    "2bdaa2ff855fbb68b980bcdedbb961bbfa1a27d60372391f6ccf218fec711ba4"
)
PINNED_ENERGY_THERMAL_CSV_BYTES = 4311
PINNED_ENERGY_THERMAL_CSV_SHA256 = (
    "ddea3d440b0652ba734f93030590a1f3311d415f5f1f3940abb4d1ea7c190df3"
)

PINNED_SCENARIO_S005_SHA256 = (
    "0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217"
)
PINNED_CONTRACT_S005_SHA256 = (
    "e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607"
)
PINNED_CONTRIB_SCRIPT_S005_SHA256 = (
    "4cff67b4b57084f3cf44ee68b40ad99cfe919fd9eef98cfdb7851433f562c34a"
)
PINNED_REGEN_S005_CONTRIB_SHA256 = (
    "ed5751e8f3b8824df433762994bd9f973687da123d11338a167d97b13f53922a"
)
PINNED_SCENARIO_S004_SHA256 = (
    "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
)
PINNED_ALLOCATION_S004_SHA256 = (
    "2ac77b6595e4fc3edaa0bf9a10736ccd14cf9977479bf31e48377c2fe329f90f"
)
PINNED_DEEP_SPACE_LEDGERS_V2_SHA256 = (
    "a454387f3a9640b0a123eab80d4943db8b4a233a339245838b4953b2645945d9"
)
PINNED_BASE_BALANCE_S002_SHA256 = (
    "4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736"
)
PINNED_RESEARCH_PROGRESS_SHA256 = (
    "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99"
)
PINNED_WIP_FILES_SHA256 = {
    "PUBLIC_RESEARCH_DESK.md": (
        "78d09177c6962dc6ece87ee911f393b42217fd79ba9579d8ea1823376135a3b4"
    ),
    "tests/test_public_desk.py": (
        "66394863cf17ce487ae7b5c7b659f1df85a07ef3c4434f5cd219403120005386"
    ),
    "tools/compare_progress.py": (
        "70a9de2decac297136a894bd83c464a8dfcc9f9ccf913f344962a5fd746fba64"
    ),
    "implementation_plan.md": (
        "1be3fc7ac0505699dce6a65c0df7e901a0ff727ea6f65e8ea2c116084501e5aa"
    ),
}

EXPECTED_ACTIVE_REPOS = [
    "aerial-workload-study",
    "anagen",
    "artificial-womb-models",
    "base-editing-evidence",
    "bioprinting-workbench",
    "follow-me-drone-agent",
    "geroscience-compound-atlas",
    "habitat-resource-sandbox",
    "humanoid-robotics",
    "iris-color-without-contacts",
    "open-construction-equipment",
    "regen-workbench",
    "rural-florida-agriculture",
    "uniStemCourseSimulators",
]
EXPECTED_RETIRED_REPOS = [
    "open-perfusion-rig",
    "organoid-oxygen-lab",
    "organoid-phenotyping",
    "regen-benchmark-kit",
    "senescence-module-score",
    "senolytic-likeness-screen",
]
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
    "dysbiosis",
]
# hallmark -> (highest_research_depth, thin_flag, non_ed_links, non_ed_repos, pending_links)
EXPECTED_HALLMARK_SPECS = {
    "genomic_instability": ("E3_in_vivo_model", False, 4, 3, 4),
    "telomere_attrition": ("E3_in_vivo_model", True, 2, 2, 2),
    "epigenetic_alterations": ("E1_in_vitro_or_correlative", True, 3, 3, 3),
    "loss_of_proteostasis": ("E3_in_vivo_model", True, 2, 2, 2),
    "disabled_macroautophagy": ("E3_in_vivo_model", True, 2, 2, 2),
    "deregulated_nutrient_sensing": ("E3_in_vivo_model", False, 3, 3, 3),
    "mitochondrial_dysfunction": ("E3_in_vivo_model", False, 4, 3, 3),
    "cellular_senescence": ("E3_in_vivo_model", False, 4, 3, 4),
    "stem_cell_exhaustion": ("E3_in_vivo_model", False, 4, 3, 3),
    "altered_intercellular_communication": ("E3_in_vivo_model", False, 5, 4, 3),
    "chronic_inflammation": ("E3_in_vivo_model", False, 3, 2, 3),
    "dysbiosis": ("E3_in_vivo_model", True, 2, 2, 2),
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
EXPECTED_SCENARIO_NAMES = [
    "baseline_r0",
    "post_cap_inc_same_fleet",
    "post_cap_inc_targeted_fleet_relief",
    "post_cap_inc_full_fleet_relief",
]
EXPECTED_TARGETED_SITES = [
    "moon-subsurface",
    "mars-subsurface",
    "orbital-station",
]
EXPECTED_S002_BASELINE_SITES = [
    "earth-subsurface",
    "moon-subsurface",
    "mars-subsurface",
    "earth-underwater",
    "orbital-station",
    "satellite-platform",
    "sky-island",
]
EXPECTED_LOPEZ_OTIN_DOI = "10.1016/j.cell.2022.11.001"
EXPECTED_SAUL_SENMAYO_DOI = "10.1038/s41467-022-32552-1"
EXPECTED_FRIDMAN_DOI = "10.1038/onc.2008.213"


def _dec(value: object) -> Decimal:
    return Decimal(str(value))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _split_semicolon(field: str) -> list[str]:
    return [item for item in field.split(";") if item]


def _opt_str(value: object) -> str:
    return "" if value is None else str(value)


class Settlement005RoadmapTests(unittest.TestCase):
    def test_vendored_phase3_inputs_match_byte_and_sha256_pins(self) -> None:
        pins = [
            (ALLOCATION_PATH, PINNED_ALLOCATION_BYTES, PINNED_ALLOCATION_SHA256),
            (COVERAGE_CSV_PATH, PINNED_COVERAGE_CSV_BYTES, PINNED_COVERAGE_CSV_SHA256),
            (
                COUNTERFACTUAL_CSV_PATH,
                PINNED_COUNTERFACTUAL_CSV_BYTES,
                PINNED_COUNTERFACTUAL_CSV_SHA256,
            ),
            (
                ENERGY_THERMAL_CSV_PATH,
                PINNED_ENERGY_THERMAL_CSV_BYTES,
                PINNED_ENERGY_THERMAL_CSV_SHA256,
            ),
        ]
        for path, expected_bytes, expected_sha in pins:
            with self.subTest(file=path.name):
                raw = path.read_bytes()
                self.assertEqual(len(raw), expected_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected_sha)
                self.assertNotIn(b"\r", raw)

        alloc_raw = ALLOCATION_PATH.read_bytes()
        alloc_obj = json.loads(alloc_raw.decode("utf-8"))
        canonical = (
            json.dumps(alloc_obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.assertEqual(alloc_raw, canonical)

    def test_allocation_cross_pins_local_inputs_retired_repos_and_upstream_waves(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))

        self.assertEqual(alloc["schema"], "settlement-operations-allocation/3")
        self.assertEqual(alloc["scenario_id"], "settlement-005")
        self.assertEqual(alloc["horizon"], "week")
        self.assertEqual(alloc["sustainability"], "not_assessed")
        self.assertIs(alloc["physical_flight_ready"], False)
        self.assertIs(alloc["habitability_assessed"], False)
        self.assertEqual(alloc["scenario_sha256"], PINNED_SCENARIO_S005_SHA256)

        # Cross-pin untouched local Phase 2 files
        self.assertEqual(
            _sha256(ROOT / "examples" / "settlement-005" / "scenario.json"),
            PINNED_SCENARIO_S005_SHA256,
        )
        self.assertEqual(
            _sha256(ROOT / "tools" / "settlement_005_contract.py"),
            PINNED_CONTRACT_S005_SHA256,
        )
        self.assertEqual(
            _sha256(ROOT / "tools" / "settlement_005_contribution.py"),
            PINNED_CONTRIB_SCRIPT_S005_SHA256,
        )

        # 20 -> 14 consolidation, 6 retired read-only, 0 dangling dependencies, bio-lab 4 -> 1
        self.assertEqual(alloc["contribution_count"], 14)
        self.assertEqual(len(alloc["contributions"]), 14)
        self.assertEqual(alloc["retired_repo_count"], 6)
        self.assertEqual(len(alloc["retired_repos"]), 6)
        self.assertEqual(alloc["dangling_retired_dependency_count"], 0)
        self.assertEqual(alloc["live_dependency_count"], 83)

        active_repos = [c["repo"] for c in alloc["contributions"]]
        self.assertEqual(active_repos, EXPECTED_ACTIVE_REPOS)
        retired_repos = [r["repo"] for r in alloc["retired_repos"]]
        self.assertEqual(retired_repos, EXPECTED_RETIRED_REPOS)
        self.assertTrue(set(active_repos).isdisjoint(retired_repos))

        by_repo = {c["repo"]: c for c in alloc["contributions"]}
        bio_lab_repos = [
            c["repo"] for c in alloc["contributions"] if c["zone_id"] == "bio-lab"
        ]
        self.assertEqual(bio_lab_repos, ["bioprinting-workbench"])
        self.assertEqual(by_repo["bioprinting-workbench"]["longevity_link_count"], 7)
        self.assertEqual(
            by_repo["geroscience-compound-atlas"]["longevity_link_count"], 11
        )
        self.assertEqual(by_repo["anagen"]["longevity_link_count"], 2)
        self.assertEqual(by_repo["artificial-womb-models"]["longevity_link_count"], 2)
        self.assertEqual(by_repo["base-editing-evidence"]["longevity_link_count"], 2)
        self.assertEqual(by_repo["uniStemCourseSimulators"]["longevity_link_count"], 1)

        regen_entry = by_repo["regen-workbench"]
        local_contrib = (
            ROOT / "examples" / "settlement-005" / "operations-contribution.json"
        ).read_bytes()
        self.assertEqual(regen_entry["sha256"], PINNED_REGEN_S005_CONTRIB_SHA256)
        self.assertEqual(
            regen_entry["sha256"], hashlib.sha256(local_contrib).hexdigest()
        )
        self.assertEqual(regen_entry["bytes"], len(local_contrib))
        self.assertEqual(regen_entry["zone_id"], "medical-research")
        self.assertEqual(regen_entry["capability_count"], 1)
        self.assertEqual(regen_entry["task_count"], 2)
        self.assertEqual(regen_entry["longevity_link_count"], 13)
        self.assertEqual(regen_entry["dependency_count"], 9)

        # Verify local regen-workbench contribution has 0 retired dependencies
        local_contrib_obj = json.loads(local_contrib.decode("utf-8"))
        local_dep_repos = {d["on_repo"] for d in local_contrib_obj["dependencies"]}
        self.assertTrue(local_dep_repos.isdisjoint(EXPECTED_RETIRED_REPOS))

        # Cross-pin upstream settlement-004 scenario, allocation, and deep-space ledgers
        base_scen = alloc["base_scenario"]
        self.assertEqual(base_scen["scenario_id"], "settlement-004")
        self.assertEqual(base_scen["sha256"], PINNED_SCENARIO_S004_SHA256)
        self.assertEqual(
            base_scen["allocation_sha256"], PINNED_ALLOCATION_S004_SHA256
        )
        self.assertEqual(
            base_scen["deep_space_ledgers_sha256"], PINNED_DEEP_SPACE_LEDGERS_V2_SHA256
        )
        self.assertEqual(
            _sha256(ROOT / "examples" / "settlement-004" / "scenario.json"),
            PINNED_SCENARIO_S004_SHA256,
        )
        self.assertEqual(
            _sha256(
                ROOT
                / "studies"
                / "settlement-004-longevity-evidence-depth-2026-12-01"
                / "allocation.json"
            ),
            PINNED_ALLOCATION_S004_SHA256,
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

    def test_allocation_and_longevity_coverage_csv_consistency_depth_owner_review_and_zero_e4(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        lc = alloc["longevity_coverage"]

        self.assertIn(EXPECTED_LOPEZ_OTIN_DOI, lc["hallmarks_citation"])
        self.assertEqual(lc["covered_hallmark_count"], 12)
        self.assertEqual(lc["research_covered_hallmark_count"], 12)
        self.assertEqual(lc["uncovered_hallmarks"], [])
        self.assertEqual(lc["research_uncovered_hallmarks"], [])
        self.assertEqual(lc["e0_only_hallmark_count"], 0)
        self.assertEqual(lc["e0_only_hallmarks"], [])
        self.assertEqual(lc["single_repo_hallmark_count"], 0)
        self.assertEqual(lc["single_repo_hallmarks"], [])
        self.assertEqual(lc["e4_claimed_hallmark_count"], 0)
        self.assertEqual(lc["e4_claimed_hallmarks"], [])
        self.assertEqual(lc["thin_evidence_hallmark_count"], 5)
        self.assertEqual(lc["thin_evidence_hallmarks"], EXPECTED_THIN_HALLMARKS)
        self.assertEqual(lc["evidence_depth_grades"], EXPECTED_DEPTH_GRADES)
        self.assertEqual(lc["unique_link_count"], 38)
        self.assertEqual(lc["owner_review_pending_link_count"], 33)
        self.assertEqual(lc["owner_reviewed_link_count"], 0)
        self.assertEqual(lc["owner_review_not_applicable_link_count"], 5)
        self.assertEqual(
            lc["owner_review_status_counts"],
            {
                "not_applicable_synthetic_or_curriculum": 5,
                "pending": 33,
                "reviewed_with_claim_limits": 0,
            },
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

        # Independent recomputation of portfolio totals from task_assignments
        assignments = alloc["task_assignments"]
        self.assertEqual(len(assignments), 270)
        totals = alloc["totals"]
        self.assertEqual(totals["site_count"], 9)
        self.assertEqual(totals["task_definition_count"], 75)
        self.assertEqual(totals["task_unit_count"], 270)
        self.assertEqual(totals["capability_count"], 31)
        self.assertEqual(totals["longevity_link_count"], 38)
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
        self.assertEqual(_dec(totals["total_demand_hours"]), Decimal("718.152354"))
        self.assertEqual(_dec(totals["automated_hours"]), Decimal("347.652354"))
        self.assertEqual(_dec(totals["crew_hours"]), Decimal("370.5"))
        self.assertEqual(
            _dec(totals["s2_or_lower_crew_and_unallocated_hours"]), Decimal("219.5")
        )
        self.assertEqual(_dec(totals["s3_crew_hours"]), Decimal("151"))
        self.assertEqual(_dec(totals["unallocated_hours"]), Decimal("0"))

        # Exact row-by-row JSON <-> CSV <-> task_assignments parity across all 12 hallmarks
        for jrow, crow in zip(json_rows, csv_rows):
            h = jrow["hallmark"]
            exp_depth, exp_thin, exp_non_ed, exp_repos, exp_pending = (
                EXPECTED_HALLMARK_SPECS[h]
            )
            with self.subTest(hallmark=h):
                self.assertEqual(crow["hallmark"], h)
                self.assertIs(jrow["covered"], True)
                self.assertIs(jrow["research_covered"], True)
                self.assertEqual(crow["covered"], "true")
                self.assertEqual(crow["research_covered"], "true")

                # Strict zero-E4 and zero-E0 checks across JSON and CSV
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
                self.assertEqual(
                    jrow["evidence_depth_counts"]["E0_hypothesis_or_slogan"], 0
                )
                self.assertEqual(int(crow["depth_count_E0_hypothesis_or_slogan"]), 0)

                # Depth, thin flag, non-ed counts, and owner_review_status pins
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
                self.assertEqual(jrow["non_educational_repo_count"], exp_repos)
                self.assertEqual(int(crow["non_educational_repo_count"]), exp_repos)
                self.assertEqual(jrow["owner_review_pending_link_count"], exp_pending)
                self.assertEqual(
                    int(crow["owner_review_pending_link_count"]), exp_pending
                )
                self.assertEqual(jrow["owner_reviewed_link_count"], 0)
                self.assertEqual(int(crow["owner_reviewed_link_count"]), 0)
                self.assertEqual(
                    int(crow["owner_review_not_applicable_link_count"]),
                    jrow["owner_review_not_applicable_link_count"],
                )

                for grade in EXPECTED_DEPTH_GRADES:
                    self.assertEqual(
                        int(crow[f"depth_count_{grade}"]),
                        jrow["evidence_depth_counts"][grade],
                    )

                self.assertEqual(int(crow["repo_count"]), len(jrow["repos"]))
                self.assertEqual(_split_semicolon(crow["repos"]), jrow["repos"])
                self.assertEqual(
                    _split_semicolon(crow["non_educational_repos"]),
                    jrow["non_educational_repos"],
                )
                self.assertTrue(
                    set(jrow["repos"]).isdisjoint(EXPECTED_RETIRED_REPOS)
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
        self.assertEqual(len(longevity_units), 108)
        self.assertEqual(len({a["task_id"] for a in longevity_units}), 16)
        self.assertEqual(
            sum(_dec(a["demand_hours"]) for a in longevity_units), Decimal("256")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_task_hours_per_week"]), Decimal("256")
        )
        self.assertEqual(
            sum(_dec(a["automated_hours"]) for a in longevity_units), Decimal("124")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_automated_hours_per_week"]), Decimal("124")
        )
        self.assertEqual(
            sum(_dec(a["crew_hours"]) for a in longevity_units), Decimal("132")
        )
        self.assertEqual(
            _dec(lc["unique_longevity_crew_hours_per_week"]), Decimal("132")
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] == "S3_crew_judgement_only"
            ),
            Decimal("108"),
        )
        self.assertEqual(
            sum(
                _dec(a["crew_hours"])
                for a in longevity_units
                if a["safety_class"] != "S3_crew_judgement_only"
            ),
            Decimal("24"),
        )
        self.assertEqual(
            _dec(lc["unique_longevity_s2_or_lower_crew_hours_per_week"]),
            Decimal("24"),
        )

    def test_counterfactual_4_scenario_json_csv_parity_targeted_relief_and_r0_caveats(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        cf = alloc["counterfactual_cap_inc_simulation"]

        self.assertIs(cf["counterfactual_simulation_only"], True)
        self.assertEqual(cf["readiness"], "R0")
        self.assertIs(cf["physical_operation_authorized"], False)
        self.assertIs(cf["sterile_fluid_path"], False)
        self.assertEqual(cf["gates_status"], "BG-001..015 UNRESOLVED")
        self.assertEqual(
            cf["cap_inc_hardware_skills_added"],
            [
                "instrument_operation",
                "planting_harvesting",
                "liquid_handling",
                "irrigation_maintenance",
            ],
        )

        scenarios = cf["scenarios"]
        self.assertEqual(
            [s["scenario_name"] for s in scenarios], EXPECTED_SCENARIO_NAMES
        )

        with COUNTERFACTUAL_CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))

        # 4 scenarios x (9 sites + 1 PORTFOLIO_TOTAL) = 40 rows
        self.assertEqual(len(csv_rows), 40)
        by_key = {(r["scenario_name"], r["site_id"]): r for r in csv_rows}
        self.assertEqual(len(by_key), 40)

        for sc in scenarios:
            name = sc["scenario_name"]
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
                        row["s2_or_lower_crew_and_unallocated_hours"],
                        s["s2_or_lower_crew_and_unallocated_hours"],
                    )
                    self.assertEqual(row["s3_crew_hours"], s["s3_crew_hours"])
                    self.assertEqual(
                        row["automation_fraction"], s["automation_fraction"]
                    )
                    self.assertEqual(
                        row["humanoid_capacity_hours"], s["humanoid_capacity_hours"]
                    )
                    self.assertEqual(
                        row["humanoid_added_capacity_hours_vs_baseline"],
                        s["humanoid_added_capacity_hours_vs_baseline"],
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
                        row["fabrication_bay_allocated_hours"],
                        s["fabrication_bay_allocated_hours"],
                    )
                    self.assertEqual(
                        row["pocket_pal_capacity_charging_kwh_per_week"],
                        s["pocket_pal_capacity_charging_kwh_per_week"],
                    )
                    self.assertEqual(
                        row["pocket_pal_allocated_charging_kwh_per_week"],
                        s["pocket_pal_allocated_charging_kwh_per_week"],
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

            port = sc["portfolio"]
            prow = by_key[(name, "PORTFOLIO_TOTAL")]
            with self.subTest(scenario=name, site="PORTFOLIO_TOTAL"):
                self.assertEqual(prow["tier"], "portfolio_total")
                self.assertEqual(prow["total_demand_hours"], port["total_demand_hours"])
                self.assertEqual(prow["automated_hours"], port["automated_hours"])
                self.assertEqual(prow["crew_hours"], port["crew_hours"])
                self.assertEqual(prow["unallocated_hours"], port["unallocated_hours"])
                self.assertEqual(
                    prow["s2_or_lower_crew_and_unallocated_hours"],
                    port["s2_or_lower_crew_and_unallocated_hours"],
                )
                self.assertEqual(prow["s3_crew_hours"], port["s3_crew_hours"])
                self.assertEqual(
                    prow["automation_fraction"], port["automation_fraction"]
                )
                self.assertEqual(
                    prow["humanoid_capacity_hours"], port["humanoid_capacity_hours"]
                )
                self.assertEqual(
                    prow["humanoid_added_capacity_hours_vs_baseline"],
                    port["humanoid_added_capacity_hours_vs_baseline"],
                )
                self.assertEqual(
                    prow["humanoid_allocated_hours"], port["humanoid_allocated_hours"]
                )
                self.assertEqual(
                    prow["humanoid_remaining_hours"], port["humanoid_remaining_hours"]
                )
                self.assertEqual(
                    int(prow["humanoid_saturated"]), port["saturated_site_count"]
                )
                self.assertEqual(
                    prow["fabrication_bay_allocated_hours"],
                    port["hours_by_performer_class"]["fabrication_bay"],
                )
                self.assertEqual(
                    prow["pocket_pal_capacity_charging_kwh_per_week"],
                    port["pocket_pal_capacity_charging_kwh_per_week"],
                )
                self.assertEqual(
                    prow["pocket_pal_allocated_charging_kwh_per_week"],
                    port["pocket_pal_allocated_charging_kwh_per_week"],
                )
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

        by_sc = {s["scenario_name"]: s for s in scenarios}
        self.assertEqual(
            by_sc["baseline_r0"]["portfolio"]["unique_longevity_automation_fraction"],
            "0.484375",
        )
        self.assertEqual(
            by_sc["post_cap_inc_same_fleet"]["portfolio"]["saturated_sites"],
            EXPECTED_TARGETED_SITES,
        )
        self.assertEqual(
            by_sc["post_cap_inc_same_fleet"]["portfolio"][
                "unique_longevity_automation_fraction"
            ],
            "0.552734",
        )
        targeted = by_sc["post_cap_inc_targeted_fleet_relief"]["portfolio"]
        self.assertEqual(targeted["saturated_site_count"], 0)
        self.assertIs(targeted["s2_overflow_cleared"], True)
        self.assertIs(targeted["reaches_exact_s3_floor"], True)
        self.assertEqual(_dec(targeted["crew_hours"]), Decimal("151"))
        self.assertEqual(
            _dec(targeted["crew_hours_freed_vs_baseline"]), Decimal("219.5")
        )
        self.assertEqual(targeted["unique_longevity_automation_fraction"], "0.578125")
        self.assertEqual(_dec(targeted["unique_longevity_crew_hours"]), Decimal("108"))
        self.assertEqual(
            _dec(targeted["unique_longevity_s2_or_lower_crew_hours"]), Decimal("0")
        )

        # Targeted 3-site vs full 8-site relief comparison & least-displacement proof
        comp = cf["targeted_vs_full_relief_comparison"]
        self.assertEqual(comp["targeted_relief_sites"], EXPECTED_TARGETED_SITES)
        self.assertEqual(_dec(comp["targeted_added_capacity_hours_per_week"]), Decimal("105"))
        self.assertEqual(
            _dec(comp["targeted_added_capacity_charging_kwh_per_week"]), Decimal("210")
        )
        self.assertEqual(_dec(comp["full_added_capacity_hours_per_week"]), Decimal("294"))
        self.assertEqual(
            _dec(comp["full_added_capacity_charging_kwh_per_week"]), Decimal("588")
        )
        self.assertEqual(_dec(comp["capacity_hours_saved_per_week"]), Decimal("189"))
        self.assertEqual(
            _dec(comp["capacity_charging_savings_kwh_per_week"]), Decimal("378")
        )
        self.assertEqual(comp["capacity_charging_savings_fraction"], "0.642857")
        self.assertEqual(
            _dec(comp["allocated_charging_savings_kwh_per_week"]), Decimal("96")
        )
        self.assertEqual(
            _dec(comp["additional_crew_hours_freed_by_full_over_targeted"]),
            Decimal("0"),
        )
        self.assertIs(comp["targeted_clears_100pct_s2_overflow"], True)
        self.assertIs(comp["targeted_reaches_exact_s3_floor"], True)

        lds = cf["least_displacement_sensitivity"]
        self.assertIs(
            lds["retain_baseline_non_humanoid"][
                "identical_portfolio_crew_hours_freed_all_scenarios"
            ],
            True,
        )
        self.assertIs(
            lds["retain_baseline_non_humanoid"][
                "identical_per_site_crew_hours_all_scenarios"
            ],
            True,
        )
        self.assertIs(
            lds["prefer_non_humanoid_stationary_first"][
                "identical_portfolio_crew_hours_freed_all_scenarios"
            ],
            True,
        )

    def test_skill_gaps_dual_s002_crosscheck_and_energy_thermal_overlay_parity(
        self,
    ) -> None:
        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))

        # Skill gaps
        gaps = alloc["humanoid_skill_gaps"]
        self.assertEqual(
            _dec(gaps["unique_s2_and_below_crew_and_unallocated_hours_per_week"]),
            Decimal("219.5"),
        )
        self.assertEqual(
            _dec(gaps["non_disjoint_gap_sum_hours_per_week"]), Decimal("221.5")
        )
        self.assertEqual(len(gaps["ranked_gaps"]), 4)
        by_skill = {g["skill_id"]: g for g in gaps["ranked_gaps"]}
        self.assertEqual(by_skill["instrument_operation"]["rank"], 1)
        self.assertEqual(
            _dec(by_skill["instrument_operation"]["crew_and_unallocated_hours_per_week"]),
            Decimal("86.5"),
        )
        self.assertEqual(
            by_skill["instrument_operation"]["longevity_linked_task_ids"],
            ["bioprinting-workbench:printed-construct-imaging"],
        )
        self.assertEqual(
            _dec(by_skill["planting_harvesting"]["crew_and_unallocated_hours_per_week"]),
            Decimal("61"),
        )
        self.assertEqual(
            _dec(by_skill["liquid_handling"]["crew_and_unallocated_hours_per_week"]),
            Decimal("44"),
        )
        self.assertEqual(
            _dec(
                by_skill["irrigation_maintenance"]["crew_and_unallocated_hours_per_week"]
            ),
            Decimal("30"),
        )

        # Dual settlement-002 crosscheck: 7/7 clear adjusted 14-repo surplus
        xcheck = {row["site_id"]: row for row in alloc["settlement_002_crosscheck"]}
        self.assertEqual(
            xcheck["earth-subsurface"]["status"], "exceeds_settlement_002_surplus"
        )
        self.assertEqual(
            xcheck["orbital-station"]["status"], "exceeds_settlement_002_surplus"
        )
        for site in EXPECTED_S002_BASELINE_SITES:
            self.assertEqual(
                xcheck[site]["adjusted_14_repo_status"],
                "within_active_14_repo_adjusted_surplus",
            )
            self.assertIs(
                xcheck[site]["active_14_repo_adjusted_surplus"][
                    "humanoid_exceeds_adjusted_surplus"
                ],
                False,
            )
        for site in ("earth-surface-rural-florida", "deep-space-ship"):
            self.assertEqual(xcheck[site]["status"], "no_baseline")
            self.assertEqual(xcheck[site]["adjusted_14_repo_status"], "no_baseline")

        # Energy & thermal overlay CSV <-> JSON parity
        et = alloc["energy_and_thermal_overlay"]
        ds = et["deep_space_ship_14_repo_ledger_sensitivity"]
        self.assertIs(ds["frozen_v2_ledgers_modified"], False)
        self.assertIs(ds["physical_flight_ready"], False)
        self.assertIs(ds["habitability_assessed"], False)
        self.assertEqual(
            ds["frozen_v2_ledgers_sha256"], PINNED_DEEP_SPACE_LEDGERS_V2_SHA256
        )
        self.assertEqual(ds["electrical_reference_kwh_per_day"]["frozen_v2"], "318.036569")
        self.assertEqual(
            ds["electrical_reference_kwh_per_day"]["active_14_repo"], "311.047819"
        )
        self.assertEqual(ds["primary_heat_load_kw"]["frozen_v2"], "15.651524")
        self.assertEqual(ds["primary_heat_load_kw"]["active_14_repo"], "15.360326")
        self.assertEqual(ds["augmented_heat_load_with_l4_kw"]["frozen_v2"], "18.661022")
        self.assertEqual(
            ds["augmented_heat_load_with_l4_kw"]["active_14_repo"], "18.367228"
        )
        self.assertEqual(ds["water_throughput_l_per_day"]["frozen_v2"], "186.4817")
        self.assertEqual(ds["water_throughput_l_per_day"]["active_14_repo"], "185.9625")
        self.assertIn("238.095238", ds["nominal_partial_closure_endurance_note"])

        with ENERGY_THERMAL_CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
            et_rows = list(csv.DictReader(handle))
        self.assertEqual(len(et_rows), 10)
        et_by_site = {r["site_id"]: r for r in et_rows}

        for s in et["sites"]:
            row = et_by_site[s["site_id"]]
            elec = s["settlement_002_electrical"]
            pp = s["pocket_pal_charging_kwh_per_week"]
            with self.subTest(site=s["site_id"]):
                self.assertEqual(row["tier"], s["tier"])
                self.assertEqual(
                    row["settlement_002_elec_supply_kwh_d"],
                    _opt_str(elec["supply_kwh_per_day"]),
                )
                self.assertEqual(
                    row["settlement_002_elec_demand_kwh_d"],
                    _opt_str(elec["frozen_demand_kwh_per_day"]),
                )
                self.assertEqual(
                    row["pruned_retired_elec_demand_kwh_d"],
                    _opt_str(elec["pruned_retired_demand_kwh_per_day"]),
                )
                self.assertEqual(
                    row["adjusted_14_repo_elec_demand_kwh_d"],
                    _opt_str(elec["active_14_repo_adjusted_demand_kwh_per_day"]),
                )
                self.assertEqual(
                    row["oce_workshop_ref_kwh_d"],
                    _opt_str(s["oce_workshop_reference_kwh_per_day"]),
                )
                self.assertEqual(
                    row["pocket_pal_cap_kwh_wk_baseline"],
                    pp["capacity_envelope"]["baseline_r0"],
                )
                self.assertEqual(
                    row["pocket_pal_cap_kwh_wk_targeted"],
                    pp["capacity_envelope"]["post_cap_inc_targeted_fleet_relief"],
                )
                self.assertEqual(
                    row["pocket_pal_cap_kwh_wk_full"],
                    pp["capacity_envelope"]["post_cap_inc_full_fleet_relief"],
                )
                self.assertEqual(
                    row["pocket_pal_alloc_kwh_wk_baseline"],
                    pp["allocated_utilization"]["baseline_r0"],
                )
                self.assertEqual(
                    row["pocket_pal_alloc_kwh_wk_targeted"],
                    pp["allocated_utilization"]["post_cap_inc_targeted_fleet_relief"],
                )
                self.assertEqual(
                    row["pocket_pal_alloc_kwh_wk_full"],
                    pp["allocated_utilization"]["post_cap_inc_full_fleet_relief"],
                )
                self.assertEqual(
                    row["pocket_pal_targeted_vs_full_cap_savings_kwh_wk"],
                    pp["targeted_vs_full_capacity_savings_kwh_per_week"],
                )
                self.assertEqual(
                    row["pocket_pal_targeted_vs_full_alloc_savings_kwh_wk"],
                    pp["targeted_vs_full_allocated_savings_kwh_per_week"],
                )

        fl_row = et_by_site["earth-surface-rural-florida"]
        self.assertEqual(fl_row["florida_solar_baseline_kwh_d"], "444")
        self.assertEqual(fl_row["florida_curtailed_wet_kwh_d"], "78")
        self.assertEqual(fl_row["florida_compound_midday_base_kwh_d"], "31.351548")
        self.assertEqual(fl_row["florida_compound_midday_plus1_kwh_d"], "43.351548")
        self.assertEqual(fl_row["oce_workshop_ref_kwh_d"], "5.65")

        ds_row = et_by_site["deep-space-ship"]
        self.assertEqual(ds_row["deep_space_primary_heat_kw_v2"], "15.651524")
        self.assertEqual(ds_row["deep_space_primary_heat_kw_14_repo"], "15.360326")
        self.assertEqual(ds_row["deep_space_aug_heat_kw_v2"], "18.661022")
        self.assertEqual(ds_row["deep_space_aug_heat_kw_14_repo"], "18.367228")
        self.assertEqual(ds_row["deep_space_water_l_d_v2"], "186.4817")
        self.assertEqual(ds_row["deep_space_water_l_d_14_repo"], "185.9625")

        ptot = et_by_site["PORTFOLIO_TOTAL"]
        self.assertEqual(ptot["pocket_pal_cap_kwh_wk_targeted"], "810.76002")
        self.assertEqual(ptot["pocket_pal_cap_kwh_wk_full"], "1188.76002")
        self.assertEqual(ptot["pocket_pal_alloc_kwh_wk_targeted"], "597")
        self.assertEqual(ptot["pocket_pal_alloc_kwh_wk_full"], "693")
        self.assertEqual(ptot["pocket_pal_targeted_vs_full_cap_savings_kwh_wk"], "378")
        self.assertEqual(ptot["pocket_pal_targeted_vs_full_alloc_savings_kwh_wk"], "96")

    def test_roadmap_provenance_summary_consistency_and_zero_host_paths(self) -> None:
        forbidden_host_prefix = "/" + "workspace" + "/"
        roadmap = ROADMAP_PATH.read_text(encoding="utf-8")
        provenance = PROVENANCE_PATH.read_text(encoding="utf-8")
        summary = SUMMARY_PATH.read_text(encoding="utf-8")

        for path in (
            ROADMAP_PATH,
            PROVENANCE_PATH,
            SUMMARY_PATH,
            ALLOCATION_PATH,
            COVERAGE_CSV_PATH,
            COUNTERFACTUAL_CSV_PATH,
            ENERGY_THERMAL_CSV_PATH,
            Path(__file__).resolve(),
        ):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\r", text, f"CR found in {path.name}")
            self.assertNotIn(
                forbidden_host_prefix, text, f"host path found in {path.name}"
            )

        alloc = json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))
        all_link_ids = sorted(
            {
                lid
                for h in alloc["longevity_coverage"]["hallmarks"]
                for lid in h["link_ids"]
            }
        )
        self.assertEqual(len(all_link_ids), 38)

        self.assertIn("eternal youth", roadmap.lower())
        self.assertIn("eternal youth", provenance.lower())
        self.assertIn("eternal youth", summary.lower())

        required_roadmap = [
            "long-term research aspiration",
            "López-Otín",
            EXPECTED_LOPEZ_OTIN_DOI,
            "Saul et al.",
            EXPECTED_SAUL_SENMAYO_DOI,
            EXPECTED_FRIDMAN_DOI,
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
            PINNED_ENERGY_THERMAL_CSV_SHA256,
            "12/12",
            "0/12",
            "7/12",
            "5/12",
            "33/38",
            "E4_human_or_lifespan",
            "owner_review_status",
            "epigenetic clocks ≠ functional rejuvenation",
            "PMC4076149",
            "partially_substantiated_biochemical_only",
            "does_not_substantiate",
            "42",
            "7/9",
            "0/9",
            "GSE164241",
            "GSE173078",
            "+105",
            "+210",
            "64.29%",
            "0.642857",
            "96",
            "151",
            "219.5",
            "within_active_14_repo_adjusted_surplus",
            "318.036569",
            "311.047819",
            "15.651524",
            "15.360326",
            "18.661022",
            "18.367228",
            "186.4817",
            "185.9625",
            "238.095238",
            "settlement-006",
            *EXPECTED_SCENARIO_NAMES,
            *EXPECTED_HALLMARKS_ORDER,
            *all_link_ids,
            *EXPECTED_ACTIVE_REPOS,
            *EXPECTED_RETIRED_REPOS,
        ]
        for token in required_roadmap:
            with self.subTest(doc="ROADMAP.md", token=token):
                self.assertIn(token, roadmap)

        required_provenance = [
            "habitat-resource-sandbox",
            "agy/settlement-005",
            PINNED_HUB_COMMIT_FULL,
            PINNED_HUB_COMMIT_SHORT,
            PINNED_LOCAL_PHASE2_COMMIT_FULL,
            PINNED_LOCAL_PHASE2_COMMIT_SHORT,
            "1,468,270",
            PINNED_ALLOCATION_SHA256,
            "12,990",
            PINNED_COVERAGE_CSV_SHA256,
            "9,175",
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            "4,311",
            PINNED_ENERGY_THERMAL_CSV_SHA256,
            PINNED_SCENARIO_S005_SHA256,
            PINNED_CONTRACT_S005_SHA256,
            PINNED_CONTRIB_SCRIPT_S005_SHA256,
            PINNED_REGEN_S005_CONTRIB_SHA256,
            PINNED_SCENARIO_S004_SHA256,
            PINNED_ALLOCATION_S004_SHA256,
            PINNED_DEEP_SPACE_LEDGERS_V2_SHA256,
            PINNED_BASE_BALANCE_S002_SHA256,
            PINNED_RESEARCH_PROGRESS_SHA256,
            EXPECTED_LOPEZ_OTIN_DOI,
            EXPECTED_SAUL_SENMAYO_DOI,
            EXPECTED_FRIDMAN_DOI,
            "PMC4076149",
            "tools/data/research-progress.json",
            "29/29",
            "BG-001..015",
            "not_assessed",
            "sterile_fluid_path=false",
            "not_established_by_this_tool",
            "tests/test_public_desk.py",
            *EXPECTED_ACTIVE_REPOS,
            *EXPECTED_RETIRED_REPOS,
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
            PINNED_ENERGY_THERMAL_CSV_SHA256,
            PINNED_SCENARIO_S005_SHA256,
            PINNED_REGEN_S005_CONTRIB_SHA256,
            PINNED_RESEARCH_PROGRESS_SHA256,
            EXPECTED_LOPEZ_OTIN_DOI,
            EXPECTED_SAUL_SENMAYO_DOI,
            "long-term research aspiration",
            "12/12",
            "0/12",
            "7/12",
            "5/12",
            "33/38",
            "E4_human_or_lifespan",
            "PMC4076149",
            "7/9",
            "0/9",
            "+105",
            "+210",
            "64.29%",
            "96",
            "151",
            "within_active_14_repo_adjusted_surplus",
            "238.095238",
            "settlement-006",
            "sterile_fluid_path=false",
            "tools/data/research-progress.json",
            "29/29",
            "ROADMAP.md",
            "PROVENANCE.md",
            *EXPECTED_THIN_HALLMARKS,
            *EXPECTED_RETIRED_REPOS,
        ]
        for token in required_summary:
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

    def test_research_desk_29_of_29_and_four_wip_files_byte_preserved(self) -> None:
        self.assertEqual(
            _sha256(ROOT / "tools" / "data" / "research-progress.json"),
            PINNED_RESEARCH_PROGRESS_SHA256,
        )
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

        # Verify all 4 pre-existing WIP files remain byte-preserved
        for rel, expected_sha in PINNED_WIP_FILES_SHA256.items():
            path = ROOT / rel
            with self.subTest(wip_file=rel):
                self.assertTrue(path.is_file(), f"missing preserved WIP file: {rel}")
                self.assertEqual(_sha256(path), expected_sha)


if __name__ == "__main__":
    unittest.main()
