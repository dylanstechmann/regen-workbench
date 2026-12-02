# Thin Hallmarks Assay-Denominator, Negative-Control & Provenance Continuity Audit

> **AI-assisted personal hobby and learning study (`settlement-005`, agent-run
> 2026-12-02).** Structured read-only methodological audit in
> `regen-workbench` covering the four thin non-epigenetic hallmarks
> (`telomere_attrition`, `loss_of_proteostasis`, `disabled_macroautophagy`, and
> `dysbiosis`) plus a read-only grouped-split and provenance-receipt continuity
> audit following retirement of `regen-benchmark-kit`.
> `scientific_review` remains `not_established_by_this_tool`,
> `confirmatory_claim_allowed` remains `false`, `e4_claim_allowed` remains
> `false`, `evidence_level` is `literature_evidence_only`, `evidence_depth` is
> `E1_in_vitro_or_correlative`, and `owner_review_status` remains `pending`.
> `BG-001..015` remain UNRESOLVED, `sustainability` remains `not_assessed`,
> `physical_flight_ready=false`, and `habitability_assessed=false`. No new
> methods package is added to `regen-workbench`, and no clinical, therapeutic,
> anti-aging, wet-lab protocol, or habitation readiness is claimed.

## Scope & Cross-Referenced Pins

This audit accompanies the machine-readable specification in
[`audit.json`](audit.json) (`37,553` bytes, SHA-256
`8b057649f06b0fb33f211011ff07d44627f63d6e0870b4839552e044dba353af`) and
cross-references (read-only, without editing any upstream file or
`tools/data/research-progress.json`):

- `geroscience-compound-atlas/docs/hallmark-evidence-dossiers-2026-12-02/DOSSIERS.json`
  (`69,673` bytes, SHA-256
  `176ec89ebe16a2190119eabb835c6e8f490ffcb0cb2bf0156f07f966050385b2`; `45`
  entries across `11` hallmarks, `0` `E4`, all `owner_review_status: "pending"`)
- `geroscience-compound-atlas/docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json`
  (`54,440` bytes, SHA-256
  `d2621b9854b400d57ba55255b618766867e6048afed89128eaafe4b87dd8b0ee`; `42` live
  NCBI PubMed XML receipts + `PMC4076149`)
- `examples/settlement-005/scenario.json` (`15,581` bytes, SHA-256
  `0be359efe13d7fd471f9e825d8a384507638dda0080895e984ff94ad61611217`)

---

## Part 1 — Assay-Denominator, Negative-Control & Falsification Audit (4 Thin Non-Epigenetic Hallmarks)

### 1. `telomere_attrition` (`regen-workbench:longevity-telomere-assay-denominator-audit`)

- **Assay denominators & measurement uncertainty:**
  - **Southern-blot TRF** vs. **Flow-FISH** vs. **bulk qPCR (`T/S` ratio):**
    Gutierrez-Rodrigues et al. (2014 *PLoS One*, `PMID:25409313`,
    `doi:10.1371/journal.pone.0113747`) benchmarked leukocyte telomere assays
    against TRF, showing Flow-FISH agreed well (`R^2` `0.51`–`0.60`,
    inter-assay CV `9.6%`) whereas bulk qPCR showed modest-to-low TRF
    correlation (`R^2` `0.20`–`0.35`), poor Bland–Altman agreement, higher
    inter-assay CV (`16%`), and only `40%` sensitivity for sub-10th-percentile
    telomeres.
  - **Mean length vs. critically short tail:** Lai, Wright & Shay (2018 *Philos
    Trans R Soc Lond B*, `PMID:29335378`, `doi:10.1098/rstb.2016.0451`) show
    that average/relative telomere methods miss the critically short telomere
    tail (`STELA`, `TeSLA`, `Q-FISH`) that triggers DNA-damage TIFs and
    replicative arrest.
