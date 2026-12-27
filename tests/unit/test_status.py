"""What `adlab status` may say about a run: its access, its time, why it stopped and the way on."""

import json
from base64 import b64encode
from datetime import timedelta

import pytest

from adlab import service
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import DeploymentError, ManifestError, ProviderError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()


@pytest.fixture
def ready(lab, backend):
    """A run whose gates all passed."""
    service.deploy_run(DeploymentRequest("AD-01"), backend)
    return lab


def access_after(lab, elapsed=timedelta(0)):
    """The student's access some time after it opened, or now if it never did."""
    opened = [entry.at for entry in lab.record.history if entry.state is RunState.ACTIVE]
    now = opened[0] + elapsed if opened else None
    return service.find_run_status(RUN_ID, now=now).access


# ── access and time ─────────────────────────────────────────────────────────────────────


def test_access_is_closed_until_it_is_exported(ready):
    access = access_after(ready)

    assert (access.is_open, access.opened_at, access.minutes_left) == (False, None, None)


def test_exported_access_counts_down_the_contracts_window(ready, backend):
    service.export_access(RUN_ID, KEY, backend)

    access = access_after(ready, timedelta(minutes=30))

    assert access.is_open
    assert access.opened_at == ready.record.history[-1].at
    assert access.minutes_left == 120  # AD-01's contract gives 150


def test_window_that_is_over_shows_by_how_much(ready, backend):
    # The end of the window does not close the access by itself yet: say that it is late.
    service.export_access(RUN_ID, KEY, backend)

    assert access_after(ready, timedelta(minutes=162)).minutes_left == -12


def test_new_key_does_not_start_the_window_again(ready, backend):
    service.export_access(RUN_ID, KEY, backend)
    opened_at = access_after(ready).opened_at

    service.export_access(RUN_ID, KEY, backend)

    assert access_after(ready).opened_at == opened_at


def test_revoked_access_is_closed(ready, backend):
    service.export_access(RUN_ID, KEY, backend)

    service.revoke_access(RUN_ID, backend)

    access = access_after(ready)
    assert not access.is_open
    assert access.minutes_left is None


def test_access_the_gateway_did_not_confirm_closed_still_counts_as_open(ready, backend):
    service.export_access(RUN_ID, KEY, backend)
    ready.errors["revoke"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError):
        service.revoke_access(RUN_ID, backend)

    assert access_after(ready).is_open


def test_access_that_may_be_half_open_counts_as_open(ready, backend):
    ready.errors["authorize"] = [ProviderError("no answer")]
    ready.errors["revoke"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError):
        service.export_access(RUN_ID, KEY, backend)

    assert ready.record.access_open


def test_access_that_never_opened_is_closed_again(ready, backend):
    ready.errors["authorize"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError):
        service.export_access(RUN_ID, KEY, backend)

    assert not access_after(ready).is_open


def test_destroyed_run_has_no_open_access(ready, backend):
    service.export_access(RUN_ID, KEY, backend)

    service.destroy_run(RUN_ID, backend)

    assert not ready.record.access_open


def test_contract_without_a_window_is_an_error(ready, backend, tmp_path, monkeypatch):
    service.export_access(RUN_ID, KEY, backend)
    (tmp_path / "AD-01-cerberus").mkdir()
    (tmp_path / "AD-01-cerberus/engagement.yaml").write_text("window: {}\n", encoding="utf-8")
    monkeypatch.setattr("adlab.service.scenarios.SCENARIOS_DIR", tmp_path)

    with pytest.raises(ManifestError, match=r"engagement\.yaml"):
        access_after(ready)


# ── a run that stopped ──────────────────────────────────────────────────────────────────


def test_run_that_did_not_stop_gives_no_reason(ready):
    assert ready.state is RunState.READY
    assert service.find_run_status(RUN_ID).failure == ""


