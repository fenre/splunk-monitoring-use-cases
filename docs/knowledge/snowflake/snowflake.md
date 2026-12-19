# Snowflake login and query audit

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Data platform UCs on `snowflake:login_history`, `snowflake:query_history`.

## What it is

Snowflake provides account_usage views and access history for SQL and login events, ingested via Splunk DB Connect or Snowflake add-on.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Enterprise Edition | Access History and Account Usage. |
| Business Critical | Tri-Secret and enhanced audit. |

**Not verified in this environment.**

## Where the logs land

| Snowflake internal tables | `SNOWFLAKE.ACCOUNT_USAGE.LOGIN_HISTORY`, `QUERY_HISTORY` | API/SQL export only |
| Snowpipe / streams | Not audit — separate monitoring |

## Getting it into Splunk

- Splunk Add-on for Snowflake (Splunkbase) modular inputs.
- `index=snowflake` sourcetypes `snowflake:login_history`, `snowflake:query_history`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| LOGIN_SUCCESS | User logged in | SSO user | Baseline | Yes |
| LOGIN_FAILED | Auth failed | Wrong password | Brute force | No |
| QUERY_TAG warehouse | Compute usage | ETL job | Cost governance | Yes |
| COPY INTO | Data load | Pipeline | Data ops | Yes |
| GRANT | Privilege change | Admin | SoD | Rare |
| DATA_EXFIL large result | Heavy download | Analyst query | DLP review | Context-dependent |

## Pitfalls

1. Latency up to 45 minutes on ACCOUNT_USAGE views.
2. Time zones UTC only.
3. Credit cost of frequent polling.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.snowflake.com/en/sql-reference/account-usage | Account Usage views | Current | 2026-12-19 | Vendor documentation |
