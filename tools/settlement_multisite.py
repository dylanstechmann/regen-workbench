#!/usr/bin/env python3
"""Synthetic settlement-002 multi-site contribution emitter and Research Desk handoff validator.

AI-assisted personal hobby and learning prototype. Reads the live local Research
Desk catalog (``tools/research_progress.py``) and the vendored canonical
``settlement-scenario/2`` contract (``examples/settlement-002/scenario.json``) to:

1. Compute a deterministic 7-site Research Desk operations and evidence-stream
   coverage summary (separating byte verification, artifact availability, and
   unrecorded scientific review across all 7 modeled sites while keeping
   integrated ``deep-space-ship`` explicitly deferred).
2. Emit a canonical ``settlement-contribution/2`` JSON document for
   ``regen-workbench`` (``zone_id: "medical-research"``) covering all 7 sites:
   - ``earth-subsurface``: ``applicable`` (0.84 crew-h/day, 1.41 kWh/day)
   - ``moon-subsurface``, ``mars-subsurface``, ``earth-underwater``,
     ``orbital-station``, ``sky-island``: ``limited_envelope`` remote or
     intermittent-link crewed sites (0.84 crew-h/day, 1.41 kWh/day)
   - ``satellite-platform``: ``limited_envelope`` uncrewed static mirror-only
     node (0.0 crew-h/day, 0.24 kWh/day lightweight static mirror sync)
   All 7 unmodeled physical resources remain explicitly ``not_assessed``
   (``value: null``) on every site and are never imputed.
3. Validate ``settlement-contribution/2`` files locally against the vendored
   scenario contract.
4. Validate sibling ``settlement-desk-handoff/1`` Research Desk handoff packets
   (``validate-desk-handoff FILE``) with fail-closed integrity, path-safety, and
   epistemic-boundary checks.

All numeric workloads are synthetic, illustrative declared assumptions.
``BG-001..015`` remain UNRESOLVED, ``sustainability`` remains ``not_assessed``,
``scientific_review`` remains ``not_established_by_this_tool`` /
``unrecorded_in_catalog``, and ``confirmatory_claim_allowed`` remains ``false``.
No clinical, therapeutic, regenerative, anti-aging, agronomic, biological,
habitation, or physical actuation readiness is claimed.
"""
from __future__ import annotations

import argparse
from decimal import Decimal
from pathlib import Path, PurePosixPath
import sys
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import settlement_contribution as v1  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENARIO_PATH = ROOT / "examples" / "settlement-002" / "scenario.json"
DEFAULT_CONTRIBUTION_PATH = ROOT / "examples" / "settlement-002" / "contribution.json"

SCENARIO_V2_SCHEMA = "settlement-scenario/2"
CONTRIBUTION_V2_SCHEMA = "settlement-contribution/2"
DESK_HANDOFF_SCHEMA = "settlement-desk-handoff/1"
DESK_HANDOFF_CHECK_SCHEMA = "regen-workbench/desk-handoff-check/1"
MULTISITE_OPS_SCHEMA = "regen-workbench/settlement-multisite-ops/2"

EXPECTED_SCENARIO_ID = "settlement-002"
EXPECTED_SCENARIO_SHA256 = (
    "6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea"
)
EXPECTED_SCENARIO_BYTES = 9129

REPO_NAME = "regen-workbench"
ZONE_ID = "medical-research"
DEFAULT_GENERATED_BY = (
    "python3 -B tools/settlement_multisite.py emit "
    "--out examples/settlement-002/contribution.json"
)

# Explicit declared assumptions layered onto live Research Desk catalog counts:
# - Crewed sites (6): reuse v1 30-day cycle curation model
#     (cards * 0.60 h + artifacts * 0.15 h) / horizon_days -> 0.84 crew-h/day
#     active workstation (0.25 kW * crew-h/day) + local Desk server (0.05 kW * 24 h) -> 1.41 kWh/day
# - Uncrewed satellite-platform (1): remote static mirror-only mode
#     0.0 resident crew-h/day
#     0.01 kW * 24 h/day = 0.24 kWh/day lightweight static mirror sync node
CREW_HOURS_PER_CARD_PER_CYCLE = v1.CREW_HOURS_PER_CARD_PER_CYCLE
CREW_HOURS_PER_ARTIFACT_PER_CYCLE = v1.CREW_HOURS_PER_ARTIFACT_PER_CYCLE
WORKSTATION_ACTIVE_KW = v1.WORKSTATION_ACTIVE_KW
DESK_SERVICE_IDLE_KW = v1.DESK_SERVICE_IDLE_KW
HOURS_PER_DAY = v1.HOURS_PER_DAY
SATELLITE_MIRROR_IDLE_KW = Decimal("0.01")

VALID_SITE_TIERS = frozenset({"priority_integrated", "comparative_exploration"})
VALID_APPLICABILITIES = frozenset({"applicable", "limited_envelope", "not_applicable"})

REQUIRED_SCENARIO_V2_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "synthetic",
        "disclaimer",
        "horizon_days",
        "population",
        "resources",
        "sites",
        "deferred_sites",
        "zones",
        "services",
    }
)
REQUIRED_SITE_META_KEYS = frozenset(
    {
        "site_id",
        "title",
        "tier",
        "gravity_g",
        "atmosphere_mode",
        "resupply_mode",
        "source_fixture",
    }
)
REQUIRED_CONTRIBUTION_V2_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "scenario_sha256",
        "repo",
        "zone_id",
        "synthetic",
        "site_profiles",
        "services",
        "dependencies",
        "gates",
        "generated_by",
    }
)
REQUIRED_SITE_PROFILE_KEYS = frozenset(
    {"site_id", "applicability", "applicability_note", "resources"}
)
REQUIRED_DESK_HANDOFF_KEYS = frozenset(
    {
        "schema",
        "scenario_id",
        "repo",
        "zone_id",
        "service_id",
        "synthetic",
        "scientific_review",
        "confirmatory_claim_allowed",
        "summary",
        "pinned_artifacts",
        "open_gates",
        "generated_by",
    }
)
REQUIRED_PINNED_ARTIFACT_KEYS = frozenset({"path", "sha256", "bytes", "role"})
VALID_HANDOFF_SCIENTIFIC_REVIEW = frozenset(
    {"unrecorded_in_catalog", "not_established_by_this_tool"}
)

MAX_HANDOFF_BYTES = 4 * 1024 * 1024  # 4 MiB cap for desk-handoff JSON packets
MAX_HANDOFF_ARTIFACTS = 64

