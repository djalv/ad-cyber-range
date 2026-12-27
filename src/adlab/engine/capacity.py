"""RAM a run needs on each node against what the node can give (the plan's RAM budget sheet)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from adlab.models import Node

SAFETY_MARGIN = 0.10  # spec §7: no reliance on swap or ballooning
MIB_PER_GIB = 1024


@dataclass(frozen=True)
class NodeLoad:
    """RAM a run takes from one node, in MiB."""

    node: str
    needed_mb: int
    available_mb: int

    @property
    def missing_mb(self) -> int:
        """RAM the node lacks for the run; 0 when it fits."""
        return max(0, self.needed_mb - self.available_mb)


def available_mb(node: Node) -> int:
    """RAM a node can give to a run.

    Args:
        node: The node, with its measured RAM and its reservation.

    Returns:
        MiB left after the reservation and the safety margin.
    """
    return int((node.ram_gb * (1 - SAFETY_MARGIN) - node.reserved_gb) * MIB_PER_GIB)
