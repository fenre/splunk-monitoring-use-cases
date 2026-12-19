# nginx HTTP access and error logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Web tier UCs on `nginx:plus:access`, `nginx:access`, reverse proxy WAF adjacency.

## What it is

nginx and NGINX Plus write request access lines and error diagnostics to configurable log files consumed by Splunk forwarders.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| nginx OSS 1.24+ | Mainline/stable; combined log format default. |
| NGINX Plus R33+ | Extended JSON access log and key-value stores. |

**Not verified in this environment.**

## Where the logs land

| Linux packages | `/var/log/nginx/access.log`, `error.log` | Default Debian/RHEL layouts |
| Custom `access_log` | Operator-defined path | JSON `escape=json` in Plus |

## Getting it into Splunk

- Splunk Add-on for nginx (community) or TA-nix file monitor.
- `index=web` sourcetype `nginx:access`, `nginx:error`.
- Use `combined` or `json` format — do not rely on add-on regex copied here.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| HTTP 200 access line | Successful request | Normal traffic | Performance baseline | Yes |
| HTTP 404 | Missing resource | Broken link or scan | Low priority unless spike | Common |
| HTTP 502/504 | Upstream failure | App pool down | Correlate with app logs | No |
| `[error] connect() failed` | Upstream unreachable | Network or socket limit | Check `worker_connections` | No |
| `SSL_do_handshake() failed` | TLS mismatch | Old client cipher | Cert/cipher audit | Warning |
| Rate limit exceeded (Plus) | DoS mitigation | Attack or flash crowd | Tune `limit_req` | Context-dependent |

## Pitfalls

1. Log rotation with `copytruncate` duplicates partial lines in Splunk.
2. Multiple vhosts need `host` field or separate sourcetype.
3. Behind CDN, real client IP requires `real_ip` module.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://nginx.org/en/docs/http/ngx_http_log_module.html | ngx_http_log_module | Current | 2026-12-19 | Vendor documentation |
| https://docs.nginx.com/nginx/admin-guide/monitoring/logging/ | NGINX logging guide | Current | 2026-12-19 | Vendor documentation |
