# Senescence vs. Non-Senescent Inflammatory Specificity Negative-Control Audit

> **AI-assisted personal hobby and learning study (`settlement-005`, agent-run
> 2026-12-02).** Computed offline using pure Python standard library
> (`analyze.py`) from 20 already-tracked files in `regen-workbench` with zero
> network calls, zero new methods packages, and zero modifications to prior
> studies or `tools/data/research-progress.json`.
> `scientific_review` remains `not_established_by_this_tool`,
> `confirmatory_claim_allowed` remains `false`, `e4_claim_allowed` remains
> `false`, `evidence_depth` is `E1_in_vitro_or_correlative`, and
> `owner_review_status` remains `pending`. No clinical, diagnostic,
> therapeutic, senolytic, or anti-aging claim is made.

## Purpose & Continuity Boundary

Between `settlement-004` and `settlement-005`, the sibling repository
`senescence-module-score` was retired locally and on GitHub (recorded read-only
in `examples/settlement-005/scenario.json` under `retired_repos`). That
repository previously held an important methodological specificity warning:
SASP- and cytokine-heavy transcriptomic senescence signatures such as SenMayo
can inflate strongly under **non-senescent inflammation** (previously noted in
connection with `GSE268487` inflammatory/SASP control ranking and our local
`GSE160356` frozen-evaluation binding in
`studies/senescence-endothelial-challenge/`).

Without adding a methods package inside `regen-workbench`, this offline audit
preserves and quantifies that non-senescent inflammatory specificity negative
control directly from already-tracked repository artifacts:

- Published senescence gene sets tracked in `tools/data/gene-sets/`:
  **SenMayo** (`125` human genes; Saul et al., *Nature Communications* 13:4827,
  2022, `doi:10.1038/s41467-022-32552-1`) and **Fridman senescence up/down**
  (`77` up / `13` down; MSigDB C2 v2025.1.Hs `M9143` / `M9487`, Fridman &
  Tainsky, *Oncogene* 27:5975–5987, 2008, `doi:10.1038/onc.2008.213`).
- Tracked gingival inflammation panel datasets and donor-omission tables from
  **`GSE164241`** (`13` healthy + `5` periodontitis inferred donors; Williams
  et al., *Cell* 2021, `doi:10.1016/j.cell.2021.05.013`;
  `studies/checklist-mechanisms-2026-10-19/aging/`) and **`GSE173078`** (`12`
  healthy + `12` gingivitis + `12` periodontitis bulk donors;
  `studies/checklist-followup-2026-10-19/aging/`).

## Key Quantitative Findings (`results.json`)

### 1. Exact Gene-Set Overlap: SenMayo vs. Fridman vs. Tracked Gingival Panels

Both `FRIDMAN_SENESCENCE_UP` (`77` genes) and `FRIDMAN_SENESCENCE_DN` (`13`
genes) match `tools/data/gene-sets/msigdb-c2-v2025.1.Hs-fridman-senescence.gmt`
symbol-for-symbol (`gmt_parity_exact: true`).

- **SenMayo (`125`) vs. Fridman UP (`77`):** only **`11` shared genes**
  (`ESM1`, `IGFBP1`–`IGFBP7`, `MMP1`, `NRG1`, `SERPINE1`; Jaccard `0.057592`,
  `8.80%` of SenMayo, `14.29%` of Fridman UP).
- **SenMayo (`125`) vs. Fridman DN (`13`):** **`0` shared genes**.
- **Canonical cell-cycle arrest markers (`CDKN1A`, `CDKN1C`, `CDKN2A`,
  `CDKN2B`, `CDKN2D`, `RBL2`, `TP53`):** **`7 / 7`** are members of
  `FRIDMAN_SENESCENCE_UP`, whereas **`0 / 7`** are members of `SenMayo`
  (`tools/data/gene-sets/senmayo-human.json` explicitly lists
  `orthogonal_not_members: ["CDKN1A", "CDKN2A"]`).

Mapping all 6 tracked fixed gingival panels (`40` unique genes across
`studies/aging-state-2026-10-11/derived/gingival-cell-atlas-GSE164241/gingival_fixed_panel_coverage.tsv`)
against the senescence signatures reveals heavy inflammatory/ECM-remodeling
overlap with SenMayo and near-zero overlap with Fridman:

