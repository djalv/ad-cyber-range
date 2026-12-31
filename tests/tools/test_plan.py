"""The plan's invariants: the weekly rhythm, the order of the work and the covered specification."""

import datetime as dt
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from tools.planning import coverage, plan
from tools.planning.backlog import REVIEW_CHECKS
from tools.planning.model import (
    BUILD,
    F5,
    F6,
    TRAINING,
    Pace,
    ReviewCheck,
    Task,
    calendar,
    hold_reviews,
    parse_deps,
    schedule,
)

ROOT = Path(__file__).parents[2]
DAYS = [(number, plan.DAYS[number - 1]) for number in plan.ORDER]
MONDAY = dt.date(2027, 1, 4)
FAMILIES = [
    family["id"]
    for family in yaml.safe_load((ROOT / "scenarios/catalog.yaml").read_text())["families"]
]
# The acceptance criteria and gates the specification numbers, e.g. "N-02" or "G2a".
CRITERION = re.compile(r"\b(?:R0\d|G[0-6][a-g]?|(?:I|N|C|AI|EG|RV|HY)-0\d)\b")
SECTION = re.compile(r'h2\("(\d+\.\d+) ')
COMMAND = re.compile(r"adlab ([a-z]+(?: / [a-z]+)*)")


def _task(key, *needs, kind=BUILD, phase=F5):
    return Task(
        key=key,
        phase=phase,
        milestone="M1",
        kind=kind,
        task=f"Task {key}",
        steps=["One step."],
        done="Done.",
        hours=1,
        needs=needs,
    )


def _specification():
    return "\n".join(path.read_text() for path in sorted((ROOT / "tools/spec").glob("part*.py")))


def _dates(work, **pace):
    days, numbers = schedule(work, first=1)
    dates = calendar(days, range(1, len(days) + 1), Pace(**{"start": MONDAY, "tasks": 5} | pace))
    return {key: (dates[number] - MONDAY).days for key, number in numbers.items()}


# ── the numbers ──────────────────────────────────────────────────────────────────────────


def test_schedule_leaves_a_number_for_a_review_after_six_tasks():
    days, numbers = schedule([_task(k) for k in "abcdefgh"], first=34)

    assert [day.kind == plan.LIGHT for day in days] == [False] * 5 + [True] + [False] * 3
    assert numbers["e"] == 38
    assert numbers["f"] == 40


def test_schedule_turns_needs_into_day_numbers():
    days, _ = schedule([_task("a"), _task("b", 5, "a")], first=34)

    assert days[1].dep == "5, 34"


def test_schedule_refuses_a_need_that_comes_later():
    with pytest.raises(ValueError, match="'a' needs 'b'"):
        schedule([_task("a", "b"), _task("b")], first=34)


def test_a_task_added_later_takes_the_number_after_the_last_one():
    before, _ = schedule([_task("a"), _task("b")], first=34)
    days, numbers = schedule([_task("a"), _task("new", "a"), _task("b", "new")], 34, added=["new"])

    assert [day.task for day in days[:2]] == [day.task for day in before]
    assert numbers == {"a": 34, "new": 36, "b": 35}
    assert list(numbers) == ["a", "new", "b"]  # the order of the work
    assert days[1].dep == "36"


def test_a_second_addition_does_not_renumber_the_first():
    work = [_task("a"), _task("second"), _task("first"), _task("b")]

    _, numbers = schedule(work, first=34, added=["first", "second"])

    assert (numbers["first"], numbers["second"]) == (36, 37)


def test_an_added_task_still_needs_only_what_comes_before_it():
    with pytest.raises(ValueError, match="'new' needs 'b'"):
        schedule([_task("a"), _task("new", "b"), _task("b")], first=34, added=["new"])


def test_schedule_refuses_a_repeated_key():
    with pytest.raises(ValueError, match="'a' is used twice"):
        schedule([_task("a"), _task("a")], first=34)


# ── the calendar ─────────────────────────────────────────────────────────────────────────


