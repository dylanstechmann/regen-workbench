#!/usr/bin/env python3
"""Pure-stdlib virtual-cell & structural foundation-model catalog, validator, and router.

AI-assisted personal hobby and learning registry for ``regen-workbench``.
Reads ``config/foundation-models.json``, verifies schema and epistemic
invariants against ``config/research-blueprints.json``, reports provider
environment-variable presence ONLY from already-injected ``os.environ`` (never
opens ``.env`` and never exposes credential values), and provides deterministic
offline task routing.

All cataloged virtual-cell, spatial, and structural model capabilities are
capped at ``evidence_tier_ceiling = "in_silico_or_synthetic_only"`` with
``confirmatory_claim_allowed = false``,
``clinical_or_cosmetic_intervention_authorized = false``, and
``scientific_review = "not_established_by_this_tool"``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG_PATH = ROOT / "config" / "foundation-models.json"
DEFAULT_BLUEPRINTS_PATH = ROOT / "config" / "research-blueprints.json"

SCHEMA_VERSION = "regen-foundation-models/1"
EVIDENCE_TIER_CEILING = "in_silico_or_synthetic_only"
SCIENTIFIC_REVIEW_STATUS = "not_established_by_this_tool"

ALLOWED_CATEGORIES = frozenset({
    "virtual_cell_foundation_model",
    "structural_or_hosted_provider",
})
ALLOWED_INTEGRATION_STATUSES = frozenset({
    "request_schema_ready_opt_in_endpoint",
    "cataloged_link_and_route_only",
    "live_cli_adapter",
    "provider_key_registered_endpoint_planned",
})
MODEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

REQUIRED_TOP_KEYS = frozenset({
    "schema_version",
    "updated_on",
    "disclaimer",
    "epistemic_boundary",
    "evidence_tier_ceiling",
    "confirmatory_claim_allowed",
    "clinical_or_cosmetic_intervention_authorized",
    "scientific_review",
    "hardware_baseline",
    "models",
})
REQUIRED_MODEL_KEYS = frozenset({
    "id",
    "name",
    "organization",
    "upstream_id",
    "category",
    "modality",
    "architecture",
    "license",
    "license_review_required",
    "integration_status",
    "local_16gb_vram_fit",
    "provider_routes",
    "env_vars",
    "cli_entrypoint",
    "urls",
    "research_desk_areas",
    "target_portfolio_repos",
    "domain_notes",
    "required_negative_controls",
    "evidence_tier_ceiling",
    "confirmatory_claim_allowed",
    "clinical_or_cosmetic_intervention_authorized",
    "scientific_review",
})

# Provider environment variables inspected ONLY via os.environ presence.
# Never read .env; never return secret strings, lengths, prefixes, or hashes.
PROVIDER_ENV_SPECS: tuple[tuple[str, str, str], ...] = (
    ("nvidia_nim", "NVIDIA_API_KEY", "NVIDIA BioNeMo NIM (OpenFold3, Boltz-2, CellGemma NIM watch)"),
    ("omtx", "OMTX_API_KEY", "OMTX hosted bio API watch (LULA / planned endpoints)"),
    ("japanfold", "JAPANFOLD_API_KEY", "JapanFold OpenFold3 hosted polymer folding"),
    ("cellgemma_endpoint", "CELLGEMMA_ENDPOINT_URL", "Explicit opt-in CellGemma endpoint URL (local SGLang or HTTPS)"),
    ("talkfold_boltz2_cache", "TALKFOLD_BOLTZ2_CACHE", "Local Boltz-2 cache directory for TalkFold (boltz2_conf.ckpt + mols/)"),
)
ALLOWED_ENV_VARS = frozenset({
    "CELLGEMMA_ENDPOINT_URL",
    "ARC_STATE_ENDPOINT_URL",
    "ARC_STACK_ENDPOINT_URL",
    "TAHOE_X1_ENDPOINT_URL",
    "LUNA_ENDPOINT_URL",
    "C2S_SCALE_ENDPOINT_URL",
    "OMTX_ENDPOINT_URL",
    "OMTX_API_KEY",
    "BIONEMO_NIM_ENDPOINT_URL",
    "NVIDIA_API_KEY",
    "JAPANFOLD_API_KEY",
    "TALKFOLD_BOLTZ2_CACHE",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
})
REPO_ALIASES: dict[str, str] = {
    "reversible-iris-color-change": "iris-color-without-contacts",
}


class CatalogError(ValueError):
    """Raised when config/foundation-models.json fails strict validation."""

    def __init__(self, message: str, *, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors: list[str] = list(errors) if errors is not None else [message]


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise CatalogError(f"duplicate JSON object key: {key!r}")
        out[key] = value
    return out


def _reject_nonfinite(token: str) -> Any:
    raise CatalogError(f"non-finite JSON constant not allowed: {token}")


def _load_strict_json(path: Path) -> tuple[Any, bytes]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CatalogError(f"{path}: invalid UTF-8: {exc}") from exc
    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonfinite,
        )
    except json.JSONDecodeError as exc:
        raise CatalogError(f"{path}: invalid JSON: {exc}") from exc
    return parsed, raw


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_no_workspace_paths(obj: Any, prefix: str, errors: list[str]) -> None:
    forbidden = "/" + "workspace" + "/"
    bare = "/" + "workspace"
    if isinstance(obj, str):
        if forbidden in obj or obj.strip() == bare:
            errors.append(f"{prefix} must not contain host workspace path")
    elif isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(key, str) and (forbidden in key or key.strip() == bare):
                errors.append(f"{prefix} key {key!r} must not contain host workspace path")
            _check_no_workspace_paths(value, f"{prefix}.{key}", errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_no_workspace_paths(item, f"{prefix}[{idx}]", errors)


def load_blueprint_area_ids(blueprints_path: Path = DEFAULT_BLUEPRINTS_PATH) -> set[str]:
    """Read valid Research Desk blueprint area IDs from config/research-blueprints.json."""
    doc, _ = _load_strict_json(blueprints_path)
    if not isinstance(doc, dict):
        raise CatalogError("research-blueprints.json root must be a JSON object")
    ids: set[str] = set()
    for bp in doc.get("blueprints", []):
        if isinstance(bp, dict) and _is_non_empty_str(bp.get("id")):
            ids.add(bp["id"])
    for area in doc.get("focus_order", []):
        if _is_non_empty_str(area):
            ids.add(area)
    return ids


def validate_catalog(
    doc: Any,
    *,
    valid_areas: set[str] | None = None,
) -> list[str]:
    """Strictly validate a regen-foundation-models/1 catalog document."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["catalog root must be a JSON object"]

    _check_no_workspace_paths(doc, "catalog", errors)
    missing = sorted(REQUIRED_TOP_KEYS - set(doc.keys()))
    if missing:
        errors.append(f"catalog missing required keys: {', '.join(missing)}")
    extra = sorted(set(doc.keys()) - REQUIRED_TOP_KEYS)
    if extra:
        errors.append(f"catalog contains unexpected keys: {', '.join(extra)}")

    if doc.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"catalog.schema_version must be {SCHEMA_VERSION!r}")
    updated_on = doc.get("updated_on")
    if not isinstance(updated_on, str) or not ISO_DATE_RE.fullmatch(updated_on):
        errors.append("catalog.updated_on must be YYYY-MM-DD")
    for field in ("disclaimer", "epistemic_boundary"):
        if not _is_non_empty_str(doc.get(field)):
            errors.append(f"catalog.{field} must be a non-empty string")
    if doc.get("evidence_tier_ceiling") != EVIDENCE_TIER_CEILING:
        errors.append(f"catalog.evidence_tier_ceiling must be {EVIDENCE_TIER_CEILING!r}")
    if doc.get("confirmatory_claim_allowed") is not False:
        errors.append("catalog.confirmatory_claim_allowed must be boolean false")
    if doc.get("clinical_or_cosmetic_intervention_authorized") is not False:
        errors.append("catalog.clinical_or_cosmetic_intervention_authorized must be boolean false")
    if doc.get("scientific_review") != SCIENTIFIC_REVIEW_STATUS:
        errors.append(f"catalog.scientific_review must be {SCIENTIFIC_REVIEW_STATUS!r}")

    hw = doc.get("hardware_baseline")
    if not isinstance(hw, dict):
        errors.append("catalog.hardware_baseline must be an object")
    else:
        for int_key in ("assumed_ram_gb", "assumed_vram_gb"):
            val = hw.get(int_key)
            if type(val) is not int or val <= 0:
                errors.append(f"catalog.hardware_baseline.{int_key} must be a positive integer")
        if not _is_non_empty_str(hw.get("notes")):
            errors.append("catalog.hardware_baseline.notes must be a non-empty string")

    models = doc.get("models")
    if not isinstance(models, list) or not models:
        errors.append("catalog.models must be a non-empty list")
        return errors

    seen_ids: set[str] = set()
    for idx, entry in enumerate(models):
        prefix = f"catalog.models[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        m_missing = sorted(REQUIRED_MODEL_KEYS - set(entry.keys()))
        if m_missing:
            errors.append(f"{prefix} missing required keys: {', '.join(m_missing)}")
        m_extra = sorted(set(entry.keys()) - REQUIRED_MODEL_KEYS)
        if m_extra:
            errors.append(f"{prefix} contains unexpected keys: {', '.join(m_extra)}")

        mid = entry.get("id")
        if not isinstance(mid, str) or not MODEL_ID_RE.fullmatch(mid):
            errors.append(f"{prefix}.id must match {MODEL_ID_RE.pattern}")
        elif mid in seen_ids:
            errors.append(f"duplicate model id: {mid!r}")
        else:
            seen_ids.add(mid)

        for str_field in (
            "name",
            "organization",
            "upstream_id",
            "modality",
            "architecture",
            "license",
            "local_16gb_vram_fit",
            "domain_notes",
        ):
            if not _is_non_empty_str(entry.get(str_field)):
                errors.append(f"{prefix}.{str_field} must be a non-empty string")

        if entry.get("category") not in ALLOWED_CATEGORIES:
            errors.append(f"{prefix}.category must be one of {sorted(ALLOWED_CATEGORIES)}")
        if entry.get("integration_status") not in ALLOWED_INTEGRATION_STATUSES:
            errors.append(
                f"{prefix}.integration_status must be one of {sorted(ALLOWED_INTEGRATION_STATUSES)}"
            )
        if entry.get("license_review_required") is not True:
            errors.append(f"{prefix}.license_review_required must be boolean true")
        if entry.get("evidence_tier_ceiling") != EVIDENCE_TIER_CEILING:
            errors.append(f"{prefix}.evidence_tier_ceiling must be {EVIDENCE_TIER_CEILING!r}")
        if entry.get("confirmatory_claim_allowed") is not False:
            errors.append(f"{prefix}.confirmatory_claim_allowed must be boolean false")
        if entry.get("clinical_or_cosmetic_intervention_authorized") is not False:
            errors.append(
                f"{prefix}.clinical_or_cosmetic_intervention_authorized must be boolean false"
            )
        if entry.get("scientific_review") != SCIENTIFIC_REVIEW_STATUS:
            errors.append(f"{prefix}.scientific_review must be {SCIENTIFIC_REVIEW_STATUS!r}")

        cli = entry.get("cli_entrypoint")
        if cli is not None and not _is_non_empty_str(cli):
            errors.append(f"{prefix}.cli_entrypoint must be null or a non-empty string")

        for list_field in (
            "provider_routes",
            "research_desk_areas",
            "target_portfolio_repos",
            "required_negative_controls",
            "urls",
        ):
            items = entry.get(list_field)
            if (
                not isinstance(items, list)
                or not items
                or not all(_is_non_empty_str(v) for v in items)
            ):
                errors.append(f"{prefix}.{list_field} must be a non-empty list of strings")
            elif len(set(items)) != len(items):
                errors.append(f"{prefix}.{list_field} must not contain duplicates")

        urls = entry.get("urls")
        if isinstance(urls, list):
            for u_idx, url in enumerate(urls):
                if isinstance(url, str):
                    parsed = urlsplit(url)
                    if parsed.scheme != "https" or not parsed.netloc:
                        errors.append(f"{prefix}.urls[{u_idx}] must be an https:// URL")

        env_vars = entry.get("env_vars")
        if not isinstance(env_vars, list) or not all(isinstance(v, str) for v in env_vars):
            errors.append(f"{prefix}.env_vars must be a list of env-var names")
        else:
            if len(set(env_vars)) != len(env_vars):
                errors.append(f"{prefix}.env_vars must not contain duplicates")
            unknown_vars = sorted(set(env_vars) - ALLOWED_ENV_VARS)
            if unknown_vars:
                errors.append(
                    f"{prefix}.env_vars contains unrecognized env var(s): {', '.join(unknown_vars)}"
                )

        areas = entry.get("research_desk_areas")
        if valid_areas is not None and isinstance(areas, list):
            unknown_areas = sorted(set(areas) - valid_areas)
            if unknown_areas:
                errors.append(
                    f"{prefix}.research_desk_areas contains unknown blueprint area(s): "
                    f"{', '.join(unknown_areas)}"
                )

    return errors


