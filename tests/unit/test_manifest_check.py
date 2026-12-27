"""Scenario file validation (domain): schemas, model invariants, discovery and error reporting."""

import pytest

from adlab.errors import SchemaError
from adlab.settings import SCENARIOS_DIR, SCHEMAS_DIR
from adlab.validation.manifest_check import (
    find_manifests,
    load_contracts,
    load_schema_validator,
    validate_manifest_file,
    validate_manifests,
)


@pytest.fixture(scope="module")
def contracts():
    return load_contracts(SCHEMAS_DIR)


@pytest.fixture(scope="module")
def contract(contracts):
    return contracts["manifest"]


def test_every_shipped_scenario_file_is_valid(contracts):
    results = validate_manifests([SCENARIOS_DIR], contracts)

    assert {result.path.name for result in results} == {"manifest.yaml", "family.yaml"}
    assert [result.errors for result in results if not result.ok] == []


def test_family_file_is_checked_against_the_family_schema(write_manifest, valid_family, contracts):
    valid_family["vms"]["dc01"]["template"] = "windows-95"

    (result,) = validate_manifests([write_manifest(valid_family, "family.yaml")], contracts)

    assert any(error.startswith("schema[vms/dc01/template]") for error in result.errors)


def test_family_file_is_checked_against_the_model(write_manifest, valid_family, contracts):
    valid_family["variants"] = ["default"]

    (result,) = validate_manifests([write_manifest(valid_family, "family.yaml")], contracts)

    assert any("hardened" in error for error in result.errors)


def test_file_with_another_name_is_checked_as_a_manifest(write_manifest, valid_manifest, contracts):
    path = write_manifest(valid_manifest, "my-scenario.yaml")

    (result,) = validate_manifests([path], contracts)

    assert result.ok


def test_template_is_excluded_from_discovery():
    found = find_manifests(SCENARIOS_DIR)

    assert all("_template" not in path.parts for path in found)
    assert any(path.parent.name == "AD-01-cerberus" for path in found)


def test_a_file_target_is_returned_as_is(write_manifest, valid_manifest):
    path = write_manifest(valid_manifest)

    assert find_manifests(path) == [path]


def test_valid_document_passes(write_manifest, valid_manifest, contract):
    assert validate_manifest_file(write_manifest(valid_manifest), contract).ok


def test_schema_and_model_errors_are_both_reported(write_manifest, valid_manifest, contract):
    valid_manifest["scenario"] = "AD-99"
    valid_manifest["policy"]["egress"] = "allow"

    result = validate_manifest_file(write_manifest(valid_manifest), contract)

    assert not result.ok
    assert any(error.startswith("schema[scenario]") for error in result.errors)
    assert any("egress must be 'deny'" in error for error in result.errors)


def test_non_mapping_document_is_reported(tmp_path, contract):
    path = tmp_path / "manifest.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")

    assert validate_manifest_file(path, contract).errors == (
        "top-level document must be a mapping",
    )


def test_invalid_yaml_is_reported(tmp_path, contract):
    path = tmp_path / "manifest.yaml"
    path.write_text("key: [unclosed\n", encoding="utf-8")

    assert validate_manifest_file(path, contract).errors[0].startswith("cannot parse YAML")


def test_missing_schema_raises_schema_error(tmp_path):
    with pytest.raises(SchemaError, match="invalid schema"):
        load_schema_validator(tmp_path / "absent.json")


def test_invalid_schema_raises_schema_error(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"type": 12}', encoding="utf-8")

    with pytest.raises(SchemaError, match="invalid schema"):
        load_schema_validator(path)
