# Settlement-003 Longevity Research Roadmap Study (2026-12-01)

> **AI-assisted personal hobby and learning synthesis.** This roadmap was
> compiled by an AI coding agent directly from the frozen Phase 3
> `habitat-resource-sandbox` operations-and-longevity allocation snapshot
> (`settlement-003`, branch `agy/settlement-003`, commit
> `00508c633b061a24d91ae31a1419dea5dae83966`). **"Eternal youth" is stated
> strictly as a long-term research aspiration** — never as a demonstrated
> capability, intervention, or near-term deliverable. Every longevity link
> counted here is strictly `literature_evidence_only`, `in_silico_model`, or
> `synthetic_fixture`.
>
> **Standing Non-Readiness Boundaries:** `BG-001..015` remain **UNRESOLVED**
> (`constructionBlocked=true`, `nonHabitable=true`, human authority required);
> `sustainability` remains **`not_assessed`** across all 9 sites; integrated
> `deep-space-ship` remains **`exploratory_deferred`**; all hardware performers
> (`humanoid`, `drone`, `construction_equipment`, `fabrication_bay`) remain
> **`R0` / simulation-only**; `scientific_review` remains
> **`not_established_by_this_tool`** (`unrecorded_in_catalog`); and
> `confirmatory_claim_allowed` remains **`false`**. No clinical, therapeutic,
> anti-aging efficacy, regenerative, wet-lab protocol, habitation,
> life-support, agronomic, fabrication, or construction readiness is claimed.

## 1. Scope & Research Framing

Across `15` contributing repositories and `9` declared sites (`8` active plus
deferred `deep-space-ship`), the synthetic `settlement-003` weekly operations
allocation models `62` task definitions (`235` `(task, site)` units), `30`
capabilities, `740.501` h/wk total demand (`292.8135` h/wk automated,
`447.6875` h/wk crew, `0` h/wk unallocated; automation fraction `0.395426`),
and `19` grounded `longevity_links` spanning `8` longevity-contributing
repositories (`7` other contributing repositories emit `0` longevity links by
design).

This study organizes those `19` evidence-only / in-silico / synthetic links
against the canonical 12-hallmark aging framework of **López-Otín et al.
(2023), *Hallmarks of aging: An expanding universe*, *Cell* 186(2):243–278,
`doi:10.1016/j.cell.2022.11.001`** to:

1. Record exact cross-portfolio hallmark, approach, evidence-level, and weekly
   task-hour coverage without overclaiming.
2. Rank genuine research and portfolio coverage gaps into actionable future
   learning waves (Tiers 1–3).
3. Quantify how future verified humanoid lab-automation skills (still `R0` /
   simulation-only today) could free crew hours on `<= S2_human_in_loop`
   longevity-linked bio-lab tasks while keeping `S3_crew_judgement_only` work
   human-owned.
4. Provide explicit **link-only, non-wave** pointers to five sibling workspace
   repositories that were intentionally excluded from `settlement-003` and
   could inform future waves after independent review.

## 2. Complete 12-Hallmark × Approach × Repository Coverage Matrix

Derived directly from vendored `longevity-coverage.csv` (`6,740` bytes, SHA-256
`9fe88d28799b6beafa4523c1cc2beb9bda4c499903cb1129718a43ec384fce0e`) and
`allocation.json` (`292,932` bytes, SHA-256
`03122bf6e83c49f1d98fe61b181196f859a70617f59e6a5668a1f9b4c1a41fac`), using the
12-hallmark taxonomy of López-Otín et al. (2023), *Cell* 186(2):243–278,
`doi:10.1016/j.cell.2022.11.001`.

- **Covered hallmarks (any `longevity_link`):** `11/12` (`1` uncovered:
  `dysbiosis`)
- **Research-covered hallmarks (non-`education_training`):** `7/12` (`5`
  research-uncovered: `telomere_attrition`, `loss_of_proteostasis`,
  `disabled_macroautophagy`, `chronic_inflammation`, `dysbiosis`)
