"""What a plan day is, and how a list of tasks becomes numbered days.

The open part of the plan is a list of ``Task`` objects in the order they are done. A task names
what it needs by key, never by number: ``schedule`` numbers the days, puts a review on every
Sunday and turns the keys into day numbers. Adding a task to the plan is adding it to the list, and
to the tasks numbered last, so that the open issues keep their numbers.
"""

import datetime as dt
from collections.abc import Container, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import islice

START = dt.date(2026, 12, 3)

F0 = "F0 · Preparation"
F1 = "F1 · Infrastructure and containment"
F2 = "F2 · Images (Packer)"
F3 = "F3 · Terraform + Ansible"
F4 = "F4 · First scenario + Training 0"
F5 = "F5 · Scenario engine"
F6 = "F6 · Gates and access"
F7 = "F7 · Automated MVP"
F8 = "F8 · Installer and first release"
F9 = "F9 · Engagement + AI review"
F10 = "F10 · Fundamental catalog"
F11 = "F11 · Second node"
F12 = "F12 · AI assistant (MCP)"
F13 = "F13 · Multi-target engine"
F14 = "F14 · Intermediate catalog"
F15 = "F15 · AWS backend"
F16 = "F16 · Advanced catalog"
F17 = "F17 · Observability and Purple Team"
F18 = "F18 · Tailscale and Headscale"
F19 = "F19 · Specialist catalog"
F20 = "F20 · Concurrent runs and metrics"
F21 = "F21 · Stable release"
F22 = "F22 · CRTE track"
F23 = "F23 · Third node"
ROUTINE = "Routine (review/light)"
PHASES = [
    *(F0, F1, F2, F3, F4, F5, F6, F7, F8, F9, F10),
    *(F11, F12, F13, F14, F15, F16, F17, F18, F19, F20, F21, F22, F23),
    ROUTINE,
]

BUILD, TRAINING, REVIEW, LIGHT = "Build", "Training", "Review", "Light"
SUNDAY = 6


@dataclass(frozen=True)
class Day:
    """One day of the plan: a single task with its steps and acceptance criterion.

    Attributes:
        phase: One of ``PHASES``.
        milestone: Milestone code (``M0``, ``M1``, ...) or ``"—"`` for routine days.
        kind: ``BUILD``, ``TRAINING``, ``REVIEW`` or ``LIGHT``.
        task: One-line title; issue titles are ``Dnn · <task>``.
        steps: The day's checklist, in order.
        done: What must be true for the day to count as done.
        hours: Estimated effort.
        dep: Days this one depends on, e.g. ``"1, 4"`` or ``"5–10"`` (``"—"`` for none).
        risks: Pitfalls and tips.
        areas: Area labels of the day's issue.
    """

    phase: str
    milestone: str
    kind: str
    task: str
    steps: list[str]
    done: str
    hours: float
    dep: str
    risks: str
    areas: tuple[str, ...] = ()


@dataclass(frozen=True)
class Task:
    """A day that has no number yet.

    Attributes:
        key: The name other tasks and the coverage table use, e.g. ``"deploy"``.
        phase: One of ``PHASES``.
        milestone: Milestone code.
        kind: ``BUILD`` or ``TRAINING``.
        task: One-line title.
        steps: The day's checklist, in order.
        done: What must be true for the day to count as done.
        hours: Estimated effort.
        needs: The keys (or numbers, for the days before the list) this task depends on.
        risks: Pitfalls and tips.
        areas: Area labels of the day's issue.
    """

    key: str
    phase: str
    milestone: str
    kind: str
    task: str
    steps: list[str]
    done: str
    hours: float
    needs: tuple[str | int, ...]
    risks: str = "—"
    areas: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReviewCheck:
    """What a Sunday review looks at besides closing the week.

    Attributes:
        focus: The review's extra topic, for its title.
        steps: Steps added between the catch-up and the backups.
    """

    focus: str
    steps: tuple[str, ...]


