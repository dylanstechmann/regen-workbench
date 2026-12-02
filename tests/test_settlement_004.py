"""Tests for settlement-004 vendored contract, operations contribution emitter, and pins."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import io
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import research_progress as progress  # noqa: E402
import settlement_004_contract as ops  # noqa: E402
import settlement_004_contribution as s004  # noqa: E402

SCENARIO_PATH = REPO_ROOT / "examples" / "settlement-004" / "scenario.json"
CONTRIBUTION_PATH = (
    REPO_ROOT / "examples" / "settlement-004" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = REPO_ROOT / "tools" / "settlement_004_contract.py"

PINNED_SCENARIO_BYTES = 12094
PINNED_SCENARIO_SHA256 = (
    "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
)
PINNED_VENDORED_CONTRACT_BYTES = 47100
PINNED_VENDORED_CONTRACT_SHA256 = (
    "79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47"
)
PINNED_CONTRIBUTION_BYTES = 15269
PINNED_CONTRIBUTION_SHA256 = (
    "d3c716580c395eec6f7feabb4fe6b568e0f4b36175f162269b2c322bf72e3d5a"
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
    "cellular_senescence",
    "deregulated_nutrient_sensing",
    "epigenetic_alterations",
    "genomic_instability",
    "mitochondrial_dysfunction",
]
EXPECTED_LINK_EVIDENCE_DEPTH = {
    "regen-workbench:longevity-cellular-senescence-endothelial": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin": "E3_in_vivo_model",
    "regen-workbench:longevity-epigenetic-transient-reprogramming": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-genomic-instability-editing-denominators": "E2_target_engagement",
    "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility": "E3_in_vivo_model",
    "regen-workbench:longevity-mitochondrial-ss31-exposure-audit": "E3_in_vivo_model",
}
EXPECTED_NEW_LONGEVITY_SIBLINGS = (
    "anagen",
    "geroscience-compound-atlas",
    "regen-benchmark-kit",
    "senescence-module-score",
    "senolytic-likeness-screen",
)


class Settlement004Tests(unittest.TestCase):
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
        self.assertEqual(ops.validate_scenario(scenario), [])
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/2")
        self.assertEqual(scenario["scenario_id"], "settlement-004")
        self.assertEqual(len(scenario["sites"]), 9)
        self.assertEqual(len(scenario["contributing_repos"]), 20)
        self.assertIn("regen-workbench", scenario["contributing_repos"])
        for sibling in EXPECTED_NEW_LONGEVITY_SIBLINGS:
            self.assertIn(sibling, scenario["contributing_repos"])

        ship = next(s for s in scenario["sites"] if s["site_id"] == "deep-space-ship")
        self.assertEqual(ship["tier"], "comparative_transit_ledger")
        self.assertEqual(len(scenario["evidence_depth_grades"]), 7)

    def test_vendored_contract_module_matches_hub_pin(self) -> None:
        raw = VENDORED_CONTRACT_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_VENDORED_CONTRACT_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_VENDORED_CONTRACT_SHA256)

    def test_committed_contribution_reemits_byte_identically_and_matches_pin(
        self,
    ) -> None:
        committed_raw = CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(len(committed_raw), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(ops.sha256_bytes(committed_raw), PINNED_CONTRIBUTION_SHA256)
        self.assertNotIn(b"\r", committed_raw)

        rebuilt = s004.build_operations_contribution(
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
            contrib, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertEqual(errors, [])

    def test_contribution_semantics_capabilities_tasks_links_and_dependencies(
        self,
    ) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        self.assertEqual(contrib["schema"], "operations-contribution/2")
        self.assertEqual(contrib["scenario_id"], "settlement-004")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")

        # Capability: software_agent evidence_desk across all 9 sites (including deep-space-ship)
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
        self.assertEqual(cap["status"], "declared_assumption")
        self.assertEqual(cap["site_ids"], EXPECTED_AGENT_SITES)
        self.assertEqual(len(cap["site_ids"]), 9)
        self.assertIn("deep-space-ship", cap["site_ids"])

        # Tasks: S0 verification + S3 curation/governance across 8 active crewed/field/transit sites
        self.assertEqual(len(contrib["tasks"]), 2)
        by_id = {task["task_id"]: task for task in contrib["tasks"]}
        self.assertIn("regen-workbench:desk-sha256-pin-verification", by_id)
        self.assertIn("regen-workbench:evidence-desk-curation-governance", by_id)

        t_ver = by_id["regen-workbench:desk-sha256-pin-verification"]
        self.assertEqual(t_ver["safety_class"], "S0_software_only")
        self.assertEqual(t_ver["required_skills"], ["data_review_evidence"])
        self.assertEqual(t_ver["hours_per_week"], "3")
        self.assertEqual(t_ver["site_ids"], EXPECTED_ACTIVE_CREWED_FIELD_TRANSIT_SITES)
        self.assertEqual(len(t_ver["site_ids"]), 8)
        self.assertIn("deep-space-ship", t_ver["site_ids"])
        self.assertNotIn("satellite-platform", t_ver["site_ids"])
        self.assertIn("29/29 cards", t_ver["title"])
        self.assertIn("52/52 pinned artifacts", t_ver["title"])
        self.assertEqual(t_ver["longevity_hallmarks"], EXPECTED_GROUNDED_HALLMARKS)

        t_gov = by_id["regen-workbench:evidence-desk-curation-governance"]
        self.assertEqual(t_gov["safety_class"], "S3_crew_judgement_only")
        self.assertEqual(t_gov["required_skills"], ["data_review_evidence"])
        self.assertEqual(t_gov["hours_per_week"], "2")
        self.assertEqual(t_gov["site_ids"], EXPECTED_ACTIVE_CREWED_FIELD_TRANSIT_SITES)
        self.assertEqual(len(t_gov["site_ids"]), 8)
        self.assertEqual(t_gov["longevity_hallmarks"], EXPECTED_GROUNDED_HALLMARKS)

        # Longevity links: 6 literature-backed links with honest evidence_depth grades
        links = contrib["longevity_links"]
        self.assertEqual(len(links), 6)
        covered_hallmarks = sorted(
            {h for link in links for h in link["hallmarks"]}
        )
        self.assertEqual(covered_hallmarks, EXPECTED_GROUNDED_HALLMARKS)
        observed_depths = {}
        for link in links:
            self.assertTrue(link["link_id"].startswith("regen-workbench:"))
            self.assertEqual(link["evidence_level"], "literature_evidence_only")
            self.assertNotEqual(link["evidence_depth"], "E4_human_or_lifespan")
            self.assertTrue((REPO_ROOT / link["source_ref"]).is_file())
            observed_depths[link["link_id"]] = link["evidence_depth"]
        self.assertEqual(observed_depths, EXPECTED_LINK_EVIDENCE_DEPTH)

        # Uncovered hallmarks omitted cleanly and explained in longevity_note
        for omitted in (
            "altered_intercellular_communication",
            "chronic_inflammation",
            "disabled_macroautophagy",
            "dysbiosis",
            "loss_of_proteostasis",
            "stem_cell_exhaustion",
            "telomere_attrition",
        ):
            self.assertNotIn(omitted, covered_hallmarks)
            self.assertIn(omitted, contrib["longevity_note"])

        # Dependencies cross-link all 5 newly integrated sibling longevity repos
        dep_repos = [dep["on_repo"] for dep in contrib["dependencies"]]
        self.assertEqual(len(dep_repos), 13)
        self.assertEqual(dep_repos, sorted(dep_repos))
        for sibling in EXPECTED_NEW_LONGEVITY_SIBLINGS:
            self.assertIn(sibling, dep_repos)

        # Framing and epistemic gates
        disclaimer = contrib["disclaimer"]
        self.assertIn("BG-001..015", disclaimer)
        self.assertIn("not_assessed", disclaimer)
        self.assertIn("comparative_transit_ledger", disclaimer)
        self.assertIn("physical_flight_ready=false", disclaimer)
        self.assertIn("habitability_assessed=false", disclaimer)
        self.assertIn("confirmatory_claim_allowed remains false", disclaimer)

    def test_cli_emit_check_validate_and_regen_subcommand(self) -> None:
        out_path = self.tmp / "emitted.json"
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s004.main(["emit-settlement-004", "--out", str(out_path)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertEqual(out_path.read_bytes(), CONTRIBUTION_PATH.read_bytes())

        # Validate via tools/settlement_004_contribution.py check
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s004.main(["check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())

        # Validate via vendored tools/settlement_004_contract.py CLI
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
        self.assertIn("tasks=2, capabilities=1, longevity_links=6", stdout.getvalue())

        # Equivalent regen.py CLI subcommand emit-settlement-004
        regen_out = self.tmp / "regen-emitted.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            regen.cmd_emit_settlement_004(["--out", str(regen_out)])
        self.assertEqual(regen_out.read_bytes(), CONTRIBUTION_PATH.read_bytes())
        self.assertIn("emit-settlement-004", regen.COMMANDS)

    def test_validator_rejects_bad_source_ref_pin_prefix_and_evidence_depth(
        self,
    ) -> None:
        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        base, _ = ops.load_strict_json(CONTRIBUTION_PATH)

        missing_ref = copy.deepcopy(base)
        missing_ref["tasks"][0]["source_ref"] = "studies/does-not-exist/REPORT.md"
        errors = ops.validate_contribution(
            missing_ref, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertTrue(any("does not exist" in e for e in errors), errors)

        traversal_ref = copy.deepcopy(base)
        traversal_ref["capabilities"][0]["source_ref"] = "../outside.py"
        errors = ops.validate_contribution(
            traversal_ref, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertTrue(any("repo-relative POSIX path" in e for e in errors), errors)

        bad_sha = copy.deepcopy(base)
        bad_sha["scenario_sha256"] = "0" * 64
        errors = ops.validate_contribution(
            bad_sha, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertTrue(any("scenario_sha256 mismatch" in e for e in errors), errors)

        bad_prefix = copy.deepcopy(base)
        bad_prefix["longevity_links"][0]["link_id"] = "other-repo:bad-id"
        errors = ops.validate_contribution(
            bad_prefix, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertTrue(any("must start with 'regen-workbench:'" in e for e in errors), errors)

        bad_depth = copy.deepcopy(base)
        bad_depth["longevity_links"][0]["evidence_depth"] = "E9_unsupported"
        errors = ops.validate_contribution(
            bad_depth, scenario, scenario_sha, repo_root=REPO_ROOT
        )
        self.assertTrue(any("evidence_depth" in e for e in errors), errors)

    def test_emit_refuses_symlink_output_path(self) -> None:
        target = self.tmp / "target.json"
        target.write_text("{}", encoding="utf-8")
        link = self.tmp / "link.json"
        link.symlink_to(target)

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s004.main(["emit-settlement-004", "--out", str(link)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", stderr.getvalue())
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")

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

        # Verify settlement-001, settlement-002, settlement-003, and settlement_operations.py pins untouched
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
        }
        for rel, expected_sha in prior_pins.items():
            path = REPO_ROOT / rel
            self.assertEqual(ops.sha256_file(path), expected_sha, rel)


if __name__ == "__main__":
    unittest.main()