- **Disjoint longevity-tagged task portfolio totals:** `20` unique task
  definitions across `8` longevity-contributing repositories totaling
  `339.1075` h/wk demand (`108.92` h/wk automated, `230.1875` h/wk crew =
  `80.5` h/wk `S3_crew_judgement_only` + `149.6875` h/wk `<= S2_human_in_loop`,
  `0` h/wk unallocated).

> **Non-disjoint per-hallmark hours note:** Per `allocation.json`
> (`longevity_coverage.methodology_note`), per-hallmark weekly hours sum across
> all `(task, site)` units whose `task.longevity_hallmarks` includes that
> hallmark. Multi-hallmark tasks (such as `regen-workbench` Desk tasks covering
> 5 hallmarks, `organoid-phenotyping` tasks covering 2 hallmarks, and
> `uniStemCourseSimulators` curriculum training covering 11 hallmarks)
> contribute to every hallmark they tag and **must not** be summed across rows
> as disjoint hours.

| Hallmark (López-Otín et al., 2023) | Covered | Research Covered | All Repos (`count`) | Non-Educational Repos (`count`) | Approaches | Evidence Levels | Links | Linked Tasks | Lab (h/wk) | Auto (h/wk) | Crew (h/wk) | Unalloc (h/wk) |
| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `genomic_instability` | `true` | `true` | `base-editing-evidence`, `regen-workbench`, `uniStemCourseSimulators` (3) | `base-editing-evidence`, `regen-workbench` (2) | `education_training`, `gene_editing` | `literature_evidence_only` | 4 | 5 | 73.5 | 35 | 38.5 | 0 |
| `telomere_attrition` | `true` | `false` | `uniStemCourseSimulators` (1) | — (0) | `education_training` | `literature_evidence_only` | 1 | 1 | 14 | 0 | 14 | 0 |
| `epigenetic_alterations` | `true` | `true` | `regen-workbench`, `uniStemCourseSimulators` (2) | `regen-workbench` (1) | `education_training`, `in_vitro_models` | `literature_evidence_only` | 2 | 3 | 49 | 21 | 28 | 0 |
| `loss_of_proteostasis` | `true` | `false` | `uniStemCourseSimulators` (1) | — (0) | `education_training` | `literature_evidence_only` | 1 | 1 | 14 | 0 | 14 | 0 |
| `disabled_macroautophagy` | `true` | `false` | `uniStemCourseSimulators` (1) | — (0) | `education_training` | `literature_evidence_only` | 1 | 1 | 14 | 0 | 14 | 0 |
| `deregulated_nutrient_sensing` | `true` | `true` | `regen-workbench`, `uniStemCourseSimulators` (2) | `regen-workbench` (1) | `education_training`, `pharmacological` | `literature_evidence_only` | 2 | 3 | 49 | 21 | 28 | 0 |
| `mitochondrial_dysfunction` | `true` | `true` | `open-perfusion-rig`, `organoid-oxygen-lab`, `regen-workbench`, `uniStemCourseSimulators` (4) | `open-perfusion-rig`, `organoid-oxygen-lab`, `regen-workbench` (3) | `education_training`, `in_vitro_models`, `pharmacological` | `in_silico_model`, `literature_evidence_only`, `synthetic_fixture` | 6 | 6 | 103 | 39 | 64 | 0 |
| `cellular_senescence` | `true` | `true` | `organoid-phenotyping`, `regen-workbench`, `uniStemCourseSimulators` (3) | `organoid-phenotyping`, `regen-workbench` (2) | `education_training`, `in_vitro_models` | `in_silico_model`, `literature_evidence_only`, `synthetic_fixture` | 4 | 8 | 138.6875 | 21 | 117.6875 | 0 |
| `stem_cell_exhaustion` | `true` | `true` | `bioprinting-workbench`, `organoid-phenotyping`, `uniStemCourseSimulators` (3) | `bioprinting-workbench`, `organoid-phenotyping` (2) | `education_training`, `in_vitro_models`, `tissue_engineering` | `in_silico_model`, `literature_evidence_only`, `synthetic_fixture` | 5 | 9 | 193.6875 | 30 | 163.6875 | 0 |
| `altered_intercellular_communication` | `true` | `true` | `artificial-womb-models`, `open-perfusion-rig`, `uniStemCourseSimulators` (3) | `artificial-womb-models`, `open-perfusion-rig` (2) | `education_training`, `organ_replacement_or_perfusion` | `in_silico_model`, `literature_evidence_only`, `synthetic_fixture` | 4 | 5 | 45.92 | 25.92 | 20 | 0 |
| `chronic_inflammation` | `true` | `false` | `uniStemCourseSimulators` (1) | — (0) | `education_training` | `literature_evidence_only` | 1 | 1 | 14 | 0 | 14 | 0 |
| `dysbiosis` | `false` | `false` | — (0) | — (0) | — | — | 0 | 0 | 0 | 0 | 0 | 0 |

