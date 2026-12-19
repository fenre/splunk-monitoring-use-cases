# Architecture

How the catalog is built, what the site serves, and what CI checks. For the
build stages in more detail see [`DESIGN.md`](DESIGN.md) §6; for the URL list see
[`url-scheme.md`](url-scheme.md).

## Overview

```mermaid
flowchart LR
  subgraph src["Source (tracked in git)"]
    content["content/cat-NN-slug/UC-X.Y.Z.json<br/>+ _category.json"]
    data["data/ (regulations, crosswalks, registries)"]
    assets["src/styles, src/scripts"]
    schemas["schemas/"]
  end
  subgraph make["make build"]
    meta["build.py --only parse meta → catalog.json"]
    rollups["published rollups (reports, scorecard, evidence packs, …)"]
    apiv1["api/v1 (surface, starter packs, OSCAL round trip)"]
    full["build.py → dist/"]
  end
  subgraph dist["dist/ (gitignored, deployed)"]
    spa["/ catalog page (SPA)"]
    pages["/uc/, /category/, /regulation/ static pages + JSON twins"]
    api["/api/ and /api/v1/"]
    disc["catalog.json, llms*.txt, sitemaps, feed.xml, openapi.yaml"]
    proof["integrity.json, BUILD-INFO.json"]
  end
  src --> meta --> rollups --> apiv1 --> full --> dist
  dist --> ghp["GitHub Pages"]
```

## Source

* `content/cat-NN-slug/UC-X.Y.Z.json` is the source of truth: one file per use
  case, validated against `schemas/uc.schema.json`. Each category directory has a
  `_category.json`.
* `data/` holds cross-cutting data: regulations, crosswalks (ATT&CK, D3FEND, OSCAL,
  OLIR), the Splunk product and Splunkbase registries, the identifier ledger.
* `src/styles/` and `src/scripts/` are the catalog page's CSS and JavaScript; the
  build bundles and fingerprints them.
* `samples/` holds raw-event SPL fixtures; `sample-data/` holds
  compliance-evidence fixtures.

## Build

`make build` runs the same four steps locally and in CI:

1. `tools/build/build.py --out dist --only parse meta` writes `dist/catalog.json`.
2. `make generate-published-rollups` writes the reports, scorecard, provenance,
   evidence packs and the other gitignored files the site serves.
3. `make generate-api-v1` writes `api/v1/`.
4. `tools/build/build.py --out dist` builds the whole site.

`build.py` uses the Python standard library only. Its stages are parse, assets,
pages, api, search, exports, meta, public, html_rewrite, integrity and build_info;
pages, api, search, exports and meta run in parallel processes. `--reproducible`
(always on in `make build`) pins timestamps to the HEAD commit, sorts keys and
iteration, and sets `LC_ALL=C`, so the same commit gives the same bytes.

## What the site serves

* `/` — the catalog page, a single-page app. `/browse/` forwards to it.
* `/uc/UC-X.Y.Z/` — `index.html`, `index.json` (JSON twin, with the full sidecar
  under `useCase`) and `uc.md` (markdown twin) for every use case.
* `/category/<slug>/` and `/regulation/<slug>/` — static HTML and a JSON twin.
* `/api/catalog-index.json`, `/api/cat-N.json`, `/api/manifest.json` and the
  versioned `/api/v1/` tree (compliance, OSCAL, ATT&CK, equipment, recommender
  indexes, starter packs, evidence packs).
* `/catalog.json`, `/exports/catalog.csv`, `/llms.txt`, `/llms-full.txt`,
  sitemaps, `/feed.xml`, `/openapi.yaml`, `/.well-known/ai.txt`.
* HTML tools: scorecard, clause navigator, compliance story, regulatory primer,
  regulations hub, docs and guide reader.
* `/integrity.json` (SHA-256 of every published file) and `/BUILD-INFO.json`.

GitHub Pages is the only host: on every push to `main`, the `build` job uploads
`dist/` and the `deploy` job publishes it. jsDelivr mirrors tracked repository
files automatically; `dist/` and `api/v1/` are not tracked, so it does not serve
them. The repository publishes no packages and no Splunk app.

## Loading model

* UC, category and regulation pages render fully without JavaScript.
* The catalog page loads `/api/catalog-index.json` (category metadata, filter
  facets and one stub per use case), then `/api/cat-N.json` when a category opens.
* Full-text search loads `/assets/search-shard-<n>.json` (32 shards) on the first
  keystroke.
* Files in `/assets/` are content-hashed, so they can be cached indefinitely.

## Checks

`.github/workflows/ci.yml` runs on every push and pull request: one `build` job,
then `lint`, `unit-tests`, `audits-content`, `audits-build` and `frontend`. The gate
jobs run the gates listed in `src/splunk_uc/gates.py`; see
[`ci-architecture.md`](ci-architecture.md). Other workflows:

* `build-reproducibility.yml` — two builds must produce the same
  `integrity.json` (nightly, and on pull requests that touch the build).
* `weekly.yml` — link check, regulatory change-watch, Lighthouse (warn-only) and
  the Splunkbase sync.
* `security.yml` — secret scanning, dependency review, CodeQL and SARIF.

## Non-goals

* No front-end framework and no Node step in the page pipeline. npm is used only
  for CI tooling (ajv, axe-core, jsdom).
* No paid hosting, no login, no server-side state: a read-only static site.
