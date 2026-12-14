---
name: smuc-lift
description: >-
  Run the content-quality lift loop: score gaps, emit prompts, apply
  firewalled diffs via lift-validate, batch worst-N UCs by category. Use when
  lifting UC depth, raising Gold/Silver tiers, running lift-score lift-prompt
  lift-validate lift-batch, or improving description value dataSources
  detailedImplementation knownFalsePositives without changing SPL.
---

# SMUC Lift Loop

AI-assisted, human-supervised depth lift against the gold-profile rubric.
Touches curated prose only — SPL / compliance / identity are firewalled.

Spec: `docs/superpowers/specs/2026-05-17-content-quality-lift-loop-design.md`

## Orchestration (one UC)

```
Task progress:
- [ ] 1. lift-score → gap report
- [ ] 2. lift-prompt → deterministic AI prompt
- [ ] 3. Author a JSON diff (allow-listed fields only)
- [ ] 4. lift-validate --diff <path> → apply or refuse
- [ ] 5. One commit per UC (only when user asks to commit)
```

```bash
PYTHONPATH=src python3 -m splunk_uc lift-score UC-X.Y.Z
PYTHONPATH=src python3 -m splunk_uc lift-prompt UC-X.Y.Z
# write /tmp/lift-UC-X.Y.Z.diff.json from the prompt output
PYTHONPATH=src python3 -m splunk_uc lift-validate UC-X.Y.Z --diff /tmp/lift-UC-X.Y.Z.diff.json
```

Optional: `lift-validate … --strict` for catalogue-wide audits after apply.

## Batch

```bash
PYTHONPATH=src python3 -m splunk_uc lift-batch --category cat-NN
# iterate the emitted manifest; one UC at a time
```

## Allow-list (touch)

`description`, `value`, `dataSources`, `detailedImplementation`,
`knownFalsePositives`, `references`, `controlTest`, `evidence`, `exclusions`,
`visualization`, `equipmentModels`, narrow `mitreAttack` / `app` appends.

## Firewall (never touch)

`spl`, `cimSpl`, `id`, `title`, category folder, `monitoringType`,
`splunkPillar`, `criticality`, `difficulty`, `compliance[]`, fixtures /
`assurance`, `grandmaExplanation` (use the dedicated generator).

## Validation contract

`lift-validate` enforces identity match, allow-list, firewall, per-field schema,
score **strictly increased**. On failure: fix the diff; do not force-apply.

## Subagent boundary

Lift orchestration may dispatch subagents for prose diffs, then validate via
CLI. Do not open `subagent-authored` PRs that commit UC sidecars unless the
maintainer is applying validated diffs (see `docs/subagent-firewall.md`).
