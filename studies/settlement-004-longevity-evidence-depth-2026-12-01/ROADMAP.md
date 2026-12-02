# Settlement-004 Longevity Evidence-Depth Roadmap Study (2026-12-01)

> **AI-assisted personal hobby and learning synthesis.** This roadmap was
> compiled by an AI coding agent directly from the frozen Phase 3
> `habitat-resource-sandbox` operations, longevity evidence-depth, and
> counterfactual `CAP-INC` allocation snapshot (`settlement-004`, branch
> `agy/settlement-004`, commit
> `6bc049174d0225c6b8f4c5d6b484337808920c3a`). **"Eternal youth" is stated
> strictly as a long-term research aspiration** — never as a demonstrated
> capability, intervention, or near-term deliverable. Every longevity link
> counted here is strictly `literature_evidence_only`, `in_silico_model`, or
> `synthetic_fixture`, and **`0/12` hallmarks claim `E4_human_or_lifespan`**.
>
> **Standing Non-Readiness Boundaries:** `BG-001..015` remain **UNRESOLVED**
> (`constructionBlocked=true`, `nonHabitable=true`, human authority required);
> `sustainability` remains **`not_assessed`** across all 9 sites;
> `deep-space-ship` enters **`comparative_transit_ledger`** operations
> bookkeeping only (via 5/5 synthetic physical ledgers in
> `habitat-resource-sandbox/examples/settlement-004/deep-space-ship-ledgers-v2.json`)
> with **`physical_flight_ready=false`** and **`habitability_assessed=false`**;
> all hardware performers (`humanoid`, `drone`, `construction_equipment`,
> `fabrication_bay`) remain **`R0` / simulation-only**
> (`physical_operation_authorized=false`, `sterile_fluid_path=false`);
> counterfactual `CAP-INC` replays are **`counterfactual_simulation_only=true`**;
> `scientific_review` remains **`not_established_by_this_tool`**
> (`unrecorded_in_catalog`); and `confirmatory_claim_allowed` remains
> **`false`**. No clinical, therapeutic, anti-aging efficacy, regenerative,
> wet-lab protocol, flight, habitation, life-support, agronomic, fabrication,
> or construction readiness is claimed.

## 1. Scope, Credits & the `settlement-003` → `settlement-004` Coverage Leap

Across `20` contributing repositories and `9` declared sites (`6` crewed
habitats, `1` terrestrial field site, `1` uncrewed `satellite-platform`, and
`deep-space-ship` in `comparative_transit_ledger` bookkeeping), the synthetic
`settlement-004` weekly operations allocation models `88` task definitions
(`341` `(task, site)` units), `32` capabilities, `911.079854` h/wk total demand
(`401.392354` h/wk automated, `509.6875` h/wk crew, `0` h/wk unallocated;
baseline automation fraction `0.440568`), and `35` grounded `longevity_links`
spanning `12` longevity-contributing repositories (`8` other contributing
repositories emit `0` biological longevity links by design).

This study evaluates those `35` evidence-only / in-silico / synthetic links
against the canonical 12-hallmark aging framework of **López-Otín et al.
(2023), *Hallmarks of aging: An expanding universe*, *Cell* 186(2):243–278,
`doi:10.1016/j.cell.2022.11.001`**, and incorporates the SenMayo 125-gene
transcriptomic senescence gene set of **Saul et al. (2022), *A new gene set
identifies senescent cells and predicts senescence-associated pathways across
tissues*, *Nature Communications* 13:4827,
`doi:10.1038/s41467-022-32552-1`** (evaluated with explicit negative-control
caveats in `senescence-module-score`).

### The Portfolio Leap: `settlement-003` (15 Repos) → `settlement-004` (20 Repos)

The five sibling repositories that were non-wave, link-only pointers in
`settlement-003` are now formally integrated into `settlement-004` under
`zone_id: "medical-research"`, alongside `uniStemCourseSimulators` upgrading to
Geroscience 0.8.0 (adding `dysbiosis` Module 22 / `geroscience-22`):

- **`geroscience-compound-atlas`** (`11` `longevity_links`, `3` tasks):
  pharmacological literature atlas spanning 11 hallmarks (every hallmark except
  `genomic_instability`), with `2026-10-07` title-screen audit and `2026-10-09`
  display overlay withholding all displayed grades at `E0` pending human
  full-text source-to-claim review and capping historical mouse ITP rows at
  `E3_in_vivo_model`.
- **`senolytic-likeness-screen`** (`1` `longevity_link`, `2` tasks):
  in-silico RDKit 9-descriptor proximity triage against 7 reference senolytics
  (`cellular_senescence`, `in_silico_or_synthetic_only`; explicitly not an
  activity, ADMET, dosing, or efficacy predictor).
- **`senescence-module-score`** (`2` `longevity_links`, `2` tasks):
  Seurat-style control-bin expression scoring for the 125-gene SenMayo list
  (Saul et al., 2022, `doi:10.1038/s41467-022-32552-1`; `cellular_senescence`)
  and a custom 55-gene SASP-oriented panel (`chronic_inflammation`), both
  graded `E1_in_vitro_or_correlative` with explicit public-cohort negative-control
  audits (`GSE160356` and `GSE268487`).
- **`anagen`** (`2` `longevity_links`, `2` tasks):
  static literature and ClinicalTrials.gov registry map for hair-follicle and
  tooth mini-organ reconstitution (`stem_cell_exhaustion`, `E3_in_vivo_model`)
  and follicular niche signaling (`altered_intercellular_communication`,
  `E2_target_engagement`), preserving unverified/stale metadata boundaries.
- **`regen-benchmark-kit`** (`0` biological `longevity_links` by design, `1`
  `software_agent` capability at `24` h/wk, `2` methodological tasks):
  cross-cutting group-aware (`donor_id`/`batch_id`/`plate`) leakage-safe
  evaluation and SHA-256 input-byte provenance layer. Intentionally emits `0`
  biological hallmark links because nuclear-area MAE and software leakage checks
  do not establish biological aging, senescence, pluripotency, or rejuvenation.

