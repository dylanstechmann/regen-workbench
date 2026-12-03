"""Tests verifying settlement-007 Phase 4.1 Virtual-Cell Verification Study and Longevity Roadmap."""
from __future__ import annotations

import builtins
from contextlib import redirect_stdout
import csv
import hashlib
import http.client
import importlib.util
import io
import json
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import research_progress as progress  # noqa: E402

FORBIDDEN_WORKSPACE_PREFIX = "/" + "workspace" + "/"
FORBIDDEN_HOME_PREFIX = "/" + "home" + "/" + "vscode" + "/"

VC_VERIFY_DIR = ROOT / "studies" / "settlement-007-virtual-cell-verification-2026-12-02"
ROADMAP_DIR = ROOT / "studies" / "settlement-007-longevity-evidence-depth-2026-12-02"

PINNED_HUB_COMMIT_FULL = "40d18eaeb1788e1d1f865927a2727a3983df0671"
PINNED_ALLOCATION_BYTES = 1728183
PINNED_ALLOCATION_SHA256 = (
    "976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f"
)
PINNED_VC_CSV_BYTES = 23778
PINNED_VC_CSV_SHA256 = (
    "605e65825de56c6bb4addf41485259c586b21506045d67b1b9cf2b53d1494fa7"
)
PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256 = (
    "884fec7753c9083b7259a49e72b89139c614fb56da578ebdf618827a3e935bf1"
)

PINNED_MATRIX_JSON_BYTES = 80573
PINNED_MATRIX_JSON_SHA256 = (
    "e3d35754d297e6ea75b78b1856fd933efdd8e308c223b8dcc440e6cf05a641b6"
)
PINNED_VERIFY_REPORT_BYTES = 21486
PINNED_VERIFY_REPORT_SHA256 = (
    "41057afb8279fce8626d39e741ffab309fdc1837aa6265db658263dfd672d649"
)
PINNED_VERIFY_PROVENANCE_BYTES = 15023
PINNED_VERIFY_PROVENANCE_SHA256 = (
    "0225dbcf0b2760a864a5c9923b79384837b9c0d0b8dff7e7b9e5c48505661450"
)

PINNED_ROADMAP_HUB_INPUTS: dict[str, tuple[int, str, int | None]] = {
    "longevity-coverage.csv": (
        13079,
        "7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a",
        12,
    ),
    "virtual-cell-adapter-readiness.csv": (
        23778,
        "605e65825de56c6bb4addf41485259c586b21506045d67b1b9cf2b53d1494fa7",
        35,
    ),
    "site-summary.csv": (
        2203,
        "1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34",
        9,
    ),
    "closure-trade-summary.csv": (
        27446,
        "9eca507dd842c6e962c3259d0a153405a64abfdd5d2b5812f3f8de199257efac",
        62,
    ),
    "energy-thermal-overlay.csv": (
        7085,
        "678f5dede32d74d11b3657ab1a2d6b23b3c1a293dd4cb9f2c118bfefeaa8ade3",
        10,
    ),
    "allocation-report.md": (
        26592,
        "3e7a7e90006a22d76cc7879dd2d877fe1b17f489f5e92d08bb16fc3d2c81b9f3",
        None,
    ),
}

