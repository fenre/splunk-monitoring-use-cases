# Linux knowledge notes

| Product | File | UC relevance (approx.) | Status |
|---------|------|--------------------------|--------|
| OpenSSH (`sshd` / `sshd-session`) | [openssh.md](openssh.md) | 430+ UCs mention SSH / `linux_secure` / TA_nix | done |
| PAM (`pam_unix`) | pam-unix.md | Overlaps SSH/sudo session lines | not started |
| sudo | sudo.md | UC-1.1.9 and related | not started |
| systemd journal / syslog path | systemd-journald-syslog.md | Debian 12+ empty `auth.log` pitfall | not started |

Counts are from catalogue text match (`linux_secure`, `sshd`, `Splunk_TA_nix`) excluding category 25; see `TROUBLESHOOTING-MORNING-REPORT.md` for the full vendor ranking methodology.