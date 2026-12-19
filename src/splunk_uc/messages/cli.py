"""CLI: ``python -m splunk_uc extract-messages``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from splunk_uc.audits._uc_walk import REPO

from splunk_uc.messages.extract_openssh import write_openssh_messages
from splunk_uc.messages.extract_systemd import write_systemd_messages
from splunk_uc.messages.extract_optional import write_optional_linux_messages
from splunk_uc.messages.ta_map import try_map_nix_ta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract troubleshooting message JSON from upstream sources.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO / "content" / "messages",
        help="Root content/messages directory",
    )
    parser.add_argument(
        "--systemd-tag",
        default="v257",
        help="systemd git tag for catalog/systemd.catalog.in",
    )
    parser.add_argument(
        "--skip-openssh",
        action="store_true",
        help="Do not fetch OpenSSH sources",
    )
    parser.add_argument(
        "--skip-systemd",
        action="store_true",
        help="Do not fetch systemd catalog",
    )
    parser.add_argument(
        "--optional-linux",
        action="store_true",
        help="Harvest sudo, pam_unix, scoped kernel strings (Phase 6 sources)",
    )
    parser.add_argument(
        "--ta-map",
        action="store_true",
        help="Augment messages with ta-mapped evidence when Splunk_TA_nix exists in external/",
    )
    args = parser.parse_args(argv)
    out: Path = args.out
    total = 0
    if not args.skip_systemd:
        n = write_systemd_messages(out, tag=args.systemd_tag)
        print(f"systemd catalog: {n} messages")
        total += n
    if not args.skip_openssh:
        n = write_openssh_messages(out)
        print(f"openssh sources: {n} messages")
        total += n
    if args.optional_linux:
        n = write_optional_linux_messages(out)
        print(f"optional linux (sudo/pam/kernel): {n} messages")
        total += n
    if args.ta_map:
        mapped = try_map_nix_ta(out, repo_root=REPO)
        print(f"ta-mapped updates: {mapped} messages")
    print(f"total new/updated extractions this run: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())