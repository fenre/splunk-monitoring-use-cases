# Troubleshooting paths

Hand-authored **paths**: symptom → candidate messages → discriminating searches
→ ordered steps (check → change → disruptive).

## Layout

```
content/troubleshooting/<id>.json
```

`id` is stable kebab-case and matches the file name.

## Schema

[`schemas/troubleshooting-path.schema.json`](../../schemas/troubleshooting-path.schema.json)

Phase 0 does not add path JSON until maintainers author acceptance cases (Phase 7+).
See [ADR-0018](../../docs/adr/0018-troubleshooting-message-layer.md).