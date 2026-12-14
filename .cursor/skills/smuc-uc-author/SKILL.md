---
name: smuc-uc-author
description: >-
  Author or deepen Splunk monitoring use-case JSON sidecars to Gold/Silver
  quality. Use when creating a UC, rewriting a stub, editing
  content/cat-*/UC-*.json, filling detailedImplementation, knownFalsePositives,
  grandmaExplanation, references, or when the user asks for gold-standard
  authoring or editorial review of a use case.
---

# SMUC UC Author

Quality test: could an engineer who never used this product implement the UC
from the page alone?

Calibrate against `content/cat-01-server-compute/UC-1.1.1.json` before writing.

## Workflow

```
Task progress:
- [ ] 1. Read schema + exemplar + sibling UCs in the subcategory
- [ ] 2. Draft/edit sidecar fields (see contract below)
- [ ] 3. Run per-file gates
- [ ] 4. Fix until gates pass
```

### Step 1 — Context

```bash
# Structure + gold depth for one file
PYTHONPATH=src python3 -m splunk_uc audit-uc-structure --full --files content/cat-NN-…/UC-X.Y.Z.json
PYTHONPATH=src python3 -m splunk_uc audit-gold-profile-v2 --files content/cat-NN-…/UC-X.Y.Z.json
PYTHONPATH=src python3 -m splunk_uc lift-score UC-X.Y.Z
```

Read siblings for uniqueness (grandma openers, KFP tokens, SPL surface).

### Step 2 — Field contract

**Required (platform default):** `id`, `title`, `criticality`, `difficulty`,
`monitoringType`, `value`, `app`, `dataSources`, `spl`, `implementation`,
`visualization`, `cimModels`, `grandmaExplanation`.

Non-platform product → set `products` + `productArtifacts`; required fields come
from `data/splunk-products.json` (ADR-0017).

| Field | Bar |
|---|---|
| `description` | ≥80 chars — **what** is measured / detected |
| `value` | ≥80 chars — **why** it matters; distinct from description |
| `dataSources` | ≥80 chars — TA/input, sourcetype, key fields, Splunkbase id |
| `app` | Named TA/app + Splunkbase id + min version |
| `spl` | Real fields only; no placeholders; plain text (no fences) |
| `cimSpl` | When a CIM model applies — `tstats summariesonly=t` variant |
| `detailedImplementation` | 5-step structure; Silver ≥500 / Gold-v2 ≥1500 chars; product-specific |
| `knownFalsePositives` | ≥4 **named** scenarios + how to distinguish + suppression |
| `references` | ≥4 primary sources with `retrieved` dates |
| `controlTest` | Concrete positive + negative scenarios |
| `evidence` / `exclusions` | Specific; honest scope |
| `grandmaExplanation` | 20–400 chars, "we" voice, no Splunk/SPL/CIM/MITRE/clause jargon |

**5-step `detailedImplementation`:** Prerequisites → Configure data collection →
Create the search and alert → Validate → Operationalize & Troubleshoot.

Prefer product-specific names (modular input stanza, API path, poll interval,
expected volume, field list). Padless "install the TA" fails review.

### Step 3 — Per-file gates

```bash
PYTHONPATH=src python3 -m splunk_uc audit-uc-structure --full --files <path>
PYTHONPATH=src python3 -m splunk_uc audit-content-quality --files <path> --severity fail
PYTHONPATH=src python3 -m splunk_uc audit-template-provenance --files <path> --check --max-any 0
PYTHONPATH=src python3 -m splunk_uc audit-gold-profile-v2 --files <path>
```

Corpus checks after a batch: `audit-spl-hallucinations`, `audit-spl-references --check`.

Missing grandma → `PYTHONPATH=src python3 -m splunk_uc generate-grandma-explanations`
(polish by hand; never invent jargon).

### Step 4 — Status honesty

- `status: verified` only with real SME sign-off — not for docs-only review
- Docs review may set `lastReviewed` + `reviewer`
- Never claim runtime validation that was not performed

## Firewall (when lifting existing UCs)

If the task is a depth lift (not a new UC / SPL rewrite), prefer `smuc-lift`:
do **not** change `spl`, `cimSpl`, `id`, `title`, classification, or `compliance[]`.

## New UC IDs

1. Pick next free `Z` in subcategory `X.Y` (strictly increasing; gaps OK globally)
2. File: `content/cat-NN-…/UC-X.Y.Z.json` with `"id": "X.Y.Z"`
3. After add/remove: `PYTHONPATH=src python3 -m splunk_uc generate-id-ledger`

## Deeper docs

- `docs/gold-standard-template.md`
- `docs/gold-standard-authoring-playbook.md` (esp. compliance)
- `docs/use-case-fields.md`
- `docs/content-editorial-review-standard.md`
- `docs/grandma-explanations.md`
