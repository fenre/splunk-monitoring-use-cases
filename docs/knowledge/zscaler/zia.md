# Zscaler Internet Access (ZIA) NSS and log streaming

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** SASE and web proxy UCs on `zscaler:zia:web`, `zscaler:zia:dns`, firewall log feeds.

## What it is

Zscaler ZIA inspects Internet-bound traffic from users and workloads, exporting web, DNS, and firewall logs via Nanolog Streaming Service (NSS) or cloud log feeds.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ZIA current | NSS feeds for web, DNS, tunnel, firewall. |
| ZPA | Separate product for private access — not this file. |

**Not verified in this environment.**

## Where the logs land

| NSS VM | Virtual appliance pushes to Splunk HEC or TCP | Customer-hosted collector |
| Cloud NSS / Log Streaming Service | API-based to SIEM | Requires Zscaler subscription SKU |

## Getting it into Splunk

- Splunk Add-on for Zscaler (Splunkbase) parses NSS JSON/CEF.
- `index=proxy` sourcetypes `zscaler:zia:web`, `zscaler:zia:dns`, `zscaler:zia:fw`.
- Fields: `action`, `urlcategory`, `user`, `threatname`, `hostname`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Allowed web transaction | Policy permit | Business browsing | Baseline | Yes |
| Blocked URL category | Policy block | Risky site | Investigate user | Often yes |
| Malware detected | ATP block | Malicious payload | SOC | No |
| SSL inspection bypass | Cert pinning site | App compatibility | Policy exception review | Warning |
| DNS request denied | DNS firewall | DGA domain | Threat hunt | No |
| Tunnel anomalies | Z-app tunnel issue | Client version | Helpdesk | Context-dependent |

## Pitfalls

1. NSS VM sizing; undersized drops logs silently during peaks.
2. User identity requires SAML/SCIM mapping — logs show `user` only when integrated.
3. SSL inspection changes URL visibility — document privacy policy.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://help.zscaler.com/zia | ZIA product help | Current | 2026-12-19 | Vendor documentation |
| https://help.zscaler.com/zia/about-nanolog-streaming-service | NSS overview | Current | 2026-12-19 | Vendor documentation |
