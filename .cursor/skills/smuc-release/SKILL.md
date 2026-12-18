---
name: smuc-release
description: >-
  Coordinate catalogue releases: VERSION and CHANGELOG.md in sync. Use when
  bumping a version, cutting a release, editing CHANGELOG Unreleased, or
  syncing release notes. Always ask the user before bumping VERSION.
---

# SMUC Release

`VERSION` is the single source of truth. `python -m splunk_uc
prepare-release --check` is the CI gate: the newest `CHANGELOG.md`
heading, `CITATION.cff`, `openapi.yaml` and the `regulations.html`
footer must match `VERSION`. The build renders the site's release notes
from `CHANGELOG.md`.

## Hard rule

**Ask the user before bumping `VERSION`.** Recommend major/minor/patch with
rationale; wait for confirmation.

Maintainer-only: `VERSION`. Subagents may append under
`CHANGELOG.md` `## [Unreleased]` only.

## Cut a release (after user confirms the version)

```
Task progress:
- [ ] 1. Confirm version with user
- [ ] 2. Move Unreleased → ## [X.Y.Z] - YYYY-MM-DD (keep an empty ## [Unreleased])
- [ ] 3. prepare-release --version X.Y.Z, then generate-id-ledger
- [ ] 4. make build
- [ ] 5. prepare-release --check
- [ ] 6. Tag vX.Y.Z (release.yml records the id-ledger revisions)
```

```bash
PYTHONPATH=src python3 -m splunk_uc prepare-release --version X.Y.Z  # VERSION, CITATION.cff, openapi.yaml, regulations.html
PYTHONPATH=src python3 -m splunk_uc generate-id-ledger               # the ledger records catalogueVersion
make build
PYTHONPATH=src python3 -m splunk_uc prepare-release --check
```

## Semver guidance for this repo

| Bump | When |
|---|---|
| patch | Content fixes, audit tightenings, doc corrections |
| minor | New feature surface (API/MCP/schema additive), large content programmes |
| major | Breaking schema / API / identity contracts |

## Do not

- Force-push `main`
