#!/usr/bin/env python3
"""Verify Colab Wave 2 artifacts locally, run docking_benchmark.py + BEDROC, and emit wave2_scorecard.json.

Pure Python standard library + local regen-workbench tools (0 CU, no GPU or network required).
Supports:
  --check-manifest   Validate wave2_manifest.json, Wave 1 consistency, and local PDB ref archive (0 CU)
  (default)          Verify Colab Wave 2 docking + optional MD outputs and build wave2_scorecard.json

Hardening guarantees (matching Wave 1):
- Confines each invocation's generated CSVs and docking_benchmark reports to a fresh run directory
  (<out>.reports/run-* when --out is given, or <struct_root>/colab-wave2-scorecard-reports/run-*).
- Refuses --out paths targeting symlinks, wave2_manifest.json, or Wave 2 input directories.
- Verifies byte-identical dispatch vs bundle copies of docking and MD summaries plus SHA-256 hashes
  of every bundled receptor PDB, native ligand SDF, docked pose SDF, and MD timeseries CSV.
- Fails closed on missing/unstopped/over-budget Colab dispatch receipts (including partial Stage C
  receipts without a completed summary).
- Writes the output scorecard atomically and cleans up only the failed run directory on error.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
MAX_SUMMARY_BYTES = 32 * 1024 * 1024
MAX_TAR_MEMBERS = 512
MAX_TAR_TOTAL_BYTES = 256 * 1024 * 1024
MAX_TAR_MEMBER_BYTES = 32 * 1024 * 1024
ALLOWED_RECORD_STATUSES = frozenset({"ok", "error", "timeout", "skipped_wall_budget"})

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDY_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = STUDY_DIR / "wave2_manifest.json"
DEFAULT_SCORECARD_OUT = STUDY_DIR / "wave2_scorecard.json"

sys.path.insert(0, str(REPO_ROOT / "tools"))
import colab_dispatch as cd  # noqa: E402
import docking_benchmark as db  # noqa: E402

WAVE2_RECEIPT_DIRS = (
    "colab-wave2-docking",
    "colab-wave2-md",
)

ALLOWED_DOCKING_RUNTIME_KEYS = frozenset({
    "gpu",
    "driver_version",
    "driver_major",
    "python_version",
    "rdkit_version",
    "biopython_version",
    "gnina_version_spec",
    "gnina_binary_name",
    "gnina_binary_sha256",
    "gnina_device",
    "cpu_count",
    "per_ligand_timeout_seconds",
    "resumed_from_previous_run",
    "reused_record_count",
    "gnina_cli_version",
})
ALLOWED_MD_RUNTIME_KEYS = frozenset({
    "gpu",
    "driver_version",
    "driver_major",
    "python_version",
    "openmm_version",
    "openmm_platforms",
    "openff_toolkit_version",
    "openff_interchange_version",
    "rdkit_version",
    "resumed_from_previous_run",
    "reused_trajectory_count",
})
ALLOWED_MD_PARAM_KEYS = frozenset({
    "production_ns",
    "equilibration_nvt_ps",
    "equilibration_npt_ps",
    "report_interval_ps",
    "timestep_fs",
    "hydrogen_mass_amu",
    "temperature_kelvin",
    "pressure_bar",
    "ionic_strength_molar",
    "padding_nm",
    "water_model",
    "protein_forcefield",
    "water_forcefield",
    "ligand_forcefield",
    "seed",
    "stability_rmsd_threshold_angstrom",
    "contact_cutoff_angstrom",
    "max_wall_seconds",
    "caveat",
})


def _noop_record(action: str, payload: dict[str, Any], outputs: list[Path]) -> None:
    return None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_valid_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_safe_slug(value: Any) -> bool:
    return isinstance(value, str) and bool(SAFE_SLUG_RE.fullmatch(value)) and ".." not in value


def _same_or_child(path: Path, ancestor: Path) -> bool:
    p = path.resolve(strict=False)
    a = ancestor.resolve(strict=False)
    return p == a or a in p.parents


def _check_opt_finite_number(value: Any, label: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"Expected finite number or null for {label}, got {type(value).__name__}")
    return float(value)


def _check_opt_bool(value: Any, label: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(f"Expected boolean or null for {label}, got {type(value).__name__}")
    return value


def _sanitize_short_str(value: Any, label: str, *, max_len: int = 128) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"Expected string or null for {label}, got {type(value).__name__}")
    cleaned = cd._scrub_home(cd.redact_secrets(value)).strip()
    return cleaned[:max_len]


def _resolve_anchored_rel_file(base_root: Path, rel: Any, label: str) -> Path:
    """Resolve a relative path strictly inside ``base_root`` while rejecting symlinks at every segment."""
    if not isinstance(rel, str) or not rel or "\x00" in rel or "\\" in rel or ":" in rel:
        raise ValueError(f"Unsafe {label}: {rel!r}")
    posix = PurePosixPath(rel)
    if posix.is_absolute() or ".." in posix.parts:
        raise ValueError(f"Path traversal or absolute path disallowed for {label}: {rel!r}")
    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts:
        raise ValueError(f"Empty path for {label}")
    base = base_root.resolve()
    probe = base
    for part in parts:
        probe = probe / part
        if probe.is_symlink():
            raise ValueError(f"Symlink disallowed in {label}: {rel!r}")
    resolved = probe.resolve(strict=False)
    if resolved == base or base not in resolved.parents:
        raise ValueError(f"{label} escapes root: {rel!r}")
    return resolved


def _normalize_tar_member_name(raw_name: str, archive_label: str, *, allow_root_dir: bool = False) -> str | None:
    if not raw_name or "\x00" in raw_name or ":" in raw_name or "\\" in raw_name:
        raise ValueError(f"Unsafe tar member name in {archive_label}: {raw_name!r}")
    posix = PurePosixPath(raw_name)
    rel = Path(raw_name)
    if posix.is_absolute() or rel.is_absolute() or ".." in posix.parts or ".." in rel.parts:
        raise ValueError(f"Unsafe tar traversal member in {archive_label}: {raw_name!r}")
    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts:
        if allow_root_dir:
            return None
        raise ValueError(f"Empty tar member path in {archive_label}: {raw_name!r}")
    return "/".join(parts)


def _sanitize_allowlisted_dict(raw: Any, allowed_keys: frozenset[str]) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    filtered = {k: raw[k] for k in raw if k in allowed_keys}
    sanitized = cd._sanitize_telemetry_value(filtered)
    return sanitized if isinstance(sanitized, dict) else None


def _normalize_md_caveat(md_params: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(md_params, dict):
        return md_params
    out = dict(md_params)
    prod = out.get("production_ns")
    caveat = out.get("caveat")
    if isinstance(prod, (int, float)) and not isinstance(prod, bool) and math.isfinite(prod) and isinstance(caveat, str):
        if caveat.startswith("5 ns explicit-solvent MD") and not math.isclose(float(prod), 5.0):
            out["caveat"] = f"{float(prod):g} ns explicit-solvent MD" + caveat.removeprefix("5 ns explicit-solvent MD")
    return out


def _build_scorecard_epistemic_boundaries(
    manifest_eb: dict[str, Any],
    md_params: dict[str, Any] | None,
) -> dict[str, Any]:
    note: str | None = None
    if isinstance(md_params, dict):
        prod_val = _check_opt_finite_number(md_params.get("production_ns"), "md_params.production_ns")
        if prod_val is not None and not math.isclose(prod_val, 5.0):
            dt_val = _check_opt_finite_number(md_params.get("timestep_fs"), "md_params.timestep_fs")
            hmr_val = _check_opt_finite_number(md_params.get("hydrogen_mass_amu"), "md_params.hydrogen_mass_amu")
            dt = 2.0 if dt_val is None else dt_val
            hmr = 1.5 if hmr_val is None else hmr_val
            note = (
                f"Live Stage C OpenMM CUDA MD executed at {prod_val:g} ns "
                f"({dt:g} fs, {hmr:g} amu HMR, Gasteiger partial charges); "
                "manifest framing reflects the SHA-256-pinned 5.0 ns default."
            )
    if note is None:
        return dict(manifest_eb)
    eb: dict[str, Any] = {}
    for k, v in manifest_eb.items():
        if k == "framing":
            eb["executed_md_note"] = note
        eb[k] = v
    if "executed_md_note" not in eb:
        eb["executed_md_note"] = note
    return eb


def _resolve_structures_root(
    *,
    struct_root: Path | None = None,
    data_root: Path | None = None,
) -> Path:
    """Resolve the Wave 2 structures root consistently with Wave 1 (--struct-root > --data-root > $REGEN_DATA)."""
    if struct_root is not None:
        return struct_root
    if data_root is not None:
        # Backward compatibility: accept either top-level data/ (Wave 1 convention) or direct data/structures/
        if (data_root / "colab-wave2-docking").exists() or (data_root / "colab-wave2-docking").is_symlink():
            return data_root
        if (data_root / "structures").is_dir() or (data_root / "structures" / "colab-wave2-docking").exists():
            return data_root / "structures"
        return data_root
    return cd.default_data_root() / "structures"


def compute_bedroc(
    rows: list[dict[str, Any]],
    direction: str,
    alpha: float = 20.0,
) -> dict[str, Any]:
    """Compute tie-aware BEDROC (Truchon & Bayly 2007, JCIM 47:488-508) on control rows only.

    Only ``active_control`` and ``inactive_control`` rows participate; ``decoy`` and ``candidate``
    rows are excluded to match ``tools/docking_benchmark.py`` primary-metric discipline.
    Tied groups receive the exact expected Boltzmann weight averaged over the occupied integer
    rank slots (avoiding Jensen's-inequality underestimation from plugging in the average rank).
    """
    if direction not in {"higher", "lower"}:
        raise ValueError("direction must be 'higher' or 'lower'")
    if not math.isfinite(alpha) or alpha <= 0.0:
        raise ValueError("alpha must be finite and positive")

    controls = [r for r in rows if r.get("role") in {"active_control", "inactive_control"}]
    actives = [r for r in controls if r["role"] == "active_control"]
    inactives = [r for r in controls if r["role"] == "inactive_control"]
    n_total = len(controls)
    n_act = len(actives)
    if n_act == 0 or len(inactives) == 0:
        raise ValueError("BEDROC requires at least one active_control and one inactive_control")

    def oriented(row: dict[str, Any]) -> float:
        val = float(row["score"])
        if not math.isfinite(val):
            raise ValueError(f"Non-finite score for {row.get('compound_id')}")
        return val if direction == "higher" else -val

    ordered = sorted(controls, key=lambda r: (-oriented(r), str(r.get("compound_id", ""))))
    step = alpha / float(n_total)

    exp_sum_shifted = 0.0
    idx = 0
    while idx < n_total:
        score_i = oriented(ordered[idx])
        end = idx + 1
        while end < n_total and oriented(ordered[end]) == score_i:
            end += 1
        group_size = end - idx
        k_act = sum(1 for j in range(idx, end) if ordered[j]["role"] == "active_control")
        if k_act > 0:
            group_weight = sum(math.exp(-step * pos) for pos in range(idx, end))
            exp_sum_shifted += (k_act / float(group_size)) * group_weight
        idx = end

    ra = n_act / float(n_total)
    one_minus_exp_neg_alpha = -math.expm1(-alpha)
    one_minus_exp_neg_step = -math.expm1(-step)
    denom_factor = one_minus_exp_neg_alpha / one_minus_exp_neg_step
    rie = exp_sum_shifted / (ra * denom_factor)

    one_minus_exp_neg_alpha_ra = -math.expm1(-alpha * ra)
    rie_max = one_minus_exp_neg_alpha_ra / (ra * one_minus_exp_neg_alpha)
    rie_min = math.exp(-alpha * (1.0 - ra)) * one_minus_exp_neg_alpha_ra / (ra * one_minus_exp_neg_alpha)
    if math.isclose(rie_max, rie_min, abs_tol=1e-15):
        bedroc = 0.0
    else:
        bedroc = (rie - rie_min) / (rie_max - rie_min)
    bedroc = max(0.0, min(1.0, bedroc))
    return {
        "alpha": float(alpha),
        "bedroc": round(bedroc, 6),
        "rie": round(rie, 6),
        "n_active_controls": n_act,
        "n_inactive_controls": len(inactives),
        "small_control_set_warning": n_act < 10 or len(inactives) < 10,
    }


def validate_wave2_manifest(
    manifest_path: Path = MANIFEST_PATH,
    *,
    repo_root: Path = REPO_ROOT,
    data_root: Path | None = None,
    struct_root: Path | None = None,
    check_local_pdb_archive: bool = True,
) -> dict[str, Any]:
    """Validate Wave 2 manifest invariants, Wave 1 alignment, and optional local PDB refs."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []

    ep = manifest.get("epistemic_boundaries") or {}
    if ep.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only":
        errors.append("epistemic_boundaries.evidence_tier_ceiling must be 'in_silico_or_synthetic_only'")
    if ep.get("confirmatory_claim_allowed") is not False:
        errors.append("epistemic_boundaries.confirmatory_claim_allowed must be false")
    if ep.get("clinical_or_cosmetic_intervention_authorized") is not False:
        errors.append("epistemic_boundaries.clinical_or_cosmetic_intervention_authorized must be false")
    if ep.get("scientific_review") != "not_established_by_this_tool":
        errors.append("epistemic_boundaries.scientific_review must be 'not_established_by_this_tool'")

    cp = manifest.get("compute_policy") or {}
    ceiling = cp.get("cu_budget_ceiling")
    if (
        not isinstance(ceiling, (int, float))
        or isinstance(ceiling, bool)
        or not math.isfinite(float(ceiling))
        or ceiling <= 0
        or ceiling > 90.0
    ):
        errors.append("compute_policy.cu_budget_ceiling must be in (0, 90.0]")
    if cp.get("remote_execution_via_mcp_allowed") is not False or cp.get("remote_execution_via_desk_allowed") is not False:
        errors.append("remote_execution_via_mcp_allowed and remote_execution_via_desk_allowed must be false")

    for bin_key in ("gnina_binary", "gnina_fallback_binary"):
        spec = manifest.get(bin_key) or {}
        if not _is_safe_slug(spec.get("filename")):
            errors.append(f"{bin_key}.filename must be a safe filename slug")
        if not isinstance(spec.get("url"), str) or not spec["url"].startswith("https://"):
            errors.append(f"{bin_key}.url must be https://")
        if not _is_positive_int(spec.get("expected_bytes")):
            errors.append(f"{bin_key}.expected_bytes must be a positive integer")
        if not _is_valid_hex64(spec.get("expected_sha256")):
            errors.append(f"{bin_key}.expected_sha256 must be lowercase 64-hex")

    targets = manifest.get("native_redock_targets") or []
    target_by_id: dict[str, dict[str, Any]] = {}
    if len(targets) < 1:
        errors.append("native_redock_targets must be non-empty")
    for t in targets:
        tid = t.get("id")
        if not _is_safe_slug(tid) or tid in target_by_id:
            errors.append(f"Invalid or duplicate native_redock_targets id: {tid!r}")
        else:
            target_by_id[tid] = t
        if not _is_safe_slug(t.get("compound_id")):
            errors.append(f"Target {tid}: invalid compound_id {t.get('compound_id')!r}")
        if not _is_safe_slug(t.get("reference_cif")):
            errors.append(f"Target {tid}: invalid reference_cif {t.get('reference_cif')!r}")
        if not _is_valid_hex64(t.get("reference_sha256")):
            errors.append(f"Target {tid}: invalid reference_sha256")
        if not t.get("ligand_smiles"):
            errors.append(f"Target {tid}: missing ligand_smiles")

    panel = manifest.get("bclxl_cross_docking_panel") or {}
    panel_receptors: list[str] = list(panel.get("receptor_target_ids") or [])
    for rec_tid in panel_receptors:
        if not _is_safe_slug(rec_tid) or rec_tid not in target_by_id:
            errors.append(f"Cross-docking receptor {rec_tid!r} missing from native_redock_targets")
    compounds = panel.get("compounds") or []
    comp_by_id: dict[str, dict[str, Any]] = {}
    for c in compounds:
        cid = c.get("compound_id")
        if not _is_safe_slug(cid) or cid in comp_by_id:
            errors.append(f"Invalid or duplicate compound_id: {cid!r}")
        else:
            comp_by_id[cid] = c
        if c.get("role") not in db.ROLES:
            errors.append(f"Compound {cid}: invalid role {c.get('role')!r}")
        if c.get("role") in {"active_control", "inactive_control"} and not c.get("label_source"):
            errors.append(f"Compound {cid}: missing label_source")

    n_act = sum(1 for c in compounds if c.get("role") == "active_control")
    n_inact = sum(1 for c in compounds if c.get("role") == "inactive_control")
    if n_act < 1 or n_inact < 1:
        errors.append("bclxl_cross_docking_panel requires both active_control and inactive_control rows")

    md_panel = manifest.get("md_rescore_panel") or []
    md_ids: set[str] = set()
    panel_receptor_set = set(panel_receptors)
    for entry in md_panel:
        mid = entry.get("id")
        if not _is_safe_slug(mid) or mid in md_ids:
            errors.append(f"Invalid or duplicate md_rescore_panel id: {mid!r}")
        else:
            md_ids.add(mid)
        rec_tid = entry.get("receptor_target_id")
        if not _is_safe_slug(rec_tid) or rec_tid not in target_by_id:
            errors.append(f"MD entry {mid}: unknown receptor_target_id {rec_tid!r}")
        src = entry.get("pose_source")
        if src not in {"native_redock", "cross_dock"}:
            errors.append(f"MD entry {mid}: invalid pose_source {src!r}")
        elif src == "cross_dock":
            if rec_tid not in panel_receptor_set:
                errors.append(f"MD entry {mid}: cross_dock receptor {rec_tid!r} not in bclxl_cross_docking_panel.receptor_target_ids")
            if entry.get("compound_id") not in comp_by_id:
                errors.append(f"MD entry {mid}: cross_dock compound {entry.get('compound_id')!r} missing from panel")
        elif src == "native_redock" and rec_tid in target_by_id:
            if entry.get("compound_id") != target_by_id[rec_tid].get("compound_id"):
                errors.append(
                    f"MD entry {mid}: native_redock compound {entry.get('compound_id')!r} does not match target compound_id"
                )

    wave1_aligned: bool | None = None
    wave1_ref_block = manifest.get("wave1_comparison_reference") or {}
    wave1_ref = wave1_ref_block.get("targets_manifest_rel")
    if wave1_ref:
        try:
            w1_path = _resolve_anchored_rel_file(repo_root, wave1_ref, "wave1_comparison_reference.targets_manifest_rel")
        except ValueError as exc:
            errors.append(str(exc))
            w1_path = None
        if w1_path is not None and w1_path.is_file():
            w1 = json.loads(w1_path.read_text(encoding="utf-8"))
            w1_targets = {t["id"]: t for t in w1.get("structural_targets") or []}
            for t in targets:
                w1_t = w1_targets.get(t["id"])
                if w1_t is None:
                    errors.append(f"Wave 2 target {t['id']} not found in Wave 1 targets_manifest.json")
                elif w1_t.get("reference_sha256") != t.get("reference_sha256"):
                    errors.append(f"Wave 2 target {t['id']} reference_sha256 differs from Wave 1")
            w1_panel = (w1.get("bclxl_affinity_panel") or {}).get("compounds") or []
            if len(w1_panel) != len(compounds):
                errors.append(f"BCL-xL panel count ({len(compounds)}) differs from Wave 1 ({len(w1_panel)})")
            else:
                w1_by_id = {c["compound_id"]: c for c in w1_panel}
                for cid, c in comp_by_id.items():
                    wc = w1_by_id.get(cid)
                    if wc is None:
                        errors.append(f"Compound {cid} missing from Wave 1 panel")
                    else:
                        for field in ("role", "pubchem_cid", "smiles", "assay_id", "label_source"):
                            if c.get(field) != wc.get(field):
                                errors.append(f"Compound {cid} field {field!r} differs from Wave 1")
            wave1_aligned = not any("Wave 1" in e for e in errors)

    # Optionally verify all 5 PDB reference hashes inside local Wave 1 pdb_refs.tar.gz
    # (honors explicit --struct-root / --data-root / $REGEN_DATA overrides before repo_root)
    pdb_archive_status: dict[str, Any] = {"checked": False, "present": False, "verified_count": 0}
    pdb_rel = wave1_ref_block.get("pdb_refs_archive_rel")
    if check_local_pdb_archive and pdb_rel:
        pdb_tar: Path | None = None
        try:
            repo_cand = _resolve_anchored_rel_file(repo_root, pdb_rel, "wave1_comparison_reference.pdb_refs_archive_rel")
            explicit_override = struct_root is not None or data_root is not None
            env_override = bool(os.environ.get("REGEN_DATA"))
            ext_cand: Path | None = None
            if isinstance(pdb_rel, str) and pdb_rel.startswith("data/structures/"):
                suffix = pdb_rel.removeprefix("data/structures/")
                ext_struct = _resolve_structures_root(struct_root=struct_root, data_root=data_root)
                if ext_struct.is_dir():
                    ext_cand = _resolve_anchored_rel_file(ext_struct, suffix, "pdb_refs_archive_rel (struct_root)")
            elif isinstance(pdb_rel, str) and pdb_rel.startswith("data/"):
                suffix = pdb_rel.removeprefix("data/")
                ext_data = data_root if data_root is not None else cd.default_data_root()
                if ext_data.is_dir():
                    ext_cand = _resolve_anchored_rel_file(ext_data, suffix, "pdb_refs_archive_rel (data_root)")

            if explicit_override:
                if ext_cand is not None and ext_cand.is_file():
                    pdb_tar = ext_cand
            elif env_override:
                if ext_cand is not None and ext_cand.is_file():
                    pdb_tar = ext_cand
                elif repo_cand.is_file():
                    pdb_tar = repo_cand
            else:
                if repo_cand.is_file():
                    pdb_tar = repo_cand
                elif ext_cand is not None and ext_cand.is_file():
                    pdb_tar = ext_cand
        except ValueError as exc:
            errors.append(str(exc))
            pdb_tar = None
        if pdb_tar is not None and pdb_tar.is_file():
            pdb_archive_status["checked"] = True
            pdb_archive_status["present"] = True
            pdb_archive_status["archive_sha256"] = cd.sha256_file(pdb_tar)
            expected_by_name = {t["reference_cif"]: t["reference_sha256"] for t in targets}
            found: dict[str, str] = {}
            seen_members = 0
            total_bytes = 0
            try:
                with tarfile.open(pdb_tar, "r:*") as tf:
                    for member in tf:
                        seen_members += 1
                        if seen_members > MAX_TAR_MEMBERS:
                            raise ValueError(f"Local pdb_refs.tar.gz exceeds member cap ({MAX_TAR_MEMBERS})")
                        if member.issym() or member.islnk() or member.isdev():
                            raise ValueError(f"Local pdb_refs.tar.gz contains non-regular member: {member.name!r}")
                        norm = _normalize_tar_member_name(member.name, pdb_tar.name, allow_root_dir=member.isdir())
                        if norm is None or member.isdir():
                            continue
                        if not member.isfile():
                            raise ValueError(f"Local pdb_refs.tar.gz unsupported member type: {norm!r}")
                        if member.size < 0 or member.size > MAX_TAR_MEMBER_BYTES:
                            raise ValueError(f"Local pdb_refs.tar.gz member exceeds size cap: {norm!r}")
                        if norm in found:
                            raise ValueError(f"Local pdb_refs.tar.gz contains duplicate member: {norm!r}")
                        src = tf.extractfile(member)
                        if src is None:
                            raise ValueError(f"Unable to read member {norm!r} from {pdb_tar.name}")
                        h = hashlib.sha256()
                        member_bytes = 0
                        with src:
                            while True:
                                chunk = src.read(65536)
                                if not chunk:
                                    break
                                member_bytes += len(chunk)
                                total_bytes += len(chunk)
                                if member_bytes > MAX_TAR_MEMBER_BYTES or total_bytes > MAX_TAR_TOTAL_BYTES:
                                    raise ValueError("Local pdb_refs.tar.gz exceeded byte scan cap")
                                h.update(chunk)
                        found[norm] = h.hexdigest()
                for fname, exp_sha in expected_by_name.items():
                    act_sha = found.get(fname)
                    if act_sha is None:
                        errors.append(f"Local pdb_refs.tar.gz missing {fname}")
                    elif act_sha != exp_sha:
                        errors.append(f"Local pdb_refs.tar.gz SHA-256 mismatch for {fname}")
                pdb_archive_status["verified_count"] = sum(
                    1 for fname, exp_sha in expected_by_name.items() if found.get(fname) == exp_sha
                )
            except (ValueError, tarfile.TarError, OSError) as exc:
                errors.append(str(exc))

    return {
        "valid": len(errors) == 0,
        "manifest_sha256": cd.sha256_file(manifest_path),
        "native_redock_target_count": len(targets),
        "bclxl_panel_count": len(compounds),
        "bclxl_active_controls": n_act,
        "bclxl_inactive_controls": n_inact,
        "md_panel_count": len(md_panel),
        "wave1_aligned": wave1_aligned,
        "local_pdb_archive": pdb_archive_status,
        "errors": errors,
    }


def _load_verified_summary_pair(
    dispatch_dir: Path,
    summary_filename: str,
    bundle_tar_filename: str,
) -> tuple[dict[str, Any], str, dict[str, tuple[str, int]], str]:
    """Load summary JSON, require byte-identical copy in bundle tar, and hash every bundled file."""
    summary_path = dispatch_dir / summary_filename
    bundle_path = dispatch_dir / bundle_tar_filename
    if summary_path.is_symlink() or not summary_path.is_file():
        raise FileNotFoundError(f"Missing {summary_filename} in {dispatch_dir}")
    if bundle_path.is_symlink() or not bundle_path.is_file():
        raise FileNotFoundError(f"Missing {bundle_tar_filename} in {dispatch_dir}")

    summary_size = summary_path.stat().st_size
    if summary_size <= 0 or summary_size > MAX_SUMMARY_BYTES:
        raise ValueError(f"{summary_filename} size ({summary_size} B) outside (0, {MAX_SUMMARY_BYTES}]")
    summary_bytes = summary_path.read_bytes()
    summary_sha = hashlib.sha256(summary_bytes).hexdigest()
    bundle_sha = cd.sha256_file(bundle_path)

    member_hashes: dict[str, tuple[str, int]] = {}
    bundle_member_bytes: bytes | None = None
    bundle_manifest_bytes: bytes | None = None
    seen_members = 0
    total_bytes = 0

    with tarfile.open(bundle_path, "r:*") as tf:
        for member in tf:
            seen_members += 1
            if seen_members > MAX_TAR_MEMBERS:
                raise ValueError(f"{bundle_tar_filename} exceeds member cap ({MAX_TAR_MEMBERS})")
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"{bundle_tar_filename} contains disallowed link/device: {member.name!r}")
            norm = _normalize_tar_member_name(member.name, bundle_tar_filename, allow_root_dir=member.isdir())
            if norm is None or member.isdir():
                continue
            if not member.isfile():
                raise ValueError(f"{bundle_tar_filename} contains unsupported member type: {norm!r}")
            if member.size < 0 or member.size > MAX_TAR_MEMBER_BYTES:
                raise ValueError(f"{norm!r} inside {bundle_tar_filename} exceeds {MAX_TAR_MEMBER_BYTES} B cap")
            if norm in member_hashes:
                raise ValueError(f"Duplicate tar member {norm!r} inside {bundle_tar_filename}")
            src = tf.extractfile(member)
            if src is None:
                raise ValueError(f"Unable to read {norm!r} inside {bundle_tar_filename}")
            h = hashlib.sha256()
            buf = bytearray() if norm in {summary_filename, "manifest.json"} else None
            member_written = 0
            with src:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    member_written += len(chunk)
                    total_bytes += len(chunk)
                    if member_written > MAX_TAR_MEMBER_BYTES:
                        raise ValueError(f"{norm!r} inside {bundle_tar_filename} exceeded per-member byte cap")
                    if total_bytes > MAX_TAR_TOTAL_BYTES:
                        raise ValueError(f"{bundle_tar_filename} exceeded total byte cap ({MAX_TAR_TOTAL_BYTES})")
                    h.update(chunk)
                    if buf is not None:
                        buf.extend(chunk)
            member_hashes[norm] = (h.hexdigest(), member_written)
            if norm == summary_filename:
                bundle_member_bytes = bytes(buf) if buf is not None else b""
            elif norm == "manifest.json":
                bundle_manifest_bytes = bytes(buf) if buf is not None else b""

    if bundle_member_bytes is None:
        raise ValueError(f"{bundle_tar_filename} does not contain internal {summary_filename}")
    if bundle_member_bytes != summary_bytes:
        raise ValueError(f"Dispatch {summary_filename} differs from bundle internal copy (tamper/mismatch)")

    if bundle_manifest_bytes is not None:
        mdoc = json.loads(bundle_manifest_bytes.decode("utf-8"))
        files_list = mdoc.get("files") if isinstance(mdoc, dict) else None
        if not isinstance(files_list, list) or not files_list:
            raise ValueError(f"Invalid manifest.json inside {bundle_tar_filename}: missing non-empty 'files' list")
        listed_paths: set[str] = set()
        for item in files_list:
            if not isinstance(item, dict):
                raise ValueError(f"Invalid manifest.json entry in {bundle_tar_filename}")
            rel = _normalize_tar_member_name(str(item.get("path") or ""), f"{bundle_tar_filename}!/manifest.json")
            assert rel is not None
            exp_sha = item.get("sha256")
            exp_bytes = item.get("bytes")
            if not _is_valid_hex64(exp_sha) or not isinstance(exp_bytes, int) or isinstance(exp_bytes, bool):
                raise ValueError(f"Malformed manifest.json entry for {rel!r} in {bundle_tar_filename}")
            actual = member_hashes.get(rel)
            if actual is None:
                raise ValueError(f"manifest.json references missing member {rel!r} in {bundle_tar_filename}")
            if actual[0] != exp_sha or actual[1] != exp_bytes:
                raise ValueError(f"manifest.json hash/size mismatch for {rel!r} in {bundle_tar_filename}")
            listed_paths.add(rel)
        if summary_filename not in listed_paths:
            raise ValueError(f"manifest.json inside {bundle_tar_filename} omits {summary_filename}")

    return json.loads(summary_bytes.decode("utf-8")), summary_sha, member_hashes, bundle_sha


