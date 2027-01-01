"""What a run's operations need from the infrastructure; the service injects the adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from datetime import datetime
    from ipaddress import IPv4Address, IPv4Network
    from pathlib import Path

    from adlab.engine.compiler import CompiledVm
    from adlab.engine.gateway_state import GatewayState
    from adlab.engine.installer import Change, Item
    from adlab.models.image import Source


@dataclass(frozen=True)
class BootstrapCredentials:
    """The passwords the provisioner drew for a run; ``repr`` never shows them.

    Attributes:
        passwords: Each VM's first Administrator password, by host name.
        dsrm_password: Directory Services Restore Mode password of the domain controllers.
    """

    passwords: Mapping[str, str] = field(repr=False)
    dsrm_password: str = field(repr=False)


@dataclass(frozen=True)
class InventoryItem:
    """One thing that exists at the provider.

    Attributes:
        ref: Provider reference, e.g. ``qemu/1001`` or ``local-lvm:vm-1001-disk-0``.
        owner: Reference of the VM it belongs to; its own for a VM.
        tags: Its tags; a disk has none.
    """

    ref: str
    owner: str
    tags: frozenset[str]


@dataclass(frozen=True)
class Pin:
    """A tool's version: the one the repository asks for and the one in use.

    Attributes:
        installed: ``None`` if it is not installed.
    """

    name: str
    required: str
    installed: str | None


@dataclass(frozen=True)
class VmFacts:
    """A VM as the provider describes it.

    Attributes:
        ref: Provider reference, e.g. ``qemu/1001``.
        disk_gb: Its system disk; ``None`` if it has none.
        networks: Where each NIC is wired, as ``bridge/VLAN``, or the bridge alone without a VLAN.
    """

    ref: str
    running: bool
    cores: int
    memory_mb: int
    disk_gb: float | None
    networks: tuple[str, ...]


@dataclass(frozen=True)
class HostIdentity:
    """What a host answers about its domain; ``None`` where it could not or need not say.

    Attributes:
        domain: The domain it belongs to; its workgroup if none.
        domain_addresses: What the domain's name resolves to on the host.
        domain_controllers: The controllers in the domain's DNS records, seen from the host.
        clock_offset_seconds: Its clock against the gateway's.
        secure_channel: Whether a member's trust with the domain works.
        failed_dcdiag: The dcdiag tests that failed on a domain controller.
        users: Account names under the company's OU, from a domain controller.
        assessor_logs_on: Whether the student's account is accepted with its password, from a
            domain controller.
        assessor_groups: Every group of the student's account, from a domain controller.
    """

    domain: str
    domain_addresses: tuple[str, ...] = ()
    domain_controllers: tuple[str, ...] = ()
    clock_offset_seconds: float | None = None
    secure_channel: bool | None = None
    failed_dcdiag: tuple[str, ...] | None = None
    users: tuple[str, ...] | None = None
    assessor_logs_on: bool | None = None
    assessor_groups: tuple[str, ...] | None = None


@dataclass(frozen=True)
class CheckAnswer:
    """What one of a family's own checks concluded.

    Attributes:
        passed: ``None`` if the check could not tell.
        evidence: One line that says why. The student may read it: it never holds a secret, nor
            what the exercise asks them to find.
    """

    passed: bool | None
    evidence: str


@dataclass(frozen=True)
class ScenarioAnswers:
    """What a family's own checks concluded, by check.

    Attributes:
        services: The applications and resources an authorized user works with (gate G4).
        curriculum: What the exercise needs to be there (gate G5).
        look_alikes: Legitimate objects that resemble the finding, by name. Nobody shows them
            before the engagement is over.
        exposure: Whether each part of the risk condition is gone. Only a family's retest says it.
    """

    services: dict[str, CheckAnswer]
    curriculum: dict[str, CheckAnswer]
    look_alikes: tuple[str, ...] = ()
    exposure: dict[str, CheckAnswer] = field(default_factory=dict)


@dataclass(frozen=True)
class DocumentRead:
    r"""One session's reads of the target document of a machine.

    Attributes:
        account: Who read it, as ``DOMAIN\user``.
        is_system: Whether that is a machine's own account and not a person's.
        source: The address the session came from; empty if the machine does not say.
    """

    account: str
    is_system: bool
    source: str
    count: int


@dataclass(frozen=True)
class HostActivity:
    """What a machine says about an engagement that is over.

    Attributes:
        objects: The names of its accounts, groups and shares and, on a domain controller, of what
            is in the directory.
        reads: Who read its target document in the window; ``None`` if it has none.
        covers_window: Whether its audit log goes back to when the window opened.
    """

    objects: tuple[str, ...]
    reads: tuple[DocumentRead, ...] | None = None
    covers_window: bool | None = None


@dataclass(frozen=True)
class BlockedTraffic:
    """What the firewall blocked from the student to one address, with one protocol.

    Attributes:
        ports: How many different ports.
    """

    address: IPv4Address
    protocol: str
    ports: int
    packets: int


@dataclass(frozen=True)
class BlockedLog:
    """What the firewall blocked from the student in a while.

    Attributes:
        is_complete: Whether its log goes back that far.
    """

    is_complete: bool
    blocked: tuple[BlockedTraffic, ...]


@dataclass(frozen=True)
class Bridge:
    """The lab's virtual switch on a node.

    Attributes:
        addresses: The node's own addresses on it.
        ports: The physical network cards plugged into it.
    """

    addresses: tuple[str, ...]
    ports: tuple[str, ...]


@dataclass(frozen=True)
class Packet:
    """One packet a containment probe sends; ``port`` is ``None`` for a ping."""

    protocol: Literal["tcp", "udp", "icmp"]
    address: IPv4Address
    port: int | None = None

    def __str__(self) -> str:
        """Name it in a gate's evidence."""
        service = "ping" if self.port is None else f"{self.protocol}/{self.port}"
        return f"{self.address} {service}"


