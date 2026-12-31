# Provenance — Settlement-007 Cross-Portfolio Virtual-Cell Verification Study

Agent-run on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning
verification study (`settlement-007` Phase 4.1). All 29 vendored files under `vendored/`
were copied byte-for-byte from their sibling repositories at the exact commits recorded
below; `regen-workbench`'s 10 local fixtures under `examples/virtual_cells/` are
validated directly in place. Zero sibling repository files were modified, zero network
requests were made, zero `.env` files were read, and zero ML packages were installed.

## Source Repositories & Pinned Revisions

| Repository | Branch | Pinned Commit SHA | Role in Study |
| --- | --- | --- | --- |
| `habitat-resource-sandbox` | `agy/settlement-007` | `40d18eaeb1788e1d1f865927a2727a3983df0671` | Hub Phase-3 `allocation.json` & `virtual-cell-adapter-readiness.csv` |
| `regen-workbench` | `agy/settlement-007` | `3c3a583f308a1ca0f04c122aa60da3ee49fc0977` | Local validators (`tools/regen_virtual_cells.py`, `tools/regen_cellgemma.py`, `tools/bioprint_exchange.py`) & 10 local fixtures |
| `bioprinting-workbench` | `agy/settlement-007` | `32cd136916e53e5060c38f96394fd707768dde2d` | Research Exchange `bundle.json` + 4 bioprinting fixtures |
| `geroscience-compound-atlas` | `agy/settlement-007` | `6cd6bfda463ad7d43b7aadeb1fbc1cb7e8414755` | 4 geroscience virtual-cell intake fixtures |
| `base-editing-evidence` | `agy/settlement-007` | `cc81ab0d37d34be70add9b96082d3fa4cb0660a2` | 4 audited-target CRISPR perturbation fixtures |
| `anagen` | `agy/settlement-007` | `91220e5d4d88c2be6be6de26acc0dbb5f17e9fe6` | 8 hair-follicle / dermal-papilla virtual-cell fixtures |
| `iris-color-without-contacts` | `agy/settlement-007` | `8186c5d1a4d4373e6ec561d03bbcadc6f2a61185` | 6 `GSE199013` iris melanocyte virtual-cell fixtures (`G0..G7 not_met`) |

## Byte-Exact Vendored Inputs (`vendored/`, 29 Files)

