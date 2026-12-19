# HPE Aruba ClearPass Policy Manager audit

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** NAC and guest access UCs on `aruba:clearpass`, RADIUS, TACACS+.

## What it is

ClearPass acts as policy manager for network access control, logging authentication, authorization, and endpoint posture.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ClearPass 6.12 | Common release; CSV and syslog export. |
| ClearPass 6.13+ | Enhanced API for SIEM. |

**Not verified in this environment.**

## Where the logs land

| Audit / Access Tracker | PostgreSQL tables + syslog | Forward syslog to Splunk |
| CSV archives | Operator-scheduled dumps to SFTP | File monitor on collector |

## Getting it into Splunk

- Splunk Add-on for Aruba ClearPass (community) or syslog + CIM Network Authentication.
- `index=auth` sourcetype `aruba:clearpass` or `clearpass:syslog`.
- RADIUS `username`, `nas_ip`, `enforcement_profile` common in catalogue-style joins.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| RADIUS Accept | Access granted | Valid credential | Baseline | Yes |
| RADIUS Reject | Access denied | Wrong VLAN assignment or cert | Investigate endpoint | No |
| TACACS+ command authorization | Admin CLI command | Operator change | Command logging UC | Yes |
| Posture assessment fail | Endpoint unhealthy | Missing AV | Remediation VLAN | No |
| Guest sponsor approve | Guest access created | Reception workflow | HR/event correlation | Yes |
| Insight anomaly | Policy anomaly | Misconfigured role | Tune policy | Warning |

## Pitfalls

1. Duplicate RADIUS from WLC and ClearPass if both forward syslog.
2. MAC randomization on mobile clients breaks per-device history.
3. Syslog buffer drops during large campus outages.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.arubanetworks.com/techdocs/ClearPass/ | ClearPass documentation | Current | 2026-12-19 | Vendor documentation |
