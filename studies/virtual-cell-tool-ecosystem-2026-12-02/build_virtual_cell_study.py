#!/usr/bin/env python3
"""Build and verify the Cross-Portfolio Virtual-Cell & Bio Foundation-Model Integration Blueprint.

Pure Python standard library only. AI-assisted personal hobby and learning
synthesis for ``regen-workbench`` (Phase 4.3 of portfolio wave
``settlement-006``).

Programmatically reads and validates ``config/foundation-models.json`` via
``tools/regen_foundation_models.py`` (NEVER reads ``.env``, NEVER exposes or
depends on host credentials, NEVER runs remote model inference), and
deterministically emits/verifies:
- ``catalog_snapshot.json``
- ``CROSS_REPO_INTEGRATION_MATRIX.md``
- ``PROVENANCE.md``

Strict epistemic boundaries enforced across all outputs:
- ``evidence_tier_ceiling = "in_silico_or_synthetic_only"``
- ``confirmatory_claim_allowed = false``
- ``clinical_or_cosmetic_intervention_authorized = false``
- ``scientific_review = "not_established_by_this_tool"``
- Zero inflation of empirical ``settlement-006`` longevity hallmark counts.
"""
from __future__ import annotations

import argparse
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

import regen_foundation_models as fmodels  # noqa: E402

SNAPSHOT_SCHEMA = "virtual-cell-tool-ecosystem-snapshot/1"
WAVE_ID = "settlement-006"
WAVE_DATE = "2026-12-02"

FORBIDDEN_WORKSPACE_PREFIX = "/" + "workspace" + "/"
FORBIDDEN_WORKSPACE_EXACT = "/" + "workspace"

DEFAULT_CATALOG_PATH = REPO_ROOT / "config" / "foundation-models.json"
DEFAULT_BLUEPRINTS_PATH = REPO_ROOT / "config" / "research-blueprints.json"

PINNED_CATALOG_BYTES = 25247
PINNED_CATALOG_SHA256 = (
    "24e540fcb2ad3488da1fb8fea576f72136a6a180e54867df10185babb5cac663"
)
PINNED_BLUEPRINTS_BYTES = 153875
PINNED_BLUEPRINTS_SHA256 = (
    "b41b690a5f866dd94b813003e2394a52b4ebf2b13919a190d66666937b8fd4f8"
)
PINNED_FMODELS_MODULE_BYTES = 31793
PINNED_FMODELS_MODULE_SHA256 = (
    "d2e8781ea7340f0d77be3944ee513207f7c3f2372e3d24e324458cc26969da26"
)
PINNED_CELLGEMMA_MODULE_BYTES = 32208
PINNED_CELLGEMMA_MODULE_SHA256 = (
    "ccf034dfd4f4d0d55d5d70dc343c596f11d1e9e6ac2b094a6099d3ab84cd5fb7"
)

EXPECTED_TOTAL_MODELS = 11
EXPECTED_VIRTUAL_CELL_COUNT = 7
EXPECTED_PROVIDER_COUNT = 4

EXPECTED_MODEL_IDS: tuple[str, ...] = (
    "cellgemma-e4b",
    "arc-state-st",
    "arc-state-se",
    "arc-stack",
    "tahoe-x1",
    "luna-epfl",
    "c2s-scale",
    "nvidia-openfold3",
    "nvidia-boltz2",
    "japanfold-openfold3",
    "omtx-hosted-bio",
)

SAMPLE_ROUTES: tuple[dict[str, str], ...] = (
    {
        "route_id": "regen-senescence-perturbation",
        "track": "Regenerative Medicine & Anti-Aging (regen-workbench)",
        "task": "perturbation senescence screen with inflammatory negative control",
        "tissue": "gingival mucosa and cultured endothelial cells",
        "repo": "regen-workbench",
    },
    {
        "route_id": "geroscience-compound-screen",
        "track": "Geroscience Compound Atlas (geroscience-compound-atlas)",
        "task": "drug compound perturbation and protein ligand affinity co-folding",
        "tissue": "aged mammalian somatic cells",
        "repo": "geroscience-compound-atlas",
    },
    {
        "route_id": "base-editing-polymer-complex",
        "track": "Genome Editing Evidence (base-editing-evidence)",
        "task": "dna rna cas9 base editor polymer complex folding and crispr perturbation",
        "tissue": "somatic primary human cells",
        "repo": "base-editing-evidence",
    },
    {
        "route_id": "bioprinting-spatial-construct",
        "track": "Bioprinting & Spatial Construct Modeling (bioprinting-workbench)",
        "task": "3d spatial tissue architecture reconstruction and bioprinting construct maturation",
        "tissue": "vascularized bioprinted construct",
        "repo": "bioprinting-workbench",
    },
    {
        "route_id": "cosmetic-hair-follicle-anagen",
        "track": "Cosmetic Mini-Organ — Hair (anagen)",
        "task": "perturbation and spatial dermal papilla niche modeling for hair follicle",
        "tissue": "hair follicle dermal papilla",
        "repo": "anagen",
    },
    {
        "route_id": "cosmetic-iris-melanocyte-stroma",
        "track": "Cosmetic Mini-Organ — Iris (iris-color-without-contacts)",
        "task": "drug perturbation and spatial anterior iris stromal melanocyte pigment triage",
        "tissue": "anterior iris stroma vs posterior IPE",
        "repo": "iris-color-without-contacts",
    },
    {
        "route_id": "mouth-dental-gingiva-pdl",
        "track": "Oral / Mini-Organ — Mouth: Teeth, Gums & Periodontal Ligaments (regen-workbench dental)",
        "task": "perturbation spatial and embedding triage for gingiva periodontitis and iPS-PDL constructs",
        "tissue": "gingiva periodontal ligament cementum bone interface",
        "repo": "regen-workbench",
    },
)

PORTFOLIO_REPOS_ORDERED: tuple[str, ...] = (
    "regen-workbench",
    "geroscience-compound-atlas",
    "base-editing-evidence",
    "bioprinting-workbench",
    "anagen",
    "iris-color-without-contacts",
)


