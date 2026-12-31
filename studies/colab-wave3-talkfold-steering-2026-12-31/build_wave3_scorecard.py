#!/usr/bin/env python3
"""Pure-stdlib manifest validator, clause builder, and scorecard engine for Colab Wave 3 TalkFold study.

AI-assisted personal hobby and learning prototype for ``regen-workbench``.
All structural, distance, and scorecard evaluations remain strictly bounded at
``evidence_tier = "in_silico_or_synthetic_only"`` with
``confirmatory_claim_allowed = False``.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any, Sequence

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
DEFAULT_MANIFEST_PATH = STUDY_DIR / "wave3_manifest.json"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import regen_talkfold as rtf  # noqa: E402
import regen_vc_common as vc  # noqa: E402

MANIFEST_SCHEMA = "colab-wave3-talkfold-manifest/1"
MAX_CU_CEILING = 15.0
EXPECTED_TARGET_IDS: tuple[str, ...] = ("tada8e", "bclxl", "ccr5")
ALLOWED_CLAUSE_MODES: frozenset[str] = frozenset({"baseline_relative_cb", "dual_state_cb"})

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
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
