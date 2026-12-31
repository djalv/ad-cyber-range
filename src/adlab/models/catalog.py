"""Contract of ``scenarios/catalog.yaml``: the index of the 42 scenario families."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from adlab.models.scenario import MAX_VM_BUDGET, SCENARIO_ID_PATTERN, TrainingLevel


class FamilyStatus(str, Enum):
    """Publication status of a family (spec §10.2)."""

    planned = "planned"
    experimental = "experimental"
    validated = "validated"
    awaiting_regression = "awaiting regression"
    retired = "retired"


class Family(BaseModel):
    """One scenario family as listed in the catalog."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=SCENARIO_ID_PATTERN)
    codename: str = Field(min_length=1)
    level: TrainingLevel
    vms: int = Field(
        ge=1, le=MAX_VM_BUDGET, description="Exercise VMs; excludes controller and attacker."
    )
    theme: str = Field(min_length=1)
    status: FamilyStatus = FamilyStatus.planned


class Catalog(BaseModel):
    """The whole catalog document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: int = Field(ge=1)
    families: tuple[Family, ...]
