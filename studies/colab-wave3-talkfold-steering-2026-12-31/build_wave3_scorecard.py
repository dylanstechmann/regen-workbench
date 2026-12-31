#!/usr/bin/env python3
"""Pure-stdlib manifest validator, clause builder, and scorecard engine for Colab Wave 3 TalkFold study.

AI-assisted personal hobby and learning prototype for ``regen-workbench``.
All structural, distance, and scorecard evaluations remain strictly bounded at
``evidence_tier = "in_silico_or_synthetic_only"`` with
``confirmatory_claim_allowed = False``.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tempfile
from typing import Any, Sequence

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
DEFAULT_MANIFEST_PATH = STUDY_DIR / "wave3_manifest.json"
DEFAULT_CLAUSES_DIR = STUDY_DIR / "clauses"
DEFAULT_SCORECARD_PATH = STUDY_DIR / "wave3_scorecard.json"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import regen_talkfold as rtf  # noqa: E402
import regen_vc_common as vc  # noqa: E402

MANIFEST_SCHEMA = "colab-wave3-talkfold-manifest/1"
SCORECARD_SCHEMA = "colab-wave3-talkfold-scorecard/1"
MAX_CU_CEILING = 15.0
MAX_CIF_BYTES = 50 * 1024 * 1024
MAX_RANGE_SPAN = 100_000
EXPECTED_TARGET_IDS: tuple[str, ...] = ("tada8e", "bclxl", "ccr5")
ALLOWED_CLAUSE_MODES: frozenset[str] = frozenset({"baseline_relative_cb", "dual_state_cb"})
ALLOWED_CONDITIONS: tuple[str, ...] = ("forward", "noop", "reverse")
ALLOWED_BINARY_CHECK_STATUSES: frozenset[str] = frozenset({"pass", "fail"})
ALLOWED_FORWARD_CHECK_STATUSES: frozenset[str] = frozenset({"pass", "fail", "baseline_already_near_target"})

CB_MIN_ANGSTROM = 2.5
CB_MAX_ANGSTROM = 21.5
DEFAULT_SIGMA_ANGSTROM = 1.2
MIN_SIGMA_ANGSTROM = 1e-6
LOG_W_FLOOR = -50.0

# Supplemental secret prefix filter covering providers documented in docs/COMPUTE_PROVIDERS.md.
_EXTRA_SECRET_RE = re.compile(
    r"(?:jf_(?:live|test)_[A-Za-z0-9_-]{8,}|omtx_[A-Za-z0-9_-]{8,}|"
    r"AKIA[0-9A-Z]{16}|\b(?:ak|as)-[A-Za-z0-9]{16,}\b)"
)

# Frozen Wave 3 distogram bin centers (64 edges from 2.0..22.0 A -> 63 midpoints + 22.0 A overflow).
# Note: upstream Boltz-2 distogramv2 uses 63 boundaries torch.linspace(2.0, 22.0, 63) (bin 0 <= 2.0 A,
# bins 1..62 width 20/62 = 0.3226 A, bin 63 > 22.0 A), giving a 0.06..0.315 A (0..1 bin) low offset vs
# this frozen Wave 3 parameterization (modest relative to sigma=1.2 A). Kept frozen here so Wave 3
# clauses remain bit-for-bit reproducible; future waves should adopt explicit 63-boundary binning.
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
    """Reject forbidden LicenseRef-MITNC-1.0 terms and credential patterns recursively without echoing keys."""
    pending: list[tuple[Any, str]] = [(obj, prefix)]
    while pending:
        item, label = pending.pop()
        if isinstance(item, str):
            low = item.lower()
            for term in rtf.FORBIDDEN_MODEL_SUBSTRINGS:
                if term in low:
                    raise ValueError(f"{label} contains forbidden LicenseRef-MITNC-1.0 term")
            if rtf.SECRET_LIKE_RE.search(item) or _EXTRA_SECRET_RE.search(item):
                raise ValueError(f"{label} appears to contain a credential or secret token")
        elif isinstance(item, dict):
            for k, v in item.items():
                if isinstance(k, str):
                    pending.append((k, f"{label}.<key>"))
                pending.append((v, f"{label}[key]"))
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
        if hi - lo > MAX_RANGE_SPAN:
            raise ValueError(f"{label}[{idx}] span ({hi - lo}) exceeds maximum limit ({MAX_RANGE_SPAN})")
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
    if not isinstance(pdb_id, str) or not rtf.PDB_ID_RE.fullmatch(pdb_id):
        raise ValueError(f"{label}.pdb_id must be a 4-character PDB ID")
    if not isinstance(chain, str) or not rtf.CHAIN_ID_RE.fullmatch(chain):
        raise ValueError(f"{label}.chain must be a valid chain ID")
    sha = ref.get("sha256")
    if sha is not None and (not isinstance(sha, str) or not rtf.SHA256_RE.fullmatch(sha)):
        raise ValueError(f"{label}.sha256 must be null or a 64-char lowercase hex SHA-256")
    nbytes = ref.get("bytes")
    if nbytes is not None and (isinstance(nbytes, bool) or not isinstance(nbytes, int) or nbytes <= 0):
        raise ValueError(f"{label}.bytes must be null or a positive integer")
    return ref


def _require_finite_number(val: Any, label: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    try:
        fv = float(val)
    except OverflowError as exc:
        raise ValueError(f"{label} overflows finite float range") from exc
    if not math.isfinite(fv):
        raise ValueError(f"{label} must be a finite number")
    return fv


def _reject_symlink_in_relpath(root: Path, rel_posix: PurePosixPath, label: str) -> Path:
    cur = root
    for part in rel_posix.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"{label} must not traverse a symlink: {part}")
    return cur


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

    sp = data.get("steering_params")
    if sp is not None:
        if not isinstance(sp, dict):
            raise ValueError("manifest.steering_params must be a JSON object")
        if "sigma_angstrom" in sp:
            sig = _require_finite_number(sp["sigma_angstrom"], "manifest.steering_params.sigma_angstrom")
            if sig < MIN_SIGMA_ANGSTROM:
                raise ValueError("manifest.steering_params.sigma_angstrom must be positive")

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
        if (
            not isinstance(spec_rel, str)
            or not spec_rel
            or "\\" in spec_rel
            or spec_rel.startswith("/")
        ):
            raise ValueError(f"{t_label}.spec_relpath must be a safe POSIX repo-relative path")
        rel_posix = PurePosixPath(spec_rel)
        if any(p in ("..", "", ".") for p in rel_posix.parts):
            raise ValueError(f"{t_label}.spec_relpath must not contain traversal segments")
        spec_unres = _reject_symlink_in_relpath(root_resolved, rel_posix, f"{t_label}.spec_relpath")
        spec_path = spec_unres.resolve()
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
        for ck in ("forward_clamp_max_cb", "reverse_clamp_min_cb"):
            if target.get(ck) is not None:
                cv = _require_finite_number(target[ck], f"{t_label}.{ck}")
                if not (CB_MIN_ANGSTROM <= cv <= CB_MAX_ANGSTROM):
                    raise ValueError(f"{t_label}.{ck} ({cv}) must lie in [{CB_MIN_ANGSTROM}, {CB_MAX_ANGSTROM}]")

        free_ranges = _validate_int_ranges(target.get("free_residues_ranges"), f"{t_label}.free_residues_ranges")
        if any(lo < 0 or hi >= seq_len for lo, hi in free_ranges):
            raise ValueError(f"{t_label}.free_residues_ranges out of bounds for sequence length {seq_len}")
        free_tokens = expand_ranges(free_ranges)

        core_auth_ranges = _validate_int_ranges(target.get("core_auth_ranges"), f"{t_label}.core_auth_ranges")
        if any(lo + offset - 1 < 0 or hi + offset - 1 >= seq_len for lo, hi in core_auth_ranges):
            raise ValueError(f"{t_label}.core_auth_ranges map outside sequence length {seq_len}")
        core_tokens = auth_ranges_to_token_indices(core_auth_ranges, offset)

        overlap = sorted(set(free_tokens) & set(core_tokens))
        if overlap:
            raise ValueError(
                f"{t_label}.free_residues overlaps conserved core tokens: {overlap[:10]}"
            )

        local_auth_ranges = _validate_int_ranges(target.get("local_auth_ranges"), f"{t_label}.local_auth_ranges")
        if any(lo + offset - 1 < 0 or hi + offset - 1 >= seq_len for lo, hi in local_auth_ranges):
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
    t_cb = _require_finite_number(target_cb, "target_cb")
    if not (CB_MIN_ANGSTROM <= t_cb <= CB_MAX_ANGSTROM):
        raise ValueError(
            f"target_cb ({t_cb}) must stay strictly inside [{CB_MIN_ANGSTROM}, {CB_MAX_ANGSTROM}] Å "
            "to avoid Boltz-2 distogram bin-0/bin-63 overflow"
        )
    s = _require_finite_number(sigma, "sigma")
    if s < MIN_SIGMA_ANGSTROM:
        raise ValueError(f"sigma ({s}) must be >= {MIN_SIGMA_ANGSTROM}")
    raw: list[float] = []
    for center in BOLTZ2_BIN_CENTERS:
        z = abs(center - t_cb) / s
        # Clamp extreme z before squaring to avoid OverflowError while preserving peak ordering
        raw.append(-0.5 * (min(z, 1e6) ** 2))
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
        hi = min(hi, _require_finite_number(target_cfg["forward_clamp_max_cb"], "forward_clamp_max_cb"))
    if condition == "reverse" and target_cfg.get("reverse_clamp_min_cb") is not None:
        lo = max(lo, _require_finite_number(target_cfg["reverse_clamp_min_cb"], "reverse_clamp_min_cb"))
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


def _open_regular_nofollow(path: Path, *, max_bytes: int) -> int:
    """Open a regular non-symlink file descriptor with O_NOFOLLOW and size cap."""
    p = Path(path)
    if p.is_symlink():
        raise ValueError(f"refusing symlink input: {p.name}")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(p, flags)
    except OSError as exc:
        raise ValueError(f"cannot open regular non-symlink file {p.name}: {exc}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"input must be a regular file: {p.name}")
        if st.st_size > max_bytes:
            raise ValueError(f"file exceeds {max_bytes} byte limit: {p.name}")
    except Exception:
        os.close(fd)
        raise
    return fd


def _sha256_file(path: Path, *, max_bytes: int = MAX_CIF_BYTES) -> tuple[str, int]:
    """Stream-hash a regular non-symlink file enforcing an upper byte bound."""
    fd = _open_regular_nofollow(path, max_bytes=max_bytes)
    hasher = hashlib.sha256()
    total = 0
    with os.fdopen(fd, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"file exceeds {max_bytes} byte limit while reading: {path.name}")
            hasher.update(chunk)
    return hasher.hexdigest(), total


def _read_json_nofollow_and_hash(path: Path, *, max_bytes: int = vc.MAX_REQUEST_BYTES) -> tuple[Any, str, int]:
    """Read, hash, and strictly decode a bounded non-symlink JSON file in a single pass."""
    fd = _open_regular_nofollow(path, max_bytes=max_bytes)
    chunks: list[bytes] = []
    total = 0
    with os.fdopen(fd, "rb") as handle:
        while True:
            chunk = handle.read(min(1024 * 1024, max_bytes - total + 1))
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"JSON file exceeds {max_bytes} byte limit: {path.name}")
            chunks.append(chunk)
    blob = b"".join(chunks)
    sha = hashlib.sha256(blob).hexdigest()
    parsed = vc.decode_json(blob, max_bytes=max_bytes, label=path.name)
    return parsed, sha, total


def _tokenize_mmcif_line(line: str) -> list[str]:
    """Tokenize a single mmCIF data row, respecting single/double quoted strings."""
    tokens: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        while i < n and line[i] in " \t":
            i += 1
        if i >= n:
            break
        ch = line[i]
        if ch == "#":
            break
        if ch in ("'", '"'):
            quote = ch
            i += 1
            start = i
            while i < n:
                if line[i] == quote and (i + 1 == n or line[i + 1] in " \t"):
                    break
                i += 1
            tokens.append(line[start:i])
            if i < n and line[i] == quote:
                i += 1
        else:
            start = i
            while i < n and line[i] not in " \t":
                i += 1
            tokens.append(line[start:i])
    return tokens


def _parse_mmcif_ca_cb_with_digest(
    cif_path: Path,
    chain_id: str,
) -> tuple[
    dict[int, tuple[str, tuple[float, float, float]]],
    dict[int, tuple[str, tuple[float, float, float]]],
    str,
    int,
]:
    """Single-pass streaming mmCIF parser returning (ca_map, cb_map, sha256, bytes)."""
    path = Path(cif_path)
    if not isinstance(chain_id, str) or not chain_id:
        raise ValueError("chain_id must be a non-empty string")

    fd = _open_regular_nofollow(path, max_bytes=MAX_CIF_BYTES)
    hasher = hashlib.sha256()
    total_bytes = 0

    ca_best: dict[int, tuple[tuple[int, float, str], str, str, tuple[float, float, float]]] = {}
    cb_candidates: dict[int, dict[str, tuple[tuple[int, float, str], str, tuple[float, float, float]]]] = {}

    seen_data_block = False
    in_semicolon_block = False
    mode = "scan"  # 'scan' | 'headers' | 'atom_rows'
    headers: list[str] = []
    col_idx: dict[str, int | None] = {}
    first_model: str | None = None

    def _begin_atom_loop(hdrs: list[str]) -> bool:
        if not hdrs or not hdrs[0].startswith("_atom_site."):
            return False
        col = {h: i for i, h in enumerate(hdrs)}
        i_atm = col.get("_atom_site.label_atom_id")
        i_seq = col.get("_atom_site.auth_seq_id")
        if i_seq is None:
            i_seq = col.get("_atom_site.label_seq_id")
        i_chn = col.get("_atom_site.auth_asym_id")
        if i_chn is None:
            i_chn = col.get("_atom_site.label_asym_id")
        i_comp = col.get("_atom_site.auth_comp_id")
        if i_comp is None:
            i_comp = col.get("_atom_site.label_comp_id")
        i_x = col.get("_atom_site.Cartn_x")
        i_y = col.get("_atom_site.Cartn_y")
        i_z = col.get("_atom_site.Cartn_z")
        if None in (i_atm, i_seq, i_chn, i_comp, i_x, i_y, i_z):
            raise ValueError(f"mmCIF _atom_site missing required columns in {path.name}")
        col_idx.clear()
        col_idx.update(
            {
                "grp": col.get("_atom_site.group_PDB"),
                "atm": i_atm,
                "alt": col.get("_atom_site.label_alt_id"),
                "ins": col.get("_atom_site.pdbx_PDB_ins_code"),
                "seq": i_seq,
                "chn": i_chn,
                "comp": i_comp,
                "occ": col.get("_atom_site.occupancy"),
                "mdl": col.get("_atom_site.pdbx_PDB_model_num"),
                "x": i_x,
                "y": i_y,
                "z": i_z,
                "ncols": len(hdrs),
            }
        )
        return True

    def _process_atom_row(row_strip: str) -> None:
        nonlocal first_model
        parts = _tokenize_mmcif_line(row_strip)
        if len(parts) != col_idx["ncols"]:
            return
        i_grp = col_idx["grp"]
        if i_grp is not None and parts[i_grp] != "ATOM":
            return
        if parts[col_idx["chn"]] != chain_id:  # type: ignore[index]
            return
        i_mdl = col_idx["mdl"]
        if i_mdl is not None:
            if first_model is None:
                first_model = parts[i_mdl]
            elif parts[i_mdl] != first_model:
                return
        i_ins = col_idx["ins"]
        if i_ins is not None and parts[i_ins] not in (".", "?", ""):
            return
        atom_name = parts[col_idx["atm"]]  # type: ignore[index]
        if atom_name not in ("CA", "CB"):
            return
        alt_id = parts[col_idx["alt"]] if col_idx["alt"] is not None else "."  # type: ignore[index]
        try:
            res_num = int(parts[col_idx["seq"]])  # type: ignore[index]
            x = float(parts[col_idx["x"]])  # type: ignore[index]
            y = float(parts[col_idx["y"]])  # type: ignore[index]
            z = float(parts[col_idx["z"]])  # type: ignore[index]
            i_occ = col_idx["occ"]
            occ = float(parts[i_occ]) if (i_occ is not None and parts[i_occ] not in (".", "?")) else 1.0
        except ValueError as exc:
            raise ValueError(f"malformed numeric field in {path.name} for chain {chain_id!r} {atom_name}") from exc
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z) and math.isfinite(occ)):
            raise ValueError(f"nonfinite coordinate in {path.name} residue {res_num}")
        is_primary_alt = 1 if alt_id in (".", "?", "") else 0
        alt_tie = chr(255 - min(255, ord(alt_id[0]))) if alt_id else ""
        rank = (is_primary_alt, occ, alt_tie)
        comp = parts[col_idx["comp"]].upper()  # type: ignore[index]
        if atom_name == "CA":
            prev = ca_best.get(res_num)
            if prev is None or rank > prev[0]:
                ca_best[res_num] = (rank, alt_id, comp, (x, y, z))
        else:
            per_res = cb_candidates.setdefault(res_num, {})
            prev_cb = per_res.get(alt_id)
            if prev_cb is None or rank > prev_cb[0]:
                per_res[alt_id] = (rank, comp, (x, y, z))

    with os.fdopen(fd, "rb") as handle:
        for raw_bytes in handle:
            total_bytes += len(raw_bytes)
            if total_bytes > MAX_CIF_BYTES:
                raise ValueError(f"mmCIF exceeds {MAX_CIF_BYTES} byte limit: {path.name}")
            hasher.update(raw_bytes)
            try:
                raw_line = raw_bytes.decode("utf-8").rstrip("\r\n")
            except UnicodeDecodeError as exc:
                raise ValueError(f"mmCIF is not valid UTF-8: {path.name}") from exc

            if in_semicolon_block:
                if raw_line.startswith(";"):
                    in_semicolon_block = False
                continue

            if mode == "headers":
                stripped = raw_line.strip()
                if stripped.startswith("_"):
                    headers.append(stripped)
                    continue
                if _begin_atom_loop(headers):
                    mode = "atom_rows"
                else:
                    mode = "scan"
                # Fall through to handle current line without skipping it!

            if mode == "atom_rows":
                row_strip = raw_line.strip()
                if (
                    not row_strip
                    or row_strip.startswith("#")
                    or row_strip == "loop_"
                    or row_strip.startswith("_")
                    or row_strip.startswith("data_")
                    or raw_line.startswith(";")
                ):
                    mode = "scan"
                    # Fall through so loop_/data_/semicolon is handled cleanly
                else:
                    _process_atom_row(row_strip)
                    continue

            if raw_line.startswith(";"):
                in_semicolon_block = True
                continue
            stripped = raw_line.strip()
            if stripped.startswith("data_"):
                if seen_data_block:
                    break  # Ignore subsequent data_ blocks
                seen_data_block = True
                continue
            if stripped == "loop_":
                headers = []
                mode = "headers"
                continue

    if not ca_best:
        raise ValueError(f"no ATOM CA coordinates found for chain {chain_id!r} in {path.name}")

    ca_map: dict[int, tuple[str, tuple[float, float, float]]] = {}
    cb_map: dict[int, tuple[str, tuple[float, float, float]]] = {}
    for res_num, (_, ca_alt, comp, xyz) in ca_best.items():
        ca_map[res_num] = (comp, xyz)
        per_res = cb_candidates.get(res_num)
        if not per_res:
            cb_map[res_num] = (comp, xyz)
        elif ca_alt in per_res:
            _, cb_comp, cb_xyz = per_res[ca_alt]
            cb_map[res_num] = (cb_comp, cb_xyz)
        else:
            # Prefer blank altloc if present, otherwise highest-ranked CB conformer
            best_cb = max(per_res.values(), key=lambda entry: entry[0])
            cb_map[res_num] = (best_cb[1], best_cb[2])

    return ca_map, cb_map, hasher.hexdigest(), total_bytes


def parse_mmcif_ca_cb(
    cif_path: Path,
    chain_id: str,
) -> tuple[
    dict[int, tuple[str, tuple[float, float, float]]],
    dict[int, tuple[str, tuple[float, float, float]]],
]:
    """Parse ATOM CA and CB coordinates for one chain keyed by integer auth_seq_id.

    Glycine (or sidechain-truncated residues without CB) fall back to CA in cb_map,
    matching Boltz-2's C-beta distogram convention. Refuses symlinks and >50 MiB files.
    """
    ca_map, cb_map, _, _ = _parse_mmcif_ca_cb_with_digest(cif_path, chain_id)
    return ca_map, cb_map


# ---------------------------------------------------------------------------
# Pure-stdlib 3x3 proper-rotation Kabsch superposition (det(R) == +1)
# ---------------------------------------------------------------------------

def _dot3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross3(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm3(a: tuple[float, float, float]) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _det3(m: Sequence[Sequence[float]]) -> float:
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _mat3_vec(m: Sequence[Sequence[float]], v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _jacobi_eig_sym3(sym: list[list[float]]) -> tuple[list[float], list[tuple[float, float, float]]]:
    """Symmetric 3x3 Jacobi eigendecomposition returning eigenvalues descending + right-handed eigenvectors."""
    a = [[float(sym[r][c]) for c in range(3)] for r in range(3)]
    v = [[1.0 if r == c else 0.0 for c in range(3)] for r in range(3)]

    for _ in range(60):
        p, q = 0, 1
        max_off = abs(a[0][1])
        for r, c in ((0, 2), (1, 2)):
            if abs(a[r][c]) > max_off:
                max_off = abs(a[r][c])
                p, q = r, c
        max_diag = max(abs(a[0][0]), abs(a[1][1]), abs(a[2][2]), 1.0)
        if max_off <= 1e-15 * max_diag:
            break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        tau = (aqq - app) / (2.0 * apq)
        denom = abs(tau) + math.hypot(1.0, tau)
        t = (1.0 / denom) if tau >= 0.0 else (-1.0 / denom)
        c_ang = 1.0 / math.hypot(1.0, t)
        s_ang = t * c_ang

        a[p][p] = app - t * apq
        a[q][q] = aqq + t * apq
        a[p][q] = 0.0
        a[q][p] = 0.0
        for r in range(3):
            if r != p and r != q:
                arp, arq = a[r][p], a[r][q]
                a[r][p] = a[p][r] = c_ang * arp - s_ang * arq
                a[r][q] = a[q][r] = s_ang * arp + c_ang * arq
        for r in range(3):
            vrp, vrq = v[r][p], v[r][q]
            v[r][p] = c_ang * vrp - s_ang * vrq
            v[r][q] = s_ang * vrp + c_ang * vrq

    order = sorted(range(3), key=lambda k: a[k][k], reverse=True)
    eigs = [a[k][k] for k in order]
    if not all(math.isfinite(ev) for ev in eigs):
        raise ValueError("nonfinite eigenvalue in 3x3 Kabsch decomposition")
    cols = [(v[0][k], v[1][k], v[2][k]) for k in order]

    norm_cols: list[tuple[float, float, float]] = []
    for col in cols:
        nrm = _norm3(col)
        if nrm <= 0.0 or not math.isfinite(nrm):
            raise ValueError("degenerate eigenvector in 3x3 Kabsch decomposition")
        norm_cols.append((col[0] / nrm, col[1] / nrm, col[2] / nrm))
    v_mat = [[norm_cols[c][r] for c in range(3)] for r in range(3)]
    if _det3(v_mat) < 0.0:
        c2 = norm_cols[2]
        norm_cols[2] = (-c2[0], -c2[1], -c2[2])
    return eigs, norm_cols


def _orthogonal_unit_vector(u: tuple[float, float, float]) -> tuple[float, float, float]:
    axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    least = min(axes, key=lambda ax: abs(_dot3(u, ax)))
    cr = _cross3(u, least)
    nrm = _norm3(cr)
    return (cr[0] / nrm, cr[1] / nrm, cr[2] / nrm)


def kabsch_superpose(
    mobile: list[tuple[float, float, float]],
    reference: list[tuple[float, float, float]],
) -> tuple[list[list[float]], tuple[float, float, float], tuple[float, float, float], float]:
    """Compute optimal proper rotation R (det(R) == +1) mapping mobile onto reference.

    Returns ``(R_3x3, mobile_centroid, ref_centroid, rmsd)`` where aligned points are
    ``R @ (p - mobile_centroid) + ref_centroid``.
    """
    if len(mobile) != len(reference):
        raise ValueError(f"mobile ({len(mobile)}) and reference ({len(reference)}) lengths differ")
    n = len(mobile)
    if n < 3:
        raise ValueError(f"kabsch_superpose requires at least 3 points, got {n}")
    for idx, (pm, pr) in enumerate(zip(mobile, reference)):
        if len(pm) != 3 or len(pr) != 3:
            raise ValueError(f"point {idx} must be a 3-tuple")
        if not (all(math.isfinite(float(c)) for c in pm) and all(math.isfinite(float(c)) for c in pr)):
            raise ValueError(f"nonfinite coordinate at point {idx}")

    mc = (
        sum(p[0] for p in mobile) / n,
        sum(p[1] for p in mobile) / n,
        sum(p[2] for p in mobile) / n,
    )
    rc = (
        sum(q[0] for q in reference) / n,
        sum(q[1] for q in reference) / n,
        sum(q[2] for q in reference) / n,
    )
    p_c = [(p[0] - mc[0], p[1] - mc[1], p[2] - mc[2]) for p in mobile]
    q_c = [(q[0] - rc[0], q[1] - rc[1], q[2] - rc[2]) for q in reference]

    # Rescale centered point clouds before forming H = P^T Q and S = H^T H to avoid underflow/overflow
    scale_p = max((max(abs(c) for c in p) for p in p_c), default=0.0)
    scale_q = max((max(abs(c) for c in q) for q in q_c), default=0.0)
    if scale_p <= 0.0 or scale_q <= 0.0:
        r_mat = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    else:
        h = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
        for pi, qi in zip(p_c, q_c):
            ps = (pi[0] / scale_p, pi[1] / scale_p, pi[2] / scale_p)
            qs = (qi[0] / scale_q, qi[1] / scale_q, qi[2] / scale_q)
            for r in range(3):
                for c in range(3):
                    h[r][c] += ps[r] * qs[c]
        h_scale = max(abs(h[r][c]) for r in range(3) for c in range(3))
        if h_scale <= 1e-15:
            r_mat = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
        else:
            hn = [[h[r][c] / h_scale for c in range(3)] for r in range(3)]
            sym = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]
            for r in range(3):
                for c in range(3):
                    sym[r][c] = hn[0][r] * hn[0][c] + hn[1][r] * hn[1][c] + hn[2][r] * hn[2][c]

            eigs, v_cols = _jacobi_eig_sym3(sym)
            s0 = math.sqrt(max(0.0, eigs[0]))
            s1 = math.sqrt(max(0.0, eigs[1]))

            if s0 <= 1e-12:
                r_mat = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
            else:
                hv0 = _mat3_vec(hn, v_cols[0])
                n0 = _norm3(hv0)
                if n0 <= 1e-12:
                    r_mat = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
                else:
                    u0 = (hv0[0] / n0, hv0[1] / n0, hv0[2] / n0)
                    if s1 > 1e-12 * max(1.0, s0):
                        hv1 = _mat3_vec(hn, v_cols[1])
                        proj = _dot3(hv1, u0)
                        w1 = (hv1[0] - proj * u0[0], hv1[1] - proj * u0[1], hv1[2] - proj * u0[2])
                        n1 = _norm3(w1)
                        u1 = (w1[0] / n1, w1[1] / n1, w1[2] / n1) if n1 > 1e-12 else _orthogonal_unit_vector(u0)
                    else:
                        u1 = _orthogonal_unit_vector(u0)

                    # Because det(V) == +1, choosing u2 = u0 x u1 guarantees det(U) == +1 and
                    # det(R) = det(V U^T) == +1 while matching the exact SO(3) optimal Kabsch solution.
                    u2 = _cross3(u0, u1)
                    u_cols = (u0, u1, u2)
                    r_mat = [
                        [
                            v_cols[0][r] * u_cols[0][c]
                            + v_cols[1][r] * u_cols[1][c]
                            + v_cols[2][r] * u_cols[2][c]
                            for c in range(3)
                        ]
                        for r in range(3)
                    ]

    if abs(_det3(r_mat) - 1.0) > 1e-6:
        raise ValueError(f"Kabsch rotation determinant invariant violated: det={_det3(r_mat)}")

    # Scale-safe RMSD calculation
    err_scale = max(scale_p, scale_q, 1.0)
    sq_err = 0.0
    for pi, qi in zip(p_c, q_c):
        rot_p = _mat3_vec(r_mat, pi)
        dx = (rot_p[0] - qi[0]) / err_scale
        dy = (rot_p[1] - qi[1]) / err_scale
        dz = (rot_p[2] - qi[2]) / err_scale
        sq_err += dx * dx + dy * dy + dz * dz
    rmsd = math.sqrt(sq_err / n) * err_scale
    return r_mat, mc, rc, rmsd


def core_aligned_local_rmsd(
    cand_ca: dict[int, tuple[str, tuple[float, float, float]]],
    ref_ca: dict[int, tuple[str, tuple[float, float, float]]],
    *,
    core_auth_ids: list[int],
    local_auth_ids: list[int],
    auth_to_spec_offset: int,
) -> dict[str, Any]:
    """Superpose candidate onto reference over shared core auth_seq_ids, then score local RMSD."""
    req_core = sorted(set(core_auth_ids))
    req_local = sorted(set(local_auth_ids))
    matched_core = [a for a in req_core if a in ref_ca and (a + auth_to_spec_offset) in cand_ca]
    if len(matched_core) < 3:
        raise ValueError(
            f"core_aligned_local_rmsd requires >= 3 matched core C-alphas, found {len(matched_core)}"
        )
    matched_local = [a for a in req_local if a in ref_ca and (a + auth_to_spec_offset) in cand_ca]
    if len(matched_local) < 3:
        raise ValueError(
            f"core_aligned_local_rmsd requires >= 3 matched local C-alphas, found {len(matched_local)}"
        )

    cand_core_pts = [cand_ca[a + auth_to_spec_offset][1] for a in matched_core]
    ref_core_pts = [ref_ca[a][1] for a in matched_core]
    r_mat, mc, rc, core_rmsd = kabsch_superpose(cand_core_pts, ref_core_pts)

    sq_err = 0.0
    for a in matched_local:
        p = cand_ca[a + auth_to_spec_offset][1]
        q = ref_ca[a][1]
        pc = (p[0] - mc[0], p[1] - mc[1], p[2] - mc[2])
        rot = _mat3_vec(r_mat, pc)
        aligned = (rot[0] + rc[0], rot[1] + rc[1], rot[2] + rc[2])
        dx = aligned[0] - q[0]
        dy = aligned[1] - q[1]
        dz = aligned[2] - q[2]
        sq_err += dx * dx + dy * dy + dz * dz
    local_rmsd = math.sqrt(sq_err / len(matched_local))

    return {
        "core_matched_count": len(matched_core),
        "core_requested_count": len(req_core),
        "core_rmsd_ca": round(core_rmsd, 6),
        "det_r": round(_det3(r_mat), 9),
        "local_matched_count": len(matched_local),
        "local_requested_count": len(req_local),
        "local_rmsd_ca": round(local_rmsd, 6),
    }


def _pair_distances(
    coord_map: dict[int, tuple[str, tuple[float, float, float]]],
    pairs: Sequence[dict[str, Any]],
    *,
    key_mode: str,
) -> list[dict[str, Any]]:
    """Compute pairwise distances keyed by 1-based spec seq ('spec') or PDB auth_seq_id ('auth')."""
    out: list[dict[str, Any]] = []
    for pair in pairs:
        if key_mode == "spec":
            ki, kj = int(pair["token_i"]) + 1, int(pair["token_j"]) + 1
        elif key_mode == "auth":
            ki, kj = int(pair["auth_i"]), int(pair["auth_j"])
        else:
            raise ValueError(f"unknown key_mode {key_mode!r}")
        if ki not in coord_map or kj not in coord_map:
            raise ValueError(f"missing residue coordinates for pair {pair['label']} ({ki}, {kj})")
        d = math.dist(coord_map[ki][1], coord_map[kj][1])
        out.append({"distance": round(d, 4), "label": pair["label"]})
    return out


def _triad_ca_distances(
    ca_map: dict[int, tuple[str, tuple[float, float, float]]],
    triad_auth: Sequence[int],
    *,
    offset: int,
    key_mode: str,
) -> dict[str, float]:
    ids = list(triad_auth)
    res: dict[str, float] = {}
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            ai, aj = ids[i], ids[j]
            ki = (ai + offset) if key_mode == "spec" else ai
            kj = (aj + offset) if key_mode == "spec" else aj
            if ki not in ca_map or kj not in ca_map:
                raise ValueError(f"missing catalytic triad CA coordinates for ({ki}, {kj})")
            res[f"{ai}-{aj}"] = round(math.dist(ca_map[ki][1], ca_map[kj][1]), 4)
    return res


def _validate_cu_audit(audit: Any, cu_ceiling: float, label: str = "cu_audit") -> dict[str, Any]:
    if not isinstance(audit, dict):
        raise ValueError(f"{label} must be a JSON object")
    vc.check_no_host_paths_recursive(audit, prefix=label)
    _check_no_forbidden_mitnc_terms(audit, prefix=label)
    cu_delta = _require_finite_number(audit.get("cu_delta"), f"{label}.cu_delta")
    if cu_delta < 0.0 or cu_delta > cu_ceiling:
        raise ValueError(f"{label}.cu_delta ({cu_delta}) violates Wave 3 ceiling [0.0, {cu_ceiling}]")
    if audit.get("sessions_clear_after") is not True:
        raise ValueError(f"{label}.sessions_clear_after must be true")
    elapsed = _require_finite_number(audit.get("elapsed_wall_seconds", 0.0), f"{label}.elapsed_wall_seconds")
    if elapsed < 0.0:
        raise ValueError(f"{label}.elapsed_wall_seconds must be non-negative")
    start_cu = _require_finite_number(audit.get("start_balance_cu", 0.0), f"{label}.start_balance_cu")
    end_cu = _require_finite_number(audit.get("end_balance_cu", 0.0), f"{label}.end_balance_cu")
    if start_cu < 0.0 or end_cu < 0.0:
        raise ValueError(f"{label} start/end balances must be non-negative")
    if (start_cu > 0.0 or end_cu > 0.0) and abs((start_cu - end_cu) - cu_delta) > 0.05:
        raise ValueError(
            f"{label} CU arithmetic inconsistent: start({start_cu}) - end({end_cu}) != cu_delta({cu_delta})"
        )
    return {
        "cu_ceiling": cu_ceiling,
        "cu_delta": round(cu_delta, 4),
        "elapsed_wall_seconds": elapsed,
        "end_balance_cu": end_cu,
        "gpu": str(audit.get("gpu", "unknown")),
        "session_name": str(audit.get("session_name", "unknown")),
        "sessions_clear_after": True,
        "start_balance_cu": start_cu,
    }


def _mean(vals: Sequence[float]) -> float:
    if not vals:
        raise ValueError("cannot take mean of empty sequence")
    return sum(vals) / len(vals)


def _mean_or_none(vals: Sequence[float | None]) -> float | None:
    clean = [_require_finite_number(v, "metric") for v in vals if v is not None]
    return round(sum(clean) / len(clean), 4) if clean else None


def _load_optional_secondary_compare(
    sec_dir: Path | None,
    bundle_id: str,
    sec_pdb_id: str,
) -> dict[str, Any] | None:
    if sec_dir is None:
        return None
    cand = sec_dir / f"{bundle_id}_vs_{sec_pdb_id.lower()}.json"
    if cand.is_symlink():
        raise ValueError(f"secondary compare file must not be a symlink: {cand.name}")
    if not cand.exists():
        return None
    if not cand.is_file():
        raise ValueError(f"secondary compare entry must be a regular file: {cand.name}")
    doc, _, _ = _read_json_nofollow_and_hash(cand)
    if not isinstance(doc, dict):
        raise ValueError(f"secondary compare file must be a JSON object: {cand.name}")
    vc.check_no_host_paths_recursive(doc, prefix=f"secondary_compare({cand.name})")
    _check_no_forbidden_mitnc_terms(doc, prefix=f"secondary_compare({cand.name})")
    return doc


def _clauses_float32_equivalent(a: dict[str, Any], b: dict[str, Any], *, tol: float = 5e-6) -> bool:
    if a.get("free_residues") != b.get("free_residues"):
        return False
    ca, cb = a.get("clauses"), b.get("clauses")
    if not isinstance(ca, list) or not isinstance(cb, list) or len(ca) != len(cb):
        return False
    for xa, xb in zip(ca, cb):
        if xa.get("op") != xb.get("op") or xa.get("anchor") != xb.get("anchor") or xa.get("partners") != xb.get("partners"):
            return False
        la, lb = xa.get("log_w"), xb.get("log_w")
        if not isinstance(la, list) or not isinstance(lb, list) or len(la) != len(lb):
            return False
        if any(abs(float(va) - float(vb)) > tol for va, vb in zip(la, lb)):
            return False
    return True


def _evaluate_target_checks(
    tcfg: dict[str, Any],
    *,
    baseline: dict[str, Any],
    baseline_ranking_score: float | None,
    cond_entries: dict[str, dict[str, Any]],
) -> tuple[dict[str, str], dict[str, Any]]:
    """Deterministically evaluate prespecified Wave 3 checks & summary deltas (shared by build & verify)."""
    tid = tcfg["id"]
    thresholds = tcfg["thresholds"]
    noop_c = cond_entries["noop"]
    fwd_c = cond_entries["forward"]
    rev_c = cond_entries["reverse"]

    noop_ok = (
        noop_c.get("is_noop") is True
        and noop_c.get("samples_count") == 3
        and noop_c.get("noop_matched_sha256_equal") is True
        and noop_c.get("noop_min_rmsd_vs_baseline_ca") is not None
        and float(noop_c["noop_min_rmsd_vs_baseline_ca"]) <= 1e-4
    )
    noop_check = "pass" if noop_ok else "fail"

    base_pairs_cb = baseline["pair_distances_cb"]
    base_err_primary: float | None = None
    if tcfg["clause_mode"] == "dual_state_cb":
        base_err_primary = round(
            _mean(
                [
                    abs(float(base_pairs_cb[i]["distance"]) - float(tcfg["pairs"][i]["primary_cb_angstrom"]))
                    for i in range(len(tcfg["pairs"]))
                ]
            ),
            4,
        )

    ceiling_thresh = thresholds.get("ceiling_near_target_cb")
    tto_fwd = fwd_c.get("tto_metrics") or {}
    tto_improved = (
        isinstance(tto_fwd, dict)
        and tto_fwd.get("best_loss") is not None
        and tto_fwd.get("first_loss") is not None
        and _require_finite_number(tto_fwd["best_loss"], "tto.best_loss")
        < _require_finite_number(tto_fwd["first_loss"], "tto.first_loss")
    )
    fwd_delta_cb = _require_finite_number(fwd_c["mean_delta_cb_vs_baseline"], "forward.mean_delta_cb_vs_baseline")
    if ceiling_thresh is not None and base_err_primary is not None and base_err_primary <= float(ceiling_thresh):
        fwd_check = "baseline_already_near_target"
    elif fwd_delta_cb >= float(thresholds["forward_min_delta_cb"]) and tto_improved:
        fwd_check = "pass"
    else:
        fwd_check = "fail"

    bidir_sep_cb = round(
        _require_finite_number(fwd_c["mean_pair_cb"], "fwd.cb")
        - _require_finite_number(rev_c["mean_pair_cb"], "rev.cb"),
        4,
    )
    bidir_sep_ca = round(
        _require_finite_number(fwd_c["mean_pair_ca"], "fwd.ca")
        - _require_finite_number(rev_c["mean_pair_ca"], "rev.ca"),
        4,
    )
    bidir_check = "pass" if bidir_sep_cb >= float(thresholds["bidirectional_min_sep_cb"]) else "fail"

    max_drop = float(thresholds["ranking_score_max_drop"])
    # Fail closed if any required ranking score is missing
    if (
        baseline_ranking_score is not None
        and fwd_c.get("mean_ranking_score") is not None
        and rev_c.get("mean_ranking_score") is not None
    ):
        b_rs = _require_finite_number(baseline_ranking_score, "baseline_ranking_score")
        f_rs = _require_finite_number(fwd_c["mean_ranking_score"], "fwd.mean_ranking_score")
        r_rs = _require_finite_number(rev_c["mean_ranking_score"], "rev.mean_ranking_score")
        rank_ok = f_rs >= b_rs - max_drop and r_rs >= b_rs - max_drop
    else:
        rank_ok = False
    rank_check = "pass" if rank_ok else "fail"

    if tid == "tada8e":
        triad_limit = float(thresholds["core_triad_max_abs_delta_ca"])
        ft = fwd_c.get("triad_max_abs_delta_vs_baseline_ca")
        rt = rev_c.get("triad_max_abs_delta_vs_baseline_ca")
        core_geom_ok = (
            ft is not None
            and rt is not None
            and _require_finite_number(ft, "fwd.triad") <= triad_limit
            and _require_finite_number(rt, "rev.triad") <= triad_limit
        )
    elif tid == "bclxl":
        core_limit = float(thresholds["core_max_rmsd_ca"])
        core_geom_ok = all(
            max(
                _require_finite_number(cond_entries[c]["primary_core_local_mean"]["core_rmsd_ca"], f"{c}.prim_core"),
                _require_finite_number(cond_entries[c]["secondary_core_local_mean"]["core_rmsd_ca"], f"{c}.sec_core"),
            )
            <= core_limit
            for c in ("forward", "reverse")
        )
    else:
        core_limit = float(thresholds["core_max_rmsd_ca"])
        core_geom_ok = all(
            _require_finite_number(cond_entries[c]["primary_core_local_mean"]["core_rmsd_ca"], f"{c}.prim_core")
            <= core_limit
            for c in ("forward", "reverse")
        )
    core_check = "pass" if (core_geom_ok and rank_ok) else "fail"

    base_prim_cl = baseline["primary_core_local"]
    base_sec_cl = baseline.get("secondary_core_local")
    prim_local_delta_fwd = round(
        _require_finite_number(fwd_c["primary_core_local_mean"]["local_rmsd_ca"], "fwd.prim_local")
        - _require_finite_number(base_prim_cl["local_rmsd_ca"], "base.prim_local"),
        4,
    )
    sec_local_delta_rev = (
        round(
            _require_finite_number(rev_c["secondary_core_local_mean"]["local_rmsd_ca"], "rev.sec_local")
            - _require_finite_number(base_sec_cl["local_rmsd_ca"], "base.sec_local"),
            4,
        )
        if (base_sec_cl is not None and rev_c.get("secondary_core_local_mean") is not None)
        else None
    )

    checks = {
        "bidirectional_separation": bidir_check,
        "core_preservation": core_check,
        "forward_steering": fwd_check,
        "noop_invariance": noop_check,
        "ranking_score_retention": rank_check,
    }
    summary_deltas = {
        "baseline_mean_abs_err_to_primary_cb": base_err_primary,
        "bidirectional_sep_ca": bidir_sep_ca,
        "bidirectional_sep_cb": bidir_sep_cb,
        "forward_delta_cb_vs_baseline": round(fwd_delta_cb, 4),
        "primary_local_delta_rmsd_forward_vs_baseline": prim_local_delta_fwd,
        "reverse_delta_cb_vs_baseline": round(
            _require_finite_number(rev_c["mean_delta_cb_vs_baseline"], "rev.mean_delta_cb_vs_baseline"), 4
        ),
        "secondary_local_delta_rmsd_reverse_vs_baseline": sec_local_delta_rev,
    }
    return checks, summary_deltas


def _validate_confined_bundle_dir(bundles_root: Path, bundle_id: Any) -> Path:
    if not isinstance(bundle_id, str) or not rtf.SAFE_BUNDLE_ID_RE.fullmatch(bundle_id):
        raise ValueError(f"invalid bundle_id: {bundle_id!r}")
    root_res = bundles_root.resolve(strict=True)
    bdir = bundles_root / bundle_id
    if bdir.is_symlink() or not bdir.is_dir():
        raise ValueError(f"expected verified non-symlink bundle directory: {bundle_id}")
    if bdir.resolve(strict=True).parent != root_res:
        raise ValueError(f"bundle directory escapes bundles_root: {bundle_id}")
    return bdir


def build_scorecard(
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    *,
    bundles_root: Path,
    pdb_refs_dir: Path,
    secondary_compare_dir: Path | None = None,
    oom_targets: dict[str, dict[str, Any]] | None = None,
    cu_audit_path: Path | None = None,
    bundle_prefix: str = "2026-12-31-w3",
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Build a fail-closed Wave 3 scorecard from verified ResearchDesk bundles and PDB refs."""
    if not isinstance(bundle_prefix, str) or not rtf.SAFE_BUNDLE_ID_RE.fullmatch(bundle_prefix):
        raise ValueError(f"invalid bundle_prefix: {bundle_prefix!r}")
    if oom_targets is not None:
        if not isinstance(oom_targets, dict):
            raise ValueError("oom_targets must be a JSON object mapping target IDs to OOM records")
        unknown_oom = set(oom_targets.keys()) - set(EXPECTED_TARGET_IDS)
        if unknown_oom:
            raise ValueError(f"oom_targets contains unknown target ID(s): {sorted(unknown_oom)}")

    m_path = Path(manifest_path)
    manifest = load_and_validate_manifest(m_path, repo_root=repo_root)
    manifest_sha256, _ = _sha256_file(m_path, max_bytes=vc.MAX_REQUEST_BYTES)
    cu_ceiling = float(manifest["cu_ceiling"])

    b_root = Path(bundles_root)
    p_dir = Path(pdb_refs_dir)
    if b_root.is_symlink() or not b_root.is_dir():
        raise ValueError(f"bundles_root must be a regular non-symlink directory: {b_root.name}")
    if p_dir.is_symlink() or not p_dir.is_dir():
        raise ValueError(f"pdb_refs_dir must be a regular non-symlink directory: {p_dir.name}")
    if secondary_compare_dir is not None:
        s_dir = Path(secondary_compare_dir)
        if s_dir.is_symlink() or not s_dir.is_dir():
            raise ValueError(f"secondary_compare_dir must be a regular non-symlink directory: {s_dir.name}")

    cu_budget: dict[str, Any] | None = None
    if cu_audit_path is not None:
        ca_path = Path(cu_audit_path)
        ca_doc, _, _ = _read_json_nofollow_and_hash(ca_path)
        cu_budget = _validate_cu_audit(ca_doc, cu_ceiling, label="cu_audit_file")

    oom_map = oom_targets or {}
    pdb_references: dict[str, dict[str, Any]] = {}
    target_results: list[dict[str, Any]] = []

    for tcfg in manifest["targets"]:
        tid = tcfg["id"]
        spec_path = Path(repo_root).resolve() / tcfg["spec_relpath"]
        spec_obj, spec_sha = rtf.load_and_validate_spec(spec_path)
        offset = int(tcfg["auth_to_spec_offset"])
        core_auth_ids = expand_ranges(tcfg["core_auth_ranges"])
        local_auth_ids = expand_ranges(tcfg["local_auth_ranges"])

        # Single-pass bounded stream hash + parse for primary PDB
        prim_info = tcfg["primary_pdb"]
        prim_path = p_dir / f"{prim_info['pdb_id']}.cif"
        prim_ca, _, prim_sha, prim_bytes = _parse_mmcif_ca_cb_with_digest(prim_path, prim_info["chain"])
        if prim_info.get("sha256") and prim_info["sha256"] != prim_sha:
            raise ValueError(
                f"PDB {prim_info['pdb_id']} SHA-256 mismatch: expected {prim_info['sha256']}, got {prim_sha}"
            )
        if prim_info.get("bytes") is not None and prim_info["bytes"] != prim_bytes:
            raise ValueError(
                f"PDB {prim_info['pdb_id']} byte size mismatch: expected {prim_info['bytes']}, got {prim_bytes}"
            )
        pdb_references[prim_info["pdb_id"]] = {
            "bytes": prim_bytes,
            "chain": prim_info["chain"],
            "pdb_id": prim_info["pdb_id"],
            "sha256": prim_sha,
        }

        sec_info = tcfg["secondary_pdb"]
        sec_ca: dict[int, tuple[str, tuple[float, float, float]]] | None = None
        if sec_info is not None:
            sec_path = p_dir / f"{sec_info['pdb_id']}.cif"
            sec_ca, _, sec_sha, sec_bytes = _parse_mmcif_ca_cb_with_digest(sec_path, sec_info["chain"])
            if sec_info.get("sha256") and sec_info["sha256"] != sec_sha:
                raise ValueError(
                    f"PDB {sec_info['pdb_id']} SHA-256 mismatch: expected {sec_info['sha256']}, got {sec_sha}"
                )
            if sec_info.get("bytes") is not None and sec_info["bytes"] != sec_bytes:
                raise ValueError(
                    f"PDB {sec_info['pdb_id']} byte size mismatch: expected {sec_info['bytes']}, got {sec_bytes}"
                )
            pdb_references[sec_info["pdb_id"]] = {
                "bytes": sec_bytes,
                "chain": sec_info["chain"],
                "pdb_id": sec_info["pdb_id"],
                "sha256": sec_sha,
            }

        # Review Focus #4: non-fatal honest OOM reporting
        if tid in oom_map:
            oom_entry = oom_map[tid]
            if not isinstance(oom_entry, dict) or oom_entry.get("status") != "oom_on_t4":
                raise ValueError(f"oom_targets[{tid!r}] must specify status='oom_on_t4'")
            vc.check_no_host_paths_recursive(oom_entry, prefix=f"oom_targets.{tid}")
            _check_no_forbidden_mitnc_terms(oom_entry, prefix=f"oom_targets.{tid}")
            target_results.append(
                {
                    "checks": {"overall": "oom_on_t4"},
                    "conditions": None,
                    "id": tid,
                    "oom_info": {
                        "detail": str(oom_entry.get("detail", "CUDA OOM")),
                        "gpu": str(oom_entry.get("gpu", "T4")),
                        "status": "oom_on_t4",
                    },
                    "primary_pdb": prim_info["pdb_id"],
                    "secondary_pdb": sec_info["pdb_id"] if sec_info else None,
                    "spec_relpath": tcfg["spec_relpath"],
                    "spec_sha256": spec_sha,
                    "status": "oom_on_t4",
                    "target_id": spec_obj["target_id"],
                }
            )
            continue

        verified_bundles: dict[str, tuple[Path, dict[str, Any], str, dict[str, str], dict[str, Any], str, str | None]] = {}
        baseline_shas: set[str] = set()
        msa_used: bool | None = None
        msa_sha256s: dict[str, str] | None = None
        baseline_ranking_score: float | None = None
        brs_initialized = False

        for cond in ALLOWED_CONDITIONS:
            bundle_id = f"{bundle_prefix}-{tid}-{cond}"
            bdir = _validate_confined_bundle_dir(b_root, bundle_id)
            v_receipt = rtf.verify_talkfold_bundle(bdir)
            if v_receipt.get("verified") is not True:
                raise ValueError(
                    f"bundle {bundle_id} failed fail-closed verification: {v_receipt.get('error', 'unverified')}"
                )
            if v_receipt.get("target_id") != spec_obj["target_id"]:
                raise ValueError(f"bundle {bundle_id} target_id mismatch")
            if v_receipt.get("spec_sha256") != spec_sha:
                raise ValueError(f"bundle {bundle_id} spec_sha256 mismatch with starter spec")
            if bool(v_receipt.get("is_noop")) is not (cond == "noop"):
                raise ValueError(f"bundle {bundle_id} is_noop={v_receipt.get('is_noop')!r} disagrees with condition {cond!r}")

            if v_receipt.get("colab_cu_audit") is not None:
                validated_b_cu = _validate_cu_audit(
                    v_receipt["colab_cu_audit"], cu_ceiling, label=f"{bundle_id}.colab_cu_audit"
                )
                if cu_budget is None:
                    cu_budget = validated_b_cu

            # Single-pass read of receipt.json to pin verified file digests (preventing verify-to-use TOCTOU)
            raw_receipt, receipt_sha, _ = _read_json_nofollow_and_hash(bdir / "receipt.json")
            file_digests: dict[str, str] = {}
            if isinstance(raw_receipt, dict) and isinstance(raw_receipt.get("files"), list):
                for fentry in raw_receipt["files"]:
                    if isinstance(fentry, dict) and isinstance(fentry.get("path"), str) and isinstance(fentry.get("sha256"), str):
                        file_digests[fentry["path"]] = fentry["sha256"]

            edit_doc, edit_sha, _ = _read_json_nofollow_and_hash(bdir / "edit.json")
            if file_digests.get("edit.json") and edit_sha != file_digests["edit.json"]:
                raise ValueError(f"bundle {bundle_id} edit.json changed after verification")
            validate_clause_document(edit_doc, tcfg, cond)

            # Cross-check committed clauses/<tid>_<cond>.json when present and matching manifest
            committed_clause_sha: str | None = None
            committed_clause_path = DEFAULT_CLAUSES_DIR / f"{tid}_{cond}.json"
            if committed_clause_path.is_file() and not committed_clause_path.is_symlink():
                c_doc, c_sha, _ = _read_json_nofollow_and_hash(committed_clause_path)
                if _clauses_float32_equivalent(edit_doc, c_doc):
                    committed_clause_sha = c_sha

            cache_m, cache_sha, _ = _read_json_nofollow_and_hash(bdir / "cache_manifest.json")
            if not isinstance(cache_m, dict):
                raise ValueError(f"bundle {bundle_id} cache_manifest.json must be a JSON object")
            if file_digests.get("cache_manifest.json") and cache_sha != file_digests["cache_manifest.json"]:
                raise ValueError(f"bundle {bundle_id} cache_manifest.json changed after verification")
            if cache_m.get("spec_sha256") != spec_sha:
                raise ValueError(f"bundle {bundle_id} cache_manifest spec_sha256 mismatch")

            cond_msa_used = bool(cache_m.get("use_msa_server") or cache_m.get("has_msa"))
            raw_msa = cache_m.get("msa_sha256s") or {}
            if not isinstance(raw_msa, dict):
                raise ValueError(f"bundle {bundle_id} cache_manifest.msa_sha256s must be a dict")
            cond_msa_shas: dict[str, str] = {}
            for ch_k, ch_v in raw_msa.items():
                if not isinstance(ch_k, str) or not rtf.CHAIN_ID_RE.fullmatch(ch_k):
                    raise ValueError(f"bundle {bundle_id} invalid msa chain key {ch_k!r}")
                if not isinstance(ch_v, str) or not rtf.SHA256_RE.fullmatch(ch_v):
                    raise ValueError(f"bundle {bundle_id} invalid msa sha256 for chain {ch_k!r}")
                cond_msa_shas[ch_k] = ch_v
            brs_raw = cache_m.get("baseline_ranking_score")
            cond_brs = _require_finite_number(brs_raw, f"{bundle_id}.baseline_ranking_score") if brs_raw is not None else None

            if not brs_initialized:
                msa_used = cond_msa_used
                msa_sha256s = cond_msa_shas
                baseline_ranking_score = cond_brs
                brs_initialized = True
            else:
                if cond_msa_used != msa_used or cond_msa_shas != msa_sha256s or cond_brs != baseline_ranking_score:
                    raise ValueError(f"target {tid}: condition {cond} cache_manifest disagrees with shared cache")

            b0_sha, _ = _sha256_file(bdir / "b0_sample_0.cif")
            if file_digests.get("b0_sample_0.cif") and b0_sha != file_digests["b0_sample_0.cif"]:
                raise ValueError(f"bundle {bundle_id} b0_sample_0.cif changed after verification")
            baseline_shas.add(b0_sha)
            verified_bundles[cond] = (bdir, v_receipt, receipt_sha, file_digests, cache_m, edit_sha, committed_clause_sha)

        if len(baseline_shas) != 1:
            raise ValueError(f"target {tid}: forward/noop/reverse bundles do not share identical b0_sample_0.cif")
        baseline_cif_sha = next(iter(baseline_shas))

        # Parse shared baseline coordinates once from noop bundle and verify digest matches
        base_cif_path = verified_bundles["noop"][0] / "b0_sample_0.cif"
        base_ca, base_cb, parsed_b0_sha, _ = _parse_mmcif_ca_cb_with_digest(base_cif_path, "A")
        if parsed_b0_sha != baseline_cif_sha:
            raise ValueError(f"target {tid}: b0_sample_0.cif changed during read")
        base_pairs_cb = _pair_distances(base_cb, tcfg["pairs"], key_mode="spec")
        base_pairs_ca = _pair_distances(base_ca, tcfg["pairs"], key_mode="spec")
        base_mean_cb = round(_mean([p["distance"] for p in base_pairs_cb]), 4)
        base_mean_ca = round(_mean([p["distance"] for p in base_pairs_ca]), 4)

        base_prim_cl = core_aligned_local_rmsd(
            base_ca, prim_ca, core_auth_ids=core_auth_ids, local_auth_ids=local_auth_ids, auth_to_spec_offset=offset
        )
        base_sec_cl = (
            core_aligned_local_rmsd(
                base_ca, sec_ca, core_auth_ids=core_auth_ids, local_auth_ids=local_auth_ids, auth_to_spec_offset=offset
            )
            if sec_ca is not None
            else None
        )

        triad_auth = tcfg.get("core_triad_auth")
        ref_triad = _triad_ca_distances(prim_ca, triad_auth, offset=0, key_mode="auth") if triad_auth else None
        base_triad = _triad_ca_distances(base_ca, triad_auth, offset=offset, key_mode="spec") if triad_auth else None

        cond_entries: dict[str, dict[str, Any]] = {}
        for cond in ALLOWED_CONDITIONS:
            bdir, v_receipt, receipt_sha, file_digests, _, edit_sha, committed_clause_sha = verified_bundles[cond]
            samples_meta = v_receipt.get("samples") or []
            if len(samples_meta) != 3:
                raise ValueError(f"bundle {v_receipt['bundle_id']} expected 3 samples, found {len(samples_meta)}")

            sample_pair_cb_lists: list[list[float]] = []
            sample_pair_ca_lists: list[list[float]] = []
            sample_prim_cls: list[dict[str, Any]] = []
            sample_sec_cls: list[dict[str, Any]] = []
            sample_triad_base_deltas: list[float] = []
            sample_triad_ref_deltas: list[float] = []
            noop_s0_rmsd: float | None = None
            noop_matched_idx: int | None = None
            noop_matched_sha_eq: bool = False
            noop_min_rmsd: float | None = None

            for s_meta in samples_meta:
                cif_name = s_meta["cif_filename"]
                scif = bdir / cif_name
                sca, scb, s_sha, _ = _parse_mmcif_ca_cb_with_digest(scif, "A")
                if file_digests.get(cif_name) and s_sha != file_digests[cif_name]:
                    raise ValueError(f"bundle {v_receipt['bundle_id']} {cif_name} changed after verification")
                sp_cb = _pair_distances(scb, tcfg["pairs"], key_mode="spec")
                sp_ca = _pair_distances(sca, tcfg["pairs"], key_mode="spec")
                sample_pair_cb_lists.append([p["distance"] for p in sp_cb])
                sample_pair_ca_lists.append([p["distance"] for p in sp_ca])

                sample_prim_cls.append(
                    core_aligned_local_rmsd(
                        sca, prim_ca, core_auth_ids=core_auth_ids, local_auth_ids=local_auth_ids, auth_to_spec_offset=offset
                    )
                )
                if sec_ca is not None:
                    sample_sec_cls.append(
                        core_aligned_local_rmsd(
                            sca, sec_ca, core_auth_ids=core_auth_ids, local_auth_ids=local_auth_ids, auth_to_spec_offset=offset
                        )
                    )
                if triad_auth and base_triad and ref_triad:
                    s_triad = _triad_ca_distances(sca, triad_auth, offset=offset, key_mode="spec")
                    sample_triad_base_deltas.append(max(abs(s_triad[k] - base_triad[k]) for k in base_triad))
                    sample_triad_ref_deltas.append(max(abs(s_triad[k] - ref_triad[k]) for k in ref_triad))

                if cond == "noop":
                    common_ids = sorted(set(base_ca.keys()) & set(sca.keys()))
                    _, _, _, s_rmsd = kabsch_superpose(
                        [sca[k][1] for k in common_ids], [base_ca[k][1] for k in common_ids]
                    )
                    if s_meta["sample_idx"] == 0:
                        noop_s0_rmsd = s_rmsd
                    if noop_min_rmsd is None or s_rmsd < noop_min_rmsd:
                        noop_min_rmsd = s_rmsd
                    if s_sha == baseline_cif_sha and s_rmsd <= 1e-4 and noop_matched_idx is None:
                        noop_matched_idx = int(s_meta["sample_idx"])
                        noop_matched_sha_eq = True

            n_pairs = len(tcfg["pairs"])
            pair_means_cb = [
                {
                    "delta_cb_vs_baseline": round(
                        _mean([row[p_i] for row in sample_pair_cb_lists]) - base_pairs_cb[p_i]["distance"], 4
                    ),
                    "label": tcfg["pairs"][p_i]["label"],
                    "mean_cb": round(_mean([row[p_i] for row in sample_pair_cb_lists]), 4),
                }
                for p_i in range(n_pairs)
            ]
            pair_means_ca = [
                {
                    "delta_ca_vs_baseline": round(
                        _mean([row[p_i] for row in sample_pair_ca_lists]) - base_pairs_ca[p_i]["distance"], 4
                    ),
                    "label": tcfg["pairs"][p_i]["label"],
                    "mean_ca": round(_mean([row[p_i] for row in sample_pair_ca_lists]), 4),
                }
                for p_i in range(n_pairs)
            ]
            mean_pair_cb = round(_mean([p["mean_cb"] for p in pair_means_cb]), 4)
            mean_pair_ca = round(_mean([p["mean_ca"] for p in pair_means_ca]), 4)

            rank_scores = [
                _require_finite_number(s["ranking_score"], f"{v_receipt['bundle_id']}.ranking_score")
                for s in samples_meta
                if s.get("ranking_score") is not None
            ]
            all_ranks_present = len(rank_scores) == len(samples_meta)
            sec_bio = (
                _load_optional_secondary_compare(secondary_compare_dir, v_receipt["bundle_id"], sec_info["pdb_id"])
                if sec_info is not None
                else None
            )
            sec_bio_rmsd: float | None = None
            if sec_bio is not None and isinstance(sec_bio.get("samples"), list):
                sec_bio_rmsd = _mean_or_none([s.get("rmsd_ca") for s in sec_bio["samples"] if isinstance(s, dict)])
            elif sec_bio is not None and sec_bio.get("rmsd_ca") is not None:
                sec_bio_rmsd = round(_require_finite_number(sec_bio["rmsd_ca"], "sec_bio.rmsd_ca"), 4)

            cond_entries[cond] = {
                "bundle_id": v_receipt["bundle_id"],
                "committed_clause_sha256": committed_clause_sha,
                "edit_sha256": edit_sha,
                "is_noop": bool(v_receipt.get("is_noop")),
                "mean_delta_ca_vs_baseline": round(mean_pair_ca - base_mean_ca, 4),
                "mean_delta_cb_vs_baseline": round(mean_pair_cb - base_mean_cb, 4),
                "mean_global_rmsd_vs_baseline_ca": _mean_or_none([s.get("rmsd_vs_baseline_ca") for s in samples_meta]),
                "mean_global_rmsd_vs_primary_ref_ca": _mean_or_none(
                    [s.get("rmsd_vs_reference_ca") for s in samples_meta]
                ),
                "mean_pair_ca": mean_pair_ca,
                "mean_pair_cb": mean_pair_cb,
                "mean_ranking_score": round(_mean(rank_scores), 6) if all_ranks_present else None,
                "min_ranking_score": round(min(rank_scores), 6) if all_ranks_present else None,
                "negative_controls_summary": {
                    nc["kind"]: nc["status"] for nc in (v_receipt.get("negative_controls") or [])
                },
                "noop_matched_sample_idx": noop_matched_idx if cond == "noop" else None,
                "noop_matched_sha256_equal": noop_matched_sha_eq if cond == "noop" else None,
                "noop_min_rmsd_vs_baseline_ca": round(noop_min_rmsd, 6) if noop_min_rmsd is not None else None,
                "noop_sample0_rmsd_vs_baseline_ca": round(noop_s0_rmsd, 6) if noop_s0_rmsd is not None else None,
                "pair_means_ca": pair_means_ca,
                "pair_means_cb": pair_means_cb,
                "primary_core_local_mean": {
                    "core_matched_count": sample_prim_cls[0]["core_matched_count"],
                    "core_rmsd_ca": round(_mean([c["core_rmsd_ca"] for c in sample_prim_cls]), 4),
                    "local_matched_count": sample_prim_cls[0]["local_matched_count"],
                    "local_rmsd_ca": round(_mean([c["local_rmsd_ca"] for c in sample_prim_cls]), 4),
                },
                "receipt_sha256": receipt_sha,
                "samples_count": len(samples_meta),
                "secondary_biopython_rmsd_ca": sec_bio_rmsd,
                "secondary_core_local_mean": (
                    {
                        "core_matched_count": sample_sec_cls[0]["core_matched_count"],
                        "core_rmsd_ca": round(_mean([c["core_rmsd_ca"] for c in sample_sec_cls]), 4),
                        "local_matched_count": sample_sec_cls[0]["local_matched_count"],
                        "local_rmsd_ca": round(_mean([c["local_rmsd_ca"] for c in sample_sec_cls]), 4),
                    }
                    if sample_sec_cls
                    else None
                ),
                "structure_compare_status": v_receipt.get("structure_compare_status"),
                "triad_max_abs_delta_vs_baseline_ca": (
                    round(max(sample_triad_base_deltas), 4) if sample_triad_base_deltas else None
                ),
                "triad_max_abs_delta_vs_ref_ca": (
                    round(max(sample_triad_ref_deltas), 4) if sample_triad_ref_deltas else None
                ),
                "tto_metrics": v_receipt.get("tto_metrics"),
            }

        baseline_block = {
            "mean_pair_ca": base_mean_ca,
            "mean_pair_cb": base_mean_cb,
            "pair_distances_ca": base_pairs_ca,
            "pair_distances_cb": base_pairs_cb,
            "primary_core_local": base_prim_cl,
            "secondary_core_local": base_sec_cl,
            "triad_ca_distances": base_triad,
        }
        checks, summary_deltas = _evaluate_target_checks(
            tcfg,
            baseline=baseline_block,
            baseline_ranking_score=baseline_ranking_score,
            cond_entries=cond_entries,
        )

        target_results.append(
            {
                "baseline": baseline_block,
                "baseline_cif_sha256": baseline_cif_sha,
                "baseline_ranking_score": round(baseline_ranking_score, 6) if baseline_ranking_score is not None else None,
                "checks": checks,
                "conditions": cond_entries,
                "id": tid,
                "msa_sha256s": msa_sha256s or {},
                "msa_used": bool(msa_used),
                "primary_pdb": prim_info["pdb_id"],
                "secondary_pdb": sec_info["pdb_id"] if sec_info else None,
                "spec_relpath": tcfg["spec_relpath"],
                "spec_sha256": spec_sha,
                "status": "completed",
                "summary_deltas": summary_deltas,
                "target_id": spec_obj["target_id"],
            }
        )

    if cu_budget is None:
        raise ValueError("missing Colab CU audit (supply --cu-audit or bundle colab_cu_audit)")

    completed_targets = [t for t in target_results if t["status"] == "completed"]
    oom_list = [t["id"] for t in target_results if t["status"] == "oom_on_t4"]
    scorecard: dict[str, Any] = {
        "clinical_or_cosmetic_intervention_authorized": False,
        "confirmatory_claim_allowed": False,
        "cu_budget": cu_budget,
        "date": manifest["date"],
        "evidence_tier": vc.EVIDENCE_TIER,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "license": manifest["license"],
        "license_review_required": True,
        "manifest_sha256": manifest_sha256,
        "pdb_references": pdb_references,
        "schema_version": SCORECARD_SCHEMA,
        "scientific_review": vc.SCIENTIFIC_REVIEW,
        "study_id": manifest["study_id"],
        "summary": {
            "completed_targets": len(completed_targets),
            "oom_targets": oom_list,
            "total_targets": len(target_results),
        },
        "targets": target_results,
        "upstream_talkfold_ref": manifest["upstream_talkfold_ref"],
        "upstream_talkfold_repo": manifest["upstream_talkfold_repo"],
    }

    vc.check_no_host_paths_recursive(scorecard, prefix="scorecard")
    _check_no_forbidden_mitnc_terms(scorecard, prefix="scorecard")
    return scorecard


