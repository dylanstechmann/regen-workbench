#!/usr/bin/env python3
"""Verify Colab Wave 2 artifacts locally, run docking_benchmark.py + BEDROC, and emit wave2_scorecard.json.

Pure Python standard library + local regen-workbench tools (0 CU, no GPU or network required).
Supports:
  --check-manifest   Validate wave2_manifest.json, Wave 1 consistency, and local PDB ref archive (0 CU)
  (default)          Verify Colab Wave 2 docking + optional MD outputs and build wave2_scorecard.json

Hardening guarantees (matching Wave 1):
- Confines each invocation's generated CSVs and docking_benchmark reports to a fresh run directory
  (<out>.reports/run-* when --out is given, or <data_root>/colab-wave2-scorecard-reports/run-*).
- Refuses --out paths inside Wave 2 input directories or targeting wave2_manifest.json.
- Verifies byte-identical dispatch vs bundle copies of docking and MD summaries.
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
from pathlib import Path
from typing import Any, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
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


def _noop_record(action: str, payload: dict[str, Any], outputs: list[Path]) -> None:
    return None


def _is_valid_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _same_or_child(path: Path, ancestor: Path) -> bool:
    p = path.resolve(strict=False)
    a = ancestor.resolve(strict=False)
    return p == a or a in p.parents


def compute_bedroc(
    rows: list[dict[str, Any]],
    direction: str,
    alpha: float = 20.0,
) -> dict[str, Any]:
    """Compute tie-aware BEDROC (Truchon & Bayly 2007, JCIM 47:488-508) on control rows only.

    Only `active_control` and `inactive_control` rows participate; `decoy` and `candidate`
    rows are excluded to match tools/docking_benchmark.py primary-metric discipline.
    Tied scores share the average 1-based rank of their tie group.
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
    # Assign tie-averaged 1-based ranks
    ranks: list[tuple[float, bool]] = []
    idx = 0
    while idx < n_total:
        score_i = oriented(ordered[idx])
        end = idx + 1
        while end < n_total and oriented(ordered[end]) == score_i:
            end += 1
        avg_rank = (idx + 1 + end) / 2.0
        for j in range(idx, end):
            ranks.append((avg_rank, ordered[j]["role"] == "active_control"))
        idx = end

    ra = n_act / float(n_total)
    exp_sum = sum(math.exp(-alpha * (rank / float(n_total))) for rank, is_act in ranks if is_act)
    # Overflow-safe Truchon & Bayly Eq. (29) / (36) using only negative exponents
    rie_denom = ra * ((1.0 - math.exp(-alpha)) / math.expm1(alpha / float(n_total)))
    rie = exp_sum / rie_denom
    rie_min = (math.exp(-alpha * (1.0 - ra)) - math.exp(-alpha)) / (ra * (1.0 - math.exp(-alpha)))
    rie_max = (1.0 - math.exp(-alpha * ra)) / (ra * (1.0 - math.exp(-alpha)))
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
    if not isinstance(ceiling, (int, float)) or isinstance(ceiling, bool) or ceiling <= 0 or ceiling > 90.0:
        errors.append("compute_policy.cu_budget_ceiling must be in (0, 90.0]")
    if cp.get("remote_execution_via_mcp_allowed") is not False or cp.get("remote_execution_via_desk_allowed") is not False:
        errors.append("remote_execution_via_mcp_allowed and remote_execution_via_desk_allowed must be false")

    for bin_key in ("gnina_binary", "gnina_fallback_binary"):
        spec = manifest.get(bin_key) or {}
        if not isinstance(spec.get("url"), str) or not spec["url"].startswith("https://"):
            errors.append(f"{bin_key}.url must be https://")
        if not _is_positive_int(spec.get("expected_bytes")):
            errors.append(f"{bin_key}.expected_bytes must be a positive integer")
        if not _is_valid_hex64(spec.get("expected_sha256")):
            errors.append(f"{bin_key}.expected_sha256 must be lowercase 64-hex")

    targets = manifest.get("native_redock_targets") or []
    target_ids: set[str] = set()
    if len(targets) < 1:
        errors.append("native_redock_targets must be non-empty")
    for t in targets:
        tid = t.get("id")
        if not tid or tid in target_ids:
            errors.append(f"Invalid or duplicate native_redock_targets id: {tid!r}")
        else:
            target_ids.add(tid)
        if not _is_valid_hex64(t.get("reference_sha256")):
            errors.append(f"Target {tid}: invalid reference_sha256")
        if not t.get("ligand_smiles"):
            errors.append(f"Target {tid}: missing ligand_smiles")

    panel = manifest.get("bclxl_cross_docking_panel") or {}
    for rec_tid in panel.get("receptor_target_ids") or []:
        if rec_tid not in target_ids:
            errors.append(f"Cross-docking receptor {rec_tid!r} missing from native_redock_targets")
    compounds = panel.get("compounds") or []
    comp_by_id: dict[str, dict[str, Any]] = {}
    for c in compounds:
        cid = c.get("compound_id")
        if not cid or cid in comp_by_id:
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
    for entry in md_panel:
        mid = entry.get("id")
        if not mid or mid in md_ids:
            errors.append(f"Invalid or duplicate md_rescore_panel id: {mid!r}")
        else:
            md_ids.add(mid)
        if entry.get("receptor_target_id") not in target_ids:
            errors.append(f"MD entry {mid}: unknown receptor_target_id {entry.get('receptor_target_id')!r}")
        if entry.get("pose_source") not in {"native_redock", "cross_dock"}:
            errors.append(f"MD entry {mid}: invalid pose_source {entry.get('pose_source')!r}")
        if entry.get("pose_source") == "cross_dock" and entry.get("compound_id") not in comp_by_id:
            errors.append(f"MD entry {mid}: cross_dock compound {entry.get('compound_id')!r} missing from panel")

    # Cross-check exact alignment against Wave 1 targets_manifest.json if present
    wave1_aligned: bool | None = None
    wave1_ref = (manifest.get("wave1_comparison_reference") or {}).get("targets_manifest_rel")
    if wave1_ref:
        w1_path = (repo_root / wave1_ref).resolve()
        if w1_path.is_file():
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
    pdb_archive_status: dict[str, Any] = {"checked": False, "present": False, "verified_count": 0}
    pdb_rel = (manifest.get("wave1_comparison_reference") or {}).get("pdb_refs_archive_rel")
    if check_local_pdb_archive and pdb_rel:
        pdb_tar = (repo_root / pdb_rel).resolve()
        if pdb_tar.is_file():
            pdb_archive_status["checked"] = True
            pdb_archive_status["present"] = True
            pdb_archive_status["archive_sha256"] = cd.sha256_file(pdb_tar)
            expected_by_name = {t["reference_cif"]: t["reference_sha256"] for t in targets}
            found: dict[str, str] = {}
            with tarfile.open(pdb_tar, "r:*") as tf:
                for member in tf:
                    if not member.isfile():
                        continue
                    base = Path(member.name).name
                    if base in expected_by_name:
                        src = tf.extractfile(member)
                        if src is not None:
                            h = hashlib.sha256()
                            for chunk in iter(lambda: src.read(65536), b""):
                                h.update(chunk)
                            found[base] = h.hexdigest()
            for fname, exp_sha in expected_by_name.items():
                act_sha = found.get(fname)
                if act_sha is None:
                    errors.append(f"Local pdb_refs.tar.gz missing {fname}")
                elif act_sha != exp_sha:
                    errors.append(f"Local pdb_refs.tar.gz SHA-256 mismatch for {fname}")
            pdb_archive_status["verified_count"] = sum(
                1 for fname, exp_sha in expected_by_name.items() if found.get(fname) == exp_sha
            )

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
) -> tuple[dict[str, Any], str]:
    """Load summary JSON and require byte-identical copy inside its bundle tarball."""
    summary_path = dispatch_dir / summary_filename
    bundle_path = dispatch_dir / bundle_tar_filename
    if not summary_path.is_file() or summary_path.is_symlink():
        raise FileNotFoundError(f"Missing {summary_filename} in {dispatch_dir}")
    if not bundle_path.is_file() or bundle_path.is_symlink():
        raise FileNotFoundError(f"Missing {bundle_tar_filename} in {dispatch_dir}")

    summary_bytes = summary_path.read_bytes()
    summary_sha = hashlib.sha256(summary_bytes).hexdigest()

    bundle_member_bytes: bytes | None = None
    with tarfile.open(bundle_path, "r:*") as tf:
        for member in tf:
            if member.issym() or member.islnk() or not member.isfile():
                continue
            if member.name == summary_filename or member.name == f"./{summary_filename}":
                if member.size > 32 * 1024 * 1024:
                    raise ValueError(f"{summary_filename} inside {bundle_tar_filename} exceeds 32 MiB cap")
                src = tf.extractfile(member)
                if src is not None:
                    bundle_member_bytes = src.read(32 * 1024 * 1024 + 1)
                    if len(bundle_member_bytes) > 32 * 1024 * 1024:
                        raise ValueError(f"{summary_filename} inside {bundle_tar_filename} exceeded 32 MiB cap")
                break
    if bundle_member_bytes is None:
        raise ValueError(f"{bundle_tar_filename} does not contain internal {summary_filename}")
    if bundle_member_bytes != summary_bytes:
        raise ValueError(f"Dispatch {summary_filename} differs from bundle internal copy (tamper/mismatch)")
    return json.loads(summary_bytes.decode("utf-8")), summary_sha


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
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            val = extractor(row)
            if val is None or not math.isfinite(float(val)):
                raise ValueError(f"Missing/non-finite {metric_name} for {row.get('compound_id')}")
            rec = {
                "compound_id": row["compound_id"],
                "role": row["role"],
                "score": f"{float(val):.6f}",
                "method": metric_name,
                "assay_id": row["assay_id"],
                "label_source": row["label_source"],
            }
            writer.writerow(rec)
            scored_rows.append({**rec, "score": float(val)})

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
    w1_path = (repo_root / rel).resolve()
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


