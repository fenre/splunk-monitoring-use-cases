# Nutanix Prism Central audit and alerts

**Status:** partial — Nutanix Splunk TA sourcetype map not verified in lab.
**Catalogue tie-in:** Hypervisor UCs on `nutanix:audit`, cluster health, AHV events.

## What it is

Nutanix Prism Central aggregates cluster audit events, alerts, and flow microsegmentation logs exportable via syslog, API, or Splunk app.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| PC 2024.x | Current Prism Central. |
| AHV | Hypervisor logs via NC2 or on-prem PC. |

**Not verified in this environment.**

## Where the logs land

| Prism Central audit | API `audit` entities | Pull to modular input |
| Syslog server setting | Forward alerts | UDP/TCP to Splunk |

## Getting it into Splunk

- Splunk Add-on for Nutanix (community) or API modular input.
- `index=nutanix` sourcetype `nutanix:audit`, `nutanix:alert`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| VM power on | Workload started | Operator/automation | Capacity | Yes |
| User login failed | PC auth fail | Brute force | SOC | No |
| Storage container full | Capacity threshold | Growth | Outage risk | No |
| Microsegmentation deny | Flow policy block | Mis-tuned rule | Security | Context-dependent |
| Upgrade completed | Software upgrade | Maintenance | Change record | Yes |
| Protection domain failover | DR event | Site failure | DR test or real | Rare |

## Pitfalls

1. API credentials need least privilege service account.
2. Alert storms during single host failure.
3. Flow logs volume on busy clusters.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.nutanix.com/support | Nutanix support portal | Current | 2026-12-19 | Vendor documentation |
