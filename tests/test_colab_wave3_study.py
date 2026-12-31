"""Offline pure-stdlib unit tests for Colab Wave 3 TalkFold conformational steering study."""
from __future__ import annotations

import copy
import importlib.util
import json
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


class Wave3ManifestAndStarterSpecTests(unittest.TestCase):
    def test_starter_specs_have_corrected_pdb_chain_and_coverage(self) -> None:
        ccr5_spec, _ = rtf.load_and_validate_spec(REPO_ROOT / "examples" / "talkfold" / "ccr5-active-gpcr-steering.json")
        self.assertEqual(ccr5_spec["evaluation"]["reference_pdb_id"], "7O7F")
        self.assertEqual(ccr5_spec["evaluation"]["reference_chain"], "C")

        bclxl_spec, _ = rtf.load_and_validate_spec(REPO_ROOT / "examples" / "talkfold" / "bclxl-bh3-pocket-steering.json")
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

    def test_manifest_validator_rejects_cu_overflow_core_overlap_host_paths_and_forbidden_terms(self) -> None:
        mod = _load_wave3_module()
        base = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)

            # 1. cu_ceiling > 15.0 rejected
            m_cu = copy.deepcopy(base)
            m_cu["cu_ceiling"] = 20.0
            p_cu = td / "bad_cu.json"
            p_cu.write_text(json.dumps(m_cu), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "cu_ceiling"):
                mod.load_and_validate_manifest(p_cu, repo_root=REPO_ROOT)

            # 2. free_residues overlapping conserved core rejected
            m_ov = copy.deepcopy(base)
            m_ov["targets"][1]["free_residues_ranges"] = [[106, 150]]  # overlaps BCL-xL core 146..191
            p_ov = td / "bad_ov.json"
            p_ov.write_text(json.dumps(m_ov), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "overlaps"):
                mod.load_and_validate_manifest(p_ov, repo_root=REPO_ROOT)

            # 3. Host path rejected
            m_hp = copy.deepcopy(base)
            m_hp["notes"] = "/home/alice/secret"
            p_hp = td / "bad_hp.json"
            p_hp.write_text(json.dumps(m_hp), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "host filesystem paths"):
                mod.load_and_validate_manifest(p_hp, repo_root=REPO_ROOT)

            # 4. Forbidden MITNC-1.0 terms rejected
            m_cl = copy.deepcopy(base)
            m_cl["notes"] = "generated with claude"
            p_cl = td / "bad_cl.json"
            p_cl.write_text(json.dumps(m_cl), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "MITNC|forbidden"):
                mod.load_and_validate_manifest(p_cl, repo_root=REPO_ROOT)


