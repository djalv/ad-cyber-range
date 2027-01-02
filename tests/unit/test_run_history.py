"""What stays of every run (R07): with what it was built, how long each step took, how it ended."""

import json
from base64 import b64encode
from datetime import UTC, datetime, timedelta

import pytest
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import app
from adlab.engine.states import RunState
from adlab.errors import DeploymentError, ProviderError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.service.runs import Outcome
from tests.fakes import SEED, FakeLab

RUN_ID = FakeLab.RUN_ID
runner = CliRunner()
KEY = b64encode(b"student-" * 4).decode()


@pytest.fixture
def deploy(backend):
    return lambda **choices: service.deploy_run(
        DeploymentRequest("AD-01", seed=SEED, **choices), backend
    )


# ── the record ──────────────────────────────────────────────────────────────────────────


def test_record_names_the_images_and_the_tools(lab, deploy):
    deploy()

    assert lab.record.images == {"win11-ent": 9011, "ws2022-core": 9001}
    assert lab.record.tools == {"adlab": "0.0.0", "terraform": "1.9.5", "a-tool": "1.2.3"}


def test_tools_of_a_deployment_that_failed_early_are_known(lab, deploy):
    lab.errors["apply"] = [ProviderError("no space")]

    with pytest.raises(DeploymentError):
        deploy()

    assert lab.record.tools["terraform"] == "1.9.5"


def test_every_step_has_its_time(lab, deploy):
    deploy()

    steps = lab.record.steps
    names = [step.name for step in steps]
    assert names[:4] == ["containment", "provisioning", "bootstrap", "common"]
    assert steps[-1].name == "gates"
    assert all(step.started_at <= step.ended_at and not step.failure for step in steps)


def test_failure_is_kept_with_its_step_and_without_secrets(lab, deploy, backend):
    lab.errors["ad_ds"] = [ProviderError(f"{lab.BOOT_PASSWORD} was refused")]
    with pytest.raises(DeploymentError):
        deploy()

    service.resume_run(RUN_ID, backend)

    failed, again = (step for step in lab.record.steps if step.name == "ad_ds")
    assert failed.failure == "******** was refused"
    assert failed.code == "error.provider"
    assert failed.ended_at is not None
    assert (again.failure, again.code) == ("", "")


@pytest.mark.parametrize(
    ("cause", "code"),
    [(OSError("the disk is full"), "error.system"), (KeyboardInterrupt(), "error.interrupted")],
)
def test_failure_that_is_no_error_of_adlab_has_a_code_too(lab, deploy, cause, code):
    lab.errors["ad_ds"] = [cause]

    with pytest.raises((DeploymentError, OSError, KeyboardInterrupt)):
        deploy()

    assert lab.record.steps[-1].code == code


def test_step_whose_process_died_has_no_end(lab, deploy, backend):
    def _die(playbook):
        if playbook == "ad_ds":
            lab.keep_record = (lab.root / RUN_ID / "run.json").read_text(encoding="utf-8")

    lab.on_playbook = _die
    deploy()
    (lab.root / RUN_ID / "run.json").write_text(lab.keep_record, encoding="utf-8")

    service.destroy_run(RUN_ID, backend)

    ended = {step.name: step.ended_at is not None for step in lab.record.steps}
    assert ended == {
        "containment": True,
        "provisioning": True,
        "bootstrap": True,
        "common": True,
        "ad_ds": False,
        "destruction": True,
    }


def test_destroyed_run_still_says_what_it_owned(lab, deploy, backend):
    deploy()
    owned = lab.record.resources

    service.destroy_run(RUN_ID, backend)

    assert lab.record.resources == ()
    assert lab.record.used_resources == owned != ()


# ── adlab status ────────────────────────────────────────────────────────────────────────


def test_status_shows_the_steps_and_what_the_run_was_built_with(lab, deploy):
    deploy()

    run = service.find_run_status(RUN_ID)

    assert run.steps == lab.record.steps
    assert (run.images, run.tools) == (lab.record.images, lab.record.tools)


