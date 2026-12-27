# -*- coding: utf-8 -*-
"""Read-only static scan helpers for Upgrade Readiness.

These helpers never import Odoo and never open network connections. They walk
module source on disk and count a handful of well-known version-break patterns.
The result is a quick heuristic, not a full compatibility analysis.
"""
from __future__ import annotations

import os
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSIONBRIDGE_URL = "https://www.versionbridge.com"

# Skip bulky or non-source trees. Views live in XML under the module root.
SKIP_DIR_NAMES = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    "__pycache__",
    "node_modules",
    "i18n",
    "i18n_extra",
    "static",
    "lib",
    "libs",
    "vendor",
    "tests",
    "test",
    "doc",
    "docs",
})

SCAN_EXTENSIONS = frozenset({".py", ".xml", ".csv"})
MAX_FILE_BYTES = 1_000_000
MAX_FILES_PER_MODULE = 4000

# Official Odoo authors as they appear in manifests.
_OFFICIAL_AUTHOR_MARKERS = (
    "odoo s.a.",
    "odoo sa",
    "odoo s.a",
)


def is_official_author(author: Optional[str]) -> bool:
    """Return True when the manifest author is Odoo S.A. (or a close variant)."""
    if not author:
        return False
    lowered = " ".join(author.lower().split())
    if any(marker in lowered for marker in _OFFICIAL_AUTHOR_MARKERS):
        return True
    compact = lowered.replace(".", "").replace(" ", "")
    return compact in {"odoosa", "odoo"}


def official_addon_roots(odoo_file: Optional[str], extra_roots: Optional[Sequence[str]] = None) -> List[str]:
    """Return real paths of addons trees that ship with Odoo Community."""
    roots = []
    if not odoo_file:
        return list(extra_roots or [])
    odoo_pkg = os.path.dirname(os.path.realpath(odoo_file))
    candidates = [
        os.path.join(odoo_pkg, "addons"),
        os.path.join(os.path.dirname(odoo_pkg), "addons"),
        os.path.join(os.path.dirname(odoo_pkg), "odoo", "addons"),
    ]
    if extra_roots:
        candidates.extend(extra_roots)
    seen = set()
    for path in candidates:
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        if os.path.isdir(real):
            roots.append(real)
    return roots


def is_under_roots(module_path: Optional[str], roots: Iterable[str]) -> bool:
    if not module_path:
        return False
    real_module = os.path.realpath(module_path)
    for root in roots:
        real_root = os.path.realpath(root)
        try:
            common = os.path.commonpath([real_module, real_root])
        except ValueError:
            continue
        if common == real_root:
            return True
    return False


def is_official_module(
    author: Optional[str],
    module_path: Optional[str],
    official_roots: Sequence[str],
) -> bool:
    """Official if authored by Odoo S.A. or stored in a standard addons path."""
    if is_official_author(author):
        return True
    return is_under_roots(module_path, official_roots)


def _pattern(key: str, label: str, regex: str, extensions: Sequence[str], applies_from: int) -> Dict:
    return {
        "key": key,
        "label": label,
        "regex": re.compile(regex, re.MULTILINE),
        "extensions": frozenset(extensions),
        "applies_from": applies_from,
    }


