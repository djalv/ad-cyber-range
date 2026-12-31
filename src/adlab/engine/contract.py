"""One run's engagement contract, made from its family's (ADR-0021, ADR-0045)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from adlab.engine.render import templates

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime
    from ipaddress import IPv4Address, IPv4Network

    from adlab.models import Engagement

CONTRACT_TEMPLATE = "engagement.md.j2"
REMEDIATION_WINDOW = timedelta(minutes=45)  # for the fix, in every family


@dataclass(frozen=True)
class RunScope:
    """The machines and the networks of a run, by name."""

    hosts: Mapping[str, IPv4Address]
    networks: Mapping[str, IPv4Network]


def render_contract(
    terms: Engagement, run_id: str, scope: RunScope, closes_at: datetime, *, hides_family: bool
) -> str:
    """Render what the client agrees with the student.

    Args:
        terms: The family's contract.
        run_id: The run's public identifier.
        scope: What the student may touch.
        closes_at: When the window closes, in UTC.
        hides_family: Whether the run's mode keeps its theme from the student.

    Returns:
        The contract, in Markdown. It holds no secret.

    Raises:
        ValueError: If the family has no words for a mode that hides it.
    """
    said = terms.blind if hides_family else terms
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
    )