def test_a_day_takes_as_many_tasks_as_the_pace_says():
    assert _dates([_task(k) for k in "abcde"], tasks=2) == {"a": 0, "b": 0, "c": 1, "d": 1, "e": 2}


def test_a_day_takes_no_more_trainings_than_the_pace_says():
    tasks = [_task("a", kind=TRAINING), _task("b", kind=TRAINING), _task("c")]

    assert _dates(tasks, trainings=1) == {"a": 0, "b": 1, "c": 0}


def test_a_task_waits_for_the_ones_it_needs():
    tasks = [_task("a", kind=TRAINING), _task("b", kind=TRAINING), _task("c", "b"), _task("d")]

    assert _dates(tasks, trainings=1) == {"a": 0, "b": 1, "c": 1, "d": 0}


def test_nothing_is_built_on_a_sunday_or_a_holiday():
    holidays = (MONDAY, MONDAY + dt.timedelta(days=1))

    assert _dates([_task("a")], holidays=holidays) == {"a": 2}
    assert _dates([_task("a")], start=MONDAY - dt.timedelta(days=1)) == {"a": 0}


def test_a_sunday_takes_the_next_review_and_the_rest_are_not_held():
    days, _ = schedule([_task(str(n)) for n in range(20)], first=1)

    dates = calendar(days, range(1, len(days) + 1), Pace(start=MONDAY, tasks=2))

    reviews = [n for n, day in enumerate(days, start=1) if day.kind == plan.LIGHT]
    assert [dates.get(n) for n in reviews] == [MONDAY + dt.timedelta(days=6), None, None]


def test_a_review_checks_the_phases_finished_since_the_last_one():
    days, _ = schedule([_task("a"), _task("b", phase=F6), *(_task(k) for k in "cdefgh")], first=1)
    checks = {F6: [ReviewCheck("leak check", ("Search the logs.",))]}
    dates = calendar(days, range(1, len(days) + 1), Pace(start=MONDAY, tasks=1))

    held = hold_reviews(days, dates, checks, week=6)

    review = held[3]  # number 4, the first one kept for a review
    assert review.kind == plan.REVIEW
    assert review.task == "Weekly review 6 + leak check, orphans and storage"
    assert "Search the logs." in review.steps


# ── the pace of the plan ─────────────────────────────────────────────────────────────────

OPEN = [(number, day) for number, day in DAYS if number in plan.OPEN]
ADDED = {plan.day_number(key) for key in plan.ADDED}


def test_every_task_has_a_date_and_every_date_a_task():
    work = {n for n, day in enumerate(plan.DAYS, start=1) if day.kind in (BUILD, TRAINING)}

    assert work <= set(plan.DATES)
    assert max(plan.DATES.values()) == plan.END


def test_a_date_has_at_most_five_tasks_and_two_trainings():
    tasks = Counter(plan.DATES[n] for n, day in OPEN if day.kind != plan.REVIEW)
    trainings = Counter(plan.DATES[n] for n, day in OPEN if day.kind == TRAINING)

    assert max(tasks.values()) == 5
    assert max(trainings.values()) == 2


def test_reviews_fall_on_every_sunday_and_only_there():
    span = (plan.END - plan.PACE.start).days + 1
    dates = [plan.PACE.start + dt.timedelta(days=k) for k in range(span)]

    assert [plan.DATES[n] for n, day in OPEN if day.kind == plan.REVIEW] == [
        date for date in dates if date.weekday() == 6
    ]


def test_every_check_a_phase_asks_for_is_made():
    titles = " ".join(day.task for _, day in OPEN if day.kind == plan.REVIEW)

    assert all(check.focus in titles for items in REVIEW_CHECKS.values() for check in items)


@pytest.mark.parametrize(
    ("key", "number"),
    [
        ("deploy", 34),
        ("capacity-decision", 155),
        ("aws-account", 157),
        ("release-0.4.0", 220),
        ("release-1.0.0", 318),
    ],
)
def test_an_open_issue_keeps_its_number_when_the_plan_grows(key, number):
    assert plan.day_number(key) == number


