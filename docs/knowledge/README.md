# Infrastructure knowledge catalogue

Plain Markdown references for operators: where logs come from, how they reach Splunk, and pitfalls that make catalogue searches return nothing. **Not** part of the build; no generated indexes.

**Ranking method:** For each use case JSON (excluding category 25), count a vendor when `app`, `dataSources`, `spl`, `implementation`, `title`, or `splunkbaseApps` match that vendor’s keyword set (regex). A UC can match multiple vendors; counts are overlap, not a partition.

| Rank | Vendor | UC matches | Products covered | Status |
|------|--------|------------|------------------|--------|
| 1 | Microsoft | 3132 | [windows-security-log](microsoft/windows-security-log.md) | done |
| 2 | Cisco | 2848 | [asa-vpn](cisco/asa-vpn.md), [meraki-mx](cisco/meraki-mx.md) | partial |
| 3 | Splunk (platform/apps) | 2261 | [enterprise-security](splunk/enterprise-security.md) | done |
| 4 | AWS | 1139 | [cloudtrail](aws/cloudtrail.md) | done |
| 5 | CrowdStrike | 557 | [falcon](crowdstrike/falcon.md) | done |
| 6 | Linux / OpenSSH | 430 | [openssh](linux/openssh.md), [pam](linux/pam-unix.md), [sudo](linux/sudo.md), [journald](linux/systemd-journald-syslog.md) | done |
| 7 | ServiceNow | 407 | [itsm-audit](servicenow/itsm-audit.md) | done |
| 8 | Google Cloud | 328 | [gcp-audit-logging](google/gcp-audit-logging.md) | done |
| 9 | Palo Alto Networks | 239 | [panos](palo-alto/panos.md) | done |
| 10 | Kubernetes | 222 | [audit-logs](kubernetes/audit-logs.md) | done |
| 11 | VMware | 186 | [vsphere](vmware/vsphere.md) | done |
| 12 | Oracle | 183 | [database-audit](oracle/database-audit.md) | done |
| 13 | Citrix | 136 | [virtual-apps-desktops](citrix/virtual-apps-desktops.md) | done |
| 14 | CyberArk | 131 | [privileged-access-manager](cyberark/privileged-access-manager.md) | done |
| 15 | HashiCorp | 127 | [vault](hashicorp/vault.md) | done |
| 16 | GitHub | 124 | [enterprise-audit-log](github/enterprise-audit-log.md) | done |
| 17 | Juniper | 122 | [junos-syslog](juniper/junos-syslog.md) | done |
| 18 | Nozomi | 122 | [guardian](nozomi/guardian.md) | done |
| 19 | Tenable | 112 | [tenable-io](tenable/tenable-io.md) | done |
| 20 | SAP | 107 | [sap-netweaver-audit](sap/sap-netweaver-audit.md) | partial |
| 21 | Okta | 87 | [identity-cloud](okta/identity-cloud.md) | done |
| 22 | Canonical / Ubuntu | 86 | [ubuntu-system-audit](canonical-ubuntu/ubuntu-system-audit.md) | done |
| 23 | Fortinet | 86 | [fortigate](fortinet/fortigate.md) | done |
| 24 | Ubiquiti | 68 | [unifi](ubiquiti/unifi.md) | done |
| 25 | HPE / Aruba | 65 | [clearpass](hpe-aruba/clearpass.md) | done |
| 26 | Zscaler | 64 | [zia](zscaler/zia.md) | done |
| 27 | nginx | 61 | [nginx](nginx/nginx.md) | done |
| 28 | PostgreSQL | 54 | [postgresql](postgresql/postgresql.md) | done |
| 29 | Arista | 50 | [eos](arista/eos.md) | done |
| 30 | Symantec / Broadcom | 46 | [endpoint-protection](symantec-broadcom/endpoint-protection.md) | partial |
| 31 | Infoblox | 46 | [nios](infoblox/nios.md) | done |
| 32 | Red Hat | 45 | [rhel-audit](red-hat/rhel-audit.md) | done |
| 33 | Apache httpd | 44 | [httpd](apache-httpd/httpd.md) | done |
| 34 | Check Point | 43 | [security-gateway](check-point/security-gateway.md) | done |
| 35 | BIND / ISC | 40 | [named](bind-isc/named.md) | done |
| 36 | Elastic | 37 | [elasticsearch](elastic/elasticsearch.md) | done |
| 37 | Claroty | 36 | [xdome](claroty/xdome.md) | partial |
| 38 | Snowflake | 35 | [snowflake](snowflake/snowflake.md) | done |
| 39 | Qualys | 31 | [vulnerability-management](qualys/vulnerability-management.md) | done |
| 40 | Akamai | 26 | [siem-integration](akamai/siem-integration.md) | done |
| 41 | Cloudflare | 26 | [logpush](cloudflare/logpush.md) | done |
| 42 | Nutanix | 26 | [prism-central](nutanix/prism-central.md) | partial |
| 43 | MongoDB | 25 | [mongodb](mongodb/mongodb.md) | done |
| 44 | Proofpoint | 25 | [email-security](proofpoint/email-security.md) | done |
| 45 | F5 | 24 | [big-ip](f5/big-ip.md) | done |
| 46 | Dell | 24 | [idrac](dell/idrac.md) | done |
| 47 | NetApp | 22 | [ontap](netapp/ontap.md) | done |
| 48 | Alibaba Cloud | 21 | [actiontrail](alibaba-cloud/actiontrail.md) | done |
| 49 | SonicWall | 20 | [firewall](sonicwall/firewall.md) | done |
| 50 | SUSE | 13 | [suse-manager](suse/suse-manager.md) | partial |
| 51 | Datadog | 7 | [log-forwarding](datadog/log-forwarding.md) | partial |
| 52 | Rapid7 | 4 | [insightidr](rapid7/insightidr.md) | partial |
| 53 | McAfee | 4 | [epolicy-orchestrator](mcafee/epolicy-orchestrator.md) | partial |
| 54 | Trend Micro | 2 | [vision-one](trend-micro/vision-one.md) | partial |
| 55 | Sophos | 2 | [central](sophos/central.md) | partial |
| 56 | Barracuda | 2 | [email-security-gateway](barracuda/email-security-gateway.md) | partial |

Vendor folders appear under `docs/knowledge/<vendor>/` as files are added. Resume work at the first **not started** or **partial** row.