def test_status_of_a_hidden_family_names_no_phase_and_no_reason(lab, deploy):
    lab.errors["app_iis"] = [ProviderError("the web server did not start")]
    with pytest.raises(DeploymentError):
        deploy(mode=Mode.blind)

    run = service.find_run_status(RUN_ID)

    assert [step.name for step in run.steps] == [
        "containment",
        "provisioning",
        "bootstrap",
        *(f"phase {number}" for number in range(1, 7)),
    ]
    assert run.steps[-1].failure == "failed"
    assert run.images == {}


# ── adlab runs ──────────────────────────────────────────────────────────────────────────


def test_no_run_was_made_yet(tmp_path):
    assert service.list_past_runs(tmp_path) == ()


@pytest.mark.parametrize(
    ("operate", "outcome"),
    [
        (lambda _backend: None, Outcome.NOT_USED),
        (lambda backend: service.export_access(RUN_ID, KEY, backend), Outcome.USED),
    ],
)
def test_outcome_of_a_destroyed_run(deploy, backend, operate, outcome):
    deploy()
    operate(backend)
    assert service.list_past_runs()[0].outcome is Outcome.OPEN

    service.destroy_run(RUN_ID, backend)

    (run,) = service.list_past_runs()
    assert (run.run_id, run.scenario, run.variant) == (RUN_ID, "AD-01", "hardened")
    assert (run.state, run.outcome) == (RunState.DESTROYED, outcome)


def test_run_that_never_got_ready_failed(lab, deploy, backend):
    lab.errors["ad_ds"] = [ProviderError("no")]
    with pytest.raises(DeploymentError):
        deploy()
    service.destroy_run(RUN_ID, backend)

    (run,) = service.list_past_runs()

    assert run.outcome is Outcome.FAILED
    assert run.minutes_to_ready is None


def test_leak_is_the_outcome_whatever_came_before(lab, deploy, backend):
    lab.open_addresses.add("192.168.1.50")
    with pytest.raises(DeploymentError):
        deploy()
    service.destroy_run(RUN_ID, backend)

    assert service.list_past_runs()[0].outcome is Outcome.QUARANTINED


def test_durations_come_from_the_history(lab, deploy):
    deploy()
    path = lab.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    start = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)
    for minutes, entry in enumerate(document["history"]):
        entry["at"] = (start + timedelta(minutes=20 * minutes)).isoformat()
    path.write_text(json.dumps(document), encoding="utf-8")

    (run,) = service.list_past_runs(now=start + timedelta(hours=3))

    # PLANNED, PROVISIONING, CONFIGURING, VALIDATING, READY
    assert (run.started_at, run.minutes_to_ready, run.minutes) == (start, 80, 180)


def test_newest_run_comes_first(deploy, backend):
    deploy()
    service.reset_run(RUN_ID, backend)

    assert [run.run_id for run in service.list_past_runs()] == ["lab-local-01-0002", RUN_ID]


def test_list_of_runs_hides_what_the_mode_hides(deploy):
    deploy(mode=Mode.exam)

    (run,) = service.list_past_runs()

    assert (run.scenario, run.variant, run.mode) == (None, None, Mode.exam)
    assert str(SEED) not in repr(run)


def test_runs_command_shows_each_run(deploy, backend):
    deploy()
    service.reset_run(RUN_ID, backend)

    output = " ".join(runner.invoke(app, ["runs"], env={"COLUMNS": "200"}).output.split())

    assert "AD-01" in output
    assert "never used" in output
    assert "not destroyed yet, READY" in output
    listed = json.loads(runner.invoke(app, ["runs", "--json"]).output)["runs"]
    assert [run["outcome"] for run in listed] == ["not destroyed yet", "never used"]


@pytest.mark.usefixtures("lab")
def test_runs_command_without_a_run():
    assert "no runs yet" in runner.invoke(app, ["runs"]).output


def test_status_command_shows_how_each_step_went(lab, deploy):
    lab.errors["ad_ds"] = [ProviderError("the forest did not answer")]
    with pytest.raises(DeploymentError):
        deploy()

    output = " ".join(runner.invoke(app, ["status"], env={"COLUMNS": "200"}).output.split())

    assert "0 min 00 s" in output
    assert "the forest did not answer" in output
    assert "Images: ws2022-core 9001, win11-ent 9011" in output
    assert "terraform 1.9.5" in output
    assert "Resources it owned: qemu/1001, qemu/1002, qemu/1003" in output
