# Cisco Secure Firewall ASA — VPN and management syslog

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Firewall and VPN UCs using `cisco:asa`, macro `` `cisco_asa` ``, `message_id`, and ESCU Cisco ASA detections (UC-10.1.x series).

## What it is

Cisco ASA (now **Cisco Secure Firewall ASA**) emits structured **syslog** messages for administrative CLI, AAA, VPN (IPsec, clientless SSL, AnyConnect/SVC), and traffic events. Each line includes a numeric **message ID** (for example `722022`) that catalogue searches treat as `message_id` after the Splunk Add-on for Cisco ASA parses the `%ASA-severity-ID` header.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ASA 9.x / Secure Firewall ASA 9.20+ | Current syslog encyclopedia and Splunk TA 5.2+ field mappings (Splunkbase notes ASA 9.20(2)). |
| FTD managed by FMC | Some VPN syslog IDs differ or export via FMC syslog policy — **not verified** in this lab. |
| Splunk Add-on for Cisco ASA (`Splunk_TA_cisco-asa`, app **1620**) | Supplies `cisco:asa` sourcetype and `message_id` extraction. |

## Where the logs land

| Path | Notes |
|------|-------|
| Syslog to SIEM (`logging host …`) | UDP/TCP/TLS to Splunk UF, SC4S, or syslog-ng. |
| ASDM / `show logging` | Local buffer only unless forwarded. |
| FMC event viewer (FTD) | Parallel path for FTD-managed devices — confirm export to Splunk separately. |

Typical raw shape:

```text
%ASA-6-722022: Group <tunnel-group> User <user> IP <x.x.x.x> TCP SVC connection established without compression
```

## Important messages (VPN and access)

| message_id | Text / pattern | Meaning | Common causes | What to do | Normal? |
|------------|----------------|---------|---------------|------------|---------|
| **722022** | `SVC connection established` | AnyConnect / SSL VPN client tunnel leg established | User VPN login | Pair with 722023 for session length; correlate with `113039`/`113019` if enabled for session DB detail | Yes on VPN use |
| **722023** | `SVC connection terminated` | AnyConnect tunnel leg torn down | Logout, idle timeout, network loss | High volume per user; not always equal to full VPN logout — see Cisco community notes | Yes |
| **722055** | AnyConnect user login success (newer families) | Successful AnyConnect authentication | Valid credentials + profile | Preferred high-signal login ID where supported — **not verified** on every firmware | Yes |
| **722020** | `No address available for SVC connection` | VPN login failed — pool exhausted | Full VPN IP pool | Capacity alerting | No |
| **113005** | AAA authentication successful | User passed AAA (VPN or admin) | Valid login | Use for auth success when 722xxx noisy | Yes |
| **113006** | AAA authentication failed | Failed VPN or admin auth | Bad password, lockout | Brute-force detection; pair with **113018** lockout messages | No at scale |
| **113019** | AAA user authentication succeeded (session type details) | Session accounting granularity | VPN/admin session start | Catalogue VPN session correlation — **assumption** from ESCU patterns | Yes |
| **113039** | VPN session type / duration reporting | Session teardown metadata | VPN disconnect | Useful for session duration when tuned | Yes |
| **113006** / **113026** | User locked out / rate limited | Repeated AAA failures | Credential attack | Same class as **113018** user lockout (`rex` patterns in UCs) | No |
| **302013** / **302014** | Built / Teardown TCP connection | Firewall flow setup/teardown | Allowed traffic | Volume-drop health UCs (UC-10.1.8) | Yes |
| **111008** / **111010** | CLI `configure` / command executed | Admin command audit | Change windows, misuse | Config tampering UCs filter `command=` | Context-dependent |

Splunk TA maps many IDs to fields `user`, `src_ip`, `group`, `command`, `action`, `dest` — **assumption** from catalogue macros without local props inspection.

## Getting it into Splunk

- **Add-on:** Splunk Add-on for Cisco ASA — `Splunk_TA_cisco-asa` (Splunkbase **1620**).
- **Inputs:** Syslog input on forwarder or **Splunk Connect for Syslog** (SC4S) with Cisco ASA source; index often `firewall` or `cisco` in catalogue examples.
- **Sourcetype:** `cisco:asa` (primary); some estates use `cisco:ftd:syslog` for FTD — different parser.
- **Tags:** Macro `` `cisco_asa` `` and tag `cisco_asa` gate catalogue content searches.
- **CIM:** Network Traffic and Authentication mappings from TA — validate after upgrade.

## Pitfalls

1. **722022/722023 churn:** Multiple tunnel legs per session inflate counts; management explanations often cite legs vs sessions (Cisco Community threads — **not re-tested** here).
2. **Missing `message_id`:** If only raw syslog is indexed without TA, searches on `message_id IN (722022,722023)` return nothing.
3. **Severity filtering:** ASA `logging trap` level drops lower-severity VPN noise — or accidentally drops auth failures.
4. **Clock skew:** VPN correlation with Windows 4624 requires NTP-aligned `_time`.
5. **IPsec vs AnyConnect:** IPsec uses different message families (for example 716xxx clientless legacy) — do not assume one ID set covers all VPN modes.
6. **Duplicate ingestion:** ASA to both UF and SC4S doubles events.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.cisco.com/c/en/us/td/docs/security/asa/syslog/asa-syslog/syslog-messages-722001-to-776020.html | ASA syslog 722001–776020 (722022, 722023) | Updated 2026-11-26 | 2026-12-19 | Vendor documentation |
| https://community.cisco.com/t5/vpn/722022-722023-messages/td-p/4276200 | Cisco Community — 722022/722023 meaning | 2021 thread | 2026-12-19 | Vendor community |
| https://splunkbase.splunk.com/app/1620 | Splunk Add-on for Cisco ASA | Splunkbase listing | 2026-12-19 | Vendor documentation |