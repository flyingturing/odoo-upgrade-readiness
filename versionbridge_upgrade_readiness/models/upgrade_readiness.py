# -*- coding: utf-8 -*-
from odoo import api, fields, models, release
from odoo.modules.module import get_module_path

from .scanner import (
    VERSIONBRIDGE_URL,
    is_official_module,
    official_addon_roots,
    parse_series,
    pattern_help_lines,
    scan_module_path,
)


class VersionbridgeUpgradeReadiness(models.TransientModel):
    _name = "versionbridge.upgrade.readiness"
    _description = "Upgrade Readiness Check"

    odoo_version = fields.Char(string="Odoo series", readonly=True)
    custom_module_count = fields.Integer(string="Custom module count", readonly=True)
    total_hits = fields.Integer(string="Heuristic hits", readonly=True)
    high_risk_count = fields.Integer(string="High-risk modules", readonly=True)
    heuristic_note = fields.Text(string="About this scan", readonly=True)
    pattern_help = fields.Text(string="Patterns counted", readonly=True)
    versionbridge_url = fields.Char(
        string="VersionBridge",
        default=VERSIONBRIDGE_URL,
        readonly=True,
    )
    line_ids = fields.One2many(
        "versionbridge.upgrade.readiness.line",
        "wizard_id",
        string="Custom modules",
        readonly=True,
    )

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        values.update(self._prepare_report_values())
        return values

    @api.model
    def _official_roots(self):
        import odoo.modules.module as odoo_module
        return official_addon_roots(odoo_module.__file__)

    @api.model
    def _installed_custom_modules(self):
        Module = self.env["ir.module.module"].sudo()
        installed = Module.search([("state", "=", "installed")], order="name")
        roots = self._official_roots()
        custom = Module.browse()
        for module in installed:
            path = get_module_path(module.name, display_warning=False)
            if is_official_module(module.author, path, roots):
                continue
            custom |= module
        return custom

    @api.model
    def _prepare_report_values(self):
        series_label = release.serie or release.version
        series = parse_series(series_label)
        lines = []
        total_hits = 0
        high_risk = 0
        for module in self._installed_custom_modules():
            path = get_module_path(module.name, display_warning=False)
            scan = scan_module_path(path, series)
            total_hits += scan["hit_count"]
            if scan["risk_hint"].startswith("High"):
                high_risk += 1
            lines.append((0, 0, {
                "module_name": module.name,
                "shortdesc": module.shortdesc or module.name,
                "installed_version": module.latest_version or module.installed_version or "",
                "author": module.author or "",
                "module_path": path or "",
                "hit_count": scan["hit_count"],
                "files_scanned": scan["files_scanned"],
                "risk_hint": scan["risk_hint"],
                "pattern_summary": scan["pattern_summary"] or "",
            }))
        help_lines = pattern_help_lines(series)
        return {
            "odoo_version": series_label,
            "custom_module_count": len(lines),
            "total_hits": total_hits,
            "high_risk_count": high_risk,
            "heuristic_note": (
                "This is a quick, read-only heuristic. It lists installed modules "
                "that are not official Odoo modules and counts a handful of "
                "well-known version-break patterns in their source on disk. "
                "It does not execute code, does not call the network, and is not "
                "a full upgrade analysis. Get a full, verified upgrade analysis "
                "and auto-fixes with a free VersionBridge scan at %s."
                % VERSIONBRIDGE_URL
            ),
            "pattern_help": "\n".join("• %s" % line for line in help_lines),
            "versionbridge_url": VERSIONBRIDGE_URL,
            "line_ids": lines,
        }

    def action_refresh(self):
        self.ensure_one()
        values = self._prepare_report_values()
        self.line_ids.unlink()
        self.write(values)
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_open_versionbridge(self):
        return {
            "type": "ir.actions.act_url",
            "url": VERSIONBRIDGE_URL,
            "target": "new",
        }


class VersionbridgeUpgradeReadinessLine(models.TransientModel):
    _name = "versionbridge.upgrade.readiness.line"
    _description = "Upgrade Readiness Check Line"
    _order = "hit_count desc, module_name"

    wizard_id = fields.Many2one(
        "versionbridge.upgrade.readiness",
        required=True,
        ondelete="cascade",
    )
    module_name = fields.Char(string="Technical name", readonly=True)
    shortdesc = fields.Char(string="Module", readonly=True)
    installed_version = fields.Char(string="Version", readonly=True)
    author = fields.Char(string="Author", readonly=True)
    module_path = fields.Char(string="Path", readonly=True)
    hit_count = fields.Integer(string="Heuristic hits", readonly=True)
    files_scanned = fields.Integer(string="Files scanned", readonly=True)
    risk_hint = fields.Char(string="Risk hint", readonly=True)
    pattern_summary = fields.Text(string="Pattern hits", readonly=True)