### Inventory of All 19 Grounded `longevity_links` in `allocation.json`

Every link below is recorded verbatim by `link_id` in `allocation.json` across
the `8` longevity-contributing repositories (`artificial-womb-models` 2,
`base-editing-evidence` 2, `bioprinting-workbench` 2, `open-perfusion-rig` 2,
`organoid-oxygen-lab` 2, `organoid-phenotyping` 2, `regen-workbench` 6,
`uniStemCourseSimulators` 1). None establishes biological efficacy, wet-lab
protocol readiness, or clinical translation.

| Link ID | Repository | Hallmarks | Approach | Evidence Level |
| --- | --- | --- | --- | --- |
| `artificial-womb-models:dimensionless-perfusate-boundary-exchange` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` |
| `artificial-womb-models:dimensionless-spatial-delivery-observability` | `artificial-womb-models` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `in_silico_model` |
| `base-editing-evidence:somatic-mutation-aging-scope-boundary` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` |
| `base-editing-evidence:variant-correction-offtarget-audit` | `base-editing-evidence` | `genomic_instability` | `gene_editing` | `literature_evidence_only` |
| `bioprinting-workbench:krogh-slab-vascular-diffusion-model` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `in_silico_model` |
| `bioprinting-workbench:vascular-diffusion-construct-literature` | `bioprinting-workbench` | `stem_cell_exhaustion` | `tissue_engineering` | `literature_evidence_only` |
| `open-perfusion-rig:benchtop-perfusion-mechanics-fixture` | `open-perfusion-rig` | `altered_intercellular_communication` | `organ_replacement_or_perfusion` | `synthetic_fixture` |
| `open-perfusion-rig:organoid-oxygen-perfusion-flow-support` | `open-perfusion-rig` | `mitochondrial_dysfunction` | `in_vitro_models` | `synthetic_fixture` |
| `organoid-oxygen-lab:michaelis-menten-oxygen-transport` | `organoid-oxygen-lab` | `mitochondrial_dysfunction` | `in_vitro_models` | `in_silico_model` |
| `organoid-oxygen-lab:organoid-boundary-and-size-oxygen-bounds` | `organoid-oxygen-lab` | `mitochondrial_dysfunction` | `in_vitro_models` | `in_silico_model` |
| `organoid-phenotyping:brightfield-morphology-trajectory-qc` | `organoid-phenotyping` | `cellular_senescence`, `stem_cell_exhaustion` | `in_vitro_models` | `in_silico_model` |
| `organoid-phenotyping:uncertainty-bounded-size-interval-and-cadence-qc` | `organoid-phenotyping` | `cellular_senescence`, `stem_cell_exhaustion` | `in_vitro_models` | `synthetic_fixture` |
| `regen-workbench:longevity-cellular-senescence-endothelial` | `regen-workbench` | `cellular_senescence` | `in_vitro_models` | `literature_evidence_only` |
| `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` | `regen-workbench` | `deregulated_nutrient_sensing` | `pharmacological` | `literature_evidence_only` |
| `regen-workbench:longevity-epigenetic-transient-reprogramming` | `regen-workbench` | `epigenetic_alterations` | `in_vitro_models` | `literature_evidence_only` |
| `regen-workbench:longevity-genomic-instability-editing-denominators` | `regen-workbench` | `genomic_instability` | `gene_editing` | `literature_evidence_only` |
| `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` |
| `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` | `regen-workbench` | `mitochondrial_dysfunction` | `pharmacological` | `literature_evidence_only` |
| `uniStemCourseSimulators:geroscience-hallmarks-curriculum` | `uniStemCourseSimulators` | 11 hallmarks (all except `dysbiosis`) | `education_training` | `literature_evidence_only` |

