# NIS2 Art.23 clock contract (catalogue)

> Not legal advice. Operational contract for Splunk evidence searches in this catalogue.

## Legal anchors (Directive (EU) 2022/2555)

- Clocks for Art.23(4)(a)/(b) run from **becoming aware** of a **significant** incident (Art.23(3)).
- **(4)(a)** early warning: without undue delay and within **24 hours** of awareness.
- **(4)(b)** incident notification: without undue delay and within **72 hours** of awareness (**24 hours** for trust service providers).
- **(4)(d)** final report: not later than **one month after** the (4)(b) notification (not after detection).
- **(4)(c)** intermediate reports: on CSIRT/competent-authority **request**.
- **(4)(e)** progress report when the incident is still ongoing at final-report time.

## Lookups operators must maintain

| Lookup | Keys / fields | Purpose |
|---|---|---|
| `nis2_incident_awareness.csv` | `event_id`, `awareness_ts` (epoch), `is_trust_service` (`true`/`false`) | Legal awareness timestamp and trust-service flag |
| `nis2_significant_incident_thresholds.csv` | `rule_name` → `nis2_significant`, `nis2_tier` | Operator pre-map of correlation rules to significance posture (`yes`/`no`/`unclassified`) |
| `nis2_exception_register.csv` | `rule_name`, `exception_valid_until` | Time-bound engineering suppressions only — **not** a CSIRT legal extension |

## SPL convention

Flagship UCs (`UC-22.2.1`, `UC-22.2.7`, `UC-22.2.8`, `UC-22.2.33`) coalesce `awareness_ts` and emit `clock_basis`:

- `awareness_ts` — from the awareness lookup
- `proxy_notable_time` — fallback to notable `_time` when awareness is missing (engineering debt, not a filing determination)

Final-report UC `UC-22.2.8` ages from `notification_filed_time` (stage=`72h_notification` artefact), not from detection.

## Anti-patterns (do not reintroduce)

- Equating ES `urgency` with Art.23(3) significance
- Aging (4)(d) from detection/`_time`
- Inventing a general CSIRT “deadline extension”
- Equating DORA RTS clocks with Art.23(4) (see NIS2 Art.4)

Related: [NIS2 UC audit findings (2026-12)](nis2-uc-audit-findings-2026-12.md).
