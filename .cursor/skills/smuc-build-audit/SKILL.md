---
name: smuc-build-audit
description: >-
  Run the catalogue build and audit gates before a PR: make build, make audit,
  sync-generated drift, SPL hallucinations/references, UC structure, gold
  profile. Use when validating changes, fixing CI failures, regenerating
  generated artefacts, or the user mentions make audit, sync-generated, or
  pre-PR checks.
---

# SMUC Build & Audit

Canonical CLI: `PYTHONPATH=src python3 -m splunk_uc <verb>` (Makefile sets this).

## Pre-PR checklist

```
Task progress:
- [ ] 1. make build
- [ ] 2. make audit  (or targeted verbs for the changed surface)
- [ ] 3. make sync-generated-check
- [ ] 4. If drift: make sync-generated && stage regenerated files
- [ ] 5. Focused pytest when tooling changed
```

```bash
make build
make audit
make sync-generated-check
# on failure:
make sync-generated
git add -A && git diff --staged   # review; commit only if user asked

PYTHONPATH=src python3 -m pytest tests/build/ tests/scripts/ -q
```

## Reproduce `audits-build` drift locally

`audits-build` unpacks the `catalog-dist` artifact before
`make sync-generated-check`. That tarball carries generated
`docs/evidence-packs/`, which changes `scripts/generate_doc_references.py` output
(related-doc links in APA footers). A bare tree can pass
`scripts/generate_doc_references.py --check` while CI fails.

```bash
make build    # or: gh run download <run-id> -n catalog-dist && tar -xzf catalog-dist.tar.gz
make sync-generated-check
```

## Target audits by change type

| Changed | Run |
|---|---|
| UC JSON | `audit-uc-structure --full`, `audit-content-quality`, `audit-gold-profile-v2`, `audit-spl-hallucinations`, `audit-spl-references --check` |
| SPL only | `audit-spl-grammar`, `audit-spl-hallucinations`, `audit-spl-references --check`, `audit-escu-drilldown-spl --check` |
| Prerequisites / wave | `audit-prerequisites --check` |
| Equipment / Cisco tags | `audit-equipment-app-map --check`, `audit-cisco-tag-evidence --check` |
| Compliance mappings | `audit-compliance-mappings`, `audit-regulation-alignment` |
| ID add/remove | `generate-id-ledger --check`, `audit-uc-ids` |
| Non-technical copy | `audit-non-technical-sync` |

## Full suite

```bash
make ci   # long: drift, unit tests and every CI gate
```

## Never hand-edit

`dist/**`, `catalog.json`, `api/`, `non-technical-view.js`,
`data/spl-reference.local.json`, auto-generated doc footers.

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
