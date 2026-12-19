---
title: Data Center Fabric & SDN — Cisco ACI, Cisco Nexus Dashboard, Nexus 9000, VMware NSX, Kubernetes CNI and EVPN/VXLAN Integration Guide
type: integration-guide
product: Data center fabrics and software-defined networking — Cisco ACI (APIC, leaf and spine switches), Cisco Nexus Dashboard (Insights, Orchestrator, Fabric Controller), Cisco Nexus 9000 NX-OS, VMware NSX (Distributed Firewall, Edge, Manager), Cilium and Calico Kubernetes CNI, and multi-vendor BGP EVPN / VXLAN fabrics
product_aliases: [SDN, software-defined networking, data center fabric, Cisco ACI, ACI, APIC, Application Policy Infrastructure Controller, leaf-spine, VXLAN, EVPN, BGP-EVPN, Cisco Nexus Dashboard, ND, NDI, Nexus Dashboard Insights, NDFC, Nexus Dashboard Fabric Controller, NDO, Nexus Dashboard Orchestrator, MSO, Nexus 9000, NX-OS, NX-API, VMware NSX, NSX-T, Distributed Firewall, DFW, NSX Edge, Cilium, Hubble, Calico, CNI, Open vSwitch, OVS, Arista EOS, Juniper Junos, gNMI, model-driven telemetry, microsegmentation]
ta_name: Cisco DC Networking (cisco_dc_networking_app_for_splunk, Splunkbase 7777); Splunk Connect for Syslog (SC4S); VMware NSX add-on (TA-nsx, Splunkbase 6805, community, not supported by Splunk); Splunk Add-on for VMware (Splunk_TA_vmware, Splunkbase 3215); Splunk OpenTelemetry Collector for Kubernetes; Add On for Cilium (Splunkbase 7349); Splunk Add-on for Juniper (Splunk_TA_juniper, Splunkbase 2847); REST API Modular Input (Splunkbase 1546)
splunkbase_urls:
  - https://splunkbase.splunk.com/app/7777
  - https://splunkbase.splunk.com/app/6805
  - https://splunkbase.splunk.com/app/3215
  - https://splunkbase.splunk.com/app/7349
  - https://splunkbase.splunk.com/app/2847
  - https://splunkbase.splunk.com/app/1546
  - https://splunk.github.io/splunk-connect-for-syslog/latest/
  - https://github.com/signalfx/splunk-otel-collector-chart
indexes:
  - cisco_aci        # Cisco DC Networking default for ACI inputs
  - cisco_nd         # Cisco DC Networking default for Nexus Dashboard inputs
  - cisco_nexus_9k   # Cisco DC Networking default for Nexus 9000 inputs
  - netfw            # SC4S default for NSX DFW packet logs
  - infraops         # SC4S default for other NSX syslog
  - netops           # SC4S default for cisco:ios (NX-OS and ACI syslog through SC4S)
sourcetypes:
  - cisco:dc:aci:authentication
  - cisco:dc:aci:class
  - cisco:dc:aci:health
  - cisco:dc:aci:managed_object
  - cisco:dc:aci:stats
  - cisco:dc:aci:syslog
  - cisco:dc:mso:syslog
  - cisco:dc:nd:advisories
  - cisco:dc:nd:anomalies
  - cisco:dc:nd:congestion
  - cisco:dc:nd:endpoints
  - cisco:dc:nd:flows
  - cisco:dc:nd:mso
  - cisco:dc:nd:protocols
  - cisco:dc:nd:syslog
  - cisco:dc:nexus9k
  - cisco:dc:nexus9k:dme
  - cisco:dc:nexus9k:syslog
  - cisco:ios
  - vmware:nsxlog:${PROGRAM}
  - vmware:nsxlog:dfwpktlogs
ta_versions: "cisco_dc_networking_app_for_splunk 2.0.10 (latest on Splunkbase, checked 2026-12-19)"
splunk_versions: "Cisco DC Networking 2.0.10 lists Splunk 9.4 and 10.0 to 10.8 on Splunkbase (checked 2026-12-19)"
cross_products: [Splunk Enterprise Security, Splunk ITSI (Content Pack for Cisco Data Center), Container Platforms (cat 3), VMware Virtualization (cat 2.1), Network Security (cat 17), Network Infrastructure (cat 5)]
compliance_frameworks: [PCI-DSS v4 req 1 (network segmentation), NIST 800-53 (SC-7 boundary protection, SI-4 monitoring), ISO 27001 network security controls, NIST 800-207 (Zero Trust)]
use_case_subcategory: "18.1 + 18.2 + 18.3 + 18.4"
last_updated: 2026-12-19
---

# Data Center Fabric & SDN Integration Guide

> How to get data from Cisco ACI, Cisco Nexus Dashboard, Nexus 9000
> switches, VMware NSX, Kubernetes CNIs and other EVPN/VXLAN fabrics into
> Splunk, which add-ons and sourcetypes are real, and example searches for
> the use cases in this category. Where no Splunk add-on collects a data set,
> this guide says so and treats the sourcetype name as a local convention.

---

## Table of Contents