| Tracked Gingival Panel | Genes (`n`) | Overlap w/ SenMayo (`125`) | Overlap w/ Fridman UP (`77`) | Overlap w/ Fridman DN (`13`) | Overlapping SenMayo Symbols |
| --- | ---: | ---: | ---: | ---: | --- |
| **`inflammation` (9-gene full)** | 9 | **7 / 9 (77.78%)** | **0 / 9 (0.00%)** | **0 / 9 (0.00%)** | `CCL2`, `CXCL8`, `ICAM1`, `IL1A`, `IL1B`, `IL6`, `TNF` |
| `inflammation` (`GSE173078` 8 exact; `CXCL8` missing) | 8 | **6 / 8 (75.00%)** | 0 / 8 (0.00%) | 0 / 8 (0.00%) | `CCL2`, `ICAM1`, `IL1A`, `IL1B`, `IL6`, `TNF` |
| `matrix_degradation` | 8 | **6 / 8 (75.00%)** | 1 / 8 (12.50%) | 0 / 8 (0.00%) | `MMP1`, `MMP2`, `MMP3`, `MMP9`, `MMP12`, `MMP13` |
| `matrix_inhibitors` | 3 | 1 / 3 (33.33%) | 0 / 3 (0.00%) | 0 / 3 (0.00%) | `TIMP2` |
| `structural_ecm` | 8 | 0 / 8 (0.00%) | 2 / 8 (25.00%) | 1 / 8 (12.50%) | *(none; Fridman UP: `COL1A2`, `FN1`; DN: `COL3A1`)* |
| `epithelial_barrier_identity` | 9 | 0 / 9 (0.00%) | 0 / 9 (0.00%) | 0 / 9 (0.00%) | *(none)* |
| `fibroblast_stromal_identity` | 9 | 0 / 9 (0.00%) | 1 / 9 (11.11%) | 1 / 9 (11.11%) | *(none; Fridman UP: `COL1A2`; DN: `COL3A1`)* |
| **All unique fixed-panel genes** | **40** | **14 / 40 (35.00%)** | **3 / 40 (7.50%)** | **1 / 40 (2.50%)** | 7 inflammation + 6 matrix degradation + `TIMP2` |

Only `NFKBIA` and `PTGS2` in the 9-gene inflammation panel sit outside SenMayo.
In `GSE173078`, `CXCL8` is absent under the exact symbol (`6 / 8 = 75.00%`
SenMayo overlap) and is restored via its official previous symbol `IL8`
(`HGNC:6025`) in the post-hoc 9-gene annotation sensitivity (`7 / 9 = 77.78%`
SenMayo overlap).

### 2. Donor-Omission Sign-Flip Fragility (`GSE164241` vs. `GSE173078`)

Across the tracked healthy-donor OLS age regressions (units: mean `log1p(CPM)`
per chronological decade; omission ranges are influence diagnostics, not
confidence intervals):

| Cohort & Estimand | Model | Donors (`n`) | Full Slope / Decade | Omission Fits | Sign Flips | Omission Range |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `GSE164241` observed partial RNA mixture (9g) | `all_healthy_age` | 13 | `+0.012570` | 13 | **3 / 13** (`health:143`, `148`, `184`) | `[-0.049639, +0.078318]` |
| `GSE164241` observed partial RNA mixture (9g) | `all_healthy_age_sex_version` | 13 | `-0.017653` | 13 | **2 / 13** (`health:144`, `238`) | `[-0.092601, +0.072332]` |
| `GSE164241` common-RNA partial mixture (9g) | `all_healthy_age` | 13 | `+0.028453` | 13 | **2 / 13** (`health:148`, `184`) | `[-0.021364, +0.081660]` |
| `GSE164241` common-RNA partial mixture (9g) | `all_healthy_age_sex_version` | 13 | `+0.019316` | 13 | **3 / 13** (`health:143`, `148`, `242`) | `[-0.045731, +0.100732]` |
| `GSE164241` fibroblasts lineage reference (9g) | `all_healthy_age` | 13 | `+0.087848` | 13 | **1 / 13** (`health:148`) | `[-0.026299, +0.157752]` |
| `GSE164241` fibroblasts lineage reference (9g) | `all_healthy_age_sex_version` | 13 | `+0.046130` | 13 | **2 / 13** (`health:148`, `184`) | `[-0.038574, +0.152042]` |
| `GSE173078` bulk exact-symbol (8g) | `female_age_batch` (primary) | 10 | `-0.245628` | 10 | 0 / 10 | `[-0.286701, -0.135165]` |
| `GSE173078` bulk exact-symbol (8g) | `all_healthy_age_sex_batch` | 12 | `-0.234433` | 12 | 0 / 12 | `[-0.271133, -0.122812]` |
| `GSE173078` bulk post-hoc `IL8->CXCL8` (9g) | `female_age_batch` | 10 | `-0.282083` | 10 | 0 / 10 | `[-0.342193, -0.147318]` |

Key fragility diagnostics:

1. **Every single tested `GSE164241` inflammation omission suite (`6 / 6`)
   exhibits at least one single-donor sign flip** (`13 / 78` omission fits flip
   sign overall), and adding sex/processing-version covariates alone flips the
   full observed partial-mixture slope from `+0.012570` to `-0.017653`.
2. **Cross-cohort sign discordance persists across estimands:** `GSE173078`
   healthy bulk inflammation slopes are uniformly negative across all four
   exact-symbol models (`-0.232162` to `-0.245628`) and all four post-hoc
   9-gene models (`-0.256898` to `-0.282083`), opposing both the unadjusted
   `GSE164241` slopes (`+0.012570` observed mixture, `+0.028453` common-RNA
   mixture, `+0.087848` fibroblast lineage) and the historical `GSE83382` bulk
   old-minus-young contrast (`+0.711341`). Numerical scales are never pooled
   across cohorts (`pooling_allowed: false`).

