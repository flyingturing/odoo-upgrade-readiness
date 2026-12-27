# odoo-upgrade-readiness

Command-line heuristic scan of custom Odoo addons. It walks an addons folder, finds modules (`__manifest__.py`), reads name, version, and author, and counts well-known upgrade-break patterns in Python, XML, and CSV.

This is a **quick heuristic**, not a full upgrade analysis. It never executes module code and makes **no network calls**. Pure Python standard library, Python 3.9+.

## Install

```bash
pip install odoo-upgrade-readiness
```

## Usage

```bash
odoo-upgrade-readiness PATH [--target 17|18|19|20] [--json]
```

- `PATH` is an addons folder, or a single module folder that contains `__manifest__.py`.
- `--target` is the Odoo series you plan to upgrade to (default: `19`). Patterns that only break on later series are counted only when they apply to that target.
- `--json` prints machine-readable results.

Modules whose manifest author is Odoo S.A. are skipped. Pass `--include-official` to scan them too.

Patterns counted include:

- `attrs=` / `states=` in XML views (17+)
- `<tree>` vs `<list>` and `view_mode` containing `tree` (18+)
- `name_get` / `_name_search`
- `@api.multi` / `@api.one`
- `track_visibility`
- old `_columns`
- `groups_id` (renamed to `group_ids` in 19.0)
- `_sql_constraints` (rewritten in 19.0)
- a few related leftovers (`user_has_groups`, `check_access_rights`, `type='json'`)

## Example output

```text
$ odoo-upgrade-readiness ./custom_addons --target 19
Odoo upgrade readiness (heuristic)  target=19
Path: /path/to/custom_addons

Module       Name         Version     Author     Hits  Risk
-----------  -----------  ----------  ---------  ----  -----------------------------
acme_legacy  Acme Legacy  16.0.1.0.0  Acme Corp    11  High — several heuristic hits
acme_clean   Acme Clean   19.0.1.0.0  Acme Corp     0  Low — no heuristic hits

2 custom modules, 11 heuristic hits, 1 high-risk.

Quick heuristic only. For a full, verified upgrade analysis with auto-fixes, run a free scan at https://www.versionbridge.com
```

Hit counts can include comments, strings, or unused files. Zero hits does not mean the upgrade is safe. Many hits does not mean the upgrade is impossible.

## Full analysis with VersionBridge

The CLI is intentionally small. For a verified list of breaking changes, effort and cost estimates, AI auto-fixes, and a check on a real Odoo server, run a free scan at [https://www.versionbridge.com](https://www.versionbridge.com).

VersionBridge scans custom Odoo modules for breaking changes between versions (15–19 to 18/19/20, Community and Enterprise), auto-fixes most Python/XML changes with AI, and verifies on a real Odoo server. Free scan; plans from EUR 49/month.

Guides: [https://www.versionbridge.com/guides](https://www.versionbridge.com/guides)

## License

LGPL-3.0-or-later. See [LICENSE](LICENSE).

## Author

VersionBridge  
Website: [https://www.versionbridge.com](https://www.versionbridge.com)  
Source: [https://github.com/flyingturing/odoo-upgrade-readiness](https://github.com/flyingturing/odoo-upgrade-readiness)
