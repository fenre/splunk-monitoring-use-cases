# GitHub Enterprise audit log

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** DevOps and supply-chain UCs on `github:audit`, repository access, and Actions workflow events.

## What it is

GitHub records organization- and enterprise-level administrative and security events (repo creation, permission changes, secret scanning alerts, Actions runs) in an audit log exportable via the REST API, webhooks, or enterprise log streaming add-ons.

## Versions that matter

| Surface | Why it matters |
|---------|----------------|
| GitHub Enterprise Cloud | Audit log API with enterprise slug; streaming to Splunk via HEC common pattern. |
| GitHub Enterprise Server 3.13+ | On-prem audit log endpoints and syslog forwarder integration. |
| GitHub.com organizations | Org-level audit log (no enterprise) — narrower event set. |

**Not verified in this environment:** enterprise vs org-only tenancy for catalogue customers.

## Where the logs land

| Path | Notes |
|------|-------|
| GitHub API `GET /enterprises/{enterprise}/audit-log` | JSON events with `@timestamp`, `action`, `actor`, `org`, `repo`. |
| Webhook delivery | `organization` webhook for select event types (not full audit parity). |
| GHES syslog (if configured) | Administrator enables `audit_log` streaming to syslog target on appliance. |

No local flat file on developer workstations; collection is always pull or push from GitHub.

## Getting it into Splunk

- **Add-ons:** Splunk Add-on for GitHub (Splunkbase community listings) or custom modular input polling audit API; HEC ingestion from enterprise log streaming.
- **Indexes:** `index=devops` or `index=github` in catalogue examples.
- **Sourcetypes:** `github:audit`, `github:webhook`, `github:actions` depending on input.
- **Fields:** `action`, `actor`, `actor_ip`, `operation_type`, `repo`, `programmatic_access_type`. **Assumption:** catalogue searches match `action` string literals — **not verified** against full GitHub action catalog in this session.

## Important messages and event types

| `action` (examples) | Meaning | Common causes | What to do | Normal? |
|---------------------|---------|---------------|------------|---------|
| `repo.create` | New repository | Product team scaffolding | Baseline; supply-chain UC interest | Yes |
| `repo.destroy` | Repository deleted | Cleanup or incident | Alert; irreversible | Rare |
| `org.update_member` / `team.add_member` | Permission change | Onboarding | Join with HR termination feeds | Yes for HR-driven |
| `business.secret_scanning_alert` | Leaked secret detected | Committed credential | Rotate secret; SOAR playbook | No |
| `repo.access` with `action=repository_access.grant` | Direct access granted | Outsider collaborator | NIS2 supplier monitoring | Context-dependent |
| `workflows.completed` (Actions) | CI pipeline finished | Build/test | DevOps metrics; compromise if unexpected runner | Yes |
| `oauth_application.create` | New GitHub App/OAuth | Integration | Inventory third-party apps | Review |
| `git.push` on default branch | Direct push | Bypassing PR policy | Change control evidence | Policy-dependent |

GitHub documents the full audit log event list in enterprise docs — only a subset appears in catalogue SPL.

## Pitfalls

1. **API rate limits:** Polling large enterprises requires watermark cursors and exponential backoff.
2. **Delayed availability:** Events can lag seconds to minutes; not suitable for sub-second correlation alone.
3. **Actor vs bot:** `github-actions[bot]` automations inflate counts — filter in SPL.
4. **IP address absent on some actions:** Do not require `actor_ip` for all detections.
5. **GHES vs cloud:** Sourcetype schemas differ; test after upgrade.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://docs.github.com/en/enterprise-cloud@latest/admin/monitoring-activity-in-your-enterprise/reviewing-audit-logs-for-your-enterprise | Enterprise audit logs | Current | 2026-12-19 | Vendor documentation |
| https://docs.github.com/en/rest/enterprise-admin/audit-log | Audit log REST API | Current | 2026-12-19 | Vendor documentation |
| https://docs.github.com/en/enterprise-server@latest/admin/monitoring-activity-in-your-enterprise/exploring-user-activity/audit-log-streaming | GHES audit log streaming | Current | 2026-12-19 | Vendor documentation |