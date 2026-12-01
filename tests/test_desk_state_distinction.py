"""The Desk display and validation keep byte verification, artifact availability and
scientific review as three explicit, never-conflated states: a missing or unavailable
artifact is never shown as bytes_verified or as scientifically reviewed, and a
bytes_verified artifact still shows scientific_review as not established."""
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

import build_public_desk as public  # noqa: E402
import cross_project_receipts as cpr  # noqa: E402
import research_progress as progress  # noqa: E402

WAVE5_DIR = ROOT / "studies" / "cross-portfolio-wave5-2026-11-30"
WAVE5_INDEX = WAVE5_DIR / "cross-portfolio-intake-index.json"
WAVE5_INDEX_SHA256 = "f0b36a8b4cfb546b1022b7fa8fe7e62fc94b193722c924d6809dbd5eeff3d162"
IRIS_RECEIPT = WAVE5_DIR / "iris-desk-receipt.json"
IRIS_RECEIPT_SHA256 = "6ed9608b6581c7bb5e1265f089d90eabde6b2c53984dbc918bbf127e4c58b662"
FARM_MISSING_RECEIPT = WAVE5_DIR / "farm-storm-sequence-missing-day.json"
FARM_MISSING_RECEIPT_SHA256 = "6c74b2952c56c412f6093bc1e43b0629e84bf17e9512f65b04ff7c93554c45b1"
WAVE4_FARM_RECEIPT = ROOT / "studies" / "cross-portfolio-wave4-2026-11-29" / "farm-storm-sequence-3day.json"
PINNED_IRIS_RECEIPT = ROOT / "studies" / "cross-portfolio-receipts-2026-11-29" / "iris-desk-receipt.json"

REVIEW_NOT_ESTABLISHED = "not_established_by_this_tool"
CATALOG_REVIEW_UNRECORDED = "unrecorded_in_catalog"


