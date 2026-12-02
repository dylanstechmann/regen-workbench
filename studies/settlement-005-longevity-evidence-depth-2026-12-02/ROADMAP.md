# Settlement-005 Longevity Evidence-Depth Roadmap Study (2026-12-02)

> **AI-assisted personal hobby and learning synthesis (agent-run analysis; owner
> review pending).** This Phase 4 roadmap was compiled by an AI coding agent
> directly from the frozen Phase 3 `habitat-resource-sandbox` allocation,
> longevity evidence-depth, counterfactual 4-scenario `CAP-INC`, and
> energy/thermal overlay snapshot (`settlement-005`, branch
> `agy/settlement-005`, commit
> `77cce813e8e77cc1556fadc1c169bbdbab8464cf`). **"Eternal youth" is stated
> strictly as a long-term research aspiration** — never as a demonstrated
> capability, clinical intervention, or near-term deliverable. Every longevity
> link counted here is strictly `literature_evidence_only` or `in_silico_model`,
> **`33/38` links carry `owner_review_status: "pending"`** awaiting personal
> owner full-text sign-off (`0/38` `reviewed_with_claim_limits`, `5/38`
> `not_applicable_synthetic_or_curriculum`), and **`0/12` hallmarks claim
> `E4_human_or_lifespan`**.
>
> **Standing Non-Readiness Boundaries:** `BG-001..015` remain **UNRESOLVED**
> (`constructionBlocked=true`, `nonHabitable=true`, human authority required);
> `sustainability` remains **`not_assessed`** across all 9 sites;
> `deep-space-ship` remains in **`comparative_transit_ledger`** operations
> bookkeeping only via the frozen unmodified 5/5 synthetic ledgers in
> `habitat-resource-sandbox/examples/settlement-004/deep-space-ship-ledgers-v2.json`
> (SHA-256 `a454387f3a9640b0a123eab80d4943db8b4a233a339245838b4953b2645945d9`;
> the 14-repo Ledger 1/2/4 delta is read-only overlay bookkeeping) with
> **`physical_flight_ready=false`** and **`habitability_assessed=false`**; all
> hardware performers (`humanoid`, `drone`, `construction_equipment`,
> `fabrication_bay`) remain **`R0` / simulation-only**
> (`physical_operation_authorized=false`, **`sterile_fluid_path=false`**); all
> four counterfactual `CAP-INC` scenarios carry
> **`counterfactual_simulation_only=true`**; `scientific_review` remains
> **`not_established_by_this_tool`** (`unrecorded_in_catalog`); and
> `confirmatory_claim_allowed` remains **`false`**. No clinical, therapeutic,
> anti-aging efficacy, regenerative, wet-lab protocol, flight, habitation,
> life-support, agronomic, electrical, fabrication, or construction readiness is
> claimed.

---

## 1. Portfolio Consolidation (`20 → 14` Active Repos), `bio-lab` `4 → 1`, & `cellular_senescence` Rescue

Between `settlement-004` (`habitat-resource-sandbox` commit `6bc04917`, `20`
active repositories) and `settlement-005` (`77cce813`, **`14` active
repositories** across `10` zones and `9` sites), six sibling repositories were
pruned locally and on GitHub and pinned read-only in `scenario.retired_repos`
with **`0` dangling retired-repo dependencies** (`dangling_retired_dependency_count: 0`,
`live_dependency_count: 83` across all `14` active contributions).

### Six Retired `settlement-004` Repositories (Pinned Read-Only; `0` Dangling Dependencies)

| Retired Repository | Former Zone | Frozen `settlement-004` Contribution Path | Frozen Bytes | Frozen SHA-256 | Continuity & Impact in `settlement-005` |
| --- | --- | --- | ---: | --- | --- |
| `open-perfusion-rig` | `bio-lab` | `examples/settlement-004/contributions/open-perfusion-rig.json` | 9,265 | `a50b03113959c6033e813b6f4c171716190829548a0f278ee26f8c3a8d589580` | `bio-lab` consolidated `4 → 1` onto `bioprinting-workbench`; perfusion transport boundary preserved in `artificial-womb-models`. |
| `organoid-oxygen-lab` | `bio-lab` | `examples/settlement-004/contributions/organoid-oxygen-lab.json` | 9,350 | `3147d836a0aef432347e1a23a6fd1fa7e875bb5560171696b8260488e21d0b86` | Cross-geometry sphere comparison preserved offline in `bioprinting-workbench` via vendored fixture (`5a0fe1fa8a10…`); pruned `settlement-002` electrical (`6.98875` kWh/d) & water (`0.5192` L/d) footprints isolated read-only. |
| `organoid-phenotyping` | `bio-lab` | `examples/settlement-004/contributions/organoid-phenotyping.json` | 12,791 | `62a76184b31ba1552f7a9b09fca99365114577cd5f29a495c0cb818317b7790b` | Removed `sterile_technique` & `CAP-INC-04` mask-QC gap; pruned `settlement-002` robot demand (`9.625` / `4.8125` h/wk) isolated read-only in dual `settlement-002` crosscheck; removed 2 `cellular_senescence` / `stem_cell_exhaustion` synthetic links. |
| `regen-benchmark-kit` | `medical-research` | `examples/settlement-004/contributions/regen-benchmark-kit.json` | 6,399 | `8d6a4569e6ba2920aae448b6cbd07e8c84f9631263a8b33e09bd08d21ec0b65a` | Removed standalone generic tabular/imaging ML runner; grouped-split & provenance continuity audited read-only in `regen-workbench` Study B across `regen-workbench`, `base-editing-evidence`, and `geroscience-compound-atlas` (`methods_package_added_to_regen_workbench: false`). |
| `senescence-module-score` | `medical-research` | `examples/settlement-004/contributions/senescence-module-score.json` | 9,854 | `7d3cf133718dfc19dda35f8263be750958628f06ab9c3105079653fe4c693a24` | Removed SenMayo/SASP scoring links; non-senescent inflammatory specificity guard preserved & quantified offline in `regen-workbench` Study A (`7/9` SenMayo vs `0/9` Fridman gingival inflammation overlap & periodontitis confound). |
| `senolytic-likeness-screen` | `medical-research` | `examples/settlement-004/contributions/senolytic-likeness-screen.json` | 6,702 | `1d221852f696529d7c8e3921076be5a00437751c6ef661a691899627f6306139` | Removed RDKit in-silico descriptor proximity link on `cellular_senescence`; senolytic toxicity & translation boundaries reinforced by `geroscience-compound-atlas` dossiers and `bioprinting-workbench:culture-senescence-and-senolytic-limits`. |

### `bio-lab` `4 → 1` Consolidation & `cellular_senescence` Regression and Rescue

1. **`bio-lab` `4 → 1` Consolidation onto `bioprinting-workbench`:** Retiring
   `open-perfusion-rig`, `organoid-oxygen-lab`, and `organoid-phenotyping`
   leaves **`bioprinting-workbench`** as the sole active `bio-lab` repository
   (`4` weekly tasks: `bioink-handling`, `printed-construct-imaging`,
   `printer-prep-nozzle-cleaning` across 6 enclosed habitats plus `S0`
   `deep-space-krogh-slab-transport-comparison` on `deep-space-ship`; `15` h/wk
   per enclosed habitat, `1.5` h/wk on `deep-space-ship`). Rather than losing
   hallmark breadth, `bioprinting-workbench` expanded from `2` to **`7` grounded
   `longevity_links`** (adding `5` new links in `settlement-005`; `5` audited
   `literature_evidence_only` `E1_in_vitro_or_correlative` `pending` links
   backed by PMC / Europe PMC / PubMed sources plus `2`
   `in_silico_or_synthetic_only` links with self-contained vendored sphere
   fixture SHA-256
   `5a0fe1fa8a100a01849e23f80b26a4302b0302218876f3b85cb47b38947bad55`).