- **Primary confounders & safety/provenance boundaries:**
  - **Leukocyte vs. solid-tissue confounding:** Bulk peripheral-blood telomere
    shifts can reflect granulocyte/lymphocyte or naive-vs-memory T-cell
    composition changes rather than somatic telomere lengthening.
  - **Replicative-senescence vs. oncogenesis tradeoff:** Cross-referencing
    `geroscience-compound-atlas` `DOSSIERS.json`, Bernardes de Jesus et al.
    (2012 *EMBO Mol Med*, `PMID:22585399`, `doi:10.1002/emmm.201200245`,
    `E3_in_vivo_model` candidate) tested wide-tropism viral **AAV9-mTERT** gene
    therapy in 1- and 2-year-old mice with a catalytically inactive TERT
    control (single-lab murine study; laboratory mice carry far longer baseline
    telomeres than humans; NOT Epitalon, NOT an oral small molecule). This sits
    directly beside two primary-source constitutive-mTERT **oncogenesis
    negative controls** (graded `E0` for therapeutic benefit): Artandi et al.
    (2002 *PNAS*, `PMID:12034875`, `doi:10.1073/pnas.112515399`, spontaneous
    mammary carcinomas in aging mice despite ample telomere reserve) and
    Gonzalez-Suarez et al. (2001 *EMBO J*, `PMID:11387197`,
    `doi:10.1093/emboj/20.11.2619`, heightened epidermal tumor susceptibility
    under chemical carcinogenesis in K5-mTERT mice).
  - **Epitalon L57 provenance mismatch:** In `curated_evidence.csv` row 57,
    cited `PMID:14501183` (Anisimov et al. 2003 *Biogerontology*,
    `doi:10.1023/a:1025114230714`) is a female SHR mouse injection study
    containing **zero mention of telomerase, telomere elongation, or human
    fibroblasts** (`verdict: does_not_substantiate`). The likely intended
    single-group in vitro report (Khavinson et al. 2003 *Bull Exp Biol Med*,
    `PMID:12937682`) remains unreplicated and strictly withheld at `E0`.
- **Mandatory negative controls & falsification criteria:**
  - Require catalytically dead TERT controls, sorted leukocyte/tissue-matched
    denominators, blinded TRF/Flow-FISH/TeSLA verification, and full lifetime
    necropsy + carcinogen-challenge tumorigenesis surveillance.
  - **Falsified if:** blood qPCR `T/S` rises disappear after cell-subset
    adjustment or blinded TRF/Flow-FISH checks, critically short telomere tails
    / TIFs do not decline, catalytically inactive TERT replicates the effect,
    or premalignant/neoplastic burden increases.

### 2. `loss_of_proteostasis` (`regen-workbench:longevity-proteostasis-turnover-denominator-audit`)

- **Assay denominators & turnover validity:**
  - **Chaperone / UPR markers (`HSF1`, `HSP70`, `BiP/GRP78`, `XBP1s`, `ATF4`,
    `CHOP`):** Inherently bidirectional — elevated signals can mark adaptive
    proteostasis defense OR unresolved proteotoxic/ER/mitochondrial stress.
  - **Ubiquitin–proteasome system (UPS) throughput:** Static poly-ubiquitin
    accumulation indicates stalled turnover/overload rather than healthy
    proteostasis; intact 26S degron clearance and metabolic pulse-chase / SILAC
    proteome half-life measurements are required alongside soluble-oligomer vs.
    detergent-insoluble aggregate separation.
  - **Translation-quality & eIF5A hypusination -> TFEB axis:** Cross-referencing
    `DOSSIERS.json`, Zhang et al. (2019 *Mol Cell*, `PMID:31474573`,
    `doi:10.1016/j.molcel.2019.08.005`, `E3_in_vivo_model` candidate replacing
    broken row 24 `PMID:33005886`) linked spermidine -> eIF5A hypusination ->
    TFEB translation -> autophagy in aged mouse B cells and ex vivo human B
    cells; Alsaleh et al. (2020 *eLife*, `PMID:33317695`,
    `doi:10.7554/eLife.57950`, `E2_target_engagement` candidate) documented
    ex vivo rescue of isolated aged human T cells and observational RSV vaccine
    correlation (not a randomized human intervention trial).
  - **Monogenic proteinopathy vs. wild-type aging:** Ravikumar et al. (2004
    *Nat Genet*, `PMID:15146184`, `doi:10.1038/ng1362`, `E3_in_vivo_model`
    candidate replacing not-found row 5 `PMID:24095454`) cleared mutant
    huntingtin polyQ aggregates with rapamycin/CCI-779 in flies and transgenic
    HD mice; Spilman et al. (2010 *PLoS One*, `PMID:20376313`,
    `doi:10.1371/journal.pone.0009979`) reduced PDAPP Abeta42 in transgenic AD
    mice while observing **no neuronal autophagy increase in non-transgenic
    controls**. Chronic mTOR inhibition also carries metabolic, immune, and
    male-reproductive trade-offs audited locally in
    `studies/checklist-translation-2026-10-19/rapamycin/REPORT.md`.
