# Colab Compute Wave 1: Open-Weight OpenFold3 (`0.5.1`) and Boltz-2 (`2.2.1`) Complex Folding & Control Calibration

> **Framing & Epistemic Boundary:** Personal hobby and learning research
> workbench study executed by an AI coding agent on 2026-12-28 UTC using
> strictly permissive open-weight models (`OpenFold3 0.5.1`, Apache-2.0 /
> OpenBind-0; `Boltz-2 2.2.1`, MIT) on public PDB/UniProt sequences and public
> PubChem SMILES only. All structural coordinates, confidence scores, and
> Boltz-2 affinity outputs are strictly `in_silico_or_synthetic_only`
> (`confirmatory_claim_allowed: false`,
> `clinical_or_cosmetic_intervention_authorized: false`,
> `scientific_review: not_established_by_this_tool`). Predicted affinities are
> in-silico surrogate scores, never measured IC50, Ki, or Kd values, and do not
> establish binding, efficacy, safety, or biological confirmation.

## Summary & Scope

This study executes **Colab GPU Wave 1** (opt-in Colab ADC dispatch tooling/docs
plus open-weight `OpenFold3` and `Boltz-2` complex-folding benchmarks) via the
opt-in local CLI wrapper [`tools/colab_dispatch.py`](../../tools/colab_dispatch.py)
(`colab --auth adc`, `COLAB_CLI_PUBLIC_API=0`), which remains strictly manual
and is never exposed through `tools/regen_mcp.py` or Research Desk.

- **Rule #1 compliance:** No solved wild-type monomers were folded except the
  explicit `1UBQ` control replication against the 2026-10-03 baselines in
  [`DOCKING.md`](../../DOCKING.md). All other targets are multi-chain complexes,
  protein–ligand crystal benchmarks, or non-crystallized complex hypotheses.
- **Checkpoint integrity verified before loading weights:**
  `of3-ob-2025-06-30-174k.pt` downloaded over HTTPS from the OpenFold RODA S3
  bucket matched both expected byte size (`2,287,872,989` B) and SHA-256
  (`bd43301c011d5f87580d3e8b548658869433e4488399feb03035ba248f8e29e4`) before
  pickle-backed weights were loaded. Boltz-2 downloaded MIT weights
  `boltz2_conf.ckpt` (`090e82ac...`) and `boltz2_aff.ckpt` (`dcc5cd37...`),
  hashed and recorded in [`wave1_scorecard.json`](wave1_scorecard.json).
- **Hardware & capacity observation (transparent fallback):** During the
  2026-12-28 03:21–03:38 UTC window, Colab returned HTTP 503 capacity errors for
  `A100 --high-mem`, `A100`, `H100`, `G4`, and `L4` (`0.00 CU` charged).
  `T4 --high-mem` (`Tesla T4`, `15,360 MiB VRAM`, `51.0 GiB RAM`, `235.6 GiB`
  disk, `~2.17 CU/hr`) allocated cleanly and ran all 12 OpenFold3 `0.5.1`
  targets (`low_mem` + `32-true` adaptive runner YAML for Turing `sm_75`) and
  all 12 Boltz-2 `2.2.1` structural targets + 12-compound BCL-xL affinity panel
  (`--no_kernels` in an isolated `uv` Python `3.12.3` venv on Colab's Python
  `3.13.18` VM) with zero OOMs.
- **Total Wave 1 CU spend:** **`4.14 CU`** net (`2204.06 -> 2199.92 CU`, well
  below the `80.0 CU` Wave 1 hard ceiling). Every allocated session was stopped
  via named `stop -s <session>` (never `stop --all`) with `sessions` verified
  empty afterward.
- **Real interoperability fix uncovered:** OpenFold3 `0.5.1` (`biotite 2.0.0`)
  emits valid mmCIF files without the optional `_atom_site.occupancy` column,
  causing Biopython's `MMCIFParser` to raise `KeyError: '_atom_site.occupancy'`.
  [`tools/structure_compare.py`](../../tools/structure_compare.py) was updated
  to inject a default in-memory occupancy (`1.00`) on fallback without altering
  on-disk `.cif` files or their SHA-256 digests.

## 1. Control Replication vs 2026-10-03 OpenFold3 Baselines (`1UBQ` and `1YCR`)

