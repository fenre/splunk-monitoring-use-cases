# Linux knowledge notes

| Product | File | UC relevance (approx.) | Status |
|---------|------|--------------------------|--------|
| OpenSSH (`sshd` / `sshd-session`) | [openssh.md](openssh.md) | 430+ UCs mention SSH / `linux_secure` / TA_nix | done |
| PAM (`pam_unix`) | [pam-unix.md](pam-unix.md) | Overlaps SSH/sudo session lines | done |
| sudo | [sudo.md](sudo.md) | UC-1.1.9 and related | done |
| systemd journal / syslog path | [systemd-journald-syslog.md](systemd-journald-syslog.md) | Debian 12+ empty `auth.log` pitfall | done |

Counts are from catalogue text match (`linux_secure`, `sshd`, `Splunk_TA_nix`) excluding category 25; see `TROUBLESHOOTING-MORNING-REPORT.md` for the full vendor ranking methodology.