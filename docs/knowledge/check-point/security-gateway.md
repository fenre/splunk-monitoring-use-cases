# Check Point Security Gateway Log Exporter

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Firewall UCs on `cp_log`, `CheckPoint`, threat prevention fields.

## What it is

Check Point gateways generate security, audit, and traffic logs exported via Log Exporter to syslog, SIEM, or Splunk TA.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| R81.20 | Current enterprise release. |
| R82 | Next major — validate Log Exporter compatibility. |

**Not verified in this environment.**

## Where the logs land

| Log Exporter | Syslog/CEF from management or gateway | Sk99149 style deployments |
| SmartEvent | On-mgmt correlation before export | Optional |

## Getting it into Splunk

- Splunk Add-on for Check Point (Splunkbase).
- `index=firewall` sourcetype `cp_log` or `check_point:syslog`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Drop | Connection blocked | Policy | Expected deny noise | Often yes |
| Accept | Connection allowed | Business app | Baseline | Yes |
| Threat Prevention | Blade block | Malware | SOC | No |
| Authentication failed | VPN or identity | User error | Brute force | Context-dependent |
| Configuration change | Admin change | Operator | Change ticket | Rare |
| HA failover | Cluster event | Outage | Availability | No |

## Pitfalls

1. Log Exporter filter misconfiguration drops whole blades.
2. NAT hides internal IPs unless XL flags set.
3. Management vs gateway log sources differ.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://sc1.checkpoint.com/documents/ | Check Point documentation | Current | 2026-12-19 | Vendor documentation |
