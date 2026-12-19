---
name: smuc-build-audit
description: >-
  Run the catalogue build and audit gates before a PR: make build, make audit,
  generated sidecar fields, SPL hallucinations/references, UC structure, gold
  profile. Use when validating changes, fixing CI failures, regenerating
  generated artefacts, or the user mentions make audit, sync-generated, or
  pre-PR checks.
---

# SMUC Build & Audit

Canonical CLI: `PYTHONPATH=src python3 -m splunk_uc <verb>` (Makefile sets this).

## Pre-PR checklist

```
Task progress:
- [ ] 1. make build   (the same build CI runs)
- [ ] 2. make audit   (lint and content gates, or targeted verbs below)
- [ ] 3. If "Generated sidecar fields are current" fails: make sync-generated, stage the sidecars
- [ ] 4. Focused pytest when tooling changed
```

```bash
make build
make audit
# when generated sidecar fields are stale:
make sync-generated
git add -A && git diff --staged   # review; commit only if user asked

make test
```

## Target audits by change type

| Changed | Run |
|---|---|
| UC JSON | `audit-uc-structure --full`, `audit-template-text --check`, `audit-gold-profile-v2`, `audit-spl-hallucinations`, `audit-spl-references --check` |
| SPL only | `audit-spl-grammar`, `audit-spl-hallucinations`, `audit-spl-references --check`, `audit-escu-drilldown-spl --check` |
| Prerequisites / wave | `audit-prerequisites` |
| Equipment / Cisco tags | `audit-equipment-app-map --check`, `audit-cisco-tag-evidence --check` |
| Compliance mappings | `audit-compliance-mappings`, `audit-regulation-alignment` |
| ID add/remove | `generate-id-ledger --check`, `audit-uc-ids` |
| Category / subcategory text | `audit-catalog-schema` after `make build` |

## Full suite

```bash
make ci   # long: build, unit tests and every CI gate
```

## Never hand-edit

`dist/**`, `catalog.json`, `api/`, `data/spl-reference.local.json`.

Change the **generator** or source; let CI / `sync-generated` emit artefacts.

## Reproducibility (build-pipeline PRs)

```bash
make audit-reproducibility-fast   # ~30s smoke
# or full:
make audit-reproducibility        # ~90s two-build compare
```

## CI map

PR jobs live in `.github/workflows/ci.yml` (build, lint, unit-tests,
audits-content, audits-build, frontend). The gate jobs run
`python -m splunk_uc run-gates <group>`; the gates are listed in
`src/splunk_uc/gates.py`. Detail: `docs/ci-architecture.md`.
