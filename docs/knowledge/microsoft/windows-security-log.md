# Windows Security log (authentication and process audit)

**Status:** done  
**Catalogue tie-in:** Thousands of UCs reference `WinEventLog:Security`, `EventCode`, `Logon_Type`, and Splunk Add-on for Microsoft Windows (`Splunk_TA_windows`, Splunkbase 742).

## What it is

Windows records security-relevant activity in the **Security** event log channel (`Microsoft-Windows-Security-Auditing`). Domain controllers, member servers, and workstations all emit these events when Advanced Audit Policy (or legacy audit policy) enables the matching subcategories. Catalogue detections most often key off numeric **Event ID** (indexed as `EventCode` in Splunk) and XML/event-data fields such as `Logon_Type`, `IpAddress`, and `NewProcessName`.

## Versions that matter

| Surface | Why it matters |
|---------|----------------|
| Windows Server 2016+ / Windows 10+ | Event XML **version 2** on several IDs (for example 4624, 4688) adds fields such as `ElevatedToken` and `MandatoryLabel`. |
| Windows Server 2022 / Windows 11 | Same event IDs; tuning for Virtual Accounts and Restricted Admin Mode fields on 4624. |
| Splunk Add-on for Microsoft Windows 6.x | Merged DNS/AD child add-ons; upgrade path affects input stanzas on forwarders — **not verified** in this lab. |

**Not verified in this environment:** estate-wide audit policy parity (DC vs workstation); validate with `auditpol /get /category:*` and a sample host ingest.

## Where the logs land

| Location | Notes |
|----------|-------|
| Local `Security` channel | View with Event Viewer or `Get-WinEvent -LogName Security`. |
| Forwarded events (WEF) | Collected centrally; Splunk UF or WEC subscriber ingests forwarded XML. |
| Splunk Universal Forwarder | `WinEventLog://Security` (or modular input equivalent) under `Splunk_TA_windows` on the endpoint. |

Rendered XML (`renderXml = true` in TA inputs) preserves `EventData` name/value pairs for field extraction.

## Log format and key fields

Events are XML documents. After Splunk ingestion with `Splunk_TA_windows`, expect `_time`, `host`, `ComputerName`, `EventCode`, `LogName`, `TaskCategory`, and extracted fields mirroring Microsoft’s **Data Name** attributes (for example `TargetUserName`, `IpAddress`, `Logon_Type`, `Status`, `NewProcessName`, `CommandLine`).

Catalogue SPL typically uses:

- `index=wineventlog` or `index=windows`
- `sourcetype=WinEventLog:Security` (backtick-quoted in JSON as `` `WinEventLog:Security` ``)
- `EventCode=4624` (not `EventID` unless a custom alias exists)

**Assumption:** CIM **Authentication** tagging is applied by the TA on supported IDs — **not verified** without local `Splunk_TA_windows` inspection (forbidden to copy into this repo).

## Important events

