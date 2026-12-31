#!/usr/bin/env python3
"""Pure-stdlib multi-model virtual-cell & hosted bio provider adapter suite.

AI-assisted personal hobby and learning prototype for ``regen-workbench``
(``settlement-007`` Phase 1B). Complements untouched ``tools/regen_cellgemma.py``
with 8 bounded, fail-closed request validators and opt-in CLI adapters:

1. ``arc-state-st``  (``arc-state-st-request/1``, ``ArcInstitute/state`` ``state tx``)
2. ``arc-state-se``  (``arc-state-se-request/1``, ``ArcInstitute/state`` ``state emb``)
3. ``arc-stack``     (``arc-stack-request/1``, ``ArcInstitute/stack`` tabular ICL)
4. ``tahoe-x1``      (``tahoe-x1-request/1``, ``tahoebio/Tahoe-x1`` drug-perturbed)
5. ``luna``          (``luna-spatial-request/1``, ``mlbio-epfl/LUNA`` 2D/3D spatial)
6. ``c2s-scale``     (``c2s-scale-request/1``, ``vandijklab/cell2sentence`` LLM)
7. ``omtx``          (``omtx-screen-request/1``, ``omtx.ai`` ``/v2/hub/<m>/start`` + async poll)
8. ``bionemo-nim``   (``bionemo-nim-request/1``, NVIDIA BioNeMo NIM unified preflight)

Also delegates ``--adapter cellgemma`` cleanly to untouched
``tools/regen_cellgemma.py``, exposes ``regen vc list|status|validate|predict``
and ``regen omtx status|validate|predict``, and validates the additive read-only
registry ``config/virtual-cell-adapters.json`` for Desk ``GET /api/virtual-cell-adapters``.

Security & epistemic boundaries:
- Pure Python standard library only (zero ML packages).
- Opt-in CLI execution only; NEVER exposed to MCP tools or Desk browser POST.
- Reads ONLY already-injected ``os.environ``; NEVER reads ``.env``.
- All outputs carry ``evidence_tier="in_silico_or_synthetic_only"``,
  ``confirmatory_claim_allowed=False``,
  ``clinical_or_cosmetic_intervention_authorized=False``, and
  ``scientific_review="not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit, urlunsplit

import regen_cellgemma
import regen_foundation_models as fmodels
import regen_vc_common as vc

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ADAPTER_REGISTRY_PATH = ROOT / "config" / "virtual-cell-adapters.json"
DEFAULT_FOUNDATION_CATALOG_PATH = ROOT / "config" / "foundation-models.json"
ADAPTER_REGISTRY_SCHEMA_VERSION = "regen-virtual-cell-adapters/1"

ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

TAHOE_VARIANTS = frozenset({"Tx1-70M", "Tx1-1B", "Tx1-3B"})
C2S_VARIANTS = frozenset({
    "C2S-Scale-Gemma-2-2B",
    "C2S-Scale-Gemma-2-27B",
    "C2S-Scale-Pythia-1b-pt",
})
C2S_TASKS = frozenset({
    "cell_type_prediction",
    "perturbation_prediction",
    "dataset_summarization",
    "conditional_generation",
})
OMTX_HUB_MODELS = frozenset({
    "lula-2",
    "lula-1",
    "openfold3",
    "boltz2",
    "cellgemma-watch",
})
BIONEMO_NIM_MODELS = frozenset({
    "openfold/openfold3",
    "mit/boltz2",
    "google/cellgemma-e4b-nim-watch",
    "arcinstitute/state-nim-watch",
    "tahoebio/tahoe-x1-nim-watch",
    "vandijklab/c2s-scale-nim-watch",
})
BIONEMO_MODALITIES = frozenset({
    "biomolecular_complex_structure_prediction",
    "biomolecular_structure_and_affinity_surrogate",
    "single_cell_perturbation_and_residual_deg_lm",
    "cell_set_perturbation_transition",
    "single_cell_embedding_manifold",
    "drug_perturbation_single_cell_foundation",
    "cell_sentence_transcriptomic_llm",
})
OMTX_TERMINAL_COMPLETE = frozenset({"complete", "completed", "succeeded"})
OMTX_TERMINAL_FAILED = frozenset({"failed", "error", "cancelled", "canceled"})
OMTX_PENDING_STATUSES = frozenset({"queued", "pending", "running", "in_progress", "submitted"})

DEFAULT_OMTX_MAX_POLLS = 30
DEFAULT_OMTX_POLL_INTERVAL_SECONDS = 2.0


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    endpoint_env: str
    key_env: str | None
    allow_loopback_http: bool
    require_key: bool


@dataclass(frozen=True)
class AdapterSpec:
    adapter_id: str
    model_id: str
    schema_version: str
    description: str
    default_provider: str
    providers: Mapping[str, ProviderSpec]
    validator: Callable[[Any], bytes]
    response_validator: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]
    interpretation: str


# ---------- per-adapter request validators ----------


def validate_arc_state_st_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "adata_reference",
        "embed_key",
        "num_hvgs",
        "batch_key",
        "perturbation_key",
        "control_label",
        "perturbations",
        "cell_context",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"checkpoint", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "arc-state-st-request/1":
        raise ValueError("schema_version must be 'arc-state-st-request/1'")
    if top["model"] != "arc-state-st":
        raise ValueError("model must be 'arc-state-st'")

    canonical: dict[str, Any] = {
        "schema_version": "arc-state-st-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "arc-state-st",
        "adata_reference": vc.check_string(top["adata_reference"], "adata_reference", max_len=256),
        "embed_key": vc.check_identifier(top["embed_key"], "embed_key", max_len=64),
        "num_hvgs": vc.check_int(top["num_hvgs"], "num_hvgs", 1, 20_000),
        "batch_key": vc.check_identifier(top["batch_key"], "batch_key", max_len=64),
        "perturbation_key": vc.check_identifier(top["perturbation_key"], "perturbation_key", max_len=64),
        "control_label": vc.check_string(top["control_label"], "control_label", max_len=128),
        "perturbations": vc.check_string_list(
            top["perturbations"], "perturbations", min_len=1, max_len=256, max_item_len=128
        ),
        "cell_context": vc.check_cell_context(top["cell_context"]),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "checkpoint" in top:
        canonical["checkpoint"] = vc.check_string(top["checkpoint"], "checkpoint", max_len=256)
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_arc_state_se_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "adata_reference",
        "checkpoint",
        "batch_covariates",
        "donor_column",
        "cell_context",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"embed_dim", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "arc-state-se-request/1":
        raise ValueError("schema_version must be 'arc-state-se-request/1'")
    if top["model"] != "arc-state-se":
        raise ValueError("model must be 'arc-state-se'")

    canonical: dict[str, Any] = {
        "schema_version": "arc-state-se-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "arc-state-se",
        "adata_reference": vc.check_string(top["adata_reference"], "adata_reference", max_len=256),
        "checkpoint": vc.check_string(top["checkpoint"], "checkpoint", max_len=256),
        "batch_covariates": vc.check_string_list(
            top["batch_covariates"], "batch_covariates", min_len=1, max_len=32, max_item_len=64
        ),
        "donor_column": vc.check_identifier(top["donor_column"], "donor_column", max_len=64),
        "cell_context": vc.check_cell_context(top["cell_context"]),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "embed_dim" in top:
        canonical["embed_dim"] = vc.check_int(top["embed_dim"], "embed_dim", 16, 8192)
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def _check_stack_cells_spec(value: Any, label: str) -> dict[str, Any]:
    required = frozenset({"reference_dataset", "donor_id", "perturbation", "cell_count"})
    optional = frozenset({"cell_type", "notes"})
    spec = vc.check_object(value, label, required, optional)
    out: dict[str, Any] = {
        "reference_dataset": vc.check_string(spec["reference_dataset"], f"{label}.reference_dataset", max_len=256),
        "donor_id": vc.check_string(spec["donor_id"], f"{label}.donor_id", max_len=128),
        "perturbation": vc.check_string(spec["perturbation"], f"{label}.perturbation", max_len=256),
        "cell_count": vc.check_int(spec["cell_count"], f"{label}.cell_count", 1, 100_000),
    }
    if "cell_type" in spec:
        out["cell_type"] = vc.check_string(spec["cell_type"], f"{label}.cell_type", max_len=128)
    if "notes" in spec:
        out["notes"] = vc.check_string(spec["notes"], f"{label}.notes", max_len=1000)
    return out


def validate_arc_stack_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "context_cells_spec",
        "query_cells_spec",
        "gene_panel",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"checkpoint", "cell_context", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "arc-stack-request/1":
        raise ValueError("schema_version must be 'arc-stack-request/1'")
    if top["model"] != "arc-stack":
        raise ValueError("model must be 'arc-stack'")

    canonical: dict[str, Any] = {
        "schema_version": "arc-stack-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "arc-stack",
        "context_cells_spec": _check_stack_cells_spec(top["context_cells_spec"], "context_cells_spec"),
        "query_cells_spec": _check_stack_cells_spec(top["query_cells_spec"], "query_cells_spec"),
        "gene_panel": vc.check_gene_list(top["gene_panel"], "gene_panel", min_len=1, max_len=20_000),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "checkpoint" in top:
        canonical["checkpoint"] = vc.check_string(top["checkpoint"], "checkpoint", max_len=256)
    if "cell_context" in top:
        canonical["cell_context"] = vc.check_cell_context(top["cell_context"])
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_tahoe_x1_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "model_variant",
        "adata_reference",
        "return_gene_embeddings",
        "compounds",
        "cell_context",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"genes", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "tahoe-x1-request/1":
        raise ValueError("schema_version must be 'tahoe-x1-request/1'")
    if top["model"] != "tahoe-x1":
        raise ValueError("model must be 'tahoe-x1'")
    variant = top["model_variant"]
    if not isinstance(variant, str) or variant not in TAHOE_VARIANTS:
        raise ValueError(f"model_variant must be one of {sorted(TAHOE_VARIANTS)}")

    raw_compounds = top["compounds"]
    if not isinstance(raw_compounds, list) or not 1 <= len(raw_compounds) <= 128:
        raise ValueError("compounds must be a list of 1..128 compound records")
    seen_names: set[str] = set()
    canonical_compounds: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_compounds):
        c_obj = vc.check_object(
            entry,
            f"compounds[{idx}]",
            frozenset({"name", "smiles", "dose_uM"}),
            frozenset({"chembl_id", "role"}),
        )
        name = vc.check_string(c_obj["name"], f"compounds[{idx}].name", max_len=128)
        if name in seen_names:
            raise ValueError(f"compounds contains duplicate name {name!r}")
        seen_names.add(name)
        item: dict[str, Any] = {
            "name": name,
            "smiles": vc.check_smiles(c_obj["smiles"], f"compounds[{idx}].smiles"),
            "dose_uM": vc.check_float(c_obj["dose_uM"], f"compounds[{idx}].dose_uM", 0.0, 1e6),
        }
        if "chembl_id" in c_obj:
            item["chembl_id"] = vc.check_identifier(
                c_obj["chembl_id"], f"compounds[{idx}].chembl_id", max_len=64
            )
        if "role" in c_obj:
            item["role"] = vc.check_string(c_obj["role"], f"compounds[{idx}].role", max_len=64)
        canonical_compounds.append(item)

    canonical: dict[str, Any] = {
        "schema_version": "tahoe-x1-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "tahoe-x1",
        "model_variant": variant,
        "adata_reference": vc.check_string(top["adata_reference"], "adata_reference", max_len=256),
        "return_gene_embeddings": vc.check_bool(top["return_gene_embeddings"], "return_gene_embeddings"),
        "compounds": canonical_compounds,
        "cell_context": vc.check_cell_context(top["cell_context"]),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "genes" in top:
        canonical["genes"] = vc.check_gene_list(top["genes"], "genes", min_len=1, max_len=20_000)
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_luna_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "adata_reference",
        "dimensions",
        "diffusion_steps",
        "roi_cell_budget",
        "spatial_prior_reference",
        "tissue_compartments",
        "cell_context",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"seed", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "luna-spatial-request/1":
        raise ValueError("schema_version must be 'luna-spatial-request/1'")
    if top["model"] != "luna-epfl":
        raise ValueError("model must be 'luna-epfl'")
    dimensions = top["dimensions"]
    if type(dimensions) is not int or dimensions not in (2, 3):
        raise ValueError("dimensions must be integer 2 or 3")

    canonical: dict[str, Any] = {
        "schema_version": "luna-spatial-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "luna-epfl",
        "adata_reference": vc.check_string(top["adata_reference"], "adata_reference", max_len=256),
        "dimensions": dimensions,
        "diffusion_steps": vc.check_int(top["diffusion_steps"], "diffusion_steps", 10, 2000),
        "roi_cell_budget": vc.check_int(top["roi_cell_budget"], "roi_cell_budget", 10, 50_000),
        "spatial_prior_reference": vc.check_string(
            top["spatial_prior_reference"], "spatial_prior_reference", max_len=256
        ),
        "tissue_compartments": vc.check_string_list(
            top["tissue_compartments"],
            "tissue_compartments",
            min_len=1,
            max_len=64,
            max_item_len=128,
        ),
        "cell_context": vc.check_cell_context(top["cell_context"]),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "seed" in top:
        canonical["seed"] = vc.check_int(top["seed"], "seed", 0, 2_147_483_647)
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_c2s_scale_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "model_variant",
        "task",
        "top_k_genes",
        "cell_sentence",
        "prompt_template",
        "cell_context",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"max_new_tokens", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "c2s-scale-request/1":
        raise ValueError("schema_version must be 'c2s-scale-request/1'")
    if top["model"] != "c2s-scale":
        raise ValueError("model must be 'c2s-scale'")
    variant = top["model_variant"]
    if not isinstance(variant, str) or variant not in C2S_VARIANTS:
        raise ValueError(f"model_variant must be one of {sorted(C2S_VARIANTS)}")
    task = top["task"]
    if not isinstance(task, str) or task not in C2S_TASKS:
        raise ValueError(f"task must be one of {sorted(C2S_TASKS)}")

    top_k = vc.check_int(top["top_k_genes"], "top_k_genes", 10, 2000)
    sentence = vc.check_gene_list(top["cell_sentence"], "cell_sentence", min_len=10, max_len=2000)
    if len(sentence) > top_k:
        raise ValueError("cell_sentence length must not exceed top_k_genes")

    canonical: dict[str, Any] = {
        "schema_version": "c2s-scale-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "c2s-scale",
        "model_variant": variant,
        "task": task,
        "top_k_genes": top_k,
        "cell_sentence": sentence,
        "prompt_template": vc.check_string(top["prompt_template"], "prompt_template", max_len=2000),
        "cell_context": vc.check_cell_context(top["cell_context"]),
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "max_new_tokens" in top:
        canonical["max_new_tokens"] = vc.check_int(top["max_new_tokens"], "max_new_tokens", 1, 4096)
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_omtx_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "hub_model",
        "target_name",
        "protein_sequence",
        "candidate_ligands",
        "negative_control_panel",
        "poll_timeout_seconds",
        "target_repo",
    })
    optional = frozenset({"target_chembl_id", "notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "omtx-screen-request/1":
        raise ValueError("schema_version must be 'omtx-screen-request/1'")
    if top["model"] != "omtx-hosted-bio":
        raise ValueError("model must be 'omtx-hosted-bio'")
    hub_model = top["hub_model"]
    if not isinstance(hub_model, str) or hub_model not in OMTX_HUB_MODELS:
        raise ValueError(f"hub_model must be one of {sorted(OMTX_HUB_MODELS)}")

    raw_ligands = top["candidate_ligands"]
    if not isinstance(raw_ligands, list) or not 1 <= len(raw_ligands) <= 64:
        raise ValueError("candidate_ligands must contain 1..64 ligand entries")
    seen_ids: set[str] = set()
    canonical_ligands: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_ligands):
        lig = vc.check_object(
            entry,
            f"candidate_ligands[{idx}]",
            frozenset({"id", "smiles"}),
            frozenset({"name", "chembl_id", "role"}),
        )
        lig_id = vc.check_identifier(lig["id"], f"candidate_ligands[{idx}].id", max_len=64)
        if lig_id in seen_ids:
            raise ValueError(f"candidate_ligands contains duplicate id {lig_id!r}")
        seen_ids.add(lig_id)
        item: dict[str, Any] = {
            "id": lig_id,
            "smiles": vc.check_smiles(lig["smiles"], f"candidate_ligands[{idx}].smiles"),
        }
        if "name" in lig:
            item["name"] = vc.check_string(lig["name"], f"candidate_ligands[{idx}].name", max_len=128)
        if "chembl_id" in lig:
            item["chembl_id"] = vc.check_identifier(
                lig["chembl_id"], f"candidate_ligands[{idx}].chembl_id", max_len=64
            )
        if "role" in lig:
            item["role"] = vc.check_string(lig["role"], f"candidate_ligands[{idx}].role", max_len=64)
        canonical_ligands.append(item)

    canonical: dict[str, Any] = {
        "schema_version": "omtx-screen-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "omtx-hosted-bio",
        "hub_model": hub_model,
        "target_name": vc.check_string(top["target_name"], "target_name", max_len=128),
        "protein_sequence": vc.check_protein_sequence(top["protein_sequence"]),
        "candidate_ligands": canonical_ligands,
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "poll_timeout_seconds": vc.check_int(top["poll_timeout_seconds"], "poll_timeout_seconds", 1, 600),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "target_chembl_id" in top:
        canonical["target_chembl_id"] = vc.check_identifier(
            top["target_chembl_id"], "target_chembl_id", max_len=64
        )
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


def validate_bionemo_nim_request(request: Any) -> bytes:
    required = frozenset({
        "schema_version",
        "request_id",
        "model",
        "nim_model",
        "modality",
        "payload_summary",
        "negative_control_panel",
        "target_repo",
    })
    optional = frozenset({"notes"})
    top = vc.check_object(request, "request", required, optional)
    if top["schema_version"] != "bionemo-nim-request/1":
        raise ValueError("schema_version must be 'bionemo-nim-request/1'")
    if top["model"] != "nvidia-bionemo-nim":
        raise ValueError("model must be 'nvidia-bionemo-nim'")
    nim_model = top["nim_model"]
    if not isinstance(nim_model, str) or nim_model not in BIONEMO_NIM_MODELS:
        raise ValueError(f"nim_model must be one of {sorted(BIONEMO_NIM_MODELS)}")
    modality = top["modality"]
    if not isinstance(modality, str) or modality not in BIONEMO_MODALITIES:
        raise ValueError(f"modality must be one of {sorted(BIONEMO_MODALITIES)}")

    ps = vc.check_object(
        top["payload_summary"],
        "payload_summary",
        frozenset({"target_description", "entity_count", "estimated_vram_offload_reason"}),
        frozenset({"reference_accession", "pdb_or_afdb_checked", "companion_cli"}),
    )
    canonical_ps: dict[str, Any] = {
        "target_description": vc.check_string(
            ps["target_description"], "payload_summary.target_description", max_len=512
        ),
        "entity_count": vc.check_int(ps["entity_count"], "payload_summary.entity_count", 1, 100_000),
        "estimated_vram_offload_reason": vc.check_string(
            ps["estimated_vram_offload_reason"],
            "payload_summary.estimated_vram_offload_reason",
            max_len=512,
        ),
    }
    if "reference_accession" in ps:
        canonical_ps["reference_accession"] = vc.check_string(
            ps["reference_accession"], "payload_summary.reference_accession", max_len=128
        )
    if "pdb_or_afdb_checked" in ps:
        canonical_ps["pdb_or_afdb_checked"] = vc.check_bool(
            ps["pdb_or_afdb_checked"], "payload_summary.pdb_or_afdb_checked"
        )
    if "companion_cli" in ps:
        canonical_ps["companion_cli"] = vc.check_string(
            ps["companion_cli"], "payload_summary.companion_cli", max_len=128
        )

    canonical: dict[str, Any] = {
        "schema_version": "bionemo-nim-request/1",
        "request_id": vc.check_identifier(top["request_id"], "request_id"),
        "model": "nvidia-bionemo-nim",
        "nim_model": nim_model,
        "modality": modality,
        "payload_summary": canonical_ps,
        "negative_control_panel": vc.check_negative_control_panel(top["negative_control_panel"]),
        "target_repo": vc.check_repo(top["target_repo"]),
    }
    if "notes" in top:
        canonical["notes"] = vc.check_string(top["notes"], "notes", max_len=2000)
    return vc.canonical_json_bytes(canonical)


# ---------- per-adapter response validators ----------


def _check_common_response_ids(
    result: dict[str, Any],
    canonical_request: dict[str, Any],
    expected_model: str,
    adapter_id: str,
) -> None:
    if result.get("request_id") not in (None, canonical_request["request_id"]):
        raise vc.VirtualCellError(f"{adapter_id} response request_id does not match submission")
    if result.get("model") not in (None, expected_model):
        raise vc.VirtualCellError(f"{adapter_id} response model does not match {expected_model}")


def _validate_arc_state_st_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "arc-state-st", "arc-state-st")
    payload = result.get("transitions") if "transitions" in result else result.get("predictions")
    if not isinstance(payload, (dict, list)) or not payload:
        raise vc.VirtualCellError(
            "arc-state-st response must include non-empty 'transitions' or 'predictions'"
        )
    return {
        "output_count": len(payload),
        "perturbations_requested": len(canonical_request["perturbations"]),
    }


def _validate_arc_state_se_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "arc-state-se", "arc-state-se")
    payload = result.get("embeddings") if "embeddings" in result else result.get("embedding_summary")
    if not isinstance(payload, (dict, list)) or not payload:
        raise vc.VirtualCellError(
            "arc-state-se response must include non-empty 'embeddings' or 'embedding_summary'"
        )
    checkpoint = result.get("checkpoint") or canonical_request["checkpoint"]
    if not isinstance(checkpoint, str) or vc.contains_host_path(checkpoint):
        raise vc.VirtualCellError(
            "arc-state-se response checkpoint contains a forbidden host path"
        )
    return {
        "embedding_records": len(payload),
        "checkpoint": checkpoint,
    }


def _validate_arc_stack_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "arc-stack", "arc-stack")
    payload = (
        result.get("in_context_outputs")
        if "in_context_outputs" in result
        else result.get("predictions")
    )
    if not isinstance(payload, (dict, list)) or not payload:
        raise vc.VirtualCellError(
            "arc-stack response must include non-empty 'in_context_outputs' or 'predictions'"
        )
    return {
        "output_count": len(payload),
        "gene_panel_size": len(canonical_request["gene_panel"]),
    }


def _validate_tahoe_x1_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "tahoe-x1", "tahoe-x1")
    payload = (
        result.get("compound_embeddings")
        if "compound_embeddings" in result
        else result.get("predictions")
    )
    if not isinstance(payload, (dict, list)) or not payload:
        raise vc.VirtualCellError(
            "tahoe-x1 response must include non-empty 'compound_embeddings' or 'predictions'"
        )
    return {
        "output_count": len(payload),
        "model_variant": canonical_request["model_variant"],
        "compounds_requested": len(canonical_request["compounds"]),
    }


def _validate_luna_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "luna-epfl", "luna")
    payload = (
        result.get("reconstructed_coordinates")
        if "reconstructed_coordinates" in result
        else result.get("spatial_summary")
    )
    if not isinstance(payload, (dict, list)) or not payload:
        raise vc.VirtualCellError(
            "luna response must include non-empty 'reconstructed_coordinates' or 'spatial_summary'"
        )
    return {
        "output_count": len(payload),
        "dimensions": canonical_request["dimensions"],
        "roi_cell_budget": canonical_request["roi_cell_budget"],
    }


def _validate_c2s_scale_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "c2s-scale", "c2s-scale")
    generated = result.get("generated_text")
    preds = result.get("predictions")
    sentence_out = result.get("cell_sentence_output")
    if isinstance(generated, str) and generated.strip():
        return {
            "output_kind": "generated_text",
            "output_chars": len(generated),
            "model_variant": canonical_request["model_variant"],
            "task": canonical_request["task"],
        }
    if isinstance(preds, (dict, list)) and preds:
        return {
            "output_kind": "predictions",
            "output_count": len(preds),
            "model_variant": canonical_request["model_variant"],
            "task": canonical_request["task"],
        }
    if isinstance(sentence_out, list) and sentence_out:
        return {
            "output_kind": "cell_sentence_output",
            "output_count": len(sentence_out),
            "model_variant": canonical_request["model_variant"],
            "task": canonical_request["task"],
        }
    raise vc.VirtualCellError(
        "c2s-scale response must include non-empty 'generated_text', 'predictions', or 'cell_sentence_output'"
    )


def _validate_omtx_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "omtx-hosted-bio", "omtx")
    if result.get("hub_model") not in (None, canonical_request["hub_model"]):
        raise vc.VirtualCellError("omtx response hub_model does not match submission")
    scores = (
        result.get("scores")
        if "scores" in result
        else (result.get("predictions") if "predictions" in result else result.get("results"))
    )
    if not isinstance(scores, (dict, list)) or not scores:
        raise vc.VirtualCellError(
            "omtx response must include non-empty 'scores', 'predictions', or 'results'"
        )
    if len(scores) > 1024:
        raise vc.VirtualCellError("omtx response exceeds ligand score limit")
    if isinstance(scores, dict):
        for lig_id, val in scores.items():
            if not isinstance(lig_id, str) or not vc.IDENTIFIER_RE.fullmatch(lig_id):
                raise vc.VirtualCellError(f"omtx response contains invalid ligand key {lig_id!r}")
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
                raise vc.VirtualCellError(f"omtx response contains non-finite score for {lig_id!r}")
    return {
        "scored_count": len(scores),
        "hub_model": canonical_request["hub_model"],
        "ligands_requested": len(canonical_request["candidate_ligands"]),
    }


def _validate_bionemo_nim_response(
    result: dict[str, Any], canonical_request: dict[str, Any]
) -> dict[str, Any]:
    _check_common_response_ids(result, canonical_request, "nvidia-bionemo-nim", "bionemo-nim")
    if result.get("nim_model") not in (None, canonical_request["nim_model"]):
        raise vc.VirtualCellError("bionemo-nim response nim_model does not match submission")
    payload = (
        result.get("outputs")
        if "outputs" in result
        else (result.get("predictions") if "predictions" in result else result.get("preflight"))
    )
    if isinstance(payload, (dict, list)) and payload:
        return {
            "output_count": len(payload),
            "nim_model": canonical_request["nim_model"],
            "modality": canonical_request["modality"],
        }
    status_val = result.get("status")
    if isinstance(status_val, str) and status_val.lower() in {"ok", "ready", "complete", "completed"}:
        return {
            "output_count": 0,
            "remote_status": status_val.lower(),
            "nim_model": canonical_request["nim_model"],
            "modality": canonical_request["modality"],
        }
    raise vc.VirtualCellError(
        "bionemo-nim response must include non-empty 'outputs', 'predictions', 'preflight', or ready 'status'"
    )


# ---------- OMTX bounded async transport ----------


def _resolve_omtx_urls(endpoint: str, hub_model: str) -> tuple[str, str]:
    """Derive start and status base URLs on the exact validated OMTX origin."""
    validated = vc.validate_endpoint_url(
        endpoint, "OMTX_ENDPOINT_URL", allow_loopback_http=False
    )
    parsed = urlsplit(validated)
    if parsed.query or parsed.fragment:
        raise ValueError("OMTX_ENDPOINT_URL must not contain query parameters or fragments")
    path_no_slash = parsed.path.rstrip("/")
    hub_prefix = f"/v2/hub/{hub_model}"
    if "/v2/hub/" in path_no_slash:
        idx = path_no_slash.index("/v2/hub/")
        after = path_no_slash[idx + len("/v2/hub/"):]
        seg = after.split("/", 1)[0]
        if seg != hub_model:
            raise ValueError(
                f"OMTX_ENDPOINT_URL hub model {seg!r} conflicts with request hub_model {hub_model!r}"
            )
        rest = after[len(seg):]
        if rest not in ("", "/start"):
            raise ValueError(
                f"OMTX_ENDPOINT_URL contains unexpected path suffix {rest!r} after {hub_prefix}"
            )
        status_path = path_no_slash[:idx] + hub_prefix
        start_path = f"{status_path}/start"
    elif path_no_slash.endswith("/start"):
        status_path = path_no_slash[: -len("/start")]
        start_path = path_no_slash
    else:
        status_path = f"{path_no_slash}{hub_prefix}"
        start_path = f"{status_path}/start"
    status_base = urlunsplit((parsed.scheme, parsed.netloc, status_path, "", ""))
    start_url = urlunsplit((parsed.scheme, parsed.netloc, start_path, "", ""))
    return start_url, status_base


def _send_omtx(
    endpoint: str,
    encoded: bytes,
    api_key: str,
    timeout: float,
    *,
    hub_model: str,
    poll_timeout_seconds: int,
    max_polls: int = DEFAULT_OMTX_MAX_POLLS,
    poll_interval: float = DEFAULT_OMTX_POLL_INTERVAL_SECONDS,
    opener_factory=None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> tuple[dict[str, Any], bytes, int, int, str | None]:
    """Submit to OMTX /v2/hub/<model>/start and perform bounded same-origin status polling."""
    if type(max_polls) is not int or not 1 <= max_polls <= 300:
        raise ValueError("max_polls must be an integer between 1 and 300")
    if (
        isinstance(poll_interval, bool)
        or not isinstance(poll_interval, (int, float))
        or not math.isfinite(poll_interval)
        or not 0.0 <= poll_interval <= 60.0
    ):
        raise ValueError("poll_interval must be between 0 and 60 seconds")

    start_url, status_base = _resolve_omtx_urls(endpoint, hub_model)
    result, raw, status_code = vc._send_json(
        start_url,
        method="POST",
        encoded=encoded,
        api_key=api_key,
        key_env="OMTX_API_KEY",
        timeout=timeout,
        allow_loopback_http=False,
        accepted_statuses=(200, 202),
        opener_factory=opener_factory,
        adapter_label="omtx",
    )

    raw_start_status = result.get("status")
    remote_status = raw_start_status.strip().lower() if isinstance(raw_start_status, str) else ""
    has_payload = any(k in result for k in ("scores", "predictions", "results"))
    raw_job_id = result.get("job_id")
    valid_job_id = (
        raw_job_id
        if isinstance(raw_job_id, str) and vc.IDENTIFIER_RE.fullmatch(raw_job_id)
        else None
    )
    if has_payload and (not remote_status or remote_status in OMTX_TERMINAL_COMPLETE):
        return result, raw, status_code, 0, valid_job_id
    if remote_status in OMTX_TERMINAL_FAILED:
        raise vc.VirtualCellError(
            f"omtx job failed immediately (status={remote_status})",
            http_status=status_code,
            submission_unknown=False,
            remote_job_id=valid_job_id,
            polls_completed=0,
        )

    if valid_job_id is None:
        if has_payload:
            return result, raw, status_code, 0, None
        raise vc.VirtualCellError(
            "omtx /start response missing valid job_id or immediate result payload",
            http_status=status_code,
            submission_unknown=True,
        )
    job_id = valid_job_id

    # Strictly same-origin poll URL constructed from validated status_base + ASCII job_id
    poll_url = f"{status_base}/status/{job_id}"
    deadline = monotonic_fn() + float(poll_timeout_seconds)
    last_status = status_code
    polls = 0
    transient_retries = 0
    just_retried = False
    while polls < max_polls:
        remaining = deadline - monotonic_fn()
        if remaining < 1e-6:
            break
        if not just_retried and poll_interval > 0:
            sleep_for = min(float(poll_interval), remaining)
            if sleep_for > 0:
                sleep_fn(sleep_for)
            remaining = deadline - monotonic_fn()
            if remaining < 1e-6:
                break
        just_retried = False
        polls += 1
        poll_http_timeout = min(timeout, float(poll_timeout_seconds), remaining)
        try:
            poll_res, poll_raw, poll_code = vc._send_json(
                poll_url,
                method="GET",
                encoded=None,
                api_key=api_key,
                key_env="OMTX_API_KEY",
                timeout=poll_http_timeout,
                min_timeout=1e-6,
                allow_loopback_http=False,
                accepted_statuses=(200, 202),
                opener_factory=opener_factory,
                adapter_label="omtx",
            )
        except vc.VirtualCellError as exc:
            if exc.http_status is not None:
                last_status = exc.http_status
            is_transient = (
                exc.http_status in (408, 429)
                or (exc.http_status is not None and 500 <= exc.http_status <= 599)
                or (exc.http_status is None and exc.submission_unknown)
            )
            if not is_transient:
                raise vc.VirtualCellError(
                    str(exc),
                    http_status=exc.http_status,
                    submission_unknown=True,
                    remote_job_id=job_id,
                    polls_completed=polls,
                ) from None
            if polls >= max_polls:
                break
            remaining = deadline - monotonic_fn()
            if remaining < 1e-6:
                break
            backoff = min(remaining, max(1.0, float(2 ** transient_retries)))
            transient_retries += 1
            sleep_fn(backoff)
            just_retried = True
            continue

        transient_retries = 0
        last_status = poll_code
        poll_job_id = poll_res.get("job_id")
        if poll_job_id not in (None, job_id):
            raise vc.VirtualCellError(
                f"omtx poll response job_id {poll_job_id!r} does not match submitted job_id {job_id!r}",
                http_status=poll_code,
                submission_unknown=True,
                remote_job_id=job_id,
                polls_completed=polls,
            )
        raw_p_status = poll_res.get("status")
        p_status = raw_p_status.strip().lower() if isinstance(raw_p_status, str) else ""
        p_has_payload = any(k in poll_res for k in ("scores", "predictions", "results"))
        if p_status in OMTX_TERMINAL_COMPLETE or (not p_status and p_has_payload):
            return poll_res, poll_raw, poll_code, polls, job_id
        if p_status in OMTX_TERMINAL_FAILED:
            raise vc.VirtualCellError(
                f"omtx async job failed (status={p_status})",
                http_status=poll_code,
                submission_unknown=False,
                remote_job_id=job_id,
                polls_completed=polls,
            )
        if p_status and p_status not in OMTX_PENDING_STATUSES:
            raise vc.VirtualCellError(
                f"omtx async job returned unexpected status {p_status!r}",
                http_status=poll_code,
                submission_unknown=True,
                remote_job_id=job_id,
                polls_completed=polls,
            )

    raise vc.VirtualCellError(
        f"omtx async job did not complete within poll budget ({polls} polls, {poll_timeout_seconds}s); "
        "submission status is unknown",
        http_status=last_status,
        submission_unknown=True,
        remote_job_id=job_id,
        polls_completed=polls,
    )


# ---------- adapter registry definitions ----------


ADAPTER_SPECS: dict[str, AdapterSpec] = {
    "arc-state-st": AdapterSpec(
        adapter_id="arc-state-st",
        model_id="arc-state-st",
        schema_version="arc-state-st-request/1",
        description="Arc Institute State ST (state tx) cell-set perturbation transition adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "ARC_STATE_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "ARC_STATE_ENDPOINT_URL", None, False, False),
            "nvidia_nim": ProviderSpec("nvidia_nim", "ARC_STATE_ENDPOINT_URL", "NVIDIA_API_KEY", False, True),
        },
        validator=validate_arc_state_st_request,
        response_validator=_validate_arc_state_st_response,
        interpretation=(
            "Arc State ST cell-set perturbation transitions are in_silico_or_synthetic_only "
            "hypotheses requiring non-targeting controls, linear-PCA baselines, and donor-held-out "
            "wet-lab validation."
        ),
    ),
    "arc-state-se": AdapterSpec(
        adapter_id="arc-state-se",
        model_id="arc-state-se",
        schema_version="arc-state-se-request/1",
        description="Arc Institute State SE (state emb / SE-600M) embedding manifold adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "ARC_STATE_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "ARC_STATE_ENDPOINT_URL", None, False, False),
            "nvidia_nim": ProviderSpec("nvidia_nim", "ARC_STATE_ENDPOINT_URL", "NVIDIA_API_KEY", False, True),
        },
        validator=validate_arc_state_se_request,
        response_validator=_validate_arc_state_se_response,
        interpretation=(
            "Arc State SE single-cell embeddings are in_silico_or_synthetic_only exploratory "
            "representations; they do not substitute for donor-grouped statistical baselines or "
            "batch/chemistry confound audits."
        ),
    ),
    "arc-stack": AdapterSpec(
        adapter_id="arc-stack",
        model_id="arc-stack",
        schema_version="arc-stack-request/1",
        description="Arc Institute Stack (Stack-Large-Aligned) tabular zero-shot in-context adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "ARC_STACK_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "ARC_STACK_ENDPOINT_URL", None, False, False),
        },
        validator=validate_arc_stack_request,
        response_validator=_validate_arc_stack_response,
        interpretation=(
            "Arc Stack tabular in-context predictions are in_silico_or_synthetic_only hypotheses "
            "requiring label-shuffled prompt null checks and donor-grouped holdout validation."
        ),
    ),
    "tahoe-x1": AdapterSpec(
        adapter_id="tahoe-x1",
        model_id="tahoe-x1",
        schema_version="tahoe-x1-request/1",
        description="Tahoe-x1 (Tx1-70M/1B/3B) drug-perturbed single-cell foundation adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "TAHOE_X1_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "TAHOE_X1_ENDPOINT_URL", None, False, False),
            "nvidia_nim": ProviderSpec("nvidia_nim", "TAHOE_X1_ENDPOINT_URL", "NVIDIA_API_KEY", False, True),
        },
        validator=validate_tahoe_x1_request,
        response_validator=_validate_tahoe_x1_response,
        interpretation=(
            "Tahoe-x1 compound perturbation outputs are in_silico_or_synthetic_only hypotheses "
            "pretrained largely on cancer cell lines; they require Bemis-Murcko scaffold splits "
            "and primary non-transformed cell controls."
        ),
    ),
    "luna": AdapterSpec(
        adapter_id="luna",
        model_id="luna-epfl",
        schema_version="luna-spatial-request/1",
        description="EPFL MLBio LUNA 2D/3D generative spatial tissue reconstruction adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "LUNA_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "LUNA_ENDPOINT_URL", None, False, False),
        },
        validator=validate_luna_request,
        response_validator=_validate_luna_response,
        interpretation=(
            "LUNA generative spatial reconstructions are in_silico_or_synthetic_only hypotheses "
            "requiring coordinate-permutation nulls and direct histology; they never substitute "
            "for measured tissue architecture or viability."
        ),
    ),
    "c2s-scale": AdapterSpec(
        adapter_id="c2s-scale",
        model_id="c2s-scale",
        schema_version="c2s-scale-request/1",
        description="van Dijk Lab C2S-Scale rank-ordered cell-sentence transcriptomic LLM adapter",
        default_provider="local_gpu",
        providers={
            "local_gpu": ProviderSpec("local_gpu", "C2S_SCALE_ENDPOINT_URL", None, True, False),
            "cloud_https": ProviderSpec("cloud_https", "C2S_SCALE_ENDPOINT_URL", None, False, False),
        },
        validator=validate_c2s_scale_request,
        response_validator=_validate_c2s_scale_response,
        interpretation=(
            "C2S-Scale cell-sentence LLM outputs are in_silico_or_synthetic_only hypotheses "
            "requiring gene-rank-shuffled null prompts and non-senescent inflammatory specificity "
            "controls."
        ),
    ),
    "omtx": AdapterSpec(
        adapter_id="omtx",
        model_id="omtx-hosted-bio",
        schema_version="omtx-screen-request/1",
        description="OMTX hosted bio API (/v2/hub/<model>/start + bounded async polling; HTTPS-only)",
        default_provider="omtx",
        providers={
            "omtx": ProviderSpec("omtx", "OMTX_ENDPOINT_URL", "OMTX_API_KEY", False, True),
        },
        validator=validate_omtx_request,
        response_validator=_validate_omtx_response,
        interpretation=(
            "OMTX hosted ligand-screening and structural watch outputs are "
            "in_silico_or_synthetic_only hypotheses requiring PAINS filtering, Bemis-Murcko "
            "scaffold-split active/inactive controls, and wet-lab confirmation."
        ),
    ),
    "bionemo-nim": AdapterSpec(
        adapter_id="bionemo-nim",
        model_id="nvidia-bionemo-nim",
        schema_version="bionemo-nim-request/1",
        description="NVIDIA BioNeMo NIM unified structural & virtual-cell watch preflight (HTTPS-only)",
        default_provider="nvidia_nim",
        providers={
            "nvidia_nim": ProviderSpec(
                "nvidia_nim", "BIONEMO_NIM_ENDPOINT_URL", "NVIDIA_API_KEY", False, True
            ),
        },
        validator=validate_bionemo_nim_request,
        response_validator=_validate_bionemo_nim_response,
        interpretation=(
            "NVIDIA BioNeMo NIM preflight and hosted structural/virtual-cell watch outputs are "
            "in_silico_or_synthetic_only hypotheses; fetch experimental PDB/AFDB first and never "
            "treat predicted scores as measured affinity or clinical authorization."
        ),
    ),
}

ALL_VALIDATABLE_ADAPTERS: tuple[str, ...] = ("cellgemma", *ADAPTER_SPECS.keys())


# ---------- unified readiness & adapter listing ----------


STATUS_ADAPTER_SPECS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("cellgemma", "cellgemma-e4b", ("CELLGEMMA_ENDPOINT_URL", "NVIDIA_API_KEY", "OMTX_API_KEY"), "regen cellgemma"),
    ("fold-nvidia", "nvidia-openfold3", ("NVIDIA_API_KEY",), "regen fold-nvidia"),
    ("boltz2", "nvidia-boltz2", ("NVIDIA_API_KEY",), "regen boltz2"),
    ("fold-japanfold", "japanfold-openfold3", ("JAPANFOLD_API_KEY",), "regen fold-japanfold"),
    ("omtx", "omtx-hosted-bio", ("OMTX_ENDPOINT_URL", "OMTX_API_KEY"), "regen omtx"),
    ("arc-state-st", "arc-state-st", ("ARC_STATE_ENDPOINT_URL", "NVIDIA_API_KEY"), "regen vc predict --adapter arc-state-st"),
    ("arc-state-se", "arc-state-se", ("ARC_STATE_ENDPOINT_URL", "NVIDIA_API_KEY"), "regen vc predict --adapter arc-state-se"),
    ("arc-stack", "arc-stack", ("ARC_STACK_ENDPOINT_URL",), "regen vc predict --adapter arc-stack"),
    ("tahoe-x1", "tahoe-x1", ("TAHOE_X1_ENDPOINT_URL", "NVIDIA_API_KEY"), "regen vc predict --adapter tahoe-x1"),
    ("luna", "luna-epfl", ("LUNA_ENDPOINT_URL",), "regen vc predict --adapter luna"),
    ("c2s-scale", "c2s-scale", ("C2S_SCALE_ENDPOINT_URL",), "regen vc predict --adapter c2s-scale"),
    ("bionemo-nim", "nvidia-bionemo-nim", ("BIONEMO_NIM_ENDPOINT_URL", "NVIDIA_API_KEY"), "regen vc predict --adapter bionemo-nim"),
    ("talkfold", "talkfold", ("TALKFOLD_BOLTZ2_CACHE", "OPENAI_API_KEY", "GEMINI_API_KEY"), "regen talkfold"),
)

# Explicit static tuple literal so scripts/validate_env.py (ast.literal_eval) discovers every var.
# Parity with tuple(sorted(fmodels.ALLOWED_ENV_VARS)) is enforced in unit tests.
ALL_ENV_VARS_TRACKED: tuple[str, ...] = (
    "ARC_STACK_ENDPOINT_URL",
    "ARC_STATE_ENDPOINT_URL",
    "BIONEMO_NIM_ENDPOINT_URL",
    "C2S_SCALE_ENDPOINT_URL",
    "CELLGEMMA_ENDPOINT_URL",
    "GEMINI_API_KEY",
    "JAPANFOLD_API_KEY",
    "LUNA_ENDPOINT_URL",
    "NVIDIA_API_KEY",
    "OMTX_API_KEY",
    "OMTX_ENDPOINT_URL",
    "OPENAI_API_KEY",
    "TAHOE_X1_ENDPOINT_URL",
    "TALKFOLD_BOLTZ2_CACHE",
)


def env_readiness_report(
    environ: Mapping[str, str] | None = None,
    *,
    adapter_filter: str | None = None,
) -> dict[str, Any]:
    """Presence-only boolean readiness across all virtual-cell & hosted adapters.

    Reads ONLY already-injected process ``os.environ``; NEVER reads ``.env`` and
    NEVER echoes, hashes, or reveals secret values or lengths.
    """
    env = os.environ if environ is None else environ
    env_vars_status: dict[str, dict[str, Any]] = {}
    for var in ALL_ENV_VARS_TRACKED:
        val = env.get(var, "")
        env_vars_status[var] = {
            "configured": isinstance(val, str) and bool(val.strip()),
            "configured_not_verified": True,
        }

    adapters: dict[str, dict[str, Any]] = {}
    for adapter_id, model_id, req_vars, cli_cmd in STATUS_ADAPTER_SPECS:
        if adapter_filter and adapter_id != adapter_filter:
            continue
        var_flags = {var: env_vars_status[var]["configured"] for var in req_vars}
        # Presence summary: TalkFold uses local Boltz-2 cache / host CLI (not an HTTP *_ENDPOINT_URL)
        endpoint_vars = [v for v in req_vars if v.endswith("_ENDPOINT_URL")]
        key_vars = [v for v in req_vars if v.endswith("_API_KEY")]
        if adapter_id == "talkfold":
            endpoint_set: bool | None = None
            any_key_set = any(var_flags[v] for v in key_vars)
            all_required_set = bool(var_flags.get("TALKFOLD_BOLTZ2_CACHE", False))
        else:
            endpoint_set = True if not endpoint_vars else all(var_flags[v] for v in endpoint_vars)
            any_key_set = True if not key_vars else any(var_flags[v] for v in key_vars)
            all_required_set = bool(endpoint_set) and (
                all(var_flags[v] for v in key_vars)
                if adapter_id in {"fold-nvidia", "boltz2", "fold-japanfold", "omtx", "bionemo-nim"}
                else True
            )
        adapters[adapter_id] = {
            "adapter_id": adapter_id,
            "model_id": model_id,
            "cli_entrypoint": cli_cmd,
            "env_vars": var_flags,
            "endpoint_configured": endpoint_set,
            "provider_key_configured": any_key_set if key_vars else None,
            "ready_for_opt_in_cli": all_required_set,
            "configured_not_verified": True,
        }

    return {
        "schema_version": ADAPTER_REGISTRY_SCHEMA_VERSION,
        "read_only": True,
        "remote_execution_via_mcp_or_desk_allowed": False,
        "configured_not_verified": True,
        "evidence_tier_ceiling": vc.EVIDENCE_TIER,
        **vc.epistemic_stamp(),
        "env_vars": env_vars_status,
        "adapters": adapters,
    }


def list_adapters() -> list[dict[str, Any]]:
    """Return structured metadata for cellgemma plus all 8 settlement-007 adapters."""
    rows: list[dict[str, Any]] = [
        {
            "adapter_id": "cellgemma",
            "model_id": "cellgemma-e4b",
            "upstream_id": regen_cellgemma.MODEL_ID,
            "schema_version": regen_cellgemma.SCHEMA_VERSION,
            "description": "Google CellGemma perturbation-screening adapter (delegates to regen_cellgemma.py)",
            "default_provider": "local_sglang",
            "providers": list(regen_cellgemma.ALLOWED_PROVIDERS),
            "endpoint_env": "CELLGEMMA_ENDPOINT_URL",
            "key_envs": ["NVIDIA_API_KEY", "OMTX_API_KEY"],
            "loopback_http_providers": ["local_sglang"],
            "output_dir": "data/virtual_cells/cellgemma",
            "cli": "regen cellgemma | regen vc validate/predict --adapter cellgemma",
            **vc.epistemic_stamp(),
        }
    ]
    for spec in ADAPTER_SPECS.values():
        endpoint_envs = sorted({p.endpoint_env for p in spec.providers.values()})
        key_envs = sorted({p.key_env for p in spec.providers.values() if p.key_env})
        loopback_providers = sorted(
            p.name for p in spec.providers.values() if p.allow_loopback_http
        )
        entry: dict[str, Any] = {
            "adapter_id": spec.adapter_id,
            "model_id": spec.model_id,
            "schema_version": spec.schema_version,
            "description": spec.description,
            "default_provider": spec.default_provider,
            "providers": list(spec.providers.keys()),
            "endpoint_env": endpoint_envs[0] if len(endpoint_envs) == 1 else endpoint_envs,
            "key_envs": key_envs,
            "loopback_http_providers": loopback_providers,
            "output_dir": f"data/virtual_cells/{spec.adapter_id}",
            "cli": (
                "regen omtx | regen vc validate/predict --adapter omtx"
                if spec.adapter_id == "omtx"
                else f"regen vc validate/predict --adapter {spec.adapter_id}"
            ),
            **vc.epistemic_stamp(),
        }
        if spec.adapter_id == "bionemo-nim":
            entry["foundation_model_ids"] = ["nvidia-openfold3", "nvidia-boltz2"]
        rows.append(entry)
    return rows


# ---------- unified validate & predict API ----------


def validate_request(adapter_id: str, request: Any) -> bytes:
    """Strictly validate a request object for any supported adapter."""
    if adapter_id == "cellgemma":
        return regen_cellgemma.validate_request(request)
    if adapter_id not in ADAPTER_SPECS:
        raise ValueError(
            f"unknown adapter {adapter_id!r}; expected one of {list(ALL_VALIDATABLE_ADAPTERS)}"
        )
    return ADAPTER_SPECS[adapter_id].validator(request)


def validate_file(adapter_id: str, path: Path) -> dict[str, Any]:
    """Offline deterministic validation + canonical SHA-256 summary (zero network/provenance)."""
    if adapter_id == "cellgemma":
        summary = regen_cellgemma.validate_file(path)
        return {"adapter_id": "cellgemma", **summary}
    if adapter_id not in ADAPTER_SPECS:
        raise ValueError(
            f"unknown adapter {adapter_id!r}; expected one of {list(ALL_VALIDATABLE_ADAPTERS)}"
        )
    raw_request = vc.read_request_file(path)
    encoded = ADAPTER_SPECS[adapter_id].validator(raw_request)
    canonical = json.loads(encoded.decode("utf-8"))
    return {
        "status": "valid",
        "adapter_id": adapter_id,
        "schema_version": canonical["schema_version"],
        "request_id": canonical["request_id"],
        "model": canonical["model"],
        "target_repo": canonical["target_repo"],
        "negative_control_count": len(canonical["negative_control_panel"]),
        "canonical_bytes": len(encoded),
        "canonical_sha256": hashlib.sha256(encoded).hexdigest(),
        **vc.epistemic_stamp(),
    }


def predict(
    adapter_id: str,
    request: Any,
    output_dir: Path | str,
    *,
    provider: str | None = None,
    endpoint: str | None = None,
    api_key: str | None = None,
    timeout: float = 600,
    max_polls: int = DEFAULT_OMTX_MAX_POLLS,
    poll_interval: float = DEFAULT_OMTX_POLL_INTERVAL_SECONDS,
    environ: Mapping[str, str] | None = None,
    send=None,
    opener_factory=None,
    sleep_fn: Callable[[float], None] = time.sleep,
    monotonic_fn: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Submit one explicit opt-in request for an adapter and atomically write receipts."""
    if adapter_id == "cellgemma":
        summary = regen_cellgemma.predict(
            request,
            output_dir,
            provider=provider or "local_sglang",
            endpoint=endpoint,
            api_key=api_key,
            timeout=timeout,
            environ=environ,
            send=send,
            opener_factory=opener_factory,
        )
        summary.setdefault("adapter_id", "cellgemma")
        for k, v in vc.epistemic_stamp().items():
            summary.setdefault(k, v)
        return summary
    if adapter_id not in ADAPTER_SPECS:
        raise ValueError(
            f"unknown adapter {adapter_id!r}; expected one of {list(ALL_VALIDATABLE_ADAPTERS)}"
        )
    spec = ADAPTER_SPECS[adapter_id]
    chosen_provider = provider or spec.default_provider
    if chosen_provider not in spec.providers:
        raise ValueError(
            f"provider for {adapter_id} must be one of {list(spec.providers.keys())}"
        )
    p_spec = spec.providers[chosen_provider]

    encoded = spec.validator(request)
    canonical_request = json.loads(encoded.decode("utf-8"))
    seconds = vc.check_timeout(timeout)

    env = os.environ if environ is None else environ
    raw_endpoint = env.get(p_spec.endpoint_env, "") if endpoint is None else endpoint
    resolved_endpoint = vc.validate_endpoint_url(
        raw_endpoint,
        p_spec.endpoint_env,
        allow_loopback_http=p_spec.allow_loopback_http,
    )
    if p_spec.key_env is not None:
        raw_key = env.get(p_spec.key_env, "") if api_key is None else api_key
        if p_spec.require_key or (isinstance(raw_key, str) and raw_key.strip()):
            resolved_key: str | None = vc.validate_api_key(raw_key, p_spec.key_env)
        else:
            resolved_key = None
    else:
        resolved_key = None

    def _execute() -> tuple[dict[str, Any], bytes, int, dict[str, Any]]:
        remote_job_id: str | None = None
        polls_completed: int | None = None
        if send is not None:
            res_obj, raw_bytes = send(resolved_endpoint, encoded, resolved_key, seconds)
            http_status = 200
            extra_summary: dict[str, Any] = {}
        elif adapter_id == "omtx":
            assert resolved_key is not None
            res_obj, raw_bytes, http_status, polls, remote_job_id = _send_omtx(
                resolved_endpoint,
                encoded,
                resolved_key,
                seconds,
                hub_model=canonical_request["hub_model"],
                poll_timeout_seconds=canonical_request["poll_timeout_seconds"],
                max_polls=max_polls,
                poll_interval=poll_interval,
                opener_factory=opener_factory,
                sleep_fn=sleep_fn,
                monotonic_fn=monotonic_fn,
            )
            polls_completed = polls
            extra_summary = {"polls_completed": polls}
            if remote_job_id is not None:
                extra_summary["remote_job_id"] = remote_job_id
        else:
            res_obj, raw_bytes, http_status = vc._send_json(
                resolved_endpoint,
                method="POST",
                encoded=encoded,
                api_key=resolved_key,
                key_env=p_spec.key_env or "API_KEY",
                timeout=seconds,
                allow_loopback_http=p_spec.allow_loopback_http,
                accepted_statuses=(200,),
                opener_factory=opener_factory,
                adapter_label=adapter_id,
            )
            extra_summary = {}

        if not isinstance(res_obj, dict):
            raise vc.VirtualCellError(
                f"{adapter_id} endpoint returned an invalid result object",
                http_status=http_status,
                submission_unknown=remote_job_id is not None,
                remote_job_id=remote_job_id,
                polls_completed=polls_completed,
            )
        try:
            if send is not None:
                vc.check_json_bounds(res_obj, exc_type=vc.VirtualCellError, label=f"{adapter_id} response")
            validated_summary = spec.response_validator(res_obj, canonical_request)
        except vc.VirtualCellError as exc:
            if remote_job_id is not None and exc.remote_job_id is None:
                exc.remote_job_id = remote_job_id
                exc.submission_unknown = True
            if polls_completed is not None and exc.polls_completed is None:
                exc.polls_completed = polls_completed
            raise
        validated_summary.update(extra_summary)
        return res_obj, raw_bytes, http_status, validated_summary

    return vc.stage_and_publish(
        adapter_id=adapter_id,
        model_id=spec.model_id,
        provider=chosen_provider,
        resolved_endpoint=resolved_endpoint,
        resolved_key=resolved_key,
        encoded_request=encoded,
        canonical_request=canonical_request,
        output_dir=output_dir,
        action=f"vc-{adapter_id}-predict",
        execute_fn=_execute,
        interpretation=spec.interpretation,
        raw_already_verified=(send is None),
    )


