"""Pydantic models mirroring ``schemas/scenario.schema.json``.

The JSON Schema is the authoritative contract used by CI and pre-commit; these models
give the Python side type-safe access and extra cross-field invariants (e.g. a topology
that declares two domains must allow more than one controller).
"""

from __future__ import annotations

import re
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCENARIO_ID_RE = re.compile(r"^AD-(0[1-9]|[12][0-9]|3[0-2])$")


class Mode(str, Enum):
    """Disclosure level of the same topology (does not change the machines)."""

    guided = "guided"
    standard = "standard"
    blind = "blind"
    exam = "exam"
    red_team = "red_team"
    purple_team = "purple_team"


class Placement(str, Enum):
    single = "single"
    distributed = "distributed"
    blue_green = "blue-green"


class TrainingLevel(str, Enum):
    fundamental = "fundamental"
    intermediate = "intermediate"
    advanced = "advanced"
    specialist = "specialist"


class Topology(BaseModel):
    model_config = ConfigDict(extra="forbid")

    forests: int = Field(ge=1, le=4)
    domains: int = Field(ge=1, le=8)
    vm_budget: int = Field(
        ge=1, le=16, description="Upper bound of exercise VMs (excludes IaC/attacker)."
    )
    placement: Placement = Placement.single

    @model_validator(mode="after")
    def _domains_fit_forests(self) -> Topology:
        if self.domains < self.forests:
            raise ValueError("domains must be >= forests")
        return self


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_count: int = Field(ge=1, le=5000)
    synthetic_only: bool = True

    @model_validator(mode="after")
    def _no_real_identities(self) -> Identity:
        if not self.synthetic_only:
            raise ValueError("synthetic_only must be true: real identities are never provisioned")
        return self


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    network_profile: str = Field(min_length=1)
    reset_strategy: str = Field(default="recreate", pattern=r"^(recreate|snapshot)$")
    egress: str = Field(default="deny", pattern=r"^(deny|allow)$")

    @model_validator(mode="after")
    def _egress_closed(self) -> Policy:
        # Containment is a release gate: default-deny is the only accepted default.
        if self.egress != "deny":
            raise ValueError(
                "egress must be 'deny'; opening egress requires an explicit, reviewed exception"
            )
        return self


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: str = Field(min_length=1)
    instructor_manifest: str = Field(default="private", pattern=r"^(private|public)$")


class ScenarioManifest(BaseModel):
    """A compiled, reproducible description of one exercise instance."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    scenario: str
    revision: int = Field(ge=1)
    mode: Mode
    seed: int = Field(ge=0)
    topology: Topology
    identity: Identity
    policy: Policy
    assessment: Assessment

    @model_validator(mode="after")
    def _scenario_id_valid(self) -> ScenarioManifest:
        if not SCENARIO_ID_RE.match(self.scenario):
            raise ValueError(f"scenario id must match AD-01..AD-32, got {self.scenario!r}")
        return self

    @property
    def level(self) -> TrainingLevel:
        n = int(self.scenario.split("-")[1])
        if n <= 8:
            return TrainingLevel.fundamental
        if n <= 16:
            return TrainingLevel.intermediate
        if n <= 24:
            return TrainingLevel.advanced
        return TrainingLevel.specialist
