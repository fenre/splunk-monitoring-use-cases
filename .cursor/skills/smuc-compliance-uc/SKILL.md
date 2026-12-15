---
name: smuc-compliance-uc
description: >-
  Author regulatory and compliance use cases (cat-22 and compliance[]
  mappings): evidence artefacts, exclusions, clause coverage, domain packs,
  NIS2/DORA/GDPR overlays. Use when editing compliance UCs, mapping regulations,
  filling evidence/exclusions/controlTest for auditors, or working on
  cat-22-regulatory-compliance.
---

# SMUC Compliance UC

Overlay on top of `smuc-uc-author`. Evidence is the deliverable — not a
side-effect. Playbook: `docs/gold-standard-authoring-playbook.md`.

## Extra bar vs operational UCs

1. **Evidence** — name the saved search, dashboard panel, archived export an
   auditor can retrieve (`evidence`, per-clause `evidenceArtifact`)
2. **Authoritative sources** — directive + implementing reg + ENISA/vendor +
   national transposition where relevant (≥4 `references`)
3. **Honest scope** — `exclusions` mandatory and specific (legal interpretation,
   regulator filing, board approval are out)

## Domain packs

Shared facts live in `data/{regulation}-domain-packs.json` (e.g.
`data/nis2-domain-packs.json`). Reuse TA/index/fields/KFP/troubleshooting from
the pack — do not invent parallel strings per UC.

## Compliance field hygiene

- `compliance[].regulation` must match `data/regulations.json` (id / shortName /
  aliases) — `audit-regulation-alignment`
- Clause coverage: `audit-compliance-mappings`, `audit-compliance-gaps`
- NIS2 no-gap matrix: `audit-nis2-no-gap`
- Never invent clause numbers in `grandmaExplanation`

## Classification

- Include `Compliance` in `monitoringType` plus Security / Audit / Governance
- Set `controlFamily` to the most specific schema enum
- `wave` + `prerequisiteUseCases` must be coherent

## Lift firewall note

The lift loop **firewalls `compliance[]`**. Regulatory mapping changes are
maintainer-authored, never lift-batch side effects.

## Gates

```bash
PYTHONPATH=src python3 -m splunk_uc audit-gold-profile-v2 --files <path>
PYTHONPATH=src python3 -m splunk_uc audit-regulation-alignment
PYTHONPATH=src python3 -m splunk_uc audit-compliance-mappings
# when touching NIS2:
PYTHONPATH=src python3 -m splunk_uc audit-nis2-no-gap
```
