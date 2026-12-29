"""Offline 0-CU unit and adversarial tests for Colab GPU Wave 2 docking + MD study."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR = ROOT / "studies" / "colab-wave2-senolytic-docking-md-2026-12-29"

sys.path.insert(0, str(STUDY_DIR))
import build_wave2_scorecard as w2_scorecard  # noqa: E402
import run_docking_colab as w2_dock  # noqa: E402
import run_md_rescore_colab as w2_md  # noqa: E402


def _make_tar_with_entries(tar_path: Path, entries: list[tuple[str, bytes, int, str | None]]) -> None:
    """Create a tar.gz containing regular files or adversarial links (typeflag, linkname)."""
    with tarfile.open(tar_path, "w:gz") as tf:
        for name, data, typeflag, linkname in entries:
            ti = tarfile.TarInfo(name=name)
            ti.type = typeflag
            if linkname is not None:
                ti.linkname = linkname
            if typeflag == tarfile.REGTYPE:
                ti.size = len(data)
                tf.addfile(ti, io.BytesIO(data))
            else:
                tf.addfile(ti)


class ColabWave2StudyTests(unittest.TestCase):
    def test_wave2_manifest_valid_and_aligned_with_wave1(self) -> None:
        result = w2_scorecard.validate_wave2_manifest(
            STUDY_DIR / "wave2_manifest.json",
            repo_root=ROOT,
            check_local_pdb_archive=False,
        )
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["native_redock_target_count"], 5)
        self.assertEqual(result["bclxl_panel_count"], 12)
        self.assertEqual(result["bclxl_active_controls"], 5)
        self.assertEqual(result["bclxl_inactive_controls"], 5)
        self.assertEqual(result["md_panel_count"], 6)
        self.assertTrue(result["wave1_aligned"])

        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        w2_dock._validate_manifest_basics(manifest)

    def test_gnina_binary_selection_respects_driver_major_and_fallback(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        sel_580 = w2_dock._select_gnina_spec(manifest, driver_major=580)
        self.assertEqual(sel_580["version"], "v1.3.3")
        sel_550 = w2_dock._select_gnina_spec(manifest, driver_major=550)
        self.assertEqual(sel_550["version"], "v1.3.2")
        sel_forced = w2_dock._select_gnina_spec(manifest, driver_major=580, force_fallback=True)
        self.assertEqual(sel_forced["version"], "v1.3.2")

    def test_safe_extract_tar_rejects_traversal_links_colons_and_caps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mod in (w2_dock, w2_md):
                # Path traversal
                t_trav = root / f"{mod.__name__}_trav.tar.gz"
                _make_tar_with_entries(t_trav, [("../escape.txt", b"bad", tarfile.REGTYPE, None)])
                with self.assertRaises(ValueError):
                    mod._safe_extract_tar(t_trav, root / "out1")

                # Symlink
                t_sym = root / f"{mod.__name__}_sym.tar.gz"
                _make_tar_with_entries(t_sym, [("link.pdb", b"", tarfile.SYMTYPE, "/etc/passwd")])
                with self.assertRaises(ValueError):
                    mod._safe_extract_tar(t_sym, root / "out2")

                # Colon in filename (Windows drive / ADS trick)
                t_col = root / f"{mod.__name__}_col.tar.gz"
                _make_tar_with_entries(t_col, [("C:evil.cif", b"x", tarfile.REGTYPE, None)])
                with self.assertRaises(ValueError):
                    mod._safe_extract_tar(t_col, root / "out3")

                # Member count cap
                t_cap = root / f"{mod.__name__}_cap.tar.gz"
                _make_tar_with_entries(
                    t_cap,
                    [(f"f{i}.txt", b"a", tarfile.REGTYPE, None) for i in range(4)],
                )
                with self.assertRaises(ValueError):
                    mod._safe_extract_tar(t_cap, root / "out4", max_members=2)

                # Byte cap
                t_bcap = root / f"{mod.__name__}_bcap.tar.gz"
                _make_tar_with_entries(t_bcap, [("big.txt", b"x" * 200, tarfile.REGTYPE, None)])
                with self.assertRaises(ValueError):
                    mod._safe_extract_tar(t_bcap, root / "out5", max_total_bytes=100)

    def test_extract_and_verify_pdb_refs_rejects_sha_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good_bytes = b"data_test\n"
            good_sha = hashlib.sha256(good_bytes).hexdigest()
            tar_path = root / "refs.tar.gz"
            _make_tar_with_entries(tar_path, [("pdb-4qnq.cif", good_bytes, tarfile.REGTYPE, None)])

            targets_ok = [{"id": "t1", "reference_cif": "pdb-4qnq.cif", "reference_sha256": good_sha}]
            verified = w2_dock._extract_and_verify_pdb_refs(tar_path, root / "ok", targets_ok)
            self.assertEqual(verified["t1"].name, "pdb-4qnq.cif")

            targets_bad = [{"id": "t1", "reference_cif": "pdb-4qnq.cif", "reference_sha256": "0" * 64}]
            with self.assertRaises(ValueError):
                w2_dock._extract_and_verify_pdb_refs(tar_path, root / "bad", targets_bad)

    def test_bedroc_exact_properties_and_candidate_exclusion(self) -> None:
        # Perfect separation (5 actives ahead of 5 inactives) -> BEDROC == 1.0
        perfect = [
            {"compound_id": f"a{i}", "role": "active_control", "score": 10.0 - i} for i in range(5)
        ] + [
            {"compound_id": f"i{i}", "role": "inactive_control", "score": 1.0 - i} for i in range(5)
        ] + [
            {"compound_id": "cand1", "role": "candidate", "score": 999.0},
            {"compound_id": "dec1", "role": "decoy", "score": 999.0},
        ]
        res_hi = w2_scorecard.compute_bedroc(perfect, direction="higher", alpha=20.0)
        self.assertAlmostEqual(res_hi["bedroc"], 1.0, places=6)
        self.assertEqual(res_hi["n_active_controls"], 5)
        self.assertEqual(res_hi["n_inactive_controls"], 5)
        self.assertTrue(res_hi["small_control_set_warning"])

        # Inverse separation -> BEDROC == 0.0
        res_lo = w2_scorecard.compute_bedroc(perfect, direction="lower", alpha=20.0)
        self.assertAlmostEqual(res_lo["bedroc"], 0.0, places=6)

        # All tied scores -> intermediate value strictly in (0, 1), never 1.0
        tied = [
            {"compound_id": f"a{i}", "role": "active_control", "score": -8.0} for i in range(5)
        ] + [
            {"compound_id": f"i{i}", "role": "inactive_control", "score": -8.0} for i in range(5)
        ]
        res_tied = w2_scorecard.compute_bedroc(tied, direction="lower", alpha=20.0)
        self.assertGreater(res_tied["bedroc"], 0.0)
        self.assertLess(res_tied["bedroc"], 1.0)

    def test_build_wave2_scorecard_end_to_end_isolated_and_tamper_checked(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        manifest_sha = w2_scorecard.cd.sha256_file(STUDY_DIR / "wave2_manifest.json")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            data_root = tmp_root / "data_structures"
            dock_dir = data_root / "colab-wave2-docking"
            md_dir = data_root / "colab-wave2-md"
            dock_dir.mkdir(parents=True)
            md_dir.mkdir(parents=True)

            # Synthetic docking summary matching exact manifest schema
            native_rows = []
            for t in manifest["native_redock_targets"]:
                native_rows.append({
                    "id": t["id"],
                    "pdb_id": t["pdb_id"],
                    "target_family": t["target_family"],
                    "ligand_ccd": t["ligand_ccd"],
                    "compound_id": t["compound_id"],
                    "reference_sha256": t["reference_sha256"],
                    "status": "ok",
                    "preparation": {"receptor_pdb_sha256": "a" * 64},
                    "vina_affinity_kcal_mol": -10.5,
                    "cnn_score": 0.85,
                    "cnn_affinity": 8.4,
                    "pose_sdf_rel": f"native_redock_poses/{t['id']}_redock.sdf",
                    "pose_sdf_sha256": "b" * 64,
                    "receptor_pdb_rel": f"receptors/{t['id']}_receptor.pdb",
                    "top_pose_index": 0,
                    "rmsd_top_cnn_angstrom": 1.42,
                    "rmsd_top_vina_angstrom": 1.65,
                    "rmsd_best_of_modes_angstrom": 1.21,
                    "within_2a_top_cnn": True,
                    "within_2a_top_vina": True,
                })

            cross = {}
            for rec_tid in manifest["bclxl_cross_docking_panel"]["receptor_target_ids"]:
                rows = []
                for idx, comp in enumerate(manifest["bclxl_cross_docking_panel"]["compounds"]):
                    is_act = comp["role"] == "active_control"
                    rows.append({
                        "compound_id": comp["compound_id"],
                        "role": comp["role"],
                        "status": "ok",
                        "vina_affinity_kcal_mol": (-11.0 + idx * 0.1) if is_act else (-7.5 + idx * 0.1),
                        "cnn_score": (0.88 - idx * 0.01) if is_act else (0.45 - idx * 0.01),
                        "cnn_affinity": (8.5 - idx * 0.05) if is_act else (5.8 - idx * 0.05),
                        "descriptors": {"mol_weight": 750.0 + idx * 10.0},
                        "pose_sdf_rel": f"cross_dock_poses/{rec_tid}__{comp['compound_id']}.sdf",
                        "pose_sdf_sha256": "c" * 64,
                        "receptor_pdb_rel": f"receptors/{rec_tid}_receptor.pdb",
                        "top_pose_index": 0,
                    })
                cross[rec_tid] = rows

            dock_summary = {
                "schema_version": 1,
                "study_id": manifest["study_id"],
                "stage": "docking_vina_gnina",
                "wave2_manifest_sha256": manifest_sha,
                "runtime_observed": {"gpu": "Synthetic Test GPU", "gnina_version_spec": "v1.3.3"},
                "native_redock": native_rows,
                "bclxl_cross_docking": cross,
            }
            dock_bytes = (json.dumps(dock_summary, indent=2) + "\n").encode("utf-8")
            (dock_dir / "wave2_docking_summary.json").write_bytes(dock_bytes)
            _make_tar_with_entries(
                dock_dir / "wave2_docking_results.tar.gz",
                [("wave2_docking_summary.json", dock_bytes, tarfile.REGTYPE, None)],
            )
            dock_sha = hashlib.sha256(dock_bytes).hexdigest()

            # Synthetic MD summary
            md_trajs = []
            for entry in manifest["md_rescore_panel"]:
                is_act = entry["role"] == "active_control"
                md_trajs.append({
                    "id": entry["id"],
                    "receptor_target_id": entry["receptor_target_id"],
                    "compound_id": entry["compound_id"],
                    "role": entry["role"],
                    "status": "ok",
                    "production_ns": 5.0,
                    "median_ligand_rmsd_tail_angstrom": 1.5 if is_act else 5.2,
                    "max_ligand_rmsd_angstrom": 2.1 if is_act else 7.4,
                    "median_receptor_ca_rmsd_tail_angstrom": 1.3,
                    "median_contact_retention_tail": 0.82 if is_act else 0.25,
                    "pose_retained_below_threshold": is_act,
                })
            md_summary = {
                "schema_version": 1,
                "study_id": manifest["study_id"],
                "stage": "md_openmm_cuda",
                "wave2_manifest_sha256": manifest_sha,
                "docking_summary_sha256": dock_sha,
                "runtime_observed": {"openmm_version": "8.2.0"},
                "md_params": manifest["md_params"],
                "trajectories": md_trajs,
            }
            md_bytes = (json.dumps(md_summary, indent=2) + "\n").encode("utf-8")
            (md_dir / "wave2_md_summary.json").write_bytes(md_bytes)
            _make_tar_with_entries(
                md_dir / "wave2_md_results.tar.gz",
                [("wave2_md_summary.json", md_bytes, tarfile.REGTYPE, None)],
            )

            # 1. Refuse writing inside input directory or overwriting manifest
            with self.assertRaises(ValueError):
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=data_root,
                    out_path=dock_dir / "bad.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            with self.assertRaises(ValueError):
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=data_root,
                    out_path=STUDY_DIR / "wave2_manifest.json",
                    custom_out=True,
                    repo_root=ROOT,
                )

            # 2. Clean build into isolated output + isolated report directory
            out_file = tmp_root / "wave2_scorecard_test.json"
            sc = w2_scorecard.build_wave2_scorecard(
                manifest_path=STUDY_DIR / "wave2_manifest.json",
                data_root=data_root,
                out_path=out_file,
                custom_out=True,
                repo_root=ROOT,
            )
            self.assertTrue(out_file.is_file())
            self.assertEqual(sc["native_redock_summary"]["n_targets"], 5)
            self.assertEqual(sc["native_redock_summary"]["n_within_2a_top_cnn"], 5)
            for rec_tid in ("4qnq_bclxl_navitoclax", "2yxj_bclxl_abt737"):
                self.assertAlmostEqual(
                    sc["bclxl_cross_docking_benchmark"][rec_tid]["gnina_cnn_score"]["ranking_metrics"]["roc_auc"],
                    1.0,
                )
                self.assertAlmostEqual(
                    sc["bclxl_cross_docking_benchmark"][rec_tid]["gnina_cnn_score"]["bedroc"]["bedroc"],
                    1.0,
                )
            self.assertEqual(sc["md_rescore"]["status"], "completed")
            self.assertEqual(len(sc["md_rescore"]["trajectories"]), 6)
            self.assertIsNotNone(sc["wave1_boltz2_vs_wave2_docking"])
            reports_root = tmp_root / "wave2_scorecard_test.json.reports"
            self.assertTrue(reports_root.is_dir())
            prior_runs = list(reports_root.iterdir())
            self.assertEqual(len(prior_runs), 1)

            # 3. Tamper with dispatch summary vs bundle copy -> must fail closed and preserve prior output & reports
            prior_text = out_file.read_text(encoding="utf-8")
            (dock_dir / "wave2_docking_summary.json").write_bytes(dock_bytes + b" ")
            with self.assertRaises(ValueError):
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=data_root,
                    out_path=out_file,
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertEqual(out_file.read_text(encoding="utf-8"), prior_text)
            self.assertEqual(list(reports_root.iterdir()), prior_runs)

    def test_md_runner_verifies_pose_and_receptor_sha256_fail_closed(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp)
            (bundle / "receptors").mkdir()
            (bundle / "native_redock_poses").mkdir()
            (bundle / "cross_dock_poses").mkdir()

            rec_bytes = b"ATOM      1  CA  ALA A   1       0.000   0.000   0.000\nEND\n"
            pose_bytes = b"fake_sdf\n$$$$\n"
            rec_sha = hashlib.sha256(rec_bytes).hexdigest()
            pose_sha = hashlib.sha256(pose_bytes).hexdigest()

            native_rows = []
            for t in manifest["native_redock_targets"]:
                (bundle / "receptors" / f"{t['id']}_receptor.pdb").write_bytes(rec_bytes)
                (bundle / "native_redock_poses" / f"{t['id']}_redock.sdf").write_bytes(pose_bytes)
                native_rows.append({
                    "id": t["id"],
                    "status": "ok",
                    "preparation": {"receptor_pdb_sha256": rec_sha},
                    "receptor_pdb_rel": f"receptors/{t['id']}_receptor.pdb",
                    "pose_sdf_rel": f"native_redock_poses/{t['id']}_redock.sdf",
                    "pose_sdf_sha256": pose_sha,
                    "top_pose_index": 0,
                })
            cross = {}
            for rec_tid in manifest["bclxl_cross_docking_panel"]["receptor_target_ids"]:
                rows = []
                for c in manifest["bclxl_cross_docking_panel"]["compounds"]:
                    (bundle / "cross_dock_poses" / f"{rec_tid}__{c['compound_id']}.sdf").write_bytes(pose_bytes)
                    rows.append({
                        "compound_id": c["compound_id"],
                        "status": "ok",
                        "receptor_pdb_rel": f"receptors/{rec_tid}_receptor.pdb",
                        "pose_sdf_rel": f"cross_dock_poses/{rec_tid}__{c['compound_id']}.sdf",
                        "pose_sdf_sha256": pose_sha,
                        "top_pose_index": 0,
                    })
                cross[rec_tid] = rows

            summary = {"native_redock": native_rows, "bclxl_cross_docking": cross}
            resolved = w2_md._resolve_verified_pose_inputs(manifest, summary, bundle)
            self.assertEqual(len(resolved), 6)

            # Corrupt one pose file -> must fail closed on SHA-256 verification
            (bundle / "native_redock_poses" / "4qnq_bclxl_navitoclax_redock.sdf").write_bytes(b"tampered\n")
            with self.assertRaises(ValueError):
                w2_md._resolve_verified_pose_inputs(manifest, summary, bundle)


if __name__ == "__main__":
    unittest.main(verbosity=2)
