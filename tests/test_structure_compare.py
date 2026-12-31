from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import structure_compare as tool

try:
    import Bio  # noqa: F401
except ImportError:
    HAS_BIOPYTHON = False
else:
    HAS_BIOPYTHON = True

try:
    import rdkit  # noqa: F401
except ImportError:
    HAS_RDKIT = False
else:
    HAS_RDKIT = True


def pdb_chain(chain: str, names: list[str], *, shift: float = 0, missing_ca: int = -1) -> str:
    points = [(0, 0, 0), (1, 2, 0), (2, 1, 3), (4, 0, 2)]
    lines = []
    for index, (name, (x, y, z)) in enumerate(zip(names, points), start=1):
        if index == missing_ca:
            continue
        lines.append(f"ATOM  {index:5d}  CA  {name:3s} {chain}{index:4d}    "
                     f"{x + shift:8.3f}{y:8.3f}{z:8.3f}{1.0:6.2f}{20.0:6.2f}           C\n")
    return "".join(lines) + "TER\n"


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.run = self.root / "run"
        (self.run / "outputs").mkdir(parents=True)
        self.candidate = self.run / "outputs" / "candidate.pdb"
        self.candidate.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"]))
        self.manifest = self.run / "manifest.json"
        self.record = {"path": "outputs/candidate.pdb", "bytes": self.candidate.stat().st_size,
                       "sha256": tool.sha256_file(self.candidate)}
        self.output_field = "output_files"
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self):
        self.manifest.write_text(json.dumps({self.output_field: [self.record]}))

    def test_manifest_checks_selected_artifact_hash_and_bytes(self):
        for field in ("output_files", "files", "outputs"):
            with self.subTest(field=field):
                self.output_field = field
                self.write_manifest()
                result = tool.verify_manifest(self.manifest, self.candidate)
                self.assertEqual(result["outputs_verified"], 1)
                self.assertEqual(result["output_field"], field)
        self.candidate.write_text(self.candidate.read_text() + "REMARK tampered\n")
        with self.assertRaisesRegex(ValueError, "byte count differs"):
            tool.verify_manifest(self.manifest, self.candidate)
        self.record["bytes"] = self.candidate.stat().st_size
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
            tool.verify_manifest(self.manifest, self.candidate)

    def test_manifest_rejects_escape_and_unlisted_candidate(self):
        outside = self.root / "outside.pdb"
        outside.write_text("outside")
        with self.assertRaisesRegex(ValueError, "inside the manifest"):
            tool.verify_manifest(self.manifest, outside)
        self.record["path"] = "../outside.pdb"
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "relative to the run"):
            tool.verify_manifest(self.manifest, self.candidate)
        self.record["path"] = "outputs/other.pdb"
        (self.run / "outputs" / "other.pdb").write_bytes(self.candidate.read_bytes())
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "not listed"):
            tool.verify_manifest(self.manifest, self.candidate)

    def test_verify_manifest_accepts_boltz2_structures_key(self):
        boltz_manifest = self.run / "boltz2-manifest.json"
        boltz_manifest.write_text(
            json.dumps({"structures": [self.record]}),
            encoding="utf-8",
        )
        info = tool.verify_manifest(boltz_manifest, self.candidate)
        self.assertEqual(info["outputs_verified"], 1)

    def test_verify_manifest_optional_candidate_and_cross_platform_paths(self):
        info = tool.verify_manifest(self.manifest)
        self.assertEqual(info["outputs_verified"], 1)
        self.assertEqual(info["output_field"], "output_files")
        self.assertEqual(Path(info["manifest_path"]).resolve(), self.manifest.resolve())

        for bad_path in ("/etc/passwd", "C:outputs/candidate.pdb", "outputs/candidate.pdb:ads", "outputs\\candidate.pdb"):
            with self.subTest(bad_path=bad_path):
                bad_manifest = self.run / "bad-path-manifest.json"
                bad_manifest.write_text(
                    json.dumps({"files": [{**self.record, "path": bad_path}]}),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ValueError, "relative to the run"):
                    tool.verify_manifest(bad_manifest)

        bool_bytes_manifest = self.run / "bool-bytes.json"
        bool_bytes_manifest.write_text(
            json.dumps({"files": [{**self.record, "bytes": True}]}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "byte count differs"):
            tool.verify_manifest(bool_bytes_manifest)

        dup_manifest = self.run / "dup-manifest.json"
        dup_manifest.write_text(
            json.dumps({"files": [self.record, {**self.record, "path": "outputs/./candidate.pdb"}]}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            tool.verify_manifest(dup_manifest)

    def test_inject_default_mmcif_occupancy_handles_wrapped_quoted_kv_and_same_line(self):
        basic = (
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
        patched = tool._inject_default_mmcif_occupancy(basic)
        self.assertIn("\n_atom_site.occupancy\n", patched)
        self.assertIn("ATOM 1.0 1 1.00", patched)
        self.assertIn("HETATM 2.0 2 1.00", patched)
        self.assertIn("_entity.id\n1\n", patched)
        self.assertEqual(tool._inject_default_mmcif_occupancy(patched), patched)

        wrapped = (
            "data_complex\r\n"
            "loop_\r\n"
            "# comment before headers\r\n"
            "_atom_site.group_PDB\r\n"
            "_atom_site.label_atom_id\r\n"
            "_atom_site.Cartn_x\r\n"
            "_atom_site.Cartn_y # header comment\r\n"
            "ATOM 'O4''\r\n"
            "1.0 2.0\r\n"
            'ATOM "CA 1" 3.0 4.0 # inline comment\r\n'
            "#\r\n"
            "loop_\r\n"
            "_entity.id\r\n"
            "1\r\n"
        )
        patched_w = tool._inject_default_mmcif_occupancy(wrapped)
        self.assertIn("ATOM 'O4''\r\n1.0 2.0 1.00\r\n", patched_w)
        self.assertIn('ATOM "CA 1" 3.0 4.0 1.00 # inline comment\r\n', patched_w)
        self.assertIn("_atom_site.Cartn_y # header comment\r\n_atom_site.occupancy\r\n", patched_w)
        self.assertEqual(tool._inject_default_mmcif_occupancy(patched_w), patched_w)

        # Same-line header + first data token
        same_line = "data_sl\nloop_\n_atom_site.group_PDB _atom_site.id ATOM 1\nATOM 2\n"
        patched_sl = tool._inject_default_mmcif_occupancy(same_line)
        self.assertEqual(
            patched_sl,
            "data_sl\nloop_\n_atom_site.group_PDB _atom_site.id _atom_site.occupancy ATOM 1 1.00\nATOM 2 1.00\n",
        )
        self.assertEqual(tool._inject_default_mmcif_occupancy(patched_sl), patched_sl)

        # Single-row non-loop _atom_site KV block, including same-line following loop_
        kv = "data_one\n_atom_site.group_PDB ATOM\n_atom_site.id 1\n"
        kv_patched = tool._inject_default_mmcif_occupancy(kv)
        self.assertIn("_atom_site.occupancy 1.00", kv_patched)
        self.assertEqual(tool._inject_default_mmcif_occupancy(kv_patched), kv_patched)

        kv_same_line = "data_two\n_atom_site.group_PDB ATOM _atom_site.id 1 loop_\n_entity.id\n1\n"
        kv_sl_patched = tool._inject_default_mmcif_occupancy(kv_same_line)
        self.assertEqual(
            kv_sl_patched,
            "data_two\n_atom_site.group_PDB ATOM _atom_site.id 1 _atom_site.occupancy 1.00 loop_\n_entity.id\n1\n",
        )

        # Truncated/malformed final row must be left unpatched so parser fails closed
        malformed = "data_bad\nloop_\n_atom_site.group_PDB\n_atom_site.id\nATOM 1\nATOM\n"
        self.assertEqual(tool._inject_default_mmcif_occupancy(malformed), malformed)

        # Unclosed-quote ReDoS regression: must finish in linear time and return text unmodified (fail closed).
        redos_payload = "data_redos\n_x.a " + ("'a " * 4000) + "\nloop_\n_atom_site.id\n1\n"
        t0 = time.monotonic()
        res_redos = tool._inject_default_mmcif_occupancy(redos_payload)
        elapsed_redos = time.monotonic() - t0
        self.assertLess(elapsed_redos, 0.5, f"Unclosed-quote scan regressed ({elapsed_redos:.2f}s)")
        self.assertEqual(res_redos, redos_payload)

        # Semicolon multi-line text field must also scan in linear time.
        semi_payload = (
            "data_semi\n_entity.details\n;\n"
            + ("A" * 500 + "\n") * 200
            + ";\nloop_\n_atom_site.group_PDB\n_atom_site.id\nATOM 1\n"
        )
        t1 = time.monotonic()
        semi_patched = tool._inject_default_mmcif_occupancy(semi_payload)
        self.assertLess(time.monotonic() - t1, 0.5)
        self.assertIn("_atom_site.occupancy\n", semi_patched)
        self.assertIn("ATOM 1 1.00", semi_patched)

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython is installed in the workbench image")
    def test_compare_mmcif_missing_occupancy_preserves_manifest_sha_and_flags_fallback(self):
        def _make_cif(include_occupancy: bool, include_x: bool = True, shift: float = 0.0) -> str:
            points = [(0.0, 0.0, 0.0), (1.0, 2.0, 0.0), (2.0, 1.0, 3.0), (4.0, 0.0, 2.0)]
            names = ["ALA", "GLY", "SER", "THR"]
            headers = [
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
            ]
            if include_x:
                headers.append("_atom_site.Cartn_x")
            headers.extend(["_atom_site.Cartn_y", "_atom_site.Cartn_z"])
            if include_occupancy:
                headers.append("_atom_site.occupancy")
            headers.extend([
                "_atom_site.B_iso_or_equiv",
                "_atom_site.auth_seq_id",
                "_atom_site.auth_comp_id",
                "_atom_site.auth_asym_id",
                "_atom_site.auth_atom_id",
                "_atom_site.pdbx_PDB_model_num",
            ])
            rows = []
            for idx, (resname, (x, y, z)) in enumerate(zip(names, points), start=1):
                vals = ["ATOM", str(idx), "C", "CA", ".", resname, "A", "1", str(idx), "?"]
                if include_x:
                    vals.append(f"{x + shift:.3f}")
                vals.extend([f"{y:.3f}", f"{z:.3f}"])
                if include_occupancy:
                    vals.append("1.00")
                vals.extend(["20.00", str(idx), resname, "A", "CA", "1"])
                rows.append(" ".join(vals))
            return "data_test\nloop_\n" + "\n".join(headers) + "\n" + "\n".join(rows) + "\n"

        ref_cif = self.root / "ref.cif"
        ref_cif.write_text(_make_cif(include_occupancy=True), encoding="utf-8")
        cand_cif = self.run / "outputs" / "of3_no_occ.cif"
        cand_cif.write_text(_make_cif(include_occupancy=False, shift=5.0), encoding="utf-8")
        orig_sha = tool.sha256_file(cand_cif)
        cif_manifest = self.run / "cif-manifest.json"
        cif_manifest.write_text(
            json.dumps({
                "files": [{
                    "path": "outputs/of3_no_occ.cif",
                    "bytes": cand_cif.stat().st_size,
                    "sha256": orig_sha,
                }]
            }),
            encoding="utf-8",
        )
        report = tool.compare(ref_cif, cand_cif, manifest_path=cif_manifest)
        self.assertAlmostEqual(report["alignment"]["ca_rmsd_angstrom"], 0.0, places=3)
        self.assertTrue(report["candidate"].get("occupancy_default_injected"))
        self.assertNotIn("occupancy_default_injected", report["reference"])
        self.assertEqual(tool.sha256_file(cand_cif), orig_sha)
        self.assertEqual(report["manifest"]["outputs_verified"], 1)

        # Unrelated missing column (_atom_site.Cartn_x) must still fail closed with KeyError.
        broken_cif = self.root / "broken.cif"
        broken_cif.write_text(_make_cif(include_occupancy=True, include_x=False), encoding="utf-8")
        with self.assertRaises(KeyError):
            tool.compare(ref_cif, broken_cif)

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython is installed in the workbench image")
    def test_rigid_translation_and_hash_linked_report(self):
        reference = self.root / "reference.pdb"
        reference.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"]))
        self.candidate.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"], shift=10))
        self.record["sha256"] = tool.sha256_file(self.candidate)
        self.record["bytes"] = self.candidate.stat().st_size
        self.write_manifest()
        report = tool.compare(reference, self.candidate, manifest_path=self.manifest)
        self.assertEqual(report["alignment"]["matched_ca_atoms"], 4)
        self.assertEqual(report["alignment"]["sequence_identity"], 1)
        self.assertAlmostEqual(report["alignment"]["ca_rmsd_angstrom"], 0, places=3)
        self.assertEqual(report["candidate"]["sha256"], hashlib.sha256(self.candidate.read_bytes()).hexdigest())
        self.assertEqual(report["manifest"]["outputs_verified"], 1)

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython is installed in the workbench image")
    def test_rejects_mismatch_low_ca_coverage_and_ambiguous_chains(self):
        reference = self.root / "reference.pdb"
        reference.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"]))
        self.candidate.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "VAL"]))
        with self.assertRaisesRegex(ValueError, "identity=0.7500"):
            tool.compare(reference, self.candidate)
        self.candidate.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"], missing_ca=4))
        with self.assertRaisesRegex(ValueError, "coverage"):
            tool.compare(reference, self.candidate)
        self.candidate.write_text(pdb_chain("A", ["ALA", "GLY", "SER", "THR"]) +
                                  pdb_chain("B", ["ALA", "GLY", "SER", "THR"]))
        with self.assertRaisesRegex(ValueError, "choose a chain explicitly"):
            tool.compare(reference, self.candidate)
        report = tool.compare(reference, self.candidate, candidate_chain="B")
        self.assertEqual(report["candidate"]["chain"], "B")

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython is installed in the workbench image")
    def test_partner_pose_and_ca_contact_recovery_use_receptor_frame(self):
        names = ["ALA", "GLY", "SER", "THR"]
        reference = self.root / "complex_reference.pdb"
        candidate = self.root / "complex_candidate.pdb"
        reference.write_text(pdb_chain("A", names) + pdb_chain("B", names))
        candidate.write_text(pdb_chain("A", names) + pdb_chain("B", names, shift=30))
        report = tool.compare(reference, candidate, reference_chain="A", candidate_chain="A",
                              reference_partner_chain="B", candidate_partner_chain="B")
        self.assertAlmostEqual(report["alignment"]["ca_rmsd_angstrom"], 0, places=3)
        self.assertAlmostEqual(report["partner"]["intrinsic_ca_rmsd_angstrom"], 0, places=3)
        self.assertAlmostEqual(report["partner"]["pose_ca_rmsd_angstrom"], 30, places=3)
        self.assertEqual(report["partner"]["ca_contacts"]["reference_count"], 16)
        self.assertEqual(report["partner"]["ca_contacts"]["recovered_count"], 0)
        self.assertEqual(report["partner"]["ca_contacts"]["recall"], 0)
        candidate.write_text(reference.read_text())
        perfect = tool.compare(reference, candidate, reference_chain="A", candidate_chain="A",
                               reference_partner_chain="B", candidate_partner_chain="B")
        self.assertAlmostEqual(perfect["partner"]["pose_ca_rmsd_angstrom"], 0, places=3)
        self.assertEqual(perfect["partner"]["ca_contacts"]["recall"], 1)

    @unittest.skipUnless(HAS_BIOPYTHON, "Biopython is installed in the workbench image")
    def test_ligand_rmsd_in_receptor_frame_rigid_translation_disambiguation_and_fallbacks(self):
        def _ligand_block(
            resname: str,
            chain: str,
            resseq: int,
            coords: list[tuple[str, str, float, float, float]],
            *,
            start_serial: int = 100,
        ) -> str:
            lines = []
            for offset, (aname, elem, x, y, z) in enumerate(coords):
                lines.append(
                    f"HETATM{start_serial + offset:5d} {aname:<4s} {resname:3s} {chain}{resseq:4d}    "
                    f"{x:8.3f}{y:8.3f}{z:8.3f}{1.0:6.2f}{20.0:6.2f}          {elem:>2s}\n"
                )
            return "".join(lines)

        # Planar benzene-like 6-carbon ring near receptor CA centroid (~(1.75, 0.75, 1.25))
        ring = [
            ("C1", "C", 2.000, 1.000, 1.000),
            ("C2", "C", 3.400, 1.000, 1.000),
            ("C3", "C", 4.100, 2.212, 1.000),
            ("C4", "C", 3.400, 3.425, 1.000),
            ("C5", "C", 2.000, 3.425, 1.000),
            ("C6", "C", 1.300, 2.212, 1.000),
        ]
        far_ring = [(n, e, x + 40.0, y, z) for n, e, x, y, z in ring]
        water = "HETATM  300  O   HOH W   1      2.000   1.000   1.000  1.00 20.00           O\n"
        names = ["ALA", "GLY", "SER", "THR"]

        ref_pdb = self.root / "lig_ref.pdb"
        ref_pdb.write_text(
            pdb_chain("A", names)
            + _ligand_block("B49", "B", 1, far_ring, start_serial=50)
            + _ligand_block("B49", "C", 2, ring, start_serial=100)
            + water
            + "END\n",
            encoding="utf-8",
        )

        # 1. Rigid shift of both receptor and ligand (+10 on X), with a distant distractor ligand listed FIRST
        cand_rigid = self.root / "lig_cand_rigid.pdb"
        shifted_ring = [(n, e, x + 10.0, y, z) for n, e, x, y, z in ring]
        shifted_far = [(n, e, x + 60.0, y, z) for n, e, x, y, z in ring]
        cand_rigid.write_text(
            pdb_chain("A", names, shift=10.0)
            + _ligand_block("LIG", "X", 1, shifted_far, start_serial=50)
            + _ligand_block("LIG", "Y", 2, shifted_ring, start_serial=100)
            + "END\n",
            encoding="utf-8",
        )
        res_rigid = tool.compute_ligand_rmsd_in_receptor_frame(
            ref_pdb, cand_rigid, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertEqual(res_rigid["status"], "computed")
        self.assertEqual(res_rigid["reference_ligand_chain"], "C")
        self.assertEqual(res_rigid["predicted_ligand_chain"], "Y")
        self.assertAlmostEqual(res_rigid["atom_name_heavy_rmsd_angstrom"], 0.0, places=3)
        self.assertAlmostEqual(res_rigid["centroid_distance_angstrom"], 0.0, places=3)

        # Integrated compare(..., ligand_ccd="B49") shares structures & matches standalone wrapper
        comp_with_lig = tool.compare(
            ref_pdb, cand_rigid, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertIn("ligand", comp_with_lig)
        self.assertAlmostEqual(comp_with_lig["ligand"]["atom_name_heavy_rmsd_angstrom"], 0.0, places=3)

        # 2. Ligand-only translation (+4 on Y): proves NO ligand re-fitting!
        cand_moved = self.root / "lig_cand_moved.pdb"
        moved_ring = [(n, e, x + 10.0, y + 4.0, z) for n, e, x, y, z in ring]
        cand_moved.write_text(
            pdb_chain("A", names, shift=10.0)
            + _ligand_block("B49", "B", 1, moved_ring, start_serial=100)
            + "END\n",
            encoding="utf-8",
        )
        with mock.patch.dict(sys.modules, {"rdkit": None}):
            res_moved = tool.compute_ligand_rmsd_in_receptor_frame(
                ref_pdb, cand_moved, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
            )
        self.assertAlmostEqual(res_moved["atom_name_heavy_rmsd_angstrom"], 4.0, places=3)
        self.assertAlmostEqual(res_moved["centroid_distance_angstrom"], 4.0, places=3)
        self.assertIsNone(res_moved["symmetry_aware_heavy_rmsd_angstrom"])
        self.assertIn("symmetry_error", res_moved)

        # 3. Missing reference & missing predicted ligand statuses
        no_lig_pdb = self.root / "no_lig.pdb"
        no_lig_pdb.write_text(pdb_chain("A", names) + "END\n", encoding="utf-8")
        res_no_ref = tool.compute_ligand_rmsd_in_receptor_frame(
            no_lig_pdb, cand_rigid, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertEqual(res_no_ref["status"], "reference_ligand_not_found")
        res_no_pred = tool.compute_ligand_rmsd_in_receptor_frame(
            ref_pdb, no_lig_pdb, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertEqual(res_no_pred["status"], "predicted_ligand_not_found")

    @unittest.skipUnless(HAS_BIOPYTHON and HAS_RDKIT, "Biopython and RDKit are installed in the research image")
    def test_ligand_rmsd_symmetry_aware_handles_swapped_ring_atom_names(self):
        ring = [
            ("C1", "C", 2.000, 1.000, 1.000),
            ("C2", "C", 3.400, 1.000, 1.000),
            ("C3", "C", 4.100, 2.212, 1.000),
            ("C4", "C", 3.400, 3.425, 1.000),
            ("C5", "C", 2.000, 3.425, 1.000),
            ("C6", "C", 1.300, 2.212, 1.000),
        ]
        # Permute coordinates 180 deg across the ring while keeping atom names & residue indices fixed:
        # identity index map has >2.7 A RMSD, so only genuine RDKit symmetry automorphism matching reaches ~0.0 A.
        swapped = [(n, e, *ring[(i + 3) % 6][2:]) for i, (n, e, *_) in enumerate(ring)]
        shifted_swapped = [(n, e, x, y + 4.0, z) for n, e, x, y, z in swapped]
        names = ["ALA", "GLY", "SER", "THR"]

        def _fmt(atoms: list[tuple[str, str, float, float, float]]) -> str:
            return "".join(
                f"HETATM{100 + i:5d} {n:<4s} B49 B   1    {x:8.3f}{y:8.3f}{z:8.3f}{1.0:6.2f}{20.0:6.2f}          {e:>2s}\n"
                for i, (n, e, x, y, z) in enumerate(atoms)
            )

        ref_pdb = self.root / "sym_ref.pdb"
        cand_pdb = self.root / "sym_cand.pdb"
        cand_shifted_pdb = self.root / "sym_cand_shifted.pdb"
        ref_pdb.write_text(pdb_chain("A", names) + _fmt(ring) + "END\n", encoding="utf-8")
        cand_pdb.write_text(pdb_chain("A", names) + _fmt(swapped) + "END\n", encoding="utf-8")
        cand_shifted_pdb.write_text(pdb_chain("A", names) + _fmt(shifted_swapped) + "END\n", encoding="utf-8")

        res = tool.compute_ligand_rmsd_in_receptor_frame(
            ref_pdb, cand_pdb, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertGreater(res["atom_name_heavy_rmsd_angstrom"], 2.0)
        self.assertLess(res["symmetry_aware_heavy_rmsd_angstrom"], 0.05)
        self.assertLess(res["symmetry_aware_heavy_rmsd_angstrom"], res["atom_name_heavy_rmsd_angstrom"])

        # Shifted candidate proves in-place receptor-frame symmetry RMSD (CalcRMS, NOT ligand-fitting GetBestRMS)
        res_shifted = tool.compute_ligand_rmsd_in_receptor_frame(
            ref_pdb, cand_shifted_pdb, reference_chain="A", candidate_chain="A", ligand_ccd="B49"
        )
        self.assertAlmostEqual(res_shifted["symmetry_aware_heavy_rmsd_angstrom"], 4.0, places=2)


if __name__ == "__main__":
    unittest.main()
