from __future__ import annotations

import http.client
import io
import json
import struct
import sys
import tempfile
import threading
import unittest
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

import regen_japanfold as japanfold  # noqa: E402


JOB_ID = "13b37012d933375e5ccdd3ee025a2a3b"
SEQUENCE = "MQIFVKTLTGKTITLEVEPSDTIENVKAKIQDKEGIPPDQQRLIFAGKQLEDGRTLSDYNIQKESTLHLVLRLRGG"


def archive_bytes(*, filename: str = "target_1.cif") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("results.json", '[{"id":"target_1","status":"ok"}]')
        archive.writestr(filename, "data_target_1\n#\n")
    return buffer.getvalue()


class FakeClient:
    def __init__(self, archive: bytes | None = None) -> None:
        self.requests = []
        self.archive = archive if archive is not None else archive_bytes()
        self.status = "succeeded"

    def json(self, method, path, payload=None, idempotency_key=None):
        self.requests.append((method, path, payload, idempotency_key))
        if path == "/v1/models":
            return {"models": [{"id": "openfold3", "max_residues": 1664, "measured_wall": 1664}]}
        if path == "/v1/predictions":
            return {"id": JOB_ID, "model": "openfold3", "status": "queued", "links": {"archive_url": "https://secret.example"}}
        if path == f"/v1/jobs/{JOB_ID}":
            return {"id": JOB_ID, "model": "openfold3", "status": self.status,
                    "results_ready": self.status == "succeeded"}
        if path == f"/v1/jobs/{JOB_ID}/results":
            return {"job_id": JOB_ID, "ready": True,
                    "rows": [{"id": "target_1", "plddt": 0.7}],
                    "artifacts": [{"path": "target_1.cif", "type": "structure", "url": "https://signed.example/token"}],
                    "archive_url": "https://signed.example/archive"}
        raise AssertionError(path)

    def download_archive(self, job_id, dest):
        assert job_id == JOB_ID
        dest.write_bytes(self.archive)


class JapanFoldTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.run = self.root / "run"
        self.fasta = self.root / "one.fasta"
        self.fasta.write_text(f">public-1ubq\n{SEQUENCE}\n", encoding="utf-8")
        self.receipts = []
        receipt_patch = patch.object(japanfold.regen, "record", side_effect=self._record)
        receipt_patch.start()
        self.addCleanup(receipt_patch.stop)

    def _record(self, action, payload, files):
        self.receipts.append((action, payload, files))

    def test_submit_uses_live_limit_and_sanitizes_job(self) -> None:
        client = FakeClient()
        job = japanfold.submit_prediction(self.fasta, self.run, client=client)
        self.assertEqual(job["id"], JOB_ID)
        self.assertNotIn("links", job)
        method, path, payload, key = client.requests[-1]
        self.assertEqual((method, path), ("POST", "/v1/predictions"))
        self.assertEqual(payload["sequence"], SEQUENCE)
        self.assertEqual(payload["model"], "openfold3")
        self.assertTrue(payload["params"]["use_msa_server"])
        self.assertEqual(len(key), 32)
        plan = json.loads((self.run / "plan.json").read_text())
        self.assertEqual(plan["live_model_max_residues"], 1664)
        self.assertTrue(plan["external_msa_enabled"])
        self.assertEqual((self.run / "input.fasta").read_bytes(), self.fasta.read_bytes())
        self.assertEqual((self.run / "request.json").read_bytes(), japanfold._request_bytes(payload))
        self.assertEqual(plan["input_file_sha256"], japanfold._sha256(self.run / "input.fasta"))
        self.assertEqual(plan["request_sha256"], japanfold._sha256(self.run / "request.json"))
        self.assertNotIn(SEQUENCE, (self.run / "plan.json").read_text())
        self.assertNotIn("secret.example", (self.run / "job.json").read_text())
        self.assertNotIn(SEQUENCE, json.dumps(self.receipts, default=str))

    def test_complex_yaml_uses_input_and_rejects_ligands(self) -> None:
        complex_file = self.root / "complex.yaml"
        complex_file.write_text("sequences:\n  - protein: {id: A, sequence: ACDE}\n  - dna: {id: B, sequence: ACGT}\n")
        client = FakeClient()
        japanfold.submit_prediction(None, self.run, input_path=complex_file, use_msa_server=False, client=client)
        payload = client.requests[-1][2]
        self.assertIn("input", payload)
        self.assertNotIn("sequence", payload)
        self.assertFalse(payload["params"]["use_msa_server"])
        self.assertEqual(json.loads((self.run / "plan.json").read_text())["input_residues"], 8)
        self.assertEqual((self.run / "input.txt").read_bytes(), complex_file.read_bytes())
        self.assertEqual((self.run / "request.json").read_bytes(), japanfold._request_bytes(payload))

        ligand = self.root / "ligand.yaml"
        ligand.write_text("sequences:\n  - protein: {id: A, sequence: ACDE}\n  - ligand: {id: L, smiles: CCO}\n")
        with self.assertRaisesRegex(japanfold.JapanFoldError, "no ligands"):
            japanfold.submit_prediction(None, self.root / "ligand-run", input_path=ligand, client=FakeClient())

    def test_retry_reuses_idempotency_key_without_duplicate_submission(self) -> None:
        client = FakeClient()
        original_json = client.json
        attempts = 0

        def interrupt(method, path, payload=None, idempotency_key=None):
            nonlocal attempts
            if path == "/v1/predictions":
                attempts += 1
                if attempts == 1:
                    client.requests.append((method, path, payload, idempotency_key))
                    raise japanfold.JapanFoldError("temporary failure")
            return original_json(method, path, payload, idempotency_key)

        client.json = interrupt
        with self.assertRaises(japanfold.JapanFoldError):
            japanfold.submit_prediction(self.fasta, self.run, client=client)
        self.assertTrue((self.run / "plan.json").exists())
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        submissions = [item for item in client.requests if item[1] == "/v1/predictions"]
        self.assertEqual(len(submissions), 2)
        self.assertEqual(submissions[0][3], submissions[1][3])
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        self.assertEqual(len([item for item in client.requests if item[1] == "/v1/predictions"]), 2)

    def test_collect_hashes_outputs_without_signed_urls(self) -> None:
        client = FakeClient()
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        manifest = japanfold.collect_prediction(self.run, client=client)
        self.assertEqual(manifest["status"], "succeeded")
        self.assertEqual(manifest["files"][1]["path"], "outputs/target_1.cif")
        self.assertEqual(japanfold._sha256(self.run / "outputs" / "target_1.cif"), manifest["files"][1]["sha256"])
        self.assertNotIn("signed.example", (self.run / "manifest.json").read_text())
        self.assertNotIn(SEQUENCE, json.dumps(self.receipts, default=str))
        self.assertEqual(japanfold.collect_prediction(self.run, client=client), manifest)

    def test_completed_collect_validates_local_hashes_without_network(self) -> None:
        client = FakeClient()
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        manifest = japanfold.collect_prediction(self.run, client=client)
        client.requests.clear()
        self.assertEqual(japanfold.collect_prediction(self.run, client=client), manifest)
        self.assertEqual(client.requests, [])
        for filename in ("outputs/target_1.cif", "outputs.zip", "request.json", "input.fasta"):
            with self.subTest(filename=filename):
                path = self.run / filename
                original = path.read_bytes()
                path.write_bytes(original + b"corrupt")
                try:
                    with self.assertRaisesRegex(japanfold.JapanFoldError, "(hash|size) mismatch"):
                        japanfold.collect_prediction(self.run, client=client)
                    self.assertEqual(client.requests, [])
                finally:
                    path.write_bytes(original)

    def test_collect_finishes_valid_partial_legacy_run(self) -> None:
        client = FakeClient()
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        plan_path = self.run / "plan.json"
        plan = json.loads(plan_path.read_text())
        for key in ("live_model_caps", "live_model_msa_default", "input_file", "input_file_sha256",
                    "request_file", "request_sha256"):
            plan.pop(key, None)
        plan_path.write_text(json.dumps(plan))
        (self.run / "input.fasta").unlink()
        (self.run / "request.json").unlink()
        (self.run / "outputs.zip").write_bytes(client.archive)
        outputs = self.run / "outputs"
        outputs.mkdir()
        with zipfile.ZipFile(self.run / "outputs.zip") as archive:
            for name in archive.namelist():
                (outputs / name).write_bytes(archive.read(name))
        manifest = japanfold.collect_prediction(self.run, client=client)
        self.assertIsNone(manifest["request_sha256"])
        self.assertEqual(manifest["files"][1]["sha256"], japanfold._sha256(outputs / "target_1.cif"))
        self.assertTrue((self.run / "manifest.json").is_file())

    def test_collect_rejects_corrupt_partial_output(self) -> None:
        client = FakeClient()
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        (self.run / "outputs.zip").write_bytes(client.archive)
        outputs = self.run / "outputs"
        outputs.mkdir()
        (outputs / "results.json").write_bytes(b"bad")
        (outputs / "target_1.cif").write_bytes(b"data_target_1\n#\n")
        with self.assertRaisesRegex(japanfold.JapanFoldError, "does not match JapanFold archive"):
            japanfold.collect_prediction(self.run, client=client)
        self.assertFalse((self.run / "manifest.json").exists())

    def test_collect_rejects_traversal_without_writing_outputs(self) -> None:
        client = FakeClient(archive_bytes(filename="../escape.cif"))
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        with self.assertRaisesRegex(japanfold.JapanFoldError, "Unsafe archive path"):
            japanfold.collect_prediction(self.run, client=client)
        self.assertFalse((self.root / "escape.cif").exists())
        self.assertFalse((self.run / "outputs").exists())

    def test_cli_rejects_output_outside_ignored_structures(self) -> None:
        with patch.object(japanfold.regen, "DATA", self.root / "data"):
            self.assertEqual(japanfold.main(["submit", "--fasta", str(self.fasta),
                                             "--out", str(self.root / "tracked-run")]), 1)
        self.assertFalse((self.root / "tracked-run").exists())

    def test_client_refuses_302_redirect_without_forwarding_bearer_key(self) -> None:
        received = {"origin": 0, "origin_has_bearer": False, "destination": 0}

        class DestHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["destination"] += 1
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        destination = ThreadingHTTPServer(("127.0.0.1", 0), DestHandler)

        class OriginHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["origin"] += 1
                received["origin_has_bearer"] = self.headers.get("Authorization") == "Bearer test-jf-secret"
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{destination.server_port}/steal")
                self.end_headers()

            def log_message(self, *_args):
                pass

        origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in (origin, destination)]
        for t in threads:
            t.start()
        try:
            client = japanfold.JapanFoldClient(api_key="test-jf-secret")
            with patch.object(japanfold, "BASE_URL", f"http://127.0.0.1:{origin.server_port}"), \
                 self.assertRaisesRegex(japanfold.JapanFoldError, "HTTP 302"):
                client.json("GET", "/v1/models")
            self.assertEqual(received, {"origin": 1, "origin_has_bearer": True, "destination": 0})
        finally:
            for s in (origin, destination):
                s.shutdown()
                s.server_close()
            for t in threads:
                t.join(timeout=2)

    def test_client_retries_http_exception_and_enforces_json_and_archive_caps(self) -> None:
        client = japanfold.JapanFoldClient(api_key="test-jf-secret")
        dest = self.root / "archive.zip"

        class FlakyBody:
            def __init__(self, first_fail: bool, payload: bytes) -> None:
                self.first_fail = first_fail
                self.payload = payload
                self.offset = 0

            def read(self, n: int = -1) -> bytes:
                if self.first_fail:
                    raise http.client.IncompleteRead(b"part")
                if self.offset >= len(self.payload):
                    return b""
                end = len(self.payload) if n < 0 else self.offset + n
                chunk = self.payload[self.offset:end]
                self.offset = end
                return chunk

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                pass

        json_calls = 0

        def fake_json_open(req, timeout=60):
            nonlocal json_calls
            json_calls += 1
            return FlakyBody(json_calls == 1, b'{"ok": true}')

        with patch.object(client.opener, "open", side_effect=fake_json_open), \
             patch.object(japanfold.time, "sleep"):
            self.assertEqual(client.json("GET", "/v1/models"), {"ok": True})
        self.assertEqual(json_calls, 2)

        dl_calls = 0

        def fake_dl_open(req, timeout=60):
            nonlocal dl_calls
            dl_calls += 1
            return FlakyBody(dl_calls == 1, b"PK\x03\x04ok")

        with patch.object(client.opener, "open", side_effect=fake_dl_open), \
             patch.object(japanfold.time, "sleep"):
            client.download_archive(JOB_ID, dest)
        self.assertEqual(dl_calls, 2)
        self.assertEqual(dest.read_bytes(), b"PK\x03\x04ok")

        with patch.object(japanfold, "MAX_JSON_BYTES", 5), \
             patch.object(client.opener, "open", return_value=FlakyBody(False, b'{"ok": true}')):
            with self.assertRaisesRegex(japanfold.JapanFoldError, "JSON response exceeded size limit"):
                client.json("GET", "/v1/models")

        big_dest = self.root / "too-big.zip"
        with patch.object(japanfold, "MAX_ARCHIVE_BYTES", 4), \
             patch.object(client.opener, "open", return_value=FlakyBody(False, b"123456")):
            with self.assertRaisesRegex(japanfold.JapanFoldError, "archive exceeded size limit"):
                client.download_archive(JOB_ID, big_dest)
        self.assertFalse(big_dest.exists())

    def test_collect_rejects_bzip2_corrupt_deflate_and_bomb_actual_bytes(self) -> None:
        # BZIP2 compression rejected
        bzip_buf = io.BytesIO()
        try:
            with zipfile.ZipFile(bzip_buf, "w", compression=zipfile.ZIP_BZIP2) as archive:
                archive.writestr("results.json", "[]")
                archive.writestr("target_1.cif", "data_1\n#\n")
        except (NotImplementedError, RuntimeError):
            pass
        else:
            bzip_run = self.root / "bzip-run"
            japanfold.submit_prediction(self.fasta, bzip_run, client=FakeClient())
            with self.assertRaisesRegex(japanfold.JapanFoldError, "unsupported compression"):
                japanfold.collect_prediction(bzip_run, client=FakeClient(bzip_buf.getvalue()))

        # Corrupt deflate stream rejected cleanly
        deflate_buf = io.BytesIO()
        with zipfile.ZipFile(deflate_buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("results.json", "[]")
            archive.writestr("target_1.cif", "data_target_1\n#\n" * 10)
        with zipfile.ZipFile(io.BytesIO(deflate_buf.getvalue())) as archive:
            info = archive.getinfo("target_1.cif")
        raw = bytearray(deflate_buf.getvalue())
        fn_len, extra_len = struct.unpack_from("<HH", raw, info.header_offset + 26)
        data_offset = info.header_offset + 30 + fn_len + extra_len
        for idx in range(info.compress_size):
            raw[data_offset + idx] = 0xFF
        corrupt_run = self.root / "corrupt-run"
        japanfold.submit_prediction(self.fasta, corrupt_run, client=FakeClient())
        with self.assertRaisesRegex(japanfold.JapanFoldError, "archive is invalid"):
            japanfold.collect_prediction(corrupt_run, client=FakeClient(bytes(raw)))

        # Actual uncompressed bytes exceeding declared file_size rejected
        bomb_run = self.root / "bomb-run"
        bomb_client = FakeClient()
        japanfold.submit_prediction(self.fasta, bomb_run, client=bomb_client)
        with patch.object(zipfile.ZipFile, "open", return_value=io.BytesIO(b"x" * 1000)):
            with self.assertRaisesRegex(japanfold.JapanFoldError, "size limit|size mismatch"):
                japanfold.collect_prediction(bomb_run, client=bomb_client)

    def test_collect_recovers_partial_outputs_without_zip_and_publishes_zip_first(self) -> None:
        client = FakeClient()
        japanfold.submit_prediction(self.fasta, self.run, client=client)
        # Simulate leftover outputs/ with no outputs.zip
        incomplete_outputs = self.run / "outputs"
        incomplete_outputs.mkdir()
        (incomplete_outputs / "stale.cif").write_text("stale", encoding="utf-8")

        events: list[str] = []
        real_replace = japanfold.os.replace

        def tracking_replace(src, dst):
            events.append(Path(dst).name)
            return real_replace(src, dst)

        with patch.object(japanfold.os, "replace", side_effect=tracking_replace):
            manifest = japanfold.collect_prediction(self.run, client=client)
        self.assertEqual(manifest["status"], "succeeded")
        self.assertFalse((self.run / "outputs" / "stale.cif").exists())
        self.assertTrue((self.run / "outputs.zip").is_file())
        self.assertLess(events.index("outputs.zip"), events.index("outputs"))

        # Simulate outputs.zip present without outputs/ (corrupt -> re-download)
        corrupt_zip_run = self.root / "corrupt-zip-run"
        japanfold.submit_prediction(self.fasta, corrupt_zip_run, client=FakeClient())
        (corrupt_zip_run / "outputs.zip").write_bytes(b"not a zip")
        manifest2 = japanfold.collect_prediction(corrupt_zip_run, client=FakeClient())
        self.assertEqual(manifest2["status"], "succeeded")
        self.assertTrue((corrupt_zip_run / "outputs" / "target_1.cif").is_file())


if __name__ == "__main__":
    unittest.main()