- **Mandatory negative controls & falsification criteria:**
  - Require age-matched non-transgenic wild-type comparators, pathway ablation
    controls (`DHPS`/eIF5A, `TFEB`, `ATG`, proteasome specificity), global
    translation-rate controls, and prophylactic vs. late-stage arms.
  - **Falsified if:** aggregate signal drops solely from suppressed global or
    transgene synthesis, effect vanishes in wild-type aged tissues, soluble
    oligomeric toxicity or organ function worsens, or pair-fed/vehicle controls
    reproduce the phenotype.

### 3. `disabled_macroautophagy` (`regen-workbench:longevity-macroautophagy-flux-denominator-audit`)

- **Assay denominators & lysosomal-flux validity:**
  - **Static `LC3-II` / `SQSTM1` (`p62`) accumulation is ambiguous:** Klionsky
    et al. (2021 *Autophagy*, 4th edition, `PMID:33634751`,
    `doi:10.1080/15548627.2020.1797280`, `E1_in_vitro_or_correlative` consensus
    boundary) emphasize that increased `LC3-II` or GFP-LC3 puncta occurs under
    **both** increased autophagosome initiation **and** blocked
    autophagosome–lysosome fusion/degradation.
  - **Required flux clamps:** Validating productive macroautophagic turnover
    requires paired `+/-` lysosomal-turnover clamps (e.g., saturating
    bafilomycin A1, chloroquine, or protease-inhibitor leupeptin/NH4Cl
    clamping), orthogonal tandem-fluorescent (`mRFP/mCherry-GFP-LC3`) or
    `HaloTag-LC3` proteolytic cleavage assays, and multi-gene genetic
    perturbation across distinct pathway steps.
  - **Upstream signaling vs. completed degradation & timing failure boundary:**
    Kim et al. (2011 *Nat Cell Biol*, `PMID:21258367`,
    `doi:10.1038/ncb2152`, `E2_target_engagement`) mapped direct AMPK
    (`Ser317`/`Ser777`) vs. mTOR (`Ser757`) phosphorylation of ULK1 under
    starvation (initiation signaling only, not aged in vivo organ flux).
    Crucially, Majumder et al. (2011 *PLoS One*, `PMID:21980451`,
    `doi:10.1371/journal.pone.0025416`, `E3_in_vivo_model`) established a sharp
    **late-stage failure boundary**: prophylactic rapamycin started at 2 months
    in 3xTg-AD mice induced autophagy and lowered plaques/tangles/cognitive
    deficits, whereas starting at 15 months after pathology was established
    produced **zero benefit**. Meanwhile, Bharath et al. (2020 *Cell Metab*,
    `PMID:32402267`, `doi:10.1016/j.cmet.2020.04.015`, `E2_target_engagement`)
    demonstrated pathway-specificity divergence where mitophagy-specific siRNA
    failed to reproduce the bulk-autophagy siRNA Th17 defect in older human
    CD4+ T cells, and Ravikumar et al. (`PMID:15146184`) supplied an
    autophagy-inhibition reversal control.
