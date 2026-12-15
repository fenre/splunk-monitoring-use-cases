---
name: smuc-parallel
description: >-
  Run parallel catalogue work safely with git worktrees, lane branches, central
  file serialisation, and the subagent UC firewall. Use when spawning multiple
  agents, creating worktrees, coordinating lanes, touching shared data files,
  or when the user mentions parallel execution, worktrees, or subagent-authored
  PRs.
---

# SMUC Parallel Execution

Contract: `docs/parallel-execution-substrate.md`

## Isolation

One task → one worktree → one branch → one PR against `main`.

```
.worktrees/<lane>-<slug>     # gitignored
branch: <lane>/<slug>        # e.g. A/mcp-http-transport
```

```bash
# Lane task (preferred):
git worktree add -b A/mcp-http-transport .worktrees/A-mcp-http-transport
cd .worktrees/A-mcp-http-transport
make devcontainer-init   # optional
make build               # writes this worktree's dist/

# Ad-hoc smoke only:
make worktree-new TASK=smoke
```

Stay inside the worktree. Do not edit the main checkout or sibling worktrees.

## UC firewall

| Actor | May edit `content/cat-*/UC-*.json`? |
|---|---|
| Maintainer / no label / `maintainer-authored` | Yes |
| `subagent-authored` PR | **No** — CI fails |

Subagents may change tooling, schemas, tests, CI, docs — not UC prose.
Lift-loop validated diffs are applied by the maintainer session.

## Serialise these writers

| File | Owner |
|---|---|
| `schemas/uc.schema.json` | One schema PR at a time; additive only; changelog row required |
| `data/regulations.json`, source-references/mappings | One lane window |
| `VERSION` / release notes | Maintainer only |
| `non-technical-view.js` | CI emit only — never hand-edit |
| `apps/web/src/data/non-technical-view.data.ts` | Lane I + maintainer |

Schema cycle: at most one schema bump on `main` per 24h merge window.

## Proposal queues

For lookup-shaped shared JSON, append proposals instead of editing canon:

```
data/proposals/<resource>/<task-slug>.json
```

Merger task consolidates. Applies to inline-citation phrases, docs-uc-map
registrations, vocabulary overrides.

## Merge protocol

1. Rebase on latest `main` inside the worktree
2. Re-run `make build` + relevant audits
3. Merge via GitHub merge queue (serial)
4. `git worktree remove .worktrees/<lane>-<slug>` after merge
