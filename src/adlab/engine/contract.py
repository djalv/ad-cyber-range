"""One run's engagement contract, made from its family's (ADR-0021, ADR-0045)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from adlab.engine.render import templates
from adlab.scoring import CRITERIA, RUBRIC

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import date, datetime
    from ipaddress import IPv4Address, IPv4Network

    from adlab.engine.disclosure import Disclosure
    from adlab.models import Engagement

CONTRACT_TEMPLATE = "engagement.md.j2"
REMEDIATION_WINDOW = timedelta(minutes=45)  # for the fix, in every family


@dataclass(frozen=True)
class RunScope:
    """The machines and the networks of a run, by name."""

    hosts: Mapping[str, IPv4Address]
    networks: Mapping[str, IPv4Network]


def render_contract(
    terms: Engagement, run_id: str, scope: RunScope, closes_at: datetime, disclosure: Disclosure
) -> str:
    """Render what the client agrees with the student: the briefing of the run.

    Args:
        terms: The family's contract.
        run_id: The run's public identifier.
        scope: What the student may touch.
        closes_at: When the window closes, in UTC.
        disclosure: What the run's mode tells.

    Returns:
        The contract, in Markdown. It holds no secret.

    Raises:
        ValueError: If the family has no words for a mode that hides it.
    """
    said = terms if disclosure.names_family else terms.blind
    if said is None:
        msg = f"{terms.family} has no contract for the modes that hide it"
        raise ValueError(msg)
    return templates.get_template(CONTRACT_TEMPLATE).render(
        client=said.client,
        questions=said.questions,
        terms=terms,
        run_id=run_id,
        scope=scope,
        closes_at=f"{closes_at:%Y-%m-%d %H:%M}",
        guidance=terms.guidance if disclosure.gives_theme else None,
        report_hours=disclosure.report_due and disclosure.report_due // timedelta(hours=1),
        rubric=_describe_rubric(disclosure.comes_first),
        comes_first=[_name(dimension) for dimension in disclosure.comes_first],
        retained_until=find_retention_end(terms, closes_at),
    )


def find_retention_end(terms: Engagement, closes_at: datetime) -> date:
    """Find until when what outlives a run may be kept.

    Args:
        terms: The family's contract.
        closes_at: When the engagement's window closes, in UTC.

    Returns:
        The last day.
    """
    return (closes_at + timedelta(days=terms.evidence.retention_days)).date()


def _describe_rubric(comes_first: tuple[str, ...]) -> list[tuple[str, int, str]]:
    order = dict.fromkeys((*comes_first, *RUBRIC))
    return [(_name(dimension), RUBRIC[dimension], CRITERIA[dimension]) for dimension in order]


def _name(dimension: str) -> str:
    return dimension.replace("_", " ").capitalize()