SITE_OPERATING_PROFILES: dict[str, dict[str, Any]] = {
    "earth-subsurface": {
        "applicability": "applicable",
        "mode": "crewed_local_desk",
        "applicability_note": (
            "Full local Research Desk workstation and CPU-only service host on the baseline "
            "Earth subsurface profile; continuous local curation, SHA-256 verification, and "
            "offline dossier auditing (excludes GPU folding and wet-lab execution)."
        ),
        "link_context": "local subsurface network with optional surface sync",
    },
    "moon-subsurface": {
        "applicability": "limited_envelope",
        "mode": "crewed_intermittent_link",
        "applicability_note": (
            "Crewed lunar subsurface habitat operating in a periodic-relay, power-constrained "
            "remote link envelope; offline local Research Desk curation and SHA-256 receipt "
            "verification run against local pinned artifacts with scheduled Earth-Moon sync windows."
        ),
        "link_context": "periodic Earth-Moon relay windows",
    },
    "mars-subsurface": {
        "applicability": "limited_envelope",
        "mode": "crewed_intermittent_link",
        "applicability_note": (
            "Crewed Mars subsurface habitat operating in a high-latency, transfer-window "
            "intermittent-link envelope; offline local Research Desk curation and SHA-256 "
            "verification run locally with delayed cross-site mirror replication."
        ),
        "link_context": "high-latency Mars transfer-window relay links",
    },
    "earth-underwater": {
        "applicability": "limited_envelope",
        "mode": "crewed_intermittent_link",
        "applicability_note": (
            "Crewed pressurized subsea habitat operating in an interruptible surface-umbilical "
            "link envelope; offline local Research Desk curation and SHA-256 verification "
            "continue locally across umbilical communication interruptions."
        ),
        "link_context": "interruptible subsea surface-umbilical link",
    },
    "orbital-station": {
        "applicability": "limited_envelope",
        "mode": "crewed_intermittent_link",
        "applicability_note": (
            "Crewed microgravity orbital station operating in an intermittent telemetry and "
            "cargo-resupply envelope; local CPU-only Research Desk curation and SHA-256 "
            "verification run during scheduled crew duty cycles."
        ),
        "link_context": "intermittent orbital telemetry and cargo-vehicle sync windows",
    },
    "satellite-platform": {
        "applicability": "limited_envelope",
        "mode": "uncrewed_mirror_only",
        "applicability_note": (
            "Uncrewed or periodically tended microgravity satellite platform operating in remote "
            "static mirror-only mode: zero resident crew curation hours and a low-power "
            "read-only pinned-artifact mirror sync node cycling with sunlit telemetry windows."
        ),
        "link_context": "uncrewed sunlit telemetry mirror-sync windows",
    },
    "sky-island": {
        "applicability": "limited_envelope",
        "mode": "crewed_intermittent_link",
        "applicability_note": (
            "Crewed high-altitude sky-island habitat operating in an intermittent wind-power "
            "and relay-link envelope; offline local Research Desk curation and SHA-256 "
            "verification run locally with asynchronous mirror sync."
        ),
        "link_context": "intermittent high-altitude wind-power and relay windows",
    },
}


class SettlementMultisiteError(v1.SettlementContributionError):
    """Raised when settlement-002 inputs, contributions, or handoff packets fail validation."""


def canonical_json_bytes(obj: Any) -> bytes:
    """Return canonical UTF-8 LF JSON bytes with sorted keys and 2-space indent."""
    return v1.canonical_json_bytes(obj)


def sha256_bytes(data: bytes) -> str:
    return v1.sha256_bytes(data)


def load_strict_json(path: Path, *, max_bytes: int | None = None) -> tuple[Any, bytes]:
    try:
        v1._check_safe_path(path, allow_missing=False)
        if max_bytes is not None:
            size = path.stat().st_size
            if size > max_bytes:
                raise SettlementMultisiteError(
                    f"{path}: file size {size} exceeds byte cap {max_bytes}"
                )
        return v1.load_strict_json(path)
    except SettlementMultisiteError:
        raise
    except (OSError, v1.SettlementContributionError) as exc:
        raise SettlementMultisiteError(str(exc)) from exc


