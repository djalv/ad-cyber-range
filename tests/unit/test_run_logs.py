"""Reading a run's logs: which there are, and what the modes that hide the family allow."""

import os

import pytest

from adlab import service
from adlab.errors import RunError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID


@pytest.fixture
def deploy(lab, backend):
    """Deploy AD-01 in a mode; every tool says something."""

    def _deploy(mode=Mode.guided):
        lab.said = "all good"
        service.deploy_run(DeploymentRequest("AD-01", mode=mode), backend)
        return lab.root / RUN_ID / "logs"

    return _deploy


def test_logs_are_listed_in_the_order_they_were_last_written(deploy):
    directory = deploy()
    for age, name in enumerate(("gates", "common", "provisioning")):
        os.utime(directory / f"{name}.log", (2_000_000_000 - age, 2_000_000_000 - age))

    phases = [log.phase for log in service.list_run_logs(RUN_ID)]

    assert phases[-3:] == ["provisioning", "common", "gates"]
    assert "ad_ds" in phases


def test_a_phases_log_is_shown_whole(deploy):
    deploy()

    assert service.read_run_log(RUN_ID, "ad_ds") == "ad_ds all good\n"


def test_unknown_phase_is_refused_with_the_ones_that_have_a_log(deploy):
    deploy()

    with pytest.raises(RunError, match=r"no log of 'ad_dc'.*ad_ds"):
        service.read_run_log(RUN_ID, "ad_dc")


@pytest.mark.parametrize("phase", ["../run", "../../secrets/x", "/etc/passwd", ""])
def test_phase_never_points_outside_the_logs(deploy, phase):
    directory = deploy()
    (directory.parent / "run.log").write_text("not a phase's log", encoding="utf-8")

    with pytest.raises(RunError, match="no log of"):
        service.read_run_log(RUN_ID, phase)


def test_run_without_logs_lists_none(deploy):
    directory = deploy()
    for path in directory.iterdir():
        path.unlink()
    directory.rmdir()

    assert service.list_run_logs(RUN_ID) == ()


def test_unknown_run_has_no_logs(lab):
    assert lab.calls == []
    with pytest.raises(RunError, match="no run"):
        service.list_run_logs("lab-local-01-0404")


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_logs_give_the_family_away_only_when_asked_to(deploy, mode):
    deploy(mode)

    with pytest.raises(RunError, match=rf"{mode.value} mode.*--reveal"):
        service.list_run_logs(RUN_ID)
    with pytest.raises(RunError, match="--reveal"):
        service.read_run_log(RUN_ID, "service_accounts")
    assert "service_accounts" in {log.phase for log in service.list_run_logs(RUN_ID, reveal=True)}
    assert "all good" in service.read_run_log(RUN_ID, "service_accounts", reveal=True)


def test_text_from_the_lab_cannot_drive_the_operators_terminal(deploy):
    directory = deploy()
    text = "ok\r\n\x1b[2J\x9b1mname\x07\tcolumn é\n"
    (directory / "common.log").write_text(text, encoding="utf-8", newline="")

    assert service.read_run_log(RUN_ID, "common") == "ok\n[2J1mname\tcolumn é\n"


def test_log_that_is_not_text_is_still_shown(deploy):
    directory = deploy()
    (directory / "common.log").write_bytes(b"caf\xe9\n")

    assert service.read_run_log(RUN_ID, "common") == "caf\N{REPLACEMENT CHARACTER}\n"
