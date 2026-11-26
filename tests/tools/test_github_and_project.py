"""The gh client's retries and GraphQL literals, and the project's weeks and phases."""

import datetime as dt
import json
import subprocess

import pytest

from tools.planning import github, plan, project


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("GREEN", "GREEN"),
        ("Backlog", '"Backlog"'),
        (True, "true"),
        (2.5, "2.5"),
        ({"a": ["X_Y", 1]}, "{a: [X_Y, 1]}"),
    ],
)
def test_graphql_literals(value, expected):
    assert github._literal(value) == expected


def _completed(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr=stderr)


@pytest.fixture
def gh(monkeypatch):
    monkeypatch.setattr(github.shutil, "which", lambda _name: "/usr/bin/gh")
    return github.GitHub("owner/repo", attempts=3, sleep=lambda _seconds: None)


def test_graphql_retries_transient_errors(monkeypatch, gh):
    answers = iter(
        [_completed(returncode=1, stderr="HTTP 502"), _completed(json.dumps({"data": {"ok": 1}}))]
    )
    monkeypatch.setattr(github.subprocess, "run", lambda *_a, **_k: next(answers))

    assert gh.graphql("query { ok }") == {"ok": 1}


def test_graphql_does_not_retry_real_errors(monkeypatch, gh):
    calls = []

    def run(*_args, **_kwargs):
        calls.append(1)
        return _completed(json.dumps({"errors": [{"message": "Field 'nope' doesn't exist"}]}))

    monkeypatch.setattr(github.subprocess, "run", run)

    with pytest.raises(github.GitHubError, match="nope"):
        gh.graphql("query { nope }")
    assert len(calls) == 1


def test_missing_gh_is_reported(monkeypatch):
    monkeypatch.setattr(github.shutil, "which", lambda _name: None)

    with pytest.raises(github.GitHubError, match="not installed"):
        github.GitHub("owner/repo")


def test_weeks_run_monday_to_sunday_after_a_short_first_week():
    weeks = project.weeks()

    assert weeks[0] == {"title": "Week 1", "startDate": "2026-12-03", "duration": 4}
    assert all(dt.date.fromisoformat(w["startDate"]).weekday() == 0 for w in weeks[1:])
    last = weeks[-1]
    assert (
        dt.date.fromisoformat(last["startDate"]) + dt.timedelta(days=last["duration"]) > project.END
    )


def test_phase_ranges_list_the_routine_last():
    ranges = project.phase_ranges()

    assert next(iter(ranges.items())) == (plan.F0, (1, 3))
    assert list(ranges)[-1] == plan.ROUTINE


class _BoardGitHub:
    """Answers the two progress queries with a tiny board."""

    owner = "owner"

    def graphql(self, query, **_variables):
        if "projectsV2" in query:
            return {"user": {"projectsV2": {"nodes": [{"id": "P1", "title": project.TITLE}]}}}
        items = [
            {"day": {"number": 1}, "status": {"name": "Done"}, "actual": {"number": 3.5}},
            {"day": {"number": 4}, "status": {"name": "Today"}, "actual": None},
            {"day": {"number": 5}, "status": {"name": "In review"}, "actual": None},
            {"day": None, "status": {"name": "Done"}, "actual": None},  # not a plan item
        ]
        return {"node": {"items": {"nodes": items}}}


def test_fetch_progress_maps_board_statuses_to_the_workbook():
    progress = project.fetch_progress(_BoardGitHub())

    assert progress == {1: ("Done", 3.5), 4: ("In progress", None), 5: ("In progress", None)}
