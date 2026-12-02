# Settlement-006 Unified Owner S3 Adjudication Packet (34 Pending Empirical Links)

> **AI-assisted personal hobby and learning adjudication packet (agent-compiled 2026-12-02; human owner review required).**
> **Fail-closed anti-rubber-stamp status:** `authorizing: false` | `human_adjudication_required: true` |
> `agent_self_sign_forbidden: true` | `agent_self_signs_detected: 0` | `links_pending_owner_review: 34` |
> `links_reviewed: 0` | `e4_links_count: 0` | `confirmatory_claim_allowed: false` |
> `scientific_review: not_established_by_this_tool`.
>
> All 34 empirical links below retain `proposed_owner_decision: null`, `reviewer_identity: null`,
> `review_date_utc: null`, and `full_text_checked: false`. No agent may self-sign or pre-approve any
> link. `BG-001..015` remain **UNRESOLVED**, `sustainability` remains **`not_assessed`**,
> `physical_flight_ready` remains **`false`**, and `habitability_assessed` remains **`false`**.
> No clinical, therapeutic, anti-aging, wet-lab protocol, flight, or habitation readiness is claimed.

## 1. Portfolio Scope, Hub Parity & Verification Summary

- **Scenario:** `settlement-006` (SHA-256 `ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8`)
- **Hub Phase-3 snapshot:** `habitat-resource-sandbox` commit `27b8ed8c` (`hub/allocation.json`, `1,592,555` B, SHA-256 `c0ba3a89a0501267e5c3a54ebf138d2a6adfd78c59292f9a857c6e4ace77c7c9`)
- **Unique longevity links in Hub:** **`39` total** = **`34` pending empirical links** (100% 1-to-1 matched across 5 vendored worksheets) + **`5` cleanly separated synthetic/curriculum N/A links** + **`0` reviewed**
- **12-Hallmark posture:** `12/12` research-covered, `7/12` non-thin, `5/12` honestly thin (`telomere_attrition, epigenetic_alterations, loss_of_proteostasis, disabled_macroautophagy, dysbiosis`), `0/12` `E0`-only, `0/12` single-repo, **`0/12` `E4_human_or_lifespan`**
- **Evidence-tier distribution across 34 pending links:** `E3_in_vivo_model`: `15`, `E2_target_engagement`: `2`, `E1_in_vitro_or_correlative`: `17`, `E4_human_or_lifespan`: `0`
- **Receipt pins audited:** `154` receipt-pin entries across 5 worksheets (`100%` 64-hex SHA-256 & safe repo-relative format valid; `27/27` local `regen-workbench` pins byte-verified on disk)

### Vendored Phase-2 Worksheets (5 Repositories -> 34 Pending Empirical Links)

| Repository | Zone | Pending Links | `E3` / `E2` / `E1` / `E4` | Receipt Pins | Worksheet Bytes | Worksheet SHA-256 | Hub Contrib Match |
| --- | --- | ---: | --- | ---: | ---: | --- | --- |
| `geroscience-compound-atlas` | `medical-research` | 11 | `10 / 0 / 1 / 0` | 59 (7 unique) | 93,098 | `b108d2d8f0e3f2cb…` | `true` |
| `regen-workbench` | `medical-research` | 13 | `3 / 1 / 9 / 0` | 27 (21 unique) | 42,326 | `2caa9b5173a16a0d…` | `true` |
| `bioprinting-workbench` | `bio-lab` | 6 | `0 / 0 / 6 / 0` | 20 (12 unique) | 31,132 | `03f3e00ed9461f7c…` | `true` |
| `base-editing-evidence` | `gene-editing-evidence` | 2 | `1 / 0 / 1 / 0` | 38 (26 unique) | 26,538 | `af3cb36c4112879b…` | `true` |
| `anagen` | `medical-research` | 2 | `1 / 1 / 0 / 0` | 10 (8 unique) | 14,631 | `fe13e87d5aab6bf2…` | `true` |

## 2. Actionable Owner Triage Queue (Ranked 1–34)

Links are ordered to maximize owner review leverage per reading session:

1. **`P1_urgent_needs_reading_deadline_or_epigenetic_lock` (Ranks 1–8):** The 4 `geroscience-compound-atlas` `needs_reading` verdicts holding back `curated_evidence.csv` (rows 57 Epitalon, 46 Berberine + mTOR calibration failure, 37 NMN `PMC4076149`, 49 Curcumin), the 30-day `anagen` VDPHL01 staleness deadline (`2027-01-01`), and all 3 `epigenetic_alterations` `E1`-lock links (**epigenetic clocks ≠ functional rejuvenation**).
2. **`P2_thin_hallmark_depth_and_denominator_triage` (Ranks 9–15):** Remaining links across the other 4 honestly thin hallmarks (`telomere_attrition`, `loss_of_proteostasis`, `disabled_macroautophagy`, `dysbiosis`).
3. **`P3_high_depth_e3_e2_claim_limit_verification` (Ranks 16–24):** Non-thin `E3_in_vivo_model` and `E2_target_engagement` empirical links requiring human verification of denominator boundaries and zero-`E4` caps.
4. **`P4_e1_controls_and_scope_boundary_checks` (Ranks 25–34):** Non-thin `E1_in_vitro_or_correlative` negative-control guards (including Study A SenMayo/Fridman inflammatory guard and newly separated `bioprinting-workbench:nad-precursor-translation-limits`).

