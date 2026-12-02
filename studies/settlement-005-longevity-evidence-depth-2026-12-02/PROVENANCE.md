# Provenance

Agent-run on 2026-12-02 (UTC) as an AI-assisted personal hobby and learning
longevity evidence-depth roadmap study (`settlement-005` Phase 4.4). The
consolidated 14-repo operations, longevity evidence-depth, 4-scenario
counterfactual `CAP-INC`, and energy/thermal overlay ledger (`allocation.json`),
12-hallmark coverage & `owner_review_status` matrix (`longevity-coverage.csv`),
4-scenario counterfactual table (`counterfactual-cap-inc.csv`), and
energy/thermal overlay table (`energy-thermal-overlay.csv`) were produced in
the sibling `habitat-resource-sandbox` repository at Phase 3 commit
`77cce813e8e77cc1556fadc1c169bbdbab8464cf`, then copied byte-for-byte into this
study directory and pinned with SHA-256. No sibling repository file was edited,
staged, or committed by this step. No network request, credential, Docker
service, or deployment was used.

## Source revisions

- **Hub allocation repository:** `habitat-resource-sandbox`
  - **Branch:** `agy/settlement-005`
  - **Commit:** `77cce813e8e77cc1556fadc1c169bbdbab8464cf` (short: `77cce813`)
  - **Allocation schema:** `settlement-operations-allocation/3` (for
    `scenario_id: "settlement-005"`, `horizon: "week"`)
- **Local Phase 2 contribution repository:** `regen-workbench`
  - **Branch:** `agy/settlement-005`
  - **Commit:** `7e810d479a366d9d286de4d89ec922292e7ea11c` (short: `7e810d47`)
  - **Contribution schema:** `operations-contribution/3`
    (`examples/settlement-005/operations-contribution.json`,
    `zone_id: "medical-research"`, `1` capability, `2` tasks, `13` longevity
    links, `9` active live dependencies, `0` retired dependencies)

## Vendored, hub companion, and cross-pinned digests

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `allocation.json` | Vendored byte-exact in this study (canonical sorted-key JSON) | 1,468,270 | `9fb0aadcd290c60f155ef4da096dcb9b797b63fb6bf743c3ead6e6d26f18d178` |
| `longevity-coverage.csv` | Vendored byte-exact in this study (12-hallmark depth & owner-review matrix) | 12,990 | `1f3e23633b55df264e8c5c1dd777913d514c9b32d3394ad0c54a3a315c875bd6` |
| `counterfactual-cap-inc.csv` | Vendored byte-exact in this study (4-scenario × 9-site + total `CAP-INC` replay) | 9,175 | `2bdaa2ff855fbb68b980bcdedbb961bbfa1a27d60372391f6ccf218fec711ba4` |
| `energy-thermal-overlay.csv` | Vendored byte-exact in this study (energy, Pocket Pal, & 14-repo deep-space overlay) | 4,311 | `ddea3d440b0652ba734f93030590a1f3311d415f5f1f3940abb4d1ea7c190df3` |
| `allocation-report.md` | Hub reference companion (`habitat-resource-sandbox` commit `77cce813`) | 19,705 | `dfbc1868194fd3916fecb85dd511616c66e9150613f5c128216d2145154b09f0` |
| `counterfactual-task-assignments.csv` | Hub reference companion (`habitat-resource-sandbox` commit `77cce813`) | 300,163 | `99fa4e219ee1f55dc247cfd14bce75d4d26db9f8589adf05a33bd4f29666e1f1` |
| `humanoid-skill-gaps.csv` | Hub reference companion (`habitat-resource-sandbox` commit `77cce813`) | 1,972 | `9b7fb1d1f3ff490c8da1d4c50ba555e72c2c9fb7c65058e142b2d1213d8d1019` |
| `site-summary.csv` | Hub reference companion (`habitat-resource-sandbox` commit `77cce813`) | 1,841 | `e81a89b9531c046f522dccbdb310d5dde5e80d1d0f9692a23ff97f3fc81e0c98` |
| `task-assignments.csv` | Hub reference companion (`habitat-resource-sandbox` commit `77cce813`) | 72,746 | `53bc0da4604d6d0ed819a8c43081c2b4ace4355119e4f27325ba81db85c9475f` |
| `examples/settlement-005/scenario.json` | Canonical `settlement-operations-scenario/3` (vendored locally & pinned in `allocation.json`) | 15,581 | `0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217` |
| `tools/settlement_005_contract.py` | Vendored hub contract validator (untouched from Phase 2 commit `7e810d47`) | 66,976 | `e7835fac2ac0c7d4af753f0c92c229546ca0ee2c5e6a015a1b4ac8db3dfd5607` |
| `tools/settlement_005_contribution.py` | Local `operations-contribution/3` emitter (untouched from Phase 2 commit `7e810d47`) | 44,260 | `4cff67b4b57084f3cf44ee68b40ad99cfe919fd9eef98cfdb7851433f562c34a` |
| `examples/settlement-005/operations-contribution.json` | Embedded `regen-workbench` Phase 2 contribution pin (commit `7e810d47`) | 23,459 | `ed5751e8f3b8824df433762994bd9f973687da123d11338a167d97b13f53922a` |
| `studies/senescence-inflammatory-negative-control-2026-12-02/results.json` | Phase 2.2 Study A offline negative-control audit output (untouched) | 41,014 | `eb8de5cc0757145488983a1b50c95bfb6d1ddc444cfefa18ee0637907de13d66` |
| `studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json` | Phase 2.2 Study B thin-hallmarks & continuity audit output (untouched) | 37,553 | `8b057649f06b0fb33f211011ff07d44627f63d6e0870b4839552e044dba353af` |
| `examples/settlement-004/scenario.json` | Upstream `settlement-004` base scenario cross-pinned in `allocation.json["base_scenario"]` | 12,094 | `a6294aebab8d506ac3039c3cfb3256060952581cf8ce54d9908264246b12846b` |
| `studies/settlement-004-longevity-evidence-depth-2026-12-01/allocation.json` | Upstream `settlement-004` allocation cross-pinned in `allocation.json["base_scenario"]` | 475,173 | `2ac77b6595e4fc3edaa0bf9a10736ccd14cf9977479bf31e48377c2fe329f90f` |
| `habitat-resource-sandbox/examples/settlement-004/deep-space-ship-ledgers-v2.json` | Frozen unmodified `deep-space-ship-ledgers/2` cross-pinned in `allocation.json` | 49,884 | `a454387f3a9640b0a123eab80d4943db8b4a233a339245838b4953b2645945d9` |
| `studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json` | Upstream `settlement-002` base balance cross-pinned in `allocation.json["base_balance"]` | 720,262 | `4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736` |
| `tools/data/research-progress.json` | Research Desk catalog (`29/29` verified cards, `52` artifacts; byte-untouched) | 41,835 | `875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99` |

