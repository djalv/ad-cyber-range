"""Describes a Proxmox host without changing it (``adlab doctor``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.ports import ApiFacts, NodeMemory, StorageSpace
from adlab.providers.proxmox_images import ProxmoxImages

if TYPE_CHECKING:
    from adlab.providers.proxmox_api import ProxmoxApi

BYTES_PER_MIB = 1024**2
BYTES_PER_GIB = 1024**3


class ProxmoxSurvey:
    """Reads through the engine's own token, so it sees what a deployment would see."""

    def __init__(self, api: ProxmoxApi) -> None:
        self._api = api

    def get_api(self) -> ApiFacts:
        """Describe the API; the connection is refused unless its certificate is trusted.

        Returns:
            Its address, version and certificate.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        api = self._api
        return ApiFacts(api.endpoint, api.get_version(), api.get_certificate_end())

    def list_rights(self) -> dict[str, frozenset[str]]:
        """List what the token may do.

        Returns:
            The privileges, by path.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return self._api.list_rights()

    def get_memory(self, node: str) -> NodeMemory:
        """Measure a node's memory.

        Args:
            node: The node's name.

        Returns:
            What it has and what it can still give.

        Raises:
            ProviderError: If the API cannot be reached, or the token lacks Sys.Audit on the node.
        """
        memory = self._api.get_node_memory(node)
        return NodeMemory(memory.total // BYTES_PER_MIB, memory.available // BYTES_PER_MIB)

    def get_storage(self, node: str, storage: str) -> StorageSpace | None:
        """Measure a storage.

        Args:
            node: The node's name.
            storage: The storage's name.

        Returns:
            Its space; ``None`` if the token sees none by that name on the node.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        found = next((s for s in self._api.list_storages(node) if s.storage == storage), None)
        if found is None:
            return None
        accepts_disks = found.active and found.enabled and found.holds_disks
        total, free = found.total / BYTES_PER_GIB, found.avail / BYTES_PER_GIB
        return StorageSpace(total, free, accepts_disks=accepts_disks)

    def find_template(self, node: str, vm_id: int) -> dict[str, str] | None:
        """Read every setting of a template.

        Args:
            node: The node's name.
            vm_id: The template's VM ID.

        Returns:
            Its settings; ``None`` if the token sees no such VM on the node.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return ProxmoxImages(self._api).find_template(node, vm_id)
