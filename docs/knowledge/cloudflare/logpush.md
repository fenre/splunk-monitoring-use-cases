# Cloudflare Logpush HTTP and object storage logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Edge security UCs on `cloudflare:http`, `cloudflare:firewall`.

## What it is

Cloudflare Logpush streams HTTP, firewall, and DNS logs to S3, GCS, or HTTPS endpoints for SIEM ingestion.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Logpush current | HTTP destination with Splunk HEC documented. |
| WAF managed rules | Fields in `WAFAttackScore` family. |

**Not verified in this environment.**

## Where the logs land

| Logpush HTTP destination | Splunk HEC or intermediate worker | Cloud-only generation |
| S3 archive | Periodic batch files | UF monitor optional |

## Getting it into Splunk

- HEC with Logpush JSON array batches; sourcetype `cloudflare:http`, `cloudflare:firewall`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| block action firewall | Request blocked | WAF rule | Tune rule | Context-dependent |
| challenge issued | Bot fight mode | Automated traffic | Review false positives | Warning |
| 502 origin error | Origin down | App outage | Correlate origin logs | No |
| SSL handshake fail | Cert issue | Customer cert | Cert ops | No |
| rate limit exceeded | Threshold hit | Attack or flash sale | Capacity | Context-dependent |
| DNS query log | Resolver query | DNS analytics | Privacy review | Yes |

## Pitfalls

1. Logpush field sets are job-specific — align schema version.
2. HTTP destination payload size limits.
3. Worker in path adds latency.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://developers.cloudflare.com/logs/logpush/ | Logpush documentation | Current | 2026-12-19 | Vendor documentation |
