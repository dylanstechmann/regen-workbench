#!/usr/bin/env python3
"""Synthetic settlement-007 operations, empirical longevity & virtual-cell hook emitter for regen-workbench.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``), the read-only virtual-cell and
structural foundation-model catalog (``config/foundation-models.json``), the
additive virtual-cell adapter registry (``config/virtual-cell-adapters.json``),
the offline dry-run fixtures under ``examples/virtual_cells/``, the frozen
study denominator audits, and the vendored canonical
``settlement-operations-scenario/5`` contract
(``examples/settlement-007/scenario.json``) via the vendored
``tools/settlement_007_contract.py`` validator to emit and verify:

``examples/settlement-007/operations-contribution.json``
(``operations-contribution/5``, ``repo: "regen-workbench"``,
``zone_id: "medical-research"``), retaining regen-workbench's exact 13 pending
empirical ``longevity_links`` (9 ``E1``, 1 ``E2``, 3 ``E3``, 0
``E4_human_or_lifespan``, ``epigenetic_alterations`` locked at
``E1_in_vitro_or_correlative``) alongside Contract v5's optional
``virtual_cell_tool_hooks`` array covering all 9 validatable adapter families
(``arc-stack``, ``arc-state-se``, ``arc-state-st``, ``bionemo-nim``,
``c2s-scale``, ``cellgemma``, ``luna``, ``omtx``, ``tahoe-x1``) with every hook
strictly capped at ``in_silico_or_synthetic_only``,
``adapter_status: "offline_dry_run_fixture"``,
``wet_lab_validation_required: true``, and
``clinical_or_therapeutic_authorized: false``.

All weekly task hours, software-agent capacities, virtual-cell adapter hooks,
and longevity links are synthetic, illustrative, or literature-evidence-only
records. ``BG-001..015`` remain UNRESOLVED, ``sustainability`` remains
``not_assessed``, ``deep-space-ship`` stays in ``comparative_transit_ledger``
bookkeeping with ``physical_flight_ready=false`` and
``habitability_assessed=false``, ``scientific_review`` remains
``unrecorded_in_catalog`` / ``not_established_by_this_tool``,
``confirmatory_claim_allowed`` remains ``false``, and virtual-cell adapters
never elevate or count toward empirical ``E1-E4`` ``longevity_links``.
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
import regen_virtual_cells as rvc  # noqa: E402
import research_progress as progress  # noqa: E402
import settlement_007_contract as ops  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-007" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = (
    ROOT / "examples" / "settlement-007" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = TOOLS_DIR / "settlement_007_contract.py"

EXPECTED_SCENARIO_SHA256 = (
    "c116fd948ed6bd31aa4b4f4145330ab20ae06b77cb656273a021050c145ab475"
)
EXPECTED_SCENARIO_BYTES = 16908
EXPECTED_VENDORED_CONTRACT_SHA256 = (
    "90c3245a41067833281c309ffb885be0e30c7be7a5256885f92b5f444c2f511e"
)
EXPECTED_VENDORED_CONTRACT_BYTES = 107744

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
EXPECTED_ADAPTER_REGISTRY_REL = (
    "config/virtual-cell-adapters.json"
)

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_007_contribution.py emit "
    "--out examples/settlement-007/operations-contribution.json"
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
# 3 E3_in_vivo_model, 0 E4_human_or_lifespan). Virtual-cell tool hooks remain
# strictly in_silico_or_synthetic_only and do NOT inflate empirical link counts.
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

# All 9 validatable virtual-cell & hosted bio adapter families in regen-workbench
# (sorted by hook_id). Each maps to its primary offline dry-run fixture under
# examples/virtual_cells/ and its foundation-model catalog ID for modality lookup.
VIRTUAL_CELL_HOOK_SPECS: tuple[dict[str, str], ...] = (
    {
        "hook_id": "regen-workbench:vc-arc-stack",
        "model_family": "arc-stack",
        "foundation_model_id": "arc-stack",
        "source_ref": "examples/virtual_cells/arc-stack-ameloblast-niche.json",
        "notes": (
            "Arc Institute Stack (Stack-Large-Aligned; schema arc-stack-request/1; "
            "opt-in CLI regen vc validate/predict --adapter arc-stack) dry-run "
            "tabular ICL fixture anchored to GSE307437 WTC-11 DLX3-KO ameloblast "
            "organoid 11-gene audit with label-shuffled prompt null, clone-vs-donor "
            "holdout, and pseudobulk baselines; Arc Non-Commercial License review "
            "required; strictly in_silico_or_synthetic_only and excluded from "
            "empirical E1-E4 longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-arc-state-se",
        "model_family": "arc-state-se",
        "foundation_model_id": "arc-state-se",
        "source_ref": "examples/virtual_cells/arc-state-se-gingival-batch.json",
        "notes": (
            "Arc Institute State SE (arcinstitute/SE-600M; schema "
            "arc-state-se-request/1; opt-in CLI regen vc validate/predict "
            "--adapter arc-state-se) dry-run batch-embedding fixture anchored to "
            "GSE164241 (13 healthy / 5 periodontitis donors) and GSE173078 gingival "
            "cohorts with linear-PCA/HVG, Cell Ranger chemistry, and cross-cohort "
            "sign concordance controls; Arc Non-Commercial License review required; "
            "strictly in_silico_or_synthetic_only and excluded from empirical "
            "E1-E4 longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-arc-state-st",
        "model_family": "arc-state-st",
        "foundation_model_id": "arc-state-st",
        "source_ref": "examples/virtual_cells/arc-state-st-dental-pdl.json",
        "notes": (
            "Arc Institute State ST (arcinstitute/ST-Tahoe; schema "
            "arc-state-st-request/1; opt-in CLI regen vc validate/predict "
            "--adapter arc-state-st) dry-run cell-set perturbation transition "
            "fixture anchored to PRJDB39888 HPS0381 iPS-PDL differentiation with "
            "non-targeting vehicle, linear-PCA/HVG, and GSE164241 inflammatory "
            "specificity controls; Arc Non-Commercial License review required; "
            "strictly in_silico_or_synthetic_only and excluded from empirical "
            "E1-E4 longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-bionemo-nim",
        "model_family": "bionemo-nim",
        "foundation_model_id": "nvidia-openfold3",
        "source_ref": "examples/virtual_cells/bionemo-nim-preflight.json",
        "notes": (
            "NVIDIA BioNeMo NIM unified structural and virtual-cell watch preflight "
            "(openfold/openfold3 and mit/boltz2 companion CLIs regen fold-nvidia / "
            "regen boltz2; schema bionemo-nim-request/1; HTTPS-only opt-in CLI "
            "regen vc validate/predict --adapter bionemo-nim) enforcing PDB/AFDB "
            "fetch-first, RMSD, and inactive-ligand controls; NVIDIA NIM terms "
            "review required; strictly in_silico_or_synthetic_only and excluded "
            "from empirical E1-E4 longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-c2s-scale",
        "model_family": "c2s-scale",
        "foundation_model_id": "c2s-scale",
        "source_ref": "examples/virtual_cells/c2s-scale-senescence-sentence.json",
        "notes": (
            "van Dijk Lab C2S-Scale (C2S-Scale-Gemma-2-2B / 27B / Pythia-1b-pt; "
            "schema c2s-scale-request/1; opt-in CLI regen vc validate/predict "
            "--adapter c2s-scale) dry-run cell-sentence LLM fixture anchored to "
            "GSE164241 testing Fridman arrest (CDKN1A/CDKN2A) vs non-senescent "
            "SenMayo overlap (CCL2/CXCL8/IL6) with gene-rank-shuffled null; "
            "Gemma/CC-BY-4.0 license review required; strictly "
            "in_silico_or_synthetic_only and excluded from empirical E1-E4 "
            "longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-cellgemma",
        "model_family": "cellgemma",
        "foundation_model_id": "cellgemma-e4b",
        "source_ref": "examples/virtual_cells/cellgemma-dental-ipspdl-screen.json",
        "notes": (
            "Google CellGemma E4B (google/cellgemma-e4b; schema "
            "cellgemma-perturbation-request/1; opt-in CLI regen cellgemma / "
            "regen vc validate --adapter cellgemma) dry-run perturbation screen "
            "anchored to PRJDB39888/GSE306722 iPS-PDL markers (companion fixtures: "
            "examples/virtual_cells/cellgemma-mptr-fibroblast-safety.json and "
            "examples/cellgemma-senescence-gingival-screen.json) with GSE164241 "
            "inflammatory and vehicle controls; strictly "
            "in_silico_or_synthetic_only and excluded from empirical E1-E4 "
            "longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-luna",
        "model_family": "luna",
        "foundation_model_id": "luna-epfl",
        "source_ref": "examples/virtual_cells/luna-periodontal-niche-3d.json",
        "notes": (
            "EPFL MLBio LUNA 2D/3D spatial diffusion adapter (mlbio-epfl/LUNA; "
            "schema luna-spatial-request/1; opt-in CLI regen vc validate/predict "
            "--adapter luna) dry-run 3D periodontal niche fixture anchored to "
            "GSE306722 with spatial-coordinate permutation null, held-out "
            "MERFISH/Visium section checks, and histology non-substitution rule; "
            "EPFL weight-card license review required; strictly "
            "in_silico_or_synthetic_only and excluded from empirical E1-E4 "
            "longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-omtx",
        "model_family": "omtx",
        "foundation_model_id": "omtx-hosted-bio",
        "source_ref": "examples/virtual_cells/omtx-mtor-lula-screen.json",
        "notes": (
            "OMTX hosted bio API adapter (omtx.ai /v2/hub/lula-2/start + bounded "
            "async poll; schema omtx-screen-request/1; HTTPS-only opt-in CLI "
            "regen omtx / regen vc validate --adapter omtx) dry-run mTOR FRB "
            "(CHEMBL2842) screen with PAINS filter and Bemis-Murcko scaffold-split "
            "CHEMBL575929/aspirin controls; OMTX commercial terms review required; "
            "strictly in_silico_or_synthetic_only and excluded from empirical "
            "E1-E4 longevity_links."
        ),
    },
    {
        "hook_id": "regen-workbench:vc-tahoe-x1",
        "model_family": "tahoe-x1",
        "foundation_model_id": "tahoe-x1",
        "source_ref": "examples/virtual_cells/tahoe-x1-geroscience-panel.json",
        "notes": (
            "Tahoe-x1 drug-perturbed single-cell transformer (tahoebio/Tahoe-x1 "
            "Tx1-70M/1B/3B; schema tahoe-x1-request/1; opt-in CLI regen vc "
            "validate/predict --adapter tahoe-x1) dry-run geroscience compound "
            "panel (MTOR/BCL2/SRC/PRKAA1) with Bemis-Murcko scaffold-split "
            "CHEMBL575929, DMSO vehicle, and primary non-cancer human cell "
            "controls; Apache-2.0 license review required; strictly "
            "in_silico_or_synthetic_only and excluded from empirical E1-E4 "
            "longevity_links."
        ),
    },
)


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


def summarize_foundation_models(repo_root: Path = ROOT) -> dict[str, Any]:
    """Read and validate config/foundation-models.json offline.

    Retains the frozen settlement-006/007 (2026-12-02) baseline counts from the
    SHA-256-pinned ``studies/virtual-cell-tool-ecosystem-2026-12-02/catalog_snapshot.json``
    when present (while validating the live catalog and returning live
    ``by_id`` entries) so additive post-settlement-007 models do not mutate
    the historical settlement-007 contribution JSON.
    """
    doc = fmodels.load_catalog(
        repo_root / "config" / "foundation-models.json",
        blueprints_path=repo_root / "config" / "research-blueprints.json",
    )
    live_models = doc["models"]
    live_by_id = {m["id"]: m for m in live_models}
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
        missing = sorted(snap_ids - set(live_by_id))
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
        "live_total_models": len(live_models),
        "by_id": live_by_id,
    }


def build_virtual_cell_tool_hooks(repo_root: Path = ROOT) -> list[dict[str, Any]]:
    """Build and offline-validate all 9 Contract v5 virtual_cell_tool_hooks."""
    fm_summary = summarize_foundation_models(repo_root=repo_root)
    fm_by_id: dict[str, dict[str, Any]] = fm_summary["by_id"]

    registry = rvc.load_adapter_registry(
        repo_root / EXPECTED_ADAPTER_REGISTRY_REL,
        catalog_path=repo_root / EXPECTED_FOUNDATION_MODELS_REL,
    )
    fixtures_by_adapter: dict[str, set[str]] = {}
    for entry in registry["adapters"]:
        fixtures_by_adapter.setdefault(entry["adapter_id"], set()).update(
            entry["dry_run_fixtures"]
        )

    expected_families = set(rvc.ALL_VALIDATABLE_ADAPTERS)
    spec_families = {spec["model_family"] for spec in VIRTUAL_CELL_HOOK_SPECS}
    if spec_families != expected_families:
        raise ops.ContractError(
            "VIRTUAL_CELL_HOOK_SPECS model families do not match regen_virtual_cells "
            f"ALL_VALIDATABLE_ADAPTERS: expected {sorted(expected_families)}, "
            f"got {sorted(spec_families)}"
        )

    hooks: list[dict[str, Any]] = []
    for spec in VIRTUAL_CELL_HOOK_SPECS:
        adapter_id = spec["model_family"]
        fm_id = spec["foundation_model_id"]
        source_ref = spec["source_ref"]

        if fm_id not in fm_by_id:
            raise ops.ContractError(
                f"virtual_cell_tool_hooks spec {spec['hook_id']!r} references "
                f"unknown foundation_model_id {fm_id!r}"
            )
        if source_ref not in fixtures_by_adapter.get(adapter_id, set()):
            raise ops.ContractError(
                f"virtual_cell_tool_hooks spec {spec['hook_id']!r} source_ref "
                f"{source_ref!r} is not registered under adapter {adapter_id!r} in "
                f"{EXPECTED_ADAPTER_REGISTRY_REL}"
            )

        fixture_path = repo_root / source_ref
        if not fixture_path.is_file():
            raise ops.ContractError(
                f"missing virtual-cell dry-run fixture: {source_ref}"
            )
        val_summary = rvc.validate_file(adapter_id, fixture_path)
        if val_summary.get("status") != "valid":
            raise ops.ContractError(
                f"fixture {source_ref!r} failed offline validation for adapter {adapter_id!r}"
            )
        if val_summary.get("evidence_tier") != ops.VIRTUAL_CELL_EVIDENCE_DEPTH_CAP:
            raise ops.ContractError(
                f"fixture {source_ref!r} returned unexpected evidence_tier "
                f"{val_summary.get('evidence_tier')!r}"
            )

        modality = fm_by_id[fm_id]["modality"]
        hooks.append(
            {
                "hook_id": spec["hook_id"],
                "model_family": adapter_id,
                "modality": modality,
                "adapter_status": "offline_dry_run_fixture",
                "evidence_depth_cap": ops.VIRTUAL_CELL_EVIDENCE_DEPTH_CAP,
                "wet_lab_validation_required": True,
                "clinical_or_therapeutic_authorized": False,
                "source_ref": source_ref,
                "notes": spec["notes"],
            }
        )

    hooks.sort(key=lambda item: item["hook_id"])
    return hooks


def verify_local_study_pins(repo_root: Path = ROOT) -> list[str]:
    """Verify byte sizes/SHA-256 of frozen study artifacts and structure of live catalogs."""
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
    reg_path = repo_root / EXPECTED_ADAPTER_REGISTRY_REL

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

    if not reg_path.is_file():
        errors.append(f"missing adapter registry: {EXPECTED_ADAPTER_REGISTRY_REL}")
    else:
        try:
            registry = rvc.load_adapter_registry(
                reg_path,
                catalog_path=fm_path if fm_path.is_file() else None,
            )
        except (OSError, ValueError) as exc:
            errors.append(f"invalid {EXPECTED_ADAPTER_REGISTRY_REL}: {exc}")
        else:
            if registry.get("schema_version") != "regen-virtual-cell-adapters/1":
                errors.append(
                    f"invalid schema_version in {EXPECTED_ADAPTER_REGISTRY_REL}"
                )
            if not registry.get("adapters"):
                errors.append(f"empty adapters list in {EXPECTED_ADAPTER_REGISTRY_REL}")
            if registry.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only":
                errors.append(
                    f"epistemic ceiling drift in {EXPECTED_ADAPTER_REGISTRY_REL}"
                )
            if registry.get("confirmatory_claim_allowed") is not False:
                errors.append(
                    f"confirmatory_claim_allowed must be False in {EXPECTED_ADAPTER_REGISTRY_REL}"
                )
            if registry.get("clinical_or_cosmetic_intervention_authorized") is not False:
                errors.append(
                    f"clinical_or_cosmetic_intervention_authorized must be False in {EXPECTED_ADAPTER_REGISTRY_REL}"
                )
            if registry.get("scientific_review") != "not_established_by_this_tool":
                errors.append(
                    f"scientific_review drift in {EXPECTED_ADAPTER_REGISTRY_REL}"
                )
    return errors


def verify_hook_fixtures(
    contribution: dict[str, Any], repo_root: Path = ROOT
) -> list[str]:
    """Verify every virtual_cell_tool_hooks[].source_ref passes regen vc validate offline."""
    errors: list[str] = []
    hooks = contribution.get("virtual_cell_tool_hooks")
    if not isinstance(hooks, list):
        return ["contribution missing virtual_cell_tool_hooks list"]

    seen_families: set[str] = set()
    for idx, hook in enumerate(hooks):
        adapter_id = hook.get("model_family")
        source_ref = hook.get("source_ref")
        if not isinstance(adapter_id, str) or adapter_id not in rvc.ALL_VALIDATABLE_ADAPTERS:
            errors.append(
                f"virtual_cell_tool_hooks[{idx}].model_family {adapter_id!r} is not a "
                "validatable regen-workbench adapter"
            )
            continue
        seen_families.add(adapter_id)
        if not isinstance(source_ref, str) or not source_ref.startswith("examples/virtual_cells/"):
            errors.append(
                f"virtual_cell_tool_hooks[{idx}].source_ref {source_ref!r} must reside "
                "under examples/virtual_cells/"
            )
            continue
        fixture_path = repo_root / source_ref
        if not fixture_path.is_file():
            errors.append(
                f"virtual_cell_tool_hooks[{idx}].source_ref missing on disk: {source_ref}"
            )
            continue
        try:
            summary = rvc.validate_file(adapter_id, fixture_path)
        except Exception as exc:
            errors.append(
                f"virtual_cell_tool_hooks[{idx}] ({adapter_id}) failed regen vc validate "
                f"for {source_ref}: {exc}"
            )
            continue
        if summary.get("status") != "valid":
            errors.append(
                f"virtual_cell_tool_hooks[{idx}] ({adapter_id}) returned non-valid status"
            )
        if summary.get("evidence_tier") != ops.VIRTUAL_CELL_EVIDENCE_DEPTH_CAP:
            errors.append(
                f"virtual_cell_tool_hooks[{idx}] ({adapter_id}) evidence_tier "
                f"{summary.get('evidence_tier')!r} != {ops.VIRTUAL_CELL_EVIDENCE_DEPTH_CAP!r}"
            )

    missing_families = sorted(set(rvc.ALL_VALIDATABLE_ADAPTERS) - seen_families)
    if missing_families:
        errors.append(
            "virtual_cell_tool_hooks missing adapter families: "
            + ", ".join(missing_families)
        )
    return errors


def build_operations_contribution(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and strictly validate regen-workbench's operations-contribution/5 object."""
    scenario, scenario_sha = ops.load_scenario(scenario_path)
    totals = summarize_desk_catalog(repo_root=repo_root, catalog_path=catalog_path)
    fm_totals = summarize_foundation_models(repo_root=repo_root)
    vc_hooks = build_virtual_cell_tool_hooks(repo_root=repo_root)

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
                f"{fm_totals['provider_models']} providers), {len(vc_hooks)} offline "
                "virtual-cell adapter dry-run hooks (in_silico_or_synthetic_only), "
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
                "necropsy safety & assay-denominator audit, virtual-cell negative-control "
                "boundary verification, and human owner S3 adjudication review"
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
        "paired with the standing fail-closed non-authorizing "
        "owner-s3-adjudication-worksheet/1 at "
        "examples/settlement-006/owner-s3-worksheet.json. epigenetic_alterations "
        "remains strictly locked at E1_in_vitro_or_correlative "
        "(thin_evidence_flag=true; epigenetic clocks != functional rejuvenation) "
        "per studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json. "
        f"Settlement-007 populates Contract v5's separate {len(vc_hooks)}-entry "
        "virtual_cell_tool_hooks catalog (config/virtual-cell-adapters.json and "
        "examples/virtual_cells/; cellgemma, arc-state-st, arc-state-se, "
        "arc-stack, tahoe-x1, luna, c2s-scale, omtx, bionemo-nim) strictly capped "
        "at in_silico_or_synthetic_only with wet_lab_validation_required=true and "
        "clinical_or_therapeutic_authorized=false; virtual-cell adapter hooks "
        "never elevate or count toward empirical E1-E4 longevity_links. Omitted "
        "hallmark(s) lacking dedicated completed empirical studies in "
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
                "AI-assisted personal hobby and learning operations, empirical "
                "longevity-evidence, and virtual-cell adapter hook contribution for "
                "regen-workbench (settlement-007, 14-active-repo portfolio, "
                "zone_id: medical-research, evidence_desk provider, primary "
                "tie-break policy prefer_non_humanoid_stationary_first). All weekly "
                "task hours, software-agent capacities, read-only foundation-model "
                "catalog entries (config/foundation-models.json), 9 offline "
                "virtual_cell_tool_hooks (config/virtual-cell-adapters.json and "
                "examples/virtual_cells/, strictly in_silico_or_synthetic_only, "
                "wet_lab_validation_required=true, "
                "clinical_or_therapeutic_authorized=false), epigenetic safety "
                "denominators (studies/epigenetic-chromatin-safety-denominators-2026-12-02/), "
                "and 13 empirical longevity links are synthetic, illustrative, or "
                "literature-evidence-only records with owner_review_status='pending' "
                "and zero E4_human_or_lifespan claims. BG-001..015 remain UNRESOLVED, "
                "sustainability remains not_assessed, deep-space-ship stays in "
                "comparative_transit_ledger operations bookkeeping only with "
                "physical_flight_ready=false and habitability_assessed=false, "
                "scientific_review remains unrecorded_in_catalog / "
                "not_established_by_this_tool, and confirmatory_claim_allowed "
                "remains false. No flight, clinical, therapeutic, cosmetic, "
                "regenerative, anti-aging, wet-lab protocol, habitation, "
                "life-support, agronomic, fabrication, or construction readiness "
                "is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": longevity_links,
            "longevity_note": longevity_note,
            "virtual_cell_tool_hooks": vc_hooks,
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
                "Sustainability remains not_assessed across all 9 settlement-007 sites and Research Desk artifacts.",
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
                    f"All {len(vc_hooks)} virtual_cell_tool_hooks "
                    "(config/virtual-cell-adapters.json and examples/virtual_cells/; "
                    "opt-in CLI tools/regen_virtual_cells.py & tools/regen_cellgemma.py; "
                    "zero MCP/Desk browser remote execution; zero .env file reads; "
                    "HTTPS-only for OMTX and BioNeMo NIM) carry "
                    "adapter_status='offline_dry_run_fixture', "
                    "evidence_depth_cap='in_silico_or_synthetic_only', "
                    "wet_lab_validation_required=true, and "
                    "clinical_or_therapeutic_authorized=false, and NEVER elevate or "
                    "count toward empirical E1-E4 longevity_links."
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
                    "dependencies."
                ),
                (
                    "Cross-study evidence curation and owner S3 adjudication "
                    "(standing frozen worksheet "
                    "examples/settlement-006/owner-s3-worksheet.json, authorizing=false, "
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
                        "adapter hooks, and stem_cell_exhaustion evidence tracking."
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
                        "regen-workbench's LUNA spatial virtual-cell hook and epigenetic "
                        "safety denominators."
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
                        "by regen-workbench denominator audits and Tahoe-x1/OMTX "
                        "virtual-cell negative controls."
                    ),
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": (
                        "Canonical settlement-007 scenario contract "
                        "(settlement-operations-scenario/5 across 9 sites, 14 active "
                        "repos, 6 read-only retired_repos, primary tie-break "
                        "prefer_non_humanoid_stationary_first, optional "
                        "virtual_cell_tool_hooks validation, and owner-S3 worksheet "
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
                        "complemented by regen-workbench virtual-cell adapter hooks."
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
            "built invalid regen-workbench settlement-007 contribution: "
            + "; ".join(errors),
            errors=errors,
        )
    return contribution


