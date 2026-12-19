# PostgreSQL server logging

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Database monitoring UCs on `postgresql:log`, slow queries, auth failures.

## What it is

PostgreSQL emits server log lines for connections, checkpoints, errors, and optional statement logging to stderr or csvlog.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| PostgreSQL 15 | `log_line_prefix` and `csvlog` stable. |
| PostgreSQL 16–17 | Improved logging of vacuum and I/O timing fields. |

**Not verified in this environment.**

## Where the logs land

| `log_destination` | stderr → often captured in `/var/log/postgresql/*.log` on Linux | Package path varies |
| csvlog | Directory of CSV files | Splunk JSON/CSV parsing |

## Getting it into Splunk

- Splunk DB Connect or Splunk Add-on for PostgreSQL (community) or UF file monitor.
- `index=database` sourcetype `postgresql:log`.
- Fields: `USER`, `DATABASE`, `DETAIL`, `LOG` line prefix tokens when configured.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| connection authorized | Login success | Application pool | Baseline | Yes |
| password authentication failed | Login rejected | Wrong password or attack | Alert on brute force | No at scale |
| duration: ... statement: | Slow query logged | Missing index | Performance UC | Warning |
| PANIC | Server crash | Disk full, corruption | Immediate outage | No |
| checkpoint complete | Checkpoint finished | Normal DB operation | Capacity | Yes |
| deadlock detected | Transaction deadlock | App logic | Dev escalation | Warning |

## Pitfalls

1. `log_statement=all` generates huge volume — scope to dev only.
2. PGAudit extension changes line format — update knowledge objects.
3. Cloud RDS exports to CloudWatch — different path than on-prem file.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.postgresql.org/docs/current/runtime-config-logging.html | PostgreSQL logging configuration | Current | 2026-12-19 | Vendor documentation |
