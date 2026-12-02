# Provenance — Settlement-006 Longevity Evidence-Depth Roadmap Study

Agent-run on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning
longevity evidence-depth roadmap study (`settlement-006` Phase 4.3). The four
vendored Hub CSVs (`hub/longevity-coverage.csv`, `hub/site-summary.csv`,
`hub/closure-trade-summary.csv`, and `hub/counterfactual-cap-inc.csv`) were
copied byte-for-byte from the sibling `habitat-resource-sandbox` Phase 3
allocation snapshot at commit `27b8ed8c7a21daa17795bd61fb21335ac5a94143`
(branch `agy/settlement-006`) and pinned with SHA-256. No sibling repository
file was edited, staged, or committed by this step. No network request,
credential, Docker service, ML methods package, or deployment was used.

## Source Revisions

- **Hub allocation repository:** `habitat-resource-sandbox`
  - **Branch:** `agy/settlement-006`
  - **Commit:** `27b8ed8c7a21daa17795bd61fb21335ac5a94143` (short: `27b8ed8c`)
  - **Allocation schema:** `settlement-operations-allocation/4` (`scenario_id:
    "settlement-006"`, `horizon: "week"`, primary tie-break:
    `prefer_non_humanoid_stationary_first`)
- **Local Phase 2 contribution repository:** `regen-workbench`
  - **Branch:** `agy/settlement-006`
  - **Phase 2 Commit:** `66080b4a41e1e5af3c8e1c79ddc689527945543d` (short:
    `66080b4a`)
  - **Contribution schema:** `operations-contribution/4`
    (`examples/settlement-006/operations-contribution.json`, `zone_id:
    "medical-research"`, `1` capability, `2` tasks, `13` pending longevity
    links, `9` live dependencies, `0` retired dependencies)

## Vendored Hub CSVs, Sibling Phase-4 Studies & Cross-Pinned Digests

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `hub/longevity-coverage.csv` | Vendored byte-exact in this study (12-hallmark depth & owner-review matrix) | 13,079 | `7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a` |
| `hub/site-summary.csv` | Vendored byte-exact in this study (9-site baseline allocation & `s002` crosscheck) | 2,203 | `1b05b34a101a60f4ce982014cd9f19d3675774213e8256dca9b7b25a39923a34` |
| `hub/closure-trade-summary.csv` | Vendored byte-exact in this study (6-habitat bus closure + deep-space radiator/O2) | 8,409 | `35b575569169488e8d92e5d7fadd0c59c5988b72dbea6f9f9d8eb27b41210338` |
| `hub/counterfactual-cap-inc.csv` | Vendored byte-exact in this study (4-scenario × 9-site + total `CAP-INC` replay) | 11,704 | `bc39b6f51908caf6dbcbe7c8473b204e8fa582f126d1e1a22d8274f9923d794f` |
| `../settlement-006-owner-s3-review-packet-2026-12-02/hub/allocation.json` | Vendored canonical `settlement-operations-allocation/4` JSON (commit `27b8ed8c`) | 1,592,555 | `c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9` |
| `../settlement-006-owner-s3-review-packet-2026-12-02/worksheets/bioprinting-workbench.json` | Vendored `bioprinting-workbench` Owner S3 worksheet (commit `fb3dafbf`; pins `docs/method-recipes-audit.json` & EMBO Reports for Kurashima 2024) | 31,132 | `03f3e00ed9461f7cc34075f50127b41bb845c790e1f5739acf1fa540df7e8310` |
| `../settlement-006-owner-s3-review-packet-2026-12-02/PACKET.json` | Unified fail-closed 34-link Owner S3 Adjudication Packet | 233,053 | `cb19d10c1c837d853e9ec81f7221b0dabb34c286f0f4a92cc3f7280f0d68de58` |
| `../virtual-cell-tool-ecosystem-2026-12-02/catalog_snapshot.json` | Pinned 11-entry Virtual-Cell & Bio Foundation-Model ecosystem snapshot | 60,037 | `d6df35f3765105a73415dd88e1820a975c5e63faf8feb8e0d90bcde957d0f7f7` |
| `examples/settlement-006/scenario.json` | Canonical `settlement-operations-scenario/4` (read-only, untouched) | 16,069 | `ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8` |
| `examples/settlement-006/operations-contribution.json` | Local `regen-workbench` Phase 2 contribution (read-only, untouched) | 25,580 | `031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400` |
| `examples/settlement-006/owner-s3-worksheet.json` | Local `regen-workbench` Phase 2 Owner S3 worksheet (read-only, untouched) | 42,326 | `2caa9b5173a16a0d8f7d4fd167508e79563cc95ddb1179d1db71c6e273034382` |
| `config/foundation-models.json` | Local virtual-cell & structural model catalog (read-only, untouched) | 25,247 | `24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663` |
| `studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json` | Phase 2 epigenetic non-clock safety denominators audit (read-only, untouched) | 17,077 | `1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16` |
| `tools/data/research-progress.json` | Research Desk catalog (`29/29` verified cards, `52` artifacts; byte-untouched) | 41,835 | `875d63a84cde543c2bb2276e94c2262060ab60491d19c0ced48e58084c65ae99` |