All `1YCR` comparisons use `min_coverage=0.75` and `min_identity=1.0` against
experimental `RCSB 1YCR` (matching the 2026-10-03 benchmark settings in
[`DOCKING.md`](../../DOCKING.md)).

| Target | Model & MSA Mode | Receptor/Monomer Cα RMSD (Å) | Partner Pose Cα RMSD (Å) | 8 Å Contacts Recovered | ipTM |
|---|---|---:|---:|---:|---:|
| `1UBQ` | 2026-10-03 JapanFold OpenFold3 (MSA 9656) | `1.0889` | — | — | — |
| `1UBQ` | 2026-10-03 NVIDIA OpenFold3 (query-only) | `0.9860` | — | — | — |
| `1UBQ` | Colab `OpenFold3 0.5.1` (`no-msa`) | `2.3535` | — | — | — |
| `1UBQ` | Colab `OpenFold3 0.5.1` (`msa`) | `2.1436` | — | — | — |
| `1UBQ` | Colab `Boltz-2 2.2.1` (`no-msa`) | `1.5461` | — | — | — |
| `1UBQ` | Colab `Boltz-2 2.2.1` (`msa`) | `1.3185` | — | — | — |
| `1YCR` | 2026-10-03 JapanFold OpenFold3 (MSA 1202) | `0.7348` | `1.7000` | `19/28` | `0.7979` |
| `1YCR` | 2026-10-03 NVIDIA OpenFold3 (query-only) | `8.0160` | `26.0104` | `1/28` | `0.1351` |
| `1YCR` | Colab `OpenFold3 0.5.1` (`no-msa`) | `6.6718` | `21.0959` | `0/28` | `0.3672` |
| `1YCR` | Colab `OpenFold3 0.5.1` (`msa`) | `0.7956` | `4.1511` | `18/28` | `0.7612` |
| `1YCR` | Colab `Boltz-2 2.2.1` (`no-msa`) | `0.9807` | `3.6072` | `16/28` | `0.8938` |
| `1YCR` | Colab `Boltz-2 2.2.1` (`msa`) | `0.7355` | `3.9613` | `17/28` | `0.9616` |

- **Observation:** Within the same local `OpenFold3 0.5.1` checkpoint, omitting
  MSA collapses `1YCR` (`6.67 Å` receptor / `21.10 Å` partner pose / `0/28`
  contacts / `ipTM 0.367`), while enabling the public ColabFold MSA server
  restores receptor geometry (`0.80 Å`), `18/28` contacts, and `ipTM 0.761` —
  closely echoing the 2026-10-03 NVIDIA vs JapanFold split. `Boltz-2 2.2.1`
  placed `1YCR` accurately even without MSA (`0.98 Å` receptor / `3.61 Å` pose /
  `16/28` contacts); because `1UBQ` and `1YCR` are decades-old PDB structures
  within model training cutoffs, this is an operational MSA-sensitivity check
  rather than a blind accuracy claim.

## 2. Dental-Regeneration & Senolytic Complex Benchmarks

### 2A. Reference-Backed Crystal Complexes (`structure_compare.py` + In-Place Receptor-Frame Ligand RMSD)

| Target (PDB) | Track | `OpenFold3 0.5.1` Receptor Cα (Å) | `OpenFold3 0.5.1` Partner / Ligand RMSD (Å) | `OpenFold3` ipTM | `Boltz-2 2.2.1` Receptor Cα (Å) | `Boltz-2 2.2.1` Partner / Ligand RMSD (Å) | `Boltz-2` ipTM |
|---|---|---:|---:|---:|---:|---:|---:|
| `1REW` BMP-2 + BMPR-IA (4-chain, 498 aa) | Dental BMP | `0.3573` | `0.8354` (sym chain D; `33/36` contacts)* | `0.7899` | `0.3763` | `0.5255` (chain C; `32/36` contacts) | `0.9357` |
| `1YET` HSP90 + Geldanamycin (`GDM`) | Senolytic target | `2.2263` | `0.5893` sym / `0.5893` name | `0.9686` | `1.2036` | `0.5797` sym / `0.5797` name | `0.9897` |
| `2YXJ` BCL-xL + ABT-737 (`N3C`) | Senolytic target | `0.3770` | `1.3471` sym / `1.7306` name | `0.9261` | `0.5240` | `0.4282` sym / `1.1014` name | `0.9858` |
| `3ZLR` BCL-xL + WEHI-539 (`X0B`) | Senolytic target | `1.4741` | `1.1233` sym / `1.4128` name | `0.9485` | `1.0486` | `0.8004` sym / `0.9252` name | `0.9903` |
| `4QVX` BCL-xL + A-1155463 (`3CQ`) | Senolytic target | `0.5869` | `1.6662` sym / `1.6903` name | `0.9339` | `0.3489` | `0.4872` sym / `0.6929` name | `0.9832` |
| `4QNQ` BCL-xL + Navitoclax (`1XJ`) | Senolytic target | `1.1386` | `2.4684` sym / `2.7212` name | `0.9141` | `1.5103` | `0.9552` sym / `1.0248` name | `0.9859` |