# The daily operation of the platform (specification §7.2), rotated over the weeks that have no
# check of their own.
OPERATIONS_CHECKS = [
    ReviewCheck(
        "orphans and storage",
        (
            "Compare what the platform's record says with what exists on every target: VMs, disks, firewall objects, peers. Anything left over gets an issue, never a delete by name.",
            "Free space per pool (20% stays free), thin-pool metadata, failed jobs and host errors since the last review.",
        ),
    ),
    ReviewCheck(
        "restore test",
        (
            "Restore the newest backup of the secret store and of the gateway's configuration into a scratch location and compare them with the live ones: a backup nobody restored is not a backup.",
            "Copy the encrypted backups off the host.",
        ),
    ),
    ReviewCheck(
        "credentials",
        (
            "List every automation identity (Proxmox tokens, gateway API, cloud, assistant) with its scope and last use; rotate the oldest and remove what nothing uses.",
            "Search logs, run records and issues for secrets.",
        ),
    ),
    ReviewCheck(
        "templates and dependencies",
        (
            "Days left on every image's evaluation license; schedule a rebuild when fewer than 21 remain.",
            "Merge or close the open dependency updates; confirm the pinned versions against docs/support-matrix.md.",
        ),
    ),
    ReviewCheck(
        "issues and documentation",
        (
            "Triage the friction and bug issues the trainings opened: fix, schedule or close each one.",
            "Follow one guide from docs/guides/ as written, and fix what no longer matches.",
        ),
    ),
]


@dataclass(frozen=True)
class Pace:
    """How much work goes into a calendar day.

    Attributes:
        start: The first day of work at this pace.
        tasks: Most tasks in a day.
        trainings: How many of them may be trainings, whose windows last hours by the clock.
        holidays: Days off besides Sundays, which are for the weekly review.
    """

    start: dt.date
    tasks: int
    trainings: int = 1
    holidays: tuple[dt.date, ...] = ()


def _numbers_of(task: Task, numbers: Mapping[str, int], earlier: Container[str]) -> str:
    wanted = set()
    for need in task.needs:
        if isinstance(need, str) and need not in earlier:
            raise ValueError(f"{task.key!r} needs {need!r}, which no earlier task has as its key")
        wanted.add(numbers[need] if isinstance(need, str) else need)
    return ", ".join(str(number) for number in sorted(wanted)) or "—"


def _is_review_number(number: int) -> bool:
    return (START + dt.timedelta(days=number - 1)).weekday() == SUNDAY


def schedule(
    tasks: Iterable[Task], first: int, added: Sequence[str] = ()
) -> tuple[list[Day], dict[str, int]]:
    """Number the tasks from ``first`` on, keeping a number for a review after every six.

    The numbers date from a plan of one task a day, when every seventh fell on a Sunday. They are
    names now: a change of pace moves the dates (``calendar``) and never the numbers. A review's
    number stays empty until ``hold_reviews`` gives it a Sunday.

    A task that joins the plan after its issues exist takes a number after the last one, wherever
    its place in the work is, so that no issue changes its name.

    Args:
        tasks: The tasks, in the order they are done.
        first: The first task's number.
        added: The keys of the tasks that are numbered after all the others, in this order: the
            keys of a later addition go at the end.

    Returns:
        The days by number, and each task's number by key, in the order the tasks are done.

    Raises:
        ValueError: When a key repeats, or a task needs one that comes later.
    """
    work = list(tasks)
    additions = {key: place for place, key in enumerate(added, start=1)}
    numbers: dict[str, int] = {}
    named: list[Task | None] = []  # by number; None is a number kept for a review
    for task in sorted(work, key=lambda task: additions.get(task.key, 0)):
        if task.key in numbers:
            raise ValueError(f"{task.key!r} is used twice")
        if _is_review_number(first + len(named)):
            named.append(None)
        numbers[task.key] = first + len(named)
        named.append(task)
    needs: dict[str, str] = {}
    for task in work:
        needs[task.key] = _numbers_of(task, numbers, needs)
    days = [
        _day(task, needs[task.key])
        if task
        else Day(ROUTINE, "—", LIGHT, "No review", [], "—", 0, "—", "—")
        for task in named
    ]
    return days, {task.key: numbers[task.key] for task in work}


def _day(task: Task, dep: str) -> Day:
    return Day(
        phase=task.phase,
        milestone=task.milestone,
        kind=task.kind,
        task=task.task,
        steps=task.steps,
        done=task.done,
        hours=task.hours,
        dep=dep,
        risks=task.risks,
        areas=task.areas,
    )


def parse_deps(dep: str) -> list[int]:
    """The numbers named by a "Depends on" cell such as ``"5–10, 3"``.

    Args:
        dep: Comma-separated numbers and ranges, or ``"—"`` for none.

    Returns:
        Numbers, in order.
    """
    numbers: list[int] = []
    for part in (piece.strip() for piece in dep.split(",")):
        if "–" in part:
            start, end = part.split("–")
            numbers += range(int(start), int(end) + 1)
        elif part.isdigit():
            numbers.append(int(part))
    return numbers