def _encode(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode("utf-8")


class _TemporaryCatalogMixin:
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.index = self.root / "tools/data/research-progress.json"
        self.index.parent.mkdir(parents=True)
        self.report = self.root / "studies/demo/REPORT.md"
        self.report.parent.mkdir(parents=True)
        self.report.write_text("# Synthetic fixture\n", encoding="utf-8", newline="\n")
        content = self.report.read_bytes()
        self.document = {"schema_version": 1, "updates": [{
            "id": "demo-entry", "title": "Demo entry", "topic": "Fixture",
            "updated_on": "2026-11-30", "evidence_kind": "software_fixture",
            "result": "Synthetic fixture only.", "boundary": "No biological inference.",
            "next_step": "None.", "artifacts": [{
                "id": "report", "label": "Report", "path": "studies/demo/REPORT.md",
                "sha256_lf_text": hashlib.sha256(content).hexdigest(),
                "bytes_utf8_lf": len(content)}]}]}
        self.save()

    def save(self):
        self.index.write_text(json.dumps(self.document), encoding="utf-8")


class CatalogThreeStateTests(_TemporaryCatalogMixin, unittest.TestCase):
    """catalog() labels each card with byte verification, availability and review separately."""

    def test_available_entry_labels_all_three_states_separately(self):
        card = progress.catalog(self.root)["updates"][0]
        self.assertEqual(
            card["byte_verification"],
            {"state": "bytes_verified", "matched": 1, "declared": 1},
        )
        self.assertEqual(card["availability"], {"state": "available", "artifact_failures": {}})
        self.assertEqual(card["scientific_review"], CATALOG_REVIEW_UNRECORDED)
        self.assertTrue(card["available"])

    def test_missing_artifact_is_never_bytes_verified_or_reviewed(self):
        self.report.unlink()
        card = progress.catalog(self.root)["updates"][0]
        self.assertEqual(card["byte_verification"]["state"], "not_bytes_verified")
        self.assertNotEqual(card["byte_verification"]["state"], "bytes_verified")
        self.assertEqual(
            card["availability"],
            {"state": "unavailable", "artifact_failures": {"report": "missing"}},
        )
        self.assertEqual(card["scientific_review"], CATALOG_REVIEW_UNRECORDED)
        self.assertNotIn("reviewed", card["scientific_review"])
        self.assertFalse(card["available"])
        self.assertNotIn("result", card)
        self.assertNotIn("artifacts", card)
        self.assertNotIn("until its catalog is reviewed", card["message"])
        self.assertIn("artifact pins are reconciled", card["message"])
        self.assertIn("scientific review remains a separate", card["message"])

    def test_pin_mismatch_reason_stays_distinct_from_missing(self):
        self.report.write_text("changed bytes", encoding="utf-8")
        card = progress.catalog(self.root)["updates"][0]
        self.assertEqual(
            card["availability"]["artifact_failures"], {"report": "pin_mismatch"}
        )
        self.assertEqual(card["availability"]["state"], "pin_mismatch")
        self.assertNotEqual(card["availability"]["state"], "unavailable")
        self.assertEqual(card["byte_verification"]["state"], "not_bytes_verified")
        self.assertFalse(card["available"])
        self.assertNotIn("result", card)

        # Non-UTF-8 or oversized declared files are present but cannot be the reviewed
        # version, so availability stays distinct from genuinely missing evidence.
        for content in (b"\xff", b"x" * (progress.MAX_TEXT_BYTES + 1)):
            with self.subTest(content=content[:1]):
                self.report.write_bytes(content)
                state = progress.catalog(self.root)["updates"][0]["availability"]["state"]
                self.assertEqual(state, "pin_mismatch")

        # Genuinely missing evidence stays "unavailable" and wins the mixed case.
        second = self.root / "studies/demo/SECOND.md"
        second.write_bytes(b"# Second fixture\n")
        content = second.read_bytes()
        self.document["updates"][0]["artifacts"].append({
            "id": "second", "label": "Second", "path": "studies/demo/SECOND.md",
            "sha256_lf_text": hashlib.sha256(content).hexdigest(),
            "bytes_utf8_lf": len(content)})
        self.save()
        self.report.write_text("changed bytes", encoding="utf-8")
        card = progress.catalog(self.root)["updates"][0]
        self.assertEqual(card["availability"]["state"], "pin_mismatch")
        second.unlink()
        card = progress.catalog(self.root)["updates"][0]
        self.assertEqual(
            card["availability"]["artifact_failures"],
            {"report": "pin_mismatch", "second": "missing"},
        )
        self.assertEqual(card["availability"]["state"], "unavailable")

    def test_offline_preflight_reports_the_three_states_explicitly(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = progress.main([], repo_root=self.root)
        self.assertEqual(rc, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["entry_count"], 1)
        self.assertEqual(report["available_entry_count"], 1)
        self.assertEqual(report["bytes_verified_entry_count"], 1)
        self.assertEqual(report["unavailable_entry_count"], 0)
        self.assertEqual(report["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertIs(report["confirmatory_claim_allowed"], False)

        self.report.unlink()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = progress.main([], repo_root=self.root)
        self.assertEqual(rc, 1)
        report = json.loads(output.getvalue())
        self.assertEqual(report["bytes_verified_entry_count"], 0)
        self.assertEqual(report["unavailable_entry_count"], 1)
        self.assertEqual(report["unavailable_entries"], {"demo-entry": ["report"]})
        self.assertEqual(report["artifact_failures"], {"demo-entry": {"report": "missing"}})
        self.assertEqual(report["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertIs(report["confirmatory_claim_allowed"], False)


class PublicDisplayThreeStateTests(_TemporaryCatalogMixin, unittest.TestCase):
    """The built public edition labels all three states and fails closed on missing artifacts."""

    def setUp(self):
        super().setUp()
        self.output = self.root / "site"

    def test_built_catalog_and_cards_label_three_states(self):
        result = public.build(self.output, repo_root=self.root, revision="a" * 40)
        self.assertEqual(result["artifacts"], 1)
        catalog = json.loads((self.output / "catalog.json").read_text(encoding="utf-8"))
        row = catalog["updates"][0]
        self.assertEqual(row["byte_verification"]["state"], "bytes_verified")
        self.assertEqual(row["availability"], {"state": "available", "artifact_failures": {}})
        self.assertEqual(row["scientific_review"], CATALOG_REVIEW_UNRECORDED)
        page = (self.output / "index.html").read_text(encoding="utf-8")
        self.assertIn(
            "Byte verification: 1 of 1 artifact digests match at export (bytes_verified).",
            page,
        )
        self.assertIn("Availability: all 1 declared artifacts are available.", page)
        self.assertIn(
            "Scientific review is unrecorded in this catalog (not_established_by_this_tool); "
            "byte verification is not scientific review.",
            page,
        )

    def test_missing_artifact_fails_closed_and_is_never_displayed_as_verified(self):
        self.report.unlink()
        with self.assertRaises((FileNotFoundError, ValueError)):
            public.build(self.output, repo_root=self.root, revision="a" * 40)
        self.assertFalse(self.output.exists())


class FarmMissingMarkerIntakeTests(unittest.TestCase):
    """The farm adapter accepts the additive missing-record markers and carries them explicitly."""

    def test_wave5_missing_day_receipt_is_accepted_with_explicit_markers(self):
        raw = FARM_MISSING_RECEIPT.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), FARM_MISSING_RECEIPT_SHA256)
        intake = cpr.verify_receipt_bytes(raw, receipt_filename=FARM_MISSING_RECEIPT.name)
        self.assertIs(intake["bytes_verified"], True)
        self.assertEqual(intake["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertIs(intake["confirmatory_claim_allowed"], False)
        totals = intake["summary"]["totals"]
        self.assertIs(totals["yard_totals_complete"], False)
        self.assertEqual(
            totals["yard_task_records_missing"],
            [{"day_index": 2, "label": "storm-day-2"}],
        )
        days = intake["summary"]["days"]
        self.assertEqual(days[1]["yard_tasks_status"], "missing")
        self.assertEqual(days[1]["yard_task_count"], 0)
        self.assertNotIn("yard_tasks_status", days[0])
        self.assertNotIn("yard_tasks_status", days[2])

    def test_complete_wave4_receipt_intake_is_unchanged_and_still_verifies(self):
        raw = WAVE4_FARM_RECEIPT.read_bytes()
        intake = cpr.verify_receipt_bytes(raw, receipt_filename=WAVE4_FARM_RECEIPT.name)
        self.assertIs(intake["bytes_verified"], True)
        self.assertEqual(intake["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertNotIn("yard_totals_complete", intake["summary"]["totals"])
        self.assertNotIn("yard_task_records_missing", intake["summary"]["totals"])
        self.assertFalse(any("yard_tasks_status" in day for day in intake["summary"]["days"]))

    def test_marker_tampering_is_rejected_fail_closed(self):
        base = json.loads(FARM_MISSING_RECEIPT.read_text(encoding="utf-8"))
        cases = [
            ("dropped_totals_markers", lambda d: (
                d["totals"].pop("yard_task_records_missing"),
                d["totals"].pop("yard_totals_complete"),
            )),
            ("totals_claimed_complete", lambda d: d["totals"].__setitem__("yard_totals_complete", True)),
            ("records_missing_mismatch", lambda d: d["totals"].__setitem__(
                "yard_task_records_missing", [{"day_index": 3, "label": "storm-day-3"}])),
            ("records_missing_extra_key", lambda d: d["totals"]["yard_task_records_missing"][0].__setitem__(
                "note", "extra")),
            ("status_removed_but_markers_kept", lambda d: d["days"][1].pop("yard_tasks_status")),
            ("unknown_status", lambda d: d["days"][1].__setitem__("yard_tasks_status", "unknown")),
            ("missing_with_tasks", lambda d: d["days"][2].__setitem__("yard_tasks_status", "missing")),
            ("extra_day_key", lambda d: d["days"][0].__setitem__("yard_tasks_note", "x")),
        ]
        for label, mutate in cases:
            with self.subTest(case=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                with self.assertRaises(cpr.CrossProjectReceiptError):
                    cpr.verify_receipt_bytes(_encode(doc))


class IrisAdditiveReceiptTests(unittest.TestCase):
    """The new iris desk receipt with status_carriage is accepted additively; the pinned one still verifies."""

    def test_new_receipt_with_status_carriage_is_accepted(self):
        raw = IRIS_RECEIPT.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), IRIS_RECEIPT_SHA256)
        intake = cpr.verify_receipt_bytes(raw, receipt_filename=IRIS_RECEIPT.name)
        self.assertIs(intake["bytes_verified"], True)
        self.assertEqual(intake["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertIs(intake["confirmatory_claim_allowed"], False)
        strata = intake["summary"]["strata_per_scenario_counts"]
        self.assertEqual(len(strata), 3)
        for row in strata:
            counts = row["counts"]
            self.assertEqual(
                counts["evaluable"] + counts["unevaluable"] + counts["missing"],
                counts["total_strata_records"],
            )
        boundary = next(
            row for row in strata if row["scenario_id"] == "kt939_thiamidol_ratio_1_50_boundary"
        )
        self.assertEqual(boundary["counts"]["missing"], 2)
        self.assertEqual(boundary["counts"]["unevaluable"], 1)
        self.assertEqual(boundary["counts"]["evaluable"], 3)

    def test_pinned_previous_iris_receipt_still_verifies(self):
        intake = cpr.verify_receipt_file(PINNED_IRIS_RECEIPT)
        self.assertIs(intake["bytes_verified"], True)
        self.assertEqual(intake["scientific_review"], REVIEW_NOT_ESTABLISHED)

    def test_wave5_bundle_verifies_and_keeps_the_three_states_distinct(self):
        self.assertEqual(hashlib.sha256(WAVE5_INDEX.read_bytes()).hexdigest(), WAVE5_INDEX_SHA256)
        report = cpr.verify_intake_bundle(WAVE5_INDEX)
        self.assertIs(report["bytes_verified"], True)
        self.assertEqual(report["scientific_review"], REVIEW_NOT_ESTABLISHED)
        self.assertIs(report["confirmatory_claim_allowed"], False)
        self.assertIs(report["physical_or_clinical_authorization"], False)
        self.assertEqual(report["verified_receipt_count"], 2)
        self.assertEqual(
            report["source_repos"],
            ["iris-color-without-contacts", "rural-florida-agriculture"],
        )


if __name__ == "__main__":
    unittest.main()
