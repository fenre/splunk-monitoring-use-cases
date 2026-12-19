# Contributing

> Solo-maintainer project. PRs are welcome but reviewed on a best-effort
> basis. The notes below are the minimum you need to land a content or
> tooling change without bouncing on CI.

## Quick start

```bash
git clone https://github.com/fenre/splunk-monitoring-use-cases.git
cd splunk-monitoring-use-cases
make build           # build the site into dist/
make serve           # preview dist/ at http://localhost:8080
```

The catalogue is single-source: `content/cat-*/UC-*.json` → `tools/build/build.py` → `dist/`.

## Adding a use case

### File and ID conventions

- **Category folder:** `content/cat-XX-descriptive-name/` (zero-padded `XX`).
- **UC file:** `UC-X.Y.Z.json` with `id` `"X.Y.Z"` matching the directory's `cat-XX`.
- Within a subcategory `(X.Y)`, `Z` values must be strictly increasing, no gaps. UC IDs are globally unique.

`make audit` enforces these.

### Required fields

Every UC validates against [`schemas/uc.schema.json`](schemas/uc.schema.json). The schema is authoritative; the most common required properties are:

| Property | Notes |
| --- | --- |
| `criticality` | `critical` \| `high` \| `medium` \| `low` |
| `difficulty` | `beginner` \| `intermediate` \| `advanced` \| `expert` |
| `monitoringType` | Non-empty array, values from schema enum |
| `app` | Primary Splunk app or TA |
| `dataSources` | What feeds the detection |
| `spl` | Plain-text SPL (no markdown fencing) |
| `implementation` | Deployment / tuning guidance |
| `visualization` | Suggested views |
| `cimModels` | Model name(s), `[]` if none |
| `grandmaExplanation` | 20–400 char plain-language one-liner (run `make sync-generated` if missing) |

`spl` and `cimModels` are required because the default product, the Splunk platform, requires them. A UC implemented in another Splunk product lists it in `products` (primary first) and carries that product's configuration in `productArtifacts`; the fields each product requires come from its `requires` list in [`data/splunk-products.json`](data/splunk-products.json). See [ADR-0017](docs/adr/0017-splunk-product-per-use-case.md).

Optional: `mitreAttack`, `cimSpl`, `references`, `wave`, `prerequisiteUseCases`, equipment tags, compliance entries. See [`docs/use-case-fields.md`](docs/use-case-fields.md) for the full authoring contract.

### Template

```json
{
  "id": "X.Y.Z",
  "title": "Short descriptive title",
  "criticality": "high",
  "difficulty": "intermediate",
  "wave": "walk",
  "prerequisiteUseCases": ["UC-1.1.1"],
  "monitoringType": ["Security"],
  "value": "One or two sentences on operational impact.",
  "app": "Your_TA_id",
  "dataSources": "Sourcetypes / APIs / logs.",
  "spl": "index=... | ...",
  "implementation": "How to roll it out and tune it.",
  "visualization": "Table, single value, etc.",
  "cimModels": ["Authentication"],
  "references": [{"url": "https://...", "title": "Vendor docs"}]
}
```

## Local validation before opening a PR

```bash
make build                      # full site build, the same one CI runs
make audit                      # the lint and content gates CI runs
make test                       # the unit tests
make ci                         # all of the above plus the build and frontend gates
```

If the "Generated sidecar fields are current" gate fails, run `make sync-generated` and commit the rewritten sidecars.

## CI overview

Every push and PR runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml): one `build` job, then `lint`, `unit-tests`, `audits-content`, `audits-build` and `frontend`. The detailed map is in [`docs/ci-architecture.md`](docs/ci-architecture.md).

A separate UC end-to-end job (`splunk-e2e` in [`ci.yml`](.github/workflows/ci.yml)) spins up Splunk Enterprise and replays every UC fixture; it requires two repo secrets (`UC_TEST_SPLUNK_PASSWORD`, `UC_TEST_HEC_TOKEN`). When either is missing, the `Precheck secrets` job names it in a warning and the run summary and the Splunk job is skipped. How to set them and read a run: [`docs/splunk-e2e-tests.md`](docs/splunk-e2e-tests.md).

## JSON is the source of truth

The canonical authoring surface for every use case is the JSON sidecar at
`content/cat-NN-slug/UC-X.Y.Z.json` (validated against
`schemas/uc.schema.json`). Per-UC `.md` companions under `content/` were
deleted in 2026-05-18 (F21 close); the LLM-friendly markdown twin is now
emitted at build time only by `tools/build/templates/uc.py::render_markdown_twin`
into `dist/uc/UC-X.Y.Z/uc.md`.

## Version bumps

`VERSION` is the single source of truth. The top entry of `CHANGELOG.md` must match it (CI enforces); the build turns `CHANGELOG.md` into the site's release notes. See [`.cursor/rules/versioning.mdc`](.cursor/rules/versioning.mdc) for the bump procedure.

## Quality tiers

The catalogue follows a quality-over-quantity philosophy.

| Tier | Target |
| --- | --- |
| Gold | API-polled products with complex TAs — full 5-step implementation depth |
| Silver | Syslog or simpler integrations — three substantive sections, ≥1 reference |
| Bronze | Minimum viable — enough metadata + SPL to be useful |

See [`docs/gold-standard-template.md`](docs/gold-standard-template.md) for the contract and the exemplar (UC-5.13.1).
