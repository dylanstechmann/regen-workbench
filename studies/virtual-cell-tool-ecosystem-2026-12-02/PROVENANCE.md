# Provenance — Cross-Portfolio Virtual-Cell & Bio Foundation-Model Ecosystem Study

Agent-built on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning
integration blueprint (`settlement-006` Phase 4.3) inside `regen-workbench`.
Programmatically reads and validates `config/foundation-models.json` via pure
Python standard library code (`tools/regen_foundation_models.py`), with zero ML
methods packages installed or imported, zero `.env` reads, zero network calls,
and zero host workspace paths.

## 1. Pinned Input Digests (`regen-workbench` Read-Only Inputs)

| Repo-Relative Path | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `config/foundation-models.json` | Canonical `regen-foundation-models/1` catalog (`11` entries: `7` virtual-cell + `4` provider) | 25,247 | `24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663` |
| `config/research-blueprints.json` | Supporting validator / adapter / Research Desk blueprints | 153,875 | `b41b690a5f866dd94b813003e2394a52b4ebf2b13919a190d66666937b8fd4f8` |
| `tools/regen_cellgemma.py` | Supporting validator / adapter / Research Desk blueprints | 32,208 | `ccf034dfd4f4d0d55d5d70dc343c596f11d1e9e6ac2b094a6099d3ab84cd5fb7` |
| `tools/regen_foundation_models.py` | Supporting validator / adapter / Research Desk blueprints | 31,793 | `d2e8781ea7340f0d77be3944ee513207f7c3f2372e3d24e324458cc26969da26` |

## 2. Explicit License-Review Matrix (`license_review_required: true` for all 11/11 entries)

No model weights are vendored in git. Before downloading any checkpoint or calling any
hosted endpoint, the owner must review and accept the upstream code, weight, and API terms:

| Model ID | Organization | Upstream ID | Declared License / Terms | Review Required | Upstream Reference |
| --- | --- | --- | --- | :---: | --- |
| `cellgemma-e4b` | Google DeepMind | `google/cellgemma-e4b` | Apache-2.0 | `true` | https://huggingface.co/google/cellgemma-e4b |
| `arc-state-st` | Arc Institute | `ArcInstitute/state (ST-Tahoe)` | Arc Research Institute State Model Non-Commercial License (review required) | `true` | https://github.com/ArcInstitute/state, https://huggingface.co/arcinstitute/ST-Tahoe |
| `arc-state-se` | Arc Institute | `ArcInstitute/state (arcinstitute/SE-600M)` | Arc Research Institute State Model Non-Commercial License (review required) | `true` | https://github.com/ArcInstitute/state, https://huggingface.co/arcinstitute/SE-600M |
| `arc-stack` | Arc Institute | `ArcInstitute/stack (arcinstitute/Stack-Large-Aligned)` | Arc Research Institute Stack Model Non-Commercial License (review required) | `true` | https://github.com/ArcInstitute/stack, https://huggingface.co/arcinstitute/Stack-Large-Aligned |
| `tahoe-x1` | Tahoe Therapeutics | `tahoebio/Tahoe-x1` | Apache-2.0 | `true` | https://github.com/tahoebio/Tahoe-x1, https://huggingface.co/tahoebio/Tahoe-x1 |
| `luna-epfl` | EPFL MLBio (Maria Brbić lab) | `mlbio-epfl/LUNA` | MIT (code) / verify specific weight card (e.g. CC BY-ND 4.0) | `true` | https://github.com/mlbio-epfl/LUNA |
| `c2s-scale` | van Dijk Lab (Yale) + Google Research/DeepMind | `vandijklab/cell2sentence` | Apache-2.0 (code) / CC-BY-4.0 weights (+ Gemma Terms of Use) | `true` | https://github.com/vandijklab/cell2sentence, https://huggingface.co/vandijklab |
| `nvidia-openfold3` | NVIDIA / OpenFold Consortium | `openfold/openfold3` | Apache-2.0 (OpenFold3) / NVIDIA BioNeMo NIM hosted terms (review required) | `true` | https://build.nvidia.com/openfold/openfold3 |
| `nvidia-boltz2` | NVIDIA / MIT Jameel Clinic & Recursion | `mit/boltz2` | MIT (upstream Boltz-2) / NVIDIA Community Model License & NIM terms (review required) | `true` | https://build.nvidia.com/mit/boltz2 |
| `japanfold-openfold3` | JapanFold / OpenFold Consortium | `openfold3` | Apache-2.0 (OpenFold3) / JapanFold hosted API terms (review required) | `true` | https://japanfold.com/ |
| `omtx-hosted-bio` | OMTX | `omtx.ai` | OMTX commercial / API terms of service (review required) | `true` | https://omtx.ai/ |

