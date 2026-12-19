# Juniper Junos syslog and security log

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Network infrastructure UCs on `%SEC-`, `%FIREWALL-`, `juniper:junos`, SRX flow, and EX fabric events.

## What it is

Juniper routers, switches, and SRX firewalls running Junos emit structured syslog messages with facility codes, severity, and mnemonic (for example `RT_FLOW_SESSION_CREATE`). Security and flow logs underpin perimeter and east-west detection in the catalogue.

## Versions that matter

| Junos | Why it matters |
|-------|----------------|
| 21.4R3-Sx | Common enterprise SRX LTS branch; flow log field set stable. |
| 22.4R1+ | Updated APPID signatures; syslog text tweaks on some `SECINTEL` messages. |
| Junos OS Evolved | Different process names in syslog `program` field for PTX/MX evo platforms. |

**Not verified in this environment:** hardware platform mix per customer.

## Where the logs land

| Destination | Notes |
|-------------|-------|
| On-device `/var/log/messages` | Buffer only; production forwards off-box. |
| Remote syslog | `set system syslog host <collector> any any` (classical config pattern). |
| Structured syslog (RFC 5424) | Optional template for Splunk Connect for Syslog `juniper:junos` parsing. |

## Getting it into Splunk

- **Add-ons:** Splunk Connect for Syslog (SC4S) with Juniper Juniper_Junos vendor dictionary; Splunk Add-on for Juniper (community); TA-Netscaler-adjacent guides reference Junos for fabric paths.
- **Indexes:** `index=network`, `index=firewall`.
- **Sourcetypes:** `juniper:junos`, `juniper:srx:flow`, `syslog` (generic — avoid for catalogue joins).
- **Fields:** catalogue uses `src`, `dst`, `dest_port`, `policy-name`, `event-type` when flow mode enabled. **Assumption:** SC4S maps mnemonic to `syslog_tag` — **not verified** locally.

## Important messages and event types

| Mnemonic / pattern | Meaning | Common causes | What to do | Normal? |
|--------------------|---------|---------------|------------|---------|
| `RT_FLOW_SESSION_CLOSE` | Flow ended | Session teardown | Volume baseline | Yes |
| `RT_FLOW_SESSION_CREATE` | New permitted flow | App traffic | East-west analytics | Yes |
| `SCREEN IP` / `IDS` | Attack screen triggered | Scan, malformed packet | Correlate with `src` | No |
| `SECINTEL_ACTION_LOG` | Threat feed match | C2 or malware feed hit | High priority SOC | No |
| `LOGIN_FAILED` | Management login failure | Bad credential, brute force | Join with `index=auth` | No at scale |
| `UI_CFG_AUDIT_NEW` | Configuration commit | Operator change | Change control | Yes for maintenance |
| `BGP_NEIGHBOR_STATE_DOWN` | Routing adjacency lost | Link failure, policy | Network availability UCs | No |
| `FPC` / `CHASSIS` alarms | Hardware fault | Power, fan, SFB | EMS correlation | No |

Junos System Log Explorer (vendor web) documents additional mnemonics by release — **not fully enumerated here**.

## Pitfalls

1. **Flow mode not enabled:** Without security flow logs, only `RT_FLOW` may be missing while traffic still passes.
2. **Timezone on device:** Junos syslog timestamps are local unless `date-format` standardized to UTC.
3. **Structure loss on generic syslog:** Without SC4S, `_raw` regex maintenance burden grows.
4. **Multiline RT log:** Some builds wrap long messages; verify line breaking in props.
5. **Logical-systems / tenants:** `logical-system` context must be preserved in field extractions for service provider estates.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.juniper.net/documentation/us/en/software/junos/syslog/topics/topic-map/system-logging.html | Junos system logging overview | Current (nav) | 2026-12-19 | Vendor documentation |
| https://apps.juniper.net/syslog-explorer/ | Juniper System Log Explorer | Web tool | 2026-12-19 | Vendor documentation |
| https://docs.splunk.com/Documentation/SCS/current/Data/Syslog | Splunk Connect for Syslog overview | Current | 2026-12-19 | Vendor documentation |