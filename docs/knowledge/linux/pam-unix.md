# Linux-PAM `pam_unix` authentication logging

**Status:** done  
**Catalogue tie-in:** UC-1.1.73 (PAM `USER_AUTH` audit path); SSH searches that treat `pam_unix(sshd:auth)` lines as final auth outcome.

## What it is

`pam_unix` is a Linux-PAM module that checks local `/etc/shadow` (and related) credentials. Services (`sshd`, `login`, `su`, `sudo`, …) call PAM; `pam_unix` emits syslog/journal lines **in addition to** OpenSSH’s own `Failed password` / `Accepted` strings. Catalogue searches must not assume one module line equals the final transaction result.

## Versions that matter

PAM module version tracks the distribution (`linux-pam` package). Message text is defined in source (`modules/pam_unix/*.c`), not in the `pam_unix(8)` man page alone. **Not verified:** per-distro backports that change log wording.

## Where the logs land

Same files as OpenSSH auth: `/var/log/auth.log` (Debian/Ubuntu with syslog), `/var/log/secure` (RHEL family), or systemd journal (`SYSLOG_IDENTIFIER` often `sshd`, `sudo`, `login`). Journal fields `SYSLOG_IDENTIFIER`, `MESSAGE`, and `PRIORITY` apply per `systemd.journal-fields(7)`.

## Log format and key fields

Syslog form:

```text
hostname sudo: pam_unix(sshd:auth): authentication failure; logname= uid=0 ...
hostname sshd[pid]: pam_unix(sshd:session): session opened for user alice
```

Useful parsed fields (when TA_nix parses auth logs): `_raw`, `host`, optional `user`, `process` / program name, `src` if extracted. **Assumption:** `process` may read `sshd` or `sshd-session` on OpenSSH 9.8+.

## Important messages

| Text or pattern | Meaning | Common causes | What to do | Normal? |
|-----------------|---------|---------------|------------|---------|
| `pam_unix(sshd:auth): authentication failure; logname=... rhost=... user=...` | `pam_unix` rejected credentials during SSH auth | Bad password, locked account, expired password | Do not treat as sole signal if `pam_sss` or other modules follow in the same PAM stack; correlate with OpenSSH `Accepted`/`Failed` | Common on failed logins |
| `N more authentication failures; logname=...` | Repeated failures counter | Brute force, broken automation | Rate-based alerting; compare with `pam_tally` / `faillock` policy | Indicates repeated failures |
| `pam_unix(sshd:session): session opened for user <user>` | PAM session opened after successful SSH auth | Successful login | Use for session stitching (UC-22.14.13 class); not a failure signal | Normal after success |
| `pam_unix(sshd:session): session closed for user <user>` | PAM session ended | Logout, disconnect | Pair with `session opened` for duration | Normal |
| `check pass; user unknown` | Account not in local passwd/shadow | Typo, orphaned account | Distinct from “bad password” | Depends |
| `unknown option: ...` / `cannot open session` | PAM misconfiguration | Broken `pam.d` | Fix host config; not a Splunk search issue | Not routine |

Upstream templates live in `support.c` (`pam_syslog` calls). Wording may include `rhost`, `logname`, `uid`, `euid`, `tty`.

## Getting it into Splunk

- **Path:** Collect auth log or journal like OpenSSH (Splunk TA_nix 833 on UF).
- **Sourcetype:** Expect `linux_secure` / `linux:secure` when auth files are correctly classified; otherwise same pitfalls as [openssh.md](openssh.md).
- **CIM:** Authentication normalization is customer-specific; UC-1.1.73 documents Linux Audit `USER_AUTH` as primary for PAM outcome, not every `pam_unix` line.
- **Pitfall:** Red Hat documents cases where `pam_unix` logs failure and `pam_sss` later succeeds; counting only `authentication failure` overstates risk.

## Pitfalls and version traps

1. **Module vs service name:** `sshd:auth` vs `sshd:session` vs `sudo:auth` — searches must scope `PAM_SERVICE` semantics.
2. **Journald-only Debian:** No file, no `linux_secure` until export configured.
3. **Treating PAM failure as final:** OpenSSH may still log `Accepted` if another module succeeds.
4. **UC SPL excludes `pam_unix` lines:** UC-1.1.73 negative scenario explicitly excludes `linux_secure` pam lines when testing `linux_audit` contract.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://raw.githubusercontent.com/linux-pam/linux-pam/master/modules/pam_unix/support.c | pam_unix support.c | master branch snapshot | 2026-12-19 | Upstream source code |
| https://www.freedesktop.org/software/systemd/man/latest/systemd.journal-fields.html | systemd.journal-fields | systemd 257 docs path | 2026-12-19 | Vendor documentation |
| https://access.redhat.com/documentation/en-us/red_hat_enterprise_linux/9/html/configuring_authentication_and_authorization_in_rhel/assembly_pam-configuration-changes_configuring-authentication-and-authorization-in-rhel | PAM on RHEL 9 (pam_sss interaction context) | RHEL 9 | **Not verified** (gated browse) | Vendor documentation |