class Wave3ClauseGeneratorTests(unittest.TestCase):
    def test_generate_gaussian_log_w_bounds_peak_and_overflow_rejection(self) -> None:
        mod = _load_wave3_module()
        self.assertEqual(len(mod.BOLTZ2_BIN_CENTERS), 64)
        self.assertAlmostEqual(mod.BOLTZ2_BIN_CENTERS[-1], 22.0, places=6)

        log_w = mod.generate_gaussian_log_w(15.96)
        self.assertEqual(len(log_w), 64)
        self.assertTrue(all(isinstance(v, float) and -50.0 <= v <= 0.0 for v in log_w))
        self.assertEqual(max(log_w), 0.0)
        peak_idx = log_w.index(0.0)
        closest_idx = min(range(64), key=lambda i: abs(mod.BOLTZ2_BIN_CENTERS[i] - 15.96))
        self.assertEqual(peak_idx, closest_idx)

        # Review Focus #3: strict [2.5, 21.5] A non-overflow bounds and nonfinite rejection
        for bad in (22.5, 21.51, 2.49, 1.5, float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                mod.generate_gaussian_log_w(bad)
        with self.assertRaises(ValueError):
            mod.generate_gaussian_log_w(12.0, sigma=0.0)

    def test_build_clause_document_noop_forward_reverse_and_baseline_relative_clamping(self) -> None:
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
            self.assertEqual(fwd["free_residues"], sorted(set(fwd["free_residues"])))
            core_set = set(mod.auth_ranges_to_token_indices(tcfg["core_auth_ranges"], tcfg["auth_to_spec_offset"]))
            self.assertEqual(set(fwd["free_residues"]) & core_set, set())
            self.assertEqual(len(fwd["clauses"]), len(tcfg["pairs"]))
            for clause in fwd["clauses"]:
                self.assertEqual(set(clause.keys()), {"op", "anchor", "partners", "log_w"})
                self.assertEqual(clause["op"], "pair")
                self.assertEqual(len(clause["partners"]), 1)
                self.assertEqual(len(clause["log_w"]), 64)

        # Baseline-relative clamping for TadA-8e
        tada = by_id["tada8e"]
        baseline_map = {(106, 139): 18.5, (104, 142): 6.0, (105, 138): 13.5}
        t_fwd = mod.build_clause_document(tada, "forward", baseline_cb_by_pair=baseline_map)
        t_rev = mod.build_clause_document(tada, "reverse", baseline_cb_by_pair=baseline_map)
        mod.validate_clause_document(t_fwd, tada, "forward")
        mod.validate_clause_document(t_rev, tada, "reverse")
        self.assertEqual(t_fwd["free_residues"], t_rev["free_residues"])
        # (106, 139) baseline 18.5 + 3.5 = 22.0 -> clamped to 20.5 A
        peak_fwd_0 = mod.BOLTZ2_BIN_CENTERS[t_fwd["clauses"][0]["log_w"].index(0.0)]
        self.assertAlmostEqual(peak_fwd_0, 20.5, delta=0.2)
        # (104, 142) baseline 6.0 - 2.5 = 3.5 -> clamped to 5.0 A
        peak_rev_1 = mod.BOLTZ2_BIN_CENTERS[t_rev["clauses"][1]["log_w"].index(0.0)]
        self.assertAlmostEqual(peak_rev_1, 5.0, delta=0.2)

    def test_committed_static_clauses_exist_validate_and_are_clean(self) -> None:
        mod = _load_wave3_module()
        manifest = mod.load_and_validate_manifest(MANIFEST_PATH, repo_root=REPO_ROOT)
        by_id = {t["id"]: t for t in manifest["targets"]}
        clauses_dir = STUDY_DIR / "clauses"

        expected_static = [
            ("tada8e", "forward"),
            ("tada8e", "noop"),
            ("tada8e", "reverse"),
            ("bclxl", "forward"),
            ("bclxl", "noop"),
            ("bclxl", "reverse"),
            ("ccr5", "forward"),
            ("ccr5", "noop"),
            ("ccr5", "reverse"),
        ]
        for tid, cond in expected_static:
            cpath = clauses_dir / f"{tid}_{cond}.json"
            self.assertTrue(cpath.is_file(), f"missing static clause file {cpath.name}")
            doc = json.loads(cpath.read_text(encoding="utf-8"))
            mod.validate_clause_document(doc, by_id[tid], cond)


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
) -> list[tuple[int, str, tuple[float, float, float], tuple[float, float, float]]]:
    """Generate deterministic non-collinear 3D backbone + C-beta coordinates with exact pair distances."""
    import math

    coords: dict[int, tuple[tuple[float, float, float], tuple[float, float, float]]] = {}
    for tok in range(seq_len):
        angle = tok * 0.45
        ca = (
            15.0 * math.cos(angle) + 0.2 * tok,
            15.0 * math.sin(angle),
            3.0 * math.sin(0.2 * tok) + (local_z_shift if tok in local_tokens else 0.0),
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

    out: list[tuple[int, str, tuple[float, float, float], tuple[float, float, float]]] = []
    for tok in range(seq_len):
        ca, cb = coords[tok]
        out.append((tok + 1, "ALA", ca, cb))
    return out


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
    cu_audit_path: Path,
    ranking_scores: list[float],
    first_loss: float,
    best_loss: float,
    data_root: Path,
) -> Path:
    raw_dir = raw_root / bundle_id
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "b0_sample_0.cif").write_bytes(baseline_cif_src.read_bytes())
    for idx, src in enumerate(sample_cif_srcs):
        (raw_dir / f"sample_{idx}.cif").write_bytes(src.read_bytes())
    (raw_dir / "edit.json").write_text(json.dumps(edit_doc, indent=2) + "\n", encoding="utf-8")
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
                "baseline_ranking_score": 0.88,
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


