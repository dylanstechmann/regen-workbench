"""Tests for settlement-002 scenario pin, 7-site Desk contribution emitter, and desk-handoff validator."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import research_progress as progress  # noqa: E402
import settlement_multisite as sm  # noqa: E402

SCENARIO_V2_PATH = ROOT / "examples" / "settlement-002" / "scenario.json"
CONTRIBUTION_V2_PATH = ROOT / "examples" / "settlement-002" / "contribution.json"

PINNED_SCENARIO_V2_BYTES = 9129
PINNED_SCENARIO_V2_SHA256 = (
    "6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea"
)
PINNED_CONTRIBUTION_V2_BYTES = 38049
PINNED_CONTRIBUTION_V2_SHA256 = (
    "3faf18434a4f4f99cb564e738e40a53df59b9b258ffab2e0f8400a87162f41bf"
)

EXPECTED_SORTED_SITES = [
    "earth-subsurface",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "satellite-platform",
    "sky-island",
]

UNMODELED_RESOURCES = (
    "water_l_per_day",
    "floor_area_m2",
    "robot_hours_per_day",
    "drone_flight_minutes_per_day",
    "oxygen_kg_per_day",
    "consumables_kg_per_day",
    "food_kcal_per_day",
)


class SettlementMultisiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def _build_temp_catalog(self) -> Path:
        root = self.tmp / "repo"
        (root / "tools" / "data").mkdir(parents=True)
        (root / "studies" / "a").mkdir(parents=True)

        raw = b'{"ok": true}\n'
        p1 = root / "studies" / "a" / "f1.json"
        p2 = root / "studies" / "a" / "f2.json"
        p3 = root / "studies" / "a" / "f3.json"
        for p in (p1, p2, p3):
            p.write_bytes(raw)

        def make_art(aid: str, rel: str) -> dict:
            return {
                "id": aid,
                "label": aid,
                "path": rel,
                "sha256_lf_text": hashlib.sha256(raw).hexdigest(),
                "bytes_utf8_lf": len(raw),
            }

        doc = {
            "schema_version": 1,
            "updates": [
                {
                    "id": "plant-agriculture-boundary",
                    "title": "Plant",
                    "topic": "Agriculture",
                    "updated_on": "2026-12-01",
                    "evidence_kind": "source_inventory",
                    "result": "Synthetic.",
                    "boundary": "Descriptive.",
                    "next_step": "Review.",
                    "artifacts": [make_art("a1", "studies/a/f1.json")],
                },
                {
                    "id": "editing-independent-unit-coverage",
                    "title": "Editing",
                    "topic": "Editing",
                    "updated_on": "2026-11-29",
                    "evidence_kind": "source_inventory",
                    "result": "Synthetic.",
                    "boundary": "Descriptive.",
                    "next_step": "Review.",
                    "artifacts": [make_art("a2", "studies/a/f2.json")],
                },
                {
                    "id": "habitat-support-interface",
                    "title": "Support",
                    "topic": "Habitat",
                    "updated_on": "2026-11-29",
                    "evidence_kind": "illustrative_model",
                    "result": "Synthetic.",
                    "boundary": "Shape only.",
                    "next_step": "Review.",
                    "artifacts": [make_art("a3", "studies/a/f3.json")],
                },
            ],
        }
        (root / "tools" / "data" / "research-progress.json").write_text(
            json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        return root

    def _sample_desk_handoff(self) -> dict:
        return {
            "schema": "settlement-desk-handoff/1",
            "scenario_id": "settlement-002",
            "repo": "bioprinting-workbench",
            "zone_id": "bio-lab",
            "service_id": "tissue_model_research",
            "synthetic": True,
            "scientific_review": "unrecorded_in_catalog",
            "confirmatory_claim_allowed": False,
            "summary": (
                "Synthetic 7-site tissue_model_research handoff fixture; "
                "BG-001..015 UNRESOLVED and sustainability not_assessed."
            ),
            "pinned_artifacts": [
                {
                    "path": "examples/settlement-002/scenario.json",
                    "sha256": PINNED_SCENARIO_V2_SHA256,
                    "bytes": PINNED_SCENARIO_V2_BYTES,
                    "role": "vendored_scenario_v2",
                },
                {
                    "path": "examples/settlement-002/contribution.json",
                    "sha256": "a" * 64,
                    "bytes": 12345,
                    "role": "settlement_contribution_v2",
                },
            ],
            "open_gates": [
                "BG-001..015 remain UNRESOLVED.",
                "Sustainability remains not_assessed across all 7 sites.",
            ],
            "generated_by": "node scripts/export-settlement-002.mjs --desk-out examples/settlement-002/desk-handoff.json",
        }

    def test_vendored_scenario_v2_pin_and_structure(self):
        raw = SCENARIO_V2_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_SCENARIO_V2_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_SCENARIO_V2_SHA256)
        self.assertNotIn(b"\r", raw)

        scenario, sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        self.assertEqual(sha, PINNED_SCENARIO_V2_SHA256)
        self.assertEqual(scenario["schema"], "settlement-scenario/2")
        self.assertEqual(scenario["scenario_id"], "settlement-002")
        self.assertIs(scenario["synthetic"], True)
        self.assertEqual(scenario["horizon_days"], 30)
        self.assertEqual(scenario["population"], {"residents": 24})
        self.assertEqual(sorted(s["site_id"] for s in scenario["sites"]), EXPECTED_SORTED_SITES)
        self.assertEqual([d["site_id"] for d in scenario["deferred_sites"]], ["deep-space-ship"])
        self.assertEqual(len(scenario["resources"]), 9)
        self.assertEqual(len(scenario["zones"]), 10)
        self.assertEqual(len(scenario["services"]), 17)

    def test_committed_contribution_v2_matches_emitter_and_pins(self):
        built = sm.build_contribution_v2(SCENARIO_V2_PATH, repo_root=ROOT)
        built_bytes = sm.canonical_json_bytes(built)
        committed_bytes = CONTRIBUTION_V2_PATH.read_bytes()

        self.assertEqual(committed_bytes, built_bytes)
        self.assertNotIn(b"\r", committed_bytes)
        self.assertEqual(len(committed_bytes), PINNED_CONTRIBUTION_V2_BYTES)
        self.assertEqual(
            hashlib.sha256(committed_bytes).hexdigest(), PINNED_CONTRIBUTION_V2_SHA256
        )

        scenario, scenario_sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        self.assertEqual(sm.validate_contribution_v2(built, scenario, scenario_sha), [])

    def test_seven_site_profiles_resources_services_and_gates_invariants(self):
        scenario, scenario_sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        contrib, _ = sm.load_strict_json(CONTRIBUTION_V2_PATH)

        self.assertEqual(set(contrib.keys()), sm.REQUIRED_CONTRIBUTION_V2_KEYS)
        self.assertEqual(contrib["schema"], "settlement-contribution/2")
        self.assertEqual(contrib["scenario_id"], "settlement-002")
        self.assertEqual(contrib["scenario_sha256"], scenario_sha)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")
        self.assertIs(contrib["synthetic"], True)

        profiles = contrib["site_profiles"]
        self.assertEqual([sp["site_id"] for sp in profiles], EXPECTED_SORTED_SITES)
        by_site = {sp["site_id"]: sp for sp in profiles}

        crewed_remote = (
            "earth-underwater",
            "mars-subsurface",
            "moon-subsurface",
            "orbital-station",
            "sky-island",
        )
        self.assertEqual(by_site["earth-subsurface"]["applicability"], "applicable")
        for sid in crewed_remote:
            self.assertEqual(by_site[sid]["applicability"], "limited_envelope")
        self.assertEqual(by_site["satellite-platform"]["applicability"], "limited_envelope")

        for sid, sp in by_site.items():
            with self.subTest(site_id=sid):
                self.assertEqual(set(sp.keys()), sm.REQUIRED_SITE_PROFILE_KEYS)
                self.assertEqual(
                    [r["resource"] for r in sp["resources"]], scenario["resources"]
                )
                by_res = {r["resource"]: r for r in sp["resources"]}
                if sid == "satellite-platform":
                    self.assertEqual(by_res["crew_hours_per_day"]["value"], 0.0)
                    self.assertEqual(
                        by_res["crew_hours_per_day"]["status"], "declared_assumption"
                    )
                    self.assertEqual(by_res["electricity_kwh_per_day"]["value"], 0.24)
                    self.assertEqual(
                        by_res["electricity_kwh_per_day"]["status"], "declared_assumption"
                    )
                else:
                    self.assertEqual(by_res["crew_hours_per_day"]["value"], 0.84)
                    self.assertEqual(
                        by_res["crew_hours_per_day"]["status"], "declared_assumption"
                    )
                    self.assertEqual(by_res["electricity_kwh_per_day"]["value"], 1.41)
                    self.assertEqual(
                        by_res["electricity_kwh_per_day"]["status"], "declared_assumption"
                    )

                for unmodeled_name in UNMODELED_RESOURCES:
                    self.assertEqual(by_res[unmodeled_name]["status"], "not_assessed")
                    self.assertIsNone(by_res[unmodeled_name]["value"])

        services = {(s["service_id"], s["direction"]): s for s in contrib["services"]}
        self.assertEqual(services[("evidence_desk", "provides")]["counterpart_zone"], None)
        self.assertEqual(services[("evidence_desk", "provides")]["status"], "derived")

        expected_needs = {
            "tissue_model_research": "bio-lab",
            "oxygen_transport_modeling": "bio-lab",
            "organoid_phenotype_readout": "bio-lab",
            "crop_trait_evidence": "gene-editing-evidence",
            "ocular_pharmacology_evidence": "medical-research",
            "perfusion_life_support_modeling": "neonatal-support-research",
            "power_and_water_utilities": "life-support",
        }
        self.assertEqual(len(contrib["services"]), 1 + len(expected_needs))
        for sid, zone in expected_needs.items():
            self.assertIn((sid, "needs"), services)
            self.assertEqual(services[(sid, "needs")]["counterpart_zone"], zone)

        gates_text = "\n".join(contrib["gates"])
        for required_token in (
            "BG-001..015",
            "deep-space-ship",
            "not_assessed",
            "scientific_review",
            "confirmatory_claim_allowed=false",
            "settlement-desk-handoff/1",
        ):
            self.assertIn(required_token, gates_text)
        self.assertEqual(len(contrib["gates"]), len(set(contrib["gates"])))

    def test_emitter_scales_crewed_sites_while_keeping_satellite_mirror_constant(self):
        root = self._build_temp_catalog()
        contrib = sm.build_contribution_v2(SCENARIO_V2_PATH, repo_root=root)
        by_site = {sp["site_id"]: sp for sp in contrib["site_profiles"]}

        for sid in ("earth-subsurface", "moon-subsurface", "mars-subsurface", "earth-underwater", "orbital-station", "sky-island"):
            res = {r["resource"]: r for r in by_site[sid]["resources"]}
            self.assertEqual(res["crew_hours_per_day"]["value"], 0.075)
            self.assertEqual(res["electricity_kwh_per_day"]["value"], 1.21875)

        sat_res = {r["resource"]: r for r in by_site["satellite-platform"]["resources"]}
        self.assertEqual(sat_res["crew_hours_per_day"]["value"], 0.0)
        self.assertEqual(sat_res["electricity_kwh_per_day"]["value"], 0.24)

    def test_contribution_v2_validator_rejects_mutations(self):
        scenario, scenario_sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        base, _ = sm.load_strict_json(CONTRIBUTION_V2_PATH)

        missing_site = copy.deepcopy(base)
        missing_site["site_profiles"] = missing_site["site_profiles"][:-1]
        self.assertTrue(sm.validate_contribution_v2(missing_site, scenario, scenario_sha))

        bad_app = copy.deepcopy(base)
        bad_app["site_profiles"][0]["applicability"] = "maybe"
        self.assertTrue(sm.validate_contribution_v2(bad_app, scenario, scenario_sha))

        imputed = copy.deepcopy(base)
        for r in imputed["site_profiles"][0]["resources"]:
            if r["resource"] == "water_l_per_day":
                r["value"] = 0
        self.assertTrue(sm.validate_contribution_v2(imputed, scenario, scenario_sha))

        null_assumed = copy.deepcopy(base)
        for r in null_assumed["site_profiles"][0]["resources"]:
            if r["resource"] == "crew_hours_per_day":
                r["value"] = None
        self.assertTrue(sm.validate_contribution_v2(null_assumed, scenario, scenario_sha))

        bad_sha = copy.deepcopy(base)
        bad_sha["scenario_sha256"] = "0" * 64
        self.assertTrue(sm.validate_contribution_v2(bad_sha, scenario, scenario_sha))

    def test_validate_desk_handoff_accepts_valid_packets_and_cli(self):
        scenario, scenario_sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        packet = self._sample_desk_handoff()
        self.assertEqual(
            sm.validate_desk_handoff(
                packet,
                scenario,
                scenario_sha,
                expected_scenario_bytes=PINNED_SCENARIO_V2_BYTES,
            ),
            [],
        )

        # Also accepts not_established_by_this_tool as scientific_review
        alt = copy.deepcopy(packet)
        alt["scientific_review"] = "not_established_by_this_tool"
        self.assertEqual(
            sm.validate_desk_handoff(
                alt,
                scenario,
                scenario_sha,
                expected_scenario_bytes=PINNED_SCENARIO_V2_BYTES,
            ),
            [],
        )

        handoff_file = self.tmp / "desk-handoff.json"
        handoff_file.write_bytes(sm.canonical_json_bytes(packet))

        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc = sm.main(["validate-desk-handoff", str(handoff_file)])
        self.assertEqual(rc, 0)
        self.assertIn("OK:", out_buf.getvalue())
        self.assertIn("repo=bioprinting-workbench", out_buf.getvalue())

        json_buf = io.StringIO()
        with redirect_stdout(json_buf):
            rc = sm.main(["validate-desk-handoff", str(handoff_file), "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(json_buf.getvalue())
        self.assertEqual(parsed["schema"], sm.DESK_HANDOFF_CHECK_SCHEMA)
        self.assertEqual(parsed["source_schema"], sm.DESK_HANDOFF_SCHEMA)
        self.assertIs(parsed["bytes_verified"], True)
        self.assertEqual(parsed["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(parsed["reported_scientific_review"], "unrecorded_in_catalog")
        self.assertIs(parsed["confirmatory_claim_allowed"], False)
        self.assertEqual(parsed["sustainability"], "not_assessed")
        self.assertEqual(parsed["artifact_count"], 2)
        self.assertEqual(parsed["open_gate_count"], 2)

    def test_validate_desk_handoff_rejects_invalid_and_unsafe_packets(self):
        scenario, scenario_sha = sm.load_scenario_v2(SCENARIO_V2_PATH)
        base = self._sample_desk_handoff()

        cases: list[tuple[str, dict]] = []

        bad_schema = copy.deepcopy(base)
        bad_schema["schema"] = "settlement-desk-handoff/2"
        cases.append(("bad_schema", bad_schema))

        bad_scenario = copy.deepcopy(base)
        bad_scenario["scenario_id"] = "settlement-001"
        cases.append(("bad_scenario_id", bad_scenario))

        bad_synth = copy.deepcopy(base)
        bad_synth["synthetic"] = False
        cases.append(("synthetic_false", bad_synth))

        bad_repo_zone = copy.deepcopy(base)
        bad_repo_zone["zone_id"] = "medical-research"
        cases.append(("repo_zone_mismatch", bad_repo_zone))

        bad_service = copy.deepcopy(base)
        bad_service["service_id"] = "ocular_pharmacology_evidence"
        cases.append(("service_zone_mismatch", bad_service))

        bad_review = copy.deepcopy(base)
        bad_review["scientific_review"] = "peer_reviewed"
        cases.append(("bad_scientific_review", bad_review))

        bad_claim = copy.deepcopy(base)
        bad_claim["confirmatory_claim_allowed"] = True
        cases.append(("confirmatory_true", bad_claim))

        empty_gates = copy.deepcopy(base)
        empty_gates["open_gates"] = []
        cases.append(("empty_open_gates", empty_gates))

        dup_gates = copy.deepcopy(base)
        dup_gates["open_gates"] = ["same", "same"]
        cases.append(("duplicate_open_gates", dup_gates))

        empty_artifacts = copy.deepcopy(base)
        empty_artifacts["pinned_artifacts"] = []
        cases.append(("empty_pinned_artifacts", empty_artifacts))

        traversal_path = copy.deepcopy(base)
        traversal_path["pinned_artifacts"][1]["path"] = "../secret.json"
        cases.append(("path_traversal", traversal_path))

        abs_path = copy.deepcopy(base)
        abs_path["pinned_artifacts"][1]["path"] = "/etc/passwd"
        cases.append(("abs_path", abs_path))

        bad_sha = copy.deepcopy(base)
        bad_sha["pinned_artifacts"][1]["sha256"] = "not-a-sha"
        cases.append(("bad_artifact_sha", bad_sha))

        bad_scenario_pin = copy.deepcopy(base)
        bad_scenario_pin["pinned_artifacts"][0]["sha256"] = "0" * 64
        cases.append(("scenario_pin_mismatch", bad_scenario_pin))

        bad_scenario_bytes = copy.deepcopy(base)
        bad_scenario_bytes["pinned_artifacts"][0]["bytes"] = 999
        cases.append(("scenario_bytes_mismatch", bad_scenario_bytes))

        bool_bytes = copy.deepcopy(base)
        bool_bytes["pinned_artifacts"][1]["bytes"] = True
        cases.append(("bool_bytes", bool_bytes))

        dup_path = copy.deepcopy(base)
        dup_path["pinned_artifacts"].append(copy.deepcopy(dup_path["pinned_artifacts"][1]))
        cases.append(("duplicate_artifact_path", dup_path))

        extra_key = copy.deepcopy(base)
        extra_key["unexpected_field"] = 123
        cases.append(("unexpected_top_key", extra_key))

        missing_key = copy.deepcopy(base)
        del missing_key["summary"]
        cases.append(("missing_summary", missing_key))

        for label, mutated in cases:
            with self.subTest(case=label):
                errs = sm.validate_desk_handoff(
                    mutated,
                    scenario,
                    scenario_sha,
                    expected_scenario_bytes=PINNED_SCENARIO_V2_BYTES,
                )
                self.assertTrue(errs, f"Expected errors for case {label}")

        # CLI returns exit 2 on invalid packet
        bad_file = self.tmp / "bad-handoff.json"
        bad_file.write_bytes(sm.canonical_json_bytes(bad_claim))
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = sm.main(["validate-desk-handoff", str(bad_file)])
        self.assertEqual(rc, 2)
        self.assertIn("INVALID:", err_buf.getvalue())

        # Symlink input refused
        good_file = self.tmp / "good-handoff.json"
        good_file.write_bytes(sm.canonical_json_bytes(base))
        link_file = self.tmp / "link-handoff.json"
        try:
            link_file.symlink_to(good_file)
        except OSError:
            return
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = sm.main(["validate-desk-handoff", str(link_file)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", err_buf.getvalue())

    def test_cli_emit_validate_ops_summary_and_strict_json(self):
        out_path = self.tmp / "out" / "contribution.json"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = sm.main(["emit", "--out", str(out_path)])
        self.assertEqual(rc, 0)
        self.assertEqual(out_path.read_bytes(), CONTRIBUTION_V2_PATH.read_bytes())

        val_buf = io.StringIO()
        with redirect_stdout(val_buf):
            rc = sm.main(["validate", str(out_path)])
        self.assertEqual(rc, 0)
        self.assertIn("OK:", val_buf.getvalue())
        self.assertIn("sites=7", val_buf.getvalue())

        ops_buf = io.StringIO()
        with redirect_stdout(ops_buf):
            rc = sm.main(["ops-summary"])
        self.assertEqual(rc, 0)
        ops = json.loads(ops_buf.getvalue())
        self.assertEqual(ops["schema"], sm.MULTISITE_OPS_SCHEMA)
        self.assertEqual(len(ops["sites"]), 7)
        self.assertEqual(ops["scientific_review"], "not_established_by_this_tool")
        self.assertIs(ops["confirmatory_claim_allowed"], False)
        self.assertEqual(ops["sustainability"], "not_assessed")
        self.assertEqual(
            ops["pending_handoff_repos"],
            [
                "bioprinting-workbench",
                "organoid-oxygen-lab",
                "organoid-phenotyping",
                "iris-color-without-contacts",
            ],
        )

        dup_path = self.tmp / "dup.json"
        dup_path.write_text('{"a": 1, "a": 2}\n', encoding="utf-8")
        with self.assertRaises(sm.SettlementMultisiteError):
            sm.load_strict_json(dup_path)

        nan_path = self.tmp / "nan.json"
        nan_path.write_text('{"x": NaN}\n', encoding="utf-8")
        with self.assertRaises(sm.SettlementMultisiteError):
            sm.load_strict_json(nan_path)

    def test_settlement_001_and_research_progress_29_of_29_remain_intact(self):
        # Verify settlement-001 pins were never altered
        s1_pins = {
            "examples/settlement-001/scenario.json": (
                6432,
                "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00",
            ),
            "examples/settlement-001/contribution.json": (
                10057,
                "d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435",
            ),
            "studies/settlement-001-balance-2026-12-01/balance-report.json": (
                138831,
                "738b3e269be66335c4808309abc289da21cbb8b15ed03d208cdf08b0543756e8",
            ),
        }
        for rel, (size, digest) in s1_pins.items():
            with self.subTest(path=rel):
                raw = (ROOT / rel).read_bytes()
                self.assertEqual(len(raw), size)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)

        # Verify Research Desk catalog stays 29/29 verified (52 artifacts)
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
