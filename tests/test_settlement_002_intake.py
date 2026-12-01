"""Tests pinning the vendored settlement-002 7-site balance and 4 bio/ocular desk handoffs."""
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
import settlement_multisite as sm  # noqa: E402

STUDY_DIR = ROOT / "studies" / "settlement-002-evidence-intake-2026-12-01"
BALANCE_PATH = STUDY_DIR / "multisite-balance.json"
HANDOFFS_DIR = STUDY_DIR / "desk-handoffs"
PROVENANCE_PATH = STUDY_DIR / "PROVENANCE.md"
SUMMARY_PATH = STUDY_DIR / "SUMMARY.md"

PINNED_HUB_COMMIT = "2feab69d06a23e8ac1e15c232879393cad516d17"
PINNED_BALANCE_BYTES = 720262
PINNED_BALANCE_SHA256 = (
    "4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736"
)
PINNED_BALANCE_MD_SHA256 = (
    "d37b887a7867fa9a225ddf4fc8703bbc2eee6e3c7fe64c5af28afa94b78854d4"
)
PINNED_BALANCE_CSV_SHA256 = (
    "69cc79ec72242a33ae59ce1be3ca4ec757ac9fb83f8facecf94d3d624debc133"
)
PINNED_SITE_SUMMARY_CSV_SHA256 = (
    "69d83fcdc2fd104a902ecb43b885813c4e6a98acb0128f0215e8840536a3f9e5"
)
PINNED_SCENARIO_V2_SHA256 = (
    "6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea"
)
PINNED_REGEN_V2_CONTRIB_SHA256 = (
    "3faf18434a4f4f99cb564e738e40a53df59b9b258ffab2e0f8400a87162f41bf"
)

PINNED_HANDOFFS: dict[str, dict[str, object]] = {
    "bioprinting-workbench": {
        "bytes": 3445,
        "sha256": "fb164ff1811960b9cdee932cb393d420ad0e5445eaf37fc2c2923c3fa6cc28a0",
        "commit": "d92b2a35523e33a2604df89223332ed207885871",
        "zone_id": "bio-lab",
        "service_id": "tissue_model_research",
        "artifact_count": 6,
    },
    "iris-color-without-contacts": {
        "bytes": 6872,
        "sha256": "6e3906297aff72e51ddd613659abb2f2478fb1cba0e1aedb5227f963e72ba244",
        "commit": "ed717d2764cf5da48a6231c5ec7eb4bb4a2d296a",
        "zone_id": "medical-research",
        "service_id": "ocular_pharmacology_evidence",
        "artifact_count": 9,
    },
    "organoid-oxygen-lab": {
        "bytes": 3341,
        "sha256": "dc2e05241825e0216aa81fb50b7fc07610398e86d5f8714cee544c7d735192b4",
        "commit": "aac786f3634d6453e59dce66c158e605d24d88a3",
        "zone_id": "bio-lab",
        "service_id": "oxygen_transport_modeling",
        "artifact_count": 4,
    },
    "organoid-phenotyping": {
        "bytes": 3401,
        "sha256": "ae61651829d99dc58c50ce016e5264be4b26f2c533bc5305e771211be848c875",
        "commit": "378fc09f13ea5e1f8d031829b7073c07232b6bf6",
        "zone_id": "bio-lab",
        "service_id": "organoid_phenotype_readout",
        "artifact_count": 3,
    },
}


