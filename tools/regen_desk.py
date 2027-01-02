"""Local research orchestration, source intake and bounded RDKit exploration."""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import http.client
import importlib.util
import io
import json
import math
import mimetypes
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import archive_collector as ac
import bioprint_exchange
import frozen_evaluation as fe
import regen
import regen_foundation_models
import regen_talkfold
import regen_virtual_cells
import rerun_check
import research_progress
from regen_cellxgene import CellxGeneError, public_get as cellxgene_public_get, search_collections
from regen_compute import compound_screen, manifest, write_json


def _download_failure(kind):
    """Canonical, bounded user-facing download failure messages for the export/download paths
    and the browser failure matrix. Every message states that nothing was downloaded."""
    messages = {
        "missing-artifact": "Download failed: a selected run snapshot or artifact is missing. Nothing was downloaded.",
        "oversize-artifact": "Download failed: a selected run snapshot or artifact exceeds the bounded export size. Nothing was downloaded.",
        "hash-mismatch": "Download failed: an exported artifact's bytes do not match its recorded SHA-256. Nothing was downloaded.",
    }
    if kind not in messages:
        raise ValueError("Unknown download failure kind")
    return messages[kind]

HOME = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).with_name("desk")
ECTOGENESIS_MODEL_ROOT = Path(os.environ.get("REGEN_ECTOGENESIS_MODELS", "/lab/ectogenesis-models"))
TALKFOLD_ROOT = None
_TALKFOLD_SCAN_LOCK = threading.Lock()
_TALKFOLD_INFLIGHT = {}


def _talkfold_root():
    if TALKFOLD_ROOT is not None:
        return Path(TALKFOLD_ROOT)
    env_root = os.environ.get("REGEN_TALKFOLD_ROOT")
    if env_root:
        return Path(env_root)
    return regen.DATA / "structures" / "talkfold"


def _list_talkfold_runs_coalesced(root: Path, *, area: str | None, repo: str | None):
    key = (str(root), area, repo)
    with _TALKFOLD_SCAN_LOCK:
        slot = _TALKFOLD_INFLIGHT.get(key)
        if slot is None:
            slot = {"event": threading.Event(), "result": None, "error": None}
            _TALKFOLD_INFLIGHT[key] = slot
            leader = True
        else:
            leader = False
    if not leader:
        slot["event"].wait()
        if slot["error"] is not None:
            raise slot["error"]
        return slot["result"]
    try:
        result = regen_talkfold.list_talkfold_runs(root=root, area=area, repo=repo)
        slot["result"] = result
        return result
    except BaseException as exc:
        slot["error"] = exc
        raise
    finally:
        with _TALKFOLD_SCAN_LOCK:
            _TALKFOLD_INFLIGHT.pop(key, None)
        slot["event"].set()
_DEFAULT_URLOPEN = urlopen


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = build_opener(_NoRedirect())
ECTOGENESIS_BUNDLE_KINDS = {
    "reviewed_evidence_map": "Evidence map",
    "developmental_observation_intake": "Developmental observation intake",
    "synthetic_exchange_software_fixture": "Dimensionless exchange simulation",
    "synthetic_exchange_observability_diagnostic": "Dimensionless identifiability report",
    "synthetic_exchange_design_sweep": "Dimensionless cadence/noise design sweep",
    "dimensionless_transport_theory": "Dimensionless two-compartment transport theory",
    "dimensionless_mechanics_theory": "Dimensionless Kelvin–Voigt mechanics theory",
    "dimensionless_transport_numerical_verification": "Dimensionless transport numerical verification",
    "dimensionless_mechanics_numerical_verification": "Dimensionless mechanics numerical verification",
    "dimensionless_transport_parameter_matrix_numerical_verification": "Dimensionless transport parameter matrix",
}
ECTOGENESIS_SWEEP_METRICS = {
    "median_prospective_forecast_rmse": {
        "label": "Forward forecast RMSE", "estimable_count": "prospective_forecast_estimable_replicates"},
    "median_prospective_forecast_baseline_rmse": {
        "label": "Last-reading baseline RMSE", "estimable_count": "prospective_forecast_estimable_replicates"},
    "median_prospective_forecast_coverage_95": {
        "label": "Approx. 95% interval coverage", "estimable_count": "prospective_forecast_interval_available_replicates"},
    "median_prospective_forecast_interval_width_95": {
        "label": "Approx. 95% interval width", "estimable_count": "prospective_forecast_interval_available_replicates"},
    "median_cross_replicate_holdout_fixture_scale_rmse": {
        "label": "Leave-one-seed-out balance residual (not forecast)",
        "estimable_count": "cross_replicate_holdout_estimable_replicates"},
    "median_temporal_holdout_fixture_scale_rmse": {
        "label": "Same-run balance residual (not forecast)",
        "estimable_count": "temporal_holdout_estimable_replicates"},
    "median_design_condition_number": {
        "label": "Balance-regression condition number", "estimable_count": "replicates"},
}
ECTOGENESIS_ARTIFACT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.(?:json|csv|md)")
ECTOGENESIS_BUNDLE_BYTE_LIMIT = 24_000_000
PROVIDERS = {
    "pubmed": ("PubMed", "NCBI_API_KEY", False),
    "europepmc": ("Europe PMC", None, False),
    "openalex": ("OpenAlex", "OPENALEX_API_KEY", False),
    "trials": ("ClinicalTrials.gov", None, False),
    "semantic": ("Semantic Scholar", "SEMANTIC_SCHOLAR_API_KEY", False),
    "core": ("CORE", "CORE_API_KEY", True),
    "brave": ("Brave web / forums", "BRAVE_SEARCH_API_KEY", True),
    "exa": ("Exa web / forums", "EXA_API_KEY", True),
    "cellxgene": ("CZ CELLxGENE Discover", None, False),
}
KINDS = {"search", "compound", "neighbors", "variants", "compare", "conformers", "docking"}
BLUEPRINT_FIELDS = ("title", "area", "query", "question", "who", "what", "where", "when", "why", "how", "falsifier", "desired_changes")
CAMPAIGN_FIELDS = ("title", "target", "species", "tissue", "hypothesis", "endpoint", "falsifier", "evidence_stage", "study_design", "reference_url", "receptor", "structure_notes", "starter_id")
EVIDENCE_STATUS = {"not assessed", "source reports positive signal", "source reports mixed signal", "source reports no signal", "conflicting sources"}
EVIDENCE_FIELDS = ("status", "value", "unit", "comparator", "timepoint", "source_url", "notes")
EVIDENCE_RECORD_FIELDS = ("source_type", "source_title", "source_url", "license", "species", "stage_track",
                          "developmental_interval", "model_system", "comparator", "outcome", "measure",
                          "value", "unit", "independent_unit", "sample_size", "follow_up", "status",
                          "direction", "notes", "dataset_sha256")
DESIGN_RECORD_TYPES = {"question", "dataset_card", "analysis_plan", "rerun_spec"}
RESEARCH_RECORD_TYPES = DESIGN_RECORD_TYPES | set(fe.FROZEN_RECORD_TYPES)
RESEARCH_ACCESS_STATES = {"public_open", "controlled", "request_required", "unavailable", "synthetic_example"}
RESEARCH_HYPOTHESIS_ID = re.compile(r"[a-z0-9][a-z0-9_-]{1,63}")
SHA256_HEX = re.compile(r"[0-9a-f]{64}")
DESK_FETCH_RECEIPT_NAME = re.compile(r"[0-9]{19}_desk-fetch\.json")
DESK_SNAPSHOT_PROVIDER = re.compile(r"[a-z][a-z0-9-]{0,63}")
MAX_RERUN_SPECS = rerun_check.MAX_PLAN_SPECS  # SECRETS-GUARD-IGNORE: constant alias, not a credential
MAX_RERUN_SPEC_ISSUES = 200
MAX_RERUN_SPEC_ISSUE_CHARS = 500


def research_text(value, label, maximum=4000, *, empty=False):
    if not isinstance(value, str) or len(value) > maximum or (not empty and not value.strip()):
        raise ValueError(f"{label} must be {'text' if empty else 'nonempty text'} of at most {maximum} characters")
    return value.strip()


def research_object(value, required, optional, label):
    if not isinstance(value, dict) or set(value) - set(required) - set(optional) or set(required) - set(value):
        raise ValueError(f"{label} must contain exactly its documented fields")
    return value


def research_choice(value, choices, label):
    if not isinstance(value, str) or value not in choices:
        raise ValueError(f"Unknown {label}")
    return value


def _research_string_list(value, label, *, minimum=0, maximum=30, item_max=500):
    if (not isinstance(value, list) or not minimum <= len(value) <= maximum
            or not all(isinstance(item, str) and 1 <= len(item.strip()) <= item_max for item in value)):
        raise ValueError(f"{label} must contain {minimum}-{maximum} text items")
    return [item.strip() for item in value]


def validate_research_content(record_type, content):
    """Validate a method-neutral, non-executable scientific record revision."""
    if not isinstance(content, dict):
        raise ValueError("Research record content must be a JSON object")
    if record_type == "question":
        value = research_object(content, {"question", "scope", "claim_boundary", "hypotheses", "source_refs"}, set(), "Question content")
        for field, limit in (("question", 2000), ("scope", 3000), ("claim_boundary", 3000)):
            value[field] = research_text(value[field], f"Question {field}", limit)
        hypotheses = value["hypotheses"]
        if not isinstance(hypotheses, list) or not 2 <= len(hypotheses) <= 8:
            raise ValueError("Question records need 2-8 competing hypotheses")
        seen = set()
        for hypothesis in hypotheses:
            hypothesis = research_object(hypothesis, {"id", "prediction", "falsifier"}, set(), "Hypothesis")
            identifier = research_text(hypothesis["id"], "Hypothesis ID", 64)
            if not RESEARCH_HYPOTHESIS_ID.fullmatch(identifier) or identifier in seen:
                raise ValueError("Hypothesis IDs must be unique lower-case identifiers")
            seen.add(identifier)
            hypothesis["prediction"] = research_text(hypothesis["prediction"], "Hypothesis prediction", 2000)
            hypothesis["falsifier"] = research_text(hypothesis["falsifier"], "Hypothesis falsifier", 2000)
        source_refs = value["source_refs"]
        if not isinstance(source_refs, list) or len(source_refs) > 50:
            raise ValueError("Question source_refs must be a list of at most 50 citations")
        for source in source_refs:
            source = research_object(source, {"label", "url"}, set(), "Question source reference")
            source["label"] = research_text(source["label"], "Source label", 500)
            source["url"] = research_text(source["url"], "Source URL", 3000)
            if not public_url(source["url"]):
                raise ValueError("Question citations must use a valid http(s) URL")
        return value

    if record_type == "dataset_card":
        required = {"citation", "source_url", "access_status", "license", "scope", "species_or_model",
                    "stage_or_interval", "data_granularity", "files",
                    "unit_hierarchy", "independent_unit_level", "observed_quantities", "groups",
                    "missingness", "exclusions"}
        value = research_object(content, required, set(), "Dataset-card content")
        for field, limit in (("citation", 2000), ("source_url", 3000), ("license", 200),
                             ("scope", 3000), ("species_or_model", 500), ("stage_or_interval", 500),
                             ("independent_unit_level", 300),
                             ("missingness", 3000), ("exclusions", 3000)):
            value[field] = research_text(value[field], f"Dataset {field}", limit,
                                         empty=field in {"source_url", "license", "species_or_model",
                                                         "stage_or_interval", "missingness", "exclusions"})
        if value["source_url"] and not public_url(value["source_url"]):
            raise ValueError("Dataset source_url must be a valid http(s) URL")
        research_choice(value["access_status"], RESEARCH_ACCESS_STATES, "dataset access status")
        research_choice(value["data_granularity"], {"individual_level", "summary_only", "mixed", "unknown"},
                        "dataset data granularity")
        files = value["files"]
        if not isinstance(files, list) or not 1 <= len(files) <= 50:
            raise ValueError("Dataset cards need 1-50 exact source files")
        filenames = set()
        for item in files:
            item = research_object(item, {"path", "format", "sha256", "rows"}, set(), "Dataset file")
            path = research_text(item["path"], "Dataset file path", 500)
            parts = path.replace("\\", "/").split("/")
            if (path.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", path)
                    or any(part in {"", ".", ".."} for part in parts)):
                raise ValueError("Dataset file paths must be nonempty relative paths without dot segments")
            if path in filenames:
                raise ValueError("Dataset file paths must be unique")
            filenames.add(path)
            item["path"] = path
            item["format"] = research_text(item["format"], "Dataset file format", 80)
            digest = item["sha256"]
            if digest is not None and (not isinstance(digest, str) or not SHA256_HEX.fullmatch(digest)):
                raise ValueError("Dataset file sha256 must be 64 lower-case hexadecimal characters or null")
            rows = item["rows"]
            if rows is not None and (isinstance(rows, bool) or not isinstance(rows, int) or not 0 <= rows <= 1_000_000_000_000):
                raise ValueError("Dataset file rows must be an integer from zero through one trillion or null")
        hierarchy = value["unit_hierarchy"]
        if not isinstance(hierarchy, list) or len(hierarchy) > 20:
            raise ValueError("Dataset unit_hierarchy must contain at most 20 levels")
        level_names = set()
        for level in hierarchy:
            level = research_object(level, {"level", "kind", "source_field", "identity_status"}, set(), "Unit hierarchy level")
            level["level"] = research_text(level["level"], "Unit level", 200)
            if level["level"] in level_names:
                raise ValueError("Unit hierarchy level names must be unique")
            level_names.add(level["level"])
            level["kind"] = research_text(level["kind"], "Unit kind", 200)
            level["source_field"] = research_text(level["source_field"], "Unit source field", 200, empty=True)
            research_choice(level["identity_status"], {"reported", "not_reported", "unclear"},
                            "unit identity_status")
        value["independent_unit_level"] = research_text(value["independent_unit_level"], "Independent-unit level", 300)
        if value["independent_unit_level"] != "not_reported" and value["independent_unit_level"] not in level_names:
            raise ValueError("independent_unit_level must name a declared hierarchy level or be not_reported")
        quantities = value["observed_quantities"]
        if not isinstance(quantities, list) or len(quantities) > 100:
            raise ValueError("observed_quantities must contain at most 100 endpoints")
        for quantity in quantities:
            quantity = research_object(quantity, {"endpoint", "unit", "measurement_role", "calibration_status"}, set(), "Observed quantity")
            for field, limit in (("endpoint", 500), ("unit", 120), ("measurement_role", 200)):
                quantity[field] = research_text(quantity[field], f"Observed quantity {field}", limit)
            research_choice(quantity["calibration_status"],
                            {"documented", "not_documented", "not_applicable", "not_reported"},
                            "quantity calibration_status")
        groups = value["groups"]
        if not isinstance(groups, list) or len(groups) > 50:
            raise ValueError("Dataset groups must contain at most 50 definitions")
        for group in groups:
            group = research_object(group, {"label", "source_fields", "role"}, set(), "Dataset group")
            group["label"] = research_text(group["label"], "Group label", 200)
            group["source_fields"] = _research_string_list(group["source_fields"], "Group source_fields", minimum=1, maximum=20, item_max=200)
            group["role"] = research_text(group["role"], "Group role", 500)
        return value

    if record_type == "analysis_plan":
        required = {"question_revision_id", "dataset_revision_ids", "estimand", "primary_outcome",
                    "alternatives", "baseline", "split", "uncertainty", "missingness_rule",
                    "confounding", "falsification_rule", "ambiguity_rule", "analysis_status"}
        value = research_object(content, required, set(), "Analysis-plan content")
        value["question_revision_id"] = research_text(value["question_revision_id"], "Question revision ID", 64)
        datasets = value["dataset_revision_ids"]
        if (not isinstance(datasets, list) or not 1 <= len(datasets) <= 20
                or not all(isinstance(item, str) and 1 <= len(item) <= 64 for item in datasets)
                or len(set(datasets)) != len(datasets)):
            raise ValueError("Analysis plans need 1-20 unique dataset-card revision IDs")
        for field, limit in (("estimand", 2000), ("baseline", 2000), ("split", 2000),
                             ("uncertainty", 2000), ("missingness_rule", 2000),
                             ("confounding", 2000), ("falsification_rule", 2000),
                             ("ambiguity_rule", 2000)):
            value[field] = research_text(value[field], f"Analysis plan {field}", limit)
        outcome = research_object(value["primary_outcome"], {"endpoint", "unit", "timepoint", "comparator", "independent_unit"}, set(), "Primary outcome")
        for field in outcome:
            outcome[field] = research_text(outcome[field], f"Primary outcome {field}", 500)
        alternatives = value["alternatives"]
        if not isinstance(alternatives, list) or not 2 <= len(alternatives) <= 8:
            raise ValueError("Analysis plans need predictions for at least two alternatives")
        hypothesis_ids = set()
        for alternative in alternatives:
            alternative = research_object(alternative, {"hypothesis_id", "prediction"}, set(), "Plan alternative")
            hypothesis_id = research_text(alternative["hypothesis_id"], "Plan hypothesis ID", 64)
            if hypothesis_id in hypothesis_ids:
                raise ValueError("Plan hypothesis references must be unique")
            hypothesis_ids.add(hypothesis_id)
            alternative["prediction"] = research_text(alternative["prediction"], "Alternative prediction", 2000)
        research_choice(value["analysis_status"], {"exploratory", "proposed_confirmatory"},
                        "analysis status")
        return value

    if record_type == "rerun_spec":
        try:
            rerun_check.validate_record_spec(content)
        except rerun_check.RerunError as exc:
            raise ValueError(f"Rerun spec is invalid: {exc}") from exc
        return copy.deepcopy(content)

    raise ValueError("Unknown research record type")


def dataset_qualification_gaps(content):
    gaps = []
    if not content["species_or_model"].strip():
        gaps.append("Species or model is not specified.")
    if not content["stage_or_interval"].strip():
        gaps.append("Developmental or experimental interval is not specified.")
    if content["data_granularity"] in {"summary_only", "mixed", "unknown"}:
        gaps.append("Individual-record availability is not established for every source file.")
    if content["access_status"] != "public_open":
        gaps.append("Public file access is not established.")
    if any(item["sha256"] is None for item in content["files"]):
        gaps.append("At least one exact source-file SHA-256 is missing.")
    if content["independent_unit_level"] == "not_reported" or not any(
            item["level"] == content["independent_unit_level"] and item["identity_status"] == "reported"
            for item in content["unit_hierarchy"]):
        gaps.append("An identified independent-unit level is not recorded.")
    if not content["observed_quantities"]:
        gaps.append("No observed endpoint and reported unit are recorded.")
    if any(item["calibration_status"] in {"not_documented", "not_reported"}
           for item in content["observed_quantities"]):
        gaps.append("Calibration status is missing for at least one endpoint.")
    if not content["groups"]:
        gaps.append("No source-defined comparison groups are recorded.")
    if any(item["rows"] is None for item in content["files"]):
        gaps.append("At least one file row count is not recorded.")
    if not content["missingness"]:
        gaps.append("Missingness has not been described.")
    if not content["exclusions"]:
        gaps.append("Exclusions have not been described.")
    return gaps


def research_record_hash(record_type, title, content):
    """Canonical revision hash; defined once in frozen_evaluation so the standalone verifier can match it."""
    return fe.record_hash(record_type, title, content)


_EXPERIMENT_MANIFEST_TOOLS = None


def experiment_manifest_tools():
    """Load the shared experiment validator once without repeated exec_module."""
    global _EXPERIMENT_MANIFEST_TOOLS
    if _EXPERIMENT_MANIFEST_TOOLS is None:
        try:
            import validate_experiment_manifest as validator_module
        except ImportError:
            path = HOME / "tools" / "validate_experiment_manifest.py"
            spec = importlib.util.spec_from_file_location("regen_experiment_manifest_validator", path)
            if spec is None or spec.loader is None:
                raise RuntimeError("Shared experiment manifest validator is unavailable")
            validator_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(validator_module)
        _EXPERIMENT_MANIFEST_TOOLS = validator_module
    return _EXPERIMENT_MANIFEST_TOOLS


def text_field(data, key, default="", maximum=4000):
    value = data.get(key, default)
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError(f"{key} must be text of at most {maximum} characters")
    return value.strip()


def bounded_int(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"Expected an integer from {low} to {high}")
    return value


def bounded_number(value, low, high, label):
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite number from {low} to {high}")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a finite number from {low} to {high}") from None
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{label} must be a finite number from {low} to {high}")
    return result


def campaign_structure_path(value, label):
    raw = Path(value)
    if not raw.is_absolute():
        raw = regen.ROOT / raw
    try:
        path = raw.resolve(strict=True)
        structures = (regen.DATA / "structures").resolve(strict=True)
    except OSError:
        raise ValueError(f"{label} must exist under data/structures") from None
    if path == structures or structures not in path.parents or not path.is_file():
        raise ValueError(f"{label} must be a regular file under data/structures")
    if path.suffix.lower() != ".pdbqt" or path.stat().st_size > 25 * 1024 * 1024:
        raise ValueError(f"{label} must be a .pdbqt file no larger than 25 MiB")
    return path


def evaluation_receipt_path(value):
    """Resolve a receipt to a regular .json file under an allowed root, never through a symlink."""
    raw_input = Path(value)
    candidates = []
    if raw_input.is_absolute():
        candidates.append(raw_input)
    else:
        if raw_input.parts and raw_input.parts[0] == "studies":
            candidates.append(HOME / raw_input)
        candidates.append(regen.ROOT / raw_input)
    allowed_roots = (regen.DATA, HOME / "studies", regen.ROOT / "projects")
    for candidate in candidates:
        raw = Path(os.path.abspath(candidate))
        for root in allowed_roots:
            root = Path(os.path.abspath(root))
            try:
                relative = raw.relative_to(root)
            except ValueError:
                continue
            if not relative.parts or ".." in relative.parts:
                continue
            current = root
            for part in relative.parts:
                current = current / part
                if current.is_symlink():
                    raise ValueError("A receipt path must not pass through a symbolic link")
            try:
                resolved, resolved_root = current.resolve(strict=True), root.resolve(strict=True)
            except OSError:
                raise ValueError("The receipt does not exist") from None
            if resolved_root not in resolved.parents or not resolved.is_file():
                raise ValueError("The receipt must be a regular file inside an allowed directory")
            if resolved.suffix.lower() != ".json":
                raise ValueError("The receipt must be a .json file")
            return resolved
    raise ValueError("A receipt must be a .json file under data/, studies/ or projects/")


def read_receipt_bytes(path):
    """One bounded read: the hash, the parse and the stored size all describe the same bytes."""
    with path.open("rb") as stream:
        raw = stream.read(fe.MAX_RECEIPT_BYTES + 1)
    if not raw or len(raw) > fe.MAX_RECEIPT_BYTES:
        raise ValueError(f"A receipt must be between 1 byte and {fe.MAX_RECEIPT_BYTES} bytes")
    return raw


def public_url(value):
    if not isinstance(value, str) or len(value) > 3000:
        return ""
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme in {"https", "http"} and parsed.hostname and not parsed.username and not parsed.password else ""
    except ValueError:
        return ""


def redact(value):
    encoded = json.dumps(value, ensure_ascii=True, allow_nan=False)
    for name, secret in os.environ.items():
        if name in {"EMAIL", "OPENALEX_MAILTO"} or any(word in name for word in ("API_KEY", "TOKEN", "SECRET")):
            if len(secret) >= 5:
                encoded = encoded.replace(json.dumps(secret)[1:-1], "[redacted]")
                encoded = encoded.replace(quote(secret, safe=""), "[redacted]")
    return json.loads(encoded)


def _log_event(event, **fields):
    entry = {"ts": regen.now(), "event": event}
    for key, value in fields.items():
        if value is not None:
            entry[key] = value
    try:
        safe = redact(entry)
    except Exception:
        safe = {"ts": regen.now(), "event": event, "detail": "log serialization failed"}
    try:
        sys.stderr.write(json.dumps(safe, ensure_ascii=True, separators=(",", ":"), allow_nan=False) + "\n")
        sys.stderr.flush()
    except OSError:
        pass


def _safe_read_run_json(runs_root, run_dir_name):
    try:
        raw = ac.read_regular_file(runs_root, f"{run_dir_name}/run.json", limit=16 * 1024 * 1024)
        record = json.loads(raw.decode("utf-8"))
        if not isinstance(record, dict):
            raise ValueError("run.json must contain a JSON object")
        return record
    except (ac.SourceRefused, OSError, UnicodeDecodeError, ValueError, json.JSONDecodeError) as exc:
        _log_event("run_json_skipped", run_id=run_dir_name, error_type=type(exc).__name__)
        return None


