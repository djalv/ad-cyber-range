"""Scenario manifest model: valid documents parse and containment invariants hold."""

import pytest
from pydantic import ValidationError

from adlab.models import ScenarioManifest, TrainingLevel, level_of


def test_valid_manifest_parses(valid_manifest):
    manifest = ScenarioManifest.model_validate(valid_manifest)

    assert manifest.scenario == "AD-01"
    assert manifest.level is TrainingLevel.fundamental


@pytest.mark.parametrize(
    ("scenario_id", "level"),
    [
        ("AD-01", TrainingLevel.fundamental),
        ("AD-08", TrainingLevel.fundamental),
        ("AD-09", TrainingLevel.intermediate),
        ("AD-16", TrainingLevel.intermediate),
        ("AD-17", TrainingLevel.advanced),
        ("AD-24", TrainingLevel.advanced),
        ("AD-25", TrainingLevel.specialist),
        ("AD-32", TrainingLevel.specialist),
        ("AD-33", TrainingLevel.crte),
        ("AD-42", TrainingLevel.crte),
    ],
)
def test_level_of_maps_blocks_of_eight_families_and_then_the_crte_track(scenario_id, level):
    assert level_of(scenario_id) is level


def test_egress_must_be_deny(valid_manifest):
    valid_manifest["policy"]["egress"] = "allow"

    with pytest.raises(ValidationError, match="egress must be 'deny'"):
        ScenarioManifest.model_validate(valid_manifest)


def test_synthetic_only_is_enforced(valid_manifest):
    valid_manifest["identity"]["synthetic_only"] = False

    with pytest.raises(ValidationError, match="synthetic_only"):
        ScenarioManifest.model_validate(valid_manifest)


def test_domains_cannot_be_fewer_than_forests(valid_manifest):
    valid_manifest["topology"] = {"forests": 2, "domains": 1, "vm_budget": 7}

    with pytest.raises(ValidationError, match="domains must be >= forests"):
        ScenarioManifest.model_validate(valid_manifest)


@pytest.mark.parametrize("bad_id", ["AD-00", "AD-43", "ad-01", "AD-1", "BD-01"])
def test_invalid_scenario_id_is_rejected(valid_manifest, bad_id):
    valid_manifest["scenario"] = bad_id

    with pytest.raises(ValidationError, match="scenario"):
        ScenarioManifest.model_validate(valid_manifest)


def test_unknown_field_is_forbidden(valid_manifest):
    valid_manifest["surprise"] = True

    with pytest.raises(ValidationError, match="surprise"):
        ScenarioManifest.model_validate(valid_manifest)
