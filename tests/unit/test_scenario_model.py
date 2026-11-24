"""Unit tests for the scenario manifest model and its containment invariants."""

import pytest
from pydantic import ValidationError

from adlab.models import ScenarioManifest, TrainingLevel

VALID = {
    "schema_version": 1,
    "scenario": "AD-01",
    "revision": 1,
    "mode": "guided",
    "seed": 82914,
    "topology": {"forests": 1, "domains": 1, "vm_budget": 3, "placement": "single"},
    "identity": {"user_count": 25, "synthetic_only": True},
    "policy": {
        "network_profile": "isolated_single",
        "reset_strategy": "recreate",
        "egress": "deny",
    },
    "assessment": {"profile": "service_account_exposure", "instructor_manifest": "private"},
}


def test_valid_manifest_parses():
    m = ScenarioManifest.model_validate(VALID)
    assert m.scenario == "AD-01"
    assert m.level is TrainingLevel.fundamental


@pytest.mark.parametrize(
    "scenario,level",
    [
        ("AD-08", "fundamental"),
        ("AD-09", "intermediate"),
        ("AD-24", "advanced"),
        ("AD-32", "specialist"),
    ],
)
def test_level_derivation(scenario, level):
    m = ScenarioManifest.model_validate({**VALID, "scenario": scenario})
    assert m.level.value == level


def test_egress_must_be_deny():
    bad = {**VALID, "policy": {**VALID["policy"], "egress": "allow"}}
    with pytest.raises(ValidationError, match="egress must be 'deny'"):
        ScenarioManifest.model_validate(bad)


def test_synthetic_only_enforced():
    bad = {**VALID, "identity": {"user_count": 25, "synthetic_only": False}}
    with pytest.raises(ValidationError, match="synthetic_only"):
        ScenarioManifest.model_validate(bad)


def test_domains_cannot_be_fewer_than_forests():
    bad = {**VALID, "topology": {"forests": 2, "domains": 1, "vm_budget": 7}}
    with pytest.raises(ValidationError, match="domains must be >= forests"):
        ScenarioManifest.model_validate(bad)


@pytest.mark.parametrize("bad_id", ["AD-00", "AD-33", "ad-01", "AD-1", "BD-01"])
def test_invalid_scenario_id_rejected(bad_id):
    with pytest.raises(ValidationError):
        ScenarioManifest.model_validate({**VALID, "scenario": bad_id})


def test_unknown_field_forbidden():
    with pytest.raises(ValidationError):
        ScenarioManifest.model_validate({**VALID, "surprise": True})
