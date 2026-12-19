# Proofpoint Targeted Attack Protection logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Email security UCs on `proofpoint:tap`, `proofpoint:msg`.

## What it is

Proofpoint email security appliances and cloud services log message disposition, URL clicks, and threat events for SIEM export.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| PPS / Essentials | Cloud API syslog. |
| On-prem PPS | Syslog and CSV exports. |

**Not verified in this environment.**

## Where the logs land

| Proofpoint SIEM connector | Syslog CEF | Vendor-documented fields |
| TAP API | JSON threat events | HTTPS pull |

## Getting it into Splunk

- Splunk Add-on for Proofpoint (Splunkbase) or CEF syslog.
- `index=email` sourcetype `proofpoint:tap`, `proofpoint:msg`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Message delivered | Clean mail | Business email | Baseline | Yes |
| Message blocked | Policy or threat | Malware/phish | SOC | No |
| URL click permitted | User clicked | Training issue | Investigate user | Context-dependent |
| Attachment stripped | Policy | Dangerous type | Expected | Often yes |
| Spoofed sender | Impersonation | BEC attempt | High priority | No |
| System error | Appliance fault | Capacity/license | Ops | No |

## Pitfalls

1. Time zone on appliance vs UTC in cloud.
2. Hashing of recipient addresses in some exports.
3. Separate indexes for MTA vs TAP.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.proofpoint.com/us/support | Proofpoint support | Current | 2026-12-19 | Vendor documentation |
