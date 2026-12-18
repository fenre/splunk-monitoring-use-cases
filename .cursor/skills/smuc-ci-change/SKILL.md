---
name: smuc-ci-change
description: >-
  Safe procedure for changing CI, the build pipeline, caching, runners, or the
  Pages deploy. Use when editing .github/workflows, .github/actions, Makefile
  gate targets, tools/build, or anything that changes what runs on a push to
  main, or how the site is published.
---

# SMUC CI change

Work goes straight to `main`, so CI is the only reviewer. A CI change that
silently drops a check or breaks the deploy is not caught by anyone else.

## Before the change

1. Record a baseline: the latest green run id, per-job times, and the
   `integrity.json` Merkle root of a reproducible build
   (`SOURCE_DATE_EPOCH=… python3 tools/build/build.py --out /tmp/base --reproducible`).
2. List the checks the change touches. Every check that moves, becomes
   conditional, or disappears needs a named replacement in the commit message.

## Rules

- **Fail open.** Any skip or shortcut (path filter, cache hit, "unchanged"
  comparison) must run the full check when its own logic errors, the base SHA
  is missing, or a fetch fails.
- **No silent skips.** A skipped step prints why to `$GITHUB_STEP_SUMMARY`.
- **No weaker gates.** Do not remove a `needs:` edge, add `continue-on-error`,
  or turn a failing check into a warning without a replacement that still fails.
- **Pin actions** by SHA (`audit-action-pins` enforces it).
- **Never write through a copy.** Hard links, symlinks, and caches must not let
  a later stage modify a tracked file. After a build, `git status` must be clean.
- **One CI change per commit.** Do not mix workflow edits with content edits.

## Prove it

- Output unchanged: the serial and parallel builds give the same Merkle root
  (`SPLUNK_UC_BUILD_SERIAL=1` forces the serial path), and the site is the same
  as the baseline.
- A new gate or skip is shown to behave on a deliberately broken input (a
  failing audit, a modified `dist/` file). Use `workflow_dispatch` on `main`,
  not a side branch.

## After the push

1. Watch the run (subscribe instead of polling) and compare real timings with
   the estimate.
2. If the change turns the run red, changes the built output, or breaks the
   site, `git revert` it. Keep any saving that causes no problem, however
   small. Do not stack a second change on a red `main`.
3. If the change touches the Pages deploy, confirm the site loads and a UC page
   returns the expected content.

## Related

- [`smuc-build-audit`](../smuc-build-audit/SKILL.md) for local audits and drift
- [`docs/architecture.md`](../../../docs/architecture.md) for the build contract
