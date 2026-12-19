# Nozomi Networks Guardian OT/ICS monitoring

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** OT security UCs on `nozomi:alert`, `nozomi:asset`, and Claroty-adjacent plant visibility.

## What it is

Nozomi Networks Guardian passively monitors industrial networks, generating alerts and asset inventory for ICS/OT environments.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Guardian 24.x | Current appliance software; syslog and CEF alert export. |
| Vantage / cloud | Centralized correlation; API export to Splunk via modular input. |

**Not verified in this environment:** live appliance or tenant configuration.

## Where the logs land

| Source | Notes |
|--------|-------|
| Guardian syslog/CEF | Alerts with `alert_name`, `risk`, `protocol`, `src_asset`, `dst_asset`. |
| Northbound API | JSON alert and audit feed polled by customer SIEM collector. |

## Getting it into Splunk

- Splunk Add-on for Nozomi Networks (community / partner listings) or HEC for CEF syslog.
- `index=ot` or `index=ics`; sourcetypes `nozomi:alert`, `nozomi:traffic`.
- Catalogue joins asset names with manufacturing MES indexes — **not verified** locally.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Unauthorized write function code | PLC write outside baseline | Engineering laptop, misconfigured HMI | Verify maintenance window lookup | No |
| New asset discovered | Passive inventory change | Device swap, rogue Wi‑Fi bridge | Update CMDB; verify change ticket | Context-dependent |
| Clear-text protocol on critical VLAN | Unencrypted ICS protocol | Legacy device | Segmentation review | Warning |
| Brute-force / password guessing on ICS protocol | Auth failures on Modbus/BACnet | Malware or scan | Isolate segment | No |
| Policy rule match (custom) | Operator-defined logic | Varies | Tune false positives with baseline | Varies |
| CPU or sensor overload on Guardian | Appliance saturation | SPAN oversubscription | Resize tap or filter | No |

## Pitfalls

1. SPAN placement misses asymmetric paths; alerts exist only on one direction.
2. Asset naming drifts from IT CMDB; joins fail without normalized MAC/IP lookups.
3. High-volume conversation logs require separate index with shorter retention than alerts.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.nozominetworks.com/resources | Nozomi resources | Current | 2026-12-19 | Vendor documentation |
| https://docs.nozominetworks.com/ | Nozomi documentation | Current | 2026-12-19 | Vendor documentation |