def workbench_revision():
    """Return the checked-out revision, or an explicit unknown marker.

    A relocated archive must not claim a revision it cannot support, so a missing
    or dirty working tree is reported rather than silently omitted.
    """
    try:
        result = subprocess.run(["git", "-C", str(HOME), "rev-parse", "HEAD"],
                                capture_output=True, text=True, timeout=10, check=False)
        status = subprocess.run(["git", "-C", str(HOME), "status", "--porcelain"],
                                capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return {"revision": "unknown", "detail": "git is unavailable in this environment"}
    if result.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", result.stdout.strip()):
        return {"revision": "unknown", "detail": "the workbench directory is not a readable git checkout"}
    dirty = bool(status.stdout.strip()) if status.returncode == 0 else None
    return {"revision": result.stdout.strip(),
            "uncommitted_changes": dirty,
            "detail": "a dirty working tree means the recorded revision does not describe the exact code that ran"
            if dirty else "clean working tree at export time"}


def reproduction_plan(dossier, index, *, rerun_specs=None, rerun_spec_issues=None):
    """Describe what rerunning this dossier's analyses would require.

    The plan is a machine-readable record for a reviewer, not an executable script.
    Verifying the archive and rerunning its analyses are separate statuses.
    """
    inputs = [{"archive_path": row["path"], "sha256": row["sha256"], "bytes": row["bytes"]}
              for row in index
              if row.get("selected_research_artifact") or row.get("rerun_artifact")]
    runs = [{"id": run.get("id"), "kind": run.get("kind"), "status": run.get("status"),
             "submission_snapshot_valid": bool(run.get("submission_sha256_valid"))}
            for run in dossier.get("runs", [])]
    linked = dossier.get("linked_research") or {}
    return {
        "schema_version": 1,
        "generated_utc": regen.now(),
        "workbench_revision": workbench_revision(),
        "python_version": sys.version.split()[0],
        "platform": sys.platform,
        "declared_dependencies": {
            "verification": ["python>=3.10 standard library only",
                             "tools/verify_dossier.py with tools/frozen_evaluation.py beside it for research-lineage checks and tools/rerun_check.py beside it for declared rerun-spec validation"],
            "rerun": ["python>=3.10", "jsonschema (experiment-manifest validation)", "PyYAML (tool configuration)",
                      "network access and provider credentials for any search run",
                      "the sibling method repositories that produced each linked output"],
        },
        "commands": {
            "verify_archive": "python tools/verify_dossier.py <archive.zip> --strict",
            "validate_linked_experiment": "python tools/validate_experiment_manifest.py <experiment.json>",
            "rerun_dossier": "python tools/rerun_check.py --dossier <archive.zip> --producer-root <dir> --out <new report.json>",
            "rerun_note": "Search and analysis runs are reproduced in the repository that owns each method, "
                          "using the submission snapshot archived under runs/<run-id>/submission.json.",
        },
        "inputs": inputs,
        "rerun_specs": list(rerun_specs or []),
        "rerun_spec_issues": list(rerun_spec_issues or []),
        "expected_outputs": [
            {"archive_path": "dossier.json", "description": "campaign, record and run state at export time"},
            {"archive_path": "research_records.json", "description": "immutable research-design revisions"},
            {"archive_path": "research_dossier.md", "description": "reviewer-facing dossier narrative"},
        ],
        "runs": runs,
        "linked_experiment_ids": [item.get("experiment_id") for item in linked.get("experiments", [])],
        "linked_model_bundle_ids": [item.get("bundle_id") for item in linked.get("model_bundles", [])],
        "limits": [
            "This plan lists requirements; it does not contain the source data, credentials or sibling "
            "repositories needed for a rerun.",
            "A verified archive is not a reproduced analysis, and neither establishes scientific review.",
            "Network-dependent search runs cannot be reproduced byte for byte; their archived submission "
            "snapshot records exactly what was requested.",
            "Rerun specs are user-declared metadata; archived input and receipt bytes under rerun/ are "
            "SHA-256 checked, the producer source is not in the archive, the plan executes nothing, and "
            "a rerun is not scientific review.",
        ],
    }


def _validate_observation_source_file_csv(path, summary):
    """Check that the receipt-bound file-level checks agree with the displayed summary."""
    expected_fields = ["artifact_id", "relative_path", "declared_sha256", "observed_sha256",
                       "verification_status", "bytes_hashed", "note"]
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != expected_fields:
            raise ValueError
        rows = list(reader)
    if len(rows) != summary["n_artifacts"]:
        raise ValueError

    artifact_ids = set()
    path_count = 0
    bytes_hashed = 0
    statuses = {"not_requested", "not_provided", "hash_not_declared", "symlink_rejected",
                "file_limit_exceeded", "total_limit_exceeded", "changed_during_hash",
                "verified", "mismatch", "unavailable"}
    for row in rows:
        if set(row) != set(expected_fields) or not all(isinstance(value, str) for value in row.values()):
            raise ValueError
        artifact_id = row["artifact_id"]
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,95}", artifact_id)
                or artifact_id in artifact_ids):
            raise ValueError
        artifact_ids.add(artifact_id)

        relative_path = row["relative_path"]
        if relative_path:
            components = relative_path.split("/")
            if (len(relative_path) > 500 or relative_path.startswith("/") or "\\" in relative_path
                    or re.match(r"^[A-Za-z]:", relative_path)
                    or any(part in {"", ".", ".."} or ":" in part for part in components)
                    or any(ord(character) < 32 for character in relative_path)):
                raise ValueError
            path_count += 1

        declared = row["declared_sha256"]
        observed = row["observed_sha256"]
        if declared and not re.fullmatch(r"[0-9a-f]{64}", declared):
            raise ValueError
        if observed and not re.fullmatch(r"[0-9a-f]{64}", observed):
            raise ValueError
        status = row["verification_status"]
        if status not in statuses:
            raise ValueError
        if (status == "not_provided" and relative_path
                or status == "hash_not_declared" and (not relative_path or declared)
                or status not in {"not_requested", "not_provided"} and not relative_path
                or status in {"symlink_rejected", "file_limit_exceeded", "total_limit_exceeded",
                              "changed_during_hash", "verified", "mismatch", "unavailable"}
                and not declared):
            raise ValueError
        if status in {"verified", "mismatch"}:
            if not declared or not observed or (status == "verified") != (declared == observed):
                raise ValueError
        elif observed:
            raise ValueError

        if (not re.fullmatch(r"(?:0|[1-9][0-9]{0,9})", row["bytes_hashed"])
                or int(row["bytes_hashed"]) > 1_000_000_000
                or len(row["note"]) > 2_000
                or any(ord(character) < 32 for character in row["note"])):
            raise ValueError
        bytes_hashed += int(row["bytes_hashed"])

    verified = sum(row["verification_status"] == "verified" for row in rows)
    mismatched = sum(row["verification_status"] == "mismatch" for row in rows)
    not_checked = len(rows) - verified - mismatched
    if (path_count != summary["n_paths_declared"] or bytes_hashed != summary["bytes_hashed"]
            or verified != summary["n_verified"] or mismatched != summary["n_mismatched"]
            or not_checked != summary["n_not_checked"] or bytes_hashed > 2_000_000_000):
        raise ValueError
    if summary["status"] == "not_requested":
        if (summary["source_root_configured"]
                or any(row["verification_status"] != "not_requested" for row in rows)):
            raise ValueError
    elif (not summary["source_root_configured"]
          or any(row["verification_status"] == "not_requested" for row in rows)):
        raise ValueError


def _evidence_interval_components(record):
    components = record.get("interval_components", [])
    if not isinstance(components, list) or len(components) > 16:
        raise ValueError
    parsed = {}
    for component in components:
        if not isinstance(component, dict) or set(component) != {"axis", "unit", "minimum", "maximum"}:
            raise ValueError
        axis, unit = component["axis"], component["unit"]
        minimum, maximum = component["minimum"], component["maximum"]
        if (not isinstance(axis, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", axis)
                or axis in parsed or not isinstance(unit, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,63}", unit)
                or isinstance(minimum, bool) or not isinstance(minimum, (int, float))
                or isinstance(maximum, bool) or not isinstance(maximum, (int, float))):
            raise ValueError
        try:
            if (not math.isfinite(float(minimum)) or not math.isfinite(float(maximum))
                    or minimum > maximum):
                raise ValueError
        except OverflowError as exc:
            raise ValueError from exc
        parsed[axis] = {"axis": axis, "unit": unit, "minimum": minimum, "maximum": maximum}
    return parsed


def _reviewed_evidence_interval_rows(detail):
    sources, claims, requirements = (detail.get("sources"), detail.get("claims"),
                                     detail.get("requirements"))
    if any(not isinstance(items, list) or not 1 <= len(items) <= 500
           for items in (sources, claims, requirements)):
        raise ValueError
    identifier_pattern = r"[a-z0-9][a-z0-9_-]{1,95}"
    requirement_ids = set()
    for requirement in requirements:
        if (not isinstance(requirement, dict) or not isinstance(requirement.get("id"), str)
                or not re.fullmatch(identifier_pattern, requirement["id"])
                or requirement["id"] in requirement_ids):
            raise ValueError
        requirement_ids.add(requirement["id"])
    source_map = {}
    source_intervals = {}
    for source in sources:
        if (not isinstance(source, dict) or not isinstance(source.get("id"), str)
                or not re.fullmatch(identifier_pattern, source["id"])
                or source["id"] in source_map):
            raise ValueError
        source_map[source["id"]] = source
        source_intervals[source["id"]] = _evidence_interval_components(source)
    rows = []
    claim_ids = set()
    for claim in claims:
        if (not isinstance(claim, dict) or not isinstance(claim.get("id"), str)
                or not re.fullmatch(identifier_pattern, claim["id"])
                or claim["id"] in claim_ids
                or not isinstance(claim.get("text"), str) or len(claim["text"]) > 4_000):
            raise ValueError
        claim_ids.add(claim["id"])
        source_ids = claim.get("source_ids")
        if (not isinstance(source_ids, list) or len(source_ids) != len(set(source_ids))
                or any(not isinstance(source_id, str) or source_id not in source_map for source_id in source_ids)):
            raise ValueError
        claim_intervals = _evidence_interval_components(claim)
        if claim_intervals and not source_ids:
            raise ValueError
        for source_id in source_ids:
            known = source_intervals[source_id]
            if known and not claim_intervals:
                raise ValueError
            for axis, interval in claim_intervals.items():
                source_interval = known.get(axis)
                if (source_interval is None or interval["unit"] != source_interval["unit"]
                        or interval["minimum"] < source_interval["minimum"]
                        or interval["maximum"] > source_interval["maximum"]):
                    raise ValueError
        for interval in claim_intervals.values():
            rows.append({"claim_id": claim["id"], "claim": claim["text"][:300],
                         "source_ids": ";".join(source_ids), **interval})
    return rows


def _reviewed_evidence_transition_rows(detail):
    """Check source, stage and same-unit bindings before exposing transition claims."""
    transitions = detail.get("transitions", [])
    sources, claims, stages = (detail.get("sources"), detail.get("claims"), detail.get("stages"))
    if (not isinstance(transitions, list) or len(transitions) > 500
            or not isinstance(sources, list) or not 1 <= len(sources) <= 500
            or not isinstance(claims, list) or not 1 <= len(claims) <= 500
            or not isinstance(stages, list) or not 1 <= len(stages) <= 500):
        raise ValueError
    identifier_pattern = r"[a-z0-9][a-z0-9_-]{1,95}"
    stage_map = {}
    for stage in stages:
        if (not isinstance(stage, dict) or not isinstance(stage.get("id"), str)
                or not re.fullmatch(identifier_pattern, stage["id"])
                or stage["id"] in stage_map or not isinstance(stage.get("label"), str)
                or not stage["label"] or len(stage["label"]) > 4_000):
            raise ValueError
        stage_map[stage["id"]] = stage
    source_map = {}
    for source in sources:
        if (not isinstance(source, dict) or not isinstance(source.get("id"), str)
                or not re.fullmatch(identifier_pattern, source["id"])
                or source["id"] in source_map):
            raise ValueError
        source_map[source["id"]] = source
        if (not isinstance(source.get("species"), str) or not source["species"]
                or not isinstance(source.get("kind"), str)
                or not isinstance(source.get("stage_ids"), list)
                or any(not isinstance(value, str) or value not in stage_map for value in source["stage_ids"])
                or len(set(source["stage_ids"])) != len(source["stage_ids"])):
            raise ValueError
    claim_map = {}
    for claim in claims:
        if (not isinstance(claim, dict) or not isinstance(claim.get("id"), str)
                or not re.fullmatch(identifier_pattern, claim["id"])
                or claim["id"] in claim_map):
            raise ValueError
        claim_map[claim["id"]] = claim
        if (not isinstance(claim.get("species"), str) or not isinstance(claim.get("status"), str)
                or not isinstance(claim.get("stage_ids"), list)
                or any(not isinstance(value, str) or value not in stage_map for value in claim["stage_ids"])
                or len(set(claim["stage_ids"])) != len(claim["stage_ids"])):
            raise ValueError
        linked = claim.get("source_ids")
        if (not isinstance(linked, list) or any(not isinstance(value, str) or value not in source_map for value in linked)
                or len(set(linked)) != len(linked)):
            raise ValueError
    rows = []
    transition_ids = set()
    unit_pattern = r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}"
    allowed_states = {"demonstrated", "contradicted", "not_reported"}
    for transition in transitions:
        if (not isinstance(transition, dict) or not isinstance(transition.get("id"), str)
                or not re.fullmatch(identifier_pattern, transition["id"])
                or transition["id"] in transition_ids):
            raise ValueError
        transition_ids.add(transition["id"])
        from_id, to_id = transition.get("from_stage_id"), transition.get("to_stage_id")
        if (not isinstance(from_id, str) or from_id not in stage_map
                or not isinstance(to_id, str) or to_id not in stage_map or from_id == to_id):
            raise ValueError
        for field in ("species", "required_observation", "boundary"):
            if not isinstance(transition.get(field), str) or not transition[field] or len(transition[field]) > 4_000:
                raise ValueError
        continuity = transition.get("continuity_state")
        if not isinstance(continuity, str) or continuity not in allowed_states:
            raise ValueError

        def checked_references(field, allowed):
            values = transition.get(field)
            if (not isinstance(values, list) or len(values) > 500
                    or any(not isinstance(value, str) or value not in allowed for value in values)
                    or len(set(values)) != len(values)):
                raise ValueError
            return values

        source_ids = checked_references("source_ids", source_map)
        claim_ids = checked_references("claim_ids", claim_map)
        unit_values = transition.get("unit_ids")
        if (not isinstance(unit_values, list) or len(unit_values) > 1000
                or any(not isinstance(value, str) or not re.fullmatch(unit_pattern, value) for value in unit_values)
                or len(set(unit_values)) != len(unit_values)):
            raise ValueError
        locations = transition.get("source_locations")
        if not isinstance(locations, list) or len(locations) > 50:
            raise ValueError
        located = set()
        location_map = {}
        for location in locations:
            if (not isinstance(location, dict) or set(location) != {"source_id", "locator"}
                    or not isinstance(location.get("source_id"), str)
                    or location["source_id"] not in source_map or location["source_id"] in located
                    or not isinstance(location.get("locator"), str) or not location["locator"].strip()
                    or len(location["locator"]) > 4_000):
                raise ValueError
            located.add(location["source_id"])
            location_map[location["source_id"]] = location["locator"]
        if located != set(source_ids):
            raise ValueError

        linked_sources = set()
        linked_unit_sets = []
        for claim_id in claim_ids:
            claim = claim_map[claim_id]
            if (claim["species"] != transition["species"]
                    or {from_id, to_id} - set(claim["stage_ids"])):
                raise ValueError
            linked_sources.update(claim["source_ids"])
            claim_units = claim.get("unit_ids", [])
            if (not isinstance(claim_units, list) or len(claim_units) > 1000
                    or any(not isinstance(value, str) or not re.fullmatch(unit_pattern, value) for value in claim_units)
                    or len(set(claim_units)) != len(claim_units)):
                raise ValueError
            linked_unit_sets.append(set(claim_units))
        if linked_sources != set(source_ids):
            raise ValueError
        for source_id in source_ids:
            source = source_map[source_id]
            if (source["species"] != transition["species"]
                    or {from_id, to_id} - set(source["stage_ids"])):
                raise ValueError
        if unit_values:
            if not linked_unit_sets or not set(unit_values) <= set.intersection(*linked_unit_sets):
                raise ValueError
        elif continuity != "not_reported":
            raise ValueError
        if continuity in {"demonstrated", "contradicted"}:
            if (not source_ids or not claim_ids
                    or any(source_map[value]["kind"] not in {"peer_reviewed_animal", "peer_reviewed_human_invitro"}
                           for value in source_ids)
                    or any(claim_map[value]["status"] != "source_reported" for value in claim_ids)):
                raise ValueError
        rows.append({"transition_id": transition["id"],
                     "from_stage": stage_map[from_id]["label"], "to_stage": stage_map[to_id]["label"],
                     "species": transition["species"], "continuity_state": continuity,
                     "unit_ids": ";".join(unit_values), "source_ids": ";".join(source_ids),
                     "source_locations": "; ".join(f"{key}: {value}" for key, value in location_map.items()),
                     "required_observation": transition["required_observation"],
                     "boundary": transition["boundary"]})
    return rows


