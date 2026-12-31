"""The media and the templates of a Proxmox node (ADR-0041)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pydantic import BaseModel, TypeAdapter, ValidationError

from adlab.errors import ProviderError
from adlab.providers.proxmox_api import UNEXPECTED_ANSWER
from adlab.validation.gates import LAB_BRIDGE

if TYPE_CHECKING:
    from adlab.models.image import Source
    from adlab.providers.proxmox_api import ProxmoxApi

MEDIA_STORAGE = "local"  # where Packer's account may read ISO images
VERIFICATION_TIMEOUT_SECONDS = 900  # the node reads several GiB from its disk
DESTRUCTION_TIMEOUT_SECONDS = 300
MODEL_AND_MAC = re.compile(r"[a-z0-9]+=(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")


class _File(BaseModel):
    volid: str


class ProxmoxImages:
    """Reads the templates with any credentials; the rest needs an administrator's."""

    def __init__(self, api: ProxmoxApi) -> None:
        self._api = api

    def find_template(self, node: str, vm_id: int) -> dict[str, str] | None:
        """Read every setting of a VM.

        Args:
            node: The node's name.
            vm_id: The VM's identifier.

        Returns:
            Its settings as text; ``None`` if there is no such VM on the node.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        if not any(vm.vm_id == vm_id and vm.node == node for vm in self._api.list_vms()):
            return None
        return {name: str(value) for name, value in self._api.get_vm_config(node, vm_id).items()}

    def list_media(self, node: str) -> frozenset[str]:
        """List the ISO images on the node.

        Args:
            node: The node's name.

        Returns:
            Their names.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._api.read(f"/nodes/{node}/storage/{MEDIA_STORAGE}/content?content=iso")
        try:
            files = TypeAdapter(list[_File]).validate_python(data)
        except ValidationError as exc:
            raise ProviderError(UNEXPECTED_ANSWER) from exc
        return frozenset(file.volid.rpartition("/")[2] for file in files)

    def verify_medium(self, node: str, medium: Source) -> None:
        """Compare an ISO image on the node with its digest, where it is.

        Proxmox has no request for this. Its download, though, first computes the checksum of a
        file that exists already: it ends there if it is the right one, and fails if it is not. The
        URL is only used for a file that does not exist, and this one leads nowhere.

        Args:
            node: The node's name.
            medium: The image, which is on the node.

        Raises:
            ProviderError: If it has another digest, or the API cannot be reached or refuses.
        """
        algorithm, _, checksum = medium.digest.partition(":")
        form = {
            "content": "iso",
            "filename": medium.name,
            "checksum": checksum,
            "checksum-algorithm": algorithm,
            "url": f"https://media.invalid/{medium.name}",
        }
        path = f"/nodes/{node}/storage/{MEDIA_STORAGE}/download-url"
        try:
            task = str(self._api.write("POST", path, form))
            self._api.wait_for_task(node, task, VERIFICATION_TIMEOUT_SECONDS)
        except ProviderError as exc:
            msg = f"cannot trust {medium.name} on {node}: {exc}"
            raise ProviderError(msg) from exc

    def attach_to_lab(self, node: str, vm_id: int) -> None:
        """Move a template's network card to the lab's bridge, untagged and with its link down.

        A clone starts with the template's card, and the engine's token may only use this bridge.

        Args:
            node: The node's name.
            vm_id: The template's identifier.

        Raises:
            ProviderError: If the template has no card it understands, or the API refuses.
        """
        card = str(self._api.get_vm_config(node, vm_id).get("net0", "")).partition(",")[0]
        if not MODEL_AND_MAC.fullmatch(card):
            msg = f"VM {vm_id} has no net0 with a model and an address; nothing was changed"
            raise ProviderError(msg)
        form = {"net0": f"{card},bridge={LAB_BRIDGE},firewall=0,link_down=1"}
        self._api.write("PUT", f"/nodes/{node}/qemu/{vm_id}/config", form)

    def destroy_template(self, node: str, vm_id: int) -> None:
        """Destroy a template and its disks.

        Args:
            node: The node's name.
            vm_id: The template's identifier.

        Raises:
            ProviderError: If something still uses it, or the API cannot be reached or refuses.
        """
        task = self._api.destroy_vm(node, vm_id)
        self._api.wait_for_task(node, task, DESTRUCTION_TIMEOUT_SECONDS)
