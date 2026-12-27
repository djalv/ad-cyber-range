"""The parts of ``installation.yaml`` the engine reads (``schemas/installation.schema.json``).

The JSON Schema is the whole contract. The other sections (security, credential references) get
their models with the adapters that use them.
"""

from __future__ import annotations

from ipaddress import IPv4Address  # pydantic needs it at run time
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from adlab.models.family import ImageTemplate

FIRST_TEMPLATE_ID = 9001
LAST_TEMPLATE_ID = 9099
TEMPLATE_ID_BLOCK = 10


def _release_template(vm_id: int) -> int:
    # The Terraform vm module's rule: x0 is a template's updated base, which runs never clone.
    in_range = FIRST_TEMPLATE_ID <= vm_id <= LAST_TEMPLATE_ID
    if not in_range or vm_id % TEMPLATE_ID_BLOCK == 0:
        msg = f"not a release template ({FIRST_TEMPLATE_ID}-{LAST_TEMPLATE_ID}, never x0)"
        raise ValueError(msg)
    return vm_id


ReleaseTemplate = Annotated[int, AfterValidator(_release_template)]


class Node(BaseModel):
    """A Proxmox node that runs scenario VMs.

    Attributes:
        name: The node's name in Proxmox.
        ram_gb: RAM the node's system sees, in GiB.
        reserved_gb: RAM scenarios never get, in GiB: Proxmox and the permanent guests.
        templates: VM ID of each image's release template on this node.
        probe_template: VM ID of the Linux probe's, which gate G2 clones.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    ram_gb: float = Field(gt=0)
    reserved_gb: float = Field(ge=0)
    templates: dict[ImageTemplate, ReleaseTemplate]
    probe_template: ReleaseTemplate


class Resources(BaseModel):
    """The nodes scenarios may use, in the order they are filled."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    nodes: tuple[Node, ...] = Field(min_length=1)


class ProtectedHost(BaseModel):
    """A machine outside the lab that no run may ever reach.

    Attributes:
        port: A TCP port it answers on.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=60)
    address: IPv4Address
    port: int = Field(ge=1, le=65535)


class Network(BaseModel):
    """What surrounds the lab."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    protected: tuple[ProtectedHost, ...] = Field(min_length=1)


class Installation(BaseModel):
    """One installation of the platform."""

    # The file holds credential references: an error must not quote what was pasted there.
    model_config = ConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)

    installation_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
    resources: Resources
    network: Network