def _tasks_for(waiting: Sequence[int], days: Sequence[Day], pace: Pace) -> list[int]:
    """The first waiting tasks whose needs are met, up to a day's worth."""
    chosen: list[int] = []
    blocked = set(waiting)
    trainings = 0
    for number in waiting:
        day = days[number - 1]
        if len(chosen) == pace.tasks:
            break
        if day.kind == TRAINING and trainings == pace.trainings:
            continue
        if blocked.intersection(parse_deps(day.dep)):
            continue
        chosen.append(number)
        blocked.discard(number)
        trainings += day.kind == TRAINING
    return chosen


def calendar(days: Sequence[Day], numbers: Iterable[int], pace: Pace) -> dict[int, dt.date]:
    """Give the open tasks their dates at a pace, and every Sunday the next review's number.

    Tasks keep their order, but one that waits (for a training slot, or for what it needs) does not
    hold back the ones after it.

    Args:
        days: The whole plan, from number 1.
        numbers: The numbers still to be done; what the others give is taken as ready.
        pace: The pace.

    Returns:
        Number → date. Review numbers no Sunday needed are left out.
    """
    waiting = [number for number in numbers if days[number - 1].kind != LIGHT]
    reviews = (number for number in numbers if days[number - 1].kind == LIGHT)
    dates: dict[int, dt.date] = {}
    today = pace.start
    while waiting:
        if today.weekday() == SUNDAY:
            dates |= dict.fromkeys(islice(reviews, 1), today)
        elif today not in pace.holidays:
            chosen = _tasks_for(waiting, days, pace)
            dates |= dict.fromkeys(chosen, today)
            waiting = [number for number in waiting if number not in dates]
        today += dt.timedelta(days=1)
    return dates


def review(week: int, checks: Sequence[ReviewCheck], dep: str) -> Day:
    """A Sunday review day that closes a week.

    Args:
        week: The review's number, for its title.
        checks: The review's extra topics and their steps.
        dep: The numbers the review closes, e.g. ``"5–10"``.

    Returns:
        The review day.
    """
    return Day(
        phase=ROUTINE,
        milestone="—",
        kind=REVIEW,
        task=f"Weekly review {week} + {', '.join(check.focus for check in checks)}",
        steps=[
            "Update Status and Actual (h) on the project board; `make plan PROGRESS=1` mirrors them in the workbook.",
            "Catch up on late tasks (containment work first).",
            *(step for check in checks for step in check.steps),
            "Back up the OPNsense XML and the secret store (encrypted, outside the repo).",
            "Update CHANGELOG (Unreleased) and the GitHub Project board.",
        ],
        done="Week closed: workbook updated, backups taken, CI green on main.",
        hours=2 + 0.5 * len(checks),
        dep=dep,
        risks="Use Sunday to catch up before the new week starts.",
    )


def hold_reviews(
    days: Sequence[Day],
    dates: Mapping[int, dt.date],
    checks: Mapping[str, Sequence[ReviewCheck]],
    week: int,
) -> list[Day]:
    """Fill in the reviews that have a Sunday.

    Each one takes the checks of the phases whose last build came since the review before it, and
    the next of the rotating operations checks.

    Args:
        days: The whole plan, from number 1.
        dates: The dates ``calendar`` gave.
        checks: Phase → its reviews' topics.
        week: The first review's number in its title.

    Returns:
        The plan with those reviews in place.
    """
    built: dict[str, dt.date] = {}
    for number, date in dates.items():
        day = days[number - 1]
        if day.kind == BUILD:
            built[day.phase] = max(date, built.get(day.phase, date))
    due = {phase: items for phase, items in checks.items() if phase in built}
    held = list(days)
    sundays = sorted((date, n) for n, date in dates.items() if days[n - 1].kind == LIGHT)
    for k, (sunday, number) in enumerate(sundays):
        last = k == len(sundays) - 1  # a phase that ends after it is checked while it is open
        finished = [phase for phase in due if last or built[phase] < sunday]
        topics = [check for phase in finished for check in due.pop(phase)]
        topics.append(OPERATIONS_CHECKS[k % len(OPERATIONS_CHECKS)])
        held[number - 1] = replace(
            review(week + k, topics, "—"),
            risks="If the week closed far from the pace, change `PACE` in `tools/planning/plan.py`: the dates follow and the numbers stay.",
        )
    return held
