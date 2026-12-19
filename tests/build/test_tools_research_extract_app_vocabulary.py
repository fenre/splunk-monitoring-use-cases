"""Unit coverage for ``tools/research/extract_app_vocabulary.py``."""

from __future__ import annotations

import tools.research.extract_app_vocabulary as x


class TestParseConf:
    def test_comments_continuations_and_repeated_stanzas(self) -> None:
        text = "# comment\n[a]\nk = 1 \\\n2\n[b]\nv=x\n[a]\nj = 3\n"
        conf = x.parse_conf(text)
        assert conf["a"] == {"k": "1 \n2", "j": "3"}
        assert conf["b"] == {"v": "x"}
        assert "default" not in conf


class TestRegexFieldNames:
    def test_named_groups_and_dynamic_keys(self) -> None:
        names, dynamic = x.regex_field_names(
            r"(?<user>\w+) (?P<src>\S+) (?<_KEY_1>\w+)=(?<_VAL_1>\w+)"
        )
        assert names == {"user", "src"}
        assert dynamic is True

    def test_lookbehind_is_not_a_group(self) -> None:
        names, dynamic = x.regex_field_names(r"(?<=x)(?<!y)(?<pid>\d+)")
        assert names == {"pid"}
        assert dynamic is False


class TestParseFieldalias:
    def test_comma_separated_pairs(self) -> None:
        expected = [("PID", "pid"), ("PPID", "ppid")]
        assert x.parse_fieldalias("PID AS pid,PPID AS ppid") == expected
        assert x.parse_fieldalias("PID AS pid, PPID ASNEW ppid") == expected


class TestSampleFieldNames:
    def test_json_events(self) -> None:
        names, count = x.sample_field_names('{"a": 1, "b": {"c": 2}, "d": [1, 2]}\n', "json", True)
        assert names == {"a", "b.c", "d{}"}
        assert count == 1

    def test_key_value_events_need_kv_mode_auto(self) -> None:
        line = "user=bob action=allowed\n"
        assert x.sample_field_names(line, "auto", True)[0] == {"user", "action"}
        assert x.sample_field_names(line, "none", True)[0] == set()


class TestRename:
    def test_renamed_stanza_fields_stay_on_the_old_name(self) -> None:
        files = {
            "TA-demo/default/app.conf": b"[launcher]\nversion = 1.0.0\n[ui]\nlabel = Demo\n",
            "TA-demo/default/props.conf": (
                b"[demo:legacy]\nrename = demo:events\nEXTRACT-old = (?<old_field>\\w+)\n"
                b"[demo:events]\nEXTRACT-user = user=(?<user>\\w+)\nFIELDALIAS-src = src_ip AS src\n"
            ),
        }
        record = x.AppExtractor("TA-demo/", files).run()
        legacy = record["sourcetypes"]["demo:legacy"]
        events = record["sourcetypes"]["demo:events"]
        assert legacy["renamedTo"] == "demo:events"
        assert "rename" in events["declaredBy"]
        assert {"user", "src"} <= set(events["fields"])
        assert "old_field" not in events["fields"]


class TestIsAddon:
    def test_technology_add_ons(self) -> None:
        windows = {
            "app": "Splunk_TA_windows",
            "splunkbaseId": 742,
            "sourcetypes": {"WinEventLog": {}},
        }
        assert x.is_addon(windows, {}) is True
        cloud = {"app": "CiscoSecurityCloud", "splunkbaseId": 7404, "sourcetypes": {"cisco:se": {}}}
        assert x.is_addon(cloud, {7404: "addon"}) is True
        assert x.is_addon(cloud, {7404: "app"}) is False

    def test_frameworks_unlisted_bundled_and_empty_apps_are_not_add_ons(self) -> None:
        sa = {"app": "SA-ldapsearch", "splunkbaseId": 1151, "sourcetypes": {"ldap": {}}}
        assert x.is_addon(sa, {1151: "addon"}) is False
        unlisted = {"app": "Splunk_TA_local", "splunkbaseId": None, "sourcetypes": {"x": {}}}
        assert x.is_addon(unlisted, {}) is False
        bundled = {
            "app": "TA-inner",
            "splunkbaseId": 1,
            "bundledIn": "outer",
            "sourcetypes": {"x": {}},
        }
        assert x.is_addon(bundled, {}) is False
        empty = {"app": "TA-empty", "splunkbaseId": 2, "sourcetypes": {}}
        assert x.is_addon(empty, {}) is False
