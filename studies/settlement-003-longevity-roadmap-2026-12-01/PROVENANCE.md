# Provenance

Agent-run on 2026-12-01 (UTC) as an AI-assisted personal hobby and learning
longevity-roadmap study (`settlement-003` Phase 4). The operations-and-longevity
allocation ledger (`allocation.json`) and hallmark coverage table
(`longevity-coverage.csv`) were produced in the sibling
`habitat-resource-sandbox` repository at Phase 3 commit
`00508c633b061a24d91ae31a1419dea5dae83966`, then copied byte-for-byte into this
study directory and pinned with SHA-256. No sibling file was edited, staged, or
committed by this step. No network request, credential, Docker service, or
deployment was used.

## Source revisions

- **Hub allocation repository:** `habitat-resource-sandbox`
  - **Branch:** `agy/settlement-003`
  - **Commit:** `00508c633b061a24d91ae31a1419dea5dae83966` (short: `00508c63`)
  - **Allocation schema:** `settlement-operations-allocation/1` (for
    `scenario_id: "settlement-003"`, `horizon: "week"`)
- **Local Phase 2 contribution repository:** `regen-workbench`
  - **Branch:** `agy/settlement-003`
  - **Commit:** `476a63c627ba61bc8ca842c123475dd666e94b56` (short: `476a63c6`)
  - **Contribution schema:** `operations-contribution/1`
    (`examples/settlement-003/operations-contribution.json`, `zone_id:
    "medical-research"`, `1` capability, `2` tasks, `6` longevity links)

## Vendored and companion digests

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `allocation.json` | Vendored byte-exact in this study (canonical sorted-key JSON) | 292,932 | `03122bf6e83c49f1d98fe61b181196f859a70617f59e6a5668a1f9b4c1a41fac` |
| `longevity-coverage.csv` | Vendored byte-exact in this study (12-hallmark coverage matrix) | 6,740 | `9fe88d28799b6beafa4523c1cc2beb9bda4c499903cb1129718a43ec384fce0e` |
| `allocation.md` | Hub reference companion (commit `00508c63`) | 11,338 | `ea976f33866148f0cd6550c878f8899007e2d0191cb3f132850032cbf2839eaf` |
| `humanoid-gaps.csv` | Hub reference companion (commit `00508c63`) | 2,770 | `da9fdaae2195b0ce57226c4e484b043a212aa7acfdc6830b1498e79aae0b6605` |
| `site-summary.csv` | Hub reference companion (commit `00508c63`) | 1,371 | `5d8506448738a1e22b480001dc7b0a85fac595ae87d881731caa9fc5fa060d74` |
| `task-assignments.csv` | Hub reference companion (commit `00508c63`) | 58,040 | `0e73d982f5144aea876083c8b609c3e941a16a8ce5a08a9a8041407f1d7d1d12` |
| `examples/settlement-003/scenario.json` | Canonical `settlement-operations-scenario/1` (vendored locally and pinned in `allocation.json`) | 11,221 | `c5ec0463af9f6ed752ff8cb39713ca837bd8c80b98f7d0114fa46f3c4c8219c6` |
| `examples/settlement-003/operations-contribution.json` | Embedded `regen-workbench` Phase 2 contribution pin (commit `476a63c6`) | 11,860 | `0596b9df5a0b8b956a1df69338f9d971575ed88d21bbfcf03e80ad70a7921abe` |
| `studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json` | Upstream `settlement-002` base balance cross-pinned in `allocation.json["base_balance"]` | 720,262 | `4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736` |

Both vendored files (`allocation.json` and `longevity-coverage.csv`) are UTF-8
with LF line endings and zero CR bytes (`\r`), and `allocation.json` matches
canonical sorted-key encoding
`json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"`.

## Upstream repositories credited (`15` contributions in `allocation.json`)

- **Longevity-contributing repositories (`8` repos, `19` grounded
  `longevity_links`):** `artificial-womb-models` (2), `base-editing-evidence`
  (2), `bioprinting-workbench` (2), `open-perfusion-rig` (2),
  `organoid-oxygen-lab` (2), `organoid-phenotyping` (2), `regen-workbench` (6),
  `uniStemCourseSimulators` (1).
