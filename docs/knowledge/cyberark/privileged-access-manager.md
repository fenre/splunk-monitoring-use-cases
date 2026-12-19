# CyberArk Privileged Access Manager (Vault, PSM, PTA)

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** NIS2 and supply-chain UCs on `index=pam` with `sourcetype=cyberark:session` and `cyberark:pta`; Splunk Add-on for CyberArk (Splunkbase 2891).

## What it is

CyberArk Privileged Access Manager secures credentials in the Vault, brokers privileged sessions through Privileged Session Manager (PSM), and detects risky activity with Privileged Threat Analytics (PTA). Audit and session detail feed Splunk for join with Windows, cloud IdP, and vulnerability indexes.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| PAM 12.x | Current long-running on-prem wave; syslog and CEF export field sets stable for `cyberark:session`. |
| PAM 13.x / SaaS | Cloud connector and REST-based telemetry patterns; confirm which export path is licensed. |
| PTA 14+ | Risk events map to `cyberark:pta` sourcetype in catalogue searches. |

**Not verified in this environment:** customer Vault patch level; confirm in CyberArk PVWA **About**.

## Where the logs land

| Source | Typical path / channel | Notes |
|--------|------------------------|-------|
| Vault audit | Windows Event Log **Cyber-Ark Audit** or exported XML/CEF | Safe access, retrieve password, failed policy. |
| PSM | Session recordings plus session metadata files | Splunk TA often polls Vault/PSM APIs or receives syslog CEF. |
| PTA | PTA management server syslog | Threat analytics alerts with `reason` and `safe` fields in catalogue SPL. |
| Outbound to SIEM | UDP/TCP syslog or Splunk HTTP Event Collector (customer choice) | Target `index=pam` in compliance UCs. |

**Gated:** CyberArk customer portal documentation for exact CEF keys requires login; field names below follow catalogue usage and Splunkbase listing — **not verified** against a live Vault export in this session.

## Getting it into Splunk

- **Add-on:** Splunk Add-on for CyberArk (Splunkbase 2891) on Heavy Forwarder or Search Head with modular inputs to Vault/PSM/PTA APIs and/or syslog receiver.
- **Indexes:** `index=pam` (catalogue convention).
- **Sourcetypes:** `cyberark:session`, `cyberark:pta`, occasionally `cyberark:audit` in community examples. Catalogue correlates `user`, `target_host`, `safe`, `reason`, `session_id`.
- **CIM:** Privileged Access data model mapping is TA-dependent; many UCs parse `_raw` or named fields directly — **not verified** for CIM acceleration.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Successful session start on `target_host` | Privileged access exercised | Approved break-glass or routine admin | Baseline per safe; join with change tickets | Yes when approved |
| Session with `reason` outside PAM policy (catalogue UC) | Policy exception or recording gap | Misconfigured connection component, bypass script | Alert when `count>10` per user/safe pattern in UC-22.2.52 | No |
| Vault `Retrieve password` failure | Credential checkout denied | Wrong safe ACL, expired account | Investigate requesting identity and safe membership | No |
| PTA high-risk score event | Anomaly detection fired | Credential theft pattern, unusual safe | Route to ES; contains PTA `reason` text | No |
| Dual-control / approval workflow timeout | Ticket not approved in window | Process drift | Operations metric, not security-critical alone | Warning |
| PSM recording upload failure | Session not recorded | Storage full, network | Compliance gap; pair with disk monitoring | No |
| `CPM` password change failure | Automatic rotation failed | Remote system unreachable | Join with vuln/patch indexes on `target_host` | No |
| After-hours session (catalogue time logic) | Access outside maintenance window | On-call work or policy breach | Enrich with `nis2_scada_maintenance_windows` lookup | Context-dependent |

## Pitfalls

1. **API vs syslog:** Modular inputs and syslog exports expose different fields; searches written for `cyberark:session` may be empty if only CEF syslog is enabled without TA parsing.
2. **Clock skew:** Vault and Splunk must agree on time for join with `WinEventLog:Security` EventCode 4624.
3. **Safe name case:** Safe identifiers are case-sensitive in SPL filters.
4. **Terminated user joins:** HR feed latency creates false positives when Okta still shows login but CyberArk session is IT cleanup — correlate `index=hr`.
5. **PSM vs SSH proxy:** Session metadata sourcetype differs from raw Linux `linux_secure` on jump hosts; do not duplicate-count as two privileged sessions.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.cyberark.com/ | CyberArk documentation portal | Current (portal shell) | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/2891 | Splunk Add-on for CyberArk | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://docs.splunk.com/Documentation/CIM/latest/User/PrivilegedAccess | CIM Privileged Access | Splunk latest (page shell) | 2026-12-19 | Vendor documentation |