def test_stopped_run_says_where_why_and_that_it_can_go_on(lab, backend):
    lab.errors["ad_ds"] = [ProviderError("dc01 refused")]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)

    status = service.find_run_status(RUN_ID)

    assert status.failure == "ad_ds: dc01 refused"
    assert status.resumable


def test_quarantined_run_cannot_go_on(lab, backend):
    lab.open_addresses.add("192.168.1.50")
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)

    status = service.find_run_status(RUN_ID)

    assert status.failure.startswith("containment: G2 management FAIL")
    assert not status.resumable


def test_reason_of_an_earlier_failure_is_not_repeated(lab, backend):
    lab.errors["ad_ds"] = [ProviderError("dc01 refused")]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)

    service.resume_run(RUN_ID, backend)

    assert service.find_run_status(RUN_ID).failure == ""


def test_event_log_that_lost_its_last_line_gives_no_reason(lab, backend):
    # The record is written first, so an interruption in between loses the event.
    lab.errors["ad_ds"] = [ProviderError("dc01 refused")]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)
    path = lab.root / RUN_ID / "events.jsonl"
    path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n", encoding="utf-8")

    assert service.find_run_status(RUN_ID).failure == ""


@pytest.mark.parametrize("content", [None, "not json\n"])
def test_unreadable_event_log_gives_no_reason(lab, backend, content):
    lab.errors["ad_ds"] = [ProviderError("dc01 refused")]
    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01"), backend)
    path = lab.root / RUN_ID / "events.jsonl"
    path.unlink()
    if content is not None:
        path.write_text(content, encoding="utf-8")

    assert service.find_run_status(RUN_ID).failure == ""


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_failure_names_neither_the_phase_nor_a_machine_in_the_modes_that_hide_them(
    lab, backend, mode
):
    lab.errors["service_accounts"] = [ProviderError("the playbook failed on app01")]

    with pytest.raises(DeploymentError) as caught:
        service.deploy_run(DeploymentRequest("AD-01", mode=mode), backend)

    for text in (str(caught.value), service.find_run_status(RUN_ID).failure):
        assert text.startswith("phase 5 of 8: failed")
        assert "service_accounts" not in text
        assert "app01" not in text
    assert f"adlab logs {RUN_ID} --reveal" in str(caught.value)


def test_interruption_is_told_from_a_failure_in_every_mode(lab, backend):
    lab.errors["service_accounts"] = [KeyboardInterrupt()]

    with pytest.raises(DeploymentError, match="phase 5 of 8: interrupted"):
        service.deploy_run(DeploymentRequest("AD-01", mode=Mode.blind), backend)


def test_log_of_the_step_that_stopped_says_why(lab, backend):
    lab.errors["service_accounts"] = [ProviderError("api-Hunter2 refused")]

    with pytest.raises(DeploymentError):
        service.deploy_run(DeploymentRequest("AD-01", mode=Mode.blind), backend)

    log = (lab.root / RUN_ID / "logs/service_accounts.log").read_text(encoding="utf-8")
    assert log.endswith("stopped: ******** refused\n")


# A record from before the engine recorded the access does not say whether it is shut (ADR-0012).
@pytest.mark.parametrize(
    ("states", "is_open"),
    [
        (["CONFIGURING"], False),
        (["READY"], True),
        (["ACTIVE"], True),
        (["ACTIVE", "QUARANTINED"], True),
        (["ACTIVE", "FINISHED", "DESTROYING", "DESTROYED"], False),
    ],
)
def test_record_that_does_not_mention_the_access_is_not_taken_as_closed(ready, states, is_open):
    path = ready.root / RUN_ID / "run.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    del record["access_open"]
    record["history"] = record["history"][:1]
    record["history"] += [{**record["history"][0], "state": state} for state in states]
    record["state"] = states[-1]
    path.write_text(json.dumps(record), encoding="utf-8")

    assert RunRegistry(ready.root).get(RUN_ID).access_open is is_open
