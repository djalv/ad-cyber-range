"""What somebody decides with: what fits, whether an installation is described right, and a plan."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from adlab.models.capabilities import Machine
from adlab.models.diagnostic import Diagnostic, Evidence, RunId, ShortText
from adlab.models.scenario import SCENARIO_ID_PATTERN

MAX_ERRORS = 50
MAX_BRIEFING = 40_000  # characters

FamilyId = Annotated[str, StringConstraints(pattern=SCENARIO_ID_PATTERN)]
PlanId = Annotated[str, StringConstraints(pattern=r"^ad-(0[1-9]|[123][0-9]|4[0-2])-[0-9a-f]{12}$")]


class Profile(BaseModel):
    """A family at the size it was tested with, against the memory a run may take.

    Attributes:
        memory_mb: What its machines take. There is no smaller size of it.
        fits: ``None`` when nobody can tell.
        missing_mb: The memory that is missing; 0 if it fits, or if nobody can tell.
        note: Why it does not fit, or why nobody can tell; sanitized.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    family: FamilyId
    codename: ShortText
    memory_mb: int
    disk_gb: int
    fits: bool | None
    missing_mb: int
    note: Evidence = ""


Limit = Literal["free memory", "installation file"]


class Recommendation(BaseModel):
    """Which families can be deployed.

    Attributes:
        available_mb: What a run may take; ``None`` when nobody can tell.
        limited_by: Which of the two said so, because the least counts: the memory that is free,
            or what the installation file gives to a run.
        recommended: The first one of the catalog that fits; empty if none does.
        profiles: Every family whose lab is built, in the catalog's order.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    available_mb: int | None
    limited_by: Limit | None = None
    recommended: FamilyId | None
    profiles: tuple[Profile, ...]


class ConfigurationCheck(BaseModel):
    """Whether an installation file with this content would be taken.

    Attributes:
        errors: What is wrong, without quoting any value.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    valid: bool
    errors: tuple[Evidence, ...] = Field(max_length=MAX_ERRORS)


class Cost(BaseModel):
    """What a run takes while it exists.

    Attributes:
        disk_gb: The size of its disks; they start almost empty and grow.
        minutes: How long it takes to be ready, about.
        cloud_usd: What a provider charges for it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    memory_mb: int
    disk_gb: int
    minutes: int
    cloud_usd: int


class Plan(BaseModel):
    """What deploying a family would do. Nothing was done, and nothing is approved by it.

    Attributes:
        plan_id: It follows everything that would be built and the installation it would be built
            on, and not what the host answers at the moment.
        run_id: The identifier the run would have.
        ready: Whether nothing is against it now.
        blockers: What is against it now, each with its cause.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    plan_id: PlanId
    family: FamilyId
    revision: int
    run_id: RunId
    machines: tuple[Machine, ...]
    changes: tuple[Evidence, ...]
    cost: Cost
    risks: tuple[ShortText, ...]
    ready: bool
    blockers: tuple[Diagnostic, ...]


class Briefing(BaseModel):
    """The contract of a run, as its student got it, with pseudonyms for the addresses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: RunId
    text: str = Field(max_length=MAX_BRIEFING)
