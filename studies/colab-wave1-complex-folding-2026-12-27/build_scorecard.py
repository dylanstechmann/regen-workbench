#!/usr/bin/env python3
"""Verify Colab Wave 1 artifacts locally, run docking_benchmark.py, and emit wave1_scorecard.json.

Pure Python standard library + local regen-workbench tools (no GPU or network required).
Reads raw artifacts from gitignored data/structures/colab-wave1-* and writes compact,
hash-linked verification summaries under studies/colab-wave1-complex-folding-2026-12-27/.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDY_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(REPO_ROOT / "tools"))
import colab_dispatch as cd  # noqa: E402
import docking_benchmark as db  # noqa: E402

WAVE1_CU_CEILING = float(cd.DEFAULT_MAX_CU_BUDGET)  # SECRETS-GUARD-IGNORE

RECEIPT_DIRS = (
    "colab-wave1-t4-smoke",
    "colab-wave1-openfold3",
    "colab-wave1-openfold3-a100",
    "colab-wave1-openfold3-h100",
    "colab-wave1-openfold3-g4",
    "colab-wave1-openfold3-l4",
    "colab-wave1-openfold3-t4",
    "colab-wave1-boltz2-t4",
    "colab-wave1-boltz2-struct",
    "colab-wave1-boltz2-affinity",
    "colab-wave1-boltz2-affinity-v2",
)


def _noop_record(action: str, payload: dict[str, Any], outputs: list[Path]) -> None:
    return None


def _scrub_err(value: Any, limit: int = 300) -> str:
    return cd._scrub_home(cd.redact_secrets(str(value)))[:limit]


def _run_docking_benchmark_for_metric(
    compounds: list[dict[str, Any]],
    *,
    metric_name: str,
    extractor: Callable[[dict[str, Any]], float | int | None],
    direction: str,
    csv_path: Path,
    report_dir: Path,
    data_root: Path,
) -> dict[str, Any]:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["compound_id", "role", "score", "method", "assay_id", "label_source"]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in compounds:
            score = extractor(row)
            if score is None:
                raise ValueError(f"Missing {metric_name} for {row['compound_id']}")
            writer.writerow({
                "compound_id": row["compound_id"],
                "role": row["role"],
                "score": f"{float(score):.6f}",
                "method": metric_name,
                "assay_id": row["assay_id"],
                "label_source": row["label_source"],
            })

    # Regenerate deterministic docking_benchmark.py report directory cleanly.
    if report_dir.exists():
        shutil.rmtree(report_dir)

    report = db.create_report(
        str(csv_path.resolve()),
        str(report_dir.resolve()),
        direction,
        workbench_root=REPO_ROOT,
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
    return {
        "method": metric_name,
        "direction": direction,
        "report_manifest_sha256": cd.sha256_file(report_dir / "manifest.json"),
        "input_csv_sha256": cd.sha256_file(csv_path),
        "metrics": metrics_doc,
        "ranking": ranked_rows,
        "report_summary": report,
    }


def _bundle_manifest_targets(struct_root: Path) -> dict[str, Path]:
    return {
        "t4_smoke": struct_root / "colab-wave1-t4-smoke" / "manifest.json",
        "openfold3_dispatch": struct_root / "colab-wave1-openfold3-t4" / "manifest.json",
        "openfold3_bundle": struct_root / "colab-wave1-openfold3-t4" / "bundle" / "manifest.json",
        "boltz2_struct_dispatch": struct_root / "colab-wave1-boltz2-struct" / "manifest.json",
        "boltz2_struct_bundle": struct_root / "colab-wave1-boltz2-struct" / "bundle" / "manifest.json",
        "boltz2_affinity_dispatch": struct_root / "colab-wave1-boltz2-affinity-v2" / "manifest.json",
        "boltz2_affinity_bundle": struct_root / "colab-wave1-boltz2-affinity-v2" / "bundle" / "manifest.json",
    }


def _summary_copy_targets(struct_root: Path) -> dict[str, tuple[Path, Path]]:
    """Dispatch-side and uploaded-bundle copies of each Wave 1 JSON summary."""
    return {
        "openfold3": (
            struct_root / "colab-wave1-openfold3-t4" / "of3_wave1_summary.json",
            struct_root / "colab-wave1-openfold3-t4" / "bundle" / "of3_wave1_summary.json",
        ),
        "boltz2_struct": (
            struct_root / "colab-wave1-boltz2-struct" / "boltz2_wave1_summary.json",
            struct_root / "colab-wave1-boltz2-struct" / "bundle" / "boltz2_wave1_summary.json",
        ),
        "boltz2_affinity": (
            struct_root / "colab-wave1-boltz2-affinity-v2" / "boltz2_affinity_summary.json",
            struct_root / "colab-wave1-boltz2-affinity-v2" / "bundle" / "boltz2_affinity_summary.json",
        ),
    }


def _manifest_summary_candidates(struct_root: Path) -> dict[str, Path]:
    """Summary file each dispatch/bundle manifest must explicitly list and verify."""
    summaries = _summary_copy_targets(struct_root)
    return {
        "openfold3_dispatch": summaries["openfold3"][0],
        "openfold3_bundle": summaries["openfold3"][1],
        "boltz2_struct_dispatch": summaries["boltz2_struct"][0],
        "boltz2_struct_bundle": summaries["boltz2_struct"][1],
        "boltz2_affinity_dispatch": summaries["boltz2_affinity"][0],
        "boltz2_affinity_bundle": summaries["boltz2_affinity"][1],
    }


def _check_required_inputs(struct_root: Path) -> list[Path]:
    required = [
        struct_root / "colab-wave1-openfold3-t4" / "of3_wave1_summary.json",
        struct_root / "colab-wave1-boltz2-struct" / "boltz2_wave1_summary.json",
        struct_root / "colab-wave1-boltz2-affinity-v2" / "boltz2_affinity_summary.json",
        *_bundle_manifest_targets(struct_root).values(),
    ]
    return [p for p in required if not p.is_file()]


def _verify_all_bundles(struct_root: Path) -> dict[str, Any]:
    bundle_checks: dict[str, Any] = {}
    summary_candidates = _manifest_summary_candidates(struct_root)
    for name, mpath in _bundle_manifest_targets(struct_root).items():
        # colab_dispatch.verify_structure_manifest delegates directly to structure_compare.verify_manifest.
        # Where a manifest belongs to a Wave 1 summary, require the summary to be in the verified output list.
        res = cd.verify_structure_manifest(mpath, candidate=summary_candidates.get(name))
        bundle_checks[name] = {
            "manifest_sha256": res["manifest_sha256"],
            "files_verified": res["files_verified"],
            "structure_compare_verified": True,
        }
    return bundle_checks


def _verify_top_level_summary_copies(struct_root: Path) -> None:
    """Require dispatch-side summaries to be byte-identical to their manifest-verified bundle copies."""
    for name, (top_path, bundle_path) in _summary_copy_targets(struct_root).items():
        if not top_path.is_file() or not bundle_path.is_file():
            raise ValueError(f"Missing {name} summary copy for consistency verification")
        top_sha = cd.sha256_file(top_path)
        bundle_sha = cd.sha256_file(bundle_path)
        if top_sha != bundle_sha:
            raise ValueError(
                f"Summary copy SHA-256 mismatch for {name}: dispatch={top_sha} != bundle={bundle_sha}"
            )


def _audit_receipts(struct_root: Path) -> dict[str, Any]:
    receipt_paths = [struct_root / dname / "dispatch_receipt.json" for dname in RECEIPT_DIRS]
    raw = cd.audit_receipts(receipt_paths, cu_ceiling=WAVE1_CU_CEILING)
    # Preserve Wave 1's committed scorecard key names while consuming wave-agnostic colab_dispatch.audit_receipts().
    out: dict[str, Any] = {
        "hard_wave1_cu_ceiling": raw["cu_ceiling"],
        "start_pool_balance_cu": raw["start_pool_balance_cu"],
        "end_pool_balance_cu": raw["end_pool_balance_cu"],
        "net_wave1_cu_spent": raw["net_cu_spent"],
        "within_ceiling": raw["within_ceiling"],
        "all_allocated_sessions_stopped_cleanly": raw["all_allocated_sessions_stopped_cleanly"],
        "sessions": raw["sessions"],
    }
    if "missing_receipt_dirs" in raw:
        out["missing_receipt_dirs"] = raw["missing_receipt_dirs"]
    return out


def _compact_structural_row(
    tid: str,
    manifest_target: dict[str, Any],
    of3_target: dict[str, Any],
    of3_eval: dict[str, Any] | None,
    b2_target: dict[str, Any],
) -> dict[str, Any]:
    def _extract_model(t_doc: dict[str, Any], eval_doc: dict[str, Any] | None) -> dict[str, Any]:
        ev = eval_doc if eval_doc is not None else t_doc
        comp = ev.get("structure_compare") or {}
        al = comp.get("alignment") or {}
        pa = comp.get("partner") or {}
        cc = pa.get("ca_contacts") or {}
        lr = ev.get("ligand_rmsd") or {}
        cf = t_doc.get("confidence") or {}
        raw_alt = ev.get("alt_partner_comparisons")
        if isinstance(raw_alt, dict):
            clean_alt: dict[str, Any] = {}
            for k, v in raw_alt.items():
                if isinstance(v, dict) and v.get("error"):
                    clean_alt[k] = {**v, "error": _scrub_err(v["error"])}
                else:
                    clean_alt[k] = v
            alt_comparisons: Any = clean_alt
        else:
            alt_comparisons = raw_alt
        row: dict[str, Any] = {
            "status": t_doc.get("status"),
            "structure_sha256": t_doc.get("structure_sha256"),
            "iptm": round(float(cf["iptm"]), 4) if cf.get("iptm") is not None else None,
            "ptm": round(float(cf["ptm"]), 4) if cf.get("ptm") is not None else None,
            "ca_rmsd_angstrom": al.get("ca_rmsd_angstrom"),
            "matched_ca_atoms": al.get("matched_ca_atoms"),
            "partner_pose_ca_rmsd_angstrom": pa.get("pose_ca_rmsd_angstrom"),
            "partner_intrinsic_ca_rmsd_angstrom": pa.get("intrinsic_ca_rmsd_angstrom"),
            "contacts_recovered": cc.get("recovered_count"),
            "contacts_reference": cc.get("reference_count"),
            "alt_partner_comparisons": alt_comparisons,
            "ligand_atom_name_rmsd_angstrom": lr.get("atom_name_heavy_rmsd_angstrom"),
            "ligand_symmetry_rmsd_angstrom": lr.get("symmetry_aware_heavy_rmsd_angstrom"),
            "ligand_centroid_distance_angstrom": lr.get("centroid_distance_angstrom"),
        }
        if "chain_pair_iptm" in cf:
            row["chain_pair_iptm"] = {k: round(float(v), 4) for k, v in cf["chain_pair_iptm"].items()}
        if "complex_plddt" in cf:
            row["complex_plddt"] = round(float(cf["complex_plddt"]), 4)
        if "avg_plddt" in cf:
            row["avg_plddt"] = round(float(cf["avg_plddt"]), 2)
        if (comp.get("candidate") or {}).get("occupancy_default_injected"):
            row["occupancy_default_injected"] = True
        if lr.get("symmetry_error"):
            row["ligand_symmetry_error"] = _scrub_err(lr["symmetry_error"])
        # Read run-owned errors from t_doc; read evaluation-owned errors strictly from active ev
        # so superseded pre-patch evaluation errors in t_doc never leak onto succeeded re-evaluations.
        for run_err_key in ("error", "confidence_parse_error"):
            if t_doc.get(run_err_key):
                row[run_err_key] = _scrub_err(t_doc[run_err_key])
        for eval_err_key in ("structure_compare_error", "ligand_rmsd_error", "cross_model_error"):
            if ev.get(eval_err_key):
                row[eval_err_key] = _scrub_err(ev[eval_err_key])
        return row

    out: dict[str, Any] = {
        "id": tid,
        "track": manifest_target["track"],
        "pdb_id": manifest_target.get("pdb_id"),
        "use_msa": bool(manifest_target.get("use_msa", True)),
        "exploratory_no_pdb_reference": bool(manifest_target.get("exploratory_no_pdb_reference", False)),
        "openfold3_v051": _extract_model(of3_target, of3_eval),
        "boltz2_v221": _extract_model(b2_target, None),
    }
    if b2_target.get("cross_model_vs_openfold3"):
        xc = b2_target["cross_model_vs_openfold3"]
        xc_al = xc.get("alignment") or {}
        xc_pa = xc.get("partner") or {}
        xc_cc = xc_pa.get("ca_contacts") or {}
        out["cross_model_boltz2_vs_openfold3"] = {
            "receptor_ca_rmsd_angstrom": xc_al.get("ca_rmsd_angstrom"),
            "partner_pose_ca_rmsd_angstrom": xc_pa.get("pose_ca_rmsd_angstrom"),
            "partner_intrinsic_ca_rmsd_angstrom": xc_pa.get("intrinsic_ca_rmsd_angstrom"),
            "contacts_recovered": xc_cc.get("recovered_count"),
            "contacts_reference": xc_cc.get("reference_count"),
        }
    elif b2_target.get("cross_model_error"):
        out["cross_model_error"] = _scrub_err(b2_target["cross_model_error"])
    return out


def _merge_weights_observed(*weight_lists: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for wlist in weight_lists:
        for entry in wlist or []:
            key = (str(entry.get("filename", "")), str(entry.get("sha256", "")))
            if key not in merged:
                merged[key] = dict(entry)
    return [merged[k] for k in sorted(merged)]


def main(
    struct_root: Path | None = None,
    *,
    data_root: Path | None = None,
    out_path: Path | None = None,
) -> int:
    default_data = cd.default_data_root()
    if struct_root is None:
        eff_data = data_root.resolve(strict=False) if data_root is not None else default_data
        eff_struct = eff_data / "structures"
    else:
        eff_struct = struct_root.resolve(strict=False)
        if data_root is not None:
            eff_data = data_root.resolve(strict=False)
        elif eff_struct.is_relative_to(default_data):
            eff_data = default_data
        else:
            eff_data = eff_struct.parent

    missing = _check_required_inputs(eff_struct)
    if missing:
        print(
            "build_scorecard: missing gitignored Wave 1 artifacts under "
            f"{eff_struct} ({len(missing)} file(s), first: {missing[0]}).\n"
            "See studies/colab-wave1-complex-folding-2026-12-27/README.md ('Reproducing This Study') "
            "for the Colab dispatch and bundle extraction steps.",
            file=sys.stderr,
        )
        return 2

    targets_manifest = json.loads((STUDY_DIR / "targets_manifest.json").read_text(encoding="utf-8"))

    # Verify manifest-covered local artifacts before trusting any summary contents.
    bundle_verification = _verify_all_bundles(eff_struct)
    _verify_top_level_summary_copies(eff_struct)
    of3_summary = json.loads((eff_struct / "colab-wave1-openfold3-t4" / "of3_wave1_summary.json").read_text(encoding="utf-8"))
    b2_struct = json.loads((eff_struct / "colab-wave1-boltz2-struct" / "boltz2_wave1_summary.json").read_text(encoding="utf-8"))
    b2_aff = json.loads((eff_struct / "colab-wave1-boltz2-affinity-v2" / "boltz2_affinity_summary.json").read_text(encoding="utf-8"))
    cu_audit = _audit_receipts(eff_struct)

    of3_by_id = {t["id"]: t for t in of3_summary["targets"]}
    of3_eval_by_id = b2_struct.get("openfold3_pdb_evaluations") or {}
    b2_by_id = {t["id"]: t for t in b2_struct["targets"]}

    # Fail-closed cross-bundle SHA-256 verification between committed manifest IDs,
    # OpenFold3 predictions (summary + local bundle CIF), Boltz-2's OpenFold3 re-evaluations,
    # and cross-model exploratory comparisons.
    manifest_ids = {t["id"] for t in targets_manifest["structural_targets"]}
    of3_struct_dir = (eff_struct / "colab-wave1-openfold3-t4" / "bundle" / "structures").resolve(strict=False)
    for tid, ev_doc in of3_eval_by_id.items():
        if tid not in manifest_ids or tid not in of3_by_id:
            raise ValueError(f"openfold3_pdb_evaluations references unknown target {tid!r}")
        expected_sha = of3_by_id[tid].get("structure_sha256")
        eval_sha = ev_doc.get("openfold3_cif_sha256")
        if not isinstance(expected_sha, str) or not HEX64_RE.fullmatch(expected_sha):
            raise ValueError(f"Missing or invalid OpenFold3 structure_sha256 for {tid!r}")
        if eval_sha != expected_sha:
            raise ValueError(
                f"Cross-bundle SHA-256 mismatch for {tid}: "
                f"openfold3_pdb_evaluations={eval_sha} != of3_wave1_summary={expected_sha}"
            )
        local_cif = (of3_struct_dir / f"{tid}.cif").resolve(strict=False)
        if not local_cif.is_relative_to(of3_struct_dir) or not local_cif.is_file():
            raise ValueError(f"Missing local OpenFold3 bundle CIF for cross-bundle verification: {tid}")
        disk_sha = cd.sha256_file(local_cif)
        if disk_sha != expected_sha:
            raise ValueError(
                f"Local OpenFold3 bundle CIF SHA-256 mismatch for {tid}: {disk_sha} != {expected_sha}"
            )

    for tid, b2_doc in b2_by_id.items():
        xcomp = b2_doc.get("cross_model_vs_openfold3")
        if not isinstance(xcomp, dict):
            continue
        if tid not in manifest_ids or tid not in of3_by_id:
            raise ValueError(f"cross_model_vs_openfold3 references unknown target {tid!r}")
        reference = xcomp.get("reference")
        ref_sha = reference.get("sha256") if isinstance(reference, dict) else None
        of3_target = of3_by_id[tid]
        expected_sha = of3_target.get("structure_sha256") if isinstance(of3_target, dict) else None
        if not isinstance(expected_sha, str) or not HEX64_RE.fullmatch(expected_sha):
            raise ValueError(f"Missing or invalid OpenFold3 structure_sha256 for {tid!r}")
        if not isinstance(ref_sha, str) or not HEX64_RE.fullmatch(ref_sha):
            raise ValueError(f"Missing or invalid cross-model reference SHA-256 for {tid!r}")
        if ref_sha != expected_sha:
            raise ValueError(
                f"Cross-model SHA-256 mismatch for {tid}: reference={ref_sha} != of3_wave1_summary={expected_sha}"
            )

    structural_rows = [
        _compact_structural_row(
            t["id"],
            t,
            of3_by_id[t["id"]],
            of3_eval_by_id.get(t["id"]),
            b2_by_id[t["id"]],
        )
        for t in targets_manifest["structural_targets"]
    ]

    # Run tools/docking_benchmark.py locally on the 12-compound BCL-xL panel across 3 metrics
    panel_compounds = b2_aff["bclxl_affinity_panel"]["compounds"]
    bench_root = eff_struct / "colab-wave1-boltz2-affinity-v2" / "docking_benchmarks"
    bench_prob = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_affinity_probability_binary",
        extractor=lambda r: (r.get("affinity") or {}).get("affinity_probability_binary"),
        direction="higher",
        csv_path=bench_root / "bclxl_boltz2_affinity_prob.csv",
        report_dir=bench_root / "report_affinity_prob",
        data_root=eff_data,
    )
    bench_val = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_affinity_pred_value",
        extractor=lambda r: (r.get("affinity") or {}).get("affinity_pred_value"),
        direction="lower",
        csv_path=bench_root / "bclxl_boltz2_affinity_pred_value.csv",
        report_dir=bench_root / "report_affinity_pred_value",
        data_root=eff_data,
    )
    bench_iptm = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_complex_iptm",
        extractor=lambda r: (r.get("confidence") or {}).get("iptm"),
        direction="higher",
        csv_path=bench_root / "bclxl_boltz2_iptm.csv",
        report_dir=bench_root / "report_iptm",
        data_root=eff_data,
    )

    # Verify the actual Biopython version recorded inside all structure_compare.py comparison JSONs
    # (outer Colab Python 3.13.18 ran structure_compare.py, separate from boltz's isolated Python 3.12 venv).
    comp_dir = eff_struct / "colab-wave1-boltz2-struct" / "bundle" / "comparisons"
    observed_eval_biopython_set: set[str] = set()
    for p in sorted(comp_dir.glob("*.json")):
        bio_ver = json.loads(p.read_text(encoding="utf-8")).get("biopython_version")
        if bio_ver:
            observed_eval_biopython_set.add(str(bio_ver))
    observed_eval_biopython = sorted(observed_eval_biopython_set)
    b2_struct_runtime = dict(b2_struct["runtime_observed"])
    b2_struct_runtime["boltz_venv_biopython_version"] = b2_struct["package_versions"].get("biopython")
    if len(observed_eval_biopython) == 1:
        b2_struct_runtime["biopython_version"] = observed_eval_biopython[0]
        b2_struct_runtime["structure_compare_biopython_version"] = observed_eval_biopython[0]

    scorecard = {
        "schema_version": 1,
        "study_id": targets_manifest["study_id"],
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "targets_manifest_sha256": cd.sha256_file(STUDY_DIR / "targets_manifest.json"),
        "epistemic_boundaries": targets_manifest["epistemic_boundaries"],
        "models": {
            "openfold3": {
                "version": of3_summary["package_versions"]["openfold3"],
                "python": of3_summary["package_versions"]["of3_python"],
                "torch": of3_summary["package_versions"]["torch"],
                "checkpoint": of3_summary["checkpoint"],
                "runtime_observed": of3_summary["runtime_observed"],
                "batch_timings_seconds": of3_summary["batch_timings_seconds"],
                "license": "Apache-2.0",
            },
            "boltz2": {
                "version": b2_struct["package_versions"]["boltz"],
                "python": b2_struct["package_versions"]["boltz_python"],
                "torch": b2_struct["package_versions"]["torch"],
                "weights_observed": _merge_weights_observed(
                    b2_struct.get("weights_observed"),
                    b2_aff.get("weights_observed"),
                ),
                "runtime_observed_struct": b2_struct_runtime,
                "runtime_observed_affinity": b2_aff["runtime_observed"],
                "batch_timings_struct_seconds": b2_struct["batch_timings_seconds"],
                "batch_timings_affinity_seconds": b2_aff["batch_timings_seconds"],
                "license": "MIT",
            },
        },
        "colab_cu_audit": cu_audit,
        "local_manifest_verification": bundle_verification,
        "baselines_2026_10_03": targets_manifest["baselines_2026_10_03"],
        "structural_benchmarks": structural_rows,
        "bclxl_affinity_calibration": {
            "target_name": b2_aff["bclxl_affinity_panel"]["target_name"],
            "shared_msa_reused": b2_aff["bclxl_affinity_panel"]["shared_msa_reused"],
            "shared_msa_sha256": b2_aff["bclxl_affinity_panel"]["shared_msa_sha256"],
            "compounds": [
                {
                    "compound_id": c["compound_id"],
                    "role": c["role"],
                    "pubchem_cid": c["pubchem_cid"],
                    "assay_id": c["assay_id"],
                    "label_source": c["label_source"],
                    "affinity_probability_binary": round(float(c["affinity"]["affinity_probability_binary"]), 6),
                    "affinity_pred_value": round(float(c["affinity"]["affinity_pred_value"]), 6),
                    "iptm": round(float(c["confidence"]["iptm"]), 6),
                    "structure_sha256": c["structure_sha256"],
                }
                for c in panel_compounds
            ],
            "docking_benchmark_reports": {
                "boltz2_affinity_probability_binary": {
                    "direction": bench_prob["direction"],
                    "input_csv_sha256": bench_prob["input_csv_sha256"],
                    "report_manifest_sha256": bench_prob["report_manifest_sha256"],
                    "ranking_metrics": bench_prob["metrics"]["ranking"],
                    "ranking": bench_prob["ranking"],
                },
                "boltz2_affinity_pred_value": {
                    "direction": bench_val["direction"],
                    "input_csv_sha256": bench_val["input_csv_sha256"],
                    "report_manifest_sha256": bench_val["report_manifest_sha256"],
                    "ranking_metrics": bench_val["metrics"]["ranking"],
                    "ranking": bench_val["ranking"],
                },
                "boltz2_complex_iptm": {
                    "direction": bench_iptm["direction"],
                    "input_csv_sha256": bench_iptm["input_csv_sha256"],
                    "report_manifest_sha256": bench_iptm["report_manifest_sha256"],
                    "ranking_metrics": bench_iptm["metrics"]["ranking"],
                    "ranking": bench_iptm["ranking"],
                },
            },
        },
    }

    target_out = out_path if out_path is not None else (STUDY_DIR / "wave1_scorecard.json")
    target_out.parent.mkdir(parents=True, exist_ok=True)
    target_out.write_text(json.dumps(scorecard, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {target_out} ({target_out.stat().st_size} B)")
    print(f"Net Wave 1 CU spent: {cu_audit['net_wave1_cu_spent']} / {WAVE1_CU_CEILING} ceiling")
    for k, rep in scorecard["bclxl_affinity_calibration"]["docking_benchmark_reports"].items():
        rm = rep["ranking_metrics"]
        print(f"  docking_benchmark {k}: ROC_AUC={rm['roc_auc']:.4f} small_set_warning={rm['small_control_set_warning']}")
    return 0


def cli_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="build_scorecard.py",
        description="Verify Colab Wave 1 local bundles, run docking_benchmark.py, and build wave1_scorecard.json.",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=None,
        help="Override data root directory (default: $REGEN_DATA or repo data/)",
    )
    parser.add_argument(
        "--struct-root",
        type=Path,
        default=None,
        help="Override structures directory (default: <data-root>/structures)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output scorecard JSON path (default: studies/.../wave1_scorecard.json)",
    )
    args = parser.parse_args(argv)
    return main(struct_root=args.struct_root, data_root=args.data_root, out_path=args.out)


if __name__ == "__main__":
    raise SystemExit(cli_main())
