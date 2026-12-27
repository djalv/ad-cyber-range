"""The plan's invariants: the weekly rhythm, the order of the work and the covered specification."""

import datetime as dt
import re
from pathlib import Path

import pytest
import yaml

from tools.planning import coverage, plan
from tools.planning.issues import parse_deps
from tools.planning.model import BUILD, F5, ReviewCheck, Task, is_sunday, schedule

ROOT = Path(__file__).parents[2]
DAYS = list(enumerate(plan.DAYS, start=1))
FAMILIES = [
    family["id"]
    for family in yaml.safe_load((ROOT / "scenarios/catalog.yaml").read_text())["families"]
]
# The acceptance criteria and gates the specification numbers, e.g. "N-02" or "G2a".
CRITERION = re.compile(r"\b(?:R0\d|G[0-6][a-f]?|(?:I|N|C|AI|EG|RV)-0\d)\b")
SECTION = re.compile(r'h2\("(\d+\.\d+) ')
COMMAND = re.compile(r"adlab ([a-z]+(?: / [a-z]+)*)")


def _task(key, *needs):
    return Task(
        key=key,
        phase=F5,
        milestone="M1",
        kind=BUILD,
        task=f"Task {key}",
        steps=["One step."],
        done="Done.",
        hours=1,
        needs=needs,
    )


def _specification():
    return "\n".join(path.read_text() for path in sorted((ROOT / "tools/spec").glob("part*.py")))


# ── the scheduler ────────────────────────────────────────────────────────────────────────


def test_schedule_puts_a_review_on_every_sunday():
    days, numbers = schedule([_task(k) for k in "abcdefgh"], first=34)

    assert [day.kind == plan.REVIEW for day in days] == [False] * 5 + [True] + [False] * 3
    assert numbers["e"] == 38
    assert numbers["f"] == 40


def test_schedule_turns_needs_into_day_numbers():
    days, _ = schedule([_task("a"), _task("b", 5, "a")], first=34)

    assert days[1].dep == "5, 34"


def test_schedule_refuses_a_need_that_comes_later():
    with pytest.raises(ValueError, match="'a' needs 'b'"):
        schedule([_task("a", "b"), _task("b")], first=34)


def test_schedule_refuses_a_repeated_key():
    with pytest.raises(ValueError, match="'a' is used twice"):
        schedule([_task("a"), _task("a")], first=34)


def test_a_review_takes_the_next_check_of_the_phase_it_closes():
    checks = {F5: [ReviewCheck("leak check", ("Search the logs.",))]}

    days, _ = schedule([_task(k) for k in "abcdef"], first=34, checks=checks)

    assert days[5].task == "Weekly review 6 + leak check"
    assert "Search the logs." in days[5].steps
    assert parse_deps(days[5].dep) == [33, 34, 35, 36, 37, 38]


# ── the weekly rhythm and the daily budget ───────────────────────────────────────────────


def test_reviews_fall_on_every_sunday_and_only_there():
    sundays = [number for number, _ in DAYS if is_sunday(number)]

    assert [number for number, day in DAYS if day.kind == plan.REVIEW] == sundays


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_day_depends_only_on_earlier_days(number, day):
    assert all(dep < number for dep in parse_deps(day.dep))


@pytest.mark.parametrize(("number", "day"), DAYS, ids=[f"D{n:02d}" for n, _ in DAYS])
def test_a_day_fits_the_daily_budget(number, day):
    assert 0 < day.hours <= 4, number
    assert day.phase in plan.PHASES
    assert day.steps


def test_titles_are_unique():
    titles = [day.task for day in plan.DAYS]

    assert len(set(titles)) == len(titles)


def test_the_windows_11_image_is_rebuilt_before_its_evaluation_ends():
    rebuilt = plan.START + dt.timedelta(days=plan.day_number("image-refresh-1") - 1)

    assert rebuilt < dt.date(2027, 2, 26)


# ── the catalog: the study text, then the lab, then the training ─────────────────────────


@pytest.mark.parametrize("family", FAMILIES[1:])
def test_a_family_is_studied_then_built_then_trained_on(family):
    text, lab, training = (
        plan.day_number(f"{family}-{part}") for part in ("text", "lab", "training")
    )

    assert text < lab < training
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
