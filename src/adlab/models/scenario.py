"""Pydantic models mirroring ``schemas/scenario.schema.json``.

The JSON Schema is the authoritative contract checked in CI and pre-commit. These models give
the Python side typed access and add cross-field invariants that a schema cannot express
cleanly (for example, a topology cannot have fewer domains than forests).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCENARIO_ID_PATTERN = r"^AD-(0[1-9]|[123][0-9]|4[0-2])$"
SCENARIO_ID_PREFIX = "AD-"
FAMILIES_PER_LEVEL = 8  # spec §6: four levels of eight families each, then the CRTE track

MAX_FORESTS = 4
MAX_DOMAINS = 8
MAX_VM_BUDGET = 16
MAX_SYNTHETIC_USERS = 5000


class Mode(str, Enum):
    """Disclosure level of a run; the topology is the same in every mode (spec §8.1)."""

    guided = "guided"
    standard = "standard"
    blind = "blind"
    exam = "exam"
    red_team = "red_team"
    purple_team = "purple_team"


class Placement(str, Enum):
    """Where the run's VMs are placed (spec §2.2)."""

    single = "single"
    distributed = "distributed"
    blue_green = "blue-green"


class TrainingLevel(str, Enum):
    """Curriculum level: AD-01 to AD-32 in blocks of eight, then the CRTE track (ADR-0038)."""

    fundamental = "fundamental"
    intermediate = "intermediate"
    advanced = "advanced"
    specialist = "specialist"
    crte = "crte"


# Ordered so that index (family_number - 1) // FAMILIES_PER_LEVEL yields the level; the families
# after the last block belong to the CRTE track.
LEVEL_ORDER = (
    TrainingLevel.fundamental,
    TrainingLevel.intermediate,
    TrainingLevel.advanced,
    TrainingLevel.specialist,
)


class ResetStrategy(str, Enum):
    """How a run returns to a known state (spec §4.1: recreate first, snapshots later)."""

    recreate = "recreate"
    snapshot = "snapshot"


class Egress(str, Enum):
    """Outbound policy of the run networks."""

    deny = "deny"
    allow = "allow"


class ManifestVisibility(str, Enum):
    """Who may read the instructor manifest."""

    private = "private"
    public = "public"


def level_of(scenario_id: str) -> TrainingLevel:
    """Return the training level of a family from its identifier.

    Args:
        scenario_id: A valid family identifier, ``AD-01`` through ``AD-42``.

    Returns:
        The level the family belongs to.
    """
    family_number = int(scenario_id.removeprefix(SCENARIO_ID_PREFIX))
    block = (family_number - 1) // FAMILIES_PER_LEVEL
    return LEVEL_ORDER[block] if block < len(LEVEL_ORDER) else TrainingLevel.crte


class Topology(BaseModel):
    """Shape of the run: forests, domains, VM budget and placement."""

    model_config = ConfigDict(extra="forbid")

    forests: int = Field(ge=1, le=MAX_FORESTS)
    domains: int = Field(ge=1, le=MAX_DOMAINS)
    vm_budget: int = Field(
        ge=1, le=MAX_VM_BUDGET, description="Exercise VMs only; excludes IaC and attacker."
    )
    placement: Placement = Placement.single

    @model_validator(mode="after")
    def _domains_fit_forests(self) -> Topology:
        # Every forest has at least one domain, so fewer domains than forests is impossible.
        if self.domains < self.forests:
            msg = "domains must be >= forests"
            raise ValueError(msg)
        return self


class Identity(BaseModel):
    """Synthetic identities created in the run."""

    model_config = ConfigDict(extra="forbid")

    user_count: int = Field(ge=1, le=MAX_SYNTHETIC_USERS)
    synthetic_only: bool = True

    @model_validator(mode="after")
    def _no_real_identities(self) -> Identity:
        # Real identities never enter a lab (spec §1.2); the flag exists to make that explicit.
        if not self.synthetic_only:
            msg = "synthetic_only must be true: real identities are never provisioned"
            raise ValueError(msg)
        return self


class Policy(BaseModel):
    """Network and lifecycle policy of the run."""

    model_config = ConfigDict(extra="forbid")

    network_profile: str = Field(min_length=1)
    reset_strategy: ResetStrategy = ResetStrategy.recreate
    egress: Egress = Egress.deny

    @model_validator(mode="after")
    def _egress_closed(self) -> Policy:
        # Containment is a release gate (ADR-0011): default-deny is the only accepted value here;
        # an exception would need its own reviewed contract, not a manifest flag.
        if self.egress is not Egress.deny:
            msg = "egress must be 'deny'; opening egress requires an explicit, reviewed exception"
            raise ValueError(msg)
        return self


class Assessment(BaseModel):
    """How the run is assessed."""

    model_config = ConfigDict(extra="forbid")

    profile: str = Field(min_length=1)
    instructor_manifest: ManifestVisibility = ManifestVisibility.private


class ScenarioManifest(BaseModel):
    """A compiled, reproducible description of one exercise instance."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    scenario: str = Field(pattern=SCENARIO_ID_PATTERN)
    revision: int = Field(ge=1)
    mode: Mode
    seed: int = Field(ge=0)
    topology: Topology
    identity: Identity
    policy: Policy
    assessment: Assessment

    @property
    def level(self) -> TrainingLevel:
        """Training level of the manifest's family."""
        return level_of(self.scenario)
