# CI Architecture

> Maintainer reference for the GitHub Actions workflow tree. The
> [Workflow inventory](#workflow-inventory) section below is the
> single-page list of every workflow and its trigger; the rest of the
> document is per-workflow detail.

## TL;DR

| Workflow                | Purpose                                            | Wall-clock | Trigger                |
|-------------------------|----------------------------------------------------|-----------:|------------------------|
| [`ci.yml`](#ciyml-parallel-jobs)        | One catalog build, content checks, Pages deploy. | ~5 min | PR + push to `main` |
| [`release.yml`](#release-yml)          | Tag-driven release: GitHub Release from CHANGELOG.  | ~10 min    | tag `v*.*.*`           |
| [`security.yml`](#security-yml)        | Secret scan, dependency review, CodeQL, SARIF.     | ~30 sec to ~8 min | PR + push + weekly + manual |
| [`weekly.yml`](#weeklyyml)            | Link check, change-watch, Lighthouse, Splunkbase sync. | ~15 min | weekly cron + manual |
| [`build-reproducibility.yml`](#build-reproducibility-yml) | Two `--reproducible` builds → byte-identical assert.   | ~3 min     | nightly cron + build-PRs |

**Composite actions** live under `.github/actions/`:

| Composite                          | Pins / behaviour                              |
|------------------------------------|-----------------------------------------------|
| [`setup-python/action.yml`](#composite-setup-python) | `actions/setup-python@<sha>` + optional `pip install -r requirements-ci.txt` + optional `pip install -e .[<extras>]`. |
| [`setup-node/action.yml`](#composite-setup-node)     | `actions/setup-node@<sha>` + optional `npm ci --no-audit --no-fund`. |

## Why composite actions?

Before §P2 (May 2026), every workflow that needed Python or Node had its
own pinned `actions/setup-python@<sha>` / `actions/setup-node@<sha>`
line. That meant 11 setup-python pin sites and 1 setup-node pin site
across 9 workflows — every Renovate bump fanned out across the tree
and the comment-drift class of bug (someone bumps the SHA without
updating the `# vX.Y.Z` comment) silently grew.

Every workflow under `.github/workflows/*.yml` consumes
`./.github/actions/setup-python` (and `./.github/actions/setup-node` where
applicable).

The composite actions reduce that to **two** pin sites. Centralisation:

- Makes Renovate / Dependabot bumps a one-file change.
- Surfaces upstream advisories early — bumping a SHA in one place
  triggers the audit once, not eleven times.
- Makes [`python3 -m splunk_uc audit-action-pins`](../src/splunk_uc/audits/action_pins.py)'s job
  smaller — it now walks both `.github/workflows/*.yml` *and*
  `.github/actions/*/action.yml` and the surface area is smaller.

## Pinning policy

Every third-party GitHub Action is pinned to a 40-character commit
SHA, with a trailing `# vX.Y.Z` comment that names the upstream tag.
Tag-only references (e.g. `@v4`) are forbidden because:

- Tags can be force-pushed by upstream (or by an attacker who
  compromises the upstream maintainer's account); SHAs cannot.
- Renovate / Dependabot only see SHAs as content-addressable, which
  means they can only bump a pin when the upstream releases a new
  version (rather than silently inheriting a force-push).

The audit at [`python3 -m splunk_uc audit-action-pins`](../src/splunk_uc/audits/action_pins.py)
(tests in `tests/scripts/test_audit_action_pins.py`)
enforces both the SHA-pinning and the SHA↔tag-comment integrity.
[Three classes of attack](../SECURITY.md) are caught:

1. **Comment drift** — someone bumped the comment without re-pinning.
2. **Tag-then-force-push** — upstream re-pointed the tag at malicious
   code; our pinned SHA still resolves the original safe code, but
   the audit warns when our comment claims a version that no longer
   matches the SHA at upstream.
3. **Typo / homoglyph SHA** — a copy-paste error or deliberate
   homoglyph attack that points at a backdoored fork. Rejected
   because the SHA won't resolve via GitHub's git API.

The audit runs in the `lint` job (~5 minutes from PR open).

## Workflow inventory

The merge gate is `ci.yml`. It builds the catalog once and deploys
Pages from that artifact. The scheduled maintenance probes share one
weekly workflow.

| Workflow | Purpose | Trigger | Writes to repo? |
| --- | --- | --- | --- |
| [`ci.yml`](../.github/workflows/ci.yml) | Merge gate and Pages deploy. One `build` job; `lint`, `unit-tests`, `audits-content`, `audits-build`, `frontend` (the last two reuse its artifact); `deploy` on `main` | `pull_request` and `push` to `main` | No (Pages only) |
| [`weekly.yml`](../.github/workflows/weekly.yml) | Link check, regulatory change-watch, Lighthouse, Splunkbase app status and catalog sync; a `report` job keeps one `weekly-maintenance` issue | Monday 06:00 UTC, `workflow_dispatch` | Commit (change-watch ledger), PR (Splunkbase catalog), issue |
| [`security.yml`](../.github/workflows/security.yml) | gitleaks, dependency review (PRs), CodeQL, SARIF upload | push and PR to `main`; weekly crons; `workflow_dispatch` | No |
| [`build-reproducibility.yml`](../.github/workflows/build-reproducibility.yml) | Two `--reproducible` builds must give the same `dist/integrity.json` | nightly 03:00 UTC, build-pipeline PRs, `workflow_dispatch` | No |
| [`release.yml`](../.github/workflows/release.yml) | Publish a GitHub Release with the version's CHANGELOG section | `v*.*.*` tag, `workflow_dispatch` | No (Release) |

### Cadence

```
Mon 04:30 UTC   security.yml (SARIF)
Mon 06:00 UTC   weekly.yml (all maintenance jobs, one tracking issue)
Mon 06:17 UTC   security.yml (CodeQL)
Tue 03:42 UTC   security.yml (gitleaks; also on every PR and push)
Daily 03:00 UTC build-reproducibility.yml
Per PR / push   ci.yml, security.yml (gitleaks, dependency review)
Per tag         release.yml
```

All workflows run on `ubuntu-latest`, use the two composite setup
actions for toolchain provisioning, and pin every third-party action
to a 40-character SHA. The pin map is enforced by
`python3 -m splunk_uc audit-action-pins` (no separate inventory doc —
the audit is the source of truth).

## ci.yml (parallel jobs)

The merge gate. `lint`, `unit-tests` and `audits-content` start
immediately. `audits-build` and `frontend` wait for the `build` job and
download its `dist/` and `api/v1/` artifact instead of building the
catalog again. Deploy waits only for `build`.

**The gates live in one list,** `GATES` in
[`src/splunk_uc/gates.py`](../src/splunk_uc/gates.py), grouped by job.
Each job runs its group in one step:

| Job | Step | Group |
|---|---|---|
| `lint` | Lint gates | `lint`: action pins, CLI smoke, `mypy --strict`, docs-map JS syntax, version consistency |
| `audits-content` | Content gates | `content`: UC IDs and structure, SPL checks, Splunkbase, equipment and Cisco tags, generated sidecar fields, starter packs, MITRE, CIM, compliance mappings |
| `audits-build` | Build gates | `build`: catalog schema, non-technical view, tests over the built catalog, story-layer smoke tests, Splunk Cloud compatibility, version matrix |
| `frontend` | Frontend gates | `frontend`: non-technical view syntax, scorecard tests, ATT&CK simulation, OSCAL round trip, accessibility |

`python -m splunk_uc run-gates --list` prints every gate.
`run-gates <group>` runs a group's gates in parallel, one per CPU. Every
gate runs even when another fails, each gate's log is a collapsible group
in the job log (printed in list order), and the step fails at the end with
the list of gates that failed. `make audit` runs `lint` and `content`;
`make ci` runs `make build`, the unit tests and all four groups.

`unit-tests` runs `pytest tests/build/ tests/scripts/ tests/splunk_uc/
-n auto` on fixtures (also `make test`).

**When a gate fails:** read its group in the job log, then run the
gate's command locally (`make audit` covers lint and content). When
"Generated sidecar fields are current" fails, run `make sync-generated`
and commit.

`audits-build` also uploads the Splunk Cloud compatibility JSON.

## Composite: setup-python

`.github/actions/setup-python/action.yml`

| Input             | Default | Purpose                                                          |
|-------------------|---------|------------------------------------------------------------------|
| `python-version`  | `3.12`  | Pin override. Default is the project-wide pin.                   |
| `install-audits`  | `false` | When `true`, runs `pip install -r .github/requirements-ci.txt`.  |
| `install-extras`  | `""`    | Optional extras (e.g. `"audits,test"`). Empty string = skip.     |

The cache key is `cache-dependency-path: .github/requirements-ci.txt` —
hits stay warm across runs that don't change CI deps.

## Composite: setup-node

`.github/actions/setup-node/action.yml`

| Input          | Default | Purpose                                                |
|----------------|---------|--------------------------------------------------------|
| `node-version` | `22`    | Pin override. Default is the project-wide pin.         |
| `install-deps` | `true`  | When `true`, runs `npm ci --no-audit --no-fund`.       |

## Release.yml

Triggered by tag pattern `v*.*.*`. One job:

1. Checks `VERSION` matches the tag and runs `prepare-release --check`.
2. Records the id-ledger content fingerprints and pushes them to `main`.
3. Publishes a GitHub Release whose body is the version's CHANGELOG section.

## Security.yml

One workflow, four jobs. Each job keeps its own trigger, check name and
permissions. The weekly jobs match their own cron through
`github.event.schedule`, so each runs only on its own schedule.

- `Scan for secrets` (gitleaks): hermetic secret-leak detection across
  the diff. Runs on push and PR to `main`, and Tuesday 03:42 UTC.
- `Dependency review`: blocks PRs that introduce non-allowlisted licences
  or high and critical CVEs. PRs only.
- `Analyze` (CodeQL, Python and JavaScript): Monday 06:17 UTC and on demand.
- `generate-and-upload-sarif`: full SARIF upload to Code Scanning. Monday
  04:30 UTC and on demand.

## Weekly.yml

One weekly run, Monday 06:00 UTC, with five independent jobs and a
report:

- `link-check`: `audit-links` over every external reference.
- `regulatory-watch`: fetches the regulator artefacts named in
  `data/regulations-watch.json`, commits the refreshed ledger, then runs
  the hermetic `audit-regulatory-change-watch --check`. A pull request
  cannot change upstream publishers, so this is not a PR gate.
- `lighthouse`: Lighthouse perf and a11y over a fresh build.
- `splunkbase-app-status` and `splunkbase-sync`: the full app-status
  sweep, and the catalog refresh that opens a pull request with the
  diff. These are the only jobs that talk to splunkbase.splunk.com; PR
  CI resolves only the ids in the use cases a PR changes.
- `report`: runs after the others, even when they fail. It opens or
  updates one issue labelled `weekly-maintenance` with each job's
  result, the broken-link count and the change-watch findings, and
  closes it when a run is clean.

## Build-reproducibility.yml

Continuously verifies that two consecutive `--reproducible` builds
against the same git HEAD produce byte-identical output. Asserted via
`python3 -m splunk_uc audit-reproducibility`, which compares
`dist/integrity.json` between two builds. Triggers: nightly 03:00 UTC,
`workflow_dispatch` (with `keep_artifacts` input), and `pull_request`
filtered to the build pipeline itself (`tools/build/**`,
`src/splunk_uc/audits/build_reproducibility.py`,
`src/splunk_uc/__main__.py`, `src/splunk_uc/_registry.py`, the
workflow file). Per-PR cost
(~90s) is acceptable here because if we change build code we must
know we didn't break reproducibility. On failure both build trees
are uploaded as artefacts so the maintainer can diff them locally.

## Generated files

Generated reports are not committed. `reports/*.json`,
`docs/compliance-coverage.md`, `docs/scorecard.md`, `scorecard.json`,
`provenance.json`, `non-technical-view.js`, `api/v1/` and the rest of the
list in `.gitignore` are written by `make build` (in CI, the `build` job),
and `tools/build/build.py` copies them into `dist/`.

The only generated values in git are fields that generators write into
`content/` sidecars: equipment tags and `grandmaExplanation`. The content
gate "Generated sidecar fields are current" fails when they are stale;
`make sync-generated` rewrites them, and the pre-push hook installed by
`make bootstrap` runs `make sync-generated-check`.

`make ci` runs what CI runs: `make build`, the unit tests and every gate
group.

### Concurrency: superseded PR runs are cancelled

`ci.yml` carries a `concurrency` group keyed on the PR number (or
ref). On a **pull request**, `cancel-in-progress` is `true`, so a
push-push-push to a branch cancels the older, now-stale runs instead of
stacking three full validations. On **`main` pushes**
`cancel-in-progress` is `false`, so every commit that lands on `main`
(including rapid bot pushes) is fully validated. The `manifest` and
`splunk-e2e` jobs are part of `ci.yml`, so the main-only `splunk-e2e`
service-container job always runs to completion.

## Troubleshooting

| Symptom                                         | Diagnostic                                                                       |
|-------------------------------------------------|----------------------------------------------------------------------------------|
| `GitHub Actions pin audit` fails on PR          | Run locally with `GITHUB_TOKEN=$(gh auth token)` to bypass rate-limit warnings. |
| Other named generator `--check` fails           | Re-run the named script without `--check` and commit the regenerated output.    |
| Node test "module not found"                    | `npm ci` in the workspace root; the composite handles this in CI.                |

## See also

- [SECURITY.md](../SECURITY.md) — supply-chain risk classes the audit catches.
- [docs/architecture.md](architecture.md) — repo-wide architecture context.
