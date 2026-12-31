"""Offline security, schema, transport, Desk, MCP, and zero-regression tests for settlement-007 virtual-cell adapters."""
from __future__ import annotations

from contextlib import redirect_stdout
import copy
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import regen_cellgemma as cg  # noqa: E402
import regen_desk  # noqa: E402
import regen_foundation_models as fmodels  # noqa: E402
import regen_mcp  # noqa: E402
import regen_vc_common as vc_common  # noqa: E402
import regen_virtual_cells as rvc  # noqa: E402

FIXTURES_DIR = REPO_ROOT / "examples" / "virtual_cells"
ADAPTER_REGISTRY_PATH = REPO_ROOT / "config" / "virtual-cell-adapters.json"
FOUNDATION_CATALOG_PATH = REPO_ROOT / "config" / "foundation-models.json"

ALL_TEN_FIXTURES: tuple[tuple[str, str, str], ...] = (
    ("cellgemma-dental-ipspdl-screen.json", "cellgemma", "cellgemma-perturbation-request/1"),
    ("cellgemma-mptr-fibroblast-safety.json", "cellgemma", "cellgemma-perturbation-request/1"),
    ("arc-state-st-dental-pdl.json", "arc-state-st", "arc-state-st-request/1"),
    ("arc-state-se-gingival-batch.json", "arc-state-se", "arc-state-se-request/1"),
    ("arc-stack-ameloblast-niche.json", "arc-stack", "arc-stack-request/1"),
    ("tahoe-x1-geroscience-panel.json", "tahoe-x1", "tahoe-x1-request/1"),
    ("luna-periodontal-niche-3d.json", "luna", "luna-spatial-request/1"),
    ("c2s-scale-senescence-sentence.json", "c2s-scale", "c2s-scale-request/1"),
    ("omtx-mtor-lula-screen.json", "omtx", "omtx-screen-request/1"),
    ("bionemo-nim-preflight.json", "bionemo-nim", "bionemo-nim-request/1"),
)


