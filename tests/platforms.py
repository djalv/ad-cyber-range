"""A healthy platform behind the checks of the environment."""

from datetime import UTC, datetime
from ipaddress import IPv4Network

from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace
from adlab.errors import ProviderError
from adlab.preflight.platform import BRIDGE_RIGHTS, POOL_RIGHTS, STORAGE_RIGHTS, TESTED_TOOLS
from tests.templates import TEMPLATES


class FakePlatform:
    """A healthy platform; ``errors`` names the questions it does not answer."""

    def __init__(self):
        self.errors = {}
        self.asked = []

    def _ask(self, question, answer):
        self.asked.append(question)
        if question in self.errors:
            raise ProviderError(self.errors[question])
        return answer

    def get_api(self):
        end = datetime(2099, 1, 1, tzinfo=UTC)
        return self._ask("api", ApiFacts("https://pve01.example.test:8006", "9.3.1", end))

    def list_rights(self):
        rights = {
            "/pool/adlab": POOL_RIGHTS,
            "/storage/local-lvm": STORAGE_RIGHTS,
            "/sdn/zones/localnetwork/vmbr1": BRIDGE_RIGHTS,
        }
        return self._ask("rights", rights)

    def get_memory(self, node):
        assert node == "pve01"
        return self._ask("memory", NodeMemory(15914, 12046))

    def get_storage(self, node, storage):
        assert (node, storage) == ("pve01", "local-lvm")
        return self._ask("storage", StorageSpace(130, 70, accepts_disks=True))

    def find_template(self, node, vm_id):
        return self._ask("templates", TEMPLATES.get(vm_id) if node == "pve01" else None)

    def list_open_ways(self):
        return self._ask("gateway", ())

    def list_routes(self):
        return self._ask("routes", (Route(IPv4Network("10.29.10.0/24"), "wg-adlab"),))

    def list_tools(self, names):
        return self._ask("tools", {name: TESTED_TOOLS[name] for name in names})

    def get_handshake_age(self):
        return self._ask("tunnel", 30.0)