## 3. Prioritized Research & Portfolio Coverage Gaps

### Tier 1 — Completely Uncovered (`0` links, `0` tasks)

- **`dysbiosis`**: `covered=false`, `research_covered=false`, `0` repos, `0`
  links, `0` tasks, `0` h/wk. Neither any research repository nor the
  `uniStemCourseSimulators` Phase 2 geroscience curriculum currently covers
  microbiome / host-microbiota aging dynamics, ecological stability in
  closed-loop habitats, or dietary/microbial-metabolite evidence audits.
  *Future hobby/learning priority:* introduce a literature-evidence-only audit
  of closed-loop microbiome drift and host-microbiota confounding (plus an
  introductory module in `uniStemCourseSimulators`), keeping strict
  non-clinical, non-probiotic-prescription boundaries.

### Tier 2 — Education-Only / Research-Uncovered (`0` non-educational links)

These `4` hallmarks (together with Tier 1 `dysbiosis`, making up the exact `5`
`research_uncovered_hallmarks` in `allocation.json`) currently have **only** a
single `education_training` / `literature_evidence_only` link from
`uniStemCourseSimulators:geroscience-hallmarks-curriculum` (`14` h/wk crew
training across 7 sites, `0` automated hours, `0` non-educational repos):

- **`telomere_attrition`**: No computational assay-denominator audit,
  telomere-length measurement uncertainty review (TRF vs qPCR vs Flow-FISH), or
  replicative-senescence vs oncogenesis tradeoff boundary study exists in the
  wave.
- **`loss_of_proteostasis`**: No chaperone, ubiquitin-proteasome, unfolded
  protein response, or aggregate-clearance evidence audit or dimensionless
  turnover model exists in the wave.
- **`disabled_macroautophagy`**: No autophagic-flux assay validity audit
  (distinguishing LC3-II accumulation from true lysosomal flux) or
  mTOR-dependent vs mTOR-independent literature review exists in the wave.
- **`chronic_inflammation`**: No inflammaging / SASP-versus-acute-immunity
  source audit or biomarker confounding study exists in the wave (despite
  obvious overlap with `cellular_senescence` and closed-habitat stress).

### Tier 3 — Research-Covered but Narrow, Single-Repo, or Synthetic/In-Silico-Only

All `7` `research_covered` hallmarks remain strictly bounded to
`literature_evidence_only`, uncalibrated `in_silico_model`, and/or
`synthetic_fixture` artifacts — none has wet-lab biological calibration or
human clinical validation. Within those `7`, key structural weaknesses remain:

1. **Single non-educational repository (`literature_evidence_only` only):**
   - **`epigenetic_alterations`** (`1` non-educational repo: `regen-workbench`,
     `1` research link `regen-workbench:longevity-epigenetic-transient-reprogramming`,
     approach `in_vitro_models`, evidence `literature_evidence_only`): limited
     to a donor/duration-matched 4-collagen GSE165177 transient-reprogramming
     reanalysis paired with weak broad age-opposing signal in
     `BROAD_AGE_STATE_CHALLENGE.md`. Lacks chromatin-accessibility benchmarks,
     epigenetic-clock calibration/confounding audits, and safety/teratoma
     denominators.
   - **`deregulated_nutrient_sensing`** (`1` non-educational repo:
     `regen-workbench`, `1` research link
     `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin`,
     approach `pharmacological`, evidence `literature_evidence_only`): limited
     to a DL001 vs rapamycin mTORC1/mTORC2 selectivity workbook reanalysis.
     Lacks insulin/IGF-1, AMPK, sirtuin, and dietary-restriction endpoint
     audits.
