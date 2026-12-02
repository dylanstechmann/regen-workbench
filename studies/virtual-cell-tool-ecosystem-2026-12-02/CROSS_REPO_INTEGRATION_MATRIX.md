# Cross-Portfolio Virtual-Cell & Bio Foundation-Model Integration Matrix

> **AI-assisted personal hobby and learning Research Desk integration blueprint (`settlement-006` Phase 4.3, 2026-12-02).**
> **Strict epistemic boundary:** `evidence_tier_ceiling: in_silico_or_synthetic_only` |
> `confirmatory_claim_allowed: false` | `clinical_or_cosmetic_intervention_authorized: false` |
> `scientific_review: not_established_by_this_tool` | `remote_execution_via_mcp_or_desk_browser_allowed: false`.
>
> No model weights are bundled in git, no `.env` file is opened by catalog or study code, no model
> inference is auto-invoked by MCP or the Research Desk browser UI, and **zero** cataloged model
> predictions inflate empirical `settlement-006` longevity hallmark counts (`34` pending empirical links
> remain separate in the Owner S3 Adjudication Packet). `BG-001..015` remain **UNRESOLVED**,
> `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and
> `habitability_assessed` remains **`false`**.

## 1. Catalog Overview (`config/foundation-models.json`)

- **Source catalog:** `config/foundation-models.json` (`25,247` B, SHA-256 `24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663`, schema `regen-foundation-models/1`)
- **Exact inventory:** **`11` total entries** = **`7` virtual-cell / spatial foundation models** + **`4` structural / hosted API providers**
- **Hardware baseline:** `16 GB VRAM` / `64 GB RAM` — 16 GB VRAM fits quantized or compact local inference (e.g. CellGemma E4B quantized/SGLang, SE-600M, Tx1-70M/1B, C2S-Scale 1B/2B, modest LUNA ROIs); larger checkpoints or multi-chain co-folding offload to opt-in hosted APIs (NVIDIA NIM, JapanFold, OMTX watch) or manual cloud GPUs.
- **Read-only Desk & opt-in CLI surfaces:**
  - `regen models catalog [--area AREA] [--repo REPO] [--category CAT] [--json]`
  - `regen models route --task "..." [--tissue "..."] [--repo REPO]`
  - `regen models check` (offline schema, blueprint-area, and epistemic-boundary check)
  - `GET /api/foundation-models` (read-only Research Desk browser catalog; zero remote execution POST)
  - `regen cellgemma template | validate | submit` (explicit opt-in CLI for `google/cellgemma-e4b`, schema `cellgemma-perturbation-request/1`, routes `local_sglang` / `nvidia_nim` / `omtx`)
  - `regen fold-nvidia` (`NVIDIA_API_KEY`), `regen boltz2` (`NVIDIA_API_KEY`), `regen fold-japanfold` (`JAPANFOLD_API_KEY`)

### Complete 11-Entry Model & Provider Inventory

| ID | Model / Provider | Category | Status | CLI | 16 GB VRAM Fit | Env Vars | License (Review Required) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `cellgemma-e4b` | Google CellGemma (google/cellgemma-e4b) | virtual-cell | `request_schema_ready_opt_in_endpoint` | `regen cellgemma` | `feasible_quantized_or_sglang` | `CELLGEMMA_ENDPOINT_URL`, `NVIDIA_API_KEY`, `OMTX_API_KEY` | Apache-2.0 |
| `arc-state-st` | Arc Institute State — ST (State Transition) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `tight_inference_only_or_cloud_gpu` | none | Arc Research Institute State Model Non-Commercial License (review required) |
| `arc-state-se` | Arc Institute State — SE (State Embedding) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `feasible_16gb_inference` | none | Arc Research Institute State Model Non-Commercial License (review required) |
| `arc-stack` | Arc Institute Stack (arcinstitute/Stack-Large-Aligned) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `cloud_gpu_recommended_for_large_chunks` | none | Arc Research Institute Stack Model Non-Commercial License (review required) |
| `tahoe-x1` | Tahoe-x1 (tahoebio/Tahoe-x1: Tx1-70M / Tx1-1B / Tx1-3B) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `tx1_70m_1b_feasible_3b_quantized_or_cloud` | none | Apache-2.0 |
| `luna-epfl` | LUNA — Location reconstrUction using geNerative Ai (mlbio-epfl/LUNA) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `feasible_16gb_for_modest_rois_or_cloud` | none | MIT (code) / verify specific weight card (e.g. CC BY-ND 4.0) |
| `c2s-scale` | C2S-Scale (vandijklab/cell2sentence: Gemma-2-2B / 27B, Pythia-1b-pt) | virtual-cell | `cataloged_link_and_route_only` | catalog/route only | `2b_pythia_1b_feasible_27b_cloud_only` | none | Apache-2.0 (code) / CC-BY-4.0 weights (+ Gemma Terms of Use) |
| `nvidia-openfold3` | NVIDIA BioNeMo NIM OpenFold3 (openfold/openfold3) | structural/hosted | `live_cli_adapter` | `regen fold-nvidia` | `hosted_api_offloads_vram_or_optional_local_profile` | `NVIDIA_API_KEY` | Apache-2.0 (OpenFold3) / NVIDIA BioNeMo NIM hosted terms (review required) |
| `nvidia-boltz2` | NVIDIA BioNeMo NIM Boltz-2 (mit/boltz2) | structural/hosted | `live_cli_adapter` | `regen boltz2` | `hosted_api_offloads_vram` | `NVIDIA_API_KEY` | MIT (upstream Boltz-2) / NVIDIA Community Model License & NIM terms (review required) |
| `japanfold-openfold3` | JapanFold OpenFold3 (openfold3) | structural/hosted | `live_cli_adapter` | `regen fold-japanfold` | `hosted_api_offloads_vram` | `JAPANFOLD_API_KEY` | Apache-2.0 (OpenFold3) / JapanFold hosted API terms (review required) |
| `omtx-hosted-bio` | OMTX Hosted Bio API (omtx.ai) | structural/hosted | `provider_key_registered_endpoint_planned` | `regen cellgemma` | `hosted_api_offloads_vram` | `OMTX_API_KEY`, `CELLGEMMA_ENDPOINT_URL` | OMTX commercial / API terms of service (review required) |

### Model × Portfolio Repository Applicability Matrix

| Model ID | `regen-workbench` | `geroscience-compound-atlas` | `base-editing-evidence` | `bioprinting-workbench` | `anagen` (Hair) | `iris-color-without-contacts` (Iris) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `cellgemma-e4b` | yes | yes | yes | yes | yes | yes |
| `arc-state-st` | yes | yes | yes | — | yes | yes |
| `arc-state-se` | yes | — | — | yes | yes | yes |
| `arc-stack` | yes | — | yes | yes | yes | — |
| `tahoe-x1` | yes | yes | — | — | yes | yes |
| `luna-epfl` | yes | — | — | yes | yes | — |
| `c2s-scale` | yes | yes | — | yes | yes | yes |
| `nvidia-openfold3` | yes | yes | yes | — | yes | yes |
| `nvidia-boltz2` | yes | yes | — | — | yes | yes |
| `japanfold-openfold3` | yes | — | yes | yes | — | — |
| `omtx-hosted-bio` | yes | yes | — | — | yes | yes |

*Note:* Matrix entries reflect `target_portfolio_repos` verbatim from read-only `config/foundation-models.json`.
Additionally, `iris-color-without-contacts/examples/settlement-006/gate-readiness-summary.json` references `luna-epfl`
as an exploratory spatial hook routed through `regen-workbench` (see Track C2 below).

## 2. Track A — Regenerative Medicine & Anti-Aging (`regen-workbench`, `geroscience-compound-atlas`, `base-editing-evidence`)

### A1. `regen-workbench` (Senescence, Reprogramming, Organoids, Tissues, Nanomedicine, Dental)

- **Primary perturbation & embedding stack:** **Google CellGemma (`google/cellgemma-e4b`, Apache 2.0)** via opt-in `regen cellgemma`, **Arc Institute State (`ST-Tahoe` & `SE-600M`)**, **Arc Institute Stack (`Stack-Large-Aligned`)**, **Tahoe-x1 (`Tx1-70M/1B/3B`, Apache 2.0)**, and **C2S-Scale (`Gemma-2-2B/27B`, `Pythia-1b-pt`)**; **LUNA (EPFL MLBio)** for spatial organoid/tissue priors; **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`)**, **JapanFold (`openfold3`)**, and **OMTX (`OMTX_API_KEY`)** for structural/ligand hypotheses.
- **Mandatory standing negative controls inherited from `settlement-005` / `settlement-006`:**
  1. **Inflammatory specificity guard (Study A):** Every virtual-cell senescence/SASP screen must pass the non-senescent gingival periodontitis negative control (`GSE164241` / `GSE173078`), where `7/9` (`77.78%`) inflammatory markers overlap SenMayo (`Saul et al., 2022`) vs `0/9` in Fridman and `13/78` donor-omission fits flip sign.
  2. **Epigenetic `E1` safety lock (`studies/epigenetic-chromatin-safety-denominators-2026-12-02/`):** Virtual-cell reprogramming predictions (`GSE165177` OSKM / `GSE113957` reference) NEVER satisfy the four mandatory non-clock empirical pillars (donor-grouped `ATAC-seq` chromatin accessibility, somatic lineage retention vs endogenous `POU5F1`/`SOX2`/`NANOG`, full-necropsy teratoma/dysplasia denominators citing Abad 2013 `PMID:24025773` & Ocampo 2016 `PMID:27984723`, and post-withdrawal functional durability). **`epigenetic_alterations` remains locked at `E1`.**
  3. **Donor-held-out validation:** Stage 2 ExpressionDecoders (CellGemma) and in-context prompts (Stack) must split strictly by biological donor/line, never mixing technical cells from the same donor.