- **Operations-only repositories (`7` repos, `0` `longevity_links`):**
  `aerial-workload-study`, `follow-me-drone-agent`, `habitat-resource-sandbox`,
  `humanoid-robotics`, `iris-color-without-contacts`,
  `open-construction-equipment`, `rural-florida-agriculture`.
- **Non-wave, unvendored, link-only sibling pointers (NOT in
  `allocation.json`):** `geroscience-compound-atlas`,
  `senolytic-likeness-screen`, `senescence-module-score`, `anagen`, and
  `regen-benchmark-kit` are referenced strictly as link-only pointers in
  [ROADMAP.md](ROADMAP.md) with no vendored files, no SHA-256 verification
  claims, and no participation in `settlement-003`.
- **Aging-hallmark taxonomy credit:** López-Otín et al. (2023), *Hallmarks of
  aging: An expanding universe*, *Cell* 186(2):243–278,
  `doi:10.1016/j.cell.2022.11.001`.

## Copy and verification

`allocation.json` and `longevity-coverage.csv` were copied byte-for-byte from
`/workspace/habitat-resource-sandbox/examples/settlement-003/allocation/`,
checked with `cmp`, `wc -c`, and `sha256sum`, cross-checked against local
`examples/settlement-003/scenario.json`,
`examples/settlement-003/operations-contribution.json`, and
`studies/settlement-002-evidence-intake-2026-12-01/multisite-balance.json`, and
pinned in `tests/test_settlement_003_roadmap.py`.

## Research Desk catalog non-modification (`tools/data/research-progress.json`)

This study directory makes **zero** modifications to
`tools/data/research-progress.json`, which remains strictly untouched at **`29`
curated entries and `52` pinned text artifacts (`29/29` available, `29/29`
`bytes_verified`, `0` unavailable, `0` artifact failures)**. Registering new
Research Desk cards for `settlement-003` remains deferred because:

1. Preserved WIP `tests/test_public_desk.py` and `PUBLIC_RESEARCH_DESK.md`
   remain intentionally untouched and pin `29` catalog entries
   (`catalog["count"] == 29`).
2. Frozen Phase 2 contribution snapshots across `settlement-001`,
   `settlement-002`, and `settlement-003` (`examples/settlement-003/operations-contribution.json`,
   cross-pinned in hub commit `00508c63`) derive their workload titles and
   parameters live from the `29`-card `tools/data/research-progress.json`
   catalog.

All prior `settlement-001` and `settlement-002` examples and studies, all
`examples/settlement-003/*` files, and preserved WIP files remain byte-untouched.

## Boundary

All weekly task hours, performer allocations, humanoid skill gaps,
`settlement-002` crosschecks, hallmark links, and roadmap prioritizations in
this study are AI-assisted, synthetic, illustrative personal hobby and learning
artifacts. **"Eternal youth" is named strictly as a long-term research
aspiration.** Byte pins and consistency tests verify local file integrity and
declared metadata only.

- `BG-001..015` remain **UNRESOLVED** (`constructionBlocked=true`,
  `nonHabitable=true`, human authority required).
- `sustainability` remains **`not_assessed`** across all 9 sites.
- Integrated `deep-space-ship` remains **`exploratory_deferred`** pending the
  five physical ledgers in
  `habitat-resource-sandbox/examples/spaceship-concept-boundary.json`.
- All hardware performers (`humanoid`, `drone`, `construction_equipment`,
  `fabrication_bay`) remain **`R0` / simulation-only**; no physical actuation
  or lab automation is authorized.
- `scientific_review` remains **`not_established_by_this_tool`**
  (`unrecorded_in_catalog`; `confirmatory_claim_allowed: false`).
- Non-clinical, non-operational framing: no clinical, therapeutic, anti-aging
  efficacy, regenerative, wet-lab protocol, agronomic, habitation,
  life-support, fabrication, or construction readiness is claimed.
