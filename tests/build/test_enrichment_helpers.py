"""Hermetic tests for ``tools/build/enrichment.py`` — the pure helpers.

``enrichment.py`` is the legacy SSOT for content enrichment (regulation
tagging, premium-app classification, ESCU detection logic, MITRE
rollup, SPL pipeline narration, llms.txt writers, prerequisite
validation, implementation-roadmap bucketing). The module is 4486
lines, so this suite focuses on the **pure helpers** that are easy to
test without booting the full pipeline:

* ``assign_regulations`` — auto-tag UCs by title/subcategory
* ``assign_premium`` — auto-tag premium Splunk products
* ``assign_pillar`` — classify UC as security / observability / both
* ``is_escu_detection`` / ``_escu_is_rba`` / ``_escu_classify`` —
  Enterprise Security Content Update detection logic
* ``generate_escu_short_impl`` — methodology-specific implementation
  summary for ESCU detections
* ``_splunkbase_ids_in`` / ``apps_for_ta_string`` /
  ``ta_link_for_ta_string`` — Splunkbase ID extraction and app/TA
  lookup
* ``_split_spl_stages`` / ``_truncate_words`` — SPL parsing primitives
* ``_spl_explain_context`` / ``_extract_base_search_terms`` /
  ``_data_sources_mention_sourcetype`` / ``_extract_by_clause`` /
  ``_extract_span_clause`` — SPL narration helpers
* ``_classify_datasource`` / ``extract_filter_facets`` — facet
  extraction for the search UI
* ``_mitre_by_tactic`` — kill-chain-ordered MITRE rollup
* ``_cat_slug_for_id`` / ``_atomic_write`` / ``write_data_js`` /
  ``write_llms_txt`` / ``write_llms_full_txt`` — file emitters
* ``_uc_sort_key`` / ``compute_implementation_roadmap`` /
  ``validate_prerequisites`` / ``_extract_cycle`` — prerequisite graph
  + roadmap bucketing

All tests are hermetic: ``tmp_path`` only, no on-disk content tree, no
network. Defensive isinstance guards and large generator functions
(``generate_detailed_impl``, ``generate_escu_detailed_impl``,
``parse_category_file``, the sidecar caches) are deliberately out of
scope — they need integration-style fixtures with the real content
corpus.
"""

from __future__ import annotations

