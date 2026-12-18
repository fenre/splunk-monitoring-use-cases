# NIS2 Splunk monitoring methodology

This methodology defines the best practical Splunk-based NIS2 monitoring and evidence framework implemented in this repository. It is designed for engineering, security operations, GRC, and audit-readiness work. It does **not** certify legal compliance and does not replace counsel, national competent-authority guidance, or regulator decisions.

## Source hierarchy

1. EUR-Lex NIS2 Directive and Commission Implementing Regulation 2024/2690.
2. ENISA implementation guidance and European Commission material.
3. Member-state guidance and national transposition deltas (optional overlays only — see international all-or-nothing rule in the [2026-12 audit findings](research/nis2-uc-audit-findings-2026-12.md)).
4. Industry commentary only for engineering patterns, never as the first source for a compliance claim.

Machine-readable source metadata lives in `data/nis2-source-map.json`; the no-gap matrix lives in `data/per-regulation/nis2-coverage-expansion.json`.

**IR (EU) 2024/2690** technical measures and significance thresholds bind the digital entity types listed in that act. For other Annex I/II sectors, treat IR Annex mappings as **reference-only engineering patterns**, not universal hard law. Art.23 reporting clocks for catalogue UCs follow [`docs/research/nis2-art23-clock-contract.md`](research/nis2-art23-clock-contract.md).

## Coverage and assurance taxonomy

- `direct`: Splunk can directly produce operational evidence from events or workflow data.
- `partial`: Splunk proves a meaningful part of the obligation, but policy/process completion remains outside Splunk.
- `contributing`: Splunk provides context or supporting records, not the primary control.
- `not-monitorable`: the obligation is legal, state, authority, or regulator-side. Splunk tracks references, tasks, and evidence boundaries only.

No UC may claim `full` assurance unless the data source and SPL genuinely prove the whole monitorable obligation. Governance and legal-process items default to `partial` or `contributing` unless the workflow source of record is integrated.

## Evidence-first design

Every NIS2 row and UC must name a concrete evidence artifact: saved search, dashboard, lookup, alert history, SOAR run log, ITSM/GRC task, signed export, or evidence-pack section. Evidence should be retained in a restricted evidence repository or `index=audit_evidence`, with source hashes or signatures where available.

Operational evidence should prefer machine-verifiable records over screenshots: saved-search results, lookup snapshots, alert history, SOAR run logs, ITSM/GRC ticket history, signed exports, and immutable evidence-index records. Screenshots can support a review narrative, but they are not the primary evidence standard.

## Testability

High-value UCs include positive and negative control-test scenarios and fixture references under `sample-data/`. The no-gap audit is `python3 -m splunk_uc audit-nis2-no-gap` and fails when matrix rows or NIS2 UC compliance entries lose source traceability, evidence artifacts, owners, assurance rationale, or official source URLs.

Self-validation evidence is tracked in `docs/nis2-self-validation.md`. The deep coverage overview is exposed inside the canonical compliance story page at `compliance-story.html?reg=nis2` (rendered from `api/v1/compliance/story/nis2.json`); it summarises source coverage, assurance limits, review confidence, control-family rollups, and legal-boundary rows for the repository compliance section.

## Privacy and minimisation

HR, training, access, customer notification, incident, supplier, and background-check evidence can contain personal data. Ingest only fields needed to prove the control; prefer lookup keys, salted identifiers, retention class, status, and timestamp fields over unnecessary free text. Use Splunk Edge Processor or ingest-time transforms where redaction is required.

## Maintenance process

Review this model quarterly and after: new Commission implementing acts, ENISA guidance updates, national transposition changes, material Splunk product changes, major incidents, or external audit findings. Update `data/nis2-source-map.json`, the matrix, affected UCs, generated evidence packs, compliance reports, and web story payloads together.

## No-overclaiming policy

This repository may describe the result as a best-in-class Splunk-based NIS2 monitoring and evidence framework. It must not say that Splunk or this catalogue guarantees legal compliance, certification, regulator acceptance, or national-law applicability. Rows that require legal or competent-authority interpretation must keep `reviewConfidence=requires-legal-review` and an explicit Splunk boundary statement.

## Reviewer workflow

1. Start with `data/nis2-source-map.json` and `docs/research/nis2-source-map.md` to verify the authority hierarchy and retrieval dates.
2. Review `data/per-regulation/nis2-coverage-expansion.json` for every obligation, coverage type, assurance target, owner, evidence artifact, and legal boundary.
3. Open `compliance-story.html?reg=nis2` (or fetch `api/v1/compliance/story/nis2.json`) to inspect repository UC coverage, matrix summaries, source-authority rollups, and legal-boundary rows in the same surface used for every other regulation.
4. Use `sample-data/uc-22.2.*-fixture.json` with the control-test scenarios in each UC to validate representative positive and negative outcomes.
5. Re-run the validation commands in `docs/nis2-self-validation.md` after any matrix, UC, generator, or source-map change.

## Key NIS2 use cases in this catalog

The following use cases implement the core NIS2 monitoring obligations covered by this methodology:

- UC-22.2.1 — NIS2 Art.23(4)(a): 24-Hour Early-Warning Notification Readiness
- UC-22.2.2 — NIS2 Art.21(2)(d): supply-chain / privileged-session evidence surface (clause under remap review — see [audit findings](research/nis2-uc-audit-findings-2026-12.md), and the [Art.23 clock contract](research/nis2-art23-clock-contract.md))
- UC-22.2.3 — NIS2 Art.21(2)(e): vulnerability / patch handling evidence surface
- UC-22.2.7 — Title Art.23(4)(b) 72-Hour Incident Notification (sidecar clause corrected in P0)

See also the [Evidence Pack — NIS2](evidence-packs/nis2.md), the [NIS2 Maturity Benchmark](nis2-maturity-benchmark.md), the [NIS2 UC audit findings (2026-12)](research/nis2-uc-audit-findings-2026-12.md), and the [Art.23 clock contract](research/nis2-art23-clock-contract.md), and the [Compliance & Business Analytics Domain Guide](guides/compliance-business.md) for broader regulatory context.
