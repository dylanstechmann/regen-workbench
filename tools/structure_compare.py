#!/usr/bin/env python3
"""Compare protein chains in local PDB/mmCIF files with hash-linked evidence."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any


MAX_STRUCTURE_BYTES = 50 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_CHAIN_RESIDUES = 3000
MAX_CONTACT_PAIRS = 2_000_000

# Strictly O(n) single-pass STAR/mmCIF token scanner (zero nested-quantifier backtracking).
# Quoted strings cannot cross newlines per STAR/mmCIF grammar; unclosed quotes match
# `badquote` in one step so `_inject_default_mmcif_occupancy` aborts unmodified.
_MMCIF_TOKEN_RE = re.compile(
    r"(?P<bare>[^ \t\r\n#'\";][^ \t\r\n]*)"
    r"|(?P<comment>#[^\r\n]*)"
    r"|(?P<semi>(?:(?<=\n)|\A);[^\n]*(?:\n(?!;)[^\n]*)*(?:\n;|\Z))"
    r"|(?P<squote>'[^'\r\n]*(?:'(?![ \t\r\n]|\Z)[^'\r\n]*)*'(?=[ \t\r\n]|\Z))"
    r'|(?P<dquote>"[^"\r\n]*(?:"(?![ \t\r\n]|\Z)[^"\r\n]*)*"(?=[ \t\r\n]|\Z))'
    r"|(?P<badquote>['\"][^\r\n]*)"
    r"|(?P<bare2>[^\s]+)"
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _input_file(path: Path, suffixes: set[str], max_bytes: int) -> Path:
    resolved = path.resolve(strict=True)
    if not resolved.is_file() or resolved.suffix.lower() not in suffixes:
        raise ValueError(f"expected a regular {', '.join(sorted(suffixes))} file: {path}")
    size = resolved.stat().st_size
    if size == 0 or size > max_bytes:
        raise ValueError(f"input must be between 1 and {max_bytes} bytes: {path}")
    return resolved


def _is_safe_manifest_relpath(relative: str) -> bool:
    if not relative or "\x00" in relative or "\\" in relative or ":" in relative:
        return False
    posix = PurePosixPath(relative)
    win = PureWindowsPath(relative)
    if posix.is_absolute() or win.is_absolute() or bool(win.drive):
        return False
    return ".." not in posix.parts


def verify_manifest(manifest_path: Path, candidate: Path | None = None) -> dict[str, Any]:
    """Check every declared output, confined to the manifest's run directory.

    When ``candidate`` is provided, also verify that ``candidate`` resolves
    inside the manifest's run directory and appears in the declared output list.
    """
    manifest = _input_file(manifest_path, {".json"}, MAX_MANIFEST_BYTES)
    run_dir = manifest.parent.resolve(strict=True)
    resolved_candidate: Path | None = None
    if candidate is not None:
        resolved_candidate = candidate.resolve(strict=True)
        if not resolved_candidate.is_relative_to(run_dir):
            raise ValueError("candidate must be inside the manifest's run directory")
    contents = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(contents, dict):
        raise ValueError("manifest must be a JSON object")
    fields = [name for name in ("output_files", "files", "outputs", "structures") if name in contents]
    if len(fields) != 1:
        raise ValueError("manifest must declare exactly one output hash list")
    files = contents[fields[0]]
    if not isinstance(files, list) or not files:
        raise ValueError("manifest output hash list must be non-empty")
    checked: set[Path] = set()
    for entry in files:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("each manifest output entry needs a relative path")
        relative = entry["path"]
        if not _is_safe_manifest_relpath(relative):
            raise ValueError("manifest output path must be relative to the run directory")
        output = (run_dir / relative).resolve(strict=True)
        if not output.is_relative_to(run_dir) or not output.is_file():
            raise ValueError("manifest output must resolve to a file inside the run directory")
        if output in checked:
            raise ValueError("manifest contains a duplicate output path")
        checked.add(output)
        digest = entry.get("sha256")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError(f"manifest output lacks a SHA-256 digest: {relative}")
        size = output.stat().st_size
        if size > MAX_STRUCTURE_BYTES:
            raise ValueError(f"manifest output exceeds the 50 MiB limit: {relative}")
        if "bytes" in entry and (type(entry["bytes"]) is not int or entry["bytes"] != size):
            raise ValueError(f"manifest output byte count differs: {relative}")
        if sha256_file(output) != digest:
            raise ValueError(f"manifest output SHA-256 differs: {relative}")
    if resolved_candidate is not None and resolved_candidate not in checked:
        raise ValueError("candidate is not listed among the manifest outputs")
    return {
        "manifest_path": str(manifest),
        "sha256": sha256_file(manifest),
        "output_field": fields[0],
        "outputs_verified": len(checked),
    }


def _is_mmcif_loop_terminator(raw: str, is_bare: bool) -> bool:
    if not is_bare:
        return False
    first = raw[0]
    if first == "_":
        return True
    if first not in "lLsSgGdD":
        return False
    low = raw.lower()
    return low in {"loop_", "stop_", "global_"} or low.startswith(("data_", "save_"))


def _line_insert_pos(text: str, offset: int) -> int:
    nl_pos = text.find("\n", offset)
    if nl_pos == -1:
        return len(text)
    return nl_pos - 1 if (nl_pos > 0 and text[nl_pos - 1] == "\r") else nl_pos


def _inject_default_mmcif_occupancy(text: str) -> str:
    """Add a default ``_atom_site.occupancy`` (1.00) column in-memory when omitted.

    OpenFold3 >=0.5.0 (biotite >=2.0) writes valid mmCIF files without the
    optional ``_atom_site.occupancy`` column, which Biopython's ``MMCIFParser``
    expects. Streams STAR/mmCIF regex matches in O(n) time and bounded memory so
    wrapped multi-line rows, same-line headers/data, quoted atom names, inline
    comments, and non-loop key-value blocks stay valid. On malformed/unclosed
    quotes, returns ``text`` unmodified so the parser fails closed. On-disk files
    and their SHA-256 digests are never modified.
    """
    nl = "\r\n" if "\r\n" in text else "\n"
    edits: list[tuple[int, str]] = []
    match_iter = _MMCIF_TOKEN_RE.finditer(text)

    def _next_match() -> re.Match[str] | None:
        for match in match_iter:
            if match.lastgroup != "comment":
                return match
        return None

    tok = _next_match()
    if tok is None:
        return text

    # Track single-row (non-loop) _atom_site.* key-value pairs per data_ block.
    kv_has_atom_site = False
    kv_has_occ = False
    kv_last_end = 0

    def _flush_kv_block(next_start: int | None) -> None:
        nonlocal kv_has_atom_site, kv_has_occ, kv_last_end
        if kv_has_atom_site and not kv_has_occ:
            line_end = _line_insert_pos(text, kv_last_end)
            if next_start is not None and next_start < line_end:
                edits.append((kv_last_end, " _atom_site.occupancy 1.00"))
            else:
                edits.append((line_end, f"{nl}_atom_site.occupancy 1.00"))
        kv_has_atom_site = False
        kv_has_occ = False
        kv_last_end = 0

    while tok is not None:
        kind = tok.lastgroup
        if kind == "badquote":
            return text
        is_bare = kind in {"bare", "bare2"}
        raw = tok.group(0)
        first = raw[0]

        if is_bare and first in "dD" and raw[:5].lower() == "data_":
            _flush_kv_block(tok.start())
            tok = _next_match()
            continue

        if is_bare and first in "lL" and len(raw) == 5 and raw.lower() == "loop_":
            _flush_kv_block(tok.start())
            tok = _next_match()
            num_cols = 0
            all_atom_site = True
            has_occ = False
            last_header_end = 0
            while tok is not None:
                h_kind = tok.lastgroup
                if h_kind == "badquote":
                    return text
                if h_kind not in {"bare", "bare2"}:
                    break
                h_raw = tok.group(0)
                if not h_raw.startswith("_"):
                    break
                num_cols += 1
                if not h_raw.startswith("_atom_site."):
                    all_atom_site = False
                if h_raw == "_atom_site.occupancy":
                    has_occ = True
                last_header_end = tok.end()
                tok = _next_match()

            is_atom_site = num_cols > 0 and all_atom_site
            need_patch = is_atom_site and not has_occ
            first_data_start: int | None = None
            row_ends: list[int] = []
            data_count = 0
            while tok is not None:
                d_kind = tok.lastgroup
                if d_kind == "badquote":
                    return text
                d_bare = d_kind in {"bare", "bare2"}
                d_raw = tok.group(0)
                if _is_mmcif_loop_terminator(d_raw, d_bare):
                    break
                if first_data_start is None:
                    first_data_start = tok.start()
                data_count += 1
                if need_patch and data_count % num_cols == 0:
                    row_ends.append(tok.end())
                tok = _next_match()

            if need_patch and data_count > 0 and data_count % num_cols == 0:
                hdr_line_end = _line_insert_pos(text, last_header_end)
                if first_data_start is not None and first_data_start < hdr_line_end:
                    edits.append((last_header_end, " _atom_site.occupancy"))
                else:
                    edits.append((hdr_line_end, f"{nl}_atom_site.occupancy"))
                for end_pos in row_ends:
                    edits.append((end_pos, " 1.00"))
            continue

        if is_bare and first == "_" and raw.startswith("_atom_site."):
            val_tok = _next_match()
            if val_tok is None:
                break
            if val_tok.lastgroup == "badquote":
                return text
            kv_has_atom_site = True
            if raw == "_atom_site.occupancy":
                kv_has_occ = True
            kv_last_end = val_tok.end()
            tok = _next_match()
            continue

        tok = _next_match()

    _flush_kv_block(None)
    if not edits:
        return text

    edits.sort(key=lambda item: item[0])
    parts: list[str] = []
    prev = 0
    for pos, insertion in edits:
        parts.append(text[prev:pos])
        parts.append(insertion)
        prev = pos
    parts.append(text[prev:])
    return "".join(parts)


def _load_structure_with_meta(path: Path) -> tuple[Any, bool]:
    from Bio.PDB import MMCIFParser, PDBParser

    if path.suffix.lower() in {".cif", ".mmcif"}:
        parser = MMCIFParser(QUIET=True)
        try:
            return parser.get_structure(path.stem, str(path)), False
        except KeyError as exc:
            if "_atom_site.occupancy" not in str(exc):
                raise
            patched = _inject_default_mmcif_occupancy(path.read_text(encoding="utf-8"))
            return parser.get_structure(path.stem, io.StringIO(patched)), True
    parser = PDBParser(QUIET=True)
    return parser.get_structure(path.stem, str(path)), False


def load_structure(path: Path):
    """Load a local PDB or mmCIF structure, injecting default occupancy in-memory if omitted."""
    structure, _ = _load_structure_with_meta(path)
    return structure


def _protein_chain(path: Path, chain_id: str | None, model_index: int, *, structure: Any | None = None):
    from Bio.PDB import is_aa
    from Bio.SeqUtils import seq1

    loaded = structure if structure is not None else load_structure(path)
    models = list(loaded.get_models())
    if model_index < 0 or model_index >= len(models):
        raise ValueError(f"model index {model_index} is outside the {len(models)} available models")
    model = models[model_index]
    candidates = []
    for chain in model.get_chains():
        residues = [residue for residue in chain.get_residues() if is_aa(residue, standard=False)]
        if residues:
            candidates.append((chain, residues))
    if chain_id is None:
        if len(candidates) != 1:
            ids = ", ".join(chain.id for chain, _ in candidates)
            raise ValueError(f"expected one protein chain; choose a chain explicitly from: {ids}")
        chain, residues = candidates[0]
    else:
        selected = [(chain, residues) for chain, residues in candidates if chain.id == chain_id]
        if len(selected) != 1:
            raise ValueError(f"protein chain {chain_id!r} was not found")
        chain, residues = selected[0]
    sequence = "".join(seq1(residue.resname, custom_map={"MSE": "M"}, undef_code="X") for residue in residues)
    if "X" in sequence:
        raise ValueError(f"chain {chain.id!r} contains an unrecognized amino acid")
    if len(sequence) > MAX_CHAIN_RESIDUES:
        raise ValueError(f"chain {chain.id!r} exceeds the {MAX_CHAIN_RESIDUES}-residue alignment limit")
    return chain.id, sequence, residues, len(models)


def _align_chains(ref_seq, pred_seq, ref_residues, pred_residues, min_identity, min_coverage):
    from Bio.Align import PairwiseAligner
    import numpy as np

    aligner = PairwiseAligner()
    aligner.mode = "global"
    aligner.match_score = 2
    aligner.mismatch_score = -1
    aligner.open_gap_score = -5
    aligner.extend_gap_score = -0.5
    alignment = aligner.align(ref_seq, pred_seq)[0]
    pairs = [(int(i), int(j)) for i, j in alignment.indices.T if i >= 0 and j >= 0]
    matches = sum(ref_seq[i] == pred_seq[j] for i, j in pairs)
    identity = matches / len(pairs) if pairs else 0.0
    ref_coverage = len(pairs) / len(ref_seq)
    pred_coverage = len(pairs) / len(pred_seq)
    if identity < min_identity or min(ref_coverage, pred_coverage) < min_coverage:
        raise ValueError(
            f"sequence comparison failed: identity={identity:.4f}, "
            f"reference coverage={ref_coverage:.4f}, candidate coverage={pred_coverage:.4f}"
        )
    ca_pairs = [(i, j, ref_residues[i]["CA"], pred_residues[j]["CA"])
                for i, j in pairs if "CA" in ref_residues[i] and "CA" in pred_residues[j]]
    if any(not np.isfinite(atom.get_coord()).all() for pair in ca_pairs for atom in pair[2:]):
        raise ValueError("matched C-alpha coordinates must be finite")
    if len(ca_pairs) < 3 or len(ca_pairs) / len(ref_residues) < min_coverage or len(ca_pairs) / len(pred_residues) < min_coverage:
        raise ValueError(f"insufficient matched C-alpha coverage: {len(ca_pairs)} atoms")
    metrics = {"paired_residues": len(pairs), "identical_residues": matches,
               "sequence_identity": identity, "reference_coverage": ref_coverage,
               "candidate_coverage": pred_coverage, "matched_ca_atoms": len(ca_pairs)}
    return metrics, ca_pairs


def _heavy_atoms(residue: Any) -> list[Any]:
    return [atom for atom in residue.get_atoms() if (atom.element or "").strip().upper() != "H"]


def _compute_ligand_rmsd_from_loaded(
    ref_loaded: Any,
    cand_loaded: Any,
    ca_pairs: list[tuple[int, int, Any, Any]],
    rotation: Any,
    translation: Any,
    *,
    ligand_ccd: str,
    reference_model: int = 0,
    candidate_model: int = 0,
    ref_occupancy_injected: bool = False,
    cand_occupancy_injected: bool = False,
) -> dict[str, Any]:
    """Evaluate heavy-atom ligand RMSD in an already-aligned receptor C-alpha frame."""
    import numpy as np

    ref_model = list(ref_loaded.get_models())[reference_model]
    cand_model = list(cand_loaded.get_models())[candidate_model]
    receptor_ca_center = np.mean([pair[2].get_coord() for pair in ca_pairs], axis=0)

    def _find_ligands(model: Any, resname_hint: str | None) -> list[tuple[str, Any]]:
        found = []
        for chain in model.get_chains():
            for residue in chain.get_residues():
                if residue.id[0] == " " or residue.resname.strip() in {"HOH", "WAT"}:
                    continue
                if resname_hint is None or residue.resname.strip().upper() == resname_hint.upper():
                    if len(_heavy_atoms(residue)) >= 5:
                        found.append((chain.id, residue))
        return found

    def _residue_centroid(residue: Any) -> Any:
        return np.mean([atom.get_coord() for atom in _heavy_atoms(residue)], axis=0)

    reference_ligands = _find_ligands(ref_model, ligand_ccd)
    if not reference_ligands:
        return {"status": "reference_ligand_not_found", "ligand_ccd": ligand_ccd}

    ref_ligand_chain, ref_ligand = min(
        reference_ligands,
        key=lambda item: float(np.linalg.norm(_residue_centroid(item[1]) - receptor_ca_center)),
    )
    ref_ligand_centroid = _residue_centroid(ref_ligand)

    candidate_ligands = _find_ligands(cand_model, ligand_ccd) or _find_ligands(cand_model, None)
    if not candidate_ligands:
        return {"status": "predicted_ligand_not_found", "ligand_ccd": ligand_ccd}
    cand_ligand_chain, cand_ligand = min(
        candidate_ligands,
        key=lambda item: float(
            np.linalg.norm((_residue_centroid(item[1]) @ rotation + translation) - ref_ligand_centroid)
        ),
    )

    ref_atoms = {atom.get_name().strip(): atom.get_coord() for atom in _heavy_atoms(ref_ligand)}
    cand_atoms = {
        atom.get_name().strip(): (atom.get_coord() @ rotation + translation)
        for atom in _heavy_atoms(cand_ligand)
    }

    common_names = sorted(set(ref_atoms) & set(cand_atoms))
    name_rmsd = None
    if len(common_names) >= 5:
        squared_distances = [float(np.sum((ref_atoms[name] - cand_atoms[name]) ** 2)) for name in common_names]
        name_rmsd = round(math.sqrt(sum(squared_distances) / len(squared_distances)), 4)

    ref_center = np.mean(list(ref_atoms.values()), axis=0)
    cand_center = np.mean(list(cand_atoms.values()), axis=0)
    centroid_distance = round(float(np.linalg.norm(ref_center - cand_center)), 4)

    symmetry_rmsd = None
    symmetry_method = None
    symmetry_error = None
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolAlign

        def _residue_to_rdkit_mol(residue: Any, *, transform: bool = False) -> Any:
            lines = []
            for index, atom in enumerate(_heavy_atoms(residue), start=1):
                coord = (atom.get_coord() @ rotation + translation) if transform else atom.get_coord()
                element = (atom.element or "C").strip().rjust(2)
                atom_name = atom.get_name().strip()[:4].ljust(4)
                lines.append(
                    f"HETATM{index:5d} {atom_name} LIG A   1    {coord[0]:8.3f}{coord[1]:8.3f}{coord[2]:8.3f}  1.00  0.00          {element}\n"
                )
            lines.append("END\n")
            return Chem.MolFromPDBBlock("".join(lines), sanitize=False, removeHs=True, proximityBonding=True)

        ref_mol = _residue_to_rdkit_mol(ref_ligand, transform=False)
        cand_mol = _residue_to_rdkit_mol(cand_ligand, transform=True)
        if ref_mol is None or cand_mol is None:
            symmetry_error = "RDKit MolFromPDBBlock returned None for reference or candidate ligand"
        elif ref_mol.GetNumAtoms() != cand_mol.GetNumAtoms():
            symmetry_error = (
                f"heavy atom count mismatch for symmetry RMSD: "
                f"reference={ref_mol.GetNumAtoms()}, candidate={cand_mol.GetNumAtoms()}"
            )
        else:
            Chem.SanitizeMol(
                ref_mol, sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES
            )
            Chem.SanitizeMol(
                cand_mol, sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES
            )
            symmetry_rmsd = round(float(rdMolAlign.CalcRMS(cand_mol, ref_mol, maxMatches=10000)), 4)
            symmetry_method = "rdkit_proximity_bonding_symmetry_aware_in_place"
    except Exception as exc:  # noqa: BLE001
        symmetry_error = f"{type(exc).__name__}: {exc}"

    result: dict[str, Any] = {
        "status": "computed" if (name_rmsd is not None or symmetry_rmsd is not None) else "centroid_only",
        "ligand_ccd": ligand_ccd,
        "reference_ligand_chain": ref_ligand_chain,
        "predicted_ligand_chain": cand_ligand_chain,
        "reference_heavy_atoms": len(ref_atoms),
        "predicted_heavy_atoms": len(cand_atoms),
        "matched_atom_names": len(common_names),
        "atom_name_heavy_rmsd_angstrom": name_rmsd,
        "symmetry_aware_heavy_rmsd_angstrom": symmetry_rmsd,
        "symmetry_method": symmetry_method,
        "centroid_distance_angstrom": centroid_distance,
        "note": "Computed in reference receptor C-alpha frame without ligand alignment; geometric hypothesis check only.",
    }
    if ref_occupancy_injected:
        result["reference_occupancy_default_injected"] = True
    if cand_occupancy_injected:
        result["candidate_occupancy_default_injected"] = True
    if symmetry_error is not None:
        result["symmetry_error"] = symmetry_error
    return result


def compute_ligand_rmsd_in_receptor_frame(
    reference_path: Path,
    candidate_path: Path,
    *,
    reference_chain: str,
    candidate_chain: str,
    ligand_ccd: str,
    min_coverage: float = 0.75,
    min_identity: float = 0.98,
    reference_model: int = 0,
    candidate_model: int = 0,
) -> dict[str, Any]:
    """Compute heavy-atom ligand RMSD in the aligned receptor C-alpha frame (no ligand fit)."""
    from Bio.PDB import Superimposer

    reference = _input_file(reference_path, {".cif", ".mmcif", ".pdb"}, MAX_STRUCTURE_BYTES)
    candidate = _input_file(candidate_path, {".cif", ".mmcif", ".pdb"}, MAX_STRUCTURE_BYTES)
    ref_loaded, ref_occ_injected = _load_structure_with_meta(reference)
    cand_loaded, cand_occ_injected = (
        (ref_loaded, ref_occ_injected) if candidate == reference else _load_structure_with_meta(candidate)
    )

    _, ref_seq, ref_residues, _ = _protein_chain(reference, reference_chain, reference_model, structure=ref_loaded)
    _, cand_seq, cand_residues, _ = _protein_chain(candidate, candidate_chain, candidate_model, structure=cand_loaded)
    _, ca_pairs = _align_chains(ref_seq, cand_seq, ref_residues, cand_residues, min_identity, min_coverage)
    superimposer = Superimposer()
    superimposer.set_atoms([pair[2] for pair in ca_pairs], [pair[3] for pair in ca_pairs])
    rotation, translation = superimposer.rotran

    return _compute_ligand_rmsd_from_loaded(
        ref_loaded,
        cand_loaded,
        ca_pairs,
        rotation,
        translation,
        ligand_ccd=ligand_ccd,
        reference_model=reference_model,
        candidate_model=candidate_model,
        ref_occupancy_injected=ref_occ_injected,
        cand_occupancy_injected=cand_occ_injected,
    )


def _ca_contacts(receptor_pairs, partner_pairs, cutoff, side):
    from numpy.linalg import norm

    atom_index = 2 if side == "reference" else 3
    return {(receptor[0], partner[0]) for receptor in receptor_pairs for partner in partner_pairs
            if norm(receptor[atom_index].get_coord() - partner[atom_index].get_coord()) <= cutoff}


def compare(
    reference_path: Path,
    candidate_path: Path,
    *,
    reference_chain: str | None = None,
    candidate_chain: str | None = None,
    reference_partner_chain: str | None = None,
    candidate_partner_chain: str | None = None,
    reference_model: int = 0,
    candidate_model: int = 0,
    min_identity: float = 1.0,
    min_coverage: float = 0.9,
    contact_cutoff_angstrom: float = 8.0,
    manifest_path: Path | None = None,
    ligand_ccd: str | None = None,
) -> dict[str, Any]:
    from Bio import __version__ as biopython_version
    from Bio.PDB import Superimposer
    import numpy as np

    if not 0 <= min_identity <= 1 or not 0 <= min_coverage <= 1:
        raise ValueError("minimum identity and coverage must be between 0 and 1")
    if not math.isfinite(contact_cutoff_angstrom) or not 0 < contact_cutoff_angstrom <= 20:
        raise ValueError("contact cutoff must be greater than 0 and at most 20 angstrom")
    if (reference_partner_chain is None) != (candidate_partner_chain is None):
        raise ValueError("both partner chain IDs are required for a complex comparison")
    if reference_partner_chain is not None and reference_partner_chain == reference_chain:
        raise ValueError("reference partner chain must differ from the receptor chain")
    if candidate_partner_chain is not None and candidate_partner_chain == candidate_chain:
        raise ValueError("candidate partner chain must differ from the receptor chain")
    reference = _input_file(reference_path, {".cif", ".mmcif", ".pdb"}, MAX_STRUCTURE_BYTES)
    candidate = _input_file(candidate_path, {".cif", ".mmcif", ".pdb"}, MAX_STRUCTURE_BYTES)
    manifest = verify_manifest(manifest_path, candidate) if manifest_path is not None else None
    ref_loaded, ref_occ_injected = _load_structure_with_meta(reference)
    cand_loaded, cand_occ_injected = (
        (ref_loaded, ref_occ_injected) if candidate == reference else _load_structure_with_meta(candidate)
    )
    ref_chain, ref_seq, ref_residues, ref_models = _protein_chain(
        reference, reference_chain, reference_model, structure=ref_loaded
    )
    pred_chain, pred_seq, pred_residues, pred_models = _protein_chain(
        candidate, candidate_chain, candidate_model, structure=cand_loaded
    )
    if reference_partner_chain is not None and reference_partner_chain == ref_chain:
        raise ValueError("reference partner chain must differ from the receptor chain")
    if candidate_partner_chain is not None and candidate_partner_chain == pred_chain:
        raise ValueError("candidate partner chain must differ from the receptor chain")

    metrics, ca_pairs = _align_chains(ref_seq, pred_seq, ref_residues, pred_residues, min_identity, min_coverage)
    superimposer = Superimposer()
    superimposer.set_atoms([pair[2] for pair in ca_pairs], [pair[3] for pair in ca_pairs])
    if not math.isfinite(superimposer.rms):
        raise ValueError("C-alpha RMSD is not finite")
    ref_meta: dict[str, Any] = {
        "path": str(reference), "sha256": sha256_file(reference), "chain": ref_chain,
        "model_index": reference_model, "model_count": ref_models, "residues": len(ref_seq),
    }
    if ref_occ_injected:
        ref_meta["occupancy_default_injected"] = True
    cand_meta: dict[str, Any] = {
        "path": str(candidate), "sha256": sha256_file(candidate), "chain": pred_chain,
        "model_index": candidate_model, "model_count": pred_models, "residues": len(pred_seq),
    }
    if cand_occ_injected:
        cand_meta["occupancy_default_injected"] = True
    report: dict[str, Any] = {
        "schema_version": 1,
        "method": "Biopython global sequence alignment and all-matched-C-alpha rigid superposition",
        "biopython_version": biopython_version,
        "reference": ref_meta,
        "candidate": cand_meta,
        "alignment": {**metrics, "ca_rmsd_angstrom": round(float(superimposer.rms), 4)},
        "thresholds": {"min_identity": min_identity, "min_coverage": min_coverage},
        "interpretation": ("Self-comparison checks parsing and metric behavior only."
                           if reference == candidate else
                           "Geometric agreement for these selected chains; no binding, function, or efficacy inference."),
    }
    if manifest is not None:
        report["manifest"] = {"path": str(manifest_path.resolve(strict=True)), **manifest}
    if reference_partner_chain is not None:
        ref_partner_id, ref_partner_seq, ref_partner_residues, _ = _protein_chain(
            reference, reference_partner_chain, reference_model, structure=ref_loaded
        )
        pred_partner_id, pred_partner_seq, pred_partner_residues, _ = _protein_chain(
            candidate, candidate_partner_chain, candidate_model, structure=cand_loaded
        )
        partner_metrics, partner_pairs = _align_chains(ref_partner_seq, pred_partner_seq, ref_partner_residues,
                                                       pred_partner_residues, min_identity, min_coverage)
        if len(ca_pairs) * len(partner_pairs) > MAX_CONTACT_PAIRS:
            raise ValueError("receptor/partner C-alpha contact matrix exceeds the size limit")
        rotation, translation = superimposer.rotran
        squared_distances = [np.sum((ref_atom.get_coord() - (pred_atom.get_coord() @ rotation + translation)) ** 2)
                             for _, _, ref_atom, pred_atom in partner_pairs]
        pose_rmsd = math.sqrt(float(np.mean(squared_distances)))
        partner_superimposer = Superimposer()
        partner_superimposer.set_atoms([pair[2] for pair in partner_pairs], [pair[3] for pair in partner_pairs])
        reference_contacts = _ca_contacts(ca_pairs, partner_pairs, contact_cutoff_angstrom, "reference")
        candidate_contacts = _ca_contacts(ca_pairs, partner_pairs, contact_cutoff_angstrom, "candidate")
        recovered = len(reference_contacts & candidate_contacts)
        report["partner"] = {
            "reference_chain": ref_partner_id,
            "candidate_chain": pred_partner_id,
            "alignment": partner_metrics,
            "pose_ca_rmsd_angstrom": round(pose_rmsd, 4),
            "intrinsic_ca_rmsd_angstrom": round(float(partner_superimposer.rms), 4),
            "ca_contacts": {"cutoff_angstrom": contact_cutoff_angstrom,
                            "reference_count": len(reference_contacts),
                            "candidate_count": len(candidate_contacts),
                            "recovered_count": recovered,
                            "recall": recovered / len(reference_contacts) if reference_contacts else None,
                            "precision": recovered / len(candidate_contacts) if candidate_contacts else None},
        }
    if ligand_ccd is not None:
        rotation, translation = superimposer.rotran
        report["ligand"] = _compute_ligand_rmsd_from_loaded(
            ref_loaded,
            cand_loaded,
            ca_pairs,
            rotation,
            translation,
            ligand_ccd=ligand_ccd,
            reference_model=reference_model,
            candidate_model=candidate_model,
            ref_occupancy_injected=ref_occ_injected,
            cand_occupancy_injected=cand_occ_injected,
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="regen compare-structures", description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--reference-chain")
    parser.add_argument("--candidate-chain")
    parser.add_argument("--reference-partner-chain")
    parser.add_argument("--candidate-partner-chain")
    parser.add_argument("--reference-model", type=int, default=0)
    parser.add_argument("--candidate-model", type=int, default=0)
    parser.add_argument("--min-identity", type=float, default=1.0)
    parser.add_argument("--min-coverage", type=float, default=0.9)
    parser.add_argument("--contact-cutoff-angstrom", type=float, default=8.0)
    parser.add_argument("--ligand-ccd", help="optional CCD code for heavy-atom ligand RMSD in aligned receptor frame")
    parser.add_argument("--manifest", type=Path, help="verify declared output hashes within this run directory")
    parser.add_argument("--out", type=Path, help="new JSON report file; existing files are never overwritten")
    args = parser.parse_args(argv)
    try:
        report = compare(args.reference, args.candidate, reference_chain=args.reference_chain,
                         candidate_chain=args.candidate_chain, reference_partner_chain=args.reference_partner_chain,
                         candidate_partner_chain=args.candidate_partner_chain, reference_model=args.reference_model,
                         candidate_model=args.candidate_model, min_identity=args.min_identity,
                         min_coverage=args.min_coverage, contact_cutoff_angstrom=args.contact_cutoff_angstrom,
                         manifest_path=args.manifest, ligand_ccd=args.ligand_ccd)
        result = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.out is None:
            sys.stdout.write(result)
        else:
            with args.out.open("x", encoding="utf-8") as handle:
                handle.write(result)
            print(args.out)
    except (OSError, ValueError, KeyError, ImportError) as exc:
        parser.exit(2, f"structure comparison failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