def ectogenesis_artifact_bundle(path):
    """Summarize a receipt-bound sibling bundle without changing its files."""
    stage = "receipt_missing_or_unreadable"
    try:
        if path.is_symlink() or not path.is_dir():
            return None
        base = path.resolve(strict=True)
        root = path.parent.resolve(strict=True)
        if base.parent != root:
            return None
        receipt_path = base / "receipt.json"
        if receipt_path.is_symlink() or not receipt_path.is_file() or receipt_path.stat().st_size > 512_000:
            raise ValueError
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        stage = "receipt_schema_invalid"
        if (not isinstance(receipt, dict) or receipt.get("schema_version") != 1
                or isinstance(receipt.get("schema_version"), bool)):
            raise ValueError
        if any(not isinstance(receipt.get(field), str) or len(receipt[field]) > 128
               for field in ("package_version", "python_version")):
            raise ValueError
        kind = receipt.get("bundle_kind")
        if kind not in ECTOGENESIS_BUNDLE_KINDS:
            return None
        if not isinstance(receipt.get("input_sha256"), str) or not re.fullmatch(
                r"[0-9a-f]{64}", receipt["input_sha256"]):
            raise ValueError
        implementation = receipt.get("implementation_sha256")
        if not isinstance(implementation, dict) or not 1 <= len(implementation) <= 64:
            raise ValueError
        if any(not isinstance(name, str)
               or not re.fullmatch(r"(?:src/wombmodels/[A-Za-z0-9_.-]+\.py|schemas/[A-Za-z0-9_.-]+\.json|pyproject\.toml)", name)
               or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
               for name, digest in implementation.items()):
            raise ValueError
        if not isinstance(receipt.get("metadata"), dict):
            raise ValueError
        input_file = {"reviewed_evidence_map": "input_ledger.json",
                      "developmental_observation_intake": "input_dataset.json",
                      "synthetic_exchange_software_fixture": "input_config.json",
                      "synthetic_exchange_observability_diagnostic": "source_manifest.json",
                      "synthetic_exchange_design_sweep": "input_config.json",
                      "dimensionless_transport_theory": "input_config.json",
                      "dimensionless_mechanics_theory": "input_config.json",
                      "dimensionless_transport_numerical_verification": "input_config.json",
                      "dimensionless_mechanics_numerical_verification": "input_config.json",
                      "dimensionless_transport_parameter_matrix_numerical_verification": "input_config.json"}[kind]
        outputs = receipt.get("outputs")
        if (not isinstance(outputs, dict) or not 1 <= len(outputs) <= 12
                or input_file not in outputs):
            raise ValueError
        input_contract = outputs[input_file]
        if not isinstance(input_contract, dict) or input_contract.get("sha256") != receipt["input_sha256"]:
            raise ValueError
        bundle_bytes = 0
        stage = "output_hash_or_size_mismatch"
        for filename, contract in outputs.items():
            if not isinstance(filename, str) or not ECTOGENESIS_ARTIFACT_NAME.fullmatch(filename):
                raise ValueError
            source = base / filename
            if source.is_symlink() or not source.is_file() or source.resolve(strict=True).parent != base:
                raise ValueError
            size = source.stat().st_size
            bundle_bytes += size
            if bundle_bytes > ECTOGENESIS_BUNDLE_BYTE_LIMIT:
                raise ValueError
            if (not isinstance(contract, dict) or isinstance(contract.get("size_bytes"), bool)
                    or not isinstance(contract.get("size_bytes"), int) or contract["size_bytes"] < 0):
                raise ValueError
            if size > 12_000_000 or size != contract.get("size_bytes"):
                raise ValueError
            digest = contract.get("sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError
            if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                raise ValueError
        summary = {}
        stage = "summary_report_invalid"
        summary_file = {"reviewed_evidence_map": "evidence_report.json",
                        "developmental_observation_intake": "observation_intake_report.json",
                        "synthetic_exchange_software_fixture": "simulation_summary.json",
                        "synthetic_exchange_observability_diagnostic": "observability_report.json",
                        "synthetic_exchange_design_sweep": "design_sweep_report.json",
                        "dimensionless_transport_theory": "transport_report.json",
                        "dimensionless_mechanics_theory": "mechanics_report.json",
                        "dimensionless_transport_numerical_verification": "numerical_verification_report.json",
                        "dimensionless_mechanics_numerical_verification": "mechanics_verification_report.json",
                        "dimensionless_transport_parameter_matrix_numerical_verification": "transport_matrix_report.json"}[kind]
        if summary_file not in outputs:
            raise ValueError
        summary_path = base / summary_file
        if summary_path.stat().st_size > 2_000_000:
            raise ValueError
        detail = json.loads(summary_path.read_text(encoding="utf-8"))
        if not isinstance(detail, dict):
            raise ValueError
        expected_report_version = 2 if kind in {
            "synthetic_exchange_observability_diagnostic", "synthetic_exchange_design_sweep"
        } else 1
        if detail.get("schema_version") != expected_report_version or isinstance(detail.get("schema_version"), bool):
            raise ValueError
        limits = detail.get("limits")
        if (not isinstance(limits, list) or len(limits) > 12
                or not all(isinstance(item, str) and len(item) <= 2_000 for item in limits)):
            raise ValueError
        summary["limitations"] = limits
        if kind == "reviewed_evidence_map":
            if (detail.get("report_kind") != kind
                    or detail.get("biological_assay_performed") is not False
                    or detail.get("complete_human_gestation_demonstrated") is not False):
                raise ValueError
            interval_rows = _reviewed_evidence_interval_rows(detail)
            transition_rows = _reviewed_evidence_transition_rows(detail)
            summary.update(source_count=len(detail["sources"]),
                           claim_count=len(detail["claims"]),
                           requirement_count=len(detail["requirements"]),
                           reviewed_on=detail.get("reviewed_on"),
                           interval_component_count=len(interval_rows),
                           interval_components=interval_rows[:100],
                           interval_components_truncated=len(interval_rows) > 100,
                           transition_count=len(transition_rows),
                           transitions=transition_rows[:100],
                           transitions_truncated=len(transition_rows) > 100)
        elif kind == "developmental_observation_intake":
            required_outputs = {"observation_intake_report.json", "observation_records.csv",
                                "interval_groups.csv", "transitions.csv", "REPORT.md"}
            metadata = receipt["metadata"]
            groups = detail.get("groups")
            warnings = detail.get("warnings")
            source_verification = detail.get("source_file_verification")
            has_source_file_verification = source_verification is not None
            if (detail.get("report_kind") != kind
                    or detail.get("biological_assay_performed") is not False
                    or detail.get("analysis_eligibility") !=
                    "requires source-specific human review and a frozen analysis plan"
                    or not required_outputs.issubset(outputs)
                    or not isinstance(metadata.get("dataset_id"), str)
                    or detail.get("dataset_id") != metadata.get("dataset_id")
                    or detail.get("source_revision_id") != metadata.get("source_revision_id")
                    or detail.get("source_review_status") != metadata.get("source_review_status")
                    or detail.get("source_review_status") not in {
                        "candidate", "locally_reviewed_included", "locally_reviewed_excluded"}
                    or not isinstance(groups, list) or len(groups) > 5000
                    or isinstance(detail.get("n_groups_in_report"), bool)
                    or not isinstance(detail.get("n_groups_in_report"), int)
                    or detail["n_groups_in_report"] != len(groups)
                    or detail.get("groups_truncated") is not (detail.get("n_exact_comparison_groups", 0) > 100)
                    or not isinstance(warnings, list) or len(warnings) > 20
                    or not isinstance(detail.get("limitations"), list)
                    or not all(isinstance(item, str) and len(item) <= 2000 for item in warnings)):
                raise ValueError
            counts = ("n_source_artifacts", "n_observation_records", "n_exact_comparison_groups",
                      "n_transitions", "n_continuity_not_reported")
            if any(isinstance(detail.get(name), bool) or not isinstance(detail.get(name), int)
                   or not 0 <= detail[name] <= 5000 for name in counts):
                raise ValueError
            if (detail["n_groups_in_report"] != min(detail["n_exact_comparison_groups"], 100)
                    or detail["n_continuity_not_reported"] > detail["n_transitions"]
                    or detail["n_observation_records"] < 1 or detail["n_source_artifacts"] < 1
                    or detail["n_source_artifacts"] > 100 or detail["n_transitions"] > 500):
                raise ValueError
            required_group_fields = {"group_id", "species", "stage_track", "interval_label", "interval_unit",
                                     "model_system", "assay", "endpoint", "unit", "measurement_role",
                                     "source_artifact_id", "n_records", "n_distinct_reported_unit_keys", "record_ids"}
            seen_groups = set()
            for group in groups:
                if (not isinstance(group, dict) or not required_group_fields.issubset(group)
                        or not all(isinstance(group.get(field), str)
                                   and len(group[field]) <= (100_000 if field == "record_ids" else 500)
                                   for field in required_group_fields - {"n_records", "n_distinct_reported_unit_keys"})
                        or not re.fullmatch(r"g[0-9]{4}", group["group_id"])
                        or group["group_id"] in seen_groups
                        or any(isinstance(group.get(field), bool) or not isinstance(group.get(field), int)
                               or not 0 <= group[field] <= detail["n_observation_records"]
                               for field in ("n_records", "n_distinct_reported_unit_keys"))
                        or group["n_records"] < 1
                        or group["n_distinct_reported_unit_keys"] > group["n_records"]):
                    raise ValueError
                seen_groups.add(group["group_id"])
            if source_verification is None:
                if "source_files.csv" in outputs:
                    raise ValueError
                source_verification = {"status": "not_reported_by_older_bundle",
                                       "source_root_configured": False, "n_artifacts": detail["n_source_artifacts"],
                                       "n_paths_declared": 0, "n_verified": 0, "n_mismatched": 0,
                                       "n_not_checked": detail["n_source_artifacts"], "bytes_hashed": 0}
            else:
                verification_counts = ("n_artifacts", "n_paths_declared", "n_verified",
                                       "n_mismatched", "n_not_checked", "bytes_hashed")
                if (not isinstance(source_verification, dict)
                        or source_verification.get("status") not in {"not_requested", "complete", "partial", "mismatch"}
                        or type(source_verification.get("source_root_configured")) is not bool
                        or any(isinstance(source_verification.get(name), bool)
                               or not isinstance(source_verification.get(name), int)
                               or source_verification[name] < 0 for name in verification_counts)
                        or source_verification["n_artifacts"] != detail["n_source_artifacts"]
                        or source_verification["n_paths_declared"] > source_verification["n_artifacts"]
                        or source_verification["n_verified"] + source_verification["n_mismatched"]
                        + source_verification["n_not_checked"] != source_verification["n_artifacts"]
                        or source_verification["bytes_hashed"] > 2_000_000_000
                        or "source_files.csv" not in outputs
                        or metadata.get("source_file_verification_status") != source_verification["status"]):
                    raise ValueError
                if ((source_verification["status"] == "not_requested"
                     and (source_verification["source_root_configured"]
                          or source_verification["n_verified"] != 0
                          or source_verification["n_mismatched"] != 0
                          or source_verification["n_not_checked"] != source_verification["n_artifacts"]))
                        or (source_verification["status"] != "not_requested"
                            and not source_verification["source_root_configured"])
                        or (source_verification["status"] == "complete"
                            and (source_verification["n_verified"] != source_verification["n_artifacts"]
                                 or source_verification["n_paths_declared"] != source_verification["n_artifacts"]))
                        or (source_verification["status"] == "mismatch"
                            and source_verification["n_mismatched"] == 0)
                        or (source_verification["status"] == "partial"
                            and (source_verification["n_verified"] == source_verification["n_artifacts"]
                                 or source_verification["n_mismatched"] > 0))):
                    raise ValueError
            if has_source_file_verification:
                _validate_observation_source_file_csv(base / "source_files.csv", source_verification)
            summary.update(dataset_id=detail["dataset_id"], title=detail.get("title"),
                           source_revision_id=detail["source_revision_id"],
                           source_review_status=detail["source_review_status"],
                           n_source_artifacts=detail["n_source_artifacts"],
                           n_observation_records=detail["n_observation_records"],
                           n_exact_comparison_groups=detail["n_exact_comparison_groups"],
                           n_transitions=detail["n_transitions"],
                           n_continuity_not_reported=detail["n_continuity_not_reported"],
                           analysis_eligibility=detail["analysis_eligibility"], groups=groups,
                           groups_truncated=detail["groups_truncated"],
                           source_file_verification=source_verification,
                           warnings=warnings)
        elif kind == "synthetic_exchange_software_fixture":
            if (detail.get("result_kind") != kind or any(detail.get(flag) is not False for flag in
                   ("biological_assay_performed", "physiologically_calibrated", "human_gestation_prediction"))):
                raise ValueError
            summary.update(n_samples=detail.get("n_samples"),
                           n_monitor_samples=detail.get("n_monitor_samples"),
                           balances=detail.get("balances"),
                           fault_metrics=detail.get("software_fault_metrics"))
        elif kind == "synthetic_exchange_observability_diagnostic":
            if (detail.get("result_kind") != kind or any(detail.get(flag) is not False for flag in
                   ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))):
                raise ValueError
            summary.update(full_series_fit=detail.get("full_series_fit"),
                           early_series_fit=detail.get("early_series_fit"),
                           balance_residual_diagnostic=detail.get("balance_residual_diagnostic"),
                           noise_aware_state_model=detail.get("noise_aware_state_model"),
                           simulation_binding=detail.get("simulation_binding"),
                           n_usable_readings=detail.get("n_usable_readings"))
        elif kind == "synthetic_exchange_design_sweep":
            if (detail.get("result_kind") != kind or any(detail.get(flag) is not False for flag in
                   ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))):
                raise ValueError
            designs = detail.get("design_summaries")
            runs = detail.get("n_synthetic_runs")
            count = detail.get("n_designs")
            if (not isinstance(designs, list) or not 1 <= len(designs) <= 36
                    or not all(isinstance(item, dict) for item in designs)
                    or isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= 720
                    or isinstance(count, bool) or not isinstance(count, int) or count != len(designs)):
                raise ValueError
            coordinates = set()
            replicate_total = 0
            for item in designs:
                cadence = item.get("cadence_factor_requested")
                noise = item.get("noise_multiplier_requested")
                fault_profile = item.get("monitor_fault_profile")
                timing_profile = item.get("event_timing_profile")
                if (isinstance(cadence, bool) or not isinstance(cadence, (int, float))
                        or not math.isfinite(cadence) or cadence <= 0
                        or isinstance(noise, bool) or not isinstance(noise, (int, float))
                        or not math.isfinite(noise) or noise < 0
                        or not isinstance(fault_profile, str) or not fault_profile or len(fault_profile) > 256
                        or (timing_profile is not None and
                            (not isinstance(timing_profile, str) or not timing_profile or len(timing_profile) > 256))):
                    raise ValueError
                coordinate = (float(cadence), float(noise), fault_profile, timing_profile)
                if coordinate in coordinates:
                    raise ValueError
                coordinates.add(coordinate)
                replicates = item.get("replicates")
                if (isinstance(replicates, bool) or not isinstance(replicates, int)
                        or not 1 <= replicates <= 720):
                    raise ValueError
                replicate_total += replicates
                for name in ("actual_output_step", "actual_noise_sd"):
                    value = item.get(name)
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or (value <= 0 if name == "actual_output_step" else value < 0)):
                        raise ValueError
                for name in ECTOGENESIS_SWEEP_METRICS:
                    value = item.get(name)
                    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                              or not math.isfinite(value)):
                        raise ValueError
                for name in ("prospective_forecast_estimable_replicates",
                             "prospective_forecast_interval_available_replicates",
                             "cross_replicate_holdout_estimable_replicates",
                             "temporal_holdout_estimable_replicates"):
                    value = item.get(name)
                    if (value is not None and (isinstance(value, bool) or not isinstance(value, int)
                                               or not 0 <= value <= replicates)):
                        raise ValueError
            if replicate_total != runs:
                raise ValueError
            summary.update(n_designs=count, n_synthetic_runs=runs,
                           design_summaries=designs,
                           prospective_forecast_contract=detail.get("prospective_forecast_contract"),
                           prospective_forecast_training_cutoff=detail.get("prospective_forecast_training_cutoff"),
                           temporal_holdout_contract=detail.get("temporal_holdout_contract"))
        elif kind == "dimensionless_transport_numerical_verification":
            if (detail.get("result_kind") != kind or detail.get("input_sha256") != receipt["input_sha256"]
                    or any(detail.get(flag) is not False for flag in
                           ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))):
                raise ValueError
            method = detail.get("reference_method")
            levels = detail.get("convergence")
            count = detail.get("n_refinement_levels")
            total_points = detail.get("n_total_timepoints")
            if (not isinstance(method, str) or not method or len(method) > 1_000
                    or not isinstance(levels, list) or not 1 <= len(levels) <= 5
                    or isinstance(count, bool) or not isinstance(count, int) or count != len(levels)
                    or isinstance(total_points, bool) or not isinstance(total_points, int)
                    or not 1 <= total_points <= 100_000):
                raise ValueError
            checked_levels = []
            point_total = 0
            previous_factor = math.inf
            for item in levels:
                if not isinstance(item, dict):
                    raise ValueError
                factor = item.get("refinement_factor")
                requested_step = item.get("requested_step")
                actual_max_step = item.get("actual_max_step")
                intervals = item.get("n_intervals")
                timepoints = item.get("n_timepoints")
                if (isinstance(factor, bool) or not isinstance(factor, (int, float))
                        or not math.isfinite(factor) or not 0 < factor <= 1 or factor >= previous_factor
                        or isinstance(requested_step, bool) or not isinstance(requested_step, (int, float))
                        or not math.isfinite(requested_step) or requested_step <= 0
                        or isinstance(actual_max_step, bool) or not isinstance(actual_max_step, (int, float))
                        or not math.isfinite(actual_max_step) or actual_max_step <= 0
                        or actual_max_step > requested_step * (1 + 1e-9)
                        or isinstance(intervals, bool) or not isinstance(intervals, int) or intervals < 1
                        or isinstance(timepoints, bool) or not isinstance(timepoints, int)
                        or timepoints != intervals + 1):
                    raise ValueError
                previous_factor = factor
                point_total += timepoints
                for name in ("max_abs_interface_error", "max_abs_core_error",
                             "max_abs_state_error", "state_rmse"):
                    value = item.get(name)
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        raise ValueError
                for name in ("error_ratio_from_previous", "observed_order"):
                    value = item.get(name)
                    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                              or not math.isfinite(value)):
                        raise ValueError
                checked_levels.append(item)
            if point_total != total_points:
                raise ValueError
            summary.update(reference_method=method, n_refinement_levels=count,
                           n_total_timepoints=total_points, convergence=checked_levels)
        elif kind == "dimensionless_mechanics_numerical_verification":
            required_outputs = {"mechanics_verification_report.json", "mechanics_pointwise_errors.csv",
                                "mechanics_boundary_errors.csv"}
            if (detail.get("result_kind") != kind or detail.get("input_sha256") != receipt["input_sha256"]
                    or any(detail.get(flag) is not False for flag in
                           ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))
                    or not required_outputs.issubset(outputs)):
                raise ValueError
            method = detail.get("reference_method")
            points = detail.get("n_timepoints")
            boundaries = detail.get("n_load_boundaries")
            tolerance = detail.get("relative_tolerance")
            maximum_scaled_error = detail.get("maximum_scaled_error")
            errors = detail.get("errors")
            if (not isinstance(method, str) or not method or len(method) > 1_000
                    or isinstance(points, bool) or not isinstance(points, int) or not 1 <= points <= 100_000
                    or isinstance(boundaries, bool) or not isinstance(boundaries, int)
                    or not 0 <= boundaries <= min(points, 200)
                    or isinstance(tolerance, bool) or not isinstance(tolerance, (int, float))
                    or not math.isfinite(tolerance) or not 0 < tolerance <= 1e-6
                    or isinstance(maximum_scaled_error, bool)
                    or not isinstance(maximum_scaled_error, (int, float))
                    or not math.isfinite(maximum_scaled_error) or not 0 <= maximum_scaled_error <= tolerance
                    or detail.get("verification_passed") is not True or not isinstance(errors, dict)):
                raise ValueError
            checked_errors = {}
            for name in ("max_absolute", "rmse", "max_boundary_absolute"):
                value = errors.get(name)
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or value < 0):
                    raise ValueError
                checked_errors[name] = value
            summary.update(reference_method=method, n_timepoints=points,
                           n_load_boundaries=boundaries,
                           relative_tolerance=tolerance,
                           maximum_scaled_error=maximum_scaled_error,
                           verification_passed=True, errors=checked_errors)
        elif kind == "dimensionless_transport_parameter_matrix_numerical_verification":
            scenario_names = {"configured_baseline", "zero_dynamics", "exchange_only",
                              "transfer_only", "unequal_coupled", "high_mixing",
                              "near_degenerate"}
            required_outputs = {"transport_matrix_report.json", "transport_matrix_convergence.csv",
                                "transport_matrix_scenario_configs.json"}
            required_outputs.update(f"transport_{name}_finest_errors.csv" for name in scenario_names)
            if (detail.get("result_kind") != kind or detail.get("input_sha256") != receipt["input_sha256"]
                    or any(detail.get(flag) is not False for flag in
                           ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))
                    or not required_outputs.issubset(outputs)):
                raise ValueError
            method = detail.get("reference_method")
            scenarios = detail.get("scenarios")
            count = detail.get("n_scenarios")
            levels = detail.get("n_refinement_levels")
            total_points = detail.get("n_total_timepoints")
            if (not isinstance(method, str) or not method or len(method) > 1_000
                    or not isinstance(scenarios, list) or len(scenarios) != 7
                    or isinstance(count, bool) or not isinstance(count, int) or count != len(scenarios)
                    or isinstance(levels, bool) or not isinstance(levels, int) or levels != 5
                    or isinstance(total_points, bool) or not isinstance(total_points, int)
                    or not 1 <= total_points <= 160_000):
                raise ValueError
            observed_names = set()
            point_sum = 0
            checked_scenarios = []
            for item in scenarios:
                if not isinstance(item, dict):
                    raise ValueError
                name = item.get("name")
                config_sha = item.get("config_sha256")
                rates = item.get("rates")
                if (name not in scenario_names or name in observed_names
                        or not isinstance(config_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", config_sha)
                        or not isinstance(rates, dict)
                        or set(rates) != {"boundary_exchange", "intercompartment_transport", "loss"}):
                    raise ValueError
                observed_names.add(name)
                for rate in rates.values():
                    if (isinstance(rate, bool) or not isinstance(rate, (int, float))
                            or not math.isfinite(rate) or rate < 0):
                        raise ValueError
                for field in ("requested_step", "stability_product",
                              "finest_actual_max_step", "finest_max_abs_state_error", "finest_state_rmse"):
                    value = item.get(field)
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        raise ValueError
                if (item["requested_step"] <= 0 or item["finest_actual_max_step"] <= 0
                        or item["finest_actual_max_step"] > item["requested_step"] * (1 + 1e-9)
                        or item["stability_product"] > 1.0 + 1e-9):
                    raise ValueError
                points = item.get("n_total_timepoints")
                if (isinstance(points, bool) or not isinstance(points, int) or not 1 <= points <= 100_000):
                    raise ValueError
                point_sum += points
                checked_scenarios.append(item)
            if observed_names != scenario_names or point_sum != total_points:
                raise ValueError
            config_manifest_path = base / "transport_matrix_scenario_configs.json"
            if config_manifest_path.stat().st_size > 2_000_000:
                raise ValueError
            config_manifest = json.loads(config_manifest_path.read_text(encoding="utf-8"))
            manifest_scenarios = config_manifest.get("scenario_configs") if isinstance(config_manifest, dict) else None
            if (config_manifest.get("schema_version") != 1
                    or not isinstance(manifest_scenarios, list) or len(manifest_scenarios) != 7):
                raise ValueError
            manifest_hashes = {}
            for item in manifest_scenarios:
                if not isinstance(item, dict):
                    raise ValueError
                name = item.get("name")
                config_hash = item.get("config_sha256")
                config_text = item.get("config_json")
                if (name not in scenario_names or name in manifest_hashes
                        or not isinstance(config_hash, str)
                        or not re.fullmatch(r"[0-9a-f]{64}", config_hash)
                        or not isinstance(config_text, str) or len(config_text.encode("utf-8")) > 2_000_000
                        or hashlib.sha256(config_text.encode("utf-8")).hexdigest() != config_hash):
                    raise ValueError
                scenario_config = json.loads(config_text)
                if (not isinstance(scenario_config, dict)
                        or set(scenario_config) != {"schema_version", "fixture_notice", "context",
                                                    "dimensionless_time", "initial", "rates",
                                                    "boundary_concentration"}
                        or isinstance(scenario_config.get("schema_version"), bool)
                        or scenario_config.get("schema_version") != 1
                        or not isinstance(scenario_config.get("fixture_notice"), str)
                        or not 1 <= len(scenario_config["fixture_notice"]) <= 512):
                    raise ValueError
                context = scenario_config.get("context")
                if (not isinstance(context, dict)
                        or set(context) != {"stage_track", "species", "interval_label"}
                        or any(not isinstance(context[field], str) or len(context[field]) > 256
                               for field in ("stage_track", "species", "interval_label"))):
                    raise ValueError
                time_config = scenario_config.get("dimensionless_time")
                if not isinstance(time_config, dict) or set(time_config) != {"duration", "step"}:
                    raise ValueError
                duration, step = time_config["duration"], time_config["step"]
                if (isinstance(duration, bool) or not isinstance(duration, (int, float))
                        or not math.isfinite(duration) or duration <= 0
                        or isinstance(step, bool) or not isinstance(step, (int, float))
                        or not math.isfinite(step) or not 0 < step <= duration):
                    raise ValueError
                rates = scenario_config.get("rates")
                if not isinstance(rates, dict) or set(rates) != {
                        "boundary_exchange", "intercompartment_transport", "loss"}:
                    raise ValueError
                initial = scenario_config.get("initial")
                boundary_concentration = scenario_config.get("boundary_concentration")
                if (not isinstance(initial, dict) or set(initial) != {"interface", "core"}
                        or isinstance(boundary_concentration, bool)
                        or not isinstance(boundary_concentration, (int, float))
                        or not math.isfinite(boundary_concentration)):
                    raise ValueError
                if any(isinstance(value, bool) or not isinstance(value, (int, float))
                       or not math.isfinite(value) for value in initial.values()):
                    raise ValueError
                rate_sum = 0.0
                for value in rates.values():
                    if (isinstance(value, bool) or not isinstance(value, (int, float))
                            or not math.isfinite(value) or value < 0):
                        raise ValueError
                    rate_sum += value
                scenario_summary = next(value for value in checked_scenarios if value["name"] == name)
                if (config_hash != scenario_summary["config_sha256"]
                        or step != scenario_summary["requested_step"]
                        or rates != scenario_summary["rates"]
                        or not math.isclose(step * rate_sum, scenario_summary["stability_product"],
                                            rel_tol=1e-12, abs_tol=1e-15)
                        or (name != "configured_baseline" and step * rate_sum > 0.5 + 1e-9)
                        or sum(math.ceil(duration / (step * factor)) + 1
                               for factor in (1.0, 0.5, 0.25, 0.125, 0.0625)
                               ) != scenario_summary["n_total_timepoints"]):
                    raise ValueError
                manifest_hashes[name] = config_hash
            if manifest_hashes != {item["name"]: item["config_sha256"] for item in checked_scenarios}:
                raise ValueError
            if manifest_hashes.get("configured_baseline") != receipt["input_sha256"]:
                raise ValueError
            with (base / "transport_matrix_convergence.csv").open("r", encoding="utf-8", newline="") as stream:
                curve_rows = list(csv.DictReader(stream))
            curve_counts = {}
            if len(curve_rows) != 35:
                raise ValueError
            for row in curve_rows:
                name = row.get("scenario")
                factor = row.get("refinement_factor")
                if (name not in scenario_names or factor not in {"1.0", "0.5", "0.25", "0.125", "0.0625"}):
                    raise ValueError
                curve_counts[(name, factor)] = curve_counts.get((name, factor), 0) + 1
            if (len(curve_counts) != 35 or any(count != 1 for count in curve_counts.values())):
                raise ValueError
            summary.update(reference_method=method, n_scenarios=count,
                           n_refinement_levels=levels, n_total_timepoints=total_points,
                           scenarios=checked_scenarios)
        else:
            expected_result_kind = {
                "dimensionless_transport_theory": "dimensionless_two_compartment_transport",
                "dimensionless_mechanics_theory": "dimensionless_kelvin_voigt_mechanics",
            }[kind]
            if (detail.get("result_kind") != expected_result_kind
                    or any(detail.get(flag) is not False for flag in
                           ("biological_measurements", "physiologically_calibrated", "human_gestation_prediction"))
                    or not isinstance(detail.get("outputs"), dict)
                    or not isinstance(detail.get("alternative_model"), dict)
                    or not isinstance(detail.get("assumptions"), list)):
                raise ValueError
            summary.update(result_kind=detail["result_kind"], stage_context=detail.get("stage_context"),
                           outputs=detail["outputs"], alternative_model=detail["alternative_model"],
                           assumptions=detail["assumptions"])
        return {"bundle_id": path.name, "bundle_kind": kind,
                "label": ECTOGENESIS_BUNDLE_KINDS[kind],
                "verified": True,
                "input_sha256": receipt.get("input_sha256"),
                "package_version": receipt.get("package_version"),
                "python_version": receipt.get("python_version"),
                "implementation_sha256": receipt.get("implementation_sha256", {}),
                "outputs": sorted(outputs), "summary": summary}
    except (AttributeError, OSError, UnicodeError, TypeError, ValueError, OverflowError) as exc:
        _log_event(
            "ectogenesis_bundle_invalid",
            bundle_id=path.name,
            reason_code=stage,
            error_type=type(exc).__name__,
        )
        return {"bundle_id": path.name, "verified": False,
                "reason_code": stage,
                "label": "Artifact bundle requires review",
                "error": "Receipt, expected scope flags or output hashes did not validate."}


def ectogenesis_artifact_bundle_by_id(root, bundle_id):
    """Load one artifact only after validating its safe local identifier and receipt."""
    if (not isinstance(bundle_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,255}", bundle_id)
            or bundle_id in {".", ".."}):
        raise FileNotFoundError
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise FileNotFoundError
    bundle = ectogenesis_artifact_bundle(root / bundle_id)
    if bundle is None:
        raise FileNotFoundError
    if bundle.get("verified") is not True:
        raise ValueError("Selected artifact bundle did not pass receipt verification")
    return bundle


def ectogenesis_design_sweep_comparison(bundle_a, bundle_b, metric):
    """Compare summaries from compatible receipt-verified synthetic sweeps."""
    if metric not in ECTOGENESIS_SWEEP_METRICS:
        raise ValueError("Unsupported design-sweep metric")
    descriptor = ECTOGENESIS_SWEEP_METRICS[metric]
    if any(bundle.get("verified") is not True or
           bundle.get("bundle_kind") != "synthetic_exchange_design_sweep"
           for bundle in (bundle_a, bundle_b)):
        return {"compatible": False, "reason": "Choose two receipt-verified design-sweep bundles."}
    if bundle_a.get("bundle_id") == bundle_b.get("bundle_id"):
        return {"compatible": False, "reason": "Choose two different bundles."}
    if bundle_a.get("input_sha256") != bundle_b.get("input_sha256"):
        return {"compatible": False, "reason": "Input configuration hashes differ."}

    def index(bundle):
        result = {}
        for item in bundle.get("summary", {}).get("design_summaries", []):
            coordinate = (float(item["cadence_factor_requested"]),
                          float(item["noise_multiplier_requested"]),
                          item["monitor_fault_profile"], item.get("event_timing_profile"))
            if coordinate in result:
                return None
            result[coordinate] = item
        return result

    rows_a, rows_b = index(bundle_a), index(bundle_b)
    if not rows_a or not rows_b or rows_a.keys() != rows_b.keys():
        return {"compatible": False, "reason": "Design-condition coordinate sets differ."}

    count_key = descriptor["estimable_count"]
    rows = []
    for coordinate in sorted(rows_a, key=lambda item: (item[0], item[1], item[2], item[3] or "")):
        cadence, noise, fault_profile, timing_profile = coordinate
        left, right = rows_a[coordinate], rows_b[coordinate]
        value_a, value_b = left.get(metric), right.get(metric)
        delta = value_b - value_a if value_a is not None and value_b is not None else None
        rows.append({
            "coordinate": {"cadence_factor_requested": cadence,
                           "noise_multiplier_requested": noise,
                           "monitor_fault_profile": fault_profile,
                           "event_timing_profile": timing_profile},
            "value_a": value_a, "value_b": value_b, "delta_b_minus_a": delta,
            "estimable_a": left.get(count_key), "estimable_b": right.get(count_key),
            "replicates_a": left.get("replicates"), "replicates_b": right.get("replicates"),
        })
    return {
        "compatible": True, "metric": metric, "metric_label": descriptor["label"],
        "input_sha256": bundle_a["input_sha256"],
        "implementation_hashes_match": bundle_a.get("implementation_sha256") ==
                                        bundle_b.get("implementation_sha256"),
        "bundle_a": {"bundle_id": bundle_a["bundle_id"],
                     "package_version": bundle_a.get("package_version"),
                     "n_synthetic_runs": bundle_a["summary"].get("n_synthetic_runs")},
        "bundle_b": {"bundle_id": bundle_b["bundle_id"],
                     "package_version": bundle_b.get("package_version"),
                     "n_synthetic_runs": bundle_b["summary"].get("n_synthetic_runs")},
        "rows": rows,
        "interpretation": "Descriptive differences between report medians; runs are not pooled and no model ranking or biological inference is made.",
    }


def ectogenesis_artifacts(root=None):
    """Read a capped inventory from the dedicated read-only sibling mount."""
    root = Path(ECTOGENESIS_MODEL_ROOT if root is None else root)
    if root.is_symlink() or not root.is_dir():
        return {"available": False, "read_only": True, "bundles": [],
                "message": "Mount artificial-womb-models/artifacts at /lab/ectogenesis-models to display its local reports."}
    cards = []
    try:
        paths = sorted((entry for entry in root.iterdir() if entry.is_dir() and not entry.is_symlink()),
                       key=lambda entry: entry.name, reverse=True)[:50]
        for path in paths:
            card = ectogenesis_artifact_bundle(path)
            if card is not None:
                cards.append(card)
    except OSError:
        return {"available": False, "read_only": True, "bundles": [],
                "message": "The local model artifact directory is not readable."}
    return {"available": True, "read_only": True, "bundles": cards,
            "message": "Receipt hashes verify file integrity; they do not review scientific validity."}


def ectogenesis_artifact_file(root, bundle_id, filename):
    if (not isinstance(bundle_id, str) or bundle_id in {".", ".."}
            or not re.fullmatch(r"[A-Za-z0-9._-]{1,255}", bundle_id)
            or not isinstance(filename, str) or not ECTOGENESIS_ARTIFACT_NAME.fullmatch(filename)):
        raise FileNotFoundError
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise FileNotFoundError
    bundle = root / bundle_id
    if bundle.is_symlink() or not bundle.is_dir():
        raise FileNotFoundError
    card = ectogenesis_artifact_bundle(bundle)
    if not card or not card.get("verified") or filename not in card.get("outputs", []):
        raise FileNotFoundError
    path = bundle / filename
    if path.is_symlink() or not path.is_file() or path.resolve(strict=True).parent != bundle.resolve(strict=True):
        raise FileNotFoundError
    if path.stat().st_size > 12_000_000:
        raise ValueError("Research artifact exceeds the display limit")
    return path.read_bytes(), mimetypes.guess_type(filename)[0] or "application/octet-stream"


class ProviderError(Exception):
    pass


def cellxgene_get(url):
    """Use only the standalone adapter's bounded, redirect-refusing public GET."""
    try:
        return cellxgene_public_get(url)
    except CellxGeneError as exc:
        raise ProviderError(str(exc)) from None


def fetch_json(url, headers=None, body=None):
    """Only internal adapters supply URLs. Never return credential-bearing errors."""
    headers = {"User-Agent": regen.UA, "Accept": "application/json", **(headers or {})}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body).encode()
    opener = urlopen if urlopen is not _DEFAULT_URLOPEN else _NO_REDIRECT_OPENER.open
    host = urlsplit(url).netloc
    for attempt in range(2):
        try:
            with opener(Request(url, headers=headers, data=payload), timeout=25) as response:
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise ProviderError("Provider response exceeded 8 MiB")
            result = redact(json.loads(raw))
            if isinstance(result, dict) and (result.get("error") or result.get("errors")):
                _log_event("fetch_json_error_object", host=host)
                raise ProviderError("Provider returned an error object")
            return result
        except HTTPError as exc:
            code = exc.code
            exc.close()
            if attempt == 0 and code in {429, 500, 502, 503, 504}:
                _log_event("fetch_json_retry", host=host, status=code, attempt=attempt + 1)
                time.sleep(1)
                continue
            raise ProviderError(f"HTTP {code}; provider did not return usable data") from None
        except (URLError, OSError, TimeoutError, http.client.HTTPException) as exc:
            if attempt == 0:
                _log_event("fetch_json_retry", host=host, error_type=type(exc).__name__, attempt=attempt + 1)
                continue
            raise ProviderError("Network timeout or connection failure") from None
        except (ValueError, UnicodeError):
            raise ProviderError("Provider returned invalid JSON") from None


