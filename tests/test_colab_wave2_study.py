"""Offline 0-CU unit and adversarial tests for Colab GPU Wave 2 docking + MD study."""
from __future__ import annotations

import hashlib
import http.client
import importlib.util
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR = ROOT / "studies" / "colab-wave2-senolytic-docking-md-2026-12-29"


def _load_study_module(name: str, filename: str):
    path = STUDY_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load module {name} from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


w2_scorecard = _load_study_module("wave2_test_build_scorecard", "build_wave2_scorecard.py")
w2_dock = _load_study_module("wave2_test_run_docking", "run_docking_colab.py")
w2_md = _load_study_module("wave2_test_run_md", "run_md_rescore_colab.py")


def _try_symlink(link_path: Path, target: Path, *, is_dir: bool = False) -> bool:
    """Create a symlink portably across Linux/macOS/Windows; return False if OS disallows symlinks."""
    try:
        link_path.symlink_to(target, target_is_directory=is_dir)
        return True
    except (OSError, NotImplementedError):
        return False


def _make_tar_with_entries(tar_path: Path, entries: list[tuple[str, bytes, int, str | None]]) -> None:
    """Create a tar.gz containing regular files, directories, or adversarial links."""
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


def _make_receipt(
    session_name: str,
    gpu: str,
    start_cu: float | None,
    end_cu: float | None,
    *,
    started_utc: str,
    finished_utc: str,
    dedicated_est: float | None = None,
    session_stopped: bool = True,
    sessions_clear_after: bool = True,
) -> dict:
    cu_delta = round(start_cu - end_cu, 4) if (start_cu is not None and end_cu is not None) else None
    post: dict = {
        "end_usage": {"balance_cu": end_cu},
        "cu_delta": cu_delta,
        "session_created": True,
        "allocation_uncertain": False,
        "session_stopped": session_stopped,
        "sessions_clear_after": sessions_clear_after,
    }
    if dedicated_est is not None:
        post["dedicated_vm_estimated_cu"] = dedicated_est
    return {
        "session_name": session_name,
        "requested_gpu": gpu,
        "high_mem_effective": gpu == "CPU",
        "dispatch_status": "completed",
        "started_utc": started_utc,
        "finished_utc": finished_utc,
        "elapsed_wall_seconds": 1800.0,
        "preflight": {"usage": {"balance_cu": start_cu}},
        "postflight": post,
    }