### A2. `geroscience-compound-atlas` (Compound Perturbation Screening & Calibration Discipline)

- **Primary tools:** **Google CellGemma (`cellgemma-e4b`)**, **Tahoe-x1 (`Tx1-70M/1B/3B`, pretrained on Tahoe-100M drug-perturbed profiles)**, **Arc Institute State (`ST-Tahoe`)**, **C2S-Scale**, **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`)**, and **OMTX (`OMTX_API_KEY` ligand-screening watch)**.
- **Critical empirical warning — `settlement-006` mTOR External Holdout Calibration Failure:**
  - In `geroscience-compound-atlas` (`docs/mtor-calibration-audit-2026-12-02/calibration_audit.json`, SHA-256 `056b5d170355…`), frozen ChEMBL mTOR (`CHEMBL2842`) LogisticRegression and HistGradientBoosting models achieved strong internal scaffold discrimination (AUROC `0.9735` / `0.9434`, Brier Skill Score `+0.6681` / `+0.4426`), **yet collapsed on the 2026-10-04 external source-document/structure holdout (`2,910` rows / `2,731` structures / `170` documents)** to AUROC `0.5508` / `0.4736`, Brier `0.1643` / `0.1787`, **negative Brier Skill Scores `-0.2589` / `-0.3696`**, and `59.99%` / `70.97%` of external inactives scored `>= 0.80`.
  - **Operational rule for virtual-cell & ligand models:** Every `Tahoe-x1`, `CellGemma`, `Arc State ST`, `Boltz-2`, or `OMTX` compound ranking MUST be bounded to `in_silico_or_synthetic_only`, audited with Bemis-Murcko scaffold-split and external-document holdouts, paired with known-active/known-inactive & DMSO/cytotoxicity controls (since Tahoe-100M is predominantly cancer cell lines), and NEVER written into `curated_evidence.csv` (`57` rows withheld at `E0` pending human owner S3 review).

### A3. `base-editing-evidence` (CRISPR Perturbation Hypotheses & Editor-Nucleic Complex Folding)

- **Primary tools:** **Google CellGemma (`cellgemma-e4b`)**, **Arc Institute State (`ST-Tahoe`)**, and **Arc Institute Stack** for exploratory CRISPR KO/a perturbation hypotheses; **JapanFold (`regen fold-japanfold`, protein/RNA/DNA complexes only)** and **NVIDIA BioNeMo NIM OpenFold3 (`regen fold-nvidia`)** for Cas9/deaminase-guide-DNA polymer complex structure checks (always fetching experimental PDB via `regen pdb` or AlphaFold DB via `regen afdb` first and verifying RMSD via `regen compare-structures`).
- **Scope boundary:** `base-editing-evidence` maintains `54` observations across `23` studies (`27/54` undocumented independent-unit denominators; `20/20` Europe PMC receipts) and enforces `CORRECTION_SCOPE.md` separating monogenic single-lesion precedents (`LMNA`/progeria) from distributed somatic mosaic aging. Virtual-cell outputs cannot bridge that empirical scope gap.

## 3. Track B — Bioprinting & Spatial Construct Modeling (`bioprinting-workbench`)

- **Primary spatial & perturbation stack:**
  - **LUNA (EPFL MLBio, `mlbio-epfl/LUNA`):** PyTorch diffusion + attention model reconstructing 2D/3D spatial tissue architecture from dissociated scRNA-seq conditioned on spatial priors (e.g., MERFISH) — scoped to exploratory vascularized construct architecture, cell-neighborhood zoning, and cross-checks alongside `bioprinting-workbench`'s Krogh-slab oxygen diffusion models.
  - **Google CellGemma (`cellgemma-e4b`), Arc Institute State (`ST-Tahoe` & `SE-600M`), Arc Institute Stack, and C2S-Scale:** exploratory perturbation, culture-senescence, and construct-maturation screening.
  - **JapanFold (`openfold3`):** polymer folding for extracellular-matrix / structural scaffold proteins (no small-molecule ligands).
- **Strict exchange boundary — `bioprinting-workbench/research-exchange/1`:**
  - `bioprinting-workbench` is the sole active `bio-lab` repo in `settlement-006` (`6` pending `E1` empirical links + `2` `in_silico` links) and NEVER calls external model APIs or executes foreign models.
  - Virtual-cell outputs generated in `regen-workbench` are transferred ONLY as explicit local user-moved `bioprinting-workbench/research-exchange/1` JSON bundles (`<= 5 MiB` manifest, flat SHA-256 verified artifact basenames, `publicationReviewStatus: not-approved`, no prototype-pollution keys, zero private notes fields).
  - Inside `bioprinting-workbench`, all virtual-cell `modelRuns` are preserved strictly as **`unsupported-foreign`** metadata — never executed, overlaid onto print paths, or upgraded to empirical evidence.
  - **Mandatory spatial negative controls:** spatial-coordinate permutation null, held-out physical MERFISH/Visium tissue sections, and direct histology/imaging (LUNA never substitutes for measured construct viability or vascular patency).

## 4. Track C — Cosmetic & Oral / Follicular Mini-Organ Tracks

### C1. Hair — Follicle & Dermal Papilla Niche (`anagen`, Zero Coupling to Atlas)

- **Biological & portfolio context:** `anagen` maps preclinical mini-organ hair-follicle / tooth-germ epithelial-mesenchymal reconstitution (`stem_cell_exhaustion`, `E3_in_vivo_model`, pending) and follicular niche signaling (`altered_intercellular_communication`, `E2_target_engagement`, pending), alongside a live ClinicalTrials.gov API v2 snapshot (`2026-12-02`, `4/4` HTTP 200: `NCT05910450` SCALP-1, `NCT05914805` SCALP-2, `NCT06724614` VDPHL01 Study 302, `NCT06972264` VDPHL01 Study 304; `0` changes vs `2026-10-08`, `0` posted results) with a **30-day VDPHL01 staleness countdown to `2027-01-01`**.
- **Mapped Research Desk models (`in_silico_or_synthetic_only`):**
  - **CellGemma (`cellgemma-e4b`), Arc State (`ST` & `SE`), Arc Stack, Tahoe-x1, C2S-Scale:** exploratory dermal papilla / outer-root-sheath / follicular stem-cell signaling and topical-compound perturbation triage.
  - **LUNA (EPFL MLBio):** exploratory 2D/3D dermal-papilla ↔ bulge spatial niche reconstruction from dissociated follicular scRNA-seq.
  - **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`) & OMTX (`OMTX_API_KEY`):** exploratory androgen-receptor / follicular-target co-folding and ligand hypotheses.
