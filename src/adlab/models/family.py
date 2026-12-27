"""Pydantic models mirroring ``schemas/family.schema.json``: what a family's runs are made of.

The JSON Schema is the authoritative contract; the models add the cross-field invariants it
cannot express (for example, a declared segment that no VM uses).
"""

from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from adlab.models.scenario import MAX_VM_BUDGET, SCENARIO_ID_PATTERN

DOMAIN_CONTROLLER_ROLE = "dc"
HARDENED_VARIANT = "hardened"
# The inventory makes a group per role, beside Ansible's own and the ones per OS family.
RESERVED_GROUPS = frozenset({"all", "ungrouped", "windows", "linux"})
MAX_CPU = 4  # the reference host has four threads (ADR-0019)
MIN_MEMORY_GB = 0.5
MEMORY_STEP_GB = 0.25  # the Terraform vm module takes RAM in steps of 256 MiB

# At most 15 characters: Windows cuts a longer NetBIOS name.
HostName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{0,13}[a-z0-9]$")]


class Segment(str, Enum):
    """Lab segments; their addresses are ADR-0020's."""

    client = "LAB-CLIENT"
    server = "LAB-SERVER"
    identity = "LAB-IDENTITY"
    dmz = "LAB-DMZ"
    telemetry = "LAB-TELEMETRY"


class ImageTemplate(str, Enum):
    """Images a family may use; every one is a Windows release built by Packer."""

    ws2022_core = "ws2022-core"
    win11_ent = "win11-ent"


class FamilyVm(BaseModel):
    """One machine of a family."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: str = Field(pattern=r"^[a-z][a-z0-9_]{0,30}$")
    template: ImageTemplate
    segment: Segment
    cpu: int = Field(ge=1, le=MAX_CPU)
    memory_gb: float = Field(ge=MIN_MEMORY_GB, multiple_of=MEMORY_STEP_GB)
    disk_gb: int = Field(ge=1)

    @field_validator("role")
    @classmethod
    def _role_is_a_new_group(cls, role: str) -> str:
        if role in RESERVED_GROUPS:
            msg = f"{role} is an inventory group already"
            raise ValueError(msg)
        return role


class FamilyDefinition(BaseModel):
    """The whole ``family.yaml`` document; the catalog's entry is :class:`~adlab.models.Family`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = Field(ge=1, le=1)
    family: str = Field(pattern=SCENARIO_ID_PATTERN)
    codename: str = Field(min_length=1)
    theme: str = Field(min_length=1)
    vms: dict[HostName, FamilyVm] = Field(min_length=1, max_length=MAX_VM_BUDGET)
    segments: tuple[Segment, ...] = Field(min_length=1)
    phases: tuple[str, ...] = Field(min_length=1)
    variants: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _segments_match_vms(self) -> FamilyDefinition:
        # The gateway opens a run's segments: one that no VM uses would be opened for nothing.
        mismatch = set(self.segments) ^ {vm.segment for vm in self.vms.values()}
        if mismatch:
            names = ", ".join(sorted(segment.value for segment in mismatch))
            msg = f"segments must be exactly the ones the VMs use; check {names}"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _has_domain_controller(self) -> FamilyDefinition:
        if all(vm.role != DOMAIN_CONTROLLER_ROLE for vm in self.vms.values()):
            msg = f"a family needs a domain controller (role {DOMAIN_CONTROLLER_ROLE})"
            raise ValueError(msg)
        return self

    @model_validator(mode="after")
    def _has_hardened_variant(self) -> FamilyDefinition:
        # The default of every scenario role: a bare checkout configures the safe lab (ADR-0025).
        if HARDENED_VARIANT not in self.variants:
            msg = f"variants must include {HARDENED_VARIANT}"
            raise ValueError(msg)
        return self