## 3. `16 GB VRAM` / `64 GB RAM` vs Hosted API Routing Ladder

All runs follow a strict four-rung compute & epistemic escalation ladder:

| Rung | Execution Mode | Models / Entrypoints | Hardware & Security Boundary |
| --- | --- | --- | --- |
| **Tier 0** | Experimental structure & curated baseline retrieval first | `regen pdb`, `regen afdb`, donor-grouped pseudobulk / linear PCA baselines | Zero GPU required; always establish experimental reference before de novo prediction. |
| **Tier 1** | Local `16 GB VRAM` / `64 GB RAM` compact or quantized inference | `cellgemma-e4b` (quantized / local SGLang loopback), `arc-state-se` (`SE-600M`), `tahoe-x1` (`Tx1-70M` / `Tx1-1B`), `c2s-scale` (`2B` / `Pythia-1b-pt`), `luna-epfl` (modest ROIs) | Explicit manual local invocation; loopback HTTP allowed ONLY for `local_sglang` (`127.0.0.1` / `localhost` / `::1`). |
| **Tier 2** | Explicit opt-in hosted CLI APIs (offloads >16 GB VRAM) | `regen fold-nvidia` (`NVIDIA_API_KEY`), `regen boltz2` (`NVIDIA_API_KEY`), `regen fold-japanfold` (`JAPANFOLD_API_KEY`), `regen cellgemma` (`CELLGEMMA_ENDPOINT_URL` / `NVIDIA_API_KEY` / `OMTX_API_KEY`) | HTTPS-only, `_NoRedirect`, bounded payloads, reads ONLY injected `os.environ` (never opens `.env`), never invoked via MCP or browser POST. |
| **Tier 3** | Manual cloud GPU batch runs (external to Desk) | `arc-state-st` (`ST-Tahoe`), `arc-stack` (`Stack-Large-Aligned`), `tahoe-x1` (`Tx1-3B`), `c2s-scale` (`27B`), large `luna-epfl` 3D volumes | Separate manual environment; artifacts imported back strictly as `in_silico_or_synthetic_only` with SHA-256 receipts. |

## 4. Strict Epistemic & Governance Guardrails

- `evidence_tier_ceiling`: **`in_silico_or_synthetic_only`** (on catalog root and all `11/11` model entries)
- `confirmatory_claim_allowed`: **`false`**
- `clinical_or_cosmetic_intervention_authorized`: **`false`**
- `scientific_review`: **`not_established_by_this_tool`**
- `empirical_hallmark_inflation_allowed`: **`false`** (never adds links to the `34` pending empirical `settlement-006` links)
- `remote_execution_via_mcp_or_desk_browser_allowed`: **`false`**
- `BG-001..015` remain **UNRESOLVED**, `sustainability` remains **`not_assessed`**, `physical_flight_ready=false`, `habitability_assessed=false`.
- Zero credentials read, logged, hashed, or written; `tools/data/research-progress.json` (`29/29`) remains byte-untouched.

## 5. Reproducibility

```bash
python3 -B studies/virtual-cell-tool-ecosystem-2026-12-02/build_virtual_cell_study.py emit
python3 -B studies/virtual-cell-tool-ecosystem-2026-12-02/build_virtual_cell_study.py check
```