\* For the symmetric `1REW` BMP-2 homodimer (`A,B`) + 2×BMPR-IA (`C,D`),
`OpenFold3 0.5.1` placed the symmetry-equivalent BMPR-IA partner on chain `D`
(`0.8354 Å`, `33/36` contacts; naive `(A,C)` without symmetry matching was
`49.96 Å`, `0/36`). `1REW` comparisons use `min_coverage=0.60` because the
crystal structure resolves `86/135` (`63.7%`) of BMPR-IA chain `C`. Ligand
RMSDs are heavy-atom, receptor-frame in-place distances without ligand
superposition. Because all six crystal entries (`1REW`, `1YET`, `2YXJ`, `3ZLR`,
`4QVX`, `4QNQ`) pre-date both models' PDB training cutoffs, sub-2.5 Å pose
agreement reflects pipeline verification on known complexes, not blind
out-of-distribution generalization.

### 2B. Exploratory Non-Crystallized Complex Hypotheses (Cross-Model Falsification Check)

| Target (`exploratory_no_pdb_reference: true`) | `OpenFold3 0.5.1` ipTM | `Boltz-2 2.2.1` ipTM | Cross-Model Partner Pose RMSD (`Boltz-2` vs `OpenFold3`) | Interpretation |
|---|---:|---:|---:|---|
| `usag1_bmp2_exploratory` (human USAG-1/SOSTDC1 `Q6X4U4` 24–206 + BMP-2 homodimer `P12643` 283–396 × 2) | `0.3986` (`A,C`=0.094, `B,C`=0.111; BMP-2 dimer `A,B`=0.832) | `0.4004` | `55.57 Å` (`0/24` contacts) | Low interface confidence and severe cross-model divergence; single-sample co-folding does **not** establish a USAG-1:BMP-2 binding mode. |
| `foxo4_p53_exploratory` (human FOXO4 FH `P98177` 86–205 + p53 TAD2 `P04637` 35–65) | `0.1675` | `0.4944` | `23.95 Å` (`3/34` contacts) | Low confidence and wide divergence on the intrinsically disordered p53 TAD2 peptide; static co-folding does **not** resolve this interface. |

## 3. BCL-xL (`Q07817` 1–209) 12-Compound Boltz-2 Affinity-Surrogate Control Calibration

All 12 compounds were run with `Boltz-2 2.2.1` (`seed=42`,
`diffusion_samples=1`, `diffusion_samples_affinity=1`) sharing the exact same
pre-fetched BCL-xL MSA (`sha256: 63f464d4...`). Inactive controls were chosen as
published **selective MCL-1 BH3-mimetic inhibitors** with experimental BCL-xL
`Ki/IC50 > 10 µM` (matched drug-like BH3-mimetic chemical space rather than
trivial low-MW decoys). Candidates (`venetoclax`, `fisetin`) were excluded from
primary control metrics by `tools/docking_benchmark.py`.

