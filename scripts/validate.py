#!/usr/bin/env python3
"""Validate CloudSlash policy packages and registry.json consistency.

Matches the runtime contracts in CloudSlash-Core:
  - registry.json: pkg/registry/types.go (RegistryIndex / Package)
  - manifest.yaml: pkg/registry/types.go (Manifest)
  - rules.yaml:    pkg/engine/policy/loader.go (PolicyDoc) & cel_engine.go (DynamicRule)
  - tests.yaml:    pkg/engine/policy/pack_fixtures_test.go (optional)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("error: PyYAML is required (install with `pip install pyyaml` or use /usr/bin/python3)")

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")

MANIFEST_REQUIRED_STRINGS = (
    "name",
    "version",
    "type",
    "author",
    "description",
    "cloudslash_min_version",
)
MANIFEST_ALLOWED_KEYS = set(MANIFEST_REQUIRED_STRINGS) | {"tags"}

REGISTRY_REQUIRED_STRINGS = ("name", "type", "version", "author", "description", "path")
REGISTRY_ALLOWED_KEYS = set(REGISTRY_REQUIRED_STRINGS) | {"tags", "beta"}

RULES_ALLOWED_TOP_KEYS = {"version", "name", "rules"}
RULE_ALLOWED_KEYS = {
    "id",
    "condition",
    "expression",
    "action",
    "enforcement",
    "severity",
    "priority",
    "target_kinds",
    "providers",
    "enforcement_mode",
    "message",
    "description",
}
VALID_SEVERITIES = {"critical", "warning", "info"}
VALID_ACTIONS = {"block", "warn", "audit", "approve"}
VALID_ENFORCEMENT_MODES = {"enforcing", "shadow"}


def is_non_empty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_string_list(value: object, *, allow_empty: bool = False) -> bool:
    if not isinstance(value, list):
        return False
    if not allow_empty and not value:
        return False
    return all(is_non_empty_str(item) for item in value)


def load_yaml(path: Path, errors: list[str]) -> object | None:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"{path}: invalid YAML: {exc}")
    except OSError as exc:
        errors.append(f"{path}: cannot read file: {exc}")
    return None


def validate_registry(root: Path, errors: list[str]) -> dict[str, dict]:
    registry_path = root / "registry.json"
    entries: dict[str, dict] = {}

    if not registry_path.is_file():
        errors.append("registry.json: file not found")
        return entries

    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        errors.append(f"registry.json: invalid JSON: {exc}")
        return entries

    if not isinstance(data, dict):
        errors.append("registry.json: top-level value must be a JSON object")
        return entries

    version = data.get("version")
    if type(version) is not int or version != 1:
        errors.append(f"registry.json: 'version' must be integer 1, got {version!r}")

    packages = data.get("packages")
    if not isinstance(packages, list):
        errors.append("registry.json: 'packages' must be a list")
        return entries

    for idx, pkg in enumerate(packages):
        label = f"registry.json: packages[{idx}]"
        if not isinstance(pkg, dict):
            errors.append(f"{label}: entry must be an object")
            continue

        unknown = sorted(set(pkg.keys()) - REGISTRY_ALLOWED_KEYS)
        if unknown:
            errors.append(f"{label}: unknown key(s): {', '.join(unknown)}")

        for key in REGISTRY_REQUIRED_STRINGS:
            if not is_non_empty_str(pkg.get(key)):
                errors.append(f"{label}: missing or empty string '{key}'")

        name = pkg.get("name")
        if is_non_empty_str(name):
            label = f"registry.json: package '{name}'"
            if not NAME_RE.match(name):
                errors.append(f"{label}: name must be lowercase kebab-case")
            if name in entries:
                errors.append(f"{label}: duplicate package entry")
            else:
                entries[name] = pkg

            expected_path = f"policies/{name}"
            if pkg.get("path") != expected_path:
                errors.append(f"{label}: 'path' must be '{expected_path}', got {pkg.get('path')!r}")

        if pkg.get("type") != "policy":
            errors.append(f"{label}: 'type' must be 'policy', got {pkg.get('type')!r}")

        pkg_ver = pkg.get("version")
        if is_non_empty_str(pkg_ver) and not SEMVER_RE.match(pkg_ver):
            errors.append(f"{label}: 'version' must be valid semver, got {pkg_ver!r}")

        if not is_string_list(pkg.get("tags")):
            errors.append(f"{label}: 'tags' must be a non-empty list of non-empty strings")

        if "beta" in pkg and not isinstance(pkg["beta"], bool):
            errors.append(f"{label}: 'beta' must be a boolean")

    return entries


def validate_manifest(
    pkg_dir: Path,
    pkg_name: str,
    reg_entry: dict | None,
    errors: list[str],
) -> None:
    manifest_path = pkg_dir / "manifest.yaml"
    rel = f"policies/{pkg_name}/manifest.yaml"
    if not manifest_path.is_file():
        errors.append(f"{rel}: missing required file")
        return

    data = load_yaml(manifest_path, errors)
    if data is None:
        return
    if not isinstance(data, dict):
        errors.append(f"{rel}: top-level value must be a YAML mapping")
        return

    unknown = sorted(set(data.keys()) - MANIFEST_ALLOWED_KEYS)
    if unknown:
        errors.append(f"{rel}: unknown key(s): {', '.join(unknown)}")

    for key in MANIFEST_REQUIRED_STRINGS:
        if not is_non_empty_str(data.get(key)):
            errors.append(f"{rel}: missing or empty string '{key}'")

    if is_non_empty_str(data.get("name")) and data["name"] != pkg_name:
        errors.append(f"{rel}: 'name' ({data['name']!r}) does not match directory name ({pkg_name!r})")

    if data.get("type") != "policy":
        errors.append(f"{rel}: 'type' must be 'policy', got {data.get('type')!r}")

    for semver_key in ("version", "cloudslash_min_version"):
        val = data.get(semver_key)
        if is_non_empty_str(val) and not SEMVER_RE.match(val):
            errors.append(f"{rel}: '{semver_key}' must be valid semver, got {val!r}")

    if not is_string_list(data.get("tags")):
        errors.append(f"{rel}: 'tags' must be a non-empty list of non-empty strings")

    if reg_entry is not None:
        for sync_key in ("name", "type", "version", "author", "description", "tags"):
            if sync_key in data and sync_key in reg_entry and data[sync_key] != reg_entry[sync_key]:
                errors.append(
                    f"{rel}: '{sync_key}' ({data[sync_key]!r}) does not match "
                    f"registry.json ({reg_entry[sync_key]!r})"
                )


def validate_rules(pkg_dir: Path, pkg_name: str, errors: list[str]) -> set[str]:
    rules_path = pkg_dir / "rules.yaml"
    rel = f"policies/{pkg_name}/rules.yaml"
    rule_ids: set[str] = set()

    if not rules_path.is_file():
        errors.append(f"{rel}: missing required file")
        return rule_ids

    data = load_yaml(rules_path, errors)
    if data is None:
        return rule_ids
    if not isinstance(data, dict):
        errors.append(f"{rel}: top-level value must be a YAML mapping")
        return rule_ids

    unknown_top = sorted(set(data.keys()) - RULES_ALLOWED_TOP_KEYS)
    if unknown_top:
        errors.append(f"{rel}: unexpected top-level key(s): {', '.join(unknown_top)}")

    if "version" in data and not is_non_empty_str(data["version"]):
        errors.append(f"{rel}: 'version' must be a non-empty string (quote numeric versions, e.g. \"1\")")

    if "name" in data:
        if not is_non_empty_str(data["name"]):
            errors.append(f"{rel}: 'name' must be a non-empty string")
        elif data["name"] != pkg_name:
            errors.append(f"{rel}: 'name' ({data['name']!r}) does not match directory name ({pkg_name!r})")

    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append(f"{rel}: missing or empty required 'rules' list")
        return rule_ids

    for idx, rule in enumerate(rules):
        rlabel = f"{rel}: rules[{idx}]"
        if not isinstance(rule, dict):
            errors.append(f"{rlabel}: rule must be a YAML mapping")
            continue

        unknown_rule = sorted(set(rule.keys()) - RULE_ALLOWED_KEYS)
        if unknown_rule:
            errors.append(f"{rlabel}: unknown key(s): {', '.join(unknown_rule)}")

        rid = rule.get("id")
        if not is_non_empty_str(rid):
            errors.append(f"{rlabel}: missing or empty 'id'")
        else:
            rlabel = f"{rel}: rule '{rid}'"
            if rid in rule_ids:
                errors.append(f"{rlabel}: duplicate rule id")
            rule_ids.add(rid)

        if not (is_non_empty_str(rule.get("expression")) or is_non_empty_str(rule.get("condition"))):
            errors.append(f"{rlabel}: missing non-empty 'expression' (or 'condition')")

        if not (is_non_empty_str(rule.get("description")) or is_non_empty_str(rule.get("message"))):
            errors.append(f"{rlabel}: missing non-empty 'description' (or 'message')")

        if "severity" in rule:
            sev = rule["severity"]
            if not isinstance(sev, str) or sev not in VALID_SEVERITIES:
                errors.append(
                    f"{rlabel}: invalid 'severity' {sev!r} (expected one of {sorted(VALID_SEVERITIES)})"
                )

        for action_key in ("enforcement", "action"):
            if action_key in rule:
                act = rule[action_key]
                if not isinstance(act, str) or act.lower() not in VALID_ACTIONS:
                    errors.append(
                        f"{rlabel}: invalid '{action_key}' {act!r} (expected one of {sorted(VALID_ACTIONS)})"
                    )

        if "enforcement_mode" in rule:
            mode = rule["enforcement_mode"]
            if not isinstance(mode, str) or mode not in VALID_ENFORCEMENT_MODES:
                errors.append(
                    f"{rlabel}: invalid 'enforcement_mode' {mode!r} "
                    f"(expected one of {sorted(VALID_ENFORCEMENT_MODES)})"
                )

        if "priority" in rule and type(rule["priority"]) is not int:
            errors.append(f"{rlabel}: 'priority' must be an integer, got {rule['priority']!r}")

        for list_key in ("providers", "target_kinds"):
            if list_key in rule and not is_string_list(rule[list_key]):
                errors.append(f"{rlabel}: '{list_key}' must be a non-empty list of non-empty strings")

    return rule_ids


def validate_tests(pkg_dir: Path, pkg_name: str, rule_ids: set[str], errors: list[str]) -> None:
    tests_path = pkg_dir / "tests.yaml"
    if not tests_path.is_file():
        return

    rel = f"policies/{pkg_name}/tests.yaml"
    data = load_yaml(tests_path, errors)
    if data is None:
        return
    if not isinstance(data, dict):
        errors.append(f"{rel}: top-level value must be a YAML mapping")
        return

    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        errors.append(f"{rel}: 'cases' must be a non-empty list")
        return

    for idx, case in enumerate(cases):
        clabel = f"{rel}: cases[{idx}]"
        if not isinstance(case, dict):
            errors.append(f"{clabel}: case must be a YAML mapping")
            continue
        if not is_non_empty_str(case.get("name")):
            errors.append(f"{clabel}: missing or empty 'name'")
        rule_ref = case.get("rule")
        if not is_non_empty_str(rule_ref):
            errors.append(f"{clabel}: missing or empty 'rule'")
        elif rule_ids and rule_ref not in rule_ids:
            errors.append(f"{clabel}: references unknown rule id '{rule_ref}'")
        if not isinstance(case.get("hit"), bool):
            errors.append(f"{clabel}: 'hit' must be a boolean")
        if "cost" in case and not (isinstance(case["cost"], (int, float)) and not isinstance(case["cost"], bool)):
            errors.append(f"{clabel}: 'cost' must be a number")
        if "props" in case and not isinstance(case["props"], dict):
            errors.append(f"{clabel}: 'props' must be a mapping")


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    policies_dir = root / "policies"
    errors: list[str] = []

    reg_entries = validate_registry(root, errors)

    if not policies_dir.is_dir():
        errors.append("policies/: directory not found")
        pkg_dirs: list[Path] = []
    else:
        pkg_dirs = sorted(
            p for p in policies_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
        )

    disk_names = {p.name for p in pkg_dirs}
    reg_names = set(reg_entries.keys())

    for missing_from_reg in sorted(disk_names - reg_names):
        errors.append(f"registry.json: missing entry for 'policies/{missing_from_reg}'")

    for missing_on_disk in sorted(reg_names - disk_names):
        errors.append(f"policies/{missing_on_disk}: listed in registry.json but directory does not exist")

    for pkg_dir in pkg_dirs:
        pkg_name = pkg_dir.name
        if not NAME_RE.match(pkg_name):
            errors.append(f"policies/{pkg_name}: directory name must be lowercase kebab-case")
        validate_manifest(pkg_dir, pkg_name, reg_entries.get(pkg_name), errors)
        rule_ids = validate_rules(pkg_dir, pkg_name, errors)
        validate_tests(pkg_dir, pkg_name, rule_ids, errors)

    snap_path = root / "testdata" / "sample-snapshot.json"
    if snap_path.is_file():
        try:
            snap_data = json.loads(snap_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"testdata/sample-snapshot.json: invalid JSON: {exc}")
        else:
            nodes = snap_data.get("nodes") if isinstance(snap_data, dict) else None
            if not isinstance(nodes, list) or len(nodes) == 0:
                errors.append("testdata/sample-snapshot.json: 'nodes' must be a non-empty list")
            else:
                for idx, node in enumerate(nodes):
                    if not isinstance(node, dict):
                        errors.append(f"testdata/sample-snapshot.json: nodes[{idx}] must be an object")
                        continue
                    crn_val = node.get("crn")
                    if not isinstance(crn_val, str) or not crn_val.startswith("crn:devi:"):
                        errors.append(f"testdata/sample-snapshot.json: nodes[{idx}].crn must start with 'crn:devi:'")
                    cost_val = node.get("cost", 0)
                    if isinstance(cost_val, bool) or not isinstance(cost_val, (int, float)) or cost_val < 0:
                        errors.append(f"testdata/sample-snapshot.json: nodes[{idx}].cost must be a non-negative number")

    if errors:
        print(f"FAIL: {len(errors)} validation error(s) found:\n")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"OK: validated {len(pkg_dirs)} policy package(s) and registry.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