def _verify_bundled_artifact(
    member_hashes: dict[str, tuple[str, int]],
    rel: Any,
    expected_sha: Any,
    label: str,
) -> str:
    if not isinstance(rel, str) or not rel or not _is_valid_hex64(expected_sha):
        raise ValueError(f"Missing path or 64-hex SHA-256 for bundled artifact {label}")
    norm = _normalize_tar_member_name(rel, label)
    assert norm is not None
    actual = member_hashes.get(norm)
    if actual is None:
        raise ValueError(f"Bundled artifact missing from tarball ({label}): {norm!r}")
    if actual[0] != expected_sha:
        raise ValueError(
            f"Bundled artifact SHA-256 mismatch ({label}, {norm!r}): expected {expected_sha}, got {actual[0]}"
        )
    return norm


def _run_docking_benchmark_method(
    rows: list[dict[str, Any]],
    *,
    metric_name: str,
    extractor: Callable[[dict[str, Any]], float | int | None],
    direction: str,
    bedroc_alpha: float,
    csv_path: Path,
    report_dir: Path,
    data_root: Path,
    workbench_root: Path,
) -> dict[str, Any]:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["compound_id", "role", "score", "method", "assay_id", "label_source"]
    scored_rows: list[dict[str, Any]] = []
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            val = extractor(row)
            if val is None or isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                raise ValueError(f"Missing/non-finite {metric_name} for {row.get('compound_id')}")
            rounded_str = f"{float(val):.6f}"
            rec = {
                "compound_id": row["compound_id"],
                "role": row["role"],
                "score": rounded_str,
                "method": metric_name,
                "assay_id": row["assay_id"],
                "label_source": row["label_source"],
            }
            writer.writerow(rec)
            scored_rows.append({**rec, "score": float(rounded_str)})

    db.create_report(
        str(csv_path.resolve()),
        str(report_dir.resolve()),
        direction,
        workbench_root=workbench_root,
        data_root=data_root.resolve(),
        record=_noop_record,
    )
    metrics_doc = json.loads((report_dir / "metrics.json").read_text(encoding="utf-8"))
    ranked_rows = []
    with (report_dir / "ranked-results.csv").open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            ranked_rows.append({
                "rank": int(r["rank"]),
                "compound_id": r["compound_id"],
                "role": r["role"],
                "score": round(float(r["score"]), 6),
            })
    bedroc = compute_bedroc(scored_rows, direction=direction, alpha=bedroc_alpha)
    return {
        "direction": direction,
        "report_manifest_sha256": cd.sha256_file(report_dir / "manifest.json"),
        "input_csv_sha256": cd.sha256_file(csv_path),
        "ranking_metrics": metrics_doc["ranking"],
        "bedroc": bedroc,
        "ranking": ranked_rows,
    }


