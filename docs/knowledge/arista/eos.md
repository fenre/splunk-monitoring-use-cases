# Arista EOS syslog and event monitor

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Datacenter fabric UCs on `arista:eos`, `%LINK-`, BGP, MLAG.

## What it is

Arista switches running EOS send structured syslog for link, routing, security, and AAA events.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| EOS 4.32 | Current train; `%LINK-3-UPDOWN` stable. |
| EOS 4.31 LTS | Common DC deployment. |

**Not verified in this environment.**

## Where the logs land

| Device | Remote syslog to collector | `logging host` configuration |
| CloudVision | Streaming telemetry separate from syslog | CV analytics path |

## Getting it into Splunk

- SC4S `arista:eos` or Splunk Add-on for Arista (community).
- `index=network` sourcetype `arista:eos`.
- Catalogue may reference `%AUTH-5-LOGIN` style mnemonics in `_raw`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| %LINK-3-UPDOWN | Interface state change | Cable, remote port | Correlate with link aggregation | Common |
| %BGP-5-ADJCHANGE | BGP neighbor change | Peer maintenance | Routing UC | Context-dependent |
| %AUTH-5-LOGIN | Login success | Operator CLI | Change control | Yes |
| %AUTH-4-LOGIN_FAILED | Login failed | Brute force | SOC | No |
| %ACL-6-DENY | ACL deny | Policy block | Security analytics | Often yes |
| MLAG status change | Peer-link issue | Split brain risk | Outage | No |

## Pitfalls

1. Sequence numbers reset on supervisor switchover.
2. Timezone UTC recommended.
3. Telemetry vs syslog duplicate counts if both ingest.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.arista.com/en/support/product-documentation | Arista documentation | Current | 2026-12-19 | Vendor documentation |
