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


def test_reviewer_is_optional(valid_installation):
    schema = load_schema_validator(SCHEMAS_DIR / "installation.schema.json")
    assert Installation.model_validate(valid_installation).reviewer is None

    valid_installation["reviewer"] = {"provider": "ollama", "model": "gpt-oss:20b"}

    assert not list(schema.iter_errors(valid_installation))
    chosen = Installation.model_validate(valid_installation).reviewer
    assert chosen.url == "http://127.0.0.1:11434"


@pytest.mark.parametrize(
    "change",
    [
        {"provider": "somebody"},
        {"model": "a model"},
        {"provider": "claude", "url": "http://127.0.0.1:11434"},
        {"url": "http://user:password@127.0.0.1"},
        {"url": "http://127.0.0.1:11434/api"},
        {"key": "a-pasted-token"},
    ],
)
def test_reviewer_that_cannot_be_used_is_rejected(valid_installation, change):
    valid_installation["reviewer"] = {"provider": "ollama", "model": "gpt-oss:20b"} | change

    with pytest.raises(ValidationError) as rejected:
        Installation.model_validate(valid_installation)

    assert "a-pasted-token" not in str(rejected.value)


def test_error_never_quotes_the_document(valid_installation):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = "a-pasted-token"

    with pytest.raises(ValidationError) as caught:
        Installation.model_validate(valid_installation)

    assert "a-pasted-token" not in str(caught.value)
    assert json.dumps("ram_gb").strip('"') in str(caught.value)


# What this version cannot do must not look accepted (spec §13.6).
@pytest.mark.parametrize(
    ("section", "choice", "value"),
    [
        ("deployment", "provider", "aws"),
        ("deployment", "topology", "cluster"),
        ("network", "access", "remote"),
        ("network", "vpn", {"backend": "tailscale"}),
        ("network", "firewall", {"backend": "opnsense", "mode": "existing"}),
        ("network", "run_pool", "10.30.0.0/16"),
        ("network", "default_policy", "allow"),
        ("network", "internet_egress", True),
        ("security", "containment_validation", "skip"),
        ("security", "fail_closed", False),
    ],
)
def test_choice_this_version_does_not_support_is_rejected(
    valid_installation, section, choice, value
):
    valid_installation[section][choice] = value

    with pytest.raises(ValidationError, match=choice):
        Installation.model_validate(valid_installation)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://pve01.example.test:8006",
        "https://root:a-password@pve01.example.test:8006",
        "https://pve01.example.test:8006/?token=a-secret",
        "https://:8006",
        "https://pve01.example.test:a-password",
        "pve01.example.test",
    ],
)
def test_endpoint_is_an_https_address_and_nothing_else(valid_installation, endpoint):
    valid_installation["deployment"]["targets"][0]["endpoint"] = endpoint

    with pytest.raises(ValidationError, match="endpoint") as caught:
        Installation.model_validate(valid_installation)

    assert "secret" not in str(caught.value)
    assert "a-password" not in str(caught.value)


@pytest.mark.parametrize(
    "change",
    [
        {"credentials_ref": "a-pasted-token"},
        {"storage": "another-pool"},
        {"node": "pve02"},
        {"id": "Not An Id"},
    ],
)
def test_target_the_engine_cannot_use_is_rejected(valid_installation, change):
    valid_installation["deployment"]["targets"][0].update(change)

    with pytest.raises(ValidationError, match=r"targets|node"):
        Installation.model_validate(valid_installation)


def test_two_targets_are_rejected(valid_installation):
    valid_installation["deployment"]["targets"] *= 2

    with pytest.raises(ValidationError, match="targets"):
        Installation.model_validate(valid_installation)


def test_machine_to_protect_is_outside_the_lab(valid_installation):
    valid_installation["network"]["protected"][0]["address"] = "10.29.10.7"

    with pytest.raises(ValidationError, match="protected"):
        Installation.model_validate(valid_installation)


def test_storage_policy_has_measured_defaults(valid_installation):
    policy = Installation.model_validate(valid_installation).resources.storage_policy

    assert (policy.growth_gb, policy.min_free_percent) == (9, 20)


@pytest.mark.parametrize("policy", [{"growth_gb": 0}, {"min_free_percent": 5}, {"typo": 1}])
def test_storage_policy_that_protects_nothing_is_rejected(valid_installation, policy):
    valid_installation["resources"]["storage_policy"] = policy

    with pytest.raises(ValidationError, match="storage_policy"):
        Installation.model_validate(valid_installation)
