"""``installation.yaml``: what the platform runs on (``schemas/installation.schema.json``).

The JSON Schema is the public contract, which already names what is planned. The model is what this
version can do: a choice it does not support is refused, never accepted and then ignored.
"""

from __future__ import annotations

import re
from ipaddress import IPv4Address, IPv4Network  # pydantic needs the address at run time
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from adlab.models.family import ImageTemplate

FIRST_TEMPLATE_ID = 9001
LAST_TEMPLATE_ID = 9099
TEMPLATE_ID_BLOCK = 10
RUN_POOL = "10.29.0.0/16"  # ADR-0020: the third octet is the segment's VLAN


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


def _proxmox_endpoint(value: str) -> str:
    endpoint = value.rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d{1,5})?", endpoint):
        # Not quoted: a password or a token may have been pasted with it.
        msg = "must be https://HOST:PORT and nothing else"
        raise ValueError(msg)
    return endpoint.lower()


class Target(BaseModel):
    """The Proxmox host, or cluster, that runs the lab.

    Attributes:
        credentials_ref: Where its API token is kept; never the token.
        node: The node the installer talks about; it is one of ``resources.nodes``.
        storage: Where the templates and the disks of the runs live.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    endpoint: Annotated[str, AfterValidator(_proxmox_endpoint)]
    credentials_ref: str = Field(pattern=r"^secret://[a-z0-9/_-]+$")
    node: str
    storage: Literal["local-lvm"]


class Deployment(BaseModel):
    """Where the lab is built."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["proxmox"]
    topology: Literal["standalone"]
    targets: tuple[Target]


class StoragePolicy(BaseModel):
    """How runs share a thin storage, which damages every VM on it when it fills up (ADR-0033).

    Attributes:
        growth_gb: What to set aside for each VM's disk, in GiB: a linked clone starts empty.
        min_free_percent: What a run must leave free.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    growth_gb: int = Field(default=9, ge=1)
    min_free_percent: int = Field(default=20, ge=10, le=90)


class Resources(BaseModel):
    """The nodes scenarios may use, in the order they are filled."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    nodes: tuple[Node, ...] = Field(min_length=1)
    storage_policy: StoragePolicy = StoragePolicy()


class ProtectedHost(BaseModel):
    """A machine outside the lab that no run may ever reach.

    Attributes:
        port: A TCP port it answers on.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=60)
    address: IPv4Address
    port: int = Field(ge=1, le=65535)


def _outside_the_lab(hosts: tuple[ProtectedHost, ...]) -> tuple[ProtectedHost, ...]:
    pool = IPv4Network(RUN_POOL)
    for host in hosts:
        if host.address in pool:
            msg = f"{host.address} is inside the lab ({pool}), where runs are allowed to go"
            raise ValueError(msg)
    return hosts


class Vpn(BaseModel):
    """How a student gets in."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    backend: Literal["wireguard"]


class Firewall(BaseModel):
    """What contains the lab."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    backend: Literal["opnsense"]
    mode: Literal["managed"]


class Network(BaseModel):
    """The lab's networks and what surrounds them."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    access: Literal["local"]
    vpn: Vpn
    firewall: Firewall
    run_pool: Literal["10.29.0.0/16"]
    default_policy: Literal["deny"]
    internet_egress: Literal[False]
    protected: Annotated[tuple[ProtectedHost, ...], AfterValidator(_outside_the_lab)] = Field(
        min_length=1
    )


class Security(BaseModel):
    """What no installation may switch off."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    containment_validation: Literal["required"]
    fail_closed: Literal[True]


DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


class ReviewerChoice(BaseModel):
    """The language model ``adlab review`` asks (ADR-0050); an installation needs none.

    Attributes:
        provider: Who runs it: ``claude`` is Anthropic's API, and ``ollama`` a server of yours.
        model: The model's name there.
        url: The Ollama server's address.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Literal["claude", "ollama"]
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$", max_length=120)
    url: str = Field(default=DEFAULT_OLLAMA_URL, pattern=r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?$")

    @model_validator(mode="after")
    def _only_ollama_has_an_address(self) -> ReviewerChoice:
        if self.provider != "ollama" and "url" in self.model_fields_set:
            msg = "only an ollama reviewer has a url"
            raise ValueError(msg)
        return self


class Installation(BaseModel):
    """One installation of the platform."""

    # The file holds credential references: an error must not quote what was pasted there.
    model_config = ConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)

    installation_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
    deployment: Deployment
    resources: Resources
    network: Network
    security: Security
    reviewer: ReviewerChoice | None = None

    @model_validator(mode="after")
    def _target_is_one_of_the_nodes(self) -> Installation:
        if self.deployment.targets[0].node not in {node.name for node in self.resources.nodes}:
            msg = "the node of deployment.targets must be one of resources.nodes"
            raise ValueError(msg)
        return self