All four vendored Phase 3 files (`allocation.json`, `longevity-coverage.csv`,
`counterfactual-cap-inc.csv`, and `energy-thermal-overlay.csv`) are UTF-8 with
LF line endings and zero CR bytes (`\r`), and `allocation.json` matches
canonical sorted-key encoding
`json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.

## Upstream repositories & literature credited (`14` active + `6` retired read-only)

- **Active longevity-contributing repositories (`7` repos, `38` grounded
  `longevity_links`, `0` `E4_human_or_lifespan` claims, `33` `pending`, `0`
  `reviewed_with_claim_limits`, `5` `not_applicable_synthetic_or_curriculum`):**
  `anagen` (2), `artificial-womb-models` (2), `base-editing-evidence` (2),
  `bioprinting-workbench` (7 — sole active `bio-lab` repo),
  `geroscience-compound-atlas` (11 — backed by `42` live PubMed XML receipts +
  `PMC4076149` in `DOSSIERS.json` `176ec89ebe16…` & `FETCH_RECEIPTS.json`
  `d2621b9854b4…`), `regen-workbench` (13 — expanded with Study A & Study B),
  and `uniStemCourseSimulators` (1 — Geroscience 0.9.0 covering all 12 hallmarks).
- **Active operations repositories (`7` repos, `0` biological `longevity_links`
  by design):** `aerial-workload-study`, `follow-me-drone-agent`,
  `habitat-resource-sandbox`, `humanoid-robotics`,
  `iris-color-without-contacts`, `open-construction-equipment`, and
  `rural-florida-agriculture`.
- **Retired `settlement-004` repositories pinned read-only in
  `scenario.retired_repos` (`6` repos, `0` dangling live dependencies):**
  `open-perfusion-rig`, `organoid-oxygen-lab`, `organoid-phenotyping` (`bio-lab`
  `4 → 1` consolidation onto `bioprinting-workbench`), `regen-benchmark-kit`,
  `senescence-module-score`, and `senolytic-likeness-screen`
  (`medical-research`).
- **Primary literature & dataset credits:**
  - **Aging-hallmark taxonomy:** López-Otín et al. (2023), *Hallmarks of aging:
    An expanding universe*, *Cell* 186(2):243–278,
    `doi:10.1016/j.cell.2022.11.001`.
  - **SenMayo 125-gene senescence gene set:** Saul et al. (2022), *Nature
    Communications* 13:4827, `doi:10.1038/s41467-022-32552-1`.
  - **Fridman senescence up/down gene sets:** Fridman & Tainsky (2008),
    *Oncogene* 27:5975–5987, `doi:10.1038/onc.2008.213` (MSigDB C2 v2025.1.Hs
    `M9143` / `M9487`).
  - **Gingival inflammation negative-control cohorts:** `GSE164241` (Williams et
    al., 2021, *Cell*, `doi:10.1016/j.cell.2021.05.013`) and `GSE173078`,
    audited offline from tracked tables in `regen-workbench` Study A.
  - **Live PubMed / PMC / Europe PMC literature credits:** `42` live NCBI PubMed
    E-utilities XML receipts + `PMC4076149` (Gomes et al., 2013, `PMID:24360282`)
    in `geroscience-compound-atlas`, `20/20` Europe PMC receipts in
    `base-editing-evidence`, and PMC/PubMed primary-text & abstract-only sources
    (`PMC10903443`, `PMC8988885`, `PMC10658349`, `PMC12277018`, `PMC6691995`,
    `PMC5427175`, `PMC7355123`, `PMC11387781`, `PMC11408116`, `PMID:19587680`,
    `PMID:24138928`, `PMID:27984723`, `PMID:42775553`, `PMID:42669985`) in
    `bioprinting-workbench`.

## Copy and verification

`allocation.json`, `longevity-coverage.csv`, `counterfactual-cap-inc.csv`, and
`energy-thermal-overlay.csv` were copied byte-for-byte from the sibling
`habitat-resource-sandbox` Phase 3 output directory
(`examples/settlement-005/allocation/` at commit `77cce813`), verified with
`cmp`, `stat`, and `sha256sum`, cross-checked against local
`examples/settlement-005/scenario.json`,
`examples/settlement-005/operations-contribution.json`,
`tools/settlement_005_contract.py`, `examples/settlement-004/scenario.json`,
`studies/settlement-004-longevity-evidence-depth-2026-12-01/allocation.json`,
and `studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json`,
and pinned offline in `tests/test_settlement_005_roadmap.py`.

## Research Desk catalog & WIP non-modification

This study makes **zero** modifications to `tools/data/research-progress.json`
(`29` curated entries, `52` pinned text artifacts, `29/29` available and
`bytes_verified`, `0` failures, SHA-256
`875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99`), to any of
the four preserved WIP files (`PUBLIC_RESEARCH_DESK.md`,
`tests/test_public_desk.py`, `tools/compare_progress.py`,
`implementation_plan.md`), or to any prior `settlement-001` through
`settlement-005` Phase 2 files (`examples/settlement-001..005/*`,
`tools/settlement_005_contract.py`, `tools/settlement_005_contribution.py`,
`studies/settlement-001..004*`,
`studies/senescence-inflammatory-negative-control-2026-12-02/*`, and
`studies/thin-hallmarks-denominator-audit-2026-12-02/*`).

## Boundary

All weekly task hours, performer allocations, humanoid skill gaps, 4-scenario
counterfactual `CAP-INC` replays, dual `settlement-002` crosschecks,
energy/thermal overlays, 14-repo `deep-space-ship` Ledger 1/2/4 sensitivity
deltas, hallmark `evidence_depth` grades, and `owner_review_status` annotations
in this study are AI-assisted, synthetic, illustrative personal hobby and
learning artifacts. **"Eternal youth" is named strictly as a long-term research
aspiration.** Byte pins and consistency tests verify local file integrity and
declared metadata only.

- `BG-001..015` remain **UNRESOLVED** (`constructionBlocked=true`,
  `nonHabitable=true`, human authority required).
- `sustainability` remains **`not_assessed`** across all 9 sites.
- `deep-space-ship` remains in `comparative_transit_ledger` bookkeeping only
  with **`physical_flight_ready=false`** and **`habitability_assessed=false`**.
- All hardware performers (`humanoid`, `drone`, `construction_equipment`,
  `fabrication_bay`) remain **`R0` / simulation-only**
  (`physical_operation_authorized=false`, `sterile_fluid_path=false`); all four
  counterfactual `CAP-INC` scenarios carry `counterfactual_simulation_only=true`.
- **`0/12`** hallmarks claim `E4_human_or_lifespan`; **`33/38`** links remain
  `owner_review_status: "pending"`.
- `scientific_review` remains **`not_established_by_this_tool`**
  (`unrecorded_in_catalog`; `confirmatory_claim_allowed: false`).
- Non-clinical, non-operational framing: no clinical, therapeutic, anti-aging
  efficacy, regenerative, wet-lab protocol, flight, agronomic, electrical,
  habitation, life-support, fabrication, or construction readiness is claimed.
