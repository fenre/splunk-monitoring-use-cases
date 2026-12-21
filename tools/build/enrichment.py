#!/usr/bin/env python3
"""tools.build.enrichment — single SSOT for content enrichment.

This module owns every shared enrichment function, constant, and data
structure used during catalog build: ``EQUIPMENT``, ``CAT_GROUPS``,
``SPLUNK_APPS``, ESCU detection, equipment tagging, pillar assignment,
regulation assignment, narration helpers, etc. ``parse_content`` imports
from here to post-process loaded UC records.

History note: this module was originally extracted from the repository-
root ``build.py`` (the v6 monolith). That root ``build.py`` was retired
in v8.0.0; ``tools/build/build.py`` is the only build entrypoint now,
and this file is its single enrichment source.
"""

import glob
import json
import os
import functools
import re
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
CONTENT_DIR = os.path.join(PROJECT_ROOT, "content")

SITE_BASE_URL = "https://fenre.github.io/splunk-monitoring-use-cases"
RAW_GITHUB_URL = "https://raw.githubusercontent.com/fenre/splunk-monitoring-use-cases/main"


CAT_GROUPS = {
    "infra": [1, 2, 5, 6, 15, 18, 19],
    "security": [9, 10, 17],
    "cloud": [3, 4, 20],
    "app": [7, 8, 11, 12, 13, 14, 16],
    "industry": [21],
    "compliance": [22],
    "business": [23, 24],
    "personal": [25],
}

# Splunk two-pillar strategy: Security / Observability
# Categories that default to "security" when no heuristic matches
PILLAR_SECURITY_CATS = {9, 10, 17}
# Title keywords that indicate a security-relevant use case (matched case-insensitively)
PILLAR_SECURITY_WORDS = [
    "attack",
    "malware",
    "threat",
    "vulnerability",
    "exploit",
    "breach",
    "intrusion",
    "phishing",
    "ransomware",
    "unauthorized",
    "suspicious",
    "abuse",
    "brute force",
    "privilege escalation",
    "ddos",
    "exfiltration",
    "credential",
    "compromise",
    "trojan",
    "botnet",
    "backdoor",
    "rootkit",
    "spyware",
    "injection",
    "evasion",
    "lateral movement",
    "reconnaissance",
    "command and control",
    "c2",
    "data theft",
    "fraud",
    "tampering",
    "insider threat",
    "rogue",
    "anomalous login",
    "impossible travel",
    "kerberoasting",
    "golden ticket",
    "pass-the-hash",
    "mimikatz",
    "zero day",
    "apt",
    "nation-state",
    "wiper",
    "ransomware",
]
# Monitoring type values that indicate observability
PILLAR_OBS_MTYPES = {"performance", "availability", "capacity", "fault", "configuration"}


