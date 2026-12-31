"""What each training mode tells the student, and what it asks of them (spec §8.1, ADR-0049).

Every command and the contract read this table. A mode changes what is told and never the lab.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from types import MappingProxyType

from adlab.models import Mode


@dataclass(frozen=True)
class Disclosure:
    """What one mode tells, and what it asks.

    Attributes:
        names_family: Whether the commands and the contract may say which family it is. If not, its
            name, variant, seed, images, phases, logs and the reasons of its gates are left out,
            and what nobody chose is drawn.
        gives_theme: Whether the contract says what the exercise is about and what to read.
        report_due: How long after the engagement the report is taken. The first one is then the
            only one. ``None``: as long as the run exists, and the last one counts.
        comes_first: The dimensions of the rubric the contract asks to put first.
        waits_for: What the mode needs and is not built yet; no run starts in it until then.
    """

    names_family: bool = True
    gives_theme: bool = False
    report_due: timedelta | None = None
    comes_first: tuple[str, ...] = ()
    waits_for: str = ""


DISCLOSURES = MappingProxyType(
    {
        Mode.guided: Disclosure(gives_theme=True),
        Mode.standard: Disclosure(),
        Mode.blind: Disclosure(names_family=False),
        Mode.exam: Disclosure(names_family=False, report_due=timedelta(hours=24)),
        Mode.red_team: Disclosure(comes_first=("objectives", "operational_discipline")),
        Mode.purple_team: Disclosure(gives_theme=True, waits_for="the telemetry of AD-30"),
    }
)


def hides_family(mode: Mode) -> bool:
    """Tell whether a mode keeps the family from the student.

    Args:
        mode: The run's disclosure level.

    Returns:
        Whether nothing that is shown may say which family it is.
    """
    return not DISCLOSURES[mode].names_family
