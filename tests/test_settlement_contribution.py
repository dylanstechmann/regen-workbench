"""Tests for settlement-001 scenario pin, Research Desk coverage summary, and contribution emitter."""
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
import settlement_contribution as sc  # noqa: E402

SCENARIO_PATH = ROOT / "examples" / "settlement-001" / "scenario.json"
CONTRIBUTION_PATH = ROOT / "examples" / "settlement-001" / "contribution.json"

PINNED_SCENARIO_BYTES = 6432
PINNED_SCENARIO_SHA256 = (
    "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00"
)
PINNED_CONTRIBUTION_BYTES = 10057
PINNED_CONTRIBUTION_SHA256 = (
    "d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435"
)


class SettlementContributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def _build_temp_catalog(self, *, mutate_plant: bool = False, delete_womb: bool = False) -> Path:
        root = self.tmp / "repo"
        (root / "tools" / "data").mkdir(parents=True)
        (root / "studies" / "plant").mkdir(parents=True)
        (root / "studies" / "editing").mkdir(parents=True)
        (root / "studies" / "womb").mkdir(parents=True)

        plant_file = root / "studies" / "plant" / "rollup.json"
        edit_file = root / "studies" / "editing" / "rollup.json"
        womb_file = root / "studies" / "womb" / "receipt.json"

        plant_bytes = b'{"plant": true}\n'
        edit_bytes = b'{"editing": true}\n'
        womb_bytes = b'{"womb": true}\n'

        plant_file.write_bytes(plant_bytes)
        edit_file.write_bytes(edit_bytes)
        womb_file.write_bytes(womb_bytes)

        def make_artifact(aid: str, rel: str, raw: bytes) -> dict:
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
                    "title": "Plant boundary",
                    "topic": "Plant genome editing and agriculture",
                    "updated_on": "2026-12-01",
                    "evidence_kind": "source_inventory",
                    "result": "Synthetic fixture.",
                    "boundary": "Descriptive only.",
                    "next_step": "Review.",
                    "artifacts": [
                        make_artifact("rollup", "studies/plant/rollup.json", plant_bytes)
                    ],
                },
                {
                    "id": "editing-independent-unit-coverage",
                    "title": "Editing coverage",
                    "topic": "Genome repair and aging evidence",
                    "updated_on": "2026-11-29",
                    "evidence_kind": "source_inventory",
                    "result": "Synthetic fixture.",
                    "boundary": "Descriptive only.",
                    "next_step": "Review.",
                    "artifacts": [
                        make_artifact("rollup", "studies/editing/rollup.json", edit_bytes)
                    ],
                },
                {
                    "id": "habitat-support-interface",
                    "title": "Support interface",
                    "topic": "Habitat life-support accounting",
                    "updated_on": "2026-11-29",
                    "evidence_kind": "illustrative_model",
                    "result": "Synthetic fixture.",
                    "boundary": "Shape validation only.",
                    "next_step": "Review.",
                    "artifacts": [
                        make_artifact("receipt", "studies/womb/receipt.json", womb_bytes)
                    ],
                },
            ],
        }
        (root / "tools" / "data" / "research-progress.json").write_text(
            json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        if mutate_plant:
            plant_file.write_bytes(b'{"plant": false}\n')
        if delete_womb:
            womb_file.unlink()
        return root

    def test_vendored_scenario_pin_matches_canonical_bytes(self):
        raw = SCENARIO_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_SCENARIO_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_SCENARIO_SHA256)
        self.assertNotIn(b"\r", raw)
        scenario, sha = sc.load_scenario(SCENARIO_PATH)
        self.assertEqual(sha, PINNED_SCENARIO_SHA256)
        self.assertEqual(scenario["schema"], "settlement-scenario/1")
        self.assertEqual(scenario["scenario_id"], "settlement-001")
        self.assertIs(scenario["synthetic"], True)
        self.assertEqual(scenario["default_site"], "earth-subsurface")

    def test_live_desk_coverage_summary_preserves_three_states(self):
        summary = sc.settlement_coverage_summary(ROOT)
        self.assertEqual(summary["schema"], sc.COVERAGE_SUMMARY_SCHEMA)
        self.assertEqual(summary["scenario_id"], "settlement-001")
        self.assertEqual(summary["repo"], "regen-workbench")
        self.assertEqual(summary["zone_id"], "medical-research")
        self.assertIs(summary["synthetic"], True)
        self.assertEqual(summary["sustainability"], "not_assessed")
        self.assertEqual(summary["bg_gates_status"], "BG-001..015 UNRESOLVED")
        self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")
        self.assertIs(summary["confirmatory_claim_allowed"], False)

        totals = summary["catalog_totals"]
        self.assertGreaterEqual(totals["entry_count"], 29)
        self.assertEqual(totals["available_entry_count"], totals["entry_count"])
        self.assertEqual(totals["bytes_verified_entry_count"], totals["entry_count"])
        self.assertEqual(totals["pin_mismatch_entry_count"], 0)
        self.assertEqual(totals["unavailable_entry_count"], 0)
        self.assertGreaterEqual(totals["declared_artifact_count"], 52)
        self.assertEqual(totals["matched_artifact_count"], totals["declared_artifact_count"])
        self.assertEqual(totals["scientific_review_unrecorded_count"], totals["entry_count"])

        self.assertEqual(
            summary["stream_counts"],
            {
                "total_streams": 6,
                "indexed_verified_streams": 2,
                "indexed_needs_review_streams": 0,
                "pending_streams": 4,
            },
        )
        by_service = {s["service_id"]: s for s in summary["streams"]}
        self.assertEqual(by_service["crop_trait_evidence"]["desk_status"], "indexed_verified")
        self.assertEqual(
            by_service["perfusion_life_support_modeling"]["desk_status"], "indexed_verified"
        )
        for pending_id in (
            "tissue_model_research",
            "oxygen_transport_modeling",
            "organoid_phenotype_readout",
            "ocular_pharmacology_evidence",
        ):
            self.assertEqual(by_service[pending_id]["desk_status"], "pending")
            self.assertGreaterEqual(by_service[pending_id]["staged_receipts_present_count"], 1)
            self.assertEqual(
                by_service[pending_id]["scientific_review"], "not_established_by_this_tool"
            )

        habitat = summary["related_habitat_desk_cards"]
        self.assertEqual(len(habitat["available_card_ids"]), 6)
        self.assertEqual(len(habitat["bytes_verified_card_ids"]), 6)

    def test_coverage_summary_separates_pin_mismatch_and_unavailable(self):
        root = self._build_temp_catalog(mutate_plant=True, delete_womb=True)
        summary = sc.settlement_coverage_summary(root)
        totals = summary["catalog_totals"]
        self.assertEqual(totals["entry_count"], 3)
        self.assertEqual(totals["available_entry_count"], 1)
        self.assertEqual(totals["bytes_verified_entry_count"], 1)
        self.assertEqual(totals["pin_mismatch_entry_count"], 1)
        self.assertEqual(totals["unavailable_entry_count"], 1)
        self.assertEqual(totals["declared_artifact_count"], 3)
        self.assertEqual(totals["matched_artifact_count"], 1)

        self.assertEqual(
            summary["stream_counts"],
            {
                "total_streams": 6,
                "indexed_verified_streams": 0,
                "indexed_needs_review_streams": 2,
                "pending_streams": 4,
            },
        )
        by_service = {s["service_id"]: s for s in summary["streams"]}
        crop = by_service["crop_trait_evidence"]
        self.assertEqual(crop["desk_status"], "indexed_needs_review")
        self.assertEqual(crop["pin_mismatch_card_ids"], ["plant-agriculture-boundary"])
        self.assertEqual(crop["available_card_ids"], ["editing-independent-unit-coverage"])
        self.assertEqual(crop["bytes_verified_card_ids"], ["editing-independent-unit-coverage"])

        womb = by_service["perfusion_life_support_modeling"]
        self.assertEqual(womb["desk_status"], "indexed_needs_review")
        self.assertEqual(womb["unavailable_card_ids"], ["habitat-support-interface"])
        self.assertEqual(womb["bytes_verified_card_ids"], [])

    def test_emitter_scales_deterministically_with_catalog_size(self):
        root = self._build_temp_catalog()
        contrib = sc.build_contribution(SCENARIO_PATH, repo_root=root)
        res = {r["resource"]: r for r in contrib["resources"]}
        # (3 cards * 0.60 + 3 artifacts * 0.15) / 30 = 2.25 / 30 = 0.075 crew-hours/day
        self.assertEqual(res["crew_hours_per_day"]["value"], 0.075)
        # 0.075 * 0.25 + 0.05 * 24 = 0.01875 + 1.2 = 1.21875 kWh/day
        self.assertEqual(res["electricity_kwh_per_day"]["value"], 1.21875)

    def test_committed_contribution_matches_deterministic_emitter_and_pins(self):
        built = sc.build_contribution(SCENARIO_PATH, repo_root=ROOT)
        built_bytes = sc.canonical_json_bytes(built)
        committed_bytes = CONTRIBUTION_PATH.read_bytes()

        self.assertEqual(committed_bytes, built_bytes)
        self.assertNotIn(b"\r", committed_bytes)
        self.assertEqual(len(committed_bytes), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(hashlib.sha256(committed_bytes).hexdigest(), PINNED_CONTRIBUTION_SHA256)

        scenario, scenario_sha = sc.load_scenario(SCENARIO_PATH)
        self.assertEqual(sc.validate_contribution(built, scenario, scenario_sha), [])

    def test_contribution_schema_resources_services_and_gates_invariants(self):
        scenario, scenario_sha = sc.load_scenario(SCENARIO_PATH)
        contrib, _ = sc.load_strict_json(CONTRIBUTION_PATH)

        self.assertEqual(set(contrib.keys()), sc.REQUIRED_CONTRIBUTION_KEYS)
        self.assertEqual(contrib["schema"], "settlement-contribution/1")
        self.assertEqual(contrib["scenario_id"], "settlement-001")
        self.assertEqual(contrib["scenario_sha256"], scenario_sha)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")
        self.assertEqual(contrib["site"], "earth-subsurface")
        self.assertIs(contrib["synthetic"], True)

        resources = contrib["resources"]
        self.assertEqual([r["resource"] for r in resources], scenario["resources"])
        by_res = {r["resource"]: r for r in resources}
        self.assertEqual(by_res["crew_hours_per_day"]["status"], "declared_assumption")
        self.assertEqual(by_res["crew_hours_per_day"]["value"], 0.84)
        self.assertEqual(by_res["electricity_kwh_per_day"]["status"], "declared_assumption")
        self.assertEqual(by_res["electricity_kwh_per_day"]["value"], 1.41)

        unmodeled = (
            "water_l_per_day",
            "floor_area_m2",
            "robot_hours_per_day",
            "drone_flight_minutes_per_day",
            "oxygen_kg_per_day",
            "consumables_kg_per_day",
            "food_kcal_per_day",
        )
        for name in unmodeled:
            self.assertEqual(by_res[name]["status"], "not_assessed")
            self.assertIsNone(by_res[name]["value"])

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
        for sid, zone in expected_needs.items():
            self.assertIn((sid, "needs"), services)
            self.assertEqual(services[(sid, "needs")]["counterpart_zone"], zone)

        gates_joined = "\n".join(contrib["gates"])
        self.assertIn("BG-001..015", gates_joined)
        self.assertIn("not_assessed", gates_joined)
        self.assertIn("scientific_review", gates_joined)
        self.assertEqual(len(contrib["gates"]), len(set(contrib["gates"])))

    def test_validator_rejects_imputed_values_missing_resources_and_bad_sha(self):
        scenario, scenario_sha = sc.load_scenario(SCENARIO_PATH)
        base, _ = sc.load_strict_json(CONTRIBUTION_PATH)

        bad_imputed = copy.deepcopy(base)
        for entry in bad_imputed["resources"]:
            if entry["resource"] == "water_l_per_day":
                entry["value"] = 0
        self.assertTrue(sc.validate_contribution(bad_imputed, scenario, scenario_sha))

        bad_missing_res = copy.deepcopy(base)
        bad_missing_res["resources"] = bad_missing_res["resources"][:-1]
        self.assertTrue(sc.validate_contribution(bad_missing_res, scenario, scenario_sha))

        bad_sha = copy.deepcopy(base)
        bad_sha["scenario_sha256"] = "0" * 64
        self.assertTrue(sc.validate_contribution(bad_sha, scenario, scenario_sha))

        dup_path = self.tmp / "dup.json"
        dup_path.write_text('{"a": 1, "a": 2}\n', encoding="utf-8")
        with self.assertRaises(sc.SettlementContributionError):
            sc.load_strict_json(dup_path)

        nan_path = self.tmp / "nan.json"
        nan_path.write_text('{"x": NaN}\n', encoding="utf-8")
        with self.assertRaises(sc.SettlementContributionError):
            sc.load_strict_json(nan_path)

    def test_cli_emit_validate_coverage_and_symlink_refusal(self):
        out_path = self.tmp / "out" / "contribution.json"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = sc.main(["emit", "--out", str(out_path)])
        self.assertEqual(rc, 0)
        self.assertEqual(out_path.read_bytes(), CONTRIBUTION_PATH.read_bytes())

        val_buf = io.StringIO()
        with redirect_stdout(val_buf):
            rc = sc.main(["validate", str(out_path)])
        self.assertEqual(rc, 0)
        self.assertIn("OK:", val_buf.getvalue())

        cov_buf = io.StringIO()
        with redirect_stdout(cov_buf):
            rc = sc.main(["coverage"])
        self.assertEqual(rc, 0)
        cov = json.loads(cov_buf.getvalue())
        self.assertEqual(cov["stream_counts"]["indexed_verified_streams"], 2)
        self.assertEqual(cov["stream_counts"]["pending_streams"], 4)

        bad_file = self.tmp / "bad.json"
        bad_file.write_text("{}\n", encoding="utf-8")
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = sc.main(["validate", str(bad_file)])
        self.assertEqual(rc, 2)
        self.assertIn("INVALID:", err_buf.getvalue())

        target = self.tmp / "target.json"
        target.write_text("{}", encoding="utf-8")
        link = self.tmp / "link.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = sc.main(["emit", "--out", str(link)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", err_buf.getvalue())

    def test_existing_research_desk_and_study_pins_remain_intact(self):
        rows = progress._document(ROOT)
        self.assertGreaterEqual(len(rows), 29)
        self.assertGreaterEqual(sum(len(row["artifacts"]) for row in rows), 52)
        for row in rows:
            self.assertIn(row["evidence_kind"], progress.KINDS)
            self.assertTrue(row["artifacts"])

        expected_study_pins = {
            "studies/plant-agriculture-boundary-2026-12-01/plant-agriculture-rollup.json": (
                8706,
                "33c218d1abbd2c7f30a800bf0a78c8cfe6cb5cb39ebc21b159fbdb97debf8e1e",
            ),
            "studies/independent-unit-coverage-2026-11-29/domain-rollup.json": (
                27129,
                "0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d",
            ),
            "studies/habitat-closed-loop-2026-11-28/womb-support-interface-receipt.json": (
                7737,
                "1bf3aeedf60c09baefd55236e9af0408f53555e815ec64978ca8dab47a1f09fe",
            ),
            "studies/cross-portfolio-wave5-2026-11-30/cross-portfolio-intake-index.json": (
                12435,
                "f0b36a8b4cfb546b1022b7fa8fe7e62fc94b193722c924d6809dbd5eeff3d162",
            ),
        }
        for rel, (size, digest) in expected_study_pins.items():
            with self.subTest(path=rel):
                raw = (ROOT / rel).read_bytes()
                self.assertEqual(len(raw), size)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
