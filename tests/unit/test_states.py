"""Unit tests for the run lifecycle state machine."""

from itertools import pairwise

from adlab.engine.states import RunState, access_allowed, can_transition


def test_happy_path_transitions():
    chain = [
        RunState.PLANNED,
        RunState.PROVISIONING,
        RunState.CONFIGURING,
        RunState.VALIDATING,
        RunState.READY,
        RunState.ACTIVE,
        RunState.FINISHED,
        RunState.DESTROYING,
        RunState.DESTROYED,
    ]
    for src, dst in pairwise(chain):
        assert can_transition(src, dst), f"{src} -> {dst} should be allowed"


def test_access_only_in_the_engagement_and_in_the_fix():
    for state in RunState:
        expected = state in (RunState.READY, RunState.ACTIVE, RunState.REMEDIATING)
        assert access_allowed(state) is expected


def test_cannot_skip_validation_to_ready():
    assert not can_transition(RunState.CONFIGURING, RunState.READY)


def test_validating_can_quarantine():
    assert can_transition(RunState.VALIDATING, RunState.QUARANTINED)


def test_fix_comes_after_the_engagement_and_before_the_end():
    before = {state for state in RunState if can_transition(state, RunState.REMEDIATING)}
    after = {state for state in RunState if can_transition(RunState.REMEDIATING, state)}

    assert before == {RunState.FINISHED}
    assert after == {RunState.DESTROYING, RunState.QUARANTINED}


def test_destroyed_is_terminal():
    assert all(not can_transition(RunState.DESTROYED, s) for s in RunState)


def test_failed_run_may_only_be_provisioned_again_or_taken_down():
    allowed = {state for state in RunState if can_transition(RunState.FAILED, state)}

    assert allowed == {RunState.PROVISIONING, RunState.DESTROYING, RunState.QUARANTINED}
