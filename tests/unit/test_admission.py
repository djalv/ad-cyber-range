"""Admission in the use cases: a run without room is refused before anything is created."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from adlab import service
from adlab.engine.capacity import NodeLoad
from adlab.engine.ports import NodeMemory, StorageSpace
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import CapacityError, DeploymentError, ProviderError, RunError
from adlab.models import Installation, Mode
from adlab.preflight import Verdict
from adlab.preflight.platform import Finding
from adlab.service import DeploymentRequest
from adlab.service.admission import Room
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
AD_01 = DeploymentRequest("AD-01")


@pytest.fixture
def deployed(lab, backend):
    """A READY run, and nothing asked of the lab since."""
    service.deploy_run(AD_01, backend)
    lab.calls.clear()
    return lab


# ── deploy ──────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("used", "missing"), [((4000, 0), "memory"), ((0, 30), "storage")])
def test_run_without_room_is_refused_before_anything_exists(lab, backend, used, missing):
    lab.used_by_others = used

    with pytest.raises(CapacityError, match=f"pve01: not enough {missing} now"):
        service.deploy_run(AD_01, backend)

    assert lab.calls == []
    assert RunRegistry(lab.root).list_runs() == ()


def test_run_is_refused_when_nobody_can_tell_what_is_free(lab, backend):
    lab.errors["measure memory"] = [ProviderError("403 for /nodes/pve01/status")]

    with pytest.raises(
        ProviderError, match=r"cannot measure pve01: .*403.*Reading a node's memory"
    ):
        service.deploy_run(AD_01, backend)

    assert lab.calls == []


def test_run_is_refused_on_a_storage_that_takes_no_disks(lab, backend):
    lab.storage_works = False

    with pytest.raises(ProviderError, match="local-lvm on pve01 is not an active storage"):
        service.deploy_run(AD_01, backend)


def test_reservation_is_recorded_with_what_was_free_before(deployed):
    (reservation,) = deployed.record.reservations

    assert (reservation.memory_mb, reservation.disk_gb) == (8704, 27)
    assert reservation.before.free_memory_mb == 12046
    events = (deployed.root / RUN_ID / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(events[0])["detail"] == "reserved 8704 MiB and 27 GiB on pve01"


def test_each_node_is_judged_by_its_own_vms(planned, valid_installation, monkeypatch):
    """Placement on several nodes is not built yet, but the room of one never counts for another."""
    asked = {}
    monkeypatch.setattr(
        "adlab.service.admission.check_images",
        lambda images, node, _survey: asked.update({node: images}) or Finding(Verdict.PASS, ""),
    )
    first = valid_installation["resources"]["nodes"][0]
    second = {
        "name": "pve02",
        "templates": {"ws2022-core": 9002, "win11-ent": 9012},
        "probe_template": 9022,
    }
    valid_installation["resources"]["nodes"].append({**first, **second})
    away = replace(planned.vms[2], node="pve02", template_vm_id=9012)
    loads = (NodeLoad("pve01", 4608, 10393), NodeLoad("pve02", 4096, 6000))
    run = replace(planned, vms=(*planned.vms[:2], away), loads=loads)
    free = {"pve01": 12046, "pve02": 4500}
    survey = SimpleNamespace(
        get_memory=lambda node: NodeMemory(8192, free[node]),
        get_storage=lambda _node, _storage: StorageSpace(100, 50, accepts_disks=True),
    )
    installation = Installation.model_validate(valid_installation)

    with pytest.raises(CapacityError) as refused:
        Room(installation, survey, None).reserve(run)
    free["pve02"] = 6000
    reservations = Room(installation, survey, None).reserve(run)

    assert str(refused.value).startswith("pve02: not enough memory now")
    assert [held.disk_gb for held in reservations] == [18, 9]
    assert asked["pve02"] == {"win11-ent": 9012, "probe-debian": 9022}
    assert set(asked["pve01"].values()) == {9001, 9021}


def test_active_run_is_named_instead_of_the_room_it_takes(deployed, backend):
    with pytest.raises(RunError, match=f"'{RUN_ID}' is READY; destroy it first"):
        service.deploy_run(AD_01, backend)

    assert deployed.calls == []


# ── what takes the place of a run gets its room ─────────────────────────────────────────


@pytest.mark.usefixtures("deployed")
def test_reset_counts_the_room_of_the_run_it_destroys(backend):
    assert service.reset_run(RUN_ID, backend).state is RunState.READY


def test_run_is_not_destroyed_when_its_successor_would_not_fit(deployed, backend):
    deployed.used_by_others = (4000, 0)

    with pytest.raises(CapacityError, match="not enough memory now"):
        service.reset_run(RUN_ID, backend)

    assert deployed.calls == []
    assert deployed.state is RunState.READY


def test_next_run_is_not_chosen_when_it_would_not_fit(deployed, backend):
    deployed.used_by_others = (0, 45)

    with pytest.raises(CapacityError, match=r"AD-01: pve01: not enough storage now"):
        service.next_run(Mode.guided, destroy=RUN_ID, backend=backend)

    assert deployed.calls == []


def test_resumed_run_counts_its_own_room(lab, backend):
    lab.errors["ad_ds"] = [ProviderError("it broke")]
    with pytest.raises(DeploymentError):
        service.deploy_run(AD_01, backend)

    assert service.resume_run(RUN_ID, backend).state is RunState.READY


def test_run_is_not_resumed_without_room(lab, backend):
    lab.errors["ad_ds"] = [ProviderError("it broke")]
    with pytest.raises(DeploymentError):
        service.deploy_run(AD_01, backend)
    lab.calls.clear()
    lab.used_by_others = (4000, 0)

    with pytest.raises(CapacityError):
        service.resume_run(RUN_ID, backend)

    assert lab.calls == []


# ── plan ────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def planned(lab):  # noqa: ARG001  # its installation file
    return service.plan_run("AD-01")


def test_plan_fits_when_there_is_room(planned, lab):
    assert service.check_room(planned, lab) == service.Fit(fits=True)


def test_plan_says_what_is_missing_now(planned, lab):
    lab.used_by_others = (4000, 0)

    room = service.check_room(planned, lab)

    assert room.fits is False
    assert "not enough memory now" in room.note


def test_plan_does_not_guess_what_is_free(planned, lab):
    lab.errors["measure memory"] = [ProviderError("403")]

    assert service.check_room(planned, lab).fits is None


def test_plan_without_credentials_cannot_tell(planned):
    room = service.check_room(planned)

    assert room.fits is None
    assert "PROXMOX_VE_ENDPOINT" in room.note


def test_plan_counts_the_room_of_the_active_run(deployed):
    assert service.check_room(service.plan_run("AD-01"), deployed).fits
