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
import regen_foundation_models as fmodels  # noqa: E402
import regen_mcp  # noqa: E402
import regen_talkfold as rtf  # noqa: E402
import regen_virtual_cells as rvc  # noqa: E402
import structure_compare as struct_cmp  # noqa: E402
import talkfold_colab_runner as tf_colab  # noqa: E402

try:
    import Bio  # noqa: F401
    import numpy  # noqa: F401
    HAS_BIOPYTHON = True
except ImportError:
    HAS_BIOPYTHON = False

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


def _mini_cif(deform_z: float = 0.0) -> str:
    """Minimal valid 4-residue mmCIF file with non-rigid deformation when deform_z != 0."""
    rows = []
    coords = [
        ("ALA", 1, 0.0, 0.0, 0.0),
        ("GLY", 2, 3.8, 0.0, 0.0),
        ("VAL", 3, 7.6, 1.5, deform_z),
        ("LEU", 4, 11.4, 0.2, 1.0 - deform_z),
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


def _make_raw_talkfold_dir(
    raw_dir: Path,
    *,
    include_edit: bool = True,
    is_noop: bool = False,
    copied_from_host_path: bool = False,
) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "b0_sample_0.cif").write_text(_mini_cif(0.0), encoding="utf-8")
    (raw_dir / "sample_0.cif").write_text(_mini_cif(0.0 if is_noop else 1.25), encoding="utf-8")
    (raw_dir / "sample_1.cif").write_text(_mini_cif(0.0 if is_noop else 2.5), encoding="utf-8")
    tto_metrics: dict[str, object] = (
        {"is_noop": True, "best_loss": 0.0}
        if is_noop
        else {"final_loss": 0.0123, "clauses_total": 2, "clauses_satisfied": 2}
    )
    if copied_from_host_path:
        tto_metrics["copied_from"] = "/home/alice/work/cache/b0_sample_0.cif"
    conf = {
        "target_id": "bclxl_4qnq_bh3_pocket_steering",
        "num_tokens": 4,
        "is_noop": is_noop,
        "samples": [
            {"sample_idx": 0, "ranking_score": 0.875},
            {"sample_idx": 1, "ranking_score": 0.812},
        ],
        "tto_metrics": tto_metrics,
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

        # Model-name MITNC-1.0 and flag-injection guards
        bad_model = copy.deepcopy(base)
        bad_model["agent_backend"] = {"backend": "api", "api_provider": "openai", "model": "claude-sonnet-4", "effort": "medium"}
        with self.assertRaisesRegex(rtf.TalkFoldError, "MITNC-1.0"):
            rtf.validate_steering_spec(bad_model)

        bad_dash_model = copy.deepcopy(base)
        bad_dash_model["agent_backend"] = {"backend": "codex", "api_provider": None, "model": "--backend", "effort": "medium"}
        with self.assertRaisesRegex(rtf.TalkFoldError, "agent_backend.model"):
            rtf.validate_steering_spec(bad_dash_model)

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

        # CLI dispatch through regen.py using isolated temporary data/cache dirs
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            with patch.object(regen, "DATA", troot / "data"), \
                    patch.object(regen, "CACHE", troot / "cache"), \
                    patch.object(regen, "PROV", troot / "data" / "provenance"):
                out = io.StringIO()
                with redirect_stdout(out):
                    regen.main(["talkfold", "validate", str(STARTER_FIXTURES[0]), "--json"])
                parsed = json.loads(out.getvalue())
                self.assertEqual(parsed["status"], "valid")
                self.assertEqual(parsed["evidence_tier"], "in_silico_or_synthetic_only")

        # regen vc status reports talkfold ready=False on empty env (never vacuously True)
        vc_rep = rvc.env_readiness_report({})
        self.assertIsNone(vc_rep["adapters"]["talkfold"]["endpoint_configured"])
        self.assertFalse(vc_rep["adapters"]["talkfold"]["ready_for_opt_in_cli"])

    def test_scrubbed_env_strips_keys_on_gpu_stages_and_run_local_uses_talkfold_work(self) -> None:
        spec, _ = rtf.load_and_validate_spec(STARTER_FIXTURES[1])
        spec_api = copy.deepcopy(spec)
        spec_api["agent_backend"] = {"backend": "api", "api_provider": "gemini", "model": "gemini-2.5-pro", "effort": "medium"}
        base_env = {
            "PATH": "/usr/bin",
            "SYSTEMROOT": "C:\\Windows",
            "GEMINI_API_KEY": "AIza" + ("C" * 24),
            "OPENAI_API_KEY": "sk-" + "other-" + ("1" * 24),
            "ANTHROPIC_API_KEY": "sk-" + "ant-" + ("2" * 24),
        }
        env_agent = rtf._build_scrubbed_subprocess_env(spec_api, stage="agent", base_env=base_env)
        self.assertIn("GEMINI_API_KEY", env_agent)
        self.assertIn("SYSTEMROOT", env_agent)
        self.assertNotIn("OPENAI_API_KEY", env_agent)
        self.assertNotIn("ANTHROPIC_API_KEY", env_agent)

        for gpu_stage in ("cache", "steer"):
            env_gpu = rtf._build_scrubbed_subprocess_env(spec_api, stage=gpu_stage, base_env=base_env)
            self.assertNotIn("GEMINI_API_KEY", env_gpu)
            self.assertNotIn("OPENAI_API_KEY", env_gpu)
            self.assertNotIn("ANTHROPIC_API_KEY", env_gpu)

        with tempfile.TemporaryDirectory() as tmp:
            data_root = Path(tmp) / "data"
            # Confinement rejects paths outside talkfold/ and nested paths
            with self.assertRaisesRegex(rtf.TalkFoldError, "strictly inside"):
                rtf._resolve_confined_out_dir(Path(tmp) / "escape", data_root=data_root)
            with self.assertRaisesRegex(rtf.TalkFoldError, "direct child"):
                rtf._resolve_confined_out_dir(data_root / "structures" / "talkfold" / "a" / "b", data_root=data_root)
            with self.assertRaisesRegex(rtf.TalkFoldError, "invalid run directory name"):
                rtf._resolve_confined_out_dir(data_root / "structures" / "talkfold" / ".hidden", data_root=data_root)

            # Static ALL_ENV_VARS_TRACKED tuple literal stays in exact sync with ALLOWED_ENV_VARS
            self.assertEqual(rvc.ALL_ENV_VARS_TRACKED, tuple(sorted(fmodels.ALLOWED_ENV_VARS)))

            # Hidden or non-MSA msa_relpath and secret-like dict keys are rejected fail-closed
            bad_msa = copy.deepcopy(spec_api)
            bad_msa["chains"][0]["msa_relpath"] = ".env"
            with self.assertRaisesRegex(rtf.TalkFoldError, "msa_relpath"):
                rtf.validate_steering_spec(bad_msa)
            bad_msa2 = copy.deepcopy(spec_api)
            bad_msa2["chains"][0]["msa_relpath"] = "notes.txt"
            with self.assertRaisesRegex(rtf.TalkFoldError, "msa_relpath"):
                rtf.validate_steering_spec(bad_msa2)
            with self.assertRaisesRegex(rtf.TalkFoldError, "secret"):
                rtf._check_no_secrets_recursive({"sk-" + "secretkey-" + ("9" * 20): 1}, "test")

            work_dir = data_root / "structures" / "talkfold_work" / "run-stage-test"
            with patch.object(
                rtf,
                "probe_bwrap_namespaces",
                return_value={"binary_found": True, "namespaces_supported": False, "detail": "No permissions"},
            ):
                with self.assertRaisesRegex(rtf.TalkFoldError, "bwrap user namespaces"):
                    rtf.run_local(STARTER_FIXTURES[1], out_dir=work_dir, stage="all", data_root=data_root)

            # run_local rejects Desk bundle root (--out under talkfold/) and non-existent steer dir
            fake_py = Path(tmp) / "fake_python"
            fake_py.write_text("#!/bin/sh\n", encoding="utf-8")
            if os.name == "posix":
                os.chmod(fake_py, 0o755)
            with self.assertRaisesRegex(rtf.TalkFoldError, "strictly inside"):
                rtf.run_local(
                    STARTER_FIXTURES[1],
                    out_dir=data_root / "structures" / "talkfold" / "wrong-root",
                    stage="cache",
                    talkfold_python=fake_py,
                    data_root=data_root,
                )
            with self.assertRaisesRegex(rtf.TalkFoldError, "expected existing working directory"):
                rtf.run_local(
                    STARTER_FIXTURES[1],
                    out_dir=data_root / "structures" / "talkfold_work" / "missing-for-steer",
                    stage="steer",
                    talkfold_python=fake_py,
                    data_root=data_root,
                )

            # PEP 405 venv symlink python is accepted (unresolved) on POSIX; Desk root remains untouched
            py_arg = fake_py
            if os.name == "posix":
                py_link = Path(tmp) / "venv_python_symlink"
                py_link.symlink_to(fake_py)
                py_arg = py_link

            with patch.object(rtf, "_run_subprocess_bounded", return_value=(0, "ok")) as mock_run:
                res_cache = rtf.run_local(
                    STARTER_FIXTURES[1], out_dir=work_dir, stage="cache", talkfold_python=py_arg, data_root=data_root
                )
                self.assertEqual(res_cache["status"], "ok")
                self.assertIn("regen talkfold package", res_cache["next_step"])
                self.assertEqual(mock_run.call_args[0][0][0], str(py_arg))
                # Re-running cache on existing dir is refused
                with self.assertRaisesRegex(rtf.TalkFoldError, "existing output directory"):
                    rtf.run_local(
                        STARTER_FIXTURES[1], out_dir=work_dir, stage="cache", talkfold_python=py_arg, data_root=data_root
                    )
                res_steer = rtf.run_local(
                    STARTER_FIXTURES[1], out_dir=work_dir, stage="steer", talkfold_python=py_arg, data_root=data_root
                )
                self.assertEqual(res_steer["stage"], "steer")
            self.assertFalse((data_root / "structures" / "talkfold").exists())

            # Resuming stage refuses symlinked _talkfold_target_input.json
            if os.name == "posix":
                tgt_json = work_dir / "_talkfold_target_input.json"
                victim = Path(tmp) / "victim.txt"
                victim.write_text("untouched", encoding="utf-8")
                tgt_json.unlink()
                tgt_json.symlink_to(victim)
                with self.assertRaisesRegex(rtf.TalkFoldError, "symlinked"):
                    rtf.run_local(
                        STARTER_FIXTURES[1], out_dir=work_dir, stage="steer", talkfold_python=py_arg, data_root=data_root
                    )
                self.assertEqual(victim.read_text(encoding="utf-8"), "untouched")
                tgt_json.unlink()

            # Provenance receipts get monotonic unique names and standard {action, when, payload, outputs} envelope
            prov_files = list((data_root / "provenance").glob("*_talkfold_run_local.json"))
            self.assertEqual(len(prov_files), 2)
            pdoc = json.loads(prov_files[0].read_text(encoding="utf-8"))
            self.assertEqual(set(pdoc.keys()), {"action", "when", "payload", "outputs"})

            # Non-zero exit redacts secret from stderr/output tail
            fake_secret = "sk-" + "leaked-" + ("7" * 24)
            with patch.object(rtf, "_run_subprocess_bounded", return_value=(1, f"failed key={fake_secret}")):
                with self.assertRaises(rtf.TalkFoldError) as ctx:
                    rtf.run_local(
                        STARTER_FIXTURES[1], out_dir=work_dir, stage="steer", talkfold_python=py_arg, data_root=data_root
                    )
                self.assertNotIn(fake_secret, str(ctx.exception))
                self.assertIn("[REDACTED]", str(ctx.exception))

            # Malformed/empty colab_cu_json is rejected fail-closed
            bad_cu1 = Path(tmp) / "empty_cu.json"
            bad_cu1.write_text(json.dumps({"nested": {"cu_delta": 0.5}}), encoding="utf-8")
            with self.assertRaisesRegex(rtf.TalkFoldError, "recognized flat audit keys"):
                rtf._load_optional_colab_cu_audit(bad_cu1)
            bad_cu2 = Path(tmp) / "bad_bool_cu.json"
            bad_cu2.write_text(json.dumps({"cu_delta": 0.5, "sessions_clear_after": "yes"}), encoding="utf-8")
            with self.assertRaisesRegex(rtf.TalkFoldError, "boolean"):
                rtf._load_optional_colab_cu_audit(bad_cu2)

            # build_virtual_cell_study.py emit protects frozen 11-entry snapshot & fails on missing/tampered pin
            import importlib.util

            study_dir = REPO_ROOT / "studies" / "virtual-cell-tool-ecosystem-2026-12-02"
            sp = importlib.util.spec_from_file_location("vc_study_mod", study_dir / "build_virtual_cell_study.py")
            assert sp is not None and sp.loader is not None
            vc_study_mod = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(vc_study_mod)
            empty_study_out = Path(tmp) / "study_empty"
            empty_study_out.mkdir()
            self.assertEqual(vc_study_mod.main(["emit", "--out-dir", str(empty_study_out)]), 2)
            pinned_study_out = Path(tmp) / "study_pinned"
            pinned_study_out.mkdir()
            (pinned_study_out / "catalog_snapshot.json").write_bytes((study_dir / "catalog_snapshot.json").read_bytes())
            self.assertEqual(vc_study_mod.main(["emit", "--out-dir", str(pinned_study_out)]), 0)
            self.assertEqual(vc_study_mod.main(["check", "--out-dir", str(pinned_study_out)]), 0)
            # Tampering embedded catalog inside catalog_snapshot.json fails closed on emit and check
            tampered_snap = json.loads((pinned_study_out / "catalog_snapshot.json").read_text(encoding="utf-8"))
            tampered_snap["catalog"]["updated_on"] = "2026-12-99"
            (pinned_study_out / "catalog_snapshot.json").write_bytes(
                (json.dumps(tampered_snap, indent=2, sort_keys=True) + "\n").encode("utf-8")
            )
            self.assertEqual(vc_study_mod.main(["emit", "--out-dir", str(pinned_study_out)]), 2)
            self.assertEqual(vc_study_mod.main(["check", "--out-dir", str(pinned_study_out)]), 2)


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

            # experimental_pdb_reference stays pending via real ImportError branch when Biopython is absent
            ref_pdb = root / "ref_4qnq.cif"
            ref_pdb.write_text((raw_dir / "b0_sample_0.cif").read_text(encoding="utf-8"), encoding="utf-8")
            out_dir_nobio = data_root / "structures" / "talkfold" / "bclxl-test-nobio"
            with patch.dict(sys.modules, {"Bio": None}):
                verified_nobio = rtf.package_talkfold_run(
                    raw_dir,
                    spec_path=STARTER_FIXTURES[1],
                    out_dir=out_dir_nobio,
                    reference_pdb=ref_pdb,
                    data_root=data_root,
                )
            self.assertTrue(verified_nobio["verified"])
            self.assertEqual(verified_nobio["structure_compare_status"], "biopython_not_installed")
            neg_by_kind = {c["kind"]: c for c in verified_nobio["negative_controls"]}
            self.assertEqual(neg_by_kind["experimental_pdb_reference"]["status"], "pending")
            self.assertIsNone(neg_by_kind["experimental_pdb_reference"]["artifact_filename"])
            # Pure-stdlib structure_compare.verify_manifest contract runs on every OS/Python matrix
            m_info = struct_cmp.verify_manifest(out_dir_nobio / "manifest.json", out_dir_nobio / "sample_0.cif")
            self.assertEqual(m_info["output_field"], "files")
            self.assertGreaterEqual(m_info["outputs_verified"], 6)
            self.assertEqual(Path(m_info["manifest_path"]).resolve(), (out_dir_nobio / "manifest.json").resolve())

            # Failed pre-publish verification leaves zero stranded directory in talkfold/
            stranded_out = data_root / "structures" / "talkfold" / "bclxl-preverify-fail"
            with patch.object(
                rtf,
                "verify_talkfold_bundle",
                return_value={"bundle_id": stranded_out.name, "verified": False, "error": "injected"},
            ):
                with self.assertRaisesRegex(rtf.TalkFoldError, "pre-publish verification"):
                    rtf.package_talkfold_run(raw_dir, spec_path=STARTER_FIXTURES[1], out_dir=stranded_out, data_root=data_root)
            self.assertFalse(stranded_out.exists())

            # NO-OP run with host path in copied_from sanitizes cleanly and marks reversed_or_noop_prompt recorded
            raw_noop = root / "raw_noop"
            _make_raw_talkfold_dir(raw_noop, is_noop=True, copied_from_host_path=True)
            out_noop = data_root / "structures" / "talkfold" / "bclxl-noop-01"
            verified_noop = rtf.package_talkfold_run(
                raw_noop,
                spec_path=STARTER_FIXTURES[1],
                out_dir=out_noop,
                upstream_ref="abcdef1234567890",
                data_root=data_root,
            )
            self.assertTrue(verified_noop["verified"])
            self.assertTrue(verified_noop["is_noop"])
            self.assertEqual(verified_noop["upstream_talkfold_ref"], "abcdef1234567890")
            self.assertEqual(verified_noop["tto_metrics"].get("copied_from"), "b0_sample_0.cif")
            noop_ctrls = {c["kind"]: c for c in verified_noop["negative_controls"]}
            self.assertEqual(noop_ctrls["reversed_or_noop_prompt"]["status"], "recorded")

            # Baseline-cache confidence.json (is_baseline=true) is refused from packaging as a steered run
            raw_base_only = root / "raw_base_only"
            _make_raw_talkfold_dir(raw_base_only)
            base_conf = json.loads((raw_base_only / "confidence.json").read_text(encoding="utf-8"))
            base_conf["tto_metrics"]["is_baseline"] = True
            (raw_base_only / "confidence.json").write_text(json.dumps(base_conf), encoding="utf-8")
            with self.assertRaisesRegex(rtf.TalkFoldError, "is_baseline"):
                rtf.package_talkfold_run(
                    raw_base_only,
                    spec_path=STARTER_FIXTURES[1],
                    out_dir=data_root / "structures" / "talkfold" / "bclxl-base-only",
                    data_root=data_root,
                )

            # XSS extension guard: receipt declaring .html/.svg/.js is rejected fail-closed
            xss_bundle = data_root / "structures" / "talkfold" / "bclxl-xss"
            rtf.package_talkfold_run(raw_dir, spec_path=STARTER_FIXTURES[1], out_dir=xss_bundle, data_root=data_root)
            html_payload = b"<script>alert(1)</script>"
            (xss_bundle / "evil.html").write_bytes(html_payload)
            xrec = json.loads((xss_bundle / "receipt.json").read_text(encoding="utf-8"))
            xrec["files"].append({
                "path": "evil.html",
                "bytes": len(html_payload),
                "sha256": hashlib.sha256(html_payload).hexdigest(),
            })
            (xss_bundle / "receipt.json").write_bytes((json.dumps(xrec, indent=2) + "\n").encode("utf-8"))
            bad_xss = rtf.verify_talkfold_bundle(xss_bundle)
            self.assertFalse(bad_xss["verified"])
            self.assertIn("disallowed", bad_xss["error"])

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
                server = ThreadingHTTPServer(("127.0.0.1", 0), regen_desk.make_handler(desk))
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    # 1. GET /api/talkfold/runs returns both bundles (and ignores dot-prefixed staging dirs)
                    (tf_root / ".staging.tmp.123").mkdir()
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

                    # 2. Area & repo filters return only verified matching bundles
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("GET", "/api/talkfold/runs?area=senescence&repo=geroscience-compound-atlas")
                    resp = conn.getresponse()
                    filtered = json.loads(resp.read().decode("utf-8"))
                    conn.close()
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(filtered["total_count"], 1)
                    self.assertEqual(filtered["bundles"][0]["bundle_id"], "2026-12-31-bclxl-good")

                    # 3. Unknown/duplicate query params -> 400; POST execution -> 404/405
                    for bad_q in ("/api/talkfold/runs?bogus=1", "/api/talkfold/runs?area=a&area=b"):
                        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                        conn.request("GET", bad_q)
                        resp = conn.getresponse()
                        resp.read()
                        conn.close()
                        self.assertEqual(resp.status, 400)

                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    conn.request("POST", "/api/talkfold/runs", body=b"{}", headers={"Content-Type": "application/json"})
                    resp = conn.getresponse()
                    resp.read()
                    conn.close()
                    self.assertIn(resp.status, (404, 405))

                    # 4. Verified artifacts download with 200 + attachment + sandbox CSP; receipt.json works too
                    for fname, exp_ct, needle in (
                        ("sample_0.cif", "text/plain", "data_mini"),
                        ("receipt.json", "application/json", "talkfold-run-bundle/1"),
                    ):
                        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                        conn.request("GET", f"/api/talkfold/artifact/2026-12-31-bclxl-good/{fname}")
                        resp = conn.getresponse()
                        body = resp.read().decode("utf-8")
                        ct = resp.getheader("Content-Type", "")
                        cd = resp.getheader("Content-Disposition", "")
                        csp = resp.getheader("Content-Security-Policy", "")
                        conn.close()
                        self.assertEqual(resp.status, 200)
                        self.assertIn(exp_ct, ct)
                        self.assertIn("attachment", cd)
                        self.assertIn("sandbox", csp)
                        self.assertIn(needle, body)

                    for bad_url in (
                        "/api/talkfold/artifact/2026-12-31-bclxl-tampered/sample_0.cif",
                        "/api/talkfold/artifact/2026-12-31-bclxl-good/..%2Freceipt.json",
                        "/api/talkfold/artifact/..%2F/receipt.json",
                        "/api/talkfold/artifact/2026-12-31-bclxl-good/missing.cif",
                        "/api/talkfold/artifact/2026-12-31-bclxl-good/sub/sample_0.cif",
                    ):
                        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                        conn.request("GET", bad_url)
                        resp = conn.getresponse()
                        resp.read()
                        conn.close()
                        self.assertEqual(resp.status, 404, f"expected 404 for {bad_url}")
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
                    server.server_close()
                    desk.executor.shutdown(wait=True)

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython + NumPy required for live structure_compare integration")
    def test_real_biopython_structure_compare_and_manifest_integration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / "data"
            raw_dir = root / "raw"
            _make_raw_talkfold_dir(raw_dir)
            ref_pdb = root / "ref_4qnq.cif"
            ref_pdb.write_text(_mini_cif(0.0), encoding="utf-8")
            out_dir = data_root / "structures" / "talkfold" / "bclxl-live-bio"
            verified = rtf.package_talkfold_run(
                raw_dir,
                spec_path=STARTER_FIXTURES[1],
                out_dir=out_dir,
                reference_pdb=ref_pdb,
                data_root=data_root,
            )
            self.assertTrue(verified["verified"])
            self.assertEqual(verified["structure_compare_status"], "computed")
            self.assertGreater(verified["samples"][0]["rmsd_vs_baseline_ca"], 0.0)
            self.assertIsNotNone(verified["samples"][0]["rmsd_vs_reference_ca"])
            neg_by_kind = {c["kind"]: c for c in verified["negative_controls"]}
            self.assertEqual(neg_by_kind["experimental_pdb_reference"]["status"], "recorded")
            m_info = struct_cmp.verify_manifest(out_dir / "manifest.json", out_dir / "sample_0.cif")
            self.assertEqual(m_info["output_field"], "files")
            self.assertGreaterEqual(m_info["outputs_verified"], 6)
            self.assertEqual(Path(m_info["manifest_path"]).resolve(), (out_dir / "manifest.json").resolve())

    def test_mcp_server_never_exposes_talkfold_execution_tools(self) -> None:
        tool_names = {t["name"] for t in regen_mcp.TOOLS}
        self.assertGreater(len(tool_names), 0)
        for name in tool_names:
            self.assertNotIn("talkfold", name.lower())


class TalkFoldColabRunnerOfflineTests(unittest.TestCase):
    def test_colab_runner_guards_stage_backbone_license_and_checkpoint_sha256(self) -> None:
        spec, _ = rtf.load_and_validate_spec(STARTER_FIXTURES[1])
        # Valid cache/steer requests pass
        tf_colab.validate_runner_request(spec, stage="cache")
        tf_colab.validate_runner_request(spec, stage="steer")

        # --stage agent unconditionally refused on Colab
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "stay on the host"):
            tf_colab.validate_runner_request(spec, stage="agent")

        # Unsafe leading-dash --talkfold-ref rejected
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "unsafe --talkfold-ref"):
            tf_colab.validate_runner_request(spec, stage="cache", talkfold_ref="--upload-pack=evil")

        # Non-boltz2 backbone refused cleanly on Colab runner
        of3_spec = copy.deepcopy(spec)
        of3_spec["backbone"] = "of3"
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "boltz2"):
            tf_colab.validate_runner_request(of3_spec, stage="cache")

        # Claude / Anthropic forbidden per MITNC-1.0 (backend, api_provider, and model)
        bad_spec = copy.deepcopy(spec)
        bad_spec["agent_backend"]["backend"] = "claude"
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "MITNC-1.0"):
            tf_colab.validate_runner_request(bad_spec, stage="cache")

        bad_model_spec = copy.deepcopy(spec)
        bad_model_spec["agent_backend"] = {"backend": "api", "api_provider": "openai", "model": "anthropic/claude-4", "effort": "medium"}
        with self.assertRaisesRegex(tf_colab.ColabRunnerError, "MITNC-1.0"):
            tf_colab.validate_runner_request(bad_model_spec, stage="cache")

        # Checkpoint and mols.tar SHA-256 mismatch unlink corrupt files before load/extract
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "boltz2_conf.ckpt"
            ckpt.write_bytes(b"corrupt checkpoint bytes")
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "mismatch"):
                tf_colab.verify_checkpoint_file(ckpt, expected_bytes=24, expected_sha256="0" * 64)
            self.assertFalse(ckpt.exists(), "corrupt checkpoint must be unlinked on mismatch")

            mols_t = Path(tmp) / "mols.tar"
            mols_t.write_bytes(b"corrupt mols tar")
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "mismatch"):
                tf_colab.verify_mols_archive(mols_t, expected_sha256="0" * 64)
            self.assertFalse(mols_t.exists(), "corrupt mols.tar must be unlinked on mismatch")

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

            # 3. Dot-prefixed traversal paths like ./../escape.txt are never stripped into safe names
            evil_dot = root / "dot_trav.tar.gz"
            with tarfile.open(evil_dot, "w:gz") as tf:
                info = tarfile.TarInfo(name="./../escape.txt")
                payload = b"escape"
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "unsafe member path"):
                tf_colab.safe_extract_tar(evil_dot, root / "out3")
            with self.assertRaisesRegex(rtf.TalkFoldError, "unsafe path"):
                rtf._safe_extract_tar(evil_dot, root / "out4")

            # 4. allowed_prefix="mols/" prevents mols.tar from overwriting boltz2_conf.ckpt
            evil_overwrite = root / "mols_overwrite.tar"
            with tarfile.open(evil_overwrite, "w") as tf:
                info = tarfile.TarInfo(name="boltz2_conf.ckpt")
                payload = b"pwned"
                info.size = len(payload)
                tf.addfile(info, io.BytesIO(payload))
            with self.assertRaisesRegex(tf_colab.ColabRunnerError, "outside allowed prefix"):
                tf_colab.safe_extract_tar(evil_overwrite, root / "out5", allowed_prefix="mols/")

    def test_structure_compare_schema_extraction_errors_and_single_pass_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_root = root / "data"
            raw_dir = root / "raw"
            _make_raw_talkfold_dir(raw_dir)
            ref_pdb = root / "ref_4qnq.cif"
            ref_pdb.write_text(_mini_cif(0.0), encoding="utf-8")

            def fake_compare(ref_p, cand_p, **kwargs):
                is_ref = Path(ref_p) == ref_pdb
                return {
                    "schema_version": 1,
                    "reference": {"path": "/home/alice/secret/ref.cif", "chain": "A"},
                    "candidate": {"path": "/home/alice/secret/cand.cif", "chain": "A"},
                    "alignment": {
                        "paired_residues": 4,
                        "identical_residues": 4,
                        "sequence_identity": 1.0,
                        "reference_coverage": 1.0,
                        "candidate_coverage": 1.0,
                        "matched_ca_atoms": 4,
                        "ca_rmsd_angstrom": 0.42 if is_ref else 1.35,
                    },
                    "partner": {
                        "reference_chain": "B",
                        "candidate_chain": "B",
                        "pose_ca_rmsd_angstrom": 2.1,
                        "ca_contacts": {
                            "cutoff_angstrom": 8.0,
                            "reference_count": 10,
                            "candidate_count": 14,
                            "recovered_count": 9,
                        },
                    },
                }

            fake_bio = type("FakeMod", (), {})()
            fake_np = type("FakeMod", (), {})()
            out_dir = data_root / "structures" / "talkfold" / "bclxl-compare-ok"
            with patch.dict(sys.modules, {"Bio": fake_bio, "numpy": fake_np}), \
                    patch.object(rtf.struct_cmp, "compare", side_effect=fake_compare):
                verified = rtf.package_talkfold_run(
                    raw_dir,
                    spec_path=STARTER_FIXTURES[1],
                    out_dir=out_dir,
                    reference_pdb=ref_pdb,
                    data_root=data_root,
                )
            self.assertTrue(verified["verified"])
            self.assertEqual(verified["structure_compare_status"], "computed")
            self.assertEqual(verified["samples"][0]["rmsd_vs_baseline_ca"], 1.35)
            self.assertEqual(verified["samples"][0]["rmsd_vs_reference_ca"], 0.42)
            self.assertEqual(verified["samples"][0]["contact_delta_vs_baseline"], 4)
            neg_by_kind = {c["kind"]: c for c in verified["negative_controls"]}
            self.assertEqual(neg_by_kind["experimental_pdb_reference"]["status"], "recorded")
            self.assertEqual(neg_by_kind["experimental_pdb_reference"]["artifact_filename"], "structure_compare.json")
            cmp_text = (out_dir / "structure_compare.json").read_text(encoding="utf-8")
            self.assertNotIn("/home/alice", cmp_text)

            # Comparison error embedding POSIX & Windows host paths sanitizes cleanly without crashing
            out_err = data_root / "structures" / "talkfold" / "bclxl-compare-err"
            with patch.dict(sys.modules, {"Bio": fake_bio, "numpy": fake_np}), \
                    patch.object(
                        rtf.struct_cmp,
                        "compare",
                        side_effect=ValueError("bad file /home/alice/x.cif and C:\\Users\\alice\\y.cif"),
                    ):
                v_err = rtf.package_talkfold_run(
                    raw_dir,
                    spec_path=STARTER_FIXTURES[1],
                    out_dir=out_err,
                    reference_pdb=ref_pdb,
                    data_root=data_root,
                )
            self.assertTrue(v_err["verified"])
            self.assertEqual(v_err["structure_compare_status"], "comparison_error")
            err_doc = json.loads((out_err / "structure_compare.json").read_text(encoding="utf-8"))
            err_flat = json.dumps(err_doc)
            self.assertNotIn("alice", err_flat)
            self.assertIn("y.cif", err_doc["samples"][0]["vs_baseline_error"])
            err_ctrls = {c["kind"]: c for c in v_err["negative_controls"]}
            self.assertEqual(err_ctrls["experimental_pdb_reference"]["status"], "pending")

            # Valid read_talkfold_artifact reads target artifact exactly once (single-pass TOCTOU-free)
            opened_names: list[str] = []
            orig_hash = rtf._hash_regular_file_limited

            def _counting_hash(path, **kw):
                opened_names.append(path.name)
                return orig_hash(path, **kw)

            with patch.object(rtf, "_hash_regular_file_limited", side_effect=_counting_hash):
                blob, ctype = rtf.read_talkfold_artifact(data_root / "structures" / "talkfold", out_dir.name, "sample_0.cif")
            self.assertEqual(ctype, "text/plain; charset=utf-8")
            self.assertEqual(blob, (out_dir / "sample_0.cif").read_bytes())
            self.assertEqual(opened_names.count("sample_0.cif"), 1)

            # Disk tamper before read_talkfold_artifact fails closed
            (out_dir / "sample_0.cif").write_bytes((out_dir / "sample_0.cif").read_bytes() + b"\n# raced\n")
            with self.assertRaisesRegex(FileNotFoundError, "not verified"):
                rtf.read_talkfold_artifact(data_root / "structures" / "talkfold", out_dir.name, "sample_0.cif")

    def test_colab_runner_cache_to_steer_to_package_contract_including_noop(self) -> None:
        """Offline end-to-end producer->consumer contract test for cache -> steer -> package."""
        import types

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_p = STARTER_FIXTURES[1]
            spec, spec_sha = rtf.load_and_validate_spec(spec_p)

            class FakeChainSpec:
                def __init__(self, **kw):
                    self.__dict__.update(kw)

            class FakeTargetSpec:
                def __init__(self, **kw):
                    self.__dict__.update(kw)

            class FakeSteeringConfig:
                def __init__(self, **kw):
                    self.__dict__.update(kw)

            class FakeBaseline:
                def __init__(self):
                    self.ranking_score = 0.88
                    self.token_map = [{"asym_id": 0, "is_protein": True}] * 4

            class FakeRollout:
                def __init__(self, cif_paths, is_noop, baseline_cif_path=None):
                    self.cif_paths = cif_paths
                    self.is_noop = is_noop
                    self.ranking_scores = [0.89 + 0.01 * i for i in range(len(cif_paths))]
                    self.tto_metrics = (
                        {"is_noop": True, "copied_from": str(baseline_cif_path or cif_paths[0]), "best_loss": 0.0}
                        if is_noop
                        else {"best_loss": 0.12, "steps": 40}
                    )

            class FakeBoltz2Runner:
                def __init__(self, **kw):
                    self.kw = kw

                def dump_baseline(self, target_spec, out_dir, *, num_samples=1, **kw):
                    out_p = Path(out_dir)
                    (out_p / "b0_sample_0.cif").write_text(_mini_cif(0.0), encoding="utf-8")
                    for i in range(num_samples):
                        (out_p / f"sample_{i}.cif").write_text(_mini_cif(0.0), encoding="utf-8")
                    (out_p / "x0_extra.npz").write_bytes(b"npz")
                    (out_p / "di0_lite.npz").write_bytes(b"di0")
                    (out_p / "token_map.json").write_text(
                        json.dumps([{"asym_id": 0, "is_protein": True}] * 4), encoding="utf-8"
                    )
                    (out_p / "meta.json").write_text(json.dumps({"ranking_scores": [0.88] * num_samples}), encoding="utf-8")
                    (out_p / "confidence.json").write_text(
                        json.dumps({
                            "target_id": target_spec.target_id,
                            "samples": [{"sample_idx": i, "ranking_score": 0.88} for i in range(num_samples)],
                            "tto_metrics": {"is_baseline": True},
                        }),
                        encoding="utf-8",
                    )
                    return FakeBaseline()

                def steer_and_rollout(self, target_spec, edit_path, out_dir, *, steering_cfg, baseline_cif_path, **kw):
                    assert steering_cfg.final_recycle_only is True
                    assert steering_cfg.keep_weight == 0.0
                    assert steering_cfg.zreg_weight == 0.0
                    out_p = Path(out_dir)
                    edit_doc = json.loads(Path(edit_path).read_text(encoding="utf-8"))
                    is_noop = len(edit_doc.get("clauses", [])) == 0
                    if is_noop:
                        # Exercise upstream copy_baseline_noop non-sample_N.cif remapping (b0_sample_0.cif -> sample_0.cif)
                        cifs = [Path(baseline_cif_path)]
                        for i in range(1, steering_cfg.num_samples):
                            p = out_p / f"sample_{i}.cif"
                            p.write_text(_mini_cif(0.0), encoding="utf-8")
                            cifs.append(p)
                    else:
                        cifs = []
                        for i in range(steering_cfg.num_samples):
                            p = out_p / f"sample_{i}.cif"
                            p.write_text(_mini_cif(0.5 + i), encoding="utf-8")
                            cifs.append(p)
                    (out_p / "confidence.json").write_text(
                        json.dumps({
                            "target_id": target_spec.target_id,
                            "is_noop": is_noop,
                            "samples": [{"sample_idx": i, "ranking_score": 0.89 + 0.01 * i} for i in range(len(cifs))],
                            "tto_metrics": {"is_noop": True, "copied_from": str(baseline_cif_path)} if is_noop else {"best_loss": 0.12},
                        }),
                        encoding="utf-8",
                    )
                    return FakeRollout(cifs, is_noop, baseline_cif_path)

            def fake_verify_edit(ws_dir, chain_ids, is_protein):
                assert (Path(ws_dir) / "di0.npz").is_file(), "di0_lite.npz must be staged as di0.npz"
                ed = json.loads((Path(ws_dir) / "edit.json").read_text(encoding="utf-8"))
                if not isinstance(ed.get("clauses"), list):
                    return "INVALID", {"error": "clauses must be list"}, None
                return "VALID", {"n_clauses": len(ed["clauses"])}, ed

            mod_tf = types.ModuleType("talkfold")
            mod_types = types.ModuleType("talkfold.types")
            mod_types.ChainSpec = FakeChainSpec
            mod_types.TargetSpec = FakeTargetSpec
            mod_types.SteeringConfig = FakeSteeringConfig
            mod_backbones = types.ModuleType("talkfold.backbones")
            mod_b2 = types.ModuleType("talkfold.backbones.boltz2")
            mod_b2.Boltz2Runner = FakeBoltz2Runner
            mod_agent = types.ModuleType("talkfold.agent")
            mod_ver = types.ModuleType("talkfold.agent.verifier")
            mod_ver.verify_edit_json = fake_verify_edit

            fake_mods = {
                "talkfold": mod_tf,
                "talkfold.types": mod_types,
                "talkfold.backbones": mod_backbones,
                "talkfold.backbones.boltz2": mod_b2,
                "talkfold.agent": mod_agent,
                "talkfold.agent.verifier": mod_ver,
            }
            fake_cache_meta = {"boltz2_conf_ckpt": {"verified_before_load": True}, "mols_tar_verified": True}
            work_out = root / "tf_work"
            data_root = root / "data"

            with patch.dict(sys.modules, fake_mods), \
                    patch.object(tf_colab, "ensure_boltz2_cache", return_value=fake_cache_meta), \
                    patch.object(tf_colab, "_gpu_telemetry", return_value={"cuda_available": True, "gpu_name": "MockGPU"}):
                rc_cache = tf_colab.main([
                    "--stage", "cache", "--spec", str(spec_p), "--out-dir", str(work_out), "--in-venv"
                ])
                self.assertEqual(rc_cache, 0)
                cache_tar = work_out / "talkfold_cache_bundle.tar.gz"
                self.assertTrue(cache_tar.is_file())
                # Verify all 3 baseline samples were archived for multi-sample NO-OP controls
                with tarfile.open(cache_tar, "r:gz") as tf:
                    names = set(tf.getnames())
                self.assertTrue({"b0_sample_0.cif", "sample_0.cif", "sample_1.cif", "sample_2.cif", "cache_manifest.json"}.issubset(names))

                # Invalid edit.json fails closed (exit 2) and writes error stage_status.json
                bad_edit = root / "bad_edit.json"
                bad_edit.write_text(json.dumps({"clauses": "not-a-list"}), encoding="utf-8")
                rc_bad = tf_colab.main([
                    "--stage", "steer", "--spec", str(spec_p), "--cache-tar", str(cache_tar),
                    "--edit-json", str(bad_edit), "--out-dir", str(work_out), "--in-venv",
                ])
                self.assertEqual(rc_bad, 2)
                self.assertEqual(json.loads((work_out / "stage_status.json").read_text())["status"], "error")

                # Cross-stage binding mismatches fail closed (wrong spec, wrong seed, negative seed, forbidden backend)
                noop_edit = root / "noop_edit.json"
                noop_edit.write_text(json.dumps({"clauses": [], "free_residues": []}), encoding="utf-8")
                self.assertEqual(
                    tf_colab.main([
                        "--stage", "steer", "--spec", str(STARTER_FIXTURES[0]), "--cache-tar", str(cache_tar),
                        "--edit-json", str(noop_edit), "--out-dir", str(work_out), "--in-venv",
                    ]),
                    2,
                )
                self.assertEqual(
                    tf_colab.main([
                        "--stage", "steer", "--spec", str(spec_p), "--seed-idx", "1", "--cache-tar", str(cache_tar),
                        "--edit-json", str(noop_edit), "--out-dir", str(work_out), "--in-venv",
                    ]),
                    2,
                )
                self.assertEqual(
                    tf_colab.main([
                        "--stage", "cache", "--spec", str(spec_p), "--seed-idx", "-1",
                        "--out-dir", str(work_out), "--in-venv",
                    ]),
                    2,
                )
                bad_be = copy.deepcopy(spec)
                bad_be["agent_backend"]["backend"] = "claude_code"
                with self.assertRaisesRegex(tf_colab.ColabRunnerError, "MITNC|forbidden"):
                    tf_colab.validate_runner_request(bad_be, stage="cache")

                # Valid NO-OP edit.json remaps b0_sample_0.cif -> sample_0.cif and packages cleanly
                rc_noop = tf_colab.main([
                    "--stage", "steer", "--spec", str(spec_p), "--cache-tar", str(cache_tar),
                    "--edit-json", str(noop_edit), "--out-dir", str(work_out), "--in-venv",
                ])
                self.assertEqual(rc_noop, 0)
                steer_tar = work_out / "talkfold_steer_bundle.tar.gz"
                # Packaging rejects cross-stage spec or seed mismatch
                with self.assertRaisesRegex(rtf.TalkFoldError, "target_id mismatch|spec_sha256 mismatch"):
                    rtf.package_talkfold_run(
                        steer_tar,
                        spec_path=STARTER_FIXTURES[0],
                        out_dir=data_root / "structures" / "talkfold" / "contract-wrong-spec",
                        data_root=data_root,
                    )
                with self.assertRaisesRegex(rtf.TalkFoldError, "seed_idx mismatch"):
                    rtf.package_talkfold_run(
                        steer_tar,
                        spec_path=spec_p,
                        seed_idx=1,
                        out_dir=data_root / "structures" / "talkfold" / "contract-wrong-seed",
                        data_root=data_root,
                    )
                pkg = rtf.package_talkfold_run(
                    steer_tar,
                    spec_path=spec_p,
                    out_dir=data_root / "structures" / "talkfold" / "contract-noop-01",
                    data_root=data_root,
                )
                self.assertTrue(pkg["verified"])
                self.assertTrue(pkg["is_noop"])
                self.assertEqual(len(pkg["samples"]), 3)
                self.assertEqual(pkg["tto_metrics"].get("copied_from"), "b0_sample_0.cif")

                # Non-NO-OP steered run also works end-to-end and keeps reversed_or_noop_prompt pending
                steered_edit = root / "steered_edit.json"
                steered_edit.write_text(
                    json.dumps({"clauses": [{"type": "pair", "i": 1, "j": 3, "d_min": 8.0, "d_max": 12.0}], "free_residues": []}),
                    encoding="utf-8",
                )
                custom_ref = "0123456789abcdef0123456789abcdef01234567"
                rc_steered = tf_colab.main([
                    "--stage", "steer", "--spec", str(spec_p), "--cache-tar", str(cache_tar),
                    "--edit-json", str(steered_edit), "--out-dir", str(work_out),
                    "--talkfold-ref", custom_ref, "--in-venv",
                ])
                self.assertEqual(rc_steered, 0)
                pkg_steered = rtf.package_talkfold_run(
                    work_out / "talkfold_steer_bundle.tar.gz",
                    spec_path=spec_p,
                    out_dir=data_root / "structures" / "talkfold" / "contract-steered-01",
                    data_root=data_root,
                )
                self.assertTrue(pkg_steered["verified"])
                self.assertFalse(pkg_steered["is_noop"])
                self.assertEqual(pkg_steered["upstream_talkfold_ref"], custom_ref)
                st_ctrls = {c["kind"]: c for c in pkg_steered["negative_controls"]}
                self.assertEqual(st_ctrls["reversed_or_noop_prompt"]["status"], "pending")

    def test_ensure_boltz2_cache_cold_warm_and_interrupted_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache_dir = root / "boltz_cache"
            # Build synthetic mols.tar (mols/ALA.pkl) and boltz2_conf.ckpt
            src_mols = root / "mols.tar"
            with tarfile.open(src_mols, "w") as tf:
                blob = b"synthetic-ccd-ala"
                info = tarfile.TarInfo("mols/ALA.pkl")
                info.size = len(blob)
                tf.addfile(info, io.BytesIO(blob))
            mols_sha = tf_colab.sha256_file(src_mols)
            ckpt_blob = b"synthetic-boltz2-checkpoint-payload"
            ckpt_sha = hashlib.sha256(ckpt_blob).hexdigest()

            downloads: list[str] = []

            def fake_dl(url: str, dst: Path, **kw) -> None:
                downloads.append(dst.name)
                if dst.name == "mols.tar":
                    dst.write_bytes(src_mols.read_bytes())
                else:
                    dst.write_bytes(ckpt_blob)

            fake_ckpt_meta = {"filename": "boltz2_conf.ckpt", "url": "https://example.invalid/ckpt", "expected_bytes": len(ckpt_blob), "expected_sha256": ckpt_sha}
            fake_mols_meta = {"filename": "mols.tar", "url": "https://example.invalid/mols.tar", "expected_sha256": mols_sha}

            with patch.object(tf_colab, "BOLTZ2_CONF_CKPT", fake_ckpt_meta), \
                    patch.object(tf_colab, "BOLTZ2_MOLS_TAR", fake_mols_meta), \
                    patch.object(tf_colab, "_curl_download", side_effect=fake_dl):
                # 1. Cold run downloads + extracts mols.tar atomically and verifies ckpt after extraction
                meta1 = tf_colab.ensure_boltz2_cache(cache_dir)
                self.assertTrue(meta1["mols_tar_verified"])
                self.assertTrue(meta1["boltz2_conf_ckpt"]["verified_before_load"])
                self.assertTrue((cache_dir / "mols" / "ALA.pkl").is_file())
                self.assertTrue((cache_dir / ".mols_complete.json").is_file())
                self.assertEqual(downloads, ["mols.tar", "boltz2_conf.ckpt"])

                # 2. Warm run skips downloads & re-extraction while still verifying checkpoint
                downloads.clear()
                meta2 = tf_colab.ensure_boltz2_cache(cache_dir)
                self.assertEqual(downloads, [])
                self.assertTrue(meta2["boltz2_conf_ckpt"]["verified_before_load"])

                # 3. Interrupted extraction recovery: missing sentinel forces clean re-extraction over existing mols/
                (cache_dir / ".mols_complete.json").unlink()
                (cache_dir / "mols" / "STALE.pkl").write_bytes(b"stale")
                meta3 = tf_colab.ensure_boltz2_cache(cache_dir)
                self.assertEqual(downloads, [])
                self.assertTrue((cache_dir / "mols" / "ALA.pkl").is_file())
                self.assertFalse((cache_dir / "mols" / "STALE.pkl").exists())
                self.assertTrue(meta3["boltz2_conf_ckpt"]["verified_before_load"])


if __name__ == "__main__":
    unittest.main()
