#!/usr/bin/env python3
"""Pure-stdlib manifest validator, clause builder, and scorecard engine for Colab Wave 3 TalkFold study.

AI-assisted personal hobby and learning prototype for ``regen-workbench``.
All structural, distance, and scorecard evaluations remain strictly bounded at
``evidence_tier = "in_silico_or_synthetic_only"`` with
``confirmatory_claim_allowed = False``.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Sequence

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
DEFAULT_MANIFEST_PATH = STUDY_DIR / "wave3_manifest.json"
DEFAULT_CLAUSES_DIR = STUDY_DIR / "clauses"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import regen_talkfold as rtf  # noqa: E402
import regen_vc_common as vc  # noqa: E402

MANIFEST_SCHEMA = "colab-wave3-talkfold-manifest/1"
MAX_CU_CEILING = 15.0
EXPECTED_TARGET_IDS: tuple[str, ...] = ("tada8e", "bclxl", "ccr5")
ALLOWED_CLAUSE_MODES: frozenset[str] = frozenset({"baseline_relative_cb", "dual_state_cb"})
ALLOWED_CONDITIONS: tuple[str, ...] = ("forward", "noop", "reverse")

CB_MIN_ANGSTROM = 2.5
CB_MAX_ANGSTROM = 21.5
DEFAULT_SIGMA_ANGSTROM = 1.2
LOG_W_FLOOR = -50.0

_BOLTZ2_EDGES: tuple[float, ...] = tuple(2.0 + i * (20.0 / 63.0) for i in range(64))
BOLTZ2_BIN_CENTERS: tuple[float, ...] = tuple(
    0.5 * (_BOLTZ2_EDGES[i] + _BOLTZ2_EDGES[i + 1]) for i in range(63)
) + (22.0,)

AA3_TO_AA1: dict[str, str] = {
    "ALA": "A",
    "ARG": "R",
    "ASN": "N",
    "ASP": "D",
    "CYS": "C",
    "GLN": "Q",
    "GLU": "E",
    "GLY": "G",
    "HIS": "H",
    "ILE": "I",
    "LEU": "L",
    "LYS": "K",
    "MET": "M",
    "PHE": "F",
    "PRO": "P",
    "SER": "S",
    "THR": "T",
    "TRP": "W",
    "TYR": "Y",
    "VAL": "V",
}


def _check_no_forbidden_mitnc_terms(obj: Any, prefix: str = "payload") -> None:
    """Reject forbidden LicenseRef-MITNC-1.0 terms and credential patterns recursively."""
    pending: list[tuple[Any, str]] = [(obj, prefix)]
    while pending:
        item, label = pending.pop()
        if isinstance(item, str):
            low = item.lower()
            for term in rtf.FORBIDDEN_MODEL_SUBSTRINGS:
                if term in low:
                    raise ValueError(f"{label} contains forbidden LicenseRef-MITNC-1.0 term")
            if rtf.SECRET_LIKE_RE.search(item):
                raise ValueError(f"{label} appears to contain a credential or secret token")
        elif isinstance(item, dict):
            for k, v in item.items():
                if isinstance(k, str):
                    pending.append((k, f"{label}.<key:{k}>"))
                pending.append((v, f"{label}.{k}"))
        elif isinstance(item, list):
            for idx, v in enumerate(item):
                pending.append((v, f"{label}[{idx}]"))


def _validate_int_ranges(ranges: Any, label: str, *, allow_empty: bool = False) -> list[tuple[int, int]]:
    if not isinstance(ranges, (list, tuple)):
        raise ValueError(f"{label} must be a list of [start, end] integer ranges")
    if not allow_empty and not ranges:
        raise ValueError(f"{label} must be non-empty")
    out: list[tuple[int, int]] = []
    for idx, pair in enumerate(ranges):
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != 2
            or isinstance(pair[0], bool)
            or isinstance(pair[1], bool)
            or not isinstance(pair[0], int)
            or not isinstance(pair[1], int)
        ):
            raise ValueError(f"{label}[{idx}] must be a 2-element integer list [start, end]")
        lo, hi = pair
        if lo > hi:
            raise ValueError(f"{label}[{idx}] start {lo} exceeds end {hi}")
        out.append((lo, hi))
    return out


def expand_ranges(ranges: Sequence[Sequence[int]]) -> list[int]:
    """Expand inclusive [start, end] integer ranges into a sorted, deduplicated list."""
    parsed = _validate_int_ranges(list(ranges), "ranges", allow_empty=True)
    values: set[int] = set()
    for lo, hi in parsed:
        for val in range(lo, hi + 1):
            values.add(val)
    return sorted(values)


def auth_ranges_to_token_indices(
    auth_ranges: Sequence[Sequence[int]],
    auth_to_spec_offset: int,
) -> list[int]:
    """Convert inclusive PDB auth residue ranges to 0-based starter-spec token indices."""
    if isinstance(auth_to_spec_offset, bool) or not isinstance(auth_to_spec_offset, int):
        raise ValueError("auth_to_spec_offset must be an integer")
    auth_nums = expand_ranges(auth_ranges)
    return sorted(auth + auth_to_spec_offset - 1 for auth in auth_nums)


def _validate_pdb_ref(ref: Any, label: str, *, required: bool) -> dict[str, Any] | None:
    if ref is None:
        if required:
            raise ValueError(f"{label} is required")
        return None
    if not isinstance(ref, dict):
        raise ValueError(f"{label} must be a JSON object")
    pdb_id = ref.get("pdb_id")
    chain = ref.get("chain")
    if not isinstance(pdb_id, str) or not rtf.PDB_ID_RE.match(pdb_id):
        raise ValueError(f"{label}.pdb_id must be a 4-character PDB ID")
    if not isinstance(chain, str) or not rtf.CHAIN_ID_RE.match(chain):
        raise ValueError(f"{label}.chain must be a valid chain ID")
    sha = ref.get("sha256")
    if sha is not None and (not isinstance(sha, str) or not rtf.SHA256_RE.match(sha)):
        raise ValueError(f"{label}.sha256 must be null or a 64-char lowercase hex SHA-256")
    nbytes = ref.get("bytes")
    if nbytes is not None and (isinstance(nbytes, bool) or not isinstance(nbytes, int) or nbytes <= 0):
        raise ValueError(f"{label}.bytes must be null or a positive integer")
    return ref


def _require_finite_number(val: Any, label: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"{label} must be a finite number")
    return float(val)


def load_and_validate_manifest(
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    *,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Load and fail-closed validate the Wave 3 prespecified study manifest."""
    path = Path(manifest_path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"manifest must be a regular non-symlink file: {path.name}")
    data = vc.read_request_file(path)
    if not isinstance(data, dict):
        raise ValueError("manifest must be a JSON object")

    vc.check_no_host_paths_recursive(data, prefix="manifest")
    _check_no_forbidden_mitnc_terms(data, prefix="manifest")

    if data.get("schema_version") != MANIFEST_SCHEMA:
        raise ValueError(f"manifest.schema_version must be {MANIFEST_SCHEMA!r}")
    if data.get("license") != rtf.UPSTREAM_LICENSE:
        raise ValueError(f"manifest.license must be {rtf.UPSTREAM_LICENSE!r}")
    if data.get("upstream_talkfold_ref") != rtf.DEFAULT_UPSTREAM_REF:
        raise ValueError(f"manifest.upstream_talkfold_ref must match pinned {rtf.DEFAULT_UPSTREAM_REF!r}")

    cu_ceiling = _require_finite_number(data.get("cu_ceiling"), "manifest.cu_ceiling")
    if cu_ceiling <= 0.0 or cu_ceiling > MAX_CU_CEILING:
        raise ValueError(f"manifest.cu_ceiling must be in (0, {MAX_CU_CEILING}]")

    ep = data.get("epistemic_boundaries")
    if not isinstance(ep, dict):
        raise ValueError("manifest.epistemic_boundaries must be a JSON object")
    if ep.get("evidence_tier_ceiling") != vc.EVIDENCE_TIER:
        raise ValueError(f"epistemic_boundaries.evidence_tier_ceiling must be {vc.EVIDENCE_TIER!r}")
    if ep.get("confirmatory_claim_allowed") is not False:
        raise ValueError("epistemic_boundaries.confirmatory_claim_allowed must be false")
    if ep.get("clinical_or_cosmetic_intervention_authorized") is not False:
        raise ValueError("epistemic_boundaries.clinical_or_cosmetic_intervention_authorized must be false")
    if ep.get("scientific_review") != vc.SCIENTIFIC_REVIEW:
        raise ValueError(f"epistemic_boundaries.scientific_review must be {vc.SCIENTIFIC_REVIEW!r}")
    if ep.get("license_review_required") is not True:
        raise ValueError("epistemic_boundaries.license_review_required must be true")

    targets = data.get("targets")
    if not isinstance(targets, list):
        raise ValueError("manifest.targets must be a list")
    target_ids = tuple(t.get("id") if isinstance(t, dict) else None for t in targets)
    if target_ids != EXPECTED_TARGET_IDS:
        raise ValueError(f"manifest.targets ids must be exactly {EXPECTED_TARGET_IDS!r}, got {target_ids!r}")

    root_resolved = Path(repo_root).resolve()
    for idx, target in enumerate(targets):
        t_label = f"manifest.targets[{idx}]({target.get('id')})"
        spec_rel = target.get("spec_relpath")
        if not isinstance(spec_rel, str) or not spec_rel or spec_rel.startswith("/") or ".." in Path(spec_rel).parts:
            raise ValueError(f"{t_label}.spec_relpath must be a safe repo-relative path")
        spec_path = (root_resolved / spec_rel).resolve()
        try:
            spec_path.relative_to(root_resolved)
        except ValueError as exc:
            raise ValueError(f"{t_label}.spec_relpath escapes repository root") from exc
        spec_obj, _ = rtf.load_and_validate_spec(spec_path)

        protein_chains = [c for c in spec_obj["chains"] if c.get("entity_type") == "protein"]
        if len(protein_chains) != 1:
            raise ValueError(f"{t_label} starter spec must define exactly 1 protein chain")
        seq: str = protein_chains[0]["sequence"]
        seq_len = len(seq)

        primary_pdb = _validate_pdb_ref(target.get("primary_pdb"), f"{t_label}.primary_pdb", required=True)
        assert primary_pdb is not None
        secondary_pdb = _validate_pdb_ref(target.get("secondary_pdb"), f"{t_label}.secondary_pdb", required=False)

        if spec_obj["evaluation"]["reference_pdb_id"] != primary_pdb["pdb_id"]:
            raise ValueError(
                f"{t_label}.primary_pdb.pdb_id ({primary_pdb['pdb_id']}) disagrees with spec evaluation"
            )
        if spec_obj["evaluation"]["reference_chain"] != primary_pdb["chain"]:
            raise ValueError(
                f"{t_label}.primary_pdb.chain ({primary_pdb['chain']}) disagrees with spec evaluation"
            )

        offset = target.get("auth_to_spec_offset")
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise ValueError(f"{t_label}.auth_to_spec_offset must be an integer")

        clause_mode = target.get("clause_mode")
        if clause_mode not in ALLOWED_CLAUSE_MODES:
            raise ValueError(f"{t_label}.clause_mode must be one of {sorted(ALLOWED_CLAUSE_MODES)}")
        if clause_mode == "dual_state_cb" and secondary_pdb is None:
            raise ValueError(f"{t_label} with clause_mode='dual_state_cb' requires secondary_pdb")
        if clause_mode == "baseline_relative_cb":
            fwd_d = _require_finite_number(target.get("forward_delta_cb"), f"{t_label}.forward_delta_cb")
            rev_d = _require_finite_number(target.get("reverse_delta_cb"), f"{t_label}.reverse_delta_cb")
            if fwd_d <= 0.0 or rev_d >= 0.0:
                raise ValueError(f"{t_label} baseline_relative_cb requires forward_delta_cb > 0 and reverse_delta_cb < 0")

        free_ranges = _validate_int_ranges(target.get("free_residues_ranges"), f"{t_label}.free_residues_ranges")
        free_tokens = expand_ranges(free_ranges)
        if any(tok < 0 or tok >= seq_len for tok in free_tokens):
            raise ValueError(f"{t_label}.free_residues_ranges out of bounds for sequence length {seq_len}")

        core_auth_ranges = _validate_int_ranges(target.get("core_auth_ranges"), f"{t_label}.core_auth_ranges")
        core_tokens = auth_ranges_to_token_indices(core_auth_ranges, offset)
        if any(tok < 0 or tok >= seq_len for tok in core_tokens):
            raise ValueError(f"{t_label}.core_auth_ranges map outside sequence length {seq_len}")

        overlap = sorted(set(free_tokens) & set(core_tokens))
        if overlap:
            raise ValueError(
                f"{t_label}.free_residues overlaps conserved core tokens: {overlap[:10]}"
            )

        local_auth_ranges = _validate_int_ranges(target.get("local_auth_ranges"), f"{t_label}.local_auth_ranges")
        local_tokens = auth_ranges_to_token_indices(local_auth_ranges, offset)
        if any(tok < 0 or tok >= seq_len for tok in local_tokens):
            raise ValueError(f"{t_label}.local_auth_ranges map outside sequence length {seq_len}")

        triad_auth = target.get("core_triad_auth")
        if triad_auth is not None:
            if not isinstance(triad_auth, list) or len(triad_auth) != 3 or any(
                isinstance(x, bool) or not isinstance(x, int) for x in triad_auth
            ):
                raise ValueError(f"{t_label}.core_triad_auth must be null or 3 integers")
            triad_tokens = [a + offset - 1 for a in triad_auth]
            if any(tok < 0 or tok >= seq_len for tok in triad_tokens):
                raise ValueError(f"{t_label}.core_triad_auth maps outside sequence length {seq_len}")
            if set(triad_tokens) & set(free_tokens):
                raise ValueError(f"{t_label}.core_triad_auth overlaps free_residues")

        pairs = target.get("pairs")
        if not isinstance(pairs, list) or not pairs:
            raise ValueError(f"{t_label}.pairs must be a non-empty list")
        free_set = set(free_tokens)
        for p_idx, pair in enumerate(pairs):
            p_label = f"{t_label}.pairs[{p_idx}]"
            if not isinstance(pair, dict):
                raise ValueError(f"{p_label} must be a JSON object")
            for k in ("auth_i", "auth_j", "token_i", "token_j"):
                v = pair.get(k)
                if isinstance(v, bool) or not isinstance(v, int):
                    raise ValueError(f"{p_label}.{k} must be an integer")
            ai, aj = pair["auth_i"], pair["auth_j"]
            ti, tj = pair["token_i"], pair["token_j"]
            if ti != ai + offset - 1 or tj != aj + offset - 1:
                raise ValueError(f"{p_label} token indices do not match auth + offset - 1")
            if not (0 <= ti < seq_len and 0 <= tj < seq_len) or ti == tj:
                raise ValueError(f"{p_label} token indices ({ti}, {tj}) invalid for length {seq_len}")
            if ti not in free_set or tj not in free_set:
                raise ValueError(f"{p_label} steered tokens ({ti}, {tj}) must be inside free_residues")
            for rk, tk in (("res_i", ti), ("res_j", tj)):
                res3 = pair.get(rk)
                if not isinstance(res3, str) or res3 not in AA3_TO_AA1:
                    raise ValueError(f"{p_label}.{rk} must be a standard 3-letter amino acid code")
                if seq[tk] != AA3_TO_AA1[res3]:
                    raise ValueError(
                        f"{p_label}.{rk}={res3} disagrees with starter spec sequence[{tk}]={seq[tk]}"
                    )
            pcb = _require_finite_number(pair.get("primary_cb_angstrom"), f"{p_label}.primary_cb_angstrom")
            if not (2.0 <= pcb <= 22.0):
                raise ValueError(f"{p_label}.primary_cb_angstrom ({pcb}) outside Boltz-2 [2.0, 22.0] Å distogram")
            scb = pair.get("secondary_cb_angstrom")
            if clause_mode == "dual_state_cb":
                scb_f = _require_finite_number(scb, f"{p_label}.secondary_cb_angstrom")
                if not (2.0 <= scb_f <= 22.0):
                    raise ValueError(f"{p_label}.secondary_cb_angstrom ({scb_f}) outside [2.0, 22.0] Å")
            elif scb is not None:
                _require_finite_number(scb, f"{p_label}.secondary_cb_angstrom")

        thresholds = target.get("thresholds")
        if not isinstance(thresholds, dict):
            raise ValueError(f"{t_label}.thresholds must be a JSON object")
        for tk in ("forward_min_delta_cb", "bidirectional_min_sep_cb", "ranking_score_max_drop"):
            val = _require_finite_number(thresholds.get(tk), f"{t_label}.thresholds.{tk}")
            if val <= 0.0:
                raise ValueError(f"{t_label}.thresholds.{tk} must be positive")

    return data


