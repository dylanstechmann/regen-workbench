from __future__ import annotations

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import regen_mcp  # noqa: E402


class McpResilienceTests(unittest.TestCase):
    def test_invalid_resource_uris_are_protocol_errors(self) -> None:
        for uri in (None, True, 17, [], {}, "", "  ", "regen://data/provenance/bad\0.json"):
            with self.subTest(uri=uri), patch.object(regen_mcp, "_read_resource") as read:
                response = regen_mcp.handle_message(
                    {"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": uri}},
                    {"initialized": True},
                )
                self.assertEqual(response["error"]["code"], -32602)
                self.assertEqual(response["id"], 2)
                read.assert_not_called()

    def test_invalid_resource_request_does_not_disconnect_client(self) -> None:
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "resources/read", "params": {"uri": None}},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"},
        ]
        result = subprocess.run(
            [sys.executable, "-B", str(TOOLS_DIR / "regen_mcp.py")],
            input="\n".join(json.dumps(message) for message in messages) + "\n",
            text=True, capture_output=True, check=True, timeout=5,
        )
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([response["id"] for response in responses], [1, 2, 3])
        self.assertEqual(responses[1]["error"]["code"], -32602)
        self.assertEqual(responses[2]["result"], {})
        self.assertEqual(result.stderr, "")

    def test_resource_filesystem_errors_do_not_end_session_or_expose_details(self) -> None:
        request = {"jsonrpc": "2.0", "id": 2, "method": "resources/read",
                   "params": {"uri": "regen://config/tools.yaml"}}
        ping = {"jsonrpc": "2.0", "id": 3, "method": "ping"}
        for error in (PermissionError("private path"), FileNotFoundError("private path"),
                      RuntimeError("symlink loop at private path")):
            with self.subTest(error=error), patch.object(regen_mcp, "_read_resource", side_effect=error), \
                 contextlib.redirect_stderr(io.StringIO()):
                state = {"initialized": True}
                response = regen_mcp.handle_message(request, state)
                self.assertEqual(response["error"]["code"], -32603)
                self.assertNotIn("private path", json.dumps(response))
                self.assertEqual(regen_mcp.handle_message(ping, state)["result"], {})

    def _serve(self, stream: io.StringIO, limit: int = 128) -> list[dict]:
        with patch.object(regen_mcp.sys, "stdin", stream), \
             patch.object(regen_mcp, "MAX_INPUT_CHARS", limit), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            regen_mcp.serve()
        return [json.loads(line) for line in output.getvalue().splitlines()]

    def test_oversized_request_is_drained_with_bounded_reads_then_ping_succeeds(self) -> None:
        class BoundedInput(io.StringIO):
            def readline(self, size=-1):
                if not 0 < size <= 129:
                    raise AssertionError(f"unbounded read: {size}")
                return super().readline(size)

        ping = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"}) + "\n"
        responses = self._serve(BoundedInput("x" * 400 + "\n" + ping))
        self.assertEqual(len(responses), 2)
        self.assertEqual(responses[0]["error"]["code"], -32600)
        self.assertEqual(responses[1]["id"], 3)
        self.assertEqual(responses[1]["result"], {})

    def test_oversized_unterminated_request_at_eof_returns_one_error(self) -> None:
        responses = self._serve(io.StringIO("x" * 400))
        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["error"]["code"], -32600)

    def test_request_at_exact_limit_remains_valid(self) -> None:
        ping = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"})
        responses = self._serve(io.StringIO(ping.ljust(127) + "\n"))
        self.assertEqual(responses, [{"jsonrpc": "2.0", "id": 3, "result": {}}])

    def test_excessively_nested_json_does_not_disconnect_client(self) -> None:
        nested = "[" * 2000 + "0" + "]" * 2000
        ping = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "ping"})
        responses = self._serve(io.StringIO(nested + "\n" + ping + "\n"), limit=10000)
        # Python versions differ in their JSON decoder recursion limit. The
        # array may fail parsing or parse and be rejected as a non-object RPC.
        self.assertIn(responses[0]["error"]["code"], {-32700, -32600})
        self.assertEqual(responses[1]["result"], {})

    def test_decoder_recursion_error_is_recoverable(self) -> None:
        ping = {"jsonrpc": "2.0", "id": 3, "method": "ping"}
        real_loads = json.loads
        def limited_loads(value):
            if value.strip() == "nested":
                raise RecursionError("decoder depth exceeded")
            return real_loads(value)
        with patch.object(regen_mcp.json, "loads", side_effect=limited_loads):
            responses = self._serve(io.StringIO("nested\n" + json.dumps(ping) + "\n"))
        self.assertEqual(responses[0]["error"]["code"], -32700)
        self.assertEqual(responses[1]["result"], {})

    def test_resource_file_reads_are_bounded_before_truncation(self) -> None:
        class BoundedFile(io.StringIO):
            def read(self, size=-1):
                if size != 11:
                    raise AssertionError(f"unbounded resource read: {size}")
                return super().read(size)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config"
            config.mkdir()
            (config / "tools.yaml").touch()
            receipts = root / "data" / "provenance"
            receipts.mkdir(parents=True)
            (receipts / "123_test.json").touch()
            for uri in ("regen://config/tools.yaml", "regen://data/provenance/123_test.json"):
                with self.subTest(uri=uri), patch.object(regen_mcp, "CONFIG_DIR", config), \
                     patch.object(regen_mcp, "DATA_DIR", root / "data"), \
                     patch.object(regen_mcp, "MAX_OUTPUT_CHARS", 10), \
                     patch.object(Path, "open", return_value=BoundedFile("x" * 100)):
                    text = regen_mcp._read_resource(uri)["contents"][0]["text"]
                self.assertTrue(text.startswith("x" * 10 + "\n"))
                self.assertIn("[truncated]", text)
                self.assertLess(len(text), 30)

    def test_pymol_png_rejects_unsafe_formats_and_allows_multidot_pdb(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            data_dir.mkdir()
            with patch.object(regen_mcp, "WORKBENCH_ROOT", root), \
                 patch.object(regen_mcp, "DATA_DIR", data_dir):
                for bad_name in ("session.pse", "show.psw", "state.pkl", "evil.py", "macro.pml", "model.pdb.gz"):
                    bad_file = data_dir / bad_name
                    bad_file.write_text("x", encoding="utf-8")
                    with self.subTest(bad_name=bad_name), self.assertRaises(regen_mcp.ToolInputError):
                        regen_mcp._validate_arguments(
                            "regen_pymol_png",
                            {"structure": str(bad_file), "output": str(data_dir / "out.png")},
                        )

                good_file = data_dir / "model.v4.pdb"
                good_file.write_text("ATOM\n", encoding="utf-8")
                validated = regen_mcp._validate_arguments(
                    "regen_pymol_png",
                    {"structure": str(good_file), "output": str(data_dir / "out.png")},
                )
                self.assertEqual(validated["structure"], str(good_file.resolve()))

                pse_file = data_dir / "session.pse"
                pse_file.write_text("x", encoding="utf-8")
                sym_to_pse = data_dir / "sym_to_pse.pdb"
                sym_to_good = data_dir / "sym_to_good.pdb"
                dangling_out = data_dir / "dangling.png"
                try:
                    sym_to_pse.symlink_to(pse_file)
                    sym_to_good.symlink_to(good_file)
                    dangling_out.symlink_to(data_dir / "nonexistent.png")
                except (OSError, NotImplementedError) as exc:
                    self.skipTest(f"symlink creation unavailable: {exc}")

                for bad_args in (
                    {"structure": str(sym_to_pse), "output": str(data_dir / "out1.png")},
                    {"structure": str(sym_to_good), "output": str(data_dir / "out2.png")},
                    {"structure": str(good_file), "output": str(dangling_out)},
                ):
                    with self.subTest(bad_args=bad_args), self.assertRaises(regen_mcp.ToolInputError):
                        regen_mcp._validate_arguments("regen_pymol_png", bad_args)

    def test_regen_pipeline_uses_600s_timeout(self) -> None:
        completed = subprocess.CompletedProcess(args=[], returncode=0, stdout="ok", stderr="")
        with patch.object(regen_mcp.subprocess, "run", return_value=completed) as run:
            output = regen_mcp.run_regen("regen_pipeline", ["pipeline"])
        self.assertEqual(output, "ok")
        self.assertEqual(run.call_args.kwargs["timeout"], 600)

    def test_popen_timeout_kills_process_group_reaps_and_redacts_tail(self) -> None:
        secret = "secret-api-token-123"
        fake_proc = MagicMock()
        fake_proc.pid = 42424
        fake_proc.communicate.side_effect = [
            subprocess.TimeoutExpired(cmd=["python"], timeout=180),
            ("", f"prefix {secret} " + ("z" * 2500)),
        ]
        with patch.dict(os.environ, {"NCBI_API_KEY": secret}), \
             patch.object(regen_mcp.subprocess, "Popen", return_value=fake_proc) as popen, \
             patch.object(regen_mcp.os, "killpg", create=True) as killpg:
            with self.assertRaises(regen_mcp.RegenExecutionError) as caught:
                regen_mcp.run_regen("regen_pubmed", ["pubmed", "test"])

        self.assertEqual(popen.call_args.kwargs["start_new_session"], (os.name != "nt"))
        if os.name != "nt":
            killpg.assert_called_once_with(42424, signal.SIGKILL)
        else:
            fake_proc.kill.assert_called_once_with()
        self.assertEqual(fake_proc.communicate.call_count, 2)
        message = str(caught.exception)
        self.assertIn("timed out after 180s", message)
        self.assertNotIn(secret, message)
        self.assertLessEqual(len(message), 2100)

    def test_contained_path_respects_data_dir_override(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wb = root / "wb"
            wb.mkdir()
            (wb / "data").mkdir()
            (wb / "projects").mkdir()
            custom_data = root / "custom-data"
            custom_data.mkdir()
            sample = custom_data / "input.csv"
            sample.write_text("a,b\n1,2\n", encoding="utf-8")
            with patch.object(regen_mcp, "WORKBENCH_ROOT", wb), \
                 patch.object(regen_mcp, "DATA_DIR", custom_data):
                resolved = regen_mcp._contained_path(str(sample), must_exist=True, writable=True)
                self.assertEqual(resolved, sample.resolve())
                with self.assertRaises(regen_mcp.ToolInputError):
                    regen_mcp._contained_path(str(wb / "data" / "other.csv"), must_exist=False, writable=True)

    def test_config_resources_missing_truncated_and_local_fallback(self):
        state = {"initialized": True}
        for uri, filename in (
            ("regen://config/foundation-models.json", "foundation-models.json"),
            ("regen://config/virtual-cell-adapters.json", "virtual-cell-adapters.json"),
        ):
            with self.subTest(uri=uri):
                with tempfile.TemporaryDirectory() as tmp:
                    cfg_dir = Path(tmp)
                    # Missing config returns structured JSON error payload
                    with patch.object(regen_mcp, "CONFIG_DIR", cfg_dir):
                        resp = regen_mcp.handle_message(
                            {"jsonrpc": "2.0", "id": 10, "method": "resources/read", "params": {"uri": uri}},
                            state,
                        )
                        content = resp["result"]["contents"][0]
                        self.assertEqual(content["mimeType"], "application/json")
                        self.assertEqual(json.loads(content["text"]), {"error": f"{filename} not found"})

                    # Oversized config truncates and downgrades mimeType to text/plain
                    big = {"schema": "test", "payload": "x" * 200}
                    (cfg_dir / filename).write_text(json.dumps(big), encoding="utf-8")
                    with patch.object(regen_mcp, "CONFIG_DIR", cfg_dir), \
                         patch.object(regen_mcp, "MAX_OUTPUT_CHARS", 64):
                        resp = regen_mcp.handle_message(
                            {"jsonrpc": "2.0", "id": 11, "method": "resources/read", "params": {"uri": uri}},
                            state,
                        )
                        content = resp["result"]["contents"][0]
                        self.assertEqual(content["mimeType"], "text/plain")
                        self.assertIn("[truncated]", content["text"])

        # Local CONFIG_DIR resolves existing checked-in files without /lab/workbench
        self.assertTrue((regen_mcp.CONFIG_DIR / "foundation-models.json").is_file())
        self.assertTrue((regen_mcp.CONFIG_DIR / "virtual-cell-adapters.json").is_file())

    def test_cli_args_inserts_double_dash_before_positionals_and_redacts_secrets(self):
        self.assertEqual(
            regen_mcp._cli_args("regen_pubmed", {"query": "--help", "retmax": 5}),
            ["pubmed", "--", "--help", "5"],
        )
        self.assertEqual(
            regen_mcp._cli_args("regen_pubmed", {"query": "-amyloid"}),
            ["pubmed", "--", "-amyloid"],
        )
        secret_email = "researcher+tag@example.edu"
        secret_token = "tok_secret_value_12345"
        with patch.dict(
            os.environ,
            {
                "EMAIL": secret_email,
                "OPENALEX_MAILTO": "mailto+user@example.edu",
                "CUSTOM_SERVICE_TOKEN": secret_token,
            },
            clear=False,
        ):
            raw = (
                f"https://api.example.org/?email=researcher%2Btag%40example.edu"
                f"&mailto=mailto%2Buser%40example.edu&token={secret_token}&plain={secret_email}"
            )
            cleaned = regen_mcp._redact(raw)
            self.assertNotIn(secret_email, cleaned)
            self.assertNotIn("researcher%2Btag%40example.edu", cleaned)
            self.assertNotIn("mailto%2Buser%40example.edu", cleaned)
            self.assertNotIn(secret_token, cleaned)

            # Provenance resource reads are also redacted
            with tempfile.TemporaryDirectory() as tmp:
                prov_dir = Path(tmp) / "provenance"
                prov_dir.mkdir()
                (prov_dir / "sample.json").write_text(
                    json.dumps({"url": raw, "ok": True}), encoding="utf-8",
                )
                state = {"initialized": True}
                with patch.object(regen_mcp, "DATA_DIR", Path(tmp)):
                    resp = regen_mcp.handle_message(
                        {
                            "jsonrpc": "2.0",
                            "id": 12,
                            "method": "resources/read",
                            "params": {"uri": "regen://data/provenance/sample.json"},
                        },
                        state,
                    )
                    text = resp["result"]["contents"][0]["text"]
                    self.assertNotIn(secret_email, text)
                    self.assertNotIn(secret_token, text)


if __name__ == "__main__":
    unittest.main()
