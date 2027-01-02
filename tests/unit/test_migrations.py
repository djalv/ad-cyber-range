"""Documents of older versions: read as they are, and rewritten by ``adlab upgrade``."""

import json

import pytest

from adlab.engine.migrations import RUN_STEPS, migrate
from adlab.engine.runs import RunRegistry
from adlab.errors import RunError, VersionError

RUN_ID = "run-0001"


def _rename(document):
    return {"title": document["name"]}


def _shout(document):
    return {**document, "title": document["title"].upper()}


def test_every_step_since_the_documents_version_is_applied_in_order():
    old = {"schema_version": 1, "name": "echo"}

    assert migrate(old, (_rename, _shout)) == {"schema_version": 3, "title": "ECHO"}
    assert old == {"schema_version": 1, "name": "echo"}


def test_current_document_is_left_as_it_is():
    assert migrate({"schema_version": 2, "title": "x"}, (_rename,)) == {
        "schema_version": 2,
        "title": "x",
    }


def test_document_of_a_newer_version_is_refused():
    with pytest.raises(VersionError, match="version 3, and this adlab knows up to 2"):
        migrate({"schema_version": 3}, (_rename,))


@pytest.mark.parametrize("version", [None, "1", True, 0, -1])
def test_document_without_a_usable_version_is_left_to_its_validator(version):
    assert migrate({"schema_version": version}, (_rename,)) == {"schema_version": version}


# ── the run records ─────────────────────────────────────────────────────────────────────


@pytest.fixture
def old_record(tmp_path):
    """Write a record as the first version of the engine did, in the state it was left in."""

    def _write(*states):
        history = [{"state": state, "at": "2026-12-26T12:00:00Z"} for state in ("PLANNED", *states)]
        record = {
            "schema_version": 1,
            "run_id": RUN_ID,
            "scenario": "AD-01",
            "revision": 1,
            "seed": 82914,
            "mode": "guided",
            "placement": "single",
            "variant": "hardened",
            "state": history[-1]["state"],
            "history": history,
            "resources": [],
            "completed_phases": [],
        }
        path = tmp_path / RUN_ID / "run.json"
        path.parent.mkdir()
        path.write_text(json.dumps(record), encoding="utf-8")
        return path

    return _write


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
def test_access_nobody_wrote_down_is_not_taken_as_closed(tmp_path, old_record, states, is_open):
    old_record(*states)

    record = RunRegistry(tmp_path).get(RUN_ID)

    assert (record.schema_version, record.access_open) == (4, is_open)
    assert record.reservations == ()


def test_step_of_a_record_without_codes_has_none(tmp_path, old_record):
    path = old_record("CONFIGURING")
    step = {"name": "ad_ds", "started_at": "2026-12-31T12:00:00Z", "failure": "no"}
    record = {**json.loads(path.read_text(encoding="utf-8")), "schema_version": 3}
    record |= {"steps": [step], "access_open": False, "reservations": []}
    path.write_text(json.dumps(record), encoding="utf-8")

    (read,) = RunRegistry(tmp_path).get(RUN_ID).steps

    assert (read.failure, read.code) == ("no", "")


def test_old_record_is_rewritten_only_when_asked(tmp_path, old_record):
    path = old_record("DESTROYED")
    registry = RunRegistry(tmp_path)
    before = registry.get(RUN_ID)

    assert registry.list_outdated() == {RUN_ID: 1}
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1

    with registry.writing() as writer:
        writer.migrate(RUN_ID)

    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 1 + len(RUN_STEPS)
    assert registry.list_outdated() == {}
    assert registry.get(RUN_ID) == before
    assert "record migrated to version 4" in (path.parent / "events.jsonl").read_text(
        encoding="utf-8"
    )


def test_record_of_a_newer_version_stops_the_engine(tmp_path, old_record):
    path = old_record("ACTIVE")
    path.write_text(path.read_text(encoding="utf-8").replace('n": 1', 'n": 9', 1), encoding="utf-8")

    with pytest.raises(RunError, match="this adlab knows up to 4"):
        RunRegistry(tmp_path).find_active()