2. **`cellular_senescence` Regression & Rescue:** In `settlement-004`,
   `cellular_senescence` had the portfolio's widest repository diversity (`6`
   non-educational links across `5` non-educational repos). Retiring
   `organoid-phenotyping` (`2` links), `senescence-module-score` (`1` link), and
   `senolytic-likeness-screen` (`1` link) eliminated **`3` of `5` repos and `4`
   of `6` non-educational links**, dropping `cellular_senescence` to just `2`
   non-educational links across `2` repos — which would have **regressed
   `cellular_senescence` back into `thin_evidence_flag=true`**
   (`non_educational_link_count <= 2`) while losing the SenMayo inflammatory
   specificity negative control. Three coordinated Phase-2 upgrades rescued
   `cellular_senescence` back to **`4` non-educational links across `3` active
   non-educational repos** (`bioprinting-workbench`,
   `geroscience-compound-atlas`, `regen-workbench`;
   `highest_research_evidence_depth = E3_in_vivo_model`,
   `thin_evidence_flag = false`):
   - `regen-workbench` Study A added
     `regen-workbench:longevity-senescence-inflammatory-negative-control` (`E1`,
     `pending`), preserving and quantifying the SenMayo vs. non-senescent
     inflammation confound offline across `GSE164241` and `GSE173078`.
   - `bioprinting-workbench` added
     `bioprinting-workbench:culture-senescence-and-senolytic-limits` (`E1`,
     `pending`, Sturm et al. 2019 `PMC6691995` + `senolytic-review-2026`
     `PMID:42775553`).
   - `geroscience-compound-atlas` replaced `6` broken `title_unrelated` curated
     senescence rows with `5` live PubMed XML dossier entries (`PMID:18451170`,
     `PMID:25754370`, `PMID:26147250`, `PMID:26657143`, `PMID:29988130`
     alongside `PMID:30279143`) with explicit thrombocytopenia and multi-kinase
     toxicity boundaries.

### Portfolio Comparison: `settlement-004` (`6bc04917`, 20 Repos) → `settlement-005` (`77cce813`, 14 Active Repos)

| Portfolio Metric | `settlement-004` (`6bc04917`) | `settlement-005` (`77cce813`) | Delta / Significance |
| --- | ---: | ---: | --- |
| Active contributing repositories | `20` (`12` longevity + `8` ops/methods) | **`14`** (`7` longevity + `7` ops) | `-6` retired read-only (`0` dangling deps; `83` live deps) |
| Active `bio-lab` repositories | `4` | **`1`** (`bioprinting-workbench`) | `4 → 1` consolidation; zero broken transport/custody refs |
| Modeled sites | `9` | `9` | Same 9 sites (`deep-space-ship` comparative transit only) |
| Task definitions / `(task, site)` units | `88` / `341` | **`75` / `270`** | `-13` definitions / `-71` units |
| Capabilities | `32` | **`31`** | `-1` (retired `regen-benchmark-kit` software agent) |
| Total weekly demand (h/wk) | `911.079854` | **`718.152354`** | `-192.9275` h/wk |
| Baseline automated / crew (h/wk) | `401.392354` / `509.6875` (`44.06%`) | **`347.652354` / `370.5` (`48.41%`)** | `<= S2` crew `345.1875` → `219.5`; `S3` floor `164.5` → `151`; `0` unalloc |
| Grounded unique `longevity_links` | `35` | **`38`** | **`+3` net links despite `-6` repos** (`34` lit, `4` in-silico, `0` synth) |
| Covered / research-covered hallmarks | `12/12` / `12/12` | **`12/12` / `12/12`** | Full breadth preserved under López-Otín et al. (2023) |
| **`E0`-only hallmarks** | `2/12` | **`0/12`** (`none`) | **Eliminated** (`telomere_attrition` & `loss_of_proteostasis` upgraded) |
| **Single-repo hallmarks** (non-ed = 1) | `4/12` | **`0/12`** (`none`) | **Eliminated** (every hallmark now has `>= 2` non-ed repos) |
| **Non-thin hallmarks (`thin=false`)** | `5/12` | **`7/12`** | `+2` (`deregulated_nutrient_sensing`, `chronic_inflammation` cleared; `cellular_senescence` rescued) |
| **Honestly thin hallmarks (`thin=true`)** | `7/12` | **`5/12`** | `telomere_attrition`, `epigenetic_alterations`, `loss_of_proteostasis`, `disabled_macroautophagy`, `dysbiosis` |
| **`E4_human_or_lifespan` claimed** | **`0/12`** | **`0/12`** (`none`) | **Strict non-overclaiming preserved across all 12 hallmarks** |
| `owner_review_status` breakdown | Not tracked in v2 | **`33` pending / `0` reviewed / `5` n/a** | Explicit owner full-text sign-off gate on all empirical links |
| Unique longevity task demand (h/wk) | `453.4275` (`33` tasks) | **`256`** (`16` tasks, `108` units) | Baseline `124` auto (`48.44%`) / `132` crew (`108` `S3` + `24` `<= S2`) |

---

## 2. Complete 12-Hallmark Evidence-Depth & `owner_review_status` Matrix

Derived verbatim from vendored `longevity-coverage.csv` (`12,990` bytes, SHA-256
`1f3e23633b55df264e8c5c1dd777913d514c9b32d3394ad0c54a3a315c875bd6`) and
`allocation.json` (`1,468,270` bytes, SHA-256
`9fb0aadcd290c60f155ef4da096dcb9b797b63fb6bf743c3ead6e6d26f18d178`), using the
canonical 12-hallmark taxonomy of **López-Otín et al. (2023), *Hallmarks of
aging: An expanding universe*, *Cell* 186(2):243–278,
`doi:10.1016/j.cell.2022.11.001`**.

- **Covered / research-covered hallmarks:** **`12/12`** (`uncovered_hallmarks: []`,
  `research_uncovered_hallmarks: []`).
- **Key evidence-depth invariants:** **`0/12` `E0`-only** (`e0_only_hallmarks: []`),
  **`0/12` single-repo** (`single_repo_hallmarks: []`), **`0/12` `E4_human_or_lifespan`**
  (`e4_claimed_hallmarks: []`).
- **Non-thin hallmarks (`thin_evidence_flag=false`, `7/12`):**
  `genomic_instability`, `deregulated_nutrient_sensing`,
  `mitochondrial_dysfunction`, `cellular_senescence`, `stem_cell_exhaustion`,
  `altered_intercellular_communication`, `chronic_inflammation`.
- **Honestly thin hallmarks (`thin_evidence_flag=true`, `5/12`, preserving
  `settlement-004`'s exact predicate — `highest_research_evidence_depth` is
  `null` or in `{E0_hypothesis_or_slogan, E1_in_vitro_or_correlative, in_silico_or_synthetic_only}`
  OR `non_educational_link_count <= 2`):** `telomere_attrition`,
  `epigenetic_alterations`, `loss_of_proteostasis`, `disabled_macroautophagy`,
  `dysbiosis`.
- **`owner_review_status` across `38` unique links:** **`33/38` `pending`**,
  **`0/38` `reviewed_with_claim_limits`**, and **`5/38`
  `not_applicable_synthetic_or_curriculum`** (`artificial-womb-models` × 2,
  `bioprinting-workbench` × 2 synthetic in-silico models,
  `uniStemCourseSimulators` × 1 curriculum).
- **Disjoint unique longevity-tagged task portfolio totals:** `16` unique task
  definitions (`108` `(task, site)` units) totaling **`256` h/wk** demand
  (`124` h/wk baseline automated [`48.44%` / `0.484375`], `132` h/wk crew =
  `108` h/wk immutable `S3_crew_judgement_only` floor across `7` longevity `S3`
  tasks + `24` h/wk `<= S2` crew on `bioprinting-workbench:printed-construct-imaging`,
  `0` h/wk unallocated).

