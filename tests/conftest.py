"""Shared test fixtures."""

import copy

import pytest
import yaml

VALID_MANIFEST = {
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


@pytest.fixture
def valid_manifest():
    """A fresh, mutable copy of a valid manifest document."""
    return copy.deepcopy(VALID_MANIFEST)


@pytest.fixture
def write_manifest(tmp_path):
    """Write a manifest document to a temporary ``manifest.yaml`` and return its path."""

    def _write(document, name="manifest.yaml"):
        path = tmp_path / name
        path.write_text(yaml.safe_dump(document), encoding="utf-8")
        return path

    return _write
