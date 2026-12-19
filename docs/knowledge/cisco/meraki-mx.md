# Cisco Meraki MX — security and audit telemetry

**Status:** partial  
**Catalogue tie-in:** UCs referencing `meraki:*` sourcetypes, MX security appliances, and Splunk Add-on for Cisco Meraki (`Splunk_TA_cisco_meraki`, Splunkbase **5580**).

## What it is

Cisco Meraki MX (and related org components) generate **organization security events**, **firewall/security appliance logs**, **URLs**, **flows**, and **configuration audit** records. Data reaches Splunk through the Meraki dashboard **API** (scheduled polling), **syslog** export, or **webhooks** (real-time alerts), normalized by the Splunk TA into `meraki:*` sourcetypes.

## Versions that matter

| Surface | Why it matters |
|---------|----------------|
| Meraki dashboard API v1 | API key with org read scope required; rate limits affect poll intervals. |
| Splunk Add-on for Cisco Meraki | Documents CIM mapping for `meraki:securityappliances`, `meraki:organizationsecurity`, `meraki:audit`, etc. |
| SC4S Meraki sources | May emit `meraki:events` under different sourcetype spelling — validate `_raw`. |

**Not verified in this environment:** live Meraki API key and org access (API gated).

## Where the logs land

| Source | Dashboard / export | Splunk sourcetype (TA) |
|--------|--------------------|-------------------------|
| Organization → Security events | API input | `meraki:organizationsecurity` |
| MX appliance event log | API / syslog | `meraki:securityappliances` |
| URL logs | API | `meraki:urls` |
| Flow (traffic) logs | API | `meraki:flows` |
| Configuration audit | API | `meraki:audit` |
| Air Marshal wireless threats | API / webhook | Documented under security event families |

No on-appliance flat files; everything is cloud-managed Meraki control plane plus optional syslog from MX.

## Important messages and event types

| Signal | Typical fields / pattern | Meaning | Common causes | What to do | Normal? |
|--------|---------------------------|---------|---------------|------------|---------|
| **Blocked connection** | `action=block` or `disposition=block`, `src`, `dest`, `protocol` | MX denied session | ACL, IPS, geo policy | Correlate with threat intel UCs | Context-dependent |
| **Malware / intrusion event** | `type` security, `signature`, `priority` | Threat engine match | Exploit, C2 | ESCU / ES correlation | No |
| **VPN client connected** | VPN-related `event_type`, `user`, `public_ip` | Client VPN success | Remote user | Identity correlation | Yes |
| **VPN client disconnected** | Teardown timestamps, `user` | Session end | Idle/logout | Session duration | Yes |
| **Admin login / config change** | `meraki:audit` — `adminEmail`, `label`, `old`/`new` values | Dashboard change | Network admin | Change control evidence | Yes for planned work |
| **DHCP / VPN error** | Appliance health events | Service failure | WAN/DHCP issues | Ops alerting | No |
| **Air Marshal rogue AP** | Wireless security class | Rogue SSID detected | Nearby AP | Physical security review | No |
| **Webhook alert** | JSON payload to HEC | Real-time org alert | Policy violation | Low-latency SOAR — **not verified** in catalogue | Context-dependent |

Exact JSON keys vary by Meraki API version; rely on TA field extractions after ingest.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_cisco_meraki` (Splunkbase **5580**) on a heavy forwarder or search head with modular inputs.
- **Credentials:** Meraki dashboard **API key** with at least read-only org scope; store in Splunk credential storage — never commit keys.
- **Inputs:** Configure through **Settings → Data inputs → Cisco Meraki** (TA UI) or `Splunk_TA_cisco_meraki/local/inputs.conf` per Splunk documentation (**do not** copy example stanzas into this repo).
- **Indexes:** Catalogue uses `index=network`, `meraki`, or `firewall` depending on UC — standardize locally.
- **CIM:** Network, Authentication, and Change datamodels per TA release notes.

## Pitfalls

1. **API-only gaps:** Without dashboard API access, polling inputs stay empty — status **partial** for API-gated estates.
2. **Polling delay:** REST interval (for example 300s) misses sub-minute incidents unless webhooks/HEC used.
3. **Sourcetype drift:** Third-party SC4S or CCX TAs use `ccx:meraki:*` prefixes — catalogue `meraki:*` searches miss them.
4. **Multi-org:** One input per organization; wrong org ID silences all UCs for that site.
5. **Retention:** Meraki cloud retention shorter than Splunk index retention — backfill not possible beyond dashboard limits.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://splunkbase.splunk.com/app/5580 | Splunk Add-on for Cisco Meraki | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://documentation.meraki.com/General_Administration/Monitoring_and_Reporting/Syslog_Event_Types_and_Log_Samples | Meraki syslog event types and samples | Meraki docs | 2026-12-19 | Vendor documentation |
| https://developer.cisco.com/meraki/api-v1/#!get-organization-appliance-security-events | Meraki API — organization appliance security events | API v1 | 2026-12-19 | Vendor documentation |