> **Non-disjoint per-hallmark hours & link-incidence note:** Per
> `allocation.json["longevity_coverage"]["methodology_note"]`, per-hallmark
> weekly hours sum across all `(task, site)` units tagging that hallmark and
> **must not** be summed across rows as disjoint hours. Likewise, summing
> `link_count` across the 12 rows yields **`50` hallmark-link incidences**
> (`38` non-educational incidences + `12` curriculum incidences; `34` pending
> incidences across `33` unique pending links) derived from **`38` unique
> `link_id`s**, because
> `regen-workbench:longevity-senescence-inflammatory-negative-control` tags 2
> hallmarks (`cellular_senescence`, `chronic_inflammation`) and
> `uniStemCourseSimulators:geroscience-hallmarks-curriculum` tags all 12.

### Primary 12-Hallmark Coverage, Evidence-Depth & Owner-Review Matrix

| Hallmark (López-Otín et al., 2023) | Non-Educational Repos (`count`) | Approaches (All Repos) | `highest_research_evidence_depth` | `thin_evidence_flag` | `thin_evidence_reason` | Non-Ed / All Links | Pending / Rev / N/A | Linked Tasks | Lab (h/wk) | Auto (h/wk) | Crew (h/wk) |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `genomic_instability` | `base-editing-evidence`, `bioprinting-workbench`, `regen-workbench` (3) | `education_training`, `gene_editing`, `in_vitro_models` | `E3_in_vivo_model` | `false` | none | 4 / 5 | 4 / 0 / 1 | 5 | 84 | 40 | 44 |
| `telomere_attrition` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 2 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |
| `epigenetic_alterations` | `bioprinting-workbench`, `geroscience-compound-atlas`, `regen-workbench` (3) | `education_training`, `in_vitro_models`, `pharmacological` | `E1_in_vitro_or_correlative` | `true` | `highest_research_evidence_depth=E1_in_vitro_or_correlative (< E2_target_engagement)` | 3 / 4 | 3 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |
| `loss_of_proteostasis` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 2 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |
| `disabled_macroautophagy` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 2 / 0 / 1 | 6 | 101.5 | 55.5 | 46 |
| `deregulated_nutrient_sensing` | `bioprinting-workbench`, `geroscience-compound-atlas`, `regen-workbench` (3) | `education_training`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 3 / 4 | 3 / 0 / 1 | 6 | 101.5 | 55.5 | 46 |
| `mitochondrial_dysfunction` | `bioprinting-workbench`, `geroscience-compound-atlas`, `regen-workbench` (3) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 4 / 5 | 3 / 0 / 2 | 5 | 87.5 | 41.5 | 46 |
| `cellular_senescence` | `bioprinting-workbench`, `geroscience-compound-atlas`, `regen-workbench` (3) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 4 / 5 | 4 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |
| `stem_cell_exhaustion` | `anagen`, `bioprinting-workbench`, `geroscience-compound-atlas` (3) | `cell_replacement`, `education_training`, `pharmacological`, `tissue_engineering` | `E3_in_vivo_model` | `false` | none | 4 / 5 | 3 / 0 / 2 | 9 | 153 | 56 | 97 |
| `altered_intercellular_communication` | `anagen`, `artificial-womb-models`, `geroscience-compound-atlas`, `regen-workbench` (4) | `education_training`, `in_vitro_models`, `organ_replacement_or_perfusion`, `pharmacological`, `tissue_engineering` | `E3_in_vivo_model` | `false` | none | 5 / 6 | 3 / 0 / 3 | 9 | 122.5 | 62.5 | 60 |
| `chronic_inflammation` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `false` | none | 3 / 4 | 3 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |
| `dysbiosis` | `geroscience-compound-atlas`, `regen-workbench` (2) | `education_training`, `in_vitro_models`, `pharmacological` | `E3_in_vivo_model` | `true` | `non_educational_link_count=2 (<= 2)` | 2 / 3 | 2 / 0 / 1 | 5 | 87.5 | 41.5 | 46 |

*(Every hallmark also includes `uniStemCourseSimulators` Geroscience 0.9.0 as an
educational repo, bringing `repo_count = non_educational_repo_count + 1` across
all 12 rows; `unallocated_hours_per_week = 0` on all 12 rows.)*

### Per-Hallmark `evidence_depth` Grade Counts (`longevity-coverage.csv`)

| Hallmark | `highest_research_evidence_depth` | `E4` | `E3` | `E2` | `E1` | `E0` | `in_silico_or_synthetic_only` | `curriculum_only` | Non-Ed Links | Thin? |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `genomic_instability` | `E3_in_vivo_model` | 0 | 1 | 1 | 2 | 0 | 0 | 1 | 4 | `false` |
| `telomere_attrition` | `E3_in_vivo_model` | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 2 | `true` |
| `epigenetic_alterations` | `E1_in_vitro_or_correlative` | 0 | 0 | 0 | 3 | 0 | 0 | 1 | 3 | `true` |
| `loss_of_proteostasis` | `E3_in_vivo_model` | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 2 | `true` |
| `disabled_macroautophagy` | `E3_in_vivo_model` | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 2 | `true` |
| `deregulated_nutrient_sensing` | `E3_in_vivo_model` | 0 | 2 | 0 | 1 | 0 | 0 | 1 | 3 | `false` |
| `mitochondrial_dysfunction` | `E3_in_vivo_model` | 0 | 3 | 0 | 0 | 0 | 1 | 1 | 4 | `false` |
| `cellular_senescence` | `E3_in_vivo_model` | 0 | 1 | 0 | 3 | 0 | 0 | 1 | 4 | `false` |
| `stem_cell_exhaustion` | `E3_in_vivo_model` | 0 | 2 | 0 | 1 | 0 | 1 | 1 | 4 | `false` |
| `altered_intercellular_communication` | `E3_in_vivo_model` | 0 | 1 | 1 | 1 | 0 | 2 | 1 | 5 | `false` |
| `chronic_inflammation` | `E3_in_vivo_model` | 0 | 1 | 0 | 2 | 0 | 0 | 1 | 3 | `false` |
| `dysbiosis` | `E3_in_vivo_model` | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 2 | `true` |

### Complete Inventory of All 38 Grounded `longevity_links` (`allocation.json`)

Across the `7` active longevity-contributing repositories (`anagen` 2,
`artificial-womb-models` 2, `base-editing-evidence` 2, `bioprinting-workbench`
7, `geroscience-compound-atlas` 11, `regen-workbench` 13,
`uniStemCourseSimulators` 1), unique link counts are:
- **By `evidence_depth`:** **`0 × E4_human_or_lifespan`**, `15 × E3_in_vivo_model`,
  `2 × E2_target_engagement`, `16 × E1_in_vitro_or_correlative`,
  `0 × E0_hypothesis_or_slogan`, `4 × in_silico_or_synthetic_only`, and
  `1 × curriculum_only`.
- **By `evidence_level`:** `34 × literature_evidence_only`, `4 × in_silico_model`,
  `0 × synthetic_fixture`.
- **By `owner_review_status`:** **`33 × pending`**, `0 × reviewed_with_claim_limits`,
  `5 × not_applicable_synthetic_or_curriculum`.
- **Operations repositories emitting `0` biological longevity links by design (`7` repos):**
  `aerial-workload-study`, `follow-me-drone-agent`, `habitat-resource-sandbox`,
  `humanoid-robotics`, `iris-color-without-contacts`,
  `open-construction-equipment`, and `rural-florida-agriculture`.