# ---------- config/virtual-cell-adapters.json validator & Desk read-only payload ----------


REQUIRED_REGISTRY_TOP_KEYS = frozenset({
    "schema_version",
    "updated_on",
    "disclaimer",
    "epistemic_boundary",
    "evidence_tier_ceiling",
    "confirmatory_claim_allowed",
    "clinical_or_cosmetic_intervention_authorized",
    "scientific_review",
    "remote_execution_via_desk_allowed",
    "remote_execution_via_mcp_allowed",
    "foundation_models_catalog",
    "adapters",
})
REQUIRED_REGISTRY_ENTRY_KEYS = frozenset({
    "foundation_model_id",
    "adapter_id",
    "request_schema",
    "dry_run_fixtures",
    "env_vars",
    "output_dir",
    "cli_commands",
    "providers",
    "loopback_http_allowed",
    "license_review_required",
    "required_negative_control_themes",
    "evidence_tier_ceiling",
    "confirmatory_claim_allowed",
    "clinical_or_cosmetic_intervention_authorized",
    "scientific_review",
})


def validate_adapter_registry(
    doc: Any,
    *,
    foundation_model_ids: set[str] | None = None,
) -> list[str]:
    """Strictly validate config/virtual-cell-adapters.json."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["adapter registry root must be a JSON object"]
    try:
        vc.check_no_host_paths_recursive(doc, "adapter_registry")
    except ValueError as exc:
        errors.append(str(exc))

    missing = sorted(REQUIRED_REGISTRY_TOP_KEYS - set(doc.keys()))
    if missing:
        errors.append(f"adapter registry missing keys: {', '.join(missing)}")
    extra = sorted(set(doc.keys()) - REQUIRED_REGISTRY_TOP_KEYS)
    if extra:
        errors.append(f"adapter registry has unexpected keys: {', '.join(extra)}")

    if doc.get("schema_version") != ADAPTER_REGISTRY_SCHEMA_VERSION:
        errors.append(f"schema_version must be {ADAPTER_REGISTRY_SCHEMA_VERSION!r}")
    if not isinstance(doc.get("updated_on"), str) or not ISO_DATE_RE.fullmatch(doc["updated_on"]):
        errors.append("updated_on must be YYYY-MM-DD")
    if doc.get("evidence_tier_ceiling") != vc.EVIDENCE_TIER:
        errors.append(f"evidence_tier_ceiling must be {vc.EVIDENCE_TIER!r}")
    if doc.get("confirmatory_claim_allowed") is not False:
        errors.append("confirmatory_claim_allowed must be boolean false")
    if doc.get("clinical_or_cosmetic_intervention_authorized") is not False:
        errors.append("clinical_or_cosmetic_intervention_authorized must be boolean false")
    if doc.get("scientific_review") != vc.SCIENTIFIC_REVIEW:
        errors.append(f"scientific_review must be {vc.SCIENTIFIC_REVIEW!r}")
    if doc.get("remote_execution_via_desk_allowed") is not False:
        errors.append("remote_execution_via_desk_allowed must be boolean false")
    if doc.get("remote_execution_via_mcp_allowed") is not False:
        errors.append("remote_execution_via_mcp_allowed must be boolean false")

    entries = doc.get("adapters")
    if not isinstance(entries, list) or not entries:
        errors.append("adapters must be a non-empty list")
        return errors

    seen_model_ids: set[str] = set()
    allowed_env_set = set(ALL_ENV_VARS_TRACKED)
    for idx, entry in enumerate(entries):
        prefix = f"adapters[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        em = sorted(REQUIRED_REGISTRY_ENTRY_KEYS - set(entry.keys()))
        if em:
            errors.append(f"{prefix} missing keys: {', '.join(em)}")
        ee = sorted(set(entry.keys()) - REQUIRED_REGISTRY_ENTRY_KEYS)
        if ee:
            errors.append(f"{prefix} unexpected keys: {', '.join(ee)}")

        mid = entry.get("foundation_model_id")
        if not isinstance(mid, str) or not mid.strip():
            errors.append(f"{prefix}.foundation_model_id must be a non-empty string")
        elif mid in seen_model_ids:
            errors.append(f"duplicate foundation_model_id {mid!r}")
        else:
            seen_model_ids.add(mid)

        if entry.get("license_review_required") is not True:
            errors.append(f"{prefix}.license_review_required must be boolean true")
        if entry.get("evidence_tier_ceiling") != vc.EVIDENCE_TIER:
            errors.append(f"{prefix}.evidence_tier_ceiling must be {vc.EVIDENCE_TIER!r}")
        if entry.get("confirmatory_claim_allowed") is not False:
            errors.append(f"{prefix}.confirmatory_claim_allowed must be boolean false")
        if entry.get("clinical_or_cosmetic_intervention_authorized") is not False:
            errors.append(
                f"{prefix}.clinical_or_cosmetic_intervention_authorized must be boolean false"
            )
        if entry.get("scientific_review") != vc.SCIENTIFIC_REVIEW:
            errors.append(f"{prefix}.scientific_review must be {vc.SCIENTIFIC_REVIEW!r}")
        if type(entry.get("loopback_http_allowed")) is not bool:
            errors.append(f"{prefix}.loopback_http_allowed must be boolean")

        for list_field in (
            "dry_run_fixtures",
            "cli_commands",
            "providers",
            "required_negative_control_themes",
        ):
            items = entry.get(list_field)
            if not isinstance(items, list) or not items or not all(
                isinstance(x, str) and x.strip() for x in items
            ):
                errors.append(f"{prefix}.{list_field} must be a non-empty list of strings")

        env_vars = entry.get("env_vars")
        if not isinstance(env_vars, list) or not all(isinstance(v, str) for v in env_vars):
            errors.append(f"{prefix}.env_vars must be a list of strings")
        else:
            unknown = sorted(set(env_vars) - allowed_env_set)
            if unknown:
                errors.append(f"{prefix}.env_vars contains unknown vars: {', '.join(unknown)}")

    if foundation_model_ids is not None:
        missing_models = sorted(foundation_model_ids - seen_model_ids)
        if missing_models:
            errors.append(
                f"adapter registry missing foundation_model_id(s): {', '.join(missing_models)}"
            )
        extra_models = sorted(seen_model_ids - foundation_model_ids)
        if extra_models:
            errors.append(
                f"adapter registry references unknown foundation_model_id(s): {', '.join(extra_models)}"
            )
    return errors


def load_adapter_registry(
    registry_path: Path = DEFAULT_ADAPTER_REGISTRY_PATH,
    *,
    catalog_path: Path | None = DEFAULT_FOUNDATION_CATALOG_PATH,
) -> dict[str, Any]:
    """Load and strictly validate config/virtual-cell-adapters.json."""
    blob = registry_path.read_bytes()
    doc = vc.decode_json(blob, label=registry_path.name)
    model_ids: set[str] | None = None
    if catalog_path is not None and catalog_path.is_file():
        cat = fmodels.load_catalog(catalog_path, blueprints_path=None)
        model_ids = {m["id"] for m in cat["models"]}
    errors = validate_adapter_registry(doc, foundation_model_ids=model_ids)
    if errors:
        raise ValueError("; ".join(errors))
    return doc


def desk_adapters_payload(
    *,
    registry_path: Path = DEFAULT_ADAPTER_REGISTRY_PATH,
    catalog_path: Path | None = DEFAULT_FOUNDATION_CATALOG_PATH,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build the read-only JSON payload served by GET /api/virtual-cell-adapters."""
    doc = load_adapter_registry(registry_path, catalog_path=catalog_path)
    readiness = env_readiness_report(environ)
    by_model_id = {entry["foundation_model_id"]: entry for entry in doc["adapters"]}
    return {
        "schema_version": doc["schema_version"],
        "updated_on": doc["updated_on"],
        "disclaimer": doc["disclaimer"],
        "epistemic_boundary": doc["epistemic_boundary"],
        "evidence_tier_ceiling": doc["evidence_tier_ceiling"],
        "confirmatory_claim_allowed": doc["confirmatory_claim_allowed"],
        "clinical_or_cosmetic_intervention_authorized": doc[
            "clinical_or_cosmetic_intervention_authorized"
        ],
        "scientific_review": doc["scientific_review"],
        "read_only": True,
        "remote_execution_via_desk_allowed": False,
        "remote_execution_via_mcp_allowed": False,
        "configured_not_verified": True,
        "foundation_models_catalog": doc["foundation_models_catalog"],
        "adapter_count": len(doc["adapters"]),
        "adapters": doc["adapters"],
        "by_model_id": by_model_id,
        "env_readiness": readiness["env_vars"],
        "adapter_readiness": readiness["adapters"],
    }


