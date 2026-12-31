#!/usr/bin/env python3
"""Synthetic settlement-005 operations & longevity contribution emitter for regen-workbench.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``) and the vendored canonical
``settlement-operations-scenario/3`` contract (``examples/settlement-005/scenario.json``)
via the vendored ``tools/settlement_005_contract.py`` validator to emit and verify
``examples/settlement-005/operations-contribution.json`` (``operations-contribution/3``,
``repo: "regen-workbench"``, ``zone_id: "medical-research"``).

All weekly task hours, software-agent capacities, and longevity links are
synthetic, illustrative, or literature-evidence-only cataloging, negative-control,
and denominator-audit records. ``BG-001..015`` remain UNRESOLVED, ``sustainability``
remains ``not_assessed``, ``deep-space-ship`` enters ``comparative_transit_ledger``
operations bookkeeping only with ``physical_flight_ready=false`` and
``habitability_assessed=false``, ``scientific_review`` remains
``unrecorded_in_catalog`` / ``not_established_by_this_tool``,
``confirmatory_claim_allowed`` remains ``false``, all ``13`` ``longevity_links``
carry ``owner_review_status="pending"`` with zero ``E4_human_or_lifespan`` claims,
and all ``6`` retired ``settlement-004`` repositories are omitted from live
``dependencies``. No new methods package is added to ``regen-workbench``, and no
flight, clinical, therapeutic, regenerative, anti-aging, wet-lab protocol,
habitation, life-support, agronomic, fabrication, or construction readiness is
claimed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import research_progress as progress  # noqa: E402
import settlement_005_contract as ops  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-005" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = (
    ROOT / "examples" / "settlement-005" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = TOOLS_DIR / "settlement_005_contract.py"

EXPECTED_SCENARIO_SHA256 = (
    "0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217"
)
EXPECTED_SCENARIO_BYTES = 15581
EXPECTED_VENDORED_CONTRACT_SHA256 = (
    "e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607"
)
EXPECTED_VENDORED_CONTRACT_BYTES = 66976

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

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_005_contribution.py emit-settlement-005 "
    "--out examples/settlement-005/operations-contribution.json"
)

# Active crewed habitats + terrestrial Rural Florida field site +
# comparative_transit_ledger deep-space-ship (excludes uncrewed satellite-platform).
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

# All 9 settlement-005 sites where the S0 software_agent evidence_desk capability
# can run automated SHA-256 verification and scheduling assistance (including
# uncrewed satellite-platform mirror node and comparative_transit_ledger deep-space-ship).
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

# Synthetic declared weekly workload assumptions (hours/week).
EVIDENCE_DESK_AGENT_HOURS_PER_WEEK = "40"
DESK_VERIFICATION_TASK_HOURS_PER_WEEK = "3"
DESK_CURATION_GOVERNANCE_HOURS_PER_WEEK = "2"

# 13 grounded literature_evidence_only longevity links across 11 hallmarks
# (9 E1_in_vitro_or_correlative, 1 E2_target_engagement, 3 E3_in_vivo_model,
# 0 E4_human_or_lifespan), all carrying owner_review_status="pending" because
# scientific_review remains unrecorded_in_catalog / not_established_by_this_tool.
# stem_cell_exhaustion has no dedicated completed evidence study in regen-workbench
# and is intentionally omitted here (covered in active siblings anagen and
# geroscience-compound-atlas).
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
            "confounding, and settlement-005 closed-loop habitat microbiome "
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
            "weak broad age-opposing signal; evidence_depth "
            "E1_in_vitro_or_correlative; limited marker-only expression reanalysis, "
            "not an epigenetic clock or organism-level rejuvenation claim)."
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


def verify_local_study_pins(repo_root: Path = ROOT) -> list[str]:
    """Verify byte sizes and SHA-256 digests of pinned Phase 2.2 study artifacts."""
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
    )
    for rel, expected_bytes, expected_sha in pins:
        path = repo_root / rel
        if not path.is_file():
            errors.append(f"missing pinned study artifact: {rel}")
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
    return errors


def build_operations_contribution(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and strictly validate regen-workbench's operations-contribution/3 object."""
    scenario, scenario_sha = ops.load_scenario(scenario_path)
    totals = summarize_desk_catalog(repo_root=repo_root, catalog_path=catalog_path)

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
                "Weekly Research Desk SHA-256 byte-pin, artifact availability, and "
                f"sibling handoff verification ({totals['bytes_verified_entry_count']}/"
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
                "Cross-study Research Desk evidence curation, assay-denominator and "
                "negative-control boundary audit, and human governance review"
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
        f"Longevity links ground {len(longevity_links)} strictly "
        f"literature_evidence_only records across {len(GROUNDED_HALLMARKS)}/12 "
        "hallmarks ("
        + ", ".join(GROUNDED_HALLMARKS)
        + f"): {depth_counts['E1_in_vitro_or_correlative']} E1_in_vitro_or_correlative, "
        f"{depth_counts['E2_target_engagement']} E2_target_engagement, "
        f"{depth_counts['E3_in_vivo_model']} E3_in_vivo_model, and "
        f"{depth_counts['E4_human_or_lifespan']} E4_human_or_lifespan claims, all "
        "with owner_review_status='pending', scientific_review="
        "not_established_by_this_tool, and confirmatory_claim_allowed=false. "
        "This expands settlement-004's 6 links with 2 existing tracked studies "
        "(GSE164241/GSE173078 gingival inflammation panel and Quintard 2024 "
        "vascularized spheroid niche model), 1 offline SenMayo/Fridman vs "
        "gingival periodontitis negative-control study preserving inflammatory "
        "specificity after senescence-module-score retirement, and 4 structured "
        "thin-hallmark assay-denominator and falsification audits (plus a "
        "read-only grouped-split and provenance continuity audit after "
        "regen-benchmark-kit retirement). Omitted hallmark(s) lacking dedicated "
        "completed studies in regen-workbench ("
        + ", ".join(omitted_hallmarks)
        + ") are intentionally excluded here and covered in active sibling "
        "repositories."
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
                "AI-assisted personal hobby and learning operations and longevity "
                "contribution for regen-workbench (settlement-005, 14-active-repo "
                "portfolio, zone_id: medical-research, evidence_desk provider). "
                "All weekly task hours, software-agent capacities, and 13 longevity "
                "links are synthetic, illustrative, or literature-evidence-only "
                "cataloging, negative-control, and denominator-audit records with "
                "owner_review_status='pending'. BG-001..015 remain UNRESOLVED, "
                "sustainability remains not_assessed, deep-space-ship enters "
                "comparative_transit_ledger operations bookkeeping only with "
                "physical_flight_ready=false and habitability_assessed=false, "
                "scientific_review remains unrecorded_in_catalog / "
                "not_established_by_this_tool, and confirmatory_claim_allowed "
                "remains false. No new methods package is added inside "
                "regen-workbench, and no flight, clinical, therapeutic, "
                "regenerative, anti-aging, wet-lab protocol, habitation, "
                "life-support, agronomic, fabrication, or construction readiness "
                "is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": longevity_links,
            "longevity_note": longevity_note,
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
                "Sustainability remains not_assessed across all 9 settlement-005 sites and Research Desk artifacts.",
                (
                    "deep-space-ship enters comparative_transit_ledger operations "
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
                    "All 6 pruned settlement-004 repositories (open-perfusion-rig, "
                    "organoid-oxygen-lab, organoid-phenotyping, regen-benchmark-kit, "
                    "senescence-module-score, senolytic-likeness-screen) are recorded "
                    "read-only in scenario.retired_repos and dropped from live "
                    "dependencies; no new methods package is added to regen-workbench."
                ),
                (
                    "Cross-study evidence curation and governance sign-off remain "
                    "S3_crew_judgement_only; regen-workbench:evidence-desk-agent is "
                    "bounded to S0_software_only verification and scheduling assistance "
                    "across all 9 sites."
                ),
                (
                    "All 13 longevity_links are strictly literature_evidence_only "
                    "records with honest evidence_depth grades (9 E1, 1 E2, 3 E3, "
                    "0 E4_human_or_lifespan) and owner_review_status='pending'; no "
                    "clinical, therapeutic, regenerative, anti-aging, or wet-lab "
                    "protocol readiness is claimed (AI-assisted personal hobby and "
                    "learning prototype)."
                ),
                (
                    "Owner review and approval of synthetic settlement-005 operations "
                    "tasks, software-agent capacity assumptions, Phase 2.2 negative-"
                    "control and denominator-audit studies, and evidence_depth grading "
                    "remain pending."
                ),
            ],
            "dependencies": [
                {
                    "on_repo": "anagen",
                    "reason": (
                        "Active medical-research sibling providing a static hair-follicle "
                        "and tooth mini-organ regeneration research atlas and five-term "
                        "parity checklist (non-clinical, owner_review_status='pending') "
                        "complementing regen-workbench dental-regeneration and "
                        "stem_cell_exhaustion evidence tracking."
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
                        "packets and inert bioprinting custody receipts verified by "
                        "tools/bioprint_exchange.py and tools/settlement_multisite.py "
                        "pending explicit Desk curation."
                    ),
                },
                {
                    "on_repo": "geroscience-compound-atlas",
                    "reason": (
                        "Active medical-research sibling providing Phase 2.1 primary-source "
                        "hallmark dossiers (docs/hallmark-evidence-dossiers-2026-12-02/"
                        "DOSSIERS.json, 45 entries across 11 hallmarks, 0 E4, and "
                        "FETCH_RECEIPTS.json, 42 live PubMed XML receipts + PMC4076149), "
                        "compound-to-mechanism continuity audits, and Bemis-Murcko "
                        "scaffold-split evaluation continuity cross-referenced read-only "
                        "by regen-workbench denominator audits."
                    ),
                },
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": (
                        "Canonical settlement-005 scenario contract "
                        "(settlement-operations-scenario/3 across 9 sites, 14 active "
                        "repos, and 6 read-only retired_repos), crew capacity baseline "
                        "for S3_crew_judgement_only Research Desk governance review "
                        "including earth-surface-rural-florida and comparative_transit_"
                        "ledger deep-space-ship (5/5 synthetic ledgers), and curated "
                        "synthetic habitat Desk cards."
                    ),
                },
                {
                    "on_repo": "iris-color-without-contacts",
                    "reason": (
                        "Active medical-research sibling providing settlement-desk-"
                        "handoff/1 packets and non-clinical paired-washout ocular "
                        "pharmacology receipts with non-pooled strata discipline "
                        "pending explicit Desk curation."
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
            "built invalid regen-workbench settlement-005 contribution: "
            + "; ".join(errors),
            errors=errors,
        )
    return contribution


def _cmd_emit(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None
    try:
        contribution = build_operations_contribution(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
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
    except (OSError, ValueError, ops.ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.file)
    repo_root = Path(args.repo_root) if args.repo_root else None
    try:
        scenario, scenario_sha = ops.load_scenario(scenario_path)
        obj, _ = ops.load_strict_json(contrib_path)
    except (OSError, ops.ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors = ops.validate_contribution(
        obj, scenario, scenario_sha, repo_root=repo_root, raise_on_error=False
    )
    if errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: {contrib_path} (repo={obj['repo']}, zone={obj['zone_id']}, "
        f"tasks={len(obj['tasks'])}, capabilities={len(obj['capabilities'])}, "
        f"longevity_links={len(obj['longevity_links'])}, "
        f"dependencies={len(obj['dependencies'])})"
    )
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.contribution)
    repo_root = Path(args.repo_root)
    try:
        scenario, scenario_sha = ops.load_scenario(scenario_path)
        rebuilt_bytes = ops.canonical_json_bytes(
            build_operations_contribution(
                scenario_path=scenario_path,
                repo_root=repo_root,
            )
        )
        committed_obj, committed_bytes = ops.load_strict_json(contrib_path)
    except (OSError, ValueError, ops.ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if rebuilt_bytes != committed_bytes:
        print(
            f"DRIFT: {contrib_path} differs from re-emitted bytes "
            f"(committed={ops.sha256_bytes(committed_bytes)}, "
            f"rebuilt={ops.sha256_bytes(rebuilt_bytes)})",
            file=sys.stderr,
        )
        return 2
    pin_errors = verify_local_study_pins(repo_root=repo_root)
    if pin_errors:
        print("STUDY PIN ERROR:", file=sys.stderr)
        for err in pin_errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    errors = ops.validate_contribution(
        committed_obj,
        scenario,
        scenario_sha,
        repo_root=repo_root,
        raise_on_error=False,
    )
    if errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: scenario={scenario_sha[:12]} ({len(scenario['sites'])} sites, "
        f"{len(scenario['contributing_repos'])} active repos, "
        f"{len(scenario['retired_repos'])} retired), "
        f"contribution={ops.sha256_bytes(committed_bytes)[:12]} "
        f"({len(committed_bytes)} bytes, "
        f"links={len(committed_obj['longevity_links'])}, "
        f"deps={len(committed_obj['dependencies'])})"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the regen-workbench settlement-005 CLI parser."""
    parser = argparse.ArgumentParser(
        description=(
            "Emit and validate regen-workbench settlement-005 operations and "
            "longevity contributions (operations-contribution/3)."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit-settlement-005",
        help="Emit canonical regen-workbench operations-contribution/3 JSON.",
    )
    p_emit.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/3 JSON file.",
    )
    p_emit.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root containing tools/data/research-progress.json and studies/.",
    )
    p_emit.add_argument(
        "--catalog",
        default=None,
        help="Optional override path to research-progress.json.",
    )
    p_emit.add_argument(
        "--generated-by",
        default=DEFAULT_GENERATED_BY,
        help="Command string recorded in contribution.generated_by.",
    )
    p_emit.add_argument(
        "--out",
        default=str(DEFAULT_CONTRIBUTION_PATH),
        help="Output path for canonical contribution JSON (use '-' for stdout).",
    )
    p_emit.set_defaults(func=_cmd_emit)

    p_val = sub.add_parser(
        "validate",
        help="Validate an operations-contribution/3 JSON file against the vendored scenario.",
    )
    p_val.add_argument("file", help="Path to contribution JSON file.")
    p_val.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/3 JSON file.",
    )
    p_val.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root for verifying source_ref paths.",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_chk = sub.add_parser(
        "check",
        help="Verify byte-exact contribution reproducibility, study pins, and source_refs.",
    )
    p_chk.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/3 JSON file.",
    )
    p_chk.add_argument(
        "--contribution",
        default=str(DEFAULT_CONTRIBUTION_PATH),
        help="Path to committed operations-contribution/3 JSON file.",
    )
    p_chk.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root for verifying catalog, study pins, and source_ref paths.",
    )
    p_chk.set_defaults(func=_cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
