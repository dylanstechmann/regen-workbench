# Settlement-006 Longevity Evidence-Depth Roadmap Study (2026-12-02)

> **AI-assisted personal hobby and learning synthesis (`settlement-006` Phase 4.3, agent-compiled 2026-12-02).**
> Built strictly from vendored Phase-3 `habitat-resource-sandbox` CSVs (commit `27b8ed8c7a21daa17795bd61fb21335ac5a94143`),
> the unified fail-closed 34-link Owner `S3` Adjudication Packet
> ([`../settlement-006-owner-s3-review-packet-2026-12-02/PACKET.md`](../settlement-006-owner-s3-review-packet-2026-12-02/PACKET.md)),
> and the Research Desk Virtual-Cell & Bio Foundation-Model Ecosystem Blueprint
> ([`../virtual-cell-tool-ecosystem-2026-12-02/CROSS_REPO_INTEGRATION_MATRIX.md`](../virtual-cell-tool-ecosystem-2026-12-02/CROSS_REPO_INTEGRATION_MATRIX.md)).
>
> **"Eternal youth" is stated strictly as a long-term research aspiration**, never as a clinical,
> therapeutic, anti-aging, wet-lab protocol, or operational readiness claim.
> `BG-001..015` remain **UNRESOLVED**, `sustainability` remains **`not_assessed`**,
> `physical_flight_ready` remains **`false`**, `habitability_assessed` remains **`false`**,
> `sterile_fluid_path` remains **`false`**, `scientific_review` remains
> **`not_established_by_this_tool`**, `confirmatory_claim_allowed` remains **`false`**,
> `0/12` hallmarks claim `E4_human_or_lifespan`, and `34/39` empirical links remain
> `owner_review_status: "pending"` (`authorizing: false`, `agent_self_signs_detected: 0`).

---

## 1. Wave Progression (`settlement-005` -> `settlement-006`) & Portfolio Scale

`settlement-006` preserves the consolidated **`14`-active-repository** architecture
(`6` retired `settlement-004` repos pinned read-only in `scenario.retired_repos`;
**`0` dangling retired-repo dependencies**; `83` live dependencies;
`bioprinting-workbench` as sole active `bio-lab` repo) while introducing four
major governance, calibration, and operations upgrades:

| Dimension | `settlement-005` (`77cce813`) | `settlement-006` (`27b8ed8c`) | Delta & Significance |
| --- | ---: | ---: | --- |
| Active / Retired repos | 14 / 6 (`0` dangling) | 14 / 6 (`0` dangling) | Preserved clean consolidation |
| Sites / Task definitions / Units | 9 / 75 / 270 | 9 / 77 / 283 | `+2` task defs, `+13` `(task, site)` units |
| Capabilities | 31 | 31 | Unchanged synthetic R0 fleet |
| Total weekly demand (h/wk) | `718.152354` | `722.902354` | `+4.75` h/wk (`+4.75` automated; `0` crew increase) |
| Baseline automated / crew (h/wk) | `347.652354` / `370.5` | `352.402354` / `370.5` | Auto frac `0.484093` -> `0.487483`; `S3` floor `151` |
| Primary tie-break policy | `standard` | `prefer_non_humanoid_stationary_first` | `0` `fab_bay -> humanoid` displacement; saves `65`/`0`/`6`/`102` kWh/wk |
| Unique longevity links | `38` | **`39`** | `+1` (`bioprinting-workbench` split `nad-precursor-translation-limits` from synthetic oxygen model) |
| Pending empirical links | `33` (`0` reviewed) | **`34`** (`0` reviewed) | All `34` now compiled 1-to-1 into fail-closed Owner `S3` Packet |
| Synthetic / curriculum N/A links | `5` | **`5`** | Cleanly separated (`2` womb, `2` bioprint, `1` curriculum) |
| Research-covered / Non-thin / Thin | `12/12` / `7/12` / `5/12` | **`12/12` / `7/12` / `5/12`** | Exact `settlement-004/005` thin predicate preserved |
| `E0`-only / Single-repo / `E4` claimed | `0` / `0` / `0` | **`0` / `0` / `0`** | Strict zero-overclaiming maintained |
| Fail-closed Owner `S3` worksheets | Not yet emitted | **`5` repos (`34/34` links)** | `authorizing=false`, `agent_self_signs_detected=0` |
| Virtual-cell Desk catalog (`in_silico`) | Not yet cataloged | **`11` entries (`7` VC + `4` provider)** | Strictly separated (`confirmatory_claim_allowed=false`) |

