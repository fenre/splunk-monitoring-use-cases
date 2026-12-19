# HashiCorp Vault audit and operational logs

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** Secrets-management and DevOps UCs referencing Vault audit devices, `hashicorp:vault:audit`, and cloud KMS adjacency.

## What it is

HashiCorp Vault is a secrets and encryption broker. Every API call can be recorded to audit devices (file, syslog, socket) as JSON lines describing authentication, policy decisions, and secret access without printing secret values.

## Versions that matter

| Version | Why it matters |
|---------|----------------|
| Vault 1.15 LTS | Enterprise support boundary; audit log schema includes `type`, `auth`, `request`, `response` objects. |
| Vault 1.16–1.18 | LDAP/OIDC auth refinements; `response mount_type` on more operations. |
| HCP Vault Dedicated | Audit streaming to customer-owned sink; not file-on-disk. |

**Not verified in this environment:** cluster edition (OSS vs Enterprise) on customer estates.

## Where the logs land

| Audit device | Location | Notes |
|--------------|----------|-------|
| File device | Path configured in `vault audit enable file file_path=...` | Often `/var/log/vault/audit.log` on Linux appliances. |
| Syslog device | Local syslog or remote collector | JSON payload in message body; facility chosen at enable time. |
| Socket device | Unix domain socket consumed by agent | Common with sidecar forwarders. |

Operational service logs (not audit) use `journalctl -u vault` or `/var/log/vault/vault.log` depending on packaging.

## Getting it into Splunk

- **Add-ons:** Community and vendor HEC/syslog patterns; catalogue references custom sourcetypes `hashicorp:vault:audit`. Splunk Connect for Syslog for syslog device.
- **Indexes:** `index=secrets` or `index=devops` (customer choice); some UCs use `index=hashicorp`.
- **Sourcetypes:** `hashicorp:vault:audit` (JSON), occasionally `vault:audit` in older content — normalize at ingest.
- **Fields:** `type` (`request`/`response`), `auth.display_name`, `request.operation`, `request.path`, `error`, `remote_address`. **Assumption:** JSON automatic extraction when `INDEXED_EXTRACTIONS` or TA sets KV — **not verified** without local TA.

## Important messages and event types

| Signal | Meaning | Common causes | What to do | Normal? |
|--------|---------|---------------|------------|---------|
| `request.operation=read` on `secret/*` | Secret material accessed | Application or operator retrieve | Baseline per `auth.display_name` and path | Yes for apps |
| `request.operation=login` failure | Authentication rejected | Wrong token, expired AppRole | Brute-force pattern on `remote_address` | No at volume |
| `request.operation=create` on `sys/policies/acl` | Policy change | Admin Terraform or UI | Change control; high privilege | Rare, audited |
| `request.operation=seal` / `unseal` | Cluster seal state changed | DR test, compromise response | Immediate paging | No |
| `response.status=403` | Permission denied | Wrong policy, path typo | Often developer noise; trend for enumeration | Context-dependent |
| `request.operation=renew` bursts | Lease renewal storm | Misconfigured TTL | Capacity; not always security issue | Warning |
| `audit log request failure` in service log | Audit back-pressure | Full disk, syslog down | Vault can become sealed — vendor docs warn audit fail-closed modes | No |
| HSM/PKCS#11 errors in operational log | Crypto backend fault | HSM connectivity | DR runbook | No |

## Pitfalls

1. **Audit vs service log:** Only audit devices carry per-request ACL decisions; do not point compliance searches at `vault.log` alone.
2. **Double JSON:** Syslog wrapping can nest JSON; sourcetype should use `json_no_timestamp` or TA parsing.
3. **High volume:** Health check and `renew` traffic dwarfs human access — filter `request.path` prefixes in searches.
4. **PII in paths:** Some teams embed usernames in secret paths; restrict index ACLs.
5. **Raft snapshots:** Snapshot files are not audit logs; separate backup monitoring.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://developer.hashicorp.com/vault/docs/audit | Vault audit devices | Current | 2026-12-19 | Vendor documentation |
| https://developer.hashicorp.com/vault/docs/concepts/audit | Audit concepts | Current | 2026-12-19 | Vendor documentation |
| https://developer.hashicorp.com/vault/docs/configuration/telemetry | Telemetry (operational metrics) | Current | 2026-12-19 | Vendor documentation |