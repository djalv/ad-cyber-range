"""Run registry: persisted records, transitions, interruption and the installation lock."""

import json
import signal
import stat
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import InvalidTransitionError, RunError, RunLockedError
from adlab.models import Mode, Placement, ScenarioManifest

RUN_ID = "lab-local-01-ad01-0001"
START = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)

# Moves the run forward, then dies the way a crash or a power cut would: no cleanup code runs.
KILLED_WHILE_PROVISIONING = """
import os, signal, sys
from pathlib import Path
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState

with RunRegistry(Path(sys.argv[1])).writing() as writer:
    writer.transition(sys.argv[2], RunState.PROVISIONING)
    os.kill(os.getpid(), signal.SIGKILL)
"""


def ticking_clock():
    """A clock that moves one minute per reading."""
    readings = iter(START + timedelta(minutes=n) for n in range(100))
    return lambda: next(readings)


@pytest.fixture
def registry(tmp_path):
    return RunRegistry(tmp_path / "runs", now=ticking_clock())


@pytest.fixture
def manifest(valid_manifest):
    return ScenarioManifest.model_validate(valid_manifest)


@pytest.fixture
def planned(registry, manifest):
    """A registry that already holds one PLANNED run."""
    with registry.writing() as writer:
        writer.create(RUN_ID, manifest)
    return registry


def advance(registry, *states):
    with registry.writing() as writer:
        for state in states:
            writer.transition(RUN_ID, state)


# ── records ─────────────────────────────────────────────────────────────────────────────


def test_created_run_is_planned_and_keeps_the_manifest_choices(planned):
    record = planned.get(RUN_ID)

    assert record.state is RunState.PLANNED
    assert (record.scenario, record.revision, record.seed) == ("AD-01", 1, 82914)
    assert record.mode is Mode.guided
    assert [(entry.state, entry.at) for entry in record.history] == [(RunState.PLANNED, START)]
    assert record.resources == ()


def test_created_run_keeps_what_a_resumed_deployment_needs(registry, manifest):
    with registry.writing() as writer:
        writer.create(RUN_ID, manifest, variant="default")

    record = registry.get(RUN_ID)

    assert (record.variant, record.placement) == ("default", Placement.single)
    assert record.completed_phases == ()


def test_run_is_hardened_unless_a_variant_is_chosen(planned):
    assert planned.get(RUN_ID).variant == "hardened"  # ADR-0025: the safe lab is the default


def test_run_files_are_readable_by_their_owner_only(planned):
    run_dir = planned.root / RUN_ID

    modes = {p.name: stat.S_IMODE(p.stat().st_mode) for p in run_dir.iterdir()}

    assert modes == {"run.json": 0o600, "events.jsonl": 0o600}
    assert stat.S_IMODE(run_dir.stat().st_mode) == 0o700


def test_unknown_run_raises_run_error(registry):
    with pytest.raises(RunError, match="no run 'absent-run'"):
        registry.get("absent-run")


@pytest.mark.parametrize("run_id", ["../escape", "/etc", "UPPER", "a", "run\n", ""])
def test_invalid_run_id_never_reaches_the_file_system(registry, manifest, run_id):
    with pytest.raises(RunError, match="invalid run id"):
        registry.get(run_id)
    with registry.writing() as writer, pytest.raises(RunError, match="invalid run id"):
        writer.create(run_id, manifest)


@pytest.mark.parametrize("content", ["{", "[]", '{"schema_version": 99}'])
def test_corrupt_record_raises_run_error(planned, content):
    (planned.root / RUN_ID / "run.json").write_text(content, encoding="utf-8")

    with pytest.raises(RunError, match=r"run\.json"):
        planned.get(RUN_ID)


def test_record_whose_state_contradicts_its_history_is_rejected(planned):
    path = planned.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["state"] = "READY"  # edited by hand to look released
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(RunError, match="history"):
        planned.get(RUN_ID)


def test_error_about_a_record_never_quotes_its_content(planned):
    path = planned.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["seed"] = "82914-damaged"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(RunError, match="seed") as caught:
        planned.get(RUN_ID)

    assert "82914" not in str(caught.value)  # the seed is never shown to the operator


def test_record_copied_from_another_run_is_rejected(planned):
    copy = planned.root / "lab-local-01-copy-0002"
    copy.mkdir()
    (copy / "run.json").write_bytes((planned.root / RUN_ID / "run.json").read_bytes())

    with pytest.raises(RunError, match="belongs to run"):
        planned.get("lab-local-01-copy-0002")


# ── transitions and events ──────────────────────────────────────────────────────────────


def test_transition_is_persisted_with_its_history(planned):
    advance(planned, RunState.PROVISIONING, RunState.CONFIGURING)

    record = RunRegistry(planned.root).get(RUN_ID)

    assert record.state is RunState.CONFIGURING
    assert [entry.state.value for entry in record.history] == [
        "PLANNED",
        "PROVISIONING",
        "CONFIGURING",
    ]


