# Epigenetic Chromatin, Lineage-Identity & Full-Necropsy Safety Denominators Audit

> **AI-assisted personal hobby and learning study (`settlement-006` Phase 2.1,
> agent-run 2026-12-02).** Pure-stdlib methodological and safety-denominator
> audit establishing the non-clock evidentiary bar for `epigenetic_alterations`
> in `regen-workbench`. **Epigenetic clocks ≠ functional rejuvenation.**
> `epigenetic_alterations` remains strictly locked at
> `E1_in_vitro_or_correlative` (`thin_evidence_flag = true`), with
> `evidence_level = "literature_evidence_only"`,
> `scientific_review = "not_established_by_this_tool"`,
> `confirmatory_claim_allowed = false`, `e4_claim_allowed = false`, and
> `owner_review_status = "pending"`. `BG-001..015` remain UNRESOLVED,
> `sustainability` remains `not_assessed`, `physical_flight_ready = false`, and
> `habitability_assessed = false`. Zero clinical, therapeutic, anti-aging,
> reprogramming, or wet-lab protocol readiness is claimed.

## Scope & Pinned Local Context

This report accompanies [`audit.json`](audit.json) (`17,077` bytes, SHA-256
`1573cdbc5e0bc68ed1efdff27b340b276182c833b44847b15da2b0dcf444ce16`, emitted and
checked deterministically by [`audit_epigenetic_safety.py`](audit_epigenetic_safety.py))
and pins seven existing local repository artifacts without modifying any prior
study or `tools/data/research-progress.json`.

In `regen-workbench`'s local `GSE165177` (Gill et al. 2022 MPTR fibroblast
RNA-seq) and `GSE113957` (Fleischer et al. 2018 normal adult fibroblast
reference) reanalyses
([`AGING_REPROGRAMMING_PAIRED_ANALYSIS.md`](../aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md)
and
[`BROAD_AGE_STATE_CHALLENGE.md`](../aging-state-2026-10-11/BROAD_AGE_STATE_CHALLENGE.md)),
matched day-13 post-withdrawal successful fibroblasts (`n = 2` donor lines O2/O3)
showed:

- `+1.65 log2-RPM` median four-collagen transcript elevation (`COL1A1`,
  `COL1A2`, `COL4A1`, `COL4A2`), **yet**
- only `+0.096 log2-RPM` broad adult age-opposing score across `183` mapped
  age-associated genes (`51.4%` opposite age direction — near an even split),
- **`+1.76 log2-RPM`** median rise in the compact pluripotency/dedifferentiation
  panel (driven mainly by `POU5F1` and `SOX2`, where bulk data cannot separate
  exogenous vector from endogenous reactivation),
- `-0.11 log2-RPM` on the fibroblast-lineage matrix panel, `-1.05` cell cycle,
  and `+0.38` p53/DNA-damage response.

This empirical tension demonstrates why narrow marker shifts or DNA methylation
clock scores cannot establish safe or functional epigenetic rejuvenation.

## Portfolio Literature Safety & Clock Boundaries

| Source | Identifier | Portfolio Cap | Role & Explicit Limit |
| --- | --- | --- | --- |
| **Abad et al. (2013), *Nature*** | `PMID:24025773` | `E0_hypothesis_or_slogan` | **Mandatory teratoma safety negative control.** Demonstrated in vivo OSKM dedifferentiation and lethal multilineage teratomas across multiple organs in reprogrammable mice. Permanently enforces full-necropsy teratoma/dysplasia denominators. |
| **Ocampo et al. (2016), *Cell*** | `PMID:27984723` | `E1_in_vitro_or_correlative` | **Abstract-only & progeria-context boundary.** Mouse-only cyclic short-term OSKM (`2d on / 5d off`) primarily assessed for lifespan in accelerated-progeria (`LAKI`) mice with separate injury/histology readouts in aged wild-type mice; full reprogramming erases cell identity. Abstract-only portfolio status and progeria-model scope bar any upgrade without full-text verification and wild-type necropsy denominators. |
| Horvath (2013), *Genome Biol* | `PMID:24138928` | `E1_in_vitro_or_correlative` | Correlational pan-tissue DNA methylation age predictor; clock deceleration never proves causal restoration of organ function. |
| Sturm et al. (2019) | `PMC6691995` | `E1_in_vitro_or_correlative` | Primary human fibroblast replicative passaging methylation dynamics in vitro; no organismal rejuvenation established. |
| Bell et al. (2019), *Genome Biol* | `PMID:31767039` | `E1_in_vitro_or_correlative` | Methodological review documenting cell-composition confounding and interpretability limits of methylation clocks. |
| Kabacik et al. (2022), *Nat Aging* | `PMID:37034474` | `E1_in_vitro_or_correlative` | Demonstrates mechanistic dissociation between epigenetic clock aging, cellular senescence, telomere attrition, and genomic instability. |
| Ying et al. (2024), *Nat Aging* | `PMID:38243142` | `E1_in_vitro_or_correlative` | DamAge / AdaptAge separation showing raw CpG clock shifts conflate adaptive stress responses with damage reversal. |
| Fahy et al. (2019), *Aging Cell* (TRIIM) | `PMID:31496122` | `E1_in_vitro_or_correlative` | Uncontrolled `n = 9` single-arm multi-agent pilot (`rhGH + DHEA + metformin`) lacking placebo randomization, blinded functional endpoints, or safety power. |

## Four Mandatory Non-Clock Evidentiary Pillars