| Rank | Band | Link ID | Repo | Hallmarks | Tier | Thin? | Pins | Primary Triage Driver |
| ---: | --- | --- | --- | --- | --- | --- | ---: | --- |
| 1 | `P1` | `geroscience-compound-atlas:telomere-attrition-literature` | `geroscience-compound-atlas` | `telomere_attrition` | `E3_in_vivo_model` | yes | 5 | Resolves withheld curated_evidence.csv needs_reading verdict: row 57 Epitalon (does_not_substantiate) |
| 2 | `P1` | `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` | `geroscience-compound-atlas` | `deregulated_nutrient_sensing` | `E3_in_vivo_model` | no | 7 | Resolves withheld curated_evidence.csv needs_reading verdict: row 46 Berberine (does_not_substantiate) |
| 3 | `P1` | `geroscience-compound-atlas:mitochondrial-dysfunction-literature` | `geroscience-compound-atlas` | `mitochondrial_dysfunction` | `E3_in_vivo_model` | no | 5 | Resolves withheld curated_evidence.csv needs_reading verdict: row 37 Nicotinamide mononucleotide (partially_substantiated_biochemical_only) |
| 4 | `P1` | `geroscience-compound-atlas:chronic-inflammation-literature` | `geroscience-compound-atlas` | `chronic_inflammation` | `E3_in_vivo_model` | no | 5 | Resolves withheld curated_evidence.csv needs_reading verdict: row 49 Curcumin (does_not_substantiate) |
| 5 | `P1` | `anagen:follicular-niche-signaling-intercellular-communication` | `anagen` | `altered_intercellular_communication` | `E2_target_engagement` | no | 5 | Time-bound 30-day VDPHL01 staleness boundary (2027-01-01; live CT.gov v2 NCT06724614/NCT06972264) |
| 6 | `P1` | `regen-workbench:longevity-epigenetic-transient-reprogramming` | `regen-workbench` | `epigenetic_alterations` | `E1_in_vitro_or_correlative` | yes | 3 | Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation) |
| 7 | `P1` | `geroscience-compound-atlas:epigenetic-alterations-literature` | `geroscience-compound-atlas` | `epigenetic_alterations` | `E1_in_vitro_or_correlative` | yes | 5 | Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation) |
| 8 | `P1` | `bioprinting-workbench:methylation-clock-and-reprogramming-limits` | `bioprinting-workbench` | `epigenetic_alterations` | `E1_in_vitro_or_correlative` | yes | 4 | Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation) |
| 9 | `P2` | `geroscience-compound-atlas:loss-of-proteostasis-literature` | `geroscience-compound-atlas` | `loss_of_proteostasis` | `E3_in_vivo_model` | yes | 5 | Covers honestly thin hallmark (loss_of_proteostasis) |
| 10 | `P2` | `geroscience-compound-atlas:disabled-macroautophagy-literature` | `geroscience-compound-atlas` | `disabled_macroautophagy` | `E3_in_vivo_model` | yes | 7 | Covers honestly thin hallmark (disabled_macroautophagy) |
| 11 | `P2` | `geroscience-compound-atlas:dysbiosis-literature` | `geroscience-compound-atlas` | `dysbiosis` | `E3_in_vivo_model` | yes | 5 | Covers honestly thin hallmark (dysbiosis) |
| 12 | `P2` | `regen-workbench:longevity-telomere-assay-denominator-audit` | `regen-workbench` | `telomere_attrition` | `E1_in_vitro_or_correlative` | yes | 2 | Covers honestly thin hallmark (telomere_attrition) |
| 13 | `P2` | `regen-workbench:longevity-proteostasis-turnover-denominator-audit` | `regen-workbench` | `loss_of_proteostasis` | `E1_in_vitro_or_correlative` | yes | 2 | Covers honestly thin hallmark (loss_of_proteostasis) |
| 14 | `P2` | `regen-workbench:longevity-macroautophagy-flux-denominator-audit` | `regen-workbench` | `disabled_macroautophagy` | `E1_in_vitro_or_correlative` | yes | 2 | Covers honestly thin hallmark (disabled_macroautophagy) |
| 15 | `P2` | `regen-workbench:longevity-dysbiosis-confounding-denominator-audit` | `regen-workbench` | `dysbiosis` | `E1_in_vitro_or_correlative` | yes | 2 | Covers honestly thin hallmark (dysbiosis) |
| 16 | `P3` | `geroscience-compound-atlas:altered-intercellular-communication-literature` | `geroscience-compound-atlas` | `altered_intercellular_communication` | `E3_in_vivo_model` | no | 5 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 17 | `P3` | `geroscience-compound-atlas:cellular-senescence-literature` | `geroscience-compound-atlas` | `cellular_senescence` | `E3_in_vivo_model` | no | 5 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 18 | `P3` | `geroscience-compound-atlas:stem-cell-exhaustion-literature` | `geroscience-compound-atlas` | `stem_cell_exhaustion` | `E3_in_vivo_model` | no | 5 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 19 | `P3` | `anagen:mini-organ-regeneration-stem-cell-exhaustion` | `anagen` | `stem_cell_exhaustion` | `E3_in_vivo_model` | no | 5 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 20 | `P3` | `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` | `regen-workbench` | `deregulated_nutrient_sensing` | `E3_in_vivo_model` | no | 2 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 21 | `P3` | `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` | `regen-workbench` | `mitochondrial_dysfunction` | `E3_in_vivo_model` | no | 2 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 22 | `P3` | `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` | `regen-workbench` | `mitochondrial_dysfunction` | `E3_in_vivo_model` | no | 2 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 23 | `P3` | `base-editing-evidence:variant-correction-offtarget-audit` | `base-editing-evidence` | `genomic_instability` | `E3_in_vivo_model` | no | 25 | High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling |
| 24 | `P3` | `regen-workbench:longevity-genomic-instability-editing-denominators` | `regen-workbench` | `genomic_instability` | `E2_target_engagement` | no | 2 | High empirical depth tier (E2_target_engagement) requiring human verification of claim limits and 0-E4 ceiling |
| 25 | `P4` | `regen-workbench:longevity-senescence-inflammatory-negative-control` | `regen-workbench` | `cellular_senescence`, `chronic_inflammation` | `E1_in_vitro_or_correlative` | no | 2 | Standing inflammatory negative-control guard (7/9 SenMayo vs 0/9 Fridman on GSE164241) |
| 26 | `P4` | `bioprinting-workbench:nad-precursor-translation-limits` | `bioprinting-workbench` | `mitochondrial_dysfunction` | `E1_in_vitro_or_correlative` | no | 2 | Newly separated empirical settlement-006 link (+1 unique link vs settlement-005) |
| 27 | `P4` | `regen-workbench:longevity-cellular-senescence-endothelial` | `regen-workbench` | `cellular_senescence` | `E1_in_vitro_or_correlative` | no | 2 | Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench |
| 28 | `P4` | `regen-workbench:longevity-chronic-inflammation-gingival-panel` | `regen-workbench` | `chronic_inflammation` | `E1_in_vitro_or_correlative` | no | 2 | Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench |
| 29 | `P4` | `regen-workbench:longevity-intercellular-vascularized-spheroid` | `regen-workbench` | `altered_intercellular_communication` | `E1_in_vitro_or_correlative` | no | 2 | Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench |
| 30 | `P4` | `base-editing-evidence:somatic-mutation-aging-scope-boundary` | `base-editing-evidence` | `genomic_instability` | `E1_in_vitro_or_correlative` | no | 13 | Pending E1_in_vitro_or_correlative methodological/literature audit link in base-editing-evidence |
| 31 | `P4` | `bioprinting-workbench:mtor-rapamycin-mouse-boundary` | `bioprinting-workbench` | `deregulated_nutrient_sensing` | `E1_in_vitro_or_correlative` | no | 2 | Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench |
| 32 | `P4` | `bioprinting-workbench:culture-senescence-and-senolytic-limits` | `bioprinting-workbench` | `cellular_senescence` | `E1_in_vitro_or_correlative` | no | 4 | Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench |
| 33 | `P4` | `bioprinting-workbench:hpsc-genomic-instability-selection-audit` | `bioprinting-workbench` | `genomic_instability` | `E1_in_vitro_or_correlative` | no | 5 | Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench |
| 34 | `P4` | `bioprinting-workbench:vascular-diffusion-construct-literature` | `bioprinting-workbench` | `stem_cell_exhaustion` | `E1_in_vitro_or_correlative` | no | 3 | Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench |

## 3. Grouping by 12 Aging Hallmarks (López-Otín et al., 2023)

