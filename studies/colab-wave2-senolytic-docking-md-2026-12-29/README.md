# Colab GPU Wave 2: Orthogonal Control-Aware Senolytic Docking (Vina + GNINA CNN) & Short Explicit-Solvent OpenMM CUDA MD

> **Status (`2026-12-29`):** **`PRE-EXECUTION (0 CU spent)`** — Local manifest, Colab GPU runners (`run_docking_colab.py`, `run_md_rescore_colab.py`), 0-CU scorecard builder (`build_wave2_scorecard.py`), and offline unit tests (`tests/test_colab_wave2_study.py`) are built and verified. Live Colab GPU execution is intentionally deferred until the shared workspace Colab GPU slot is clear (`colab_dispatch.py preflight` -> `sessions_clear: true`).
>
> **Framing & Epistemic Boundary:** Personal hobby and learning local research workbench developed with AI assistance. All AutoDock Vina scores, GNINA `CNNscore`/`CNNaffinity` predictions, redocking RMSDs, and `5 ns` explicit-solvent OpenMM MD trajectories remain strictly bounded at `evidence_tier_ceiling = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, and `scientific_review = "not_established_by_this_tool"`. Nothing here measures experimental `IC50`/`Ki`/`Kd`, binding free energy (`dG`), `k_off`, cellular senolysis, or anti-aging benefit.

---

## 1. Scientific Motivation (Why Orthogonal to Wave 1)

In [Colab GPU Wave 1](../colab-wave1-complex-folding-2026-12-27/README.md), open-weight **Boltz-2 `2.2.1`** was evaluated on a 12-compound BCL-xL hard-negative panel (`5 active_control` BCL-xL inhibitors with `Ki/IC50 <= 1.1 nM` vs `5 inactive_control` MCL-1-selective BH3-mimetics with `Ki/IC50 > 10 uM`, plus `2 candidate` compounds: `venetoclax` and `fisetin`). Because Boltz-2 is a co-folding neural affinity model:

1. Its predicted structures are generated in Boltz-2's own coordinate frame rather than docked into a fixed experimental crystal pocket, so classical receptor-frame redocking RMSD (`tools/docking_benchmark.py` symmetry-aware `CalcRMS`) was not tested.
2. Neural co-folding models and physics/3D-CNN docking engines have distinct failure modes (pocket flexibility, ligand molecular-weight bias, covalent/macrocycle torsions, water-mediated contacts).

**Colab Wave 2** tests three orthogonal layers on the **exact same pinned experimental PDB structures** and **exact same 12-compound hard-negative panel** (plus an explicit **MW-only confounder baseline** so molecular-weight correlation is never mistaken for BCL-xL specificity):

- **Stage A — Native Co-Crystal Redocking (5 PDBs):** Redock native ligands in their shared crystal receptor coordinate frame using **GNINA `v1.3.3`** (Vina physics scoring + CUDA 3D-CNN rescoring) across 4 BCL-xL complexes (`4QNQ`/Navitoclax `1XJ`, `2YXJ`/ABT-737 `N3C`, `3ZLR`/WEHI-539 `X0B`, `4QVX`/A-1155463 `3CQ`) and 1 HSP90 complex (`1YET`/Geldanamycin `GDM`), reporting exact heavy-atom in-place symmetry-aware RMSD (`<= 2.0 A` pass rate, top-CNN pose, top-Vina pose, and best-of-9 modes).
- **Stage B — Control-Aware BCL-xL Cross-Docking (2 crystal pockets × 12 compounds):** Cross-dock all 12 curated panel compounds into **both** `4QNQ` and `2YXJ` to expose receptor-conformation sensitivity, scored via `tools/docking_benchmark.py` (`ROC AUC`, `EF1%`, `EF5%`, `EF10%`) plus tie-aware `BEDROC(alpha=20)` across four separate methods (`vina_affinity_kcal_mol`, `gnina_cnn_score`, `gnina_cnn_affinity`, and `mw_confounder_baseline`) and compared directly against Wave 1 `Boltz-2 2.2.1`.
- **Stage C — Short Explicit-Solvent OpenMM CUDA MD (`5.0 ns`, 6 control-balanced complexes):** Explicit `TIP3P` water + `0.15 M NaCl`, `AMBER ff14SB` + `OpenFF 2.1.0`, `300 K` / `1 bar`, deterministic seed `42` on 2 BCL-xL active controls (`navitoclax`, `a1155463`), 2 MW-matched MCL-1 inactive controls (`s63845`, `azd5991`), 1 exploratory candidate (`venetoclax`), and 1 HSP90 positive control (`1YET` + `geldanamycin`). Tracks receptor-aligned ligand heavy-atom RMSD, receptor C-alpha RMSD, and pocket contact retention (`<= 4.5 A`). Explicitly limited to local steric/electrostatic pose relaxation — **not** free-energy calculation.

---

## 2. Files & Trust Verification

| File | Purpose |
| --- | --- |
| [`wave2_manifest.json`](wave2_manifest.json) | Pinned 5 PDB reference SHA-256s (matching Wave 1), pinned GNINA `v1.3.3` & fallback `v1.3.2` URLs/byte-sizes/SHA-256s, exact 12-compound BCL-xL panel, 6-complex MD panel, `45.0 CU` ceiling, and epistemic boundaries. |
| [`run_docking_colab.py`](run_docking_colab.py) | Ephemeral Colab GPU runner for Stages A & B (streaming tar caps, 64-hex SHA-256 verification of PDB refs and GNINA binary before execution, deterministic RDKit ETKDGv3 conformers, GNINA docking + RMSD). |
| [`run_md_rescore_colab.py`](run_md_rescore_colab.py) | Ephemeral Colab GPU runner for Stage C (verifies byte-identical docking summary + per-file PDB/SDF SHA-256s before running OpenMM CUDA explicit-solvent MD). |
| [`build_wave2_scorecard.py`](build_wave2_scorecard.py) | Local 0-CU validator (`--check-manifest`) and scorecard assembler (isolated per-run `docking_benchmark.py` reports, `BEDROC(alpha=20)`, Wave 1 vs Wave 2 table, atomic writes). |

---

## 3. Execution & Reproduction Steps

### Step 0 — Local 0-CU Manifest & PDB Reference Preflight

```bash
python3 -B studies/colab-wave2-senolytic-docking-md-2026-12-29/build_wave2_scorecard.py --check-manifest
python3 -B -m unittest tests.test_colab_wave2_study -v
```

### Step 1 — Confirm Colab GPU Slot Is Clear (Never Collide With Another Repo's Session)

```bash
COLAB_CLI_PUBLIC_API=0 python3 -B tools/colab_dispatch.py preflight
```

Proceed only when `"sessions_clear": true`.

### Step 2 — Run Stages A & B (Vina + GNINA CNN Docking; `L4` / `A100` or `T4 --high-mem`)

```bash
python3 tools/colab_dispatch.py run -s regen-w2-docking --gpu T4 --high-mem \
  --max-cu-budget 15.0 \
  --script studies/colab-wave2-senolytic-docking-md-2026-12-29/run_docking_colab.py \
  --upload studies/colab-wave2-senolytic-docking-md-2026-12-29/wave2_manifest.json:/content/wave2_manifest.json \
  --upload data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz \
  --download /content/wave2_docking_summary.json:wave2_docking_summary.json \
  --download /content/wave2_docking_results.tar.gz:wave2_docking_results.tar.gz \
  --out data/structures/colab-wave2-docking