| Portfolio Metric | `settlement-003` (`00508c63`) | `settlement-004` (`6bc04917`) | Delta / Significance |
| --- | ---: | ---: | --- |
| Contributing repositories | `15` (`8` longevity + `7` ops) | `20` (`12` longevity + `8` ops/methods) | `+5` (`medical-research` longevity & evaluation suite) |
| Active / modeled sites | `9` (`deep-space-ship` deferred) | `9` (`deep-space-ship` comparative transit) | `deep-space-ship` enters ledger (`physical_flight_ready=false`) |
| Task definitions / `(task, site)` units | `62` / `235` | `88` / `341` | `+26` definitions / `+106` units |
| Capabilities | `30` | `32` | `+2` (incl. `regen-benchmark-kit:grouped-cv-evaluation-agent`) |
| Total weekly demand (h/wk) | `740.501` | `911.079854` | `+170.578854` h/wk |
| Baseline automated / crew (h/wk) | `292.8135` / `447.6875` (`39.54%`) | `401.392354` / `509.6875` (`44.06%`) | `+108.578854` auto / `+62` crew |
| Grounded `longevity_links` | `19` | `35` | `+16` links (with structured `evidence_depth`) |
| Covered hallmarks (any link) | `11/12` (`dysbiosis` uncovered) | **`12/12`** (`0` uncovered) | `dysbiosis` closed by atlas + Geroscience 0.8.0 |
| **Research-covered hallmarks** (non-ed) | **`7/12`** (`5` research-uncovered) | **`12/12`** (`0` research-uncovered) | **Full 12/12 non-educational coverage achieved** |
| Thin-evidence hallmarks (`thin_evidence_flag=true`) | Not graded in schema v1 | **`7/12`** (`5/12` deeper) | Exposes depth & redundancy gaps beneath 12/12 breadth |
| **`E4_human_or_lifespan` claimed hallmarks** | Not graded in schema v1 | **`0/12`** (`none`) | **Strict non-overclaiming across all 12 hallmarks** |
| Unique longevity task demand (h/wk) | `339.1075` (`20` tasks) | `453.4275` (`33` tasks) | `+114.32` h/wk (`+13` unique longevity tasks) |
| Unique longevity baseline auto / crew (h/wk) | `108.92` / `230.1875` (`32.12%`) | `185.24` / `268.1875` (`40.85%`) | `S3` floor `80.5` → `118.5`; `<= S2` crew stays `149.6875` |

Achieving **`12/12` research-covered hallmarks** with `0` uncovered hallmarks is
a breadth milestone — **not** an evidence-sufficiency milestone. Grading every
link on `settlement-004`'s 7-tier `evidence_depth` ladder
(`E4_human_or_lifespan` > `E3_in_vivo_model` > `E2_target_engagement` >
`E1_in_vitro_or_correlative` > `E0_hypothesis_or_slogan` >
`in_silico_or_synthetic_only` > `curriculum_only`) immediately reveals that
**`7/12` hallmarks remain `thin_evidence_flag=true`** and **`0/12` claim
`E4_human_or_lifespan`**.

## 2. Complete 12-Hallmark × Repo × Approach × Evidence-Depth Matrix

Derived verbatim from vendored `longevity-coverage.csv` (`13,876` bytes, SHA-256
`50fe6c5a7379c5803c39717cc62bdc82ba320baa7fa91c711a2320b43b892a86`) and
`allocation.json` (`475,173` bytes, SHA-256
`2ac77b6595e4fc3edaa0bf9a10736ccd14cf9977479bf31e48377c2fe329f90f`), using the
12-hallmark taxonomy of López-Otín et al. (2023), *Cell* 186(2):243–278,
`doi:10.1016/j.cell.2022.11.001`.

- **Covered hallmarks:** `12/12` (`uncovered_hallmarks: []`)
- **Research-covered hallmarks (non-`education_training`):** `12/12`
  (`research_uncovered_hallmarks: []`)
- **Thin-evidence hallmarks (`thin_evidence_flag=true`):** `7/12`
  (`telomere_attrition`, `epigenetic_alterations`, `loss_of_proteostasis`,
  `disabled_macroautophagy`, `deregulated_nutrient_sensing`,
  `chronic_inflammation`, `dysbiosis`) — flagged whenever
  `highest_research_evidence_depth` is `null` or in
  `{E0_hypothesis_or_slogan, E1_in_vitro_or_correlative, in_silico_or_synthetic_only}`
  **OR** `non_educational_link_count <= 2`.
- **`E4_human_or_lifespan` claimed hallmarks:** `0/12`
  (`e4_claimed_hallmarks: []`).
- **Disjoint unique longevity-tagged task portfolio totals:** `33` unique task
  definitions across `12` longevity-contributing repositories totaling
  `453.4275` h/wk demand (`185.24` h/wk automated [`40.85%` / `0.408533`],
  `268.1875` h/wk crew = `118.5` h/wk `S3_crew_judgement_only` across `9` tasks
  + `149.6875` h/wk `<= S2_human_in_loop` across `8` tasks, `0` h/wk
  unallocated).

> **Non-disjoint per-hallmark hours & link-incidence note:** Per
> `allocation.json` (`longevity_coverage.methodology_note`), per-hallmark weekly
> hours sum across all `(task, site)` units whose `task.longevity_hallmarks`
> includes that hallmark. Multi-hallmark tasks (such as `geroscience-compound-atlas`,
> `regen-workbench`, `organoid-phenotyping`, `senescence-module-score`, `anagen`,
> and `uniStemCourseSimulators` tasks) contribute to every hallmark they tag and
> **must not** be summed across rows as disjoint hours. Likewise, summing
> `link_count` across the 12 rows yields `48` hallmark-link incidences (`36`
> non-educational + `12` curriculum) derived from `35` unique `link_id`s
> (`organoid-phenotyping`'s 2 links each tag 2 hallmarks and
> `uniStemCourseSimulators:geroscience-hallmarks-curriculum` tags all 12).

### Primary 12-Hallmark Coverage & Evidence-Depth Matrix