def load_catalog(
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    *,
    blueprints_path: Path | None = DEFAULT_BLUEPRINTS_PATH,
) -> dict[str, Any]:
    """Load and strictly validate config/foundation-models.json."""
    doc, _ = _load_strict_json(catalog_path)
    valid_areas = (
        load_blueprint_area_ids(blueprints_path)
        if blueprints_path is not None and blueprints_path.is_file()
        else None
    )
    errors = validate_catalog(doc, valid_areas=valid_areas)
    if errors:
        raise CatalogError("; ".join(errors), errors=errors)
    return doc


def provider_env_readiness(
    environ: Mapping[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """Report boolean presence of provider env vars from process os.environ only.

    NEVER reads ``.env`` or any credential file, and NEVER echoes, hashes, or
    returns any secret value.
    """
    env = os.environ if environ is None else environ
    readiness: dict[str, dict[str, Any]] = {}
    for provider_id, env_var, label in PROVIDER_ENV_SPECS:
        raw_val = env.get(env_var, "")
        configured = isinstance(raw_val, str) and bool(raw_val.strip())
        readiness[provider_id] = {
            "env_var": env_var,
            "label": label,
            "configured": configured,
            "configured_not_verified": True,
        }
    return readiness


def filter_models(
    area: str | None = None,
    repo: str | None = None,
    category: str | None = None,
    status: str | None = None,
    *,
    catalog: dict[str, Any] | None = None,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
) -> list[dict[str, Any]]:
    """Filter validated catalog entries by Research Desk area, repo, category, or status."""
    doc = load_catalog(catalog_path) if catalog is None else catalog
    models = doc["models"]
    result: list[dict[str, Any]] = []
    area_q = area.strip().lower() if isinstance(area, str) and area.strip() else None
    repo_q = repo.strip().lower() if isinstance(repo, str) and repo.strip() else None
    if repo_q:
        repo_q = REPO_ALIASES.get(repo_q, repo_q)
    cat_q = category.strip().lower() if isinstance(category, str) and category.strip() else None
    stat_q = status.strip().lower() if isinstance(status, str) and status.strip() else None

    for entry in models:
        if area_q and area_q not in {a.lower() for a in entry["research_desk_areas"]}:
            continue
        if repo_q and repo_q not in {r.lower() for r in entry["target_portfolio_repos"]}:
            continue
        if cat_q and entry["category"].lower() != cat_q:
            continue
        if stat_q and entry["integration_status"].lower() != stat_q:
            continue
        result.append(entry)
    return result


def recommend_route(
    task: str,
    tissue: str | None = None,
    repo: str | None = None,
    *,
    catalog: dict[str, Any] | None = None,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Deterministically route a biological modeling task across cataloged models."""
    if not _is_non_empty_str(task):
        raise ValueError("task must be a non-empty string")
    doc = load_catalog(catalog_path) if catalog is None else catalog
    readiness = provider_env_readiness(environ)

    query_text = " ".join(
        part for part in (task, tissue or "", repo or "") if isinstance(part, str) and part.strip()
    ).lower()

    tokens = set(re.findall(r"[a-z0-9_+-]+", query_text))
    is_spatial = bool(
        tokens & {"spatial", "merfish", "visium", "3d", "2d", "bioprint", "bioprinting", "niche", "architecture", "histology", "construct"}
    )
    is_structure = bool(
        tokens & {"fold", "folding", "structure", "complex", "dock", "docking", "affinity", "pdb", "cif", "mmcif", "cofold", "co-fold", "protein", "ligand", "boltz", "openfold", "lula"}
    )
    is_steering = bool(
        tokens & {"talkfold", "steer", "steering", "conformation", "conformational", "distogram", "allosteric", "gpcr", "active-state", "inactive-state", "pocket-opening", "switch", "switching"}
    )
    is_perturbation = bool(
        tokens & {"perturbation", "senolytic", "senescence", "crispr", "drug", "compound", "deg", "reprogramming", "oskm", "cytokine", "screen", "screening", "virtual-cell", "cellgemma", "tahoe"}
    )
    is_embedding = bool(
        tokens & {"embedding", "manifold", "atlas", "batch", "reference", "identity", "clustering"}
    )
    is_in_context = bool(
        tokens & {"in-context", "zero-shot", "few-shot", "tabular", "matrix", "stack"}
    )
    is_text_llm = bool(
        tokens & {"sentence", "cell2sentence", "c2s", "prompt", "caption", "language", "llm"}
    )
    is_polymer_only = bool(tokens & {"dna", "rna", "nucleic", "cas9", "editor", "polymer"}) and not bool(
        tokens & {"ligand", "smiles", "small-molecule", "small_molecule", "affinity"}
    )

    area_hints: set[str] = set()
    if tokens & {"gingiva", "gingival", "periodontitis", "pdl", "tooth", "teeth", "enamel", "dental", "gum", "gums"}:
        area_hints.add("dental")
    if tokens & {"hair", "follicle", "anagen", "iris", "eye", "ocular", "cosmetic", "skin", "pigment"}:
        area_hints.add("appearance")
    if tokens & {"senescence", "senolytic", "sasp", "cdkn1a", "cdkn2a"}:
        area_hints.add("senescence")
    if tokens & {"reprogramming", "epigenetic", "oskm", "chromatin", "atac"}:
        area_hints.add("reprogramming")
    if tokens & {"bioprint", "bioprinting", "vascular", "scaffold", "tissue"}:
        area_hints.add("tissues")
    if tokens & {"organoid", "spheroid", "islet"}:
        area_hints.add("organoids")
    if tokens & {"organ", "kidney", "liver", "heart"}:
        area_hints.add("organs")
    if tokens & {"lnp", "nanomedicine", "delivery", "cargo", "nanoparticle"}:
        area_hints.add("nanomedicine")

    repo_norm = repo.strip().lower() if isinstance(repo, str) and repo.strip() else None
    if repo_norm:
        repo_norm = REPO_ALIASES.get(repo_norm, repo_norm)

    scored: list[tuple[int, str, dict[str, Any], list[str]]] = []
    for entry in doc["models"]:
        mid = entry["id"]
        score = 0
        reasons: list[str] = []

        if repo_norm and repo_norm in {r.lower() for r in entry["target_portfolio_repos"]}:
            score += 3
            reasons.append(f"mapped to portfolio repo {repo_norm}")
        overlap_areas = sorted(area_hints & set(entry["research_desk_areas"]))
        if overlap_areas:
            score += 2 * len(overlap_areas)
            reasons.append(f"covers Desk area(s): {', '.join(overlap_areas)}")

        if is_spatial and mid == "luna-epfl":
            score += 12
            reasons.append("diffusion + attention spatial tissue reconstruction from dissociated scRNA-seq")
        if is_perturbation:
            if mid == "cellgemma-e4b":
                score += 12
                reasons.append("opt-in CellGemma perturbation request schema & CLI adapter ready (regen cellgemma)")
            elif mid == "tahoe-x1":
                score += 9
                reasons.append("pretrained on Tahoe-100M drug-perturbed single-cell profiles")
            elif mid == "arc-state-st":
                score += 8
                reasons.append("cell-set CRISPR & chemical perturbation transition predictor")
            elif mid == "c2s-scale":
                score += 6
                reasons.append("transcriptomic cell-sentence LLM for perturbation hypothesis drafting")
        if is_embedding and mid == "arc-state-se":
            score += 11
            reasons.append("batch-corrected unperturbed single-cell embedding manifold (SE-600M)")
        if is_in_context and mid == "arc-stack":
            score += 11
            reasons.append("tabular-attention zero-shot in-context learning over cell-by-gene chunks")
        if is_text_llm and mid == "c2s-scale":
            score += 11
            reasons.append("rank-ordered cell-sentence transcriptomic LLM")
        if is_steering and mid == "talkfold":
            score += 13
            reasons.append("training-free natural-language distogram steering over frozen co-folding backbones (regen talkfold)")
        if is_structure:
            if mid == "nvidia-boltz2" and not is_polymer_only:
                score += 11
                reasons.append("live opt-in CLI adapter (regen boltz2) for protein-ligand co-folding & affinity surrogate")
            elif mid == "nvidia-openfold3":
                score += 10
                reasons.append("live opt-in CLI adapter (regen fold-nvidia) for protein/nucleic/ligand complexes")
            elif mid == "japanfold-openfold3" and is_polymer_only:
                score += 10
                reasons.append("live opt-in CLI adapter (regen fold-japanfold) for protein/RNA/DNA complexes")
            elif mid == "talkfold":
                score += 8
                reasons.append("natural-language conformational steering wrapper for frozen co-folding backbones")
            elif mid == "omtx-hosted-bio":
                score += 7
                reasons.append("hosted OMTX ligand-screening / bio API watch")

        if score == 0:
            # Generic fallback prioritizing the opt-in schema-ready virtual-cell entry
            if mid == "cellgemma-e4b":
                score = 2
                reasons.append("default schema-ready virtual-cell entry for general exploratory triage")
            elif entry["category"] == "virtual_cell_foundation_model":
                score = 1
                reasons.append("cataloged virtual-cell option for exploratory comparison")

        if score > 0:
            scored.append((score, mid, entry, reasons))

    scored.sort(key=lambda item: (-item[0], item[1]))
    top = scored[:5]

    preflight_notes: list[str] = [
        "All cataloged predictions are capped at in_silico_or_synthetic_only; confirmatory_claim_allowed=false.",
        "Review upstream model and weight licenses before downloading checkpoints or calling hosted endpoints.",
        "16 GB local VRAM baseline: prefer quantized/compact local inference or explicit opt-in hosted CLI adapters; never run remote inference via MCP or browser POST.",
    ]
    if is_structure or is_steering:
        preflight_notes.insert(
            0,
            "Fetch experimental PDB (regen pdb) or AlphaFold DB (regen afdb) structures before running any de novo co-folding job.",
        )
    if is_steering:
        preflight_notes.append(
            "TalkFold (LicenseRef-MITNC-1.0) requires external installation with non-Anthropic backends only; compare every steered pose against the unsteered baseline via regen compare-structures."
        )

    recommendations = [
        {
            "id": entry["id"],
            "name": entry["name"],
            "category": entry["category"],
            "integration_status": entry["integration_status"],
            "cli_entrypoint": entry["cli_entrypoint"],
            "local_16gb_vram_fit": entry["local_16gb_vram_fit"],
            "provider_routes": list(entry["provider_routes"]),
            "license": entry["license"],
            "license_review_required": entry["license_review_required"],
            "required_negative_controls": list(entry["required_negative_controls"]),
            "score": score,
            "rationale": reasons,
            "evidence_tier_ceiling": entry["evidence_tier_ceiling"],
        }
        for score, _mid, entry, reasons in top
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "query": {
            "task": task.strip(),
            "tissue": tissue.strip() if isinstance(tissue, str) and tissue.strip() else None,
            "repo": repo_norm,
            "inferred_areas": sorted(area_hints),
        },
        "recommendations": recommendations,
        "preflight_notes": preflight_notes,
        "provider_readiness": readiness,
        "evidence_tier_ceiling": EVIDENCE_TIER_CEILING,
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": SCIENTIFIC_REVIEW_STATUS,
    }


def desk_payload(
    area: str | None = None,
    repo: str | None = None,
    category: str | None = None,
    status: str | None = None,
    *,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    blueprints_path: Path | None = DEFAULT_BLUEPRINTS_PATH,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build the read-only JSON payload served by GET /api/foundation-models."""
    doc = load_catalog(catalog_path, blueprints_path=blueprints_path)
    filtered = filter_models(
        area=area,
        repo=repo,
        category=category,
        status=status,
        catalog=doc,
    )
    all_areas = sorted({a for m in doc["models"] for a in m["research_desk_areas"]})
    all_repos = sorted({r for m in doc["models"] for r in m["target_portfolio_repos"]})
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
        "hardware_baseline": doc["hardware_baseline"],
        "read_only": True,
        "remote_execution_via_desk_allowed": False,
        "filters": {
            "area": area.strip() if isinstance(area, str) and area.strip() else None,
            "repo": repo.strip() if isinstance(repo, str) and repo.strip() else None,
            "category": category.strip() if isinstance(category, str) and category.strip() else None,
            "status": status.strip() if isinstance(status, str) and status.strip() else None,
        },
        "available_areas": all_areas,
        "available_repos": all_repos,
        "provider_readiness": provider_env_readiness(environ),
        "total_count": len(doc["models"]),
        "filtered_count": len(filtered),
        "models": filtered,
    }


def _cmd_catalog(args: argparse.Namespace) -> int:
    try:
        catalog_path = Path(args.catalog)
        doc = load_catalog(catalog_path)
        models = filter_models(
            area=args.area,
            repo=args.repo,
            category=args.category,
            status=args.status,
            catalog=doc,
        )
    except (OSError, CatalogError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = {
            "schema_version": doc["schema_version"],
            "updated_on": doc["updated_on"],
            "evidence_tier_ceiling": doc["evidence_tier_ceiling"],
            "confirmatory_claim_allowed": doc["confirmatory_claim_allowed"],
            "clinical_or_cosmetic_intervention_authorized": doc[
                "clinical_or_cosmetic_intervention_authorized"
            ],
            "scientific_review": doc["scientific_review"],
            "count": len(models),
            "models": models,
        }
        print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))
        return 0

    print(f"# regen foundation-model catalog ({doc['schema_version']}, {len(models)}/{len(doc['models'])} models)")
    print(f"# boundary: {doc['evidence_tier_ceiling']} | confirmatory_claim_allowed=false | scientific_review={doc['scientific_review']}")
    for m in models:
        cli = m["cli_entrypoint"] or "link/route only"
        print(
            f"- {m['id']:22} [{m['category']}] {m['integration_status']} | "
            f"cli={cli} | vram={m['local_16gb_vram_fit']} | license={m['license']}"
        )
    return 0


def _cmd_route(args: argparse.Namespace) -> int:
    try:
        result = recommend_route(
            args.task,
            tissue=args.tissue,
            repo=args.repo,
            catalog_path=Path(args.catalog),
        )
    except (OSError, CatalogError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False))
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    catalog_path = Path(args.catalog)
    blueprints_path = Path(args.blueprints)
    try:
        raw = catalog_path.read_bytes()
        doc = load_catalog(catalog_path, blueprints_path=blueprints_path)
    except (OSError, CatalogError) as exc:
        print(f"INVALID: {catalog_path}: {exc}", file=sys.stderr)
        return 2

    if b"\r" in raw:
        print(f"INVALID: {catalog_path}: CRLF line endings found", file=sys.stderr)
        return 2

    vc_count = sum(1 for m in doc["models"] if m["category"] == "virtual_cell_foundation_model")
    prov_count = sum(1 for m in doc["models"] if m["category"] == "structural_or_hosted_provider")
    readiness = provider_env_readiness()
    configured = [pid for pid, info in readiness.items() if info["configured"]]
    digest = hashlib.sha256(raw).hexdigest()
    print(
        f"OK: {catalog_path.name} (schema={doc['schema_version']}, "
        f"models={len(doc['models'])} [{vc_count} virtual_cell + {prov_count} provider], "
        f"bytes={len(raw)}, sha256={digest[:12]}, "
        f"configured_env_vars_not_verified={len(configured)})"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="regen models",
        description=(
            "Inspect, filter, route, and validate the virtual-cell and structural "
            "foundation-model catalog (read-only; in_silico_or_synthetic_only)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_cat = sub.add_parser("catalog", help="List or filter cataloged models.")
    p_cat.add_argument("--area", default=None, help="Filter by Research Desk blueprint area ID.")
    p_cat.add_argument("--repo", default=None, help="Filter by target portfolio repository.")
    p_cat.add_argument("--category", default=None, help="Filter by model category.")
    p_cat.add_argument("--status", default=None, help="Filter by integration_status.")
    p_cat.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_cat.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_cat.set_defaults(func=_cmd_catalog)

    p_route = sub.add_parser("route", help="Recommend cataloged models for a task.")
    p_route.add_argument("--task", required=True, help="Task description (e.g. perturbation, spatial, folding).")
    p_route.add_argument("--tissue", default=None, help="Optional tissue or cell-type context.")
    p_route.add_argument("--repo", default=None, help="Optional target portfolio repository.")
    p_route.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_route.set_defaults(func=_cmd_route)

    p_chk = sub.add_parser("check", help="Validate config/foundation-models.json offline.")
    p_chk.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
    p_chk.add_argument("--blueprints", default=str(DEFAULT_BLUEPRINTS_PATH))
    p_chk.set_defaults(func=_cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
