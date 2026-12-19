"""tools.audits — CI gates over the built site.

Modules
-------
api_surface_nonempty — Fail when the api/v1 indexes come out empty.
splunkbase_coverage  — Track Splunkbase app mappings across use cases.
"""

__all__ = [
    "api_surface_nonempty",
    "splunkbase_coverage",
]
