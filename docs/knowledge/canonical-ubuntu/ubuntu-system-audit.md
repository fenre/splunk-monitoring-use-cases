# Canonical Ubuntu system audit (auditd & journal)

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Ubuntu LTS `auditd` and auth paths overlapping Linux knowledge but Ubuntu-specific defaults.

## What it is

Ubuntu LTS `auditd` and auth paths overlapping Linux knowledge but Ubuntu-specific defaults.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| 24.04 LTS | No rsyslog by default; journald-only auth. |
| 22.04 LTS | Classic auth.log with rsyslog. |

**Not verified in this environment.**

## Where the logs land

See [linux/openssh.md](../linux/openssh.md); Ubuntu-specific: `/var/log/auth.log` only when rsyslog installed, else `journalctl` export.

## Getting it into Splunk

Splunk_TA_nix; sourcetype `linux_secure` / learned sourcetypes pitfall identical to Linux slice.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| audit: EXECVE | Process execution | Admin script | EDR correlation | Varies |
| audit: USER_LOGIN | Console/ssh login | Operator access | Same as sshd | Varies |
| unattended-upgrades | Automatic patch | Patch window | Change calendar | Yes |
| snapd DENIED | Snap confinement block | Mis-packaged app | App review | Warning |
| landscape register | Ubuntu Pro / Landscape | Registration event | Inventory | Yes |

## Pitfalls

1. Do not assume auth.log exists on 24.04+
2. Pro versus free services change log volume

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://ubuntu.com/server/docs | Ubuntu Server documentation | Current | 2026-12-19 | Vendor documentation |