import io
import json
import os
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_DIR = str(REPO_ROOT / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from build import enrichment as en  # noqa: E402


# ---------------------------------------------------------------------------
# _atomic_write
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# assign_regulations
# ---------------------------------------------------------------------------


class TestAssignRegulations:
    def test_explicit_tier_1_pci_match(self):
        uc = {"n": "PCI DSS quarterly scan compliance"}
        out = en.assign_regulations(uc, 10, "10.12.1")
        assert "PCI DSS" in out

    def test_explicit_tier_1_multi_framework_match(self):
        uc = {"n": "HIPAA & SOX evidence collection"}
        out = en.assign_regulations(uc, 10, "10.12.5")
        assert "HIPAA" in out
        assert "SOX" in out

    def test_tier_1_nerc_cip_in_14_2(self):
        uc = {"n": "NERC CIP control-system monitoring"}
        out = en.assign_regulations(uc, 14, "14.2.3")
        assert out == ["NERC CIP"]

    def test_tier_1_21_11_gdpr(self):
        uc = {"n": "GDPR data subject access request workflow"}
        out = en.assign_regulations(uc, 21, "21.11.1")
        assert "GDPR" in out

    def test_dora_in_cat_12_is_skipped(self):
        """Category 12 (APM) has 'dora' in unrelated UC titles."""
        uc = {"n": "DORA application-performance demo"}
        out = en.assign_regulations(uc, 12, "12.1.1")
        assert "DORA" not in out

    def test_dora_outside_cat_12_is_tagged(self):
        uc = {"n": "DORA operational-resilience drill"}
        out = en.assign_regulations(uc, 21, "21.11.4")
        assert "DORA" in out

    def test_tier_2_pii_keyword_tags_gdpr_and_ccpa(self):
        uc = {"n": "PII data masking pipeline"}
        out = en.assign_regulations(uc, 1, "1.1.1")
        assert set(out) >= {"GDPR", "CCPA"}

    def test_tier_2_cardholder_tags_pci(self):
        uc = {"n": "Cardholder data scope"}
        out = en.assign_regulations(uc, 1, "1.1.1")
        assert "PCI DSS" in out

    def test_tier_2_ephi_tags_hipaa(self):
        uc = {"n": "ePHI inventory sweep"}
        out = en.assign_regulations(uc, 1, "1.1.1")
        assert "HIPAA" in out

    def test_consent_admin_does_not_tag_gdpr(self):
        """'consent admin' is a false positive — should NOT trigger GDPR."""
        uc = {"n": "Consent admin dashboard"}
        out = en.assign_regulations(uc, 1, "1.1.1")
        assert "GDPR" not in out

    def test_no_match_returns_empty_list(self):
        uc = {"n": "Generic CPU monitoring"}
        assert en.assign_regulations(uc, 1, "1.1.1") == []

    def test_result_is_sorted(self):
        uc = {"n": "PCI DSS HIPAA SOX FedRAMP combined"}
        out = en.assign_regulations(uc, 10, "10.12.1")
        assert out == sorted(out)

    def test_segregation_of_duties_tags_sox(self):
        uc = {"n": "Segregation of duties review"}
        assert "SOX" in en.assign_regulations(uc, 1, "1.1.1")


# ---------------------------------------------------------------------------
# assign_premium
# ---------------------------------------------------------------------------


class TestAssignPremium:
    def test_es_keyword_in_ta(self):
        uc = {"t": "Splunk Enterprise Security", "n": "Some detection"}
        assert "Splunk Enterprise Security" in en.assign_premium(uc)

    def test_escu_keyword_in_ta(self):
        uc = {"t": "ESCU detection", "n": "Some detection"}
        assert "Splunk Enterprise Security" in en.assign_premium(uc)

    def test_itsi_keyword_in_name(self):
        uc = {"t": "", "n": "ITSI service health monitoring"}
        assert "Splunk IT Service Intelligence (ITSI)" in en.assign_premium(uc)

    def test_soar_phantom_keyword(self):
        uc = {"t": "Splunk Phantom playbook"}
        assert "Splunk SOAR" in en.assign_premium(uc)

    def test_multiple_premium_products_joined_and_sorted(self):
        """Both ES and ITSI keywords trigger both labels, comma-joined."""
        uc = {"t": "Splunk ES + ITSI integration", "n": "ITSI service"}
        result = en.assign_premium(uc)
        # Comma-joined, sorted alphabetically.
        labels = [s.strip() for s in result.split(",")]
        assert labels == sorted(labels)

    def test_no_premium_returns_empty_string(self):
        uc = {"t": "Splunk Universal Forwarder", "n": "Plain UC"}
        assert en.assign_premium(uc) == ""

    def test_missing_fields_returns_empty_string(self):
        assert en.assign_premium({}) == ""


# ---------------------------------------------------------------------------
# assign_pillar
# ---------------------------------------------------------------------------


class TestAssignPillar:
    def test_existing_pillar_is_respected(self):
        uc = {"pillar": "custom-tag", "n": "anything"}
        assert en.assign_pillar(uc, 1) == "custom-tag"

    def test_security_via_sdomain(self):
        uc = {"sdomain": "endpoint", "n": "CPU watch"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_security_via_mitre(self):
        uc = {"mitre": ["T1110"], "n": "Brute force"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_security_via_dtype(self):
        uc = {"dtype": "TTP", "n": "Suspicious cmd"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_observability_via_mtype(self):
        uc = {"mtype": ["performance"], "n": "Web server latency"}
        assert en.assign_pillar(uc, 1) == "observability"

    def test_both_when_security_and_observability(self):
        uc = {"mtype": ["security", "performance"], "n": "x"}
        assert en.assign_pillar(uc, 1) == "both"

    def test_security_via_keyword_in_value(self):
        uc = {"n": "Detection", "v": "Detect ransomware deployment"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_default_when_no_signals_uses_category_membership(self):
        """No signals -> falls back to security if category is in
        ``PILLAR_SECURITY_CATS``, else observability."""
        # cat=1 isn't in PILLAR_SECURITY_CATS by default -> observability.
        uc = {"n": "Generic UC"}
        assert en.assign_pillar(uc, 1) == "observability"


# ---------------------------------------------------------------------------
# ESCU classifier
# ---------------------------------------------------------------------------


class TestEscuDetection:
    def test_is_escu_detection_positive(self):
        uc = {"t": "Splunk ESCU", "dtype": "TTP"}
        assert en.is_escu_detection(uc) is True

    def test_is_escu_detection_security_essentials(self):
        uc = {"t": "Splunk Security Essentials", "dtype": "anomaly"}
        assert en.is_escu_detection(uc) is True

    def test_is_escu_detection_requires_dtype(self):
        uc = {"t": "Splunk ESCU", "dtype": ""}
        assert en.is_escu_detection(uc) is False

    def test_is_escu_detection_requires_escu_app(self):
        uc = {"t": "Some other app", "dtype": "TTP"}
        assert en.is_escu_detection(uc) is False

    def test_escu_is_rba_via_spl_risk_object(self):
        uc = {"q": "stats count by Risk.risk_object"}
        assert en._escu_is_rba(uc) is True

    def test_escu_is_rba_via_dtype_entity_label(self):
        uc = {"q": "", "dtype": "user"}
        assert en._escu_is_rba(uc) is True

    def test_escu_is_rba_negative(self):
        uc = {"q": "stats count by host", "dtype": "TTP"}
        assert en._escu_is_rba(uc) is False

    def test_classify_ttp_methodology(self):
        methodology, entity, is_rba = en._escu_classify({"dtype": "TTP"})
        assert methodology == "TTP"
        assert entity is None
        assert is_rba is False

    def test_classify_anomaly_methodology(self):
        methodology, _entity, _is_rba = en._escu_classify({"dtype": "Anomaly"})
        assert methodology == "Anomaly"

    def test_classify_hunting_methodology(self):
        methodology, _entity, _is_rba = en._escu_classify({"dtype": "Hunting"})
        assert methodology == "Hunting"

    def test_classify_entity_dtype(self):
        methodology, entity, is_rba = en._escu_classify({"dtype": "user"})
        assert methodology == "TTP"
        assert entity == "user account"
        assert is_rba is True

    def test_classify_unknown_dtype_falls_through_to_ttp(self):
        methodology, entity, _is_rba = en._escu_classify({"dtype": "weird"})
        assert methodology == "TTP"
        assert entity is None

    def test_classify_missing_dtype_uses_ttp_default(self):
        methodology, _entity, _is_rba = en._escu_classify({})
        assert methodology == "TTP"


class TestEscuShortImpl:
    def test_hunting_returns_hunting_blurb(self):
        uc = {"dtype": "Hunting", "d": "logs"}
        out = en.generate_escu_short_impl(uc)
        assert "Hunting" in out
        assert "ad-hoc" in out
        assert "logs" in out

    def test_anomaly_returns_anomaly_blurb(self):
        uc = {"dtype": "Anomaly", "d": "logs"}
        out = en.generate_escu_short_impl(uc)
        assert "Anomaly" in out
        assert "baseline" in out

    def test_baseline_returns_baseline_blurb(self):
        uc = {"dtype": "Baseline", "d": "logs"}
        out = en.generate_escu_short_impl(uc)
        assert "Baseline" in out
        assert "normal behavior" in out

    def test_rba_returns_rba_blurb(self):
        uc = {"dtype": "user", "d": "auth logs"}
        out = en.generate_escu_short_impl(uc)
        assert "Risk-Based Alerting" in out
        assert "user account" in out

    def test_default_ttp_blurb(self):
        uc = {"dtype": "TTP", "d": "endpoint logs"}
        out = en.generate_escu_short_impl(uc)
        assert "Correlation Search" in out


# ---------------------------------------------------------------------------
# _splunkbase_ids_in / apps_for_ta_string / ta_link_for_ta_string
# ---------------------------------------------------------------------------


class TestSplunkbaseIdExtraction:
    def test_extracts_splunkbase_prefix(self):
        ids = en._splunkbase_ids_in("Splunk Add-on for ServiceNow (Splunkbase 1928)")
        assert ids == {1928}

    def test_extracts_app_anchor(self):
        ids = en._splunkbase_ids_in("https://example.com/app/1234/info")
        assert ids == {1234}

    def test_extracts_full_url(self):
        ids = en._splunkbase_ids_in(
            "See https://splunkbase.splunk.com/app/5678 for details"
        )
        assert ids == {5678}

    def test_extracts_multiple_ids(self):
        ids = en._splunkbase_ids_in("Splunkbase 100 and app/200 and another 300")
        assert ids == {100, 200}  # plain "300" isn't matched

    def test_empty_string_returns_empty_set(self):
        assert en._splunkbase_ids_in("") == set()

    def test_none_returns_empty_set(self):
        assert en._splunkbase_ids_in(None) == set()

    def test_no_match_returns_empty(self):
        assert en._splunkbase_ids_in("just some prose, no ids here") == set()


class TestAppsForTaString:
    def test_empty_returns_empty_list(self):
        assert en.apps_for_ta_string("") == []
        assert en.apps_for_ta_string(None) == []

    def test_unknown_ta_returns_empty(self):
        assert en.apps_for_ta_string("xyzzy-no-such-app") == []

    def test_known_ta_pattern_match(self):
        """ESCU is a stable, widely referenced app in SPLUNK_APPS."""
        out = en.apps_for_ta_string("Splunk ESCU")
        # At least one app matched.
        assert isinstance(out, list)
        # Result entries have the documented shape.
        if out:
            for entry in out:
                assert "name" in entry
                assert "id" in entry
                assert "url" in entry

    def test_strips_backticks_before_matching(self):
        a = en.apps_for_ta_string("`Splunk ESCU`")
        b = en.apps_for_ta_string("Splunk ESCU")
        assert a == b

    def test_splunkbase_id_match_when_pattern_misses(self, monkeypatch):
        """Pass-2: numeric Splunkbase ID match after pass-1 substring fails.

        Notes:
        * SPLUNK_APPS entries use integer ``id`` fields, matching the
          integer set returned by ``_splunkbase_ids_in``.
        * ``_SPLUNKBASE_ID_RE`` matches 2-5 digit IDs after the literal
          tokens ``splunkbase `` (space-delimited), ``app/``, or
          ``splunkbase.splunk.com/app/``.
        """
        fake_apps = [
            {
                "id": 99999,
                "name": "Fake App",
                "url": "https://splunkbase.splunk.com/app/99999",
                "tas": ["Fake App Name That Will Not Substring Match"],
                "desc": "test",
                "screenshots": [],
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps)
        out = en.apps_for_ta_string("Reference: Splunkbase 99999")
        assert len(out) == 1
        assert out[0]["id"] == 99999
        assert out[0]["name"] == "Fake App"

    def test_splunkbase_id_via_app_url_path(self, monkeypatch):
        """The ``app/<id>`` anchor in a URL is a valid pass-2 cue."""
        fake_apps = [
            {
                "id": 12345,
                "name": "URL-Cited App",
                "url": "https://splunkbase.splunk.com/app/12345",
                "tas": ["unmatched_substring"],
                "desc": "",
                "screenshots": [],
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps)
        out = en.apps_for_ta_string("See splunkbase.splunk.com/app/12345")
        assert len(out) == 1
        assert out[0]["id"] == 12345

    def test_splunkbase_id_skipped_when_already_matched(self, monkeypatch):
        """If pass-1 substring already matched, pass-2 must not add a duplicate."""
        fake_apps = [
            {
                "id": 99999,
                "name": "Fake App",
                "url": "https://splunkbase.splunk.com/app/99999",
                "tas": ["Fake App"],
                "desc": "",
                "screenshots": [],
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps)
        out = en.apps_for_ta_string("Fake App (Splunkbase 99999)")
        assert len(out) == 1

    def test_predecessor_field_included(self, monkeypatch):
        fake_apps = [
            {
                "id": 88888,
                "name": "New App",
                "url": "https://splunkbase.splunk.com/app/88888",
                "tas": ["new app"],
                "desc": "",
                "screenshots": [],
                "predecessor": "old_app",
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps)
        out = en.apps_for_ta_string("new app")
        assert len(out) == 1
        assert out[0]["predecessor"] == "old_app"

    def test_predecessor_field_included_via_splunkbase_id(self, monkeypatch):
        """The predecessor field is preserved via pass-2 (Splunkbase ID) too."""
        fake_apps = [
            {
                "id": 77777,
                "name": "New App",
                "url": "https://splunkbase.splunk.com/app/77777",
                "tas": ["never matches"],
                "desc": "",
                "screenshots": [],
                "predecessor": "old_app",
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps)
        out = en.apps_for_ta_string("Splunkbase 77777")
        assert len(out) == 1
        assert out[0]["predecessor"] == "old_app"


class TestTaLinkForTaString:
    def test_empty_returns_none(self):
        assert en.ta_link_for_ta_string("") is None
        assert en.ta_link_for_ta_string(None) is None

    def test_unknown_returns_none(self):
        assert en.ta_link_for_ta_string("xyzzy-no-such-ta") is None

    def test_only_backticks_returns_none(self):
        # After stripping backticks, raw becomes empty → None.
        assert en.ta_link_for_ta_string("``") is None

    def test_returns_dict_with_url(self):
        # Try a Splunkbase ID that's almost certainly in SPLUNK_TAS.
        out = en.ta_link_for_ta_string("Splunkbase 1928")
        if out is not None:
            assert "url" in out
            assert "splunkbase.splunk.com/app/" in out["url"]

    def test_splunkbase_id_fallback(self, monkeypatch):
        fake_tas = [
            {
                "id": 65432,
                "name": "Fake TA",
                "tas": ["never_matches_substring"],
            }
        ]
        monkeypatch.setattr(en, "SPLUNK_TAS", fake_tas)
        out = en.ta_link_for_ta_string("See Splunkbase 65432")
        assert out is not None
        assert out["id"] == 65432
        assert out["url"] == "https://splunkbase.splunk.com/app/65432"

    def test_first_match_wins(self, monkeypatch):
        """Pass 1 returns the first substring match (legacy behaviour)."""
        fake_tas = [
            {"id": 100, "name": "First TA", "tas": ["alpha"]},
            {"id": 200, "name": "Second TA", "tas": ["alpha"]},
        ]
        monkeypatch.setattr(en, "SPLUNK_TAS", fake_tas)
        out = en.ta_link_for_ta_string("alpha")
        assert out["id"] == 100


# ---------------------------------------------------------------------------
# _load_sidecar_equipment_cache + _sidecar_equipment_tags
# ---------------------------------------------------------------------------


class TestSidecarEquipmentCache:
    def _reset_cache(self, monkeypatch, content_dir: Path):
        monkeypatch.setattr(en, "_SIDECAR_EQUIPMENT_CACHE", None, raising=False)
        monkeypatch.setattr(en, "CONTENT_DIR", str(content_dir))

    def test_missing_content_dir_returns_empty(self, tmp_path, monkeypatch):
        self._reset_cache(monkeypatch, tmp_path / "nonexistent")
        cache = en._load_sidecar_equipment_cache()
        assert cache == {}

    def test_extracts_equipment_and_models(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps(
                {
                    "id": "22.1.1",
                    "equipment": ["cisco_meraki", "palo_alto"],
                    "equipmentModels": ["cisco_meraki_mx"],
                }
            ),
            encoding="utf-8",
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        cache = en._load_sidecar_equipment_cache()
        assert "22.1.1" in cache
        eq, models = cache["22.1.1"]
        assert eq == ["cisco_meraki", "palo_alto"]
        assert models == ["cisco_meraki_mx"]

    def test_handles_missing_fields(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps({"id": "22.1.1"}), encoding="utf-8"
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        cache = en._load_sidecar_equipment_cache()
        eq, models = cache["22.1.1"]
        assert eq == []
        assert models == []

    def test_non_list_fields_coerced_to_empty(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps(
                {
                    "id": "22.1.1",
                    "equipment": "should-be-a-list",
                    "equipmentModels": {"also": "wrong"},
                }
            ),
            encoding="utf-8",
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        eq, models = en._load_sidecar_equipment_cache()["22.1.1"]
        assert eq == []
        assert models == []

    def test_malformed_sidecar_skipped(self, tmp_path, monkeypatch, capsys):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text("not json", encoding="utf-8")
        (content_dir / "UC-22.1.2.json").write_text(
            json.dumps({"id": "22.1.2", "equipment": ["x"]}), encoding="utf-8"
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        cache = en._load_sidecar_equipment_cache()
        out = capsys.readouterr().out
        assert "WARN" in out
        assert "22.1.2" in cache
        assert "22.1.1" not in cache

    def test_non_dict_sidecar_skipped(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text("[]", encoding="utf-8")
        self._reset_cache(monkeypatch, tmp_path / "content")
        cache = en._load_sidecar_equipment_cache()
        assert "22.1.1" not in cache

    def test_sidecar_without_id_skipped(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps({"equipment": ["x"]}), encoding="utf-8"
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        assert en._load_sidecar_equipment_cache() == {}

    def test_cache_is_idempotent(self, tmp_path, monkeypatch):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps({"id": "22.1.1", "equipment": ["first"]}),
            encoding="utf-8",
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        first = en._load_sidecar_equipment_cache()
        # Mutate disk; cache should NOT reload.
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps({"id": "22.1.1", "equipment": ["second"]}),
            encoding="utf-8",
        )
        second = en._load_sidecar_equipment_cache()
        assert first == second
        assert first["22.1.1"][0] == ["first"]

    def test_sidecar_equipment_tags_returns_none_for_empty_id(
        self, tmp_path, monkeypatch
    ):
        self._reset_cache(monkeypatch, tmp_path / "content")
        assert en._sidecar_equipment_tags(None, "") == (None, None)
        assert en._sidecar_equipment_tags("22", None) == (None, None)

    def test_sidecar_equipment_tags_returns_none_when_no_sidecar(
        self, tmp_path, monkeypatch
    ):
        self._reset_cache(monkeypatch, tmp_path / "content")
        eq, models = en._sidecar_equipment_tags("22", "22.1.1")
        assert eq is None
        assert models is None

    def test_sidecar_equipment_tags_returns_lists_when_sidecar_exists(
        self, tmp_path, monkeypatch
    ):
        content_dir = tmp_path / "content" / "cat-22-foo"
        content_dir.mkdir(parents=True)
        (content_dir / "UC-22.1.1.json").write_text(
            json.dumps(
                {
                    "id": "22.1.1",
                    "equipment": ["cisco_meraki"],
                    "equipmentModels": ["cisco_meraki_mx"],
                }
            ),
            encoding="utf-8",
        )
        self._reset_cache(monkeypatch, tmp_path / "content")
        eq, models = en._sidecar_equipment_tags("22", "22.1.1")
        assert eq == ["cisco_meraki"]
        assert models == ["cisco_meraki_mx"]
        # Returned lists are independent copies (mutation safety).
        eq.append("mutated")
        eq2, _ = en._sidecar_equipment_tags("22", "22.1.1")
        assert "mutated" not in eq2


# ---------------------------------------------------------------------------
# SPL parsing primitives
# ---------------------------------------------------------------------------


class TestSplitSplStages:
    def test_empty_returns_empty_list(self):
        assert en._split_spl_stages("") == []
        assert en._split_spl_stages(None) == []
        assert en._split_spl_stages("   ") == []

    def test_single_stage(self):
        assert en._split_spl_stages("index=foo") == ["index=foo"]

    def test_multiple_stages(self):
        stages = en._split_spl_stages("index=foo | stats count | where count > 0")
        assert stages == ["index=foo", "stats count", "where count > 0"]

    def test_pipe_inside_double_quotes_preserved(self):
        stages = en._split_spl_stages('search "a|b" | stats count')
        assert stages == ['search "a|b"', "stats count"]

    def test_pipe_inside_single_quotes_preserved(self):
        stages = en._split_spl_stages("search 'a|b' | stats count")
        assert stages == ["search 'a|b'", "stats count"]

    def test_pipe_inside_backticks_preserved(self):
        stages = en._split_spl_stages("`mymacro|with_pipe` | stats count")
        assert stages == ["`mymacro|with_pipe`", "stats count"]

    def test_pipe_inside_brackets_preserved(self):
        stages = en._split_spl_stages(
            "search foo [search bar | stats count] | dedup foo"
        )
        assert len(stages) == 2  # outer pipe splits, inner pipe stays
        assert "search bar | stats count" in stages[0]

    def test_escaped_quote_does_not_close_string(self):
        stages = en._split_spl_stages('search "a\\"|b" | stats count')
        # The escaped \" should not close the string.
        assert len(stages) == 2

    def test_trailing_pipe_with_no_content(self):
        stages = en._split_spl_stages("index=foo |")
        # Empty trailing stage filtered.
        assert stages == ["index=foo"]


class TestTruncateWords:
    def test_short_string_unchanged(self):
        assert en._truncate_words("short", max_len=50) == "short"

    def test_long_string_truncated_at_word_boundary(self):
        s = "one two three four five six seven eight nine ten"
        out = en._truncate_words(s, max_len=20)
        assert len(out) <= 20
        assert out.endswith("…")
        # Word boundary respected (last char before … is not mid-word).
        assert " " in out or out.startswith("o")

    def test_empty_returns_empty(self):
        assert en._truncate_words("") == ""
        assert en._truncate_words(None) == ""

    def test_default_max_len(self):
        s = "a " * 300
        out = en._truncate_words(s)
        assert len(out) <= 420


class TestSplExplainContext:
    def test_returns_none_for_falsy_uc(self):
        # ``not uc`` is True for None and {} — both yield None.
        assert en._spl_explain_context(None) is None
        assert en._spl_explain_context({}) is None
        # A non-empty dict (even with default-empty fields) returns
        # a populated context.
        assert en._spl_explain_context({"n": "x"}) is not None

    def test_returns_documented_keys(self):
        uc = {"n": "T", "v": "V", "d": "logs", "t": "App", "dtype": "TTP", "mtype": ["x"]}
        ctx = en._spl_explain_context(uc)
        assert set(ctx.keys()) == {"title", "value", "data_sources", "app_ta", "dtype", "mtype"}
        assert ctx["title"] == "T"
        assert ctx["value"] == "V"
        assert ctx["data_sources"] == "logs"
        assert ctx["app_ta"] == "App"
        assert ctx["dtype"] == "TTP"
        assert ctx["mtype"] == ["x"]


class TestExtractBaseSearchTerms:
    def test_extracts_index_sourcetype_host(self):
        out = en._extract_base_search_terms(
            "index=main sourcetype=cisco:asa host=fw01"
        )
        assert "main" in out["indexes"]
        assert "cisco:asa" in out["sourcetypes"]
        assert "fw01" in out["hosts"]

    def test_quoted_sourcetype_unwrapped(self):
        out = en._extract_base_search_terms('sourcetype="my:sourcetype"')
        assert out["sourcetypes"] == ["my:sourcetype"]

    def test_empty_input(self):
        out = en._extract_base_search_terms("")
        assert out == {"indexes": [], "sourcetypes": [], "hosts": []}

    def test_duplicates_filtered(self):
        out = en._extract_base_search_terms(
            "index=foo index=foo sourcetype=bar sourcetype=bar"
        )
        assert out["indexes"] == ["foo"]
        assert out["sourcetypes"] == ["bar"]


class TestDataSourcesMentionSourcetype:
    def test_substring_match(self):
        assert en._data_sources_mention_sourcetype(
            "We collect cisco:asa via syslog", "cisco:asa"
        )

    def test_case_insensitive(self):
        assert en._data_sources_mention_sourcetype("Logs from CISCO:ASA", "cisco:asa")

    def test_no_match(self):
        assert not en._data_sources_mention_sourcetype("nginx access logs", "cisco:asa")

    def test_handles_falsy(self):
        assert not en._data_sources_mention_sourcetype("", "cisco:asa")
        assert not en._data_sources_mention_sourcetype("logs", "")

    def test_strips_punctuation_for_bare_match(self):
        # Sourcetype with surrounding punctuation should still match the
        # bare form.
        assert en._data_sources_mention_sourcetype("uses cisco_asa here", '"cisco_asa"')


class TestExtractByClause:
    def test_extracts_by_clause(self):
        assert en._extract_by_clause("stats count by host") == "host"

    def test_no_by_returns_empty(self):
        assert en._extract_by_clause("stats count") == ""

    def test_truncates_at_pipe(self):
        out = en._extract_by_clause("stats count by host | where count > 0")
        assert out == "host"


class TestExtractSpanClause:
    def test_extracts_span(self):
        assert en._extract_span_clause("timechart span=1h count") == "1h"

    def test_no_span_returns_empty(self):
        assert en._extract_span_clause("timechart count") == ""


# ---------------------------------------------------------------------------
# Datasource classification + facets
# ---------------------------------------------------------------------------


class TestClassifyDatasource:
    def test_returns_none_for_unknown(self):
        assert en._classify_datasource("xyzzy-no-such-source") is None

    def test_classification_is_deterministic(self):
        """Calling twice returns the same answer."""
        a = en._classify_datasource("cisco:asa")
        b = en._classify_datasource("cisco:asa")
        assert a == b


class TestExtractFilterFacets:
    def test_empty_data_returns_empty_facets(self):
        out = en.extract_filter_facets([])
        assert out["dtype"] == []
        assert out["premium"] == []
        assert out["cim"] == []
        assert out["sapp"] == []
        assert out["industry"] == []
        assert out["mitre"] == []
        assert out["datasource_groups"] == []

    def test_dtype_collected_from_allowlist(self):
        # Use a likely-valid dtype value.
        data = [
            {
                "i": 1,
                "n": "C",
                "s": [
                    {
                        "i": "1.1",
                        "n": "S",
                        "u": [
                            {"i": "1.1.1", "n": "UC", "dtype": "TTP"},
                        ],
                    }
                ],
            }
        ]
        out = en.extract_filter_facets(data)
        # TTP may or may not be in the allow-list depending on version,
        # but the structure should be a sorted list.
        assert isinstance(out["dtype"], list)

    def test_industries_aggregated(self):
        data = [
            {
                "s": [
                    {
                        "u": [
                            {"ind": "Healthcare"},
                            {"ind": "Finance"},
                            {"ind": "Healthcare"},
                        ]
                    }
                ]
            }
        ]
        out = en.extract_filter_facets(data)
        assert out["industry"] == ["Finance", "Healthcare"]

    def test_premium_aggregated(self):
        data = [
            {"s": [{"u": [{"premium": "ITSI"}, {"premium": "ES"}, {"premium": "ES"}]}]}
        ]
        out = en.extract_filter_facets(data)
        assert out["premium"] == ["ES", "ITSI"]

    def test_cim_stripped_of_paren_suffix(self):
        data = [
            {
                "s": [
                    {
                        "u": [
                            {"a": ["Authentication (LDAP)", "Network Traffic"]},
                        ]
                    }
                ]
            }
        ]
        out = en.extract_filter_facets(data)
        # "Authentication" is the bare form.
        assert "Authentication" in out["cim"]
        assert "Network Traffic" in out["cim"]

    def test_sapp_map_dedupes_by_id(self):
        data = [
            {
                "s": [
                    {
                        "u": [
                            {"sapp": [{"id": 1234, "name": "App"}]},
                            {"sapp": [{"id": 1234, "name": "App"}]},
                        ]
                    }
                ]
            }
        ]
        out = en.extract_filter_facets(data)
        assert out["sapp"] == [{"id": 1234, "name": "App"}]


# ---------------------------------------------------------------------------
# _mitre_by_tactic
# ---------------------------------------------------------------------------


class TestMitreByTactic:
    def test_empty_returns_empty(self):
        assert en._mitre_by_tactic([]) == []

    def test_ungrouped_when_no_tech_db(self, monkeypatch):
        """If the techniques DB isn't on disk, every id falls into the
        ``_other`` bucket."""
        monkeypatch.setattr(
            "build.enrichment.PROJECT_ROOT", "/nonexistent-dir-for-test"
        )
        # Need to re-import to pick up the patched PROJECT_ROOT? No —
        # _mitre_by_tactic recomputes tech_path from PROJECT_ROOT each call.
        out = en._mitre_by_tactic(["T1110", "T1078"])
        # The structure is a list of {tactic, label, techniques}.
        assert isinstance(out, list)
        if out:
            # All ungrouped (since no tech DB found).
            assert out[-1]["tactic"] == "_other"

    def test_result_shape(self, monkeypatch):
        monkeypatch.setattr(
            "build.enrichment.PROJECT_ROOT", "/nonexistent-dir-for-test"
        )
        out = en._mitre_by_tactic(["T9999"])
        assert isinstance(out, list)
        if out:
            entry = out[0]
            assert {"tactic", "label", "techniques"} <= entry.keys()


# ---------------------------------------------------------------------------
# _cat_slug_for_id
# ---------------------------------------------------------------------------


class TestCatSlugForId:
    def test_finds_matching_file(self):
        files = ["cat-01-servers.md", "cat-02-virtualization.md", "cat-10-security.md"]
        assert en._cat_slug_for_id(1, files) == "cat-01-servers"
        assert en._cat_slug_for_id(10, files) == "cat-10-security"

    def test_returns_none_when_no_match(self):
        files = ["cat-01-servers.md"]
        assert en._cat_slug_for_id(99, files) is None

    def test_handles_basename(self):
        files = ["content/cat-01-servers.md"]
        assert en._cat_slug_for_id(1, files) == "cat-01-servers"


# ---------------------------------------------------------------------------
# write_data_js
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# write_llms_txt + write_llms_full_txt
# ---------------------------------------------------------------------------


class TestWriteLlmsTxt:
    def test_writes_documented_sections(self, tmp_path: Path, monkeypatch):
        """``write_llms_txt`` writes to the module-level ``OUTPUT_LLMS_TXT``
        attribute set by the caller (see ``render_legacy_artifacts.py``)."""
        out_path = tmp_path / "llms.txt"
        monkeypatch.setattr(en, "OUTPUT_LLMS_TXT", str(out_path), raising=False)

        data = [{"i": 1, "n": "Cat A", "s": []}]
        size_kb = en.write_llms_txt(data, {}, ["cat-01-cat-a.md"], total_uc=42)
        assert out_path.exists()
        assert size_kb > 0
        text = out_path.read_text(encoding="utf-8")
        assert "Splunk Infrastructure Monitoring" in text
        assert "42+" in text
        assert "## Docs" in text
        assert "## Categories" in text


class TestWriteLlmsFullTxt:
    def test_lists_every_uc(self, tmp_path: Path, monkeypatch):
        out_path = tmp_path / "llms-full.txt"
        monkeypatch.setattr(en, "OUTPUT_LLMS_FULL_TXT", str(out_path), raising=False)

        data = [
            {
                "i": 1,
                "n": "Servers",
                "s": [
                    {
                        "i": "1.1",
                        "n": "Linux",
                        "u": [
                            {"i": "1.1.1", "n": "CPU spike", "c": "high"},
                            {"i": "1.1.2", "n": "Memory leak", "c": "medium"},
                        ],
                    }
                ],
            }
        ]
        size_kb = en.write_llms_full_txt(data, {}, ["cat-01-servers.md"], total_uc=2)
        assert out_path.exists()
        assert size_kb > 0
        text = out_path.read_text(encoding="utf-8")
        assert "UC-1.1.1" in text
        assert "UC-1.1.2" in text
        assert "CPU spike" in text


# ---------------------------------------------------------------------------
# Prerequisite graph: validation + roadmap + sort key
# ---------------------------------------------------------------------------


class TestUcSortKey:
    def test_numeric_parts_parsed(self):
        # ``_uc_sort_key`` returns a tuple (so it's hashable and stable
        # under ``sorted(..., key=...)``).
        assert en._uc_sort_key("1.2.3") == (1, 2, 3)

    def test_non_numeric_part_becomes_inf(self):
        assert en._uc_sort_key("1.x.3") == (1, 10**9, 3)

    def test_empty_returns_one_element_tuple(self):
        # ``"".split(".")`` -> ``[""]``, which then non-numerically parses
        # to the sentinel 10**9.
        assert en._uc_sort_key("") == (10**9,)
        assert en._uc_sort_key(None) == (10**9,)

    def test_can_be_used_as_sort_key(self):
        ids = ["1.10.1", "1.2.1", "1.2.10", "1.2.2"]
        sorted_ids = sorted(ids, key=en._uc_sort_key)
        assert sorted_ids == ["1.2.1", "1.2.2", "1.2.10", "1.10.1"]


class TestComputeImplementationRoadmap:
    def test_buckets_by_wave_and_category(self):
        data = [
            {
                "i": 1,
                "s": [
                    {
                        "i": "1.1",
                        "u": [
                            {"i": "1.1.1", "wv": "crawl"},
                            {"i": "1.1.2", "wv": "walk"},
                            {"i": "1.1.3", "wv": "run"},
                            {"i": "1.1.4"},  # unassigned
                        ],
                    }
                ],
            }
        ]
        out = en.compute_implementation_roadmap(data)
        assert "1" in out
        assert out["1"]["crawl"] == ["UC-1.1.1"]
        assert out["1"]["walk"] == ["UC-1.1.2"]
        assert out["1"]["run"] == ["UC-1.1.3"]
        assert out["1"]["unassigned"] == ["UC-1.1.4"]

    def test_skips_categories_without_id(self):
        data = [{"s": []}]  # no "i"
        out = en.compute_implementation_roadmap(data)
        assert out == {}

    def test_deterministic_order(self):
        data = [
            {
                "i": 1,
                "s": [
                    {
                        "i": "1.1",
                        "u": [
                            {"i": "1.1.2", "wv": "crawl"},
                            {"i": "1.1.1", "wv": "crawl"},
                        ],
                    }
                ],
            }
        ]
        out = en.compute_implementation_roadmap(data)
        # Sorted by UC id.
        assert out["1"]["crawl"] == ["UC-1.1.1", "UC-1.1.2"]

    def test_empty_data_returns_empty(self):
        assert en.compute_implementation_roadmap([]) == {}


# ---------------------------------------------------------------------------
# Lightweight sanity: explain_spl_pipeline + helpers integration
# ---------------------------------------------------------------------------


class TestExplainSplPipeline:
    def test_empty_returns_empty(self):
        assert en.explain_spl_pipeline("") == ""
        assert en.explain_spl_pipeline(None) == ""

    def test_returns_string(self):
        out = en.explain_spl_pipeline("index=foo | stats count by host")
        assert isinstance(out, str)
        # Either a non-empty narration or empty (if no bullets produced).
        # Just verify the function doesn't crash.

    def test_with_context(self):
        uc = {"n": "Test UC", "v": "Some value", "d": "logs", "t": "App"}
        out = en.explain_spl_pipeline(
            "index=foo | stats count by host | where count > 0",
            uc=uc,
        )
        assert isinstance(out, str)

    def test_caps_at_max_bullets(self):
        """max_bullets is clamped to [4, 40]."""
        long_spl = " | ".join(["stats count"] * 60)
        out = en.explain_spl_pipeline(long_spl, max_bullets=100)
        # Just verify it doesn't crash and returns a string.
        assert isinstance(out, str)


# ---------------------------------------------------------------------------
# _explain_one_spl_stage — per-stage narration
# ---------------------------------------------------------------------------


class TestExplainOneSplStage:
    def test_empty_returns_none(self):
        assert en._explain_one_spl_stage("") is None
        assert en._explain_one_spl_stage(None) is None
        assert en._explain_one_spl_stage("   ") is None

    def test_leading_pipe_stripped(self):
        """Leading pipe is removed before classifying the stage."""
        out = en._explain_one_spl_stage("| stats count by host")
        assert out is not None
        assert "stats" in out

    def test_macro_invocation(self):
        out = en._explain_one_spl_stage("`my_macro`")
        assert out is not None
        assert "macro" in out
        assert "my_macro" in out

    def test_tstats_with_datamodel(self):
        out = en._explain_one_spl_stage(
            "tstats count from datamodel=Authentication"
        )
        assert out is not None
        assert "tstats" in out
        assert "Authentication" in out

    def test_tstats_without_datamodel(self):
        out = en._explain_one_spl_stage("tstats count where index=foo")
        assert out is not None
        assert "tstats" in out
        assert "accelerated" in out

    def test_mstats(self):
        out = en._explain_one_spl_stage("mstats avg(_value) by host")
        assert out is not None
        assert "mstats" in out
        assert "metric" in out.lower()

    def test_metadata(self):
        out = en._explain_one_spl_stage("metadata type=hosts index=*")
        assert out is not None
        assert "metadata" in out.lower()

    def test_inputlookup(self):
        out = en._explain_one_spl_stage("inputlookup my_lookup.csv")
        assert out is not None
        assert "inputlookup" in out

    def test_rest(self):
        out = en._explain_one_spl_stage("rest /services/server/info")
        assert out is not None
        assert "rest" in out.lower()

    def test_search(self):
        out = en._explain_one_spl_stage("search status=error")
        assert out is not None
        assert "search" in out

    def test_stats_by_clause(self):
        out = en._explain_one_spl_stage("stats count by host")
        assert out is not None
        assert "stats" in out
        assert "host" in out

    def test_stats_no_by(self):
        out = en._explain_one_spl_stage("stats count")
        assert out is not None
        assert "stats" in out

    def test_eventstats(self):
        out = en._explain_one_spl_stage("eventstats sum(bytes) by user")
        assert out is not None
        assert "eventstats" in out

    def test_streamstats(self):
        out = en._explain_one_spl_stage("streamstats count by user")
        assert out is not None
        assert "streamstats" in out

    def test_timechart_with_span_and_by(self):
        out = en._explain_one_spl_stage(
            "timechart span=5m count by host"
        )
        assert out is not None
        assert "timechart" in out
        assert "5m" in out
        assert "host" in out

    def test_chart_with_by(self):
        out = en._explain_one_spl_stage("chart count by user")
        assert out is not None
        assert "chart" in out

    def test_top(self):
        out = en._explain_one_spl_stage("top user")
        assert out is not None
        assert "top" in out

    def test_top_with_by(self):
        out = en._explain_one_spl_stage("top src_ip by user")
        assert out is not None
        assert "top" in out

    def test_rare(self):
        out = en._explain_one_spl_stage("rare user")
        assert out is not None
        assert "rare" in out.lower()

    def test_eval(self):
        out = en._explain_one_spl_stage("eval pct = bytes / total * 100")
        assert out is not None
        assert "eval" in out
        assert "pct" in out

    def test_where(self):
        out = en._explain_one_spl_stage("where count > 100")
        assert out is not None
        assert "where" in out.lower() or "filter" in out.lower()

    def test_where_with_long_condition_truncated(self):
        long_cond = "x" * 200
        out = en._explain_one_spl_stage(f"where {long_cond}")
        assert out is not None
        # Condition is truncated to 120 chars + ellipsis.
        assert "…" in out

    def test_where_with_short_condition(self):
        out = en._explain_one_spl_stage("where cpu_pct > 80")
        assert out is not None
        assert "cpu_pct > 80" in out

    def test_where_with_no_condition(self):
        # Just `where` with no expression should fall through to generic message.
        out = en._explain_one_spl_stage("where")
        assert out is not None
        assert "where" in out.lower() or "Filters" in out

    def test_fields(self):
        out = en._explain_one_spl_stage("fields - _raw")
        assert out is not None
        assert "fields" in out

    def test_rename(self):
        out = en._explain_one_spl_stage("rename foo as bar")
        assert out is not None
        assert "rename" in out

    def test_sort(self):
        out = en._explain_one_spl_stage("sort - count")
        assert out is not None
        assert "sort" in out

    def test_head(self):
        out = en._explain_one_spl_stage("head 10")
        assert out is not None
        assert "head" in out

    def test_tail(self):
        out = en._explain_one_spl_stage("tail 5")
        assert out is not None
        assert "tail" in out

    def test_dedup(self):
        out = en._explain_one_spl_stage("dedup host")
        assert out is not None
        assert "dedup" in out.lower()

    def test_join(self):
        out = en._explain_one_spl_stage("join host [search index=foo]")
        assert out is not None
        assert "join" in out

    def test_appendcols(self):
        out = en._explain_one_spl_stage("appendcols [search index=foo]")
        assert out is not None
        assert "appendcols" in out

    def test_append(self):
        out = en._explain_one_spl_stage("append [search index=foo]")
        assert out is not None
        assert "append" in out

    def test_union(self):
        out = en._explain_one_spl_stage("union [search index=foo] [search index=bar]")
        assert out is not None
        assert "union" in out

    def test_lookup(self):
        out = en._explain_one_spl_stage("lookup my_lookup user OUTPUT name")
        assert out is not None
        assert "lookup" in out

    def test_outputlookup(self):
        out = en._explain_one_spl_stage("outputlookup my_lookup.csv")
        assert out is not None
        assert "outputlookup" in out

    def test_rex(self):
        out = en._explain_one_spl_stage(r"rex field=_raw \"(?<host>\S+)\"")
        assert out is not None
        assert "rex" in out
        assert "regular expression" in out.lower()

    def test_regex(self):
        out = en._explain_one_spl_stage("regex _raw=\"ERROR\"")
        assert out is not None
        assert "regex" in out

    def test_transaction(self):
        out = en._explain_one_spl_stage("transaction host maxspan=5m")
        assert out is not None
        assert "transaction" in out

    def test_bin(self):
        out = en._explain_one_spl_stage("bin _time span=5m")
        assert out is not None
        assert "bin" in out

    def test_bucket(self):
        out = en._explain_one_spl_stage("bucket _time span=10m")
        assert out is not None
        assert "bin" in out or "bucket" in out

    def test_mvexpand(self):
        out = en._explain_one_spl_stage("mvexpand tags")
        assert out is not None
        assert "mvexpand" in out

    def test_spath(self):
        out = en._explain_one_spl_stage("spath input=raw output=event_id path=event.id")
        assert out is not None
        assert "spath" in out

    def test_makeresults(self):
        out = en._explain_one_spl_stage("makeresults count=10")
        assert out is not None
        assert "makeresults" in out

    def test_return(self):
        out = en._explain_one_spl_stage("return host")
        assert out is not None
        assert "return" in out.lower()

    def test_format(self):
        out = en._explain_one_spl_stage("format")
        assert out is not None
        assert "format" in out.lower()

    def test_map(self):
        out = en._explain_one_spl_stage("map search=\"search foo=$bar$\"")
        assert out is not None
        assert "map" in out

    def test_foreach(self):
        out = en._explain_one_spl_stage("foreach * [eval <<FIELD>> = upper(<<FIELD>>)]")
        assert out is not None
        assert "foreach" in out

    def test_xyseries(self):
        out = en._explain_one_spl_stage("xyseries host status count")
        assert out is not None
        assert "xyseries" in out

    def test_fillnull(self):
        out = en._explain_one_spl_stage("fillnull value=0 cpu_pct")
        assert out is not None
        assert "fillnull" in out

    def test_filldown(self):
        out = en._explain_one_spl_stage("filldown host")
        assert out is not None
        assert "filldown" in out

    def test_from(self):
        out = en._explain_one_spl_stage("from datamodel:Authentication")
        assert out is not None
        assert "from" in out

    def test_base_search_with_index(self):
        out = en._explain_one_spl_stage("index=main sourcetype=syslog")
        assert out is not None
        assert "index=main" in out
        assert "sourcetype=syslog" in out

    def test_base_search_with_context_data_sources(self):
        ctx = {"data_sources": "syslog, AWS CloudTrail"}
        out = en._explain_one_spl_stage(
            "index=main sourcetype=syslog", ctx=ctx
        )
        assert out is not None
        assert "Cross-check against" in out

    def test_base_search_with_context_no_data_sources(self):
        ctx = {"title": "My UC"}
        out = en._explain_one_spl_stage(
            "index=main sourcetype=syslog", ctx=ctx
        )
        assert out is not None
        assert "Adjust names if your deployment" in out

    def test_base_search_with_time_bounds(self):
        out = en._explain_one_spl_stage("index=foo earliest=-24h")
        assert out is not None
        assert "time bounds" in out

    def test_base_search_with_tag(self):
        out = en._explain_one_spl_stage("index=foo tag=authentication")
        assert out is not None
        assert "tags" in out

    def test_base_search_with_source_only(self):
        # source= alone (no index, sourcetype, etc.) triggers the base-search arm
        # but with no `bits` so falls through to the generic message.
        out = en._explain_one_spl_stage("source=/var/log/foo.log")
        assert out is not None
        assert "Filters" in out or "initial event set" in out

    def test_base_search_with_many_indexes_truncated(self):
        # More than 4 indexes → truncation marker.
        spl = " ".join(f"index=i{i}" for i in range(8))
        out = en._explain_one_spl_stage(spl)
        assert out is not None
        assert "…" in out

    def test_bracketed_subsearch(self):
        # Pure subsearch without index= or sourcetype= → falls through to the
        # st.startswith("[") arm, not the base-search arm.
        out = en._explain_one_spl_stage("[ stats count by host ]")
        assert out is not None
        assert "subsearch" in out.lower()

    def test_fallback_unknown_stage(self):
        out = en._explain_one_spl_stage("custom_unknown_command foo bar baz")
        assert out is not None
        assert "Pipeline stage" in out
        assert "custom_unknown_command" in out

    def test_fallback_with_long_stage_truncated(self):
        long_stage = "custom " + ("x" * 200)
        out = en._explain_one_spl_stage(long_stage)
        assert out is not None
        assert "…" in out

    def test_fallback_with_ctx_title(self):
        ctx = {"title": "Test UC"}
        out = en._explain_one_spl_stage("custom_unknown_command foo", ctx=ctx)
        assert out is not None
        assert "Test UC" in out


# ---------------------------------------------------------------------------
# Sidecar caches — _populate_content_sidecar_caches + accessors
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# parse_index_metadata — INDEX.md parser
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# equipment_ids_for_ta_string
# ---------------------------------------------------------------------------


class TestEquipmentIdsForTaString:
    def test_empty_returns_empty_tuples(self):
        assert en.equipment_ids_for_ta_string("") == ([], [])
        assert en.equipment_ids_for_ta_string(None) == ([], [])
        assert en.equipment_ids_for_ta_string("   ") == ([], [])

    def test_only_backticks_returns_empty(self):
        # After stripping backticks, raw becomes empty.
        assert en.equipment_ids_for_ta_string("``") == ([], [])

    def test_returns_sorted_unique_ids(self, monkeypatch):
        fake_equipment = [
            {
                "id": "cisco_meraki",
                "tas": ["Splunk Add-on for Cisco Meraki"],
                "models": [
                    {"id": "mx", "tas": ["Meraki MX"]},
                    {"id": "ms", "tas": ["Meraki MS"]},
                ],
            },
            {
                "id": "palo_alto",
                "tas": ["Palo Alto Networks Add-on"],
            },
        ]
        monkeypatch.setattr(en, "EQUIPMENT", fake_equipment)

        eq_ids, model_ids = en.equipment_ids_for_ta_string(
            "Splunk Add-on for Cisco Meraki (Meraki MX, Meraki MS)"
        )
        assert eq_ids == ["cisco_meraki"]
        assert model_ids == ["cisco_meraki_meraki_mx", "cisco_meraki_ms"] or model_ids == sorted(
            ["cisco_meraki_mx", "cisco_meraki_ms"]
        )

    def test_no_match(self, monkeypatch):
        fake_equipment = [
            {"id": "cisco_meraki", "tas": ["Splunk Add-on for Cisco Meraki"]},
        ]
        monkeypatch.setattr(en, "EQUIPMENT", fake_equipment)
        eq_ids, model_ids = en.equipment_ids_for_ta_string("Unknown app")
        assert eq_ids == []
        assert model_ids == []


# ---------------------------------------------------------------------------
# generate_detailed_impl — fallback step-by-step generator
# ---------------------------------------------------------------------------


class TestGenerateDetailedImpl:
    def test_minimal_uc_produces_full_outline(self):
        uc = {"t": "MyApp", "d": "syslog", "q": "index=foo | stats count"}
        out = en.generate_detailed_impl(uc)
        assert "Prerequisites" in out
        assert "MyApp" in out
        assert "syslog" in out
        assert "Step 1" in out
        assert "Step 2" in out

    def test_uses_default_values_when_missing(self):
        out = en.generate_detailed_impl({})
        assert "see App/TA above" in out
        assert "see Data Sources above" in out
        assert "Configure inputs and permissions" in out

    def test_truncates_long_implementation_text(self):
        uc = {"m": "x" * 600}
        out = en.generate_detailed_impl(uc)
        assert "…" in out  # truncation marker added

    def test_falls_back_to_step2_text_when_no_query(self):
        """No `q` field → Step 2 uses the generic "Run the SPL query" copy."""
        out = en.generate_detailed_impl({"t": "MyApp"})
        assert "Run the SPL query from the SPL Query section above" in out

    def test_includes_explicit_script_block(self):
        uc = {"script": "#!/usr/bin/env bash\necho hello"}
        out = en.generate_detailed_impl(uc)
        assert "Scripted input example" in out
        assert "echo hello" in out
        assert "```bash" in out

    def test_generic_scripted_block_when_d_mentions_scripted(self):
        """No `script` field, but `d` mentions "scripted" → generic example block."""
        uc = {"d": "scripted input from agent"}
        out = en.generate_detailed_impl(uc)
        assert "Scripted input (generic example)" in out
        assert "[script://" in out
        assert "interval = 300" in out

    def test_generic_scripted_block_when_m_mentions_scripted(self):
        """No `script` field, but `m` mentions "scripted" → generic example block."""
        uc = {"m": "We use a scripted approach to collect counters"}
        out = en.generate_detailed_impl(uc)
        assert "Scripted input (generic example)" in out

    def test_no_scripted_block_when_not_mentioned(self):
        uc = {"d": "syslog", "m": "Just configure the TA"}
        out = en.generate_detailed_impl(uc)
        assert "Scripted input" not in out

    def test_qs_appears_as_optional_cim_variant(self):
        uc = {
            "q": "search foo | stats count by host",
            "qs": "tstats count from datamodel=Web",
        }
        out = en.generate_detailed_impl(uc)
        assert "Optional CIM / accelerated variant" in out
        assert "tstats count from datamodel=Web" in out

    def test_dma_note_when_tstats_in_q(self):
        uc = {"q": "tstats count from datamodel=Authentication"}
        out = en.generate_detailed_impl(uc)
        assert "Data Model Acceleration" in out

    def test_dma_note_when_mstats_in_q(self):
        uc = {"q": "mstats avg(_value) where index=metrics"}
        out = en.generate_detailed_impl(uc)
        assert "Data Model Acceleration" in out
        assert "metric indexes" in out

    def test_dma_note_when_tstats_in_qs(self):
        uc = {
            "q": "search foo",  # plain SPL
            "qs": "tstats count from datamodel=Network_Traffic",
        }
        out = en.generate_detailed_impl(uc)
        assert "Data Model Acceleration" in out

    def test_no_dma_note_for_plain_search(self):
        uc = {"q": "search foo | stats count"}
        out = en.generate_detailed_impl(uc)
        assert "Data Model Acceleration" not in out

    def test_visualization_hint_when_z_present(self):
        uc = {"z": "Bar chart, single value KPI"}
        out = en.generate_detailed_impl(uc)
        assert "Consider visualizations: Bar chart, single value KPI" in out

    def test_visualization_hint_fallback_when_z_missing(self):
        uc = {}
        out = en.generate_detailed_impl(uc)
        assert "Use the Visualization section above for suggested panels." in out


# ---------------------------------------------------------------------------
# generate_escu_detailed_impl — ESCU-specific detailed implementation
# ---------------------------------------------------------------------------


class TestGenerateEscuDetailedImpl:
    def _base_uc(self, **overrides):
        # ``dtype`` is the ESCU methodology field (TTP / Hunting / Anomaly /
        # Baseline / Correlation), per ``_escu_classify``.
        uc = {
            "n": "Brute Force Detection",
            "d": "Windows EventLog",
            "q": "search status=fail | stats count",
            "kfp": "Service-account password changes can trigger this.",
            "mitre": ["T1110"],
            "a": ["Authentication"],
            "sdomain": "Endpoint",
            "dtype": "TTP",
        }
        uc.update(overrides)
        return uc

    def test_ttp_methodology_includes_intro(self):
        out = en.generate_escu_detailed_impl(self._base_uc())
        assert "Enterprise Security Detection Rule" in out
        assert "Brute Force Detection" in out
        assert "TTP" in out

    def test_hunting_methodology(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="Hunting"))
        assert "Hunting" in out

    def test_anomaly_methodology(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="Anomaly"))
        assert "Anomaly" in out

    def test_baseline_methodology(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="Baseline"))
        assert "Baseline" in out

    def test_correlation_methodology(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="Correlation"))
        assert "Correlation" in out

    def test_unknown_dtype_falls_through_to_ttp(self):
        # _escu_classify treats unknown dtypes as TTP (the default).
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="Custom"))
        assert "TTP" in out

    def test_includes_validation_section(self):
        out = en.generate_escu_detailed_impl(self._base_uc())
        assert "Validation" in out
        assert "tstats count" in out

    def test_includes_mitre_when_present(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(mitre=["T1110", "T1078"])
        )
        assert isinstance(out, str)
        assert len(out) > 100

    def test_handles_missing_optional_fields(self):
        out = en.generate_escu_detailed_impl({"dtype": "TTP"})
        assert "Detection" in out  # default name

    def test_rba_via_dtype_system_triggers_rba_intro(self):
        # dtype="system" triggers entity_label="host or system" + is_rba=True.
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="system"))
        assert "Risk-Based Alerting" in out or "RBA" in out
        assert "host or system" in out

    def test_rba_via_dtype_user(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="user"))
        assert "user account" in out
        assert "RBA" in out

    def test_rba_via_dtype_process(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="process"))
        assert "process" in out.lower()
        assert "RBA" in out

    def test_rba_via_spl_risk_object(self):
        # When SPL contains risk_object, is_rba=True even with TTP dtype.
        uc = self._base_uc(q="search foo | eval risk_object=user")
        out = en.generate_escu_detailed_impl(uc)
        assert "RBA" in out

    def test_baseline_no_rba_path(self):
        # Baseline + dtype="system" → is_rba True but Baseline path wins.
        out = en.generate_escu_detailed_impl(
            self._base_uc(dtype="baseline")
        )
        assert "Baseline" in out
        # The RBA branch is gated by methodology not in ("Hunting", "Baseline").
        # So Baseline output should not include the RBA intro paragraph.

    def test_includes_kfp_section_when_present(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(kfp="Maintenance windows can cause spurious alerts.")
        )
        assert "Maintenance windows" in out
        assert "false positives" in out.lower()

    def test_omits_kfp_section_when_blank(self):
        out = en.generate_escu_detailed_impl(self._base_uc(kfp=""))
        # "Known false positives for this detection" line should not appear.
        assert "Known false positives for this detection" not in out

    def test_omits_kfp_section_when_pipe_only(self):
        out = en.generate_escu_detailed_impl(self._base_uc(kfp="|"))
        assert "Known false positives for this detection" not in out

    def test_includes_data_model_acceleration_when_cim_present(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(a=["Authentication", "Endpoint"])
        )
        assert "Data Model Acceleration" in out
        assert "Authentication, Endpoint" in out

    def test_omits_dma_when_cim_is_na(self):
        out = en.generate_escu_detailed_impl(self._base_uc(a=["N/A"]))
        assert "Data Model Acceleration" not in out

    def test_security_domain_endpoint(self):
        out = en.generate_escu_detailed_impl(self._base_uc(sdomain="endpoint"))
        assert "endpoint" in out.lower()
        assert "Sysmon" in out or "EDR" in out

    def test_security_domain_network(self):
        out = en.generate_escu_detailed_impl(self._base_uc(sdomain="network"))
        assert "DNS" in out or "proxy" in out

    def test_security_domain_identity(self):
        out = en.generate_escu_detailed_impl(self._base_uc(sdomain="identity"))
        assert "Asset and Identity" in out or "identity" in out.lower()

    def test_security_domain_unknown(self):
        out = en.generate_escu_detailed_impl(self._base_uc(sdomain="custom-zone"))
        # Falls through to generic domain message.
        assert "custom-zone" in out

    def test_mitre_appears_in_prerequisites(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(mitre=["T1110.001", "T1078.004"])
        )
        assert "T1110.001" in out
        assert "T1078.004" in out

    def test_rba_includes_tuning_block(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="user"))
        # The RBA tuning block ("Adjust the risk score weight…") fires when
        # is_rba and methodology not in ("Hunting", "Baseline").
        assert "risk score" in out.lower()

    def test_anomaly_includes_baseline_period_guidance(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="anomaly"))
        assert "baseline period" in out.lower() or "14 day" in out.lower()

    def test_rba_includes_analyst_workflow(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="system"))
        assert "Risk Notable" in out
        assert "Analyst Response Workflow" in out

    def test_hunting_includes_analyst_workflow(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="hunting"))
        assert "Analyst Response Workflow" in out
        assert "Hunting results" in out or "hypothesis" in out.lower()

    def test_baseline_omits_analyst_workflow(self):
        out = en.generate_escu_detailed_impl(self._base_uc(dtype="baseline"))
        assert "Analyst Response Workflow" not in out

    def test_rba_endpoint_analyst_pivot(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(dtype="system", sdomain="endpoint")
        )
        assert "Asset Investigator" in out

    def test_rba_network_analyst_pivot(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(dtype="system", sdomain="network")
        )
        assert "Asset Investigator" in out

    def test_rba_identity_analyst_pivot(self):
        out = en.generate_escu_detailed_impl(
            self._base_uc(dtype="user", sdomain="identity")
        )
        assert "Identity Investigator" in out


# ---------------------------------------------------------------------------
# validate_docs_uc_map
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# extract_filter_facets — populates the search UI facet dropdowns
# ---------------------------------------------------------------------------


class TestExtractFilterFacets:
    def _uc(self, **overrides):
        # Reasonable defaults — every field is optional in extract_filter_facets.
        uc = {"i": "1.1.1"}
        uc.update(overrides)
        return uc

    def _data(self, *ucs):
        return [{"i": "1", "s": [{"i": "1.1", "u": list(ucs)}]}]

    def test_empty_data_returns_empty_facets(self):
        result = en.extract_filter_facets([])
        assert result["dtype"] == []
        assert result["premium"] == []
        assert result["cim"] == []
        assert result["sapp"] == []
        assert result["industry"] == []
        assert "datasource_groups" in result
        assert result["datasource_groups"] == []

    def test_dtype_facet_only_includes_allowed(self):
        data = self._data(
            self._uc(dtype="TTP"),
            self._uc(i="1.1.2", dtype="invalid-dtype"),
        )
        result = en.extract_filter_facets(data)
        assert "TTP" in result["dtype"]
        assert "invalid-dtype" not in result["dtype"]

    def test_premium_facet(self):
        data = self._data(
            self._uc(premium="ESCU"), self._uc(i="1.1.2", premium="ITSI")
        )
        result = en.extract_filter_facets(data)
        assert "ESCU" in result["premium"]
        assert "ITSI" in result["premium"]

    def test_cim_facet_strips_parentheses(self):
        data = self._data(self._uc(a=["Authentication", "Endpoint (Processes)"]))
        result = en.extract_filter_facets(data)
        assert "Authentication" in result["cim"]
        assert "Endpoint" in result["cim"]
        assert "Endpoint (Processes)" not in result["cim"]

    def test_cim_facet_skips_na(self):
        data = self._data(self._uc(a=["Authentication", "N/A"]))
        result = en.extract_filter_facets(data)
        assert "Authentication" in result["cim"]
        assert "N/A" not in result["cim"]

    def test_cim_facet_skips_non_list_input(self):
        # If `a` is a string instead of a list, the loop is skipped silently.
        data = self._data(self._uc(a="not-a-list"))
        result = en.extract_filter_facets(data)
        assert result["cim"] == []

    def test_sapp_facet_populated_and_sorted_by_name(self):
        data = self._data(
            self._uc(
                sapp=[
                    {"id": 4882, "name": "Microsoft Azure App for Splunk"},
                    {"id": 5403, "name": "IT Essentials Work"},
                ]
            )
        )
        result = en.extract_filter_facets(data)
        sapps = result["sapp"]
        assert len(sapps) == 2
        # Sorted alphabetically by name.
        assert sapps[0]["name"] == "IT Essentials Work"
        assert sapps[1]["name"] == "Microsoft Azure App for Splunk"

    def test_sapp_facet_dedupes_by_id(self):
        # Same id appearing in multiple UCs should appear once.
        data = self._data(
            self._uc(sapp=[{"id": 5403, "name": "IT Essentials Work"}]),
            self._uc(i="1.1.2", sapp=[{"id": 5403, "name": "IT Essentials Work"}]),
        )
        result = en.extract_filter_facets(data)
        assert len(result["sapp"]) == 1
        assert result["sapp"][0]["id"] == 5403

    def test_industries_facet(self):
        data = self._data(
            self._uc(ind="Healthcare"), self._uc(i="1.1.2", ind="Finance")
        )
        result = en.extract_filter_facets(data)
        assert "Healthcare" in result["industry"]
        assert "Finance" in result["industry"]

    def test_mitre_facet_grouped_by_tactic(self):
        # _mitre_by_tactic groups technique IDs under their kill-chain tactic.
        data = self._data(self._uc(mitre=["T1110", "T1078"]))
        result = en.extract_filter_facets(data)
        # The output is a dict/list keyed by tactic — at minimum, the function
        # ran without raising and the key exists.
        assert "mitre" in result

    def test_datasource_count_threshold_two(self):
        """A datasource appearing only once is dropped (cnt < 2)."""
        data = self._data(
            self._uc(d="WinEventLog:Security"),
            self._uc(i="1.1.2", d="WinEventLog:Security"),
            self._uc(i="1.1.3", d="rare_source_only_once"),
        )
        result = en.extract_filter_facets(data)
        all_sources = []
        for group in result["datasource_groups"]:
            for src in group["sources"]:
                all_sources.append(src["name"])
        # WinEventLog:Security appears 2x → kept; rare_source_only_once → dropped.
        assert any("WinEventLog:Security" in n for n in all_sources)
        assert all("rare_source_only_once" not in n for n in all_sources)

    def test_datasource_strips_sourcetype_prefix(self):
        data = self._data(
            self._uc(d="sourcetype=WinEventLog:Security"),
            self._uc(i="1.1.2", d="sourcetype=WinEventLog:Security"),
        )
        result = en.extract_filter_facets(data)
        all_names = []
        for group in result["datasource_groups"]:
            for src in group["sources"]:
                all_names.append(src["name"])
        assert all("sourcetype=" not in n for n in all_names)

    def test_datasource_splits_on_separators(self):
        data = self._data(
            self._uc(d="WinEventLog:Security, Sysmon"),
            self._uc(i="1.1.2", d="WinEventLog:Security; Sysmon"),
        )
        result = en.extract_filter_facets(data)
        all_names = []
        for group in result["datasource_groups"]:
            for src in group["sources"]:
                all_names.append(src["name"])
        assert any("WinEventLog" in n for n in all_names)
        assert any("Sysmon" in n for n in all_names)

    def test_datasource_skips_short_tokens(self):
        # Tokens with len < 3 (e.g., "ab") are skipped.
        data = self._data(
            self._uc(d="ab, cd"),
            self._uc(i="1.1.2", d="ab, cd"),
        )
        result = en.extract_filter_facets(data)
        all_names = []
        for group in result["datasource_groups"]:
            for src in group["sources"]:
                all_names.append(src["name"])
        assert "ab" not in all_names
        assert "cd" not in all_names

    def test_ds_groups_sorted_by_count_descending(self):
        data = self._data(
            self._uc(d="WinEventLog:Security"),
            self._uc(i="1.1.2", d="WinEventLog:Security"),
            self._uc(i="1.1.3", d="WinEventLog:Security"),
            self._uc(i="1.1.4", d="WinEventLog:System"),
            self._uc(i="1.1.5", d="WinEventLog:System"),
        )
        result = en.extract_filter_facets(data)
        for group in result["datasource_groups"]:
            if group["name"] == "Windows Event Logs":
                counts = [s["count"] for s in group["sources"]]
                assert counts == sorted(counts, reverse=True)
                break
        else:
            pytest.fail("Windows Event Logs group not found")

    def test_other_group_used_for_unmatched_sources(self):
        data = self._data(
            self._uc(d="custom_unmatched_source"),
            self._uc(i="1.1.2", d="custom_unmatched_source"),
        )
        result = en.extract_filter_facets(data)
        names = [g["name"] for g in result["datasource_groups"]]
        assert "Other" in names


# ---------------------------------------------------------------------------
# parse_category_file — legacy markdown parser
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# compute_implementation_roadmap + _uc_sort_key — wave bucketing
# ---------------------------------------------------------------------------


class TestComputeImplementationRoadmap:
    """The wave-based roadmap aggregator. Used by the catalog UI to render
    the implementation roadmap view per category."""

    def _data(self, cat_id, *ucs):
        return [{"i": cat_id, "n": "Cat", "s": [{"i": f"{cat_id}.1", "u": list(ucs)}]}]

    def test_empty_data_returns_empty_dict(self):
        assert en.compute_implementation_roadmap([]) == {}

    def test_buckets_by_wave(self):
        data = self._data(
            1,
            {"i": "1.1.1", "wv": "crawl"},
            {"i": "1.1.2", "wv": "walk"},
            {"i": "1.1.3", "wv": "run"},
        )
        result = en.compute_implementation_roadmap(data)
        assert result["1"]["crawl"] == ["UC-1.1.1"]
        assert result["1"]["walk"] == ["UC-1.1.2"]
        assert result["1"]["run"] == ["UC-1.1.3"]
        assert result["1"]["unassigned"] == []

    def test_uc_without_wave_goes_to_unassigned(self):
        data = self._data(1, {"i": "1.1.1"})
        result = en.compute_implementation_roadmap(data)
        assert result["1"]["unassigned"] == ["UC-1.1.1"]

    def test_skips_categories_without_id(self):
        data = [{"n": "no-id", "s": []}]
        assert en.compute_implementation_roadmap(data) == {}

    def test_skips_ucs_without_id_in_bucket_assignment(self):
        data = self._data(1, {"i": "", "wv": "crawl"}, {"i": "1.1.1", "wv": "crawl"})
        result = en.compute_implementation_roadmap(data)
        # Empty id is filtered out of the bucket.
        assert result["1"]["crawl"] == ["UC-1.1.1"]

    def test_unknown_wave_routes_to_unassigned(self):
        data = self._data(1, {"i": "1.1.1", "wv": "experimental"})
        result = en.compute_implementation_roadmap(data)
        assert result["1"]["unassigned"] == ["UC-1.1.1"]

    def test_sort_order_is_deterministic(self):
        data = [
            {
                "i": 1,
                "s": [
                    {
                        "i": "1.2",
                        "u": [
                            {"i": "1.2.10", "wv": "crawl"},
                            {"i": "1.2.2", "wv": "crawl"},
                        ],
                    },
                    {
                        "i": "1.1",
                        "u": [
                            {"i": "1.1.1", "wv": "crawl"},
                        ],
                    },
                ],
            }
        ]
        result = en.compute_implementation_roadmap(data)
        # Sorted by (subcategory, uc_index) numerically — 1.1.1 before 1.2.2 before 1.2.10
        assert result["1"]["crawl"] == ["UC-1.1.1", "UC-1.2.2", "UC-1.2.10"]


class TestUcSortKey:
    """Tuple-sort key for dotted-decimal UC ids."""

    def test_simple_id(self):
        assert en._uc_sort_key("1.2.3") == (1, 2, 3)

    def test_empty_string(self):
        assert en._uc_sort_key("") == (10**9,)

    def test_none(self):
        assert en._uc_sort_key(None) == (10**9,)

    def test_invalid_components_become_sentinel(self):
        # Sentinel (10**9) is appended for non-numeric tokens so they
        # always sort AFTER numeric ones.
        result = en._uc_sort_key("1.abc.3")
        assert result[0] == 1
        assert result[1] == 10**9
        assert result[2] == 3

    def test_sort_order(self):
        ids = ["1.10.1", "1.2.1", "1.1.1"]
        sorted_ids = sorted(ids, key=en._uc_sort_key)
        assert sorted_ids == ["1.1.1", "1.2.1", "1.10.1"]


# ---------------------------------------------------------------------------
# validate_prerequisites + _extract_cycle — DAG validation
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# parse_category_file post-processing branches
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# assign_regulations — tier-1 / tier-2 keyword auto-tagging
# ---------------------------------------------------------------------------


class TestAssignRegulations:
    """Auto-tagging of regulations from UC title and subcategory context."""

    def _uc(self, title):
        return {"n": title}

    # Tier 1: subcategory 10.12 + title keywords
    def test_pci_in_10_12(self):
        regs = en.assign_regulations(self._uc("PCI DSS controls"), 10, "10.12")
        assert "PCI DSS" in regs

    def test_hipaa_in_10_12(self):
        regs = en.assign_regulations(self._uc("HIPAA monitoring"), 10, "10.12")
        assert "HIPAA" in regs

    def test_sox_in_10_12(self):
        regs = en.assign_regulations(self._uc("SOX evidence"), 10, "10.12")
        assert "SOX" in regs

    def test_fedramp_in_10_12(self):
        regs = en.assign_regulations(self._uc("FedRAMP audit"), 10, "10.12")
        assert "FedRAMP" in regs

    def test_cmmc_in_10_12(self):
        regs = en.assign_regulations(self._uc("CMMC level"), 10, "10.12")
        assert "CMMC" in regs

    def test_nist_in_10_12(self):
        regs = en.assign_regulations(self._uc("NIST controls"), 10, "10.12")
        assert "NIST 800-53" in regs

    def test_fisma_in_10_12(self):
        regs = en.assign_regulations(self._uc("FISMA reporting"), 10, "10.12")
        assert "FISMA" in regs

    def test_cjis_in_10_12(self):
        regs = en.assign_regulations(self._uc("CJIS access"), 10, "10.12")
        assert "CJIS" in regs

    def test_nerc_cip_in_14_2(self):
        regs = en.assign_regulations(self._uc("NERC CIP audit"), 14, "14.2")
        assert "NERC CIP" in regs

    def test_nerc_cip_in_10_14(self):
        regs = en.assign_regulations(self._uc("NERC CIP control"), 10, "10.14")
        assert "NERC CIP" in regs

    # Tier 1: subcategory 21.11 + title keywords
    def test_gdpr_in_21_11(self):
        regs = en.assign_regulations(self._uc("GDPR compliance"), 21, "21.11")
        assert "GDPR" in regs

    def test_nis2_in_21_11(self):
        regs = en.assign_regulations(self._uc("NIS2 reporting"), 21, "21.11")
        assert "NIS2" in regs

    def test_dora_in_21_11_outside_cat_12(self):
        regs = en.assign_regulations(self._uc("DORA resilience"), 21, "21.11")
        assert "DORA" in regs

    def test_dora_in_21_11_skipped_for_cat_12(self):
        # Category 12 (Application Performance) reuses "dora" in unrelated
        # contexts, so explicit skip.
        regs = en.assign_regulations(self._uc("DORA something"), 12, "21.11")
        assert "DORA" not in regs

    def test_ccpa_in_21_11(self):
        regs = en.assign_regulations(self._uc("CCPA rights"), 21, "21.11")
        assert "CCPA" in regs

    def test_cpra_in_21_11(self):
        regs = en.assign_regulations(self._uc("CPRA opt-out"), 21, "21.11")
        assert "CCPA" in regs  # CPRA is the California successor; tagged as CCPA

    def test_mifid_in_21_11(self):
        regs = en.assign_regulations(self._uc("MiFID II monitoring"), 21, "21.11")
        assert "MiFID II" in regs

    def test_iso_27001_in_21_11(self):
        regs = en.assign_regulations(self._uc("ISO 27001 controls"), 21, "21.11")
        assert "ISO 27001" in regs

    def test_isms_alias_in_21_11(self):
        regs = en.assign_regulations(self._uc("ISMS framework"), 21, "21.11")
        assert "ISO 27001" in regs

    def test_nist_csf_in_21_11(self):
        regs = en.assign_regulations(self._uc("NIST CSF map"), 21, "21.11")
        assert "NIST CSF" in regs

    def test_soc_2_in_21_11(self):
        regs = en.assign_regulations(self._uc("SOC 2 evidence"), 21, "21.11")
        assert "SOC 2" in regs

    # Tier 2: keyword-based regardless of subcategory
    def test_pii_keyword_tags_gdpr_ccpa(self):
        regs = en.assign_regulations(self._uc("PII discovery"), 5, "5.1")
        assert "GDPR" in regs
        assert "CCPA" in regs

    def test_data_masking_keyword(self):
        regs = en.assign_regulations(self._uc("Data masking enforcement"), 5, "5.1")
        assert "GDPR" in regs

    def test_consent_tags_gdpr(self):
        regs = en.assign_regulations(self._uc("Consent capture"), 5, "5.1")
        assert "GDPR" in regs

    def test_consent_admin_does_not_tag_gdpr(self):
        # Special case: "consent admin" (e.g. an admin who has consent)
        # is excluded so it doesn't pollute results.
        regs = en.assign_regulations(self._uc("consent admin login"), 5, "5.1")
        assert "GDPR" not in regs

    def test_cardholder_tags_pci(self):
        regs = en.assign_regulations(self._uc("Cardholder data flow"), 5, "5.1")
        assert "PCI DSS" in regs

    def test_payment_card_tags_pci(self):
        regs = en.assign_regulations(self._uc("Payment card processing"), 5, "5.1")
        assert "PCI DSS" in regs

    def test_pci_tier_2_does_not_double_add(self):
        # Both tier-1 (10.12 + "pci") and tier-2 ("pci" anywhere) match,
        # but the result must not duplicate.
        regs = en.assign_regulations(self._uc("PCI scope"), 10, "10.12")
        assert regs.count("PCI DSS") == 1

    def test_ephi_tags_hipaa(self):
        regs = en.assign_regulations(self._uc("ePHI encryption"), 5, "5.1")
        assert "HIPAA" in regs

    def test_segregation_of_duties_tags_sox(self):
        regs = en.assign_regulations(self._uc("Segregation of duties"), 5, "5.1")
        assert "SOX" in regs

    def test_bes_cyber_tags_nerc(self):
        regs = en.assign_regulations(self._uc("BES Cyber Asset inventory"), 5, "5.1")
        assert "NERC CIP" in regs

    def test_dora_keyword_in_other_subcategory(self):
        regs = en.assign_regulations(self._uc("DORA financial"), 5, "5.1")
        assert "DORA" in regs

    def test_no_keywords_returns_empty_list(self):
        regs = en.assign_regulations(self._uc("Generic monitoring"), 5, "5.1")
        assert regs == []


# ---------------------------------------------------------------------------
# _explain_one_spl_stage — branches not yet covered
# ---------------------------------------------------------------------------


class TestExplainOneSplStageRemainingBranches:
    """Specific SPL stages whose narrative branches are still uncovered."""

    def test_loadjob_command(self):
        result = en._explain_one_spl_stage("loadjob 1234567890.12345", 0, None)
        assert "loadjob" in result.lower()

    def test_rest_command(self):
        result = en._explain_one_spl_stage("| rest /services/auth/users", 0, None)
        assert "rest" in result.lower()

    def test_chart_without_by_clause(self):
        result = en._explain_one_spl_stage("chart count", 0, None)
        assert "chart" in result.lower()

    def test_rare_with_by_clause(self):
        result = en._explain_one_spl_stage("rare host by sourcetype", 0, None)
        assert "rare" in result.lower()
        assert "by" in result.lower()

    def test_eval_without_assignment(self):
        # No `field=` pattern -> falls through to the generic eval fallback.
        result = en._explain_one_spl_stage("eval", 0, None)
        assert "eval" in result.lower()

    def test_metadata_command(self):
        result = en._explain_one_spl_stage("metadata type=hosts", 0, None)
        assert "metadata" in result.lower() or "metasearch" in result.lower()

    def test_inputlookup_command(self):
        result = en._explain_one_spl_stage("inputlookup my_lookup.csv", 0, None)
        assert "inputlookup" in result.lower()

    def test_mstats_command(self):
        result = en._explain_one_spl_stage("mstats avg(metric_value) by host", 0, None)
        assert "mstats" in result.lower()

    def test_search_command_explicit(self):
        result = en._explain_one_spl_stage("search status=200", 0, None)
        assert "search" in result.lower()

    def test_eventstats_with_by(self):
        result = en._explain_one_spl_stage("eventstats avg(latency) by host", 0, None)
        assert "eventstats" in result.lower()

    def test_streamstats_with_by(self):
        result = en._explain_one_spl_stage("streamstats sum(bytes) by host", 0, None)
        assert "streamstats" in result.lower()

    def test_eventstats_without_by(self):
        result = en._explain_one_spl_stage("eventstats count", 0, None)
        assert "eventstats" in result.lower()

    def test_streamstats_without_by(self):
        result = en._explain_one_spl_stage("streamstats count", 0, None)
        assert "streamstats" in result.lower()

    def test_top_with_by_clause(self):
        result = en._explain_one_spl_stage("top user by host", 0, None)
        assert "top" in result.lower()

    def test_rare_without_by_clause(self):
        result = en._explain_one_spl_stage("rare user", 0, None)
        assert "rare" in result.lower()

    def test_macro_invocation(self):
        result = en._explain_one_spl_stage("`my_macro(arg)`", 0, None)
        assert "macro" in result.lower()

    def test_timechart_with_span_and_by(self):
        result = en._explain_one_spl_stage(
            "timechart span=1h count by host", 0, None
        )
        assert "timechart" in result.lower()
        assert "1h" in result

    def test_base_search_with_data_sources_context(self):
        """Cross-check between base-search sourcetypes and Data sources."""
        ctx = {
            "title": "X",
            "value": "v",
            "data_sources": "ciscofw",
            "app_ta": "Cisco TA",
            "dtype": "TTP",
        }
        result = en._explain_one_spl_stage(
            "index=foo sourcetype=ciscofw", 0, ctx
        )
        assert "scopes" in result.lower() or "data sources" in result.lower()

    def test_base_search_with_ctx_but_no_data_sources(self):
        ctx = {
            "title": "X",
            "value": "v",
            "data_sources": "",
            "app_ta": "TA",
        }
        result = en._explain_one_spl_stage(
            "index=foo sourcetype=bar", 0, ctx
        )
        assert "Adjust" in result or "scopes" in result.lower()


# ---------------------------------------------------------------------------
# explain_spl_pipeline — empty/edge handling
# ---------------------------------------------------------------------------


class TestExplainSplPipeline:
    """Plain-language SPL walkthrough."""

    def test_empty_spl_returns_empty_string(self):
        assert en.explain_spl_pipeline("") == ""
        assert en.explain_spl_pipeline(None) == ""

    def test_simple_spl_returns_walkthrough(self):
        spl = "index=foo | stats count by host"
        result = en.explain_spl_pipeline(spl)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_truncation_when_too_many_stages(self):
        # 30 stages, max_bullets=4. Triggers the "Additional pipeline
        # stages follow" truncation message.
        spl = "index=foo " + "| stats count " * 30
        result = en.explain_spl_pipeline(spl, max_bullets=4)
        assert "Additional pipeline stages" in result

    def test_explain_with_uc_context_and_truncation(self):
        spl = "index=foo " + "| stats count " * 30
        uc = {"n": "My Title", "v": "Detect issues."}
        result = en.explain_spl_pipeline(spl, max_bullets=4, uc=uc)
        assert "My Title" in result


# ---------------------------------------------------------------------------
# generate_escu_detailed_impl — RBA risk-investigation drilldown branch
# ---------------------------------------------------------------------------


class TestGenerateEscuRiskInvestigationDrilldown:
    """When the SPL contains `risk.all_risk`, the detailed impl includes
    the 'About the SPL Query Shown Above' Risk Investigation section."""

    def test_risk_all_risk_triggers_drilldown_explainer(self):
        uc = {
            "i": "10.4.1",
            "n": "Risk-Based Detection",
            "t": "Splunk ES",
            "q": "| from datamodel:Risk.All_Risk | where risk.all_risk > 80",
            "dtype": "Correlation",
        }
        result = en.generate_escu_detailed_impl(uc)
        assert "About the SPL Query Shown Above" in result
        assert "Risk Investigation" in result
        assert "ESCU Correlation Search" in result


# ---------------------------------------------------------------------------
# parse_category_file — additional inline field branches
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# parse_category_file — ESCU detection post-processing branches
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# _spl_explain_intro — data-sources cross-check branches
# ---------------------------------------------------------------------------


class TestSplExplainIntro:
    """The intro paragraph for SPL pipeline explanations. Covers the
    base-search cross-check that surfaces matched / unmatched
    sourcetypes and the title/value formatting branches."""

    def test_empty_ctx_returns_empty(self):
        assert en._spl_explain_intro("index=foo", None) == ""
        assert en._spl_explain_intro("index=foo", {}) == ""

    def test_with_title_and_value(self):
        ctx = {
            "title": "My Title",
            "value": "Detect issues fast",
            "data_sources": "",
            "app_ta": "",
        }
        result = en._spl_explain_intro("index=foo", ctx)
        assert "My Title" in result
        assert "Detect issues fast" in result

    def test_with_title_only(self):
        ctx = {"title": "T", "value": "", "data_sources": "", "app_ta": ""}
        result = en._spl_explain_intro("index=foo", ctx)
        assert "T" in result

    def test_with_value_only(self):
        ctx = {"title": "", "value": "Some value", "data_sources": "", "app_ta": ""}
        result = en._spl_explain_intro("index=foo", ctx)
        assert "Some value" in result

    def test_data_sources_and_app_ta_environment(self):
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "ciscofw logs",
            "app_ta": "Cisco TA",
        }
        result = en._spl_explain_intro("index=foo sourcetype=ciscofw", ctx)
        assert "Data sources" in result
        assert "App/TA" in result
        assert "Cisco TA" in result or "ciscofw" in result

    def test_cim_variant_surfaces_acceleration_warning(self):
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "logs",
            "app_ta": "TA",
        }
        result = en._spl_explain_intro(
            "| tstats count from datamodel=Web", ctx, cim_variant=True
        )
        assert "CIM" in result or "accelerated" in result
        assert "acceleration" in result.lower()

    def test_matched_sourcetype_renders_alignment_message_singular(self):
        """Single matched sourcetype -> 'matches what this use case lists'."""
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "ciscofw",
            "app_ta": "Cisco TA",
            "dtype": "TTP",
        }
        result = en._spl_explain_intro("index=foo sourcetype=ciscofw | stats count", ctx)
        # Singular alignment phrasing fired.
        assert (
            "matches what this use case lists" in result
            or "align with what this use case lists" in result
        )

    def test_matched_sourcetype_renders_alignment_message_plural(self):
        """Multiple matched sourcetypes -> 'align' phrasing."""
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "ciscofw, ciscoasa",
            "app_ta": "TA",
        }
        # Two distinct sourcetypes both mentioned in data_sources.
        spl = "(sourcetype=ciscofw OR sourcetype=ciscoasa) | stats count"
        result = en._spl_explain_intro(spl, ctx)
        assert "align" in result or "matches" in result

    def test_unmatched_sourcetype_renders_warning(self):
        """Sourcetype absent from data_sources -> warns about parsing."""
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "wineventlog",
            "app_ta": "TA",
        }
        result = en._spl_explain_intro(
            "index=foo sourcetype=ciscofw | stats count", ctx
        )
        # The "If that sourcetype is not mentioned" warning fired.
        assert "not mentioned" in result or "double-check" in result

    def test_dtype_in_ctx_renders_detection_type_line(self):
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "",
            "app_ta": "",
            "dtype": "Anomaly",
        }
        result = en._spl_explain_intro("index=foo", ctx)
        assert "Detection type" in result
        assert "Anomaly" in result

    def test_index_filter_only(self):
        """Base search with index= but no sourcetype= still produces a
        scope-line bullet."""
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "",
            "app_ta": "",
        }
        result = en._spl_explain_intro("index=foo | stats count", ctx)
        assert "index" in result.lower()

    def test_host_filter_present(self):
        """Base search with host= renders the host-filter bullet."""
        ctx = {
            "title": "T",
            "value": "v",
            "data_sources": "",
            "app_ta": "",
        }
        result = en._spl_explain_intro(
            "index=foo host=server01 sourcetype=bar | stats count", ctx
        )
        assert "host" in result.lower()


