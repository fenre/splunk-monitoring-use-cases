# ServiceNow ITSM — audit, tickets, and CMDB pulls

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** UCs on `snow:incident`, `snow:problem`, `snow:cmdb_*`, GRC tables, and Splunk Add-on for ServiceNow (`Splunk_TA_snow`, Splunkbase **1928**).

## What it is

**ServiceNow** stores ITSM records (incidents, changes, problems), CMDB CIs, and platform **audit history** in cloud database tables. Splunk typically ingests **table snapshots** via REST modular inputs (not raw MySQL), producing epoch-stamped rows with `sourcetype=snow:<table_name>`. Native **sys_audit** and **syslog** tables support compliance exports and optional Log Export Service (LES) streaming — parallel to Splunk polling.

## Versions that matter

| Surface | Why it matters |
|---------|----------------|
| Vancouver / Washington family instances | REST Table API v2; OAuth vs basic auth patterns. |
| Splunk Add-on for ServiceNow **1928** | Defines default sourcetype prefix `snow:` and input UI. |
| Log Export Service (LES) | Kafka/S3 export of `sys_audit` subsets — optional Splunk HEC target. |

**Not verified in this environment:** customer instance plugins (GRC, SecOps) altering table names.

## Where the logs land

| Table / stream | Splunk sourcetype (typical) | Content |
|----------------|----------------------------|---------|
| `incident` | `snow:incident` | Tickets — `number`, `state`, `priority`, `assignment_group` |
| `problem` | `snow:problem` | Problems — `category`, `state` |
| `cmdb_ci_server` | `snow:cmdb_ci_server` | Server CI — `name`, `classification`, `owner` |
| `sn_grc_policy` | `snow:sn_grc_policy` | GRC policy records |
| `sys_audit` | `snow:sys_audit` (if polled) | Field-level history — `tablename`, `fieldname`, `oldvalue`, `newvalue`, `documentkey` |
| `syslog` (Glide system log) | `snow:syslog` or MID export | Platform messages — `level`, `message`, `source` |

Polling interval (for example 300s) means Splunk `_time` reflects **pull time**, not always `sys_updated_on` — catalogue UCs often search on both.

## Important messages and record patterns

| Signal | Key fields | Meaning | Common causes | What to do | Normal? |
|--------|------------|---------|---------------|------------|---------|
| **Incident opened** | `state=1` (New), `caller_id`, `short_description` | New ticket | User outage report | ITSM metrics | Yes |
| **Incident resolved** | `state=6` / `7` (implementation-dependent) | Closure | Fix deployed | SLA reporting | Yes |
| **Problem record** | `number`, `state`, `category` | Root-cause tracking | CMMC/GRC evidence UCs | Filter `category` literals in SPL | Context-dependent |
| **CMDB CI update** | `sys_updated_on`, `classification`, `u_*` custom fields | Asset metadata change | Discovery, manual edit | UC-22.20.1 CUI marking checks | Context-dependent |
| **sys_audit row** | `fieldname`, `oldvalue`, `newvalue`, `user` | Field change audit | Admin or integration user | Privilege monitoring | Yes for changes |
| **Failed login (syslog)** | `message` contains authentication failure | Platform auth issue | Brute force, SSO misconfig | Correlate with IdP logs | No at scale |
| **Change request** | `snow:change_request` — `start_date`, `risk` | Approved change window | CAB process | Change correlation with firewall logs | Yes |
| **REST API error** (Splunk input logs) | `_internal` source from `Splunk_TA_snow` | Poll failure | ACL, rate limit | Fix service account ACL | No |

State numeric values **vary by instance** — verify with ServiceNow dictionary, do not hard-code globally.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_snow` (Splunkbase **1928**) on search head or heavy forwarder with outbound HTTPS to `https://<instance>.service-now.com`.
- **Inputs:** **Settings → Data Inputs → ServiceNow** service account; modular input stanzas live under `Splunk_TA_snow/local/inputs.conf` per Splunk docs (**no copy** here).
- **Indexes:** `index=itsm`, `index=cmdb`, `index=grc` per catalogue.
- **CIM:** Service and Change models when field aliases configured.

## Pitfalls

1. **Poll latency:** Near-real-time alerting requires webhooks/LES, not 5-minute REST poll.
2. **Duplicate CIs:** Each poll may re-index full row — use `dedup` on `sys_id` or summary indexing.
3. **Custom tables:** Sourcetype `snow:u_custom` only if input defined — UCs referencing undefined tables return empty.
4. **Time zone:** `sys_updated_on` strings vs Splunk `_time` skew audits.
5. **ACL scope:** Integration user must read every polled table.
6. **sys_audit volume:** Full audit poll is enormous — filter tables/fields at export.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://splunkbase.splunk.com/app/1928 | Splunk Add-on for ServiceNow | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://developer.servicenow.com/dev.do#!/reference/api/vancouver/rest/c_TableAPI | ServiceNow Table API | Vancouver API ref | 2026-12-19 | Vendor documentation |
| https://downloads.docs.servicenow.com/pdf/enus/servicenow-yokohama-release-notes-enus.pdf | ServiceNow release notes (LES / sys_audit export) | Yokohama PDF | 2026-12-19 | Vendor documentation |