"""The Terraform driver: what it runs, what it learns from it and how it fails."""

import json
import os
import shutil
import stat

import pytest

from adlab.engine.ports import Pin
from adlab.errors import ProviderError
from adlab.providers.terraform import Terraform

# Stands in for terraform: it records its arguments, prints $FAKE/<command>.out and exits with
# $FAKE/<command>.rc (0 if absent).
FAKE_TERRAFORM = """#!/bin/sh
echo "$TF_DATA_DIR $*" >>"$FAKE/calls"
shift
cat "$FAKE/$1.out" 2>/dev/null
exit "$(cat "$FAKE/$1.rc" 2>/dev/null || echo 0)"
"""

# Says one line, then works until it is told to stop, and saves its state before it leaves.
SLOW_TERRAFORM = """#!/bin/sh
case "$*" in *init*) exit 0 ;; esac
trap 'echo stopping; echo saved >"$FAKE/state"; exit 1' INT
echo working
while :; do sleep 0.05; done
"""

VM = 'module.vm["{}"].proxmox_virtual_environment_vm.this'

pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="needs sh")


class ListLog:
    """A phase log kept in memory."""

    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)


class InterruptedLog(ListLog):
    """The operator presses Ctrl+C as soon as terraform says something."""

    def write(self, text):
        super().write(text)
        if text.startswith("working"):
            raise KeyboardInterrupt


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """Install a stand-in terraform; return the directory that steers it."""
    directory = tmp_path / "fake"
    directory.mkdir()
    monkeypatch.setenv("FAKE", str(directory))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    install(directory, FAKE_TERRAFORM)
    return directory


def install(directory, script):
    path = directory / "terraform"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)


@pytest.fixture
def run_dir(tmp_path):
    path = tmp_path / "runs" / "run-0001"
    path.mkdir(parents=True)
    return path


@pytest.fixture
def terraform(tmp_path):
    return Terraform(tmp_path / "stack")


def message(text, **fields):
    return json.dumps({"@level": "info", "@message": text, **fields})


def planned(address, action):
    change = {"resource": {"addr": address}, "action": action}
    return message(f"{address}: Plan to {action}", type="planned_change", change=change)


def test_plan_names_the_vms_it_creates_or_destroys(fake, terraform, run_dir):
    changes = [
        planned(VM.format("dc01"), "create"),
        planned(VM.format("app01"), "replace"),
        planned(VM.format("ws01"), "delete"),
        planned(VM.format("old01"), "update"),
        planned('random_password.bootstrap["dc01"]', "create"),
    ]
    (fake / "plan.out").write_text("\n".join(changes), encoding="utf-8")

    assert terraform.plan(run_dir, ListLog()) == {"dc01", "app01", "ws01"}


def test_every_command_uses_the_runs_own_state_and_definition(fake, terraform, run_dir, tmp_path):
    terraform.plan(run_dir, ListLog())
    terraform.apply(run_dir, ListLog())

    calls = (fake / "calls").read_text(encoding="utf-8").splitlines()
    prefix = f"{run_dir}/.terraform -chdir={tmp_path}/stack"
    assert all(call.startswith(prefix) for call in calls)
    init, plan, apply = (call.removeprefix(prefix).split() for call in calls)
    assert init[0] == "init"
    assert f"-backend-config=path={run_dir}/terraform.tfstate" in init
    assert plan[0] == "plan"
    assert {f"-var-file={run_dir}/run.auto.tfvars.json", f"-out={run_dir}/plan.tfplan"} <= {*plan}
    assert apply[0] == "apply"
    assert apply[-1] == f"{run_dir}/plan.tfplan"  # never an apply that was not planned


def test_log_reads_as_text_and_keeps_the_error_detail(fake, terraform, run_dir):
    error = {"severity": "error", "summary": "Clone failed", "detail": "no space left"}
    lines = [message("dc01: Creating...", type="apply_start"), "panic: plain text"]
    lines.append(message("Error: Clone failed", type="diagnostic", diagnostic=error))
    (fake / "apply.out").write_text("\n".join(lines), encoding="utf-8")
    log = ListLog()

    terraform.apply(run_dir, log)

    assert log.lines[-3:] == [
        "dc01: Creating...",
        "panic: plain text",
        "Error: Clone failed\nno space left",
    ]


