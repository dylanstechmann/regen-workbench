"""Offline tests for TalkFold spec validation, Colab runner guards, packaging, verification, and Desk API."""
from __future__ import annotations

from contextlib import redirect_stdout
import copy
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import regen  # noqa: E402
import regen_desk  # noqa: E402
import regen_mcp  # noqa: E402
import regen_talkfold as rtf  # noqa: E402
import talkfold_colab_runner as tf_colab  # noqa: E402

FIXTURES_DIR = REPO_ROOT / "examples" / "talkfold"
STARTER_FIXTURES = (
    FIXTURES_DIR / "ccr5-active-gpcr-steering.json",
    FIXTURES_DIR / "bclxl-bh3-pocket-steering.json",
    FIXTURES_DIR / "base-editor-conformational-steering.json",
)


def _try_symlink(link_path: Path, target: Path, *, is_dir: bool = False) -> bool:
    """Create a symlink portably across Linux/macOS/Windows; return False if OS disallows symlinks."""
    try:
        link_path.symlink_to(target, target_is_directory=is_dir)
        return True
    except (OSError, NotImplementedError):
        return False


def _mini_cif(shift_x: float = 0.0) -> str:
    """Minimal valid 4-residue mmCIF file parseable by Biopython MMCIFParser."""
    rows = []
    coords = [
        ("ALA", 1, 0.0 + shift_x, 0.0, 0.0),
        ("GLY", 2, 3.8 + shift_x, 0.0, 0.0),
        ("VAL", 3, 7.6 + shift_x, 1.5, 0.0),
        ("LEU", 4, 11.4 + shift_x, 0.2, 1.0),
    ]
    for idx, (res, seq_i, x, y, z) in enumerate(coords, start=1):
        rows.append(
            f"ATOM {idx} C CA . {res} A 1 {seq_i} ? {x:.3f} {y:.3f} {z:.3f} 1.00 90.00 ? {seq_i} {res} A CA 1"
        )
    return "\n".join([
        "data_mini",
        "loop_",
        "_atom_site.group_PDB",
        "_atom_site.id",
        "_atom_site.type_symbol",
        "_atom_site.label_atom_id",
        "_atom_site.label_alt_id",
        "_atom_site.label_comp_id",
        "_atom_site.label_asym_id",
        "_atom_site.label_entity_id",
        "_atom_site.label_seq_id",
        "_atom_site.pdbx_PDB_ins_code",
        "_atom_site.Cartn_x",
        "_atom_site.Cartn_y",
        "_atom_site.Cartn_z",
        "_atom_site.occupancy",
        "_atom_site.B_iso_or_equiv",
        "_atom_site.pdbx_formal_charge",
        "_atom_site.auth_seq_id",
        "_atom_site.auth_comp_id",
        "_atom_site.auth_asym_id",
        "_atom_site.auth_atom_id",
        "_atom_site.pdbx_PDB_model_num",
        *rows,
        "#",
        "",
    ])


def _make_raw_talkfold_dir(raw_dir: Path, *, include_edit: bool = True, is_noop: bool = False) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "b0_sample_0.cif").write_text(_mini_cif(0.0), encoding="utf-8")
    (raw_dir / "sample_0.cif").write_text(_mini_cif(0.0 if is_noop else 1.25), encoding="utf-8")
    (raw_dir / "sample_1.cif").write_text(_mini_cif(0.0 if is_noop else 2.5), encoding="utf-8")
    conf = {
        "target_id": "bclxl_4qnq_bh3_pocket_steering",
        "num_tokens": 4,
        "is_noop": is_noop,
        "samples": [
            {"sample_idx": 0, "ranking_score": 0.875},
            {"sample_idx": 1, "ranking_score": 0.812},
        ],
        "tto_metrics": {"final_loss": 0.0123, "clauses_total": 2, "clauses_satisfied": 2},
    }
    (raw_dir / "confidence.json").write_text(json.dumps(conf, indent=2) + "\n", encoding="utf-8")
    if include_edit:
        edit_doc = {"clauses": [] if is_noop else [{"type": "distance", "i": 0, "j": 3, "min": 10.0, "max": 14.0}]}
        (raw_dir / "edit.json").write_text(json.dumps(edit_doc, indent=2) + "\n", encoding="utf-8")


