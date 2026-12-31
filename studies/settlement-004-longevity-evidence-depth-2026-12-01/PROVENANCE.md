# Provenance

Agent-run on 2026-12-01 (UTC) as an AI-assisted personal hobby and learning
longevity evidence-depth roadmap study (`settlement-004` Phase 4). The
operations, longevity evidence-depth, and counterfactual `CAP-INC` allocation
ledger (`allocation.json`), 12-hallmark coverage matrix
(`longevity-coverage.csv`), and three-scenario counterfactual table
(`counterfactual-cap-inc.csv`) were produced in the sibling
`habitat-resource-sandbox` repository at Phase 3 commit
`6bc049174d0225c6b8f4c5d6b484337808920c3a`, then copied byte-for-byte into this
study directory and pinned with SHA-256. No sibling file was edited, staged, or
committed by this step. No network request, credential, Docker service, or
deployment was used.

## Source revisions

- **Hub allocation repository:** `habitat-resource-sandbox`
  - **Branch:** `agy/settlement-004`
  - **Commit:** `6bc049174d0225c6b8f4c5d6b484337808920c3a` (short: `6bc04917`)
  - **Allocation schema:** `settlement-operations-allocation/2` (for
    `scenario_id: "settlement-004"`, `horizon: "week"`)
- **Local Phase 2 contribution repository:** `regen-workbench`
  - **Branch:** `agy/settlement-004`
  - **Commit:** `f2b30cd747134cbc744ecee32edd82e2d5cd8607` (short: `f2b30cd7`)
  - **Contribution schema:** `operations-contribution/2`
    (`examples/settlement-004/operations-contribution.json`, `zone_id:
    "medical-research"`, `1` capability, `2` tasks, `6` longevity links)

## Vendored and companion digests

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `allocation.json` | Vendored byte-exact in this study (canonical sorted-key JSON) | 475,173 | `2ac77b6595e4fc3edaa0bf9a10736ccd14cf9977479bf31e48377c2fe329f90f` |
| `longevity-coverage.csv` | Vendored byte-exact in this study (12-hallmark evidence-depth coverage matrix) | 13,876 | `50fe6c5a7379c5803c39717cc62bdc82ba320baa7fa91c711a2320b43b892a86` |
| `counterfactual-cap-inc.csv` | Vendored byte-exact in this study (3-scenario × 9-site + total counterfactual `CAP-INC` replay) | 6,279 | `dda2488f7ee05d3e9878482934e469fc5c8245400f486cda65e166008ebf0776` |
| `allocation.md` | Hub reference companion (commit `6bc04917`) | 16,356 | `e17fe4fc691127dc51a6b0f32a1f698d7c0e10d88adcd2eb72afb9befc87dd2d` |
| `humanoid-gaps.csv` | Hub reference companion (commit `6bc04917`) | 3,226 | `defe90eb3ca043705a3e7e70615d07c49797d7683213d4c200d59b37da5a3624` |
| `site-summary.csv` | Hub reference companion (commit `6bc04917`) | 1,432 | `14bfa63719dc28f845a0505269a60aeffb91675e274f39c168cc789db6f5aac2` |
| `task-assignments.csv` | Hub reference companion (commit `6bc04917`) | 88,578 | `43599731aef179761a8af668b6924bee0e7ea557a8e42153152b929889f9e22e` |
| `examples/settlement-004/scenario.json` | Canonical `settlement-operations-scenario/2` (vendored locally and pinned in `allocation.json`) | 12,094 | `a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b` |
| `tools/settlement_004_contract.py` | Vendored hub contract validator (untouched from Phase 2 commit `f2b30cd7`) | 47,100 | `79caca0e4e5c874382bf08ba822a8ce6b73cd934e2cd99ef1244705afa416a47` |
| `examples/settlement-004/operations-contribution.json` | Embedded `regen-workbench` Phase 2 contribution pin (commit `f2b30cd7`) | 15,269 | `d3c716580c395eec6f7feabb4fe6b568e0f4b36175f162269b2c322bf72e3d5a` |
| `examples/settlement-003/scenario.json` | Upstream `settlement-003` base scenario cross-pinned in `allocation.json["base_scenario"]` | 11,221 | `c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6` |
| `studies/settlement-003-longevity-roadmap-2026-12-01/allocation.json` | Upstream `settlement-003` allocation cross-pinned in `allocation.json["base_scenario"]` | 292,932 | `03122bf6e83c49f1d98fe61b181196f859a70617f59e6a5668a1f9b4c1a41fac` |
| `studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json` | Upstream `settlement-002` base balance cross-pinned in `allocation.json["base_balance"]` | 720,262 | `4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736` |

