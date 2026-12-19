# Ubiquiti UniFi controller and device logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Wi‑Fi and edge UCs on `ubiquiti:unifi`, rogue AP, guest isolation.

## What it is

UniFi Network Application manages access points, switches, and gateways; events export via syslog, webhooks, or SIEM integrations.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| UniFi Network 8.x | Current controller; API and syslog export. |
| UDM firmware | On-device logs when controller embedded. |

**Not verified in this environment.**

## Where the logs land

| Controller / UDM | `/var/log/unifi/` or Settings → System Logs → SIEM | Remote syslog to Splunk syslog or SC4S |
| Device syslog | AP/switch can forward to controller then SIEM | Enable per-site syslog target |

## Getting it into Splunk

- Splunk Connect for Syslog or custom HEC from UniFi webhooks.
- `index=network` sourcetype `ubiquiti:unifi` or generic `syslog` with `unifi` program name.
- Fields often include `msg`, `subsystem`, `ap`, `user` — **assumption**, not verified against add-on.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| STA join / wireless connected | Client associated | User device | Capacity planning | Yes |
| STA disconnected | Client left | Roaming or power save | User complaint triage | Yes |
| Rogue AP detected | Unknown BSSID | Nearby AP | Security investigation | No |
| Login successful (admin) | Controller login | Operator | Change control | Yes |
| Login failed | Bad admin password | Brute force | Lockout | No |
| IDS / IPS alert | Threat signature | Malicious traffic | SOC | No |

## Pitfalls

1. Cloud-only controller limits syslog destinations on free tier.
2. Timezone on UDM affects `_time` if syslog sends local time.
3. Guest VLAN events flood index without filtering.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://help.ui.com/hc/en-us/categories/200321324-UniFi-Network | UniFi Network Help | Current | 2026-12-19 | Vendor documentation |
