"""Structural validation of compose files and .env key coverage.

Checks (without reading or printing secret values):
- Standalone Compose files (docker-compose.yml, compose.research.yaml) and their
  override files (docker-compose.gpu.yml, optional compose.research.ectogenesis.yaml)
  parse as YAML and define valid services.
- Every variable referenced by Compose files is either set in .env or has a default
  (${VAR:-default} / ${VAR-default}); fails non-zero when .env is present and a
  required Compose variable (${VAR} / ${VAR:?err}) is missing from .env.
- Variables present in .env are known (used by compose, code/registries, or documented).
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"

COMPOSE_PAIRS: tuple[tuple[str, tuple[tuple[str, bool], ...]], ...] = (
    ("docker-compose.yml", (("docker-compose.gpu.yml", False),)),
    ("compose.research.yaml", (("compose.research.ectogenesis.yaml", True),)),
)

# Match Compose ${VAR}, ${VAR:-default}, ${VAR-default}, ${VAR:?err}, ${VAR?err}, etc.
# Escaped $$ is stripped before matching so literal $$VAR is ignored.
_COMPOSE_VAR_RE = re.compile(
    r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:?[-+?])([^}]*))?\}"
)
_OS_ENVIRON_RE = re.compile(
    r"""os\.(?:environ(?:\.get)?\s*[\(\[]|getenv\s*\()\s*["']([A-Z0-9_]+)["']"""
)


def extract_compose_vars(text: str) -> tuple[set[str], set[str]]:
    """Return (all_referenced_vars, required_vars_without_default) for Compose text."""
    cleaned = text.replace("$$", "")
    all_vars: set[str] = set()
    required_vars: set[str] = set()
    for match in _COMPOSE_VAR_RE.finditer(cleaned):
        name = match.group(1)
        op = match.group(2)
        all_vars.add(name)
        if op not in {":-", "-"}:
            required_vars.add(name)
    return all_vars, required_vars


def _validate_base_compose(path: Path) -> set[str]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"{path.name}: top-level YAML must be a mapping")
    services = doc.get("services")
    if not isinstance(services, dict) or not services:
        raise ValueError(f"{path.name}: no services")
    for name, svc in services.items():
        if not isinstance(svc, dict) or ("image" not in svc and "build" not in svc):
            raise ValueError(f"{path.name}/{name}: no image or build")
    print(f"{path.name}: YAML OK, {len(services)} service(s): {', '.join(services)}")
    return set(services)


def _validate_override_compose(path: Path, base_name: str, base_services: set[str]) -> None:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"{path.name}: top-level YAML must be a mapping")
    services = doc.get("services")
    if not isinstance(services, dict) or not services:
        raise ValueError(f"{path.name}: no services")
    unknown = sorted(set(services) - base_services)
    if unknown:
        raise ValueError(f"{path.name}: services not in {base_name}: {unknown}")
    print(f"{path.name}: YAML OK (override for {base_name}), {len(services)} service(s): {', '.join(services)}")


def _extract_declared_registry_vars(py_path: Path) -> set[str]:
    """Extract env-var names from PROVIDERS, PROVIDER_ENV_SPECS, ALL_ENV_VARS_TRACKED."""
    found: set[str] = set()
    try:
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    except (OSError, SyntaxError):
        return found

    for node in tree.body:
        target_names: list[str] = []
        value_node: ast.AST | None = None
        if isinstance(node, ast.Assign):
            target_names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_names = [node.target.id]
            value_node = node.value

        if value_node is None:
            continue
        matched = set(target_names) & {"PROVIDERS", "PROVIDER_ENV_SPECS", "ALL_ENV_VARS_TRACKED", "PROVIDER_KEY_ENV"}
        if not matched:
            continue
        try:
            literal = ast.literal_eval(value_node)
        except (ValueError, SyntaxError):
            continue

        if "ALL_ENV_VARS_TRACKED" in matched and isinstance(literal, (tuple, list, set, frozenset)):
            found.update(v for v in literal if isinstance(v, str) and re.fullmatch(r"[A-Z0-9_]+", v))
        if "PROVIDER_ENV_SPECS" in matched and isinstance(literal, (tuple, list)):
            for item in literal:
                if isinstance(item, (tuple, list)) and len(item) >= 2 and isinstance(item[1], str):
                    if re.fullmatch(r"[A-Z0-9_]+", item[1]):
                        found.add(item[1])
        if "PROVIDERS" in matched and isinstance(literal, dict):
            for item in literal.values():
                if isinstance(item, (tuple, list)) and len(item) >= 2 and isinstance(item[1], str):
                    if re.fullmatch(r"[A-Z0-9_]+", item[1]):
                        found.add(item[1])
        if "PROVIDER_KEY_ENV" in matched and isinstance(literal, dict):
            for val in literal.values():
                if isinstance(val, str) and re.fullmatch(r"[A-Z0-9_]+", val):
                    found.add(val)
    return found


def collect_code_env_vars(root: Path = ROOT) -> set[str]:
    code_vars: set[str] = set()
    scan_dirs = [root / "tools", root / ".agent-tools" / "mcp"]
    for directory in scan_dirs:
        if not directory.is_dir():
            continue
        for py in sorted(directory.glob("*.py")):
            text = py.read_text(encoding="utf-8", errors="replace")
            code_vars.update(_OS_ENVIRON_RE.findall(text))
            code_vars.update(_extract_declared_registry_vars(py))
    return code_vars


def read_env_key_names(env_path: Path) -> set[str]:
    """Read ONLY key names from .env; never store, hash, or inspect values."""
    names: set[str] = set()
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, _ = line.partition("=")
            key = key.strip()
            if key:
                names.add(key)
    return names


def main() -> int:
    compose_refs: set[str] = set()
    required_compose_refs: set[str] = set()

    for base_rel, overrides in COMPOSE_PAIRS:
        base_path = ROOT / base_rel
        try:
            base_services = _validate_base_compose(base_path)
            base_text = base_path.read_text(encoding="utf-8")
            refs, reqs = extract_compose_vars(base_text)
            compose_refs.update(refs)
            required_compose_refs.update(reqs)

            for ovr_rel, optional in overrides:
                ovr_path = ROOT / ovr_rel
                if not ovr_path.exists():
                    if optional:
                        print(f"{ovr_rel}: optional override not present; skipped")
                        continue
                    raise ValueError(f"{ovr_rel}: required override file missing")
                _validate_override_compose(ovr_path, base_rel, base_services)
                ovr_text = ovr_path.read_text(encoding="utf-8")
                o_refs, o_reqs = extract_compose_vars(ovr_text)
                compose_refs.update(o_refs)
                required_compose_refs.update(o_reqs)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL: {exc}", file=sys.stderr)
            return 1

    code_vars = collect_code_env_vars(ROOT)

    documented: set[str] = set()
    example = ROOT / ".env.example"
    if example.exists():
        for line in example.read_text(encoding="utf-8").splitlines():
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", line):
                documented.add(line.split("=", 1)[0])

    if not ENV.exists():
        print(".env not found; skipping .env coverage checks (compose structure validated)")
        missing_required = sorted(required_compose_refs)
        print(
            f"compose references {len(compose_refs)} vars "
            f"({len(required_compose_refs)} required without default)"
        )
        if missing_required:
            print(
                f"FAIL: required Compose variable(s) missing .env and lacking defaults: "
                f"{', '.join(missing_required)}",
                file=sys.stderr,
            )
            return 1
        print("VALIDATION PASSED")
        return 0

    env_names = read_env_key_names(ENV)
    missing_required = sorted(r for r in required_compose_refs if r not in env_names)
    optional_unset = sorted(
        r for r in (compose_refs - required_compose_refs) if r not in env_names
    )
    print(
        f"compose references {len(compose_refs)} vars; "
        f"required missing in .env: {missing_required or 'none'}; "
        f"optional defaulted unset: {optional_unset or 'none'}"
    )

    unused = sorted(n for n in env_names if n not in compose_refs and n not in code_vars)
    print(f".env vars not referenced by compose or code: {unused or 'none'}")
    undocumented = sorted(n for n in env_names if n not in documented)
    print(f".env vars not in .env.example: {undocumented or 'none'}")

    if missing_required:
        print(
            f"FAIL: required Compose variable(s) missing from .env and lacking defaults: "
            f"{', '.join(missing_required)}",
            file=sys.stderr,
        )
        return 1

    print("VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