| Compound | Role | Primary Assay Label Source | `affinity_probability_binary` (↑) | `affinity_pred_value` (↓) | `ipTM` (↑) |
|---|---|---|---:|---:|---:|
| `a1155463` | `active_control` | Tao et al. 2014 (`Ki < 0.01 nM`) | `0.9924` | `-3.3539` | `0.9837` |
| `wehi539` | `active_control` | Lessene et al. 2013 (`IC50 = 1.1 nM`) | `0.9796` | `-3.1116` | `0.9888` |
| `a1331852` | `active_control` | Leverson et al. 2015 (`Ki < 0.01 nM`) | `0.9896` | `-3.1050` | `0.9895` |
| `navitoclax` | `active_control` | Tse et al. 2008 (`Ki <= 0.5 nM`) | `0.9329` | `-2.3092` | `0.9853` |
| `abt737` | `active_control` | Oltersdorf et al. 2005 (`Ki <= 1 nM`) | `0.9642` | `-2.2374` | `0.9823` |
| `venetoclax` | `candidate` | Souers et al. 2013 (BCL-2-selective; BCL-xL `Ki ~ 48 nM`) | `0.9512` | `-2.2096` | `0.9797` |
| `vu661013` | `inactive_control` | Ramsey et al. 2018 (MCL-1-selective; BCL-xL `Ki > 40 µM`) | `0.3919` | `-0.9164` | `0.8951` |
| `s63845` | `inactive_control` | Kotschy et al. 2016 (MCL-1-selective; BCL-xL `Ki > 10 µM`) | `0.1183` | `-0.2655` | `0.8368` |
| `azd5991` | `inactive_control` | Tron et al. 2018 (MCL-1-selective; BCL-xL `Ki > 10 µM`) | `0.5686` | `-0.2137` | `0.9557` |
| `mim1` | `inactive_control` | Cohen et al. 2012 (MCL-1-selective; BCL-xL `IC50 > 50 µM`) | `0.3928` | `+0.5998` | `0.8614` |
| `umi77` | `inactive_control` | Abulwerdi et al. 2014 (MCL-1-selective; BCL-xL `Ki = 32.99 µM`) | `0.5096` | `+0.9259` | `0.9192` |
| `fisetin` | `candidate` | `projects/senolytic-likeness-screen/reference_compounds.tsv` | `0.4582` | `+1.8037` | `0.9354` |

**`tools/docking_benchmark.py` descriptive metrics (`5 active_control` vs `5 inactive_control`, `2 candidate` excluded):**
- `boltz2_affinity_probability_binary` (`higher`): descriptive `ROC AUC = 1.0000`, `small_control_set_warning: true`.
- `boltz2_affinity_pred_value` (`lower`): descriptive `ROC AUC = 1.0000`, `small_control_set_warning: true`.
- `boltz2_complex_iptm` (`higher`): descriptive `ROC AUC = 1.0000`, `small_control_set_warning: true`, but `ipTM` compressed inactive controls up to `0.9557` (`azd5991`) and `fisetin` to `0.9354`, showing why structure confidence alone should not be mistaken for binding selectivity.
- **Stereochemistry caveat:** The 12-compound BCL-xL affinity panel used
  PubChem `ConnectivitySMILES` (`regen pubchem`), which omits explicit
  `@`/`@@` stereocenters on chiral ligands (`navitoclax`, `abt737`, `s63845`,
  `vu661013`), whereas the five PDB crystal co-folding benchmarks in Section 2A
  used exact stereochemical PDB CCD codes (`GDM`, `N3C`, `X0B`, `3CQ`, `1XJ`).
  Future prospective affinity panels should pin explicit isomeric SMILES.
- **Important selectivity-cliff caveat:** On the closely related acylsulfonamide
  candidate `venetoclax` (experimentally ~100-fold weaker on BCL-xL than
  `navitoclax`, `Ki ~ 48 nM` vs `<= 0.5 nM`), Boltz-2's `affinity_pred_value`
  (`-2.2096`) differed from `navitoclax` (`-2.3092`) by only `0.10` log10 units
  rather than `~2` log10 units, and `affinity_probability_binary` ranked
  `venetoclax` (`0.9512`) slightly above `navitoclax` (`0.9329`). In addition,
  `N=5` controls per class is too small for statistical confidence intervals,
  and public BCL-xL inhibitors appear in Boltz-2's training distribution. These
  surrogate values must never be treated as measured IC50, Ki, or Kd.

## 4. Colab Session & Compute-Unit Audit

