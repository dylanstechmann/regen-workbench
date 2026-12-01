# Settlement-002 7-Site Balance & Bio/Ocular Evidence Intake Summary (2026-12-01)

**Authorship & Review Notice:** This evidence-intake study was assembled by an
AI coding agent from the Phase 3 `habitat-resource-sandbox` 7-site balance
report (branch `agy/settlement-002`, commit
`2feab69d06a23e8ac1e15c232879393cad516d17`) and four Phase 2 sibling
`settlement-desk-handoff/1` packets. Every vendored JSON artifact is copied
byte-for-byte and pinned with SHA-256. It is an AI-assisted, synthetic,
illustrative personal hobby and learning record — never scientific, clinical,
or engineering review (`scientific_review: not_established_by_this_tool`,
`confirmatory_claim_allowed: false`).

## 7-Site Balance Highlights (`multisite-balance.json`)

`multisite-balance.json` (`720,262` bytes, SHA-256
`4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736`) is the
vendored `settlement-multisite-balance/2` ledger for `scenario_id: "settlement-002"`
(`scenario_sha256: 6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea`,
`30` synthetic days, `24` reference residents, `7` modeled sites plus deferred
`deep-space-ship`).

- **Complete portfolio coverage:** `14` repository contributions spanning all
  `10/10` declared zones (`0` zones without contribution, `0` repos without
  contribution).
- **Participation split (`11` vs `3`):**
  - `11` `operational` repositories (`aerial-workload-study`,
    `bioprinting-workbench`, `follow-me-drone-agent`,
    `habitat-resource-sandbox`, `humanoid-robotics`,
    `open-construction-equipment`, `organoid-oxygen-lab`,
    `organoid-phenotyping`, `regen-workbench`, `rural-florida-agriculture`,
    `uniStemCourseSimulators`).
  - `3` `evidence_or_dimensionless_only` repositories
    (`artificial-womb-models`, `base-editing-evidence`,
    `iris-color-without-contacts`), emitting all `9` physical resources as
    `not_assessed` across all `7` sites by design.
- **Cross-zone service graph:** `17` canonical services, `66` cross-zone edges,
  `0` `unmet_needs`, and `0` `unused_provides`. `regen-workbench` is pinned at
  its Phase 2 `settlement-contribution/2` artifact (`38,049` bytes, SHA-256
  `3faf18434a4f4f99cb564e738e40a53df59b9b258ffab2e0f8400a87162f41bf`, `14`
  numeric entries across `7` sites) providing `evidence_desk` to `7` downstream
  consumer repositories.
- **7-site comparative patterns:**
  - **Priority subsurface oxygen divergence (`oxygen_kg_per_day`):**
    `earth-subsurface` (`+0.61999` kg/d, `surplus_or_balanced`) and
    `moon-subsurface` (`+0.199995` kg/d, `surplus_or_balanced`) remain positive,
    whereas `mars-subsurface` flips to `deficit` (`-0.030005` kg/d: `1.65`
    supply vs `1.680005` demand).
  - **Comparative exploration oxygen gaps:** `earth-underwater`,
    `orbital-station`, and `sky-island` record `-0.000005` kg/d (`deficit`)
    because standalone habitat exploration fixtures lack an integrated O2
    supply ledger (`not_assessed`) while `organoid-oxygen-lab` derives `5e-06`
    kg/d incubator uptake; uncrewed `satellite-platform` is `no_assessed_values`
    (`14` `not_assessed`).
  - **Power, water, floor area, and food bottlenecks:** all `6` crewed sites
    show `floor_area_m2` as `primary_bottleneck` alongside deficits in
    `electricity_kwh_per_day` (`-844.650014` on Earth to `-214.036569` on
    orbital station), `water_l_per_day` (`-168.8884` to `-56.8817`),
    `consumables_kg_per_day`, and `food_kcal_per_day` (`-40,536.706849` to
    `-49,945.676712`). Uncrewed `satellite-platform` marks `11/14` repos
    `not_applicable`, leaving only `2` deficits (`water_l_per_day` `-50.4` L/d
    as `primary_bottleneck` and `electricity_kwh_per_day` `-6.24` kWh/d).
  - **Labor surplus:** `crew_hours_per_day` and `robot_hours_per_day` remain
    `surplus_or_balanced` across all `7` sites.
  - **Deferred site & open gates:** `deep-space-ship` remains `deferred`,
    `sustainability` remains `not_assessed`, and `88` union validation gates
    remain open (`BG-001..015` UNRESOLVED).