| EventCode | Meaning | Typical fields | Common causes | What to do | Normal? |
|-----------|---------|----------------|---------------|------------|---------|
| **4624** | Successful logon (session created on destination) | `TargetUserName`, `TargetDomainName`, `Logon_Type`, `IpAddress`, `WorkstationName`, `LogonGuid`, `TargetLogonId` | Interactive login, RDP (type 10), network logon (type 3), service/batch | Baseline success by user/source; correlate `Logon_Type` with expected access path; watch type 10 from new `IpAddress` | Yes for legitimate access |
| **4625** | Logon failure | `TargetUserName`, `Status`, `SubStatus`, `FailureReason`, `Logon_Type`, `IpAddress`, `WorkstationName` | Bad password (`0xC000006A`), unknown user (`0xC0000064`), account locked (`0xC0000234`), outside hours (`0xC000006F`) | Brute-force analytics by `IpAddress`; distinguish user enum vs password spray; pair with 4624 on DCs | No at scale |
| **4647** | User-initiated logoff | `TargetUserName`, `TargetDomainName`, `TargetLogonId` | User signs out or closes interactive/RDP session | Session duration when paired with 4624 via `TargetLogonId`; differs from 4634 (system-initiated logoff) | Yes at logout |
| **4778** | RDP session **reconnected** to a window station | `AccountName`, `SessionName` (for example `RDP-Tcp#N`), `ClientName`, `ClientAddress` | User reconnects after disconnect; Fast User Switching console reconnect | Hunt for shared privileged accounts; verify `ClientAddress` against VPN/VDI inventory | Context-dependent |
| **4688** | New process created | `NewProcessName`, `CreatorSubjectUserName`, `TargetUserName`, `NewProcessId`, `CreatorProcessName`, `CommandLine` (if policy enabled), `MandatoryLabel`, `TokenElevationType` | Application start, admin tooling, malware execution | Command-line auditing requires **Include command line in process creation events** GPO; filter noisy `System32` paths last | Very high volume |
| **4634** | Account logged off (session ended) | `TargetUserName`, `TargetLogonId` | Session teardown (not always user-initiated) | Use with 4624/4647 for session lifecycle — **not** a substitute for 4625 | Yes |
| **4779** | RDP session disconnected (not reconnected) | `AccountName`, `ClientAddress` | Network drop, user disconnect | Pair with 4778/4624 for full RDP trail | Context-dependent |
| **4672** | Special privileges assigned to new logon | `SubjectUserName`, privilege list | Admin-equivalent token on logon | High signal when non-admin users receive privileges | Rare for standard users |

Logon type reference (4624/4625 `Logon_Type`): **2** Interactive, **3** Network, **4** Batch, **5** Service, **7** Unlock, **10** RemoteInteractive (RDP), **11** CachedInteractive — per Microsoft documentation.

## Getting it into Splunk

- **Add-on:** Splunk Add-on for Microsoft Windows — app folder `Splunk_TA_windows` (Splunkbase **742**), deployed to Universal Forwarders on Windows endpoints and parsed on indexers/search heads as documented by Splunk.
- **Inputs:** Configure Security channel collection through the TA’s documented input mechanism (for example **Settings → Data Inputs → Local Windows event log collection** on a UF, or `inputs.conf` under `Splunk_TA_windows/local/` without copying stanzas into this repo).
- **Indexes / sourcetypes:** Catalogue examples use `index=wineventlog` and `sourcetype=WinEventLog:Security`.
- **CIM:** Authentication and Endpoint datamodels depend on TA knowledge objects and tags — validate with `| datamodel Authentication Authentication search` after deploy.
- **Sysmon:** Process-heavy UCs may expect **Microsoft Sysmon** (separate Splunkbase add-on) alongside 4688 — **assumption** from catalogue cross-references.

## Pitfalls and version traps

1. **Audit policy off:** No Security events though logging “works” — searches return zero rows.
2. **4688 without command line:** `CommandLine` empty unless process-creation include policy is enabled (Microsoft documents this explicitly for 4688).
3. **Logon ID correlation:** `TargetLogonId` is only unique until reboot on a single host.
4. **`IpAddress` loopback:** `127.0.0.1` on 4624/4625 often means local or forwarded-auth noise — do not treat as lateral movement alone.
5. **DC vs member server:** Failed logons (4625) on a workstation vs DC imply different investigation paths (source workstation name vs central auth).
6. **Volume:** 4688 and success 4624 dominate index size; scope policy before enabling broad process auditing.
7. **Field naming:** Mix of `Account_Name` (legacy TA extractions) and `TargetUserName` in catalogue UCs — normalize in SPL with `coalesce()`.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4624 | 4624 — An account was successfully logged on | Current | 2026-12-19 | Vendor documentation |
| https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625 | 4625 — An account failed to log on | Current | 2026-12-19 | Vendor documentation |
| https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4647 | 4647 — User initiated logoff | Current | 2026-12-19 | Vendor documentation |
| https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4778 | 4778 — Session reconnected to Window Station | Current | 2026-12-19 | Vendor documentation |
| https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4688 | 4688 — A new process has been created | Current | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/742 | Splunk Add-on for Microsoft Windows | Splunkbase listing | 2026-12-19 | Vendor documentation |