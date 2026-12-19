# Red Hat Enterprise Linux audit and Anacron logging

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Linux overlap plus RHEL-specific UCs on `auid`, `type=USER_LOGIN`, OpenShift adjacency.

## What it is

RHEL ships auditd rules, SELinux AVC denials in `/var/log/audit/audit.log`, and optional rsyslog paths for auth — complements linux/* knowledge.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| RHEL 9 | audit 3.x; `/var/log/secure` with rsyslog. |
| RHEL 10 | Preview track — validate package versions on estate. |

**Not verified in this environment.**

## Where the logs land

| auditd | `/var/log/audit/audit.log` | Primary MAC and syscall audit |
| rsyslog | `/var/log/secure`, `/var/log/messages` | SSH and sudo overlap with linux slice |

## Getting it into Splunk

- Splunk_TA_nix file monitor; optional `add-on-for-linux-audit` patterns.
- `index=os` sourcetype `linux_audit` or `auditd`.
- See [linux/openssh.md](../linux/openssh.md) for sshd split on 9.9+.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| type=USER_LOGIN | PAM login record | SSH or console | Auth UC overlap | Varies |
| type=AVC | SELinux denial | Policy block | App mislabel | Warning |
| type=EXECVE | Command execution | Admin script | Privileged access | Varies |
| type=ANOM_ABEND | Process crash | Bug or exploit | Stability | No |
| type=CRYPTO_KEY_USER | Key operation | SSH key use | RHEL OpenSSH patch | Varies |
| audisp syslog plugin | Forward to remote syslog | Centralization | SC4S path | Yes |

## Pitfalls

1. `auid=4294967295` unmapped users break user joins.
2. auditd backlog drops events under load.
3. Duplicate ingestion with UF and syslog.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/html/security_hardening/ | RHEL security hardening | 9 | 2026-12-19 | Vendor documentation |
