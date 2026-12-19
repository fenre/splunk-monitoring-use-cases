# Rapid7 InsightIDR log and event export

**Status:** partial — Minimal catalogue SPL references for Rapid7 sourcetypes.
**Catalogue tie-in:** SIEM-adjacent keyword matches; may overlap vulnerability and EDR UCs.

## What it is

InsightIDR collects endpoint, AD, firewall, and attacker behavior analytics events, exportable via API and webhooks to Splunk.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| InsightIDR current | Cloud SIEM/XDR platform. |

**Not verified in this environment.**

## Where the logs land

| InsightIDR API | JSON investigation events | HTTPS modular input |
| Forward to S3 | Customer archive | UF ingest |

## Getting it into Splunk

- Custom modular input or Cribl to HEC; sourcetype `rapid7:insightidr`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Attacker Behavior | Analytics detection | Lateral movement | SOC | No |
| User impersonation | Honey credential | Attack | High priority | No |
| Asset authenticate | VPN/login | User travel | UEBA | Context-dependent |
| Malware detection | AV integration | Infection | IR | No |
| Scan block | VA integration | Vuln scan | Expected | Yes |
| Investigation status change | Analyst triage | Workflow | Metrics | Yes |

## Pitfalls

1. Very low catalogue UC count — confirm business need before building pipelines.
2. API token scope.
3. Duplicate with native Insight Agent on endpoint.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.rapid7.com/insightidr/ | InsightIDR documentation | Current | 2026-12-19 | Vendor documentation |
