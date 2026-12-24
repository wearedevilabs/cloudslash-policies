## Summary

<!-- Describe what this PR adds, updates, or fixes. -->

## Policy Package Changes

- Package(s) touched: <!-- e.g. policies/tagging-baseline -->
- `registry.json` updated to stay in sync: <!-- Yes / No / Not applicable -->

## Validation

Paste the output of local validation commands:

```text
python3 scripts/validate.py
```

<!-- If you have the CloudSlash CLI installed, also include: `cs policy validate policies/<name>/rules.yaml` -->

## Checklist

- [ ] `policies/<name>/manifest.yaml` includes all required fields and matches the directory name
- [ ] `policies/<name>/rules.yaml` defines valid CEL rules using the `PolicyDoc` schema (`rules:` list with unique `id`, `expression`/`condition`, and `description`/`message`)
- [ ] `registry.json` stays synchronized with `policies/` (`name`, `type`, `version`, `author`, `description`, `tags`, `path`)
- [ ] `python3 scripts/validate.py` passes (or unrelated pre-existing discrepancies are noted above)
- [ ] `git diff --check` reports no whitespace issues
- [ ] No credentials, private account IDs, or sensitive resource identifiers included
