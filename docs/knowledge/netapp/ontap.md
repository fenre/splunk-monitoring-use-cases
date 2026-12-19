# NetApp ONTAP EMS and audit events

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Storage UCs on `ontap:ems`, snapshot, ransomware detection adjacency.

## What it is

ONTAP generates Event Management System (EMS) messages for cluster health, NFS/SMB operations, and security-relevant configuration.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| ONTAP 9.15 | Current release train. |
| ONTAP 9.14 LTS | Long-lived clusters. |

**Not verified in this environment.**

## Where the logs land

| EMS over syslog | `cluster log-forwarding create` | Primary SIEM path |
| Audit log | Security-style events when audit v2 enabled | Additional file/API |

## Getting it into Splunk

- Splunk Add-on for NetApp (Splunkbase) or syslog.
- `index=storage` sourcetype `ontap:ems`, `ontap:audit`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| volume.online | Volume state | Admin action | Capacity | Yes |
| nfs.export.denied | Export policy deny | Wrong client | Access review | Context-dependent |
| user.login.failed | Cluster login fail | Brute force | SOC | No |
| raid.disk.failed | Disk failure | Hardware | Maintenance | No |
| snapshot.create | Snapshot | Backup job | Ransomware analytics context | Yes |
| license.capacity.near_limit | Capacity | Growth | Finance | Warning |

## Pitfalls

1. EMS rate limits during panic events.
2. SVM-scoped vs cluster logs need `vserver` field.
3. Duplicate via Active IQ separate channel.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.netapp.com/ontap/ | ONTAP documentation | 9 | 2026-12-19 | Vendor documentation |