def test_invalid_transition_raises_and_changes_nothing(planned):
    before = {p.name: p.read_bytes() for p in (planned.root / RUN_ID).iterdir()}

    with pytest.raises(InvalidTransitionError, match="PLANNED -> READY"):
        advance(planned, RunState.READY)

    assert {p.name: p.read_bytes() for p in (planned.root / RUN_ID).iterdir()} == before


def test_every_change_appends_one_event(planned):
    with planned.writing() as writer:
        writer.transition(RUN_ID, RunState.PROVISIONING)
        writer.transition(RUN_ID, RunState.FAILED, detail="terraform apply failed")

    lines = (planned.root / RUN_ID / "events.jsonl").read_text(encoding="utf-8").splitlines()

    events = [json.loads(line) for line in lines]
    assert [(e["from"], e["to"], e["detail"]) for e in events] == [
        (None, "PLANNED", ""),
        ("PLANNED", "PROVISIONING", ""),
        ("PROVISIONING", "FAILED", "terraform apply failed"),
    ]
    assert events[0]["at"] == "2027-01-02T09:00:00Z"


# ── progress inside a state ─────────────────────────────────────────────────────────────


def events(registry):
    lines = (registry.root / RUN_ID / "events.jsonl").read_text(encoding="utf-8").splitlines()
    return [(e["from"], e["to"], e["detail"]) for e in map(json.loads, lines)]


def test_completed_phases_are_kept_in_order(planned):
    advance(planned, RunState.PROVISIONING, RunState.CONFIGURING)
    with planned.writing() as writer:
        writer.complete_phase(RUN_ID, "common")
        writer.complete_phase(RUN_ID, "ad_ds")

    assert planned.get(RUN_ID).completed_phases == ("common", "ad_ds")
    assert events(planned)[-1] == ("CONFIGURING", "CONFIGURING", "phase ad_ds completed")


def test_phase_completed_twice_is_recorded_once(planned):
    with planned.writing() as writer:
        writer.complete_phase(RUN_ID, "common")
        writer.complete_phase(RUN_ID, "common")

    assert planned.get(RUN_ID).completed_phases == ("common",)
    assert len(events(planned)) == 2


def test_recorded_resources_replace_the_previous_ones(planned):
    with planned.writing() as writer:
        writer.record_resources(RUN_ID, ("qemu/1001",))
        writer.record_resources(RUN_ID, ("qemu/1001", "qemu/1002"))

    assert planned.get(RUN_ID).resources == ("qemu/1001", "qemu/1002")
    assert events(planned)[-1][2] == "resources: qemu/1001, qemu/1002"


# ── resuming a deployment ───────────────────────────────────────────────────────────────

CONFIGURED = (RunState.PROVISIONING, RunState.CONFIGURING)


@pytest.mark.parametrize(
    "states",
    [
        (),
        (RunState.PROVISIONING,),
        CONFIGURED,
        (RunState.PROVISIONING, RunState.FAILED),
        (*CONFIGURED, RunState.FAILED),
        (*CONFIGURED, RunState.VALIDATING),
        (*CONFIGURED, RunState.VALIDATING, RunState.FAILED),
    ],
)
def test_unfinished_deployment_is_resumable(planned, states):
    advance(planned, *states)

    assert planned.get(RUN_ID).is_resumable


@pytest.mark.parametrize(
    "states",
    [
        (*CONFIGURED, RunState.VALIDATING, RunState.READY),
        (*CONFIGURED, RunState.VALIDATING, RunState.QUARANTINED),
        (*CONFIGURED, RunState.FAILED, RunState.DESTROYING, RunState.FAILED),
    ],
)
def test_run_past_its_gates_is_not_resumable(planned, states):
    advance(planned, *states)

    assert not planned.get(RUN_ID).is_resumable


def test_run_that_failed_while_destroying_is_never_provisioned_again(planned):
    advance(planned, *CONFIGURED, RunState.FAILED, RunState.DESTROYING, RunState.FAILED)

    with pytest.raises(InvalidTransitionError, match="FAILED -> PROVISIONING"):
        advance(planned, RunState.PROVISIONING)


# ── interruption ────────────────────────────────────────────────────────────────────────


def test_killed_process_leaves_a_run_that_can_continue(planned):
    killed = subprocess.run(  # noqa: S603  # this interpreter, a constant script
        [sys.executable, "-c", KILLED_WHILE_PROVISIONING, str(planned.root), RUN_ID],
        check=False,
        timeout=30,
    )

    assert killed.returncode == -signal.SIGKILL
    assert planned.get(RUN_ID).state is RunState.PROVISIONING
    advance(planned, RunState.CONFIGURING)  # the kernel released the dead process's lock
    assert planned.get(RUN_ID).state is RunState.CONFIGURING