2. **Dimensionless `in_silico_model` + `synthetic_fixture` only (`0`
   non-educational literature or biological-signal links):**
   - **`altered_intercellular_communication`** (`2` non-educational repos:
     `artificial-womb-models` [`2` `in_silico_model` dimensionless compartment
     boundary-exchange & observability links] and `open-perfusion-rig` [`1`
     `synthetic_fixture` non-sterile R2 unprinted syringe-pusher carriage
     fixture `benchtop-perfusion-mechanics-fixture`, `measured=false`,
     `sterile_fluid_path=false`]; approach `organ_replacement_or_perfusion`).
     Lacks any biological SASP, circulating-factor, neural/endocrine, or
     heterochronic-exchange primary-literature evidence audit inside the wave.
3. **Literature-audit-only (`0` `in_silico_model` or computational assay
   benchmarks):**
   - **`genomic_instability`** (`2` non-educational repos:
     `base-editing-evidence` [`2` `literature_evidence_only` links:
     `somatic-mutation-aging-scope-boundary`, `variant-correction-offtarget-audit`]
     and `regen-workbench` [`1` `literature_evidence_only` link:
     `longevity-genomic-instability-editing-denominators`]; approach
     `gene_editing`). Strong epistemic discipline — explicitly rejects
     extrapolating monogenic disease rescue to distributed ordinary-aging
     somatic mutation reversal — but lacks computational somatic-mosaicism or
     DNA-damage-response modeling.
4. **Multi-modality (`literature_evidence_only` + `in_silico_model` +
   `synthetic_fixture`) but narrow proxy scope:**
   - **`cellular_senescence`** (`2` non-educational repos: `regen-workbench`
     [`1` `literature_evidence_only` GSE160356 frozen-eval check with 3
     libraries/condition, passage confounded, CDKN1A not rising] and
     `organoid-phenotyping` [`1` `in_silico_model` brightfield 2D mask
     morphology + `1` `synthetic_fixture` uncertainty-bounded size-interval
     handoff & cadence QC]; approach `in_vitro_models`). Lacks molecular
     senescence-assay benchmarks (SA-β-gal / p16 / SASP) and senolytic
     pharmacology audits inside the wave.
   - **`stem_cell_exhaustion`** (`2` non-educational repos:
     `bioprinting-workbench` [`1` `in_silico_model` Krogh/slab vascular
     diffusion + `1` `literature_evidence_only` construct-scale literature,
     approach `tissue_engineering`] and `organoid-phenotyping` [`1`
     `in_silico_model` + `1` `synthetic_fixture` 2D brightfield morphology &
     size-interval QC, approach `in_vitro_models`]). Covers mass-transport and
     2D morphology proxies only; lacks stem-cell niche dynamics, clonal
     exhaustion, and tissue-reconstitution parity benchmarks inside the wave.
   - **`mitochondrial_dysfunction`** (`3` non-educational repos — broadest
     coverage in the wave: `regen-workbench` [`2` `literature_evidence_only`
     pharmacological audits: MOTS-c assay eligibility and SS-31 FDA
     parent-vs-metabolite exposure], `organoid-oxygen-lab` [`2`
     `in_silico_model` spherical Michaelis-Menten diffusion-reaction &
     Biot-number sensitivity bounds], and `open-perfusion-rig` [`1`
     `synthetic_fixture` syringe-pusher flow schedule]; approaches
     `in_vitro_models`, `pharmacological`). Still has zero measured cellular
     respiration datasets, zero qualified administered-parent MOTS-c PK
     datasets, and zero calibrated wet-lab perfusion hardware.

## 4. Humanoid Lab-Automation Synergy (Derived from `allocation.json["humanoid_skill_gaps"]`)