| Hallmark (López-Otín et al., 2023) | Non-Educational Repos (`count`) | Approaches (All Repos) | `highest_research_evidence_depth` | `thin_evidence_flag` | `thin_evidence_reason` | Non-Ed / All Links | Linked Tasks | Lab (h/wk) | Auto (h/wk) | Crew (h/wk) | Unalloc (h/wk) |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `genomic_instability` | `base-editing-evidence`, `regen-workbench` (2) | `education_training`, `gene_editing` | `E3_in_vivo_model` | `false` | none | 3 / 4 | 5 | 84 | 40 | 44 | 0 |
| `telomere_attrition` | `geroscience-compound-atlas` (1) | `education_training`, `pharmacological` | `E0_hypothesis_or_slogan` | `true` | `highest_research_evidence_depth=E0_hypothesis_or_slogan (< E2_target_engagement); non_educational_link_count=1 (<= 2)` | 1 / 2 | 3 | 47.5 | 17.5 | 30 | 0 |
| `epigenetic_alterations` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E1_in_vitro_or_correlative` | `true` | `highest_research_evidence_depth=E1_in_vitro_or_correlative (< E2_target_engagement); non_educational_link_count=2 (<= 2)` | 2 / 3 | 5 | 87.5 | 41.5 | 46 | 0 |
| `loss_of_proteostasis` | `geroscience-compound-atlas` (1) | `education_training`, `pharmacological` | `E0_hypothesis_or_slogan` | `true` | `highest_research_evidence_depth=E0_hypothesis_or_slogan (< E2_target_engagement); non_educational_link_count=1 (<= 2)` | 1 / 2 | 3 | 47.5 | 17.5 | 30 | 0 |
| `disabled_macroautophagy` | `geroscience-compound-atlas` (1) | `education_training`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=1 (<= 2)` | 1 / 2 | 4 | 61.5 | 31.5 | 30 | 0 |
| `deregulated_nutrient_sensing` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 6 | 101.5 | 55.5 | 46 | 0 |
| `mitochondrial_dysfunction` | `geroscience-compound-atlas`, `open-perfusion-rig`, `organoid-oxygen-lab`, `regen-workbench` (4) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 6 / 7 | 9 | 143.5 | 61.5 | 82 | 0 |
| `cellular_senescence` | `geroscience-compound-atlas`, `organoid-phenotyping`, `regen-workbench`, `senescence-module-score`, `senolytic-likeness-screen` (5) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 6 / 7 | 15 | 214.1875 | 68 | 146.1875 | 0 |
| `stem_cell_exhaustion` | `anagen`, `bioprinting-workbench`, `geroscience-compound-atlas`, `organoid-phenotyping` (4) | `cell_replacement`, `education_training`, `in_vitro_models`, `pharmacological`, `tissue_engineering` | `E3_in_vivo_model` | `false` | none | 6 / 7 | 15 | 244.6875 | 58 | 186.6875 | 0 |
| `altered_intercellular_communication` | `anagen`, `artificial-womb-models`, `geroscience-compound-atlas`, `open-perfusion-rig` (4) | `education_training`, `organ_replacement_or_perfusion`, `pharmacological`, `tissue_engineering` | `E2_target_engagement` | `false` | none | 5 / 6 | 10 | 97.24 | 53.24 | 44 | 0 |
| `chronic_inflammation` | `geroscience-compound-atlas`, `senescence-module-score` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 5 | 68.5 | 31.5 | 37 | 0 |
| `dysbiosis` | `geroscience-compound-atlas` (1) | `education_training`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=1 (<= 2)` | 1 / 2 | 3 | 47.5 | 17.5 | 30 | 0 |

*(Every hallmark also includes `uniStemCourseSimulators` as an educational repo,
bringing `repo_count` to `non_educational_repo_count + 1` across all 12 rows.)*

### Per-Hallmark `evidence_depth` Grade Counts (`longevity-coverage.csv`)

| Hallmark | `highest_research_evidence_depth` | `E4` | `E3` | `E2` | `E1` | `E0` | `in_silico_or_synthetic_only` | `curriculum_only` | Non-Ed Links | Thin? |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `genomic_instability` | `E3_in_vivo_model` | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 3 | `false` |
| `telomere_attrition` | `E0_hypothesis_or_slogan` | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 1 | `true` |
| `epigenetic_alterations` | `E1_in_vitro_or_correlative` | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 2 | `true` |
| `loss_of_proteostasis` | `E0_hypothesis_or_slogan` | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 1 | `true` |
| `disabled_macroautophagy` | `E3_in_vivo_model` | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | `true` |
| `deregulated_nutrient_sensing` | `E3_in_vivo_model` | 0 | 2 | 0 | 0 | 0 | 0 | 1 | 2 | `true` |
| `mitochondrial_dysfunction` | `E3_in_vivo_model` | 0 | 3 | 0 | 0 | 0 | 3 | 1 | 6 | `false` |
| `cellular_senescence` | `E3_in_vivo_model` | 0 | 1 | 0 | 2 | 0 | 3 | 1 | 6 | `false` |
| `stem_cell_exhaustion` | `E3_in_vivo_model` | 0 | 2 | 0 | 1 | 0 | 3 | 1 | 6 | `false` |
| `altered_intercellular_communication` | `E2_target_engagement` | 0 | 0 | 1 | 0 | 1 | 3 | 1 | 5 | `false` |
| `chronic_inflammation` | `E3_in_vivo_model` | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 2 | `true` |
| `dysbiosis` | `E3_in_vivo_model` | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | `true` |

### Complete Inventory of All 35 Grounded `longevity_links` (`allocation.json`)

Across the `12` longevity-contributing repositories (`anagen` 2,
`artificial-womb-models` 2, `base-editing-evidence` 2, `bioprinting-workbench`
2, `geroscience-compound-atlas` 11, `open-perfusion-rig` 2,
`organoid-oxygen-lab` 2, `organoid-phenotyping` 2, `regen-workbench` 6,
`senescence-module-score` 2, `senolytic-likeness-screen` 1,
`uniStemCourseSimulators` 1), unique link counts by `evidence_depth` are:
**`0 × E4_human_or_lifespan`**, `12 × E3_in_vivo_model`,
`2 × E2_target_engagement`, `6 × E1_in_vitro_or_correlative`,
`4 × E0_hypothesis_or_slogan`, `10 × in_silico_or_synthetic_only`, and
`1 × curriculum_only` (`23` `literature_evidence_only`, `9` `in_silico_model`,
`3` `synthetic_fixture`). Eight repositories emit `0` biological longevity links
by design (`aerial-workload-study`, `follow-me-drone-agent`,
`habitat-resource-sandbox`, `humanoid-robotics`, `iris-color-without-contacts`,
`open-construction-equipment`, `regen-benchmark-kit`, and
`rural-florida-agriculture`).

| Link ID | Repository | Hallmarks | Approach | Evidence Level | Evidence Depth |
| --- | --- | --- | --- | --- | --- |
| `anagen:follicular-niche-signaling-intercellular-communication` | `anagen` | `altered_intercellular_communication` | `tissue_engineering` | `literature_evidence_only` | `E2_target_engagement` |
| `anagen:mini-organ-regeneration-stem-cell-exhaustion` | `anagen` | `stem_cell_exhaustion` | `cell_replacement` | `literature_evidence_only` | `E3_in_vivo_model` |
| `artificial-womb-models:dimensionless-perfusate-boundary-exchange` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `artificial-womb-models:dimensionless-spatial-delivery-observability` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `base-editing-evidence:somatic-mutation-aging-scope-boundary` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E1_in_vitro_or_correlative` |
| `base-editing-evidence:variant-correction-offtarget-audit` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E3_in_vivo_model` |
| `bioprinting-workbench:krogh-slab-vascular-diffusion-model` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `bioprinting-workbench:vascular-diffusion-construct-literature` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `literature_evidence_only` | `E1_in_vitro_or_correlative` |
| `geroscience-compound-atlas:altered-intercellular-communication-literature` | `geroscience-compound-atlas` | `altered_intercellular_communication` | `pharmacological` | `literature_evidence_only` | `E0_hypothesis_or_slogan` |
| `geroscience-compound-atlas:cellular-senescence-literature` | `geroscience-compound-atlas` | `cellular_senescence` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:chronic-inflammation-literature` | `geroscience-compound-atlas` | `chronic_inflammation` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` | `geroscience-compound-atlas` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:disabled-macroautophagy-literature` | `geroscience-compound-atlas` | `disabled_macroautophagy` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:dysbiosis-literature` | `geroscience-compound-atlas` | `dysbiosis` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:epigenetic-alterations-literature` | `geroscience-compound-atlas` | `epigenetic_alterations` | `pharmacological` | `literature_evidence_only` | `E0_hypothesis_or_slogan` |
| `geroscience-compound-atlas:loss-of-proteostasis-literature` | `geroscience-compound-atlas` | `loss_of_proteostasis` | `pharmacological` | `literature_evidence_only` | `E0_hypothesis_or_slogan` |
| `geroscience-compound-atlas:mitochondrial-dysfunction-literature` | `geroscience-compound-atlas` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:stem-cell-exhaustion-literature` | `geroscience-compound-atlas` | `stem_cell_exhaustion` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `geroscience-compound-atlas:telomere-attrition-literature` | `geroscience-compound-atlas` | `telomere_attrition` | `pharmacological` | `literature_evidence_only` | `E0_hypothesis_or_slogan` |
| `open-perfusion-rig:benchtop-perfusion-mechanics-fixture` | `open-perfusion-rig` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `synthetic_fixture` | `in_silico_or_synthetic_only` |
| `open-perfusion-rig:organoid-oxygen-perfusion-flow-support` | `open-perfusion-rig` | `mitochondrial_dysfunction` | `in_vitro_models` | `synthetic_fixture` | `in_silico_or_synthetic_only` |
| `organoid-oxygen-lab:michaelis-menten-oxygen-transport` | `organoid-oxygen-lab` | `mitochondrial_dysfunction` | `in_vitro_models` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `organoid-oxygen-lab:organoid-boundary-and-size-oxygen-bounds` | `organoid-oxygen-lab` | `mitochondrial_dysfunction` | `in_vitro_models` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `organoid-phenotyping:brightfield-morphology-trajectory-qc` | `organoid-phenotyping` | `cellular_senescence`, `stem_cell_exhaustion` | `in_vitro_models` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `organoid-phenotyping:uncertainty-bounded-size-interval-and-cadence-qc` | `organoid-phenotyping` | `cellular_senescence`, `stem_cell_exhaustion` | `in_vitro_models` | `synthetic_fixture` | `in_silico_or_synthetic_only` |
| `regen-workbench:longevity-cellular-senescence-endothelial` | `regen-workbench` | `cellular_senescence` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` |
| `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` | `regen-workbench` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `regen-workbench:longevity-epigenetic-transient-reprogramming` | `regen-workbench` | `epigenetic_alterations` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` |
| `regen-workbench:longevity-genomic-instability-editing-denominators` | `regen-workbench` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E2_target_engagement` |
| `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` |
| `senescence-module-score:sasp-custom-panel-inflammatory-secretory-score` | `senescence-module-score` | `chronic_inflammation` | `in_vitro_models` | `in_silico_model` | `E1_in_vitro_or_correlative` |
| `senescence-module-score:senmayo-control-bin-senescence-expression-score` | `senescence-module-score` | `cellular_senescence` | `in_vitro_models` | `in_silico_model` | `E1_in_vitro_or_correlative` |
| `senolytic-likeness-screen:cellular-senescence-descriptor-proximity-triage` | `senolytic-likeness-screen` | `cellular_senescence` | `pharmacological` | `in_silico_model` | `in_silico_or_synthetic_only` |
| `uniStemCourseSimulators:geroscience-hallmarks-curriculum` | `uniStemCourseSimulators` | All 12 hallmarks | `education_training` | `literature_evidence_only` | `curriculum_only` |

