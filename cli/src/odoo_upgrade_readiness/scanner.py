"""Read-only static scan helpers, ported from the Odoo Upgrade Readiness module.

These helpers never import Odoo and never open network connections. They walk
module source on disk and count a handful of well-known version-break patterns.
The result is a quick heuristic, not a full compatibility analysis.
"""
from __future__ import annotations

import ast
import os
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

VERSIONBRIDGE_URL = "https://www.versionbridge.com"
FOOTER = (
    "Quick heuristic only. For a full, verified upgrade analysis with auto-fixes, "
    "run a free scan at https://www.versionbridge.com"
)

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

_OFFICIAL_AUTHOR_MARKERS = (
    "odoo s.a.",
    "odoo sa",
    "odoo s.a",
)

SUPPORTED_TARGETS = (17, 18, 19, 20)
DEFAULT_TARGET = 19


def is_official_author(author: Optional[str]) -> bool:
    """Return True when the manifest author is Odoo S.A. (or a close variant)."""
    if not author:
        return False
    lowered = " ".join(author.lower().split())
    if any(marker in lowered for marker in _OFFICIAL_AUTHOR_MARKERS):
        return True
    compact = lowered.replace(".", "").replace(" ", "")
    return compact in {"odoosa", "odoo"}


def _pattern(key: str, label: str, regex: str, extensions: Sequence[str], applies_from: int) -> Dict:
    return {
        "key": key,
        "label": label,
        "regex": re.compile(regex, re.MULTILINE),
        "extensions": frozenset(extensions),
        "applies_from": applies_from,
    }


# Same heuristic family as versionbridge_upgrade_readiness/models/scanner.py,
# plus groups_id (renamed to group_ids in 19.0). ``applies_from`` is the first
# target series where a leftover hit is a breaking or upcoming change.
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
        18,
    ),
    _pattern(
        "view_mode_tree",
        "view_mode containing tree (must become list in 18.0)",
        r"""(?:view_mode["']?\s*[:=]\s*["'][^"']*\btree\b)|(?:name=["']view_mode["'][^>]*>[^<]*\btree\b)""",
        (".xml", ".py", ".csv"),
        18,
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
        18,
    ),
    _pattern(
        "user_has_groups",
        "Legacy group-check helper (removed in 18.0)",
        r"\buser_has_groups\s*\(",
        (".py",),
        18,
    ),
    _pattern(
        "check_access_rights",
        "Legacy access-check helpers (deprecated in 18.0)",
        r"\bcheck_access_(rights|rule)\s*\(",
        (".py",),
        18,
    ),
    _pattern(
        "route_type_json",
        "Legacy JSON HTTP route type (changed in 19.0)",
        r"""type\s*=\s*['"]json['"]""",
        (".py",),
        19,
    ),
    _pattern(
        "sql_constraints",
        "Legacy SQL constraint list (rewritten in 19.0)",
        r"\b_sql_constraints\s*=",
        (".py",),
        19,
    ),
    _pattern(
        "groups_id",
        "Legacy groups_id field (renamed to group_ids in 19.0)",
        r"\bgroups_id\b",
        (".py", ".xml", ".csv"),
        19,
    ),
)


def patterns_for_target(target: int) -> Tuple[Dict, ...]:
    """Return heuristic patterns that matter when upgrading to ``target``."""
    return tuple(p for p in _ALL_PATTERNS if target >= p["applies_from"])


def parse_series(version: str) -> int:
    """Extract the major series from strings like '19.0' or '19.0.1.0.0'."""
    if not version:
        return DEFAULT_TARGET
    head = str(version).split(".", 1)[0]
    try:
        return int(head)
    except ValueError:
        return DEFAULT_TARGET


def risk_hint(hit_count: int, source_found: bool) -> str:
    if not source_found:
        return "Unknown — module source not found on disk"
    if hit_count <= 0:
        return "Low — no heuristic hits"
    if hit_count <= 4:
        return "Medium — a few heuristic hits"
    return "High — several heuristic hits"


def read_manifest(module_path: str) -> Optional[Dict]:
    """Parse ``__manifest__.py`` without executing it. Returns None on failure."""
    manifest_path = os.path.join(module_path, "__manifest__.py")
    if not os.path.isfile(manifest_path):
        return None
    try:
        with open(manifest_path, "r", encoding="utf-8", errors="replace") as handle:
            source = handle.read()
    except OSError:
        return None
    try:
        tree = ast.parse(source, filename=manifest_path)
    except SyntaxError:
        return _manifest_from_regex(source)
    for node in tree.body:
        value = None
        if isinstance(node, ast.Expr):
            value = node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            value = node.value
        if isinstance(value, ast.Dict):
            try:
                parsed = ast.literal_eval(value)
            except (ValueError, TypeError):
                return _manifest_from_regex(source)
            if isinstance(parsed, dict):
                return parsed
    return _manifest_from_regex(source)


def _manifest_from_regex(source: str) -> Dict:
    """Best-effort fallback when the manifest is not a literal dict."""
    result = {}
    for key in ("name", "version", "author"):
        match = re.search(
            r"""['"]%s['"]\s*:\s*['"]([^'"]*)['"]""" % key,
            source,
        )
        if match:
            result[key] = match.group(1)
    return result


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


def scan_module_path(module_path: Optional[str], target: int) -> Dict:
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

    patterns = patterns_for_target(target)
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


def find_module_dirs(root: str) -> List[str]:
    """Return module directories under ``root`` (folders that contain __manifest__.py).

    If ``root`` itself is a module, return just that directory. Nested modules
    inside a found module are not walked separately.
    """
    root = os.path.abspath(root)
    if os.path.isfile(os.path.join(root, "__manifest__.py")):
        return [root]

    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name for name in dirnames
            if name not in SKIP_DIR_NAMES and not name.startswith(".")
        ]
        if "__manifest__.py" in filenames:
            found.append(dirpath)
            dirnames[:] = []
    found.sort()
    return found


def scan_addons(root: str, target: int, include_official: bool = False) -> List[Dict]:
    """Walk an addons path and scan custom modules."""
    results = []
    for module_path in find_module_dirs(root):
        manifest = read_manifest(module_path) or {}
        author = manifest.get("author") or ""
        if not include_official and is_official_author(author):
            continue
        technical_name = os.path.basename(module_path.rstrip(os.sep))
        scan = scan_module_path(module_path, target)
        results.append({
            "technical_name": technical_name,
            "name": manifest.get("name") or technical_name,
            "version": str(manifest.get("version") or ""),
            "author": author,
            "path": module_path,
            "hit_count": scan["hit_count"],
            "files_scanned": scan["files_scanned"],
            "risk_hint": scan["risk_hint"],
            "hits_by_pattern": scan["hits_by_pattern"],
            "pattern_summary": scan["pattern_summary"],
            "source_found": scan["source_found"],
        })
    results.sort(key=lambda row: (-row["hit_count"], row["technical_name"]))
    return results
