---
name: smuc-release
description: >-
  Coordinate catalogue releases: VERSION and CHANGELOG.md in sync, metrics
  snapshots, stewardship digest. Use when
  bumping a version, cutting a release, editing CHANGELOG Unreleased, or
  syncing release notes. Always ask the user before bumping VERSION.
---

# SMUC Release

`VERSION` is the single source of truth. CI enforces the pair
`VERSION` ↔ top `CHANGELOG.md` heading. The build renders the site's
release notes from `CHANGELOG.md`.

## Hard rule

**Ask the user before bumping `VERSION`.** Recommend major/minor/patch with
rationale; wait for confirmation.

Maintainer-only: `VERSION`. Subagents may append under
`CHANGELOG.md` `## [Unreleased]` only.

## Cut a release (after user confirms the version)

```
Task progress:
- [ ] 1. Confirm version with user
- [ ] 2. Move Unreleased → ## [X.Y.Z] - YYYY-MM-DD
- [ ] 3. Write VERSION
- [ ] 4. make build && make snapshot-metrics
- [ ] 5. generate-id-ledger --record-revisions when cutting (release.yml path)
- [ ] 6. Verify VERSION matches the top CHANGELOG heading
```

```bash
# after VERSION + CHANGELOG updated:
test "$(cat VERSION)" = "$(grep -oE '^[0-9]+\.[0-9]+\.[0-9]+' VERSION)"
# top changelog heading must match VERSION
head -n 40 CHANGELOG.md | head -20

make build
make snapshot-metrics   # writes data/metrics-history/<VERSION>.json
# optional:
make stewardship-digest
```

`scripts/snapshot_metrics.py --check` fails when VERSION bumps without a
matching metrics-history file.

## Semver guidance for this repo

| Bump | When |
|---|---|
| patch | Content fixes, audit tightenings, doc corrections |
| minor | New feature surface (API/MCP/schema additive), large content programmes |
| major | Breaking schema / API / identity contracts |

## Do not

- Refresh `data/metrics-history/` opportunistically outside a release
- Force-push `main`