def test_half_written_temporary_file_is_ignored(planned):
    (planned.root / RUN_ID / "run.json.tmp").write_text('{"state": "REA', encoding="utf-8")

    advance(planned, RunState.PROVISIONING)

    assert planned.get(RUN_ID).state is RunState.PROVISIONING
    assert not (planned.root / RUN_ID / "run.json.tmp").exists()


def test_failed_write_keeps_the_previous_record(planned, monkeypatch):
    def disk_full(_fd):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("adlab.engine.runs.os.fsync", disk_full)

    with pytest.raises(RunError, match="No space left"):
        advance(planned, RunState.PROVISIONING)

    assert planned.get(RUN_ID).state is RunState.PLANNED


def test_creation_interrupted_before_the_record_can_be_repeated(registry, manifest):
    run_dir = registry.root / RUN_ID
    run_dir.mkdir(parents=True)
    (run_dir / "run.json.tmp").write_text("{", encoding="utf-8")

    with registry.writing() as writer:
        writer.create(RUN_ID, manifest)

    assert registry.get(RUN_ID).state is RunState.PLANNED


# ── lock and one active run ─────────────────────────────────────────────────────────────


def test_second_writer_is_refused_while_the_first_holds_the_lock(planned):
    other = RunRegistry(planned.root)

    with (
        planned.writing(),
        pytest.raises(RunLockedError, match="another adlab operation"),
        other.writing(),
    ):
        pytest.fail("two writers at once")


def test_lock_is_released_after_an_error(planned):
    with pytest.raises(InvalidTransitionError):
        advance(planned, RunState.READY)

    advance(planned, RunState.PROVISIONING)

    assert planned.get(RUN_ID).state is RunState.PROVISIONING


def test_reading_does_not_need_the_lock(planned):
    with planned.writing():
        assert RunRegistry(planned.root).get(RUN_ID).state is RunState.PLANNED


@pytest.mark.parametrize("states", [(), (RunState.PROVISIONING, RunState.FAILED)])
def test_second_run_is_refused_until_the_first_is_destroyed(planned, manifest, states):
    advance(planned, *states)

    with planned.writing() as writer, pytest.raises(RunError, match=RUN_ID):
        writer.create("lab-local-01-ad03-0002", manifest)


def test_new_run_is_allowed_after_the_first_is_destroyed(planned, manifest):
    advance(planned, RunState.DESTROYED)

    with planned.writing() as writer:
        writer.create("lab-local-01-ad03-0002", manifest)

    active = planned.find_active()
    assert active is not None
    assert active.run_id == "lab-local-01-ad03-0002"


def test_unreadable_record_blocks_a_new_run(planned, manifest):
    (planned.root / RUN_ID / "run.json").write_text("{", encoding="utf-8")

    with planned.writing() as writer, pytest.raises(RunError, match=r"run\.json"):
        writer.create("lab-local-01-ad03-0002", manifest)


def test_file_in_place_of_the_run_directory_raises_run_error(registry, manifest):
    registry.root.mkdir()
    (registry.root / RUN_ID).write_text("", encoding="utf-8")

    with registry.writing() as writer, pytest.raises(RunError, match="cannot create"):
        writer.create(RUN_ID, manifest)


def test_registry_that_cannot_be_opened_raises_run_error(tmp_path):
    (tmp_path / "runs").write_text("", encoding="utf-8")

    with (
        pytest.raises(RunError, match="cannot open the installation lock"),
        RunRegistry(tmp_path / "runs").writing(),
    ):
        pytest.fail("the lock cannot be held")


def test_directory_with_other_files_is_never_adopted(registry, manifest):
    run_dir = registry.root / RUN_ID
    run_dir.mkdir(parents=True)
    (run_dir / "terraform.tfstate").write_text("{}", encoding="utf-8")

    with registry.writing() as writer, pytest.raises(RunError, match="already exists"):
        writer.create(RUN_ID, manifest)


def test_find_active_is_none_without_runs(registry):
    assert registry.find_active() is None


def test_find_active_skips_directories_without_a_record(registry):
    (registry.root / "made-by-run-sh").mkdir(parents=True)

    assert registry.find_active() is None


# ── run ids ─────────────────────────────────────────────────────────────────────────────


def test_first_run_id_starts_the_sequence(registry):
    assert registry.next_run_id("lab-local-01") == "lab-local-01-0001"


def test_next_run_id_follows_the_highest_one(registry):
    for name in ("lab-local-01-0002", "lab-local-01-0010", "lab-local-01-ad01-0099", "other-0500"):
        (registry.root / name).mkdir(parents=True)

    assert registry.next_run_id("lab-local-01") == "lab-local-01-0011"
