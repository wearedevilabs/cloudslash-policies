# AGENTS.md

Concise guide for AI coding agents working in `wearedevilabs/cloudslash-policies`.

## Repository Contract

Each community policy pack lives at `policies/<name>/` (`<name>` is lowercase kebab-case) and must stay synchronized with `registry.json`.

Runtime consumers live in [`wearedevilabs/CloudSlash-Core`](https://github.com/wearedevilabs/CloudSlash-Core):
- `registry.json` / `manifest.yaml`: `cloudslash/pkg/registry/types.go`
- `rules.yaml`: `cloudslash/pkg/engine/policy/loader.go` (`PolicyDoc`) and `cel_engine.go` (`DynamicRule`)
- `tests.yaml` (optional): `cloudslash/pkg/engine/policy/pack_fixtures_test.go`

## Required Files & Schemas

### `policies/<name>/manifest.yaml`
Required fields (all non-empty unless noted):
- `name`: matches directory name (`^[a-z0-9]+(?:-[a-z0-9]+)*$`)
- `version`: semver string (e.g. `1.0.0`)
- `type`: `policy`
- `author`: author handle or org
- `description`: one-line summary
- `tags`: non-empty list of lowercase tag strings
- `cloudslash_min_version`: semver string (e.g. `2.0.0`)

### `policies/<name>/rules.yaml`
Allowed top-level keys:
- `version`: quoted string (e.g. `"1"`)
- `name`: matches directory name
- `rules`: non-empty list of rule mappings

Each rule requires:
- `id`: unique non-empty string within the file
- `expression` (or alias `condition`): non-empty boolean CEL expression
- `description` (or alias `message`): non-empty human-readable text

Optional rule keys:
- `severity`: `critical` | `warning` | `info`
- `enforcement` (or alias `action`): `block` | `warn` | `audit` (plus `approve` for `action`)
- `enforcement_mode`: `enforcing` | `shadow`
- `priority`: integer
- `providers`: non-empty list of lowercase provider strings (e.g. `[aws]`)
- `target_kinds`: non-empty list of resource kind strings

Never copy `manifest.yaml` fields (`type`, `author`, `tags`, `cloudslash_min_version`) into `rules.yaml`.

### `registry.json`
- Top-level: `{ "version": 1, "packages": [ ... ] }`
- Every directory under `policies/` must have exactly one entry in `packages`, and vice versa.
- Entry fields: `name`, `type` (`"policy"`), `version`, `author`, `description`, `tags`, `path` (`"policies/<name>"`), optional boolean `beta`.
- `name`, `type`, `version`, `author`, `description`, and `tags` must match `policies/<name>/manifest.yaml` verbatim.

## Validation Commands

Run before opening a PR:

```bash
python3 scripts/validate.py
git diff --check
```

Note: on Debian/Ubuntu where pyenv lacks PyYAML, use `/usr/bin/python3 scripts/validate.py` (or install `pyyaml`).

If the `cs` CLI is available, also run:

```bash
cs policy validate policies/<name>/rules.yaml
```

## Working Rules

- Inspect `git status -sb` before editing; work on a feature branch, never push directly to `main`.
- Do not weaken `scripts/validate.py` or invent placeholder rules to hide existing package discrepancies — report them explicitly.
- Keep CEL expressions null/key-safe (check `'key' in props` or `'key' in tags` before indexing).
- Never commit credentials, account IDs, or private resource identifiers.
