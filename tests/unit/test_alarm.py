"""The timer that ends an engagement: systemd keeps it, and a restart does not lose it."""

import os
import shutil
import subprocess
from datetime import UTC, datetime

import pytest

from adlab.errors import ProviderError
from adlab.providers.alarm import SystemdAlarm

RUN_ID = "lab-local-01-0001"
AT = datetime(2027, 1, 8, 21, 30, 5, tzinfo=UTC)
UNIT = f"adlab-finish-{RUN_ID}"


@pytest.fixture
def systemctl(tmp_path, monkeypatch):
    """A ``systemctl`` that notes what it was asked, and fails if the test wants it to."""
    directory = tmp_path / "bin"
    directory.mkdir()
    log = tmp_path / "calls"
    log.touch()
    script = directory / "systemctl"
    script.write_text(
        f'#!/bin/sh\necho "$@" >> {log}\n'
        f'if [ -f {tmp_path}/broken ]; then echo "Failed to connect to bus" >&2; exit 1; fi\n'
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.fixture
def alarm(tmp_path, systemctl):  # noqa: ARG001  # it is what the alarm runs
    units = tmp_path / "units"
    units.mkdir()
    return SystemdAlarm(units)


def read_units(tmp_path):
    return {path.name: path.read_text() for path in (tmp_path / "units").iterdir()}


def test_alarm_rings_at_its_time_even_if_the_machine_was_off(alarm, tmp_path):
    alarm.set(RUN_ID, AT)

    timer = read_units(tmp_path)[f"{UNIT}.timer"]
    assert "OnCalendar=2027-01-08 21:30:05 UTC\n" in timer
    assert "Persistent=true\n" in timer
    assert "WantedBy=timers.target\n" in timer


def test_alarm_finishes_the_run_and_tries_until_it_worked(alarm, tmp_path, monkeypatch):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))

    alarm.set(RUN_ID, AT)

    service = read_units(tmp_path)[f"{UNIT}.service"]
    assert f"/adlab finish {RUN_ID}\n" in service
    assert "Restart=on-failure\n" in service
    assert "StartLimitIntervalSec=0\n" in service
    assert f'"ADLAB_RUNS_DIR={tmp_path / "runs"}"' in service


def test_alarm_holds_no_secret(alarm, tmp_path, monkeypatch):
    monkeypatch.setenv("OPNSENSE_API_SECRET", "Hunter2")

    alarm.set(RUN_ID, AT)

    assert "Hunter2" not in "".join(read_units(tmp_path).values())


def test_alarm_is_loaded_enabled_and_started(alarm, systemctl):
    alarm.set(RUN_ID, AT)

    assert systemctl.read_text().splitlines() == [
        "daemon-reload",
        f"enable --quiet {UNIT}.timer",
        f"restart {UNIT}.timer",
    ]


def test_cancelled_alarm_leaves_nothing(alarm, tmp_path, systemctl):
    alarm.set(RUN_ID, AT)
    systemctl.write_text("")

    alarm.cancel(RUN_ID)

    assert read_units(tmp_path) == {}
    assert systemctl.read_text().splitlines() == [
        f"disable --quiet --now {UNIT}.timer",
        f"clean --what=state {UNIT}.timer",
        "daemon-reload",
    ]


def test_run_without_an_alarm_needs_no_systemd(alarm, tmp_path, systemctl):
    (tmp_path / "broken").touch()

    alarm.cancel(RUN_ID)

    assert systemctl.read_text() == ""


def test_alarm_that_could_not_be_set_is_an_error_and_leaves_nothing(alarm, tmp_path):
    (tmp_path / "broken").touch()

    with pytest.raises(ProviderError, match="Failed to connect to bus"):
        alarm.set(RUN_ID, AT)

    assert read_units(tmp_path) == {}


def test_directory_that_cannot_be_written_is_an_error(tmp_path):
    with pytest.raises(ProviderError, match="cannot write"):
        SystemdAlarm(tmp_path / "missing").set(RUN_ID, AT)


@pytest.mark.skipif(shutil.which("systemd-analyze") is None, reason="needs systemd")
def test_systemd_accepts_the_units(alarm, tmp_path):
    alarm.set(RUN_ID, AT)

    units = sorted(str(path) for path in (tmp_path / "units").iterdir())
    result = subprocess.run(  # noqa: S603  # our own files
        ["systemd-analyze", "verify", "--man=no", *units],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    assert UNIT not in result.stderr
