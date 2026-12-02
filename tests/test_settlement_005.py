"""Tests for settlement-005 vendored contract, Study A/B artifacts, and contribution."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import research_progress as progress  # noqa: E402
import settlement_005_contract as ops  # noqa: E402
import settlement_005_contribution as s005  # noqa: E402

SCENARIO_PATH = REPO_ROOT / "examples" / "settlement-005" / "scenario.json"
CONTRIBUTION_PATH = (
    REPO_ROOT / "examples" / "settlement-005" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = REPO_ROOT / "tools" / "settlement_005_contract.py"
STUDY_A_DIR = REPO_ROOT / "studies" / "senescence-inflammatory-negative-control-2026-12-02"
STUDY_B_DIR = REPO_ROOT / "studies" / "thin-hallmarks-denominator-audit-2026-12-02"

PINNED_SCENARIO_BYTES = 15581
PINNED_SCENARIO_SHA256 = (
    "0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217"
)
PINNED_VENDORED_CONTRACT_BYTES = 66976
PINNED_VENDORED_CONTRACT_SHA256 = (
    "e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607"
)
PINNED_CONTRIBUTION_BYTES = 23459
PINNED_CONTRIBUTION_SHA256 = (
    "ed5751e8f3b8824df433762994bd9f973687da123d11338a167d97b13f53922a"
)
PINNED_STUDY_A_RESULTS_BYTES = 41014
PINNED_STUDY_A_RESULTS_SHA256 = (
    "eb8de5cc0757145488983a1b50c95bfb6d1ddc444cfefa18ee0637907de13d66"
)
PINNED_STUDY_B_AUDIT_BYTES = 37553
PINNED_STUDY_B_AUDIT_SHA256 = (
    "8b057649f06b0fb33f211011ff07d44627f63d6e0870b4839552e044dba353af"
)

EXPECTED_ACTIVE_CREWED_FIELD_TRANSIT_SITES = [
    "deep-space-ship",
    "earth-subsurface",
    "earth-surface-rural-florida",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "sky-island",
]
EXPECTED_AGENT_SITES = [
    "deep-space-ship",
    "earth-subsurface",
    "earth-surface-rural-florida",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "satellite-platform",
    "sky-island",
]
EXPECTED_GROUNDED_HALLMARKS = [
    "altered_intercellular_communication",
    "cellular_senescence",
    "chronic_inflammation",
    "deregulated_nutrient_sensing",
    "disabled_macroautophagy",
    "dysbiosis",
    "epigenetic_alterations",
    "genomic_instability",
    "loss_of_proteostasis",
    "mitochondrial_dysfunction",
    "telomere_attrition",
]
EXPECTED_LINK_EVIDENCE_DEPTH = {
    "regen-workbench:longevity-cellular-senescence-endothelial": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-chronic-inflammation-gingival-panel": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin": "E3_in_vivo_model",
    "regen-workbench:longevity-dysbiosis-confounding-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-epigenetic-transient-reprogramming": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-genomic-instability-editing-denominators": "E2_target_engagement",
    "regen-workbench:longevity-intercellular-vascularized-spheroid": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-macroautophagy-flux-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility": "E3_in_vivo_model",
    "regen-workbench:longevity-mitochondrial-ss31-exposure-audit": "E3_in_vivo_model",
    "regen-workbench:longevity-proteostasis-turnover-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-senescence-inflammatory-negative-control": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-telomere-assay-denominator-audit": "E1_in_vitro_or_correlative",
}
EXPECTED_ACTIVE_DEPENDENCIES = [
    "anagen",
    "artificial-womb-models",
    "base-editing-evidence",
    "bioprinting-workbench",
    "geroscience-compound-atlas",
    "habitat-resource-sandbox",
    "iris-color-without-contacts",
    "rural-florida-agriculture",
    "uniStemCourseSimulators",
]
RETIRED_REPOS = (
    "open-perfusion-rig",
    "organoid-oxygen-lab",
    "organoid-phenotyping",
    "regen-benchmark-kit",
    "senescence-module-score",
    "senolytic-likeness-screen",
)


def _load_study_a_module():
    spec = importlib.util.spec_from_file_location(
        "study_a_analyze", STUDY_A_DIR / "analyze.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Settlement005Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def test_vendored_scenario_matches_hub_pin_and_validates(self) -> None:
        raw = SCENARIO_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_SCENARIO_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_SCENARIO_SHA256)
        self.assertNotIn(b"\r", raw)

        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        self.assertEqual(scenario_sha, PINNED_SCENARIO_SHA256)
        self.assertEqual(ops.validate_scenario(scenario, raise_on_error=False), [])
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/3")
        self.assertEqual(scenario["scenario_id"], "settlement-005")
        self.assertEqual(len(scenario["sites"]), 9)
        self.assertEqual(len(scenario["contributing_repos"]), 14)
        self.assertEqual(len(scenario["retired_repos"]), 6)
        self.assertIn("regen-workbench", scenario["contributing_repos"])
        retired_names = {r["repo"] for r in scenario["retired_repos"]}
        self.assertEqual(retired_names, set(RETIRED_REPOS))
        for retired in RETIRED_REPOS:
            self.assertNotIn(retired, scenario["contributing_repos"])
        self.assertEqual(len(scenario["evidence_depth_grades"]), 7)
        self.assertEqual(len(scenario["owner_review_statuses"]), 3)

    def test_vendored_contract_module_matches_hub_pin(self) -> None:
        raw = VENDORED_CONTRACT_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_VENDORED_CONTRACT_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_VENDORED_CONTRACT_SHA256)
        self.assertNotIn(b"\r", raw)

    def test_study_a_recomputes_byte_identically_and_quantifies_confound(self) -> None:
        results_path = STUDY_A_DIR / "results.json"
        raw = results_path.read_bytes()
        self.assertEqual(len(raw), PINNED_STUDY_A_RESULTS_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_STUDY_A_RESULTS_SHA256)
        self.assertNotIn(b"\r", raw)

        study_a = _load_study_a_module()
        rebuilt = study_a.run_analysis(repo_root=REPO_ROOT)
        rebuilt_raw = study_a._canonical_json_bytes(rebuilt)
        self.assertEqual(rebuilt_raw, raw)

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = study_a.main(["--check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())

        # Epistemic boundaries and exact counts
        self.assertEqual(rebuilt["schema"], "senescence-inflammatory-negative-control/1")
        self.assertEqual(rebuilt["scientific_review"], "not_established_by_this_tool")
        self.assertFalse(rebuilt["confirmatory_claim_allowed"])
        self.assertFalse(rebuilt["e4_claim_allowed"])
        self.assertEqual(rebuilt["owner_review_status"], "pending")
        self.assertEqual(len(rebuilt["input_pins"]), 20)

        # Gene-set sizes and SenMayo vs Fridman overlaps
        self.assertEqual(rebuilt["gene_sets"]["senmayo_human"]["n_genes"], 125)
        self.assertEqual(rebuilt["gene_sets"]["fridman_senescence_up"]["n_genes"], 77)
        self.assertEqual(rebuilt["gene_sets"]["fridman_senescence_down"]["n_genes"], 13)
        self.assertTrue(rebuilt["gene_sets"]["fridman_senescence_up"]["gmt_parity_exact"])
        self.assertTrue(rebuilt["gene_sets"]["fridman_senescence_down"]["gmt_parity_exact"])
        self.assertEqual(
            rebuilt["pairwise_gene_set_overlaps"]["senmayo_vs_fridman_up"]["n_overlap"], 11
        )
        arrest = rebuilt["pairwise_gene_set_overlaps"]["cell_cycle_arrest_marker_membership"]
        self.assertFalse(arrest["CDKN1A"]["in_senmayo"])
        self.assertFalse(arrest["CDKN2A"]["in_senmayo"])
        self.assertTrue(arrest["CDKN1A"]["in_fridman_up"])
        self.assertTrue(arrest["CDKN2A"]["in_fridman_up"])

        # 7/9 (77.78%) gingival inflammation genes in SenMayo vs 0/9 in Fridman
        infl9 = rebuilt["inflammation_panel_focus"][
            "gse164241_and_gse173078_posthoc_9_gene_panel"
        ]
        self.assertEqual(infl9["n_genes"], 9)
        self.assertEqual(infl9["senmayo_overlap_n"], 7)
        self.assertEqual(
            infl9["senmayo_overlap_genes"],
            ["CCL2", "CXCL8", "ICAM1", "IL1A", "IL1B", "IL6", "TNF"],
        )
        self.assertEqual(infl9["fridman_up_overlap_n"], 0)
        self.assertEqual(infl9["fridman_down_overlap_n"], 0)

        # GSE164241 omission fragility vs GSE173078 opposite negative sign
        g16_frag = rebuilt["donor_omission_fragility"]["gse164241"]
        self.assertEqual(g16_frag["omission_suites_tested"], 6)
        self.assertEqual(g16_frag["omission_suites_with_sign_flip"], 6)
        self.assertEqual(g16_frag["total_omission_fits"], 78)
        self.assertEqual(g16_frag["total_omission_sign_flips"], 13)

        disc = rebuilt["donor_omission_fragility"]["cross_cohort_sign_discordance"]
        self.assertFalse(disc["pooling_allowed"])
        self.assertFalse(disc["sign_agrees_gse173078_vs_gse164241_cell"])
        self.assertFalse(disc["sign_agrees_gse173078_vs_gse83382_bulk"])

        # Non-senescent periodontitis elevation
        perio16 = rebuilt["non_senescent_inflammatory_confound"][
            "gse164241_periodontitis_vs_healthy"
        ]
        self.assertTrue(
            perio16["panel_level_by_score_type"]["common_RNA_weight_partial_mixture"][
                "donor_ranges_disjoint"
            ]
        )
        self.assertGreater(perio16["senmayo_7gene_subset_mean_delta_observed"], 0.9)
        self.assertEqual(perio16["senmayo_7gene_subset_n_positive_observed"], 6)
        self.assertTrue((STUDY_A_DIR / "REPORT.md").is_file())
        self.assertTrue((STUDY_A_DIR / "PROVENANCE.md").is_file())

    def test_study_b_audit_json_pins_four_thin_hallmarks_and_continuity(self) -> None:
        audit_path = STUDY_B_DIR / "audit.json"
        raw = audit_path.read_bytes()
        self.assertEqual(len(raw), PINNED_STUDY_B_AUDIT_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_STUDY_B_AUDIT_SHA256)
        self.assertNotIn(b"\r", raw)

        audit, _ = ops.load_strict_json(audit_path)
        self.assertEqual(audit["schema"], "thin-hallmarks-denominator-audit/1")
        self.assertEqual(audit["scientific_review"], "not_established_by_this_tool")
        self.assertFalse(audit["confirmatory_claim_allowed"])
        self.assertFalse(audit["e4_claim_allowed"])
        self.assertEqual(audit["owner_review_status"], "pending")

        # Cross-referenced geroscience-compound-atlas pins
        pins = audit["cross_referenced_pins"]
        self.assertEqual(
            pins["geroscience_compound_atlas_dossiers_json"]["sha256"],
            "176ec89ebe16a2190119eabb835c6e8f490ffcb0cb2bf0156f07f966050385b2",
        )
        self.assertEqual(
            pins["geroscience_compound_atlas_fetch_receipts_json"]["sha256"],
            "d2621b9854b400d57ba55255b618766867e6048afed89128eaafe4b87dd8b0ee",
        )
        self.assertEqual(
            pins["regen_workbench_frozen_evaluation_py"]["sha256"],
            ops.sha256_file(REPO_ROOT / "tools" / "frozen_evaluation.py"),
        )
        self.assertEqual(
            pins["regen_workbench_verify_dossier_py"]["sha256"],
            ops.sha256_file(REPO_ROOT / "tools" / "verify_dossier.py"),
        )

        # All 4 thin non-epigenetic hallmarks audited with key PMIDs
        hallmarks = [h["hallmark"] for h in audit["hallmark_audits"]]
        self.assertEqual(
            hallmarks,
            [
                "telomere_attrition",
                "loss_of_proteostasis",
                "disabled_macroautophagy",
                "dysbiosis",
            ],
        )
        all_pmids = {
            d["pmid"]
            for h in audit["hallmark_audits"]
            for d in h["cross_referenced_dossiers"]
        }
        for pmid in (
            "22585399",
            "12034875",
            "11387197",
            "25409313",
            "29335378",
            "12937682",
            "31474573",
            "33317695",
            "15146184",
            "20376313",
            "33634751",
            "21980451",
            "21258367",
            "32402267",
            "28826469",
            "31332389",
            "33619379",
        ):
            self.assertIn(pmid, all_pmids)

        # Grouped-split & provenance continuity audit after regen-benchmark-kit retirement
        cont = audit["grouped_split_and_provenance_continuity_audit"]
        self.assertEqual(cont["retired_benchmark_repo"]["repo"], "regen-benchmark-kit")
        self.assertFalse(cont["methods_package_added_to_regen_workbench"])
        pillar_repos = [p["repo"] for p in cont["continuity_pillars"]]
        self.assertEqual(
            pillar_repos,
            ["regen-workbench", "base-editing-evidence", "geroscience-compound-atlas"],
        )
        self.assertTrue((STUDY_B_DIR / "REPORT.md").is_file())
        self.assertTrue((STUDY_B_DIR / "PROVENANCE.md").is_file())

    def test_committed_contribution_reemits_byte_identically_and_matches_pin(
        self,
    ) -> None:
        committed_raw = CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(len(committed_raw), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(ops.sha256_bytes(committed_raw), PINNED_CONTRIBUTION_SHA256)
        self.assertNotIn(b"\r", committed_raw)

        rebuilt = s005.build_operations_contribution(
            scenario_path=SCENARIO_PATH,
            repo_root=REPO_ROOT,
        )
        rebuilt_raw = ops.canonical_json_bytes(rebuilt)
        self.assertEqual(rebuilt_raw, committed_raw)
        self.assertEqual(ops.sha256_bytes(rebuilt_raw), PINNED_CONTRIBUTION_SHA256)

    def test_committed_contribution_passes_hub_validator_with_repo_root(self) -> None:
        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        errors = ops.validate_contribution(
            contrib, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertEqual(errors, [])

    def test_contribution_semantics_capabilities_tasks_13_links_and_dependencies(
        self,
    ) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        self.assertEqual(contrib["schema"], "operations-contribution/3")
        self.assertEqual(contrib["scenario_id"], "settlement-005")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")

        # Capability: software_agent evidence_desk across all 9 sites
        self.assertEqual(len(contrib["capabilities"]), 1)
        cap = contrib["capabilities"][0]
        self.assertEqual(cap["capability_id"], "regen-workbench:evidence-desk-agent")
        self.assertEqual(cap["performer_class"], "software_agent")
        self.assertEqual(
            cap["skills"], ["data_review_evidence", "scheduling_planning"]
        )
        self.assertEqual(cap["max_safety_class"], "S0_software_only")
        self.assertEqual(cap["readiness"], "software")
        self.assertEqual(cap["hours_per_week"], "40")
        self.assertEqual(cap["site_ids"], EXPECTED_AGENT_SITES)

        # Tasks: S0 verification + S3 curation/governance across 8 active sites covering all 11 hallmarks
        self.assertEqual(len(contrib["tasks"]), 2)
        by_id = {task["task_id"]: task for task in contrib["tasks"]}
        t_ver = by_id["regen-workbench:desk-sha256-pin-verification"]
        self.assertEqual(t_ver["safety_class"], "S0_software_only")
        self.assertEqual(t_ver["hours_per_week"], "3")
        self.assertEqual(t_ver["site_ids"], EXPECTED_ACTIVE_CREWED_FIELD_TRANSIT_SITES)
        self.assertIn("29/29 cards", t_ver["title"])
        self.assertIn("52/52 pinned artifacts", t_ver["title"])
        self.assertEqual(t_ver["longevity_hallmarks"], EXPECTED_GROUNDED_HALLMARKS)

        t_gov = by_id["regen-workbench:evidence-desk-curation-governance"]
        self.assertEqual(t_gov["safety_class"], "S3_crew_judgement_only")
        self.assertEqual(t_gov["hours_per_week"], "2")
        self.assertEqual(t_gov["site_ids"], EXPECTED_ACTIVE_CREWED_FIELD_TRANSIT_SITES)
        self.assertEqual(t_gov["longevity_hallmarks"], EXPECTED_GROUNDED_HALLMARKS)

        # Longevity links: 13 honest literature_evidence_only links, all pending, 0 E4
        links = contrib["longevity_links"]
        self.assertEqual(len(links), 13)
        covered_hallmarks = sorted(
            {h for link in links for h in link["hallmarks"]}
        )
        self.assertEqual(covered_hallmarks, EXPECTED_GROUNDED_HALLMARKS)
        observed_depths = {}
        for link in links:
            self.assertTrue(link["link_id"].startswith("regen-workbench:"))
            self.assertEqual(link["evidence_level"], "literature_evidence_only")
            self.assertEqual(link["owner_review_status"], "pending")
            self.assertNotEqual(link["evidence_depth"], "E4_human_or_lifespan")
            self.assertTrue((REPO_ROOT / link["source_ref"]).is_file())
            observed_depths[link["link_id"]] = link["evidence_depth"]
        self.assertEqual(observed_depths, EXPECTED_LINK_EVIDENCE_DEPTH)

        # Study A link explicitly tags both cellular_senescence and chronic_inflammation
        link_by_id = {l["link_id"]: l for l in links}
        self.assertEqual(
            link_by_id["regen-workbench:longevity-senescence-inflammatory-negative-control"][
                "hallmarks"
            ],
            ["cellular_senescence", "chronic_inflammation"],
        )

        # Uncovered hallmark omitted cleanly and explained in longevity_note
        self.assertNotIn("stem_cell_exhaustion", covered_hallmarks)
        self.assertIn("stem_cell_exhaustion", contrib["longevity_note"])

        # Dependencies: 9 active repos only, zero retired repos
        dep_repos = [dep["on_repo"] for dep in contrib["dependencies"]]
        self.assertEqual(dep_repos, EXPECTED_ACTIVE_DEPENDENCIES)
        for retired in RETIRED_REPOS:
            self.assertNotIn(retired, dep_repos)

        # Epistemic gates & framing
        disclaimer = contrib["disclaimer"]
        self.assertIn("BG-001..015", disclaimer)
        self.assertIn("not_assessed", disclaimer)
        self.assertIn("comparative_transit_ledger", disclaimer)
        self.assertIn("physical_flight_ready=false", disclaimer)
        self.assertIn("habitability_assessed=false", disclaimer)
        self.assertIn("not_established_by_this_tool", disclaimer)
        self.assertIn("confirmatory_claim_allowed remains false", disclaimer)

    def test_cli_emit_check_validate_and_symlink_refusal(self) -> None:
        out_path = self.tmp / "emitted.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s005.main(["emit-settlement-005", "--out", str(out_path)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertEqual(out_path.read_bytes(), CONTRIBUTION_PATH.read_bytes())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s005.main(["check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s005.main(["validate", str(CONTRIBUTION_PATH)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("longevity_links=13, dependencies=9", stdout.getvalue())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = ops.main(
                [
                    "validate-contribution",
                    str(CONTRIBUTION_PATH),
                    "--scenario",
                    str(SCENARIO_PATH),
                    "--repo-root",
                    str(REPO_ROOT),
                ]
            )
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("tasks=2, capabilities=1, longevity_links=13, dependencies=9", stdout.getvalue())

        target = self.tmp / "target.json"
        target.write_text("{}", encoding="utf-8")
        link = self.tmp / "link.json"
        link.symlink_to(target)
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s005.main(["emit-settlement-005", "--out", str(link)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", stderr.getvalue())
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")

    def test_validator_rejects_retired_dependency_owner_review_and_bad_refs(
        self,
    ) -> None:
        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        base, _ = ops.load_strict_json(CONTRIBUTION_PATH)

        for retired_repo in ("senescence-module-score", "regen-benchmark-kit"):
            bad_dep = copy.deepcopy(base)
            bad_dep["dependencies"].append(
                {"on_repo": retired_repo, "reason": "must fail retired check"}
            )
            errors = ops.validate_contribution(
                bad_dep, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
            )
            self.assertTrue(any("retired settlement-004 repo" in e for e in errors), errors)

        missing_review = copy.deepcopy(base)
        del missing_review["longevity_links"][0]["owner_review_status"]
        errors = ops.validate_contribution(
            missing_review, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("owner_review_status" in e for e in errors), errors)

        bad_review = copy.deepcopy(base)
        bad_review["longevity_links"][0]["owner_review_status"] = (
            "not_applicable_synthetic_or_curriculum"
        )
        errors = ops.validate_contribution(
            bad_review, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("not_applicable_synthetic_or_curriculum" in e for e in errors), errors)

        missing_ref = copy.deepcopy(base)
        missing_ref["tasks"][0]["source_ref"] = "studies/does-not-exist/REPORT.md"
        errors = ops.validate_contribution(
            missing_ref, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("does not exist" in e for e in errors), errors)

        bad_sha = copy.deepcopy(base)
        bad_sha["scenario_sha256"] = "0" * 64
        errors = ops.validate_contribution(
            bad_sha, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
        )
        self.assertTrue(any("scenario_sha256 mismatch" in e for e in errors), errors)

    def test_no_host_workspace_paths_in_settlement_005_files(self) -> None:
        forbidden = "/" + "workspace" + "/"
        files_to_check = [
            SCENARIO_PATH,
            CONTRIBUTION_PATH,
            VENDORED_CONTRACT_PATH,
            REPO_ROOT / "tools" / "settlement_005_contribution.py",
            REPO_ROOT / "docs" / "settlement-005.md",
            REPO_ROOT / "tests" / "test_settlement_005.py",
            STUDY_A_DIR / "analyze.py",
            STUDY_A_DIR / "results.json",
            STUDY_A_DIR / "REPORT.md",
            STUDY_A_DIR / "PROVENANCE.md",
            STUDY_B_DIR / "audit.json",
            STUDY_B_DIR / "REPORT.md",
            STUDY_B_DIR / "PROVENANCE.md",
        ]
        for path in files_to_check:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(forbidden, text, f"host path found in {path}")

    def test_research_desk_29_of_29_and_prior_settlement_pins_untouched(self) -> None:
        doc = progress.catalog(REPO_ROOT)
        updates = doc["updates"]
        self.assertEqual(len(updates), 29)
        self.assertEqual(
            sum(1 for u in updates if u["availability"]["state"] == "available"),
            29,
        )
        self.assertEqual(
            sum(1 for u in updates if u["byte_verification"]["state"] == "bytes_verified"),
            29,
        )
        self.assertEqual(
            sum(1 for u in updates if u["availability"]["state"] == "unavailable"),
            0,
        )
        self.assertEqual(
            ops.sha256_file(REPO_ROOT / "tools" / "data" / "research-progress.json"),
            "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99",
        )

        prior_pins = {
            "examples/settlement-001/scenario.json": (
                "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00"
            ),
            "examples/settlement-001/contribution.json": (
                "d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435"
            ),
            "examples/settlement-002/scenario.json": (
                "6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea"
            ),
            "examples/settlement-002/contribution.json": (
                "3faf18434a4f4f99cb564e738e40a53df59b9b258ffab2e0f8400a87162f41bf"
            ),
            "examples/settlement-003/scenario.json": (
                "c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6"
            ),
            "examples/settlement-003/operations-contribution.json": (
                "0596b9df5a0b8b956a1df69338f9d971575ed88d21bbfcf03e80ad70a7921abe"
            ),
            "tools/settlement_operations.py": (
                "fb45a5010c0db2917913efa9fc7dfab8d63b81b9a0612ff7718751b9122ec402"
            ),
            "examples/settlement-004/scenario.json": (
                "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
            ),
            "examples/settlement-004/operations-contribution.json": (
                "d3c716580c395eec6f7feabb4fe6b568e0f4b36175f162269b2c322bf72e3d5a"
            ),
            "tools/settlement_004_contract.py": (
                "79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47"
            ),
        }
        for rel, expected_sha in prior_pins.items():
            self.assertEqual(ops.sha256_file(REPO_ROOT / rel), expected_sha, rel)


if __name__ == "__main__":
    unittest.main()
