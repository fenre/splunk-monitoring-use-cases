"""tools.audits — CI gates over the built site.

Modules
-------
api_surface_nonempty — Fail when the api/v1 indexes come out empty.
budgets              — Enforce per-asset-class size budgets from
                       ``tools/build/budgets.json``.
splunkbase_coverage  — Track Splunkbase app mappings across use cases.
"""

__all__ = [
    "api_surface_nonempty",
    "budgets",
    "splunkbase_coverage",
]
