"""Offline security, schema, and mocked-transport tests for tools/regen_cellgemma.py."""
from __future__ import annotations

from contextlib import redirect_stdout
import copy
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
from urllib.error import HTTPError

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import regen_cellgemma as cg  # noqa: E402

EXAMPLE_REQUEST_PATH = REPO_ROOT / "examples" / "cellgemma-senescence-gingival-screen.json"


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


class _RecordingOpener:
    def __init__(self, response: _FakeHTTPResponse | Exception) -> None:
        self.response = response
        self.requests: list[object] = []

    def open(self, req, timeout=None):
        self.requests.append((req, timeout))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class CellGemmaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = Path(self.temp.name)
        self.data_root = self.tmp / "data"
        self.example = json.loads(EXAMPLE_REQUEST_PATH.read_text(encoding="utf-8"))

    def test_example_validates_offline_with_zero_provenance_or_network(self) -> None:
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False), \
                patch.object(cg, "build_opener", side_effect=AssertionError("no network allowed")):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cg.main(["validate", str(EXAMPLE_REQUEST_PATH)])
        self.assertEqual(rc, 0)
        summary = json.loads(out.getvalue())
        self.assertEqual(summary["status"], "valid")
        self.assertEqual(summary["model"], "google/cellgemma-e4b")
        self.assertEqual(summary["evidence_tier"], "in_silico_or_synthetic_only")
        self.assertFalse(summary["confirmatory_claim_allowed"])
        self.assertEqual(summary["gene_count"], 17)
        self.assertEqual(len(summary["canonical_sha256"]), 64)
        self.assertFalse((self.data_root / "provenance").exists())

        # Also test dispatch through regen.py
        with patch.object(regen, "DATA", self.data_root), \
                patch.object(regen, "CACHE", self.tmp / "cache"), \
                patch.object(regen, "PROV", self.data_root / "provenance"):
            out2 = io.StringIO()
            with redirect_stdout(out2):
                regen.main(["cellgemma", "validate", str(EXAMPLE_REQUEST_PATH)])
        self.assertEqual(json.loads(out2.getvalue())["canonical_sha256"], summary["canonical_sha256"])

    def test_validate_request_rejects_malformed_inputs(self) -> None:
        bad_cases = [
            {"schema_version": "cellgemma-perturbation-request/999"},
            {"model": "google/gemma-2-9b"},
            {"perturbation_type": "arbitrary_code"},
            {"genes": []},
            {"genes": ["cdkn1a"]},
            {"genes": ["CDKN1A", "CDKN1A"]},
            {"genes": ["12345"]},
            {"negative_control_panel": []},
            {"cell_context": {"species": "Homo sapiens"}},
            {"unexpected_field": True},
            {"notes": "contains /" + "workspace/path"},
            {"notes": "contains /" + "home/alice/file.h5ad"},
            {"notes": "contains /" + "Users/bob/Desktop/file.h5ad"},
            {"notes": "contains C:\\Users\\bob\\data.h5ad"},
        ]
        for mutation in bad_cases:
            bad = copy.deepcopy(self.example)
            bad.update(mutation)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                cg.validate_request(bad)

        nested = b"[" * 70 + b"1" + b"]" * 70
        with self.assertRaisesRegex(ValueError, "nesting depth"):
            cg._decode_json(nested)

    def test_endpoint_url_enforces_https_except_local_sglang_loopback(self) -> None:
        self.assertEqual(
            cg.validate_endpoint_url("http://127.0.0.1:30000/v1/predict", "local_sglang"),
            "http://127.0.0.1:30000/v1/predict",
        )
        self.assertEqual(
            cg.validate_endpoint_url("http://localhost:30000/v1/predict", "local_sglang"),
            "http://localhost:30000/v1/predict",
        )
        self.assertEqual(
            cg.validate_endpoint_url("https://nim.example.org/cellgemma", "nvidia_nim"),
            "https://nim.example.org/cellgemma",
        )
        for url, provider in (
            ("http://remote.example.org/predict", "local_sglang"),
            ("http://127.0.0.1:30000/predict", "nvidia_nim"),
            ("http://localhost:30000/predict", "omtx"),
            ("http://api.omtx.ai/v1/cellgemma", "omtx"),
            ("https://user:pass@api.omtx.ai/v1/cellgemma", "omtx"),
            ("ftp://api.omtx.ai/v1/cellgemma", "omtx"),
            ("", "local_sglang"),
        ):
            with self.subTest(url=url, provider=provider), self.assertRaises(ValueError):
                cg.validate_endpoint_url(url, provider)

    def test_predict_fails_closed_when_env_missing_and_never_reads_dotenv(self) -> None:
        out_dir = self.data_root / "virtual_cells" / "cellgemma" / "missing-env"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=True), \
                patch.object(Path, "open", side_effect=AssertionError("must never open .env")), \
                patch.object(cg, "build_opener", side_effect=AssertionError("must not call network")):
            with self.assertRaisesRegex(ValueError, "CELLGEMMA_ENDPOINT_URL"):
                cg.predict(self.example, out_dir, provider="local_sglang", environ={})
            with self.assertRaisesRegex(ValueError, "NVIDIA_API_KEY"):
                cg.predict(
                    self.example,
                    out_dir,
                    provider="nvidia_nim",
                    environ={"CELLGEMMA_ENDPOINT_URL": "https://nim.example.org/cellgemma"},
                )
            with self.assertRaisesRegex(ValueError, "OMTX_API_KEY"):
                cg.predict(
                    self.example,
                    out_dir,
                    provider="omtx",
                    environ={"CELLGEMMA_ENDPOINT_URL": "https://api.omtx.example/cellgemma"},
                )
        self.assertFalse(out_dir.exists())
        self.assertFalse((self.data_root / "provenance").exists())

    def test_predict_succeeds_for_local_sglang_nvidia_nim_and_omtx_with_mocked_opener(self) -> None:
        fake_response_obj = {
            "request_id": self.example["request_id"],
            "model": "google/cellgemma-e4b",
            "decoder_dataset": self.example["decoder_dataset"],
            "predictions": {"CDKN1A": 0.42, "IL6": -0.35, "CCL2": -0.18},
        }
        raw_resp = json.dumps(fake_response_obj, sort_keys=True).encode("utf-8")

        cases = (
            ("local_sglang", {"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"}, None),
            (
                "nvidia_nim",
                {
                    "CELLGEMMA_ENDPOINT_URL": "https://nim.example.org/v1/cellgemma",
                    "NVIDIA_API_KEY": "nvapi-mock-test-key-001",
                },
                "Bearer nvapi-mock-test-key-001",
            ),
            (
                "omtx",
                {
                    "CELLGEMMA_ENDPOINT_URL": "https://api.omtx.example/v1/cellgemma",
                    "OMTX_API_KEY": "omtx-mock-test-key-002",
                },
                "Bearer omtx-mock-test-key-002",
            ),
        )

        for provider, env_vars, expected_auth in cases:
            with self.subTest(provider=provider):
                opener = _RecordingOpener(_FakeHTTPResponse(raw_resp, status=200))
                out_dir = self.data_root / "virtual_cells" / "cellgemma" / f"run-{provider}"
                with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
                    summary = cg.predict(
                        self.example,
                        out_dir,
                        provider=provider,
                        environ=env_vars,
                        opener_factory=lambda o=opener: o,
                    )
                self.assertEqual(summary["status"], "complete")
                self.assertEqual(summary["provider"], provider)
                self.assertEqual(summary["prediction_count"], 3)
                self.assertEqual(summary["evidence_tier"], "in_silico_or_synthetic_only")
                self.assertFalse(summary["confirmatory_claim_allowed"])
                self.assertFalse(summary["clinical_or_cosmetic_intervention_authorized"])
                self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")

                req, _timeout = opener.requests[0]
                self.assertEqual(req.get_header("Authorization"), expected_auth)

                manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["evidence_tier"], "in_silico_or_synthetic_only")
                self.assertFalse(manifest["confirmatory_claim_allowed"])
                self.assertFalse(manifest["clinical_or_cosmetic_intervention_authorized"])
                self.assertEqual(manifest["scientific_review"], "not_established_by_this_tool")

                receipt = json.loads(Path(summary["provenance"]).read_text(encoding="utf-8"))
                self.assertEqual(receipt["action"], "cellgemma-predict")
                self.assertEqual(receipt["payload"]["evidence_tier"], "in_silico_or_synthetic_only")
                self.assertFalse(receipt["payload"]["confirmatory_claim_allowed"])
                for secret in ("nvapi-mock-test-key-001", "omtx-mock-test-key-002"):
                    self.assertNotIn(secret, json.dumps(manifest))
                    self.assertNotIn(secret, json.dumps(receipt))

    def test_http_error_and_redirect_refusal_redact_secrets_and_write_status(self) -> None:
        secret = "omtx-secret-must-never-leak-401"
        err = HTTPError(
            "https://api.omtx.example/v1/cellgemma",
            401,
            f"Unauthorized with {secret}",
            {},
            io.BytesIO(f"echoed {secret}".encode("utf-8")),
        )
        opener = _RecordingOpener(err)
        out_dir = self.data_root / "virtual_cells" / "cellgemma" / "run-401"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaises(cg.CellGemmaError) as caught:
                cg.predict(
                    self.example,
                    out_dir,
                    provider="omtx",
                    environ={
                        "CELLGEMMA_ENDPOINT_URL": "https://api.omtx.example/v1/cellgemma",
                        "OMTX_API_KEY": secret,
                    },
                    opener_factory=lambda: opener,
                )
        self.assertEqual(caught.exception.http_status, 401)
        self.assertNotIn(secret, str(caught.exception))
        status_doc = (out_dir / "status.json").read_text(encoding="utf-8")
        self.assertNotIn(secret, status_doc)
        parsed = json.loads(status_doc)
        self.assertEqual(parsed["status"], "failed")
        self.assertEqual(parsed["evidence_tier"], "in_silico_or_synthetic_only")

        # Verify _NoRedirect handler refuses redirects cleanly
        handler = cg._NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example"))

        # Verify response echoing credential is rejected
        leaked_resp = json.dumps({
            "request_id": self.example["request_id"],
            "model": "google/cellgemma-e4b",
            "predictions": {"CDKN1A": 0.1},
            "debug": secret,
        }).encode("utf-8")
        opener_leak = _RecordingOpener(_FakeHTTPResponse(leaked_resp, status=200))
        out_leak = self.data_root / "virtual_cells" / "cellgemma" / "run-leak"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaisesRegex(cg.CellGemmaError, "credential material"):
                cg.predict(
                    self.example,
                    out_leak,
                    provider="omtx",
                    environ={
                        "CELLGEMMA_ENDPOINT_URL": "https://api.omtx.example/v1/cellgemma",
                        "OMTX_API_KEY": secret,
                    },
                    opener_factory=lambda: opener_leak,
                )
        self.assertFalse((out_leak / "response.json").exists())

    def test_output_directory_confinement_rejects_escape_and_existing_dir(self) -> None:
        outside = self.tmp / "outside-dir"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            with self.assertRaisesRegex(ValueError, "data/virtual_cells/cellgemma"):
                cg.predict(
                    self.example,
                    outside,
                    provider="local_sglang",
                    environ={"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"},
                    opener_factory=lambda: _RecordingOpener(AssertionError("should fail before send")),
                )

            existing = self.data_root / "virtual_cells" / "cellgemma" / "already-exists"
            existing.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "must not already exist"):
                cg.predict(
                    self.example,
                    existing,
                    provider="local_sglang",
                    environ={"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"},
                    opener_factory=lambda: _RecordingOpener(AssertionError("should fail before send")),
                )

            sym_target = self.tmp / "sym-real"
            sym_target.mkdir()
            parent_link = self.data_root / "virtual_cells" / "cellgemma" / "parent-link"
            try:
                parent_link.symlink_to(sym_target, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlink creation unavailable: {exc}")
            with self.assertRaisesRegex(ValueError, "symlink"):
                cg.predict(
                    self.example,
                    parent_link / "nested" / "run-1",
                    provider="local_sglang",
                    environ={"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"},
                    opener_factory=lambda: _RecordingOpener(AssertionError("should fail before send")),
                )
            self.assertFalse((sym_target / "nested").exists())

    def test_nested_out_succeeds_and_send_refuses_302_redirect(self) -> None:
        fake_response_obj = {
            "request_id": self.example["request_id"],
            "model": "google/cellgemma-e4b",
            "decoder_dataset": self.example["decoder_dataset"],
            "predictions": {"CDKN1A": 0.42},
        }
        raw_resp = json.dumps(fake_response_obj, sort_keys=True).encode("utf-8")
        opener = _RecordingOpener(_FakeHTTPResponse(raw_resp, status=200))
        nested_out = self.data_root / "virtual_cells" / "cellgemma" / "cohort-a" / "run-nested"
        with patch.dict(os.environ, {"REGEN_DATA": str(self.data_root)}, clear=False):
            summary = cg.predict(
                self.example,
                nested_out,
                provider="local_sglang",
                environ={"CELLGEMMA_ENDPOINT_URL": "http://127.0.0.1:30000/predict"},
                opener_factory=lambda: opener,
            )
        self.assertEqual(summary["status"], "complete")
        self.assertFalse(summary["clinical_or_cosmetic_intervention_authorized"])
        self.assertEqual(summary["scientific_review"], "not_established_by_this_tool")
        self.assertTrue((nested_out / "manifest.json").is_file())
        self.assertFalse(list(nested_out.parent.glob(".cellgemma-staging-*")))

        # Loopback 302 redirect refusal for cg._send()
        probe_header = "cg-redirect-check-222"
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
            with self.assertRaises(cg.CellGemmaError) as caught:
                cg._send(
                    f"http://127.0.0.1:{origin.server_port}/predict",
                    b"{}",
                    probe_header,
                    5,
                    provider="local_sglang",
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


if __name__ == "__main__":
    unittest.main()
