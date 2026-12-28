"""Offline mocked unit tests for tools/colab_dispatch.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import colab_dispatch as cd  # noqa: E402
import regen_mcp  # noqa: E402
import structure_compare as sc  # noqa: E402


def _cp(stdout: str = "", stderr: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["colab"], returncode=returncode, stdout=stdout, stderr=stderr)


class ColabDispatchSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = Path(self._tmp.name)
        for sub in ("studies", "examples", "notebooks", "tools", "data", "projects"):
            (self.tmp_root / sub).mkdir(parents=True, exist_ok=True)
        self.allowed_roots = [self.tmp_root / sub for sub in cd.DEFAULT_ALLOWED_UPLOAD_DIRS]
        self.data_root = self.tmp_root / "data"
        self.fake_colab = self.tmp_root / "fake_colab"
        self.fake_colab.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.fake_colab.chmod(0o755)
        self.script = self.tmp_root / "studies" / "smoke.py"
        self.script.write_text("print('hello colab')\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_colab_is_not_exposed_in_regen_mcp(self) -> None:
        tool_names = [tool["name"] for tool in regen_mcp.TOOLS]
        for name in tool_names:
            self.assertNotIn("colab", name.lower(), f"Colab tool must never be exposed in MCP: {name}")

    def test_scrubbed_env_strips_secrets_and_sets_tunnel_flag(self) -> None:
        dirty = {
            "PATH": "/usr/bin",
            "HOME": "/home/tester",
            "NVIDIA_API_KEY": "nvapi-" + "Z" * 24,
            "JAPANFOLD_API_KEY": "jf_live_" + "Y" * 20,
            "OMTX_API_KEY": "omtx_" + "X" * 20,
            "MODAL_TOKEN_ID": "ak-" + "W" * 24,
            "MODAL_TOKEN_SECRET": "as-" + "V" * 24,
            "HF_TOKEN": "hf_" + "U" * 24,
            "GITHUB_TOKEN": "ghp_" + "T" * 24,
            "COLAB_CLI_PUBLIC_API": "1",
        }
        clean = cd.scrubbed_colab_env(dirty)
        self.assertEqual(clean["COLAB_CLI_PUBLIC_API"], "0")
        self.assertEqual(clean["PATH"], "/usr/bin")
        self.assertEqual(clean["HOME"], "/home/tester")
        for key in (
            "NVIDIA_API_KEY",
            "JAPANFOLD_API_KEY",
            "OMTX_API_KEY",
            "MODAL_TOKEN_ID",
            "MODAL_TOKEN_SECRET",
            "HF_TOKEN",
            "GITHUB_TOKEN",
        ):
            self.assertNotIn(key, clean)

    def test_single_active_gpu_refusal_blocks_allocation(self) -> None:
        calls: list[list[str]] = []

        def fake_runner(cmd, *, env, timeout=None):
            calls.append(list(cmd))
            if "sessions" in cmd:
                return _cp("[m36-mars-gpu2] T4 High-RAM running (2.17 CU/hr)\n")
            if "usage" in cmd:
                return _cp("Current balance: 2208.07 compute units\nUsage rate: 2.17/hr\nActive assignments: 1\n")
            raise AssertionError(f"Unexpected colab command after active session: {cmd}")

        with self.assertRaises(cd.ActiveSessionError) as ctx:
            cd.run_managed_session(
                session_name="regen-smoke-1",
                gpu="T4",
                script_path=self.script,
                output_dir=self.data_root / "smoke-blocked",
                colab_bin=str(self.fake_colab),
                repo_root=self.tmp_root,
                allowed_upload_roots=self.allowed_roots,
                allowed_output_root=self.data_root,
                runner=fake_runner,
            )
        self.assertIn("m36-mars-gpu2", str(ctx.exception))
        self.assertFalse(any("new" in c for c in calls))

    def test_usage_nonzero_assignments_also_fails_closed(self) -> None:
        def fake_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _cp("[colab] No active sessions found on server.\n")
            if "usage" in cmd:
                return _cp("Current balance: 2200.00 compute units\nUsage rate: 2.17/hr\nActive assignments: 1\n")
            raise AssertionError(f"Unexpected call: {cmd}")

        with self.assertRaises(cd.ActiveSessionError):
            cd.run_managed_session(
                session_name="regen-smoke-2",
                gpu="T4",
                script_path=self.script,
                output_dir=self.data_root / "smoke-blocked-2",
                colab_bin=str(self.fake_colab),
                repo_root=self.tmp_root,
                allowed_upload_roots=self.allowed_roots,
                allowed_output_root=self.data_root,
                runner=fake_runner,
            )

    def test_ambiguous_or_failed_sessions_output_fails_closed(self) -> None:
        with self.assertRaises(cd.ColabDispatchError):
            cd.parse_sessions_output("", "", 0)
        with self.assertRaises(cd.ColabDispatchError):
            cd.parse_sessions_output("error", "auth expired", 1)
        parsed = cd.parse_sessions_output("some-unformatted-runtime-id active\n", "", 0)
        self.assertFalse(parsed["sessions_clear"])

    def test_stop_all_is_strictly_prohibited(self) -> None:
        for bad_name in ("--all", "all", "-a", "bad name", "../evil", ""):
            with self.assertRaises(cd.ColabDispatchError):
                cd.validate_session_name(bad_name)
        with self.assertRaises(cd.ColabDispatchError):
            cd.build_colab_cmd(str(self.fake_colab), "stop", "--all")

    def test_upload_blocks_env_secrets_symlinks_projects_and_archives(self) -> None:
        # 1. Direct .env and secret-named files
        env_file = self.tmp_root / ".env"
        env_file.write_text("KEY=val\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(env_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        nested_env = self.tmp_root / "studies" / ".env.local"
        nested_env.write_text("FOO=bar\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(nested_env, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        cred_file = self.tmp_root / "studies" / "credentials.json"
        cred_file.write_text("{}\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(cred_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # 2. File inside projects/ (excluded from allowed upload roots)
        proj_file = self.tmp_root / "projects" / "note.txt"
        proj_file.write_text("hello\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(proj_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # 3. Symlink escaping allowed root to .env
        escape_link = self.tmp_root / "studies" / "innocent.txt"
        escape_link.symlink_to(env_file)
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(escape_link, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # 4. Content secret scan (never echoes secret value)
        secret_tok = "nvapi-" + "Q9" * 14
        leaky = self.tmp_root / "studies" / "leaky.py"
        leaky.write_text(f"KEY = '{secret_tok}'\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError) as ctx:
            cd.validate_upload_path(leaky, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)
        self.assertNotIn(secret_tok, str(ctx.exception))
        self.assertIn("NVIDIA key", str(ctx.exception))

        # 5. Zip containing .env or secret payload
        bad_zip = self.tmp_root / "studies" / "bundle.zip"
        with zipfile.ZipFile(bad_zip, "w") as zf:
            zf.writestr(".env", "SECRET=1\n")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(bad_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        bad_zip2 = self.tmp_root / "studies" / "bundle2.zip"
        with zipfile.ZipFile(bad_zip2, "w") as zf:
            zf.writestr("config.txt", f"token={'jf_live_' + 'R8' * 12}\n")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(bad_zip2, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # 6. Tar containing symlink member
        bad_tar = self.tmp_root / "studies" / "bundle.tar.gz"
        with tarfile.open(bad_tar, "w:gz") as tf:
            info = tarfile.TarInfo("link.txt")
            info.type = tarfile.SYMTYPE
            info.linkname = "../../.env"
            tf.addfile(info)
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(bad_tar, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

    def test_managed_session_happy_path_receipt_manifest_and_cu_delta(self) -> None:
        upload_input = self.tmp_root / "examples" / "query.json"
        upload_input.write_text('{"target": "1ubq"}\n', encoding="utf-8")
        out_dir = self.data_root / "structures" / "colab-test-run"
        jsonl_log = self.data_root / "colab_dispatch.jsonl"

        calls: list[list[str]] = []
        usage_count = 0

        def fake_runner(cmd, *, env, timeout=None):
            nonlocal usage_count
            calls.append(list(cmd))
            self.assertEqual(env.get("COLAB_CLI_PUBLIC_API"), "0")
            self.assertNotIn("--all", cmd)
            if "sessions" in cmd:
                return _cp("[colab] No active sessions found on server.\n")
            if "usage" in cmd:
                usage_count += 1
                if usage_count == 1:
                    return _cp("Current balance: 2204.06 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n")
                return _cp("Current balance: 2201.56 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n")
            if "new" in cmd:
                return _cp("Session regen-a100-1 created.\n")
            if "upload" in cmd:
                return _cp("Uploaded.\n")
            if "exec" in cmd:
                # Distinguish probe script vs workload script
                script_idx = cmd.index("-f") + 1
                script_txt = Path(cmd[script_idx]).read_text(encoding="utf-8")
                if "__COLAB_RUNTIME_PROBE__" in script_txt:
                    return _cp(
                        '__COLAB_RUNTIME_PROBE__={"cuda_available": true, "nvidia_smi": "NVIDIA A100-SXM4-80GB, 81920 MiB, 550.54", "python_version": "3.12.12"}\n'
                    )
                fake_leak = "omtx_" + "K7" * 12
                return _cp(
                    f"done! accidental echo {fake_leak}\n"
                    '__COLAB_RUNTIME_OBSERVED__={"openfold3_version": "0.5.1"}\n'
                )
            if "download" in cmd:
                dest = Path(cmd[-1])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("data_test\n# mock cif\n", encoding="utf-8")
                return _cp("Downloaded.\n")
            if "stop" in cmd:
                self.assertIn("-s", cmd)
                self.assertIn("regen-a100-1", cmd)
                return _cp("Stopped.\n")
            raise AssertionError(f"Unexpected cmd: {cmd}")

        receipt = cd.run_managed_session(
            session_name="regen-a100-1",
            gpu="A100",
            high_mem=True,
            script_path=self.script,
            output_dir=out_dir,
            uploads=[(upload_input, "/content/query.json")],
            downloads=[("/content/out/1ubq.cif", "structures/1ubq.cif")],
            batch_timeout_minutes=45,
            max_cu_budget=80.0,
            colab_bin=str(self.fake_colab),
            repo_root=self.tmp_root,
            allowed_upload_roots=self.allowed_roots,
            allowed_output_root=self.data_root,
            receipt_jsonl=jsonl_log,
            runner=fake_runner,
        )

        self.assertEqual(receipt["dispatch_status"], "succeeded")
        self.assertEqual(receipt["postflight"]["cu_delta"], 2.5)
        self.assertFalse(receipt["postflight"]["budget_exceeded"])
        self.assertTrue(receipt["postflight"]["session_stopped"])
        self.assertTrue(receipt["postflight"]["sessions_clear_after"])
        self.assertEqual(receipt["runtime_observed"]["openfold3_version"], "0.5.1")
        self.assertIn("A100-SXM4-80GB", receipt["runtime_observed"]["nvidia_smi"])
        # Secret redaction in stdout_tail
        self.assertIn("[REDACTED:OMTX key]", receipt["stdout_tail"])
        self.assertNotIn("omtx_" + "K7" * 12, receipt["stdout_tail"])
        # Epistemic boundaries preserved
        self.assertEqual(receipt["epistemic_boundaries"]["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertEqual(receipt["epistemic_boundaries"]["scientific_review"], "not_established_by_this_tool")
        self.assertFalse(receipt["epistemic_boundaries"]["confirmatory_claim_allowed"])

        # Verify manifest compatibility with BOTH colab_dispatch and structure_compare.py!
        manifest_path = Path(receipt["manifest_path"])
        cif_path = out_dir / "structures" / "1ubq.cif"
        ver_cd = cd.verify_structure_manifest(manifest_path)
        self.assertEqual(ver_cd["files_verified"], 1)
        ver_sc = sc.verify_manifest(manifest_path, cif_path)
        self.assertEqual(ver_sc["outputs_verified"], 1)
        self.assertEqual(ver_sc["output_field"], "files")

        # Verify JSONL appended cleanly
        lines = jsonl_log.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["session_name"], "regen-a100-1")

        # Verify refusing overwrite on second run to same output_dir
        with self.assertRaises(cd.ColabDispatchError):
            cd.run_managed_session(
                session_name="regen-a100-2",
                gpu="A100",
                script_path=self.script,
                output_dir=out_dir,
                colab_bin=str(self.fake_colab),
                repo_root=self.tmp_root,
                allowed_upload_roots=self.allowed_roots,
                allowed_output_root=self.data_root,
                runner=fake_runner,
            )

    def test_timeout_and_failure_always_stop_named_session(self) -> None:
        stopped_sessions: list[str] = []

        def fake_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _cp("[colab] No active sessions found on server.\n")
            if "usage" in cmd:
                return _cp("Current balance: 2204.00 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n")
            if "new" in cmd:
                # Verify L4 omits --high-mem even when requested
                self.assertNotIn("--high-mem", cmd)
                return _cp("created\n")
            if "exec" in cmd:
                script_idx = cmd.index("-f") + 1
                if "__COLAB_RUNTIME_PROBE__" in Path(cmd[script_idx]).read_text(encoding="utf-8"):
                    return _cp('__COLAB_RUNTIME_PROBE__={"nvidia_smi": "NVIDIA L4"}\n')
                raise subprocess.TimeoutExpired(cmd=list(cmd), timeout=timeout or 1, output="partial", stderr="hung")
            if "stop" in cmd:
                self.assertNotIn("--all", cmd)
                stopped_sessions.append(cmd[cmd.index("-s") + 1])
                return _cp("stopped\n")
            return _cp("")

        out_dir = self.data_root / "structures" / "colab-timeout-run"
        with self.assertRaises(cd.ColabDispatchError):
            cd.run_managed_session(
                session_name="regen-l4-timeout",
                gpu="L4",
                high_mem=True,
                script_path=self.script,
                output_dir=out_dir,
                batch_timeout_minutes=1.0,
                colab_bin=str(self.fake_colab),
                repo_root=self.tmp_root,
                allowed_upload_roots=self.allowed_roots,
                allowed_output_root=self.data_root,
                runner=fake_runner,
            )
        self.assertEqual(stopped_sessions, ["regen-l4-timeout"])
        receipt = json.loads((out_dir / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["dispatch_status"], "failed")
        self.assertEqual(receipt["exec_exit_code"], 124)
        self.assertTrue(receipt["postflight"]["session_stopped"])
        self.assertFalse(receipt["high_mem_effective"])

    def test_batch_timeout_over_45_min_rejected_and_dry_run_makes_no_calls(self) -> None:
        with self.assertRaises(cd.ColabDispatchError):
            cd.run_managed_session(
                session_name="regen-too-long",
                gpu="A100",
                script_path=self.script,
                output_dir=self.data_root / "too-long",
                batch_timeout_minutes=46.0,
                dry_run=True,
                repo_root=self.tmp_root,
                allowed_upload_roots=self.allowed_roots,
                allowed_output_root=self.data_root,
            )

        called = False

        def fail_if_called(*args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("dry-run must not invoke colab CLI")

        out_dir = self.data_root / "dry-run-ok"
        receipt = cd.run_managed_session(
            session_name="regen-dry-1",
            gpu="A100",
            high_mem=True,
            script_path=self.script,
            output_dir=out_dir,
            dry_run=True,
            repo_root=self.tmp_root,
            allowed_upload_roots=self.allowed_roots,
            allowed_output_root=self.data_root,
            runner=fail_if_called,
        )
        self.assertFalse(called)
        self.assertEqual(receipt["mode"], "dry_run")
        self.assertEqual(receipt["dispatch_status"], "planned")
        self.assertTrue((out_dir / "dispatch_receipt.json").is_file())


    def test_openfold3_notebook_aligns_version_checksum_and_list_manifest(self) -> None:
        nb_path = ROOT / "notebooks" / "openfold3-colab.ipynb"
        raw = nb_path.read_text(encoding="utf-8")
        doc = json.loads(raw)
        self.assertIn("openfold3==0.5.1", raw)
        self.assertNotIn("openfold3==0.4.2", raw)
        self.assertIn("of3-ob-2025-06-30-174k.pt", raw)
        self.assertIn("2_287_872_989", raw)
        self.assertIn("bd43301c011d5f87580d3e8b548658869433e4488399feb03035ba248f8e29e4", raw)
        self.assertIn("manifest.json", raw)
        self.assertIn("'files': file_entries", raw)
        self.assertIn("in_silico_or_synthetic_only", raw)
        self.assertIn("not_established_by_this_tool", raw)
        for idx, cell in enumerate(doc["cells"]):
            if cell.get("cell_type") == "code":
                self.assertEqual(cell.get("outputs", []), [], f"cell {idx} must have empty outputs")
                self.assertIsNone(cell.get("execution_count"), f"cell {idx} must have null execution_count")


    def test_structure_compare_injects_default_mmcif_occupancy(self) -> None:
        raw = (
            "data_structure\n"
            "#\n"
            "loop_\n"
            "_atom_site.group_PDB \n"
            "_atom_site.Cartn_x \n"
            "_atom_site.id \n"
            "ATOM 1.0 1\n"
            "HETATM 2.0 2\n"
            "#\n"
            "loop_\n"
            "_entity.id\n"
            "1\n"
        )
        patched = sc._inject_default_mmcif_occupancy(raw)
        self.assertIn("_atom_site.occupancy ", patched)
        self.assertIn("ATOM 1.0 1 1.00", patched)
        self.assertIn("HETATM 2.0 2 1.00", patched)
        # Subsequent loops outside _atom_site must stay untouched
        self.assertIn("_entity.id\n1\n", patched)
        # Idempotent when occupancy already exists
        self.assertEqual(sc._inject_default_mmcif_occupancy(patched), patched)


    def test_wave1_study_manifests_preserve_epistemic_boundaries_and_cu_ceiling(self) -> None:
        study_dir = ROOT / "studies" / "colab-wave1-complex-folding-2026-12-27"
        targets = json.loads((study_dir / "targets_manifest.json").read_text(encoding="utf-8"))
        scorecard = json.loads((study_dir / "wave1_scorecard.json").read_text(encoding="utf-8"))
        for doc in (targets, scorecard):
            eb = doc["epistemic_boundaries"]
            self.assertEqual(eb["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
            self.assertFalse(eb["confirmatory_claim_allowed"])
            self.assertFalse(eb["clinical_or_cosmetic_intervention_authorized"])
            self.assertEqual(eb["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(
            scorecard["models"]["openfold3"]["checkpoint"]["sha256"],
            "bd43301c011d5f87580d3e8b548658869433e4488399feb03035ba248f8e29e4",
        )
        self.assertTrue(scorecard["models"]["openfold3"]["checkpoint"]["verified_against_expected"])
        cu = scorecard["colab_cu_audit"]
        self.assertTrue(cu["within_ceiling"])
        self.assertLessEqual(cu["net_wave1_cu_spent"], 80.0)
        self.assertTrue(cu["all_allocated_sessions_stopped_cleanly"])
        for name, check in scorecard["local_manifest_verification"].items():
            self.assertTrue(check["structure_compare_verified"], f"Manifest check failed for {name}")


if __name__ == "__main__":
    unittest.main()