def validate_scenario_v2(obj: Any) -> list[str]:
    """Validate a settlement-scenario/2 object and return a list of errors."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["scenario root must be a JSON object"]

    missing = sorted(REQUIRED_SCENARIO_V2_KEYS - set(obj.keys()))
    extra = sorted(set(obj.keys()) - REQUIRED_SCENARIO_V2_KEYS)
    if missing:
        errors.append(f"scenario missing required keys: {', '.join(missing)}")
    if extra:
        errors.append(f"scenario unexpected keys: {', '.join(extra)}")
    if obj.get("schema") != SCENARIO_V2_SCHEMA:
        errors.append(f"scenario.schema must be {SCENARIO_V2_SCHEMA!r}")
    if not v1._is_non_empty_str(obj.get("scenario_id")):
        errors.append("scenario.scenario_id must be a non-empty string")
    if obj.get("synthetic") is not True:
        errors.append("scenario.synthetic must be true")
    if not v1._is_non_empty_str(obj.get("disclaimer")):
        errors.append("scenario.disclaimer must be a non-empty string")

    horizon = obj.get("horizon_days")
    if not isinstance(horizon, int) or isinstance(horizon, bool) or horizon <= 0:
        errors.append("scenario.horizon_days must be a positive integer")

    pop = obj.get("population")
    if (
        not isinstance(pop, dict)
        or not isinstance(pop.get("residents"), int)
        or isinstance(pop.get("residents"), bool)
        or pop["residents"] <= 0
    ):
        errors.append("scenario.population.residents must be a positive integer")

    resources = obj.get("resources")
    if (
        not isinstance(resources, list)
        or not resources
        or not all(v1._is_non_empty_str(r) for r in resources)
    ):
        errors.append("scenario.resources must be a non-empty list of strings")
    elif len(set(resources)) != len(resources):
        errors.append("scenario.resources must not contain duplicates")

    sites = obj.get("sites")
    site_ids: set[str] = set()
    if not isinstance(sites, list) or not sites:
        errors.append("scenario.sites must be a non-empty list")
    else:
        for idx, site in enumerate(sites):
            if not isinstance(site, dict):
                errors.append(f"scenario.sites[{idx}] must be an object")
                continue
            if set(site.keys()) != REQUIRED_SITE_META_KEYS:
                errors.append(
                    f"scenario.sites[{idx}] must have exact keys {sorted(REQUIRED_SITE_META_KEYS)}"
                )
            sid = site.get("site_id")
            if not v1._is_non_empty_str(sid):
                errors.append(f"scenario.sites[{idx}].site_id must be a non-empty string")
            elif sid in site_ids:
                errors.append(f"duplicate scenario site_id: {sid!r}")
            else:
                site_ids.add(sid)
            if site.get("tier") not in VALID_SITE_TIERS:
                errors.append(
                    f"scenario.sites[{idx}].tier must be one of {sorted(VALID_SITE_TIERS)}"
                )
            if not v1._is_valid_number(site.get("gravity_g")):
                errors.append(
                    f"scenario.sites[{idx}].gravity_g must be a finite non-negative number"
                )
            for key in ("title", "atmosphere_mode", "resupply_mode", "source_fixture"):
                if not v1._is_non_empty_str(site.get(key)):
                    errors.append(f"scenario.sites[{idx}].{key} must be a non-empty string")

    deferred = obj.get("deferred_sites")
    if not isinstance(deferred, list):
        errors.append("scenario.deferred_sites must be a list")
    else:
        for idx, item in enumerate(deferred):
            if not isinstance(item, dict):
                errors.append(f"scenario.deferred_sites[{idx}] must be an object")
                continue
            for key in ("site_id", "status", "boundary_ref", "reason"):
                if not v1._is_non_empty_str(item.get(key)):
                    errors.append(
                        f"scenario.deferred_sites[{idx}].{key} must be a non-empty string"
                    )

    zones = obj.get("zones")
    zone_ids: set[str] = set()
    seen_repos: set[str] = set()
    if not isinstance(zones, list) or not zones:
        errors.append("scenario.zones must be a non-empty list")
    else:
        for idx, zone in enumerate(zones):
            if not isinstance(zone, dict):
                errors.append(f"scenario.zones[{idx}] must be an object")
                continue
            zid = zone.get("zone_id")
            if not v1._is_non_empty_str(zid):
                errors.append(f"scenario.zones[{idx}].zone_id must be a non-empty string")
            elif zid in zone_ids:
                errors.append(f"duplicate scenario zone_id: {zid!r}")
            else:
                zone_ids.add(zid)
            if not v1._is_non_empty_str(zone.get("title")):
                errors.append(f"scenario.zones[{idx}].title must be a non-empty string")
            repos = zone.get("repos")
            if (
                not isinstance(repos, list)
                or not repos
                or not all(v1._is_non_empty_str(r) for r in repos)
            ):
                errors.append(f"scenario.zones[{idx}].repos must be a non-empty list of strings")
            else:
                for repo in repos:
                    if repo in seen_repos:
                        errors.append(f"duplicate repo across scenario zones: {repo!r}")
                    seen_repos.add(repo)

    services = obj.get("services")
    service_ids: set[str] = set()
    if not isinstance(services, list) or not services:
        errors.append("scenario.services must be a non-empty list")
    else:
        for idx, svc in enumerate(services):
            if not isinstance(svc, dict):
                errors.append(f"scenario.services[{idx}] must be an object")
                continue
            sid = svc.get("service_id")
            if not v1._is_non_empty_str(sid):
                errors.append(f"scenario.services[{idx}].service_id must be a non-empty string")
            elif sid in service_ids:
                errors.append(f"duplicate scenario service_id: {sid!r}")
            else:
                service_ids.add(sid)
            if svc.get("provider_zone") not in zone_ids:
                errors.append(
                    f"scenario.services[{idx}].provider_zone {svc.get('provider_zone')!r} "
                    "is not a declared zone_id"
                )
            if not v1._is_non_empty_str(svc.get("description")):
                errors.append(f"scenario.services[{idx}].description must be a non-empty string")

    return errors


def load_scenario_v2(path: Path = DEFAULT_SCENARIO_PATH) -> tuple[dict[str, Any], str]:
    obj, raw = load_strict_json(path)
    errors = validate_scenario_v2(obj)
    if errors:
        raise SettlementMultisiteError(
            "invalid scenario v2:\n- " + "\n- ".join(errors)
        )
    return obj, sha256_bytes(raw)


def _validate_resource_list(
    resources: Any,
    canonical_resources: list[str],
    prefix: str,
) -> list[str]:
    errors: list[str] = []
    canonical_set = set(canonical_resources)
    seen_resources: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    if not isinstance(resources, list):
        return [f"{prefix} must be a list"]

    for idx, entry in enumerate(resources):
        ep = f"{prefix}[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{ep} must be an object")
            continue
        ekeys = set(entry.keys())
        emissing = sorted(v1.REQUIRED_RESOURCE_KEYS - ekeys)
        eextra = sorted(ekeys - v1.REQUIRED_RESOURCE_KEYS)
        if emissing:
            errors.append(f"{ep} missing keys: {', '.join(emissing)}")
        if eextra:
            errors.append(f"{ep} unexpected keys: {', '.join(eextra)}")

        res = entry.get("resource")
        if res not in canonical_set:
            errors.append(f"{ep}.resource {res!r} is not in scenario.resources")
        else:
            seen_resources.add(res)

        direction = entry.get("direction")
        if direction not in v1.VALID_DIRECTIONS:
            errors.append(f"{ep}.direction must be 'demand' or 'supply'")
        elif res in canonical_set:
            pair = (res, direction)
            if pair in seen_pairs:
                errors.append(f"{ep} duplicates resource+direction {pair}")
            seen_pairs.add(pair)

        status = entry.get("status")
        value = entry.get("value")
        if status not in v1.VALID_RESOURCE_STATUSES:
            errors.append(
                f"{ep}.status must be one of {sorted(v1.VALID_RESOURCE_STATUSES)}"
            )
        elif status == "not_assessed":
            if value is not None:
                errors.append(f"{ep}.value must be null when status is 'not_assessed'")
        else:
            if value is None:
                errors.append(f"{ep}.value must be a number when status is {status!r}")
            elif not v1._is_valid_number(value):
                errors.append(
                    f"{ep}.value must be a finite non-negative number, got {value!r}"
                )

        if not v1._is_non_empty_str(entry.get("basis")):
            errors.append(f"{ep}.basis must be a non-empty string")
        if not v1._is_non_empty_str(entry.get("source_ref")):
            errors.append(f"{ep}.source_ref must be a non-empty string")

    missing = [r for r in canonical_resources if r not in seen_resources]
    if missing:
        errors.append(
            f"{prefix} must cover all {len(canonical_resources)} canonical resources; "
            f"missing: {', '.join(missing)}"
        )
    return errors


def validate_contribution_v2(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
) -> list[str]:
    """Validate a settlement-contribution/2 object against a loaded scenario."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["contribution root must be a JSON object"]

    keys = set(obj.keys())
    missing = sorted(REQUIRED_CONTRIBUTION_V2_KEYS - keys)
    extra = sorted(keys - REQUIRED_CONTRIBUTION_V2_KEYS)
    if missing:
        errors.append(f"missing required top-level keys: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys: {', '.join(extra)}")

    if obj.get("schema") != CONTRIBUTION_V2_SCHEMA:
        errors.append(
            f"schema must be {CONTRIBUTION_V2_SCHEMA!r}, got {obj.get('schema')!r}"
        )
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(
            f"scenario_id must be {scenario['scenario_id']!r}, got {obj.get('scenario_id')!r}"
        )

    sha = obj.get("scenario_sha256")
    if not isinstance(sha, str) or not v1.SHA256_RE.match(sha):
        errors.append("scenario_sha256 must be a 64-character lowercase hex string")
    elif sha != expected_scenario_sha256:
        errors.append(
            f"scenario_sha256 mismatch: expected {expected_scenario_sha256}, got {sha}"
        )

    if obj.get("synthetic") is not True:
        errors.append("synthetic must be boolean true")

    zone_map = {z["zone_id"]: set(z["repos"]) for z in scenario["zones"]}
    zone_id = obj.get("zone_id")
    repo = obj.get("repo")
    if not v1._is_non_empty_str(zone_id) or zone_id not in zone_map:
        errors.append(f"zone_id {zone_id!r} is not declared in scenario.zones")
    if not v1._is_non_empty_str(repo):
        errors.append("repo must be a non-empty string")
    elif zone_id in zone_map and repo not in zone_map[zone_id]:
        errors.append(
            f"repo {repo!r} is not listed under zone {zone_id!r} "
            f"(expected one of {sorted(zone_map[zone_id])})"
        )

    if not v1._is_non_empty_str(obj.get("generated_by")):
        errors.append("generated_by must be a non-empty string")

    expected_site_ids = [s["site_id"] for s in scenario["sites"]]
    expected_site_set = set(expected_site_ids)
    canonical_resources = list(scenario["resources"])
    site_profiles = obj.get("site_profiles")
    seen_sites: set[str] = set()
    if not isinstance(site_profiles, list):
        errors.append("site_profiles must be a list")
    else:
        for idx, sp in enumerate(site_profiles):
            sp_prefix = f"site_profiles[{idx}]"
            if not isinstance(sp, dict):
                errors.append(f"{sp_prefix} must be an object")
                continue
            sp_keys = set(sp.keys())
            smissing = sorted(REQUIRED_SITE_PROFILE_KEYS - sp_keys)
            sextra = sorted(sp_keys - REQUIRED_SITE_PROFILE_KEYS)
            if smissing:
                errors.append(f"{sp_prefix} missing keys: {', '.join(smissing)}")
            if sextra:
                errors.append(f"{sp_prefix} unexpected keys: {', '.join(sextra)}")

            sid = sp.get("site_id")
            if sid not in expected_site_set:
                errors.append(
                    f"{sp_prefix}.site_id {sid!r} is not declared in scenario.sites"
                )
            elif sid in seen_sites:
                errors.append(f"{sp_prefix} duplicates site_id {sid!r}")
            else:
                seen_sites.add(sid)

            app = sp.get("applicability")
            if app not in VALID_APPLICABILITIES:
                errors.append(
                    f"{sp_prefix}.applicability must be one of {sorted(VALID_APPLICABILITIES)}"
                )
            if not v1._is_non_empty_str(sp.get("applicability_note")):
                errors.append(f"{sp_prefix}.applicability_note must be a non-empty string")

            errors.extend(
                _validate_resource_list(
                    sp.get("resources"),
                    canonical_resources,
                    f"{sp_prefix}.resources",
                )
            )

        missing_sites = [s for s in expected_site_ids if s not in seen_sites]
        if missing_sites:
            errors.append(
                f"site_profiles must cover all {len(expected_site_ids)} scenario sites; "
                f"missing: {', '.join(missing_sites)}"
            )

    canonical_service_ids = {s["service_id"] for s in scenario["services"]}
    services = obj.get("services")
    seen_svc: set[tuple[str, str, str | None]] = set()
    if not isinstance(services, list):
        errors.append("services must be a list")
    else:
        for idx, entry in enumerate(services):
            prefix = f"services[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            ekeys = set(entry.keys())
            emissing = sorted(v1.REQUIRED_SERVICE_KEYS - ekeys)
            eextra = sorted(ekeys - v1.REQUIRED_SERVICE_KEYS)
            if emissing:
                errors.append(f"{prefix} missing keys: {', '.join(emissing)}")
            if eextra:
                errors.append(f"{prefix} unexpected keys: {', '.join(eextra)}")

            sid = entry.get("service_id")
            if not isinstance(sid, str) or (
                sid not in canonical_service_ids and not v1.EXTENSION_SERVICE_RE.match(sid)
            ):
                errors.append(
                    f"{prefix}.service_id {sid!r} must be a canonical service id "
                    "or match ^x_[a-z0-9]+(?:_[a-z0-9]+)*$"
                )
            direction = entry.get("direction")
            if direction not in v1.VALID_SERVICE_DIRECTIONS:
                errors.append(f"{prefix}.direction must be 'provides' or 'needs'")
            czone = entry.get("counterpart_zone")
            if czone is not None and czone not in zone_map:
                errors.append(
                    f"{prefix}.counterpart_zone {czone!r} must be null or a declared zone_id"
                )
            status = entry.get("status")
            if status not in v1.VALID_SERVICE_STATUSES:
                errors.append(
                    f"{prefix}.status must be one of {sorted(v1.VALID_SERVICE_STATUSES)}"
                )
            if not v1._is_non_empty_str(entry.get("description")):
                errors.append(f"{prefix}.description must be a non-empty string")
            if (
                isinstance(sid, str)
                and isinstance(direction, str)
                and (czone is None or isinstance(czone, str))
            ):
                key = (sid, direction, czone)
                if key in seen_svc:
                    errors.append(f"{prefix} duplicates service entry {key}")
                seen_svc.add(key)

    dependencies = obj.get("dependencies")
    seen_deps: set[tuple[str, str]] = set()
    if not isinstance(dependencies, list):
        errors.append("dependencies must be a list")
    else:
        for idx, entry in enumerate(dependencies):
            prefix = f"dependencies[{idx}]"
            if not isinstance(entry, dict):
                errors.append(f"{prefix} must be an object")
                continue
            if set(entry.keys()) != v1.REQUIRED_DEPENDENCY_KEYS:
                errors.append(
                    f"{prefix} must have exact keys {sorted(v1.REQUIRED_DEPENDENCY_KEYS)}"
                )
            on_repo = entry.get("on_repo")
            reason = entry.get("reason")
            if not v1._is_non_empty_str(on_repo):
                errors.append(f"{prefix}.on_repo must be a non-empty string")
            if not v1._is_non_empty_str(reason):
                errors.append(f"{prefix}.reason must be a non-empty string")
            if isinstance(on_repo, str) and isinstance(reason, str):
                pair = (on_repo, reason)
                if pair in seen_deps:
                    errors.append(f"{prefix} duplicates dependency {pair}")
                seen_deps.add(pair)

    gates = obj.get("gates")
    if not isinstance(gates, list) or not all(v1._is_non_empty_str(g) for g in gates):
        errors.append("gates must be a list of non-empty strings")
    elif len(set(gates)) != len(gates):
        errors.append("gates must not contain duplicates")

    return errors


