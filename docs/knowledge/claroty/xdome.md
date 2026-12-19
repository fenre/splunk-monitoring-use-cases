# Claroty xDome OT security alerts

**Status:** partial — xDome syslog CEF keys not verified in lab.
**Catalogue tie-in:** OT UCs alongside Nozomi on `claroty:alert`, asset inventory.

## What it is

Claroty xDome discovers industrial assets and raises alerts for policy violations and threats, exportable via syslog/API.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| xDome SaaS | Current cloud platform. |
| CTD | Legacy on-prem collector — field names differ. |

**Not verified in this environment.**

## Where the logs land

| xDome integration | Syslog/CEF or REST webhook to SIEM | Customer-configured |
| Edge collectors | Buffer and forward | Network placement critical |

## Getting it into Splunk

- Claroty Splunk app or CEF syslog.
- `index=ot` sourcetype `claroty:alert`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Unauthorized PLC write | Engineering action | Maintenance | Validate window | No |
| New asset | Inventory | Device swap | CMDB | Context-dependent |
| Malformed packet | Protocol anomaly | Faulty device | Engineering | Warning |
| External connection to OT | Routed path | Misconfigured firewall | Segmentation | No |
| Policy violation | Custom rule | Mis-tuning | Tune rule | Varies |
| Collector disconnect | Sensor offline | SPAN loss | Blind spot | No |

## Pitfalls

1. Overlaps with IT CMDB naming.
2. Alert fatigue on flat networks.
3. API rate limits on cloud tenant.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://claroty.com/resources | Claroty resources | Current | 2026-12-19 | Vendor documentation |
