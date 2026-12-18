# Equipment App Map — Authoring Guide

Curated mapping from **equipment registry slugs** (`kind=equipment`) to
Splunkbase technical add-ons. The map
powers the equipment picker's **Required Splunkbase apps** panel and the
`/api/v1/equipment/app-index.json` summary.

## Files

| File | Role |
| --- | --- |
| `data/equipment-app-map.json` | Curated slug → `{apps[]}` entries |
| `schemas/equipment-app-map.schema.json` | JSON Schema 2020-12 contract |
| `src/splunk_uc/generators/equipment_app_map.py` | Deterministic generator (sole writer) |
| `src/splunk_uc/audits/equipment_app_map.py` | CI audit (schema + referential integrity + corroboration) |
| `data/splunkbase-catalog.json` | Splunkbase metadata cache (display names, URLs) |
| `data/splunkbase-catalog-overrides.json` | Hand-curated vendor/category corrections |

## Generator contract

Run the generator after changing the equipment registry, the
Splunkbase catalog, or UC sidecars that cite Splunkbase app ids:

```bash
PYTHONPATH=src python3 -m splunk_uc generate-equipment-app-map
PYTHONPATH=src python3 -m splunk_uc audit-equipment-app-map --check
```

CI runs both in the "Equipment app map" content gate; the file is not committed.

The generator looks at every registry entry with `kind=equipment` and
writes an entry for each slug with at least one corroborated app. Do not
hand-edit `data/equipment-app-map.json`.

### How each entry is built

For each equipment slug the generator:

1. **Collects candidate Splunkbase app ids** by substring-matching the
   equipment's `tas` patterns (including model `tas`) against
   `SPLUNK_TAS` and `SPLUNK_APPS` in `tools/build/enrichment.py`.
2. **Filters to corroborated apps only** — a `(equipment slug, app id)`
   pair is kept only when at least one UC sidecar tags that equipment
   *and* references the Splunkbase id in `app`, `dataSources`,
   `implementation`, `detailedImplementation`, or `splunkbaseApps[]`.
3. **Skips the slug** when no app id passes corroboration. The picker
   then shows ingest guidance for that equipment.

Every entry has at least one app.

### App ref fields

Each object in `apps[]`:

| Field | Values | Notes |
| --- | --- | --- |
| `id` | Splunkbase numeric id (string) | Must exist in merged catalog |
| `displayName` | Exact catalog `displayName` | Byte match enforced by audit |
| `role` | `primary`, `data-source`, `optional`, `premium` | First matching TA → `primary`; companion/dashboard apps → `data-source`; DB Connect / Sysmon → `optional` |
| `premium` | boolean | `true` for paid listings (e.g. DB Connect) |

## Corroboration rule (audit)

The audit rejects any `(slug, app id)` pair with **zero UC support**.
To add a new app to a slug:

1. Ensure a UC sidecar tags the equipment slug in `equipment[]`.
2. Reference the Splunkbase id in narrative fields (or `splunkbaseApps[]`).
3. Re-run `generate-equipment-tags` if needed, then regenerate the map.

If no UC cites a Splunkbase app for a slug, the slug has no entry.

## Splunkbase catalog freshness

The map depends on `data/splunkbase-catalog.json`. CI validates catalog
shape via:

```bash
python3 scripts/sync_splunkbase_catalog.py --check
```

The weekly sync (the `splunkbase-sync` job in `.github/workflows/weekly.yml`) refreshes the
cache from Splunkbase; overrides in `data/splunkbase-catalog-overrides.json`
preserve vendor names the REST API omits.

## Related docs

- [Equipment Table](equipment-table.md) — registry and UC tagging
- [My Inventory](inventory-and-sizing.md) — the equipment picker and filter
- [API Docs Guide](api-docs-guide.md) — `/api/v1/equipment/*` endpoints
