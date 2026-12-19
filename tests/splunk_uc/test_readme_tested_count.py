"""The tested count in README.md is the number the build publishes."""

from __future__ import annotations

import re

from splunk_uc import _sample_results
from splunk_uc.audits._uc_walk import REPO, iter_uc_sidecars

README_RE = re.compile(r"\*\*Tested against sample data: ([\d,]+) use cases?\.\*\*")


def test_readme_tested_count_matches_recorded_results() -> None:
    m = README_RE.search((REPO / "README.md").read_text(encoding="utf-8"))
    assert m, "README.md must state the tested count"
    spl_by_id = {str(uc.get("id")): str(uc.get("spl") or uc.get("cimSpl") or "") for _, uc in iter_uc_sidecars()}
    assert int(m.group(1).replace(",", "")) == len(_sample_results.tested_ids(REPO, spl_by_id))