def generate_gaussian_log_w(
    target_cb: float,
    *,
    sigma: float = DEFAULT_SIGMA_ANGSTROM,
) -> list[float]:
    """Generate a 64-bin Boltz-2 C-beta Gaussian log_w vector strictly inside [2.5, 21.5] Å."""
    if isinstance(target_cb, bool) or not isinstance(target_cb, (int, float)) or not math.isfinite(float(target_cb)):
        raise ValueError("target_cb must be a finite number")
    t_cb = float(target_cb)
    if not (CB_MIN_ANGSTROM <= t_cb <= CB_MAX_ANGSTROM):
        raise ValueError(
            f"target_cb ({t_cb}) must stay strictly inside [{CB_MIN_ANGSTROM}, {CB_MAX_ANGSTROM}] Å "
            "to avoid Boltz-2 distogram bin-0/bin-63 overflow"
        )
    if isinstance(sigma, bool) or not isinstance(sigma, (int, float)) or not math.isfinite(float(sigma)) or float(sigma) <= 0.0:
        raise ValueError("sigma must be a positive finite number")
    s = float(sigma)
    raw = [-0.5 * ((center - t_cb) / s) ** 2 for center in BOLTZ2_BIN_CENTERS]
    peak = max(raw)
    out: list[float] = []
    for val in raw:
        shifted = round(max(LOG_W_FLOOR, val - peak), 6)
        out.append(0.0 if shifted == 0.0 else float(shifted))
    return out


