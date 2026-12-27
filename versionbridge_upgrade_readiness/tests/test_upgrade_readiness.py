# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.versionbridge_upgrade_readiness.models.scanner import VERSIONBRIDGE_URL


@tagged("post_install", "-at_install")
class TestUpgradeReadinessReport(TransactionCase):

    def test_report_lists_custom_modules_and_skips_official(self):
        wizard = self.env["versionbridge.upgrade.readiness"].create({})
        # default_get is not used by create(); refresh fills the report.
        wizard.action_refresh()
        self.assertTrue(wizard.odoo_version)
        self.assertEqual(wizard.versionbridge_url, VERSIONBRIDGE_URL)
        self.assertIn("heuristic", (wizard.heuristic_note or "").lower())
        self.assertIn("versionbridge.com", wizard.heuristic_note or "")
        technical_names = wizard.line_ids.mapped("module_name")
        self.assertNotIn("base", technical_names)
        self.assertIn("versionbridge_upgrade_readiness", technical_names)
        line = wizard.line_ids.filtered(lambda l: l.module_name == "versionbridge_upgrade_readiness")
        self.assertTrue(line)
        self.assertEqual(line.author, "VersionBridge")
        self.assertGreaterEqual(line.files_scanned, 1)

    def test_default_get_runs_scan(self):
        values = self.env["versionbridge.upgrade.readiness"].default_get([
            "odoo_version",
            "custom_module_count",
            "line_ids",
            "heuristic_note",
        ])
        self.assertTrue(values.get("odoo_version"))
        self.assertGreaterEqual(values.get("custom_module_count", 0), 1)
        self.assertTrue(values.get("line_ids"))

    def test_non_admin_cannot_read_report(self):
        group_field = "group_ids" if "group_ids" in self.env["res.users"]._fields else "groups_id"
        user = self.env["res.users"].create({
            "name": "Readiness User",
            "login": "readiness_user_no_settings",
            group_field: [(6, 0, [self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(AccessError):
            self.env["versionbridge.upgrade.readiness"].with_user(user).create({})
