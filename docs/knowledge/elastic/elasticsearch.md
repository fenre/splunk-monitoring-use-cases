# Elasticsearch cluster audit and server logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Observability stack UCs on `elasticsearch`, audit events, SIEM on Elastic.

## What it is

Elasticsearch logs node operations, slowlogs, and optional security audit events as JSON or text under `/var/log/elasticsearch/`.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| 8.15 LTS track | Security audit logging stable. |
| 8.16+ | ES|QL and logging tweaks. |

**Not verified in this environment.**

## Where the logs land

| JSON log4j2 | `/var/log/elasticsearch/<cluster>.log` | Package install default |
| audit log | Enabled via `xpack.security.audit.enabled` | Separate file or index |

## Getting it into Splunk

- HEC from Elastic Agent or file monitor with JSON sourcetype.
- `index=elastic` sourcetype `elasticsearch:audit`, `elasticsearch:server`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| cluster state change | Master elected | Node fault | Cluster health | Context-dependent |
| authentication_failed | Bad cred | Attack or misconfig | SOC | No |
| access_granted | API access | Automation | Baseline | Yes |
| shard failed | Unassigned shard | Disk | Capacity | No |
| slowlog | Slow query | Heavy search | Performance | Warning |
| circuit_breaking_exception | Memory limit | Heavy agg | Tune queries | No |

## Pitfalls

1. Indexing Elasticsearch logs back into same cluster risks loops.
2. Audit volume with `events=include` flags.
3. Cloud ID deployments use different paths.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.elastic.co/guide/en/elasticsearch/reference/current/enable-audit-logging.html | Audit logging | 8.x | 2026-12-19 | Vendor documentation |
