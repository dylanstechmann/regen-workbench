# Colab GPU Wave 2: Orthogonal Control-Aware Senolytic Docking (Vina + GNINA CNN) & Short Explicit-Solvent OpenMM CUDA MD

> **Status (`2026-12-30`):** **`COMPLETED` (verified `wave2_scorecard.json` checked in)** — Executed by an AI coding agent on 2026-12-29/30 UTC on ephemeral Google Colab runtimes (`regen-w2-dock-cpu` High-RAM 8-vCPU VM for Stages A & B; `regen-w2-md-t4` dedicated Tesla T4 GPU VM for Stage C), with local 0-CU SHA-256 verification and scorecard assembly via [`build_wave2_scorecard.py`](build_wave2_scorecard.py).
>
> **Framing & Epistemic Boundary:** Personal hobby and learning local research workbench developed with AI assistance. All AutoDock Vina scores, GNINA `CNNscore`/`CNNaffinity` predictions, redocking RMSDs, and `5 ns` explicit-solvent OpenMM MD trajectories remain strictly bounded at `evidence_tier_ceiling = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, and `scientific_review = "not_established_by_this_tool"`. Nothing here measures experimental `IC50`/`Ki`/`Kd`, binding free energy (`dG`), `k_off`, cellular senolysis, or anti-aging benefit.
>
> **Execution & Review Note:** Live Stage C OpenMM CUDA MD was executed at `2.0 ns` (`4.0 fs` HMR) to fit Tesla T4 wall-clock windows cleanly (exact executed `md_params` are recorded in [`wave2_scorecard.json`](wave2_scorecard.json)). These agent-run analyses have not yet been independently reviewed by the repository owner.

---

## 1. Scientific Motivation & Compute Summary

In [Colab GPU Wave 1](../colab-wave1-complex-folding-2026-12-27/README.md), open-weight **Boltz-2 `2.2.1`** was evaluated on a 12-compound BCL-xL hard-negative panel (`5 active_control` BCL-xL inhibitors with `Ki/IC50 <= 1.1 nM` vs `5 inactive_control` MCL-1-selective BH3-mimetics with `Ki/IC50 > 10 µM`, plus `2 candidate` compounds: `venetoclax` and `fisetin`). **Colab Wave 2** tests three orthogonal physics/3D-CNN methods on the **exact same pinned experimental PDB references** and **exact same 12-compound panel**, adding an explicit **molecular-weight confounder baseline** so simple ligand-size bias is never confused with target specificity:

- **Stage A — Native Co-Crystal Redocking (5 PDBs):** `GNINA v1.3.3` (`gnina.cuda12.8.static`, SHA-256 `3340c1f49cd3c7c8...` verified before execution; `--exhaustiveness 16 --num_modes 9 --cnn_scoring rescore --seed 42`) starting from canonical SMILES + RDKit `ETKDGv3` 3D conformers (blind to crystal ligand geometry).
- **Stage B — Control-Aware BCL-xL Cross-Docking (2 crystal pockets × 12 compounds):** All 12 panel compounds docked into both `4QNQ` and `2YXJ`, benchmarked locally via `tools/docking_benchmark.py` (`ROC AUC`, `EF1%`, `EF5%`, `EF10%`) plus tie-aware `BEDROC(alpha=20)` across four separate scoring streams (`vina_affinity_kcal_mol`, `gnina_cnn_score`, `gnina_cnn_affinity`, and `mw_confounder_baseline`).
- **Stage C — Short Explicit-Solvent OpenMM CUDA MD (6 control-balanced complexes):** `OpenMM 8.6.1` (`CUDA` mixed precision on Tesla T4), `AMBER ff14SB` (`amber14-all.xml`) + `OpenFF 2.1.0` (`openff_unconstrained-2.1.0.offxml` via `openff-interchange 0.5.5.post1`) + `TIP3P` water + `0.15 M NaCl`, `300 K` / `1 bar`, `100 ps` NVT + `200 ps` NPT + **`2.0 ns`** production (`4.0 fs` timestep with `3.0 amu` hydrogen mass repartitioning, `seed=42`, `100 ps` reporting interval; adjusted from the `5.0 ns / 2.0 fs` manifest default to fit T4 wall-clock windows cleanly while keeping exact executed `md_params` recorded in `wave2_scorecard.json`).
- **Compute accounting (`within_ceiling: true`, `all_allocated_sessions_stopped_cleanly: true`):**
  - Stages A & B (`regen-w2-dock-cpu`, 8-vCPU High-RAM CPU VM, `0.26 CU/hr`, 84.9 min wall time): estimated dedicated share **`~0.37 CU`** (account-wide pool delta `2.3819 CU` during concurrent shared external T4 usage).
  - Stage C (`regen-w2-md-t4`, dedicated Tesla T4 GPU VM, `1.32 CU/hr`, 79.9 min wall time across initial 4/6 pass + 2/6 `--resume` pass): **`1.6514 CU`** (`2180.9813 -> 2179.3299 CU`).
  - Direct Wave 2 compute spend: **`~2.02 CU`** (`8.4959 CU` gross account-wide pool span across the full 6-hour window including concurrent sibling sessions, well below the `45.0 CU` Wave 2 ceiling). Both Wave 2 sessions were cleanly stopped with zero Wave 2 sessions left running.

---

## 2. Stage A — Native Co-Crystal Redocking Results (`GNINA v1.3.3`)

In-place heavy-atom symmetry-aware RMSD (`rdMolAlign.CalcRMS`, no ligand superposition) in the experimental receptor coordinate frame, starting from canonical SMILES + RDKit `ETKDGv3`:

| Target (PDB / CCD) | Family | Compound | Best Vina (kcal/mol) | Top `CNNscore` | RMSD Top-CNN (Å) | RMSD Top-Vina (Å) | Best-of-9 RMSD (Å) | `<= 2.0 Å` (Top-CNN / Top-Vina) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `4QNQ` / `1XJ` | BCL-xL | `navitoclax` | `-10.67` | `0.926` | `1.57` | `1.66` | `1.57` | **PASS / PASS** |
| `2YXJ` / `N3C` | BCL-xL | `abt737` | `-10.65` | `0.950` | `1.42` | `2.13` | `1.42` | **PASS / FAIL** (CNN rescue) |
| `3ZLR` / `X0B` | BCL-xL | `wehi539` | `-10.60` | `0.638` | `7.09` | `10.33` | `7.09` | FAIL / FAIL |
| `4QVX` / `3CQ` | BCL-xL | `a1155463` | `-11.08` | `0.852` | `11.48` | `11.48` | `8.05` | FAIL / FAIL |
| `1YET` / `GDM` | HSP90 | `geldanamycin` | `-7.50` | `0.477` | `6.47` | `4.67` | `4.67` | FAIL / FAIL |

**Key Stage A observations:**
- **2 / 5** passed `<= 2.0 Å` by top-CNN (`4QNQ`, `2YXJ`) vs **1 / 5** by top-Vina (`4QNQ` only). On `2YXJ`, GNINA 3D-CNN rescoring rescued pose selection from `2.13 Å` (Vina rank-1) to `1.42 Å` (CNN rank-1). Both receptors used for Stage B cross-docking (`4QNQ`, `2YXJ`) passed native redocking below `1.6 Å`.
- **Honest rigid-docking failure modes:** `3ZLR` (induced-fit / domain-swapped BCL-xL pocket) and `4QVX` (elongated BH3 groove where the docked ligand flipped orientation despite a high false-confident `CNNscore = 0.852`) failed rigid SMILES redocking. `1YET` (`geldanamycin`) illustrates a textbook **macrocycle ring-sampling limitation**: Vina/GNINA only rotates acyclic torsions, so an initial `ETKDGv3` 19-membered ring conformer cannot ring-flip to match the bound crystal macrocycle (`6.47 Å` CNN / `4.67 Å` Vina).

---

## 3. Stage B — Control-Aware BCL-xL Hard-Negative Cross-Docking vs Wave 1 `Boltz-2`

### 3A. Method-Level Control Benchmark (`5 active_control` vs `5 inactive_control`; `2 candidate` excluded)

| Scoring Method | Receptor / Model | Direction | `ROC AUC` | `BEDROC(alpha=20)` | `EF10%` | `small_control_set_warning` |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **`mw_confounder_baseline`** | Ligand MW only (confounder check) | `higher` | `0.6000` | `0.8806` | `2.0` | `true` |
| **`vina_affinity_kcal_mol`** | `4QNQ` (`GNINA v1.3.3` Vina term) | `lower` | `0.8800` | `0.9842` | `2.0` | `true` |
| **`gnina_cnn_affinity`** | `4QNQ` (`GNINA v1.3.3` CNNaffinity) | `higher` | `0.8000` | `0.9839` | `2.0` | `true` |
| **`gnina_cnn_score`** | `4QNQ` (`GNINA v1.3.3` CNNscore) | `higher` | `0.7200` | `0.9839` | `2.0` | `true` |
| **`vina_affinity_kcal_mol`** | `2YXJ` (`GNINA v1.3.3` Vina term) | `lower` | **`1.0000`** | **`1.0000`** | `2.0` | `true` |
| **`gnina_cnn_affinity`** | `2YXJ` (`GNINA v1.3.3` CNNaffinity) | `higher` | `0.8400` | `0.9976` | `2.0` | `true` |
| **`gnina_cnn_score`** | `2YXJ` (`GNINA v1.3.3` CNNscore) | `higher` | `0.7600` | `0.8827` | `2.0` | `true` |
| `boltz2_affinity_pred_value` | Wave 1 `Boltz-2 2.2.1` reference | `lower` | `1.0000` | — | `2.0` | `true` |
| `boltz2_affinity_probability_binary` | Wave 1 `Boltz-2 2.2.1` reference | `higher` | `1.0000` | — | `2.0` | `true` |
| `boltz2_complex_iptm` | Wave 1 `Boltz-2 2.2.1` reference | `higher` | `1.0000` | — | `2.0` | `true` |

### 3B. Per-Compound Cross-Docking Scores (`4QNQ` and `2YXJ`)

| Compound | Role | MW (Da) | `4QNQ` Vina (kcal/mol) | `4QNQ` `CNNscore` | `4QNQ` `CNNaff` | `2YXJ` Vina (kcal/mol) | `2YXJ` `CNNscore` | `2YXJ` `CNNaff` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `navitoclax` | `active_control` | `974.6` | `-10.67` | `0.926` | `9.03` | `-10.12` | `0.741` | `8.52` |
| `abt737` | `active_control` | `813.4` | `-9.83` | `0.901` | `8.41` | `-10.65` | `0.950` | `8.57` |
| `wehi539` | `active_control` | `583.7` | `-9.60` | `0.596` | `7.32` | `-9.47` | `0.728` | `7.59` |
| `a1155463` | `active_control` | `669.8` | `-9.32` | `0.795` | `7.60` | `-10.39` | `0.645` | `7.79` |
| `a1331852` | `active_control` | `658.8` | `-12.23` | `0.695` | `7.56` | `-11.34` | `0.552` | `7.92` |
| `s63845` | `inactive_control` | `829.3` | `-8.56` | `0.820` | `8.28` | `-9.13` | `0.269` | `7.84` |
| `azd5991` | `inactive_control` | `672.3` | `-9.08` | `0.161` | `6.68` | `-7.50` | `0.171` | `6.69` |
| `vu661013` | `inactive_control` | `712.7` | `-9.96` | `0.341` | `7.60` | `-9.00` | `0.356` | `7.84` |
| `mim1` | `inactive_control` | `347.4` | `-8.08` | `0.777` | `6.31` | `-8.21` | `0.700` | `6.02` |
| `umi77` | `inactive_control` | `468.4` | `-7.14` | `0.755` | `5.82` | `-8.82` | `0.770` | `5.97` |
| `venetoclax` | `candidate` | `868.5` | `-10.68` | `0.637` | `8.53` | `-11.69` | `0.788` | `8.86` |
| `fisetin` | `candidate` | `286.2` | `-8.09` | `0.887` | `6.12` | `-8.06` | `0.734` | `5.24` |

**Key Stage B observations & caveats:**
- Every docking metric outperformed the MW-only confounder baseline (`ROC AUC = 0.6000`) on both pockets (`0.7200`–`1.0000`), confirming that the MCL-1-selective hard-negative panel genuinely reduces trivial ligand-size confounding.
- **Physics Vina outperformed 3D-CNN `CNNscore` for cross-chemotype ranking:** Vina achieved `ROC AUC = 1.0000` on `2YXJ` and `0.8800` on `4QNQ`, whereas `CNNscore` dropped to `0.7600` (`2YXJ`) and `0.7200` (`4QNQ`) — notably over-scoring smaller/planar compounds (`mim1`, `umi77`, and exploratory flavonol `fisetin` at `CNNscore = 0.887` despite weak Vina `-8.09 kcal/mol` and `CNNaffinity = 6.12`) and `s63845` (`0.820` in `4QNQ`).
- **Selectivity-cliff caveat (matching Wave 1):** Both Vina (`-10.68` / `-11.69 kcal/mol`) and `CNNaffinity` (`8.53` / `8.86`) ranked the BCL-2-selective acylsulfonamide candidate `venetoclax` (weak BCL-xL `Ki ~ 48 nM`) on par with or stronger than `navitoclax` (`Ki <= 0.5 nM`).
- **Small-N & stereochemistry caveats:** With `N = 5` active vs `N = 5` inactive controls (`small_control_set_warning: true`), ROC-AUC and BEDROC differences are descriptive only (not statistically powered), and the shared Wave 1/2 panel uses PubChem `ConnectivitySMILES` without explicit `@`/`@@` stereocenters.

---

## 4. Stage C — Short Explicit-Solvent OpenMM CUDA MD (`2.0 ns`, Tesla T4)

Explicit-solvent `AMBER ff14SB` + `OpenFF 2.1.0` (`openff_unconstrained-2.1.0.offxml`) + `TIP3P` + `0.15 M NaCl`, `300 K / 1 bar`, `100 ps` NVT + `200 ps` NPT + `2.0 ns` production (`4.0 fs` timestep, `3.0 amu` HMR, `seed=42`). Tail metrics summarize the last 40% (`1.2–2.0 ns`, 8 frames).

| Complex ID | Role | Pose Source | Wall Time (s) | Tail Median Lig RMSD (Å) | Max Lig RMSD (Å) | Tail Median Rec Cα RMSD (Å) | Tail Pocket Contact Ret. (`<= 4.5 Å`) | Retained (`<= 3.0 Å`) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `4qnq_navitoclax` | `active_control` | `4QNQ` native redock (`1.57 Å`) | `521.8` | **`1.027`** | `1.401` | `0.914` | `66.5%` | `True` |
| `4qnq_a1155463` | `active_control` | `4QNQ` cross-dock | `741.1` | `2.236` | `2.751` | `1.053` | `51.5%` | `True` |
| `4qnq_s63845` | `inactive_control` | `4QNQ` cross-dock | `855.4` | `1.757` | `3.526` | `1.005` | `50.0%` | `True` |
| `4qnq_azd5991` | `inactive_control` | `4QNQ` cross-dock | `678.6` | **`3.522`** | **`4.441`** | `1.503` | **`26.2%`** | **`False`** |
| `4qnq_venetoclax` | `candidate` | `4QNQ` cross-dock | `510.7` | **`1.012`** | `1.891` | `0.919` | `69.2%` | `True` |
| `1yet_geldanamycin` | `active_control` | `1YET` native redock (`6.47 Å`)* | `970.7` | `1.599` | `1.826` | `1.355` | `44.5%` | `True` |

**Key Stage C observations & honest falsification lessons:**
- **Positive retention vs macrocyclic negative-control drift:** `4qnq_navitoclax` (`1.03 Å`, `66.5%` contacts) and its close structural analog `4qnq_venetoclax` (`1.01 Å`, `69.2%` contacts) stayed tightly anchored, while macrocyclic MCL-1-selective negative control **`4qnq_azd5991`** drifted out of the `4QNQ` groove (`3.52 Å` median / `4.44 Å` max, losing ~74% of initial pocket contacts -> `retained: False`).
- **Short-MD kinetic-trapping limitation (`4qnq_s63845`):** Despite being BCL-xL-inactive (`Ki > 10 µM`), MW-matched `s63845` remained kinetically trapped inside the hydrophobic `4QNQ` cleft over `2.0 ns` (median `1.76 Å`, though spiking to `3.53 Å` max). Short unbiased MD checks only gross local steric clashes and cannot replace free-energy methods (`FEP`/`TI`) or experimental binding assays.
- **Input-pose-dependence warning (`1yet_geldanamycin`):** Although `1yet_geldanamycin` started from a non-native `6.47 Å` macrocycle docking pose, it still relaxed stably around its own `t=0` pose (`1.60 Å` median RMSD from `t=0`). Local MD stability from `t=0` therefore cannot certify that an upstream docked pose matches a true crystallographic binding mode.

---

## 5. Engineering Fixes Uncovered During Live Colab Execution

1. **GNINA `v1.3.3` on Colab CUDA 13.0 hosts:** Colab runtimes ship `/usr/local/cuda-13.0`, while `gnina.cuda12.8.static` links against CUDA 12 shared libraries (`libcudart.so.12`, `libcublas.so.12`, `libcudnn.so.9`, etc.). [`run_docking_colab.py`](run_docking_colab.py) resolves isolated `nvidia-*-cu12` wheel libraries inside the session `.venv` and prepends them to `LD_LIBRARY_PATH` without modifying system libraries.
2. **Direct mmCIF ligand extraction:** BioPython PDB round-tripping mangled mmCIF ligand columns; `_prepare_receptor_and_native_ligand` now constructs RDKit `RWMol` + 3D conformers directly from mmCIF heavy-atom coordinates + `rdDetermineBonds.DetermineConnectivity` + `AllChem.AssignBondOrdersFromTemplate` (`5/5` crystal ligands verified exact).
3. **Pure-PyPI OpenFF 2.1.0 + AMBER ff14SB OpenMM XML (`< 8e-6 kJ/mol` parity):** Because `openmmforcefields` had its PyPI release yanked, [`run_md_rescore_colab.py`](run_md_rescore_colab.py) uses `openff-interchange` with `openff_unconstrained-2.1.0.offxml` (avoiding unconstrained ligand X–H bonds that occur when exporting from constrained `openff-2.1.0.offxml`) and serializes exact SMIRNOFF `ordering="smirnoff"` OpenMM XML verified to `< 8e-6 kJ/mol` vacuum parity across all 6 Stage C ligands inside combined `amber14-all.xml + amber14/tip3p.xml`, plus `_split_pdb_chain_breaks` for gapped crystal structures (`4QNQ`) and a hard `lig_cons_count >= lig_h_count` safety guard.
4. **Fail-closed `--resume` & receipt audit fix:** Both runners support SHA-256-verified deterministic `--resume`, and [`build_wave2_scorecard.py`](build_wave2_scorecard.py) was fixed to pass `cu_ceiling=` to `tools/colab_dispatch.py::audit_receipts`.

---

## 6. Files & Reproduction Steps

| File | Purpose |
| --- | --- |
| [`wave2_manifest.json`](wave2_manifest.json) | Pinned 5 PDB reference SHA-256s (matching Wave 1), pinned GNINA `v1.3.3` & fallback `v1.3.2` URLs/sizes/SHA-256s, 12-compound BCL-xL panel, 6-complex MD panel, `45.0 CU` ceiling, and epistemic boundaries. |
| [`wave2_scorecard.json`](wave2_scorecard.json) | Checked-in machine-readable Wave 2 scorecard verified against byte-identical docking & MD bundles, isolated `docking_benchmark.py` reports, `BEDROC(alpha=20)`, Wave 1 comparison, and Colab CU receipts. |
| [`run_docking_colab.py`](run_docking_colab.py) | Ephemeral Colab runner for Stages A & B (SHA-256-verified PDB refs & GNINA binary, `--no-gpu`/`--cpu`, `--resume`, per-ligand checkpointing). |
| [`run_md_rescore_colab.py`](run_md_rescore_colab.py) | Ephemeral Colab CUDA runner for Stage C (SHA-256-verified receptor PDBs & pose SDFs, OpenFF Interchange SMIRNOFF XML builder, `--production-ns`/`--timestep-fs`/`--hydrogen-mass-amu`, `--resume`). |
| [`build_wave2_scorecard.py`](build_wave2_scorecard.py) | Local 0-CU validator (`--check-manifest`) and scorecard assembler (isolated per-run `docking_benchmark.py` reports, `BEDROC(alpha=20)`, CU audit, atomic writes). |

```bash
# 0-CU manifest, PDB ref archive, and unit/invariant tests
python3 -B studies/colab-wave2-senolytic-docking-md-2026-12-29/build_wave2_scorecard.py --check-manifest
python3 -B -m unittest tests.test_colab_wave2_study -v

