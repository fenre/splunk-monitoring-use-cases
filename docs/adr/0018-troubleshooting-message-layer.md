# ADR-0018: Troubleshooting message and path layer

- **Status:** Proposed (Phase 0 — awaiting maintainer review)
- **Date:** 2026-12-19
- **Deciders:** Repository maintainers (Fredrik)
- **Builds on:** [ADR-0016](0016-permanent-uc-identifiers.md), [ADR-0017](0017-splunk-product-per-use-case.md)

## Context

Use cases in this catalogue describe **what** to monitor and **that** a condition
matters. Practitioners responding to a fault often have a **concrete log line** and
need **why** it appeared, whether it is benign, what it affects, where it lands in
Splunk (per distribution and ingest path), and what the vendor documents — each with
a citable source.

This layer adds two **additive** content types alongside existing use cases:

1. **Message** — one log message (or format) from one emitting program, with match
   rules, narrative fields, Splunk mapping per distribution family, and a
   verification ladder.
2. **Troubleshooting path** — symptom → candidate messages → discriminating searches
   → ordered steps. Paths are hand-authored; automation supplies structure and gates
   only.

Use cases, build output, and public UC APIs are unchanged until later phases wire
messages into the site and API. No use case JSON is edited in Phase 0.

## Decision

### Content layout

| Type | Authoring path |
|---|---|
| Message | `content/messages/<domain>/<component>/<id>.json` |
| Troubleshooting path | `content/troubleshooting/<id>.json` |
| Source licences | `data/sources/manifest.json` (schema [`schemas/sources-manifest.schema.json`](../../schemas/sources-manifest.schema.json)) |

- **Domain** (initial scope): `linux` first; `meraki` after Linux pilot approval.
- **Stable message `id`**: kebab-case, permanent once published (same spirit as
  starter packs). File name must match `id`.
- **No placeholder message or path JSON** in the repository until authored content
  passes the same honesty gates as use cases.

### Machine-readable shape

- [`schemas/message.schema.json`](../../schemas/message.schema.json)
- [`schemas/troubleshooting-path.schema.json`](../../schemas/troubleshooting-path.schema.json)

JSON Schema 2020-12, `additionalProperties: false` on every object.

### Verification ladder (user-visible per message)

Each message records its **highest satisfied rung** and evidence **per rung** and
**per Splunk add-on version** where applicable. Rungs are not skipped.

| Rung | Meaning |
|---|---|
| `sourced` | Exact text or format from a cited source (upstream tag + file + line, vendor doc URL, or systemd `MESSAGE_ID`). |
| `ta-mapped` | Rendered sample matched against the add-on's props/transforms/eventtypes/tags in `external/` (not committed). |
| `ta-tested` | Sample indexed through a real Splunk instance with that add-on version; committed report under `reports/ta-tests/`. |
| `seen-in-practice` | Maintainer observation with date and distribution family. |

CI cannot download Splunkbase add-ons; `ta-tested` claims are checked against
committed reports (Phase 3).

### Local TA testing

- **pytest-splunk-addon** (Apache-2.0) + **docker-splunk** + add-ons in git-ignored
  `external/`.
