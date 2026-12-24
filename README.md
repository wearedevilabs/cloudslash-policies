# CloudSlash Policies

Community CEL policy packs for [CloudSlash](https://github.com/wearedevilabs/CloudSlash-Core). Each pack under `policies/<name>/` defines metadata in `manifest.yaml`, CEL rules in `rules.yaml`, and an index entry in `registry.json`.

## Repository Layout

```text
cloudslash-policies/
├── registry.json                  # Canonical package index
├── policies/
│   └── <package-name>/
│       ├── manifest.yaml          # Package metadata
│       ├── rules.yaml             # CEL policy rules evaluated by PolicyMesh
│       └── tests.yaml             # Optional fixture test cases
└── scripts/
    └── validate.py                # Local and CI validator
```

## Policy Package Format

### `manifest.yaml`

Metadata file required in every `policies/<name>/` directory. All fields below are present in existing manifests and match `Manifest` in [`CloudSlash-Core/cloudslash/pkg/registry/types.go`](https://github.com/wearedevilabs/CloudSlash-Core/blob/main/cloudslash/pkg/registry/types.go).

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `name` | `string` | Yes | Lowercase kebab-case package identifier matching the directory name. |
| `version` | `string` | Yes | Semantic version string (e.g. `1.0.0`). |
| `type` | `string` | Yes | Must be `policy`. |
| `author` | `string` | Yes | Author handle or organization. |
| `description` | `string` | Yes | Concise one-line summary of the policy pack. |
| `tags` | `string[]` | Yes | Non-empty list of lowercase discovery tags. |
| `cloudslash_min_version` | `string` | Yes | Minimum compatible CloudSlash semver (e.g. `2.0.0`). |

### `rules.yaml`

Rule definitions consumed by CloudSlash Core's PolicyMesh CEL engine (`PolicyDoc` in [`pkg/engine/policy/loader.go`](https://github.com/wearedevilabs/CloudSlash-Core/blob/main/cloudslash/pkg/engine/policy/loader.go) and `DynamicRule` in [`pkg/engine/policy/cel_engine.go`](https://github.com/wearedevilabs/CloudSlash-Core/blob/main/cloudslash/pkg/engine/policy/cel_engine.go)).

#### Top-level keys

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `version` | `string` | Recommended | Policy document schema version, quoted as a string (e.g. `"1"`). |
| `name` | `string` | Recommended | Package identifier matching the directory name. |
| `rules` | `Rule[]` | Yes | Non-empty list of CEL rule definitions. |

#### Rule keys

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `string` | Yes | Unique rule identifier within the file. |
| `expression` | `string` | Yes* | Boolean CEL expression. Alias: `condition`. |
| `description` | `string` | Yes* | Human-readable explanation. Alias: `message`. |
| `severity` | `string` | No | `critical`, `warning`, or `info`. Defaults based on enforcement/action. |
| `enforcement` | `string` | No | `block`, `warn`, or `audit` (alias `action` also accepts `approve`). Defaults to `warn`. |
| `enforcement_mode` | `string` | No | `enforcing` or `shadow`. Defaults to `shadow` for `audit`, otherwise `enforcing`. |
| `priority` | `int` | No | Evaluation precedence (higher wins). |
| `providers` | `string[]` | No | Optional lowercase provider filter (e.g. `[aws]`, `[gcp]`). |
| `target_kinds` | `string[]` | No | Optional resource kind filter (e.g. `["ec2:instance"]`). |

*\*Provide either `expression` or `condition`, and either `description` or `message`.*

#### CEL Evaluation Variables

Available in every rule expression (per `EvaluationContext` in `cel_engine.go` and `EvalContextFromNode` in `loader.go`):

| Variable | CEL Type | Description |
| :--- | :--- | :--- |
| `id` | `string` | Canonical resource CRN |
| `kind` | `string` | Resource type/kind |
| `provider` | `string` | Lowercase provider (`aws`, `gcp`, `azure`, `github`, ...) |
| `region` | `string` | Lowercase region or scope (`us-east-1`, `global`, ...) |
| `cost` | `double` | Estimated monthly cost in USD |
| `is_waste` | `bool` | Whether plugin heuristics already flagged the resource as waste |
| `tags` | `map<string, string>` | Resource tags |
| `traits` | `list<string>` | Graph traits |
| `props` | `map<string, dyn>` | Full JSON property map emitted by the provider plugin |
| `node` | `map<string, dyn>` | Alias map containing the node fields above |
| `resource` | `dyn` | Typed resource struct or fallback property map |

### `registry.json`

Every package under `policies/<name>/` must have a matching object in `registry.json`:

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `name` | `string` | Yes | Matches `manifest.yaml` `name` and directory name. |
| `type` | `string` | Yes | Must be `"policy"`. |
| `version` | `string` | Yes | Matches `manifest.yaml` `version`. |
| `author` | `string` | Yes | Matches `manifest.yaml` `author`. |
| `description` | `string` | Yes | Matches `manifest.yaml` `description`. |
| `tags` | `string[]` | Yes | Matches `manifest.yaml` `tags`. |
| `path` | `string` | Yes | Must be `"policies/<name>"`. |
| `beta` | `bool` | No | Optional beta flag. |

### `tests.yaml` (optional)

Fixture cases evaluated by `TestRegistryPackFixtures` in CloudSlash Core:

```yaml
cases:
  - name: untagged expensive resource hits
    rule: require-owner-tag
    hit: true
    cost: 150.0
    props:
      Tags: {}
```

## Complete Worked Example

The fictional `tagging-baseline` pack below shows all files required for a new policy package:

**`policies/tagging-baseline/manifest.yaml`**

```yaml
name: tagging-baseline
version: 1.0.0
type: policy
author: example-org
description: Require owner and environment tags on billable cloud resources
tags: [tagging, governance, finops]
cloudslash_min_version: 2.0.0
```

**`policies/tagging-baseline/rules.yaml`**

```yaml
version: "1"
name: tagging-baseline
rules:
  - id: require-owner-tag
    description: Warn on billable resources missing an owner or team tag
    severity: warning
    enforcement: warn
    priority: 60
    expression: "cost > 0.0 && !('owner' in tags) && !('team' in tags)"

  - id: flag-untagged-high-spend
    description: Block automated changes to high-spend resources without an owner tag
    severity: critical
    enforcement: block
    priority: 95
    expression: "cost >= 1000.0 && !('owner' in tags)"
```

**`registry.json` entry**

```json
{
  "name": "tagging-baseline",
  "type": "policy",
  "version": "1.0.0",
  "author": "example-org",
  "description": "Require owner and environment tags on billable cloud resources",
  "tags": ["tagging", "governance", "finops"],
  "path": "policies/tagging-baseline"
}
```

## Installing and Using Policies

With the CloudSlash CLI (`cs`):

```bash
# Install a policy pack from the registry
cs plugin install cost-guardrails

# List active policy packs and compiled CEL rules
cs policy list

# Validate CEL compilation and type-checking for a rules file
cs policy validate policies/cost-guardrails/rules.yaml

# Dry-run rules against the latest local scan snapshot
cs policy test policies/cost-guardrails/rules.yaml

# Run a scan with an explicit rules file
cs scan --rules policies/cost-guardrails/rules.yaml --fail-on=warning
```

Installed policy packs live under `~/.cloudslash/policies/<name>/` and are loaded automatically on every `cs scan` and `cs tui` run.

## Local Validation

Validate package layout, YAML/JSON syntax, schema fields, and `registry.json` sync locally:

```bash
python3 scripts/validate.py
```

Requires [PyYAML](https://pyyaml.org/) (`python3 -m pip install pyyaml`, or `/usr/bin/python3` on Debian/Ubuntu with `python3-yaml` installed).

If you have the `cs` CLI installed, also compile and type-check every `rules.yaml` with `cs policy validate <path>`.

## Current Packages

| Package | Version | Listed in `registry.json` | Files Present |
| :--- | :--- | :---: | :--- |
| `aws-modernization` | `1.0.0` | Yes | `manifest.yaml` (missing `rules.yaml`) |
| `aws-waste` | `1.0.0` | No | `manifest.yaml`, `rules.yaml` (contains manifest keys instead of `rules`) |
| `cost-guardrails` | `1.0.0` | Yes | `manifest.yaml` (missing `rules.yaml`) |
| `dev-cleanup` | `1.0.0` | Yes | `manifest.yaml` (missing `rules.yaml`) |
| `soc2-compliance` | `1.0.0` | Yes | `manifest.yaml` (missing `rules.yaml`) |

Run `python3 scripts/validate.py` to see the exact list of pending package discrepancies.

## Links & Community

- [CloudSlash Core](https://github.com/wearedevilabs/CloudSlash-Core) — engine, CLI (`cs`), and PolicyMesh CEL runtime
- [CloudSlash Docs](https://github.com/wearedevilabs/CloudSlash-Docs) — documentation site and CEL policy guides
- [CloudSlash Plugins](https://github.com/wearedevilabs/cloudslash-plugins) — community provider plugins
- [CONTRIBUTING.md](CONTRIBUTING.md) — how to submit a policy pack
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — community standards (Contributor Covenant 2.1)
- [AGENTS.md](AGENTS.md) — concise guide for AI coding agents
