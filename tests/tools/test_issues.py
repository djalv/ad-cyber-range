"""Issue generation: dependency parsing, labels, body rendering and the drift sync."""

import datetime as dt

import pytest

from tools.planning import issues, plan


class FakeGitHub:
    """Answers ``issue list`` with canned issues and records every other call."""

    repo = "owner/repo"

    def __init__(self, listed):
        self.listed = listed
        self.calls = []

    def run(self, *args):
        if args[:2] == ("issue", "list"):
            return self.listed
        self.calls.append(args)
        return None


def _issue(number, day_number, body=None, issue_of=None):
    day = plan.DAYS[day_number - 1]
    current = issues.render_body(day_number, day, issue_of or {})
    return {
        "number": number,
        "title": issues.issue_title(day_number, day),
        "body": current if body is None else body,
    }


EN_DASH = "\N{EN DASH}"  # the plan separates day ranges with it, not with a hyphen


@pytest.mark.parametrize(
    ("dep", "expected"),
    [
        ("—", []),
        ("1", [1]),
        ("1, 4", [1, 4]),
        (f"5{EN_DASH}10", [5, 6, 7, 8, 9, 10]),
        (f"1{EN_DASH}3, 7", [1, 2, 3, 7]),
    ],
)
def test_parse_deps(dep, expected):
    assert issues.parse_deps(dep) == expected


def test_branch_name_uses_the_first_five_words():
    assert issues.branch_name(1, plan.DAYS[0]) == "feat/d01-kickoff-inventory-the-16-gb"


def test_labels_and_milestone_of_a_review_day():
    day = plan.DAYS[3]

    assert issues.labels_for(4, day) == ["review"]
    assert issues.milestone_for(4, day) == "M0 — Foundation"


def test_labels_and_milestones_of_the_study_texts():
    first, last = plan.day_number("AD-03-text"), plan.day_number("AD-08-text")

    # AD-03 trains in the MVP; the rest of the level belongs to the Fundamental catalog.
    assert issues.labels_for(first, plan.DAYS[first - 1]) == ["build", "docs", "scenario"]
    assert issues.milestone_for(first, plan.DAYS[first - 1]) == "M1 — MVP"
    assert issues.milestone_for(last, plan.DAYS[last - 1]) == "M5 — Fundamental catalog"


def test_a_review_belongs_to_the_milestone_of_the_work_before_it():
    reviews = [n for n in plan.OPEN if n in plan.DATES and plan.DAYS[n - 1].kind == plan.REVIEW]

    for number in reviews:
        before = plan.TASKS[plan.TASKS.index(number) - 1]
        expected = issues.milestone_for(before, plan.DAYS[before - 1])
        assert issues.milestone_for(number, plan.DAYS[number - 1]) == expected


def test_every_day_has_a_milestone():
    titles = {title for title, _, _ in issues.milestones()}

    assert {
        issues.milestone_for(n, plan.DAYS[n - 1])
        for n in plan.ORDER
        if plan.DAYS[n - 1].kind != plan.LIGHT
    } == titles


def test_a_milestone_is_due_on_its_last_day():
    due = {title: date for title, date, _ in issues.milestones()}

    assert due["M0 — Foundation"] == dt.date(2026, 12, 18)
    assert due["M1 — MVP"] == plan.DATES[plan.day_number("release-0.1.0")]


@pytest.mark.parametrize(
    ("numbers", "expected"),
    [
        ([5], "5"),
        ([5, 6, 7], f"5{EN_DASH}7"),
        ([5, 6, 8], f"5{EN_DASH}8"),  # day 7 is a review
        ([5, 6, 12, 13], f"5{EN_DASH}6, 12{EN_DASH}13"),
    ],
)
def test_day_ranges(numbers, expected):
    assert issues.day_ranges(numbers) == expected


def test_issues_of_reviews_that_are_not_held_are_ignored():
    unused = next(n for n in range(1, len(plan.DAYS) + 1) if n not in plan.DATES)
    gh = FakeGitHub([{"number": 200, "title": f"D{unused} · Weekly review", "body": ""}])

    assert issues.existing_issues(gh) == {}


def test_the_body_leaves_the_date_to_the_board():
    assert "Planned date" not in issues.render_body(34, plan.DAYS[33], {})


def test_titles_with_three_digit_days_are_recognized():
    day = plan.DAYS[99]
    gh = FakeGitHub([{"number": 200, "title": issues.issue_title(100, day), "body": ""}])

    assert issues.issue_title(100, day).startswith("D100 · ")
    assert list(issues.existing_issues(gh)) == [100]


def test_body_links_dependencies_with_an_issue_and_names_the_others():
    day = plan.DAYS[4]  # D05 depends on days 1 and 4

    body = issues.render_body(5, day, {1: 6})

    assert "- #6" in body
    assert f"- Day 4 ({plan.DAYS[3].task})" in body
    assert body.count("- [ ] ") == len(day.steps)
    assert "branch `feat/d05-" in body


def test_sync_updates_drifted_issues_and_never_ticked_ones(capsys):
    drifted = _issue(10, 5, body="old text")
    ticked = _issue(11, 6, body="- [x] done by hand")
    # D07 depends on days 5 and 6, which have issues here, so its body links them.
    current = _issue(12, 7, issue_of={5: 10, 6: 11, 7: 12})
    gh = FakeGitHub([drifted, ticked, current])

    changed = issues.sync_issues(gh, apply=True)

    assert changed == [5]
    assert [call[:3] for call in gh.calls] == [("issue", "edit", "10")]
    assert "skip    #11" in capsys.readouterr().out


def test_sync_dry_run_changes_nothing():
    gh = FakeGitHub([_issue(10, 5, body="old text")])

    assert issues.sync_issues(gh, apply=False) == [5]
    assert gh.calls == []