---

## 2. Complete 12-Hallmark Evidence-Depth & Owner-Review Matrix

All figures below match [`hub/longevity-coverage.csv`](hub/longevity-coverage.csv)
(`13,079` B, SHA-256 `7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a`)
and the canonical Hub `allocation.json` under López-Otín et al. (2023), *Cell*
186(2):243–278 (`doi:10.1016/j.cell.2022.11.001`).

### Primary 12-Hallmark Coverage, Depth & `owner_review_status` Table

| Hallmark | Non-Ed Links | Non-Ed Repos | Highest Research Depth | Thin? | `E4` / `E3` / `E2` / `E1` / `E0` / `IS` / `CUR` | Pending / Reviewed / NA | Lab (h/wk) | Auto (h/wk) | Crew (h/wk) |
| --- | ---: | ---: | --- | :---: | --- | ---: | ---: | ---: | ---: |
| `genomic_instability` | 4 | 3 | `E3_in_vivo_model` | `false` | `0 / 1 / 1 / 2 / 0 / 0 / 1` | `4 / 0 / 1` | 84 | 40 | 44 |
| `telomere_attrition` | 2 | 2 | `E3_in_vivo_model` | **`true`** | `0 / 1 / 0 / 1 / 0 / 0 / 1` | `2 / 0 / 1` | 87.5 | 41.5 | 46 |
| `epigenetic_alterations` | 3 | 3 | **`E1_in_vitro_or_correlative`** | **`true`** | `0 / 0 / 0 / 3 / 0 / 0 / 1` | `3 / 0 / 1` | 87.5 | 41.5 | 46 |
| `loss_of_proteostasis` | 2 | 2 | `E3_in_vivo_model` | **`true`** | `0 / 1 / 0 / 1 / 0 / 0 / 1` | `2 / 0 / 1` | 87.5 | 41.5 | 46 |
| `disabled_macroautophagy` | 2 | 2 | `E3_in_vivo_model` | **`true`** | `0 / 1 / 0 / 1 / 0 / 0 / 1` | `2 / 0 / 1` | 101.5 | 55.5 | 46 |
| `deregulated_nutrient_sensing` | 3 | 3 | `E3_in_vivo_model` | `false` | `0 / 2 / 0 / 1 / 0 / 0 / 1` | `3 / 0 / 1` | 101.5 | 55.5 | 46 |
| `mitochondrial_dysfunction` | 5 | 3 | `E3_in_vivo_model` | `false` | `0 / 3 / 0 / 1 / 0 / 1 / 1` | `4 / 0 / 2` | 87.5 | 41.5 | 46 |
| `cellular_senescence` | 4 | 3 | `E3_in_vivo_model` | `false` | `0 / 1 / 0 / 3 / 0 / 0 / 1` | `4 / 0 / 1` | 87.5 | 41.5 | 46 |
| `stem_cell_exhaustion` | 4 | 3 | `E3_in_vivo_model` | `false` | `0 / 2 / 0 / 1 / 0 / 1 / 1` | `3 / 0 / 2` | 153 | 56 | 97 |
| `altered_intercellular_communication` | 5 | 4 | `E3_in_vivo_model` | `false` | `0 / 1 / 1 / 1 / 0 / 2 / 1` | `3 / 0 / 3` | 122.5 | 62.5 | 60 |
| `chronic_inflammation` | 3 | 2 | `E3_in_vivo_model` | `false` | `0 / 1 / 0 / 2 / 0 / 0 / 1` | `3 / 0 / 1` | 87.5 | 41.5 | 46 |
| `dysbiosis` | 2 | 2 | `E3_in_vivo_model` | **`true`** | `0 / 1 / 0 / 1 / 0 / 0 / 1` | `2 / 0 / 1` | 87.5 | 41.5 | 46 |

