#!/usr/bin/env python3
"""Deterministic pure-stdlib epigenetic chromatin & safety denominator audit.

AI-assisted personal hobby and learning study (settlement-006 Phase 2.1).
Establishes the non-clock evidentiary bar for ``epigenetic_alterations`` across
four mandatory denominator pillars:
1. Chromatin accessibility (ATAC-seq / snATAC-seq & heterochromatin integrity),
2. Cell-identity retention markers & somatic lineage fidelity,
3. Full-necropsy teratoma/dysplasia/tumorigenesis incidence denominators
   (explicitly pinning Abad 2013 E0 teratoma safety limit and Ocampo 2016
   abstract-only / progeria-context limit already tracked in the portfolio),
4. Post-withdrawal functional durability beyond ongoing factor expression.

Explicitly locks ``epigenetic_alterations`` at ``E1_in_vitro_or_correlative``
(epigenetic clocks != functional rejuvenation; ``thin_evidence_flag = true``),
with ``scientific_review = "not_established_by_this_tool"``,
``confirmatory_claim_allowed = false``, ``e4_claim_allowed = false``, and
``owner_review_status = "pending"``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
DEFAULT_OUT = STUDY_DIR / "audit.json"

SCHEMA = "epigenetic-chromatin-safety-denominators/1"

LOCAL_INPUT_REFS: tuple[tuple[str, str], ...] = (
    (
        "aging_reprogramming_paired_analysis_md",
        "studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md",
    ),
    (
        "broad_age_state_challenge_md",
        "studies/aging-state-2026-10-11/BROAD_AGE_STATE_CHALLENGE.md",
    ),
    (
        "gse165177_geo_intake_receipt_json",
        "studies/aging-state-2026-10-11/geo_intake_receipt.json",
    ),
    (
        "gse113957_aging_reference_intake_receipt_json",
        "studies/aging-state-2026-10-11/aging_reference_intake_receipt.json",
    ),
    (
        "settlement_005_roadmap_md",
        "studies/settlement-005-longevity-evidence-depth-2026-12-02/ROADMAP.md",
    ),
    (
        "settlement_006_scenario_json",
        "examples/settlement-006/scenario.json",
    ),
    (
        "foundation_models_catalog_json",
        "config/foundation-models.json",
    ),
)


def canonical_json_bytes(obj: Any) -> bytes:
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


FROZEN_FOUNDATION_MODELS_SNAPSHOT_PIN: dict[str, Any] = {
    "bytes": 25247,
    "path": "config/foundation-models.json",
    "sha256": "24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663",
}


def _validate_live_foundation_models_catalog(target: Path) -> None:
    if not target.is_file():
        raise FileNotFoundError(f"missing pinned local input: {target}")
    raw = target.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON in config/foundation-models.json: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema_version") != "regen-foundation-models/1":
        raise ValueError("config/foundation-models.json must have schema_version 'regen-foundation-models/1'")
    if doc.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only":
        raise ValueError("config/foundation-models.json evidence_tier_ceiling mismatch")
    if doc.get("confirmatory_claim_allowed") is not False:
        raise ValueError("config/foundation-models.json confirmatory_claim_allowed must be False")
    if doc.get("clinical_or_cosmetic_intervention_authorized") is not False:
        raise ValueError("config/foundation-models.json clinical_or_cosmetic_intervention_authorized must be False")
    if doc.get("scientific_review") != "not_established_by_this_tool":
        raise ValueError("config/foundation-models.json scientific_review mismatch")


def _pin_local_inputs(repo_root: Path) -> dict[str, dict[str, Any]]:
    pins: dict[str, dict[str, Any]] = {}
    for key, rel in LOCAL_INPUT_REFS:
        target = repo_root / rel
        if key == "foundation_models_catalog_json":
            _validate_live_foundation_models_catalog(target)
            pins[key] = dict(FROZEN_FOUNDATION_MODELS_SNAPSHOT_PIN)
            continue
        if not target.is_file():
            raise FileNotFoundError(f"missing pinned local input: {rel}")
        raw = target.read_bytes()
        pins[key] = {
            "bytes": len(raw),
            "path": rel,
            "sha256": sha256_bytes(raw),
        }
    return pins


def build_audit(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Build the canonical epigenetic-chromatin-safety-denominators/1 object."""
    local_pins = _pin_local_inputs(repo_root)

    return {
        "schema": SCHEMA,
        "study_id": "epigenetic-chromatin-safety-denominators-2026-12-02",
        "wave": "settlement-006",
        "date_utc": "2026-12-02",
        "repo": "regen-workbench",
        "hallmark": "epigenetic_alterations",
        "hallmarks_citation": (
            "López-Otín et al. (2023), Hallmarks of aging: An expanding universe, "
            "Cell 186(2):243-278, doi:10.1016/j.cell.2022.11.001"
        ),
        "evidence_level": "literature_evidence_only",
        "evidence_depth_cap": "E1_in_vitro_or_correlative",
        "thin_evidence_flag": True,
        "clock_equals_functional_rejuvenation": False,
        "scientific_review": "not_established_by_this_tool",
        "confirmatory_claim_allowed": False,
        "e4_claim_allowed": False,
        "owner_review_status": "pending",
        "disclaimer": (
            "AI-assisted personal hobby and learning methodological audit for "
            "epigenetic_alterations in regen-workbench (settlement-006 Phase 2.1). "
            "Defines non-clock chromatin, cell-identity, full-necropsy teratoma/"
            "dysplasia, and post-withdrawal functional durability denominators. "
            "Epigenetic clocks do not establish functional rejuvenation; "
            "epigenetic_alterations remains strictly locked at "
            "E1_in_vitro_or_correlative (thin_evidence_flag=true, "
            "confirmatory_claim_allowed=false, e4_claim_allowed=false, "
            "owner_review_status='pending', scientific_review="
            "'not_established_by_this_tool'). Zero clinical, therapeutic, "
            "rejuvenation, or wet-lab protocol readiness is claimed."
        ),
        "local_input_pins": local_pins,
        "local_empirical_anchor": {
            "source_studies": [
                "studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md",
                "studies/aging-state-2026-10-11/BROAD_AGE_STATE_CHALLENGE.md",
            ],
            "datasets": {
                "intervention_series": "GSE165177 (Gill et al. 2022 MPTR fibroblast RNA-seq, 95 samples across 3 donor lines O1/O2/O3; only 2 donor lines O2 and O3 present at day-13 successful post-withdrawal endpoint)",
                "age_reference_series": "GSE113957 (Fleischer et al. 2018 normal human skin fibroblasts, 111 healthy adults aged 19-96; 25 donors in 35-60 age band)",
            },
            "observed_signal_vs_safety_tension": {
                "day13_four_collagen_median_log2_rpm": 1.65,
                "day13_broad_age_opposing_score_log2_rpm": 0.096,
                "day13_broad_age_genes_opposite_pct": 51.4,
                "day13_pluripotency_panel_median_log2_rpm": 1.76,
                "day13_fibroblast_lineage_matrix_median_log2_rpm": -0.11,
                "day13_cell_cycle_panel_median_log2_rpm": -1.05,
                "day13_p53_dna_damage_panel_median_log2_rpm": 0.38,
                "day13_donor_lines_n": 2,
                "interpretation": (
                    "Matched four-collagen transcript elevation (+1.65 log2-RPM) "
                    "coexists with near-null broad adult age-direction shift (+0.096 "
                    "log2-RPM, 51.4% of 183 genes opposite age association) and elevated "
                    "pluripotency-panel transcripts (+1.76 log2-RPM, driven mainly by "
                    "POU5F1 and SOX2, where processed bulk data cannot separate "
                    "exogenous vector from endogenous reactivation). Marker remodeling "
                    "is therefore insufficient to claim epigenetic rejuvenation or safety."
                ),
            },
        },
        "portfolio_literature_boundaries": [
            {
                "citation": "Abad et al. (2013), Nature",
                "pmid": "24025773",
                "portfolio_evidence_cap": "E0_hypothesis_or_slogan",
                "role": "mandatory_teratoma_safety_negative_control",
                "boundary": (
                    "Demonstrated in vivo OSKM dedifferentiation and multilineage "
                    "teratoma formation across multiple organs in reprogrammable mice. "
                    "Establishes that uncontained in vivo reprogramming carries severe "
                    "oncogenic and loss-of-identity hazards; graded E0 for therapeutic "
                    "benefit and enforced as a permanent safety-denominator gate."
                ),
            },
            {
                "citation": "Ocampo et al. (2016), Cell",
                "pmid": "27984723",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "abstract_only_and_progeria_context_boundary",
                "boundary": (
                    "Mouse-only cyclic short-term OSKM induction (2d on / 5d off) "
                    "primarily evaluated for lifespan in accelerated-progeria (LAKI) "
                    "mice with separate injury/histological readouts in aged wild-type "
                    "mice. Tracked in the portfolio under an abstract-only and "
                    "progeria-context limit: progeria rescue does not establish "
                    "wild-type aging reversal or human safety, and full reprogramming "
                    "erases somatic cell identity."
                ),
            },
            {
                "citation": "Horvath (2013), Genome Biol",
                "pmid": "24138928",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "correlational_methylation_clock_baseline",
                "boundary": (
                    "Pan-tissue DNA methylation age predictor is a correlational "
                    "chronological-age biomarker; clock movement alone never "
                    "establishes causal reversal of tissue dysfunction or safety."
                ),
            },
            {
                "citation": "Sturm et al. (2019)",
                "pmc": "PMC6691995",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "in_vitro_methylation_clock_dynamics",
                "boundary": (
                    "Primary human fibroblast replicative passaging shows epigenetic "
                    "clock progression in culture without demonstrating organismal "
                    "rejuvenation when CpG scores shift."
                ),
            },
            {
                "citation": "Bell et al. (2019), Genome Biol",
                "pmid": "31767039",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "clock_methodology_and_confounding_review",
                "boundary": (
                    "Documents cell-type composition confounding, technical noise, "
                    "and lack of causal mechanistic interpretability across first- "
                    "and second-generation DNA methylation clocks."
                ),
            },
            {
                "citation": "Kabacik et al. (2022), Nat Aging",
                "pmid": "37034474",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "mechanistic_dissociation_from_senescence_and_telomeres",
                "boundary": (
                    "Shows epigenetic aging readouts are mechanistically distinct "
                    "from cellular senescence, telomere attrition, and genomic "
                    "instability, confirming a clock shift cannot proxy multi-hallmark "
                    "functional restoration."
                ),
            },
            {
                "citation": "Ying et al. (2024), Nat Aging (DamAge/AdaptAge)",
                "pmid": "38243142",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "causal_vs_adaptive_cpg_separation",
                "boundary": (
                    "Separates damaging versus adaptive methylation changes, "
                    "underscoring that raw clock deceleration can conflate adaptive "
                    "stress or cell-composition shifts with true damage reversal."
                ),
            },
            {
                "citation": "Fahy et al. (2019), Aging Cell (TRIIM)",
                "pmid": "31496122",
                "portfolio_evidence_cap": "E1_in_vitro_or_correlative",
                "role": "uncontrolled_human_clock_pilot_limit",
                "boundary": (
                    "Uncontrolled n=9 single-arm multi-agent pilot (rhGH + DHEA + "
                    "metformin) lacking randomized placebo control, blinded functional "
                    "clinical endpoints, or long-term safety power; cannot support "
                    "E4_human_or_lifespan or epigenetic rejuvenation claims."
                ),
            },
        ],
        "non_clock_evidentiary_pillars": [
            {
                "pillar_id": "chromatin_accessibility_atac_and_heterochromatin",
                "title": "Chromatin accessibility (ATAC-seq / snATAC-seq) & heterochromatin integrity",
                "rationale": (
                    "CpG methylation averages omit 3D chromatin compaction, "
                    "enhancer-promoter accessibility, and repeat-element silencing. "
                    "Epigenetic restoration claims must directly audit chromatin state "
                    "at donor- and cell-type resolution."
                ),
                "required_denominators": [
                    "Independent biological donors/animals per arm (never pseudoreplicated nuclei or technical libraries as n)",
                    "Per-cell-type snATAC-seq or sorted-population ATAC-seq QC denominators (TSS enrichment, FRiP, fragment-size nucleosomal periodicity, mitochondrial read fraction)",
                    "Ratio of somatic lineage-enhancer accessibility preserved vs pluripotency-enhancer accessibility opened (POU5F1/SOX2/NANOG regulatory loci)",
                    "Constitutive heterochromatin & repeat-element silencing metrics (H3K9me3, H3K27me3, LAD integrity, LINE-1/ERV derepression rate)",
                ],
                "mandatory_negative_controls": [
                    "Matched mock-vector / vehicle-only chromatin libraries processed in the same sequencing batch",
                    "Cell-composition deconvolution or single-nucleus matched cell-type stratification preventing shift-in-abundance artifacts",
                    "Failed-reprogramming or catalytically inactive factor comparator",
                ],
                "falsification_criteria": [
                    "Apparent chromatin 'youthfulness' disappears after donor-level aggregation or cell-type-composition adjustment",
                    "Accessibility gains concentrate in pluripotency, oncogenic, or retrotransposon/ERV loci while somatic lineage enhancers close",
                    "Heterochromatin marks (H3K9me3/H3K27me3) fail to persist or destabilize after factor withdrawal",
                ],
            },
            {
                "pillar_id": "cell_identity_retention_and_lineage_fidelity",
                "title": "Cell-identity retention markers & somatic lineage fidelity",
                "rationale": (
                    "Partial reprogramming operates on a narrow window between "
                    "insufficient perturbation and full identity erasure. Local "
                    "GSE165177 reanalysis already shows +1.76 log2-RPM elevation on "
                    "pluripotency markers alongside near-null broad age reversal."
                ),
                "required_denominators": [
                    "Fraction of treated cells retaining canonical somatic lineage transcription factors and terminal functional markers at single-cell resolution",
                    "Separate quantification of exogenous transgene transcripts vs endogenous POU5F1/SOX2/NANOG/LIN28A reactivation",
                    "Fraction of cells entering aberrant, dedifferentiated, mesenchymal-shifted, or off-lineage clusters across independent donor lines",
                    "Genomic integrity and clonal-selection denominator (karyotype, CNV/aneuploidy rate, TP53/oncogene mutant clone expansion)",
                ],
                "mandatory_negative_controls": [
                    "Donor-, experiment-, and duration-matched mock-transduced somatic controls",
                    "Factor-exposed but failed-to-reprogram internal control group (as separated in GSE165177)",
                    "Independent positive-control differentiated somatic reference atlas from untreated donors",
                ],
                "falsification_criteria": [
                    "Endogenous pluripotency/dedifferentiation markers remain elevated post-withdrawal or somatic identity markers decline across independent donors",
                    "Single-cell clustering reveals emergence of uncharacterized progenitor/teratoma-like subpopulations",
                    "TP53-mutant or aneuploid clones expand preferentially during factor induction or recovery",
                ],
            },
            {
                "pillar_id": "full_necropsy_teratoma_dysplasia_incidence",
                "title": "Full-necropsy teratoma, dysplasia & tumorigenesis incidence denominators",
                "rationale": (
                    "Abad et al. (2013, PMID:24025773) proved that in vivo OSKM "
                    "expression drives lethal multilineage teratomas, while Ocampo et al. "
                    "(2016, PMID:27984723) remains bounded by accelerated-progeria "
                    "context and abstract-only portfolio status. Safety claims are "
                    "invalid without complete intention-to-treat necropsy denominators."
                ),
                "required_denominators": [
                    "Intention-to-treat animal/cohort accounting: n_enrolled, n_dosed, n_surviving_to_scheduled_sacrifice, n_early_deaths, n_necropsied, and n_excluded (with exact reasons — zero silent censoring)",
                    "Organ-by-organ blinded histopathology incidence table (teratoma, dysplasia, metaplasia, hyperplasia, malignant neoplasia) across all major tissues (liver, kidney, pancreas, gut, lung, skin, brain, hematopoietic)",
                    "Sex-stratified and strain-stratified wild-type aged cohort denominators (explicitly separated from LAKI/HGPS monogenic progeria models)",
                    "Dose-duration safety margin mapping exact induction window against earliest observed dysplasia/teratoma onset",
                ],
                "mandatory_negative_controls": [
                    "Continuous/high-dose OSKM positive-hazard control or explicit Abad-2013 benchmark reference validating pathology sensitivity",
                    "Age- and sex-matched wild-type vehicle/doxycycline-only cohort followed to natural death or prespecified late-life necropsy",
                    "Blinded veterinary pathologist scoring with pre-registered tissue-sampling grid",
                ],
                "falsification_criteria": [
                    "Any statistically or biologically meaningful rise in teratoma, dysplasia, metaplasia, or organ-architecture disruption relative to vehicle/doxycycline controls",
                    "Early-mortality animals are omitted from the pathology denominator or only selected tissues are biopsied",
                    "Safety claim relies exclusively on short-term (<6-month) sacrifice or accelerated-progeria cohorts without wild-type lifetime necropsy",
                ],
            },
            {
                "pillar_id": "post_withdrawal_functional_durability",
                "title": "Post-withdrawal functional durability & physiological endpoints",
                "rationale": (
                    "Transient transcriptional shifts during active induction (e.g. "
                    "GSE165177 intermediate collagen spikes present even in failing "
                    "cells) do not prove durable tissue restoration after factor "
                    "withdrawal."
                ),
                "required_denominators": [
                    "Explicit washout duration post-withdrawal (multi-week in vitro recovery; multi-month in vivo longitudinal follow-up)",
                    "Prespecified organ- or tissue-specific functional endpoint (e.g. mechanical load/elasticity, insulin secretion, vascular vasodilation, visual/motor/renal physiology) measured independently of epigenetic clocks",
                    "Longitudinal trajectory measuring retention vs rebound decay at >=2 post-withdrawal timepoints per independent unit",
                    "Attrition, functional-loss, and non-responder counts reported per donor/animal",
                ],
                "mandatory_negative_controls": [
                    "Untreated age-matched baseline and mock-withdrawal vehicle controls measured at identical post-withdrawal intervals",
                    "Young healthy reference comparator establishing physiological scale without extrapolating from single-gene deltas",
                    "Doxycycline / delivery-vector-only arm controlling for antibiotic/microbiome or viral-vector effects",
                ],
                "falsification_criteria": [
                    "Functional gains vanish upon factor withdrawal or fail to exceed doxycycline/vector-only controls",
                    "Methylation clock score decreases while physiological organ function stays unchanged or deteriorates",
                    "Repeated cycling required to maintain signal triggers cumulative dysplasia, stem-cell exhaustion, or inflammatory injury",
                ],
            },
        ],
        "upgrade_requirements_above_e1": {
            "current_cap": "E1_in_vitro_or_correlative",
            "thin_evidence_flag": True,
            "required_to_consider_e2_or_e3": [
                "Independent donor-replicated snATAC-seq/ATAC-seq and lineage-identity verification separating endogenous pluripotency from vector expression",
                "Full-text verification of primary in vivo studies (closing the Ocampo 2016 abstract-only gap) with wild-type aged non-progeria comparators",
                "Complete intention-to-treat blinded multi-organ necropsy teratoma/dysplasia denominators addressing the Abad 2013 safety boundary",
                "Durable post-withdrawal organ-level functional endpoints independent of DNA methylation clocks",
                "Explicit human owner S3 adjudication via owner-s3-adjudication-worksheet/1 (agent self-upgrade forbidden)",
            ],
        },
        "virtual_cell_model_interface_note": (
            "Virtual-cell foundation models cataloged in config/foundation-models.json "
            "(e.g. CellGemma E4B, Arc State, Arc Stack, C2S-Scale) can generate "
            "in_silico_or_synthetic_only hypotheses for reprogramming perturbations, "
            "but they NEVER satisfy any of the four non-clock empirical pillars above "
            "and NEVER count toward empirical hallmark depth."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Emit or verify studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json."
    )
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--check", action="store_true", help="Verify committed audit.json is byte-exact.")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root)
    out_path = Path(args.out)
    try:
        rebuilt = build_audit(repo_root=repo_root)
        rebuilt_bytes = canonical_json_bytes(rebuilt)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.check:
        if not out_path.is_file():
            print(f"MISSING: {out_path}", file=sys.stderr)
            return 2
        committed = out_path.read_bytes()
        if committed != rebuilt_bytes:
            print(
                f"DRIFT: {out_path} differs from rebuilt bytes "
                f"(committed={sha256_bytes(committed)}, rebuilt={sha256_bytes(rebuilt_bytes)})",
                file=sys.stderr,
            )
            return 2
        print(
            f"OK: {out_path.name} (schema={rebuilt['schema']}, "
            f"hallmark={rebuilt['hallmark']}, cap={rebuilt['evidence_depth_cap']}, "
            f"thin={rebuilt['thin_evidence_flag']}, bytes={len(committed)}, "
            f"sha256={sha256_bytes(committed)[:12]})"
        )
        return 0

    if out_path.is_symlink() or any(p.is_symlink() for p in out_path.parents):
        print(f"ERROR: refusing to write through symlink: {out_path}", file=sys.stderr)
        return 2
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(rebuilt_bytes)
    print(
        f"Wrote {out_path} ({len(rebuilt_bytes)} bytes, sha256={sha256_bytes(rebuilt_bytes)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
