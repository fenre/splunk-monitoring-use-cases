# ISC BIND named DNS logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** DNS availability and threat UCs on `named`, `bind`, query errors.

## What it is

BIND 9 named logs to syslog or files depending on `logging` channel configuration in named.conf.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| BIND 9.18 | Stable branch supported by ISC. |
| BIND 9.20 | Current feature branch. |

**Not verified in this environment.**

## Where the logs land

| `logging` channel to file | `/var/log/named/query.log` etc. | Operator-defined |
| Syslog channel | local0/local1 facility | SC4S ingestion |

## Getting it into Splunk

- UF file monitor or syslog; sourcetype `bind:dns` or `named`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| client @ | Query logged | Resolver traffic | Volume baseline | Yes |
| REFUSED | Query denied | ACL | Investigate if external | Context-dependent |
| SERVFAIL | Server failure | Upstream or config | Outage | No |
| zone transfer | IXFR/AXFR | Secondaries | Unauthorized if external | Context-dependent |
| DNSSEC validation failure | Bogus response | Attack or misconfig | DNSSEC ops | No |
| rate limit drop | Response rate limiting | Amplification attack | DDoS defense | Warning |

## Pitfalls

1. Query logging volume.
2. Chroot paths change file locations.
3. Different channel configs per view.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://bind9.readthedocs.io/en/latest/reference.html#logging-statement | BIND logging | 9 | 2026-12-19 | Vendor documentation |
