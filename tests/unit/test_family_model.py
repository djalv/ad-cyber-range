"""Family definition: the invariants of ``family.yaml`` that a JSON Schema cannot express."""

import pytest
from pydantic import ValidationError

from adlab.models import FamilyDefinition, Segment


def test_valid_family_keeps_its_vms_in_order(valid_family):
    family = FamilyDefinition.model_validate(valid_family)

    assert list(family.vms) == ["dc01", "app01", "ws01"]
    assert family.vms["app01"].segment is Segment.server


def test_segment_without_a_vm_is_rejected(valid_family):
    valid_family["segments"].append("LAB-DMZ")

    with pytest.raises(ValidationError, match="LAB-DMZ"):
        FamilyDefinition.model_validate(valid_family)


def test_vm_in_an_undeclared_segment_is_rejected(valid_family):
    valid_family["segments"].remove("LAB-CLIENT")

    with pytest.raises(ValidationError, match="LAB-CLIENT"):
        FamilyDefinition.model_validate(valid_family)


def test_family_without_a_domain_controller_is_rejected(valid_family):
    valid_family["vms"]["dc01"]["role"] = "member"

    with pytest.raises(ValidationError, match="domain controller"):
        FamilyDefinition.model_validate(valid_family)


def test_family_without_a_hardened_variant_is_rejected(valid_family):
    valid_family["variants"] = ["default"]

    with pytest.raises(ValidationError, match="hardened"):
        FamilyDefinition.model_validate(valid_family)


@pytest.mark.parametrize("name", ["DC01", "1dc", "a-name-of-16-chr", "dc01-", "dc_01"])
def test_host_name_windows_would_change_is_rejected(valid_family, name):
    valid_family["vms"][name] = valid_family["vms"].pop("dc01")

    with pytest.raises(ValidationError, match="vms"):
        FamilyDefinition.model_validate(valid_family)


@pytest.mark.parametrize("group", ["all", "ungrouped", "windows", "linux"])
def test_role_cannot_be_a_group_the_inventory_already_has(valid_family, group):
    valid_family["vms"]["app01"]["role"] = group

    with pytest.raises(ValidationError, match="inventory group"):
        FamilyDefinition.model_validate(valid_family)
