# Trellix (McAfee) ePolicy Orchestrator events

**Status:** partial — Catalogue has only a handful of McAfee keyword hits.
**Catalogue tie-in:** Legacy AV keyword matches in catalogue (`mcafee`, `ePO`).

## What it is

ePO aggregates endpoint protection events from managed clients, exportable via syslog, SQL, or Splunk extensions.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ePO 5.10 | Widely deployed. |
| Trellix rebrand | Connector naming in flux. |

**Not verified in this environment.**

## Where the logs land

| ePO Server | SIEM syslog forwarding task | Windows server |
| DXL integrations | Real-time topic bus | Advanced |

## Getting it into Splunk

- McAfee Add-on for Splunk or syslog CEF.
- `index=ep` sourcetype `mcafee:epo`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Threat detected | Malware | Infection | IR | No |
| Scan completed | On-demand scan | Maintenance | Compliance | Yes |
| Agent handler down | Server health | Outage | Ops | No |
| Policy assignment | New policy | Admin | Change | Yes |
| Firewall event block | Host IPS | Attack | SOC | No |
| Unmanaged device found | Asset discovery | Shadow IT | Inventory | Warning |

## Pitfalls

1. Rebrand to Trellix changes app names on Splunkbase.
2. Very low catalogue overlap.
3. SQL DB direct access discouraged vs supported export.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.trellix.com/ | Trellix documentation | Current | 2026-12-19 | Vendor documentation |
