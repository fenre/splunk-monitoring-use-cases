# Troubleshooting layer — morning report (2026-12-19)

## Summary

- **Done:** Reverted all overnight troubleshooting scaffolding (857 messages, schemas, extractors, build hooks, lookup UI). Delivered **Linux OpenSSH thin slice** on existing UC sidecars plus **`docs/knowledge/`** (56 vendor rows, 60 product markdown files).
- **Build:** `make build` **passes** (~63–64s wall clock; unchanged vs pre-thin-slice baseline).
- **Tests:** `make test` **fails** here — `python3: No module named pytest` (environment; not introduced by this branch).
- **Push:** **Nothing pushed** — `origin/feature/troubleshooting-layer` absent. Tip: `622f5dc16c` (plus this report commit).
- **Not complete:** No TA mapping, no Docker/TA tests, no Phase 2 review sheet, no Meraki API harvest.

## Removed or shrunk (why + commit)

| Commit | What |
|--------|------|
| `55e9d9da1e` | Revert message HTML/JSON API build wiring, lookup docs, review JSON |
| `669a870c24` | Revert 857 `content/messages/` sidecars |
| `282e3aab1a` | Revert `extract-messages`, message audits, `splunk_uc/messages/*` |
| `bf7e6a7a0e` | Revert ADR-0018 addendum + relaxed message schema |
| `64beb7caec` | Revert `content/messages` / troubleshooting README stubs |
| `f9a8627f45` | Revert message/path/sources JSON schemas |
| `2c41b846f7` | Revert ADR-0018 proposal |

## Built (thin slice)

**UC SPL / content (no new tooling):**

| UC | Change |
|----|--------|
| UC-8.6.1 | Subsearch accepts `linux_secure` / `linux:secure` / `syslog` and `sshd` / `sshd-session` |
| UC-22.14.13 | Linux leg includes `sshd-session`; sourcetype alias `linux_secure` |
| UC-22.14.21 | Same process/sourcetype widening |
| UC-1.1.8 | “Why this returns nothing” + 10 OpenSSH line patterns |
| UC-1.1.74, UC-22.14.13/21, UC-22.16.5, UC-22.13.19 | Diagnostic SPL + causes (a)(b)(c) |

**Commits:** `930d9cbc18` (SPL fixes), `dc5ac82529` (empty-result docs).

**Knowledge:** `docs/knowledge/README.md` + vendor folders — see below.

## Decisions (reversible)

1. **Dropped** message catalogue, schemas, generators, CI gates — Fredrik re-scope wins.
2. **Did not** mass-edit ~30 `linux_secure`-mention UCs; only SSH-slice UCs touched; remainder listed for Fredrik.
3. **SPL check** uses both `linux_secure` and `linux:secure` because the catalogue uses both spellings.
4. **TA_nix default monitor** behaviour documented as **assumption** (not read from local `external/`).
5. **Vendor knowledge** — one commit per product file; ranks 13–56 delegated to automated pass; ranks 1–12 second pass.

## Not verified

- Splunk_TA_nix sourcetype assignment on default `[monitor:///var/log]` (brief/lab note only).
- OpenSSH `sshd-session` field values in Splunk `process` after TA parse.
- Any add-on props/transforms/CIM tags (no `external/` read).
- `make test` / full `make ci` (pytest missing in VM).
- Meraki `martian_vlan` / live MX event types (needs Fredrik network).

## Needs Fredrik (one line each)

- Approve thin slice on branch vs squash/rebase strategy before any push?
- Confirm whether to normalize catalogue `linux:secure` → `linux_secure` on **main** (separate from this branch).
- Provide/add-on versions in lab for a future **ta-tested** pass (still out of scope here).
- Run precision review on `docs/knowledge/*` partial rows (12 vendors).
- Meraki API eventTypes export when awake — fills `cisco/meraki-mx.md` gaps.

## Build time

| When | `make build` wall (s) |
|------|---------------------|
| After scaffold revert (≈main) | 64 |
| After thin slice + knowledge docs | 63 |

No new build steps added; knowledge is docs-only.