| Link ID | Repository | Hallmarks | Approach | Evidence Level | Evidence Depth | `owner_review_status` |
| --- | --- | --- | --- | --- | --- | --- |
| `anagen:follicular-niche-signaling-intercellular-communication` | `anagen` | `altered_intercellular_communication` | `tissue_engineering` | `literature_evidence_only` | `E2_target_engagement` | `pending` |
| `anagen:mini-organ-regeneration-stem-cell-exhaustion` | `anagen` | `stem_cell_exhaustion` | `cell_replacement` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `artificial-womb-models:dimensionless-perfusate-boundary-exchange` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` | `in_silico_or_synthetic_only` | `not_applicable_synthetic_or_curriculum` |
| `artificial-womb-models:dimensionless-spatial-delivery-observability` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` | `in_silico_or_synthetic_only` | `not_applicable_synthetic_or_curriculum` |
| `base-editing-evidence:somatic-mutation-aging-scope-boundary` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `base-editing-evidence:variant-correction-offtarget-audit` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `bioprinting-workbench:culture-senescence-and-senolytic-limits` | `bioprinting-workbench` | `cellular_senescence` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `bioprinting-workbench:hpsc-genomic-instability-selection-audit` | `bioprinting-workbench` | `genomic_instability` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `bioprinting-workbench:krogh-slab-vascular-diffusion-model` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `in_silico_model` | `in_silico_or_synthetic_only` | `not_applicable_synthetic_or_curriculum` |
| `bioprinting-workbench:methylation-clock-and-reprogramming-limits` | `bioprinting-workbench` | `epigenetic_alterations` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `bioprinting-workbench:mtor-rapamycin-mouse-boundary` | `bioprinting-workbench` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `bioprinting-workbench:oxygen-diffusion-and-nad-boundary` | `bioprinting-workbench` | `mitochondrial_dysfunction` | `in_vitro_models` | `in_silico_model` | `in_silico_or_synthetic_only` | `not_applicable_synthetic_or_curriculum` |
| `bioprinting-workbench:vascular-diffusion-construct-literature` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `geroscience-compound-atlas:altered-intercellular-communication-literature` | `geroscience-compound-atlas` | `altered_intercellular_communication` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:cellular-senescence-literature` | `geroscience-compound-atlas` | `cellular_senescence` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:chronic-inflammation-literature` | `geroscience-compound-atlas` | `chronic_inflammation` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` | `geroscience-compound-atlas` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:disabled-macroautophagy-literature` | `geroscience-compound-atlas` | `disabled_macroautophagy` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:dysbiosis-literature` | `geroscience-compound-atlas` | `dysbiosis` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:epigenetic-alterations-literature` | `geroscience-compound-atlas` | `epigenetic_alterations` | `pharmacological` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `geroscience-compound-atlas:loss-of-proteostasis-literature` | `geroscience-compound-atlas` | `loss_of_proteostasis` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:mitochondrial-dysfunction-literature` | `geroscience-compound-atlas` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:stem-cell-exhaustion-literature` | `geroscience-compound-atlas` | `stem_cell_exhaustion` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `geroscience-compound-atlas:telomere-attrition-literature` | `geroscience-compound-atlas` | `telomere_attrition` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `regen-workbench:longevity-cellular-senescence-endothelial` | `regen-workbench` | `cellular_senescence` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-chronic-inflammation-gingival-panel` | `regen-workbench` | `chronic_inflammation` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` | `regen-workbench` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `regen-workbench:longevity-dysbiosis-confounding-denominator-audit` | `regen-workbench` | `dysbiosis` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-epigenetic-transient-reprogramming` | `regen-workbench` | `epigenetic_alterations` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-genomic-instability-editing-denominators` | `regen-workbench` | `genomic_instability` | `gene_editing` | `literature_evidence_only` | `E2_target_engagement` | `pending` |
| `regen-workbench:longevity-intercellular-vascularized-spheroid` | `regen-workbench` | `altered_intercellular_communication` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-macroautophagy-flux-denominator-audit` | `regen-workbench` | `disabled_macroautophagy` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` | `E3_in_vivo_model` | `pending` |
| `regen-workbench:longevity-proteostasis-turnover-denominator-audit` | `regen-workbench` | `loss_of_proteostasis` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-senescence-inflammatory-negative-control` | `regen-workbench` | `cellular_senescence`, `chronic_inflammation` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `regen-workbench:longevity-telomere-assay-denominator-audit` | `regen-workbench` | `telomere_attrition` | `in_vitro_models` | `literature_evidence_only` | `E1_in_vitro_or_correlative` | `pending` |
| `uniStemCourseSimulators:geroscience-hallmarks-curriculum` | `uniStemCourseSimulators` | All 12 hallmarks | `education_training` | `literature_evidence_only` | `curriculum_only` | `not_applicable_synthetic_or_curriculum` |

---

## 3. Phase-2 Empirical Audit Highlights & Honest Depth Boundaries (`5/12` Thin, `0/12` `E4`)

### A. `geroscience-compound-atlas`: `42` Live PubMed XML Receipts, `PMC4076149`, & `4/4` `needs_reading` Verdicts

`geroscience-compound-atlas` preserved unmodified
`data/curated/curated_evidence.csv` (`57` active rows; all displayed grades
withheld at `E0` pending owner sign-off) and `src/atlas/data/citation_audit.json`,
while adding a `45`-entry primary-source dossier study
(`docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, SHA-256
`176ec89ebe16a2190119eabb835c6e8f490ffcb0cb2bf0156f07f966050385b2`) backed by
**`42` live HTTP-200 NCBI PubMed E-utilities XML receipts**
(`FETCH_RECEIPTS.json`, SHA-256
`d2621b9854b400d57ba55255b618766867e6048afed89128eaafe4b87dd8b0ee`) plus a live
**`PMC4076149`** full-text XML verification (`136,976` bytes, SHA-256
`a01b61bfea406624360aeb6f69a997b96d3fe05fe1964f88eb0358a697768a2c`). All `11`
atlas links carry `owner_review_status: "pending"` and `0` `E4` claims (`10` at
`E3_in_vivo_model`, `1` hard-capped at `E1_in_vitro_or_correlative` for
`epigenetic_alterations`), eliminating both `settlement-004` `E0`-only gaps
(`telomere_attrition` and `loss_of_proteostasis`) and upgrading
`altered_intercellular_communication` from `E0` to `E3_in_vivo_model` while
keeping frozen 561-compound ChEMBL mTOR classifiers flagged as failed external
validation (`HGB AUROC 0.467–0.478`).

Crucially, `geroscience-compound-atlas` resolved all **`4/4` `needs_reading`
verdicts** from the `2026-10-07` title-screen audit with explicit primary-source
receipts:

| Curated Row | Compound / Hallmark | Cited PMID | `2026-12-02` `needs_reading` Verdict | Primary-Source Verification & Replacement |
| ---: | --- | --- | --- | --- |
| 37 | Nicotinamide mononucleotide (`mitochondrial_dysfunction`) | `PMID:24360282` (`PMC4076149`) | **`partially_substantiated_biochemical_only`** | Gomes et al. (2013 *Cell*) full text (`PMC4076149`) confirms 1-week IP NMN restored gastrocnemius biochemical OXPHOS/ATP in 22-month-old mice while explicitly reporting **no improvement in muscle strength** and no lifespan trial. |
| 46 | Berberine (`deregulated_nutrient_sensing`) | `PMID:15545992` | **`does_not_substantiate`** | Shuldiner & McLenithan (2004 *J Clin Invest* Comment) is a Randle-cycle commentary with zero mention of berberine or db/db mice; replaced in dossiers by Lee et al. (2006 *Diabetes*, `PMID:16873688`). |
| 49 | Curcumin (`chronic_inflammation`) | `PMID:19149749` | **`does_not_substantiate`** | Khansari et al. (2009 Review) contains zero mention of curcumin, IKK, or NF-kB translocation; replaced in dossiers by Jobin et al. (1999 *J Immunol*, `PMID:10477620`, in vitro with explicit PAINS and bioavailability caveats). |
| 57 | Epitalon (`telomere_attrition`) | `PMID:14501183` | **`does_not_substantiate`** | Anisimov et al. (2003 *Biogerontology*) is a female SHR mouse study with zero mention of telomerase or human fibroblasts; likely intended Khavinson et al. (2003, `PMID:12937682`) logged strictly as unreplicated `E0` note; curated rows 57–58 stay unmodified and withheld at `E0`. |

