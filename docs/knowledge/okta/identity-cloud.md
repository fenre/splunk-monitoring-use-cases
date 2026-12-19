# Okta Identity Cloud system log

**Status:** partial  
**Missing:** This page was not verified against full primary documentation in this pass (vendor message text, current add-on ingest behaviour, and field names read end-to-end). Do not treat catalogue SPL or sourcetype examples here as validated.

**Catalogue tie-in:** IAM and NIS2 UCs on `okta:systemlog`, `OktaIM2:log`, `index=auth`, failed MFA and terminated-user login correlation.

## What it is

Okta Identity Cloud emits a canonical System Log (JSON) for authentication, lifecycle, application access, and policy changes. Splunk ingests via Okta IM2, HEC, or Splunk Add-on for Okta Identity Cloud modular inputs.

## Versions that matter

| Component | Why it matters |
|-----------|----------------|
| Okta Workforce Identity | Standard `eventType` catalog for `user.session.start`, `user.authentication.auth_via_mfa`. |
| Okta Identity Engine (CIAM) | Additional `target` array shapes for custom authenticators. |
| Okta IM2 Cloud-to-cloud | Legacy sourcetype `OktaIM2:log` still in catalogue UCs alongside `okta:systemlog`. |

**Not verified in this environment:** IM2 vs native Okta TA deployment ratio among catalogue readers.

## Where the logs land

| Source | Notes |
|--------|-------|
| Okta System Log API | Paginated JSON at `/api/v1/logs` with `since` cursor. |
| Okta IM2 for Splunk | Pushes to Splunk HEC endpoint configured in Okta admin. |
| Real-time streaming (SSE preview features) | Optional; not assumed in catalogue. |

No on-prem log file; always API or push stream.

## Getting it into Splunk

- **Add-on:** Splunk Add-on for Okta Identity Cloud (Splunkbase 6553); Okta IM2 (managed integration).
- **Indexes:** `index=auth` or `index=okta`.
- **Sourcetypes:** `okta:systemlog`, `OktaIM2:log`, occasional `okta:log` in older UCs — include all in diagnostics until normalized.
- **Fields:** `eventType`, `outcome.result`, `actor.alternateId`, `client.ipAddress`, `target{}.id`, `authenticationContext.credentialType`. **Assumption:** TA flattens nested JSON — **not verified** without local add-on.

## Important messages and event types

| `eventType` | Meaning | Common causes | What to do | Normal? |
|-------------|---------|---------------|------------|---------|
| `user.session.start` | Session established | Successful login | Baseline per user and geo | Yes |
| `user.authentication.auth_via_mfa` | MFA challenge | Step-up or primary MFA | Failed MFA aggregates in UC-22.2.52 | Yes |
| `user.authentication.verify` with `outcome.result=FAILURE` | MFA or password verify failed | Wrong OTP, phishing | Lockout policies | No at volume |
| `user.lifecycle.deactivate` | Account deactivated | HR offboarding | Should stop subsequent `session.start` | Yes after term |
| `application.user_membership.add` | App entitlement granted | Onboarding automation | Join with PAM and SaaS UCs | Yes |
| `policy.update` | Sign-on policy changed | Admin change | Change control | Rare |
| `security.threat.detected` | Okta ThreatInsight | Suspicious IP | Correlate with firewall logs | No |
| `system.api_token.create` | API token minted | Service account | Inventory tokens | Review |
| `user.account.report_suspicious_activity` | User-reported phish | User education signal | SOC triage | Context-dependent |

## Pitfalls

1. **Sourcetype split:** Mixing `OktaIM2:log` and `okta:systemlog` breaks dashboards unless coalesced.
2. **Pagination gaps:** API polling without durable cursor loses events during outages.
3. **Target array cardinality:** `mvexpand target{}.id` required for some HR join searches (catalogue pattern).
4. **Clock skew:** Okta timestamps are UTC; ensure Splunk `_time` uses published `published` field.
5. **Rate limits:** Burst during SSO incidents can throttle API collector.

## Sources

| URL | Title | Version/date | Read | Kind |
|-----|-------|--------------|------|------|
| https://developer.okta.com/docs/reference/api/system-log/ | System Log API | Current | 2026-12-19 | Vendor documentation |
| https://developer.okta.com/docs/reference/api/event-types/ | Okta event types catalog | Current | 2026-12-19 | Vendor documentation |
| https://splunkbase.splunk.com/app/6553 | Splunk Add-on for Okta Identity Cloud | Splunkbase listing | 2026-12-19 | Vendor documentation |