- **Mandatory negative controls & falsification criteria:**
  - Require paired `+/-` bafilomycin A1 / lysosomal-clamp differentials,
    lysosomal acidification/proteolytic competence controls, multi-step
    `Atg`-null genetic specificity controls, and aged/late-stage start arms.
  - **Falsified if:** `LC3-II` does not accumulate further under saturating
    bafilomycin A1 clamping, downstream cargo degradation fails to accelerate
    despite ULK1/AMPK/mTOR phosphorylation shifts, phenotypic benefit persists
    in canonical `Atg5`/`Atg7`-null controls, or benefit disappears once
    age-related pathology is present.

### 4. `dysbiosis` (`regen-workbench:longevity-dysbiosis-confounding-denominator-audit`)

- **Assay denominators & experimental confounding:**
  - **Compositional vs. quantitative profiling:** 16S rRNA relative abundance
    sits on a compositional simplex (apparent proportional increases can occur
    purely from falling total microbial load); shotgun metagenomics paired with
    quantitative microbial load normalization (spike-in / flow-cytometry qMP),
    DNA-extraction blanks, and functional metabolite denominators (SCFAs,
    secondary bile acids, amino-acid derivatives) are required.
  - **Independent unit & environmental confounders:** Because cohoused rodents
    are coprophagic (and tank-mates share water), the **cage or tank** — not
    the individual animal — is the independent ecological replicate. Vivarium
    facility drift, dietary fiber/carbohydrate composition, and antibiotic
    pre-conditioning artifacts routinely confound microbiome transfers.
  - **Diversifying beyond a single murine acarbose SCFA edge:** Previously
    `curated_evidence.csv` row 42 anchored `dysbiosis` on one murine acarbose
    SCFA edge. `DOSSIERS.json` adds three independent primary studies with
    explicit model and confounding boundaries:
    - Smith et al. (2017 *eLife*, `PMID:28826469`, `doi:10.7554/eLife.27014`,
      `E3_in_vivo_model`): young-donor microbiota recolonization extended
      lifespan in short-lived African turquoise killifish (*Nothobranchius
      furzeri*), a non-mammalian teleost model with aquatic housing and
      antibiotic pre-treatment confounders.
    - Barcena et al. (2019 *Nat Med*, `PMID:31332389`,
      `doi:10.1038/s41591-019-0504-5`, `E3_in_vivo_model`): wild-type FMT or
      *Akkermansia muciniphila* extended healthspan and lifespan in
      accelerated-progeria mouse models alongside secondary bile-acid shifts
      (accelerated progeria rather than normal wild-type aging; sensitive to
      diet, vivarium, and coprophagy).
    - Wilmanski et al. (2021 *Nat Metab*, `PMID:33619379`,
      `doi:10.1038/s42255-021-00348-0`, `E1_in_vitro_or_correlative`):
      observational association across `>9,000` humans linking gut microbiome
      compositional uniqueness to lower 4-year mortality over ~80 years —
      strictly correlative and confounded by diet, polypharmacy, antibiotics,
      institutionalization, mobility, and reverse causation.
  - **Closed-loop habitat microbiome boundary (`settlement-005`):** Across
    confined and recirculated `settlement-005` sites (`earth-subsurface`,
    `moon-subsurface`, `mars-subsurface`, `earth-underwater`,
    `orbital-station`, `sky-island`, and `comparative_transit_ledger`
    `deep-space-ship`), restricted diets, closed water/air loops, isolation,
    and antimicrobial stewardship alter host-microbiome dynamics. However, zero
    closed-loop habitat microbiome interventions or habitation readiness are
    established (`BG-001..015` UNRESOLVED, `sustainability: not_assessed`,
    `physical_flight_ready=false`, `habitability_assessed=false`).