def _cmd_emit(args: argparse.Namespace) -> int:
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
    hooks = obj.get("virtual_cell_tool_hooks", [])
    print(
        f"OK: {args.file} (repo={obj['repo']}, zone={obj['zone_id']}, "
        f"tasks={len(obj['tasks'])}, capabilities={len(obj['capabilities'])}, "
        f"longevity_links={len(obj['longevity_links'])}, "
        f"virtual_cell_tool_hooks={len(hooks)}, "
        f"dependencies={len(obj['dependencies'])})"
    )
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.file)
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

    c_errors = ops.validate_contribution(
        committed_contrib,
        scenario,
        scenario_sha,
        repo_root=repo_root,
        raise_on_error=False,
    )
    if c_errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in c_errors:
            print(f"- {err}", file=sys.stderr)
        return 2

    hook_errors = verify_hook_fixtures(committed_contrib, repo_root=repo_root)
    if hook_errors:
        print(f"HOOK VALIDATION ERROR: {contrib_path}", file=sys.stderr)
        for err in hook_errors:
            print(f"- {err}", file=sys.stderr)
        return 2

    hooks = committed_contrib.get("virtual_cell_tool_hooks", [])
    print(
        f"OK: scenario={scenario_sha[:12]} ({len(scenario_raw)} B), "
        f"contribution={ops.sha256_bytes(committed_contrib_raw)[:12]} "
        f"({len(committed_contrib_raw)} B, links={len(committed_contrib['longevity_links'])}, "
        f"virtual_cell_tool_hooks={len(hooks)}, "
        f"deps={len(committed_contrib['dependencies'])})"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Emit and verify regen-workbench's settlement-007 operations-contribution/5 "
            "artifact with 13 pending empirical longevity_links and 9 offline "
            "virtual_cell_tool_hooks."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit",
        aliases=["emit-settlement-007"],
        help="Emit regen-workbench operations-contribution/5 JSON.",
    )
    p_emit.add_argument("--out", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_emit.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_emit.add_argument("--repo-root", default=str(ROOT))
    p_emit.add_argument("--catalog", default=None)
    p_emit.add_argument("--generated-by", default=DEFAULT_GENERATED_BY)
    p_emit.set_defaults(func=_cmd_emit)

    p_val = sub.add_parser(
        "validate", help="Validate an operations-contribution/5 file."
    )
    p_val.add_argument("file", nargs="?", default=str(DEFAULT_CONTRIBUTION_PATH))
    p_val.add_argument("--scenario", default=str(DEFAULT_SCENARIO_PATH))
    p_val.add_argument("--repo-root", default=str(ROOT))
    p_val.set_defaults(func=_cmd_validate)

    p_chk = sub.add_parser(
        "check",
        help=(
            "Verify byte-exact contribution, vendored pins, study/registry pins, "
            "and offline regen vc validate checks for all virtual_cell_tool_hooks."
        ),
    )
    p_chk.add_argument("--file", default=str(DEFAULT_CONTRIBUTION_PATH))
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
