"""What at the provider belongs to a run: its tag decides, never a name or an id (ADR-0027)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from adlab.engine.ports import InventoryItem

RUN_TAG_PREFIX = "run-"


def build_run_tag(run_id: str) -> str:
    """Build the tag every VM of a run carries.

    Args:
        run_id: The run's identifier.

    Returns:
        The tag.
    """
    return f"{RUN_TAG_PREFIX}{run_id}"


def find_foreign(
    held: Collection[str], inventory: Iterable[InventoryItem], run_id: str
) -> tuple[str, ...]:
    """Find the VMs a run's state names that are not the run's.

    A VM's id is used again once it is free, so the state of an old run may name a VM that a newer
    one created.

    Args:
        held: References of the VMs in the run's state.
        inventory: What exists at the provider.
        run_id: The run's identifier.

    Returns:
        References of the VMs that exist and lack the run's tag, sorted.
    """
    tag = build_run_tag(run_id)
    return tuple(sorted(i.ref for i in inventory if i.ref in held and tag not in i.tags))


def find_leftovers(
    defined: Collection[str], inventory: Iterable[InventoryItem], run_id: str
) -> tuple[str, ...]:
    """Find what a destroyed run left at the provider.

    Args:
        defined: References of the VMs in the run's definition.
        inventory: What exists at the provider.
        run_id: The run's identifier.

    Returns:
        References of everything with the run's tag, and of what sits at one of its VMs' ids with
        no run's tag at all: a VM is tagged only after it is cloned, and a disk never is.
    """
    tag = build_run_tag(run_id)
    return tuple(
        sorted(
            item.ref
            for item in inventory
            if tag in item.tags or (item.owner in defined and not _has_run_tag(item))
        )
    )


def _has_run_tag(item: InventoryItem) -> bool:
    return any(tag.startswith(RUN_TAG_PREFIX) for tag in item.tags)