def build_wave2_scorecard(
    *,
    manifest_path: Path = MANIFEST_PATH,
    data_root: Path = REPO_ROOT / "data" / "structures",
    out_path: Path = DEFAULT_SCORECARD_OUT,
    custom_out: bool = False,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    manifest_resolved = manifest_path.resolve()
    out_resolved = out_path.resolve(strict=False)
    docking_dir = (data_root / "colab-wave2-docking").resolve()
    md_dir = (data_root / "colab-wave2-md").resolve()

    if out_resolved == manifest_resolved:
        raise ValueError("Refusing to overwrite wave2_manifest.json with --out")
    for forbidden_dir in (docking_dir, md_dir):
        if _same_or_child(out_resolved, forbidden_dir):
            raise ValueError(f"Refusing to write scorecard inside Wave 2 input directory: {forbidden_dir}")

    mcheck = validate_wave2_manifest(manifest_resolved, repo_root=repo_root, check_local_pdb_archive=False)
    if not mcheck["valid"]:
        raise ValueError("Invalid wave2_manifest.json: " + "; ".join(mcheck["errors"]))
    manifest = json.loads(manifest_resolved.read_text(encoding="utf-8"))

    docking_summary, docking_sha = _load_verified_summary_pair(
        docking_dir, "wave2_docking_summary.json", "wave2_docking_results.tar.gz"
    )
    if docking_summary.get("wave2_manifest_sha256") != mcheck["manifest_sha256"]:
        raise ValueError("Docking summary wave2_manifest_sha256 does not match wave2_manifest.json")

    md_summary: dict[str, Any] | None = None
    md_sha: str | None = None
    if (md_dir / "wave2_md_summary.json").is_file():
        md_summary, md_sha = _load_verified_summary_pair(
            md_dir, "wave2_md_summary.json", "wave2_md_results.tar.gz"
        )
        if md_summary.get("wave2_manifest_sha256") != mcheck["manifest_sha256"]:
            raise ValueError("MD summary wave2_manifest_sha256 does not match wave2_manifest.json")
        if md_summary.get("docking_summary_sha256") != docking_sha:
            raise ValueError("MD summary docking_summary_sha256 does not match verified docking summary")

    # Validate manifest-bound native redocking entries
    manifest_targets = {t["id"]: t for t in manifest["native_redock_targets"]}
    redock_by_id = {r["id"]: r for r in docking_summary.get("native_redock") or []}
    missing_redock = sorted(set(manifest_targets) - set(redock_by_id))
    if missing_redock:
        raise ValueError(f"Docking summary missing native redock target(s): {', '.join(missing_redock)}")

    redock_records: list[dict[str, Any]] = []
    for tid, mt in manifest_targets.items():
        row = redock_by_id[tid]
        if row.get("reference_sha256") != mt["reference_sha256"]:
            raise ValueError(f"Native redock {tid} reference_sha256 does not match manifest")
        redock_records.append({
            "id": tid,
            "pdb_id": mt["pdb_id"],
            "target_family": mt["target_family"],
            "ligand_ccd": mt["ligand_ccd"],
            "compound_id": mt["compound_id"],
            "status": row.get("status"),
            "vina_affinity_kcal_mol": row.get("vina_affinity_kcal_mol"),
            "cnn_score": row.get("cnn_score"),
            "cnn_affinity": row.get("cnn_affinity"),
            "rmsd_top_cnn_angstrom": row.get("rmsd_top_cnn_angstrom"),
            "rmsd_top_vina_angstrom": row.get("rmsd_top_vina_angstrom"),
            "rmsd_best_of_modes_angstrom": row.get("rmsd_best_of_modes_angstrom"),
            "within_2a_top_cnn": row.get("within_2a_top_cnn"),
            "within_2a_top_vina": row.get("within_2a_top_vina"),
        })

    # Validate manifest-bound BCL-xL cross-docking panel and run isolated docking_benchmark reports
    panel = manifest["bclxl_cross_docking_panel"]
    manifest_compounds = {c["compound_id"]: c for c in panel["compounds"]}
    bedroc_alpha = float((manifest.get("docking_params") or {}).get("bedroc_alpha", 20.0))

    reports_base = (
        out_resolved.parent / f"{out_resolved.name}.reports"
        if custom_out
        else data_root.resolve() / "colab-wave2-scorecard-reports"
    )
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
            ordered_rows: list[dict[str, Any]] = []
            for cid, mc in manifest_compounds.items():
                row = by_cid[cid]
                if row.get("status") != "ok":
                    raise ValueError(f"Receptor {rec_tid} compound {cid} docking status is {row.get('status')!r}")
                if row.get("role") != mc["role"]:
                    raise ValueError(f"Receptor {rec_tid} compound {cid} role mismatch vs manifest")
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

        # Summarize MD stage if present
        md_section: dict[str, Any] = {"status": "not_run_yet", "trajectories": []}
        if md_summary is not None:
            manifest_md_ids = {m["id"]: m for m in manifest["md_rescore_panel"]}
            traj_by_id = {t["id"]: t for t in md_summary.get("trajectories") or []}
            missing_md = sorted(set(manifest_md_ids) - set(traj_by_id))
            if missing_md:
                raise ValueError(f"MD summary missing panel trajectory(ies): {', '.join(missing_md)}")
            md_rows = []
            for mid, mm in manifest_md_ids.items():
                tr = traj_by_id[mid]
                md_rows.append({
                    "id": mid,
                    "receptor_target_id": mm["receptor_target_id"],
                    "compound_id": mm["compound_id"],
                    "role": mm["role"],
                    "status": tr.get("status"),
                    "production_ns": tr.get("production_ns"),
                    "median_ligand_rmsd_tail_angstrom": tr.get("median_ligand_rmsd_tail_angstrom"),
                    "max_ligand_rmsd_angstrom": tr.get("max_ligand_rmsd_angstrom"),
                    "median_receptor_ca_rmsd_tail_angstrom": tr.get("median_receptor_ca_rmsd_tail_angstrom"),
                    "median_contact_retention_tail": tr.get("median_contact_retention_tail"),
                    "pose_retained_below_threshold": tr.get("pose_retained_below_threshold"),
                })
            md_section = {
                "status": "completed",
                "md_summary_sha256": md_sha,
                "runtime_observed": md_summary.get("runtime_observed"),
                "md_params": md_summary.get("md_params"),
                "trajectories": md_rows,
            }

        # Audit CU spend across Wave 2 dispatch receipts if present
        receipt_files: list[Path] = []
        for dirname in WAVE2_RECEIPT_DIRS:
            rp = data_root / dirname / "dispatch_receipt.json"
            if rp.is_file():
                receipt_files.append(rp)
        cu_ceiling = float((manifest.get("compute_policy") or {}).get("cu_budget_ceiling", 45.0))
        cu_audit = (
            cd.audit_receipts(receipt_files, cu_ceiling=cu_ceiling)
            if receipt_files
            else {
                "cu_ceiling": cu_ceiling,
                "start_pool_balance_cu": None,
                "end_pool_balance_cu": None,
                "net_cu_spent": 0.0,
                "within_ceiling": True,
                "all_allocated_sessions_stopped_cleanly": True,
                "sessions": [],
            }
        )

        # Build compact Wave 1 vs Wave 2 comparison
        wave1_comp = _load_wave1_comparison(repo_root, manifest)
        try:
            reports_rel = run_dir.relative_to(out_resolved.parent).as_posix()
        except ValueError:
            reports_rel = run_dir.name

        scorecard = {
            "schema_version": 1,
            "study_id": manifest["study_id"],
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "wave2_manifest_sha256": mcheck["manifest_sha256"],
            "docking_summary_sha256": docking_sha,
            "epistemic_boundaries": manifest["epistemic_boundaries"],
            "runtime_observed_docking": docking_summary.get("runtime_observed"),
            "benchmark_reports_run_dir": reports_rel,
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
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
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
    parser = argparse.ArgumentParser(description="Validate Wave 2 manifest or assemble wave2_scorecard.json locally (0 CU)")
    parser.add_argument("--manifest", default=str(MANIFEST_PATH))
    parser.add_argument("--data-root", default=str(REPO_ROOT / "data" / "structures"))
    parser.add_argument("--out", default=None, help="Output scorecard JSON path (defaults to wave2_scorecard.json)")
    parser.add_argument("--check-manifest", action="store_true", help="Validate manifest, Wave 1 consistency, and local PDB refs (0 CU)")
    args = parser.parse_args(argv)

    manifest_path = Path(args.manifest).resolve()
    if args.check_manifest:
        result = validate_wave2_manifest(manifest_path, repo_root=REPO_ROOT, check_local_pdb_archive=True)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0 if result["valid"] else 1

    out_path = Path(args.out).resolve() if args.out else DEFAULT_SCORECARD_OUT
    scorecard = build_wave2_scorecard(
        manifest_path=manifest_path,
        data_root=Path(args.data_root).resolve(),
        out_path=out_path,
        custom_out=args.out is not None,
        repo_root=REPO_ROOT,
    )
    print(f"Wrote Wave 2 scorecard: {out_path}")
    print(f"Benchmark reports run dir: {scorecard['benchmark_reports_run_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
