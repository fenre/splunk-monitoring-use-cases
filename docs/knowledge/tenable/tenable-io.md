# Tenable.io vulnerability and asset exports

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** `tenable:sc:findings`, Qualys-adjacent vuln UCs, `index=vuln` correlation.

## What it is

Tenable.io (and Security Center) exports asset and vulnerability findings via API for continuous exposure management.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Tenable.io | SaaS API v3 exports; JSON findings with `plugin_id`, `severity`, `state`. |
| Tenable.sc 6.x | On-prem Security Center with syslog and SIEM forwarding. |

**Not verified in this environment:** live appliance or tenant configuration.

## Where the logs land

| Source | Notes |
|--------|-------|
| REST API export | Scheduled pull of `workbenches/vulnerabilities`, assets, compliance. |
| Syslog from Tenable.sc | Correlation events when configured on Security Center. |

## Getting it into Splunk

- Splunk Add-on for Tenable (Splunkbase listings) modular inputs.
- `index=vuln` sourcetypes `tenable:io:findings`, `tenable:sc:findings`.
- Fields: `plugin_id`, `cve`, `severity`, `asset.fqdn`, `last_found` — catalogue pattern.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Critical plugin 19506 (SSL/TLS issues) | Weak crypto | Legacy service | Remediate or exception | No |
| Exploitable CVE detected | High severity with known exploit | Missing patch | Patch management UC | No |
| Asset marked inactive | Stale scan target | Decommissioned host | CMDB hygiene | Yes |
| Compliance benchmark fail | CIS/disabled account | Config drift | Hardening ticket | No |
| Scan import error | Connector failure | API creds expired | Fix integration | No |
| Accept risk / recast | Finding downgraded | Exception process | Audit exception ID | Yes when approved |

## Pitfalls

1. API lag vs real-time; do not expect instant patch verification.
2. Duplicate assets by IP vs FQDN inflate counts.
3. Plugin output text is long; use `plugin_id` in SPL not `_raw` regex from add-on.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://developer.tenable.com/docs | Tenable developer docs | Current | 2026-12-19 | Vendor documentation |
| https://docs.tenable.com/ | Tenable documentation portal | Current | 2026-12-19 | Vendor documentation |