## 3. Honest Evidence-Depth Gap Prioritization

Because `settlement-004` closes binary `0`-link holes (`12/12` research-covered),
future hobby and learning waves must prioritize **evidence depth, citation
auditability, negative controls, and multi-repo corroboration** rather than
shallow link counts.

### Priority 1 — `E0_hypothesis_or_slogan` Only (`2/12` Hallmarks; Thin)

These two hallmarks have only `1` non-educational link each, both downgraded to
`E0_hypothesis_or_slogan` because **`0/2` active citations passed the
`2026-10-07` title-screen audit in `geroscience-compound-atlas`**:

1. **`telomere_attrition`** (`thin_evidence_flag=true`, `1` non-ed link,
   `highest_research_evidence_depth=E0_hypothesis_or_slogan`):
   - `geroscience-compound-atlas:telomere-attrition-literature` covers only `2`
     active curated rows (Epitalon only; historical curator grades `E0`–`E1`),
     with **`0/2` title-screened `on_topic`** (`1` `needs_reading` mouse study
     whose title does not substantiate the recorded human fibroblast telomerase
     claim; `1` `no_identifier` gray-market vendor claim). Lacks replicated
     mammalian lifespan proof, telomere-length assay denominator audits (TRF vs
     qPCR vs Flow-FISH), and replicative-senescence vs oncogenesis tradeoff
     modeling.
2. **`loss_of_proteostasis`** (`thin_evidence_flag=true`, `1` non-ed link,
   `highest_research_evidence_depth=E0_hypothesis_or_slogan`):
   - `geroscience-compound-atlas:loss-of-proteostasis-literature` covers only
     `2` active curated rows (spermidine eIF5A translation and rapamycin
     chaperone/UPR; historical curator grades `E2`–`E3`), downgraded to `E0`
     because **`0/2` citations passed the `2026-10-07` identifier/title screen**
     (`1` PMID `not_found`, `1` `title_unrelated` to proteostasis). Requires
     human citation replacement, full-text verification, and a dedicated
     chaperone / ubiquitin-proteasome / unfolded-protein-response denominator
     audit.

