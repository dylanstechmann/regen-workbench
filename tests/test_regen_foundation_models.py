"""Offline tests for the virtual-cell & structural foundation-model catalog, CLI, MCP resource, and Desk route."""
from __future__ import annotations

from contextlib import redirect_stdout
import copy
import http.client
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import regen_desk  # noqa: E402
import regen_foundation_models as fmodels  # noqa: E402
import regen_mcp  # noqa: E402

CATALOG_PATH = REPO_ROOT / "config" / "foundation-models.json"
BLUEPRINTS_PATH = REPO_ROOT / "config" / "research-blueprints.json"

EXPECTED_VIRTUAL_CELL_IDS = {
    "cellgemma-e4b",
    "arc-state-st",
    "arc-state-se",
    "arc-stack",
    "tahoe-x1",
    "luna-epfl",
    "c2s-scale",
}
EXPECTED_PROVIDER_IDS = {
    "nvidia-openfold3",
    "nvidia-boltz2",
    "japanfold-openfold3",
    "omtx-hosted-bio",
    "talkfold",
}
EXPECTED_REQUIRED_AREAS = {
    "senescence",
    "reprogramming",
    "tissues",
    "organoids",
    "exploratory",
    "appearance",
    "dental",
    "organs",
    "nanomedicine",
}
EXPECTED_PORTFOLIO_REPOS = {
    "regen-workbench",
    "geroscience-compound-atlas",
    "base-editing-evidence",
    "bioprinting-workbench",
    "anagen",
    "iris-color-without-contacts",
}


