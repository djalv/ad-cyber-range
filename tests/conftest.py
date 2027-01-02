"""Shared test fixtures."""

import copy
import sys
from types import SimpleNamespace

import pytest
import yaml

from adlab.service.backends import Backend
from adlab.service.environment import Platform
from tests.fakes import FakeLab
from tests.platforms import FakePlatform
from tests.templates import record_templates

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

VALID_FAMILY = {
    "schema_version": 1,
    "family": "AD-01",
    "codename": "Cerberus",
    "theme": "Service accounts",
    "vms": {
        "dc01": {
            "role": "dc",
            "template": "ws2022-core",
            "segment": "LAB-IDENTITY",
            "cpu": 2,
            "memory_gb": 2,
            "disk_gb": 50,
        },
        "app01": {
            "role": "app",
            "template": "ws2022-core",
            "segment": "LAB-SERVER",
            "cpu": 2,
            "memory_gb": 2.5,
            "disk_gb": 60,
        },
        "ws01": {
            "role": "workstation",
            "template": "win11-ent",
            "segment": "LAB-CLIENT",
            "cpu": 2,
            "memory_gb": 4,
            "disk_gb": 64,
        },
    },
    "segments": ["LAB-IDENTITY", "LAB-SERVER", "LAB-CLIENT"],
    "phases": ["common", "ad_ds"],
    "variants": ["default", "hardened"],
}

VALID_INSTALLATION = {
    "schema_version": 1,
    "installation_id": "lab-local-01",
    "deployment": {
        "provider": "proxmox",
        "topology": "standalone",
        "targets": [
            {
                "id": "pve-local",
                "endpoint": "https://pve01.example.test:8006",
                "credentials_ref": "secret://proxmox/lab",
                "node": "pve01",
                "storage": "local-lvm",
            }
        ],
    },
    "resources": {
        "profile": "basic",
        "nodes": [
            {
                "name": "pve01",
                "ram_gb": 15.5,
                "reserved_gb": 3.8,
                "templates": {"ws2022-core": 9001, "win11-ent": 9011},
                "probe_template": 9021,
            }
        ],
    },
    "network": {
        "access": "local",
        "vpn": {"backend": "wireguard"},
        "firewall": {"backend": "opnsense", "mode": "managed"},
        "run_pool": "10.29.0.0/16",
        "default_policy": "deny",
        "internet_egress": False,
        "protected": [
            {"name": "hypervisor", "address": "192.168.1.50", "port": 8006},
            {"name": "controller", "address": "192.168.1.240", "port": 22},
        ],
    },
    "security": {"containment_validation": "required", "fail_closed": True},
}


@pytest.fixture(autouse=True)
def _no_real_installation(tmp_path, monkeypatch):
    """Keep every test away from the installation and the runs of the machine it runs on."""
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "no-installation.yaml"))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "no-runs"))
    monkeypatch.delenv("PROXMOX_VE_ENDPOINT", raising=False)


@pytest.fixture
def valid_installation():
    """A fresh, mutable copy of a valid installation."""
    return copy.deepcopy(VALID_INSTALLATION)


@pytest.fixture
def valid_manifest():
    """A fresh, mutable copy of a valid manifest document."""
    return copy.deepcopy(VALID_MANIFEST)


@pytest.fixture
def valid_family():
    """A fresh, mutable copy of a valid family definition: AD-01's three VMs."""
    return copy.deepcopy(VALID_FAMILY)


@pytest.fixture
def write_manifest(tmp_path):
    """Write a manifest document to a temporary ``manifest.yaml`` and return its path."""

    def _write(document, name="manifest.yaml"):
        path = tmp_path / name
        path.write_text(yaml.safe_dump(document), encoding="utf-8")
        return path

    return _write


@pytest.fixture
def lab(tmp_path, monkeypatch, valid_installation):
    """An installation with an empty registry and an imaginary lab; waiting takes no time."""
    path = tmp_path / "installation.yaml"
    path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setattr("adlab.service.deployments.time.sleep", lambda _seconds: None)
    record_templates()
    return FakeLab(tmp_path / "runs")


@pytest.fixture
def backend(lab):
    """The imaginary lab as every adapter of an operation."""
    return Backend(
        lab,
        lab,
        lab,
        gateway=lab,
        survey=lab,
        sealer=lab.sealer,
        instructor=lab.instructor,
        alarm=lab,
        versions=lambda: {"adlab": "0.0.0", "terraform": "1.9.5"},
        secrets=("api-Hunter2",),
    )


@pytest.fixture
def platform(monkeypatch, lab):  # noqa: ARG001  # the lab has the installation and its templates
    """A healthy platform, which answers the checks and the question for room."""
    fake = FakePlatform()
    built = Platform(provider=lambda: fake, gateway=lambda: fake, controller=fake)
    monkeypatch.setattr("adlab.service.environment.build_platform", lambda: built)
    monkeypatch.setattr("adlab.service.admission.build_api", lambda: None)
    monkeypatch.setattr("adlab.service.admission.ProxmoxSurvey", lambda _api: fake)
    return fake


@pytest.fixture
def terminal(monkeypatch):
    """Pretend that the command runs in a terminal."""

    class _Terminal:
        def __getattr__(self, name):
            return getattr(sys.__stdin__, name)

        def isatty(self):
            return True

    streams = SimpleNamespace(stdin=_Terminal(), stdout=_Terminal())
    monkeypatch.setattr("adlab.cli.main.sys", streams)