### B. `regen-workbench`: Study A (Inflammatory Negative Control) & Study B (4-Hallmark Denominator & Grouped-Split Continuity)

`regen-workbench` expanded from `6` to **`13` strictly
`literature_evidence_only` links across `11/12` hallmarks** (`9 × E1`, `1 × E2`,
`3 × E3`, `0 × E4`, all `owner_review_status: "pending"`; `stem_cell_exhaustion`
honestly omitted because no dedicated completed local study exists), keeping
`tools/data/research-progress.json` byte-untouched at **`29/29` verified cards**
(`52/52` pinned artifacts):

1. **Study A (`studies/senescence-inflammatory-negative-control-2026-12-02/`):**
   Pure-stdlib offline analysis (`results.json`, `41,014` B, SHA-256
   `eb8de5cc0757145488983a1b50c95bfb6d1ddc444cfefa18ee0637907de13d66`) reading
   `20` tracked files:
   - **`7/9` (`77.78%`) SenMayo vs. `0/9` (`0.00%`) Fridman overlap** on the
     tracked gingival inflammation panel (`CCL2`, `CXCL8`, `ICAM1`, `IL1A`,
     `IL1B`, `IL6`, `TNF` in SenMayo — Saul et al., 2022,
     `doi:10.1038/s41467-022-32552-1`; `0/9` in Fridman UP `77` / DN `13`,
     Fridman & Tainsky, 2008, `doi:10.1038/onc.2008.213`, `gmt_parity_exact: true`).
     Canonical cell-cycle arrest markers (`CDKN1A`, `CDKN2A`, plus `CDKN1C`,
     `CDKN2B`, `CDKN2D`, `RBL2`, `TP53`) sit `7/7` in `FRIDMAN_SENESCENCE_UP`
     and **`0/7` in SenMayo** (only `11` total genes shared between SenMayo and
     Fridman UP).
   - **Donor-omission fragility & cross-cohort sign discordance:** `6/6`
     `GSE164241` inflammation omission suites flip sign (`13/78` single-donor
     omission fits), while `GSE173078` healthy bulk inflammation slopes are
     uniformly negative (`-0.232162` to `-0.282083`, `pooling_allowed: false`).
   - **Non-senescent periodontitis confound:** In `GSE164241` (`13` healthy vs.
     `5` periodontitis donors), the inflammation panel rises **`+0.944408`**
     (observed mixture, `75.13×` the one-decade healthy slope) and
     **`+1.015966`** (common-RNA mixture with completely disjoint donor ranges,
     `donor_ranges_disjoint: true`), with `6/7` SenMayo-member inflammation
     genes elevated (mean `+0.922632` observed / `+0.999956` common-RNA). In
     `GSE173078`, periodontitis elevates the post-hoc 9-gene panel by
     `+0.450357` (gingivitis `+0.429697`) — rising sharply under bacterial
     inflammation in the exact cohort where chronological age slopes decline.
2. **Study B (`studies/thin-hallmarks-denominator-audit-2026-12-02/`):**
   Structured assay-denominator, negative-control, and falsification audit
   (`audit.json`, `37,553` B, SHA-256
   `8b057649f06b0fb33f211011ff07d44627f63d6e0870b4839552e044dba353af`) across
   the 4 thin non-epigenetic hallmarks (`telomere_attrition`,
   `loss_of_proteostasis`, `disabled_macroautophagy`, `dysbiosis`),
   cross-referencing `geroscience-compound-atlas`'s `DOSSIERS.json` and
   `FETCH_RECEIPTS.json` read-only, plus a read-only **grouped-split and
   provenance-receipt continuity audit** after `regen-benchmark-kit` retirement
   (`methods_package_added_to_regen_workbench: false`):
   - `regen-workbench`: `tools/frozen_evaluation.py` (`plan_freeze`, hash-chained
     `holdout_access` ledger, `final_test_not_in_training` mechanical binding)
     and `tools/verify_dossier.py`.
   - `base-editing-evidence`: elevated descriptive denominator & provenance
     anchor (`coverage-audit`, `verify-receipts`, `export-desk-receipt`; `23`
     studies / `54` observations, `27` documented / `27` explicit `null`,
     `20/20` Europe PMC receipts, `outcome-domain-rollup/1` pin
     `0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d`).
   - `geroscience-compound-atlas`: Bemis–Murcko scaffold partition validator
     (`_validate_scaffold_partition`) + `42` SHA-256-pinned NCBI PubMed XML
     receipts.

### C. `bioprinting-workbench`: Five Audited PMC / Europe PMC Literature Links & Sole `bio-lab` Anchor

As the sole active `bio-lab` repository (`7` total links: `5` newly added in
`settlement-005`; `5` `literature_evidence_only` `E1_in_vitro_or_correlative`
`pending` links + `2` `in_silico_or_synthetic_only`
`not_applicable_synthetic_or_curriculum` links), `bioprinting-workbench`
anchors five audited PMC / Europe PMC / PubMed open-access and abstract-only
literature links across five hallmarks:

1. `bioprinting-workbench:hpsc-genomic-instability-selection-audit`
   (`genomic_instability`, `E1`, `pending`): primary-text PMC audit of
   Merkle et al. (2017, `PMC5427175`, *TP53* clone selection), Halliwell et al.
   (2020, `PMC7355123`), Kurashima et al. (2024, `PMC11387781`, adverse mouse ES
   fork miscoordination), and Waldvogel et al. (2024, `PMC11408116`, clonal
   somatic mosaicism showing no single original genome exists to write back).
2. `bioprinting-workbench:culture-senescence-and-senolytic-limits`
   (`cellular_senescence`, `E1`, `pending`): Sturm et al. (2019, `PMC6691995`,
   primary human fibroblast replicative plateau) paired with
   `senolytic-review-2026` (`PMID:42775553`, abstract-only reading on tumor vs.
   aging model divergence and clinical-design gaps).
3. `bioprinting-workbench:methylation-clock-and-reprogramming-limits`
   (`epigenetic_alterations`, `E1`, `pending`): Sturm et al. (`PMC6691995`),
   Horvath (2013, `PMID:24138928`, correlational methylation predictor), and
   Ocampo et al. (2016, `PMID:27984723`, mouse-only cyclic OSKM; full
   reprogramming erases cell identity), reinforcing **epigenetic clocks ≠
   functional rejuvenation**.
4. `bioprinting-workbench:mtor-rapamycin-mouse-boundary`
   (`deregulated_nutrient_sensing`, `E1`, `pending`): abstract-only reading of
   Harrison et al. (2009, `PMID:19587680`, mouse-only late-life rapamycin across
   3 sites, conservatively capped at `E1` pending full-text & owner review;
   cancer postponement vs. aging retardation unresolved).
5. `bioprinting-workbench:vascular-diffusion-construct-literature`
   (`stem_cell_exhaustion`, `E1`, `pending`): four fetched PMC open-access
   sources (Mansouri & Leipzig 2021 `PMC10903443`; Seymour et al. 2022
   `PMC8988885`; Yeo et al. 2023 `PMC10658349`; Zhang et al. 2025 `PMC12277018`)
   on the 100–200 µm diffusion teaching band and channel-resolution limits.
- *(Plus 2 synthetic `in_silico_or_synthetic_only` links with
  `not_applicable_synthetic_or_curriculum`: `krogh-slab-vascular-diffusion-model`
  and `oxygen-diffusion-and-nad-boundary` pairing the vendored sphere fixture
  `5a0fe1fa8a10…` with the `PMID:42669985` NAD+ bioavailability caveat.)*

### D. Honest Breakdown of the `5/12` Thin Hallmarks vs. `7/12` Non-Thin Hallmarks & Zero `E4`

