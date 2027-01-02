#!/usr/bin/env python3
"""Synthetic settlement-006 operations, epigenetic safety & owner-S3 worksheet emitter for regen-workbench.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``), the read-only virtual-cell and
structural foundation-model catalog (``config/foundation-models.json``), the
epigenetic chromatin & safety denominators study
(``studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json``),
and the vendored canonical ``settlement-operations-scenario/4`` contract
(``examples/settlement-006/scenario.json``) via the vendored
``tools/settlement_006_contract.py`` validator to emit and verify:

1. ``examples/settlement-006/operations-contribution.json``
   (``operations-contribution/4``, ``repo: "regen-workbench"``,
   ``zone_id: "medical-research"``), retaining regen-workbench's exact 13
   pending empirical ``longevity_links`` (0 ``E4_human_or_lifespan``,
   ``epigenetic_alterations`` locked at ``E1_in_vitro_or_correlative``).
2. ``examples/settlement-006/owner-s3-worksheet.json``
   (``owner-s3-adjudication-worksheet/1``, ``authorizing: false``,
   ``human_adjudication_required: true``, ``agent_self_sign_forbidden: true``)
   covering all 13 pending empirical links with verified local SHA-256
   ``receipt_pins``, ``source_refs``, ``falsification_criteria``, and
   ``claim_limits``.

All weekly task hours, software-agent capacities, virtual-cell catalog routes,
and longevity links are synthetic, illustrative, or literature-evidence-only
records. ``BG-001..015`` remain UNRESOLVED, ``sustainability`` remains
``not_assessed``, ``deep-space-ship`` stays in ``comparative_transit_ledger``
bookkeeping with ``physical_flight_ready=false`` and
``habitability_assessed=false``, ``scientific_review`` remains
``unrecorded_in_catalog`` / ``not_established_by_this_tool``,
``confirmatory_claim_allowed`` remains ``false``, and the virtual-cell
foundation-model catalog stays capped at ``in_silico_or_synthetic_only`` without
inflating empirical hallmark counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import regen_foundation_models as fmodels  # noqa: E402
import research_progress as progress  # noqa: E402
import settlement_006_contract as ops  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-006" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = (
    ROOT / "examples" / "settlement-006" / "operations-contribution.json"
)
DEFAULT_WORKSHEET_PATH = (
    ROOT / "examples" / "settlement-006" / "owner-s3-worksheet.json"
)
VENDORED_CONTRACT_PATH = TOOLS_DIR / "settlement_006_contract.py"

EXPECTED_SCENARIO_SHA256 = (
    "ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8"
)
EXPECTED_SCENARIO_BYTES = 16069
EXPECTED_VENDORED_CONTRACT_SHA256 = (
    "334ecabac318a5b1de02e80c9c0de48862f680bea3ca8269428d02e5cadc6aca"
)
EXPECTED_VENDORED_CONTRACT_BYTES = 96957

EXPECTED_STUDY_A_RESULTS_REL = (
    "studies/senescence-inflammatory-negative-control-2026-12-02/results.json"
)
EXPECTED_STUDY_A_RESULTS_BYTES = 41014
EXPECTED_STUDY_A_RESULTS_SHA256 = (
    "eb8de5cc0757145488983a1b50c95bfb6d1ddc444cfefa18ee0637907de13d66"
)

EXPECTED_STUDY_B_AUDIT_REL = (
    "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json"
)
EXPECTED_STUDY_B_AUDIT_BYTES = 37553
EXPECTED_STUDY_B_AUDIT_SHA256 = (
    "8b057649f06b0fb33f211011ff07d44627f63d6e0870b4839552e044dba353af"
)

EXPECTED_EPIGENETIC_AUDIT_REL = (
    "studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json"
)
EXPECTED_EPIGENETIC_AUDIT_BYTES = 17077
EXPECTED_EPIGENETIC_AUDIT_SHA256 = (
    "1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16"
)

EXPECTED_FOUNDATION_MODELS_REL = (
    "config/foundation-models.json"
)

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_006_contribution.py emit-settlement-006 "
    "--out examples/settlement-006/operations-contribution.json"
)
DEFAULT_WORKSHEET_GENERATED_BY = (
    "python3 -B tools/settlement_006_contribution.py emit-owner-s3-worksheet "
    "--out examples/settlement-006/owner-s3-worksheet.json"
)

ACTIVE_CREWED_FIELD_TRANSIT_SITES: tuple[str, ...] = (
    "deep-space-ship",
    "earth-subsurface",
    "earth-surface-rural-florida",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "sky-island",
)

SOFTWARE_AGENT_SITES: tuple[str, ...] = (
    "deep-space-ship",
    "earth-subsurface",
    "earth-surface-rural-florida",
    "earth-underwater",
    "mars-subsurface",
    "moon-subsurface",
    "orbital-station",
    "satellite-platform",
    "sky-island",
)

EVIDENCE_DESK_AGENT_HOURS_PER_WEEK = "40"
DESK_VERIFICATION_TASK_HOURS_PER_WEEK = "3"
DESK_CURATION_GOVERNANCE_HOURS_PER_WEEK = "2"

# Exact 13 pending empirical literature_evidence_only longevity links across
# 11 hallmarks (9 E1_in_vitro_or_correlative, 1 E2_target_engagement,
# 3 E3_in_vivo_model, 0 E4_human_or_lifespan). Virtual-cell foundation models
# in config/foundation-models.json remain in_silico_or_synthetic_only and do
# NOT inflate empirical hallmark link counts.
GROUNDED_LONGEVITY_LINKS: tuple[dict[str, Any], ...] = (
    {
        "link_id": "regen-workbench:longevity-cellular-senescence-endothelial",
        "hallmarks": ["cellular_senescence"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Frozen-evaluation plan freeze, holdout-access ledger, and prospective "
            "receipt binding around the GSE160356 cultured endothelial senescence "
            "RNA-seq signature check (evidence_depth E1_in_vitro_or_correlative; "
            "claim state exploratory_only; scientific_review "
            "not_established_by_this_tool; 3 libraries per condition with passage "
            "confounded and CDKN1A not rising; no SenMayo validation or therapeutic "
            "claim)."
        ),
        "source_ref": "studies/senescence-endothelial-challenge/README.md",
    },
    {
        "link_id": "regen-workbench:longevity-chronic-inflammation-gingival-panel",
        "hallmarks": ["chronic_inflammation"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk nine-compartment partial captured-cell mixture "
            "and lineage reanalysis of the GSE164241 gingival atlas (13 healthy "
            "and 5 periodontitis inferred donors across 9 inflammation genes; "
            "paired with GSE173078 bulk challenge in "
            "studies/checklist-followup-2026-10-19/aging/REPORT.md). Demonstrates "
            "cross-cohort sign discordance and donor-omission fragility on "
            "inflammatory transcript slopes (evidence_depth "
            "E1_in_vitro_or_correlative; exploratory observational transcript "
            "reanalysis, no inflammatory rejuvenation or clinical claim)."
        ),
        "source_ref": "studies/checklist-mechanisms-2026-10-19/aging/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin",
        "hallmarks": ["deregulated_nutrient_sensing"],
        "approach": "pharmacological",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E3_in_vivo_model",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk reanalysis (card rapamycin-source-selectivity) of "
            "primary DL001 versus rapamycin mTORC1/mTORC2 selectivity workbooks "
            "(PC3 AlphaLISA and in-vivo mouse liver/muscle/heart phospho-S6/phospho-AKT "
            "readouts, mouse whole-blood PK, adult-male mouse testis-mass/recovery, "
            "and male-germline Raptor KO counterexample; evidence_depth "
            "E3_in_vivo_model, below E4 because observational human transplant data "
            "establish no fertility-sparing replacement, human regimen, or "
            "aging-function equivalence)."
        ),
        "source_ref": "studies/checklist-translation-2026-10-19/rapamycin/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-dysbiosis-confounding-denominator-audit",
        "hallmarks": ["dysbiosis"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Structured assay-denominator, negative-control, and falsification "
            "audit for dysbiosis covering 16S compositional simplex vs quantitative "
            "microbial load (qMP), cage/tank coprophagy independence, diet/antibiotic "
            "confounding, and settlement-006 closed-loop habitat microbiome "
            "boundaries; cross-references geroscience-compound-atlas DOSSIERS.json "
            "diversifying beyond single murine acarbose SCFA (Smith 2017 "
            "PMID:28826469 killifish, Barcena 2019 PMID:31332389 progeria-mouse "
            "FMT, Wilmanski 2021 PMID:33619379 human observational uniqueness; "
            "evidence_depth E1_in_vitro_or_correlative; no microbiome protocol or "
            "habitation readiness claimed)."
        ),
        "source_ref": "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-epigenetic-transient-reprogramming",
        "hallmarks": ["epigenetic_alterations"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Donor-, experiment-, and duration-matched re-analysis of GSE165177 "
            "in-vitro fibroblast maturation-phase transient reprogramming (OSKM) "
            "four-collagen transcripts checked against GSE113957 adult fibroblast "
            "age correlations (paired with BROAD_AGE_STATE_CHALLENGE.md showing "
            "weak broad age-opposing signal [+0.096 log2-RPM, 51.4%] alongside "
            "+1.76 log2-RPM pluripotency-panel shift, and anchored by settlement-006 "
            "studies/epigenetic-chromatin-safety-denominators-2026-12-02/REPORT.md "
            "requiring ATAC-seq chromatin accessibility, cell-identity retention, "
            "full-necropsy teratoma/dysplasia denominators citing Abad 2013 E0 "
            "PMID:24025773 and Ocampo 2016 PMID:27984723 progeria/abstract-only "
            "limits, and post-withdrawal functional durability; strictly locked at "
            "E1_in_vitro_or_correlative: epigenetic clocks != functional rejuvenation)."
        ),
        "source_ref": (
            "studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md"
        ),
    },
    {
        "link_id": "regen-workbench:longevity-genomic-instability-editing-denominators",
        "hallmarks": ["genomic_instability"],
        "approach": "gene_editing",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E2_target_engagement",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk denominator-coverage audit (card "
            "editing-independent-unit-coverage) across 54 genome-editing "
            "observations in 23 studies covering locus-specific DNA target "
            "conversion/molecular correction and progeria-mice-2021 monogenic "
            "aging-model denominators (27 recorded, 27 undocumented; evidence_depth "
            "E2_target_engagement reflecting audited on-target molecular editing "
            "scope while ordinary-aging in-vivo repair thresholds, human benefit, "
            "and rejuvenation remain unassessed)."
        ),
        "source_ref": "studies/independent-unit-coverage-2026-11-29/SUMMARY.md",
    },
    {
        "link_id": "regen-workbench:longevity-intercellular-vascularized-spheroid",
        "hallmarks": ["altered_intercellular_communication"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk source-workbook reanalysis of Quintard et al. "
            "(2024 Nat Commun, doi:10.1038/s41467-024-45710-4) Figure 7 paired "
            "glucose-stimulated insulin secretion across 48 EndoC-betaH5 + "
            "fibroblast + endothelial spheroid observations testing coupled flow "
            "and vascular-bed niche communication (evidence_depth "
            "E1_in_vitro_or_correlative; missing donor/lot/circuit mapping and "
            "source ANOVA/t-test discrepancy preserved; no transplant, organ "
            "replacement, or rejuvenation claim)."
        ),
        "source_ref": "studies/checklist-followup-2026-10-19/organoid/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-macroautophagy-flux-denominator-audit",
        "hallmarks": ["disabled_macroautophagy"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Structured assay-denominator, negative-control, and falsification "
            "audit for disabled_macroautophagy separating ambiguous static LC3-II "
            "accumulation from paired lysosomal-turnover flux clamps (bafilomycin "
            "A1 / tandem LC3) and multi-step genetic controls; cross-references "
            "geroscience-compound-atlas DOSSIERS.json (Klionsky 2021 PMID:33634751 "
            "4th-edition guidelines, Majumder 2011 PMID:21980451 late-stage "
            "failure boundary, Ravikumar 2004 PMID:15146184, Kim 2011 "
            "PMID:21258367, Bharath 2020 PMID:32402267; evidence_depth "
            "E1_in_vitro_or_correlative; no therapeutic or wet-lab protocol claim)."
        ),
        "source_ref": "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility",
        "hallmarks": ["mitochondrial_dysfunction"],
        "approach": "pharmacological",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E3_in_vivo_model",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk analytical eligibility audit (card "
            "motsc-parent-assay-eligibility) of MOTS-c ELISA versus LC/MS signal "
            "separation, in-vivo mouse K14Q osmotic-pump steady-state calibration, "
            "and adipose-MSC mouse-transplantation metabolic-activation versus "
            "repair-function counterexample (evidence_depth E3_in_vivo_model for "
            "the audited mouse studies; zero administered-parent PK datasets "
            "qualify and no therapeutic or delivery claim is made)."
        ),
        "source_ref": "studies/checklist-function-2026-10-19/motsc/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-mitochondrial-ss31-exposure-audit",
        "hallmarks": ["mitochondrial_dysfunction"],
        "approach": "pharmacological",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E3_in_vivo_model",
        "owner_review_status": "pending",
        "description": (
            "Pinned Research Desk source audit (card ss31-exposure-material) of "
            "SS-31 (elamipretide) FDA NDA 215244 in-vivo parent-versus-metabolite "
            "IV/SC PK and urinary recovery, conditional clearance and oral material "
            "bounds, and ARPE-19 TMRM / HK-2 ATP cellular endpoint tradeoffs "
            "(evidence_depth capped at E3_in_vivo_model rather than "
            "E4_human_or_lifespan because FDA PK/ADME cohorts establish no oral "
            "bioavailability, intracellular exposure proof, or human rejuvenation "
            "efficacy)."
        ),
        "source_ref": "studies/checklist-mechanisms-2026-10-19/ss31/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-proteostasis-turnover-denominator-audit",
        "hallmarks": ["loss_of_proteostasis"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Structured assay-denominator, negative-control, and falsification "
            "audit for loss_of_proteostasis evaluating bidirectional chaperone/UPR "
            "markers, 20S/26S ubiquitin-proteasome turnover, pulse-chase/SILAC "
            "half-life, eIF5A hypusination -> TFEB translation, and monogenic "
            "proteinopathy vs wild-type aging limits; cross-references "
            "geroscience-compound-atlas DOSSIERS.json (Zhang 2019 PMID:31474573, "
            "Alsaleh 2020 PMID:33317695, Ravikumar 2004 PMID:15146184, Spilman "
            "2010 PMID:20376313; evidence_depth E1_in_vitro_or_correlative; no "
            "clinical or anti-aging claim)."
        ),
        "source_ref": "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
    },
    {
        "link_id": "regen-workbench:longevity-senescence-inflammatory-negative-control",
        "hallmarks": ["cellular_senescence", "chronic_inflammation"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Reproducible offline specificity negative-control study quantifying "
            "gene-set overlap between SenMayo (125 genes; Saul et al. 2022), "
            "Fridman senescence up/down (77/13), and the tracked 9-gene gingival "
            "inflammation panel (7/9 = 77.78% in SenMayo, 0/9 in Fridman, with "
            "CDKN1A/CDKN2A absent from SenMayo), GSE164241 donor-omission sign-flip "
            "fragility (13/78 fits across 6/6 tested suites) vs uniformly negative "
            "GSE173078 healthy bulk slopes, and strong non-senescent periodontitis "
            "elevation on SenMayo-overlapping cytokines; preserves the inflammatory "
            "specificity guard following retirement of senescence-module-score "
            "(evidence_depth E1_in_vitro_or_correlative; no senolytic or clinical "
            "claim)."
        ),
        "source_ref": (
            "studies/senescence-inflammatory-negative-control-2026-12-02/REPORT.md"
        ),
    },
    {
        "link_id": "regen-workbench:longevity-telomere-assay-denominator-audit",
        "hallmarks": ["telomere_attrition"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
        "owner_review_status": "pending",
        "description": (
            "Structured assay-denominator, negative-control, and falsification "
            "audit for telomere_attrition contrasting TRF, Flow-FISH, bulk qPCR "
            "T/S variance (Gutierrez-Rodrigues 2014 PMID:25409313), shortest-tail "
            "assays (Lai 2018 PMID:29335378), leukocyte-vs-tissue confounding, "
            "AAV9-mTERT mouse gene therapy (Bernardes de Jesus 2012 PMID:22585399) "
            "vs constitutive-mTERT oncogenesis negative controls (Artandi 2002 "
            "PMID:12034875, Gonzalez-Suarez 2001 PMID:11387197), and Epitalon row "
            "57 PMID:14501183 mismatch in geroscience-compound-atlas DOSSIERS.json "
            "(evidence_depth E1_in_vitro_or_correlative; zero therapeutic or "
            "gene-therapy readiness claimed)."
        ),
        "source_ref": "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
    },
)

GROUNDED_HALLMARKS: tuple[str, ...] = tuple(
    sorted(
        {
            hallmark
            for link in GROUNDED_LONGEVITY_LINKS
            for hallmark in link["hallmarks"]
        }
    )
)

# Per-link S3 adjudication metadata covering all 13 pending empirical links.
# Receipt paths are pinned dynamically against repo_root (bytes + SHA-256).
WORKSHEET_LINK_SPECS: dict[str, dict[str, Any]] = {
    "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin": {
        "priority_rank": 1,
        "source_refs": [
            "studies/checklist-translation-2026-10-19/rapamycin/REPORT.md",
            "studies/checklist-translation-2026-10-19/rapamycin/results.json",
            "studies/checklist-translation-2026-10-19/rapamycin/source_manifest.json",
        ],
        "receipt_paths": [
            (
                "studies/checklist-translation-2026-10-19/rapamycin/results.json",
                "Recomputed selectivity, PK, and testis-recovery workbook summary",
            ),
            (
                "studies/checklist-translation-2026-10-19/rapamycin/source_manifest.json",
                "Primary DL001 vs rapamycin source-workbook SHA-256 intake manifest",
            ),
        ],
        "falsification_criteria": [
            "Falsified for mTORC1-only selectivity if DL001 suppresses mTORC2 phospho-AKT or impairs glucose tolerance/testicular recovery at matched in vivo exposures.",
            "Falsified for human fertility-sparing translation if observational transplant cohorts fail controlled dose-response and reproductive safety tests.",
        ],
        "claim_limits": [
            "Capped at E3_in_vivo_model (mouse/cell-line workbooks + observational transplant context); zero human aging-function or fertility-sparing clinical claim.",
            "scientific_review=not_established_by_this_tool; confirmatory_claim_allowed=false; human owner S3 review required.",
        ],
        "open_questions": [
            "Confirm E3_in_vivo_model cap with explicit exclusion of human clinical regimen or fertility-sparing claims.",
        ],
    },
    "regen-workbench:longevity-mitochondrial-ss31-exposure-audit": {
        "priority_rank": 2,
        "source_refs": [
            "studies/checklist-mechanisms-2026-10-19/ss31/REPORT.md",
            "studies/checklist-mechanisms-2026-10-19/ss31/results.json",
            "studies/checklist-mechanisms-2026-10-19/ss31/source_manifest.json",
        ],
        "receipt_paths": [
            (
                "studies/checklist-mechanisms-2026-10-19/ss31/results.json",
                "SS-31 NDA 215244 PK/exposure bounds and cellular endpoint summary",
            ),
            (
                "studies/checklist-mechanisms-2026-10-19/ss31/source_manifest.json",
                "FDA NDA 215244 and cellular source intake manifest",
            ),
        ],
        "falsification_criteria": [
            "Falsified for oral or intracellular mitochondrial efficacy if parent SS-31 fails to reach active mitochondrial concentrations in target tissues or fails randomized functional clinical endpoints.",
            "Falsified if parent-vs-metabolite clearance bounds contradict independent LC-MS/MS bioanalytical validation.",
        ],
        "claim_limits": [
            "Capped at E3_in_vivo_model rather than E4_human_or_lifespan because FDA NDA 215244 PK/ADME cohorts establish no oral bioavailability or human rejuvenation efficacy.",
            "No clinical dosing, delivery, or therapeutic recommendation is authorized.",
        ],
        "open_questions": [
            "Verify owner concurrence on capping FDA PK/ADME evidence at E3_in_vivo_model rather than E4.",
        ],
    },
    "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility": {
        "priority_rank": 3,
        "source_refs": [
            "studies/checklist-function-2026-10-19/motsc/REPORT.md",
            "studies/checklist-function-2026-10-19/motsc/results.json",
            "studies/checklist-function-2026-10-19/motsc/source_manifest.json",
        ],
        "receipt_paths": [
            (
                "studies/checklist-function-2026-10-19/motsc/results.json",
                "MOTS-c ELISA vs LC/MS assay eligibility and mouse steady-state audit",
            ),
            (
                "studies/checklist-function-2026-10-19/motsc/source_manifest.json",
                "MOTS-c primary source manifest",
            ),
        ],
        "falsification_criteria": [
            "Falsified if administered parent MOTS-c cannot be analytically separated from endogenous fragments/ELISA cross-reactivity by validated LC/MS in plasma and target organs.",
            "Falsified for structural tissue repair if metabolic-activation shifts fail to translate into functional organ recovery in controlled models.",
        ],
        "claim_limits": [
            "Zero administered-parent PK datasets qualify in this audit; E3_in_vivo_model applies narrowly to the audited mouse experiments.",
            "No human bioavailability, peptide dosing, or therapeutic efficacy claim is permitted.",
        ],
        "open_questions": [
            "Confirm whether E3_in_vivo_model remains appropriate or should be held at E2/E1 given zero qualifying parent-PK datasets.",
        ],
    },
    "regen-workbench:longevity-genomic-instability-editing-denominators": {
        "priority_rank": 4,
        "source_refs": [
            "studies/independent-unit-coverage-2026-11-29/SUMMARY.md",
            "studies/independent-unit-coverage-2026-11-29/domain-rollup.json",
        ],
        "receipt_paths": [
            (
                "studies/independent-unit-coverage-2026-11-29/domain-rollup.json",
                "Pinned 23-study / 54-observation genome-editing denominator coverage rollup",
            ),
            (
                "studies/independent-unit-coverage-2026-11-29/SUMMARY.md",
                "Pinned independent-unit coverage audit summary",
            ),
        ],
        "falsification_criteria": [
            "Falsified for broad aging relevance if monogenic LMNA/progeria molecular editing rates fail to generalize to polyclonal age-acquired somatic mosaicism.",
            "Falsified for molecular safety if bystander edits, off-target mutations, or structural rearrangements offset on-target conversion gains.",
        ],
        "claim_limits": [
            "Capped at E2_target_engagement reflecting audited locus-specific molecular editing denominators (27 recorded, 27 undocumented).",
            "Ordinary-aging in-vivo repair thresholds, clonal safety, and human benefit remain unassessed.",
        ],
        "open_questions": [
            "Confirm E2_target_engagement scope for the 54-observation denominator audit (explicitly excluding ordinary-aging rescue claims).",
        ],
    },
    "regen-workbench:longevity-epigenetic-transient-reprogramming": {
        "priority_rank": 5,
        "source_refs": [
            "studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md",
            "studies/aging-state-2026-10-11/BROAD_AGE_STATE_CHALLENGE.md",
            "studies/epigenetic-chromatin-safety-denominators-2026-12-02/REPORT.md",
            "studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json",
        ],
        "receipt_paths": [
            (
                "studies/aging-state-2026-10-11/geo_intake_receipt.json",
                "GSE165177 95-sample intake receipt and SHA-256 crosswalk",
            ),
            (
                "studies/aging-state-2026-10-11/aging_reference_intake_receipt.json",
                "GSE113957 143-sample fibroblast age-reference intake receipt",
            ),
            (
                "studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json",
                "Settlement-006 four-pillar non-clock epigenetic chromatin & safety denominator audit",
            ),
        ],
        "falsification_criteria": [
            "Falsified as broad epigenetic rejuvenation because day-13 GSE165177 broad age-opposing score is near-null (+0.096 log2-RPM, 51.4%) while pluripotency transcripts rise (+1.76 log2-RPM) across only n=2 donor lines.",
            "Falsified for in vivo safety if any reprogramming regimen increases teratoma/dysplasia burden in intention-to-treat wild-type multi-organ necropsies (Abad 2013 E0 PMID:24025773 gate) or loses function post-withdrawal.",
        ],
        "claim_limits": [
            "Strictly locked at E1_in_vitro_or_correlative (thin_evidence_flag=true): epigenetic clocks != functional rejuvenation.",
            "Ocampo 2016 (PMID:27984723) remains bounded by abstract-only and accelerated-progeria context limits; no organismal rejuvenation or wet-lab protocol claim is allowed.",
        ],
        "open_questions": [
            "Confirm permanent E1_in_vitro_or_correlative lock until ATAC-seq, lineage-identity, full-necropsy teratoma/dysplasia, and post-withdrawal durability pillars are independently verified.",
        ],
    },
    "regen-workbench:longevity-senescence-inflammatory-negative-control": {
        "priority_rank": 6,
        "source_refs": [
            "studies/senescence-inflammatory-negative-control-2026-12-02/REPORT.md",
            "studies/senescence-inflammatory-negative-control-2026-12-02/results.json",
            "studies/senescence-inflammatory-negative-control-2026-12-02/PROVENANCE.md",
        ],
        "receipt_paths": [
            (
                "studies/senescence-inflammatory-negative-control-2026-12-02/results.json",
                "Deterministic offline Study A specificity negative-control output (20 pinned local inputs)",
            ),
            (
                "studies/senescence-inflammatory-negative-control-2026-12-02/REPORT.md",
                "Study A SenMayo/Fridman vs GSE164241/GSE173078 inflammatory confound report",
            ),
        ],
        "falsification_criteria": [
            "Falsified as a senescence-specific readout whenever SenMayo-overlapping cytokines rise strongly in non-senescent periodontitis inflammation without verified CDKN1A/CDKN2A cell-cycle arrest.",
            "Falsified for cross-cohort generalizability when GSE164241 donor omissions flip slopes (13/78 fits across 6/6 suites) and diverge in sign from GSE173078 healthy bulk tissue.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative methodological negative-control guard preserving inflammatory specificity after senescence-module-score retirement.",
            "Establishes no senolytic efficacy, biomarker validation, or clinical claim.",
        ],
        "open_questions": [
            "Confirm retention of the 7/9 SenMayo vs 0/9 Fridman inflammatory specificity guard as a standing requirement for virtual-cell and bulk senescence screens.",
        ],
    },
    "regen-workbench:longevity-cellular-senescence-endothelial": {
        "priority_rank": 7,
        "source_refs": [
            "studies/senescence-endothelial-challenge/README.md",
            "studies/senescence-endothelial-challenge/freeze_state.json",
        ],
        "receipt_paths": [
            (
                "studies/senescence-endothelial-challenge/freeze_state.json",
                "Frozen-evaluation plan freeze and prospective binding state for GSE160356",
            ),
            (
                "studies/senescence-endothelial-challenge/README.md",
                "Endothelial senescence RNA-seq challenge boundary documentation",
            ),
        ],
        "falsification_criteria": [
            "Falsified as a confirmatory senescence signature because GSE160356 has only 3 libraries per condition, passage is confounded, and canonical CDKN1A does not rise.",
            "Falsified if prospective frozen-evaluation holdout splits fail to separate senescence from culture-passage stress.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative procedural freeze demonstration (claim state exploratory_only); zero SenMayo validation or therapeutic claim.",
            "Freeze clock and ledger actors remain self-reported procedural bookkeeping.",
        ],
        "open_questions": [
            "Confirm exploratory_only E1 classification for the GSE160356 frozen-evaluation record.",
        ],
    },
    "regen-workbench:longevity-chronic-inflammation-gingival-panel": {
        "priority_rank": 8,
        "source_refs": [
            "studies/checklist-mechanisms-2026-10-19/aging/REPORT.md",
            "studies/checklist-followup-2026-10-19/aging/REPORT.md",
        ],
        "receipt_paths": [
            (
                "studies/checklist-mechanisms-2026-10-19/aging/frozen_RNA_weights.json",
                "Frozen nine-compartment gingival partial-mixture RNA weight reference",
            ),
            (
                "studies/checklist-followup-2026-10-19/aging/source_receipts.json",
                "GSE164241 and GSE173078 intake source receipts",
            ),
        ],
        "falsification_criteria": [
            "Falsified for stable aging-inflammation direction because leaving out single GSE164241 donors flips slope signs and GSE173078 healthy bulk slopes run uniformly negative.",
            "Falsified if compartment-composition shifts explain observed bulk cytokine differences.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative observational transcript reanalysis across 13 healthy and 5 periodontitis inferred donors; pooling across cohorts is prohibited.",
            "Establishes no inflammatory-rejuvenation biomarker or periodontal therapeutic claim.",
        ],
        "open_questions": [
            "Confirm non-pooled E1 observational scope for the GSE164241/GSE173078 gingival inflammation panel.",
        ],
    },
    "regen-workbench:longevity-intercellular-vascularized-spheroid": {
        "priority_rank": 9,
        "source_refs": [
            "studies/checklist-followup-2026-10-19/organoid/REPORT.md",
            "studies/checklist-followup-2026-10-19/organoid/source_intake.json",
        ],
        "receipt_paths": [
            (
                "studies/checklist-followup-2026-10-19/organoid/source_intake.json",
                "Quintard et al. 2024 Nat Commun Figure 7 workbook intake receipt",
            ),
            (
                "studies/checklist-followup-2026-10-19/organoid/REPORT.md",
                "Reanalysis report preserving donor/lot/circuit gaps and ANOVA/t-test discrepancy",
            ),
        ],
        "falsification_criteria": [
            "Falsified for independent donor replication if the 48 spheroid observations collapse to a single donor/lot/circuit batch once missing nesting metadata are recovered.",
            "Falsified for organ-level niche durability if vascularized perfusion fails to sustain glucose-stimulated insulin secretion long-term in vivo.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative in-vitro spheroid source-workbook reanalysis; donor/lot/circuit nesting is missing in the published workbook.",
            "No transplant, organ-replacement, or systemic rejuvenation claim is made.",
        ],
        "open_questions": [
            "Confirm E1_in_vitro_or_correlative retention with explicit donor/lot/circuit missingness caveats.",
        ],
    },
    "regen-workbench:longevity-telomere-assay-denominator-audit": {
        "priority_rank": 10,
        "source_refs": [
            "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
            "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
        ],
        "receipt_paths": [
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
                "Study B canonical denominator & negative-control audit JSON",
            ),
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/PROVENANCE.md",
                "Study B provenance record pinning upstream PMIDs and sibling DOSSIERS.json",
            ),
        ],
        "falsification_criteria": [
            "Falsified if bulk blood qPCR T/S gains vanish after leukocyte-subset adjustment or blinded TRF/Flow-FISH/TeSLA shortest-tail verification.",
            "Falsified for safety if telomerase activation increases premalignant or neoplastic burden (Artandi 2002 PMID:12034875, Gonzalez-Suarez 2001 PMID:11387197) or catalytically dead TERT reproduces effects.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative assay-denominator and negative-control methodology audit; explicitly flags Epitalon row 57 PMID:14501183 mismatch.",
            "Zero telomerase gene-therapy, peptide, or clinical readiness claimed.",
        ],
        "open_questions": [
            "Confirm E1 methodological-audit grade and standing oncogenesis negative-control gates for telomere_attrition.",
        ],
    },
    "regen-workbench:longevity-proteostasis-turnover-denominator-audit": {
        "priority_rank": 11,
        "source_refs": [
            "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
            "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
        ],
        "receipt_paths": [
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
                "Study B canonical proteostasis turnover denominator audit JSON",
            ),
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/PROVENANCE.md",
                "Study B provenance record pinning proteostasis PMIDs",
            ),
        ],
        "falsification_criteria": [
            "Falsified if apparent aggregate clearance stems solely from global translation suppression or vanishes in non-transgenic wild-type aged tissues (Spilman 2010 PMID:20376313 caveat).",
            "Falsified if bidirectional chaperone/UPR markers reflect unresolved ER/proteotoxic stress rather than measured 26S/SILAC proteome turnover.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative structured denominator and falsification audit separating monogenic proteinopathy models from wild-type aging.",
            "No clinical, supplement, or anti-aging protocol readiness is claimed.",
        ],
        "open_questions": [
            "Confirm E1 methodological-audit grade and mandatory wild-type non-transgenic comparator rule.",
        ],
    },
    "regen-workbench:longevity-macroautophagy-flux-denominator-audit": {
        "priority_rank": 12,
        "source_refs": [
            "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
            "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
        ],
        "receipt_paths": [
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
                "Study B canonical macroautophagy flux-clamp denominator audit JSON",
            ),
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/PROVENANCE.md",
                "Study B provenance record pinning Klionsky 2021 and Majumder 2011 PMIDs",
            ),
        ],
        "falsification_criteria": [
            "Falsified if static LC3-II elevation fails to accumulate further under saturating bafilomycin A1 lysosomal clamping (Klionsky 2021 PMID:33634751) or fails to accelerate cargo degradation.",
            "Falsified for late-life intervention if efficacy vanishes once age-related pathology is established (Majumder 2011 PMID:21980451 15-month failure boundary) or persists in Atg5/Atg7-null controls.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative methodological audit separating static marker shifts from clamped lysosomal turnover flux.",
            "No therapeutic, pharmacological, or wet-lab protocol readiness claimed.",
        ],
        "open_questions": [
            "Confirm E1 methodological-audit grade requiring paired +/- bafilomycin A1 flux clamps.",
        ],
    },
    "regen-workbench:longevity-dysbiosis-confounding-denominator-audit": {
        "priority_rank": 13,
        "source_refs": [
            "studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md",
            "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
        ],
        "receipt_paths": [
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json",
                "Study B canonical dysbiosis confounding & qMP denominator audit JSON",
            ),
            (
                "studies/thin-hallmarks-denominator-audit-2026-12-02/PROVENANCE.md",
                "Study B provenance record pinning Smith 2017, Barcena 2019, Wilmanski 2021 PMIDs",
            ),
        ],
        "falsification_criteria": [
            "Falsified if relative 16S compositional shifts disappear under absolute quantitative microbial load (qMP) normalization or collapse when analyzed at the cage/tank coprophagy replicate unit.",
            "Falsified if effects are reproduced by antibiotics, pair-feeding, or autologous FMT, or disappear in human cohorts after adjusting for diet, polypharmacy, and baseline frailty.",
        ],
        "claim_limits": [
            "E1_in_vitro_or_correlative methodological audit separating killifish, progeria FMT, and observational human uniqueness from closed-loop habitat interventions.",
            "Zero closed-loop habitat microbiome protocol or habitation readiness claimed (BG-001..015 UNRESOLVED).",
        ],
        "open_questions": [
            "Confirm E1 methodological-audit grade enforcing cage/tank independent units and qMP load denominators.",
        ],
    },
}


def summarize_desk_catalog(
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
) -> dict[str, int]:
    """Read live Research Desk availability and byte-verification totals offline."""
    doc = progress.catalog(repo_root, catalog_path=catalog_path)
    updates = doc["updates"]
    entry_count = len(updates)
    available_count = sum(
        1 for card in updates if card["availability"]["state"] == "available"
    )
    bytes_verified_count = sum(
        1 for card in updates if card["byte_verification"]["state"] == "bytes_verified"
    )
    unavailable_count = sum(
        1 for card in updates if card["availability"]["state"] == "unavailable"
    )
    artifacts_matched = sum(card["artifact_integrity"]["matched"] for card in updates)
    artifacts_declared = sum(card["artifact_integrity"]["declared"] for card in updates)
    return {
        "entry_count": entry_count,
        "available_entry_count": available_count,
        "bytes_verified_entry_count": bytes_verified_count,
        "unavailable_entry_count": unavailable_count,
        "artifacts_matched": artifacts_matched,
        "artifacts_declared": artifacts_declared,
    }


PINNED_VC_SNAPSHOT_PARTS = ("studies", "virtual-cell-tool-ecosystem-2026-12-02", "catalog_snapshot.json")
PINNED_VC_SNAPSHOT_REL = "/".join(PINNED_VC_SNAPSHOT_PARTS)
PINNED_VC_SNAPSHOT_BYTES = 60037
PINNED_VC_SNAPSHOT_SHA256 = "d6df35f3765105a73415dd88e1820a975c5e63faf8feb8e0d90bcde957d0f7f7"


def summarize_foundation_models(repo_root: Path = ROOT) -> dict[str, int]:
    """Read and validate config/foundation-models.json offline.

    Retains the frozen settlement-006 (2026-12-02) baseline counts from the
    SHA-256-pinned ``studies/virtual-cell-tool-ecosystem-2026-12-02/catalog_snapshot.json``
    when present (while asserting every baseline model ID remains present in
    the live catalog) so additive post-settlement-006 models do not mutate the
    historical settlement-006 contribution JSON.
    """
    doc = fmodels.load_catalog(
        repo_root / "config" / "foundation-models.json",
        blueprints_path=repo_root / "config" / "research-blueprints.json",
    )
    live_models = doc["models"]
    live_ids = {m["id"] for m in live_models}
    snap_path = repo_root.joinpath(*PINNED_VC_SNAPSHOT_PARTS)
    count_models = live_models
    if snap_path.is_file():
        snap_raw = snap_path.read_bytes()
        snap_sha = hashlib.sha256(snap_raw).hexdigest()
        if len(snap_raw) != PINNED_VC_SNAPSHOT_BYTES or snap_sha != PINNED_VC_SNAPSHOT_SHA256:
            raise ops.ContractError(
                f"{'/'.join(PINNED_VC_SNAPSHOT_PARTS)} digest mismatch "
                f"(got {len(snap_raw)} B / {snap_sha}, expected {PINNED_VC_SNAPSHOT_BYTES} B / {PINNED_VC_SNAPSHOT_SHA256})"
            )
        snap = json.loads(snap_raw.decode("utf-8"))
        snap_models = (snap.get("catalog") or {}).get("models")
        if not isinstance(snap_models, list) or not snap_models:
            raise ops.ContractError(f"{PINNED_VC_SNAPSHOT_REL} missing embedded catalog.models")
        snap_ids = {m["id"] for m in snap_models if isinstance(m, dict) and "id" in m}
        missing = sorted(snap_ids - live_ids)
        if missing:
            raise ops.ContractError(
                "config/foundation-models.json missing settlement-006 baseline model(s): "
                + ", ".join(missing)
            )
        count_models = snap_models
    return {
        "total_models": len(count_models),
        "virtual_cell_models": sum(
            1 for m in count_models if m["category"] == "virtual_cell_foundation_model"
        ),
        "provider_models": sum(
            1 for m in count_models if m["category"] == "structural_or_hosted_provider"
        ),
    }


def verify_local_study_pins(repo_root: Path = ROOT) -> list[str]:
    """Verify byte sizes/SHA-256 of frozen study artifacts and structure of live catalog."""
    errors: list[str] = []
    pins = (
        (
            EXPECTED_STUDY_A_RESULTS_REL,
            EXPECTED_STUDY_A_RESULTS_BYTES,
            EXPECTED_STUDY_A_RESULTS_SHA256,
        ),
        (
            EXPECTED_STUDY_B_AUDIT_REL,
            EXPECTED_STUDY_B_AUDIT_BYTES,
            EXPECTED_STUDY_B_AUDIT_SHA256,
        ),
        (
            EXPECTED_EPIGENETIC_AUDIT_REL,
            EXPECTED_EPIGENETIC_AUDIT_BYTES,
            EXPECTED_EPIGENETIC_AUDIT_SHA256,
        ),
    )
    for rel, expected_bytes, expected_sha in pins:
        path = repo_root / rel
        if not path.is_file():
            errors.append(f"missing pinned artifact: {rel}")
            continue
        raw = path.read_bytes()
        if len(raw) != expected_bytes:
            errors.append(
                f"byte mismatch for {rel}: expected {expected_bytes}, got {len(raw)}"
            )
        actual_sha = ops.sha256_bytes(raw)
        if actual_sha != expected_sha:
            errors.append(
                f"sha256 mismatch for {rel}: expected {expected_sha}, got {actual_sha}"
            )

    fm_path = repo_root / EXPECTED_FOUNDATION_MODELS_REL
    bp_path = repo_root / "config" / "research-blueprints.json"
    if not fm_path.is_file():
        errors.append(f"missing catalog: {EXPECTED_FOUNDATION_MODELS_REL}")
    else:
        try:
            catalog = fmodels.load_catalog(
                fm_path,
                blueprints_path=bp_path if bp_path.is_file() else None,
            )
        except (OSError, fmodels.CatalogError, ValueError) as exc:
            errors.append(f"invalid {EXPECTED_FOUNDATION_MODELS_REL}: {exc}")
        else:
            if catalog.get("schema_version") != "regen-foundation-models/1":
                errors.append(
                    f"invalid schema_version in {EXPECTED_FOUNDATION_MODELS_REL}"
                )
            if not catalog.get("models"):
                errors.append(f"empty models list in {EXPECTED_FOUNDATION_MODELS_REL}")
            if catalog.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only":
                errors.append(
                    f"epistemic ceiling drift in {EXPECTED_FOUNDATION_MODELS_REL}"
                )
            if catalog.get("confirmatory_claim_allowed") is not False:
                errors.append(
                    f"confirmatory_claim_allowed must be False in {EXPECTED_FOUNDATION_MODELS_REL}"
                )
            if catalog.get("clinical_or_cosmetic_intervention_authorized") is not False:
                errors.append(
                    f"clinical_or_cosmetic_intervention_authorized must be False in {EXPECTED_FOUNDATION_MODELS_REL}"
                )
            if catalog.get("scientific_review") != "not_established_by_this_tool":
                errors.append(
                    f"scientific_review drift in {EXPECTED_FOUNDATION_MODELS_REL}"
                )
    return errors


def build_operations_contribution(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and strictly validate regen-workbench's operations-contribution/4 object."""
    scenario, scenario_sha = ops.load_scenario(scenario_path)
    totals = summarize_desk_catalog(repo_root=repo_root, catalog_path=catalog_path)
    fm_totals = summarize_foundation_models(repo_root=repo_root)

    declared_hallmarks = set(scenario["hallmarks"])
    omitted_hallmarks = sorted(declared_hallmarks - set(GROUNDED_HALLMARKS))

    capabilities = [
        {
            "capability_id": f"{REPO_NAME}:evidence-desk-agent",
            "performer_class": "software_agent",
            "skills": ["data_review_evidence", "scheduling_planning"],
            "site_ids": list(SOFTWARE_AGENT_SITES),
            "max_safety_class": "S0_software_only",
            "hours_per_week": EVIDENCE_DESK_AGENT_HOURS_PER_WEEK,
            "readiness": "software",
            "status": "declared_assumption",
            "source_ref": "tools/research_progress.py",
        },
    ]

    tasks = [
        {
            "task_id": f"{REPO_NAME}:desk-sha256-pin-verification",
            "title": (
                "Weekly Research Desk SHA-256 byte-pin, read-only foundation-model "
                f"catalog ({fm_totals['virtual_cell_models']} virtual-cell + "
                f"{fm_totals['provider_models']} providers, in_silico_or_synthetic_only), "
                f"and sibling handoff verification ({totals['bytes_verified_entry_count']}/"
                f"{totals['entry_count']} cards, {totals['artifacts_matched']}/"
                f"{totals['artifacts_declared']} pinned artifacts)"
            ),
            "zone_id": ZONE_ID,
            "site_ids": list(ACTIVE_CREWED_FIELD_TRANSIT_SITES),
            "required_skills": ["data_review_evidence"],
            "safety_class": "S0_software_only",
            "hours_per_week": DESK_VERIFICATION_TASK_HOURS_PER_WEEK,
            "status": "declared_assumption",
            "source_ref": "tools/research_progress.py",
            "longevity_hallmarks": list(GROUNDED_HALLMARKS),
        },
        {
            "task_id": f"{REPO_NAME}:evidence-desk-curation-governance",
            "title": (
                "Cross-study Research Desk evidence curation, epigenetic chromatin/"
                "necropsy safety & assay-denominator audit, and human owner S3 "
                "adjudication review"
            ),
            "zone_id": ZONE_ID,
            "site_ids": list(ACTIVE_CREWED_FIELD_TRANSIT_SITES),
            "required_skills": ["data_review_evidence"],
            "safety_class": "S3_crew_judgement_only",
            "hours_per_week": DESK_CURATION_GOVERNANCE_HOURS_PER_WEEK,
            "status": "declared_assumption",
            "source_ref": "tools/data/research-progress.json",
            "longevity_hallmarks": list(GROUNDED_HALLMARKS),
        },
    ]

    longevity_links = [
        {**link, "hallmarks": list(link["hallmarks"])}
        for link in GROUNDED_LONGEVITY_LINKS
    ]

    depth_counts = {
        "E1_in_vitro_or_correlative": sum(
            1
            for link in longevity_links
            if link["evidence_depth"] == "E1_in_vitro_or_correlative"
        ),
        "E2_target_engagement": sum(
            1
            for link in longevity_links
            if link["evidence_depth"] == "E2_target_engagement"
        ),
        "E3_in_vivo_model": sum(
            1
            for link in longevity_links
            if link["evidence_depth"] == "E3_in_vivo_model"
        ),
        "E4_human_or_lifespan": sum(
            1
            for link in longevity_links
            if link["evidence_depth"] == "E4_human_or_lifespan"
        ),
    }

    longevity_note = (
        f"Longevity links retain regen-workbench's exact {len(longevity_links)} strictly "
        f"literature_evidence_only records across {len(GROUNDED_HALLMARKS)}/12 "
        "hallmarks ("
        + ", ".join(GROUNDED_HALLMARKS)
        + f"): {depth_counts['E1_in_vitro_or_correlative']} E1_in_vitro_or_correlative, "
        f"{depth_counts['E2_target_engagement']} E2_target_engagement, "
        f"{depth_counts['E3_in_vivo_model']} E3_in_vivo_model, and "
        f"{depth_counts['E4_human_or_lifespan']} E4_human_or_lifespan claims, all "
        "carrying owner_review_status='pending', scientific_review="
        "not_established_by_this_tool, and confirmatory_claim_allowed=false, "
        "paired with a fail-closed non-authorizing owner-s3-adjudication-worksheet/1 "
        "at examples/settlement-006/owner-s3-worksheet.json. Settlement-006 Phase 2.1 "
        "adds studies/epigenetic-chromatin-safety-denominators-2026-12-02/ "
        "(locking epigenetic_alterations at E1_in_vitro_or_correlative with "
        "thin_evidence_flag=true; epigenetic clocks != functional rejuvenation; "
        "ATAC-seq chromatin accessibility, cell-identity retention, full-necropsy "
        "teratoma/dysplasia denominators citing Abad 2013 E0 PMID:24025773 and "
        "Ocampo 2016 PMID:27984723, and post-withdrawal functional durability) and "
        "config/foundation-models.json (7 virtual-cell foundation models including "
        "Google CellGemma E4B opt-in CLI adapter + 4 hosted structural providers; "
        "strictly in_silico_or_synthetic_only and intentionally excluded from "
        "empirical longevity_links so empirical hallmark counts are not inflated). "
        "Omitted hallmark(s) lacking dedicated completed empirical studies in "
        "regen-workbench ("
        + ", ".join(omitted_hallmarks)
        + ") remain excluded here and covered in active sibling repositories."
    )

    contribution = ops.canonicalize_contribution(
        {
            "schema": ops.CONTRIBUTION_SCHEMA,
            "scenario_id": scenario["scenario_id"],
            "scenario_sha256": scenario_sha,
            "repo": REPO_NAME,
            "zone_id": ZONE_ID,
            "generated_by": generated_by,
            "disclaimer": (
                "AI-assisted personal hobby and learning operations, epigenetic "
                "safety-denominator, and longevity contribution for regen-workbench "
                "(settlement-006, 14-active-repo portfolio, zone_id: medical-research, "
                "evidence_desk provider, primary tie-break policy "
                "prefer_non_humanoid_stationary_first). All weekly task hours, "
                "software-agent capacities, read-only virtual-cell foundation-model "
                "catalog entries (config/foundation-models.json, "
                "in_silico_or_synthetic_only), epigenetic safety denominators "
                "(studies/epigenetic-chromatin-safety-denominators-2026-12-02/), "
                "owner-S3 worksheet (examples/settlement-006/owner-s3-worksheet.json, "
                "authorizing=false), and 13 empirical longevity links are synthetic, "
                "illustrative, or literature-evidence-only records with "
                "owner_review_status='pending'. BG-001..015 remain UNRESOLVED, "
                "sustainability remains not_assessed, deep-space-ship stays in "
                "comparative_transit_ledger operations bookkeeping only with "
                "physical_flight_ready=false and habitability_assessed=false, "
                "scientific_review remains unrecorded_in_catalog / "
                "not_established_by_this_tool, and confirmatory_claim_allowed "
                "remains false. No new methods package is added inside "
                "regen-workbench, and no flight, clinical, therapeutic, cosmetic, "
                "regenerative, anti-aging, wet-lab protocol, habitation, life-support, "
                "agronomic, fabrication, or construction readiness is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": longevity_links,
            "longevity_note": longevity_note,
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
                "Sustainability remains not_assessed across all 9 settlement-006 sites and Research Desk artifacts.",
                (
                    "deep-space-ship remains in comparative_transit_ledger operations "
                    "bookkeeping via "
                    "habitat-resource-sandbox/examples/settlement-004/"
                    "deep-space-ship-ledgers-v2.json (5/5 synthetic physical ledgers) "
                    "with physical_flight_ready=false and habitability_assessed=false."
                ),
                (
                    "Research Desk SHA-256 byte verification and artifact availability "
                    f"({totals['available_entry_count']}/{totals['entry_count']} available, "
                    f"{totals['bytes_verified_entry_count']}/{totals['entry_count']} bytes_verified, "
                    f"{totals['artifacts_matched']}/{totals['artifacts_declared']} pinned artifacts; "
                    "tools/data/research-progress.json byte-untouched) do not establish "
                    "scientific_review (always unrecorded_in_catalog / "
                    "not_established_by_this_tool) or confirmatory claims "
                    "(confirmatory_claim_allowed=false)."
                ),
                (
                    "Read-only Research Desk virtual-cell & structural foundation-model "
                    f"catalog (config/foundation-models.json: {fm_totals['virtual_cell_models']} "
                    f"virtual-cell + {fm_totals['provider_models']} hosted providers; "
                    "opt-in CLI tools/regen_cellgemma.py; zero MCP/browser remote execution; "
                    "zero .env file reads) is strictly capped at in_silico_or_synthetic_only "
                    "with clinical_or_cosmetic_intervention_authorized=false and does not "
                    "inflate empirical hallmark counts."
                ),
                (
                    "epigenetic_alterations remains strictly locked at "
                    "E1_in_vitro_or_correlative (thin_evidence_flag=true; epigenetic "
                    "clocks != functional rejuvenation) per "
                    "studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json "
                    "requiring ATAC-seq chromatin accessibility, cell-identity retention, "
                    "full-necropsy teratoma/dysplasia denominators (Abad 2013 E0 "
                    "PMID:24025773; Ocampo 2016 PMID:27984723), and post-withdrawal "
                    "functional durability."
                ),
                (
                    "All 6 pruned settlement-004 repositories (open-perfusion-rig, "
                    "organoid-oxygen-lab, organoid-phenotyping, regen-benchmark-kit, "
                    "senescence-module-score, senolytic-likeness-screen) are recorded "
                    "read-only in scenario.retired_repos and dropped from live "
                    "dependencies; no new methods package is added to regen-workbench."
                ),
                (
                    "Cross-study evidence curation and owner S3 adjudication "
                    "(examples/settlement-006/owner-s3-worksheet.json, authorizing=false, "
                    "human_adjudication_required=true, agent_self_sign_forbidden=true) "
                    "remain S3_crew_judgement_only; regen-workbench:evidence-desk-agent "
                    "is bounded to S0_software_only verification and scheduling assistance "
                    "across all 9 sites."
                ),
                (
                    "All 13 empirical longevity_links are strictly literature_evidence_only "
                    "records with honest evidence_depth grades (9 E1, 1 E2, 3 E3, "
                    "0 E4_human_or_lifespan) and owner_review_status='pending'; no "
                    "clinical, therapeutic, cosmetic, regenerative, anti-aging, or "
                    "wet-lab protocol readiness is claimed."
                ),
            ],
            "dependencies": [
                {
                    "on_repo": "anagen",
                    "reason": (
                        "Active medical-research sibling providing a static hair-follicle "
                        "and tooth mini-organ regeneration research atlas and five-term "
                        "parity checklist (non-clinical, owner_review_status='pending') "
                        "complementing regen-workbench dental-regeneration, virtual-cell "
                        "catalog routing, and stem_cell_exhaustion evidence tracking."
                    ),
                },
                {
                    "on_repo": "artificial-womb-models",
                    "reason": (
                        "Active neonatal-support-research sibling with pinned dimensionless "
                        "support-interface consumer summary and receipt curated in "
                        "Research Desk card habitat-support-interface."
                    ),
                },
                {
                    "on_repo": "base-editing-evidence",
                    "reason": (
                        "Active gene-editing-evidence sibling providing pinned "
                        "denominator-coverage (editing-independent-unit-coverage) and "
                        "plant-agriculture boundary rollups plus the elevated active-"
                        "portfolio coverage-audit, verify-receipts, and export-desk-receipt "
                        "provenance anchor following retirement of regen-benchmark-kit."
                    ),
                },
                {
                    "on_repo": "bioprinting-workbench",
                    "reason": (
                        "Active bio-lab sibling providing settlement-desk-handoff/1 "
                        "packets, inert bioprinting custody receipts, and Sturm/Horvath/"
                        "Ocampo methylation-clock boundary audits aligned with "
                        "regen-workbench's virtual-cell spatial catalog (LUNA) and "
                        "epigenetic safety denominators."
                    ),
                },
                {
                    "on_repo": "geroscience-compound-atlas",
                    "reason": (
                        "Active medical-research sibling providing primary-source "
                        "hallmark dossiers (docs/hallmark-evidence-dossiers-2026-12-02/"
                        "DOSSIERS.json, 45 entries across 11 hallmarks, 0 E4, and "
                        "FETCH_RECEIPTS.json, 42 live PubMed XML receipts + PMC4076149), "
                        "compound-to-mechanism continuity audits, and Bemis-Murcko "
                        "scaffold-split evaluation continuity cross-referenced read-only "
                        "by regen-workbench denominator audits and virtual-cell negative controls."
                    ),
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": (
                        "Canonical settlement-006 scenario contract "
                        "(settlement-operations-scenario/4 across 9 sites, 14 active "
                        "repos, 6 read-only retired_repos, primary tie-break "
                        "prefer_non_humanoid_stationary_first, and owner-S3 worksheet "
                        "validation), crew capacity baseline for S3_crew_judgement_only "
                        "Research Desk governance review including earth-surface-rural-florida "
                        "and comparative_transit_ledger deep-space-ship."
                    ),
                },
                {
                    "on_repo": "iris-color-without-contacts",
                    "reason": (
                        "Active medical-research sibling providing settlement-desk-"
                        "handoff/1 packets and non-clinical paired-washout ocular "
                        "pharmacology receipts with non-pooled strata discipline "
                        "complemented by regen-workbench virtual-cell catalog routing."
                    ),
                },
                {
                    "on_repo": "rural-florida-agriculture",
                    "reason": (
                        "Active farm sibling providing terrestrial field-site context "
                        "(earth-surface-rural-florida) and cross-portfolio storm-"
                        "sequence and farm-boundary intake receipts audited read-only "
                        "by the Research Desk."
                    ),
                },
                {
                    "on_repo": "uniStemCourseSimulators",
                    "reason": (
                        "Active training-center sibling providing interactive STEM "
                        "and Geroscience curriculum simulators (curriculum_only) "
                        "aligned with shared literature citation-identifier tracking "
                        "and non-clinical methodological boundaries."
                    ),
                },
            ],
        }
    )

    errors = ops.validate_contribution(
        contribution,
        scenario,
        scenario_sha,
        repo_root=repo_root,
        raise_on_error=False,
    )
    if errors:
        raise ops.ContractError(
            "built invalid regen-workbench settlement-006 contribution: "
            + "; ".join(errors),
            errors=errors,
        )
    return contribution


