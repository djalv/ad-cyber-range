"""Destroying and resetting a run: what it owns goes, what it does not own is never touched."""

import json

import pytest
import yaml

from adlab import service
from adlab.engine.ports import InventoryItem
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import (
    CapacityError,
    CompileError,
    DeploymentError,
    DestructionError,
    ProviderError,
    RunError,
    RunLockedError,
)
from adlab.models import Mode
from adlab.service import DeploymentRequest
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
OWN_TAGS = frozenset({"adlab", f"run-{RUN_ID}"})
OTHER_TAGS = frozenset({"adlab", "run-lab-local-01-0009"})


@pytest.fixture
def deployed(lab, backend):
    """A run that finished its deployment; the calls start again from none."""
    service.deploy_run(DeploymentRequest("AD-01", seed=82914, variant="default"), backend)
    lab.calls.clear()
    return lab


def set_state(lab, state):
    """Leave the record as a killed process would: in a state nobody ended."""
    path = lab.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["state"] = document["history"][-1]["state"] = state
    path.write_text(json.dumps(document), encoding="utf-8")


def entered(lab):
    return [entry.state.value for entry in lab.record.history]


# ── destroying ──────────────────────────────────────────────────────────────────────────


def test_destroyed_run_owns_nothing_and_makes_room_for_the_next(deployed, backend):
    service.destroy_run(RUN_ID, backend)

    closed = ["revoke", "close admin path"]
    assert deployed.calls == [*closed, "plan destruction", "destroy", "discard state"]
    assert deployed.record.resources == ()
    assert entered(deployed)[-4:] == ["READY", "FINISHED", "DESTROYING", "DESTROYED"]
    assert RunRegistry(deployed.root).find_active() is None


def test_destruction_needs_no_host_to_answer(deployed, backend):
    # ADMIN_PATH may be off, and the hosts may be broken.
    service.destroy_run(RUN_ID, backend)

    assert "bootstrap" not in deployed.calls


def test_secrets_go_with_the_run_and_its_history_stays(deployed, backend):
    run_dir = deployed.root / RUN_ID
    (run_dir / "ad-01-secrets.yml").write_text("drawn by the scenario's role", encoding="utf-8")

    service.destroy_run(RUN_ID, backend)

    left = {path.name for path in run_dir.iterdir()}
    assert left.isdisjoint({"secrets", "inventory.yml", "ad-01-secrets.yml"})
    assert left >= {"run.json", "events.jsonl", "logs"}
    assert (run_dir / "logs" / "destruction.log").exists()


@pytest.mark.usefixtures("deployed")
def test_operator_hears_that_the_destruction_started(backend):
    steps = []

    service.destroy_run(RUN_ID, backend, lambda *step: steps.append(step))

    assert steps == [(RUN_ID, "destruction")]


def test_run_that_was_only_planned_is_closed_without_the_provider(lab, backend, monkeypatch):
    with monkeypatch.context() as broken:
        broken.setattr("adlab.service.deployments.render_inventory", interrupt)
        with pytest.raises(KeyboardInterrupt):
            service.deploy_run(DeploymentRequest("AD-01"), backend)

    service.destroy_run(RUN_ID, backend)

    assert lab.calls == []
    assert entered(lab) == ["PLANNED", "DESTROYED"]


def interrupt(*_args):
    raise KeyboardInterrupt


def test_destroyed_run_is_not_destroyed_twice(deployed, backend):
    service.destroy_run(RUN_ID, backend)
    deployed.calls.clear()

    with pytest.raises(RunError, match="already destroyed"):
        service.destroy_run(RUN_ID, backend)

    assert deployed.calls == []


def test_unknown_run_is_refused(lab, backend):
    with pytest.raises(RunError, match="no run"):
        service.destroy_run("lab-local-01-0404", backend)

    assert lab.calls == []


def test_destruction_never_runs_beside_another_operation(deployed, backend):
    with RunRegistry(deployed.root).writing(), pytest.raises(RunLockedError):
        service.destroy_run(RUN_ID, backend)


# ── what is not the run's ───────────────────────────────────────────────────────────────


def test_vm_that_now_belongs_to_another_run_is_never_destroyed(deployed, backend):
    # VM ids are used again: an old state may name a VM that a newer run created.
    deployed.owner = "lab-local-01-0009"

    with pytest.raises(DestructionError, match=r"qemu/1001, qemu/1002, qemu/1003 .*not this run"):
        service.destroy_run(RUN_ID, backend)

    assert "destroy" not in deployed.calls
    assert deployed.state is RunState.FAILED