# Patterns that still matter on a given running series, looking ahead to later
# Odoo versions. ``applies_from`` is the first series where the hit is relevant
# as leftover or upcoming breakage.
_ALL_PATTERNS = (
    _pattern(
        "api_multi_one",
        "Old multi/one API decorators (removed years ago; leftover old API)",
        r"@api\.(multi|one)\b",
        (".py",),
        17,
    ),
    _pattern(
        "legacy_tracking_flag",
        "Legacy chatter visibility flag (replaced by tracking on fields)",
        r"\btrack_visibility\b",
        (".py",),
        17,
    ),
    _pattern(
        "old_columns",
        "Old ORM column dictionary (legacy API)",
        r"\b_columns\s*=",
        (".py",),
        17,
    ),
    _pattern(
        "attrs_states",
        "Legacy attrs/states view attributes (removed in 17.0)",
        r"""\b(attrs|states)\s*=""",
        (".xml",),
        17,
    ),
    _pattern(
        "tree_tag",
        "<tree> views (renamed to <list> in 18.0)",
        r"<tree(\s|>|/)",
        (".xml",),
        17,
    ),
    _pattern(
        "view_mode_tree",
        "view_mode containing tree (must become list in 18.0)",
        r"""view_mode["']?\s*[:=]\s*["'][^"']*\btree\b""",
        (".xml", ".py", ".csv"),
        17,
    ),
    _pattern(
        "name_get",
        "Display-name method override (deprecated in 17.0, removed in 18.0)",
        r"\bdef\s+name_get\s*\(",
        (".py",),
        17,
    ),
    _pattern(
        "name_search_old",
        "Legacy name-search override (removed in 18.0)",
        r"\bdef\s+_name_search\s*\(",
        (".py",),
        17,
    ),
    _pattern(
        "user_has_groups",
        "Legacy group-check helper (removed in 18.0)",
        r"\buser_has_groups\s*\(",
        (".py",),
        17,
    ),
    _pattern(
        "check_access_rights",
        "Legacy access-check helpers (deprecated in 18.0)",
        r"\bcheck_access_(rights|rule)\s*\(",
        (".py",),
        17,
    ),
    _pattern(
        "route_type_json",
        "Legacy JSON HTTP route type (changed in 19.0)",
        r"""type\s*=\s*['"]json['"]""",
        (".py",),
        18,
    ),
    _pattern(
        "sql_constraints",
        "Legacy SQL constraint list (rewritten in later series)",
        r"\b_sql_constraints\s*=",
        (".py",),
        18,
    ),
)


def patterns_for_series(series: int) -> Tuple[Dict, ...]:
    """Return the heuristic patterns that apply to a running Odoo series.

    A pattern is included when it already matters on this series, or when it
    becomes a breaking change on the next series.
    """
    return tuple(p for p in _ALL_PATTERNS if series >= (p["applies_from"] - 1))


def parse_series(version: str) -> int:
    """Extract the major series from strings like '19.0' or '19.0.1.0.0'."""
    if not version:
        return 19
    head = str(version).split(".", 1)[0]
    try:
        return int(head)
    except ValueError:
        return 19


def risk_hint(hit_count: int, source_found: bool) -> str:
    if not source_found:
        return "Unknown — module source not found on disk"
    if hit_count <= 0:
        return "Low — no heuristic hits"
    if hit_count <= 4:
        return "Medium — a few heuristic hits"
    return "High — several heuristic hits"


def _iter_source_files(module_path: str) -> Iterable[str]:
    count = 0
    for dirpath, dirnames, filenames in os.walk(module_path):
        dirnames[:] = [
            name for name in dirnames
            if name not in SKIP_DIR_NAMES and not name.startswith(".")
        ]
        for filename in filenames:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in SCAN_EXTENSIONS:
                continue
            full = os.path.join(dirpath, filename)
            try:
                if os.path.getsize(full) > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            yield full
            count += 1
            if count >= MAX_FILES_PER_MODULE:
                return


def scan_module_path(module_path: Optional[str], series: int) -> Dict:
    """Scan one module directory. Returns hit counts and a per-pattern breakdown."""
    empty = {
        "source_found": False,
        "hit_count": 0,
        "hits_by_pattern": {},
        "files_scanned": 0,
        "risk_hint": risk_hint(0, False),
        "pattern_summary": "",
    }
    if not module_path or not os.path.isdir(module_path):
        return empty

    patterns = patterns_for_series(series)
    hits_by_pattern = {p["key"]: 0 for p in patterns}
    files_scanned = 0

    for filepath in _iter_source_files(module_path):
        ext = os.path.splitext(filepath)[1].lower()
        try:
            with open(filepath, "r", encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError:
            continue
        files_scanned += 1
        for pattern in patterns:
            if ext not in pattern["extensions"]:
                continue
            hits_by_pattern[pattern["key"]] += len(pattern["regex"].findall(content))

    hit_count = sum(hits_by_pattern.values())
    summary_parts = [
        "%s: %s" % (p["label"], hits_by_pattern[p["key"]])
        for p in patterns
        if hits_by_pattern[p["key"]]
    ]
    return {
        "source_found": True,
        "hit_count": hit_count,
        "hits_by_pattern": hits_by_pattern,
        "files_scanned": files_scanned,
        "risk_hint": risk_hint(hit_count, True),
        "pattern_summary": "; ".join(summary_parts),
    }


def pattern_help_lines(series: int) -> List[str]:
    return [p["label"] for p in patterns_for_series(series)]
