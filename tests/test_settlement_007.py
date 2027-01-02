"""Tests for settlement-007 vendored contract v5, contribution emitter, 9 virtual-cell hooks, and preservation pins."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import regen_cellgemma as cg  # noqa: E402
import regen_vc_common as vc_common  # noqa: E402
import regen_virtual_cells as rvc  # noqa: E402
import research_progress as progress  # noqa: E402
import settlement_007_contract as ops  # noqa: E402
import settlement_007_contribution as s007  # noqa: E402

SCENARIO_PATH = REPO_ROOT / "examples" / "settlement-007" / "scenario.json"
CONTRIBUTION_PATH = (
    REPO_ROOT / "examples" / "settlement-007" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = REPO_ROOT / "tools" / "settlement_007_contract.py"
DOCS_PATH = REPO_ROOT / "docs" / "settlement-007.md"

PINNED_SCENARIO_BYTES = 16908
PINNED_SCENARIO_SHA256 = (
    "c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475"
)
PINNED_VENDORED_CONTRACT_BYTES = 107744
PINNED_VENDORED_CONTRACT_SHA256 = (
    "90c3245a41067833281c309ffb885be0e30c7be7a5256885f92b5f444c2f511e"
)
PINNED_CONTRIBUTION_BYTES = 34107
PINNED_CONTRIBUTION_SHA256 = (
    "25a94266263c5dce0e83866b01ff57254a76f2ebc95330d20e73df24480694c2"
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
EXPECTED_VIRTUAL_CELL_FAMILIES = [
    "arc-stack",
    "arc-state-se",
    "arc-state-st",
    "bionemo-nim",
    "c2s-scale",
    "cellgemma",
    "luna",
    "omtx",
    "tahoe-x1",
]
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

PRESERVED_SETTLEMENT_006_AND_WIP_SHA256: dict[str, str] = {
    # Frozen settlement-006 contract, scenario, contribution, worksheet & studies
    "examples/settlement-006/scenario.json": "ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8",
    "tools/settlement_006_contract.py": "334ecabac318a5b1de02e80c9c0de48862f680bea3ca8269428d02e5cadc6aca",
    "examples/settlement-006/operations-contribution.json": "031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400",
    "examples/settlement-006/owner-s3-worksheet.json": "5b5ff18a4baa15ce93e88a5c4262aa6378d205c7c53610c90733ae56284f5505",
    "studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json": "1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16",
    "examples/settlement-005/operations-contribution.json": "ed5751e8f3b8824df433762994bd9f973687da123d11338a167d97b13f53922a",
}


class Settlement007Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)

    def test_vendored_scenario_and_contract_match_exact_phase1a_pins(self) -> None:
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
        self.assertEqual(scenario["schema"], "settlement-operations-scenario/5")
        self.assertEqual(scenario["scenario_id"], "settlement-007")
        self.assertEqual(
            scenario["primary_tie_break_mode"], "prefer_non_humanoid_stationary_first"
        )
        self.assertIn("offline_dry_run_fixture", scenario["virtual_cell_adapter_statuses"])

    def test_committed_contribution_v5_matches_pins_reemits_and_validates(self) -> None:
        c_raw = CONTRIBUTION_PATH.read_bytes()
        self.assertEqual(len(c_raw), PINNED_CONTRIBUTION_BYTES)
        self.assertEqual(ops.sha256_bytes(c_raw), PINNED_CONTRIBUTION_SHA256)
        self.assertNotIn(b"\r", c_raw)

        rebuilt = s007.build_operations_contribution(
            scenario_path=SCENARIO_PATH, repo_root=REPO_ROOT
        )
        self.assertEqual(ops.canonical_json_bytes(rebuilt), c_raw)

        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        self.assertEqual(
            ops.validate_contribution(
                rebuilt, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
            ),
            [],
        )

    def test_contribution_v5_retains_13_empirical_links_with_zero_inflation(self) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        self.assertEqual(contrib["schema"], "operations-contribution/5")
        self.assertEqual(contrib["scenario_id"], "settlement-007")
        self.assertEqual(contrib["scenario_sha256"], PINNED_SCENARIO_SHA256)
        self.assertEqual(contrib["repo"], "regen-workbench")
        self.assertEqual(contrib["zone_id"], "medical-research")

        links = contrib["longevity_links"]
        self.assertEqual(len(links), 13)
        covered_hallmarks = sorted({h for link in links for h in link["hallmarks"]})
        self.assertEqual(covered_hallmarks, EXPECTED_GROUNDED_HALLMARKS)
        self.assertNotIn("stem_cell_exhaustion", covered_hallmarks)

        depth_counts: dict[str, int] = {}
        observed: dict[str, str] = {}
        for link in links:
            self.assertEqual(link["evidence_level"], "literature_evidence_only")
            self.assertEqual(link["owner_review_status"], "pending")
            self.assertNotEqual(link["evidence_depth"], "E4_human_or_lifespan")
            depth = link["evidence_depth"]
            depth_counts[depth] = depth_counts.get(depth, 0) + 1
            observed[link["link_id"]] = depth

        self.assertEqual(observed, EXPECTED_LINK_EVIDENCE_DEPTH)
        self.assertEqual(depth_counts.get("E1_in_vitro_or_correlative", 0), 9)
        self.assertEqual(depth_counts.get("E2_target_engagement", 0), 1)
        self.assertEqual(depth_counts.get("E3_in_vivo_model", 0), 3)
        self.assertEqual(depth_counts.get("E4_human_or_lifespan", 0), 0)
        self.assertEqual(
            observed["regen-workbench:longevity-epigenetic-transient-reprogramming"],
            "E1_in_vitro_or_correlative",
        )

        dep_repos = [dep["on_repo"] for dep in contrib["dependencies"]]
        self.assertEqual(dep_repos, EXPECTED_ACTIVE_DEPENDENCIES)
        for retired in RETIRED_REPOS:
            self.assertNotIn(retired, dep_repos)

    def test_nine_virtual_cell_tool_hooks_schema_sorted_and_pass_regen_vc_validate(
        self,
    ) -> None:
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)
        hooks = contrib["virtual_cell_tool_hooks"]
        self.assertEqual(len(hooks), 9)

        hook_ids = [h["hook_id"] for h in hooks]
        self.assertEqual(hook_ids, sorted(hook_ids))
        link_ids = {l["link_id"] for l in contrib["longevity_links"]}
        self.assertTrue(set(hook_ids).isdisjoint(link_ids))

        families = [h["model_family"] for h in hooks]
        self.assertEqual(families, EXPECTED_VIRTUAL_CELL_FAMILIES)

        data_root = self.tmp / "data"
        with patch.object(regen, "DATA", data_root), \
                patch.object(regen, "CACHE", self.tmp / "cache"), \
                patch.object(regen, "PROV", data_root / "provenance"), \
                patch.dict(os.environ, {"REGEN_DATA": str(data_root)}, clear=False), \
                patch.object(vc_common, "build_opener", side_effect=AssertionError("no network")), \
                patch.object(cg, "build_opener", side_effect=AssertionError("no network")):
            for hook in hooks:
                adapter_id = hook["model_family"]
                source_ref = hook["source_ref"]
                with self.subTest(hook_id=hook["hook_id"], adapter=adapter_id):
                    self.assertEqual(hook["adapter_status"], "offline_dry_run_fixture")
                    self.assertEqual(
                        hook["evidence_depth_cap"], "in_silico_or_synthetic_only"
                    )
                    self.assertIs(hook["wet_lab_validation_required"], True)
                    self.assertIs(hook["clinical_or_therapeutic_authorized"], False)
                    self.assertTrue(source_ref.startswith("examples/virtual_cells/"))
                    fixture_path = REPO_ROOT / source_ref
                    self.assertTrue(fixture_path.is_file())

                    # Direct Python validator check
                    summary = rvc.validate_file(adapter_id, fixture_path)
                    self.assertEqual(summary["status"], "valid")
                    self.assertEqual(summary["adapter_id"], adapter_id)
                    self.assertEqual(
                        summary["evidence_tier"], "in_silico_or_synthetic_only"
                    )
                    self.assertFalse(summary["confirmatory_claim_allowed"])
                    self.assertFalse(
                        summary["clinical_or_cosmetic_intervention_authorized"]
                    )

                    # Full CLI `regen vc validate --adapter <family> <source_ref>` check
                    out_buf = io.StringIO()
                    with redirect_stdout(out_buf):
                        regen.main(["vc", "validate", "--adapter", adapter_id, str(fixture_path)])
                    cli_res = json.loads(out_buf.getvalue())
                    self.assertEqual(cli_res["status"], "valid")
                    self.assertEqual(cli_res["adapter_id"], adapter_id)
                    self.assertEqual(
                        cli_res["canonical_sha256"], summary["canonical_sha256"]
                    )

            self.assertEqual(list((data_root / "provenance").glob("*")), [])

    def test_virtual_cell_tool_hooks_fail_closed_negative_contract_checks(self) -> None:
        scenario, scenario_sha = ops.load_scenario(SCENARIO_PATH)
        contrib, _ = ops.load_strict_json(CONTRIBUTION_PATH)

        cases = (
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "evidence_depth_cap", "E1_in_vitro_or_correlative"
                ),
                "evidence_depth_cap",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "wet_lab_validation_required", False
                ),
                "wet_lab_validation_required",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "clinical_or_therapeutic_authorized", True
                ),
                "clinical_or_therapeutic_authorized",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "adapter_status", "clinical_live"
                ),
                "adapter_status",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"].reverse(),
                "sorted by hook_id",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "hook_id", d["longevity_links"][0]["link_id"]
                ),
                "must not collide",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "source_ref", "examples/virtual_cells/does-not-exist.json"
                ),
                "does not exist",
            ),
            (
                lambda d: d["virtual_cell_tool_hooks"][0].__setitem__(
                    "notes", "leaked /" + "workspace/regen-workbench/file.json"
                ),
                "must not contain host",
            ),
        )
        for mutator, expected_substr in cases:
            bad = copy.deepcopy(contrib)
            mutator(bad)
            errs = ops.validate_contribution(
                bad, scenario, scenario_sha, repo_root=REPO_ROOT, raise_on_error=False
            )
            self.assertTrue(
                any(expected_substr in e for e in errs), (expected_substr, errs)
            )

    def test_snapshot_missing_catalog_models_raises_contract_error(self) -> None:
        for payload in ({"catalog": {}}, {"catalog": {"models": []}}):
            with self.subTest(payload=payload):
                snap_raw = json.dumps(payload).encode("utf-8")
                snap_path = self.tmp.joinpath(*s007.PINNED_VC_SNAPSHOT_PARTS)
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
                    patch.object(s007, "PINNED_VC_SNAPSHOT_BYTES", len(snap_raw)),
                    patch.object(
                        s007,
                        "PINNED_VC_SNAPSHOT_SHA256",
                        hashlib.sha256(snap_raw).hexdigest(),
                    ),
                    patch.object(s007.fmodels, "load_catalog", return_value=fake_doc),
                ):
                    with self.assertRaises(ops.ContractError) as ctx:
                        s007.summarize_foundation_models(repo_root=self.tmp)
                self.assertIn(
                    "studies/virtual-cell-tool-ecosystem-2026-12-02/"
                    "catalog_snapshot.json missing embedded catalog.models",
                    str(ctx.exception),
                )

    def test_cli_check_contract_validate_and_symlink_refusal(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s007.main(["check"])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("OK:", stdout.getvalue())
        self.assertIn("links=13, virtual_cell_tool_hooks=9, deps=9", stdout.getvalue())

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = ops.main(
                [
                    "validate-contribution",
                    str(CONTRIBUTION_PATH),
                    "--scenario",
                    str(SCENARIO_PATH),
                    "--repo-root",
                    str(REPO_ROOT),
                ]
            )
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn(
            "longevity_links=13, virtual_cell_tool_hooks=9, dependencies=9",
            stdout.getvalue(),
        )

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s007.main(["validate", str(CONTRIBUTION_PATH)])
        self.assertEqual(rc, 0, stderr.getvalue())
        self.assertIn("virtual_cell_tool_hooks=9", stdout.getvalue())

        # Symlink output refusal on emit
        target = self.tmp / "target.json"
        target.write_text("{}", encoding="utf-8")
        link = self.tmp / "link.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = s007.main(["emit", "--out", str(link)])
        self.assertEqual(rc, 2)
        self.assertIn("symlink", stderr.getvalue())
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")

    def test_no_host_workspace_paths_in_phase2e_files(self) -> None:
        forbidden = "/" + "workspace" + "/"
        files_to_check = [
            SCENARIO_PATH,
            CONTRIBUTION_PATH,
            REPO_ROOT / "tools" / "settlement_007_contribution.py",
            DOCS_PATH,
            REPO_ROOT / "tests" / "test_settlement_007.py",
        ]
        for path in files_to_check:
            self.assertTrue(path.is_file(), f"missing deliverable {path}")
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(forbidden, text, f"host path found in {path}")
            self.assertNotIn("\r", text, f"CRLF found in {path}")

    def test_exact_preservation_of_settlement_006_pins_wip_files_and_desk(self) -> None:
        for rel_path, expected_sha in PRESERVED_SETTLEMENT_006_AND_WIP_SHA256.items():
            full = REPO_ROOT / rel_path
            with self.subTest(file=rel_path):
                self.assertTrue(full.is_file(), f"missing preserved file {rel_path}")
                actual = hashlib.sha256(full.read_bytes()).hexdigest()
                self.assertEqual(actual, expected_sha)

        rows = progress._document(REPO_ROOT)
        self.assertGreaterEqual(len(rows), 29)
        self.assertGreaterEqual(sum(len(row["artifacts"]) for row in rows), 52)
        for row in rows:
            self.assertIn(row["evidence_kind"], progress.KINDS)
            self.assertTrue(row["artifacts"])


if __name__ == "__main__":
    unittest.main()
