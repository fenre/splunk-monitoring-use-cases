# Architecture Decision Records

This directory contains the Architecture Decision Records (ADRs) for this project. ADRs are short documents that capture a significant architectural decision along with its context and consequences.

## What is an ADR?

An Architecture Decision Record is a lightweight way to record the decisions made on a project. It captures:

- The context that forced the decision.
- The decision itself.
- The consequences (positive and negative).
- Alternatives considered.

We use the [MADR 3.0](https://adr.github.io/madr/) template (simplified).

## Index

| ID | Title | Status |
|---|---|---|
| [ADR-0001](0001-markdown-as-source-of-truth.md) | Markdown as source of truth for UC content | Superseded by [ADR-0007](0007-json-as-source-of-truth.md) |
| [ADR-0002](0002-static-single-page-app.md) | Static single-page app with no back-end | Accepted |
| [ADR-0003](0003-single-catalog-json-plus-per-category-api.md) | Emit both a single `catalog.json` and per-category `api/cat-N.json` | Accepted |
| [ADR-0004](0004-python-stdlib-only.md) | Python stdlib only for build and audits | Accepted |
| [ADR-0005](0005-uc-id-x-y-z-scheme.md) | Three-part numeric UC ID with gap-free ordering | Superseded by [ADR-0016](0016-permanent-uc-identifiers.md) |
| [ADR-0006](0006-single-file-design-doc.md) | Single-file DESIGN.md, split by section only if a section exceeds ~1,500 words | Accepted |
| [ADR-0007](0007-json-as-source-of-truth.md) | JSON sidecars as source of truth for UC content | Accepted (supersedes ADR-0001) |
| [ADR-0008](0008-canonical-constants.md) | Every constant has exactly one home (Python or JSON), JS twins are generated | Accepted |
| [ADR-0009](0009-generated-artefact-policy.md) | Generated artefacts are uncommitted by default; published via Pages or Releases with provenance | Accepted |
| [ADR-0010](0010-sample-and-sample-data-co-exist.md) | `samples/` and `sample-data/` are separate, complementary regimes (closes F22) | Accepted |
| [ADR-0011](0011-schema-lineage-governance.md) | Schema lineage governance — ratify the lifecycle contract (closes F23) | Accepted |
| [ADR-0012](0012-sample-data-canonical-shape.md) | `sample-data/` canonical shape is the top-level `positive` / `negative` array (closes F22 follow-on) | Accepted |
| [ADR-0013](0013-frontend-rebuild-scaffold.md) | Use Vite + TypeScript + Vitest for the `apps/web/` frontend rebuild scaffold (closes P5; unblocks F16, F17) | Deprecated |
| [ADR-0014](0014-per-uc-thresholds-field.md) | Add a structured per-UC `thresholds` field (P12 first cut; unblocks the content-quality lift-loop rubric) | Proposed |
| [ADR-0015](0015-cost-field-group.md) | Add optional per-UC `cost` field group for Splunk licensing-impact ranking (Lane F schema head) | Accepted |
| [ADR-0016](0016-permanent-uc-identifiers.md) | Permanent UC identifiers with append-only ledger (supersedes ADR-0005 gap-free rule) | Accepted |
| [ADR-0017](0017-splunk-product-per-use-case.md) | Record the Splunk product each use case is implemented in, through a product registry | Accepted |

## When to write an ADR

Write an ADR when you are about to make a decision that:

- Changes the shape of a public artefact (catalog, API, file layout).
- Adds a new cross-cutting invariant (e.g. a new required field on every UC).
- Reverses a previous decision.
- Introduces a new runtime or build dependency.

Do **not** write an ADR for implementation details that are trivially reversible (a function signature, a variable name, a CI step name).

## How to write an ADR

1. Copy the file `0000-template.md` (create if missing).
2. Number it sequentially: `NNNN-short-slug.md`.
3. Fill in **Context**, **Decision**, **Consequences**, **Alternatives considered**, and **Links**.
4. Link back to the ADR from [docs/DESIGN.md §15](../DESIGN.md#15-decision-log).
5. Open a pull request. Mark the ADR `Proposed` until a maintainer accepts it; on merge, update the status to `Accepted`.

## Lifecycle

An ADR status follows this graph:

```
Proposed → Accepted → (optional) Deprecated → (optional) Superseded by ADR-NNNN
```

Do not delete ADRs, even when superseded. History is the point.
