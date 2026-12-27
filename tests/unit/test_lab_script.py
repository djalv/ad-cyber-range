"""The bridge that destroys a run until ``adlab destroy`` exists (plan day 35)."""

import json
import os
import shutil
import subprocess
import sys

import pytest

from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.models import ScenarioManifest
from adlab.settings import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "lab.sh"
BASH = shutil.which("bash")
RUN_ID = "lab-local-01-0001"

# A VM whose cloud-init drive the engine took out after the first boot.
VM = {
    "vm_id": 1001,
    "name": "dc01",
    "tags": ["role-dc"],
    "node_name": "pve01",
    "network_device": [{"vlan_id": 30}],
    "initialization": [],
    "cpu": [{"cores": 2}],
    "memory": [{"dedicated": 2048}],
}
PLAN = {
    "resource_changes": [
        {
            "type": "proxmox_virtual_environment_vm",
            "change": {"actions": ["delete"], "before": VM, "after": None},
        }
    ]
}
FAKE_TERRAFORM = """#!/bin/sh
echo "$*" >>"$CALLS"
case "$*" in
*"show -json"*) printf '%s' "$PLAN" ;;
*" plan "*) for argument; do case "$argument" in -out=*) : >"${argument#-out=}" ;; esac; done ;;
*" apply "*) exit "$APPLY_RC" ;;
esac
"""

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


@pytest.fixture
def lab_down(tmp_path):
    """Return a function that runs ``lab.sh down`` against a stand-in terraform."""
    binaries = tmp_path / "bin"
    binaries.mkdir()
    terraform = binaries / "terraform"
    terraform.write_text(FAKE_TERRAFORM, encoding="utf-8")
    terraform.chmod(0o755)

    def _run(apply_code=0):
        env = {
            "PATH": f"{binaries}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "PYTHON": sys.executable,
            "ADLAB_RUNS_DIR": str(tmp_path / "runs"),
            "PROXMOX_VE_ENDPOINT": "https://pve.example.test",
            "PROXMOX_VE_API_TOKEN": "fake",
            "PLAN": json.dumps(PLAN),
            "CALLS": str(tmp_path / "calls"),
            "APPLY_RC": str(apply_code),
        }
        return subprocess.run(  # noqa: S603  # fixed argv built by the test, no shell
            [BASH, str(SCRIPT), "down", RUN_ID],
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    return _run


@pytest.fixture
def registry(tmp_path, valid_manifest):
    """A registry whose only run finished its deployment."""
    registry = RunRegistry(tmp_path / "runs")
    with registry.writing() as writer:
        writer.create(RUN_ID, ScenarioManifest.model_validate(valid_manifest))
        for state in (RunState.PROVISIONING, RunState.CONFIGURING, RunState.VALIDATING):
            writer.transition(RUN_ID, state)
    (tmp_path / "runs" / RUN_ID / "run.auto.tfvars.json").write_text("{}", encoding="utf-8")
    return registry


def test_destroyed_run_makes_room_for_the_next_one(lab_down, registry):
    result = lab_down()

    assert result.returncode == 0, result.stderr
    assert registry.get(RUN_ID).state is RunState.DESTROYED
    assert registry.find_active() is None


def test_run_whose_destruction_failed_still_counts_as_active(lab_down, registry):
    result = lab_down(apply_code=1)

    assert result.returncode != 0
    assert registry.get(RUN_ID).state is RunState.DESTROYING
    assert lab_down().returncode == 0
    assert registry.find_active() is None


def test_run_made_by_hand_has_no_record_to_keep(lab_down, tmp_path):
    run_dir = tmp_path / "runs" / RUN_ID
    run_dir.mkdir(parents=True)
    (run_dir / "run.auto.tfvars.json").write_text("{}", encoding="utf-8")

    result = lab_down()

    assert result.returncode == 0, result.stderr
    assert "-destroy" in (tmp_path / "calls").read_text(encoding="utf-8")
