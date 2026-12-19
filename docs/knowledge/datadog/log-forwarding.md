# Datadog log forwarding to Splunk

**Status:** partial — Few catalogue UCs with concrete Datadog sourcetypes.
**Catalogue tie-in:** Meta-monitoring when Datadog is primary observability and Splunk is SOAR/archive.

## What it is

Datadog Log Management can archive to S3 and forward via HTTP to external endpoints; catalogue references Datadog as data source keyword more than native sourcetype.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Log Management current | Archives and rehydration. |
| Observability Pipelines | Processing before forward. |

**Not verified in this environment.**

## Where the logs land

| Datadog Log Archives | S3/Azure/GCS objects | Rehydrate or UF ingest |
| Obs Pipelines destination | HTTP to Splunk HEC | Customer-configured |

## Getting it into Splunk

- HEC from Observability Pipelines; archives via UF on bucket.
- `index=datadog` sourcetype `datadog:json` — customer-defined.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| ERROR log line | Application error | Bug | APM correlation | Context-dependent |
| service:ssh login.failed | DD parsing rule | Attack | Cross-check with linux_secure | Varies |
| audit trail export | Datadog RBAC change | Admin | Governance | Rare |
| pipeline processor drop | Volume control | Sampling | Awareness | Yes |
| archive upload fail | S3 permissions | Cloud IAM | Ops | No |
| integration azure activity | Forwarded cloud log | Not native DD | Index routing | Yes |

## Pitfalls

1. Double billing Datadog plus Splunk ingest.
2. Schema differs from native agent sources.
3. Low catalogue overlap — mostly keyword match noise.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.datadoghq.com/logs/ | Datadog Logs documentation | Current | 2026-12-19 | Vendor documentation |