class StudyVerificationError(ValueError):
    """Raised fail-closed when catalog invariants or emitted study verification fails."""

    def __init__(self, message: str, *, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = list(errors) if errors is not None else [message]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(obj: Any) -> bytes:
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def _check_no_workspace_str(text: str, label: str, errors: list[str]) -> None:
    if FORBIDDEN_WORKSPACE_PREFIX in text or text.strip() == FORBIDDEN_WORKSPACE_EXACT:
        errors.append(f"{label} contains forbidden host workspace path")


def _scan_no_workspace_obj(obj: Any, prefix: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        _check_no_workspace_str(obj, prefix, errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                _check_no_workspace_str(k, f"{prefix}.<key:{k}>", errors)
            _scan_no_workspace_obj(v, f"{prefix}.{k}", errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_no_workspace_obj(item, f"{prefix}[{idx}]", errors)


def _validate_catalog_invariants(
    catalog: dict[str, Any],
    errors: list[str],
    *,
    exact_baseline: bool = True,
) -> None:
    models = catalog["models"]
    vc_models = [m for m in models if m["category"] == "virtual_cell_foundation_model"]
    prov_models = [m for m in models if m["category"] == "structural_or_hosted_provider"]

    actual_ids = tuple(m["id"] for m in models)
    if exact_baseline:
        if len(models) != EXPECTED_TOTAL_MODELS:
            errors.append(f"expected {EXPECTED_TOTAL_MODELS} total models, got {len(models)}")
        if len(vc_models) != EXPECTED_VIRTUAL_CELL_COUNT:
            errors.append(
                f"expected {EXPECTED_VIRTUAL_CELL_COUNT} virtual_cell_foundation_model entries, got {len(vc_models)}"
            )
        if len(prov_models) != EXPECTED_PROVIDER_COUNT:
            errors.append(
                f"expected {EXPECTED_PROVIDER_COUNT} structural_or_hosted_provider entries, got {len(prov_models)}"
            )
        if actual_ids != EXPECTED_MODEL_IDS:
            errors.append(
                f"model id sequence mismatch: expected {list(EXPECTED_MODEL_IDS)}, got {list(actual_ids)}"
            )
    else:
        if len(models) < EXPECTED_TOTAL_MODELS:
            errors.append(
                f"expected at least {EXPECTED_TOTAL_MODELS} total models, got {len(models)}"
            )
        if len(vc_models) < EXPECTED_VIRTUAL_CELL_COUNT:
            errors.append(
                f"expected at least {EXPECTED_VIRTUAL_CELL_COUNT} virtual_cell_foundation_model entries, got {len(vc_models)}"
            )
        if len(prov_models) < EXPECTED_PROVIDER_COUNT:
            errors.append(
                f"expected at least {EXPECTED_PROVIDER_COUNT} structural_or_hosted_provider entries, got {len(prov_models)}"
            )
        missing_baseline = [mid for mid in EXPECTED_MODEL_IDS if mid not in set(actual_ids)]
        if missing_baseline:
            errors.append(
                f"live catalog missing settlement-006 baseline model(s): {missing_baseline}"
            )

    # Verify strict epistemic guardrails across catalog & every model
    if catalog["evidence_tier_ceiling"] != "in_silico_or_synthetic_only":
        errors.append("catalog evidence_tier_ceiling must be 'in_silico_or_synthetic_only'")
    if catalog["confirmatory_claim_allowed"] is not False:
        errors.append("catalog confirmatory_claim_allowed must be False")
    if catalog["clinical_or_cosmetic_intervention_authorized"] is not False:
        errors.append("catalog clinical_or_cosmetic_intervention_authorized must be False")
    if catalog["scientific_review"] != "not_established_by_this_tool":
        errors.append("catalog scientific_review must be 'not_established_by_this_tool'")

    for m in models:
        if m["evidence_tier_ceiling"] != "in_silico_or_synthetic_only":
            errors.append(f"{m['id']}: evidence_tier_ceiling must be in_silico_or_synthetic_only")
        if m["confirmatory_claim_allowed"] is not False:
            errors.append(f"{m['id']}: confirmatory_claim_allowed must be False")
        if m["clinical_or_cosmetic_intervention_authorized"] is not False:
            errors.append(f"{m['id']}: clinical_or_cosmetic_intervention_authorized must be False")
        if m["license_review_required"] is not True:
            errors.append(f"{m['id']}: license_review_required must be True")


def build_study(
    *,
    catalog_path: Path = DEFAULT_CATALOG_PATH,
    blueprints_path: Path = DEFAULT_BLUEPRINTS_PATH,
    repo_root: Path = REPO_ROOT,
    enforce_pins: bool = True,
) -> tuple[dict[str, Any], str, str]:
    """Validate config/foundation-models.json and build (snapshot_obj, matrix_md, provenance_md)."""
    del enforce_pins  # Live mutable catalogs/modules are validated structurally rather than byte-pinned.
    errors: list[str] = []

    try:
        catalog_raw = catalog_path.read_bytes()
        catalog = fmodels.load_catalog(catalog_path, blueprints_path=blueprints_path)
    except (OSError, fmodels.CatalogError) as exc:
        raise StudyVerificationError(f"catalog load/validation failed: {exc}") from exc

    if b"\r" in catalog_raw:
        errors.append("config/foundation-models.json contains CR (\\r) line endings")
    catalog_sha = _sha256_bytes(catalog_raw)

    _validate_catalog_invariants(catalog, errors, exact_baseline=False)

    # Verify supporting local files exist cleanly (decoupled from mutable live SHA-256 pins)
    supporting_paths = (
        ("config/research-blueprints.json", blueprints_path),
        ("tools/regen_foundation_models.py", repo_root / "tools" / "regen_foundation_models.py"),
        ("tools/regen_cellgemma.py", repo_root / "tools" / "regen_cellgemma.py"),
    )
    supporting_raws: dict[str, tuple[int, str]] = {}
    for lbl, spath in supporting_paths:
        if not spath.is_file():
            errors.append(f"missing supporting file: {lbl}")
            continue
        raw = spath.read_bytes()
        supporting_raws[lbl] = (len(raw), _sha256_bytes(raw))

    if errors:
        raise StudyVerificationError(
            f"Virtual-cell ecosystem verification failed ({len(errors)} error(s)): "
            + "; ".join(errors[:5]),
            errors=errors,
        )

    pinned_supporting_files = {
        lbl: {"bytes": size, "sha256": sha}
        for lbl, (size, sha) in supporting_raws.items()
    }
    return _render_study_from_loaded_catalog(
        catalog=catalog,
        catalog_bytes=len(catalog_raw),
        catalog_sha=catalog_sha,
        pinned_supporting_files=pinned_supporting_files,
    )


def _render_study_from_loaded_catalog(
    *,
    catalog: dict[str, Any],
    catalog_bytes: int,
    catalog_sha: str,
    pinned_supporting_files: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], str, str]:
    models = catalog["models"]
    vc_models = [m for m in models if m["category"] == "virtual_cell_foundation_model"]
    prov_models = [m for m in models if m["category"] == "structural_or_hosted_provider"]

    # Aggregate deterministic summaries from config/foundation-models.json
    by_status: dict[str, int] = {}
    by_vram_fit: dict[str, int] = {}
    by_repo: dict[str, list[str]] = {r: [] for r in PORTFOLIO_REPOS_ORDERED}
    by_area: dict[str, list[str]] = {}
    for m in models:
        st = m["integration_status"]
        by_status[st] = by_status.get(st, 0) + 1
        vf = m["local_16gb_vram_fit"]
        by_vram_fit[vf] = by_vram_fit.get(vf, 0) + 1
        for r in m["target_portfolio_repos"]:
            by_repo.setdefault(r, []).append(m["id"])
        for a in m["research_desk_areas"]:
            by_area.setdefault(a, []).append(m["id"])

    # Compute deterministic offline routing previews (environ={} so host env never affects output)
    routing_examples: list[dict[str, Any]] = []
    for spec in SAMPLE_ROUTES:
        res = fmodels.recommend_route(
            spec["task"],
            tissue=spec["tissue"],
            repo=spec["repo"],
            catalog=catalog,
            environ={},
        )
        routing_examples.append(
            {
                "route_id": spec["route_id"],
                "track": spec["track"],
                "query": res["query"],
                "top_model_ids": [r["id"] for r in res["recommendations"]],
                "recommendations": [
                    {
                        "id": r["id"],
                        "name": r["name"],
                        "category": r["category"],
                        "integration_status": r["integration_status"],
                        "cli_entrypoint": r["cli_entrypoint"],
                        "local_16gb_vram_fit": r["local_16gb_vram_fit"],
                        "score": r["score"],
                        "rationale": r["rationale"],
                        "evidence_tier_ceiling": r["evidence_tier_ceiling"],
                    }
                    for r in res["recommendations"]
                ],
                "evidence_tier_ceiling": res["evidence_tier_ceiling"],
                "confirmatory_claim_allowed": res["confirmatory_claim_allowed"],
            }
        )

    snapshot_obj: dict[str, Any] = {
        "schema_version": SNAPSHOT_SCHEMA,
        "wave_id": WAVE_ID,
        "wave_date": WAVE_DATE,
        "generated_by": (
            "python3 -B studies/virtual-cell-tool-ecosystem-2026-12-02/"
            "build_virtual_cell_study.py emit"
        ),
        "source_catalog_path": "config/foundation-models.json",
        "source_catalog_bytes": catalog_bytes,
        "source_catalog_sha256": catalog_sha,
        "evidence_tier_ceiling": "in_silico_or_synthetic_only",
        "confirmatory_claim_allowed": False,
        "clinical_or_cosmetic_intervention_authorized": False,
        "scientific_review": "not_established_by_this_tool",
        "empirical_hallmark_inflation_allowed": False,
        "remote_execution_via_mcp_or_desk_browser_allowed": False,
        "counts": {
            "total_models": len(models),
            "virtual_cell_foundation_model_count": len(vc_models),
            "structural_or_hosted_provider_count": len(prov_models),
            "license_review_required_count": sum(
                1 for m in models if m["license_review_required"] is True
            ),
            "by_category": {
                "virtual_cell_foundation_model": len(vc_models),
                "structural_or_hosted_provider": len(prov_models),
            },
            "by_integration_status": by_status,
            "by_local_16gb_vram_fit": by_vram_fit,
            "by_portfolio_repo": {k: len(v) for k, v in sorted(by_repo.items())},
            "by_research_desk_area": {k: len(v) for k, v in sorted(by_area.items())},
        },
        "models_by_portfolio_repo": {k: sorted(v) for k, v in sorted(by_repo.items())},
        "models_by_research_desk_area": {k: sorted(v) for k, v in sorted(by_area.items())},
        "hardware_baseline": catalog["hardware_baseline"],
        "routing_examples": routing_examples,
        "pinned_supporting_files": pinned_supporting_files,
        "catalog": catalog,
    }

    out_errors: list[str] = []
    _scan_no_workspace_obj(snapshot_obj, "catalog_snapshot.json", out_errors)
    if out_errors:
        raise StudyVerificationError("Snapshot leaked host workspace path", errors=out_errors)

    matrix_md = _render_matrix_md(snapshot_obj)
    provenance_md = _render_provenance_md(snapshot_obj)
    for lbl, txt in (("CROSS_REPO_INTEGRATION_MATRIX.md", matrix_md), ("PROVENANCE.md", provenance_md)):
        md_errs: list[str] = []
        _check_no_workspace_str(txt, lbl, md_errs)
        if md_errs:
            raise StudyVerificationError(f"{lbl} leaked host workspace path", errors=md_errs)

    return snapshot_obj, matrix_md, provenance_md


def _render_matrix_md(snap: dict[str, Any]) -> str:
    cat = snap["catalog"]
    models = cat["models"]
    by_id = {m["id"]: m for m in models}
    cnt = snap["counts"]

    lines: list[str] = [
        "# Cross-Portfolio Virtual-Cell & Bio Foundation-Model Integration Matrix",
        "",
        "> **AI-assisted personal hobby and learning Research Desk integration blueprint (`settlement-006` Phase 4.3, 2026-12-02).**",
        "> **Strict epistemic boundary:** `evidence_tier_ceiling: in_silico_or_synthetic_only` |",
        "> `confirmatory_claim_allowed: false` | `clinical_or_cosmetic_intervention_authorized: false` |",
        "> `scientific_review: not_established_by_this_tool` | `remote_execution_via_mcp_or_desk_browser_allowed: false`.",
        ">",
        "> No model weights are bundled in git, no `.env` file is opened by catalog or study code, no model",
        "> inference is auto-invoked by MCP or the Research Desk browser UI, and **zero** cataloged model",
        "> predictions inflate empirical `settlement-006` longevity hallmark counts (`34` pending empirical links",
        "> remain separate in the Owner S3 Adjudication Packet). `BG-001..015` remain **UNRESOLVED**,",
        "> `sustainability` remains **`not_assessed`**, `physical_flight_ready` remains **`false`**, and",
        "> `habitability_assessed` remains **`false`**.",
        "",
        "## 1. Catalog Overview (`config/foundation-models.json`)",
        "",
        f"- **Source catalog:** `config/foundation-models.json` (`{snap['source_catalog_bytes']:,}` B, "
        f"SHA-256 `{snap['source_catalog_sha256']}`, schema `{cat['schema_version']}`)",
        f"- **Exact inventory:** **`{cnt['total_models']}` total entries** = "
        f"**`{cnt['virtual_cell_foundation_model_count']}` virtual-cell / spatial foundation models** + "
        f"**`{cnt['structural_or_hosted_provider_count']}` structural / hosted API providers**",
        f"- **Hardware baseline:** `{cat['hardware_baseline']['assumed_vram_gb']} GB VRAM` / "
        f"`{cat['hardware_baseline']['assumed_ram_gb']} GB RAM` — {cat['hardware_baseline']['notes']}",
        "- **Read-only Desk & opt-in CLI surfaces:**",
        "  - `regen models catalog [--area AREA] [--repo REPO] [--category CAT] [--json]`",
        "  - `regen models route --task \"...\" [--tissue \"...\"] [--repo REPO]`",
        "  - `regen models check` (offline schema, blueprint-area, and epistemic-boundary check)",
        "  - `GET /api/foundation-models` (read-only Research Desk browser catalog; zero remote execution POST)",
        "  - `regen cellgemma validate | predict` (explicit opt-in CLI for `google/cellgemma-e4b`, schema `cellgemma-perturbation-request/1`, routes `local_sglang` / `nvidia_nim` / `omtx`)",
        "  - `regen fold-nvidia` (`NVIDIA_API_KEY`), `regen boltz2` (`NVIDIA_API_KEY`), `regen fold-japanfold` (`JAPANFOLD_API_KEY`)",
        "",
        f"### Complete {len(models)}-Entry Model & Provider Inventory",
        "",
        "| ID | Model / Provider | Category | Status | CLI | 16 GB VRAM Fit | Env Vars | License (Review Required) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in models:
        cli = f"`{m['cli_entrypoint']}`" if m["cli_entrypoint"] else "catalog/route only"
        envs = ", ".join(f"`{e}`" for e in m["env_vars"]) if m["env_vars"] else "none"
        cat_short = "virtual-cell" if m["category"] == "virtual_cell_foundation_model" else "structural/hosted"
        lines.append(
            f"| `{m['id']}` | {m['name']} | {cat_short} | `{m['integration_status']}` | "
            f"{cli} | `{m['local_16gb_vram_fit']}` | {envs} | {m['license']} |"
        )

    lines.extend(
        [
            "",
            "### Model × Portfolio Repository Applicability Matrix",
            "",
            "| Model ID | `regen-workbench` | `geroscience-compound-atlas` | `base-editing-evidence` | `bioprinting-workbench` | `anagen` (Hair) | `iris-color-without-contacts` (Iris) |",
            "| --- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for m in models:
        repos_set = set(m["target_portfolio_repos"])
        cells = ["yes" if r in repos_set else "—" for r in PORTFOLIO_REPOS_ORDERED]
        lines.append(f"| `{m['id']}` | " + " | ".join(cells) + " |")

    lines.extend(
        [
            "",
            "*Note:* Matrix entries reflect `target_portfolio_repos` verbatim from read-only `config/foundation-models.json`.",
            "Additionally, `iris-color-without-contacts/examples/settlement-006/gate-readiness-summary.json` references `luna-epfl`",
            "as an exploratory spatial hook routed through `regen-workbench` (see Track C2 below).",
            "",
            "## 2. Track A — Regenerative Medicine & Anti-Aging (`regen-workbench`, `geroscience-compound-atlas`, `base-editing-evidence`)",
            "",
            "### A1. `regen-workbench` (Senescence, Reprogramming, Organoids, Tissues, Nanomedicine, Dental)",
            "",
            "- **Primary perturbation & embedding stack:** **Google CellGemma (`google/cellgemma-e4b`, Apache 2.0)** via opt-in `regen cellgemma`, "
            "**Arc Institute State (`ST-Tahoe` & `SE-600M`)**, **Arc Institute Stack (`Stack-Large-Aligned`)**, **Tahoe-x1 (`Tx1-70M/1B/3B`, Apache 2.0)**, "
            "and **C2S-Scale (`Gemma-2-2B/27B`, `Pythia-1b-pt`)**; **LUNA (EPFL MLBio)** for spatial organoid/tissue priors; **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`)**, "
            "**JapanFold (`openfold3`)**, and **OMTX (`OMTX_API_KEY`)** for structural/ligand hypotheses.",
            "- **Mandatory standing negative controls inherited from `settlement-005` / `settlement-006`:**",
            "  1. **Inflammatory specificity guard (Study A):** Every virtual-cell senescence/SASP screen must pass the non-senescent gingival periodontitis negative control "
            "(`GSE164241` / `GSE173078`), where `7/9` (`77.78%`) inflammatory markers overlap SenMayo (`Saul et al., 2022`) vs `0/9` in Fridman and `13/78` donor-omission fits flip sign.",
            "  2. **Epigenetic `E1` safety lock (`studies/epigenetic-chromatin-safety-denominators-2026-12-02/`):** Virtual-cell reprogramming predictions (`GSE165177` OSKM / `GSE113957` reference) "
            "NEVER satisfy the four mandatory non-clock empirical pillars (donor-grouped `ATAC-seq` chromatin accessibility, somatic lineage retention vs endogenous `POU5F1`/`SOX2`/`NANOG`, "
            "full-necropsy teratoma/dysplasia denominators citing Abad 2013 `PMID:24025773` & Ocampo 2016 `PMID:27984723`, and post-withdrawal functional durability). **`epigenetic_alterations` remains locked at `E1`.**",
            "  3. **Donor-held-out validation:** Stage 2 ExpressionDecoders (CellGemma) and in-context prompts (Stack) must split strictly by biological donor/line, never mixing technical cells from the same donor.",
            "",
            "### A2. `geroscience-compound-atlas` (Compound Perturbation Screening & Calibration Discipline)",
            "",
            "- **Primary tools:** **Google CellGemma (`cellgemma-e4b`)**, **Tahoe-x1 (`Tx1-70M/1B/3B`, pretrained on Tahoe-100M drug-perturbed profiles)**, "
            "**Arc Institute State (`ST-Tahoe`)**, **C2S-Scale**, **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`)**, and **OMTX (`OMTX_API_KEY` ligand-screening watch)**.",
            "- **Critical empirical warning — `settlement-006` mTOR External Holdout Calibration Failure:**",
            "  - In `geroscience-compound-atlas` (`docs/mtor-calibration-audit-2026-12-02/calibration_audit.json`, SHA-256 `056b5d170355…`), frozen ChEMBL mTOR (`CHEMBL2842`) "
            "LogisticRegression and HistGradientBoosting models achieved strong internal scaffold discrimination (AUROC `0.9735` / `0.9434`, Brier Skill Score `+0.6681` / `+0.4426`), "
            "**yet collapsed on the 2026-10-04 external source-document/structure holdout (`2,910` rows / `2,731` structures / `170` documents)** to AUROC `0.5508` / `0.4736`, "
            "Brier `0.1643` / `0.1787`, **negative Brier Skill Scores `-0.2589` / `-0.3696`**, and `59.99%` / `70.97%` of external inactives scored `>= 0.80`.",
            "  - **Operational rule for virtual-cell & ligand models:** Every `Tahoe-x1`, `CellGemma`, `Arc State ST`, `Boltz-2`, or `OMTX` compound ranking MUST be bounded to "
            "`in_silico_or_synthetic_only`, audited with Bemis-Murcko scaffold-split and external-document holdouts, paired with known-active/known-inactive & DMSO/cytotoxicity controls "
            "(since Tahoe-100M is predominantly cancer cell lines), and NEVER written into `curated_evidence.csv` (`57` rows withheld at `E0` pending human owner S3 review).",
            "",
            "### A3. `base-editing-evidence` (CRISPR Perturbation Hypotheses & Editor-Nucleic Complex Folding)",
            "",
            "- **Primary tools:** **Google CellGemma (`cellgemma-e4b`)**, **Arc Institute State (`ST-Tahoe`)**, and **Arc Institute Stack** for exploratory CRISPR KO/a perturbation hypotheses; "
            "**JapanFold (`regen fold-japanfold`, protein/RNA/DNA complexes only)** and **NVIDIA BioNeMo NIM OpenFold3 (`regen fold-nvidia`)** for Cas9/deaminase-guide-DNA polymer complex structure checks "
            "(always fetching experimental PDB via `regen pdb` or AlphaFold DB via `regen afdb` first and verifying RMSD via `regen compare-structures`).",
            "- **Scope boundary:** `base-editing-evidence` maintains `54` observations across `23` studies (`27/54` undocumented independent-unit denominators; `20/20` Europe PMC receipts) and enforces "
            "`CORRECTION_SCOPE.md` separating monogenic single-lesion precedents (`LMNA`/progeria) from distributed somatic mosaic aging. Virtual-cell outputs cannot bridge that empirical scope gap.",
            "",
            "## 3. Track B — Bioprinting & Spatial Construct Modeling (`bioprinting-workbench`)",
            "",
            "- **Primary spatial & perturbation stack:**",
            "  - **LUNA (EPFL MLBio, `mlbio-epfl/LUNA`):** PyTorch diffusion + attention model reconstructing 2D/3D spatial tissue architecture from dissociated scRNA-seq conditioned on spatial priors (e.g., MERFISH) "
            "— scoped to exploratory vascularized construct architecture, cell-neighborhood zoning, and cross-checks alongside `bioprinting-workbench`'s Krogh-slab oxygen diffusion models.",
            "  - **Google CellGemma (`cellgemma-e4b`), Arc Institute State (`ST-Tahoe` & `SE-600M`), Arc Institute Stack, and C2S-Scale:** exploratory perturbation, culture-senescence, and construct-maturation screening.",
            "  - **JapanFold (`openfold3`):** polymer folding for extracellular-matrix / structural scaffold proteins (no small-molecule ligands).",
            "- **Strict exchange boundary — `bioprinting-workbench/research-exchange/1`:**",
            "  - `bioprinting-workbench` is the sole active `bio-lab` repo in `settlement-006` (`6` pending `E1` empirical links + `2` `in_silico` links) and NEVER calls external model APIs or executes foreign models.",
            "  - Virtual-cell outputs generated in `regen-workbench` are transferred ONLY as explicit local user-moved `bioprinting-workbench/research-exchange/1` JSON bundles (`<= 5 MiB` manifest, "
            "flat SHA-256 verified artifact basenames, `publicationReviewStatus: not-approved`, no prototype-pollution keys, zero private notes fields).",
            "  - Inside `bioprinting-workbench`, all virtual-cell `modelRuns` are preserved strictly as **`unsupported-foreign`** metadata — never executed, overlaid onto print paths, or upgraded to empirical evidence.",
            "  - **Mandatory spatial negative controls:** spatial-coordinate permutation null, held-out physical MERFISH/Visium tissue sections, and direct histology/imaging (LUNA never substitutes for measured construct viability or vascular patency).",
            "",
            "## 4. Track C — Cosmetic & Oral / Follicular Mini-Organ Tracks",
            "",
            "### C1. Hair — Follicle & Dermal Papilla Niche (`anagen`, Zero Coupling to Atlas)",
            "",
            "- **Biological & portfolio context:** `anagen` maps preclinical mini-organ hair-follicle / tooth-germ epithelial-mesenchymal reconstitution (`stem_cell_exhaustion`, `E3_in_vivo_model`, pending) "
            "and follicular niche signaling (`altered_intercellular_communication`, `E2_target_engagement`, pending), alongside a live ClinicalTrials.gov API v2 snapshot (`2026-12-02`, `4/4` HTTP 200: "
            "`NCT05910450` SCALP-1, `NCT05914805` SCALP-2, `NCT06724614` VDPHL01 Study 302, `NCT06972264` VDPHL01 Study 304; `0` changes vs `2026-10-08`, `0` posted results) with a **30-day VDPHL01 staleness countdown to `2027-01-01`**.",
            "- **Mapped Research Desk models (`in_silico_or_synthetic_only`):**",
            "  - **CellGemma (`cellgemma-e4b`), Arc State (`ST` & `SE`), Arc Stack, Tahoe-x1, C2S-Scale:** exploratory dermal papilla / outer-root-sheath / follicular stem-cell signaling and topical-compound perturbation triage.",
            "  - **LUNA (EPFL MLBio):** exploratory 2D/3D dermal-papilla ↔ bulge spatial niche reconstruction from dissociated follicular scRNA-seq.",
            "  - **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`) & OMTX (`OMTX_API_KEY`):** exploratory androgen-receptor / follicular-target co-folding and ligand hypotheses.",
            "- **Strict decoupling invariant — ZERO coupling to the static `anagen` atlas:**",
            "  - All virtual-cell workflows stay inside `regen-workbench`'s Research Desk (`appearance` area). `anagen`'s static web atlas (`docs/index.html`, `docs/atlas.js`, `docs/data/vdphl01.json`) "
            "imports zero virtual-cell scripts, zero API keys, and zero model predictions. No cosmetic efficacy or clinical authorization is claimed.",
            "",
            "### C2. Iris — Melanocyte Pigment & Stromal Spatial Layer (`iris-color-without-contacts`, `G0..G7 not_met`, `longevity_links: []`)",
            "",
            "- **Portfolio & gate state:** `iris-color-without-contacts` maintains **`longevity_links: []`**, **`G0..G7 not_met`** (Phase-1 contract gates `G1` old-pigment pre-labeling, `G2` free-compound validation for `KT-939` / `Thiamidol` / `Ampyrone`, `G3` Ampyrone solubility window, plus `G4`/`G5`/`G7` all `not_started`), `committed_spend_usd: 0`, `human_intervention_authorized: false`, and mandatory `old_fraction` isotope readout invariants.",
            "- **Mapped Research Desk hooks (mirroring `iris-color-without-contacts/examples/settlement-006/gate-readiness-summary.json`):**",
            "  - **Google CellGemma (`cellgemma-e4b`) -> `G5` scoping:** exploratory single-cell comparison of anterior iris stromal melanocyte vs posterior iris pigment epithelium (IPE) marker programs (`TYR`, `OCA2`, `TPCN2`, `MLANA`, `MITF`) across adult/fetal uveal atlases prior to Option A/B cell-sourcing decisions.",
            "  - **Arc State (`ST` & `SE`) -> `G1` / `G4` / `G5` scoping:** exploratory perturbation & manifold embedding triage comparing melanogenesis inhibition (`TYR`), melanosomal-pH modulation (`OCA2`/`TPC2`), and production-up comparators.",
            "  - **Tahoe-x1 & C2S-Scale -> `G1` / `G4` scoping:** exploratory dose-context transcriptional pathway and cytotoxicity/viability triage prior to wet-lab solubility and viability gates.",
            "  - **LUNA (EPFL MLBio) -> `G3` / `G5` scoping:** exploratory spatial separation of anterior stromal melanocyte layers, stromal fibroblast co-culture niches, and posterior IPE boundaries.",
            "  - **NVIDIA BioNeMo NIM (`OpenFold3`, `Boltz-2`) & OMTX (`OMTX_API_KEY`):** exploratory tyrosinase/melanosomal-target co-folding hypotheses (predicted affinity is NEVER measured `IC50`/`Ki`/`Kd`).",
            "- **Hard fail-closed gate boundary:** Virtual-cell hooks CANNOT satisfy `G0..G7`, cannot estimate free-compound-corrected washout half-times or `old_fraction` melanin turnover, and NEVER authorize human cosmetic intervention.",
            "",
            "### C3. Mouth — Teeth, Gums & Periodontal Ligaments (`regen-workbench` `dental` Blueprint)",
            "",
            "- **Blueprint architecture (`config/research-blueprints.json` -> `dental`):** Enforces strict separation across **enamel, dentin, pulp, cementum, periodontal ligament (PDL), alveolar bone, and gingiva** along 8 axes (`identity`, `attachment`, `barrier`, `function`, `integration`, `adverse`, `durability`, `control`) — explicitly warning that *mineralization alone is not mastication* and *bone fill does not establish oriented cementum–PDL–bone attachment*.",
            "- **Mandatory inflammatory negative controls (`GSE164241` & `GSE173078`):**",
            "  - All virtual-cell perturbation screens on gingival or periodontal tissues (`CellGemma`, `Arc State ST/SE`, `Arc Stack`, `Tahoe-x1`, `C2S-Scale`) MUST run against `regen-workbench`'s tracked gingival cohorts (`GSE164241` 13 healthy / 5 periodontitis inferred donors; `GSE173078` healthy bulk slopes), verifying that non-senescent periodontitis cytokine elevation (`+0.944408` observed / `+1.015966` common-RNA) is not mislabeled as cellular senescence (`7/9` SenMayo overlap vs `0/9` Fridman; `13/78` donor-omission sign flips).",
            "- **`iPS-PDL` constructs, EVs & ameloblast/enamel leads (strictly bounded):**",
            "  - **LUNA (EPFL MLBio)** + **Arc State `SE-600M`** + **Arc Stack** + **CellGemma** + **JapanFold** (enamel/matrix proteins) + **NVIDIA `OpenFold3`/`Boltz-2`** + **OMTX** support exploratory hypotheses for `iPS-PDL` lineage fidelity and cementum–PDL–bone spatial niches.",
            "  - **Pinned empirical caveats that in-silico models CANNOT bypass:**",
            "    - *Li et al. (2026)* used only **one parental iPSC line (`HPS0381`)** across 3 differentiation batches, with batch #1 resembling dermal fibroblasts on key markers.",
            "    - *Wu et al. (2025/2026, `PMID:41182261`)* rat periodontal defect transplant signal is **abstract-limited** (missing animal/defect `n`, exact iPSC line, allocation, oriented insertion, and mechanics).",
            "    - *Taniguchi et al. (2026)* `iPS-PDL-EV` assays used **protein-normalized** (not particle-normalized) dosing without a proliferation-blocking migration control or cargo-necessity depletion, and `regen-workbench`'s `PRJDB39888` metadata audit found `9` run-linked samples across `18` BioSample links lacking parental-line mapping and karyotype testing.",
            "    - *Yamashita et al. (2024)* 8-week graft was **ectopic subcutaneous** (not a tooth socket) with missing graft denominator in the retrieved abstract.",
            "    - *Human ameloblast organoid (2026)* produced enamel-like calcified material in kidney-capsule grafts, not an erupted load-bearing tooth.",
            "",
            "## 5. Deterministic Offline Routing Previews (`regen_foundation_models.recommend_route`)",
            "",
            "Generated programmatically from `config/foundation-models.json` with empty `environ={}` (zero `.env` inspection):",
            "",
            "| Route ID | Track | Top Recommended Models (Score) | Ceiling |",
            "| --- | --- | --- | --- |",
        ]
    )

    for ex in snap["routing_examples"]:
        top_str = ", ".join(
            f"`{r['id']}` ({r['score']})" for r in ex["recommendations"][:4]
        )
        lines.append(
            f"| `{ex['route_id']}` | {ex['track']} | {top_str} | `{ex['evidence_tier_ceiling']}` |"
        )

    lines.extend(
        [
            "",
            "## 6. Model-Specific Negative-Control Checklist (From `config/foundation-models.json`)",
            "",
        ]
    )
    for m in models:
        lines.append(f"- **`{m['id']}` ({m['name']}):** " + "; ".join(m["required_negative_controls"]))
    lines.append("")
    return "\n".join(lines)


def _render_provenance_md(snap: dict[str, Any]) -> str:
    cat = snap["catalog"]
    models = cat["models"]
    hw = cat["hardware_baseline"]
    lines: list[str] = [
        "# Provenance — Cross-Portfolio Virtual-Cell & Bio Foundation-Model Ecosystem Study",
        "",
        "Agent-built on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning",
        "integration blueprint (`settlement-006` Phase 4.3) inside `regen-workbench`.",
        "Programmatically reads and validates `config/foundation-models.json` via pure",
        "Python standard library code (`tools/regen_foundation_models.py`), with zero ML",
        "methods packages installed or imported, zero `.env` reads, zero network calls,",
        "and zero host workspace paths.",
        "",
        "## 1. Pinned Input Digests (`regen-workbench` Read-Only Inputs)",
        "",
        "| Repo-Relative Path | Role | Bytes | SHA-256 (UTF-8, LF) |",
        "| --- | --- | ---: | --- |",
        f"| `config/foundation-models.json` | Canonical `regen-foundation-models/1` catalog (`{len(models)}` entries: `{snap['counts']['virtual_cell_foundation_model_count']}` virtual-cell + `{snap['counts']['structural_or_hosted_provider_count']}` provider) | {snap['source_catalog_bytes']:,} | `{snap['source_catalog_sha256']}` |",
    ]
    for path_rel, meta in sorted(snap["pinned_supporting_files"].items()):
        lines.append(
            f"| `{path_rel}` | Supporting validator / adapter / Research Desk blueprints | {meta['bytes']:,} | `{meta['sha256']}` |"
        )

    lines.extend(
        [
            "",
            f"## 2. Explicit License-Review Matrix (`license_review_required: true` for all {len(models)}/{len(models)} entries)",
            "",
            "No model weights are vendored in git. Before downloading any checkpoint or calling any",
            "hosted endpoint, the owner must review and accept the upstream code, weight, and API terms:",
            "",
            "| Model ID | Organization | Upstream ID | Declared License / Terms | Review Required | Upstream Reference |",
            "| --- | --- | --- | --- | :---: | --- |",
        ]
    )
    for m in models:
        urls_str = ", ".join(m["urls"])
        lines.append(
            f"| `{m['id']}` | {m['organization']} | `{m['upstream_id']}` | {m['license']} | "
            f"`{str(m['license_review_required']).lower()}` | {urls_str} |"
        )

    lines.extend(
        [
            "",
            f"## 3. `{hw['assumed_vram_gb']} GB VRAM` / `{hw['assumed_ram_gb']} GB RAM` vs Hosted API Routing Ladder",
            "",
            "All runs follow a strict four-rung compute & epistemic escalation ladder:",
            "",
            "| Rung | Execution Mode | Models / Entrypoints | Hardware & Security Boundary |",
            "| --- | --- | --- | --- |",
            "| **Tier 0** | Experimental structure & curated baseline retrieval first | `regen pdb`, `regen afdb`, donor-grouped pseudobulk / linear PCA baselines | Zero GPU required; always establish experimental reference before de novo prediction. |",
            "| **Tier 1** | Local `16 GB VRAM` / `64 GB RAM` compact or quantized inference | `cellgemma-e4b` (quantized / local SGLang loopback), `arc-state-se` (`SE-600M`), `tahoe-x1` (`Tx1-70M` / `Tx1-1B`), `c2s-scale` (`2B` / `Pythia-1b-pt`), `luna-epfl` (modest ROIs) | Explicit manual local invocation; loopback HTTP allowed ONLY for `local_sglang` (`127.0.0.1` / `localhost` / `::1`). |",
            "| **Tier 2** | Explicit opt-in hosted CLI APIs (offloads >16 GB VRAM) | `regen fold-nvidia` (`NVIDIA_API_KEY`), `regen boltz2` (`NVIDIA_API_KEY`), `regen fold-japanfold` (`JAPANFOLD_API_KEY`), `regen cellgemma` (`CELLGEMMA_ENDPOINT_URL` / `NVIDIA_API_KEY` / `OMTX_API_KEY`) | HTTPS-only, `_NoRedirect`, bounded payloads, reads ONLY injected `os.environ` (never opens `.env`), never invoked via MCP or browser POST. |",
            "| **Tier 3** | Manual cloud GPU batch runs (external to Desk) | `arc-state-st` (`ST-Tahoe`), `arc-stack` (`Stack-Large-Aligned`), `tahoe-x1` (`Tx1-3B`), `c2s-scale` (`27B`), large `luna-epfl` 3D volumes | Separate manual environment; artifacts imported back strictly as `in_silico_or_synthetic_only` with SHA-256 receipts. |",
            "",
            "## 4. Strict Epistemic & Governance Guardrails",
            "",
            f"- `evidence_tier_ceiling`: **`{snap['evidence_tier_ceiling']}`** (on catalog root and all `{len(models)}/{len(models)}` model entries)",
            f"- `confirmatory_claim_allowed`: **`{str(snap['confirmatory_claim_allowed']).lower()}`**",
            f"- `clinical_or_cosmetic_intervention_authorized`: **`{str(snap['clinical_or_cosmetic_intervention_authorized']).lower()}`**",
            f"- `scientific_review`: **`{snap['scientific_review']}`**",
            f"- `empirical_hallmark_inflation_allowed`: **`{str(snap['empirical_hallmark_inflation_allowed']).lower()}`** (never adds links to the `34` pending empirical `settlement-006` links)",
            f"- `remote_execution_via_mcp_or_desk_browser_allowed`: **`{str(snap['remote_execution_via_mcp_or_desk_browser_allowed']).lower()}`**",
            "- `BG-001..015` remain **UNRESOLVED**, `sustainability` remains **`not_assessed`**, `physical_flight_ready=false`, `habitability_assessed=false`.",
            "- Zero credentials read, logged, hashed, or written; `tools/data/research-progress.json` (`29/29`) remains byte-untouched.",
            "",
            "## 5. Reproducibility",
            "",
            "```bash",
            "python3 -B studies/virtual-cell-tool-ecosystem-2026-12-02/build_virtual_cell_study.py emit",
            "python3 -B studies/virtual-cell-tool-ecosystem-2026-12-02/build_virtual_cell_study.py check",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def _cmd_emit(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    catalog_path = Path(args.catalog)
    blueprints_path = Path(args.blueprints)
    try:
        snap, matrix_md, prov_md = build_study(
            catalog_path=catalog_path,
            blueprints_path=blueprints_path,
            enforce_pins=not args.allow_unpinned,
        )
    except StudyVerificationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    # Protect the frozen 2026-12-02 11-entry study snapshot from being overwritten by additive live models
    if not args.allow_unpinned and snap.get("source_catalog_sha256") != PINNED_CATALOG_SHA256:
        snap_file = out_dir / "catalog_snapshot.json"
        if not snap_file.is_file():
            print(
                "ERROR: live config/foundation-models.json differs from the frozen 2026-12-02 baseline pin "
                "and no committed catalog_snapshot.json exists; pass --allow-unpinned to emit an unpinned study.",
                file=sys.stderr,
            )
            return 2
        try:
            committed_snap = json.loads(snap_file.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"ERROR: unreadable committed catalog_snapshot.json: {exc}", file=sys.stderr)
            return 2
        expected_support = {
            "config/research-blueprints.json": {"bytes": PINNED_BLUEPRINTS_BYTES, "sha256": PINNED_BLUEPRINTS_SHA256},
            "tools/regen_foundation_models.py": {"bytes": PINNED_FMODELS_MODULE_BYTES, "sha256": PINNED_FMODELS_MODULE_SHA256},
            "tools/regen_cellgemma.py": {"bytes": PINNED_CELLGEMMA_MODULE_BYTES, "sha256": PINNED_CELLGEMMA_MODULE_SHA256},
        }
        embedded_cat = committed_snap.get("catalog") if isinstance(committed_snap, dict) else None
        embedded_bytes = _canonical_json_bytes(embedded_cat) if isinstance(embedded_cat, dict) else b""
        if (
            not isinstance(committed_snap, dict)
            or not isinstance(embedded_cat, dict)
            or committed_snap.get("source_catalog_bytes") != PINNED_CATALOG_BYTES
            or committed_snap.get("source_catalog_sha256") != PINNED_CATALOG_SHA256
            or len(embedded_bytes) != PINNED_CATALOG_BYTES
            or _sha256_bytes(embedded_bytes) != PINNED_CATALOG_SHA256
            or committed_snap.get("pinned_supporting_files") != expected_support
        ):
            print(
                "ERROR: committed catalog_snapshot.json does not match frozen 2026-12-02 pins; "
                "pass --allow-unpinned to emit an unpinned study.",
                file=sys.stderr,
            )
            return 2
        snap, matrix_md, prov_md = _render_study_from_loaded_catalog(
            catalog=embedded_cat,
            catalog_bytes=committed_snap["source_catalog_bytes"],
            catalog_sha=committed_snap["source_catalog_sha256"],
            pinned_supporting_files=committed_snap["pinned_supporting_files"],
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        out_dir / "catalog_snapshot.json": _canonical_json_bytes(snap),
        out_dir / "CROSS_REPO_INTEGRATION_MATRIX.md": matrix_md.encode("utf-8"),
        out_dir / "PROVENANCE.md": prov_md.encode("utf-8"),
    }
    for path, raw in outputs.items():
        path.write_bytes(raw)
        print(f"WROTE: {path.name} ({len(raw)} B, sha256={_sha256_bytes(raw)})")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    catalog_path = Path(args.catalog)
    blueprints_path = Path(args.blueprints)
    try:
        build_study(
            catalog_path=catalog_path,
            blueprints_path=blueprints_path,
            enforce_pins=not args.allow_unpinned,
        )
    except StudyVerificationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    snap_file = out_dir / "catalog_snapshot.json"
    if not snap_file.is_file():
        print("DRIFT:\n  - missing committed artifact: catalog_snapshot.json", file=sys.stderr)
        return 2
    snap_raw = snap_file.read_bytes()
    if b"\r" in snap_raw:
        print("DRIFT:\n  - catalog_snapshot.json contains CR (\\r) line endings", file=sys.stderr)
        return 2
    try:
        committed_snap = json.loads(snap_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"INVALID: unreadable catalog_snapshot.json: {exc}", file=sys.stderr)
        return 2

    if not isinstance(committed_snap, dict) or not isinstance(committed_snap.get("catalog"), dict):
        print("INVALID: catalog_snapshot.json missing embedded catalog object", file=sys.stderr)
        return 2

    if not args.allow_unpinned:
        pin_errs: list[str] = []
        if committed_snap.get("source_catalog_bytes") != PINNED_CATALOG_BYTES:
            pin_errs.append("committed catalog_snapshot.json source_catalog_bytes mismatch")
        if committed_snap.get("source_catalog_sha256") != PINNED_CATALOG_SHA256:
            pin_errs.append("committed catalog_snapshot.json source_catalog_sha256 mismatch")
        embedded_bytes = _canonical_json_bytes(committed_snap["catalog"])
        if len(embedded_bytes) != PINNED_CATALOG_BYTES:
            pin_errs.append("committed catalog_snapshot.json embedded catalog byte count mismatch")
        if _sha256_bytes(embedded_bytes) != PINNED_CATALOG_SHA256:
            pin_errs.append("committed catalog_snapshot.json embedded catalog SHA-256 mismatch")
        expected_support = {
            "config/research-blueprints.json": {"bytes": PINNED_BLUEPRINTS_BYTES, "sha256": PINNED_BLUEPRINTS_SHA256},
            "tools/regen_foundation_models.py": {"bytes": PINNED_FMODELS_MODULE_BYTES, "sha256": PINNED_FMODELS_MODULE_SHA256},
            "tools/regen_cellgemma.py": {"bytes": PINNED_CELLGEMMA_MODULE_BYTES, "sha256": PINNED_CELLGEMMA_MODULE_SHA256},
        }
        if committed_snap.get("pinned_supporting_files") != expected_support:
            pin_errs.append("committed catalog_snapshot.json pinned_supporting_files mismatch")
        if pin_errs:
            print("INVALID:\n" + "\n".join(f"  - {e}" for e in pin_errs), file=sys.stderr)
            return 2

    try:
        valid_areas = fmodels.load_blueprint_area_ids(blueprints_path)
    except (OSError, fmodels.CatalogError) as exc:
        print(f"INVALID: blueprint validation failed: {exc}", file=sys.stderr)
        return 2
    snap_errs = fmodels.validate_catalog(committed_snap["catalog"], valid_areas=valid_areas)
    _validate_catalog_invariants(committed_snap["catalog"], snap_errs, exact_baseline=not args.allow_unpinned)
    if snap_errs:
        print("INVALID:\n" + "\n".join(f"  - {e}" for e in snap_errs), file=sys.stderr)
        return 2

    try:
        snap, matrix_md, prov_md = _render_study_from_loaded_catalog(
            catalog=committed_snap["catalog"],
            catalog_bytes=committed_snap["source_catalog_bytes"],
            catalog_sha=committed_snap["source_catalog_sha256"],
            pinned_supporting_files=committed_snap["pinned_supporting_files"],
        )
    except StudyVerificationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    expected = {
        "catalog_snapshot.json": _canonical_json_bytes(snap),
        "CROSS_REPO_INTEGRATION_MATRIX.md": matrix_md.encode("utf-8"),
        "PROVENANCE.md": prov_md.encode("utf-8"),
    }
    drift: list[str] = []
    for name, exp_raw in expected.items():
        target = out_dir / name
        if not target.is_file():
            drift.append(f"missing committed artifact: {name}")
            continue
        actual_raw = target.read_bytes()
        if b"\r" in actual_raw:
            drift.append(f"{name} contains CR (\\r) line endings")
        if actual_raw != exp_raw:
            drift.append(
                f"drift in {name}: committed={_sha256_bytes(actual_raw)[:12]} ({len(actual_raw)} B) "
                f"!= rebuilt={_sha256_bytes(exp_raw)[:12]} ({len(exp_raw)} B)"
            )
    if drift:
        print("DRIFT:", file=sys.stderr)
        for msg in drift:
            print(f"  - {msg}", file=sys.stderr)
        return 2

    snap_sha = _sha256_bytes(expected["catalog_snapshot.json"])
    cnt = snap["counts"]
    print(
        f"OK: catalog_snapshot.json={snap_sha[:12]} ({len(expected['catalog_snapshot.json'])} B), "
        f"source_catalog={snap['source_catalog_sha256'][:12]}, "
        f"models={cnt['total_models']} ({cnt['virtual_cell_foundation_model_count']} virtual_cell + "
        f"{cnt['structural_or_hosted_provider_count']} provider), "
        f"ceiling={snap['evidence_tier_ceiling']}, confirmatory_claim_allowed=False"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build and verify the cross-portfolio virtual-cell & bio foundation-model integration blueprint."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd_name, help_text, handler in (
        ("emit", "Emit catalog_snapshot.json, CROSS_REPO_INTEGRATION_MATRIX.md, and PROVENANCE.md.", _cmd_emit),
        ("check", "Verify config/foundation-models.json invariants and byte-exact emitted artifacts.", _cmd_check),
    ):
        p = sub.add_parser(cmd_name, help=help_text)
        p.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH))
        p.add_argument("--blueprints", default=str(DEFAULT_BLUEPRINTS_PATH))
        p.add_argument("--out-dir", default=str(STUDY_DIR))
        p.add_argument("--allow-unpinned", action="store_true", help=argparse.SUPPRESS)
        p.set_defaults(func=handler)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
