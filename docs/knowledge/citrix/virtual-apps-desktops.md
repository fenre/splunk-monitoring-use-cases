# Citrix Virtual Apps and Desktops (CVAD / DaaS)

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Subcategory 2.6 and HIPAA/NIS2 UCs referencing `index=citrix`, `citrix:session`, `citrix:monitor:odata`, StoreFront, and NetScaler-adjacent session telemetry.

## What it is

Citrix Virtual Apps and Desktops (formerly XenApp/XenDesktop) brokers published applications and hosted desktops to endpoints through HDX/ICA. On-premises control plane components (Delivery Controllers, VDAs, StoreFront, License Server) and cloud Citrix DaaS tenants emit operational, session, and security events through Windows Event Log, OData APIs, Citrix Analytics, partner agents (for example uberAgent), and syslog from NetScaler Gateway in front of the farm.

## Versions that matter

| Release | Why it matters |
|---------|----------------|
| CVAD 2203 LTSR | Long-term support baseline many healthcare estates still run; Monitor OData schema stable for session metrics. |
| CVAD 2402 LTSR | Current LTSR track; Web Studio and cloud hybrid connector patterns; FAS and WEM logging field names unchanged at syslog layer but OData entity sets expanded. |
| Citrix DaaS | Session telemetry primarily via Citrix Cloud Monitor OData and Citrix Analytics connectors rather than on-prem SQL/Windows logs. |
| Workspace app 2402+ | Client-side connection quality events correlate with VDA `BrokerAgent` logs when uberAgent is not deployed. |

**Not verified in this environment:** exact build numbers on customer sites; confirm with `Get-BrokerVersion` (on-prem) or Citrix Cloud tenant settings.

## Where the logs land

| Component | Typical origin | Notes |
|-----------|----------------|-------|
| Delivery Controller | Windows `Application` / custom `Citrix*` channels | Brokering, registration, configuration changes. |
| VDA (Session Host) | `C:\Program Files\Citrix\ICA Services\Logs\` (`BrokerAgent.log`, `CtxHook.log`) and Windows Event Log | Session connect/disconnect, profile hooks. |
| Director / Monitor DB | SQL Server tables polled via TA or OData | Historical session and failure records (retention capped in Director UI). |
| StoreFront | IIS W3C logs under `C:\inetpub\logs\LogFiles\W3SVC*` | Authentication and resource enumeration funnel. |
| Citrix Cloud Monitor | HTTPS OData `https://api-*.cloud.com/monitorodata/v2/` | JSON documents for sessions, failures, machine metrics. |
| Splunk Add-on for Citrix (2757) file inputs | Operator-defined paths on Controller or Director | Catalogue examples monitor `/var/log/citrix/*.log` on Linux-style paths or Windows Citrix log folders with `sourcetype=citrix:session`. |

**Gated:** Citrix Cloud API credentials and tenant-specific base URLs require customer subscription; not exercised here.

## Getting it into Splunk

- **Add-ons:** Splunk Add-on for Citrix (Splunkbase 2757) for file and modular inputs; Citrix Analytics Add-on for Splunk (6280) for cloud risk indicators; uberAgent UXM (1448) for per-session HDX KPIs; Splunk Add-on for Microsoft Windows (742) for Controllers and VDAs; Splunk Connect for Syslog for NetScaler AAA in front of Citrix.
- **Indexes:** Catalogue commonly uses `index=citrix`; NetScaler edge often `index=netscaler`.
- **Sourcetypes (catalogue-facing):** `citrix:session`, `citrix:monitor:odata`, `citrix:director:session`, `citrix:storefront:iis`, `citrix:license:checkout`, `WinEventLog:Citrix` (when Windows channels are named explicitly). **Assumption (not read from local add-on):** field names such as `UserName`, `PublishedApplication`, `client_ip`, `ConnectionState` appear on parsed `citrix:session` events in compliance UCs.
- **CIM:** Session and authentication joins often use raw fields; full CIM Application or Authentication tagging depends on customer knowledge objects — **not verified** here.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Session connect with `ConnectionState=Connected` | User ICA/HDX session established | Successful launch | Baseline per delivery group; correlate with StoreFront logon timestamp | Yes |
| Session disconnect / `ConnectionState=Disconnected` | Session ended | User logout, idle timeout, admin kill | Pair with connect for duration; HIPAA session attestations | Yes |
| `PublishedApplication` access outside approved IP ranges (catalogue UC pattern) | BAA or vendor access from unexpected egress | VPN misconfiguration, compromised account | Enrich `client_ip` with lookup; alert on first-seen ASN | No for contracted ranges |
| Monitor OData `/Failures` entity | Failed brokering or launch | Capacity, GPO, profile, application fault | Pull `FailureReason` and phase metrics; compare to uberAgent logon duration | No |
| BrokerAgent `Registration` failures | VDA not registered to farm | Image drift, firewall, certificate | Check `LastHeartbeat` on controller; UC class machine-catalog health | No |
| License check-out denied | Insufficient licences | Over-subscribed pool or stale reservations | Trend `citrix:license:checkout`; finance capacity | No |
| StoreFront HTTP 401/403 spike | Auth funnel breakage | SAML/Okta cert expiry, FAS misconfig | Join `citrix:storefront:iis` with IdP logs (`okta:systemlog`, `azure:aad:signin`) | No |
| Citrix Analytics risk indicator (high) | Cloud-scored session anomaly | Impossible travel, excessive clipboard | Route to ES notable; requires CAS connector | Context-dependent |
| HDX adaptive transport fallback to TCP | UDP/EDT blocked | Firewall path, Wi‑Fi QoS | Network path analysis; EDT blocked is user-visible slowness | Warning |

## Pitfalls

1. **Director retention vs Splunk:** Searching only Director misses sessions older than the Director window; land OData or uberAgent into Splunk for compliance windows.
2. **Sourcetype mismatch:** Compliance searches use `citrix:session` while file monitors without TA props yield learned sourcetypes — normalize inputs.
3. **DaaS vs on-prem:** OData endpoints and credentials differ; do not copy on-prem SQL polling stanzas to cloud tenants.
4. **Published app name quoting:** Application names embed spaces and vendor strings; SPL must escape quotes in `PublishedApplication`.
5. **NetScaler vs session host:** Client IP on `citrix:session` may reflect Gateway SNAT; use NetScaler syslog for true edge IP when needed.
6. **PII volume:** Session logs carry usernames and client IPs; restrict index ACLs for HIPAA environments.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.citrix.com/en-us/citrix-virtual-apps-desktops/ | Citrix Virtual Apps and Desktops documentation | 2402 LTSR (nav shell) | 2026-12-19 | Vendor documentation |
| https://developer-docs.citrix.com/en-us/citrix-daas-service-apis/citrix-daas-api/overview.html | Citrix DaaS / Monitor API overview | Current (page shell) | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/2757 | Splunk Add-on for Citrix | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/6280 | Citrix Analytics Add-on for Splunk | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/1448 | uberAgent UXM for Splunk | Splunkbase listing | 2026-12-19 | Vendor documentation |