### Priority 2 — `E1_in_vitro_or_correlative` Only (`1/12` Hallmark; Thin)

3. **`epigenetic_alterations`** (`thin_evidence_flag=true`, `2` non-ed links,
   `highest_research_evidence_depth=E1_in_vitro_or_correlative`):
   - Combines `regen-workbench:longevity-epigenetic-transient-reprogramming`
     (`E1_in_vitro_or_correlative`: donor/duration-matched GSE165177 in-vitro
     human fibroblast OSKM four-collagen transcript reanalysis checked against
     GSE113957 cross-sectional age correlations) with
     `geroscience-compound-atlas:epigenetic-alterations-literature`
     (`E0_hypothesis_or_slogan`: `0/1` title-screened `on_topic` — its sole
     metformin PBMC methylation-clock acceleration row failed as
     `title_unrelated`).
   - **Core epistemic boundary:** **epigenetic clocks ≠ functional
     rejuvenation**. Correlative methylation-clock or collagen-transcript shifts
     do not demonstrate organismal functional restoration, durable chromatin
     remodeling, or teratoma/dedifferentiation safety. Future waves need
     chromatin-accessibility negative controls, clock-confounding audits, and
     explicit safety denominators before any `E2`+ grading.

### Priority 3 — Thin Single-Link or Dual-Link `E3_in_vivo_model` Coverage (`4/12` Hallmarks; Thin)

Although these four hallmarks reach `highest_research_evidence_depth = E3_in_vivo_model`,
each remains flagged **`thin_evidence_flag=true`** because
`non_educational_link_count <= 2` and the underlying literature edges carry
explicit single-edge, citation-screen, or negative-control caveats:

4. **`dysbiosis`** (`thin_evidence_flag=true`, `1` non-ed link, `E3_in_vivo_model`):
   - Covered by a **single murine edge** in
     `geroscience-compound-atlas:dysbiosis-literature`: `1` active row tracking
     mouse acarbose gut-microbiome and fecal short-chain-fatty-acid (SCFA)
     remodeling under study-specific mouse diet conditions (`PMID:31195972` and
     `PMID:30728281`, title-screened `on_topic`, withheld at `E0` in the display
     overlay pending full-text review). Does not establish a general aging
     mechanism, closed-loop habitat microbiome dynamics, or human benefit.
5. **`disabled_macroautophagy`** (`thin_evidence_flag=true`, `1` non-ed link,
   `E3_in_vivo_model`):
   - Covered by a **single multi-compound atlas link**
     (`geroscience-compound-atlas:disabled-macroautophagy-literature`, `7`
     active rows across spermidine, urolithin A, rapamycin, metformin,
     resveratrol, berberine, and fisetin), where only **`2/7`** active rows
     resolved `on_topic` at title level (spermidine `PMID:27841876` and
     urolithin A `PMID:27400265`) while `5/7` failed (`4` `title_unrelated`, `1`
     `not_found`). Lacks any second independent repository or autophagic-flux
     assay-validity audit (distinguishing LC3-II accumulation from true
     lysosomal turnover).
6. **`deregulated_nutrient_sensing`** (`thin_evidence_flag=true`, `2` non-ed
   links, `E3_in_vivo_model`):
   - Covered by `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin`
     (`E3`: DL001 vs rapamycin mouse tissue phospho-S6/AKT, blood PK, adult-male
     testis/recovery, germline Raptor KO; observational transplant cohort
     establishes no human longevity regimen) and
     `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` (`E3`:
     `12` active rows, `4` `on_topic` + `3` `on_topic_label_differs` + `1`
     `needs_reading` + `4` `title_unrelated`; `4` historical mouse ITP lifespan
     rows capped at `E3` under the `2026-10-09` overlay; frozen 561-compound
     ChEMBL mTOR `CHEMBL2842` classifiers **failed `2026-10-04` external
     validation at HGB AUROC `0.467–0.478`** and remain unqualified for compound
     prioritization). Still lacks independent audits of insulin/IGF-1, AMPK,
     sirtuin, and dietary-restriction endpoints outside mTOR/rapamycin.
7. **`chronic_inflammation`** (`thin_evidence_flag=true`, `2` non-ed links,
   `E3_in_vivo_model`):
   - Combines `geroscience-compound-atlas:chronic-inflammation-literature` (`E3`:
     `6` active rows across fisetin, dasatinib, quercetin, metformin,
     17α-estradiol, curcumin — only **`1/6`** active rows, fisetin
     `PMID:30279143`, passed title screen as `on_topic`, while `4/6` were
     `title_unrelated` and `1/6` `needs_reading`) with
     `senescence-module-score:sasp-custom-panel-inflammatory-secretory-score`
     (`E1_in_vitro_or_correlative`: custom 55-gene SASP-oriented panel sharing
     `54/55` genes with SenMayo, Pearson `r=0.902` in `GSE160356` and `r=0.990`
     in `GSE268487`, so panel agreement is not independent confirmation).
   - **Critical negative-control caveat (`GSE268487`):** On `GSE268487` human
     LF1 lung fibroblasts, **all three nominally quiescent libraries scored
     above all three senescent libraries** (directional AUROC `0.000`;
     senescent-minus-quiescent mean difference `-0.4125` on the 125-gene
     SenMayo set of Saul et al., 2022, `doi:10.1038/s41467-022-32552-1`, and
     `-0.7971` on the custom 55-gene SASP panel) because authors reported
     inflammatory/SASP enrichment in nominally quiescent fibroblast controls.
     Inflammaging / SASP scores cannot be treated as specificity-verified
     biomarkers without orthogonal non-senescent inflammatory controls.

### Deeper `5/12` Hallmarks (`thin_evidence_flag=false`) & Why `E4` Remains Unclaimed Across All 12

Five hallmarks clear the `thin_evidence_flag=false` threshold (`>= 3`
non-educational links AND `highest_research_evidence_depth >= E2_target_engagement`),
yet **every one carries concrete scope boundaries and `0/12` claim
`E4_human_or_lifespan`**:

1. **`genomic_instability`** (`E3_in_vivo_model`, `3` non-ed links across `2`
   non-ed repos: `base-editing-evidence` [`E3`, `E1`] and `regen-workbench`
   [`E2`]): audits 54 source-linked observations across 23 base/prime editing
   studies (including monogenic progeria mouse laminopathy, KCNJ13, NHP PCSK9,
   single-patient CPS1, and phase 1/1-2 trials VERVE-102, YOLT-101, BEACON, plus
   27 recorded / 27 undocumented denominators). Explicitly rejects extrapolating
   monogenic disease-rescue precedents to distributed ordinary-aging somatic
   mutation reversal.
