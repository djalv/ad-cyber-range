"""The plan's invariants: the day count, the weekly rhythm, dependencies and the hour budget."""

import datetime as dt

import pytest

from tools.planning import plan
from tools.planning.issues import parse_deps

DAYS = list(enumerate(plan.DAYS, start=1))


def test_the_plan_has_81_days():
    assert len(plan.DAYS) == 81


def test_day_kinds_add_up():
    kinds = [day.kind for day in plan.DAYS]

    assert kinds.count(plan.BUILD) == 59
    assert kinds.count(plan.TRAINING) == 8
    assert kinds.count(plan.REVIEW) == 10
    assert kinds.count(plan.LIGHT) == 4


def test_reviews_fall_on_sundays():
    for number, day in DAYS:
        if day.kind == plan.REVIEW:
            assert (plan.START + dt.timedelta(days=number - 1)).weekday() == 6, number


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_day_depends_only_on_earlier_days(number, day):
    assert all(dep <= number for dep in parse_deps(day.dep))


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_day_fits_the_daily_budget(number, day):
    assert 0 < day.hours <= 4, number
    assert day.phase in plan.PHASES
    assert day.steps


def test_total_estimate():
    assert sum(day.hours for day in plan.DAYS) == 271


@pytest.mark.parametrize("family", [f"AD-{n:02}" for n in range(2, 9)])
def test_every_later_family_has_one_study_text_after_its_build(family):
    built = next(n for n, day in DAYS if day.task.startswith(family))
    texts = [day for _, day in DAYS if day.phase == plan.F11 and family in day.task]

    assert len(texts) == 1
    assert parse_deps(texts[0].dep) == [built]


def test_every_later_training_reads_the_study_text_first():
    trainings = [(n, day) for n, day in DAYS if day.kind == plan.TRAINING]

    # Day 28 trains on AD-01, whose text was written before the plan had this step.
    assert all("study text" in day.steps[0] for n, day in trainings if n != 28)


def test_download_results_refer_to_listed_items():
    items = {row[0] for row in plan.DOWNLOADS}

    assert set(plan.DOWNLOAD_STATUS) <= items
    assert {status[0] for status in plan.DOWNLOAD_STATUS.values()} <= {"Yes", "No", "N/A"}
