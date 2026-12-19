# Drain3 coverage procedure (Phase 6)

Run on your own logs. Do not commit raw events.

## Install

```bash
pip install drain3
```

## Mask before clustering

Replace RFC 5737 IPv4, RFC 3849 IPv6, hostnames, and usernames with fixed tokens so templates can be shared safely.

## Example (Fredrik's lab)

```python
from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

config = TemplateMinerConfig()
config.load("drain3.ini")  # optional local mask rules
miner = TemplateMiner(config=config)

for line in open("masked-auth.log", encoding="utf-8"):
    miner.add_log_message(line.rstrip())

for cluster in miner.drain.clusters:
    print(cluster.size, cluster.get_template())
```

Report only **aggregate counts** and **masked templates** in git. If the sample is Ubuntu-only, say so in the report.

## Unmatched templates

For each frequent unmatched template, locate the emitting project (small Debian Code Search lookups, upstream source). Add catalogue messages only with primary `sourceRef` evidence.