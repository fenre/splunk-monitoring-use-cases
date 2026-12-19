# Dell iDRAC and Lifecycle Controller logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Hardware monitoring UCs on `dell:idrac`, `cim`, thermal and power events.

## What it is

Dell servers expose hardware health, authentication, and configuration events through iDRAC RACADM/SMTP/syslog and Redfish.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| iDRAC9 | 14G/15G servers. |
| iDRAC10 | 16G servers — Redfish enhancements. |

**Not verified in this environment.**

## Where the logs land

| iDRAC web → SIEM | Syslog forwarding setting | UDP/TCP to collector |
| LC logs | Lifecycle job status | Often polled via OpenManage |

## Getting it into Splunk

- Syslog to SC4S; sourcetype `dell:idrac` or generic `syslog` with `iDRAC` prefix.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| The system ROM is locked | Firmware integrity | Expected state | Baseline | Yes |
| Temperature critical | Thermal event | Fan failure | Page ops | No |
| Log in failed | iDRAC auth fail | Brute force | SOC | No |
| Power supply redundancy lost | PSU fault | Hardware | Maintenance | No |
| Storage predictive failure | Disk SMART | Replace disk | Hardware ticket | Warning |
| Configuration changed | iDRAC setting | Operator | Change control | Rare |

## Pitfalls

1. Default iDRAC syslog is off.
2. Shared management VLAN exposure.
3. OpenManage Enterprise as intermediary changes format.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.dell.com/support/manuals/ | Dell iDRAC manuals | Current | 2026-12-19 | Vendor documentation |
