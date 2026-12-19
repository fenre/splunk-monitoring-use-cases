# Troubleshooting layer — morning report (2026-12-19, recheck)

## Summary

- **Branch not finished.** Quality recheck downgraded bulk “done” knowledge pages; only the Linux OpenSSH slice and Microsoft Security log remain **done** after primary-source review in this pass.
- **Push:** **Nothing pushed** — work is local commits only on `feature/troubleshooting-layer`.
- **Knowledge (product markdown):** **5 done**, **55 partial** (60 product files under `docs/knowledge/`).
- **Knowledge (vendor rows in README):** **2 done** (Microsoft, Linux / OpenSSH), **54 partial**.
- **Thin slice:** Linux OpenSSH SPL and “why empty” diagnostics on selected UCs (reverts removed overnight scaffolding).

## Git tip

| Commit | Message |
|--------|---------|
| `db29bd4fb7` | `docs(knowledge): downgrade unverified product pages; recount vendors` |
| `b51d8d84ea` | `docs: troubleshooting morning report (honest recheck)` |

Prior tip: `2f6cf50323` (superseded morning report).

**Pushed:** no (`origin/feature/troubleshooting-layer` not updated).

## Checks run (repo-normal, not build-only)

| Check | Result | Notes |
|-------|--------|-------|
| `make build` | **Pass** (~24s reproducible path in `make ci`; ~64s standalone) | No new build steps |
| `make audit` | **35/36 gates pass** | **Fail:** `mypy --strict` — no `src/` or `tools/` diff vs `main` on this branch; treat as environment/baseline, not introduced here |
| `make test` / `make ci` (tests leg) | **Fail** | `python3: No module named pytest` on this VM — **not installing** per instruction |
| UC structure / content gates on branch | **Pass** (via `make audit`) | Includes SPL hallucination, references, template text, etc. |

## Removed or shrunk (unchanged from prior report)

Seven revert commits removed message catalogue (857 sidecars), schemas, extractors, message audits, ADR-0018 proposal/addendum, and build/API wiring. Fredrik re-scope stands.

## Built — thin slice (UC JSON only)

| UC | Change | On original SPL list? |
|----|--------|------------------------|
| UC-8.6.1 | Subsearch accepts `linux_secure` / `linux:secure` / `syslog` and `sshd` / `sshd-session` | Yes |
| UC-22.14.13 | Linux leg includes `sshd-session`; sourcetype alias `linux_secure` | Yes |
| UC-1.1.8 | “Why this returns nothing” + OpenSSH line patterns | Yes |
| UC-1.1.74, UC-22.16.5, UC-22.13.19 | Diagnostic SPL + causes | Yes |
| **UC-22.14.21** | Same **process** / **sourcetype** widening as UC-22.14.13 on `linux:secure` session lines | **No** — justified here: identical OpenSSH **9.8+ `sshd-session`** false-negative as UC-22.14.13; banner-ack search still keys off sshd session/auth semantics |

**Commits:** `930d9cbc18` (SPL), `dc5ac82529` (empty-result docs).

Mass edit of every `linux_secure`-mentioning UC **not** done (Fredrik list).

## Knowledge recheck — what changed

### Why counts dropped

An automated pass marked **~44 vendor product files** “done” without end-to-end primary-source reads (versions, log location, Splunk path, ≥5 messages/events, pitfalls). **43 product files** were set to **partial** with an explicit **Missing** block at the top. **Five** files keep **done**:

| File | Basis for **done** |
|------|---------------------|
| `linux/openssh.md` | openssh-portable / distro doc chains; ≥10 message rows; log paths; Splunk_TA_nix pitfalls |
| `linux/pam-unix.md` | PAM + OpenSSH interplay; message table; journal/syslog paths |
| `linux/sudo.md` | sudoers logging; auth.log/secure; catalogue tie-in |
| `linux/systemd-journald-syslog.md` | journald vs file logging; identifiers |
| `microsoft/windows-security-log.md` | Microsoft Learn event pages read for 4624/4625/4688/4778/etc.; Splunkbase 742 cited |

All other product pages remain **outline / catalogue-informed** — useful as stubs, **not** verified depth.

### Vendor ranking — methodology change

| | Old (overnight) | New (recheck) |
|---|-----------------|---------------|
| **Method** | Regex keyword sets over `app`, `dataSources`, `spl`, `title`, … | `splunkbaseApps[].id` or `Splunkbase NNN` in `app` → `data/splunkbase-catalog.json` → vendor group via add-on `displayName` / Splunkbase `vendor` |
| **Microsoft** | ~3132 | **879** |
| **Cisco** | ~2848 | **712** |
| **Splunk (platform/apps)** | ~2261 | **2940** (now **#1** by Splunkbase-linked add-ons) |
| **AWS** | ~1139 | **757** |
| **Linux / OpenSSH** | ~430 | **282** |

Full table: `docs/knowledge/README.md`. Ranking order **changed materially** (Splunk platform group leads on linked add-ons; text-regex inflation removed).

## Not verified (still)

- Splunk_TA_nix default `[monitor:///var/log]` sourcetype assignment (documented as assumption).
- Live `process` values for `sshd-session` after TA parse.
- No `external/` add-on tree read (repo policy).
- Partial knowledge rows — no SME pass.
- Meraki API `eventTypes` / Fredrik-specific events.

## Needs Fredrik

- Approve **UC-22.14.21** widening or request revert on that UC only.
- Decide **linux:secure** vs `linux_secure` normalisation on main (separate from branch).
- Next knowledge depth: Cisco row (Meraki gaps), then AWS/Microsoft second products — all **partial** until read.
- Lab add-on versions for a future ta-tested pass (out of scope here).

## Build time

Unchanged: docs-only knowledge; `make build` ~63–64s standalone, ~24s in `make ci` reproducible leg.

## Cross-vendor findings (unchanged, still valid)

1. **`linux_secure` not assigned** under broad `/var/log` monitor — `sourcetype=linux_secure` returns zero.
2. **`process=sshd` without `sshd-session`** after OpenSSH 9.8+.
3. **Journald-only Linux** — no file path without journal export.
4. **`linux:secure` vs `linux_secure`** spelling split in catalogue.
5. **Windows/Linux combo SPL** — Windows leg can hide empty Linux leg.

## Artifacts copied to agent store

`/cursor/stores/bc-0bbcf656-a13b-408b-817d-1a39b6a59f1c/internal/troubleshooting/` — this report and `docs/knowledge/README.md`.