#!/usr/bin/env python3
"""Verify Colab Wave 1 artifacts locally, run docking_benchmark.py, and emit wave1_scorecard.json.

Pure Python standard library + local regen-workbench tools (no GPU or network required).
Reads raw artifacts from gitignored data/structures/colab-wave1-* and writes compact,
hash-linked verification summaries under studies/colab-wave1-complex-folding-2026-12-27/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDY_DIR = Path(__file__).resolve().parent
DATA_ROOT = REPO_ROOT / "data"
STRUCT_ROOT = DATA_ROOT / "structures"

sys.path.insert(0, str(REPO_ROOT / "tools"))
import colab_dispatch as cd  # noqa: E402
import docking_benchmark as db  # noqa: E402
import structure_compare as sc  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _noop_record(action: str, payload: dict[str, Any], outputs: list[Path]) -> None:
    return None


def _run_docking_benchmark_for_metric(
    compounds: list[dict[str, Any]],
    *,
    metric_name: str,
    extractor,
    direction: str,
    csv_path: Path,
    report_dir: Path,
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

    if report_dir.exists():
        # Reuse existing verified report if exact same directory exists? No: write to fresh stamped or clean prior generated report
        import shutil
        shutil.rmtree(report_dir)

    report = db.create_report(
        str(csv_path.relative_to(REPO_ROOT)),
        str(report_dir.relative_to(REPO_ROOT)),
        direction,
        workbench_root=REPO_ROOT,
        data_root=DATA_ROOT,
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
        "report_manifest_sha256": sha256_file(report_dir / "manifest.json"),
        "input_csv_sha256": sha256_file(csv_path),
        "metrics": metrics_doc,
        "ranking": ranked_rows,
        "report_summary": report,
    }


def _verify_all_bundles() -> dict[str, Any]:
    bundle_checks: dict[str, Any] = {}
    targets = {
        "t4_smoke": STRUCT_ROOT / "colab-wave1-t4-smoke" / "manifest.json",
        "openfold3_dispatch": STRUCT_ROOT / "colab-wave1-openfold3-t4" / "manifest.json",
        "openfold3_bundle": STRUCT_ROOT / "colab-wave1-openfold3-t4" / "bundle" / "manifest.json",
        "boltz2_struct_dispatch": STRUCT_ROOT / "colab-wave1-boltz2-struct" / "manifest.json",
        "boltz2_struct_bundle": STRUCT_ROOT / "colab-wave1-boltz2-struct" / "bundle" / "manifest.json",
        "boltz2_affinity_dispatch": STRUCT_ROOT / "colab-wave1-boltz2-affinity-v2" / "manifest.json",
        "boltz2_affinity_bundle": STRUCT_ROOT / "colab-wave1-boltz2-affinity-v2" / "bundle" / "manifest.json",
    }
    for name, mpath in targets.items():
        res = cd.verify_structure_manifest(mpath)
        # Also cross-check with structure_compare.verify_manifest on first listed file!
        manifest_doc = json.loads(mpath.read_text(encoding="utf-8"))
        first_rel = manifest_doc["files"][0]["path"]
        sc_res = sc.verify_manifest(mpath, mpath.parent / first_rel)
        bundle_checks[name] = {
            "manifest_sha256": res["manifest_sha256"],
            "files_verified": res["files_verified"],
            "structure_compare_verified": sc_res["outputs_verified"] == res["files_verified"],
        }
    return bundle_checks


def session_was_allocated(session_rec: dict[str, Any]) -> bool:
    """Return True if a Colab runtime was allocated (fail closed on ambiguity)."""
    explicit = session_rec.get("session_created")
    if isinstance(explicit, bool):
        return explicit
    # Legacy receipts written before postflight.session_created existed: only an explicit
    # `colab new failed` with no postflight or stop attempt proves no session was allocated.
    err = str(session_rec.get("error_summary") or "")
    if (
        session_rec.get("dispatch_status") == "failed"
        and session_rec.get("session_stopped") is False
        and session_rec.get("sessions_clear_after") is None
        and session_rec.get("end_balance_cu") is None
        and session_rec.get("stop_error") is None
        and err.startswith("colab new failed")
    ):
        return False
    return True


def all_allocated_sessions_stopped_cleanly(sessions: list[dict[str, Any]]) -> bool:
    """Verify at least one session ran and every allocated session stopped with sessions clear."""
    allocated = [s for s in sessions if session_was_allocated(s)]
    return bool(allocated) and all(
        s.get("session_stopped") is True and s.get("sessions_clear_after") is True
        for s in allocated
    )


def _audit_receipts() -> dict[str, Any]:
    receipt_dirs = [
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
    ]
    sessions: list[dict[str, Any]] = []
    balances: list[tuple[str, float]] = []
    for dname in receipt_dirs:
        rpath = STRUCT_ROOT / dname / "dispatch_receipt.json"
        if not rpath.is_file():
            continue
        doc = json.loads(rpath.read_text(encoding="utf-8"))
        pre_cu = ((doc.get("preflight") or {}).get("usage") or {}).get("balance_cu")
        post = doc.get("postflight") or {}
        post_cu = (post.get("end_usage") or {}).get("balance_cu")
        if pre_cu is not None:
            balances.append((doc["started_utc"], float(pre_cu)))
        if post_cu is not None:
            balances.append((doc["finished_utc"], float(post_cu)))
        rec: dict[str, Any] = {
            "run_dir": dname,
            "session_name": doc["session_name"],
            "requested_gpu": doc["requested_gpu"],
            "high_mem_effective": doc["high_mem_effective"],
            "dispatch_status": doc["dispatch_status"],
            "started_utc": doc["started_utc"],
            "finished_utc": doc["finished_utc"],
            "elapsed_wall_seconds": doc["elapsed_wall_seconds"],
            "start_balance_cu": pre_cu,
            "end_balance_cu": post_cu,
            "cu_delta": post.get("cu_delta"),
            "session_created": post.get("session_created"),
            "session_stopped": post.get("session_stopped"),
            "sessions_clear_after": post.get("sessions_clear_after"),
            "stop_error": doc.get("stop_error"),
            "error_summary": (
                (doc.get("error") or "").replace(str(Path.home()), "~")[:180] or None
            ),
            "receipt_sha256": sha256_file(rpath),
        }
        rec["session_allocated"] = session_was_allocated(rec)
        sessions.append(rec)
    balances.sort(key=lambda item: item[0])
    start_pool_cu = balances[0][1] if balances else None
    end_pool_cu = balances[-1][1] if balances else None
    net_cu_spent = round(start_pool_cu - end_pool_cu, 4) if (start_pool_cu is not None and end_pool_cu is not None) else None
    return {
        "hard_wave1_cu_ceiling": 80.0,
        "start_pool_balance_cu": start_pool_cu,
        "end_pool_balance_cu": end_pool_cu,
        "net_wave1_cu_spent": net_cu_spent,
        "within_ceiling": bool(net_cu_spent is not None and net_cu_spent <= 80.0),
        "all_allocated_sessions_stopped_cleanly": all_allocated_sessions_stopped_cleanly(sessions),
        "sessions": sessions,
    }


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
        row: dict[str, Any] = {
            "status": t_doc.get("status"),
            "structure_sha256": t_doc.get("structure_sha256"),
            "iptm": round(float(cf["iptm"]), 4) if cf.get("iptm") is not None else None,
            "ptm": round(float(cf["ptm"]), 4) if cf.get("ptm") is not None else None,
            "ca_rmsd_angstrom": al.get("ca_rmsd_angstrom"),
            "matched_ca_atoms": al.get("matched_ca_atoms"),
        }
        if pa:
            row["partner_pose_ca_rmsd_angstrom"] = pa.get("pose_ca_rmsd_angstrom")
            row["partner_intrinsic_ca_rmsd_angstrom"] = pa.get("intrinsic_ca_rmsd_angstrom")
            row["contacts_recovered"] = cc.get("recovered_count")
            row["contacts_reference"] = cc.get("reference_count")
        if ev.get("alt_partner_comparisons"):
            row["alt_partner_comparisons"] = ev["alt_partner_comparisons"]
        if lr:
            row["ligand_symmetry_rmsd_angstrom"] = lr.get("symmetry_aware_heavy_rmsd_angstrom")
            row["ligand_atom_name_rmsd_angstrom"] = lr.get("atom_name_heavy_rmsd_angstrom")
            row["ligand_centroid_distance_angstrom"] = lr.get("centroid_distance_angstrom")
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
        xm = b2_target["cross_model_vs_openfold3"]
        out["cross_model_boltz2_vs_openfold3"] = {
            "receptor_ca_rmsd_angstrom": xm["alignment"]["ca_rmsd_angstrom"],
            "partner_pose_ca_rmsd_angstrom": (xm.get("partner") or {}).get("pose_ca_rmsd_angstrom"),
            "partner_intrinsic_ca_rmsd_angstrom": (xm.get("partner") or {}).get("intrinsic_ca_rmsd_angstrom"),
            "contacts_recovered": ((xm.get("partner") or {}).get("ca_contacts") or {}).get("recovered_count"),
            "contacts_reference": ((xm.get("partner") or {}).get("ca_contacts") or {}).get("reference_count"),
        }
    return out


def main() -> int:
    targets_manifest = json.loads((STUDY_DIR / "targets_manifest.json").read_text(encoding="utf-8"))
    of3_summary = json.loads((STRUCT_ROOT / "colab-wave1-openfold3-t4" / "of3_wave1_summary.json").read_text(encoding="utf-8"))
    b2_struct = json.loads((STRUCT_ROOT / "colab-wave1-boltz2-struct" / "boltz2_wave1_summary.json").read_text(encoding="utf-8"))
    b2_aff = json.loads((STRUCT_ROOT / "colab-wave1-boltz2-affinity-v2" / "boltz2_affinity_summary.json").read_text(encoding="utf-8"))

    bundle_verification = _verify_all_bundles()
    cu_audit = _audit_receipts()

    # Cross-check OpenFold3 evaluated CIF hashes against the OpenFold3 bundle on disk
    of3_bundle_dir = STRUCT_ROOT / "colab-wave1-openfold3-t4" / "bundle"
    for tid, ev in b2_struct.get("openfold3_pdb_evaluations", {}).items():
        local_cif = of3_bundle_dir / "structures" / f"{tid}.cif"
        if sha256_file(local_cif) != ev["openfold3_cif_sha256"]:
            raise RuntimeError(f"Hash mismatch between local OpenFold3 CIF and evaluated CIF for {tid}")

    of3_by_id = {t["id"]: t for t in of3_summary["targets"]}
    b2_by_id = {t["id"]: t for t in b2_struct["targets"]}
    of3_evals = b2_struct.get("openfold3_pdb_evaluations", {})

    structural_rows = [
        _compact_structural_row(
            t["id"],
            t,
            of3_by_id[t["id"]],
            of3_evals.get(t["id"]),
            b2_by_id[t["id"]],
        )
        for t in targets_manifest["structural_targets"]
    ]

    # Run local tools/docking_benchmark.py across the 12-compound BCL-xL panel
    panel_compounds = b2_aff["bclxl_affinity_panel"]["compounds"]
    bench_root = STRUCT_ROOT / "colab-wave1-boltz2-affinity-v2" / "docking_benchmarks"
    bench_prob = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_affinity_probability_binary",
        extractor=lambda r: (r.get("affinity") or {}).get("affinity_probability_binary"),
        direction="higher",
        csv_path=bench_root / "bclxl_boltz2_affinity_prob.csv",
        report_dir=bench_root / "report_affinity_prob",
    )
    bench_val = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_affinity_pred_value",
        extractor=lambda r: (r.get("affinity") or {}).get("affinity_pred_value"),
        direction="lower",
        csv_path=bench_root / "bclxl_boltz2_affinity_val.csv",
        report_dir=bench_root / "report_affinity_val",
    )
    bench_iptm = _run_docking_benchmark_for_metric(
        panel_compounds,
        metric_name="boltz2_complex_iptm",
        extractor=lambda r: (r.get("confidence") or {}).get("iptm"),
        direction="higher",
        csv_path=bench_root / "bclxl_boltz2_iptm.csv",
        report_dir=bench_root / "report_iptm",
    )

    # Verify the actual Biopython version recorded inside all structure_compare.py comparison JSONs
    # (outer Colab Python 3.13.18 ran structure_compare.py, separate from boltz's isolated Python 3.12 venv).
    comp_dir = STRUCT_ROOT / "colab-wave1-boltz2-struct" / "bundle" / "comparisons"
    observed_eval_biopython = sorted({
        json.loads(p.read_text(encoding="utf-8")).get("biopython_version")
        for p in comp_dir.glob("*.json")
        if json.loads(p.read_text(encoding="utf-8")).get("biopython_version")
    })
    b2_struct_runtime = dict(b2_struct["runtime_observed"])
    b2_struct_runtime["boltz_venv_biopython_version"] = b2_struct["package_versions"].get("biopython")
    if len(observed_eval_biopython) == 1:
        b2_struct_runtime["biopython_version"] = observed_eval_biopython[0]
        b2_struct_runtime["structure_compare_biopython_version"] = observed_eval_biopython[0]

    scorecard = {
        "schema_version": 1,
        "study_id": targets_manifest["study_id"],
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "targets_manifest_sha256": sha256_file(STUDY_DIR / "targets_manifest.json"),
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
                "weights_observed": b2_struct["weights_observed"],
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

    out_path = STUDY_DIR / "wave1_scorecard.json"
    out_path.write_text(json.dumps(scorecard, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size} B)")
    print("Net Wave 1 CU spent:", cu_audit["net_wave1_cu_spent"], "/ 80.0 ceiling")
    for k, v in scorecard["bclxl_affinity_calibration"]["docking_benchmark_reports"].items():
        rm = v["ranking_metrics"]
        print(f"  docking_benchmark {k}: ROC_AUC={rm['roc_auc']:.4f} small_set_warning={rm['small_control_set_warning']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
