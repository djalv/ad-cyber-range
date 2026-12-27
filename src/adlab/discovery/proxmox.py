"""Describes a Proxmox host for the installer wizard, before there is an installation.

It only ever reads: the client it is given has no other method. Proxmox leaves out of its lists,
without an error, what the token has no rights on, so "not found" means "not seen by this token".
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Protocol, TypeVar

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from adlab.engine.ports import (
    HostBridge,
    HostFacts,
    HostNode,
    HostStorage,
    NodeMemory,
    StorageSpace,
    TemplateFacts,
)
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

BYTES_PER_MIB = 1024**2
BYTES_PER_GIB = 1024**3

T = TypeVar("T")


class ReadOnlyApi(Protocol):
    """The API's client, as far as discovery may use it."""

    @property
    def endpoint(self) -> str:
        """Its address, as ``https://HOST:PORT``."""

    def read(self, path: str) -> object:
        """Read a resource."""

    def get_time(self) -> datetime:
        """Read the host's clock."""


class _Version(BaseModel):
    version: str


class _Node(BaseModel):
    node: str
    status: str = ""


class _Cpu(BaseModel):
    cpus: int


class _Memory(BaseModel):
    total: int
    available: int


class _Status(BaseModel):
    cpuinfo: _Cpu
    memory: _Memory


class _Storage(BaseModel):
    storage: str
    type: str = ""
    content: str = ""
    active: bool = False
    enabled: bool = False
    total: int = 0
    avail: int = 0


class _Interface(BaseModel):
    iface: str
    type: str = ""
    vlan_raw_device: str = Field(default="", alias="vlan-raw-device")
    bridge_vlan_aware: bool = False
    bridge_ports: str = ""
    address: str = ""
    cidr: str = ""
    address6: str = ""
    cidr6: str = ""

    def list_addresses(self) -> tuple[str, ...]:
        found = (self.cidr or self.address, self.cidr6 or self.address6)
        return tuple(address for address in found if address)


class _Pool(BaseModel):
    poolid: str


class _Vm(BaseModel):
    id: str
    node: str
    name: str = ""
    template: bool = False


class ProxmoxDiscovery:
    """Describes the host behind one API endpoint."""

    def __init__(
        self, api: ReadOnlyApi, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._api = api
        self._now = now

    def describe_host(self) -> HostFacts:
        """Describe the host's nodes and what is on them.

        Returns:
            What the token can see; what a node may not tell it is ``None``.

        Raises:
            ProviderError: If the API cannot be reached or refuses the rest.
        """
        version = self._read(TypeAdapter(_Version), "/version").version
        offset = (self._api.get_time() - self._now()).total_seconds()
        nodes = self._read(TypeAdapter(list[_Node]), "/nodes")
        pools = self._read(TypeAdapter(list[_Pool]), "/pools")
        vms = self._read(TypeAdapter(list[_Vm]), "/cluster/resources?type=vm")
        return HostFacts(
            endpoint=self._api.endpoint,
            version=version,
            clock_offset_seconds=offset,
            nodes=tuple(self._describe_node(node) for node in nodes),
            pools=frozenset(pool.poolid for pool in pools),
            templates={
                int(vm.id.rpartition("/")[2]): TemplateFacts(vm.name, vm.node)
                for vm in vms
                if vm.template
            },
        )

    def _describe_node(self, node: _Node) -> HostNode:
        name = node.node
        if node.status != "online":
            return HostNode(name, is_online=False)
        status = self._read_status(name)
        storages = self._read(TypeAdapter(list[_Storage]), f"/nodes/{name}/storage")
        interfaces = self._read(TypeAdapter(list[_Interface]), f"/nodes/{name}/network")
        return HostNode(
            name,
            is_online=True,
            cores=status.cpuinfo.cpus if status else None,
            memory=_describe_memory(status.memory) if status else None,
            storages=tuple(map(_describe_storage, storages)),
            bridges=tuple(
                _describe_bridge(item, interfaces) for item in interfaces if item.type == "bridge"
            ),
        )

    def _read_status(self, node: str) -> _Status | None:
        try:
            return self._read(TypeAdapter(_Status), f"/nodes/{node}/status")
        except ProviderError:
            return None  # it takes Sys.Audit on the node, which the engine can do without

    def _read(self, adapter: TypeAdapter[T], path: str) -> T:
        try:
            return adapter.validate_python(self._api.read(path))
        except ValidationError as exc:
            msg = f"the Proxmox API gave an unexpected answer for {path.partition('?')[0]}"
            raise ProviderError(msg) from exc


def _describe_memory(memory: _Memory) -> NodeMemory:
    return NodeMemory(memory.total // BYTES_PER_MIB, memory.available // BYTES_PER_MIB)


def _describe_storage(storage: _Storage) -> HostStorage:
    space = StorageSpace(
        total_gb=storage.total / BYTES_PER_GIB,
        free_gb=storage.avail / BYTES_PER_GIB,
        accepts_disks=storage.active and storage.enabled and "images" in storage.content.split(","),
    )
    return HostStorage(storage.storage, storage.type, space)


def _describe_bridge(bridge: _Interface, interfaces: Iterable[_Interface]) -> HostBridge:
    # An address in one of its VLANs makes the node a neighbour of that segment's VMs.
    own = [
        item
        for item in interfaces
        if item is bridge
        or item.vlan_raw_device == bridge.iface
        or item.iface.startswith(f"{bridge.iface}.")
    ]
    return HostBridge(
        name=bridge.iface,
        is_vlan_aware=bridge.bridge_vlan_aware,
        addresses=tuple(address for item in own for address in item.list_addresses()),
        ports=tuple(bridge.bridge_ports.split()),
    )