| Hallmark | Thin? | Highest Depth | Pending (N/A) | Pending Link IDs (Triage Ranks) |
| --- | --- | --- | ---: | --- |
| `genomic_instability` | `false` | `E3_in_vivo_model` | 4 (1) | `base-editing-evidence:somatic-mutation-aging-scope-boundary` (#30), `base-editing-evidence:variant-correction-offtarget-audit` (#23), `bioprinting-workbench:hpsc-genomic-instability-selection-audit` (#33), `regen-workbench:longevity-genomic-instability-editing-denominators` (#24) |
| `telomere_attrition` | `true` | `E3_in_vivo_model` | 2 (1) | `geroscience-compound-atlas:telomere-attrition-literature` (#1), `regen-workbench:longevity-telomere-assay-denominator-audit` (#12) |
| `epigenetic_alterations` | `true` | `E1_in_vitro_or_correlative` | 3 (1) | `bioprinting-workbench:methylation-clock-and-reprogramming-limits` (#8), `geroscience-compound-atlas:epigenetic-alterations-literature` (#7), `regen-workbench:longevity-epigenetic-transient-reprogramming` (#6) |
| `loss_of_proteostasis` | `true` | `E3_in_vivo_model` | 2 (1) | `geroscience-compound-atlas:loss-of-proteostasis-literature` (#9), `regen-workbench:longevity-proteostasis-turnover-denominator-audit` (#13) |
| `disabled_macroautophagy` | `true` | `E3_in_vivo_model` | 2 (1) | `geroscience-compound-atlas:disabled-macroautophagy-literature` (#10), `regen-workbench:longevity-macroautophagy-flux-denominator-audit` (#14) |
| `deregulated_nutrient_sensing` | `false` | `E3_in_vivo_model` | 3 (1) | `bioprinting-workbench:mtor-rapamycin-mouse-boundary` (#31), `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` (#2), `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` (#20) |
| `mitochondrial_dysfunction` | `false` | `E3_in_vivo_model` | 4 (2) | `bioprinting-workbench:nad-precursor-translation-limits` (#26), `geroscience-compound-atlas:mitochondrial-dysfunction-literature` (#3), `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` (#22), `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` (#21) |
| `cellular_senescence` | `false` | `E3_in_vivo_model` | 4 (1) | `bioprinting-workbench:culture-senescence-and-senolytic-limits` (#32), `geroscience-compound-atlas:cellular-senescence-literature` (#17), `regen-workbench:longevity-cellular-senescence-endothelial` (#27), `regen-workbench:longevity-senescence-inflammatory-negative-control` (#25) |
| `stem_cell_exhaustion` | `false` | `E3_in_vivo_model` | 3 (2) | `anagen:mini-organ-regeneration-stem-cell-exhaustion` (#19), `bioprinting-workbench:vascular-diffusion-construct-literature` (#34), `geroscience-compound-atlas:stem-cell-exhaustion-literature` (#18) |
| `altered_intercellular_communication` | `false` | `E3_in_vivo_model` | 3 (3) | `anagen:follicular-niche-signaling-intercellular-communication` (#5), `geroscience-compound-atlas:altered-intercellular-communication-literature` (#16), `regen-workbench:longevity-intercellular-vascularized-spheroid` (#29) |
| `chronic_inflammation` | `false` | `E3_in_vivo_model` | 3 (1) | `geroscience-compound-atlas:chronic-inflammation-literature` (#4), `regen-workbench:longevity-chronic-inflammation-gingival-panel` (#28), `regen-workbench:longevity-senescence-inflammatory-negative-control` (#25) |
| `dysbiosis` | `true` | `E3_in_vivo_model` | 2 (1) | `geroscience-compound-atlas:dysbiosis-literature` (#11), `regen-workbench:longevity-dysbiosis-confounding-denominator-audit` (#15) |

## 4. Grouping by Repository

### `geroscience-compound-atlas` (`11` pending links)

- **Triage #1** (repo rank `3`): `geroscience-compound-atlas:telomere-attrition-literature` — `E3_in_vivo_model` [`telomere_attrition`] (`5` receipt pins)
- **Triage #2** (repo rank `1`): `geroscience-compound-atlas:deregulated-nutrient-sensing-literature` — `E3_in_vivo_model` [`deregulated_nutrient_sensing`] (`7` receipt pins)
- **Triage #3** (repo rank `6`): `geroscience-compound-atlas:mitochondrial-dysfunction-literature` — `E3_in_vivo_model` [`mitochondrial_dysfunction`] (`5` receipt pins)
- **Triage #4** (repo rank `7`): `geroscience-compound-atlas:chronic-inflammation-literature` — `E3_in_vivo_model` [`chronic_inflammation`] (`5` receipt pins)
- **Triage #7** (repo rank `2`): `geroscience-compound-atlas:epigenetic-alterations-literature` — `E1_in_vitro_or_correlative` [`epigenetic_alterations`] (`5` receipt pins)
- **Triage #9** (repo rank `4`): `geroscience-compound-atlas:loss-of-proteostasis-literature` — `E3_in_vivo_model` [`loss_of_proteostasis`] (`5` receipt pins)
- **Triage #10** (repo rank `9`): `geroscience-compound-atlas:disabled-macroautophagy-literature` — `E3_in_vivo_model` [`disabled_macroautophagy`] (`7` receipt pins)
- **Triage #11** (repo rank `11`): `geroscience-compound-atlas:dysbiosis-literature` — `E3_in_vivo_model` [`dysbiosis`] (`5` receipt pins)
- **Triage #16** (repo rank `5`): `geroscience-compound-atlas:altered-intercellular-communication-literature` — `E3_in_vivo_model` [`altered_intercellular_communication`] (`5` receipt pins)
- **Triage #17** (repo rank `8`): `geroscience-compound-atlas:cellular-senescence-literature` — `E3_in_vivo_model` [`cellular_senescence`] (`5` receipt pins)
- **Triage #18** (repo rank `10`): `geroscience-compound-atlas:stem-cell-exhaustion-literature` — `E3_in_vivo_model` [`stem_cell_exhaustion`] (`5` receipt pins)

### `regen-workbench` (`13` pending links)

- **Triage #6** (repo rank `5`): `regen-workbench:longevity-epigenetic-transient-reprogramming` — `E1_in_vitro_or_correlative` [`epigenetic_alterations`] (`3` receipt pins)
- **Triage #12** (repo rank `10`): `regen-workbench:longevity-telomere-assay-denominator-audit` — `E1_in_vitro_or_correlative` [`telomere_attrition`] (`2` receipt pins)
- **Triage #13** (repo rank `11`): `regen-workbench:longevity-proteostasis-turnover-denominator-audit` — `E1_in_vitro_or_correlative` [`loss_of_proteostasis`] (`2` receipt pins)
- **Triage #14** (repo rank `12`): `regen-workbench:longevity-macroautophagy-flux-denominator-audit` — `E1_in_vitro_or_correlative` [`disabled_macroautophagy`] (`2` receipt pins)
- **Triage #15** (repo rank `13`): `regen-workbench:longevity-dysbiosis-confounding-denominator-audit` — `E1_in_vitro_or_correlative` [`dysbiosis`] (`2` receipt pins)
- **Triage #20** (repo rank `1`): `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin` — `E3_in_vivo_model` [`deregulated_nutrient_sensing`] (`2` receipt pins)
- **Triage #21** (repo rank `2`): `regen-workbench:longevity-mitochondrial-ss31-exposure-audit` — `E3_in_vivo_model` [`mitochondrial_dysfunction`] (`2` receipt pins)
- **Triage #22** (repo rank `3`): `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility` — `E3_in_vivo_model` [`mitochondrial_dysfunction`] (`2` receipt pins)
- **Triage #24** (repo rank `4`): `regen-workbench:longevity-genomic-instability-editing-denominators` — `E2_target_engagement` [`genomic_instability`] (`2` receipt pins)
- **Triage #25** (repo rank `6`): `regen-workbench:longevity-senescence-inflammatory-negative-control` — `E1_in_vitro_or_correlative` [`cellular_senescence`, `chronic_inflammation`] (`2` receipt pins)
- **Triage #27** (repo rank `7`): `regen-workbench:longevity-cellular-senescence-endothelial` — `E1_in_vitro_or_correlative` [`cellular_senescence`] (`2` receipt pins)
- **Triage #28** (repo rank `8`): `regen-workbench:longevity-chronic-inflammation-gingival-panel` — `E1_in_vitro_or_correlative` [`chronic_inflammation`] (`2` receipt pins)
- **Triage #29** (repo rank `9`): `regen-workbench:longevity-intercellular-vascularized-spheroid` — `E1_in_vitro_or_correlative` [`altered_intercellular_communication`] (`2` receipt pins)

### `bioprinting-workbench` (`6` pending links)

- **Triage #8** (repo rank `4`): `bioprinting-workbench:methylation-clock-and-reprogramming-limits` — `E1_in_vitro_or_correlative` [`epigenetic_alterations`] (`4` receipt pins)
- **Triage #26** (repo rank `2`): `bioprinting-workbench:nad-precursor-translation-limits` — `E1_in_vitro_or_correlative` [`mitochondrial_dysfunction`] (`2` receipt pins)
- **Triage #31** (repo rank `1`): `bioprinting-workbench:mtor-rapamycin-mouse-boundary` — `E1_in_vitro_or_correlative` [`deregulated_nutrient_sensing`] (`2` receipt pins)
- **Triage #32** (repo rank `3`): `bioprinting-workbench:culture-senescence-and-senolytic-limits` — `E1_in_vitro_or_correlative` [`cellular_senescence`] (`4` receipt pins)
- **Triage #33** (repo rank `5`): `bioprinting-workbench:hpsc-genomic-instability-selection-audit` — `E1_in_vitro_or_correlative` [`genomic_instability`] (`5` receipt pins)
- **Triage #34** (repo rank `6`): `bioprinting-workbench:vascular-diffusion-construct-literature` — `E1_in_vitro_or_correlative` [`stem_cell_exhaustion`] (`3` receipt pins)

### `base-editing-evidence` (`2` pending links)

- **Triage #23** (repo rank `1`): `base-editing-evidence:variant-correction-offtarget-audit` — `E3_in_vivo_model` [`genomic_instability`] (`25` receipt pins)
- **Triage #30** (repo rank `2`): `base-editing-evidence:somatic-mutation-aging-scope-boundary` — `E1_in_vitro_or_correlative` [`genomic_instability`] (`13` receipt pins)

### `anagen` (`2` pending links)

- **Triage #5** (repo rank `2`): `anagen:follicular-niche-signaling-intercellular-communication` — `E2_target_engagement` [`altered_intercellular_communication`] (`5` receipt pins)
- **Triage #19** (repo rank `1`): `anagen:mini-organ-regeneration-stem-cell-exhaustion` — `E3_in_vivo_model` [`stem_cell_exhaustion`] (`5` receipt pins)

## 5. Individual Owner S3 Adjudication Worksheets (Ranks 1–34)

Each record below preserves blank human-authority slots (`proposed_owner_decision: null`,
`reviewer_identity: null`, `review_date_utc: null`, `full_text_checked: false`) for personal
owner adjudication after reading the pinned primary sources.

### #1. `geroscience-compound-atlas:telomere-attrition-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `3`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `telomere_attrition` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Resolves withheld curated_evidence.csv needs_reading verdict: row 57 Epitalon (does_not_substantiate); Covers honestly thin hallmark (telomere_attrition); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **`needs_reading` Verdicts:** row 57 `Epitalon` (`PMID:14501183`, verdict=`does_not_substantiate`)
- **Primary Open Question:** After reading the primary full texts (PMID:11387197, PMID:12034875, PMID:12937682, PMID:14501183, PMID:22585399, PMID:25409313, PMID:29335378), should telomere_attrition be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 6 dossier paper(s) for telomere_attrition shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #2. `geroscience-compound-atlas:deregulated-nutrient-sensing-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `1`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `deregulated_nutrient_sensing` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Resolves withheld curated_evidence.csv needs_reading verdict: row 46 Berberine (does_not_substantiate); Cross-pinned to mTOR external holdout calibration failure (2026-10-04 negative BSS); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **`needs_reading` Verdicts:** row 46 `Berberine` (`PMID:15545992`, verdict=`does_not_substantiate`, replacement=`16873688`)
- **Primary Open Question:** After reading the primary full texts (PMID:15545992, PMID:16873688, PMID:25526088, PMID:26119340, PMID:28068222), should deregulated_nutrient_sensing be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 4 dossier paper(s) for deregulated_nutrient_sensing shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json`, `docs/mtor-calibration-audit-2026-12-02/calibration_audit.json` — **`7` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #3. `geroscience-compound-atlas:mitochondrial-dysfunction-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `6`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `mitochondrial_dysfunction` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Resolves withheld curated_evidence.csv needs_reading verdict: row 37 Nicotinamide mononucleotide (partially_substantiated_biochemical_only); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **`needs_reading` Verdicts:** row 37 `Nicotinamide mononucleotide` (`PMID:24360282`, verdict=`partially_substantiated_biochemical_only`)
- **Primary Open Question:** After reading the primary full texts (PMID:18285556, PMID:24360282, PMID:32694802), should mitochondrial_dysfunction be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 3 dossier paper(s) for mitochondrial_dysfunction shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #4. `geroscience-compound-atlas:chronic-inflammation-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `7`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `chronic_inflammation` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Resolves withheld curated_evidence.csv needs_reading verdict: row 49 Curcumin (does_not_substantiate); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **`needs_reading` Verdicts:** row 49 `Curcumin` (`PMID:19149749`, verdict=`does_not_substantiate`, replacement=`10477620`)
- **Primary Open Question:** After reading the primary full texts (PMID:10477620, PMID:19149749, PMID:23521863, PMID:26809497, PMID:29988130, PMID:32402267), should chronic_inflammation be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 5 dossier paper(s) for chronic_inflammation shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #5. `anagen:follicular-niche-signaling-intercellular-communication`

- **Repo / Repo Rank:** `anagen` (rank `2`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `altered_intercellular_communication` | **Current Tier:** `E2_target_engagement` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Time-bound 30-day VDPHL01 staleness boundary (2027-01-01; live CT.gov v2 NCT06724614/NCT06972264); High empirical depth tier (E2_target_engagement) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Before 2027-01-01 (30 days from 2026-12-02), inspect sponsor releases and any newly posted ClinicalTrials.gov results for NCT06724614 and NCT06972264 to adjudicate whether docs/data/vdphl01.json should be refreshed in a dedicated human-approved update.
- **Falsification Criterion #1:** Human review of the three sponsor documents linked in docs/data/vdphl01.json or posted peer-reviewed Study 302/304 data contradicts the recorded co-primary hair-count (+30.3/+33.0 vs +7.3 hairs/cm2), co-primary AAIRS (48.4%/62.9% vs 13.4%), or secondary endpoint separation.
- **Claim Limit #1:** docs/data/vdphl01.json records sponsor-reported six-month topline figures in men with zero linked peer-reviewed publication and zero ClinicalTrials.gov posted results as of 2026-12-02.
- **Adjudication Options:** `approve_with_claim_limits_keep_E2_schedule_pre_2027_01_01_refresh`, `downgrade_to_E1_until_peer_reviewed_report`, `defer_until_study_304_results_posted`
- **Source Refs & Receipt Pins:** `docs/data/vdphl01.json`, `examples/settlement-006/registry-check-2026-12-02.json`, `examples/settlement-005/catalog-freshness-audit.json`, `scripts/audit-catalog-freshness.mjs`, `scripts/source-staleness.mjs` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #6. `regen-workbench:longevity-epigenetic-transient-reprogramming`

- **Repo / Repo Rank:** `regen-workbench` (rank `5`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `epigenetic_alterations` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation)
- **Primary Open Question:** Confirm permanent E1_in_vitro_or_correlative lock until ATAC-seq, lineage-identity, full-necropsy teratoma/dysplasia, and post-withdrawal durability pillars are independently verified.
- **Falsification Criterion #1:** Falsified as broad epigenetic rejuvenation because day-13 GSE165177 broad age-opposing score is near-null (+0.096 log2-RPM, 51.4%) while pluripotency transcripts rise (+1.76 log2-RPM) across only n=2 donor lines.
- **Claim Limit #1:** Strictly locked at E1_in_vitro_or_correlative (thin_evidence_flag=true): epigenetic clocks != functional rejuvenation.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md`, `studies/aging-state-2026-10-11/BROAD_AGE_STATE_CHALLENGE.md`, `studies/epigenetic-chromatin-safety-denominators-2026-12-02/REPORT.md`, `studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit.json` — **`3` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #7. `geroscience-compound-atlas:epigenetic-alterations-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `2`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `epigenetic_alterations` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation)
- **Primary Open Question:** After reading the primary full texts (PMID:24025773, PMID:31496122, PMID:31767039, PMID:37034474, PMID:38243142), should epigenetic_alterations be confirmed at E1_in_vitro_or_correlative with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 5 dossier paper(s) for epigenetic_alterations shows that primary endpoints, controls, or negative findings fail to support E1_in_vitro_or_correlative.
- **Claim Limit #1:** Current evidence tier is strictly capped at E1_in_vitro_or_correlative with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E1_in_vitro_or_correlative_hard_cap_with_claim_limits`, `downgrade_to_E0_hypothesis_or_slogan`, `keep_pending_for_full_text_check`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #8. `bioprinting-workbench:methylation-clock-and-reprogramming-limits`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `4`) | **Triage Band:** `P1_urgent_needs_reading_deadline_or_epigenetic_lock`
- **Hallmarks:** `epigenetic_alterations` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Thin hallmark epigenetic_alterations strictly locked at E1 (epigenetic clocks != functional rejuvenation)
- **Primary Open Question:** Verify whether the species-separated bundle of human correlational clock + mouse cyclic OSKM stays capped at E1_in_vitro_or_correlative pending full-text review.
- **Falsification Criterion #1:** Full-text inspection of Horvath (2013) or Ocampo et al. (2016) shows any quote, species boundary, or caveat (e.g. premature-aging mouse model vs wild-type recovery, teratoma/identity-loss risk) was understated.
- **Claim Limit #1:** Horvath (2013) and Ocampo et al. (2016) were read from abstracts only; human full-text verification is pending.
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `request_split_clock_vs_reprogramming`, `request_full_text_recheck`, `demote_or_remove`
- **Source Refs & Receipt Pins:** `src/aging-evidence.js`, `src/cell-evidence.js`, `src/geroscience-evidence.js`, `docs/aging-evidence-audit.json`, `docs/cell-evidence-audit.json` (+1 more in `PACKET.json`) — **`4` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #9. `geroscience-compound-atlas:loss-of-proteostasis-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `4`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `loss_of_proteostasis` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (loss_of_proteostasis); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:15146184, PMID:20376313, PMID:31474573, PMID:33317695), should loss_of_proteostasis be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 4 dossier paper(s) for loss_of_proteostasis shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #10. `geroscience-compound-atlas:disabled-macroautophagy-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `9`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `disabled_macroautophagy` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (disabled_macroautophagy); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:15146184, PMID:21258367, PMID:21980451, PMID:32402267, PMID:33634751), should disabled_macroautophagy be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 5 dossier paper(s) for disabled_macroautophagy shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json`, `docs/mtor-calibration-audit-2026-12-02/calibration_audit.json` — **`7` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #11. `geroscience-compound-atlas:dysbiosis-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `11`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `dysbiosis` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (dysbiosis); High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:28826469, PMID:31332389, PMID:33619379), should dysbiosis be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 3 dossier paper(s) for dysbiosis shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #12. `regen-workbench:longevity-telomere-assay-denominator-audit`

- **Repo / Repo Rank:** `regen-workbench` (rank `10`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `telomere_attrition` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (telomere_attrition)
- **Primary Open Question:** Confirm E1 methodological-audit grade and standing oncogenesis negative-control gates for telomere_attrition.
- **Falsification Criterion #1:** Falsified if bulk blood qPCR T/S gains vanish after leukocyte-subset adjustment or blinded TRF/Flow-FISH/TeSLA shortest-tail verification.
- **Claim Limit #1:** E1_in_vitro_or_correlative assay-denominator and negative-control methodology audit; explicitly flags Epitalon row 57 PMID:14501183 mismatch.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md`, `studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #13. `regen-workbench:longevity-proteostasis-turnover-denominator-audit`

- **Repo / Repo Rank:** `regen-workbench` (rank `11`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `loss_of_proteostasis` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (loss_of_proteostasis)
- **Primary Open Question:** Confirm E1 methodological-audit grade and mandatory wild-type non-transgenic comparator rule.
- **Falsification Criterion #1:** Falsified if apparent aggregate clearance stems solely from global translation suppression or vanishes in non-transgenic wild-type aged tissues (Spilman 2010 PMID:20376313 caveat).
- **Claim Limit #1:** E1_in_vitro_or_correlative structured denominator and falsification audit separating monogenic proteinopathy models from wild-type aging.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md`, `studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #14. `regen-workbench:longevity-macroautophagy-flux-denominator-audit`

- **Repo / Repo Rank:** `regen-workbench` (rank `12`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `disabled_macroautophagy` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (disabled_macroautophagy)
- **Primary Open Question:** Confirm E1 methodological-audit grade requiring paired +/- bafilomycin A1 flux clamps.
- **Falsification Criterion #1:** Falsified if static LC3-II elevation fails to accumulate further under saturating bafilomycin A1 lysosomal clamping (Klionsky 2021 PMID:33634751) or fails to accelerate cargo degradation.
- **Claim Limit #1:** E1_in_vitro_or_correlative methodological audit separating static marker shifts from clamped lysosomal turnover flux.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md`, `studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #15. `regen-workbench:longevity-dysbiosis-confounding-denominator-audit`

- **Repo / Repo Rank:** `regen-workbench` (rank `13`) | **Triage Band:** `P2_thin_hallmark_depth_and_denominator_triage`
- **Hallmarks:** `dysbiosis` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Covers honestly thin hallmark (dysbiosis)
- **Primary Open Question:** Confirm E1 methodological-audit grade enforcing cage/tank independent units and qMP load denominators.
- **Falsification Criterion #1:** Falsified if relative 16S compositional shifts disappear under absolute quantitative microbial load (qMP) normalization or collapse when analyzed at the cage/tank coprophagy replicate unit.
- **Claim Limit #1:** E1_in_vitro_or_correlative methodological audit separating killifish, progeria FMT, and observational human uniqueness from closed-loop habitat interventions.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/thin-hallmarks-denominator-audit-2026-12-02/REPORT.md`, `studies/thin-hallmarks-denominator-audit-2026-12-02/audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #16. `geroscience-compound-atlas:altered-intercellular-communication-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `5`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `altered_intercellular_communication` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:18183025, PMID:26147250, PMID:31474573), should altered_intercellular_communication be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 3 dossier paper(s) for altered_intercellular_communication shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #17. `geroscience-compound-atlas:cellular-senescence-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `8`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `cellular_senescence` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:18451170, PMID:25754370, PMID:26147250, PMID:26657143, PMID:29988130), should cellular_senescence be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 5 dossier paper(s) for cellular_senescence shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #18. `geroscience-compound-atlas:stem-cell-exhaustion-literature`

- **Repo / Repo Rank:** `geroscience-compound-atlas` (rank `10`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `stem_cell_exhaustion` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After reading the primary full texts (PMID:19934433, PMID:26657143), should stem_cell_exhaustion be confirmed at E3_in_vivo_model with claim limits, downgraded, or held at E0?
- **Falsification Criterion #1:** Owner full-text reading of the 2 dossier paper(s) for stem_cell_exhaustion shows that primary endpoints, controls, or negative findings fail to support E3_in_vivo_model.
- **Claim Limit #1:** Current evidence tier is strictly capped at E3_in_vivo_model with zero E4_human_or_lifespan claims.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`, `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`, `data/curated/curated_evidence.csv`, `src/atlas/data/citation_audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #19. `anagen:mini-organ-regeneration-stem-cell-exhaustion`

- **Repo / Repo Rank:** `anagen` (rank `1`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `stem_cell_exhaustion` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Confirm whether E3_in_vivo_model remains accurate for the preclinical mini-organ reconstitution map after human full-text spot-check of regenScope citations and ClinicalTrials.gov updates.
- **Falsification Criterion #1:** Human review of primary rodent follicle/tooth reconstitution papers cited in docs/atlas.js regenScope contradicts the E3_in_vivo_model characterization or reveals overclaimed human transfer.
- **Claim Limit #1:** All atlas opened-source stamps (2026-11-12) and registry checks (2026-10-08 and 2026-12-02) are agent-run checks awaiting personal owner verification.
- **Adjudication Options:** `approve_with_claim_limits_keep_E3_preclinical_only`, `downgrade_to_E2_or_E1_until_full_text_spot_check`, `request_registry_recheck_after_next_update`
- **Source Refs & Receipt Pins:** `docs/registry-check-2026-12-02.md`, `docs/registry-check-2026-10-08.md`, `examples/settlement-006/registry-check-2026-12-02.json`, `docs/atlas.js` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #20. `regen-workbench:longevity-deregulated-nutrient-sensing-rapamycin`

- **Repo / Repo Rank:** `regen-workbench` (rank `1`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `deregulated_nutrient_sensing` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Confirm E3_in_vivo_model cap with explicit exclusion of human clinical regimen or fertility-sparing claims.
- **Falsification Criterion #1:** Falsified for mTORC1-only selectivity if DL001 suppresses mTORC2 phospho-AKT or impairs glucose tolerance/testicular recovery at matched in vivo exposures.
- **Claim Limit #1:** Capped at E3_in_vivo_model (mouse/cell-line workbooks + observational transplant context); zero human aging-function or fertility-sparing clinical claim.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/checklist-translation-2026-10-19/rapamycin/REPORT.md`, `studies/checklist-translation-2026-10-19/rapamycin/results.json`, `studies/checklist-translation-2026-10-19/rapamycin/source_manifest.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #21. `regen-workbench:longevity-mitochondrial-ss31-exposure-audit`

- **Repo / Repo Rank:** `regen-workbench` (rank `2`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `mitochondrial_dysfunction` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Verify owner concurrence on capping FDA PK/ADME evidence at E3_in_vivo_model rather than E4.
- **Falsification Criterion #1:** Falsified for oral or intracellular mitochondrial efficacy if parent SS-31 fails to reach active mitochondrial concentrations in target tissues or fails randomized functional clinical endpoints.
- **Claim Limit #1:** Capped at E3_in_vivo_model rather than E4_human_or_lifespan because FDA NDA 215244 PK/ADME cohorts establish no oral bioavailability or human rejuvenation efficacy.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/checklist-mechanisms-2026-10-19/ss31/REPORT.md`, `studies/checklist-mechanisms-2026-10-19/ss31/results.json`, `studies/checklist-mechanisms-2026-10-19/ss31/source_manifest.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #22. `regen-workbench:longevity-mitochondrial-motsc-assay-eligibility`

- **Repo / Repo Rank:** `regen-workbench` (rank `3`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `mitochondrial_dysfunction` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Confirm whether E3_in_vivo_model remains appropriate or should be held at E2/E1 given zero qualifying parent-PK datasets.
- **Falsification Criterion #1:** Falsified if administered parent MOTS-c cannot be analytically separated from endogenous fragments/ELISA cross-reactivity by validated LC/MS in plasma and target organs.
- **Claim Limit #1:** Zero administered-parent PK datasets qualify in this audit; E3_in_vivo_model applies narrowly to the audited mouse experiments.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/checklist-function-2026-10-19/motsc/REPORT.md`, `studies/checklist-function-2026-10-19/motsc/results.json`, `studies/checklist-function-2026-10-19/motsc/source_manifest.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #23. `base-editing-evidence:variant-correction-offtarget-audit`

- **Repo / Repo Rank:** `base-editing-evidence` (rank `1`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `genomic_instability` | **Current Tier:** `E3_in_vivo_model` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E3_in_vivo_model) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** After owner full-text inspection of the 27/54 observations with null independent-unit counts, should E3_in_vivo_model be retained with explicit denominator caveats or downgraded?
- **Falsification Criterion #1:** Owner full-text check finds that cited monogenic rescue or phase 1/1-2 biomarker readouts misstate edited-cell fractions as bulk allele fractions or omit severe off-target/structural DNA events.
- **Claim Limit #1:** Strictly capped at E3_in_vivo_model; zero E4_human_or_lifespan claims allowed.
- **Adjudication Options:** `confirm_E3_in_vivo_model_with_claim_limits`, `downgrade_to_E2_target_engagement`, `downgrade_to_E1_in_vitro_or_correlative`, `withhold_at_E0_pending_full_text_audit`
- **Source Refs & Receipt Pins:** `EDITOR_PRECISION_FUNCTION_COMPARISON.md`, `examples/coverage-audit/report.json`, `data/studies.json`, `data/outcomes.json`, `data/plant_addendum.json` — **`25` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #24. `regen-workbench:longevity-genomic-instability-editing-denominators`

- **Repo / Repo Rank:** `regen-workbench` (rank `4`) | **Triage Band:** `P3_high_depth_e3_e2_claim_limit_verification`
- **Hallmarks:** `genomic_instability` | **Current Tier:** `E2_target_engagement` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** High empirical depth tier (E2_target_engagement) requiring human verification of claim limits and 0-E4 ceiling
- **Primary Open Question:** Confirm E2_target_engagement scope for the 54-observation denominator audit (explicitly excluding ordinary-aging rescue claims).
- **Falsification Criterion #1:** Falsified for broad aging relevance if monogenic LMNA/progeria molecular editing rates fail to generalize to polyclonal age-acquired somatic mosaicism.
- **Claim Limit #1:** Capped at E2_target_engagement reflecting audited locus-specific molecular editing denominators (27 recorded, 27 undocumented).
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/independent-unit-coverage-2026-11-29/SUMMARY.md`, `studies/independent-unit-coverage-2026-11-29/domain-rollup.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #25. `regen-workbench:longevity-senescence-inflammatory-negative-control`

- **Repo / Repo Rank:** `regen-workbench` (rank `6`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `cellular_senescence`, `chronic_inflammation` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Standing inflammatory negative-control guard (7/9 SenMayo vs 0/9 Fridman on GSE164241)
- **Primary Open Question:** Confirm retention of the 7/9 SenMayo vs 0/9 Fridman inflammatory specificity guard as a standing requirement for virtual-cell and bulk senescence screens.
- **Falsification Criterion #1:** Falsified as a senescence-specific readout whenever SenMayo-overlapping cytokines rise strongly in non-senescent periodontitis inflammation without verified CDKN1A/CDKN2A cell-cycle arrest.
- **Claim Limit #1:** E1_in_vitro_or_correlative methodological negative-control guard preserving inflammatory specificity after senescence-module-score retirement.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/senescence-inflammatory-negative-control-2026-12-02/REPORT.md`, `studies/senescence-inflammatory-negative-control-2026-12-02/results.json`, `studies/senescence-inflammatory-negative-control-2026-12-02/PROVENANCE.md` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #26. `bioprinting-workbench:nad-precursor-translation-limits`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `2`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `mitochondrial_dysfunction` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Newly separated empirical settlement-006 link (+1 unique link vs settlement-005)
- **Primary Open Question:** Should owner adjudication retain this split empirical link at E1_in_vitro_or_correlative as a translation-limit caveat or downgrade to E0_hypothesis_or_slogan until primary clinical trial papers are audited?
- **Falsification Criterion #1:** Full-text inspection of nad-review-2026 shows the narrative review does not support the summarized pharmacokinetic instability, bioavailability, or variability caveats, or is retracted/corrected.
- **Claim Limit #1:** Cleanly split in settlement-006 from synthetic oxygen-diffusion comparisons (bioprinting-workbench:oxygen-diffusion-cross-geometry-boundary).
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `downgrade_to_E0_hypothesis_or_slogan`, `request_primary_rct_audit`, `remove_link`
- **Source Refs & Receipt Pins:** `src/geroscience-evidence.js`, `docs/geroscience-evidence-audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #27. `regen-workbench:longevity-cellular-senescence-endothelial`

- **Repo / Repo Rank:** `regen-workbench` (rank `7`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `cellular_senescence` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench
- **Primary Open Question:** Confirm exploratory_only E1 classification for the GSE160356 frozen-evaluation record.
- **Falsification Criterion #1:** Falsified as a confirmatory senescence signature because GSE160356 has only 3 libraries per condition, passage is confounded, and canonical CDKN1A does not rise.
- **Claim Limit #1:** E1_in_vitro_or_correlative procedural freeze demonstration (claim state exploratory_only); zero SenMayo validation or therapeutic claim.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/senescence-endothelial-challenge/README.md`, `studies/senescence-endothelial-challenge/freeze_state.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #28. `regen-workbench:longevity-chronic-inflammation-gingival-panel`

- **Repo / Repo Rank:** `regen-workbench` (rank `8`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `chronic_inflammation` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench
- **Primary Open Question:** Confirm non-pooled E1 observational scope for the GSE164241/GSE173078 gingival inflammation panel.
- **Falsification Criterion #1:** Falsified for stable aging-inflammation direction because leaving out single GSE164241 donors flips slope signs and GSE173078 healthy bulk slopes run uniformly negative.
- **Claim Limit #1:** E1_in_vitro_or_correlative observational transcript reanalysis across 13 healthy and 5 periodontitis inferred donors; pooling across cohorts is prohibited.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/checklist-mechanisms-2026-10-19/aging/REPORT.md`, `studies/checklist-followup-2026-10-19/aging/REPORT.md` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #29. `regen-workbench:longevity-intercellular-vascularized-spheroid`

- **Repo / Repo Rank:** `regen-workbench` (rank `9`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `altered_intercellular_communication` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in regen-workbench
- **Primary Open Question:** Confirm E1_in_vitro_or_correlative retention with explicit donor/lot/circuit missingness caveats.
- **Falsification Criterion #1:** Falsified for independent donor replication if the 48 spheroid observations collapse to a single donor/lot/circuit batch once missing nesting metadata are recovered.
- **Claim Limit #1:** E1_in_vitro_or_correlative in-vitro spheroid source-workbook reanalysis; donor/lot/circuit nesting is missing in the published workbook.
- **Adjudication Options:** `reviewed_with_claim_limits`, `hold_pending_full_text_or_additional_controls`, `downgrade_evidence_tier`, `reject_or_retire_link`
- **Source Refs & Receipt Pins:** `studies/checklist-followup-2026-10-19/organoid/REPORT.md`, `studies/checklist-followup-2026-10-19/organoid/source_intake.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #30. `base-editing-evidence:somatic-mutation-aging-scope-boundary`

- **Repo / Repo Rank:** `base-editing-evidence` (rank `2`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `genomic_instability` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in base-editing-evidence
- **Primary Open Question:** Does CORRECTION_SCOPE.md state the distinction between distributed mosaic somatic mutations and single-lesion monogenic precedents strictly enough for owner sign-off at E1_in_vitro_or_correlative?
- **Falsification Criterion #1:** Owner full-text check of Jaiswal et al. (2014) or Blokzijl et al. (2016) finds that observational somatic-mutation rates or cohort counts in data/studies.json misrepresent the published human cohort data.
- **Claim Limit #1:** Strictly capped at E1_in_vitro_or_correlative; zero E4_human_or_lifespan claims allowed.
- **Adjudication Options:** `confirm_E1_in_vitro_or_correlative_with_claim_limits`, `downgrade_to_E0_hypothesis_or_slogan`, `keep_pending_for_full_text_check`
- **Source Refs & Receipt Pins:** `CORRECTION_SCOPE.md`, `examples/coverage-audit/report.json`, `data/studies.json`, `data/outcomes.json` — **`13` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #31. `bioprinting-workbench:mtor-rapamycin-mouse-boundary`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `1`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `deregulated_nutrient_sensing` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench
- **Primary Open Question:** After human full-text inspection of Harrison et al. (2009), should this mouse-only link remain E1_in_vitro_or_correlative (conservative abstract-reading cap) or move to E3_in_vivo_model with explicit mouse-only claim limits?
- **Falsification Criterion #1:** Full-text inspection of Harrison et al. (2009) contradicts the abstract-reported 14% female / 9% male 90%-mortality extension, site-replication counts, or cancer-postponement caveat.
- **Claim Limit #1:** Agent reading was abstract-only (docs/geroscience-evidence-audit.json); human full-text verification has not been performed.
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `approve_with_claim_limits_reclassify_E3_mouse_only`, `request_full_text_recheck`, `demote_or_remove`
- **Source Refs & Receipt Pins:** `src/geroscience-evidence.js`, `docs/geroscience-evidence-audit.json` — **`2` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #32. `bioprinting-workbench:culture-senescence-and-senolytic-limits`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `3`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `cellular_senescence` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench
- **Primary Open Question:** Confirm whether pairing in-vitro fibroblast senescence (PMC6691995) with oncology senolytic caveats (PMID 42775553) should remain one E1 link or split in a future wave.
- **Falsification Criterion #1:** Primary-text check of Sturm et al. (2019) Figure 1b or Methods contradicts the donor-specific dermal fibroblast senescence plateau wording.
- **Claim Limit #1:** Sturm et al. (2019) is a donor-specific in-vitro human fibroblast culture observation; no universal doubling limit or indefinite expansion is inferred.
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `request_split_into_two_links`, `request_full_text_recheck`, `demote_or_remove`
- **Source Refs & Receipt Pins:** `src/cell-evidence.js`, `src/geroscience-evidence.js`, `docs/cell-evidence-audit.json`, `docs/geroscience-evidence-audit.json` — **`4` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #33. `bioprinting-workbench:hpsc-genomic-instability-selection-audit`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `5`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `genomic_instability` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench
- **Primary Open Question:** Spot-check PMC verbatim quotes across docs/genome-restore-audit.json, docs/cell-evidence-audit.json, and docs/method-recipes-audit.json and confirm E1_in_vitro_or_correlative ceiling.
- **Falsification Criterion #1:** Human spot-check of verbatim quotes in docs/genome-restore-audit.json, docs/cell-evidence-audit.json, or docs/method-recipes-audit.json against PMC full text finds transcription error or out-of-context excerpting.
- **Claim Limit #1:** All primary-text readings were performed by an AI agent; independent human verification is pending.
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `request_quote_spot_check`, `demote_or_remove`
- **Source Refs & Receipt Pins:** `src/genome-restore.js`, `src/cell-evidence.js`, `docs/genome-restore-audit.json`, `docs/cell-evidence-audit.json`, `docs/method-recipes-audit.json` — **`5` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

### #34. `bioprinting-workbench:vascular-diffusion-construct-literature`

- **Repo / Repo Rank:** `bioprinting-workbench` (rank `6`) | **Triage Band:** `P4_e1_controls_and_scope_boundary_checks`
- **Hallmarks:** `stem_cell_exhaustion` | **Current Tier:** `E1_in_vitro_or_correlative` | **Status:** `pending`
- **Blank Owner Sign-Off Slots:** `proposed_owner_decision: null` | `reviewer_identity: null` | `review_date_utc: null` | `full_text_checked: false`
- **Triage Drivers:** Pending E1_in_vitro_or_correlative methodological/literature audit link in bioprinting-workbench
- **Primary Open Question:** Confirm that verbatim quotes in docs/vascular-supply-audit.json match PMC texts and remain scoped to E1_in_vitro_or_correlative construct-scale literature boundaries.
- **Falsification Criterion #1:** Human inspection of PMC full texts contradicts the 100-200 micrometer diffusion band quotes, the 100-300 vs 10-50 micrometer resolution figures, or the anastomosis-uncertainty quote.
- **Claim Limit #1:** Open-access review and experimental citations were agent-transcribed on 2026-11-02; independent human review is pending.
- **Adjudication Options:** `approve_with_claim_limits_keep_E1`, `request_quote_spot_check`, `demote_or_remove`
- **Source Refs & Receipt Pins:** `docs/VASCULAR_SUPPLY.md`, `src/vascular-supply.js`, `docs/vascular-supply-audit.json` — **`3` SHA-256 pinned files** (see `RECEIPT_CHECK.json`)

## 6. Cleanly Separated Synthetic / Curriculum Links (`5` N/A Links — Excluded from Owner S3 Queue)

These 5 links bring the Hub portfolio from `34` pending empirical links to `39` unique total links.
They are intentionally excluded from empirical S3 adjudication because their `evidence_depth` is
`in_silico_or_synthetic_only` or `curriculum_only` (`owner_review_status: not_applicable_synthetic_or_curriculum`).

| Link ID | Repository | Evidence Depth | Hallmarks | Separation Reason |
| --- | --- | --- | --- | --- |
| `artificial-womb-models:dimensionless-perfusate-boundary-exchange` | `artificial-womb-models` | `in_silico_or_synthetic_only` | `altered_intercellular_communication` | Synthetic dimensionless boundary-exchange fixture (not an empirical biological longevity claim). |
| `artificial-womb-models:dimensionless-spatial-delivery-observability` | `artificial-womb-models` | `in_silico_or_synthetic_only` | `altered_intercellular_communication` | Synthetic dimensionless spatial-delivery observability fixture (not an empirical biological longevity claim). |
| `bioprinting-workbench:krogh-slab-vascular-diffusion-model` | `bioprinting-workbench` | `in_silico_or_synthetic_only` | `stem_cell_exhaustion` | Analytical Krogh-slab oxygen diffusion model (in_silico_or_synthetic_only). |
| `bioprinting-workbench:oxygen-diffusion-cross-geometry-boundary` | `bioprinting-workbench` | `in_silico_or_synthetic_only` | `mitochondrial_dysfunction` | Analytical cross-geometry slab-vs-sphere oxygen transport boundary after splitting empirical NAD+ translation limits into a dedicated pending link. |
| `uniStemCourseSimulators:geroscience-hallmarks-curriculum` | `uniStemCourseSimulators` | `curriculum_only` | all 12 hallmarks | Educational Geroscience 0.9.0 interactive simulator curriculum covering all 12 hallmarks (curriculum_only). |
