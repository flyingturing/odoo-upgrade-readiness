import os

from odoo_upgrade_readiness.scanner import (
    find_module_dirs,
    is_official_author,
    parse_series,
    patterns_for_target,
    read_manifest,
    risk_hint,
    scan_addons,
    scan_module_path,
)

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "addons")
LEGACY = os.path.join(FIXTURES, "acme_legacy")
CLEAN = os.path.join(FIXTURES, "acme_clean")


def test_official_author_detection():
    assert is_official_author("Odoo S.A.")
    assert is_official_author("Odoo S.A")
    assert is_official_author("odoo sa")
    assert not is_official_author("VersionBridge")
    assert not is_official_author("Odoo Community Association (OCA)")
    assert not is_official_author("")
    assert not is_official_author(None)


def test_read_manifest_fields():
    manifest = read_manifest(LEGACY)
    assert manifest["name"] == "Acme Legacy"
    assert manifest["version"] == "16.0.1.0.0"
    assert manifest["author"] == "Acme Corp"


def test_find_module_dirs_skips_folders_without_manifest():
    found = [os.path.basename(path) for path in find_module_dirs(FIXTURES)]
    assert "acme_legacy" in found
    assert "acme_clean" in found
    assert "official_sale" in found
    assert "not_a_module" not in found


def test_scan_legacy_counts_known_patterns():
    result = scan_module_path(LEGACY, 19)
    assert result["source_found"]
    assert result["hits_by_pattern"]["api_multi_one"] >= 1
    assert result["hits_by_pattern"]["name_get"] >= 1
    assert result["hits_by_pattern"]["attrs_states"] >= 1
    assert result["hits_by_pattern"]["tree_tag"] >= 1
    assert result["hits_by_pattern"]["view_mode_tree"] >= 1
    assert result["hits_by_pattern"]["legacy_tracking_flag"] >= 1
    assert result["hits_by_pattern"]["old_columns"] >= 1
    assert result["hits_by_pattern"]["sql_constraints"] >= 1
    assert result["hits_by_pattern"]["groups_id"] >= 1
    assert result["hit_count"] >= 8
    assert "High" in result["risk_hint"]


def test_scan_clean_module_has_no_hits():
    result = scan_module_path(CLEAN, 19)
    assert result["source_found"]
    assert result["hit_count"] == 0
    assert "Low" in result["risk_hint"]


def test_target_17_skips_tree_and_groups_id():
    keys = {p["key"] for p in patterns_for_target(17)}
    assert "attrs_states" in keys
    assert "name_get" in keys
    assert "tree_tag" not in keys
    assert "groups_id" not in keys
    assert "sql_constraints" not in keys
    result = scan_module_path(LEGACY, 17)
    assert "tree_tag" not in result["hits_by_pattern"]
    assert "groups_id" not in result["hits_by_pattern"]
    assert result["hits_by_pattern"]["attrs_states"] >= 1


def test_target_18_counts_tree_but_not_groups_id():
    keys = {p["key"] for p in patterns_for_target(18)}
    assert "tree_tag" in keys
    assert "groups_id" not in keys
    result = scan_module_path(LEGACY, 18)
    assert result["hits_by_pattern"]["tree_tag"] >= 1
    assert "groups_id" not in result["hits_by_pattern"]


def test_target_19_and_20_include_groups_id_and_sql_constraints():
    for target in (19, 20):
        keys = {p["key"] for p in patterns_for_target(target)}
        assert "groups_id" in keys
        assert "sql_constraints" in keys
        assert "tree_tag" in keys


def test_scan_addons_skips_official_authors():
    rows = scan_addons(FIXTURES, 19)
    names = {row["technical_name"] for row in rows}
    assert names == {"acme_legacy", "acme_clean"}
    legacy = next(row for row in rows if row["technical_name"] == "acme_legacy")
    assert legacy["name"] == "Acme Legacy"
    assert legacy["author"] == "Acme Corp"
    assert legacy["hit_count"] > 0


def test_scan_addons_can_include_official():
    rows = scan_addons(FIXTURES, 19, include_official=True)
    names = {row["technical_name"] for row in rows}
    assert "official_sale" in names


def test_missing_source():
    result = scan_module_path("/no/such/module/path", 19)
    assert not result["source_found"]
    assert result["hit_count"] == 0
    assert "not found" in result["risk_hint"]


def test_risk_hint_bands():
    assert "Low" in risk_hint(0, True)
    assert "Medium" in risk_hint(3, True)
    assert "High" in risk_hint(9, True)


def test_parse_series():
    assert parse_series("18.0.1.0.0") == 18


def test_scan_skips_tests_directory(tmp_path):
    module_path = tmp_path / "skip_tests"
    tests_dir = module_path / "tests"
    tests_dir.mkdir(parents=True)
    (module_path / "__manifest__.py").write_text(
        '{"name": "Skip Tests", "version": "1.0", "author": "Acme"}\n',
        encoding="utf-8",
    )
    (tests_dir / "test_legacy.py").write_text(
        "track_visibility = 'onchange'\n_columns = {}\n",
        encoding="utf-8",
    )
    (module_path / "models.py").write_text("from odoo import models\n", encoding="utf-8")
    result = scan_module_path(str(module_path), 19)
    assert result["source_found"]
    assert result["hit_count"] == 0
