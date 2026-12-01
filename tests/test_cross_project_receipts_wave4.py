"""Wave 4 cross-project receipt adapter tests, live bundle verification, and pin preservation."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import cross_project_receipts as cpr  # noqa: E402
import research_progress as progress  # noqa: E402

WAVE4_DIR = ROOT / "studies" / "cross-portfolio-wave4-2026-11-29"
WAVE4_INDEX = WAVE4_DIR / "cross-portfolio-intake-index.json"
PREVIOUS_DIR = ROOT / "studies" / "cross-portfolio-receipts-2026-11-29"
PREVIOUS_INDEX = PREVIOUS_DIR / "cross-portfolio-intake-index.json"
PINNED_DOMAIN_ROLLUP = ROOT / "studies" / "independent-unit-coverage-2026-11-29" / "domain-rollup.json"
PINNED_DOMAIN_ROLLUP_SHA256 = "0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d"
PINNED_PREVIOUS_INDEX_SHA256 = "9d21409efdd39d9c6d687a6293c83ae2cab01ca41f532ec2fd9b00dd229499ad"
PINNED_COMPONENT_MANIFEST_SHA256 = "e295a1fd6c7e1519a96bbef4bf86736b5f6d16b393f0f9151eaa8df93b44c736"
PINNED_AERIAL_QUEUE_SHA256 = "f28195c159829b752390019d86d186f7c2d7d41898f47f8261456b535f3e6e7a"
PINNED_CUSTODY_CHAIN_HEAD = "16b19850912645e9dd9f5bed52294d0488bbb68820df1119a61c4c396ff68ec3"

WAVE4_RECEIPTS = (
    "oce-operating-cycles-7day.json",
    "farm-storm-sequence-3day.json",
    "bioprint-custody-chain.json",
    "bioprint-custody-slab-receipt.json",
    "bioprint-custody-exchange-receipt.json",
    "aerial-review-decision.json",
    "follow-me-fleet-coverage.json",
    "baseevidence-coverage-audit.json",
    "iris-scenario-coverage-audit.json",
)

WAVE4_SOURCE_REPOS = [
    "aerial-workload-study",
    "base-editing-evidence",
    "bioprinting-workbench",
    "follow-me-drone-agent",
    "iris-color-without-contacts",
    "open-construction-equipment",
    "rural-florida-agriculture",
]


def _load_wave4_json(name: str) -> dict:
    return json.loads((WAVE4_DIR / name).read_text(encoding="utf-8"))


def _encode(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode("utf-8")


class Wave4AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def _assert_common_intake_invariants(self, intake: dict, *, raw: bytes, expected_schema: str):
        self.assertEqual(intake["schema"], cpr.INTAKE_SCHEMA)
        self.assertEqual(intake["source_schema"], expected_schema)
        self.assertIs(intake["bytes_verified"], True)
        self.assertEqual(intake["receipt_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(intake["receipt_bytes"], len(raw))
        self.assertEqual(intake["scientific_review"], "not_established_by_this_tool")
        self.assertIs(intake["confirmatory_claim_allowed"], False)
        self.assertIs(intake["physical_or_clinical_authorization"], False)

    def _assert_fail_closed(self, base: dict, cases) -> None:
        for label, mutate in cases:
            with self.subTest(case=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

    def test_all_wave4_receipts_share_common_intake_invariants(self):
        expected = {
            "oce-operating-cycles-7day.json": "open-construction-equipment/operating-cycles/1",
            "farm-storm-sequence-3day.json": "synthetic-farm-storm-sequence/1",
            "bioprint-custody-chain.json": "bioprinting-workbench/custody-chain/1",
            "bioprint-custody-slab-receipt.json": "bioprinting-workbench/inert-custody-receipt/1",
            "bioprint-custody-exchange-receipt.json": "bioprinting-workbench/inert-custody-receipt/1",
            "aerial-review-decision.json": "synthetic-aerial-review-decision/1",
            "follow-me-fleet-coverage.json": "follow-me-synthetic-fleet-coverage/1",
            "baseevidence-coverage-audit.json": "baseevidence-coverage-audit/1",
            "iris-scenario-coverage-audit.json": "iris-scenario-coverage-audit/1",
        }
        for fname, schema in expected.items():
            with self.subTest(file=fname):
                raw = (WAVE4_DIR / fname).read_bytes()
                intake = cpr.verify_receipt_bytes(raw, receipt_filename=fname)
                self._assert_common_intake_invariants(intake, raw=raw, expected_schema=schema)
                self.assertTrue(intake["limits"])

    def test_wave4_schemas_are_registered(self):
        for schema in (
            "open-construction-equipment/operating-cycles/1",
            "synthetic-farm-storm-sequence/1",
            "bioprinting-workbench/custody-chain/1",
            "synthetic-aerial-review-decision/1",
            "follow-me-synthetic-fleet-coverage/1",
            "baseevidence-coverage-audit/1",
            "iris-scenario-coverage-audit/1",
        ):
            self.assertIn(schema, cpr.ADAPTERS)

    # 1. open-construction-equipment operating cycles
    def test_oce_operating_cycles_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "oce-operating-cycles-7day.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="oce-operating-cycles-7day.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="open-construction-equipment/operating-cycles/1"
        )
        self.assertEqual(intake["source_repo"], "open-construction-equipment")
        self.assertEqual(intake["input_pins"]["component_manifest_sha256"], PINNED_COMPONENT_MANIFEST_SHA256)
        self.assertEqual(intake["summary"]["days"], 7)
        self.assertEqual(intake["summary"]["human_gates_total"], 15)
        self.assertEqual(intake["summary"]["human_gates_resolved"], 0)
        self.assertIs(intake["enforced_boundaries"]["all_human_gates_unresolved"], True)
        self.assertIs(intake["enforced_boundaries"]["fail_closed_privacy_enforced"], True)

        base = _load_wave4_json("oce-operating-cycles-7day.json")
        self._assert_fail_closed(base, [
            ("construction_authorized_true", lambda d: d.__setitem__("construction_authorized", True)),
            ("physical_operation_authorized_true", lambda d: d.__setitem__("physical_operation_authorized", True)),
            ("authorization_boundary_drift", lambda d: d["authorization_boundaries"].__setitem__("physical_validation_performed", True)),
            ("gate_resolved", lambda d: d["human_gate_rollup"].__setitem__("human_gates_resolved", 1)),
            ("gates_total_wrong", lambda d: d["human_gate_rollup"].__setitem__("human_gates_total", 14)),
            ("gate_id_invalid", lambda d: d["human_gate_rollup"]["unresolved_human_gate_ids"].__setitem__(0, "GATE-001")),
            ("days_out_of_range", lambda d: d.__setitem__("days", 0)),
            ("ledger_length_mismatch", lambda d: d["daily_operating_ledger"].pop()),
            ("ledger_cumulative_tamper", lambda d: d["daily_operating_ledger"][3].__setitem__("cumulative_delivered_kwh", 999.0)),
            ("ledger_day_index_wrong", lambda d: d["daily_operating_ledger"][2].__setitem__("day_index", 9)),
            ("cumulative_day_count_wrong", lambda d: d["cumulative_operating_energy"].__setitem__("day_count", 6)),
            ("measured_loader_performance_true", lambda d: d["cumulative_operating_energy"].__setitem__("measured_loader_performance", True)),
            ("construction_ledger_mutated_true", lambda d: d["cumulative_operating_energy"].__setitem__("construction_energy_ledger_mutated", True)),
            ("site_known_true", lambda d: d["privacy_boundary"].__setitem__("site_known", True)),
            ("privacy_enforcement_dropped", lambda d: d["privacy_boundary"].__setitem__("fail_closed_privacy_enforced", False)),
            ("manifest_pin_tamper", lambda d: d["component_manifest_pin"].__setitem__("sha256", "0" * 63)),
            ("provenance_ai_authored_false", lambda d: d["provenance"].__setitem__("aiAuthored", False)),
            ("package_cumulative_tamper", lambda d: d["work_package_recurring_totals"][0].__setitem__("modeled_cumulative_energy_kwh", 1.0)),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 2. rural-florida-agriculture storm sequence
    def test_farm_storm_sequence_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "farm-storm-sequence-3day.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="farm-storm-sequence-3day.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="synthetic-farm-storm-sequence/1"
        )
        self.assertEqual(intake["source_repo"], "rural-florida-agriculture")
        self.assertEqual(intake["input_pins"]["component_manifest_sha256"], PINNED_COMPONENT_MANIFEST_SHA256)
        self.assertEqual(intake["summary"]["day_count"], 3)
        self.assertEqual(intake["summary"]["totals"]["yard_requested_kwh"], 33.0)
        self.assertEqual(intake["summary"]["totals"]["yard_credited_kwh"], 27.0)
        self.assertEqual(intake["summary"]["totals"]["final_backlog_kwh"], 0.0)
        self.assertIs(intake["enforced_boundaries"]["agronomic_claim_allowed"], False)
        self.assertIs(intake["enforced_boundaries"]["physical_operation_authorized"], False)

        base = _load_wave4_json("farm-storm-sequence-3day.json")
        self._assert_fail_closed(base, [
            ("physical_operation_authorized_true", lambda d: d.__setitem__("physical_operation_authorized", True)),
            ("agronomic_claim_allowed_true", lambda d: d.__setitem__("agronomic_claim_allowed", True)),
            ("measured_field_performance_true", lambda d: d.__setitem__("measured_field_performance", True)),
            ("below_grade_rooms_true", lambda d: d.__setitem__("below_grade_rooms", True)),
            ("scope_drift", lambda d: d.__setitem__("scope", "operational")),
            ("component_pin_tamper", lambda d: d["component"].__setitem__("component_manifest_sha256", "0" * 63)),
            ("sequence_day_count_wrong", lambda d: d["sequence"].__setitem__("day_count", 2)),
            ("carry_continuity_broken", lambda d: d["days"][1]["state_carry_in"].__setitem__("battery_charge_kwh", 1.0)),
            ("backlog_closing_tamper", lambda d: d["days"][1]["backlog"].__setitem__("closing_kwh", 6.0)),
            ("totals_yard_unserved_tamper", lambda d: d["totals"].__setitem__("yard_unserved_kwh", 0.0)),
            ("totals_final_backlog_tamper", lambda d: d["totals"].__setitem__("final_backlog_kwh", 6.0)),
            ("fully_served_flag_flip", lambda d: d["days"][0]["yard_tasks"][1].__setitem__("fully_served_by_curtailed_solar", True)),
            ("duplicate_task_id", lambda d: d["days"][2]["yard_tasks"][0].__setitem__("task_id", "storm-day1-loader-staging")),
            ("backlog_entry_reconciliation", lambda d: d["days"][1]["backlog"]["entries"][0].__setitem__("closing_owed_kwh", 3.0)),
            ("assumptions_emptied", lambda d: d.__setitem__("assumptions", [])),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 3. bioprinting-workbench custody chain
    def test_bioprint_custody_chain_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "bioprint-custody-chain.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="bioprint-custody-chain.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="bioprinting-workbench/custody-chain/1"
        )
        self.assertEqual(intake["source_repo"], "bioprinting-workbench")
        self.assertEqual(intake["summary"]["link_count"], 2)
        self.assertEqual(intake["summary"]["chain_head_sha256"], PINNED_CUSTODY_CHAIN_HEAD)
        self.assertIs(intake["enforced_boundaries"]["biologicalMaterialPresent"], False)
        self.assertIs(intake["enforced_boundaries"]["humanReviewRequired"], True)

        # Chain links must match the SHA-256 of the pinned canonical receipt files.
        slab_sha = hashlib.sha256((WAVE4_DIR / "bioprint-custody-slab-receipt.json").read_bytes()).hexdigest()
        exchange_sha = hashlib.sha256((WAVE4_DIR / "bioprint-custody-exchange-receipt.json").read_bytes()).hexdigest()
        self.assertEqual(intake["summary"]["links"][0]["receiptSha256"], slab_sha)
        self.assertEqual(intake["summary"]["links"][1]["receiptSha256"], exchange_sha)

        base = _load_wave4_json("bioprint-custody-chain.json")
        def _swap_links(d):
            d["links"][0], d["links"][1] = d["links"][1], d["links"][0]
            d["links"][0]["position"], d["links"][1]["position"] = 0, 1
        self._assert_fail_closed(base, [
            ("biologicalMaterialPresent_true", lambda d: d.__setitem__("biologicalMaterialPresent", True)),
            ("robotActuationAuthorized_true", lambda d: d.__setitem__("robotActuationAuthorized", True)),
            ("clinicalOrSurgicalRelease_true", lambda d: d.__setitem__("clinicalOrSurgicalRelease", True)),
            ("humanReviewRequired_false", lambda d: d.__setitem__("humanReviewRequired", False)),
            ("carrierClass_drift", lambda d: d.__setitem__("carrierClass", "live_tissue_cartridge")),
            ("chain_head_tamper", lambda d: d.__setitem__("chainHeadSha256", "0" * 64)),
            ("receipt_sha_tamper", lambda d: d["links"][0].__setitem__("receiptSha256", "1" * 64)),
            ("previous_link_tamper", lambda d: d["links"][1].__setitem__("previous_link_sha256", "2" * 64)),
            ("first_link_previous_not_null", lambda d: d["links"][0].__setitem__("previous_link_sha256", "3" * 64)),
            ("reordered_links", _swap_links),
            ("duplicate_handoff_id", lambda d: d["links"][1].__setitem__("handoffId", d["links"][0]["handoffId"])),
            ("position_wrong", lambda d: d["links"][1].__setitem__("position", 0)),
            ("link_count_wrong", lambda d: d.__setitem__("linkCount", 3)),
            ("single_link", lambda d: (d["links"].pop(), d.__setitem__("linkCount", 1))),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 4. aerial-workload-study review decision
    def test_aerial_review_decision_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "aerial-review-decision.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="aerial-review-decision.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="synthetic-aerial-review-decision/1"
        )
        self.assertEqual(intake["source_repo"], "aerial-workload-study")
        self.assertEqual(intake["input_pins"]["queue_sha256"], PINNED_AERIAL_QUEUE_SHA256)
        self.assertEqual(intake["summary"]["job_id"], "corridor-gap-survey-01")
        self.assertEqual(intake["summary"]["decision"], "acknowledged_in_simulation")
        self.assertEqual(intake["summary"]["status"], "unconfirmed")
        self.assertIs(intake["summary"]["evidence_recorded"], False)
        self.assertIs(intake["summary"]["in_review_queue"], True)
        self.assertIs(intake["enforced_boundaries"]["human_review_still_required"], True)

        base = _load_wave4_json("aerial-review-decision.json")
        self._assert_fail_closed(base, [
            ("human_review_still_required_false", lambda d: d.__setitem__("human_review_still_required", False)),
            ("physical_operation_authorized_true", lambda d: d.__setitem__("physical_operation_authorized", True)),
            ("resolves_human_gate_true", lambda d: d.__setitem__("resolves_human_gate", True)),
            ("synthetic_false", lambda d: d.__setitem__("synthetic", False)),
            ("reviewer_forged", lambda d: d.__setitem__("reviewer", "human_reviewer")),
            ("decision_invalid", lambda d: d.__setitem__("decision", "approved")),
            ("queue_sha_tamper", lambda d: d.__setitem__("queue_sha256", "0" * 63)),
            ("job_id_invalid", lambda d: d.__setitem__("job_id", "Corridor-Gap")),
            ("as_of_out_of_range", lambda d: d.__setitem__("as_of_minute", 10081)),
            ("status_unknown", lambda d: d.__setitem__("status", "approved")),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 5. follow-me-drone-agent fleet coverage
    def test_follow_me_fleet_coverage_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "follow-me-fleet-coverage.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="follow-me-fleet-coverage.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="follow-me-synthetic-fleet-coverage/1"
        )
        self.assertEqual(intake["source_repo"], "follow-me-drone-agent")
        self.assertEqual(intake["summary"]["vehicle_count"], 3)
        self.assertEqual(intake["summary"]["fixes"], 26)
        self.assertEqual(intake["summary"]["skipped"], 3)
        self.assertEqual(intake["summary"]["vehicles_with_unlocated_skips"], 1)
        self.assertEqual(intake["summary"]["vehicles_coverage_confirmed"], 2)
        self.assertIs(intake["enforced_boundaries"]["fleet_autonomy_validated"], False)

        base = _load_wave4_json("follow-me-fleet-coverage.json")
        self._assert_fail_closed(base, [
            ("controls_robot_or_flight_true", lambda d: d.__setitem__("controls_robot_or_flight", True)),
            ("resolves_human_gate_true", lambda d: d.__setitem__("resolves_human_gate", True)),
            ("physical_operation_authorized_true", lambda d: d.__setitem__("physical_operation_authorized", True)),
            ("fleet_autonomy_validated_true", lambda d: d.__setitem__("fleet_autonomy_validated", True)),
            ("aggregate_only_scope_false", lambda d: d.__setitem__("aggregate_only_scope", False)),
            ("totals_fixes_tamper", lambda d: d["fleet_totals"].__setitem__("fixes", 99)),
            ("totals_max_gap_tamper", lambda d: d["fleet_totals"].__setitem__("max_inter_fix_gap_s", 99.0)),
            ("coverage_confirmed_flip", lambda d: d["vehicles"][1].__setitem__("coverage_confirmed", True)),
            ("unlocated_skips_flip", lambda d: d["vehicles"][0].__setitem__("has_unlocated_skips", True)),
            ("vehicle_id_duplicate", lambda d: d["vehicles"][2].__setitem__("vehicle_id", "synthetic-vehicle-01")),
            ("vehicle_threshold_mismatch", lambda d: d["vehicles"][0].__setitem__("gap_threshold_s", 5.0)),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 6. base-editing-evidence coverage audit
    def test_baseevidence_coverage_audit_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "baseevidence-coverage-audit.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="baseevidence-coverage-audit.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="baseevidence-coverage-audit/1"
        )
        self.assertEqual(intake["source_repo"], "base-editing-evidence")
        self.assertEqual(intake["summary"]["studies"], 23)
        self.assertEqual(intake["summary"]["observations"], 54)
        self.assertEqual(intake["summary"]["observations_with_independent_unit_count"], 27)
        self.assertEqual(intake["summary"]["observations_with_undocumented_independent_unit_count"], 27)
        self.assertEqual(intake["summary"]["plant_studies"], 3)
        self.assertEqual(
            intake["summary"]["plant_correction_linkage"]["correction_pmids"], ["40275090"]
        )
        self.assertIs(intake["enforced_boundaries"]["risk_of_bias_score_emitted"], False)
        self.assertIs(intake["enforced_boundaries"]["confirmatory_claim_allowed"], False)

        base = _load_wave4_json("baseevidence-coverage-audit.json")
        self._assert_fail_closed(base, [
            ("descriptive_only_false", lambda d: d.__setitem__("descriptive_only", False)),
            ("confirmatory_claim_allowed_true", lambda d: d.__setitem__("confirmatory_claim_allowed", True)),
            ("risk_of_bias_score_emitted_true", lambda d: d.__setitem__("risk_of_bias_score_emitted", True)),
            ("causal_effect_estimated_true", lambda d: d.__setitem__("causal_effect_estimated", True)),
            ("functional_rescue_inferred_true", lambda d: d.__setitem__("functional_rescue_inferred", True)),
            ("status_drift", lambda d: d.__setitem__("status", "reviewed")),
            ("iuc_mismatch", lambda d: d["independent_unit_coverage"].__setitem__("observations", 53)),
            ("stage_status_sum_tamper", lambda d: d["per_stage"][0]["observations_by_status"].__setitem__("source_reports_signal", 99)),
            ("stage_observations_tamper", lambda d: d["per_stage"][0].__setitem__("observations", 99)),
            ("totals_studies_tamper", lambda d: d["totals"].__setitem__("studies", 99)),
            ("plant_linkage_tamper", lambda d: d["plant_correction_linkage"].__setitem__("linked_corrections", 2)),
            ("plant_pmid_dropped", lambda d: d["plant_correction_linkage"].__setitem__("correction_pmids", [])),
            ("domain_distribution_tamper", lambda d: d["comparison_design_distribution"].__setitem__("between_groups", 99)),
            ("rob_presence_forged", lambda d: d["risk_of_bias_reporting_fields"]["blinding"].__setitem__("reporting_presence", "carried_by_catalog")),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])

    # 7. iris-color-without-contacts scenario coverage audit
    def test_iris_scenario_coverage_audit_valid_and_fail_closed(self):
        raw = (WAVE4_DIR / "iris-scenario-coverage-audit.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="iris-scenario-coverage-audit.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="iris-scenario-coverage-audit/1"
        )
        self.assertEqual(intake["source_repo"], "iris-color-without-contacts")
        self.assertEqual(intake["summary"]["scenario_count"], 4)
        self.assertEqual(intake["summary"]["total_observed_records"], 68)
        self.assertEqual(intake["summary"]["total_arm_records"], 136)
        self.assertEqual(intake["summary"]["old_fraction_readouts_checked"], 136)
        self.assertIs(intake["enforced_boundaries"]["pooled_statistics_allowed"], False)
        self.assertIs(intake["enforced_boundaries"]["confirmatory_claim_allowed"], False)

        base = _load_wave4_json("iris-scenario-coverage-audit.json")
        self._assert_fail_closed(base, [
            ("descriptive_flag_false", lambda d: d.__setitem__("descriptive_per_scenario_only", False)),
            ("pooled_allowed_true", lambda d: d.__setitem__("pooled_statistics_allowed", True)),
            ("confirmatory_true", lambda d: d.__setitem__("confirmatory_claim_allowed", True)),
            ("scenario_set_match_false", lambda d: d.__setitem__("scenario_set_match", False)),
            ("isotope_field_changed", lambda d: d.__setitem__("isotope_readout_field", "new_fraction")),
            ("scientific_review_forged", lambda d: d.__setitem__("scientific_review", "reviewed")),
            ("wilson_key_injected", lambda d: d["per_scenario_counts"][0].__setitem__("wilson_ci", [0.1, 0.9])),
            ("pooled_rate_key_injected", lambda d: d["per_scenario_counts"][0].__setitem__("pooled_rate", 0.5)),
            ("ratio_mismatch", lambda d: d["per_scenario_counts"][0].__setitem__("reported_half_time_ratio", 2.0)),
            ("readouts_tamper", lambda d: d["per_scenario_counts"][0].__setitem__("total_readouts_checked", 1)),
            ("undeclared_scenario_id", lambda d: d["per_scenario_counts"][0].__setitem__("scenario_id", "ratio_9_99")),
            ("old_fraction_flag_false", lambda d: d["per_scenario_counts"][0].__setitem__("old_fraction_present_in_every_readout", False)),
            ("design_record_sum_tamper", lambda d: d["per_scenario_counts"][0]["designs"]["full"]["record_status_counts"].__setitem__("total_records", 99)),
            ("extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ])


class Wave4BundleTests(unittest.TestCase):
    def test_live_wave4_bundle_verifies_and_cli_returns_zero(self):
        report = cpr.verify_intake_bundle(WAVE4_INDEX)
        self.assertIs(report["bytes_verified"], True)
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertIs(report["confirmatory_claim_allowed"], False)
        self.assertIs(report["physical_or_clinical_authorization"], False)
        self.assertEqual(report["verified_receipt_count"], 9)
        self.assertEqual(report["source_repos"], WAVE4_SOURCE_REPOS)
        self.assertEqual(
            report["source_schemas"],
            [
                "baseevidence-coverage-audit/1",
                "bioprinting-workbench/custody-chain/1",
                "bioprinting-workbench/inert-custody-receipt/1",
                "follow-me-synthetic-fleet-coverage/1",
                "iris-scenario-coverage-audit/1",
                "open-construction-equipment/operating-cycles/1",
                "synthetic-aerial-review-decision/1",
                "synthetic-farm-storm-sequence/1",
            ],
        )

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = cpr.main(["verify-bundle", str(WAVE4_INDEX), "--json"])
        self.assertEqual(rc, 0)
        cli_report = json.loads(stdout.getvalue())
        self.assertEqual(cli_report["verified_receipt_count"], 9)

    def test_wave4_bundle_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            copy_dir = Path(directory) / "bundle-copy"
            copy_dir.mkdir()
            src_receipt = copy_dir / "oce-operating-cycles-7day.json"
            src_receipt.write_bytes((WAVE4_DIR / "oce-operating-cycles-7day.json").read_bytes())
            cpr.build_intake_bundle([src_receipt], bundle_dir=copy_dir)
            idx = copy_dir / "cross-portfolio-intake-index.json"
            self.assertIs(cpr.verify_intake_bundle(idx)["bytes_verified"], True)

            src_receipt.write_bytes(src_receipt.read_bytes() + b"\n")
            with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "SHA-256 mismatch"):
                cpr.verify_intake_bundle(idx)


class Wave4PinPreservationTests(unittest.TestCase):
    def test_pinned_domain_rollup_and_progress_catalog_preserved(self):
        actual_rollup_sha = hashlib.sha256(PINNED_DOMAIN_ROLLUP.read_bytes()).hexdigest()
        self.assertEqual(actual_rollup_sha, PINNED_DOMAIN_ROLLUP_SHA256)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = progress.main([], repo_root=ROOT)
        self.assertEqual(rc, 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["entry_count"], 29)
        self.assertEqual(report["available_entry_count"], 29)
        self.assertEqual(report["artifact_failures"], {})

    def test_previous_study_index_still_verifies(self):
        self.assertEqual(
            hashlib.sha256(PREVIOUS_INDEX.read_bytes()).hexdigest(),
            PINNED_PREVIOUS_INDEX_SHA256,
        )
        report = cpr.verify_intake_bundle(PREVIOUS_INDEX)
        self.assertEqual(report["verified_receipt_count"], 8)
        self.assertEqual(
            report["source_repos"],
            [
                "base-editing-evidence",
                "bioprinting-workbench",
                "humanoid-robotics",
                "iris-color-without-contacts",
                "organoid-oxygen-lab",
            ],
        )

    def test_wave4_index_is_stable(self):
        index_bytes = WAVE4_INDEX.read_bytes()
        index_doc = json.loads(index_bytes)
        self.assertEqual(index_doc["receipt_count"], 9)
        self.assertEqual(index_doc["source_repos"], WAVE4_SOURCE_REPOS)
        self.assertEqual(
            hashlib.sha256(index_bytes).hexdigest(),
            "6e5e0d61a6e1672437509c137c9924af09710ecfbc70596454e08e3985ff5a07",
        )


if __name__ == "__main__":
    unittest.main()
