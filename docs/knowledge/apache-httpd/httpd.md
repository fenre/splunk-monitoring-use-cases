# Apache HTTP Server access and error logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Web server UCs on `access_combined`, `apache:access`, `mod_security`.

## What it is

Apache httpd logs each HTTP request in Combined or custom format and errors to configurable files.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| httpd 2.4.57+ | RHEL/Debian baselines. |
| mod_ssl / mod_security | Additional error log lines on WAF module. |

**Not verified in this environment.**

## Where the logs land

| RHEL/Debian | `/var/log/httpd/access_log`, `error_log` paths vary by distro |
| Custom `CustomLog` | Operator-defined | Use `combined` or `json` format |

## Getting it into Splunk

- Splunk_TA_nix monitor or Web Intelligence app patterns.
- `index=web` sourcetype `access_combined` or `apache:access`.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| GET 200 | OK response | Users | Performance | Yes |
| GET 404 | Not found | Scans | Low priority | Common |
| GET 500 | Server error | App fault | Outage | No |
| AH01067 | Worker slot failure | MaxRequestWorkers | Tune MPM | No |
| mod_security deny | WAF block | Attack payload | SOC | No |
| SSL handshake error | TLS failure | Cipher/cert | Cert mgmt | Warning |

## Pitfalls

1. Busy servers need log rotation tuning.
2. Reverse proxy X-Forwarded-For must be in format string.
3. Multiple vhosts share one file unless split.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://httpd.apache.org/docs/current/logs.html | Apache log files | 2.4 | 2026-12-19 | Vendor documentation |
