# URL Scheme

Every URL the site serves, relative to
`https://fenre.github.io/splunk-monitoring-use-cases/` (or your fork's GitHub
Pages URL). Removals and renames are listed under "Breaking changes" in
[`CHANGELOG.md`](../CHANGELOG.md).

## Rules

1. Slugs are lowercase, hyphenated, ASCII-only.
2. Directory URLs end with `/`; the build writes `index.html` (and, where defined,
   `index.json`) inside each directory.
3. Content URLs (`/uc/`, `/category/`, `/regulation/`) carry no version. Versioned
   machine endpoints live under `/api/v{N}/`.
4. Query strings never change the resource. The catalog page keeps its view in the
   URL hash.

## Pages

| URL | Description |
|---|---|
| `/` | Catalog page (single-page app). Loads `/api/catalog-index.json`. |
| `/browse/` | Forwards to `/`, keeping the hash. |
| `/uc/UC-X.Y.Z/` | One use case: `index.html`, `index.json` (JSON twin, with the full sidecar under `useCase`), `uc.md` (markdown twin). |
| `/category/<slug>/` | One category: `index.html`, `index.json`. |
| `/regulation/` and `/regulation/<slug>/` | Regulation index and one page per regulation, with `index.json`. |
| `/scorecard.html`, `/clause-navigator.html`, `/compliance-story.html`, `/regulatory-primer.html`, `/regulations.html` | Compliance tools. |
| `/docs.html`, `/guide-reader.html`, `/api-docs.html` | Documentation hub, guide reader, API explorer. |

`X.Y.Z` is the `category.subcategory.usecase` ID (e.g. `UC-22.1.1`). From catalog
version 8.26.0 a UC ID is permanent: it always means the same use case and is
never reused; gaps in numbering are expected. See
[ADR-0016](adr/0016-permanent-uc-identifiers.md) and `data/id-ledger.json`.

A category `<slug>` comes from the category name in
`content/cat-NN-slug/_category.json` (e.g. `/category/security-infrastructure/`);
the numeric prefix is not in the URL. `/api/manifest.json` maps `cat-NN` to slugs.
A regulation `<slug>` matches its ID in `data/regulations.json`
(e.g. `/regulation/nis2/`).

## Catalog page hash

| Hash | Example | Opens |
|---|---|---|
| (empty) or `#overview` | `/#overview` | The overview |
| `#search=<text>` | `/#search=okta` | Search results |
| `#cat-<n>[/<sub>]` | `/#cat-10/10.1` | A category, or one of its subcategories |
| `#uc-<id>` | `/#uc-22.35.1` | One use case |
| `#reg=<name>[&clause=<clause>]` | `/#reg=GDPR` | The catalog filtered to a regulation, or one of its clauses |
| `#start` | `/#start` | The "Start here" wizard |
| `#packs[/<goal>]` | `/#packs/security` | The starter packs |
| `#help[=<tab>]` | `/#help=api` | The help dialog |

## Machine endpoints

```
/catalog.json                    Whole catalog, abbreviated keys (docs/catalog-schema.md)
/api/index.json                  Category list with counts
/api/catalog-index.json          Category metadata, filter facets, one stub per UC
/api/cat-N.json                  One category with every UC
/api/manifest.json               Path index for tooling
/api/v1/                         Versioned API (see api-versioning.md)
/exports/catalog.csv             All UCs, one row each
/openapi.yaml                    OpenAPI description of the root endpoints
```

## Discovery

| URL | Description |
|---|---|
| `/sitemap.xml` | Sitemap index for `sitemap-pages.xml`, `sitemap-categories.xml`, `sitemap-regulations.xml` and `sitemap-ucs-NN.xml`. |
| `/robots.txt` | Allows everything; points to the sitemap. |
| `/feed.xml` | Atom feed of the 50 most recently added use cases. |
| `/llms.txt`, `/llms-full.txt` | Indexes for LLM agents. |
| `/.well-known/ai.txt` | AI usage policy. |
| `/.well-known/security.txt` | Security contact. |
| `/manifest.webmanifest` | Web app manifest. |

## Build proof

```
/integrity.json                  SHA-256 of every published file, plus a Merkle root
/BUILD-INFO.json                 git SHA, schema versions, UC count, asset hashes
```

Compare a fetched body against its hash in `integrity.json`.