class FoundationModelCatalogTests(unittest.TestCase):
    def test_catalog_validates_with_exact_12_entries_and_boundaries(self) -> None:
        doc = fmodels.load_catalog(CATALOG_PATH, blueprints_path=BLUEPRINTS_PATH)
        self.assertEqual(doc["schema_version"], "regen-foundation-models/1")
        self.assertEqual(doc["updated_on"], "2026-12-31")
        self.assertEqual(doc["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertFalse(doc["confirmatory_claim_allowed"])
        self.assertFalse(doc["clinical_or_cosmetic_intervention_authorized"])
        self.assertEqual(doc["scientific_review"], "not_established_by_this_tool")

        models = doc["models"]
        self.assertEqual(len(models), 12)
        by_id = {m["id"]: m for m in models}
        vc_ids = {m["id"] for m in models if m["category"] == "virtual_cell_foundation_model"}
        prov_ids = {m["id"] for m in models if m["category"] == "structural_or_hosted_provider"}
        self.assertEqual(vc_ids, EXPECTED_VIRTUAL_CELL_IDS)
        self.assertEqual(prov_ids, EXPECTED_PROVIDER_IDS)

        self.assertEqual(
            by_id["cellgemma-e4b"]["integration_status"],
            "request_schema_ready_opt_in_endpoint",
        )
        self.assertEqual(
            by_id["cellgemma-e4b"]["local_16gb_vram_fit"],
            "feasible_quantized_or_sglang",
        )
        self.assertEqual(
            by_id["cellgemma-e4b"]["provider_routes"],
            ["local_sglang", "nvidia_bionemo_nim_watch", "omtx_watch", "huggingface_weights"],
        )
        for mid in EXPECTED_VIRTUAL_CELL_IDS - {"cellgemma-e4b"}:
            self.assertEqual(by_id[mid]["integration_status"], "request_schema_ready_opt_in_endpoint")
            self.assertTrue(by_id[mid]["cli_entrypoint"].startswith("regen vc predict --adapter "))
            self.assertTrue(by_id[mid]["env_vars"])
        for mid in ("nvidia-openfold3", "nvidia-boltz2", "japanfold-openfold3", "talkfold"):
            self.assertEqual(by_id[mid]["integration_status"], "live_cli_adapter")
        self.assertEqual(by_id["talkfold"]["cli_entrypoint"], "regen talkfold")
        self.assertEqual(
            by_id["talkfold"]["env_vars"],
            ["TALKFOLD_BOLTZ2_CACHE", "OPENAI_API_KEY", "GEMINI_API_KEY"],
        )
        self.assertEqual(by_id["japanfold-openfold3"]["urls"], ["https://japanfold.aiand.com/"])
        self.assertEqual(
            by_id["omtx-hosted-bio"]["integration_status"],
            "provider_key_registered_endpoint_planned",
        )
        self.assertEqual(by_id["omtx-hosted-bio"]["cli_entrypoint"], "regen omtx")
        self.assertEqual(by_id["omtx-hosted-bio"]["env_vars"], ["OMTX_API_KEY", "OMTX_ENDPOINT_URL"])

        valid_areas = fmodels.load_blueprint_area_ids(BLUEPRINTS_PATH)
        covered_areas: set[str] = set()
        covered_repos: set[str] = set()
        for entry in models:
            self.assertTrue(entry["license_review_required"])
            self.assertEqual(entry["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
            self.assertFalse(entry["confirmatory_claim_allowed"])
            self.assertFalse(entry["clinical_or_cosmetic_intervention_authorized"])
            self.assertEqual(entry["scientific_review"], "not_established_by_this_tool")
            self.assertTrue(entry["required_negative_controls"])
            self.assertTrue(set(entry["research_desk_areas"]).issubset(valid_areas))
            covered_areas.update(entry["research_desk_areas"])
            covered_repos.update(entry["target_portfolio_repos"])

        self.assertTrue(EXPECTED_REQUIRED_AREAS.issubset(covered_areas))
        self.assertTrue(EXPECTED_PORTFOLIO_REPOS.issubset(covered_repos))

    def test_validate_catalog_rejects_epistemic_and_schema_violations(self) -> None:
        base = fmodels.load_catalog(CATALOG_PATH, blueprints_path=BLUEPRINTS_PATH)
        valid_areas = fmodels.load_blueprint_area_ids(BLUEPRINTS_PATH)

        bad_claim = copy.deepcopy(base)
        bad_claim["models"][0]["confirmatory_claim_allowed"] = True
        self.assertTrue(fmodels.validate_catalog(bad_claim, valid_areas=valid_areas))

        bad_cosmetic = copy.deepcopy(base)
        bad_cosmetic["models"][0]["clinical_or_cosmetic_intervention_authorized"] = True
        self.assertTrue(fmodels.validate_catalog(bad_cosmetic, valid_areas=valid_areas))

        bad_area = copy.deepcopy(base)
        bad_area["models"][0]["research_desk_areas"].append("nonexistent_blueprint")
        errors = fmodels.validate_catalog(bad_area, valid_areas=valid_areas)
        self.assertTrue(any("unknown blueprint area" in e for e in errors), errors)

        bad_url = copy.deepcopy(base)
        bad_url["models"][0]["urls"] = ["http://insecure.example/model"]
        errors = fmodels.validate_catalog(bad_url, valid_areas=valid_areas)
        self.assertTrue(any("https://" in e for e in errors), errors)

        bad_path = copy.deepcopy(base)
        bad_path["models"][0]["domain_notes"] = "leaked /" + "workspace/secret"
        errors = fmodels.validate_catalog(bad_path, valid_areas=valid_areas)
        self.assertTrue(any("workspace path" in e for e in errors), errors)

    def test_provider_env_readiness_reads_only_environ_and_never_opens_dotenv(self) -> None:
        secret = "nvapi-example-synthetic-secret-token-999"
        omtx_secret = "omtx-example-synthetic-secret-token-888"
        with patch.object(Path, "open", side_effect=AssertionError("must never open .env")), \
                patch.object(Path, "read_text", side_effect=AssertionError("must never read .env")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("must never read .env")):
            empty = fmodels.provider_env_readiness({})
            self.assertFalse(empty["nvidia_nim"]["configured"])
            self.assertFalse(empty["omtx"]["configured"])
            self.assertTrue(empty["nvidia_nim"]["configured_not_verified"])

            populated = fmodels.provider_env_readiness({
                "NVIDIA_API_KEY": secret,
                "OMTX_API_KEY": omtx_secret,
            })
        self.assertTrue(populated["nvidia_nim"]["configured"])
        self.assertTrue(populated["omtx"]["configured"])
        self.assertFalse(populated["japanfold"]["configured"])
        self.assertFalse(populated["cellgemma_endpoint"]["configured"])
        for info in populated.values():
            self.assertTrue(info["configured_not_verified"])
        serialized = json.dumps(populated)
        self.assertNotIn(secret, serialized)
        self.assertNotIn(omtx_secret, serialized)

    def test_filter_and_recommend_route_deterministic(self) -> None:
        anagen_models = fmodels.filter_models(repo="anagen", catalog_path=CATALOG_PATH)
        self.assertGreaterEqual(len(anagen_models), 6)
        self.assertTrue(all("anagen" in m["target_portfolio_repos"] for m in anagen_models))

        iris_alias_models = fmodels.filter_models(
            repo="reversible-iris-color-change", catalog_path=CATALOG_PATH
        )
        iris_canonical_models = fmodels.filter_models(
            repo="iris-color-without-contacts", catalog_path=CATALOG_PATH
        )
        self.assertTrue(iris_alias_models)
        self.assertEqual(
            [m["id"] for m in iris_alias_models],
            [m["id"] for m in iris_canonical_models],
        )

        iris_route = fmodels.recommend_route(
            "melanocyte perturbation screen",
            repo="reversible-iris-color-change",
            catalog_path=CATALOG_PATH,
            environ={},
        )
        self.assertEqual(iris_route["query"]["repo"], "iris-color-without-contacts")

        spatial = fmodels.recommend_route(
            "3d spatial tissue reconstruction from scRNA-seq for bioprinting construct",
            tissue="vascularized organoid",
            repo="bioprinting-workbench",
            catalog_path=CATALOG_PATH,
            environ={},
        )
        self.assertEqual(spatial["recommendations"][0]["id"], "luna-epfl")
        self.assertEqual(spatial["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertFalse(spatial["confirmatory_claim_allowed"])

        pert = fmodels.recommend_route(
            "senolytic small molecule perturbation screen",
            tissue="gingiva",
            repo="regen-workbench",
            catalog_path=CATALOG_PATH,
            environ={},
        )
        self.assertEqual(pert["recommendations"][0]["id"], "cellgemma-e4b")
        self.assertIn("dental", pert["query"]["inferred_areas"])

        fold = fmodels.recommend_route(
            "protein ligand co-folding affinity surrogate",
            repo="geroscience-compound-atlas",
            catalog_path=CATALOG_PATH,
            environ={},
        )
        self.assertIn(fold["recommendations"][0]["id"], {"nvidia-boltz2", "nvidia-openfold3"})
        self.assertTrue(any("PDB" in note for note in fold["preflight_notes"]))

        steer = fmodels.recommend_route(
            "steer GPCR active-state conformation with natural language distogram constraints",
            repo="regen-workbench",
            catalog_path=CATALOG_PATH,
            environ={},
        )
        self.assertEqual(steer["recommendations"][0]["id"], "talkfold")
        self.assertTrue(any("MITNC-1.0" in note for note in steer["preflight_notes"]))

    def test_regen_cli_models_subcommands_dispatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(regen, "DATA", root / "data"), \
                    patch.object(regen, "CACHE", root / "cache"), \
                    patch.object(regen, "PROV", root / "data" / "provenance"):
                out = io.StringIO()
                with redirect_stdout(out):
                    regen.main(["models", "check"])
                self.assertIn("OK: foundation-models.json", out.getvalue())
                self.assertIn("models=12", out.getvalue())

                out_json = io.StringIO()
                with redirect_stdout(out_json):
                    regen.main(["models", "catalog", "--area", "nanomedicine", "--json"])
                parsed = json.loads(out_json.getvalue())
                self.assertEqual(parsed["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
                self.assertEqual(parsed["count"], 6)

                out_alias = io.StringIO()
                with redirect_stdout(out_alias):
                    regen.main(["models", "catalog", "--repo", "reversible-iris-color-change", "--json"])
                alias_parsed = json.loads(out_alias.getvalue())
                self.assertGreaterEqual(alias_parsed["count"], 1)
                self.assertTrue(
                    all("iris-color-without-contacts" in m["target_portfolio_repos"] for m in alias_parsed["models"])
                )

    def test_desk_http_get_foundation_models_filters_and_redacts_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(regen, "DATA", root / "data"), \
                    patch.object(regen, "CACHE", root / "cache"), \
                    patch.object(regen, "PROV", root / "provenance"):
                desk = regen_desk.Desk(root / "desk")
                self.addCleanup(lambda: desk.executor.shutdown(wait=True))
                server = ThreadingHTTPServer(("127.0.0.1", 0), regen_desk.make_handler(desk))
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                self.addCleanup(server.server_close)
                self.addCleanup(server.shutdown)

                fake_secret = "omtx-secret-value-never-leak-777"
                with patch.dict(os.environ, {"OMTX_API_KEY": fake_secret}, clear=False):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/api/foundation-models?area=dental&repo=anagen")
                    resp = conn.getresponse()
                    raw = resp.read().decode("utf-8")
                    conn.close()
                    self.assertEqual(resp.status, 200)
                    self.assertNotIn(fake_secret, raw)
                    payload = json.loads(raw)
                    self.assertTrue(payload["read_only"])
                    self.assertFalse(payload["remote_execution_via_desk_allowed"])
                    self.assertEqual(payload["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
                    self.assertTrue(payload["provider_readiness"]["omtx"]["configured"])
                    self.assertTrue(payload["provider_readiness"]["omtx"]["configured_not_verified"])
                    self.assertGreaterEqual(payload["filtered_count"], 5)
                    for m in payload["models"]:
                        self.assertIn("dental", m["research_desk_areas"])
                        self.assertIn("anagen", m["target_portfolio_repos"])

                    # Reject unknown filter query param cleanly
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/api/foundation-models?bogus=1")
                    bad_resp = conn.getresponse()
                    bad_resp.read()
                    conn.close()
                    self.assertEqual(bad_resp.status, 400)

    def test_mcp_exposes_read_only_catalog_resource_and_no_remote_model_tools(self) -> None:
        tool_names = {t["name"] for t in regen_mcp.TOOLS}
        for forbidden in ("regen_cellgemma", "regen_fold_nvidia", "regen_boltz2", "regen_fold_japanfold", "regen_talkfold"):
            self.assertNotIn(forbidden, tool_names)

        resources = regen_mcp._list_resources()
        by_uri = {r["uri"]: r for r in resources}
        self.assertIn("regen://config/foundation-models.json", by_uri)
        self.assertEqual(by_uri["regen://config/foundation-models.json"]["mimeType"], "application/json")

        with patch.object(regen_mcp, "CONFIG_DIR", REPO_ROOT / "config"):
            state = {"initialized": True}
            resp = regen_mcp.handle_message(
                {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "resources/read",
                    "params": {"uri": "regen://config/foundation-models.json"},
                },
                state,
            )
            content = resp["result"]["contents"][0]
            self.assertEqual(content["mimeType"], "application/json")
            parsed = json.loads(content["text"])
            self.assertEqual(parsed["schema_version"], "regen-foundation-models/1")
            self.assertEqual(len(parsed["models"]), 12)

    def test_desk_ui_models_tab_preserves_progress_slice(self) -> None:
        html = (REPO_ROOT / "tools" / "desk" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-tab="models"', html)
        self.assertIn('id="models"', html)
        self.assertIn("in_silico_or_synthetic_only", html)

        app_js = (REPO_ROOT / "tools" / "desk" / "app.js").read_text(encoding="utf-8")
        idx_progress = app_js.index("function renderProgress()")
        idx_notice = app_js.index("function notice(")
        idx_models = app_js.index("function renderFoundationModels()")
        self.assertLess(idx_progress, idx_notice)
        self.assertGreater(idx_models, idx_notice)


if __name__ == "__main__":
    unittest.main()