| Session | Requested GPU | Outcome | Wall Time | Start CU | End CU | CU Delta | Stopped & Clear |
|---|---|---|---:|---:|---:|---:|---|
| `regen-w1-t4-smoke` | `T4 --high-mem` | `succeeded` | `25.0 s` | `2204.06` | `2204.06` | `0.00` | Yes |
| `regen-w1-of3-a100` (×2), `h100`, `g4`, `l4` | `A100`/`H100`/`G4`/`L4` | `failed` (HTTP 503 capacity) | `~195 s` ea | `2204.06` | — | `0.00` | N/A (not created) |
| `regen-w1-of3-t4` | `T4 --high-mem` | `succeeded` (12 OpenFold3 targets) | `1798.2 s` | `2204.06` | `2203.07` | `0.99` | Yes |
| `regen-w1-boltz2-t4` | `T4 --high-mem` | `failed` (45-min local cap; split into structural + affinity batches) | `2721.0 s` | `2203.07` | `2201.59` | `1.48` | Yes |
| `regen-w1-boltz2-struct` | `T4 --high-mem` | `succeeded` (12 Boltz-2 + OF3 evals) | `992.9 s` | `2201.41` | `2200.90` | `0.51` | Yes |
| `regen-w1-boltz2-aff` | `T4 --high-mem` | `failed` (cold probe timeout; probe hardened) | `130.5 s` | `2200.90` | `2200.90` | `0.00` | Yes |
| `regen-w1-boltz2-aff2` | `T4 --high-mem` | `succeeded` (12-compound BCL-xL panel) | `1657.8 s` | `2200.82` | `2199.92` | `0.90` | Yes |

- **Net pool CU delta (`2204.06 -> 2199.92`, including delayed settlement):** **`4.14 CU`** out of the **`80.0 CU`** hard ceiling.
- **Raw artifacts:** Stored locally under gitignored `data/structures/colab-wave1-*/` with all 7 list-shaped `manifest.json` files verified locally by both `tools/colab_dispatch.py` and `tools/structure_compare.py`.

## Files in This Study Directory

- [`targets_manifest.json`](targets_manifest.json) — Curated public PDB/UniProt sequences, CCD codes, PubChem CIDs/SMILES, and primary assay citations.
- [`smoke_t4.py`](smoke_t4.py) — Lightweight T4 GPU telemetry smoke script.
- [`run_openfold3_colab.py`](run_openfold3_colab.py) — Reproducible OpenFold3 `0.5.1` Colab batch script with fail-closed checkpoint SHA-256 verification.
- [`run_boltz2_colab.py`](run_boltz2_colab.py) — Reproducible Boltz-2 `2.2.1` structural benchmark & OpenFold3 evaluation script.
- [`run_boltz2_affinity_colab.py`](run_boltz2_affinity_colab.py) — Reproducible Boltz-2 `2.2.1` 12-compound BCL-xL affinity-surrogate control panel script.
- [`build_scorecard.py`](build_scorecard.py) — Local pure-stdlib manifest verifier, `docking_benchmark.py` runner, and scorecard generator.
- [`wave1_scorecard.json`](wave1_scorecard.json) — Machine-readable verification scorecard, SHA-256 receipts, CU audit, and `docking_benchmark.py` outputs.

## Reproducing This Study

Run from a host/workspace shell with `colab --auth adc` and Google ADC
configured (never inside the unauthenticated `workbench`/`mcp` containers):

1. **Check the shared single-GPU pool (0 CU):**
   ```bash
   python3 tools/colab_dispatch.py preflight
   ```
2. **Fetch and archive the 8 public PDB mmCIF references** (`1ubq`, `1ycr`,
   `1rew`, `1yet`, `2yxj`, `3zlr`, `4qvx`, `4qnq`) into
   `data/structures/colab-wave1-refs/pdb_refs.tar.gz` using **lowercase
   archive-root member names** (`pdb-<id>.cif`, no subdirectory prefix)
   matching `targets_manifest.json` (`python3 tools/regen.py pdb <ID>` — or
   `docker compose exec workbench regen pdb <ID>` — writes
   `data/structures/pdb-<id>_<ns>.cif`; strip the timestamp suffix when
   archiving):
   ```bash
   mkdir -p data/structures/colab-wave1-refs/pdb_refs
   for id in 1ubq 1ycr 1rew 1yet 2yxj 3zlr 4qvx 4qnq; do
     python3 tools/regen.py pdb "$id"
     latest=$(ls -1t data/structures/pdb-${id}_*.cif | head -n 1)
     cp "$latest" "data/structures/colab-wave1-refs/pdb_refs/pdb-${id}.cif"
   done
   tar -czf data/structures/colab-wave1-refs/pdb_refs.tar.gz \
     -C data/structures/colab-wave1-refs/pdb_refs .
   ```