PINNED_PROTECTED_FILES_SHA256: dict[str, str] = {
    # Phase-0 / core research desk & foundation-model assets
    "tools/data/research-progress.json": (
        "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99"
    ),
    "config/foundation-models.json": (
        "24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663"
    ),
    "config/research-blueprints.json": (
        "b41b690a5f866dd94b813003e2394a52b4ebf2b13919a190d66666937b8fd4f8"
    ),
    "tools/regen_foundation_models.py": (
        "d2e8781ea7340f0d77be3944ee513207f7c3f2372e3d24e324458cc26969da26"
    ),
    "tools/regen_cellgemma.py": (
        "ccf034dfd4f4d0d55d5d70dc343c596f11d1e9e6ac2b094a6099d3ab84cd5fb7"
    ),
    "tools/regen_cellxgene.py": (
        "51355732546076d4d00f99fb5974ff82142f761984779dfba67a0e4b6078a4d2"
    ),
    # Phase-1B virtual-cell adapter suite
    "config/virtual-cell-adapters.json": (
        "dfe708976c80548e7461a1fb339664057edce9e6729e2744d58c03ff7e8222bd"
    ),
    "tools/regen_vc_common.py": (
        "dcb081bc1ed7b1c1c321979686d757829c800fcf853408f49b5b84ddeb52fd28"
    ),
    "tools/regen_virtual_cells.py": (
        "29737a503141709e9bc35e3bcb54c4dfef47c2a03eb12f820c0f1d4651141514"
    ),
    # Frozen Phase-2E settlement-007 scenario & operations contribution
    "examples/settlement-007/operations-contribution.json": (
        "25a94266263c5dce0e83866b01ff57254a76f2ebc95330d20e73df24480694c2"
    ),
    "examples/settlement-007/scenario.json": (
        "c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475"
    ),
    # Pre-existing untouched WIP files
    "PUBLIC_RESEARCH_DESK.md": (
        "78d09177c6962dc6ece87ee911f393b42217fd79ba9579d8ea1823376135a3b4"
    ),
    "tools/compare_progress.py": (
        "70a9de2decac297136a894bd83c464a8dfcc9f9ccf913f344962a5fd746fba64"
    ),
    "tests/test_public_desk.py": (
        "66394863cf17ce487ae7b5c7b659f1df85a07ef3c4434f5cd219403120005386"
    ),
    "implementation_plan.md": (
        "1be3fc7ac0505699dce6a65c0df7e901a0ff727ea6f65e8ea2c116084501e5aa"
    ),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_verifier(module_name: str = "verify_portfolio_fixtures"):
    spec = importlib.util.spec_from_file_location(
        module_name, VC_VERIFY_DIR / "verify_portfolio_fixtures.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Settlement007Phase41Tests(unittest.TestCase):
    def test_verify_portfolio_fixtures_check_offline_zero_network_zero_dotenv(
        self,
    ) -> None:
        mod = _load_verifier("verify_portfolio_fixtures_offline")

        real_open = builtins.open
        real_path_open = Path.open
        real_read_bytes = Path.read_bytes
        real_read_text = Path.read_text

        def _assert_not_dotenv(file_arg: object) -> None:
            name = Path(str(file_arg)).name
            if name == ".env" or name.startswith(".env."):
                raise AssertionError(f"forbidden .env access detected: {file_arg!r}")

        def _guarded_open(file, *args, **kwargs):
            _assert_not_dotenv(file)
            return real_open(file, *args, **kwargs)

        def _guarded_path_open(self_path, *args, **kwargs):
            _assert_not_dotenv(self_path)
            return real_path_open(self_path, *args, **kwargs)

        def _guarded_read_bytes(self_path):
            _assert_not_dotenv(self_path)
            return real_read_bytes(self_path)

        def _guarded_read_text(self_path, *args, **kwargs):
            _assert_not_dotenv(self_path)
            return real_read_text(self_path, *args, **kwargs)

        def _forbid_network(*_args, **_kwargs):
            raise AssertionError("network access is strictly forbidden during offline verification")

        out = io.StringIO()
        with (
            patch("builtins.open", side_effect=_guarded_open),
            patch.object(Path, "open", _guarded_path_open),
            patch.object(Path, "read_bytes", _guarded_read_bytes),
            patch.object(Path, "read_text", _guarded_read_text),
            patch.object(socket, "create_connection", side_effect=_forbid_network),
            patch.object(urllib.request, "urlopen", side_effect=_forbid_network),
            patch.object(http.client.HTTPSConnection, "connect", side_effect=_forbid_network),
            patch.object(http.client.HTTPConnection, "connect", side_effect=_forbid_network),
            redirect_stdout(out),
        ):
            rc = mod.main(["check"])

        stdout_text = out.getvalue()
        self.assertEqual(rc, 0, stdout_text)
        self.assertIn("fixtures=36/36 valid", stdout_text)
        self.assertIn("bundle=1/1 (884fec7753c9 unsupported-foreign)", stdout_text)
        self.assertIn("hub_hooks=35/35 across 6 repos & 9/9 adapters", stdout_text)
        self.assertIn("empirical_links=39 (pending=34, E4=0)", stdout_text)
        self.assertIn(PINNED_MATRIX_JSON_SHA256, stdout_text)

        # Exact byte & SHA-256 checks for all three emitted artifacts
        for filename, exp_bytes, exp_sha in (
            ("VERIFICATION_MATRIX.json", PINNED_MATRIX_JSON_BYTES, PINNED_MATRIX_JSON_SHA256),
            ("VERIFY_REPORT.md", PINNED_VERIFY_REPORT_BYTES, PINNED_VERIFY_REPORT_SHA256),
            ("PROVENANCE.md", PINNED_VERIFY_PROVENANCE_BYTES, PINNED_VERIFY_PROVENANCE_SHA256),
        ):
            p = VC_VERIFY_DIR / filename
            with self.subTest(emitted=filename):
                raw = p.read_bytes()
                self.assertEqual(len(raw), exp_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)

    def test_verification_matrix_36_fixtures_1_bundle_and_hub_parity(self) -> None:
        matrix = json.loads(
            (VC_VERIFY_DIR / "VERIFICATION_MATRIX.json").read_text(encoding="utf-8")
        )
        inv = matrix["security_and_epistemic_invariants"]
        counts = matrix["counts"]
        hub = matrix["hub_cross_check"]
        bundle = matrix["bioprinting_exchange_bundle"]

        # Security & epistemic invariants
        self.assertIs(inv["all_fixtures_valid"], True)
        self.assertEqual(inv["valid_fixture_count"], 36)
        self.assertEqual(inv["total_fixture_count"], 36)
        self.assertIs(inv["bundle_valid"], True)
        self.assertEqual(inv["evidence_tier"], "in_silico_or_synthetic_only")
        self.assertIs(inv["all_evidence_tier_in_silico"], True)
        self.assertIs(inv["confirmatory_claim_allowed"], False)
        self.assertIs(inv["all_confirmatory_claim_allowed_false"], True)
        self.assertIs(inv["clinical_or_cosmetic_intervention_authorized"], False)
        self.assertIs(inv["all_clinical_or_cosmetic_intervention_authorized_false"], True)
        self.assertEqual(inv["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(inv["host_path_leaks_detected"], 0)
        self.assertEqual(inv["dotenv_reads_performed"], 0)
        self.assertEqual(inv["network_calls_made"], 0)
        self.assertEqual(inv["e4_upgrades_count"], 0)
        self.assertIs(inv["epigenetic_alterations_locked_at_e1"], True)
        self.assertEqual(inv["virtual_cell_hooks_counted_toward_empirical_longevity_links"], 0)
        self.assertIs(inv["https_only_omtx_enforced"], True)
        self.assertEqual(inv["direct_cellgemma_parity_count"], 8)
        self.assertEqual(inv["validated_omtx_count"], 4)

        # Counts across 6 repos, 9 adapters, 36 fixtures, 1 bundle, 29 vendored files
        self.assertEqual(counts["participating_repos"], 6)
        self.assertEqual(counts["canonical_adapters_covered"], 9)
        self.assertEqual(counts["total_request_fixtures"], 36)
        self.assertEqual(counts["local_regen_workbench_fixtures"], 10)
        self.assertEqual(counts["vendored_partner_fixtures"], 26)
        self.assertEqual(counts["research_exchange_bundles"], 1)
        self.assertEqual(counts["vendored_files_total"], 29)
        self.assertEqual(counts["hub_virtual_cell_hooks_matched"], 35)
        self.assertEqual(counts["documented_companion_fixtures"], 1)

        # Per-repo counts match exact portfolio inventory
        per_repo = {row["repo"]: row["fixture_count"] for row in matrix["per_repo_summary"]}
        self.assertEqual(
            per_repo,
            {
                "regen-workbench": 10,
                "bioprinting-workbench": 4,
                "geroscience-compound-atlas": 4,
                "base-editing-evidence": 4,
                "anagen": 8,
                "iris-color-without-contacts": 6,
            },
        )

        # All 9 canonical adapters and all 5 domain tracks present with 100% valid fixtures
        adapters = {row["adapter_id"]: row for row in matrix["per_adapter_summary"]}
        self.assertEqual(
            set(adapters.keys()),
            {
                "cellgemma",
                "arc-state-st",
                "arc-state-se",
                "arc-stack",
                "tahoe-x1",
                "luna",
                "c2s-scale",
                "omtx",
                "bionemo-nim",
            },
        )
        for aid, row in adapters.items():
            with self.subTest(adapter=aid):
                self.assertEqual(row["valid_count"], row["fixture_count"])
                self.assertGreaterEqual(row["fixture_count"], 1)

        tracks = {row["domain_track"]: row for row in matrix["per_domain_track_summary"]}
        self.assertEqual(
            set(tracks.keys()),
            {
                "regenerative_anti_aging",
                "bioprinting",
                "hair",
                "iris",
                "mouth_teeth_gums_ligaments",
            },
        )
        self.assertEqual(sum(row["fixture_count"] for row in tracks.values()), 36)

        # Every single one of the 36 fixtures satisfies epistemic & schema invariants
        self.assertEqual(len(matrix["fixtures"]), 36)
        for frow in matrix["fixtures"]:
            with self.subTest(fixture=f"{frow['source_repo']}:{frow['source_repo_rel']}"):
                self.assertEqual(frow["status"], "valid")
                self.assertEqual(frow["evidence_tier"], "in_silico_or_synthetic_only")
                self.assertIs(frow["confirmatory_claim_allowed"], False)
                self.assertIs(frow["clinical_or_cosmetic_intervention_authorized"], False)
                self.assertEqual(frow["scientific_review"], "not_established_by_this_tool")
                self.assertGreaterEqual(frow["negative_control_count"], 1)
                if frow["adapter_id"] == "cellgemma":
                    self.assertIs(frow["direct_cellgemma_parity_verified"], True)
                if frow["adapter_id"] == "omtx":
                    self.assertIs(frow["https_only_omtx_verified"], True)

        # Bioprinting Research Exchange bundle parity
        self.assertEqual(bundle["canonical_sha256"], PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256)
        self.assertIs(bundle["cross_language_canonical_digest_parity"], True)
        self.assertEqual(bundle["artifacts_verified_count"], 4)
        self.assertEqual(bundle["artifacts_failed_count"], 0)
        self.assertEqual(bundle["model_runs_statuses"], ["unsupported-foreign"])
        self.assertIs(bundle["all_model_runs_unsupported_foreign"], True)
        self.assertEqual(bundle["publication_review_status"], "not-approved")
        self.assertEqual(bundle["preview_conflicts_count"], 0)
        self.assertEqual(bundle["preview_blocked_count"], 0)

        # Hub cross-check parity
        self.assertEqual(hub["hub_commit"], PINNED_HUB_COMMIT_FULL)
        self.assertEqual(hub["allocation_bytes"], PINNED_ALLOCATION_BYTES)
        self.assertEqual(hub["allocation_sha256"], PINNED_ALLOCATION_SHA256)
        self.assertEqual(hub["readiness_csv_bytes"], PINNED_VC_CSV_BYTES)
        self.assertEqual(hub["readiness_csv_sha256"], PINNED_VC_CSV_SHA256)
        self.assertEqual(hub["virtual_cell_hooks_total"], 35)
        self.assertEqual(hub["virtual_cell_canonical_adapters_covered"], 9)
        self.assertEqual(hub["counted_toward_empirical_longevity_links"], 0)
        self.assertEqual(hub["empirical_longevity_unique_links"], 39)
        self.assertEqual(hub["empirical_longevity_pending_links"], 34)
        self.assertEqual(hub["empirical_longevity_reviewed_links"], 0)
        self.assertEqual(hub["empirical_longevity_not_applicable_links"], 5)
        self.assertEqual(hub["hallmarks_non_thin"], 7)
        self.assertEqual(hub["hallmarks_thin"], 5)
        self.assertEqual(hub["hallmarks_e4_claimed"], 0)
        self.assertIs(hub["epigenetic_alterations_locked_at_e1"], True)

        # Verify VERIFY_REPORT.md and PROVENANCE.md contain all pinned hashes & host-side commands
        report_md = (VC_VERIFY_DIR / "VERIFY_REPORT.md").read_text(encoding="utf-8")
        prov_md = (VC_VERIFY_DIR / "PROVENANCE.md").read_text(encoding="utf-8")
        for token in (
            "36/36",
            "35/35",
            "9/9",
            "regen vc status",
            "regen omtx status",
            PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256,
            PINNED_MATRIX_JSON_SHA256,
            "unsupported-foreign",
            "in_silico_or_synthetic_only",
            "mouth_teeth_gums_ligaments",
        ):
            self.assertIn(token, report_md)

        for rec in matrix["vendored_inputs"]:
            with self.subTest(vendored_pin=rec["vendored_rel"]):
                self.assertIn(rec["sha256"], prov_md)
                self.assertIn(rec["source_repo_rel"], prov_md)
                self.assertEqual(_sha256(VC_VERIFY_DIR / rec["vendored_rel"]), rec["sha256"])

    def test_verify_portfolio_fixtures_fails_closed_on_tampering(self) -> None:
        mod = _load_verifier("verify_portfolio_fixtures_tamper")

        def _mut_drop_neg_controls(study_tmp: Path) -> None:
            p = (
                study_tmp
                / "vendored"
                / "anagen"
                / "examples"
                / "settlement-007"
                / "virtual-cell-fixtures"
                / "cellgemma-hair-dp-screen.json"
            )
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["negative_control_panel"] = []
            p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        def _mut_host_path_leak(study_tmp: Path) -> None:
            p = (
                study_tmp
                / "vendored"
                / "geroscience-compound-atlas"
                / "examples"
                / "settlement-007"
                / "virtual-cell-fixtures"
                / "cellgemma-geroscience-intake.json"
            )
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["notes"] = "leaked " + FORBIDDEN_HOME_PREFIX + "secret.txt"
            p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        def _mut_bundle_run_status(study_tmp: Path) -> None:
            p = (
                study_tmp
                / "vendored"
                / "bioprinting-workbench"
                / "examples"
                / "settlement-007"
                / "virtual-cell-exchange"
                / "bundle.json"
            )
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["modelRuns"][0]["status"] = "succeeded"
            p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        def _mut_hub_e4_upgrade(study_tmp: Path) -> None:
            p = study_tmp / "vendored" / "hub" / "allocation.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["longevity_coverage"]["hallmarks"][2]["highest_research_evidence_depth"] = (
                "E2_target_engagement"
            )
            p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        def _mut_hub_csv_authorized_true(study_tmp: Path) -> None:
            p = study_tmp / "vendored" / "hub" / "virtual-cell-adapter-readiness.csv"
            text = p.read_text(encoding="utf-8").replace(",true,false,0,", ",true,true,0,", 1)
            p.write_text(text, encoding="utf-8")

        for case_name, mutator in (
            ("drop_negative_controls", _mut_drop_neg_controls),
            ("host_path_leak", _mut_host_path_leak),
            ("bundle_status_not_unsupported_foreign", _mut_bundle_run_status),
            ("epigenetic_e1_lock_broken", _mut_hub_e4_upgrade),
            ("hub_csv_clinical_authorized_true", _mut_hub_csv_authorized_true),
        ):
            with self.subTest(tamper=case_name):
                with tempfile.TemporaryDirectory() as tmp:
                    study_tmp = Path(tmp) / "study"
                    shutil.copytree(VC_VERIFY_DIR / "vendored", study_tmp / "vendored")
                    mutator(study_tmp)
                    with self.assertRaises(mod.PortfolioVerificationError):
                        mod.verify_portfolio(
                            study_dir=study_tmp,
                            repo_root=ROOT,
                            enforce_pins=False,
                        )

    def test_settlement_007_roadmap_hub_inputs_and_docs(self) -> None:
        hub_inputs_dir = ROADMAP_DIR / "hub-inputs"
        actual_files = {p.name for p in hub_inputs_dir.iterdir() if p.is_file()}
        self.assertEqual(actual_files, set(PINNED_ROADMAP_HUB_INPUTS.keys()))

        prov = (ROADMAP_DIR / "PROVENANCE.md").read_text(encoding="utf-8")
        roadmap = (ROADMAP_DIR / "ROADMAP.md").read_text(encoding="utf-8")
        summary = (ROADMAP_DIR / "SUMMARY.md").read_text(encoding="utf-8")

        for fname, (exp_bytes, exp_sha, exp_rows) in PINNED_ROADMAP_HUB_INPUTS.items():
            p = hub_inputs_dir / fname
            with self.subTest(hub_input=fname):
                raw = p.read_bytes()
                self.assertEqual(len(raw), exp_bytes)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), exp_sha)
                self.assertNotIn(b"\r", raw)
                self.assertIn(exp_sha, prov)
                if exp_rows is not None:
                    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
                    self.assertEqual(len(rows), exp_rows)

        # Byte-exact cross-study consistency for virtual-cell-adapter-readiness.csv
        self.assertEqual(
            (hub_inputs_dir / "virtual-cell-adapter-readiness.csv").read_bytes(),
            (VC_VERIFY_DIR / "vendored" / "hub" / "virtual-cell-adapter-readiness.csv").read_bytes(),
        )

        # Required quantitative & epistemic content in ROADMAP.md
        for token in (
            PINNED_HUB_COMMIT_FULL,
            "35",
            "36/36",
            "9/9",
            "39",
            "34",
            "7/12",
            "5/12",
            "0/12",
            "E4_human_or_lifespan",
            "epigenetic_alterations",
            "E1_in_vitro_or_correlative",
            "counted_toward_empirical_longevity_links = 0",
            "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed",
            "c23b5fef83bed2b5f93e258dfd58f13196184bac65e609ebffa0f0a0f281c8d7",
            "Platt",
            "Tanimoto",
            "0.5508",
            "0.4736",
            "-0.1674",
            "-0.3038",
            "1083275fab250860c5d0603bfc12268c7697914165799d279b2d0c130d66e110",
            "2026-12-27",
            "2027-01-01",
            "NCT06724614",
            "NCT06972264",
            "04824aeef8c3dde2b4bf64cf4015fbcceab917e3262e62218962384ab539471a",
            "GSE199013",
            "G0–G7 not_met",
            "longevity_links: []",
            "c33eca5218f2084ce2a5b9c3799721b506ae058fffaf584e567b02a68202d9ff",
            "27/54",
            "guide_design_or_protocol_provided = false",
            PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256,
            "53.878348%",
            "115,636.59",
            "64,759.14",
            "BG-001..015",
            "not_assessed",
            "physical_flight_ready",
            "habitability_assessed",
        ):
            with self.subTest(doc="ROADMAP.md", token=token):
                self.assertIn(token, roadmap)

        for token in (
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_MATRIX_JSON_SHA256,
            PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256,
            "29/29",
            "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99",
            "2026-12-27",
            "2027-01-01",
            "GSE199013",
            "G0–G7 not_met",
            "27/54",
            "in_silico_or_synthetic_only",
        ):
            with self.subTest(doc="SUMMARY.md", token=token):
                self.assertIn(token, summary)

        for token in (
            PINNED_HUB_COMMIT_FULL,
            PINNED_ALLOCATION_SHA256,
            PINNED_MATRIX_JSON_SHA256,
            PINNED_VERIFY_REPORT_SHA256,
            PINNED_BIOPRINT_BUNDLE_CANONICAL_SHA256,
            "25a94266263c5dce0e83866b01ff57254a76f2ebc95330d20e73df24480694c2",
            "c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475",
            "875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99",
        ):
            with self.subTest(doc="roadmap/PROVENANCE.md", token=token):
                self.assertIn(token, prov)

    def test_zero_host_paths_and_lf_only_across_both_studies_and_this_test(self) -> None:
        paths_to_check: list[Path] = [Path(__file__).resolve()]
        for sdir in (VC_VERIFY_DIR, ROADMAP_DIR):
            for p in sorted(sdir.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    if p.suffix in {".json", ".csv", ".md", ".py"}:
                        paths_to_check.append(p)

        self.assertGreaterEqual(len(paths_to_check), 42)
        for path in paths_to_check:
            rel = str(path.relative_to(ROOT))
            with self.subTest(file=rel):
                raw = path.read_bytes()
                self.assertNotIn(b"\r", raw, f"CR byte found in {rel}")
                text = raw.decode("utf-8")
                self.assertNotIn(
                    FORBIDDEN_WORKSPACE_PREFIX, text, f"host workspace path leaked in {rel}"
                )
                self.assertNotIn(
                    FORBIDDEN_HOME_PREFIX, text, f"host home path leaked in {rel}"
                )

    def test_protected_phase0_phase1b_phase2e_and_wip_files_preserved(self) -> None:
        for rel, exp_sha in PINNED_PROTECTED_FILES_SHA256.items():
            path = ROOT / rel
            with self.subTest(protected=rel):
                self.assertTrue(path.is_file(), f"missing protected file: {rel}")
                self.assertEqual(_sha256(path), exp_sha)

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