def test_the_first_days_keep_their_dates():
    assert plan.DATES[1] == plan.START
    assert plan.DATES[33] == dt.date(2027, 1, 4)


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_task_depends_only_on_earlier_ones(number, day):
    needs = parse_deps(day.dep)

    # A task that joined the plan later has a high number, whatever its place in the work.
    assert all(dep < number or dep in ADDED for dep in needs)
    assert all(plan.DATES[dep] <= plan.DATES[number] for dep in needs if dep in plan.OPEN)


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_task_is_at_most_half_a_day(number, day):
    assert 0 < day.hours <= 4, number
    assert day.phase in plan.PHASES
    assert day.steps


def test_titles_are_unique():
    titles = [day.task for _, day in DAYS]

    assert len(set(titles)) == len(titles)


def test_no_windows_11_evaluation_ends_before_it_is_replaced():
    rebuilt = plan.DATES[plan.day_number("image-refresh-1")]

    assert rebuilt < dt.date(2027, 2, 26)
    assert rebuilt + dt.timedelta(days=90) > plan.END


# ── the catalog: the study text, then the lab, then the training ─────────────────────────


@pytest.mark.parametrize("family", FAMILIES[1:])
def test_a_family_is_studied_then_built_then_trained_on(family):
    text, lab, training = (
        plan.day_number(f"{family}-{part}") for part in ("text", "lab", "training")
    )

    assert text < lab < training
    assert plan.DATES[text] <= plan.DATES[lab] <= plan.DATES[training]
    assert text in parse_deps(plan.DAYS[lab - 1].dep)
    assert "study text" in plan.DAYS[training - 1].steps[0]


def test_every_study_text_opens_with_the_public_design():
    texts = [day for _, day in DAYS if day.task.startswith("Study text for")]

    assert len(texts) == len(FAMILIES) - 1  # AD-01's text was written before the plan had them
    assert all("briefing.md" in day.steps[0] for day in texts)


def test_no_lab_is_built_twice():
    labs = [key for key in plan.NUMBERS if key.endswith("-lab")]

    assert sorted(labs) == [f"{family}-lab" for family in FAMILIES[1:]]


# ── the specification ────────────────────────────────────────────────────────────────────


def test_every_criterion_of_the_specification_is_covered():
    wanted = set(CRITERION.findall(_specification()))

    assert wanted - {requirement.ref for requirement in coverage.REQUIREMENTS} == set()


def test_every_learning_objective_of_the_crte_has_a_family():
    objectives = [f"LO {n}" for n in range(1, 22)]
    practised = {requirement.ref: requirement.days for requirement in coverage.CRTE}

    assert [ref for ref in practised if ref != "LO bonus"] == objectives
    assert all(practised.values())


def test_every_section_of_the_specification_is_covered():
    wanted = {f"§{number}" for number in SECTION.findall(_specification())}

    assert wanted - {requirement.ref for requirement in coverage.REQUIREMENTS} == set()


def test_every_command_of_the_specification_is_covered():
    found = " / ".join(COMMAND.findall(_specification()))
    wanted = {f"adlab {name}" for name in found.split(" / ")}

    assert wanted - {requirement.ref for requirement in coverage.REQUIREMENTS} == set()


def test_every_open_day_answers_to_the_specification():
    covered = {n for requirement in coverage.REQUIREMENTS for n in requirement.numbers()}
    open_days = {n for n, day in DAYS if n > 33 and day.kind != plan.REVIEW}

    assert open_days - covered == set()


@pytest.mark.parametrize("requirement", coverage.REQUIREMENTS, ids=lambda r: r.ref)
def test_a_requirement_points_to_days_or_says_why_not(requirement):
    if requirement.days:
        assert all(1 <= number <= len(plan.DAYS) for number in requirement.numbers())
    else:
        assert requirement.note


def test_download_results_refer_to_listed_items():
    items = {row[0] for row in plan.DOWNLOADS}

    assert set(plan.DOWNLOAD_STATUS) <= items
    assert {status[0] for status in plan.DOWNLOAD_STATUS.values()} <= {"Yes", "No", "N/A"}
