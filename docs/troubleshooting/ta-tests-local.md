# Local TA tests (Phase 3)

GitHub Actions cannot download Splunkbase add-ons. Run these steps on a machine with Docker.

## Prerequisites

- Docker with at least 8 GB RAM for Splunk.
- Splunk Add-on for Unix and Linux (`.tgz`) in `external/` (git-ignored). Do not commit the file.
- A password file outside the repository, for example `~/.config/splunk-lab/password.env` containing `SPLUNK_PASSWORD=...`.

## pytest-splunk-addon without vendored CIM models

This repository does **not** ship Splunk PSA CIM model JSON. Use field and tag checks with your own SPL, as documented in [pytest-splunk-addon `docs/cim_tests.md`](https://github.com/splunk/pytest-splunk-addon/blob/main/docs/cim_tests.md). Do not install `splunk-cim-models` from public PyPI for open-catalogue work unless you have an approved internal source.

## docker-splunk sketch

```bash
export SPLUNK_START_ARGS='--accept-license'
export SPLUNK_APPS_URL='file:///mnt/addons/Splunk_TA_nix.tgz'
docker run --rm -p 8000:8000 -p 8089:8089 \
  -v "$PWD/external:/mnt/addons:ro" \
  --env-file ~/.config/splunk-lab/password.env \
  splunk/splunk:latest
```

Record results under `reports/ta-tests/<addon>-<version>.json`. Set message `verificationRung` to `ta-tested` only when a committed report proves sourcetype, fields, eventtypes, tags, and data models for that distribution family.

## What this VM did not run

The overnight build agent had no Docker and no `external/` add-on. No `ta-tested` claims were added.