@dataclass(frozen=True)
class ProbeReport:
    """What a containment probe saw from its segment.

    Attributes:
        answers: Whether anything answered each packet. The packets expire at the gateway, which
            says so only for one its policy lets through: an answer means the way is open, even
            if the destination does not exist.
        ipv6_routers: IPv6 routers on the segment; ``None`` if the probe could not ask.
    """

    answers: Mapping[Packet, bool]
    ipv6_routers: tuple[str, ...] | None


@dataclass(frozen=True)
class TunnelEndpoint:
    """Where a student's WireGuard connects to.

    Attributes:
        public_key: The gateway's key.
        address: Its host and port.
    """

    public_key: str
    address: str


@dataclass(frozen=True)
class ApiFacts:
    """The provider's API, as the engine's credentials reach it.

    Attributes:
        endpoint: Its address, as ``https://HOST:PORT``.
        certificate_end: When the certificate it showed expires.
    """

    endpoint: str
    version: str
    certificate_end: datetime


@dataclass(frozen=True)
class NodeMemory:
    """A node's memory; ``available_mb`` is what it can still give without swapping."""

    total_mb: int
    available_mb: int


@dataclass(frozen=True)
class StorageSpace:
    """A storage's size and what is left of it.

    Attributes:
        accepts_disks: Whether it is active and holds VM disks.
    """

    total_gb: float
    free_gb: float
    accepts_disks: bool


@dataclass(frozen=True)
class TemplateFacts:
    """A template the provider can clone."""

    name: str
    node: str


@dataclass(frozen=True)
class HostStorage:
    """A storage of a node.

    Attributes:
        kind: Its type, e.g. ``lvmthin``.
    """

    name: str
    kind: str
    space: StorageSpace


@dataclass(frozen=True)
class HostBridge:
    """A virtual switch of a node, whatever it is for.

    Attributes:
        addresses: The node's own addresses on it, those in its VLANs included.
        ports: The physical network cards plugged into it.
    """

    name: str
    is_vlan_aware: bool
    addresses: tuple[str, ...]
    ports: tuple[str, ...]


