# SonicWall Network Security Appliance logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Perimeter firewall UCs on `sonicwall:firewall`, DPI-SSL events.

## What it is

SonicWall firewalls send event, traffic, and diagnostic logs via syslog to external collectors.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| SonicOS 7.1 | Current firmware. |
| Gen 7 appliances | Higher log throughput. |

**Not verified in this environment.**

## Where the logs land

| SonicOS Log > Syslog | Per-category toggles | Remote syslog server IP |
| SonicWall Analytics | Cloud optional | Separate product |

## Getting it into Splunk

- Syslog via SC4S; Splunk Add-on for SonicWall (community).
- `index=firewall` sourcetype `sonicwall:firewall`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Firewall rule allowed | Permit | Business traffic | Baseline | Yes |
| Firewall rule blocked | Deny | Policy | Expected noise | Often yes |
| IPS prevention alert | Threat | Exploit | SOC | No |
| SSL handshake failure | DPI-SSL | Cert pinning | Policy | Warning |
| User login failed | Admin GUI | Brute force | Lockout | No |
| VPN auth failure | Remote access | User error | Helpdesk | Context-dependent |

## Pitfalls

1. Log category sprawl — enable only needed categories.
2. UTC vs local in SonicOS 6 legacy.
3. CFS logs are high volume.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.sonicwall.com/support/technical-documentation/ | SonicWall documentation | Current | 2026-12-19 | Vendor documentation |