Across the `settlement-003` portfolio, `allocation.json["humanoid_skill_gaps"]`
evaluates every `(task, site)` unit with `safety_class <= S2_human_in_loop` and
`(crew_hours + unallocated_hours) > 0` against the active humanoid skill set
(`fine_manipulation_bench`, `machine_maintenance`, `manipulation_general`,
`material_transport`, plus `eva_microgravity_servicing` in orbit/space — all
currently **`R0` / simulation-only** with `max_safety_class: S2_human_in_loop`).

- **Portfolio-wide unique `<= S2_human_in_loop` crew + unallocated workload:**
  `330.1875` h/wk across `6` ranked missing skills.
- **Disjoint longevity-linked `<= S2_human_in_loop` bio-lab workload:**
  **`149.6875` h/wk** across **`8` bio-lab tasks** (`45.33%` of the portfolio
  `<= S2` skill-gap workload, and `65.03%` of the `230.1875` h/wk total crew
  time spent on longevity-linked tasks).
- **Non-automatable human research floor (`S3_crew_judgement_only`):**
  **`80.5` h/wk** across `5` longevity-linked tasks
  (`artificial-womb-models:parameter-boundary-assumption-audit` `6` h/wk,
  `base-editing-evidence:human-evidence-adjudication-signoff` `10.5` h/wk,
  `bioprinting-workbench:bioink-handling` `36` h/wk,
  `regen-workbench:evidence-desk-curation-governance` `14` h/wk,
  `uniStemCourseSimulators:geroscience-curriculum-evidence-training` `14` h/wk)
  are intentionally excluded from humanoid skill gaps because `S3` judgement,
  evidence adjudication, sterile bioink handling, and teaching remain strictly
  human-owned.

> **Multi-skill overlap warning:** Per `allocation.json`
> (`humanoid_skill_gaps.methodology_note`), multi-skill tasks list every
> missing prerequisite skill, so per-skill `crew_and_unallocated_hours_per_week`
> totals **overlap** and must not be summed as disjoint hours. Specifically,
> `organoid-oxygen-lab:perfusion-oxygen-boundary-setup` (`24` h/wk) requires
> **both** `instrument_operation` and `liquid_handling`, and
> `organoid-phenotyping:culture-media-exchange` (`21` h/wk) requires **both**
> `liquid_handling` and `sterile_technique`. Automating a multi-skill task
> requires acquiring **every** missing prerequisite skill and passing full
> safety/verification gates.

### Ranked Humanoid Skill Gaps & Longevity Bio-Lab Synergy

| Rank | Missing Humanoid Skill | Total Portfolio Gap (h/wk) | Sites | All Tasks | Longevity-Linked Tasks | Longevity Subset (h/wk) | Exact Longevity-Linked Bio-Lab Tasks (`safety_class`, h/wk, multi-skill coupling) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | `instrument_operation` | `152.1875` | 7 | 8 | **5** | `93.6875` | `bioprinting-workbench:printed-construct-imaging` (`S1`, `24`), `open-perfusion-rig:flow-rate-pressure-calibration` (`S2`, `12`), `organoid-oxygen-lab:perfusion-oxygen-boundary-setup` (`S2`, `24`, also needs `liquid_handling`), `organoid-phenotyping:brightfield-organoid-imaging-earth-subsurface` (`S1`, `9.625`), `organoid-phenotyping:brightfield-organoid-imaging-limited-envelope` (`S1`, `24.0625`) |
| 2 | `liquid_handling` | `81` | 6 | 3 | **2** | `45` | `organoid-oxygen-lab:perfusion-oxygen-boundary-setup` (`S2`, `24`, paired with `instrument_operation`), `organoid-phenotyping:culture-media-exchange` (`S2`, `21`, paired with `sterile_technique`) |
| 3 | `planting_harvesting` | `58` | 7 | 4 | 0 | `0` | — (agricultural tasks in `rural-florida-agriculture`; non-longevity) |
| 4 | `data_review_evidence` | `35` | 6 | 2 | **2** | `35` | `organoid-phenotyping:mask-qc-provenance-audit-earth-subsurface` (`S2`, `8.75`), `organoid-phenotyping:mask-qc-provenance-audit-limited-envelope` (`S2`, `26.25`) |
| 5 | `irrigation_maintenance` | `28` | 7 | 4 | 0 | `0` | — (agricultural tasks in `rural-florida-agriculture`; non-longevity) |
| 6 | `sterile_technique` | `21` | 6 | 1 | **1** | `21` | `organoid-phenotyping:culture-media-exchange` (`S2`, `21`, paired with `liquid_handling`) |

