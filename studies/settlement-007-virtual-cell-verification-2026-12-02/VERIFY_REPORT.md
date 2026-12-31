# Settlement-007 Cross-Portfolio Virtual-Cell Fixture & Exchange Verification Report

> **AI-assisted personal hobby and learning verification study (`settlement-007` Phase 4.1, agent-run 2026-12-02; owner review pending).**
> Offline, zero-network, zero-`.env` verification of all **36 dry-run virtual-cell request fixtures**
> across **6 bio/bioprinting/cosmetic repositories** covering **9/9 canonical adapters**, plus
> **1 cross-language `bioprinting-workbench/research-exchange/1` bundle**.
>
> **Strict epistemic ceiling:** `evidence_tier = "in_silico_or_synthetic_only"`,
> `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`,
> `scientific_review = "not_established_by_this_tool"`, `0` host-path leaks, `0` `.env` reads,
> `0` virtual-cell hooks counted toward empirical `E1`–`E4` `longevity_links`, `0/12` `E4_human_or_lifespan`
> claims, and `epigenetic_alterations` locked at `E1_in_vitro_or_correlative`.

## Headline Verification Summary

- **Request fixtures validated:** `36/36` (`100%` `status == "valid"`, `10` local `regen-workbench` + `26` vendored partner fixtures).
- **Direct `regen_cellgemma.validate_file` parity:** `8/8` `cellgemma-perturbation-request/1` fixtures verified byte-identical across both `regen_virtual_cells.py` and `regen_cellgemma.py`.
- **OMTX HTTPS-only validation:** `4/4` `omtx-screen-request/1` fixtures validated with `allow_loopback_http=False` and `require_key=True` (`OMTX_API_KEY`).
- **Research Exchange bundle (`bioprinting-workbench`):** `validate_bundle` + `verify_artifact_files` (`4/4` verified, `0` failed) + `preview_import` (`0` conflicts) confirm exact cross-language canonical SHA-256 `884fec7753c9083b7259a49e72b89139c614fb56da578ebdf618827a3e935bf1` with all `4/4` `modelRuns` at `status == "unsupported-foreign"` and `publicationReviewStatus == "not-approved"`.
- **Hub Phase-3 cross-check (`habitat-resource-sandbox` commit `40d18eae`):** `35/35` hooks in `virtual-cell-adapter-readiness.csv` matched 1-to-1 across `6` repos and `9/9` canonical adapters (+ `1` documented companion `cellgemma` fixture in `regen-workbench` = `36` total), strictly separated from `39` unique empirical longevity links (`34` pending, `0` reviewed, `5` N/A, `7/12` non-thin, `5/12` thin, `0/12` `E4`, `counted_toward_empirical_longevity_links = 0`).
- **Canonical matrix digest (`VERIFICATION_MATRIX.json`):** `80573` B, SHA-256 `e3d35754d297e6ea75b78b1856fd933efdd8e308c223b8dcc440e6cf05a641b6`.

## Coverage by Repository (6 Bio / Bioprinting / Cosmetic Repos)

| Repository | Source Commit | Fixtures Valid | Hub Hooks (+Companion) | Bundle | Adapters Covered | Domain Tracks | Source Mode |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| `regen-workbench` | `3c3a583f` | `10/10` | 9 (+1) | 0 | 9 (`arc-stack`, `arc-state-se`, `arc-state-st`, `bionemo-nim`, `c2s-scale`, `cellgemma`, `luna`, `omtx`, `tahoe-x1`) | `mouth_teeth_gums_ligaments`, `regenerative_anti_aging` | Local (`examples/virtual_cells/`) |
| `bioprinting-workbench` | `32cd1369` | `4/4` | 4 | 1 | 4 (`arc-stack`, `arc-state-st`, `cellgemma`, `luna`) | `bioprinting` | Vendored byte-exact |
| `geroscience-compound-atlas` | `6cd6bfda` | `4/4` | 4 | 0 | 4 (`c2s-scale`, `cellgemma`, `omtx`, `tahoe-x1`) | `regenerative_anti_aging` | Vendored byte-exact |
| `base-editing-evidence` | `cc81ab0d` | `4/4` | 4 | 0 | 3 (`arc-stack`, `arc-state-st`, `cellgemma`) | `regenerative_anti_aging` | Vendored byte-exact |
| `anagen` | `91220e5d` | `8/8` | 8 | 0 | 8 (`arc-stack`, `arc-state-se`, `arc-state-st`, `c2s-scale`, `cellgemma`, `luna`, `omtx`, `tahoe-x1`) | `hair` | Vendored byte-exact |
| `iris-color-without-contacts` | `8186c5d1` | `6/6` | 6 | 0 | 6 (`arc-state-se`, `arc-state-st`, `cellgemma`, `luna`, `omtx`, `tahoe-x1`) | `iris` | Vendored byte-exact |

