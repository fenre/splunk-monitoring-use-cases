# Architecture Decision Records

Decisions that still bind the catalog. Each record gives the context, the
decision and its consequences.

| ID | Title | Status |
|---|---|---|
| [ADR-0016](0016-permanent-uc-identifiers.md) | Permanent UC identifiers with append-only ledger | Accepted |
| [ADR-0017](0017-splunk-product-per-use-case.md) | Record the Splunk product each use case is implemented in, through a product registry | Accepted |
| [ADR-0018](0018-troubleshooting-message-layer.md) | Troubleshooting messages and paths alongside use cases (verification ladder, layouts, schemas) | Proposed |

Earlier records were removed once their decisions were either superseded or
written into [`AGENTS.md`](../../AGENTS.md) and [`docs/DESIGN.md`](../DESIGN.md).

Write a new record when a change alters the shape of a public artefact, adds an
invariant every use case must meet, or reverses one of the decisions above.
Number it after the last one (`0019-short-slug.md`) and add it to this table.
