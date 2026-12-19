# Barracuda Email Security Gateway syslog

**Status:** partial — Few catalogue use cases cite Barracuda sourcetypes.
**Catalogue tie-in:** Email gateway keyword matches in catalogue.

## What it is

Barracuda Email Security Gateway (ESG) logs mail transaction, threat, and audit events via syslog for SIEM consumption.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ESG firmware 9.x | Current appliance branch. |
| ESS cloud | Different API — not this file. |

**Not verified in this environment.**

## Where the logs land

| ESG Administration → Advanced → Syslog | Remote syslog server | UDP/TCP |
| Per-type filters | Mail, web, audit | Reduce noise |

## Getting it into Splunk

- Syslog to SC4S; sourcetype `barracuda:email` or `barracuda:esg`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Delivered message | Clean mail | Business | Baseline | Yes |
| Blocked spam | Anti-spam | Unwanted mail | Metrics | Yes |
| Virus detected | Malware in mail | Threat | SOC | No |
| Rate control triggered | Bulk mail | Marketing or attack | Review | Context-dependent |
| Admin login failure | GUI auth | Brute force | Lockout | No |
| Policy change | Mail policy | Admin | Change control | Rare |

## Pitfalls

1. Syslog UDP loss during peaks.
2. Only 2 catalogue keyword hits.
3. ESS cloud vs ESG appliance log schema differ.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://campus.barracuda.com/ | Barracuda Campus documentation | Current | 2026-12-19 | Vendor documentation |