def hit(provider, title, url, date="", **extra):
    return {"provider": provider, "title": title or "Untitled record", "url": public_url(url or ""),
            "date": date or "", "evidence_type": "bibliographic record; design not reviewed", **extra}


def search_provider(provider, query, limit):
    key_name = PROVIDERS[provider][1]
    key = os.environ.get(key_name, "") if key_name else ""
    if PROVIDERS[provider][2] and not key:
        raise ProviderError("API key is not configured")
    if provider == "pubmed":
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
        params = {"db": "pubmed", "retmode": "json", "tool": "regen-workbench", "email": regen.EMAIL}
        if key:
            params["api_key"] = key
        search = fetch_json(base + "esearch.fcgi?" + urlencode({**params, "term": query, "retmax": limit}))
        if "error" in search or "esearchresult" not in search:
            raise ProviderError("PubMed rejected the search")
        ids = search["esearchresult"].get("idlist", [])
        summaries = fetch_json(base + "esummary.fcgi?" + urlencode({**params, "id": ",".join(ids)})) if ids else {}
        rows = []
        for pmid in ids:
            item = summaries.get("result", {}).get(pmid, {})
            rows.append(hit(provider, item.get("title"), f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", item.get("pubdate"), pmid=pmid,
                            doi=next((a["value"] for a in item.get("articleids", []) if a.get("idtype") == "doi"), "")))
        return {"search": search, "summaries": summaries}, rows
    if provider == "europepmc":
        raw = fetch_json("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode({"query": query, "format": "json", "pageSize": limit, "resultType": "core"}))
        rows = [hit(provider, r.get("title"), f"https://europepmc.org/article/{r.get('source', 'MED')}/{r.get('id')}", r.get("firstPublicationDate"),
                    pmid=r.get("pmid", ""), doi=r.get("doi", ""), abstract=r.get("abstractText", ""),
                    publication_types=r.get("pubTypeList", {}).get("pubType", []), is_retracted=r.get("isRetracted", "unknown"))
                for r in raw.get("resultList", {}).get("result", [])]
        return raw, rows
    if provider == "openalex":
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        raw = fetch_json("https://api.openalex.org/works?" + urlencode({"search": query, "per-page": limit, "mailto": regen.EMAIL}), headers)
        rows = [hit(provider, r.get("display_name"), r.get("doi") or r.get("id"), r.get("publication_date"),
                    doi=r.get("doi") or "", publication_types=[r.get("type")], is_retracted=r.get("is_retracted")) for r in raw.get("results", [])]
        return raw, rows
    if provider == "trials":
        raw = fetch_json("https://clinicaltrials.gov/api/v2/studies?" + urlencode({"query.term": query, "pageSize": limit, "format": "json"}))
        rows = []
        for study in raw.get("studies", []):
            p = study.get("protocolSection", {})
            ident, status, design = p.get("identificationModule", {}), p.get("statusModule", {}), p.get("designModule", {})
            rows.append(hit(provider, ident.get("briefTitle"), f"https://clinicaltrials.gov/study/{ident.get('nctId')}", status.get("lastUpdatePostDateStruct", {}).get("date"),
                            evidence_type="trial registry; registration is not a result", status=status.get("overallStatus"), phases=design.get("phases", []),
                            enrollment=design.get("enrollmentInfo", {}), has_results=study.get("hasResults", False)))
        return raw, rows
    if provider == "semantic":
        raw = fetch_json("https://api.semanticscholar.org/graph/v1/paper/search?" + urlencode({"query": query, "limit": limit, "fields": "title,url,year,abstract,externalIds,publicationTypes"}), {"x-api-key": key} if key else {})
        return raw, [hit(provider, r.get("title"), r.get("url"), str(r.get("year") or ""), abstract=r.get("abstract") or "",
                         doi=(r.get("externalIds") or {}).get("DOI", ""), pmid=(r.get("externalIds") or {}).get("PubMed", ""),
                         publication_types=r.get("publicationTypes") or []) for r in raw.get("data", [])]
    if provider == "core":
        raw = fetch_json("https://api.core.ac.uk/v3/search/works?" + urlencode({"q": query, "limit": limit}), {"Authorization": f"Bearer {key}"})
        return raw, [hit(provider, r.get("title"), r.get("downloadUrl") or f"https://core.ac.uk/works/{r.get('id')}", str(r.get("yearPublished") or ""),
                         doi=r.get("doi") or "", abstract=r.get("abstract") or "") for r in raw.get("results", [])]
    if provider == "brave":
        raw = fetch_json("https://api.search.brave.com/res/v1/web/search?" + urlencode({"q": query, "count": limit}), {"X-Subscription-Token": key})
        return raw, [hit(provider, r.get("title"), r.get("url"), r.get("age", ""), snippet=r.get("description", ""),
                         evidence_type="web lead; claim and source type unreviewed") for r in raw.get("web", {}).get("results", [])]
    if provider == "cellxgene":
        raw, records = search_collections(query, limit, cellxgene_get)
        rows = [hit(provider, record["title"], record["url"], record.get("date", ""),
                    evidence_type="public dataset metadata; measurements not reviewed",
                    **{key: value for key, value in record.items() if key not in {"title", "url", "date"}})
                for record in records]
        return raw, rows
    raw = fetch_json("https://api.exa.ai/search", {"x-api-key": key}, {"query": query, "numResults": limit, "type": "auto"})
    return raw, [hit(provider, r.get("title"), r.get("url"), r.get("publishedDate", ""), evidence_type="web lead; claim and source type unreviewed") for r in raw.get("results", [])]


def molecule(smiles):
    from rdkit import Chem
    if not isinstance(smiles, str) or not 1 <= len(smiles) <= 2000:
        raise ValueError("SMILES must contain 1-2000 characters")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("Invalid SMILES")
    if mol.GetNumHeavyAtoms() > 100 or len(Chem.GetMolFrags(mol)) != 1:
        raise ValueError("This workspace computes connected small molecules with at most 100 heavy atoms; large peptides retain database records only")
    return mol


def describe(mol, parent=None):
    from rdkit import Chem, DataStructs
    from rdkit.Chem import Crippen, Descriptors, FilterCatalog, Lipinski, rdFingerprintGenerator
    catalog = FilterCatalog.FilterCatalogParams()
    catalog.AddCatalog(FilterCatalog.FilterCatalogParams.FilterCatalogs.PAINS)
    alerts = FilterCatalog.FilterCatalog(catalog).GetMatches(mol)
    row = {"smiles": Chem.MolToSmiles(mol, isomericSmiles=True), "mw": round(Descriptors.MolWt(mol), 3),
           "logp": round(Crippen.MolLogP(mol), 3), "tpsa": round(Descriptors.TPSA(mol), 3),
           "hbd": Lipinski.NumHDonors(mol), "hba": Lipinski.NumHAcceptors(mol), "rotatable": Lipinski.NumRotatableBonds(mol),
           "pains": [a.GetDescription() for a in alerts], "unspecified_stereo": sum(str(s.specified) == "Unspecified" for s in Chem.FindPotentialStereo(mol))}
    if parent is not None:
        fp = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=True)
        row["similarity"] = round(DataStructs.TanimotoSimilarity(fp.GetFingerprint(mol), fp.GetFingerprint(parent)), 4)
    return row


def enumerate_variants(parent):
    """Bounded single substitutions at aromatic C-H sites; RDKit sanitizes products."""
    from rdkit import Chem
    seen = {Chem.MolToSmiles(parent)}
    results = []
    for atom in parent.GetAtoms():
        if atom.GetAtomicNum() != 6 or not atom.GetIsAromatic() or atom.GetTotalNumHs() != 1:
            continue
        for element, label in ((9, "fluoro"), (6, "methyl"), (8, "hydroxy")):
            edit = Chem.RWMol(parent)
            anchor = edit.GetAtomWithIdx(atom.GetIdx())
            anchor.SetNumExplicitHs(0)
            anchor.SetNoImplicit(True)
            added = edit.AddAtom(Chem.Atom(element))
            edit.AddBond(atom.GetIdx(), added, Chem.BondType.SINGLE)
            product = edit.GetMol()
            try:
                Chem.SanitizeMol(product)
                smiles = Chem.MolToSmiles(product, isomericSmiles=True)
                molecule(smiles)
            except (ValueError, RuntimeError):
                continue
            if smiles not in seen:
                seen.add(smiles)
                results.append((product, f"{label} at parent atom {atom.GetIdx()}"))
            if len(results) == 18:
                return results
    return results