def _clamp_target_cb(
    target_cfg: dict[str, Any],
    condition: str,
    raw_cb: float,
) -> float:
    lo = CB_MIN_ANGSTROM
    hi = CB_MAX_ANGSTROM
    if condition == "forward" and target_cfg.get("forward_clamp_max_cb") is not None:
        hi = min(hi, float(target_cfg["forward_clamp_max_cb"]))
    if condition == "reverse" and target_cfg.get("reverse_clamp_min_cb") is not None:
        lo = max(lo, float(target_cfg["reverse_clamp_min_cb"]))
    return max(lo, min(hi, raw_cb))


def build_clause_document(
    target_cfg: dict[str, Any],
    condition: str,
    *,
    baseline_cb_by_pair: dict[tuple[int, int], float] | None = None,
    sigma: float = DEFAULT_SIGMA_ANGSTROM,
) -> dict[str, Any]:
    """Deterministically build a TalkFold clause_v1 edit.json document for a target & condition."""
    if condition not in ALLOWED_CONDITIONS:
        raise ValueError(f"condition must be one of {ALLOWED_CONDITIONS}, got {condition!r}")
    if condition == "noop":
        return {"clauses": [], "free_residues": []}

    free_residues = expand_ranges(target_cfg["free_residues_ranges"])
    core_tokens = set(auth_ranges_to_token_indices(target_cfg["core_auth_ranges"], target_cfg["auth_to_spec_offset"]))
    if set(free_residues) & core_tokens:
        raise ValueError(f"target {target_cfg['id']!r} free_residues overlaps conserved core tokens")

    mode = target_cfg["clause_mode"]
    clauses: list[dict[str, Any]] = []
    for pair in target_cfg["pairs"]:
        ti = int(pair["token_i"])
        tj = int(pair["token_j"])
        if mode == "dual_state_cb":
            raw_cb = float(pair["primary_cb_angstrom"] if condition == "forward" else pair["secondary_cb_angstrom"])
        elif mode == "baseline_relative_cb":
            if baseline_cb_by_pair is None or (ti, tj) not in baseline_cb_by_pair:
                raise ValueError(
                    f"baseline_cb_by_pair missing pair ({ti}, {tj}) required for baseline_relative_cb target {target_cfg['id']!r}"
                )
            base_cb = _require_finite_number(baseline_cb_by_pair[(ti, tj)], f"baseline_cb[({ti},{tj})]")
            delta = float(target_cfg["forward_delta_cb"] if condition == "forward" else target_cfg["reverse_delta_cb"])
            raw_cb = base_cb + delta
        else:
            raise ValueError(f"unsupported clause_mode: {mode!r}")

        target_cb = _clamp_target_cb(target_cfg, condition, raw_cb)
        clauses.append(
            {
                "anchor": ti,
                "log_w": generate_gaussian_log_w(target_cb, sigma=sigma),
                "op": "pair",
                "partners": [tj],
            }
        )

    doc = {"clauses": clauses, "free_residues": free_residues}
    validate_clause_document(doc, target_cfg, condition)
    return doc


