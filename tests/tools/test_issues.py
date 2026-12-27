"""Issue generation: dependency parsing, labels, body rendering and the drift sync."""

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
    days = {n: day for n, day in enumerate(plan.DAYS, start=1) if day.phase == plan.F11}

    assert all(
        issues.labels_for(n, day) == ["build", "docs", "scenario"] for n, day in days.items()
    )
    # AD-03 trains in the MVP; every other text belongs to the Fundamental catalog.
    assert [issues.milestone_for(n, day) for n, day in days.items()] == [
        "M1 — MVP",
        *["M5 — Fundamental catalog"] * 6,
    ]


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
