"""Tests for settlement-006 vendored contract, epigenetic safety study, contribution v4, and owner-S3 worksheet."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import research_progress as progress  # noqa: E402
import settlement_006_contract as ops  # noqa: E402
import settlement_006_contribution as s006  # noqa: E402

SCENARIO_PATH = REPO_ROOT / "examples" / "settlement-006" / "scenario.json"
CONTRIBUTION_PATH = REPO_ROOT / "examples" / "settlement-006" / "operations-contribution.json"
WORKSHEET_PATH = REPO_ROOT / "examples" / "settlement-006" / "owner-s3-worksheet.json"
VENDORED_CONTRACT_PATH = REPO_ROOT / "tools" / "settlement_006_contract.py"
EPIGENETIC_STUDY_DIR = (
    REPO_ROOT / "studies" / "epigenetic-chromatin-safety-denominators-2026-12-02"
)

PINNED_SCENARIO_BYTES = 16069
PINNED_SCENARIO_SHA256 = (
    "ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8"
)
PINNED_VENDORED_CONTRACT_BYTES = 96957
PINNED_VENDORED_CONTRACT_SHA256 = (
    "334ecabac318a5b1de02e80c9c0de48862f680bea3ca8269428d02e5cadc6aca"
)
PINNED_EPIGENETIC_AUDIT_BYTES = 17077
PINNED_EPIGENETIC_AUDIT_SHA256 = (
    "1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16"
)
PINNED_CONTRIBUTION_BYTES = 25580
PINNED_CONTRIBUTION_SHA256 = (
    "031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400"
)
PINNED_WORKSHEET_BYTES = 42326
PINNED_WORKSHEET_SHA256 = (
    "5b5ff18a4baa15ce93e88a5c4262aa6378d205c7c53610c90733ae56284f5505"
)

EXPECTED_GROUNDED_HALLMARKS = [
    "altered_intercellular_communication",
    "cellular_senescence",
    "chronic_inflammation",
    "deregulated_nutrient_sensing",
    "disabled_macroautophagy",
    "dysbiosis",
    "epigenetic_alterations",
    "genomic_instability",
    "loss_of_proteostasis",
    "mitochondrial_dysfunction",
    "telomere_attrition",
]
EXPECTED_LINK_EVIDENCE_DEPTH = {
    "regen-workbench:longevity-cellular-senescence-endothelial": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-chronic-inflammation-gingival-panel": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin": "E3_in_vivo_model",
    "regen-workbench:longevity-dysbiosis-confounding-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-epigenetic-transient-reprogramming": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-genomic-instability-editing-denominators": "E2_target_engagement",
    "regen-workbench:longevity-intercellular-vascularized-spheroid": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-macroautophagy-flux-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility": "E3_in_vivo_model",
    "regen-workbench:longevity-mitochondrial-ss31-exposure-audit": "E3_in_vivo_model",
    "regen-workbench:longevity-proteostasis-turnover-denominator-audit": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-senescence-inflammatory-negative-control": "E1_in_vitro_or_correlative",
    "regen-workbench:longevity-telomere-assay-denominator-audit": "E1_in_vitro_or_correlative",
}
EXPECTED_ACTIVE_DEPENDENCIES = [
    "anagen",
    "artificial-womb-models",
    "base-editing-evidence",
    "bioprinting-workbench",
    "geroscience-compound-atlas",
    "habitat-resource-sandbox",
    "iris-color-without-contacts",
    "rural-florida-agriculture",
    "uniStemCourseSimulators",
]
RETIRED_REPOS = (
    "open-perfusion-rig",
    "organoid-oxygen-lab",
    "organoid-phenotyping",
    "regen-benchmark-kit",
    "senescence-module-score",
    "senolytic-likeness-screen",
)


def _load_epigenetic_module():
    spec = importlib.util.spec_from_file_location(
        "audit_epigenetic_safety", EPIGENETIC_STUDY_DIR / "audit_epigenetic_safety.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Settlement006Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def test_vendored_scenario_and_contract_match_exact_phase1_pins(self) -> None:
        s_raw = SCENARIO_PATH.read_bytes()
        self.assertEqual(len(s_raw), PINNED_SCENARIO_BYTES)
        self.assertEqual(ops.sha256_bytes(s_raw), PINNED_SCENARIO_SHA256)
        self.assertNotIn(b"\r", s_raw)

        c_raw = VENDORED_CONTRACT_PATH.read_bytes()
        self.assertEqual(len(c_raw), PINNED_VENDORED_CONTRACT_BYTES)
        self.assertEqual(ops.sha256_bytes(c_raw), PINNED_VENDORED_CONTRACT_SHA256)
        self.assertNotIn(b"\r", c_raw)

        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        self.assertEqual(scenario_sha, PINNED_SCENARIO_SHA256)
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/4")
        self.assertEqual(scenario["scenario_id"], "settlement-006")
        self.assertEqual(
            scenario["primary_tie_break_mode"], "prefer_non_humanoid_stationary_first"
        )

    def test_epigenetic_safety_denominators_study_recomputes_and_locks_e1(self) -> None:
        audit_path = EPIGENETIC_STUDY_DIR / "audit.json"
        raw = audit_path.read_bytes()
        self.assertEqual(len(raw), PINNED_EPIGENETIC_AUDIT_BYTES)
        self.assertEqual(ops.sha256_bytes(raw), PINNED_EPIGENETIC_AUDIT_SHA256)
        self.assertNotIn(b"\r", raw)

        mod = _load_epigenetic_module()
        rebuilt = mod.build_audit(repo_root=REPO_ROOT)
        self.assertEqual(mod.canonical_json_bytes(rebuilt), raw)

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = mod.main(["--check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())

        self.assertEqual(rebuilt["schema"], "epigenetic-chromatin-safety-denominators/1")
        self.assertEqual(rebuilt["hallmark"], "epigenetic_alterations")
        self.assertEqual(rebuilt["evidence_depth_cap"], "E1_in_vitro_or_correlative")
        self.assertTrue(rebuilt["thin_evidence_flag"])
        self.assertFalse(rebuilt["clock_equals_functional_rejuvenation"])
        self.assertEqual(rebuilt["scientific_review"], "not_established_by_this_tool")
        self.assertFalse(rebuilt["confirmatory_claim_allowed"])
        self.assertFalse(rebuilt["e4_claim_allowed"])
        self.assertEqual(rebuilt["owner_review_status"], "pending")

        pillar_ids = [p["pillar_id"] for p in rebuilt["non_clock_evidentiary_pillars"]]
        self.assertEqual(
            pillar_ids,
            [
                "chromatin_accessibility_atac_and_heterochromatin",
                "cell_identity_retention_and_lineage_fidelity",
                "full_necropsy_teratoma_dysplasia_incidence",
                "post_withdrawal_functional_durability",
            ],
        )

        by_pmid = {
            entry["pmid"]: entry
            for entry in rebuilt["portfolio_literature_boundaries"]
            if "pmid" in entry
        }
        self.assertIn("24025773", by_pmid)  # Abad 2013
        self.assertEqual(by_pmid["24025773"]["portfolio_evidence_cap"], "E0_hypothesis_or_slogan")
        self.assertIn("27984723", by_pmid)  # Ocampo 2016
        self.assertEqual(by_pmid["27984723"]["portfolio_evidence_cap"], "E1_in_vitro_or_correlative")
        self.assertIn("progeria", by_pmid["27984723"]["boundary"].lower())
        self.assertIn("abstract-only", by_pmid["27984723"]["boundary"].lower())

        self.assertTrue((EPIGENETIC_STUDY_DIR / "REPORT.md").is_file())
        self.assertTrue((EPIGENETIC_STUDY_DIR / "PROVENANCE.md").is_file())

    def test_committed_contribution_v4_and_s3_worksheet_match_pins_and_validate(self) -> None:
        c_raw = CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(len(c_raw), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(ops.sha256_bytes(c_raw), PINNED_CONTRIBUTION_SHA256)
        self.assertNotIn(b"\r", c_raw)

        w_raw = WORKSHEET_PATH.read_bytes()
        self.assertEqual(len(w_raw), PINNED_WORKSHEET_BYTES)
        self.assertEqual(ops.sha256_bytes(w_raw), PINNED_WORKSHEET_SHA256)
        self.assertNotIn(b"\r", w_raw)

        rebuilt_c = s006.build_operations_contribution(
            scenario_path=SCENARIO_PATH, repo_root=REPO_ROOT
        )
        self.assertEqual(ops.canonical_json_bytes(rebuilt_c), c_raw)

        rebuilt_w = s006.build_owner_s3_worksheet(
            scenario_path=SCENARIO_PATH, contribution=rebuilt_c, repo_root=REPO_ROOT
        )
        self.assertEqual(ops.canonical_json_bytes(rebuilt_w), w_raw)

        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        self.assertEqual(
            ops.validate_contribution(
                rebuilt_c, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
            ),
            [],
        )
        self.assertEqual(
            ops.validate_owner_s3_worksheet(rebuilt_w, repo_root=REPO_ROOT, raise_on_error=False),
            [],
        )

    def test_contribution_v4_semantics_13_links_epigenetic_lock_and_no_virtual_cell_inflation(
        self,
    ) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        self.assertEqual(contrib["schema"], "operations-contribution/4")
        self.assertEqual(contrib["scenario_id"], "settlement-006")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")

        links = contrib["longevity_links"]
        self.assertEqual(len(links), 13)
        covered_hallmarks = sorted({h for link in links for h in link["hallmarks"]})
        self.assertEqual(covered_hallmarks, EXPECTED_GROUNDED_HALLMARKS)
        self.assertNotIn("stem_cell_exhaustion", covered_hallmarks)

        observed = {}
        for link in links:
            self.assertEqual(link["evidence_level"], "literature_evidence_only")
            self.assertEqual(link["owner_review_status"], "pending")
            self.assertNotEqual(link["evidence_depth"], "E4_human_or_lifespan")
            observed[link["link_id"]] = link["evidence_depth"]
        self.assertEqual(observed, EXPECTED_LINK_EVIDENCE_DEPTH)

        # Virtual-cell catalog & epigenetic study referenced without inflating empirical link count
        self.assertIn("epigenetic-chromatin-safety-denominators-2026-12-02", contrib["longevity_note"])
        self.assertIn("config/foundation-models.json", contrib["longevity_note"])
        self.assertIn("in_silico_or_synthetic_only", contrib["longevity_note"])

        dep_repos = [dep["on_repo"] for dep in contrib["dependencies"]]
        self.assertEqual(dep_repos, EXPECTED_ACTIVE_DEPENDENCIES)
        for retired in RETIRED_REPOS:
            self.assertNotIn(retired, dep_repos)

    def test_owner_s3_worksheet_fail_closed_anti_rubber_stamp_invariants(self) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        ws, _ = ops.load_strict_json(WORKSHEET_PATH)

        self.assertEqual(ws["schema_version"], "owner-s3-adjudication-worksheet/1")
        self.assertEqual(ws["scenario_id"], "settlement-006")
        self.assertEqual(ws["repo"], "regen-workbench")
        self.assertIs(ws["authorizing"], False)
        self.assertIs(ws["human_adjudication_required"], True)
        self.assertIs(ws["agent_self_sign_forbidden"], True)
        self.assertEqual(ws["source_contribution_sha256"], PINNED_CONTRIBUTION_SHA256)
        self.assertEqual(ws["source_contribution_bytes"], PINNED_CONTRIBUTION_BYTES)

        self.assertEqual(len(ws["links"]), 13)
        self.assertEqual(
            {l["link_id"] for l in ws["links"]},
            {l["link_id"] for l in contrib["longevity_links"]},
        )
        ranks = [l["priority_rank"] for l in ws["links"]]
        self.assertEqual(ranks, list(range(1, 14)))
        for item in ws["links"]:
            self.assertEqual(item["current_owner_review_status"], "pending")
            self.assertIsNone(item["proposed_owner_decision"])
            self.assertIsNone(item["reviewer_identity"])
            self.assertIsNone(item["review_date_utc"])
            self.assertIs(item["full_text_checked"], False)
            self.assertNotEqual(item["current_evidence_tier"], "E4_human_or_lifespan")
            self.assertTrue(item["receipt_pins"])
            self.assertTrue(item["source_refs"])
            self.assertTrue(item["falsification_criteria"])
            self.assertTrue(item["claim_limits"])

        # Anti-rubber-stamp negative tests via contract validator
        for mutator, expected_substr in (
            (lambda d: d.__setitem__("authorizing", True), "authorizing"),
            (lambda d: d["links"][0].__setitem__("proposed_owner_decision", "approve"), "proposed_owner_decision"),
            (lambda d: d["links"][0].__setitem__("reviewer_identity", "ai-agent"), "reviewer_identity"),
            (lambda d: d["links"][0].__setitem__("full_text_checked", True), "full_text_checked"),
            (lambda d: d["links"][0].__setitem__("current_evidence_tier", "E4_human_or_lifespan"), "E4_human_or_lifespan"),
            (lambda d: d["links"][0]["receipt_pins"][0].__setitem__("sha256", "0" * 64), "sha256 mismatch"),
        ):
            bad = copy.deepcopy(ws)
            mutator(bad)
            errs = ops.validate_owner_s3_worksheet(bad, repo_root=REPO_ROOT, raise_on_error=False)
            self.assertTrue(any(expected_substr in e for e in errs), (expected_substr, errs))

    def test_cli_check_validate_and_symlink_refusal(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s006.main(["check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s006.main(["validate", str(CONTRIBUTION_PATH)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("longevity_links=13, dependencies=9", stdout.getvalue())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s006.main(["validate-worksheet", str(WORKSHEET_PATH)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("links=13, authorizing=False", stdout.getvalue())

        target = self.tmp / "target.json"
        target.write_text("{}", encoding="utf-8")
        link = self.tmp / "link.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s006.main(["emit-settlement-006", "--out", str(link)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", stderr.getvalue())
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")

    def test_snapshot_missing_catalog_models_raises_contract_error(self) -> None:
        for payload in ({"catalog": {}}, {"catalog": {"models": []}}):
            with self.subTest(payload=payload):
                snap_raw = json.dumps(payload).encode("utf-8")
                snap_path = self.tmp.joinpath(*s006.PINNED_VC_SNAPSHOT_PARTS)
                snap_path.parent.mkdir(parents=True, exist_ok=True)
                snap_path.write_bytes(snap_raw)
                fake_doc = {
                    "models": [
                        {
                            "id": "m1",
                            "category": "virtual_cell_foundation_model",
                        }
                    ]
                }
                with (
                    patch.object(s006, "PINNED_VC_SNAPSHOT_BYTES", len(snap_raw)),
                    patch.object(
                        s006,
                        "PINNED_VC_SNAPSHOT_SHA256",
                        hashlib.sha256(snap_raw).hexdigest(),
                    ),
                    patch.object(s006.fmodels, "load_catalog", return_value=fake_doc),
                ):
                    with self.assertRaises(ops.ContractError) as ctx:
                        s006.summarize_foundation_models(repo_root=self.tmp)
                self.assertIn(
                    "studies/virtual-cell-tool-ecosystem-2026-12-02/"
                    "catalog_snapshot.json missing embedded catalog.models",
                    str(ctx.exception),
                )

    def test_no_host_workspace_paths_in_phase2_1_files(self) -> None:
        forbidden = "/" + "workspace" + "/"
        files_to_check = [
            SCENARIO_PATH,
            CONTRIBUTION_PATH,
            WORKSHEET_PATH,
            REPO_ROOT / "config" / "foundation-models.json",
            REPO_ROOT / "examples" / "cellgemma-senescence-gingival-screen.json",
            REPO_ROOT / "tools" / "regen_foundation_models.py",
            REPO_ROOT / "tools" / "regen_cellgemma.py",
            REPO_ROOT / "tools" / "settlement_006_contribution.py",
            REPO_ROOT / "docs" / "settlement-006.md",
            EPIGENETIC_STUDY_DIR / "audit_epigenetic_safety.py",
            EPIGENETIC_STUDY_DIR / "audit.json",
            EPIGENETIC_STUDY_DIR / "REPORT.md",
            EPIGENETIC_STUDY_DIR / "PROVENANCE.md",
            REPO_ROOT / "tests" / "test_regen_foundation_models.py",
            REPO_ROOT / "tests" / "test_regen_cellgemma.py",
            REPO_ROOT / "tests" / "test_settlement_006.py",
        ]
        for path in files_to_check:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(forbidden, text, f"host path found in {path}")

    def test_research_desk_29_of_29_and_settlement_001_to_005_untouched(self) -> None:
        rows = progress._document(REPO_ROOT)
        self.assertGreaterEqual(len(rows), 29)
        self.assertGreaterEqual(sum(len(row["artifacts"]) for row in rows), 52)
        for row in rows:
            self.assertIn(row["evidence_kind"], progress.KINDS)
            self.assertTrue(row["artifacts"])
        self.assertEqual(
            ops.sha256_file(REPO_ROOT / "examples" / "settlement-005" / "operations-contribution.json"),
            "ed5751e8f3b8824df433762994bd9f973687da123d11338a167d97b13f53922a",
        )


if __name__ == "__main__":
    unittest.main()