- [Quick Start](#quick-start)
- [Overview](#overview)
- [Architecture and Data Flow](#architecture)
- [Prerequisites](#prerequisites)
- [Cisco ACI](#cisco-aci)
  - [Configure Cisco DC Networking for APIC](#aci-config)
  - [Faults](#aci-faults)
  - [Endpoints](#aci-endpoints)
  - [Contract permit and deny logs](#aci-contracts)
  - [Audit records](#aci-audit)
  - [Health scores](#aci-health)
- [VMware NSX](#vmware-nsx)
  - [Syslog through SC4S](#nsx-syslog)
  - [Distributed Firewall packet logs](#nsx-dfw)
  - [Data only the NSX API exposes](#nsx-api)
- [Cisco Nexus Dashboard](#nexus-dashboard)
- [Nexus 9000 and NX-OS fabrics](#nx-os)
- [Kubernetes CNI (Cilium / Calico)](#k8s-cni)
- [Other SDN and multi-vendor fabrics](#multi-vendor)
- [gNMI and model-driven telemetry](#gnmi)
- [Splunk-Side Configuration](#splunk-config)
- [Field Reference](#field-reference)
- [Sample Events](#sample-events)
- [CIM Mapping](#cim-mapping)
- [Compliance Mapping](#compliance)
- [Recommended Dashboard Layouts](#dashboards)
- [ITSI](#itsi)
- [Sizing and Performance](#sizing)
- [Security Hardening](#security-hardening)
- [Crawl / Walk / Run Roadmap](#roadmap)
- [Validation Checklist](#validation-checklist)
- [Known Limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Glossary](#glossary)
- [References](#references)
- [Contribution and Feedback](#contribution)

---

<a id="quick-start"></a>
## Quick Start

### 1. Pick the collector for each fabric

| Fabric | Collector | Sourcetypes |
|---|---|---|
| **Cisco ACI** | Cisco DC Networking (Splunkbase 7777): APIC account plus ACI inputs (`cisco_nexus_aci://`) and an optional syslog input | `cisco:dc:aci:class`, `cisco:dc:aci:health`, `cisco:dc:aci:stats`, `cisco:dc:aci:authentication`, `cisco:dc:aci:managed_object`, `cisco:dc:aci:syslog` |
| **Cisco Nexus Dashboard** | Cisco DC Networking: Nexus Dashboard account plus inputs (`cisco_nexus_dashboard://`) | `cisco:dc:nd:anomalies`, `cisco:dc:nd:advisories`, `cisco:dc:nd:congestion`, `cisco:dc:nd:endpoints`, `cisco:dc:nd:flows`, `cisco:dc:nd:protocols`, `cisco:dc:nd:mso`, `cisco:dc:nd:syslog`, `cisco:dc:mso:syslog` |
| **Nexus 9000 (NX-OS)** | Cisco DC Networking: switch account plus inputs (`cisco_nexus_9k://`) over NX-API; syslog through the app or SC4S | `cisco:dc:nexus9k`, `cisco:dc:nexus9k:dme`, `cisco:dc:nexus9k:syslog`; through SC4S, `cisco:ios` |
| **VMware NSX** | Splunk Connect for Syslog (SC4S); optional TA-nsx (Splunkbase 6805, community) for CIM field mapping | `vmware:nsxlog:${PROGRAM}`, `vmware:nsxlog:dfwpktlogs` |
| **Cilium / Calico** | Splunk OpenTelemetry Collector for Kubernetes reading Hubble export files and CNI logs; optional Add On for Cilium (Splunkbase 7349) | Set by your collector configuration (local convention) |
| **Arista, Juniper, OVS, SONiC, OpenStack, SDN controllers** | SC4S, vendor add-ons where they exist, or your own scripted input / HEC pipeline | Local convention unless an add-on is named in the use case |

Cisco DC Networking is one app. It replaces the deprecated Cisco ACI
Add-on for Splunk Enterprise (`TA_cisco-ACI`, Splunkbase 1897) and the
archived Cisco Nexus 9k Add-on for Splunk Enterprise (`TA_cisco-Nexus-9k`,
Splunkbase 1917).

### 2. Confirm data is arriving

The app ships the macros `cisco_dc_aci_index`, `cisco_dc_nd_index` and
`cisco_dc_n9k_index`. Change their definitions if you use other index
names.

```spl
(`cisco_dc_aci_index`) OR (`cisco_dc_nd_index`) OR (`cisco_dc_n9k_index`) OR (index=infraops sourcetype="vmware:nsxlog:*") OR (index=netfw sourcetype="vmware:nsxlog:dfwpktlogs") earliest=-1h
| stats count latest(_time) AS last_event BY index sourcetype
| convert ctime(last_event)
```

### 3. Start with these use cases

UC-18.1.2 (ACI active fault trend by severity), UC-18.1.3 (endpoint
mobility), UC-18.1.4 (contract and filter hits), UC-18.2.1 (NSX DFW rule
hits) and UC-18.2.5 (NSX transport node connectivity). Each use case
carries a `wave` field (crawl, walk or run) that you can filter on in the
catalogue.

---

<a id="overview"></a>
## Overview

### What this guide covers

| Domain | Examples |
|---|---|
| **Cisco ACI** | APIC faults, endpoints, contract permit/deny logs, audit records, health scores |
| **Cisco Nexus Dashboard** | Anomalies, advisories, congestion, Orchestrator (MSO) data |
| **Nexus 9000 / NX-OS** | NX-API command output, BGP EVPN and vPC syslog |
| **VMware NSX** | DFW packet logs, NSX Manager and Edge syslog, data only the NSX API exposes |
| **Kubernetes CNI** | Cilium Hubble flows, Calico flow logs, NetworkPolicy changes |
| **Other SDN** | VXLAN/EVPN on Arista, Juniper and other switches, OVS, OpenStack Neutron, SDN controllers |

### What's not in scope

| Domain | Where to look |
|---|---|
| Campus switching | [Cisco Catalyst Center Guide](catalyst-center.md) |
| Wireless LAN | [Wireless Infrastructure Guide](wireless-infrastructure.md) |
| Branch SD-WAN | [SD-WAN & Network Management Guide](sd-wan-network-management.md) |
| Network access control and ZTNA | [VPN / NAC / Zero Trust / SASE Guide](vpn-zerotrust-sase.md) |
| Cloud networking | [AWS](aws.md), [Azure](azure.md), [GCP](gcp.md) guides |
| vSphere hosts and VMs | [VMware vSphere Guide](vmware-vsphere.md) |
| Kubernetes and container platform health | [Kubernetes Guide](kubernetes.md), [Container Platforms Guide](container-platforms-docker-openshift.md) |
| Storage networking | [Storage & Backup Guide](storage-backup.md) |

### Why put fabric data in Splunk

Each fabric controller (APIC, Nexus Dashboard, NSX Manager, Hubble) has its
own console and keeps its own history. Splunk adds retention you control,
one place to search several fabrics, and correlation with server,
identity and security data. It does not replace the controllers' own
analysis; Nexus Dashboard anomalies, for example, are produced by Nexus
Dashboard and collected by Splunk.

---

<a id="architecture"></a>
## Architecture and Data Flow

```mermaid
flowchart LR
    subgraph Cisco["Cisco fabrics"]
        APIC[APIC cluster]
        ACISW[ACI leaf and spine switches]
        ND[Nexus Dashboard]
        N9K[Nexus 9000 NX-OS switches]
    end
    subgraph NSX["VMware NSX"]
        NSXM[NSX Manager]
        ESXI[ESXi hosts - DFW]
        NSXE[NSX Edge]
    end
    subgraph K8s["Kubernetes CNI"]
        CILIUM[Cilium agent and Hubble]
        CALICO[Calico]
    end
    subgraph Other["Other fabrics"]
        MV[Arista, Juniper, OVS, SONiC, OpenStack, SDN controllers]
    end
    subgraph Ingest["Splunk ingest tier"]
        DCAPP[Cisco DC Networking - Splunkbase 7777]
        SC4S[Splunk Connect for Syslog]
        OTELK8S[Splunk OTel Collector for Kubernetes]
        POLLER[Your REST poller - e.g. Splunkbase 1546]
        TELEGRAF[Telegraf gNMI / MDT to HEC]
    end
    APIC -- REST API --> DCAPP
    APIC -- syslog --> DCAPP
    ACISW -- syslog --> DCAPP
    ND -- REST API --> DCAPP
    N9K -- NX-API --> DCAPP
    N9K -- syslog --> SC4S
    N9K -- gNMI / MDT --> TELEGRAF
    NSXM -- syslog --> SC4S
    ESXI -- DFW packet log syslog --> SC4S
    NSXE -- syslog --> SC4S
    NSXM -- REST API --> POLLER
    CILIUM -- Hubble export file --> OTELK8S
    CALICO -- logs --> OTELK8S
    MV -- syslog --> SC4S
    MV -- API or scripts --> POLLER
    DCAPP --> SPLUNK[(Splunk indexes)]
    SC4S --> SPLUNK
    OTELK8S --> SPLUNK
    POLLER --> SPLUNK
    TELEGRAF --> SPLUNK
```

APIC and ACI switch syslog can go either to the Cisco DC Networking syslog
input (sourcetype `cisco:dc:aci:syslog`) or to SC4S, which labels Cisco
NX-OS and ACI syslog `cisco:ios` in index `netops`. Pick one path per
device so the same message is not indexed twice.

---

<a id="prerequisites"></a>
## Prerequisites

| Item | Notes |
|---|---|
| **Splunk Enterprise or Splunk Cloud Platform** | Cisco DC Networking 2.0.10 lists Splunk 9.4 and 10.0 to 10.8 on Splunkbase. |
| **Cisco DC Networking** (Splunkbase 7777) | Install on the heavy forwarder or search head that runs its inputs, and on the search heads. |
| **Splunk Connect for Syslog** | For NSX syslog and, optionally, NX-OS and ACI syslog. SC4S is distributed as a container; see its documentation. |
| **TA-nsx** (Splunkbase 6805), optional | Community add-on, not supported by Splunk. Search-time CIM mapping of NSX syslog only; it collects nothing. |
| **Splunk Add-on for VMware** (Splunkbase 3215), optional | vCenter inventory, tasks, events and performance. It collects nothing from NSX. |
| **Splunk OpenTelemetry Collector for Kubernetes**, for CNI data | Replaces Splunk Connect for Kubernetes, which reached end of support on 1 January 2024. |
| **A REST poller**, optional | For NSX API data and other controllers without an add-on, for example the REST API Modular Input (Splunkbase 1546). |
| **Indexes** | See [Splunk-Side Configuration](#splunk-config). |

### Accounts the collectors need

- **APIC.** A local or remote APIC user for the app's APIC account,
  with HTTPS (443/tcp) from the collector to the APIC cluster. Read
  access is enough. Some classes the app collects are readable only with
  the `admin` read privilege: the MIM lists `admin` as the only read role
  for `aaaModLR` (audit records) and `acllogDropL3Pkt` (contract drop
  logs). A user without it gets no events for those classes.
- **Nexus Dashboard.** A Nexus Dashboard user for the app's Nexus
  Dashboard account (host, port, user, password, optional login domain).
- **Nexus 9000.** NX-API enabled on each switch (`feature nxapi`) and a
  switch user for the app's Nexus 9000 account.
- **NSX.** Nothing for syslog. A REST poller needs an NSX user whose
  role can read the objects it polls.

---

<a id="cisco-aci"></a>
## Cisco ACI

<a id="aci-config"></a>
### Configure Cisco DC Networking for APIC

1. In the app's configuration page, add an APIC account: APIC
   addresses (comma-separated for a cluster), port, password or
   certificate authentication, optional login domain and proxy.
2. Enable the ACI inputs you need and point them at an index. The app's
   default index is `cisco_aci`.
3. Optionally add a TCP or UDP syslog input with sourcetype
   `cisco:dc:aci:syslog` and point the APIC syslog destination at it.

The shipped ACI inputs are listed below. Defaults can differ between app
versions; check `default/inputs.conf` in your copy.

| Input | Sourcetype | APIC classes collected by default |
|---|---|---|
| `classInfo_faultInst` | `cisco:dc:aci:class` | `faultInst topSystem compVm compHv fvCEp fvRsCons fvRsProv fvRsVm fvRsHyper fvnsRtVlanNs fvnsEncapBlk fvRsPathAtt vmmCtrlrP compHostStats1h compRcvdErrPkts1h compTrnsmtdErrPkts1h` |
| `classInfo_aaaModLR` | `cisco:dc:aci:class` | `aaaModLR faultRecord eventRecord` |
| `classInfo_fvRsCEpToPathEp` | `cisco:dc:aci:class` | `fvRsCEpToPathEp dbgEpgToEpgRslt dbgEpToEpRslt dbgAcTrail aaaUser aaaRemoteUser l1PhysIf eqptStorage procEntry procContainer acllogPermitL2Pkt acllogPermitL3Pkt acllogDropL2Pkt acllogDropL3Pkt` |
| `health_fabricHealthTotal` | `cisco:dc:aci:health` | `fabricHealthTotal eqptFabP eqptLeafP eqptCh eqptLC eqptFt eqptPsu eqptSupC ethpmPhysIf eqptcapacityPolEntry5min infraWiNode` |
| `health_fvTenant` | `cisco:dc:aci:health` | `fvTenant fvAp fvEPg fvAEPg fvBD vzFilter vzEntry vzBrCP fvCtx l3extOut fabricNode` |
| `stats` | `cisco:dc:aci:stats` | `eqptEgrTotal15min eqptIngrTotal15min fvCEp l2IngrBytesAg15min l2EgrBytesAg15min procCPU15min procMem15min` |
| `authentication` | `cisco:dc:aci:authentication` | `aaaSessionLR` |
| `fex`, `microsegment` | | FEX equipment and microsegmentation attributes |

The default interval is 300 seconds. How the data looks:

- A `classInfo` input writes **one event per APIC object** to
  `cisco:dc:aci:class`, as `k="v"` pairs of the object's attributes, with
  the **class name in `component`** and the input stanza name as `source`.
  Field names are the APIC Management Information Model (MIM) attribute
  names.
- Every poll writes every current object again. An active fault appears
  once per poll, so count distinct `dn` values, not events.
- Health events in `cisco:dc:aci:health` carry the class in `component`
  plus `dn`, `name`, `cur` (the health score) and `apic_host`, and the
  app ships the eventtype `cisco_dc_aci_health`.
- Splunk does not publish sample events for `cisco:dc:aci:stats`.
  Confirm its field names against your own events with `fieldsummary`.

If a use case needs a class that no shipped input collects, add a custom
`classInfo` input rather than editing the shipped ones:

```ini
# local/inputs.conf in cisco_dc_networking_app_for_splunk
[cisco_nexus_aci://classInfo_custom]
apic_account = PROD_FABRIC
apic_input_type = classInfo
apic_arguments = fabricLink lldpAdjEp l3extInstP l3extSubnet
interval = 300
index = cisco_aci
disabled = 0
```

<a id="aci-faults"></a>
### Faults

`faultInst` attributes used below: `code`, `severity` (critical, major,
minor, warning, info, cleared), `lc` (soaking, raised, soaking-clearing,
raised-clearing, retaining), `ack` (yes or no), `dn`, `cause`, `descr`.
`faultInst` has no acknowledging-user or acknowledgement-time attribute.

Active faults per severity (the search UC-18.1.2 uses, with the app's
index macro):

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="faultInst" severity!="cleared" earliest=-24h
| timechart span=10m dc(dn) by severity
```

Fault codes with the most fault objects in the last 7 days:

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="faultInst" earliest=-7d
| stats dc(dn) AS fault_objects latest(severity) AS last_severity latest(descr) AS example BY code
| sort - fault_objects
| head 10
```

Current faults by lifecycle state:

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="faultInst" earliest=-10m
| stats latest(lc) AS lc latest(severity) AS severity BY dn
| stats count BY lc severity
```

Look up fault codes in Cisco's ACI System Messages Reference Guide rather
than guessing from the number. For example, F0532 is a port that is down
while an EPG uses it, F0546 a port that is down and not in use, and F0103
a down interface on an APIC controller.

<a id="aci-endpoints"></a>
### Endpoints

`fvCEp` (endpoint) objects carry `mac`, `ip`, `encap` and `dn`. The
tenant, application profile and EPG are in the `dn`
(`uni/tn-<tenant>/ap-<ap>/epg-<epg>/cep-<mac>`). The leaf an endpoint is
learned on is in the child relation `fvRsCEpToPathEp`, whose `tDn` points
at `topology/pod-<id>/paths-<node>/...` for a single leaf or
`topology/pod-<id>/protpaths-<nodeA>-<nodeB>/...` for a vPC pair.

The shipped `classInfo_fvRsCEpToPathEp` input collects this relation.
Endpoints seen on more than one leaf or leaf pair in 24 hours (see also
UC-18.1.3):

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="fvRsCEpToPathEp" earliest=-24h
| rex field=dn "^uni/tn-(?<tenant>[^/]+)/ap-(?<app_profile>[^/]+)/epg-(?<epg>[^/]+)/cep-(?<mac>[^/]+)/"
| rex field=tDn "/(?:prot)?paths-(?<leaf>[\d-]+)/"
| stats dc(leaf) AS leaf_count values(leaf) AS leaves BY tenant epg mac
| where leaf_count > 1
| sort - leaf_count
```

With a 300-second poll, an endpoint that moves and moves back between two
polls is not seen. A virtual machine that migrates once also shows here;
treat the result as a list to review, not a fault.

<a id="aci-contracts"></a>
### Contract permit and deny logs

The `classInfo_fvRsCEpToPathEp` input collects `acllogPermitL2Pkt`,
`acllogPermitL3Pkt`, `acllogDropL2Pkt` and `acllogDropL3Pkt`. The APIC
only creates these records for traffic that matches a rule with logging
enabled. `acllogDropL3Pkt` attributes include `srcIp`, `dstIp`,
`srcPort`, `dstPort`, `protocol`, `srcIntf`, `pktLen` and `timeStamp`;
the node, tenant and VRF are in the `dn`
(`topology/pod-<id>/node-<id>/ndbgs/acllog/tn-<tenant>/ctx-<vrf>/dropl3pkt-...`).

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="acllogDropL3Pkt" earliest=-4h
| rex field=dn "/node-(?<node>\d+)/ndbgs/acllog/tn-(?<tenant>[^/]+)/ctx-(?<vrf>[^/]+)/"
| stats dc(dn) AS drop_records BY tenant vrf srcIp dstIp protocol dstPort
| sort - drop_records
```

Rule hit counters (`actrlRuleHit5min` and similar classes) are not in
the shipped inputs; add a custom `classInfo` input if a use case needs
them.

<a id="aci-audit"></a>
### Audit records

`aaaModLR` is written whenever a user modifies an object. Attributes:
`user`, `ind` (creation, modification, deletion, ...), `affected` (the
changed object's DN), `descr`, `changeSet`, `created`, `sessionId`.

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:class" component="aaaModLR" earliest=-24h
| dedup dn
| stats count AS changes values(ind) AS actions dc(affected) AS objects_changed BY user
| sort - changes
```

The `dedup dn` is needed because each poll returns the recent records
again.

<a id="aci-health"></a>
### Health scores

Tenants with a health score below 90 in the last hour (90 is a starting
threshold to tune):

```spl
`cisco_dc_aci_index` sourcetype="cisco:dc:aci:health" component="fvTenant" earliest=-1h
| stats latest(cur) AS health BY apic_host name dn
| where health < 90
| sort health
```

Use `component="fabricHealthTotal"` for the fabric-wide and per-pod
score, `fvBD` or `fvAEPg` for bridge domains and EPGs. The search in
UC-18.1.1 builds on the same data.

---

<a id="vmware-nsx"></a>
## VMware NSX

No Splunk-supported NSX add-on exists, and no add-on defines
`vmware:nsxt:*` sourcetypes such as `vmware:nsxt:firewall`. Use the SC4S
sourcetypes below for syslog.

<a id="nsx-syslog"></a>
### Syslog through SC4S

Point the NSX Manager, NSX Edge and ESXi transport-node syslog
destinations at SC4S. SC4S labels the data as follows:

| Source | Sourcetype | Default index |
|---|---|---|
| NSX Manager, Edge and other NSX components | `vmware:nsxlog:${PROGRAM}` (the syslog program name, for example `vmware:nsxlog:nsx-manager`) | `infraops` |
| Distributed Firewall packet logs | `vmware:nsxlog:dfwpktlogs` | `netfw` |

The community TA-nsx add-on (Splunkbase 6805) adds search-time CIM field
mapping for this syslog. Its own description says the event types and
some fields may need adjusting to how your NSX tags messages. The
searches below parse the documented packet-log format themselves so they
work with or without it.

<a id="nsx-dfw"></a>
### Distributed Firewall packet logs

Only DFW rules with logging enabled write packet logs. Each line has,
separated by spaces: timestamp, the last eight digits of the interface
VIF ID, `INET` or `INET6`, the reason (`match` and others), the action
(`PASS`, `DROP`, `REJECT`, and NAT/redirect actions), `ruleset/ruleID`,
direction (`IN`/`OUT`), packet length, protocol, and
`source_ip/port->destination_ip/port`. The local macro `nsx_dfw_fields`
in [Splunk-Side Configuration](#splunk-config) extracts these fields.

Rule hits by action in the last hour:

```spl
index=netfw sourcetype="vmware:nsxlog:dfwpktlogs" earliest=-1h
| `nsx_dfw_fields`
| stats count BY dfw_action rule_set rule_id
| sort - count
```

Dropped or rejected traffic between different /24 networks (IPv4 only;
the /24 grouping is an example, replace it with your own zones):

```spl
index=netfw sourcetype="vmware:nsxlog:dfwpktlogs" earliest=-1h
| `nsx_dfw_fields`
| where dfw_action="DROP" OR dfw_action="REJECT"
| eval src_net=replace(src_ip, "\.\d+$", ".0/24"), dest_net=replace(dest_ip, "\.\d+$", ".0/24")
| where src_net!=dest_net
| stats count dc(src_ip) AS sources dc(dest_ip) AS destinations BY src_net dest_net
| sort - count
```

See UC-18.2.1 and UC-18.2.15 for the rule-hit use cases.

<a id="nsx-api"></a>
### Data only the NSX API exposes

Transport-node and tunnel status, Edge and gateway state, load balancer
pool status, NAT and firewall rule statistics, and policy definitions are
available from the NSX Manager and Policy REST APIs, not from syslog.
Nothing in Splunk collects them. For the use cases that need them (for
example UC-18.2.5, UC-18.2.8 and UC-18.2.10), run your own
poller, such as the REST API Modular Input (Splunkbase 1546) or a
scripted input, against the endpoints in the NSX API reference. The
sourcetype names those use cases use (for example
`vmware:nsxt:transport_node`) are local conventions; set them in your
poller and adjust the searches to the JSON your NSX version returns.

---

<a id="nexus-dashboard"></a>
## Cisco Nexus Dashboard

Configure a Nexus Dashboard account in Cisco DC Networking and enable the
inputs (input type `cisco_nexus_dashboard://`, default index `cisco_nd`,
default interval 300 seconds):

| Input | Sourcetype |
|---|---|
| `anomalies` | `cisco:dc:nd:anomalies` |
| `advisories` | `cisco:dc:nd:advisories` |
| `congestion` | `cisco:dc:nd:congestion` |
| `endpoints` | `cisco:dc:nd:endpoints` |
| `flows` | `cisco:dc:nd:flows` |
| `protocols` | `cisco:dc:nd:protocols` |
| `mso_tenant_site_schema`, `mso_fabric_policy`, `mso_audit_user` (Orchestrator) | `cisco:dc:nd:mso` |
| Syslog input | `cisco:dc:nd:syslog`, `cisco:dc:mso:syslog` |

A custom Nexus Dashboard input can call any other Nexus Dashboard API
endpoint; its sourcetype starts with `cisco:dc:nd:`. Nexus Dashboard
Fabric Controller (NDFC) events are not a shipped input, so the NDFC use
cases in subcategory 18.4 need such a custom input.

Splunk's ITSI content-pack documentation uses these fields from
`cisco:dc:nd:anomalies` and `cisco:dc:nd:advisories`: `id`, `fabricName`,
`node_names` (multivalue), `signature`, `vendor_severity` (critical,
major, minor, warning, normal, info), `alertType`, `title`, `src` and
`description`.

Anomalies in the last 24 hours by fabric and severity (see also
UC-18.4.1):

```spl
`cisco_dc_nd_index` sourcetype="cisco:dc:nd:anomalies" earliest=-24h
| stats dc(id) AS anomalies values(signature) AS signatures BY fabricName vendor_severity
| sort fabricName vendor_severity
```

Anomalies and advisories per switch:

```spl
`cisco_dc_nd_index` sourcetype IN ("cisco:dc:nd:anomalies", "cisco:dc:nd:advisories") earliest=-24h
| mvexpand node_names
| stats dc(id) AS alerts values(vendor_severity) AS severities BY fabricName node_names sourcetype
| sort - alerts
```

Splunk does not document the fields of `cisco:dc:nd:mso`. Start with
`| fieldsummary` on your events before writing Orchestrator searches.

---

<a id="nx-os"></a>
## Nexus 9000 and NX-OS fabrics

Cisco DC Networking polls Nexus 9000 switches over NX-API (input type
`cisco_nexus_9k://`, default index `cisco_nexus_9k`). The shipped CLI
inputs write `cisco:dc:nexus9k` with the command in `component`:

| Input | Command | `component` |
|---|---|---|
| `nxhostname` | `show hostname` | `nxhostname` |
| `nxversion` | `show version` | `nxversion` |
| `nxmodule`, `nxinventory` | `show module`, `show inventory` | `nxinventory` |
| `nxtemperature` | `show environment temperature` | `nxtemperature` |
| `nxinterface` | `show interface` | `nxinterface` |
| `nxneighbor` | `show cdp neighbors detail` | `nxneighbor` |
| `nxtransceiver` | `show interface transceiver details` | `nxtransceiver` |
| `nxpower` | `show environment power` | `nxpower` |
| `nxresource` | `show system resource` | `nxresource` |

Custom inputs can run other CLI commands or read the DME object model
(`cisco:dc:nexus9k:dme`). The field names come from the NX-API JSON
output and are not documented by Splunk; check them with `fieldsummary`.

```spl
`cisco_dc_n9k_index` sourcetype="cisco:dc:nexus9k" earliest=-1h
| stats count latest(_time) AS last_event BY component
| convert ctime(last_event)
```

NX-OS syslog reaches Splunk either through the app's syslog input
(`cisco:dc:nexus9k:syslog`) or through SC4S (`cisco:ios`, index
`netops`). The searches below cover both; set the index to where your
switch syslog lands.

BGP sessions that went down in the last 24 hours (`BGP-5-ADJCHANGE`,
format `neighbor <address> <Up|Down> <reason>`):

```spl
index=netops sourcetype IN ("cisco:ios", "cisco:dc:nexus9k:syslog") "BGP-5-ADJCHANGE" earliest=-24h
| rex "neighbor\s+(?<peer>\S+)\s+(?<state>Up|Down)"
| stats count(eval(state="Down")) AS downs count(eval(state="Up")) AS ups latest(state) AS last_state BY host peer
| where downs > 0
| sort - downs
```

vPC keepalive and peer-link failures:

```spl
index=netops sourcetype IN ("cisco:ios", "cisco:dc:nexus9k:syslog") ("VPC-2-PEER_KEEP_ALIVE_RECV_FAIL" OR "VPC-2-PEER_KEEP_ALIVE_SEND_FAIL" OR "VPC-3-VPC_PEER_LINK_DOWN" OR "VPC-2-VPC_SUSP_ALL_VPC") earliest=-24h
| rex "(?<mnemonic>VPC-\d-[A-Z_]+)"
| stats count latest(_time) AS last_seen BY host mnemonic
| convert ctime(last_seen)
```

These message names are from Cisco's Nexus 9000 NX-OS System Messages
Reference. Check the reference for your NX-OS release before alerting on
others.

---

<a id="k8s-cni"></a>
## Kubernetes CNI (Cilium / Calico)

Collect CNI logs with the Splunk OpenTelemetry Collector for Kubernetes.
Splunk Connect for Kubernetes reached end of support on 1 January 2024 and
its repository is archived. The sourcetype and index names below are
local conventions that you set in the collector configuration.

### Cilium Hubble flows

Hubble's exporter writes flows as JSON lines to a file on each node:

```bash
helm upgrade cilium cilium/cilium --namespace kube-system \
  --reuse-values \
  --set hubble.enabled=true \
  --set hubble.export.static.enabled=true \
  --set hubble.export.static.filePath=/var/run/cilium/hubble/events.log
```

Have the collector read that file. Each line looks like
`{"flow":{"time":...,"verdict":"DROPPED","source":{"namespace":...,"pod_name":...},"destination":{...},"drop_reason_desc":"POLICY_DENIED",...},"node_name":...,"time":...}`,
so with JSON extraction the fields are `flow.verdict`,
`flow.source.namespace`, `flow.destination.namespace` and
`flow.drop_reason_desc`. The Add On for Cilium (Splunkbase 7349) parses
the same export format; use its sourcetype if you install it.

Dropped flows by namespace pair and reason (the sourcetype
`cilium:hubble:flow` is a local name):

```spl
index=k8s_network sourcetype="cilium:hubble:flow" earliest=-1h
| spath
| search flow.verdict="DROPPED"
| stats count BY flow.source.namespace flow.destination.namespace flow.drop_reason_desc
| sort - count
```

### Calico flow logs

Calico Enterprise and Calico Cloud flow logs carry `action` (allow,
deny), `reporter` (src, dst, fwd), `source_namespace`, `dest_namespace`,
`source_name_aggr`, `dest_name_aggr` and `policies`. Check what your
Calico edition writes before using these names.

```spl
index=k8s_network sourcetype="calico:flow" earliest=-1h
| stats count(eval(action="allow")) AS allows count(eval(action="deny")) AS denies BY source_namespace dest_namespace reporter
| sort - denies
```

### NetworkPolicy changes

Kubernetes audit events carry `verb`, `user.username`,
`objectRef.resource` and `objectRef.namespace`. Audit logging must be
enabled on the API server.

```spl
index=k8s_audit sourcetype="kube:audit" objectRef.resource="networkpolicies" verb IN ("create","update","patch","delete") earliest=-24h
| stats count BY user.username verb objectRef.namespace
```

---

<a id="multi-vendor"></a>
## Other SDN and multi-vendor fabrics

Subcategory 18.3 covers EVPN/VXLAN fabrics from several vendors, OVS,
OpenStack Neutron and SDN controllers. Most have no Splunk add-on.

| Source | How it reaches Splunk |
|---|---|
| Arista EOS | Syslog through SC4S; Arista Networks Telemetry For Splunk (Splunkbase 1918) for telemetry |
| Juniper Junos | Splunk Add-on for Juniper (Splunkbase 2847) and SC4S |
| Cisco NX-OS outside Cisco DC Networking | SC4S, sourcetype `cisco:ios` |
| OVS, SONiC, OpenStack Neutron, SDN controllers | Your own syslog, scripted input or HEC pipeline |
| BGP EVPN tables, NVE peers, TCAM and interface counters | CLI or API output collected by scripts, or gNMI (next section) |

Unless a use case names an add-on, its sourcetype names for these sources
are local conventions. Use the add-on's or SC4S's documentation for the
real sourcetypes where they exist.

---

<a id="gnmi"></a>
## gNMI and model-driven telemetry

Splunk has no gNMI collector of its own. One option is Telegraf with its
`gnmi` or `cisco_telemetry_mdt` input plugin, sending to the Splunk HTTP
Event Collector with Telegraf's `splunkmetric` serializer into a metrics
index. The Splunk Lantern article in the references uses a Telegraf
pipeline for Cisco IOS XR telemetry. The metric names depend on the YANG paths you subscribe to, so
write searches against your own `| mcatalog values(metric_name)` output.

---

<a id="splunk-config"></a>
## Splunk-Side Configuration

### Indexes

Index names are a deployment choice. The names below are the Cisco DC
Networking and SC4S defaults; `k8s_network` and `k8s_audit` are examples.
Set retention and size to your own needs.

```ini
# indexes.conf
[cisco_aci]
homePath   = $SPLUNK_DB/cisco_aci/db
coldPath   = $SPLUNK_DB/cisco_aci/colddb
thawedPath = $SPLUNK_DB/cisco_aci/thaweddb

[cisco_nd]
homePath   = $SPLUNK_DB/cisco_nd/db
coldPath   = $SPLUNK_DB/cisco_nd/colddb
thawedPath = $SPLUNK_DB/cisco_nd/thaweddb

[cisco_nexus_9k]
homePath   = $SPLUNK_DB/cisco_nexus_9k/db
coldPath   = $SPLUNK_DB/cisco_nexus_9k/colddb
thawedPath = $SPLUNK_DB/cisco_nexus_9k/thaweddb

[netfw]
homePath   = $SPLUNK_DB/netfw/db
coldPath   = $SPLUNK_DB/netfw/colddb
thawedPath = $SPLUNK_DB/netfw/thaweddb

[k8s_network]
homePath   = $SPLUNK_DB/k8s_network/db
coldPath   = $SPLUNK_DB/k8s_network/colddb
thawedPath = $SPLUNK_DB/k8s_network/thaweddb
```

SC4S also needs its other default indexes (`infraops`, `netops` and the
rest listed in the SC4S documentation) to exist.

### Macros

Cisco DC Networking ships `cisco_dc_aci_index`, `cisco_dc_nd_index` and
`cisco_dc_n9k_index`. The two macros below are local; define them in
your own app.

```ini
# macros.conf
[nsx_dfw_fields]
definition = rex "INET6?\s+(?<reason>\S+)\s+(?<dfw_action>[A-Z]+)\s+(?<rule_set>[^/\s]+)/(?<rule_id>\d+)\s+(?<direction>IN|OUT)\s+\d+\s+(?<protocol>TCP|UDP|ICMP|PROTO\s+\d+)" \
| rex "\s(?<src_ip>[0-9A-Fa-f.:]+?)(?:/(?<src_port>\d+))?->(?<dest_ip>[0-9A-Fa-f.:]+?)(?:/(?<dest_port>\d+))?(?:\s|$)"

[fabric_type]
definition = eval fabric_type=case( \
    like(sourcetype, "cisco:dc:aci:%"), "Cisco ACI", \
    like(sourcetype, "cisco:dc:nd:%") OR sourcetype="cisco:dc:mso:syslog", "Cisco Nexus Dashboard", \
    like(sourcetype, "cisco:dc:nexus9k%"), "Cisco Nexus 9000", \
    like(sourcetype, "vmware:nsxlog:%"), "VMware NSX", \
    true(), "Other")
```

### Lookups

Optional lookups that make results easier to act on, all local:

- leaf node ID to pod, rack and site;
- EPG or NSX group to application and owner;
- DFW rule ID to policy name and owner.

---

<a id="field-reference"></a>
## Field Reference

| Field | Where | Documented by |
|---|---|---|
| `component` | `cisco:dc:aci:class`, `cisco:dc:aci:health`, `cisco:dc:nexus9k` | Cisco DC Networking (class or command name) |
| `dn` | ACI classes and health | APIC MIM (distinguished name) |
| `code`, `severity`, `lc`, `ack`, `cause`, `descr` | `component=faultInst` | APIC MIM `faultInst` |
| `mac`, `ip`, `encap` | `component=fvCEp` | APIC MIM `fvCEp` |
| `tDn` | `component=fvRsCEpToPathEp` | APIC MIM `fvRsCEpToPathEp` |
| `srcIp`, `dstIp`, `srcPort`, `dstPort`, `protocol` | `component=acllogDropL3Pkt` | APIC MIM `acllogDropL3Pkt` |
| `user`, `ind`, `affected`, `changeSet` | `component=aaaModLR` | APIC MIM `aaaModLR` |
| `cur`, `name`, `apic_host` | `cisco:dc:aci:health` | Splunk Lantern; `cur` in the APIC MIM `healthInst` |
| `id`, `fabricName`, `node_names`, `signature`, `vendor_severity`, `alertType`, `title`, `src` | `cisco:dc:nd:anomalies`, `cisco:dc:nd:advisories` | Splunk ITSI Content Pack for Cisco Data Center documentation |
| `dfw_action`, `rule_set`, `rule_id`, `direction`, `src_ip`, `dest_ip` | `vmware:nsxlog:dfwpktlogs` | Extracted by the local `nsx_dfw_fields` macro from the Broadcom packet-log format |
| `flow.verdict`, `flow.source.namespace`, `flow.drop_reason_desc` | Hubble export JSON | Cilium documentation |
| `action`, `reporter`, `source_namespace`, `dest_namespace` | Calico flow logs | Calico Enterprise documentation |

---

<a id="sample-events"></a>
## Sample Events

Splunk and Cisco do not publish sample events for the Cisco DC
Networking sourcetypes, so none are shown here; look at your own events.

DFW packet log lines, from the Broadcom NSX documentation:

```
2018-07-03T19:44:09.749Z b6507827 INET match PASS mainrs/1024 IN 52 TCP 192.168.4.3/49627->192.168.4.4/49153 SEW
2018-07-03T19:46:02.338Z 7396c504 INET match DROP mainrs/1024 OUT 52 TCP 192.168.4.3/49676->192.168.4.4/135 SEW
2018-07-06T18:15:49.647Z 028cd586 INET match DROP mainrs/1027 IN 36 PROTO 2 0.0.0.0->224.0.0.1
```

Hubble export line, from the Cilium documentation:

```json
{"flow":{"time":"2023-08-21T12:12:18.510175415Z","verdict":"DROPPED","IP":{"source":"10.244.1.60","destination":"10.244.1.5","ipVersion":"IPv4"},"l4":{"TCP":{"source_port":44916,"destination_port":80,"flags":{"SYN":true}}},"source":{"namespace":"default","pod_name":"xwing"},"destination":{"namespace":"default","pod_name":"deathstar-7848d6c4d5-th9v2"},"node_name":"kind-kind/kind-worker","drop_reason_desc":"POLICY_DENIED"},"node_name":"kind-kind/kind-worker","time":"2023-08-21T12:12:18.510175415Z"}
```

---

<a id="cim-mapping"></a>
## CIM Mapping

| CIM data model | Fabric data | Who maps it |
|---|---|---|
| **Network_Traffic** | NSX DFW packet logs | TA-nsx (community) maps NSX syslog; otherwise your own field aliases and tags |
| **Network_Traffic** | Hubble and Calico flows | Your own field aliases and tags |
| **Change** | APIC `aaaModLR`, Kubernetes NetworkPolicy audit events | Your own eventtypes and tags |
| **Alerts** | ACI faults, Nexus Dashboard anomalies | Your own eventtypes and tags |

Check the Cisco DC Networking package for any eventtypes and tags it
ships (for example `cisco_dc_aci_health`) before writing your own. The
`cimModels` field on each use case says which model its search could use.

---

<a id="compliance"></a>
## Compliance Mapping

| Framework | What fabric data can show |
|---|---|
| **PCI-DSS v4 requirement 1** | Logged DFW or contract decisions between cardholder-data and other zones |
| **NIST 800-53 SC-7, SI-4** | Boundary enforcement and monitoring of east-west traffic |
| **ISO 27001 network security controls** | Segmentation and firewall-change records |
| **NIST 800-207** | East-west allow and deny decisions per workload |

Packet logs only exist for rules with logging enabled, so a count of
blocked traffic is evidence of enforcement only for those rules. Example
for one zone pair (the CIDRs are placeholders):

```spl
index=netfw sourcetype="vmware:nsxlog:dfwpktlogs" earliest=-90d
| `nsx_dfw_fields`
| where cidrmatch("10.20.0.0/16", src_ip) AND cidrmatch("10.10.0.0/16", dest_ip)
| stats count AS logged count(eval(dfw_action="DROP" OR dfw_action="REJECT")) AS blocked
| eval blocked_ratio=round(blocked/logged, 4)
```

---

<a id="dashboards"></a>
## Recommended Dashboard Layouts

Cisco DC Networking ships its own ACI, Nexus Dashboard and Nexus 9000
dashboards; start there. For a cross-fabric view:

| Panel | Source |
|---|---|
| Data arriving per fabric | The Quick Start search |
| ACI active faults by severity | UC-18.1.2 search |
| ACI tenants below the health threshold | Health search above |
| Nexus Dashboard anomalies by fabric and severity | Anomaly search above |
| NSX DFW drops by network pair | DFW search above |
| ACI and NetworkPolicy changes by user | Audit searches above |

---

<a id="itsi"></a>
## ITSI

Splunk publishes a Content Pack for Cisco Data Center for ITSI. Its
documentation shows how to bring Nexus Dashboard anomalies and advisories
into ITSI as alerts, using `fabricName` and the switch name as the entity.
ACI health scores (`cisco:dc:aci:health`, field `cur`) are a natural KPI
source per tenant, bridge domain or EPG.

---

<a id="sizing"></a>
## Sizing and Performance

Volume depends on fabric size, the classes collected and the poll
interval, and nobody publishes reliable per-fabric figures. Measure your
own:

```spl
index=_internal source=*license_usage.log* type=Usage idx IN ("cisco_aci","cisco_nd","cisco_nexus_9k","netfw","infraops")
| timechart span=1d sum(b) AS bytes BY idx
```

Things that drive volume:

- Every `classInfo` poll re-sends every current object. Large classes
  (`fvCEp`, `fvRsCEpToPathEp`, `l1PhysIf`) grow with the fabric.
  Collect only the classes your searches use, and lengthen the interval
  where five minutes is not needed.
- DFW packet logs grow with every rule that has logging enabled. Enable
  logging on the rules you need evidence for rather than on all rules.
- Hubble export can be filtered at the source with
  `hubble.export.static.allowList`, `denyList` and `fieldMask`.

---

<a id="security-hardening"></a>
## Security Hardening

| Risk | Mitigation |
|---|---|
| Collector credentials | Dedicated APIC, Nexus Dashboard and switch users for Splunk; give them only the read privileges the inputs need; rotate passwords |
| TLS verification | The app's `verify_ssl` setting defaults to `False`; turn it on and supply a CA bundle |
| HEC tokens | One token per source, limited to its index |
| Syslog spoofing | Send syslog over TCP or TLS where the device supports it, and restrict which sources SC4S accepts |
| Audit data | Restrict who can read and delete the indexes holding `aaaModLR` and NetworkPolicy audit events |

---

<a id="roadmap"></a>
## Crawl / Walk / Run Roadmap

Each use case in category 18 has a `wave` field. Use the catalogue's
wave filter rather than a list here, which would go out of date.

- **Crawl.** Install Cisco DC Networking and SC4S, enable the default
  ACI inputs and NSX syslog, and turn on fault, health and DFW use cases
  (for example UC-18.1.1, UC-18.1.2, UC-18.2.1).
- **Walk.** Add Nexus Dashboard and Nexus 9000 inputs, custom `classInfo`
  inputs for classes the walk-tier use cases need, and an NSX API poller.
- **Run.** Correlate across fabrics and with server, identity and
  security data; feed ITSI.

---

<a id="validation-checklist"></a>
## Validation Checklist

- [ ] Cisco DC Networking installed on the input host and search heads
- [ ] APIC, Nexus Dashboard and Nexus 9000 accounts added; `verify_ssl` on
- [ ] Indexes exist and the app macros point at them
- [ ] `faultInst` event counts per poll match the APIC fault count
- [ ] `aaaModLR` and `acllog*` events arrive (needs the admin read privilege)
- [ ] SC4S receives NSX syslog; `vmware:nsxlog:dfwpktlogs` events in `netfw`
- [ ] Logging enabled on the DFW rules you need evidence for
- [ ] CNI logs collected by the Splunk OpenTelemetry Collector for Kubernetes
- [ ] Every local sourcetype name you use is written down with the poller or script that produces it

---

<a id="known-limitations"></a>
## Known Limitations

| Limitation | What to do |
|---|---|
| ACI and Nexus Dashboard data is polled (300 seconds by default); events between polls are missed | Use syslog for events that must not be missed |
| Polls repeat current objects | Count distinct `dn` (or `id` for Nexus Dashboard), not events |
| No published sample events for the Cisco DC Networking sourcetypes | Confirm field names with `fieldsummary` before relying on a search |
| No Splunk collector for NSX API data | Run your own poller and name the sourcetypes yourself |
| TA-nsx is community-supported | Test its field mappings against your NSX version |
| DFW packet logs only for rules with logging enabled | Enable logging on the rules that matter |
| NDFC events are not a shipped Nexus Dashboard input | Add a custom Nexus Dashboard input |
| Calico flow-log fields differ by edition | Check your edition's flow-log reference |

---

<a id="troubleshooting"></a>
## Troubleshooting

### No ACI, Nexus Dashboard or Nexus 9000 events

1. Search `index=_internal` for the app name and `ERROR`; look for HTTP
   401 or 403 from the controller or switch.
2. Check that the account's user is not locked or expired and can read
   the classes the input collects.
3. For Nexus 9000, check that NX-API is enabled on the switch.
4. A class with no objects in the fabric writes no events; that is not
   an error.

### Fault or endpoint counts are double

Two inputs, or two accounts for the same fabric, are collecting the same
class. Keep one.

### No NSX DFW events

1. Check that the rules have logging enabled.
2. Check that the ESXi hosts' syslog destination is SC4S and that SC4S
   recognises the source (see the SC4S VMware page).
3. Check that the `netfw` index exists.

### Hubble events lack namespaces

A flow whose endpoint is not a pod has no namespace for that side; the
Cilium documentation's own example shows empty `source` and
`destination` objects. If pod flows lack namespaces too, check that a
`fieldMask` does not drop `source.namespace` and `destination.namespace`.

---

<a id="faq"></a>
## FAQ

**Is there a separate Splunk add-on for ACI and another for Nexus?**
No. Cisco DC Networking (Splunkbase 7777) covers ACI,
Nexus Dashboard, Nexus 9000, Hyperfabric and MDS. The older Cisco ACI
add-on (1897) is deprecated and the Nexus 9k add-on (1917) is archived.

**Cisco DC Networking or my own APIC REST polling?**
Use the app. If a use case needs a class it does not collect, add a
custom `classInfo` input rather than a separate poller, so the data lands
in the same sourcetype with the same field names.

**Is there a Splunk add-on that collects NSX data?**
No. SC4S receives NSX syslog; TA-nsx only maps fields at search time;
NSX API data needs your own poller.

**gNMI or syslog?**
Syslog for events (BGP session changes, vPC failures); gNMI or
model-driven telemetry for counters sampled at a fixed interval.

**How does this relate to Cisco Catalyst Center?**
Catalyst Center manages campus and branch networks and has its own
add-on; see the Catalyst Center guide.

---

<a id="glossary"></a>
## Glossary

| Term | Definition |
|---|---|
| **ACI** | Cisco Application Centric Infrastructure |
| **APIC** | Application Policy Infrastructure Controller, the ACI controller |
| **MIM** | APIC Management Information Model; defines the classes and attributes |
| **DN** | Distinguished name of an APIC object |
| **EPG** | Endpoint group (ACI) |
| **DFW** | NSX Distributed Firewall |
| **EVPN** | Ethernet VPN, a BGP control plane for VXLAN |
| **VXLAN** | Virtual Extensible LAN, an overlay encapsulation |
| **VTEP** | VXLAN tunnel endpoint |
| **vPC** | Virtual port channel (NX-OS) |
| **NDI / NDFC / NDO** | Nexus Dashboard Insights / Fabric Controller / Orchestrator |
| **NX-API** | HTTP API on NX-OS switches |
| **gNMI** | gRPC Network Management Interface |
| **CNI** | Container Network Interface |
| **Hubble** | Cilium's flow observability layer |
| **SC4S** | Splunk Connect for Syslog |

---

<a id="references"></a>
## References

### Splunk

- [Cisco DC Networking (Splunkbase 7777)](https://splunkbase.splunk.com/app/7777)
- [Splunk: Integrated Enterprise Value for Cisco data (Cisco DC Networking source types)](https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data)
- [Splunk ITSI Content Pack for Cisco Data Center: configure Cisco Nexus Dashboard alerts](https://help.splunk.com/en/splunk-it-service-intelligence/content-packs-for-itsi-and-ite/cisco-data-center/1.0/configure-cisco-nexus-dashboard-alerts-for-itsi-4.20.x-and-higher)
- [Splunk Lantern: Troubleshooting cross-domain network problems in minutes](https://lantern.splunk.com/Observability_Use_Cases/Troubleshoot/Troubleshooting_cross-domain_network_problems_in_minutes)
- [Splunk Connect for Syslog: VMware vSphere and NSX](https://splunk.github.io/splunk-connect-for-syslog/latest/sources/vendor/VMWare/vsphere/)
- [Splunk Connect for Syslog: Cisco IOS, NX-OS and ACI](https://splunk.github.io/splunk-connect-for-syslog/latest/sources/vendor/Cisco/cisco_ios/)
- [VMware NSX add-on, TA-nsx (Splunkbase 6805)](https://splunkbase.splunk.com/app/6805)
- [Splunk Add-on for VMware (Splunkbase 3215)](https://splunkbase.splunk.com/app/3215)
- [REST API Modular Input (Splunkbase 1546)](https://splunkbase.splunk.com/app/1546)
- [Splunk OpenTelemetry Collector for Kubernetes](https://github.com/signalfx/splunk-otel-collector-chart)
- [Splunk Connect for Kubernetes (archived, end of support 1 January 2024)](https://github.com/splunk/splunk-connect-for-kubernetes)

### Cisco

- [Cisco APIC Management Information Model Reference: faultInst](https://pubhub.devnetcloud.com/media/apic-mim-ref-311/docs/MO-faultInst.html)
- [Cisco APIC Management Information Model Reference: fvRsCEpToPathEp](https://pubhub.devnetcloud.com/media/apic-mim-ref-311/docs/MO-fvRsCEpToPathEp.html)
- [Cisco APIC Management Information Model Reference: acllogDropL3Pkt](https://pubhub.devnetcloud.com/media/apic-mim-ref-311/docs/MO-acllogDropL3Pkt.html)
- [Cisco APIC Management Information Model Reference: aaaModLR](https://pubhub.devnetcloud.com/media/apic-mim-ref-311/docs/MO-aaaModLR.html)
- [Cisco APIC Faults, Events, and System Messages Management Guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/aci/apic/sw/all/faults/guide/b_APIC_Faults_Errors.html)
- [Cisco ACI System Messages Reference Guide: F0x messages](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/aci/apic/sw/all/syslog/guide/b_ACI_System_Messages_Guide/m-aci-f0x-messages.html)
- [Cisco Nexus 9000 Series NX-OS System Messages Reference, Release 9.3(5)](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/93x/system_messages/n9k_syslog_9_3_5.pdf)
- [Cisco Nexus 9000 Series NX-OS System Routing Messages Reference, Release 10.3(5)M](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/103x/system-messages/n9k-syslogs-routing-10-3-5-m.html)
- [Cisco Live BRKDCN-2911 (2026): Cisco DC Networking syslog sourcetypes](https://www.ciscolive.com/c/dam/r/ciscolive/emea/docs/2026/pdf/BRKDCN-2911.pdf)

### VMware NSX

- [NSX firewall packet logs (log format and examples)](https://techdocs.broadcom.com/us/en/vmware-cis/nsx/nsxt-dc/3-2/administration-guide/security/troubleshooting-firewall/firewall-packet-logs.html)
- [NSX REST API reference](https://developer.broadcom.com/xapis/nsx-t-data-center-rest-api/latest/)

### Kubernetes CNI

- [Cilium: configuring the Hubble exporter](https://docs.cilium.io/en/stable/observability/hubble/configuration/export/)
- [Add On for Cilium (Splunkbase 7349)](https://splunkbase.splunk.com/app/7349)
- [Calico Enterprise flow log data types](https://docs.tigera.io/calico-enterprise/latest/observability/elastic/flow/datatypes)
- [Kubernetes auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)

### Multi-vendor and telemetry

- [Splunk Add-on for Juniper (Splunkbase 2847)](https://splunkbase.splunk.com/app/2847)
- [Arista Networks Telemetry For Splunk (Splunkbase 1918)](https://splunkbase.splunk.com/app/1918)
- [gNMI specification](https://github.com/openconfig/reference/blob/master/rpc/gnmi/gnmi-specification.md)
- [Telegraf gNMI input plugin](https://github.com/influxdata/telegraf/tree/master/plugins/inputs/gnmi)
- [Telegraf Cisco model-driven telemetry input plugin](https://github.com/influxdata/telegraf/tree/master/plugins/inputs/cisco_telemetry_mdt)
- [Telegraf splunkmetric serializer](https://github.com/influxdata/telegraf/tree/master/plugins/serializers/splunkmetric)

---

<a id="contribution"></a>
## Contribution and Feedback

This guide is part of the Splunk Monitoring Use Cases catalogue.

- **Add or fix a use case** — open a pull request against the JSON
  sidecars in `content/cat-18-data-center-fabric-sdn/`.
- **Fix this guide** — open a pull request against
  `docs/guides/datacenter-fabric-sdn.md`. Cite a vendor or Splunk page
  for every add-on, sourcetype, field or message name you add.

The full catalogue is at
[github.com/fenre/splunk-monitoring-use-cases](https://github.com/fenre/splunk-monitoring-use-cases).