## Coverage by Canonical Adapter (9/9 Adapters)

| Canonical Adapter | Request Schema | Fixtures Valid | Hub Hooks | Repos Covered | Domain Tracks |
| --- | --- | ---: | ---: | --- | --- |
| `cellgemma` | `cellgemma-perturbation-request/1` | `8/8` | 7 | 6 (`anagen`, `base-editing-evidence`, `bioprinting-workbench`, `geroscience-compound-atlas`, `iris-color-without-contacts`, `regen-workbench`) | `bioprinting`, `hair`, `iris`, `mouth_teeth_gums_ligaments`, `regenerative_anti_aging` |
| `arc-state-st` | `arc-state-st-request/1` | `5/5` | 5 | 5 (`anagen`, `base-editing-evidence`, `bioprinting-workbench`, `iris-color-without-contacts`, `regen-workbench`) | `bioprinting`, `hair`, `iris`, `mouth_teeth_gums_ligaments`, `regenerative_anti_aging` |
| `arc-state-se` | `arc-state-se-request/1` | `3/3` | 3 | 3 (`anagen`, `iris-color-without-contacts`, `regen-workbench`) | `hair`, `iris`, `mouth_teeth_gums_ligaments` |
| `arc-stack` | `arc-stack-request/1` | `4/4` | 4 | 4 (`anagen`, `base-editing-evidence`, `bioprinting-workbench`, `regen-workbench`) | `bioprinting`, `hair`, `mouth_teeth_gums_ligaments`, `regenerative_anti_aging` |
| `tahoe-x1` | `tahoe-x1-request/1` | `4/4` | 4 | 4 (`anagen`, `geroscience-compound-atlas`, `iris-color-without-contacts`, `regen-workbench`) | `hair`, `iris`, `regenerative_anti_aging` |
| `luna` | `luna-spatial-request/1` | `4/4` | 4 | 4 (`anagen`, `bioprinting-workbench`, `iris-color-without-contacts`, `regen-workbench`) | `bioprinting`, `hair`, `iris`, `mouth_teeth_gums_ligaments` |
| `c2s-scale` | `c2s-scale-request/1` | `3/3` | 3 | 3 (`anagen`, `geroscience-compound-atlas`, `regen-workbench`) | `hair`, `regenerative_anti_aging` |
| `omtx` | `omtx-screen-request/1` | `4/4` | 4 | 4 (`anagen`, `geroscience-compound-atlas`, `iris-color-without-contacts`, `regen-workbench`) | `hair`, `iris`, `regenerative_anti_aging` |
| `bionemo-nim` | `bionemo-nim-request/1` | `1/1` | 1 | 1 (`regen-workbench`) | `regenerative_anti_aging` |

## Coverage by Domain Track (Regen/Anti-Aging, Bioprinting, Hair, Iris, Mouth/Dental)