def _load_wave1_comparison(repo_root: Path, manifest: dict[str, Any]) -> dict[str, Any] | None:
    rel = (manifest.get("wave1_comparison_reference") or {}).get("scorecard_rel")
    if not rel:
        return None
    w1_path = _resolve_anchored_rel_file(repo_root, rel, "wave1_comparison_reference.scorecard_rel")
    if not w1_path.is_file():
        return None
    w1 = json.loads(w1_path.read_text(encoding="utf-8"))
    cal = (w1.get("bclxl_affinity_calibration") or {}).get("docking_benchmark_reports") or {}
    out: dict[str, Any] = {
        "wave1_scorecard_sha256": cd.sha256_file(w1_path),
        "wave1_methods": {},
    }
    for method_name, entry in cal.items():
        rm = entry.get("ranking_metrics") or {}
        out["wave1_methods"][method_name] = {
            "direction": entry.get("direction"),
            "roc_auc": rm.get("roc_auc"),
            "ef_1pct": ((rm.get("enrichment") or {}).get("1%") or {}).get("enrichment_factor"),
            "ef_10pct": ((rm.get("enrichment") or {}).get("10%") or {}).get("enrichment_factor"),
            "small_control_set_warning": rm.get("small_control_set_warning"),
        }
    return out


def _audit_wave2_receipts(
    struct_root: Path,
    *,
    include_md: bool,
    cu_ceiling: float,
) -> dict[str, Any]:
    """Fail-closed Colab CU receipt audit across all executed Wave 2 stages."""
    md_dir_raw = struct_root / "colab-wave2-md"
    md_receipt_raw = md_dir_raw / "dispatch_receipt.json"
    audit_md = include_md or md_dir_raw.is_symlink() or md_receipt_raw.exists() or md_receipt_raw.is_symlink()
    expected_dirs = ["colab-wave2-docking"] + (["colab-wave2-md"] if audit_md else [])
    receipt_paths: list[Path] = []
    for dirname in expected_dirs:
        stage_dir = struct_root / dirname
        if stage_dir.is_symlink():
            raise ValueError(f"Wave 2 receipt directory must not be a symlink: {stage_dir}")
        rp = stage_dir / "dispatch_receipt.json"
        if rp.is_symlink():
            raise ValueError(f"Wave 2 dispatch receipt must not be a symlink: {rp}")
        receipt_paths.append(rp)

    cu_audit = cd.audit_receipts(receipt_paths, cu_ceiling=cu_ceiling)
    if cu_audit.get("missing_receipt_dirs"):
        raise ValueError(
            "Missing required Wave 2 dispatch_receipt.json in: "
            + ", ".join(cu_audit["missing_receipt_dirs"])
        )
    if cu_audit.get("within_ceiling") is not True:
        raise ValueError(
            f"Wave 2 Colab CU spend ({cu_audit.get('net_cu_spent')}) exceeded ceiling ({cu_ceiling}) or could not be verified"
        )
    if cu_audit.get("all_allocated_sessions_stopped_cleanly") is not True:
        raise ValueError("One or more allocated Wave 2 Colab sessions did not stop cleanly")

    session_deltas: list[float] = []
    dedicated_estimates: list[float] = []
    sessions = cu_audit.get("sessions") or []
    if len(sessions) != len(receipt_paths):
        raise ValueError("Audited Colab receipt count does not match expected stages")
    for rp, sess in zip(receipt_paths, sessions):
        start_cu = sess.get("start_balance_cu")
        end_cu = sess.get("end_balance_cu")
        delta = sess.get("cu_delta")
        for val, field in ((start_cu, "start_balance_cu"), (end_cu, "end_balance_cu"), (delta, "cu_delta")):
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
                raise ValueError(f"Wave 2 receipt {rp.parent.name} missing finite {field} (fail closed)")
        start_f, end_f, delta_f = float(start_cu), float(end_cu), float(delta)
        if start_f < 0.0 or end_f < 0.0 or delta_f < 0.0:
            raise ValueError(f"Wave 2 receipt {rp.parent.name} has negative CU balance/delta (fail closed)")
        expected_delta = round(start_f - end_f, 4)
        if not math.isclose(delta_f, expected_delta, abs_tol=1e-3):
            raise ValueError(
                f"Wave 2 receipt {rp.parent.name} cu_delta ({delta_f}) disagrees with start-end ({expected_delta})"
            )
        session_deltas.append(delta_f)
        raw_doc = json.loads(rp.read_text(encoding="utf-8"))
        post = raw_doc.get("postflight") or {}
        ded = post.get("dedicated_vm_estimated_cu")
        if ded is not None:
            if isinstance(ded, bool) or not isinstance(ded, (int, float)) or not math.isfinite(float(ded)) or float(ded) < 0.0:
                raise ValueError(f"Wave 2 receipt {rp.parent.name} has invalid dedicated_vm_estimated_cu")
            dedicated_estimates.append(float(ded))
        else:
            dedicated_estimates.append(delta_f)

    sum_deltas = round(sum(session_deltas), 4)
    if sum_deltas > cu_ceiling:
        raise ValueError(
            f"Summed Wave 2 session CU deltas ({sum_deltas}) exceeded ceiling ({cu_ceiling})"
        )
    cu_audit["sum_session_cu_deltas"] = sum_deltas
    if len(dedicated_estimates) == len(receipt_paths):
        cu_audit["direct_vm_estimated_cu"] = round(sum(dedicated_estimates), 4)
    return cu_audit


