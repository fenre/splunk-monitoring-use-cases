# VMware vSphere — events and tasks

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Virtualization UCs on `vmware:*`, vCenter tasks/events, and Splunk Add-on for VMware (`splunk_TA_vmware`, Splunkbase **3215**).

## What it is

**VMware vSphere** (vCenter Server and ESXi) records **tasks** (long-running operations) and **events** (point-in-time notices) via the vSphere API. Splunk Add-on for VMware collects inventory, performance, tasks, and events through API workers (`Splunk_TA_vmware_inframon` / Hydra scheduler per Splunkbase description).

## Versions that matter

| Component | Why it matters |
|-----------|----------------|
| vSphere 8.x / 9.x (Broadcom) | Current API; TLS and auth requirements |
| vCenter 7.x | Catalogue-era references still common |
| Splunk Add-on for VMware **3215** | Separate **VMware Metrics Indexes** app (5602) required for index definitions |

**Not verified in this environment:** live vCenter API credentials.

## Where the logs land

| Source | API object | Splunk sourcetype (typical) |
|--------|------------|----------------------------|
| vCenter **EventManager** | `vim.event.*` | `vmware:events` |
| vCenter **TaskManager** | Task history | `vmware:tasks` |
| ESXi host syslog | Syslog optional | `vmware:syslog` — parallel path |
| vCenter Server Appliance logs | Local files | Usually not primary for catalogue UCs |

Events include `userName`, `vm`, `host`, `datacenter`, `fullFormattedMessage`, `eventTypeId`.

## Important events and tasks

| eventTypeId / pattern | Meaning | Common causes | What to do | Normal? |
|-----------------------|---------|---------------|------------|---------|
| **UserLoginSessionEvent** | User logged into vCenter | Admin UI access | Session audit | Yes |
| **UserLogoutSessionEvent** | Session end | Logout/timeout | Duration | Yes |
| **VmPoweredOnEvent** / **VmPoweredOffEvent** | VM power state | Ops, DR | Capacity / abuse | Context-dependent |
| **VmMigratedEvent** | vMotion | Maintenance | Unauthorized migration hunt | Context-dependent |
| **PermissionAddedEvent** / **RoleAddedEvent** | RBAC change | Privilege grant | Privilege tracking | Context-dependent |
| **VcGuestFirewallConfigEvent** | Firewall change | Hardening or attack | Config monitoring | Context-dependent |
| **Task: ReconfigureVM** | Hardware/settings change | CPU/RAM change | Change control | Context-dependent |
| **AlarmStatusChangedEvent** | Alarm tripped/cleared | Resource stress | Ops bridge | Context-dependent |

Exact `eventTypeId` strings are stable in vSphere API references — validate against `fullFormattedMessage` in `_raw`.

## Getting it into Splunk

- **Add-on:** `splunk_TA_vmware` (Splunkbase **3215**) on data collection node with vCenter network reachability.
- **Configuration:** `Splunk_TA_vmware/local` inputs and `conf` per Splunk VMware add-on admin guide (**no stanza copy** here); requires companion indexes app **5602** per Splunkbase.
- **Indexes:** `index=vmware`, `vmware:events` macro usage in catalogue — **assumption**.
- **CIM:** Change, Performance, Inventory datamodels.

## Pitfalls

1. **API account permissions:** Read-only vCenter role insufficient for all collections.
2. **Collection interval:** Tasks/events are polled — not real-time syslog latency.
3. **Upgrade breaks TLS:** vCenter certificate rotation stops inputs silently.
4. **Duplicate syslog + API:** Same power event twice if both enabled.
5. **Metrics vs events:** Performance metrics dominate index — separate retention policies.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://developer.broadcom.com/xapis/vsphere-automation-api/latest/data-structures/event/ | vSphere Event data structures | Broadcom API docs | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/3215 | Splunk Add-on for VMware | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/5602 | Splunk Add-on for VMware Metrics Indexes | Splunkbase listing | 2026-12-19 | Vendor documentation |