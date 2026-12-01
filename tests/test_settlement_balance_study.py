"""Tests pinning the vendored settlement-001 hub balance study and Desk catalog integrity."""
from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import research_progress as progress  # noqa: E402

STUDY_DIR = ROOT / "studies" / "settlement-001-balance-2026-12-01"
BALANCE_REPORT_PATH = STUDY_DIR / "balance-report.json"
PROVENANCE_PATH = STUDY_DIR / "PROVENANCE.md"
SUMMARY_PATH = STUDY_DIR / "SUMMARY.md"

PINNED_BALANCE_REPORT_BYTES = 138831
PINNED_BALANCE_REPORT_SHA256 = (
    "738b3e269be66335c4808309abc289da21cbb8b15ed03d208cdf08b0543756e8"
)
PINNED_HUB_COMMIT = "ea23ff228a1db6fe7e653e00b0723de48c5c994a"
PINNED_BALANCE_MD_SHA256 = (
    "b7966ef19718fcc2232c57a8f5d60a287810037f0356ff60141e67fe1dd9ce8d"
)
PINNED_BALANCE_CSV_SHA256 = (
    "1f316d2cb7da83cb782042406801cd2b065cad6a9f2cc16baf88fc4cb5bbc594"
)
PINNED_SCENARIO_SHA256 = (
    "7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00"
)
PINNED_REGEN_CONTRIBUTION_SHA256 = (
    "d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435"
)


class SettlementBalanceStudyTests(unittest.TestCase):
    def test_vendored_balance_report_pin_and_encoding(self):
        raw = BALANCE_REPORT_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_BALANCE_REPORT_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_BALANCE_REPORT_SHA256)
        self.assertNotIn(b"\r", raw)

        report = json.loads(raw.decode("utf-8"))
        canonical = (
            json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.assertEqual(raw, canonical)

    def test_balance_report_core_invariants(self):
        report = json.loads(BALANCE_REPORT_PATH.read_text(encoding="utf-8"))

        self.assertEqual(report["schema"], "settlement-balance-report/1")
        self.assertEqual(report["scenario_id"], "settlement-001")
        self.assertEqual(report["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertIs(report["synthetic"], True)
        self.assertEqual(report["sustainability"], "not_assessed")
        self.assertEqual(report["horizon_days"], 30)
        self.assertEqual(report["population"], {"residents": 24})

        # 14 repos across all 10 zones, with zero uncovered zones/repos.
        self.assertEqual(report["contribution_count"], 14)
        self.assertEqual(len(report["contributions"]), 14)
        self.assertEqual(len(report["zones_covered"]), 10)
        self.assertEqual(report["zones_without_contribution"], [])
        self.assertEqual(report["repos_without_contribution"], [])

        # Participation breakdown: 11 operational / 3 evidence_or_dimensionless_only.
        participation = report["participation"]
        self.assertEqual(len(participation["operational"]), 11)
        self.assertEqual(
            participation["evidence_or_dimensionless_only"],
            [
                "artificial-womb-models",
                "base-editing-evidence",
                "iris-color-without-contacts",
            ],
        )
        class_counts = {"operational": 0, "evidence_or_dimensionless_only": 0}
        for entry in report["contributions"]:
            class_counts[entry["participation_class"]] += 1
        self.assertEqual(
            class_counts,
            {"operational": 11, "evidence_or_dimensionless_only": 3},
        )

        # Cross-pin check: regen-workbench contribution inside hub report matches local file.
        regen_entry = next(
            c for c in report["contributions"] if c["repo"] == "regen-workbench"
        )
        local_contrib = ROOT / "examples" / "settlement-001" / "contribution.json"
        local_raw = local_contrib.read_bytes()
        self.assertEqual(regen_entry["sha256"], PINNED_REGEN_CONTRIBUTION_SHA256)
        self.assertEqual(regen_entry["sha256"], hashlib.sha256(local_raw).hexdigest())
        self.assertEqual(regen_entry["bytes"], len(local_raw))
        self.assertEqual(regen_entry["zone_id"], "medical-research")
        self.assertEqual(regen_entry["participation_class"], "operational")

        # Services: 17 canonical services, 0 unmet needs, 0 unused provides.
        services = report["services"]
        self.assertEqual(len(services["by_service"]), 17)
        self.assertEqual(services["unmet_needs"], [])
        self.assertEqual(services["unused_provides"], [])
        evidence_desk = services["by_service"]["evidence_desk"]
        self.assertEqual(
            [p["repo"] for p in evidence_desk["providers"]], ["regen-workbench"]
        )
        self.assertEqual(len(evidence_desk["needers"]), 7)

        # Resources: all 9 canonical resources present, no imputation on food_kcal_per_day.
        resources = report["resources"]
        self.assertEqual(len(resources), 9)
        self.assertEqual(resources["food_kcal_per_day"]["status"], "no_assessed_values")
        self.assertEqual(resources["food_kcal_per_day"]["not_assessed_count"], 14)
        self.assertTrue(all(r["has_unassessed_gaps"] for r in resources.values()))

        # Gates keep BG-001..015 unresolved and sustainability not_assessed.
        gates_text = "\n".join(report["gates"])
        self.assertIn("BG-001..015", gates_text)
        self.assertIn("not_assessed", gates_text)

    def test_provenance_and_summary_record_hub_pins_and_deferred_card_rationale(self):
        provenance = PROVENANCE_PATH.read_text(encoding="utf-8")
        summary = SUMMARY_PATH.read_text(encoding="utf-8")

        for required in (
            "habitat-resource-sandbox",
            "agy/settlement-001",
            PINNED_HUB_COMMIT,
            PINNED_BALANCE_REPORT_SHA256,
            PINNED_BALANCE_MD_SHA256,
            PINNED_BALANCE_CSV_SHA256,
            PINNED_SCENARIO_SHA256,
            "BG-001..015",
            "not_assessed",
            "not_established_by_this_tool",
            "evidence_or_dimensionless_only",
            "tests/test_public_desk.py",
            "settlement-002",
        ):
            with self.subTest(doc="PROVENANCE.md", token=required):
                self.assertIn(required, provenance)

        for required in (
            PINNED_HUB_COMMIT,
            PINNED_BALANCE_REPORT_SHA256,
            PINNED_REGEN_CONTRIBUTION_SHA256,
            "BG-001..015",
            "not_assessed",
            "not_established_by_this_tool",
            "evidence_or_dimensionless_only",
            "tests/test_public_desk.py",
            "settlement-002",
        ):
            with self.subTest(doc="SUMMARY.md", token=required):
                self.assertIn(required, summary)

    def test_research_desk_catalog_remains_29_of_29_bytes_verified(self):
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


if __name__ == "__main__":
    unittest.main()