def _pin_file(repo_root: Path, rel_path: str, note: str) -> dict[str, Any]:
    target = repo_root / rel_path
    if not target.is_file():
        raise ops.ContractError(f"missing worksheet receipt pin file: {rel_path}")
    raw = target.read_bytes()
    return {
        "path": rel_path,
        "bytes": len(raw),
        "sha256": ops.sha256_bytes(raw),
        "note": note,
    }


def build_owner_s3_worksheet(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    contribution: dict[str, Any] | None = None,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_WORKSHEET_GENERATED_BY,
) -> dict[str, Any]:
    """Build and strictly validate regen-workbench's owner-s3-adjudication-worksheet/1."""
    scenario, scenario_sha = ops.load_scenario(scenario_path)
    contrib = (
        build_operations_contribution(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        if contribution is None
        else contribution
    )
    contrib_bytes = ops.canonical_json_bytes(contrib)
    contrib_sha = ops.sha256_bytes(contrib_bytes)

    contrib_links_by_id = {link["link_id"]: link for link in contrib["longevity_links"]}
    if set(contrib_links_by_id) != set(WORKSHEET_LINK_SPECS):
        raise ops.ContractError(
            "WORKSHEET_LINK_SPECS keys must match GROUNDED_LONGEVITY_LINKS exactly"
        )

    worksheet_links: list[dict[str, Any]] = []
    for link_id in sorted(
        contrib_links_by_id, key=lambda lid: (WORKSHEET_LINK_SPECS[lid]["priority_rank"], lid)
    ):
        link = contrib_links_by_id[link_id]
        spec = WORKSHEET_LINK_SPECS[link_id]
        receipt_pins = [
            _pin_file(repo_root, rel_path, note)
            for rel_path, note in spec["receipt_paths"]
        ]
        worksheet_links.append(
            {
                "link_id": link_id,
                "repo": REPO_NAME,
                "hallmarks": list(link["hallmarks"]),
                "approach": link["approach"],
                "evidence_level": link["evidence_level"],
                "description": link["description"],
                "current_evidence_tier": link["evidence_depth"],
                "current_owner_review_status": "pending",
                "proposed_owner_decision": None,
                "reviewer_identity": None,
                "review_date_utc": None,
                "full_text_checked": False,
                "source_refs": list(spec["source_refs"]),
                "receipt_pins": receipt_pins,
                "falsification_criteria": list(spec["falsification_criteria"]),
                "claim_limits": list(spec["claim_limits"]),
                "open_questions": list(spec["open_questions"]),
                "adjudication_options": [
                    "reviewed_with_claim_limits",
                    "hold_pending_full_text_or_additional_controls",
                    "downgrade_evidence_tier",
                    "reject_or_retire_link",
                ],
                "priority_rank": spec["priority_rank"],
            }
        )

    by_tier: dict[str, int] = {}
    for item in worksheet_links:
        tier = item["current_evidence_tier"]
        by_tier[tier] = by_tier.get(tier, 0) + 1

    worksheet: dict[str, Any] = {
        "schema_version": ops.OWNER_S3_WORKSHEET_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "generated_by": generated_by,
        "authorizing": False,
        "human_adjudication_required": True,
        "agent_self_sign_forbidden": True,
        "source_contribution_path": "examples/settlement-006/operations-contribution.json",
        "source_contribution_sha256": contrib_sha,
        "source_contribution_bytes": len(contrib_bytes),
        "disclaimer": (
            "AI-assisted, non-authorizing owner-S3 adjudication worksheet for "
            "regen-workbench (settlement-006). Covers all 13 pending empirical "
            "longevity_links with verified local SHA-256 receipt_pins, source_refs, "
            "falsification_criteria, and claim_limits. Every human-authority field "
            "(proposed_owner_decision, reviewer_identity, review_date_utc) stays "
            "null and full_text_checked stays false; agents are strictly forbidden "
            "from self-signing or upgrading evidence tiers. Zero E4_human_or_lifespan "
            "claims exist, epigenetic_alterations remains locked at "
            "E1_in_vitro_or_correlative, and config/foundation-models.json remains "
            "in_silico_or_synthetic_only outside empirical hallmark adjudication."
        ),
        "instructions": (
            "Human owner S3 review workflow: (1) inspect the pinned source_refs and "
            "verify receipt_pins SHA-256 digests against local files; (2) review "
            "primary full texts independently before setting full_text_checked=true "
            "in a human-authored adjudication copy; (3) confirm or revise each "
            "evidence tier and claim_limits (never promoting epigenetic clocks or "
            "in_silico virtual-cell predictions to functional rejuvenation); and "
            "(4) record reviewer_identity and review_date_utc explicitly under human "
            "authority."
        ),
        "gates": [
            "authorizing=false, human_adjudication_required=true, agent_self_sign_forbidden=true.",
            "Zero E4_human_or_lifespan claims across all 13 pending empirical links.",
            "epigenetic_alterations stays locked at E1_in_vitro_or_correlative (thin_evidence_flag=true; Abad 2013 E0 teratoma and Ocampo 2016 progeria/abstract-only limits enforced).",
            "BG-001..015 remain UNRESOLVED; sustainability=not_assessed; physical_flight_ready=false; habitability_assessed=false.",
        ],
        "summary": {
            "total_pending_links": len(worksheet_links),
            "hallmarks_covered": len(GROUNDED_HALLMARKS),
            "e4_claimed_count": 0,
            "by_evidence_tier": dict(sorted(by_tier.items())),
        },
        "links": worksheet_links,
    }

    errors = ops.validate_owner_s3_worksheet(
        worksheet, repo_root=repo_root, raise_on_error=False
    )
    if errors:
        raise ops.ContractError(
            "built invalid regen-workbench owner-s3-worksheet: " + "; ".join(errors),
            errors=errors,
        )
    return worksheet


def _cmd_emit_contribution(args: argparse.Namespace) -> int:
    try:
        contribution = build_operations_contribution(
            scenario_path=Path(args.scenario),
            repo_root=Path(args.repo_root),
            catalog_path=Path(args.catalog) if args.catalog else None,
            generated_by=args.generated_by,
        )
        payload = ops.canonical_json_bytes(contribution)
        if args.out and args.out != "-":
            out_path = Path(args.out)
            ops._check_safe_output_path(out_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, "
                f"sha256={ops.sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError, ops.ContractError, fmodels.CatalogError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_emit_worksheet(args: argparse.Namespace) -> int:
    try:
        worksheet = build_owner_s3_worksheet(
            scenario_path=Path(args.scenario),
            repo_root=Path(args.repo_root),
            catalog_path=Path(args.catalog) if args.catalog else None,
            generated_by=args.generated_by,
        )
        payload = ops.canonical_json_bytes(worksheet)
        if args.out and args.out != "-":
            out_path = Path(args.out)
            ops._check_safe_output_path(out_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, "
                f"sha256={ops.sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError, ops.ContractError, fmodels.CatalogError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_emit_all(args: argparse.Namespace) -> int:
    try:
        scenario_path = Path(args.scenario)
        repo_root = Path(args.repo_root)
        catalog_path = Path(args.catalog) if args.catalog else None
        contribution = build_operations_contribution(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        c_payload = ops.canonical_json_bytes(contribution)
        c_out = Path(args.contribution_out)
        ops._check_safe_output_path(c_out)
        c_out.parent.mkdir(parents=True, exist_ok=True)
        c_out.write_bytes(c_payload)
        print(
            f"Wrote {c_out} ({len(c_payload)} bytes, sha256={ops.sha256_bytes(c_payload)})"
        )

        worksheet = build_owner_s3_worksheet(
            scenario_path=scenario_path,
            contribution=contribution,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        w_payload = ops.canonical_json_bytes(worksheet)
        w_out = Path(args.worksheet_out)
        ops._check_safe_output_path(w_out)
        w_out.parent.mkdir(parents=True, exist_ok=True)
        w_out.write_bytes(w_payload)
        print(
            f"Wrote {w_out} ({len(w_payload)} bytes, sha256={ops.sha256_bytes(w_payload)})"
        )
    except (OSError, ValueError, ops.ContractError, fmodels.CatalogError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        scenario, scenario_sha = ops.load_scenario(Path(args.scenario))
        obj, _ = ops.load_strict_json(Path(args.file))
    except (OSError, ops.ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    repo_root = Path(args.repo_root) if args.repo_root else None
    errors = ops.validate_contribution(
        obj, scenario, scenario_sha, repo_root=repo_root, raise_on_error=False
    )
    if errors:
        print(f"INVALID: {args.file}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: {args.file} (repo={obj['repo']}, zone={obj['zone_id']}, "
        f"tasks={len(obj['tasks'])}, capabilities={len(obj['capabilities'])}, "
        f"longevity_links={len(obj['longevity_links'])}, "
        f"dependencies={len(obj['dependencies'])})"
    )
    return 0


def _cmd_validate_worksheet(args: argparse.Namespace) -> int:
    try:
        obj, raw = ops.load_strict_json(Path(args.file))
    except (OSError, ops.ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    repo_root = Path(args.repo_root) if args.repo_root else None
    errors = ops.validate_owner_s3_worksheet(
        obj, repo_root=repo_root, raise_on_error=False
    )
    if errors:
        print(f"INVALID: {args.file}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: {args.file} (repo={obj['repo']}, links={len(obj['links'])}, "
        f"authorizing={obj['authorizing']}, bytes={len(raw)}, "
        f"sha256={ops.sha256_bytes(raw)})"
    )
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.file)
    worksheet_path = Path(args.worksheet)
    contract_path = Path(args.contract)
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None

    try:
        scenario_raw = scenario_path.read_bytes()
        contract_raw = contract_path.read_bytes()
        scenario, scenario_sha = ops.load_scenario(scenario_path)
        rebuilt_contrib = build_operations_contribution(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        rebuilt_contrib_raw = ops.canonical_json_bytes(rebuilt_contrib)
        committed_contrib, committed_contrib_raw = ops.load_strict_json(contrib_path)

        rebuilt_ws = build_owner_s3_worksheet(
            scenario_path=scenario_path,
            contribution=rebuilt_contrib,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        rebuilt_ws_raw = ops.canonical_json_bytes(rebuilt_ws)
        committed_ws, committed_ws_raw = ops.load_strict_json(worksheet_path)
    except (OSError, ValueError, ops.ContractError, fmodels.CatalogError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    pin_errors: list[str] = []
    if len(scenario_raw) != EXPECTED_SCENARIO_BYTES:
        pin_errors.append(
            f"scenario byte mismatch: expected {EXPECTED_SCENARIO_BYTES}, got {len(scenario_raw)}"
        )
    if scenario_sha != EXPECTED_SCENARIO_SHA256:
        pin_errors.append(
            f"scenario sha256 mismatch: expected {EXPECTED_SCENARIO_SHA256}, got {scenario_sha}"
        )
    if len(contract_raw) != EXPECTED_VENDORED_CONTRACT_BYTES:
        pin_errors.append(
            "vendored contract byte mismatch: "
            f"expected {EXPECTED_VENDORED_CONTRACT_BYTES}, got {len(contract_raw)}"
        )
    contract_sha = ops.sha256_bytes(contract_raw)
    if contract_sha != EXPECTED_VENDORED_CONTRACT_SHA256:
        pin_errors.append(
            "vendored contract sha256 mismatch: "
            f"expected {EXPECTED_VENDORED_CONTRACT_SHA256}, got {contract_sha}"
        )
    pin_errors.extend(verify_local_study_pins(repo_root=repo_root))
    if pin_errors:
        print("PIN ERROR:", file=sys.stderr)
        for err in pin_errors:
            print(f"- {err}", file=sys.stderr)
        return 2

    if rebuilt_contrib_raw != committed_contrib_raw:
        print(
            f"DRIFT: {contrib_path} differs from re-emitted bytes "
            f"(committed={ops.sha256_bytes(committed_contrib_raw)}, "
            f"rebuilt={ops.sha256_bytes(rebuilt_contrib_raw)})",
            file=sys.stderr,
        )
        return 2

    if rebuilt_ws_raw != committed_ws_raw:
        print(
            f"DRIFT: {worksheet_path} differs from re-emitted bytes "
            f"(committed={ops.sha256_bytes(committed_ws_raw)}, "
            f"rebuilt={ops.sha256_bytes(rebuilt_ws_raw)})",
            file=sys.stderr,
        )
        return 2

    c_errors = ops.validate_contribution(
        committed_contrib, scenario, scenario_sha, repo_root=repo_root, raise_on_error=False
    )
    if c_errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in c_errors:
            print(f"- {err}", file=sys.stderr)
        return 2

    w_errors = ops.validate_owner_s3_worksheet(
        committed_ws, repo_root=repo_root, raise_on_error=False
    )
    if w_errors:
        print(f"INVALID: {worksheet_path}", file=sys.stderr)
        for err in w_errors:
            print(f"- {err}", file=sys.stderr)
        return 2

    contrib_ids = {l["link_id"] for l in committed_contrib["longevity_links"]}
    ws_ids = {l["link_id"] for l in committed_ws["links"]}
    if contrib_ids != ws_ids:
        print("MISMATCH: worksheet links do not match contribution longevity_links", file=sys.stderr)
        return 2

    print(
        f"OK: scenario={scenario_sha[:12]} ({len(scenario_raw)} B), "
        f"contribution={ops.sha256_bytes(committed_contrib_raw)[:12]} "
        f"({len(committed_contrib_raw)} B, links={len(committed_contrib['longevity_links'])}, "
        f"deps={len(committed_contrib['dependencies'])}), "
        f"worksheet={ops.sha256_bytes(committed_ws_raw)[:12]} "
        f"({len(committed_ws_raw)} B, pending={len(committed_ws['links'])}, "
        f"authorizing={committed_ws['authorizing']})"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Emit and verify regen-workbench's settlement-006 operations-contribution/4 "
            "and non-authorizing owner-s3-adjudication-worksheet/1 artifacts."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit-settlement-006",
        help="Emit regen-workbench operations-contribution/4 JSON.",
    )
    p_emit.add_argument("--out", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_emit.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_emit.add_argument("--repo-root", default=str(ROOT))
    p_emit.add_argument("--catalog", default=None)
    p_emit.add_argument("--generated-by", default=DEFAULT_GENERATED_BY)
    p_emit.set_defaults(func=_cmd_emit_contribution)

    p_ws = sub.add_parser(
        "emit-owner-s3-worksheet",
        help="Emit regen-workbench owner-s3-adjudication-worksheet/1 JSON.",
    )
    p_ws.add_argument("--out", default=str(DEFAULT_WORKSHEET_PATH))
    p_ws.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_ws.add_argument("--repo-root", default=str(ROOT))
    p_ws.add_argument("--catalog", default=None)
    p_ws.add_argument("--generated-by", default=DEFAULT_WORKSHEET_GENERATED_BY)
    p_ws.set_defaults(func=_cmd_emit_worksheet)

    p_all = sub.add_parser(
        "emit-all",
        help="Emit both operations-contribution/4 and owner-s3-worksheet.json.",
    )
    p_all.add_argument("--contribution-out", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_all.add_argument("--worksheet-out", default=str(DEFAULT_WORKSHEET_PATH))
    p_all.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_all.add_argument("--repo-root", default=str(ROOT))
    p_all.add_argument("--catalog", default=None)
    p_all.set_defaults(func=_cmd_emit_all)

    p_val = sub.add_parser("validate", help="Validate an operations-contribution/4 file.")
    p_val.add_argument("file", nargs="?", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_val.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_val.add_argument("--repo-root", default=str(ROOT))
    p_val.set_defaults(func=_cmd_validate)

    p_vws = sub.add_parser(
        "validate-worksheet", help="Validate an owner-s3-adjudication-worksheet/1 file."
    )
    p_vws.add_argument("file", nargs="?", default=str(DEFAULT_WORKSHEET_PATH))
    p_vws.add_argument("--repo-root", default=str(ROOT))
    p_vws.set_defaults(func=_cmd_validate_worksheet)

    p_chk = sub.add_parser(
        "check",
        help="Verify byte-exact contribution, owner-S3 worksheet, vendored pins, and study pins.",
    )
    p_chk.add_argument("--file", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_chk.add_argument("--worksheet", default=str(DEFAULT_WORKSHEET_PATH))
    p_chk.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_chk.add_argument("--contract", default=str(VENDORED_CONTRACT_PATH))
    p_chk.add_argument("--repo-root", default=str(ROOT))
    p_chk.add_argument("--catalog", default=None)
    p_chk.set_defaults(func=_cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
