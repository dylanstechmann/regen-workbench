from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import regen  # noqa: E402


class RegenCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        root = Path(self.tempdir.name)
        for name, value in (
            ("DATA", root / "data"),
            ("CACHE", root / "cache"),
            ("PROV", root / "data" / "provenance"),
        ):
            patcher = patch.object(regen, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        regen.ensure_dirs()

    def test_afdb_pdb_fallback_uses_pdb_extension(self) -> None:
        with patch.object(regen, "http_json", return_value=[{"pdbUrl": "https://alphafold.ebi.ac.uk/files/model.pdb"}]), \
             patch.object(regen, "http_bytes", return_value=b"HEADER\n"), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            regen.cmd_afdb(["P04637"])

        structure = next((regen.DATA / "structures").glob("AF-P04637_*.pdb"))
        self.assertEqual(structure.read_bytes(), b"HEADER\n")
        summary = json.loads(output.getvalue().split("# provenance", 1)[0])
        self.assertEqual(summary["format"], "pdb")
        self.assertEqual(summary["structure"], str(structure))

    def test_afdb_cif_keeps_existing_summary_field(self) -> None:
        with patch.object(regen, "http_json", return_value=[{"cifUrl": "https://alphafold.ebi.ac.uk/files/model.cif"}]), \
             patch.object(regen, "http_bytes", return_value=b"data_model\n"), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            regen.cmd_afdb(["P04637"])

        structure = next((regen.DATA / "structures").glob("AF-P04637_*.cif"))
        summary = json.loads(output.getvalue().split("# provenance", 1)[0])
        self.assertEqual(summary["cif"], str(structure))
        self.assertEqual(summary["format"], "cif")

    def test_afdb_rejects_off_origin_http_and_userinfo_urls(self) -> None:
        for bad_url in (
            "https://example.org/model.cif",
            "http://alphafold.ebi.ac.uk/files/model.cif",
            "https://user:pass@alphafold.ebi.ac.uk/files/model.cif",
            "https://alphafold.ebi.ac.uk:8443/files/model.cif",
        ):
            with self.subTest(bad_url=bad_url), \
                 patch.object(regen, "http_json", return_value=[{"cifUrl": bad_url}]), \
                 patch.object(regen, "http_bytes") as fetch_bytes, \
                 contextlib.redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit):
                regen.cmd_afdb(["P04637"])
            fetch_bytes.assert_not_called()

    def test_pymol_png_rejects_unsafe_formats_and_passes_explicit_format_and_timeout(self) -> None:
        for bad_name in ("session.pse", "show.psw", "state.pkl", "script.py", "macro.pml", "model.pdb.gz"):
            bad_src = regen.DATA / "structures" / bad_name
            bad_src.write_text("x", encoding="utf-8")
            with self.subTest(bad_name=bad_name), \
                 patch.object(regen.subprocess, "check_call") as call, \
                 contextlib.redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit):
                regen.cmd_pymol_png([str(bad_src), "-o", str(regen.DATA / "out.png")])
            call.assert_not_called()

        good_src = regen.DATA / "structures" / "model.v4.pdb"
        good_src.write_text("ATOM\n", encoding="utf-8")
        out_png = regen.DATA / "structures" / "out.png"
        captured_scripts: list[str] = []

        def fake_check_call(cmd, **kwargs):
            captured_scripts.append(Path(cmd[2]).read_text(encoding="utf-8"))
            self.assertEqual(kwargs.get("timeout"), 540)
            out_png.write_bytes(b"PNG")

        with patch.object(regen.subprocess, "check_call", side_effect=fake_check_call), \
             contextlib.redirect_stdout(io.StringIO()):
            regen.cmd_pymol_png([str(good_src), "-o", str(out_png)])
        self.assertEqual(len(captured_scripts), 1)
        self.assertIn("format='pdb'", captured_scripts[0])

    def test_pymol_png_rejects_symlinks_and_dangling_output_symlink(self) -> None:
        pse = regen.DATA / "structures" / "session.pse"
        pse.write_text("payload", encoding="utf-8")
        good = regen.DATA / "structures" / "good.pdb"
        good.write_text("ATOM\n", encoding="utf-8")
        sym_to_pse = regen.DATA / "structures" / "sym_to_pse.pdb"
        sym_to_good = regen.DATA / "structures" / "sym_to_good.pdb"
        dangling_out = regen.DATA / "structures" / "dangling.png"
        try:
            sym_to_pse.symlink_to(pse)
            sym_to_good.symlink_to(good)
            dangling_out.symlink_to(regen.DATA / "structures" / "nonexistent.png")
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation unavailable: {exc}")

        for src, out_path in (
            (sym_to_pse, regen.DATA / "structures" / "out1.png"),
            (sym_to_good, regen.DATA / "structures" / "out2.png"),
            (good, dangling_out),
        ):
            with self.subTest(src=src.name, out=out_path.name), \
                 patch.object(regen.subprocess, "check_call") as call, \
                 contextlib.redirect_stderr(io.StringIO()), \
                 self.assertRaises(SystemExit):
                regen.cmd_pymol_png([str(src), "-o", str(out_path)])
            call.assert_not_called()

    def test_msa_timeout_kills_process_group_and_cleans_temp_file(self) -> None:
        fasta = regen.DATA / "sequences" / "input.fasta"
        fasta.write_text(">a\nACDE\n>b\nACDF\n", encoding="utf-8")
        dest = regen.DATA / "sequences" / "aligned.aln"

        fake_proc = MagicMock()
        fake_proc.pid = 51515
        fake_proc.communicate.side_effect = [
            subprocess.TimeoutExpired(cmd=["mafft"], timeout=540),
            (None, None),
        ]
        with patch.object(regen.subprocess, "Popen", return_value=fake_proc), \
             patch.object(regen.os, "killpg", create=True) as killpg, \
             contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit):
            regen.cmd_msa([str(fasta), "-o", str(dest)])

        if os.name != "nt":
            killpg.assert_called_once_with(51515, signal.SIGKILL)
        else:
            fake_proc.kill.assert_called_once_with()
        self.assertFalse(dest.exists())
        self.assertEqual(list((regen.DATA / "sequences").glob(".*")), [])
        self.assertEqual(list((regen.DATA / "sequences").iterdir()), [fasta])

    def test_interpro_combines_all_pages(self) -> None:
        responses = [
            {"count": 2, "results": [{"metadata": {"accession": "IPR001"}}], "next": "?page=2"},
            {"count": 2, "results": [{"metadata": {"accession": "IPR002"}}], "next": None},
        ]
        with patch.object(regen, "http_json", side_effect=responses) as fetch, \
             contextlib.redirect_stdout(io.StringIO()):
            regen.cmd_interpro(["P04637"])

        saved = json.loads(next((regen.DATA / "sequences").glob("interpro_P04637_*.json")).read_text())
        self.assertEqual([entry["metadata"]["accession"] for entry in saved["results"]], ["IPR001", "IPR002"])
        self.assertEqual(saved["pages_fetched"], 2)
        self.assertIsNone(saved["next"])
        self.assertEqual(fetch.call_count, 2)

    def test_interpro_rejects_external_pagination_url(self) -> None:
        with patch.object(regen, "http_json", return_value={"results": [], "next": "https://example.org/elsewhere"}), \
             contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit):
            regen.cmd_interpro(["P04637"])
        self.assertEqual(list((regen.DATA / "sequences").glob("interpro_P04637_*.json")), [])

    def test_doctor_records_missing_tools(self) -> None:
        with patch.object(regen.shutil, "which", return_value=None), \
             patch.object(regen.subprocess, "check_output", side_effect=FileNotFoundError), \
             patch.object(regen, "record") as record, \
             contextlib.redirect_stdout(io.StringIO()), \
             self.assertRaises(SystemExit) as error:
            regen.cmd_doctor([])

        status = record.call_args.args[1]
        self.assertFalse(status["ok"])
        self.assertEqual(error.exception.code, 1)
        self.assertIn("jupyter", status["missing_binaries"])
        self.assertFalse(status["gpu_visible"])

    def test_fold_route_matches_compose_colabfold_entrypoint(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()) as output:
            regen.cmd_fold_route(["P04637"])
        data = json.loads(output.getvalue().split("# provenance", 1)[0])
        command = data["local_commands"]["colabfold"]
        self.assertTrue(command.endswith("colabfold /data/sequences/query.fasta /data/structures/colabfold"))
        self.assertNotIn("colabfold_batch", command)
        self.assertNotIn("-v $PWD", command)

    def test_openalex_sends_key_as_bearer_header(self) -> None:
        with patch.object(regen, "OPENALEX_KEY", "example-test-key"), \
             patch.object(regen, "http_json", return_value={"results": []}) as fetch, \
             contextlib.redirect_stdout(io.StringIO()):
            regen.cmd_openalex(["cell biology", "--limit", "1"])

        self.assertNotIn("example-test-key", fetch.call_args.args[0])
        self.assertEqual(fetch.call_args.kwargs["headers"], {"Authorization": "Bearer example-test-key"})

    def test_cmd_pipeline_dispatches_properly(self) -> None:
        with patch("regen_compute.pipeline") as mock_pipeline:
            regen.cmd_pipeline(["--matrix", "matrix.csv", "--samples", "samples.csv"])
            mock_pipeline.assert_called_once()
            self.assertEqual(mock_pipeline.call_args.args[0], ["--matrix", "matrix.csv", "--samples", "samples.csv"])

    def test_cmd_pipeline_handles_error(self) -> None:
        with patch("regen_compute.pipeline", side_effect=ValueError("bad group")), \
             contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit):
            regen.cmd_pipeline(["--bad"])

    def test_remote_fold_commands_dispatch_explicit_arguments(self) -> None:
        with patch("regen_japanfold.main", return_value=0) as japanfold:
            regen.main(["fold-japanfold", "submit", "--fasta", "public.fasta", "--out", "run"])
            japanfold.assert_called_once_with(["submit", "--fasta", "public.fasta", "--out", "run"])
        with patch("regen_nvidia.main", return_value=0) as nvidia:
            regen.main(["fold-nvidia", "predict", "public.json", "--out", "run"])
            nvidia.assert_called_once_with(["predict", "public.json", "--out", "run"])
        with patch("regen_nvidia.main", return_value=1), self.assertRaises(SystemExit) as error:
            regen.main(["fold-nvidia", "predict", "public.json", "--out", "run"])
        self.assertEqual(error.exception.code, 1)

    def test_biohub_dispatches_exact_argv_and_preserves_failure(self) -> None:
        with patch("regen_cellxgene.main", return_value=0) as biohub:
            regen.main(["biohub", "resources", "--out", "data/provenance/biohub/resources-test"])
            biohub.assert_called_once_with(["resources", "--out", "data/provenance/biohub/resources-test"])
        with patch("regen_cellxgene.main", return_value=0) as biohub:
            regen.main(["biohub", "collection", "63d03351-06be-478e-a0db-f7a653b6b19b", "--out", "run"])
            biohub.assert_called_once_with(["collection", "63d03351-06be-478e-a0db-f7a653b6b19b", "--out", "run"])
        with patch("regen_cellxgene.main", return_value=2), self.assertRaises(SystemExit) as error:
            regen.main(["biohub", "resources", "--out", "bad"])
        self.assertEqual(error.exception.code, 2)

    def test_boltz2_dispatches_exact_argv_and_preserves_failure(self) -> None:
        argv = ["predict", "REQUEST.json", "--out", "data/structures/boltz2/run"]
        with patch("regen_boltz2.main", return_value=0) as boltz2:
            regen.main(["boltz2", *argv])
            boltz2.assert_called_once_with(argv)
        with patch("regen_boltz2.main", return_value=2), self.assertRaises(SystemExit) as error:
            regen.main(["boltz2", *argv])
        self.assertEqual(error.exception.code, 2)

    def test_biohub_output_confinement_and_no_provenance_without_fetch(self) -> None:
        import regen_cellxgene as cellxgene
        outside = Path(self.tempdir.name) / "outside"
        with patch("regen_cellxgene._public_get") as fetch, patch.object(regen, "record") as record, \
                contextlib.redirect_stderr(io.StringIO()):
            status = cellxgene.main(["collection", "63d03351-06be-478e-a0db-f7a653b6b19b", "--out", str(outside)])
        self.assertEqual(status, 1)
        fetch.assert_not_called()
        record.assert_not_called()
        resources = regen.PROV / "biohub" / "cli-resources"
        with patch("regen_cellxgene._public_get") as fetch, patch.object(regen, "record") as record, \
                contextlib.redirect_stdout(io.StringIO()):
            status = cellxgene.main(["resources", "--out", str(resources)])
        self.assertEqual(status, 0)
        self.assertTrue((resources / "resources.json").is_file())
        fetch.assert_not_called()
        record.assert_not_called()

    def test_structure_comparison_failure_is_not_silent(self) -> None:
        with patch("structure_compare.main", return_value=2) as compare, \
             self.assertRaises(SystemExit) as error:
            regen.main(["compare-structures", "reference.cif", "prediction.cif"])
        compare.assert_called_once_with(["reference.cif", "prediction.cif"])
        self.assertEqual(error.exception.code, 2)

    def test_japanfold_failure_is_not_silent(self) -> None:
        with patch("regen_japanfold.main", return_value=1), \
             self.assertRaises(SystemExit) as error:
            regen.main(["fold-japanfold", "status", "--out", "missing-run"])
        self.assertEqual(error.exception.code, 1)


