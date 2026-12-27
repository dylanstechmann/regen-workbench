#!/usr/bin/env python3
"""A small, allowlisted stdio MCP server for the Regen Workbench.

This server deliberately exposes selected `regen` commands, not a shell,
arbitrary Python, raw HTTP, filesystem browsing, or GitHub credentials.
It uses only the Python standard library so the workbench image needs no MCP
SDK dependency. All protocol output is JSON-RPC on stdout; diagnostics go to
stderr.
"""
from __future__ import annotations

import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

_STDLIB_SUBPROCESS_RUN = subprocess.run

_DEFAULT_ROOT = (
    Path(os.environ["REGEN_ROOT"]).resolve()
    if os.environ.get("REGEN_ROOT")
    else (Path("/lab").resolve() if Path("/lab").exists() else Path(__file__).resolve().parents[1])
)
WORKBENCH_ROOT = _DEFAULT_ROOT
CONFIG_DIR = _DEFAULT_ROOT / "workbench" / "config"
if not CONFIG_DIR.is_dir():
    _LOCAL_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
    if _LOCAL_CONFIG_DIR.is_dir():
        CONFIG_DIR = _LOCAL_CONFIG_DIR
_DEFAULT_DATA = Path(os.environ.get("REGEN_DATA", _DEFAULT_ROOT / "data"))
DATA_DIR = _DEFAULT_DATA

PYMOL_SAFE_FORMATS = {
    ".pdb": "pdb",
    ".ent": "pdb",
    ".cif": "cif",
    ".mmcif": "cif",
    ".sdf": "sdf",
    ".mol": "mol",
    ".mol2": "mol2",
    ".xyz": "xyz",
}

PROTOCOL_VERSION = "2025-11-25"
SUPPORTED_PROTOCOL_VERSIONS = {
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
}
SERVER_VERSION = "0.1.0"
MAX_INPUT_CHARS = 1_000_000
MAX_OUTPUT_CHARS = 60_000
REGEN_CLI = Path(
    os.environ.get("REGEN_CLI", "/opt/regen/tools/regen.py")
).resolve()
if not REGEN_CLI.exists():
    REGEN_CLI = Path(__file__).with_name("regen.py").resolve()


class ToolInputError(ValueError):
    """An actionable error caused by invalid tool arguments."""


class RegenExecutionError(RuntimeError):
    """A bounded regen subcommand exited unsuccessfully."""


