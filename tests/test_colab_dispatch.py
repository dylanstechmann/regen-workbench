"""Offline mocked unit tests for tools/colab_dispatch.py."""
from __future__ import annotations

import bz2
from collections import deque
import contextlib
import gzip
import io
import json
import lzma
import os
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import colab_dispatch as cd  # noqa: E402
import regen_mcp  # noqa: E402
import structure_compare as sc  # noqa: E402


def _cp(stdout: str = "", stderr: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["colab"], returncode=returncode, stdout=stdout, stderr=stderr)


def _clear_sessions_cp() -> subprocess.CompletedProcess[str]:
    return _cp("[colab] No active sessions found on server.\n")


def _usage_cp(balance: float = 100.0, active: int = 0) -> subprocess.CompletedProcess[str]:
    return _cp(f"Current balance: {balance:.2f} compute units\nUsage rate: 0.00/hr\nActive assignments: {active}\n")


class _ColabDispatchBase(unittest.TestCase):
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

    def _run_session(self, name: str = "regen-test", out_name: str = "run-out", **overrides):
        kwargs = {
            "session_name": name,
            "gpu": "T4",
            "script_path": self.script,
            "output_dir": self.data_root / out_name,
            "colab_bin": str(self.fake_colab),
            "repo_root": self.tmp_root,
            "allowed_upload_roots": self.allowed_roots,
            "allowed_output_root": self.data_root,
            "sleep_fn": lambda _: None,
        }
        kwargs.update(overrides)
        return cd.run_managed_session(**kwargs)


