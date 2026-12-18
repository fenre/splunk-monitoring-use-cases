# API Versioning

The read-only JSON API under `/api/v1/`, the helper endpoints under `/api/`, and
how they change. URLs outside `/api/` are listed in [`url-scheme.md`](url-scheme.md).

## Endpoints

```
/api/v1/manifest.json                     Counts, versions and the endpoint list
/api/v1/openapi.yaml                      OpenAPI description of /api/v1/
/api/v1/context.jsonld                    JSON-LD @context

/api/v1/compliance/index.json             Regulations, coverage and gaps
/api/v1/compliance/coverage.json
/api/v1/compliance/gaps.json
/api/v1/compliance/regulations/<id>.json  One regulation (and <id>@<version>.json)
/api/v1/compliance/clauses/…              One file per clause
/api/v1/compliance/story/<id>.json        Data for compliance-story.html
/api/v1/compliance/ucs/index.json         Compliance-tagged UCs, compact
/api/v1/compliance/ucs/<id>.json          One UC sidecar in full

/api/v1/equipment/index.json              Equipment slugs
/api/v1/equipment/<slug>.json             UCs for one equipment slug
/api/v1/equipment/app-index.json          Splunkbase add-ons per equipment slug

/api/v1/mitre/index.json, coverage.json, techniques.json, d3fend.json
/api/v1/oscal/index.json, catalogs/<id>.json, component-definitions/<id>.json
/api/v1/recommender/app-index.json, cim-index.json, sourcetype-index.json,
                    splunkbase-index.json, uc-thin.json
/api/v1/evidence-packs/index.json, <regulation>.json
/api/v1/starter-packs/index.json, <id>.json
```

Helper endpoints for the catalog page, outside the version prefix:

```
/api/index.json                           Category list with counts
/api/catalog-index.json                   Category metadata, filter facets, one stub per UC
/api/cat-N.json                           One category with every UC
/api/manifest.json                        Path index for tooling
```

Build products on `/api/v1/`; the helper endpoints follow the catalog page's needs.

## How it changes

* Fields, endpoints and enum values are added whenever needed. Parse enums with a
  default branch.
* A removal or rename is a breaking change. It is listed under "Breaking changes"
  in [`CHANGELOG.md`](../CHANGELOG.md) and ships in a new major catalog version
  (`VERSION`). There is no deprecation window and no parallel old version.
* `apiVersion` (`v1`) is in every response envelope and in `manifest.json`;
  `catalogueVersion` there mirrors `VERSION`, so consumers can see when content
  changed. A new URL prefix (`/api/v2/`) is used only if the whole surface changes
  shape.

## How it is generated

`python -m splunk_uc generate-api-surface` writes `api/v1/` (`evidence-packs/` and
`starter-packs/` come from their own generators) and the build copies it into
`dist/api/v1/`; `tools/build/render_api.py` writes the helper endpoints. `make
build` runs all of it. The inputs are the UC sidecars under `content/`,
`schemas/`, `data/regulations.json`, `data/per-regulation/`, the crosswalks under
`data/crosswalks/` and `reports/compliance-coverage.json`. Generation makes no
network calls, and the nightly `build-reproducibility.yml` run checks that two
builds of the same commit are byte-identical.

## Using a specific release

GitHub Pages serves only the latest build, and `api/v1/` is not tracked in git.
To work against an older release, check out its tag and build it:

```bash
git checkout v<version>
make build
```

This repository publishes no client package; generate one from
`/api/v1/openapi.yaml` if you need it.

## Verifying downloads

`/integrity.json` lists the SHA-256 of every published file, including every
`/api/v1/` endpoint. A body whose hash does not match is not what this build
published.
