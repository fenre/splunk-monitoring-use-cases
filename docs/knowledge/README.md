# Infrastructure knowledge catalogue

Plain Markdown references for operators. **Not** part of the build.

**Ranking method (2026-12-19 recheck):** For each use case JSON excluding category 25, count a vendor when `splunkbaseApps[].id` (or `Splunkbase NNN` in `app` when no array) resolves to an entry in `data/splunkbase-catalog.json`, then maps to the vendor group via add-on `displayName` / Splunkbase `vendor` (first matching group in a fixed rules list). This does **not** count free-text `spl`/`dataSources` mentions without a Splunkbase link — the earlier regex-over-text table overstated overlap (for example Microsoft ~3132 vs **873** here). A UC can appear in multiple vendor counts when it cites multiple add-ons.

| Rank | Vendor | UC matches (Splunkbase-linked) | Products covered | Status |
|------|--------|----------------------------------|------------------|--------|
| 1 | Splunk (platform/apps) | 2940 | [enterprise-security](splunk/enterprise-security.md) | partial |
| 2 | Microsoft | 879 | [windows-security-log](microsoft/windows-security-log.md) | done |
| 3 | AWS | 757 | [cloudtrail](aws/cloudtrail.md) | partial |
| 4 | Cisco | 712 | [asa-vpn](cisco/asa-vpn.md), [meraki-mx](cisco/meraki-mx.md) | partial |
| 5 | Linux / OpenSSH | 282 | [openssh](linux/openssh.md), [pam-unix](linux/pam-unix.md), [sudo](linux/sudo.md), [systemd-journald-syslog](linux/systemd-journald-syslog.md) | done |
| 6 | ServiceNow | 238 | [itsm-audit](servicenow/itsm-audit.md) | partial |
| 7 | Google Cloud | 165 | [gcp-audit-logging](google/gcp-audit-logging.md) | partial |
| 8 | VMware | 96 | [vsphere](vmware/vsphere.md) | partial |
| 9 | Kubernetes | 42 | [audit-logs](kubernetes/audit-logs.md) | partial |
| 10 | Nozomi | 38 | [guardian](nozomi/guardian.md) | partial |
| 11 | Tenable | 35 | [tenable-io](tenable/tenable-io.md) | partial |
| 12 | Fortinet | 33 | [fortigate](fortinet/fortigate.md) | partial |
| 13 | Citrix | 20 | [virtual-apps-desktops](citrix/virtual-apps-desktops.md) | partial |
| 14 | Zscaler | 20 | [zia](zscaler/zia.md) | partial |
| 15 | BIND / ISC | 20 | [named](bind-isc/named.md) | partial |
| 16 | Akamai | 20 | [siem-integration](akamai/siem-integration.md) | partial |
| 17 | Check Point | 17 | [security-gateway](check-point/security-gateway.md) | partial |
| 18 | McAfee | 17 | [epolicy-orchestrator](mcafee/epolicy-orchestrator.md) | partial |
| 19 | Nutanix | 16 | [prism-central](nutanix/prism-central.md) | partial |
| 20 | Symantec / Broadcom | 15 | [endpoint-protection](symantec-broadcom/endpoint-protection.md) | partial |
| 21 | Cloudflare | 15 | [logpush](cloudflare/logpush.md) | partial |
| 22 | Ubiquiti | 13 | [unifi](ubiquiti/unifi.md) | partial |
| 23 | Apache httpd | 8 | [httpd](apache-httpd/httpd.md) | partial |
| 24 | Qualys | 8 | [vulnerability-management](qualys/vulnerability-management.md) | partial |
| 25 | Okta | 7 | [identity-cloud](okta/identity-cloud.md) | partial |
| 26 | Proofpoint | 6 | [email-security](proofpoint/email-security.md) | partial |
| 27 | Arista | 5 | [eos](arista/eos.md) | partial |
| 28 | F5 | 5 | [big-ip](f5/big-ip.md) | partial |
| 29 | Palo Alto Networks | 4 | [panos](palo-alto/panos.md) | partial |
| 30 | Snowflake | 4 | [snowflake](snowflake/snowflake.md) | partial |
| 31 | GitHub | 3 | [enterprise-audit-log](github/enterprise-audit-log.md) | partial |
| 32 | HPE / Aruba | 3 | [clearpass](hpe-aruba/clearpass.md) | partial |
| 33 | CrowdStrike | 2 | [falcon](crowdstrike/falcon.md) | partial |
| 34 | nginx | 2 | [nginx](nginx/nginx.md) | partial |
| 35 | PostgreSQL | 2 | [postgresql](postgresql/postgresql.md) | partial |
| 36 | Oracle | 1 | [database-audit](oracle/database-audit.md) | partial |
| 37 | HashiCorp | 1 | [vault](hashicorp/vault.md) | partial |
| 38 | MongoDB | 1 | [mongodb](mongodb/mongodb.md) | partial |
| 39 | Dell | 1 | [idrac](dell/idrac.md) | partial |
| 40 | NetApp | 1 | [ontap](netapp/ontap.md) | partial |
| 41 | SonicWall | 1 | [firewall](sonicwall/firewall.md) | partial |
| 42 | Datadog | 1 | [log-forwarding](datadog/log-forwarding.md) | partial |
| 43 | CyberArk | 0 | [privileged-access-manager](cyberark/privileged-access-manager.md) | partial |
| 44 | Juniper | 0 | [junos-syslog](juniper/junos-syslog.md) | partial |
| 45 | SAP | 0 | [sap-netweaver-audit](sap/sap-netweaver-audit.md) | partial |
| 46 | Canonical / Ubuntu | 0 | [ubuntu-system-audit](canonical-ubuntu/ubuntu-system-audit.md) | partial |
| 47 | Infoblox | 0 | [nios](infoblox/nios.md) | partial |
| 48 | Red Hat | 0 | [rhel-audit](red-hat/rhel-audit.md) | partial |
| 49 | Elastic | 0 | [elasticsearch](elastic/elasticsearch.md) | partial |
| 50 | Claroty | 0 | [xdome](claroty/xdome.md) | partial |
| 51 | Alibaba Cloud | 0 | [actiontrail](alibaba-cloud/actiontrail.md) | partial |
| 52 | SUSE | 0 | [suse-manager](suse/suse-manager.md) | partial |
| 53 | Rapid7 | 0 | [insightidr](rapid7/insightidr.md) | partial |
| 54 | Trend Micro | 0 | [vision-one](trend-micro/vision-one.md) | partial |
| 55 | Sophos | 0 | [central](sophos/central.md) | partial |
| 56 | Barracuda | 0 | [email-security-gateway](barracuda/email-security-gateway.md) | partial |

Resume at the first **partial** row with shallow content. **Done** means primary-source verification in this pass (Linux OpenSSH slice + Microsoft Security log only).
