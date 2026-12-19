# Messages (troubleshooting layer)

One JSON file per **message**: a single log line or format from one program,
with match rules, sourced narrative, Splunk mappings, and verification-ladder
evidence.

## Layout

```
content/messages/<domain>/<component>/<id>.json
```

| Segment | Example | Meaning |
|---|---|---|
| `domain` | `linux` | Technology domain (Linux first; Meraki later). |
| `component` | `openssh` | Emitting component; matches `source.component` in the schema. |
| `id` | `failed-password-invalid-user` | Stable kebab-case id; same as the file name. |

## Schema

[`schemas/message.schema.json`](../../schemas/message.schema.json)

Phase 0 does not add message JSON here until Phase 1+ authoring passes honesty
gates. See [ADR-0018](../../docs/adr/0018-troubleshooting-message-layer.md).