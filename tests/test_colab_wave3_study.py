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


if __name__ == "__main__":
    unittest.main()
