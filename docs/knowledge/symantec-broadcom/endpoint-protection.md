# Broadcom Symantec Endpoint Protection (SEP) logs

**Status:** partial — Cloud SES export field map not verified.
**Catalogue tie-in:** AV/EDR adjacency UCs on `symantec:sep`, virus detections, IPS.

## What it is

Symantec Endpoint Protection (now Broadcom) agents and managers record malware, firewall, and system events for central SIEM export.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| SEP 14.3 RU10+ | Current maintenance branch. |
| Embedded SES (cloud) | Different API export — partial overlap. |

**Not verified in this environment.**

## Where the logs land

| SEP Manager (SEPM) | SQL-backed console logs; SIEM connector or syslog relay | Server-side export |
| Agent | Local logs forwarded via manager | Not usually direct to Splunk |

## Getting it into Splunk

- Broadcom Connector for Splunk or syslog from SEPM.
- `index=ep` sourcetype `symantec:ep:security` / `symantec:ep:system`.
- Fields include `Event Description`, `Virus`, `User Name` — **assumption**.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Virus found | Malware detected | Infected file | Isolate host | No |
| Bloodhound.Heur | Heuristic detection | Suspicious behavior | Investigate | No |
| IPS detection | Network IPS alert | Exploit attempt | SOC | No |
| LiveUpdate success | Defs updated | Scheduled update | Patch compliance | Yes |
| Risk level changed | Compliance score | Policy drift | GRC | Warning |
| Client registration failed | Agent cannot reach SEPM | Network or cert | Asset mgmt | No |

## Pitfalls

1. SEPM connector version must match SEPM version.
2. High-volume scan logs need dedicated index.
3. Rebranding causes sourcetype legacy names.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://techdocs.broadcom.com/us/en/symantec-security-software/endpoint-security-and-management/endpoint-protection.html | SEP documentation | Current | 2026-12-19 | Vendor documentation |