def validate_clause_document(
    doc: dict[str, Any],
    target_cfg: dict[str, Any],
    condition: str,
) -> None:
    """Fail-closed validation of a TalkFold clause_v1 edit.json document."""
    if condition not in ALLOWED_CONDITIONS:
        raise ValueError(f"unsupported condition {condition!r}")
    if not isinstance(doc, dict):
        raise ValueError("clause document must be a JSON object")
    if set(doc.keys()) != {"clauses", "free_residues"}:
        raise ValueError(f"clause document keys must be exactly {{'clauses', 'free_residues'}}, got {sorted(doc.keys())}")
    vc.check_no_host_paths_recursive(doc, prefix="clause_doc")
    _check_no_forbidden_mitnc_terms(doc, prefix="clause_doc")

    clauses = doc["clauses"]
    free_res = doc["free_residues"]
    if not isinstance(clauses, list) or not isinstance(free_res, list):
        raise ValueError("clauses and free_residues must be lists")

    if condition == "noop":
        if clauses != [] or free_res != []:
            raise ValueError("noop clause document must have empty clauses and free_residues")
        return

    expected_free = expand_ranges(target_cfg["free_residues_ranges"])
    if free_res != expected_free:
        raise ValueError(f"free_residues mismatch for {target_cfg['id']} ({condition})")
    core_tokens = set(auth_ranges_to_token_indices(target_cfg["core_auth_ranges"], target_cfg["auth_to_spec_offset"]))
    if set(free_res) & core_tokens:
        raise ValueError(f"free_residues overlaps conserved core for {target_cfg['id']}")

    expected_pairs = [(int(p["token_i"]), int(p["token_j"])) for p in target_cfg["pairs"]]
    if len(clauses) != len(expected_pairs):
        raise ValueError(f"expected {len(expected_pairs)} clauses for {target_cfg['id']}, got {len(clauses)}")

    for idx, (clause, (exp_i, exp_j)) in enumerate(zip(clauses, expected_pairs)):
        if not isinstance(clause, dict) or set(clause.keys()) != {"op", "anchor", "partners", "log_w"}:
            raise ValueError(f"clauses[{idx}] must have keys op, anchor, partners, log_w")
        if clause["op"] != "pair":
            raise ValueError(f"clauses[{idx}].op must be 'pair'")
        if isinstance(clause["anchor"], bool) or clause["anchor"] != exp_i:
            raise ValueError(f"clauses[{idx}].anchor expected {exp_i}, got {clause['anchor']!r}")
        if clause["partners"] != [exp_j]:
            raise ValueError(f"clauses[{idx}].partners expected [{exp_j}], got {clause['partners']!r}")
        log_w = clause["log_w"]
        if not isinstance(log_w, list) or len(log_w) != 64:
            raise ValueError(f"clauses[{idx}].log_w must be a list of 64 numbers")
        vals: list[float] = []
        for b_idx, v in enumerate(log_w):
            fv = _require_finite_number(v, f"clauses[{idx}].log_w[{b_idx}]")
            if not (LOG_W_FLOOR <= fv <= 0.0):
                raise ValueError(f"clauses[{idx}].log_w[{b_idx}]={fv} outside [{LOG_W_FLOOR}, 0.0]")
            vals.append(fv)
        if max(vals) != 0.0:
            raise ValueError(f"clauses[{idx}].log_w max must be 0.0, got {max(vals)}")
        peak_idx = vals.index(0.0)
        if not (CB_MIN_ANGSTROM <= BOLTZ2_BIN_CENTERS[peak_idx] <= CB_MAX_ANGSTROM):
            raise ValueError(
                f"clauses[{idx}] peak bin {peak_idx} ({BOLTZ2_BIN_CENTERS[peak_idx]:.2f} Å) "
                f"outside [{CB_MIN_ANGSTROM}, {CB_MAX_ANGSTROM}] Å"
            )