| Domain Track | Fixtures Valid | Bundles | Repositories | Adapters Covered |
| --- | ---: | ---: | --- | --- |
| Regenerative Medicine & Anti-Aging | `13/13` | 0 | `base-editing-evidence`, `geroscience-compound-atlas`, `regen-workbench` | 7 (`arc-stack`, `arc-state-st`, `bionemo-nim`, `c2s-scale`, `cellgemma`, `omtx`, `tahoe-x1`) |
| Bioprinting & Spatial Construct Modeling | `4/4` | 1 | `bioprinting-workbench` | 4 (`arc-stack`, `arc-state-st`, `cellgemma`, `luna`) |
| Cosmetic Mini-Organ — Hair (`anagen`) | `8/8` | 0 | `anagen` | 8 (`arc-stack`, `arc-state-se`, `arc-state-st`, `c2s-scale`, `cellgemma`, `luna`, `omtx`, `tahoe-x1`) |
| Cosmetic Mini-Organ — Iris (`iris-color-without-contacts`) | `6/6` | 0 | `iris-color-without-contacts` | 6 (`arc-state-se`, `arc-state-st`, `cellgemma`, `luna`, `omtx`, `tahoe-x1`) |
| Oral / Mini-Organ — Mouth: Teeth, Gums & Periodontal Ligaments (`regen-workbench`) | `5/5` | 0 | `regen-workbench` | 5 (`arc-stack`, `arc-state-se`, `arc-state-st`, `cellgemma`, `luna`) |

## Complete 36-Fixture Verification Matrix & SHA-256 Pins

