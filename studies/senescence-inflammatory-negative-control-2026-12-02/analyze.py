#!/usr/bin/env python3
"""Offline senescence vs non-senescent inflammatory specificity negative-control study.

AI-assisted personal hobby and learning study for regen-workbench (settlement-005).
Pure Python standard library; reads only tracked repository files (gene-set definitions
and pinned GSE164241 / GSE173078 gingival inflammation analysis tables) with zero
network requests, zero sibling code imports, and zero host-specific paths.

Scientific review remains ``not_established_by_this_tool``,
``confirmatory_claim_allowed`` remains ``false``, ``e4_claim_allowed`` remains
``false``, and ``owner_review_status`` remains ``pending``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
from typing import Any

STUDY_ID = "senescence-inflammatory-negative-control-2026-12-02"
SCHEMA = "senescence-inflammatory-negative-control/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = Path(__file__).resolve().parent / "results.json"

TRACKED_INPUTS: tuple[str, ...] = (
    "tools/data/gene-sets/senmayo-human.json",
    "tools/data/gene-sets/fridman-senescence-up.json",
    "tools/data/gene-sets/fridman-senescence-down.json",
    "tools/data/gene-sets/msigdb-c2-v2025.1.Hs-fridman-senescence.gmt",
    "studies/aging-state-2026-10-11/derived/gingival-cell-atlas-GSE164241/gingival_fixed_panel_coverage.tsv",
    "studies/checklist-mechanisms-2026-10-19/aging/derived/healthy_age_effects.tsv",
    "studies/checklist-mechanisms-2026-10-19/aging/derived/healthy_age_donor_omissions.tsv",
    "studies/checklist-mechanisms-2026-10-19/aging/derived/partial_mixture_donor_scores.tsv",
    "studies/checklist-mechanisms-2026-10-19/aging/derived/partial_mixture_gene_values.tsv",
    "studies/checklist-mechanisms-2026-10-19/aging/derived/direction_challenge.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_coverage.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/healthy_age_effects.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/healthy_age_donor_omissions.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_donor_scores.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_gene_values.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/GSE173078_sample_manifest.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_age_effects.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_donor_omissions.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_donor_scores.tsv",
    "studies/checklist-followup-2026-10-19/aging/derived/direction_transport.tsv",
)

CELL_CYCLE_ARREST_MARKERS: tuple[str, ...] = (
    "CDKN1A",
    "CDKN1C",
    "CDKN2A",
    "CDKN2B",
    "CDKN2D",
    "RBL2",
    "TP53",
)


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical_json_bytes(obj: Any) -> bytes:
    text = (
        json.dumps(
            obj,
            indent=2,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )
    return text.encode("utf-8")


def _check_safe_output_path(path: Path) -> None:
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError(f"refusing to write through symlink path: {path}")


def _round6(val: float) -> float:
    return round(float(val), 6)


def _sign(val: float) -> int:
    if val > 0:
        return 1
    if val < 0:
        return -1
    return 0


def _read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _read_gmt(path: Path) -> dict[str, list[str]]:
    sets: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            raise ValueError(f"malformed GMT line in {path}")
        sets[parts[0]] = [g.strip() for g in parts[2:] if g.strip()]
    return sets


def _group_stats(values: list[float]) -> dict[str, Any]:
    return {
        "max": _round6(max(values)),
        "mean": _round6(statistics.mean(values)),
        "median": _round6(statistics.median(values)),
        "min": _round6(min(values)),
        "n": len(values),
        "sd": _round6(statistics.stdev(values)) if len(values) > 1 else 0.0,
    }


def _jaccard(a: set[str], b: set[str]) -> float:
    union = a | b
    return _round6(len(a & b) / len(union)) if union else 0.0


def run_analysis(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Run the offline senescence vs non-senescent inflammation specificity audit."""
    input_pins: dict[str, dict[str, Any]] = {}
    for rel in TRACKED_INPUTS:
        path = repo_root / rel
        if not path.is_file():
            raise FileNotFoundError(f"missing tracked input file: {rel}")
        raw = path.read_bytes()
        input_pins[rel] = {
            "bytes": len(raw),
            "sha256": _sha256_bytes(raw),
        }

    # 1. Gene-set definitions & GMT parity
    senmayo_doc = json.loads(
        (repo_root / "tools/data/gene-sets/senmayo-human.json").read_text(encoding="utf-8")
    )
    fridman_up_doc = json.loads(
        (repo_root / "tools/data/gene-sets/fridman-senescence-up.json").read_text(encoding="utf-8")
    )
    fridman_dn_doc = json.loads(
        (repo_root / "tools/data/gene-sets/fridman-senescence-down.json").read_text(encoding="utf-8")
    )
    gmt_sets = _read_gmt(
        repo_root / "tools/data/gene-sets/msigdb-c2-v2025.1.Hs-fridman-senescence.gmt"
    )

    senmayo = set(senmayo_doc["symbols"])
    fridman_up = set(fridman_up_doc["symbols"])
    fridman_dn = set(fridman_dn_doc["symbols"])

    if len(senmayo) != len(senmayo_doc["symbols"]):
        raise ValueError("duplicate symbols in senmayo-human.json")
    if set(gmt_sets["FRIDMAN_SENESCENCE_UP"]) != fridman_up:
        raise ValueError("FRIDMAN_SENESCENCE_UP mismatch between JSON and GMT")
    if set(gmt_sets["FRIDMAN_SENESCENCE_DN"]) != fridman_dn:
        raise ValueError("FRIDMAN_SENESCENCE_DN mismatch between JSON and GMT")

    gene_sets_summary = {
        "fridman_senescence_down": {
            "citation": fridman_dn_doc["source"]["source_publication"],
            "gmt_parity_exact": True,
            "msigdb_release": fridman_dn_doc["source"]["release"],
            "n_genes": len(fridman_dn),
            "set_id": fridman_dn_doc["set_id"],
            "source_ref": "tools/data/gene-sets/fridman-senescence-down.json",
            "systematic_id": fridman_dn_doc["systematic_id"],
        },
        "fridman_senescence_up": {
            "citation": fridman_up_doc["source"]["source_publication"],
            "gmt_parity_exact": True,
            "msigdb_release": fridman_up_doc["source"]["release"],
            "n_genes": len(fridman_up),
            "set_id": fridman_up_doc["set_id"],
            "source_ref": "tools/data/gene-sets/fridman-senescence-up.json",
            "systematic_id": fridman_up_doc["systematic_id"],
        },
        "senmayo_human": {
            "citation": senmayo_doc["citation"],
            "n_genes": len(senmayo),
            "orthogonal_not_members": sorted(senmayo_doc["orthogonal_not_members"]),
            "set_id": senmayo_doc["set_id"],
            "source_ref": "tools/data/gene-sets/senmayo-human.json",
        },
    }

    pairwise_gene_set_overlaps = {
        "cell_cycle_arrest_marker_membership": {
            marker: {
                "in_fridman_down": marker in fridman_dn,
                "in_fridman_up": marker in fridman_up,
                "in_senmayo": marker in senmayo,
            }
            for marker in CELL_CYCLE_ARREST_MARKERS
        },
        "fridman_up_vs_fridman_down": {
            "jaccard": _jaccard(fridman_up, fridman_dn),
            "n_overlap": len(fridman_up & fridman_dn),
            "overlap_genes": sorted(fridman_up & fridman_dn),
        },
        "senmayo_vs_fridman_down": {
            "jaccard": _jaccard(senmayo, fridman_dn),
            "n_overlap": len(senmayo & fridman_dn),
            "overlap_genes": sorted(senmayo & fridman_dn),
        },
        "senmayo_vs_fridman_up": {
            "jaccard": _jaccard(senmayo, fridman_up),
            "n_overlap": len(senmayo & fridman_up),
            "overlap_genes": sorted(senmayo & fridman_up),
            "pct_of_fridman_up": _round6(100.0 * len(senmayo & fridman_up) / len(fridman_up)),
            "pct_of_senmayo": _round6(100.0 * len(senmayo & fridman_up) / len(senmayo)),
        },
    }

    # 2. Overlap across all 6 fixed gingival panels & focus on 9-gene inflammation panel
    panel_rows = _read_tsv(
        repo_root
        / "studies/aging-state-2026-10-11/derived/gingival-cell-atlas-GSE164241/gingival_fixed_panel_coverage.tsv"
    )
    all_panel_genes: set[str] = set()
    panel_overlaps: dict[str, Any] = {}
    infl_genes_9: list[str] = []

    for row in panel_rows:
        panel = row["panel"]
        genes = [g.strip() for g in row["included_gene_symbols"].split(";") if g.strip()]
        gset = set(genes)
        all_panel_genes.update(gset)
        if panel == "inflammation":
            infl_genes_9 = sorted(gset)
        sm_ov = sorted(gset & senmayo)
        fu_ov = sorted(gset & fridman_up)
        fd_ov = sorted(gset & fridman_dn)
        panel_overlaps[panel] = {
            "fridman_down_overlap": {
                "fraction": _round6(len(fd_ov) / len(gset)),
                "genes": fd_ov,
                "n": len(fd_ov),
            },
            "fridman_up_overlap": {
                "fraction": _round6(len(fu_ov) / len(gset)),
                "genes": fu_ov,
                "n": len(fu_ov),
            },
            "genes": sorted(gset),
            "n_genes": len(gset),
            "non_senmayo_genes": sorted(gset - senmayo),
            "senmayo_overlap": {
                "fraction": _round6(len(sm_ov) / len(gset)),
                "genes": sm_ov,
                "n": len(sm_ov),
            },
        }

    cov17_rows = _read_tsv(
        repo_root / "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_coverage.tsv"
    )
    infl17_row = next(r for r in cov17_rows if r["panel"] == "inflammation")
    infl_genes_8_exact = sorted(
        g.strip() for g in infl17_row["included_genes"].split(";") if g.strip()
    )
    infl_missing_17 = sorted(
        g.strip() for g in infl17_row["missing_genes"].split(";") if g.strip()
    )

    infl_set_9 = set(infl_genes_9)
    infl_set_8 = set(infl_genes_8_exact)
    inflammation_panel_focus = {
        "all_40_unique_gingival_panel_genes": {
            "n_unique_genes": len(all_panel_genes),
            "fridman_down_overlap_genes": sorted(all_panel_genes & fridman_dn),
            "fridman_down_overlap_n": len(all_panel_genes & fridman_dn),
            "fridman_up_overlap_genes": sorted(all_panel_genes & fridman_up),
            "fridman_up_overlap_n": len(all_panel_genes & fridman_up),
            "senmayo_overlap_fraction": _round6(len(all_panel_genes & senmayo) / len(all_panel_genes)),
            "senmayo_overlap_genes": sorted(all_panel_genes & senmayo),
            "senmayo_overlap_n": len(all_panel_genes & senmayo),
        },
        "gse164241_and_gse173078_posthoc_9_gene_panel": {
            "fridman_down_overlap_genes": sorted(infl_set_9 & fridman_dn),
            "fridman_down_overlap_n": len(infl_set_9 & fridman_dn),
            "fridman_up_overlap_genes": sorted(infl_set_9 & fridman_up),
            "fridman_up_overlap_n": len(infl_set_9 & fridman_up),
            "genes": infl_genes_9,
            "n_genes": len(infl_genes_9),
            "non_senmayo_genes": sorted(infl_set_9 - senmayo),
            "senmayo_overlap_fraction": _round6(len(infl_set_9 & senmayo) / len(infl_set_9)),
            "senmayo_overlap_genes": sorted(infl_set_9 & senmayo),
            "senmayo_overlap_n": len(infl_set_9 & senmayo),
            "senmayo_overlap_pct": _round6(100.0 * len(infl_set_9 & senmayo) / len(infl_set_9)),
        },
        "gse173078_exact_symbol_8_gene_panel": {
            "fridman_down_overlap_n": len(infl_set_8 & fridman_dn),
            "fridman_up_overlap_n": len(infl_set_8 & fridman_up),
            "genes": infl_genes_8_exact,
            "missing_exact_symbols": infl_missing_17,
            "n_genes": len(infl_genes_8_exact),
            "non_senmayo_genes": sorted(infl_set_8 - senmayo),
            "restored_previous_symbol_hgnc_6025": "IL8",
            "senmayo_overlap_fraction": _round6(len(infl_set_8 & senmayo) / len(infl_set_8)),
            "senmayo_overlap_genes": sorted(infl_set_8 & senmayo),
            "senmayo_overlap_n": len(infl_set_8 & senmayo),
            "senmayo_overlap_pct": _round6(100.0 * len(infl_set_8 & senmayo) / len(infl_set_8)),
        },
    }

    # 3. Donor-omission sign-flip fragility: GSE164241 vs GSE173078
    eff16_rows = [
        r
        for r in _read_tsv(
            repo_root / "studies/checklist-mechanisms-2026-10-19/aging/derived/healthy_age_effects.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    om16_rows = [
        r
        for r in _read_tsv(
            repo_root
            / "studies/checklist-mechanisms-2026-10-19/aging/derived/healthy_age_donor_omissions.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    om16_by_key: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in om16_rows:
        om16_by_key.setdefault((row["score_type"], row["model"]), []).append(row)

    gse164241_models: list[dict[str, Any]] = []
    gse164241_total_omission_fits = 0
    gse164241_total_sign_flips = 0
    gse164241_suites_with_sign_flip = 0
    gse164241_suites_tested = 0

    for row in sorted(eff16_rows, key=lambda r: (r["score_type"], r["model"])):
        key = (row["score_type"], row["model"])
        full_slope = float(row["slope_per_decade"])
        om_list = om16_by_key.get(key, [])
        entry: dict[str, Any] = {
            "max_leverage": _round6(float(row["max_leverage"])),
            "model": row["model"],
            "n_donors": int(row["n_donors"]),
            "n_female": int(row["n_female"]),
            "n_male": int(row["n_male"]),
            "residual_df": int(row["residual_df"]),
            "score_type": row["score_type"],
            "slope_per_decade": _round6(full_slope),
            "status": row["status"],
        }
        if om_list:
            gse164241_suites_tested += 1
            slopes = [float(o["slope_per_decade"]) for o in om_list]
            flips = [
                {
                    "omitted_donor": o["omitted_donor"],
                    "slope_per_decade": _round6(float(o["slope_per_decade"])),
                }
                for o in sorted(om_list, key=lambda o: o["omitted_donor"])
                if _sign(float(o["slope_per_decade"])) != _sign(full_slope)
            ]
            gse164241_total_omission_fits += len(om_list)
            gse164241_total_sign_flips += len(flips)
            if flips:
                gse164241_suites_with_sign_flip += 1
            entry["omission_check"] = {
                "flipped_donors": flips,
                "n_fits": len(om_list),
                "n_sign_flips": len(flips),
                "omission_max": _round6(max(slopes)),
                "omission_min": _round6(min(slopes)),
            }
        else:
            entry["omission_check"] = None
        gse164241_models.append(entry)

    eff17_rows = [
        r
        for r in _read_tsv(
            repo_root / "studies/checklist-followup-2026-10-19/aging/derived/healthy_age_effects.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    om17_rows = [
        r
        for r in _read_tsv(
            repo_root
            / "studies/checklist-followup-2026-10-19/aging/derived/healthy_age_donor_omissions.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    om17_by_model: dict[str, list[dict[str, str]]] = {}
    for row in om17_rows:
        om17_by_model.setdefault(row["model"], []).append(row)

    gse173078_exact_models: list[dict[str, Any]] = []
    for row in sorted(eff17_rows, key=lambda r: r["model"]):
        full_slope = float(row["slope_per_decade"])
        om_list = om17_by_model.get(row["model"], [])
        entry = {
            "max_leverage": _round6(float(row["max_leverage"])),
            "model": row["model"],
            "n_donors": int(row["n_donors"]),
            "n_female": int(row["n_female"]),
            "n_genes": 8,
            "n_male": int(row["n_male"]),
            "residual_df": int(row["residual_df"]),
            "slope_per_decade": _round6(full_slope),
            "status": row["status"],
        }
        if om_list:
            slopes = [float(o["slope_per_decade"]) for o in om_list]
            flips = [
                {
                    "omitted_donor": o["omitted_donor"],
                    "slope_per_decade": _round6(float(o["slope_per_decade"])),
                }
                for o in sorted(om_list, key=lambda o: o["omitted_donor"])
                if _sign(float(o["slope_per_decade"])) != _sign(full_slope)
            ]
            entry["omission_check"] = {
                "flipped_donors": flips,
                "n_fits": len(om_list),
                "n_sign_flips": len(flips),
                "omission_max": _round6(max(slopes)),
                "omission_min": _round6(min(slopes)),
            }
        else:
            entry["omission_check"] = None
        gse173078_exact_models.append(entry)

    eff17_ann_rows = _read_tsv(
        repo_root
        / "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_age_effects.tsv"
    )
    om17_ann_rows = _read_tsv(
        repo_root
        / "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_donor_omissions.tsv"
    )
    om17_ann_by_model: dict[str, list[dict[str, str]]] = {}
    for row in om17_ann_rows:
        om17_ann_by_model.setdefault(row["model"], []).append(row)

    gse173078_posthoc_models: list[dict[str, Any]] = []
    for row in sorted(eff17_ann_rows, key=lambda r: r["model"]):
        full_slope = float(row["slope_per_decade"])
        om_list = om17_ann_by_model.get(row["model"], [])
        entry = {
            "analysis_status": row["analysis_status"],
            "max_leverage": _round6(float(row["max_leverage"])),
            "model": row["model"],
            "n_donors": int(row["n_donors"]),
            "n_female": int(row["n_female"]),
            "n_genes": int(row["n_genes"]),
            "n_male": int(row["n_male"]),
            "residual_df": int(row["residual_df"]),
            "slope_per_decade": _round6(full_slope),
            "status": row["status"],
        }
        if om_list:
            slopes = [float(o["slope_per_decade"]) for o in om_list]
            flips = [
                {
                    "omitted_donor": o["omitted_donor"],
                    "slope_per_decade": _round6(float(o["slope_per_decade"])),
                }
                for o in sorted(om_list, key=lambda o: o["omitted_donor"])
                if _sign(float(o["slope_per_decade"])) != _sign(full_slope)
            ]
            entry["omission_check"] = {
                "flipped_donors": flips,
                "n_fits": len(om_list),
                "n_sign_flips": len(flips),
                "omission_max": _round6(max(slopes)),
                "omission_min": _round6(min(slopes)),
            }
        else:
            entry["omission_check"] = None
        gse173078_posthoc_models.append(entry)

    dir_chal = next(
        r
        for r in _read_tsv(
            repo_root / "studies/checklist-mechanisms-2026-10-19/aging/derived/direction_challenge.tsv"
        )
        if r["panel"] == "inflammation"
    )
    dir_trans = next(
        r
        for r in _read_tsv(
            repo_root / "studies/checklist-followup-2026-10-19/aging/derived/direction_transport.tsv"
        )
        if r["panel"] == "inflammation"
    )

    donor_omission_fragility = {
        "cross_cohort_sign_discordance": {
            "gse164241_common_rna_mixture_all_healthy_age": _round6(
                float(dir_chal["common_RNA_weight_partial_mixture_slope_per_decade"])
            ),
            "gse164241_fibroblasts_all_healthy_age": _round6(
                float(dir_chal["lineage_reference_same_donors_slope_per_decade"])
            ),
            "gse164241_observed_mixture_all_healthy_age": _round6(
                float(dir_chal["observed_partial_RNA_mixture_slope_per_decade"])
            ),
            "gse173078_bulk_female_age_batch_8gene": _round6(
                float(dir_trans["new_bulk_primary_slope_per_decade"])
            ),
            "gse173078_bulk_female_age_batch_9gene_posthoc": next(
                m["slope_per_decade"]
                for m in gse173078_posthoc_models
                if m["model"] == "female_age_batch"
            ),
            "gse83382_historical_bulk_old_minus_young": _round6(
                float(dir_chal["GSE83382_bulk_old_minus_young"])
            ),
            "pooling_allowed": False,
            "sign_agrees_gse173078_vs_gse164241_cell": dir_trans["sign_agrees_previous_cell"]
            == "True",
            "sign_agrees_gse173078_vs_gse83382_bulk": dir_trans["sign_agrees_previous_bulk"]
            == "True",
        },
        "gse164241": {
            "models": gse164241_models,
            "n_healthy_donors": 13,
            "n_periodontitis_donors_excluded_from_age_fit": 5,
            "omission_suites_tested": gse164241_suites_tested,
            "omission_suites_with_sign_flip": gse164241_suites_with_sign_flip,
            "total_omission_fits": gse164241_total_omission_fits,
            "total_omission_sign_flips": gse164241_total_sign_flips,
        },
        "gse173078": {
            "exact_symbol_8_gene_models": gse173078_exact_models,
            "n_gingivitis_donors_excluded_from_age_fit": 12,
            "n_healthy_donors": 12,
            "n_periodontitis_donors_excluded_from_age_fit": 12,
            "posthoc_9_gene_il8_restored_models": gse173078_posthoc_models,
        },
    }

    # 4. Non-senescent inflammatory confound (periodontitis / gingivitis vs healthy)
    ds16_rows = [
        r
        for r in _read_tsv(
            repo_root
            / "studies/checklist-mechanisms-2026-10-19/aging/derived/partial_mixture_donor_scores.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    gse164241_panel_contrast: dict[str, Any] = {}
    for score_type in sorted({r["score_type"] for r in ds16_rows}):
        healthy_vals = [
            float(r["score"])
            for r in ds16_rows
            if r["score_type"] == score_type and r["condition"] == "healthy"
        ]
        perio_vals = [
            float(r["score"])
            for r in ds16_rows
            if r["score_type"] == score_type and r["condition"] == "periodontitis"
        ]
        h_stats = _group_stats(healthy_vals)
        p_stats = _group_stats(perio_vals)
        delta = _round6(p_stats["mean"] - h_stats["mean"])
        gse164241_panel_contrast[score_type] = {
            "donor_ranges_disjoint": p_stats["min"] > h_stats["max"],
            "healthy": h_stats,
            "periodontitis": p_stats,
            "periodontitis_minus_healthy_mean": delta,
        }

    gv16_rows = _read_tsv(
        repo_root
        / "studies/checklist-mechanisms-2026-10-19/aging/derived/partial_mixture_gene_values.tsv"
    )
    gv16_by_gc: dict[tuple[str, str], dict[str, list[float]]] = {}
    for r in gv16_rows:
        gene = r["gene"]
        if gene not in infl_set_9:
            continue
        bucket = gv16_by_gc.setdefault(
            (gene, r["condition"]), {"observed": [], "common": []}
        )
        bucket["observed"].append(math.log1p(float(r["observed_partial_CPM"])))
        bucket["common"].append(math.log1p(float(r["common_RNA_weight_partial_CPM"])))

    gse164241_per_gene: dict[str, Any] = {}
    sm7_obs_deltas: list[float] = []
    sm7_com_deltas: list[float] = []
    non_sm2_obs_deltas: list[float] = []
    non_sm2_com_deltas: list[float] = []

    for gene in infl_genes_9:
        in_sm = gene in senmayo
        h_obs = statistics.mean(gv16_by_gc[(gene, "healthy")]["observed"])
        p_obs = statistics.mean(gv16_by_gc[(gene, "periodontitis")]["observed"])
        h_com = statistics.mean(gv16_by_gc[(gene, "healthy")]["common"])
        p_com = statistics.mean(gv16_by_gc[(gene, "periodontitis")]["common"])
        d_obs = p_obs - h_obs
        d_com = p_com - h_com
        if in_sm:
            sm7_obs_deltas.append(d_obs)
            sm7_com_deltas.append(d_com)
        else:
            non_sm2_obs_deltas.append(d_obs)
            non_sm2_com_deltas.append(d_com)
        gse164241_per_gene[gene] = {
            "common_rna_healthy_mean_log1p_cpm": _round6(h_com),
            "common_rna_periodontitis_mean_log1p_cpm": _round6(p_com),
            "common_rna_periodontitis_minus_healthy": _round6(d_com),
            "in_fridman_down": gene in fridman_dn,
            "in_fridman_up": gene in fridman_up,
            "in_senmayo": in_sm,
            "observed_healthy_mean_log1p_cpm": _round6(h_obs),
            "observed_periodontitis_mean_log1p_cpm": _round6(p_obs),
            "observed_periodontitis_minus_healthy": _round6(d_obs),
        }

    # GSE173078 healthy vs gingivitis vs periodontitis
    manifest17 = {
        r["donor_code"]: r
        for r in _read_tsv(
            repo_root
            / "studies/checklist-followup-2026-10-19/aging/derived/GSE173078_sample_manifest.tsv"
        )
    }
    ds17_rows = [
        r
        for r in _read_tsv(
            repo_root
            / "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_donor_scores.tsv"
        )
        if r["panel"] == "inflammation"
    ]
    ds17_ann_rows = _read_tsv(
        repo_root
        / "studies/checklist-followup-2026-10-19/aging/derived/annotation_sensitivity_donor_scores.tsv"
    )

    def _summarize_17_scores(rows: list[dict[str, str]]) -> dict[str, Any]:
        by_ph: dict[str, list[float]] = {}
        for r in rows:
            by_ph.setdefault(r["phenotype"], []).append(float(r["score_mean_log1p_cpm"]))
        h = _group_stats(by_ph["Healthy"])
        g = _group_stats(by_ph["Gingivitis"])
        p = _group_stats(by_ph["Periodontitis"])
        return {
            "gingivitis": g,
            "gingivitis_minus_healthy_mean": _round6(g["mean"] - h["mean"]),
            "healthy": h,
            "periodontitis": p,
            "periodontitis_minus_healthy_mean": _round6(p["mean"] - h["mean"]),
        }

    gv17_rows = _read_tsv(
        repo_root
        / "studies/checklist-followup-2026-10-19/aging/derived/fixed_panel_gene_values.tsv"
    )
    gv17_by_gp: dict[tuple[str, str], list[float]] = {}
    for r in gv17_rows:
        if r["gene"] in infl_set_8:
            ph = manifest17[r["donor_code"]]["phenotype"]
            gv17_by_gp.setdefault((r["gene"], ph), []).append(float(r["log1p_cpm"]))

    gse173078_per_gene_exact: dict[str, Any] = {}
    sm6_perio_deltas_17: list[float] = []
    sm6_ging_deltas_17: list[float] = []
    for gene in infl_genes_8_exact:
        h = statistics.mean(gv17_by_gp[(gene, "Healthy")])
        g = statistics.mean(gv17_by_gp[(gene, "Gingivitis")])
        p = statistics.mean(gv17_by_gp[(gene, "Periodontitis")])
        in_sm = gene in senmayo
        if in_sm:
            sm6_ging_deltas_17.append(g - h)
            sm6_perio_deltas_17.append(p - h)
        gse173078_per_gene_exact[gene] = {
            "gingivitis_mean_log1p_cpm": _round6(g),
            "gingivitis_minus_healthy": _round6(g - h),
            "healthy_mean_log1p_cpm": _round6(h),
            "in_fridman_down": gene in fridman_dn,
            "in_fridman_up": gene in fridman_up,
            "in_senmayo": in_sm,
            "periodontitis_mean_log1p_cpm": _round6(p),
            "periodontitis_minus_healthy": _round6(p - h),
        }

    obs_healthy_age_slope = next(
        m["slope_per_decade"]
        for m in gse164241_models
        if m["score_type"] == "observed_partial_RNA_mixture" and m["model"] == "all_healthy_age"
    )
    obs_perio_delta = gse164241_panel_contrast["observed_partial_RNA_mixture"][
        "periodontitis_minus_healthy_mean"
    ]

    non_senescent_inflammatory_confound = {
        "gse164241_periodontitis_vs_healthy": {
            "non_senmayo_2gene_subset_mean_delta_common_rna": _round6(
                statistics.mean(non_sm2_com_deltas)
            ),
            "non_senmayo_2gene_subset_mean_delta_observed": _round6(
                statistics.mean(non_sm2_obs_deltas)
            ),
            "panel_level_by_score_type": gse164241_panel_contrast,
            "per_gene_log1p_cpm": gse164241_per_gene,
            "periodontitis_delta_vs_one_decade_healthy_age_slope_ratio_observed": _round6(
                obs_perio_delta / obs_healthy_age_slope
            ),
            "senmayo_7gene_subset_mean_delta_common_rna": _round6(
                statistics.mean(sm7_com_deltas)
            ),
            "senmayo_7gene_subset_mean_delta_observed": _round6(
                statistics.mean(sm7_obs_deltas)
            ),
            "senmayo_7gene_subset_n_positive_observed": sum(1 for d in sm7_obs_deltas if d > 0),
        },
        "gse173078_gingivitis_and_periodontitis_vs_healthy": {
            "exact_8_gene_panel": _summarize_17_scores(ds17_rows),
            "per_gene_exact_8_log1p_cpm": gse173078_per_gene_exact,
            "posthoc_9_gene_il8_restored_panel": _summarize_17_scores(ds17_ann_rows),
            "senmayo_6gene_exact_subset_mean_delta_gingivitis": _round6(
                statistics.mean(sm6_ging_deltas_17)
            ),
            "senmayo_6gene_exact_subset_mean_delta_periodontitis": _round6(
                statistics.mean(sm6_perio_deltas_17)
            ),
            "senmayo_6gene_exact_subset_n_positive_periodontitis": sum(
                1 for d in sm6_perio_deltas_17 if d > 0
            ),
        },
    }

    negative_control_boundary = {
        "confirmatory_claim_allowed": False,
        "continuity_note": (
            "Preserves the methodological inflammatory-specificity guard previously held "
            "by retired settlement-004 repository senescence-module-score (recorded "
            "read-only in scenario.retired_repos), referencing regen-workbench's local "
            "GSE160356 binding (studies/senescence-endothelial-challenge/) and tracked "
            "gene sets/gingival cohorts without adding a methods package to regen-workbench."
        ),
        "e4_claim_allowed": False,
        "evidence_depth": "E1_in_vitro_or_correlative",
        "evidence_level": "literature_evidence_only",
        "hallmarks": ["cellular_senescence", "chronic_inflammation"],
        "mandatory_specificity_controls": [
            "Pair SASP/cytokine-heavy module scores (such as SenMayo) with orthogonal cell-cycle arrest markers excluded from SenMayo (CDKN1A/p21, CDKN2A/p16, LMNB1 loss, absence of Ki-67/MKI67 or EdU/BrdU proliferation).",
            "Include matched non-senescent inflammatory negative-control tissues or perturbations (e.g., acute/chronic bacterial periodontitis or gingivitis, LPS/cytokine-stimulated proliferating cells) to bound false-positive SASP score inflation.",
            "Report single-donor omission sign flips and covariate/composition sensitivity before interpreting any chronological-age slope in small donor cohorts.",
            "Keep cross-cohort scales separate: do not pool single-cell partial captured-cell mixtures (GSE164241) with bulk RNA-seq (GSE173078) or infer organismal aging/rejuvenation from transcript scores alone.",
        ],
        "owner_review_status": "pending",
        "scientific_review": "not_established_by_this_tool",
        "summary_verdict": (
            "7 of 9 (77.78%) genes in the tracked gingival inflammation panel (CCL2, CXCL8, "
            "ICAM1, IL1A, IL1B, IL6, TNF) and 6 of 8 (75.00%) matrix-degradation genes belong "
            "to SenMayo (125 genes; Saul et al. 2022), whereas 0 of 9 inflammation genes "
            "belong to FRIDMAN_SENESCENCE_UP (77 genes) or FRIDMAN_SENESCENCE_DN (13 genes), "
            "and canonical arrest markers CDKN1A/CDKN2A are explicitly absent from SenMayo. "
            "In both GSE164241 and GSE173078, non-senescent gingival inflammation "
            "(periodontitis/gingivitis) shifts this SenMayo-overlapping cytokine subset strongly "
            "upward while healthy chronological-age slopes flip sign under single-donor omission "
            "in GSE164241 (13/78 omission fits across 6/6 tested suites) and turn uniformly "
            "negative in GSE173078. Elevated SenMayo/SASP-dominated expression therefore cannot "
            "serve as a standalone readout of cellular senescence without orthogonal arrest "
            "and inflammatory negative controls."
        ),
    }

    return {
        "confirmatory_claim_allowed": False,
        "created_date": "2026-12-02",
        "disclaimer": (
            "AI-assisted personal hobby and learning offline methodological specificity study "
            "for regen-workbench (settlement-005). Derived solely from tracked repository "
            "gene-set files and pinned GSE164241/GSE173078 derived tables; zero external "
            "downloads, zero new methods packages, scientific_review="
            "not_established_by_this_tool, confirmatory_claim_allowed=false, "
            "e4_claim_allowed=false, owner_review_status=pending. No clinical, diagnostic, "
            "therapeutic, or anti-aging claim is made."
        ),
        "donor_omission_fragility": donor_omission_fragility,
        "e4_claim_allowed": False,
        "gene_sets": gene_sets_summary,
        "gingival_panel_overlaps": panel_overlaps,
        "inflammation_panel_focus": inflammation_panel_focus,
        "input_pins": input_pins,
        "negative_control_boundary": negative_control_boundary,
        "non_senescent_inflammatory_confound": non_senescent_inflammatory_confound,
        "owner_review_status": "pending",
        "pairwise_gene_set_overlaps": pairwise_gene_set_overlaps,
        "schema": SCHEMA,
        "scientific_review": "not_established_by_this_tool",
        "study_id": STUDY_ID,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute or verify the offline senescence vs inflammatory negative-control audit."
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT),
        help="Repository root containing tools/data/gene-sets/ and studies/.",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help="Output path for canonical results.json (use '-' for stdout).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify byte-exact reproducibility against the committed results.json.",
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root)
    result = run_analysis(repo_root=repo_root)
    payload = _canonical_json_bytes(result)

    if args.check:
        out_path = Path(args.out)
        if not out_path.is_file():
            print(f"ERROR: missing committed file to check: {out_path}", file=sys.stderr)
            return 2
        committed = out_path.read_bytes()
        if committed != payload:
            print(
                f"DRIFT: {out_path} differs from recomputed bytes "
                f"(committed={_sha256_bytes(committed)}, rebuilt={_sha256_bytes(payload)})",
                file=sys.stderr,
            )
            return 2
        print(
            f"OK: {out_path} ({len(committed)} bytes, sha256={_sha256_bytes(committed)}, "
            f"inputs={len(result['input_pins'])})"
        )
        return 0

    if args.out == "-":
        sys.stdout.write(payload.decode("utf-8"))
        return 0

    out_path = Path(args.out)
    _check_safe_output_path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    print(f"Wrote {out_path} ({len(payload)} bytes, sha256={_sha256_bytes(payload)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
