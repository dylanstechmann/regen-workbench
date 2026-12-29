"""Offline unit and invariant tests for the Colab Wave 1 complex folding study."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR = ROOT / "studies" / "colab-wave1-complex-folding-2026-12-27"
sys.path.insert(0, str(ROOT / "tools"))

import colab_dispatch as cd  # noqa: E402

try:
    import yaml  # noqa: F401
except ImportError:
    HAS_YAML = False
else:
    HAS_YAML = True


def _load_study_module(filename: str):
    path = STUDY_DIR / filename
    mod_name = f"colab_wave1_{path.stem}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


class ColabWave1StudyTests(unittest.TestCase):
    def test_wave1_study_manifests_preserve_epistemic_boundaries_and_cu_ceiling(self) -> None:
        targets = json.loads((STUDY_DIR / "targets_manifest.json").read_text(encoding="utf-8"))
        scorecard = json.loads((STUDY_DIR / "wave1_scorecard.json").read_text(encoding="utf-8"))
        readme = (STUDY_DIR / "README.md").read_text(encoding="utf-8")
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
        self.assertEqual(scorecard["models"]["boltz2"]["runtime_observed_struct"]["biopython_version"], "1.89")
        b2_weights = {w["filename"] for w in scorecard["models"]["boltz2"]["weights_observed"]}
        self.assertEqual(b2_weights, {"boltz2_conf.ckpt", "boltz2_aff.ckpt"})
        cu = scorecard["colab_cu_audit"]
        self.assertTrue(cu["within_ceiling"])
        self.assertLessEqual(cu["net_wave1_cu_spent"], 80.0)
        self.assertTrue(cu["all_allocated_sessions_stopped_cleanly"])
        for name, check in scorecard["local_manifest_verification"].items():
            self.assertTrue(check["structure_compare_verified"], f"Manifest check failed for {name}")
        by_id = {row["id"]: row for row in scorecard["structural_benchmarks"]}
        for row in scorecard["structural_benchmarks"]:
            for model_key in ("openfold3_v051", "boltz2_v221"):
                m = row[model_key]
                self.assertEqual(m["status"], "ok")
                for err_key in ("error", "structure_compare_error", "ligand_rmsd_error", "cross_model_error"):
                    self.assertIsNone(
                        m.get(err_key),
                        f"Succeeded row {row['id']}.{model_key} must not carry stale {err_key}: {m.get(err_key)}",
                    )
        for tid in ("usag1_bmp2_exploratory", "foxo4_p53_exploratory"):
            xm = by_id[tid]["cross_model_boltz2_vs_openfold3"]
            expected_contacts = f"`{xm['contacts_recovered']}/{xm['contacts_reference']}` contacts"
            self.assertIn(expected_contacts, readme, f"README missing exact {tid} contacts {expected_contacts}")
        self.assertNotIn("§3.", readme)
        self.assertIn("## Reproducing This Study", readme)

    def test_build_scorecard_cli_help_and_missing_data_exit_cleanly(self) -> None:
        bs = _load_study_module("build_scorecard.py")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                bs.cli_main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("--data-root", out.getvalue())

        with tempfile.TemporaryDirectory() as td:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                rc = bs.main(struct_root=Path(td))
            self.assertEqual(rc, 2)
            self.assertIn("Reproducing This Study", stderr.getvalue())

    def test_build_scorecard_end_to_end_in_isolated_temp_dir_and_cross_bundle_sha_check(self) -> None:
        bs = _load_study_module("build_scorecard.py")
        targets = json.loads((STUDY_DIR / "targets_manifest.json").read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as td:
            data_root = Path(td) / "ext_data"
            struct_root = data_root / "structures"

            manifest_dirs = (
                "colab-wave1-t4-smoke",
                "colab-wave1-openfold3-t4",
                "colab-wave1-openfold3-t4/bundle",
                "colab-wave1-boltz2-struct",
                "colab-wave1-boltz2-struct/bundle",
                "colab-wave1-boltz2-affinity-v2",
                "colab-wave1-boltz2-affinity-v2/bundle",
            )
            for rel in manifest_dirs:
                d = struct_root / rel
                d.mkdir(parents=True, exist_ok=True)
                (d / "dummy.txt").write_text("ok\n", encoding="utf-8")
            cd.write_structure_manifest(
                struct_root / "colab-wave1-t4-smoke",
                [struct_root / "colab-wave1-t4-smoke" / "dummy.txt"],
            )

            def _write_summary_pair(top_path: Path, doc_text: str) -> None:
                bundle_path = top_path.parent / "bundle" / top_path.name
                top_path.write_text(doc_text, encoding="utf-8")
                bundle_path.write_text(doc_text, encoding="utf-8")
                cd.write_structure_manifest(
                    top_path.parent,
                    [top_path.parent / "dummy.txt", top_path],
                )
                cd.write_structure_manifest(
                    bundle_path.parent,
                    [bundle_path.parent / "dummy.txt", bundle_path],
                )

            # Write one succeeded dispatch receipt so CU audit passes cleanly
            (struct_root / "colab-wave1-openfold3-t4" / "dispatch_receipt.json").write_text(
                json.dumps({
                    "session_name": "regen-w1-of3-t4",
                    "requested_gpu": "T4",
                    "high_mem_effective": True,
                    "dispatch_status": "succeeded",
                    "started_utc": "2026-12-28T00:00:00Z",
                    "finished_utc": "2026-12-28T00:05:00Z",
                    "elapsed_wall_seconds": 300.0,
                    "error": None,
                    "stop_error": None,
                    "preflight": {"usage": {"balance_cu": 2204.0}},
                    "postflight": {
                        "session_created": True,
                        "allocation_uncertain": False,
                        "session_stopped": True,
                        "sessions_clear_after": True,
                        "cu_delta": 1.0,
                        "end_usage": {"balance_cu": 2203.0},
                    },
                }),
                encoding="utf-8",
            )

            of3_targets = []
            b2_targets = []
            of3_evals = {}
            of3_struct_dir = struct_root / "colab-wave1-openfold3-t4" / "bundle" / "structures"
            of3_struct_dir.mkdir(parents=True, exist_ok=True)
            for t in targets["structural_targets"]:
                tid = t["id"]
                cif_file = of3_struct_dir / f"{tid}.cif"
                cif_file.write_text(f"data_{tid}\n", encoding="utf-8")
                cif_sha = cd.sha256_file(cif_file)
                # Deliberately include a superseded pre-patch error in of3_targets; of3_evals must override it!
                of3_targets.append({
                    "id": tid,
                    "status": "ok",
                    "structure_sha256": cif_sha,
                    "confidence": {"iptm": 0.85, "ptm": 0.9},
                    "structure_compare_error": "'_atom_site.occupancy'" if t.get("reference_cif") else None,
                })
                b2_row: dict[str, object] = {
                    "id": tid,
                    "status": "ok",
                    "structure_sha256": "b" * 64,
                    "confidence": {"iptm": 0.88, "ptm": 0.91},
                    "structure_compare": {
                        "alignment": {"ca_rmsd_angstrom": 0.9, "matched_ca_atoms": 50},
                        "biopython_version": "1.89",
                    },
                }
                if t.get("exploratory_no_pdb_reference"):
                    # Monomer/minimal cross_model dict (no partner key) tests defensive extraction
                    b2_row["cross_model_vs_openfold3"] = {
                        "alignment": {"ca_rmsd_angstrom": 1.5},
                        "reference": {"sha256": cif_sha},
                    }
                b2_targets.append(b2_row)
                if t.get("reference_cif"):
                    of3_evals[tid] = {
                        "openfold3_cif_sha256": cif_sha,
                        "pdb_id": t.get("pdb_id"),
                        "structure_compare": {
                            "alignment": {"ca_rmsd_angstrom": 0.8, "matched_ca_atoms": 50},
                            "candidate": {"occupancy_default_injected": True},
                        },
                    }

            of3_path = struct_root / "colab-wave1-openfold3-t4" / "of3_wave1_summary.json"
            _write_summary_pair(
                of3_path,
                json.dumps({
                    "package_versions": {"openfold3": "0.5.1", "of3_python": "3.12.12", "torch": "2.7.0"},
                    "checkpoint": {"filename": "of3.pt", "bytes": 1, "sha256": "a" * 64, "verified_against_expected": True},
                    "runtime_observed": {"gpu": "Tesla T4"},
                    "batch_timings_seconds": {"nomsa": 10.0, "msa": 20.0},
                    "targets": of3_targets,
                }),
            )
            comp_dir = struct_root / "colab-wave1-boltz2-struct" / "bundle" / "comparisons"
            comp_dir.mkdir(parents=True, exist_ok=True)
            # A leftover comparison file not in the bundle manifest is not a source of runtime metadata.
            (comp_dir / "stale.json").write_text(json.dumps({"biopython_version": "0.0"}), encoding="utf-8")
            b2s_path = struct_root / "colab-wave1-boltz2-struct" / "boltz2_wave1_summary.json"
            _write_summary_pair(
                b2s_path,
                json.dumps({
                    "package_versions": {"boltz": "2.2.1", "boltz_python": "3.12.12", "torch": "2.7.0", "biopython": "1.85"},
                    "weights_observed": [{"filename": "boltz2_conf.ckpt", "bytes": 1, "sha256": "1" * 64}],
                    "runtime_observed": {"gpu": "Tesla T4"},
                    "batch_timings_seconds": {"struct_nomsa": 12.0},
                    "targets": b2_targets,
                    "openfold3_pdb_evaluations": of3_evals,
                }),
            )
            panel = targets["bclxl_affinity_panel"]
            panel_rows = []
            for idx, comp in enumerate(panel["compounds"]):
                is_active = comp["role"] == "active_control"
                panel_rows.append({
                    **comp,
                    "structure_sha256": f"{idx:064x}",
                    "affinity": {
                        "affinity_probability_binary": 0.95 if is_active else 0.15,
                        "affinity_pred_value": -1.8 if is_active else 1.2,
                    },
                    "confidence": {"iptm": 0.92 if is_active else 0.6},
                })
            affinity_dir = struct_root / "colab-wave1-boltz2-affinity-v2"
            _write_summary_pair(
                affinity_dir / "boltz2_affinity_summary.json",
                json.dumps({
                    "weights_observed": [
                        {"filename": "boltz2_conf.ckpt", "bytes": 1, "sha256": "1" * 64},
                        {"filename": "boltz2_aff.ckpt", "bytes": 2, "sha256": "2" * 64},
                    ],
                    "runtime_observed": {"gpu": "Tesla T4"},
                    "batch_timings_seconds": {"seed": 5.0, "rest_11": 25.0},
                    "bclxl_affinity_panel": {
                        "target_name": panel["target_name"],
                        "shared_msa_reused": True,
                        "shared_msa_sha256": "c" * 64,
                        "compounds": panel_rows,
                    },
                }),
            )

            legacy_benchmarks = affinity_dir / "docking_benchmarks"
            legacy_manifest = legacy_benchmarks / "report_affinity_prob" / "manifest.json"
            legacy_manifest.parent.mkdir(parents=True)
            legacy_manifest.write_bytes(b"previous run")
            legacy_csv = legacy_benchmarks / "bclxl_boltz2_affinity_prob.csv"
            legacy_csv.write_bytes(b"previous input")

            out_scorecard = Path(td) / "out_scorecard.json"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                rc = bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            self.assertEqual(rc, 0)
            self.assertEqual(legacy_manifest.read_bytes(), b"previous run")
            self.assertEqual(legacy_csv.read_bytes(), b"previous input")
            doc = json.loads(out_scorecard.read_text(encoding="utf-8"))
            self.assertEqual(
                [w["filename"] for w in doc["models"]["boltz2"]["weights_observed"]],
                ["boltz2_aff.ckpt", "boltz2_conf.ckpt"],
            )
            self.assertEqual(doc["colab_cu_audit"]["net_wave1_cu_spent"], 1.0)
            self.assertEqual(doc["colab_cu_audit"]["hard_wave1_cu_ceiling"], 80.0)
            runtime = doc["models"]["boltz2"]["runtime_observed_struct"]
            self.assertEqual(runtime["structure_compare_biopython_version"], "1.89")
            self.assertEqual(runtime["boltz_venv_biopython_version"], "1.85")
            by_id = {r["id"]: r for r in doc["structural_benchmarks"]}
            self.assertNotIn("structure_compare_error", by_id["1ubq_nomsa"]["openfold3_v051"])
            self.assertTrue(by_id["1ubq_nomsa"]["openfold3_v051"]["occupancy_default_injected"])

            calibration = doc["bclxl_affinity_calibration"]
            location = calibration["docking_benchmark_report_location"]
            self.assertEqual(location["relative_to"], "scorecard_directory")
            first_run = out_scorecard.parent / location["path"]
            self.assertEqual(first_run.parent, out_scorecard.with_name("out_scorecard.json.reports"))
            first_reports = {p: p.read_bytes() for p in first_run.glob("*/manifest.json")}
            self.assertEqual(len(first_reports), 3)
            self.assertEqual(
                {hashlib.sha256(raw).hexdigest() for raw in first_reports.values()},
                {r["report_manifest_sha256"] for r in calibration["docking_benchmark_reports"].values()},
            )
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard), 0)
            latest_scorecard = out_scorecard.read_bytes()
            latest_location = json.loads(latest_scorecard)["bclxl_affinity_calibration"]["docking_benchmark_report_location"]
            self.assertNotEqual(location["path"], latest_location["path"])
            self.assertEqual(len(list((out_scorecard.parent / latest_location["path"]).glob("*/manifest.json"))), 3)

            previous_runs = set(first_run.parent.iterdir())
            with mock.patch.object(bs.db, "create_report", side_effect=ValueError("test report failure")):
                with self.assertRaisesRegex(ValueError, "test report failure"):
                    bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            self.assertEqual(set(first_run.parent.iterdir()), previous_runs)
            self.assertEqual(out_scorecard.read_bytes(), latest_scorecard)
            for path, contents in first_reports.items():
                self.assertEqual(path.read_bytes(), contents)

            # A path typo must not turn a scorecard rebuild into a rewrite of hashed inputs.
            with self.assertRaisesRegex(ValueError, "output must be outside Wave 1 inputs"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=of3_path)

            local_study_dir = Path(td) / "study"
            local_study_dir.mkdir()
            (local_study_dir / "targets_manifest.json").write_text(json.dumps(targets), encoding="utf-8")
            with mock.patch.object(bs, "STUDY_DIR", local_study_dir), contextlib.redirect_stdout(stdout):
                self.assertEqual(bs.main(struct_root=struct_root), 0)
            default_doc = json.loads((local_study_dir / "wave1_scorecard.json").read_bytes())
            default_location = default_doc["bclxl_affinity_calibration"]["docking_benchmark_report_location"]
            self.assertEqual(default_location["relative_to"], "data_root")
            default_run = data_root / default_location["path"]
            self.assertEqual(default_run.parent, data_root / "colab-wave1-scorecard-reports")
            self.assertEqual(len(list(default_run.glob("*/manifest.json"))), 3)

            # Tampering with openfold3_cif_sha256 or omitting structure_sha256 must fail closed!
            # Mutations update both copies and both manifests so the deeper semantic checks are exercised.
            b2s_doc = json.loads(b2s_path.read_text(encoding="utf-8"))
            orig_eval_sha = b2s_doc["openfold3_pdb_evaluations"]["1ubq_nomsa"]["openfold3_cif_sha256"]
            b2s_doc["openfold3_pdb_evaluations"]["1ubq_nomsa"]["openfold3_cif_sha256"] = "f" * 64
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))
            with self.assertRaisesRegex(ValueError, "Cross-bundle SHA-256 mismatch"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)

            b2s_doc["openfold3_pdb_evaluations"]["1ubq_nomsa"]["openfold3_cif_sha256"] = orig_eval_sha
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))

            # Cross-model comparisons require a SHA-256-bearing reference matching the OpenFold3 CIF.
            xcomp_row = next(r for r in b2s_doc["targets"] if r["id"] == "usag1_bmp2_exploratory")
            orig_ref = dict(xcomp_row["cross_model_vs_openfold3"]["reference"])
            xcomp_row["cross_model_vs_openfold3"]["reference"]["sha256"] = "e" * 64
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))
            with self.assertRaisesRegex(ValueError, "Cross-model SHA-256 mismatch"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            del xcomp_row["cross_model_vs_openfold3"]["reference"]
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))
            with self.assertRaisesRegex(ValueError, "Missing or invalid cross-model reference SHA-256"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            xcomp_row["cross_model_vs_openfold3"]["reference"] = "not-a-reference-object"
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))
            with self.assertRaisesRegex(ValueError, "Missing or invalid cross-model reference SHA-256"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            xcomp_row["cross_model_vs_openfold3"]["reference"] = orig_ref
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))

            # Each manifest must explicitly list the summary it is trusted to authenticate.
            b2_bundle_path = struct_root / "colab-wave1-boltz2-struct" / "bundle" / "boltz2_wave1_summary.json"
            cd.write_structure_manifest(
                b2_bundle_path.parent,
                [b2_bundle_path.parent / "dummy.txt"],
            )
            with self.assertRaisesRegex(cd.ColabDispatchError, "candidate is not listed among the manifest outputs"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))

            # Dispatch and bundle summaries must be byte-identical even when each manifest verifies.
            b2s_alt = json.loads(json.dumps(b2s_doc))
            b2s_alt["targets"][0]["confidence"]["iptm"] = 0.01
            b2s_path.write_text(json.dumps(b2s_alt), encoding="utf-8")
            cd.write_structure_manifest(
                b2s_path.parent,
                [b2s_path.parent / "dummy.txt", b2s_path],
            )
            with self.assertRaisesRegex(ValueError, "Summary copy SHA-256 mismatch for boltz2_struct"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)
            _write_summary_pair(b2s_path, json.dumps(b2s_doc))

            of3_doc = json.loads(of3_path.read_text(encoding="utf-8"))
            of3_doc["targets"][0]["structure_sha256"] = None
            _write_summary_pair(of3_path, json.dumps(of3_doc))
            with self.assertRaisesRegex(ValueError, "Missing or invalid OpenFold3 structure_sha256"):
                bs.main(struct_root=struct_root, data_root=data_root, out_path=out_scorecard)

    def test_runner_input_serialization_and_manifest_validation(self) -> None:
        of3 = _load_study_module("run_openfold3_colab.py")
        b2 = _load_study_module("run_boltz2_colab.py")
        b2_aff = _load_study_module("run_boltz2_affinity_colab.py")
        manifest = json.loads((STUDY_DIR / "targets_manifest.json").read_text(encoding="utf-8"))

        # Valid tracked manifest passes manifest trust validation across all 3 runners
        of3._validate_manifest_inputs(manifest)
        b2._validate_manifest_inputs(manifest)
        b2_aff._validate_manifest_inputs(manifest)

        # Malicious manifest fields fail closed before pip/curl or path joins
        for label, mutator in (
            ("bad_pkg", lambda m: m["openfold3_checkpoint"].__setitem__("package_spec", "git+https://evil.invalid/pkg")),
            ("bad_url", lambda m: m["openfold3_checkpoint"].__setitem__("url", "file:///etc/passwd")),
            ("bad_fname", lambda m: m["openfold3_checkpoint"].__setitem__("filename", "../evil.pt")),
            ("bad_tid", lambda m: m["structural_targets"][0].__setitem__("id", "../escape")),
            ("bad_pdb", lambda m: m["structural_targets"][0].__setitem__("pdb_id", "../../etc")),
        ):
            with self.subTest(case=label):
                bad_m = json.loads(json.dumps(manifest))
                mutator(bad_m)
                with self.assertRaises(RuntimeError):
                    of3._validate_manifest_inputs(bad_m)

        for mod in (of3, b2):
            for label, mutator in (
                ("missing_ref_sha", lambda m: m["structural_targets"][0].pop("reference_sha256")),
                ("none_ref_sha", lambda m: m["structural_targets"][0].__setitem__("reference_sha256", None)),
                ("short_ref_sha", lambda m: m["structural_targets"][0].__setitem__("reference_sha256", "abc123")),
                ("nonhex_ref_sha", lambda m: m["structural_targets"][0].__setitem__("reference_sha256", "g" * 64)),
            ):
                with self.subTest(mod=mod.__name__, case=label):
                    bad_m = json.loads(json.dumps(manifest))
                    mutator(bad_m)
                    with self.assertRaisesRegex(RuntimeError, "Missing or invalid reference_sha256"):
                        mod._validate_manifest_inputs(bad_m)

        for label, mutator in (
            ("zero_ckpt_bytes", lambda m: m["openfold3_checkpoint"].__setitem__("expected_bytes", 0)),
            ("bool_ckpt_bytes", lambda m: m["openfold3_checkpoint"].__setitem__("expected_bytes", True)),
            ("short_ckpt_sha", lambda m: m["openfold3_checkpoint"].__setitem__("expected_sha256", "abc")),
        ):
            with self.subTest(mod="openfold3", case=label):
                bad_m = json.loads(json.dumps(manifest))
                mutator(bad_m)
                with self.assertRaises(RuntimeError):
                    of3._validate_manifest_inputs(bad_m)

        bad_b2 = json.loads(json.dumps(manifest))
        bad_b2["structural_targets"][0]["pdb_id"] = "../bad"
        with self.assertRaises(RuntimeError):
            b2._validate_manifest_inputs(bad_b2)

        bad_aff = json.loads(json.dumps(manifest))
        bad_aff["bclxl_affinity_panel"]["compounds"][0]["compound_id"] = "../bad"
        with self.assertRaises(RuntimeError):
            b2_aff._validate_manifest_inputs(bad_aff)

        # Verify all structural targets serialize cleanly for OpenFold3 and Boltz-2
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for target in manifest["structural_targets"]:
                q = of3._build_query_entry(target)
                self.assertEqual(len(q["chains"]), len(target["chains"]))
                for ch_out in q["chains"]:
                    if "ccd_codes" in ch_out:
                        self.assertIsInstance(ch_out["ccd_codes"], list)
                ypath = root / f"{target['id']}.yaml"
                b2._write_boltz_yaml(ypath, target["chains"], msa_mode="server" if target.get("use_msa", True) else "empty")
                raw_y = ypath.read_text(encoding="utf-8")
                if HAS_YAML:
                    parsed = yaml.safe_load(raw_y)
                    self.assertEqual(parsed["version"], 1)
                    self.assertEqual(len(parsed["sequences"]), len(target["chains"]))

            # Verify all 12 BCL-xL affinity panel compounds (including SMILES with '#' and '[...]') round-trip cleanly
            panel = manifest["bclxl_affinity_panel"]
            for comp in panel["compounds"]:
                ypath = root / f"panel_{comp['compound_id']}.yaml"
                b2_aff._write_panel_yaml(ypath, panel["receptor_sequence"], comp["smiles"], msa_file=Path("/content/shared.csv"))
                raw_y = ypath.read_text(encoding="utf-8")
                self.assertIn(comp["smiles"], raw_y)
                if HAS_YAML:
                    parsed = yaml.safe_load(raw_y)
                    self.assertEqual(parsed["sequences"][1]["ligand"]["smiles"], comp["smiles"])

    def test_runner_stem_matching_prevents_substring_collisions(self) -> None:
        of3 = _load_study_module("run_openfold3_colab.py")
        b2 = _load_study_module("run_boltz2_colab.py")
        b2_aff = _load_study_module("run_boltz2_affinity_colab.py")

        self.assertTrue(of3._path_matches_target(Path("out/1ubq_msa/1ubq_msa_model.cif"), "1ubq_msa"))
        self.assertFalse(of3._path_matches_target(Path("out/1ubq_nomsa/1ubq_nomsa_model.cif"), "1ubq_msa"))
        self.assertFalse(of3._path_matches_target(Path("out/1ubq_msa_extra/file.cif"), "1ubq_msa"))

        for mod in (b2, b2_aff):
            self.assertTrue(mod._path_matches_stem(Path("pred/1ubq_msa/1ubq_msa_model_0.cif"), "1ubq_msa"))
            self.assertTrue(mod._path_matches_stem(Path("pred/confidence_1ubq_msa_model_0.json"), "1ubq_msa"))
            self.assertTrue(mod._path_matches_stem(Path("pred/affinity_bclxl_mim1.json"), "bclxl_mim1"))
            self.assertFalse(mod._path_matches_stem(Path("pred/1ubq_msa_v2/1ubq_msa_v2.cif"), "1ubq_msa"))

    def test_runner_tar_extraction_and_extract_refs_sha256_enforcement(self) -> None:
        of3 = _load_study_module("run_openfold3_colab.py")
        b2 = _load_study_module("run_boltz2_colab.py")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cases = [
                ("sym.tar.gz", tarfile.SYMTYPE, "link", "../../.env"),
                ("fifo.tar.gz", tarfile.FIFOTYPE, "pipe", ""),
                ("trav.tar.gz", tarfile.REGTYPE, "../evil.cif", ""),
                ("bs.tar.gz", tarfile.REGTYPE, "a\\..\\evil.cif", ""),
                ("colon.tar.gz", tarfile.REGTYPE, "C:evil.cif", ""),
            ]
            for name, mtype, member_name, linkname in cases:
                tar_path = root / name
                with tarfile.open(tar_path, "w:gz") as tf:
                    ti = tarfile.TarInfo(member_name)
                    ti.type = mtype
                    if linkname:
                        ti.linkname = linkname
                    if mtype == tarfile.REGTYPE:
                        payload = b"data\n"
                        ti.size = len(payload)
                        tf.addfile(ti, io.BytesIO(payload))
                    else:
                        tf.addfile(ti)
                for mod in (of3, b2):
                    with self.subTest(mod=mod.__name__, case=name):
                        with self.assertRaises(RuntimeError):
                            mod._safe_extract_tar(tar_path, root / f"out_{name}")

            # Member count and total uncompressed byte limits fail closed without extracting files.
            capped_tar = root / "capped.tar.gz"
            with tarfile.open(capped_tar, "w:gz") as tf:
                for fname, payload in (("a.cif", b"12345"), ("b.cif", b"67890")):
                    ti = tarfile.TarInfo(fname)
                    ti.size = len(payload)
                    tf.addfile(ti, io.BytesIO(payload))
            for mod in (of3, b2):
                out_m = root / f"cap_m_{mod.__name__}"
                with self.assertRaisesRegex(RuntimeError, "member limit"):
                    mod._safe_extract_tar(capped_tar, out_m, max_members=1)
                self.assertEqual(list(out_m.iterdir()), [])
                out_b = root / f"cap_b_{mod.__name__}"
                with self.assertRaisesRegex(RuntimeError, "byte limit"):
                    mod._safe_extract_tar(capped_tar, out_b, max_bytes=8)
                self.assertEqual(list(out_b.iterdir()), [])

            # _extract_refs SHA-256 pass and mismatch enforcement
            good_cif = b"data_1ubq\n# valid\n"
            good_sha = hashlib.sha256(good_cif).hexdigest()
            refs_tar = root / "refs.tar.gz"
            with tarfile.open(refs_tar, "w:gz") as tf:
                ti = tarfile.TarInfo("pdb-1ubq.cif")
                ti.size = len(good_cif)
                tf.addfile(ti, io.BytesIO(good_cif))
            ok_manifest = {"structural_targets": [{"reference_cif": "pdb-1ubq.cif", "reference_sha256": good_sha}]}
            bad_manifest = {"structural_targets": [{"reference_cif": "pdb-1ubq.cif", "reference_sha256": "0" * 64}]}
            for mod in (of3, b2):
                refs = mod._extract_refs(ok_manifest, refs_tar=refs_tar, refs_dir=root / f"ok_{mod.__name__}")
                self.assertIn("pdb-1ubq.cif", refs)
                with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                    mod._extract_refs(bad_manifest, refs_tar=refs_tar, refs_dir=root / f"bad_{mod.__name__}")
                for label, sha_value in (("missing", None), ("short", "abc"), ("nonhex", "g" * 64)):
                    with self.subTest(mod=mod.__name__, sha_case=label):
                        tampered = {"structural_targets": [{"reference_cif": "pdb-1ubq.cif"}]}
                        if sha_value is not None:
                            tampered["structural_targets"][0]["reference_sha256"] = sha_value
                        with self.assertRaisesRegex(RuntimeError, "Missing or invalid reference_sha256"):
                            mod._extract_refs(tampered, refs_tar=refs_tar, refs_dir=root / f"sha_{label}_{mod.__name__}")

    def test_runner_checkpoint_verification_and_soft_timeout_handling(self) -> None:
        of3 = _load_study_module("run_openfold3_colab.py")
        b2 = _load_study_module("run_boltz2_colab.py")
        b2_aff = _load_study_module("run_boltz2_affinity_colab.py")

        self.assertEqual(b2.BOLTZ_VERSION, "2.2.1")
        self.assertEqual(b2_aff.BOLTZ_VERSION, "2.2.1")
        self.assertEqual(len(b2.BOLTZ2_CHECKPOINTS), 2)
        self.assertEqual(len(b2_aff.BOLTZ2_CHECKPOINTS), 2)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            good_blob = b"valid_weights"
            good_sha = hashlib.sha256(good_blob).hexdigest()

            # Valid checkpoint pass contract + corrupt checkpoint fail-closed unlink across ALL 3 runners
            for mod, fn_name, kw in (
                (of3, "_download_and_verify_checkpoint", "params_dir"),
                (b2, "_download_and_verify_boltz_ckpt", "cache_dir"),
                (b2_aff, "_download_and_verify_boltz_ckpt", "cache_dir"),
            ):
                good_path = root / f"good_{mod.__name__}.ckpt"
                good_path.write_bytes(good_blob)
                spec = {
                    "filename": good_path.name,
                    "url": "https://example.invalid/w.ckpt",
                    "expected_bytes": len(good_blob),
                    "expected_sha256": good_sha,
                }
                res = getattr(mod, fn_name)(spec, **{kw: root})
                if isinstance(res, dict):
                    self.assertTrue(res["verified_before_load"])
                    self.assertEqual(res["sha256"], good_sha)
                else:
                    self.assertEqual(res[2], good_sha)

                bad_path = root / f"bad_{mod.__name__}.ckpt"
                bad_path.write_bytes(b"corrupt")
                with self.assertRaises(RuntimeError):
                    getattr(mod, fn_name)({**spec, "filename": bad_path.name, "expected_bytes": 7}, **{kw: root})
                self.assertFalse(bad_path.exists(), f"{mod.__name__} must unlink corrupt weights")

                for label, bad_spec in (
                    ("bad_filename", {**spec, "filename": "../evil.ckpt"}),
                    ("bad_url", {**spec, "url": "file:///etc/passwd"}),
                    ("zero_bytes", {**spec, "expected_bytes": 0}),
                    ("bad_sha", {**spec, "expected_sha256": "abc"}),
                ):
                    with self.subTest(mod=mod.__name__, checkpoint_case=label):
                        with mock.patch.object(mod, "run_cmd") as run_cmd_mock:
                            with self.assertRaises(RuntimeError):
                                getattr(mod, fn_name)(bad_spec, **{kw: root})
                            run_cmd_mock.assert_not_called()

        # run_cmd(..., check=False) returns synthetic rc=124 on timeout so partial outputs still flush
        for mod in (of3, b2, b2_aff):
            cp = mod.run_cmd(
                [sys.executable, "-c", "import time; print('started', flush=True); time.sleep(5)"],
                check=False,
                timeout=0.25,
            )
            self.assertEqual(cp.returncode, 124)
            self.assertIn("timed out", cp.stderr)

        cmd = of3._predict_cmd(
            "/venv/bin/run_openfold",
            Path("/content/q.json"),
            Path("/content/out"),
            Path("/content/ckpt.pt"),
            use_msa=True,
            runner_yaml=Path("/content/runner.yaml"),
        )
        self.assertIn("--use-msa-server=True", cmd)
        self.assertIn("--runner-yaml", cmd)
        self.assertIn("--num-diffusion-samples=1", cmd)
        self.assertIn("--num-model-seeds=1", cmd)


if __name__ == "__main__":
    unittest.main()