## Knowledge catalogue

- **Index:** `docs/knowledge/README.md`
- **Product files:** 60 markdown files (+ vendor/folder READMEs)
- **Vendor rows:** 56 ranked; **44 done**, **12 partial** (Cisco row partial because Meraki API/docs gaps)
- **Thin-slice sources (4):** linux openssh, pam-unix, sudo, systemd-journald-syslog — **4 primary upstream/doc chains each** (see per-file Sources tables)

### Vendor ranking (full table)

Same counts and status as `docs/knowledge/README.md` (overlap counting, cat-25 excluded). Top rows:

| Rank | Vendor | UC matches | Status |
|------|--------|------------|--------|
| 1 | Microsoft | 3132 | done |
| 2 | Cisco | 2848 | partial |
| 3 | Splunk (platform/apps) | 2261 | done |
| 4 | AWS | 1139 | done |
| 5 | CrowdStrike | 557 | done |
| 6 | Linux / OpenSSH | 430 | done |
| 7–12 | ServiceNow … Oracle | 407–183 | done |
| 13–49 | Citrix … SonicWall | 136–20 | done (except SAP partial) |
| 20,30,37,42,50–56 | SAP, Symantec, Claroty, Nutanix, SUSE, Datadog, Rapid7, McAfee, Trend, Sophos, Barracuda | — | partial |

Method: regex keyword sets over `app`, `dataSources`, `spl`, `implementation`, `title`, `splunkbaseApps` per UC JSON.

### Five cross-vendor findings (silent empty / wrong results)

1. **`linux_secure` never assigned** when auth logs are ingested via broad `/var/log` monitor — `sourcetype=linux_secure` searches return zero (Linux / Microsoft hybrid UCs alike).
2. **`process=sshd` without `sshd-session`** after OpenSSH 9.8 — availability and session UCs miss live auth (UC-8.6.1 / UC-22.14.13 class).
3. **Journald-only Linux** — file monitors see nothing; Debian-family UCs assuming `/var/log/auth.log` fail until journal or rsyslog path exists.
4. **`linux:secure` vs `linux_secure`** — catalogue and compliance metadata disagree; SPL must include both or normalize inputs.
5. **Windows/Linux combo SPL** — Linux leg empty does not fail loudly; Windows `WinEventLog:Security` can still return rows, hiding lost SSH session correlation (UC-22.14.13).

### Catalogue vs knowledge contradictions

- Many compliance UCs cite `linux:secure` in metadata but catalogue Gold UCs (e.g. UC-1.1.8) standardize on `linux_secure` — operator must know both.
- UC sidecars still embed example `inputs.conf` stanzas (scripted inputs) unrelated to SSH — knowledge pages deliberately **do not** copy add-on config; UCs may imply sourcetype assignment the add-on does not perform by default.
- Cisco Meraki syslog samples in public docs omit events Fredrik sees (`martian_vlan`, `fips_event`) — knowledge marks **community/partial**.

### Gated / unverified research

- Red Hat PAM/sss interaction pages (login required for full read) — cited as Not verified in `linux/pam-unix.md`.
- Splunk predefined sourcetype page fetch returned shell without row detail — `linux_secure` CIM claim not re-fetched line-by-line.
- Meraki Dashboard API `eventTypes` — needs Fredrik credentials/network.

### Next research priority

1. Finish **Cisco** row: Meraki MR/MS separate files + Fredrik `eventTypes` export.
2. Second-product pass for **Microsoft** (Azure AD / M365) and **AWS** (VPC Flow / GuardDuty) where UC counts justify depth.
3. Normalize **`linux:secure` naming** decision, then optional main-branch UC sweep (not done overnight).
4. Local **TA_nix** read-only verification of sourcetype/props when Fredrik approves `external/` inspection.
5. Partial vendor files (SAP, OT/Claroty, Datadog, etc.) deepen when Splunkbase app cited in UCs is clear.

## Git

- **Branch:** `feature/troubleshooting-layer`
- **Tip before this file:** `622f5dc16c`
- **Pushed:** no