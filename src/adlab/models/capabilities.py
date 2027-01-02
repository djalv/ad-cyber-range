"""What the platform can do here: its families, and what each one needs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from adlab.models.catalog import Family
from adlab.models.diagnostic import Evidence
from adlab.models.scenario import SCENARIO_ID_PATTERN


class ListedFamily(Family):
    """A family of the catalog, and whether it fits this installation.

    Attributes:
        fits: ``None`` when nobody can tell.
        note: Why it does not, or why nobody can tell; sanitized.
    """

    fits: bool | None
    note: Evidence = ""


class Capabilities(BaseModel):
    """What this installation supports.

    Attributes:
        version: The version of adlab.
        families: The whole catalog, in its order.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    families: tuple[ListedFamily, ...]


class Machine(BaseModel):
    """What one machine of a family takes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: str
    image: str
    cores: int
    memory_mb: int
    disk_gb: int


class Requirements(BaseModel):
    """What a family needs, and whether this installation has it.

    Attributes:
        memory_mb: What all its machines take together.
        fits: ``None`` when nobody can tell.
        note: Why it does not, or why nobody can tell; sanitized.
        proxmox: The release of Proxmox VE the lab was tested on.
        tools: The version each tool of the controller was tested with; empty if any will do.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    family: str = Field(pattern=SCENARIO_ID_PATTERN)
    machines: tuple[Machine, ...]
    memory_mb: int
    fits: bool | None
    note: Evidence = ""
    proxmox: str
    tools: dict[str, str]
