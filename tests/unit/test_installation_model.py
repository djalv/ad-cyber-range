"""Installation: the parts of the installation file the engine reads."""

import json

import pytest
import yaml
from pydantic import ValidationError

from adlab.models import Installation
from adlab.settings import SCHEMAS_DIR
from adlab.validation.manifest_check import load_schema_validator


def test_shipped_example_satisfies_the_schema_and_the_model():
    text = (SCHEMAS_DIR / "installation.example.yaml").read_text(encoding="utf-8")
    document = yaml.safe_load(text)

    errors = [
        error.message
        for error in load_schema_validator(SCHEMAS_DIR / "installation.schema.json").iter_errors(
            document
        )
    ]

    assert errors == []
    assert Installation.model_validate(document).resources.nodes[0].name == "pve01"


def test_installation_without_nodes_is_rejected(valid_installation):
    valid_installation["resources"]["nodes"] = []

    with pytest.raises(ValidationError, match="nodes"):
        Installation.model_validate(valid_installation)


@pytest.mark.parametrize("vm_id", [9000, 9010, 101, 9100])
def test_template_that_is_not_a_release_is_rejected(valid_installation, vm_id):
    valid_installation["resources"]["nodes"][0]["templates"]["ws2022-core"] = vm_id

    with pytest.raises(ValidationError, match="release template"):
        Installation.model_validate(valid_installation)


def test_installation_that_protects_nothing_is_rejected(valid_installation):
    """Gate G2 would have nothing to try, and would pass."""
    valid_installation["network"]["protected"] = []

    with pytest.raises(ValidationError, match="protected"):
        Installation.model_validate(valid_installation)


def test_probe_template_is_a_release_too(valid_installation):
    valid_installation["resources"]["nodes"][0]["probe_template"] = 9020

    with pytest.raises(ValidationError, match="release template"):
        Installation.model_validate(valid_installation)


def test_error_never_quotes_the_document(valid_installation):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = "a-pasted-token"

    with pytest.raises(ValidationError) as caught:
        Installation.model_validate(valid_installation)

    assert "a-pasted-token" not in str(caught.value)
    assert json.dumps("ram_gb").strip('"') in str(caught.value)
