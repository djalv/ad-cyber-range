"""A family's engagement contract (``engagement.yaml``, ADR-0021)."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from adlab.models.scenario import SCENARIO_ID_PATTERN

Text = Annotated[str, Field(min_length=1)]


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Client(_Section):
    """The fictitious client, and why it asks for the assessment."""

    name: Text
    contact: Text
    context: Text


class Question(_Section):
    """Something the client wants to know; a report answers it by its id."""

    id: str = Field(pattern=r"^Q[1-9]$")
    text: Text


class Targets(_Section):
    """What may be touched, by the names the family's definition uses."""

    networks: frozenset[str]
    hosts: frozenset[str]


class EngagementScope(_Section):
    """What may be touched, and what may not."""

    in_scope: Targets
    out_of_scope: tuple[Text, ...] = Field(min_length=1)


class EngagementWindow(_Section):
    """How long the student has, from the first time their access opens."""

    duration_minutes: int = Field(gt=0)

    @property
    def duration(self) -> timedelta:
        """The same, to add to a time."""
        return timedelta(minutes=self.duration_minutes)


class Guidance(_Section):
    """What the Guided mode adds: what the exercise is about, and what to read."""

    theme: Text
    references: tuple[Text, ...] = Field(min_length=1)


class EvidenceTerms(_Section):
    """How long the client lets the contract, the report and the facts be kept."""

    retention_days: int = Field(gt=0, le=365)


class BlindTerms(_Section):
    """What the client says instead in the modes that hide the family: nothing names its theme."""

    client: Client
    questions: tuple[Question, ...]


class Engagement(_Section):
    """The whole contract, as the family publishes it."""

    schema_version: Literal[1]
    family: str = Field(pattern=SCENARIO_ID_PATTERN)
    client: Client
    questions: tuple[Question, ...]
    guidance: Guidance
    blind: BlindTerms | None = None
    scope: EngagementScope
    access: tuple[Text, ...] = Field(min_length=1)
    window: EngagementWindow
    prohibited: tuple[Text, ...] = Field(min_length=1)
    authentication: tuple[Text, ...] = Field(min_length=1)
    stop_conditions: tuple[Text, ...] = Field(min_length=1)
    evidence: EvidenceTerms
