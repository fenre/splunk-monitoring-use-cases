# Akamai CDN and security event SIEM feed

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** CDN/WAF UCs on `akamai:cdn`, bot management, WAF rules.

## What it is

Akamai exposes security, performance, and configuration events through SIEM Integration (JSON) to HTTPS collectors including Splunk HEC.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Control Center current | SIEM Integration 2.0 JSON batches. |
| App & API Protect | WAF events in same feed when licensed. |

**Not verified in this environment.**

## Where the logs land

| Akamai SIEM Integration | HTTPS POST to customer endpoint | No local files on origin |
| DataStream 2 | Optional real-time logs parallel path |

## Getting it into Splunk

- HEC endpoint with Akamai SIEM Integration configuration in Control Center.
- `index=cdn` sourcetype `akamai:siem` or `akamai:cdn`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| WAF rule triggered | Attack blocked | SQLi/XSS | SOC | No |
| Bot score high | Automated client | Scraper | Tune bot manager | Context-dependent |
| Edge auth deny | API credential fail | Bad token | API security | No |
| Cache hit ratio drop | Origin issue | Slow origin | Performance | Warning |
| Configuration change | Property change | Operator | Change control | Yes |
| DDoS mitigation active | Attack volume | Volumetric | NOC | No |

## Pitfalls

1. HEC token exposure in Akamai config — rotate regularly.
2. Batch delays up to minutes.
3. Separate contracts per Akamai product line.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://techdocs.akamai.com/siem-integration/docs | SIEM Integration | Current | 2026-12-19 | Vendor documentation |