class Desk:
    def __init__(self, root=None, recover_pending=False):
        self.root = Path(root) if root else regen.DATA / "research-desk"
        self.runs = self.root / "runs"
        self.runs.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.pending = 0
        self._docking_status_cache = None
        self.store_path = self.root / "workspace.json"
        seeds = json.loads((HOME / "config" / "research-blueprints.json").read_text(encoding="utf-8"))
        self.seed_findings = seeds.get("findings", [])
        self.store = json.loads(self.store_path.read_text(encoding="utf-8")) if self.store_path.exists() else {"blueprints": seeds["blueprints"], "notes": [], "campaigns": []}
        self.store.setdefault("campaigns", [])
        self.store.setdefault("notes", [])
        self.store.setdefault("research_records", [])
        self.campaign_frameworks = seeds.get("campaign_frameworks", {})
        self.campaign_starters = seeds.get("campaign_starters", {})
        known = {item["id"] for item in self.store["blueprints"]}
        added = [item for item in seeds["blueprints"] if item["id"] not in known]
        self.store["blueprints"].extend(added)
        priority = seeds.get("focus_order", [item["id"] for item in seeds["blueprints"]])
        rank = {area_id: index for index, area_id in enumerate(priority)}
        ordered = sorted(self.store["blueprints"], key=lambda item: rank.get(item["id"], len(rank)))
        if added or ordered != self.store["blueprints"]:
            self.store["blueprints"] = ordered
            self.save_store()
        if recover_pending:
            for entry in sorted(self.runs.iterdir(), key=lambda p: p.name):
                if entry.is_symlink() or not entry.is_dir():
                    continue
                if not (entry / "run.json").exists() and not (entry / "run.json").is_symlink():
                    continue
                run = _safe_read_run_json(self.runs, entry.name)
                if run is None:
                    continue
                if run.get("status") in {"queued", "running"}:
                    run.update(
                        status="interrupted",
                        error="Server restarted before completion; submit a new run",
                        finished_utc=regen.now(),
                    )
                    self.save_run(entry, run)
                    _log_event("startup_run_interrupted", run_id=entry.name)

    def _bioprint_state(self):
        self.store.setdefault("bioprint_state", bioprint_exchange.empty_state())
        self.store.setdefault("bioprint_imports", [])
        return self.store["bioprint_state"]

    def preview_bioprint_import(self, data):
        bundle = bioprint_exchange.validate_bundle(data)
        with self.lock:
            current = self.store.get("bioprint_state") or bioprint_exchange.empty_state()
            return bioprint_exchange.preview_import(bundle, current)

    def apply_bioprint_import(self, data, expected_preview=None):
        bundle = bioprint_exchange.validate_bundle(data)
        with self.lock:
            before = json.loads(json.dumps(self.store))
            try:
                preview = bioprint_exchange.preview_import(bundle, self._bioprint_state())
                if expected_preview is not None and (
                        expected_preview.get("bundleSha256") != preview["bundleSha256"] or
                        expected_preview.get("expectedStoreSha256") != preview["expectedStoreSha256"]):
                    raise ValueError("Import preview is stale; preview again before apply")
                self.store["bioprint_state"] = bioprint_exchange.apply_import(bundle, self._bioprint_state())
                self.store["bioprint_imports"].append({"bundleId": bundle["bundleId"],
                    "bundleSha256": preview["bundleSha256"], "appliedAt": regen.now(),
                    "creates": len(preview["creates"]), "duplicates": len(preview["duplicates"])})
                self.save_store()
            except Exception:
                self.store = before
                raise
            return {"applied": True, "bundleId": bundle["bundleId"], "creates": preview["creates"],
                    "duplicates": preview["duplicates"],
                    "storeSha256": bioprint_exchange.sha256_bytes(bioprint_exchange.canonical_json_bytes(self.store["bioprint_state"]))}

    def export_bioprint_results(self, data):
        with self.lock:
            export_id = uuid.uuid4().hex
            report = bioprint_exchange.export_selected_results(data, self.root / "bioprint-exports" / export_id)
            return {**report, "exportId": export_id}
    def preview_bioprint_submission(self, data):
        """Review a stored query against a chosen existing blueprint; never dispatch."""
        with self.lock:
            state = self.store.get("bioprint_state") or bioprint_exchange.empty_state()
            query = next((item for item in state["queries"] if item["id"] == data.get("queryId")), None)
            if query is None:
                raise ValueError("Unknown imported query")
            blueprint_id = data.get("blueprintId")
            if not any(item["id"] == blueprint_id for item in self.store["blueprints"]):
                raise ValueError("Select an existing blueprint")
            if any(provider not in PROVIDERS for provider in query["providerIds"]) or query["limit"] > 10:
                raise ValueError("Query providers or limit exceed the existing queue contract")
            request = {"kind": "search", "blueprint_id": blueprint_id, "query": query["query"],
                       "providers": query["providerIds"], "limit": query["limit"]}
            token = bioprint_exchange.sha256_bytes(bioprint_exchange.canonical_json_bytes({
                "request": request, "query": query, "state": state}))
            return {"queryId": query["id"], "request": request, "reviewToken": token,
                    "notice": "Submission sends query text to the listed providers. Import alone never submits."}

    def submit_bioprint_query(self, data):
        if data.get("confirmed") is not True:
            raise ValueError("Explicit reviewed submission confirmation is required")
        with self.lock:
            review = self.preview_bioprint_submission(data)
            token = data.get("reviewToken")
            if token != review["reviewToken"]:
                raise ValueError("Query review is stale; review again")
            submissions = self.store.setdefault("bioprint_submissions", {})
            if token in submissions:
                return json.loads(json.dumps(submissions[token]))
            # Persist ambiguity BEFORE dispatch. A crash or save failure after queueing
            # must never trigger automatic duplicate submission on a repeated click.
            receipt = {"queryId": review["queryId"], "reviewToken": token,
                       "status": "submission-unknown", "deskRunId": None, "createdAt": regen.now()}
            submissions[token] = receipt
            self.save_store()
            run = self.submit(review["request"])
            receipt.update(status=run["status"], deskRunId=run["id"])
            self.save_store()
            return json.loads(json.dumps(receipt))

    def export_bioprint_archive(self, data):
        """Only stored record IDs and bounded native run JSON snapshots are selectable."""
        with self.lock:
            state = copy.deepcopy(self.store.get("bioprint_state") or bioprint_exchange.empty_state())
        selection = {"bundleId": f"bundle-{uuid.uuid4().hex}", "createdAt": bioprint_exchange.utc_instant(), "files": []}
        allowed = {"hypothesisIds": "hypotheses", "queryIds": "queries", "modelRunIds": "modelRuns",
                   "evidenceIds": "evidence", "artifactIds": "artifacts"}
        if set(data) - set(allowed) - {"deskRunIds"}:
            raise ValueError("Export accepts stored IDs only")
        for key, group in allowed.items():
            ids = data.get(key, [])
            if not isinstance(ids, list) or len(ids) > 500 or any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
                raise ValueError("Export selection must contain bounded unique IDs")
            records = {record["id"]: record for record in state[group]}
            if any(value not in records for value in ids):
                raise ValueError("Unknown selected record")
            selection[group] = [records[value] for value in ids]
        if selection["artifacts"]:
            raise ValueError("Imported artifact bytes are not stored by Desk; reselect original files in Workbench")
        hypotheses = {record["id"]: record for record in state["hypotheses"]}
        queries = {record["id"]: record for record in state["queries"]}
        evidence = {record["id"]: record for record in state["evidence"]}
        selected_hypotheses = {record["id"] for record in selection["hypotheses"]}
        selected_queries = {record["id"] for record in selection["queries"]}
        selected_evidence = {record["id"] for record in selection["evidence"]}
        for run in selection["modelRuns"]:
            if run.get("queryPlanId"):
                selected_queries.add(run["queryPlanId"])
        changed = True
        while changed:
            before = (len(selected_hypotheses), len(selected_queries), len(selected_evidence))
            for query_id in list(selected_queries):
                if query_id not in queries:
                    raise ValueError("Missing query dependency")
                selected_hypotheses.add(queries[query_id]["hypothesisId"])
            for hypothesis_id in list(selected_hypotheses):
                if hypothesis_id not in hypotheses:
                    raise ValueError("Missing hypothesis dependency")
                card = hypotheses[hypothesis_id]
                selected_hypotheses.update(card["parentHypothesisIds"])
                selected_queries.update(card["queryPlanIds"])
                selected_evidence.update(card["supportingEvidenceIds"] + card["contradictingEvidenceIds"])
            changed = before != (len(selected_hypotheses), len(selected_queries), len(selected_evidence))
        if any(evidence_id not in evidence for evidence_id in selected_evidence):
            raise ValueError("Missing evidence dependency")
        selection["hypotheses"] = [record for record in state["hypotheses"] if record["id"] in selected_hypotheses]
        selection["queries"] = [record for record in state["queries"] if record["id"] in selected_queries]
        selection["evidence"] = [record for record in state["evidence"] if record["id"] in selected_evidence]
        run_ids = data.get("deskRunIds", [])
        if not isinstance(run_ids, list) or len(run_ids) > 100 or any(not isinstance(value, str) for value in run_ids) or len(set(run_ids)) != len(run_ids):
            raise ValueError("Select at most 100 unique Desk run IDs")
        for run_id in run_ids:
            if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
                raise ValueError("Invalid Desk run ID")
            path = self.runs / run_id / "run.json"
            if not path.exists() or path.is_symlink() or not path.resolve().is_relative_to(self.runs.resolve()):
                raise ValueError(_download_failure("missing-artifact"))
            if path.stat().st_size > bioprint_exchange.MAX_ARTIFACT_BYTES:
                raise ValueError(_download_failure("oversize-artifact"))
            run = json.loads(path.read_bytes())
            native_status = run["status"]
            status = "succeeded" if native_status == "complete" else native_status
            if status not in bioprint_exchange.RUN_STATUSES:
                raise ValueError("Unsupported Desk run status")
            snapshot = bioprint_exchange.canonical_json_bytes(redact(run))
            filename = f"run-{run_id}.json"
            selection["files"].append((filename, snapshot))
            selection["modelRuns"].append({"id": f"desk-{run_id}", "modelId": "desk-search",
                "status": status, "note": f"Desk native status {native_status}; full redacted JSON snapshot supplied as an artifact.",
                "queryPlanId": None, "deskRunId": run_id})
            selection["artifacts"].append({"id": f"artifact-{run_id}", "filename": filename,
                "mediaType": "application/json", "bytes": len(snapshot),
                "sha256": bioprint_exchange.sha256_bytes(snapshot),
                "provenance": {"producer": "ResearchDesk saved run snapshot (agent-run)",
                               "modelRunIds": [f"desk-{run_id}"], "evidenceIds": []}})
        with tempfile.TemporaryDirectory(prefix=".bioprint-zip-", dir=self.root) as tmp_dir:
            report = bioprint_exchange.export_selected_results(selection, Path(tmp_dir) / "bundle")
            root = Path(report["manifest"]).parent
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
                for name in ["bioprint-results.json", *report["files"]]:
                    blob = (root / name).read_bytes()
                    if name in report["files"] and bioprint_exchange.sha256_bytes(blob) != report["files"][name]:
                        raise ValueError(_download_failure("hash-mismatch"))
                    archive.writestr(name, blob)
            return buffer.getvalue()

    def save_store(self):
        temp = self.store_path.with_suffix(".tmp")
        write_json(temp, redact(self.store))
        temp.replace(self.store_path)

    def blueprint(self, data):
        item = {k: text_field(data, k) for k in BLUEPRINT_FIELDS}
        if not item["title"]:
            raise ValueError("Blueprint title is required")
        supplied_id = text_field(data, "id", maximum=64)
        with self.lock:
            old = next((x for x in self.store["blueprints"] if x["id"] == supplied_id), None)
            item.update(id=old["id"] if old else uuid.uuid4().hex, updated_utc=regen.now())
            if old:
                self.store["blueprints"][self.store["blueprints"].index(old)] = item
            else:
                self.store["blueprints"].append(item)
            self.save_store()
            return copy.deepcopy(item)

    def campaign(self, data):
        item = {key: text_field(data, key, maximum=4000) for key in CAMPAIGN_FIELDS}
        item["blueprint_id"] = text_field(data, "blueprint_id", maximum=64)
        supplied_id = text_field(data, "id", maximum=64)
        if not item["title"] or not item["target"] or not item["hypothesis"]:
            raise ValueError("Campaign title, target and hypothesis are required")
        with self.lock:
            blueprint = next((b for b in self.store["blueprints"] if b["id"] == item["blueprint_id"]), None)
        if blueprint is None:
            raise ValueError("Unknown blueprint")
        if item["reference_url"] and not public_url(item["reference_url"]):
            raise ValueError("Reference source must be an http(s) URL")
        starters = self.campaign_starters.get(item["blueprint_id"], [])
        if item["starter_id"] and item["starter_id"] not in {starter["id"] for starter in starters}:
            raise ValueError("Unknown campaign starter for this blueprint")
        if item["receptor"]:
            receptor = campaign_structure_path(item["receptor"], "Receptor")
            item["receptor"] = receptor.relative_to(regen.ROOT).as_posix()
        if not isinstance(data.get("experiment_ids", []), list) or not isinstance(data.get("model_bundle_ids", []), list):
            raise ValueError("Linked experiment and model bundle IDs must be lists")
        experiment_ids = data.get("experiment_ids", [])
        model_bundle_ids = data.get("model_bundle_ids", [])
        if len(experiment_ids) > 20 or len(model_bundle_ids) > 20:
            raise ValueError("A campaign may link at most 20 experiment cards and 20 model bundles")
        experiment_ids = [text_field({"id": value}, "id", maximum=96) for value in experiment_ids]
        model_bundle_ids = [text_field({"id": value}, "id", maximum=255) for value in model_bundle_ids]
        if len(set(experiment_ids)) != len(experiment_ids) or len(set(model_bundle_ids)) != len(model_bundle_ids):
            raise ValueError("Linked experiment and model bundle IDs must be unique")
        if experiment_ids:
            valid_ids = {record["experiment_id"] for record in self.experiments()["experiments"]
                         if record["validation_status"] == "valid"}
            if set(experiment_ids) - valid_ids:
                raise ValueError("Campaign links must reference currently valid experiment cards")
        if model_bundle_ids:
            verified_ids = {record["bundle_id"] for record in ectogenesis_artifacts(ECTOGENESIS_MODEL_ROOT).get("bundles", [])
                            if record.get("verified") is True}
            if set(model_bundle_ids) - verified_ids:
                raise ValueError("Campaign links must reference currently receipt-verified model bundles")
        center = [bounded_number(data.get(f"center_{axis}", 0), -10000, 10000, f"Box center {axis}") for axis in "xyz"]
        size = [bounded_number(data.get(f"size_{axis}", 20), 1, 80, f"Box size {axis}") for axis in "xyz"]
        with self.lock:
            if not any(b["id"] == item["blueprint_id"] for b in self.store["blueprints"]):
                raise ValueError("Unknown blueprint")
            old = next((x for x in self.store["campaigns"] if x["id"] == supplied_id), None)
            if old and old["blueprint_id"] != item["blueprint_id"]:
                raise ValueError("A campaign cannot be moved to another blueprint")
            previous_evidence = {entry.get("axis_id"): entry for entry in (old or {}).get("evidence", [])}
            incoming_evidence = data.get("evidence")
            if incoming_evidence is None:
                incoming_evidence = list(previous_evidence.values())
            if not isinstance(incoming_evidence, list):
                raise ValueError("Campaign evidence must be a list")
            submitted_evidence = {}
            for entry in incoming_evidence:
                if not isinstance(entry, dict):
                    raise ValueError("Each evidence entry must be an object")
                axis_id = text_field(entry, "axis_id", maximum=64)
                if axis_id in submitted_evidence:
                    raise ValueError("Evidence axes must be unique")
                submitted_evidence[axis_id] = entry
            framework = self.campaign_frameworks.get(item["blueprint_id"], [])
            known_axes = {axis["id"] for axis in framework}
            if set(submitted_evidence) - known_axes:
                raise ValueError("Evidence contains an axis not defined for this blueprint")
            evidence = []
            for axis in framework:
                entry = submitted_evidence.get(axis["id"], {})
                status = text_field(entry, "status", "not assessed", 64) or "not assessed"
                if status not in EVIDENCE_STATUS:
                    raise ValueError(f"Unknown evidence status for {axis['label']}")
                saved = {"axis_id": axis["id"], "status": status}
                for field in EVIDENCE_FIELDS[1:]:
                    saved[field] = text_field(entry, field, maximum=3000)
                if saved["source_url"] and not public_url(saved["source_url"]):
                    raise ValueError(f"Evidence source for {axis['label']} must be an http(s) URL")
                evidence.append(saved)
            incoming_records = data.get("evidence_records", (old or {}).get("evidence_records", []))
            if not isinstance(incoming_records, list) or len(incoming_records) > 100:
                raise ValueError("Campaign source observations must be a list of at most 100 records")
            evidence_records = []
            record_ids = set()
            for index, entry in enumerate(incoming_records):
                if not isinstance(entry, dict):
                    raise ValueError("Each source observation must be an object")
                axis_id = text_field(entry, "axis_id", maximum=64)
                if axis_id not in known_axes:
                    raise ValueError(f"Source observation {index + 1} references an unknown evidence axis")
                record = {"axis_id": axis_id}
                for field in EVIDENCE_RECORD_FIELDS:
                    record[field] = text_field(entry, field, maximum=3000 if field in {"notes", "source_url"} else 800)
                if record["source_type"] not in {"publication", "preprint", "dataset", "trial_registry", "patent", "protocol", "other"}:
                    raise ValueError(f"Source observation {index + 1} has an unknown source type")
                if record["status"] not in EVIDENCE_STATUS:
                    raise ValueError(f"Source observation {index + 1} has an unknown source status")
                if record["direction"] not in {"supports", "contradicts", "mixed", "unclear"}:
                    raise ValueError(f"Source observation {index + 1} has an unknown direction")
                if not record["source_title"] and not record["source_url"]:
                    raise ValueError(f"Source observation {index + 1} needs a title or source URL")
                if record["source_url"] and not public_url(record["source_url"]):
                    raise ValueError(f"Source observation {index + 1} URL must be http(s)")
                digest = record["dataset_sha256"]
                if digest and not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                    raise ValueError(f"Source observation {index + 1} dataset hash must be a SHA-256 digest")
                record["record_id"] = text_field(entry, "record_id", maximum=64) or uuid.uuid4().hex
                if not re.fullmatch(r"[a-f0-9]{32}", record["record_id"]) or record["record_id"] in record_ids:
                    raise ValueError(f"Source observation {index + 1} has an invalid or duplicate record ID")
                record_ids.add(record["record_id"])
                evidence_records.append(record)
            item.update(
                id=old["id"] if old else uuid.uuid4().hex,
                evidence=evidence,
                evidence_records=evidence_records,
                experiment_ids=experiment_ids,
                model_bundle_ids=model_bundle_ids,
                center=center,
                size=size,
                created_utc=old["created_utc"] if old else regen.now(),
                updated_utc=regen.now(),
            )
            if old:
                self.store["campaigns"][self.store["campaigns"].index(old)] = item
            else:
                self.store["campaigns"].append(item)
            self.save_store()
            return copy.deepcopy(item)

    def note(self, data):
        item = {k: text_field(data, k) for k in ("blueprint_id", "title", "url", "claim", "species", "confounders")}
        kind = text_field(data, "kind")
        direction = text_field(data, "direction")
        if kind not in {"anecdote", "vendor claim", "personal observation", "paper", "preprint", "other"}:
            raise ValueError("Unknown source kind")
        if direction not in {"supports", "contradicts", "mixed", "unclear"}:
            raise ValueError("Unknown claim direction")
        if not item["claim"] or (item["url"] and not public_url(item["url"])):
            raise ValueError("Supply a claim and a valid http(s) source URL, when known")
        item.update(id=uuid.uuid4().hex, kind=kind, direction=direction, review_status="unreviewed", recorded_utc=regen.now(), origin="manually entered; URL not fetched")
        with self.lock:
            if not any(b["id"] == item["blueprint_id"] for b in self.store["blueprints"]):
                raise ValueError("Unknown blueprint")
            self.store["notes"].append(item)
            self.save_store()
            return copy.deepcopy(item)

    def research_record(self, data):
        """Append an immutable question, dataset-card, analysis-plan or rerun-spec revision."""
        record_type = text_field(data, "record_type", maximum=32)
        if record_type not in RESEARCH_RECORD_TYPES:
            raise ValueError("Unknown research record type")
        if record_type in fe.FROZEN_RECORD_TYPES:
            return self._frozen_record(record_type, data)
        blueprint_id = text_field(data, "blueprint_id", maximum=64)
        title = research_text(data.get("title"), "Research record title", 300)
        family_id = text_field(data, "family_id", maximum=64)
        supersedes_id = text_field(data, "supersedes_revision_id", maximum=64)
        content = validate_research_content(record_type, data.get("content"))
        try:
            content_hash = research_record_hash(record_type, title, content)
        except (TypeError, ValueError) as exc:
            raise ValueError("Research record must contain finite JSON values") from exc
        if len(json.dumps(content, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")) > 32_000:
            raise ValueError("Research record content exceeds 32 KB")
        with self.lock:
            if not any(item["id"] == blueprint_id for item in self.store["blueprints"]):
                raise ValueError("Unknown research area")
            family = [item for item in self.store["research_records"]
                      if item["family_id"] == family_id and item["blueprint_id"] == blueprint_id]
            if family_id:
                if not family or any(item["record_type"] != record_type for item in family):
                    raise ValueError("Revision family does not match a saved research record")
                latest = max(family, key=lambda item: item["revision_number"])
                if research_record_hash(latest["record_type"], latest["title"], latest["content"]) != latest["content_sha256"]:
                    raise ValueError("The current research revision failed its content hash check")
                if supersedes_id != latest["revision_id"]:
                    raise ValueError("Create a new revision from the current family revision")
                revision_number = latest["revision_number"] + 1
            else:
                if supersedes_id:
                    raise ValueError("A new research record cannot supersede an unrelated revision")
                family_id = uuid.uuid4().hex
                revision_number = 1
            dependencies = []
            if record_type == "analysis_plan":
                question = next((item for item in self.store["research_records"]
                                 if item["revision_id"] == content["question_revision_id"]
                                 and item["blueprint_id"] == blueprint_id
                                 and item["record_type"] == "question"), None)
                if question is None:
                    raise ValueError("Analysis plans must reference a saved question revision in this research area")
                if research_record_hash(question["record_type"], question["title"], question["content"]) != question["content_sha256"]:
                    raise ValueError("The linked question revision failed its content hash check")
                hypothesis_ids = {item["id"] for item in question["content"]["hypotheses"]}
                plan_hypothesis_ids = {item["hypothesis_id"] for item in content["alternatives"]}
                if not plan_hypothesis_ids.issubset(hypothesis_ids):
                    raise ValueError("Plan alternatives must use hypothesis IDs from the linked question")
                dataset_ids = set(content["dataset_revision_ids"])
                cards = [item for item in self.store["research_records"]
                         if item["revision_id"] in dataset_ids and item["blueprint_id"] == blueprint_id
                         and item["record_type"] == "dataset_card"]
                if len(cards) != len(dataset_ids):
                    raise ValueError("Analysis plans must reference saved dataset-card revisions in this research area")
                if any(research_record_hash(item["record_type"], item["title"], item["content"])
                       != item["content_sha256"] for item in cards):
                    raise ValueError("A linked dataset-card revision failed its content hash check")
                dependencies = [question["revision_id"], *sorted(dataset_ids)]
            record = {
                "revision_id": uuid.uuid4().hex,
                "family_id": family_id,
                "revision_number": revision_number,
                "record_type": record_type,
                "blueprint_id": blueprint_id,
                "title": title,
                "content": content,
                "content_sha256": content_hash,
                "supersedes_revision_id": supersedes_id or None,
                "dependency_revision_ids": dependencies,
                "record_state": "draft",
                "source_urls_fetched": False,
                "created_utc": regen.now(),
            }
            if record_type == "dataset_card":
                record["data_qualification_gaps"] = dataset_qualification_gaps(content)
            return self._append_research_record(record)

    def _append_research_record(self, record):
        with self.lock:
            self.store["research_records"].append(record)
            if len(self.store["research_records"]) > 1000:
                self.store["research_records"].pop()
                raise ValueError("This workspace has reached the 1000 research-revision limit")
            self.save_store()
            return copy.deepcopy(record)

    def _frozen_record(self, record_type, data):
        """Append a freeze, ledger event or receipt binding.

        The client supplies intent only. Every pin, hash chain link, clock and check
        result is computed here from the stored records and, for a binding, from one
        bounded read of the receipt file, so none of it can be asserted by the caller.
        """
        blueprint_id = text_field(data, "blueprint_id", maximum=64)
        title = research_text(data.get("title"), "Research record title", 300)
        if text_field(data, "family_id", maximum=64) or text_field(data, "supersedes_revision_id", maximum=64):
            raise ValueError("Freezes, access events and bindings are append-only and cannot be revised; "
                             "create a new plan revision and freeze it again")
        try:
            with self.lock:
                if not any(item["id"] == blueprint_id for item in self.store["blueprints"]):
                    raise ValueError("Unknown research area")
                state = {item["revision_id"]: item for item in self.research_record_state(blueprint_id)}
                dependencies, label = [], "recorded"
                if record_type == "plan_freeze":
                    request = fe.validate_freeze_request(data.get("content"))
                    plan = state.get(request["plan_revision_id"])
                    if plan is None or plan["record_type"] != "analysis_plan":
                        raise ValueError("Freeze a saved analysis-plan revision in this research area")
                    question = state.get(plan["content"]["question_revision_id"])
                    datasets = [state.get(value) for value in plan["content"]["dataset_revision_ids"]]
                    if question is None or any(item is None for item in datasets):
                        raise ValueError("The plan links a revision that is not saved in this research area")
                    content = fe.build_freeze_content(request, plan=plan, question=question,
                                                      datasets=datasets, frozen_utc=regen.now())
                    fe.validate_freeze_content(content)
                    dependencies = [plan["revision_id"], question["revision_id"],
                                    *sorted(item["revision_id"] for item in datasets)]
                    label = "frozen"
                else:
                    section = "access" if record_type == "holdout_access" else "binding"
                    request = (fe.validate_access_request(data.get("content")) if section == "access"
                               else fe.validate_binding_request(data.get("content")))
                    freeze = state.get(request["freeze_revision_id"])
                    if freeze is None or freeze["record_type"] != "plan_freeze":
                        raise ValueError("Attach this record to a saved plan freeze in this research area")
                    dependencies = [freeze["revision_id"]]
                    if section == "access":
                        events = [item for item in state.values() if item["record_type"] == "holdout_access"
                                  and item["content"].get("freeze_revision_id") == freeze["revision_id"]]
                        content = fe.build_access_content(request, freeze=freeze, events=events,
                                                          recorded_utc=regen.now())
                    else:
                        path = evaluation_receipt_path(request["receipt_path"])
                        raw = read_receipt_bytes(path)
                        digest = fe.sha256_bytes(raw)
                        if any(item["record_type"] == "evaluation_binding"
                               and item["content"].get("freeze_revision_id") == freeze["revision_id"]
                               and item["content"].get("receipt", {}).get("sha256") == digest
                               and item["content"].get("stage") == request["stage"]
                               for item in state.values()):
                            raise ValueError("This receipt is already bound to the freeze at this stage")
                        content = fe.build_binding_content(request, freeze=freeze, receipt_bytes=raw,
                                                           receipt_name=path.name, bound_utc=regen.now())
                        label = "bound"
                size = len(json.dumps(content, ensure_ascii=False, separators=(",", ":"),
                                      allow_nan=False).encode("utf-8"))
                if size > 64_000:
                    raise ValueError("Research record content exceeds 64 KB")
                record = {
                    "revision_id": uuid.uuid4().hex, "family_id": uuid.uuid4().hex, "revision_number": 1,
                    "record_type": record_type, "blueprint_id": blueprint_id, "title": title,
                    "content": content, "content_sha256": research_record_hash(record_type, title, content),
                    "supersedes_revision_id": None, "dependency_revision_ids": dependencies,
                    "record_state": label, "source_urls_fetched": False, "created_utc": regen.now(),
                }
                return self._append_research_record(record)
        except fe.FrozenEvaluationError as exc:
            raise ValueError(str(exc)) from exc

    def research_record_state(self, blueprint_id):
        with self.lock:
            records = [copy.deepcopy(item) for item in self.store["research_records"]
                       if item["blueprint_id"] == blueprint_id]
        for item in records:
            try:
                item["content_integrity_valid"] = (
                    research_record_hash(item["record_type"], item["title"], item["content"])
                    == item["content_sha256"])
            except (KeyError, TypeError, ValueError):
                item["content_integrity_valid"] = False
            if item.get("record_type") == "dataset_card" and isinstance(item.get("content"), dict):
                try:
                    item["data_qualification_gaps"] = dataset_qualification_gaps(item["content"])
                except (KeyError, TypeError):
                    item["data_qualification_gaps"] = ["Dataset-card content failed its structural check."]
            if item.get("record_type") == "analysis_plan" and isinstance(item.get("content"), dict):
                question_id = item["content"].get("question_revision_id")
                dataset_ids = item["content"].get("dataset_revision_ids", [])
                item["dependency_revision_ids"] = ([question_id] + dataset_ids
                                                    if isinstance(question_id, str)
                                                    and isinstance(dataset_ids, list)
                                                    and all(isinstance(value, str) for value in dataset_ids)
                                                    else [])
            else:
                item["dependency_revision_ids"] = []
        superseded = {item["supersedes_revision_id"] for item in records if item.get("supersedes_revision_id")}
        current_ids = {item["revision_id"] for item in records
                       if item["revision_id"] not in superseded and item["content_integrity_valid"]}
        for item in records:
            item["is_current_revision"] = item["revision_id"] not in superseded
            item["stale_dependency_revision_ids"] = [value for value in item.get("dependency_revision_ids", [])
                                                       if value not in current_ids]
        self._attach_freeze_assessments(records)
        return sorted(records, key=lambda item: (item["created_utc"], item["revision_number"]), reverse=True)

    @staticmethod
    def _attach_freeze_assessments(records):
        """Derive each freeze's pin resolution, ledger and claim state from its immutable records.

        Nothing here is stored: it is recomputed from the append-only records on every read, so a
        tampered ledger or a later plan revision shows up immediately instead of being cached.
        """
        by_id = {item["revision_id"]: item for item in records}
        events, bindings = {}, {}
        for item in records:
            content = item.get("content") if isinstance(item.get("content"), dict) else {}
            if item["record_type"] == "holdout_access":
                events.setdefault(content.get("freeze_revision_id"), []).append(item)
            elif item["record_type"] == "evaluation_binding":
                bindings.setdefault(content.get("freeze_revision_id"), []).append(item)
        for item in records:
            if item["record_type"] != "plan_freeze":
                continue
            try:
                pins = item["content"]["pins"]
                wanted = [(pins["plan"], "analysis_plan"), (pins["question"], "question"),
                          *[(pin, "dataset_card") for pin in pins["datasets"]]]
                missing, changed = [], []
                for pin, record_type in wanted:
                    found = by_id.get(pin["revision_id"])
                    if found is None or found["record_type"] != record_type:
                        missing.append(pin["revision_id"])
                    elif found["content_sha256"] != pin["content_sha256"] or not found["content_integrity_valid"]:
                        changed.append(pin["revision_id"])
                item["pins_resolve"] = {
                    "all_resolve": not missing and not changed, "missing_revision_ids": missing,
                    "changed_revision_ids": changed,
                    "plan_superseded_since_freeze": not by_id.get(pins["plan"]["revision_id"], {}).get(
                        "is_current_revision", True)}
                item["freeze_assessment"] = fe.assess_freeze(
                    item, events.get(item["revision_id"], []), bindings.get(item["revision_id"], []))
            except (KeyError, TypeError, AttributeError):
                item["pins_resolve"] = {"all_resolve": False, "missing_revision_ids": [],
                                        "changed_revision_ids": [], "plan_superseded_since_freeze": False}
                item["freeze_assessment"] = {
                    "claim_status": "assessment_failed", "violations": [], "bindings": [],
                    "record_supports_confirmatory_claim": False,
                    "ledger": {"n_events": 0, "head_sha256": None, "chain_valid": False,
                               "chain_problems": ["The stored freeze could not be assessed."],
                               "n_final_test_events": 0, "first_final_test_sequence": None},
                    "claim_limits": list(fe.CLAIM_LIMITS)}

    def research_record_page(self, blueprint_id, offset=0, limit=20):
        with self.lock:
            if not any(item["id"] == blueprint_id for item in self.store["blueprints"]):
                raise ValueError("Unknown research area")
        rows = self.research_record_state(blueprint_id)
        return {"records": rows[offset:offset + limit], "offset": offset, "limit": limit, "total": len(rows)}

    def state(self):
        tools = self.docking_tool_status()
        with self.lock:
            runs = []
            for entry in self.runs.iterdir():
                if entry.is_symlink() or not entry.is_dir():
                    continue
                if not (entry / "run.json").exists() and not (entry / "run.json").is_symlink():
                    continue
                run = _safe_read_run_json(self.runs, entry.name)
                if run is not None:
                    runs.append(run)
            runs.sort(key=lambda r: str(r.get("created_utc") or ""), reverse=True)
            record_counts = {blueprint["id"]: sum(1 for item in self.store["research_records"]
                                                  if item["blueprint_id"] == blueprint["id"])
                             for blueprint in self.store["blueprints"]}
            store_copy = {key: copy.deepcopy(val) for key, val in self.store.items() if key != "research_records"}
            return {
                **store_copy,
                "research_records": [],
                "research_record_counts": record_counts,
                "findings": copy.deepcopy(self.seed_findings),
                "runs": [
                    {
                        **{k: r.get(k) for k in ("id", "kind", "blueprint_id", "campaign_id", "created_utc", "status", "error", "summary")},
                        **({"role": r["parameters"]["role"]} if isinstance(r.get("parameters"), dict) and r["parameters"].get("role") else {}),
                    }
                    for r in runs[:100]
                ],
                "providers": [{"id": k, "name": v[0], "key_configured": bool(os.environ.get(v[1], "")) if v[1] else None, "key_required": v[2]} for k, v in PROVIDERS.items()],
                "campaign_frameworks": copy.deepcopy(self.campaign_frameworks),
                "campaign_starters": copy.deepcopy(self.campaign_starters),
                "rdkit_available": importlib.util.find_spec("rdkit") is not None,
                "docking_tools": {"vina": tools["vina"]["available"], "gnina": tools["gnina"]["available"], "details": tools},
            }

    def docking_tool_status(self, force=False):
        vina_path = shutil.which("vina")
        gnina_path = regen.CACHE / "gnina" / "gnina"
        try:
            st = gnina_path.stat()
            gnina_fp = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) if stat.S_ISREG(st.st_mode) else None
        except OSError:
            gnina_fp = None
        fingerprint = (vina_path, gnina_fp)
        with self.lock:
            cached = self._docking_status_cache
            if not force and cached and cached[0] == fingerprint:
                return copy.deepcopy(cached[1])
        current = {
            "vina": regen.probe_executable(vina_path),
            "gnina": regen.probe_executable(gnina_path if gnina_fp is not None else None, regen.GNINA_ASSET_SHA256),
        }
        if gnina_fp is None:
            current["gnina"]["error"] = "not installed in the research runtime"
        with self.lock:
            self._docking_status_cache = (fingerprint, current)
            return copy.deepcopy(current)

    def run_page(self, blueprint_id, offset=0, limit=50):
        with self.lock:
            rows = []
            for entry in self.runs.iterdir():
                if entry.is_symlink() or not entry.is_dir():
                    continue
                if not (entry / "run.json").exists() and not (entry / "run.json").is_symlink():
                    continue
                run = _safe_read_run_json(self.runs, entry.name)
                if run is not None:
                    rows.append(run)
        rows = sorted((r for r in rows if r.get("blueprint_id") == blueprint_id), key=lambda r: str(r.get("created_utc") or ""), reverse=True)
        summaries = [
            {
                **{k: r.get(k) for k in ("id", "kind", "blueprint_id", "campaign_id", "created_utc", "status", "error", "summary")},
                **({"role": r["parameters"]["role"]} if isinstance(r.get("parameters"), dict) and r["parameters"].get("role") else {}),
            }
            for r in rows[offset:offset + limit]
        ]
        return {"runs": summaries, "offset": offset, "limit": limit, "total": len(rows)}

    def experiments(self):
        """List validated experiment records discoverable under studies/ only."""
        studies_root = (HOME / "studies").resolve()
        cards = []
        validator = experiment_manifest_tools()
        for path in sorted((HOME / "studies").glob("**/experiment.json")):
            if len(cards) >= 100 or path.is_symlink():
                continue
            try:
                manifest_path = path.resolve(strict=True)
                manifest_path.relative_to(studies_root)
                snapshot = validator.validate_experiment_manifest_snapshot(manifest_path, repo_root=HOME)
                document = snapshot.document
                cached_outputs = snapshot.analysis_outputs
                artifacts = {artifact["id"]: artifact for artifact in document["artifacts"]}
                summary = None
                annotation_pilots = []
                annotation_reviews = []
                tables = []
                artifact_warnings = []

                def _warn(artifact_id, reason):
                    artifact_warnings.append({"artifact_id": artifact_id, "reason": reason})
                    _log_event(
                        "study_artifact_skipped",
                        experiment_id=document["experiment_id"],
                        artifact_id=artifact_id,
                        reason=reason,
                    )

                def _local_bytes(artifact):
                    if artifact["kind"] == "analysis_output" and artifact["id"] in cached_outputs:
                        return cached_outputs[artifact["id"]]
                    return validator._artifact_bytes(HOME, document["repository_id"], artifact)

                result_id = document["modeling"].get("result_artifact_id")
                result_artifact = artifacts.get(result_id)
                if result_artifact and result_artifact["kind"] == "analysis_output":
                    raw = _local_bytes(result_artifact)
                    if raw is not None and len(raw) <= 2_000_000:
                        try:
                            summary = json.loads(raw.decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            summary = None
                            _warn(result_artifact["id"], "result_summary_invalid_json")
                for artifact in document["artifacts"]:
                    if (artifact.get("repository") != document["repository_id"]
                            or artifact.get("kind") != "analysis_output"
                            or not artifact.get("id", "").startswith("organoid-pilot-plan-")):
                        continue
                    raw = _local_bytes(artifact)
                    if raw is None or len(raw) > 1_000_000:
                        _warn(artifact["id"], "pilot_plan_unavailable_or_oversized")
                        continue
                    try:
                        pilot_plan = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        _warn(artifact["id"], "pilot_plan_invalid_json")
                        continue
                    if not isinstance(pilot_plan, dict):
                        _warn(artifact["id"], "pilot_plan_invalid_schema")
                        continue
                    selection = pilot_plan.get("selection")
                    if (pilot_plan.get("schema_version") != 1 or not isinstance(selection, dict)
                            or pilot_plan.get("masks_generated") is not False
                            or pilot_plan.get("biological_results_generated") is not False):
                        _warn(artifact["id"], "pilot_plan_invalid_schema")
                        continue
                    annotation_pilots.append({
                        "pilot_id": str(pilot_plan.get("pilot_id", "unidentified pilot"))[:120],
                        "purpose": str(pilot_plan.get("purpose", ""))[:300],
                        "timepoint_h": selection.get("timepoint_h"),
                        "n_unique_frames": selection.get("n_unique_frames"),
                        "n_round1_tasks": selection.get("n_round1_tasks"),
                        "n_round2_concealed_repeat_tasks": selection.get("n_round2_concealed_repeat_tasks"),
                        "n_total_tasks": selection.get("n_total_tasks"),
                        "n_development_source_groups_represented": selection.get("n_development_source_groups_represented"),
                        "final_test_group_excluded": selection.get("final_test_group_excluded") is True,
                        "blinding_limit": str(pilot_plan.get("blinding_limit", ""))[:500],
                    })
                for artifact in document["artifacts"]:
                    artifact_id = artifact.get("id", "")
                    prefix = "organoid-review-audit-report-"
                    if (artifact.get("repository") != document["repository_id"]
                            or artifact.get("kind") != "analysis_output"
                            or not artifact_id.startswith(prefix)):
                        continue
                    raw = _local_bytes(artifact)
                    if raw is None or len(raw) > 1_000_000:
                        _warn(artifact_id, "review_audit_unavailable_or_oversized")
                        continue
                    try:
                        report = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        _warn(artifact_id, "review_audit_invalid_json")
                        continue
                    audit_id = artifact_id[len(prefix):]
                    if (not isinstance(report, dict) or report.get("schema_version") != 1
                            or report.get("activity") != "manual_annotation_repeat_audit"
                            or report.get("audit_id") != audit_id
                            or report.get("biological_results_generated") is not False
                            or not isinstance(report.get("n_annotated_tasks"), int)
                            or isinstance(report.get("n_annotated_tasks"), bool)
                            or not isinstance(report.get("n_repeat_pairs_scored"), int)
                            or isinstance(report.get("n_repeat_pairs_scored"), bool)
                            or not isinstance(report.get("n_repeat_pairs_with_distinct_annotator_ids"), int)
                            or isinstance(report.get("n_repeat_pairs_with_distinct_annotator_ids"), bool)):
                        _warn(artifact_id, "review_audit_invalid_schema")
                        continue
                    n_dispositioned = report.get("n_dispositioned_tasks", 0)
                    n_disposition_revisions = report.get("disposition_revision_count", 0)
                    n_total_tasks = report.get("n_total_tasks")
                    n_superseded_masks = report.get("n_superseded_mask_tasks", 0)
                    n_saved_masks = report.get("n_tasks_with_saved_masks", report["n_annotated_tasks"])
                    disposition_counts = report.get("disposition_counts", {
                        "no_visible_target": 0, "ambiguous": 0, "occluded": 0,
                        "cropped": 0, "unusable": 0,
                    })
                    valid_disposition_codes = {"no_visible_target", "ambiguous", "occluded", "cropped", "unusable"}
                    if (isinstance(n_dispositioned, bool) or not isinstance(n_dispositioned, int)
                            or not 0 <= n_dispositioned <= 100_000
                            or isinstance(n_total_tasks, bool) or not isinstance(n_total_tasks, int)
                            or not 0 <= report["n_annotated_tasks"] <= n_total_tasks
                            or report["n_annotated_tasks"] + n_dispositioned > n_total_tasks
                            or isinstance(n_superseded_masks, bool)
                            or not isinstance(n_superseded_masks, int)
                            or not 0 <= n_superseded_masks <= n_dispositioned
                            or isinstance(n_saved_masks, bool) or not isinstance(n_saved_masks, int)
                            or n_saved_masks != report["n_annotated_tasks"] + n_superseded_masks
                            or n_saved_masks > n_total_tasks
                            or isinstance(n_disposition_revisions, bool)
                            or not isinstance(n_disposition_revisions, int)
                            or not n_dispositioned <= n_disposition_revisions <= 100_000
                            or not isinstance(disposition_counts, dict)
                            or set(disposition_counts) != valid_disposition_codes
                            or any(isinstance(value, bool) or not isinstance(value, int) or value < 0
                                   for value in disposition_counts.values())
                            or sum(disposition_counts.values()) != n_dispositioned):
                        _warn(artifact_id, "review_audit_inconsistent_counts")
                        continue
                    annotation_reviews.append({
                        "audit_id": audit_id,
                        "n_annotated_tasks": report["n_annotated_tasks"],
                        "n_dispositioned_tasks": n_dispositioned,
                        "n_tasks_with_saved_masks": n_saved_masks,
                        "n_superseded_mask_tasks": n_superseded_masks,
                        "n_disposition_revisions": n_disposition_revisions,
                        "disposition_counts": disposition_counts,
                        "n_repeat_pairs_scored": report["n_repeat_pairs_scored"],
                        "n_repeat_pairs_with_distinct_annotator_ids": report[
                            "n_repeat_pairs_with_distinct_annotator_ids"],
                        "annotation_review_needed": report.get("annotation_review_needed") is True,
                        "interpretation": str(report.get("interpretation", ""))[:600],
                    })
                for artifact in document["artifacts"]:
                    if (artifact.get("repository") != document["repository_id"]
                            or Path(artifact.get("member_path", artifact["path"])).suffix.lower() != ".csv"
                            or artifact["kind"] not in {"raw_assay_data", "analysis_output"}):
                        continue
                    raw = _local_bytes(artifact)
                    if raw is None or len(raw) > 2_000_000:
                        _warn(artifact["id"], "csv_table_unavailable_or_oversized")
                        continue
                    try:
                        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
                        columns = (reader.fieldnames or [])[:24]
                        rows = []
                        total_rows = 0
                        for row in reader:
                            total_rows += 1
                            if len(rows) < 100:
                                rows.append({key: row.get(key, "") or "Not reported" for key in columns})
                        if columns:
                            tables.append({"artifact_id": artifact["id"], "columns": columns, "rows": rows,
                                           "total_rows": total_rows, "truncated": total_rows > len(rows)})
                    except (UnicodeDecodeError, csv.Error):
                        _warn(artifact["id"], "csv_table_invalid")
                        continue
                cards.append({
                    "experiment_id": document["experiment_id"],
                    "title": document["title"],
                    "question": document["question"],
                    "model_system": document["scope"]["model_system"],
                    "claim_boundary": document["scope"]["claim_boundary"],
                    "design": document["design"],
                    "developmental_context": document.get("developmental_context"),
                    "assays": document["assays"],
                    "validation_endpoints": document.get("validation_endpoints", []),
                    "modeling": document["modeling"],
                    "calibration": document["calibration"],
                    "environmental_conditions": document.get("environmental_conditions", []),
                    "analysis_history": document.get("analysis_history", []),
                    "current_analysis_by_kind": document.get("current_analysis_by_kind", {}),
                    "limitations": document["limitations"],
                    "artifacts": [{"id": item["id"], "kind": item["kind"], "description": item["description"],
                                   "uri": item.get("uri"), "local": item.get("repository") == document["repository_id"],
                                   "previewable": item.get("repository") == document["repository_id"]
                                   and Path(item.get("member_path", item["path"])).suffix.lower()
                                   in {".json", ".csv", ".md", ".txt", ".pdf", ".xlsx", ".png"}}
                                  for item in document["artifacts"]],
                    "summary": summary,
                    "annotation_pilots": annotation_pilots,
                    "annotation_reviews": annotation_reviews,
                    "tables": tables,
                    "artifact_warnings": artifact_warnings,
                    "manifest_path": manifest_path.relative_to(HOME).as_posix(),
                    "validation_status": "valid",
                })
            except (Exception, SystemExit) as exc:
                # The CLI validator exits when a dependency is missing. Keep the
                # HTTP worker alive and retain a visibly invalid source card.
                fallback = {}
                try:
                    fallback = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    pass
                cards.append({"experiment_id": fallback.get("experiment_id", path.parent.name),
                              "title": fallback.get("title", path.parent.name),
                              "manifest_path": path.relative_to(HOME).as_posix(),
                              "validation_status": "invalid",
                              "validation_error": str(exc)[:1000]})
        return {"experiments": cards, "count": len(cards),
                "discovery_scope": "Validated experiment.json files beneath studies/ only; linked local artifacts must match declared hashes and byte counts."}

    def experiment_artifact(self, experiment_id, artifact_id):
        """Read one declared local artifact from a currently valid study manifest."""
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,95}", experiment_id):
            raise ValueError("Invalid experiment ID")
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,63}", artifact_id):
            raise ValueError("Invalid artifact ID")
        studies_root = (HOME / "studies").resolve()
        validator = experiment_manifest_tools()
        for path in studies_root.glob("**/experiment.json"):
            if path.is_symlink():
                continue
            try:
                manifest_path = path.resolve(strict=True)
                manifest_path.relative_to(studies_root)
                if not manifest_path.is_file() or manifest_path.stat().st_size > 1_000_000:
                    continue
                preview_doc = json.loads(manifest_path.read_text(encoding="utf-8"))
                if not isinstance(preview_doc, dict) or preview_doc.get("experiment_id") != experiment_id:
                    continue
                snapshot = validator.validate_experiment_manifest_snapshot(manifest_path, repo_root=HOME)
                document = snapshot.document
            except Exception:
                continue
            if document["experiment_id"] != experiment_id:
                continue
            artifact = next((item for item in document["artifacts"] if item["id"] == artifact_id), None)
            if artifact is None or artifact.get("repository") != document["repository_id"]:
                raise ValueError("Artifact is not a declared local artifact for this experiment")
            content = (
                snapshot.analysis_outputs[artifact_id]
                if artifact["kind"] == "analysis_output" and artifact_id in snapshot.analysis_outputs
                else validator._artifact_bytes(HOME, document["repository_id"], artifact)
            )
            if content is None or len(content) > 20_000_000:
                raise ValueError("Artifact is unavailable or exceeds the 20 MB preview limit")
            suffix = Path(artifact.get("member_path", artifact["path"])).suffix.lower()
            if suffix not in {".json", ".csv", ".md", ".txt", ".pdf", ".xlsx", ".png"}:
                raise ValueError("Artifact type is not available through the research view")
            return content, mimetypes.guess_type("artifact" + suffix)[0] or "application/octet-stream"
        raise ValueError("Unknown or invalid experiment")

    def save_run(self, path, run):
        with self.lock:
            temp = path / "run.tmp"
            write_json(temp, redact(run))
            temp.replace(path / "run.json")

    def run(self, run_id):
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("Invalid run ID")
        with self.lock:
            path = self.runs / run_id
            result = _safe_read_run_json(self.runs, run_id)
            if result is None:
                raise FileNotFoundError(run_id)
            result["artifacts"] = {name: (path / name).is_file() for name in ("submission.json", "manifest.json", "result.json")}
            return copy.deepcopy(result)

    def submit(self, data):
        kind = data.get("kind")
        if kind not in KINDS:
            raise ValueError("Unknown job type")
        blueprint_id = text_field(data, "blueprint_id", maximum=64)
        campaign_id = text_field(data, "campaign_id", maximum=64)
        with self.lock:
            if not any(b["id"] == blueprint_id for b in self.store["blueprints"]):
                raise ValueError("Unknown blueprint")
            campaign = copy.deepcopy(next((c for c in self.store["campaigns"] if c["id"] == campaign_id and c["blueprint_id"] == blueprint_id), None)) if campaign_id else None
        if campaign_id and campaign is None:
            raise ValueError("Unknown campaign for this blueprint")
        params = {"kind": kind, "blueprint_id": blueprint_id}
        if kind == "docking":
            if campaign is None:
                raise ValueError("Save or select a campaign before docking")
            engine = text_field(data, "engine", maximum=16)
            if engine not in {"vina", "gnina"}:
                raise ValueError("Docking engine must be Vina or GNINA")
            tool_status = self.docking_tool_status(force=False)[engine]
            if not tool_status["available"]:
                raise ValueError(f"{engine.upper()} is unavailable: {tool_status['error']}")
            receptor = campaign_structure_path(campaign["receptor"], "Receptor") if campaign["receptor"] else None
            if receptor is None:
                raise ValueError("Add a prepared receptor .pdbqt file to the campaign first")
            ligand = campaign_structure_path(text_field(data, "ligand", maximum=1000), "Ligand")
            role = text_field(data, "role", maximum=32)
            if role not in {"candidate", "known_active", "known_inactive", "reference_pose"}:
                raise ValueError("Choose candidate, known active, known inactive or reference pose")
            params.update(
                engine=engine,
                receptor=receptor.relative_to(regen.ROOT).as_posix(),
                ligand=ligand.relative_to(regen.ROOT).as_posix(),
                label=text_field(data, "label", maximum=200),
                role=role,
                center=campaign["center"],
                size=campaign["size"],
                exhaustiveness=bounded_int(data.get("exhaustiveness", 8), 1, 32),
                num_modes=bounded_int(data.get("num_modes", 9), 1, 20),
                cpu=bounded_int(data.get("cpu", 4), 1, 8),
                seed=bounded_int(data.get("seed", 42), 1, 2147483647),
            )
        elif kind == "search":
            params["query"] = text_field(data, "query", maximum=500)
            providers = data.get("providers", ["pubmed", "europepmc", "trials"])
            if not isinstance(providers, list) or not providers or len(providers) > 8 or any(not isinstance(p, str) or p not in PROVIDERS for p in providers):
                raise ValueError("Select 1-8 known providers")
            if not params["query"]:
                raise ValueError("Search query is required")
            params.update(providers=list(dict.fromkeys(providers)), limit=bounded_int(data.get("limit", 5), 1, 10))
        elif kind in {"compound", "neighbors"}:
            if importlib.util.find_spec("rdkit") is None:
                raise ValueError("RDKit is not installed in this runtime; molecule tools require the scientific workbench image")
            params["name"] = text_field(data, "name", maximum=200)
            if not params["name"]:
                raise ValueError("Compound name or CID is required")
            params["threshold"] = bounded_int(data.get("threshold", 90), 80, 99)
        else:
            if importlib.util.find_spec("rdkit") is None:
                raise ValueError("RDKit is not installed in this runtime; molecule tools require the scientific workbench image")
            params["smiles"] = text_field(data, "smiles", maximum=2000)
            molecule(params["smiles"])
            if kind == "compare":
                params["candidate"] = text_field(data, "candidate", maximum=2000)
                molecule(params["candidate"])
            if kind == "conformers":
                params.update(seed=bounded_int(data.get("seed", 42), 0, 2147483647), conformers=bounded_int(data.get("conformers", 5), 1, 10), max_iters=500)
            if kind == "variants":
                params["max_mw"] = bounded_int(data.get("max_mw", 600), 50, 2000)
                params["max_tpsa"] = bounded_int(data.get("max_tpsa", 160), 0, 500)
        if campaign_id:
            params["campaign_id"] = campaign_id
        with self.lock:
            if self.pending >= 8:
                raise ValueError("Queue is full; wait for current runs")
            blueprint = copy.deepcopy(next((b for b in self.store["blueprints"] if b["id"] == blueprint_id), None))
            if blueprint is None:
                raise ValueError("Unknown blueprint")
            campaign = copy.deepcopy(next((c for c in self.store["campaigns"] if c["id"] == campaign_id and c["blueprint_id"] == blueprint_id), None)) if campaign_id else None
            if campaign_id and campaign is None:
                raise ValueError("Unknown campaign for this blueprint")
            self.pending += 1
            try:
                run_id = uuid.uuid4().hex
                path = self.runs / run_id
                path.mkdir()
                created = regen.now()
                context = {"schema_version": 1, "submitted_utc": created, "blueprint": blueprint, "campaign": campaign, "parameters": params}
                snapshot_bytes = json.dumps(redact(context), ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
                (path / "submission.json").write_bytes(snapshot_bytes)
                run = {"id": run_id, "kind": kind, "blueprint_id": blueprint_id, "campaign_id": campaign_id or None, "created_utc": created, "status": "queued", "parameters": params, "submission_sha256": hashlib.sha256(snapshot_bytes).hexdigest()}
                self.save_run(path, run)
                self.executor.submit(self.execute, path, copy.deepcopy(run))
            except Exception:
                self.pending -= 1
                raise
            return copy.deepcopy(run)

    def snapshot(self, path, provider, raw):
        file = path / f"{provider}.json"
        write_json(file, redact(raw))
        receipt = regen.record("desk-fetch", {"provider": provider, "run_id": path.name, "snapshot": "JSON reserialized with configured credentials redacted"}, [file])
        return {"file": file.name, "sha256": regen.sha256_file(file), "receipt": receipt.name}

    def chemical_rows(self, path, pairs, parent=None):
        from rdkit.Chem import Draw
        rows = []
        for index, (mol, label) in enumerate(pairs):
            row = {"label": label, **describe(mol, parent)}
            filename = f"molecule-{index}.png"
            Draw.MolToImage(mol, size=(520, 320)).save(path / filename)
            row["image"] = f"/api/artifact/{path.name}/{filename}"
            rows.append(row)
        return rows

    def compute(self, path, params):
        from rdkit import Chem, rdBase
        kind = params["kind"]
        parent = molecule(params["smiles"])
        common = {"rdkit_version": rdBase.rdkitVersion, "fingerprint": "Morgan radius=2, 2048 bits, chirality enabled", "interpretation": "Computed properties and structural hypotheses; no measured activity, safety, brain exposure or rejuvenation prediction"}
        if kind == "conformers":
            with (path / "input.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["id", "smiles"])
                writer.writerow(["candidate", Chem.MolToSmiles(parent)])
            compound_screen(["--input", str(path / "input.csv"), "--out", str(path / "conformers"), "--conformers", str(params["conformers"]), "--seed", str(params["seed"]), "--max-iters", "500"], regen.record)
            result = json.loads((path / "conformers" / "compounds.json").read_text(encoding="utf-8"))
            return {**common, **result, "molecules": self.chemical_rows(path, [(parent, "Input molecule")]),
                    "interpretation": "ETKDGv3 / MMFF94s conformer sampling. Relative energies only within this molecule; not docking, molecular dynamics or efficacy"}
        pairs = [(parent, "Reference")]
        if kind == "compare":
            pairs.append((molecule(params["candidate"]), "Submitted variant; unmeasured"))
        else:
            pairs.extend(enumerate_variants(parent))
        rows = self.chemical_rows(path, pairs, parent)
        for row in rows:
            row["delta"] = {k: round(row[k] - rows[0][k], 3) for k in ("mw", "logp", "tpsa", "hbd", "hba")}
            row["novelty"] = "Not checked against databases"
            if kind == "variants":
                row["passes_constraints"] = row["mw"] <= params["max_mw"] and row["tpsa"] <= params["max_tpsa"] and not row["pains"]
        return {**common, "molecules": rows, "enumeration": "Single fluoro, methyl or hydroxy replacement of aromatic C-H; up to 18 unique products. No synthesis or stability claim" if kind == "variants" else None,
                "message": "No eligible aromatic C-H sites" if kind == "variants" and len(rows) == 1 else ""}

    def compounds(self, path, params):
        from rdkit import rdBase
        name = params["name"]
        namespace = "cid" if name.isdigit() else "name"
        props = "SMILES,ConnectivitySMILES,MolecularWeight,IUPACName,Title,InChIKey"
        base = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/"
        raw = fetch_json(base + f"{namespace}/{quote(name, safe='')}/property/{props}/JSON")
        snapshots = [self.snapshot(path, "pubchem-reference", raw)]
        records = raw.get("PropertyTable", {}).get("Properties", [])
        if not records:
            raise ProviderError("PubChem returned no compound records")
        reference = records[0]
        def _valid_cid(value):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ProviderError("PubChem returned an invalid compound CID")
            return value
        ref_cid = _valid_cid(reference.get("CID"))
        if params["kind"] == "neighbors":
            if len(records) > 1:
                raise ValueError("Name resolved to multiple structures; resolve the compound and use an exact CID for neighbor search")
            similar = fetch_json(base + f"fastsimilarity_2d/cid/{ref_cid}/property/{props}/JSON?" + urlencode({"Threshold": params["threshold"], "MaxRecords": 12}))
            snapshots.append(self.snapshot(path, "pubchem-neighbors", similar))
            records = [reference] + [x for x in similar.get("PropertyTable", {}).get("Properties", []) if x.get("CID") != ref_cid]
        reference_smiles = reference.get("SMILES") or reference.get("IsomericSMILES")
        try:
            parent = molecule(reference_smiles)
        except ValueError:
            parent = None
        rows = []
        run_root = path.resolve()
        for record in records[:13]:
            cid = _valid_cid(record.get("CID"))
            smiles = record.get("SMILES") or record.get("IsomericSMILES")
            row = {"label": record.get("Title") or str(cid), "cid": cid, "url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}",
                   "smiles": smiles or "", "record": record, "status": "database record"}
            try:
                mol = molecule(smiles)
                computed = self.chemical_rows(path, [(mol, row["label"])], parent)[0]
                old = path / "molecule-0.png"
                dest = path / f"pubchem-{cid}.png"
                if dest.resolve().parent != run_root:
                    raise ProviderError("PubChem artifact path escaped run directory")
                old.replace(dest)
                computed["image"] = f"/api/artifact/{path.name}/{dest.name}"
                row.update(computed, status="computed descriptors")
            except ValueError as exc:
                row["status"] = str(exc)
            rows.append(row)
        return {"molecules": rows, "snapshots": snapshots, "rdkit_version": rdBase.rdkitVersion, "identity_note": "Multiple database records match this name; inspect stereochemistry and choose an exact CID" if params["kind"] == "compound" and len(records) > 1 else "",
                "interpretation": "PubChem identity and structural neighbors, not shared biological effects. PubChem similarity and local Morgan similarity use different fingerprints"}

    def docking(self, path, params):
        receptor = campaign_structure_path(params["receptor"], "Receptor")
        ligand = campaign_structure_path(params["ligand"], "Ligand")
        receptor_copy = path / "receptor-input.pdbqt"
        ligand_copy = path / "ligand-input.pdbqt"
        shutil.copyfile(receptor, receptor_copy)
        shutil.copyfile(ligand, ligand_copy)
        suffix = ".sdf" if params["engine"] == "gnina" else ".pdbqt"
        output = path / f"poses{suffix}"
        runner = regen.run_gnina_docking if params["engine"] == "gnina" else regen.run_vina_docking
        options = {
            "center": tuple(params["center"]),
            "size": tuple(params["size"]),
            "exhaustiveness": params["exhaustiveness"],
            "num_modes": params["num_modes"],
            "cpu": params["cpu"],
            "seed": params["seed"],
            "raise_on_error": True,
            "emit_stdout": False,
        }
        if params["engine"] == "gnina":
            options["cnn_scoring"] = "rescore"
            gnina_status = self.docking_tool_status(force=False)["gnina"]
            if gnina_status.get("available") and gnina_status.get("sha256"):
                options["executable_sha256"] = gnina_status["sha256"]
        try:
            receipt = runner(str(receptor_copy), str(ligand_copy), str(output), **options)
        except regen.DockingError as exc:
            raise ValueError(redact(str(exc))[:4000]) from None
        except SystemExit as exc:
            detail = str(exc.code) if exc.code not in (None, 0) else "Docking engine stopped without a result"
            raise ValueError(redact(detail)[:4000]) from None
        metrics = {}
        if params["engine"] == "vina":
            try:
                for line in output.read_text(encoding="ascii", errors="ignore").splitlines():
                    match = re.match(r"REMARK VINA RESULT:\s*(-?\d+(?:\.\d+)?)", line)
                    if match:
                        metrics["vina_energy_kcal_mol"] = float(match.group(1))
                        break
            except OSError:
                pass
        else:
            try:
                from rdkit import Chem
                poses = Chem.SDMolSupplier(str(output), removeHs=False)
                first = next((mol for mol in poses if mol is not None), None)
                if first is not None:
                    for prop, key in (("minimizedAffinity", "minimized_affinity_kcal_mol"), ("CNNscore", "cnnscore"), ("CNNaffinity", "cnnaffinity")):
                        if first.HasProp(prop):
                            try:
                                metrics[key] = float(first.GetProp(prop))
                            except ValueError:
                                pass
            except Exception:
                metrics["score_note"] = "GNINA score properties could not be parsed; inspect the retained SDF"
        receipt["label"] = params["label"] or Path(params["ligand"]).stem
        receipt["role"] = params["role"]
        receipt["metrics"] = metrics
        receipt["output_artifact"] = f"/api/artifact/{path.name}/{output.name}"
        receipt["input_artifacts"] = [
            f"/api/artifact/{path.name}/{receptor_copy.name}",
            f"/api/artifact/{path.name}/{ligand_copy.name}",
        ]
        receipt["interpretation"] = (
            "Exploratory docking only. These scores are not measured binding, target engagement, "
            "cellular senolysis, mutation correction, tissue repair, efficacy, safety or anti-aging benefit. "
            "Vina and GNINA share method lineage; score agreement is not independent confirmation."
        )
        return receipt

    def execute(self, path, run):
        try:
            run["status"] = "running"
            self.save_run(path, run)
            try:
                params = run["parameters"]
                if run["kind"] == "search":
                    result = {"hits": [], "providers": []}
                    for provider in params["providers"]:
                        try:
                            raw, hits = search_provider(provider, params["query"], params["limit"])
                            snapshot = self.snapshot(path, provider, raw)
                            result["providers"].append({"provider": provider, "status": "ok", "count": len(hits), **snapshot})
                            for row in hits:
                                doi = (row.get("doi") or "").lower().replace("https://doi.org/", "")
                                row["duplicate_key"] = doi or row.get("pmid") or re.sub(r"\W", "", row["title"].lower())
                                row["retrieved_utc"] = regen.now()
                            result["hits"].extend(hits)
                        except (ProviderError, ValueError, KeyError, TypeError) as exc:
                            if not isinstance(exc, ProviderError):
                                _log_event("provider_schema_drift", run_id=run.get("id"), provider=provider, error_type=type(exc).__name__)
                            result["providers"].append({"provider": provider, "status": "error", "error": redact(str(exc)) if isinstance(exc, ProviderError) else "Unexpected provider response schema"})
                        run["result"] = result
                        self.save_run(path, run)
                    successes = sum(p["status"] == "ok" for p in result["providers"])
                    run["status"] = "complete" if successes == len(result["providers"]) else "partial" if successes else "failed"
                    run["summary"] = f"{len(result['hits'])} source records; {successes}/{len(result['providers'])} providers succeeded"
                elif run["kind"] in {"compound", "neighbors"}:
                    result = self.compounds(path, params)
                    run.update(status="complete", summary=f"{len(result['molecules'])} database structures")
                elif run["kind"] == "docking":
                    result = self.docking(path, params)
                    label = result.get("label") or "Ligand"
                    summary_score = next((f"{key} {value}" for key, value in result.get("metrics", {}).items() if isinstance(value, (int, float))), "score unavailable")
                    run.update(status="complete", summary=f"{label} · {params['engine'].upper()} · {params['role'].replace('_', ' ')} · {summary_score}")
                else:
                    result = self.compute(path, params)
                    run.update(status="complete", summary=f"{len(result.get('molecules', []))} computed structures")
                run["result"] = result
            except (ProviderError, ValueError) as exc:
                run.update(status="failed", error=redact(str(exc)))
            except Exception as exc:
                _log_event("run_execution_error", run_id=run.get("id"), kind=run.get("kind"), error_type=type(exc).__name__)
                run.update(status="failed", error=f"{type(exc).__name__}: run failed; raw exception suppressed to protect credentials")
            finally:
                run["finished_utc"] = regen.now()
                try:
                    params = run.get("parameters", {})
                    result = redact(run.get("result", {}))
                    write_json(path / "result.json", result)
                    write_json(path / "parameters.json", params)
                    inputs = {"submission.json": (path / "submission.json").read_bytes()} if (path / "submission.json").is_file() else {}
                    if run["kind"] == "docking":
                        for name in ("receptor-input.pdbqt", "ligand-input.pdbqt"):
                            input_path = path / name
                            if input_path.is_file():
                                inputs[name] = input_path.read_bytes()
                    versions = {"desk_implementation_sha256": regen.sha256_file(Path(__file__)), "rdkit": result.get("rdkit_version", "not recorded / lookup")}
                    if run["kind"] == "docking":
                        versions["docking_engine"] = result.get("version", params.get("engine", "unknown"))
                    manifest(path, "research-desk", params, inputs, versions)
                    report = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
                    report["outputs"].pop("run.json", None)
                    for artifact in path.rglob("*"):
                        if artifact.is_file() and artifact not in {path / "manifest.json", path / "run.json", path / "completion.json"}:
                            relative = artifact.relative_to(path).as_posix()
                            report["outputs"][relative] = {"sha256": regen.sha256_file(artifact), "bytes": artifact.stat().st_size}
                    write_json(path / "manifest.json", report)
                    regen.record("desk-run", {"run_id": run["id"], "kind": run["kind"], "status": run["status"]}, [path / "manifest.json", path / "result.json"])
                    write_json(path / "completion.json", redact({k: run.get(k) for k in ("id", "kind", "status", "summary", "error", "created_utc", "finished_utc")}))
                except Exception as exc:
                    _log_event("run_finalization_error", run_id=run.get("id"), error_type=type(exc).__name__)
                    run.update(status="failed", error=f"Provenance finalization failed: {type(exc).__name__}")
                    try:
                        write_json(path / "completion.json", redact({k: run.get(k) for k in ("id", "kind", "status", "summary", "error", "created_utc", "finished_utc")}))
                    except Exception as completion_exc:
                        _log_event("completion_write_error", run_id=run.get("id"), error_type=type(completion_exc).__name__)
                self.save_run(path, run)
        finally:
            with self.lock:
                self.pending -= 1

    def _verified_linked_research(self, campaigns):
        """Collect only freshly validated experiment outputs and receipt-bound model files."""
        experiment_ids = sorted({value for campaign in campaigns for value in campaign.get("experiment_ids", [])})
        bundle_ids = sorted({value for campaign in campaigns for value in campaign.get("model_bundle_ids", [])})
        files = {}
        total_bytes = 0

        def add_file(archive_path, raw, metadata):
            nonlocal total_bytes
            if len(raw) > ac.MAX_MEMBER_BYTES:
                raise ValueError("A selected research artifact exceeds the 20 MB dossier limit")
            if archive_path in files:
                if files[archive_path] != raw:
                    raise ValueError("Selected research artifacts have a conflicting archive path")
                return
            total_bytes += len(raw)
            if total_bytes > ac.MAX_TOTAL_BYTES:
                raise ValueError("Selected research artifacts exceed the dossier byte budget")
            files[archive_path] = raw
            metadata.append({"archive_path": archive_path, "sha256": hashlib.sha256(raw).hexdigest(),
                             "bytes": len(raw)})

        linked_experiments = []
        cards = {item["experiment_id"]: item for item in self.experiments()["experiments"]
                 if item.get("validation_status") == "valid"}
        validator = experiment_manifest_tools()
        for experiment_id in experiment_ids:
            card = cards.get(experiment_id)
            if card is None:
                raise ValueError(f"Selected experiment is no longer valid: {experiment_id}")
            manifest_path = Path(os.path.abspath(HOME / card["manifest_path"]))
            try:
                manifest_path.relative_to(HOME)
            except ValueError as exc:
                raise ValueError(f"Selected experiment manifest escapes the workbench: {experiment_id}") from exc
            snapshot = validator.validate_experiment_manifest_snapshot(manifest_path, repo_root=HOME)
            document = snapshot.document
            archived = []
            manifest_archive = f"linked-research/experiments/{experiment_id}/experiment.json"
            manifest_bytes = snapshot.manifest_bytes
            add_file(manifest_archive, manifest_bytes, archived)
            for artifact in document["artifacts"]:
                if artifact["kind"] != "analysis_output" or artifact.get("repository") != document["repository_id"]:
                    continue
                raw = snapshot.analysis_outputs.get(artifact["id"])
                if raw is None:
                    raise ValueError(f"Selected experiment output is unavailable: {artifact['id']}")
                suffix = Path(artifact.get("member_path", artifact["path"])).suffix.lower()
                archive_path = f"linked-research/experiments/{experiment_id}/outputs/{artifact['id']}{suffix}"
                add_file(archive_path, raw, archived)
            linked_experiments.append({"experiment_id": experiment_id, "title": document["title"],
                                       "manifest_path": card["manifest_path"],
                                       "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                                       "files": archived})

        linked_model_bundles = []
        if bundle_ids:
            model_root = Path(ECTOGENESIS_MODEL_ROOT)
            if model_root.is_symlink() or not model_root.is_dir():
                raise ValueError("Selected artificial-womb model bundle directory is unavailable")
            model_root_resolved = model_root.resolve(strict=True)
            for bundle_id in bundle_ids:
                try:
                    card = ectogenesis_artifact_bundle_by_id(model_root, bundle_id)
                except (FileNotFoundError, ValueError):
                    raise ValueError(f"Selected model bundle is no longer receipt-verified: {bundle_id}") from None
                bundle_dir = (model_root / bundle_id).resolve(strict=True)
                if bundle_dir.parent != model_root_resolved:
                    raise ValueError(f"Selected model bundle is no longer receipt-verified: {bundle_id}")
                archived = []
                receipt_path = bundle_dir / "receipt.json"
                if receipt_path.is_symlink() or not receipt_path.is_file() or receipt_path.stat().st_size > 512_000:
                    raise ValueError(f"Selected model receipt is unavailable: {bundle_id}")
                add_file(f"linked-research/model-bundles/{bundle_id}/receipt.json",
                         receipt_path.read_bytes(), archived)
                for filename in card.get("outputs", []):
                    if not isinstance(filename, str) or not ECTOGENESIS_ARTIFACT_NAME.fullmatch(filename):
                        raise ValueError(f"Selected model output name is invalid: {bundle_id}")
                    output_path = bundle_dir / filename
                    if (output_path.is_symlink() or not output_path.is_file()
                            or output_path.resolve(strict=True).parent != bundle_dir
                            or output_path.stat().st_size > 12_000_000):
                        raise ValueError(f"Selected model output is unavailable: {bundle_id}/{filename}")
                    add_file(f"linked-research/model-bundles/{bundle_id}/{filename}",
                             output_path.read_bytes(), archived)
                linked_model_bundles.append({"bundle_id": bundle_id, "bundle_kind": card["bundle_kind"],
                                             "files": archived})
        return {"experiments": linked_experiments, "model_bundles": linked_model_bundles}, files

    def _read_run_records(self):
        """Read each run.json once, never through a link, within the archive's per-file limit.

        Returns ``(records, excluded)``. A record that is unsafe, oversized, unreadable or whose
        ``id`` does not match its folder is left out of the dossier and listed in ``excluded`` so the
        dossier says it is incomplete instead of silently presenting fewer runs.
        """
        records, excluded = [], []
        for entry in sorted(self.runs.iterdir(), key=lambda item: item.name):
            if entry.is_symlink() or not entry.is_dir():
                continue
            target = entry / "run.json"
            if not target.exists() and not target.is_symlink():
                continue
            try:
                raw = ac.read_regular_file(self.runs, f"{entry.name}/run.json", limit=ac.MAX_MEMBER_BYTES)
                record = json.loads(raw.decode("utf-8"))
            except ac.SourceRefused as exc:
                excluded.append({"run_id": entry.name, "file": "run.json", "kind": exc.kind, "detail": exc.detail})
                continue
            except (UnicodeDecodeError, json.JSONDecodeError):
                excluded.append({"run_id": entry.name, "file": "run.json", "kind": "unreadable_json",
                                 "detail": "run.json is not UTF-8 JSON"})
                continue
            if not isinstance(record, dict) or record.get("id") != entry.name:
                excluded.append({"run_id": entry.name, "file": "run.json", "kind": "id_mismatch",
                                 "detail": "run.json is not an object whose id matches its folder"})
                continue
            records.append(record)
        return records, excluded

    def _read_submission(self, run_id):
        """``None`` when the run has no submission file; otherwise ``(bytes, None)`` or ``(None, problem)``."""
        path = self.runs / run_id / "submission.json"
        if not path.exists() and not path.is_symlink():
            return None
        try:
            return ac.read_regular_file(self.runs, f"{run_id}/submission.json", limit=ac.MAX_MEMBER_BYTES), None
        except ac.SourceRefused as exc:
            return None, {"kind": exc.kind, "detail": exc.detail}

    def export(self, blueprint_id, include_notes=False):
        with self.lock:
            blueprint = next(b for b in self.store["blueprints"] if b["id"] == blueprint_id)
            all_notes = [n for n in self.store["notes"] if n["blueprint_id"] == blueprint_id]
            notes = all_notes if include_notes else []
            campaigns = [c for c in self.store["campaigns"] if c["blueprint_id"] == blueprint_id]
            research_records = self.research_record_state(blueprint_id)
            runs, excluded_run_records = self._read_run_records()
            runs = sorted((r for r in runs if r.get("blueprint_id") == blueprint_id), key=lambda r: r["created_utc"])
        for run in runs:
            # One bounded read: the parsed snapshot and the hash that is compared come from the same bytes.
            submission = self._read_submission(run["id"])
            if submission is not None:
                raw, problem = submission
                if raw is None:
                    excluded_run_records.append({"run_id": run["id"], "file": "submission.json", **problem})
                    run["submission_sha256_valid"] = False
                else:
                    run["submission"] = json.loads(raw.decode("utf-8"))
                    run["submission_sha256_valid"] = hashlib.sha256(raw).hexdigest() == run.get("submission_sha256")
        parts = [f"# {blueprint['title']}", "Research hypothesis. Computational outputs, source reports, and demonstrated effects remain distinct."]
        for field in BLUEPRINT_FIELDS[2:]:
            parts.extend([f"## {field.replace('_', ' ').title()}", blueprint.get(field) or "Not specified"])
        findings = [f for f in self.seed_findings if f["blueprint_id"] == blueprint_id]
        parts.append("## Source-reviewed starting points")
        for finding in findings:
            parts.append(f"- {finding['claim']} {finding['boundary']} Source: {finding['url']}")
        parts.append("## Immutable research-design revisions")
        if research_records:
            for record in research_records:
                state = "current revision" if record["is_current_revision"] else "superseded revision"
                stale = ("; stale dependencies: " + ", ".join(record["stale_dependency_revision_ids"])
                         if record["stale_dependency_revision_ids"] else "")
                parts.append(f"- {record['record_type']} · {record['title']} · revision {record['revision_number']} · {state} · SHA-256 {record['content_sha256']}{stale}")
                if record["record_type"] == "plan_freeze" and "freeze_assessment" in record:
                    assessment, body = record["freeze_assessment"], record["content"]
                    parts.append(
                        f"  - Freeze status {body['freeze_status']}; claim state {assessment['claim_status']}; "
                        f"final-test groups sealed {len(body['split']['final_test_group_ids'])}; ledger events "
                        f"{assessment['ledger']['n_events']} (head {assessment['ledger']['head_sha256'] or 'none'}); "
                        f"pinned inputs resolve: {record['pins_resolve']['all_resolve']}; record supports a "
                        f"confirmatory claim: {assessment['record_supports_confirmatory_claim']}. This is "
                        "procedural bookkeeping, not a result or a review.")
                elif record["record_type"] == "evaluation_binding":
                    parts.append(
                        f"  - Binding {record['content']['binding_status']} at the {record['content']['stage']} "
                        f"stage for receipt {record['content']['receipt']['sha256']}.")
        else:
            parts.append("No question, dataset-card or analysis-plan revisions have been recorded.")
        parts.append("Citation URLs in these records are stored as references and were not fetched by ResearchDesk. Draft plans do not execute analyses or establish dataset eligibility.")
        parts.append("## Target-centered campaigns")
        for campaign in campaigns:
            parts.append(f"### {campaign['title']} - {campaign['target']}")
            parts.append(f"Hypothesis: {campaign['hypothesis']}\nEndpoint: {campaign['endpoint'] or 'Not specified'}\nFalsifier: {campaign['falsifier'] or 'Not specified'}")
            if campaign.get("reference_url"):
                parts.append(f"Reference ({campaign.get('evidence_stage') or 'stage not specified'}; {campaign.get('study_design') or 'design not specified'}): {campaign['reference_url']}")
            for item in campaign.get("evidence", []):
                axis = next((axis for axis in self.campaign_frameworks.get(blueprint_id, []) if axis["id"] == item["axis_id"]), {"label": item["axis_id"]})
                parts.append(f"- {axis['label']}: {item['status']}; {item.get('value') or 'no value recorded'} {item.get('unit', '')}; comparator: {item.get('comparator') or 'not recorded'}; timepoint: {item.get('timepoint') or 'not recorded'}; source: {item.get('source_url') or 'not recorded'}")
            for item in campaign.get("evidence_records", []):
                axis = next((axis for axis in self.campaign_frameworks.get(blueprint_id, []) if axis["id"] == item["axis_id"]), {"label": item["axis_id"]})
                parts.append(f"- Source observation · {axis['label']} · {item.get('source_type')} · {item.get('source_title') or item.get('source_url')} · {item.get('species') or 'species unreported'} / {item.get('stage_track') or 'stage unreported'} / {item.get('developmental_interval') or 'interval unreported'} · {item.get('outcome') or 'outcome unreported'}: {item.get('value') or 'value unreported'} {item.get('unit')}; comparator {item.get('comparator') or 'unreported'}; independent unit {item.get('independent_unit') or 'unreported'}; reported n {item.get('sample_size') or 'unreported'}; source status {item.get('status')}; direction {item.get('direction')}; license {item.get('license') or 'unreported'}; dataset SHA-256 {item.get('dataset_sha256') or 'not supplied'}; notes {item.get('notes') or 'none'}")
            if campaign.get("experiment_ids"):
                parts.append("Linked experiment cards: " + ", ".join(campaign["experiment_ids"]))
            if campaign.get("model_bundle_ids"):
                parts.append("Linked receipt-verified model bundles: " + ", ".join(campaign["model_bundle_ids"]))
            campaign_runs = [r for r in runs if r.get("campaign_id") == campaign["id"]]
            for run in campaign_runs:
                snapshot = run.get("submission", {}).get("campaign")
                frozen_title = snapshot.get("title") if snapshot else campaign["title"]
                parts.append(f"- {run['id']} | {run['kind']} | {run['status']} | submitted under: {frozen_title} | snapshot hash valid: {run.get('submission_sha256_valid', False)} | {run.get('summary', run.get('error', ''))}")
        if include_notes:
            parts.append("## Source notes (manually entered; not independently verified)")
            for note in notes:
                parts.append(f"- [{note['kind']}; {note['direction']}] {note['claim']}\n  Source: {note['url'] or 'not provided'}\n  Confounders: {note['confounders'] or 'not assessed'}")
        else:
            parts.append(f"## Private notes\n{len(all_notes)} manually entered note(s) excluded from this export.")
        parts.append("## Reproducible runs")
        for run in runs:
            parts.append(f"- {run['id']} | {run['kind']} | {run['status']} | {run.get('summary', run.get('error', ''))}")
            for h in run.get("result", {}).get("hits", []):
                parts.append(f"  - {h['title']} | {h['url']} | {h['evidence_type']}")
        public_parts = [f"# Discussion draft: {blueprint['title']}", "Human review required. This draft summarizes local research records and does not establish efficacy, safety or anti-aging benefit."]
        public_parts.extend(f"- {f['claim']} {f['boundary']} Source: {f['url']}" for f in findings)
        for campaign in campaigns:
            public_parts.append(f"## {campaign['title']}\nHypothesis: {campaign['hypothesis']}\nEndpoint: {campaign['endpoint'] or 'Not specified'}\nFalsifier: {campaign['falsifier'] or 'Not specified'}")
            if campaign.get("reference_url"):
                public_parts.append(f"Reference source: {campaign['reference_url']}")
            for item in campaign.get("evidence_records", []):
                public_parts.append(f"- Source metadata only · {item.get('source_title') or item.get('source_url')} · {item.get('species') or 'species unreported'} / {item.get('stage_track') or 'stage unreported'} · {item.get('outcome') or 'outcome unreported'} · independent unit {item.get('independent_unit') or 'unreported'} · reported n {item.get('sample_size') or 'unreported'} · status {item.get('status')} · source {item.get('source_url') or 'not supplied'}")
        for run in runs:
            public_parts.append(f"- Run {run['id']}: {run['kind']} / {run['status']} / {run.get('summary', run.get('error', ''))}; submission snapshot hash valid: {run.get('submission_sha256_valid', False)}")
        linked_research, _ = self._verified_linked_research(campaigns)
        if linked_research["experiments"] or linked_research["model_bundles"]:
            parts.append("## Selected verified experiment and model artifacts")
            for experiment in linked_research["experiments"]:
                parts.append(f"- Experiment {experiment['experiment_id']} · {experiment['title']} · {len(experiment['files'])} archived files including the validated manifest and local analysis outputs.")
                parts.extend(f"  - {file['archive_path']} · SHA-256 {file['sha256']} · {file['bytes']} bytes" for file in experiment["files"])
            for bundle in linked_research["model_bundles"]:
                parts.append(f"- Model bundle {bundle['bundle_id']} · {bundle['bundle_kind']} · receipt and {len(bundle['files'])-1} hash-matched outputs archived.")
                parts.extend(f"  - {file['archive_path']} · SHA-256 {file['sha256']} · {file['bytes']} bytes" for file in bundle["files"])
        return copy.deepcopy({
            "blueprint": blueprint, "campaigns": campaigns, "research_records": research_records,
            "findings": findings, "notes": notes, "notes_excluded": not include_notes, "runs": runs,
            "run_records_excluded": excluded_run_records,
            "linked_research": linked_research, "markdown": "\n\n".join(parts),
            "public_draft": "\n\n".join(public_parts), "exported_utc": regen.now(),
        })

    @staticmethod
    def _canonical_snapshot_declaration(run, declaration):
        """Whether every field needed for exact snapshot retention is canonical."""
        run_id = run.get("id")
        provider = declaration.get("provider")
        digest = declaration.get("sha256")
        receipt = declaration.get("receipt")
        return (run.get("kind") in {"search", "compound", "neighbors"}
                and isinstance(run_id, str) and re.fullmatch(r"[a-f0-9]{32}", run_id)
                and isinstance(provider, str) and DESK_SNAPSHOT_PROVIDER.fullmatch(provider)
                and declaration.get("file") == f"{provider}.json"
                and isinstance(digest, str) and SHA256_HEX.fullmatch(digest)
                and isinstance(receipt, str) and DESK_FETCH_RECEIPT_NAME.fullmatch(receipt))

    @staticmethod
    def _run_snapshot_declarations(run):
        """Return only snapshot/receipt references written by completed Desk fetch results."""
        result = run.get("result") if isinstance(run.get("result"), dict) else {}
        if run.get("kind") == "search":
            rows = [({**item, "provider": item.get("provider")} if isinstance(item, dict) else {})
                    for item in result.get("providers", []) if isinstance(item, dict) and item.get("status") == "ok"]
        elif run.get("kind") in {"compound", "neighbors"}:
            rows = []
            for item in result.get("snapshots", []):
                if isinstance(item, dict) and isinstance(item.get("file"), str):
                    rows.append({**item, "provider": Path(item["file"]).stem})
        else:
            return []
        declarations = []
        for item in rows:
            declarations.append({key: item.get(key) for key in ("provider", "file", "sha256", "receipt")})
        return declarations

    def _collect_run_source_lineage(self, collector, dossier):
        """Archive only canonical desk-fetch receipts named by retained Desk snapshot results."""
        lineage_runs = []
        for run in dossier["runs"]:
            if run.get("kind") not in {"search", "compound", "neighbors"}:
                continue
            run_id = run.get("id")
            # Missing and null receipt fields are legacy absence. Present non-string values remain
            # declarations so they are surfaced as malformed instead of downgraded to legacy archives.
            declarations = [item for item in self._run_snapshot_declarations(run)
                            if item.get("receipt") is not None]
            if not declarations:
                lineage_runs.append({"run_id": run_id, "declaration_status": "not_declared",
                                     "lineage_status": "unavailable", "snapshots": []})
                continue
            snapshots = []
            for declaration in declarations:
                provider = declaration.get("provider")
                filename = declaration.get("file")
                receipt_name = declaration.get("receipt")
                valid_snapshot = (isinstance(run_id, str) and re.fullmatch(r"[a-f0-9]{32}", run_id)
                                  and isinstance(provider, str) and DESK_SNAPSHOT_PROVIDER.fullmatch(provider)
                                  and filename == f"{provider}.json")
                snapshot_path = f"runs/{run_id}/{filename}" if valid_snapshot else None
                snapshot_bytes = collector.blobs.get(snapshot_path) if snapshot_path else None
                valid_receipt = isinstance(receipt_name, str) and DESK_FETCH_RECEIPT_NAME.fullmatch(receipt_name)
                receipt_path = f"run-source-lineage/{run_id}/{receipt_name}" if valid_receipt and valid_snapshot else None
                problems = []
                if not valid_snapshot:
                    problems.append({"kind": "unsafe_snapshot_reference",
                                     "detail": "snapshot declaration is not a canonical provider JSON file in this run"})
                elif snapshot_bytes is None:
                    problems.append({"kind": "snapshot_unavailable",
                                     "detail": "declared redacted snapshot was not collected"})
                if not valid_receipt:
                    malformed = receipt_name is not None and not isinstance(receipt_name, str)
                    problems.append({
                        "kind": "malformed_receipt_declaration" if malformed else "unsafe_receipt_reference",
                        "detail": ("receipt declaration must be a string when present; missing or null is legacy absence"
                                   if malformed else "receipt reference is not a canonical desk-fetch receipt name"),
                    })
                receipt_bytes = None
                if receipt_path is not None:
                    try:
                        receipt_bytes = ac.read_regular_file(regen.PROV, receipt_name,
                                                             limit=collector.max_member_bytes)
                    except ac.SourceRefused as exc:
                        problems.append({"kind": exc.kind, "detail": exc.detail})
                        collector.exclude(receipt_path, exc.kind, exc.detail)
                    else:
                        collector.add(receipt_path, receipt_bytes, run_source_receipt=True)
                if snapshot_bytes is None and snapshot_path is not None:
                    exclusion = {"path": snapshot_path, "kind": "snapshot_unavailable",
                                 "reason": "declared redacted snapshot was not collected"}
                    if exclusion not in collector.excluded:
                        collector.exclude(exclusion["path"], exclusion["kind"], exclusion["reason"])
                snapshots.append({
                    "provider": provider,
                    "declared_snapshot_sha256": declaration.get("sha256"),
                    "declared_receipt_name": receipt_name if valid_receipt else None,
                    "archived_snapshot_path": snapshot_path,
                    "archived_snapshot_sha256": (hashlib.sha256(snapshot_bytes).hexdigest()
                                                 if snapshot_bytes is not None else None),
                    "archived_receipt_path": receipt_path if receipt_bytes is not None else None,
                    "archived_receipt_sha256": (hashlib.sha256(receipt_bytes).hexdigest()
                                                if receipt_bytes is not None else None),
                    "collection_status": "unresolved" if problems else "collected",
                    "problems": problems,
                })
            lineage_runs.append({"run_id": run_id, "declaration_status": "declared",
                                 "lineage_status": ("incomplete" if any(item["problems"] for item in snapshots)
                                                    else "collected_unverified"),
                                 "snapshots": snapshots})
        dossier["run_source_lineage"] = {
            "schema_version": 1,
            "collection_status": ("incomplete" if any(item["lineage_status"] == "incomplete" for item in lineage_runs)
                                  else "complete"),
            "runs": lineage_runs,
            "attestation": "Receipts identify retained redacted, reserialized snapshots, not original wire bytes or source quality.",
        }

    def _collect_run(self, collector, run):
        """Add one run folder's files to ``collector``, each read once and never through a link.

        A file that is unsuitable (a symbolic link, a special file, over the per-file limit, or
        changed while being read) is left out and recorded as an exclusion, so the archive says it
        is incomplete instead of presenting a partial snapshot as whole.
        """
        run_id = run.get("id", "")
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            return
        run_dir = self.runs / run_id
        if not run_dir.is_dir():
            return
        try:
            names, refused = ac.walk_regular_files(run_dir, max_files=collector.max_members)
        except ac.CollectionError as exc:
            raise ValueError(f"Run {run_id} cannot be archived: {exc}") from None
        for relative, kind, detail in refused:
            collector.exclude(f"runs/{run_id}/{relative}", kind, detail)
        sources = {}
        for relative in names:
            if relative.endswith(".tmp"):
                continue
            try:
                sources[relative] = ac.read_regular_file(run_dir, relative, limit=collector.max_member_bytes)
            except ac.SourceRefused as exc:
                collector.exclude(f"runs/{run_id}/{relative}", exc.kind, exc.detail)
        receipt_bound_snapshots = {}
        for item in self._run_snapshot_declarations(run):
            if self._canonical_snapshot_declaration(run, item):
                receipt_bound_snapshots.setdefault(item["file"], set()).add(item["sha256"])
        declared = {}
        if "manifest.json" in sources:
            try:
                declared = json.loads(sources["manifest.json"].decode("utf-8")).get("outputs", {})
            except (AttributeError, UnicodeDecodeError, json.JSONDecodeError):
                declared = {}
            if not isinstance(declared, dict):
                declared = {}
        for relative, original in sources.items():
            source_sha256 = hashlib.sha256(original).hexdigest()
            if relative == "run.json":
                archived = json.dumps(redact(run), ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8")
            elif receipt_bound_snapshots.get(relative) == {source_sha256}:
                # Only a complete canonical declaration whose digest identifies these exact source bytes
                # can bypass normal redaction. Desk.snapshot already redacted these bytes; retaining them
                # exactly keeps the desk-fetch receipt output digest bound to the archived snapshot.
                archived = original
            else:
                archived, suffix = original, Path(relative).suffix.lower()
                if suffix in {".json", ".md", ".txt", ".csv"}:
                    try:
                        decoded = original.decode("utf-8")
                        parsed = json.loads(decoded) if suffix == ".json" else decoded
                        safe = redact(parsed)
                        archived = (json.dumps(safe, ensure_ascii=True, indent=2, allow_nan=False)
                                    if suffix == ".json" else safe).encode("utf-8")
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        pass
            expected = declared.get(relative)
            collector.add(f"runs/{run_id}/{relative}", archived, source_sha256=source_sha256,
                          listed_in_run_manifest=relative in declared,
                          source_matches_run_manifest=(relative in declared and isinstance(expected, dict)
                                                       and expected.get("sha256") == source_sha256))

    def _collect_rerun_specs(self, collector, records):
        """Pin current rerun specs and archive their workspace-referenced input and receipt bytes."""
        specs, issues = [], []
        too_many_emitted = False
        roots = (("data/", regen.DATA), ("studies/", HOME / "studies"),
                 ("projects/", regen.ROOT / "projects"))

        def add_issue(revision_id, field, kind, detail):
            if len(issues) >= MAX_RERUN_SPEC_ISSUES:
                return
            limit = max(1, MAX_RERUN_SPEC_ISSUE_CHARS)
            revision_id = revision_id if isinstance(revision_id, str) and revision_id else "unknown"
            field = field if field in {"input", "receipt", "spec"} else "spec"
            kind = kind if isinstance(kind, str) and kind else "unreadable"
            detail = detail if isinstance(detail, str) and detail else "no detail available"
            issues.append({"revision_id": revision_id[:limit], "field": field,
                           "kind": kind[:limit], "detail": detail[:limit]})

        for record in records:
            if (not isinstance(record, dict) or record.get("record_type") != "rerun_spec"
                    or not record.get("is_current_revision")):
                continue
            raw_revision_id = record.get("revision_id")
            revision_id = (raw_revision_id if isinstance(raw_revision_id, str) and raw_revision_id
                           else "unknown")
            if not isinstance(raw_revision_id, str) or not re.fullmatch(r"[0-9a-f]{32}", raw_revision_id):
                add_issue(revision_id, "spec", "invalid_revision_id",
                          "revision_id must be 32 lowercase hexadecimal characters")
                continue
            if not record.get("content_integrity_valid"):
                add_issue(revision_id, "spec", "invalid_spec",
                          "current rerun_spec revision does not hash to its content_sha256")
                continue
            try:
                spec = rerun_check.validate_record_spec(copy.deepcopy(record.get("content")))
            except rerun_check.RerunError as exc:
                add_issue(revision_id, "spec", "invalid_spec", str(exc)[:300])
                continue
            if len(specs) >= MAX_RERUN_SPECS:
                if not too_many_emitted:
                    too_many_emitted = True
                    add_issue(revision_id, "spec", "too_many_specs",
                              f"reproduction plans hold at most {MAX_RERUN_SPECS} rerun specs; "
                              "this and later current specs were omitted")
                continue
            pinned = copy.deepcopy(spec)
            candidate = copy.deepcopy(spec)
            planned = {}
            for field in ("input", "receipt"):
                path = pinned[field]["path"]
                workspace = next((entry for entry in roots if path.startswith(entry[0])), None)
                if workspace is None:
                    continue
                if path == "data/research-desk" or path.startswith("data/research-desk/"):
                    add_issue(revision_id, field, "private_desk_path",
                              "data/research-desk/ is the private Desk store and is not archived by rerun specs")
                    continue
                prefix, root = workspace
                archive_path = f"rerun/{revision_id}/{field}/{path.rsplit('/', 1)[-1]}"
                planned[field] = (archive_path, root, path[len(prefix):])
                candidate[field]["path"] = archive_path
            if planned:
                try:
                    rerun_check.validate_record_spec(candidate)
                except rerun_check.RerunError as exc:
                    add_issue(revision_id, "spec", "invalid_archive_path", str(exc)[:300])
                    continue
            for field, (archive_path, root, relative) in planned.items():
                item = pinned[field]
                try:
                    raw = ac.read_regular_file(root, relative, limit=collector.max_member_bytes)
                except ac.CollectionError as exc:
                    detail = getattr(exc, "detail", None) or str(exc)
                    if not isinstance(detail, str):
                        detail = str(detail)
                    add_issue(revision_id, field, getattr(exc, "kind", None) or "unreadable",
                              detail[:300])
                    continue
                if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                    add_issue(revision_id, field, "sha256_mismatch",
                              f"{item['path']} bytes do not match its declared SHA-256")
                    continue
                try:
                    collector.add(archive_path, raw, rerun_artifact=True)
                except ac.CollectionError as exc:
                    add_issue(revision_id, field, getattr(exc, "kind", None) or "unreadable",
                              str(exc)[:300])
                    continue
                item["path"] = archive_path
            specs.append(pinned)
        return specs, issues

    def export_archive(self, blueprint_id, include_notes=False):
        dossier = self.export(blueprint_id, include_notes=include_notes)
        linked_research, linked_files = self._verified_linked_research(dossier["campaigns"])
        if linked_research != dossier.get("linked_research"):
            raise ValueError("Selected linked research changed while the dossier was being prepared")
        # One collector applies the same name, duplicate, size and member-count rules to every entry.
        collector = ac.ArchiveCollector()
        for name, content in (("research_dossier.md", dossier["markdown"]), ("public_draft.md", dossier["public_draft"])):
            collector.add(name, content.encode("utf-8"))
        collector.add("research_records.json",
                      json.dumps({"schema_version": 1, "records": dossier["research_records"]},
                                 ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8"))
        for item in dossier.get("run_records_excluded", []):
            collector.exclude(f"runs/{item['run_id']}/{item['file']}", item["kind"], item["detail"])
        for run in dossier["runs"]:
            self._collect_run(collector, run)
        self._collect_run_source_lineage(collector, dossier)
        collector.add("dossier.json", json.dumps(dossier, ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8"))
        for archived_path, source_bytes in sorted(linked_files.items()):
            collector.add(archived_path, source_bytes, selected_research_artifact=True)
        rerun_specs, rerun_spec_issues = self._collect_rerun_specs(collector, dossier["research_records"])
        collector.add("reproduction-plan.json",
                      json.dumps(reproduction_plan(dossier, collector.rows, rerun_specs=rerun_specs,
                                                   rerun_spec_issues=rerun_spec_issues),
                                 ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8"))
        index_blob = json.dumps({"schema_version": 1, "notes_included": include_notes,
                                 "complete": collector.complete, "excluded": collector.excluded,
                                 "limits": collector.limits(), "files": collector.rows},
                                ensure_ascii=True, indent=2).encode("utf-8")
        collector.add("archive-index.json", index_blob, listed=False)
        return collector.write_zip()


def make_handler(desk):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RegenDesk/1"

        def log_message(self, fmt, *args):
            try:
                message = fmt % args if args else str(fmt)
            except Exception:
                message = str(fmt)
            _log_event("http_request", message=message)

        def send(self, status, data, content_type="application/json", extra_headers=None):
            if content_type == "application/json" and not isinstance(data, bytes):
                data = json.dumps(data, allow_nan=False).encode()
            if isinstance(data, str):
                data = data.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            csp = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
            if extra_headers:
                for hk, hv in extra_headers.items():
                    if hk.lower() == "content-security-policy":
                        csp = hv
                    else:
                        self.send_header(hk, hv)
            self.send_header("Content-Security-Policy", csp)
            self.end_headers()
            self.wfile.write(data)

        def allowed(self, mutation=False):
            host = self.headers.get("Host", "")
            if not re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?", host):
                return False
            origin = self.headers.get("Origin")
            if origin and origin not in {f"http://{host}", f"https://{host}"}:
                return False
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                return False
            return not mutation or self.headers.get("Content-Type", "").split(";")[0] == "application/json"

        def do_GET(self):
            if not self.allowed():
                return self.send(403, {"error": "Local same-origin requests only"})
            parsed_url = urlsplit(self.path)
            route = parsed_url.path
            raw_query = parsed_url.query
            try:
                if route == "/api/state":
                    return self.send(200, desk.state())
                if route == "/api/experiments":
                    return self.send(200, desk.experiments())
                if route == "/api/research-progress":
                    return self.send(200, research_progress.catalog(HOME))
                if route == "/api/foundation-models":
                    query = parse_qs(raw_query, keep_blank_values=True)
                    allowed_filters = {"area", "repo", "category", "status"}
                    unknown_filters = set(query) - allowed_filters
                    if unknown_filters:
                        raise ValueError(f"Unsupported filter(s): {', '.join(sorted(unknown_filters))}")
                    filters = {}
                    for name in allowed_filters:
                        vals = query.get(name, [])
                        if len(vals) > 1:
                            raise ValueError(f"Filter '{name}' may only be specified once")
                        val = vals[0].strip() if vals else ""
                        if len(val) > 128:
                            raise ValueError(f"Filter '{name}' exceeds 128 characters")
                        filters[name] = val or None
                    return self.send(
                        200,
                        regen_foundation_models.desk_payload(
                            area=filters["area"],
                            repo=filters["repo"],
                            category=filters["category"],
                            status=filters["status"],
                            catalog_path=HOME / "config" / "foundation-models.json",
                            blueprints_path=HOME / "config" / "research-blueprints.json",
                        ),
                    )
                if route == "/api/virtual-cell-adapters":
                    query = parse_qs(raw_query, keep_blank_values=True)
                    if query:
                        raise ValueError(
                            f"Unsupported query parameter(s): {', '.join(sorted(query))}"
                        )
                    return self.send(
                        200,
                        regen_virtual_cells.desk_adapters_payload(
                            registry_path=HOME / "config" / "virtual-cell-adapters.json",
                            catalog_path=HOME / "config" / "foundation-models.json",
                        ),
                    )
                if route == "/api/talkfold/runs":
                    query = parse_qs(raw_query, keep_blank_values=True)
                    allowed_filters = {"area", "repo"}
                    unknown_filters = set(query) - allowed_filters
                    if unknown_filters:
                        raise ValueError(
                            f"Unsupported filter(s): {', '.join(sorted(unknown_filters))}"
                        )
                    parsed_filters = {}
                    for fname in ("area", "repo"):
                        vals = query.get(fname, [])
                        if len(vals) > 1:
                            raise ValueError(f"Filter '{fname}' may only be specified once")
                        val = vals[0].strip() if vals else ""
                        if len(val) > 128:
                            raise ValueError(f"Filter '{fname}' exceeds 128 characters")
                        parsed_filters[fname] = val or None
                    return self.send(
                        200,
                        _list_talkfold_runs_coalesced(
                            _talkfold_root(),
                            area=parsed_filters["area"],
                            repo=parsed_filters["repo"],
                        ),
                    )
                if route.startswith("/api/talkfold/artifact/"):
                    raw_parts = route.removeprefix("/api/talkfold/artifact/").split("/")
                    if len(raw_parts) != 2:
                        raise FileNotFoundError
                    bundle_id = unquote(raw_parts[0])
                    filename = unquote(raw_parts[1])
                    content, content_type = regen_talkfold.read_talkfold_artifact(
                        _talkfold_root(), bundle_id, filename
                    )
                    return self.send(
                        200,
                        content,
                        content_type,
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="{filename}"',
                            "Content-Security-Policy": "default-src 'none'; sandbox; frame-ancestors 'none'",
                        },
                    )
                if route == "/api/research-progress/artifact":
                    query = parse_qs(raw_query, keep_blank_values=True)
                    values = [query.get(name, []) for name in ("update_id", "artifact_id")]
                    if any(len(items) != 1 or not items[0] for items in values):
                        raise ValueError("Select one progress card and one artifact")
                    content, content_type = research_progress.artifact_file(HOME, values[0][0], values[1][0])
                    return self.send(200, content, content_type)
                if route == "/api/ectogenesis/models":
                    with desk.lock:
                        has_ectogenesis = any(item["id"] == "ectogenesis" for item in desk.store["blueprints"])
                    if not has_ectogenesis:
                        raise ValueError("The ectogenesis research area is not configured")
                    return self.send(200, ectogenesis_artifacts())
                if route == "/api/ectogenesis/model-comparison":
                    with desk.lock:
                        has_ectogenesis = any(item["id"] == "ectogenesis" for item in desk.store["blueprints"])
                    if not has_ectogenesis:
                        raise ValueError("The ectogenesis research area is not configured")
                    query = parse_qs(raw_query, keep_blank_values=True)
                    values = [query.get(name, []) for name in ("bundle_a", "bundle_b", "metric")]
                    if any(len(items) != 1 or not items[0] for items in values):
                        raise ValueError("Select two bundles and one design-sweep metric")
                    bundle_a = ectogenesis_artifact_bundle_by_id(ECTOGENESIS_MODEL_ROOT, values[0][0])
                    bundle_b = ectogenesis_artifact_bundle_by_id(ECTOGENESIS_MODEL_ROOT, values[1][0])
                    result = ectogenesis_design_sweep_comparison(bundle_a, bundle_b, values[2][0])
                    return self.send(200, result)
                if route.startswith("/api/ectogenesis/model-artifact/"):
                    with desk.lock:
                        has_ectogenesis = any(item["id"] == "ectogenesis" for item in desk.store["blueprints"])
                    if not has_ectogenesis:
                        raise ValueError("The ectogenesis research area is not configured")
                    values = unquote(route.removeprefix("/api/ectogenesis/model-artifact/")).split("/")
                    if len(values) != 2:
                        raise FileNotFoundError
                    content, content_type = ectogenesis_artifact_file(
                        ECTOGENESIS_MODEL_ROOT, values[0], values[1])
                    return self.send(200, content, content_type)
                if route == "/api/experiment/artifact":
                    query = parse_qs(raw_query)
                    experiment_id = query.get("experiment_id", [""])[0]
                    artifact_id = query.get("artifact_id", [""])[0]
                    content, content_type = desk.experiment_artifact(experiment_id, artifact_id)
                    return self.send(200, content, content_type)
                if route == "/api/runs":
                    query = parse_qs(raw_query)
                    blueprint_id = query.get("blueprint_id", [""])[0]
                    with desk.lock:
                        has_blueprint = any(b["id"] == blueprint_id for b in desk.store["blueprints"])
                    if not has_blueprint:
                        raise ValueError("Unknown blueprint")
                    offset = bounded_int(int(query.get("offset", ["0"])[0]), 0, 1_000_000)
                    limit = bounded_int(int(query.get("limit", ["50"])[0]), 1, 100)
                    return self.send(200, desk.run_page(blueprint_id, offset, limit))
                if route == "/api/research-records":
                    query = parse_qs(raw_query, keep_blank_values=True)
                    blueprint_values = query.get("blueprint_id", [])
                    if len(blueprint_values) != 1 or not blueprint_values[0]:
                        raise ValueError("Select one research area")
                    offset = bounded_int(int(query.get("offset", ["0"])[0]), 0, 1_000_000)
                    limit = bounded_int(int(query.get("limit", ["20"])[0]), 1, 20)
                    return self.send(200, desk.research_record_page(blueprint_values[0], offset, limit))
                if route.startswith("/api/run/"):
                    return self.send(200, desk.run(route.rsplit("/", 1)[1]))
                if route.startswith("/api/export/") and route.endswith(".zip"):
                    blueprint_id = route.removeprefix("/api/export/").removesuffix(".zip")
                    include_notes = parse_qs(raw_query).get("include_notes") == ["1"]
                    return self.send(200, desk.export_archive(blueprint_id, include_notes=include_notes), "application/zip")
                if route.startswith("/api/export/"):
                    return self.send(200, desk.export(route.rsplit("/", 1)[1]))
                if route.startswith("/api/artifact/"):
                    relative = unquote(route.removeprefix("/api/artifact/"))
                    if Path(relative).suffix.lower() not in {".json", ".png", ".csv", ".sdf", ".pdbqt", ".md"}:
                        return self.send(403, {"error": "Artifact path is not allowed"})
                    try:
                        content = ac.read_regular_file(desk.runs, relative, limit=32 * 1024 * 1024)
                    except ac.SourceRefused as exc:
                        if exc.kind == "unreadable" and "FileNotFoundError" in exc.detail:
                            return self.send(404, {"error": "Artifact not found"})
                        return self.send(403, {"error": "Artifact path is not allowed"})
                    return self.send(200, content, mimetypes.guess_type(Path(relative).name)[0] or "application/octet-stream")
                if route == "/api/bioprint/state":
                    with desk.lock:
                        bp_state = copy.deepcopy(desk.store.get("bioprint_state") or bioprint_exchange.empty_state())
                    return self.send(200, bp_state)
                static = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}.get(route)
                if static:
                    return self.send(200, (STATIC / static).read_bytes(), {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript", "style.css": "text/css"}[static])
                self.send(404, {"error": "Not found"})
            except (FileNotFoundError, StopIteration):
                self.send(404, {"error": "Record not found"})
            except ValueError as exc:
                detail = str(exc)
                if isinstance(exc, regen_foundation_models.CatalogError):
                    detail = detail.replace(str(HOME), "<workbench>").replace(str(HOME.as_posix()), "<workbench>")
                    detail = re.sub(r"(?:/[^\s:;]+)+/config/", "config/", detail)
                self.send(400, {"error": redact(detail)})
            except Exception as exc:
                _log_event("http_get_error", route=route, error_type=type(exc).__name__)
                self.send(500, {"error": "Request could not be completed"})

        def do_POST(self):
            if not self.allowed(True):
                return self.send(403, {"error": "Local same-origin JSON requests only"})
            route = urlsplit(self.path).path
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if route in {"/api/bioprint/preview", "/api/bioprint/apply", "/api/bioprint/export",
                             "/api/bioprint/review-query", "/api/bioprint/submit-query"}:
                    if not 0 < size <= 5 * 1024 * 1024:
                        return self.send(413, {"error": "Exchange manifest must be 1-5242880 bytes"})
                    self.connection.settimeout(30)
                    payload = json.loads(self.rfile.read(size))
                    if not isinstance(payload, dict):
                        raise ValueError("Expected a JSON object")
                    if route == "/api/bioprint/export":
                        return self.send(200, desk.export_bioprint_archive(payload), "application/zip")
                    if route == "/api/bioprint/review-query":
                        return self.send(200, desk.preview_bioprint_submission(payload))
                    if route == "/api/bioprint/submit-query":
                        return self.send(200, desk.submit_bioprint_query(payload))
                    if route == "/api/bioprint/apply":
                        if set(payload) != {"bundle", "preview"} or not isinstance(payload["preview"], dict):
                            raise ValueError("Apply requires a bundle and preview token")
                        return self.send(200, desk.apply_bioprint_import(payload["bundle"], payload["preview"]))
                    return self.send(200, desk.preview_bioprint_import(payload))
                if not 0 < size <= 64000:
                    return self.send(413, {"error": "Request must be 1-64000 bytes"})
                self.connection.settimeout(10)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                action = {"/api/jobs": desk.submit, "/api/blueprints": desk.blueprint,
                          "/api/campaigns": desk.campaign, "/api/notes": desk.note,
                          "/api/research-records": desk.research_record}.get(route)
                if not action:
                    return self.send(404, {"error": "Not found"})
                self.send(202 if route == "/api/jobs" else 200, action(data))
            except (ValueError, TypeError) as exc:
                self.send(400, {"error": redact(str(exc))})
            except Exception as exc:
                _log_event("http_post_error", route=route, error_type=type(exc).__name__)
                self.send(500, {"error": "Request could not be saved"})
    return Handler


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["serve", "run"])
    parser.add_argument("--host", default="127.0.0.1", choices=["127.0.0.1", "0.0.0.0"])
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--request", type=Path, help="JSON request file for a reproducible CLI run")
    parser.add_argument("--timeout", type=float, default=600, help="Maximum seconds to wait for a CLI run to finish (1-3600)")
    args = parser.parse_args(argv)
    if args.command == "serve":
        server = ThreadingHTTPServer((args.host, args.port), BaseHTTPRequestHandler)
        desk = Desk(recover_pending=True)
        server.RequestHandlerClass = make_handler(desk)

        def _handle_sigterm(_signum, _frame):
            threading.Thread(target=server.shutdown, daemon=True).start()

        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _handle_sigterm)
        print(f"Regen research desk: http://127.0.0.1:{args.port}")
        try:
            server.serve_forever()
        finally:
            server.server_close()
            desk.executor.shutdown(wait=True)
    else:
        if not args.request:
            parser.error("run requires --request")
        if not math.isfinite(args.timeout) or not 1 <= args.timeout <= 3600:
            parser.error("--timeout must be between 1 and 3600 seconds")
        # CLI dispatches to the single running service so recovery and writes have one owner.
        endpoint = f"http://127.0.0.1:{args.port}"
        try:
            payload = args.request.read_bytes()
        except OSError as exc:
            print(f"error: could not read request file: {exc.strerror or exc}", file=sys.stderr)
            raise SystemExit(1) from None
        deadline = time.monotonic() + float(args.timeout)
        try:
            request = Request(endpoint + "/api/jobs", data=payload, headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=min(15.0, float(args.timeout))) as response:
                finished = json.load(response)
            while finished.get("status") in {"queued", "running"}:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    print(
                        f"error: run {finished.get('id', 'unknown')} did not finish within {args.timeout:g}s "
                        f"(last status: {finished.get('status')})",
                        file=sys.stderr,
                    )
                    raise SystemExit(1)
                time.sleep(min(1.0, remaining))
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    continue
                with urlopen(endpoint + "/api/run/" + finished["id"], timeout=min(15.0, remaining)) as response:
                    finished = json.load(response)
        except HTTPError as exc:
            detail = ""
            try:
                body = json.loads(exc.read(4096).decode("utf-8", "replace"))
                if isinstance(body, dict) and isinstance(body.get("error"), str):
                    detail = f": {body['error']}"
            except Exception:
                pass
            finally:
                exc.close()
            print(f"error: ResearchDesk returned HTTP {exc.code}{detail}", file=sys.stderr)
            raise SystemExit(1) from None
        except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            print(
                f"error: could not reach ResearchDesk at {endpoint} ({type(exc).__name__}); "
                "ensure `regen_desk.py serve` is running",
                file=sys.stderr,
            )
            raise SystemExit(1) from None
        print(json.dumps({k: finished.get(k) for k in ("id", "status", "summary", "error")}, indent=2))
        if finished.get("status") in {"failed", "interrupted"}:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
