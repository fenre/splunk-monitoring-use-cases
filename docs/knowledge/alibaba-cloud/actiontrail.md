# Alibaba Cloud ActionTrail audit events

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Cloud control plane UCs on `alibaba:actiontrail`, RAM, OSS access.

## What it is

ActionTrail records Alibaba Cloud API management events delivered to OSS, SLS Log Service, or SIEM partners.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ActionTrail current | Multi-region trail support. |
| SLS logstore | Real-time delivery to Log Service. |

**Not verified in this environment.**

## Where the logs land

| Trail to OSS | Bucket objects JSON | UF or Lambda forward to HEC |
| Trail to SLS | Log Service store | Alibaba TA or HEC bridge |

## Getting it into Splunk

- Splunk Add-on for Alibaba Cloud (Splunkbase) or custom SLS consumer.
- `index=alibaba` sourcetype `alibaba:actiontrail`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| ConsoleSignin | Console login | Operator | Cloud IAM review | Yes |
| AssumeRole | STS role | Automation | SoD | Context-dependent |
| CreateAccessKey | Key minted | Service account | Critical IAM | Rare |
| DeleteBucket | OSS delete | Admin mistake | Data loss | No |
| AuthorizeSecurityGroup | SG rule open | Misconfig | CSPM | No |
| OperationDenied | Policy deny | Wrong role | Troubleshoot IAM | Warning |

## Pitfalls

1. Trail delivery lag to OSS.
2. Cross-account delivery policy complexity.
3. Region-specific endpoints.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.alibabacloud.com/help/en/actiontrail | ActionTrail documentation | Current | 2026-12-19 | Vendor documentation |
