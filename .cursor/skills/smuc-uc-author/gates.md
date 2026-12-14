# Per-UC acceptance gates (copy-paste)

Run after editing one or more sidecars. Replace `<path>` with the UC JSON path
or pass multiple `--files` entries.

```bash
PYTHONPATH=src python3 -m splunk_uc audit-uc-structure --full --files <path>
PYTHONPATH=src python3 -m splunk_uc audit-content-quality --files <path> --severity fail
PYTHONPATH=src python3 -m splunk_uc audit-template-provenance --files <path> --check --max-any 0
PYTHONPATH=src python3 -m splunk_uc audit-gold-profile-v2 --files <path>
PYTHONPATH=src python3 -m splunk_uc lift-score UC-X.Y.Z
```

After a multi-UC batch:

```bash
PYTHONPATH=src python3 -m splunk_uc audit-spl-hallucinations
PYTHONPATH=src python3 -m splunk_uc audit-spl-references --check
PYTHONPATH=src python3 -m splunk_uc audit-prerequisites --check
make build
```

New / removed IDs:

```bash
PYTHONPATH=src python3 -m splunk_uc generate-id-ledger
PYTHONPATH=src python3 -m splunk_uc generate-id-ledger --check
PYTHONPATH=src python3 -m splunk_uc audit-uc-ids
```