| # | Source Repo | Fixture Path | Adapter | `request_id` | Neg Ctrls | File SHA-256 | Canonical SHA-256 | Status |
| ---: | --- | --- | --- | --- | ---: | --- | --- | --- |
| 1 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-stack-dp-incontext.json` | `arc-stack` | `anagen-arc-stack-dp-incontext-v1` | 4 | `b6b5f88753d96dfff72e8562acadcf7e8ca9a8f65af20d2c12486d404ee3a01f` | `a9671ab0aee26e29f8177cee50062299320215fc8f85d13c4ea58fdd66b6fd5a` | `valid` |
| 2 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-state-se-scalp-donor-batch.json` | `arc-state-se` | `anagen-arc-state-se-scalp-donor-batch-v1` | 4 | `e35fba367eaa0d20eb7d1836a327670cb757b856eda62473eceb74283a0104b3` | `dcfe47f42b6b7a197c7c7e57f006c4c35c00459203090bad0e07fd085ac77162` | `valid` |
| 3 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/arc-state-st-follicle-niche.json` | `arc-state-st` | `anagen-arc-state-st-follicle-niche-v1` | 4 | `63d75e695b324e89599b2a336a2d2df809a783b692866768ecafff65f810ffd7` | `ebe7cae8c064da54abf52804564146531976c555232dbfdd9ceb2f6fdc166689` | `valid` |
| 4 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/c2s-scale-dp-bulge-sentence.json` | `c2s-scale` | `anagen-c2s-scale-dp-bulge-sentence-v1` | 4 | `767a75e5fc402e488fc9b0446be6ea564544a1d717477fbfa3ab8bea5fc738f4` | `05d8f9ae8e0127faf5f0b7811c6c0c25b81fa7b98904c4b24786ded3736dca27` | `valid` |
| 5 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-hair-dp-screen.json` | `cellgemma` | `anagen-cellgemma-hair-dp-screen-v1` | 4 | `4732f444324d51138b87854b5c96ea1cd032245824f14994c70241897443c93d` | `44a8cb6496cb4a07aa44e0638458e91c68171a8db06775a151c77c83ff989337` | `valid` |
| 6 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/luna-hair-follicle-niche-3d.json` | `luna` | `anagen-luna-hair-follicle-niche-3d-v1` | 4 | `f8ac5c13249336ec77a0f1f5be11f32e8dd6d5f35c25f4bdabad560f1b65b37f` | `a8b9d4ccc85402e870ca4bce8269174b2c07ebdc94519e737b4ec2f6798ed300` | `valid` |
| 7 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/omtx-ar-mpc1-screen.json` | `omtx` | `anagen-omtx-ar-mpc1-screen-v1` | 4 | `f62a3df74f51e0dccd5ea53f59951f20f95224164061a1091edd62388c27a096` | `c0b18e1c30475533325ea9a0bf0d04323212bc167f0c624ff4fe1842c217f4b9` | `valid` |
| 8 | `anagen` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-follicle-compounds.json` | `tahoe-x1` | `anagen-tahoe-x1-follicle-compounds-v1` | 4 | `e07a11e69558d0d773176d94820d34c535314c552a59a31a294f5b09aea955a9` | `ec5a6d475a611c2c307faf23ce7225505616d17bec08102e6e40d7c3947f3555` | `valid` |
| 9 | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/arc-stack-offtarget-context.json` | `arc-stack` | `base-editing-arc-stack-offtarget-context-v1` | 4 | `81b4bf8fc2853fbdb54ec11c3a40773065bed74f34c730866926cf91e1922438` | `13952e57aad74bf0e09cedec1dedfa3113a0c39a15a2fc16e082e6154ad06cea` | `valid` |
| 10 | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/arc-state-st-monogenic.json` | `arc-state-st` | `base-editing-arc-state-st-monogenic-v1` | 4 | `ac83742d134068a9e58ef029796b73b74e0f158869817d84fab1855555e0bdcb` | `5e92502f5c391439eaf2a0e421762a86b4425b89cd0201dfbf69a7ff48501284` | `valid` |
| 11 | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/cellgemma-crispr-a-hbg.json` | `cellgemma` | `base-editing-cellgemma-crispr-a-hbg-v1` | 4 | `9f633eb94c5d19aa892d24e4dd9f63e8e15137840da708432e9b1ac568dd91de` | `31ab7161444b4c0f33ec857c3dc212d793e2469fb202b6bd1c90d8fd035def80` | `valid` |
| 12 | `base-editing-evidence` | `examples/settlement-007/perturbation-pack/cellgemma-crispr-ko-pcsk9.json` | `cellgemma` | `base-editing-cellgemma-crispr-ko-pcsk9-v1` | 4 | `466377e9fc90af91b89ef33aa1a8112c8976c8d31d78306595df68caf1cb1bf7` | `6ced134d8edb819be43b6fdd99aaa18bd9dc15b95ce519d55d12d07b7e4f37cd` | `valid` |
| 13 | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/arc-stack-construct-context.json` | `arc-stack` | `arc-stack-construct-context-v1` | 4 | `a61a6530e4cb9a3606aaea012ce0756ab4d439317cf8c518233616a3dcb46221` | `a343855385c5aa316fdbcbcf0e63eecb3a1536612e8c383ab0a1c452cb6d2230` | `valid` |
| 14 | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/arc-state-st-construct-niche.json` | `arc-state-st` | `arc-state-st-construct-niche-v1` | 4 | `63e6cbea8b1f114d336e81b8ded35334381a257cb643a319aec338622e83752b` | `0c693bf183b753502916550309891593f1b5089fefb0eae00a989ad9c377acc4` | `valid` |
| 15 | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/cellgemma-scaffold-stress-screen.json` | `cellgemma` | `cellgemma-scaffold-stress-screen-v1` | 4 | `eda43a7a36c0223aaaed17245a484c9eec25532f2504aab3ad5604791cbbe900` | `32d67cb530efbb7ac782a73f7ad7b6bce58cb2d84bf3a36d7e0a4a80a99c5674` | `valid` |
| 16 | `bioprinting-workbench` | `examples/settlement-007/virtual-cell-exchange/luna-vascularized-construct-3d.json` | `luna` | `luna-vascularized-construct-3d-v1` | 3 | `bc9528ea1388e6b82c3cd742684bf6bc43d83fb6b664f288c0d75320cfcbbe04` | `0c2baf5bf9911275963cb03ed425deaf683d7eb17ecc6b8f0c43c073e73b3bd8` | `valid` |
| 17 | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/c2s-scale-geroscience-intake.json` | `c2s-scale` | `geroscience-c2s-scale-intake-v1` | 4 | `ac8cfc1ef68f122420fa1aec7815c088674e60e571bf3530e0d5b9195491d413` | `4bcb046473230458ecca4f8f42092a290a8b2dc766d707ffd0bf9e7fb1b5fd2e` | `valid` |
| 18 | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-geroscience-intake.json` | `cellgemma` | `geroscience-cellgemma-intake-v1` | 4 | `ebeedf9a66e6246f8ecc38038607552a6ff62db8e824d135ac84372af4b3a6d8` | `d8cdf95b9db6559e8f86966c5e75b1e869c55fe658fc4b56e9394903c16d4e34` | `valid` |
| 19 | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/omtx-mtor-lula-intake.json` | `omtx` | `geroscience-omtx-mtor-lula-intake-v1` | 4 | `34271a238234c378295a3704e825c79d1386096562c3f83bbec5f187843313c6` | `52d618ebbefaf29fe1d0d7b9706570fc29e0319f517ad981cd8567466e7631ba` | `valid` |
| 20 | `geroscience-compound-atlas` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-geroscience-intake.json` | `tahoe-x1` | `geroscience-tahoe-x1-intake-v1` | 4 | `2f8e74cc1009a351c6b9a662304e1a701c2dfa738e65418fe8b259dd795abf15` | `acbe9fde43f41ba92b38ae6cb9a2e5b587f191c7dabf3d2db70c15b98ecc601f` | `valid` |
| 21 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/arc-state-se-gse199013-donors.json` | `arc-state-se` | `arc-state-se-gse199013-donors-v1` | 4 | `f4050edf7c5c29f9048a94213d9ab2f63ef3b2506645529f5d290250e7597c38` | `fcf7efc07f1ddfe2c0024d3b7f39fc75940b1b049fc894ebb8184d6c7e18aceb` | `valid` |
| 22 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/arc-state-st-iris-selectivity.json` | `arc-state-st` | `arc-state-st-iris-selectivity-v1` | 5 | `271c1fa1a4e99ff8c8aae5fa5085a3565c5dd0eb099c6f8582bcd3d88bb610aa` | `aad108bf3e4b301b078d2f91af9880ddc5022ee39e2d8784ef0215dc18c68b7f` | `valid` |
| 23 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/cellgemma-iris-melanocyte.json` | `cellgemma` | `cellgemma-iris-stromal-melanocyte-v1` | 5 | `803c96f1a08e33a66d9df51cff98978d03d105e72e594c968f258f06002c219f` | `b7d60479c5e485b4ad24ad8be9b12381c178e5d7ebeae96fe8105ad87271b884` | `valid` |
| 24 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/luna-iris-stroma-ipe-3d.json` | `luna` | `luna-iris-stroma-ipe-3d-v1` | 4 | `4732072bf75f35847615d530c7e90cb19f45f08bb4832beeb8a4f3dbd4da8b62` | `114f413e7cafd5d690c3bb446725738871f4301ff1e92cfda481fe96e3ad8ffa` | `valid` |
| 25 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/omtx-tyr-tpcn2-screen.json` | `omtx` | `omtx-tyr-tpcn2-iris-screen-v1` | 5 | `e345251761e5bb454a0ce125f2eb95a39df0fb1a37a2d16c3bef6a9c1959b44b` | `59dcd92bcbde71133e5afe4eb2396a5f8124aeb3d0313d85bbd36a309454fc87` | `valid` |
| 26 | `iris-color-without-contacts` | `examples/settlement-007/virtual-cell-fixtures/tahoe-x1-iris-compounds.json` | `tahoe-x1` | `tahoe-x1-iris-compounds-v1` | 5 | `f3b1bda3061d5bcb88223efe54dea64a6edef934ff99ea869734c9370e3ba9eb` | `76298cfd0c92acec00f7cebb1631bdd7db87d277bbcae01b418df0a57d67b10f` | `valid` |
| 27 | `regen-workbench` | `examples/virtual_cells/arc-stack-ameloblast-niche.json` | `arc-stack` | `arc-stack-ameloblast-niche-v1` | 3 | `f99bf2a887975b26533cc413d6b8167d2bcbf6bfefd3187280b3a77b5f31af0b` | `6972296338b944a2ac8f375c3f1e18654f5f4c7cec07b964e726e5c97dcda6be` | `valid` |
| 28 | `regen-workbench` | `examples/virtual_cells/arc-state-se-gingival-batch.json` | `arc-state-se` | `arc-state-se-gingival-batch-v1` | 3 | `d7cd00881f68bda575cdeb1b3d1a8fb542e82dc19b0f0f0f3190d99f7fcae9ee` | `e430bac0a517bac1a769ed1437573125aa327ea48de20c2dc2818d8b647897c2` | `valid` |
| 29 | `regen-workbench` | `examples/virtual_cells/arc-state-st-dental-pdl.json` | `arc-state-st` | `arc-state-st-dental-pdl-v1` | 4 | `3a55964bc507ab2184fbc1af9e7842a25087aaf0e9bde9f0dd158de6a2bb824c` | `8e1b00229a20f91f1e064cdb155a194600f4daea33e6acbed3855c7fa879ad69` | `valid` |
| 30 | `regen-workbench` | `examples/virtual_cells/bionemo-nim-preflight.json` | `bionemo-nim` | `bionemo-nim-preflight-v1` | 4 | `1dfd7209c8d79d56791119b4216dc85c1f53b7890bb21a40f7352377ba56d4c5` | `764605572e7ba9bf3571ca198b81d97d2e397a4796cfbe856f2a104ac17e938b` | `valid` |
| 31 | `regen-workbench` | `examples/virtual_cells/c2s-scale-senescence-sentence.json` | `c2s-scale` | `c2s-scale-senescence-sentence-v1` | 4 | `68ee0f6cd0ddb9d59bef263c256ad56d6fb5f2287e0f0213266532fb7638944f` | `36c4580a2c4b252bd49a23cc917aad23c7084b189a5a5c11e24836e4438ee17a` | `valid` |
| 32 | `regen-workbench` | `examples/virtual_cells/cellgemma-dental-ipspdl-screen.json` | `cellgemma` | `cellgemma-dental-ipspdl-screen-v1` | 4 | `42a31707972b57279b4cd5e49c3d06fb71414a22c42408336932255e709f2734` | `f92c1f6f06aaeaf39eae40a74f590c2e37dc8461e3fe62da5c53f1c47879d286` | `valid` |
| 33 | `regen-workbench` | `examples/virtual_cells/cellgemma-mptr-fibroblast-safety.json` | `cellgemma` | `cellgemma-mptr-fibroblast-safety-v1` | 4 | `e690f9c4073cb3fe1372ac4c6c36eb8078e34173be077119cd2a23ffdbe999d3` | `da39b22ee4d95f76e9847c58a0287ae66ad9ee6e5f1fb1582ad874e524bb2f26` | `valid` |
| 34 | `regen-workbench` | `examples/virtual_cells/luna-periodontal-niche-3d.json` | `luna` | `luna-periodontal-niche-3d-v1` | 3 | `046bef3283d7f4f91a703845319e56b9e4f5bb9b4979253a54af30e6d90a4068` | `77fcc7cee855b91e5a5b88cde21fdbb8a73e22894b0418559a3298359dd9ee54` | `valid` |
| 35 | `regen-workbench` | `examples/virtual_cells/omtx-mtor-lula-screen.json` | `omtx` | `omtx-mtor-lula-screen-v1` | 4 | `402015e5162afd92c8baef0c40ec9b026c6ee916121e30a01420511b6ff8a79d` | `a7df0faad97a9e59b6cd15cc39b7d50c2ffb96b49c8ffe5c263e13b9946ffe8c` | `valid` |
| 36 | `regen-workbench` | `examples/virtual_cells/tahoe-x1-geroscience-panel.json` | `tahoe-x1` | `tahoe-x1-geroscience-panel-v1` | 4 | `10e89b3445c4b6a7eca08d364152e6a19481ca9965ad6a246743179e97de9e73` | `ca95b63edfbb3b7369bffdfc667974463d7eb347ea4f43ad268ebd5d3dc1faf6` | `valid` |

## Bioprinting Research Exchange Bundle Verification (`bioprinting-workbench/research-exchange/1`)

- **Vendored bundle path:** `vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/bundle.json` (`14443` B, file SHA-256 `3cff6b67dd222241d83042abe0577b2b644e0b4b9e0526278742db9d190d838e`)
- **Cross-language canonical SHA-256 (`tools/bioprint_exchange.py`):** `884fec7753c9083b7259a49e72b89139c614fb56da578ebdf618827a3e935bf1` (`cross_language_canonical_digest_parity = true`)
- **Artifact verification (`verify_artifact_files`):** `4/4` verified (`art-luna-vascularized-construct-3d, art-cellgemma-scaffold-stress-screen, art-arc-state-st-construct-niche, art-arc-stack-construct-context`), `0` failed.
- **Import preview (`preview_import` on empty state):** `16` creates, `0` conflicts, `0` blocked reasons.
- **Epistemic & safety boundaries:** `modelRuns[].status = "unsupported-foreign"` (`4/4`), `publicationReviewStatus = "not-approved"`, `evidence[].sourceClass = "synthetic-fixture"`, `reviewState = "unreviewed"`, `claimsTissueViability = false`, `claimsPrintability = false`.

## Host-Side Owner Review & Opt-In Readiness Commands

This study runs **100% offline** with zero network requests and zero `.env` reads. Before running any
opt-in endpoint inference on a host machine with owner-injected process environment variables, run
`regen vc status` / `regen omtx status` (via `tools/regen.py` or `tools/regen`) to inspect presence-only
readiness without ever reading `.env`:

```bash
# 1. Re-verify all 36 fixtures, bioprinting bundle, Hub parity, and byte-exact artifacts offline
python3 -B studies/settlement-007-virtual-cell-verification-2026-12-02/verify_portfolio_fixtures.py check

