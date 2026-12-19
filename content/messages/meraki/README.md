# Meraki messages (Phase 9 — structure only)

Linux pilot must be approved before Meraki content lands here.

## Primary sources (not fetched by automation)

- Meraki Dashboard API `GET /networks/{networkId}/events/eventTypes` — run on your network; record date and product mix.
- Meraki documentation: [Syslog Event Types and Log Samples](https://documentation.meraki.com/) (summarise only; no recommended actions in vendor docs).

## Undocumented event types

`martian_vlan` and `fips_event` are not described in Meraki's syslog documentation. Leave `sourceKind` empty or `community` only after reading a community source yourself. Do not invent vendor guidance.

## Splunk ingest families

Document SC4S sourcetypes `meraki`, `meraki:accesspoints`, `meraki:securityappliances`, `meraki:switches`, and API paths for TA-meraki vs Splunk_TA_cisco_meraki separately when Phase 9 starts.