def _is_safe_relative_posix_path(raw: Any) -> bool:
    if not v1._is_non_empty_str(raw):
        return False
    if raw != raw.strip() or "\\" in raw or ":" in raw or "\x00" in raw:
        return False
    if raw.startswith("/") or "//" in raw:
        return False
    rel = PurePosixPath(raw)
    if rel.is_absolute() or not rel.parts:
        return False
    return all(part not in {"", ".", ".."} for part in rel.parts)


def validate_desk_handoff(
    obj: Any,
    scenario: dict[str, Any],
    expected_scenario_sha256: str,
    *,
    expected_scenario_bytes: int | None = None,
) -> list[str]:
    """Validate a sibling ``settlement-desk-handoff/1`` packet fail-closed.

    Enforces exact top-level and artifact keys, scenario identity, declared
    repository/zone/service membership, strict epistemic boundaries
    (``scientific_review`` in ``{"unrecorded_in_catalog", "not_established_by_this_tool"}``,
    ``confirmatory_claim_allowed`` always ``false``, ``synthetic`` always ``true``),
    non-empty unique ``open_gates``, and non-empty ``pinned_artifacts`` with
    safe relative POSIX paths, valid SHA-256 digests, and non-negative integer
    byte sizes (cross-checking vendored ``scenario.json`` pins when included).
    """
    errors: list[str] = []
    if not isinstance(obj, dict):
        return ["desk handoff root must be a JSON object"]

    keys = set(obj.keys())
    missing = sorted(REQUIRED_DESK_HANDOFF_KEYS - keys)
    extra = sorted(keys - REQUIRED_DESK_HANDOFF_KEYS)
    if missing:
        errors.append(f"missing required top-level keys: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected top-level keys: {', '.join(extra)}")

    if obj.get("schema") != DESK_HANDOFF_SCHEMA:
        errors.append(
            f"schema must be {DESK_HANDOFF_SCHEMA!r}, got {obj.get('schema')!r}"
        )
    if obj.get("scenario_id") != scenario["scenario_id"]:
        errors.append(
            f"scenario_id must be {scenario['scenario_id']!r}, got {obj.get('scenario_id')!r}"
        )
    if obj.get("synthetic") is not True:
        errors.append("synthetic must be boolean true")

    zone_map = {z["zone_id"]: set(z["repos"]) for z in scenario["zones"]}
    zone_id = obj.get("zone_id")
    repo = obj.get("repo")
    if not v1._is_non_empty_str(zone_id) or zone_id not in zone_map:
        errors.append(f"zone_id {zone_id!r} is not declared in scenario.zones")
    if not v1._is_non_empty_str(repo):
        errors.append("repo must be a non-empty string")
    elif zone_id in zone_map and repo not in zone_map[zone_id]:
        errors.append(
            f"repo {repo!r} is not listed under zone {zone_id!r} "
            f"(expected one of {sorted(zone_map[zone_id])})"
        )

    service_map = {s["service_id"]: s["provider_zone"] for s in scenario["services"]}
    service_id = obj.get("service_id")
    if not isinstance(service_id, str) or service_id not in service_map:
        errors.append(f"service_id {service_id!r} is not declared in scenario.services")
    elif zone_id in zone_map and service_map[service_id] != zone_id:
        errors.append(
            f"service_id {service_id!r} belongs to provider_zone "
            f"{service_map[service_id]!r}, not {zone_id!r}"
        )

    sci_review = obj.get("scientific_review")
    if sci_review not in VALID_HANDOFF_SCIENTIFIC_REVIEW:
        errors.append(
            f"scientific_review must be one of {sorted(VALID_HANDOFF_SCIENTIFIC_REVIEW)}, "
            f"got {sci_review!r}"
        )
    if obj.get("confirmatory_claim_allowed") is not False:
        errors.append(
            "confirmatory_claim_allowed must be boolean false, "
            f"got {obj.get('confirmatory_claim_allowed')!r}"
        )
    if not v1._is_non_empty_str(obj.get("summary")):
        errors.append("summary must be a non-empty string")
    if not v1._is_non_empty_str(obj.get("generated_by")):
        errors.append("generated_by must be a non-empty string")

    open_gates = obj.get("open_gates")
    if (
        not isinstance(open_gates, list)
        or not open_gates
        or not all(v1._is_non_empty_str(g) for g in open_gates)
    ):
        errors.append("open_gates must be a non-empty list of non-empty strings")
    elif len(set(open_gates)) != len(open_gates):
        errors.append("open_gates must not contain duplicates")

    pinned = obj.get("pinned_artifacts")
    if not isinstance(pinned, list) or not pinned:
        errors.append("pinned_artifacts must be a non-empty list")
    elif len(pinned) > MAX_HANDOFF_ARTIFACTS:
        errors.append(
            f"pinned_artifacts count {len(pinned)} exceeds cap {MAX_HANDOFF_ARTIFACTS}"
        )
    else:
        seen_paths: set[str] = set()
        expected_scenario_rel = f"examples/{scenario['scenario_id']}/scenario.json"
        for idx, item in enumerate(pinned):
            ap = f"pinned_artifacts[{idx}]"
            if not isinstance(item, dict):
                errors.append(f"{ap} must be an object")
                continue
            ikeys = set(item.keys())
            imissing = sorted(REQUIRED_PINNED_ARTIFACT_KEYS - ikeys)
            iextra = sorted(ikeys - REQUIRED_PINNED_ARTIFACT_KEYS)
            if imissing:
                errors.append(f"{ap} missing keys: {', '.join(imissing)}")
            if iextra:
                errors.append(f"{ap} unexpected keys: {', '.join(iextra)}")

            art_path = item.get("path")
            if not _is_safe_relative_posix_path(art_path):
                errors.append(
                    f"{ap}.path {art_path!r} must be a safe relative POSIX path "
                    "(no leading '/', '..', '\\\\', or ':')"
                )
            elif art_path in seen_paths:
                errors.append(f"{ap} duplicates artifact path {art_path!r}")
            else:
                seen_paths.add(art_path)

            digest = item.get("sha256")
            if not isinstance(digest, str) or not v1.SHA256_RE.match(digest):
                errors.append(
                    f"{ap}.sha256 must be a 64-character lowercase hex string"
                )

            byte_len = item.get("bytes")
            if isinstance(byte_len, bool) or not isinstance(byte_len, int) or byte_len < 0:
                errors.append(f"{ap}.bytes must be a non-negative integer")

            if not v1._is_non_empty_str(item.get("role")):
                errors.append(f"{ap}.role must be a non-empty string")

            if art_path == expected_scenario_rel:
                if isinstance(digest, str) and v1.SHA256_RE.match(digest) and digest != expected_scenario_sha256:
                    errors.append(
                        f"{ap}.sha256 mismatch for {expected_scenario_rel}: "
                        f"expected {expected_scenario_sha256}, got {digest}"
                    )
                if (
                    expected_scenario_bytes is not None
                    and isinstance(byte_len, int)
                    and not isinstance(byte_len, bool)
                    and byte_len != expected_scenario_bytes
                ):
                    errors.append(
                        f"{ap}.bytes mismatch for {expected_scenario_rel}: "
                        f"expected {expected_scenario_bytes}, got {byte_len}"
                    )

    return errors


