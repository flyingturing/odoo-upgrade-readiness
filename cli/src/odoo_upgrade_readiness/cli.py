"""Command-line entry point for odoo-upgrade-readiness."""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional, Sequence

from . import __version__
from .scanner import (
    DEFAULT_TARGET,
    FOOTER,
    SUPPORTED_TARGETS,
    scan_addons,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="odoo-upgrade-readiness",
        description=(
            "Walk an Odoo addons folder, find custom modules, and count "
            "well-known upgrade-break patterns. Quick heuristic only; "
            "no network calls."
        ),
    )
    parser.add_argument(
        "path",
        help="Addons folder, or a single module folder that contains __manifest__.py",
    )
    parser.add_argument(
        "--target",
        type=int,
        choices=SUPPORTED_TARGETS,
        default=DEFAULT_TARGET,
        metavar="{17,18,19,20}",
        help="Target Odoo series (default: %s)" % DEFAULT_TARGET,
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of a table",
    )
    parser.add_argument(
        "--include-official",
        action="store_true",
        help="Also scan modules whose manifest author is Odoo S.A.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s " + __version__,
    )
    return parser


def _truncate(value: str, width: int) -> str:
    if len(value) <= width:
        return value
    if width <= 1:
        return value[:width]
    return value[: width - 1] + "…"


def format_table(rows: Sequence[dict], path: str, target: int) -> str:
    headers = ("Module", "Name", "Version", "Author", "Hits", "Risk")
    table_rows = []
    for row in rows:
        table_rows.append((
            str(row["technical_name"]),
            str(row["name"]),
            str(row["version"] or "-"),
            str(row["author"] or "-"),
            str(row["hit_count"]),
            str(row["risk_hint"]),
        ))

    widths = [len(h) for h in headers]
    max_widths = (28, 32, 16, 24, 6, 40)
    for cells in table_rows:
        for i, cell in enumerate(cells):
            widths[i] = min(max(widths[i], len(cell)), max_widths[i])

    def fmt(cells: Sequence[str]) -> str:
        parts = []
        for i, cell in enumerate(cells):
            text = _truncate(cell, widths[i])
            if i == 4:
                parts.append(text.rjust(widths[i]))
            else:
                parts.append(text.ljust(widths[i]))
        return "  ".join(parts).rstrip()

    lines = [
        "Odoo upgrade readiness (heuristic)  target=%s" % target,
        "Path: %s" % path,
        "",
        fmt(headers),
        "  ".join("-" * w for w in widths),
    ]
    if table_rows:
        lines.extend(fmt(cells) for cells in table_rows)
    else:
        lines.append("(no custom modules found)")

    total_hits = sum(int(row["hit_count"]) for row in rows)
    high_risk = sum(1 for row in rows if str(row["risk_hint"]).startswith("High"))
    lines.extend([
        "",
        "%s custom module%s, %s heuristic hit%s, %s high-risk."
        % (
            len(rows),
            "" if len(rows) == 1 else "s",
            total_hits,
            "" if total_hits == 1 else "s",
            high_risk,
        ),
        "",
        FOOTER,
    ])
    return "\n".join(lines) + "\n"


def format_json(rows: Sequence[dict], path: str, target: int) -> str:
    payload = {
        "path": path,
        "target": target,
        "heuristic": True,
        "modules": list(rows),
        "custom_module_count": len(rows),
        "total_hits": sum(int(row["hit_count"]) for row in rows),
        "footer": FOOTER,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    path = os.path.abspath(args.path)
    if not os.path.exists(path):
        parser.error("path does not exist: %s" % args.path)
    if not os.path.isdir(path):
        parser.error("path is not a directory: %s" % args.path)

    rows = scan_addons(path, args.target, include_official=args.include_official)
    if args.json:
        sys.stdout.write(format_json(rows, path, args.target))
    else:
        sys.stdout.write(format_table(rows, path, args.target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