# ---------- CLI entrypoints (regen vc / regen omtx) ----------


def build_vc_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regen vc",
        description=(
            "List, check env readiness, validate, or submit bounded opt-in virtual-cell "
            "and hosted bio provider requests (in_silico_or_synthetic_only; reads os.environ only)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List available virtual-cell & hosted adapters.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_status = sub.add_parser(
        "status",
        help="Report presence-only process env readiness across all adapters (never reads .env).",
    )
    p_status.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_val = sub.add_parser("validate", help="Validate one request JSON file offline.")
    p_val.add_argument(
        "--adapter",
        required=True,
        choices=list(ALL_VALIDATABLE_ADAPTERS),
        help="Target adapter ID.",
    )
    p_val.add_argument("request", type=Path)

    p_pred = sub.add_parser(
        "predict",
        help="Submit one explicit opt-in request to a configured endpoint.",
    )
    p_pred.add_argument(
        "--adapter",
        required=True,
        choices=list(ALL_VALIDATABLE_ADAPTERS),
        help="Target adapter ID.",
    )
    p_pred.add_argument("request", type=Path)
    p_pred.add_argument("--provider", default=None, help="Endpoint provider route.")
    p_pred.add_argument("--out", required=True, type=Path)
    p_pred.add_argument("--timeout", type=float, default=600)
    p_pred.add_argument("--max-polls", type=int, default=DEFAULT_OMTX_MAX_POLLS)
    return parser