def _extract_simple_cif_cb(cif_path: Path, chain: str = "A") -> dict[int, tuple[float, float, float]]:
    """Minimal pure-stdlib reader for 1-based Boltz-2 C-beta (or C-alpha for GLY) coords."""
    if cif_path.is_symlink() or not cif_path.is_file():
        raise ValueError(f"baseline CIF must be a regular non-symlink file: {cif_path.name}")
    ca_map: dict[int, tuple[float, float, float]] = {}
    cb_map: dict[int, tuple[float, float, float]] = {}
    lines = cif_path.read_text(encoding="utf-8").splitlines()
    idx = 0
    n = len(lines)
    while idx < n:
        line = lines[idx].strip()
        if line == "loop_":
            idx += 1
            headers: list[str] = []
            while idx < n and lines[idx].strip().startswith("_"):
                headers.append(lines[idx].strip())
                idx += 1
            if headers and headers[0].startswith("_atom_site."):
                col = {h: i for i, h in enumerate(headers)}
                i_grp = col.get("_atom_site.group_PDB")
                i_atm = col.get("_atom_site.label_atom_id")
                i_alt = col.get("_atom_site.label_alt_id")
                i_ins = col.get("_atom_site.pdbx_PDB_ins_code")
                i_seq = col.get("_atom_site.auth_seq_id", col.get("_atom_site.label_seq_id"))
                i_chn = col.get("_atom_site.auth_asym_id", col.get("_atom_site.label_asym_id"))
                i_mdl = col.get("_atom_site.pdbx_PDB_model_num")
                i_x, i_y, i_z = col.get("_atom_site.Cartn_x"), col.get("_atom_site.Cartn_y"), col.get("_atom_site.Cartn_z")
                if None in (i_atm, i_seq, i_chn, i_x, i_y, i_z):
                    raise ValueError("baseline CIF _atom_site missing required columns")
                first_model: str | None = None
                while idx < n:
                    raw = lines[idx].strip()
                    if not raw or raw.startswith("#") or raw == "loop_" or raw.startswith("_") or raw.startswith("data_"):
                        break
                    parts = raw.split()
                    idx += 1
                    if len(parts) < len(headers):
                        continue
                    if i_grp is not None and parts[i_grp] != "ATOM":
                        continue
                    if i_mdl is not None:
                        if first_model is None:
                            first_model = parts[i_mdl]
                        elif parts[i_mdl] != first_model:
                            continue
                    if parts[i_chn] != chain:
                        continue
                    if i_alt is not None and parts[i_alt] not in (".", "?", "A"):
                        continue
                    if i_ins is not None and parts[i_ins] not in (".", "?"):
                        continue
                    atom_name = parts[i_atm].strip("'\"")
                    if atom_name not in ("CA", "CB"):
                        continue
                    try:
                        res_num = int(parts[i_seq])
                        xyz = (float(parts[i_x]), float(parts[i_y]), float(parts[i_z]))
                    except ValueError:
                        continue
                    if not all(math.isfinite(c) for c in xyz):
                        continue
                    if atom_name == "CA" and res_num not in ca_map:
                        ca_map[res_num] = xyz
                    elif atom_name == "CB" and res_num not in cb_map:
                        cb_map[res_num] = xyz
                continue
        idx += 1
    out: dict[int, tuple[float, float, float]] = {}
    for res_num, ca in ca_map.items():
        out[res_num] = cb_map.get(res_num, ca)
    return out


