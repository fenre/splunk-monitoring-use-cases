# systemd journald and Linux auth syslog path

**Status:** done  
**Catalogue tie-in:** Explains empty `linux_secure` / `auth.log` results on Debian 12+ and journal-native estates.

## What it is

`systemd-journald` collects structured logs from the OS, services, and syslog socket. Many distributions still forward SSH/sudo/PAM messages to rsyslog files; others keep auth events **journal-only** unless an administrator installs rsyslog/syslog-ng or a Splunk journal input.

## Versions that matter

Journal field semantics follow systemd in the installed OS (e.g. 255 on Ubuntu 24.04, 257 on newer). `MESSAGE_ID=` catalog entries are optional for sshd; OpenSSH does not require catalog IDs for password events.

## Where the logs land

| Path | When |
|------|------|
| `/var/log/journal/` (persistent) or volatile journal | Always (systemd) |
| `/var/log/auth.log` or `/var/log/secure` | When rsyslog/syslog-ng rules forward AUTH facility |
| Splunk UF journal input | When configured in Splunk_TA_nix or custom inputs |

**Not verified:** exact Debian 12/13 default without optional rsyslog package — brief states journal-only default; confirm with `ls /var/log/auth.log` on each image.

## Log format and key fields

Journal native fields (trusted fields prefixed with `_` per documentation):

- `MESSAGE=` — human-readable line (often same text as classic syslog body)
- `SYSLOG_IDENTIFIER=` — program name (`sshd`, `sshd-session`, `sudo`, …)
- `PRIORITY=` — syslog priority 0–7
- `_TRANSPORT=` — `syslog`, `stdout`, `journal`, etc.
- `_HOSTNAME=`, `_PID=`, `_UID=` — collector metadata

Exported syslog-compatible line (for comparison with `linux_secure`):

```text
Dec 19 12:00:00 host sshd-session[1234]: Accepted publickey for bob from 203.0.113.1 port 22 ssh2
```

## Important messages

Journal stores whatever services emit; for SSH auth thin slice, the operative patterns are in [openssh.md](openssh.md). Journal-specific situations:

| Situation | Meaning | Common causes | What to do | Normal? |
|-----------|---------|---------------|------------|---------|
| Events in `journalctl -u ssh` but not in Splunk `linux_secure` | Collection gap | No file monitor; wrong sourcetype | Add journal input or rsyslog forward | Misconfiguration |
| `_TRANSPORT=syslog` with `MESSAGE=` containing sshd text | Received via syslog socket | Classic daemon logging | File forwarder may still miss if no file | Normal |
| `_TRANSPORT=journal` | Native journal API | Modern sshd/journald integration | Ensure UF reads journal | Normal |
| Missing `MESSAGE=` but binary payload | Non-UTF8 / structured | Rare for sshd | Parse with care | Unusual |
| Duplicate entries in Splunk | Same event via journal **and** file | Double inputs | Disable one path | Misconfiguration |

## Getting it into Splunk

- **Add-on:** Splunk_TA_nix supports journal collection in supported configurations (Splunkbase 833 documentation). **Not verified:** exact stanza names without local add-on read.
- **Sourcetypes:** May be `linux_secure`, `linux:secure`, learned names, or `syslog` depending on input path — align searches or normalize inputs.
- **SC4S:** Forwards syslog datagrams — may label `nix:syslog` (**assumption** from brief).
- **CIM:** Same constraints as auth file path.

## Pitfalls and version traps

1. **Assuming `auth.log` exists** breaks catalogue UCs on journal-only hosts.
2. **`SYSLOG_IDENTIFIER=sshd-session`** vs searches for `process=sshd` only.
3. **Retention:** Journal vacuuming (`SystemMaxUse`) drops evidence before indexers collect — monitor forwarder lag.
4. **Clock / timezone:** `_SOURCE_REALTIME_TIMESTAMP` vs `_time` for correlation.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://www.freedesktop.org/software/systemd/man/latest/systemd.journal-fields.html | systemd.journal-fields | latest online manual | 2026-12-19 | Vendor documentation |
| https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html | journald.conf | latest | **Not verified** (not fully read) | Vendor documentation |
| https://wiki.debian.org/Rsyslog | Debian rsyslog wiki | community | 2026-12-19 | Community |