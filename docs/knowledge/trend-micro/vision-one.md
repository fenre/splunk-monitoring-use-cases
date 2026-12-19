# Trend Micro Vision One detection pipeline

**Status:** partial — Almost no catalogue sourcetype references.
**Catalogue tie-in:** Minimal keyword overlap; XDR detections forwarded to Splunk when integrated.

## What it is

Vision One correlates endpoint, email, and network telemetry; supported SIEM forwarding uses syslog/API per Trend documentation.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Vision One | Cloud-native XDR platform. |

**Not verified in this environment.**

## Where the logs land

| Vision One SIEM forwarding | Syslog/CEF | Customer enables per detection type |
| Cloud App Security logs | Email events | Separate SKU |

## Getting it into Splunk

- CEF syslog; sourcetype `trendmicro:visionone`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Workbench alert | Correlated detection | Attack chain | SOC | No |
| Suspicious file execute | EDR | Malware | IR | No |
| Email phishing | CAS | User report | Email security | No |
| Policy update | Admin | Change control | GRC | Yes |
| Agent offline | Sensor health | Network | Asset mgmt | Warning |
| Third-party ingest fail | Connector | API creds | Ops | No |

## Pitfalls

1. Only 2 catalogue UC keyword matches — treat as optional integration.
2. Field names vary by detection template.
3. Regional data residency constraints.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.trendmicro.com/en-us/documentation/article/trend-vision-one | Vision One docs | Current | 2026-12-19 | Vendor documentation |