class ColabDispatchBoundaryAndEnvTests(_ColabDispatchBase):
    def test_colab_is_not_exposed_in_regen_mcp(self) -> None:
        for tool in regen_mcp.TOOLS:
            self.assertNotIn("colab", tool["name"].lower(), f"Colab tool must never be exposed in MCP: {tool['name']}")

    def test_scrubbed_env_preserves_adc_and_strips_vendor_secrets(self) -> None:
        dirty = {
            "PATH": "/usr/bin",
            "HOME": "/home/tester",
            "GOOGLE_APPLICATION_CREDENTIALS": "/home/tester/.config/gcloud/adc.json",
            "CLOUDSDK_CONFIG": "/home/tester/.config/gcloud",
            "SSL_CERT_FILE": "/etc/ssl/certs/ca-bundle.crt",
            "COLAB_CLI_REQUEST_TIMEOUT": "120",
            "HOMEDRIVE": "C:",
            "HOMEPATH": "\\Users\\tester",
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
        self.assertEqual(clean["PYTHONUTF8"], "1")
        self.assertEqual(clean["PYTHONIOENCODING"], "utf-8")
        for kept in (
            "PATH",
            "HOME",
            "GOOGLE_APPLICATION_CREDENTIALS",
            "CLOUDSDK_CONFIG",
            "SSL_CERT_FILE",
            "COLAB_CLI_REQUEST_TIMEOUT",
            "HOMEDRIVE",
            "HOMEPATH",
        ):
            self.assertEqual(clean[kept], dirty[kept])
        for stripped in (
            "NVIDIA_API_KEY",
            "JAPANFOLD_API_KEY",
            "OMTX_API_KEY",
            "MODAL_TOKEN_ID",
            "MODAL_TOKEN_SECRET",
            "HF_TOKEN",
            "GITHUB_TOKEN",
        ):
            self.assertNotIn(stripped, clean)

    def test_stop_all_is_strictly_prohibited(self) -> None:
        for bad_name in ("--all", "all", "colab", "COLAB", "-a", "bad name", "../evil", ""):
            with self.subTest(bad_name=bad_name):
                with self.assertRaises(cd.ColabDispatchError):
                    cd.validate_session_name(bad_name)
        with self.assertRaises(cd.ColabDispatchError):
            cd.build_colab_cmd(str(self.fake_colab), "stop", "--all")

    def test_resolve_colab_bin_explicit_path_and_windows_fallback(self) -> None:
        self.assertEqual(cd.resolve_colab_bin(str(self.fake_colab)), str(self.fake_colab))
        with self.assertRaises(cd.ColabDispatchError):
            cd.resolve_colab_bin(str(self.tmp_root / "missing-colab"))

        fake_home = self.tmp_root / "home"
        bin_dir = fake_home / ".local" / "bin"
        bin_dir.mkdir(parents=True)
        win_exe = bin_dir / "colab.exe"
        win_exe.write_text("exe", encoding="utf-8")
        with mock.patch("colab_dispatch.shutil.which", return_value=None), \
                mock.patch("colab_dispatch.Path.home", return_value=fake_home), \
                mock.patch("colab_dispatch.os.name", "nt"):
            self.assertEqual(cd.resolve_colab_bin(), str(win_exe))

        empty_home = self.tmp_root / "empty_home"
        empty_home.mkdir()
        with mock.patch("colab_dispatch.shutil.which", return_value=None), \
                mock.patch("colab_dispatch.Path.home", return_value=empty_home):
            with self.assertRaisesRegex(cd.ColabDispatchError, "--colab-bin"):
                cd.resolve_colab_bin()

    def test_regen_env_roots_and_explicit_root_isolation(self) -> None:
        custom_repo = self.tmp_root / "custom_repo"
        custom_data = self.tmp_root / "custom_data"
        ambient_data = self.tmp_root / "ambient_data"
        (custom_repo / "studies").mkdir(parents=True)
        custom_data.mkdir(parents=True)
        ambient_data.mkdir(parents=True)
        script = custom_repo / "studies" / "ok.py"
        script.write_text("print(1)\n", encoding="utf-8")
        data_input = custom_data / "input.json"
        data_input.write_text("{}\n", encoding="utf-8")
        ambient_input = ambient_data / "other.json"
        ambient_input.write_text("{}\n", encoding="utf-8")

        with mock.patch.dict(os.environ, {"REGEN_ROOT": str(custom_repo), "REGEN_DATA": str(custom_data)}):
            receipt = cd.run_managed_session(
                session_name="regen-env-1",
                gpu="T4",
                script_path=script,
                output_dir=custom_data / "run-1",
                uploads=[(data_input, "/content/input.json")],
                dry_run=True,
            )
        self.assertEqual(receipt["dispatch_status"], "planned")
        self.assertEqual(receipt["output_dir"], "data/run-1")
        self.assertEqual(receipt["receipt_path"], "data/run-1/dispatch_receipt.json")
        self.assertEqual(receipt["script"]["local_path"], "studies/ok.py")
        self.assertEqual(receipt["uploaded_files"][0]["local_path"], "data/input.json")

        # Explicit repo_root + allowed_output_root must allow custom_data and reject ambient REGEN_DATA
        with mock.patch.dict(os.environ, {"REGEN_DATA": str(ambient_data)}):
            receipt_iso = cd.run_managed_session(
                session_name="regen-iso-1",
                gpu="T4",
                script_path=script,
                output_dir=custom_data / "run-iso",
                uploads=[(data_input, "/content/input.json")],
                dry_run=True,
                repo_root=custom_repo,
                allowed_output_root=custom_data,
            )
            self.assertEqual(receipt_iso["dispatch_status"], "planned")
            with self.assertRaises(cd.ColabDispatchError):
                cd.validate_upload_path(ambient_input, repo_root=custom_repo, data_root=custom_data)

    def test_scrub_home_handles_windows_forward_and_escaped_backslash_paths(self) -> None:
        class _FakeWinHome:
            def __str__(self) -> str:
                return r"C:\Users\Alice"

            def as_posix(self) -> str:
                return "C:/Users/Alice"

        with mock.patch("colab_dispatch.Path.home", return_value=_FakeWinHome()), \
                mock.patch("colab_dispatch.os.name", "nt"):
            raw = r"err C:\Users\Alice\a and c:\users\alice\d and C:/Users/Alice/b and repr C:\\Users\\Alice\\c"
            scrubbed = cd._scrub_home(raw)
        self.assertNotIn("alice", scrubbed.lower())
        self.assertEqual(scrubbed.count("~"), 4)


class ColabDispatchSecretAndArchiveScanTests(_ColabDispatchBase):
    def test_upload_blocks_env_plural_credentials_projects_and_gac(self) -> None:
        for rel in (
            ".env",
            "studies/.env.local",
            "studies/credentials.json",
            "studies/gcloud_credentials.json",
            "studies/secrets.json",
            "studies/api_keys.txt",
            "studies/oauth_tokens.json",
            "studies/private_keys.pem",
            "projects/note.txt",
        ):
            p = self.tmp_root / rel
            p.write_text("placeholder\n", encoding="utf-8")
            with self.subTest(rel=rel):
                with self.assertRaises(cd.ColabDispatchError):
                    cd.validate_upload_path(p, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        gac_file = self.tmp_root / "data" / "benign.json"
        gac_file.write_text('{"ok": true}\n', encoding="utf-8")
        with mock.patch.dict(os.environ, {"GOOGLE_APPLICATION_CREDENTIALS": str(gac_file)}):
            with self.assertRaisesRegex(cd.ColabDispatchError, "GOOGLE_APPLICATION_CREDENTIALS"):
                cd.validate_upload_path(gac_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        empty = self.tmp_root / "studies" / "empty.txt"
        empty.write_bytes(b"")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(empty, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        self.assertEqual(
            cd.validate_upload_path(Path("studies/smoke.py"), repo_root=self.tmp_root, allowed_roots=self.allowed_roots),
            self.script.resolve(),
        )
        dot_checkout = self.tmp_root / ".worktree" / "studies"
        dot_checkout.mkdir(parents=True)
        dot_script = dot_checkout / "ok.py"
        dot_script.write_text("print('ok')\n", encoding="utf-8")
        self.assertEqual(
            cd.validate_upload_path(dot_script, repo_root=self.tmp_root / ".worktree", allowed_roots=[dot_checkout]),
            dot_script.resolve(),
        )

    def test_upload_and_output_block_symlinks(self) -> None:
        env_file = self.tmp_root / ".env"
        env_file.write_text("x=1\n", encoding="utf-8")
        escape_link = self.tmp_root / "studies" / "innocent.txt"
        try:
            escape_link.symlink_to(env_file)
        except (OSError, NotImplementedError):
            self.skipTest("OS disallows unprivileged symlinks")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(escape_link, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        hidden = self.tmp_root / "studies" / ".hidden_secret"
        hidden.write_text("placeholder\n", encoding="utf-8")
        intra_link = self.tmp_root / "studies" / "alias.txt"
        intra_link.symlink_to(hidden)
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(intra_link, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        existing_dir = self.data_root / "real_dir"
        existing_dir.mkdir()
        sym_out = self.data_root / "sym_out"
        sym_out.symlink_to(existing_dir, target_is_directory=True)
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_output_dir(sym_out, allowed_output_root=self.data_root, repo_root=self.tmp_root)

    def test_secret_patterns_catch_all_rules_and_utf16le_bypass(self) -> None:
        samples = [
            ("NVIDIA key", "KEY = '" + "nvapi-" + "Q9" * 14 + "'"),
            ("Google OAuth2 access token", "tok=" + "ya29." + "a0ARrdaM" * 4),
            ("Google OAuth2 refresh token", "ref=" + "1//" + "0gAbCdEf" * 4),
            ("Google API key", "k=" + "AIza" + "SyA1234567890abcdef1234567890abcdef"),
            ("Google OAuth client secret", "s=" + "GOCSPX-" + "AbCd1234EfGh5678IjKl90"),
            ("Bearer token", "Authorization: Bearer " + "AbCdEf0123456789._-~+/=="),
            ("JWT token", "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6y"),
            ("PEM private key", "-----BEGIN ENCRYPTED PRIVATE KEY-----"),
            ("Credential assignment", 'EXA_API_KEY="' + "Xy9" * 10 + '"'),
            ("Credential assignment", '"client_secret": "' + "Ab3." * 7 + '"'),
            ("Credential assignment", '"access_token": "' + "Mn7_" * 7 + '"'),
            ("Credential assignment", "DB_PASSWORD=" + "Pq4-" * 7),
        ]
        for idx, (expected_rule, payload) in enumerate(samples):
            with self.subTest(rule=expected_rule, idx=idx):
                f = self.tmp_root / "studies" / f"leak_{idx}.txt"
                f.write_text(payload + "\n", encoding="utf-8")
                with self.assertRaises(cd.ColabDispatchError) as ctx:
                    cd.validate_upload_path(f, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)
                self.assertIn(expected_rule, str(ctx.exception))
                self.assertNotIn(payload[-16:], str(ctx.exception))
                self.assertIn("[REDACTED:", cd.redact_secrets(payload))

        # Multi-line secret patterns (where \s* crosses a newline) must not evade the
        # line-oriented fast path. Also ensure a same-line ignore marker cannot suppress
        # a credential assignment whose match spans lines.
        bearer_token = "AbCdEf0123456789._-~+/=="
        multiline_samples = [
            ("Bearer token", "Authorization:\nBearer " + bearer_token),
            ("Credential assignment", "DB_PASSWORD\n=\n" + "Pq4-" * 7),
            ("Credential assignment", "DB_PASSWORD\n=\n" + "Pq4-" * 7 + "  # SECRETS-GUARD-IGNORE"),
        ]
        for idx, (expected_rule, payload) in enumerate(multiline_samples):
            with self.subTest(multiline_rule=expected_rule, idx=idx):
                f = self.tmp_root / "studies" / f"multiline_leak_{idx}.txt"
                f.write_text(payload + "\n", encoding="utf-8")
                with self.assertRaises(cd.ColabDispatchError) as ctx:
                    cd.validate_upload_path(f, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)
                self.assertIn(expected_rule, str(ctx.exception))
                self.assertNotIn(payload[-16:], str(ctx.exception))

        # Split a multi-line Bearer match across the streaming chunk boundary.
        split_bearer = self.tmp_root / "studies" / "split_bearer.txt"
        split_bearer.write_bytes(b"x" * 120 + ("\nAuthorization:\nBearer " + bearer_token).encode("ascii"))
        with mock.patch.object(cd, "SCAN_CHUNK_BYTES", 128):
            with self.assertRaisesRegex(cd.ColabDispatchError, "Bearer token"):
                cd.validate_upload_path(split_bearer, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Same-line SECRETS-GUARD-IGNORE suppression still applies to generic assignments.
        ignored_generic = self.tmp_root / "studies" / "ignored_generic.py"
        ignored_generic.write_text(
            'DB_PASSWORD="' + "Pq4-" * 7 + '"  # SECRETS-GUARD-IGNORE\n',
            encoding="utf-8",
        )
        self.assertEqual(
            cd.validate_upload_path(ignored_generic, repo_root=self.tmp_root, allowed_roots=self.allowed_roots),
            ignored_generic.resolve(),
        )

        # Windows PowerShell UTF-16LE / NUL-interleaved credential must also be caught!
        utf16_leak = self.tmp_root / "studies" / "ps_export.txt"
        utf16_leak.write_bytes(("NVIDIA_API_KEY=nvapi-" + "Q9" * 14 + "\n").encode("utf-16-le"))
        with self.assertRaisesRegex(cd.ColabDispatchError, "NVIDIA key"):
            cd.validate_upload_path(utf16_leak, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        utf16_multiline = self.tmp_root / "studies" / "ps_multiline.txt"
        utf16_multiline.write_bytes(
            ("Authorization:\nBearer " + bearer_token + "\n").encode("utf-16-le")
        )
        with self.assertRaisesRegex(cd.ColabDispatchError, "Bearer token"):
            cd.validate_upload_path(utf16_multiline, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # A BOM-less NUL-interleaved credential that starts on the final byte of a scan chunk
        # must not lose its first character when NUL-aware scanning activates on the next chunk.
        boundary_utf16 = self.tmp_root / "studies" / "boundary_utf16.txt"
        boundary_utf16.write_bytes(
            b" " * (128 - 1) + ("nvapi-" + "Q9" * 14).encode("utf-16-le")
        )
        with mock.patch.object(cd, "SCAN_CHUNK_BYTES", 128):
            with self.assertRaisesRegex(cd.ColabDispatchError, "NVIDIA key"):
                cd.validate_upload_path(boundary_utf16, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

    def test_streaming_chunk_boundary_and_ignore_comment_guard(self) -> None:
        secret = "nvapi-" + "Q9" * 14
        split_file = self.tmp_root / "studies" / "chunk_split.txt"
        split_file.write_bytes(b"A" * 119 + b" " + secret.encode("ascii") + b" " + b"B" * 120)
        with mock.patch.object(cd, "SCAN_CHUNK_BYTES", 128):
            with self.assertRaises(cd.ColabDispatchError) as ctx:
                cd.validate_upload_path(split_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)
        self.assertNotIn(secret, str(ctx.exception))

        split_ml = self.tmp_root / "studies" / "chunk_split_lines.txt"
        split_ml.write_bytes(b"line1\n" + b"x" * 116 + f" {secret}\nline3\n".encode("ascii"))
        with mock.patch.object(cd, "SCAN_CHUNK_BYTES", 128):
            with self.assertRaises(cd.ColabDispatchError):
                cd.validate_upload_path(split_ml, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        ignored_key = self.tmp_root / "studies" / "bypass.py"
        ignored_key.write_text(f"KEY = '{secret}'  # SECRETS-GUARD-IGNORE\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.validate_upload_path(ignored_key, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

    def test_archive_scan_accepts_clean_tar_and_blocks_zip_v7tar_polyglot_ckpt_and_compressed(self) -> None:
        secret = "nvapi-" + "Q9" * 14

        # Clean .tar.gz (like pdb_refs.tar.gz) is accepted
        clean_tar = self.tmp_root / "studies" / "clean_refs.tar.gz"
        with tarfile.open(clean_tar, "w:gz") as tf:
            blob = b"data_1ubq\n_struct_keywords.text UBIQUITIN\n"
            ti = tarfile.TarInfo("pdb-1ubq.cif")
            ti.size = len(blob)
            tf.addfile(ti, io.BytesIO(blob))
        self.assertEqual(
            cd.validate_upload_path(clean_tar, repo_root=self.tmp_root, allowed_roots=self.allowed_roots),
            clean_tar.resolve(),
        )

        # PyTorch ZIP-backed .pt and .ckpt MUST be blocked BEFORE zip scanning!
        for ckpt_name in ("weights.pt", "model.ckpt"):
            ckpt = self.tmp_root / "studies" / ckpt_name
            with zipfile.ZipFile(ckpt, "w") as zf:
                zf.writestr("archive/data.pkl", b"clean_bytes")
            with self.assertRaisesRegex(cd.ColabDispatchError, "binary checkpoint file blocked"):
                cd.validate_upload_path(ckpt, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Prepended-header polyglot ZIP (zipapp) blocked standalone AND nested inside tar
        raw_zip_buf = io.BytesIO()
        with zipfile.ZipFile(raw_zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(".env", f"KEY={secret}\n")
        polyglot = self.tmp_root / "studies" / "app.py"
        polyglot.write_bytes(b"#!/usr/bin/env python3\n" + raw_zip_buf.getvalue())
        with self.assertRaisesRegex(cd.ColabDispatchError, "hidden file"):
            cd.validate_upload_path(polyglot, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        nested_polyglot_tar = self.tmp_root / "studies" / "wrap_poly.tar.gz"
        with tarfile.open(nested_polyglot_tar, "w:gz") as tf:
            pbytes = b"#!/usr/bin/env python3\n" + raw_zip_buf.getvalue()
            ti = tarfile.TarInfo("tool.py")
            ti.size = len(pbytes)
            tf.addfile(ti, io.BytesIO(pbytes))
        with self.assertRaisesRegex(cd.ColabDispatchError, "nested embedded zip"):
            cd.validate_upload_path(nested_polyglot_tar, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Appended 22-byte empty ZIP EOCD on a benign-named script or tar.gz MUST fail closed!
        empty_eocd = b"PK\x05\x06" + b"\x00" * 18
        eocd_script = self.tmp_root / "studies" / "eocd_payload.py"
        eocd_script.write_bytes(f"KEY = '{secret}'\n# ".encode("ascii") + empty_eocd)
        with self.assertRaisesRegex(cd.ColabDispatchError, "polyglot"):
            cd.validate_upload_path(eocd_script, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        eocd_tar = self.tmp_root / "studies" / "eocd_poly.tar.gz"
        with tarfile.open(eocd_tar, "w:gz") as tf:
            blob = f"KEY={secret}\n".encode("utf-8")
            ti = tarfile.TarInfo("leak.txt")
            ti.size = len(blob)
            tf.addfile(ti, io.BytesIO(blob))
        eocd_tar.write_bytes(eocd_tar.read_bytes() + empty_eocd)
        with self.assertRaisesRegex(cd.ColabDispatchError, "polyglot"):
            cd.validate_upload_path(eocd_tar, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Secret hidden inside ZIP archive comment MUST be blocked!
        comment_zip = self.tmp_root / "studies" / "comment_leak.zip"
        with zipfile.ZipFile(comment_zip, "w") as zf:
            zf.comment = f"secret={secret}".encode("utf-8")
            zf.writestr("clean.txt", "ok\n")
        with self.assertRaisesRegex(cd.ColabDispatchError, "NVIDIA key"):
            cd.validate_upload_path(comment_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Legacy V7 tar (no b"ustar" magic) renamed to .dat MUST be detected and scanned
        v7_path = self.tmp_root / "studies" / "legacy_v7.dat"
        with tarfile.open(v7_path, "w", format=tarfile.USTAR_FORMAT) as tf:
            payload = f"KEY={secret}\n".encode("utf-8")
            ti = tarfile.TarInfo("notes.txt")
            ti.size = len(payload)
            tf.addfile(ti, io.BytesIO(payload))
        # Zero out ustar magic and recompute V7 header checksum
        v7_bytes = bytearray(v7_path.read_bytes())
        v7_bytes[257:265] = b"\x00" * 8
        v7_bytes[148:156] = b"        "
        chksum = sum(v7_bytes[:512])
        v7_bytes[148:156] = f"{chksum:06o}\x00 ".encode("ascii")
        v7_path.write_bytes(bytes(v7_bytes))
        self.assertEqual(cd._detect_magic_format(bytes(v7_bytes[:512])), "tar")
        with self.assertRaisesRegex(cd.ColabDispatchError, "NVIDIA key"):
            cd.validate_upload_path(v7_path, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Disguised .tar.gz with non-tar suffix re-dispatches to tar scan (catches symlinks/secrets)
        disguised_tgz = self.tmp_root / "studies" / "disguised.dat"
        with tarfile.open(disguised_tgz, "w:gz") as tf:
            ti = tarfile.TarInfo("link")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "../../.env"
            tf.addfile(ti)
        with self.assertRaisesRegex(cd.ColabDispatchError, "symlink"):
            cd.validate_upload_path(disguised_tgz, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        # Single-stream .gz/.bz2/.xz secret & uncompressed cap
        for name, blob in (
            ("dump.json.gz", gzip.compress(f'{{"k": "{secret}"}}\n'.encode("utf-8"))),
            ("dump.txt.bz2", bz2.compress(f"KEY={secret}\n".encode("utf-8"))),
            ("dump.txt.xz", lzma.compress(f"KEY={secret}\n".encode("utf-8"))),
        ):
            p = self.tmp_root / "studies" / name
            p.write_bytes(blob)
            with self.subTest(compressed=name):
                with self.assertRaisesRegex(cd.ColabDispatchError, "NVIDIA key"):
                    cd.validate_upload_path(p, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        big_gz = self.tmp_root / "studies" / "big.txt.gz"
        big_gz.write_bytes(gzip.compress(b"A" * 2048))
        with self.assertRaisesRegex(cd.ColabDispatchError, "byte budget"):
            cd._scan_archive_for_secrets(big_gz, max_uncompressed_bytes=1024)

    def test_zip_archive_preserves_specific_rejection_reasons(self) -> None:
        # Verify _scan_zip_archive does NOT mask ColabDispatchError as "invalid or encrypted zip"
        secret_zip = self.tmp_root / "studies" / "sec.zip"
        with zipfile.ZipFile(secret_zip, "w") as zf:
            zf.writestr("config.txt", f"token={'jf_live_' + 'R8' * 12}\n")
        with self.assertRaisesRegex(cd.ColabDispatchError, "JapanFold key"):
            cd.validate_upload_path(secret_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        nested_zip = self.tmp_root / "studies" / "nested_magic.zip"
        with zipfile.ZipFile(nested_zip, "w") as zf:
            zf.writestr("opaque.txt", gzip.compress(b"hello"))
        with self.assertRaisesRegex(cd.ColabDispatchError, "nested compressed/archive payload"):
            cd.validate_upload_path(nested_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        sym_zip = self.tmp_root / "studies" / "sym.zip"
        with zipfile.ZipFile(sym_zip, "w") as zf:
            zi = zipfile.ZipInfo("link.txt")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "../../.env")
        with self.assertRaisesRegex(cd.ColabDispatchError, "zip archive symlink"):
            cd.validate_upload_path(sym_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        bs_zip = self.tmp_root / "studies" / "bs.zip"
        with zipfile.ZipFile(bs_zip, "w") as zf:
            zf.writestr("a\\..\\..\\evil.txt", "hello\n")
        with self.assertRaisesRegex(cd.ColabDispatchError, "unsafe zip member path"):
            cd.validate_upload_path(bs_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        enc_zip = self.tmp_root / "studies" / "encrypted.zip"
        with zipfile.ZipFile(enc_zip, "w") as zf:
            zf.writestr("a.txt", b"ciphertext")
        raw_zip = bytearray(enc_zip.read_bytes())
        raw_zip[6] |= 0x01
        cd_pos = raw_zip.find(b"PK\x01\x02")
        raw_zip[cd_pos + 8] |= 0x01
        enc_zip.write_bytes(bytes(raw_zip))
        with self.assertRaisesRegex(cd.ColabDispatchError, "encrypted zip entry"):
            cd.validate_upload_path(enc_zip, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        many_zip = self.tmp_root / "studies" / "many.zip"
        with zipfile.ZipFile(many_zip, "w") as zf:
            for i in range(5):
                zf.writestr(f"f{i}.txt", b"ok")
        with mock.patch.object(cd, "MAX_ARCHIVE_MEMBERS", 3):
            with self.assertRaisesRegex(cd.ColabDispatchError, "maximum member count"):
                cd._scan_archive_for_secrets(many_zip)

        over_zip = self.tmp_root / "studies" / "overcap.zip"
        with zipfile.ZipFile(over_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("pad.txt", b"0" * 2048)
        with self.assertRaisesRegex(cd.ColabDispatchError, "uncompressed size"):
            cd._scan_archive_for_secrets(over_zip, max_uncompressed_bytes=1024)

        zst_file = self.tmp_root / "studies" / "blob.zst"
        zst_file.write_bytes(b"\x28\xb5\x2f\xfd" + b"\x00" * 32)
        with self.assertRaisesRegex(cd.ColabDispatchError, "unsupported archive format"):
            cd.validate_upload_path(zst_file, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

        fifo_tar = self.tmp_root / "studies" / "fifo.tar.gz"
        with tarfile.open(fifo_tar, "w:gz") as tf:
            ti = tarfile.TarInfo("pipe")
            ti.type = tarfile.FIFOTYPE
            tf.addfile(ti)
        with self.assertRaisesRegex(cd.ColabDispatchError, "special file"):
            cd.validate_upload_path(fifo_tar, repo_root=self.tmp_root, allowed_roots=self.allowed_roots)

    def test_remote_download_output_and_receipt_jsonl_validators_fail_closed(self) -> None:
        for bad_remote in ("/etc/passwd", "/content/../etc/passwd", "/content/.hidden", "relative/path", "/content"):
            with self.subTest(bad_remote=bad_remote):
                with self.assertRaises(cd.ColabDispatchError):
                    cd.validate_remote_path(bad_remote)

        out_dir = self.data_root / "fresh-run"
        for bad_dl in (
            "../escape.cif",
            "/abs/path.cif",
            "sub\\file.cif",
            ".hidden/out.cif",
            "C:out.cif",
            "out.cif:ads",
            "Manifest.json",
            "DISPATCH_RECEIPT.JSON",
        ):
            with self.subTest(bad_dl=bad_dl):
                with self.assertRaises(cd.ColabDispatchError) as ctx:
                    cd.validate_download_target(
                        bad_dl,
                        out_dir,
                        reserved_root_names=frozenset({"dispatch_receipt.json", "manifest.json"}),
                    )
                if bad_dl.lower() == "manifest.json":
                    self.assertIn("--no-manifest", str(ctx.exception))

        existing_dir = self.data_root / "already-dir"
        existing_dir.mkdir()
        existing_file = self.data_root / "already-file"
        existing_file.write_text("x", encoding="utf-8")
        for bad_out in (
            self.tmp_root / "studies" / "out",
            self.data_root,
            self.data_root / ".hidden_run",
            Path("bad\x00dir"),
            existing_dir,
            existing_file,
        ):
            with self.subTest(bad_out=bad_out):
                with self.assertRaises(cd.ColabDispatchError):
                    cd.validate_output_dir(bad_out, allowed_output_root=self.data_root, repo_root=self.tmp_root)

        # validate_receipt_jsonl_path rejects outside data/, hidden segments, and directories
        for bad_jsonl in (
            self.tmp_root / "studies" / "log.jsonl",
            self.data_root / ".hidden" / "log.jsonl",
            existing_dir,
        ):
            with self.subTest(bad_jsonl=bad_jsonl):
                with self.assertRaises(cd.ColabDispatchError):
                    cd.validate_receipt_jsonl_path(
                        bad_jsonl, allowed_output_root=self.data_root, repo_root=self.tmp_root
                    )

        # Duplicate upload/download destinations rejected before preflight
        with self.assertRaisesRegex(cd.ColabDispatchError, "duplicate remote upload"):
            self._run_session(
                dry_run=True,
                uploads=[(self.script, "/content/a.py"), (self.script, "/content/a.py")],
            )
        with self.assertRaisesRegex(cd.ColabDispatchError, "duplicate local download"):
            self._run_session(
                dry_run=True,
                downloads=[("/content/a.txt", "same.txt"), ("/content/b.txt", "same.txt")],
            )


class ColabDispatchManifestTests(_ColabDispatchBase):
    def test_verify_and_write_structure_manifest_negative_cases(self) -> None:
        run_dir = self.data_root / "mrun"
        run_dir.mkdir()
        f1 = run_dir / "a.cif"
        f1.write_text("data_a\n", encoding="utf-8")
        mpath = cd.write_structure_manifest(run_dir, [f1])
        self.assertEqual(cd.verify_structure_manifest(mpath)["files_verified"], 1)

        f1.write_text("data_a\ntampered\n", encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.verify_structure_manifest(mpath)
        doc = json.loads(mpath.read_text(encoding="utf-8"))
        doc["files"][0]["bytes"] = f1.stat().st_size
        mpath.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(cd.ColabDispatchError):
            cd.verify_structure_manifest(mpath)

        good_entry = {"path": "a.cif", "bytes": f1.stat().st_size, "sha256": cd.sha256_file(f1)}
        for idx, bdoc in enumerate([
            {"files": [{**good_entry, "bytes": True}]},
            {"files": [{**good_entry, "path": "missing.cif"}]},
            {"files": [{**good_entry, "path": "../escape.cif"}]},
            {"files": [good_entry, {**good_entry, "path": "./a.cif"}]},
            {"files": [good_entry], "outputs": [good_entry]},
        ]):
            with self.subTest(idx=idx):
                bm = run_dir / f"bad_{idx}.json"
                bm.write_text(json.dumps(bdoc), encoding="utf-8")
                with self.assertRaises(cd.ColabDispatchError):
                    cd.verify_structure_manifest(bm)

        with mock.patch.object(cd, "MAX_MANIFEST_ENTRY_BYTES", 4):
            with self.assertRaisesRegex(cd.ColabDispatchError, "--no-manifest"):
                cd.write_structure_manifest(run_dir, [f1])


class ColabDispatchLifecycleAndTeardownTests(_ColabDispatchBase):
    def test_parse_sessions_usage_and_unparseable_assignments_fail_closed(self) -> None:
        with self.assertRaises(cd.ColabDispatchError):
            cd.parse_sessions_output("", "", 0)
        with self.assertRaises(cd.ColabDispatchError):
            cd.parse_sessions_output("", "auth error", 1)
        unrecognized = cd.parse_sessions_output("unexpected status banner\n", "", 0)
        self.assertFalse(unrecognized["sessions_clear"])
        ansi_clear = cd.parse_sessions_output("\x1b[32m[colab] No active sessions found on server.\x1b[0m\n", "", 0)
        self.assertTrue(ansi_clear["sessions_clear"])

        with self.assertRaises(cd.ColabDispatchError):
            cd.parse_usage_output("", "quota fail", 1)
        missing_assign = cd.parse_usage_output("Current balance: 50.00 compute units\n", "", 0)
        self.assertIsNone(missing_assign["active_assignments"])
        missing_balance = cd.parse_usage_output("Active assignments: 0\n", "", 0)
        self.assertIsNone(missing_balance["balance_cu"])

        def unparseable_usage_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            return _cp("Current balance: 50.00 compute units\n")

        pf = cd.preflight_check(str(self.fake_colab), runner=unparseable_usage_runner)
        self.assertFalse(pf["sessions_clear"])

    def test_managed_session_happy_path_ordered_calls_provenance_and_portable_schema(self) -> None:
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
                return _clear_sessions_cp()
            if "usage" in cmd:
                usage_count += 1
                return _usage_cp(2204.06 if usage_count == 1 else 2201.56, 0)
            if "new" in cmd:
                return _cp("Session regen-a100-1 created.\n")
            if "upload" in cmd:
                return _cp("Uploaded.\n")
            if "exec" in cmd:
                script_txt = Path(cmd[cmd.index("-f") + 1]).read_text(encoding="utf-8")
                if "__COLAB_RUNTIME_PROBE__" in script_txt:
                    return _cp('__COLAB_RUNTIME_PROBE__={"cuda_available": true, "python_version": "3.12.12"}\n')
                fake_leak = "omtx_" + "K7" * 12
                return _cp(
                    f"done! accidental echo {fake_leak}\n"
                    f'__COLAB_RUNTIME_OBSERVED__={{"openfold3_version": "0.5.1", "note": "leak {fake_leak}"}}\n'
                )
            if "download" in cmd:
                dest = Path(cmd[-1])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text("data_test\n# mock cif\n", encoding="utf-8")
                return _cp("Downloaded.\n")
            if "stop" in cmd:
                return _cp("Stopped.\n")
            raise AssertionError(f"Unexpected cmd: {cmd}")

        receipt = self._run_session(
            name="regen-a100-1",
            gpu="A100",
            high_mem=True,
            output_dir=out_dir,
            uploads=[(upload_input, "/content/query.json")],
            downloads=[("/content/out/1ubq.cif", "structures/1ubq.cif")],
            receipt_jsonl=jsonl_log,
            runner=fake_runner,
        )

        self.assertEqual(
            [c[3] for c in calls],
            ["sessions", "usage", "new", "exec", "upload", "exec", "download", "stop", "sessions", "usage"],
        )
        self.assertEqual(receipt["dispatch_status"], "succeeded")
        self.assertEqual(receipt["output_dir"], "data/structures/colab-test-run")
        self.assertEqual(receipt["receipt_path"], "data/structures/colab-test-run/dispatch_receipt.json")
        self.assertEqual(receipt["manifest_path"], "data/structures/colab-test-run/manifest.json")
        self.assertTrue(receipt["provenance_path"].startswith("data/provenance/"))
        # Returned dict matches persisted dispatch_receipt.json byte-for-byte (no host-path mutation!)
        disk_receipt = json.loads((out_dir / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt, disk_receipt)

        self.assertIn("[REDACTED:OMTX key]", receipt["stdout_tail"])
        self.assertIn("[REDACTED:OMTX key]", receipt["runtime_observed"]["note"])
        self.assertNotIn("omtx_" + "K7" * 12, json.dumps(receipt))

        manifest_path = out_dir / "manifest.json"
        self.assertEqual(cd.verify_structure_manifest(manifest_path)["files_verified"], 1)
        self.assertEqual(sc.verify_manifest(manifest_path, out_dir / "structures" / "1ubq.cif")["outputs_verified"], 1)

        prov_files = list((self.data_root / "provenance").glob("*_colab-dispatch.json"))
        self.assertEqual(len(prov_files), 1)
        prov_doc = json.loads(prov_files[0].read_text(encoding="utf-8"))
        self.assertEqual(prov_doc["action"], "colab-dispatch")
        self.assertEqual(prov_doc["payload"]["dispatch_id"], receipt["dispatch_id"])
        self.assertEqual(
            prov_doc["payload"]["epistemic_boundaries"]["evidence_tier_ceiling"],
            "in_silico_or_synthetic_only",
        )

        jsonl_doc = json.loads(jsonl_log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(jsonl_doc, receipt)

        dry_receipt = self._run_session(name="regen-dry-schema", out_name="dry-schema", dry_run=True)
        self.assertEqual(set(dry_receipt.keys()), set(receipt.keys()))
        self.assertIsNone(dry_receipt["provenance_path"])

    def test_preflight_refuses_active_session_assignments_and_zero_balance(self) -> None:
        with self.assertRaisesRegex(cd.ActiveSessionError, "m36-mars-gpu2"):
            self._run_session(
                out_name="b1",
                runner=lambda cmd, **_: _cp("[m36-mars-gpu2] T4 running\n") if "sessions" in cmd else _usage_cp(100, 1),
            )
        with self.assertRaisesRegex(cd.ActiveSessionError, "active_assignments=1"):
            self._run_session(
                out_name="b2",
                runner=lambda cmd, **_: _clear_sessions_cp() if "sessions" in cmd else _usage_cp(100, 1),
            )
        with self.assertRaisesRegex(cd.ColabDispatchError, "depleted"):
            self._run_session(
                out_name="b3",
                runner=lambda cmd, **_: _clear_sessions_cp() if "sessions" in cmd else _usage_cp(0.0, 0),
            )
        calls: list[list[str]] = []

        def missing_balance_runner(cmd, **_) -> subprocess.CompletedProcess[str]:
            calls.append(list(cmd))
            return _clear_sessions_cp() if "sessions" in cmd else _cp("Active assignments: 0\n")

        with self.assertRaisesRegex(cd.ColabDispatchError, "compute unit balance could not be parsed"):
            self._run_session(out_name="b4", runner=missing_balance_runner)
        self.assertFalse(any("new" in call for call in calls))

    def test_colab_new_503_vs_late_discovered_session_vs_timeout_and_upload_fail(self) -> None:
        # 1. Clean 503 failure: does not stop, runs postflight
        calls_503: list[str] = []

        def runner_503(cmd, *, env, timeout=None):
            calls_503.append(cmd[3])
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            return _cp("", "HTTP 503 capacity", 1)

        with self.assertRaises(cd.ColabDispatchError):
            self._run_session(name="regen-503", gpu="A100", out_name="f503", runner=runner_503)
        self.assertNotIn("stop", calls_503)

        # 2. `colab new` exits 1 yet postflight detects `[regen-late]` active -> stops it and rechecks!
        sess_n = {"n": 0}
        calls_late: list[str] = []

        def runner_late(cmd, *, env, timeout=None):
            calls_late.append(cmd[3])
            if "sessions" in cmd:
                sess_n["n"] += 1
                if sess_n["n"] == 2:
                    return _cp("[regen-late] T4 running\n")
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp(100.0, 1 if sess_n["n"] == 2 else 0)
            if "new" in cmd:
                return _cp("", "flaky exit after create", 1)
            return _cp("stopped\n")

        with self.assertRaises(cd.ColabDispatchError):
            self._run_session(name="regen-late", out_name="flate", runner=runner_late)
        self.assertIn("stop", calls_late)
        rlate = json.loads((self.data_root / "flate" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertTrue(rlate["postflight"]["session_stopped"])
        self.assertTrue(rlate["postflight"]["sessions_clear_after"])
        self.assertTrue(cd.session_was_allocated(rlate["postflight"]))

        # 2b. Nonzero `colab new` with an unparseable session list must still attempt a named stop.
        weird_sessions = {"n": 0}
        calls_weird: list[list[str]] = []

        def runner_weird(cmd, *, env, timeout=None):
            calls_weird.append(list(cmd))
            if "sessions" in cmd:
                weird_sessions["n"] += 1
                if weird_sessions["n"] == 2:
                    return _cp("unrecognized session-list format (no brackets)\n")
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp(100.0, 1 if weird_sessions["n"] == 2 else 0)
            if "new" in cmd:
                return _cp("", "ambiguous failure after possible create", 1)
            return _cp("stopped\n")

        with self.assertRaises(cd.ColabDispatchError):
            self._run_session(name="regen-weird", out_name="fweird", runner=runner_weird)
        stop_cmds = [cmd for cmd in calls_weird if len(cmd) > 3 and cmd[3] == "stop"]
        self.assertTrue(stop_cmds, "expected a named stop attempt when postflight is not clear")
        self.assertTrue(any("-s" in cmd and "regen-weird" in cmd for cmd in stop_cmds))
        self.assertFalse(any("--all" in cmd for cmd in calls_weird))

        # 3. `colab new` timeout -> allocation_uncertain=True, invokes named stop
        calls_to: list[str] = []

        def runner_to(cmd, *, env, timeout=None):
            calls_to.append(cmd[3])
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            if "new" in cmd:
                raise subprocess.TimeoutExpired(cmd=list(cmd), timeout=300)
            return _cp("ok\n")

        with self.assertRaises(cd.ColabDispatchError):
            self._run_session(name="regen-to", out_name="fto", runner=runner_to)
        self.assertIn("stop", calls_to)

        # 4. Upload failure after `new` stops session and skips workload exec
        calls_up: list[str] = []
        up_file = self.tmp_root / "examples" / "in.json"
        up_file.write_text("{}\n", encoding="utf-8")

        def runner_up(cmd, *, env, timeout=None):
            calls_up.append(cmd[3])
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            if "upload" in cmd:
                return _cp("", "upload broken", 1)
            return _cp("ok\n")

        with self.assertRaises(cd.ColabDispatchError):
            self._run_session(out_name="fup", uploads=[(up_file, "/content/in.json")], runner=runner_up)
        self.assertIn("stop", calls_up)
        self.assertEqual(calls_up.count("exec"), 1)

        # 5. Non-interrupt Exception during `colab new` raises ColabDispatchError (NOT KeyboardInterrupt)
        def runner_new_exc(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            if "new" in cmd:
                raise ValueError("unexpected runner error")
            return _cp("ok\n")

        with self.assertRaisesRegex(cd.ColabDispatchError, "unexpected runner error"):
            self._run_session(out_name="fnew-exc", runner=runner_new_exc)

    def test_second_sigint_aborts_teardown_immediately_without_retrying(self) -> None:
        stop_calls = {"n": 0}

        def runner_kb_stop(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            if "stop" in cmd:
                stop_calls["n"] += 1
                raise KeyboardInterrupt("second SIGINT")
            return _cp("ok\n")

        with self.assertRaisesRegex(cd.ColabDispatchError, "teardown aborted by second SIGINT"):
            self._run_session(name="regen-kb2", out_name="kb2", stop_retries=3, runner=runner_kb_stop)
        self.assertEqual(stop_calls["n"], 1, "Second SIGINT must abort stop retries immediately")
        self.assertTrue((self.data_root / "kb2" / "dispatch_receipt.json").is_file())

    def test_postflight_failure_after_stop_and_download_failure_after_exec_zero(self) -> None:
        # 1. `stop` exits 0, then postflight fails across retries -> STOP/POSTFLIGHT FAILURE + failed status
        sess_n = {"n": 0}

        def pf_fail_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                sess_n["n"] += 1
                if sess_n["n"] == 1:
                    return _clear_sessions_cp()
                return _cp("", "transient 503", 1)
            if "usage" in cmd:
                return _usage_cp()
            return _cp("ok\n")

        with self.assertRaisesRegex(cd.ColabDispatchError, "STOP/POSTFLIGHT FAILURE"):
            self._run_session(name="regen-pf-fail", out_name="pf-fail", stop_retries=2, runner=pf_fail_runner)
        self.assertEqual(sess_n["n"], 3)  # 1 preflight + 2 postflight retries
        r_pf = json.loads((self.data_root / "pf-fail" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(r_pf["dispatch_status"], "failed")

        # 2. `exec` exits 0, while `download` exits 1 and another exits 0 without writing local file -> failed!
        dl_n = {"n": 0}

        def dl_fail_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                return _usage_cp()
            if "download" in cmd:
                dl_n["n"] += 1
                return _cp("", "missing on remote", 1) if dl_n["n"] == 1 else _cp("ok but no file", "", 0)
            return _cp("ok\n")

        with self.assertRaisesRegex(cd.ColabDispatchError, "download failed"):
            self._run_session(
                name="regen-dl-fail",
                out_name="dl-fail",
                downloads=[("/content/a.json", "a.json"), ("/content/b.json", "b.json")],
                runner=dl_fail_runner,
            )
        r_dl = json.loads((self.data_root / "dl-fail" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(r_dl["dispatch_status"], "failed")
        self.assertTrue(any("exit 0 but local file missing" in n for n in r_dl["notes"]))

    def test_timeout_budget_overrun_stop_retry_and_partial_downloads(self) -> None:
        probe_path_seen: list[Path] = []
        stop_attempts = {"n": 0}
        dl_calls = {"n": 0}
        usage_calls = {"n": 0}
        secret_out = "nvapi-" + "A1" * 14
        secret_err = "jf_live_" + "B2" * 12

        def runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _cp(f"[colab] No active sessions found on server. # {secret_out}\n")
            if "usage" in cmd:
                usage_calls["n"] += 1
                return _usage_cp(100.0 if usage_calls["n"] == 1 else 85.0, 0)  # 15 CU > 5 CU budget
            if "new" in cmd:
                self.assertNotIn("--high-mem", cmd)  # L4 omits --high-mem
                return _cp("created\n")
            if "exec" in cmd:
                p = Path(cmd[cmd.index("-f") + 1])
                if "__COLAB_RUNTIME_PROBE__" in p.read_text(encoding="utf-8"):
                    probe_path_seen.append(p)
                    raise subprocess.TimeoutExpired(cmd=list(cmd), timeout=120, output=b"probe stuck", stderr=None)
                raise subprocess.TimeoutExpired(
                    cmd=list(cmd),
                    timeout=60,
                    output=f"partial {secret_out}\n".encode("utf-8"),
                    stderr=f"err {secret_err}\n".encode("utf-8"),
                )
            if "download" in cmd:
                dl_calls["n"] += 1
                if dl_calls["n"] == 1:
                    return _cp("", "remote file missing 404", 1)
                dest = Path(cmd[-1])
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text('{"partial": true}\n', encoding="utf-8")
                return _cp("ok\n")
            if "stop" in cmd:
                stop_attempts["n"] += 1
                return _cp("", "HTTP 503 transient", 1) if stop_attempts["n"] == 1 else _cp("stopped\n")
            return _cp("")

        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            with self.assertRaises(cd.ColabDispatchError) as ctx:
                self._run_session(
                    name="regen-l4-to",
                    gpu="L4",
                    high_mem=True,
                    out_name="complex-timeout",
                    downloads=[("/content/missing.json", "missing.json"), ("/content/partial.json", "partial.json")],
                    batch_timeout_minutes=1.0,
                    max_cu_budget=5.0,
                    quiet=False,
                    runner=runner,
                )
        self.assertIn("BUDGET EXCEEDED", str(ctx.exception))
        self.assertIn("exceeded --max-cu-budget", stderr_buf.getvalue())
        self.assertEqual(stop_attempts["n"], 2)
        self.assertTrue(probe_path_seen and not probe_path_seen[0].exists())
        receipt = json.loads((self.data_root / "complex-timeout" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertTrue(receipt["postflight"]["budget_exceeded"])
        self.assertEqual(receipt["exec_exit_code"], 124)
        self.assertNotIn(secret_out, json.dumps(receipt))
        self.assertNotIn(secret_err, json.dumps(receipt))

    def test_successful_remote_run_over_budget_is_marked_failed(self) -> None:
        usage_calls = {"n": 0}

        def runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                usage_calls["n"] += 1
                return _usage_cp(100.0 if usage_calls["n"] == 1 else 94.0, 0)
            if "new" in cmd:
                return _cp("created\n")
            if "exec" in cmd:
                return _cp("ok\n")
            if "stop" in cmd:
                return _cp("stopped\n")
            return _cp("")

        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(cd.ColabDispatchError, "BUDGET EXCEEDED"):
                self._run_session(
                    name="regen-over-budget",
                    out_name="success-over-budget",
                    max_cu_budget=5.0,
                    quiet=True,
                    runner=runner,
                )
        receipt = json.loads(
            (self.data_root / "success-over-budget" / "dispatch_receipt.json").read_text(encoding="utf-8")
        )
        self.assertEqual(receipt["dispatch_status"], "failed")
        self.assertIsNone(receipt["error"])
        self.assertIsNone(receipt["stop_error"])
        self.assertTrue(receipt["postflight"]["sessions_clear_after"])
        self.assertTrue(receipt["postflight"]["budget_exceeded"])

    def test_unparseable_postflight_balance_fails_closed(self) -> None:
        usage_calls = {"n": 0}

        def runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                return _clear_sessions_cp()
            if "usage" in cmd:
                usage_calls["n"] += 1
                if usage_calls["n"] == 1:
                    return _usage_cp(100.0, 0)
                return _cp("Active assignments: 0\n")
            if "new" in cmd:
                return _cp("created\n")
            if "exec" in cmd:
                return _cp("ok\n")
            if "stop" in cmd:
                return _cp("stopped\n")
            return _cp("")

        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(cd.ColabDispatchError, "compute unit balance could not be parsed"):
                self._run_session(
                    name="regen-postflight-no-balance",
                    out_name="postflight-no-balance",
                    stop_retries=1,
                    quiet=True,
                    runner=runner,
                )
        receipt = json.loads(
            (self.data_root / "postflight-no-balance" / "dispatch_receipt.json").read_text(encoding="utf-8")
        )
        self.assertEqual(receipt["dispatch_status"], "failed")
        self.assertIsNone(receipt["postflight"]["cu_delta"])
        self.assertTrue(receipt["postflight"]["session_stopped"])

    def test_keyboard_interrupt_reports_teardown_and_stop_failure_details(self) -> None:
        sess_n = {"n": 0}

        def kb_stop_fail_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                sess_n["n"] += 1
                return _clear_sessions_cp() if sess_n["n"] == 1 else _cp("[regen-kb] T4 running\n")
            if "usage" in cmd:
                return _usage_cp()
            if "exec" in cmd:
                p = Path(cmd[cmd.index("-f") + 1])
                if "__COLAB_RUNTIME_PROBE__" in p.read_text(encoding="utf-8"):
                    return _cp('__COLAB_RUNTIME_PROBE__={"ok": true}\n')
                raise KeyboardInterrupt()
            if "stop" in cmd:
                return _cp("", "stop failed 500", 1)
            return _cp("ok\n")

        with self.assertRaises(KeyboardInterrupt) as ctx:
            self._run_session(name="regen-kb", out_name="kb-run", stop_retries=1, runner=kb_stop_fail_runner)
        msg = str(ctx.exception)
        self.assertIn("session_stopped=False", msg)
        self.assertIn("receipt=", msg)
        self.assertIn("STOP/POSTFLIGHT FAILURE", msg)
        self.assertIn("colab --auth adc stop -s regen-kb", msg)
        kb_receipt = json.loads((self.data_root / "kb-run" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(kb_receipt["dispatch_status"], "failed")

    def test_combined_run_error_tail_and_nan_probe_rejection(self) -> None:
        sess_n = {"n": 0}

        def both_fail_runner(cmd, *, env, timeout=None):
            if "sessions" in cmd:
                sess_n["n"] += 1
                return _clear_sessions_cp() if sess_n["n"] == 1 else _cp("[regen-both] T4 running\n")
            if "usage" in cmd:
                return _usage_cp()
            if "exec" in cmd:
                p = Path(cmd[cmd.index("-f") + 1])
                if "__COLAB_RUNTIME_PROBE__" in p.read_text(encoding="utf-8"):
                    return _cp('__COLAB_RUNTIME_PROBE__={"metric": NaN}\n')
                return _cp('__COLAB_RUNTIME_OBSERVED__={"bad": Infinity}\n', "fatal_trace_marker", 1)
            if "stop" in cmd:
                return _cp("", "stop failed 500", 1)
            return _cp("ok\n")

        with self.assertRaises(cd.ColabDispatchError) as ctx:
            self._run_session(name="regen-both", out_name="both-fail", stop_retries=1, runner=both_fail_runner)
        msg = str(ctx.exception)
        self.assertIn("exited with code 1", msg)
        self.assertIn("fatal_trace_marker", msg)
        self.assertIn("STOP/POSTFLIGHT FAILURE", msg)
        both_receipt = json.loads((self.data_root / "both-fail" / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertIsNone(both_receipt["runtime_observed"])

    def test_persist_receipt_surfaces_jsonl_and_provenance_write_errors(self) -> None:
        out_dir = self.data_root / "persist-err"
        out_dir.mkdir()
        # Make data_root/provenance a regular file so mkdir inside _write_provenance_pointer fails
        (self.data_root / "provenance").write_text("blocker", encoding="utf-8")
        receipt = {
            "dispatch_id": "id1",
            "session_name": "s1",
            "requested_gpu": "T4",
            "dispatch_status": "succeeded",
            "output_dir": "data/persist-err",
            "provenance_path": "data/provenance/1_colab-dispatch.json",
            "notes": [],
        }
        stderr_buf = io.StringIO()
        with contextlib.redirect_stderr(stderr_buf):
            cd._persist_receipt(
                out_dir=out_dir,
                receipt=receipt,
                validated_jsonl=out_dir,  # directory -> open('a') raises IsADirectoryError
                write_provenance=True,
                provenance_target=self.data_root / "provenance" / "1_colab-dispatch.json",
                data_root=self.data_root,
                repo_root=self.tmp_root,
                manifest_abs=None,
            )
        self.assertIsNone(receipt["provenance_path"])
        self.assertTrue(any("receipt_jsonl" in n for n in receipt["notes"]))
        self.assertTrue(any("provenance pointer" in n for n in receipt["notes"]))
        self.assertIn("WARNING:", stderr_buf.getvalue())
        disk = json.loads((out_dir / "dispatch_receipt.json").read_text(encoding="utf-8"))
        self.assertIsNone(disk["provenance_path"])
        self.assertTrue(any("receipt_jsonl" in n for n in disk["notes"]))
        self.assertTrue(any("provenance pointer" in n for n in disk["notes"]))

    def test_shield_teardown_signals_defers_without_sig_ign(self) -> None:
        if not hasattr(signal, "SIGINT"):
            self.skipTest("SIGINT unavailable")
        with cd._shield_teardown_signals() as state:
            handler = signal.getsignal(signal.SIGINT)
            self.assertNotEqual(handler, signal.SIG_IGN)
            self.assertTrue(callable(handler))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                handler(signal.SIGINT, None)
            self.assertEqual(state["signal"], signal.SIGINT)
            with self.assertRaises(KeyboardInterrupt):
                handler(signal.SIGINT, None)

    def test_drain_stream_bounded_handles_split_marker_cr_flood_and_caps(self) -> None:
        # 1. Marker split across 16 KiB boundary followed by > max_bytes filler
        pad = b"x" * (16384 - 8)
        marker = b'__COLAB_RUNTIME_OBSERVED__={"gpu": "T4"}\n'
        trailing = (b"y" * 1024 + b"\n") * 40
        payload = pad + marker + trailing

        chunks: deque[bytes] = deque()
        markers: deque[str] = deque(maxlen=cd.MAX_MARKER_LINES)
        lock = threading.Lock()
        cd._drain_stream_bounded(io.BytesIO(payload), 4096, markers, chunks, lock)
        self.assertLessEqual(len(b"".join(chunks)), 32768)
        self.assertEqual(len(markers), 1)
        self.assertEqual(cd.parse_runtime_probe(markers[0], "__COLAB_RUNTIME_OBSERVED__="), {"gpu": "T4"})

        # 2. Carriage-return tqdm flood after a marker must stay linear and bounded
        cr_flood = marker + (b"progress 50% [####]\r" * 20000)
        chunks2: deque[bytes] = deque()
        markers2: deque[str] = deque(maxlen=cd.MAX_MARKER_LINES)
        t0 = time.monotonic()
        cd._drain_stream_bounded(io.BytesIO(cr_flood), 4096, markers2, chunks2)
        self.assertLess(time.monotonic() - t0, 1.0)
        self.assertEqual(len(markers2), 1)

        # 3. Repeated markers capped at MAX_MARKER_LINES
        many = b"".join(f'__COLAB_RUNTIME_OBSERVED__={{"i": {i}}}\n'.encode("ascii") for i in range(50))
        markers3: deque[str] = deque(maxlen=cd.MAX_MARKER_LINES)
        cd._drain_stream_bounded(io.BytesIO(many), 4096, markers3, deque())
        self.assertEqual(len(markers3), cd.MAX_MARKER_LINES)

    def test_default_runner_streams_utf8_and_captures_pre_timeout_output(self) -> None:
        env = cd.scrubbed_colab_env()
        cp = cd._default_runner(
            [sys.executable, "-c", "print('RMSD 1.23 Å ▏ ok'); print('__COLAB_RUNTIME_OBSERVED__={\"x\":1}')"],
            env=env,
            timeout=10,
        )
        self.assertEqual(cp.returncode, 0)
        self.assertIn("Å", cp.stdout)
        self.assertEqual(cd.parse_runtime_probe(cp.stdout, "__COLAB_RUNTIME_OBSERVED__="), {"x": 1})

        with self.assertRaises(subprocess.TimeoutExpired) as ctx:
            cd._default_runner(
                [sys.executable, "-S", "-c", "import time, sys; sys.stdout.write('pre_timeout_ok\\n'); sys.stdout.flush(); time.sleep(10)"],
                env=env,
                timeout=1.5,
            )
        self.assertIsInstance(ctx.exception.output, bytes)
        self.assertIn(b"pre_timeout_ok", ctx.exception.output)


class ColabDispatchCliAndAuditTests(_ColabDispatchBase):
    def test_cli_main_subcommands_exit_codes_and_help_scoping(self) -> None:
        # verify-manifest --help must NOT advertise --colab-bin or --quiet
        parser = cd._build_parser()
        ver_help = io.StringIO()
        with contextlib.redirect_stdout(ver_help):
            with self.assertRaises(SystemExit):
                parser.parse_args(["verify-manifest", "--help"])
        self.assertNotIn("--colab-bin", ver_help.getvalue())
        self.assertNotIn("--quiet", ver_help.getvalue())

        # preflight exit 0 & exit 3
        with mock.patch("colab_dispatch.resolve_colab_bin", return_value=str(self.fake_colab)), \
                mock.patch("colab_dispatch.preflight_check", return_value={"sessions_clear": True, "sessions": {}, "usage": {}}):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cd.main(["preflight", "--colab-bin", str(self.fake_colab)]), 0)

        with mock.patch("colab_dispatch.resolve_colab_bin", return_value=str(self.fake_colab)), \
                mock.patch("colab_dispatch.preflight_check", return_value={"sessions_clear": False, "sessions": {"active_sessions": ["other"]}, "usage": {"balance_cu": 100.0}}):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cd.main(["preflight"]), 3)

        # verify-manifest exit 0 & exit 2
        mdir = self.data_root / "ver-ok"
        mdir.mkdir()
        f = mdir / "a.txt"
        f.write_text("ok\n", encoding="utf-8")
        mpath = cd.write_structure_manifest(mdir, [f])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cd.main(["verify-manifest", str(mpath)]), 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cd.main(["verify-manifest", str(self.tmp_root / "missing.json")]), 2)

        # run --dry-run --check-sessions exit 3 on busy pool, plus run KeyboardInterrupt exit 130 & ActiveSessionError exit 3
        with mock.patch("colab_dispatch.default_repo_root", return_value=self.tmp_root), \
                mock.patch("colab_dispatch.default_data_root", return_value=self.data_root), \
                mock.patch("colab_dispatch.preflight_check", return_value={"sessions_clear": False, "sessions": {"active_sessions": ["busy"]}, "usage": {"balance_cu": 50.0}}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cd.main([
                    "run", "-s", "regen-cli-dry", "--gpu", "t4",
                    "--script", str(self.script),
                    "--out", str(self.data_root / "cli-dry-busy"),
                    "--dry-run", "--check-sessions", "--colab-bin", str(self.fake_colab), "--quiet",
                ])
            self.assertEqual(rc, 3)
            self.assertEqual(json.loads(out.getvalue())["active_sessions"], ["busy"])

        with mock.patch("colab_dispatch.run_managed_session", side_effect=KeyboardInterrupt("sigint")):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cd.main(["run", "-s", "s1", "--script", str(self.script), "--out", str(self.data_root / "k1")]), 130)

        with mock.patch("colab_dispatch.run_managed_session", side_effect=cd.ActiveSessionError("busy")):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cd.main(["run", "-s", "s1", "--script", str(self.script), "--out", str(self.data_root / "k2")]), 3)

    def test_cli_numeric_bounds_and_windows_mapping_pair(self) -> None:
        self.assertEqual(
            cd._parse_mapping_pair(r"C:\repo\studies\smoke.py:/content/smoke.py", "--upload", split_right=True),
            (r"C:\repo\studies\smoke.py", "/content/smoke.py"),
        )
        for bad_cu in (0.0, -1.0, float("nan"), float("inf"), True, False):
            with self.subTest(max_cu_budget=bad_cu):
                with self.assertRaises(cd.ColabDispatchError):
                    self._run_session(out_name="bad-cu", max_cu_budget=bad_cu, dry_run=True)

        for bad_to in (0.0, -5.0, 46.0, float("nan"), float("inf"), True, False):
            with self.subTest(batch_timeout_minutes=bad_to):
                with self.assertRaises(cd.ColabDispatchError):
                    self._run_session(out_name="bad-to", batch_timeout_minutes=bad_to, dry_run=True)

    def test_audit_receipts_wave_agnostic_keys_mixed_sessions_and_redaction(self) -> None:
        self.assertFalse(cd.all_allocated_sessions_stopped_cleanly([]))
        # Unallocated 503 (both explicit and legacy) alongside one cleanly stopped session -> True!
        self.assertTrue(
            cd.all_allocated_sessions_stopped_cleanly([
                {"dispatch_status": "failed", "session_created": False, "session_stopped": False, "sessions_clear_after": True},
                {
                    "dispatch_status": "failed",
                    "session_created": None,
                    "session_stopped": False,
                    "sessions_clear_after": None,
                    "end_balance_cu": None,
                    "stop_error": None,
                    "error_summary": "colab new failed (exit 1): HTTP 503",
                },
                {"dispatch_status": "succeeded", "session_created": True, "session_stopped": True, "sessions_clear_after": True},
            ])
        )
        # session_created=False with sessions_clear_after=False fails closed as allocated -> False
        self.assertFalse(
            cd.all_allocated_sessions_stopped_cleanly([
                {"dispatch_status": "failed", "session_created": False, "session_stopped": False, "sessions_clear_after": False},
            ])
        )
        # allocation_uncertain=True with session_stopped=False -> False
        self.assertFalse(
            cd.all_allocated_sessions_stopped_cleanly([
                {"dispatch_status": "failed", "session_created": False, "allocation_uncertain": True, "session_stopped": False, "sessions_clear_after": None},
            ])
        )
        # Legacy upload failure -> fail closed as allocated -> False
        self.assertFalse(
            cd.all_allocated_sessions_stopped_cleanly([
                {
                    "dispatch_status": "failed",
                    "session_created": None,
                    "session_stopped": False,
                    "sessions_clear_after": None,
                    "end_balance_cu": None,
                    "stop_error": None,
                    "error_summary": "colab upload failed (exit 1)",
                }
            ])
        )

        rdir = self.data_root / "audit-r1"
        rdir.mkdir()
        rpath = rdir / "dispatch_receipt.json"
        leak = "nvapi-" + "Z8" * 14
        rpath.write_text(
            json.dumps({
                "session_name": "s1",
                "requested_gpu": "T4",
                "high_mem_effective": True,
                "dispatch_status": "failed",
                "started_utc": "2026-12-28T00:00:00Z",
                "finished_utc": "2026-12-28T00:01:00Z",
                "elapsed_wall_seconds": 60.0,
                "error": f"{Path.home()}/.local/bin/colab failed {leak}",
                "stop_error": f"{Path.home()}/stop failed {leak}",
                "preflight": {"usage": {"balance_cu": 100.0}},
                "postflight": {
                    "session_created": True,
                    "session_stopped": True,
                    "sessions_clear_after": True,
                    "cu_delta": 0.5,
                    "end_usage": {"balance_cu": 99.5},
                },
            }),
            encoding="utf-8",
        )
        audit = cd.audit_receipts([rpath, self.data_root / "missing-dir" / "dispatch_receipt.json"], cu_ceiling=10.0)
        self.assertEqual(audit["cu_ceiling"], 10.0)
        self.assertEqual(audit["net_cu_spent"], 0.5)
        self.assertNotIn("hard_wave1_cu_ceiling", audit)
        self.assertNotIn("net_wave1_cu_spent", audit)
        self.assertEqual(audit["missing_receipt_dirs"], ["missing-dir"])
        self.assertTrue(audit["all_allocated_sessions_stopped_cleanly"])
        rec = audit["sessions"][0]
        self.assertNotIn(leak, rec["error_summary"])
        self.assertNotIn(leak, rec["stop_error"])
        self.assertNotIn(str(Path.home()), rec["error_summary"])
        self.assertNotIn(str(Path.home()), rec["stop_error"])

        # Same-second start/finish and mixed ISO-8601 UTC formats sort chronologically with pre before post.
        r2_dir = self.data_root / "audit-r2"
        r2_dir.mkdir()
        r2_path = r2_dir / "dispatch_receipt.json"
        r2_path.write_text(
            json.dumps({
                "session_name": "s2",
                "requested_gpu": "T4",
                "high_mem_effective": True,
                "dispatch_status": "succeeded",
                "started_utc": "2026-12-28T00:00:00+00:00",
                "finished_utc": "2026-12-28T00:00:00Z",
                "elapsed_wall_seconds": 0.4,
                "error": None,
                "stop_error": None,
                "preflight": {"usage": {"balance_cu": 200.0}},
                "postflight": {
                    "session_created": True,
                    "session_stopped": True,
                    "sessions_clear_after": True,
                    "cu_delta": 1.25,
                    "end_usage": {"balance_cu": 198.75},
                },
            }),
            encoding="utf-8",
        )
        same_sec = cd.audit_receipts([r2_path], cu_ceiling=10.0)
        self.assertEqual(same_sec["start_pool_balance_cu"], 200.0)
        self.assertEqual(same_sec["end_pool_balance_cu"], 198.75)
        self.assertEqual(same_sec["net_cu_spent"], 1.25)


if __name__ == "__main__":
    unittest.main()