2. **`mitochondrial_dysfunction`** (`E3_in_vivo_model`, `6` non-ed links across
   `4` non-ed repos: `geroscience-compound-atlas` [`E3`, `4/9` title-screened
   `on_topic`], `regen-workbench` [`2× E3`: MOTS-c assay eligibility and SS-31
   FDA NDA 215244 exposure audit], `organoid-oxygen-lab` [`2×
   in_silico_or_synthetic_only`], `open-perfusion-rig`
   [`in_silico_or_synthetic_only`]): broadest multi-modality depth, yet zero
   administered-parent MOTS-c PK datasets qualify, FDA NDA 215244 PK/ADME
   establishes no human rejuvenation efficacy or oral bioavailability, and 3/6
   links are uncalibrated in-silico/synthetic models.
3. **`cellular_senescence`** (`E3_in_vivo_model`, `6` non-ed links across `5`
   non-ed repos — highest repository diversity in the portfolio:
   `geroscience-compound-atlas` [`E3`, only `1/9` active rows `on_topic` —
   fisetin `PMID:30279143` — while `8/9` including D+Q `PMID:28826136` resolved
   to unrelated titles], `regen-workbench` [`E1`, `GSE160356` endothelial
   passaging with 3 libraries/condition, passage confounded, CDKN1A not rising],
   `senescence-module-score` [`E1`, SenMayo — Saul et al., 2022,
   `doi:10.1038/s41467-022-32552-1` — exhibiting `GSE268487` quiescent-fibroblast
   ranking failure at AUROC `0.000` and `GSE160356` ~10-gene fragility],
   `senolytic-likeness-screen` [`in_silico_or_synthetic_only`, RDKit descriptor
   proximity only], `organoid-phenotyping` [`2× in_silico_or_synthetic_only`]).
4. **`stem_cell_exhaustion`** (`E3_in_vivo_model`, `6` non-ed links across `4`
   non-ed repos: `anagen` [`E3`, rodent mini-organ cycling + ClinicalTrials.gov
   registry check with unverified/stale metadata flags],
   `geroscience-compound-atlas` [`E3`, only `1/3` active rows `on_topic` —
   nicotinamide riboside `PMID:27127236`], `bioprinting-workbench` [`E1`
   literature + `in_silico_or_synthetic_only` Krogh/slab diffusion],
   `organoid-phenotyping` [`2× in_silico_or_synthetic_only`]).
5. **`altered_intercellular_communication`** (`E2_target_engagement`, `5` non-ed
   links across `4` non-ed repos: `anagen` [`E2`, VDPHL01 / pathway trial map],
   `geroscience-compound-atlas` [`E0`, `0/3` active rows passed title screen],
   `artificial-womb-models` [`2× in_silico_or_synthetic_only`],
   `open-perfusion-rig` [`in_silico_or_synthetic_only`]): notably the **only**
   non-thin hallmark capped at `E2_target_engagement` rather than `E3`, with
   3/5 links dimensionless in-silico/synthetic and its pharmacological link
   downgraded to `E0`.

#### Why `E4_human_or_lifespan` Remains Unclaimed Across All 12 Hallmarks (`0/12`)

- **Withheld citation audits (`geroscience-compound-atlas`):** Even where `4`
  historical catalog rows in `deregulated_nutrient_sensing` cite mouse ITP
  lifespan studies, the `2026-10-09` display overlay withholds displayed grades
  at `E0` pending human full-text source-to-claim review and caps the
  contribution at `E3_in_vivo_model` (no human clinical longevity outcome is
  established).
- **PK/ADME and observational cohorts ≠ human aging efficacy (`regen-workbench`):**
  FDA NDA 215244 SS-31 IV/SC exposure audits and observational rapamycin
  transplant cohorts establish neither human rejuvenation efficacy nor validated
  anti-aging regimens.
- **Monogenic disease rescue ≠ ordinary-aging lifespan (`base-editing-evidence`):**
  Human phase 1/1-2 and single-patient precedents (`VERVE-102`, `YOLT-101`,
  `BEACON`, `CPS1`) target single-gene pathology and explicitly refuse
  extrapolation to ordinary aging.
- **Organ-specific trial registries ≠ organismal aging (`anagen`):**
  ClinicalTrials.gov hair/tooth rescue records do not establish systemic human
  longevity or durability and carry local `UNVERIFIED`/`STALE` flags.
- **Standing tool boundary:** `scientific_review` remains
  `not_established_by_this_tool` (`unrecorded_in_catalog`) and
  `confirmatory_claim_allowed` remains `false`.

## 4. Counterfactual Bio-Lab Automation Synergy (`counterfactual-cap-inc.csv`)

Derived verbatim from vendored `counterfactual-cap-inc.csv` (`6,279` bytes,
SHA-256 `dda2488f7ee05d3e9878482934e469fc5c8245400f486cda65e166008ebf0776`) and
`allocation.json["counterfactual_cap_inc_simulation"]` +
`allocation.json["humanoid_skill_gaps"]`.

> **Strict Simulation-Only / R0 Caveats (True on Every Row):**
> `counterfactual_simulation_only=true`, `readiness=R0`,
> `physical_operation_authorized=false`, **`sterile_fluid_path=false`**,
> `gates_status=BG-001..015 UNRESOLVED`. These three scenarios are pure
> in-memory replays of the deterministic `settlement-004` allocator engine.
> Zero physical humanoid deployment, sterile liquid handling, automated
> microscopy, or wet-lab actuation is verified or authorized.

### Three-Scenario Portfolio & Unique Longevity Automation Trajectory

1. **`baseline_r0`**: unmodified 20-repo `settlement-004` `R0` baseline.
2. **`post_cap_inc_same_fleet`**: adds the 5 hardware gap skills
   (`instrument_operation`, `liquid_handling`, `planting_harvesting`,
   `irrigation_maintenance`, `sterile_technique`) to active humanoid
   capabilities (excluding uncrewed `satellite-platform`) and models the
   `CAP-INC-04` software triage split by evaluating
   `organoid-phenotyping:mask-qc-provenance-audit-*` at `S0_software_only`,
   while keeping baseline humanoid hour pools fixed (`300.38001` h/wk) to expose
   fleet saturation.
