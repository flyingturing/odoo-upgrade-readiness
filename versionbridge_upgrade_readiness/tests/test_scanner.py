# -*- coding: utf-8 -*-
import os
import tempfile

from odoo.tests.common import TransactionCase, tagged

from odoo.addons.versionbridge_upgrade_readiness.models.scanner import (
    is_official_author,
    is_official_module,
    is_under_roots,
    parse_series,
    patterns_for_series,
    risk_hint,
    scan_module_path,
)


@tagged("post_install", "-at_install")
class TestUpgradeReadinessScanner(TransactionCase):

    def test_official_author_detection(self):
        self.assertTrue(is_official_author("Odoo S.A."))
        self.assertTrue(is_official_author("Odoo S.A"))
        self.assertTrue(is_official_author("odoo sa"))
        self.assertFalse(is_official_author("VersionBridge"))
        self.assertFalse(is_official_author("Odoo Community Association (OCA)"))
        self.assertFalse(is_official_author(""))
        self.assertFalse(is_official_author(None))

    def test_path_under_standard_addons(self):
        with tempfile.TemporaryDirectory() as root:
            official = os.path.join(root, "addons")
            custom = os.path.join(root, "custom_addons")
            os.makedirs(os.path.join(official, "sale"))
            os.makedirs(os.path.join(custom, "my_module"))
            self.assertTrue(is_under_roots(os.path.join(official, "sale"), [official]))
            self.assertFalse(is_under_roots(os.path.join(custom, "my_module"), [official]))
            self.assertTrue(is_official_module("Someone", os.path.join(official, "sale"), [official]))
            self.assertFalse(is_official_module("Acme", os.path.join(custom, "my_module"), [official]))
            self.assertTrue(is_official_module("Odoo S.A.", os.path.join(custom, "my_module"), [official]))

    def test_scan_counts_known_patterns(self):
        with tempfile.TemporaryDirectory() as module_path:
            models_dir = os.path.join(module_path, "models")
            views_dir = os.path.join(module_path, "views")
            os.makedirs(models_dir)
            os.makedirs(views_dir)
            with open(os.path.join(models_dir, "legacy.py"), "w", encoding="utf-8") as handle:
                handle.write(
                    "from odoo import api, models\n"
                    "class Legacy(models.Model):\n"
                    "    _name = 'x.legacy'\n"
                    "    _columns = {}\n"
                    "    @api.multi\n"
                    "    def name_get(self):\n"
                    "        return []\n"
                    "    def _name_search(self, name):\n"
                    "        return []\n"
                    "    track_visibility = 'onchange'\n"
                )
            with open(os.path.join(views_dir, "legacy.xml"), "w", encoding="utf-8") as handle:
                handle.write(
                    "<odoo>\n"
                    "  <record id='v' model='ir.ui.view'>\n"
                    "    <field name='arch' type='xml'>\n"
                    "      <tree string='X'>\n"
                    "        <field name='name' attrs=\"{'invisible': [('a','=',1)]}\"/>\n"
                    "      </tree>\n"
                    "    </field>\n"
                    "    <field name='view_mode'>tree,form</field>\n"
                    "  </record>\n"
                    "</odoo>\n"
                )
            result = scan_module_path(module_path, 17)
            self.assertTrue(result["source_found"])
            self.assertGreaterEqual(result["hit_count"], 6)
            self.assertGreaterEqual(result["hits_by_pattern"].get("api_multi_one", 0), 1)
            self.assertGreaterEqual(result["hits_by_pattern"].get("name_get", 0), 1)
            self.assertGreaterEqual(result["hits_by_pattern"].get("attrs_states", 0), 1)
            self.assertGreaterEqual(result["hits_by_pattern"].get("tree_tag", 0), 1)
            self.assertIn("heuristic", result["risk_hint"].lower())

    def test_missing_source(self):
        result = scan_module_path("/no/such/module/path", 19)
        self.assertFalse(result["source_found"])
        self.assertEqual(result["hit_count"], 0)
        self.assertIn("not found", result["risk_hint"])

    def test_risk_hint_bands(self):
        self.assertIn("Low", risk_hint(0, True))
        self.assertIn("Medium", risk_hint(3, True))
        self.assertIn("High", risk_hint(9, True))

    def test_series_patterns(self):
        keys_17 = {p["key"] for p in patterns_for_series(17)}
        keys_19 = {p["key"] for p in patterns_for_series(19)}
        self.assertIn("tree_tag", keys_17)
        self.assertIn("attrs_states", keys_17)
        self.assertIn("route_type_json", keys_19)
        self.assertEqual(parse_series("18.0.1.0.0"), 18)

    def test_scan_skips_tests_directory(self):
        with tempfile.TemporaryDirectory() as module_path:
            tests_dir = os.path.join(module_path, "tests")
            os.makedirs(tests_dir)
            with open(os.path.join(tests_dir, "test_legacy.py"), "w", encoding="utf-8") as handle:
                handle.write("track_visibility = 'onchange'\n_columns = {}\n")
            with open(os.path.join(module_path, "models.py"), "w", encoding="utf-8") as handle:
                handle.write("from odoo import models\n")
            result = scan_module_path(module_path, 19)
            self.assertTrue(result["source_found"])
            self.assertEqual(result["hit_count"], 0)
