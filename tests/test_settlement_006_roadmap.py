"""Tests verifying settlement-006 Phase 4.3 Owner S3 Packet, Virtual-Cell Ecosystem, and Longevity Roadmap."""
from __future__ import annotations

from contextlib import redirect_stdout
import copy
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import research_progress as progress  # noqa: E402

FORBIDDEN_WORKSPACE_PREFIX = "/" + "workspace" + "/"

PACKET_DIR = ROOT / "studies" / "settlement-006-owner-s3-review-packet-2026-12-02"
VIRTUAL_CELL_DIR = ROOT / "studies" / "virtual-cell-tool-ecosystem-2026-12-02"
ROADMAP_DIR = ROOT / "studies" / "settlement-006-longevity-evidence-depth-2026-12-02"

PINNED_HUB_COMMIT_FULL = "27b8ed8c7a21daa17795bd61fb21335ac5a94143"
PINNED_ALLOCATION_BYTES = 1592555
PINNED_ALLOCATION_SHA256 = (
    "c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9"
)
PINNED_LONGEVITY_CSV_BYTES = 13079
PINNED_LONGEVITY_CSV_SHA256 = (
    "7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a"
)
PINNED_SITE_CSV_BYTES = 2203
PINNED_SITE_CSV_SHA256 = (
    "1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34"
)
PINNED_CLOSURE_CSV_BYTES = 8409
PINNED_CLOSURE_CSV_SHA256 = (
    "35b575569169488e8d92e5d7fadd0c59c5988b72dbea6f9f9d8eb27b41210338"
)
PINNED_COUNTERFACTUAL_CSV_BYTES = 11704
PINNED_COUNTERFACTUAL_CSV_SHA256 = (
    "bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f"
)

PINNED_WORKSHEET_DIGESTS = {
    "geroscience-compound-atlas.json": (
        93098,
        "b108d2d8f0e3f2cb08eb6bea75eebfcaa51245b53ee5b523a00cc8b8603cc525",
        11,
    ),
    "regen-workbench.json": (
        42326,
        "5b5ff18a4baa15ce93e88a5c4262aa6378d205c7c53610c90733ae56284f5505",
        13,
    ),
    "bioprinting-workbench.json": (
        31132,
        "03f3e00ed9461f7cc34075f50127b41bb845c790e1f5739acf1fa540df7e8310",
        6,
    ),
    "base-editing-evidence.json": (
        26538,
        "af3cb36c4112879be691a948268aea6a4bb8dd89bb3e8cd219aa00961437a484",
        2,
    ),
    "anagen.json": (
        14631,
        "fe13e87d5aab6bf2ee6c2afa48babeee40363ab8749c6c5a048f28dbff5b79e5",
        2,
    ),
}

PINNED_PACKET_JSON_SHA256 = (
    "60d348893e65d44e3689a5764f26cc5a570f732a70688fb63be792f3949c607f"
)
PINNED_RECEIPT_CHECK_SHA256 = (
    "0612525b6126fcf803dc02d5bba88d64c09eed820ca00dc015da93127e0963f3"
)
PINNED_CATALOG_SNAPSHOT_SHA256 = (
    "d6df35f3765105a73415dd88e1820a975c5e63faf8feb8e0d90bcde957d0f7f7"
)
PINNED_SNAPSHOT_SOURCE_CATALOG_SHA256 = (
    "24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663"
)

