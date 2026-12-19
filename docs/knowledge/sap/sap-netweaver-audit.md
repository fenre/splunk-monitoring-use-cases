# SAP NetWeaver / S/4HANA security audit log

**Status:** partial — SAP Help gated field taxonomy; validate sourcetypes on indexer.
**Catalogue tie-in:** ERP and GxP UCs referencing `sap:audit`, `sap:security`, FINANCE indexes.

## What it is

SAP application servers record security-relevant events in the Security Audit Log (SM20/SAL) and system logs; Splunk ingests via SAP add-ons or CIF/SDI connectors.
**Partial:** Full SAL event code table not copied; confirm with `SM20` on target system.


## Versions that matter

| Version | Why it matters |
|---------|----------------|
| S/4HANA 2023 | Primary greenfield; SAL events in `/usr/sap/*/SYS/global` style paths on app server. |
| NetWeaver 7.5 | ABAP stack audit codes familiar to compliance UCs. |

**Not verified in this environment:** live appliance or tenant configuration.

## Where the logs land

| Source | Notes |
|--------|-------|
| Security Audit Log (SAL) | Transaction SM20; configurable audit classes. |
| Syslog via sapstartsrv | When `rsyslog` forwarding configured on UNIX app servers. |
| Oracle/HANA DB audit | Adjacent database layer — separate product file candidate. |

## Getting it into Splunk

- Splunk Add-on for SAP (Splunkbase enterprise listings) on Heavy Forwarder.
- `index=sap` sourcetypes `sap:abap:audit`, `sap:java:default`.
- **Status partial:** exact sourcetype names vary by TA version — validate on customer indexer.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| Successful dialog logon (AUDIT) | User authenticated to SAP GUI/Fiori | Business user | SOX access reviews | Yes |
| Failed logon | Wrong password or locked user | Attack or typo | Lockout monitoring | Context-dependent |
| Transaction SU01 change | User master maintenance | Security admin | High privilege change | Rare |
| RFC call to external system | Integration traffic | Batch user | SoD monitoring | Yes for integrations |
| Report start / download | Sensitive data extract | Over-privileged role | DLP correlation | Context-dependent |

## Pitfalls

1. SAL filtering too aggressive — compliance searches return empty.
2. Dialog vs technical users must be separated in SPL.
3. Multi-system landscape: wrong client (`MANDT`) join breaks SoD rules.
4. **Missing in this doc:** full Fiori audit taxonomy without gated SAP Help Portal access.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://help.sap.com/docs/ | SAP Help Portal | Current (login may be required) | 2026-12-19 | Vendor documentation |
