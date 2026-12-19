# F5 BIG-IP syslog, AVR, and ASM security logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** ADC and WAF UCs on `f5:bigip`, `F5-Iris`, `bigip:audit`.

## What it is

F5 BIG-IP appliances log traffic, audit GUI changes, and ASM attack signatures via syslog, iControl REST, or Splunk TA.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| BIG-IP 17.x | Current major; syslog HSL recommended. |
| TMOS 16.1 LTS | Still common in estates. |

**Not verified in this environment.**

## Where the logs land

| `/var/log/ltm`, `/var/log/audit` | Local files on appliance | Remote high-speed logging preferred |
| HSL | Syslog to pool of collectors | Production pattern |

## Getting it into Splunk

- Splunk Add-on for F5 BIG-IP (Splunkbase).
- `index=network` sourcetype `f5:bigip`, `f5:asm:security`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| HTTP_REQUEST | iRule/log profile | Traffic | APM/WAF | Yes |
| ASM attack detected | Signature match | Exploit | SOC | No |
| Pool member down | Monitor fail | App outage | Availability | No |
| AUDIT - GUI login | Admin access | Operator | Change control | Yes |
| SSL handshake failure | Cert/cipher | Client or cert | Cert ops | Warning |
| CONFIG change iControl | API change | Automation | Validate pipeline | Context-dependent |

## Pitfalls

1. Disk fill if local-only logging.
2. iRule logging volume.
3. F5 BIG-IQ central logging separate sourcetype.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://techdocs.f5.com/ | F5 technical documentation | Current | 2026-12-19 | Vendor documentation |
