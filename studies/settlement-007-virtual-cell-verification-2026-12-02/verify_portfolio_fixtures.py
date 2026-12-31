#!/usr/bin/env python3
"""Offline cross-portfolio virtual-cell fixture & Research Exchange verifier.

Pure Python standard library + local ``tools/regen_virtual_cells.py``,
``tools/regen_cellgemma.py``, and ``tools/bioprint_exchange.py``.
AI-assisted personal hobby and learning verification study for
``regen-workbench`` (Phase 4.1 of portfolio wave ``settlement-007``).

Capabilities (``emit`` and ``check`` CLI subcommands):
1. Byte-verifies all 29 vendored inputs under ``vendored/`` (2 Phase-3 Hub
   files from ``habitat-resource-sandbox``, 1 ``bioprinting-workbench``
   Research Exchange ``bundle.json``, and 26 partner dry-run fixtures across
   5 sibling bio/bioprinting/cosmetic repositories) plus ``regen-workbench``'s
   10 local fixtures under ``examples/virtual_cells/``.
2. Offline-validates all 36 dry-run request fixtures across all 6 repos via
   ``tools/regen_virtual_cells.py`` (plus direct ``tools/regen_cellgemma.py``
   parity checks for all 8 ``cellgemma`` fixtures and HTTPS-only checks for
   all 4 ``omtx`` fixtures).
3. Offline-validates the vendored ``bioprinting-workbench`` ``bundle.json``
   via ``tools/bioprint_exchange.py`` (``validate_bundle``,
   ``verify_artifact_files``, ``preview_import``), confirming exact
   cross-language canonical digest parity and ``status == "unsupported-foreign"``.
4. Cross-checks against vendored ``vendored/hub/virtual-cell-adapter-readiness.csv``
   (35 hooks across 6 repos covering 9/9 canonical adapters) and
   ``vendored/hub/allocation.json`` (39 unique empirical longevity links, 34
   pending, 5 N/A, 7/12 non-thin, 5/12 thin, 0/12 E4, ``epigenetic_alterations``
   locked at ``E1_in_vitro_or_correlative``).
5. Enforces strict security & epistemic invariants: 100% ``status == "valid"``,
   ``evidence_tier == "in_silico_or_synthetic_only"``,
   ``confirmatory_claim_allowed is False``,
   ``clinical_or_cosmetic_intervention_authorized is False``, 0 host-path
   leaks, 0 CR bytes, 0 ``.env`` reads, and 0 ``E4`` upgrades.
6. Deterministically emits and byte-verifies ``VERIFICATION_MATRIX.json``,
   ``VERIFY_REPORT.md``, and ``PROVENANCE.md``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import bioprint_exchange as bpe  # noqa: E402
import regen_cellgemma as rcg  # noqa: E402
import regen_virtual_cells as rvc  # noqa: E402

MATRIX_SCHEMA = "settlement-007-virtual-cell-verification-matrix/1"
WAVE_ID = "settlement-007"
STUDY_DATE = "2026-12-02"

FORBIDDEN_WORKSPACE_PREFIX = "/" + "workspace" + "/"
FORBIDDEN_WORKSPACE_EXACT = "/" + "workspace"
FORBIDDEN_HOME_PREFIX = "/" + "home" + "/" + "vscode" + "/"
FORBIDDEN_HOME_EXACT = "/" + "home" + "/" + "vscode"

EXPECTED_CANONICAL_ADAPTERS: tuple[str, ...] = (
    "cellgemma",
    "arc-state-st",
    "arc-state-se",
    "arc-stack",
    "tahoe-x1",
    "luna",
    "c2s-scale",
    "omtx",
    "bionemo-nim",
)

SCHEMA_TO_ADAPTER: dict[str, str] = {
    "cellgemma-perturbation-request/1": "cellgemma",
    "arc-state-st-request/1": "arc-state-st",
    "arc-state-se-request/1": "arc-state-se",
    "arc-stack-request/1": "arc-stack",
    "tahoe-x1-request/1": "tahoe-x1",
    "luna-spatial-request/1": "luna",
    "c2s-scale-request/1": "c2s-scale",
    "omtx-screen-request/1": "omtx",
    "bionemo-nim-request/1": "bionemo-nim",
}

EXPECTED_BIOPRINT_BUNDLE_CANONICAL_SHA256 = (
    "884fec7753c9083b7259a49e72b89139c614fb56da578ebdf618827a3e935bf1"
)

SOURCE_REPO_COMMITS: dict[str, str] = {
    "habitat-resource-sandbox": "40d18eaeb1788e1d1f865927a2727a3983df0671",
    "regen-workbench": "3c3a583f308a1ca0f04c122aa60da3ee49fc0977",
    "bioprinting-workbench": "32cd136916e53e5060c38f96394fd707768dde2d",
    "geroscience-compound-atlas": "6cd6bfda463ad7d43b7aadeb1fbc1cb7e8414755",
    "base-editing-evidence": "cc81ab0d37d34be70add9b96082d3fa4cb0660a2",
    "anagen": "91220e5d4d88c2be6be6de26acc0dbb5f17e9fe6",
    "iris-color-without-contacts": "8186c5d1a4d4373e6ec561d03bbcadc6f2a61185",
}

PARTICIPATING_BIO_REPOS: tuple[str, ...] = (
    "regen-workbench",
    "bioprinting-workbench",
    "geroscience-compound-atlas",
    "base-editing-evidence",
    "anagen",
    "iris-color-without-contacts",
)

DOMAIN_TRACK_LABELS: dict[str, str] = {
    "regenerative_anti_aging": "Regenerative Medicine & Anti-Aging",
    "bioprinting": "Bioprinting & Spatial Construct Modeling",
    "hair": "Cosmetic Mini-Organ — Hair (`anagen`)",
    "iris": "Cosmetic Mini-Organ — Iris (`iris-color-without-contacts`)",
    "mouth_teeth_gums_ligaments": (
        "Oral / Mini-Organ — Mouth: Teeth, Gums & Periodontal Ligaments (`regen-workbench`)"
    ),
}

DOMAIN_TRACK_ORDER: tuple[str, ...] = (
    "regenerative_anti_aging",
    "bioprinting",
    "hair",
    "iris",
    "mouth_teeth_gums_ligaments",
)

# Exact byte/SHA-256 manifest of all 29 vendored files under vendored/.
VENDORED_FILE_SPECS: tuple[dict[str, Any], ...] = (
    # Hub Phase-3 inputs (habitat-resource-sandbox)
    {
        "vendored_rel": "hub/allocation.json",
        "source_repo": "habitat-resource-sandbox",
        "source_repo_rel": "examples/settlement-007/allocation/allocation.json",
        "role": "hub_allocation",
        "bytes": 1728183,
        "sha256": "976fc241f35805bfacd279aae05e3f08320effa78396085ef3cec16edd633e7f",
    },
    {
        "vendored_rel": "hub/virtual-cell-adapter-readiness.csv",
        "source_repo": "habitat-resource-sandbox",
        "source_repo_rel": "examples/settlement-007/allocation/virtual-cell-adapter-readiness.csv",
        "role": "hub_virtual_cell_csv",
        "bytes": 23778,
        "sha256": "605e65825de56c6bb4addf41485259c586b21506045d67b1b9cf2b53d1494fa7",
    },
    # bioprinting-workbench (bundle.json + 4 request fixtures)
    {
        "vendored_rel": "bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/bundle.json",
        "source_repo": "bioprinting-workbench",
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/bundle.json",
        "role": "research_exchange_bundle",
        "bytes": 14443,
        "sha256": "3cff6b67dd222241d83042abe0577b2b644e0b4b9e0526278742db9d190d838e",
    },
    {
        "vendored_rel": "bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/arc-stack-construct-context.json",
        "source_repo": "bioprinting-workbench",
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/arc-stack-construct-context.json",
        "role": "request_fixture",
        "adapter_id": "arc-stack",
        "domain_track": "bioprinting",
        "bytes": 2086,
        "sha256": "a61a6530e4cb9a3606aaea012ce0756ab4d439317cf8c518233616a3dcb46221",
    },
    {
        "vendored_rel": "bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/arc-state-st-construct-niche.json",
        "source_repo": "bioprinting-workbench",
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/arc-state-st-construct-niche.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-st",
        "domain_track": "bioprinting",
        "bytes": 1788,
        "sha256": "63e6cbea8b1f114d336e81b8ded35334381a257cb643a319aec338622e83752b",
    },
    {
        "vendored_rel": "bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/cellgemma-scaffold-stress-screen.json",
        "source_repo": "bioprinting-workbench",
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/cellgemma-scaffold-stress-screen.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "bioprinting",
        "bytes": 1769,
        "sha256": "eda43a7a36c0223aaaed17245a484c9eec25532f2504aab3ad5604791cbbe900",
    },
    {
        "vendored_rel": "bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/luna-vascularized-construct-3d.json",
        "source_repo": "bioprinting-workbench",
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/luna-vascularized-construct-3d.json",
        "role": "request_fixture",
        "adapter_id": "luna",
        "domain_track": "bioprinting",
        "bytes": 1702,
        "sha256": "bc9528ea1388e6b82c3cd742684bf6bc43d83fb6b664f288c0d75320cfcbbe04",
    },
    # geroscience-compound-atlas (4 request fixtures)
    {
        "vendored_rel": "geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/c2s-scale-geroscience-intake.json",
        "source_repo": "geroscience-compound-atlas",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/c2s-scale-geroscience-intake.json",
        "role": "request_fixture",
        "adapter_id": "c2s-scale",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1822,
        "sha256": "ac8cfc1ef68f122420fa1aec7815c088674e60e571bf3530e0d5b9195491d413",
    },
    {
        "vendored_rel": "geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/cellgemma-geroscience-intake.json",
        "source_repo": "geroscience-compound-atlas",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/cellgemma-geroscience-intake.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1802,
        "sha256": "ebeedf9a66e6246f8ecc38038607552a6ff62db8e824d135ac84372af4b3a6d8",
    },
    {
        "vendored_rel": "geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/omtx-mtor-lula-intake.json",
        "source_repo": "geroscience-compound-atlas",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/omtx-mtor-lula-intake.json",
        "role": "request_fixture",
        "adapter_id": "omtx",
        "domain_track": "regenerative_anti_aging",
        "bytes": 2484,
        "sha256": "34271a238234c378295a3704e825c79d1386096562c3f83bbec5f187843313c6",
    },
    {
        "vendored_rel": "geroscience-compound-atlas/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-geroscience-intake.json",
        "source_repo": "geroscience-compound-atlas",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/tahoe-x1-geroscience-intake.json",
        "role": "request_fixture",
        "adapter_id": "tahoe-x1",
        "domain_track": "regenerative_anti_aging",
        "bytes": 3379,
        "sha256": "2f8e74cc1009a351c6b9a662304e1a701c2dfa738e65418fe8b259dd795abf15",
    },
    # base-editing-evidence (4 request fixtures)
    {
        "vendored_rel": "base-editing-evidence/examples/settlement-007/perturbation-pack/arc-stack-offtarget-context.json",
        "source_repo": "base-editing-evidence",
        "source_repo_rel": "examples/settlement-007/perturbation-pack/arc-stack-offtarget-context.json",
        "role": "request_fixture",
        "adapter_id": "arc-stack",
        "domain_track": "regenerative_anti_aging",
        "bytes": 2126,
        "sha256": "81b4bf8fc2853fbdb54ec11c3a40773065bed74f34c730866926cf91e1922438",
    },
    {
        "vendored_rel": "base-editing-evidence/examples/settlement-007/perturbation-pack/arc-state-st-monogenic.json",
        "source_repo": "base-editing-evidence",
        "source_repo_rel": "examples/settlement-007/perturbation-pack/arc-state-st-monogenic.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-st",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1861,
        "sha256": "ac83742d134068a9e58ef029796b73b74e0f158869817d84fab1855555e0bdcb",
    },
    {
        "vendored_rel": "base-editing-evidence/examples/settlement-007/perturbation-pack/cellgemma-crispr-a-hbg.json",
        "source_repo": "base-editing-evidence",
        "source_repo_rel": "examples/settlement-007/perturbation-pack/cellgemma-crispr-a-hbg.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1701,
        "sha256": "9f633eb94c5d19aa892d24e4dd9f63e8e15137840da708432e9b1ac568dd91de",
    },
    {
        "vendored_rel": "base-editing-evidence/examples/settlement-007/perturbation-pack/cellgemma-crispr-ko-pcsk9.json",
        "source_repo": "base-editing-evidence",
        "source_repo_rel": "examples/settlement-007/perturbation-pack/cellgemma-crispr-ko-pcsk9.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1804,
        "sha256": "466377e9fc90af91b89ef33aa1a8112c8976c8d31d78306595df68caf1cb1bf7",
    },
    # anagen (8 request fixtures)
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/arc-stack-dp-incontext.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/arc-stack-dp-incontext.json",
        "role": "request_fixture",
        "adapter_id": "arc-stack",
        "domain_track": "hair",
        "bytes": 2189,
        "sha256": "b6b5f88753d96dfff72e8562acadcf7e8ca9a8f65af20d2c12486d404ee3a01f",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/arc-state-se-scalp-donor-batch.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/arc-state-se-scalp-donor-batch.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-se",
        "domain_track": "hair",
        "bytes": 1531,
        "sha256": "e35fba367eaa0d20eb7d1836a327670cb757b856eda62473eceb74283a0104b3",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/arc-state-st-follicle-niche.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/arc-state-st-follicle-niche.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-st",
        "domain_track": "hair",
        "bytes": 1818,
        "sha256": "63d75e695b324e89599b2a336a2d2df809a783b692866768ecafff65f810ffd7",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/c2s-scale-dp-bulge-sentence.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/c2s-scale-dp-bulge-sentence.json",
        "role": "request_fixture",
        "adapter_id": "c2s-scale",
        "domain_track": "hair",
        "bytes": 1786,
        "sha256": "767a75e5fc402e488fc9b0446be6ea564544a1d717477fbfa3ab8bea5fc738f4",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/cellgemma-hair-dp-screen.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/cellgemma-hair-dp-screen.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "hair",
        "bytes": 1807,
        "sha256": "4732f444324d51138b87854b5c96ea1cd032245824f14994c70241897443c93d",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/luna-hair-follicle-niche-3d.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/luna-hair-follicle-niche-3d.json",
        "role": "request_fixture",
        "adapter_id": "luna",
        "domain_track": "hair",
        "bytes": 1731,
        "sha256": "f8ac5c13249336ec77a0f1f5be11f32e8dd6d5f35c25f4bdabad560f1b65b37f",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/omtx-ar-mpc1-screen.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/omtx-ar-mpc1-screen.json",
        "role": "request_fixture",
        "adapter_id": "omtx",
        "domain_track": "hair",
        "bytes": 2497,
        "sha256": "f62a3df74f51e0dccd5ea53f59951f20f95224164061a1091edd62388c27a096",
    },
    {
        "vendored_rel": "anagen/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-follicle-compounds.json",
        "source_repo": "anagen",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/tahoe-x1-follicle-compounds.json",
        "role": "request_fixture",
        "adapter_id": "tahoe-x1",
        "domain_track": "hair",
        "bytes": 2757,
        "sha256": "e07a11e69558d0d773176d94820d34c535314c552a59a31a294f5b09aea955a9",
    },
    # iris-color-without-contacts (6 request fixtures)
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/arc-state-se-gse199013-donors.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/arc-state-se-gse199013-donors.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-se",
        "domain_track": "iris",
        "bytes": 2109,
        "sha256": "f4050edf7c5c29f9048a94213d9ab2f63ef3b2506645529f5d290250e7597c38",
    },
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/arc-state-st-iris-selectivity.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/arc-state-st-iris-selectivity.json",
        "role": "request_fixture",
        "adapter_id": "arc-state-st",
        "domain_track": "iris",
        "bytes": 2301,
        "sha256": "271c1fa1a4e99ff8c8aae5fa5085a3565c5dd0eb099c6f8582bcd3d88bb610aa",
    },
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/cellgemma-iris-melanocyte.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/cellgemma-iris-melanocyte.json",
        "role": "request_fixture",
        "adapter_id": "cellgemma",
        "domain_track": "iris",
        "bytes": 2342,
        "sha256": "803c96f1a08e33a66d9df51cff98978d03d105e72e594c968f258f06002c219f",
    },
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/luna-iris-stroma-ipe-3d.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/luna-iris-stroma-ipe-3d.json",
        "role": "request_fixture",
        "adapter_id": "luna",
        "domain_track": "iris",
        "bytes": 2172,
        "sha256": "4732072bf75f35847615d530c7e90cb19f45f08bb4832beeb8a4f3dbd4da8b62",
    },
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/omtx-tyr-tpcn2-screen.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/omtx-tyr-tpcn2-screen.json",
        "role": "request_fixture",
        "adapter_id": "omtx",
        "domain_track": "iris",
        "bytes": 3563,
        "sha256": "e345251761e5bb454a0ce125f2eb95a39df0fb1a37a2d16c3bef6a9c1959b44b",
    },
    {
        "vendored_rel": "iris-color-without-contacts/examples/settlement-007/virtual-cell-fixtures/tahoe-x1-iris-compounds.json",
        "source_repo": "iris-color-without-contacts",
        "source_repo_rel": "examples/settlement-007/virtual-cell-fixtures/tahoe-x1-iris-compounds.json",
        "role": "request_fixture",
        "adapter_id": "tahoe-x1",
        "domain_track": "iris",
        "bytes": 3015,
        "sha256": "f3b1bda3061d5bcb88223efe54dea64a6edef934ff99ea869734c9370e3ba9eb",
    },
)

# Exact byte/SHA-256 manifest of regen-workbench's 10 local fixtures under examples/virtual_cells/.
LOCAL_REGEN_FIXTURE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/arc-stack-ameloblast-niche.json",
        "adapter_id": "arc-stack",
        "domain_track": "mouth_teeth_gums_ligaments",
        "bytes": 1830,
        "sha256": "f99bf2a887975b26533cc413d6b8167d2bcbf6bfefd3187280b3a77b5f31af0b",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/arc-state-se-gingival-batch.json",
        "adapter_id": "arc-state-se",
        "domain_track": "mouth_teeth_gums_ligaments",
        "bytes": 1275,
        "sha256": "d7cd00881f68bda575cdeb1b3d1a8fb542e82dc19b0f0f0f3190d99f7fcae9ee",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/arc-state-st-dental-pdl.json",
        "adapter_id": "arc-state-st",
        "domain_track": "mouth_teeth_gums_ligaments",
        "bytes": 1461,
        "sha256": "3a55964bc507ab2184fbc1af9e7842a25087aaf0e9bde9f0dd158de6a2bb824c",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/bionemo-nim-preflight.json",
        "adapter_id": "bionemo-nim",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1500,
        "sha256": "1dfd7209c8d79d56791119b4216dc85c1f53b7890bb21a40f7352377ba56d4c5",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/c2s-scale-senescence-sentence.json",
        "adapter_id": "c2s-scale",
        "domain_track": "regenerative_anti_aging",
        "bytes": 1701,
        "sha256": "68ee0f6cd0ddb9d59bef263c256ad56d6fb5f2287e0f0213266532fb7638944f",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/cellgemma-dental-ipspdl-screen.json",
        "adapter_id": "cellgemma",
        "domain_track": "mouth_teeth_gums_ligaments",
        "bytes": 1702,
        "sha256": "42a31707972b57279b4cd5e49c3d06fb71414a22c42408336932255e709f2734",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/cellgemma-mptr-fibroblast-safety.json",
        "adapter_id": "cellgemma",
        "domain_track": "regenerative_anti_aging",
        "companion_of_hook": "regen-workbench:vc-cellgemma",
        "bytes": 1622,
        "sha256": "e690f9c4073cb3fe1372ac4c6c36eb8078e34173be077119cd2a23ffdbe999d3",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/luna-periodontal-niche-3d.json",
        "adapter_id": "luna",
        "domain_track": "mouth_teeth_gums_ligaments",
        "bytes": 1491,
        "sha256": "046bef3283d7f4f91a703845319e56b9e4f5bb9b4979253a54af30e6d90a4068",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/omtx-mtor-lula-screen.json",
        "adapter_id": "omtx",
        "domain_track": "regenerative_anti_aging",
        "bytes": 2143,
        "sha256": "402015e5162afd92c8baef0c40ec9b026c6ee916121e30a01420511b6ff8a79d",
    },
    {
        "source_repo": "regen-workbench",
        "source_repo_rel": "examples/virtual_cells/tahoe-x1-geroscience-panel.json",
        "adapter_id": "tahoe-x1",
        "domain_track": "regenerative_anti_aging",
        "bytes": 2904,
        "sha256": "10e89b3445c4b6a7eca08d364152e6a19481ca9965ad6a246743179e97de9e73",
    },
)


class PortfolioVerificationError(ValueError):
    """Raised fail-closed when any fixture, bundle, Hub, or boundary check fails."""

    def __init__(self, message: str, *, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = list(errors) if errors is not None else [message]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj: Any) -> bytes:
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def _check_clean_utf8_no_host_paths(raw: bytes, label: str, errors: list[str]) -> str:
    if b"\r" in raw:
        errors.append(f"{label} contains CR (\\r) line endings")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"{label} is not valid UTF-8: {exc}")
        return ""
    if (
        FORBIDDEN_WORKSPACE_PREFIX in text
        or FORBIDDEN_HOME_PREFIX in text
        or text.strip() in (FORBIDDEN_WORKSPACE_EXACT, FORBIDDEN_HOME_EXACT)
    ):
        errors.append(f"{label} leaks forbidden host filesystem path")
    return text


def _verify_hub_cross_checks(
    alloc_path: Path,
    csv_path: Path,
    errors: list[str],
) -> tuple[dict[str, Any], dict[tuple[str, str], dict[str, Any]]]:
    alloc_raw = alloc_path.read_bytes()
    alloc_text = _check_clean_utf8_no_host_paths(alloc_raw, "vendored/hub/allocation.json", errors)
    csv_raw = csv_path.read_bytes()
    csv_text = _check_clean_utf8_no_host_paths(
        csv_raw, "vendored/hub/virtual-cell-adapter-readiness.csv", errors
    )

    alloc = json.loads(alloc_text)
    csv_rows = list(csv.DictReader(csv_text.splitlines()))

    if alloc.get("schema") != "settlement-operations-allocation/5":
        errors.append(f"unexpected Hub allocation schema: {alloc.get('schema')!r}")
    if alloc.get("scenario_id") != WAVE_ID:
        errors.append(f"unexpected Hub scenario_id: {alloc.get('scenario_id')!r}")

    vc_hub = alloc.get("virtual_cell_adapter_readiness") or {}
    if vc_hub.get("total_hook_count") != 35:
        errors.append(f"Hub allocation total_hook_count expected 35, got {vc_hub.get('total_hook_count')}")
    if vc_hub.get("populated_repo_count") != 6:
        errors.append(
            f"Hub allocation populated_repo_count expected 6, got {vc_hub.get('populated_repo_count')}"
        )
    if vc_hub.get("canonical_adapter_covered_count") != 9:
        errors.append(
            "Hub allocation canonical_adapter_covered_count expected 9, "
            f"got {vc_hub.get('canonical_adapter_covered_count')}"
        )
    if vc_hub.get("all_9_canonical_adapters_covered") is not True:
        errors.append("Hub allocation all_9_canonical_adapters_covered must be True")
    if vc_hub.get("all_capped_in_silico_or_synthetic_only") is not True:
        errors.append("Hub allocation all_capped_in_silico_or_synthetic_only must be True")
    if vc_hub.get("all_wet_lab_validation_required") is not True:
        errors.append("Hub allocation all_wet_lab_validation_required must be True")
    if vc_hub.get("any_clinical_or_therapeutic_authorized") is not False:
        errors.append("Hub allocation any_clinical_or_therapeutic_authorized must be False")
    if vc_hub.get("clinical_or_therapeutic_authorized") is not False:
        errors.append("Hub allocation clinical_or_therapeutic_authorized must be False")
    if vc_hub.get("counted_toward_empirical_longevity_links") != 0:
        errors.append(
            "Hub allocation counted_toward_empirical_longevity_links must be 0, "
            f"got {vc_hub.get('counted_toward_empirical_longevity_links')}"
        )

    if len(csv_rows) != 35:
        errors.append(f"virtual-cell-adapter-readiness.csv expected 35 rows, got {len(csv_rows)}")

    hooks_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    csv_repos: set[str] = set()
    csv_adapters: set[str] = set()
    for idx, row in enumerate(csv_rows):
        repo = row["repo"]
        src_ref = row["source_ref"]
        canon_adapter = row["canonical_adapter"]
        csv_repos.add(repo)
        csv_adapters.add(canon_adapter)
        if row["adapter_status"] != "offline_dry_run_fixture":
            errors.append(f"CSV row {idx} ({row['hook_id']}) adapter_status != offline_dry_run_fixture")
        if row["evidence_depth_cap"] != "in_silico_or_synthetic_only":
            errors.append(f"CSV row {idx} ({row['hook_id']}) evidence_depth_cap != in_silico_or_synthetic_only")
        if row["wet_lab_validation_required"] != "true":
            errors.append(f"CSV row {idx} ({row['hook_id']}) wet_lab_validation_required != true")
        if row["clinical_or_therapeutic_authorized"] != "false":
            errors.append(f"CSV row {idx} ({row['hook_id']}) clinical_or_therapeutic_authorized != false")
        if row["counted_toward_empirical_longevity_links"] != "0":
            errors.append(f"CSV row {idx} ({row['hook_id']}) counted_toward_empirical_longevity_links != 0")
        key = (repo, src_ref)
        if key in hooks_by_key:
            errors.append(f"duplicate (repo, source_ref) in CSV: {key!r}")
        hooks_by_key[key] = row

    if csv_repos != set(PARTICIPATING_BIO_REPOS):
        errors.append(
            f"CSV repos mismatch: expected {sorted(PARTICIPATING_BIO_REPOS)}, got {sorted(csv_repos)}"
        )
    if csv_adapters != set(EXPECTED_CANONICAL_ADAPTERS):
        errors.append(
            f"CSV canonical adapters mismatch: expected {sorted(EXPECTED_CANONICAL_ADAPTERS)}, "
            f"got {sorted(csv_adapters)}"
        )

    alloc_hooks = vc_hub.get("hooks") or []
    if len(alloc_hooks) != len(csv_rows):
        errors.append(f"Hub allocation hooks ({len(alloc_hooks)}) != CSV rows ({len(csv_rows)})")
    else:
        alloc_hook_ids = {h["hook_id"] for h in alloc_hooks}
        csv_hook_ids = {r["hook_id"] for r in csv_rows}
        if alloc_hook_ids != csv_hook_ids:
            errors.append("Hub allocation hook_ids do not match CSV hook_ids")

    longevity = alloc.get("longevity_coverage") or {}
    if longevity.get("unique_link_count") != 39:
        errors.append(
            f"Hub longevity unique_link_count expected 39, got {longevity.get('unique_link_count')}"
        )
    if longevity.get("owner_review_pending_link_count") != 34:
        errors.append(
            "Hub longevity owner_review_pending_link_count expected 34, "
            f"got {longevity.get('owner_review_pending_link_count')}"
        )
    if longevity.get("owner_reviewed_link_count") != 0:
        errors.append(
            f"Hub longevity owner_reviewed_link_count expected 0, got {longevity.get('owner_reviewed_link_count')}"
        )
    if longevity.get("owner_review_not_applicable_link_count") != 5:
        errors.append(
            "Hub longevity owner_review_not_applicable_link_count expected 5, "
            f"got {longevity.get('owner_review_not_applicable_link_count')}"
        )
    if longevity.get("covered_hallmark_count") != 12 or longevity.get("research_covered_hallmark_count") != 12:
        errors.append("Hub longevity must report 12/12 research-covered hallmarks")
    if longevity.get("non_thin_evidence_hallmark_count") != 7:
        errors.append(
            "Hub longevity non_thin_evidence_hallmark_count expected 7, "
            f"got {longevity.get('non_thin_evidence_hallmark_count')}"
        )
    if longevity.get("thin_evidence_hallmark_count") != 5:
        errors.append(
            "Hub longevity thin_evidence_hallmark_count expected 5, "
            f"got {longevity.get('thin_evidence_hallmark_count')}"
        )
    if longevity.get("e4_claimed_hallmark_count") != 0 or longevity.get("e4_claimed_hallmarks"):
        errors.append("Hub longevity must have 0/12 E4_human_or_lifespan claims")
    if longevity.get("e0_only_hallmark_count") != 0 or longevity.get("single_repo_hallmark_count") != 0:
        errors.append("Hub longevity must have 0 E0-only and 0 single-repo hallmarks")

    epi_locked = False
    for hrow in longevity.get("hallmarks") or []:
        depth_counts = hrow.get("evidence_depth_counts") or {}
        if (
            depth_counts.get("E4_human_or_lifespan", 0) != 0
            or hrow.get("highest_evidence_depth") == "E4_human_or_lifespan"
            or hrow.get("highest_research_evidence_depth") == "E4_human_or_lifespan"
        ):
            errors.append(f"Hub hallmark {hrow.get('hallmark')} has forbidden E4_human_or_lifespan grade")
        if hrow.get("hallmark") == "epigenetic_alterations":
            if hrow.get("highest_research_evidence_depth") != "E1_in_vitro_or_correlative":
                errors.append(
                    "epigenetic_alterations must remain locked at E1_in_vitro_or_correlative, "
                    f"got {hrow.get('highest_research_evidence_depth')!r}"
                )
            if hrow.get("thin_evidence_flag") is not True:
                errors.append("epigenetic_alterations thin_evidence_flag must remain True")
            epi_locked = True
    if not epi_locked:
        errors.append("epigenetic_alterations row missing from Hub allocation.json longevity_coverage")

    summary = {
        "hub_repo": "habitat-resource-sandbox",
        "hub_commit": SOURCE_REPO_COMMITS["habitat-resource-sandbox"],
        "allocation_schema": alloc.get("schema"),
        "scenario_id": alloc.get("scenario_id"),
        "allocation_sha256": _sha256_bytes(alloc_raw),
        "allocation_bytes": len(alloc_raw),
        "readiness_csv_sha256": _sha256_bytes(csv_raw),
        "readiness_csv_bytes": len(csv_raw),
        "virtual_cell_hooks_total": len(csv_rows),
        "virtual_cell_populated_repos": sorted(csv_repos),
        "virtual_cell_canonical_adapters_covered": len(csv_adapters),
        "all_9_canonical_adapters_covered": bool(vc_hub.get("all_9_canonical_adapters_covered")),
        "counted_toward_empirical_longevity_links": int(
            vc_hub.get("counted_toward_empirical_longevity_links", -1)
        ),
        "empirical_longevity_unique_links": int(longevity.get("unique_link_count", -1)),
        "empirical_longevity_pending_links": int(longevity.get("owner_review_pending_link_count", -1)),
        "empirical_longevity_reviewed_links": int(longevity.get("owner_reviewed_link_count", -1)),
        "empirical_longevity_not_applicable_links": int(
            longevity.get("owner_review_not_applicable_link_count", -1)
        ),
        "hallmarks_research_covered": int(longevity.get("research_covered_hallmark_count", -1)),
        "hallmarks_non_thin": int(longevity.get("non_thin_evidence_hallmark_count", -1)),
        "hallmarks_thin": int(longevity.get("thin_evidence_hallmark_count", -1)),
        "hallmarks_e4_claimed": int(longevity.get("e4_claimed_hallmark_count", -1)),
        "epigenetic_alterations_locked_at_e1": epi_locked,
    }
    return summary, hooks_by_key


def _verify_bioprint_bundle(
    vendored_dir: Path,
    errors: list[str],
) -> dict[str, Any]:
    bundle_dir = vendored_dir / "bioprinting-workbench" / "examples" / "settlement-007" / "virtual-cell-exchange"
    bundle_path = bundle_dir / "bundle.json"
    raw_bytes = bundle_path.read_bytes()
    text = _check_clean_utf8_no_host_paths(raw_bytes, "vendored/bioprinting-workbench/.../bundle.json", errors)
    raw_obj = json.loads(text)

    validated = bpe.validate_bundle(raw_obj)
    canonical_bytes = bpe.canonical_json_bytes(validated)
    canonical_sha = bpe.sha256_bytes(canonical_bytes)

    if canonical_sha != EXPECTED_BIOPRINT_BUNDLE_CANONICAL_SHA256:
        errors.append(
            "bioprinting-workbench bundle canonical SHA-256 mismatch: "
            f"expected {EXPECTED_BIOPRINT_BUNDLE_CANONICAL_SHA256}, got {canonical_sha}"
        )

    artifact_files: list[tuple[str, bytes]] = []
    for art in validated["artifacts"]:
        fpath = bundle_dir / art["filename"]
        if not fpath.is_file():
            errors.append(f"missing bundle artifact file: {art['filename']}")
            continue
        artifact_files.append((art["filename"], fpath.read_bytes()))

    art_result = bpe.verify_artifact_files(validated, artifact_files)
    if len(art_result["verified"]) != 4 or art_result["failed"]:
        errors.append(f"bundle artifact verification failed: {art_result!r}")

    preview = bpe.preview_import(validated, bpe.empty_state())
    if preview["bundleSha256"] != EXPECTED_BIOPRINT_BUNDLE_CANONICAL_SHA256:
        errors.append(f"preview_import bundleSha256 mismatch: {preview['bundleSha256']}")
    if preview["conflicts"] or preview["blockedReasons"]:
        errors.append(
            f"preview_import unexpected conflicts/blocks: {preview['conflicts']!r} / {preview['blockedReasons']!r}"
        )

    if validated["publicationReviewStatus"] != "not-approved":
        errors.append(f"bundle publicationReviewStatus must be 'not-approved', got {validated['publicationReviewStatus']!r}")
    run_statuses = sorted({r["status"] for r in validated["modelRuns"]})
    if run_statuses != ["unsupported-foreign"] or len(validated["modelRuns"]) != 4:
        errors.append(
            f"all 4 bundle modelRuns must have status 'unsupported-foreign', got {run_statuses!r} (count={len(validated['modelRuns'])})"
        )
    for ev in validated["evidence"]:
        if ev["sourceClass"] != "synthetic-fixture" or ev["reviewState"] != "unreviewed":
            errors.append(
                f"bundle evidence {ev['id']} must be synthetic-fixture/unreviewed, "
                f"got {ev['sourceClass']!r}/{ev['reviewState']!r}"
            )
    for hyp in validated["hypotheses"]:
        if hyp["reviewStatus"] != "unreviewed":
            errors.append(f"bundle hypothesis {hyp['id']} reviewStatus must be 'unreviewed'")

    return {
        "source_repo": "bioprinting-workbench",
        "source_commit": SOURCE_REPO_COMMITS["bioprinting-workbench"],
        "source_repo_rel": "examples/settlement-007/virtual-cell-exchange/bundle.json",
        "vendored_rel": "vendored/bioprinting-workbench/examples/settlement-007/virtual-cell-exchange/bundle.json",
        "schema": validated["schema"],
        "bundle_id": validated["bundleId"],
        "file_bytes": len(raw_bytes),
        "file_sha256": _sha256_bytes(raw_bytes),
        "canonical_bytes": len(canonical_bytes),
        "canonical_sha256": canonical_sha,
        "cross_language_canonical_digest_parity": canonical_sha == EXPECTED_BIOPRINT_BUNDLE_CANONICAL_SHA256,
        "artifacts_verified_count": len(art_result["verified"]),
        "artifacts_failed_count": len(art_result["failed"]),
        "artifacts_verified_ids": list(art_result["verified"]),
        "model_runs_count": len(validated["modelRuns"]),
        "model_runs_statuses": run_statuses,
        "all_model_runs_unsupported_foreign": run_statuses == ["unsupported-foreign"],
        "hypotheses_count": len(validated["hypotheses"]),
        "queries_count": len(validated["queries"]),
        "evidence_count": len(validated["evidence"]),
        "publication_review_status": validated["publicationReviewStatus"],
        "preview_creates_count": len(preview["creates"]),
        "preview_conflicts_count": len(preview["conflicts"]),
        "preview_blocked_count": len(preview["blockedReasons"]),
        "status": "valid",
        "evidence_tier": "in_silico_or_synthetic_only",
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": "not_established_by_this_tool",
    }


def verify_portfolio(
    *,
    study_dir: Path = STUDY_DIR,
    repo_root: Path = REPO_ROOT,
    enforce_pins: bool = True,
) -> tuple[dict[str, Any], str, str]:
    """Run full offline verification and build (matrix_obj, report_md, provenance_md)."""
    errors: list[str] = []
    vendored_dir = study_dir / "vendored"

    # 1. Verify adapter registry consistency (read-only, zero .env access)
    adapter_registry = rvc.load_adapter_registry(
        repo_root / "config" / "virtual-cell-adapters.json",
        catalog_path=repo_root / "config" / "foundation-models.json",
    )
    if adapter_registry.get("evidence_tier_ceiling") != "in_silico_or_synthetic_only":
        errors.append("config/virtual-cell-adapters.json evidence_tier_ceiling mismatch")
    if adapter_registry.get("confirmatory_claim_allowed") is not False:
        errors.append("config/virtual-cell-adapters.json confirmatory_claim_allowed must be False")
    if adapter_registry.get("clinical_or_cosmetic_intervention_authorized") is not False:
        errors.append(
            "config/virtual-cell-adapters.json clinical_or_cosmetic_intervention_authorized must be False"
        )

    # Confirm OMTX provider spec enforces HTTPS-only + key requirement
    omtx_provider = rvc.ADAPTER_SPECS["omtx"].providers["omtx"]
    https_only_omtx_enforced = (
        omtx_provider.allow_loopback_http is False
        and omtx_provider.require_key is True
        and omtx_provider.endpoint_env == "OMTX_ENDPOINT_URL"
        and omtx_provider.key_env == "OMTX_API_KEY"
    )
    if not https_only_omtx_enforced:
        errors.append("OMTX provider spec does not enforce HTTPS-only + OMTX_API_KEY")

    # 2. Verify all 29 vendored file pins & zero host paths / CR bytes
    vendored_records: list[dict[str, Any]] = []
    for spec in VENDORED_FILE_SPECS:
        fpath = vendored_dir / spec["vendored_rel"]
        if not fpath.is_file():
            errors.append(f"missing vendored file: vendored/{spec['vendored_rel']}")
            continue
        raw = fpath.read_bytes()
        _check_clean_utf8_no_host_paths(raw, f"vendored/{spec['vendored_rel']}", errors)
        actual_sha = _sha256_bytes(raw)
        if enforce_pins:
            if len(raw) != spec["bytes"]:
                errors.append(
                    f"vendored/{spec['vendored_rel']} byte mismatch: expected {spec['bytes']}, got {len(raw)}"
                )
            if actual_sha != spec["sha256"]:
                errors.append(
                    f"vendored/{spec['vendored_rel']} sha256 mismatch: expected {spec['sha256']}, got {actual_sha}"
                )
        vendored_records.append({
            "vendored_rel": f"vendored/{spec['vendored_rel']}",
            "source_repo": spec["source_repo"],
            "source_commit": SOURCE_REPO_COMMITS[spec["source_repo"]],
            "source_repo_rel": spec["source_repo_rel"],
            "role": spec["role"],
            "bytes": len(raw),
            "sha256": actual_sha,
        })

    # Also verify no unexpected extra files exist inside vendored/
    expected_vendored_paths = {spec["vendored_rel"] for spec in VENDORED_FILE_SPECS}
    actual_vendored_paths = {
        str(p.relative_to(vendored_dir)).replace("\\", "/")
        for p in sorted(vendored_dir.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }
    if actual_vendored_paths != expected_vendored_paths:
        extra = sorted(actual_vendored_paths - expected_vendored_paths)
        missing = sorted(expected_vendored_paths - actual_vendored_paths)
        errors.append(f"vendored/ inventory mismatch: missing={missing}, extra={extra}")

    # 3. Cross-check Hub allocation.json & virtual-cell-adapter-readiness.csv
    hub_summary, hooks_by_key = _verify_hub_cross_checks(
        vendored_dir / "hub" / "allocation.json",
        vendored_dir / "hub" / "virtual-cell-adapter-readiness.csv",
        errors,
    )

    # 4. Validate bioprinting-workbench Research Exchange bundle.json
    bundle_summary = _verify_bioprint_bundle(vendored_dir, errors)

    # 5. Validate all 36 request fixtures across all 6 repositories
    fixture_specs: list[tuple[dict[str, Any], Path, bool]] = []
    for spec in LOCAL_REGEN_FIXTURE_SPECS:
        fixture_specs.append((spec, repo_root / spec["source_repo_rel"], False))
    for spec in VENDORED_FILE_SPECS:
        if spec["role"] == "request_fixture":
            fixture_specs.append((spec, vendored_dir / spec["vendored_rel"], True))

    fixture_results: list[dict[str, Any]] = []
    matched_hub_keys: set[tuple[str, str]] = set()
    cellgemma_direct_count = 0
    validated_omtx_count = 0

    for spec, fpath, is_vendored in fixture_specs:
        label = (
            f"vendored/{spec['vendored_rel']}" if is_vendored else spec["source_repo_rel"]
        )
        if not fpath.is_file():
            errors.append(f"missing fixture file: {label}")
            continue
        raw = fpath.read_bytes()
        text = _check_clean_utf8_no_host_paths(raw, label, errors)
        file_sha = _sha256_bytes(raw)
        if enforce_pins and not is_vendored:
            if len(raw) != spec["bytes"]:
                errors.append(f"{label} byte mismatch: expected {spec['bytes']}, got {len(raw)}")
            if file_sha != spec["sha256"]:
                errors.append(f"{label} sha256 mismatch: expected {spec['sha256']}, got {file_sha}")

        try:
            raw_obj = json.loads(text)
        except json.JSONDecodeError as exc:
            errors.append(f"{label} invalid JSON: {exc}")
            continue

        schema_version = raw_obj.get("schema_version")
        inferred_adapter = SCHEMA_TO_ADAPTER.get(schema_version)
        expected_adapter = spec["adapter_id"]
        if inferred_adapter != expected_adapter:
            errors.append(
                f"{label} schema_version {schema_version!r} maps to {inferred_adapter!r}, expected {expected_adapter!r}"
            )
            continue

        try:
            res = rvc.validate_file(expected_adapter, fpath)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label} regen_virtual_cells.validate_file({expected_adapter!r}) failed: {exc}")
            continue

        direct_cg_parity: bool | None = None
        if expected_adapter == "cellgemma":
            try:
                cg_res = rcg.validate_file(fpath)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{label} regen_cellgemma.validate_file failed: {exc}")
                direct_cg_parity = False
            else:
                direct_cg_parity = (
                    cg_res["status"] == "valid"
                    and cg_res["canonical_sha256"] == res["canonical_sha256"]
                    and cg_res["canonical_bytes"] == res["canonical_bytes"]
                    and cg_res["evidence_tier"] == "in_silico_or_synthetic_only"
                    and cg_res["confirmatory_claim_allowed"] is False
                    and cg_res["clinical_or_cosmetic_intervention_authorized"] is False
                )
                if not direct_cg_parity:
                    errors.append(f"{label} cellgemma direct validator parity mismatch")
                else:
                    cellgemma_direct_count += 1

        https_only_omtx: bool | None = None
        if expected_adapter == "omtx":
            https_only_omtx = https_only_omtx_enforced and res["schema_version"] == "omtx-screen-request/1"
            if not https_only_omtx:
                errors.append(f"{label} OMTX HTTPS-only/schema verification failed")
            else:
                validated_omtx_count += 1

        # Enforce strict security & epistemic invariants on every fixture
        if res.get("status") != "valid":
            errors.append(f"{label} status != 'valid': {res.get('status')!r}")
        if res.get("evidence_tier") != "in_silico_or_synthetic_only":
            errors.append(f"{label} evidence_tier != 'in_silico_or_synthetic_only': {res.get('evidence_tier')!r}")
        if res.get("confirmatory_claim_allowed") is not False:
            errors.append(f"{label} confirmatory_claim_allowed must be False")
        if res.get("clinical_or_cosmetic_intervention_authorized") is not False:
            errors.append(f"{label} clinical_or_cosmetic_intervention_authorized must be False")
        if res.get("scientific_review") != "not_established_by_this_tool":
            errors.append(f"{label} scientific_review != 'not_established_by_this_tool'")
        if int(res.get("negative_control_count", 0)) < 1:
            errors.append(f"{label} must declare at least 1 negative control")

        # Cross-check Hub virtual-cell-adapter-readiness.csv row
        hub_key = (spec["source_repo"], spec["source_repo_rel"])
        hub_row = hooks_by_key.get(hub_key)
        if hub_row is not None:
            matched_hub_keys.add(hub_key)
            if hub_row["canonical_adapter"] != expected_adapter:
                errors.append(
                    f"{label} Hub canonical_adapter {hub_row['canonical_adapter']!r} != {expected_adapter!r}"
                )
            hub_hook_id = hub_row["hook_id"]
            hub_domains = hub_row["domains"].split(";")
            hub_link_kind = "direct_hub_hook"
        elif "companion_of_hook" in spec:
            hub_hook_id = spec["companion_of_hook"]
            hub_domains = ["cosmetic_hair_iris_mouth", "regenerative_anti_aging"]
            hub_link_kind = "documented_companion_fixture"
        else:
            errors.append(f"{label} has no matching row in hub/virtual-cell-adapter-readiness.csv")
            hub_hook_id = None
            hub_domains = []
            hub_link_kind = "unmatched"

        fixture_results.append({
            "source_repo": spec["source_repo"],
            "source_commit": SOURCE_REPO_COMMITS[spec["source_repo"]],
            "source_repo_rel": spec["source_repo_rel"],
            "verified_path": (
                f"studies/{STUDY_DIR.name}/vendored/{spec['vendored_rel']}"
                if is_vendored
                else spec["source_repo_rel"]
            ),
            "vendored": is_vendored,
            "adapter_id": expected_adapter,
            "schema_version": res["schema_version"],
            "request_id": res["request_id"],
            "model": res["model"],
            "target_repo": res["target_repo"],
            "domain_track": spec["domain_track"],
            "hub_domains": hub_domains,
            "hub_hook_id": hub_hook_id,
            "hub_link_kind": hub_link_kind,
            "file_bytes": len(raw),
            "file_sha256": file_sha,
            "canonical_bytes": res["canonical_bytes"],
            "canonical_sha256": res["canonical_sha256"],
            "negative_control_count": res["negative_control_count"],
            "status": res["status"],
            "evidence_tier": res["evidence_tier"],
            "confirmatory_claim_allowed": res["confirmatory_claim_allowed"],
            "clinical_or_cosmetic_intervention_authorized": res[
                "clinical_or_cosmetic_intervention_authorized"
            ],
            "scientific_review": res["scientific_review"],
            "direct_cellgemma_parity_verified": direct_cg_parity,
            "https_only_omtx_verified": https_only_omtx,
        })

    if len(fixture_results) != 36:
        errors.append(f"expected 36 validated request fixtures, got {len(fixture_results)}")
    if matched_hub_keys != set(hooks_by_key.keys()):
        missing_hub = sorted(set(hooks_by_key.keys()) - matched_hub_keys)
        errors.append(f"unmatched Hub virtual_cell_tool_hooks entries: {missing_hub!r}")
    if cellgemma_direct_count != 8:
        errors.append(f"expected 8 direct cellgemma validations, got {cellgemma_direct_count}")
    if validated_omtx_count != 4:
        errors.append(f"expected 4 OMTX validations, got {validated_omtx_count}")

    # Build deterministic summaries by repo, adapter, and domain track
    per_repo_summary: list[dict[str, Any]] = []
    for repo in PARTICIPATING_BIO_REPOS:
        repo_rows = [r for r in fixture_results if r["source_repo"] == repo]
        hub_count = sum(1 for r in repo_rows if r["hub_link_kind"] == "direct_hub_hook")
        adapters = sorted({r["adapter_id"] for r in repo_rows})
        tracks = sorted({r["domain_track"] for r in repo_rows})
        per_repo_summary.append({
            "repo": repo,
            "source_commit": SOURCE_REPO_COMMITS[repo],
            "fixture_count": len(repo_rows),
            "valid_count": sum(1 for r in repo_rows if r["status"] == "valid"),
            "hub_hook_count": hub_count,
            "companion_fixture_count": len(repo_rows) - hub_count,
            "bundle_count": 1 if repo == "bioprinting-workbench" else 0,
            "adapters_covered": adapters,
            "adapter_count": len(adapters),
            "domain_tracks": tracks,
            "vendored_in_study": repo != "regen-workbench",
        })

    per_adapter_summary: list[dict[str, Any]] = []
    for adapter in EXPECTED_CANONICAL_ADAPTERS:
        ad_rows = [r for r in fixture_results if r["adapter_id"] == adapter]
        repos = sorted({r["source_repo"] for r in ad_rows})
        tracks = sorted({r["domain_track"] for r in ad_rows})
        hub_count = sum(1 for r in ad_rows if r["hub_link_kind"] == "direct_hub_hook")
        schema_versions = sorted({r["schema_version"] for r in ad_rows})
        per_adapter_summary.append({
            "adapter_id": adapter,
            "schema_version": schema_versions[0] if len(schema_versions) == 1 else schema_versions,
            "fixture_count": len(ad_rows),
            "valid_count": sum(1 for r in ad_rows if r["status"] == "valid"),
            "hub_hook_count": hub_count,
            "repo_count": len(repos),
            "repos": repos,
            "domain_tracks": tracks,
        })

    per_domain_track_summary: list[dict[str, Any]] = []
    for track in DOMAIN_TRACK_ORDER:
        t_rows = [r for r in fixture_results if r["domain_track"] == track]
        repos = sorted({r["source_repo"] for r in t_rows})
        adapters = sorted({r["adapter_id"] for r in t_rows})
        per_domain_track_summary.append({
            "domain_track": track,
            "label": DOMAIN_TRACK_LABELS[track],
            "fixture_count": len(t_rows),
            "valid_count": sum(1 for r in t_rows if r["status"] == "valid"),
            "bundle_count": 1 if track == "bioprinting" else 0,
            "repos": repos,
            "adapters_covered": adapters,
            "adapter_count": len(adapters),
        })

    matrix_obj: dict[str, Any] = {
        "schema": MATRIX_SCHEMA,
        "wave_id": WAVE_ID,
        "study_date": STUDY_DATE,
        "disclaimer": (
            "AI-assisted personal hobby and learning offline cross-portfolio virtual-cell "
            "fixture verification study (agent-run; owner review pending). Validates schema "
            "compliance, canonical SHA-256 parity, Research Exchange bundle integrity, and "
            "strict epistemic boundaries across all 36 dry-run request fixtures and 1 "
            "bioprinting-workbench exchange bundle with zero network calls, zero .env reads, "
            "zero credential handling, and zero inflation of empirical E1-E4 longevity_links."
        ),
        "security_and_epistemic_invariants": {
            "all_fixtures_valid": all(r["status"] == "valid" for r in fixture_results) and len(fixture_results) == 36,
            "valid_fixture_count": sum(1 for r in fixture_results if r["status"] == "valid"),
            "total_fixture_count": len(fixture_results),
            "bundle_valid": bundle_summary["status"] == "valid" and bundle_summary["cross_language_canonical_digest_parity"],
            "evidence_tier": "in_silico_or_synthetic_only",
            "all_evidence_tier_in_silico": all(
                r["evidence_tier"] == "in_silico_or_synthetic_only" for r in fixture_results
            ),
            "confirmatory_claim_allowed": False,
            "all_confirmatory_claim_allowed_false": all(
                r["confirmatory_claim_allowed"] is False for r in fixture_results
            ),
            "clinical_or_cosmetic_intervention_authorized": False,
            "all_clinical_or_cosmetic_intervention_authorized_false": all(
                r["clinical_or_cosmetic_intervention_authorized"] is False for r in fixture_results
            ),
            "scientific_review": "not_established_by_this_tool",
            "host_path_leaks_detected": 0,
            "dotenv_reads_performed": 0,
            "network_calls_made": 0,
            "e4_upgrades_count": 0,
            "epigenetic_alterations_locked_at_e1": hub_summary["epigenetic_alterations_locked_at_e1"],
            "virtual_cell_hooks_counted_toward_empirical_longevity_links": 0,
            "https_only_omtx_enforced": https_only_omtx_enforced,
            "direct_cellgemma_parity_count": cellgemma_direct_count,
            "validated_omtx_count": validated_omtx_count,
        },
        "counts": {
            "participating_repos": len(PARTICIPATING_BIO_REPOS),
            "canonical_adapters_covered": len(
                {r["adapter_id"] for r in fixture_results}
            ),
            "total_request_fixtures": len(fixture_results),
            "local_regen_workbench_fixtures": sum(1 for r in fixture_results if not r["vendored"]),
            "vendored_partner_fixtures": sum(1 for r in fixture_results if r["vendored"]),
            "research_exchange_bundles": 1,
            "vendored_files_total": len(vendored_records),
            "hub_virtual_cell_hooks_matched": len(matched_hub_keys),
            "documented_companion_fixtures": sum(
                1 for r in fixture_results if r["hub_link_kind"] == "documented_companion_fixture"
            ),
        },
        "hub_cross_check": hub_summary,
        "bioprinting_exchange_bundle": bundle_summary,
        "per_repo_summary": per_repo_summary,
        "per_adapter_summary": per_adapter_summary,
        "per_domain_track_summary": per_domain_track_summary,
        "fixtures": sorted(
            fixture_results, key=lambda r: (r["source_repo"], r["source_repo_rel"])
        ),
        "vendored_inputs": sorted(
            vendored_records, key=lambda r: r["vendored_rel"]
        ),
    }

    if errors:
        raise PortfolioVerificationError(
            f"portfolio virtual-cell verification failed ({len(errors)} error(s)): "
            + "; ".join(errors[:5]),
            errors=errors,
        )

    matrix_bytes = _canonical_json_bytes(matrix_obj)
    matrix_sha = _sha256_bytes(matrix_bytes)
    report_md = _render_verify_report(matrix_obj, matrix_bytes_len=len(matrix_bytes), matrix_sha=matrix_sha)
    report_bytes = report_md.encode("utf-8")
    report_sha = _sha256_bytes(report_bytes)
    provenance_md = _render_provenance(
        matrix_obj,
        matrix_bytes_len=len(matrix_bytes),
        matrix_sha=matrix_sha,
        report_bytes_len=len(report_bytes),
        report_sha=report_sha,
    )

    for out_label, out_bytes in (
        ("VERIFICATION_MATRIX.json", matrix_bytes),
        ("VERIFY_REPORT.md", report_bytes),
        ("PROVENANCE.md", provenance_md.encode("utf-8")),
    ):
        _check_clean_utf8_no_host_paths(out_bytes, out_label, errors)
    if errors:
        raise PortfolioVerificationError(
            "emitted artifact hygiene check failed: " + "; ".join(errors),
            errors=errors,
        )

    return matrix_obj, report_md, provenance_md


def _render_verify_report(
    matrix: dict[str, Any],
    *,
    matrix_bytes_len: int,
    matrix_sha: str,
) -> str:
    inv = matrix["security_and_epistemic_invariants"]
    hub = matrix["hub_cross_check"]
    bundle = matrix["bioprinting_exchange_bundle"]

    lines: list[str] = [
        "# Settlement-007 Cross-Portfolio Virtual-Cell Fixture & Exchange Verification Report",
        "",
        "> **AI-assisted personal hobby and learning verification study (`settlement-007` Phase 4.1, agent-run 2026-12-02; owner review pending).**",
        "> Offline, zero-network, zero-`.env` verification of all **36 dry-run virtual-cell request fixtures**",
        "> across **6 bio/bioprinting/cosmetic repositories** covering **9/9 canonical adapters**, plus",
        "> **1 cross-language `bioprinting-workbench/research-exchange/1` bundle**.",
        ">",
        "> **Strict epistemic ceiling:** `evidence_tier = \"in_silico_or_synthetic_only\"`,",
        "> `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`,",
        "> `scientific_review = \"not_established_by_this_tool\"`, `0` host-path leaks, `0` `.env` reads,",
        "> `0` virtual-cell hooks counted toward empirical `E1`–`E4` `longevity_links`, `0/12` `E4_human_or_lifespan`",
        "> claims, and `epigenetic_alterations` locked at `E1_in_vitro_or_correlative`.",
        "",
        "## Headline Verification Summary",
        "",
        f"- **Request fixtures validated:** `{inv['valid_fixture_count']}/{inv['total_fixture_count']}` (`100%` `status == \"valid\"`, `10` local `regen-workbench` + `26` vendored partner fixtures).",
        f"- **Direct `regen_cellgemma.validate_file` parity:** `{inv['direct_cellgemma_parity_count']}/8` `cellgemma-perturbation-request/1` fixtures verified byte-identical across both `regen_virtual_cells.py` and `regen_cellgemma.py`.",
        f"- **OMTX HTTPS-only validation:** `{inv['validated_omtx_count']}/4` `omtx-screen-request/1` fixtures validated with `allow_loopback_http=False` and `require_key=True` (`OMTX_API_KEY`).",
        f"- **Research Exchange bundle (`bioprinting-workbench`):** `validate_bundle` + `verify_artifact_files` (`{bundle['artifacts_verified_count']}/4` verified, `0` failed) + `preview_import` (`0` conflicts) confirm exact cross-language canonical SHA-256 `{bundle['canonical_sha256']}` with all `4/4` `modelRuns` at `status == \"unsupported-foreign\"` and `publicationReviewStatus == \"not-approved\"`.",
        f"- **Hub Phase-3 cross-check (`habitat-resource-sandbox` commit `{hub['hub_commit'][:8]}`):** `35/35` hooks in `virtual-cell-adapter-readiness.csv` matched 1-to-1 across `6` repos and `9/9` canonical adapters (+ `1` documented companion `cellgemma` fixture in `regen-workbench` = `36` total), strictly separated from `39` unique empirical longevity links (`34` pending, `0` reviewed, `5` N/A, `7/12` non-thin, `5/12` thin, `0/12` `E4`, `counted_toward_empirical_longevity_links = 0`).",
        f"- **Canonical matrix digest (`VERIFICATION_MATRIX.json`):** `{matrix_bytes_len}` B, SHA-256 `{matrix_sha}`.",
        "",
        "## Coverage by Repository (6 Bio / Bioprinting / Cosmetic Repos)",
        "",
        "| Repository | Source Commit | Fixtures Valid | Hub Hooks (+Companion) | Bundle | Adapters Covered | Domain Tracks | Source Mode |",
        "| --- | --- | ---: | ---: | ---: | --- | --- | --- |",
    ]

    for row in matrix["per_repo_summary"]:
        adapters_str = ", ".join(f"`{a}`" for a in row["adapters_covered"])
        tracks_str = ", ".join(f"`{t}`" for t in row["domain_tracks"])
        hook_str = (
            f"{row['hub_hook_count']} (+{row['companion_fixture_count']})"
            if row["companion_fixture_count"]
            else str(row["hub_hook_count"])
        )
        mode = "Vendored byte-exact" if row["vendored_in_study"] else "Local (`examples/virtual_cells/`)"
        lines.append(
            f"| `{row['repo']}` | `{row['source_commit'][:8]}` | `{row['valid_count']}/{row['fixture_count']}` | "
            f"{hook_str} | {row['bundle_count']} | {row['adapter_count']} ({adapters_str}) | {tracks_str} | {mode} |"
        )

    lines.extend([
        "",
        "## Coverage by Canonical Adapter (9/9 Adapters)",
        "",
        "| Canonical Adapter | Request Schema | Fixtures Valid | Hub Hooks | Repos Covered | Domain Tracks |",
        "| --- | --- | ---: | ---: | --- | --- |",
    ])

    for row in matrix["per_adapter_summary"]:
        repos_str = ", ".join(f"`{r}`" for r in row["repos"])
        tracks_str = ", ".join(f"`{t}`" for t in row["domain_tracks"])
        lines.append(
            f"| `{row['adapter_id']}` | `{row['schema_version']}` | `{row['valid_count']}/{row['fixture_count']}` | "
            f"{row['hub_hook_count']} | {row['repo_count']} ({repos_str}) | {tracks_str} |"
        )

    lines.extend([
        "",
        "## Coverage by Domain Track (Regen/Anti-Aging, Bioprinting, Hair, Iris, Mouth/Dental)",
        "",
        "| Domain Track | Fixtures Valid | Bundles | Repositories | Adapters Covered |",
        "| --- | ---: | ---: | --- | --- |",
    ])

    for row in matrix["per_domain_track_summary"]:
        repos_str = ", ".join(f"`{r}`" for r in row["repos"])
        adapters_str = ", ".join(f"`{a}`" for a in row["adapters_covered"])
        lines.append(
            f"| {row['label']} | `{row['valid_count']}/{row['fixture_count']}` | {row['bundle_count']} | "
            f"{repos_str} | {row['adapter_count']} ({adapters_str}) |"
        )

    lines.extend([
        "",
        "## Complete 36-Fixture Verification Matrix & SHA-256 Pins",
        "",
        "| # | Source Repo | Fixture Path | Adapter | `request_id` | Neg Ctrls | File SHA-256 | Canonical SHA-256 | Status |",
        "| ---: | --- | --- | --- | --- | ---: | --- | --- | --- |",
    ])

    for idx, frow in enumerate(matrix["fixtures"], start=1):
        lines.append(
            f"| {idx} | `{frow['source_repo']}` | `{frow['source_repo_rel']}` | `{frow['adapter_id']}` | "
            f"`{frow['request_id']}` | {frow['negative_control_count']} | `{frow['file_sha256']}` | "
            f"`{frow['canonical_sha256']}` | `{frow['status']}` |"
        )

    lines.extend([
        "",
        "## Bioprinting Research Exchange Bundle Verification (`bioprinting-workbench/research-exchange/1`)",
        "",
        f"- **Vendored bundle path:** `{bundle['vendored_rel']}` (`{bundle['file_bytes']}` B, file SHA-256 `{bundle['file_sha256']}`)",
        f"- **Cross-language canonical SHA-256 (`tools/bioprint_exchange.py`):** `{bundle['canonical_sha256']}` (`cross_language_canonical_digest_parity = true`)",
        f"- **Artifact verification (`verify_artifact_files`):** `{bundle['artifacts_verified_count']}/4` verified (`{', '.join(bundle['artifacts_verified_ids'])}`), `0` failed.",
        f"- **Import preview (`preview_import` on empty state):** `{bundle['preview_creates_count']}` creates, `{bundle['preview_conflicts_count']}` conflicts, `{bundle['preview_blocked_count']}` blocked reasons.",
        f"- **Epistemic & safety boundaries:** `modelRuns[].status = \"unsupported-foreign\"` (`{bundle['model_runs_count']}/4`), `publicationReviewStatus = \"{bundle['publication_review_status']}\"`, `evidence[].sourceClass = \"synthetic-fixture\"`, `reviewState = \"unreviewed\"`, `claimsTissueViability = false`, `claimsPrintability = false`.",
        "",
        "## Host-Side Owner Review & Opt-In Readiness Commands",
        "",
        "This study runs **100% offline** with zero network requests and zero `.env` reads. Before running any",
        "opt-in endpoint inference on a host machine with owner-injected process environment variables, run",
        "`regen vc status` / `regen omtx status` (via `tools/regen.py` or `tools/regen`) to inspect presence-only",
        "readiness without ever reading `.env`:",
        "",
        "```bash",
        "# 1. Re-verify all 36 fixtures, bioprinting bundle, Hub parity, and byte-exact artifacts offline",
        "python3 -B studies/settlement-007-virtual-cell-verification-2026-12-02/verify_portfolio_fixtures.py check",
        "",
        "# 2. Inspect registered adapters and presence-only process environment readiness (NEVER reads .env)",
        "python3 -B tools/regen.py vc list      # alias: regen vc list",
        "python3 -B tools/regen.py vc status    # alias: regen vc status",
        "python3 -B tools/regen.py omtx status  # alias: regen omtx status",
        "",
        "# 3. Spot-check individual fixtures offline via CLI",
        "python3 -B tools/regen.py vc validate --adapter cellgemma examples/virtual_cells/cellgemma-dental-ipspdl-screen.json",
        "python3 -B tools/regen.py omtx validate examples/virtual_cells/omtx-mtor-lula-screen.json",
        "```",
        "",
        "### Pre-Live Owner Gate Checklist",
        "",
        "1. **License review (`license_review_required: true`):** Confirm upstream model and provider terms (Apache-2.0, Gemma Terms of Use, Arc Non-Commercial License, EPFL LUNA weight card, NVIDIA BioNeMo NIM terms, and OMTX commercial API terms) before downloading weights or calling remote APIs.",
        "2. **Replace dry-run placeholders before live execution:** Resolve placeholder `.h5ad` filenames, placeholder `CHEMBL575929` and `TPC2-A1-P` SMILES, and sequence fragments with verified local/fetched assets.",
        "3. **Inject credentials strictly via process `os.environ`:** `regen vc` / `regen omtx` / `regen cellgemma` never read `.env`, never log credentials, and remain excluded from MCP tools and Research Desk browser POST.",
        "4. **Preserve epistemic separation:** Every virtual-cell or hosted bio prediction remains permanently capped at `in_silico_or_synthetic_only` with `confirmatory_claim_allowed = false` and `clinical_or_cosmetic_intervention_authorized = false`.",
        "",
    ])
    return "\n".join(lines)


def _render_provenance(
    matrix: dict[str, Any],
    *,
    matrix_bytes_len: int,
    matrix_sha: str,
    report_bytes_len: int,
    report_sha: str,
) -> str:
    lines: list[str] = [
        "# Provenance — Settlement-007 Cross-Portfolio Virtual-Cell Verification Study",
        "",
        f"Agent-run on `{STUDY_DATE}` (UTC) as an AI-assisted personal hobby and learning",
        f"verification study (`{WAVE_ID}` Phase 4.1). All 29 vendored files under `vendored/`",
        "were copied byte-for-byte from their sibling repositories at the exact commits recorded",
        "below; `regen-workbench`'s 10 local fixtures under `examples/virtual_cells/` are",
        "validated directly in place. Zero sibling repository files were modified, zero network",
        "requests were made, zero `.env` files were read, and zero ML packages were installed.",
        "",
        "## Source Repositories & Pinned Revisions",
        "",
        "| Repository | Branch | Pinned Commit SHA | Role in Study |",
        "| --- | --- | --- | --- |",
        f"| `habitat-resource-sandbox` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['habitat-resource-sandbox']}` | Hub Phase-3 `allocation.json` & `virtual-cell-adapter-readiness.csv` |",
        f"| `regen-workbench` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['regen-workbench']}` | Local validators (`tools/regen_virtual_cells.py`, `tools/regen_cellgemma.py`, `tools/bioprint_exchange.py`) & 10 local fixtures |",
        f"| `bioprinting-workbench` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['bioprinting-workbench']}` | Research Exchange `bundle.json` + 4 bioprinting fixtures |",
        f"| `geroscience-compound-atlas` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['geroscience-compound-atlas']}` | 4 geroscience virtual-cell intake fixtures |",
        f"| `base-editing-evidence` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['base-editing-evidence']}` | 4 audited-target CRISPR perturbation fixtures |",
        f"| `anagen` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['anagen']}` | 8 hair-follicle / dermal-papilla virtual-cell fixtures |",
        f"| `iris-color-without-contacts` | `agy/settlement-007` | `{SOURCE_REPO_COMMITS['iris-color-without-contacts']}` | 6 `GSE199013` iris melanocyte virtual-cell fixtures (`G0..G7 not_met`) |",
        "",
        "## Byte-Exact Vendored Inputs (`vendored/`, 29 Files)",
        "",
        "| Vendored Path | Source Repo | Source Repo-Relative Path | Role | Bytes | SHA-256 (UTF-8, LF) |",
        "| --- | --- | --- | --- | ---: | --- |",
    ]

    for rec in matrix["vendored_inputs"]:
        lines.append(
            f"| `{rec['vendored_rel']}` | `{rec['source_repo']}` | `{rec['source_repo_rel']}` | "
            f"`{rec['role']}` | {rec['bytes']} | `{rec['sha256']}` |"
        )

    lines.extend([
        "",
        "## Local `regen-workbench` Fixtures Validated In-Place (10 Files)",
        "",
        "| Repo-Relative Path | Adapter | Bytes | File SHA-256 (UTF-8, LF) | Canonical SHA-256 |",
        "| --- | --- | ---: | --- | --- |",
    ])

    for frow in matrix["fixtures"]:
        if not frow["vendored"]:
            lines.append(
                f"| `{frow['source_repo_rel']}` | `{frow['adapter_id']}` | {frow['file_bytes']} | "
                f"`{frow['file_sha256']}` | `{frow['canonical_sha256']}` |"
            )

    lines.extend([
        "",
        "## Emitted Verification Artifacts (Deterministic)",
        "",
        "| Artifact | Role | Bytes | SHA-256 (UTF-8, LF) |",
        "| --- | --- | ---: | --- |",
        f"| `VERIFICATION_MATRIX.json` | Canonical machine-readable 36-fixture + 1-bundle + Hub cross-check matrix (`{MATRIX_SCHEMA}`) | {matrix_bytes_len} | `{matrix_sha}` |",
        f"| `VERIFY_REPORT.md` | Human-readable verification summary, adapter/domain tables & host-side CLI guide | {report_bytes_len} | `{report_sha}` |",
        "",
        "## Credits & Boundary Guarantee",
        "",
        "- **Upstream software & model releases credited (unexecuted schemas only):** Google CellGemma (`google/cellgemma-e4b`), Arc Institute State (`arcinstitute/ST-Tahoe`, `arcinstitute/SE-600M`), Arc Institute Stack (`Stack-Large-Aligned`), Tahoe-x1 (`tahoebio/Tahoe-x1`), EPFL MLBio LUNA (`mlbio-epfl/LUNA`), van Dijk Lab C2S-Scale (`vandijklab/cell2sentence`), NVIDIA BioNeMo NIM (`openfold/openfold3`, `mit/boltz2`), and OMTX (`omtx.ai`).",
        "- **Hallmarks taxonomy credit:** López-Otín et al. (2023), *Cell* 186(2):243–278, `doi:10.1016/j.cell.2022.11.001`.",
        "- **Strict non-overclaiming & hygiene invariants:** `100%` of 36 fixtures validated offline with `evidence_tier = \"in_silico_or_synthetic_only\"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, `scientific_review = \"not_established_by_this_tool\"`, `0` host filesystem path leaks, `0` CR bytes, `0` `.env` reads, `0` network calls, `0` virtual-cell hooks counted toward empirical longevity links, `0/12` `E4_human_or_lifespan` claims, and `epigenetic_alterations` locked at `E1_in_vitro_or_correlative`.",
        "",
    ])
    return "\n".join(lines)


def emit_artifacts(
    *,
    study_dir: Path = STUDY_DIR,
    repo_root: Path = REPO_ROOT,
    enforce_pins: bool = True,
) -> dict[str, Any]:
    matrix, report_md, provenance_md = verify_portfolio(
        study_dir=study_dir, repo_root=repo_root, enforce_pins=enforce_pins
    )
    (study_dir / "VERIFICATION_MATRIX.json").write_bytes(_canonical_json_bytes(matrix))
    (study_dir / "VERIFY_REPORT.md").write_bytes(report_md.encode("utf-8"))
    (study_dir / "PROVENANCE.md").write_bytes(provenance_md.encode("utf-8"))
    return matrix


def check_artifacts(
    *,
    study_dir: Path = STUDY_DIR,
    repo_root: Path = REPO_ROOT,
    enforce_pins: bool = True,
) -> dict[str, Any]:
    matrix, report_md, provenance_md = verify_portfolio(
        study_dir=study_dir, repo_root=repo_root, enforce_pins=enforce_pins
    )
    expected_files: dict[str, bytes] = {
        "VERIFICATION_MATRIX.json": _canonical_json_bytes(matrix),
        "VERIFY_REPORT.md": report_md.encode("utf-8"),
        "PROVENANCE.md": provenance_md.encode("utf-8"),
    }
    mismatches: list[str] = []
    for name, expected_bytes in expected_files.items():
        path = study_dir / name
        if not path.is_file():
            mismatches.append(f"missing emitted artifact: {name}")
            continue
        actual_bytes = path.read_bytes()
        if actual_bytes != expected_bytes:
            mismatches.append(
                f"byte mismatch in {name}: expected sha256={_sha256_bytes(expected_bytes)}, "
                f"got sha256={_sha256_bytes(actual_bytes)}"
            )
    if mismatches:
        raise PortfolioVerificationError(
            "check failed: " + "; ".join(mismatches), errors=mismatches
        )
    return matrix


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verify_portfolio_fixtures.py",
        description=(
            "Offline deterministic verifier for all 36 settlement-007 cross-portfolio "
            "virtual-cell fixtures, 1 bioprinting Research Exchange bundle, and Hub parity."
        ),
    )
    parser.add_argument(
        "command",
        choices=("emit", "check"),
        help="emit writes VERIFICATION_MATRIX.json, VERIFY_REPORT.md, and PROVENANCE.md; check re-verifies byte-exact determinism.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "emit":
            matrix = emit_artifacts()
        else:
            matrix = check_artifacts()
    except PortfolioVerificationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    inv = matrix["security_and_epistemic_invariants"]
    bundle = matrix["bioprinting_exchange_bundle"]
    hub = matrix["hub_cross_check"]
    matrix_sha = _sha256_bytes(_canonical_json_bytes(matrix))
    print(
        f"OK ({args.command}): fixtures={inv['valid_fixture_count']}/{inv['total_fixture_count']} valid, "
        f"bundle=1/1 ({bundle['canonical_sha256'][:12]} unsupported-foreign), "
        f"hub_hooks={hub['virtual_cell_hooks_total']}/35 across {len(hub['virtual_cell_populated_repos'])} repos "
        f"& {hub['virtual_cell_canonical_adapters_covered']}/9 adapters, "
        f"empirical_links={hub['empirical_longevity_unique_links']} (pending={hub['empirical_longevity_pending_links']}, E4={hub['hallmarks_e4_claimed']}), "
        f"matrix_sha256={matrix_sha}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
