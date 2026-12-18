# scripts/

Utility scripts for the Splunk monitoring use cases catalog.
The audits and most generators live in the `splunk_uc` package
(`src/splunk_uc/`) and run as `python -m splunk_uc <verb>`; this folder
keeps the remaining standalone scripts. Everything reads from
`content/cat-*/UC-*.json` (the v7 canonical source) unless noted otherwise.

## Quick reference

```
make audit            # Lint and content gates (what CI runs)
PYTHONPATH=src python3 -m splunk_uc audit-uc-structure --full   # UC JSON structure
PYTHONPATH=src python3 -m splunk_uc audit-cim-spl-alignment     # CIM ↔ SPL alignment
PYTHONPATH=src python3 -m splunk_uc audit-links                 # HTTP link checks (network)
PYTHONPATH=src python3 -m splunk_uc inventory-ucs --stats   # Regenerate data/inventory/
python3 scripts/parse_uc_catalog.py --output eventgen_data/manifest-all.json   # Regenerate eventgen manifest
```

## Audits (`python -m splunk_uc <verb>`)

| Verb | Reads from | Purpose |
|--------|-----------|---------|
| `audit-uc-structure` | `content/**/*.json` | Audit per-UC sidecar shape (required fields, enums, SPL presence). Canonical JSON validation also runs in the build pipeline via [`tools/build/parse_content.py`](../tools/build/parse_content.py). |
| `audit-cim-spl-alignment` | `content/**/*.json` | CIM Models vs CIM SPL datamodel alignment |
| `audit-links` | `content/**/*.json` | HTTP check all URLs in `references` arrays (network; runs weekly in `weekly.yml`) |
| `audit-non-technical-sync` | `content/**/*.json` | non-technical-view.js vs UC/category coverage |
| `audit-perf-a11y` | committed assets | Performance budgets + axe-core accessibility |
| `audit-catalog-schema` | `catalog.json` | Validate catalog JSON shape |
| `audit-prerequisites` | `catalog.json` | Prerequisite graph integrity |
| `audit-quality-metadata` | `catalog.json` | Quality metadata coverage |
| `audit-splunk-cloud-compat` | `catalog.json` | SPL cloud compatibility |
| `audit-gold-profile-v2` | `content/**/*.json` | Gold standard field completeness |
| `audit-spl-grammar` | `catalog.json` | SPL syntax validation |
| `audit-spl-duplicates` | `catalog.json` | Detect duplicate SPL across UCs |
| `audit-spl-hallucinations` | `catalog.json` | Detect fabricated SPL patterns |
| `audit-placeholders` | `catalog.json` | Find placeholder/stub content |
| `audit-splunkbase-ids` | `catalog.json` | Validate Splunkbase app IDs |
| `audit-compliance-mappings` | sidecars | Regulation mapping completeness |
| `audit-compliance-gaps` | sidecars | Regulation clause coverage gaps |
| `audit-monitoring-type` | `catalog.json` | Monitoring type enum consistency |

`python -m splunk_uc run-gates --list` shows which of these run as CI gates.

## Generators

| Command | Output | Purpose |
|--------|--------|---------|
| `python -m splunk_uc inventory-ucs` | `data/inventory/` | UC inventory (JSON + CSV) |
| `scripts/parse_uc_catalog.py` | `eventgen_data/manifest-all.json` | UC manifest for eventgen |
| ~~`generate_md_from_json.py`~~ | ~~`.md` files~~ | **Retired 2026-05-18 (F21 close)** — per-UC `.md` companions deleted from `content/`; the LLM markdown twin now lives only in `dist/uc/UC-X.Y.Z/uc.md`, emitted by `tools/build/templates/uc.py::render_markdown_twin`. |
| `python -m splunk_uc generate-api-surface` | API payloads | Full API surface generation |
| `python -m splunk_uc generate-scorecard` | scorecard report | Quality scorecard markdown |
| `python -m splunk_uc generate-equipment-tags` | equipment tags | Equipment tag generation |
| `scripts/build_provenance.py` | provenance ledger | Per-UC source provenance |

## Other scripts in this folder

| Script | Purpose |
|--------|---------|
| `audit_doc_regulations.py`, `audit_doc_urls.py`, `audit_doc_vendor_products.py` | Regulation-name, URL and vendor/product-name sweeps over the prose docs |
| `augment_regulation_api.py` | Add story-layer fields to `api/v1/compliance/regulations/*.json` |
| `check_source_links.py` | Record reachability of every URL in `data/source-references.json` |
| `generate_backlinks.py`, `generate_doc_references.py` | Doc footers: "What links here" index and APA references |
| `review_splunkbase_mappings.py` | SME review helper for the `splunkbaseApps[]` migration |
| `run_uc_tests.py`, `samples_index.py` | Run UC SPL against sample events; validate and index `samples/` |
| `simulate_controltest.py` | ATT&CK simulation gate (`reports/attack-simulation.json`) |
| `snapshot_metrics.py` | Release-time metrics snapshots (`data/metrics-history/`) |
| `stamp_ledger_release.py` | Release-time mapping-ledger stamping (`release.yml`) |
| `sync_splunkbase_catalog.py` | Sync `data/splunkbase-catalog.json` from the Splunkbase API |
| `uc_review_runner.py` | UC text-quality review runner (`make uc-review-*`) |

## Shared libraries

| Module | Used by | Purpose |
|--------|---------|---------|
| `equipment_lib.py` | generators, audits | Equipment table accessor (reads from `tools/build/enrichment.py`) |

## Removed

The legacy `use-cases/` markdown corpus was retired in v8.2.0 and the
following scripts went with it:

| Script | Reason |
|--------|--------|
| `normalize_cim_fields.py` | Operated on `use-cases/*.md` (no longer source of truth) |
| `sync_json_to_markdown.py` | Synced JSON sidecars into the now-deleted legacy markdown |
| `author_phase_c_ucs.py` | One-time phase C authoring script (markdown emitter) |
| `generate_phase2_mini_categories.py` / `generate_phase2_3_per_regulation.py` | One-time phase 2 generation scripts (markdown writers) |
| `generate_phase_e_signoffs.py` and other `scripts/archive/*` | One-time migration tooling for the markdown→JSON lift; kept under `scripts/archive/` until v8.2 then deleted with the corpus they consumed. |

The `scripts/archive/` directory has been removed entirely; see git
history (`git log --all --diff-filter=D -- scripts/archive`) if you need
to replay one of the archived migrations.
