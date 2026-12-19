# SUSE Manager / Rancher adjacency audit events

**Status:** partial — Limited catalogue sourcetype references to validate against.
**Catalogue tie-in:** Linux patch compliance UCs on SUSE estates alongside RHEL knowledge.

## What it is

SUSE Manager (Uyuni) records system registration, patch application, and administrative actions exportable via API and server logs.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| SUSE Manager 4.3 | Based on Uyuni. |
| SLE 15 SP6 | Target managed OS. |

**Not verified in this environment.**

## Where the logs land

| `/var/log/rhn/` and Tomcat logs on manager | File monitor | HF on manager |
| API audit events | JSON via API | Modular input |

## Getting it into Splunk

- UF on SUSE Manager server; sourcetype `suse:manager:audit` or `uyuni:server`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| system registration | Minion joined | New build | Inventory | Yes |
| patch apply success | Patch installed | Maintenance window | Compliance | Yes |
| patch apply failure | Broken dep | Test channel | Investigate | No |
| admin login failure | Bad cred | Attack | SOC | No |
| config channel change | Salt state | Automation | Change control | Yes |
| certificate near expiry | SSL | Rotation needed | Ops | Warning |

## Pitfalls

1. Low UC count in catalogue — validate searches against actual field names.
2. Overlap with generic Linux logs on minions.
3. Uyuni vs SUSE branding in paths.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://documentation.suse.com/suma/ | SUSE Manager documentation | 4.3 | 2026-12-19 | Vendor documentation |
