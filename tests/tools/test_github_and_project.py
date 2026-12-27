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


def test_the_board_covers_the_whole_plan():
    assert max(plan.DATES.values()) == project.END
    assert f"D{len(plan.DAYS)}" in project.readme()


def test_every_phase_has_a_color():
    assert set(project.PHASE_COLORS) >= set(plan.PHASES)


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
        return {"node": {"items": {"nodes": items, "pageInfo": {"hasNextPage": False}}}}


def test_fetch_progress_maps_board_statuses_to_the_workbook():
    progress = project.fetch_progress(_BoardGitHub())

    assert progress == {1: ("Done", 3.5), 4: ("In progress", None), 5: ("In progress", None)}


class _PagedGitHub:
    """Answers any items query with two pages."""

    def __init__(self):
        self.cursors = []

    def graphql(self, _query, **variables):
        self.cursors.append(variables.get("after"))
        last = len(self.cursors) == 2
        page = {"hasNextPage": not last, "endCursor": None if last else "C1"}
        return {"node": {"items": {"nodes": [len(self.cursors)], "pageInfo": page}}}


def test_items_are_read_page_by_page():
    gh = _PagedGitHub()

    assert project._items(gh, "query", "P1") == [1, 2]
    assert gh.cursors == [None, "C1"]


def _apply(moves, order):
    order = list(order)
    for item, after in moves:
        order.remove(item)
        order.insert(order.index(after) + 1 if after else 0, item)
    return order


@pytest.mark.parametrize(
    ("current", "count"),
    [("ABCDE", 0), ("ABDEC", 1), ("EABCD", 1), ("BCDEA", 1), ("CBADE", 2)],
)
def test_only_items_out_of_place_are_moved(current, count):
    moves = project._moves(list(current), list("ABCDE"))

    assert _apply(moves, current) == list("ABCDE")
    assert len(moves) == count


class _OrderGitHub:
    """A board whose three items are in the order of their numbers."""

    repo = "owner/repo"

    def __init__(self, numbers):
        self.numbers = numbers
        self.moves = []

    def run(self, *_args):
        return [{"id": f"I{n}", "number": n, "title": f"D{n} · Task"} for n in self.numbers]

    def graphql(self, _query, **_variables):
        nodes = [{"id": str(n), "content": {"number": n}} for n in self.numbers]
        return {"node": {"items": {"nodes": nodes, "pageInfo": {"hasNextPage": False}}}}

    def mutate_many(self, mutation, inputs, **_options):
        if mutation == "updateProjectV2ItemPosition":
            self.moves += [(move["itemId"], move.get("afterId")) for move in inputs]


def test_the_board_is_in_the_order_of_the_work_not_of_the_numbers():
    # D136 is a training that waits for its turn while D139 is written.
    gh = _OrderGitHub([136, 139])

    items = project.add_items(gh, "P1")

    assert list(items) == [139, 136]
    assert _apply(gh.moves, ["136", "139"]) == ["139", "136"]


def test_values_already_on_the_board_are_not_written_again():
    day = plan.DAYS[33]
    node = {
        "day": {"number": 34},
        "planned": {"date": plan.DATES[34].isoformat()},
        "phase": {"name": day.phase},
        "kind": {"name": day.kind},
        "estimate": {"number": 99},
        "status": {"name": "Today"},
        "week": {"title": "Week 5"},
    }

    assert project._changed_values(34, node) == {"Estimate (h)": day.hours}


def test_a_new_item_starts_in_the_backlog_of_its_planned_week():
    changed = project._changed_values(34, {})

    assert changed["Status"] == "Backlog"
    assert changed["Week"] == "Week 5"


@pytest.mark.parametrize(
    ("status", "replan", "expected"),
    [("Backlog", True, "Week 5"), ("Backlog", False, None), ("Blocked", True, None)],
)
def test_a_replan_moves_the_week_of_what_has_not_started(status, replan, expected):
    item = {"status": {"name": status}, "week": {"title": "Week 9"}}

    assert project._changed_values(34, item, replan=replan).get("Week") == expected


class _WeekGitHub:
    """A board whose Week field ends too early; the API gives new ids and forgets the values."""

    def __init__(self):
        self.titles = ["Week 1", "Week 2"]
        self.week_of = {"I1": "Week 2", "I2": None}
        self.generation = 0

    def _iterations(self, titles):
        return [{"id": f"{t}/{self.generation}", "title": t, "startDate": "x"} for t in titles]

    def field(self):
        return {
            "id": "F1",
            "name": "Week",
            "configuration": {
                "iterations": self._iterations(self.titles[1:]),
                "completedIterations": self._iterations(self.titles[:1]),
            },
        }

    def graphql(self, query, **_variables):
        if "fields(first" in query:
            return {"node": {"fields": {"nodes": [self.field()]}}}
        nodes = [
            {"id": item, "status": None, "week": {"title": week} if week else None}
            for item, week in self.week_of.items()
        ]
        return {"node": {"items": {"nodes": nodes, "pageInfo": {"hasNextPage": False}}}}

    def mutate_many(self, mutation, inputs, selection, chunk=10):
        del selection, chunk
        if mutation == "updateProjectV2Field":
            wanted = inputs[0]["iterationConfiguration"]["iterations"]
            self.titles = [str(w["title"]) for w in wanted]
            self.week_of = dict.fromkeys(self.week_of)
            self.generation += 1
        else:
            for change in inputs:
                title, _, generation = str(change["value"]["iterationId"]).partition("/")
                assert int(generation) == self.generation
                self.week_of[str(change["itemId"])] = title


def _week(number):
    return {"title": f"Week {number}", "startDate": "2026-12-03", "duration": 7}


def test_new_weeks_are_added_without_losing_the_items_weeks():
    gh = _WeekGitHub()

    project.extend_weeks(gh, "P1", gh.field(), [_week(1), _week(2), _week(3)])

    assert gh.titles == ["Week 1", "Week 2", "Week 3"]
    assert gh.week_of == {"I1": "Week 2", "I2": None}


def test_a_week_field_that_is_long_enough_is_left_alone():
    gh = _WeekGitHub()

    project.extend_weeks(gh, "P1", gh.field(), [_week(1), _week(2)])

    assert gh.generation == 0