def test_failed_apply_raises_what_terraform_reported(fake, terraform, run_dir):
    error = {"severity": "error", "summary": "Clone failed", "detail": "no space left"}
    warning = {"severity": "warning", "summary": "Deprecated argument"}
    lines = [message("w", type="diagnostic", diagnostic=warning)]
    lines.append(message("e", type="diagnostic", diagnostic=error))
    (fake / "apply.out").write_text("\n".join(lines), encoding="utf-8")
    (fake / "apply.rc").write_text("1", encoding="utf-8")

    with pytest.raises(ProviderError, match=r"terraform apply failed: Clone failed$"):
        terraform.apply(run_dir, ListLog())


def test_failure_without_a_diagnostic_is_still_an_error(fake, terraform, run_dir):
    (fake / "init.rc").write_text("1", encoding="utf-8")

    with pytest.raises(ProviderError, match=r"terraform init failed$"):
        terraform.plan(run_dir, ListLog())


@pytest.mark.parametrize("code", ["0", "1"])
def test_applied_plan_is_never_kept(fake, terraform, run_dir, code):
    (fake / "apply.rc").write_text(code, encoding="utf-8")
    plan = run_dir / "plan.tfplan"
    plan.write_text("", encoding="utf-8")

    if code == "0":
        terraform.apply(run_dir, ListLog())
    else:
        with pytest.raises(ProviderError):
            terraform.apply(run_dir, ListLog())

    assert not plan.exists()


def test_vms_in_the_state_are_listed_half_created_ones_included(fake, terraform, run_dir):
    (run_dir / "terraform.tfstate").write_text("{}", encoding="utf-8")
    password = {"type": "random_password", "values": {"result": "Hunter2"}}
    vms = [
        {"resources": [{"type": "proxmox_virtual_environment_vm", "values": {"vm_id": number}}]}
        for number in (1002, 1001)
    ]
    state = {"values": {"root_module": {"resources": [password], "child_modules": vms}}}
    (fake / "show.out").write_text(json.dumps(state), encoding="utf-8")

    assert terraform.list_vms(run_dir) == ("qemu/1001", "qemu/1002")


def test_state_of_a_destroyed_run_holds_no_vm(fake, terraform, run_dir):
    (run_dir / "terraform.tfstate").write_text("{}", encoding="utf-8")
    (fake / "show.out").write_text('{"format_version": "1.0"}', encoding="utf-8")

    assert terraform.list_vms(run_dir) == ()


def test_unusable_state_is_reported_without_quoting_it(fake, terraform, run_dir):
    (run_dir / "terraform.tfstate").write_text("{}", encoding="utf-8")
    (fake / "show.out").write_text('{"values": "Hunter2"}', encoding="utf-8")

    with pytest.raises(ProviderError, match="cannot read the run's state") as caught:
        terraform.list_vms(run_dir)

    assert "Hunter2" not in str(caught.value)


def test_defined_vms_come_from_the_runs_definition(terraform, run_dir):
    definition = {"vms": {"dc01": {"vm_id": 1001}, "app01": {"vm_id": 1002}}}
    (run_dir / "run.auto.tfvars.json").write_text(json.dumps(definition), encoding="utf-8")

    assert terraform.list_defined_vms(run_dir) == ("qemu/1001", "qemu/1002")


def test_missing_definition_is_reported(terraform, run_dir):
    (run_dir / "run.auto.tfvars.json").unlink(missing_ok=True)

    with pytest.raises(ProviderError, match="definition"):
        terraform.list_defined_vms(run_dir)


def test_destruction_is_planned_and_saved_like_any_change(fake, terraform, run_dir):
    terraform.plan_destruction(run_dir, ListLog())

    init, plan = (fake / "calls").read_text(encoding="utf-8").splitlines()
    assert " init " in init
    assert {"-destroy", f"-out={run_dir}/plan.tfplan"} <= {*plan.split()}


@pytest.mark.usefixtures("fake")
def test_nothing_of_a_discarded_state_is_left(terraform, run_dir):
    for name in ("terraform.tfstate", "terraform.tfstate.backup", "plan.tfplan"):
        (run_dir / name).write_text("Hunter2", encoding="utf-8")
    (run_dir / ".terraform").mkdir()
    (run_dir / "run.json").write_text("{}", encoding="utf-8")

    terraform.discard_state(run_dir)

    assert "run.json" in {path.name for path in run_dir.iterdir()}
    assert not [
        path for path in run_dir.iterdir() if "terraform" in path.name or "plan" in path.name
    ]