### 1. Chromatin Accessibility (`ATAC-seq` / `snATAC-seq`) & Heterochromatin Integrity

- **Required denominators:** Independent biological donors/animals per arm
  (never pseudoreplicating nuclei or libraries as `n`); per-cell-type
  `snATAC-seq` / sorted-population `ATAC-seq` QC (`TSS` enrichment, `FRiP`,
  nucleosomal fragment periodicity, mitochondrial fraction); somatic
  lineage-enhancer accessibility preserved vs. pluripotency-enhancer opening
  (`POU5F1`, `SOX2`, `NANOG`); and constitutive heterochromatin / repeat-element
  silencing (`H3K9me3`, `H3K27me3`, lamin-associated domains, `LINE-1`/`ERV`
  derepression rates).
- **Mandatory negative controls:** Same-batch mock-vector/vehicle chromatin
  libraries, matched cell-type stratification or deconvolution, and
  failed-reprogramming or catalytically inactive factor comparators.
- **Falsified if:** Chromatin shift vanishes under donor-level aggregation or
  cell-composition adjustment, accessibility concentrates in pluripotency or
  retrotransposon loci while somatic enhancers close, or heterochromatin
  destabilizes after factor withdrawal.

### 2. Cell-Identity Retention Markers & Somatic Lineage Fidelity

- **Required denominators:** Single-cell fraction retaining canonical somatic
  lineage TFs and functional effectors; explicit separation of exogenous vector
  transcripts vs. endogenous `POU5F1`/`SOX2`/`NANOG`/`LIN28A` reactivation;
  fraction of cells entering dedifferentiated or off-lineage clusters across
  independent donor lines; and genomic integrity / clonal selection denominators
  (karyotype, CNV/aneuploidy, `TP53`-mutant clone expansion).
- **Mandatory negative controls:** Donor-, experiment-, and duration-matched
  mock-transduced controls, factor-exposed failed-reprogramming internal
  controls (as in `GSE165177`), and independent untreated somatic reference
  atlases.
- **Falsified if:** Endogenous pluripotency markers remain elevated
  post-withdrawal, somatic identity markers drop across independent donors,
  teratoma-like progenitor clusters emerge, or `TP53`-mutant / aneuploid clones
  expand preferentially.

### 3. Full-Necropsy Teratoma, Dysplasia & Tumorigenesis Incidence Denominators

- **Required denominators:** Complete intention-to-treat cohort accounting
  (`n_enrolled`, `n_dosed`, `n_surviving_to_scheduled_sacrifice`,
  `n_early_deaths`, `n_necropsied`, `n_excluded` with zero silent censoring);
  blinded multi-organ histopathology incidence tables (teratoma, dysplasia,
  metaplasia, hyperplasia, malignancy across liver, kidney, pancreas, gut, lung,
  skin, brain, hematopoietic tissues); sex- and strain-stratified wild-type aged
  cohorts kept strictly separate from accelerated-progeria (`LAKI`/`HGPS`)
  models; and explicit induction-window safety margins.
- **Mandatory negative controls:** Continuous/high-dose OSKM positive-hazard
  control or explicit **Abad et al. (2013, `PMID:24025773`)** benchmark
  reference validating histopathology sensitivity; age- and sex-matched
  wild-type vehicle/doxycycline-only cohorts followed to natural death or
  late-life necropsy; and blinded veterinary pathology scoring on a
  pre-registered tissue grid.
- **Falsified if:** Any rise in teratoma, dysplasia, metaplasia, or tissue
  architecture disruption occurs vs. vehicle/doxycycline controls, early deaths
  are dropped from denominators, or safety rests solely on short-term sacrifice
  or accelerated-progeria models (the **Ocampo 2016** scope limit).

### 4. Post-Withdrawal Functional Durability & Physiological Endpoints

- **Required denominators:** Declared post-withdrawal washout intervals
  (multi-week in vitro; multi-month longitudinal in vivo), prespecified
  organ-specific physiological function endpoints measured independently of
  epigenetic clocks, longitudinal trajectories across `>= 2` post-withdrawal
  timepoints per independent unit, and explicit attrition/rebound counts.
- **Mandatory negative controls:** Untreated age-matched baseline and
  mock-withdrawal vehicle arms at matched intervals, young physiological
  reference comparators, and doxycycline/delivery-vector-only arms.
- **Falsified if:** Functional shifts vanish after factor withdrawal or match
  doxycycline/vector-only controls, methylation clocks decrease while organ
  function stays flat or worsens, or repeated cycling triggers cumulative
  dysplasia or stem-cell exhaustion.

## Lock Status & Virtual-Cell Boundary

- **`epigenetic_alterations` stays locked at `E1_in_vitro_or_correlative`
  (`thin_evidence_flag = true`, `owner_review_status = "pending"`).**
- Virtual-cell foundation models cataloged in `config/foundation-models.json`
  (e.g., `cellgemma-e4b`, `arc-state-st`, `arc-stack`, `c2s-scale`) operate
  strictly at `in_silico_or_synthetic_only` and never satisfy any of the four
  empirical denominator pillars above or inflate empirical hallmark depth.
- Any future upgrade consideration requires all four empirical pillars,
  full-text verification of primary studies, and explicit human owner S3
  adjudication via `examples/settlement-006/owner-s3-worksheet.json`
  (`agent_self_sign_forbidden = true`).

## Reproducibility

```bash
python3 -B studies/epigenetic-chromatin-safety-denominators-2026-12-02/audit_epigenetic_safety.py --check
```
