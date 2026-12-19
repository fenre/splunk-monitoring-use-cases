# Infoblox NIOS DNS DHCP IPAM audit

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** DNS security UCs on `infoblox:dns`, RPZ hits, DHCP leases.

## What it is

Infoblox Grid masters log DNS queries, DHCP leases, and administrative changes, exportable via syslog and Splunk App for Infoblox.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| NIOS 8.6+ | Current LTS; syslog categories expanded. |
| NIOS 9.x | Cloud-managed Grid hybrid. |

**Not verified in this environment.**

## Where the logs land

| Grid member | Syslog categories per Infoblox admin guide | UDP/TCP to SIEM |
| Audit log API | REST pull for admin actions | Modular input |

## Getting it into Splunk

- Splunk Add-on for Infoblox (Splunkbase 2932).
- `index=dns` sourcetypes `infoblox:dns`, `infoblox:dhcp`, `infoblox:audit`.
- RPZ hits appear as DNS client blocks in catalogue threat hunts.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| RPZ-Hit | Response policy zone block | Malicious domain | Threat intel validation | No |
| DHCPLEASEACTIVE | Lease granted | Client join | Asset discovery | Yes |
| DNS QUERY | Query logged when analytics enabled | High volume | Sampling required | Yes |
| ADMIN login | Grid login | Operator | Change control | Yes |
| ZONE transfer | AXFR/IXFR | Secondary sync | Misconfig if unexpected | Context-dependent |
| Replication failure | Grid member out of sync | Network partition | DNS outage risk | No |

## Pitfalls

1. DNS query logging volume can overwhelm indexers.
2. Split DNS views require `view` field in SPL.
3. Syslog from multiple members duplicates unless dedup.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.infoblox.com/ | Infoblox documentation | Current | 2026-12-19 | Vendor documentation |