class RetryTests(unittest.TestCase):
    """Tests for _http_with_retry exponential backoff."""

    def test_retries_on_503_then_succeeds(self) -> None:
        from urllib.error import HTTPError
        from urllib.request import Request

        call_count = 0

        def mock_urlopen(req, timeout=60):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise HTTPError(req.full_url, 503, "Service Unavailable", {}, None)

            class FakeResp:
                def read(self):
                    return b'{"ok": true}'
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    pass

            return FakeResp()

        req = Request("https://example.com/test")
        with patch.object(regen, "urlopen", mock_urlopen), \
             patch.object(regen.time, "sleep"):
            resp = regen._http_with_retry(req, 60)
            data = json.loads(resp.read())
        self.assertTrue(data["ok"])
        self.assertEqual(call_count, 3)

    def test_does_not_retry_on_404(self) -> None:
        from urllib.error import HTTPError
        from urllib.request import Request

        call_count = 0

        def mock_urlopen(req, timeout=60):
            nonlocal call_count
            call_count += 1
            raise HTTPError(req.full_url, 404, "Not Found", {}, None)

        req = Request("https://example.com/missing")
        with patch.object(regen, "urlopen", mock_urlopen), \
             self.assertRaises(HTTPError) as ctx:
            regen._http_with_retry(req, 60)
        self.assertEqual(ctx.exception.code, 404)
        self.assertEqual(call_count, 1)  # no retries on 404

    def test_retries_on_connection_error(self) -> None:
        from urllib.request import Request

        call_count = 0

        def mock_urlopen(req, timeout=60):
            nonlocal call_count
            call_count += 1
            if call_count <= regen._MAX_RETRIES:
                raise OSError("Connection refused")

            class FakeResp:
                def read(self):
                    return b"ok"
                def __enter__(self):
                    return self
                def __exit__(self, *a):
                    pass

            return FakeResp()

        req = Request("https://example.com/test")
        with patch.object(regen, "urlopen", mock_urlopen), \
             patch.object(regen.time, "sleep"):
            resp = regen._http_with_retry(req, 60)
        self.assertEqual(resp.read(), b"ok")
        self.assertEqual(call_count, regen._MAX_RETRIES + 1)

    def test_raises_after_exhausting_retries(self) -> None:
        from urllib.error import HTTPError
        from urllib.request import Request

        def mock_urlopen(req, timeout=60):
            raise HTTPError(req.full_url, 429, "Too Many Requests", {}, None)

        req = Request("https://example.com/test")
        with patch.object(regen, "urlopen", mock_urlopen), \
             patch.object(regen.time, "sleep"), \
             self.assertRaises(HTTPError) as ctx:
            regen._http_with_retry(req, 60)
        self.assertEqual(ctx.exception.code, 429)

    def test_backoff_delays_double(self) -> None:
        from urllib.error import HTTPError
        from urllib.request import Request

        sleep_calls = []

        def mock_urlopen(req, timeout=60):
            raise HTTPError(req.full_url, 503, "Unavailable", {}, None)

        def mock_sleep(seconds):
            sleep_calls.append(seconds)

        req = Request("https://example.com/test")
        with patch.object(regen, "urlopen", mock_urlopen), \
             patch.object(regen.time, "sleep", mock_sleep), \
             self.assertRaises(HTTPError):
            regen._http_with_retry(req, 60)
        # Backoff: 1s, 2s, 4s
        self.assertEqual(sleep_calls, [1.0, 2.0, 4.0])

    def test_no_redirect_refuses_302_loopback_redirect(self) -> None:
        from urllib.error import HTTPError

        hits = {"origin": 0, "destination": 0}

        class DestHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits["destination"] += 1
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        destination = ThreadingHTTPServer(("127.0.0.1", 0), DestHandler)

        class OriginHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                hits["origin"] += 1
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{destination.server_port}/secret")
                self.end_headers()

            def log_message(self, *_args):
                pass

        origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in (origin, destination)]
        for t in threads:
            t.start()
        try:
            with self.assertRaises(HTTPError) as caught:
                regen.http_json(f"http://127.0.0.1:{origin.server_port}/start", timeout=5)
            self.assertEqual(caught.exception.code, 302)
            self.assertEqual(hits, {"origin": 1, "destination": 0})
        finally:
            for s in (origin, destination):
                s.shutdown()
                s.server_close()
            for t in threads:
                t.join(timeout=2)

    def test_retries_on_http_exception_and_bounds_response_size(self) -> None:
        from urllib.request import Request

        calls = 0

        def mock_urlopen(req, timeout=60):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise http.client.IncompleteRead(b"partial")

            class FakeResp:
                def read(self, n=-1):
                    return b'{"ok": true}'[:n] if n > 0 else b'{"ok": true}'

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    pass

            return FakeResp()

        with patch.object(regen, "urlopen", mock_urlopen), \
             patch.object(regen.time, "sleep"):
            data = regen.http_json("https://example.com/ok", max_bytes=64)
        self.assertEqual(data, {"ok": True})
        self.assertEqual(calls, 2)

        def oversized_urlopen(req, timeout=60):
            class BigResp:
                def read(self, n=-1):
                    return b"x" * (n if n > 0 else 100)

                def __enter__(self):
                    return self

                def __exit__(self, *a):
                    pass

            return BigResp()

        with patch.object(regen, "urlopen", oversized_urlopen), \
             self.assertRaisesRegex(ValueError, "exceeded"):
            regen.http_bytes("https://example.com/big", max_bytes=10)


if __name__ == "__main__":
    unittest.main()
