"""Offline pure-stdlib unit tests for Colab Wave 3 TalkFold conformational steering study."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
STUDY_DIR = REPO_ROOT / "studies" / "colab-wave3-talkfold-steering-2026-12-31"
MANIFEST_PATH = STUDY_DIR / "wave3_manifest.json"
SCORECARD_SCRIPT = STUDY_DIR / "build_wave3_scorecard.py"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import regen_talkfold as rtf  # noqa: E402


def _load_wave3_module():
    spec = importlib.util.spec_from_file_location("build_wave3_scorecard", SCORECARD_SCRIPT)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(f"cannot load {SCORECARD_SCRIPT}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _try_symlink(link_path: Path, target_path: Path, *, target_is_directory: bool = False) -> bool:
    try:
        link_path.symlink_to(target_path, target_is_directory=target_is_directory)
        return True
    except (OSError, NotImplementedError):
        return False


def _det3(m: list[list[float]]) -> float:
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _assert_orthogonal(tc: unittest.TestCase, r: list[list[float]], *, places: int = 7) -> None:
    for i in range(3):
        for j in range(3):
            dot = r[0][i] * r[0][j] + r[1][i] * r[1][j] + r[2][i] * r[2][j]
            tc.assertAlmostEqual(dot, 1.0 if i == j else 0.0, places=places)


def _write_synthetic_cif(
    path: Path,
    *,
    chain: str,
    residues: list[tuple[int, str, tuple[float, float, float], tuple[float, float, float] | None]],
) -> None:
    lines = [
        "data_syn",
        "loop_",
        "_atom_site.group_PDB",
        "_atom_site.id",
        "_atom_site.type_symbol",
        "_atom_site.label_atom_id",
        "_atom_site.label_alt_id",
        "_atom_site.label_comp_id",
        "_atom_site.label_seq_id",
        "_atom_site.auth_seq_id",
        "_atom_site.pdbx_PDB_ins_code",
        "_atom_site.label_asym_id",
        "_atom_site.Cartn_x",
        "_atom_site.Cartn_y",
        "_atom_site.Cartn_z",
        "_atom_site.occupancy",
        "_atom_site.auth_asym_id",
        "_atom_site.pdbx_PDB_model_num",
    ]
    atom_id = 1
    for seq_idx, (auth_seq, comp, ca, cb) in enumerate(residues, start=1):
        lines.append(
            f"ATOM {atom_id} C CA . {comp} {seq_idx} {auth_seq} ? {chain} "
            f"{ca[0]:.4f} {ca[1]:.4f} {ca[2]:.4f} 1.00 {chain} 1"
        )
        atom_id += 1
        if cb is not None:
            lines.append(
                f"ATOM {atom_id} C CB . {comp} {seq_idx} {auth_seq} ? {chain} "
                f"{cb[0]:.4f} {cb[1]:.4f} {cb[2]:.4f} 1.00 {chain} 1"
            )
            atom_id += 1
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _build_synthetic_target_coords(
    seq_len: int,
    *,
    pair_overrides: dict[tuple[int, int], float],
    local_tokens: set[int],
    local_z_shift: float = 0.0,
    core_z_shift_tokens: set[int] | None = None,
    core_z_shift: float = 0.0,
) -> list[tuple[int, str, tuple[float, float, float], tuple[float, float, float]]]:
    """Generate deterministic non-collinear 3D backbone + C-beta coordinates with exact pair distances."""
    coords: dict[int, tuple[tuple[float, float, float], tuple[float, float, float]]] = {}
    core_shift_set = core_z_shift_tokens or set()
    for tok in range(seq_len):
        angle = tok * 0.45
        dz = (local_z_shift if tok in local_tokens else 0.0) + (core_z_shift if tok in core_shift_set else 0.0)
        ca = (
            15.0 * math.cos(angle) + 0.2 * tok,
            15.0 * math.sin(angle),
            3.0 * math.sin(0.2 * tok) + dz,
        )
        cb = (ca[0] + 1.0, ca[1] + 0.5, ca[2] + 0.5)
        coords[tok] = (ca, cb)

    # Place steered-pair graph components (all trees) at exact pairwise distances without vertex collisions
    adj: dict[int, list[tuple[int, float]]] = {}
    for (ti, tj), dist in pair_overrides.items():
        adj.setdefault(ti, []).append((tj, dist))
        adj.setdefault(tj, []).append((ti, dist))

    placed: dict[int, tuple[float, float, float]] = {}
    comp_idx = 0
    for root in sorted(adj.keys()):
        if root in placed:
            continue
        root_pos = (0.0, 60.0 + comp_idx * 40.0, local_z_shift)
        placed[root] = root_pos
        queue = [root]
        angle_step = 0
        while queue:
            u = queue.pop(0)
            ux, uy, uz = placed[u]
            for v, dist in adj[u]:
                if v in placed:
                    continue
                theta = angle_step * (math.pi / 2.0)
                angle_step += 1
                placed[v] = (ux + dist * math.cos(theta), uy + dist * math.sin(theta), uz)
                queue.append(v)
        comp_idx += 1

    for tok, ca in placed.items():
        coords[tok] = (ca, (ca[0], ca[1], ca[2] + 1.0))

    return [(tok + 1, "ALA", coords[tok][0], coords[tok][1]) for tok in range(seq_len)]


def _package_synthetic_bundle(
    *,
    raw_root: Path,
    bundles_root: Path,
    bundle_id: str,
    spec_path: Path,
    spec_obj: dict,
    spec_sha256: str,
    edit_doc: dict,
    is_noop: bool,
    baseline_cif_src: Path,
    sample_cif_srcs: list[Path],
    cu_audit_path: Path | None,
    ranking_scores: list[float | None],
    baseline_ranking_score: float | None,
    first_loss: float,
    best_loss: float,
    data_root: Path,
) -> Path:
    raw_dir = raw_root / bundle_id
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "b0_sample_0.cif").write_bytes(baseline_cif_src.read_bytes())
    for idx, src in enumerate(sample_cif_srcs):
        (raw_dir / f"sample_{idx}.cif").write_bytes(src.read_bytes())
    (raw_dir / "edit.json").write_text(
        json.dumps(edit_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (raw_dir / "cache_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "stage": "cache",
                "target_id": spec_obj["target_id"],
                "spec_sha256": spec_sha256,
                "seed": 42,
                "seed_idx": 0,
                "use_msa_server": True,
                "has_msa": True,
                "msa_sha256s": {"A": "a" * 64},
                "baseline_ranking_score": baseline_ranking_score,
                "upstream_talkfold_ref": rtf.DEFAULT_UPSTREAM_REF,
                "license": rtf.UPSTREAM_LICENSE,
                "evidence_tier": "in_silico_or_synthetic_only",
                "confirmatory_claim_allowed": False,
                "clinical_or_cosmetic_intervention_authorized": False,
                "scientific_review": "not_established_by_this_tool",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (raw_dir / "steer_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "stage": "steer",
                "target_id": spec_obj["target_id"],
                "spec_sha256": spec_sha256,
                "seed": 42,
                "seed_idx": 0,
                "is_noop": is_noop,
                "upstream_talkfold_ref": rtf.DEFAULT_UPSTREAM_REF,
                "license": rtf.UPSTREAM_LICENSE,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (raw_dir / "confidence.json").write_text(
        json.dumps(
            {
                "target_id": spec_obj["target_id"],
                "is_noop": is_noop,
                "tto_metrics": {
                    "is_noop": is_noop,
                    "first_loss": first_loss,
                    "best_loss": best_loss,
                    "last_loss": best_loss,
                    "best_step": 0 if is_noop else 40,
                    "steps": 0 if is_noop else 40,
                    "n_clauses": len(edit_doc["clauses"]),
                },
                "samples": [
                    {"sample_idx": i, "ranking_score": sc}
                    for i, sc in enumerate(ranking_scores)
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    out_dir = bundles_root / bundle_id
    rtf.package_talkfold_run(
        raw_dir,
        spec_path=spec_path,
        out_dir=out_dir,
        seed_idx=0,
        colab_cu_json=cu_audit_path,
        data_root=data_root,
    )
    return out_dir


class Wave3ManifestAndStarterSpecTests(unittest.TestCase):
    def test_starter_specs_have_corrected_pdb_chain_and_coverage(self) -> None:
        ccr5_spec, _ = rtf.load_and_validate_spec(
            REPO_ROOT / "examples" / "talkfold" / "ccr5-active-gpcr-steering.json"
        )
        self.assertEqual(ccr5_spec["evaluation"]["reference_pdb_id"], "7O7F")
        self.assertEqual(ccr5_spec["evaluation"]["reference_chain"], "C")

        bclxl_spec, _ = rtf.load_and_validate_spec(
            REPO_ROOT / "examples" / "talkfold" / "bclxl-bh3-pocket-steering.json"
        )
        self.assertEqual(bclxl_spec["evaluation"]["reference_pdb_id"], "4QNQ")
        self.assertEqual(bclxl_spec["evaluation"]["min_coverage"], 0.55)

    def test_committed_manifest_validates_and_enforces_core_disjointness_and_boundaries(self) -> None:
        mod = _load_wave3_module()
        manifest = mod.load_and_validate_manifest(MANIFEST_PATH, repo_root=REPO_ROOT)
        self.assertEqual(manifest["schema_version"], "colab-wave3-talkfold-manifest/1")
        self.assertEqual(manifest["cu_ceiling"], 15.0)
        self.assertEqual(manifest["upstream_talkfold_ref"], "e525e82c9171bc3074fc146f23dfa71fdc26f0be")
        self.assertEqual(manifest["license"], "LicenseRef-MITNC-1.0")
        self.assertEqual([t["id"] for t in manifest["targets"]], ["tada8e", "bclxl", "ccr5"])

        ep = manifest["epistemic_boundaries"]
        self.assertEqual(ep["evidence_tier_ceiling"], "in_silico_or_synthetic_only")
        self.assertIs(ep["confirmatory_claim_allowed"], False)
        self.assertIs(ep["clinical_or_cosmetic_intervention_authorized"], False)
        self.assertEqual(ep["scientific_review"], "not_established_by_this_tool")
        self.assertIs(ep["license_review_required"], True)

        for t in manifest["targets"]:
            free_set = set(mod.expand_ranges(t["free_residues_ranges"]))
            core_set = set(mod.auth_ranges_to_token_indices(t["core_auth_ranges"], t["auth_to_spec_offset"]))
            self.assertEqual(free_set & core_set, set(), f"{t['id']} free_residues overlaps conserved core")

        cp = subprocess.run(
            [sys.executable, "-B", str(SCORECARD_SCRIPT), "--check-manifest"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertIn("OK:", cp.stdout)

        # Combining --check-manifest with a subcommand must fail closed (exit 2)
        cp_conflict = subprocess.run(
            [sys.executable, "-B", str(SCORECARD_SCRIPT), "--check-manifest", "verify", "nonexistent.json"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(cp_conflict.returncode, 2)

    def test_manifest_validator_rejects_invalid_mutations_and_redacts_secret_keys(self) -> None:
        mod = _load_wave3_module()
        base = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

        # Huge range span DoS guard
        with self.assertRaisesRegex(ValueError, "span|limit"):
            mod.expand_ranges([[0, 1_000_000]])

        cases: list[tuple[str, object, str]] = [
            ("cu_overflow", lambda m: m.__setitem__("cu_ceiling", 20.0), "cu_ceiling"),
            ("cu_zero", lambda m: m.__setitem__("cu_ceiling", 0.0), "cu_ceiling"),
            ("core_overlap", lambda m: m["targets"][1].__setitem__("free_residues_ranges", [[106, 150]]), "overlaps"),
            ("host_path", lambda m: m.__setitem__("notes", "/home/alice/secret"), "host filesystem paths"),
            ("mitnc_forbidden", lambda m: m.__setitem__("notes", "generated with claude"), "MITNC|forbidden"),
            ("trailing_newline_pdb", lambda m: m["targets"][0]["primary_pdb"].__setitem__("pdb_id", "6VPC\n"), "pdb_id"),
            ("spec_backslash", lambda m: m["targets"][0].__setitem__("spec_relpath", "examples\\talkfold\\x.json"), "spec_relpath"),
            ("spec_traversal", lambda m: m["targets"][0].__setitem__("spec_relpath", "../outside.json"), "spec_relpath"),
            ("omtx_secret_value", lambda m: m.__setitem__("notes", "omtx" + "_secretTokenValue1234"), "credential|secret"),
            ("epistemic_flipped", lambda m: m["epistemic_boundaries"].__setitem__("confirmatory_claim_allowed", True), "confirmatory"),
            ("bad_res_code", lambda m: m["targets"][0]["pairs"][0].__setitem__("res_i", "GLY"), "disagrees"),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            for name, mutator, pattern in cases:
                with self.subTest(case=name):
                    mut = copy.deepcopy(base)
                    mutator(mut)
                    p = td / f"bad_{name}.json"
                    p.write_text(json.dumps(mut), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, pattern):
                        mod.load_and_validate_manifest(p, repo_root=REPO_ROOT)

            # Secret placed inside a JSON key must be rejected WITHOUT echoing the key in the error
            secret_key = "sk" + "-SuperSecretKeyNeverEcho9999"
            m_sk = copy.deepcopy(base)
            m_sk[secret_key] = "benign"
            p_sk = td / "bad_secret_key.json"
            p_sk.write_text(json.dumps(m_sk), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                mod.load_and_validate_manifest(p_sk, repo_root=REPO_ROOT)
            self.assertNotIn(secret_key, str(ctx.exception))


class Wave3ClauseGeneratorTests(unittest.TestCase):
    def test_generate_gaussian_log_w_bounds_peak_and_overflow_rejection(self) -> None:
        mod = _load_wave3_module()
        self.assertEqual(len(mod.BOLTZ2_BIN_CENTERS), 64)
        self.assertAlmostEqual(mod.BOLTZ2_BIN_CENTERS[-1], 22.0, places=6)

        # Inclusive boundary acceptance at 2.5 and 21.5 A
        for boundary in (2.5, 15.96, 21.5):
            log_w = mod.generate_gaussian_log_w(boundary)
            self.assertEqual(len(log_w), 64)
            self.assertTrue(all(isinstance(v, float) and -50.0 <= v <= 0.0 for v in log_w))
            self.assertEqual(max(log_w), 0.0)
            peak_idx = log_w.index(0.0)
            closest_idx = min(range(64), key=lambda i: abs(mod.BOLTZ2_BIN_CENTERS[i] - boundary))
            self.assertEqual(peak_idx, closest_idx)

        # Review Focus #3: strict [2.5, 21.5] A non-overflow bounds and nonfinite/extreme sigma rejection
        for bad in (22.5, 21.51, 2.49, 1.5, float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                mod.generate_gaussian_log_w(bad)
        for bad_sigma in (0.0, -1.0, float("nan"), 1e-200):
            with self.assertRaises(ValueError):
                mod.generate_gaussian_log_w(12.0, sigma=bad_sigma)

    def test_build_and_validate_clause_document_positive_and_negative_cases(self) -> None:
        mod = _load_wave3_module()
        manifest = mod.load_and_validate_manifest(MANIFEST_PATH, repo_root=REPO_ROOT)
        by_id = {t["id"]: t for t in manifest["targets"]}

        for tid in ("bclxl", "ccr5"):
            tcfg = by_id[tid]
            noop = mod.build_clause_document(tcfg, "noop")
            self.assertEqual(noop, {"clauses": [], "free_residues": []})
            mod.validate_clause_document(noop, tcfg, "noop")

            fwd = mod.build_clause_document(tcfg, "forward")
            rev = mod.build_clause_document(tcfg, "reverse")
            mod.validate_clause_document(fwd, tcfg, "forward")
            mod.validate_clause_document(rev, tcfg, "reverse")
            self.assertEqual(fwd["free_residues"], rev["free_residues"])
            core_set = set(mod.auth_ranges_to_token_indices(tcfg["core_auth_ranges"], tcfg["auth_to_spec_offset"]))
            self.assertEqual(set(fwd["free_residues"]) & core_set, set())

        # Baseline-relative clamping and missing baseline map rejection for TadA-8e
        tada = by_id["tada8e"]
        with self.assertRaises(ValueError):
            mod.build_clause_document(tada, "forward")
        baseline_map = {(106, 139): 18.5, (104, 142): 6.0, (105, 138): 13.5}
        t_fwd = mod.build_clause_document(tada, "forward", baseline_cb_by_pair=baseline_map)
        t_rev = mod.build_clause_document(tada, "reverse", baseline_cb_by_pair=baseline_map)
        mod.validate_clause_document(t_fwd, tada, "forward")
        mod.validate_clause_document(t_rev, tada, "reverse")
        self.assertAlmostEqual(mod.BOLTZ2_BIN_CENTERS[t_fwd["clauses"][0]["log_w"].index(0.0)], 20.5, delta=0.2)
        self.assertAlmostEqual(mod.BOLTZ2_BIN_CENTERS[t_rev["clauses"][1]["log_w"].index(0.0)], 5.0, delta=0.2)

        # Negative validate_clause_document tests
        bcl_cfg = by_id["bclxl"]
        valid_fwd = mod.build_clause_document(bcl_cfg, "forward")

        bad_bin0 = copy.deepcopy(valid_fwd)
        bad_bin0["clauses"][0]["log_w"] = [0.0] + [-50.0] * 63
        with self.assertRaisesRegex(ValueError, "peak bin"):
            mod.validate_clause_document(bad_bin0, bcl_cfg, "forward")

        bad_bin63 = copy.deepcopy(valid_fwd)
        bad_bin63["clauses"][0]["log_w"] = [-50.0] * 63 + [0.0]
        with self.assertRaisesRegex(ValueError, "peak bin"):
            mod.validate_clause_document(bad_bin63, bcl_cfg, "forward")

        bad_len = copy.deepcopy(valid_fwd)
        bad_len["clauses"][0]["log_w"] = bad_len["clauses"][0]["log_w"][:63]
        with self.assertRaisesRegex(ValueError, "64"):
            mod.validate_clause_document(bad_len, bcl_cfg, "forward")

        bad_max = copy.deepcopy(valid_fwd)
        bad_max["clauses"][0]["log_w"] = [max(-50.0, v - 1.0) for v in bad_max["clauses"][0]["log_w"]]
        with self.assertRaisesRegex(ValueError, "max"):
            mod.validate_clause_document(bad_max, bcl_cfg, "forward")

        bad_noop = {"clauses": valid_fwd["clauses"], "free_residues": []}
        with self.assertRaisesRegex(ValueError, "noop"):
            mod.validate_clause_document(bad_noop, bcl_cfg, "noop")

        bad_anchor = copy.deepcopy(valid_fwd)
        bad_anchor["clauses"][0]["anchor"] = 999
        with self.assertRaisesRegex(ValueError, "anchor"):
            mod.validate_clause_document(bad_anchor, bcl_cfg, "forward")

    def test_committed_clauses_exist_validate_and_match_semantic_targets(self) -> None:
        mod = _load_wave3_module()
        manifest = mod.load_and_validate_manifest(MANIFEST_PATH, repo_root=REPO_ROOT)
        by_id = {t["id"]: t for t in manifest["targets"]}
        clauses_dir = STUDY_DIR / "clauses"
        scorecard = json.loads((STUDY_DIR / "wave3_scorecard.json").read_text(encoding="utf-8"))
        sc_by_id = {t["id"]: t for t in scorecard["targets"]}

        for tid in ("tada8e", "bclxl", "ccr5"):
            tcfg = by_id[tid]
            for cond in ("forward", "noop", "reverse"):
                cpath = clauses_dir / f"{tid}_{cond}.json"
                self.assertTrue(cpath.is_file(), f"missing clause file {cpath.name}")
                doc = json.loads(cpath.read_text(encoding="utf-8"))
                mod.validate_clause_document(doc, tcfg, cond)
                if cond == "noop" or tcfg["clause_mode"] == "dual_state_cb":
                    expected = mod.build_clause_document(tcfg, cond)
                    self.assertEqual(doc, expected, f"committed {cpath.name} drifted from deterministic generator")
                else:
                    # Verify TadA-8e forward/reverse peaks match baseline C-beta + delta
                    base_pairs = sc_by_id["tada8e"]["baseline"]["pair_distances_cb"]
                    bmap = {
                        (p["token_i"], p["token_j"]): base_pairs[idx]["distance"]
                        for idx, p in enumerate(tcfg["pairs"])
                    }
                    expected = mod.build_clause_document(tcfg, cond, baseline_cb_by_pair=bmap)
                    for c_got, c_exp in zip(doc["clauses"], expected["clauses"]):
                        self.assertEqual(c_got["log_w"].index(0.0), c_exp["log_w"].index(0.0))


class Wave3KabschAndScorecardTests(unittest.TestCase):
    def test_kabsch_superpose_recovers_rotation_rejects_reflection_handles_degeneracies_and_scales(self) -> None:
        mod = _load_wave3_module()
        pts = [
            (0.0, 0.0, 0.0),
            (3.2, 0.4, -0.7),
            (1.1, 4.5, 0.8),
            (-2.0, 1.8, 3.6),
            (2.4, -3.1, 2.2),
        ]
        cz, sz = math.cos(math.radians(60.0)), math.sin(math.radians(60.0))
        cx, sx = math.cos(math.radians(35.0)), math.sin(math.radians(35.0))
        t_vec = (12.5, -7.3, 4.1)

        def rot_shift(ps: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
            out = []
            for x, y, z in ps:
                x1, y1, z1 = cz * x - sz * y, sz * x + cz * y, z
                x2, y2, z2 = x1, cx * y1 - sx * z1, sx * y1 + cx * z1
                out.append((x2 + t_vec[0], y2 + t_vec[1], z2 + t_vec[2]))
            return out

        ref = rot_shift(pts)
        R, _, _, rmsd = mod.kabsch_superpose(pts, ref)
        self.assertLess(rmsd, 1e-9)
        self.assertAlmostEqual(_det3(R), 1.0, places=9)
        _assert_orthogonal(self, R)

        # Extreme coordinate scales (1e-6 and 1e80) stay numerically accurate
        for scale in (1e-6, 1e80):
            s_pts = [(x * scale, y * scale, z * scale) for (x, y, z) in pts]
            s_ref = [(x * scale, y * scale, z * scale) for (x, y, z) in rot_shift(pts)]
            Rs, _, _, rmsd_s = mod.kabsch_superpose(s_pts, s_ref)
            self.assertAlmostEqual(_det3(Rs), 1.0, places=7)
            _assert_orthogonal(self, Rs, places=6)
            self.assertLess(rmsd_s / scale, 1e-7)

        # Review Focus #2: chiral mirror reflection z -> -z enforces det(R) == +1 and optimal SO(3) RMSD
        mirrored = [(x, y, -z) for (x, y, z) in pts]
        R_m, mc_m, rc_m, rmsd_m = mod.kabsch_superpose(pts, mirrored)
        self.assertAlmostEqual(_det3(R_m), 1.0, places=9)
        _assert_orthogonal(self, R_m)
        self.assertGreater(rmsd_m, 0.5)
        # Identity RMSD upper-bounds optimal SO(3) RMSD
        id_rmsd = math.sqrt(
            sum(
                (p[0] - mc_m[0] - (q[0] - rc_m[0])) ** 2
                + (p[1] - mc_m[1] - (q[1] - rc_m[1])) ** 2
                + (p[2] - mc_m[2] - (q[2] - rc_m[2])) ** 2
                for p, q in zip(pts, mirrored)
            )
            / len(pts)
        )
        self.assertLessEqual(rmsd_m, id_rmsd + 1e-9)

        # Degenerate geometries: coincident, collinear, coplanar
        coinc = [(1.0, 2.0, 3.0)] * 4
        Rc, _, _, rmsd_c = mod.kabsch_superpose(coinc, [(5.0, 6.0, 7.0)] * 4)
        self.assertAlmostEqual(_det3(Rc), 1.0, places=9)
        self.assertLess(rmsd_c, 1e-9)

        collinear = [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (5.0, 0.0, 0.0)]
        collinear_rot = [(0.0, 0.0, 0.0), (0.0, 2.0, 0.0), (0.0, 5.0, 0.0)]
        Rl, _, _, rmsd_l = mod.kabsch_superpose(collinear, collinear_rot)
        self.assertAlmostEqual(_det3(Rl), 1.0, places=9)
        _assert_orthogonal(self, Rl)
        self.assertLess(rmsd_l, 1e-9)

        coplanar = [(0.0, 0.0, 0.0), (3.0, 0.0, 0.0), (0.0, 4.0, 0.0), (3.0, 4.0, 0.0)]
        Rp, _, _, rmsd_p = mod.kabsch_superpose(coplanar, rot_shift(coplanar))
        self.assertAlmostEqual(_det3(Rp), 1.0, places=9)
        _assert_orthogonal(self, Rp)
        self.assertLess(rmsd_p, 1e-9)

        # Invalid inputs
        with self.assertRaises(ValueError):
            mod.kabsch_superpose(pts[:2], ref[:2])
        with self.assertRaises(ValueError):
            mod.kabsch_superpose(pts[:4], ref[:3])
        with self.assertRaises(ValueError):
            mod.kabsch_superpose([(float("nan"), 0.0, 0.0)] + pts[1:], ref)

    def test_parse_mmcif_and_core_aligned_local_rmsd_handles_rotation_gaps_altlocs_and_edge_cases(self) -> None:
        mod = _load_wave3_module()
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            ref_cif = td / "ref.cif"
            cand_cif = td / "cand.cif"

            ref_res = [
                (10, "ALA", (0.0, 0.0, 0.0), (0.0, 0.0, 1.5)),
                (11, "VAL", (3.8, 0.0, 0.0), (3.8, 0.0, 1.5)),
                (12, "LEU", (3.8, 3.8, 0.0), (3.8, 3.8, 1.5)),
                # auth 13 missing
                (14, "ILE", (0.0, 3.8, 2.0), (0.0, 3.8, 3.5)),
                (15, "PHE", (2.0, 1.9, 3.0), (2.0, 1.9, 4.5)),
                (20, "GLY", (10.0, 0.0, 0.0), None),
                (21, "ASP", (13.8, 0.0, 0.0), (13.8, 0.0, 1.5)),
                (22, "GLU", (13.8, 3.8, 0.0), (13.8, 3.8, 1.5)),
            ]
            # Apply a real 90-deg Z rotation + translation + +5.0 A local shift along rotated Z
            offset = 7
            def rot90(p: tuple[float, float, float]) -> tuple[float, float, float]:
                return (-p[1] + 10.0, p[0] - 5.0, p[2] + 2.0)

            cand_res = [
                (10 + offset, "ALA", rot90((0.0, 0.0, 0.0)), rot90((0.0, 0.0, 1.5))),
                (11 + offset, "VAL", rot90((3.8, 0.0, 0.0)), rot90((3.8, 0.0, 1.5))),
                (12 + offset, "LEU", rot90((3.8, 3.8, 0.0)), rot90((3.8, 3.8, 1.5))),
                (13 + offset, "SER", rot90((2.0, 2.0, 0.0)), rot90((2.0, 2.0, 1.5))),
                (14 + offset, "VAL", rot90((0.0, 3.8, 2.0)), rot90((0.0, 3.8, 3.5))),
                (15 + offset, "PHE", rot90((2.0, 1.9, 3.0)), rot90((2.0, 1.9, 4.5))),
                (20 + offset, "GLY", rot90((10.0, 0.0, 5.0)), None),
                (21 + offset, "ASP", rot90((13.8, 0.0, 5.0)), rot90((13.8, 0.0, 6.5))),
                (22 + offset, "GLU", rot90((13.8, 3.8, 5.0)), rot90((13.8, 3.8, 6.5))),
            ]
            _write_synthetic_cif(ref_cif, chain="C", residues=ref_res)
            _write_synthetic_cif(cand_cif, chain="A", residues=cand_res)

            ref_ca, ref_cb = mod.parse_mmcif_ca_cb(ref_cif, "C")
            cand_ca, _ = mod.parse_mmcif_ca_cb(cand_cif, "A")
            self.assertEqual(ref_cb[20], ref_ca[20])

            metrics = mod.core_aligned_local_rmsd(
                cand_ca,
                ref_ca,
                core_auth_ids=[10, 11, 12, 13, 14, 15],
                local_auth_ids=[20, 21, 22, 23],
                auth_to_spec_offset=offset,
            )
            self.assertEqual(metrics["core_matched_count"], 5)
            self.assertEqual(metrics["local_matched_count"], 3)
            self.assertLess(metrics["core_rmsd_ca"], 1e-6)
            self.assertAlmostEqual(metrics["local_rmsd_ca"], 5.0, places=5)

            # Review Focus #1: < 3 matched core OR < 3 matched local atoms raises ValueError
            with self.assertRaises(ValueError):
                mod.core_aligned_local_rmsd(
                    cand_ca, ref_ca, core_auth_ids=[10, 11], local_auth_ids=[20, 21, 22], auth_to_spec_offset=offset
                )
            with self.assertRaises(ValueError):
                mod.core_aligned_local_rmsd(
                    cand_ca, ref_ca, core_auth_ids=[10, 11, 12], local_auth_ids=[20, 21], auth_to_spec_offset=offset
                )

            # Complex mmCIF: semicolon loop (1R2D), Unicode line sep, HETATM, model 2, insertion code, altloc matching, second data_ block
            tricky = td / "tricky.cif"
            tricky.write_text(
                "data_first\n"
                "_citation.title 'Title\u2028;not_semicolon'\n"
                "loop_\n"
                "_audit_author.name\n"
                "_audit_author.pdbx_ordinal\n"
                ";O'Neill, J.W.\n"
                ";\n"
                "1\n"
                "#\n"
                "loop_\n"
                "_atom_site.group_PDB\n"
                "_atom_site.label_atom_id\n"
                "_atom_site.label_alt_id\n"
                "_atom_site.label_comp_id\n"
                "_atom_site.auth_seq_id\n"
                "_atom_site.pdbx_PDB_ins_code\n"
                "_atom_site.auth_asym_id\n"
                "_atom_site.Cartn_x\n"
                "_atom_site.Cartn_y\n"
                "_atom_site.Cartn_z\n"
                "_atom_site.occupancy\n"
                "_atom_site.pdbx_PDB_model_num\n"
                "HETATM CA . LIG 1 ? A 99.0 99.0 99.0 1.0 1\n"
                "ATOM CA A ALA 1 ? A 1.0 2.0 3.0 0.6 1\n"
                "ATOM CA B ALA 1 ? A 50.0 50.0 50.0 0.4 1\n"
                "ATOM CB B ALA 1 ? A 51.0 51.0 51.0 0.7 1\n"
                "ATOM CB A ALA 1 ? A 1.5 2.5 3.5 0.6 1\n"
                "ATOM CA . ALA 1 A A 88.0 88.0 88.0 1.0 1\n"
                "ATOM CA . ALA 2 ? A 4.0 5.0 6.0 1.0 2\n"
                "data_second\n"
                "loop_\n"
                "_atom_site.group_PDB\n"
                "_atom_site.label_atom_id\n"
                "_atom_site.label_comp_id\n"
                "_atom_site.auth_seq_id\n"
                "_atom_site.auth_asym_id\n"
                "_atom_site.Cartn_x\n"
                "_atom_site.Cartn_y\n"
                "_atom_site.Cartn_z\n"
                "ATOM CA ALA 99 A 7.0 8.0 9.0\n",
                encoding="utf-8",
            )
            t_ca, t_cb = mod.parse_mmcif_ca_cb(tricky, "A")
            self.assertEqual(set(t_ca.keys()), {1})
            self.assertEqual(t_ca[1][1], (1.0, 2.0, 3.0))
            # CB must select conformer matching CA's winning altloc 'A', not altloc 'B'
            self.assertEqual(t_cb[1][1], (1.5, 2.5, 3.5))

            # Malformed coordinate on target chain CA/CB fails closed with ValueError
            bad_coord = td / "bad_coord.cif"
            bad_coord.write_text(
                "data_bad\nloop_\n_atom_site.group_PDB\n_atom_site.label_atom_id\n_atom_site.label_comp_id\n"
                "_atom_site.auth_seq_id\n_atom_site.auth_asym_id\n_atom_site.Cartn_x\n_atom_site.Cartn_y\n_atom_site.Cartn_z\n"
                "ATOM CA ALA 1 A 1.0 2.0 3.0\n"
                "ATOM CB ALA 1 A not_a_float 2.0 3.0\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                mod.parse_mmcif_ca_cb(bad_coord, "A")

            # Non-UTF-8 bytes raise ValueError (not raw UnicodeDecodeError)
            bad_utf8 = td / "bad_utf8.cif"
            bad_utf8.write_bytes(b"data_x\n\xff\xfe\n")
            with self.assertRaises(ValueError):
                mod.parse_mmcif_ca_cb(bad_utf8, "A")

    def _build_synthetic_workspace(
        self,
        td: Path,
        *,
        bclxl_near_holo: bool = False,
        oom_ccr5: bool = False,
        cu_delta: float = 2.5,
        sessions_clear_after: bool = True,
        tada_fwd_delta: float = 3.0,
        tada_rev_delta: float = -2.0,
        tada_first_loss: float = 4.2,
        tada_best_loss: float = 1.1,
        tada_triad_shift: float = 0.0,
        bclxl_core_shift: float = 0.0,
        tada_ranking_scores: list[float | None] | None = None,
        tada_baseline_rank: float | None = 0.88,
        tada_noop_broken: bool = False,
    ) -> tuple[Path, Path, Path, Path, Path]:
        mod = _load_wave3_module()
        manifest = copy.deepcopy(mod.load_and_validate_manifest(MANIFEST_PATH, repo_root=REPO_ROOT))
        data_root = td / "data"
        bundles_root = data_root / "structures" / "talkfold"
        pdb_refs_dir = data_root / "structures" / "pdb-refs"
        raw_root = td / "raw"
        bundles_root.mkdir(parents=True, exist_ok=True)
        pdb_refs_dir.mkdir(parents=True, exist_ok=True)
        raw_root.mkdir(parents=True, exist_ok=True)

        cu_audit_path = td / "colab_cu_audit.json"
        cu_audit_path.write_text(
            json.dumps(
                {
                    "session_name": "regen-w3-test",
                    "gpu": "T4",
                    "start_balance_cu": 100.0,
                    "end_balance_cu": round(100.0 - cu_delta, 4),
                    "cu_delta": cu_delta,
                    "elapsed_wall_seconds": 600.0,
                    "sessions_clear_after": sessions_clear_after,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        for tcfg in manifest["targets"]:
            tid = tcfg["id"]
            spec_path = REPO_ROOT / tcfg["spec_relpath"]
            spec_obj, spec_sha = rtf.load_and_validate_spec(spec_path)
            seq_len = len(spec_obj["chains"][0]["sequence"])
            offset = tcfg["auth_to_spec_offset"]
            local_tokens = set(mod.auth_ranges_to_token_indices(tcfg["local_auth_ranges"], offset))
            core_tokens = set(mod.auth_ranges_to_token_indices(tcfg["core_auth_ranges"], offset))

            prim_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) for p in tcfg["pairs"]}
            prim_coords = _build_synthetic_target_coords(seq_len, pair_overrides=prim_pairs, local_tokens=local_tokens, local_z_shift=2.0)
            prim_res = [(tok_1 - offset, comp, ca, cb) for (tok_1, comp, ca, cb) in prim_coords]
            prim_path = pdb_refs_dir / f"{tcfg['primary_pdb']['pdb_id']}.cif"
            _write_synthetic_cif(prim_path, chain=tcfg["primary_pdb"]["chain"], residues=prim_res)
            tcfg["primary_pdb"]["sha256"] = hashlib.sha256(prim_path.read_bytes()).hexdigest()
            tcfg["primary_pdb"]["bytes"] = prim_path.stat().st_size

            if tcfg["secondary_pdb"] is not None:
                sec_pairs = {(p["token_i"], p["token_j"]): float(p["secondary_cb_angstrom"]) for p in tcfg["pairs"]}
                sec_coords = _build_synthetic_target_coords(seq_len, pair_overrides=sec_pairs, local_tokens=local_tokens, local_z_shift=-2.0)
                sec_res = [(tok_1 - offset, comp, ca, cb) for (tok_1, comp, ca, cb) in sec_coords]
                sec_path = pdb_refs_dir / f"{tcfg['secondary_pdb']['pdb_id']}.cif"
                _write_synthetic_cif(sec_path, chain=tcfg["secondary_pdb"]["chain"], residues=sec_res)
                tcfg["secondary_pdb"]["sha256"] = hashlib.sha256(sec_path.read_bytes()).hexdigest()
                tcfg["secondary_pdb"]["bytes"] = sec_path.stat().st_size

            if oom_ccr5 and tid == "ccr5":
                continue

            if tid == "tada8e":
                base_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) for p in tcfg["pairs"]}
                fwd_pairs = {k: v + tada_fwd_delta for k, v in base_pairs.items()}
                rev_pairs = {k: v + tada_rev_delta for k, v in base_pairs.items()}
            elif tid == "bclxl":
                if bclxl_near_holo:
                    base_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) - 0.5 for p in tcfg["pairs"]}
                else:
                    base_pairs = {(p["token_i"], p["token_j"]): float(p["secondary_cb_angstrom"]) + 0.5 for p in tcfg["pairs"]}
                fwd_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) for p in tcfg["pairs"]}
                rev_pairs = {(p["token_i"], p["token_j"]): float(p["secondary_cb_angstrom"]) for p in tcfg["pairs"]}
            else:
                base_pairs = {(p["token_i"], p["token_j"]): float(p["secondary_cb_angstrom"]) + 1.0 for p in tcfg["pairs"]}
                fwd_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) for p in tcfg["pairs"]}
                rev_pairs = {(p["token_i"], p["token_j"]): float(p["secondary_cb_angstrom"]) for p in tcfg["pairs"]}

            base_cif = raw_root / f"{tid}_base.cif"
            _write_synthetic_cif(
                base_cif,
                chain="A",
                residues=_build_synthetic_target_coords(seq_len, pair_overrides=base_pairs, local_tokens=local_tokens, local_z_shift=0.0),
            )

            for cond, pairs_map, z_shift in (
                ("forward", fwd_pairs, 1.8),
                ("noop", base_pairs, 0.0),
                ("reverse", rev_pairs, -1.8),
            ):
                edit_doc = mod.build_clause_document(
                    tcfg,
                    cond,
                    baseline_cb_by_pair=base_pairs if tid == "tada8e" else None,
                )
                sample_cifs = []
                for s_idx in range(3):
                    scif = raw_root / f"{tid}_{cond}_s{s_idx}.cif"
                    if cond == "noop":
                        if tid == "tada8e" and (s_idx == 0 or tada_noop_broken):
                            _write_synthetic_cif(
                                scif,
                                chain="A",
                                residues=_build_synthetic_target_coords(
                                    seq_len, pair_overrides=base_pairs, local_tokens=local_tokens, local_z_shift=1.2
                                ),
                            )
                        else:
                            scif.write_bytes(base_cif.read_bytes())
                    else:
                        jitter = (s_idx - 1) * 0.1
                        adj_pairs = {k: v + jitter for k, v in pairs_map.items()}
                        c_shift_toks: set[int] = set()
                        c_shift_val = 0.0
                        if tid == "tada8e" and cond == "forward" and tada_triad_shift != 0.0:
                            c_shift_toks = {55}  # auth 57 His
                            c_shift_val = tada_triad_shift
                        elif tid == "bclxl" and cond == "forward" and bclxl_core_shift != 0.0:
                            c_shift_toks = set(sorted(core_tokens)[:10])
                            c_shift_val = bclxl_core_shift
                        _write_synthetic_cif(
                            scif,
                            chain="A",
                            residues=_build_synthetic_target_coords(
                                seq_len,
                                pair_overrides=adj_pairs,
                                local_tokens=local_tokens,
                                local_z_shift=z_shift,
                                core_z_shift_tokens=c_shift_toks,
                                core_z_shift=c_shift_val,
                            ),
                        )
                    sample_cifs.append(scif)
                r_scores: list[float | None] = [0.88, 0.89, 0.87]
                b_rank: float | None = 0.88
                fl, bl = (0.0, 0.0) if cond == "noop" else (4.2, 1.1)
                if tid == "tada8e":
                    b_rank = tada_baseline_rank
                    if cond == "forward":
                        fl, bl = tada_first_loss, tada_best_loss
                        if tada_ranking_scores is not None:
                            r_scores = tada_ranking_scores
                _package_synthetic_bundle(
                    raw_root=raw_root,
                    bundles_root=bundles_root,
                    bundle_id=f"2026-12-31-w3-{tid}-{cond}",
                    spec_path=spec_path,
                    spec_obj=spec_obj,
                    spec_sha256=spec_sha,
                    edit_doc=edit_doc,
                    is_noop=(cond == "noop"),
                    baseline_cif_src=base_cif,
                    sample_cif_srcs=sample_cifs,
                    cu_audit_path=cu_audit_path,
                    ranking_scores=r_scores,
                    baseline_ranking_score=b_rank,
                    first_loss=fl,
                    best_loss=bl,
                    data_root=data_root,
                )
        syn_manifest_path = td / "wave3_manifest_syn.json"
        syn_manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return syn_manifest_path, data_root, bundles_root, pdb_refs_dir, cu_audit_path

    def test_synthetic_scorecard_happy_path_cli_roundtrip_and_tamper_rejection(self) -> None:
        mod = _load_wave3_module()
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td)
            sc_path = td / "wave3_scorecard.json"

            # Exercise CLI build + verify + generate-clauses end-to-end
            cp_build = subprocess.run(
                [
                    sys.executable, "-B", str(SCORECARD_SCRIPT),
                    "--manifest", str(syn_manifest),
                    "build",
                    "--bundles-root", str(bundles_root),
                    "--pdb-refs-dir", str(pdb_refs_dir),
                    "--cu-audit", str(cu_audit_path),
                    "--out", str(sc_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cp_build.returncode, 0, cp_build.stderr)
            self.assertIn("WROTE:", cp_build.stdout)

            cp_ver = subprocess.run(
                [
                    sys.executable, "-B", str(SCORECARD_SCRIPT),
                    "--manifest", str(syn_manifest),
                    "verify", str(sc_path),
                    "--bundles-root", str(bundles_root),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cp_ver.returncode, 0, cp_ver.stderr)

            # Exercise CLI generate-clauses --static-only and --target tada8e --baseline-cif
            out_clauses = td / "gen_clauses"
            cp_gen1 = subprocess.run(
                [
                    sys.executable, "-B", str(SCORECARD_SCRIPT),
                    "--manifest", str(syn_manifest),
                    "generate-clauses", "--static-only", "--out-dir", str(out_clauses),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cp_gen1.returncode, 0, cp_gen1.stderr)
            self.assertTrue((out_clauses / "bclxl_forward.json").is_file())

            cp_gen2 = subprocess.run(
                [
                    sys.executable, "-B", str(SCORECARD_SCRIPT),
                    "--manifest", str(syn_manifest),
                    "generate-clauses",
                    "--target", "tada8e",
                    "--baseline-cif", str(bundles_root / "2026-12-31-w3-tada8e-noop" / "b0_sample_0.cif"),
                    "--out-dir", str(out_clauses),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(cp_gen2.returncode, 0, cp_gen2.stderr)
            self.assertTrue((out_clauses / "tada8e_forward.json").is_file())

            # Exit code 2 on bad CLI invocations
            for bad_argv in (
                ["--manifest", str(td / "missing.json"), "--check-manifest"],
                ["--manifest", str(syn_manifest), "generate-clauses", "--target", "bogus", "--baseline-cif", "x", "--out-dir", str(out_clauses)],
                ["--manifest", str(syn_manifest), "build", "--bundles-root", str(td / "nope"), "--pdb-refs-dir", str(pdb_refs_dir), "--out", str(td / "o.json")],
                ["--manifest", str(syn_manifest), "verify", str(td / "nope.json")],
            ):
                cp_bad = subprocess.run(
                    [sys.executable, "-B", str(SCORECARD_SCRIPT)] + bad_argv,
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(cp_bad.returncode, 2, f"expected exit 2 for {bad_argv}")

            # Review Focus #5a: Tamper one .cif -> both build and verify fail closed
            tamper_cif = bundles_root / "2026-12-31-w3-tada8e-forward" / "sample_0.cif"
            tamper_cif.write_text(tamper_cif.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.build_scorecard(
                    syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path
                )
            with self.assertRaises(ValueError):
                mod.verify_scorecard(sc_path, manifest_path=syn_manifest, bundles_root=bundles_root)

    def test_verify_scorecard_rejects_traversal_swapped_bundle_and_forged_metrics(self) -> None:
        mod = _load_wave3_module()
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td)
            sc = mod.build_scorecard(
                syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path
            )

            # bundle_prefix traversal in build_scorecard rejected
            with self.assertRaises(ValueError):
                mod.build_scorecard(
                    syn_manifest,
                    bundles_root=bundles_root,
                    pdb_refs_dir=pdb_refs_dir,
                    cu_audit_path=cu_audit_path,
                    bundle_prefix="../../escape",
                )

            mutations: list[tuple[str, object, bool]] = [
                ("bundle_id_traversal", lambda d: d["targets"][0]["conditions"]["forward"].__setitem__("bundle_id", "../talkfold/2026-12-31-w3-tada8e-forward"), True),
                ("swapped_target_bundle", lambda d: d["targets"][2]["conditions"]["forward"].update({
                    "bundle_id": d["targets"][0]["conditions"]["forward"]["bundle_id"],
                    "receipt_sha256": d["targets"][0]["conditions"]["forward"]["receipt_sha256"],
                }), True),
                ("non_dict_cinfo", lambda d: d["targets"][0]["conditions"].__setitem__("forward", None), False),
                ("forged_check_status", lambda d: d["targets"][0]["checks"].__setitem__("forward_steering", "fail"), False),
                ("forged_ceiling_on_noop", lambda d: d["targets"][0]["checks"].__setitem__("noop_invariance", "baseline_already_near_target"), False),
                ("forged_summary_delta", lambda d: d["targets"][0]["summary_deltas"].__setitem__("forward_delta_cb_vs_baseline", 99.0), False),
                ("forged_summary_counts", lambda d: d["summary"].__setitem__("completed_targets", 0), False),
                ("forged_cu_arithmetic", lambda d: d["cu_budget"].__setitem__("end_balance_cu", 10.0), False),
                ("negative_wall_seconds", lambda d: d["cu_budget"].__setitem__("elapsed_wall_seconds", -1.0), False),
                ("forged_epistemic", lambda d: d.__setitem__("confirmatory_claim_allowed", True), False),
                ("forged_manifest_sha", lambda d: d.__setitem__("manifest_sha256", "0" * 64), False),
                ("oom_fabricated_conditions", lambda d: d["targets"][2].__setitem__("status", "oom_on_t4"), False),
            ]
            for name, mutator, with_bundles in mutations:
                with self.subTest(mutation=name):
                    bad = copy.deepcopy(sc)
                    mutator(bad)
                    p = td / f"bad_sc_{name}.json"
                    p.write_text(json.dumps(bad, indent=2) + "\n", encoding="utf-8")
                    with self.assertRaises(ValueError):
                        mod.verify_scorecard(
                            p,
                            manifest_path=syn_manifest,
                            bundles_root=bundles_root if with_bundles else None,
                        )

    def test_scorecard_fail_branches_ceiling_effect_and_oom_handling(self) -> None:
        mod = _load_wave3_module()

        # 1. Partial oom_on_t4 + baseline_already_near_target
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(
                td, bclxl_near_holo=True, oom_ccr5=True
            )
            sc = mod.build_scorecard(
                syn_manifest,
                bundles_root=bundles_root,
                pdb_refs_dir=pdb_refs_dir,
                cu_audit_path=cu_audit_path,
                oom_targets={"ccr5": {"status": "oom_on_t4", "gpu": "T4", "detail": "CUDA OOM on 352-aa TTO"}},
            )
            by_id = {t["id"]: t for t in sc["targets"]}
            self.assertEqual(by_id["bclxl"]["checks"]["forward_steering"], "baseline_already_near_target")
            self.assertEqual(by_id["bclxl"]["checks"]["bidirectional_separation"], "pass")
            self.assertEqual(by_id["ccr5"]["status"], "oom_on_t4")
            self.assertIsNone(by_id["ccr5"].get("conditions"))
            sc_path = td / "sc_oom.json"
            sc_path.write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")
            self.assertTrue(mod.verify_scorecard(sc_path, manifest_path=syn_manifest)["verified"])

            # Invalid oom_targets (unknown target id or non-dict) rejected
            with self.assertRaises(ValueError):
                mod.build_scorecard(
                    syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path,
                    oom_targets={"bogus": {"status": "oom_on_t4", "gpu": "T4", "detail": "x"}},
                )

        # 2. All fail branches: broken noop, flat TTO / tiny delta, low bidir, triad drift, bclxl core drift, missing ranking score
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(
                td,
                tada_fwd_delta=0.2,
                tada_rev_delta=-0.2,
                tada_first_loss=2.0,
                tada_best_loss=2.0,
                tada_triad_shift=4.0,
                bclxl_core_shift=8.0,
                tada_baseline_rank=None,
                tada_noop_broken=True,
            )
            sc = mod.build_scorecard(
                syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path
            )
            by_id = {t["id"]: t for t in sc["targets"]}
            self.assertEqual(by_id["tada8e"]["checks"]["noop_invariance"], "fail")
            self.assertEqual(by_id["tada8e"]["checks"]["forward_steering"], "fail")
            self.assertEqual(by_id["tada8e"]["checks"]["bidirectional_separation"], "fail")
            self.assertEqual(by_id["tada8e"]["checks"]["ranking_score_retention"], "fail")
            self.assertEqual(by_id["tada8e"]["checks"]["core_preservation"], "fail")
            self.assertEqual(by_id["bclxl"]["checks"]["core_preservation"], "fail")
            sc_path = td / "sc_fail.json"
            sc_path.write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")
            self.assertTrue(mod.verify_scorecard(sc_path, manifest_path=syn_manifest)["verified"])

        # 3. CU > 15.0 and sessions_clear_after == False fail closed
        for kwargs, pat in (
            ({"cu_delta": 15.01}, "cu_delta|ceiling"),
            ({"cu_delta": 1.0, "sessions_clear_after": False}, "sessions_clear_after"),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                td = Path(tmp)
                syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td, **kwargs)
                with self.assertRaisesRegex(ValueError, pat):
                    mod.build_scorecard(
                        syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path
                    )

    def test_build_scorecard_rejects_symlinked_pdb_ref(self) -> None:
        mod = _load_wave3_module()
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td)
            real_pdb = pdb_refs_dir / "6VPC.cif"
            alt_pdb = td / "real_6VPC.cif"
            alt_pdb.write_bytes(real_pdb.read_bytes())
            real_pdb.unlink()
            if not _try_symlink(real_pdb, alt_pdb):
                self.skipTest("symlinks unavailable on this platform")
            with self.assertRaisesRegex(ValueError, "symlink"):
                mod.build_scorecard(
                    syn_manifest, bundles_root=bundles_root, pdb_refs_dir=pdb_refs_dir, cu_audit_path=cu_audit_path
                )

    def test_committed_wave3_scorecard_verifies_offline_without_gitignored_data(self) -> None:
        mod = _load_wave3_module()
        scorecard_path = STUDY_DIR / "wave3_scorecard.json"
        self.assertTrue(scorecard_path.is_file(), "committed wave3_scorecard.json missing")
        res = mod.verify_scorecard(
            scorecard_path,
            manifest_path=MANIFEST_PATH,
            bundles_root=None,
            repo_root=REPO_ROOT,
        )
        self.assertTrue(res["verified"])
        self.assertEqual(res["targets_verified"], 3)
        self.assertLessEqual(res["cu_delta"], 15.0)

        sc = json.loads(scorecard_path.read_text(encoding="utf-8"))
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(sc["summary"]["completed_targets"], 3)
        self.assertEqual(sc["summary"]["oom_targets"], [])
        self.assertEqual(sc["cu_budget"]["sessions_clear_after"], True)
        self.assertEqual(sc["evidence_tier"], "in_silico_or_synthetic_only")
        self.assertIs(sc["confirmatory_claim_allowed"], False)
        self.assertIs(sc["clinical_or_cosmetic_intervention_authorized"], False)
        self.assertEqual(sc["scientific_review"], "not_established_by_this_tool")
        for t in manifest["targets"]:
            for key in ("primary_pdb", "secondary_pdb"):
                pref = t[key]
                if pref is not None:
                    self.assertEqual(sc["pdb_references"][pref["pdb_id"]]["sha256"], pref["sha256"])
                    self.assertEqual(sc["pdb_references"][pref["pdb_id"]]["bytes"], pref["bytes"])

        by_id = {t["id"]: t for t in sc["targets"]}
        for tid in ("tada8e", "bclxl", "ccr5"):
            self.assertEqual(by_id[tid]["status"], "completed")
            self.assertEqual(by_id[tid]["checks"]["noop_invariance"], "pass")
            self.assertEqual(by_id[tid]["checks"]["core_preservation"], "pass")
            for cond in ("forward", "noop", "reverse"):
                self.assertEqual(by_id[tid]["conditions"][cond]["structure_compare_status"], "computed")

        cp = subprocess.run(
            [sys.executable, "-B", str(SCORECARD_SCRIPT), "verify", str(scorecard_path)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertIn("OK:", cp.stdout)


if __name__ == "__main__":
    unittest.main()