def inspect_desk_handoff(
    handoff_path: Path,
    *,
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and validate a ``settlement-desk-handoff/1`` file, returning summary + errors."""
    scenario, scenario_sha = load_scenario_v2(scenario_path)
    scenario_bytes = len(scenario_path.read_bytes())
    obj, raw = load_strict_json(handoff_path, max_bytes=MAX_HANDOFF_BYTES)
    errors = validate_desk_handoff(
        obj,
        scenario,
        scenario_sha,
        expected_scenario_bytes=scenario_bytes,
    )
    if errors:
        return None, errors

    summary = {
        "artifact_count": len(obj["pinned_artifacts"]),
        "bytes_verified": True,
        "confirmatory_claim_allowed": False,
        "handoff_bytes": len(raw),
        "handoff_filename": handoff_path.name,
        "handoff_sha256": sha256_bytes(raw),
        "open_gate_count": len(obj["open_gates"]),
        "repo": obj["repo"],
        "reported_scientific_review": obj["scientific_review"],
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "schema": DESK_HANDOFF_CHECK_SCHEMA,
        "scientific_review": "not_established_by_this_tool",
        "service_id": obj["service_id"],
        "source_schema": DESK_HANDOFF_SCHEMA,
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": obj["zone_id"],
    }
    return summary, []


def _unmodeled_resource_entries() -> dict[str, dict[str, Any]]:
    return {
        "water_l_per_day": {
            "resource": "water_l_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench is a software Research Desk and Docker/MCP sidecar; "
                "it models no wet-lab or domestic water consumption and does not impute water demand."
            ),
            "source_ref": "AGENTS.md",
        },
        "floor_area_m2": {
            "resource": "floor_area_m2",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench does not model physical workstation or lab floor area; "
                "habitat space allocation belongs to life-support and construction-yard models and is not imputed."
            ),
            "source_ref": "AGENTS.md",
        },
        "robot_hours_per_day": {
            "resource": "robot_hours_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench excludes wet-lab robots and physical actuation "
                "(see README.md and inert cross-portfolio custody receipts); "
                "robot labor hours are not assessed or imputed."
            ),
            "source_ref": "README.md",
        },
        "drone_flight_minutes_per_day": {
            "resource": "drone_flight_minutes_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench verifies aerial audit receipts read-only and does not "
                "schedule or model drone flight minutes; aerial operations belong to drone-ops."
            ),
            "source_ref": "studies/cross-portfolio-wave4-2026-11-29/SUMMARY.md",
        },
        "oxygen_kg_per_day": {
            "resource": "oxygen_kg_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench curates synthetic habitat atmosphere audits read-only "
                "and does not model zone-specific metabolic or wet-lab oxygen demand; not imputed."
            ),
            "source_ref": "studies/habitat-occupancy-2026-11-27/atmosphere-30-cycles.json",
        },
        "consumables_kg_per_day": {
            "resource": "consumables_kg_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench tracks software artifacts and SHA-256 provenance pins only, "
                "without physical reagents, labware, or consumable masses; not imputed."
            ),
            "source_ref": "AGENTS.md",
        },
        "food_kcal_per_day": {
            "resource": "food_kcal_per_day",
            "direction": "demand",
            "value": None,
            "status": "not_assessed",
            "basis": (
                "regen-workbench models no crew dietary calories or agricultural yield; "
                "food production and caloric demand are outside Research Desk scope and not imputed."
            ),
            "source_ref": "studies/plant-agriculture-boundary-2026-12-01/plant-agriculture-rollup.json",
        },
    }


def _build_site_profile(
    site_meta: dict[str, Any],
    *,
    scenario: dict[str, Any],
    totals: dict[str, Any],
    card_cycle_hours: Decimal,
    artifact_cycle_hours: Decimal,
    crewed_crew_hours_per_day: Decimal,
    active_workstation_kwh: Decimal,
    idle_service_kwh: Decimal,
    crewed_elec_kwh_per_day: Decimal,
    satellite_elec_kwh_per_day: Decimal,
) -> dict[str, Any]:
    site_id = site_meta["site_id"]
    if site_id not in SITE_OPERATING_PROFILES:
        raise SettlementMultisiteError(
            f"unsupported scenario site_id without Research Desk profile: {site_id!r}"
        )
    spec = SITE_OPERATING_PROFILES[site_id]
    is_mirror_only = spec["mode"] == "uncrewed_mirror_only"

    unmodeled = _unmodeled_resource_entries()
    if is_mirror_only:
        elec_entry = {
            "resource": "electricity_kwh_per_day",
            "direction": "demand",
            "value": v1._decimal_to_float(satellite_elec_kwh_per_day),
            "status": "declared_assumption",
            "basis": (
                "Declared synthetic lightweight static Research Desk mirror-sync load on "
                f"{site_id} ({v1._format_decimal(SATELLITE_MIRROR_IDLE_KW)} kW * 24 h/day = "
                f"{v1._format_decimal(satellite_elec_kwh_per_day)} kWh/day) syncing read-only "
                f"pinned catalog metadata ({totals['entry_count']} curated entries, "
                f"{totals['declared_artifact_count']} pinned artifacts) over "
                f"{spec['link_context']}; excludes interactive workstation and GPU folding."
            ),
            "source_ref": "tools/data/research-progress.json",
        }
        crew_entry = {
            "resource": "crew_hours_per_day",
            "direction": "demand",
            "value": 0.0,
            "status": "declared_assumption",
            "basis": (
                f"Uncrewed or periodically tended {site_id} operates in remote static "
                "mirror-only mode: 0 resident crew-hours/day on site (curation and receipt "
                "review remain hosted on crewed settlement sites)."
            ),
            "source_ref": "examples/settlement-002/scenario.json",
        }
    else:
        elec_entry = {
            "resource": "electricity_kwh_per_day",
            "direction": "demand",
            "value": v1._decimal_to_float(crewed_elec_kwh_per_day),
            "status": "declared_assumption",
            "basis": (
                f"Declared synthetic CPU-only workstation and local Research Desk service "
                f"load on {site_id} ({spec['link_context']}) parameterized by live catalog "
                f"review workload ({v1._format_decimal(crewed_crew_hours_per_day)} crew-hours/day * "
                f"{v1._format_decimal(WORKSTATION_ACTIVE_KW)} kW active workstation = "
                f"{v1._format_decimal(active_workstation_kwh)} kWh/day) plus continuous "
                f"lightweight local Desk server baseline "
                f"({v1._format_decimal(DESK_SERVICE_IDLE_KW)} kW * 24 h/day = "
                f"{v1._format_decimal(idle_service_kwh)} kWh/day) = "
                f"{v1._format_decimal(crewed_elec_kwh_per_day)} kWh/day; excludes GPU folding."
            ),
            "source_ref": "tools/data/research-progress.json",
        }
        crew_entry = {
            "resource": "crew_hours_per_day",
            "direction": "demand",
            "value": v1._decimal_to_float(crewed_crew_hours_per_day),
            "status": "declared_assumption",
            "basis": (
                f"Declared synthetic Research Desk curation and verification workload on "
                f"{site_id} ({spec['link_context']}) parameterized by the live catalog "
                f"({totals['entry_count']} curated entries, {totals['declared_artifact_count']} "
                f"pinned artifacts; {totals['available_entry_count']}/{totals['entry_count']} "
                f"available and {totals['bytes_verified_entry_count']}/{totals['entry_count']} "
                f"bytes_verified, scientific_review unrecorded) over the {scenario['horizon_days']}-day "
                f"{scenario['scenario_id']} review cycle: ({totals['entry_count']} cards * "
                f"{v1._format_decimal(CREW_HOURS_PER_CARD_PER_CYCLE)} h/card + "
                f"{totals['declared_artifact_count']} artifacts * "
                f"{v1._format_decimal(CREW_HOURS_PER_ARTIFACT_PER_CYCLE)} h/artifact) / "
                f"{scenario['horizon_days']} days = "
                f"({v1._format_decimal(card_cycle_hours)} + {v1._format_decimal(artifact_cycle_hours)}) / "
                f"{scenario['horizon_days']} = {v1._format_decimal(crewed_crew_hours_per_day)} crew-hours/day."
            ),
            "source_ref": "tools/data/research-progress.json",
        }

    by_resource = dict(unmodeled)
    by_resource["electricity_kwh_per_day"] = elec_entry
    by_resource["crew_hours_per_day"] = crew_entry
    ordered_resources = [by_resource[name] for name in scenario["resources"]]

    return {
        "site_id": site_id,
        "applicability": spec["applicability"],
        "applicability_note": spec["applicability_note"],
        "resources": ordered_resources,
    }


def build_contribution_v2(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    *,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
    generated_by: str = DEFAULT_GENERATED_BY,
) -> dict[str, Any]:
    """Build and validate regen-workbench's 7-site settlement-contribution/2 object."""
    scenario, scenario_sha = load_scenario_v2(scenario_path)
    coverage = v1.settlement_coverage_summary(
        repo_root=repo_root,
        catalog_path=catalog_path,
        scenario_id=scenario["scenario_id"],
    )
    totals = coverage["catalog_totals"]
    stream_counts = coverage["stream_counts"]
    streams_by_id = {s["service_id"]: s for s in coverage["streams"]}

    horizon_days = Decimal(scenario["horizon_days"])
    entry_count = Decimal(totals["entry_count"])
    declared_artifacts = Decimal(totals["declared_artifact_count"])

    card_cycle_hours = entry_count * CREW_HOURS_PER_CARD_PER_CYCLE
    artifact_cycle_hours = declared_artifacts * CREW_HOURS_PER_ARTIFACT_PER_CYCLE
    total_cycle_hours = card_cycle_hours + artifact_cycle_hours
    crewed_crew_hours_per_day = total_cycle_hours / horizon_days

    active_workstation_kwh = crewed_crew_hours_per_day * WORKSTATION_ACTIVE_KW
    idle_service_kwh = DESK_SERVICE_IDLE_KW * HOURS_PER_DAY
    crewed_elec_kwh_per_day = active_workstation_kwh + idle_service_kwh
    satellite_elec_kwh_per_day = SATELLITE_MIRROR_IDLE_KW * HOURS_PER_DAY

    site_profiles = [
        _build_site_profile(
            site_meta,
            scenario=scenario,
            totals=totals,
            card_cycle_hours=card_cycle_hours,
            artifact_cycle_hours=artifact_cycle_hours,
            crewed_crew_hours_per_day=crewed_crew_hours_per_day,
            active_workstation_kwh=active_workstation_kwh,
            idle_service_kwh=idle_service_kwh,
            crewed_elec_kwh_per_day=crewed_elec_kwh_per_day,
            satellite_elec_kwh_per_day=satellite_elec_kwh_per_day,
        )
        for site_meta in scenario["sites"]
    ]
    site_profiles.sort(key=lambda sp: sp["site_id"])

    pending_service_ids = [
        s["service_id"] for s in coverage["streams"] if s["desk_status"] == "pending"
    ]
    needs_review_service_ids = [
        s["service_id"]
        for s in coverage["streams"]
        if s["desk_status"] == "indexed_needs_review"
    ]

    gates = [
        "Owner review and approval of synthetic settlement-002 7-site Research Desk workload assumptions, mirror-only satellite profile, and coverage mapping pending.",
        "BG-001..015 remain UNRESOLVED (human authority required; constructionBlocked=true, nonHabitable=true).",
        "Integrated deep-space-ship variant remains deferred pending the five physical ledgers in examples/spaceship-concept-boundary.json.",
        "Sustainability remains not_assessed across all 7 modeled settlement sites and Research Desk artifacts.",
        "Research Desk byte verification and artifact availability do not establish scientific_review (always unrecorded_in_catalog / not_established_by_this_tool) or confirmatory claims (confirmatory_claim_allowed=false).",
        "No clinical, therapeutic, regenerative, anti-aging, agronomic, biological, habitation, or physical actuation readiness is claimed; synthetic/illustrative personal hobby and learning prototype only.",
    ]
    if pending_service_ids:
        gates.append(
            "Settlement bio/medical evidence streams pending explicit human-reviewed curation "
            "into tools/data/research-progress.json (intake-ready via settlement-desk-handoff/1 "
            f"validation): {', '.join(pending_service_ids)}."
        )
    if needs_review_service_ids:
        gates.append(
            "Indexed settlement bio/medical evidence streams requiring artifact pin or "
            f"availability reconciliation: {', '.join(needs_review_service_ids)}."
        )

    contribution = {
        "schema": CONTRIBUTION_V2_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "repo": REPO_NAME,
        "zone_id": ZONE_ID,
        "synthetic": True,
        "site_profiles": site_profiles,
        "services": [
            {
                "service_id": "evidence_desk",
                "direction": "provides",
                "counterpart_zone": None,
                "status": "derived",
                "description": (
                    "Cross-study reproducible Research Desk catalog across all 7 settlement-002 "
                    f"sites ({totals['available_entry_count']}/{totals['entry_count']} available and "
                    f"{totals['bytes_verified_entry_count']}/{totals['entry_count']} bytes_verified "
                    f"cards, {totals['matched_artifact_count']}/{totals['declared_artifact_count']} "
                    "pinned artifacts; scientific_review unrecorded), offline SHA-256 receipt, "
                    "dossier, and settlement-desk-handoff/1 packet validation, plus bio/medical "
                    f"evidence-stream coverage tracking ({stream_counts['indexed_verified_streams']}/"
                    f"{stream_counts['total_streams']} indexed and verified, "
                    f"{stream_counts['pending_streams']} pending Desk curation)."
                ),
            },
            {
                "service_id": "tissue_model_research",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned inert bioprinting slab/custody receipts and settlement-desk-handoff/1 "
                    "packets from bioprinting-workbench for Desk review; "
                    f"{v1._stream_status_phrase(streams_by_id['tissue_model_research'])}."
                ),
            },
            {
                "service_id": "oxygen_transport_modeling",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned spherical mesh-convergence, size-sensitivity oxygen-transport "
                    "receipts, and settlement-desk-handoff/1 packets from organoid-oxygen-lab for Desk review; "
                    f"{v1._stream_status_phrase(streams_by_id['oxygen_transport_modeling'])}."
                ),
            },
            {
                "service_id": "organoid_phenotype_readout",
                "direction": "needs",
                "counterpart_zone": "bio-lab",
                "status": "evidence_only",
                "description": (
                    "Requires pinned morphological size-interval handoff artifacts and "
                    "settlement-desk-handoff/1 packets from organoid-phenotyping for Desk review; "
                    f"{v1._stream_status_phrase(streams_by_id['organoid_phenotype_readout'])}."
                ),
            },
            {
                "service_id": "crop_trait_evidence",
                "direction": "needs",
                "counterpart_zone": "gene-editing-evidence",
                "status": "evidence_only",
                "description": (
                    "Requires pinned plant/crop base-editing denominator rollups and correction "
                    "links from base-editing-evidence; "
                    f"{v1._stream_status_phrase(streams_by_id['crop_trait_evidence'])}."
                ),
            },
            {
                "service_id": "ocular_pharmacology_evidence",
                "direction": "needs",
                "counterpart_zone": "medical-research",
                "status": "evidence_only",
                "description": (
                    "Requires pinned non-clinical ocular pharmacology, paired-washout audit receipts, "
                    "and settlement-desk-handoff/1 packets from iris-color-without-contacts; "
                    f"{v1._stream_status_phrase(streams_by_id['ocular_pharmacology_evidence'])}."
                ),
            },
            {
                "service_id": "perfusion_life_support_modeling",
                "direction": "needs",
                "counterpart_zone": "neonatal-support-research",
                "status": "evidence_only",
                "description": (
                    "Requires pinned dimensionless support-interface consumer summaries and receipts "
                    "from artificial-womb-models; "
                    f"{v1._stream_status_phrase(streams_by_id['perfusion_life_support_modeling'])}."
                ),
            },
            {
                "service_id": "power_and_water_utilities",
                "direction": "needs",
                "counterpart_zone": "life-support",
                "status": "declared_assumption",
                "description": (
                    "Requires shared-bus electrical supply for the CPU-only local Research Desk "
                    f"host and workstation on the 6 crewed sites ({v1._format_decimal(crewed_elec_kwh_per_day)} "
                    "kWh/day declared assumption) and static mirror sync on satellite-platform "
                    f"({v1._format_decimal(satellite_elec_kwh_per_day)} kWh/day declared assumption); "
                    "water demand remains not_assessed across all 7 sites."
                ),
            },
        ],
        "dependencies": [
            {
                "on_repo": "habitat-resource-sandbox",
                "reason": (
                    "Canonical settlement-002 7-site comparative scenario contract, shared-bus "
                    "electrical supply profiles across 7 sites, and curated synthetic habitat Desk cards."
                ),
            },
            {
                "on_repo": "bioprinting-workbench",
                "reason": (
                    "Pinned inert bioprinting custody receipts, research-exchange artifacts, and "
                    "settlement-desk-handoff/1 packets verified by tools/bioprint_exchange.py, "
                    "tools/cross_project_receipts.py, and tools/settlement_multisite.py."
                ),
            },
            {
                "on_repo": "organoid-oxygen-lab",
                "reason": (
                    "Pinned spherical oxygen-transport mesh-convergence receipts, phenotyping "
                    "size-sensitivity receipts, and settlement-desk-handoff/1 packets."
                ),
            },
            {
                "on_repo": "organoid-phenotyping",
                "reason": (
                    "Pinned synthetic organoid size-interval handoff, annotation import workflows "
                    "(tools/import_organoid_phenotyping.py), and settlement-desk-handoff/1 packets."
                ),
            },
            {
                "on_repo": "base-editing-evidence",
                "reason": (
                    "Pinned denominator-coverage domain rollup (editing-independent-unit-coverage) and "
                    "plant-agriculture boundary rollup (plant-agriculture-boundary)."
                ),
            },
            {
                "on_repo": "iris-color-without-contacts",
                "reason": (
                    "Pinned non-clinical paired-washout desk receipts, within-scenario coverage audits, "
                    "and settlement-desk-handoff/1 packets."
                ),
            },
            {
                "on_repo": "artificial-womb-models",
                "reason": (
                    "Pinned dimensionless support-interface consumer summary and receipt curated in "
                    "Research Desk card habitat-support-interface."
                ),
            },
        ],
        "gates": gates,
        "generated_by": generated_by,
    }

    errors = validate_contribution_v2(contribution, scenario, scenario_sha)
    if errors:
        raise SettlementMultisiteError(
            "built regen-workbench settlement-002 contribution failed validation: "
            + "; ".join(errors)
        )
    return contribution