1. **`epigenetic_alterations` (`thin_evidence_flag=true`, `3` non-ed links across `3` repos, `highest_research_evidence_depth=E1_in_vitro_or_correlative`):**
   Clears the link-count threshold (`3 > 2`) and repo-diversity threshold (`3`
   repos), yet stays **honestly thin** strictly because every active link is
   capped at `E1_in_vitro_or_correlative` (`< E2_target_engagement`):
   **epigenetic clocks ≠ functional rejuvenation**. `geroscience-compound-atlas`
   grounds five biomarker-boundary papers (Bell 2019 `PMID:31767039`, Kabacik
   2022 `PMID:37034474`, Ying 2024 DamAge/AdaptAge `PMID:38243142`, Fahy 2019
   uncontrolled `n=9` TRIIM `PMID:31496122`, Abad 2013 in vivo OSKM teratoma
   safety limit `PMID:24025773`) alongside `regen-workbench`'s GSE165177
   collagen-transcript reanalysis and `bioprinting-workbench`'s Sturm/Horvath/Ocampo
   audit.
2. **Four Dual-Link `E3_in_vivo_model` Thin Hallmarks (`thin_evidence_flag=true`, `non_educational_link_count=2 <= 2`, `2` non-ed repos each: `geroscience-compound-atlas` + `regen-workbench`):**
   - **`telomere_attrition`:** Upgraded from `E0` to `E3_in_vivo_model` via
     Bernardes de Jesus et al. (2012 murine viral **AAV9-mTERT**,
     `PMID:22585399` — explicitly NOT Epitalon and NOT an oral compound), paired
     directly with constitutive-mTERT oncogenesis negative controls (Artandi
     2002 `PMID:12034875`, Gonzalez-Suarez 2001 `PMID:11387197`) and TRF vs.
     Flow-FISH vs. qPCR / shortest-telomere assay-denominator limits
     (`PMID:25409313`, `PMID:29335378`); lacks a 3rd independent repository.
   - **`loss_of_proteostasis`:** Upgraded from `E0` to `E3_in_vivo_model` via
     Zhang 2019 (`PMID:31474573`), Alsaleh 2020 (`PMID:33317695`), Ravikumar
     2004 (`PMID:15146184`), and Spilman 2010 (`PMID:20376313`, noting zero
     autophagy rise in non-transgenic controls) plus Study B's chaperone/UPR/UPS
     turnover denominator audit; lacks a 3rd independent repository.
   - **`disabled_macroautophagy`:** Paired with Klionsky 2021 (`PMID:33634751`,
     requiring `+/-` bafilomycin A1 lysosomal-turnover clamps), Majumder 2011
     (`PMID:21980451`, late-stage 15-month failure boundary), Kim 2011
     (`PMID:21258367`), Bharath 2020 (`PMID:32402267`), spermidine
     (`PMID:27841876`), and urolithin A (`PMID:27400265`) plus Study B's flux
     denominator audit; lacks a 3rd independent repository.
   - **`dysbiosis`:** Diversified beyond the single murine acarbose SCFA edge
     (`PMID:31195972`/`PMID:30728281`) via Smith 2017 killifish
     (`PMID:28826469`), Barcena 2019 progeria mouse FMT (`PMID:31332389`), and
     Wilmanski 2021 `>9,000`-human observational uniqueness cohort
     (`PMID:33619379`) plus Study B's cage/tank replicate & quantitative
     microbial load (qMP) denominator audit; lacks a 3rd independent repository.
3. **Seven Non-Thin Hallmarks (`thin_evidence_flag=false`, all `E3_in_vivo_model`, still `0` `E4`):**
   `genomic_instability` (`4` links / `3` repos), `deregulated_nutrient_sensing`
   (`3` / `3`, newly cleared thin threshold via `bioprinting-workbench`),
   `mitochondrial_dysfunction` (`4` / `3`), `cellular_senescence` (`4` / `3`,
   rescued), `stem_cell_exhaustion` (`4` / `3`),
   `altered_intercellular_communication` (`5` / `4`, upgraded `E2 → E3` via
   `geroscience-compound-atlas` dossiers while `artificial-womb-models` cleanly
   excludes perinatal ovine/human candidate observations from aging claims), and
   `chronic_inflammation` (`3` / `2`, newly cleared thin threshold via
   `regen-workbench` Study A + tracked gingival panel).
4. **Why `E4_human_or_lifespan` remains `0/12`:** Historical mouse ITP rows in
   `geroscience-compound-atlas` stay withheld at `E0` in `curated_evidence.csv`
   and capped at `E3` in `operations-contribution/3` (zero human longevity
   outcome); FDA NDA 215244 SS-31 exposure and observational rapamycin cohorts
   do not prove human rejuvenation; monogenic base-editing rescues
   (`base-editing-evidence`) refuse extrapolation to ordinary aging; `anagen`
   hair/tooth registries carry `UNVERIFIED`/`STALE` boundaries (`vdphl01.json`
   90-day boundary `2027-01-01`); all `33` empirical links remain
   `owner_review_status: "pending"`; and `scientific_review` remains
   `not_established_by_this_tool` (`confirmatory_claim_allowed: false`).

---

## 4. Counterfactual 4-Scenario `CAP-INC` Synergy, Dual `settlement-002` Crosscheck & Energy/Thermal Overlay

Derived verbatim from vendored `counterfactual-cap-inc.csv` (`9,175` bytes,
SHA-256 `2bdaa2ff855fbb68b980bcdedbb961bbfa1a27d60372391f6ccf218fec711ba4`),
`energy-thermal-overlay.csv` (`4,311` bytes, SHA-256
`ddea3d440b0652ba734f93030590a1f3311d415f5f1f3940abb4d1ea7c190df3`), and
`allocation.json`.

> **Strict Simulation-Only / `R0` Caveats (True on Every Row):**
> `counterfactual_simulation_only=true`, `readiness=R0`,
> `physical_operation_authorized=false`, **`sterile_fluid_path=false`**,
> `gates_status=BG-001..015 UNRESOLVED`. Retired `organoid-phenotyping`
> `sterile_technique` and `CAP-INC-04` mask-QC triage are excluded; only the 4
> active hardware skill gaps (`instrument_operation`, `planting_harvesting`,
> `liquid_handling`, `irrigation_maintenance`) are simulated.

### Four-Scenario Portfolio & Unique Longevity Automation Trajectory (`counterfactual-cap-inc.csv`)

