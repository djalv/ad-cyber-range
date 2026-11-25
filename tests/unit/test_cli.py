"""Command-line interface: rendering, exit codes and the stub contract."""

import pytest
from typer.testing import CliRunner

from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.errors import CatalogError
from tests.helpers import flat

runner = CliRunner()


def test_version_prints_the_package_version():
    result = runner.invoke(app, ["version"])

    assert result.exit_code == 0
    assert "adlab" in result.output


def test_catalog_filters_by_level():
    result = runner.invoke(app, ["catalog", "--level", "advanced"])

    assert result.exit_code == 0
    assert "8 families" in result.output
    assert "AD-17" in result.output
    assert "AD-01" not in result.output


def test_catalog_error_exits_with_error_code(monkeypatch):
    def broken_catalog(*_args, **_kwargs):
        raise CatalogError("catalog is broken")

    monkeypatch.setattr("adlab.service.list_families", broken_catalog)

    result = runner.invoke(app, ["catalog"])

    assert result.exit_code == EXIT_ERROR
    assert "catalog is broken" in result.output


def test_doctor_exits_zero_when_ready():
    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert "PASS" in result.output


def test_doctor_exits_one_when_not_ready(monkeypatch):
    monkeypatch.setattr("adlab.service.environment_ready", lambda _checks: False)

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == EXIT_FAILED


def test_validate_passes_on_repository_scenarios():
    result = runner.invoke(app, ["validate"])

    assert result.exit_code == 0
    assert "manifests valid" in result.output


def test_validate_reports_errors_verbatim_and_exits_one(write_manifest, valid_manifest):
    valid_manifest["policy"]["egress"] = "allow"

    result = runner.invoke(app, ["validate", str(write_manifest(valid_manifest))])

    assert result.exit_code == EXIT_FAILED
    # Brackets must survive: Rich would otherwise read "[policy]" as markup and drop it.
    assert "model[policy]" in flat(result.output)
    assert "egress must be 'deny'" in flat(result.output)


def test_validate_empty_directory_finds_nothing(tmp_path):
    result = runner.invoke(app, ["validate", str(tmp_path)])

    assert result.exit_code == 0
    assert "no manifests found" in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["init"],
        ["plan", "AD-01"],
        ["deploy", "AD-01", "--mode", "blind", "--seed", "7"],
        ["status"],
        ["reset", "run-1"],
        ["next"],
        ["finish", "run-1"],
        ["report", "run-1"],
        ["retest", "run-1"],
        ["review", "run-1"],
        ["destroy", "run-1"],
        ["vpn", "export", "run-1"],
        ["vpn", "revoke", "run-1"],
        ["assistant", "setup"],
        ["assistant", "status"],
        ["assistant", "disable"],
    ],
)
def test_stub_commands_exit_cleanly(args):
    result = runner.invoke(app, args)

    assert result.exit_code == 0
    assert "Not implemented yet" in result.output