@dataclass(frozen=True)
class HostNode:
    """A node of a provider nobody has configured yet.

    Attributes:
        cores: Its logical CPUs; ``None`` if the credentials may not read them.
        memory: ``None`` if the credentials may not read it.
    """

    name: str
    is_online: bool
    cores: int | None = None
    memory: NodeMemory | None = None
    storages: tuple[HostStorage, ...] = ()
    bridges: tuple[HostBridge, ...] = ()


@dataclass(frozen=True)
class HostFacts:
    """What the credentials can see of a provider.

    Attributes:
        endpoint: The API's address, as ``https://HOST:PORT``.
        clock_offset_seconds: The provider's clock less the controller's.
        templates: The templates it can clone, by VM ID.
    """

    endpoint: str
    version: str
    clock_offset_seconds: float
    nodes: tuple[HostNode, ...]
    pools: frozenset[str]
    templates: Mapping[int, TemplateFacts]


@dataclass(frozen=True)
class Route:
    """Where the controller sends the packets for a network."""

    network: IPv4Network
    interface: str


@dataclass(frozen=True)
class Uplink:
    """The controller's way out: its own address and the router's."""

    address: IPv4Address
    router: IPv4Address


class Log(Protocol):
    """Where an adapter writes what its tool says; it masks the run's secrets."""

    def write(self, text: str) -> None:
        """Append one or more whole lines."""


class Provisioner(Protocol):
    """Creates and destroys a run's VMs, from the definition in the run's directory.

    A VM is named by its provider reference, e.g. ``qemu/1001``.
    """

    def plan(self, run_dir: Path, log: Log) -> frozenset[str]:
        """Plan the run and return the names of the VMs that would be created or destroyed."""

    def plan_destruction(self, run_dir: Path, log: Log) -> None:
        """Plan the removal of everything in the run's state."""

    def apply(self, run_dir: Path, log: Log) -> None:
        """Apply the plan saved last."""

    def list_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's state, half-created ones included."""

    def list_defined_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's definition, created or not."""

    def take_inventory(self, vms: Collection[str]) -> tuple[InventoryItem, ...]:
        """List what exists: every VM, and whatever took the ids of ``vms``."""

    def list_unseen_disks(self, vms: Collection[str], since: datetime) -> tuple[str, ...]:
        """List those of ``vms`` whose disks nothing since a moment says are deleted."""

    def list_tagged_vms(self, run_id: str) -> tuple[VmFacts, ...]:
        """Describe every VM that carries a run's tag."""

    def list_pins(self, run_dir: Path) -> tuple[Pin, ...]:
        """List the versions the run's infrastructure was built with."""

    def get_lab_bridge(self, node: str) -> Bridge | None:
        """Describe the lab's bridge on a node; ``None`` if it cannot be seen."""

    def power_off(self, run_id: str, log: Log) -> None:
        """Stop every VM that carries a run's tag, at once."""

    def discard_state(self, run_dir: Path) -> None:
        """Delete what the provisioner keeps of a destroyed run; it may hold its passwords."""

    def get_credentials(self, run_dir: Path) -> BootstrapCredentials:
        """Read the passwords the VMs were created with."""

    def remove_bootstrap_media(self, run_id: str, vms: Sequence[CompiledVm], log: Log) -> None:
        """Take the first-boot drive, which holds a password, out of the VMs, and restart them."""


