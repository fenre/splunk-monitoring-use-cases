# Schema Versioning Policy

> **Status:** Locked at v7.0.0. Ratified by
> [ADR-0011](adr/0011-schema-lineage-governance.md) on 2026-05-13. This
> document governs every JSON Schema in `schemas/` and every
> schema-validated artefact emitted to `dist/`. The HTTP/JSON API surface
> that consumes these schemas is governed separately by
> [`api-versioning.md`](api-versioning.md); URL stability is governed by
> [`url-scheme.md`](url-scheme.md).

## Mission

Let downstream consumers (Splunk apps, MCP servers, OSCAL validators, third-party
SIEM vendors, the project's own build) generate code, run validators, and persist
data against our schemas — and trust that those schemas evolve predictably.

## Where schemas live

The actual on-disk layout at HEAD (2026-05-13). Regenerate by running
`find schemas -name '*.schema.json' | sort`. The inventory currently
holds **18** schemas, 12 at the top level and 6 under `v2/`:

```
schemas/
  baselines.schema.json                Repo-overhaul baseline captures (data/baselines/v*.json)
  category.schema.json                 Per-category metadata (_category.json)
  coverage-baseline.schema.json        Coverage-tracking baseline (data/baselines/coverage-v*.json)
  evidence-pack-extras.schema.json     Auditor-facing evidence packs (cat-22)
  legal-review-signoff.schema.json     Legal review ledger entries
  license-inventory.schema.json        Dependency-license rollup (data/license-inventory.json)
  mapping-ledger.schema.json           UC ↔ regulation mapping ledger
  peer-review-signoff.schema.json      Peer review ledger entries
  per-regulation-phase3.2.schema.json  Per-regulation Phase 3.2 metadata bundle
  regulations-watch.schema.json        Regulatory-watch nightly diff format
  sme-review-signoff.schema.json       SME review ledger entries
  uc-profile-gold.json                 Gold-tier authoring profile (NOT a JSON Schema)
  uc.schema.json                       Use case (the central authoring schema)
  oscal/v1.1.1/                        Pinned NIST OSCAL fragments (component-definition, vendored upstream)
  v2/
    build-telemetry.schema.json        Per-build stage timing (dist/build-telemetry.json, non-reproducible builds only)
    catalog-index.schema.json          /api/v2/catalog-index.json
    metrics.schema.json                Catalogue health snapshot (dist/metrics.json)
    metrics-history-index.schema.json  Release-to-release trend index (data/metrics-history/index.json)
    search-index.schema.json           /api/v2/search-index.json
    stewardship-digest.schema.json     Weekly stewardship digest (dist/stewardship-digest.{json,md})
```

Schemas referenced but **not** yet committed (tracked as residual gaps):

* `regulation.schema.json`, `crosswalk.schema.json`,
  `evidence-pack.schema.json`, and `manifest.schema.json` are referenced
  by `tools/build/render_*` but live as Python type hints rather than
  JSON files. Their shape today is captured implicitly by the
  generators in `python3 -m splunk_uc generate-api-surface`.
* `schemas/stix/` is reserved for the planned STIX 2.1 export but does
  not yet exist on disk.
* `schemas/changelogs/` is the **live** home for per-schema CHANGELOG
  files. At HEAD it carries **18 changelogs** — one per committed
  schema. The v7.0.0 baseline of this document described it as
  "planned"; that is stale.

Every schema in `schemas/` MUST include the metadata headers listed below.
No CI audit checks the full set today. `tools/audits/schema_diff.py` reads
`version`, `x-stability`, and `$id` when it classifies a change (see
"Automated breaking-change detection").

## Required schema metadata

Every schema declares its lifecycle in its top-level keywords. Example:

```jsonc
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://splunk-monitoring.io/schemas/v2/uc.schema.json",
  "title": "Splunk Monitoring Use Case",
  "version": "2.0.0",
  "x-stability": "stable",
  "x-since": "v7.0",
  "x-deprecated": null,
  "x-replaces": "https://splunk-monitoring.io/schemas/v1/uc.schema.json",
  "x-replacedBy": null,
  "x-changelog": "/schemas/changelogs/uc.md",
  "type": "object",
  "properties": { /* … */ }
}
```

| Keyword | Required | Meaning |
|---|---|---|
| `$schema` | Yes | JSON Schema draft. Pinned to **2020-12** for v7.0.0. |
| `$id` | Yes | Permanent absolute URL. MUST embed the schema major version (`/schemas/v2/`). |
| `version` | Yes | semver of the schema (`MAJOR.MINOR.PATCH`). |
| `x-stability` | Yes | `stable`, `preview`, or `deprecated`. See "Stability levels" below. |
| `x-since` | Yes | First catalogue version this schema shipped in. |
| `x-deprecated` | No | Catalogue version when this schema was marked deprecated, or `null`. |
| `x-replaces` | No | `$id` of the previous major this schema supersedes, or `null`. |
| `x-replacedBy` | No | `$id` of the next major that supersedes this one, or `null`. |
| `x-changelog` | Yes | Path under `/schemas/changelogs/` documenting every change. |

`x-` keywords are JSON Schema's officially supported extension namespace; they're
ignored by validators that don't understand them and surfaced by tooling that does.

## Stability levels

| Level | Promise | Allowed changes within a major |
|---|---|---|
| **stable** | Permanent contract. Validates production data. | Additive only (new optional properties, new enum values, new `oneOf` branches). |
| **preview** | May change during the current major. Useful for early adopters. | Anything that isn't a major bump (additions, restructuring of optional properties, enum changes). |
| **deprecated** | Frozen. Use the schema in `x-replacedBy`. | None. |

A `stable` schema can never silently relax to `preview`. Going `stable → preview`
requires a major version bump and an ADR. Going `preview → stable` is a free
operation: it only happens when the maintainers commit to the additive-only
constraint.

## Versioning

semver, applied per schema:

| Bump | Trigger |
|---|---|
| **Patch** (`x.y.Z`) | Description text, examples, or `title` clarifications. No structural change. |
| **Minor** (`x.Y.z`) | Additive: new optional property, new enum value, new optional `$defs` entry, new optional `oneOf`/`anyOf` branch. |
| **Major** (`X.y.z`) | Breaking: remove/rename a property, narrow a type, shrink an enum, tighten validation in a way that rejects previously valid input, change `$id`. |

Every major bump moves the schema to a new `$id` path (`/schemas/v3/...`) and is
shipped alongside the previous major for the entire 12-month parallel-support
window required by [`api-versioning.md`](api-versioning.md).

## What is a breaking change?

| Change | Breaking? |
|---|---|
| Add an optional property | No |
| Remove a property (any required-ness) | Yes |
| Change a property's `type` | Yes |
| Make an optional property required | Yes |
| Make a required property optional | Yes (consumers may rely on its presence) |
| Add a value to an open enum | No (tolerant-consumer rule) |
| Remove a value from an enum | Yes |
| Tighten `pattern`, `minLength`, `maxLength`, `minimum`, `maximum` | Yes |
| Loosen `pattern`, `minLength`, `maxLength`, `minimum`, `maximum` | No |
| Add `$defs` | No |
| Remove `$defs` referenced from elsewhere | Yes |
| Replace `oneOf` with `anyOf` (or vice versa) | Yes |
| Add a new `oneOf` / `anyOf` branch | No (existing data still validates) |
| Reorder `properties` keys | No (semantically identical) |

CI blocks any of the "Yes" rows on a `stable` schema unless the change ships with
a major bump and a fresh `$id`.

## Per-schema CHANGELOG

Each schema has its own CHANGELOG at `schemas/changelogs/<name>.md`. Format:

```markdown
# uc.schema CHANGELOG

## 2.0.0 — 2026-04-18
- BREAKING: removed `legacyOwner` (deprecated in 1.4.0, sunset 2026-04-18).
- Added `lifecycleStatus` (oneOf: draft|review|published|archived).
- Migrated `status` to `lifecycleStatus` (see migration guide).

## 1.4.0 — 2025-04-10
- DEPRECATED: `legacyOwner` (use `owner`). Removal in 2.0.0.
- Added optional `lastVerifiedAt` (RFC 3339).

## 1.3.0 — …
```

Keeping the changelog in step with the schema body is a review responsibility;
`tools/audits/schema_diff.py` does not read the changelog.

## Automated breaking-change detection

`tools/audits/schema_diff.py` runs in CI on every PR as the
`Audit — schema diff` gate (content group in `src/splunk_uc/gates.py`,
`audits-content` job of `.github/workflows/ci.yml`). It uses the newest
`v*` tag as the baseline:

```bash
BASELINE_TAG="$(git tag -l 'v*' --sort=-version:refname | head -n1)"
python3 tools/audits/schema_diff.py --baseline-tag "${BASELINE_TAG}"
```

If the repository has no `v*` tag yet, the gate prints a workflow
notice and exits 0 (no baseline ref to compare against).

The audit:

1. Walks every `schemas/**/*.schema.json`.
2. Loads the baseline copy from `git show <baseline-tag>:schemas/...`.
3. Computes a structural diff (property add/remove, type change, enum change,
   constraint tighten/loosen, `$ref` chain change, `$id` change).
4. Classifies each change as additive, breaking, or metadata-only per the table
   above.
5. Cross-checks the change class against the schema's `version` bump:
   * Additive change with a patch bump → fail (must be minor).
   * Breaking change on a `stable` schema without a major bump → fail.
   * Breaking change on a `stable` schema without a fresh `$id` → fail.

The deprecation-marker rule (the previous major must have flagged a removal
deprecated for at least 12 months — see [`api-versioning.md`](api-versioning.md))
and the changelog entry are checked in review, not by the audit.

The schema-diff audit is a blocking gate in `.github/workflows/ci.yml`.

## Validation in the build

JSON files emitted to `dist/` declare their schema in a `$schema` key. The build
itself validates only the source UCs (see below). The artefact-to-schema map,
current state plus planned additions:

| Artefact | Schema | Status |
|---|---|---|
| `dist/uc/UC-X.Y.Z/index.json` | `schemas/uc.schema.json` | Live |
| `dist/category/<slug>/index.json` | `schemas/category.schema.json` | Live |
| `dist/api/v2/catalog-index.json` | `schemas/v2/catalog-index.schema.json` | Live |
| `dist/api/v2/search-index.json` | `schemas/v2/search-index.schema.json` | Live |
| `dist/metrics.json` | `schemas/v2/metrics.schema.json` | Live |
| `data/metrics-history/index.json` | `schemas/v2/metrics-history-index.schema.json` | Live |
| `dist/stewardship-digest.json` | `schemas/v2/stewardship-digest.schema.json` | Live |
| `dist/build-telemetry.json` | `schemas/v2/build-telemetry.schema.json` | Live (non-reproducible builds only) |
| `data/baselines/v<VERSION>.json` | `schemas/baselines.schema.json` | Live (Phase 0) |
| `data/baselines/coverage-v*.json` | `schemas/coverage-baseline.schema.json` | Live |
| `data/license-inventory.json` | `schemas/license-inventory.schema.json` | Live |
| `dist/uc/UC-X.Y.Z/oscal.json` | `schemas/oscal/component-definition.schema.json` | Planned |
| `dist/uc/UC-X.Y.Z/stix.json` | `schemas/stix/bundle.schema.json` | Planned (STIX export) |
| `dist/regulation/<slug>/index.json` | `schemas/regulation.schema.json` | Planned (regulation schema) |
| `dist/api/v1/manifest.json` | `schemas/manifest.schema.json` | Planned (manifest schema) |

Source-of-truth files in `content/cat-NN-slug/UC-X.Y.Z.json` are validated by
the loader in `tools/build/parse_content.py` (Draft 2020-12 against
`schemas/uc.schema.json`) before any build runs. Validation failure blocks
the PR via the structure audit and the pre-commit hook
`python3 -m splunk_uc validate-uc-schema-staged` (Phase 0).

## Distribution

Schemas are published with the site:

* **GitHub Pages**: served at `https://splunk-monitoring.io/schemas/v{N}/...`.
  These URLs are the canonical `$id` values.
* **jsDelivr**: served automatically at `https://cdn.jsdelivr.net/gh/<owner>/<repo>@v<tag>/schemas/...`
  for fixed-tag pinning.

No npm or PyPI schema packages are published from this repo.

## Migration guides

Every schema major ships with a migration guide at
`docs/schemas/<name>-v{N}-to-v{N+1}.md`. Format:

```markdown
# uc.schema migration: v1 → v2

## Removed
- `legacyOwner` → use `owner` (string, identical semantics)

## Added
- `lifecycleStatus` (replaces `status`; values are draft|review|published|archived)

## Renamed
- (none)

## Type-narrowed
- `tier`: was `int | string`, is now `int`

## Code samples
- Python: …
- Go: …
- TypeScript: …
```

The guide is linked from the deprecated schema's `x-replacedBy` chain and from
`/api/v1/manifest.json`'s `deprecations` array, so a consumer running an automated
audit can find the migration with two HTTP requests.

## Lifecycle of a schema major

| Stage | `x-stability` | Support |
|---|---|---|
| **Active** | `stable` | New minor/patch versions. New consumers should adopt. |
| **Deprecated** | `deprecated` | Frozen. Bug fixes only via patch. `x-replacedBy` set. |
| **Sunset** | `deprecated` | Frozen. URL still resolves; no further changes. |

A `stable` schema major stays **Active** for at least 12 months after its
successor ships, then **Deprecated** for a minimum of 12 more months before sunset
(matching the API's 24-month total window in [`api-versioning.md`](api-versioning.md)).

## Tooling-friendly outputs

The build copies `schemas/` into `dist/schemas/` verbatim, so every schema is
served at its repository path for any JSON Schema validator. No type bindings
(TypeScript, Python, Go) are generated; consumers can run their own generator
against the published schemas.

## Versioning this document

When this policy changes, note the diff in `CHANGELOG.md` under "Policy" and link
the ADR that records it. The current policy
is effective from **catalogue 7.0.0**.