class Wave3KabschAndScorecardTests(unittest.TestCase):
    def test_kabsch_superpose_recovers_rotation_rejects_reflection_and_degenerate_inputs(self) -> None:
        import math

        mod = _load_wave3_module()
        pts = [
            (0.0, 0.0, 0.0),
            (3.2, 0.4, -0.7),
            (1.1, 4.5, 0.8),
            (-2.0, 1.8, 3.6),
            (2.4, -3.1, 2.2),
        ]
        # Known proper rotation (about Z by 60 deg then X by 35 deg) + translation
        cz, sz = math.cos(math.radians(60.0)), math.sin(math.radians(60.0))
        cx, sx = math.cos(math.radians(35.0)), math.sin(math.radians(35.0))
        t_vec = (12.5, -7.3, 4.1)
        ref = []
        for x, y, z in pts:
            x1, y1, z1 = cz * x - sz * y, sz * x + cz * y, z
            x2, y2, z2 = x1, cx * y1 - sx * z1, sx * y1 + cx * z1
            ref.append((x2 + t_vec[0], y2 + t_vec[1], z2 + t_vec[2]))

        R, mc, rc, rmsd = mod.kabsch_superpose(pts, ref)
        self.assertLess(rmsd, 1e-9)
        det = (
            R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1])
            - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0])
            + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])
        )
        self.assertAlmostEqual(det, 1.0, places=9)

        # Review Focus #2: chiral mirror reflection z -> -z must keep det(R) == +1 and rmsd > 0
        mirrored = [(x, y, -z) for (x, y, z) in pts]
        R_m, _, _, rmsd_m = mod.kabsch_superpose(pts, mirrored)
        det_m = (
            R_m[0][0] * (R_m[1][1] * R_m[2][2] - R_m[1][2] * R_m[2][1])
            - R_m[0][1] * (R_m[1][0] * R_m[2][2] - R_m[1][2] * R_m[2][0])
            + R_m[0][2] * (R_m[1][0] * R_m[2][1] - R_m[1][1] * R_m[2][0])
        )
        self.assertAlmostEqual(det_m, 1.0, places=9)
        self.assertGreater(rmsd_m, 0.5)

        # Degenerate inputs (< 3 points, mismatched lengths, NaN)
        with self.assertRaises(ValueError):
            mod.kabsch_superpose(pts[:2], ref[:2])
        with self.assertRaises(ValueError):
            mod.kabsch_superpose(pts[:4], ref[:3])
        with self.assertRaises(ValueError):
            mod.kabsch_superpose([(float("nan"), 0.0, 0.0)] + pts[1:], ref)

    def test_parse_mmcif_and_core_aligned_local_rmsd_handles_gaps_mutations_and_hinge_shift(self) -> None:
        mod = _load_wave3_module()
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            ref_cif = td / "ref.cif"
            cand_cif = td / "cand.cif"

            # Reference PDB chain C: auth 10..15 core (with gap at 13), auth 20..23 local (with GLY missing CB)
            ref_res = [
                (10, "ALA", (0.0, 0.0, 0.0), (0.0, 0.0, 1.5)),
                (11, "VAL", (3.8, 0.0, 0.0), (3.8, 0.0, 1.5)),
                (12, "LEU", (3.8, 3.8, 0.0), (3.8, 3.8, 1.5)),
                # auth 13 intentionally missing (disordered gap)
                (14, "ILE", (0.0, 3.8, 2.0), (0.0, 3.8, 3.5)),
                (15, "PHE", (2.0, 1.9, 3.0), (2.0, 1.9, 4.5)),
                (20, "GLY", (10.0, 0.0, 0.0), None),  # GLY falls back to CA
                (21, "ASP", (13.8, 0.0, 0.0), (13.8, 0.0, 1.5)),
                (22, "GLU", (13.8, 3.8, 0.0), (13.8, 3.8, 1.5)),
            ]
            # Candidate chain A with auth_to_spec_offset = +7, mutated residue name at auth 14 (ILE->VAL),
            # translated by (+10, -5, +2), and local region shifted by +5.0 A in Z
            offset = 7
            cand_res = [
                (10 + offset, "ALA", (10.0, -5.0, 2.0), (10.0, -5.0, 3.5)),
                (11 + offset, "VAL", (13.8, -5.0, 2.0), (13.8, -5.0, 3.5)),
                (12 + offset, "LEU", (13.8, -1.2, 2.0), (13.8, -1.2, 3.5)),
                (13 + offset, "SER", (12.0, -2.0, 2.0), (12.0, -2.0, 3.5)),  # extra residue absent in ref
                (14 + offset, "VAL", (10.0, -1.2, 4.0), (10.0, -1.2, 5.5)),  # point mutation vs ref
                (15 + offset, "PHE", (12.0, -3.1, 5.0), (12.0, -3.1, 6.5)),
                (20 + offset, "GLY", (20.0, -5.0, 7.0), None),  # +5.0 A Z hinge shift
                (21 + offset, "ASP", (23.8, -5.0, 7.0), (23.8, -5.0, 8.5)),
                (22 + offset, "GLU", (23.8, -1.2, 7.0), (23.8, -1.2, 8.5)),
            ]
            _write_synthetic_cif(ref_cif, chain="C", residues=ref_res)
            _write_synthetic_cif(cand_cif, chain="A", residues=cand_res)

            ref_ca, ref_cb = mod.parse_mmcif_ca_cb(ref_cif, "C")
            cand_ca, _ = mod.parse_mmcif_ca_cb(cand_cif, "A")
            self.assertEqual(ref_cb[20], ref_ca[20])  # GLY fallback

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

            # Too few matched core atoms (< 3) raises ValueError
            with self.assertRaises(ValueError):
                mod.core_aligned_local_rmsd(
                    cand_ca,
                    ref_ca,
                    core_auth_ids=[10, 11],
                    local_auth_ids=[20, 21],
                    auth_to_spec_offset=offset,
                )

            # Regression: non-_atom_site loop whose first data line starts with ';' (as in RCSB 1R2D.cif)
            semi_cif = td / "semi_loop.cif"
            semi_cif.write_text(
                "data_semi\n"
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
                "_atom_site.label_comp_id\n"
                "_atom_site.auth_seq_id\n"
                "_atom_site.auth_asym_id\n"
                "_atom_site.Cartn_x\n"
                "_atom_site.Cartn_y\n"
                "_atom_site.Cartn_z\n"
                "ATOM CA ALA 1 A 1.0 2.0 3.0\n",
                encoding="utf-8",
            )
            s_ca, _ = mod.parse_mmcif_ca_cb(semi_cif, "A")
            self.assertIn(1, s_ca)

    def _build_synthetic_workspace(
        self,
        td: Path,
        *,
        bclxl_near_holo: bool = False,
        oom_ccr5: bool = False,
        cu_delta: float = 2.5,
        sessions_clear_after: bool = True,
    ) -> tuple[Path, Path, Path, Path, Path]:
        import hashlib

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

            # Build experimental primary & secondary PDB CIFs and pin their synthetic digests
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

            # Baseline pair distances
            if tid == "tada8e":
                base_pairs = {(p["token_i"], p["token_j"]): float(p["primary_cb_angstrom"]) for p in tcfg["pairs"]}
                fwd_pairs = {k: v + 3.0 for k, v in base_pairs.items()}
                rev_pairs = {k: v - 2.0 for k, v in base_pairs.items()}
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
                        # Mirror real TalkFold where b0_sample_0.cif matches best_sample_idx (e.g. idx=1 on tada8e)
                        if tid == "tada8e" and s_idx == 0:
                            _write_synthetic_cif(
                                scif,
                                chain="A",
                                residues=_build_synthetic_target_coords(
                                    seq_len,
                                    pair_overrides=base_pairs,
                                    local_tokens=local_tokens,
                                    local_z_shift=1.2,
                                ),
                            )
                        else:
                            scif.write_bytes(base_cif.read_bytes())
                    else:
                        jitter = (s_idx - 1) * 0.1
                        adj_pairs = {k: v + jitter for k, v in pairs_map.items()}
                        _write_synthetic_cif(
                            scif,
                            chain="A",
                            residues=_build_synthetic_target_coords(
                                seq_len,
                                pair_overrides=adj_pairs,
                                local_tokens=local_tokens,
                                local_z_shift=z_shift,
                            ),
                        )
                    sample_cifs.append(scif)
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
                    ranking_scores=[0.88, 0.89, 0.87],
                    first_loss=0.0 if cond == "noop" else 4.2,
                    best_loss=0.0 if cond == "noop" else 1.1,
                    data_root=data_root,
                )
        syn_manifest_path = td / "wave3_manifest_syn.json"
        syn_manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return syn_manifest_path, data_root, bundles_root, pdb_refs_dir, cu_audit_path

    def test_synthetic_scorecard_build_verify_and_review_focus_4_5(self) -> None:
        mod = _load_wave3_module()

        # 1. Clean 3-target build + verify round-trip
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td)
            sc = mod.build_scorecard(
                syn_manifest,
                bundles_root=bundles_root,
                pdb_refs_dir=pdb_refs_dir,
                cu_audit_path=cu_audit_path,
            )
            self.assertEqual(sc["schema_version"], "colab-wave3-talkfold-scorecard/1")
            self.assertEqual(sc["evidence_tier"], "in_silico_or_synthetic_only")
            self.assertIs(sc["confirmatory_claim_allowed"], False)
            self.assertIs(sc["clinical_or_cosmetic_intervention_authorized"], False)
            for t in sc["targets"]:
                self.assertEqual(t["status"], "completed")
                self.assertEqual(t["checks"]["noop_invariance"], "pass")
                self.assertEqual(t["checks"]["forward_steering"], "pass")
                self.assertEqual(t["checks"]["bidirectional_separation"], "pass")
                self.assertEqual(t["checks"]["core_preservation"], "pass")

            sc_path = td / "wave3_scorecard.json"
            sc_path.write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")
            ver = mod.verify_scorecard(sc_path, manifest_path=syn_manifest, bundles_root=bundles_root)
            self.assertTrue(ver["verified"])

            # CLI verify accepts positional scorecard path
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

            # Review Focus #5a: Tamper one .cif in a bundle -> build & verify both fail closed
            tamper_cif = bundles_root / "2026-12-31-w3-tada8e-forward" / "sample_0.cif"
            tamper_cif.write_text(tamper_cif.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.build_scorecard(
                    syn_manifest,
                    bundles_root=bundles_root,
                    pdb_refs_dir=pdb_refs_dir,
                    cu_audit_path=cu_audit_path,
                )
            with self.assertRaises(ValueError):
                mod.verify_scorecard(sc_path, manifest_path=syn_manifest, bundles_root=bundles_root)

        # 2. Review Focus #4: partial oom_on_t4 & baseline_already_near_target ceiling effect
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(
                td,
                bclxl_near_holo=True,
                oom_ccr5=True,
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
            sc_path = td / "wave3_scorecard_oom.json"
            sc_path.write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")
            self.assertTrue(mod.verify_scorecard(sc_path, manifest_path=syn_manifest)["verified"])

        # 3. Review Focus #5b: CU > 15.0, sessions_clear_after == False, symlink, host path
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td, cu_delta=15.01)
            with self.assertRaisesRegex(ValueError, "cu_delta|ceiling"):
                mod.build_scorecard(
                    syn_manifest,
                    bundles_root=bundles_root,
                    pdb_refs_dir=pdb_refs_dir,
                    cu_audit_path=cu_audit_path,
                )

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(
                td,
                cu_delta=1.0,
                sessions_clear_after=False,
            )
            with self.assertRaisesRegex(ValueError, "sessions_clear_after"):
                mod.build_scorecard(
                    syn_manifest,
                    bundles_root=bundles_root,
                    pdb_refs_dir=pdb_refs_dir,
                    cu_audit_path=cu_audit_path,
                )

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            syn_manifest, _, bundles_root, pdb_refs_dir, cu_audit_path = self._build_synthetic_workspace(td)
            real_pdb = pdb_refs_dir / "6VPC.cif"
            alt_pdb = td / "real_6VPC.cif"
            alt_pdb.write_bytes(real_pdb.read_bytes())
            real_pdb.unlink()
            real_pdb.symlink_to(alt_pdb)
            with self.assertRaisesRegex(ValueError, "symlink"):
                mod.build_scorecard(
                    syn_manifest,
                    bundles_root=bundles_root,
                    pdb_refs_dir=pdb_refs_dir,
                    cu_audit_path=cu_audit_path,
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
        self.assertEqual(sc["cu_budget"]["sessions_clear_after"], True)
        self.assertEqual(sc["evidence_tier"], "in_silico_or_synthetic_only")
        self.assertIs(sc["confirmatory_claim_allowed"], False)
        self.assertIs(sc["clinical_or_cosmetic_intervention_authorized"], False)
        self.assertEqual(sc["scientific_review"], "not_established_by_this_tool")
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
