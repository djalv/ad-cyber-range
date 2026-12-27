"""The run driver: applying a destruction must not leave the run's secrets behind (gate G6)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "terraform" / "stacks" / "run" / "run.sh"
BASH = shutil.which("bash")
RUN_ID = "lab-local-01-ad01-0001"
SECRET_FILES = {
    "secrets/credentials.yml",
    "secrets/admin-passwords.yml",
    "secrets/identity-passwords.yml",
    "ad-01-secrets.yml",
    "terraform.tfstate.backup",
}

# Stands in for terraform: every command succeeds, and `state list` prints STATE_LIST.
FAKE_TERRAFORM = """#!/bin/sh
case "$*" in *"state list"*) printf '%s' "$STATE_LIST" ;; esac
"""

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


@pytest.fixture
def apply_plan(tmp_path):
    """Apply a saved plan that leaves the given resources; return the run's directory."""
    binaries = tmp_path / "bin"
    binaries.mkdir()
    terraform = binaries / "terraform"
    terraform.write_text(FAKE_TERRAFORM, encoding="utf-8")
    terraform.chmod(0o755)
    run_dir = tmp_path / "runs" / RUN_ID
    (run_dir / "secrets").mkdir(parents=True)
    for name in {"run.auto.tfvars.json", "plan.tfplan", *SECRET_FILES}:
        (run_dir / name).write_text("{}", encoding="utf-8")

    def _apply(resources):
        env = {
            "PATH": f"{binaries}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(tmp_path),
            "ADLAB_RUNS_DIR": str(run_dir.parent),
            "PROXMOX_VE_ENDPOINT": "https://pve.example.test",
            "PROXMOX_VE_API_TOKEN": "fake",
            "STATE_LIST": resources,
        }
        subprocess.run(  # noqa: S603  # fixed argv built by the test, no shell
            [BASH, str(SCRIPT), "apply", RUN_ID],
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return run_dir

    return _apply


def files_in(run_dir):
    return {str(path.relative_to(run_dir)) for path in run_dir.rglob("*")}


def test_destruction_removes_every_secret_of_the_run(apply_plan):
    run_dir = apply_plan("")

    assert SECRET_FILES.isdisjoint(files_in(run_dir))


def test_run_that_still_holds_resources_keeps_its_secrets(apply_plan):
    run_dir = apply_plan("module.vm.this")

    assert files_in(run_dir) >= SECRET_FILES