# 0-CU rebuild of scorecard from local data/structures/colab-wave2-{docking,md} outputs
python3 -B studies/colab-wave2-senolytic-docking-md-2026-12-29/build_wave2_scorecard.py \
  --out data/wave2_scorecard_rebuild.json
```

---

## 7. Credits & External Software / Data

- **Docking & CNN Scoring:** GNINA (`gnina/gnina` v1.3.3 / v1.3.2, McNutt et al., *J. Cheminform.* 2021) and AutoDock Vina scoring terms.
- **Molecular Dynamics:** OpenMM (`8.6.1`), OpenFF Toolkit (`0.19.1`), OpenFF Forcefields (`openff_unconstrained-2.1.0.offxml`), OpenFF Interchange (`0.5.5.post1`), and `PDBFixer` (`1.12.0`); HMR methodology following Hopkins et al. (*J. Chem. Theory Comput.* 2015).
- **Cheminformatics & Structure Parsing:** RDKit (`2026.03.6`), Biopython (`1.89`), RCSB PDB (`4QNQ`, `2YXJ`, `3ZLR`, `4QVX`, `1YET`), and PubChem / published assay literature cited in `wave2_manifest.json`.
- **Ranking Metrics:** Truchon & Bayly (2007) *J. Chem. Inf. Model.* 47:488–508 for BEDROC, plus `tools/docking_benchmark.py`.