```

### Step 3 — Run Stage C (5 ns Explicit-Solvent OpenMM CUDA MD; `L4` / `A100` or `T4 --high-mem`)

```bash
python3 tools/colab_dispatch.py run -s regen-w2-md --gpu T4 --high-mem \
  --max-cu-budget 30.0 \
  --script studies/colab-wave2-senolytic-docking-md-2026-12-29/run_md_rescore_colab.py \
  --upload studies/colab-wave2-senolytic-docking-md-2026-12-29/wave2_manifest.json:/content/wave2_manifest.json \
  --upload data/structures/colab-wave2-docking/wave2_docking_summary.json:/content/wave2_docking_summary.json \
  --upload data/structures/colab-wave2-docking/wave2_docking_results.tar.gz:/content/wave2_docking_results.tar.gz \
  --download /content/wave2_md_summary.json:wave2_md_summary.json \
  --download /content/wave2_md_results.tar.gz:wave2_md_results.tar.gz \
  --out data/structures/colab-wave2-md
```

### Step 4 — Build Local Scorecard & Wave 1 Comparison (0 CU)

```bash
python3 -B studies/colab-wave2-senolytic-docking-md-2026-12-29/build_wave2_scorecard.py \
  --out data/wave2_scorecard_rebuild.json
```

---

## 4. Credits & External Software / Data

- **Docking & CNN Scoring:** GNINA (`gnina/gnina` v1.3.3 / v1.3.2, McNutt et al., *J. Cheminform.* 2021) and AutoDock Vina scoring terms.
- **Molecular Dynamics:** OpenMM, OpenFF (`openff-2.1.0`), `openmmforcefields`, and `PDBFixer`.
- **Cheminformatics & Structure Parsing:** RDKit, Biopython, RCSB PDB (`4QNQ`, `2YXJ`, `3ZLR`, `4QVX`, `1YET`), and PubChem / published assay literature cited in `wave2_manifest.json`.
- **Ranking Metrics:** Truchon & Bayly (2007) *J. Chem. Inf. Model.* 47:488–508 for BEDROC, plus `tools/docking_benchmark.py`.
