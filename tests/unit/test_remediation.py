"""The fix: the student comes back to apply what they recommended, and the lab checks it."""

import copy
import json
from base64 import b64encode
from datetime import UTC, datetime, timedelta

import pytest
import yaml

from adlab import service
from adlab.engine.contract import REMEDIATION_WINDOW
from adlab.engine.ports import CheckAnswer
from adlab.engine.states import RunState
from adlab.errors import ContainmentError, GateError, ProviderError, RunError
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.settings import runs_dir
from tests.fakes import FakeLab
from tests.reports import BODY, VALID_REPORT, write_report

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
OTHER_KEY = b64encode(b"another-" * 4).decode()
ADMIN = "adm-assessor"
HYPERVISOR = "192.168.1.50"


@pytest.fixture
def report(lab, backend, tmp_path):
    """Take AD-01 to an accepted report; the calls start again from none."""

    def _report(mode=Mode.guided):
        service.deploy_run(DeploymentRequest("AD-01", mode=mode, variant="default"), backend)
        service.export_access(RUN_ID, KEY, backend)
        service.finish_run(RUN_ID, backend)
        path = write_report(tmp_path / "report.md", copy.deepcopy(VALID_REPORT), BODY)
        service.submit_report(RUN_ID, path, backend)
        lab.calls.clear()
        return lab

    return _report


@pytest.fixture
def reopen(report, backend):
    """Take AD-01 to the student's second window; the calls start again from none."""

    def _reopen(mode=Mode.guided):
        lab = report(mode)
        service.open_remediation(RUN_ID, KEY, backend)
        lab.calls.clear()
        return lab

    return _reopen


def read_retest():
    return json.loads((runs_dir() / RUN_ID / "facts.json").read_text(encoding="utf-8"))["retest"]


def verdicts(retest):
    return {fact.id: fact.verdict.value for fact in retest.facts}


# ── the second window ───────────────────────────────────────────────────────────────────


def test_access_reopens_only_after_the_boundary_and_the_account(report, backend):
    lab = report()

    handover = service.open_remediation(RUN_ID, KEY, backend)

    assert lab.calls == [
        "open admin path",
        "create probes",
        "probe 10.29.10.250",
        "destroy probes",
        "remediation",
        "close admin path",
        "set alarm",
        "authorize",
    ]
    assert lab.student[0] == KEY
    assert (lab.state, lab.record.access_open) == (RunState.REMEDIATING, True)
    assert lab.alarms[RUN_ID] == handover.closes_at
    assert handover.closes_at == lab.record.history[-1].at + REMEDIATION_WINDOW


def test_account_is_the_runs_own_and_expires_by_itself(report, backend):
    lab = report()
    before = datetime.now(UTC).replace(microsecond=0)

    account = service.open_remediation(RUN_ID, KEY, backend).account

    kept = lab.read_confidential("secrets/remediation-passwords.yml").replace("!unsafe ", "")
    assert yaml.safe_load(kept) == {"adlab_remediation_passwords": {ADMIN: account.password}}
    assert account.user == ADMIN
    assert account.password not in repr(account)
    asked = lab.asked["remediation"]
    assert asked["adlab_remediation_account"] == ADMIN
    assert datetime.fromisoformat(asked["adlab_remediation_until"]) >= before + REMEDIATION_WINDOW
    assert account.password not in json.dumps(asked)
    assert account.password not in service.read_run_log(RUN_ID, "remediation")


def test_boundary_that_leaks_quarantines_the_run(report, backend):
    lab = report()
    lab.open_addresses.add(HYPERVISOR)

    with pytest.raises(ContainmentError, match=f"QUARANTINED.*\n.*adlab destroy {RUN_ID}"):
        service.open_remediation(RUN_ID, KEY, backend)

    assert lab.student is None
    assert not lab.admin_path_is_open
    assert lab.state is RunState.QUARANTINED
    assert "power off" in lab.calls
    assert "remediation" not in lab.calls


def test_boundary_nobody_could_judge_keeps_the_access_closed(report, backend):
    lab = report()
    lab.errors["create probes"] = [ProviderError("no space left")]

    with pytest.raises(GateError, match="no space left"):
        service.open_remediation(RUN_ID, KEY, backend)

    assert (lab.state, lab.student) == (RunState.FINISHED, None)
    assert not lab.admin_path_is_open


