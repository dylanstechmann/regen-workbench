#!/usr/bin/env python3
"""Synthetic settlement-004 operations & longevity contribution emitter for regen-workbench.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``) and the vendored canonical
``settlement-operations-scenario/2`` contract (``examples/settlement-004/scenario.json``)
via the vendored ``tools/settlement_004_contract.py`` validator to emit and verify
``examples/settlement-004/operations-contribution.json`` (``operations-contribution/2``,
``repo: "regen-workbench"``, ``zone_id: "medical-research"``).

All weekly task hours, software-agent capacities, and longevity links are
synthetic, illustrative, or literature-evidence-only cataloging and verification
records. ``BG-001..015`` remain UNRESOLVED, ``sustainability`` remains
``not_assessed``, ``deep-space-ship`` enters ``comparative_transit_ledger``
operations bookkeeping only with ``physical_flight_ready=false`` and
``habitability_assessed=false``, ``scientific_review`` remains
``unrecorded_in_catalog`` / ``not_established_by_this_tool``, and
``confirmatory_claim_allowed`` remains ``false``. No flight, clinical,
therapeutic, regenerative, anti-aging, wet-lab protocol, habitation,
life-support, agronomic, fabrication, or construction readiness is claimed.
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
import settlement_004_contract as ops  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-004" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = (
    ROOT / "examples" / "settlement-004" / "operations-contribution.json"
)
VENDORED_CONTRACT_PATH = TOOLS_DIR / "settlement_004_contract.py"

EXPECTED_SCENARIO_SHA256 = (
    "a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b"
)
EXPECTED_SCENARIO_BYTES = 12094
EXPECTED_VENDORED_CONTRACT_SHA256 = (
    "79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47"
)
EXPECTED_VENDORED_CONTRACT_BYTES = 47100

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_004_contribution.py emit-settlement-004 "
    "--out examples/settlement-004/operations-contribution.json"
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

# All 9 settlement-004 sites where the S0 software_agent evidence_desk capability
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

# Hallmarks genuinely backed by existing completed Research Desk / frozen-evaluation
# literature re-analyses in regen-workbench (all strictly literature_evidence_only
# with honest evidence_depth grades capped below E4_human_or_lifespan).
# Uncovered hallmarks are intentionally omitted so Phase 4 gap roadmaps stay accurate.
GROUNDED_LONGEVITY_LINKS: tuple[dict[str, Any], ...] = (
    {
        "link_id": "regen-workbench:longevity-cellular-senescence-endothelial",
        "hallmarks": ["cellular_senescence"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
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
        "link_id": "regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin",
        "hallmarks": ["deregulated_nutrient_sensing"],
        "approach": "pharmacological",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E3_in_vivo_model",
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
        "link_id": "regen-workbench:longevity-epigenetic-transient-reprogramming",
        "hallmarks": ["epigenetic_alterations"],
        "approach": "in_vitro_models",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E1_in_vitro_or_correlative",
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
        "link_id": "regen-workbench:longevity-mitochondrial-motsc-assay-eligibility",
        "hallmarks": ["mitochondrial_dysfunction"],
        "approach": "pharmacological",
        "evidence_level": "literature_evidence_only",
        "evidence_depth": "E3_in_vivo_model",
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


def build_operations_contribution(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and strictly validate regen-workbench's operations-contribution/2 object."""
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
                "Cross-study Research Desk evidence curation, boundary audit, and "
                "human governance review"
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

    longevity_note = (
        "Longevity links cover only the 5 hallmarks backed by existing completed "
        "pinned Research Desk or frozen-evaluation literature re-analyses in "
        "regen-workbench ("
        + ", ".join(GROUNDED_HALLMARKS)
        + "), all strictly literature_evidence_only with explicit evidence_depth "
        "grades (2 E1_in_vitro_or_correlative, 1 E2_target_engagement, "
        "3 E3_in_vivo_model, 0 E4_human_or_lifespan), scientific_review unrecorded, "
        "and no clinical, therapeutic, or rejuvenation claim. Hallmarks without "
        "dedicated completed evidence files in regen-workbench ("
        + ", ".join(omitted_hallmarks)
        + ") are intentionally omitted so cross-portfolio gap roadmaps stay accurate."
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
                "contribution for regen-workbench (settlement-004, zone_id: "
                "medical-research, evidence_desk provider). All weekly task hours, "
                "software-agent capacities, and longevity links are synthetic, "
                "illustrative, or literature-evidence-only cataloging and "
                "verification records. BG-001..015 remain UNRESOLVED, sustainability "
                "remains not_assessed, deep-space-ship enters "
                "comparative_transit_ledger operations bookkeeping only with "
                "physical_flight_ready=false and habitability_assessed=false, "
                "scientific_review remains unrecorded_in_catalog / "
                "not_established_by_this_tool, and confirmatory_claim_allowed "
                "remains false. No flight, clinical, therapeutic, regenerative, "
                "anti-aging, wet-lab protocol, habitation, life-support, agronomic, "
                "fabrication, or construction readiness is claimed."
            ),
            "tasks": tasks,
            "capabilities": capabilities,
            "longevity_links": longevity_links,
            "longevity_note": longevity_note,
            "gates": [
                "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
                "Sustainability remains not_assessed across all 9 settlement-004 sites and Research Desk artifacts.",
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
                    f"{totals['artifacts_matched']}/{totals['artifacts_declared']} pinned artifacts) "
                    "do not establish scientific_review (always unrecorded_in_catalog / "
                    "not_established_by_this_tool) or confirmatory claims "
                    "(confirmatory_claim_allowed=false)."
                ),
                (
                    "Cross-study evidence curation and governance sign-off remain "
                    "S3_crew_judgement_only; regen-workbench:evidence-desk-agent is "
                    "bounded to S0_software_only verification and scheduling assistance "
                    "across all 9 sites."
                ),
                (
                    "All longevity_links are strictly literature_evidence_only "
                    "cataloging and reanalysis records with honest evidence_depth "
                    "grades (capped at E3_in_vivo_model; zero E4_human_or_lifespan "
                    "claims); no clinical, therapeutic, regenerative, anti-aging, or "
                    "wet-lab protocol readiness is claimed (AI-assisted personal hobby "
                    "and learning prototype)."
                ),
                (
                    "Owner review and approval of synthetic settlement-004 operations "
                    "tasks, software-agent capacity assumptions, longevity-hallmark "
                    "coverage mapping, and evidence_depth grading pending."
                ),
            ],
            "dependencies": [
                {
                    "on_repo": "habitat-resource-sandbox",
                    "reason": (
                        "Canonical settlement-004 scenario contract, crew capacity "
                        "baseline for S3_crew_judgement_only Research Desk governance "
                        "review across crewed sites, earth-surface-rural-florida, and "
                        "comparative_transit_ledger deep-space-ship (5/5 synthetic "
                        "ledgers), and curated synthetic habitat Desk cards."
                    ),
                },
                {
                    "on_repo": "base-editing-evidence",
                    "reason": (
                        "Pinned genome-editing denominator-coverage domain rollup "
                        "(editing-independent-unit-coverage) and plant-agriculture "
                        "boundary rollup (plant-agriculture-boundary) verified in the "
                        "Research Desk catalog."
                    ),
                },
                {
                    "on_repo": "artificial-womb-models",
                    "reason": (
                        "Pinned dimensionless support-interface consumer summary and "
                        "receipt curated in Research Desk card habitat-support-interface."
                    ),
                },
                {
                    "on_repo": "bioprinting-workbench",
                    "reason": (
                        "Sibling settlement-desk-handoff/1 packets and inert "
                        "bioprinting custody receipts verified by "
                        "tools/bioprint_exchange.py and tools/settlement_multisite.py "
                        "pending explicit Desk curation."
                    ),
                },
                {
                    "on_repo": "organoid-oxygen-lab",
                    "reason": (
                        "Sibling settlement-desk-handoff/1 packets and spherical "
                        "oxygen-transport mesh-convergence receipts pending explicit "
                        "Desk curation."
                    ),
                },
                {
                    "on_repo": "organoid-phenotyping",
                    "reason": (
                        "Sibling settlement-desk-handoff/1 packets and morphological "
                        "size-interval handoff artifacts pending explicit Desk curation."
                    ),
                },
                {
                    "on_repo": "iris-color-without-contacts",
                    "reason": (
                        "Sibling settlement-desk-handoff/1 packets and non-clinical "
                        "paired-washout ocular pharmacology receipts pending explicit "
                        "Desk curation."
                    ),
                },
                {
                    "on_repo": "rural-florida-agriculture",
                    "reason": (
                        "Terrestrial field-site context (earth-surface-rural-florida) "
                        "and cross-portfolio storm-sequence / farm-boundary intake "
                        "receipts audited read-only by the Research Desk."
                    ),
                },
                {
                    "on_repo": "geroscience-compound-atlas",
                    "reason": (
                        "Newly integrated settlement-004 medical-research sibling "
                        "providing pinned compound-to-mechanism continuity audits "
                        "(rapamycin selectivity, SS-31 analogs, peptide delivery "
                        "transfer) cited by regen-workbench translational checklist "
                        "studies (displayed atlas grades remain E0 pending "
                        "source-to-claim citation review)."
                    ),
                },
                {
                    "on_repo": "senolytic-likeness-screen",
                    "reason": (
                        "Newly integrated settlement-004 medical-research sibling "
                        "providing ChEMBL/RDKit descriptor-space chemical-similarity "
                        "triage for literature senolytics (similarity triage only, "
                        "not activity, ADMET, or efficacy) complementing "
                        "regen-workbench compound screening and cellular_senescence "
                        "evidence curation."
                    ),
                },
                {
                    "on_repo": "senescence-module-score",
                    "reason": (
                        "Newly integrated settlement-004 medical-research sibling "
                        "whose GSE160356 SenMayo evaluation plan and report are "
                        "prospectively bound in "
                        "studies/senescence-endothelial-challenge/, alongside "
                        "documented GSE268487 inflammatory/SASP control-ranking "
                        "caveats and signed Fridman scoring conventions."
                    ),
                },
                {
                    "on_repo": "anagen",
                    "reason": (
                        "Newly integrated settlement-004 medical-research sibling "
                        "providing a static hair-follicle and tooth mini-organ "
                        "regeneration research atlas and five-term parity checklist "
                        "(with local UNVERIFIED/STALE metadata checks; non-clinical) "
                        "complementing regen-workbench dental-regeneration and "
                        "stem_cell_exhaustion evidence tracking."
                    ),
                },
                {
                    "on_repo": "regen-benchmark-kit",
                    "reason": (
                        "Newly integrated settlement-004 medical-research sibling "
                        "providing group-aware holdout evaluation and "
                        "regenbench-metrics/1 receipts consumed by regen-workbench "
                        "frozen-evaluation bindings "
                        "(studies/frozen-evaluation-example/) and regen pipeline "
                        "benchmark steps."
                    ),
                },
            ],
        }
    )

    if errors := ops.validate_contribution(
        contribution, scenario, scenario_sha, repo_root=repo_root
    ):
        raise ops.OperationsError(
            "built invalid regen-workbench settlement-004 contribution: "
            + "; ".join(errors)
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
    except (OSError, ValueError, ops.OperationsError) as exc:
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
    except (OSError, ops.OperationsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors := ops.validate_contribution(
        obj, scenario, scenario_sha, repo_root=repo_root
    ):
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: {contrib_path} (repo={obj['repo']}, zone={obj['zone_id']}, "
        f"tasks={len(obj['tasks'])}, capabilities={len(obj['capabilities'])}, "
        f"longevity_links={len(obj['longevity_links'])})"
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
    except (OSError, ValueError, ops.OperationsError) as exc:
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
    if errors := ops.validate_contribution(
        committed_obj, scenario, scenario_sha, repo_root=repo_root
    ):
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: scenario={scenario_sha[:12]} ({len(scenario['sites'])} sites, "
        f"{len(scenario['contributing_repos'])} repos), "
        f"contribution={ops.sha256_bytes(committed_bytes)[:12]} "
        f"({len(committed_bytes)} bytes)"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the regen-workbench settlement-004 CLI parser."""
    parser = argparse.ArgumentParser(
        prog="settlement_004_contribution",
        description=(
            "Emit and validate regen-workbench settlement-004 operations and "
            "longevity contributions (operations-contribution/2)."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit-settlement-004",
        help="Emit canonical regen-workbench operations-contribution/2 JSON.",
    )
    p_emit.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/2 JSON file.",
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
        help="Validate an operations-contribution/2 JSON file against the vendored scenario.",
    )
    p_val.add_argument("file", help="Path to contribution JSON file.")
    p_val.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/2 JSON file.",
    )
    p_val.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root for verifying source_ref paths.",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_chk = sub.add_parser(
        "check",
        help="Verify byte-exact contribution reproducibility and source_refs.",
    )
    p_chk.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-operations-scenario/2 JSON file.",
    )
    p_chk.add_argument(
        "--contribution",
        default=str(DEFAULT_CONTRIBUTION_PATH),
        help="Path to committed operations-contribution/2 JSON file.",
    )
    p_chk.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root for verifying catalog and source_ref paths.",
    )
    p_chk.set_defaults(func=_cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