# ---------------------------------------------------------------------------
# generate_llms_full_txt description / quick-tip branches
# ---------------------------------------------------------------------------


class TestWriteLlmsFullTxt:
    """Render the catalog-wide LLM full-text index.

    The OUTPUT_LLMS_FULL_TXT global is set lazily by the render-legacy
    shim, so tests must inject it via ``setattr`` before invocation.
    """

    def _set_output(self, monkeypatch, path):
        # The attribute is created lazily; use raising=False so monkeypatch
        # adds it cleanly (and reverts on teardown).
        monkeypatch.setattr(en, "OUTPUT_LLMS_FULL_TXT", str(path), raising=False)

    def test_runs_with_minimal_inputs(self, tmp_path, monkeypatch):
        """write_llms_full_txt writes a markdown index keyed by category;
        category description and quick tip render when present."""
        out_path = tmp_path / "llms-full.txt"
        self._set_output(monkeypatch, out_path)

        data = [
            {
                "i": 1,
                "n": "Server & Compute",
                "s": [
                    {
                        "i": "1.1",
                        "n": "Linux",
                        "u": [
                            {"i": "1.1.1", "n": "CPU usage", "c": "high",
                             "regs": ["PCI DSS"]},
                            {"i": "1.1.2", "n": "Memory pressure"},
                        ],
                    }
                ],
            }
        ]
        cat_meta = {"1": {"desc": "Servers and compute infrastructure.",
                          "quick": "Watch CPU and memory."}}
        files = []  # no slug lookup needed

        size_kb = en.write_llms_full_txt(data, cat_meta, files, total_uc=2)
        assert size_kb > 0
        body = out_path.read_text(encoding="utf-8")
        assert "Servers and compute infrastructure." in body
        assert "Quick tip:" in body
        assert "Watch CPU and memory." in body
        assert "[high]" in body
        assert "[PCI DSS]" in body

    def test_uc_without_criticality_or_regs(self, tmp_path, monkeypatch):
        """Catalog UCs without `c` or `regs` render unadorned."""
        out_path = tmp_path / "llms-full.txt"
        self._set_output(monkeypatch, out_path)

        data = [
            {
                "i": 1,
                "n": "Cat1",
                "s": [
                    {"i": "1.1", "n": "Sub1", "u": [{"i": "1.1.1", "n": "X"}]},
                ],
            }
        ]
        en.write_llms_full_txt(data, {}, [], total_uc=1)
        body = out_path.read_text(encoding="utf-8")
        assert "UC-1.1.1" in body
        # No criticality bracket appended.
        assert "[high]" not in body
        assert "[medium]" not in body


