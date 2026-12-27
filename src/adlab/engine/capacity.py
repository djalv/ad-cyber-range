"""What a run needs on each node against what the node can give (ADR-0019, ADR-0033)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from adlab.models.installation import Node, StoragePolicy

SAFETY_MARGIN = 0.10  # spec §7: no reliance on swap or ballooning
MIB_PER_GIB = 1024


@dataclass(frozen=True)
class NodeLoad:
    """RAM a run takes from one node, in MiB, of what the installation file lets it take."""

    node: str
    needed_mb: int
    available_mb: int

    @property
    def missing_mb(self) -> int:
        """RAM the node lacks for the run; 0 when it fits."""
        return max(0, self.needed_mb - self.available_mb)


@dataclass(frozen=True)
class Demand:
    """What a run asks of one node.

    Attributes:
        disks_gb: The size of each VM's disk.
    """

    node: str
    memory_mb: int
    disks_gb: tuple[int, ...]


class NodeCapacity(BaseModel):
    """What a node had and could give at one moment, whoever was using the rest."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    node: str
    total_memory_mb: int
    free_memory_mb: int
    total_disk_gb: float
    free_disk_gb: float


class Reservation(BaseModel):
    """What was set aside for a run on a node; it holds until the run is DESTROYED.

    Attributes:
        before: What the node could give without the run.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    before: NodeCapacity
    memory_mb: int
    disk_gb: float


def available_mb(node: Node) -> int:
    """RAM a node can give to a run, as the installation file declares it.

    Args:
        node: The node, with its measured RAM and its reservation.

    Returns:
        MiB left after the reservation and the safety margin.
    """
    return int((node.ram_gb * (1 - SAFETY_MARGIN) - node.reserved_gb) * MIB_PER_GIB)


def get_disk_reserve(demand: Demand, policy: StoragePolicy) -> float:
    """Work out the storage to set aside for a run.

    Args:
        demand: What the run asks.
        policy: How much a linked clone may grow.

    Returns:
        GiB: what each disk may take, which is never more than its own size.
    """
    return sum(min(disk, policy.growth_gb) for disk in demand.disks_gb)


def add_released(
    now: NodeCapacity, *, before: NodeCapacity, memory_mb: int, disk_gb: float
) -> NodeCapacity:
    """Work out what a node can give once a run is gone.

    Args:
        now: What it can give with the run there.
        before: What it could give before the run.
        memory_mb: What was reserved for the run.
        disk_gb: What was reserved for the run.

    Returns:
        The capacity, with what the node lost since given back: never more than the run reserved,
        and nothing for VMs that do not exist.
    """
    memory = min(memory_mb, max(0, before.free_memory_mb - now.free_memory_mb))
    disk = min(disk_gb, max(0, before.free_disk_gb - now.free_disk_gb))
    return now.model_copy(
        update={
            "free_memory_mb": now.free_memory_mb + memory,
            "free_disk_gb": now.free_disk_gb + disk,
        }
    )


def find_shortages(
    demand: Demand, capacity: NodeCapacity, policy: StoragePolicy
) -> tuple[str, ...]:
    """Compare what a run asks of a node with what the node can give now.

    Args:
        demand: What the run asks.
        capacity: What the node has.
        policy: What must stay free of its storage.

    Returns:
        One line for each resource that is short, with the node and the amount.
    """
    problems = []
    memory = capacity.free_memory_mb - int(capacity.total_memory_mb * SAFETY_MARGIN)
    if demand.memory_mb > memory:
        problems.append(
            f"{demand.node}: not enough memory now: the run needs {demand.memory_mb} MiB and the "
            f"node can give {memory}, {demand.memory_mb - memory} MiB short"
        )
    disk = get_disk_reserve(demand, policy)
    kept = capacity.total_disk_gb * policy.min_free_percent / 100
    missing = disk + kept - capacity.free_disk_gb
    if missing > 0:
        problems.append(
            f"{demand.node}: not enough storage now: {len(demand.disks_gb)} disks may take "
            f"{disk:.1f} GiB and {kept:.1f} must stay free, of {capacity.free_disk_gb:.1f} GiB "
            f"free: {missing:.1f} GiB short"
        )
    return tuple(problems)