class Configurator(Protocol):
    """Applies configuration phases to a run's hosts."""

    def run_playbook(
        self, playbook: str, run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> None:
        """Run one playbook with the run's inventory and secrets.

        Raises ``HostsUnreachableError`` when the only problem is that a host did not answer.
        """

    def collect_identity(self, run_dir: Path, log: Log) -> Mapping[str, HostIdentity]:
        """Ask every host about its domain; one that does not answer is absent."""

    def collect_answers(
        self, playbook: str, run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> ScenarioAnswers:
        """Run a family's own checks and return what they concluded."""

    def collect_activity(
        self, run_dir: Path, opened_at: datetime, closed_at: datetime, log: Log
    ) -> Mapping[str, HostActivity]:
        """Ask every host what happened in a window; one that does not answer is absent."""

    def list_pins(self) -> tuple[Pin, ...]:
        """List the versions of what the playbooks are built from."""


class Prober(Protocol):
    """Asks a run's containment probes what they can reach."""

    def create_key(self, directory: Path) -> str:
        """Create the key pair the next probes trust; return the public one."""

    def probe(
        self, address: IPv4Address, directory: Path, packets: Sequence[Packet]
    ) -> ProbeReport:
        """Send packets that expire at the gateway from a probe, once it has booted."""


class AccessGateway(Protocol):
    """Opens and closes the two ways into the lab. What it closes, it checks."""

    def open_admin_path(self) -> None:
        """Let the controller reach the run's hosts to configure them."""

    def close_admin_path(self) -> None:
        """Shut the controller out again, its open connections included."""

    def authorize(self, public_key: str, networks: Collection[IPv4Network]) -> TunnelEndpoint:
        """Let the holder of a WireGuard key reach a run's networks, and nobody else."""

    def revoke(self) -> None:
        """Shut the student out, open connections included."""

    def list_blocked(self, since: datetime, until: datetime) -> BlockedLog:
        """List what the firewall blocked from the student's address between two moments."""


class CapacitySurvey(Protocol):
    """Measures what a node has and what is left of it, without changing it."""

    def get_memory(self, node: str) -> NodeMemory:
        """Measure a node's memory."""

    def get_storage(self, node: str, storage: str) -> StorageSpace | None:
        """Measure a storage; ``None`` if the node has none by that name."""


class TemplateSurvey(Protocol):
    """Reads the templates runs are made from."""

    def find_template(self, node: str, vm_id: int) -> Mapping[str, str] | None:
        """Read every setting of a VM; ``None`` if there is no such VM on the node."""


class RunSurvey(CapacitySurvey, TemplateSurvey, Protocol):
    """Everything a run is admitted by."""


class Stage(StrEnum):
    """The two builds of an image."""

    BASE = "base"  # the system and its updates, which takes an hour and is used for some days
    RELEASE = "release"  # a clone of the base, generalized


@dataclass(frozen=True)
class ImageBuild:
    """One Packer build.

    Attributes:
        directory: The definition's, below ``packer/``.
        variables: What it is given; none of them is a secret.
    """

    directory: str
    stage: Stage
    variables: Mapping[str, str]


class ImageBuilder(Protocol):
    """Builds images from their definitions."""

    def list_obstacles(self) -> tuple[str, ...]:
        """Say what it lacks on this machine to build anything."""

    def list_secrets(self) -> tuple[str, ...]:
        """List its credentials, which no log may show."""

    def get_commit(self) -> str:
        """Name the commit of the definitions; empty if nobody knows."""

    def build(self, build: ImageBuild, log: Log) -> None:
        """Build an image; only a base replaces the one there is."""


class ImageHost(TemplateSurvey, Protocol):
    """Keeps the media and the templates of a node, with an administrator's credentials."""

    def list_media(self, node: str) -> frozenset[str]:
        """List the ISO images on the node, by name."""

    def verify_medium(self, node: str, medium: Source) -> None:
        """Compare an ISO image on the node with its digest."""

    def attach_to_lab(self, node: str, vm_id: int) -> None:
        """Move a template's network card to the lab's bridge, with its link down."""

    def destroy_template(self, node: str, vm_id: int) -> None:
        """Destroy a template and its disks."""


class ProviderSurvey(RunSurvey, Protocol):
    """Describes the provider without changing it (``adlab doctor``)."""

    def get_api(self) -> ApiFacts:
        """Describe the API the engine's credentials belong to."""

    def list_rights(self) -> Mapping[str, frozenset[str]]:
        """List what the credentials may do, by the path of what they may do it on."""


class GatewaySurvey(Protocol):
    """Asks the gateway what it lets through."""

    def list_open_ways(self) -> tuple[str, ...]:
        """Name the ways into the lab that are open now."""


class HostDiscovery(Protocol):
    """Describes a provider nobody has configured yet, without changing it."""

    def describe_host(self) -> HostFacts:
        """Describe its nodes and what is on them."""


class HostAdministrator(Protocol):
    """Makes what an installation needs on a provider, with an administrator's credentials."""

    def list_items(self, users: Collection[str]) -> tuple[Item, ...]:
        """Describe what exists; of the tokens, only those of ``users``."""

    def list_guests(self, pool: str) -> Mapping[str, str]:
        """List what is in a pool: the name of each thing by its reference."""

    def apply(self, change: Change) -> str | None:
        """Make one change of an approved plan; return a token's new secret, if it has one."""


class GatewayAdministrator(Protocol):
    """Changes the gateway's base configuration, with an administrator's credentials (ADR-0036)."""

    def read(self) -> GatewayState:
        """Describe what it has saved and what it is doing, without changing it."""

    def get_revision(self) -> str:
        """Name the configuration that is saved now, for ``restore``."""

    def fetch_config(self) -> str:
        """Fetch its whole configuration, secrets included."""

    def write(self, changes: Iterable[Change]) -> None:
        """Save changes, all or none; what is loaded stays as it was."""

    def apply(self, changes: Iterable[Change], savepoint: str = "") -> str:
        """Close both ways into the lab, save changes and load everything.

        With a savepoint, the gateway goes back to its rules unless ``confirm`` comes in time.
        Without one, a rollback that an interrupted change left waiting is called off. The answer
        names the configuration that is saved now.
        """

    def confirm(self, savepoint: str) -> None:
        """Keep what is loaded."""

    def restore(self, revision: str) -> None:
        """Put a whole configuration back, with both ways into the lab closed."""


class SecretStore(Protocol):
    """Keeps the credentials the tools read from the environment, and encrypted backups."""

    def list_names(self) -> frozenset[str]:
        """List what it holds, by name."""

    def save(self, name: str, value: str) -> None:
        """Store a secret, in place of the one by that name."""

    def back_up(self, name: str, content: str) -> None:
        """Keep an encrypted copy of a configuration; never in place of another."""


class Sealer(Protocol):
    """Encrypts what a run leaves on the controller's disk, with the controller's own key."""

    def seal(self, content: bytes) -> bytes:
        """Encrypt something."""

    def unseal(self, sealed: bytes) -> bytes:
        """Decrypt what ``seal`` made."""


class Alarm(Protocol):
    """Ends an engagement when its window closes, whether or not adlab is running (EG-01)."""

    def set(self, run_id: str, at: datetime) -> None:
        """Set, or move, the end of a run's engagement."""

    def cancel(self, run_id: str) -> None:
        """Forget the end of a run's engagement, if it has one."""


@dataclass(frozen=True)
class ModelAnswer:
    """What a language model answered.

    Attributes:
        model: The model that wrote it, which may be another than the one that was asked.
    """

    text: str
    model: str


class Reviewer(Protocol):
    """A language model that gives its opinion on a report. It has no tools (ADR-0050)."""

    @property
    def recipient(self) -> str:
        """Who outside this installation gets what it is sent; empty if nobody does."""

    def ask(self, instructions: str, material: str, schema: Mapping[str, object]) -> ModelAnswer:
        """Ask once, for JSON that follows a schema."""


class ControllerSurvey(Protocol):
    """Describes the controller: its network and its tools."""

    def list_routes(self) -> tuple[Route, ...]:
        """List its routes."""

    def get_handshake_age(self) -> float | None:
        """Tell how many seconds ago the gateway last answered its tunnel; ``None`` if never."""

    def get_uplink(self) -> Uplink:
        """Describe its way out."""

    def get_gateway_address(self) -> IPv4Address:
        """Tell where its tunnel ends."""

    def resolve(self, host_name: str) -> IPv4Address:
        """Look a name up."""

    def list_resolvers(self) -> tuple[str, ...]:
        """List the DNS servers it asks."""

    def list_tools(self, names: Iterable[str]) -> Mapping[str, str | None]:
        """Tell each tool's version: empty if it does not say, ``None`` if it is not installed."""