def multisite_ops_summary(
    scenario_path: Path = DEFAULT_SCENARIO_PATH,
    *,
    repo_root: Path = ROOT,
    catalog_path: Path | None = None,
) -> dict[str, Any]:
    """Return a deterministic 7-site Research Desk operations + coverage readiness summary."""
    scenario, scenario_sha = load_scenario_v2(scenario_path)
    coverage = v1.settlement_coverage_summary(
        repo_root=repo_root,
        catalog_path=catalog_path,
        scenario_id=scenario["scenario_id"],
    )
    contribution = build_contribution_v2(
        scenario_path=scenario_path,
        repo_root=repo_root,
        catalog_path=catalog_path,
    )
    sites_summary = []
    for sp in contribution["site_profiles"]:
        by_res = {r["resource"]: r for r in sp["resources"]}
        sites_summary.append(
            {
                "applicability": sp["applicability"],
                "crew_hours_per_day": by_res["crew_hours_per_day"]["value"],
                "electricity_kwh_per_day": by_res["electricity_kwh_per_day"]["value"],
                "mode": SITE_OPERATING_PROFILES[sp["site_id"]]["mode"],
                "not_assessed_resource_count": sum(
                    1 for r in sp["resources"] if r["status"] == "not_assessed"
                ),
                "site_id": sp["site_id"],
            }
        )
    return {
        "bg_gates_status": "BG-001..015 UNRESOLVED",
        "catalog_totals": coverage["catalog_totals"],
        "confirmatory_claim_allowed": False,
        "deferred_sites": scenario["deferred_sites"],
        "desk_handoff_schema": DESK_HANDOFF_SCHEMA,
        "pending_handoff_repos": [
            s["source_repo"]
            for s in coverage["streams"]
            if s["desk_status"] == "pending"
        ],
        "repo": REPO_NAME,
        "scenario_id": scenario["scenario_id"],
        "scenario_sha256": scenario_sha,
        "schema": MULTISITE_OPS_SCHEMA,
        "scientific_review": "not_established_by_this_tool",
        "sites": sites_summary,
        "stream_counts": coverage["stream_counts"],
        "sustainability": "not_assessed",
        "synthetic": True,
        "zone_id": ZONE_ID,
    }


