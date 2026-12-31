# Multi-Domain Virtual-Cell & Provider Dry-Run Fixture Pack (`settlement-007`)

> **AI-assisted personal hobby and learning dry-run fixtures for `regen-workbench`.**
> **Epistemic ceiling:** `evidence_tier = "in_silico_or_synthetic_only"` |
> `confirmatory_claim_allowed = false` |
> `clinical_or_cosmetic_intervention_authorized = false` |
> `scientific_review = "not_established_by_this_tool"`.
>
> All fixtures in this directory are **offline dry-run request schemas** anchored to real audited
> gene panels and datasets in `regen-workbench` and sibling repositories. They contain **zero**
> credentials, **zero** host filesystem paths, and **zero** bundled model weights. Validating a
> fixture writes no provenance receipts and makes no network requests.

## Fixture Inventory

| Fixture | Adapter | Schema | Audited Anchor & Negative Controls | Offline Validation Command |
| --- | --- | --- | --- | --- |
| `cellgemma-dental-ipspdl-screen.json` | `cellgemma` | `cellgemma-perturbation-request/1` | `PRJDB39888` (`HPS0381`) / `GSE306722` `POSTN`/`COL1A1`/`COL12A1`/`SCX`/`TNMD`/`MKX`/`ALPL`/`RUNX2`/`AMELX`/`DSPP` vs `GSE164241` `IL6`/`CXCL8` | `regen cellgemma validate examples/virtual_cells/cellgemma-dental-ipspdl-screen.json` |
| `cellgemma-mptr-fibroblast-safety.json` | `cellgemma` | `cellgemma-perturbation-request/1` | `GSE165177` MPTR / `GSE113957` `COL1A1`/`COL1A2`/`COL4A1` vs `POU5F1`/`SOX2`/`NANOG`/`LIN28A` (`E1` epigenetic safety lock) | `regen cellgemma validate examples/virtual_cells/cellgemma-mptr-fibroblast-safety.json` |
| `arc-state-st-dental-pdl.json` | `arc-state-st` | `arc-state-st-request/1` | `PRJDB39888` iPS-PDL perturbation transition (`state tx`) + non-targeting & linear-PCA baselines | `regen vc validate --adapter arc-state-st examples/virtual_cells/arc-state-st-dental-pdl.json` |
| `arc-state-se-gingival-batch.json` | `arc-state-se` | `arc-state-se-request/1` | `GSE164241` / `GSE173078` cross-donor gingival inflammation batch audit (`state emb` / `SE-600M`) | `regen vc validate --adapter arc-state-se examples/virtual_cells/arc-state-se-gingival-batch.json` |
| `arc-stack-ameloblast-niche.json` | `arc-stack` | `arc-stack-request/1` | `GSE307437` WTC-11 `DLX3`-KO ameloblast organoid 11-gene panel + label-shuffled null | `regen vc validate --adapter arc-stack examples/virtual_cells/arc-stack-ameloblast-niche.json` |
| `tahoe-x1-geroscience-panel.json` | `tahoe-x1` | `tahoe-x1-request/1` | `MTOR`/`BCL2`/`SRC`/`PRKAA1` compound panel + `CHEMBL575929` scaffold-split & primary non-cancer controls | `regen vc validate --adapter tahoe-x1 examples/virtual_cells/tahoe-x1-geroscience-panel.json` |
| `luna-periodontal-niche-3d.json` | `luna` | `luna-spatial-request/1` | `GSE306722` 3D cementum–PDL–alveolar-bone niche prior + coordinate-permutation null & histology non-substitution | `regen vc validate --adapter luna examples/virtual_cells/luna-periodontal-niche-3d.json` |
| `c2s-scale-senescence-sentence.json` | `c2s-scale` | `c2s-scale-request/1` | `GSE164241` rank-ordered cell sentence separating `CDKN1A`/`CDKN2A` Fridman arrest from `CCL2`/`CXCL8`/`IL6` SenMayo overlap | `regen vc validate --adapter c2s-scale examples/virtual_cells/c2s-scale-senescence-sentence.json` |
| `omtx-mtor-lula-screen.json` | `omtx` | `omtx-screen-request/1` | `CHEMBL2842` mTOR FRB fragment + Rapamycin / `CHEMBL575929` placeholder negative FP & PAINS controls (HTTPS-only) | `regen omtx validate examples/virtual_cells/omtx-mtor-lula-screen.json` |
| `bionemo-nim-preflight.json` | `bionemo-nim` | `bionemo-nim-request/1` | Unified NVIDIA BioNeMo NIM OpenFold3 / Boltz-2 / virtual-cell watch preflight (HTTPS-only) | `regen vc validate --adapter bionemo-nim examples/virtual_cells/bionemo-nim-preflight.json` |

## Important Placeholders & Pre-Live Checklist

1. **Resolve external identifiers before live runs:** Placeholder dataset references (`.h5ad` names), the `CHEMBL575929` dry-run placeholder SMILES, and the mTOR FRB fragment must be replaced with verified local/fetched assets (`regen uniprot`, `regen chembl`, `regen pdb`, `regen afdb`) before any live endpoint invocation.
2. **Review upstream model & provider licenses:** Every cataloged model carries `license_review_required: true` (including Arc Institute non-commercial terms, EPFL LUNA weight cards, Gemma Terms of Use, NVIDIA BioNeMo NIM terms, and OMTX commercial API terms).
3. **Never pass secrets in fixtures or CLI args:** Live runs read ONLY already-injected process `os.environ` variables (`*_ENDPOINT_URL`, `NVIDIA_API_KEY`, `OMTX_API_KEY`) and never open `.env`.
4. **Remote execution boundary:** Neither MCP (`tools/regen_mcp.py`) nor the Research Desk browser UI (`tools/regen_desk.py`) executes remote virtual-cell or hosted bio models.
