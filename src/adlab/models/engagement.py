"""The part of a family's engagement contract (``engagement.yaml``, ADR-0021) the engine acts on."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class EngagementWindow(BaseModel):
    """How long the student has, from the first time their access opens."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    duration_minutes: int = Field(gt=0)


class Engagement(BaseModel):
    """The contract; the rest of it is text for the student, which nothing here reads."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    window: EngagementWindow
