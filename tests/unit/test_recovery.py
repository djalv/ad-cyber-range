"""Whether an operation may be tried again is a rule, and never a guess of whoever asks."""

from datetime import UTC, datetime

import pytest

from adlab.engine.recovery import MAX_SAME_FAILURES, judge_retry
from adlab.engine.runs import StepRun
from adlab.engine.states import RunState
from adlab.models import Retry

NOW = datetime(2027, 1, 2, tzinfo=UTC)


def step(name="ad_ds", code="", *, ended=True):
    failure = "it stopped" if code else ""
    return StepRun(
        name=name, started_at=NOW, ended_at=NOW if ended else None, failure=failure, code=code
    )


def test_what_reached_its_end_needs_no_other_try():
    assert judge_retry(RunState.READY, (step(),)) is Retry.NOT_NEEDED


@pytest.mark.parametrize("state", [RunState.CONFIGURING, RunState.DESTROYING])
def test_uncertain_operation_is_reconciled_first(state):
    assert judge_retry(state, (step(), step("sql", ended=False))) is Retry.RECONCILE_FIRST


@pytest.mark.parametrize("code", ["error.hosts-unreachable", "error.provider", "error.gate"])
def test_failure_may_be_continued_if_a_person_starts_it(code):
    assert judge_retry(RunState.FAILED, (step(code=code),)) is Retry.AFTER_APPROVAL


@pytest.mark.parametrize("code", ["error.credentials", "error.capacity"])
def test_refused_access_and_missing_room_are_corrected_first(code):
    assert judge_retry(RunState.FAILED, (step(code=code),)) is Retry.CORRECT_FIRST


def test_same_failure_again_and_again_is_corrected_first():
    failed = step(code="error.hosts-unreachable")
    before = (step("provision"), failed) * (MAX_SAME_FAILURES - 1)

    assert judge_retry(RunState.FAILED, before) is Retry.AFTER_APPROVAL
    assert judge_retry(RunState.FAILED, (*before, failed)) is Retry.CORRECT_FIRST


def test_success_in_between_starts_the_count_again():
    failed = step(code="error.hosts-unreachable")

    assert judge_retry(RunState.FAILED, (failed, failed, step(), failed)) is Retry.AFTER_APPROVAL


def test_another_cause_starts_the_count_again():
    failed = step(code="error.hosts-unreachable")

    steps = (failed, failed, step(code="error.provider"))

    assert judge_retry(RunState.FAILED, steps) is Retry.AFTER_APPROVAL


@pytest.mark.parametrize("last", [step(code="error.containment"), step("stop the machines")])
def test_quarantined_run_is_never_continued(last):
    assert judge_retry(RunState.QUARANTINED, (last,)) is Retry.NEVER