def _schema(
    properties: dict[str, Any], required: list[str] | None = None
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        result["required"] = required
    return result


TOOLS: list[dict[str, Any]] = [
    {
        "name": "regen_expression_contrast",
        "description": "Compare two groups in a local normalized, linear-scale expression CSV; report effects and leave-one-out sensitivity, without significance or rejuvenation claims. Saves a new report directory under /lab/data.",
        "inputSchema": _schema({
            "matrix": {"type": "string", "minLength": 1, "maxLength": 1000},
            "samples": {"type": "string", "minLength": 1, "maxLength": 1000},
            "reference": {"type": "string", "minLength": 1, "maxLength": 128},
            "comparison": {"type": "string", "minLength": 1, "maxLength": 128},
            "pseudocount": {"type": "number", "exclusiveMinimum": 0, "maximum": 1e12},
            "output": {"type": "string", "minLength": 1, "maxLength": 1000},
        }, ["matrix", "samples", "reference", "comparison", "output"]),
    },
    {
        "name": "regen_pipeline",
        "description": "Run a local expression and module-score pipeline with source-labeled SenMayo/Fridman or explicitly custom signatures, strict coverage checks, donor/batch-grouped folds, and training-fold-only control fitting, feature selection, and scaling. Saves exploratory metrics and SHA-256 provenance under /lab/data; results are not evidence of rejuvenation.",
        "inputSchema": _schema({
            "matrix": {"type": "string", "minLength": 1, "maxLength": 1000},
            "samples": {"type": "string", "minLength": 1, "maxLength": 1000},
            "reference": {"type": "string", "minLength": 1, "maxLength": 128},
            "comparison": {"type": "string", "minLength": 1, "maxLength": 128},
            "pseudocount": {"type": "number", "exclusiveMinimum": 0, "maximum": 1e12},
            "gene_set": {"type": "string", "enum": ["senmayo", "fridman", "fridman_up", "fridman_down", "fridman_signed", "sasp"]},
            "output": {"type": "string", "minLength": 1, "maxLength": 1000},
        }, ["matrix", "samples", "reference", "comparison", "output"]),
    },
    {
        "name": "regen_compound_screen",
        "description": "Characterize 1-50 local SMILES records with RDKit descriptors, seeded ETKDGv3 conformers and MMFF94s minimization. Saves statuses, SDF and provenance; energies are not affinity or efficacy scores.",
        "inputSchema": _schema({
            "input": {"type": "string", "minLength": 1, "maxLength": 1000},
            "output": {"type": "string", "minLength": 1, "maxLength": 1000},
            "conformers": {"type": "integer", "minimum": 1, "maximum": 20},
            "seed": {"type": "integer", "minimum": 0, "maximum": 2147483647},
            "max_iters": {"type": "integer", "minimum": 1, "maximum": 2000},
        }, ["input", "output"]),
    },
    {
        "name": "regen_pubmed",
        "description": "Search PubMed and save a dated JSON result and provenance receipt.",
        "inputSchema": _schema(
            {
                "query": {"type": "string", "minLength": 1, "maxLength": 500},
                "retmax": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            ["query"],
        ),
    },
    {
        "name": "regen_openalex",
        "description": "Search OpenAlex scholarly works (citations, venues, years) and save a dated JSON result.",
        "inputSchema": _schema(
            {
                "query": {"type": "string", "minLength": 1, "maxLength": 500},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25},
            },
            ["query"],
        ),
    },
    {
        "name": "regen_europepmc",
        "description": "Search Europe PMC (PubMed + preprints + full text) and save a dated JSON result.",
        "inputSchema": _schema(
            {
                "query": {"type": "string", "minLength": 1, "maxLength": 300},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25},
            },
            ["query"],
        ),
    },
    {
        "name": "regen_uniprot",
        "description": "Fetch UniProt metadata and FASTA by accession.",
        "inputSchema": _schema(
            {"accession": {"type": "string", "minLength": 1, "maxLength": 30}},
            ["accession"],
        ),
    },
    {
        "name": "regen_afdb",
        "description": "Fetch an existing AlphaFold Database structure by UniProt accession; does not run a fold.",
        "inputSchema": _schema(
            {"accession": {"type": "string", "minLength": 1, "maxLength": 30}},
            ["accession"],
        ),
    },
    {
        "name": "regen_interpro",
        "description": "Fetch InterPro protein domain/family entries for a UniProt accession.",
        "inputSchema": _schema(
            {"accession": {"type": "string", "minLength": 1, "maxLength": 30}},
            ["accession"],
        ),
    },
    {
        "name": "regen_ensembl",
        "description": "Look up an Ensembl gene/transcript/protein record by stable ID (e.g. ENSG00000141510).",
        "inputSchema": _schema(
            {"id": {"type": "string", "minLength": 1, "maxLength": 22}},
            ["id"],
        ),
    },
    {
        "name": "regen_pdb",
        "description": "Fetch an experimental structure from RCSB PDB by four-character ID.",
        "inputSchema": _schema(
            {"pdb_id": {"type": "string", "minLength": 4, "maxLength": 4}},
            ["pdb_id"],
        ),
    },
    {
        "name": "regen_string",
        "description": "Fetch STRING protein interaction network edges for an identifier and species taxon.",
        "inputSchema": _schema(
            {
                "protein": {"type": "string", "minLength": 1, "maxLength": 100},
                "species": {"type": "string", "minLength": 1, "maxLength": 8},
            },
            ["protein"],
        ),
    },
    {
        "name": "regen_chembl",
        "description": "Search ChEMBL and save a bounded number of molecule records.",
        "inputSchema": _schema(
            {
                "query": {"type": "string", "minLength": 1, "maxLength": 200},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            ["query"],
        ),
    },
    {
        "name": "regen_pubchem",
        "description": "Fetch public PubChem compound properties by a compound name.",
        "inputSchema": _schema(
            {"name": {"type": "string", "minLength": 1, "maxLength": 100}},
            ["name"],
        ),
    },
    {
        "name": "regen_msa",
        "description": "Align an existing FASTA with MAFFT, MUSCLE, or Clustal Omega. Inputs may be under /lab/data or /lab/projects; outputs must be under /lab/data.",
        "inputSchema": _schema(
            {
                "fasta": {"type": "string", "minLength": 1, "maxLength": 1000},
                "output": {"type": "string", "minLength": 1, "maxLength": 1000},
                "engine": {"type": "string", "enum": ["mafft", "muscle", "clustalo"]},
            },
            ["fasta", "output"],
        ),
    },
    {
        "name": "regen_rdkit",
        "description": "Validate one SMILES string and optionally calculate standard RDKit descriptors; this is not an ADMET or efficacy prediction.",
        "inputSchema": _schema(
            {
                "smiles": {"type": "string", "minLength": 1, "maxLength": 10000},
                "descriptors": {"type": "boolean"},
            },
            ["smiles"],
        ),
    },
    {
        "name": "regen_pymol_png",
        "description": "Render a local structure to a PNG using headless PyMOL. Inputs may be under /lab/data or /lab/projects; outputs must be under /lab/data.",
        "inputSchema": _schema(
            {
                "structure": {"type": "string", "minLength": 1, "maxLength": 1000},
                "output": {"type": "string", "minLength": 1, "maxLength": 1000},
            },
            ["structure", "output"],
        ),
    },
    {
        "name": "regen_fold_route",
        "description": "Get a fetch-first structure/folding decision card for an accession or FASTA path; does not launch a model prediction.",
        "inputSchema": _schema(
            {"query": {"type": "string", "minLength": 1, "maxLength": 500}},
            ["query"],
        ),
    },
    {
        "name": "regen_dock_vina",
        "description": "Run local AutoDock Vina on prepared receptor and ligand PDBQT files with an explicit binding box. Inputs may be under /lab/data or /lab/projects; output must be a new PDBQT under /lab/data. Scores/poses are hypotheses, not measured affinity or biological efficacy.",
        "inputSchema": _schema(
            {
                "receptor": {"type": "string", "minLength": 1, "maxLength": 1000},
                "ligand": {"type": "string", "minLength": 1, "maxLength": 1000},
                "output": {"type": "string", "minLength": 1, "maxLength": 1000},
                "center_x": {"type": "number", "minimum": -10000, "maximum": 10000},
                "center_y": {"type": "number", "minimum": -10000, "maximum": 10000},
                "center_z": {"type": "number", "minimum": -10000, "maximum": 10000},
                "size_x": {"type": "number", "minimum": 0.1, "maximum": 80},
                "size_y": {"type": "number", "minimum": 0.1, "maximum": 80},
                "size_z": {"type": "number", "minimum": 0.1, "maximum": 80},
                "exhaustiveness": {"type": "integer", "minimum": 1, "maximum": 64},
                "num_modes": {"type": "integer", "minimum": 1, "maximum": 20},
                "cpu": {"type": "integer", "minimum": 1, "maximum": 16},
                "seed": {"type": "integer", "minimum": 1, "maximum": 2147483647},
            },
            ["receptor", "ligand", "output", "center_x", "center_y", "center_z", "size_x", "size_y", "size_z"],
        ),
    },
    {
        "name": "regen_dock_gnina",
        "description": "Run pinned local GNINA CNN-rescored docking on prepared receptor and ligand PDBQT files. CPU-only with explicit search box and bounded settings; writes a new SDF under /lab/data. CNN outputs and poses are hypotheses, not measured affinity or biological efficacy. Install explicitly with regen install-gnina.",
        "inputSchema": _schema(
            {
                "receptor": {"type": "string", "minLength": 1, "maxLength": 1000},
                "ligand": {"type": "string", "minLength": 1, "maxLength": 1000},
                "output": {"type": "string", "minLength": 1, "maxLength": 1000},
                "center_x": {"type": "number", "minimum": -10000, "maximum": 10000},
                "center_y": {"type": "number", "minimum": -10000, "maximum": 10000},
                "center_z": {"type": "number", "minimum": -10000, "maximum": 10000},
                "size_x": {"type": "number", "minimum": 0.1, "maximum": 80},
                "size_y": {"type": "number", "minimum": 0.1, "maximum": 80},
                "size_z": {"type": "number", "minimum": 0.1, "maximum": 80},
                "exhaustiveness": {"type": "integer", "minimum": 1, "maximum": 64},
                "num_modes": {"type": "integer", "minimum": 1, "maximum": 20},
                "cpu": {"type": "integer", "minimum": 1, "maximum": 16},
                "seed": {"type": "integer", "minimum": 1, "maximum": 2147483647},
                "cnn_scoring": {"type": "string", "enum": ["none", "rescore"]},
            },
            ["receptor", "ligand", "output", "center_x", "center_y", "center_z", "size_x", "size_y", "size_z"],
        ),
    },
    {
        "name": "regen_docking_benchmark",
        "description": "Evaluate docking-score ranking on supplied active/inactive controls and optionally compare SDF redocking poses to a native reference using symmetry-aware, no-alignment RMSD. Requires a local CSV under /lab/data or /lab/projects; writes a new, input-snapshotted report directory under /lab/data. Controls must be independently labelled; decoys are excluded from primary metrics. Results are not biological claims.",
        "inputSchema": _schema({
            "input": {"type": "string", "minLength": 1, "maxLength": 1000},
            "output": {"type": "string", "minLength": 1, "maxLength": 1000},
            "direction": {"type": "string", "enum": ["lower", "higher"]},
        }, ["input", "output"]),
    },
    {
        "name": "regen_verify_dossier",
        "description": "Verify an exported ResearchDesk dossier archive with the Python standard library only: inventory, member-path safety, size limits, SHA-256 matches, required documents, and whether every declared linked source resolves inside the archive. Reports archive integrity, ancestry resolution and reproduction status separately; a hash match is not scientific review, and this never reruns an analysis. Requires a local .zip under /lab/data or /lab/projects.",
        "inputSchema": _schema({
            "input": {"type": "string", "minLength": 1, "maxLength": 1000},
            "strict": {"type": "boolean"},
        }, ["input"]),
    },
    {
        "name": "regen_doctor",
        "description": "Report installed workbench tools, Python imports, and visible GPU; writes a provenance receipt.",
        "inputSchema": _schema({}),
    },
]
TOOL_BY_NAME = {tool["name"]: tool for tool in TOOLS}
_LAST_PUBMED_CALL = 0.0
_PUBMED_RATE_LOCK = threading.Lock()
PUBMED_MIN_INTERVAL_SECONDS = 1.0


def _require_string(args: dict[str, Any], key: str, *, max_length: int) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolInputError(f"'{key}' must be a non-empty string")
    if len(value) > max_length:
        raise ToolInputError(f"'{key}' exceeds {max_length} characters")
    if any(ord(char) < 32 for char in value):
        raise ToolInputError(f"'{key}' must not contain control characters")
    return value.strip()


def _bounded_int(
    args: dict[str, Any], key: str, default: int, minimum: int, maximum: int
) -> int:
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolInputError(f"'{key}' must be an integer")
    if value < minimum or value > maximum:
        raise ToolInputError(f"'{key}' must be between {minimum} and {maximum}")
    return value


def _bounded_float(
    args: dict[str, Any], key: str, minimum: float, maximum: float
) -> float:
    value = args.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ToolInputError(f"'{key}' must be a number")
    result = float(value)
    if not math.isfinite(result) or result < minimum or result > maximum:
        raise ToolInputError(f"'{key}' must be finite and between {minimum} and {maximum}")
    return result


def _contained_path(
    value: str, *, must_exist: bool, writable: bool = False
) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = WORKBENCH_ROOT / path
    try:
        resolved = path.resolve(strict=must_exist)
    except OSError as exc:
        raise ToolInputError("input path does not exist or cannot be resolved") from exc
    allowed_roots = [DATA_DIR.resolve()]
    if DATA_DIR == _DEFAULT_DATA and WORKBENCH_ROOT != _DEFAULT_ROOT:
        wb_data = (WORKBENCH_ROOT / "data").resolve()
        if wb_data not in allowed_roots:
            allowed_roots.append(wb_data)
    if not writable:
        allowed_roots.append((WORKBENCH_ROOT / "projects").resolve())
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        roots = "/lab/data" if writable else "/lab/data or /lab/projects"
        raise ToolInputError(f"file paths must stay under {roots}")
    return resolved


def _validate_arguments(name: str, args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        raise ToolInputError("tool arguments must be a JSON object")
    allowed = set(TOOL_BY_NAME[name]["inputSchema"]["properties"])
    extra = set(args) - allowed
    if extra:
        raise ToolInputError(f"unknown argument(s): {', '.join(sorted(extra))}")

    if name in {"regen_expression_contrast", "regen_compound_screen", "regen_pipeline"}:
        result = {}
        for field in (["matrix", "samples"] if name in {"regen_expression_contrast", "regen_pipeline"} else ["input"]):
            source = _contained_path(_require_string(args, field, max_length=1000), must_exist=True)
            if not source.is_file() or source.stat().st_size > 25 * 1024 * 1024:
                raise ToolInputError(f"{field} must be a regular file no larger than 25 MiB")
            result[f"--{field}"] = str(source)
        output = _contained_path(_require_string(args, "output", max_length=1000),
                                 must_exist=False, writable=True)
        if output.exists() or not output.parent.is_dir():
            raise ToolInputError("output must be a new directory with an existing parent")
        result["--out"] = str(output)
        if name in {"regen_expression_contrast", "regen_pipeline"}:
            for field in ["reference", "comparison"]:
                value = _require_string(args, field, max_length=128)
                if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:-]{0,127}", value):
                    raise ToolInputError(f"{field} must be an identifier")
                result[f"--{field}"] = value
            if result["--reference"] == result["--comparison"]:
                raise ToolInputError("reference and comparison must differ")
            pseudocount = args.get("pseudocount", 1.0)
            if (isinstance(pseudocount, bool) or not isinstance(pseudocount, (int, float))
                    or not 0 < pseudocount <= 1e12 or not math.isfinite(pseudocount)):
                raise ToolInputError("pseudocount must be a finite number > 0 and <= 1e12")
            result["--pseudocount"] = str(pseudocount)
            if name == "regen_pipeline":
                gene_set = args.get("gene_set", "senmayo")
                allowed_gene_sets = {"senmayo", "fridman", "fridman_up", "fridman_down", "fridman_signed", "sasp"}
                if gene_set not in allowed_gene_sets:
                    raise ToolInputError("gene_set must be senmayo, fridman, fridman_up, fridman_down, fridman_signed, or sasp")
                result["--gene-set"] = str(gene_set)
        else:
            result["--conformers"] = str(_bounded_int(args, "conformers", 10, 1, 20))
            result["--seed"] = str(_bounded_int(args, "seed", 42, 0, 2147483647))
            result["--max-iters"] = str(_bounded_int(args, "max_iters", 500, 1, 2000))
        return result

    if name == "regen_pubmed":
        result = {"query": _require_string(args, "query", max_length=500)}
        result["--retmax"] = str(_bounded_int(args, "retmax", 10, 1, 50))
        return result
    if name == "regen_openalex":
        result = {"query": _require_string(args, "query", max_length=500)}
        result["--limit"] = str(_bounded_int(args, "limit", 10, 1, 25))
        return result
    if name == "regen_europepmc":
        result = {"query": _require_string(args, "query", max_length=300)}
        result["--limit"] = str(_bounded_int(args, "limit", 10, 1, 25))
        return result
    if name in {"regen_uniprot", "regen_afdb", "regen_interpro"}:
        accession = _require_string(args, "accession", max_length=30)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,29}", accession):
            raise ToolInputError("accession contains unsupported characters")
        return {"accession": accession}
    if name == "regen_ensembl":
        record_id = _require_string(args, "id", max_length=22)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,21}", record_id):
            raise ToolInputError("id contains unsupported characters")
        return {"id": record_id}
    if name == "regen_pdb":
        pdb_id = _require_string(args, "pdb_id", max_length=4)
        if not re.fullmatch(r"[A-Za-z0-9]{4}", pdb_id):
            raise ToolInputError("pdb_id must be exactly four alphanumeric characters")
        return {"pdb_id": pdb_id}
    if name == "regen_string":
        protein = _require_string(args, "protein", max_length=100)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", protein):
            raise ToolInputError("protein contains unsupported characters")
        species = _require_string(args, "species", max_length=8) if "species" in args else "9606"
        if not re.fullmatch(r"\d{1,8}", species):
            raise ToolInputError("species must be a numeric taxonomy ID")
        return {"protein": protein, "--species": species}
    if name == "regen_chembl":
        result = {"query": _require_string(args, "query", max_length=200)}
        result["--limit"] = str(_bounded_int(args, "limit", 10, 1, 50))
        return result
    if name == "regen_pubchem":
        compound = _require_string(args, "name", max_length=100)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,'()+-]{0,99}", compound):
            raise ToolInputError("name contains unsupported characters")
        return {"name": compound}
    if name == "regen_msa":
        source = _contained_path(
            _require_string(args, "fasta", max_length=1000), must_exist=True
        )
        if not source.is_file():
            raise ToolInputError("fasta must point to an existing regular file")
        if source.stat().st_size > 25 * 1024 * 1024:
            raise ToolInputError("FASTA input exceeds the 25 MiB MCP limit")
        destination = _contained_path(
            _require_string(args, "output", max_length=1000),
            must_exist=False,
            writable=True,
        )
        engine = args.get("engine", "mafft")
        if engine not in {"mafft", "muscle", "clustalo"}:
            raise ToolInputError("engine must be mafft, muscle, or clustalo")
        return {"fasta": str(source), "-o": str(destination), "--engine": engine}
    if name == "regen_rdkit":
        smiles = _require_string(args, "smiles", max_length=10000)
        descriptors = args.get("descriptors", True)
        if not isinstance(descriptors, bool):
            raise ToolInputError("descriptors must be a boolean")
        return {"smiles": smiles, "--descriptors": descriptors}
    if name == "regen_pymol_png":
        raw_structure_arg = _require_string(args, "structure", max_length=1000)
        raw_structure = Path(raw_structure_arg)
        if not raw_structure.is_absolute():
            raw_structure = WORKBENCH_ROOT / raw_structure
        if raw_structure.is_symlink():
            raise ToolInputError("structure must not be a symbolic link")
        structure = _contained_path(raw_structure_arg, must_exist=True)
        if not structure.is_file():
            raise ToolInputError("structure must point to an existing regular file")
        if (
            raw_structure.suffix.lower() not in PYMOL_SAFE_FORMATS
            or structure.suffix.lower() not in PYMOL_SAFE_FORMATS
        ):
            allowed_exts = ", ".join(sorted(PYMOL_SAFE_FORMATS))
            raise ToolInputError(f"structure must use a safe structure format ({allowed_exts})")
        if structure.stat().st_size > 100 * 1024 * 1024:
            raise ToolInputError("structure exceeds the 100 MiB MCP limit")
        raw_output_arg = _require_string(args, "output", max_length=1000)
        raw_output = Path(raw_output_arg)
        if not raw_output.is_absolute():
            raw_output = WORKBENCH_ROOT / raw_output
        if raw_output.is_symlink():
            raise ToolInputError("output must not be a symbolic link")
        output = _contained_path(raw_output_arg, must_exist=False, writable=True)
        if output.suffix.lower() != ".png":
            raise ToolInputError("output must have a .png extension")
        return {"structure": str(structure), "-o": str(output)}
    if name == "regen_fold_route":
        return {"query": _require_string(args, "query", max_length=500)}
    if name in {"regen_dock_vina", "regen_dock_gnina"}:
        result: dict[str, Any] = {}
        for field in ("receptor", "ligand"):
            source = _contained_path(_require_string(args, field, max_length=1000), must_exist=True)
            if not source.is_file() or source.suffix.lower() != ".pdbqt":
                raise ToolInputError(f"{field} must point to an existing .pdbqt file")
            if source.stat().st_size == 0 or source.stat().st_size > 25 * 1024 * 1024:
                raise ToolInputError(f"{field} must be non-empty and no larger than 25 MiB")
            result[field] = str(source)
        output = _contained_path(
            _require_string(args, "output", max_length=1000),
            must_exist=False,
            writable=True,
        )
        output_suffix = ".sdf" if name == "regen_dock_gnina" else ".pdbqt"
        if output.suffix.lower() != output_suffix:
            raise ToolInputError(f"output must have a {output_suffix} extension")
        if output.exists() or not output.parent.is_dir():
            raise ToolInputError(f"output must be a new {output_suffix} file in an existing data directory")
        if output in {Path(result["receptor"]), Path(result["ligand"])}:
            raise ToolInputError("output must not overwrite an input")
        result["-o"] = str(output)
        for axis in "xyz":
            value = _bounded_float(args, f"center_{axis}", -10000, 10000)
            result[f"--center_{axis}"] = str(value)
        for axis in "xyz":
            value = _bounded_float(args, f"size_{axis}", 0.1, 80)
            result[f"--size_{axis}"] = str(value)
        result["--exhaustiveness"] = str(_bounded_int(args, "exhaustiveness", 8, 1, 64))
        result["--num_modes"] = str(_bounded_int(args, "num_modes", 9, 1, 20))
        result["--cpu"] = str(_bounded_int(args, "cpu", 4, 1, 16))
        result["--seed"] = str(_bounded_int(args, "seed", 42, 1, 2147483647))
        if name == "regen_dock_gnina":
            cnn_scoring = args.get("cnn_scoring", "rescore")
            if cnn_scoring not in {"none", "rescore"}:
                raise ToolInputError("cnn_scoring must be none or rescore")
            result["--cnn_scoring"] = cnn_scoring
        return result
    if name == "regen_docking_benchmark":
        source = _contained_path(_require_string(args, "input", max_length=1000), must_exist=True)
        if not source.is_file() or source.suffix.lower() != ".csv":
            raise ToolInputError("input must point to an existing CSV file")
        if source.stat().st_size == 0 or source.stat().st_size > 10 * 1024 * 1024:
            raise ToolInputError("input CSV must be non-empty and no larger than 10 MiB")
        output = _contained_path(_require_string(args, "output", max_length=1000), must_exist=False, writable=True)
        if output.exists() or not output.parent.is_dir() or output in {DATA_DIR.resolve(), (WORKBENCH_ROOT / "data").resolve()}:
            raise ToolInputError("output must be a new report directory with an existing parent under /lab/data")
        direction = args.get("direction", "lower")
        if direction not in {"lower", "higher"}:
            raise ToolInputError("direction must be lower or higher")
        return {"input": str(source), "--direction": direction, "--out": str(output)}
    if name == "regen_verify_dossier":
        source = _contained_path(_require_string(args, "input", max_length=1000), must_exist=True)
        if not source.is_file() or source.suffix.lower() != ".zip":
            raise ToolInputError("input must point to an existing dossier .zip archive")
        if source.stat().st_size == 0 or source.stat().st_size > 100 * 1024 * 1024:
            raise ToolInputError("dossier archive must be non-empty and no larger than 100 MiB")
        values: dict[str, Any] = {"input": str(source), "--json": True}
        if args.get("strict") is not None:
            if not isinstance(args["strict"], bool):
                raise ToolInputError("strict must be a boolean")
            values["--strict"] = args["strict"]
        return values
    if name == "regen_doctor":
        return {}
    raise ToolInputError(f"no argument validator for tool '{name}'")