- **Strict decoupling invariant — ZERO coupling to the static `anagen` atlas:**
  - All virtual-cell workflows stay inside `regen-workbench`'s Research Desk (`appearance` area). `anagen`'s static web atlas (`docs/index.html`, `docs/atlas.js`, `docs/data/vdphl01.json`) imports zero virtual-cell scripts, zero API keys, and zero model predictions. No cosmetic efficacy or clinical authorization is claimed.

### C2. Iris — Melanocyte Pigment & Stromal Spatial Layer (`iris-color-without-contacts`, `G0..G7 not_met`, `longevity_links: []`)

- **Portfolio & gate state:** `iris-color-without-contacts` maintains **`longevity_links: []`**, **`G0..G7 not_met`** (Phase-1 contract gates `G1` old-pigment pre-labeling, `G2` free-compound validation for `KT-939` / `Thiamidol` / `Ampyrone`, `G3` Ampyrone solubility window, plus `G4`/`G5`/`G7` all `not_started`), `committed_spend_usd: 0`, `human_intervention_authorized: false`, and mandatory `old_fraction` isotope readout invariants.
- **Mapped Research Desk hooks (mirroring `iris-color-without-contacts/examples/settlement-006/gate-readiness-summary.json`):**
  - **Google CellGemma (`cellgemma-e4b`) -> `G5` scoping:** exploratory single-cell comparison of anterior iris stromal melanocyte vs posterior iris pigment epithelium (IPE) marker programs (`TYR`, `OCA2`, `TPCN2`, `MLANA`, `MITF`) across adult/fetal uveal atlases prior to Option A/B cell-sourcing decisions.
  - **Arc State (`ST` & `SE`) -> `G1` / `G4` / `G5` scoping:** exploratory perturbation & manifold embedding triage comparing melanogenesis inhibition (`TYR`), melanosomal-pH modulation (`OCA2`/`TPC2`), and production-up comparators.
  - **Tahoe-x1 & C2S-Scale -> `G1` / `G4` scoping:** exploratory dose-context transcriptional pathway and cytotoxicity/viability triage prior to wet-lab solubility and viability gates.
  - **LUNA (EPFL MLBio) -> `G3` / `G5` scoping:** exploratory spatial separation of anterior stromal melanocyte layers, stromal fibroblast co-culture niches, and posterior IPE boundaries.
  - **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`) & OMTX (`OMTX_API_KEY`):** exploratory tyrosinase/melanosomal-target co-folding hypotheses (predicted affinity is NEVER measured `IC50`/`Ki`/`Kd`).
- **Hard fail-closed gate boundary:** Virtual-cell hooks CANNOT satisfy `G0..G7`, cannot estimate free-compound-corrected washout half-times or `old_fraction` melanin turnover, and NEVER authorize human cosmetic intervention.

### C3. Mouth — Teeth, Gums & Periodontal Ligaments (`regen-workbench` `dental` Blueprint)

- **Blueprint architecture (`config/research-blueprints.json` -> `dental`):** Enforces strict separation across **enamel, dentin, pulp, cementum, periodontal ligament (PDL), alveolar bone, and gingiva** along 8 axes (`identity`, `attachment`, `barrier`, `function`, `integration`, `adverse`, `durability`, `control`) — explicitly warning that *mineralization alone is not mastication* and *bone fill does not establish oriented cementum–PDL–bone attachment*.
- **Mandatory inflammatory negative controls (`GSE164241` & `GSE173078`):**
  - All virtual-cell perturbation screens on gingival or periodontal tissues (`CellGemma`, `Arc State ST/SE`, `Arc Stack`, `Tahoe-x1`, `C2S-Scale`) MUST run against `regen-workbench`'s tracked gingival cohorts (`GSE164241` 13 healthy / 5 periodontitis inferred donors; `GSE173078` healthy bulk slopes), verifying that non-senescent periodontitis cytokine elevation (`+0.944408` observed / `+1.015966` common-RNA) is not mislabeled as cellular senescence (`7/9` SenMayo overlap vs `0/9` Fridman; `13/78` donor-omission sign flips).
- **`iPS-PDL` constructs, EVs & ameloblast/enamel leads (strictly bounded):**
  - **LUNA (EPFL MLBio)** + **Arc State `SE-600M`** + **Arc Stack** + **CellGemma** + **JapanFold** (enamel/matrix proteins) + **NVIDIA `OpenFold3`/`Boltz-2`** + **OMTX** support exploratory hypotheses for `iPS-PDL` lineage fidelity and cementum–PDL–bone spatial niches.
  - **Pinned empirical caveats that in-silico models CANNOT bypass:**
    - *Li et al. (2026)* used only **one parental iPSC line (`HPS0381`)** across 3 differentiation batches, with batch #1 resembling dermal fibroblasts on key markers.
    - *Wu et al. (2025/2026, `PMID:41182261`)* rat periodontal defect transplant signal is **abstract-limited** (missing animal/defect `n`, exact iPSC line, allocation, oriented insertion, and mechanics).
    - *Taniguchi et al. (2026)* `iPS-PDL-EV` assays used **protein-normalized** (not particle-normalized) dosing without a proliferation-blocking migration control or cargo-necessity depletion, and `regen-workbench`'s `PRJDB39888` metadata audit found `9` run-linked samples across `18` BioSample links lacking parental-line mapping and karyotype testing.
    - *Yamashita et al. (2024)* 8-week graft was **ectopic subcutaneous** (not a tooth socket) with missing graft denominator in the retrieved abstract.
    - *Human ameloblast organoid (2026)* produced enamel-like calcified material in kidney-capsule grafts, not an erupted load-bearing tooth.

## 5. Deterministic Offline Routing Previews (`regen_foundation_models.recommend_route`)

Generated programmatically from `config/foundation-models.json` with empty `environ={}` (zero `.env` inspection):

| Route ID | Track | Top Recommended Models (Score) | Ceiling |
| --- | --- | --- | --- |
| `regen-senescence-perturbation` | Regenerative Medicine & Anti-Aging (regen-workbench) | `cellgemma-e4b` (19), `tahoe-x1` (16), `arc-state-st` (15), `c2s-scale` (13) | `in_silico_or_synthetic_only` |
| `geroscience-compound-screen` | Geroscience Compound Atlas (geroscience-compound-atlas) | `cellgemma-e4b` (15), `nvidia-boltz2` (14), `nvidia-openfold3` (13), `tahoe-x1` (12) | `in_silico_or_synthetic_only` |
| `base-editing-polymer-complex` | Genome Editing Evidence (base-editing-evidence) | `cellgemma-e4b` (15), `japanfold-openfold3` (13), `nvidia-openfold3` (13), `arc-state-st` (11) | `in_silico_or_synthetic_only` |
| `bioprinting-spatial-construct` | Bioprinting & Spatial Construct Modeling (bioprinting-workbench) | `luna-epfl` (17), `arc-stack` (5), `arc-state-se` (5), `c2s-scale` (5) | `in_silico_or_synthetic_only` |
| `cosmetic-hair-follicle-anagen` | Cosmetic Mini-Organ — Hair (anagen) | `cellgemma-e4b` (17), `luna-epfl` (17), `tahoe-x1` (14), `arc-state-st` (13) | `in_silico_or_synthetic_only` |
| `cosmetic-iris-melanocyte-stroma` | Cosmetic Mini-Organ — Iris (iris-color-without-contacts) | `cellgemma-e4b` (17), `luna-epfl` (14), `tahoe-x1` (14), `arc-state-st` (13) | `in_silico_or_synthetic_only` |
| `mouth-dental-gingiva-pdl` | Oral / Mini-Organ — Mouth: Teeth, Gums & Periodontal Ligaments (regen-workbench dental) | `cellgemma-e4b` (17), `luna-epfl` (17), `arc-state-se` (16), `tahoe-x1` (14) | `in_silico_or_synthetic_only` |

## 6. Model-Specific Negative-Control Checklist (From `config/foundation-models.json`)

- **`cellgemma-e4b` (Google CellGemma (google/cellgemma-e4b)):** Non-senescent inflammatory specificity control (GSE164241 gingival periodontitis vs healthy donors); Matched vehicle/DMSO or non-targeting CRISPR sgRNA perturbation baseline; Donor-held-out cross-validation preventing same-donor leakage across Stage 2 ExpressionDecoders; Lineage and cell-identity preservation panel guarding against dedifferentiation or cytotoxicity artifacts
- **`arc-state-st` (Arc Institute State — ST (State Transition)):** Non-targeting CRISPR guide and vehicle/DMSO unperturbed cell-set baselines; Held-out cell-line and primary-donor split verifying generalization beyond cancer cell lines; Non-senescent inflammatory gene-set control (GSE164241) for SASP/senescence readouts
- **`arc-state-se` (Arc Institute State — SE (State Embedding)):** Linear PCA / highly-variable-gene baseline comparator on identical donor-grouped splits; Batch/chemistry confound check (e.g. Cell Ranger / sequencing platform separation); Cross-cohort sign concordance audit (GSE164241 vs GSE173078)
- **`arc-stack` (Arc Institute Stack (arcinstitute/Stack-Large-Aligned)):** Label-shuffled in-context prompt null test verifying genuine conditioning over memorization; Donor-grouped out-of-distribution holdout split; Pseudobulk donor-level regression baseline comparator
- **`tahoe-x1` (Tahoe-x1 (tahoebio/Tahoe-x1: Tx1-70M / Tx1-1B / Tx1-3B)):** Bemis-Murcko scaffold-split holdout compounds preventing analog leakage; DMSO/vehicle perturbation null and general-cytotoxicity vs selective-senolysis comparator; Primary non-transformed human cell-context audit (Tahoe-100M is predominantly cancer cell lines)
- **`luna-epfl` (LUNA — Location reconstrUction using geNerative Ai (mlbio-epfl/LUNA)):** Spatial-coordinate permutation null control; Held-out physical MERFISH/Visium tissue sections verifying neighborhood recovery; Direct histology/imaging requirement — generative spatial reconstruction never substitutes for measured tissue architecture
- **`c2s-scale` (C2S-Scale (vandijklab/cell2sentence: Gemma-2-2B / 27B, Pythia-1b-pt)):** Gene-rank-shuffled cell-sentence null prompt test; Non-senescent inflammatory specificity control (GSE164241 periodontitis vs healthy); Donor-grouped held-out evaluation and prompt-paraphrase stability check
- **`nvidia-openfold3` (NVIDIA BioNeMo NIM OpenFold3 (openfold/openfold3)):** Fetch experimental PDB or AlphaFold DB structure first (regen pdb / regen afdb); Quantitative chain-RMSD and interface-contact check via regen compare-structures; Inactive-ligand or non-interacting-partner decoy check (co-folding is not binding affinity)
- **`nvidia-boltz2` (NVIDIA BioNeMo NIM Boltz-2 (mit/boltz2)):** Independently labeled known-active and known-inactive control ligands (not decoys alone); Native experimental PDB reference pose comparison; Explicit boundary: predicted affinity is not measured IC50, Ki, or Kd
- **`japanfold-openfold3` (JapanFold OpenFold3 (openfold3)):** Fetch experimental PDB or AlphaFold DB structure first; Non-interacting partner sequence control and regen compare-structures RMSD audit; Explicit small-molecule ligand exclusion boundary
- **`omtx-hosted-bio` (OMTX Hosted Bio API (omtx.ai)):** Bemis-Murcko scaffold-split active/inactive ligand controls; PAINS / reactive-aggregator filter verification before ranking; Explicit endpoint contract and data-retention review before any live API submission
