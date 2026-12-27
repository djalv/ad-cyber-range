"""What a plan day is, and how a list of tasks becomes numbered days.

The open part of the plan is a list of ``Task`` objects in the order they are done. A task names
what it needs by key, never by number: ``schedule`` numbers the days, puts a review on every
Sunday and turns the keys into day numbers. Adding a task to the plan is adding it to the list.
"""

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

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
ROUTINE = "Routine (review/light)"
PHASES = [
    *(F0, F1, F2, F3, F4, F5, F6, F7, F8, F9, F10),
    *(F11, F12, F13, F14, F15, F16, F17, F18, F19, F20, F21),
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


def is_sunday(number: int) -> bool:
    """Whether a plan day falls on a Sunday, the review day.

    Args:
        number: Plan day number (1-based).

    Returns:
        True on Sundays.
    """
    return (START + dt.timedelta(days=number - 1)).weekday() == SUNDAY


def review(week: int, check: ReviewCheck, dep: str) -> Day:
    """A Sunday review day that closes a plan week.

    Args:
        week: The week number.
        check: The review's extra topic and steps.
        dep: The days the review closes, e.g. ``"5–10"``.

    Returns:
        The review day.
    """
    return Day(
        phase=ROUTINE,
        milestone="—",
        kind=REVIEW,
        task=f"Weekly review {week} + {check.focus}",
        steps=[
            "Update Status and Actual (h) on the project board; `make plan PROGRESS=1` mirrors them in the workbook.",
            "Catch up on late tasks (containment work first).",
            *check.steps,
            "Back up the OPNsense XML and the secret store (encrypted, outside the repo).",
            "Update CHANGELOG (Unreleased) and the GitHub Project board.",
        ],
        done="Week closed: workbook updated, backups taken, CI green on main.",
        hours=2.5,
        dep=dep,
        risks="Use Sunday to catch up before the new week starts.",
    )


def _numbers_of(task: Task, numbers: Mapping[str, int]) -> str:
    wanted = set()
    for need in task.needs:
        if isinstance(need, str) and need not in numbers:
            raise ValueError(f"{task.key!r} needs {need!r}, which no earlier task has as its key")
        wanted.add(numbers[need] if isinstance(need, str) else need)
    return ", ".join(str(number) for number in sorted(wanted)) or "—"


def schedule(
    tasks: Iterable[Task],
    first: int,
    checks: Mapping[str, Sequence[ReviewCheck]] | None = None,
) -> tuple[list[Day], dict[str, int]]:
    """Number the tasks from ``first`` on, with a review on every Sunday.

    A review takes the next unused check of the phase it closes, and an operations check when that
    phase has none left.

    Args:
        tasks: The tasks, in the order they are done.
        first: The first task's day number.
        checks: Phase → its reviews' topics, in order.

    Returns:
        The days, and each task's day number by key.

    Raises:
        ValueError: When a key repeats, or a task needs one that comes later.
    """
    own = {phase: iter(items) for phase, items in (checks or {}).items()}
    rotation = 0
    days: list[Day] = []
    numbers: dict[str, int] = {}
    last_review = first - 2  # the first review also closes the day before the list
    for task in tasks:
        if task.key in numbers:
            raise ValueError(f"{task.key!r} is used twice")
        number = first + len(days)
        if is_sunday(number):
            check = next(own.get(days[-1].phase, iter(())), None) if days else None
            if check is None:
                check = OPERATIONS_CHECKS[rotation % len(OPERATIONS_CHECKS)]
                rotation += 1
            days.append(review(number // 7 + 1, check, f"{last_review + 1}–{number - 1}"))
            last_review = number
            number += 1
        dep = _numbers_of(task, numbers)
        numbers[task.key] = number
        days.append(
            Day(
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
        )
    return days, numbers
