# OpenSSH server authentication logging

**Status:** done  
**Catalogue tie-in:** Linux OpenSSH thin slice (UC-1.1.8, UC-1.1.74, UC-8.6.1, UC-22.14.13, UC-22.14.21, and related `linux_secure` use cases).

## What it is

OpenSSH (`sshd` and related binaries from [openssh-portable](https://github.com/openssh/openssh-portable)) provides encrypted remote login and file transfer. Authentication outcomes and session lifecycle events are written through syslog (traditional auth log files on many Linux distributions) or the systemd journal when no syslog forwarder is present.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| 9.6 | Common on Ubuntu 24.04 LTS; classic `sshd[pid]` syslog identity. |
| 9.8 | Separates listener (`sshd`) from session handling (`sshd-session`); several log lines change process name. |
| 9.9 | Address-order fixes for some 9.8 messages (source/destination in logs). |
| 10.0+ | Further split (`sshd-auth` possible on some builds); distributor packaging varies (e.g. RHEL may ship `sshd-session` without `sshd-auth` in the same unit set). |

**Not verified in this environment:** exact package versions on every distribution named in the catalogue; validate with `sshd -V` and `dpkg -l openssh-server` / `rpm -q openssh-server` on each estate.

## Where the logs land

| Distribution pattern | Typical path | Notes |
|---------------------|--------------|-------|
| Debian/Ubuntu with rsyslog/syslog-ng | `/var/log/auth.log` | SSH and PAM/sudo often share this file. |
| RHEL/Alma/Rocky with rsyslog | `/var/log/secure` | Same semantic content as `auth.log`. |
| Debian 12+ default | journald only | No `auth.log` until rsyslog is installed or journal export is configured. |
| systemd | `journalctl -u ssh` / `SYSLOG_IDENTIFIER` | OpenSSH 9.8+ may show `sshd`, `sshd-session`, or `sshd-auth` identifiers. |

OpenSSH uses syslog facility **AUTH** by default (`log.c` in openssh-portable sets `LOG_AUTH` / `LOG_AUTHPRIV` depending on platform). **Not verified:** every downstream syslog rule on customer networks.

## Log format and key fields

Classic syslog line shape (rsyslog):

```text
MON DD hh:mm:ss hostname sshd[PID]: message text
```

OpenSSH 9.8+ session processes may appear as `sshd-session[PID]:` instead of `sshd[PID]:`.

After Splunk ingestion with Splunk Add-on for Unix and Linux (`Splunk_TA_nix`, Splunkbase 833), expect at minimum `_time`, `host`, `source`, `sourcetype`, `_raw`, and—when parsing succeeds—fields such as `process`, `user`, `src`/`src_ip` (depending on TA version and knowledge objects). **Assumption (not read from local add-on in this session):** failed/accepted password searches in the catalogue use `process` and phrase matching on `_raw`.

## Important messages

| Text or pattern | Meaning | Common causes | What to do | Normal? |
|-----------------|---------|---------------|------------|---------|
| `Failed password for <user> from <addr> port <n> ssh2` | Password authentication failed | Wrong password, wrong username, automated guessing | Correlate count by `src`; check for succeeding `Accepted` from same `src`; lockout policy | Often during mis-typed passwords or scans |
| `Failed password for invalid user <user> from <addr> port <n> ssh2` | Unknown local account | User enumeration / scanning | Same as above; invalid user attempts are higher signal | Not normal at scale |
| `Accepted password for <user> from <addr> port <n> ssh2` | Password login succeeded | Legitimate admin login | Baseline per user/source; investigate if source is new (see UC-1.1.74) | Normal for password-based SSH |
| `Accepted publickey for <user> from <addr> port <n> ssh2` | Public-key authentication succeeded | Key-based admin access | Verify key change control; not covered by password-failure rules | Normal on key-only hosts |
| `Invalid user <user> from <addr> port <n>` | Pre-auth rejection of username | Scan or typo | Often precedes `Failed password for invalid user` | Context-dependent |
| `Connection closed by <addr> port <n> [preauth]` | Client disconnected before completing auth | Scanner, client timeout, MFA drop | Usually low severity unless paired with successes | Common on internet-exposed SSH |
| `Disconnected from user <user> <addr> port <n>` | Session ended | User logout, network drop, admin kill | Use for session correlation (UC-22.14.13 class searches) | Normal at session end |
| `pam_unix(sshd:session): session opened for user <user>` | PAM session opened | Successful auth (any method) | Parallel signal when PAM is in stack; do not treat as failure | Normal after login |
| `pam_unix(sshd:session): session closed for user <user>` | PAM session closed | Logout | Pair with opened session for duration | Normal |
| `error: maximum authentication attempts exceeded for <user> from <addr> port <n>` | sshd rate-limited auth tries | Brute force or broken automation | Strong brute-force signal; compare with `MaxAuthTries` in `sshd_config` | Indicates repeated failures |
| Prefix `fatal:` / `error:` from sshd | Server-side failure | Config, crypto, or resource errors | Investigate host health and sshd logs around same second | Not routine |

Message strings are defined in openssh-portable sources (e.g. `auth.c`, `session.c`); wording can differ slightly per distributor patch. Validate against `_raw` on your build.

## Getting it into Splunk

- **Add-on:** Splunk Add-on for Unix and Linux (Splunkbase app 833), typically on Universal Forwarder.
- **Inputs:** File monitor on `auth.log` / `secure`, broad `/var/log` monitor shipped with the TA, dedicated journald input, or syslog via Splunk Connect for Syslog (SC4S).
- **Sourcetypes:** Catalogue searches expect `linux_secure` or `linux:secure` for SSH auth. Splunk documents `linux_secure` as the predefined sourcetype for Linux security logs. **Assumption:** default `[monitor:///var/log]` does not always set `linux_secure` on `auth.log` (learned sourcetype such as `auth.log-4` reported in troubleshooting brief — **not verified** in this lab).
- **CIM:** Splunk source-type documentation lists `linux_secure` CIM mapping as limited; catalogue UCs often parse `_raw` directly. Optional Authentication model tagging requires customer knowledge objects — **not verified** here.
- **Tags/eventtypes:** **Not verified** without local `external/` add-on inspection (forbidden to copy into repo).

**Pitfall:** Searching only `process=sshd` misses lines tagged `sshd-session` on OpenSSH 9.8+. Prefer `(process=sshd OR process=sshd-session)` or token searches that match `sshd-session` per Splunk segmentation rules (brief section 3 — **not re-tested** in this session).

## Pitfalls and version traps

1. **9.8 process split:** Session auth lines may omit legacy `sshd` process name; availability UCs that counted only `process=sshd` report false negatives.
2. **Journald-only hosts:** File-based monitors see zero events though SSH works.
3. **Sourcetype drift:** Broad `/var/log` monitoring can yield learned sourcetypes; `sourcetype=linux_secure` searches return empty.
4. **`linux_secure` vs `linux:secure`:** Catalogue mixes both spellings; include both in diagnostics until normalized.
5. **SC4S:** SSH may appear under generic `nix:syslog` rather than `linux_secure` (brief section 3 — **assumption**).
6. **Duplicate ingestion:** UF plus network syslog duplicates inflate brute-force counts.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://man.openbsd.org/sshd.8 | sshd — OpenSSH daemon | Current manual | 2026-12-19 | Vendor documentation |
| https://www.openssh.com/txt/release-9.8 | OpenSSH 9.8 release notes | 9.8 | 2026-12-19 | Vendor documentation |
| https://github.com/openssh/openssh-portable/blob/V_9_9_P1/log.c | openssh-portable log.c | V_9_9_P1 tag | 2026-12-19 | Upstream source code |
| https://docs.splunk.com/Documentation/Splunk/latest/Data/Listofpredefinedsourcetypes | Predefined sourcetypes | Splunk latest (page shell fetched; `linux_secure` row not expanded in fetch) | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/833 | Splunk Add-on for Unix and Linux | Splunkbase listing | 2026-12-19 | Vendor documentation |

Licence: OpenSSH upstream is BSD-style; systemd/journal excerpts in sibling docs are separate. This page is original prose; short log patterns are factual citations from upstream behavior.