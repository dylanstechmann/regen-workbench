"""Tests for cross-project Research Desk receipt adapters, study bundle, and pin preservation."""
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

STUDY_DIR = ROOT / "studies" / "cross-portfolio-receipts-2026-11-29"
BUNDLE_INDEX = STUDY_DIR / "cross-portfolio-intake-index.json"
PINNED_DOMAIN_ROLLUP = ROOT / "studies" / "independent-unit-coverage-2026-11-29" / "domain-rollup.json"
PINNED_DOMAIN_ROLLUP_SHA256 = "0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d"


def _load_study_json(name: str) -> dict:
    return json.loads((STUDY_DIR / name).read_text(encoding="utf-8"))


def _encode(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode("utf-8")


class CrossProjectReceiptAdapterTests(unittest.TestCase):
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

    # 1. base-editing-evidence
    def test_base_editing_receipt_valid_and_fail_closed_tampering(self):
        raw = (STUDY_DIR / "base-editing-desk-receipt.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="base-editing-desk-receipt.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="baseevidence-desk-receipt/1"
        )
        self.assertEqual(intake["source_repo"], "base-editing-evidence")
        self.assertEqual(intake["summary"]["studies"], 23)
        self.assertEqual(intake["summary"]["observations"], 54)
        self.assertEqual(intake["summary"]["observations_with_independent_unit_count"], 27)
        self.assertEqual(intake["summary"]["observations_with_undocumented_independent_unit_count"], 27)
        self.assertEqual(intake["summary"]["plant_correction_link_count"], 1)
        self.assertEqual(intake["input_pins"]["domain_rollup_sha256"], PINNED_DOMAIN_ROLLUP_SHA256)

        base = _load_study_json("base-editing-desk-receipt.json")
        tamper_cases = [
            ("personal_genome_accepted=true", lambda d: d["epistemic_boundaries"].__setitem__("personal_genome_accepted", True)),
            ("guide_design_provided=true", lambda d: d["epistemic_boundaries"].__setitem__("guide_design_provided", True)),
            ("clinical_efficacy=true", lambda d: d["epistemic_boundaries"].__setitem__("clinical_or_agronomic_efficacy_established", True)),
            ("scientific_review_forged", lambda d: d["epistemic_boundaries"].__setitem__("scientific_review", "peer_reviewed")),
            ("failed_source_receipts", lambda d: d["receipt_verification"]["totals"].__setitem__("failed", 1)),
            ("mismatched_iu_sum", lambda d: d["summary"].__setitem__("observations_with_independent_unit_count", 10)),
            ("plant_env_control_true", lambda d: d["plant_addendum"].__setitem__("substitutes_for_environmental_control", True)),
        ]
        for label, mutate in tamper_cases:
            with self.subTest(case=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

    # 2. iris-color-without-contacts
    def test_iris_receipt_valid_and_fail_closed_tampering(self):
        raw = (STUDY_DIR / "iris-desk-receipt.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="iris-desk-receipt.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="iris-color-without-contacts/desk-receipt/1"
        )
        self.assertEqual(intake["source_repo"], "iris-color-without-contacts")
        self.assertEqual(intake["summary"]["paired_washout_scenario_count"], 4)
        self.assertEqual(intake["summary"]["strata_audit_scenario_count"], 3)
        self.assertIs(intake["summary"]["pooled_statistics_reported"], False)
        self.assertIs(intake["summary"]["wilson_intervals_reported"], False)
        self.assertIs(intake["enforced_boundaries"]["isotope_readout_mandatory"], True)
        self.assertIs(intake["enforced_boundaries"]["human_intervention_authorized"], False)

        # Dual-slug v2 receipt (canonical reversible-iris-color-change)
        v2_doc = _load_study_json("iris-desk-receipt.json")
        v2_doc["schema"] = "reversible-iris-color-change/desk-receipt/2"
        v2_doc["project"] = "reversible-iris-color-change"
        v2_doc["legacy_project_id"] = "iris-color-without-contacts"
        v2_raw = _encode(v2_doc)
        v2_intake = cpr.verify_receipt_bytes(v2_raw, receipt_filename="iris-desk-receipt-v2.json")
        self._assert_common_intake_invariants(
            v2_intake, raw=v2_raw, expected_schema="reversible-iris-color-change/desk-receipt/2"
        )
        self.assertEqual(v2_intake["source_repo"], "reversible-iris-color-change")

        mismatch_v2 = dict(v2_doc)
        mismatch_v2["project"] = "iris-color-without-contacts"
        with self.assertRaises(cpr.CrossProjectReceiptError):
            cpr.verify_receipt_bytes(_encode(mismatch_v2))

        base = _load_study_json("iris-desk-receipt.json")
        tamper_cases = [
            ("isotope_mandatory_top_false", lambda d: d.__setitem__("isotope_readout_mandatory", False)),
            ("isotope_mandatory_guardrail_false", lambda d: d["guardrails"].__setitem__("isotope_readout_mandatory", False)),
            ("human_intervention_true", lambda d: d.__setitem__("human_intervention_authorized", True)),
            ("pooled_stats_flag_true", lambda d: d["guardrails"].__setitem__("pooled_statistics_reported", True)),
            ("wilson_flag_true", lambda d: d["descriptive_per_scenario_counts"].__setitem__("wilson_intervals_reported", True)),
            ("injected_wilson_ci_key", lambda d: d["descriptive_per_scenario_counts"].__setitem__("wilson_ci", [0.1, 0.9])),
            ("injected_pooled_rate_key", lambda d: d["descriptive_per_scenario_counts"].__setitem__("pooled_rate", 0.5)),
            ("missing_old_fraction_readout", lambda d: d["paired_washout_verification"].__setitem__("required_readouts", ["total", "compound"])),
            ("scientific_review_forged", lambda d: d.__setitem__("scientific_review", "approved")),
        ]
        for label, mutate in tamper_cases:
            with self.subTest(case=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

    # 3. organoid-oxygen-lab (mesh-sensitivity & phenotyping-size-sensitivity)
    def test_oxygen_mesh_and_phenotyping_size_receipts_valid_and_fail_closed(self):
        mesh_raw = (STUDY_DIR / "oxygen-mesh-sensitivity.json").read_bytes()
        mesh_intake = cpr.verify_receipt_bytes(mesh_raw, receipt_filename="oxygen-mesh-sensitivity.json")
        self._assert_common_intake_invariants(
            mesh_intake, raw=mesh_raw, expected_schema="organoid-oxygen-lab/mesh-sensitivity/1"
        )
        self.assertEqual(mesh_intake["summary"]["nodes"], [41, 81, 161, 321])
        self.assertIs(mesh_intake["summary"]["linf_monotone_nonincreasing"], True)
        self.assertIs(mesh_intake["enforced_boundaries"]["biological_calibration_established"], False)

        mesh_base = _load_study_json("oxygen-mesh-sensitivity.json")
        for label, mutate in [
            ("biological_calibration_true", lambda d: d.__setitem__("biological_calibration_established", True)),
            ("provenance_calibration_true", lambda d: d["provenance"].__setitem__("biological_calibration_established", True)),
            ("scientific_review_forged", lambda d: d.__setitem__("scientific_review", "reviewed")),
            ("non_monotone_nodes", lambda d: d.__setitem__("nodes", [41, 161, 81, 321])),
            ("not_a_pump_flow_false", lambda d: d["boundaries"].__setitem__("not_a_pump_flow", False)),
        ]:
            with self.subTest(mesh_case=label):
                doc = copy.deepcopy(mesh_base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

        phen_raw = (STUDY_DIR / "oxygen-phenotyping-size-sensitivity.json").read_bytes()
        phen_intake = cpr.verify_receipt_bytes(
            phen_raw, receipt_filename="oxygen-phenotyping-size-sensitivity.json"
        )
        self._assert_common_intake_invariants(
            phen_intake,
            raw=phen_raw,
            expected_schema="organoid-oxygen-lab/phenotyping-size-sensitivity/1",
        )
        self.assertEqual(phen_intake["summary"]["um_per_px"], 2.0)
        self.assertEqual(phen_intake["summary"]["scale_provenance"], "synthetic_test_scale_uncalibrated")
        self.assertIs(phen_intake["summary"]["development_only"], True)
        self.assertIs(phen_intake["summary"]["calibration_verified"], False)
        self.assertLess(
            phen_intake["summary"]["core_oxygen_mol_m3"]["lower_at_max_radius"],
            phen_intake["summary"]["core_oxygen_mol_m3"]["upper_at_min_radius"],
        )

        phen_base = _load_study_json("oxygen-phenotyping-size-sensitivity.json")
        for label, mutate in [
            ("biological_calibration_true", lambda d: d.__setitem__("biological_calibration_established", True)),
            ("boundaries_calibration_true", lambda d: d["boundaries"].__setitem__("biological_calibration_established", True)),
            ("scientific_review_forged", lambda d: d.__setitem__("scientific_review", "accepted")),
            ("wrong_shape_assumption", lambda d: d["provenance"].__setitem__("shape_assumption", "exact_3d_sphere")),
            ("non_monotonic_radius", lambda d: d["radius_interval_um"].__setitem__("min", 500.0)),
            ("calibrated_kinetics_claim", lambda d: d["provenance"].__setitem__("kinetic_parameters_status", "calibrated")),
        ]:
            with self.subTest(phen_case=label):
                doc = copy.deepcopy(phen_base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

    # 4. bioprinting-workbench inert custody receipt
    def test_bioprint_inert_custody_receipt_valid_and_fail_closed(self):
        raw = (STUDY_DIR / "bioprint-slab-custody-receipt.json").read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename="bioprint-slab-custody-receipt.json")
        self._assert_common_intake_invariants(
            intake, raw=raw, expected_schema="bioprinting-workbench/inert-custody-receipt/1"
        )
        self.assertEqual(intake["source_repo"], "bioprinting-workbench")
        self.assertEqual(intake["input_pins"]["artifact_schema"], "synthetic-oxygen-profile/1")
        self.assertEqual(
            intake["input_pins"]["artifact_sha256"],
            "ed74a28a42374f21110409dbcb07eafc1d1a3ff0161f8605f12506f18e8e454d",
        )
        self.assertIs(intake["enforced_boundaries"]["biologicalMaterialPresent"], False)
        self.assertIs(intake["enforced_boundaries"]["humanReviewRequired"], True)

        base = _load_study_json("bioprint-slab-custody-receipt.json")
        for label, mutate in [
            ("biologicalMaterialPresent_true", lambda d: d.__setitem__("biologicalMaterialPresent", True)),
            ("robotActuationAuthorized_true", lambda d: d.__setitem__("robotActuationAuthorized", True)),
            ("clinicalOrSurgicalRelease_true", lambda d: d.__setitem__("clinicalOrSurgicalRelease", True)),
            ("humanReviewRequired_false", lambda d: d.__setitem__("humanReviewRequired", False)),
            ("carrierClass_live", lambda d: d.__setitem__("carrierClass", "live_tissue_cartridge")),
            ("unexpected_extra_key", lambda d: d.__setitem__("extra", "forbidden")),
        ]:
            with self.subTest(case=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))

    # 5. humanoid-robotics task/readiness/variant audit receipts
    def test_humanoid_audit_receipts_valid_and_fail_closed(self):
        for fname, expected_schema in [
            ("humanoid-task-audit-receipt.json", "humanoid-robotics/task-audit/1"),
            ("humanoid-readiness-audit-receipt.json", "humanoid-robotics/readiness-audit/1"),
            ("humanoid-variant-audit-receipt.json", "humanoid-robotics/variant-audit/1"),
        ]:
            with self.subTest(file=fname):
                raw = (STUDY_DIR / fname).read_bytes()
                intake = cpr.verify_receipt_bytes(raw, receipt_filename=fname)
                self._assert_common_intake_invariants(
                    intake, raw=raw, expected_schema=expected_schema
                )
                self.assertEqual(intake["source_repo"], "humanoid-robotics")
                self.assertIs(intake["enforced_boundaries"]["manufacturing_release"], False)
                self.assertIs(intake["enforced_boundaries"]["physical_operation_authorized"], False)

                base = _load_study_json(fname)
                for bad_key in ("manufacturing_release", "physical_operation_authorized"):
                    tampered = copy.deepcopy(base)
                    tampered[bad_key] = True
                    with self.assertRaises(cpr.CrossProjectReceiptError):
                        cpr.verify_receipt_bytes(_encode(tampered))

        readiness = _load_study_json("humanoid-readiness-audit-receipt.json")
        readiness["eligible_for_fabrication"] = True
        with self.assertRaises(cpr.CrossProjectReceiptError):
            cpr.verify_receipt_bytes(_encode(readiness))

    # 6. File safety & strict JSON checks (symlinks, duplicate keys, non-finite, oversized)
    def test_rejects_symlinks_duplicate_keys_nonfinite_and_oversized_files(self):
        valid_src = STUDY_DIR / "bioprint-slab-custody-receipt.json"
        link_path = self.tmp / "symlink-receipt.json"
        try:
            link_path.symlink_to(valid_src)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "symbolic link"):
            cpr.verify_receipt_file(link_path)

        dup_raw = b'{"schema": "baseevidence-desk-receipt/1", "schema": "baseevidence-desk-receipt/1"}'
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "duplicate"):
            cpr.verify_receipt_bytes(dup_raw)

        nan_raw = valid_src.read_text(encoding="utf-8").replace("1899", "NaN").encode("utf-8")
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "non-finite"):
            cpr.verify_receipt_bytes(nan_raw)

        oversized = b"{" + b" " * (cpr.MAX_RECEIPT_BYTES + 10) + b"}"
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "bytes"):
            cpr.verify_receipt_bytes(oversized)

        oversized_file = self.tmp / "huge.json"
        oversized_file.write_bytes(oversized)
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "bytes"):
            cpr.verify_receipt_file(oversized_file)

    # 7. Bundle verification & tampering detection
    def test_live_study_bundle_verifies_and_detects_tampering(self):
        report = cpr.verify_intake_bundle(BUNDLE_INDEX)
        self.assertIs(report["bytes_verified"], True)
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertIs(report["confirmatory_claim_allowed"], False)
        self.assertIs(report["physical_or_clinical_authorization"], False)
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

        # CLI verify-bundle returns 0
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = cpr.main(["verify-bundle", str(BUNDLE_INDEX), "--json"])
        self.assertEqual(rc, 0)
        cli_report = json.loads(stdout.getvalue())
        self.assertEqual(cli_report["verified_receipt_count"], 8)

        # Tampering one receipt in a temporary copy must fail verify-bundle
        copy_dir = self.tmp / "bundle-copy"
        copy_dir.mkdir()
        src_receipt = copy_dir / "bioprint-slab-custody-receipt.json"
        src_receipt.write_bytes((STUDY_DIR / "bioprint-slab-custody-receipt.json").read_bytes())
        cpr.build_intake_bundle([src_receipt], bundle_dir=copy_dir)
        idx = copy_dir / "cross-portfolio-intake-index.json"
        self.assertIs(cpr.verify_intake_bundle(idx)["bytes_verified"], True)

        # Modify receipt bytes slightly (still valid JSON, different SHA-256)
        src_receipt.write_bytes(src_receipt.read_bytes() + b"\n")
        with self.assertRaisesRegex(cpr.CrossProjectReceiptError, "SHA-256 mismatch"):
            cpr.verify_intake_bundle(idx)

    # 8. Critical pin & catalog preservation checks
    def test_pinned_domain_rollup_and_29_progress_cards_preserved(self):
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


if __name__ == "__main__":
    unittest.main()