*Note:* Per-hallmark weekly hours sum across all `(task, site)` units tagging that hallmark and are non-disjoint across hallmarks. Deduplicated unique longevity-tagged task hours across the portfolio are `256` h/wk total (`124` h/wk baseline automated [`48.44%`], `132` h/wk crew = `24` h/wk `<= S2` + `108` h/wk `S3` floor, `0` unallocated).

### Honest Classification of the `5/12` Thin Hallmarks vs. `7/12` Non-Thin Hallmarks

- **`7/12` non-thin hallmarks** (`>= 3` non-educational links and `highest_research_evidence_depth >= E2`):
  `genomic_instability` (4 links / 3 repos), `deregulated_nutrient_sensing` (3 / 3),
  `mitochondrial_dysfunction` (5 / 3 — reinforced by `bioprinting-workbench:nad-precursor-translation-limits`),
  `cellular_senescence` (4 / 3 — protected by Study A's `GSE164241` inflammatory specificity guard),
  `stem_cell_exhaustion` (4 / 3), `altered_intercellular_communication` (5 / 4),
  and `chronic_inflammation` (3 / 2).
- **`5/12` honestly thin hallmarks** (exact `settlement-004/005` predicate preserved):
  1. **`epigenetic_alterations`** (`3` non-ed links across `3` repos, **intentionally locked at `E1_in_vitro_or_correlative`**): thin by epistemic depth ceiling rather than link count, because epigenetic clocks do not establish safe functional rejuvenation.
  2. **`telomere_attrition`**, **`loss_of_proteostasis`**, **`disabled_macroautophagy`**, and **`dysbiosis`** (`2` non-ed links across `2` repos each: `geroscience-compound-atlas` `E3` dossier + `regen-workbench` `E1` denominator audit): honestly flagged thin because a 3rd independent repository has not yet contributed primary empirical evidence.

---

## 3. Deep-Dive Highlights Across Participating `settlement-006` Repositories

### A. Unified Fail-Closed 34-Link Owner `S3` Adjudication Packet (`regen-workbench`)

All `34` pending empirical links across `5` repositories (`11 + 13 + 6 + 2 + 2 = 34`)
are now compiled and cross-verified 1-to-1 against Hub `allocation.json` in
[`studies/settlement-006-owner-s3-review-packet-2026-12-02/`](../settlement-006-owner-s3-review-packet-2026-12-02/PACKET.md):

- **Fail-closed anti-rubber-stamp enforcement:** `authorizing: false`,
  `human_adjudication_required: true`, `agent_self_sign_forbidden: true`,
  `agent_self_signs_detected: 0`, `links_pending_owner_review: 34`,
  `links_reviewed: 0`, `e4_links_count: 0`, and `154` receipt-pin entries
  format-verified (`27/27` local `regen-workbench` pins byte-verified on disk;
  `PACKET.json` SHA-256 `cb19d10c1c83…`, `bioprinting-workbench` worksheet
  SHA-256 `03f3e00ed946…` at commit `fb3dafbf`).
- **Actionable triage bands:**
  - **P1 (Ranks 1–8):** `4` `geroscience-compound-atlas` `needs_reading` verdict
    links (Epitalon row 57, Berberine row 46 + mTOR calibration failure, NMN row
    37 `PMC4076149`, Curcumin row 49), the `anagen` 30-day VDPHL01 staleness
    deadline (`2027-01-01`), and all `3` `epigenetic_alterations` `E1`-lock
    links.
  - **P2 (Ranks 9–15):** Remaining `7` links covering the other four thin
    hallmarks (`telomere_attrition`, `loss_of_proteostasis`,
    `disabled_macroautophagy`, `dysbiosis`).
  - **P3 (Ranks 16–24):** `9` high-depth (`E3`/`E2`) non-thin links requiring
    owner verification of claim limits and zero-`E4` caps.
  - **P4 (Ranks 25–34):** `10` non-thin `E1` methodological guards and scope
    boundaries (including Study A SenMayo/Fridman inflammatory guard and newly
    separated `bioprinting-workbench:nad-precursor-translation-limits`).
- **Clean 5-link separation:** The `5` `not_applicable_synthetic_or_curriculum`
  links (`2` `artificial-womb-models`, `2` `bioprinting-workbench` diffusion
  models, `1` `uniStemCourseSimulators` curriculum) are kept cleanly outside the
  owner adjudication queue for `34 + 5 = 39` unique total links.

### B. `epigenetic_alterations` Strictly Locked at `E1_in_vitro_or_correlative`

`regen-workbench`'s Phase-2 study
([`studies/epigenetic-chromatin-safety-denominators-2026-12-02/REPORT.md`](../epigenetic-chromatin-safety-denominators-2026-12-02/REPORT.md),
`audit.json` SHA-256 `1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16`)
establishes why `epigenetic_alterations` remains locked at `E1` across
`regen-workbench`, `geroscience-compound-atlas`, and `bioprinting-workbench`:

- Local `GSE165177` / `GSE113957` day-13 fibroblast paired reanalysis (`n = 2`
  donor lines) shows `+1.65 log2-RPM` on four collagens alongside near-null
  `+0.096 log2-RPM` broad age-opposing shift (`51.4%` across 183 genes) and
  **`+1.76 log2-RPM` pluripotency-panel shift** (`POU5F1`/`SOX2`).
- Four non-clock pillars are mandatory before any future depth upgrade can even
  be considered by human owner `S3` review:
  1. Donor-level **`ATAC-seq` / `snATAC-seq` chromatin accessibility** and
     heterochromatin (`H3K9me3`/`LINE-1`) integrity;
  2. **Somatic cell-identity retention** distinguishing vector vs. endogenous
     pluripotency reactivation and clonal `TP53`/aneuploidy expansion;
  3. **Full-necropsy teratoma, dysplasia & tumorigenesis denominators**
     (intention-to-treat wild-type cohorts; anchored by **Abad et al. 2013**,
     `PMID:24025773` lethal OSKM teratoma control at `E0`, and **Ocampo et al.
     2016**, `PMID:27984723` abstract-only + accelerated-progeria `LAKI` scope
     limit);
  4. **Post-withdrawal functional durability** measured independently of DNA
     methylation clocks.

### C. `geroscience-compound-atlas`: mTOR External Holdout Calibration Failure & `4/4` `needs_reading` Verdicts

`geroscience-compound-atlas` (`11` pending links; `45`-entry dossier study backed
by `42` live PubMed XML receipts + `PMC4076149`; `curated_evidence.csv` `57`
rows unmodified and withheld at `E0`) added a decisive probability-calibration
diagnostic (`docs/mtor-calibration-audit-2026-12-02/calibration_audit.json`,
SHA-256 `056b5d1703550e3d14a2c9e76de2b00ee160270697ca3ad8c0cac902fbbb0ed7`):

| Evaluation Setting | Model | Mean AUROC | Mean Brier | Brier Skill Score | Equal-Width ECE | Inactives Scored `>= 0.80` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Internal Scaffold (frozen, `n=561`) | `LogisticRegression` | `0.9735` | `0.048601` | `+0.668058` | `0.067340` | `11.62%` |
| Internal Scaffold (frozen, `n=561`) | `HistGradientBoosting` | `0.9434` | `0.081965` | `+0.442567` | `0.094835` | `26.87%` |
| Internal Random (frozen, `n=561`) | `LogisticRegression` | `0.8912` | `0.092267` | `+0.306076` | `0.102282` | `25.93%` |
| Internal Random (frozen, `n=561`) | `HistGradientBoosting` | `0.8766` | `0.115933` | `+0.128091` | `0.126101` | `40.74%` |
| **External Holdout `2026-10-04` (`n=2,910`)** | **`LogisticRegression`** | **`0.5508`** | **`0.164270`** | **`-0.258885`** | **`0.147329`** | **`59.99%`** |
| **External Holdout `2026-10-04` (`n=2,910`)** | **`HistGradientBoosting`** | **`0.4736`** | **`0.178717`** | **`-0.369603`** | **`0.183708`** | **`70.97%`** |

- **Takeaway:** Strong internal scaffold metrics completely failed external
  transfer across `2,731` structures / `170` source documents due to joint
  resolution collapse (`0.0047` / `0.0046`) and severe overconfidence on
  out-of-distribution negatives (even internally, `CHEMBL575929` with true
  `pChEMBL 5.22` received `0.9997`). Frozen ChEMBL mTOR classifiers remain
  strictly unqualified for compound prioritization, reinforcing why every
  virtual-cell and ligand model in `regen-workbench` stays capped at
  `in_silico_or_synthetic_only`.
- **`4/4` `needs_reading` verdicts queued at Ranks 1–4 of the Owner S3 Packet:**
  row 57 Epitalon (`PMID:14501183`, `does_not_substantiate`), row 46 Berberine
  (`PMID:15545992` -> replacement `PMID:16873688`, `does_not_substantiate`),
  row 37 NMN (`PMID:24360282` / `PMC4076149`,
  `partially_substantiated_biochemical_only`), and row 49 Curcumin
  (`PMID:19149749` -> replacement `PMID:10477620`, `does_not_substantiate`).

### D. `anagen`: Live ClinicalTrials.gov API v2 Check & 30-Day Staleness Countdown

`anagen` (`2` pending links: `stem_cell_exhaustion` `E3` and
`altered_intercellular_communication` `E2`, `0` `E4` claims) executed a live
read-only ClinicalTrials.gov API v2 snapshot on `2026-12-02`
(`examples/settlement-006/registry-check-2026-12-02.json`, leaving static atlas
pages `docs/index.html`, `docs/atlas.js`, and `docs/data/vdphl01.json`
untouched):

- **`4/4` HTTP 200 responses, `0` changes vs. `2026-10-08` baseline, `0` posted
  results:**
  - `NCT05910450` (Clascoterone `SCALP-1`, Phase 3): `COMPLETED`, `n = 703`
    ACTUAL, `hasResults = false`
  - `NCT05914805` (Clascoterone `SCALP-2`, Phase 3): `COMPLETED`, `n = 762`
    ACTUAL, `hasResults = false`
  - `NCT06724614` (`VDPHL01` Study 302, Phase 2/3): `ACTIVE_NOT_RECRUITING`,
    `n = 480` ESTIMATED, `hasResults = false`
  - `NCT06972264` (`VDPHL01` Study 304, Phase 3): `ACTIVE_NOT_RECRUITING`,
    `n = 480` ESTIMATED, estimated primary completion `2026-12`, `hasResults =
    false`
- **30-day `VDPHL01` staleness countdown:** `review_date: 2026-10-03` (`60` days
  old on `2026-12-02`, `max_age_days: 90`) -> **`staleness_boundary_date:
  2027-01-01`** (`first_stale_date: 2027-01-02`). Ranked **#5 (P1)** in the
  Owner S3 Packet so clinical registry reassessment happens before staleness.

### E. `bioprinting-workbench`, `base-editing-evidence`, and `iris-color-without-contacts`

- **`bioprinting-workbench` (`bio-lab`, `8` links = `6` pending `E1` + `2`
  `in_silico`):** Separated `bioprinting-workbench:nad-precursor-translation-limits`
  (`E1`, `pending`) from `oxygen-diffusion-cross-geometry-boundary` (`in_silico`,
  `not_applicable`), lifting portfolio total links to `39` (`34` pending), and
  pinned `docs/method-recipes-audit.json` & EMBO Reports for Kurashima 2024 in
  its synced Owner `S3` worksheet (`31,132` B, commit `fb3dafbf`, SHA-256
  `03f3e00ed9461f7cc34075f50127b41bb845c790e1f5739acf1fa540df7e8310`).
  Exploratory virtual-cell hooks (`LUNA`, `CellGemma`, `Arc State ST/SE`,
  `Arc Stack`) remain strictly local, unexecuted `unsupported-foreign` metadata
  under `bioprinting-workbench/research-exchange/1`.
- **`base-editing-evidence` (`gene-editing-evidence`, `2` pending links):**
  Pins `20/20` Europe PMC receipts and `54` observations across `23` studies
  (`27/54` undocumented independent units; `descriptive_only=true`,
  `confirmatory_claim_allowed=false`) alongside `CORRECTION_SCOPE.md`.
- **`iris-color-without-contacts` (`medical-research`, `0` longevity links):**
  Maintains `longevity_links: []`, **`G0..G7 not_met`**, `committed_spend_usd:
  0`, `human_intervention_authorized: false`, and mandatory `old_fraction`
  isotope readout invariants; virtual-cell triage hooks (`CellGemma`, `Arc State
  ST/SE`, `Tahoe-x1`, `LUNA`) remain strictly `in_silico_or_synthetic_only`.

### F. Virtual-Cell & Bio Foundation-Model Ecosystem — Strict Separation

The Research Desk's `11`-entry foundation-model catalog
(`config/foundation-models.json`, SHA-256 `24e540fcb2ad…`, analyzed in
[`studies/virtual-cell-tool-ecosystem-2026-12-02/`](../virtual-cell-tool-ecosystem-2026-12-02/CROSS_REPO_INTEGRATION_MATRIX.md))
maps **Google CellGemma (`google/cellgemma-e4b`)**, **Arc State (`ST` & `SE`)**,
**Arc Stack**, **Tahoe-x1**, **LUNA (EPFL MLBio)**, **C2S-Scale**, **NVIDIA
BioNeMo NIM (`OpenFold3`, `Boltz-2`)**, **JapanFold**, and **OMTX** across
regenerative medicine/anti-aging, bioprinting, and cosmetic/oral mini-organs
(hair `anagen`, iris `iris-color-without-contacts`, and mouth/dental
`GSE164241`/`GSE173078`/`iPS-PDL`). All `11` models are permanently capped at
**`in_silico_or_synthetic_only`** with `confirmatory_claim_allowed: false`,
`license_review_required: true`, and **zero** contribution to empirical
hallmark counts or `E1`–`E4` depth upgrades.

---

## 4. Operations Allocator v4, Stationary-First Tie-Break & Phase-1 Closure Trades

### Per-Site Baseline Allocation (`hub/site-summary.csv`, `prefer_non_humanoid_stationary_first`)

| Site | Tier | Units | Demand (h/wk) | Automated (h/wk) | Crew (h/wk) | `<= S2` Crew | `S3` Floor | Auto Frac | Adjusted 14-Repo `s002` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `earth-subsurface` | `priority_integrated` | 43 | 120.948568 | 59.948568 | 61 | 39.5 | 21.5 | 0.495653 | `within_active_14_repo_adjusted_surplus` |
| `moon-subsurface` | `priority_integrated` | 33 | 92.236927 | 35.736927 | 56.5 | 36 | 20.5 | 0.387447 | `within_active_14_repo_adjusted_surplus` |
| `mars-subsurface` | `priority_integrated` | 35 | 96.049548 | 39.049548 | 57 | 36 | 21 | 0.406556 | `within_active_14_repo_adjusted_surplus` |
| `earth-underwater` | `comparative_exploration` | 33 | 82.5012 | 35.0012 | 47.5 | 27 | 20.5 | 0.424251 | `within_active_14_repo_adjusted_surplus` |
| `orbital-station` | `comparative_exploration` | 37 | 82.564275 | 39.064275 | 43.5 | 22.5 | 21 | 0.473138 | `within_active_14_repo_adjusted_surplus` |
| `satellite-platform` | `comparative_exploration` | 2 | 4 | 4 | 0 | 0 | 0 | 1 | `within_active_14_repo_adjusted_surplus` |
| `sky-island` | `comparative_exploration` | 40 | 95.882218 | 48.382218 | 47.5 | 26 | 21.5 | 0.504601 | `within_active_14_repo_adjusted_surplus` |
| `earth-surface-rural-florida` | `terrestrial_field_site` | 29 | 89.769618 | 61.769618 | 28 | 17.5 | 10.5 | 0.68809 | `no_baseline` |
| `deep-space-ship` | `comparative_transit_ledger` | 31 | 58.95 | 29.45 | 29.5 | 15 | 14.5 | 0.499576 | `no_baseline` |
| **Portfolio Total** | **9 sites** | **283** | **722.902354** | **352.402354** | **370.5** | **219.5** | **151** | **0.487483** | **`7/7` baseline sites clear** |

### Counterfactual 4-Scenario `CAP-INC` Trajectory (`hub/counterfactual-cap-inc.csv`, R0 Simulation-Only)

| Scenario | Automated (h/wk) | Crew (h/wk) | `<= S2` Rem | Auto Frac | Humanoid Alloc / Cap (h/wk) | Fab Bay (h/wk) | Sat Sites | Pocket Pal Cap / Alloc (kWh/wk) | Unique Longevity Auto Frac | Charging Saved vs. Legacy `standard` (kWh/wk) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_r0` | 352.402354 | 370.5 | 219.5 | 0.487483 | 76 / 300.38001 | 80.652354 | 0 | 600.76002 / 152 | 0.484375 | **65** |
| `post_cap_inc_same_fleet` | 548.082361 | 174.819993 | 23.819993 | 0.758169 | 271.680007 / 300.38001 | 80.652354 | 3 | 600.76002 / 543.360014 | 0.552734 | **0** |
| `post_cap_inc_targeted_fleet_relief` | 571.902354 | 151 | 0 | 0.79112 | 295.5 / 405.38001 | 80.652354 | 0 | 810.76002 / 591 | 0.578125 | **6** |
| `post_cap_inc_full_fleet_relief` | 571.902354 | 151 | 0 | 0.79112 | 295.5 / 594.38001 | 80.652354 | 0 | 1188.76002 / 591 | 0.578125 | **102** |

*Boundary flags on all 40 rows of `hub/counterfactual-cap-inc.csv`:*
`counterfactual_simulation_only=true`, `readiness=R0`,
`physical_operation_authorized=false`, `sterile_fluid_path=false`,
`gates_status=BG-001..015 UNRESOLVED`.

### Integrated Phase-1 Physical Closure Trades (`hub/closure-trade-summary.csv`)

1. **6-Habitat Shared Electrical Bus Closure (`habitat-bus-closure-study/1`,
   SHA-256 `56b808f8bb82…`):** `360` kWh/d CEA dehumidification dominates the
   three `1.0x` subsurface habitats (`36.87–37.97%` of total 14-repo demand;
   `28.93–37.97%` across all 6 scaled enclosed habitats at `0.25x–1.0x`);
   upgrading LEDs alone (`2.4 -> 3.5–4.0 umol/J`) closes only `6.03–8.87%` of
   the uncoupled deficit (`7.52–8.77%` thermally coupled at `4.0 umol/J`). With
   `+8%` thermal-rejection coupling, `earth-subsurface` (`37.94` kWe),
   `moon-subsurface` (`37.68` kWe; `104.9 t` Li-ion dark bank), and
   `mars-subsurface` (`37.67` kWe; `56.9 t` Li-ion dust bank) require
   site-matched continuous generation (e.g., `~36–38` kWe surface fission on
   Moon/Mars), while `earth-underwater` (`21.96` kWe), `sky-island` (`10.70`
   kWe), `orbital-station` (`9.66` kWe), and `satellite-platform` (`0.43` kWe)
   follow site-specific umbilical/hybrid/solar architectures.
2. **Deep-Space Radiator & O2 Closure (`deep-space-radiator-o2-closure/1`,
   SHA-256 `b1bf34a7712a…`, `physical_flight_ready=false`):** Passive `290 K`
   radiator expansion dominates vapor-compression heat pumps across all three
   sink temperatures (`50`/`200`/`240 K`: `+L4` required areas `53.93` / `69.63`
   / `101.48` m², adding `39.27` / `196.31` / `514.84` kg at `10` kg/m² with `0`
   kW compressor power). Under O2 closure stoichiometry, standard ISS-style
   OGA+Sabatier with makeup water electrolysis recovers **`50.0%`** (`10.08`
   kg/d O2, utilizing `60.171495%` of exhaled CO2; exceeding `50.0%` up to the
   `83.095825%` pure chemical CO2 stoichiometric ceiling requires methane
   pyrolysis, Bosch, or carbon-formation H2 recovery), while water-matched
   breakeven sits at **`53.878348%` O2** (`258.116556` d endurance); a tank-only
   alternative adds `252.27` kg dry mass (`520.94` kg hydrolox wet mass at
   `450` s / `3.2` km/s).

---

## 5. Next-Wave Priorities (`settlement-007` Owner-Gated Learning Roadmap)

1. **Execute Personal Human Owner `S3` Adjudication Using the 34-Link Packet:**
   Start with Band **P1 (Ranks 1–8)** — resolve `geroscience-compound-atlas`
   `4/4` `needs_reading` rows before any `curated_evidence.csv` edits, review
   `anagen` `VDPHL01` (`NCT06724614`/`NCT06972264`) **before `2027-01-01`**, and
   confirm the standing `E1` lock on all `3` `epigenetic_alterations` links.
2. **Preserve Honest Depth Ceilings & Expand Independent 3rd-Repo Corroboration
   Only With Primary Receipts:** Keep `0/12` `E4_human_or_lifespan` until real
   human functional/lifespan trials are personally verified; keep
   `epigenetic_alterations` locked at `E1` unless all 4 non-clock pillars pass;
   target independent 3rd-repo primary empirical evidence for the remaining 4
   thin hallmarks (`telomere_attrition`, `loss_of_proteostasis`,
   `disabled_macroautophagy`, `dysbiosis`).
3. **Run Virtual-Cell Tools Strictly Under Negative-Control & Holdout Discipline:**
   Apply the `geroscience-compound-atlas` mTOR external calibration failure lesson
   and `regen-workbench` `GSE164241` inflammatory specificity guard to every
   exploratory `CellGemma`, `Arc State`, `Arc Stack`, `Tahoe-x1`, `LUNA`,
   `C2S-Scale`, `OpenFold3`/`Boltz-2`, `JapanFold`, or `OMTX` experiment —
   keeping all model outputs strictly `in_silico_or_synthetic_only` and decoupled
   from static atlases (`anagen`), gated optics/melanin plans
   (`iris-color-without-contacts`, `G0..G7 not_met`), and empirical hallmark
   counts.
4. **Preserve Standing Non-Readiness & Research Desk Invariants:**
   Keep `BG-001..015` UNRESOLVED, `sustainability: not_assessed`,
   `physical_flight_ready=false`, `habitability_assessed=false`, `R0` /
   `sterile_fluid_path=false`, and `tools/data/research-progress.json`
   byte-verified (`29/29`).
