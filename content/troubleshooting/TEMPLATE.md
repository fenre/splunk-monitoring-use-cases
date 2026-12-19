# Troubleshooting path template (hand-authored)

Copy to `content/troubleshooting/<id>.json` and fill every field. Validate against `schemas/troubleshooting-path.schema.json`.

Sections:

1. **Symptom** — customer's words.
2. **Impact** — what breaks.
3. **Candidate messages** — message ids from the catalogue.
4. **Discriminating searches** — SPL that tells causes apart.
5. **Steps** — check → change → disruptive; each with workaround or permanent scope and a `sourceRef`.

Fredrik's ten acceptance-case ids were **not** in the project brief; no per-case empty JSON files were added. Add paths when those cases are named.