def verify_scorecard(
    scorecard_path: Path = DEFAULT_SCORECARD_PATH,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    bundles_root: Path | None = None,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Fail-closed verification of a Wave 3 scorecard JSON (and optional live bundles)."""
    sc_path = Path(scorecard_path)
    manifest = load_and_validate_manifest(manifest_path, repo_root=repo_root)
    manifest_sha256, _ = _sha256_file(Path(manifest_path), max_bytes=vc.MAX_REQUEST_BYTES)
    manifest_by_id = {t["id"]: t for t in manifest["targets"]}

    sc, _, _ = _read_json_nofollow_and_hash(sc_path)
    if not isinstance(sc, dict):
        raise ValueError("scorecard must be a JSON object")
    vc.check_no_host_paths_recursive(sc, prefix="scorecard")
    _check_no_forbidden_mitnc_terms(sc, prefix="scorecard")

    if sc.get("schema_version") != SCORECARD_SCHEMA:
        raise ValueError(f"scorecard.schema_version must be {SCORECARD_SCHEMA!r}")
    if sc.get("manifest_sha256") != manifest_sha256:
        raise ValueError("scorecard.manifest_sha256 does not match wave3_manifest.json")
    if sc.get("license") != rtf.UPSTREAM_LICENSE:
        raise ValueError(f"scorecard.license must be {rtf.UPSTREAM_LICENSE!r}")
    if sc.get("upstream_talkfold_ref") != rtf.DEFAULT_UPSTREAM_REF:
        raise ValueError("scorecard.upstream_talkfold_ref mismatch")
    if sc.get("evidence_tier") != vc.EVIDENCE_TIER:
        raise ValueError(f"scorecard.evidence_tier must be {vc.EVIDENCE_TIER!r}")
    if sc.get("confirmatory_claim_allowed") is not False:
        raise ValueError("scorecard.confirmatory_claim_allowed must be false")
    if sc.get("clinical_or_cosmetic_intervention_authorized") is not False:
        raise ValueError("scorecard.clinical_or_cosmetic_intervention_authorized must be false")
    if sc.get("scientific_review") != vc.SCIENTIFIC_REVIEW:
        raise ValueError(f"scorecard.scientific_review must be {vc.SCIENTIFIC_REVIEW!r}")
    if sc.get("license_review_required") is not True:
        raise ValueError("scorecard.license_review_required must be true")

    _validate_cu_audit(sc.get("cu_budget"), float(manifest["cu_ceiling"]), label="scorecard.cu_budget")

    pdb_refs = sc.get("pdb_references")
    if not isinstance(pdb_refs, dict):
        raise ValueError("scorecard.pdb_references must be a JSON object")
    for tcfg in manifest["targets"]:
        for key in ("primary_pdb", "secondary_pdb"):
            pref = tcfg[key]
            if pref is None:
                continue
            rec_pdb = pdb_refs.get(pref["pdb_id"])
            if not isinstance(rec_pdb, dict):
                raise ValueError(f"scorecard.pdb_references missing {pref['pdb_id']}")
            if rec_pdb.get("chain") != pref["chain"]:
                raise ValueError(f"scorecard.pdb_references[{pref['pdb_id']}].chain mismatch")
            if pref.get("sha256") and rec_pdb.get("sha256") != pref["sha256"]:
                raise ValueError(f"scorecard.pdb_references[{pref['pdb_id']}].sha256 mismatch")
            if pref.get("bytes") is not None and rec_pdb.get("bytes") != pref["bytes"]:
                raise ValueError(f"scorecard.pdb_references[{pref['pdb_id']}].bytes mismatch")

    targets = sc.get("targets")
    if not isinstance(targets, list):
        raise ValueError("scorecard.targets must be a list")
    t_ids = tuple(t.get("id") if isinstance(t, dict) else None for t in targets)
    if t_ids != EXPECTED_TARGET_IDS:
        raise ValueError(f"scorecard.targets must be {EXPECTED_TARGET_IDS!r}, got {t_ids!r}")

    bundles_verified = 0
    b_root: Path | None = None
    if bundles_root is not None:
        b_root = Path(bundles_root)
        if b_root.is_symlink() or not b_root.is_dir():
            raise ValueError(f"bundles_root must be a regular non-symlink directory: {b_root.name}")

    expected_completed = 0
    expected_oom: list[str] = []
    root_resolved = Path(repo_root).resolve()

    for t in targets:
        tid = t["id"]
        tcfg = manifest_by_id[tid]
        spec_obj, expected_spec_sha = rtf.load_and_validate_spec(root_resolved / tcfg["spec_relpath"])
        if t.get("target_id") != spec_obj["target_id"]:
            raise ValueError(f"target {tid}.target_id mismatch")
        if t.get("spec_sha256") != expected_spec_sha:
            raise ValueError(f"target {tid}.spec_sha256 mismatch")

        status = t.get("status")
        if status == "oom_on_t4":
            if t.get("conditions") is not None:
                raise ValueError(f"oom_on_t4 target {tid} must not fabricate conditions")
            oom_info = t.get("oom_info")
            if not isinstance(oom_info, dict) or oom_info.get("status") != "oom_on_t4":
                raise ValueError(f"oom_on_t4 target {tid} missing valid oom_info")
            expected_oom.append(tid)
            continue
        if status != "completed":
            raise ValueError(f"target {tid} has invalid status {status!r}")
        expected_completed += 1

        checks = t.get("checks")
        if not isinstance(checks, dict):
            raise ValueError(f"target {tid} missing checks dict")
        for ck in ("noop_invariance", "bidirectional_separation", "core_preservation", "ranking_score_retention"):
            if checks.get(ck) not in ALLOWED_BINARY_CHECK_STATUSES:
                raise ValueError(f"target {tid} check {ck!r} has invalid status {checks.get(ck)!r}")
        if checks.get("forward_steering") not in ALLOWED_FORWARD_CHECK_STATUSES:
            raise ValueError(f"target {tid} forward_steering has invalid status {checks.get('forward_steering')!r}")

        baseline = t.get("baseline")
        if not isinstance(baseline, dict) or not isinstance(baseline.get("pair_distances_cb"), list):
            raise ValueError(f"target {tid} missing baseline geometry block")
        if len(baseline["pair_distances_cb"]) != len(tcfg["pairs"]):
            raise ValueError(f"target {tid} baseline pair_distances_cb length mismatch")

        conds = t.get("conditions")
        if not isinstance(conds, dict) or set(conds.keys()) != set(ALLOWED_CONDITIONS):
            raise ValueError(f"target {tid} conditions must cover {ALLOWED_CONDITIONS}")
        for cond in ALLOWED_CONDITIONS:
            cinfo = conds[cond]
            if not isinstance(cinfo, dict):
                raise ValueError(f"target {tid}.{cond} must be a JSON object")
            bid = cinfo.get("bundle_id")
            if not isinstance(bid, str) or not rtf.SAFE_BUNDLE_ID_RE.fullmatch(bid):
                raise ValueError(f"target {tid}.{cond} has invalid bundle_id {bid!r}")
            r_hex = cinfo.get("receipt_sha256")
            if not isinstance(r_hex, str) or not rtf.SHA256_RE.fullmatch(r_hex):
                raise ValueError(f"target {tid}.{cond} missing valid receipt_sha256")
            e_hex = cinfo.get("edit_sha256")
            if not isinstance(e_hex, str) or not rtf.SHA256_RE.fullmatch(e_hex):
                raise ValueError(f"target {tid}.{cond} missing valid edit_sha256")
            if bool(cinfo.get("is_noop")) is not (cond == "noop"):
                raise ValueError(f"target {tid}.{cond} is_noop disagrees with condition")

            if b_root is not None:
                bdir = _validate_confined_bundle_dir(b_root, bid)
                v_live = rtf.verify_talkfold_bundle(bdir)
                if v_live.get("verified") is not True:
                    raise ValueError(
                        f"live bundle {bid} failed verification: {v_live.get('error', 'unverified')}"
                    )
                if v_live.get("bundle_id") != bid:
                    raise ValueError(f"live bundle {bid} bundle_id mismatch")
                if v_live.get("target_id") != t["target_id"]:
                    raise ValueError(f"live bundle {bid} target_id mismatch with {tid}")
                if v_live.get("spec_sha256") != expected_spec_sha:
                    raise ValueError(f"live bundle {bid} spec_sha256 mismatch with {tid}")
                if bool(v_live.get("is_noop")) is not (cond == "noop"):
                    raise ValueError(f"live bundle {bid} is_noop mismatch with {cond}")
                if v_live.get("structure_compare_status") != cinfo.get("structure_compare_status"):
                    raise ValueError(f"live bundle {bid} structure_compare_status mismatch")
                r_sha, _ = _sha256_file(bdir / "receipt.json", max_bytes=vc.MAX_REQUEST_BYTES)
                if r_sha != r_hex:
                    raise ValueError(f"live bundle {bid} receipt SHA-256 differs from scorecard")
                e_sha, _ = _sha256_file(bdir / "edit.json", max_bytes=vc.MAX_REQUEST_BYTES)
                if e_sha != e_hex:
                    raise ValueError(f"live bundle {bid} edit.json SHA-256 differs from scorecard")
                bundles_verified += 1

        # Recompute & verify checks and summary_deltas against recorded metrics and manifest thresholds
        recomputed_checks, recomputed_deltas = _evaluate_target_checks(
            tcfg,
            baseline=baseline,
            baseline_ranking_score=t.get("baseline_ranking_score"),
            cond_entries=conds,
        )
        if checks != recomputed_checks:
            raise ValueError(f"target {tid}.checks ({checks}) disagree with recomputed checks ({recomputed_checks})")
        rec_deltas = t.get("summary_deltas")
        if not isinstance(rec_deltas, dict):
            raise ValueError(f"target {tid} missing summary_deltas")
        for dk, dv in recomputed_deltas.items():
            got_v = rec_deltas.get(dk)
            if dv is None:
                if got_v is not None:
                    raise ValueError(f"target {tid}.summary_deltas.{dk} expected null, got {got_v!r}")
            else:
                got_f = _require_finite_number(got_v, f"target {tid}.summary_deltas.{dk}")
                if abs(got_f - float(dv)) > 1e-3:
                    raise ValueError(f"target {tid}.summary_deltas.{dk} ({got_f}) disagrees with recomputed ({dv})")

    summary = sc.get("summary")
    if not isinstance(summary, dict):
        raise ValueError("scorecard.summary must be a JSON object")
    if (
        summary.get("total_targets") != len(targets)
        or summary.get("completed_targets") != expected_completed
        or summary.get("oom_targets") != expected_oom
    ):
        raise ValueError(f"scorecard.summary ({summary}) disagrees with targets")

    return {
        "bundles_verified": bundles_verified,
        "cu_delta": sc["cu_budget"]["cu_delta"],
        "schema_version": sc["schema_version"],
        "targets_verified": len(targets),
        "verified": True,
    }


def _write_canonical_json(path: Path, payload: Any) -> bytes:
    """Atomically write canonical UTF-8 LF JSON without following leaf or parent symlinks."""
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f"refusing to write through symlink: {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ValueError(f"refusing to write into symlinked directory: {path.parent.name}")
    blob = (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmpf:
            tmp_path = Path(tmpf.name)
            tmpf.write(blob)
            tmpf.flush()
            os.fsync(tmpf.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return blob


def _cmd_generate_clauses(args: argparse.Namespace) -> int:
    manifest = load_and_validate_manifest(args.manifest, repo_root=REPO_ROOT)
    sigma = float((manifest.get("steering_params") or {}).get("sigma_angstrom", DEFAULT_SIGMA_ANGSTROM))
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
        _, cb_map = parse_mmcif_ca_cb(Path(args.baseline_cif), "A")
        baseline_map: dict[tuple[int, int], float] = {}
        for pair in tcfg["pairs"]:
            ti, tj = int(pair["token_i"]), int(pair["token_j"])
            if (ti + 1) not in cb_map or (tj + 1) not in cb_map:
                raise ValueError(
                    f"baseline CIF missing C-beta/C-alpha coordinates for 1-based residues ({ti + 1}, {tj + 1})"
                )
            baseline_map[(ti, tj)] = math.dist(cb_map[ti + 1][1], cb_map[tj + 1][1])
        for cond in ALLOWED_CONDITIONS:
            doc = build_clause_document(tcfg, cond, baseline_cb_by_pair=baseline_map, sigma=sigma)
            dst = out_dir / f"{tcfg['id']}_{cond}.json"
            _write_canonical_json(dst, doc)
            written.append(dst)

    print(f"OK: generated {len(written)} clause file(s) in {out_dir.name}: " + ", ".join(p.name for p in written))
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    oom_targets = None
    if args.oom_json is not None:
        oom_targets, _, _ = _read_json_nofollow_and_hash(Path(args.oom_json))
    scorecard = build_scorecard(
        args.manifest,
        bundles_root=args.bundles_root,
        pdb_refs_dir=args.pdb_refs_dir,
        secondary_compare_dir=args.secondary_compare_dir,
        oom_targets=oom_targets,
        cu_audit_path=args.cu_audit,
        bundle_prefix=args.bundle_prefix,
        repo_root=REPO_ROOT,
    )
    blob = _write_canonical_json(args.out, scorecard)
    sha = hashlib.sha256(blob).hexdigest()
    print(f"WROTE: {args.out.name} ({len(blob)} B, sha256={sha[:12]}), cu_delta={scorecard['cu_budget']['cu_delta']}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    res = verify_scorecard(
        args.scorecard,
        manifest_path=args.manifest,
        bundles_root=args.bundles_root,
        repo_root=REPO_ROOT,
    )
    print(
        f"OK: {res['schema_version']} targets={res['targets_verified']} "
        f"bundles_verified={res['bundles_verified']} cu_delta={res['cu_delta']}"
    )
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

    build_p = subparsers.add_parser("build", help="Build wave3_scorecard.json from verified bundles.")
    build_p.add_argument("--bundles-root", type=Path, required=True, help="Directory holding packaged TalkFold bundles.")
    build_p.add_argument("--pdb-refs-dir", type=Path, required=True, help="Directory holding experimental PDB .cif files.")
    build_p.add_argument("--secondary-compare-dir", type=Path, default=None, help="Optional secondary PDB compare JSON dir.")
    build_p.add_argument("--cu-audit", type=Path, default=None, help="Path to colab_cu_audit.json.")
    build_p.add_argument("--oom-json", type=Path, default=None, help="Optional JSON mapping oom_on_t4 targets.")
    build_p.add_argument("--bundle-prefix", type=str, default="2026-12-31-w3", help="Bundle ID prefix.")
    build_p.add_argument("--out", type=Path, default=DEFAULT_SCORECARD_PATH, help="Output scorecard JSON path.")

    ver_p = subparsers.add_parser("verify", help="Verify wave3_scorecard.json fail-closed.")
    ver_p.add_argument(
        "scorecard",
        nargs="?",
        type=Path,
        default=DEFAULT_SCORECARD_PATH,
        help="Path to wave3_scorecard.json.",
    )
    ver_p.add_argument("--bundles-root", type=Path, default=None, help="Optional live bundles root to re-verify receipts.")

    args = parser.parse_args(argv)
    if args.check_manifest and args.command is not None:
        print("ERROR: --check-manifest cannot be combined with a subcommand", file=sys.stderr)
        return 2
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
    if args.command == "build":
        try:
            return _cmd_build(args)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    if args.command == "verify":
        try:
            return _cmd_verify(args)
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
