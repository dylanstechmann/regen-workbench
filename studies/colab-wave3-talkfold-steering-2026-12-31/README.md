# Colab GPU Wave 3 — Control-Complete TalkFold Conformational Steering Study (`2026-12-31`)

> **Framing & Attribution:** Personal hobby and learning AI-assisted computational study in `regen-workbench`. All scripts, deterministic C-beta `clause_v1` files, Colab GPU runs, Biopython structure comparisons, and scorecard checks were executed by coding agents and should be read as agent-run computational analyses distinct from owner-reviewed or experimentally measured findings.
>
> **Epistemic Boundary:** Every predicted structure, C-alpha/C-beta distance, core-aligned local RMSD, Biopython global RMSD, and Boltz-2 ranking score remains strictly bounded at `evidence_tier = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, and `scientific_review = "not_established_by_this_tool"`. SHA-256 digests verify local artifact integrity only — never binding affinity, catalytic activity, senolytic potency, or therapeutic safety.
>
> **Upstream Attribution & License Compliance:** Uses external [`holymollyhao/talkfold`](https://github.com/holymollyhao/talkfold) (`arXiv:2612.45825`, pinned commit `e525e82c9171bc3074fc146f23dfa71fdc26f0be`, `LicenseRef-MITNC-1.0`) installed strictly inside ephemeral Colab virtual environments on top of `boltz==2.2.1` (SHA-256 verified `mols.tar` + `boltz2_conf.ckpt`) and public RCSB PDB structures (`6VPC`, `4QNQ`, `1R2D`, `7O7F`, `4MBS`). Zero upstream TalkFold source code, prompts, or benchmarks are vendored into git, and zero LLM API keys were uploaded to Colab (`--stage agent` never run remotely; all 9 `clauses/*.json` files are deterministic, host-authored, PDB-anchored `clause_v1` JSONs).

---

## 1. Study Design & Compute Accounting

Wave 3 closes the three verification gaps left after the single-target PR #13 (`9b5af31`) smoke test:

1. **Full 3-way controls across all 3 non-oncology starter targets:** `tada8e` (`reprogramming`), `bclxl` (`senescence`, bridging Wave 1 & Wave 2 `4QNQ` benchmarks), and `ccr5` (`exploratory`, canonical GPCR TM3–TM6 activation switch), each executed across `forward`, `noop` (empty clause list `{"clauses": [], "free_residues": []}`), and `reverse` conditions sharing one Boltz-2 v2.2.1 baseline cache and one cached ColabFold MSA per target (`seed=42`, `num_samples=3`, `tto_steps=40`, `tto_lr=0.03`, `adapter_rank=8`, `sigma=1.2 Å` over Boltz-2's 64-bin `2.0–22.0 Å` C-beta distogram).
2. **Real Biopython `structure_compare.py` scoring:** All 9 packaged ResearchDesk bundles (`data/structures/talkfold/2026-12-31-w3-<target>-<cond>`, gitignored) were scored using Biopython (`1.89`, local ephemeral `/tmp` virtual environment deleted immediately afterward) against primary experimental PDB structures (`6VPC:E`, `4QNQ:A`, `7O7F:C`) and secondary comparator states (`1R2D:A`, `4MBS:A`), yielding `structure_compare_status = "computed"` and `experimental_pdb_reference = "recorded"` on all 9 bundles. Because PR #13 core packaging tooling (`9b5af31`) was frozen for Wave 3, `reversed_or_noop_prompt` shows `"recorded"` on the 3 `noop` bundles and `"pending"` on individual `forward`/`reverse` bundles, while [wave3_scorecard.json](wave3_scorecard.json) links all 3 conditions per target by verified receipt SHA-256.
3. **Prespecified falsification gates with zero post-hoc retuning:** Thresholds, symmetric core-disjoint `free_residues` masks, and the dual-state ceiling-effect rule were frozen in [wave3_manifest.json](wave3_manifest.json) before GPU execution and evaluated deterministically by [build_wave3_scorecard.py](build_wave3_scorecard.py) into [wave3_scorecard.json](wave3_scorecard.json).

### Executed Colab MCP Budget & Runtime

| Metric | Observed Value |
| --- | --- |
| Colab MCP Session | `regen-w3-talkfold` (single reused VM; `L4` timed out at 3 min in session log → fell back to `T4 (HIGH_RAM)` per spec) |
| GPU / RAM Shape | NVIDIA Tesla T4 (`14.56 GiB` usable VRAM per runtime log, `HIGH_RAM`, `~2.12 CU/hr` observed average / `~2.17 CU/hr` instantaneous snapshot) |
| Workload Executed | 3 Boltz-2 caches + ColabFold MSAs + 6 steered rollouts + 3 copied NO-OP controls (`18` steered + `9` unsteered NO-OP samples + `3` baselines, `0` OOMs) |
| Start / End CU Balance | `2174.2708 CU` → `2169.7999 CU` |
| **Net Wave 3 CU Spend** | **`4.4709 CU`** (hard ceiling: `15.0 CU`; `29.8%` of budget) |
| Total Wall Time | `7,610 s` (`~126.8 min`: approximate session-log split `~17 min` TadA-8e + `~28 min` BCL-xL + `~67 min` CCR5 = `~112 min` GPU compute + `~15 min` cold venv/checkpoint setup, uploads, downloads, and inter-job overhead) |
| Post-Run VM Pool State | `sessions_clear_after = true` (`0` active VMs, `0.00 CU/hr`) |

### Pinned Experimental PDB References

| PDB ID | Chain | Role | Bytes | SHA-256 (first 12 hex) |
| --- | --- | --- | ---: | --- |
| `6VPC` | `E` | TadA-8e ABE8e cryo-EM catalytic core reference | `2,017,831` | `1253fd82b53b` |
| `4QNQ` | `A` | BCL-xL holo (navitoclax-bound open BH3 groove) | `1,608,486` | `feed601e9d9b` |
| `1R2D` | `A` | BCL-xL apo (closed BH3 groove crystal) | `190,434` | `66a7997c68dc` |
| `7O7F` | `C` | CCR5 active-state G-protein-bound cryo-EM | `1,189,654` | `648d93f01882` |
| `4MBS` | `A` | CCR5 inactive-state maraviroc-bound crystal | `1,131,885` | `aa2a1b8d5183` |

---

## 2. Prespecified Gate Outcomes

| Target | NO-OP Invariance | Forward Steering (C-beta) | Bidirectional Separation (C-beta) | Conserved Core Preservation | Ranking Score Retention |
| --- | --- | --- | --- | --- | --- |
| **CCR5** (`7O7F` vs `4MBS`) | **PASS** (`sample_0` SHA-256 exact, `0.0000 Å`) | **PASS** (`+5.86 Å` >= `2.00 Å`, loss `0.81→0.16`) | **PASS** (`+6.62 Å` >= `3.00 Å`) | **PASS** (TM1–5 core `0.70 / 0.84 Å` <= `2.50 Å`) | **PASS** (`0.877 / 0.833` vs `0.862`) |
| **BCL-xL** (`4QNQ` vs `1R2D`) | **PASS** (`sample_0` SHA-256 exact, `0.0000 Å`) | **`baseline_already_near_target`** (`0.94 Å` <= `1.50 Å` ceiling) | **PASS** (`+3.18 Å` >= `1.50 Å`) | **PASS** (α5–7 core `0.24–0.45 Å` <= `2.00 Å`) | **PASS** (`0.762 / 0.727` vs `0.738`) |
| **TadA-8e** (`6VPC`) | **PASS** (`sample_1` SHA-256 exact, `0.0000 Å`) | **FAIL** (`+0.68 Å` < `+0.75 Å`, loss `3.22→1.39`) | **FAIL** (`+1.29 Å` < `1.50 Å`) | **PASS** (Zn triad max `|ΔCα| = 0.18 / 0.08 Å` <= `1.00 Å`) | **PASS** (`0.918 / 0.891` vs `0.906`) |

---

## 3. Quantitative Results Across All 3 Targets

*Note on table columns and rounding:* Deltas in parentheses are computed from unrounded 4-decimal values in [wave3_scorecard.json](wave3_scorecard.json) (so displayed 2-decimal cells may differ by `0.01 Å`). `baseline` (`b0_sample_0`) global Biopython primary-ref RMSDs are shown as `—` because `wave3_scorecard.json` aggregates per-condition 3-sample means; from the matched byte-identical NO-OP sample in local gitignored receipts, `b0_sample_0` global Biopython C-alpha RMSDs are `2.22 Å` vs `7O7F` (`1.85 Å` vs `4MBS` from local secondary compare), `1.54 Å` vs `4QNQ` (`1.49 Å` vs `1R2D`), and `0.99 Å` vs `6VPC` (with TadA-8e baseline Zn-triad max `|ΔCα| = 0.89 Å` vs `6VPC`).

### Target A — Human CCR5 GPCR TM3–TM6 Activation Switch (`7O7F` active vs `4MBS` inactive)

| Condition | Mean Steered C-beta (Δ vs base) | Mean Steered C-alpha (Δ vs base) | Core TM1–5 RMSD vs `7O7F` | Core-Aligned TM6 Local RMSD vs `7O7F` (Active) | Core-Aligned TM6 Local RMSD vs `4MBS` (Inactive) | Global Biopython C-alpha RMSD vs `7O7F` / `4MBS` | Mean Ranking Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline` (`b0_sample_0`) | `10.69 Å` (`0.00`) | `10.60 Å` (`0.00`) | `0.81 Å` | `5.29 Å` | `2.91 Å` | — / `1.85 Å` | `0.862` |
| `noop` (`3` samples) | `10.40 Å` (`-0.29`) | `10.31 Å` (`-0.29`) | `0.85 Å` | `6.06 Å` | `2.23 Å` | `2.31 Å` / `1.75 Å` | `0.854` |
| **`forward`** (target `7O7F`) | **`16.55 Å` (`+5.86`)** | **`16.29 Å` (`+5.69`)** | **`0.70 Å`** | **`1.49 Å` (`-3.80`)** | `6.51 Å` (`+3.60`) | **`1.70 Å`** / `2.32 Å` | **`0.877`** |
| **`reverse`** (target `4MBS`) | **`9.93 Å` (`-0.76`)** | **`9.84 Å` (`-0.76`)** | **`0.84 Å`** | `6.72 Å` (`+1.43`) | **`1.86 Å` (`-1.06`)** | `2.59 Å` / **`1.62 Å`** | `0.833` |

*Interpretation (in silico only):* Starting from an inactive-intermediate Boltz-2 baseline (`5.29 Å` TM6 local RMSD from active `7O7F`), 4 intracellular TM3–TM6 C-beta pair clauses drove a `+5.86 Å` outward opening that collapsed core-aligned TM6 hinge local RMSD from `5.29 Å` (`6.06 Å` NO-OP 3-sample mean) to `1.49 Å` vs experimental active cryo-EM `7O7F` — and reduced global 300-residue Biopython C-alpha RMSD from `2.22 Å` baseline (`2.31 Å` NO-OP 3-sample mean) to `1.70 Å` — while improving TM1–TM5 core fidelity (`0.81 → 0.70 Å`). Reverse steering toward `4MBS` closed TM6 back to `1.86 Å` local RMSD (`1.62 Å` global) vs inactive `4MBS`, giving a `+6.62 Å` C-beta bidirectional separation.

### Target B — Human BCL-xL BH3-Binding Groove (`4QNQ` holo open vs `1R2D` apo closed)

| Condition | Mean Steered C-beta (Δ vs base) | Mean Steered C-alpha (Δ vs base) | Core α5–7 RMSD vs `4QNQ` / `1R2D` | Core-Aligned α3–4 Local RMSD vs `4QNQ` (Holo) | Core-Aligned α3–4 Local RMSD vs `1R2D` (Apo) | Global Biopython C-alpha RMSD vs `4QNQ` / `1R2D` | Mean Ranking Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline` (`b0_sample_0`) | `14.78 Å` (`0.00`) | `14.89 Å` (`0.00`) | `0.24 / 0.29 Å` | `2.41 Å` | `2.85 Å` | — / `1.49 Å` | `0.738` |
| `noop` (`3` samples) | `13.38 Å` (`-1.40`) | `13.47 Å` (`-1.42`) | `0.28 / 0.29 Å` | `2.15 Å` | `3.08 Å` | `1.51 Å` / `1.58 Å` | `0.729` |
| **`forward`** (target `4QNQ`) | **`13.74 Å` (`-1.04`)** | **`14.20 Å` (`-0.69`)** | **`0.24 / 0.45 Å`** | **`0.98 Å` (`-1.43`)** | `3.59 Å` (`+0.74`) | **`1.19 Å`** / `1.78 Å` | **`0.762`** |
| **`reverse`** (target `1R2D`) | **`10.55 Å` (`-4.23`)** | **`10.60 Å` (`-4.29`)** | **`0.25 / 0.31 Å`** | `3.44 Å` (`+1.03`) | **`2.34 Å` (`-0.51`)** | `1.88 Å` / **`1.44 Å`** | `0.727` |

*Interpretation (in silico only):* As anticipated by the prespecified `baseline_already_near_target` rule, Boltz-2 with MSA already placed the unsteered BCL-xL baseline within `0.94 Å` mean absolute C-beta error of open holo `4QNQ` (slightly overshot on `Thr109–Val127` and `Leu108–Glu129`), yet the 3D α3–α4 groove sat at `2.41 Å` local RMSD vs `4QNQ`. Forward steering toward `4QNQ` refined the α3–α4 groove down to **`0.98 Å`** core-aligned local RMSD (`1.19 Å` global across 144 C-alphas vs `1.54 Å` baseline / `1.51 Å` NO-OP mean), while reverse steering toward `1R2D` closed the groove by `-3.18 Å` C-beta (`-3.60 Å` C-alpha) relative to `forward` and moved closer to experimental apo `1R2D` (`2.34 Å` local, `1.44 Å` global) while keeping the conserved α5–α7 core at `0.24–0.25 Å` vs `4QNQ` (`0.31–0.45 Å` vs `1R2D`).

### Target C — TadA-8e Substrate-Entry Loop (`6VPC` chain E cryo-EM, baseline-relative)

| Condition | Mean Steered C-beta (Δ vs base) | Mean Steered C-alpha (Δ vs base) | Scaffold Core RMSD vs `6VPC` | Local Loop RMSD vs `6VPC` | Global Biopython C-alpha RMSD vs `6VPC` | Zn Triad Max `\|ΔCα\|` vs Base / `6VPC` | Mean Ranking Score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `baseline` (`b0_sample_0`) | `11.46 Å` (`0.00`) | `11.70 Å` (`0.00`) | `0.95 Å` | `1.20 Å` | — | `0.00 / 0.89 Å` | `0.906` |
| `noop` (`3` samples) | `11.43 Å` (`-0.03`) | `11.62 Å` (`-0.07`) | `0.84 Å` | `1.17 Å` | `0.92 Å` | `0.07 / 0.89 Å` | `0.895` |
| `forward` (`+3.5 Å` target) | `12.14 Å` (`+0.68`) | `12.35 Å` (`+0.65`) | `0.92 Å` | `1.12 Å` | `0.98 Å` | `0.18 / 0.99 Å` | `0.918` |
| `reverse` (`-2.5 Å` target) | `10.85 Å` (`-0.61`) | `11.09 Å` (`-0.61`) | `0.95 Å` | `1.15 Å` | `0.98 Å` | `0.08 / 0.82 Å` | `0.891` |

*Honest failure analysis (zero post-hoc retuning):* TadA-8e moved strictly in the requested opposite directions (`+0.68 Å` forward, `-0.03 Å` NO-OP, `-0.61 Å` reverse; TTO loss dropped `3.22→1.39` and `2.53→1.18`), preserved the catalytic Zn triad (`H57/C87/C90`) within `0.18 Å` of baseline, and maintained high ranking scores (`0.891–0.918`). However, under MSA-constrained Boltz-2 with the prespecified budget (`tto_steps=40, lr=0.03, rank=8`), total C-beta shift missed the prespecified `+0.75 Å` forward gate by `0.07 Å` and the `1.50 Å` bidirectional separation gate by `0.21 Å` (`1.29 Å` observed). Per Wave 3's anti-cherry-picking rule, both checks remain recorded as `fail` in [wave3_scorecard.json](wave3_scorecard.json) rather than retuning clauses or hyperparameters after seeing the data.

---

## 4. Methodological Notes & Caveats

- **Upstream `copy_baseline_noop` sample ordering:** Upstream `holymollyhao/talkfold` @ `e525e82` writes `b0_sample_0.cif` as the highest-ranked baseline sample (`best_sample_idx`, which is `sample_1.cif` for TadA-8e and `sample_0.cif` for BCL-xL and CCR5) while copying all 3 cached baseline diffusion samples in their original index order. In all 3 targets, the matched NO-OP sample is byte-for-byte SHA-256 identical (`0.000000 Å` RMSD) to `b0_sample_0.cif`. The other 2 unsteered NO-OP samples differ globally from `b0_sample_0.cif` (`5.9–14.1 Å`) primarily because of disordered terminal/loop regions (e.g., BCL-xL's 53–54-residue α1–α2 loop missing `28–80` in `4QNQ` and `28–81` in `1R2D`, plus its `GSPEFPG` tag), whereas global resolved-residue Biopython C-alpha RMSDs against experimental PDBs remain tight (`0.86–2.39 Å`) and conserved-core RMSDs stay `0.24–0.95 Å`.
- **Boltz-2 distogram bin-edge offset (`0.06–0.315 Å`):** Wave 3's frozen `BOLTZ2_BIN_CENTERS` used 64 edges across `2.0–22.0 Å` (`63` midpoints of width `20/63 = 0.317 Å` + `22.0 Å`), whereas upstream Boltz-2's `distogramv2` defines `63` boundaries `torch.linspace(2.0, 22.0, 63)` (`bin 0 <= 2.0 Å`, bins `1..62` width `20/62 = 0.323 Å`, `bin 63 > 22.0 Å`). This shifts Gaussian `log_w` peaks low by `0.06–0.315 Å` (`0–1` bin) — modest relative to `sigma = 1.2 Å`. Wave 3 clauses remain frozen for exact reproducibility; future waves should switch to explicit 63-boundary binning.
- **TalkFold `float32` `edit.json` re-serialization:** During `--stage steer`, upstream TalkFold canonicalizes uploaded `clauses/*.json` through `float32` before writing `edit.json` into the steer tarball (`max |diff| <= 2e-6`). Accordingly, [wave3_scorecard.json](wave3_scorecard.json) records both `edit_sha256` (the verified bundle's `edit.json` digest) and `committed_clause_sha256` (the committed `clauses/*.json` digest, cross-checked to float32 equivalence within `5e-6`).
- **In-silico hypothesis boundary:** Even large, clean experimental state switches (`CCR5 5.29 → 1.49 Å` vs `7O7F`; `BCL-xL 2.41 → 0.98 Å` vs `4QNQ`) measure geometric agreement with public static structures under Boltz-2's distogram potential — not thermodynamic free energy, ligand affinity (`IC50`/`Ki`/`Kd`), cellular senolysis, or base-editing kinetics.
- **No raw structures in git:** All 5 RCSB mmCIFs, 3 cache tarballs, 9 steer tarballs, and 9 packaged ResearchDesk bundles live under gitignored `data/`. Tracked artifacts are limited to [wave3_manifest.json](wave3_manifest.json), the 9 host-authored JSONs in [clauses/](clauses/), [build_wave3_scorecard.py](build_wave3_scorecard.py), [wave3_scorecard.json](wave3_scorecard.json), and this report.

---

## 5. Offline Verification & Reproduction Commands

Note: `--manifest PATH` is a top-level flag and must precede subcommands (`generate-clauses`, `build`, `verify`). All commands exit `0` on valid input and `2` on validation, tamper, or CLI errors.

```bash
# Pure-stdlib offline verification (works on clean checkouts without gitignored data/ or Biopython)
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py --check-manifest
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py verify \
  studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json
python3 -B -m unittest tests/test_colab_wave3_study.py -v

# Re-verify committed scorecard against live local bundles under gitignored data/
# (verifies bundle receipts, edit.json SHA-256s, bundle identity, and recomputed checks/deltas without re-running Biopython)
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py verify \
  studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json \
  --bundles-root data/structures/talkfold

# Regenerate static/baseline-anchored clauses or rebuild wave3_scorecard.json (requires local data/)
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py generate-clauses \
  --static-only --out-dir studies/colab-wave3-talkfold-steering-2026-12-31/clauses
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py generate-clauses \
  --target tada8e --baseline-cif data/structures/talkfold/2026-12-31-w3-tada8e-noop/b0_sample_0.cif \
  --out-dir studies/colab-wave3-talkfold-steering-2026-12-31/clauses
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py build \
  --bundles-root data/structures/talkfold \
  --pdb-refs-dir data/structures/pdb-refs \
  --secondary-compare-dir data/structures/talkfold_work/wave3-2026-12-31/secondary_compare \
  --cu-audit data/structures/talkfold_work/wave3-2026-12-31/colab_cu_audit.json \
  --out studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json
```