All three vendored files (`allocation.json`, `longevity-coverage.csv`, and
`counterfactual-cap-inc.csv`) are UTF-8 with LF line endings and zero CR bytes
(`\r`), and `allocation.json` matches canonical sorted-key encoding
`json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.

## Upstream repositories & literature credited (`20` contributions in `allocation.json`)

- **Longevity-contributing repositories (`12` repos, `35` grounded
  `longevity_links`, `0` `E4_human_or_lifespan` claims):**
  - Carried-forward from `settlement-003` (`8` repos, `19` links):
    `artificial-womb-models` (2), `base-editing-evidence` (2),
    `bioprinting-workbench` (2), `open-perfusion-rig` (2),
    `organoid-oxygen-lab` (2), `organoid-phenotyping` (2),
    `regen-workbench` (6), `uniStemCourseSimulators` (1 — upgraded to
    Geroscience 0.8.0 covering all 12 hallmarks including `dysbiosis` Module 22).
  - Newly integrated in `settlement-004` (`4` longevity-linking repos, `16`
    links): `anagen` (2), `geroscience-compound-atlas` (11),
    `senescence-module-score` (2), `senolytic-likeness-screen` (1).
- **Operations & methodological repositories (`8` repos, `0` biological
  `longevity_links` by design):**
  - Carried-forward (`7` repos): `aerial-workload-study`,
    `follow-me-drone-agent`, `habitat-resource-sandbox`, `humanoid-robotics`,
    `iris-color-without-contacts`, `open-construction-equipment`,
    `rural-florida-agriculture`.
  - Newly integrated in `settlement-004` (`1` methodological repo):
    `regen-benchmark-kit` (`1` `software_agent` capability at `24` h/wk, `2`
    methodological tasks for group-aware leakage detection and SHA-256 input
    provenance; intentionally emits `0` biological hallmark links).
- **Primary literature & dataset credits:**
  - **Aging-hallmark taxonomy:** López-Otín et al. (2023), *Hallmarks of aging:
    An expanding universe*, *Cell* 186(2):243–278,
    `doi:10.1016/j.cell.2022.11.001`.
  - **SenMayo 125-gene senescence gene set:** Saul et al. (2022), *A new gene
    set identifies senescent cells and predicts senescence-associated pathways
    across tissues*, *Nature Communications* 13:4827,
    `doi:10.1038/s41467-022-32552-1` (audited with public RNA-seq cohorts
    `GSE160356` and `GSE268487` in `senescence-module-score`).

## Copy and verification

`allocation.json`, `longevity-coverage.csv`, and `counterfactual-cap-inc.csv`
were copied byte-for-byte from
`/workspace/habitat-resource-sandbox/examples/settlement-004/allocation/`,
verified with `cmp`, `stat`, and `sha256sum`, cross-checked against local
`examples/settlement-004/scenario.json`,
`examples/settlement-004/operations-contribution.json`,
`tools/settlement_004_contract.py`, `examples/settlement-003/scenario.json`,
`studies/settlement-003-longevity-roadmap-2026-12-01/allocation.json`, and
`studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json`, and
pinned offline in `tests/test_settlement_004_roadmap.py`.

## Research Desk catalog non-modification (`tools/data/research-progress.json`)

This study directory makes **zero** modifications to
`tools/data/research-progress.json`, which remains strictly untouched at **`29`
curated entries and `52` pinned text artifacts (`29/29` available, `29/29`
`bytes_verified`, `0` unavailable, `0` artifact failures)**. Registering new
Research Desk cards for `settlement-004` remains deferred because:

1. Preserved WIP `tests/test_public_desk.py`, `PUBLIC_RESEARCH_DESK.md`,
   `tools/compare_progress.py`, and `implementation_plan.md` remain
   byte-untouched and pin `29` catalog entries (`catalog["count"] == 29`).
2. Frozen Phase 2 contribution snapshots across `settlement-001`,
   `settlement-002`, `settlement-003`, and `settlement-004`
   (`examples/settlement-004/operations-contribution.json`, cross-pinned in hub
   commit `6bc04917`) derive their workload titles and parameters live from the
   `29`-card `tools/data/research-progress.json` catalog.

All prior `settlement-001`, `settlement-002`, and `settlement-003` examples and
studies, `examples/settlement-004/*`, `tools/settlement_operations.py`,
`tools/settlement_004_contract.py`, and preserved WIP files remain
byte-untouched.

## Boundary

All weekly task hours, performer allocations, humanoid skill gaps,
counterfactual `CAP-INC` replays, `settlement-002` crosschecks, hallmark
`evidence_depth` grades, and gap prioritizations in this study are AI-assisted,
synthetic, illustrative personal hobby and learning artifacts.
**"Eternal youth" is named strictly as a long-term research aspiration.** Byte
pins and consistency tests verify local file integrity and declared metadata
only.

- `BG-001..015` remain **UNRESOLVED** (`constructionBlocked=true`,
  `nonHabitable=true`, human authority required).
- `sustainability` remains **`not_assessed`** across all 9 sites.
- `deep-space-ship` enters `comparative_transit_ledger` bookkeeping only with
  **`physical_flight_ready=false`** and **`habitability_assessed=false`**.
- All hardware performers (`humanoid`, `drone`, `construction_equipment`,
  `fabrication_bay`) remain **`R0` / simulation-only**
  (`physical_operation_authorized=false`, `sterile_fluid_path=false`);
  counterfactual `CAP-INC` scenarios carry
  `counterfactual_simulation_only=true`.
- **`0/12`** hallmarks claim `E4_human_or_lifespan`.
- `scientific_review` remains **`not_established_by_this_tool`**
  (`unrecorded_in_catalog`; `confirmatory_claim_allowed: false`).
- Non-clinical, non-operational framing: no clinical, therapeutic, anti-aging
  efficacy, regenerative, wet-lab protocol, flight, agronomic, habitation,
  life-support, fabrication, or construction readiness is claimed.