def _cmd_emit(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None
    try:
        contribution = build_contribution_v2(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
            generated_by=args.generated_by,
        )
        payload = canonical_json_bytes(contribution)
        if args.out:
            out_path = Path(args.out)
            v1._check_safe_path(out_path, allow_missing=True)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, sha256={sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    contrib_path = Path(args.file)
    try:
        scenario, scenario_sha = load_scenario_v2(scenario_path)
        obj, _ = load_strict_json(contrib_path)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors = validate_contribution_v2(obj, scenario, scenario_sha)
    if errors:
        print(f"INVALID: {contrib_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    print(
        f"OK: {contrib_path} (repo={obj['repo']}, zone={obj['zone_id']}, "
        f"sites={len(obj['site_profiles'])})"
    )
    return 0


def _cmd_validate_desk_handoff(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    handoff_path = Path(args.file)
    try:
        summary, errors = inspect_desk_handoff(
            handoff_path,
            scenario_path=scenario_path,
        )
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if errors or summary is None:
        print(f"INVALID: {handoff_path}", file=sys.stderr)
        for err in errors:
            print(f"- {err}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(canonical_json_bytes(summary).decode("utf-8"))
    else:
        print(
            f"OK: {handoff_path} (repo={summary['repo']}, zone={summary['zone_id']}, "
            f"artifacts={summary['artifact_count']}, sha256={summary['handoff_sha256']})"
        )
    return 0


def _cmd_ops_summary(args: argparse.Namespace) -> int:
    scenario_path = Path(args.scenario)
    repo_root = Path(args.repo_root)
    catalog_path = Path(args.catalog) if args.catalog else None
    try:
        summary = multisite_ops_summary(
            scenario_path=scenario_path,
            repo_root=repo_root,
            catalog_path=catalog_path,
        )
        payload = canonical_json_bytes(summary)
        if args.out:
            out_path = Path(args.out)
            v1._check_safe_path(out_path, allow_missing=True)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(payload)
            print(
                f"Wrote {out_path} ({len(payload)} bytes, sha256={sha256_bytes(payload)})"
            )
        else:
            sys.stdout.write(payload.decode("utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Emit and validate regen-workbench settlement-002 multi-site contributions "
            "and validate settlement-desk-handoff/1 sibling packets."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_emit = sub.add_parser(
        "emit",
        help="Emit regen-workbench settlement-contribution/2 JSON across all 7 sites.",
    )
    p_emit.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/2 JSON file.",
    )
    p_emit.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root containing tools/data/research-progress.json and studies/.",
    )
    p_emit.add_argument(
        "--catalog",
        default=None,
        help="Optional override path to research-progress.json.",
    )
    p_emit.add_argument(
        "--generated-by",
        default=DEFAULT_GENERATED_BY,
        help="Command string recorded in contribution.generated_by.",
    )
    p_emit.add_argument(
        "--out",
        default=None,
        help="Output path for canonical contribution JSON (omit for stdout).",
    )
    p_emit.set_defaults(func=_cmd_emit)

    p_val = sub.add_parser(
        "validate",
        help="Validate a settlement-contribution/2 JSON file against the vendored scenario.",
    )
    p_val.add_argument("file", help="Path to contribution JSON file.")
    p_val.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/2 JSON file.",
    )
    p_val.set_defaults(func=_cmd_validate)

    p_handoff = sub.add_parser(
        "validate-desk-handoff",
        help="Validate a sibling settlement-desk-handoff/1 JSON packet fail-closed.",
    )
    p_handoff.add_argument("file", help="Path to desk-handoff JSON packet.")
    p_handoff.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/2 JSON file.",
    )
    p_handoff.add_argument(
        "--json",
        action="store_true",
        help="Emit canonical JSON verification summary to stdout on success.",
    )
    p_handoff.set_defaults(func=_cmd_validate_desk_handoff)

    p_ops = sub.add_parser(
        "ops-summary",
        help="Emit deterministic 7-site Research Desk operations and intake-readiness summary JSON.",
    )
    p_ops.add_argument(
        "--scenario",
        default=str(DEFAULT_SCENARIO_PATH),
        help="Path to vendored settlement-scenario/2 JSON file.",
    )
    p_ops.add_argument(
        "--repo-root",
        default=str(ROOT),
        help="Repository root containing tools/data/research-progress.json and studies/.",
    )
    p_ops.add_argument(
        "--catalog",
        default=None,
        help="Optional override path to research-progress.json.",
    )
    p_ops.add_argument(
        "--out",
        default=None,
        help="Optional output path for canonical ops-summary JSON (omit for stdout).",
    )
    p_ops.set_defaults(func=_cmd_ops_summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
