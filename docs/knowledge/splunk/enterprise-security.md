# Splunk Enterprise Security — platform searches and data expectations

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** UCs that reference Splunk Enterprise Security (ES), `` `security_content_*` `` macros, risk-based alerting, notables, and CIM-aligned detection.

## What it is

Splunk **Enterprise Security** is a premium security analytics application (Splunkbase app **263**, installer `SplunkEnterpriseSecurityInstaller`) that runs on Splunk Enterprise or Splunk Cloud. It consumes **CIM-normalized** data from technology add-ons and applies correlation searches, **risk-based alerting (RBA)**, threat intelligence, and investigation workflows. This note covers **public** platform behaviour and catalogue-visible search patterns — not license keys, tuning parameters, or proprietary rule logic.

## Versions that matter

| Component | Why it matters |
|-----------|----------------|
| ES 7.x vs ES 8.x | Documentation split on docs.splunk.com; macro and data model paths may differ after major upgrade. |
| CIM 5.x / 6.x | ES content assumes specific datamodel versions shipped with ES. |
| Splunk platform 9.x | Required for current ES releases per Splunkbase compatibility matrix — **verify** before upgrade. |
| Splunk ES Content Updates (ESCU) | Optional detection content; catalogue macros like `` `security_content_ctime` `` imply ESCU installed — **assumption**. |

## Where the “logs” live

ES does not replace upstream sources; it **searches indexes** you already populate (Windows, firewall, EDR, cloud audit, and so on). ES-specific artifacts include:

| Artifact | Typical index / object | Purpose |
|----------|------------------------|---------|
| **Notable events** | Summary index / `notable` indexed data | Correlation search outcomes for analysts |
| **Risk scores** | `risk` index (RBA) | Aggregated risk modifiers per object |
| **Threat intelligence** | KV store / dedicated index | Indicator matching |
| **Asset & identity** | `assets` / `identities` lookups | Enrichment (may be ES or external) |
| **Investigation timestamps** | Macros such as `` `security_content_ctime` `` | Normalize `_time` fields in detections |

**Not verified in this environment:** exact index names on a given deployment (customers rename `notable` targets).

## Important event and search constructs

| Construct | Meaning | Catalogue touchpoints | Pitfall | Normal? |
|-----------|---------|----------------------|---------|---------|
| `` `cim_Authentication` `` / datamodel searches | Authentication model acceleration | Linux/Windows login UCs mirrored in ESCU | Empty if TA tags missing | N/A |
| `` `cisco_asa` `` macro | ASA-tagged firewall data | UC-10.1.x ASA CLI detections | Requires `message_id` field | N/A |
| `` `security_content_ctime(firstTime)` `` | ESCU time formatting macro | Many ESCU-derived searches | Macro missing → search error | N/A |
| `tstats` from datamodels | Faster ES dashboards | Performance-sensitive UCs | Requires acceleration | N/A |
| Risk `risk_score` / `risk_object` | RBA accumulation | Hybrid cloud monitoring narratives | Mis-tuned RBA floods risk index | N/A |
| `notable` severity / rule name | Analyst queue metadata | SOC workflow UCs | Correlation disabled → no notables | N/A |
| CIM tags `tag=authentication` | Field normalisation | Cross-vendor auth UCs | Untagged sourcetypes invisible to tstats | N/A |

These are **search-time** concepts; enabling a correlation search does not create new upstream syslog.

## Getting data ready for ES (add-on paths)

ES expects **technology add-ons (TAs)** on indexers/search heads, for example:

| Data domain | Example TA folder (Splunkbase) | Typical sourcetype |
|-------------|-------------------------------|-------------------|
| Microsoft Windows | `Splunk_TA_windows` (742) | `WinEventLog:Security` |
| Cisco ASA | `Splunk_TA_cisco-asa` (1620) | `cisco:asa` |
| AWS | `Splunk_TA_aws` (1876) | `aws:cloudtrail`, `aws:cloudwatchlogs` |
| CrowdStrike | `Splunk_TA_CrowdStrike_FDR` / Event Streams TAs | `CrowdStrike:Event:Streams:*` |
| Palo Alto | `Splunk_TA_paloalto_networks` (7523) | `pan:traffic`, `pan:threat` |

Install TAs per Splunk documentation under `etc/apps/` (or `etc/peerapps/` on indexers). **Do not** copy `props.conf`/`transforms.conf` into this catalogue repo.

Install **ES** on search heads; configure **Asset and Identity** imports as documented by Splunk.

## Pitfalls

1. **CIM compliance gaps:** ES correlation runs but returns zero — upstream sourcetype not tagged.
2. **Wrong SH deployment:** TAs must be on indexers (parsing) and SHC members running ES.
3. **Macro dependency:** Catalogue SPL referencing `` `security_content_*` `` fails without ESCU.
4. **Summary index permissions:** Notable archival searches need role capability `list_storage_tokens` / summary index write — **not verified** per tenant.
5. **License:** ES requires entitlement separate from Splunk platform — installs without license produce limited UI.
6. **Cloud vs on-prem:** Splunk Cloud ES uses similar concepts but Data Manager replaces some TA input UIs.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://splunkbase.splunk.com/app/263 | Splunk Enterprise Security | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://docs.splunk.com/Documentation/CIM/latest/User/Overview | Common Information Model overview | CIM latest (portal) | 2026-12-19 | Vendor documentation |
| https://docs.splunk.com/Documentation/ES/latest/Admin/About | Enterprise Security — About (docs portal) | ES latest (portal) | 2026-12-19 | Vendor documentation |
| https://docs.splunk.com/Documentation/ES/latest/Admin/RBA | Risk-based alerting (docs portal) | ES latest (portal) | 2026-12-19 | Vendor documentation |