def _cli_args(name: str, values: dict[str, Any]) -> list[str]:
    command = name.removeprefix("regen_").replace("_", "-")
    flags: list[str] = []
    positionals: list[str] = []
    for key, value in values.items():
        if key.startswith("--"):
            if isinstance(value, bool):
                if value:
                    flags.append(key)
            else:
                flags.extend([key, str(value)])
        elif key.startswith("-"):
            flags.extend([key, str(value)])
        else:
            positionals.append(str(value))
    result = [command, *flags]
    if positionals:
        result.append("--")
        result.extend(positionals)
    return result


_EXPLICIT_SECRET_ENV_NAMES = (
    "NCBI_API_KEY",
    "OPENALEX_API_KEY",
    "EMAIL",
    "OPENALEX_MAILTO",
)
_SENSITIVE_ENV_FRAGMENTS = ("API_KEY", "TOKEN", "SECRET")


def _redact(text: str) -> str:
    if not text:
        return text
    candidates: list[tuple[str, str]] = []
    seen_names: set[str] = set()
    for name in _EXPLICIT_SECRET_ENV_NAMES:
        value = os.environ.get(name, "")
        if value and (name in ("NCBI_API_KEY", "OPENALEX_API_KEY") or len(value) >= 5):
            candidates.append((name, value))
            seen_names.add(name)
    for name, value in sorted(os.environ.items()):
        if name in seen_names or not value or len(value) < 5:
            continue
        upper = name.upper()
        if any(fragment in upper for fragment in _SENSITIVE_ENV_FRAGMENTS):
            candidates.append((name, value))
    candidates.sort(key=lambda item: len(item[1]), reverse=True)
    for name, value in candidates:
        replacement = f"[REDACTED_{name}]"
        text = text.replace(value, replacement)
        encoded = quote(value, safe="")
        if encoded != value:
            text = text.replace(encoded, replacement)
    return text