def _write_canonical_json(path: Path, payload: Any) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing to write through symlink: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _cmd_generate_clauses(args: argparse.Namespace) -> int:
    manifest = load_and_validate_manifest(args.manifest, repo_root=REPO_ROOT)
    sigma = float(manifest.get("steering_params", {}).get("sigma_angstrom", DEFAULT_SIGMA_ANGSTROM))
    out_dir = Path(args.out_dir)
    if out_dir.is_symlink():
        raise ValueError(f"out_dir must not be a symlink: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    if args.static_only:
        for tcfg in manifest["targets"]:
            tid = tcfg["id"]
            conds = ("noop",) if tcfg["clause_mode"] == "baseline_relative_cb" else ALLOWED_CONDITIONS
            for cond in conds:
                doc = build_clause_document(tcfg, cond, sigma=sigma)
                dst = out_dir / f"{tid}_{cond}.json"
                _write_canonical_json(dst, doc)
                written.append(dst)
    else:
        if not args.target or not args.baseline_cif:
            raise ValueError("must specify either --static-only OR both --target and --baseline-cif")
        by_id = {t["id"]: t for t in manifest["targets"]}
        if args.target not in by_id:
            raise ValueError(f"unknown target {args.target!r}; expected one of {list(by_id.keys())}")
        tcfg = by_id[args.target]
        cb_coords = _extract_simple_cif_cb(Path(args.baseline_cif), chain="A")
        baseline_map: dict[tuple[int, int], float] = {}
        for pair in tcfg["pairs"]:
            ti, tj = int(pair["token_i"]), int(pair["token_j"])
            # Boltz-2 1-based seq_id = 0-based token_index + 1
            if (ti + 1) not in cb_coords or (tj + 1) not in cb_coords:
                raise ValueError(
                    f"baseline CIF missing C-beta/C-alpha coordinates for 1-based residues ({ti + 1}, {tj + 1})"
                )
            p1, p2 = cb_coords[ti + 1], cb_coords[tj + 1]
            baseline_map[(ti, tj)] = math.dist(p1, p2)
        for cond in ALLOWED_CONDITIONS:
            doc = build_clause_document(tcfg, cond, baseline_cb_by_pair=baseline_map, sigma=sigma)
            dst = out_dir / f"{tcfg['id']}_{cond}.json"
            _write_canonical_json(dst, doc)
            written.append(dst)

    print(f"OK: generated {len(written)} clause file(s) in {out_dir.name}: " + ", ".join(p.name for p in written))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Colab Wave 3 TalkFold conformational steering manifest validator & scorecard CLI."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST_PATH,
        help="Path to wave3_manifest.json",
    )
    parser.add_argument(
        "--check-manifest",
        action="store_true",
        help="Validate wave3_manifest.json and exit 0 (valid) or 2 (invalid).",
    )
    subparsers = parser.add_subparsers(dest="command")

    gen_p = subparsers.add_parser("generate-clauses", help="Emit deterministic C-beta clause_v1 JSON files.")
    gen_p.add_argument("--static-only", action="store_true", help="Emit static dual-state & noop clauses only.")
    gen_p.add_argument("--target", type=str, default=None, help="Target id for baseline-relative generation.")
    gen_p.add_argument("--baseline-cif", type=Path, default=None, help="Baseline b0_sample_0.cif path.")
    gen_p.add_argument("--out-dir", type=Path, default=DEFAULT_CLAUSES_DIR, help="Output directory for clause JSONs.")

    args = parser.parse_args(argv)
    if args.check_manifest:
        try:
            manifest = load_and_validate_manifest(args.manifest, repo_root=REPO_ROOT)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        ids = ",".join(t["id"] for t in manifest["targets"])
        print(f"OK: {manifest['schema_version']} targets=[{ids}] cu_ceiling={manifest['cu_ceiling']}")
        return 0
    if args.command == "generate-clauses":
        try:
            return _cmd_generate_clauses(args)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