### Hub Reference Companions (Read-Only in `habitat-resource-sandbox` Commit `27b8ed8c`)

- `allocation-report.md`: `18,777` B, SHA-256 `4444ad6db8f21fb89f8c77d553da0765031553cd706ac5a986102019b3f96d07`
- `counterfactual-task-assignments.csv`: `357,776` B, SHA-256 `785d21db1e35f1c907917fc5304212c91fd5c5d36f149415870b38f57a2bd8fa`
- `energy-thermal-overlay.csv`: `5,981` B, SHA-256 `91258a6c29a733860122159c8f7932dad87f58c2677cd7331429af1a7cfe512c`
- `humanoid-skill-gaps.csv`: `1,972` B, SHA-256 `9b7fb1d1f3ff490c8da1d4c50ba555e72c2c9fb7c65058e142b2d1213d8d1019`
- `task-assignments.csv`: `76,071` B, SHA-256 `3d7a84c5bf3f34e7f85f8b9bcfa8073255366a6bdcdb1528b795efbdc8535936`

## Upstream Repositories & Primary Literature Credited

- **Active longevity-contributing repositories (`7` repos, `39` unique links =
  `34` pending + `5` synthetic/curriculum N/A, `0` `E4`):**
  `anagen` (2), `artificial-womb-models` (2 N/A), `base-editing-evidence` (2),
  `bioprinting-workbench` (8 = 6 pending + 2 N/A),
  `geroscience-compound-atlas` (11), `regen-workbench` (13), and
  `uniStemCourseSimulators` (1 N/A).
- **Active operations repositories (`7` repos, `0` longevity links):**
  `aerial-workload-study`, `follow-me-drone-agent`, `habitat-resource-sandbox`,
  `humanoid-robotics`, `iris-color-without-contacts` (`G0..G7 not_met`,
  `longevity_links: []`), `open-construction-equipment`, and
  `rural-florida-agriculture`.
- **Retired `settlement-004` repositories pinned read-only (`6` repos, `0`
  dangling dependencies):** `open-perfusion-rig`, `organoid-oxygen-lab`,
  `organoid-phenotyping`, `regen-benchmark-kit`, `senescence-module-score`, and
  `senolytic-likeness-screen`.
- **Primary literature & data credits:** López-Otín et al. (2023) *Cell*
  `doi:10.1016/j.cell.2022.11.001`; Saul et al. (2022) *Nat Commun*
  `doi:10.1038/s41467-022-32552-1`; Fridman & Tainsky (2008) *Oncogene*
  `doi:10.1038/onc.2008.213`; Abad et al. (2013) *Nature* `PMID:24025773`;
  Ocampo et al. (2016) *Cell* `PMID:27984723`; Williams et al. (2021)
  `GSE164241` & `GSE173078`; Gill et al. (2022) `GSE165177` & Fleischer et al.
  (2018) `GSE113957`; ChEMBL mTOR (`CHEMBL2842`) benchmark & `2026-10-04`
  external holdout; ClinicalTrials.gov API v2 (`NCT05910450`, `NCT05914805`,
  `NCT06724614`, `NCT06972264`); `42` NCBI PubMed XML receipts + `PMC4076149`;
  `20/20` Europe PMC receipts; and open-source virtual-cell / folding model
  releases credited in `config/foundation-models.json`.

## Boundary & Non-Modification Guarantee

All four vendored Hub CSVs contain UTF-8 LF line endings with zero CR bytes
(`\r`) and zero host workspace paths. Zero modifications were made to
`tools/data/research-progress.json` (`29/29`), `tools/regen_cellxgene.py`,
`.env`, `examples/settlement-006/operations-contribution.json`,
`examples/settlement-006/owner-s3-worksheet.json`, `config/foundation-models.json`,
any `settlement-001..005` file, or the four pre-existing WIP files
(`PUBLIC_RESEARCH_DESK.md`, `tools/compare_progress.py`,
`tests/test_public_desk.py`, `implementation_plan.md`).

- `BG-001..015` remain **UNRESOLVED**; `sustainability` remains
  **`not_assessed`**; `physical_flight_ready=false`;
  `habitability_assessed=false`; `sterile_fluid_path=false`; `readiness=R0`.
- `0/12` hallmarks claim `E4_human_or_lifespan`; `34/39` empirical links remain
  `owner_review_status: "pending"` (`authorizing: false`,
  `agent_self_signs_detected: 0`); `scientific_review:
  not_established_by_this_tool`; `confirmatory_claim_allowed: false`.