- **Mandatory negative controls & falsification criteria:**
  - Require cage/tank-level randomization and multi-facility replication,
    sham-antibiotic + autologous/age-matched FMT controls, pair-fed defined
    diets, heat-inactivated or germ-free comparators, and qMP load controls.
  - **Falsified if:** effect vanishes at the cage/tank replication unit or
    across vivaria, is reproduced by antibiotics/autologous FMT/pair-feeding
    alone, disappears under absolute microbial load normalization, or collapses
    in human cohorts after adjusting for baseline frailty, diet, and
    medications.

---

## Part 2 — Read-Only Grouped-Split & Provenance Receipt Continuity Audit

Following retirement of `regen-benchmark-kit` between `settlement-004` and
`settlement-005` (recorded read-only in `examples/settlement-005/scenario.json`
under `retired_repos`: `examples/settlement-004/contributions/regen-benchmark-kit.json`,
`6,399` bytes, SHA-256
`8d6a4569e6ba2920aae448b6cbd07e8c84f9631263a8b33e09bd08d21ec0b65a`),
`regen-workbench` intentionally adds **no** methods or ML training package
(`methods_package_added_to_regen_workbench: false`, honoring `AGENTS.md`).
Instead, leakage-safe grouped evaluation and SHA-256 provenance continuity are
upheld across three active `settlement-005` repositories:

| Active Repository | Continuity Components | Guarantees Upheld | Explicit Boundary |
| --- | --- | --- | --- |
| `regen-workbench` | `tools/frozen_evaluation.py` (`62,339` B), `tools/verify_dossier.py` (`40,356` B), `studies/frozen-evaluation-example/`, `studies/senescence-endothelial-challenge/` | Append-only `plan_freeze`, hash-chained `holdout_access` ledger, mechanical `final_test_not_in_training` leakage binding (`bound_prospective`, `bound_retrospective`, `bound_development_audit`, `holdout_compromised`), strict `scientific_review: not_established_by_this_tool` and `confirmatory_claim_allowed: false` caps. | Reads and hashes bytes handed to it; unauthenticated Desk clock and self-reported actors; hosts no methods package. |
| `base-editing-evidence` | `coverage-audit` (`src/baseevidence/coverage_audit.py`, `baseevidence-coverage-audit/1`), `verify-receipts` (`src/baseevidence/receipts.py`, `baseevidence-receipt-verification/1`), `export-desk-receipt` (`src/baseevidence/plant_addendum.py`, `baseevidence-desk-receipt/1`) | Elevated portfolio descriptive denominator and provenance-receipt anchor across `23` studies / `54` observations (`27` recorded, `27` explicitly undocumented as `null`, never zero), `20/20` Europe PMC receipts with strict duplicate-key rejection, `outcome-domain-rollup/1` pin `0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d`. | `descriptive_only: true`, `confirmatory_claim_allowed: false`, `risk_of_bias_score_emitted: false`; structural provenance only. |
| `geroscience-compound-atlas` | `src/bench/data.py` (Bemis–Murcko scaffolds), `src/bench/neighborhood_report.py` (`_validate_scaffold_partition`), `docs/hallmark-evidence-dossiers-2026-12-02/FETCH_RECEIPTS.json` (`42` PubMed XML receipts + `PMC4076149`) | Rejects any train/val/test scaffold overlap (`_validate_scaffold_partition` raises `ValueError` on leakage) and SHA-256 pins every live HTTP-200 NCBI XML receipt behind the `45`-entry primary-source dossier study while keeping `curated_evidence.csv` unmodified at `E0`. | Scaffold models emit uncalibrated surrogate scores only; all `45` dossier entries remain `owner_review_status: "pending"`. |

**Unreplaced scope:** Retiring `regen-benchmark-kit` removes a standalone
generic tabular/imaging scikit-learn regression runner. Consistent with
`AGENTS.md`, `regen-workbench` remains the orchestration desk and read-only
study/receipt validator; any future general ML benchmark runner belongs in a
separate sibling methods repository whose receipts bind back into
`tools/frozen_evaluation.py`.