| Vendored Path | Source Repo | Source Repo-Relative Path | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | --- | --- | ---: | --- |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/arc-stack-dp-incontext.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-stack-dp-incontext.json` | `request_fixture` | 2189 | `b6b5f88753d96dfff72e8562acadcf7e8ca9a8f65af20d2c12486d404ee3a01f` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/arc-state-se-scalp-donor-batch.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-state-se-scalp-donor-batch.json` | `request_fixture` | 1531 | `e35fba367eaa0d20eb7d1836a327670cb757b856eda62473eceb74283a0104b3` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/arc-state-st-follicle-niche.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-state-st-follicle-niche.json` | `request_fixture` | 1818 | `63d75e695b324e89599b2a336a2d2df809a783b692866768ecafff65f810ffd7` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/c2s-scale-dp-bulge-sentence.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/c2s-scale-dp-bulge-sentence.json` | `request_fixture` | 1786 | `767a75e5fc402e488fc9b0446be6ea564544a1d717477fbfa3ab8bea5fc738f4` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/cellgemma-hair-dp-screen.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-hair-dp-screen.json` | `request_fixture` | 1807 | `4732f444324d51138b87854b5c96ea1cd032245824f14994c70241897443c93d` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/luna-hair-follicle-niche-3d.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/luna-hair-follicle-niche-3d.json` | `request_fixture` | 1731 | `f8ac5c13249336ec77a0f1f5be11f32e8dd6d5f35c25f4bdabad560f1b65b37f` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/omtx-ar-mpc1-screen.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/omtx-ar-mpc1-screen.json` | `request_fixture` | 2497 | `f62a3df74f51e0dccd5ea53f59951f20f95224164061a1091edd62388c27a096` |
| `vendored/anagen/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-follicle-compounds.json` | `anagen` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-follicle-compounds.json` | `request_fixture` | 2757 | `e07a11e69558d0d773176d94820d34c535314c552a59a31a294f5b09aea955a9` |
| `vendored/base-editing-evidence/examples/settlement-007/perturbation-pack/arc-stack-offtarget-context.json` | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/arc-stack-offtarget-context.json` | `request_fixture` | 2126 | `81b4bf8fc2853fbdb54ec11c3a40773065bed74f34c730866926cf91e1922438` |
| `vendored/base-editing-evidence/examples/settlement-007/perturbation-pack/arc-state-st-monogenic.json` | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/arc-state-st-monogenic.json` | `request_fixture` | 1861 | `ac83742d134068a9e58ef029796b73b74e0f158869817d84fab1855555e0bdcb` |
| `vendored/base-editing-evidence/examples/settlement-007/perturbation-pack/cellgemma-crispr-a-hbg.json` | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/cellgemma-crispr-a-hbg.json` | `request_fixture` | 1701 | `9f633eb94c5d19aa892d24e4dd9f63e8e15137840da708432e9b1ac568dd91de` |
| `vendored/base-editing-evidence/examples/settlement-007/perturbation-pack/cellgemma-crispr-ko-pcsk9.json` | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/cellgemma-crispr-ko-pcsk9.json` | `request_fixture` | 1804 | `466377e9fc90af91b89ef33aa1a8112c8976c8d31d78306595df68caf1cb1bf7` |
| `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/arc-stack-construct-context.json` | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/arc-stack-construct-context.json` | `request_fixture` | 2086 | `a61a6530e4cb9a3606aaea012ce0756ab4d439317cf8c518233616a3dcb46221` |
| `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/arc-state-st-construct-niche.json` | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/arc-state-st-construct-niche.json` | `request_fixture` | 1788 | `63e6cbea8b1f114d336e81b8ded35334381a257cb643a319aec338622e83752b` |
| `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/bundle.json` | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/bundle.json` | `research_exchange_bundle` | 14443 | `3cff6b67dd222241d83042abe0577b2b644e0b4b9e0526278742db9d190d838e` |
| `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/cellgemma-scaffold-stress-screen.json` | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/cellgemma-scaffold-stress-screen.json` | `request_fixture` | 1769 | `eda43a7a36c0223aaaed17245a484c9eec25532f2504aab3ad5604791cbbe900` |
| `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/luna-vascularized-construct-3d.json` | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/luna-vascularized-construct-3d.json` | `request_fixture` | 1702 | `bc9528ea1388e6b82c3cd742684bf6bc43d83fb6b664f288c0d75320cfcbbe04` |
| `vendored/geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/c2s-scale-geroscience-intake.json` | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/c2s-scale-geroscience-intake.json` | `request_fixture` | 1822 | `ac8cfc1ef68f122420fa1aec7815c088674e60e571bf3530e0d5b9195491d413` |
| `vendored/geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/cellgemma-geroscience-intake.json` | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-geroscience-intake.json` | `request_fixture` | 1802 | `ebeedf9a66e6246f8ecc38038607552a6ff62db8e824d135ac84372af4b3a6d8` |
| `vendored/geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/omtx-mtor-lula-intake.json` | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/omtx-mtor-lula-intake.json` | `request_fixture` | 2484 | `34271a238234c378295a3704e825c79d1386096562c3f83bbec5f187843313c6` |
| `vendored/geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-geroscience-intake.json` | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-geroscience-intake.json` | `request_fixture` | 3379 | `2f8e74cc1009a351c6b9a662304e1a701c2dfa738e65418fe8b259dd795abf15` |
| `vendored/hub/allocation.json` | `habitat-resource-sandbox` | `examples/settlement-007/allocation/allocation.json` | `hub_allocation` | 1728183 | `976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f` |
| `vendored/hub/virtual-cell-adapter-readiness.csv` | `habitat-resource-sandbox` | `examples/settlement-007/allocation/virtual-cell-adapter-readiness.csv` | `hub_virtual_cell_csv` | 23778 | `605e65825de56c6bb4addf41485259c586b21506045d67b1b9cf2b53d1494fa7` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/arc-state-se-gse199013-donors.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/arc-state-se-gse199013-donors.json` | `request_fixture` | 2109 | `f4050edf7c5c29f9048a94213d9ab2f63ef3b2506645529f5d290250e7597c38` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/arc-state-st-iris-selectivity.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/arc-state-st-iris-selectivity.json` | `request_fixture` | 2301 | `271c1fa1a4e99ff8c8aae5fa5085a3565c5dd0eb099c6f8582bcd3d88bb610aa` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/cellgemma-iris-melanocyte.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-iris-melanocyte.json` | `request_fixture` | 2342 | `803c96f1a08e33a66d9df51cff98978d03d105e72e594c968f258f06002c219f` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/luna-iris-stroma-ipe-3d.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/luna-iris-stroma-ipe-3d.json` | `request_fixture` | 2172 | `4732072bf75f35847615d530c7e90cb19f45f08bb4832beeb8a4f3dbd4da8b62` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/omtx-tyr-tpcn2-screen.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/omtx-tyr-tpcn2-screen.json` | `request_fixture` | 3563 | `e345251761e5bb454a0ce125f2eb95a39df0fb1a37a2d16c3bef6a9c1959b44b` |
| `vendored/iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-iris-compounds.json` | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-iris-compounds.json` | `request_fixture` | 3015 | `f3b1bda3061d5bcb88223efe54dea64a6edef934ff99ea869734c9370e3ba9eb` |

## Local `regen-workbench` Fixtures Validated In-Place (10 Files)

| Repo-Relative Path | Adapter | Bytes | File SHA-256 (UTF-8, LF) | Canonical SHA-256 |
| --- | --- | ---: | --- | --- |
| `examples/virtual_cells/arc-stack-ameloblast-niche.json` | `arc-stack` | 1830 | `f99bf2a887975b26533cc413d6b8167d2bcbf6bfefd3187280b3a77b5f31af0b` | `6972296338b944a2ac8f375c3f1e18654f5f4c7cec07b964e726e5c97dcda6be` |
| `examples/virtual_cells/arc-state-se-gingival-batch.json` | `arc-state-se` | 1275 | `d7cd00881f68bda575cdeb1b3d1a8fb542e82dc19b0f0f0f3190d99f7fcae9ee` | `e430bac0a517bac1a769ed1437573125aa327ea48de20c2dc2818d8b647897c2` |
| `examples/virtual_cells/arc-state-st-dental-pdl.json` | `arc-state-st` | 1461 | `3a55964bc507ab2184fbc1af9e7842a25087aaf0e9bde9f0dd158de6a2bb824c` | `8e1b00229a20f91f1e064cdb155a194600f4daea33e6acbed3855c7fa879ad69` |
| `examples/virtual_cells/bionemo-nim-preflight.json` | `bionemo-nim` | 1500 | `1dfd7209c8d79d56791119b4216dc85c1f53b7890bb21a40f7352377ba56d4c5` | `764605572e7ba9bf3571ca198b81d97d2e397a4796cfbe856f2a104ac17e938b` |
| `examples/virtual_cells/c2s-scale-senescence-sentence.json` | `c2s-scale` | 1701 | `68ee0f6cd0ddb9d59bef263c256ad56d6fb5f2287e0f0213266532fb7638944f` | `36c4580a2c4b252bd49a23cc917aad23c7084b189a5a5c11e24836e4438ee17a` |
| `examples/virtual_cells/cellgemma-dental-ipspdl-screen.json` | `cellgemma` | 1702 | `42a31707972b57279b4cd5e49c3d06fb71414a22c42408336932255e709f2734` | `f92c1f6f06aaeaf39eae40a74f590c2e37dc8461e3fe62da5c53f1c47879d286` |
| `examples/virtual_cells/cellgemma-mptr-fibroblast-safety.json` | `cellgemma` | 1622 | `e690f9c4073cb3fe1372ac4c6c36eb8078e34173be077119cd2a23ffdbe999d3` | `da39b22ee4d95f76e9847c58a0287ae66ad9ee6e5f1fb1582ad874e524bb2f26` |
| `examples/virtual_cells/luna-periodontal-niche-3d.json` | `luna` | 1491 | `046bef3283d7f4f91a703845319e56b9e4f5bb9b4979253a54af30e6d90a4068` | `77fcc7cee855b91e5a5b88cde21fdbb8a73e22894b0418559a3298359dd9ee54` |
| `examples/virtual_cells/omtx-mtor-lula-screen.json` | `omtx` | 2143 | `402015e5162afd92c8baef0c40ec9b026c6ee916121e30a01420511b6ff8a79d` | `a7df0faad97a9e59b6cd15cc39b7d50c2ffb96b49c8ffe5c263e13b9946ffe8c` |
| `examples/virtual_cells/tahoe-x1-geroscience-panel.json` | `tahoe-x1` | 2904 | `10e89b3445c4b6a7eca08d364152e6a19481ca9965ad6a246743179e97de9e73` | `ca95b63edfbb3b7369bffdfc667974463d7eb347ea4f43ad268ebd5d3dc1faf6` |

## Emitted Verification Artifacts (Deterministic)

| Artifact | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `VERIFICATION_MATRIX.json` | Canonical machine-readable 36-fixture + 1-bundle + Hub cross-check matrix (`settlement-007-virtual-cell-verification-matrix/1`) | 80573 | `e3d35754d297e6ea75b78b1856fd933efdd8e308c223b8dcc440e6cf05a641b6` |
| `VERIFY_REPORT.md` | Human-readable verification summary, adapter/domain tables & host-side CLI guide | 21486 | `41057afb8279fce8626d39e741ffab309fdc1837aa6265db658263dfd672d649` |

## Credits & Boundary Guarantee

- **Upstream software & model releases credited (unexecuted schemas only):** Google CellGemma (`google/cellgemma-e4b`), Arc Institute State (`arcinstitute/ST-Tahoe`, `arcinstitute/SE-600M`), Arc Institute Stack (`Stack-Large-Aligned`), Tahoe-x1 (`tahoebio/Tahoe-x1`), EPFL MLBio LUNA (`mlbio-epfl/LUNA`), van Dijk Lab C2S-Scale (`vandijklab/cell2sentence`), NVIDIA BioNeMo NIM (`openfold/openfold3`, `mit/boltz2`), and OMTX (`omtx.ai`).
- **Hallmarks taxonomy credit:** López-Otín et al. (2023), *Cell* 186(2):243–278, `doi:10.1016/j.cell.2022.11.001`.
- **Strict non-overclaiming & hygiene invariants:** `100%` of 36 fixtures validated offline with `evidence_tier = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, `scientific_review = "not_established_by_this_tool"`, `0` host filesystem path leaks, `0` CR bytes, `0` `.env` reads, `0` network calls, `0` virtual-cell hooks counted toward empirical longevity links, `0/12` `E4_human_or_lifespan` claims, and `epigenetic_alterations` locked at `E1_in_vitro_or_correlative`.
