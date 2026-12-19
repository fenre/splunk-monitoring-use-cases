# Fortinet FortiGate syslog and traffic logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** FortiGate next-gen firewall logging UTM, traffic, and event IDs to syslog or FortiAnalyzer.

## What it is

FortiGate next-gen firewall logging UTM, traffic, and event IDs to syslog or FortiAnalyzer.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| FortiOS 7.4 | Stable syslog ID reference. |
| FortiOS 7.6 | New IDs added for SD-WAN events. |

**Not verified in this environment.**

## Where the logs land

Syslog to SC4S or FortiAnalyzer forward; local `execute log filter` not for Splunk path.

## Getting it into Splunk

Splunk Add-on for Fortinet FortiGate (Splunkbase); sourcetype `fortigate:traffic`, `fgt_event`. Catalogue uses `devname`, `logid`, `action`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| logid 0000000013 | Traffic allowed | Normal flow | Baseline | Yes |
| logid 0000000011 | Traffic denied | Policy block | Rule tuning | Often yes |
| utmvirus | AV block | Malware | SOC | No |
| ssl-new-con | SSL handshake | Inspection | Cert issues | Yes |
| admin login failed | Mgmt auth fail | Brute force | Lockout | No |

## Pitfalls

1. FortiOS timezone
2. Analyst vs device time
3. NAT hides internal IPs on outbound-only logs

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.fortinet.com/ | Fortinet documentation | Current | 2026-12-19 | Vendor documentation |
| https://docs.fortinet.com/document/fortigate/7.4.0/fortios-log-message-reference | Log message reference | 7.4 | 2026-12-19 | Vendor documentation |