class _FakeHTTPResponse:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self._payload = payload
        self.status = status

    def getcode(self) -> int:
        return self.status

    def read(self, limit: int = -1) -> bytes:
        return self._payload if limit < 0 else self._payload[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _SequenceOpener:
    """Mock opener returning a sequence of responses or raising exceptions."""

    def __init__(self, steps: list[_FakeHTTPResponse | Exception]) -> None:
        self.steps = list(steps)
        self.requests: list[tuple[object, object]] = []

    def open(self, req, timeout=None):
        self.requests.append((req, timeout))
        if not self.steps:
            raise AssertionError("unexpected extra HTTP call in mock opener")
        nxt = self.steps.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


class VirtualCellCommonTests(unittest.TestCase):
    def test_decode_json_rejects_duplicate_keys_nonfinite_and_excess_depth_or_nodes(self) -> None:
        with self.assertRaises(ValueError):
            vc_common.decode_json(b'{"a": 1, "a": 2}')
        for bad in (b'{"x": NaN}', b'{"x": Infinity}', b'{"x": -Infinity}'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                vc_common.decode_json(bad)
        nested = b"[" * 70 + b"1" + b"]" * 70
        with self.assertRaisesRegex(ValueError, "nesting depth"):
            vc_common.decode_json(nested, max_depth=64)
        many = json.dumps(list(range(50))).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "node limit"):
            vc_common.decode_json(many, max_nodes=20)
        with self.assertRaisesRegex(ValueError, "byte limit"):
            vc_common.decode_json(b'{"k": "abcdef"}', max_bytes=5)

    def test_host_path_rejection_blocks_unix_and_windows_paths_but_allows_urls(self) -> None:
        bad_paths = [
            "/" + "workspace/regen-workbench/file.h5ad",
            "/" + "workspace",
            "/" + "home/alice/data.h5ad",
            "/" + "Users/bob/Desktop/test.json",
            "C:\\Users\\bob\\data.h5ad",
            "D:/datasets/sample.h5ad",
            "file:///c:/tmp/foo.json",
        ]
        for sample in bad_paths:
            with self.subTest(sample=sample):
                self.assertTrue(vc_common.contains_host_path(sample))
                with self.assertRaisesRegex(ValueError, "host filesystem paths"):
                    vc_common.check_string(sample, "field")

        ok_strings = [
            "https://api.omtx.ai/v2/hub/lula-2/start",
            "http://127.0.0.1:8000/predict",
            "GSE164241:donor_01",
            "data/virtual_cells/omtx/run-01",
            "PRJDB39888_HPS0381_ipspdl.h5ad",
        ]
        for sample in ok_strings:
            with self.subTest(sample=sample):
                self.assertFalse(vc_common.contains_host_path(sample))
                self.assertEqual(vc_common.check_string(sample, "field"), sample)

    def test_endpoint_url_and_no_redirect_security(self) -> None:
        self.assertEqual(
            vc_common.validate_endpoint_url(
                "http://127.0.0.1:8000/v1/predict", "TEST_URL", allow_loopback_http=True
            ),
            "http://127.0.0.1:8000/v1/predict",
        )
        self.assertEqual(
            vc_common.validate_endpoint_url(
                "http://localhost:8000/v1/predict", "TEST_URL", allow_loopback_http=True
            ),
            "http://localhost:8000/v1/predict",
        )
        self.assertEqual(
            vc_common.validate_endpoint_url(
                "http://[::1]:8000/v1/predict", "TEST_URL", allow_loopback_http=True
            ),
            "http://[::1]:8000/v1/predict",
        )
        self.assertEqual(
            vc_common.validate_endpoint_url(
                "https://api.example.org/v1", "TEST_URL", allow_loopback_http=False
            ),
            "https://api.example.org/v1",
        )
        for bad_url, allow_lb in (
            ("http://remote.example.org/v1", True),
            ("http://127.0.0.1:8000/v1", False),
            ("http://localhost:8000/v1", False),
            ("http://[::1]:8000/v1", False),
            ("https://user:pass@api.example.org/v1", True),
            ("https://api.example.org/v1#frag", True),
            ("https://api.example.org/v1\r\nX-Inject: 1", True),
            ("ftp://api.example.org/v1", True),
            ("", True),
        ):
            with self.subTest(url=bad_url, allow_lb=allow_lb), self.assertRaises(ValueError):
                vc_common.validate_endpoint_url(bad_url, "TEST_URL", allow_loopback_http=allow_lb)

        handler = vc_common._NoRedirect()
        self.assertIsNone(
            handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example")
        )


class VirtualCellFixturesAndRegistryTests(unittest.TestCase):
    def test_all_ten_fixtures_validate_offline_with_zero_network_or_provenance(self) -> None:
        self.assertTrue((FIXTURES_DIR / "README.md").is_file())
        with tempfile.TemporaryDirectory() as tmp:
            data_root = Path(tmp) / "data"
            with patch.dict(os.environ, {"REGEN_DATA": str(data_root)}, clear=False), \
                    patch.object(vc_common, "build_opener", side_effect=AssertionError("no network")), \
                    patch.object(cg, "build_opener", side_effect=AssertionError("no network")):
                for filename, adapter_id, expected_schema in ALL_TEN_FIXTURES:
                    fixture_path = FIXTURES_DIR / filename
                    with self.subTest(fixture=filename, adapter=adapter_id):
                        self.assertTrue(fixture_path.is_file(), f"missing fixture {filename}")
                        raw_bytes = fixture_path.read_bytes()
                        self.assertNotIn(b"\r", raw_bytes)
                        parsed = vc_common.decode_json(raw_bytes, label=filename)
                        vc_common.check_no_host_paths_recursive(parsed, filename)

                        summary = rvc.validate_file(adapter_id, fixture_path)
                        self.assertEqual(summary["status"], "valid")
                        self.assertEqual(summary["adapter_id"], adapter_id)
                        self.assertEqual(summary["schema_version"], expected_schema)
                        self.assertEqual(summary["evidence_tier"], "in_silico_or_synthetic_only")
                        self.assertFalse(summary["confirmatory_claim_allowed"])
                        self.assertFalse(summary["clinical_or_cosmetic_intervention_authorized"])
                        self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")
                        self.assertEqual(len(summary["canonical_sha256"]), 64)

                        if adapter_id == "cellgemma":
                            direct = cg.validate_file(fixture_path)
                            self.assertEqual(direct["canonical_sha256"], summary["canonical_sha256"])

            self.assertFalse((data_root / "provenance").exists())

    def test_adapter_registry_validates_all_twelve_foundation_models_and_fixtures(self) -> None:
        raw = ADAPTER_REGISTRY_PATH.read_bytes()
        self.assertNotIn(b"\r", raw)
        doc = rvc.load_adapter_registry(
            ADAPTER_REGISTRY_PATH, catalog_path=FOUNDATION_CATALOG_PATH
        )
        self.assertEqual(doc["schema_version"], "regen-virtual-cell-adapters/1")
        self.assertEqual(doc["updated_on"], "2026-12-31")
        self.assertEqual(doc["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertFalse(doc["confirmatory_claim_allowed"])
        self.assertFalse(doc["clinical_or_cosmetic_intervention_authorized"])
        self.assertEqual(doc["scientific_review"], "not_established_by_this_tool")
        self.assertFalse(doc["remote_execution_via_desk_allowed"])
        self.assertFalse(doc["remote_execution_via_mcp_allowed"])

        cat = fmodels.load_catalog(FOUNDATION_CATALOG_PATH, blueprints_path=None)
        cat_ids = {m["id"] for m in cat["models"]}
        reg_ids = {a["foundation_model_id"] for a in doc["adapters"]}
        self.assertEqual(len(cat_ids), 12)
        self.assertEqual(reg_ids, cat_ids)
        self.assertIn("talkfold", reg_ids)

        for entry in doc["adapters"]:
            for rel_fixture in entry["dry_run_fixtures"]:
                self.assertTrue(
                    (REPO_ROOT / rel_fixture).is_file(),
                    f"missing dry-run fixture {rel_fixture}",
                )

        # Negative validation checks on mutated registry
        bad_claim = copy.deepcopy(doc)
        bad_claim["adapters"][0]["confirmatory_claim_allowed"] = True
        self.assertTrue(rvc.validate_adapter_registry(bad_claim, foundation_model_ids=cat_ids))

        bad_missing = copy.deepcopy(doc)
        bad_missing["adapters"].pop()
        errs = rvc.validate_adapter_registry(bad_missing, foundation_model_ids=cat_ids)
        self.assertTrue(any("missing foundation_model_id" in e for e in errs), errs)

        bad_path = copy.deepcopy(doc)
        bad_path["disclaimer"] = "leaked /" + "workspace/secret"
        errs = rvc.validate_adapter_registry(bad_path, foundation_model_ids=cat_ids)
        self.assertTrue(any("host filesystem paths" in e for e in errs), errs)

    def test_per_adapter_validators_reject_invalid_payloads(self) -> None:
        cases = [
            ("arc-state-st", "arc-state-st-dental-pdl.json", {"num_hvgs": 0}),
            ("arc-state-st", "arc-state-st-dental-pdl.json", {"num_hvgs": True}),
            ("arc-state-st", "arc-state-st-dental-pdl.json", {"perturbations": []}),
            ("arc-state-se", "arc-state-se-gingival-batch.json", {"batch_covariates": []}),
            ("arc-state-se", "arc-state-se-gingival-batch.json", {"adata_reference": "/" + "home/x/a.h5ad"}),
            ("arc-stack", "arc-stack-ameloblast-niche.json", {"gene_panel": ["dlx3"]}),
            ("arc-stack", "arc-stack-ameloblast-niche.json", {"gene_panel": ["DLX3", "DLX3"]}),
            ("tahoe-x1", "tahoe-x1-geroscience-panel.json", {"model_variant": "Tx1-99B"}),
            ("tahoe-x1", "tahoe-x1-geroscience-panel.json", {"return_gene_embeddings": "yes"}),
            ("tahoe-x1", "tahoe-x1-geroscience-panel.json", {"compounds": []}),
            ("luna", "luna-periodontal-niche-3d.json", {"dimensions": 4}),
            ("luna", "luna-periodontal-niche-3d.json", {"dimensions": True}),
            ("luna", "luna-periodontal-niche-3d.json", {"diffusion_steps": 5}),
            ("luna", "luna-periodontal-niche-3d.json", {"tissue_compartments": []}),
            ("c2s-scale", "c2s-scale-senescence-sentence.json", {"top_k_genes": 10}),
            ("c2s-scale", "c2s-scale-senescence-sentence.json", {"task": "shell_exec"}),
            ("c2s-scale", "c2s-scale-senescence-sentence.json", {"cell_sentence": ["CDKN1A"]}),
            ("omtx", "omtx-mtor-lula-screen.json", {"hub_model": "unknown-model"}),
            ("omtx", "omtx-mtor-lula-screen.json", {"protein_sequence": "A"}),
            ("omtx", "omtx-mtor-lula-screen.json", {"poll_timeout_seconds": 601}),
            ("omtx", "omtx-mtor-lula-screen.json", {"candidate_ligands": []}),
            ("bionemo-nim", "bionemo-nim-preflight.json", {"nim_model": "evil/model"}),
            ("bionemo-nim", "bionemo-nim-preflight.json", {"negative_control_panel": []}),
            ("bionemo-nim", "bionemo-nim-preflight.json", {"unexpected": 1}),
        ]
        for adapter_id, filename, mutation in cases:
            base = json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))
            base.update(mutation)
            with self.subTest(adapter=adapter_id, mutation=mutation), self.assertRaises(ValueError):
                rvc.validate_request(adapter_id, base)


class VirtualCellTransportAndSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        self.data_root = self.tmp / "data"

    def _load(self, filename: str) -> dict:
        return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))

    def test_all_eight_adapters_succeed_with_mocked_transports_and_epistemic_receipts(self) -> None:
        cases = [
            (
                "arc-state-st",
                "arc-state-st-dental-pdl.json",
                "local_gpu",
                {"ARC_STATE_ENDPOINT_URL": "http://127.0.0.1:8101/tx"},
                None,
                {"request_id": "arc-state-st-dental-pdl-v1", "model": "arc-state-st", "transitions": {"PDL_conditioned_medium_A": {"POSTN": 0.41}}},
            ),
            (
                "arc-state-se",
                "arc-state-se-gingival-batch.json",
                "nvidia_nim",
                {"ARC_STATE_ENDPOINT_URL": "https://nim.example.org/state/emb", "NVIDIA_API_KEY": "nvapi-mock-se-001"},
                "Bearer nvapi-mock-se-001",
                {"request_id": "arc-state-se-gingival-batch-v1", "model": "arc-state-se", "embeddings": [{"donor": "D1", "dim": 1024}]},
            ),
            (
                "arc-stack",
                "arc-stack-ameloblast-niche.json",
                "local_gpu",
                {"ARC_STACK_ENDPOINT_URL": "http://localhost:8102/stack"},
                None,
                {"request_id": "arc-stack-ameloblast-niche-v1", "model": "arc-stack", "in_context_outputs": {"DLX3": -2.1, "SP6": -1.4}},
            ),
            (
                "tahoe-x1",
                "tahoe-x1-geroscience-panel.json",
                "nvidia_nim",
                {"TAHOE_X1_ENDPOINT_URL": "https://nim.example.org/tahoe-x1", "NVIDIA_API_KEY": "nvapi-mock-tx1-002"},
                "Bearer nvapi-mock-tx1-002",
                {"request_id": "tahoe-x1-geroscience-panel-v1", "model": "tahoe-x1", "compound_embeddings": {"Rapamycin": [0.1, 0.2]}},
            ),
            (
                "luna",
                "luna-periodontal-niche-3d.json",
                "local_gpu",
                {"LUNA_ENDPOINT_URL": "http://[::1]:8103/luna"},
                None,
                {"request_id": "luna-periodontal-niche-3d-v1", "model": "luna-epfl", "reconstructed_coordinates": [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]},
            ),
            (
                "c2s-scale",
                "c2s-scale-senescence-sentence.json",
                "local_gpu",
                {"C2S_SCALE_ENDPOINT_URL": "http://127.0.0.1:8104/c2s"},
                None,
                {"request_id": "c2s-scale-senescence-sentence-v1", "model": "c2s-scale", "generated_text": "Inflammatory gingival fibroblast profile; arrest unestablished."},
            ),
            (
                "omtx",
                "omtx-mtor-lula-screen.json",
                "omtx",
                {"OMTX_ENDPOINT_URL": "https://api.omtx.example", "OMTX_API_KEY": "omtx-mock-key-003"},
                "Bearer omtx-mock-key-003",
                {"request_id": "omtx-mtor-lula-screen-v1", "model": "omtx-hosted-bio", "hub_model": "lula-2", "status": "completed", "scores": {"rapamycin_reference": 0.91, "aspirin_negative_control": 0.04}},
            ),
            (
                "bionemo-nim",
                "bionemo-nim-preflight.json",
                "nvidia_nim",
                {"BIONEMO_NIM_ENDPOINT_URL": "https://health.api.nvidia.example/v1/bionemo", "NVIDIA_API_KEY": "nvapi-mock-nim-004"},
                "Bearer nvapi-mock-nim-004",
                {"request_id": "bionemo-nim-preflight-v1", "model": "nvidia-bionemo-nim", "nim_model": "openfold/openfold3", "status": "ready", "outputs": {"preflight_ok": True}},
            ),
        ]

        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            for adapter_id, filename, provider, env_vars, expected_auth, resp_obj in cases:
                with self.subTest(adapter=adapter_id, provider=provider):
                    raw_resp = json.dumps(resp_obj, sort_keys=True).encode("utf-8")
                    opener = _SequenceOpener([_FakeHTTPResponse(raw_resp, status=200)])
                    out_dir = self.data_root / "virtual_cells" / adapter_id / f"run-{provider}"
                    req_obj = self._load(filename)
                    summary = rvc.predict(
                        adapter_id,
                        req_obj,
                        out_dir,
                        provider=provider,
                        environ=env_vars,
                        opener_factory=lambda o=opener: o,
                        poll_interval=0.0,
                    )
                    self.assertEqual(summary["status"], "complete")
                    self.assertEqual(summary["adapter_id"], adapter_id)
                    self.assertEqual(summary["evidence_tier"], "in_silico_or_synthetic_only")
                    self.assertFalse(summary["confirmatory_claim_allowed"])
                    self.assertFalse(summary["clinical_or_cosmetic_intervention_authorized"])
                    self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")

                    req_sent, _to = opener.requests[0]
                    self.assertEqual(req_sent.get_header("Authorization"), expected_auth)
                    if adapter_id == "omtx":
                        self.assertEqual(
                            req_sent.full_url, "https://api.omtx.example/v2/hub/lula-2/start"
                        )

                    manifest_text = (out_dir / "manifest.json").read_text(encoding="utf-8")
                    receipt_text = Path(summary["provenance"]).read_text(encoding="utf-8")
                    manifest = json.loads(manifest_text)
                    receipt = json.loads(receipt_text)
                    self.assertEqual(manifest["evidence_tier"], "in_silico_or_synthetic_only")
                    self.assertFalse(manifest["confirmatory_claim_allowed"])
                    self.assertEqual(receipt["payload"]["evidence_tier"], "in_silico_or_synthetic_only")
                    self.assertFalse(receipt["payload"]["confirmatory_claim_allowed"])
                    self.assertFalse(receipt["payload"]["clinical_or_cosmetic_intervention_authorized"])
                    self.assertEqual(receipt["payload"]["scientific_review"], "not_established_by_this_tool")
                    vc_common.check_no_host_paths_recursive(manifest, "manifest")
                    vc_common.check_no_host_paths_recursive(receipt, "receipt")
                    for secret in env_vars.values():
                        if secret.startswith(("nvapi-", "omtx-")):
                            self.assertNotIn(secret, manifest_text)
                            self.assertNotIn(secret, receipt_text)

                    # No leftover staging directories
                    leftovers = list((self.data_root / "virtual_cells" / adapter_id).glob(".*staging-*"))
                    self.assertEqual(leftovers, [])

    def test_omtx_async_start_and_bounded_poll_completion_and_timeout(self) -> None:
        req_obj = self._load("omtx-mtor-lula-screen.json")
        env = {
            "OMTX_ENDPOINT_URL": "https://api.omtx.example",
            "OMTX_API_KEY": "omtx-async-secret-999",
        }
        start_blob = json.dumps({"job_id": "job_lula2_001", "status": "queued"}).encode("utf-8")
        running_blob = json.dumps({"job_id": "job_lula2_001", "status": "running"}).encode("utf-8")
        done_blob = json.dumps({
            "job_id": "job_lula2_001",
            "request_id": req_obj["request_id"],
            "model": "omtx-hosted-bio",
            "hub_model": "lula-2",
            "status": "completed",
            "scores": {
                "rapamycin_reference": 0.94,
                "chembl575929_negative_fp_placeholder": 0.12,
                "aspirin_negative_control": 0.03,
            },
        }).encode("utf-8")

        sleeps: list[float] = []
        opener = _SequenceOpener([
            _FakeHTTPResponse(start_blob, status=202),
            _FakeHTTPResponse(running_blob, status=200),
            _FakeHTTPResponse(done_blob, status=200),
        ])
        out_ok = self.data_root / "virtual_cells" / "omtx" / "run-async-ok"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            summary = rvc.predict(
                "omtx",
                req_obj,
                out_ok,
                provider="omtx",
                environ=env,
                max_polls=5,
                poll_interval=0.1,
                sleep_fn=sleeps.append,
                opener_factory=lambda: opener,
            )
        self.assertEqual(summary["status"], "complete")
        self.assertEqual(summary["response_summary"]["polls_completed"], 2)
        self.assertEqual(summary["response_summary"]["scored_count"], 3)
        self.assertEqual(len(sleeps), 2)
        self.assertEqual(opener.requests[0][0].full_url, "https://api.omtx.example/v2/hub/lula-2/start")
        self.assertEqual(opener.requests[1][0].full_url, "https://api.omtx.example/v2/hub/lula-2/status/job_lula2_001")
        self.assertEqual(opener.requests[2][0].get_method(), "GET")

        # Timeout / poll exhaustion sets submission_unknown=True and writes status.json
        opener_timeout = _SequenceOpener([
            _FakeHTTPResponse(start_blob, status=202),
            _FakeHTTPResponse(running_blob, status=200),
            _FakeHTTPResponse(running_blob, status=200),
        ])
        out_to = self.data_root / "virtual_cells" / "omtx" / "run-async-timeout"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as caught:
                rvc.predict(
                    "omtx",
                    req_obj,
                    out_to,
                    provider="omtx",
                    environ=env,
                    max_polls=2,
                    poll_interval=0.0,
                    opener_factory=lambda: opener_timeout,
                )
        self.assertTrue(caught.exception.submission_unknown)
        status_doc = json.loads((out_to / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(status_doc["status"], "unknown")
        self.assertTrue(status_doc["submission_unknown"])
        self.assertNotIn("omtx-async-secret-999", json.dumps(status_doc))

        # Malicious traversal job_id is rejected before polling
        bad_job = json.dumps({"job_id": "../../evil", "status": "queued"}).encode("utf-8")
        opener_bad = _SequenceOpener([_FakeHTTPResponse(bad_job, status=202)])
        out_bad = self.data_root / "virtual_cells" / "omtx" / "run-bad-jobid"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaisesRegex(vc_common.VirtualCellError, "valid job_id"):
                rvc.predict(
                    "omtx",
                    req_obj,
                    out_bad,
                    provider="omtx",
                    environ=env,
                    opener_factory=lambda: opener_bad,
                )
        self.assertEqual(len(opener_bad.requests), 1)

    def test_https_only_for_omtx_and_bionemo_and_dotenv_never_opened(self) -> None:
        omtx_req = self._load("omtx-mtor-lula-screen.json")
        nim_req = self._load("bionemo-nim-preflight.json")
        out_omtx = self.data_root / "virtual_cells" / "omtx" / "never-created"
        out_nim = self.data_root / "virtual_cells" / "bionemo-nim" / "never-created"

        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=True), \
                patch.object(Path, "open", side_effect=AssertionError("must never open .env")), \
                patch.object(Path, "read_text", side_effect=AssertionError("must never read .env")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("must never read .env")), \
                patch.object(vc_common, "build_opener", side_effect=AssertionError("no network")):
            # Reject loopback HTTP on HTTPS-only OMTX & BioNeMo NIM
            with self.assertRaisesRegex(ValueError, "https://"):
                rvc.predict(
                    "omtx",
                    omtx_req,
                    out_omtx,
                    environ={"OMTX_ENDPOINT_URL": "http://127.0.0.1:9000", "OMTX_API_KEY": "k"},
                )
            with self.assertRaisesRegex(ValueError, "https://"):
                rvc.predict(
                    "bionemo-nim",
                    nim_req,
                    out_nim,
                    environ={"BIONEMO_NIM_ENDPOINT_URL": "http://localhost:9000", "NVIDIA_API_KEY": "k"},
                )
            # Fail closed on missing env vars
            with self.assertRaisesRegex(ValueError, "OMTX_ENDPOINT_URL"):
                rvc.predict("omtx", omtx_req, out_omtx, environ={})
            with self.assertRaisesRegex(ValueError, "OMTX_API_KEY"):
                rvc.predict(
                    "omtx",
                    omtx_req,
                    out_omtx,
                    environ={"OMTX_ENDPOINT_URL": "https://api.omtx.example"},
                )
            with self.assertRaisesRegex(ValueError, "NVIDIA_API_KEY"):
                rvc.predict(
                    "bionemo-nim",
                    nim_req,
                    out_nim,
                    environ={"BIONEMO_NIM_ENDPOINT_URL": "https://nim.example.org"},
                )
            # Presence-only readiness never opens .env
            status = rvc.env_readiness_report({"OMTX_API_KEY": "secret-never-echo-123"})
            self.assertTrue(status["env_vars"]["OMTX_API_KEY"]["configured"])
            self.assertTrue(status["env_vars"]["OMTX_API_KEY"]["configured_not_verified"])
            self.assertNotIn("secret-never-echo-123", json.dumps(status))

        self.assertFalse(out_omtx.exists())
        self.assertFalse(out_nim.exists())
        self.assertFalse((self.data_root / "provenance").exists())

    def test_secret_redaction_credential_echo_and_error_hygiene(self) -> None:
        req = self._load("bionemo-nim-preflight.json")
        secret = "nim-test-token-redaction-555"
        env = {
            "BIONEMO_NIM_ENDPOINT_URL": "https://nim.example.org/v1",
            "NVIDIA_API_KEY": secret,
        }

        # 401 HTTPError redacts secret and marks failed (not submission_unknown)
        err401 = HTTPError(
            "https://nim.example.org/v1",
            401,
            f"Unauthorized {secret}",
            {},
            io.BytesIO(f"body {secret}".encode("utf-8")),
        )
        out_401 = self.data_root / "virtual_cells" / "bionemo-nim" / "run-401"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as c401:
                rvc.predict(
                    "bionemo-nim",
                    req,
                    out_401,
                    environ=env,
                    opener_factory=lambda: _SequenceOpener([err401]),
                )
        self.assertEqual(c401.exception.http_status, 401)
        self.assertFalse(c401.exception.submission_unknown)
        self.assertNotIn(secret, str(c401.exception))
        self.assertNotIn(secret, (out_401 / "status.json").read_text(encoding="utf-8"))

        # 503 and URLError mark submission_unknown=True
        err503 = HTTPError("https://nim.example.org/v1", 503, "Busy", {}, io.BytesIO(b""))
        out_503 = self.data_root / "virtual_cells" / "bionemo-nim" / "run-503"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as c503:
                rvc.predict(
                    "bionemo-nim",
                    req,
                    out_503,
                    environ=env,
                    opener_factory=lambda: _SequenceOpener([err503]),
                )
        self.assertTrue(c503.exception.submission_unknown)
        self.assertEqual(json.loads((out_503 / "status.json").read_text())["status"], "unknown")

        out_net = self.data_root / "virtual_cells" / "bionemo-nim" / "run-net"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as cnet:
                rvc.predict(
                    "bionemo-nim",
                    req,
                    out_net,
                    environ=env,
                    opener_factory=lambda: _SequenceOpener([URLError("offline")]),
                )
        self.assertTrue(cnet.exception.submission_unknown)

        # Credential-echo response rejected without writing response.json
        echo_blob = json.dumps({
            "request_id": req["request_id"],
            "model": "nvidia-bionemo-nim",
            "status": "ready",
            "echo": secret,
        }).encode("utf-8")
        out_echo = self.data_root / "virtual_cells" / "bionemo-nim" / "run-echo"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaisesRegex(vc_common.VirtualCellError, "credential material"):
                rvc.predict(
                    "bionemo-nim",
                    req,
                    out_echo,
                    environ=env,
                    opener_factory=lambda: _SequenceOpener([_FakeHTTPResponse(echo_blob, 200)]),
                )
        self.assertFalse((out_echo / "response.json").exists())
        self.assertNotIn(secret, (out_echo / "status.json").read_text(encoding="utf-8"))

    def test_symlink_and_confinement_rejection(self) -> None:
        req = self._load("luna-periodontal-niche-3d.json")
        env = {"LUNA_ENDPOINT_URL": "http://127.0.0.1:8103/luna"}
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            # Outside directory rejected
            with self.assertRaisesRegex(ValueError, "data/virtual_cells/luna"):
                rvc.predict("luna", req, self.tmp / "escape", environ=env)

            # Wrong adapter subtree rejected
            with self.assertRaisesRegex(ValueError, "data/virtual_cells/luna"):
                rvc.predict(
                    "luna",
                    req,
                    self.data_root / "virtual_cells" / "omtx" / "wrong-adapter",
                    environ=env,
                )

            # Existing directory rejected
            existing = self.data_root / "virtual_cells" / "luna" / "exists"
            existing.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "must not already exist"):
                rvc.predict("luna", req, existing, environ=env)

            # Symlink target rejected
            sym_target = self.tmp / "sym-real"
            sym_target.mkdir()
            sym_out = self.data_root / "virtual_cells" / "luna" / "symlink-run"
            try:
                sym_out.symlink_to(sym_target, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlink creation unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "non-symlink"):
                rvc.predict("luna", req, sym_out, environ=env)

            # Intermediate symlink parent rejected BEFORE .resolve() and BEFORE mkdir
            parent_link = self.data_root / "virtual_cells" / "luna" / "parent-link"
            parent_link.symlink_to(sym_target, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                rvc.predict("luna", req, parent_link / "nested" / "run-1", environ=env)
            self.assertFalse((sym_target / "nested").exists())

            # Symlinked virtual_cells root rejected
            vc_link_data = self.tmp / "vc-link-data"
            vc_link_data.mkdir()
            (vc_link_data / "virtual_cells").symlink_to(sym_target, target_is_directory=True)
            with patch.dict(os.environ, {"REGEN_DATA": str(vc_link_data)}, clear=False):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    rvc.predict(
                        "luna",
                        req,
                        vc_link_data / "virtual_cells" / "luna" / "run-1",
                        environ=env,
                    )

    def test_send_json_refuses_302_redirect_without_forwarding_bearer(self) -> None:
        probe_header = "vc-redirect-check-111"
        received = {"origin": 0, "origin_has_bearer": False, "destination": 0}

        class DestHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                received["destination"] += 1
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        destination = ThreadingHTTPServer(("127.0.0.1", 0), DestHandler)

        class OriginHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                received["origin"] += 1
                received["origin_has_bearer"] = self.headers.get("Authorization") == f"Bearer {probe_header}"
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{destination.server_port}/capture")
                self.end_headers()

            def log_message(self, *_args):
                pass

        origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
        threads = [
            threading.Thread(target=srv.serve_forever, daemon=True)
            for srv in (origin, destination)
        ]
        for t in threads:
            t.start()
        try:
            with self.assertRaises(vc_common.VirtualCellError) as caught:
                vc_common._send_json(
                    f"http://127.0.0.1:{origin.server_port}/predict",
                    method="POST",
                    encoded=b"{}",
                    api_key=probe_header,
                    key_env="TEST_KEY",
                    timeout=5,
                    allow_loopback_http=True,
                )
            self.assertEqual(caught.exception.http_status, 302)
            self.assertFalse(caught.exception.submission_unknown)
            self.assertEqual(received, {"origin": 1, "origin_has_bearer": True, "destination": 0})
        finally:
            for srv in (origin, destination):
                srv.shutdown()
                srv.server_close()
            for t in threads:
                t.join(timeout=2)

    def test_omtx_hardening_urls_null_status_retries_deadline_and_job_id_persistence(self) -> None:
        req_obj = self._load("omtx-mtor-lula-screen.json")
        env = {
            "OMTX_ENDPOINT_URL": "https://api.omtx.example",
            "OMTX_API_KEY": "omtx-hardening-secret-321",
        }
        # Query string, fragment, and conflicting /v2/hub/<other_model> rejected
        for bad_ep in (
            "https://api.omtx.example/v2/hub/lula-2?token=abc",
            "https://api.omtx.example/v2/hub/boltz2",
            "https://api.omtx.example/v2/hub/lula-2/start?x=1",
        ):
            with self.subTest(bad_ep=bad_ep):
                with self.assertRaises(ValueError):
                    rvc._resolve_omtx_urls(bad_ep, "lula-2")

        self.assertEqual(
            rvc._resolve_omtx_urls("https://api.omtx.example/v2/hub/lula-2/", "lula-2"),
            (
                "https://api.omtx.example/v2/hub/lula-2/start",
                "https://api.omtx.example/v2/hub/lula-2",
            ),
        )

        # status: null with valid payload succeeds on poll and persists remote_job_id + polls_completed
        start_blob = json.dumps({"job_id": "job_null_01", "status": "queued"}).encode("utf-8")
        null_done_blob = json.dumps({
            "job_id": "job_null_01",
            "request_id": req_obj["request_id"],
            "model": "omtx-hosted-bio",
            "hub_model": "lula-2",
            "status": None,
            "scores": {"rapamycin_reference": 0.9},
        }).encode("utf-8")
        opener_null = _SequenceOpener([
            _FakeHTTPResponse(start_blob, status=202),
            _FakeHTTPResponse(null_done_blob, status=200),
        ])
        out_null = self.data_root / "virtual_cells" / "omtx" / "run-null-status"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            summary = rvc.predict(
                "omtx",
                req_obj,
                out_null,
                provider="omtx",
                environ=env,
                poll_interval=0.0,
                opener_factory=lambda: opener_null,
            )
        self.assertEqual(summary["response_summary"]["remote_job_id"], "job_null_01")
        self.assertEqual(summary["response_summary"]["polls_completed"], 1)

        # Transient 503 and HTTPException on GET /status/{job_id} retry with capped backoff and succeed
        sleeps_retry: list[float] = []
        clock = [0.0]

        def fake_mono() -> float:
            return clock[0]

        def fake_sleep(sec: float) -> None:
            sleeps_retry.append(sec)
            clock[0] += sec

        err503 = HTTPError("https://api.omtx.example/v2/hub/lula-2/status/job_retry_01", 503, "Busy", {}, io.BytesIO(b""))
        opener_retry = _SequenceOpener([
            _FakeHTTPResponse(json.dumps({"job_id": "job_retry_01", "status": "queued"}).encode("utf-8"), 202),
            err503,
            http.client.RemoteDisconnected("transient"),
            _FakeHTTPResponse(
                json.dumps({
                    "job_id": "job_retry_01",
                    "request_id": req_obj["request_id"],
                    "model": "omtx-hosted-bio",
                    "hub_model": "lula-2",
                    "status": "completed",
                    "scores": {"rapamycin_reference": 0.92},
                }).encode("utf-8"),
                200,
            ),
        ])
        out_retry = self.data_root / "virtual_cells" / "omtx" / "run-retry-ok"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            summary_retry = rvc.predict(
                "omtx",
                req_obj,
                out_retry,
                provider="omtx",
                environ=env,
                max_polls=5,
                poll_interval=0.5,
                sleep_fn=fake_sleep,
                monotonic_fn=fake_mono,
                opener_factory=lambda: opener_retry,
            )
        self.assertEqual(summary_retry["status"], "complete")
        self.assertEqual(summary_retry["response_summary"]["polls_completed"], 3)
        self.assertEqual(summary_retry["response_summary"]["remote_job_id"], "job_retry_01")
        # Initial poll sleep (0.5), retry 0 backoff (1.0), retry 1 backoff (2.0)
        self.assertEqual(sleeps_retry, [0.5, 1.0, 2.0])

        # Deadline clamping: sleep_fn and poll timeout clamp to remaining time, and job_id mismatch fails safely
        short_req = copy.deepcopy(req_obj)
        short_req["poll_timeout_seconds"] = 3
        clock2 = [0.0]
        sleeps_clamp: list[float] = []

        def fake_mono2() -> float:
            return clock2[0]

        def fake_sleep2(sec: float) -> None:
            sleeps_clamp.append(sec)
            clock2[0] += sec

        opener_clamp = _SequenceOpener([
            _FakeHTTPResponse(json.dumps({"job_id": "job_clamp_01", "status": "queued"}).encode("utf-8"), 202),
            _FakeHTTPResponse(json.dumps({"job_id": "job_clamp_01", "status": "running"}).encode("utf-8"), 200),
        ])
        out_clamp = self.data_root / "virtual_cells" / "omtx" / "run-clamp-timeout"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as caught_clamp:
                rvc.predict(
                    "omtx",
                    short_req,
                    out_clamp,
                    provider="omtx",
                    environ=env,
                    max_polls=5,
                    poll_interval=2.0,
                    sleep_fn=fake_sleep2,
                    monotonic_fn=fake_mono2,
                    opener_factory=lambda: opener_clamp,
                )
        self.assertTrue(caught_clamp.exception.submission_unknown)
        self.assertEqual(caught_clamp.exception.remote_job_id, "job_clamp_01")
        self.assertEqual(caught_clamp.exception.polls_completed, 1)
        # First poll slept 2.0s (remaining 1.0s); second iteration clamped sleep to 1.0s and broke before polling
        self.assertEqual(sleeps_clamp, [2.0, 1.0])
        self.assertEqual(opener_clamp.requests[1][1], 1.0)
        status_clamp = json.loads((out_clamp / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(status_clamp["remote_job_id"], "job_clamp_01")
        self.assertEqual(status_clamp["polls_completed"], 1)
        prov_clamp = json.loads(
            next((self.data_root / "provenance").glob("*_vc-omtx-predict.json")).read_text(encoding="utf-8")
        )
        # Ensure at least one provenance receipt recorded remote_job_id
        all_omtx_receipts = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in (self.data_root / "provenance").glob("*_vc-omtx-predict.json")
        ]
        self.assertTrue(
            any(r["payload"].get("remote_job_id") == "job_clamp_01" for r in all_omtx_receipts)
        )

        # Job ID mismatch on poll raises VirtualCellError with submission_unknown=True & remote_job_id
        opener_mismatch = _SequenceOpener([
            _FakeHTTPResponse(json.dumps({"job_id": "job_expected_1", "status": "queued"}).encode("utf-8"), 202),
            _FakeHTTPResponse(json.dumps({"job_id": "job_other_2", "status": "completed", "scores": {"a": 1.0}}).encode("utf-8"), 200),
        ])
        out_mismatch = self.data_root / "virtual_cells" / "omtx" / "run-jobid-mismatch"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as caught_mm:
                rvc.predict(
                    "omtx",
                    req_obj,
                    out_mismatch,
                    provider="omtx",
                    environ=env,
                    poll_interval=0.0,
                    opener_factory=lambda: opener_mismatch,
                )
        self.assertTrue(caught_mm.exception.submission_unknown)
        self.assertEqual(caught_mm.exception.remote_job_id, "job_expected_1")
        self.assertEqual(caught_mm.exception.polls_completed, 1)

        # Sub-microsecond remaining jitter (0 < remaining < 1e-6) breaks cleanly without ValueError
        jitter_req = copy.deepcopy(req_obj)
        jitter_req["poll_timeout_seconds"] = 3
        jitter_times = iter([0.0, 3.0 - 1e-7])
        opener_jitter = _SequenceOpener([
            _FakeHTTPResponse(json.dumps({"job_id": "job_jitter_01", "status": "queued"}).encode("utf-8"), 202),
        ])
        out_jitter = self.data_root / "virtual_cells" / "omtx" / "run-submicro-jitter"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(vc_common.VirtualCellError) as caught_jitter:
                rvc.predict(
                    "omtx",
                    jitter_req,
                    out_jitter,
                    provider="omtx",
                    environ=env,
                    max_polls=5,
                    poll_interval=0.0,
                    monotonic_fn=lambda: next(jitter_times),
                    opener_factory=lambda: opener_jitter,
                )
        self.assertTrue(caught_jitter.exception.submission_unknown)
        self.assertEqual(caught_jitter.exception.remote_job_id, "job_jitter_01")
        self.assertEqual(caught_jitter.exception.polls_completed, 0)
        self.assertEqual(len(opener_jitter.requests), 1)
        status_jitter = json.loads((out_jitter / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(status_jitter["remote_job_id"], "job_jitter_01")
        self.assertEqual(status_jitter["polls_completed"], 0)
        jitter_receipts = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in (self.data_root / "provenance").glob("*_vc-omtx-predict.json")
        ]
        self.assertTrue(
            any(r["payload"].get("remote_job_id") == "job_jitter_01" for r in jitter_receipts)
        )

    def test_arc_state_se_host_path_checkpoint_persists_status_cleanly(self) -> None:
        req = self._load("arc-state-se-gingival-batch.json")
        bad_resp = {
            "request_id": req["request_id"],
            "model": "arc-state-se",
            "embeddings": [{"donor": "D1", "dim": 1024}],
            "checkpoint": "/" + "home/server/checkpoints/se-600m.pt",
        }
        raw = json.dumps(bad_resp).encode("utf-8")
        out_dir = self.data_root / "virtual_cells" / "arc-state-se" / "run-bad-ckpt"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaisesRegex(vc_common.VirtualCellError, "forbidden host path"):
                rvc.predict(
                    "arc-state-se",
                    req,
                    out_dir,
                    provider="local_gpu",
                    environ={"ARC_STATE_ENDPOINT_URL": "http://127.0.0.1:8101/se"},
                    opener_factory=lambda: _SequenceOpener([_FakeHTTPResponse(raw, 200)]),
                )
        self.assertTrue((out_dir / "status.json").is_file())
        status_doc = json.loads((out_dir / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(status_doc["status"], "failed")
        self.assertFalse(list((self.data_root / "virtual_cells" / "arc-state-se").glob(".*staging-*")))

    def test_list_adapters_and_cellgemma_predict_unified_contract(self) -> None:
        adapters = {row["adapter_id"]: row for row in rvc.list_adapters()}
        self.assertEqual(adapters["cellgemma"]["model_id"], "cellgemma-e4b")
        self.assertEqual(adapters["cellgemma"]["upstream_id"], "google/cellgemma-e4b")
        self.assertEqual(
            adapters["bionemo-nim"]["foundation_model_ids"],
            ["nvidia-openfold3", "nvidia-boltz2"],
        )

        cg_req = self._load("cellgemma-dental-ipspdl-screen.json")
        cg_resp = {
            "request_id": cg_req["request_id"],
            "model": "google/cellgemma-e4b",
            "decoder_dataset": cg_req["decoder_dataset"],
            "predictions": {"POSTN": 0.4},
        }
        raw = json.dumps(cg_resp).encode("utf-8")
        out_cg = self.data_root / "virtual_cells" / "cellgemma" / "run-unified"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            summary = rvc.predict(
                "cellgemma",
                cg_req,
                out_cg,
                provider="local_sglang",
                environ={"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"},
                opener_factory=lambda: _SequenceOpener([_FakeHTTPResponse(raw, 200)]),
            )
        self.assertEqual(summary["adapter_id"], "cellgemma")
        self.assertEqual(summary["evidence_tier"], "in_silico_or_synthetic_only")
        self.assertFalse(summary["confirmatory_claim_allowed"])
        self.assertFalse(summary["clinical_or_cosmetic_intervention_authorized"])
        self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")


class VirtualCellCliDeskMcpAndPreservationTests(unittest.TestCase):
    def test_regen_cli_vc_and_omtx_commands_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(regen, "DATA", root / "data"), \
                    patch.object(regen, "CACHE", root / "cache"), \
                    patch.object(regen, "PROV", root / "data" / "provenance"), \
                    patch.dict(os.environ, {"REGEN_DATA": str(root / "data"), "OMTX_API_KEY": "omtx-cli-secret-42"}, clear=False):
                out_list = io.StringIO()
                with redirect_stdout(out_list):
                    regen.main(["vc", "list", "--json"])
                listed = json.loads(out_list.getvalue())
                self.assertEqual(listed["count"], 9)
                self.assertEqual(
                    [a["adapter_id"] for a in listed["adapters"]],
                    [
                        "cellgemma",
                        "arc-state-st",
                        "arc-state-se",
                        "arc-stack",
                        "tahoe-x1",
                        "luna",
                        "c2s-scale",
                        "omtx",
                        "bionemo-nim",
                    ],
                )

                out_status = io.StringIO()
                with redirect_stdout(out_status):
                    regen.main(["vc", "status", "--json"])
                status_raw = out_status.getvalue()
                self.assertNotIn("omtx-cli-secret-42", status_raw)
                status = json.loads(status_raw)
                self.assertTrue(status["configured_not_verified"])
                self.assertTrue(status["env_vars"]["OMTX_API_KEY"]["configured"])
                self.assertIn("fold-nvidia", status["adapters"])
                self.assertIn("boltz2", status["adapters"])
                self.assertIn("fold-japanfold", status["adapters"])
                self.assertIn("omtx", status["adapters"])

                out_omtx = io.StringIO()
                with redirect_stdout(out_omtx):
                    regen.main(["omtx", "validate", str(FIXTURES_DIR / "omtx-mtor-lula-screen.json")])
                omtx_val = json.loads(out_omtx.getvalue())
                self.assertEqual(omtx_val["status"], "valid")
                self.assertEqual(omtx_val["schema_version"], "omtx-screen-request/1")

                out_omtx_st = io.StringIO()
                with redirect_stdout(out_omtx_st):
                    regen.main(["omtx", "status", "--json"])
                self.assertNotIn("omtx-cli-secret-42", out_omtx_st.getvalue())
                # regen.main() creates empty standard dirs via ensure_dirs(), but writes zero provenance receipts
                self.assertEqual(list((root / "data" / "provenance").glob("*")), [])

            # Direct entrypoints never even create the provenance directory
            direct_data = root / "direct_data"
            with patch.dict(os.environ, {"REGEN_DATA": str(direct_data)}, clear=False):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(rvc.main_vc(["list"]), 0)
                    self.assertEqual(rvc.main_vc(["status"]), 0)
                    self.assertEqual(rvc.main_omtx(["status"]), 0)
                    self.assertEqual(
                        rvc.main_vc(["validate", "--adapter", "cellgemma", str(FIXTURES_DIR / "cellgemma-dental-ipspdl-screen.json")]),
                        0,
                    )
                self.assertFalse((direct_data / "provenance").exists())

    def test_desk_http_get_virtual_cell_adapters_read_only_and_redacts_secrets(self) -> None:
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

                fake_omtx = "omtx-desk-test-token-777"
                fake_nv = "nim-desk-test-token-888"
                with patch.dict(
                    os.environ,
                    {"OMTX_API_KEY": fake_omtx, "NVIDIA_API_KEY": fake_nv},
                    clear=False,
                ):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/api/virtual-cell-adapters")
                    resp = conn.getresponse()
                    raw = resp.read().decode("utf-8")
                    conn.close()
                    self.assertEqual(resp.status, 200)
                    self.assertNotIn(fake_omtx, raw)
                    self.assertNotIn(fake_nv, raw)
                    payload = json.loads(raw)
                    self.assertEqual(payload["schema_version"], "regen-virtual-cell-adapters/1")
                    self.assertTrue(payload["read_only"])
                    self.assertFalse(payload["remote_execution_via_desk_allowed"])
                    self.assertFalse(payload["remote_execution_via_mcp_allowed"])
                    self.assertTrue(payload["configured_not_verified"])
                    self.assertEqual(payload["adapter_count"], 12)
                    self.assertTrue(payload["env_readiness"]["OMTX_API_KEY"]["configured"])
                    self.assertTrue(payload["env_readiness"]["NVIDIA_API_KEY"]["configured"])

                    # Reject unexpected query parameters
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/api/virtual-cell-adapters?bogus=1")
                    bad_q = conn.getresponse()
                    bad_q.read()
                    conn.close()
                    self.assertEqual(bad_q.status, 400)

                    # Reject POST (no browser remote execution route)
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request(
                        "POST",
                        "/api/virtual-cell-adapters",
                        body=b"{}",
                        headers={"Content-Type": "application/json"},
                    )
                    bad_post = conn.getresponse()
                    bad_post.read()
                    conn.close()
                    self.assertIn(bad_post.status, (404, 405))

    def test_mcp_exposes_read_only_adapters_resource_and_zero_execution_tools(self) -> None:
        tool_names = {t["name"] for t in regen_mcp.TOOLS}
        for forbidden in (
            "regen_vc",
            "regen_omtx",
            "regen_cellgemma",
            "regen_bionemo_nim",
            "regen_arc_state",
            "regen_tahoe_x1",
            "regen_luna",
            "regen_c2s_scale",
        ):
            self.assertNotIn(forbidden, tool_names)

        resources = regen_mcp._list_resources()
        by_uri = {r["uri"]: r for r in resources}
        self.assertIn("regen://config/virtual-cell-adapters.json", by_uri)
        self.assertEqual(
            by_uri["regen://config/virtual-cell-adapters.json"]["mimeType"],
            "application/json",
        )

        with patch.object(regen_mcp, "CONFIG_DIR", REPO_ROOT / "config"):
            state = {"initialized": True}
            resp = regen_mcp.handle_message(
                {
                    "jsonrpc": "2.0",
                    "id": 107,
                    "method": "resources/read",
                    "params": {"uri": "regen://config/virtual-cell-adapters.json"},
                },
                state,
            )
            content = resp["result"]["contents"][0]
            self.assertEqual(content["mimeType"], "application/json")
            parsed = json.loads(content["text"])
            self.assertEqual(parsed["schema_version"], "regen-virtual-cell-adapters/1")
            self.assertEqual(len(parsed["adapters"]), 12)
            self.assertFalse(parsed["remote_execution_via_mcp_allowed"])

    def test_desk_app_js_preserves_progress_ordering_and_wires_adapters(self) -> None:
        app_js = (REPO_ROOT / "tools" / "desk" / "app.js").read_text(encoding="utf-8")
        idx_progress = app_js.index("function renderProgress()")
        idx_notice = app_js.index("function notice(")
        idx_models = app_js.index("function renderFoundationModels()")
        idx_adapters = app_js.index("/api/virtual-cell-adapters")
        self.assertLess(idx_progress, idx_notice)
        self.assertGreater(idx_models, idx_notice)
        self.assertGreater(idx_adapters, idx_notice)

    def test_foundation_models_adapter_registry_and_progress_catalog_valid(self) -> None:
        import research_progress as progress

        cat = fmodels.load_catalog(
            FOUNDATION_CATALOG_PATH,
            blueprints_path=REPO_ROOT / "config" / "research-blueprints.json",
        )
        self.assertEqual(cat["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertFalse(cat["confirmatory_claim_allowed"])

        registry = rvc.load_adapter_registry(
            ADAPTER_REGISTRY_PATH, catalog_path=FOUNDATION_CATALOG_PATH
        )
        self.assertEqual(registry["schema_version"], "regen-virtual-cell-adapters/1")
        self.assertEqual(len(registry["adapters"]), 12)

        rows = progress._document(REPO_ROOT)
        self.assertGreaterEqual(len(rows), 29)
        self.assertGreaterEqual(sum(len(row["artifacts"]) for row in rows), 52)


if __name__ == "__main__":
    unittest.main()
