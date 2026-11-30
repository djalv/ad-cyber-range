"""The plan's invariants: the day count, the weekly rhythm, dependencies and the hour budget."""

import datetime as dt

import pytest

from tools.planning import plan
from tools.planning.issues import parse_deps

DAYS = list(enumerate(plan.DAYS, start=1))


def test_the_plan_has_74_days():
    assert len(plan.DAYS) == 74


def test_day_kinds_add_up():
    kinds = [day.kind for day in plan.DAYS]

    assert kinds.count(plan.BUILD) == 52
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
    assert sum(day.hours for day in plan.DAYS) == 257


def test_download_results_refer_to_listed_items():
    items = {row[0] for row in plan.DOWNLOADS}

    assert set(plan.DOWNLOAD_STATUS) <= items
    assert {status[0] for status in plan.DOWNLOAD_STATUS.values()} <= {"Yes", "No", "N/A"}
