"""``adlab doctor``: which checks run, and what becomes of a fact nobody could read."""

from datetime import UTC, datetime
from ipaddress import IPv4Network

import pytest
import yaml

from adlab import service
from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace
from adlab.errors import ProviderError
from adlab.preflight import Verdict
from adlab.preflight.platform import BRIDGE_RIGHTS, POOL_RIGHTS, STORAGE_RIGHTS, TESTED_TOOLS
from adlab.service.environment import Platform
from adlab.service.journal import PLATFORM, Phase, make_entry
from adlab.settings import images_dir
from tests.templates import TEMPLATES

PLATFORM_CHECKS = [
    "installation",
    "platform changes",
    "files of the runs",
    "proxmox api",
    "proxmox rights",
    "memory of pve01",
    "storage of pve01",
    "templates of pve01",
    "tools",
    "gateway api",
    "tunnel",
    "routes",
]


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


@pytest.fixture
def fake():
    return FakePlatform()


@pytest.fixture
def platform(fake):
    return Platform(provider=lambda: fake, gateway=lambda: fake, controller=fake)


def check(platform):
    return {check.name: check for check in service.check_environment(platform)}


@pytest.mark.usefixtures("lab")
def test_healthy_platform_is_ready(platform):
    checks = service.check_environment(platform)

    assert [check.name for check in checks][-len(PLATFORM_CHECKS) :] == PLATFORM_CHECKS
    assert {check.verdict for check in checks} == {Verdict.PASS}
    assert service.environment_ready(checks)


@pytest.mark.usefixtures("lab")
def test_change_that_stopped_makes_the_platform_unfit(platform):
    entry = make_entry("x", Phase.IMAGES, command="install")
    PLATFORM.record(entry)

    found = check(platform)["platform changes"]

    assert found.verdict is Verdict.FAIL
    assert "adlab install stopped in images: run `adlab install` again" in found.detail


def test_files_an_interrupted_operation_left_readable_are_pointed_out(platform, lab):
    (lab.root / "lab-local-01-0001").mkdir(parents=True)
    (lab.root / "lab-local-01-0001/terraform.tfstate").write_text("{}", encoding="utf-8")

    checks = service.check_environment(platform)

    found = {check.name: check for check in checks}["files of the runs"]
    assert found.verdict is Verdict.WARN
    assert "lab-local-01-0001" in found.detail
    assert service.environment_ready(checks)  # it may be an operation at work


def test_machine_without_an_installation_is_not_ready(monkeypatch, tmp_path, platform, fake):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "absent.yaml"))

    checks = service.check_environment(platform)

    assert checks[-1].name == "installation"
    assert checks[-1].verdict is Verdict.UNKNOWN
    assert "adlab init" in checks[-1].fix
    assert fake.asked == []
    assert not service.environment_ready(checks)


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    ("question", "name"),
    [
        ("rights", "proxmox rights"),
        ("memory", "memory of pve01"),
        ("storage", "storage of pve01"),
        ("templates", "templates of pve01"),
        ("gateway", "gateway api"),
        ("tools", "tools"),
        ("tunnel", "tunnel"),
        ("routes", "routes"),
    ],
)
def test_fact_nobody_can_read_is_unknown_and_blocks(platform, fake, question, name):
    fake.errors[question] = "the token lacks Sys.Audit"

    checks = check(platform)

    assert checks[name].verdict is Verdict.UNKNOWN
    assert checks[name].detail == "the token lacks Sys.Audit"
    assert checks[name].fix
    assert [c.name for c in checks.values() if c.verdict is not Verdict.PASS] == [name]
    assert not service.environment_ready(checks.values())


@pytest.mark.usefixtures("lab")
def test_api_that_does_not_answer_is_asked_only_once(platform, fake):
    """Each question would wait for the same time-out."""
    fake.errors["api"] = "cannot reach the Proxmox API"

    checks = check(platform)

    assert checks["proxmox api"].verdict is Verdict.UNKNOWN
    assert checks["proxmox api"].detail == "cannot reach the Proxmox API"
    assert not {"rights", "memory", "storage", "templates"} & set(fake.asked)
    assert checks["gateway api"].verdict is Verdict.PASS


@pytest.mark.usefixtures("lab")
def test_catalog_nobody_can_read_is_unknown_too(platform):
    (images_dir() / "win11-ent-r001-9011.yaml").write_text("release: [")

    found = check(platform)["templates of pve01"]

    assert found.verdict is Verdict.UNKNOWN
    assert "win11-ent-r001-9011.yaml" in found.detail


@pytest.mark.usefixtures("lab")
def test_missing_credentials_leave_the_rest_to_be_checked(fake):
    def refuse():
        raise ProviderError("PROXMOX_VE_ENDPOINT is not set")

    checks = check(Platform(provider=refuse, gateway=lambda: fake, controller=fake))

    assert checks["proxmox api"].detail == "PROXMOX_VE_ENDPOINT is not set"
    assert checks["tunnel"].verdict is Verdict.PASS


@pytest.mark.usefixtures("lab")
def test_every_node_is_checked(tmp_path, valid_installation, platform, fake):
    nodes = valid_installation["resources"]["nodes"]
    nodes.append({**nodes[0], "name": "pve02"})
    (tmp_path / "installation.yaml").write_text(yaml.safe_dump(valid_installation))
    fake.get_memory = lambda _node: NodeMemory(15914, 12046)
    fake.get_storage = lambda *_names: None

    checks = check(platform)

    assert checks["memory of pve02"].verdict is Verdict.PASS
    assert checks["templates of pve02"].verdict is Verdict.FAIL


@pytest.mark.usefixtures("lab")
def test_check_says_how_to_fix_it_only_when_something_is_wrong(platform, fake):
    fake.errors["gateway"] = "cannot reach the gateway's API"

    checks = check(platform)

    assert "networking/opnsense/README.md" in checks["gateway api"].fix
    assert checks["tunnel"].fix == ""


@pytest.mark.usefixtures("lab")
def test_platform_of_this_machine_needs_its_credentials(monkeypatch):
    for name in ("PROXMOX_VE_ENDPOINT", "OPNSENSE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", "")

    checks = {check.name: check for check in service.check_environment()}

    assert "PROXMOX_VE_ENDPOINT is not set" in checks["proxmox api"].detail
    assert "OPNSENSE_URL is not set" in checks["gateway api"].detail
    assert checks["routes"].verdict is Verdict.UNKNOWN


@pytest.mark.usefixtures("lab")
def test_storage_is_judged_by_the_installations_own_policy(tmp_path, valid_installation, platform):
    valid_installation["resources"]["storage_policy"] = {"min_free_percent": 60}
    path = tmp_path / "installation.yaml"  # the one the lab uses
    path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")

    assert check(platform)["storage of pve01"].verdict is Verdict.WARN
