---
name: smuc-release
description: >-
  Coordinate catalogue releases: VERSION triple sync with CHANGELOG.md and
  index.html release notes, metrics snapshots, stewardship digest. Use when
  bumping a version, cutting a release, editing CHANGELOG Unreleased, or
  syncing release notes. Always ask the user before bumping VERSION.
---

# SMUC Release

`VERSION` is the single source of truth. CI enforces the triple:

`VERSION` ↔ top `CHANGELOG.md` heading ↔ `index.html` release-notes block.

## Hard rule

**Ask the user before bumping `VERSION`.** Recommend major/minor/patch with
rationale; wait for confirmation.

Maintainer-only: `VERSION`, release-notes block. Subagents may append under
`CHANGELOG.md` `## [Unreleased]` only.

## Cut a release (after user confirms the version)

```
Task progress:
- [ ] 1. Confirm version with user
- [ ] 2. Move Unreleased → ## [X.Y.Z] - YYYY-MM-DD
- [ ] 3. Write VERSION
- [ ] 4. Sync index.html release notes (via normal build/publish flow — do not invent a parallel block)
- [ ] 5. make build && make snapshot-metrics
- [ ] 6. generate-id-ledger --record-revisions when cutting (release.yml path)
- [ ] 7. Verify triple consistency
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

- Edit `index.html` release notes by hand as a one-off — update CHANGELOG and
  follow the maintained HTML sync / build path (`docs/DESIGN.md`)
- Refresh `data/metrics-history/` opportunistically outside a release
- Force-push `main`
