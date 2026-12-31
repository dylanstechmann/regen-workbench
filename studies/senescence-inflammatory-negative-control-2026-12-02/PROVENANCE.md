# Provenance — `senescence-inflammatory-negative-control-2026-12-02`

> **AI-assisted personal hobby and learning artifact.** Agent-run offline on
> 2026-12-02 in `regen-workbench` (`settlement-005` Phase 2.2) using Python
> standard library only. Zero external network requests, zero credentials, zero
> sibling code imports, zero new methods packages, and zero edits to prior
> studies or `tools/data/research-progress.json` (`29/29` verified cards
> untouched). `scientific_review` remains `not_established_by_this_tool`,
> `confirmatory_claim_allowed` remains `false`, `e4_claim_allowed` remains
> `false`, and `owner_review_status` remains `pending`.

## Generated Study Artifacts

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `studies/senescence-inflammatory-negative-control-2026-12-02/analyze.py` | Pure-stdlib offline overlap, omission-fragility, and inflammatory-confound script | 36,689 | `277eeb891a8deefc3df228f9156b449a0b76058977d45cf659b3ef1f3bf02c62` |
| `studies/senescence-inflammatory-negative-control-2026-12-02/results.json` | Canonical sorted-key JSON output (`senescence-inflammatory-negative-control/1`, byte-exact via `--check`) | 41,014 | `eb8de5cc0757145488983a1b50c95bfb6d1ddc444cfefa18ee0637907de13d66` |
| `studies/senescence-inflammatory-negative-control-2026-12-02/REPORT.md` | Narrative findings and specificity negative-control boundary | — | Verified in git tree |

## Tracked Local Input Pins (`20` Already-Tracked Repository Files)

Every input file read by `analyze.py` is tracked in `regen-workbench` and
pinned by exact byte size and SHA-256 inside `results.json["input_pins"]`:

- **Published gene-set definitions (`tools/data/gene-sets/`):**
  - `tools/data/gene-sets/senmayo-human.json` (`125` human genes)
  - `tools/data/gene-sets/fridman-senescence-up.json` (`77` genes, MSigDB `M9143`)
  - `tools/data/gene-sets/fridman-senescence-down.json` (`13` genes, MSigDB `M9487`)
  - `tools/data/gene-sets/msigdb-c2-v2025.1.Hs-fridman-senescence.gmt` (parity cross-check)
- **Fixed panel definitions (`studies/aging-state-2026-10-11/`):**
  - `studies/aging-state-2026-10-11/derived/gingival-cell-atlas-GSE164241/gingival_fixed_panel_coverage.tsv`
- **`GSE164241` partial-mixture & lineage aging tables (`studies/checklist-mechanisms-2026-10-19/aging/derived/`):**
  - `healthy_age_effects.tsv`, `healthy_age_donor_omissions.tsv`,
    `partial_mixture_donor_scores.tsv`, `partial_mixture_gene_values.tsv`,
    `direction_challenge.tsv`
- **`GSE173078` bulk aging & annotation-sensitivity tables (`studies/checklist-followup-2026-10-19/aging/derived/`):**
  - `fixed_panel_coverage.tsv`, `healthy_age_effects.tsv`,
    `healthy_age_donor_omissions.tsv`, `fixed_panel_donor_scores.tsv`,
    `fixed_panel_gene_values.tsv`, `GSE173078_sample_manifest.tsv`,
    `annotation_sensitivity_age_effects.tsv`,
    `annotation_sensitivity_donor_omissions.tsv`,
    `annotation_sensitivity_donor_scores.tsv`, `direction_transport.tsv`

## Literature, Dataset & Continuity Credits

- **SenMayo gene set (`125` genes):** Saul D. et al. (2022), *A new gene set
  identifies senescent cells and predicts senescence-associated pathways across
  tissues*, *Nature Communications* 13:4827,
  `doi:10.1038/s41467-022-32552-1`.
- **Fridman senescence gene sets (`M9143` / `M9487`):** Fridman A.L. & Tainsky
  M.A. (2008), *Critical pathways in cellular senescence and immortalization*,
  *Oncogene* 27:5975–5987, `doi:10.1038/onc.2008.213`, via MSigDB C2 release
  `2025.1.Hs` (CC BY 4.0).
- **Single-cell gingival atlas (`GSE164241`):** Williams D.W. et al. (2021),
  *Human oral mucosa cell atlas reveals a stromal-neutrophil axis regulating
  tissue immunity*, *Cell* 184(15):4090–4104,
  `doi:10.1016/j.cell.2021.05.013` (curated CELLxGENE collection
  `71f4bccf-53d4-4c12-9e80-e73bfb89e398`).
- **Bulk gingival cohort (`GSE173078`) & `CXCL8`/`IL8` symbol mapping:**
  NCBI GEO `GSE173078` and `HGNC:6025` (`CXCL8`, previous symbol `IL8`), as
  pinned in `studies/checklist-followup-2026-10-19/aging/source_receipts.json`.
- **Hallmarks taxonomy:** López-Otín C. et al. (2023), *Hallmarks of aging: An
  expanding universe*, *Cell* 186(2):243–278,
  `doi:10.1016/j.cell.2022.11.001`.
- **Retired sibling continuity:** Retired `settlement-004` repository
  `senescence-module-score` (`frozen_settlement_004_bytes: 9854`, SHA-256
  `7d3cf133718dfc19dda35f8263be750958628f06ab9c3105079653fe4c693a24` in
  `examples/settlement-005/scenario.json`), whose `GSE160356` endothelial check
  remains prospectively bound locally in
  `studies/senescence-endothelial-challenge/`. No code was imported from the
  retired repository.