### Staged Research-Hours Liberation & Physical/Verification Constraints

1. **Single-skill `instrument_operation` first (`69.6875` h/wk disjoint):** Four
   longevity bio-lab tasks (`bioprinting-workbench:printed-construct-imaging`,
   `open-perfusion-rig:flow-rate-pressure-calibration`, and both
   `organoid-phenotyping:brightfield-organoid-imaging-*` tasks) require only
   `instrument_operation`, freeing up to `69.6875` h/wk across 6 crewed sites
   if future verified hardware progresses beyond `R0`.
2. **S2 supervised QC review (`data_review_evidence`, `35` h/wk disjoint):**
   Both `organoid-phenotyping:mask-qc-provenance-audit-*` tasks are
   `S2_human_in_loop` (so existing `S0_software_only` `software_agent`
   capabilities cannot take them). Any reduction here requires validated
   human-in-the-loop QC escalation rather than unreviewed automation.
3. **Coupled fluidic & aseptic bundles (`+24` h/wk and `+21` h/wk):** Adding
   `liquid_handling` alongside `instrument_operation` unlocks
   `organoid-oxygen-lab:perfusion-oxygen-boundary-setup` (`+24` h/wk); adding
   `sterile_technique` alongside `liquid_handling` unlocks
   `organoid-phenotyping:culture-media-exchange` (`+21` h/wk). Together with
   steps 1–2, this accounts for the entire `149.6875` h/wk disjoint longevity
   automation ceiling (`69.6875 + 35 + 24 + 21 = 149.6875`).
4. **Hard readiness and `settlement-002` capacity boundaries:**
   - **Today is `R0` / simulation-only:** Zero physical humanoid, sterile
     liquid-handling, or automated microscopy deployment is verified or
     authorized. Every step above is contingent on future physical safety,
     calibration, and contamination-control verification gates.
   - **`settlement-002` robot-hour surplus ceiling:** Even before adding any
     new bio-lab skills, `allocation.json["settlement_002_crosscheck"]` flags
     **`exceeds_settlement_002_surplus`** on `earth-subsurface` (`27.25` h/wk
     allocated humanoid vs `24.581718` h/wk `settlement-002` robot surplus) and
     `orbital-station` (`15.5` h/wk vs `13.219472` h/wk). Unlocking the
     `149.6875` h/wk bio-lab synergy therefore requires expanding verified
     robot-hour capacity and power/thermal envelopes — not skill acquisition
     alone.

## 5. Link-Only Pointers to Non-Wave Sibling Workspace Repositories

The five sibling workspace repositories below are **explicitly non-wave,
unvendored, and link-only**. They did **not** submit
`operations-contribution/1` files to `settlement-003`, are **not** included in
`allocation.json` or `longevity-coverage.csv`, have **not** been byte-pinned
or validated by this study, and carry **no** verification claim beyond what
their own repository READMEs document. They are listed purely as candidate
inputs for future learning waves after independent source-to-claim review:

| Sibling Repository (Non-Wave / Unvendored / Link-Only) | Documented Scope & Known Caveats (from Sibling README) | Potential Future-Wave Hallmarks & Gap Tier Addressed |
| --- | --- | --- |
| `geroscience-compound-atlas` | Computational compound-to-mechanism atlas, predictive model comparison on frozen chemical splits, and oral/tissue-targeting literature audits (rapamycin selectivity, SS-31 analogs, SLU-PP-915 comparators). Its own README notes that a 2026-10-07 citation audit set all displayed evidence grades to `E0` pending source-to-claim review; no personal supplement or efficacy ranking. | Tier 3 deepening on `deregulated_nutrient_sensing` and `mitochondrial_dysfunction`; potential future-wave Tier 2 scoping for `loss_of_proteostasis`, `disabled_macroautophagy`, and `chronic_inflammation` **only after** source-to-claim citation audit resolution. |
| `senolytic-likeness-screen` | ChEMBL + RDKit descriptor-space proximity triage aid (`1 / (1 + distance)` to literature senolytics). Explicitly documented as **not** an activity, ADMET, or efficacy predictor — chemical-similarity triage only. | Tier 3 diversification on `cellular_senescence` (adding chemical-descriptor triage context alongside `in_vitro_models`) and secondary SASP triage context for Tier 2 `chronic_inflammation`. |
| `senescence-module-score` | Seurat-style control-gene module score for the 125-gene SenMayo set (Saul et al., 2022). Its README explicitly documents both a source-label ranking failure on GSE268487 (inflammatory/SASP signal in nominally quiescent controls) and single-series fragility on GSE160356 (late-passage shift driven by ~10 genes); not a biological-age clock or senescence-assay substitute. | Tier 3 negative-control strengthening on `cellular_senescence` and Tier 2 confounding analysis on `chronic_inflammation` (inflammatory/SASP overlap in nominally quiescent controls). |
| `anagen` | Static research atlas comparing hair-follicle and tooth mini-organ programs, clinical trial phases, bald-scalp stem-cell/dropout biology, and a five-term regeneration parity checklist (`throughput × take × patterning × maturation × cycling`), with local metadata staleness/unverified checks (`UNVERIFIED` / `STALE`). Not medical or dental advice. | Tier 3 deepening on `stem_cell_exhaustion` (follicle/tooth niche reconstitution biology beyond mass-transport proxies), plus context for `altered_intercellular_communication` and Tier 2 `chronic_inflammation` (immune/JAK-inhibitor alopecia biology). |
| `regen-benchmark-kit` | Group-aware ML evaluation harness (`donor_id`/`batch_id`/`plate` holdouts, byte-hashed CSV ingestion, leakage detector, NIST iPSC nuclear-area exploratory benchmark emitting `regenbench-metrics/1`). Does not normalize raw RNA counts or establish biological senescence, pluripotency, or rejuvenation. | Cross-cutting methodological rigor for future waves across `cellular_senescence`, `stem_cell_exhaustion`, `epigenetic_alterations`, and any future Tier 1 (`dysbiosis`) or Tier 2 (`loss_of_proteostasis`, `disabled_macroautophagy`, `chronic_inflammation`, `telomere_attrition`) tabular/imaging benchmarks. |

## 6. Next-Wave Prioritization Summary

1. **Close Tier 1 (`dysbiosis`)** with a literature-evidence-only habitat
   microbiome confounding & measurement-denominator study plus a formative
   module in `uniStemCourseSimulators`.
2. **Close Tier 2 (`telomere_attrition`, `loss_of_proteostasis`,
   `disabled_macroautophagy`, `chronic_inflammation`)** with dedicated
   `literature_evidence_only` negative-control and assay-validity audits before
   introducing any interventional modeling.
3. **Deepen Tier 3 single-repo and dimensionless hallmarks**
   (`epigenetic_alterations`, `deregulated_nutrient_sensing`,
   `altered_intercellular_communication`) and evaluate whether audited slices
   of the five link-only sibling repos merit formal inclusion in a future wave.
4. **Track humanoid bio-lab readiness honestly:** prioritize verification
   protocols for `instrument_operation` (`69.6875` h/wk single-skill longevity
   subset; `152.1875` h/wk portfolio-wide) while keeping all hardware at `R0`
   until physical, aseptic, and site robot-hour surplus gates are explicitly
   resolved by human authority.

Exact commit hashes, byte counts, SHA-256 digests, and non-modification of
`tools/data/research-progress.json` (`29/29` verified cards) are recorded in
[PROVENANCE.md](PROVENANCE.md); a concise executive summary is in
[SUMMARY.md](SUMMARY.md).
