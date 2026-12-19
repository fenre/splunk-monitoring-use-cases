# Palo Alto Networks PAN-OS — syslog and traffic logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** UCs on `pan:traffic`, `pan:threat`, `pan:system`, GlobalProtect, and Splunk Add-on for Palo Alto Networks (`Splunk_TA_paloalto_networks`, Splunkbase **7523**).

## What it is

**PAN-OS** on NGFW and Panorama exports CSV-formatted **syslog** messages for traffic, threat, URL filtering, authentication, config, system, and GlobalProtect events. Splunk TA parses comma-delimited fields into CIM-friendly names (`src`, `dest`, `action`, `app`, `rule`).

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| PAN-OS 11.x | Current syslog field encyclopedia on docs.paloaltonetworks.com |
| PAN-OS 10.x | Earlier GlobalProtect field layouts |
| Splunk TA 8.x+ (7523) | CIM 5.x mappings; Cortex XDR is separate TA |

## Where the logs land

| Log type | Syslog prefix / type | Splunk sourcetype (typical) |
|----------|---------------------|----------------------------|
| Traffic | `TRAFFIC` | `pan:traffic` |
| Threat | `THREAT` | `pan:threat` |
| URL | `URL` | `pan:url` |
| Authentication | `AUTH` | `pan:auth` |
| System | `SYSTEM` | `pan:system` |
| Config | `CONFIG` | `pan:config` |
| GlobalProtect | `GLOBALPROTECT` | `pan:globalprotect` |

Forwarded via **Syslog** (UDP/TCP/TLS) to UF or SC4S; Panorama can aggregate device logs.

## Important messages and fields

| Log type / pattern | Key fields | Meaning | Common causes | What to do | Normal? |
|--------------------|------------|---------|---------------|------------|---------|
| **TRAFFIC allow** | `action=allow`, `src`, `dest`, `app`, `bytes` | Session permitted | Business traffic | Baseline | Yes |
| **TRAFFIC deny** | `action=deny`, `rule`, `src`, `dest` | Blocked session | Policy drop | Hunt scanner noise | Common at perimeter |
| **THREAT vulnerability** | `threatid`, `severity`, `misc` | IPS signature hit | Exploit attempt | Correlate with endpoint | No |
| **THREAT virus/wildfire** | `category=wildfire`, `filedigest` | Malware verdict | File download | SOC playbook | No |
| **URL blocked** | `url`, `category`, `action=block` | URL filtering | Policy/category | DLP evidence | Context-dependent |
| **AUTH success** | `srcuser`, `src`, `authfactor` | User auth (captive/GP) | VPN user | Identity timeline | Yes |
| **GLOBALPROTECT login** | `stage=login`, `public_ip`, `private_ip` | GP session start | Remote worker | VPN analytics | Yes |
| **CONFIG change** | `admin`, `cmd`, `path` | Admin committed change | Change window | Tampering alerts | Context-dependent |
| **SYSTEM ha/state** | `eventid`, `severity` | Platform health | Failover, resource | Ops | Context-dependent |

Severity levels: Critical → Informational per PAN-OS syslog docs.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_paloalto_networks` (**7523**) on indexers/search heads.
- **Inputs:** Syslog on forwarder with `sourcetype` assignment or SC4S Palo Alto source; optional **HTTP Log Forwarding** from Cortex Data Lake uses different TA.
- **Indexes:** `index=firewall`, `index=pan` common in catalogue.
- **CIM:** Network Traffic, Intrusion Detection, Web, Authentication.

## Pitfalls

1. **CSV commas in fields:** Requires TA parsers; raw `_raw` splits wrong without add-on.
2. **Timezone:** Device time vs `_time` — set NTP on firewalls.
3. **Panorama vs local:** Double syslog if both forward same session.
4. **`pan:threat` volume:** Throttle threat logs at device if ingest cost critical.
5. **GlobalProtect mixed with IPsec:** Different log types — filter `logtype`.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.paloaltonetworks.com/pan-os/11-0/pan-os-admin/monitoring/use-syslog-for-monitoring/syslog-field-descriptions | Syslog field descriptions | Updated 2026-12-16 | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/7523 | Splunk Add-on for Palo Alto Networks | Splunkbase listing | 2026-12-19 | Vendor documentation |