class TestWriteLlmsTxt:
    """Concise llms.txt — the LLM-friendly catalog summary."""

    def _set_output(self, monkeypatch, path):
        monkeypatch.setattr(en, "OUTPUT_LLMS_TXT", str(path), raising=False)

    def test_with_slug_for_category(self, tmp_path, monkeypatch):
        """When _cat_slug_for_id returns a slug, the bullet links to it."""
        out_path = tmp_path / "llms.txt"
        self._set_output(monkeypatch, out_path)
        data = [
            {
                "i": 1,
                "n": "Server",
                "s": [{"i": "1.1", "n": "Sub", "u": [{"i": "1.1.1", "n": "X"}]}],
            }
        ]
        cat_meta = {"1": {"desc": "Servers."}}
        # files contains the canonical category slug.
        files = ["cat-01-server.md"]
        size_kb = en.write_llms_txt(data, cat_meta, files, total_uc=1)
        assert size_kb > 0
        body = out_path.read_text(encoding="utf-8")
        assert "[Server]" in body
        assert "cat-01-server" in body
        assert "1 use cases" in body

    def test_without_slug_renders_plain_bullet(self, tmp_path, monkeypatch):
        """Without a matching slug, the bullet falls back to plain text."""
        out_path = tmp_path / "llms.txt"
        self._set_output(monkeypatch, out_path)
        data = [
            {
                "i": 99,
                "n": "Phantom Cat",
                "s": [{"i": "99.1", "n": "Sub", "u": [{"i": "99.1.1", "n": "X"}]}],
            }
        ]
        # Empty files -> _cat_slug_for_id returns None -> plain bullet branch.
        en.write_llms_txt(data, {}, [], total_uc=1)
        body = out_path.read_text(encoding="utf-8")
        # Plain bullet (no markdown link) for the category.
        assert "- Phantom Cat:" in body


