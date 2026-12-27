import json
import os

import pytest

from odoo_upgrade_readiness.cli import main
from odoo_upgrade_readiness.scanner import FOOTER

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "addons")
CLI_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_cli_package_is_not_an_odoo_module():
    """The installable CLI must not look like an Odoo addon.

    Fake modules under tests/fixtures are allowed to carry __manifest__.py.
    """
    for dirpath, _dirnames, filenames in os.walk(CLI_ROOT):
        parts = dirpath.split(os.sep)
        if "fixtures" in parts:
            continue
        assert "__manifest__.py" not in filenames


def test_table_output_lists_modules_and_footer(capsys):
    code = main([FIXTURES, "--target", "19"])
    captured = capsys.readouterr()
    assert code == 0
    assert "acme_legacy" in captured.out
    assert "Acme Legacy" in captured.out
    assert "acme_clean" in captured.out
    assert "official_sale" not in captured.out
    assert "High" in captured.out
    assert "Low" in captured.out
    assert captured.out.rstrip().endswith(FOOTER)


def test_json_output(capsys):
    code = main([FIXTURES, "--target", "19", "--json"])
    captured = capsys.readouterr()
    assert code == 0
    payload = json.loads(captured.out)
    assert payload["target"] == 19
    assert payload["heuristic"] is True
    assert payload["footer"] == FOOTER
    names = {row["technical_name"] for row in payload["modules"]}
    assert names == {"acme_legacy", "acme_clean"}
    legacy = next(row for row in payload["modules"] if row["technical_name"] == "acme_legacy")
    assert legacy["hit_count"] >= 11
    assert "groups_id" in legacy["hits_by_pattern"]


def test_single_module_path(capsys):
    module = os.path.join(FIXTURES, "acme_clean")
    code = main([module, "--target", "18"])
    captured = capsys.readouterr()
    assert code == 0
    assert "acme_clean" in captured.out
    assert "acme_legacy" not in captured.out


def test_missing_path_exits(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["/no/such/addons/path"])
    assert exc.value.code == 2


def test_invalid_target_exits():
    with pytest.raises(SystemExit) as exc:
        main([FIXTURES, "--target", "16"])
    assert exc.value.code == 2


def test_package_source_has_no_network_clients():
    src = os.path.join(CLI_ROOT, "src", "odoo_upgrade_readiness")
    banned = ("urllib", "http.client", "requests", "socket", "http.server")
    for dirpath, _dirnames, filenames in os.walk(src):
        for filename in filenames:
            if not filename.endswith(".py"):
                continue
            text = open(os.path.join(dirpath, filename), encoding="utf-8").read()
            for token in banned:
                assert token not in text, "%s found in %s" % (token, filename)


def test_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "PATH" in captured.out or "path" in captured.out
    assert "--target" in captured.out
    assert "--json" in captured.out