@pytest.mark.parametrize("call", ["remediation", "close admin path", "set alarm", "authorize"])
def test_access_that_could_not_open_stays_closed(report, backend, call):
    lab = report()
    lab.errors[call] = [ProviderError("no answer")]

    with pytest.raises(ProviderError, match="no answer"):
        service.open_remediation(RUN_ID, KEY, backend)

    assert lab.student is None
    assert lab.record.access_open is False
    service.open_remediation(RUN_ID, KEY, backend)  # and it can be tried again
    assert lab.student is not None


def test_another_key_does_not_move_the_end(reopen, backend):
    lab = reopen()
    end = lab.alarms[RUN_ID]

    handover = service.open_remediation(RUN_ID, OTHER_KEY, backend)

    assert handover.closes_at == lab.alarms[RUN_ID] == end
    assert lab.student[0] == OTHER_KEY
    assert lab.calls[0] == "revoke"  # the student and the controller are never in together


def test_nobody_gets_in_after_the_end(reopen, backend):
    lab = reopen()

    with pytest.raises(RunError, match=f"window is over.*adlab retest {RUN_ID}"):
        service.open_remediation(RUN_ID, KEY, backend, now=lab.alarms[RUN_ID])

    assert lab.calls == []


def test_fix_needs_the_report_that_recommends_it(lab, backend):
    service.deploy_run(DeploymentRequest("AD-01", variant="default"), backend)
    service.export_access(RUN_ID, KEY, backend)
    service.finish_run(RUN_ID, backend)

    with pytest.raises(RunError, match="adlab report"):
        service.open_remediation(RUN_ID, KEY, backend)

    assert lab.state is RunState.FINISHED


@pytest.mark.parametrize("state", [RunState.READY, RunState.ACTIVE, RunState.DESTROYED])
def test_fix_comes_after_the_engagement(report, backend, state):
    lab = report()
    lab.set_state(state)

    with pytest.raises(RunError, match=state.value):
        service.open_remediation(RUN_ID, KEY, backend)


def test_something_that_is_no_key_opens_nothing(report, backend):
    lab = report()

    with pytest.raises(RunError, match="WireGuard public key"):
        service.open_remediation(RUN_ID, "not-a-key", backend)

    assert lab.calls == []


def test_ordinary_export_does_not_open_the_second_window(reopen, backend):
    lab = reopen()

    with pytest.raises(RunError, match="REMEDIATING"):
        service.export_access(RUN_ID, KEY, backend)

    assert lab.calls == []


def test_status_counts_the_second_window(reopen):
    lab = reopen()
    now = lab.record.history[-1].at + timedelta(minutes=15)

    access = service.find_run_status(RUN_ID, now=now).access

    assert (access.is_open, access.minutes_left) == (True, 30)


def test_end_of_the_second_window_only_closes_it(reopen, backend):
    lab = reopen()

    service.finish_run(RUN_ID, backend)
    service.finish_run(RUN_ID, backend)

    assert (lab.state, lab.record.access_open) == (RunState.REMEDIATING, False)
    assert (lab.student, lab.alarms) == (None, {})


def test_run_can_be_destroyed_with_the_second_window_open(reopen, backend):
    lab = reopen()

    service.destroy_run(RUN_ID, backend)

    assert lab.state is RunState.DESTROYED
    assert (lab.student, lab.alarms) == (None, {})


# ── the retest ──────────────────────────────────────────────────────────────────────────


def test_retest_shuts_the_student_out_and_takes_the_account_back_first(reopen, backend):
    lab = reopen()

    service.retest_run(RUN_ID, backend)

    assert lab.calls == [
        "revoke",
        "open admin path",
        "remediation",
        "collect answers retest_ad01 default",
        "collect answers gate_ad01 default",
        "close admin path",
    ]
    assert lab.asked["remediation"]["adlab_remediation_until"] == ""
    assert (lab.student, lab.alarms, lab.admin_path_is_open) == (None, {}, False)
    assert lab.state is RunState.REMEDIATING