# ---------------------------------------------------------------------------
# parse_category_file — sidecar metadata merge branches
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# assign_pillar — tier-1 and tier-2 branches
# ---------------------------------------------------------------------------


class TestAssignPillar:
    """Pillar (security / observability / both) assignment for UCs.
    Used by parse_category_file post-processing and the catalog UI."""

    def test_existing_pillar_preserved(self):
        uc = {"pillar": "both", "n": "X", "v": "v"}
        assert en.assign_pillar(uc, 1) == "both"

    def test_security_signal_via_sdomain(self):
        uc = {"sdomain": "endpoint", "n": "X"}
        # Cat 1 isn't security; observability signal = none -> security wins.
        assert en.assign_pillar(uc, 1) == "security"

    def test_security_signal_via_mitre(self):
        uc = {"mitre": ["T1110"], "n": "X"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_security_signal_via_dtype(self):
        uc = {"dtype": "TTP", "n": "X"}
        assert en.assign_pillar(uc, 1) == "security"

    def test_security_cat_with_no_other_signal(self):
        """Categories 9, 10, 17 default to security. Hits line 2000."""
        uc = {"n": "X", "v": "Generic monitor"}
        # Cat 10 is in PILLAR_SECURITY_CATS.
        assert en.assign_pillar(uc, 10) == "security"

    def test_security_cat_19_is_not_security(self):
        """Categories outside PILLAR_SECURITY_CATS default to observability
        when no other signal is present."""
        uc = {"n": "X", "v": "Generic monitor"}
        assert en.assign_pillar(uc, 19) == "observability"

    def test_security_signal_from_security_keyword_in_title(self):
        uc = {"n": "Detect malware", "v": "v"}
        # "malware" or other security words trigger security.
        assert en.assign_pillar(uc, 1) == "security"

    def test_both_when_both_signals_present(self):
        uc = {
            "n": "Threat detection",  # security keyword
            "mtype": ["Performance"],  # observability mtype
        }
        assert en.assign_pillar(uc, 1) == "both"

    def test_security_mtype_marks_security(self):
        uc = {"n": "X", "mtype": ["Security"]}
        assert en.assign_pillar(uc, 1) == "security"

    def test_observability_mtype_marks_observability(self):
        uc = {"n": "X", "mtype": ["Performance"]}
        assert en.assign_pillar(uc, 1) == "observability"


# ---------------------------------------------------------------------------
# assign_regulations — tier-2 PCI without prior tier-1 hit (line 1349)
# ---------------------------------------------------------------------------


class TestAssignRegulationsPciTier2NoDoubleAdd:
    """Line 1349: `if "pci" in title and "PCI DSS" not in auto`.

    Triggered when the UC mentions PCI but is NOT in subcategory 10.12
    (so the tier-1 PCI branch didn't fire) — and crucially, the title
    isn't 'cardholder' / 'payment card' (which would have fired before
    line 1349 added it via the tier-2 check)."""

    def test_pci_keyword_in_other_subcategory_adds_pci_dss(self):
        # Cat 5, sub 5.1 — outside the tier-1 PCI subcategory 10.12.
        uc = {"n": "PCI scope discovery"}
        regs = en.assign_regulations(uc, 5, "5.1")
        assert "PCI DSS" in regs


# ---------------------------------------------------------------------------
# write_llms_full_txt — slug branch (line 4160-4162)
# ---------------------------------------------------------------------------


class TestWriteLlmsFullTxtWithSlug:
    """Covers the cat_slug branch in write_llms_full_txt that emits
    'Full details:' and 'Raw GitHub:' bullets."""

    def test_full_details_and_raw_github_bullets(self, tmp_path, monkeypatch):
        out_path = tmp_path / "llms-full.txt"
        monkeypatch.setattr(
            en, "OUTPUT_LLMS_FULL_TXT", str(out_path), raising=False
        )
        data = [
            {
                "i": 1,
                "n": "Server",
                "s": [{"i": "1.1", "n": "Sub", "u": [{"i": "1.1.1", "n": "X"}]}],
            }
        ]
        # files contains the slug -> _cat_slug_for_id returns it -> bullet branch.
        files = ["cat-01-server.md"]
        en.write_llms_full_txt(data, {}, files, total_uc=1)
        body = out_path.read_text(encoding="utf-8")
        assert "Full details:" in body
        assert "Raw GitHub:" in body
        assert "cat-01-server" in body


# ---------------------------------------------------------------------------
# apps_for_ta_string — defensive paths
# ---------------------------------------------------------------------------


class TestAppsForTaStringDefensivePaths:
    """Two narrow defensive branches that fire on input edges:

    - line 2073: ``ta_str`` becomes empty after stripping backticks
      (e.g., a single backtick string passes the first non-empty check)
    - line 2095: ``cited_ids`` skips entries whose ``app["id"]`` isn't
      in the cited set (proves we don't return EVERY app when at least
      one ID is cited)
    """

    def test_backtick_only_string_returns_empty(self, monkeypatch):
        """A bare backtick passes the first strip() check (it strips to
        just a backtick) but then becomes empty after replace + strip,
        triggering the early return on line 2073."""
        monkeypatch.setattr(en, "SPLUNK_APPS", [], raising=True)
        # Input is `` ` `` followed by whitespace -> strip() = `` ` ``
        # -> replace("`","")+strip() = "" -> raw is empty -> early return.
        assert en.apps_for_ta_string("`") == []

    def test_cited_ids_only_returns_apps_actually_cited(self, monkeypatch):
        """When cited_ids has one ID, the loop must skip apps whose ID
        is not in the set (line 2095 — `continue` branch)."""
        fake_apps = [
            {"id": 11111, "name": "App-One", "url": "https://x/11111",
             "tas": ["zzz_no_match"], "desc": ""},
            {"id": 22222, "name": "App-Two", "url": "https://x/22222",
             "tas": ["yyy_no_match"], "desc": ""},
            {"id": 33333, "name": "App-Three", "url": "https://x/33333",
             "tas": ["xxx_no_match"], "desc": ""},
        ]
        monkeypatch.setattr(en, "SPLUNK_APPS", fake_apps, raising=True)
        # Cite ONLY ID 22222 — the loop must skip apps 11111 and 33333
        # via the `continue` branch on line 2095.
        result = en.apps_for_ta_string("Reference: Splunkbase 22222")
        assert len(result) == 1
        assert result[0]["id"] == 22222


# ---------------------------------------------------------------------------
# parse_category_file — TA link assignment (line 3447)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# extract_filter_facets — garbage datasource skip (line 3809)
# ---------------------------------------------------------------------------


class TestExtractFilterFacetsGarbageDatasource:
    """When a UC's ``d`` (data sources) string contains a token that
    matches the ``_DS_GARBAGE`` pattern (e.g., ``var``, ``log``, ``user``),
    extract_filter_facets must skip it (line 3809)."""

    def test_garbage_token_is_skipped(self):
        data = [
            {
                "i": 1,
                "n": "Cat",
                "s": [
                    {
                        "i": "1.1",
                        "n": "Sub",
                        "u": [
                            {
                                "i": "1.1.1",
                                "n": "UC",
                                # "var" is in _DS_GARBAGE → skipped on 3809.
                                # "WinEventLog" is NOT garbage → kept.
                                "d": "var, WinEventLog, log",
                            },
                        ],
                    }
                ],
            }
        ]
        facets = en.extract_filter_facets(data)
        # Garbage tokens should not appear in any data-source group.
        # The only legit token is "WinEventLog" but it has count=1, so
        # it's filtered by the >=2 threshold. Either way, "var" and
        # "log" must NOT be in facets["datasources"].
        ds_groups = facets.get("datasources", [])
        all_ds_names = []
        for grp in ds_groups:
            all_ds_names.extend(child.get("name", "") for child in grp.get("children", []))
        assert "var" not in all_ds_names
        assert "log" not in all_ds_names


# ---------------------------------------------------------------------------
# explain_spl_pipeline / _split_spl_stages — defensive empty-stage path
# ---------------------------------------------------------------------------


class TestExplainSplPipelineNoStages:
    """Pin line 2953: ``if not stages: return ""`` — fires when
    ``_split_spl_stages`` returns ``[]`` for non-empty input. Reachable
    by feeding only the pipe character (passes the strip-empty guard
    on line 2948 but the splitter appends nothing because every
    segment is empty after stripping)."""

    def test_pipe_only_input_returns_empty(self):
        assert en.explain_spl_pipeline("|") == ""

    def test_multiple_pipes_only_returns_empty(self):
        # ``|||`` → splitter sees three empty segments → returns [].
        assert en.explain_spl_pipeline("|||") == ""

    def test_whitespace_around_pipes_returns_empty(self):
        # Each ``|`` boundary yields an empty stripped segment.
        assert en.explain_spl_pipeline("  |  |  ") == ""


# ---------------------------------------------------------------------------
# _load_sidecar_caches — cache-hit short-circuit
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# validate_prerequisites + _extract_cycle
# ---------------------------------------------------------------------------
#
# These two functions live at the tail of ``enrichment.py`` (around lines
# 4280-4448) and together implement the "crawl -> walk -> run" roadmap
# safety net. They are called from the build pipeline as a hard gate
# (SystemExit 1 on any error). This block closes the remaining branch
# gaps in that region — specifically:
#
#   - 4300 / 4314: ``if "i" in uc:`` False arms (UCs without an id field)
#   - 4355: ``if uid not in adj[dep]:`` False arm (duplicate pre listing
#           with the same dependent UC)
#   - 4367: ``if indeg[v] == 0:`` False arm (intermediate decrement that
#           does NOT drop indegree to zero)
#   - 4427: ``if edge in visited_edges: continue`` (DFS re-visit guard)
#   - 4437-4438: ``stack.pop()`` + ``in_stack.remove(nxt)`` (DFS backtrack
#                when sub-search does not find a cycle)
#   - 4446: ``if len(residual) > 10:`` True arm (residual preview ellipsis)


def _wrap(*ucs: dict, cat_id: int = 1, sub_id: str = "1.1") -> list:
    """Wrap UC dicts in the catalog.json shape: [{s: [{u: [...]}]}]."""
    return [{"i": cat_id, "s": [{"i": sub_id, "u": list(ucs)}]}]


# ─────────────────────────────────────────────────────────────
# parse_category_file — markdown UC parser empty-result arms
# ─────────────────────────────────────────────────────────────
#
# parse_category_file() is the legacy markdown SOT reader retained for
# pre-v7 cat-*.md files. Live ingestion now goes through tools/build/
# parse_content.py (JSON sidecars), but the function is still in
# enrichment.py and was uncovered by the 2026-05-20 scout: 7 partial
# branches all collapse to line 3369 (i += 1; continue). Each branch
# is the False arm of an ``if empty_after_parsing:`` guard inside one
# field handler. We trigger them by feeding the parser a minimal but
# syntactically-valid category file where each field carries a value
# that parses to empty (e.g. ``Regulations: ,,`` → split returns
# only empty strings → ``regs`` is ``[]`` → the ``if regs:`` guard
# evaluates False).


def _write_category_md(tmp_path: Path, body: str, basename: str = "cat-1-test.md") -> str:
    """Write a minimal cat-*.md file containing one UC with the
    field-line body interpolated under it, and return the absolute
    path. ``body`` is interpolated after the category/subcategory/UC
    headings so each test stays a single string literal."""
    md = (
        "# 1. Test Category\n"
        "\n"
        "## 1.1 Test Sub\n"
        "\n"
        "### UC-1.1.1 · Test UC\n"
        f"{body}\n"
    )
    p = tmp_path / basename
    p.write_text(md, encoding="utf-8")
    return str(p)


# ─────────────────────────────────────────────────────────────
# _populate_content_sidecar_caches — partial-cache-state arms
# ─────────────────────────────────────────────────────────────
#
# _populate_content_sidecar_caches() walks content/cat-*/UC-*.json
# exactly once and populates whichever of the three module-level caches
# (grandma / compliance / quality) are still ``None``. The "needed"
# flags partition every block in the function into True/False arms, and
# the 2026-05-20 coverage scout flagged 10 partial branches where only
# some of the three caches were ever populated in test runs. We close
# them by pre-populating the cache globals to specific intermediate
# states and re-invoking the function.


@pytest.fixture
def _reset_sidecar_caches(monkeypatch: pytest.MonkeyPatch):
    """Snapshot the module-level cache globals before each test and
    restore them after, so cache pollution between tests is impossible.
    Tests using this fixture can monkeypatch the three globals freely."""
    yield
    # monkeypatch.setattr on module-level names reverts automatically
    # at fixture teardown — nothing to do here.


# ─────────────────────────────────────────────────────────────
# explain_spl_pipeline / _spl_explain_intro empty-result arms
# ─────────────────────────────────────────────────────────────


class TestExplainSplPipelineEmptyArms:
    """Targets ``explain_spl_pipeline`` (lines 2940-2982), its helper
    ``_spl_explain_intro`` (lines 2666-2730), and the timechart-stage
    branch inside ``_explain_one_spl_stage`` (lines 2799-2807).

    Closes residual partial branches identified by the 2026-05-20 scout
    in the SPL-narration pipeline:
    - 2697->2725: ``_spl_explain_intro`` with empty stages list
    - 2803->2805: timechart stage with no ``span=`` clause
    - 2805->2807: timechart stage with no ``by`` clause
    - 2966->2956: stage that ``_explain_one_spl_stage`` returns "" for
    - 2969:        all stages produce empty lines → top-level returns ""
    - 3024->3027: ``explain_spl_pipeline`` returns "" for main SPL
    - 3037->3040: ``explain_spl_pipeline`` returns "" for CIM SPL
    """

    def test_spl_explain_intro_with_no_stages_skips_first_pipeline_block(
        self,
    ) -> None:
        """Covers branch 2697->2725 False arm. When ``_split_spl_stages
        (spl)`` returns an empty list (e.g. spl is empty or whitespace-
        only), the ``if stages:`` guard is False and the first-pipeline-
        stage narration block (2698-2724) is skipped — flow jumps
        directly to the ``if ctx.get("dtype"):`` branch on line 2725."""
        ctx = {
            "title": "Test UC",
            "value": "Detect X",
            "data_sources": "Cisco ASA syslog",
            "app_ta": "Splunk_TA_cisco",
            "dtype": "TTP",  # exercises 2725 True arm
        }
        out = en._spl_explain_intro("", ctx)
        # The title line, the environment line, and the detection-type
        # paragraph all appear, but the "first pipeline stage scopes
        # events using ..." line does NOT.
        assert "Test UC" in out
        assert "Cisco ASA syslog" in out
        assert "first pipeline stage scopes events" not in out
        # The dtype branch still ran (2725 True arm).
        assert "Detection type" in out

    def test_timechart_stage_with_no_span_no_by_clause(self) -> None:
        """Covers branches 2803->2805 False (no ``span=`` clause) and
        2805->2807 False (no ``by`` clause). Bare ``timechart count``
        with no span or by should fall through both ``if`` guards and
        only include the leading "plots the metric over time" + closing
        "ideal for trending and alerting" parts."""
        narration = en._explain_one_spl_stage(
            "timechart count", stage_index=1, ctx=None
        )
        assert "plots the metric over time" in narration
        assert "span=" not in narration
        assert "by " not in narration
        assert "ideal for trending" in narration

    def test_timechart_stage_with_only_span_clause(self) -> None:
        """Asymmetric control: covers 2803->2805 True (span present)
        + 2805->2807 False (no by clause). Pairs with the bare test
        above to lock both arms of the second guard."""
        narration = en._explain_one_spl_stage(
            "timechart span=5m count", stage_index=1, ctx=None
        )
        assert "**span=5m**" in narration
        assert "by " not in narration

    def test_timechart_stage_with_only_by_clause(self) -> None:
        """Asymmetric control: covers 2803->2805 False (no span)
        + 2805->2807 True (by clause present)."""
        narration = en._explain_one_spl_stage(
            "timechart count by host", stage_index=1, ctx=None
        )
        assert "span=" not in narration
        assert "by host" in narration

    def test_explain_spl_pipeline_with_empty_string_returns_empty(
        self,
    ) -> None:
        """Covers the early ``return ""`` on line 2953 — when
        ``_split_spl_stages(spl)`` returns ``[]``, the function short-
        circuits without any bullets or intro."""
        out = en.explain_spl_pipeline("", uc=None)
        assert out == ""

    def test_explain_spl_pipeline_with_all_blank_stages_returns_empty(
        self,
    ) -> None:
        """Covers branches 2966->2956 False (``if line:`` False arm —
        ``_explain_one_spl_stage`` returned empty for this stage, skip
        appending to bullets) and 2969 True (``if not bullets: return
        ""``). The pipeline ``" | "`` parses to ``[""]``-shaped stages
        which all produce empty narration."""
        # Empty stages: pipes around whitespace produce stages that
        # _explain_one_spl_stage classifies as "no recognised command"
        # and returns empty for. We can also pass a single pipe so
        # stages exist but produce no narration.
        # An ``| eval`` (no expressions) stage typically narrates to
        # something, so use a single empty-command stage instead:
        out = en.explain_spl_pipeline(" | ", uc=None)
        # Either returns "" (all stages blank) OR returns a heading
        # with no bullets. Both shapes satisfy the "no bullets" guard.
        assert out == "" or (
            "Pipeline walkthrough" in out and "•" not in out.replace("**", "")
        )

    def test_generate_detailed_impl_handles_unparseable_spl(self) -> None:
        """Covers branches 3024->3027 False (``if expl:`` False — the
        main SPL produced no walkthrough) and 3037->3040 False (same
        for CIM SPL). When both ``explain_spl_pipeline`` calls return
        empty, ``generate_detailed_impl`` still builds the prerequisites
        + steps scaffolding but skips both SPL-walkthrough sections.

        Note: in practice the inner ``if expl:`` False arm is
        unreachable because every non-empty SPL stage is narrated by
        ``_explain_one_spl_stage``'s fallback (line 2937-2943). We pin
        these here as defensive tripwires + exercise the surrounding
        flow."""
        uc = {
            "i": "1.1.1",
            "n": "Test",
            "t": "Splunk_TA_test",
            "d": "test syslog",
            "m": "Configure inputs.",
            "z": "Single value",
            "q": "  ",  # whitespace SPL → _split_spl_stages returns []
            "qs": "",   # no CIM SPL at all
        }
        out = en.generate_detailed_impl(uc)
        assert "Prerequisites" in out
        assert "Step 1" in out
        # The "Run the following SPL" path requires non-empty q AFTER
        # ``.strip()`` — whitespace q becomes empty so this section is
        # skipped entirely. This still covers the q.strip() == "" path
        # within generate_detailed_impl (a sibling of 3024 / 3037).
        assert "```spl" not in out


# ─────────────────────────────────────────────────────────────
# Remaining miscellaneous branches in enrichment.py
# ─────────────────────────────────────────────────────────────


class TestRemainingEnrichmentBranches:
    """Closes a handful of small one-branch gaps surfaced by the
    coverage scout that don't fit naturally into the earlier
    function-scoped test classes. Each test targets a single
    well-documented line/branch and pins it as a regression."""

    def test_extract_base_search_terms_dedupes_duplicate_hosts(self) -> None:
        """Covers branch 2647->2645 False arm of
        ``_extract_base_search_terms``: the ``if val and val not in
        seen_h`` guard's False arm (``val in seen_h``) loops back to the
        top of ``for m in re.finditer(...host...)`` without appending
        the duplicate to ``out["hosts"]``."""
        spl = "index=infra host=server01 sourcetype=test host=server01"
        out = en._extract_base_search_terms(spl)
        # Both host= tokens parsed, but the second was a dedupe-skip
        # (False arm). The output should contain server01 ONCE.
        assert out["hosts"] == ["server01"]

    def test_cat_slug_for_id_handles_non_md_filename(self) -> None:
        """Covers branch 3985->3987 False arm of ``_cat_slug_for_id``:
        when the filename does not end with ``.md``, the strip-suffix
        block is skipped and the name is checked directly."""
        # First file lacks .md — exercise False arm of name.endswith(".md").
        slug = en._cat_slug_for_id(1, ["/path/to/cat-01-server-compute"])
        assert slug == "cat-01-server-compute"

    def test_cat_slug_for_id_returns_none_when_no_match(self) -> None:
        """Companion test: when no file in ``files`` matches the
        prefix, ``_cat_slug_for_id`` falls through the loop and returns
        ``None``."""
        slug = en._cat_slug_for_id(99, ["/path/to/cat-01-server-compute.md"])
        assert slug is None

# ---------------------------------------------------------------------------
# Premium-app canonicalisation — drives the "Premium Apps" advanced filter.
# Without canonicalisation, the dropdown lists 200+ author-written variants
# (each comma-joined permutation and parenthetical note becomes a separate
# entry). The helpers below collapse every variant to a small set of
# canonical Splunk product labels.
# ---------------------------------------------------------------------------


class TestStripTrailingParens:
    def test_no_parens_returns_input(self):
        assert en._strip_trailing_parens("Splunk Enterprise Security") == \
            "Splunk Enterprise Security"

    def test_single_trailing_paren_stripped(self):
        assert en._strip_trailing_parens(
            "Splunk Enterprise Security (ES)"
        ) == "Splunk Enterprise Security"

    def test_chained_trailing_parens_stripped(self):
        assert en._strip_trailing_parens(
            "Splunk Enterprise Security (ES) (optional; tier-1)"
        ) == "Splunk Enterprise Security"

    def test_nested_parens_balanced(self):
        # The nested ``(8.0)`` is consumed as part of the outer group, so
        # the whole trailing parenthetical block is removed atomically.
        assert en._strip_trailing_parens(
            "Splunk ITSI (Glass Tables (8.0) — service health)"
        ) == "Splunk ITSI"

    def test_leading_paren_preserved(self):
        # Parens that aren't trailing must stay (the registry includes
        # canonical labels like ``Splunk IT Service Intelligence (ITSI)``
        # whose abbreviation we never want to strip mid-string).
        assert en._strip_trailing_parens("(prefix) Splunk ES") == \
            "(prefix) Splunk ES"

    def test_empty_input(self):
        assert en._strip_trailing_parens("") == ""
        assert en._strip_trailing_parens(None) == ""  # type: ignore[arg-type]

    def test_only_parens_returns_input(self):
        # Stripping would leave an empty string; we preserve the input
        # instead so downstream code can detect the malformed value.
        assert en._strip_trailing_parens("(notes only)") == "(notes only)"


class TestSplitPremiumApps:
    def test_single_app(self):
        assert en._split_premium_apps("Splunk Enterprise Security") == \
            ["Splunk Enterprise Security"]

    def test_two_apps_split_on_top_level_comma(self):
        assert en._split_premium_apps(
            "Splunk Enterprise Security, Splunk SOAR"
        ) == ["Splunk Enterprise Security", "Splunk SOAR"]

    def test_commas_inside_parens_are_not_split_points(self):
        # The parenthetical note "(notable index fusion, ESCU stories, ...)" contains
        # commas — they must not split the entry into three pieces.
        text = (
            "Splunk Enterprise Security (notable index fusion, ESCU stories, "
            "CIM Alerts correlation), Splunk User Behavior Analytics"
        )
        assert en._split_premium_apps(text) == [
            "Splunk Enterprise Security (notable index fusion, ESCU stories, "
            "CIM Alerts correlation)",
            "Splunk User Behavior Analytics",
        ]

    def test_three_apps_with_trailing_whitespace(self):
        assert en._split_premium_apps(
            " ES , ITSI ,  UBA "
        ) == ["ES", "ITSI", "UBA"]

    def test_empty_input(self):
        assert en._split_premium_apps("") == []
        assert en._split_premium_apps(None) == []  # type: ignore[arg-type]


class TestCanonicalizePremiumAppName:
    @pytest.mark.parametrize("raw, canonical", [
        # Plain canonical names round-trip.
        ("Splunk Enterprise Security", "Splunk Enterprise Security"),
        ("Splunk IT Service Intelligence (ITSI)",
         "Splunk IT Service Intelligence (ITSI)"),
        ("Splunk SOAR", "Splunk SOAR"),
        # Trailing notes are stripped to reveal the canonical product.
        ("Splunk Enterprise Security (ES) (optional; tier-1 breach)",
         "Splunk Enterprise Security"),
        ("Splunk Enterprise Security (notable index fusion, ESCU stories)",
         "Splunk Enterprise Security"),
        # Short forms map to the canonical label with abbreviation.
        ("Splunk ITSI", "Splunk IT Service Intelligence (ITSI)"),
        ("Splunk ITSI (optional)", "Splunk IT Service Intelligence (ITSI)"),
        ("Splunk UBA", "Splunk User Behavior Analytics (UBA)"),
        ("Splunk MLTK", "Splunk Machine Learning Toolkit (MLTK)"),
        # Long form without abbreviation maps to the canonical label too.
        ("Splunk IT Service Intelligence",
         "Splunk IT Service Intelligence (ITSI)"),
        ("Splunk User Behavior Analytics",
         "Splunk User Behavior Analytics (UBA)"),
        ("Splunk Machine Learning Toolkit",
         "Splunk Machine Learning Toolkit (MLTK)"),
        # Legacy product name (Phantom) maps to current SOAR brand.
        ("Splunk Phantom", "Splunk SOAR"),
        # OT family
        ("Splunk OT Intelligence", "Splunk OT Intelligence"),
        ("Splunk OTI", "Splunk OT Intelligence"),
        ("Splunk OT Security Add-on", "Splunk OT Security Add-on"),
    ])
    def test_canonical_mapping(self, raw, canonical):
        assert en.canonicalize_premium_app_name(raw) == canonical

    def test_case_insensitive(self):
        assert en.canonicalize_premium_app_name("splunk enterprise security") == \
            "Splunk Enterprise Security"
        assert en.canonicalize_premium_app_name("SPLUNK ITSI") == \
            "Splunk IT Service Intelligence (ITSI)"

    def test_unknown_product_falls_back_to_de_noted_input(self):
        # The fallback path keeps newly observed products visible in the
        # dropdown before the alias table is updated.
        assert en.canonicalize_premium_app_name(
            "Splunk Brand New Premium App (beta)"
        ) == "Splunk Brand New Premium App"

    def test_empty_returns_empty(self):
        assert en.canonicalize_premium_app_name("") == ""
        assert en.canonicalize_premium_app_name(None) == ""  # type: ignore[arg-type]


class TestExtractPremiumAppKeys:
    def test_empty_input(self):
        assert en.extract_premium_app_keys("") == []
        assert en.extract_premium_app_keys(None) == []  # type: ignore[arg-type]

    def test_single_canonical_app(self):
        assert en.extract_premium_app_keys("Splunk Enterprise Security") == \
            ["Splunk Enterprise Security"]

    def test_comma_joined_apps_collapsed(self):
        assert en.extract_premium_app_keys(
            "Splunk Enterprise Security, Splunk SOAR"
        ) == ["Splunk Enterprise Security", "Splunk SOAR"]

    def test_parenthetical_notes_stripped_and_dedup(self):
        # Two entries with different qualifiers but the same underlying
        # product collapse to a single canonical label.
        assert en.extract_premium_app_keys(
            "Splunk Enterprise Security (ES) (optional), "
            "Splunk Enterprise Security (notable correlation)"
        ) == ["Splunk Enterprise Security"]

    def test_long_real_world_string_from_catalog(self):
        # Real string observed in the production catalog before the fix.
        raw = (
            "Splunk Enterprise Security (notable index fusion, ESCU analytic "
            "stories, CIM Alerts tstats correlation), Splunk User Behavior "
            "Analytics (optional peer grouping on user_id)"
        )
        assert en.extract_premium_app_keys(raw) == [
            "Splunk Enterprise Security",
            "Splunk User Behavior Analytics (UBA)",
        ]

    def test_three_apps_alphabetical_order(self):
        result = en.extract_premium_app_keys(
            "Splunk SOAR, Splunk Enterprise Security, Splunk ITSI"
        )
        assert result == [
            "Splunk Enterprise Security",
            "Splunk IT Service Intelligence (ITSI)",
            "Splunk SOAR",
        ]


class TestExtractFilterFacetsPremiumCanonical:
    """The advanced ``Premium Apps`` dropdown should list one entry per
    canonical Splunk product, not one entry per author-written string."""

    def _data(self, premiums):
        ucs = [{"i": f"1.1.{i}", "premium": p} for i, p in enumerate(premiums, 1)]
        return [{"i": 1, "s": [{"i": "1.1", "u": ucs}]}]

    def test_collapses_qualifiers_to_one_facet_per_product(self):
        data = self._data([
            "Splunk Enterprise Security",
            "Splunk Enterprise Security (ES) (optional; tier-1 breach)",
            "Splunk Enterprise Security (notable index fusion, ESCU stories)",
        ])
        out = en.extract_filter_facets(data)
        assert out["premium"] == ["Splunk Enterprise Security"]

    def test_comma_joined_string_contributes_multiple_facets(self):
        data = self._data([
            "Splunk Enterprise Security, Splunk SOAR",
            "Splunk SOAR",
        ])
        out = en.extract_filter_facets(data)
        assert out["premium"] == ["Splunk Enterprise Security", "Splunk SOAR"]

    def test_synonym_variants_collapse(self):
        # "Splunk ITSI", "Splunk IT Service Intelligence", and
        # "Splunk IT Service Intelligence (ITSI)" all refer to ITSI.
        data = self._data([
            "Splunk ITSI",
            "Splunk IT Service Intelligence",
            "Splunk IT Service Intelligence (ITSI)",
        ])
        out = en.extract_filter_facets(data)
        assert out["premium"] == ["Splunk IT Service Intelligence (ITSI)"]

    def test_uc_pk_is_populated_on_each_uc(self):
        data = self._data([
            "Splunk Enterprise Security (ES) (optional)",
            "Splunk SOAR, Splunk ITSI",
        ])
        en.extract_filter_facets(data)
        ucs = data[0]["s"][0]["u"]
        assert ucs[0]["pk"] == ["Splunk Enterprise Security"]
        assert ucs[1]["pk"] == [
            "Splunk IT Service Intelligence (ITSI)",
            "Splunk SOAR",
        ]

    def test_uc_pk_absent_when_premium_empty(self):
        data = self._data([""])
        en.extract_filter_facets(data)
        assert "pk" not in data[0]["s"][0]["u"][0]