@pytest.mark.parametrize(
    "leftover",
    [
        pytest.param(InventoryItem("qemu/1007", "qemu/1007", OWN_TAGS), id="tagged-vm"),
        pytest.param(InventoryItem("qemu/1002", "qemu/1002", frozenset()), id="vm-without-tags"),
        pytest.param(
            InventoryItem("local-lvm:vm-1002-disk-1", "qemu/1002", frozenset()), id="orphan-disk"
        ),
    ],
)
def test_leftover_is_reported_and_blocks_the_run(deployed, backend, leftover):
    deployed.vms = ("qemu/1001",)  # Terraform was killed before it wrote the others down
    deployed.others = [leftover]

    with pytest.raises(DestructionError, match=f"left behind: {leftover.ref}"):
        service.destroy_run(RUN_ID, backend)

    assert deployed.state is RunState.FAILED
    assert deployed.record.resources == (leftover.ref,)
    assert RunRegistry(deployed.root).find_active() is not None
    assert (deployed.root / RUN_ID / "secrets").exists()  # still needed to look inside it


def test_run_is_released_once_its_leftover_is_gone(deployed, backend):
    deployed.others = [InventoryItem("qemu/1007", "qemu/1007", OWN_TAGS)]
    with pytest.raises(DestructionError):
        service.destroy_run(RUN_ID, backend)
    deployed.others = []

    service.destroy_run(RUN_ID, backend)

    assert deployed.state is RunState.DESTROYED


def test_what_other_runs_and_the_templates_own_is_not_a_leftover(deployed, backend):
    deployed.vms = ("qemu/1001",)
    deployed.others = [
        InventoryItem("qemu/1002", "qemu/1002", OTHER_TAGS),
        InventoryItem("qemu/9001", "qemu/9001", frozenset()),
    ]

    service.destroy_run(RUN_ID, backend)

    assert deployed.state is RunState.DESTROYED


def test_disks_that_nobody_saw_go_are_never_reported_as_gone(deployed, backend):
    deployed.unseen_disks = ("qemu/1001", "qemu/1003")

    result = service.destroy_run(RUN_ID, backend)

    assert result.unseen_disks == ("qemu/1001", "qemu/1003")
    event = (deployed.root / RUN_ID / "events.jsonl").read_text(encoding="utf-8").splitlines()[-1]
    assert "deletion of the disks of qemu/1001, qemu/1003 not confirmed" in event


def test_only_destructions_since_the_run_began_count(deployed, backend):
    service.destroy_run(RUN_ID, backend)

    assert deployed.asked_since == deployed.record.history[0].at


# ── failures and interruptions ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (ProviderError("refused api-Hunter2"), r"refused \*{8}"),
        (KeyboardInterrupt(), "interrupted"),
    ],
)
def test_destruction_that_stopped_can_be_run_again(deployed, backend, error, reason):
    deployed.errors["destroy"] = [error]

    with pytest.raises(DestructionError, match=f"destruction: {reason}") as caught:
        service.destroy_run(RUN_ID, backend)

    assert f"adlab destroy {RUN_ID}" in str(caught.value)
    assert deployed.state is RunState.FAILED
    assert deployed.record.resources == ("qemu/1001", "qemu/1002", "qemu/1003")
    service.destroy_run(RUN_ID, backend)
    assert deployed.state is RunState.DESTROYED


@pytest.mark.parametrize("state", ["PROVISIONING", "CONFIGURING", "DESTROYING"])
def test_run_whose_process_was_killed_can_be_destroyed(deployed, backend, state):
    set_state(deployed, state)

    service.destroy_run(RUN_ID, backend)

    assert deployed.state is RunState.DESTROYED


def test_deployment_interrupted_while_creating_vms_leaves_no_orphan(lab, backend):
    # I-04: the VMs that Terraform had created are in its state, and go with the run.
    lab.errors["apply"] = [KeyboardInterrupt()]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)
    assert lab.record.resources == ("qemu/1001", "qemu/1002")

    service.destroy_run(RUN_ID, backend)

    assert lab.vms == ()
    assert lab.state is RunState.DESTROYED


# ── resetting ───────────────────────────────────────────────────────────────────────────


def test_reset_deploys_the_same_exercise_as_a_new_run(deployed, backend):
    old = deployed.record

    run = service.reset_run(RUN_ID, backend)

    new = RunRegistry(deployed.root).get("lab-local-01-0002")
    assert run.run_id == new.run_id
    assert new.state is RunState.READY
    assert deployed.state is RunState.DESTROYED
    same = ("scenario", "revision", "seed", "mode", "placement", "variant")
    assert [getattr(new, name) for name in same] == [getattr(old, name) for name in same]