class Settlement002IntakeTests(unittest.TestCase):
    def test_vendored_multisite_balance_pin_and_canonical_encoding(self):
        raw = BALANCE_PATH.read_bytes()
        self.assertEqual(len(raw), PINNED_BALANCE_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_BALANCE_SHA256)
        self.assertNotIn(b"\r", raw)

        report = json.loads(raw.decode("utf-8"))
        canonical = (
            json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        self.assertEqual(raw, canonical)

    def test_vendored_desk_handoff_pins_and_cli_validator(self):
        found_files = sorted(p.name for p in HANDOFFS_DIR.glob("*.json"))
        self.assertEqual(
            found_files,
            sorted(f"{repo}.json" for repo in PINNED_HANDOFFS),
        )

        for repo, meta in PINNED_HANDOFFS.items():
            path = HANDOFFS_DIR / f"{repo}.json"
            with self.subTest(repo=repo):
                raw = path.read_bytes()
                self.assertEqual(len(raw), meta["bytes"])
                self.assertEqual(hashlib.sha256(raw).hexdigest(), meta["sha256"])
                self.assertNotIn(b"\r", raw)

                # Validate via tools/settlement_multisite.py validate-desk-handoff CLI
                out_buf = io.StringIO()
                with redirect_stdout(out_buf):
                    rc = sm.main(["validate-desk-handoff", str(path), "--json"])
                self.assertEqual(rc, 0)
                result = json.loads(out_buf.getvalue())
                self.assertEqual(result["schema"], sm.DESK_HANDOFF_CHECK_SCHEMA)
                self.assertEqual(result["source_schema"], sm.DESK_HANDOFF_SCHEMA)
                self.assertEqual(result["repo"], repo)
                self.assertEqual(result["zone_id"], meta["zone_id"])
                self.assertEqual(result["service_id"], meta["service_id"])
                self.assertEqual(result["artifact_count"], meta["artifact_count"])
                self.assertEqual(result["handoff_sha256"], meta["sha256"])
                self.assertEqual(result["handoff_bytes"], meta["bytes"])
                self.assertIs(result["bytes_verified"], True)
                self.assertEqual(
                    result["scientific_review"], "not_established_by_this_tool"
                )
                self.assertIs(result["confirmatory_claim_allowed"], False)
                self.assertEqual(result["sustainability"], "not_assessed")

    def test_multisite_balance_seven_site_invariants(self):
        report = json.loads(BALANCE_PATH.read_text(encoding="utf-8"))

        self.assertEqual(report["schema"], "settlement-multisite-balance/2")
        self.assertEqual(report["scenario_id"], "settlement-002")
        self.assertEqual(report["scenario_sha256"], PINNED_SCENARIO_V2_SHA256)
        self.assertIs(report["synthetic"], True)
        self.assertEqual(report["sustainability"], "not_assessed")
        self.assertEqual(report["horizon_days"], 30)
        self.assertEqual(report["population"], {"residents": 24})

        # 14 repos, 10 zones, 7 modeled sites, 0 uncovered
        self.assertEqual(report["contribution_count"], 14)
        self.assertEqual(len(report["contributions"]), 14)
        self.assertEqual(len(report["zones_covered"]), 10)
        self.assertEqual(report["zones_without_contribution"], [])
        self.assertEqual(report["repos_without_contribution"], [])
        self.assertEqual(report["site_count"], 7)
        self.assertEqual(len(report["sites"]), 7)

        # Participation split: 11 operational / 3 evidence_or_dimensionless_only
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

        # Cross-pin: embedded regen-workbench Phase 2 contribution matches local file
        regen_entry = next(
            c for c in report["contributions"] if c["repo"] == "regen-workbench"
        )
        local_contrib = ROOT / "examples" / "settlement-002" / "contribution.json"
        local_raw = local_contrib.read_bytes()
        self.assertEqual(regen_entry["sha256"], PINNED_REGEN_V2_CONTRIB_SHA256)
        self.assertEqual(regen_entry["sha256"], hashlib.sha256(local_raw).hexdigest())
        self.assertEqual(regen_entry["bytes"], len(local_raw))
        self.assertEqual(regen_entry["zone_id"], "medical-research")
        self.assertEqual(regen_entry["participation_class"], "operational")
        self.assertEqual(regen_entry["numeric_resource_entries_across_sites"], 14)

        # Services: 17 canonical services, 0 unmet needs, 0 unused provides
        services = report["services"]
        self.assertEqual(len(services["by_service"]), 17)
        self.assertEqual(services["unmet_needs"], [])
        self.assertEqual(services["unused_provides"], [])
        evidence_desk = services["by_service"]["evidence_desk"]
        self.assertEqual(
            [p["repo"] for p in evidence_desk["providers"]], ["regen-workbench"]
        )
        self.assertEqual(len(evidence_desk["needers"]), 7)

        # Mars oxygen deficit vs Earth and Moon oxygen surplus
        earth_o2 = report["sites"]["earth-subsurface"]["resources"]["oxygen_kg_per_day"]
        moon_o2 = report["sites"]["moon-subsurface"]["resources"]["oxygen_kg_per_day"]
        mars_o2 = report["sites"]["mars-subsurface"]["resources"]["oxygen_kg_per_day"]
        self.assertEqual(earth_o2["status"], "surplus_or_balanced")
        self.assertGreater(earth_o2["net"], 0)
        self.assertEqual(moon_o2["status"], "surplus_or_balanced")
        self.assertGreater(moon_o2["net"], 0)
        self.assertEqual(mars_o2["status"], "deficit")
        self.assertLess(mars_o2["net"], 0)

        # deep-space-ship explicitly deferred
        deferred = report["deferred_sites"]
        self.assertEqual(len(deferred), 1)
        self.assertEqual(deferred[0]["site_id"], "deep-space-ship")
        self.assertEqual(deferred[0]["status"], "deferred")

        # Gates keep BG-001..015 UNRESOLVED and sustainability not_assessed
        gates_text = "\n".join(report["gates"])
        self.assertIn("BG-001..015", gates_text)
        self.assertIn("not_assessed", gates_text)
        self.assertIn("deep-space-ship", gates_text)

    def test_provenance_and_summary_record_all_pins_and_deferred_card_rationale(self):
        provenance = PROVENANCE_PATH.read_text(encoding="utf-8")
        summary = SUMMARY_PATH.read_text(encoding="utf-8")

        required_prov = [
            "habitat-resource-sandbox",
            "agy/settlement-002",
            PINNED_HUB_COMMIT,
            PINNED_BALANCE_SHA256,
            PINNED_BALANCE_MD_SHA256,
            PINNED_BALANCE_CSV_SHA256,
            PINNED_SITE_SUMMARY_CSV_SHA256,
            PINNED_SCENARIO_V2_SHA256,
            PINNED_REGEN_V2_CONTRIB_SHA256,
            "BG-001..015",
            "deep-space-ship",
            "not_assessed",
            "not_established_by_this_tool",
            "tests/test_public_desk.py",
            "tools/data/research-progress.json",
        ]
        for repo, meta in PINNED_HANDOFFS.items():
            required_prov.extend([repo, str(meta["sha256"]), str(meta["commit"])])

        for token in required_prov:
            with self.subTest(doc="PROVENANCE.md", token=token):
                self.assertIn(token, provenance)

        for token in (
            PINNED_HUB_COMMIT,
            PINNED_BALANCE_SHA256,
            PINNED_REGEN_V2_CONTRIB_SHA256,
            "mars-subsurface",
            "oxygen_kg_per_day",
            "deep-space-ship",
            "BG-001..015",
            "not_assessed",
            "not_established_by_this_tool",
            "bioprinting-workbench",
            "iris-color-without-contacts",
            "organoid-oxygen-lab",
            "organoid-phenotyping",
            "tests/test_public_desk.py",
        ):
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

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

        desk = progress.catalog(ROOT)
        self.assertEqual(desk["count"], 29)
        self.assertEqual(
            sum(card["artifact_integrity"]["declared"] for card in desk["updates"]), 52
        )


if __name__ == "__main__":
    unittest.main()
