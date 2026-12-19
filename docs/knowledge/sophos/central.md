# Sophos Central firewall and endpoint logs

**Status:** partial — Minimal catalogue SPL tie-in.
**Catalogue tie-in:** Keyword matches for Sophos XG and Central in catalogue.

## What it is

Sophos Central cloud management streams alerts and events from Intercept X, XG Firewall, and email products via API to SIEM.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Sophos Central current | API SIEM integration. |

**Not verified in this environment.**

## Where the logs land

| Sophos Central SIEM | HTTPS JSON batches | No on-prem file |
| XG Firewall syslog | Direct syslog optional | Parallel path |

## Getting it into Splunk

- Sophos Add-on for Splunk or HEC.
- `index=sophos` sourcetype `sophos:central`, `sophos:xg:firewall`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Malware clean | AV remediation | Infection contained | IR | No |
| Firewall deny | XG rule | Policy | Expected | Often yes |
| Web violation | Web control | User policy | HR review | Context-dependent |
| Heartbeat missing | Endpoint offline | Powered off | Asset | Warning |
| Admin login failed | Central console | Brute force | SOC | No |
| Live query initiated | Analyst investigation | SOC | Audit | Yes |

## Pitfalls

1. Two catalogue UC matches — confirm customer actually uses Sophos before investing parsers.
2. API pagination and 429 limits.
3. Mixed legacy UTMs with Central.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.sophos.com/central/SIEM/v1.0/siem/ | Sophos Central SIEM | Current | 2026-12-19 | Vendor documentation |