## Four Validated Bio/Ocular `settlement-desk-handoff/1` Streams

All four previously pending bio/ocular Research Desk evidence streams are now
archived byte-exact under `desk-handoffs/` and pass
`tools/settlement_multisite.py validate-desk-handoff` fail-closed (`22` total
pinned artifact references, all `confirmatory_claim_allowed: false`,
`scientific_review: "unrecorded_in_catalog"` in packets and
`"not_established_by_this_tool"` by the validator):

| Repository | Zone / Service | Pinned Artifacts | Open Gates | Summary Scope |
| --- | --- | ---: | ---: | --- |
| `bioprinting-workbench` | `bio-lab` / `tissue_model_research` | 6 | 6 | 7-site bio-lab print schedules (6 prints/d Earth down to 2 prints/d microgravity scaffold-only on orbital-station; `satellite-platform` `not_applicable`) plus Krogh/slab/sphere oxygen-handoff pins; no biological or sterility claim. |
| `iris-color-without-contacts` | `medical-research` / `ocular_pharmacology_evidence` | 9 | 8 | Non-clinical ocular pharmacology & 7-site lighting/UV/radiation boundary handoff (`evidence_or_dimensionless_only`, all 9 physical resources `not_assessed`); pins paired-washout archive (mandatory `old_fraction`), descriptive per-scenario strata audit (no pooling/Wilson), Sarna & Swartz (1988) melanin spectra, and evidence-gap matrix. |
| `organoid-oxygen-lab` | `bio-lab` / `oxygen_transport_modeling` | 4 | 6 | 7-site spherical-shell stoichiometry (`1.012e-05` kg/d O2 on Earth 2-incubator baseline; `5.06e-06` kg/d at 0.5x batch on 5 `limited_envelope` sites with partial-g/0g convection & bubble-trapping caveats; `satellite-platform` `not_applicable`); pins sphere handoff and perfusion-context fixtures. |
| `organoid-phenotyping` | `bio-lab` / `organoid_phenotype_readout` | 3 | 8 | 7-site brightfield plate-imaging & humanoid custody queue (`1.0x` Earth cadence; `0.5x` across 5 `limited_envelope` sites including sealed microgravity optical cassette; `satellite-platform` `not_applicable`); 2D geometry provenance only, no real Bonn masks accepted. |

## Research Desk Catalog Status (Deferred)

`tools/data/research-progress.json` remains untouched (`29` curated entries,
`52` pinned artifacts, `29/29` available and `bytes_verified`, `0` failures).
Desk card registration for this study and the four archived handoff packets is
deferred until preserved WIP `tests/test_public_desk.py` (`29`-card pin) and
frozen Phase 2 contribution pins are updated by the owner.

## Boundary

This intake study is a synthetic, illustrative accounting and provenance
archive. `BG-001..015` remain UNRESOLVED, `deep-space-ship` remains deferred,
`sustainability` remains `not_assessed`, `scientific_review` remains
`not_established_by_this_tool`, and `confirmatory_claim_allowed` remains
`false`. No clinical, biological, therapeutic, ocular, agronomic, habitation,
or physical readiness is claimed.

Exact commits, companion hashes, and verification steps are recorded in
[PROVENANCE.md](PROVENANCE.md).