def _log_mcp_event(
    event: str,
    *,
    request_id: Any = None,
    tool: str | None = None,
    elapsed_s: float | None = None,
    outcome: str,
    detail: str = "",
) -> None:
    parts = [
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        f"event={event}",
        f"outcome={outcome}",
    ]
    if request_id is not None:
        parts.append(f"request_id={request_id}")
    if tool is not None:
        parts.append(f"tool={tool}")
    if elapsed_s is not None:
        parts.append(f"elapsed_s={elapsed_s:.3f}")
    if detail:
        clean = " ".join(_redact(detail).split())
        if len(clean) > 500:
            clean = clean[:500] + "..."
        parts.append(f"detail={clean}")
    print(" ".join(parts), file=sys.stderr, flush=True)


def _bounded_timeout_tail(raw: str | bytes | None) -> str:
    if not raw:
        return ""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    text = _redact(text)
    for prefix in (str(WORKBENCH_ROOT), str(DATA_DIR), str(REGEN_CLI)):
        if prefix:
            text = text.replace(prefix, "<path>")
    text = text.strip()
    if len(text) > 2000:
        text = text[-2000:]
    return text


def run_regen(name: str, args: list[str]) -> str:
    timeout = 960 if name in {"regen_dock_vina", "regen_dock_gnina"} else (
        600 if name in {
            "regen_msa",
            "regen_pymol_png",
            "regen_compound_screen",
            "regen_expression_contrast",
            "regen_docking_benchmark",
            "regen_pipeline",
        }
        else 180
    )
    cmd = [sys.executable, str(REGEN_CLI), *args]
    env = os.environ.copy()
    if subprocess.run is not _STDLIB_SUBPROCESS_RUN:
        try:
            completed = subprocess.run(
                cmd,
                cwd=str(WORKBENCH_ROOT),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            tail = _bounded_timeout_tail(exc.stderr or exc.output)
            detail = f": {tail}" if tail else ""
            raise RegenExecutionError(f"regen command timed out after {timeout}s{detail}") from None
        returncode = completed.returncode
        raw_stdout = completed.stdout or ""
        raw_stderr = completed.stderr or ""
    else:
        proc = subprocess.Popen(
            cmd,
            cwd=str(WORKBENCH_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            start_new_session=(os.name != "nt"),
        )
        try:
            raw_stdout, raw_stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name != "nt":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                proc.kill()
            _, raw_stderr = proc.communicate()
            tail = _bounded_timeout_tail(raw_stderr)
            detail = f": {tail}" if tail else ""
            raise RegenExecutionError(f"regen command timed out after {timeout}s{detail}") from None
        returncode = proc.returncode
    stdout = _redact(raw_stdout)
    stderr = _redact(raw_stderr)
    output = stdout.strip()
    if returncode != 0:
        detail = stderr.strip() or output or f"regen exited with status {returncode}"
        raise RegenExecutionError(f"regen command failed ({returncode}): {detail}")
    if stderr.strip():
        _log_mcp_event("child_stderr", tool=name, outcome="ok", detail=stderr.strip())
    if not output:
        output = "Command completed successfully."
    if len(output) > MAX_OUTPUT_CHARS:
        output = output[:MAX_OUTPUT_CHARS] + "\n[output truncated]"
    return output


def call_tool(name: str, raw_args: Any) -> str:
    global _LAST_PUBMED_CALL
    if name not in TOOL_BY_NAME:
        raise KeyError(name)
    validated = _validate_arguments(name, raw_args)
    if name == "regen_pubmed":
        # A PubMed operation makes both ESearch and ESummary requests. Keep
        # calls at least a second apart to stay polite even without an API key.
        with _PUBMED_RATE_LOCK:
            delay = PUBMED_MIN_INTERVAL_SECONDS - (time.monotonic() - _LAST_PUBMED_CALL)
            if _LAST_PUBMED_CALL and delay > 0:
                time.sleep(delay)
            _LAST_PUBMED_CALL = time.monotonic()
    return run_regen(name, _cli_args(name, validated))


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _tool_error(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "isError": True}


def _list_resources() -> list[dict[str, Any]]:
    """Return the static resource list for resources/list."""
    return [
        {
            "uri": "regen://config/tools.yaml",
            "name": "Workbench capability map",
            "description": (
                "YAML file listing all hardware assumptions, tool capabilities, "
                "fold routing rules, and MCP security policy."
            ),
            "mimeType": "text/yaml",
        },
        {
            "uri": "regen://config/foundation-models.json",
            "name": "Virtual-cell & structural foundation-model catalog",
            "description": (
                "Read-only JSON registry of virtual-cell, spatial, and hosted "
                "structural models with 16 GB VRAM vs hosted routes, license "
                "review gates, required negative controls, and "
                "in_silico_or_synthetic_only boundaries (never executes remote models)."
            ),
            "mimeType": "application/json",
        },
        {
            "uri": "regen://config/virtual-cell-adapters.json",
            "name": "Virtual-cell & hosted provider adapter registry",
            "description": (
                "Read-only JSON mapping linking all foundation-models.json entries "
                "to settlement-007 pure-stdlib request schemas, dry-run fixtures, "
                "env var names, output confinement directories, and opt-in CLI "
                "commands (never executes remote models via MCP)."
            ),
            "mimeType": "application/json",
        },
        {
            "uri": "regen://data/provenance",
            "name": "Provenance receipts",
            "description": (
                "Listing of all provenance receipt JSON files written by regen "
                "tool calls. Read individual receipts by appending the filename, "
                "e.g. regen://data/provenance/<receipt>.json"
            ),
            "mimeType": "application/json",
        },
    ]


def _read_config_resource(uri: str, filename: str, mime_type: str) -> dict[str, Any]:
    path = CONFIG_DIR / filename
    if not path.is_file():
        missing_text = (
            f"# {filename} not found"
            if mime_type == "text/yaml"
            else json.dumps({"error": f"{filename} not found"})
        )
        return {"contents": [{"uri": uri, "text": missing_text, "mimeType": mime_type}]}
    with path.open(encoding="utf-8", errors="replace") as handle:
        text = handle.read(MAX_OUTPUT_CHARS + 1)
    effective_mime = mime_type
    if len(text) > MAX_OUTPUT_CHARS:
        marker = "\n# [truncated]" if mime_type == "text/yaml" else "\n[truncated]"
        text = text[:MAX_OUTPUT_CHARS] + marker
        if mime_type == "application/json":
            effective_mime = "text/plain"
    return {"contents": [{"uri": uri, "text": text, "mimeType": effective_mime}]}


def _read_resource(uri: str) -> dict[str, Any]:
    """Read the content of a known resource URI."""
    config_resources = {
        "regen://config/tools.yaml": ("tools.yaml", "text/yaml"),
        "regen://config/foundation-models.json": ("foundation-models.json", "application/json"),
        "regen://config/virtual-cell-adapters.json": ("virtual-cell-adapters.json", "application/json"),
    }
    if uri in config_resources:
        filename, mime_type = config_resources[uri]
        return _read_config_resource(uri, filename, mime_type)

    if uri == "regen://data/provenance":
        provenance_dir = DATA_DIR / "provenance"
        if not provenance_dir.is_dir():
            return {"contents": [{"uri": uri, "text": "[]", "mimeType": "application/json"}]}
        files = sorted(provenance_dir.glob("*.json"), key=lambda p: p.name, reverse=True)[:100]
        listing = [{"name": f.name, "bytes": f.stat().st_size} for f in files]
        return {"contents": [{"uri": uri, "text": json.dumps(listing, indent=2), "mimeType": "application/json"}]}

    if uri.startswith("regen://data/provenance/") and uri.endswith(".json"):
        filename = uri.removeprefix("regen://data/provenance/")
        # Prevent path traversal: filename must be a plain basename.
        if "/" in filename or "\\" in filename or ".." in filename:
            return {"contents": [{"uri": uri, "text": "invalid filename", "mimeType": "text/plain"}]}
        receipt_path = (DATA_DIR / "provenance" / filename).resolve()
        allowed_root = (DATA_DIR / "provenance").resolve()
        if allowed_root not in receipt_path.parents and receipt_path != allowed_root:
            return {"contents": [{"uri": uri, "text": "path outside provenance directory", "mimeType": "text/plain"}]}
        if not receipt_path.is_file():
            return {"contents": [{"uri": uri, "text": "receipt not found", "mimeType": "text/plain"}]}
        with receipt_path.open(encoding="utf-8", errors="replace") as handle:
            text = handle.read(MAX_OUTPUT_CHARS + 1)
        effective_mime = "application/json"
        if len(text) > MAX_OUTPUT_CHARS:
            text = _redact(text[:MAX_OUTPUT_CHARS]) + "\n[truncated]"
            effective_mime = "text/plain"
        else:
            text = _redact(text)
        return {"contents": [{"uri": uri, "text": text, "mimeType": effective_mime}]}

    return {"contents": [{"uri": uri, "text": f"unknown resource: {uri}", "mimeType": "text/plain"}]}


def handle_message(message: Any, state: dict[str, bool]) -> dict[str, Any] | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, -32600, "Invalid JSON-RPC request")

    method = message.get("method")
    request_id = message.get("id")
    has_id = "id" in message
    if not isinstance(method, str):
        return _error(request_id, -32600, "Invalid JSON-RPC request") if has_id else None
    if has_id and not isinstance(request_id, (str, int)):
        return _error(None, -32600, "Invalid JSON-RPC request id")
    if isinstance(request_id, bool):
        return _error(None, -32600, "Invalid JSON-RPC request id")
    if not has_id and method in {"initialize", "tools/list", "tools/call", "resources/list", "resources/read", "ping"}:
        # JSON-RPC notifications must not trigger an operation with side effects.
        return None
    params = message.get("params", {})
    if not isinstance(params, dict):
        return _error(request_id, -32602, "params must be an object") if has_id else None

    if method == "initialize":
        if not has_id:
            return None
        state["initialize_received"] = True
        requested = params.get("protocolVersion")
        version = (
            requested
            if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS
            else PROTOCOL_VERSION
        )
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": version,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {
                    "name": "regen-workbench",
                    "version": SERVER_VERSION,
                },
                "instructions": (
                    "Use only the exposed, bounded regen tools. Results are research aids, not clinical advice. "
                    "Fetch experimental/AlphaFold DB structures before proposing de novo folds; 16 GB VRAM is a hard local limit. "
                    "Tool calls write data and provenance under /lab/data. "
                    "Read the regen://config/tools.yaml resource to see the full capability map."
                ),
            },
        }

    if method == "notifications/initialized":
        if state.get("initialize_received"):
            state["initialized"] = True
        return None
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}

    if not state.get("initialized"):
        return _error(request_id, -32002, "Server has not received notifications/initialized")
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"resources": _list_resources()}}
    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri.strip() or any(ord(char) < 32 for char in uri):
            return _error(request_id, -32602, "uri must be a non-empty string without control characters")
        try:
            result = _read_resource(uri)
        except (OSError, RuntimeError) as exc:
            # Files can disappear, become unreadable, or contain a symlink loop
            # between validation and reading. Keep the client session alive.
            detail = _redact(str(exc))
            print(f"MCP resource read failed: {type(exc).__name__}: {detail}", file=sys.stderr)
            return _error(request_id, -32603, "Resource could not be read")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in TOOL_BY_NAME:
            return _error(request_id, -32602, f"Unknown tool: {name}")
        started = time.monotonic()
        try:
            text = call_tool(name, params.get("arguments", {}))
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        except ToolInputError as exc:
            result = _tool_error(_redact(str(exc))[:MAX_OUTPUT_CHARS])
        except (RegenExecutionError, subprocess.TimeoutExpired) as exc:
            elapsed = time.monotonic() - started
            _log_mcp_event(
                "tool_error",
                request_id=request_id,
                tool=name,
                elapsed_s=elapsed,
                outcome=type(exc).__name__,
                detail=str(exc),
            )
            result = _tool_error(_redact(str(exc))[:MAX_OUTPUT_CHARS])
        except Exception as exc:  # keep an implementation detail off the wire
            elapsed = time.monotonic() - started
            _log_mcp_event(
                "tool_exception",
                request_id=request_id,
                tool=name,
                elapsed_s=elapsed,
                outcome=type(exc).__name__,
                detail=str(exc),
            )
            result = _tool_error(f"Tool failed: {type(exc).__name__}")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    return _error(request_id, -32601, f"Method not found: {method}") if has_id else None


def serve() -> None:
    state = {"initialized": False}
    while raw_line := sys.stdin.readline(MAX_INPUT_CHARS + 1):
        if len(raw_line) > MAX_INPUT_CHARS:
            # Drain only this oversized message in bounded chunks so the next
            # newline-delimited request can still be processed.
            while not raw_line.endswith("\n"):
                raw_line = sys.stdin.readline(MAX_INPUT_CHARS + 1)
                if not raw_line:
                    break
            response = _error(None, -32600, "MCP message exceeds the maximum size")
        else:
            try:
                message = json.loads(raw_line)
            except (ValueError, RecursionError) as exc:
                detail = exc.msg if isinstance(exc, json.JSONDecodeError) else "Invalid or excessively nested JSON"
                response = _error(None, -32700, f"Parse error: {detail}")
            else:
                response = handle_message(message, state)
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve()