def build_wave2_scorecard(
    *,
    manifest_path: Path = MANIFEST_PATH,
    data_root: Path | None = None,
    struct_root: Path | None = None,
    out_path: Path = DEFAULT_SCORECARD_OUT,
    custom_out: bool = False,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    if out_path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlinked --out path: {out_path}")
    if data_root is not None and data_root.is_symlink():
        raise ValueError(f"Refusing symlinked --data-root: {data_root}")
    if struct_root is not None and struct_root.is_symlink():
        raise ValueError(f"Refusing symlinked --struct-root: {struct_root}")
    effective_struct_root_raw = _resolve_structures_root(struct_root=struct_root, data_root=data_root)
    if effective_struct_root_raw.is_symlink():
        raise ValueError(f"Refusing symlinked structures root: {effective_struct_root_raw}")
    docking_dir_raw = effective_struct_root_raw / "colab-wave2-docking"
    md_dir_raw = effective_struct_root_raw / "colab-wave2-md"
    if docking_dir_raw.is_symlink():
        raise ValueError(f"Refusing symlinked docking input directory: {docking_dir_raw}")
    if md_dir_raw.is_symlink():
        raise ValueError(f"Refusing symlinked MD input directory: {md_dir_raw}")

    effective_data_root = effective_struct_root_raw.resolve()
    manifest_resolved = manifest_path.resolve()
    out_resolved = out_path.resolve(strict=False)
    docking_dir = docking_dir_raw.resolve()
    md_dir = md_dir_raw.resolve()

    if out_resolved == manifest_resolved:
        raise ValueError("Refusing to overwrite wave2_manifest.json with --out")
    for forbidden_dir in (docking_dir, md_dir):
        if _same_or_child(out_resolved, forbidden_dir):
            raise ValueError(f"Refusing to write scorecard inside Wave 2 input directory: {forbidden_dir}")

    mcheck = validate_wave2_manifest(manifest_resolved, repo_root=repo_root, check_local_pdb_archive=False)
    if not mcheck["valid"]:
        raise ValueError("Invalid wave2_manifest.json: " + "; ".join(mcheck["errors"]))
    manifest = json.loads(manifest_resolved.read_text(encoding="utf-8"))

    docking_summary, docking_sha, docking_members, docking_tar_sha = _load_verified_summary_pair(
        docking_dir, "wave2_docking_summary.json", "wave2_docking_results.tar.gz"
    )
    if docking_summary.get("wave2_manifest_sha256") != mcheck["manifest_sha256"]:
        raise ValueError("Docking summary wave2_manifest_sha256 does not match wave2_manifest.json")

    md_summary: dict[str, Any] | None = None
    md_sha: str | None = None
    md_members: dict[str, tuple[str, int]] = {}
    md_tar_sha: str | None = None
    md_summary_file = md_dir_raw / "wave2_md_summary.json"
    md_bundle_file = md_dir_raw / "wave2_md_results.tar.gz"
    if md_summary_file.is_symlink() or md_bundle_file.is_symlink():
        raise ValueError(f"Refusing symlinked MD artifact in {md_dir_raw}")
    if md_summary_file.is_file():
        md_summary, md_sha, md_members, md_tar_sha = _load_verified_summary_pair(
            md_dir, "wave2_md_summary.json", "wave2_md_results.tar.gz"
        )
        if md_summary.get("wave2_manifest_sha256") != mcheck["manifest_sha256"]:
            raise ValueError("MD summary wave2_manifest_sha256 does not match wave2_manifest.json")
        if md_summary.get("docking_summary_sha256") != docking_sha:
            raise ValueError("MD summary docking_summary_sha256 does not match verified docking summary")
    elif md_bundle_file.exists():
        raise ValueError(
            f"Incomplete Stage C output in {md_dir_raw}: wave2_md_results.tar.gz present without wave2_md_summary.json"
        )

    manifest_targets = {t["id"]: t for t in manifest["native_redock_targets"]}
    redock_by_id = {r["id"]: r for r in docking_summary.get("native_redock") or []}
    missing_redock = sorted(set(manifest_targets) - set(redock_by_id))
    if missing_redock:
        raise ValueError(f"Docking summary missing native redock target(s): {', '.join(missing_redock)}")

    verified_docking_files: set[str] = {"wave2_docking_summary.json"}
    redock_records: list[dict[str, Any]] = []
    for tid, mt in manifest_targets.items():
        row = redock_by_id[tid]
        if row.get("status") != "ok":
            raise ValueError(f"Native redock {tid} status is {row.get('status')!r} (expected 'ok')")
        if row.get("reference_sha256") != mt["reference_sha256"]:
            raise ValueError(f"Native redock {tid} reference_sha256 does not match manifest")
        prep = row.get("preparation") or {}
        verified_docking_files.add(
            _verify_bundled_artifact(docking_members, row.get("receptor_pdb_rel"), prep.get("receptor_pdb_sha256"), f"{tid} receptor_pdb")
        )
        native_sha = prep.get("native_ligand_sdf_sha256") or prep.get("native_sdf_sha256")
        if row.get("native_sdf_rel") or native_sha:
            verified_docking_files.add(
                _verify_bundled_artifact(docking_members, row.get("native_sdf_rel"), native_sha, f"{tid} native_sdf")
            )
        verified_docking_files.add(
            _verify_bundled_artifact(docking_members, row.get("pose_sdf_rel"), row.get("pose_sdf_sha256"), f"{tid} pose_sdf")
        )
        redock_records.append({
            "id": tid,
            "pdb_id": mt["pdb_id"],
            "target_family": mt["target_family"],
            "ligand_ccd": mt["ligand_ccd"],
            "compound_id": mt["compound_id"],
            "status": "ok",
            "vina_affinity_kcal_mol": _check_opt_finite_number(row.get("vina_affinity_kcal_mol"), f"{tid}.vina_affinity_kcal_mol"),
            "cnn_score": _check_opt_finite_number(row.get("cnn_score"), f"{tid}.cnn_score"),
            "cnn_affinity": _check_opt_finite_number(row.get("cnn_affinity"), f"{tid}.cnn_affinity"),
            "rmsd_top_cnn_angstrom": _check_opt_finite_number(row.get("rmsd_top_cnn_angstrom"), f"{tid}.rmsd_top_cnn_angstrom"),
            "rmsd_top_cnn_status": _sanitize_short_str(row.get("rmsd_top_cnn_status"), f"{tid}.rmsd_top_cnn_status"),
            "rmsd_top_vina_angstrom": _check_opt_finite_number(row.get("rmsd_top_vina_angstrom"), f"{tid}.rmsd_top_vina_angstrom"),
            "rmsd_top_vina_status": _sanitize_short_str(row.get("rmsd_top_vina_status"), f"{tid}.rmsd_top_vina_status"),
            "rmsd_best_of_modes_angstrom": _check_opt_finite_number(row.get("rmsd_best_of_modes_angstrom"), f"{tid}.rmsd_best_of_modes_angstrom"),
            "within_2a_top_cnn": _check_opt_bool(row.get("within_2a_top_cnn"), f"{tid}.within_2a_top_cnn"),
            "within_2a_top_vina": _check_opt_bool(row.get("within_2a_top_vina"), f"{tid}.within_2a_top_vina"),
        })

    panel = manifest["bclxl_cross_docking_panel"]
    manifest_compounds = {c["compound_id"]: c for c in panel["compounds"]}
    bedroc_alpha = float((manifest.get("docking_params") or {}).get("bedroc_alpha", 20.0))

    reports_base = (
        out_resolved.parent / f"{out_resolved.name}.reports"
        if custom_out
        else effective_data_root / "colab-wave2-scorecard-reports"
    )
    if reports_base.is_symlink():
        raise ValueError(f"Refusing symlinked reports directory: {reports_base}")
    for forbidden_dir in (docking_dir, md_dir):
        if _same_or_child(reports_base.resolve(strict=False), forbidden_dir):
            raise ValueError(f"Refusing to write benchmark reports inside Wave 2 input directory: {forbidden_dir}")
    reports_base.mkdir(parents=True, exist_ok=True)
    run_stamp = datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
    run_dir = Path(tempfile.mkdtemp(prefix=f"{run_stamp}-", dir=str(reports_base)))

    try:
        cross_reports: dict[str, dict[str, Any]] = {}
        method_specs: list[tuple[str, Callable[[dict[str, Any]], float | int | None], str, str]] = [
            ("vina_affinity_kcal_mol", lambda r: r.get("vina_affinity_kcal_mol"), "lower", "vina"),
            ("gnina_cnn_score", lambda r: r.get("cnn_score"), "higher", "cnn_score"),
            ("gnina_cnn_affinity", lambda r: r.get("cnn_affinity"), "higher", "cnn_affinity"),
            ("mw_confounder_baseline", lambda r: (r.get("descriptors") or {}).get("mol_weight"), "higher", "mw_baseline"),
        ]

        cross_data = docking_summary.get("bclxl_cross_docking") or {}
        for rec_tid in panel["receptor_target_ids"]:
            raw_rows = cross_data.get(rec_tid)
            if not isinstance(raw_rows, list):
                raise ValueError(f"Docking summary missing bclxl_cross_docking results for receptor {rec_tid}")
            by_cid = {r["compound_id"]: r for r in raw_rows}
            missing_cids = sorted(set(manifest_compounds) - set(by_cid))
            if missing_cids:
                raise ValueError(f"Receptor {rec_tid} missing panel compound(s): {', '.join(missing_cids)}")
            rec_prep_sha = (redock_by_id[rec_tid].get("preparation") or {}).get("receptor_pdb_sha256")
            ordered_rows: list[dict[str, Any]] = []
            for cid, mc in manifest_compounds.items():
                row = by_cid[cid]
                if row.get("status") != "ok":
                    raise ValueError(f"Receptor {rec_tid} compound {cid} docking status is {row.get('status')!r}")
                if row.get("role") != mc["role"]:
                    raise ValueError(f"Receptor {rec_tid} compound {cid} role mismatch vs manifest")
                verified_docking_files.add(
                    _verify_bundled_artifact(docking_members, row.get("pose_sdf_rel"), row.get("pose_sdf_sha256"), f"{rec_tid}/{cid} pose_sdf")
                )
                if row.get("receptor_pdb_rel"):
                    verified_docking_files.add(
                        _verify_bundled_artifact(docking_members, row.get("receptor_pdb_rel"), rec_prep_sha, f"{rec_tid}/{cid} receptor_pdb")
                    )
                ordered_rows.append({
                    **row,
                    "assay_id": mc["assay_id"],
                    "label_source": mc["label_source"],
                })

            rec_reports: dict[str, Any] = {}
            for method_name, extractor, direction, slug in method_specs:
                rec_reports[method_name] = _run_docking_benchmark_method(
                    ordered_rows,
                    metric_name=f"wave2_{rec_tid}_{method_name}",
                    extractor=extractor,
                    direction=direction,
                    bedroc_alpha=bedroc_alpha,
                    csv_path=run_dir / rec_tid / f"{slug}.csv",
                    report_dir=run_dir / rec_tid / f"{slug}_report",
                    data_root=reports_base,
                    workbench_root=repo_root,
                )
            cross_reports[rec_tid] = rec_reports

        md_section: dict[str, Any] = {"status": "not_run_yet", "trajectories": []}
        sanitized_md_params: dict[str, Any] | None = None
        verified_md_files: set[str] = set()
        if md_summary is not None:
            verified_md_files.add("wave2_md_summary.json")
            manifest_md_ids = {m["id"]: m for m in manifest["md_rescore_panel"]}
            traj_by_id = {t["id"]: t for t in md_summary.get("trajectories") or []}
            missing_md = sorted(set(manifest_md_ids) - set(traj_by_id))
            if missing_md:
                raise ValueError(f"MD summary missing panel trajectory(ies): {', '.join(missing_md)}")
            md_rows = []
            ok_count = 0
            for mid, mm in manifest_md_ids.items():
                tr = traj_by_id[mid]
                st = tr.get("status")
                if not isinstance(st, str) or st not in ALLOWED_RECORD_STATUSES:
                    raise ValueError(f"MD trajectory {mid} has disallowed status {st!r}")
                if st == "ok":
                    ok_count += 1
                    exp_ts_rel = f"timeseries/{mid}_timeseries.csv"
                    if tr.get("timeseries_csv_rel") != exp_ts_rel:
                        raise ValueError(
                            f"MD trajectory {mid} has non-canonical timeseries_csv_rel: {tr.get('timeseries_csv_rel')!r}"
                        )
                    verified_md_files.add(
                        _verify_bundled_artifact(
                            md_members,
                            exp_ts_rel,
                            tr.get("timeseries_csv_sha256"),
                            f"MD {mid} timeseries_csv",
                        )
                    )
                err_val = tr.get("error")
                scrubbed_err = _sanitize_short_str(err_val, f"MD {mid}.error", max_len=300) if err_val is not None else None
                row_out: dict[str, Any] = {
                    "id": mid,
                    "receptor_target_id": mm["receptor_target_id"],
                    "compound_id": mm["compound_id"],
                    "role": mm["role"],
                    "status": st,
                    "platform": _sanitize_short_str(tr.get("platform"), f"MD {mid}.platform", max_len=64),
                    "elapsed_seconds": _check_opt_finite_number(tr.get("elapsed_seconds"), f"MD {mid}.elapsed_seconds"),
                    "production_ns": _check_opt_finite_number(tr.get("production_ns"), f"MD {mid}.production_ns"),
                    "median_ligand_rmsd_tail_angstrom": _check_opt_finite_number(tr.get("median_ligand_rmsd_tail_angstrom"), f"MD {mid}.median_ligand_rmsd_tail_angstrom"),
                    "max_ligand_rmsd_angstrom": _check_opt_finite_number(tr.get("max_ligand_rmsd_angstrom"), f"MD {mid}.max_ligand_rmsd_angstrom"),
                    "median_receptor_ca_rmsd_tail_angstrom": _check_opt_finite_number(tr.get("median_receptor_ca_rmsd_tail_angstrom"), f"MD {mid}.median_receptor_ca_rmsd_tail_angstrom"),
                    "median_contact_retention_tail": _check_opt_finite_number(tr.get("median_contact_retention_tail"), f"MD {mid}.median_contact_retention_tail"),
                    "pose_retained_below_threshold": _check_opt_bool(tr.get("pose_retained_below_threshold"), f"MD {mid}.pose_retained_below_threshold"),
                }
                if scrubbed_err:
                    row_out["error"] = scrubbed_err
                md_rows.append(row_out)

            if ok_count == len(manifest_md_ids):
                md_status = "completed"
            elif ok_count > 0:
                md_status = "partial"
            else:
                md_status = "failed"
            sanitized_md_params = _normalize_md_caveat(
                _sanitize_allowlisted_dict(md_summary.get("md_params"), ALLOWED_MD_PARAM_KEYS)
            )
            md_section = {
                "status": md_status,
                "md_summary_sha256": md_sha,
                "runtime_observed": _sanitize_allowlisted_dict(md_summary.get("runtime_observed"), ALLOWED_MD_RUNTIME_KEYS),
                "md_params": sanitized_md_params,
                "trajectories": md_rows,
            }

        cu_ceiling = float((manifest.get("compute_policy") or {}).get("cu_budget_ceiling", 45.0))
        cu_audit = _audit_wave2_receipts(
            effective_struct_root_raw,
            include_md=(md_summary is not None),
            cu_ceiling=cu_ceiling,
        )
        if md_summary is None and any(s.get("run_dir") == "colab-wave2-md" for s in (cu_audit.get("sessions") or [])):
            raise ValueError(
                f"Incomplete Stage C output in {md_dir_raw}: dispatch_receipt.json present without wave2_md_summary.json"
            )

        wave1_comp = _load_wave1_comparison(repo_root, manifest)
        try:
            reports_rel = run_dir.relative_to(out_resolved.parent).as_posix()
            reports_anchor = "scorecard_directory"
        except ValueError:
            try:
                reports_rel = run_dir.relative_to(repo_root.resolve()).as_posix()
                reports_anchor = "repo_root"
            except ValueError:
                reports_rel = f"{run_dir.parent.name}/{run_dir.name}"
                reports_anchor = "struct_root"

        bundle_verification: dict[str, Any] = {
            "docking_bundle_sha256": docking_tar_sha,
            "docking_files_verified": len(verified_docking_files),
        }
        if md_tar_sha is not None:
            bundle_verification["md_bundle_sha256"] = md_tar_sha
            bundle_verification["md_files_verified"] = len(verified_md_files)

        scorecard = {
            "schema_version": 1,
            "study_id": manifest["study_id"],
            "generated_utc": _utc_now(),
            "wave2_manifest_sha256": mcheck["manifest_sha256"],
            "docking_summary_sha256": docking_sha,
            "epistemic_boundaries": _build_scorecard_epistemic_boundaries(
                manifest["epistemic_boundaries"], sanitized_md_params
            ),
            "runtime_observed_docking": _sanitize_allowlisted_dict(
                docking_summary.get("runtime_observed"), ALLOWED_DOCKING_RUNTIME_KEYS
            ),
            "bundle_verification": bundle_verification,
            "benchmark_reports_run_dir": reports_rel,
            "benchmark_reports_location": {
                "relative_to": reports_anchor,
                "path": reports_rel,
            },
            "native_redock_summary": {
                "n_targets": len(redock_records),
                "n_within_2a_top_cnn": sum(1 for r in redock_records if r.get("within_2a_top_cnn") is True),
                "n_within_2a_top_vina": sum(1 for r in redock_records if r.get("within_2a_top_vina") is True),
                "targets": redock_records,
            },
            "bclxl_cross_docking_benchmark": cross_reports,
            "wave1_boltz2_vs_wave2_docking": wave1_comp,
            "md_rescore": md_section,
            "colab_cu_audit": cu_audit,
        }

        out_resolved.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{out_resolved.name}.", suffix=".tmp", dir=str(out_resolved.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(scorecard, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
            os.replace(tmp_path, out_resolved)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        return scorecard
    except Exception:
        shutil.rmtree(run_dir, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Wave 2 manifest or assemble wave2_scorecard.json locally (0 CU)"
    )
    parser.add_argument("--manifest", default=str(MANIFEST_PATH), help="Path to wave2_manifest.json")
    parser.add_argument(
        "--data-root",
        default=None,
        help="Override data root directory (default: $REGEN_DATA or repo data/; also accepts a direct structures dir)",
    )
    parser.add_argument(
        "--struct-root",
        default=None,
        help="Override structures directory containing colab-wave2-{docking,md} (takes precedence over --data-root)",
    )
    parser.add_argument("--out", default=None, help="Output scorecard JSON path (defaults to wave2_scorecard.json)")
    parser.add_argument(
        "--check-manifest",
        action="store_true",
        help="Validate manifest, Wave 1 consistency, and local PDB refs (0 CU)",
    )
    args = parser.parse_args(argv)

    try:
        manifest_path = Path(args.manifest).resolve()
        data_root = Path(args.data_root) if args.data_root else None
        struct_root = Path(args.struct_root) if args.struct_root else None
        if args.check_manifest:
            result = validate_wave2_manifest(
                manifest_path,
                repo_root=REPO_ROOT,
                data_root=data_root,
                struct_root=struct_root,
                check_local_pdb_archive=True,
            )
            print(json.dumps(result, indent=2, ensure_ascii=True))
            return 0 if result["valid"] else 1

        out_path = Path(args.out) if args.out else DEFAULT_SCORECARD_OUT
        scorecard = build_wave2_scorecard(
            manifest_path=manifest_path,
            data_root=data_root,
            struct_root=struct_root,
            out_path=out_path,
            custom_out=args.out is not None,
            repo_root=REPO_ROOT,
        )
    except FileNotFoundError as exc:
        msg = cd._scrub_home(cd.redact_secrets(str(exc)))
        if args.check_manifest:
            print(f"build_wave2_scorecard: {msg}", file=sys.stderr)
        else:
            print(
                f"build_wave2_scorecard: {msg}\n"
                "Note: gitignored Colab artifacts under data/structures/colab-wave2-{docking,md}/ are required "
                "to rebuild the scorecard; pass --check-manifest for offline validation on a clean checkout.",
                file=sys.stderr,
            )
        return 2
    except (ValueError, OSError, tarfile.TarError, json.JSONDecodeError) as exc:
        msg = cd._scrub_home(cd.redact_secrets(str(exc)))
        print(f"build_wave2_scorecard: {msg}", file=sys.stderr)
        return 2

    print(f"Wrote Wave 2 scorecard: {out_path}")
    print(f"Benchmark reports run dir: {scorecard['benchmark_reports_run_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
