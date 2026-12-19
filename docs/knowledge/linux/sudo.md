# sudo policy and logging (traditional syslog)

**Status:** done  
**Catalogue tie-in:** UC-1.1.9 (denied sudo attempts on `linux_secure`).

## What it is

`sudo` lets authorized users run commands as another user (usually root). The `sudoers` plugin logs permitted and denied attempts. Modern deployments may also use `sudo_logsrvd` JSON logging — **Not verified** in this session for catalogue UCs, which target classic syslog lines.

## Versions that matter

Sudo 1.9.x is common on current LTS distributions. Log format for traditional syslog is defined in `plugins/sudoers/logging.c`. `sudo_logsrvd` introduces structured events — catalogue UC-1.1.9 does not target JSON. **Not verified:** exact package version per estate.

## Where the logs land

Default syslog facility AUTH (same auth log / secure / journal as SSH). Typical Debian/Ubuntu path `/var/log/auth.log`; RHEL `/var/log/secure`.

## Log format and key fields

Traditional line (example shape from sudo documentation and source):

```text
hostname sudo:    username : TTY=pts/0 ; PWD=/home/username ; USER=root ; COMMAND=/usr/bin/journalctl
hostname sudo:    username : user NOT in sudoers ; TTY=pts/0 ; PWD=... ; USER=root ; COMMAND=...
```

Key extractions in UC-1.1.9: invoking user (`sudo_user`), target user (`USER=` / `target_user`), denial text, `COMMAND=`, `TTY=`.

## Important messages

| Text or pattern | Meaning | Common causes | What to do | Normal? |
|-----------------|---------|---------------|------------|---------|
| `user NOT in sudoers` | Policy denies use of sudo entirely | Reconnaissance, mis-typed user, contractor without sudo | Immediate alert in UC-1.1.9 | Usually abnormal |
| `NOT authorized on host` | User/sudoers rule denies on this host | Host-specific sudoers LDAP mismatch | Verify sudoers source and hostname rules | Abnormal |
| `command not allowed` | User may sudo but not this command | Policy design, privilege escalation attempt | Review command path and user intent | Context-dependent |
| `incorrect password attempt` / `N incorrect password attempt` | Auth failure for allowed sudo rule | Typo, stale password vault entry | UC-1.1.9 aggregates ≥3 weighted failures | Can be normal typos |
| `a password is required` | Non-interactive context without `-S` | Automation missing password | Fix playbook; UC threshold excludes isolated events | Automation misconfig |
| `TTY=... ; PWD=... ; USER=root ; COMMAND=...` (no denial phrase) | **Allowed** sudo invocation | Legitimate admin work | Out of scope for UC-1.1.9 negative controls | Normal operations |
| `Sorry, user %s may not run sudo on %s.` (conversation message) | User-facing denial | Same as NOT in sudoers | May not appear identically in syslog — validate `_raw` | Abnormal |

Denial strings are composed in `logging.c` from `N_("user NOT in sudoers")` and related messages.

## Getting it into Splunk

- **Add-on:** Splunk_TA_nix monitoring auth log with `linux_secure` sourcetype (see [openssh.md](openssh.md) pitfalls).
- **Search:** UC-1.1.9 matches explicit English denial phrases in `_raw`.
- **CIM:** Not assumed; raw parsing.

## Pitfalls and version traps

1. **Locale:** Non-English sudo install breaks phrase-based SPL until localized knowledge objects exist.
2. **sudo_logsrvd:** JSON logs may bypass UC unless separately routed and normalized.
3. **Shared auth log noise:** SSH failures and sudo events interleave — scope with `sudo:` program prefix in `_raw` or field.
4. **Timestamp/unit:** Same journald-only gap as SSH on Debian 12+.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://raw.githubusercontent.com/sudo-project/sudo/main/plugins/sudoers/logging.c | sudoers logging.c | main branch | 2026-12-19 | Upstream source code |
| https://www.sudo.ws/man/sudoers.man/ | sudoers manual | current | 2026-12-19 | Vendor documentation |