# MongoDB database audit logging

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** NoSQL UCs on `mongodb:audit`, auth failures, schema access.

## What it is

MongoDB Enterprise and Atlas provide audit log events for authentication, authorization, and CRUD operations.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| MongoDB 7.0 | Audit filter DSL stable. |
| Atlas | Audit log via API download to SIEM. |

**Not verified in this environment.**

## Where the logs land

| Enterprise file audit | JSON lines path configured in `auditLog.path` | UF monitor |
| Atlas API | `/logs` download | Modular input |

## Getting it into Splunk

- HEC or file monitor; sourcetype `mongodb:audit` JSON.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| authenticate | Login attempt | App user | Baseline | Yes |
| authCheck failure | Unauthorized operation | Over-privileged app user | SoD | No |
| createCollection | Schema change | Deployment | Change mgmt | Rare |
| dropDatabase | Destructive op | Admin mistake | Critical alert | No |
| clientMetadata | Driver connect | App version | Inventory | Yes |
| slow query log | Profiler (separate from audit) | Missing index | Performance | Warning |

## Pitfalls

1. Atlas audit lag and API quotas.
2. Verbose audit fills indexes — use filters.
3. Sharded cluster audits per mongos.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.mongodb.com/docs/manual/core/auditing/ | MongoDB auditing | 7.0 | 2026-12-19 | Vendor documentation |
