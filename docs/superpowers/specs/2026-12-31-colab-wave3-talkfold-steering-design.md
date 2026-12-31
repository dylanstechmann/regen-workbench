# Design Specification — Colab GPU Wave 3: Control-Complete TalkFold Conformational Steering Study

- **Date:** 2026-12-31
- **Repository:** `regen-workbench`
- **Branch:** `wave/colab-wave3-talkfold-2026-12-31` (stacked on `feat/talkfold-research-desk-2026-12-31` / PR #13 @ `9b5af31`; `origin/main` `0b2a43a` and PRs #10–#13 remain untouched)
- **Framing & Attribution:** AI-assisted personal hobby and learning computational study. All code, Colab GPU runs, Biopython structure comparisons, and scorecard checks are agent-executed and clearly distinguished from owner-reviewed or wet-lab-validated work.
- **Epistemic Boundary:** Every steered structure, C-alpha RMSD, contact delta, and scorecard metric remains strictly bounded at `evidence_tier_ceiling = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, and `scientific_review = "not_established_by_this_tool"`. Receipt SHA-256 hashes verify local file integrity only — never binding affinity, catalytic activity, senolytic potency, or therapeutic benefit.
- **Upstream License Compliance (`LicenseRef-MITNC-1.0`):** External `holymollyhao/talkfold` @ `e525e82c9171bc3074fc146f23dfa71fdc26f0be` installed only inside ephemeral Colab venvs; zero upstream TalkFold code, prompts, or benchmarks vendored in git; `claude`/`anthropic` forbidden across all specs, runners, and receipts.

---

## 1. Intent & Why Now

PR #13 integrated TalkFold into `regen-workbench`'s CLI (`regen talkfold`), secret-safe Colab MCP runner (`tools/talkfold_colab_runner.py`), and read-only ResearchDesk **Models & tools** tab, verified by a single `0.3052 CU` TadA-8e forward-widening smoke run (`2026-12-31-tada8e-colab-mcp-smoke`). That smoke test proved end-to-end plumbing, but left three scientific and verification gaps:

1. **Pending negative controls:** Neither `experimental_pdb_reference` nor `reversed_or_noop_prompt` was executed or recorded, so forward loop motion was not contrasted against an identical-cache NO-OP control or an opposite-direction steering control.
2. **No live Biopython `structure_compare.py` scoring:** Because Biopython was not installed in the container, `structure_compare_status` remained `biopython_not_installed` (`rmsd_vs_baseline_ca` and `rmsd_vs_reference_ca` were `null`).
3. **Only 1 of 3 starter domains exercised:** Neither the anti-aging/senescence bridge target (**BCL-xL `4QNQ`**, already benchmarked with Boltz-2 in Wave 1 and Vina/GNINA/OpenMM in Wave 2) nor the canonical GPCR state-switching control (**CCR5 `7O7F` active / `4MBS` inactive**) has been run live on GPU.

**Colab Wave 3** closes all three gaps across all three non-oncology starter targets under a strict **`15.0 CU` hard ceiling** (expected `~3–6 CU` on a single Colab L4 or T4 GPU), producing control-complete, Biopython-scored ResearchDesk bundles plus a compact, offline-verifiable tracked study under `studies/colab-wave3-talkfold-steering-2026-12-31/`.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- Execute all **3 starter targets** (`tada8e_6vpc_loop_steering`, `bclxl_4qnq_bh3_pocket_steering`, `ccr5_active_gpcr_steering`) using the hardened split-stage Colab MCP runner (`tools/talkfold_colab_runner.py`), sharing **one Boltz-2 v2.2.1 baseline cache + cached opt-in ColabFold MSA per target** across all steering conditions.
- Run **3 steering conditions per target** (`forward_steered`, `noop_control`, `reverse_steered` — 9 steer runs total, 3 samples each = 27 steered structures + 3 baselines) so every target has:
  - Unsteered baseline (`b0_sample_0.cif`),
  - Exact NO-OP empty-clause control (`clauses: []`, verifying multi-sample `copy_baseline_noop` path live on GPU and `0.00 Å` RMSD vs baseline),
  - Bidirectional forward vs reverse steering proving motion is constraint-driven rather than diffusion noise, and
  - Experimental PDB/cryo-EM reference scoring (`6VPC` chain E; `4QNQ` chain A + apo `1R2D` chain A; `7O7F` chain C active + `4MBS` chain A inactive).
- Score every packaged bundle with **real Biopython + NumPy** (`tools/structure_compare.py` via `regen talkfold package --reference-pdb ...`) using an ephemeral local `uv` venv outside git, so `structure_compare_status == "computed"` and all three negative control kinds are recorded truthfully (`unsteered_baseline`, `experimental_pdb_reference`, `reversed_or_noop_prompt`).
- Fix two recon-discovered bugs in the committed starter specs before execution:
  1. `examples/talkfold/ccr5-active-gpcr-steering.json`: fix `evaluation.reference_chain` from `"A"` (which is the Gαi subunit in `7O7F`) to `"C"` (human CCR5, 300 resolved Cαs).
  2. `examples/talkfold/bclxl-bh3-pocket-steering.json`: lower `evaluation.min_coverage` from `0.75` to `0.55` because crystal structures `4QNQ` (144 resolved Cαs / 240 aa = `0.600`) and `1R2D` (142 / 240 = `0.592`) lack the disordered 54-residue N-terminal α1–α2 loop.
- Build a compact, tracked, offline-verifiable study at `studies/colab-wave3-talkfold-steering-2026-12-31/` (`wave3_manifest.json`, `edit_clauses/` host-authored `edit.json` files, `build_wave3_scorecard.py`, `wave3_scorecard.json`, `README.md`) plus offline unit tests (`tests/test_colab_wave3_study.py`) that pass in clean checkouts without gitignored `data/structures/talkfold/`.
- Verify the newly packaged, Biopython-scored bundles render cleanly in ResearchDesk **Models & tools** (including non-null `CA RMSD vs baseline` and `CA RMSD vs PDB ref` columns and green `recorded` control badges).

### Non-Goals
- No cancer/oncology targets or new ResearchDesk areas (all 3 targets map onto existing areas: `reprogramming`, `senescence`, `exploratory`).
- No remote LLM API calls on Colab and no `talkfold` agent calls on Colab (`--stage agent` remains unconditionally refused; all `edit.json` clause files are deterministic, host-authored, PDB-anchored `clause_v1` JSONs reviewed locally before upload).
- No wet-lab, clinical, or therapeutic claims; no downstream MD or docking re-runs of steered structures in this wave (that can be a separate follow-on if Wave 3 BCL-xL steering succeeds).
- No edits to `origin/main`, PRs #10–#13 branches, `tools/regen_mcp.py`, historical `settlement_006`/`settlement_007` files, `studies/virtual-cell-tool-ecosystem-2026-12-02/catalog_snapshot.json`, `studies/colab-wave1-*`, `studies/colab-wave2-*`, or untracked `COLAB_COMPUTE_SUGGESTIONS.md`.

### Anti-Goals (Failure Conditions Even If Code Runs)
- **Cherry-picking or hiding failed controls:** If any target fails to steer in the requested direction, drifts away from the active reference, or breaks its conserved core fold (e.g., TadA-8e Zn-triad distortion or CCR5 TM-bundle collapse), the scorecard and `README.md` must record that failure quantitatively and prominently rather than retuning clauses post-hoc to manufacture a pass.
- **Unverified or orphaned GPU sessions:** Any Colab session left running after completion or exceeding the `15.0 CU` Wave 3 budget ceiling is a hard failure.
- **Leaking raw `.cif`/`.npz`/`.tar.gz` artifacts into git:** All raw structures, caches, PDB downloads, and ResearchDesk bundles stay strictly under gitignored `data/` (`git ls-files data/` unchanged).

---

## 3. Approaches Considered

### Portfolio-Level Approaches (Decided by Owner)
1. **Option 1 — Colab Wave 3: Control-Complete TalkFold Conformational Steering Study (Selected):** Run all 3 existing non-oncology starter targets (`TadA-8e`, `BCL-xL`, `CCR5`) with full forward + NO-OP + reverse controls and real Biopython PDB reference comparisons (`~3–6 CU`, ceiling `15.0 CU`). Closes every pending negative control from PR #13 and bridges Wave 1 & Wave 2 BCL-xL directly.
2. **Option 2 — Real Virtual-Cell Foundation Model Benchmark (`~15–40 CU`, Deferred to Wave 4):** Higher CU cost and multi-repo license/dataset setup (`scGPT`/`Geneformer`/`Arc State`); better tackled after TalkFold's control study is closed out.
3. **Option 3 — PR Stack Consolidation & Scope-Audit Prep Only (`0.00 CU`, Deferred):** Useful housekeeping before merging to `main`, but makes no new scientific benchmark progress.

### Implementation-Level Design Calls (Builder Proposals — Marked Explicitly)
- **Clause authoring & Cβ `log_w` parameterization (Proposal: deterministic host-authored PDB-anchored `clause_v1` `edit.json` files using Boltz-2's `2.0–22.0 Å` Cβ–Cβ distogram bins):**
  - *Alternative:* Invoke an external LLM agent (`codex`/`openai`/`gemini`) per condition, or plug raw Cα band values into Boltz-2 Cβ bins.
  - *Why Cβ-anchored deterministic Gaussian `log_w` clauses win:* Upstream `holymollyhao/talkfold` @ `e525e82` represents `clause_v1` pair constraints as 64-bin `log_w` arrays over Boltz-2's **`2.0–22.0 Å` Cβ–Cβ** distogram (Gly falling back to Cα; bin 63 is the `>= 22.0 Å` right-censored overflow bin). Because `Cβ − Cα` differs by `-2.3` to `+1.8 Å` on our targets, plugging raw Cα numbers into Cβ bins introduces systematic bias. Every Wave 3 clause therefore anchors `log_w` directly to **Cβ–Cβ** target distances using the verified smooth Gaussian kernel `log_w[b] = max(-50.0, -0.5 * ((center[b] - target_cb) / 1.2) ** 2)` shifted so `max(log_w) == 0.0`, and every CCR5 steered pair is chosen with both inactive and active Cβ distances strictly inside `[4.7, 18.2] Å` (zero bin-63 overflow). Both Cβ (directly steered) and Cα (backbone response) are reported in `wave3_scorecard.json`.
- **Symmetric `free_residues` spatial support masks (Proposal: identical prespecified `free_residues` token lists for `forward` and `reverse` per target, masking out conserved cores):**
  - Prespecified 0-based `free_residues` masks committed in `wave3_manifest.json` before GPU execution (listed per target in Section 4) so forward and reverse steering act on the exact same degrees of freedom while holding conserved cores fixed.
- **MSA policy (Proposal: `--use-msa-server` enabled during `--stage cache`, cached inside `talkfold_cache_bundle.tar.gz`):**
  - *Alternative:* Single-sequence (`use_msa_server=false`).
  - *Why cached MSA wins:* Single-sequence Boltz-2 degrades badly on 352-aa transmembrane GPCRs like CCR5; fetching one ColabFold MSA per target during `--stage cache` and reusing it verbatim from `talkfold_cache_bundle.tar.gz` across forward, NO-OP, and reverse runs gives higher-accuracy baselines while guaranteeing identical MSA inputs across all 3 conditions (keeping starter spec JSON `use_msa_server: false` as the safe offline default, with Wave 3 explicitly passing `--use-msa-server` on `--stage cache` and recording `use_msa_server: true` + `msa_sha256s` in `cache_manifest.json` and `wave3_scorecard.json`).
- **Biopython scoring & pure-stdlib local/core RMSD (Proposal: ephemeral local `uv` venv for global `structure_compare.py` + pure-stdlib Kabsch core-aligned local RMSD in `build_wave3_scorecard.py`, leaving `tools/structure_compare.py` untouched):**
  - Runs `regen talkfold package --reference-pdb ...` inside an ephemeral `/tmp/rw-wave3-bio-venv` (`biopython` + `numpy`, deleted after packaging) so every ResearchDesk bundle gets verified global `rmsd_vs_baseline_ca` and `rmsd_vs_reference_ca`, while `build_wave3_scorecard.py` computes core-aligned local steered-region Cα RMSDs via pure-stdlib 3×3 Kabsch superposition (zero NumPy dependency, clean CI execution, zero edits to `tools/structure_compare.py`).
- **GPU fallback & escalation ladder (Proposal: `L4` → `T4 --high-mem` → targeted `G4`/`A100` escalation for 352-aa CCR5 only if `T4` OOMs, staying strictly within `15.0 CU`):**
  - Request `L4` first (3-min timeout); on 503/timeout fall back to `T4` with `high_mem` RAM and run all 3 targets sequentially on that single reused VM (amortizing the one-time venv + `mols.tar` + `boltz2_conf.ckpt` setup; expected `~1.5–4.5 CU`). If 352-aa CCR5 OOMs on `15 GiB` `T4` during 40-step TTO backprop, stop the `T4`, escalate **CCR5 only** to a short `G4` or `A100` session strictly within the remaining `15.0 CU` ceiling; if no higher-VRAM GPU has capacity either, record an honest non-fatal `oom_on_t4` status for CCR5 in `wave3_scorecard.json` rather than failing the whole study.
- **Core PR #13 tooling freeze (Proposal: leave `tools/regen_talkfold.py` and `tools/talkfold_colab_runner.py` completely untouched):**
  - Because `talkfold_colab_runner.py` and `regen_talkfold.py` bind `spec_sha256` strictly across cache/steer/package and mark `reversed_or_noop_prompt: "recorded"` automatically on `is_noop == true`, keeping PR #13's hardened code frozen means `noop` bundles display all 3 ResearchDesk controls green (`recorded`), `forward` and `reverse` bundles display `unsteered_baseline: recorded` + `experimental_pdb_reference: recorded` (reusing the shared baseline spec's instruction text), and `wave3_scorecard.json` links all 3 verified bundles per target by SHA-256 receipt. This keeps PR #14's diff cleanly scoped to `examples/talkfold/`, `studies/colab-wave3-talkfold-steering-2026-12-31/`, `tests/test_colab_wave3_study.py`, and `docs/COMPUTE_PROVIDERS.md`.

---

## 4. Target Panel, Verified Experimental PDB Anchors & Exact Residue Maps

All PDB chains, resolved residue counts, Cα distances, and **Cβ–Cβ distances** (matching Boltz-2's `2.0–22.0 Å` distogram; Gly uses Cα) below were verified directly against RCSB mmCIF files during recon on `2026-12-31`:

### Target 1 — `tada8e_6vpc_loop_steering` (`reprogramming` / `base-editing-evidence`)
- **Starter spec:** `examples/talkfold/base-editor-conformational-steering.json` (`166 aa`, `SEVEFS...QSSIN`, no N-terminal Met).
- **Experimental reference:** RCSB `6VPC` chain `E` (ABE8e cryo-EM, 145 resolved Cαs, auth residues `5..149`, coverage `145/166 = 0.873 >= 0.75`).
- **Exact sequence offset:** `spec_1based = 6VPC_auth - 1` (verified: `6VPC` `His57` → spec `56 H`, `Cys87` → `86 C`, `Cys90` → `89 C`, `Val106` → `105 V`, `Arg107` → `106 R`, `Asn108` → `107 N`, `Glu140` → `139 E`, `Cys141` → `140 C`, `Leu144` → `143 L`).
- **Steered loop-rim pairs** (exact 0-based token indices `spec_1based - 1`):
  - Pair A: `Asn108–Cys141` (0-based `106–139`; `6VPC E`: Cα `11.44 Å`, **Cβ `10.14 Å`**)
  - Pair B: `Val106–Leu144` (0-based `104–142`; `6VPC E`: Cα `10.87 Å`, **Cβ `9.25 Å`**)
  - Pair C: `Arg107–Glu140` (0-based `105–138`; `6VPC E`: Cα `12.25 Å`, **Cβ `13.84 Å`**)
- **Prespecified `free_residues` mask (symmetric for `forward` & `reverse`):** 0-based `102..126` ∪ `136..165` (`55 / 166` tokens; covers DNA-entry loop & C-terminal cleft while holding Zn-triad core `55, 85, 88` fixed).
- **Conserved core & local spans:** Conserved Zn catalytic triad = auth `57, 87, 90` (`H57–C87 10.30 Å`, `H57–C90 8.40 Å`, `C87–C90 5.13 Å` Cα; gate `max_abs_delta <= 1.0 Å`) + fixed core scaffold auth `5..102, 128..136`; local steered region = auth `103..127, 137..149`.
- **Conditions (shared cache + seed 42 + 3 samples + 40 TTO steps, Gaussian `σ = 1.2 Å` on Cβ bins):**
  - `forward` (`widen`): shift Pairs A–C Cβ centers outward by `+3.5 Å` relative to cached `b0_sample_0.cif` baseline Cβ distances (clamped `<= 20.5 Å` so all targets stay inside non-overflow bins).
  - `noop`: `clauses: []`, `free_residues: []` (exact multi-sample NO-OP control).
  - `reverse` (`narrow`): shift Pairs A–C Cβ centers inward by `-2.5 Å` relative to baseline Cβ (clamped `>= 5.0 Å`).

### Target 2 — `bclxl_4qnq_bh3_pocket_steering` (`senescence` / `geroscience-compound-atlas`)
- **Starter spec:** `examples/talkfold/bclxl-bh3-pocket-steering.json` (`240 aa`, N-terminal `GSPEFPG` cloning tag + `MSQSNREL...`; `evaluation.min_coverage` updated to `0.55`).
- **Experimental references:**
  - **Primary (holo open BH3 groove, navitoclax-bound):** RCSB `4QNQ` chain `A` (144 resolved Cαs, auth `1..197`, coverage `144/240 = 0.600 >= 0.55`; also Wave 1 & Wave 2 primary pocket).
  - **Secondary comparator (apo closed BH3 groove):** RCSB `1R2D` chain `A` (142 resolved Cαs, `1.95 Å` crystal structure, coverage `142/240 = 0.592 >= 0.55`).
- **Exact sequence offset:** `spec_1based = 4QNQ_auth + 7` (verified: `Leu108` → `115 L`, `Thr109` → `116 T`, `Ser110` → `117 S`, `Gln111` → `118 Q`, `Val127` → `134 V`, `Asn128` → `135 N`, `Glu129` → `136 E`).
- **Experimental α3–α4 BH3-groove widening anchor (`1R2D` apo → `4QNQ` holo, all Cβ inside `[6.2, 16.0] Å`):**
  - Pair A: `Gln111–Asn128` (0-based `117–134`): Cα `12.00 → 16.99 Å` (`+5.00 Å`) | **Cβ `10.83 → 15.96 Å` (`+5.14 Å`)**
  - Pair B: `Gln111–Val127` (0-based `117–133`): Cα `10.12 → 15.08 Å` (`+4.95 Å`) | **Cβ `10.18 → 14.72 Å` (`+4.54 Å`)**
  - Pair C: `Thr109–Val127` (0-based `115–133`): Cα `9.64 → 14.59 Å` (`+4.95 Å`) | **Cβ `11.15 → 15.80 Å` (`+4.65 Å`)**
  - Pair D: `Leu108–Glu129` (0-based `114–135`): Cα `8.25 → 12.98 Å` (`+4.73 Å`) | **Cβ `6.21 → 10.68 Å` (`+4.47 Å`)**
- **Prespecified `free_residues` mask (symmetric for `forward` & `reverse`):** 0-based `106..145` (auth `99..138`, `40 / 240` tokens; covers α3–α4 BH3-groove rim + α2/α3 hinge while keeping α5/α6 core auth `140..185` and disordered α1–α2 loop masked).
- **Conserved core & local spans:** Conserved core = α5/α6/α7 helical scaffold auth `140..185` (45/46 shared Cαs between `4QNQ` & `1R2D`; gate `max(core_rmsd_4qnq, core_rmsd_1r2d) <= 2.0 Å`); local steered region = α3–α4 BH3 rim auth `104..136` (33/33 shared Cαs, evaluated in the **core-aligned coordinate frame**).
- **Conditions (shared cache + seed 42 + 3 samples + 40 TTO steps, Gaussian `σ = 1.2 Å` on Cβ bins):**
  - `forward` (`open_holo`): target `4QNQ` holo Cβ distances (`15.96, 14.72, 15.80, 10.68 Å`).
  - `noop`: `clauses: []`, `free_residues: []`.
  - `reverse` (`close_apo`): target `1R2D` apo Cβ distances (`10.83, 10.18, 11.15, 6.21 Å`).

### Target 3 — `ccr5_active_gpcr_steering` (`exploratory` / `regen-workbench`)
- **Starter spec:** `examples/talkfold/ccr5-active-gpcr-steering.json` (`352 aa`, UniProt `P51681`; `evaluation.reference_chain` fixed from `"A"` to `"C"`).
- **Experimental references:**
  - **Primary (active-state G-protein-bound cryo-EM):** RCSB `7O7F` chain `C` (300 resolved Cαs, auth `16..315`, coverage `300/352 = 0.852 >= 0.75`).
  - **Secondary comparator (inactive-state maraviroc-bound crystal):** RCSB `4MBS` chain `A` (346 resolved Cαs, CCR5-rubredoxin chimera, matched CCR5 coverage `~0.83 >= 0.75`).
- **Exact sequence offset:** `spec_1based = auth_seq_id` (0 offset; verified against `7O7F` chain C & `4MBS` chain A).
- **Experimental TM3–TM6 intracellular activation swing (`4MBS` inactive → `7O7F` active; all 4 pairs strictly inside Boltz-2's `[4.7, 18.2] Å` Cβ range — zero bin-63 overflow):**
  - Pair A: `Ala129 (3.53) – Arg230` (0-based `128–229`): Cα `6.71 → 16.34 Å` (`+9.63 Å`) | **Cβ `4.75 → 16.34 Å` (`+11.58 Å`)**
  - Pair B: `Val130 – His231 (6.33)` (0-based `129–230`): Cα `6.52 → 16.23 Å` (`+9.71 Å`) | **Cβ `6.33 → 16.37 Å` (`+10.04 Å`)**
  - Pair C: `Val130 – Lys228 (6.30)` (0-based `129–227`): Cα `9.80 → 18.18 Å` (`+8.38 Å`) | **Cβ `8.70 → 18.12 Å` (`+9.42 Å`)**
  - Pair D: `Arg126 (3.50, DRY motif) – His231 (6.33)` (0-based `125–230`): Cα `8.58 → 17.34 Å` (`+8.75 Å`) | **Cβ `9.50 → 17.82 Å` (`+8.33 Å`)**
- **Prespecified `free_residues` mask (symmetric for `forward` & `reverse`):** 0-based `215..258` ∪ `124..139` (`60 / 352` tokens; covers intracellular TM5/ICL3/TM6 swing + intracellular TM3 tip while keeping mid/extracellular TM1–TM5 scaffold masked).
- **Conserved core & local spans:** Conserved core = mid/extracellular TM1–TM5 helical segments strictly excluding ICL1/ICL2/ECL1/ECL2 loops — auth `33..56` (TM1) ∪ `68..90` (TM2) ∪ `103..124` (upper TM3) ∪ `144..166` (TM4) ∪ `197..216` (upper TM5) (`111/112` shared Cαs between `7O7F` & `4MBS`; gate `core_rmsd_7o7f <= 2.5 Å`); local steered region = intracellular TM6 hinge auth `227..246` (`19/20` shared Cαs excluding `4MBS` Rubredoxin splice `224..226`, evaluated in the **TM1–TM5 core-aligned coordinate frame** so rigid-body TM6 outward swing is measured directly).
- **Conditions (shared cache + seed 42 + 3 samples + 40 TTO steps, Gaussian `σ = 1.2 Å` on Cβ bins):**
  - `forward` (`active_open`): target `7O7F` active Cβ distances (`16.34, 16.37, 18.12, 17.82 Å`).
  - `noop`: `clauses: []`, `free_residues: []`.
  - `reverse` (`inactive_closed`): target `4MBS` inactive Cβ distances (`4.75, 6.33, 8.70, 9.50 Å`).

---

## 5. Prespecified Quantitative Metrics & Falsification Criteria

Recorded explicitly in `wave3_manifest.json` BEFORE GPU execution and evaluated deterministically by `build_wave3_scorecard.py` (pure stdlib):

| Check | Quantitative Definition | Pass / Honest-Failure Interpretation |
| --- | --- | --- |
| **NO-OP invariance** | `noop` bundle has `is_noop == true`, `len(samples) == 3`, and `sample_0` Cα RMSD vs `b0_sample_0.cif` `== 0.0000 Å` (and all 3 NO-OP samples match cached baseline samples). | Verifies zero drift from caching/packaging/verification pipeline. |
| **Directional forward steering** | Mean across 3 `forward` samples of steered-pair **Cβ** distance delta vs `b0_sample_0.cif` moves strictly positive (`> +0.75 Å` for TadA-8e; `> +1.0 Å` for BCL-xL; `> +2.0 Å` for CCR5) AND TTO `best_loss < first_loss`. **Ceiling-effect rule (`baseline_already_near_target`):** for dual-state targets (`BCL-xL`, `CCR5`), if cached baseline mean Cβ distance is already within `<= 1.5 Å` of `4QNQ` holo (BCL-xL) or `<= 2.5 Å` of `7O7F` active (CCR5), keep the forward clause unchanged targeting the experimental state and classify the forward delta check as `"baseline_already_near_target"` (`inconclusive_ceiling_effect`, neither silent pass nor spurious failure), relying on the bidirectional separation check below as decisive. | Reports both Cβ and Cα shifts cleanly without hiding ceiling effects or TTO failures. |
| **Bidirectional separation** | `mean_cb_dist(forward) - mean_cb_dist(reverse) >= 1.5 Å` (TadA-8e / BCL-xL) and `>= 3.0 Å` (CCR5) across the 3-sample ensembles (also reported on Cα). | Decisive proof that conformational state is constraint-driven rather than diffusion sampling variance. |
| **Core-aligned dual-state local `ΔRMSD`** | For `BCL-xL` (`4QNQ` vs `1R2D`) and `CCR5` (`7O7F` vs `4MBS`), compute global Cα RMSD (`tools/structure_compare.py`) **and** core-aligned local steered-region Cα RMSD (pure-stdlib Kabsch alignment on the conserved core, then RMSD over the local steered region) against **both** experimental states for `baseline`, `forward`, `noop`, and `reverse`. | Tests whether steering genuinely moves the 3D helix/groove hinge closer to the requested experimental state (`ΔRMSD < 0` toward target state) rather than stretching pairs with unphysical distortion. |
| **Core-fold preservation** | Conserved-core Cα RMSD (TadA-8e Zn triad `max_abs_delta <= 1.0 Å`; BCL-xL α5/α6/α7 core `max(rmsd_4qnq, rmsd_1r2d) <= 2.0 Å`; CCR5 TM1–TM5 core `rmsd_7o7f <= 2.5 Å`) and Boltz-2 `ranking_score` retention (`mean_forward >= baseline - 0.15` and `mean_reverse >= baseline - 0.15`). | Flags any steric distortion or fold collapse honestly. |

*Note on ResearchDesk negative-control status:* Because core PR #13 tooling (`tools/regen_talkfold.py`, `tools/talkfold_colab_runner.py`) remains frozen in Wave 3:
- All 9 packaged bundles (`data/structures/talkfold/2026-12-31-w3-<target>-<condition>`) get `structure_compare_status: "computed"` and `experimental_pdb_reference: "recorded"` via `--reference-pdb`.
- All 3 `noop` bundles additionally display `reversed_or_noop_prompt: "recorded"` automatically (`3/3` controls green in ResearchDesk).
- `forward` and `reverse` bundles share the target's cached baseline spec (`spec_sha256` bound) and are linked into a verified 3-way control triad inside `wave3_scorecard.json`.

---

## 6. Architecture, File Layout & Execution Pipeline

### Tracked Files Added / Updated on `wave/colab-wave3-talkfold-2026-12-31`
- **Starter spec fixes (2 files):**
  - `examples/talkfold/ccr5-active-gpcr-steering.json` (`reference_chain: "C"`)
  - `examples/talkfold/bclxl-bh3-pocket-steering.json` (`min_coverage: 0.55`)
- **Wave 3 Study Directory (`studies/colab-wave3-talkfold-steering-2026-12-31/`):**
  - `wave3_manifest.json` — pinned targets, RCSB PDB IDs/chains/expected SHA-256s (recorded after RCSB fetch or verified on fetch), exact 1-based/0-based pair anchors, prespecified falsification thresholds, CU ceiling (`15.0 CU`), and epistemic boundaries.
  - `clauses/<target>_{forward,noop,reverse}.json` — deterministic host-authored `clause_v1` `edit.json` files (zero secrets, zero host paths; 9 small JSON files). Note: for `tada8e` and any baseline-relative bands, `clauses/` files are frozen once each target's cached `b0_sample_0.cif` baseline distances are measured, OR expressed directly against the experimental PDB target bands (`4QNQ`/`1R2D`, `7O7F`/`4MBS`) with exact baseline distances recorded in `wave3_scorecard.json`.
  - `build_wave3_scorecard.py` — pure-stdlib CLI (`--check-manifest`, `build`, `verify`) that reads the 9 verified ResearchDesk bundles (`data/structures/talkfold/2026-12-31-w3-*`), verifies every bundle via `tools/regen_talkfold.verify_talkfold_bundle()`, computes pure-Python pairwise Cα & conserved-core geometry directly from the verified `.cif` files (plus pulls Biopython global/secondary PDB RMSDs from `structure_compare.json` and optional secondary-state comparison JSONs), audits Colab CU deltas and `sessions_clear_after == true`, checks zero host paths / zero secrets, and writes/verifies `wave3_scorecard.json`.
  - `wave3_scorecard.json` — compact tracked summary of all 3 targets × 3 conditions + baseline, PDB SHA-256s, bundle receipt SHA-256s, CU accounting, prespecified pass/fail outcomes, and honest caveats.
  - `README.md` — personal hobby/learning & AI-assisted framing, methods, quantitative tables across all 3 targets, honest caveats/failures, and reproduction commands.
- **Offline Tests:**
  - `tests/test_colab_wave3_study.py` — pure-stdlib offline tests verifying `wave3_manifest.json`, all 9 `clauses/*.json` files (including NO-OP empty clauses and zero host paths/secrets), `build_wave3_scorecard.py --check-manifest` and `verify` on synthetic bundles AND committed `wave3_scorecard.json`, fail-closed tamper/CU-ceiling/session-stop checks, zero host paths, and clean-checkout compatibility without gitignored `data/structures/talkfold/`.
- **Docs update (minimal):**
  - `docs/COMPUTE_PROVIDERS.md` — brief note referencing Wave 3 TalkFold control benchmark alongside Waves 1 & 2.

### Gitignored Local Artifacts (`data/` — Never Committed)
- Experimental PDB references fetched via `regen pdb` / RCSB HTTPS under `data/structures/pdb-refs/` (`6VPC.cif`, `4QNQ.cif` reused if present, `1R2D.cif`, `7O7F.cif`, `4MBS.cif`).
- Raw Colab cache & steer tarballs under `data/structures/talkfold_work/wave3-2026-12-31/`.
- **9 packaged, Biopython-verified ResearchDesk bundles** under `data/structures/talkfold/`:
  - `2026-12-31-w3-tada8e-{forward,noop,reverse}`
  - `2026-12-31-w3-bclxl-{forward,noop,reverse}`
  - `2026-12-31-w3-ccr5-{forward,noop,reverse}`
- Local `colab_cu_audit.json` receipts recording exact start/end CU balances, wall time, GPU type, and `sessions_clear_after: true`.

### Colab Execution Pipeline (Secret-Safe Split-Stage)
1. **Preflight (`0.00 CU`):** Verify `colab_sessions` is empty (`0` VMs) and record `start_balance_cu` from `colab_usage`.
2. **Fetch experimental PDB references locally** (`6VPC`, `4QNQ`, `1R2D`, `7O7F`, `4MBS`), record their SHA-256 digests, and verify all 3 starter specs offline with `regen talkfold validate`.
3. **Allocate ONE Colab GPU session** (`regen-w3-talkfold`, `gpu="L4"` with 3-min timeout, falling back to `gpu="T4"`, `project="regen-workbench"`, `owner="talkfold"`). Upload `tools/talkfold_colab_runner.py` and the 3 validated spec JSONs only (zero `.env`, zero LLM keys).
4. **Stage 1 (`--stage cache --use-msa-server` for all 3 targets sequentially):** Generate and download `talkfold_cache_bundle.tar.gz` for `tada8e`, `bclxl`, and `ccr5` (first run warms the isolated Python 3.12 `boltz==2.2.1` + pinned `holymollyhao/talkfold` venv and verified `mols.tar` + `boltz2_conf.ckpt` cache; targets 2 & 3 reuse them warmly).
5. **Host-side clause verification (`0.00 CU` GPU wait, brief local step):** Inspect each downloaded `b0_sample_0.cif` + `token_map.json` + `di0_lite.npz` locally to verify baseline Cα distances against the prespecified target bands and finalize the 9 `clauses/*.json` files (`forward`, `noop`, `reverse` × 3), then upload only the 9 `clauses/*.json` files.
6. **Stage 2 (`--stage steer` for all 9 runs sequentially, downloading each `talkfold_steer_bundle.tar.gz` right after completion):** Verify TalkFold `verify_edit_json()` passes on every run, monitor CU balance, and stop the VM immediately upon completion (`colab_stop`) confirming `0` active sessions and `end_balance_cu` (`cu_delta <= 15.0 CU`).
7. **Local Biopython packaging & scoring (`0.00 CU`):** Create ephemeral `/tmp/rw-wave3-bio-venv` via `uv venv` + `uv pip install biopython numpy`, run `regen talkfold package` on all 9 steer tarballs with `--reference-pdb` and `--colab-cu-json`, run secondary-state `tools/structure_compare.py` (`1R2D` for BCL-xL, `4MBS` for CCR5), build & verify `wave3_scorecard.json`, delete `/tmp/rw-wave3-bio-venv`, and inspect the 9 live bundles in ResearchDesk via headless Chromium!

---

## 7. What's Left to the Builder

- Exact deterministic host helper script (`generate_wave3_clauses.py` or subcommand on `build_wave3_scorecard.py`) that emits the 9 `clauses/*.json` 64-bin Gaussian `log_w` files (`σ = 1.2 Å`, shifted to `max == 0.0`, Cβ-anchored) once TadA-8e's cached `b0_sample_0.cif` baseline Cβ distances are measured.
- Exact checkpoint/resume helper logic on Colab if a GPU session is preempted mid-batch (downloading each completed cache/steer tarball immediately guarantees any restart only runs remaining stages).
- Exact schema fields, pure-stdlib 3×3 Kabsch helper, and test fixtures in `build_wave3_scorecard.py` and `tests/test_colab_wave3_study.py` following Wave 1 & Wave 2 conventions.
- Updating `tests/test_talkfold.py` if any existing assertion pins `ccr5` `reference_chain == "A"` or `bclxl` `min_coverage == 0.75`.