class TalkFoldSpecAndCliTests(unittest.TestCase):
    def test_starter_fixtures_validate_offline_without_writing_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_root = Path(tmp) / "data"
            with patch.dict(os.environ, {"REGEN_DATA": str(data_root)}, clear=False):
                for fixture in STARTER_FIXTURES:
                    self.assertTrue(fixture.is_file(), f"missing starter fixture {fixture}")
                    raw = fixture.read_bytes()
                    self.assertNotIn(b"\r", raw, f"CRLF in {fixture}")
                    spec, sha = rtf.load_and_validate_spec(fixture)
                    self.assertEqual(spec["schema_version"], rtf.REQUEST_SCHEMA_VERSION)
                    self.assertEqual(len(sha), 64)
                    self.assertFalse(spec["use_msa_server"])
                    self.assertEqual(spec["epistemic_boundaries"]["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
                    self.assertFalse(spec["epistemic_boundaries"]["confirmatory_claim_allowed"])
                    self.assertFalse(spec["epistemic_boundaries"]["clinical_or_cosmetic_intervention_authorized"])
                    self.assertTrue(spec["epistemic_boundaries"]["license_review_required"])
            self.assertFalse(data_root.exists())

    def test_validate_rejects_anthropic_claude_and_guardrail_violations(self) -> None:
        base, _ = rtf.load_and_validate_spec(STARTER_FIXTURES[1])

        bad_claude = copy.deepcopy(base)
        bad_claude["agent_backend"] = {"backend": "claude", "api_provider": None, "model": None, "effort": "medium"}
        with self.assertRaisesRegex(rtf.TalkFoldError, "MITNC-1.0"):
            rtf.validate_steering_spec(bad_claude)

        bad_anth = copy.deepcopy(base)
        bad_anth["agent_backend"] = {"backend": "api", "api_provider": "anthropic", "model": "claude-x", "effort": "medium"}
        with self.assertRaisesRegex(rtf.TalkFoldError, "MITNC-1.0"):
            rtf.validate_steering_spec(bad_anth)

        # Valid OpenAI / Gemini API backends pass
        good_gemini = copy.deepcopy(base)
        good_gemini["agent_backend"] = {"backend": "api", "api_provider": "gemini", "model": "gemini-2.5-pro", "effort": "high"}
        rtf.validate_steering_spec(good_gemini)

        bad_area = copy.deepcopy(base)
        bad_area["research_area"] = "nonexistent_cancer_area"
        with self.assertRaisesRegex(rtf.TalkFoldError, "blueprint area"):
            rtf.validate_steering_spec(bad_area)

        bad_ctrl = copy.deepcopy(base)
        bad_ctrl["negative_controls"] = [bad_ctrl["negative_controls"][0]]
        with self.assertRaisesRegex(rtf.TalkFoldError, "at least 2"):
            rtf.validate_steering_spec(bad_ctrl)

        bad_no_noop = copy.deepcopy(base)
        bad_no_noop["negative_controls"] = [
            {"kind": "unsteered_baseline", "description": "baseline", "pdb_id": None},
            {"kind": "experimental_pdb_reference", "description": "pdb", "pdb_id": "4QNQ"},
        ]
        with self.assertRaisesRegex(rtf.TalkFoldError, "reversed_or_noop_prompt"):
            rtf.validate_steering_spec(bad_no_noop)

        bad_locked = copy.deepcopy(base)
        bad_locked["steering"]["final_recycle_only"] = False
        with self.assertRaisesRegex(rtf.TalkFoldError, "final_recycle_only"):
            rtf.validate_steering_spec(bad_locked)

        bad_ep = copy.deepcopy(base)
        bad_ep["epistemic_boundaries"]["confirmatory_claim_allowed"] = True
        with self.assertRaisesRegex(rtf.TalkFoldError, "confirmatory_claim_allowed"):
            rtf.validate_steering_spec(bad_ep)

        bad_path = copy.deepcopy(base)
        bad_path["instruction"] = "Steer using /" + "workspace/secret.pdb"
        with self.assertRaises(ValueError):
            rtf.validate_steering_spec(bad_path)

        bad_secret = copy.deepcopy(base)
        bad_secret["instruction"] = "Use key " + "sk-" + "proj-" + ("a" * 24)
        with self.assertRaisesRegex(rtf.TalkFoldError, "secret"):
            rtf.validate_steering_spec(bad_secret)

    def test_status_never_opens_dotenv_or_leaks_keys_and_plan_is_secret_safe(self) -> None:
        fake_openai = "sk-" + "test-" + ("9" * 24)
        fake_gemini = "AIza" + ("B" * 28)
        with patch.object(Path, "open", side_effect=AssertionError("must never open .env")), \
                patch.object(Path, "read_text", side_effect=AssertionError("must never read .env")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("must never read .env")):
            st = rtf.env_and_runtime_status(
                {"OPENAI_API_KEY": fake_openai, "GEMINI_API_KEY": fake_gemini},
                probe_bwrap=False,
            )
        self.assertTrue(st["env_vars"]["OPENAI_API_KEY"]["configured"])
        self.assertTrue(st["env_vars"]["GEMINI_API_KEY"]["configured"])
        self.assertFalse(st["env_vars"]["TALKFOLD_BOLTZ2_CACHE"]["configured"])
        self.assertTrue(st["non_anthropic_backends_only"])
        self.assertFalse(st["remote_execution_via_desk_allowed"])
        self.assertFalse(st["remote_execution_via_mcp_allowed"])
        dumped = json.dumps(st)
        self.assertNotIn(fake_openai, dumped)
        self.assertNotIn(fake_gemini, dumped)

        plan = rtf.build_colab_mcp_plan(STARTER_FIXTURES[1], gpu="L4")
        self.assertEqual(plan["gpu"], "L4")
        self.assertEqual(plan["backbone"], "boltz2")
        self.assertFalse(plan["llm_keys_uploaded_to_colab"])
        self.assertEqual(plan["license"], rtf.UPSTREAM_LICENSE)
        self.assertEqual(len(plan["steps"]), 9)

        # CLI dispatch through regen.py
        out = io.StringIO()
        with redirect_stdout(out):
            regen.main(["talkfold", "validate", str(STARTER_FIXTURES[0]), "--json"])
        parsed = json.loads(out.getvalue())
        self.assertEqual(parsed["status"], "valid")
        self.assertEqual(parsed["evidence_tier"], "in_silico_or_synthetic_only")

    def test_scrubbed_env_strips_anthropic_and_run_local_blocks_unprivileged_bwrap(self) -> None:
        spec, _ = rtf.load_and_validate_spec(STARTER_FIXTURES[1])
        spec_api = copy.deepcopy(spec)
        spec_api["agent_backend"] = {"backend": "api", "api_provider": "gemini", "model": "gemini-2.5-pro", "effort": "medium"}
        env = rtf._build_scrubbed_subprocess_env(
            spec_api,
            stage="agent",
            base_env={
                "PATH": "/usr/bin",
                "GEMINI_API_KEY": "AIza" + ("C" * 24),
                "OPENAI_API_KEY": "sk-" + "other-" + ("1" * 24),
                "ANTHROPIC_API_KEY": "sk-" + "ant-" + ("2" * 24),
            },
        )
        self.assertIn("GEMINI_API_KEY", env)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertNotIn("ANTHROPIC_API_KEY", env)

        with tempfile.TemporaryDirectory() as tmp:
            data_root = Path(tmp) / "data"
            out_dir = data_root / "structures" / "talkfold" / "blocked-bwrap-run"
            with patch.object(
                rtf,
                "probe_bwrap_namespaces",
                return_value={"binary_found": True, "namespaces_supported": False, "detail": "No permissions"},
            ):
                with self.assertRaisesRegex(rtf.TalkFoldError, "bwrap user namespaces"):
                    rtf.run_local(STARTER_FIXTURES[1], out_dir=out_dir, stage="agent", data_root=data_root)


class TalkFoldPackageVerifyAndDeskTests(unittest.TestCase):
    def test_package_from_dir_and_tar_verify_and_fail_closed_tamper_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / "data"
            raw_dir = root / "raw_run"
            _make_raw_talkfold_dir(raw_dir)
            cu_json = root / "cu_audit.json"
            cu_json.write_text(
                json.dumps({
                    "session_name": "regen-tf-bclxl-smoke",
                    "gpu": "L4",
                    "start_balance_cu": 2179.0,
                    "end_balance_cu": 2177.8,
                    "cu_delta": 1.2,
                    "sessions_clear_after": True,
                }),
                encoding="utf-8",
            )

            out_dir = data_root / "structures" / "talkfold" / "bclxl-test-run-01"
            verified = rtf.package_talkfold_run(
                raw_dir,
                spec_path=STARTER_FIXTURES[1],
                out_dir=out_dir,
                colab_cu_json=cu_json,
                data_root=data_root,
            )
            self.assertTrue(verified["verified"])
            self.assertEqual(verified["bundle_id"], "bclxl-test-run-01")
            self.assertEqual(verified["research_area"], "senescence")
            self.assertEqual(verified["license"], rtf.UPSTREAM_LICENSE)
            self.assertEqual(len(verified["samples"]), 2)
            self.assertIn("receipt.json", verified["outputs"])
            self.assertIn("b0_sample_0.cif", verified["outputs"])
            self.assertTrue((data_root / "provenance").is_dir())
            self.assertTrue(any((data_root / "provenance").glob("*_talkfold_package.json")))

            # Refuses to overwrite existing directory
            with self.assertRaisesRegex(rtf.TalkFoldError, "existing output directory"):
                rtf.package_talkfold_run(raw_dir, spec_path=STARTER_FIXTURES[1], out_dir=out_dir, data_root=data_root)

            # experimental_pdb_reference stays pending when Biopython is unavailable even if --reference-pdb is passed
            ref_pdb = root / "ref_4qnq.cif"
            ref_pdb.write_text((raw_dir / "b0_sample_0.cif").read_text(encoding="utf-8"), encoding="utf-8")
            out_dir_nobio = data_root / "structures" / "talkfold" / "bclxl-test-nobio"
            with patch.object(
                rtf,
                "_run_structure_comparisons",
                return_value=("biopython_not_installed", {}, {"schema_version": 1, "status": "biopython_not_installed", "samples": []}),
            ):
                verified_nobio = rtf.package_talkfold_run(
                    raw_dir,
                    spec_path=STARTER_FIXTURES[1],
                    out_dir=out_dir_nobio,
                    reference_pdb=ref_pdb,
                    data_root=data_root,
                )
            self.assertTrue(verified_nobio["verified"])
            neg_by_kind = {c["kind"]: c for c in verified_nobio["negative_controls"]}
            self.assertEqual(neg_by_kind["experimental_pdb_reference"]["status"], "pending")
            self.assertIsNone(neg_by_kind["experimental_pdb_reference"]["artifact_filename"])

            # Package from .tar.gz archive works identically
            tar_path = root / "steer_bundle.tar.gz"
            with tarfile.open(tar_path, "w:gz") as tf:
                for p in raw_dir.iterdir():
                    tf.add(p, arcname=p.name)
            out_dir_tar = data_root / "structures" / "talkfold" / "bclxl-test-run-02"
            verified_tar = rtf.package_talkfold_run(
                tar_path, spec_path=STARTER_FIXTURES[1], out_dir=out_dir_tar, data_root=data_root
            )
            self.assertTrue(verified_tar["verified"])

            # Fail-closed check 1: tampered byte in sample_0.cif
            orig_bytes = (out_dir / "sample_0.cif").read_bytes()
            (out_dir / "sample_0.cif").write_bytes(orig_bytes + b"\n# tampered\n")
            bad = rtf.verify_talkfold_bundle(out_dir)
            self.assertFalse(bad["verified"])
            self.assertEqual(bad["outputs"], [])
            (out_dir / "sample_0.cif").write_bytes(orig_bytes)
            self.assertTrue(rtf.verify_talkfold_bundle(out_dir)["verified"])

            # Fail-closed check 2: unexpected extra file in bundle dir
            extra = out_dir / "stray.txt"
            extra.write_text("stray", encoding="utf-8")
            bad_extra = rtf.verify_talkfold_bundle(out_dir)
            self.assertFalse(bad_extra["verified"])
            self.assertEqual(bad_extra["outputs"], [])
            extra.unlink()
            self.assertTrue(rtf.verify_talkfold_bundle(out_dir)["verified"])

            # Fail-closed check 3: symlinked artifact or bundle directory (portable Windows guard)
            outside = root / "outside.cif"
            outside.write_bytes(orig_bytes)
            (out_dir / "sample_0.cif").unlink()
            if _try_symlink(out_dir / "sample_0.cif", outside, is_dir=False):
                bad_sym = rtf.verify_talkfold_bundle(out_dir)
                self.assertFalse(bad_sym["verified"])
                self.assertEqual(bad_sym["outputs"], [])
                (out_dir / "sample_0.cif").unlink()
            (out_dir / "sample_0.cif").write_bytes(orig_bytes)

            sym_bundle = data_root / "structures" / "talkfold" / "symlink-bundle"
            if _try_symlink(sym_bundle, out_dir, is_dir=True):
                self.assertFalse(rtf.verify_talkfold_bundle(sym_bundle)["verified"])

            # Fail-closed check 4: receipt tampered to claim backend="claude" or confirmatory_claim_allowed=True
            rec_path = out_dir / "receipt.json"
            rec_orig = rec_path.read_text(encoding="utf-8")
            rec_bad = json.loads(rec_orig)
            rec_bad["backend"] = "claude"
            rec_path.write_text(json.dumps(rec_bad, indent=2) + "\n", encoding="utf-8")
            self.assertFalse(rtf.verify_talkfold_bundle(out_dir)["verified"])

            rec_bad2 = json.loads(rec_orig)
            rec_bad2["confirmatory_claim_allowed"] = True
            rec_path.write_text(json.dumps(rec_bad2, indent=2) + "\n", encoding="utf-8")
            self.assertFalse(rtf.verify_talkfold_bundle(out_dir)["verified"])
            rec_path.write_text(rec_orig, encoding="utf-8")

    def test_desk_http_talkfold_routes_verify_and_withhold_tampered_bundles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / "data"
            raw_dir = root / "raw"
            _make_raw_talkfold_dir(raw_dir)
            tf_root = data_root / "structures" / "talkfold"

            good_bundle = tf_root / "2026-12-31-bclxl-good"
            bad_bundle = tf_root / "2026-12-31-bclxl-tampered"
            rtf.package_talkfold_run(raw_dir, spec_path=STARTER_FIXTURES[1], out_dir=good_bundle, data_root=data_root)
            rtf.package_talkfold_run(raw_dir, spec_path=STARTER_FIXTURES[1], out_dir=bad_bundle, data_root=data_root)
            # Tamper second bundle
            (bad_bundle / "sample_0.cif").write_text("tampered", encoding="utf-8")

            with patch.object(regen, "DATA", data_root), \
                    patch.object(regen, "CACHE", root / "cache"), \
                    patch.object(regen, "PROV", data_root / "provenance"), \
                    patch.object(regen_desk, "TALKFOLD_ROOT", tf_root):
                desk = regen_desk.Desk(root / "desk")
                self.addCleanup(lambda: desk.executor.shutdown(wait=True))
                server = ThreadingHTTPServer(("127.0.0.1", 0), regen_desk.make_handler(desk))
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                self.addCleanup(server.server_close)
                self.addCleanup(server.shutdown)

                # 1. GET /api/talkfold/runs returns both bundles with honest verified/unverified split
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/api/talkfold/runs")
                resp = conn.getresponse()
                payload = json.loads(resp.read().decode("utf-8"))
                conn.close()
                self.assertEqual(resp.status, 200)
                self.assertTrue(payload["read_only"])
                self.assertFalse(payload["remote_execution_via_desk_allowed"])
                self.assertEqual(payload["total_count"], 2)
                self.assertEqual(payload["verified_count"], 1)
                by_id = {b["bundle_id"]: b for b in payload["bundles"]}
                self.assertTrue(by_id["2026-12-31-bclxl-good"]["verified"])
                self.assertFalse(by_id["2026-12-31-bclxl-tampered"]["verified"])
                self.assertEqual(by_id["2026-12-31-bclxl-tampered"]["outputs"], [])

                # 2. Area filter returns only verified matching bundles
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/api/talkfold/runs?area=senescence")
                resp = conn.getresponse()
                filtered = json.loads(resp.read().decode("utf-8"))
                conn.close()
                self.assertEqual(resp.status, 200)
                self.assertEqual(filtered["total_count"], 1)
                self.assertEqual(filtered["bundles"][0]["bundle_id"], "2026-12-31-bclxl-good")

                # 3. Unknown query param -> 400
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/api/talkfold/runs?bogus=1")
                resp = conn.getresponse()
                resp.read()
                conn.close()
                self.assertEqual(resp.status, 400)

                # 4. Verified artifact downloads with 200; tampered/traversal/unknown -> 404
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                conn.request("GET", "/api/talkfold/artifact/2026-12-31-bclxl-good/sample_0.cif")
                resp = conn.getresponse()
                body = resp.read().decode("utf-8")
                conn.close()
                self.assertEqual(resp.status, 200)
                self.assertIn("data_mini", body)

                for bad_url in (
                    "/api/talkfold/artifact/2026-12-31-bclxl-tampered/sample_0.cif",
                    "/api/talkfold/artifact/2026-12-31-bclxl-good/..%2Freceipt.json",
                    "/api/talkfold/artifact/..%2F/receipt.json",
                    "/api/talkfold/artifact/2026-12-31-bclxl-good/missing.cif",
                ):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", bad_url)
                    resp = conn.getresponse()
                    resp.read()
                    conn.close()
                    self.assertEqual(resp.status, 404, f"expected 404 for {bad_url}")

    def test_mcp_server_never_exposes_talkfold_execution_tools(self) -> None:
        tool_names = {t["name"] for t in regen_mcp.TOOLS}
        self.assertEqual(len(tool_names), 23)
        for name in tool_names:
            self.assertNotIn("talkfold", name.lower())


class TalkFoldColabRunnerOfflineTests(unittest.TestCase):
    def test_colab_runner_guards_stage_backbone_license_and_checkpoint_sha256(self) -> None:
        spec, _ = rtf.load_and_validate_spec(STARTER_FIXTURES[1])
        # Valid cache/steer requests pass
        tf_colab.validate_runner_request(spec, stage="cache")
        tf_colab.validate_runner_request(spec, stage="steer")

        # --stage agent blocked unless --allow-remote-agent
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "stay on the host"):
            tf_colab.validate_runner_request(spec, stage="agent", allow_remote_agent=False)

        # Non-boltz2 backbone refused cleanly on Colab runner
        of3_spec = copy.deepcopy(spec)
        of3_spec["backbone"] = "of3"
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "boltz2"):
            tf_colab.validate_runner_request(of3_spec, stage="cache")

        # Claude / Anthropic forbidden per MITNC-1.0
        bad_spec = copy.deepcopy(spec)
        bad_spec["agent_backend"]["backend"] = "claude"
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "MITNC-1.0"):
            tf_colab.validate_runner_request(bad_spec, stage="cache")

        # Checkpoint SHA-256 mismatch deletes file before loading pickle-backed weights
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "boltz2_conf.ckpt"
            ckpt.write_bytes(b"corrupt checkpoint bytes")
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "mismatch"):
                tf_colab.verify_checkpoint_file(ckpt, expected_bytes=24, expected_sha256="0" * 64)
            self.assertFalse(ckpt.exists(), "corrupt checkpoint must be unlinked on mismatch")

            # Valid exact checkpoint passes
            good_bytes = b"synthetic-valid-ckpt"
            ckpt.write_bytes(good_bytes)
            good_sha = hashlib.sha256(good_bytes).hexdigest()
            meta = tf_colab.verify_checkpoint_file(ckpt, expected_bytes=len(good_bytes), expected_sha256=good_sha)
            self.assertTrue(meta["verified_before_load"])

    def test_colab_runner_safe_extract_tar_rejects_traversal_and_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Parent traversal rejected
            evil_trav = root / "trav.tar.gz"
            with tarfile.open(evil_trav, "w:gz") as tf:
                info = tarfile.TarInfo(name="../escape.txt")
                payload = b"escape"
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "unsafe member path"):
                tf_colab.safe_extract_tar(evil_trav, root / "out1")

            # 2. Symlink member rejected
            evil_sym = root / "sym.tar.gz"
            with tarfile.open(evil_sym, "w:gz") as tf:
                info = tarfile.TarInfo(name="link.cif")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tf.addfile(info)
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "link/special"):
                tf_colab.safe_extract_tar(evil_sym, root / "out2")


if __name__ == "__main__":
    unittest.main()