def build_omtx_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regen omtx",
        description=(
            "OMTX hosted bio API convenience alias (HTTPS-only; reads OMTX_ENDPOINT_URL "
            "and OMTX_API_KEY from process os.environ only; never reads .env)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Report presence-only OMTX env readiness.")
    p_status.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_val = sub.add_parser("validate", help="Validate an omtx-screen-request/1 JSON file offline.")
    p_val.add_argument("request", type=Path)

    p_pred = sub.add_parser(
        "predict",
        help="Submit one explicit opt-in OMTX /v2/hub/<model>/start request (HTTPS-only).",
    )
    p_pred.add_argument("request", type=Path)
    p_pred.add_argument("--out", required=True, type=Path)
    p_pred.add_argument("--timeout", type=float, default=600)
    p_pred.add_argument("--max-polls", type=int, default=DEFAULT_OMTX_MAX_POLLS)
    return parser


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))


def main_vc(argv: list[str] | None = None) -> int:
    args = build_vc_parser().parse_args(argv)
    try:
        if args.command == "list":
            rows = list_adapters()
            if args.json:
                _print_json({
                    "schema_version": ADAPTER_REGISTRY_SCHEMA_VERSION,
                    "count": len(rows),
                    **vc.epistemic_stamp(),
                    "adapters": rows,
                })
                return 0
            print(f"# regen virtual-cell & provider adapters ({len(rows)} adapters)")
            print(
                f"# boundary: {vc.EVIDENCE_TIER} | confirmatory_claim_allowed=false | "
                f"scientific_review={vc.SCIENTIFIC_REVIEW}"
            )
            for row in rows:
                providers = ",".join(row["providers"])
                print(
                    f"- {row['adapter_id']:14} schema={row['schema_version']:28} "
                    f"model={row['model_id']:20} providers=[{providers}]"
                )
            return 0

        if args.command == "status":
            report = env_readiness_report()
            if args.json:
                _print_json(report)
                return 0
            print(
                f"# regen virtual-cell & provider env readiness "
                f"(configured_not_verified=true; never reads .env)"
            )
            print(
                f"# boundary: {vc.EVIDENCE_TIER} | remote_execution_via_mcp_or_desk_allowed=false"
            )
            for aid, info in report["adapters"].items():
                vars_desc = ", ".join(
                    f"{k}={'set' if v else 'unset'}" for k, v in info["env_vars"].items()
                )
                print(
                    f"- {aid:15} model={info['model_id']:20} "
                    f"ready={str(info['ready_for_opt_in_cli']).lower():5} "
                    f"configured_not_verified=true | {vars_desc}"
                )
            return 0

        if args.command == "validate":
            summary = validate_file(args.adapter, args.request)
            _print_json(summary)
            return 0

        # predict
        request = (
            regen_cellgemma._read_request_file(args.request)
            if args.adapter == "cellgemma"
            else vc.read_request_file(args.request)
        )
        summary = predict(
            args.adapter,
            request,
            args.out,
            provider=args.provider,
            timeout=args.timeout,
            max_polls=args.max_polls,
        )
        _print_json(summary)
        return 0
    except (ValueError, vc.VirtualCellError, regen_cellgemma.CellGemmaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if args.command == "predict" and isinstance(exc, (vc.VirtualCellError, regen_cellgemma.CellGemmaError)):
            status_artifact = args.out / "status.json"
            if status_artifact.is_file():
                print(f"status artifact: {status_artifact}", file=sys.stderr)
        return 1


def main_omtx(argv: list[str] | None = None) -> int:
    args = build_omtx_parser().parse_args(argv)
    try:
        if args.command == "status":
            report = env_readiness_report(adapter_filter="omtx")
            if args.json:
                _print_json(report)
                return 0
            info = report["adapters"]["omtx"]
            vars_desc = ", ".join(
                f"{k}={'set' if v else 'unset'}" for k, v in info["env_vars"].items()
            )
            print("# regen omtx status (HTTPS-only; configured_not_verified=true; never reads .env)")
            print(
                f"- omtx            model={info['model_id']:20} "
                f"ready={str(info['ready_for_opt_in_cli']).lower():5} "
                f"configured_not_verified=true | {vars_desc}"
            )
            return 0
        if args.command == "validate":
            summary = validate_file("omtx", args.request)
            _print_json(summary)
            return 0
        request = vc.read_request_file(args.request)
        summary = predict(
            "omtx",
            request,
            args.out,
            provider="omtx",
            timeout=args.timeout,
            max_polls=args.max_polls,
        )
        _print_json(summary)
        return 0
    except (ValueError, vc.VirtualCellError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if args.command == "predict" and isinstance(exc, vc.VirtualCellError):
            status_artifact = args.out / "status.json"
            if status_artifact.is_file():
                print(f"status artifact: {status_artifact}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main_vc())
