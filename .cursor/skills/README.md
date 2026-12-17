# Project agent skills (SMUC)

Procedural skills for working on this catalogue. Each directory is a Cursor /
Claude-compatible skill (`SKILL.md` + optional references).

| Skill | Purpose |
|---|---|
| [smuc-orient](smuc-orient/SKILL.md) | Repo orientation + router |
| [smuc-uc-author](smuc-uc-author/SKILL.md) | Gold-standard UC sidecar authoring |
| [smuc-lift](smuc-lift/SKILL.md) | Content-quality lift loop |
| [smuc-build-audit](smuc-build-audit/SKILL.md) | Build / audit / sync-generated gates |
| [smuc-ci-change](smuc-ci-change/SKILL.md) | Changing CI, the build, caching, or the Pages deploy |
| [smuc-release](smuc-release/SKILL.md) | VERSION triple + release cut |
| [smuc-parallel](smuc-parallel/SKILL.md) | Worktrees, lanes, UC firewall |
| [smuc-compliance-uc](smuc-compliance-uc/SKILL.md) | Regulatory / compliance overlay |

Companion always-on rules (glob-scoped) live in [`../rules/`](../rules/).

Start every unfamiliar task with **smuc-orient**.