def _build_synthetic_wave2_fixture(
    tmp_root: Path,
    manifest: dict,
    manifest_sha: str,
    *,
    include_md: bool = True,
    md_status_override: dict[str, str] | None = None,
    include_md_receipt: bool = True,
    md_end_cu: float | None = 1998.0,
    md_stopped: bool = True,
    include_bundle_manifest: bool = True,
    corrupt_bundled_pose: bool = False,
    duplicate_summary_in_tar: bool = False,
    use_wave1_structures_subdir: bool = False,
    redock_field_override: dict | None = None,
) -> tuple[Path, bytes]:
    base_data = tmp_root / "data_root"
    struct_root = (base_data / "structures") if use_wave1_structures_subdir else base_data
    dock_dir = struct_root / "colab-wave2-docking"
    md_dir = struct_root / "colab-wave2-md"
    dock_dir.mkdir(parents=True)
    if include_md:
        md_dir.mkdir(parents=True)

    rec_bytes = b"ATOM      1  CA  ALA A   1       0.000   0.000   0.000\nEND\n"
    nat_bytes = b"native_sdf\n$$$$\n"
    pose_bytes = b"docked_pose_sdf\n$$$$\n"
    ts_bytes = b"time_ns,receptor_ca_rmsd_angstrom,ligand_heavy_rmsd_angstrom,contact_retention_fraction,potential_energy_kj_mol\n0.1,0.5,1.0,0.8,-1000.0\n"

    rec_sha = hashlib.sha256(rec_bytes).hexdigest()
    nat_sha = hashlib.sha256(nat_bytes).hexdigest()
    pose_sha = hashlib.sha256(pose_bytes).hexdigest()
    ts_sha = hashlib.sha256(ts_bytes).hexdigest()

    dock_tar_entries: list[tuple[str, bytes, int, str | None]] = [
        (".", b"", tarfile.DIRTYPE, None),
    ]
    native_rows = []
    for t in manifest["native_redock_targets"]:
        rec_rel = f"receptors/{t['id']}_receptor.pdb"
        nat_rel = f"native_ligands/{t['id']}_native.sdf"
        pose_rel = f"native_redock_poses/{t['id']}_redock.sdf"
        dock_tar_entries.append((rec_rel, rec_bytes, tarfile.REGTYPE, None))
        dock_tar_entries.append((nat_rel, nat_bytes, tarfile.REGTYPE, None))
        pbytes = (pose_bytes + b"TAMPER") if (corrupt_bundled_pose and t["id"] == "4qnq_bclxl_navitoclax") else pose_bytes
        dock_tar_entries.append((pose_rel, pbytes, tarfile.REGTYPE, None))
        row = {
            "id": t["id"],
            "pdb_id": t["pdb_id"],
            "target_family": t["target_family"],
            "ligand_ccd": t["ligand_ccd"],
            "compound_id": t["compound_id"],
            "reference_sha256": t["reference_sha256"],
            "status": "ok",
            "preparation": {
                "receptor_pdb_sha256": rec_sha,
                "native_ligand_sdf_sha256": nat_sha,
            },
            "vina_affinity_kcal_mol": -10.5,
            "cnn_score": 0.85,
            "cnn_affinity": 8.4,
            "pose_sdf_rel": pose_rel,
            "pose_sdf_sha256": pose_sha,
            "native_sdf_rel": nat_rel,
            "receptor_pdb_rel": rec_rel,
            "top_pose_index": 0,
            "rmsd_top_cnn_angstrom": 1.42,
            "rmsd_top_cnn_status": "computed",
            "rmsd_top_vina_angstrom": 1.65,
            "rmsd_top_vina_status": "computed",
            "rmsd_best_of_modes_angstrom": 1.21,
            "within_2a_top_cnn": True,
            "within_2a_top_vina": True,
        }
        if redock_field_override and t["id"] == "4qnq_bclxl_navitoclax":
            row.update(redock_field_override)
        native_rows.append(row)

    cross = {}
    for rec_tid in manifest["bclxl_cross_docking_panel"]["receptor_target_ids"]:
        rows = []
        for idx, comp in enumerate(manifest["bclxl_cross_docking_panel"]["compounds"]):
            is_act = comp["role"] == "active_control"
            cpose_rel = f"cross_dock_poses/{rec_tid}__{comp['compound_id']}.sdf"
            dock_tar_entries.append((cpose_rel, pose_bytes, tarfile.REGTYPE, None))
            rows.append({
                "compound_id": comp["compound_id"],
                "role": comp["role"],
                "status": "ok",
                "vina_affinity_kcal_mol": (-11.0 + idx * 0.1) if is_act else (-7.5 + idx * 0.1),
                "cnn_score": (0.88 - idx * 0.01) if is_act else (0.45 - idx * 0.01),
                "cnn_affinity": (8.5 - idx * 0.05) if is_act else (5.8 - idx * 0.05),
                "descriptors": {"mol_weight": 750.0 + idx * 10.0},
                "pose_sdf_rel": cpose_rel,
                "pose_sdf_sha256": pose_sha,
                "receptor_pdb_rel": f"receptors/{rec_tid}_receptor.pdb",
                "top_pose_index": 0,
            })
        cross[rec_tid] = rows

    dock_summary = {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "docking_vina_gnina",
        "wave2_manifest_sha256": manifest_sha,
        "runtime_observed": {
            "gpu": "Synthetic Test GPU",
            "gnina_version_spec": "v1.3.3",
            "gnina_cli_version": "gnina v1.3.3 token=" + "ghp_" + ("B" * 36),
            "unlisted_secret_field": "sk-" + "ant-" + ("a" * 32),
        },
        "native_redock": native_rows,
        "bclxl_cross_docking": cross,
    }
    dock_bytes = (json.dumps(dock_summary, indent=2) + "\n").encode("utf-8")
    (dock_dir / "wave2_docking_summary.json").write_bytes(dock_bytes)
    dock_tar_entries.append(("wave2_docking_summary.json", dock_bytes, tarfile.REGTYPE, None))
    if duplicate_summary_in_tar:
        dock_tar_entries.append(("./wave2_docking_summary.json", dock_bytes, tarfile.REGTYPE, None))
    if include_bundle_manifest:
        mfiles = [
            {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
            for name, data, tflag, _ in dock_tar_entries
            if tflag == tarfile.REGTYPE and name != "./wave2_docking_summary.json"
        ]
        mdoc = json.dumps({"schema_version": 1, "files": mfiles}, indent=2).encode("utf-8")
        dock_tar_entries.append(("manifest.json", mdoc, tarfile.REGTYPE, None))
    _make_tar_with_entries(dock_dir / "wave2_docking_results.tar.gz", dock_tar_entries)
    dock_sha = hashlib.sha256(dock_bytes).hexdigest()

    (dock_dir / "dispatch_receipt.json").write_text(
        json.dumps(
            _make_receipt(
                "test-dock",
                "CPU",
                2000.0,
                1999.5,
                started_utc="2026-12-29T18:00:00Z",
                finished_utc="2026-12-29T18:30:00Z",
                dedicated_est=0.37,
            )
        ),
        encoding="utf-8",
    )

    if include_md:
        md_tar_entries: list[tuple[str, bytes, int, str | None]] = [
            ("./", b"", tarfile.DIRTYPE, None),
        ]
        md_trajs = []
        overrides = md_status_override or {}
        for entry in manifest["md_rescore_panel"]:
            is_act = entry["role"] == "active_control"
            st = overrides.get(entry["id"], "ok")
            ts_rel = f"timeseries/{entry['id']}_timeseries.csv"
            if st == "ok":
                md_tar_entries.append((ts_rel, ts_bytes, tarfile.REGTYPE, None))
                md_trajs.append({
                    "id": entry["id"],
                    "receptor_target_id": entry["receptor_target_id"],
                    "compound_id": entry["compound_id"],
                    "role": entry["role"],
                    "status": "ok",
                    "platform": "CUDA",
                    "elapsed_seconds": 500.0,
                    "production_ns": 2.0,
                    "timeseries_csv_rel": ts_rel,
                    "timeseries_csv_sha256": ts_sha,
                    "median_ligand_rmsd_tail_angstrom": 1.5 if is_act else 5.2,
                    "max_ligand_rmsd_angstrom": 2.1 if is_act else 7.4,
                    "median_receptor_ca_rmsd_tail_angstrom": 1.3,
                    "median_contact_retention_tail": 0.82 if is_act else 0.25,
                    "pose_retained_below_threshold": is_act,
                })
            else:
                md_trajs.append({
                    "id": entry["id"],
                    "receptor_target_id": entry["receptor_target_id"],
                    "compound_id": entry["compound_id"],
                    "role": entry["role"],
                    "status": st,
                    "error": "simulated failure with token " + "ghp_" + ("A" * 36),
                })
        md_params = dict(manifest["md_params"])
        md_params["production_ns"] = 2.0
        md_params["timestep_fs"] = 4.0
        md_params["hydrogen_mass_amu"] = 3.0
        md_summary = {
            "schema_version": 1,
            "study_id": manifest["study_id"],
            "stage": "md_openmm_cuda",
            "wave2_manifest_sha256": manifest_sha,
            "docking_summary_sha256": dock_sha,
            "runtime_observed": {"openmm_version": "8.6.1", "extra_dropped": "should_not_appear"},
            "md_params": md_params,
            "trajectories": md_trajs,
        }
        md_bytes = (json.dumps(md_summary, indent=2) + "\n").encode("utf-8")
        (md_dir / "wave2_md_summary.json").write_bytes(md_bytes)
        md_tar_entries.append(("wave2_md_summary.json", md_bytes, tarfile.REGTYPE, None))
        _make_tar_with_entries(md_dir / "wave2_md_results.tar.gz", md_tar_entries)

        if include_md_receipt:
            (md_dir / "dispatch_receipt.json").write_text(
                json.dumps(
                    _make_receipt(
                        "test-md",
                        "T4",
                        1999.5,
                        md_end_cu,
                        started_utc="2026-12-29T19:00:00Z",
                        finished_utc="2026-12-29T20:00:00Z",
                        session_stopped=md_stopped,
                    )
                ),
                encoding="utf-8",
            )
    return base_data, dock_bytes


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
        w2_md._validate_md_manifest(manifest)

    def test_validate_wave2_manifest_negative_branches(self) -> None:
        base = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            bad = json.loads(json.dumps(base))
            bad["epistemic_boundaries"]["confirmatory_claim_allowed"] = True
            bad["compute_policy"]["cu_budget_ceiling"] = 120.0
            bad["native_redock_targets"][0]["id"] = "../escape"
            bad["wave1_comparison_reference"]["targets_manifest_rel"] = "../outside.json"
            bad["md_rescore_panel"][1]["receptor_target_id"] = "3zlr_bclxl_wehi539"
            bad["md_rescore_panel"][5]["compound_id"] = "wrong_compound"
            bad_path = root / "bad_manifest.json"
            bad_path.write_text(json.dumps(bad), encoding="utf-8")

            res = w2_scorecard.validate_wave2_manifest(bad_path, repo_root=ROOT, check_local_pdb_archive=False)
            self.assertFalse(res["valid"])
            err_joined = "\n".join(res["errors"])
            self.assertIn("confirmatory_claim_allowed", err_joined)
            self.assertIn("cu_budget_ceiling", err_joined)
            self.assertIn("native_redock_targets id", err_joined)
            self.assertIn("Path traversal", err_joined)
            self.assertIn("cross_dock receptor", err_joined)
            self.assertIn("native_redock compound", err_joined)

            with self.assertRaises(ValueError):
                w2_dock._validate_manifest_basics(bad)

            # Negative tests for run_md_rescore_colab._validate_md_manifest
            for mutator in (
                lambda m: m["md_params"].update({"water_model": "evil_water"}),
                lambda m: m["md_params"].update({"protein_forcefield": "../evil.xml"}),
                lambda m: m["md_params"].update({"ligand_forcefield": "custom-1.0.offxml"}),
                lambda m: m["md_rescore_panel"].append(dict(m["md_rescore_panel"][0])),
            ):
                bad_md = json.loads(json.dumps(base))
                mutator(bad_md)
                with self.assertRaises(ValueError):
                    w2_md._validate_md_manifest(bad_md)

    def test_validate_wave2_manifest_local_pdb_archive_and_external_data_root(self) -> None:
        base = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_repo = root / "repo"
            ext_struct = root / "ext_structures"
            (fake_repo / "data" / "structures" / "colab-wave1-refs").mkdir(parents=True)
            (ext_struct / "colab-wave1-refs").mkdir(parents=True)

            # Build synthetic manifest with matching synthetic PDB bytes
            manifest = json.loads(json.dumps(base))
            manifest["wave1_comparison_reference"]["targets_manifest_rel"] = ""
            good_entries: list[tuple[str, bytes, int, str | None]] = [(".", b"", tarfile.DIRTYPE, None)]
            for idx, target in enumerate(manifest["native_redock_targets"]):
                data = f"data_pdb_{idx}\n".encode("utf-8")
                target["reference_sha256"] = hashlib.sha256(data).hexdigest()
                good_entries.append((target["reference_cif"], data, tarfile.REGTYPE, None))
            mpath = fake_repo / "wave2_manifest.json"
            mpath.write_text(json.dumps(manifest), encoding="utf-8")

            # 1. Valid exact-name archive under repo_root (with root '.' directory entry)
            tar_repo = fake_repo / "data" / "structures" / "colab-wave1-refs" / "pdb_refs.tar.gz"
            _make_tar_with_entries(tar_repo, good_entries)
            res_ok = w2_scorecard.validate_wave2_manifest(mpath, repo_root=fake_repo, check_local_pdb_archive=True)
            self.assertTrue(res_ok["valid"], res_ok["errors"])
            self.assertEqual(res_ok["local_pdb_archive"]["verified_count"], 5)

            # 2. Nested spoofed path (subdir/pdb-4qnq.cif) must be rejected as missing exact top-level file
            nested_entries = [
                ("subdir/" + name if name == "pdb-4qnq.cif" else name, data, tflag, lnk)
                for name, data, tflag, lnk in good_entries
            ]
            _make_tar_with_entries(tar_repo, nested_entries)
            res_nested = w2_scorecard.validate_wave2_manifest(mpath, repo_root=fake_repo, check_local_pdb_archive=True)
            self.assertFalse(res_nested["valid"])
            self.assertTrue(any("missing pdb-4qnq.cif" in e for e in res_nested["errors"]))

            # 3. SHA mismatch rejected
            tampered_entries = [
                (name, b"TAMPER" if name == "pdb-4qnq.cif" else data, tflag, lnk)
                for name, data, tflag, lnk in good_entries
            ]
            _make_tar_with_entries(tar_repo, tampered_entries)
            res_sha = w2_scorecard.validate_wave2_manifest(mpath, repo_root=fake_repo, check_local_pdb_archive=True)
            self.assertFalse(res_sha["valid"])
            self.assertTrue(any("SHA-256 mismatch" in e for e in res_sha["errors"]))

            # 4. Symlink / duplicate member rejected
            _make_tar_with_entries(tar_repo, [*good_entries, ("evil.cif", b"", tarfile.SYMTYPE, "/etc/passwd")])
            res_sym = w2_scorecard.validate_wave2_manifest(mpath, repo_root=fake_repo, check_local_pdb_archive=True)
            self.assertFalse(res_sym["valid"])
            _make_tar_with_entries(tar_repo, [*good_entries, ("./pdb-4qnq.cif", b"dup", tarfile.REGTYPE, None)])
            res_dup = w2_scorecard.validate_wave2_manifest(mpath, repo_root=fake_repo, check_local_pdb_archive=True)
            self.assertFalse(res_dup["valid"])
            self.assertTrue(any("duplicate member" in e for e in res_dup["errors"]))

            # 5. External struct_root fallback works when repo_root lacks pdb_refs.tar.gz
            tar_repo.unlink()
            _make_tar_with_entries(ext_struct / "colab-wave1-refs" / "pdb_refs.tar.gz", good_entries)
            res_ext = w2_scorecard.validate_wave2_manifest(
                mpath, repo_root=fake_repo, struct_root=ext_struct, check_local_pdb_archive=True
            )
            self.assertTrue(res_ext["valid"], res_ext["errors"])
            self.assertEqual(res_ext["local_pdb_archive"]["verified_count"], 5)

    def test_gnina_binary_selection_and_cuda_detection(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(w2_dock._select_gnina_spec(manifest, driver_major=580)["version"], "v1.3.3")
        self.assertEqual(w2_dock._select_gnina_spec(manifest, driver_major=550)["version"], "v1.3.2")
        self.assertEqual(w2_dock._select_gnina_spec(manifest, driver_major=580, force_fallback=True)["version"], "v1.3.2")

        with tempfile.TemporaryDirectory() as tmp:
            fake_usr = Path(tmp)
            self.assertEqual(w2_md._openmm_cuda_extra(fake_usr), "openmm[cuda12]")
            (fake_usr / "cuda-13.1").mkdir()
            (fake_usr / "cuda-12.8").mkdir()
            self.assertEqual(w2_md._openmm_cuda_extra(fake_usr, driver_major=580), "openmm[cuda13]")
            # Older R570 driver must stay on cuda12 even when cuda-13* directory exists
            self.assertEqual(w2_md._openmm_cuda_extra(fake_usr, driver_major=570), "openmm[cuda12]")
            # Active /usr/local/cuda -> cuda-12.8 symlink wins over presence of cuda-13.1 dir
            if _try_symlink(fake_usr / "cuda", fake_usr / "cuda-12.8", is_dir=True):
                self.assertEqual(w2_md._openmm_cuda_extra(fake_usr, driver_major=580), "openmm[cuda12]")

    def test_collect_nvidia_cu12_lib_dirs_ignores_cwd_and_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cwd_dir = root / "cwd"
            (cwd_dir / "nvidia" / "cuda_runtime" / "lib").mkdir(parents=True)

            site_dir = root / "site-packages"
            good_lib = site_dir / "nvidia" / "cudnn" / "lib"
            good_lib.mkdir(parents=True)
            disallowed_lib = site_dir / "nvidia" / "evil_pkg" / "lib"
            disallowed_lib.mkdir(parents=True)
            sym_pkg = site_dir / "nvidia" / "cublas"
            _try_symlink(sym_pkg, cwd_dir / "nvidia" / "cuda_runtime", is_dir=True)

            with mock.patch.object(sys, "path", [str(cwd_dir), "", *sys.path]):
                default_dirs = w2_dock._collect_nvidia_cu12_lib_dirs()
                self.assertFalse(any(str(cwd_dir) in d for d in default_dirs))

            found = w2_dock._collect_nvidia_cu12_lib_dirs(site_roots=[site_dir])
            self.assertEqual(found, [str(good_lib.resolve())])

    def test_ensure_gnina_binary_supply_chain_verification_and_cleanup(self) -> None:
        # 1. Direct _HttpsOnlyRedirectHandler verification (https allowed; http downgrade rejected)
        handler = w2_dock._HttpsOnlyRedirectHandler()
        orig_req = urllib.request.Request("https://github.com/gnina/gnina/releases/download/v1.3.3/gnina")
        redir_abs = handler.redirect_request(orig_req, None, 302, "Found", {}, "https://objects.githubusercontent.com/bin")
        self.assertEqual(redir_abs.full_url, "https://objects.githubusercontent.com/bin")
        redir_rel = handler.redirect_request(orig_req, None, 302, "Found", {}, "/cdn/gnina")
        self.assertEqual(redir_rel.full_url, "https://github.com/cdn/gnina")
        with self.assertRaises(ValueError):
            handler.redirect_request(orig_req, None, 302, "Found", {}, "http://downgrade.example/gnina")

        payload = b"ELF_FAKE_GNINA_BINARY_BYTES"
        good_sha = hashlib.sha256(payload).hexdigest()
        spec = {
            "version": "v1.3.3",
            "filename": "gnina.cuda12.8.static",
            "url": "https://example.org/gnina.cuda12.8.static",
            "expected_bytes": len(payload),
            "expected_sha256": good_sha,
        }

        class _FakeResp(io.BytesIO):
            def __init__(self, data: bytes, final_url: str = "https://example.org/gnina.cuda12.8.static", fail_after: int | None = None):
                super().__init__(data)
                self._final_url = final_url
                self._fail_after = fail_after
                self._reads = 0

            def read(self, size: int = -1) -> bytes:
                self._reads += 1
                if self._fail_after is not None and self._reads >= self._fail_after:
                    raise http.client.IncompleteRead(b"partial", expected=len(payload))
                return super().read(size)

            def geturl(self) -> str:
                return self._final_url

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        class _FakeOpener:
            def __init__(self, responses):
                self._responses = list(responses)
                self.calls = 0

            def open(self, req, timeout=60):
                self.calls += 1
                item = self._responses.pop(0)
                if isinstance(item, Exception):
                    raise item
                return item

        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"

            # 2. Transient URLError + IncompleteRead both retry and succeed, then cache hits with 0 calls
            opener_retry = _FakeOpener([
                urllib.error.URLError("transient"),
                _FakeResp(payload, fail_after=1),
                _FakeResp(payload),
            ])
            path, sha = w2_dock._ensure_gnina_binary(spec, bin_dir, opener=opener_retry, max_retries=3, sleep_fn=lambda _: None)
            self.assertEqual(sha, good_sha)
            self.assertTrue(path.is_file())
            self.assertEqual(opener_retry.calls, 3)

            opener_unused = _FakeOpener([])
            path2, sha2 = w2_dock._ensure_gnina_binary(spec, bin_dir, opener=opener_unused, sleep_fn=lambda _: None)
            self.assertEqual(path2, path)
            self.assertEqual(sha2, good_sha)
            self.assertEqual(opener_unused.calls, 0)

            # 3. SHA mismatch, byte overrun, and HTTP downgrade fail FAST (1 call) and leave bin_dir empty
            for label, bad_resp in (
                ("sha", _FakeResp(b"X" * len(payload))),
                ("overrun", _FakeResp(payload + b"EXTRA")),
                ("downgrade", _FakeResp(payload, final_url="http://downgrade.example/gnina")),
            ):
                bad_dir = Path(tmp) / f"bad_{label}"
                op = _FakeOpener([bad_resp])
                with self.assertRaises(ValueError):
                    w2_dock._ensure_gnina_binary(spec, bad_dir, opener=op, max_retries=3, sleep_fn=lambda _: None)
                self.assertEqual(op.calls, 1)
                self.assertEqual(list(bad_dir.iterdir()), [])

            # 4. Truncated response retries and raises ValueError after attempts exhausted, leaving empty dir
            trunc_dir = Path(tmp) / "trunc"
            op_trunc = _FakeOpener([_FakeResp(payload[:-2]), _FakeResp(payload[:-1])])
            with self.assertRaises(ValueError):
                w2_dock._ensure_gnina_binary(spec, trunc_dir, opener=op_trunc, max_retries=2, sleep_fn=lambda _: None)
            self.assertEqual(op_trunc.calls, 2)
            self.assertEqual(list(trunc_dir.iterdir()), [])

            # 5. Exhausted transient errors raise RuntimeError and leave empty dir
            err_dir = Path(tmp) / "err_exhaust"
            op_err = _FakeOpener([urllib.error.URLError("down1"), urllib.error.URLError("down2")])
            with self.assertRaises(RuntimeError):
                w2_dock._ensure_gnina_binary(spec, err_dir, opener=op_err, max_retries=2, sleep_fn=lambda _: None)
            self.assertEqual(op_err.calls, 2)
            self.assertEqual(list(err_dir.iterdir()), [])

    def test_openmm_xml_and_openff_name_security(self) -> None:
        self.assertEqual(w2_md._unconstrained_openff_name("openff-2.1.0"), "openff_unconstrained-2.1.0.offxml")
        self.assertEqual(w2_md._unconstrained_openff_name("openff-2.1.0.offxml"), "openff_unconstrained-2.1.0.offxml")
        self.assertEqual(
            w2_md._unconstrained_openff_name("openff_unconstrained-2.1.0.offxml"),
            "openff_unconstrained-2.1.0.offxml",
        )
        for bad_ff in ("../evil.offxml", "/tmp/evil.offxml", "http://evil/x.offxml", "custom-1.0.offxml"):
            with self.assertRaises(ValueError):
                w2_md._unconstrained_openff_name(bad_ff)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir = root / "openmm_data"
            (data_dir / "amber14").mkdir(parents=True)
            valid_xml = data_dir / "amber14" / "tip3p.xml"
            valid_xml.write_text("<ForceField/>\n", encoding="utf-8")
            outside_xml = root / "evil.xml"
            outside_xml.write_text("<ForceField><Script>1/0</Script></ForceField>\n", encoding="utf-8")
            has_sym_xml = _try_symlink(data_dir / "sym.xml", outside_xml)

            resolved = w2_md._resolve_builtin_openmm_xml("amber14/tip3p.xml", data_dir=data_dir)
            self.assertEqual(Path(resolved), valid_xml.resolve())
            bad_xmls = ["../evil.xml", "/etc/passwd.xml", "amber14\\tip3p.xml", "not_found.xml"]
            if has_sym_xml:
                bad_xmls.append("sym.xml")
            for bad_xml in bad_xmls:
                with self.assertRaises(ValueError):
                    w2_md._resolve_builtin_openmm_xml(bad_xml, data_dir=data_dir)

            # OpenFF .offxml resolved strictly inside installed ff_dirs (never CWD)
            ff_dir = root / "openforcefields_data"
            ff_dir.mkdir()
            valid_off = ff_dir / "openff_unconstrained-2.1.0.offxml"
            valid_off.write_text("<SMIRNOFF/>\n", encoding="utf-8")
            sym_off_dir = root / "sym_ff"
            sym_off_dir.mkdir()
            resolved_off = w2_md._resolve_builtin_openff_offxml("openff-2.1.0", ff_dirs=[ff_dir])
            self.assertEqual(Path(resolved_off), valid_off.resolve())
            if _try_symlink(sym_off_dir / "openff_unconstrained-2.1.0.offxml", outside_xml):
                with self.assertRaises(ValueError):
                    w2_md._resolve_builtin_openff_offxml("openff-2.1.0", ff_dirs=[sym_off_dir])

    def test_safe_extract_tar_rejects_traversal_links_duplicates_symlinks_and_accepts_root_dot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mod in (w2_dock, w2_md):
                # Benign root '.' directory member + normal file succeeds
                t_ok = root / f"{mod.__name__}_ok.tar.gz"
                _make_tar_with_entries(
                    t_ok,
                    [(".", b"", tarfile.DIRTYPE, None), ("sub/good.txt", b"ok", tarfile.REGTYPE, None)],
                )
                out_ok = mod._safe_extract_tar(t_ok, root / f"out_{mod.__name__}_ok")
                self.assertEqual(len(out_ok), 1)

                # Symlinked dest_dir fails closed
                sym_dest = root / f"sym_{mod.__name__}"
                if _try_symlink(sym_dest, root / f"out_{mod.__name__}_ok", is_dir=True):
                    with self.assertRaises(ValueError):
                        mod._safe_extract_tar(t_ok, sym_dest)

                for label, entries, kwargs in (
                    ("trav", [("../escape.txt", b"bad", tarfile.REGTYPE, None)], {}),
                    ("abs", [("/etc/passwd", b"bad", tarfile.REGTYPE, None)], {}),
                    ("dotfile", [(".", b"bad", tarfile.REGTYPE, None)], {}),
                    ("dup", [("a.txt", b"1", tarfile.REGTYPE, None), ("./a.txt", b"2", tarfile.REGTYPE, None)], {}),
                    ("sym", [("link.pdb", b"", tarfile.SYMTYPE, "/etc/passwd")], {}),
                    ("col", [("C:evil.cif", b"x", tarfile.REGTYPE, None)], {}),
                    ("cap", [(f"f{i}.txt", b"a", tarfile.REGTYPE, None) for i in range(4)], {"max_members": 2}),
                    ("bcap", [("big.txt", b"x" * 200, tarfile.REGTYPE, None)], {"max_total_bytes": 100}),
                ):
                    tpath = root / f"{mod.__name__}_{label}.tar.gz"
                    _make_tar_with_entries(tpath, entries)
                    out_dir = root / f"out_{mod.__name__}_{label}"
                    with self.assertRaises(ValueError):
                        mod._safe_extract_tar(tpath, out_dir, **kwargs)
                    if label == "bcap":
                        self.assertFalse((out_dir / "big.txt").exists())

    def test_bundle_packer_to_scorecard_and_structure_compare_contract(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        eb = manifest["epistemic_boundaries"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Docking & MD bundle packers -> _load_verified_summary_pair + structure_compare.verify_manifest
            for label, packer, sum_name, tar_name in (
                ("dock", w2_dock._pack_results_bundle, "wave2_docking_summary.json", "wave2_docking_results.tar.gz"),
                ("md", w2_md._pack_md_bundle, "wave2_md_summary.json", "wave2_md_results.tar.gz"),
            ):
                bdir = root / f"{label}_bundle_dir"
                (bdir / "sub").mkdir(parents=True)
                (bdir / "sub" / "artifact.txt").write_text("clean artifact\n", encoding="utf-8")
                (bdir / ".hidden.tmp").write_text("must be excluded\n", encoding="utf-8")
                outside = root / f"{label}_outside.txt"
                outside.write_text("secret\n", encoding="utf-8")
                _try_symlink(bdir / "link.txt", outside)

                dispatch_dir = root / f"{label}_dispatch" / "nested_out"
                summary_path = dispatch_dir / sum_name
                summary_path.parent.mkdir(parents=True)
                summary_path.write_text(json.dumps({"stage": label, "ok": True}) + "\n", encoding="utf-8")
                tar_out = dispatch_dir / tar_name
                packer(bdir, summary_path, tar_out, study_id=manifest["study_id"], epistemic_boundaries=eb)

                doc, sha, members, _tsha = w2_scorecard._load_verified_summary_pair(dispatch_dir, sum_name, tar_name)
                self.assertEqual(doc["stage"], label)
                self.assertEqual(sha, w2_scorecard.cd.sha256_file(summary_path))
                self.assertIn("manifest.json", members)
                self.assertNotIn(".hidden.tmp", members)
                self.assertNotIn("link.txt", members)

                extract_dir = root / f"{label}_extracted"
                w2_dock._safe_extract_tar(tar_out, extract_dir)
                sc_res = w2_scorecard.cd.verify_structure_manifest(
                    extract_dir / "manifest.json", candidate=extract_dir / sum_name
                )
                self.assertGreaterEqual(sc_res["files_verified"], 2)

            # 2. Negative _load_verified_summary_pair tests (manifest.json tamper, omitted summary, symlink, traversal)
            neg_dir = root / "neg_dispatch"
            neg_dir.mkdir()
            sbytes = b'{"stage": "neg"}\n'
            ssha = hashlib.sha256(sbytes).hexdigest()
            (neg_dir / "s.json").write_bytes(sbytes)

            # Bad hash in manifest.json
            bad_m1 = json.dumps({"files": [{"path": "s.json", "sha256": "0" * 64, "bytes": len(sbytes)}]}).encode()
            _make_tar_with_entries(
                neg_dir / "b1.tar.gz",
                [("s.json", sbytes, tarfile.REGTYPE, None), ("manifest.json", bad_m1, tarfile.REGTYPE, None)],
            )
            with self.assertRaises(ValueError):
                w2_scorecard._load_verified_summary_pair(neg_dir, "s.json", "b1.tar.gz")

            # manifest.json omits summary file
            other_b = b"other\n"
            bad_m2 = json.dumps({"files": [{"path": "other.txt", "sha256": hashlib.sha256(other_b).hexdigest(), "bytes": len(other_b)}]}).encode()
            _make_tar_with_entries(
                neg_dir / "b2.tar.gz",
                [
                    ("s.json", sbytes, tarfile.REGTYPE, None),
                    ("other.txt", other_b, tarfile.REGTYPE, None),
                    ("manifest.json", bad_m2, tarfile.REGTYPE, None),
                ],
            )
            with self.assertRaises(ValueError):
                w2_scorecard._load_verified_summary_pair(neg_dir, "s.json", "b2.tar.gz")

            # Symlink or traversal member in bundle tar
            for tname, bad_entry in (
                ("b3.tar.gz", ("sym.txt", b"", tarfile.SYMTYPE, "/etc/passwd")),
                ("b4.tar.gz", ("../escape.txt", b"x", tarfile.REGTYPE, None)),
            ):
                _make_tar_with_entries(neg_dir / tname, [("s.json", sbytes, tarfile.REGTYPE, None), bad_entry])
                with self.assertRaises(ValueError):
                    w2_scorecard._load_verified_summary_pair(neg_dir, "s.json", tname)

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

    def test_bedroc_exact_properties_ties_and_large_alpha(self) -> None:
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

        res_lo = w2_scorecard.compute_bedroc(perfect, direction="lower", alpha=20.0)
        self.assertAlmostEqual(res_lo["bedroc"], 0.0, places=6)

        tied_sep = [
            {"compound_id": f"a{i}", "role": "active_control", "score": 10.0} for i in range(5)
        ] + [
            {"compound_id": f"i{i}", "role": "inactive_control", "score": 1.0} for i in range(5)
        ]
        res_tied_sep = w2_scorecard.compute_bedroc(tied_sep, direction="higher", alpha=20.0)
        self.assertAlmostEqual(res_tied_sep["bedroc"], 1.0, places=6)

        all_tied = [
            {"compound_id": f"a{i}", "role": "active_control", "score": -8.0} for i in range(5)
        ] + [
            {"compound_id": f"i{i}", "role": "inactive_control", "score": -8.0} for i in range(5)
        ]
        res_tied = w2_scorecard.compute_bedroc(all_tied, direction="lower", alpha=20.0)
        self.assertAlmostEqual(res_tied["rie"], 1.0, places=6)
        self.assertAlmostEqual(res_tied["bedroc"], 0.5, places=6)

        res_big_hi = w2_scorecard.compute_bedroc(perfect, direction="higher", alpha=10000.0)
        res_big_lo = w2_scorecard.compute_bedroc(perfect, direction="lower", alpha=10000.0)
        self.assertAlmostEqual(res_big_hi["bedroc"], 1.0, places=6)
        self.assertAlmostEqual(res_big_lo["bedroc"], 0.0, places=6)

        # Asymmetric control split (2 actives vs 8 inactives, Ra = 0.2 != 1 - Ra)
        asym_best = [
            {"compound_id": "a0", "role": "active_control", "score": 10.0},
            {"compound_id": "a1", "role": "active_control", "score": 9.0},
            *[{"compound_id": f"i{i}", "role": "inactive_control", "score": 5.0 - i} for i in range(8)],
        ]
        self.assertAlmostEqual(w2_scorecard.compute_bedroc(asym_best, direction="higher", alpha=20.0)["bedroc"], 1.0, places=6)
        self.assertAlmostEqual(w2_scorecard.compute_bedroc(asym_best, direction="lower", alpha=20.0)["bedroc"], 0.0, places=6)

        # Interior asymmetric ranking (actives at 1-based ranks 2 and 5 out of 10, alpha=20)
        # Analytic Truchon & Bayly: shifted sum = exp(-2) + exp(-8), denom = 0.2 * (1 - exp(-20)) / (1 - exp(-2))
        import math
        asym_mid = [
            {"compound_id": "i0", "role": "inactive_control", "score": 10.0},
            {"compound_id": "a0", "role": "active_control", "score": 9.0},
            {"compound_id": "i1", "role": "inactive_control", "score": 8.0},
            {"compound_id": "i2", "role": "inactive_control", "score": 7.0},
            {"compound_id": "a1", "role": "active_control", "score": 6.0},
            *[{"compound_id": f"i{k}", "role": "inactive_control", "score": 5.0 - k} for k in range(3, 8)],
        ]
        res_mid = w2_scorecard.compute_bedroc(asym_mid, direction="higher", alpha=20.0)
        expected_rie = (math.exp(-2.0) + math.exp(-8.0)) / (0.2 * (1.0 - math.exp(-20.0)) / (1.0 - math.exp(-2.0)))
        rie_max = (1.0 - math.exp(-4.0)) / (0.2 * (1.0 - math.exp(-20.0)))
        rie_min = (math.exp(-16.0) - math.exp(-20.0)) / (0.2 * (1.0 - math.exp(-20.0)))
        expected_bedroc = (expected_rie - rie_min) / (rie_max - rie_min)
        self.assertAlmostEqual(res_mid["rie"], expected_rie, places=5)
        self.assertAlmostEqual(res_mid["bedroc"], expected_bedroc, places=5)

        # Invalid BEDROC inputs fail closed
        with self.assertRaises(ValueError):
            w2_scorecard.compute_bedroc([{"compound_id": "a0", "role": "active_control", "score": 1.0}], "higher", 20.0)
        with self.assertRaises(ValueError):
            w2_scorecard.compute_bedroc(
                [{"compound_id": "a0", "role": "active_control", "score": float("nan")},
                 {"compound_id": "i0", "role": "inactive_control", "score": 1.0}],
                "higher",
                20.0,
            )
        with self.assertRaises(ValueError):
            w2_scorecard.compute_bedroc(perfect, "invalid_dir", 20.0)
        with self.assertRaises(ValueError):
            w2_scorecard.compute_bedroc(perfect, "higher", -1.0)

    def test_build_wave2_scorecard_end_to_end_bundle_verification_receipts_and_cleanup(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        manifest_sha = w2_scorecard.cd.sha256_file(STUDY_DIR / "wave2_manifest.json")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            # Use Wave 1 data_root/structures layout to verify --data-root convention works seamlessly
            data_root, dock_bytes = _build_synthetic_wave2_fixture(
                tmp_root, manifest, manifest_sha, use_wave1_structures_subdir=True
            )
            dock_dir = data_root / "structures" / "colab-wave2-docking"

            # 1. Refuse writing inside input directory, overwriting manifest, or targeting symlink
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
            sym_out = tmp_root / "sym_out.json"
            if _try_symlink(sym_out, tmp_root / "real_target.json"):
                with self.assertRaises(ValueError):
                    w2_scorecard.build_wave2_scorecard(
                        manifest_path=STUDY_DIR / "wave2_manifest.json",
                        data_root=data_root,
                        out_path=sym_out,
                        custom_out=True,
                        repo_root=ROOT,
                    )

            # 2. Clean build verifies every bundled file, receipts, allowlist+secret redaction, framing note, location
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
            self.assertEqual(sc["bundle_verification"]["docking_files_verified"], 40)
            self.assertEqual(sc["bundle_verification"]["md_files_verified"], 7)
            self.assertNotIn("unlisted_secret_field", sc["runtime_observed_docking"])
            self.assertIn("[REDACTED:", sc["runtime_observed_docking"]["gnina_cli_version"])
            self.assertNotIn("ghp_", sc["runtime_observed_docking"]["gnina_cli_version"])
            self.assertNotIn("extra_dropped", sc["md_rescore"]["runtime_observed"])
            self.assertTrue(sc["md_rescore"]["md_params"]["caveat"].startswith("2 ns explicit-solvent MD"))
            self.assertIn("2 ns", sc["epistemic_boundaries"]["executed_md_note"])
            self.assertEqual(sc["benchmark_reports_location"]["relative_to"], "scorecard_directory")
            self.assertEqual(sc["md_rescore"]["status"], "completed")
            # Verify cross-docking benchmark directions, metric values, and Wave 1 comparison
            for rec_tid in ("4qnq_bclxl_navitoclax", "2yxj_bclxl_abt737"):
                rb = sc["bclxl_cross_docking_benchmark"][rec_tid]
                self.assertEqual(rb["vina_affinity_kcal_mol"]["direction"], "lower")
                self.assertEqual(rb["gnina_cnn_score"]["direction"], "higher")
                self.assertEqual(rb["gnina_cnn_affinity"]["direction"], "higher")
                self.assertEqual(rb["mw_confounder_baseline"]["direction"], "higher")
                for mname in ("vina_affinity_kcal_mol", "gnina_cnn_score", "gnina_cnn_affinity"):
                    self.assertAlmostEqual(rb[mname]["ranking_metrics"]["roc_auc"], 1.0, places=6)
                    self.assertAlmostEqual(rb[mname]["bedroc"]["bedroc"], 1.0, places=6)
                self.assertAlmostEqual(rb["mw_confounder_baseline"]["ranking_metrics"]["roc_auc"], 0.0, places=6)
                self.assertAlmostEqual(rb["mw_confounder_baseline"]["bedroc"]["bedroc"], 0.0, places=6)
            self.assertIsNotNone(sc["wave1_boltz2_vs_wave2_docking"])
            self.assertIn("boltz2_affinity_pred_value", sc["wave1_boltz2_vs_wave2_docking"]["wave1_methods"])
            self.assertAlmostEqual(sc["colab_cu_audit"]["net_cu_spent"], 2.0)
            self.assertAlmostEqual(sc["colab_cu_audit"]["sum_session_cu_deltas"], 2.0)
            self.assertAlmostEqual(sc["colab_cu_audit"]["direct_vm_estimated_cu"], 1.87)
            reports_root = tmp_root / "wave2_scorecard_test.json.reports"
            prior_runs = list(reports_root.iterdir())
            self.assertEqual(len(prior_runs), 1)

            # 3. Mid-build error cleans up ONLY the failed run_dir
            prior_text = out_file.read_text(encoding="utf-8")
            with mock.patch.object(w2_scorecard, "_audit_wave2_receipts", side_effect=ValueError("boom")):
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

            # 4. Tamper with dispatch summary vs bundle copy -> fails closed
            (dock_dir / "wave2_docking_summary.json").write_bytes(dock_bytes + b" ")
            with self.assertRaises(ValueError):
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=data_root,
                    out_path=out_file,
                    custom_out=True,
                    repo_root=ROOT,
                )

        # 5. Docking-only mode (no colab-wave2-md dir) succeeds with md_rescore.status == "not_run_yet"
        with tempfile.TemporaryDirectory() as tmp2:
            dr_dock_only, _ = _build_synthetic_wave2_fixture(Path(tmp2), manifest, manifest_sha, include_md=False)
            sc_dock = w2_scorecard.build_wave2_scorecard(
                manifest_path=STUDY_DIR / "wave2_manifest.json",
                data_root=dr_dock_only,
                out_path=Path(tmp2) / "dock_only.json",
                custom_out=True,
                repo_root=ROOT,
            )
            self.assertEqual(sc_dock["md_rescore"]["status"], "not_run_yet")
            self.assertEqual(len(sc_dock["colab_cu_audit"]["sessions"]), 1)

    def test_build_wave2_scorecard_fail_closed_receipts_orphan_md_types_and_partial_md(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        manifest_sha = w2_scorecard.cd.sha256_file(STUDY_DIR / "wave2_manifest.json")

        # 1. Missing MD receipt -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, include_md_receipt=False)
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("Missing required Wave 2 dispatch_receipt.json", str(ctx.exception))

        # 2. Orphan Stage C receipt (failed/unstopped) WITHOUT wave2_md_summary.json -> STILL audited and fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, include_md=False)
            orphan_md_dir = dr / "colab-wave2-md"
            orphan_md_dir.mkdir()
            (orphan_md_dir / "dispatch_receipt.json").write_text(
                json.dumps(
                    _make_receipt(
                        "orphan-md",
                        "T4",
                        1999.5,
                        1995.0,
                        started_utc="2026-12-29T19:00:00Z",
                        finished_utc="2026-12-29T20:00:00Z",
                        session_stopped=False,
                    )
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("did not stop cleanly", str(ctx.exception))

        # 3. Orphan wave2_md_results.tar.gz without wave2_md_summary.json -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, include_md=False)
            orphan_md_dir = dr / "colab-wave2-md"
            orphan_md_dir.mkdir()
            (orphan_md_dir / "wave2_md_results.tar.gz").write_bytes(b"partial")
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("Incomplete Stage C output", str(ctx.exception))

        # 4. Null balance/cu_delta in receipt -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, md_end_cu=None)
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("missing finite", str(ctx.exception))

        # 5. CU ceiling exceeded -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, md_end_cu=1900.0)
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("exceeded ceiling", str(ctx.exception))

        # 6. Corrupt bundled pose SDF inside tarball -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(
                Path(tmp), manifest, manifest_sha, include_bundle_manifest=False, corrupt_bundled_pose=True
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("SHA-256 mismatch", str(ctx.exception))

        # 7. Duplicate summary member inside tarball -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(
                Path(tmp), manifest, manifest_sha, include_bundle_manifest=False, duplicate_summary_in_tar=True
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("Duplicate tar member", str(ctx.exception))

        # 8. Malformed non-numeric scalar field in summary -> fails closed on strict type check
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(
                Path(tmp), manifest, manifest_sha, redock_field_override={"rmsd_top_cnn_angstrom": "not_a_number"}
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("Expected finite number", str(ctx.exception))

        # 9. Cleanly-stopped orphan Stage C receipt without wave2_md_summary.json -> fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha, include_md=False)
            orphan_md_dir = dr / "colab-wave2-md"
            orphan_md_dir.mkdir()
            (orphan_md_dir / "dispatch_receipt.json").write_text(
                json.dumps(
                    _make_receipt(
                        "orphan-md-clean",
                        "T4",
                        1999.5,
                        1998.0,
                        started_utc="2026-12-29T19:00:00Z",
                        finished_utc="2026-12-29T20:00:00Z",
                        session_stopped=True,
                    )
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("dispatch_receipt.json present without wave2_md_summary.json", str(ctx.exception))

        # 10. Mid-study balance top-up masking >45 CU spend triggers sum_session_cu_deltas gate;
        #     negative / inconsistent cu_delta also fails closed
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha)
            (dr / "colab-wave2-docking" / "dispatch_receipt.json").write_text(
                json.dumps(_make_receipt("dock-topup", "CPU", 2000.0, 1970.0, started_utc="2026-12-29T18:00:00Z", finished_utc="2026-12-29T18:30:00Z")),
                encoding="utf-8",
            )
            (dr / "colab-wave2-md" / "dispatch_receipt.json").write_text(
                json.dumps(_make_receipt("md-topup", "T4", 2500.0, 2470.0, started_utc="2026-12-29T19:00:00Z", finished_utc="2026-12-29T20:00:00Z")),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("Summed Wave 2 session CU deltas", str(ctx.exception))

            # Tampered cu_delta disagreeing with start-end fails closed
            bad_rec = _make_receipt("md-bad-delta", "T4", 2500.0, 2470.0, started_utc="2026-12-29T19:00:00Z", finished_utc="2026-12-29T20:00:00Z")
            bad_rec["postflight"]["cu_delta"] = 1.0
            (dr / "colab-wave2-md" / "dispatch_receipt.json").write_text(json.dumps(bad_rec), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                w2_scorecard.build_wave2_scorecard(
                    manifest_path=STUDY_DIR / "wave2_manifest.json",
                    data_root=dr,
                    out_path=Path(tmp) / "out.json",
                    custom_out=True,
                    repo_root=ROOT,
                )
            self.assertIn("disagrees with start-end", str(ctx.exception))

        # 11. Symlink guards on --data-root, colab-wave2-md, dispatch_receipt.json, and reports_base
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(Path(tmp), manifest, manifest_sha)
            sym_dr = Path(tmp) / "sym_data_root"
            if _try_symlink(sym_dr, dr, is_dir=True):
                with self.assertRaises(ValueError):
                    w2_scorecard.build_wave2_scorecard(
                        manifest_path=STUDY_DIR / "wave2_manifest.json",
                        data_root=sym_dr,
                        out_path=Path(tmp) / "out.json",
                        custom_out=True,
                        repo_root=ROOT,
                    )
            out_with_sym_rep = Path(tmp) / "symrep.json"
            if _try_symlink(Path(tmp) / "symrep.json.reports", dr / "colab-wave2-docking", is_dir=True):
                with self.assertRaises(ValueError):
                    w2_scorecard.build_wave2_scorecard(
                        manifest_path=STUDY_DIR / "wave2_manifest.json",
                        data_root=dr,
                        out_path=out_with_sym_rep,
                        custom_out=True,
                        repo_root=ROOT,
                    )
            real_rec = Path(tmp) / "real_rec.json"
            real_rec.write_text((dr / "colab-wave2-md" / "dispatch_receipt.json").read_text(encoding="utf-8"), encoding="utf-8")
            (dr / "colab-wave2-md" / "dispatch_receipt.json").unlink()
            if _try_symlink(dr / "colab-wave2-md" / "dispatch_receipt.json", real_rec):
                with self.assertRaises(ValueError):
                    w2_scorecard.build_wave2_scorecard(
                        manifest_path=STUDY_DIR / "wave2_manifest.json",
                        data_root=dr,
                        out_path=Path(tmp) / "out2.json",
                        custom_out=True,
                        repo_root=ROOT,
                    )

        # 12. Partial MD error -> status "partial", error secret redacted
        with tempfile.TemporaryDirectory() as tmp:
            dr, _ = _build_synthetic_wave2_fixture(
                Path(tmp), manifest, manifest_sha, md_status_override={"4qnq_azd5991": "error"}
            )
            sc = w2_scorecard.build_wave2_scorecard(
                manifest_path=STUDY_DIR / "wave2_manifest.json",
                data_root=dr,
                out_path=Path(tmp) / "out.json",
                custom_out=True,
                repo_root=ROOT,
            )
            self.assertEqual(sc["md_rescore"]["status"], "partial")
            err_row = next(t for t in sc["md_rescore"]["trajectories"] if t["id"] == "4qnq_azd5991")
            self.assertEqual(err_row["status"], "error")
            self.assertIn("[REDACTED:", err_row["error"])
            self.assertNotIn("ghp_", err_row["error"])

    def test_build_wave2_scorecard_cli_clean_exit_codes(self) -> None:
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf_out), redirect_stderr(buf_err):
            rc_check = w2_scorecard.main(["--check-manifest"])
        self.assertEqual(rc_check, 0)
        self.assertTrue(json.loads(buf_out.getvalue())["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            # Missing artifacts without --check-manifest suggests --check-manifest
            buf_out2, buf_err2 = io.StringIO(), io.StringIO()
            with redirect_stdout(buf_out2), redirect_stderr(buf_err2):
                rc_missing = w2_scorecard.main(["--struct-root", tmp, "--out", str(Path(tmp) / "sc.json")])
            self.assertEqual(rc_missing, 2)
            self.assertIn("--check-manifest", buf_err2.getvalue())

            # Missing --manifest WITH --check-manifest must NOT print contradictory --check-manifest hint
            buf_out3, buf_err3 = io.StringIO(), io.StringIO()
            with redirect_stdout(buf_out3), redirect_stderr(buf_err3):
                rc_bad_m = w2_scorecard.main(["--check-manifest", "--manifest", str(Path(tmp) / "nope.json")])
            self.assertEqual(rc_bad_m, 2)
            self.assertNotIn("pass --check-manifest", buf_err3.getvalue())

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

            (bundle / "native_redock_poses" / "4qnq_bclxl_navitoclax_redock.sdf").write_bytes(b"tampered\n")
            with self.assertRaises(ValueError):
                w2_md._resolve_verified_pose_inputs(manifest, summary, bundle)

    def test_split_pdb_chain_breaks_handles_gaps_and_reordered_atoms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "in.pdb"
            dst = root / "out.pdb"
            src.write_text(
                "ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00 20.00           N\n"
                "ATOM      2  C   ALA A   1       1.000   0.000   0.000  1.00 20.00           C\n"
                "ATOM      3  N   GLY A   2       2.330   0.000   0.000  1.00 20.00           N\n"
                "ATOM      4  C   GLY A   2       3.500   0.000   0.000  1.00 20.00           C\n"
                "ATOM      5  CA  VAL A  20      14.500   0.000   0.000  1.00 20.00           C\n"
                "ATOM      6  N   VAL A  20      15.000   0.000   0.000  1.00 20.00           N\n"
                "ATOM      7  C   VAL A  20      16.200   0.000   0.000  1.00 20.00           C\n"
                "END\n",
                encoding="utf-8",
            )
            splits = w2_md._split_pdb_chain_breaks(src, dst)
            self.assertEqual(splits, 1)
            out_lines = dst.read_text(encoding="utf-8").splitlines()
            self.assertIn("TER", out_lines)
            atom_chains = [ln[21] for ln in out_lines if ln.startswith("ATOM  ")]
            self.assertEqual(atom_chains, ["A", "A", "A", "A", "B", "B", "B"])

    def test_docking_resume_canonical_paths_symlinks_and_checkpoint_preserves_stage_b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "bundle"
            (bundle / "receptors").mkdir(parents=True)
            (bundle / "native_ligands").mkdir(parents=True)
            (bundle / "native_redock_poses").mkdir(parents=True)
            (bundle / "cross_dock_poses").mkdir(parents=True)

            rec_b, nat_b, pose_b = b"REC\n", b"NAT\n", b"POSE\n"
            (bundle / "receptors" / "t1_receptor.pdb").write_bytes(rec_b)
            (bundle / "native_ligands" / "t1_native.sdf").write_bytes(nat_b)
            (bundle / "native_redock_poses" / "t1_redock.sdf").write_bytes(pose_b)
            (bundle / "cross_dock_poses" / "t1__c1.sdf").write_bytes(pose_b)

            msha = "a" * 64
            summary_path = root / "prev_summary.json"
            summary_doc = {
                "wave2_manifest_sha256": msha,
                "elapsed_seconds": 123.4,
                "native_redock": [{
                    "id": "t1",
                    "status": "ok",
                    "pose_sdf_rel": "native_redock_poses/t1_redock.sdf",
                    "pose_sdf_sha256": hashlib.sha256(pose_b).hexdigest(),
                    "receptor_pdb_rel": "receptors/t1_receptor.pdb",
                    "native_sdf_rel": "native_ligands/t1_native.sdf",
                    "preparation": {
                        "receptor_pdb_sha256": hashlib.sha256(rec_b).hexdigest(),
                        "native_ligand_sdf_sha256": hashlib.sha256(nat_b).hexdigest(),
                    },
                }],
                "bclxl_cross_docking": {
                    "t1": [
                        {
                            "compound_id": "c1",
                            "status": "ok",
                            "pose_sdf_rel": "cross_dock_poses/t1__c1.sdf",
                            "pose_sdf_sha256": hashlib.sha256(pose_b).hexdigest(),
                        },
                        {"compound_id": "c2", "status": "skipped_wall_budget"},
                    ]
                },
            }
            summary_path.write_text(json.dumps(summary_doc), encoding="utf-8")
            redock, cross, prev_elapsed = w2_dock._load_resumable_records(summary_path, bundle, msha)
            self.assertIn("t1", redock)
            self.assertIn(("t1", "c1"), cross)
            self.assertNotIn(("t1", "c2"), cross)
            self.assertAlmostEqual(prev_elapsed, 123.4)

            # Direct mid-Stage-A checkpoint preservation & unvisited count check
            fake_manifest = {
                "study_id": "test",
                "epistemic_boundaries": {},
                "native_redock_targets": [{"id": "t1"}, {"id": "t2"}],
                "bclxl_cross_docking_panel": {
                    "receptor_target_ids": ["t1"],
                    "compounds": [{"compound_id": "c1"}, {"compound_id": "c2"}],
                },
            }
            self.assertEqual(
                w2_dock._count_unvisited_prior_docking(fake_manifest, [redock["t1"]], {}, redock, cross),
                1,
            )
            ckpt = w2_dock._build_checkpoint_doc(
                manifest=fake_manifest,
                manifest_sha=msha,
                docking_params={},
                runtime_observed={},
                native_redock_results=[redock["t1"]],
                cross_docking={},
                prev_redock=redock,
                prev_cross=cross,
                elapsed_seconds=150.0,
            )
            self.assertEqual([r["compound_id"] for r in ckpt["bclxl_cross_docking"]["t1"]], ["c1"])

            # Non-canonical receptor_pdb_rel must be rejected
            bad_doc = json.loads(json.dumps(summary_doc))
            bad_doc["native_redock"][0]["receptor_pdb_rel"] = "native_ligands/t1_native.sdf"
            bad_doc["native_redock"][0]["preparation"]["receptor_pdb_sha256"] = hashlib.sha256(nat_b).hexdigest()
            bad_sp = root / "bad_canon.json"
            bad_sp.write_text(json.dumps(bad_doc), encoding="utf-8")
            r_bad, _, _ = w2_dock._load_resumable_records(bad_sp, bundle, msha)
            self.assertNotIn("t1", r_bad)

            # Symlinked pose file must be rejected by _resolve_strict_no_symlink
            real_outside = root / "outside_pose.sdf"
            real_outside.write_bytes(pose_b)
            (bundle / "cross_dock_poses" / "t1__c1.sdf").unlink()
            if _try_symlink(bundle / "cross_dock_poses" / "t1__c1.sdf", real_outside):
                _, cross_sym, _ = w2_dock._load_resumable_records(summary_path, bundle, msha)
                self.assertNotIn(("t1", "c1"), cross_sym)

            # Wrong manifest SHA -> fail closed
            with self.assertRaises(ValueError):
                w2_dock._load_resumable_records(summary_path, bundle, "b" * 64)

    def test_md_resume_verifies_sha_params_diff_message_and_checkpoint_merge(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        eff_2ns = w2_md._normalize_effective_md_params(manifest, production_ns=2.0, timestep_fs=4.0, hydrogen_mass_amu=3.0)
        eff_5ns = w2_md._normalize_effective_md_params(manifest)
        self.assertEqual(eff_5ns["hydrogen_mass_amu"], 1.5)
        self.assertTrue(eff_2ns["caveat"].startswith("2 ns explicit-solvent MD"))
        for bad_kwargs in (
            {"production_ns": 0.0},
            {"production_ns": float("nan")},
            {"timestep_fs": 0.0},
            {"timestep_fs": 5.0},
            {"hydrogen_mass_amu": 0.5},
            {"hydrogen_mass_amu": 4.5},
        ):
            with self.assertRaises(ValueError):
                w2_md._normalize_effective_md_params(manifest, **bad_kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "bundle"
            (bundle / "timeseries").mkdir(parents=True)
            csv_b = b"time_ns,val\n0.1,1.0\n"
            csv_sha = hashlib.sha256(csv_b).hexdigest()
            (bundle / "timeseries" / "4qnq_navitoclax_timeseries.csv").write_bytes(csv_b)

            msha, dsha = "a" * 64, "b" * 64
            sp = root / "md_summary.json"
            sp.write_text(
                json.dumps({
                    "wave2_manifest_sha256": msha,
                    "docking_summary_sha256": dsha,
                    "elapsed_seconds": 400.0,
                    "md_params": eff_2ns,
                    "trajectories": [{
                        "id": "4qnq_navitoclax",
                        "status": "ok",
                        "timeseries_csv_rel": "timeseries/4qnq_navitoclax_timeseries.csv",
                        "timeseries_csv_sha256": csv_sha,
                    }],
                }),
                encoding="utf-8",
            )
            reusable, prev_el = w2_md._load_resumable_md_records(sp, bundle, msha, dsha, expected_md_params=eff_2ns)
            self.assertIn("4qnq_navitoclax", reusable)
            self.assertAlmostEqual(prev_el, 400.0)

            # Different md_params must fail closed and list the exact differing parameter names
            with self.assertRaises(ValueError) as ctx:
                w2_md._load_resumable_md_records(sp, bundle, msha, dsha, expected_md_params=eff_5ns)
            self.assertIn("production_ns", str(ctx.exception))
            self.assertIn("hydrogen_mass_amu", str(ctx.exception))

            with self.assertRaises(ValueError):
                w2_md._load_resumable_md_records(sp, bundle, msha, "c" * 64, expected_md_params=eff_2ns)

            ckpt = w2_md._build_md_checkpoint_doc(
                manifest=manifest,
                manifest_sha=msha,
                docking_sha=dsha,
                md_params=eff_2ns,
                runtime_observed={},
                results=[],
                prev_md=reusable,
                elapsed_seconds=410.0,
            )
            self.assertEqual([t["id"] for t in ckpt["trajectories"]], ["4qnq_navitoclax"])
            self.assertIn("2 ns", ckpt["epistemic_boundaries"]["executed_md_note"])

            (bundle / "timeseries" / "4qnq_navitoclax_timeseries.csv").write_bytes(b"TAMPERED\n")
            reusable2, _ = w2_md._load_resumable_md_records(sp, bundle, msha, dsha, expected_md_params=eff_2ns)
            self.assertNotIn("4qnq_navitoclax", reusable2)

    def test_run_gnina_dock_atomic_sdf_suffix_scores_and_cleanup_mocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_sdf = root / "poses" / "t1_redock.sdf"

            # 1. Non-zero return code verifies .sdf suffix on hidden temp file and leaves no files behind
            seen_out_paths: list[Path] = []

            def _fail_run(cmd, **kwargs):
                tmp_path = Path(cmd[cmd.index("--out") + 1])
                seen_out_paths.append(tmp_path)
                tmp_path.write_text("PARTIAL_GARBAGE\n", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="cuda error")

            with mock.patch.object(subprocess, "run", side_effect=_fail_run):
                res = w2_dock._run_gnina_dock(
                    Path("/bin/gnina"), root / "r.pdb", root / "n.sdf", root / "l.sdf", out_sdf, {}
                )
            self.assertEqual(res["status"], "error")
            self.assertEqual(seen_out_paths[-1].suffix, ".sdf")
            self.assertTrue(seen_out_paths[-1].name.startswith("."))
            self.assertEqual(list(out_sdf.parent.iterdir()), [])

            # 2. TimeoutExpired cleans up partial hidden .tmp.sdf
            def _timeout_run(cmd, **kwargs):
                tmp_path = Path(cmd[cmd.index("--out") + 1])
                tmp_path.write_text("PARTIAL_TIMEOUT\n", encoding="utf-8")
                raise subprocess.TimeoutExpired(cmd, timeout=5)

            with mock.patch.object(subprocess, "run", side_effect=_timeout_run):
                res_to = w2_dock._run_gnina_dock(
                    Path("/bin/gnina"), root / "r.pdb", root / "n.sdf", root / "l.sdf", out_sdf, {}
                )
            self.assertEqual(res_to["status"], "timeout")
            self.assertEqual(list(out_sdf.parent.iterdir()), [])

            # 3. rc=0 with scoreless/empty parsed modes -> status error and temp cleaned
            def _ok_run(cmd, **kwargs):
                tmp_path = Path(cmd[cmd.index("--out") + 1])
                tmp_path.write_text("VALID_SDF_CONTENT\n", encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            with mock.patch.object(subprocess, "run", side_effect=_ok_run), mock.patch.object(
                w2_dock, "_parse_gnina_sdf_scores", return_value=[{"mode_index": 0}]
            ):
                res_empty = w2_dock._run_gnina_dock(
                    Path("/bin/gnina"), root / "r.pdb", root / "n.sdf", root / "l.sdf", out_sdf, {}
                )
            self.assertEqual(res_empty["status"], "error")
            self.assertEqual(list(out_sdf.parent.iterdir()), [])

            # 4. Success path exercises real _summarize_gnina_sdf with 3 distinct winner modes
            three_modes = [
                {"mode_index": 0, "vina_affinity_kcal_mol": -11.2, "cnn_score": 0.65, "cnn_affinity": 7.8},
                {"mode_index": 1, "vina_affinity_kcal_mol": -10.1, "cnn_score": 0.93, "cnn_affinity": 8.4},
                {"mode_index": 2, "vina_affinity_kcal_mol": -9.8, "cnn_score": 0.80, "cnn_affinity": 9.1},
            ]
            with mock.patch.object(subprocess, "run", side_effect=_ok_run), mock.patch.object(
                w2_dock, "_parse_gnina_sdf_scores", return_value=three_modes
            ):
                res_ok = w2_dock._run_gnina_dock(
                    Path("/bin/gnina"), root / "r.pdb", root / "n.sdf", root / "l.sdf", out_sdf, {}
                )
            self.assertEqual(res_ok["status"], "ok")
            self.assertTrue(out_sdf.is_file())
            self.assertEqual(res_ok["pose_sdf"], out_sdf.name)
            self.assertEqual(res_ok["pose_sdf_sha256"], w2_dock.sha256_file(out_sdf))
            self.assertEqual(res_ok["vina_best_mode_index"], 0)
            self.assertEqual(res_ok["top_pose_index"], 1)
            self.assertAlmostEqual(res_ok["vina_affinity_kcal_mol"], -11.2)
            self.assertAlmostEqual(res_ok["cnn_score"], 0.93)
            self.assertAlmostEqual(res_ok["cnn_affinity"], 9.1)
            self.assertAlmostEqual(res_ok["top_cnn_pose_vina_kcal_mol"], -10.1)
            self.assertAlmostEqual(res_ok["top_cnn_pose_cnn_affinity"], 8.4)
            self.assertEqual(list(out_sdf.parent.glob(".*")), [])

            # 5. Mismatched expected_smiles returns None from _summarize_gnina_sdf
            with mock.patch.object(w2_dock, "_sdf_matches_expected_smiles", return_value=False):
                self.assertIsNone(w2_dock._summarize_gnina_sdf(out_sdf, expected_smiles="CCO"))

    def test_runner_main_orchestration_fail_fast_wall_budget_and_telemetry(self) -> None:
        base_manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))

        # 1. _select_openmm_platform CUDA-present + fail-closed CUDA vs --allow-cpu-fallback + _step_with_deadline
        class _FakePlatformWithCuda:
            @staticmethod
            def getPlatformByName(name: str):
                return types.SimpleNamespace(getName=lambda: name)

        plat_cuda, props_cuda = w2_md._select_openmm_platform(_FakePlatformWithCuda, allow_cpu_fallback=False, cid="t1")
        self.assertEqual(plat_cuda.getName(), "CUDA")
        self.assertEqual(props_cuda, {"Precision": "mixed"})

        class _FakePlatformNoCuda:
            @staticmethod
            def getPlatformByName(name: str):
                if name == "CUDA":
                    raise RuntimeError("No CUDA device")
                return types.SimpleNamespace(getName=lambda: "CPU")

        with self.assertRaises(RuntimeError):
            w2_md._select_openmm_platform(_FakePlatformNoCuda, allow_cpu_fallback=False, cid="t1")
        plat_cpu, props_cpu = w2_md._select_openmm_platform(_FakePlatformNoCuda, allow_cpu_fallback=True, cid="t1")
        self.assertEqual(plat_cpu.getName(), "CPU")
        self.assertEqual(props_cpu, {})

        step_calls: list[int] = []
        fake_sim = types.SimpleNamespace(step=lambda n: step_calls.append(n))
        w2_md._step_with_deadline(fake_sim, 250, 100, lambda _s: None, "nvt")
        self.assertEqual(step_calls, [100, 100, 50])
        with self.assertRaises(w2_md._WallBudgetExceeded):
            w2_md._step_with_deadline(fake_sim, 250, 100, lambda s: (_ for _ in ()).throw(w2_md._WallBudgetExceeded(s)), "npt")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Minimal 1-target manifest with matching synthetic pdb_refs.tar.gz
            mini = json.loads(json.dumps(base_manifest))
            t0 = mini["native_redock_targets"][0]
            cif_bytes = b"data_mini\n"
            t0["reference_sha256"] = hashlib.sha256(cif_bytes).hexdigest()
            mini["native_redock_targets"] = [t0]
            mini["bclxl_cross_docking_panel"]["receptor_target_ids"] = [t0["id"]]
            mini["bclxl_cross_docking_panel"]["compounds"] = mini["bclxl_cross_docking_panel"]["compounds"][:2]
            mini["md_rescore_panel"] = [mini["md_rescore_panel"][0], mini["md_rescore_panel"][1]]

            mpath = root / "mini_manifest.json"
            mpath.write_text(json.dumps(mini), encoding="utf-8")
            msha = w2_dock.sha256_file(mpath)

            bad_tar = root / "bad_refs.tar.gz"
            _make_tar_with_entries(bad_tar, [(t0["reference_cif"], b"WRONG", tarfile.REGTYPE, None)])
            good_tar = root / "good_refs.tar.gz"
            _make_tar_with_entries(good_tar, [(t0["reference_cif"], cif_bytes, tarfile.REGTYPE, None)])

            # 2. w2_dock.main fails BEFORE _ensure_python_deps on bad pdb_refs.tar.gz and rejects --max-wall-seconds 0
            with mock.patch.object(w2_dock, "_ensure_python_deps") as mock_deps:
                with self.assertRaises(ValueError):
                    w2_dock.main(["--manifest", str(mpath), "--pdb-refs-tar", str(bad_tar), "--work-dir", str(root / "w0")])
                mock_deps.assert_not_called()
                with self.assertRaises(ValueError):
                    w2_dock.main(["--manifest", str(mpath), "--pdb-refs-tar", str(good_tar), "--max-wall-seconds", "0"])
                mock_deps.assert_not_called()

            # 3. w2_dock.main wall-budget hit during Stage A preserves unvisited prev_cross + prev_elapsed & emits telemetry
            w1 = root / "dock_work"
            bdir = w1 / "bundle"
            (bdir / "cross_dock_poses").mkdir(parents=True)
            c0_id = mini["bclxl_cross_docking_panel"]["compounds"][0]["compound_id"]
            cpose_b = b"CPOSE\n"
            (bdir / "cross_dock_poses" / f"{t0['id']}__{c0_id}.sdf").write_bytes(cpose_b)
            prev_sum = root / "dock_sum.json"
            prev_sum.write_text(
                json.dumps({
                    "wave2_manifest_sha256": msha,
                    "elapsed_seconds": 1200.0,
                    "native_redock": [],
                    "bclxl_cross_docking": {
                        t0["id"]: [{
                            "compound_id": c0_id,
                            "role": "active_control",
                            "status": "ok",
                            "pose_sdf_rel": f"cross_dock_poses/{t0['id']}__{c0_id}.sdf",
                            "pose_sdf_sha256": hashlib.sha256(cpose_b).hexdigest(),
                        }]
                    },
                }),
                encoding="utf-8",
            )
            fake_bin = root / "fake_gnina"
            fake_bin.write_text("#!/bin/sh\n", encoding="utf-8")
            # Monotonic jumps immediately past max_wall=10 after startup
            ticks = iter([0.0, 0.1, 20.0, 20.1, 20.2, 20.3, 20.4, 20.5, 20.6, 20.7, 20.8])
            buf = io.StringIO()
            with mock.patch.object(w2_dock, "_ensure_python_deps", return_value={"python_version": "3.13", "rdkit_version": "2026", "biopython_version": "1.89"}), \
                 mock.patch.object(w2_dock, "_ensure_gnina_binary", return_value=(fake_bin, "0" * 64)), \
                 mock.patch.object(w2_dock, "_build_gnina_env", return_value={}), \
                 mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout="gnina v1.3.3", stderr="")), \
                 mock.patch.object(w2_dock.time, "monotonic", side_effect=lambda: next(ticks, 25.0)), \
                 redirect_stdout(buf):
                rc = w2_dock.main([
                    "--manifest", str(mpath),
                    "--pdb-refs-tar", str(good_tar),
                    "--work-dir", str(w1),
                    "--summary-out", str(prev_sum),
                    "--bundle-out", str(root / "out_sub" / "dock.tar.gz"),
                    "--resume",
                    "--max-wall-seconds", "10",
                ])
            self.assertEqual(rc, 0)
            out_doc = json.loads(prev_sum.read_text(encoding="utf-8"))
            self.assertEqual(out_doc["native_redock"][0]["status"], "skipped_wall_budget")
            self.assertEqual(out_doc["bclxl_cross_docking"][t0["id"]][0]["status"], "ok")
            self.assertEqual(out_doc["bclxl_cross_docking"][t0["id"]][1]["status"], "skipped_wall_budget")
            self.assertTrue(out_doc["runtime_observed"]["resumed_from_previous_run"])
            self.assertEqual(out_doc["runtime_observed"]["reused_record_count"], 1)
            self.assertGreaterEqual(out_doc["elapsed_seconds"], 1200.0)
            probe = w2_scorecard.cd.parse_runtime_probe(buf.getvalue(), marker="__COLAB_RUNTIME_OBSERVED__=")
            self.assertIsNotNone(probe)
            self.assertEqual(probe["reused_record_count"], 1)

            # 4. w2_md.main: fail-fast before _ensure_openmm_deps on summary tamper; renamed summary fallback;
            #    _WallBudgetExceeded -> "skipped_wall_budget" vs Exception -> "error" + telemetry probe
            rec_b, pose_b = b"ATOM      1  CA  ALA A   1       0.000   0.000   0.000\nEND\n", b"POSE\n$$$$\n"
            rec_sha, pose_sha = hashlib.sha256(rec_b).hexdigest(), hashlib.sha256(pose_b).hexdigest()
            dock_sum_for_md = {
                "wave2_manifest_sha256": msha,
                "native_redock": [{
                    "id": t0["id"],
                    "status": "ok",
                    "preparation": {"receptor_pdb_sha256": rec_sha},
                    "receptor_pdb_rel": f"receptors/{t0['id']}_receptor.pdb",
                    "pose_sdf_rel": f"native_redock_poses/{t0['id']}_redock.sdf",
                    "pose_sdf_sha256": pose_sha,
                    "top_pose_index": 0,
                }],
                "bclxl_cross_docking": {
                    t0["id"]: [{
                        "compound_id": mini["md_rescore_panel"][1]["compound_id"],
                        "status": "ok",
                        "receptor_pdb_rel": f"receptors/{t0['id']}_receptor.pdb",
                        "pose_sdf_rel": f"cross_dock_poses/{t0['id']}__{mini['md_rescore_panel'][1]['compound_id']}.sdf",
                        "pose_sdf_sha256": pose_sha,
                        "top_pose_index": 0,
                    }]
                },
            }
            dock_sum_bytes = (json.dumps(dock_sum_for_md) + "\n").encode("utf-8")
            dock_bundle_for_md = root / "dock_for_md.tar.gz"
            _make_tar_with_entries(dock_bundle_for_md, [
                ("wave2_docking_summary.json", dock_sum_bytes, tarfile.REGTYPE, None),
                (f"receptors/{t0['id']}_receptor.pdb", rec_b, tarfile.REGTYPE, None),
                (f"native_redock_poses/{t0['id']}_redock.sdf", pose_b, tarfile.REGTYPE, None),
                (f"cross_dock_poses/{t0['id']}__{mini['md_rescore_panel'][1]['compound_id']}.sdf", pose_b, tarfile.REGTYPE, None),
            ])
            tampered_dock_sum = root / "tampered_dock.json"
            tampered_dock_sum.write_bytes(dock_sum_bytes + b" ")
            with mock.patch.object(w2_md, "_ensure_openmm_deps") as mock_omm_deps:
                with self.assertRaises(ValueError):
                    w2_md.main([
                        "--manifest", str(mpath),
                        "--docking-summary", str(tampered_dock_sum),
                        "--docking-bundle", str(dock_bundle_for_md),
                        "--work-dir", str(root / "md_w0"),
                    ])
                mock_omm_deps.assert_not_called()

            # Renamed local copy matches internal wave2_docking_summary.json cleanly
            renamed_dock_sum = root / "renamed_dock_copy.json"
            renamed_dock_sum.write_bytes(dock_sum_bytes)
            md_sum_out = root / "md_out_sum.json"
            md_buf = io.StringIO()
            with mock.patch.object(w2_md, "_ensure_openmm_deps", return_value={"openmm_version": "8.6.1"}), \
                 mock.patch.object(w2_md, "_run_single_md", side_effect=[w2_md._WallBudgetExceeded("hit cap"), RuntimeError("boom")]), \
                 redirect_stdout(md_buf):
                rc_md = w2_md.main([
                    "--manifest", str(mpath),
                    "--docking-summary", str(renamed_dock_sum),
                    "--docking-bundle", str(dock_bundle_for_md),
                    "--work-dir", str(root / "md_w1"),
                    "--summary-out", str(md_sum_out),
                    "--bundle-out", str(root / "md_sub" / "md.tar.gz"),
                    "--production-ns", "2.0",
                ])
            self.assertEqual(rc_md, 0)
            md_doc = json.loads(md_sum_out.read_text(encoding="utf-8"))
            self.assertEqual([t["status"] for t in md_doc["trajectories"]], ["skipped_wall_budget", "error"])
            md_probe = w2_scorecard.cd.parse_runtime_probe(md_buf.getvalue(), marker="__COLAB_RUNTIME_OBSERVED__=")
            self.assertIsNotNone(md_probe)
            self.assertEqual(md_probe["openmm_version"], "8.6.1")

            # 5. w2_md.main --resume reuses 1st verified trajectory, skips 2nd on pre-loop deadline, accumulates prev_elapsed
            md_w2 = root / "md_w2"
            (md_w2 / "bundle" / "timeseries").mkdir(parents=True)
            t0_md_id = mini["md_rescore_panel"][0]["id"]
            csv_b = b"time_ns,val\n0.1,1.0\n"
            (md_w2 / "bundle" / "timeseries" / f"{t0_md_id}_timeseries.csv").write_bytes(csv_b)
            eff_2ns = w2_md._normalize_effective_md_params(mini, production_ns=2.0)
            md_resume_sum = root / "md_resume_sum.json"
            md_resume_sum.write_text(
                json.dumps({
                    "wave2_manifest_sha256": msha,
                    "docking_summary_sha256": hashlib.sha256(dock_sum_bytes).hexdigest(),
                    "elapsed_seconds": 600.0,
                    "md_params": eff_2ns,
                    "trajectories": [{
                        "id": t0_md_id,
                        "receptor_target_id": mini["md_rescore_panel"][0]["receptor_target_id"],
                        "compound_id": mini["md_rescore_panel"][0]["compound_id"],
                        "pose_source": mini["md_rescore_panel"][0]["pose_source"],
                        "role": mini["md_rescore_panel"][0]["role"],
                        "receptor_pdb_sha256": rec_sha,
                        "pose_sdf_sha256": pose_sha,
                        "status": "ok",
                        "timeseries_csv_rel": f"timeseries/{t0_md_id}_timeseries.csv",
                        "timeseries_csv_sha256": hashlib.sha256(csv_b).hexdigest(),
                    }],
                }),
                encoding="utf-8",
            )
            md_ticks = iter([0.0, 20.0, 20.1, 20.2, 20.3])
            with mock.patch.object(w2_md, "_ensure_openmm_deps", return_value={"openmm_version": "8.6.1"}), \
                 mock.patch.object(w2_md, "_run_single_md") as mock_single_md, \
                 mock.patch.object(w2_md.time, "monotonic", side_effect=lambda: next(md_ticks, 25.0)):
                rc_md_res = w2_md.main([
                    "--manifest", str(mpath),
                    "--docking-summary", str(renamed_dock_sum),
                    "--docking-bundle", str(dock_bundle_for_md),
                    "--work-dir", str(md_w2),
                    "--summary-out", str(md_resume_sum),
                    "--bundle-out", str(root / "md_sub2" / "md_res.tar.gz"),
                    "--production-ns", "2.0",
                    "--resume",
                    "--max-wall-seconds", "10",
                ])
            self.assertEqual(rc_md_res, 0)
            mock_single_md.assert_not_called()
            res_md_doc = json.loads(md_resume_sum.read_text(encoding="utf-8"))
            self.assertEqual([t["status"] for t in res_md_doc["trajectories"]], ["ok", "skipped_wall_budget"])
            self.assertEqual(res_md_doc["runtime_observed"]["reused_trajectory_count"], 1)
            self.assertGreaterEqual(res_md_doc["elapsed_seconds"], 600.0)

            # 6. w2_dock.main happy path (Stage A -> Stage B) writes valid bundle verified by _load_verified_summary_pair
            dock_happy_dir = root / "dock_happy_out"
            dock_happy_sum = dock_happy_dir / "wave2_docking_summary.json"
            dock_happy_tar = dock_happy_dir / "wave2_docking_results.tar.gz"

            def _fake_prep(_cif, _ch, _ccd, _smi, rec_pdb, nat_sdf):
                rec_pdb.write_bytes(rec_b)
                nat_sdf.write_bytes(pose_b)
                return {
                    "receptor_pdb": rec_pdb.name,
                    "receptor_pdb_sha256": rec_sha,
                    "native_ligand_sdf": nat_sdf.name,
                    "native_ligand_sdf_sha256": pose_sha,
                    "native_ligand_heavy_atoms": 10,
                    "bond_order_assigned_from_smiles": True,
                }

            def _fake_3d(_smi, cid, out_sdf, seed=42):
                out_sdf.write_bytes(pose_b)
                return {"input_sdf": out_sdf.name, "input_sdf_sha256": pose_sha, "descriptors": {"mol_weight": 500.0}}

            def _fake_dock(_bin, _rec, _nat, _lig, out_sdf, _params, **kwargs):
                out_sdf.write_bytes(pose_b)
                return {
                    "status": "ok",
                    "elapsed_seconds": 1.0,
                    "pose_sdf": out_sdf.name,
                    "pose_sdf_sha256": pose_sha,
                    "num_modes_returned": 2,
                    "top_pose_index": 0,
                    "vina_best_mode_index": 1,
                    "vina_affinity_kcal_mol": -10.5,
                    "cnn_score": 0.9,
                    "cnn_affinity": 8.5,
                    "modes": [{"mode_index": 0}, {"mode_index": 1}],
                }

            with mock.patch.object(w2_dock, "_ensure_python_deps", return_value={"python_version": "3.13", "rdkit_version": "2026", "biopython_version": "1.89"}), \
                 mock.patch.object(w2_dock, "_ensure_gnina_binary", return_value=(fake_bin, "0" * 64)), \
                 mock.patch.object(w2_dock, "_build_gnina_env", return_value={}), \
                 mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout="gnina v1.3.3", stderr="")), \
                 mock.patch.object(w2_dock, "_prepare_receptor_and_native_ligand", side_effect=_fake_prep), \
                 mock.patch.object(w2_dock, "_smiles_to_3d_sdf", side_effect=_fake_3d), \
                 mock.patch.object(w2_dock, "_run_gnina_dock", side_effect=_fake_dock), \
                 mock.patch.object(w2_dock, "_compute_pose_rmsd", side_effect=[(1.4, "computed"), (1.8, "computed"), (1.4, "computed"), (1.2, "computed")]):
                rc_happy = w2_dock.main([
                    "--manifest", str(mpath),
                    "--pdb-refs-tar", str(good_tar),
                    "--work-dir", str(root / "dock_w_happy"),
                    "--summary-out", str(dock_happy_sum),
                    "--bundle-out", str(dock_happy_tar),
                ])
            self.assertEqual(rc_happy, 0)
            loaded_sum, _, loaded_members, _ = w2_scorecard._load_verified_summary_pair(
                dock_happy_dir, "wave2_docking_summary.json", "wave2_docking_results.tar.gz"
            )
            self.assertEqual(loaded_sum["native_redock"][0]["rmsd_best_of_modes_angstrom"], 1.2)
            self.assertTrue(loaded_sum["native_redock"][0]["within_2a_top_cnn"])
            self.assertEqual(len(loaded_sum["bclxl_cross_docking"][t0["id"]]), 2)
            self.assertIn("manifest.json", loaded_members)

    def test_aligned_ligand_rmsd_and_contacts_kabsch_exact(self) -> None:
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy not installed in this test environment")

        rec_ref = np.array([[0.0, 0.0, 0.0], [3.8, 0.0, 0.0], [3.8, 3.8, 0.0], [0.0, 3.8, 2.0]])
        lig_ref = np.array([[1.5, 1.5, 1.0], [2.5, 1.5, 1.0]])
        pocket_ref = np.array([[1.5, 1.5, 4.0], [2.5, 1.5, 4.0]])

        rot = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        shift = np.array([10.0, -5.0, 3.0])
        rec_cur = rec_ref @ rot.T + shift
        lig_cur = lig_ref @ rot.T + shift
        pocket_cur = pocket_ref @ rot.T + shift

        rec_rmsd, lig_rmsd, ret = w2_md._aligned_ligand_rmsd_and_contacts(
            rec_ref, rec_cur, lig_ref, lig_cur, pocket_ref, pocket_cur, cutoff_angstrom=4.5
        )
        self.assertAlmostEqual(rec_rmsd, 0.0, places=6)
        self.assertAlmostEqual(lig_rmsd, 0.0, places=6)
        self.assertAlmostEqual(ret, 1.0, places=6)

        lig_moved = (lig_ref + np.array([0.0, 0.0, -2.0])) @ rot.T + shift
        rec_rmsd2, lig_rmsd2, ret2 = w2_md._aligned_ligand_rmsd_and_contacts(
            rec_ref, rec_cur, lig_ref, lig_moved, pocket_ref, pocket_cur, cutoff_angstrom=4.5
        )
        self.assertAlmostEqual(rec_rmsd2, 0.0, places=6)
        self.assertAlmostEqual(lig_rmsd2, 2.0, places=6)
        self.assertEqual(ret2, 0.0)

    def test_ligand_system_to_openmm_xml_serialization(self) -> None:
        class _Qty:
            def __init__(self, val: float):
                self._val = val

            def value_in_unit(self, _u) -> float:
                return self._val

        class _UnitMod:
            dalton = 1.0
            elementary_charge = 1.0
            nanometer = 1.0
            kilojoule_per_mole = 1.0
            radian = 1.0

        class _NBForce:
            def getParticleParameters(self, i: int):
                return (_Qty(-0.1 if i == 0 else 0.1), _Qty(0.3), _Qty(0.2))

        class _BondForce:
            def getNumBonds(self):
                return 1

            def getBondParameters(self, _idx):
                return (0, 1, _Qty(0.15), _Qty(200000.0))

        class _AngleForce:
            def getNumAngles(self):
                return 1

            def getAngleParameters(self, _idx):
                return (0, 1, 2, _Qty(1.9), _Qty(400.0))

        class _TorsForce:
            # 2 periodicities for proper (0,1,2,3) + all 3 SMIRNOFF trefoil permutations of improper centered on atom 1
            _rows = (
                (0, 1, 2, 3, 1, 0.0, 4.0),
                (0, 1, 2, 3, 2, 3.14159, 10.0),
                (1, 0, 2, 3, 2, 3.14159, 5.0),
                (1, 2, 3, 0, 2, 3.14159, 5.0),
                (1, 3, 0, 2, 2, 3.14159, 5.0),
            )

            def getNumTorsions(self):
                return len(self._rows)

            def getTorsionParameters(self, idx):
                i, j, k, l_idx, per, ph, kv = self._rows[idx]
                return (i, j, k, l_idx, per, _Qty(ph), _Qty(kv))

        fake_openmm = types.ModuleType("openmm")
        fake_openmm.unit = _UnitMod
        fake_openmm.NonbondedForce = _NBForce
        fake_openmm.HarmonicBondForce = _BondForce
        fake_openmm.HarmonicAngleForce = _AngleForce
        fake_openmm.PeriodicTorsionForce = _TorsForce

        off_mol = types.SimpleNamespace(
            atoms=[types.SimpleNamespace(symbol=s) for s in ("C", "C", "O", "H")],
            bonds=[
                types.SimpleNamespace(atom1_index=0, atom2_index=1),
                types.SimpleNamespace(atom1_index=1, atom2_index=2),
                types.SimpleNamespace(atom1_index=2, atom2_index=3),
            ],
        )

        class _Sys:
            _constraints = ((1, 0, 0.15), (2, 3, 0.097))  # (1,0) reverses explicit bond (0,1)

            def getForces(self):
                return [_NBForce(), _BondForce(), _AngleForce(), _TorsForce()]

            def getParticleMass(self, i: int):
                return _Qty(1.008 if i == 3 else 12.011)

            def getNumConstraints(self):
                return len(self._constraints)

            def getConstraintParameters(self, idx):
                i, j, d = self._constraints[idx]
                return (i, j, _Qty(d))

        with mock.patch.dict(sys.modules, {"openmm": fake_openmm}):
            xml_str = w2_md._ligand_system_to_openmm_xml(off_mol, _Sys(), resname="LIG")

        root = ET.fromstring(xml_str)
        ptors = root.find("PeriodicTorsionForce")
        self.assertIsNotNone(ptors)
        self.assertEqual(ptors.attrib["ordering"], "smirnoff")
        propers = ptors.findall("Proper")
        self.assertEqual(len(propers), 1)
        self.assertEqual(propers[0].attrib["periodicity1"], "1")
        self.assertEqual(propers[0].attrib["k1"], "4.0000000000")
        self.assertEqual(propers[0].attrib["phase1"], "0.0000000000")
        self.assertEqual(propers[0].attrib["periodicity2"], "2")
        self.assertEqual(propers[0].attrib["k2"], "10.0000000000")
        self.assertEqual(propers[0].attrib["phase2"], "3.1415900000")
        self.assertNotIn("periodicity3", propers[0].attrib)
        # 3 trefoil permutations must collapse to 1 <Improper> with ONLY periodicity1 (not 3 duplicated terms)
        impropers = ptors.findall("Improper")
        self.assertEqual(len(impropers), 1)
        self.assertEqual(impropers[0].attrib["type1"], "LIG_1")
        self.assertEqual(impropers[0].attrib["periodicity1"], "2")
        self.assertEqual(impropers[0].attrib["phase1"], "3.1415900000")
        self.assertEqual(impropers[0].attrib["k1"], "5.0000000000")
        self.assertNotIn("periodicity2", impropers[0].attrib)
        nb = root.find("NonbondedForce")
        self.assertEqual(nb.attrib["coulomb14scale"], "0.8333333333333334")
        self.assertEqual(nb.attrib["lj14scale"], "0.5")
        # Reversed constraint (1,0) deduplicated against bond (0,1) preserving original k=200000; only (2,3) added
        bonds = root.find("HarmonicBondForce").findall("Bond")
        self.assertEqual(len(bonds), 2)
        self.assertEqual((bonds[0].attrib["type1"], bonds[0].attrib["type2"], bonds[0].attrib["k"]), ("LIG_0", "LIG_1", "200000.0000000000"))
        self.assertEqual((bonds[1].attrib["type1"], bonds[1].attrib["type2"], bonds[1].attrib["k"]), ("LIG_2", "LIG_3", "300000.0"))

    def test_committed_wave2_scorecard_invariants_and_readme_sync(self) -> None:
        manifest = json.loads((STUDY_DIR / "wave2_manifest.json").read_text(encoding="utf-8"))
        scorecard = json.loads((STUDY_DIR / "wave2_scorecard.json").read_text(encoding="utf-8"))
        readme = (STUDY_DIR / "README.md").read_text(encoding="utf-8")

        for doc in (manifest, scorecard):
            eb = doc["epistemic_boundaries"]
            self.assertEqual(eb["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
            self.assertFalse(eb["confirmatory_claim_allowed"])
            self.assertFalse(eb["clinical_or_cosmetic_intervention_authorized"])
            self.assertEqual(eb["scientific_review"], "not_established_by_this_tool")

        self.assertIn("2 ns", scorecard["epistemic_boundaries"]["executed_md_note"])
        self.assertEqual(scorecard["wave2_manifest_sha256"], w2_scorecard.cd.sha256_file(STUDY_DIR / "wave2_manifest.json"))
        self.assertEqual(scorecard["native_redock_summary"]["n_targets"], 5)
        self.assertEqual(scorecard["native_redock_summary"]["n_within_2a_top_cnn"], 2)
        self.assertEqual(scorecard["native_redock_summary"]["n_within_2a_top_vina"], 1)
        self.assertEqual(scorecard["bundle_verification"]["docking_files_verified"], 40)
        self.assertEqual(scorecard["bundle_verification"]["md_files_verified"], 7)
        self.assertIn("relative_to", scorecard["benchmark_reports_location"])

        for rec_tid in ("4qnq_bclxl_navitoclax", "2yxj_bclxl_abt737"):
            rec_bench = scorecard["bclxl_cross_docking_benchmark"][rec_tid]
            for method in ("vina_affinity_kcal_mol", "gnina_cnn_score", "gnina_cnn_affinity", "mw_confounder_baseline"):
                self.assertIn(method, rec_bench)
                self.assertTrue(rec_bench[method]["ranking_metrics"]["small_control_set_warning"])
                self.assertTrue(rec_bench[method]["bedroc"]["small_control_set_warning"])

        md = scorecard["md_rescore"]
        self.assertEqual(md["status"], "completed")
        self.assertEqual(len(md["trajectories"]), 6)
        self.assertTrue(all(t["status"] == "ok" for t in md["trajectories"]))
        self.assertEqual(md["md_params"]["production_ns"], 2.0)
        self.assertTrue(md["md_params"]["caveat"].startswith("2 ns explicit-solvent MD"))

        cu = scorecard["colab_cu_audit"]
        self.assertTrue(cu["within_ceiling"])
        self.assertLessEqual(cu["net_cu_spent"], 45.0)
        self.assertTrue(cu["all_allocated_sessions_stopped_cleanly"])
        self.assertIn("sum_session_cu_deltas", cu)
        self.assertIn("direct_vm_estimated_cu", cu)

        self.assertIn("`3.522`", readme)
        self.assertIn("`11.48`", readme)
        self.assertIn("Gasteiger", readme)
        self.assertIn("`small_control_set_warning: true`", readme)
        self.assertIn("in_silico_or_synthetic_only", readme)


if __name__ == "__main__":
    unittest.main(verbosity=2)