3. **`post_cap_inc_with_fleet_relief`**: adds `+1` Pocket Pal unit (`+42` h/wk
   on gravity/terrestrial sites `earth-subsurface`, `moon-subsurface`,
   `mars-subsurface`, `earth-underwater`, `sky-island`,
   `earth-surface-rural-florida`; `+21` h/wk on microgravity sites
   `orbital-station` and `deep-space-ship`; `0` h/wk on `satellite-platform`;
   total humanoid pool `594.38001` h/wk) alongside `CAP-INC-01..06`.

| Counterfactual Scenario | Portfolio Demand (h/wk) | Portfolio Auto (h/wk) | Portfolio Crew (h/wk) | Portfolio Auto % | Humanoid Alloc / Cap (h/wk) | Saturated Crewed Habitats | Portfolio Crew Freed (h/wk) | Unique Longevity Demand (h/wk) | Unique Longevity Auto (h/wk) | Unique Longevity Crew (h/wk) | Unique Longevity Auto % | Longevity Crew Freed (h/wk) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_r0` | `911.079854` | `401.392354` | `509.6875` | `44.06%` (`0.440568`) | `117.5 / 300.38001` | `0/6` | `0` | `453.4275` | `185.24` | `268.1875` | **`40.85%`** (`0.408533`) | `0` |
| `post_cap_inc_same_fleet` | `911.079854` | `635.272364` | `275.80749` | `69.73%` (`0.697274`) | `283.88001 / 300.38001` | **`6/6` (all crewed habitats)** | `233.88001` | `453.4275` | `289.440003` | `163.987497` | **`63.83%`** (`0.638338`) | `104.200003` |
| `post_cap_inc_with_fleet_relief` | `911.079854` | `736.267354` | `174.8125` | `80.81%` (`0.808126`) | `420.875 / 594.38001` | `1/6` (`orbital-station` only) | `334.875` | `453.4275` | `330.115` | `123.3125` | **`72.80%`** (`0.728044`) | `144.875` |

### Key Structural Finding: Saturation vs. Fleet Relief & the Immutable `S3` Floor

- **Skills alone saturate all 6 crewed habitats (`40.85%` → `63.83%`):**
  Unlocking `CAP-INC-01..06` on the baseline humanoid fleet raises unique
  longevity automation from **`40.85%`** (`0.408533`, `185.24` h/wk) to
  **`63.83%`** (`0.638338`, `289.440003` h/wk, freeing `104.200003` h/wk of
  longevity crew time and `233.88001` h/wk portfolio-wide), but **saturates all
  6 crewed habitats** (`earth-subsurface` `53.700003/53.700003`,
  `moon-subsurface` `41.205003/41.205003`, `mars-subsurface`
  `44.475004/44.475004`, `earth-underwater` `42/42`, `orbital-station` `21/21`,
  and `sky-island` `42/42`), leaving `45.487497` h/wk of automatable `<= S2`
  longevity bio-lab work spilled back onto crew (`orbital-station` alone retains
  `37.8125` h/wk longevity crew vs its `17` h/wk `S3` floor).
- **Fleet relief approaches the `S3` scientific-judgement floor (`63.83%` → `72.80%`):**
  Adding `+1` Pocket Pal unit relieves humanoid saturation on 5 of the 6 crewed
  habitats, lifting unique longevity automation to **`72.80%`** (`0.728044`,
  `330.115` h/wk) and freeing **`144.875` h/wk** of the `149.6875` h/wk
  theoretical `<= S2` longevity bio-lab ceiling (`96.79%` of automatable
  longevity crew hours; `334.875` h/wk freed portfolio-wide). Only
  **`orbital-station`** remains saturated (`42/42` h/wk), accounting for the
  entire remaining **`4.8125` h/wk** of `<= S2` longevity crew spillover
  (`21.8125 - 17 = 4.8125`).
- **Freeing crew hours for immutable `S3_crew_judgement_only` research (`118.5` h/wk):**
  Under `post_cap_inc_with_fleet_relief`, `118.5` of the remaining `123.3125`
  h/wk of longevity crew time (`96.10%`) is the permanently human-owned
  `S3_crew_judgement_only` floor across `9` tasks:
  - `bioprinting-workbench:bioink-handling` (`36` h/wk across 6 habitats),
  - `regen-workbench:evidence-desk-curation-governance` (`16` h/wk across 8 sites),
  - `uniStemCourseSimulators:geroscience-curriculum-evidence-training` (`16` h/wk across 8 sites),
  - `geroscience-compound-atlas:human-evidence-grade-claim-adjudication` (`14` h/wk across 7 sites),
  - `base-editing-evidence:human-evidence-adjudication-signoff` (`12` h/wk across 8 sites),
  - `anagen:human-registry-and-reconstitution-curation-review` (`7` h/wk across 7 sites),
  - `artificial-womb-models:parameter-boundary-assumption-audit` (`7` h/wk across 7 sites),
  - `senescence-module-score:human-public-cohort-specificity-and-negative-control-audit` (`7` h/wk across 7 sites),
  - `senolytic-likeness-screen:chemical-triage-boundary-review` (`3.5` h/wk across 7 sites).
  In simulation, relieving `<= S2` benchwork (`144.875` h/wk) frees human time
  precisely for the `S3` scientific judgement tasks (citation adjudication,
  negative-control review, evidence curation) needed to resolve the Priority
  1–3 evidence-depth gaps above.

### Per-Site Counterfactual Longevity & Saturation Breakdown (`counterfactual-cap-inc.csv`)

| Site | Tier | Unique Longevity Demand (h/wk) | Baseline Longevity Auto % (Crew h/wk) | Same-Fleet Longevity Auto % (Crew h/wk; Hum Alloc/Cap, Sat?) | Fleet-Relief Longevity Auto % (Crew h/wk; Hum Alloc/Cap, Sat?) | Portfolio Crew Freed Same / Relief (h/wk) |
| --- | --- | ---: | --- | --- | --- | ---: |
| `earth-subsurface` | `priority_integrated` | `75.195` | `35.00%` (`48.875`) | `70.18%` (`22.424997`; `53.700003/53.700003`, **SAT**) | `77.39%` (`17`; `76.375/95.700003`, ok) | `49.950003` / `67.375` |
| `moon-subsurface` | `priority_integrated` | `66.8825` | `39.35%` (`40.5625`) | `67.39%` (`21.8125`; `41.205003/41.205003`, **SAT**) | `74.58%` (`17`; `62.8125/83.205003`, ok) | `33.955003` / `55.5625` |
| `mars-subsurface` | `priority_integrated` | `66.8825` | `39.35%` (`40.5625`) | `67.39%` (`21.8125`; `44.475004/44.475004`, **SAT**) | `74.58%` (`17`; `62.8125/86.475004`, ok) | `37.225004` / `55.5625` |
| `earth-underwater` | `comparative_exploration` | `66.8825` | `39.35%` (`40.5625`) | `67.39%` (`21.8125`; `42/42`, **SAT**) | `74.58%` (`17`; `56.8125/84`, ok) | `34.75` / `46.5625` |
| `orbital-station` | `comparative_exploration` | `66.8825` | `39.35%` (`40.5625`) | `43.46%` (`37.8125`; `21/21`, **SAT**) | `67.39%` (`21.8125`; `42/42`, **SAT**) | `10.75` / `31.75` |
| `satellite-platform` | `comparative_exploration` | `0` | `0%` (`0`) | `0%` (`0`; `4/7`, ok) | `0%` (`0`; `4/7`, ok) | `0` / `0` |
| `sky-island` | `comparative_exploration` | `66.8825` | `39.35%` (`40.5625`) | `67.39%` (`21.8125`; `42/42`, **SAT**) | `74.58%` (`17`; `58.8125/84`, ok) | `34.75` / `45.5625` |
| `earth-surface-rural-florida` | `terrestrial_field_site` | `10.5` | `47.62%` (`5.5`) | `47.62%` (`5.5`; `17.5/28`, ok) | `47.62%` (`5.5`; `34.75/70`, ok) | `17.5` / `17.5` |
| `deep-space-ship` | `comparative_transit_ledger` | `33.32` | `66.99%` (`11`) | `66.99%` (`11`; `18/21`, ok) | `66.99%` (`11`; `22.5/42`, ok) | `15` / `15` |
| **`PORTFOLIO_TOTAL`** | `portfolio_total` | **`453.4275`** | **`40.85%`** (`268.1875`) | **`63.83%`** (`163.987497`; `283.88001/300.38001`) | **`72.80%`** (`123.3125`; `420.875/594.38001`) | **`233.88001`** / **`334.875`** |

### Baseline Humanoid Skill Gaps & `settlement-002` Capacity Boundary

From `allocation.json["humanoid_skill_gaps"]`, the baseline unique
`<= S2_human_in_loop` crew+unallocated ceiling is **`345.1875` h/wk**
(non-disjoint sum across ranked prerequisite skills: **`392.1875` h/wk**).
Within that portfolio ceiling, the disjoint longevity-linked bio-lab subset
remains **`149.6875` h/wk** across `8` tasks:

| Rank | Missing Humanoid Skill | Total Portfolio Gap (h/wk) | Sites | All Tasks | Longevity-Linked Tasks | Longevity Subset (h/wk) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `instrument_operation` | `156.1875` | 8 | 9 | **5** | `93.6875` |
| 2 | `liquid_handling` | `89` | 7 | 5 | **2** | `45` |
| 3 | `planting_harvesting` | `61` | 8 | 5 | 0 | `0` |
| 4 | `data_review_evidence` | `35` | 6 | 2 | **2** | `35` |
| 5 | `irrigation_maintenance` | `30` | 8 | 5 | 0 | `0` |
| 6 | `sterile_technique` | `21` | 6 | 1 | **1** | `21` |

**Hard baseline capacity boundary (`settlement_002_crosscheck`):** Even at
`baseline_r0` before any `CAP-INC` unlock, `allocation.json["settlement_002_crosscheck"]`
already flags **`exceeds_settlement_002_surplus`** on `earth-subsurface`
(`26.25` h/wk allocated humanoid vs `24.581718` h/wk `settlement-002` robot
surplus) and `orbital-station` (`15.5` h/wk vs `13.219472` h/wk). Realizing
either `post_cap_inc_same_fleet` or `post_cap_inc_with_fleet_relief` in any
future non-simulation setting would therefore require power, thermal, sterile
fluid-path, physical safety (`R0` → verified), and `BG-001..015` human-authority
resolution — never skill software alone.

## 5. Next-Wave Action Priorities (`settlement-005` Learning Roadmap)

1. **Resolve Priority 1 (`telomere_attrition`, `loss_of_proteostasis`):**
   Perform human full-text citation replacement and negative-control assay audits
   (telomere-length measurement uncertainty & oncogenesis tradeoff;
   chaperone/UPR/proteasome turnover) so neither hallmark sits on `0/2`
   title-screened `E0` entries.
2. **Lift Priority 2 (`epigenetic_alterations`):** Pair GSE165177 reanalysis
   with chromatin-accessibility, epigenetic-clock confounding, and safety
   denominator audits while keeping the strict **clocks ≠ functional
   rejuvenation** rule intact.
3. **Deepen Priority 3 (`dysbiosis`, `disabled_macroautophagy`,
   `deregulated_nutrient_sensing`, `chronic_inflammation`):** Add at least a
   second independent repository or primary-literature negative-control study
   per hallmark (closing the single murine acarbose SCFA edge in `dysbiosis`,
   autophagic-flux assay confounding in `disabled_macroautophagy`, non-mTOR
   nutrient-sensing endpoints in `deregulated_nutrient_sensing`, and orthogonal
   non-senescent inflammatory controls addressing the `GSE268487` quiescent
   fibroblast ranking caveat in `chronic_inflammation`).
4. **Upgrade `geroscience-compound-atlas` citation audit hygiene & leverage
   `regen-benchmark-kit`:** Systematically resolve the `2026-10-07` title-screen
   failures (`title_unrelated`, `not_found`, `no_identifier`) across all 11
   atlas hallmarks via `S3` human adjudication, and apply `regen-benchmark-kit`'s
   group-aware leakage and SHA-256 provenance checks to every new tabular or
   imaging benchmark.
5. **Preserve strict `E4` and `R0` epistemic discipline:** Continue refusing
   unverified `E4_human_or_lifespan` claims and keep all `CAP-INC` bio-lab
   automation analyses explicitly tagged `counterfactual_simulation_only=true`,
   `readiness=R0`, `physical_operation_authorized=false`, and
   `sterile_fluid_path=false` unless independently verified by human authority.

Exact commit hashes, byte counts, SHA-256 digests, all 20 credited repositories,
and non-modification of `tools/data/research-progress.json` (`29/29` verified
cards) are recorded in [PROVENANCE.md](PROVENANCE.md); a concise executive
summary is in [SUMMARY.md](SUMMARY.md).