def test_reset_draws_new_passwords(deployed, backend):
    path = "secrets/admin-passwords.yml"
    old = (deployed.root / RUN_ID / path).read_text(encoding="utf-8")

    service.reset_run(RUN_ID, backend)

    assert (deployed.root / "lab-local-01-0002" / path).read_text(encoding="utf-8") != old


def test_reset_of_a_destroyed_run_only_deploys(deployed, backend):
    # What is left to do when the second half of a reset was refused.
    service.destroy_run(RUN_ID, backend)
    deployed.calls.clear()

    assert service.reset_run(RUN_ID, backend).run_id == "lab-local-01-0002"
    assert deployed.calls[:2] == ["open admin path", "create probes"]


def test_reset_never_returns_a_hidden_seed(lab, backend):
    service.deploy_run(DeploymentRequest("AD-01", mode=Mode.blind), backend)

    run = service.reset_run(RUN_ID, backend)

    assert (run.scenario, run.seed) == (None, None)
    assert lab.state is RunState.DESTROYED


def test_run_that_cannot_be_deployed_again_is_not_destroyed(deployed, backend, tmp_path):
    path = tmp_path / "installation.yaml"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    document["resources"]["nodes"][0]["ram_gb"] = 8
    path.write_text(yaml.safe_dump(document), encoding="utf-8")

    with pytest.raises(CapacityError):
        service.reset_run(RUN_ID, backend)

    assert deployed.calls == []
    assert deployed.state is RunState.READY


def test_run_of_a_revision_that_is_gone_is_not_reset(deployed, backend):
    path = deployed.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**document, "revision": 7}), encoding="utf-8")

    with pytest.raises(CompileError, match="revision 1, not 7"):
        service.reset_run(RUN_ID, backend)

    assert deployed.calls == []


def test_reset_stops_when_the_old_run_left_something_behind(deployed, backend):
    deployed.others = [InventoryItem("qemu/1007", "qemu/1007", OWN_TAGS)]

    with pytest.raises(DestructionError):
        service.reset_run(RUN_ID, backend)

    assert not (deployed.root / "lab-local-01-0002").exists()


def test_destruction_takes_the_probes_a_killed_test_left(lab, backend):
    lab.errors["destroy probes"] = [ProviderError("still locked")]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)
    assert lab.probes

    service.destroy_run(FakeLab.RUN_ID, backend)

    assert lab.probes == ()
    assert lab.state is RunState.DESTROYED


@pytest.mark.parametrize(
    "states", [["READY"], ["READY", "ACTIVE"], ["READY", "ACTIVE", "FINISHED"]]
)
def test_student_is_shut_out_before_the_lab_goes(deployed, backend, states):
    deployed.set_state(*states)

    service.destroy_run(RUN_ID, backend)

    assert deployed.calls[:3] == ["revoke", "close admin path", "plan destruction"]
    assert entered(deployed)[-3:] == ["FINISHED", "DESTROYING", "DESTROYED"]


def test_admin_path_of_a_killed_deployment_is_closed_with_its_run(deployed, backend):
    deployed.set_state("CONFIGURING")
    deployed.admin_path_is_open = True

    service.destroy_run(RUN_ID, backend)

    assert not deployed.admin_path_is_open


@pytest.mark.parametrize("call", ["revoke", "close admin path"])
def test_lab_stays_while_a_way_into_it_cannot_be_closed(deployed, backend, call):
    deployed.set_state("READY", "ACTIVE")
    deployed.errors[call] = [ProviderError("RUN_ALLOWED is still open on the gateway")]

    with pytest.raises(DestructionError, match="still open"):
        service.destroy_run(RUN_ID, backend)

    assert deployed.vms


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_failed_destruction_names_no_machine_in_the_modes_that_hide_the_family(lab, backend, mode):
    service.deploy_run(DeploymentRequest("AD-01", mode=mode), backend)
    lab.errors["destroy"] = [ProviderError('module.vm["app01"] is locked')]

    with pytest.raises(DestructionError) as caught:
        service.destroy_run(RUN_ID, backend)

    assert "app01" not in str(caught.value)
    assert f"adlab logs {RUN_ID} --reveal" in str(caught.value)
    assert "app01" not in service.find_run_status(RUN_ID).failure


def test_failed_destruction_says_which_log_to_read(deployed, backend):
    deployed.errors["destroy"] = [ProviderError("no answer")]

    with pytest.raises(DestructionError, match=f"adlab logs {RUN_ID} destruction\n"):
        service.destroy_run(RUN_ID, backend)