# Equipment (IT assets) → TA patterns. Used to filter use cases by "what equipment do you have?"
# Each entry: id (slug), label (user-facing), tas (substrings; if any appears in UC's App/TA field, UC is relevant).
# Matching is case-insensitive substring: pattern.lower() in app_ta_field.lower()
EQUIPMENT = [
    {
        "id": "linux",
        "label": "Linux / Unix servers",
        "tas": [
            "Splunk_TA_nix"
        ],
        "kind": "equipment",
        "vendor": "Open Source / Community"
    },
    {
        "id": "windows",
        "label": "Windows servers & workstations",
        "tas": [
            "Splunk_TA_windows"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "macos",
        "label": "macOS",
        "tas": [
            "macOS",
            "Splunk UF for macOS"
        ],
        "kind": "equipment",
        "vendor": "Apple"
    },
    {
        "id": "vmware",
        "label": "VMware",
        "tas": [
            "Splunk_TA_vmware",
            "TA-vmware",
            "VMware",
            "vSphere",
            "ESXi",
            "vCenter"
        ],
        "models": [
            {
                "id": "vsphere",
                "label": "vSphere",
                "tas": [
                    "vSphere",
                    "vsphere"
                ]
            },
            {
                "id": "esxi",
                "label": "ESXi",
                "tas": [
                    "ESXi",
                    "esxi"
                ]
            },
            {
                "id": "vcenter",
                "label": "vCenter",
                "tas": [
                    "vCenter",
                    "vcenter"
                ]
            },
            {
                "id": "ta_vmware",
                "label": "Splunk TA for VMware",
                "tas": [
                    "Splunk_TA_vmware",
                    "TA-vmware"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "VMware"
    },
    {
        "id": "hyperv",
        "label": "Microsoft Hyper-V",
        "tas": [
            "Hyper-V",
            "hyperv",
            "HyperV",
            "Perfmon:HyperV"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "proxmox",
        "label": "Proxmox VE",
        "tas": [
            "Proxmox",
            "proxmox"
        ],
        "kind": "equipment",
        "vendor": "Proxmox"
    },
    {
        "id": "ovirt",
        "label": "oVirt / Red Hat Virtualization",
        "tas": [
            "oVirt",
            "ovirt",
            "RHV",
            "rhv"
        ],
        "kind": "equipment",
        "vendor": "Red Hat"
    },
    {
        "id": "openstack",
        "label": "OpenStack",
        "tas": [
            "OpenStack",
            "openstack"
        ],
        "kind": "equipment",
        "vendor": "OpenInfra Foundation"
    },
    {
        "id": "nutanix",
        "label": "Nutanix",
        "tas": [
            "Nutanix",
            "nutanix",
            "TA-nutanix",
            "Prism"
        ],
        "models": [
            {
                "id": "prism_central",
                "label": "Prism Central",
                "tas": [
                    "Prism Central"
                ]
            },
            {
                "id": "prism_element",
                "label": "Prism Element",
                "tas": [
                    "Prism Element"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Nutanix"
    },
    {
        "id": "vxrail",
        "label": "Dell VxRail",
        "tas": [
            "VxRail",
            "vxrail"
        ],
        "kind": "equipment",
        "vendor": "Dell / VMware"
    },
    {
        "id": "aws",
        "label": "Amazon Web Services (AWS)",
        "tas": [
            "Splunk_TA_aws",
            "AWS",
            "CloudTrail",
            "CloudWatch",
            "cloudwatchlogs"
        ],
        "kind": "equipment",
        "vendor": "Amazon"
    },
    {
        "id": "azure",
        "label": "Microsoft Azure",
        "tas": [
            "Splunk_TA_microsoft-cloudservices",
            "Azure",
            "Azure Monitor",
            "Azure Activity"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "gcp",
        "label": "Google Cloud Platform (GCP)",
        "tas": [
            "Splunk_TA_google-cloudplatform",
            "GCP",
            "Google Cloud"
        ],
        "kind": "equipment",
        "vendor": "Google"
    },
    {
        "id": "oci",
        "label": "Oracle Cloud Infrastructure (OCI)",
        "tas": [
            "Splunk_TA_oracle-cloud-infrastructure",
            "Oracle Cloud Infrastructure",
            "OCI",
            "oci:audit",
            "oci:log"
        ],
        "models": [
            {
                "id": "cloud_guard",
                "label": "OCI Cloud Guard",
                "tas": [
                    "Cloud Guard",
                    "oci:cloudguard"
                ]
            },
            {
                "id": "functions",
                "label": "OCI Functions",
                "tas": [
                    "OCI Functions",
                    "oci:functions"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Oracle"
    },
    {
        "id": "alibaba",
        "label": "Alibaba Cloud",
        "tas": [
            "Splunk_TA_alibaba-cloud",
            "Alibaba Cloud",
            "ActionTrail",
            "alibaba:actiontrail",
            "alibaba:sls"
        ],
        "kind": "equipment",
        "vendor": "Alibaba"
    },
    {
        "id": "kubernetes",
        "label": "Kubernetes",
        "tas": [
            "Kubernetes",
            "Splunk Connect for Kubernetes",
            "SCK",
            "kube-state-metrics",
            "kubelet"
        ],
        "models": [
            {
                "id": "k8s",
                "label": "Kubernetes clusters",
                "tas": [
                    "Kubernetes",
                    "kube-state-metrics",
                    "kubelet"
                ]
            },
            {
                "id": "openshift",
                "label": "OpenShift",
                "tas": [
                    "OpenShift",
                    "openshift"
                ]
            },
            {
                "id": "helm",
                "label": "Helm",
                "tas": [
                    "Helm",
                    "helm"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "docker",
        "label": "Docker",
        "tas": [
            "Docker",
            "docker",
            "Splunk Connect for Docker"
        ],
        "kind": "equipment",
        "vendor": "Docker"
    },
    {
        "id": "argocd",
        "label": "ArgoCD",
        "tas": [
            "ArgoCD",
            "argocd",
            "Argo CD"
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "cisco",
        "label": "Cisco",
        "tas": [
            "Splunk_TA_cisco",
            "Cisco",
            "cisco-firepower",
            "cisco-asa",
            "cisco-ios",
            "cisco-ise",
            "cisco_meraki",
            "Meraki",
            "cisco:ucs",
            "cisco:aci",
            "cisco:sdwan",
            "cisco:ucm",
            "cisco:wlc",
            "Webex",
            "TA-cisco_ios",
            "Cisco Catalyst Add-on",
            "Cisco Meraki Add-on",
            "Cisco Secure Firewall",
            "ThousandEyes",
            "Cisco ThousandEyes App",
            "Cisco Intersight Add-on",
            "cisco:intersight",
            "Cisco DC Networking",
            "cisco:mds",
            "cisco:nexus",
            "cisco:ndfc"
        ],
        "models": [
            {
                "id": "firepower",
                "label": "Cisco Firepower / Secure Firewall",
                "tas": [
                    "Cisco Firepower",
                    "cisco-firepower",
                    "cisco:firepower",
                    "Cisco Secure Firewall"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:firepower*",
                        "cisco:ftd*",
                        "cisco:fmc*",
                        "cisco:estreamer*",
                        "cisco:sfw*",
                        "cisco:secure_firewall*"
                    ],
                    "macros": [
                        "cisco_secure_firewall*",
                        "cisco_firepower*",
                        "cisco_ftd*"
                    ],
                    "cimModels": [
                        "Alerts",
                        "Authentication",
                        "Certificates",
                        "Change",
                        "Intrusion_Detection",
                        "Network_Sessions",
                        "Network_Traffic"
                    ],
                    "references": [
                        "https://splunk.github.io/splunk-add-on-for-cisco-asa/DataTypes/"
                    ]
                }
            },
            {
                "id": "asa",
                "label": "Cisco ASA",
                "tas": [
                    "Splunk_TA_cisco-asa",
                    "Cisco ASA",
                    "cisco-asa",
                    "cisco:asa"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:asa*",
                        "cisco:pix*",
                        "cisco:fwsm*"
                    ],
                    "macros": [
                        "cisco_asa*"
                    ],
                    "cimModels": [
                        "Alerts",
                        "Authentication",
                        "Certificates",
                        "Change",
                        "Intrusion_Detection",
                        "Network_Sessions",
                        "Network_Traffic"
                    ],
                    "references": [
                        "https://splunk.github.io/splunk-add-on-for-cisco-asa/DataTypes/"
                    ]
                }
            },
            {
                "id": "ios",
                "label": "Cisco IOS / Catalyst / ISR / ASR",
                "tas": [
                    "TA-cisco_ios",
                    "Cisco IOS",
                    "cisco-ios",
                    "cisco:ios",
                    "cisco:iosxe"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://splunk.github.io/splunk-connect-for-syslog/latest/sources/vendor/Cisco/cisco_ios/",
                        "https://lantern.splunk.com/Data_Sources/Cisco"
                    ],
                    "cimModels": [
                        "Change",
                        "Network_Traffic"
                    ],
                    "sourcetypes": [
                        "cisco:ios*",
                        "cisco:xr*",
                        "cisco:xe*",
                        "cisco:telemetry*",
                        "switch_cisco"
                    ],
                    "macros": [
                        "cisco_networks*",
                        "cisco_ios*"
                    ]
                }
            },
            {
                "id": "ise",
                "label": "Cisco ISE",
                "tas": [
                    "Splunk_TA_cisco-ise",
                    "Cisco ISE",
                    "cisco-ise",
                    "cisco:ise"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:ise*"
                    ],
                    "macros": [
                        "cisco_ise*"
                    ],
                    "cimModels": [
                        "Alerts",
                        "Authentication",
                        "Change",
                        "Inventory",
                        "Network_Traffic"
                    ],
                    "references": [
                        "https://splunk.github.io/splunk-add-on-for-cisco-identity-services/Sourcetypes/"
                    ]
                }
            },
            {
                "id": "meraki",
                "label": "Cisco Meraki",
                "tas": [
                    "Cisco Meraki Add-on",
                    "Cisco Meraki",
                    "Meraki",
                    "cisco_meraki",
                    "meraki"
                ],
                "evidence": {
                    "sourcetypes": [
                        "meraki",
                        "meraki:*",
                        "cisco:meraki*"
                    ],
                    "indexes": [
                        "meraki*",
                        "cisco_meraki*"
                    ],
                    "macros": [
                        "meraki*",
                        "cisco_meraki*"
                    ],
                    "cimModels": [
                        "Alerts",
                        "Authentication",
                        "Change",
                        "Malware",
                        "Network_Sessions"
                    ],
                    "references": [
                        "https://splunk.github.io/splunk-add-on-for-cisco-meraki/Sourcetypes/"
                    ]
                }
            },
            {
                "id": "ucs",
                "label": "Cisco UCS",
                "tas": [
                    "Splunk_TA_cisco-ucs",
                    "Cisco UCS",
                    "cisco:ucs",
                    "UCS Manager"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://splunk.github.io/splunk-add-on-for-cisco-ucs/Sources/"
                    ],
                    "cimModels": [
                        "Inventory",
                        "Performance"
                    ],
                    "sourcetypes": [
                        "cisco:ucs*",
                        "ucsm:*",
                        "cisco:infraops",
                        "ta_cisco_ucs"
                    ],
                    "indexes": [
                        "cisco_ucs*"
                    ]
                }
            },
            {
                "id": "hyperflex",
                "label": "Cisco HyperFlex",
                "tas": [
                    "cisco:hyperflex",
                    "Cisco HyperFlex",
                    "HyperFlex"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:hyperflex*",
                        "hyperflex:*"
                    ],
                    "indexes": [
                        "cisco_hyperflex*"
                    ]
                }
            },
            {
                "id": "intersight",
                "label": "Cisco Intersight",
                "tas": [
                    "Cisco Intersight Add-on",
                    "cisco:intersight",
                    "Intersight"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:intersight*"
                    ],
                    "indexes": [
                        "cisco_intersight*",
                        "intersight"
                    ]
                }
            },
            {
                "id": "aci",
                "label": "Cisco ACI",
                "tas": [
                    "cisco:aci",
                    "Cisco ACI",
                    "APIC",
                    "TA_cisco-ACI"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:aci*",
                        "cisco:apic*",
                        "cisco:dc:aci:*"
                    ],
                    "indexes": [
                        "cisco_aci*"
                    ]
                }
            },
            {
                "id": "nexus",
                "label": "Cisco Nexus / NDFC / MDS",
                "tas": [
                    "cisco:nexus",
                    "cisco:mds",
                    "cisco:ndfc",
                    "Cisco DC Networking",
                    "NDFC",
                    "NX-OS"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:nexus*",
                        "cisco:nxos*",
                        "cisco:nx-os*",
                        "cisco:mds*",
                        "cisco:ndfc*",
                        "cisco:ndi*",
                        "cisco:nd:*",
                        "cisco:dcnm*",
                        "cisco:dc:nexus9k*",
                        "cisco:dc:nd:*"
                    ],
                    "indexes": [
                        "cisco_dc*",
                        "cisco_nexus*"
                    ]
                }
            },
            {
                "id": "ndo",
                "label": "Cisco Nexus Dashboard Orchestrator (MSO)",
                "tas": [
                    "cisco:mso",
                    "cisco:ndo",
                    "Nexus Dashboard Orchestrator",
                    "Multi-Site Orchestrator"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:mso*",
                        "cisco:ndo*",
                        "cisco:dc:mso:*"
                    ]
                }
            },
            {
                "id": "sdwan",
                "label": "Cisco SD-WAN / vManage",
                "tas": [
                    "cisco:sdwan",
                    "Cisco SD-WAN",
                    "vManage",
                    "Catalyst SD-WAN"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://www.cisco.com/c/en/us/solutions/collateral/enterprise-networks/sd-wan/sd-wan-splunk-integration-ug.html"
                    ],
                    "sourcetypes": [
                        "cisco:sdwan*",
                        "cisco:vmanage*",
                        "cisco:viptela*"
                    ],
                    "indexes": [
                        "cisco_sdwan*"
                    ],
                    "macros": [
                        "cisco_sd_wan*",
                        "cisco_sdwan*"
                    ]
                }
            },
            {
                "id": "catalyst_center",
                "label": "Cisco Catalyst Center",
                "tas": [
                    "Cisco Catalyst Add-on",
                    "cisco:dnac",
                    "Catalyst Center",
                    "DNA Center",
                    "DNAC"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:dnac*",
                        "cisco:catalyst_center*",
                        "cisco:catc*"
                    ],
                    "indexes": [
                        "catalyst",
                        "cisco_catalyst*",
                        "cisco_dnac*"
                    ]
                }
            },
            {
                "id": "wlc",
                "label": "Cisco WLC / Catalyst 9800",
                "tas": [
                    "cisco:wlc",
                    "Cisco WLC",
                    "WLC"
                ],
                "evidence": {
                    "references": [
                        "https://splunk.github.io/splunk-connect-for-syslog/latest/sources/vendor/Cisco/cisco_ios/"
                    ],
                    "sourcetypes": [
                        "cisco:wlc*"
                    ]
                }
            },
            {
                "id": "ucm",
                "label": "Cisco UCM / Unified Communications",
                "tas": [
                    "cisco:ucm",
                    "Cisco UCM",
                    "UCM CDR",
                    "CUCM"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://sideviewapps.com/documentation/cisco-cdr-reporting-analytics-installation-step-3-data-collection"
                    ],
                    "sourcetypes": [
                        "cisco:ucm*",
                        "cisco:cucm*",
                        "cisco:cdr*",
                        "cisco_cdr*",
                        "cisco:voip:cdr",
                        "cisco:voip:cmr",
                        "ciscoucm:*",
                        "cucm_cdr",
                        "cucm_cmr"
                    ],
                    "indexes": [
                        "cisco_cdr"
                    ]
                }
            },
            {
                "id": "unity",
                "label": "Cisco Unity Connection",
                "tas": [
                    "cisco:unity",
                    "Cisco Unity",
                    "Unity Connection"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:unity*",
                        "cisco:cuc",
                        "cisco:cuc:*",
                        "cisco:voip:unity"
                    ]
                }
            },
            {
                "id": "imp",
                "label": "Cisco Unified IM and Presence",
                "tas": [
                    "cisco:imp",
                    "Cisco IM and Presence",
                    "Cisco IM&P",
                    "Unified Presence"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:imp*",
                        "cisco:cup*"
                    ]
                }
            },
            {
                "id": "webex",
                "label": "Cisco Webex",
                "tas": [
                    "Webex",
                    "webex",
                    "ta_cisco_webex"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "webex*",
                        "cisco:webex*",
                        "wxcc:*"
                    ],
                    "indexes": [
                        "webex*",
                        "cisco_webex*"
                    ]
                }
            },
            {
                "id": "spaces",
                "label": "Cisco Spaces",
                "tas": [
                    "Cisco Spaces",
                    "cisco:spaces",
                    "cisco_spaces",
                    "Spaces Add-On"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:spaces*"
                    ],
                    "indexes": [
                        "cisco_spaces*"
                    ]
                }
            },
            {
                "id": "thousandeyes",
                "label": "Cisco ThousandEyes",
                "tas": [
                    "ThousandEyes",
                    "thousandeyes",
                    "Cisco ThousandEyes App"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:thousandeyes*",
                        "ciscothousandeyes:*",
                        "thousandeyes*"
                    ],
                    "indexes": [
                        "thousandeyes*",
                        "cisco_thousandeyes*"
                    ],
                    "macros": [
                        "stream_index",
                        "event_index",
                        "path_viz_index",
                        "activity_index"
                    ],
                    "references": [
                        "https://docs.thousandeyes.com/product-documentation/integration-guides/custom-built-integrations/splunk-app/configuration",
                        "https://docs.thousandeyes.com/product-documentation/integration-guides/custom-built-integrations/splunk-app/inputs"
                    ]
                }
            },
            {
                "id": "cyber_vision",
                "label": "Cisco Cyber Vision",
                "tas": [
                    "Cisco Cyber Vision",
                    "cisco-cybervision",
                    "cisco-cyber-vision",
                    "cisco_cyber_vision"
                ],
                "evidence": {
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ],
                    "sourcetypes": [
                        "cisco:cybervision*",
                        "cisco:cyber_vision*",
                        "cisco:cyber-vision*"
                    ],
                    "indexes": [
                        "cisco_cybervision*",
                        "cisco_cyber_vision*",
                        "cybervision"
                    ]
                }
            },
            {
                "id": "duo",
                "label": "Cisco Duo",
                "tas": [
                    "Cisco Duo",
                    "Duo Security",
                    "Duo Splunk Connector"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:duo*",
                        "duo:*"
                    ],
                    "indexes": [
                        "duo",
                        "cisco_duo*"
                    ],
                    "macros": [
                        "cisco_duo*"
                    ],
                    "cimModels": [
                        "Authentication"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://research.splunk.com/sources/38e22de6-8b6b-449c-ae26-a640c88ff7f9/",
                        "https://lantern.splunk.com/Security_Use_Cases/Advanced_Threat_Detection/Improving_your_SOC_operations_with_Cisco_Security_Cloud_integrations"
                    ]
                }
            },
            {
                "id": "umbrella",
                "label": "Cisco Umbrella / Secure Access",
                "tas": [
                    "Cisco Umbrella",
                    "Cisco Secure Access Add-on",
                    "Umbrella TA"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:umbrella:*",
                        "cisco:cloud_security:*",
                        "cisco:secure_access:*",
                        "opendns:*"
                    ],
                    "macros": [
                        "cisco_umbrella*",
                        "cisco_secure_access*"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://developer.cisco.com/docs/cloud-security/cisco-cloud-security-app-for-splunk/"
                    ]
                }
            },
            {
                "id": "secure_email",
                "label": "Cisco Secure Email Gateway (ESA)",
                "tas": [
                    "Splunk Add-on for Cisco ESA",
                    "Cisco ESA",
                    "Cisco Secure Email",
                    "IronPort"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:esa*"
                    ],
                    "macros": [
                        "cisco_esa*"
                    ],
                    "cimModels": [
                        "Alerts",
                        "Authentication",
                        "Change",
                        "Email",
                        "Malware",
                        "Network_Sessions",
                        "Network_Traffic",
                        "Web"
                    ],
                    "references": [
                        "https://splunk.github.io/splunk-add-on-for-cisco-esa/Datatypes/",
                        "https://splunk.github.io/splunk-add-on-for-cisco-esa/Releasenotes/"
                    ]
                }
            },
            {
                "id": "isovalent",
                "label": "Cisco Isovalent",
                "tas": [
                    "Cisco Isovalent",
                    "Isovalent"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:isovalent*"
                    ],
                    "macros": [
                        "cisco_isovalent*"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "secure_client",
                "label": "Cisco Secure Client (AnyConnect) / NVM",
                "tas": [
                    "Cisco Secure Client",
                    "Cisco Network Visibility Module",
                    "Cisco NVM",
                    "AnyConnect NVM"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:nvm:*",
                        "cisco_anyconnect:*"
                    ],
                    "macros": [
                        "cisco_network_visibility_module*"
                    ],
                    "cimModels": [
                        "Endpoint",
                        "Network_Traffic"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data",
                        "https://research.splunk.com/sources/d49bcd3c-da06-41c6-b33e-8b8d23078f68/",
                        "https://www.splunk.com/en_us/blog/security/cisco-network-visibility-module-nvm-splunk-endpoint-security-insights.html"
                    ]
                }
            },
            {
                "id": "ai_defense",
                "label": "Cisco AI Defense",
                "tas": [
                    "Cisco AI Defense"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:ai:defense*"
                    ],
                    "macros": [
                        "cisco_ai_defense*"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "secure_endpoint",
                "label": "Cisco Secure Endpoint",
                "tas": [
                    "Cisco Secure Endpoint",
                    "AMP for Endpoints",
                    "TA-cisco-amp4e"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:se",
                        "cisco:se:*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf",
                        "https://developer.cisco.com/docs/secure-endpoint/"
                    ]
                }
            },
            {
                "id": "xdr",
                "label": "Cisco XDR",
                "tas": [
                    "Cisco XDR"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:xdr:*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf",
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "secure_network_analytics",
                "label": "Cisco Secure Network Analytics",
                "tas": [
                    "Secure Network Analytics",
                    "Stealthwatch",
                    "cisco_sna_app"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:sna",
                        "cisco:sna:*",
                        "stealthwatch:*"
                    ],
                    "indexes": [
                        "cisco_sna"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf",
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "secure_workload",
                "label": "Cisco Secure Workload",
                "tas": [
                    "Cisco Secure Workload",
                    "Tetration"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:secure:workload*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf"
                    ]
                }
            },
            {
                "id": "multicloud_defense",
                "label": "Cisco Multicloud Defense",
                "tas": [
                    "Cisco Multicloud Defense"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:multicloud:defense*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf",
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "email_threat_defense",
                "label": "Cisco Secure Email Threat Defense",
                "tas": [
                    "Email Threat Defense"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:etd",
                        "cisco:etd:*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf"
                    ]
                }
            },
            {
                "id": "secure_malware_analytics",
                "label": "Cisco Secure Malware Analytics",
                "tas": [
                    "Secure Malware Analytics",
                    "Threat Grid"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:sma:*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf"
                    ]
                }
            },
            {
                "id": "identity_intelligence",
                "label": "Cisco Identity Intelligence",
                "tas": [
                    "Cisco Identity Intelligence"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:cii",
                        "cisco:cii:*"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf"
                    ]
                }
            },
            {
                "id": "vulnerability_intelligence",
                "label": "Cisco Vulnerability Intelligence",
                "tas": [
                    "Cisco Vulnerability Intelligence"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:cvi",
                        "cisco:cvi:*"
                    ],
                    "indexes": [
                        "cisco_cvi"
                    ],
                    "references": [
                        "https://www.cisco.com/c/en/us/td/docs/security/cisco-secure-cloud-app/user-guide/cisco-security-cloud-user-guide.pdf"
                    ]
                }
            },
            {
                "id": "endpoint_visibility_module",
                "label": "Cisco Endpoint Visibility Module",
                "tas": [
                    "Endpoint Visibility Module"
                ],
                "evidence": {
                    "sourcetypes": [
                        "cisco:evm:*"
                    ],
                    "references": [
                        "https://help.splunk.com/en/splunk-cloud-platform/get-started/get-data-in/10.5.2605/cisco-source-type-benefit/integrated-enterprise-value-for-cisco-data"
                    ]
                }
            },
            {
                "id": "hypershield",
                "label": "Cisco Hypershield",
                "tas": [
                    "Hypershield"
                ]
            },
            {
                "id": "hyperfabric",
                "label": "Cisco Nexus Hyperfabric",
                "tas": [
                    "Hyperfabric"
                ]
            },
            {
                "id": "industrial_ethernet",
                "label": "Cisco Industrial Ethernet (Catalyst IE)",
                "tas": [
                    "Cisco Industrial Ethernet",
                    "Catalyst IE"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Cisco",
        "evidence": {
            "sourcetypes": [
                "cisco:*",
                "cisco_*",
                "meraki*",
                "webex*",
                "thousandeyes*",
                "duo*",
                "umbrella*",
                "opendns:*",
                "ciscoucm:*",
                "ciscothousandeyes:*",
                "stealthwatch*",
                "switch_cisco",
                "syslog:cisco*",
                "snmp:cisco*"
            ],
            "indexes": [
                "cisco*",
                "meraki*",
                "webex*"
            ],
            "macros": [
                "cisco_*",
                "meraki*"
            ]
        }
    },
    {
        "id": "paloalto",
        "label": "Palo Alto Networks",
        "tas": [
            "Splunk_TA_paloalto",
            "Palo Alto",
            "GlobalProtect",
            "Prisma",
            "palo_alto",
            "palo-alto",
            "paloaltonetworks",
            "Palo Alto Networks"
        ],
        "models": [
            {
                "id": "pan_firewall",
                "label": "Palo Alto Firewall / PAN-OS",
                "tas": [
                    "Splunk_TA_paloalto",
                    "Palo Alto",
                    "PAN-OS",
                    "paloalto"
                ]
            },
            {
                "id": "globalprotect",
                "label": "GlobalProtect",
                "tas": [
                    "GlobalProtect",
                    "globalprotect"
                ]
            },
            {
                "id": "prisma",
                "label": "Prisma Access",
                "tas": [
                    "Prisma",
                    "prisma"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Palo Alto Networks"
    },
    {
        "id": "fortinet",
        "label": "Fortinet",
        "tas": [
            "Fortinet",
            "FortiGate",
            "Splunk_TA_fortinet",
            "TA-fortinet_fortigate"
        ],
        "models": [
            {
                "id": "fortigate",
                "label": "FortiGate",
                "tas": [
                    "FortiGate",
                    "fortigate",
                    "Splunk_TA_fortinet",
                    "TA-fortinet_fortigate"
                ]
            },
            {
                "id": "fortianalyzer",
                "label": "FortiAnalyzer",
                "tas": [
                    "FortiAnalyzer",
                    "fortianalyzer"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Fortinet"
    },
    {
        "id": "f5",
        "label": "F5",
        "tas": [
            "Splunk_TA_f5-bigip",
            "F5",
            "BIG-IP",
            "f5-bigip"
        ],
        "models": [
            {
                "id": "bigip",
                "label": "F5 BIG-IP",
                "tas": [
                    "Splunk_TA_f5-bigip",
                    "BIG-IP",
                    "f5-bigip",
                    "bigip"
                ]
            },
            {
                "id": "asm",
                "label": "F5 ASM",
                "tas": [
                    "ASM",
                    "f5-bigip (ASM)"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "F5"
    },
    {
        "id": "citrix",
        "label": "Citrix",
        "tas": [
            "Splunk_TA_citrix-netscaler",
            "citrix",
            "NetScaler",
            "uberAgent",
            "uberAgent UXM",
            "TA-XD7-Broker",
            "TA-XD7-VDA",
            "citrix:broker",
            "citrix:vda",
            "citrix:netscaler",
            "Citrix Monitor Service",
            "citrix:pvs",
            "citrix:cloudconnector"
        ],
        "models": [
            {
                "id": "netscaler",
                "label": "Citrix NetScaler / ADC",
                "tas": [
                    "Splunk_TA_citrix-netscaler",
                    "citrix:netscaler",
                    "NetScaler",
                    "netscaler",
                    "Citrix ADC",
                    "NITRO API"
                ]
            },
            {
                "id": "cvad",
                "label": "Citrix Virtual Apps & Desktops",
                "tas": [
                    "TA-XD7-Broker",
                    "TA-XD7-VDA",
                    "citrix:broker",
                    "citrix:vda",
                    "CVAD",
                    "XenDesktop",
                    "XenApp",
                    "Citrix Monitor Service"
                ]
            },
            {
                "id": "uberagent",
                "label": "uberAgent (Citrix)",
                "tas": [
                    "uberAgent",
                    "uberAgent UXM",
                    "uberAgent ESA",
                    "uberAgent:Session",
                    "uberAgent:Logon",
                    "uberAgent:Application",
                    "uberAgent:Process",
                    "uberAgent:Browser",
                    "uberAgent:CitrixSite",
                    "uberAgent:CitrixADC",
                    "uberAgent:ESA"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Citrix"
    },
    {
        "id": "checkpoint",
        "label": "Check Point",
        "tas": [
            "Check Point",
            "checkpoint",
            "CheckPoint",
            "cp_log"
        ],
        "kind": "equipment",
        "vendor": "Check Point"
    },
    {
        "id": "nsx",
        "label": "VMware NSX",
        "tas": [
            "NSX",
            "nsx",
            "vmware_nsx_addon",
            "NSX-T"
        ],
        "models": [
            {
                "id": "manager",
                "label": "NSX Manager",
                "tas": [
                    "NSX Manager"
                ]
            },
            {
                "id": "edge",
                "label": "NSX Edge",
                "tas": [
                    "NSX Edge",
                    "edge transport node",
                    "Tier-0 gateway",
                    "Tier-1 gateway"
                ]
            },
            {
                "id": "dfw",
                "label": "NSX Distributed Firewall",
                "tas": [
                    "Distributed Firewall",
                    "dfwpktlogs"
                ]
            },
            {
                "id": "transport_node",
                "label": "NSX Host Transport Node",
                "tas": [
                    "host transport node",
                    "transport node"
                ]
            },
            {
                "id": "intelligence",
                "label": "NSX Intelligence",
                "tas": [
                    "NSX Intelligence"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "VMware"
    },
    {
        "id": "infoblox",
        "label": "Infoblox",
        "tas": [
            "Splunk_TA_infoblox",
            "Infoblox",
            "infoblox"
        ],
        "models": [
            {
                "id": "dns",
                "label": "Infoblox DNS",
                "tas": [
                    "Infoblox DNS"
                ]
            },
            {
                "id": "dhcp",
                "label": "Infoblox DHCP",
                "tas": [
                    "Infoblox DHCP"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Infoblox"
    },
    {
        "id": "netflow",
        "label": "NetFlow / sFlow",
        "tas": [
            "NetFlow",
            "netflow",
            "sFlow",
            "sflow"
        ],
        "models": [
            {
                "id": "netflow",
                "label": "NetFlow",
                "tas": [
                    "NetFlow",
                    "netflow"
                ]
            },
            {
                "id": "sflow",
                "label": "sFlow",
                "tas": [
                    "sFlow",
                    "sflow"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "IETF / Multi-vendor"
    },
    {
        "id": "snmp",
        "label": "SNMP",
        "tas": [
            "SNMP",
            "snmp",
            "SC4SNMP"
        ],
        "models": [
            {
                "id": "trap",
                "label": "SNMP (generic)",
                "tas": [
                    "SNMP",
                    "snmp"
                ]
            },
            {
                "id": "pdu",
                "label": "PDU / power",
                "tas": [
                    "PDU",
                    "PDU-MIB",
                    "pdu"
                ]
            },
            {
                "id": "ups",
                "label": "UPS",
                "tas": [
                    "UPS",
                    "UPS-MIB",
                    "ups"
                ]
            },
            {
                "id": "apc",
                "label": "APC / Schneider Electric",
                "tas": [
                    "APC",
                    "PowerNet-MIB",
                    "InRow",
                    "AirIR"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "IETF / Multi-vendor"
    },
    {
        "id": "syslog",
        "label": "Syslog (generic)",
        "tas": [
            "Splunk_TA_syslog",
            "Syslog",
            "syslog"
        ],
        "kind": "equipment",
        "vendor": "IETF / Multi-vendor"
    },
    {
        "id": "apache",
        "label": "Apache HTTP Server",
        "tas": [
            "Splunk_TA_apache",
            "apache"
        ],
        "models": [
            {
                "id": "httpd",
                "label": "Apache httpd",
                "tas": [
                    "Splunk_TA_apache",
                    "apache",
                    "httpd"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "nginx",
        "label": "NGINX",
        "tas": [
            "TA-nginx",
            "nginx",
            "NGINX"
        ],
        "models": [
            {
                "id": "open",
                "label": "NGINX Open Source",
                "tas": [
                    "TA-nginx",
                    "nginx",
                    "NGINX"
                ]
            },
            {
                "id": "plus",
                "label": "NGINX Plus",
                "tas": [
                    "NGINX Plus",
                    "nginx plus"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "F5"
    },
    {
        "id": "iis",
        "label": "Microsoft IIS",
        "tas": [
            "IIS",
            "Microsoft IIS",
            "Splunk Add-on for Microsoft IIS"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "haproxy",
        "label": "HAProxy",
        "tas": [
            "HAProxy",
            "haproxy"
        ],
        "kind": "equipment",
        "vendor": "HAProxy Technologies"
    },
    {
        "id": "traefik",
        "label": "Traefik",
        "tas": [
            "Traefik",
            "traefik"
        ],
        "kind": "equipment",
        "vendor": "Traefik Labs"
    },
    {
        "id": "tomcat",
        "label": "Apache Tomcat",
        "tas": [
            "Tomcat",
            "tomcat",
            "Catalina"
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "jboss",
        "label": "WildFly / JBoss",
        "tas": [
            "WildFly",
            "JBoss",
            "wildfly",
            "jboss"
        ],
        "kind": "equipment",
        "vendor": "Red Hat"
    },
    {
        "id": "phpfpm",
        "label": "PHP-FPM",
        "tas": [
            "PHP-FPM",
            "php-fpm",
            "phpfpm"
        ],
        "kind": "equipment",
        "vendor": "PHP Group"
    },
    {
        "id": "varnish",
        "label": "Varnish Cache",
        "tas": [
            "Varnish",
            "varnish"
        ],
        "kind": "equipment",
        "vendor": "Varnish Software"
    },
    {
        "id": "squid",
        "label": "Squid Proxy",
        "tas": [
            "Squid",
            "squid"
        ],
        "kind": "equipment",
        "vendor": "Squid Project"
    },
    {
        "id": "memcached",
        "label": "Memcached",
        "tas": [
            "Memcached",
            "memcached"
        ],
        "kind": "equipment",
        "vendor": "Memcached"
    },
    {
        "id": "envoy",
        "label": "Envoy Proxy",
        "tas": [
            "Envoy",
            "envoy"
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "db_connect",
        "label": "Splunk DB Connect",
        "tas": [
            "DB Connect",
            "splunk_app_db_connect"
        ],
        "kind": "splunk-platform",
        "vendor": "Splunk"
    },
    {
        "id": "mssql",
        "label": "Microsoft SQL Server",
        "tas": [
            "Splunk_TA_microsoft-sqlserver",
            "microsoft-sqlserver",
            "SQL Server"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "oracle",
        "label": "Oracle Database",
        "tas": [
            "Splunk_TA_oracle",
            "Oracle"
        ],
        "models": [
            {
                "id": "oracle_db",
                "label": "Oracle Database",
                "tas": [
                    "Oracle",
                    "oracle",
                    "tablespace"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Oracle"
    },
    {
        "id": "postgresql",
        "label": "PostgreSQL",
        "tas": [
            "PostgreSQL",
            "postgresql",
            "PgBouncer",
            "pgbouncer"
        ],
        "models": [
            {
                "id": "pg",
                "label": "PostgreSQL",
                "tas": [
                    "PostgreSQL",
                    "postgresql"
                ]
            },
            {
                "id": "pgbouncer",
                "label": "PgBouncer",
                "tas": [
                    "PgBouncer",
                    "pgbouncer"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "PostgreSQL Global Development Group"
    },
    {
        "id": "mysql",
        "label": "MySQL / MariaDB",
        "tas": [
            "MySQL",
            "mysql",
            "MariaDB",
            "mariadb",
            "InnoDB"
        ],
        "kind": "equipment",
        "vendor": "Oracle"
    },
    {
        "id": "mongodb",
        "label": "MongoDB",
        "tas": [
            "MongoDB",
            "mongodb",
            "mongosh"
        ],
        "models": [
            {
                "id": "mongod",
                "label": "MongoDB Server",
                "tas": [
                    "MongoDB",
                    "mongodb",
                    "mongosh"
                ]
            },
            {
                "id": "wiredtiger",
                "label": "WiredTiger",
                "tas": [
                    "WiredTiger",
                    "wiredtiger"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "MongoDB"
    },
    {
        "id": "redis",
        "label": "Redis",
        "tas": [
            "Redis",
            "redis"
        ],
        "kind": "equipment",
        "vendor": "Redis"
    },
    {
        "id": "elasticsearch",
        "label": "Elasticsearch / OpenSearch",
        "tas": [
            "Elasticsearch",
            "elasticsearch",
            "ES REST API",
            "OpenSearch"
        ],
        "models": [
            {
                "id": "es",
                "label": "Elasticsearch",
                "tas": [
                    "Elasticsearch",
                    "elasticsearch",
                    "ES REST API"
                ]
            },
            {
                "id": "opensearch",
                "label": "OpenSearch",
                "tas": [
                    "OpenSearch",
                    "opensearch"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Elastic"
    },
    {
        "id": "clickhouse",
        "label": "ClickHouse",
        "tas": [
            "ClickHouse",
            "clickhouse"
        ],
        "kind": "equipment",
        "vendor": "ClickHouse"
    },
    {
        "id": "cassandra",
        "label": "Apache Cassandra",
        "tas": [
            "Cassandra",
            "cassandra",
            "nodetool"
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "snowflake",
        "label": "Snowflake",
        "tas": [
            "Snowflake",
            "snowflake"
        ],
        "kind": "equipment",
        "vendor": "Snowflake"
    },
    {
        "id": "kafka",
        "label": "Apache Kafka",
        "tas": [
            "TA-kafka",
            "Kafka",
            "kafka",
            "Splunk Connect for Kafka"
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "rabbitmq",
        "label": "RabbitMQ",
        "tas": [
            "RabbitMQ",
            "rabbitmq"
        ],
        "kind": "equipment",
        "vendor": "Broadcom"
    },
    {
        "id": "activemq",
        "label": "Apache ActiveMQ",
        "tas": [
            "ActiveMQ",
            "activemq"
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "zookeeper",
        "label": "Apache ZooKeeper",
        "tas": [
            "ZooKeeper",
            "zookeeper"
        ],
        "kind": "equipment",
        "vendor": "Apache Software Foundation"
    },
    {
        "id": "hashicorp",
        "label": "HashiCorp",
        "tas": [
            "Vault",
            "Consul",
            "Nomad",
            "HashiCorp",
            "Terraform"
        ],
        "models": [
            {
                "id": "vault",
                "label": "HashiCorp Vault",
                "tas": [
                    "Vault"
                ]
            },
            {
                "id": "consul",
                "label": "HashiCorp Consul",
                "tas": [
                    "Consul"
                ]
            },
            {
                "id": "nomad",
                "label": "HashiCorp Nomad",
                "tas": [
                    "Nomad"
                ]
            },
            {
                "id": "terraform",
                "label": "Terraform",
                "tas": [
                    "Terraform",
                    "terraform"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "HashiCorp"
    },
    {
        "id": "netapp",
        "label": "NetApp",
        "tas": [
            "TA-netapp_ontap",
            "NetApp",
            "netapp",
            "ONTAP"
        ],
        "kind": "equipment",
        "vendor": "NetApp"
    },
    {
        "id": "pure_storage",
        "label": "Pure Storage",
        "tas": [
            "Pure Storage",
            "FlashArray",
            "FlashBlade"
        ],
        "kind": "equipment",
        "vendor": "Pure Storage"
    },
    {
        "id": "dell_emc",
        "label": "Dell EMC Storage",
        "tas": [
            "Dell EMC",
            "Isilon",
            "PowerStore",
            "Unity",
            "EqualLogic"
        ],
        "kind": "equipment",
        "vendor": "Dell"
    },
    {
        "id": "truenas",
        "label": "TrueNAS / FreeNAS",
        "tas": [
            "TrueNAS",
            "truenas",
            "FreeNAS",
            "freenas"
        ],
        "kind": "equipment",
        "vendor": "iXsystems"
    },
    {
        "id": "ceph",
        "label": "Ceph",
        "tas": [
            "Ceph",
            "ceph"
        ],
        "kind": "equipment",
        "vendor": "Red Hat"
    },
    {
        "id": "veeam",
        "label": "Veeam",
        "tas": [
            "Veeam",
            "veeam"
        ],
        "kind": "equipment",
        "vendor": "Veeam"
    },
    {
        "id": "commvault",
        "label": "Commvault",
        "tas": [
            "Commvault",
            "commvault"
        ],
        "kind": "equipment",
        "vendor": "Commvault"
    },
    {
        "id": "okta",
        "label": "Okta",
        "tas": [
            "Splunk_TA_okta",
            "okta",
            "OktaIM2"
        ],
        "kind": "equipment",
        "vendor": "Okta"
    },
    {
        "id": "cyberark",
        "label": "CyberArk",
        "tas": [
            "Splunk_TA_cyberark",
            "CyberArk",
            "cyberark"
        ],
        "kind": "equipment",
        "vendor": "CyberArk"
    },
    {
        "id": "beyondtrust",
        "label": "BeyondTrust",
        "tas": [
            "BeyondTrust",
            "beyondtrust"
        ],
        "kind": "equipment",
        "vendor": "BeyondTrust"
    },
    {
        "id": "cert_pki",
        "label": "Certificate Lifecycle / PKI",
        "tas": [
            "AD CS",
            "ADCS",
            "Active Directory Certificate Services",
            "WinEventLog:CertificateServices",
            "Vault PKI",
            "vault pki",
            "Venafi",
            "venafi",
            "Sectigo",
            "sectigo",
            "DigiCert",
            "digicert",
            "EJBCA",
            "ejbca",
            "Let's Encrypt",
            "letsencrypt",
            "acme:event",
            "ACME challenge",
            "ACME client",
            "ACME issuance",
            "ACME renewal",
            "Certificate Transparency",
            "ct:log",
            "cert_inventory",
            "cert expiry",
            "PKI lifecycle",
            "pki audit",
            "aws:acm",
            "AWS ACM",
            "Azure Key Vault Cert",
            "azure:keyvault:cert",
            "google:gcp:certificateauthorityservice",
            "GCP Certificate Authority"
        ],
        "models": [
            {
                "id": "adcs",
                "label": "Microsoft AD CS",
                "tas": [
                    "AD CS",
                    "ADCS",
                    "Active Directory Certificate Services",
                    "WinEventLog:CertificateServices"
                ]
            },
            {
                "id": "vault_pki",
                "label": "HashiCorp Vault PKI",
                "tas": [
                    "Vault PKI",
                    "vault pki"
                ]
            },
            {
                "id": "ejbca",
                "label": "EJBCA",
                "tas": [
                    "EJBCA",
                    "ejbca"
                ]
            },
            {
                "id": "venafi",
                "label": "Venafi TLS Protect",
                "tas": [
                    "Venafi",
                    "venafi"
                ]
            },
            {
                "id": "sectigo",
                "label": "Sectigo Certificate Manager",
                "tas": [
                    "Sectigo",
                    "sectigo"
                ]
            },
            {
                "id": "letsencrypt",
                "label": "Let's Encrypt / ACME",
                "tas": [
                    "Let's Encrypt",
                    "letsencrypt",
                    "acme:event",
                    "ACME challenge",
                    "ACME client",
                    "ACME issuance",
                    "ACME renewal"
                ]
            },
            {
                "id": "ct_logs",
                "label": "Certificate Transparency logs",
                "tas": [
                    "Certificate Transparency",
                    "ct:log"
                ]
            },
            {
                "id": "aws_acm",
                "label": "AWS Certificate Manager",
                "tas": [
                    "aws:acm",
                    "AWS ACM"
                ]
            },
            {
                "id": "azure_keyvault_cert",
                "label": "Azure Key Vault Certificates",
                "tas": [
                    "Azure Key Vault Cert",
                    "azure:keyvault:cert"
                ]
            },
            {
                "id": "gcp_cas",
                "label": "GCP Certificate Authority Service",
                "tas": [
                    "google:gcp:certificateauthorityservice",
                    "GCP Certificate Authority"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "m365",
        "label": "Microsoft 365 / Entra ID",
        "tas": [
            "Splunk_TA_MS_O365",
            "MS_O365",
            "Office 365",
            "Entra",
            "M365",
            "microsoft-cloudservices"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "exchange",
        "label": "Microsoft Exchange",
        "tas": [
            "Splunk_TA_microsoft-exchange",
            "microsoft-exchange",
            "Exchange"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "sharepoint",
        "label": "Microsoft SharePoint",
        "tas": [
            "SharePoint",
            "sharepoint",
            "SPOSite"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "security_essentials",
        "label": "Splunk Security Essentials (ESCU)",
        "tas": [
            "Security Essentials",
            "ESCU"
        ],
        "kind": "splunk-platform",
        "vendor": "Splunk"
    },
    {
        "id": "crowdstrike",
        "label": "CrowdStrike Falcon",
        "tas": [
            "CrowdStrike",
            "crowdstrike",
            "Falcon"
        ],
        "kind": "equipment",
        "vendor": "CrowdStrike"
    },
    {
        "id": "defender",
        "label": "Microsoft Defender",
        "tas": [
            "Microsoft Defender",
            "Defender for"
        ],
        "kind": "equipment",
        "vendor": "Microsoft"
    },
    {
        "id": "tenable",
        "label": "Tenable / Nessus",
        "tas": [
            "Tenable",
            "tenable",
            "Nessus"
        ],
        "kind": "equipment",
        "vendor": "Tenable"
    },
    {
        "id": "qualys",
        "label": "Qualys",
        "tas": [
            "Qualys",
            "qualys"
        ],
        "kind": "equipment",
        "vendor": "Qualys"
    },
    {
        "id": "proofpoint",
        "label": "Proofpoint",
        "tas": [
            "Proofpoint",
            "proofpoint",
            "TA-proofpoint"
        ],
        "kind": "equipment",
        "vendor": "Proofpoint"
    },
    {
        "id": "suricata",
        "label": "Suricata / Snort (IDS/IPS)",
        "tas": [
            "Suricata",
            "suricata",
            "TA-suricata",
            "Snort",
            "snort"
        ],
        "kind": "equipment",
        "vendor": "OISF"
    },
    {
        "id": "zscaler",
        "label": "Zscaler",
        "tas": [
            "Zscaler",
            "zscaler"
        ],
        "kind": "equipment",
        "vendor": "Zscaler"
    },
    {
        "id": "netskope",
        "label": "Netskope",
        "tas": [
            "Netskope",
            "netskope"
        ],
        "kind": "equipment",
        "vendor": "Netskope"
    },
    {
        "id": "cloudflare",
        "label": "Cloudflare",
        "tas": [
            "Cloudflare",
            "cloudflare"
        ],
        "kind": "equipment",
        "vendor": "Cloudflare"
    },
    {
        "id": "guardicore",
        "label": "Akamai Guardicore",
        "tas": [
            "Guardicore",
            "guardicore"
        ],
        "kind": "equipment",
        "vendor": "Akamai"
    },
    {
        "id": "broadcom_symantec",
        "label": "Broadcom / Symantec SSE",
        "tas": [
            "Symantec",
            "symantec",
            "Broadcom",
            "bluecoat",
            "Blue Coat"
        ],
        "kind": "equipment",
        "vendor": "Broadcom"
    },
    {
        "id": "forcepoint",
        "label": "Forcepoint ONE",
        "tas": [
            "Forcepoint",
            "forcepoint"
        ],
        "kind": "equipment",
        "vendor": "Forcepoint"
    },
    {
        "id": "sonicwall",
        "label": "SonicWall",
        "tas": [
            "SonicWall",
            "sonicwall",
            "dell:sonicwall"
        ],
        "kind": "equipment",
        "vendor": "SonicWall"
    },
    {
        "id": "jenkins",
        "label": "Jenkins",
        "tas": [
            "Jenkins",
            "jenkins"
        ],
        "kind": "equipment",
        "vendor": "Jenkins Project"
    },
    {
        "id": "github",
        "label": "GitHub",
        "tas": [
            "GitHub",
            "github"
        ],
        "kind": "equipment",
        "vendor": "GitHub"
    },
    {
        "id": "gitlab",
        "label": "GitLab",
        "tas": [
            "GitLab",
            "gitlab"
        ],
        "kind": "equipment",
        "vendor": "GitLab"
    },
    {
        "id": "ansible",
        "label": "Ansible",
        "tas": [
            "Ansible",
            "ansible"
        ],
        "kind": "equipment",
        "vendor": "Red Hat"
    },
    {
        "id": "controlm",
        "label": "Control-M",
        "tas": [
            "Control-M",
            "control-m"
        ],
        "kind": "equipment",
        "vendor": "BMC"
    },
    {
        "id": "itsi",
        "label": "Splunk ITSI",
        "tas": [
            "ITSI",
            "Splunk ITSI",
            "splunk itsi",
            "splunk-itsi"
        ],
        "kind": "splunk-platform",
        "vendor": "Splunk"
    },
    {
        "id": "stream",
        "label": "Splunk Stream",
        "tas": [
            "Splunk Stream",
            "Splunk App for Stream",
            "splunk stream",
            "splunk-stream"
        ],
        "kind": "splunk-platform",
        "vendor": "Splunk"
    },
    {
        "id": "opentelemetry",
        "label": "OpenTelemetry",
        "tas": [
            "OpenTelemetry",
            "OTel Collector",
            "Splunk_TA_otel",
            "otelcol"
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "prometheus",
        "label": "Prometheus",
        "tas": [
            "Prometheus",
            "prometheus"
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "grafana",
        "label": "Grafana",
        "tas": [
            "Grafana",
            "grafana"
        ],
        "kind": "equipment",
        "vendor": "Grafana Labs"
    },
    {
        "id": "log_pipeline",
        "label": "Log Pipeline (Fluentd / Fluent Bit)",
        "tas": [
            "Fluentd",
            "fluentd",
            "Fluent Bit",
            "fluent bit"
        ],
        "kind": "equipment",
        "vendor": "CNCF"
    },
    {
        "id": "servicenow",
        "label": "ServiceNow",
        "tas": [
            "Splunk_TA_snow",
            "snow",
            "ServiceNow"
        ],
        "kind": "equipment",
        "vendor": "ServiceNow"
    },
    {
        "id": "jira",
        "label": "Atlassian Jira",
        "tas": [
            "Jira",
            "jira"
        ],
        "kind": "equipment",
        "vendor": "Atlassian"
    },
    {
        "id": "pagerduty",
        "label": "PagerDuty / Opsgenie",
        "tas": [
            "PagerDuty",
            "pagerduty",
            "Opsgenie",
            "opsgenie"
        ],
        "kind": "equipment",
        "vendor": "PagerDuty"
    },
    {
        "id": "edge_hub",
        "label": "Splunk Edge Hub",
        "tas": [
            "Splunk Edge Hub",
            "Edge Hub"
        ],
        "kind": "splunk-platform",
        "vendor": "Splunk"
    },
    {
        "id": "modbus",
        "label": "Modbus (TCP/RTU)",
        "tas": [
            "Modbus",
            "modbus"
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor OT"
    },
    {
        "id": "opcua",
        "label": "OPC-UA",
        "tas": [
            "OPC-UA",
            "opc-ua",
            "OPC UA",
            "opcua"
        ],
        "kind": "equipment",
        "vendor": "OPC Foundation"
    },
    {
        "id": "mqtt",
        "label": "MQTT",
        "tas": [
            "MQTT",
            "mqtt",
            "Mosquitto",
            "HiveMQ"
        ],
        "kind": "equipment",
        "vendor": "OASIS"
    },
    {
        "id": "aranet",
        "label": "Aranet Sensors",
        "tas": [
            "Aranet",
            "aranet"
        ],
        "kind": "equipment",
        "vendor": "Aranet"
    },
    {
        "id": "asterisk",
        "label": "Asterisk / FreePBX",
        "tas": [
            "Asterisk",
            "asterisk",
            "FreePBX",
            "freepbx",
            "AMI"
        ],
        "kind": "equipment",
        "vendor": "Digium / Sangoma"
    },
    {
        "id": "hardware_bmc",
        "label": "Hardware / BMC",
        "tas": [
            "ipmitool",
            "iDRAC",
            "iLO",
            "smartctl",
            "storcli",
            "megacli",
            "BMC",
            "edac-util",
            "ssacli",
            "dmidecode",
            "perccli",
            "hpssacli"
        ],
        "models": [
            {
                "id": "idrac",
                "label": "Dell iDRAC",
                "tas": [
                    "iDRAC",
                    "idrac"
                ]
            },
            {
                "id": "ilo",
                "label": "HPE iLO",
                "tas": [
                    "iLO",
                    "ilo"
                ]
            },
            {
                "id": "ipmi",
                "label": "IPMI (generic)",
                "tas": [
                    "ipmitool",
                    "IPMI",
                    "ipmi"
                ]
            },
            {
                "id": "smartctl",
                "label": "Disks (SMART / smartctl)",
                "tas": [
                    "smartctl"
                ]
            },
            {
                "id": "storcli",
                "label": "LSI MegaRAID (storcli)",
                "tas": [
                    "storcli"
                ]
            },
            {
                "id": "megacli",
                "label": "LSI MegaRAID (megacli)",
                "tas": [
                    "megacli",
                    "MegaCli"
                ]
            },
            {
                "id": "perccli",
                "label": "Dell PERC (perccli)",
                "tas": [
                    "perccli"
                ]
            },
            {
                "id": "ssacli",
                "label": "HPE Smart Array (ssacli)",
                "tas": [
                    "ssacli",
                    "hpssacli"
                ]
            },
            {
                "id": "edac",
                "label": "Memory / EDAC (edac-util)",
                "tas": [
                    "edac-util",
                    "edac"
                ]
            },
            {
                "id": "dmidecode",
                "label": "System info (dmidecode)",
                "tas": [
                    "dmidecode"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "apc_dc",
        "label": "APC / Schneider Electric",
        "tas": [
            "APC",
            "PowerNet-MIB",
            "InRow",
            "AirIR"
        ],
        "kind": "equipment",
        "vendor": "Schneider Electric"
    },
    {
        "id": "cctv",
        "label": "CCTV / IP Cameras",
        "tas": [
            "NVR",
            "ONVIF",
            "Hikvision",
            "CCTV"
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "splunk",
        "label": "Splunk platform (monitors Splunk itself)",
        "kind": "splunk-platform",
        "vendor": "Splunk",
        "tas": [
            "_internal",
            "_audit",
            "_introspection",
            "splunkd",
            "| rest"
        ]
    },
    {
        "id": "splunk_es",
        "label": "Splunk Enterprise Security",
        "kind": "splunk-platform",
        "vendor": "Splunk",
        "tas": [
            "Splunk Enterprise Security",
            "Splunk ES",
            "splunk-es",
            "splunk_es"
        ]
    },
    {
        "id": "splunk_soar",
        "label": "Splunk SOAR",
        "kind": "splunk-platform",
        "vendor": "Splunk",
        "tas": [
            "Splunk SOAR",
            "Splunk Phantom",
            "splunk-soar",
            "splunk_soar"
        ]
    },
    {
        "id": "splunk_ao",
        "label": "Splunk Agent Observability",
        "kind": "splunk-platform",
        "vendor": "Splunk",
        "tas": [
            "Splunk Agent Observability",
            "splunk-ao",
            "SplunkAOLogger"
        ],
        "models": [
            {
                "id": "sdk",
                "label": "splunk-ao Python SDK",
                "tas": [
                    "SplunkAOLogger",
                    "splunk-ao Python SDK"
                ]
            },
            {
                "id": "agent_control",
                "label": "Agent Control",
                "tas": [
                    "Agent Control",
                    "agent-control-sdk"
                ]
            },
            {
                "id": "luna",
                "label": "Luna evaluators",
                "tas": [
                    "Luna Prompt Injection",
                    "Luna Toxicity",
                    "Luna Sexism",
                    "Luna PII",
                    "Luna Context Adherence"
                ]
            },
            {
                "id": "tokenomics",
                "label": "Tokenomics",
                "tas": [
                    "Tokenomics"
                ]
            }
        ]
    },
    {
        "id": "juniper",
        "label": "Juniper Networks",
        "kind": "equipment",
        "vendor": "Juniper Networks",
        "tas": [
            "Splunk_TA_juniper",
            "Juniper",
            "Junos",
            "Juniper SRX",
            "Juniper MX"
        ]
    },
    {
        "id": "arista",
        "label": "Arista Networks",
        "kind": "equipment",
        "vendor": "Arista Networks",
        "tas": [
            "Arista",
            "Arista EOS",
            "CloudVision",
            "Splunk_TA_arista"
        ]
    },
    {
        "id": "zeek",
        "label": "Zeek (Bro IDS)",
        "kind": "equipment",
        "vendor": "Zeek Project",
        "tas": [
            "Zeek",
            "Splunk_TA_bro",
            "Bro IDS",
            "bro:conn"
        ]
    },
    {
        "id": "claims",
        "label": "Insurance Claims Systems",
        "kind": "equipment",
        "vendor": "Insurance",
        "tas": [
            "insurance claims",
            "claims processing",
            "claims system"
        ]
    },
    {
        "id": "microsoft",
        "label": "Microsoft Platform",
        "kind": "equipment",
        "vendor": "Microsoft",
        "tas": [
            "Microsoft platform",
            "Microsoft infrastructure",
            "Microsoft server"
        ]
    },
    {
        "id": "claroty",
        "label": "Claroty",
        "kind": "equipment",
        "vendor": "Claroty",
        "tas": [
            "Claroty",
            "Claroty XDome",
            "claroty"
        ]
    },
    {
        "id": "dragos",
        "label": "Dragos",
        "kind": "equipment",
        "vendor": "Dragos",
        "tas": [
            "Dragos Platform",
            "Dragos",
            "dragos"
        ]
    },
    {
        "id": "nozomi",
        "label": "Nozomi Networks",
        "kind": "equipment",
        "vendor": "Nozomi Networks",
        "tas": [
            "Nozomi Networks",
            "Nozomi Guardian",
            "nozomi"
        ]
    },
    {
        "id": "openshift",
        "label": "Red Hat OpenShift",
        "kind": "equipment",
        "vendor": "Red Hat",
        "tas": [
            "OpenShift",
            "openshift",
            "OCP cluster"
        ]
    },
    {
        "id": "aruba",
        "label": "HPE Aruba",
        "kind": "equipment",
        "vendor": "HPE",
        "tas": [
            "Aruba",
            "HPE Aruba",
            "ArubaOS"
        ]
    },
    {
        "id": "sap",
        "label": "SAP",
        "kind": "equipment",
        "vendor": "SAP",
        "tas": [
            "SAP ERP",
            "SAP HANA",
            "SAP NetWeaver"
        ]
    },
    {
        "id": "salesforce",
        "label": "Salesforce",
        "kind": "equipment",
        "vendor": "Salesforce",
        "tas": [
            "Salesforce",
            "Sales Cloud",
            "Service Cloud"
        ]
    },
    {
        "id": "campus",
        "label": "Campus Networking",
        "kind": "equipment",
        "vendor": "Multi-vendor",
        "tas": [
            "campus network",
            "campus switching",
            "campus LAN"
        ]
    },
    # Consumer and hobbyist platforms (cat-25). Patterns live only on the models,
    # so every tag on these entries names the specific product it came from.
    {
        "id": "fitness_platforms",
        "label": "Fitness & Sports Training Platforms",
        "tas": [],
        "models": [
            {
                "id": "strava",
                "label": "Strava",
                "tas": [
                    "Strava"
                ]
            },
            {
                "id": "garmin_connect",
                "label": "Garmin Connect (activities, multisport FIT, running dynamics)",
                "tas": [
                    "Garmin Connect",
                    "Garmin multisport",
                    "garmin:activity",
                    "garmin:multisport",
                    "garmin:runningdynamics",
                    "Garmin Running Dynamics"
                ]
            },
            {
                "id": "garmin_golf",
                "label": "Garmin Golf / Approach S62",
                "tas": [
                    "Garmin S62",
                    "Approach S62",
                    "Garmin Golf",
                    "garmin:golf"
                ]
            },
            {
                "id": "fitbit",
                "label": "Fitbit",
                "tas": [
                    "Fitbit"
                ]
            },
            {
                "id": "peloton",
                "label": "Peloton",
                "tas": [
                    "Peloton"
                ]
            },
            {
                "id": "zwift",
                "label": "Zwift",
                "tas": [
                    "Zwift"
                ]
            },
            {
                "id": "trainingpeaks",
                "label": "TrainingPeaks",
                "tas": [
                    "TrainingPeaks"
                ]
            },
            {
                "id": "tridot",
                "label": "TriDot",
                "tas": [
                    "TriDot"
                ]
            },
            {
                "id": "runkeeper",
                "label": "Runkeeper",
                "tas": [
                    "Runkeeper"
                ]
            },
            {
                "id": "polar_flow",
                "label": "Polar Flow",
                "tas": [
                    "Polar Flow",
                    "polar:activity"
                ]
            },
            {
                "id": "suunto",
                "label": "Suunto",
                "tas": [
                    "Suunto"
                ]
            },
            {
                "id": "intervals_icu",
                "label": "Intervals.icu",
                "tas": [
                    "Intervals.icu",
                    "intervalsicu"
                ]
            },
            {
                "id": "final_surge",
                "label": "Final Surge",
                "tas": [
                    "Final Surge",
                    "finalsurge"
                ]
            },
            {
                "id": "ride_with_gps",
                "label": "Ride with GPS",
                "tas": [
                    "Ride with GPS",
                    "ridewithgps"
                ]
            },
            {
                "id": "hevy",
                "label": "Hevy",
                "tas": [
                    "Hevy"
                ]
            },
            {
                "id": "myswimpro",
                "label": "MySwimPro",
                "tas": [
                    "MySwimPro"
                ]
            },
            {
                "id": "swim_com",
                "label": "Swim.com",
                "tas": [
                    "Swim.com",
                    "swimcom"
                ]
            },
            {
                "id": "down_dog",
                "label": "Down Dog",
                "tas": [
                    "Down Dog",
                    "downdog"
                ]
            },
            {
                "id": "glo",
                "label": "Glo (yoga and Pilates streaming)",
                "tas": [
                    "Glo streaming",
                    "glo:"
                ]
            },
            {
                "id": "swingvision",
                "label": "SwingVision",
                "tas": [
                    "SwingVision"
                ]
            },
            {
                "id": "utr",
                "label": "UTR Sports (Universal Tennis Rating)",
                "tas": [
                    "UTR rating",
                    "utr:rating"
                ]
            },
            {
                "id": "kaya",
                "label": "Kaya climbing app",
                "tas": [
                    "Kaya app",
                    "kaya:"
                ]
            },
            {
                "id": "moonboard",
                "label": "MoonBoard",
                "tas": [
                    "MoonBoard"
                ]
            },
            {
                "id": "tension_board",
                "label": "Tension Board",
                "tas": [
                    "Tension Board"
                ]
            },
            {
                "id": "eight_a_nu",
                "label": "8a.nu",
                "tas": [
                    "8a.nu",
                    "eighta:"
                ]
            },
            {
                "id": "gymaware",
                "label": "GymAware",
                "tas": [
                    "GymAware"
                ]
            },
            {
                "id": "push_band",
                "label": "PUSH Band",
                "tas": [
                    "Push Band",
                    "pushband"
                ]
            },
            {
                "id": "trackman",
                "label": "TrackMan",
                "tas": [
                    "TrackMan"
                ]
            },
            {
                "id": "arccos",
                "label": "Arccos Golf",
                "tas": [
                    "Arccos"
                ]
            },
            {
                "id": "udisc",
                "label": "UDisc",
                "tas": [
                    "UDisc"
                ]
            },
            {
                "id": "racketpal",
                "label": "RacketPal",
                "tas": [
                    "RacketPal"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "health_apps",
        "label": "Health Wearables & Personal Health Apps",
        "tas": [],
        "models": [
            {
                "id": "apple_health",
                "label": "Apple Health / Apple Watch",
                "tas": [
                    "Apple Health",
                    "Apple Watch",
                    "Health Auto Export"
                ]
            },
            {
                "id": "oura",
                "label": "Oura Ring",
                "tas": [
                    "Oura"
                ]
            },
            {
                "id": "whoop",
                "label": "WHOOP",
                "tas": [
                    "Whoop"
                ]
            },
            {
                "id": "withings",
                "label": "Withings",
                "tas": [
                    "Withings"
                ]
            },
            {
                "id": "dexcom",
                "label": "Dexcom CGM",
                "tas": [
                    "Dexcom"
                ]
            },
            {
                "id": "biostrap",
                "label": "Biostrap",
                "tas": [
                    "Biostrap"
                ]
            },
            {
                "id": "spire",
                "label": "Spire Health Tag",
                "tas": [
                    "spire:breath",
                    "Spire Respiration"
                ]
            },
            {
                "id": "muse",
                "label": "Muse headband (Interaxon)",
                "tas": [
                    "muse:session",
                    "Muse Meditation"
                ]
            },
            {
                "id": "emfit",
                "label": "Emfit QS",
                "tas": [
                    "Emfit"
                ]
            },
            {
                "id": "lumen",
                "label": "Lumen metabolism tracker",
                "tas": [
                    "lumen:metabolism",
                    "Lumen Metabolism"
                ]
            },
            {
                "id": "nutrisense",
                "label": "Nutrisense",
                "tas": [
                    "Nutrisense"
                ]
            },
            {
                "id": "insidetracker",
                "label": "InsideTracker",
                "tas": [
                    "InsideTracker"
                ]
            },
            {
                "id": "neurosity",
                "label": "Neurosity Crown",
                "tas": [
                    "Neurosity"
                ]
            },
            {
                "id": "oscar",
                "label": "OSCAR (CPAP data viewer)",
                "tas": [
                    "OSCAR CPAP"
                ]
            },
            {
                "id": "bearable",
                "label": "Bearable",
                "tas": [
                    "Bearable"
                ]
            },
            {
                "id": "mytherapy",
                "label": "MyTherapy",
                "tas": [
                    "MyTherapy"
                ]
            },
            {
                "id": "goodrx",
                "label": "GoodRx",
                "tas": [
                    "GoodRx"
                ]
            },
            {
                "id": "cvs",
                "label": "CVS Pharmacy",
                "tas": [
                    "CVS"
                ]
            },
            {
                "id": "open_dental",
                "label": "Open Dental",
                "tas": [
                    "Open Dental",
                    "opendental"
                ]
            },
            {
                "id": "zocdoc",
                "label": "Zocdoc",
                "tas": [
                    "Zocdoc"
                ]
            },
            {
                "id": "simplepractice",
                "label": "SimplePractice",
                "tas": [
                    "SimplePractice"
                ]
            },
            {
                "id": "headway",
                "label": "Headway (therapy booking)",
                "tas": [
                    "Headway appointment",
                    "Headway appointments",
                    "headway:"
                ]
            },
            {
                "id": "betterhelp",
                "label": "BetterHelp",
                "tas": [
                    "BetterHelp"
                ]
            },
            {
                "id": "daylio",
                "label": "Daylio",
                "tas": [
                    "Daylio"
                ]
            },
            {
                "id": "how_we_feel",
                "label": "How We Feel",
                "tas": [
                    "How We Feel"
                ]
            },
            {
                "id": "headspace",
                "label": "Headspace",
                "tas": [
                    "Headspace"
                ]
            },
            {
                "id": "insight_timer",
                "label": "Insight Timer",
                "tas": [
                    "Insight Timer"
                ]
            },
            {
                "id": "medbridge",
                "label": "MedBridge",
                "tas": [
                    "MedBridge"
                ]
            },
            {
                "id": "hinge_health",
                "label": "Hinge Health",
                "tas": [
                    "Hinge Health",
                    "hingehealth"
                ]
            },
            {
                "id": "curology",
                "label": "Curology",
                "tas": [
                    "Curology"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "smart_home",
        "label": "Smart Home Devices, Hubs & Companion Apps",
        "tas": [],
        "models": [
            {
                "id": "home_assistant",
                "label": "Home Assistant",
                "tas": [
                    "Home Assistant"
                ]
            },
            {
                "id": "shelly",
                "label": "Shelly",
                "tas": [
                    "Shelly"
                ]
            },
            {
                "id": "govee",
                "label": "Govee",
                "tas": [
                    "Govee"
                ]
            },
            {
                "id": "sensorpush",
                "label": "SensorPush",
                "tas": [
                    "SensorPush"
                ]
            },
            {
                "id": "philips_hue",
                "label": "Philips Hue",
                "tas": [
                    "Philips Hue"
                ]
            },
            {
                "id": "planta",
                "label": "Planta",
                "tas": [
                    "Planta"
                ]
            },
            {
                "id": "ecobee",
                "label": "ecobee",
                "tas": [
                    "ecobee"
                ]
            },
            {
                "id": "lg_thinq",
                "label": "LG ThinQ",
                "tas": [
                    "LG ThinQ",
                    "thinq"
                ]
            },
            {
                "id": "home_connect",
                "label": "Home Connect (BSH)",
                "tas": [
                    "Home Connect",
                    "homeconnect"
                ]
            },
            {
                "id": "roborock",
                "label": "Roborock",
                "tas": [
                    "Roborock"
                ]
            },
            {
                "id": "elgato",
                "label": "Elgato Key Light",
                "tas": [
                    "Elgato"
                ]
            },
            {
                "id": "uplift_desk",
                "label": "Uplift Desk",
                "tas": [
                    "Uplift desk"
                ]
            },
            {
                "id": "hot_spring",
                "label": "Hot Spring spas",
                "tas": [
                    "Hot Spring",
                    "hotspring"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "media_gaming",
        "label": "Home Media, Streaming & Gaming Platforms",
        "tas": [],
        "models": [
            {
                "id": "plex",
                "label": "Plex Media Server (incl. Plexamp, Tautulli)",
                "tas": [
                    "Plex Media Server",
                    "Plexamp",
                    "Tautulli",
                    "plex:"
                ]
            },
            {
                "id": "jellyfin",
                "label": "Jellyfin",
                "tas": [
                    "Jellyfin"
                ]
            },
            {
                "id": "sonos",
                "label": "Sonos",
                "tas": [
                    "Sonos"
                ]
            },
            {
                "id": "spotify",
                "label": "Spotify",
                "tas": [
                    "Spotify"
                ]
            },
            {
                "id": "steam",
                "label": "Steam",
                "tas": [
                    "Steam"
                ]
            },
            {
                "id": "xbox",
                "label": "Xbox",
                "tas": [
                    "Xbox"
                ]
            },
            {
                "id": "playstation",
                "label": "PlayStation Network",
                "tas": [
                    "PSN",
                    "PlayStation"
                ]
            },
            {
                "id": "sonarr",
                "label": "Sonarr",
                "tas": [
                    "Sonarr"
                ]
            },
            {
                "id": "radarr",
                "label": "Radarr",
                "tas": [
                    "Radarr"
                ]
            },
            {
                "id": "lidarr",
                "label": "Lidarr",
                "tas": [
                    "Lidarr"
                ]
            },
            {
                "id": "lastfm",
                "label": "Last.fm",
                "tas": [
                    "Last.fm",
                    "lastfm"
                ]
            },
            {
                "id": "trakt",
                "label": "Trakt",
                "tas": [
                    "Trakt"
                ]
            },
            {
                "id": "twitch",
                "label": "Twitch",
                "tas": [
                    "Twitch"
                ]
            },
            {
                "id": "gog",
                "label": "GOG Galaxy",
                "tas": [
                    "GOG Galaxy",
                    "gog:"
                ]
            },
            {
                "id": "antennapod",
                "label": "AntennaPod",
                "tas": [
                    "AntennaPod"
                ]
            },
            {
                "id": "audible",
                "label": "Audible",
                "tas": [
                    "Audible progress",
                    "Audible listening",
                    "audible:"
                ]
            },
            {
                "id": "boardgamegeek",
                "label": "BoardGameGeek",
                "tas": [
                    "BoardGameGeek"
                ]
            },
            {
                "id": "poker_now",
                "label": "Poker Now",
                "tas": [
                    "Poker Now"
                ]
            },
            {
                "id": "bridge_base",
                "label": "Bridge Base Online",
                "tas": [
                    "Bridge Base Online",
                    "bridgebase"
                ]
            },
            {
                "id": "lichess",
                "label": "Lichess",
                "tas": [
                    "Lichess"
                ]
            },
            {
                "id": "chess_com",
                "label": "Chess.com",
                "tas": [
                    "Chess.com"
                ]
            },
            {
                "id": "yucata",
                "label": "Yucata",
                "tas": [
                    "Yucata"
                ]
            },
            {
                "id": "roll20",
                "label": "Roll20",
                "tas": [
                    "Roll20"
                ]
            },
            {
                "id": "foundry_vtt",
                "label": "Foundry VTT",
                "tas": [
                    "Foundry VTT"
                ]
            },
            {
                "id": "world_anvil",
                "label": "World Anvil",
                "tas": [
                    "World Anvil"
                ]
            },
            {
                "id": "fastf1",
                "label": "FastF1",
                "tas": [
                    "FastF1"
                ]
            },
            {
                "id": "ergast",
                "label": "Ergast F1 API",
                "tas": [
                    "Ergast"
                ]
            },
            {
                "id": "f1_fantasy",
                "label": "F1 Fantasy",
                "tas": [
                    "F1 Fantasy",
                    "f1fantasy"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "personal_finance",
        "label": "Personal Finance, Insurance, Rental & Shopping Services",
        "tas": [],
        "models": [
            {
                "id": "rocket_money",
                "label": "Rocket Money",
                "tas": [
                    "Rocket Money",
                    "rocketmoney"
                ]
            },
            {
                "id": "stripe",
                "label": "Stripe (invoices)",
                "tas": [
                    "Stripe invoice",
                    "Stripe invoices",
                    "stripe:invoice"
                ]
            },
            {
                "id": "google_workspace",
                "label": "Google Workspace (licences)",
                "tas": [
                    "Google Workspace license",
                    "Google Workspace licenses",
                    "googleworkspace:license"
                ]
            },
            {
                "id": "turbotax",
                "label": "TurboTax",
                "tas": [
                    "TurboTax"
                ]
            },
            {
                "id": "lemonade",
                "label": "Lemonade Insurance",
                "tas": [
                    "Lemonade"
                ]
            },
            {
                "id": "trupanion",
                "label": "Trupanion",
                "tas": [
                    "Trupanion"
                ]
            },
            {
                "id": "airbnb",
                "label": "Airbnb",
                "tas": [
                    "Airbnb"
                ]
            },
            {
                "id": "vrbo",
                "label": "Vrbo",
                "tas": [
                    "Vrbo"
                ]
            },
            {
                "id": "zillow",
                "label": "Zillow Zestimate",
                "tas": [
                    "Zestimate",
                    "Zillow"
                ]
            },
            {
                "id": "amazon_retail",
                "label": "Amazon orders and wish lists",
                "tas": [
                    "Amazon wishlist",
                    "Amazon wishlists",
                    "Amazon order history",
                    "Amazon order records",
                    "amazon:order",
                    "amazon:wishlist"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "food_drink",
        "label": "Food, Coffee & Cellar Apps and Devices",
        "tas": [],
        "models": [
            {
                "id": "beanconqueror",
                "label": "Beanconqueror",
                "tas": [
                    "Beanconqueror"
                ]
            },
            {
                "id": "acaia",
                "label": "Acaia scales",
                "tas": [
                    "Acaia"
                ]
            },
            {
                "id": "decent_espresso",
                "label": "Decent Espresso",
                "tas": [
                    "Decent Espresso"
                ]
            },
            {
                "id": "brewfather",
                "label": "Brewfather",
                "tas": [
                    "Brewfather"
                ]
            },
            {
                "id": "mealime",
                "label": "Mealime",
                "tas": [
                    "Mealime"
                ]
            },
            {
                "id": "anylist",
                "label": "AnyList",
                "tas": [
                    "AnyList"
                ]
            },
            {
                "id": "instacart",
                "label": "Instacart",
                "tas": [
                    "Instacart"
                ]
            },
            {
                "id": "paprika",
                "label": "Paprika Recipe Manager",
                "tas": [
                    "Paprika recipe",
                    "Paprika recipes",
                    "paprika:recipe"
                ]
            },
            {
                "id": "cellartracker",
                "label": "CellarTracker",
                "tas": [
                    "CellarTracker"
                ]
            },
            {
                "id": "vivino",
                "label": "Vivino",
                "tas": [
                    "Vivino"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "learning_apps",
        "label": "Reading, Learning & Personal Productivity Apps",
        "tas": [],
        "models": [
            {
                "id": "readwise",
                "label": "Readwise",
                "tas": [
                    "Readwise"
                ]
            },
            {
                "id": "kindle",
                "label": "Amazon Kindle",
                "tas": [
                    "Kindle"
                ]
            },
            {
                "id": "goodreads",
                "label": "Goodreads",
                "tas": [
                    "Goodreads"
                ]
            },
            {
                "id": "storygraph",
                "label": "The StoryGraph",
                "tas": [
                    "StoryGraph"
                ]
            },
            {
                "id": "zotero",
                "label": "Zotero",
                "tas": [
                    "Zotero"
                ]
            },
            {
                "id": "obsidian",
                "label": "Obsidian",
                "tas": [
                    "Obsidian"
                ]
            },
            {
                "id": "notion",
                "label": "Notion",
                "tas": [
                    "Notion page",
                    "notion:page"
                ]
            },
            {
                "id": "trello",
                "label": "Trello",
                "tas": [
                    "Trello"
                ]
            },
            {
                "id": "duolingo",
                "label": "Duolingo",
                "tas": [
                    "Duolingo"
                ]
            },
            {
                "id": "babbel",
                "label": "Babbel",
                "tas": [
                    "Babbel"
                ]
            },
            {
                "id": "anki",
                "label": "Anki",
                "tas": [
                    "Anki"
                ]
            },
            {
                "id": "habitica",
                "label": "Habitica",
                "tas": [
                    "Habitica"
                ]
            },
            {
                "id": "streaks_app",
                "label": "Streaks (habit tracker)",
                "tas": [
                    "Streaks app"
                ]
            },
            {
                "id": "beeminder",
                "label": "Beeminder",
                "tas": [
                    "Beeminder"
                ]
            },
            {
                "id": "pomofocus",
                "label": "Pomofocus",
                "tas": [
                    "Pomofocus"
                ]
            },
            {
                "id": "stretchly",
                "label": "Stretchly",
                "tas": [
                    "Stretchly"
                ]
            },
            {
                "id": "metaculus",
                "label": "Metaculus",
                "tas": [
                    "Metaculus"
                ]
            },
            {
                "id": "youversion",
                "label": "YouVersion Bible App",
                "tas": [
                    "YouVersion"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "family_apps",
        "label": "Family, Childcare & School Apps",
        "tas": [],
        "models": [
            {
                "id": "brightwheel",
                "label": "brightwheel",
                "tas": [
                    "brightwheel"
                ]
            },
            {
                "id": "procare",
                "label": "Procare",
                "tas": [
                    "Procare"
                ]
            },
            {
                "id": "huckleberry",
                "label": "Huckleberry",
                "tas": [
                    "Huckleberry"
                ]
            },
            {
                "id": "baby_daybook",
                "label": "Baby Daybook",
                "tas": [
                    "Baby Daybook"
                ]
            },
            {
                "id": "nanit",
                "label": "Nanit",
                "tas": [
                    "Nanit"
                ]
            },
            {
                "id": "hatch",
                "label": "Hatch (sleep and routine devices)",
                "tas": [
                    "Hatch routine",
                    "Hatch routines",
                    "hatch:routine"
                ]
            },
            {
                "id": "canvas_lms",
                "label": "Canvas LMS",
                "tas": [
                    "Canvas LMS",
                    "canvas:assignment"
                ]
            },
            {
                "id": "khan_academy",
                "label": "Khan Academy",
                "tas": [
                    "Khan Academy",
                    "khan:"
                ]
            },
            {
                "id": "family_link",
                "label": "Google Family Link",
                "tas": [
                    "Google Family Link"
                ]
            },
            {
                "id": "ourhome",
                "label": "OurHome",
                "tas": [
                    "OurHome"
                ]
            },
            {
                "id": "cozi",
                "label": "Cozi",
                "tas": [
                    "Cozi"
                ]
            },
            {
                "id": "famcal",
                "label": "FamCal",
                "tas": [
                    "FamCal"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "music_creator",
        "label": "Music Practice & Creator Platforms",
        "tas": [],
        "models": [
            {
                "id": "yousician",
                "label": "Yousician",
                "tas": [
                    "Yousician"
                ]
            },
            {
                "id": "simply_piano",
                "label": "Simply Piano",
                "tas": [
                    "Simply Piano",
                    "simplypiano"
                ]
            },
            {
                "id": "tonalenergy",
                "label": "TonalEnergy",
                "tas": [
                    "TonalEnergy"
                ]
            },
            {
                "id": "pro_metronome",
                "label": "Pro Metronome",
                "tas": [
                    "Pro Metronome",
                    "prometronome"
                ]
            },
            {
                "id": "forscore",
                "label": "forScore",
                "tas": [
                    "forScore"
                ]
            },
            {
                "id": "modacity",
                "label": "Modacity",
                "tas": [
                    "Modacity"
                ]
            },
            {
                "id": "spotify_for_artists",
                "label": "Spotify for Artists",
                "tas": [
                    "Spotify for Artists"
                ]
            },
            {
                "id": "youtube_studio",
                "label": "YouTube Studio",
                "tas": [
                    "YouTube Studio"
                ]
            },
            {
                "id": "distrokid",
                "label": "DistroKid",
                "tas": [
                    "DistroKid"
                ]
            },
            {
                "id": "bandcamp",
                "label": "Bandcamp",
                "tas": [
                    "Bandcamp"
                ]
            },
            {
                "id": "reaper",
                "label": "Cockos REAPER",
                "tas": [
                    "Cockos Reaper"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "travel_vehicle",
        "label": "Travel, Aviation, Marine & Vehicle Telemetry",
        "tas": [],
        "models": [
            {
                "id": "adsb_decoders",
                "label": "dump1090 / readsb / tar1090 ADS-B decoders",
                "tas": [
                    "dump1090",
                    "readsb",
                    "tar1090"
                ]
            },
            {
                "id": "opensky",
                "label": "OpenSky Network",
                "tas": [
                    "OpenSky"
                ]
            },
            {
                "id": "wanderlog",
                "label": "Wanderlog",
                "tas": [
                    "Wanderlog"
                ]
            },
            {
                "id": "gasbuddy",
                "label": "GasBuddy",
                "tas": [
                    "GasBuddy"
                ]
            },
            {
                "id": "citymapper",
                "label": "Citymapper",
                "tas": [
                    "Citymapper"
                ]
            },
            {
                "id": "google_timeline",
                "label": "Google Maps Timeline",
                "tas": [
                    "Google Timeline",
                    "Google Maps Timeline"
                ]
            },
            {
                "id": "foreflight",
                "label": "ForeFlight",
                "tas": [
                    "ForeFlight"
                ]
            },
            {
                "id": "logten",
                "label": "LogTen Pro",
                "tas": [
                    "LogTen"
                ]
            },
            {
                "id": "stratux",
                "label": "Stratux",
                "tas": [
                    "Stratux"
                ]
            },
            {
                "id": "msfs",
                "label": "Microsoft Flight Simulator",
                "tas": [
                    "Microsoft Flight Simulator"
                ]
            },
            {
                "id": "xplane",
                "label": "X-Plane",
                "tas": [
                    "X-Plane"
                ]
            },
            {
                "id": "simbrief",
                "label": "SimBrief",
                "tas": [
                    "SimBrief"
                ]
            },
            {
                "id": "vatsim",
                "label": "VATSIM",
                "tas": [
                    "VATSIM"
                ]
            },
            {
                "id": "signalk",
                "label": "Signal K",
                "tas": [
                    "SignalK",
                    "Signal K"
                ]
            },
            {
                "id": "nmea2000",
                "label": "NMEA 2000 marine networks",
                "tas": [
                    "NMEA 2000"
                ]
            },
            {
                "id": "victron",
                "label": "Victron Energy (BMV, Cerbo GX)",
                "tas": [
                    "Victron"
                ]
            },
            {
                "id": "garmin_zumo",
                "label": "Garmin zumo",
                "tas": [
                    "Garmin Zumo",
                    "garmin:zumo"
                ]
            },
            {
                "id": "garmin_inreach",
                "label": "Garmin inReach",
                "tas": [
                    "inReach"
                ]
            },
            {
                "id": "racechrono",
                "label": "RaceChrono",
                "tas": [
                    "RaceChrono"
                ]
            },
            {
                "id": "rever",
                "label": "REVER",
                "tas": [
                    "REVER"
                ]
            },
            {
                "id": "revzilla",
                "label": "RevZilla",
                "tas": [
                    "RevZilla"
                ]
            },
            {
                "id": "ioverlander",
                "label": "iOverlander",
                "tas": [
                    "iOverlander"
                ]
            },
            {
                "id": "mopeka",
                "label": "Mopeka tank sensors",
                "tas": [
                    "Mopeka"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "radio_astronomy",
        "label": "Amateur Radio, SDR & Astronomy Systems",
        "tas": [],
        "models": [
            {
                "id": "aprs",
                "label": "APRS (Automatic Packet Reporting System)",
                "tas": [
                    "APRS"
                ]
            },
            {
                "id": "wspr",
                "label": "WSPR (Weak Signal Propagation Reporter)",
                "tas": [
                    "WSPR"
                ]
            },
            {
                "id": "fldigi",
                "label": "Fldigi",
                "tas": [
                    "Fldigi"
                ]
            },
            {
                "id": "project_horus",
                "label": "Project Horus (Horus Binary telemetry)",
                "tas": [
                    "horus:telemetry"
                ]
            },
            {
                "id": "nina",
                "label": "N.I.N.A. (Nighttime Imaging 'N' Astronomy)",
                "tas": [
                    "N.I.N.A."
                ]
            },
            {
                "id": "kstars_ekos",
                "label": "KStars / Ekos",
                "tas": [
                    "KStars",
                    "Ekos"
                ]
            },
            {
                "id": "phd2",
                "label": "PHD2 Guiding",
                "tas": [
                    "PHD2"
                ]
            },
            {
                "id": "ascom",
                "label": "ASCOM",
                "tas": [
                    "ASCOM"
                ]
            },
            {
                "id": "sky_quality_meter",
                "label": "Unihedron Sky Quality Meter",
                "tas": [
                    "Sky Quality Meter",
                    "Sky Quality Meters"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "hobby_platforms",
        "label": "Collecting, Craft, Photography & Resale Platforms",
        "tas": [],
        "models": [
            {
                "id": "ravelry",
                "label": "Ravelry",
                "tas": [
                    "Ravelry"
                ]
            },
            {
                "id": "knitcompanion",
                "label": "knitCompanion",
                "tas": [
                    "knitCompanion"
                ]
            },
            {
                "id": "discogs",
                "label": "Discogs",
                "tas": [
                    "Discogs"
                ]
            },
            {
                "id": "bricklink",
                "label": "BrickLink",
                "tas": [
                    "BrickLink"
                ]
            },
            {
                "id": "comic_vine",
                "label": "Comic Vine",
                "tas": [
                    "Comic Vine"
                ]
            },
            {
                "id": "lightroom",
                "label": "Adobe Lightroom",
                "tas": [
                    "Lightroom"
                ]
            },
            {
                "id": "flickr",
                "label": "Flickr",
                "tas": [
                    "Flickr"
                ]
            },
            {
                "id": "shuttercount",
                "label": "ShutterCount",
                "tas": [
                    "ShutterCount"
                ]
            },
            {
                "id": "f3",
                "label": "F3 (Fight Flash Fraud)",
                "tas": [
                    "F3 SD",
                    "f3:card"
                ]
            },
            {
                "id": "fishbrain",
                "label": "Fishbrain",
                "tas": [
                    "Fishbrain"
                ]
            },
            {
                "id": "whering",
                "label": "Whering",
                "tas": [
                    "Whering"
                ]
            },
            {
                "id": "stylebook",
                "label": "Stylebook",
                "tas": [
                    "Stylebook"
                ]
            },
            {
                "id": "stockx",
                "label": "StockX",
                "tas": [
                    "StockX"
                ]
            },
            {
                "id": "goat",
                "label": "GOAT",
                "tas": [
                    "GOAT listing",
                    "GOAT listings",
                    "goat:listing"
                ]
            },
            {
                "id": "alias",
                "label": "Alias (GOAT seller app)",
                "tas": [
                    "Alias seller",
                    "Alias sales",
                    "alias:sale"
                ]
            },
            {
                "id": "chrono24",
                "label": "Chrono24",
                "tas": [
                    "Chrono24"
                ]
            },
            {
                "id": "watchbox",
                "label": "WatchBox",
                "tas": [
                    "WatchBox"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    },
    {
        "id": "social_services",
        "label": "Social, Community & Life-Admin Services",
        "tas": [],
        "models": [
            {
                "id": "nextdoor",
                "label": "Nextdoor",
                "tas": [
                    "Nextdoor"
                ]
            },
            {
                "id": "ring_neighbors",
                "label": "Ring Neighbors",
                "tas": [
                    "Ring Neighbors"
                ]
            },
            {
                "id": "linkedin",
                "label": "LinkedIn (connections)",
                "tas": [
                    "LinkedIn connection",
                    "LinkedIn connections",
                    "linkedin:connection"
                ]
            },
            {
                "id": "monica",
                "label": "Monica personal CRM",
                "tas": [
                    "Monica contact",
                    "Monica contacts",
                    "monica:contact"
                ]
            },
            {
                "id": "clay",
                "label": "Clay (personal CRM)",
                "tas": [
                    "Clay network",
                    "Clay relationships",
                    "clay:relationship"
                ]
            },
            {
                "id": "zola",
                "label": "Zola",
                "tas": [
                    "Zola"
                ]
            },
            {
                "id": "the_knot",
                "label": "The Knot",
                "tas": [
                    "The Knot"
                ]
            },
            {
                "id": "ancestry",
                "label": "Ancestry",
                "tas": [
                    "Ancestry hint",
                    "Ancestry hints"
                ]
            },
            {
                "id": "familysearch",
                "label": "FamilySearch",
                "tas": [
                    "FamilySearch"
                ]
            },
            {
                "id": "twentythree_and_me",
                "label": "23andMe",
                "tas": [
                    "23andMe"
                ]
            },
            {
                "id": "myheritage",
                "label": "MyHeritage",
                "tas": [
                    "MyHeritage"
                ]
            },
            {
                "id": "google_photos",
                "label": "Google Photos",
                "tas": [
                    "Google Photos"
                ]
            },
            {
                "id": "immich",
                "label": "Immich",
                "tas": [
                    "Immich"
                ]
            },
            {
                "id": "hibp",
                "label": "Have I Been Pwned",
                "tas": [
                    "Have I Been Pwned",
                    "Have-I-Been-Pwned",
                    "hibp:alert"
                ]
            },
            {
                "id": "olio",
                "label": "Olio",
                "tas": [
                    "Olio"
                ]
            },
            {
                "id": "repair_cafe",
                "label": "Repair Café",
                "tas": [
                    "Repair Cafe",
                    "Repair Café"
                ]
            },
            {
                "id": "usps",
                "label": "USPS change of address",
                "tas": [
                    "USPS change-of-address",
                    "usps:change"
                ]
            }
        ],
        "kind": "equipment",
        "vendor": "Multi-vendor"
    }
]


# Splunk Apps with pre-built dashboards (companion apps for TAs).
# Matched by substring against the UC's App/TA field, same as equipment matching.
SPLUNK_APPS = [
    {
        "name": "IT Essentials Work",
        "id": 5403,
        "url": "https://splunkbase.splunk.com/app/5403",
        "screenshots": [],
        "tas": ["Splunk_TA_nix", "Splunk_TA_windows"],
        "desc": "Modern dashboards for server performance, capacity planning and alerting across Unix/Linux and Windows",
        "predecessor": [
            {
                "name": "Splunk App for Unix and Linux",
                "id": 273,
                "url": "https://splunkbase.splunk.com/app/273",
            },
            {
                "name": "Splunk App for Windows Infrastructure",
                "id": 1680,
                "url": "https://splunkbase.splunk.com/app/1680",
            },
        ],
    },
    {
        "name": "Microsoft Azure App for Splunk",
        "id": 4882,
        "url": "https://splunkbase.splunk.com/app/4882",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/d55080b0-6d4d-11ec-baf2-ce06eb58cb63.jpeg",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/d7147ff0-6d4d-11ec-9e53-3e3d9b7eaa58.jpeg",
        ],
        "tas": ["Splunk_TA_microsoft-cloudservices", "Azure Monitor", "Azure Activity"],
        "desc": "Dashboards for Azure VMs, Metrics, Storage, Security Monitoring, Billing",
    },
    {
        "name": "Microsoft 365 App for Splunk",
        "id": 3786,
        "url": "https://splunkbase.splunk.com/app/3786",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/47862910-b938-11ec-bed4-4a49cc3b8a38.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/4aa6a7a0-b938-11ec-a542-32c4f9dd13a0.jpeg",
        ],
        "tas": ["Splunk_TA_MS_O365", "MS_O365", "Office 365"],
        "desc": "Dashboards for Azure AD, Defender 365, Exchange, SharePoint, Teams, Power BI",
    },
    {
        "name": "App for Cisco Network Data",
        "id": 1352,
        "url": "https://splunkbase.splunk.com/app/1352",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/47590b50-3981-11ed-807b-8e625ade07cf.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/4dc530fe-3981-11ed-b76f-8ad1f2b29da5.png",
        ],
        "tas": ["TA-cisco_ios", "cisco-ios", "cisco:ios"],
        "desc": "Dashboards and data models for Cisco Switches, Routers, WLAN Controllers",
    },
    {
        "name": "Cisco Security Cloud",
        "id": 7404,
        "url": "https://splunkbase.splunk.com/app/7404",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/37673b17-99fd-4dc1-a5f6-81b9cd15cab7.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/c8eb0ce4-f7bd-412d-950c-63c8c20da0a7.png",
        ],
        "tas": [
            "cisco-firepower",
            "cisco-asa",
            "cisco-ise",
            "Cisco Secure Firewall",
            "Cisco Secure Endpoint",
        ],
        "desc": "Modular dashboards and health checks for Cisco Secure Firewall, Duo, Endpoint",
    },
    {
        "name": "Cisco ThousandEyes App for Splunk",
        "id": 7719,
        "url": "https://splunkbase.splunk.com/app/7719",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/1e95cd84-404f-438c-8446-0426643c49a2.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/8e5ba70f-d63f-48af-9d03-cb837f61db45.png",
        ],
        "tas": ["ThousandEyes", "Cisco ThousandEyes"],
        "desc": "Pre-built dashboards for ThousandEyes agent tests, events, and activity logs",
    },
    {
        "name": "uberAgent UXM — Digital Employee Experience",
        "id": 1448,
        "url": "https://splunkbase.splunk.com/app/1448",
        "screenshots": [],
        "tas": [
            "uberAgent",
            "uberAgent UXM",
            "uberAgent ESA",
            "uberAgent:Session",
            "uberAgent:Logon",
            "uberAgent:Application",
            "uberAgent:Process",
            "uberAgent:Browser",
            "uberAgent:CitrixSite",
            "uberAgent:CitrixADC",
            "uberAgent:ESA",
        ],
        "desc": "Citrix uberAgent endpoint monitoring — session performance, logon analysis, application health, browser metrics, and security analytics for Citrix CVAD and Windows",
    },
    {
        "name": "Cisco DC Networking Application for Splunk",
        "id": 7777,
        "url": "https://splunkbase.splunk.com/app/7777",
        "screenshots": [],
        "tas": [
            "Cisco DC Networking",
            "cisco:aci",
            "cisco:nexus",
            "cisco:ndfc",
            "cisco:mds",
            "APIC",
            "NDFC",
            "NX-OS",
        ],
        "desc": "Dashboards and analytics for Cisco ACI, Nexus, NDFC, and MDS data center networking",
    },
    {
        "name": "Fortinet FortiGate App for Splunk",
        "id": 2800,
        "url": "https://splunkbase.splunk.com/app/2800",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/aa2b4e52-3252-11e5-84c5-02e61222c923.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/480c26fe-3254-11e5-a6ef-063854888a19.png",
        ],
        "tas": ["Fortinet", "FortiGate", "Splunk_TA_fortinet", "TA-fortinet_fortigate"],
        "desc": "Threat visualizations and analytics for FortiGate firewall and UTM data",
    },
    {
        "name": "Splunk App for Palo Alto Networks",
        "id": 7505,
        "url": "https://splunkbase.splunk.com/app/7505",
        "screenshots": [],
        "tas": ["Splunk_TA_paloalto", "Palo Alto"],
        "desc": "Dashboards for Palo Alto firewall traffic, threat, and GlobalProtect data",
        "predecessor": [
            {
                "name": "Palo Alto Networks App for Splunk",
                "id": 491,
                "url": "https://splunkbase.splunk.com/app/491",
            }
        ],
    },
    {
        "name": "Veeam App for Splunk",
        "id": 7312,
        "url": "https://splunkbase.splunk.com/app/7312",
        "screenshots": [
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/033805d0-fe3c-11ee-a32e-be99bb517a22.png",
            "https://cdn.splunkbase.splunk.com/media/public/screenshots/0a08b346-fe3c-11ee-9b85-7afc4dbed252.png",
        ],
        "tas": ["Veeam", "veeam"],
        "desc": "Monitoring and security dashboards for Veeam Backup job statuses and events",
    },
    {
        "name": "Zscaler Splunk App",
        "id": 3866,
        "url": "https://splunkbase.splunk.com/app/3866",
        "screenshots": [],
        "tas": ["Zscaler", "zscaler"],
        "desc": "Dashboards for Zscaler web usage, threat intelligence, DLP, and remote access",
    },
    {
        "name": "Netskope App for Splunk",
        "id": 6042,
        "url": "https://splunkbase.splunk.com/app/6042",
        "screenshots": [],
        "tas": ["Netskope", "netskope"],
        "desc": "Dashboards for Netskope cloud security, DLP, threat protection, and CASB events",
    },
    {
        "name": "Check Point App for Splunk",
        "id": 4293,
        "url": "https://splunkbase.splunk.com/app/4293",
        "screenshots": [],
        "tas": ["Check Point", "checkpoint", "cp_log"],
        "desc": "Threat analysis and reporting for Check Point networks, cloud, endpoints, and SASE",
    },
    {
        "name": "Cloudflare App for Splunk",
        "id": 4501,
        "url": "https://splunkbase.splunk.com/app/4501",
        "screenshots": [],
        "tas": ["Cloudflare", "cloudflare"],
        "desc": "Dashboards for Cloudflare performance, security, Zero Trust, and DNS analytics",
    },
    {
        "name": "Akamai Guardicore Add-on for Splunk",
        "id": 7426,
        "url": "https://splunkbase.splunk.com/app/7426",
        "screenshots": [],
        "tas": ["Guardicore", "guardicore"],
        "desc": "Microsegmentation data from Akamai Guardicore Centra for asset protection and compliance",
    },
    {
        "name": "Forcepoint Insights SIEM App",
        "id": 8053,
        "url": "https://splunkbase.splunk.com/app/8053",
        "screenshots": [],
        "tas": ["Forcepoint", "forcepoint"],
        "desc": "Centralized visibility into Forcepoint ONE SSE logs with prebuilt dashboards",
    },
    {
        "name": "Splunk App for Jenkins",
        "id": 3332,
        "url": "https://splunkbase.splunk.com/app/3332",
        "screenshots": [],
        "tas": ["Jenkins", "jenkins"],
        "desc": "Dashboards for Jenkins job and build status, console logs, test results",
    },
    {
        "name": "Splunk Add-on for F5 BIG-IP",
        "id": 2680,
        "url": "https://splunkbase.splunk.com/app/2680",
        "screenshots": [],
        "tas": ["Splunk_TA_f5-bigip", "F5", "BIG-IP"],
        "desc": "Collects network traffic, system logs and performance metrics from F5 BIG-IP",
    },
    {
        "name": "Splunk Add-on for ServiceNow",
        "id": 1928,
        "url": "https://splunkbase.splunk.com/app/1928",
        "screenshots": [],
        "tas": ["Splunk_TA_snow", "ServiceNow"],
        "desc": "Collects ServiceNow incidents, events, change and CMDB data via REST APIs",
    },
]

# Known Splunkbase Technology Add-ons (TAs) — matched against uc["t"] to add direct links.
# Only entries whose Splunkbase URLs have been verified (HTTP 200) are included.
SPLUNK_TAS = [
    {"name": "Splunk Add-on for Unix and Linux", "id": 833, "tas": ["Splunk_TA_nix"]},
    {"name": "Splunk Add-on for Microsoft Windows", "id": 742, "tas": ["Splunk_TA_windows"]},
    {"name": "Splunk Add-on for AWS", "id": 1876, "tas": ["Splunk_TA_aws"]},
    {
        "name": "Splunk Add-on for Microsoft Cloud Services",
        "id": 3110,
        "tas": ["Splunk_TA_microsoft-cloudservices"],
    },
    {
        "name": "Splunk Add-on for Microsoft Office 365",
        "id": 4055,
        "tas": ["Splunk_TA_MS_O365", "MS_O365"],
    },
    {
        "name": "Splunk Add-on for Google Cloud Platform",
        "id": 3088,
        "tas": ["Splunk_TA_google-cloudplatform"],
    },
    {
        "name": "Splunk Add-on for Google Workspace",
        "id": 5556,
        "tas": ["Splunk_TA_GoogleWorkspace"],
    },
    {"name": "Splunk Add-on for VMware", "id": 3258, "tas": ["Splunk_TA_vmware", "TA-vmware"]},
    {"name": "Palo Alto Networks Add-on for Splunk", "id": 2757, "tas": ["Splunk_TA_paloalto"]},
    {
        "name": "Splunk Add-on for Fortinet FortiGate",
        "id": 2846,
        "tas": ["Splunk_TA_fortinet", "TA-fortinet_fortigate"],
    },
    {"name": "Splunk Add-on for Checkpoint", "id": 3435, "tas": ["Splunk_TA_checkpoint"]},
    {"name": "Splunk Add-on for ServiceNow", "id": 1767, "tas": ["Splunk_TA_snow"]},
    {"name": "Zscaler Add-on for Splunk", "id": 3865, "tas": ["Splunk_TA_zscaler", "Zscaler"]},
    {
        "name": "Netskope Add-on for Splunk",
        "id": 3808,
        "tas": ["Netskope Add-on for Splunk", "netskope"],
    },
    {"name": "Symantec WSS Add-on for Splunk", "id": 3856, "tas": ["Symantec WSS", "symantec"]},
    {
        "name": "SonicWall SMA 1000 TA for Splunk",
        "id": 6670,
        "tas": ["SonicWall SMA", "dell:sonicwall"],
    },
    {
        "name": "Cisco Meraki Add-on for Splunk",
        "id": 5580,
        "tas": ["Cisco Meraki", "Splunkbase 5580"],
    },
    {
        "name": "Splunk Add-on for Citrix NetScaler",
        "id": 2770,
        "tas": ["Splunk_TA_citrix-netscaler", "citrix:netscaler", "NetScaler", "Citrix ADC"],
    },
    {
        "name": "Cisco Intersight Add-on for Splunk",
        "id": 7828,
        "tas": ["Cisco Intersight Add-on", "cisco:intersight", "Intersight"],
    },
    {"name": "Splunk Add-on for Cisco ASA", "id": 1621, "tas": ["cisco-asa", "Cisco ASA"]},
    {
        "name": "Splunk Add-on for Cisco ISE",
        "id": 1843,
        "tas": ["Splunk_TA_cisco-ise", "cisco-ise"],
    },
    {"name": "Splunk Add-on for Cisco IOS", "id": 1467, "tas": ["TA-cisco_ios"]},
    {"name": "Okta Identity Cloud Add-on for Splunk", "id": 4412, "tas": ["Splunk_TA_okta"]},
    {"name": "Splunk Add-on for Nessus", "id": 2804, "tas": ["Splunk_TA_nessus"]},
    {
        "name": "OT Security Add-on for Splunk",
        "id": 5151,
        "tas": ["OT Security Add-on", "Splunkbase 5151"],
    },
    {
        "name": "Nozomi Networks Universal Add-on",
        "id": 6905,
        "url": "https://splunkbase.splunk.com/app/6905",
        "screenshots": [],
        "tas": ["Nozomi Networks Universal Add-on", "Splunkbase 6905", "nozomi"],
        "desc": "Retrieves data from Nozomi Guardian sensors, CMC, and Vantage for OT/ICS cybersecurity and operational visibility",
        "predecessor": [
            {
                "name": "Nozomi Networks Sensor Add-on",
                "id": 5316,
                "url": "https://splunkbase.splunk.com/app/5316",
            }
        ],
    },
    {
        "name": "CCX Extensions for Nozomi Networks",
        "id": 6796,
        "url": "https://splunkbase.splunk.com/app/6796",
        "screenshots": [],
        "tas": ["CCX Extensions for Nozomi", "Splunkbase 6796"],
        "desc": "CIM-compliant field mappings for Nozomi Networks sourcetypes (Alerts, IDS, Network Traffic, Inventory)",
    },
    {"name": "TA for Zeek", "id": 5466, "tas": ["Splunkbase 5466", "TA for Zeek"]},
    {"name": "CrowdStrike Falcon Event Streams TA", "id": 5082, "tas": ["TA-crowdstrike-falcon"]},
    {"name": "Splunk Add-on for Carbon Black", "id": 4679, "tas": ["Splunk_TA_vmware_carbonblack"]},
    {"name": "TA for Tanium", "id": 6076, "tas": ["Splunk_TA_tanium"]},
]

# Link to the common implementation guide (apps, inputs.conf, Splunk directory)
IMPLEMENTATION_GUIDE_LINK = "docs/implementation-guide.md"


def assign_regulations(uc, cat_id, sub_id):
    """Auto-assign regulation tags based on title/subcategory heuristics.
    Tier 1: explicit title/subcategory matches (high confidence).
    Tier 2: keyword-based (moderate confidence).
    Tier 3: broad frameworks like ISO 27001, NIST CSF — manual only."""
    auto = set()
    title = uc.get("n", "").lower()
    cat_str = str(cat_id)
    sub_str = str(sub_id)

    # Tier 1: explicit matches in 10.12 and 14.2
    if sub_str.startswith("10.12"):
        if "pci" in title:
            auto.add("PCI DSS")
        if "hipaa" in title:
            auto.add("HIPAA")
        if "sox" in title:
            auto.add("SOX")
        if "fedramp" in title:
            auto.add("FedRAMP")
        if "cmmc" in title:
            auto.add("CMMC")
        if "nist" in title:
            auto.add("NIST 800-53")
        if "fisma" in title:
            auto.add("FISMA")
        if "cjis" in title:
            auto.add("CJIS")
    if sub_str.startswith("14.2") and "nerc cip" in title:
        auto.add("NERC CIP")
    if sub_str.startswith("10.14") and "nerc cip" in title:
        auto.add("NERC CIP")

    # 21.11 UCs get their regulation from subcategory context
    if sub_str.startswith("21.11"):
        if "gdpr" in title:
            auto.add("GDPR")
        if "nis2" in title:
            auto.add("NIS2")
        # Category 12 (Application Performance) has "dora" in unrelated UC titles
        if "dora" in title and cat_str != "12":
            auto.add("DORA")
        if "ccpa" in title or "cpra" in title:
            auto.add("CCPA")
        if "mifid" in title:
            auto.add("MiFID II")
        if "iso 27001" in title or "isms" in title:
            auto.add("ISO 27001")
        if "nist csf" in title:
            auto.add("NIST CSF")
        if "soc 2" in title:
            auto.add("SOC 2")

    # Tier 2: keyword-based
    for kw in (
        "pii",
        "data masking",
        "data retention",
        "data subject",
        "personal data",
        "anonymization",
        "pseudonymization",
        "data protection",
    ):
        if kw in title:
            auto.add("GDPR")
            auto.add("CCPA")
            break
    if "consent" in title and "consent admin" not in title:
        auto.add("GDPR")
    if "cardholder" in title or "payment card" in title:
        auto.add("PCI DSS")
    if "pci" in title and "PCI DSS" not in auto:
        auto.add("PCI DSS")
    if "ephi" in title or "protected health information" in title:
        auto.add("HIPAA")
    if "segregation of duties" in title:
        auto.add("SOX")
    if "nerc cip" in title or "bes cyber" in title:
        auto.add("NERC CIP")
    if "dora" in title and cat_str != "12":
        auto.add("DORA")

    return sorted(auto)


# Premium Splunk products that require separate licensing
PREMIUM_APPS = [
    {
        "label": "Splunk Enterprise Security",
        "ta_keywords": ["enterprise security", "escu", "es correlation"],
        "name_keywords": [],
    },
    {
        "label": "Splunk IT Service Intelligence (ITSI)",
        "ta_keywords": ["itsi", "it service intelligence"],
        "name_keywords": ["itsi"],
    },
    {
        "label": "Splunk SOAR",
        "ta_keywords": ["soar", "phantom"],
        "name_keywords": ["soar playbook", "soar forwarding"],
    },
    {
        "label": "Splunk User Behavior Analytics (UBA)",
        "ta_keywords": ["uba", "user behavior analytics"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Edge Hub",
        "ta_keywords": ["edge hub", "splunk edge hub"],
        "name_keywords": [],
    },
    {
        "label": "Splunk OT Intelligence",
        "ta_keywords": ["ot intelligence", "splunk oti"],
        "name_keywords": [],
    },
    {
        "label": "Splunk OT Security Add-on",
        "ta_keywords": ["ot security add-on"],
        "name_keywords": [],
    },
    {
        "label": "Splunk App for Fraud Analytics",
        "ta_keywords": ["fraud analytics"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Behavioral Profiling App",
        "ta_keywords": ["behavioral profiling"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Airport Ground Operations App",
        "ta_keywords": ["airport ground operations"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Intelligence Management",
        "ta_keywords": ["intelligence management", "trustar"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Attack Analyzer",
        "ta_keywords": ["attack analyzer"],
        "name_keywords": [],
    },
    {
        "label": "Splunk Asset and Risk Intelligence",
        "ta_keywords": ["asset and risk intelligence"],
        "name_keywords": [],
    },
]


def assign_premium(uc):
    """Auto-assign premium app labels based on TA field and UC name.
    Only checks TA and name fields (not implementation/SPL) to avoid tagging
    optional recommendations as requirements."""
    ta = (uc.get("t", "") or "").lower()
    name = (uc.get("n", "") or "").lower()

    matched = []
    for app in PREMIUM_APPS:
        for kw in app["ta_keywords"]:
            if kw in ta:
                matched.append(app["label"])
                break
        else:
            for kw in app["name_keywords"]:
                if kw in name:
                    matched.append(app["label"])
                    break

    if not matched:
        return ""
    return ", ".join(sorted(set(matched)))


# ---------------------------------------------------------------------------
# Premium-app canonicalisation — collapses author-written ``uc.premium``
# strings (often comma-joined products plus parenthetical notes like
# ``"(optional — risk notables …)"``) into the small set of canonical
# Splunk premium-product labels that drive the "Premium Apps" advanced-filter
# dropdown in ``index.html``. Without this collapse the dropdown lists every
# distinct full string (200+ entries, one per UC-specific qualifier) instead
# of one entry per Splunk premium product.
# ---------------------------------------------------------------------------

# (alias_substring → canonical_label). Matching is case-insensitive
# substring contains against the de-parened input. The runtime-built
# ``_PREMIUM_APP_ALIASES_BY_LENGTH`` re-sorts these longest-first so the
# most-specific alias always wins (e.g. ``splunk it service intelligence``
# before ``splunk itsi`` before ``splunk it``).
_PREMIUM_APP_ALIASES: tuple[tuple[str, str], ...] = (
    # Splunk Enterprise Security
    ("splunk enterprise security", "Splunk Enterprise Security"),
    # IT Service Intelligence (ITSI)
    ("splunk it service intelligence", "Splunk IT Service Intelligence (ITSI)"),
    ("splunk itsi", "Splunk IT Service Intelligence (ITSI)"),
    # User Behavior Analytics (UBA)
    ("splunk user behavior analytics", "Splunk User Behavior Analytics (UBA)"),
    ("splunk uba", "Splunk User Behavior Analytics (UBA)"),
    # Machine Learning Toolkit (MLTK)
    ("splunk machine learning toolkit", "Splunk Machine Learning Toolkit (MLTK)"),
    ("splunk mltk", "Splunk Machine Learning Toolkit (MLTK)"),
    # SOAR (formerly Phantom)
    ("splunk soar", "Splunk SOAR"),
    ("splunk phantom", "Splunk SOAR"),
    # Edge Hub
    ("splunk edge hub", "Splunk Edge Hub"),
    # OT family
    ("splunk ot security add-on", "Splunk OT Security Add-on"),
    ("splunk ot security add on", "Splunk OT Security Add-on"),
    ("splunk ot security addon", "Splunk OT Security Add-on"),
    ("splunk ot intelligence", "Splunk OT Intelligence"),
    ("splunk oti", "Splunk OT Intelligence"),
    # Domain / industry apps
    ("splunk app for fraud analytics", "Splunk App for Fraud Analytics"),
    ("splunk behavioral profiling", "Splunk Behavioral Profiling App"),
    ("splunk airport ground operations", "Splunk Airport Ground Operations App"),
    ("splunk intelligence management", "Splunk Intelligence Management"),
    ("splunk attack analyzer", "Splunk Attack Analyzer"),
    ("splunk asset and risk intelligence", "Splunk Asset and Risk Intelligence"),
)

_PREMIUM_APP_ALIASES_BY_LENGTH: tuple[tuple[str, str], ...] = tuple(
    sorted(_PREMIUM_APP_ALIASES, key=lambda kv: -len(kv[0]))
)


def _strip_trailing_parens(name: str) -> str:
    """Strip any balanced trailing ``(...)`` groups from a product name."""
    s = (name or "").strip()
    while s.endswith(")"):
        depth = 0
        i = len(s) - 1
        while i >= 0:
            if s[i] == ")":
                depth += 1
            elif s[i] == "(":
                depth -= 1
            if depth == 0:
                break
            i -= 1
        if i <= 0:
            break
        new = s[:i].rstrip()
        if not new:
            break
        s = new
    return s


def _split_premium_apps(text: str) -> list[str]:
    """Split a premium-apps string on top-level commas (commas outside parens)."""
    if not isinstance(text, str):
        return []
    out: list[str] = []
    depth = 0
    buf: list[str] = []
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            piece = "".join(buf).strip()
            if piece:
                out.append(piece)
            buf = []
        else:
            buf.append(ch)
    piece = "".join(buf).strip()
    if piece:
        out.append(piece)
    return out


def canonicalize_premium_app_name(name: str) -> str:
    """Map an arbitrary premium-app name to a canonical Splunk product label.

    The input ``name`` is one piece of a UC's ``premium`` string (already
    split on top-level commas). Trailing parenthetical notes are stripped,
    then a case-insensitive substring match runs against the longest-first
    alias table. Falls back to the de-noted input when no alias matches so
    newly introduced products surface in the dropdown even before they are
    added to the alias table.
    """
    if not isinstance(name, str):
        return ""
    bare = _strip_trailing_parens(name).strip()
    if not bare:
        return ""
    low = bare.lower()
    for alias_sub, canonical in _PREMIUM_APP_ALIASES_BY_LENGTH:
        if alias_sub in low:
            return canonical
    return bare


def extract_premium_app_keys(text: str) -> list[str]:
    """Parse a legacy ``uc['premium']`` string into a deduped, sorted list of
    canonical premium-app product labels.

    Returns ``[]`` for empty input. The returned list is always sorted
    alphabetically so it matches the dropdown facet order.
    """
    if not text:
        return []
    seen: list[str] = []
    for piece in _split_premium_apps(text):
        name = canonicalize_premium_app_name(piece)
        if name and name not in seen:
            seen.append(name)
    seen.sort()
    return seen


# --- ESCU Detection Classification ------------------------------------------------
# Detection types from ESCU that represent the methodology
ESCU_METHODOLOGY_TYPES = {"ttp", "anomaly", "hunting", "baseline", "correlation"}

# Detection types from ESCU that represent entity/risk_object_type rather than methodology
ESCU_ENTITY_LABELS = {
    "system": "host or system",
    "user": "user account",
    "process_name": "process",
    "process": "process",
    "parent_process_name": "parent process",
    "parent_process": "parent process",
    "ip_address": "IP address",
    "file_name": "file",
    "file_path": "file path",
    "file_hash": "file hash",
    "url": "URL",
    "domain": "domain",
    "http_user_agent": "HTTP user agent",
    "signature": "detection signature",
    "email_subject": "email",
    "email_address": "email address",
    "service": "service",
    "registry_path": "registry key",
    "registry_value_text": "registry value",
    "registry_value_name": "registry value",
    "command": "command",
    "certificate_serial": "certificate",
    "other": "entity",
    "operational metrics": "operational metric",
}


def is_escu_detection(uc):
    """True if use case is an ESCU/SSE detection rule (has ESCU in App/TA and a detection type)."""
    ta = (uc.get("t") or "").lower()
    return ("escu" in ta or "security essentials" in ta) and bool((uc.get("dtype") or "").strip())


def _escu_is_rba(uc):
    """True if the ESCU detection uses Risk-Based Alerting."""
    spl = (uc.get("q") or "").lower()
    dtype_low = (uc.get("dtype") or "").strip().lower()
    if "risk.all_risk" in spl or "risk_object" in spl:
        return True
    if dtype_low in ESCU_ENTITY_LABELS:
        return True
    return False


def _escu_classify(uc):
    """Classify an ESCU detection into (methodology, entity_label, is_rba)."""
    dtype = (uc.get("dtype") or "TTP").strip()
    dtype_low = dtype.lower()
    is_rba = _escu_is_rba(uc)

    if dtype_low in ESCU_METHODOLOGY_TYPES:
        methodology = "TTP" if dtype_low == "ttp" else dtype_low.capitalize()
        entity_label = None
    elif dtype_low in ESCU_ENTITY_LABELS:
        methodology = "TTP"
        entity_label = ESCU_ENTITY_LABELS[dtype_low]
    else:
        methodology = "TTP"
        entity_label = None

    return methodology, entity_label, is_rba


def generate_escu_short_impl(uc):
    """Generate a concise, type-specific implementation summary for ESCU detections."""
    methodology, entity_label, is_rba = _escu_classify(uc)
    d = (uc.get("d") or "the required data sources").strip().rstrip(".")

    if methodology == "Hunting":
        return (
            "ESCU Hunting detection \u2014 not designed for automated alerting. "
            "Run ad-hoc or on a low-frequency schedule from Splunk Enterprise Security for analyst-driven investigation. "
            "Requires %s ingested and CIM-normalized." % d
        )
    if methodology == "Anomaly":
        return (
            "ESCU Anomaly detection \u2014 requires a baseline period (7\u201314 days minimum) before results are actionable. "
            "Enable in ES Content Management as a Correlation Search. "
            "Requires %s ingested and CIM-normalized." % d
        )
    if methodology == "Baseline":
        return (
            "ESCU Baseline detection \u2014 establishes normal behavior patterns used by companion Anomaly detections. "
            "Enable in ES Content Management; does not generate alerts independently. "
            "Requires %s ingested and CIM-normalized." % d
        )
    if is_rba:
        ec = " attributed to %s entities" % entity_label if entity_label else ""
        return (
            "ESCU Risk-Based Alerting detection. Enable in ES Content Management as a Correlation Search. "
            "Generates risk events%s \u2014 Notable Events fire when an entity\u2019s cumulative risk "
            "exceeds the configured threshold. Requires %s ingested and CIM-normalized." % (ec, d)
        )
    return (
        "ESCU %s detection. Enable in ES Content Management as a Correlation Search. "
        "Generates Notable Events directly when triggered. "
        "Requires %s ingested and CIM-normalized." % (methodology, d)
    )


def generate_escu_detailed_impl(uc):
    """Generate high-quality Enterprise Security implementation guidance for ESCU detections."""
    name = (uc.get("n") or "Detection").strip()
    data_sources = (uc.get("d") or "See Data Sources above").strip()
    spl = (uc.get("q") or "").strip()
    kfp = (uc.get("kfp") or "").strip()
    mitre = uc.get("mitre") or []
    cim_models = uc.get("a") or []
    sdomain = (uc.get("sdomain") or "").strip()

    methodology, entity_label, is_rba = _escu_classify(uc)

    lines = []

    # ---- Header ----
    lines.append("Enterprise Security Detection Rule")
    lines.append("")

    method_descs = {
        "TTP": "a TTP (Tactics, Techniques, and Procedures) detection that identifies known adversary behaviors with high fidelity",
        "Hunting": "a Hunting detection designed for analyst-driven threat hunting rather than automated alerting",
        "Anomaly": "an Anomaly detection that identifies statistical deviations from established baseline behavior",
        "Baseline": "a Baseline detection that establishes normal behavior patterns to support companion Anomaly detections",
        "Correlation": "a Correlation detection that aggregates and correlates signals from multiple detection sources",
    }
    method_desc = method_descs.get(methodology, "a %s detection" % methodology)

    intro = '"%s" is %s, sourced from the Splunk Enterprise Security Content Update (ESCU).' % (
        name,
        method_desc,
    )

    if is_rba and methodology not in ("Hunting", "Baseline"):
        if entity_label:
            intro += (
                " It operates within the Risk-Based Alerting (RBA) framework, attributing risk to %s entities."
                " Rather than generating standalone alerts, each firing contributes a risk score to the identified"
                " entity \u2014 Notable Events are created only when cumulative risk exceeds the configured threshold,"
                " significantly reducing alert fatigue while preserving detection coverage."
                % entity_label
            )
        else:
            intro += (
                " It operates within the Risk-Based Alerting (RBA) framework."
                " Rather than generating standalone alerts, it contributes risk scores to identified entities \u2014"
                " Notable Events are created only when cumulative risk exceeds the threshold."
            )
    elif methodology == "Hunting":
        intro += (
            " Hunting detections are not intended for automated alerting."
            " They are run on-demand or on a low-frequency schedule by security analysts"
            " investigating specific threat hypotheses."
        )
    elif methodology == "Baseline":
        intro += (
            " Baseline detections do not generate alerts independently."
            " They establish behavioral norms used by companion Anomaly detections."
        )
    elif methodology == "Anomaly":
        intro += (
            " Anomaly detections require a baseline period to learn normal behavior before"
            " results become actionable. When triggered, deviations generate Notable Events"
            " for analyst investigation."
        )
    else:
        intro += " When triggered, it creates a Notable Event in the Incident Review dashboard for analyst triage."

    lines.append(intro)
    lines.append("")

    # ---- Prerequisites ----
    lines.append("Prerequisites")
    lines.append("")
    lines.append(
        "\u2022 Splunk Enterprise Security 7.x or later with the ES Content Update (ESCU) app installed and up to date."
    )
    lines.append(
        "\u2022 Data sources: %s. Must be ingested into Splunk and normalized to the Common Information Model (CIM)"
        " via the appropriate Technology Add-on." % data_sources
    )

    real_cim = [m for m in cim_models if m.upper() != "N/A"] if cim_models else []
    if real_cim:
        lines.append(
            "\u2022 Data Model Acceleration: enable DMA for %s under Settings \u2192 Data Models."
            " Set the acceleration summary range to cover the detection\u2019s lookback window"
            " (typically 7 days minimum)." % ", ".join(real_cim)
        )

    if sdomain:
        domain_prereqs = {
            "endpoint": "Configure endpoint data collection (Sysmon, EDR agents, Windows Security Event Logs) and verify the Endpoint data model is populated and accelerated.",
            "network": "Ensure network traffic, DNS, and proxy logs are flowing and the Network Traffic and Network Resolution data models are populated.",
            "threat": "Configure threat intelligence feeds and verify the Threat Intelligence data model is populated for IOC matching.",
            "identity": "Ensure authentication and identity logs are ingested. Configure the Asset and Identity framework with your CMDB and HR data sources for entity enrichment.",
            "access": "Verify access control and authorization logs are ingested and the Authentication data model is accelerated.",
            "audit": "Ensure audit trail data is ingested with proper timestamp parsing and CIM field mappings.",
        }
        desc = domain_prereqs.get(
            sdomain.lower(),
            "Ensure data relevant to the %s security domain is ingested and CIM-normalized."
            % sdomain,
        )
        lines.append("\u2022 Security domain (%s): %s" % (sdomain, desc))

    if mitre:
        lines.append(
            "\u2022 MITRE ATT&CK: %s. Review the ATT&CK matrix for adjacent techniques"
            " to identify detection coverage gaps in your environment." % ", ".join(mitre)
        )

    lines.append("")

    # ---- Deployment ----
    lines.append("Deployment")
    lines.append("")

    if methodology == "Hunting":
        lines.append(
            "1. In Enterprise Security, navigate to Configure \u2192 Content \u2192 Content Management."
        )
        lines.append('2. Search for "%s" or filter by Analytic Story.' % name)
        lines.append(
            "3. Hunting detections are typically left disabled for automated scheduling."
            " Instead, run them on-demand from the Search bar or schedule at low frequency (daily or weekly)."
        )
        lines.append(
            "4. Review results manually \u2014 hunting detections cast a wider net and expect"
            " analyst judgment to separate signal from noise."
        )
        lines.append(
            "5. When results warrant further investigation, create a Notable Event manually"
            " or initiate your incident response workflow."
        )
    elif methodology == "Baseline":
        lines.append(
            "1. In Enterprise Security, navigate to Configure \u2192 Content \u2192 Content Management."
        )
        lines.append('2. Search for "%s" or filter by Analytic Story.' % name)
        lines.append(
            "3. Enable the Baseline detection and allow it to run for at least 14 days"
            " to establish reliable behavioral norms."
        )
        lines.append(
            "4. Locate the companion Anomaly detection(s) in the same Analytic Story \u2014"
            " they depend on the baseline data this detection produces."
        )
        lines.append(
            "5. Baseline detections do not require alert actions."
            " Focus on ensuring consistent data ingestion during the baseline period."
        )
    elif is_rba:
        lines.append(
            "1. In Enterprise Security, navigate to Configure \u2192 Content \u2192 Content Management."
        )
        lines.append(
            '2. Search for "%s" or filter by Analytic Story to locate the detection.' % name
        )
        lines.append(
            "3. Review the detection\u2019s configuration: scheduling interval, risk score weight,"
            " and risk message template. The default risk score reflects the detection\u2019s relative"
            " severity \u2014 adjust based on your organization\u2019s risk tolerance."
        )
        lines.append(
            "4. Enable the detection. It will run as a scheduled Correlation Search and write risk events"
            " to the risk index when conditions are met."
        )
        lines.append(
            '5. Verify the Risk Notable aggregation rule is enabled (Content Management \u2192 search for "Risk Notable").'
            " This is the correlation search that fires when an entity\u2019s cumulative risk score"
            " crosses the configured threshold, creating the Notable Event that analysts investigate."
        )
        lines.append(
            "6. Optionally configure Adaptive Response Actions on this detection \u2014 for example,"
            " automatically enriching risk events with threat intelligence lookups, adding entities to a"
            " triage watchlist, or triggering a SOAR playbook for high-confidence detections."
        )
    else:
        lines.append(
            "1. In Enterprise Security, navigate to Configure \u2192 Content \u2192 Content Management."
        )
        lines.append('2. Search for "%s" or filter by Analytic Story.' % name)
        lines.append(
            "3. Review the detection configuration \u2014 verify the scheduling interval and"
            " throttling settings match your operational tempo."
        )
        lines.append(
            "4. Enable the detection as a Correlation Search."
            " It will create Notable Events directly when triggered."
        )
        lines.append(
            "5. Set the Notable Event severity and urgency appropriate to your environment\u2019s risk posture."
        )
        lines.append(
            "6. Configure Adaptive Response Actions: email notifications, ServiceNow ticket creation,"
            " SOAR playbook triggers, or other response workflows."
        )

    lines.append("")

    # ---- Tuning ----
    lines.append("Tuning and False Positive Management")
    lines.append("")

    if kfp and kfp.strip() not in ("", "|"):
        lines.append("Known false positives for this detection: %s" % kfp)
        lines.append("")

    if is_rba and methodology not in ("Hunting", "Baseline"):
        lines.append(
            "\u2022 Adjust the risk score weight in Content Management."
            " Start with the ESCU default and increase for detections that consistently"
            " produce true positives in your environment; decrease for noisy detections."
        )
        lines.append(
            "\u2022 Use the Risk Analysis dashboard in ES to identify which detections contribute"
            " the most risk events and which entities are most frequently flagged \u2014"
            " this reveals both coverage strengths and tuning opportunities."
        )
        lines.append(
            "\u2022 Create lookup-based suppressions for known-good activity: approved administrative"
            " tools, vulnerability scanner IPs, scheduled batch processes, and maintenance windows."
        )
        lines.append(
            "\u2022 If the detection fires frequently on a specific entity that is consistently benign,"
            " consider adding a per-entity risk exception rather than disabling the detection entirely \u2014"
            " this preserves coverage for other entities."
        )
    elif methodology == "Anomaly":
        lines.append(
            "\u2022 Allow a minimum 7\u201314 day baseline period before treating results as actionable."
            " Anomaly detections need sufficient data to establish reliable behavioral norms."
        )
        lines.append(
            "\u2022 Review and adjust the statistical threshold (standard deviation multiplier or count threshold)"
            " based on your environment\u2019s natural variance. Start conservative and tighten over time."
        )
        lines.append(
            "\u2022 Exclude recurring legitimate patterns: automated processes, scheduled reports,"
            " batch jobs, and other predictable activity that creates expected outliers."
        )
        lines.append(
            "\u2022 Re-evaluate the baseline periodically \u2014 organizational changes"
            " (mergers, new applications, infrastructure migrations) can shift behavioral norms."
        )
    elif methodology == "Hunting":
        lines.append(
            "\u2022 Hunting detections are expected to produce broader result sets that require analyst"
            " interpretation. Focus on refining the search scope (time range, specific hosts or users)"
            " rather than eliminating all noise."
        )
        lines.append(
            "\u2022 Maintain a hunting journal documenting hypotheses tested, results found,"
            " and detection improvements identified."
        )
        lines.append(
            "\u2022 Share high-fidelity findings with the detection engineering team to convert"
            " recurring hunting patterns into automated TTP or Anomaly detections."
        )
    else:
        lines.append(
            "\u2022 Review the detection\u2019s filter criteria and adjust for known-good activity in your environment."
        )
        lines.append(
            "\u2022 Configure throttling in Content Management to prevent duplicate Notable Events"
            " for the same entity within a configurable window"
            " (typically 1\u201324 hours depending on detection frequency)."
        )
        lines.append(
            "\u2022 Use Notable Event Suppression for entities or patterns that are consistently benign"
            " after investigation."
        )

    lines.append("")

    # ---- Analyst Workflow ----
    if methodology != "Baseline":
        lines.append("Analyst Response Workflow")
        lines.append("")

        if is_rba and methodology != "Hunting":
            lines.append("When a Risk Notable fires for an entity associated with this detection:")
            lines.append("")
            lines.append(
                "1. Open the Notable Event in Incident Review. Examine the entity\u2019s risk"
                " timeline \u2014 this detection is one of potentially many contributing risk signals."
                " The composite risk score provides more context than any single detection alone."
            )
            lines.append(
                "2. Review the Risk Message and Analytic Story annotations to understand what"
                " adversary behavior was detected and its position in the MITRE ATT&CK kill chain."
            )

            domain_investigation = {
                "endpoint": (
                    "3. Pivot to the Asset Investigator to review the host\u2019s recent process executions,"
                    " file modifications, registry changes, and network connections."
                    " Cross-reference with EDR telemetry for process trees and parent-child relationships."
                ),
                "network": (
                    "3. Pivot to the Asset Investigator to review the device\u2019s network connections,"
                    " DNS queries, and traffic volume patterns."
                    " Check for beaconing behavior, unusual destination IPs, or data exfiltration indicators."
                ),
                "identity": (
                    "3. Pivot to the Identity Investigator to review the user\u2019s authentication history,"
                    " privilege usage, and access patterns across systems."
                    " Check for impossible travel, off-hours activity, or access outside the user\u2019s normal scope."
                ),
                "access": (
                    "3. Pivot to the Identity Investigator and the Access Anomalies dashboard to review"
                    " authorization patterns, privilege escalation, and resource access."
                    " Verify against the user\u2019s role and recent access requests."
                ),
            }
            lines.append(
                domain_investigation.get(
                    sdomain.lower() if sdomain else "",
                    "3. Pivot to the Asset Investigator or Identity Investigator to review the entity\u2019s"
                    " full activity timeline and correlate with threat intelligence and other security events.",
                )
            )

            lines.append(
                "4. Assess the full scope: check for related risk events from the same Analytic Story"
                " and from other entities that may indicate lateral movement or a coordinated attack."
            )
            lines.append(
                "5. Determine disposition: True Positive (initiate incident response),"
                " Benign True Positive (legitimate activity \u2014 document and consider tuning),"
                " or False Positive (add suppression and adjust detection)."
            )
            lines.append(
                "6. Update the Notable Event status, set the owner, and document findings"
                " in the investigation notes for audit trail and team visibility."
            )

        elif methodology == "Hunting":
            lines.append("When reviewing Hunting results:")
            lines.append("")
            lines.append(
                "1. Run the search manually or review scheduled results."
                " Evaluate each returned event against your threat hypothesis"
                " \u2014 not every result indicates compromise."
            )
            lines.append(
                "2. Cross-reference findings with current threat intelligence,"
                " recent security advisories, and outputs from other detection sources."
            )
            lines.append(
                "3. If suspicious activity is confirmed, create a Notable Event or"
                " escalate directly to your incident response process with the supporting evidence."
            )
            lines.append(
                "4. Document the hunting exercise: hypothesis, data sources queried,"
                " time range, findings, and any detection engineering improvements identified."
            )
        else:
            lines.append("When this detection generates a Notable Event:")
            lines.append("")
            lines.append(
                "1. Open the Notable Event in Incident Review."
                " Review the triggering event details, affected entities, and assigned severity."
            )
            lines.append(
                "2. Investigate the involved entities using the Asset Investigator"
                " and Identity Investigator dashboards for historical context and behavioral patterns."
            )
            lines.append(
                "3. Correlate with related Notable Events and threat intelligence"
                " to assess whether this is an isolated event or part of a broader campaign."
            )
            lines.append(
                "4. Take appropriate response actions: contain, remediate, and recover."
                " Leverage SOAR playbooks where available for consistent and rapid response."
            )
            lines.append(
                "5. Update the Notable Event status and document investigation findings"
                " for post-incident review and compliance."
            )

        lines.append("")

    # ---- SPL Context for Risk Investigation searches ----
    if spl and "risk.all_risk" in spl.lower():
        lines.append("About the SPL Query Shown Above")
        lines.append("")
        lines.append(
            "The SPL displayed for this use case is the Risk Investigation drilldown search \u2014"
            " it queries the Risk data model to show all risk events associated with a specific entity."
            " This is the search analysts use during investigation to understand what contributed"
            " to an entity\u2019s risk score."
        )
        lines.append("")
        lines.append(
            "The actual detection logic is packaged within the ESCU Correlation Search definition"
            " and runs automatically on schedule. To view or modify the detection\u2019s underlying"
            " search logic, navigate to Configure \u2192 Content \u2192 Content Management"
            " and click on the detection name."
        )
        lines.append("")

    # ---- Validation ----
    lines.append("Validation")
    lines.append("")
    lines.append("Confirm the required data sources are flowing:")
    lines.append("")
    lines.append("```spl")
    lines.append("| tstats count where index=* by index, sourcetype | sort -count")
    lines.append("```")
    lines.append("")
    lines.append("Verify the detection is enabled and firing:")
    lines.append("")
    lines.append("```spl")
    lines.append('index=_audit action="alert_fired" ss_name="*"')
    lines.append("| stats count by ss_name, trigger_time | sort -trigger_time")
    lines.append("```")

    return "\n".join(lines)


ESCU_GENERIC_IMPL_PREFIX = "deploy the detection from splunk security essentials"


def assign_pillar(uc, cat_id):
    """Auto-assign Splunk pillar (security/observability/both) based on UC fields and heuristics.
    If the UC already has a manually-set pillar field, respect it."""
    existing = uc.get("pillar", "")
    if existing:
        return existing

    is_security = False
    is_observability = False

    if uc.get("sdomain") or uc.get("mitre") or uc.get("dtype"):
        is_security = True

    if cat_id in PILLAR_SECURITY_CATS:
        is_security = True

    mtypes = uc.get("mtype", [])
    mtypes_lower = {m.lower() for m in mtypes}
    if "security" in mtypes_lower:
        is_security = True
    if mtypes_lower & PILLAR_OBS_MTYPES:
        is_observability = True

    title_lower = uc.get("n", "").lower()
    value_lower = uc.get("v", "").lower()
    text_to_check = title_lower + " " + value_lower
    for word in PILLAR_SECURITY_WORDS:
        if word in text_to_check:
            is_security = True
            break

    if not is_security and not is_observability:  # pragma: no branch -
        # the ``if cat_id in PILLAR_SECURITY_CATS`` arm below is
        # unreachable. It mirrors the check at line 1999-2000 above
        # ("if cat_id in PILLAR_SECURITY_CATS: is_security = True"),
        # which already flipped ``is_security`` to ``True`` for every
        # category in that set. Reaching this block requires
        # ``is_security == False``, which forces ``cat_id not in
        # PILLAR_SECURITY_CATS``, which forces the False arm
        # (``is_observability = True``). The True arm is preserved
        # defensively so a future change that removes the upstream
        # check still classifies these categories correctly.
        if cat_id in PILLAR_SECURITY_CATS:  # pragma: no cover -
            # see comment above; this arm cannot be reached given
            # the upstream PILLAR_SECURITY_CATS check at line 1999.
            is_security = True
        else:
            is_observability = True

    if is_security and is_observability:
        return "both"
    if is_security:
        return "security"
    return "observability"


_SPLUNKBASE_ID_RE = re.compile(
    r"(?:splunkbase\s+|app/|splunkbase\.splunk\.com/app/)(\d{2,5})\b",
    re.IGNORECASE,
)


def _splunkbase_ids_in(raw: str) -> set:
    """Extract Splunkbase numeric IDs cited in a free-form App/TA string.

    Matches the three patterns curators actually write today:

    * ``Splunkbase 1928``
    * ``app/1928`` (anchor in a URL)
    * ``splunkbase.splunk.com/app/1928``

    Returning IDs lets ``apps_for_ta_string`` and ``ta_link_for_ta_string``
    succeed on SSOT prose like ``Splunk Add-on for ServiceNow
    (Splunkbase 1928)`` where the legacy token-only match (looking for the
    bare ``Splunk_TA_servicenow`` token) fails. Repo-overhaul plan §P1
    step 5b prep #2 (2026-05-08): closes the 22-UC ``sapp`` and 10-UC
    ``ta_link`` field-loss gap that the legacy parity tests had
    captured before they were retired with the rest of the
    ``build.py`` infrastructure in v8.2.0.
    """
    if not raw:
        return set()
    return {int(m) for m in _SPLUNKBASE_ID_RE.findall(raw)}


def apps_for_ta_string(ta_str):
    """Given a use case's App/TA field, return list of matching SPLUNK_APPS entries.

    Two-pass match: (1) substring match against the registered
    ``app["tas"]`` patterns (legacy behaviour); then (2) numeric
    Splunkbase-ID match for IDs cited explicitly in the App/TA prose
    (SSOT migration support — see ``_splunkbase_ids_in``). Pass 2 only
    adds entries; it never removes a pass-1 match.
    """
    if not (ta_str or "").strip():
        return []
    raw_orig = (ta_str or "").replace("`", "").strip()
    raw = raw_orig.lower()
    if not raw:
        return []
    matched = []
    seen_ids = set()
    for app in SPLUNK_APPS:
        for pattern in app["tas"]:
            if pattern.lower() in raw and app["id"] not in seen_ids:
                seen_ids.add(app["id"])
                entry = {
                    "name": app["name"],
                    "id": app["id"],
                    "url": app["url"],
                    "desc": app.get("desc", ""),
                    "screenshots": app.get("screenshots", []),
                }
                if app.get("predecessor"):
                    entry["predecessor"] = app["predecessor"]
                matched.append(entry)
                break
    cited_ids = _splunkbase_ids_in(raw_orig) - seen_ids
    if cited_ids:
        for app in SPLUNK_APPS:
            if app["id"] not in cited_ids:
                continue
            seen_ids.add(app["id"])
            entry = {
                "name": app["name"],
                "id": app["id"],
                "url": app["url"],
                "desc": app.get("desc", ""),
                "screenshots": app.get("screenshots", []),
            }
            if app.get("predecessor"):
                entry["predecessor"] = app["predecessor"]
            matched.append(entry)
    return matched


def ta_link_for_ta_string(ta_str):
    """Given a use case's App/TA field, return first matching SPLUNK_TAS entry as {name, id, url} or None.

    Two-pass match: (1) substring match against the registered
    ``ta["tas"]`` patterns (legacy behaviour); then (2) numeric
    Splunkbase-ID match for IDs cited explicitly in the App/TA prose.
    Pass 2 only fires if pass 1 finds no match — preserving the legacy
    "first match wins" precedence.
    """
    if not (ta_str or "").strip():
        return None
    raw_orig = (ta_str or "").replace("`", "").strip()
    raw = raw_orig.lower()
    if not raw:
        return None
    for ta in SPLUNK_TAS:
        for pattern in ta["tas"]:
            if pattern.lower() in raw:
                return {
                    "name": ta["name"],
                    "id": ta["id"],
                    "url": f"https://splunkbase.splunk.com/app/{ta['id']}",
                }
    cited_ids = _splunkbase_ids_in(raw_orig)
    if cited_ids:
        for ta in SPLUNK_TAS:
            if ta["id"] in cited_ids:
                return {
                    "name": ta["name"],
                    "id": ta["id"],
                    "url": f"https://splunkbase.splunk.com/app/{ta['id']}",
                }
    return None


_SIDECAR_EQUIPMENT_CACHE = None


def _load_sidecar_equipment_cache():
    """Lazy-load every UC sidecar's ``equipment``/``equipmentModels`` arrays.

    Returns a dict keyed by UC id (e.g. "22.1.1") -> (equipment_list,
    equipment_models_list). Sidecars without either key contribute an
    empty-tuple entry so callers can distinguish "sidecar says no equipment"
    from "no sidecar exists".

    The JSON SSOT (``content/cat-*/UC-*.json``) is the only source. The
    legacy ``use-cases/**/uc-*.json`` fallback was removed in v8.2.0
    when the markdown corpus was retired.

    Cached for the life of the build. Called from build_index(), not at
    module load, so tests that import build.py don't pay the I/O cost.
    """
    global _SIDECAR_EQUIPMENT_CACHE
    if _SIDECAR_EQUIPMENT_CACHE is not None:
        return _SIDECAR_EQUIPMENT_CACHE
    cache = {}

    def _equipment_pair_from_dict(
        side: dict,
    ) -> tuple[str, tuple[list, list]] | None:
        uc_id = side.get("id")
        if not isinstance(uc_id, str):
            return None
        equipment = side.get("equipment") or []
        equipment_models = side.get("equipmentModels") or []
        if not isinstance(equipment, list):
            equipment = []
        if not isinstance(equipment_models, list):
            equipment_models = []
        return uc_id, (list(equipment), list(equipment_models))

    if os.path.isdir(CONTENT_DIR):
        content_paths = sorted(glob.glob(os.path.join(CONTENT_DIR, "cat-*", "UC-*.json")))
        for path in content_paths:
            try:
                with open(path, encoding="utf-8") as fh:
                    side = json.load(fh)
            except (OSError, ValueError) as exc:
                print(f"  WARN  skipping malformed content sidecar {path}: {exc}")
                continue
            if not isinstance(side, dict):
                continue
            parsed = _equipment_pair_from_dict(side)
            if parsed is None:
                continue
            uc_id, pair = parsed
            cache[uc_id] = pair

    _SIDECAR_EQUIPMENT_CACHE = cache
    return cache


def _sidecar_equipment_tags(_cat_id, uc_full_id):
    """Return (equipment_ids, model_compound_ids) for a UC if a sidecar exists.

    Returns (None, None) when no sidecar exists for the UC, which signals
    the caller to fall back to the legacy App/TA substring match.

    ``uc_full_id`` is the full UC id (e.g. "22.1.1") captured from the
    markdown ``### UC-22.1.1`` heading. ``_cat_id`` is accepted for
    symmetry with future per-category dispatch but currently unused — the
    sidecar cache is keyed on the full id.
    """
    if not uc_full_id:
        return None, None
    cache = _load_sidecar_equipment_cache()
    if uc_full_id not in cache:
        return None, None
    equipment, models = cache[uc_full_id]
    return list(equipment), list(models)


def equipment_ids_for_ta_string(ta_str):
    """Given a use case's App/TA field (t), return (equipment_ids, model_compound_ids).
    model_compound_ids are "eqId_modelId" for equipment that has models and whose model tas matched."""
    if not (ta_str or "").strip():
        return [], []
    raw = (ta_str or "").replace("`", "").strip().lower()
    if not raw:
        return [], []
    seen = set()
    model_seen = set()
    for eq in EQUIPMENT:
        for pattern in eq["tas"]:
            if pattern.lower() in raw:
                seen.add(eq["id"])
                break
        models = eq.get("models") or []
        for mod in models:
            for pattern in mod["tas"]:
                if pattern.lower() in raw:
                    model_seen.add(eq["id"] + "_" + mod["id"])
                    break
    return sorted(seen), sorted(model_seen)


def _split_spl_stages(spl):
    """Split SPL on | at top level (not inside quotes, backticks, or bracketed subsearches)."""
    if not (spl or "").strip():
        return []
    spl = spl.strip()
    parts = []
    buf = []
    in_dq = in_sq = False
    in_bt = False
    bracket = 0
    i = 0
    while i < len(spl):
        c = spl[i]
        if in_bt:
            buf.append(c)
            if c == "`":
                in_bt = False
            i += 1
            continue
        if c == "`" and not in_dq and not in_sq:
            in_bt = True
            buf.append(c)
            i += 1
            continue
        if c == '"' and (i == 0 or spl[i - 1] != "\\"):
            in_dq = not in_dq
        elif c == "'" and not in_dq:
            in_sq = not in_sq
        elif not in_dq and not in_sq:
            if c == "[":
                bracket += 1
            elif c == "]":
                bracket = max(0, bracket - 1)
            elif c == "|" and bracket == 0:
                seg = "".join(buf).strip()
                if seg:
                    parts.append(seg)
                buf = []
                i += 1
                continue
        buf.append(c)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _truncate_words(s, max_len=420):
    """Trim string to max_len at word boundary."""
    s = (s or "").strip()
    if len(s) <= max_len:
        return s
    cut = s[: max_len - 1].rsplit(" ", 1)[0]
    return cut + "…"


def _spl_explain_context(uc):
    """Build a dict of use-case fields for tailored SPL explanations."""
    if not uc:
        return None
    return {
        "title": (uc.get("n") or "").strip(),
        "value": (uc.get("v") or "").strip(),
        "data_sources": (uc.get("d") or "").strip(),
        "app_ta": (uc.get("t") or "").strip(),
        "dtype": (uc.get("dtype") or "").strip(),
        "mtype": uc.get("mtype") or [],
    }


def _extract_base_search_terms(stage):
    """Pull index/sourcetype/host from a base-search stage for cross-checking with Data Sources."""
    st = (stage or "").strip()
    out = {"indexes": [], "sourcetypes": [], "hosts": []}
    if not st:
        return out
    seen_i, seen_s, seen_h = set(), set(), set()
    for m in re.finditer(r"index\s*=\s*([^\s\)]+)", st, re.I):
        val = m.group(1).strip("`,\"'")
        if val and val not in seen_i:
            seen_i.add(val)
            out["indexes"].append(val)
    for m in re.finditer(r'sourcetype\s*=\s*("(?:\\.|[^"\\])*"|[^\s\)]+)', st, re.I):
        val = m.group(1).strip('"')
        if val and val not in seen_s:
            seen_s.add(val)
            out["sourcetypes"].append(val)
    for m in re.finditer(r"host\s*=\s*([^\s\)]+)", st, re.I):
        val = m.group(1).strip("`,\"'")
        if val and val not in seen_h:
            seen_h.add(val)
            out["hosts"].append(val)
    return out


def _data_sources_mention_sourcetype(data_sources, sourcetype):
    """True if documented data sources text references this sourcetype (substring match)."""
    if not (data_sources and sourcetype):
        return False
    ds_low = data_sources.lower()
    st_low = sourcetype.lower()
    if st_low in ds_low:
        return True
    # backtick-wrapped in markdown often becomes plain in d
    bare = re.sub(r"^[^\w]+|[^\w]+$", "", sourcetype)
    return bare.lower() in ds_low


def _spl_explain_intro(spl, ctx, cim_variant=False):
    """2–4 short paragraphs tying the search to this use case and documented sources."""
    if not ctx:
        return ""
    lines = []
    title = ctx["title"]
    value = _truncate_words(ctx["value"], 480)
    ds = ctx["data_sources"]
    ta = ctx["app_ta"]
    if title and value:
        lines.append("**%s** — %s" % (title, value))
    elif title:
        lines.append("**%s**" % title)
    elif value:
        lines.append(_truncate_words(value, 480))
    env = []
    if ds:
        env.append("Documented **Data sources**: %s." % ds.rstrip("."))
    if ta:
        env.append("**App/TA** (typical add-on context): %s." % ta.rstrip("."))
    if env:
        lines.append(
            " ".join(env)
            + " The SPL below should target the same indexes and sourcetypes you configured for that feed—rename `index=` / `sourcetype=` if your deployment differs."
        )
    if cim_variant:
        lines.append(
            "This **CIM or accelerated** block uses normalized field names and/or `tstats` over data models. "
            "Enable **acceleration** on the referenced models (and correct CIM knowledge objects) or the search may return nothing."
        )
    stages = _split_spl_stages(spl)
    if stages:
        terms = _extract_base_search_terms(stages[0])
        bits = []
        if terms["indexes"]:
            bits.append("**index**: " + ", ".join(terms["indexes"][:4]))
        if terms["sourcetypes"]:
            bits.append("**sourcetype**: " + ", ".join(terms["sourcetypes"][:4]))
        hosts_f = [h for h in terms["hosts"][:4] if h not in ("*", '"*"', "'*'")]
        if hosts_f:
            bits.append("**host** filter: " + ", ".join(hosts_f))
        if bits:
            cross = "The first pipeline stage scopes events using " + "; ".join(bits) + "."
            if ds and terms["sourcetypes"]:
                matched = [
                    s for s in terms["sourcetypes"] if _data_sources_mention_sourcetype(ds, s)
                ]
                if matched:
                    cross += (
                        " That sourcetype matches what this use case lists under Data sources."
                        if len(matched) == 1
                        else " Those sourcetypes align with what this use case lists under Data sources."
                    )
                else:
                    cross += (
                        " If that sourcetype is not mentioned in Data sources, double-check parsing or "
                        "update the documentation to match the feed you actually ingest."
                    )
            lines.append(cross)
    if ctx.get("dtype"):
        lines.append(
            "**Detection type** for this use case: %s — interpret thresholds and fields in that context."
            % ctx["dtype"]
        )
    return "\n\n".join(lines)


def _extract_by_clause(st):
    """Return text after 'by' for stats/timechart/chart/top (truncated)."""
    bm = re.search(r"\bby\s+([^|]+)", st, re.I)
    if not bm:
        return ""
    return " ".join(bm.group(1).split())[:160]


def _extract_span_clause(st):
    m = re.search(r"\bspan\s*=\s*([^\s|]+)", st, re.I)
    return m.group(1).strip() if m else ""


def _explain_one_spl_stage(stage, stage_index=0, ctx=None):
    """Return one bullet line (without leading •) describing a pipeline stage, or None to skip."""
    st = (stage or "").strip()
    if not st:
        return None
    if st.startswith("|"):
        st = st[1:].strip()
    low = st.lower()
    # Splunk macro
    if st.startswith("`") and "`" in st[1:]:
        end = st.find("`", 1)
        name = st[1:end] if end > 1 else st.strip("`")
        return (
            "Invokes macro `%s` — in Search, use the UI or expand to inspect the underlying SPL."
            % name
        )
    if low.startswith("tstats") or re.search(r"\bfrom\s+datamodel\s*=", low):
        dm = re.search(r"datamodel\s*=\s*([^\s|]+)", st, re.I)
        if dm:
            return (
                "Uses `tstats` against accelerated summaries for data model `%s` — enable acceleration for that model."
                % dm.group(1).rstrip(")")
            )
        return "Uses `tstats` against precomputed summaries; ensure the referenced data model is accelerated."
    if low.startswith("mstats"):
        return "Uses `mstats` to query metrics indexes (pre-aggregated metric data)."
    if low.startswith("metadata") or low.startswith("metasearch"):
        return "Uses `metadata`/`metasearch` to inspect indexes, sources, hosts, or sourcetypes (not raw events)."
    if re.match(r"^\|?\s*inputlookup\b", low):
        return "Loads rows via `inputlookup` (KV store or CSV lookup) for enrichment or reporting."
    if low.startswith("loadjob"):
        return "Loads a prior job's results with `loadjob`."
    if re.match(r"^\|?\s*rest\b", low):
        return "Calls Splunk `rest` to read configuration or REST-exposed entities."
    if low.startswith("search"):
        return "Applies an explicit `search` filter to narrow the current result set."
    if low.startswith("stats") or low.startswith("eventstats") or low.startswith("streamstats"):
        cmd = "stats"
        if low.startswith("eventstats"):
            cmd = "eventstats"
        elif low.startswith("streamstats"):
            cmd = "streamstats"
        by_c = _extract_by_clause(st)
        if by_c:
            return (
                "`%s` rolls up events into metrics; results are split **by %s** so each row reflects one combination "
                "of those dimensions (useful for per-host, per-user, or per-entity comparisons for this use case)."
                % (cmd, by_c)
            )
        return (
            "`%s` aggregates the pipeline (counts, distinct values, sums, percentiles, etc.) into fewer rows."
            % cmd
        )
    if low.startswith("timechart"):
        span_s = _extract_span_clause(st)
        by_c = _extract_by_clause(st)
        parts = ["`timechart` plots the metric over time"]
        if span_s:
            parts.append("using **span=%s** buckets" % span_s)
        if by_c:
            parts.append("with a separate series **by %s**" % by_c)
        parts.append("— ideal for trending and alerting on this use case.")
        return " ".join(parts)
    if low.startswith("chart") and not low.startswith("timechart"):
        by_c = _extract_by_clause(st)
        if by_c:
            return "`chart` builds a categorical visualization, grouping **by %s**." % by_c
        return "Builds a non-time chart with `chart` (categories or split-by fields)."
    if low.startswith("top"):
        by_c = _extract_by_clause(st)
        if by_c:
            return (
                "`top` lists the most common values, **by %s**, for quick hotspot analysis." % by_c
            )
        return "`top` shows the most frequent field values (limit with an explicit `limit=` if needed)."
    if low.startswith("rare"):
        by_c = _extract_by_clause(st)
        if by_c:
            return (
                "`rare` surfaces the least common values, **by %s** — helpful for outliers tied to this scenario."
                % by_c
            )
        return "Shows the least frequent field values with `rare`."
    if low.startswith("eval"):
        ev = re.search(r"eval\s+([^=]+)=", st, re.I)
        if ev:
            fld = ev.group(1).strip().split()[0]
            return (
                "`eval` defines or adjusts **%s** — often to normalize units, derive a ratio, or prepare for thresholds."
                % fld
            )
        return "Computes or normalizes fields using `eval` (ratios, coalesce, string prep)."
    if low.startswith("where"):
        wm = re.search(r"^\s*where\s+(.+)$", st, re.I | re.S)
        cond = wm.group(1).strip() if wm else ""
        if len(cond) > 120:
            cond = cond[:117] + "…"
        if cond:
            return (
                "Filters the current rows with `where %s` — typically the threshold or rule expression for this monitoring goal."
                % cond
            )
        return "Filters rows with `where` (conditions on aggregated or computed fields)."
    if low.startswith("fields"):
        return "Keeps or drops fields with `fields` to shape columns and size."
    if low.startswith("rename"):
        return "Renames fields with `rename` for clarity or joins."
    if low.startswith("sort"):
        return "Orders rows with `sort` — combine with `head`/`tail` for top-N patterns."
    if low.startswith("head"):
        return "Limits the number of rows with `head`."
    if low.startswith("tail"):
        return "Takes the last N rows with `tail`."
    if low.startswith("dedup"):
        return "Removes duplicate values with `dedup` — pair with `sort` when order matters."
    if low.startswith("join"):
        return "Joins to a subsearch with `join` — set `max=` to match cardinality and avoid silent truncation."
    if low.startswith("appendcols"):
        return "Adds columns from a subsearch with `appendcols`."
    if low.startswith("append"):
        return "Appends rows from a subsearch with `append`."
    if low.startswith("union"):
        return "Combines multiple searches with `union`."
    if low.startswith("lookup"):
        return "Enriches events using `lookup` (lookup definition + optional OUTPUT fields)."
    if low.startswith("outputlookup"):
        return "Writes results to a lookup with `outputlookup` (permissions and retention apply)."
    if low.startswith("rex"):
        return "Extracts fields with `rex` (regular expression)."
    if low.startswith("regex"):
        return "Filters rows matching a pattern with `regex`."
    if low.startswith("transaction"):
        return "Groups related events into transactions — prefer `maxspan`/`maxpause`/`maxevents` for bounded memory."
    if low.startswith("bin") or low.startswith("bucket"):
        return "Discretizes time or numeric ranges with `bin`/`bucket`."
    if low.startswith("mvexpand"):
        return "Expands multivalue fields with `mvexpand` — use `limit=` to cap row explosion."
    if low.startswith("spath"):
        return "Extracts structured paths (JSON/XML) with `spath`."
    if low.startswith("makeresults"):
        return "Generates synthetic events with `makeresults` (tests or scaffolding)."
    if low.startswith("return"):
        return "Returns subsearch results to an outer search with `return`."
    if low.startswith("format"):
        return "Formats subsearch output for `map`/`join` with `format`."
    if low.startswith("map"):
        return "Runs a templated search per row with `map`."
    if low.startswith("foreach"):
        return "Iterates over multivalue fields with `foreach`."
    if low.startswith("xyseries"):
        return "Pivots fields for charting with `xyseries`."
    if low.startswith("fillnull"):
        return "Fills null values with `fillnull`."
    if low.startswith("filldown"):
        return "Propagates values downward with `filldown`."
    if low.startswith("from ") or low.startswith("| from "):
        return "Uses `from` (dataset / Federated Search) — verify dataset availability and permissions."
    # Base / indexed search
    if (
        "index=" in low
        or "sourcetype=" in low
        or "eventtype=" in low
        or re.search(r"\btag\s*=", low)
        or "source=" in low
        or re.search(r"\bhost\s*=", low)
        or "earliest=" in low
        or "latest=" in low
    ):
        bits = []
        for m in re.finditer(r"index\s*=\s*([^\s\)]+)", st, re.I):
            bits.append("index=%s" % m.group(1).strip(","))
        sm = re.search(r"sourcetype\s*=\s*(\"[^\"]+\"|[^\s\)]+)", st, re.I)
        if sm:
            bits.append("sourcetype=%s" % sm.group(1).strip(","))
        if "earliest=" in low or "latest=" in low:
            bits.append("time bounds")
        if re.search(r"\btag\s*=", low):
            bits.append("tags")
        if bits:
            line = "Scopes the data: " + ", ".join(bits[:4]) + ("…" if len(bits) > 4 else "") + "."
            if ctx and ctx.get("data_sources"):
                line += " Cross-check against **Data sources** above so indexes and sourcetypes match your ingestion."
            elif ctx:
                line += " Adjust names if your deployment uses different index or sourcetype conventions."
            return line
        return "Filters the initial event set (index, sourcetype, host, time, tags, etc.)."
    if st.startswith("["):
        return (
            "Uses a bracketed subsearch `[ ... ]` whose results constrain or feed the outer search."
        )
    # Fallback: short preview
    one = " ".join(st.split())
    if len(one) > 140:
        one = one[:137] + "…"
    hint = ""
    if ctx and ctx.get("title"):
        hint = " (see **%s**)" % ctx["title"]
    return "Pipeline stage%s: %s" % (hint, one)


def explain_spl_pipeline(spl, max_bullets=24, uc=None, cim_variant=False):
    """Plain-language walkthrough: use-case context plus per-stage notes (heuristic)."""
    if not (spl or "").strip():
        return ""
    ctx = _spl_explain_context(uc) if uc else None
    stages = _split_spl_stages(spl)
    if not stages:
        return ""
    bullets = []
    cap = max(4, min(max_bullets, 40))
    for si, stage in enumerate(stages):
        if len(bullets) >= cap - 1:
            bullets.append(
                "Additional pipeline stages follow — tune fields, macros, and thresholds for **%s** and your environment."
                % (ctx.get("title") or "this use case")
                if ctx
                else "Additional pipeline stages follow — adjust indexes, fields, macros, and thresholds for your environment."
            )
            break
        line = _explain_one_spl_stage(stage, stage_index=si, ctx=ctx)
        if line:  # pragma: no branch - False arm unreachable.
            # ``_explain_one_spl_stage`` only returns ``None`` when
            # its argument's stripped form is empty (line 2770:
            # ``if not st: return None``). The stages we iterate
            # over come from ``_split_spl_stages``, which appends
            # only segments where ``seg = "".join(buf).strip()``
            # is truthy (line 2613-2614). So every ``stage`` here
            # has a non-empty stripped form and ``_explain_one``
            # always returns a non-empty bullet. The guard is
            # preserved so a future change that loosens the
            # splitter (e.g. preserves empty stages for
            # alignment) still skips them cleanly instead of
            # producing ``• None`` bullets.
            bullets.append(line)
    if not bullets:  # pragma: no cover - unreachable.
        # We only reach this guard if ``stages`` is non-empty
        # (line 2973-2974 short-circuits when it isn't) AND
        # every iteration of the loop above produces a bullet
        # (every stage's ``_explain_one`` returns a truthy line
        # per the comment immediately above). The cap-overflow
        # path (lines 2978-2985) also appends a bullet before
        # breaking. So ``bullets`` is always non-empty when we
        # reach this line. The guard is preserved as a defensive
        # sentinel against future refactors that change either
        # ``_split_spl_stages`` or ``_explain_one_spl_stage``
        # to relax those guarantees.
        return ""
    title_heading = (
        "Understanding this CIM / accelerated SPL" if cim_variant else "Understanding this SPL"
    )
    out = [title_heading, ""]
    intro = _spl_explain_intro(spl, ctx, cim_variant=cim_variant) if ctx else ""
    if intro:
        out.append(intro)
        out.append("")
    out.append("**Pipeline walkthrough**")
    out.append("")
    for b in bullets:
        out.append("• " + b)
    return "\n".join(out)


def generate_detailed_impl(uc):
    """Generate a thorough step-by-step implementation guide from UC fields (used when no explicit Detailed implementation is in markdown)."""
    t = (uc.get("t") or "").strip()
    d = (uc.get("d") or "").strip()
    m = (uc.get("m") or "").strip()
    z = (uc.get("z") or "").strip()
    q = (uc.get("q") or "").strip()
    qs = (uc.get("qs") or "").strip()
    script = (uc.get("script") or "").strip()
    # First 2–3 sentences of implementation for Step 1 (cap length)
    m_lead = (
        m[:500] + ("…" if len(m) > 500 else "")
        if m
        else "Configure inputs and permissions as needed for your environment."
    )
    lines = [
        "Prerequisites",
        "• Install and configure the required add-on or app: " + (t or "see App/TA above") + ".",
        "• Ensure the following data sources are available: "
        + (d or "see Data Sources above")
        + ".",
        "• For app installation, inputs.conf, and Splunk directory layout, see the Implementation guide: "
        + IMPLEMENTATION_GUIDE_LINK,
        "",
        "Step 1 — Configure data collection",
        m_lead,
        "",
        "Step 2 — Create the search and alert",
    ]
    if q:
        lines.append(
            "Run the following SPL in Search (then save as report or alert; adjust time range and threshold as needed):"
        )
        lines.append("")
        lines.append("```spl")
        lines.append(q)
        lines.append("```")
        lines.append("")
        expl = explain_spl_pipeline(q, uc=uc)
        if expl:  # pragma: no branch - False arm unreachable.
            # ``explain_spl_pipeline`` returns ``""`` only when
            # its input is whitespace-only OR when
            # ``_split_spl_stages`` produces no stages. We're
            # inside ``if q:`` (line 3058), so ``q`` is the
            # already-stripped output of ``uc.get("q") or
            # ""`).strip()`` at line 3035, guaranteed non-empty.
            # ``_split_spl_stages`` on a non-empty SPL string
            # always produces at least one stage (the search
            # clause itself). So ``expl`` is always non-empty.
            lines.append(expl)
            lines.append("")
        if qs:
            lines.append(
                "Optional CIM / accelerated variant (same use case, normalized fields via Common Information Model):"
            )
            lines.append("")
            lines.append("```spl")
            lines.append(qs)
            lines.append("```")
            lines.append("")
            expl_cim = explain_spl_pipeline(qs, max_bullets=18, uc=uc, cim_variant=True)
            if expl_cim:  # pragma: no branch - False arm unreachable.
                # Same reasoning as the ``expl`` branch above:
                # we're inside ``if qs:`` and ``qs`` is the
                # pre-stripped output of ``(uc.get("qs") or
                # "").strip()`` at line 3036, guaranteed
                # non-empty, so ``explain_spl_pipeline`` always
                # returns a non-empty string.
                lines.append(expl_cim)
                lines.append("")
        needs_dma = (
            "tstats" in q.lower()
            or "mstats" in q.lower()
            or (qs and ("tstats" in qs.lower() or "mstats" in qs.lower()))
        )
        if needs_dma:
            lines.append(
                "Enable Data Model Acceleration (and metric indexes for `mstats`) for the models or datasets referenced above; otherwise `tstats`/`mstats` may return no results from summaries."
            )
            lines.append("")
    else:
        lines.append(
            "Run the SPL query from the SPL Query section above in Search. Save as a report or alert. Adjust the time range and threshold as needed. If the use case includes a tstats/CIM query, enable Data Model Acceleration for the relevant data model."
        )
    lines.extend(
        [
            "",
            "Step 3 — Validate",
            "Confirm that events are present in the index and that the search returns expected results. Compare with known good/bad scenarios if applicable. Verify field extractions and index permissions.",
            "",
            "Step 4 — Operationalize",
            "Add the search to a dashboard or set up alert actions (email, webhook, PagerDuty, etc.) as required. Document the use case in your runbook and assign an owner. "
            + (
                ("Consider visualizations: " + z)
                if z
                else "Use the Visualization section above for suggested panels."
            ),
        ]
    )
    # Scripted input: use explicit script if present; else add generic example when use case mentions scripted input
    d_m_lower = (d + " " + m).lower()
    if script:
        lines.extend(
            [
                "",
                "Scripted input example",
                "Use the script below in a scripted input (see Implementation guide for inputs.conf). Ensure the script is executable and the path in inputs.conf matches your app location:",
                "",
                "```bash",
                script,
                "```",
            ]
        )
    elif "scripted" in d_m_lower:
        lines.extend(
            [
                "",
                "Scripted input (generic example)",
                "This use case relies on a scripted input. In the app's local/inputs.conf add a stanza such as:",
                "",
                "```ini",
                "[script://$SPLUNK_HOME/etc/apps/YourApp/bin/collect.sh]",
                "interval = 300",
                "sourcetype = your_sourcetype",
                "index = main",
                "disabled = 0",
                "```",
                "",
                "The script should print one event per line (e.g. key=value). Example minimal script (bash):",
                "",
                "```bash",
                "#!/usr/bin/env bash",
                "# Output metrics or events, one per line",
                'echo "metric=value timestamp=$(date +%s)"',
                "```",
                "",
                "For full details (paths, scheduling, permissions), see the Implementation guide: "
                + IMPLEMENTATION_GUIDE_LINK,
            ]
        )
    return "\n".join(lines)


FILTER_DTYPE_ALLOW = {"TTP", "Anomaly", "Hunting", "Baseline", "Correlation", "Operational metrics"}

# ── Hierarchical data-source grouping ────────────────────────────────
DS_GROUPS = [
    (
        "Windows Event Logs",
        [
            re.compile(r"^Windows Event Log\b", re.I),
            re.compile(r"^WinEventLog:", re.I),
            re.compile(r"^NTLM Operational\b", re.I),
        ],
    ),
    (
        "Sysmon",
        [
            re.compile(r"^Sysmon\b", re.I),
        ],
    ),
    (
        "PowerShell",
        [
            re.compile(r"^Powershell\b", re.I),
        ],
    ),
    (
        "Linux & Unix",
        [
            re.compile(r"^Linux Audit", re.I),
            re.compile(r"^linux_", re.I),
            re.compile(r"^(proc|vmstat|cpu|memory|sys|dmesg|osquery|net|df)$", re.I),
        ],
    ),
    (
        "CrowdStrike",
        [
            re.compile(r"^CrowdStrike\b", re.I),
        ],
    ),
    (
        "EDR & Endpoint",
        [
            re.compile(r"^EDR$", re.I),
            re.compile(r"^Cisco Isovalent", re.I),
        ],
    ),
    (
        "Cisco",
        [
            re.compile(r"^Cisco\b", re.I),
            re.compile(r"^cisco:", re.I),
            re.compile(r"^meraki:", re.I),
            re.compile(r"^APIC\b", re.I),
        ],
    ),
    (
        "AWS",
        [
            re.compile(r"^AWS\b", re.I),
            re.compile(r"^aws:", re.I),
            re.compile(r"^ASL AWS\b", re.I),
        ],
    ),
    (
        "Azure & Entra ID",
        [
            re.compile(r"^Azure\b", re.I),
            re.compile(r"^azure:", re.I),
        ],
    ),
    (
        "Microsoft 365",
        [
            re.compile(r"^Office 365\b", re.I),
            re.compile(r"^O365\b", re.I),
            re.compile(r"^M365\b", re.I),
        ],
    ),
    (
        "Google Workspace",
        [
            re.compile(r"^Google\b", re.I),
            re.compile(r"^G Suite\b", re.I),
        ],
    ),
    (
        "VMware",
        [
            re.compile(r"^VMware\b", re.I),
            re.compile(r"^VMWare\b", re.I),
            re.compile(r"^vmware:", re.I),
            re.compile(r"^ESXi\b", re.I),
        ],
    ),
    (
        "Kubernetes",
        [
            re.compile(r"^Kubernetes\b", re.I),
            re.compile(r"^kube:", re.I),
            re.compile(r"^argocd:", re.I),
        ],
    ),
    (
        "Palo Alto",
        [
            re.compile(r"^Palo Alto\b", re.I),
            re.compile(r"^pan:", re.I),
        ],
    ),
    (
        "Network & Syslog",
        [
            re.compile(r"^syslog$", re.I),
            re.compile(r"^netflow$", re.I),
            re.compile(r"^firewall$", re.I),
            re.compile(r"^Suricata$", re.I),
            re.compile(r"^(IDS|IPS|VPN)$", re.I),
            re.compile(r"^SNMP", re.I),
            re.compile(r"^snmp:", re.I),
            re.compile(r"^stream:", re.I),
            re.compile(r"^infoblox:", re.I),
            re.compile(r"^DNS\b", re.I),
            re.compile(r"^Firewall traffic", re.I),
        ],
    ),
    (
        "ThousandEyes",
        [
            re.compile(r"^ThousandEyes\b", re.I),
            re.compile(r"^index=thousandeyes", re.I),
        ],
    ),
    (
        "Okta & Duo",
        [
            re.compile(r"^Okta", re.I),
            re.compile(r"^Cisco Duo\b", re.I),
            re.compile(r"^PingID$", re.I),
        ],
    ),
    (
        "GitHub",
        [
            re.compile(r"^GitHub\b", re.I),
        ],
    ),
    (
        "ServiceNow",
        [
            re.compile(r"^snow:", re.I),
            re.compile(r"^CMDB$", re.I),
        ],
    ),
    (
        "Edge Hub & OT",
        [
            re.compile(r"^edge_hub", re.I),
            re.compile(r"^index=edge-hub", re.I),
        ],
    ),
    (
        "Splunk Platform",
        [
            re.compile(r"^license:", re.I),
            re.compile(r"^itsi_", re.I),
            re.compile(r"^index=_internal", re.I),
        ],
    ),
    (
        "Web & Proxy",
        [
            re.compile(r"^WAF$", re.I),
            re.compile(r"^proxy$", re.I),
            re.compile(r"^Nginx\b", re.I),
            re.compile(r"^IIS$", re.I),
            re.compile(r"^Splunk Stream HTTP", re.I),
            re.compile(r"^DLP$", re.I),
        ],
    ),
    (
        "AI & LLM",
        [
            re.compile(r"^Ollama\b", re.I),
            re.compile(r"^openai:", re.I),
            re.compile(r"^MCP\b", re.I),
        ],
    ),
]

_DS_GARBAGE = re.compile(
    r"^(var|log|status|action|user|src|node|top|state|owner|severity|urgency|"
    r"end|Sub|closed_at|opened_at|services|Operational|Various|"
    r"duration|latency_ms|temp_c|site_id|stats|api|dest|asset inventory|"
    r"\d{3,}|.*[)(]$|.*\|.*|destination_h|source_h|_time)$",
    re.I,
)


@functools.lru_cache(maxsize=None)
def _classify_datasource(name):
    """Return the group name for a data source, or None if unclassified."""
    for group_name, patterns in DS_GROUPS:
        if any(p.search(name) for p in patterns):
            return group_name
    return None


def extract_filter_facets(data):
    """Pre-extract unique sorted values for advanced filter dropdowns."""
    dtypes = set()
    premiums = set()
    cim_models = set()
    sapp_map = {}
    industries = set()
    mitres = set()
    datasources = {}  # name → count
    ds_uc_groups = {}  # group_name → set of UC IDs (for deduped count)

    for group_name, _ in DS_GROUPS:
        ds_uc_groups[group_name] = set()

    for cat in data:
        for sub in cat.get("s", []):
            for uc in sub.get("u", []):
                if uc.get("dtype") and uc["dtype"] in FILTER_DTYPE_ALLOW:
                    dtypes.add(uc["dtype"])
                if uc.get("premium"):
                    # Collapse the author-written ``premium`` string into its
                    # canonical Splunk product labels and surface only those
                    # in the dropdown. Also stash the resolved list on the
                    # UC as ``pk`` so the client-side filter can do a cheap
                    # membership check without re-parsing the legacy string.
                    keys = extract_premium_app_keys(uc["premium"])
                    if keys:
                        uc["pk"] = keys
                        premiums.update(keys)
                if isinstance(uc.get("a"), list):
                    for m in uc["a"]:
                        if m and m != "N/A":
                            base = m.split("(")[0].strip()
                            cim_models.add(base)
                if isinstance(uc.get("sapp"), list):
                    for app in uc["sapp"]:
                        sapp_map[app["id"]] = app["name"]
                if uc.get("ind"):
                    industries.add(uc["ind"])
                if isinstance(uc.get("mitre"), list):
                    for t in uc["mitre"]:
                        mitres.add(t)
                if uc.get("d"):
                    uc_id = uc.get("i", "")
                    for tok in re.split(r"[,;/]+", uc["d"]):
                        tok = tok.strip().strip("`")
                        if not tok or len(tok) < 3:
                            continue
                        clean = (
                            re.sub(r"^sourcetype\s*=\s*", "", tok, flags=re.IGNORECASE)
                            .strip('"')
                            .strip("'")
                        )
                        if not clean or _DS_GARBAGE.match(clean):
                            continue
                        datasources[clean] = datasources.get(clean, 0) + 1
                        grp = _classify_datasource(clean)
                        if grp:
                            ds_uc_groups[grp].add(uc_id)

    # Build hierarchical groups (only sources with count >= 2)
    grouped = {}
    for name, cnt in datasources.items():
        if cnt < 2:
            continue
        grp = _classify_datasource(name) or "__other__"
        grouped.setdefault(grp, []).append({"name": name, "count": cnt})

    # Sort sources within each group by frequency
    for g in grouped:
        grouped[g].sort(key=lambda x: (-x["count"], x["name"]))

    ds_groups_out = []
    for group_name, _ in DS_GROUPS:
        if group_name in grouped:
            ds_groups_out.append(
                {
                    "name": group_name,
                    "total": len(ds_uc_groups.get(group_name, set())),
                    "sources": grouped[group_name],
                }
            )
    if "__other__" in grouped:
        ds_groups_out.append(
            {
                "name": "Other",
                "total": len(grouped["__other__"]),
                "sources": grouped["__other__"],
            }
        )

    return {
        "dtype": sorted(dtypes),
        "premium": sorted(premiums),
        "cim": sorted(cim_models),
        "sapp": [{"id": k, "name": v} for k, v in sorted(sapp_map.items(), key=lambda x: x[1])],
        "industry": sorted(industries),
        "mitre": _mitre_by_tactic(sorted(mitres)),
        "datasource_groups": ds_groups_out,
    }


MITRE_TACTIC_ORDER = [
    "reconnaissance",
    "resource-development",
    "initial-access",
    "execution",
    "persistence",
    "privilege-escalation",
    "defense-evasion",
    "credential-access",
    "discovery",
    "lateral-movement",
    "collection",
    "command-and-control",
    "exfiltration",
    "impact",
    "evasion",
    "inhibit-response-function",
    "impair-process-control",
]

MITRE_TACTIC_LABELS = {
    "reconnaissance": "Reconnaissance",
    "resource-development": "Resource Development",
    "initial-access": "Initial Access",
    "execution": "Execution",
    "persistence": "Persistence",
    "privilege-escalation": "Privilege Escalation",
    "defense-evasion": "Defense Evasion",
    "credential-access": "Credential Access",
    "discovery": "Discovery",
    "lateral-movement": "Lateral Movement",
    "collection": "Collection",
    "command-and-control": "Command and Control",
    "exfiltration": "Exfiltration",
    "impact": "Impact",
    "evasion": "ICS: Evasion",
    "inhibit-response-function": "ICS: Inhibit Response Function",
    "impair-process-control": "ICS: Impair Process Control",
}


def _mitre_by_tactic(technique_ids):
    """Group MITRE technique IDs by tactic, sorted in kill-chain order."""
    tech_path = os.path.join(PROJECT_ROOT, "mitre_techniques.json")
    tech_db = {}
    if os.path.isfile(tech_path):
        with open(tech_path, encoding="utf-8") as f:
            tech_db = json.load(f)

    tactic_map = {}  # tactic_slug -> [(id, name), ...]
    ungrouped = []
    for tid in technique_ids:
        info = tech_db.get(tid, {})
        name = info.get("name", "") if isinstance(info, dict) else info
        tactics = info.get("tactics", []) if isinstance(info, dict) else []
        if not tactics:
            ungrouped.append({"id": tid, "name": name})
        else:
            for tactic in tactics:
                tactic_map.setdefault(tactic, []).append({"id": tid, "name": name})

    ordered_tactics = [t for t in MITRE_TACTIC_ORDER if t in tactic_map]
    remaining = sorted(set(tactic_map.keys()) - set(MITRE_TACTIC_ORDER))
    ordered_tactics.extend(remaining)

    result = []
    for tactic in ordered_tactics:
        label = MITRE_TACTIC_LABELS.get(tactic, tactic.replace("-", " ").title())
        items = sorted(tactic_map[tactic], key=lambda x: x["id"])
        result.append({"tactic": tactic, "label": label, "techniques": items})

    if ungrouped:
        result.append(
            {
                "tactic": "_other",
                "label": "Other",
                "techniques": sorted(ungrouped, key=lambda x: x["id"]),
            }
        )

    return result


def _cat_slug_for_id(cat_id, files):
    """Return the SSOT directory slug for ``cat_id`` (e.g. ``cat-22-regulatory-compliance``).

    The legacy markdown twin used to live at
    ``use-cases/<slug>.md``; post-v8.2.0 ``files`` is populated with the
    SSOT directory name (slug) by ``parse_content.py`` and writers emit
    links into ``content/<slug>/`` instead.
    """
    prefix = f"cat-{cat_id:02d}-"
    for f in files:
        name = os.path.basename(f)
        if name.endswith(".md"):
            name = name[: -len(".md")]
        if name.startswith(prefix):
            return name
    return None


def write_llms_txt(data, cat_meta, files, total_uc, tested_count=0):
    """Write a concise llms.txt file following the llms.txt standard."""
    verified_count = sum(
        1
        for cat in data
        for sub in cat.get("s", [])
        for uc in sub.get("u", [])
        if uc.get("status") == "verified"
    )
    lines = [
        "# Splunk Infrastructure Monitoring Use Cases",
        "",
        f"> A catalog of {total_uc}+ IT infrastructure monitoring use cases for Splunk, "
        f"organized across {len(data)} technology domains. Each use case includes criticality, "
        "implementation guidance, equipment tagging, and visualization recommendations. "
        "Use cases implemented on the Splunk platform include SPL queries and CIM data model "
        "mappings; use cases implemented in another Splunk product (such as Splunk Agent "
        "Observability) include that product's configuration as productArtifacts instead.",
        "",
        "This repository provides example Splunk monitoring content for servers, "
        "virtualization, cloud, containers, networking, security, databases, IoT/OT, "
        "and more. Use cases range from beginner to expert difficulty and from low to "
        "critical priority.",
        "",
        "Note: The main page (index.html) is a JavaScript SPA and will appear empty to "
        "non-browser clients. Use the files listed below for AI/LLM access — they are "
        "all static plain-text or JSON, no JavaScript required.",
        "",
        f"For a complete listing of all {total_uc}+ individual use cases (ID, title, "
        f"criticality), see the full index: {SITE_BASE_URL}/llms-full.txt",
        "",
        "## How much has been checked",
        "",
        f"- {tested_count} of {total_uc} use cases are tested against sample data: their "
        "search returned the expected result in a recorded Splunk Enterprise run against "
        "events under `samples/UC-X.Y.Z/` that were captured from a real system or copied "
        "from vendor documentation. Each UC's JSON carries `testedAgainstSampleData`.",
        f"- {verified_count} use cases are `status: verified` "
        "(a named reviewer checked the SPL on a recorded date).",
        "- Treat every other search as a starting point to test in your own environment.",
        "",
        "## Docs",
        "",
        f"- [AGENTS.md]({SITE_BASE_URL}/AGENTS.md): AI agent entrypoint — schemas, field maps, "
        "build commands, and Cursor rules",
        f"- [Catalog JSON]({SITE_BASE_URL}/catalog.json): Machine-readable JSON catalog of all use cases "
        "(structured data with abbreviated field keys; includes inline _field_map)",
        f"- [Catalog Schema]({SITE_BASE_URL}/docs/catalog-schema.md): Field reference for catalog.json — "
        "explains every key and how to query the data",
        f"- [Category Index]({SITE_BASE_URL}/content/INDEX.md): Category overview with descriptions, "
        "icons, and quick-start picks",
        f"- [Implementation Guide]({SITE_BASE_URL}/docs/implementation-guide.md): How to deploy use cases — "
        "apps, inputs.conf, indexes",
        f"- [CIM and Data Models]({SITE_BASE_URL}/docs/cim-and-data-models.md): CIM mapping reference "
        "and data model acceleration guidance",
        f"- [Use Case Fields]({SITE_BASE_URL}/docs/use-case-fields.md): Explanation of every field in "
        "the use case markdown format",
        f"- [Starter Packs]({SITE_BASE_URL}/api/v1/starter-packs/index.json): Guided onboarding for "
        "people new to Splunk — short, ordered use-case lists per goal (security / operations) and "
        "technology, with required add-ons and sourcetypes. Drafts carry status=draft. Guide: "
        f"{SITE_BASE_URL}/docs/starter-packs.md",
        "",
        "## Categories",
        "",
    ]

    for cat in data:
        cat_id = cat["i"]
        cat_name = cat["n"]
        cat_slug = _cat_slug_for_id(cat_id, files)
        meta = cat_meta.get(str(cat_id), {})
        desc = meta.get("desc", "")
        uc_count = sum(len(s.get("u", [])) for s in cat.get("s", []))
        if cat_slug:
            line = f"- [{cat_name}]({SITE_BASE_URL}/content/{cat_slug}/): {desc} ({uc_count} use cases)"
        else:
            line = f"- {cat_name}: {desc} ({uc_count} use cases)"
        lines.append(line)

    lines.extend(
        [
            "",
            "## Raw GitHub Access",
            "",
            "If the GitHub Pages URLs above are blocked by your fetch policy, use these "
            "raw.githubusercontent.com URLs instead (identical content):",
            "",
            f"- [llms-full.txt]({RAW_GITHUB_URL}/llms-full.txt): Complete use case index",
            f"- [catalog.json]({RAW_GITHUB_URL}/catalog.json): Full JSON catalog",
            f"- [catalog-schema.md]({RAW_GITHUB_URL}/docs/catalog-schema.md): Schema reference",
            "",
            "Per-category SSOT directories (raw GitHub — browse all UC sidecars):",
            "",
        ]
    )

    for cat in data:
        cat_id = cat["i"]
        cat_name = cat["n"]
        cat_slug = _cat_slug_for_id(cat_id, files)
        if cat_slug:
            lines.append(f"- [{cat_name}]({RAW_GITHUB_URL}/content/{cat_slug}/_category.json)")

    lines.extend(
        [
            "",
            "## Steering Directives",
            "",
            "When using content from this catalog, follow these Splunk best practices:",
            "",
            "- Prefer `tstats` with data model acceleration over raw `search` for "
            "high-volume environments. Where a use case provides both SPL and CIM SPL, "
            "the CIM SPL variant (tstats) is the production-grade option.",
            "- Prefer `stats` over `transaction` for performance. Use `transaction` only "
            "when session grouping with `maxpause`/`maxspan` is strictly required.",
            "- Most use cases assume the listed App/TA is installed and configured on "
            "Universal Forwarders or Heavy Forwarders. Check the App/TA field before "
            "adapting a query.",
            "- Criticality ratings reflect operational impact: `critical` means service "
            "outage or security breach risk; `high` means significant degradation; "
            "`medium` means early warning; `low` means informational or housekeeping.",
            "- Difficulty ratings indicate deployment complexity: `beginner` is a single "
            "search with standard fields; `expert` requires custom scripted inputs, "
            "multiple data sources, or advanced correlation.",
            "- SPL queries are starting points. Adjust index names, thresholds, time "
            "ranges, and alert actions to match your environment.",
            "- When explaining these use cases, be concise and emphasize architect-level "
            "best practices. Link to the specific UC-ID (e.g. UC-1.1.1) for traceability.",
            "",
            "## Optional",
            "",
            f"- [Equipment Table]({SITE_BASE_URL}/docs/equipment-table.md): Equipment/technology filter "
            "definitions and TA matching patterns",
            f"- [Splunk Apps Comparison]({SITE_BASE_URL}/docs/splunk-apps-use-cases-comparison.md): "
            "How this catalog compares to other Splunk content sources",
            "",
        ]
    )

    with open(OUTPUT_LLMS_TXT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    size_kb = os.path.getsize(OUTPUT_LLMS_TXT) / 1024
    return size_kb


def write_llms_full_txt(data, cat_meta, files, total_uc):
    """Write an expanded llms-full.txt with every use case ID and title."""
    lines = [
        "# Splunk Infrastructure Monitoring Use Cases — Full Index",
        "",
        f"> Complete listing of all {total_uc}+ IT infrastructure monitoring use cases for Splunk "
        f"across {len(data)} technology domains. Each entry shows the use case ID, title, and "
        "criticality. For full SPL queries and implementation details, see the per-UC JSON "
        "sidecars and per-UC markdown twins linked below.",
        "",
        "For a concise category-level overview with descriptions, steering directives, "
        f"and documentation links, see: {SITE_BASE_URL}/llms.txt",
        "",
        f"Machine-readable catalog (JSON): {SITE_BASE_URL}/catalog.json",
        f"Raw GitHub catalog (JSON): {RAW_GITHUB_URL}/catalog.json",
        f"Schema reference: {SITE_BASE_URL}/docs/catalog-schema.md",
        f"Interactive dashboard (JavaScript SPA): {SITE_BASE_URL}/",
        f"Per-UC twins (one URL per UC): {SITE_BASE_URL}/uc/UC-X.Y.Z/uc.md (markdown), "
        f"{SITE_BASE_URL}/uc/UC-X.Y.Z/index.json (JSON), {SITE_BASE_URL}/uc/UC-X.Y.Z/ (HTML).",
        "",
    ]

    for cat in data:
        cat_id = cat["i"]
        cat_name = cat["n"]
        cat_slug = _cat_slug_for_id(cat_id, files)
        meta = cat_meta.get(str(cat_id), {})
        desc = meta.get("desc", "")
        quick = meta.get("quick", "")

        lines.append(f"## {cat_id}. {cat_name}")
        lines.append("")
        if desc:
            lines.append(desc)
            lines.append("")
        if quick:
            lines.append("**Quick tip:** " + quick)
            lines.append("")
        if cat_slug:
            lines.append(f"Full details: {SITE_BASE_URL}/content/{cat_slug}/")
            lines.append(f"Raw GitHub: {RAW_GITHUB_URL}/content/{cat_slug}/_category.json")
            lines.append("")

        for sub in cat.get("s", []):
            lines.append("### {id} {name}".format(id=sub["i"], name=sub["n"]))
            lines.append("")
            for uc in sub.get("u", []):
                crit = uc.get("c", "")
                crit_label = f" [{crit}]" if crit else ""
                regs = uc.get("regs", [])
                regs_label = " [" + ", ".join(regs) + "]" if regs else ""
                lines.append(
                    "- UC-{id} · {name}{crit}{regs}".format(
                        id=uc["i"], name=uc["n"], crit=crit_label, regs=regs_label
                    )
                )
            lines.append("")

    with open(OUTPUT_LLMS_FULL_TXT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    size_kb = os.path.getsize(OUTPUT_LLMS_FULL_TXT) / 1024
    return size_kb


# ---------------------------------------------------------------------------
#  Implementation-ordering validator  ("crawl → walk → run" roadmap)
# ---------------------------------------------------------------------------


def compute_implementation_roadmap(data):
    """Bucket every UC by category and wave for the catalog/UI roadmap.

    Returns a dict keyed by stringified category id, each value a dict
    with ``crawl`` / ``walk`` / ``run`` / ``unassigned`` arrays holding
    ``UC-X.Y.Z`` ids in deterministic (subcategory, index) order.
    """
    roadmap = {}
    for cat in data:
        cat_id = str(cat.get("i", ""))
        if not cat_id:
            continue
        buckets = {"crawl": [], "walk": [], "run": [], "unassigned": []}
        items = []
        for sub in cat.get("s", []):
            sub_id = sub.get("i", "")
            for uc in sub.get("u", []):
                items.append((sub_id, uc.get("i", ""), uc.get("wv")))
        items.sort(key=lambda t: (_uc_sort_key(t[0]), _uc_sort_key(t[1])))
        for _sub, uc_id, wv in items:
            bucket = wv if wv in buckets else "unassigned"
            if uc_id:
                buckets[bucket].append("UC-" + uc_id)
        roadmap[cat_id] = buckets
    return roadmap


def _uc_sort_key(dotted):
    """Numeric tuple sort key for '1.2.3'-style ids; tolerates junk."""
    parts = []
    for p in (dotted or "").split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(10**9)
    return tuple(parts)
