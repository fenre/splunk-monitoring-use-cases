# Google Cloud Platform — Cloud Audit Logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** GCP UCs on `google:gcp:audit`, Admin Activity, IAM changes, and Splunk Add-on for Google Cloud Platform (`Splunk_TA_google-cloudplatform`, Splunkbase **3088**).

## What it is

**Cloud Audit Logs** record who did what, where, and when across Google Cloud resources. Entries are structured **LogEntry** objects with `protoPayload` containing an **AuditLog** message (`@type=type.googleapis.com/google.cloud.audit.AuditLog`). Splunk ingests via Pub/Sub, GCS exports, or the GCP TA’s polling inputs.

## Versions that matter

| Log class | Why it matters |
|-----------|----------------|
| Admin Activity | Always on; configuration changes |
| Data Access | Off by default (except BigQuery quirks); high volume |
| System Event | Google-managed changes (MIG autoscale, etc.) |
| Policy Denied | VPC SC / org policy blocks |

## Where the logs land

| Log name suffix | Bucket | Notes |
|-----------------|--------|-------|
| `cloudaudit.googleapis.com%2Factivity` | `_Required` / routed sinks | Admin Activity |
| `cloudaudit.googleapis.com%2Fdata_access` | `_Default` (if enabled) | Reads of user data |
| `cloudaudit.googleapis.com%2Fsystem_event` | `_Required` | System-driven mutations |
| `cloudaudit.googleapis.com%2Fpolicy` | `_Default` | Policy denied |

Export to **Pub/Sub** → Splunk HEC or TA; or **Logging sink** to GCS for `Splunk_TA_google-cloudplatform`.

Splunk sourcetype often `google:gcp:pubsub:audit` or `google:gcp:audit` depending on input — **validate** locally.

## Important events and fields

| Signal | protoPayload / fields | Meaning | Common causes | What to do | Normal? |
|--------|------------------------|---------|---------------|------------|---------|
| **setIamPolicy** | `methodName`, `resourceName`, `authenticationInfo.principalEmail` | IAM binding change | Admin role grant | Privilege tracking | Context-dependent |
| **compute.instances.insert** | `serviceName=compute.googleapis.com` | VM created | Autoscaling, dev | Unauthorized project | Context-dependent |
| **storage.objects.get** | Data Access log | Object read | App access | Requires Data Access enablement | Context-dependent |
| **Policy denied** | `status.code=7`, policy type | VPC-SC / org deny | Exfil attempt | High severity | No |
| **google.monitoring.alert** (related) | Not audit — often correlated | Alert policy | SRE | Cross-index joins | Yes |
| **serviceAccount** keys | `methodName` key create/delete | SA credential change | CI/CD | Compromise signal | Context-dependent |
| **Caller IP** | `requestMetadata.callerIp` | Source IP | User or GCE NAT | Redacted to `private` for Google-internal | N/A |
| **MCP / new services** | `SERVICE.googleapis.com/mcp` | AI MCP audit | Emerging controls | Enable in IAM AuditConfig — per Google docs | Context-dependent |

`principalEmail` may be redacted on some failed read operations.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_google-cloudplatform` (Splunkbase **3088**).
- **Inputs:** Stackdriver/Pub/Sub modular inputs under `Splunk_TA_google-cloudplatform/local/` per Splunk GCP add-on guide (**no stanza copy** here).
- **Indexes:** `index=gcp` or `index=google` in catalogue examples.
- **CIM:** Change and Authentication when TA tags applied.

## Pitfalls

1. **Data Access off:** S3/GCS read UCs return empty though Admin Activity works.
2. **Sink routing:** Org-level sinks required for multi-project coverage.
3. **principalEmail redaction:** Failed reads may hide identity — do not require email for all detections.
4. **Log volume:** Data Access on busy GCS buckets is costly.
5. **Splunk `_time` vs `timestamp`:** Use Cloud Logging `timestamp` field in SPL.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://cloud.google.com/logging/docs/audit | Cloud Audit Logs overview | Updated 2026-12-18 | 2026-12-19 | Vendor documentation |
| https://cloud.google.com/logging/docs/audit/understanding-audit-logs | Understanding audit logs | Current | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/3088 | Splunk Add-on for Google Cloud Platform | Splunkbase listing | 2026-12-19 | Vendor documentation |