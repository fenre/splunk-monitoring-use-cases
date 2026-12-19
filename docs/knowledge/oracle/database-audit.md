# Oracle Database — unified audit trail

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Database monitoring UCs on Oracle audit trails, listener logs, and Splunk Add-on for Oracle Database (`Splunk_TA_oracle`, Splunkbase **1910**).

## What it is

**Oracle Database** records security and compliance activity through **Unified Auditing** (preferred in 12c+) and legacy audit trails. Records capture database user, SQL action, object, client identifier, and outcome. Splunk collects unified audit **UNIFIED_AUDIT_TRAIL** views, operating-system audit files, alert logs, and trace files via the Oracle TA and optionally **DB Connect**.

## Versions that matter

| Feature | Why it matters |
|---------|----------------|
| Oracle 19c / 21c | Unified Auditing default; predefined policies |
| Unified vs mixed mode | Legacy `AUD$` tables vs `UNIFIED_AUDIT_TRAIL` — wrong path = empty searches |
| Splunk TA **1910** | File monitors + JDBC via DB Connect for inventory |

## Where the logs land

| Source | Location | Notes |
|--------|----------|-------|
| Unified audit | `GV$UNIFIED_AUDIT_TRAIL` / XML/OS files in `audit_file_dest` | Policy-dependent |
| Traditional audit | `$ORACLE_BASE/admin/.../adump` | Older estates |
| **alert.log** | `diag/rdbms/*/*/trace/alert_*.log` | Instance errors |
| **listener.log** | `network/log/listener.log` | Connection attempts |

Splunk sourcetypes include `oracle:audit`, `oracle:alert`, `oracle:listener` — **assumption** from TA.

## Important events and records

| EVENT / action / text | Typical fields | Meaning | Common causes | What to do | Normal? |
|-----------------------|----------------|---------|---------------|------------|---------|
| **LOGON** success | `DBUSERNAME`, `CLIENT_PROGRAM_NAME`, `AUTHENTICATION_TYPE` | Session opened | App/user login | Baseline accounts | Yes |
| **LOGON FAILED** | `RETURN_CODE`, `DBUSERNAME` | Auth failure | Wrong password, scan | Lockout correlation | No at scale |
| **ALTER USER** | `SQL_TEXT`, `OBJECT_SCHEMA` | Account modification | DBA change | Privilege review | Context-dependent |
| **GRANT** / **REVOKE** | `SQL_TEXT`, object names | Permission change | Role deployment | SOX evidence | Context-dependent |
| **SELECT on sensitive table** (fine-grained) | FGA policy columns | Row/column access | App query | Requires FGA/Unified policy | Context-dependent |
| **CREATE SESSION** denied | `RETURN_CODE` | Policy block | Least privilege | Expected on hardened DB | Context-dependent |
| **listener: TNS-12514** / refused connection | listener log line | Bad service name | Misconfig or scan | Perimeter noise | Context-dependent |
| **ORA-00600** in alert.log | `message_text` | Internal error | Bug, corruption | DBA pager — not audit per se | No |

`RETURN_CODE` non-zero indicates failure; map codes with Oracle documentation.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_oracle` (Splunkbase **1910**) on forwarder with DB host filesystem access or DB Connect on supported platform.
- **Paths:** Configure monitors under `Splunk_TA_oracle/local/inputs.conf` for audit/alert/listener paths documented by Splunk (**no copy** here).
- **Indexes:** `index=db`, `index=oracle`.
- **CIM:** Databases datamodel when TA knowledge applied.

## Pitfalls

1. **Unified auditing disabled:** Only legacy files — SPL referencing unified fields empty.
2. **Audit table growth:** OS file rotation required; monitor disk on DB host.
3. **Multitenant (PDB):** Audit scope is PDB-specific — wrong SID misses events.
4. **Sensitive SQL in `SQL_TEXT`:** Mask before broad analyst access.
5. **DB Connect polling lag:** Not substitute for real-time file tail on audit files.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.oracle.com/en/database/oracle/oracle-database/19/dbseg/configuring-audit-policies.html | Configuring audit policies | Oracle 19c | 2026-12-19 | Vendor documentation |
| https://docs.oracle.com/en/database/oracle/oracle-database/19/dbseg/introduction-to-auditing.html | Introduction to auditing | Oracle 19c | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/1910 | Splunk Add-on for Oracle Database | Splunkbase listing | 2026-12-19 | Vendor documentation |