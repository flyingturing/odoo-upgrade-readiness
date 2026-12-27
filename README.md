# Upgrade Readiness Check by VersionBridge

Free Odoo module that helps administrators see which installed modules are custom, and how many well-known upgrade-break patterns those modules still contain.

This is a **quick heuristic**, not a full upgrade analysis. It reads module source on disk, counts a handful of patterns, and shows a simple risk hint. It does not execute module code, does not change data, and makes **no network calls**.

**Get a full, verified upgrade analysis and auto-fixes with a free VersionBridge scan:** [https://www.versionbridge.com](https://www.versionbridge.com)

VersionBridge scans custom Odoo modules for breaking changes between versions (15–19 to 18/19/20, Community and Enterprise), auto-fixes most Python/XML changes with AI, and verifies on a real Odoo server. Free scan; plans from EUR 49/month.

## What the module does

- Adds **Upgrade Readiness** for Settings administrators (Settings menu, Technical menu in debug mode, and a small app menu).
- Lists every installed module that is **not** an official Odoo module (author is not `Odoo S.A.` and the module is not in the standard addons paths).
- Shows name, technical name, version, author, heuristic hit count, and a simple risk hint.
- Statically scans each custom module for patterns such as:
  - `attrs=` / `states=` in XML views
  - `<tree>` vs `<list>` and `view_mode` containing `tree`
  - `name_get` / `_name_search` overrides
  - `@api.multi` / `@api.one`
  - `track_visibility`
  - old `_columns`
  - a few later-series leftovers (`user_has_groups`, `check_access_rights`, `type='json'`, `_sql_constraints`)
- Labels the result clearly as a heuristic.

## Install

1. Copy the `versionbridge_upgrade_readiness` folder onto the Odoo addons path.
2. Update the Apps list.
3. Install **Upgrade Readiness Check by VersionBridge**.
4. Open **Upgrade Readiness** as a Settings administrator.

Use the branch that matches your Odoo series:

| Odoo | Git branch | Manifest version |
| --- | --- | --- |
| 17.0 | `17.0` | `17.0.1.0.0` |
| 18.0 | `18.0` | `18.0.1.0.0` |
| 19.0 | `19.0` (and `main`) | `19.0.1.0.0` |

On the Odoo Apps Store, register this repository once per series with:

```text
ssh://git@github.com/flyingturing/odoo-upgrade-readiness#17.0
ssh://git@github.com/flyingturing/odoo-upgrade-readiness#18.0
ssh://git@github.com/flyingturing/odoo-upgrade-readiness#19.0
```

## Command-line tool

A pip-installable CLI lives in [`cli/`](cli/) on `main` only, so the Odoo Apps branches (`17.0`, `18.0`, `19.0`) stay module-only.

```bash
pip install odoo-upgrade-readiness
odoo-upgrade-readiness /path/to/custom_addons --target 19
```

It walks an addons folder, finds custom modules, and prints the same kind of heuristic hit counts and risk hints as the Odoo report. See [cli/README.md](cli/README.md) for install, usage, and example output.

## Full analysis with VersionBridge

The in-Odoo report is intentionally small. For a verified list of breaking changes, effort and cost estimates, AI auto-fixes, and a check on a real Odoo server, run a free scan at [https://www.versionbridge.com](https://www.versionbridge.com).

## Honest limits

- Pattern counts can include comments, strings, or unused files.
- A module with zero hits can still break on upgrade.
- A module with many hits may still upgrade cleanly after review.
- Official Odoo modules are excluded; third-party and in-house modules are included.
- The scan never uploads code and never contacts VersionBridge.

## License

LGPL-3. See [LICENSE](LICENSE).

## Author

VersionBridge (maker Nord Seek)  
Support: [partners@versionbridge.com](mailto:partners@versionbridge.com)  
Website: [https://www.versionbridge.com](https://www.versionbridge.com)
