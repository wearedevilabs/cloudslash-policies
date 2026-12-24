# Contributing to CloudSlash Policies

Thank you for contributing community policy packs to CloudSlash.

## Adding a New Policy Pack

1. **Create a package directory** under `policies/<name>/` using lowercase kebab-case (for example, `policies/gcp-cost-guardrails/`).
2. **Add `manifest.yaml`** with all required metadata fields:
   - `name` (matches directory name)
   - `version` (semver, e.g. `1.0.0`)
   - `type: policy`
   - `author`
   - `description`
   - `tags` (non-empty list of lowercase tags)
   - `cloudslash_min_version` (semver, e.g. `2.0.0`)
3. **Add `rules.yaml`** with CEL rules following the CloudSlash Core `PolicyDoc` schema:
   - `version: "1"` (quoted string)
   - `name: <package-name>`
   - `rules:` non-empty list where each entry includes a unique `id`, a boolean `expression` (or `condition`), and a `description` (or `message`).
   - Optional fields: `severity` (`critical` | `warning` | `info`), `enforcement` (`block` | `warn` | `audit`), `enforcement_mode` (`enforcing` | `shadow`), `priority` (int), `providers`, `target_kinds`.
4. **Optionally add `tests.yaml`** with fixture cases (`cases: [{ name, rule, hit, cost, props }]`) covering both positive and negative matches for each rule.
5. **Register the package in `registry.json`** by adding a matching entry under `packages` with `path: "policies/<name>"` and identical `name`, `type`, `version`, `author`, `description`, and `tags`.
6. **Run local validation**:
   ```bash
   python3 scripts/validate.py
   ```
   If you have the CloudSlash CLI installed, also verify CEL compilation and type-checking:
   ```bash
   cs policy validate policies/<name>/rules.yaml
   ```
7. **Open a pull request** against `main` using the PR template. Include validation output and summarize what each rule detects or blocks.

## Updating an Existing Policy Pack

- Bump `version` in both `policies/<name>/manifest.yaml` and `registry.json` using semantic versioning.
- Keep `name`, `type`, `author`, `description`, and `tags` synchronized between `manifest.yaml` and `registry.json`.
- Avoid breaking existing rule `id` values in minor or patch releases.

## Pull Request Checklist

- `python3 scripts/validate.py` passes cleanly for your package (note any unrelated pre-existing discrepancies in the PR description).
- `git diff --check` reports no whitespace errors or conflict markers.
- No credentials, internal account IDs, or private resource identifiers appear in rules, examples, or test fixtures.
- Every CEL expression is defensive against missing property keys (e.g. `'State' in props && string(props.State) == 'available'`).

## Code of Conduct

Participation in this repository is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