### 3. Non-Senescent Inflammatory Confound (Periodontitis & Gingivitis)

Although disease donors were strictly excluded from healthy age regressions in
both studies, scoring the retained periodontitis and gingivitis groups
directly demonstrates the non-senescent inflammatory specificity confound on
the SenMayo-overlapping cytokine subset:

- **`GSE164241` (`13` healthy vs. `5` periodontitis donors):**
  - `observed_partial_RNA_mixture`: healthy mean `4.181449` vs. periodontitis
    mean `5.125857` (delta **`+0.944408`** mean `log1p(CPM)` — **`75.13×`**
    the one-decade healthy age slope of `+0.012570`).
  - `common_RNA_weight_partial_mixture`: healthy mean `4.224200` (max
    `4.848995`) vs. periodontitis mean `5.240166` (min `5.045648`, delta
    **`+1.015966`**) — **completely disjoint donor score ranges** between
    healthy and periodontitis donors (`donor_ranges_disjoint: true`).
  - `lineage_reference_same_donors` (`fibroblasts_all`): healthy mean
    `3.502674` vs. periodontitis mean `4.496515` (delta **`+0.993841`**).
  - **7 SenMayo-member inflammation genes alone:** `6 / 7` increase sharply in
    periodontitis (`IL1A` `+1.536084`, `IL1B` `+1.524729`, `CXCL8`
    `+1.472436`, `IL6` `+0.958214`, `ICAM1` `+0.712065`, `TNF` `+0.688018`;
    only `CCL2` decreases `-0.433122`), yielding a mean 7-gene SenMayo-subset
    elevation of **`+0.922632`** (observed mixture) and **`+0.999956`**
    (common-RNA mixture). The 2 non-SenMayo panel genes also rise (`PTGS2`
    `+1.502477`, `NFKBIA` `+0.538771`; mean `+1.020624`).
- **`GSE173078` (`12` healthy vs. `12` gingivitis vs. `12` periodontitis bulk
  donors):**
  - Exact 8-gene panel (`6 / 8` SenMayo): Healthy `2.556961`, Gingivitis
    `2.910954` (`+0.353993`), Periodontitis `2.919943` (`+0.362982`).
  - Post-hoc 9-gene panel (`7 / 9` SenMayo with `IL8->CXCL8`): Healthy
    `2.613053`, Gingivitis `3.042750` (`+0.429697`), Periodontitis `3.063410`
    (`+0.450357`).
  - **6 exact SenMayo-member inflammation genes alone:** `5 / 6` rise in
    periodontitis (`IL1B` `+0.774950`, `IL1A` `+0.693427`, `IL6` `+0.391606`,
    `ICAM1` `+0.359988`, `TNF` `+0.278292`; `CCL2` `-0.097302`), averaging
    **`+0.400160`** in periodontitis and **`+0.436048`** in gingivitis —
    moving strongly **upward** under non-senescent bacterial gingival
    inflammation in the very cohort where healthy chronological age slopes move
    **downward**.

## Methodological Specificity Guardrail & Claim Limits

1. **Why SenMayo alone cannot identify cellular senescence in inflammatory
   tissues:** Because `7 / 9` (`77.78%`) of the tracked gingival inflammation
   panel and `6 / 8` (`75.00%`) of the matrix-degradation panel are literal
   members of SenMayo while canonical cell-cycle arrest markers (`CDKN1A`,
   `CDKN2A`) are excluded from SenMayo, acute or chronic non-senescent tissue
   inflammation (periodontitis, gingivitis, immune infiltration, infection)
   directly inflates SASP-heavy senescence module scores.
2. **Mandatory orthogonal controls before claiming `cellular_senescence`:**
   - Pair any SASP-dominated transcript signature with orthogonal cell-cycle
     arrest markers excluded from SenMayo (`CDKN1A`/p21, `CDKN2A`/p16, `LMNB1`
     loss, absence of `MKI67`/Ki-67 or EdU/BrdU proliferation, and DNA-damage
     foci / SA-beta-gal controls).
   - Include non-senescent inflammatory negative-control cohorts (such as
     periodontitis/gingivitis or LPS/cytokine-stimulated proliferating cells)
     to establish false-positive specificity bounds.
   - Report leave-one-donor-out sign flips and covariate/composition
     sensitivities before interpreting chronological-age trends.
3. **Scope boundary:** This study is strictly a descriptive offline
   gene-overlap and negative-control audit (`evidence_level:
   literature_evidence_only`, `evidence_depth: E1_in_vitro_or_correlative`,
   `scientific_review: not_established_by_this_tool`,
   `confirmatory_claim_allowed: false`, `0` `E4_human_or_lifespan` claims,
   `owner_review_status: pending`). It does not validate SenMayo, Fridman, any
   aging clock, or any clinical/senolytic intervention.

## Offline Reproduction

```bash
python3 -B studies/senescence-inflammatory-negative-control-2026-12-02/analyze.py \
  --out studies/senescence-inflammatory-negative-control-2026-12-02/results.json

python3 -B studies/senescence-inflammatory-negative-control-2026-12-02/analyze.py --check
```