3. **Run the T4 smoke and OpenFold3 `0.5.1` structural batch:**
   ```bash
   python3 tools/colab_dispatch.py run -s regen-w1-t4-smoke --gpu T4 --high-mem \
     --script studies/colab-wave1-complex-folding-2026-12-27/smoke_t4.py \
     --download /content/t4_smoke_result.json:t4_smoke_result.json \
     --out data/structures/colab-wave1-t4-smoke

   python3 tools/colab_dispatch.py run -s regen-w1-of3-t4 --gpu T4 --high-mem \
     --script studies/colab-wave1-complex-folding-2026-12-27/run_openfold3_colab.py \
     --upload studies/colab-wave1-complex-folding-2026-12-27/targets_manifest.json:/content/targets_manifest.json \
     --upload tools/structure_compare.py:/content/structure_compare.py \
     --upload data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz \
     --download /content/of3_wave1_summary.json:of3_wave1_summary.json \
     --download /content/of3_wave1_results.tar.gz:of3_wave1_results.tar.gz \
     --out data/structures/colab-wave1-openfold3-t4
   ```
4. **Extract the OpenFold3 bundle, archive its 12 `.cif` predictions for cross-model comparison, and run Boltz-2 `2.2.1` (structural + BCL-xL affinity panel):**
   ```bash
   mkdir -p data/structures/colab-wave1-openfold3-t4/bundle
   tar -xzf data/structures/colab-wave1-openfold3-t4/of3_wave1_results.tar.gz \
     -C data/structures/colab-wave1-openfold3-t4/bundle
   tar -czf data/structures/colab-wave1-refs/of3_exploratory_refs.tar.gz \
     -C data/structures/colab-wave1-openfold3-t4/bundle/structures .

   python3 tools/colab_dispatch.py run -s regen-w1-boltz2-struct --gpu T4 --high-mem \
     --script studies/colab-wave1-complex-folding-2026-12-27/run_boltz2_colab.py \
     --upload studies/colab-wave1-complex-folding-2026-12-27/targets_manifest.json:/content/targets_manifest.json \
     --upload tools/structure_compare.py:/content/structure_compare.py \
     --upload data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz \
     --upload data/structures/colab-wave1-refs/of3_exploratory_refs.tar.gz:/content/of3_exploratory_refs.tar.gz \
     --download /content/boltz2_wave1_summary.json:boltz2_wave1_summary.json \
     --download /content/boltz2_wave1_results.tar.gz:boltz2_wave1_results.tar.gz \
     --out data/structures/colab-wave1-boltz2-struct

   python3 tools/colab_dispatch.py run -s regen-w1-boltz2-aff2 --gpu T4 --high-mem \
     --script studies/colab-wave1-complex-folding-2026-12-27/run_boltz2_affinity_colab.py \
     --upload studies/colab-wave1-complex-folding-2026-12-27/targets_manifest.json:/content/targets_manifest.json \
     --download /content/boltz2_affinity_summary.json:boltz2_affinity_summary.json \
     --download /content/boltz2_affinity_results.tar.gz:boltz2_affinity_results.tar.gz \
     --out data/structures/colab-wave1-boltz2-affinity-v2
   ```
5. **Extract both Boltz-2 bundles and rebuild a separate scorecard locally (0 CU):**
   ```bash
   mkdir -p data/structures/colab-wave1-boltz2-struct/bundle \
            data/structures/colab-wave1-boltz2-affinity-v2/bundle
   tar -xzf data/structures/colab-wave1-boltz2-struct/boltz2_wave1_results.tar.gz \
     -C data/structures/colab-wave1-boltz2-struct/bundle
   tar -xzf data/structures/colab-wave1-boltz2-affinity-v2/boltz2_affinity_results.tar.gz \
     -C data/structures/colab-wave1-boltz2-affinity-v2/bundle
   python3 studies/colab-wave1-complex-folding-2026-12-27/build_scorecard.py \
     --out data/wave1_scorecard_rebuild.json
   ```

   If the bundles are already extracted, only the Python command is needed. It
   leaves the checked-in scorecard and the dispatch artifacts untouched. Each
   invocation keeps its benchmark CSVs and reports in a new run directory under
   `data/wave1_scorecard_rebuild.json.reports/`; the rebuilt JSON records the
   relative location and report manifest hashes. Benchmark manifests include
   creation times, so their hashes can differ across otherwise equivalent builds.

   Without `--out`, the builder replaces the study's `wave1_scorecard.json` and
   retains reports in a new run directory under
   `colab-wave1-scorecard-reports/` in the effective data root.