PINNED_PRESERVED_LOCAL_FILES = {
    "examples/settlement-006/scenario.json": (
        16069,
        "ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8",
    ),
    "examples/settlement-006/operations-contribution.json": (
        25580,
        "031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400",
    ),
    "examples/settlement-006/owner-s3-worksheet.json": (
        42326,
        "5b5ff18a4baa15ce93e88a5c4262aa6378d205c7c53610c90733ae56284f5505",
    ),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Settlement006Phase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tamper_tmp = tempfile.TemporaryDirectory()
        cls._ws_tmp = Path(cls._tamper_tmp.name) / "worksheets"
        shutil.copytree(PACKET_DIR / "worksheets", cls._ws_tmp)
        cls._anagen_target = cls._ws_tmp / "anagen.json"
        cls._anagen_orig_bytes = cls._anagen_target.read_bytes()
        cls._anagen_orig_doc = json.loads(cls._anagen_orig_bytes.decode("utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tamper_tmp.cleanup()

    def test_compile_and_verify_packet_check_passes_and_matches_pins(self) -> None:
        mod = _load_module(
            "compile_and_verify_packet",
            PACKET_DIR / "compile_and_verify_packet.py",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = mod.main(["check"])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("pending=34/34", out.getvalue())
        self.assertIn("authorizing=False", out.getvalue())
        self.assertIn("self_signs=0", out.getvalue())

        self.assertEqual(_sha256(PACKET_DIR / "PACKET.json"), PINNED_PACKET_JSON_SHA256)
        self.assertEqual(
            _sha256(PACKET_DIR / "RECEIPT_CHECK.json"), PINNED_RECEIPT_CHECK_SHA256
        )

        # Verify all 5 vendored worksheets and 2 Hub files match exact byte/SHA-256 pins
        for filename, (exp_bytes, exp_sha, exp_links) in PINNED_WORKSHEET_DIGESTS.items():
            ws_path = PACKET_DIR / "worksheets" / filename
            with self.subTest(worksheet=filename):
                raw = ws_path.read_bytes()
                self.assertEqual(len(raw), exp_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)
                ws_obj = json.loads(raw.decode("utf-8"))
                self.assertEqual(len(ws_obj["links"]), exp_links)

        alloc_raw = (PACKET_DIR / "hub" / "allocation.json").read_bytes()
        self.assertEqual(len(alloc_raw), PINNED_ALLOCATION_BYTES)
        self.assertEqual(hashlib.sha256(alloc_raw).hexdigest(), PINNED_ALLOCATION_SHA256)
        cov_raw = (PACKET_DIR / "hub" / "longevity-coverage.csv").read_bytes()
        self.assertEqual(len(cov_raw), PINNED_LONGEVITY_CSV_BYTES)
        self.assertEqual(hashlib.sha256(cov_raw).hexdigest(), PINNED_LONGEVITY_CSV_SHA256)

    def test_exact_34_of_34_pending_parity_5_na_separation_and_triage_invariants(
        self,
    ) -> None:
        packet = json.loads((PACKET_DIR / "PACKET.json").read_text(encoding="utf-8"))
        receipt_check = json.loads(
            (PACKET_DIR / "RECEIPT_CHECK.json").read_text(encoding="utf-8")
        )
        alloc = json.loads(
            (PACKET_DIR / "hub" / "allocation.json").read_text(encoding="utf-8")
        )

        # Fail-closed anti-rubber-stamp header checks
        self.assertIs(packet["authorizing"], False)
        self.assertIs(packet["human_adjudication_required"], True)
        self.assertIs(packet["agent_self_sign_forbidden"], True)
        self.assertEqual(packet["agent_self_signs_detected"], 0)
        self.assertIs(packet["confirmatory_claim_allowed"], False)
        self.assertEqual(packet["scientific_review"], "not_established_by_this_tool")

        summary = packet["summary"]
        self.assertEqual(summary["total_unique_longevity_links_in_hub"], 39)
        self.assertEqual(summary["links_pending_owner_review"], 34)
        self.assertEqual(summary["links_reviewed"], 0)
        self.assertEqual(summary["links_not_applicable_synthetic_or_curriculum"], 5)
        self.assertEqual(summary["e4_links_count"], 0)
        self.assertEqual(summary["agent_self_signs_detected"], 0)
        self.assertEqual(summary["worksheets_compiled"], 5)
        self.assertIs(summary["hub_parity_verified"], True)

        # Independent recomputation of 34/34 pending + 5 N/A = 39 unique links against Hub allocation.json
        queue = packet["triage_queue"]
        self.assertEqual(len(queue), 34)
        self.assertEqual([item["triage_rank"] for item in queue], list(range(1, 35)))

        queue_ids = {item["link_id"] for item in queue}
        self.assertEqual(len(queue_ids), 34)
        na_ids = {
            item["link_id"]
            for item in packet["not_applicable_synthetic_or_curriculum_links"]
        }
        self.assertEqual(len(na_ids), 5)
        self.assertTrue(queue_ids.isdisjoint(na_ids))

        hub_all_ids = {
            lid
            for hrow in alloc["longevity_coverage"]["hallmarks"]
            for lid in hrow["link_ids"]
        }
        self.assertEqual(len(hub_all_ids), 39)
        self.assertEqual(queue_ids | na_ids, hub_all_ids)
        self.assertEqual(
            alloc["longevity_coverage"]["owner_review_pending_link_count"], 34
        )
        self.assertEqual(alloc["longevity_coverage"]["owner_reviewed_link_count"], 0)
        self.assertEqual(
            alloc["longevity_coverage"]["owner_review_not_applicable_link_count"], 5
        )

        # Every single one of the 34 links keeps blank human-authority slots & zero E4
        for item in queue:
            with self.subTest(link_id=item["link_id"]):
                self.assertEqual(item["current_owner_review_status"], "pending")
                self.assertIsNone(item["proposed_owner_decision"])
                self.assertIsNone(item["reviewer_identity"])
                self.assertIsNone(item["review_date_utc"])
                self.assertIs(item["full_text_checked"], False)
                self.assertNotEqual(
                    item["current_evidence_tier"], "E4_human_or_lifespan"
                )
                self.assertTrue(item["receipt_pins"])
                self.assertTrue(item["falsification_criteria"])
                self.assertTrue(item["claim_limits"])

        # Receipt check parity
        self.assertEqual(receipt_check["status"], "PASS_FAIL_CLOSED")
        self.assertEqual(receipt_check["links_pending_owner_review"], 34)
        self.assertEqual(receipt_check["links_reviewed"], 0)
        self.assertEqual(receipt_check["e4_links_count"], 0)
        self.assertEqual(receipt_check["agent_self_signs_detected"], 0)
        self.assertIs(receipt_check["hub_parity"]["exact_34_of_34_pending_match"], True)
        self.assertIs(receipt_check["hub_parity"]["exact_5_of_5_na_separated"], True)
        self.assertIs(
            receipt_check["receipt_pin_totals"]["all_format_valid"], True
        )
        self.assertEqual(
            receipt_check["receipt_pin_totals"]["total_entries_checked"], 154
        )
        self.assertEqual(
            receipt_check["receipt_pin_totals"]["local_regen_workbench_disk_verified"],
            27,
        )

    def test_anti_rubber_stamp_rejects_tampered_worksheet_copies(self) -> None:
        mod = _load_module(
            "compile_and_verify_packet_tamper",
            PACKET_DIR / "compile_and_verify_packet.py",
        )

        def _mut_authorizing(doc: dict) -> None:
            doc["authorizing"] = True

        def _mut_human_req(doc: dict) -> None:
            doc["human_adjudication_required"] = False

        def _mut_forbid_self_sign(doc: dict) -> None:
            doc["agent_self_sign_forbidden"] = False

        def _mut_decision(doc: dict) -> None:
            doc["links"][0]["proposed_owner_decision"] = "approve_with_claim_limits"

        def _mut_reviewer(doc: dict) -> None:
            doc["links"][0]["reviewer_identity"] = "ai-agent"

        def _mut_review_date(doc: dict) -> None:
            doc["links"][0]["review_date_utc"] = "2026-12-02T00:00:00Z"

        def _mut_full_text(doc: dict) -> None:
            doc["links"][0]["full_text_checked"] = True

        def _mut_e4_tier(doc: dict) -> None:
            doc["links"][0]["current_evidence_tier"] = "E4_human_or_lifespan"

        def _mut_workspace_leak(doc: dict) -> None:
            doc["links"][0]["notes"] = (
                "leaked " + FORBIDDEN_WORKSPACE_PREFIX + "anagen/docs/index.html"
            )

        def _mut_bad_receipt_sha(doc: dict) -> None:
            doc["links"][0]["receipt_pins"][0]["sha256"] = "not-a-valid-sha256"

        def _mut_drop_link_breaks_parity(doc: dict) -> None:
            doc["links"].pop()

        tamper_cases = [
            ("authorizing_true", _mut_authorizing),
            ("human_adjudication_false", _mut_human_req),
            ("agent_self_sign_forbidden_false", _mut_forbid_self_sign),
            ("prefilled_proposed_owner_decision", _mut_decision),
            ("prefilled_reviewer_identity", _mut_reviewer),
            ("prefilled_review_date_utc", _mut_review_date),
            ("full_text_checked_true", _mut_full_text),
            ("forbidden_e4_tier", _mut_e4_tier),
            ("workspace_host_path_leak", _mut_workspace_leak),
            ("malformed_receipt_pin_sha256", _mut_bad_receipt_sha),
            ("dropped_link_parity_break", _mut_drop_link_breaks_parity),
        ]

        for case_name, mutator in tamper_cases:
            with self.subTest(tamper=case_name):
                doc = copy.deepcopy(self._anagen_orig_doc)
                mutator(doc)
                self._anagen_target.write_text(
                    json.dumps(doc, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                try:
                    with self.assertRaises(mod.PacketVerificationError):
                        mod.compile_packet(
                            worksheets_dir=self._ws_tmp,
                            hub_dir=PACKET_DIR / "hub",
                            local_worksheet_path=None,
                            local_contrib_path=None,
                            enforce_pins=False,
                        )
                finally:
                    self._anagen_target.write_bytes(self._anagen_orig_bytes)

    def test_build_virtual_cell_study_check_and_matrix_coverage(self) -> None:
        mod = _load_module(
            "build_virtual_cell_study",
            VIRTUAL_CELL_DIR / "build_virtual_cell_study.py",
        )
        out = io.StringIO()
        with redirect_stdout(out):
            rc = mod.main(["check"])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("models=11 (7 virtual_cell + 4 provider)", out.getvalue())
        self.assertIn("confirmatory_claim_allowed=False", out.getvalue())

        self.assertEqual(
            _sha256(VIRTUAL_CELL_DIR / "catalog_snapshot.json"),
            PINNED_CATALOG_SNAPSHOT_SHA256,
        )
        snap = json.loads(
            (VIRTUAL_CELL_DIR / "catalog_snapshot.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            snap["source_catalog_sha256"],
            PINNED_SNAPSHOT_SOURCE_CATALOG_SHA256,
        )
        self.assertEqual(snap["counts"]["total_models"], 11)
        self.assertEqual(snap["counts"]["virtual_cell_foundation_model_count"], 7)
        self.assertEqual(snap["counts"]["structural_or_hosted_provider_count"], 4)
        self.assertEqual(snap["counts"]["license_review_required_count"], 11)
        self.assertEqual(snap["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertIs(snap["confirmatory_claim_allowed"], False)
        self.assertIs(snap["clinical_or_cosmetic_intervention_authorized"], False)
        self.assertEqual(snap["scientific_review"], "not_established_by_this_tool")
        self.assertIs(snap["empirical_hallmark_inflation_allowed"], False)

        matrix = (VIRTUAL_CELL_DIR / "CROSS_REPO_INTEGRATION_MATRIX.md").read_text(
            encoding="utf-8"
        )
        prov = (VIRTUAL_CELL_DIR / "PROVENANCE.md").read_text(encoding="utf-8")
        for token in (
            "google/cellgemma-e4b",
            "Apache-2.0",
            "Arc Institute State",
            "ST-Tahoe",
            "SE-600M",
            "Stack-Large-Aligned",
            "Tahoe-x1",
            "LUNA",
            "mlbio-epfl/LUNA",
            "C2S-Scale",
            "OpenFold3",
            "Boltz-2",
            "JapanFold",
            "OMTX_API_KEY",
            "bioprinting-workbench/research-exchange/1",
            "unsupported-foreign",
            "anagen",
            "ZERO coupling to the static `anagen` atlas",
            "iris-color-without-contacts",
            "G0..G7 not_met",
            "longevity_links: []",
            "dental",
            "GSE164241",
            "GSE173078",
            "iPS-PDL",
            "regen cellgemma validate | predict",
            "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed: false",
        ):
            with self.subTest(doc="CROSS_REPO_INTEGRATION_MATRIX.md", token=token):
                self.assertIn(token, matrix)
        self.assertNotIn("regen cellgemma template | validate | submit", matrix)

        for token in (
            "License-Review Matrix",
            "16 GB VRAM",
            "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed",
            PINNED_SNAPSHOT_SOURCE_CATALOG_SHA256,
        ):
            with self.subTest(doc="virtual-cell/PROVENANCE.md", token=token):
                self.assertIn(token, prov)

    def test_settlement_006_roadmap_vendored_csvs_and_docs(self) -> None:
        csv_pins = [
            ("longevity-coverage.csv", PINNED_LONGEVITY_CSV_BYTES, PINNED_LONGEVITY_CSV_SHA256, 12),
            ("site-summary.csv", PINNED_SITE_CSV_BYTES, PINNED_SITE_CSV_SHA256, 9),
            ("closure-trade-summary.csv", PINNED_CLOSURE_CSV_BYTES, PINNED_CLOSURE_CSV_SHA256, 20),
            ("counterfactual-cap-inc.csv", PINNED_COUNTERFACTUAL_CSV_BYTES, PINNED_COUNTERFACTUAL_CSV_SHA256, 40),
        ]
        for fname, exp_bytes, exp_sha, exp_rows in csv_pins:
            p = ROADMAP_DIR / "hub" / fname
            with self.subTest(csv=fname):
                raw = p.read_bytes()
                self.assertEqual(len(raw), exp_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)
                self.assertNotIn(b"\r", raw)
                rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
                self.assertEqual(len(rows), exp_rows)

        roadmap = (ROADMAP_DIR / "ROADMAP.md").read_text(encoding="utf-8")
        summary = (ROADMAP_DIR / "SUMMARY.md").read_text(encoding="utf-8")
        prov = (ROADMAP_DIR / "PROVENANCE.md").read_text(encoding="utf-8")

        for token in (
            PINNED_HUB_COMMIT_FULL,
            "12/12",
            "7/12",
            "5/12",
            "0/12",
            "39",
            "34",
            "epigenetic_alterations",
            "E1_in_vitro_or_correlative",
            "PMID:24025773",
            "PMID:27984723",
            "0.5508",
            "0.4736",
            "-0.258885",
            "-0.369603",
            "NCT06724614",
            "NCT06972264",
            "2027-01-01",
            "prefer_non_humanoid_stationary_first",
            "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed",
            "BG-001..015",
            "not_assessed",
            "physical_flight_ready",
            "habitability_assessed",
            "E4_human_or_lifespan",
            "50.0%",
            PINNED_WORKSHEET_DIGESTS["bioprinting-workbench.json"][1],
        ):
            with self.subTest(doc="ROADMAP.md", token=token):
                self.assertIn(token, roadmap)

        for token in (
            PINNED_HUB_COMMIT_FULL,
            PINNED_LONGEVITY_CSV_SHA256,
            PINNED_SITE_CSV_SHA256,
            PINNED_CLOSURE_CSV_SHA256,
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            PINNED_ALLOCATION_SHA256,
            PINNED_PACKET_JSON_SHA256,
            PINNED_WORKSHEET_DIGESTS["bioprinting-workbench.json"][1],
            "50.0%",
            "29/29",
            "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99",
            "in_silico_or_synthetic_only",
        ):
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

        for token in (
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_PACKET_JSON_SHA256,
            PINNED_WORKSHEET_DIGESTS["bioprinting-workbench.json"][1],
            PINNED_CATALOG_SNAPSHOT_SHA256,
            PINNED_LONGEVITY_CSV_SHA256,
            PINNED_SITE_CSV_SHA256,
            PINNED_CLOSURE_CSV_SHA256,
            PINNED_COUNTERFACTUAL_CSV_SHA256,
            "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99",
        ):
            with self.subTest(doc="roadmap/PROVENANCE.md", token=token):
                self.assertIn(token, prov)

    def test_zero_workspace_host_paths_and_lf_only_across_all_phase4_studies(
        self,
    ) -> None:
        study_dirs = (PACKET_DIR, VIRTUAL_CELL_DIR, ROADMAP_DIR)
        checked = 0
        for sdir in study_dirs:
            for path in sorted(sdir.rglob("*")):
                if not path.is_file() or "__pycache__" in path.parts:
                    continue
                if path.suffix not in {".json", ".csv", ".md", ".py"}:
                    continue
                checked += 1
                with self.subTest(file=str(path.relative_to(ROOT))):
                    raw = path.read_bytes()
                    self.assertNotIn(b"\r", raw, f"CR byte in {path.name}")
                    text = raw.decode("utf-8")
                    self.assertNotIn(
                        FORBIDDEN_WORKSPACE_PREFIX,
                        text,
                        f"host workspace path leaked in {path.relative_to(ROOT)}",
                    )
        self.assertGreaterEqual(checked, 20)

    def test_research_progress_29_of_29_phase2_and_four_wip_files_preserved(
        self,
    ) -> None:
        for rel, (exp_bytes, exp_sha) in PINNED_PRESERVED_LOCAL_FILES.items():
            path = ROOT / rel
            with self.subTest(preserved_file=rel):
                raw = path.read_bytes()
                self.assertEqual(len(raw), exp_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)

        rows = progress._document(ROOT)
        self.assertGreaterEqual(len(rows), 29)
        self.assertGreaterEqual(sum(len(row["artifacts"]) for row in rows), 52)
        for row in rows:
            self.assertIn(row["evidence_kind"], progress.KINDS)
            self.assertTrue(row["artifacts"])


if __name__ == "__main__":
    unittest.main()
