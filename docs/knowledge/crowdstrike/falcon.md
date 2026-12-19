# CrowdStrike Falcon — endpoint detection telemetry

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** UCs citing CrowdStrike FDR, Falcon Event Streams, `CrowdStrike:*` sourcetypes, and compliance bundles with FDR alongside Windows logs.

## What it is

**CrowdStrike Falcon** is a cloud-native EDR platform. Security-relevant telemetry reaches Splunk through:

- **Falcon Data Replicator (FDR)** — batched JSON in customer-provisioned **AWS S3** (with SQS notifications).
- **Falcon Event Streams API** — near-real-time event stream (TA on Splunkbase **5082**).
- **NG-SIEM / third-party** connectors — outside this note’s Splunk TA focus.

Sensor events describe process, network, DNS, identity, and detection activity on hosts.

## Versions that matter

| Integration | Why it matters |
|-------------|----------------|
| Splunk Add-on for CrowdStrike FDR (app **5579**, `Splunk_TA_CrowdStrike_FDR`) | S3/SQS inputs; CIM normalization in TA 2.x+ |
| Event Streams TA (`TA-crowdstrike-falcon-event-streams`, **5082**) | Streaming API; different sourcetype prefix |
| Splunk Data Manager (Cloud) | Alternative FDR onboarding per Splunkbase FDR notes |

**Not verified in this environment:** live Falcon tenant or S3 bucket access.

## Where the logs land

| Path | Notes |
|------|-------|
| AWS S3 `s3://<fdr-bucket>/…` | Primary FDR archive; polled by FDR TA |
| SQS queue | New object notifications for horizontal scaling |
| Event Streams HTTPS API | Pushed/collected by Event Streams TA |

Splunk sourcetypes vary by feed (for example `CrowdStrike:Event:Streams:JSON`, FDR-normalized categories). Catalogue often uses macro `` `crowdstrike` `` or index `epp`/`falcon` — **assumption** from UC text.

## Important events and fields

| Event / pattern | Typical fields | Meaning | Common causes | What to do | Normal? |
|-----------------|----------------|---------|---------------|------------|---------|
| **ProcessRollup2** / process events | `ImageFileName`, `CommandLine`, `ParentImageFileName`, `UserName` | Process execution telemetry | Apps, scripts, malware | Match to Windows 4688 where both exist | Very high volume |
| **NetworkConnect** | `RemoteAddressIP4`, `RemotePort`, `LocalAddressIP4` | Outbound/inbound socket | C2, SaaS | Correlate with firewall logs | Context-dependent |
| **DnsRequest** | `DomainName`, `RequestType` | DNS lookup | Legitimate + malicious domains | TI enrichment | Context-dependent |
| **DetectionSummary** / **Detection** | `DetectName`, `Severity`, `Tactic`, `Technique` | Falcon detection | Sensor ML/heuristic alert | SOAR / ES notable | No |
| **UserIdentity** / logon events | `UserName`, `LogonDomain` | Interactive logon context | Admin login | UEBA | Context-dependent |
| **Hash** indicators | `SHA256HashData`, `MD5HashData` | File identity | Known-good/bad | Threat intel lookup | N/A |
| **Incident** / **EppDetection** (stream names) | Varies by API version | Incident lifecycle | SOC workflow | Validate sourcetype parser version | Context-dependent |
| **ScriptControl** / firewall events (if licensed) | Policy-specific | Prevention action | Blocked exploit | High fidelity | No when preventive |

Exact event type strings change with Falcon platform versions — validate `_raw` JSON `event_type` or `metadata.eventType` after ingest.

## Getting it into Splunk

- **FDR:** Install `Splunk_TA_CrowdStrike_FDR` (**5579**) on heavy forwarder; configure S3/SQS in `Splunk_TA_CrowdStrike_FDR/local/inputs.conf` per Splunk admin guide (no stanza copy here).
- **Event Streams:** `TA-crowdstrike-falcon-event-streams` (**5082**) with Falcon API credentials in Splunk credential store.
- **Indexes:** `index=falcon`, `index=epp`, or `index=wineventlog` companions in compliance UCs.
- **CIM:** Endpoint, Network, Authentication, Malware datamodels per TA release.

## Pitfalls

1. **FDR delay:** S3 batching adds minutes vs Event Streams latency.
2. **Dual ingest:** FDR plus Event Streams duplicates host events.
3. **CIM drift:** TA upgrade required when Falcon adds new `event_simpleName` values.
4. **Cloud-only secrets:** AWS IAM for FDR bucket must allow reader role — no sensor-side syslog fallback.
5. **Field explosion:** Command-line fields indexed broadly — scope parsing to needed categories.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://splunkbase.splunk.com/app/5579 | Splunk Add-on for CrowdStrike FDR | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/5082 | Splunk Add-on for CrowdStrike Falcon Event Streams | Splunkbase listing | 2026-12-19 | Vendor documentation |
| https://www.crowdstrike.com/resources/data-sheets/falcon-data-replicator/ | Falcon Data Replicator overview | CrowdStrike marketing/docs | 2026-12-19 | Vendor documentation |