| Counterfactual Scenario | Portfolio Auto (h/wk) | Portfolio Crew (h/wk) | `<= S2` Rem | Portfolio Auto % | Humanoid Alloc / Cap (h/wk) | Fab Bay (h/wk) | Portfolio Crew Freed | Sat Sites | Pocket Pal Cap / Alloc (kWh/wk) | Unique Longevity Auto / Demand (h/wk) | Unique Longevity Auto % (`<= S2` Rem) | Longevity Crew Freed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline_r0` | `347.652354` | `370.5` | `219.5` | `48.41%` (`0.484093`) | `108.5 / 300.38001` | `48.152354` | `0` | `0` | `600.76002 / 217` | `124 / 256` | `48.44%` (`0.484375`; `24`) | `0` |
| `post_cap_inc_same_fleet` | `543.332361` | `174.819993` | `23.819993` | `75.66%` (`0.75657`) | `271.680007 / 300.38001` | `80.652354` | `195.680007` | **`3`** | `600.76002 / 543.360014` | `141.5 / 256` | `55.27%` (`0.552734`; `6.5`) | `17.5` |
| `post_cap_inc_targeted_fleet_relief` | **`567.152354`** | **`151`** | **`0`** | **`78.97%`** (`0.789738`) | `298.5 / 405.38001` | `77.652354` | **`219.5`** | **`0`** | **`810.76002 / 597`** | **`148 / 256`** | **`57.81%`** (`0.578125`; **`0`**) | **`24`** |
| `post_cap_inc_full_fleet_relief` | `567.152354` | `151` | `0` | `78.97%` (`0.789738`) | `346.5 / 594.38001` | `29.652354` | `219.5` | `0` | `1188.76002 / 693` | `148 / 256` | `57.81%` (`0.578125`; `0`) | `24` |

### Targeted 3-Site Fleet-Relief Synergy vs. Full 8-Site Relief & Least-Displacement Proof

- **Exact 3-site saturation under `post_cap_inc_same_fleet`:** Unlocking the 4
  active hardware skills on the baseline fleet (`300.38001` h/wk) frees
  `195.680007` h/wk portfolio-wide but saturates **only 3 of 9 sites**:
  `moon-subsurface` (`41.205003/41.205003`, `5.794997` `<= S2` rem),
  `mars-subsurface` (`44.475004/44.475004`, `2.524996` `<= S2` rem), and
  `orbital-station` (`21/21`, `15.5` `<= S2` rem — where saturation briefly
  reduces `orbital-station` longevity automation from `47.30%` to `40.54%`,
  leaving all `6.5` h/wk of `<= S2` longevity spillover on `orbital-station`).
- **Targeted 3-site relief (`+105` h/wk / `+210` kWh/wk) hits the exact `151` h/wk
  `S3` floor on all 9 sites:** Adding `+1` Pocket Pal unit **only** on those 3
  saturated sites (`+42` h/wk `moon-subsurface`, `+42` h/wk `mars-subsurface`,
  `+21` h/wk `orbital-station`) clears **100% of `<= S2` overflow** (`219.5/219.5`
  h/wk portfolio crew freed; `24/24` h/wk `<= S2` longevity crew freed on
  `bioprinting-workbench:printed-construct-imaging`; `0` saturated sites; exact
  `151` h/wk portfolio `S3` floor across `12` tasks and exact `108` h/wk
  longevity `S3` floor across `7` longevity `S3` tasks: `bioprinting-workbench:bioink-handling`
  `36`, `regen-workbench:evidence-desk-curation-governance` `16`,
  `uniStemCourseSimulators:geroscience-curriculum-evidence-training` `16`,
  `geroscience-compound-atlas:human-evidence-grade-claim-adjudication` `14`,
  `base-editing-evidence:human-evidence-adjudication-signoff` `12`,
  `anagen:human-registry-and-reconstitution-curation-review` `7`, and
  `artificial-womb-models:parameter-boundary-assumption-audit` `7`).
- **Massive efficiency savings vs. full 8-site relief (`+294` h/wk / `+588` kWh/wk):**
  Full 8-site relief frees **`0` additional crew hours** (`219.5` vs `219.5`
  h/wk) while adding `189` h/wk (`378` kWh/wk = `54` kWh/d) excess capacity and
  causing `48` h/wk of already-automated `fabrication_bay` tasks to displace
  onto `humanoid` under `(-rem_cap, cap_id)` tie-breaking (`+96` kWh/wk
  charging). Targeted 3-site relief therefore saves **`64.29%` (`0.642857`) of
  added capacity charging** (`189` h/wk / `378` kWh/wk) and **`96` kWh/wk**
  (`13.714286` kWh/d) of allocated charging (`597` vs. `693` kWh/wk), while
  adding `0` Pocket Pal units in rural Florida and `0` W extra transit thermal
  load on `deep-space-ship`.
- **Read-only `least_displacement_sensitivity` verification:** Both
  `retain_baseline_non_humanoid` and `prefer_non_humanoid_stationary_first`
  achieve `identical_portfolio_crew_hours_freed_all_scenarios=true` and
  `identical_per_site_crew_hours_all_scenarios=true` with `0` baseline
  non-humanoid displacement (saving an extra `6` kWh/wk under targeted relief
  and `37` / `102` kWh/wk under full relief).

### Per-Site Counterfactual & Baseline Humanoid Skill-Gap Breakdown

| Site | Tier | Demand (h/wk) | Baseline Auto % (Longevity %) | Same-Fleet `<= S2` Rem (Hum Alloc/Cap, Sat?) | Targeted Relief `<= S2` Rem (Hum Alloc/Cap, Sat?; Longevity %) | Full Relief Hum Alloc/Cap | Crew Freed Same / Targeted / Full |
| --- | --- | ---: | --- | --- | --- | ---: | ---: |
| `earth-subsurface` | `priority_integrated` | `120.198568` | `49.25%` (`47.30%`) | `0` (`50.5/53.700003`, ok) | `0` (`50.5/53.700003`, ok; `58.11%`) | `67.75/95.700003` | `39.5` / `39.5` / `39.5` |
| `moon-subsurface` | `priority_integrated` | `91.486927` | `38.24%` (`47.30%`) | `5.794997` (`41.205003/41.205003`, **SAT**) | `0` (`47/83.205003`, ok; `58.11%`) | `47/83.205003` | `30.205003` / `36` / `36` |
| `mars-subsurface` | `priority_integrated` | `95.299548` | `40.19%` (`47.30%`) | `2.524996` (`44.475004/44.475004`, **SAT**) | `0` (`50/86.475004`, ok; `58.11%`) | `50/86.475004` | `33.475004` / `36` / `36` |
| `earth-underwater` | `comparative_exploration` | `81.7512` | `41.90%` (`47.30%`) | `0` (`38/42`, ok) | `0` (`38/42`, ok; `58.11%`) | `41/84` | `27` / `27` / `27` |
| `orbital-station` | `comparative_exploration` | `81.814275` | `46.83%` (`47.30%`) | `15.5` (`21/21`, **SAT**; long `40.54%`) | `0` (`36.5/42`, ok; `58.11%`) | `36.5/42` | `7` / `22.5` / `22.5` |
| `satellite-platform` | `comparative_exploration` | `4` | `100%` (`0%`) | `0` (`4/7`, ok) | `0` (`4/7`, ok; `0%`) | `4/7` | `0` / `0` / `0` |
| `sky-island` | `comparative_exploration` | `95.132218` | `50.07%` (`47.30%`) | `0` (`37/42`, ok) | `0` (`37/42`, ok; `58.11%`) | `43/84` | `26` / `26` / `26` |
| `earth-surface-rural-florida` | `terrestrial_field_site` | `89.769618` | `68.81%` (`47.62%`) | `0` (`17.5/28`, ok) | `0` (`17.5/28`, ok; `47.62%`) | `34.75/70` | `17.5` / `17.5` / `17.5` |
| `deep-space-ship` | `comparative_transit_ledger` | `58.7` | `49.74%` (`59.57%`) | `0` (`18/21`, ok) | `0` (`18/21`, ok; `59.57%`) | `22.5/42` | `15` / `15` / `15` |
| **`PORTFOLIO_TOTAL`** | `portfolio_total` | **`718.152354`** | **`48.41%` (`48.44%`)** | **`23.819993` (`271.680007/300.38001`, 3 SAT)** | **`0` (`298.5/405.38001`, 0 SAT; `57.81%`)** | **`346.5/594.38001`** | **`195.680007` / `219.5` / `219.5`** |

*Baseline humanoid skill gaps (`219.5` h/wk unique `<= S2` ceiling; `221.5` h/wk
non-disjoint sum): Rank 1 `instrument_operation` (`86.5` h/wk, 8 sites, 5 tasks,
**1 longevity task**: `bioprinting-workbench:printed-construct-imaging` `24`
h/wk), Rank 2 `planting_harvesting` (`61` h/wk, 0 longevity), Rank 3
`liquid_handling` (`44` h/wk, 0 longevity), Rank 4 `irrigation_maintenance`
(`30` h/wk, 0 longevity).*

### Dual `settlement-002` Crosscheck (`7/7` Clear Adjusted 14-Repo Surplus)

Preserving frozen `examples/settlement-002/balance/multisite-balance.json`
verbatim (`SHA-256 4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736`),
baseline `settlement-005` robot allocations still report frozen
`exceeds_settlement_002_surplus` on `earth-subsurface` (`24.75` vs. `24.581718`
h/wk) and `orbital-station` (`14` vs. `13.219472` h/wk). Once the frozen
`settlement-002` robot demand of pruned `organoid-phenotyping` (`9.625` h/wk on
`earth-subsurface`; `4.8125` h/wk on each of `moon-subsurface`,
`mars-subsurface`, `earth-underwater`, `orbital-station`, `sky-island`) is
added back read-only under `active_14_repo_adjusted_surplus`, **`7/7`
baseline-covered sites clear `within_active_14_repo_adjusted_surplus`**
(`earth-subsurface`: `24.75 <= 34.206718`; `orbital-station`: `14 <= 18.031972`;
`earth-surface-rural-florida` and `deep-space-ship` remain `no_baseline`).

### Energy & Thermal Overlay (`energy-thermal-overlay.csv`) + 14-Repo `deep-space-ship` Ledger 1/2/4 Delta

- **Pruned `settlement-002` electrical isolation:** Isolating pruned
  `organoid-oxygen-lab` + `organoid-phenotyping` electrical demand read-only
  lowers reference habitat electrical demand by `12.2475` kWh/d on
  `earth-subsurface` (`988.650014` → `976.402514` kWh/d) and `6.98875` kWh/d on
  each of `moon-subsurface`, `mars-subsurface`, `earth-underwater`,
  `orbital-station` (`318.036569` → `311.047819` kWh/d), and `sky-island` (`0`
  on `satellite-platform`), while every site's `settlement-002` net electrical
  balance remains negative (`-832.402514` to `-6.24` kWh/d).
- **Rural Florida seasonal microgrid & OCE workshop:** Seasonal solar `444`
  (baseline) / `355.2` (wet) / `488.4` (dry) kWh/d; curtailed solar `170.2` /
  `78` / `217.4` kWh/d. Five-repo compound campus midday load is `31.351548`
  kWh/d base (`40.194292%` of wet-season `78` kWh/d curtailed; headroom
  `46.648452` kWh/d) vs. `43.351548` kWh/d with `+1` Pocket Pal (`55.578908%`;
  headroom `34.648452` kWh/d), with `bioprinting-workbench` (`4.701548` kWh/d)
  adding `+0.783591` kWh during the 4h storm outage; targeted relief requires
  `0` added Pocket Pal units in Florida. OCE terrestrial workshop reference is
  `5.65` kWh/d (`3.6` fab + `2.05` maint).
- **`deep-space-ship` 14-Repo Ledger 1/2/4 Sensitivity Delta (frozen
  `deep-space-ship-ledgers-v2.json` unmodified; `physical_flight_ready=false`,
  `habitability_assessed=false`):**
  - Electrical reference: `318.036569` → `311.047819` kWh/d (`-6.98875` kWh/d).
  - Primary heat load: `15.651524` → `15.360326` kW (`-0.291198` kW).
  - Ledger 4 microgravity ECLSS overhead: `3.009499` → `3.006903` kW
    (`72.227967` → `72.165663` kWh/d, `-0.002596` kW); augmented heat load:
    `18.661022` → `18.367228` kW (`-0.293794` kW).
  - **Ledger 1 radiator sensitivity (50 m² nominal, CODATA `5.670374419e-8`):**
    at `50 K` (`17.029767` kW rejected), primary margin improves `+1.378244` →
    `+1.669442` kW (`A_req` `45.953428` → `45.09846` m²) while `+L4` remains in
    deficit (`-1.631255` → `-1.337461` kW, `A_req` `54.789422` → `53.926833`
    m²); at `200 K` (`13.188975` kW), primary `-2.462549` → `-2.171351` kW and
    `+L4` `-5.472048` → `-5.178254` kW; at `240 K` (`9.049329` kW), primary
    `-6.602194` → `-6.310997` kW and `+L4` `-9.611693` → `-9.317899` kW. Even
    after pruning two retired bio-lab repos, the 50 m² radiator remains
    undersized across all `+L4` and sunlit/warm sink cases.
  - **Ledger 2 zero-ISRU water throughput & O2-limited endurance:** Water
    throughput falls `186.4817` → `185.9625` L/d (`-0.5192` L/d from pruned
    `organoid-oxygen-lab`; active biolab aqueous return `0` L/d). At nominal
    75% H2O / 50% O2 partial closure, tanked water endurance rises `257.397911`
    → `258.116556` days (`+0.718645` d), while transit endurance remains
    **O2-limited at `238.095238` days** (unchanged because crew O2 = `20.16`
    kg/d).

---

## 5. Next-Wave Priorities (`settlement-006` Learning Roadmap)

1. **Priority 1 — Owner `S3` full-text review of the `33` pending empirical links before any curated-table edits:**
   The `settlement-005` wave resolved `E0`-only and single-repo gaps through
   agent-run primary-source receipts, leaving **`33/38` links at
   `owner_review_status: "pending"`** (`0` reviewed). Before mutating
   `geroscience-compound-atlas/data/curated/curated_evidence.csv` (currently
   unmodified & withheld at `E0`) or upgrading any displayed grade, schedule
   personal owner `S3` full-text adjudication of: (a) the `45` live PubMed
   dossier entries and `4/4` `needs_reading` verdicts in
   `geroscience-compound-atlas`; (b) the `13` links in `regen-workbench`
   (including Study A & Study B); (c) the `5` audited literature links in
   `bioprinting-workbench`; (d) the `2` links in `base-editing-evidence`; and
   (e) the `2` links in `anagen` (re-verifying `docs/data/vdphl01.json` before
   its `2027-01-01` 90-day staleness boundary).
2. **Priority 2 — Independent 3rd-repository corroboration for the `5/12` remaining thin hallmarks:**
   - For the 4 dual-link `E3` thin hallmarks (`telomere_attrition`,
     `loss_of_proteostasis`, `disabled_macroautophagy`, `dysbiosis`), add an
     independent 3rd non-educational repository (or orthogonal empirical
     modality) carrying assay-denominator and negative-control guards so each
     clears `non_educational_link_count <= 2`.
   - For `epigenetic_alterations` (already `3` links across `3` repos, thin
     solely because capped at `E1_in_vitro_or_correlative`), require causal
     chromatin-accessibility, functional-organ-endpoint, and teratoma-safety
     denominators before any `E2`+ evaluation, while **permanently preserving
     the rule `epigenetic clocks ≠ functional rejuvenation`**.
3. **Priority 3 — Preserve strict `0/12` `E4`, `R0`, and physics non-overclaiming boundaries:**
   Continue refusing unverified `E4_human_or_lifespan` claims across all 12
   hallmarks; keep `counterfactual_simulation_only=true`, `readiness=R0`,
   `physical_operation_authorized=false`, `sterile_fluid_path=false`, and
   `BG-001..015 UNRESOLVED`; and treat the `deep-space-ship` radiator deficits
   (`-1.337461` to `-9.317899` kW with `+L4` overhead) and `O2`-limited
   endurance (`238.095238` d) as unresolved synthetic engineering design
   constraints, never flight readiness.
4. **Priority 4 — Research Desk governance & external benchmark continuity:**
   Keep `tools/data/research-progress.json` byte-untouched at `29/29` verified
   cards (`52` artifacts) until preserved WIP desk changes settle. Consistent
   with `AGENTS.md` and Study B's continuity audit
   (`methods_package_added_to_regen_workbench: false`), keep `regen-workbench`
   as the read-only study/receipt desk and host any future generic ML benchmark
   runner (replacing retired `regen-benchmark-kit`) in a separate sibling
   methods repository whose SHA-256 receipts bind into
   `tools/frozen_evaluation.py`.

Exact commit hashes, byte counts, SHA-256 digests, all 14 active and 6 retired
repositories, and non-modification of `tools/data/research-progress.json`
(`29/29` verified cards) are recorded in [PROVENANCE.md](PROVENANCE.md); a
concise executive summary is in [SUMMARY.md](SUMMARY.md).