@pytest.mark.usefixtures("fake")
def test_run_without_a_state_holds_no_vm(terraform, run_dir):
    assert terraform.list_vms(run_dir) == ()


def test_credentials_come_from_the_outputs(fake, terraform, run_dir):
    outputs = {
        "bootstrap_passwords": {"sensitive": True, "value": {"dc01": "boot-1"}},
        "dsrm_password": {"sensitive": True, "value": "dsrm-1"},
        "run_id": {"sensitive": False, "value": "run-0001"},
    }
    (fake / "output.out").write_text(json.dumps(outputs), encoding="utf-8")

    credentials = terraform.get_credentials(run_dir)

    assert credentials.passwords == {"dc01": "boot-1"}
    assert credentials.dsrm_password == "dsrm-1"  # noqa: S105  # a made-up value


@pytest.mark.parametrize("output", ['{"dsrm_password": {"value": "Hunter2"}}', "Hunter2"])
def test_unusable_outputs_are_reported_without_quoting_them(fake, terraform, run_dir, output):
    (fake / "output.out").write_text(output, encoding="utf-8")

    with pytest.raises(ProviderError, match="outputs") as caught:
        terraform.get_credentials(run_dir)

    assert "Hunter2" not in str(caught.value)


def test_missing_terraform_is_reported(terraform, run_dir, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="terraform is not on PATH"):
        terraform.plan(run_dir, ListLog())


def test_state_is_readable_by_its_owner_only(fake, terraform, run_dir):
    # Terraform creates it with the process's umask, and it holds the run's first passwords.
    install(fake, '#!/bin/sh\necho state >"$FAKE/terraform.tfstate"\n')
    previous = os.umask(0o022)
    try:
        terraform.apply(run_dir, ListLog())
    finally:
        os.umask(previous)

    assert stat.S_IMODE((fake / "terraform.tfstate").stat().st_mode) == 0o600


def test_interrupted_apply_lets_terraform_save_its_state(fake, terraform, run_dir):
    # Killing terraform would lose the VMs it had just created (I-04).
    install(fake, SLOW_TERRAFORM)
    log = InterruptedLog()

    with pytest.raises(KeyboardInterrupt):
        terraform.apply(run_dir, log)

    assert (fake / "state").read_text(encoding="utf-8") == "saved\n"
    assert log.lines[-1].startswith("stopping")


def test_command_that_never_ends_is_stopped(fake, terraform, run_dir, monkeypatch):
    install(fake, SLOW_TERRAFORM)
    monkeypatch.setattr("adlab.providers.terraform.TIMEOUT_SECONDS", 0.2)

    with pytest.raises(ProviderError, match="took longer than"):
        terraform.apply(run_dir, ListLog())

    assert (fake / "state").exists()


LOCK_FILE = """
provider "registry.terraform.io/bpg/proxmox" {
  version     = "0.124.0"
  constraints = "0.124.0"
}

provider "registry.terraform.io/hashicorp/random" {
  version = "3.9.1"
}
"""


@pytest.fixture
def lock_file(terraform):
    terraform.stack.mkdir()
    (terraform.stack / ".terraform.lock.hcl").write_text(LOCK_FILE, encoding="utf-8")


@pytest.mark.usefixtures("lock_file")
def test_pins_compare_the_lock_file_with_the_runs_providers(terraform, run_dir):
    providers = run_dir / ".terraform/providers/registry.terraform.io"
    (providers / "bpg/proxmox/0.124.0/linux_amd64").mkdir(parents=True)
    (providers / "hashicorp/random/3.8.0/linux_amd64").mkdir(parents=True)

    assert terraform.list_pins(run_dir) == (
        Pin("bpg/proxmox", "0.124.0", "0.124.0"),
        Pin("hashicorp/random", "3.9.1", "3.8.0"),
    )


@pytest.mark.usefixtures("lock_file")
def test_provider_that_the_run_never_got_is_not_installed(terraform, run_dir):
    assert [pin.installed for pin in terraform.list_pins(run_dir)] == [None, None]


def test_missing_lock_file_is_reported(terraform, run_dir):
    with pytest.raises(ProviderError, match="lock"):
        terraform.list_pins(run_dir)