def test_fix_that_works_passes(reopen, backend):
    reopen()

    retest = service.retest_run(RUN_ID, backend)

    assert retest.has_passed
    assert verdicts(retest) == {"exposure": "PASS", "services": "PASS"}
    assert [fact["verdict"] for fact in read_retest()["facts"]] == ["PASS"] * 2


def test_exposure_that_is_still_there_fails(reopen, backend):
    lab = reopen()
    lab.exposure = CheckAnswer(passed=False, evidence="an account still has a service name")

    retest = service.retest_run(RUN_ID, backend)

    assert not retest.has_passed
    assert verdicts(retest)["exposure"] == "FAIL"


def test_fix_that_breaks_the_application_fails(reopen, backend):
    """EG-06."""
    lab = reopen()
    lab.application = CheckAnswer(passed=False, evidence="HTTP 503 to a domain user")

    retest = service.retest_run(RUN_ID, backend)

    assert not retest.has_passed
    assert verdicts(retest) == {"exposure": "PASS", "services": "FAIL"}


@pytest.mark.parametrize(
    ("call", "fact"),
    [
        ("collect answers retest_ad01 default", "exposure"),
        ("collect answers gate_ad01 default", "services"),
    ],
)
def test_what_nobody_could_tell_is_unknown(reopen, backend, call, fact):
    lab = reopen()
    lab.errors[call] = [ProviderError("no answer")]

    retest = service.retest_run(RUN_ID, backend)

    assert not retest.has_passed
    assert [name for name, verdict in verdicts(retest).items() if verdict == "UNKNOWN"] == [fact]
    assert "no answer" in service.read_run_log(RUN_ID, "retest")


def test_account_that_could_not_be_deleted_does_not_hide_the_verdict(reopen, backend):
    lab = reopen()
    lab.errors["remediation"] = [ProviderError("no answer")]

    retest = service.retest_run(RUN_ID, backend)

    assert (retest.has_passed, retest.is_account_deleted) == (True, False)
    assert read_retest()["is_account_deleted"] is False


def test_retest_knows_what_changed_since_the_engagement(reopen, backend):
    lab = reopen()

    service.retest_run(RUN_ID, backend)

    finished = lab.record.entered_at(RunState.FINISHED)
    asked = lab.asked["retest_ad01"]["adlab_finished_at"]
    assert datetime.fromisoformat(asked) == finished.replace(microsecond=0)


def test_student_who_may_still_be_in_is_not_retested(reopen, backend):
    lab = reopen()
    lab.errors["revoke"] = [ProviderError("RUN_ALLOWED is still open on the gateway")]

    with pytest.raises(ProviderError, match="still open"):
        service.retest_run(RUN_ID, backend)

    assert lab.calls == ["revoke"]
    assert RUN_ID in lab.alarms  # it tries again


def test_fix_may_be_improved_and_retested_within_the_window(reopen, backend):
    lab = reopen()
    lab.exposure = CheckAnswer(passed=False, evidence="still there")
    service.retest_run(RUN_ID, backend)

    service.open_remediation(RUN_ID, KEY, backend)
    lab.exposure = CheckAnswer(passed=True, evidence="gone")

    assert service.retest_run(RUN_ID, backend).has_passed
    assert read_retest()["facts"][0]["verdict"] == "PASS"


def test_retest_keeps_the_facts_of_the_report(reopen, backend):
    reopen()
    path = runs_dir() / RUN_ID / "facts.json"
    before = json.loads(path.read_text(encoding="utf-8"))

    service.retest_run(RUN_ID, backend)

    after = json.loads(path.read_text(encoding="utf-8"))
    assert before.pop("retest") is None
    assert after.pop("retest")
    assert after == before


def test_run_without_a_second_window_has_nothing_to_retest(report, backend):
    report()

    with pytest.raises(RunError, match=f"adlab remediate {RUN_ID}"):
        service.retest_run(RUN_ID, backend)


def test_report_is_not_taken_once_the_fix_started(reopen, backend, tmp_path):
    reopen()

    with pytest.raises(RunError, match="REMEDIATING"):
        service.submit_report(RUN_ID, tmp_path / "report.md", backend)
