# Use Case Fields (including SSE-aligned fields)

Use cases in this repo support the following optional fields. All are optional unless noted.

> **Source of truth:** Per-use-case **JSON** under `content/cat-*/UC-*.json` is authoritative for structured fields. This page is a human-readable authoring contract (including markdown-oriented labels where they still apply). The canonical machine definition is [`schemas/uc.schema.json`](../schemas/uc.schema.json).

## Core fields (existing)

| Field | Markdown key | Description |
|-------|----------------|-------------|
| Criticality | **Criticality:** | 🔴 Critical, 🟠 High, 🟡 Medium, 🟢 Low |
| Difficulty | **Difficulty:** | 🟢 Beginner, 🔵 Intermediate, 🟠 Advanced, 🔴 Expert |
| Value | **Value:** | Why the use case matters. Optional: a use case with no authored value omits the key rather than carrying generated filler. The value must be at least 20 characters when present. |
| Grandma explanation | **Grandma explanation:** | Optional, v7.1+. Per-UC plain-language "explain it to my grandma" summary in `we` voice: 20–400 chars, no Splunk / SPL / CIM / MITRE / TA / add-on acronyms, no index / sourcetype / tstats, no regulation clause numbers. Authored in the JSON sidecar as `grandmaExplanation` (the markdown-line form is optional). Rendered as the primary UC text across the non-technical view (UC cards, search results, subcategory lists, recently-added, and the top of the UC detail panel). Populated by `python -m splunk_uc generate-grandma-explanations` (legacy `python3 -m splunk_uc generate-grandma-explanations` shim still works during soak) from the existing title/description/value copy; CI enforces that every UC has it via `python -m splunk_uc generate-grandma-explanations --check`. See [docs/grandma-explanations.md](grandma-explanations.md) for authoring and tone rules. |
| App/TA | **App/TA:** | Splunk Add-ons or apps. |
| Data Sources | **Data Sources:** | Log/metric sources. |
| SPL | **SPL:** | Splunk search (in a ```spl block). |
| Implementation | **Implementation:** | How to deploy and operate (short summary). |
| Detailed implementation | **Detailed implementation:** | Optional. Multi-line step-by-step instructions; shown in the dashboard as “View more detailed instructions”. If omitted, `tools/build/build.py` generates a standard set from the other fields. |
| Script example | **Script example:** | Optional. For scripted-input use cases: add a code block after this line with the script. Shown in the modal and in detailed instructions. See [Implementation guide](implementation-guide.md). |
| Visualization | **Visualization:** | Suggested dashboards/charts. |
| CIM Models | **CIM Models:** | Splunk CIM<sup class="ref">[<a href="#ref-4">4</a>]</sup> data model names the use case relies on (comma-separated, e.g. `Performance`, `Network_Traffic`, `Change`). See [CIM and data models](cim-and-data-models.md). |
| Premium Apps | **Premium Apps:** | Optional. Splunk premium products required for this use case when applicable (e.g. `Splunk Enterprise Security`, `Splunk ITSI`, `Splunk SOAR`). Omit when the use case works with Splunk Enterprise or Cloud alone. |
| Equipment Models | **Equipment Models:** | Optional. Specific hardware models the use case applies to (e.g. `Cisco Catalyst 9300, Catalyst 9500, ISR 4321, Meraki MX68`). Searchable in the UI — users can type a model number to find relevant use cases. Place after `App/TA`. |
| Data model acceleration | **Data model acceleration:** | Optional. Short note for implementers (e.g. "Enable for Performance, Network_Traffic" or "Required for tstats; summary range ≥30d"). Shown with CIM in the dashboard; [DMA docs](https://docs.splunk.com/Documentation/Splunk/latest/Knowledge/Acceleratedatamodels). |
| Schema | **Schema:** or **OCSF:** | Optional. Schema context: `CIM`, `OCSF`, or e.g. `OCSF: authentication` when the use case aligns with [OCSF](https://schema.ocsf.io/). |
| CIM SPL | **CIM SPL:** | tstats/accelerated query (optional). Requires the listed CIM models to be populated and accelerated. |
| Monitoring type | **Monitoring type:** | Availability, Performance, Security, etc. (comma-separated). |

## Splunk product (optional, uc.schema 1.9.0+)

Every UC is implemented in one or more Splunk products. Products are defined once in [`data/splunk-products.json`](../data/splunk-products.json) (schema [`schemas/splunk-products.schema.json`](../schemas/splunk-products.schema.json)); see [ADR-0017](adr/0017-splunk-product-per-use-case.md).

| Field | JSON key | Description |
|-------|----------|-------------|
| Products | `products` | Product ids, primary first. Omit for the registry's `defaultProduct` (the Splunk platform: SPL on Splunk Enterprise / Splunk Cloud Platform). The primary product decides which fields are required (`requires`), which field changes count as a new detection in the identifier ledger (`fingerprintFields`), and which section heading the gold profile expects in `detailedImplementation` (`qualityProfile.implementSection`). |
| Product artifacts | `productArtifacts` | Configuration that implements the UC in a non-SPL product. Each item: `product` (one of `products`), `type` (one of that product's `artifactTypes`), `language` (`signalflow`, `spl`, `python`, `json`, `yaml`, `text`), `title`, `body`, and an optional `docsUrl`. Rendered as copyable code blocks on the UC page and markdown twin. |

`spl` and `cimModels` are required only when the primary product lists them in `requires`. SPL audits, saved-search exports, and dashboard generation run only for UCs whose products enable them in the registry.

## SPL variants (optional, uc.schema 1.10.0+)

A use case keeps one id and one default search (`spl`). `splVariants` holds another vendor's search for the same use case, so a multi-vendor use case can ship a Cisco search without a second UC id. At most one item per equipment model.

| JSON key | Description |
|----------|-------------|
| `model` | Equipment model compound, the same form as `equipmentModels[]` (for example `cisco_firepower`). |
| `sourcetypes` | Sourcetypes the variant search reads. At least one. |
| `splunkbaseAppId` | Numeric Splunkbase<sup class="ref">[<a href="#ref-7">7</a>]</sup> app id of the add-on that produces them. Same id space as `splunkbaseApps[].id`. |
| `spl` | The variant search. Same role as the use case `spl`. |
| `cimSpl` | Optional tstats form. Same role as the use case `cimSpl`. |
| `notes` | Optional. Where the field names come from, and what differs from the default search. |
| `status` | Optional. `verified`, `community`, or `draft` — the use case status vocabulary. Omit means `community`. |
| `requiresSmeReview` | Optional boolean. `true` while the variant awaits SME sign-off. Same flag as `splunkbaseApps[].requiresSmeReview`. |

`catalog.json` emits the array as `qv`. Inside each item, `spl` and `cimSpl` become `q` and `qs`; the other keys keep these names. `uc-thin.json` lists the models as `variantModels[]` and omits the searches.

## SPL evidence status (optional, uc.schema 1.11.0+)

`splStatus` records whether the field names in `spl` were checked against sample events shipped in the add-on package.

| Value | Meaning |
|-------|---------|
| `verified` | Every field name the search uses appears in a package sample. |
| `example` | The add-on package has no sample events. Field names were not changed. The search is an illustration. |
| omitted | Not yet assessed. |

`uc-thin.json` emits the value as `ss`, and only on use cases that set it.

## Generated text (`gf`, computed)

`value`, `grandmaExplanation` and `description` are sometimes machine-templated: a generator filled them from the title, the UC id and a rotating phrase, so they restate what the title and SPL already say. The build detects these with [`_template_fingerprints.py`](../src/splunk_uc/audits/_template_fingerprints.py) (`generated_fields`) and publishes the fields it found as `gf` in `catalog.json` and `uc-thin.json`. `gf` is never authored in a sidecar. It is emitted only when non-empty, lists the catalogue keys (`v`, `ge`) and the sidecar name `description`, and a field listed there does not count towards the quality tier.

To clear a flag, replace the text with prose that is specific to the use case, or remove the field.

## Quality metadata (optional, v5.1+)

These fields support the repository's quality and freshness tracking. They are **optional today** but CI will warn when they are missing and may gate new UCs in future versions.

| Field | Markdown key | Description |
|-------|----------------|-------------|
| Status | **Status:** | One of `verified` (production-ready), `community` (contributed, unreviewed), `draft` (work in progress). Default `community` when absent. |
| Last reviewed | **Last reviewed:** | ISO date `YYYY-MM-DD`. Shown on the dashboard as a freshness chip (green ≤6 mo, amber 6–12 mo, red >12 mo). |
| Splunk versions | **Splunk versions:** | Versions the use case is known to work on, e.g. `9.2+`, `9.3+`, `Cloud`. |
| Reviewer | **Reviewer:** | GitHub handle of the last reviewer, or `N/A`. |

### Example

```markdown
- **Status:** verified
- **Last reviewed:** 2026-04-16
- **Splunk versions:** 9.2+, Cloud
- **Reviewer:** @alice
```

## SSE-aligned fields (optional)

These match [Splunk Security Essentials](https://github.com/splunk/security_content) / security_content and help analysts and automation.

| Field | Markdown key | Description |
|-------|----------------|-------------|
| Known false positives | **Known false positives:** | When this detection may fire benignly; helps tuning and triage. |
| References | **References:** | URLs (comma- or semicolon-separated), e.g. MITRE, CVEs, vendor docs. |
| MITRE ATT&CK<sup class="ref">[<a href="#ref-1">1</a>]</sup> | **MITRE ATT&CK:** | Technique IDs, comma-separated (e.g. T1562.008, T1110.003). Shown as links in the dashboard. |
| Detection type | **Detection type:** | One of: TTP, Anomaly, Baseline, Hunting, Correlation. |
| Security domain | **Security domain:** | One of: endpoint, network, threat, identity, access, audit, cloud. |
| Required fields | **Required fields:** | Field names needed to run the search (comma-separated). |

### Example (in a UC block)

```markdown
- **Known false positives:** Legitimate admin teardown of CloudTrail; verify with change management.
- **References:** https://attack.mitre.org/techniques/T1562/008/
- **MITRE ATT&CK:** T1562.008
- **Detection type:** TTP
- **Security domain:** cloud
- **Required fields:** user_name, eventName, errorCode
```

### Where to add them

- **Security (cat-10):** All of these are relevant; add where you have the information (10.1–10.9, including ESCU).
- **Other categories:** Use when applicable. **References** (vendor/Splunk docs) and **Known false positives** (tuning context) are recommended for any use case where they add value. Detection type and Security domain are most relevant to security-focused UCs but can be used in others (e.g. cloud, IAM). Enrich non-security use cases with these fields where relevant so the repo stays consistent.

### Backfilling 10.9.x from security_content

The imported ESCU use cases (UC-10.9.x) were backfilled with Known false positives, References, MITRE ATT&CK, Detection type, and Security domain from the [security_content](https://github.com/splunk/security_content) YAMLs.

## Implementation ordering (optional, v1.4+)

Authors can mark each UC with a **wave** (crawl / walk / run) and list **prerequisite UCs** so readers can plan the rollout in the right order. Both fields are optional; absence means the UC has not yet been classified.

| Field | Markdown key | Description |
|-------|----------------|-------------|
| Wave | **Wave:** | One of `🐢 crawl` (foundation — platform + data sources + primary TAs), `🚶 walk` (intermediate — extends or correlates foundation data), or `🏃 run` (advanced — cross-source correlation, ML, or multi-UC orchestration). Emojis are optional; `crawl` / `walk` / `run` on their own also parse. |
| Prerequisite UCs | **Prerequisite UCs:** | Comma-separated list of UC IDs in `UC-X.Y.Z` form (e.g. `UC-1.1.1, UC-13.1.1`). These UCs must be implemented first because they provide data sources, macros, lookups, or upstream detections this one depends on. |

### Validation

`tools/build/build.py` validates the graph after parsing:

- Unknown UC IDs are errors.
- Self-references (`UC-1.1.1` listing itself) are errors.
- Cycles in the dependency graph are errors (reported using Kahn's topological sort).
- A `walk` or `run` UC that lists a `crawl` prerequisite is expected; the reverse (a `crawl` UC depending on `run`) emits a warning to highlight likely mis-tags.

Wave counts are printed in the build summary (e.g. `Waves: crawl=120, walk=85, run=37, unassigned=6230`) so curators can see coverage at a glance.

### Display

- **Detail view** (dashboard + static pages): the UC shows a wave badge, a clickable "Implement first" list, and a reverse "Enables" list of UCs that depend on it.
- **Category/index view**: a `Crawl → Walk → Run` roadmap lists UCs per wave so curators can plan a rollout bottom-up.
- **API**: both `/api/v1/recommender/uc-thin.json` and `/api/v1/compliance/ucs/index.json` carry `wave` and `prerequisiteUseCases`; per-UC JSON twins also include a top-level `implementationOrdering` object with `wave`, `prerequisiteUseCases`, and a derived `enabledBy` array.

### Example (in a UC block)

```markdown
- **Wave:** 🚶 walk
- **Prerequisite UCs:** UC-1.1.1, UC-13.1.1
```

## Cost impact (optional, v1.8+)

Structured metadata for ranking or filtering UCs by Splunk licensing impact. All sub-fields are optional; **`cost.tier`** is the primary coverage key tracked by `python -m splunk_uc audit-cost-coverage`. Values are hand-authored (no generator for v1). Per-region pricing and FX rates are intentionally out of scope.

| Field | JSON key | Description |
|-------|----------|-------------|
| Tier | `cost.tier` | Licensing-impact band: `low`, `medium`, `high`, or `extreme`. Primary sort/filter key for recommender and MCP consumers (F-2/F-3). |
| Ingest (GB/day) | `cost.ingest_gb_per_day` | Worst-case indexed volume estimate at reference scale. Machine-only; omit when unknown. |
| Search load | `cost.search_load` | Compute intensity: `light`, `moderate`, `heavy`, or `real-time`. |
| Search load notes | `cost.search_load_notes` | Plain-English nuance for search load (max 400 chars). |
| tstats eligible | `cost.tstats_eligible` | `true` when the primary SPL can run via accelerated CIM tstats. |
| Storage class | `cost.storage_class` | Expected retention tier: `hot`, `warm`, `cold`, or `frozen`. |
| Retention (days) | `cost.retention_days` | Expected retention horizon for underlying data. |
| Sources | `cost.sources` | Labels for cost drivers (e.g. HEC volume, DMA acceleration). |
| Last estimated | `cost.last_estimated` | ISO date when the profile was last reviewed. |
| Estimated by | `cost.estimated_by` | Provenance: `maintainer`, `ai-advisory`, `vendor`, or `customer-report`. |

### Example (in a UC sidecar)

```json
"cost": {
  "tier": "medium",
  "ingest_gb_per_day": 12.5,
  "search_load": "moderate",
  "search_load_notes": "Hourly scheduled stats over one index; no real-time correlation.",
  "tstats_eligible": true,
  "storage_class": "warm",
  "retention_days": 90,
  "sources": ["index volume", "scheduled search"],
  "last_estimated": "2026-05-19",
  "estimated_by": "maintainer"
}
```

## Vendor capabilities (optional)

`capabilities` lists the product capabilities a UC covers, as `<product slug>.<capability id>` pairs defined in [`data/cisco-portfolio.json`](../data/cisco-portfolio.json). It is hand-curated: tag a UC only when its search actually watches that capability's telemetry.

| Field | JSON key | Description |
|-------|----------|-------------|
| Capabilities | `capabilities` | Array of `slug.capability` strings, e.g. `duo.authentication`. Unknown ids fail `audit-cisco-coverage`. |

`python -m splunk_uc generate-cisco-coverage` crosses these tags with the portfolio and writes `reports/cisco-coverage/matrix.json` and `matrix.md`: per product, which capabilities are covered, by which UCs, whether a CIM-backed UC exists where the capability declares a CIM model, and which capabilities are still open.

`python -m splunk_uc audit-cisco-coverage --check` is the CI gate over the same matrix. Open gaps and products without UCs are recorded in [`data/cisco-coverage-baseline.json`](../data/cisco-coverage-baseline.json); the gate fails on any new gap and on any backlog entry that has been closed but not removed (run `--write-baseline` after closing one). A capability that cannot be authored yet goes under `waivers` with a reason. The same per-capability status is published on each Cisco model in `api/v1/equipment/cisco.json` under `capabilityCoverage`.

```json
"capabilities": ["duo.authentication", "duo.endpoint_posture"]
```

---

<!-- BEGIN-AUTOGENERATED-SOURCES -->

## References

*Auto-generated by `scripts/generate_doc_references.py` from `data/source-references.json` and `data/source-mappings.json`. Edit those files (or the document body) to change citations; this footer is rewritten on every run.*

### Supporting sources

<a id="ref-1"></a>**[1]** MITRE Corporation. (2026). *MITRE ATT&CK Knowledge Base*. MITRE Engenuity. https://attack.mitre.org/

<a id="ref-2"></a>**[2]** Splunk Inc. (2026). *Search Reference: SPL Commands and Functions*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/Splunk/latest/SearchReference/WhatsInThisManual

<a id="ref-3"></a>**[3]** Splunk Inc. (2026). *Splunk Cloud Platform Documentation*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/SplunkCloud

<a id="ref-4"></a>**[4]** Splunk Inc. (2026). *Splunk Common Information Model Add-on Manual*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/CIM

<a id="ref-5"></a>**[5]** Splunk Inc. (2026). *Splunk Enterprise Security Administration Manual*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/ES

<a id="ref-6"></a>**[6]** Splunk Inc. (2026). *Splunk IT Service Intelligence Administration Manual*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/ITSI

<a id="ref-7"></a>**[7]** Splunk Inc. (2026). *Splunkbase — the Splunk app marketplace*. Splunk LLC, a Cisco company. Retrieved May 11, 2026, from https://splunkbase.splunk.com/

<details>
<summary>Additional online sources cited in the document body (3)</summary>

<a id="ref-8"></a>**[8]** docs.splunk.com. *DMA docs*. Retrieved May 11, 2026, from https://docs.splunk.com/Documentation/Splunk/latest/Knowledge/Acceleratedatamodels

<a id="ref-9"></a>**[9]** schema.ocsf.io. *OCSF*. Retrieved May 11, 2026, from https://schema.ocsf.io/

<a id="ref-10"></a>**[10]** github.com. *Splunk Security Essentials*. Retrieved May 11, 2026, from https://github.com/splunk/security_content

</details>

### Related repository documents

- [`docs/adr/0017-splunk-product-per-use-case.md`](adr/0017-splunk-product-per-use-case.md)
- [`docs/cim-and-data-models.md`](cim-and-data-models.md)
- [`docs/grandma-explanations.md`](grandma-explanations.md)
- [`docs/implementation-guide.md`](implementation-guide.md)

### Cited by

- [`README.md`](../README.md)
- [`docs/DESIGN.md`](DESIGN.md)
- [`docs/adr/0001-markdown-as-source-of-truth.md`](adr/0001-markdown-as-source-of-truth.md)
- [`docs/catalog-schema.md`](catalog-schema.md)
- [`docs/cim-models-inventory.md`](cim-models-inventory.md)
- [`docs/embedding.md`](embedding.md)
- [`docs/mitre-attack-mapping.md`](mitre-attack-mapping.md)
- [`docs/replication-guide.md`](replication-guide.md)
- [`docs/site-user-guide.md`](site-user-guide.md)

<!-- END-AUTOGENERATED-SOURCES -->