- CIM compatibility tests treat “not mapped to more than one data model” as a
  criterion ([`docs/cim_tests.md`](https://github.com/splunk/pytest-splunk-addon/blob/main/docs/cim_tests.md) in pytest-splunk-addon).
- Built-in CIM JSON comes from **splunk/psa-cim-models** via an approved internal
  install path, not public PyPI; open-catalogue TA work may run field/tag checks without
  shipping CIM model files (Phase 3 decision).

### Distribution neutrality

Messages carry **Splunk mappings per distribution family**, not a single assumed
OS layout:

- Debian/Ubuntu `auth.log` (rsyslog or similar)
- RHEL family `/var/log/secure` (`authpriv`)
- journald-only (no rsyslog by default)
- SC4S-forwarded generic syslog sourcetypes

Narrative order for readers: meaning → harmless or not → impact → where in Splunk →
safe checks → changes → disruptive actions.

### Honesty and licensing (binding)

- **No source, no entry** — including “normal operation”.
- No Splunkbase add-on bytes, regex copies, or lab raw logs in git.
- `meaning` / `impact` may be AI-assisted only when `textSource` is `ai-summary`,
  ≤2 sentences each, with `sourceRef` to the passage summarized.
- **Vendor guidance** is never AI-generated.
- Pasted log lines in the future browser UI never leave the client (Phase 8).

### Additive architecture

- New directories and schemas only in Phase 0; **no** changes to `schemas/uc.schema.json`,
  `tools/build/parse_content.py`, or catalogue gates for use cases.
- Optional `relatedMessages` on use cases is deferred to Phase 6.
- Phase 1 adds validation, pages, and `api/v1/messages` without breaking existing
  consumers.

## Prior art (form only, no copied content)

We borrow **shape**, not text or rules, from:

- Cisco System Message Guides (severity, mnemonic, recommended action)
- Juniper System Log Explorer (release comparison)
- Fortinet Log Message Reference (stable per-version IDs)
- kube-prometheus runbooks (meaning → impact → diagnosis → mitigation)
- Red Hat Insights (pass/fail/info + KB links)
- **systemd catalog** (Subject, MESSAGE_ID, Defined-By) — LGPL-2.1-or-later when quoted
- ITIL known error / workaround vs permanent fix; Debian logcheck “normal” markers
- Sigma **logsource** taxonomy (`product`, `service`) — specification reference only
- ECS `event.code`, `log.syslog.appname`; OCSF authentication `status_detail`

## Established facts (section 3 of the troubleshooting brief)

Each row was re-checked from primary material where possible. “**Not confirmed**”
means no acceptable primary citation was retrieved in Phase 0; lab-only rows stay
assumptions until Phase 1/3 evidence.

### OpenSSH upstream behaviour

| Claim | Status | Primary source |
|---|---|---|
| 9.8 splits listener `sshd` and per-session `sshd-session`; several log messages retagged to `sshd-session` | **Confirmed** | [OpenSSH 9.8 release notes](https://www.openssh.com/txt/release-9.8) — “Potentially-incompatible changes” |
| 9.9 fixes swapped source/destination addresses in some 9.8 log messages | **Confirmed** | [OpenSSH 9.9 release notes](https://www.openssh.com/txt/release-9.9) — Bugfixes |
| 10.0 moves authentication to `sshd-auth`; some messages may originate from `sshd-auth` instead of `sshd-session` | **Confirmed** | [OpenSSH 10.0 release notes](https://www.openssh.com/txt/release-10.0) |
| 10.1 logs PerSourcePenalties blocks at INFO instead of VERBOSE | **Confirmed** | [OpenSSH 10.1 release notes](https://www.openssh.com/txt/release-10.1) — Bugfixes |
| 10.3 documents that `sshd-auth` log lines appear via `sshd-session` parent (syslog tag behaviour) | **Not confirmed** | 10.3 notes discuss escaping between `sshd-auth` and `sshd-session` but do not state the Ubuntu 26.04 / `sshd-auth` tag observation from the brief |
| Ubuntu 26.04 ships OpenSSH 10.2; jammy 8.9; noble 9.6 | **Partially confirmed** | [Ubuntu noble `openssh-server`](https://packages.ubuntu.com/noble/openssh-server) → `1:9.6p1-…`. Jammy 8.9 and Ubuntu 26.04 (10.2) not retrieved (package index timeout/503 in Phase 0) |
| Debian 12 → 9.2; Debian 13 → 10.0 | **Confirmed** | [bookworm](https://packages.debian.org/bookworm/openssh-server), [trixie](https://packages.debian.org/trixie/openssh-server) package pages |
| RHEL 8 → 8.0 (backports); RHEL 9/10 → 9.9 with `sshd-session` packaged, `sshd-auth` not | **Not confirmed** | Requires Red Hat package release listings; not fetched in Phase 0 |

### OS logging layout

| Claim | Status | Primary source |
|---|---|---|
| Debian 12+ (bookworm): `rsyslog` not installed by default; journal primary | **Confirmed** | [Debian 12 release notes §5.1.7](https://www.debian.org/releases/bookworm/amd64/release-notes/ch-information.en.html) |
| RHEL family stock `rsyslog.conf` sends `authpriv.*` to `/var/log/secure` | **Confirmed** | [CentOS Stream 9 `rsyslog.conf`](https://gitlab.com/redhat/centos-stream/rpms/rsyslog/-/blob/c9s/rsyslog.conf) — `authpriv.*` → `/var/log/secure` |
| Red Hat OpenSSH patches add Linux audit events (`USER_LOGIN`, `USER_AUTH`, `CRYPTO_KEY_USER`, `CRYPTO_SESSION`) | **Not confirmed** | Needs RHEL/OpenSSH package changelog or Red Hat documentation; not retrieved in Phase 0 |

### Splunk Add-on for Unix and Linux (`Splunk_TA_nix`, Splunkbase 833)

| Claim | Status | Primary source |
|---|---|---|
| Transforms accept `sshd` and `sshd-session`; failed password → eventtypes/tags/`action` multivalue as in brief | **Not confirmed** | Add-on ships on Splunkbase only; `external/` not in git. Phase 1 maps against local `.tgz` |
| Default `[monitor:///var/log]` without sourcetype; `linux_secure` only for specific source suffixes; learned `auth.log-*` in lab | **Not confirmed** | Same — TA props in Phase 1 |
| Latest add-on 10.4.0; lab on 10.2.0 | **Not confirmed** | Cached [`data/splunkbase-catalog.json`](../../data/splunkbase-catalog.json) has `latestVersion: null` for app 833; Splunkbase API not queried in Phase 0 |

### Tooling and search behaviour

| Claim | Status | Primary source |
|---|---|---|
| pytest-splunk-addon: event must not map to more than one CIM data model | **Confirmed** | [pytest-splunk-addon `docs/cim_tests.md`](https://github.com/splunk/pytest-splunk-addon/blob/main/docs/cim_tests.md) |
| Splunk: `-` minor breaker, `[` major breaker; bare `sshd` matches `sshd-session[…]` | **Not confirmed** | Splunk segmentation docs returned errors in Phase 0; lab observation deferred to Phase 3 |
| SC4S: sshd → generic `nix:syslog`, not `linux_secure` | **Not confirmed** | SC4S source mapping not located in Phase 0 GitHub search |

### Program message sources

| Claim | Status | Primary source |
|---|---|---|
| `pam_unix` texts not in man page; see Linux-PAM source | **Assumption for Phase 6** | Not verified against man upstream in Phase 0 |
| `sudo` denial texts in `plugins/sudoers/logging.c` | **Assumption for Phase 6** | Not verified against sudo source in Phase 0 |

### Kernel

| Claim | Status | Primary source |
|---|---|---|
| Kernel printk messages are not KABI and never will be | **Confirmed** | [Kernel doc: Printk Index](https://docs.kernel.org/core-api/printk-index.html) |
| `CONFIG_PRINTK_INDEX` disabled on Fredrik's kernel | **Not confirmed** | Host-specific; belongs in `seen-in-practice` / lab notes, not catalogue |

### Meraki (out of Linux pilot until approved)

| Claim | Status | Primary source |
|---|---|---|
| Syslog docs lack recommended actions; no `martian_vlan` / `fips_event` | **Not confirmed** | Meraki documentation not fetched in Phase 0 |
| `martian_vlan` known from community (Elastic integrations issue) | **Not confirmed** | Citation to be added when Meraki phase starts |

## Consequences

### Positive

- Fault-time “paste a line” workflow without widening use-case scope.
- Verification ladder makes uncertainty explicit to readers and CI.
- Distribution-neutral Splunk mappings reduce silent wrong advice across Debian,
  RHEL, journald-only, and SC4S paths.

### Negative / cost

- Phase 1+ build and gate surface grows (new validators, reports, pages).
- TA truth requires local `external/` add-ons and non-CI test runs.
- Maintainers must keep `data/sources/manifest.json` aligned with quoted upstream
  material.

## Decisions (recorded overnight 2026-12-19, pending Fredrik review)

1. **Message URLs** — Same triple as use cases: `/message/<id>/index.html`,
   `index.json`, and `message.md`. Vendor codes (`MESSAGE_ID`, mnemonics) live in
   JSON fields (`messageId`, `ecsEventCode`), not as the primary path key.
2. **Sources manifest** — One file: `data/sources/manifest.json`.
3. **CIM models** — Do not vendor pytest-splunk-addon's CIM JSON. TA verification uses
   field/tag/datamodel checks via local SPL and committed reports; document when PSA
   CIM packages are unavailable in the open repo.
4. **Lab-only Splunk observations** — SC4S `nix:syslog`, segmentation `sshd` matching,
   and `auth.log-4` remain labelled as lab notes in the ADR fact table until `ta-tested`
   or a primary Splunk/SC4S citation exists. They are not promoted to confirmed facts.
5. **Build** — Additive only: `parse_messages` + `render_messages` in the existing
   `make build` pipeline; use-case parse and emit paths are unchanged.

## References

- Troubleshooting layer brief (Project store, 2026-12-19)
- [`docs/DESIGN.md`](../DESIGN.md) — extension points; catalogue remains content-only
- [`schemas/message.schema.json`](../../schemas/message.schema.json)
- [`schemas/troubleshooting-path.schema.json`](../../schemas/troubleshooting-path.schema.json)