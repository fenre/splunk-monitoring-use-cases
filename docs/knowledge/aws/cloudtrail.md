# AWS CloudTrail and API audit events

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Cloud and compliance UCs on `aws:cloudtrail`, `eventName`, IAM activity, and Splunk Add-on for AWS (`Splunk_TA_aws`, Splunkbase **1876**).

## What it is

**AWS CloudTrail** records account activity: management API calls, optional data events (S3 object/lambda/etc.), network activity events, and Insights anomalies. Events are JSON delivered to S3, CloudTrail Lake, or real-time channels (EventBridge/SNS) for ingestion into Splunk.

## Versions that matter

| Feature | Why it matters |
|---------|----------------|
| CloudTrail event version **1.09** | Current `userIdentity` and `tlsDetails` shapes in AWS docs. |
| Organization trail | Multi-account aggregation; `recipientAccountId` differs from caller account. |
| Splunk Add-on for AWS 7.x | Merged Security Lake capabilities; duplicate inputs if old Security Lake TA remains. |

## Where the logs land

| Destination | Notes |
|-------------|-------|
| S3 bucket (`AWSLogs/<account>/CloudTrail/…`) | Primary archival; polled by `Splunk_TA_aws` S3 input. |
| CloudTrail Lake | SQL-style queries; optional export to Splunk. |
| CloudWatch Logs (legacy integration) | Subscription filter to Lambda/HEC — **not verified** in catalogue defaults. |

Splunk sourcetype is commonly `aws:cloudtrail` with fields `eventName`, `eventSource`, `awsRegion`, `userIdentity.*`, `sourceIPAddress`, `errorCode`.

## Important events

| eventName / pattern | eventType | Meaning | Common causes | What to do | Normal? |
|---------------------|-----------|---------|---------------|------------|---------|
| **ConsoleLogin** | Management (non-API) | Human console sign-in | Admin portal access | MFA correlation via `userIdentity.sessionContext` | Yes |
| **StartLogging** | Management API | Trail logging enabled | Security team change | Config baseline | Rare |
| **StopLogging** | Management API | Trail disabled | Misconfig or attack | High-severity alert | No |
| **CreateTrail** / **DeleteTrail** | Management | Trail lifecycle | New org onboarding / tampering | Audit immutability | Context-dependent |
| **AssumeRole** | Management | STS role assumption | Cross-account access | Watch `userIdentity.arn` chains | Yes in automation |
| **AttachUserPolicy** / **PutUserPolicy** | Management | IAM privilege change | Admin or compromise | Privilege tracking | Context-dependent |
| **RunInstances** | Management | EC2 launch | Workload scaling | Unauthorized region/instance type | Context-dependent |
| **GetObject** (data event) | Data (if enabled) | S3 object read | App access | Requires data event collection — often off by default | Context-dependent |
| **errorCode** present | Any | Failed API | Access denied, throttling | Distinguish `AccessDenied` vs `UnauthorizedOperation` | Context-dependent |

`readOnly: true` on management events helps filter mutating API calls.

## Getting it into Splunk

- **Add-on:** `Splunk_TA_aws` (Splunkbase **1876**) — configure **CloudTrail** S3 buckets via TA modular inputs or Splunk **Data Manager** on Cloud.
- **App path:** `Splunk_TA_aws/` on heavy forwarder or ingest node; inputs under TA `local/` per Splunk AWS add-on admin guide (**no stanza copy** here).
- **Indexes:** `index=aws` or `index=cloudtrail` in catalogue SPL.
- **CIM:** Change and Authentication models for IAM/console activity when TA tags applied.

## Pitfalls

1. **Single-region trail:** API activity in non-trail regions absent from searches.
2. **Data events cost/volume:** S3 data events explode ingest — enable narrowly.
3. **Clock skew:** `eventTime` vs S3 `Signature` delay — use `eventTime` for analytics.
4. **Organization trail lag:** Consolidated delivery adds minutes.
5. **Duplicate ingestion:** Same bucket via Data Manager and legacy S3 input doubles events.
6. **Field case:** Some older UCs use `EventName` vs `eventName` — normalize with `rename`.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-event-reference.html | Understanding CloudTrail events | Current | 2026-12-19 | Vendor documentation |
| https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-examples.html | CloudTrail log file examples | Current | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/1876 | Splunk Add-on for AWS | Splunkbase listing | 2026-12-19 | Vendor documentation |