# 2. Inspect registered adapters and presence-only process environment readiness (NEVER reads .env)
python3 -B tools/regen.py vc list      # alias: regen vc list
python3 -B tools/regen.py vc status    # alias: regen vc status
python3 -B tools/regen.py omtx status  # alias: regen omtx status

# 3. Spot-check individual fixtures offline via CLI
python3 -B tools/regen.py vc validate --adapter cellgemma examples/virtual_cells/cellgemma-dental-ipspdl-screen.json
python3 -B tools/regen.py omtx validate examples/virtual_cells/omtx-mtor-lula-screen.json
```

### Pre-Live Owner Gate Checklist

1. **License review (`license_review_required: true`):** Confirm upstream model and provider terms (Apache-2.0, Gemma Terms of Use, Arc Non-Commercial License, EPFL LUNA weight card, NVIDIA BioNeMo NIM terms, and OMTX commercial API terms) before downloading weights or calling remote APIs.
2. **Replace dry-run placeholders before live execution:** Resolve placeholder `.h5ad` filenames, placeholder `CHEMBL575929` and `TPC2-A1-P` SMILES, and sequence fragments with verified local/fetched assets.
3. **Inject credentials strictly via process `os.environ`:** `regen vc` / `regen omtx` / `regen cellgemma` never read `.env`, never log credentials, and remain excluded from MCP tools and Research Desk browser POST.
4. **Preserve epistemic separation:** Every virtual-cell or hosted bio prediction remains permanently capped at `in_silico_or_synthetic_only` with `confirmatory_claim_allowed = false` and `clinical_or_cosmetic_intervention_authorized = false`.
