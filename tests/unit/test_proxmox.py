"""The Proxmox adapter: taking the first-boot drive, which holds a password, out of the VMs."""

import json
from http.client import HTTPException
from ipaddress import IPv4Interface
from urllib.parse import parse_qs, urlsplit

import pytest

from adlab.engine.compiler import CompiledVm
from adlab.engine.ports import Bridge, InventoryItem, VmFacts
from adlab.errors import ProviderError
from adlab.models.family import ImageTemplate, Segment
from adlab.providers.proxmox import ProxmoxProvisioner
from adlab.providers.proxmox_api import ProxmoxApi

RUN_ID = "lab-local-01-0001"
TOKEN = "adlab@pve!terraform=0000-abcd"  # noqa: S105  # a made-up token


class FakeProxmox:
    """The API's rules that matter here: a change to a running VM waits for a power cycle."""

    def __init__(self):
        self.vms = {}
        self.hidden_vms = set()  # they exist, but the token has no rights on them
        self.disks = {}  # volume -> the VM id in its name
        self.disk_rights = set()  # ids whose disks the token may see without a VM in the pool
        self.bridge = {"iface": "vmbr1", "bridge_ports": ""}
        self.vlan_interfaces = []
        self.unstoppable = set()  # ids of the VMs that refuse to stop
        self.requests = []
        self.task_result = "OK"
        self.power_cycle_works = True
        self.status = 200
        self.refused = None  # the status of the current answer only
        self.body = None  # raw bytes to answer with, instead of the data

    def add_vm(self, vm_id, **config):
        defaults = {
            "tags": f"adlab;role-dc;run-{RUN_ID}",
            "scsi0": f"local-lvm:vm-{vm_id}-disk-0,size=50G",
            "ide0": f"local-lvm:vm-{vm_id}-cloudinit,media=cdrom,size=4M",
            "ide2": "none,media=cdrom",
            "cipassword": "**********",
        }
        kept = {k: v for k, v in {**defaults, **config}.items() if v is not None}
        self.vms[vm_id] = {"config": kept, "pending": set()}

    def answer(self, method, path, form):
        url = urlsplit(path)
        self.requests.append((method, url.path.removeprefix("/api2/json/nodes/pve01/"), form))
        parts = url.path.split("/")
        lists = {
            "resources": self.list_resources,
            "nextid": self.check_id,
            "permissions": self.list_rights,
            "content": self.list_volumes,
            "network": self.list_interfaces,
        }
        if parts[-1] in lists:
            query = parse_qs(url.query)
            return lists[parts[-1]](*(query[name][0] for name in query))
        if "tasks" in parts:
            return {"status": "stopped", "exitstatus": self.task_result}
        vm = self.vms[int(parts[6])]
        if method == "POST":
            return self.change_power(parts[-1], int(parts[6]))
        if method == "PUT":
            vm["pending"] |= {*form["delete"].split(",")}
            return None
        running = parse_qs(url.query).get("current") == ["1"]
        hidden = set() if running else vm["pending"]
        return {k: v for k, v in vm["config"].items() if k not in hidden}

    def change_power(self, change, vm_id):
        vm = self.vms[vm_id]
        if change == "stop" and vm_id in self.unstoppable:
            self.refused = 500
        elif change == "stop":
            vm["status"] = "stopped"
        elif self.power_cycle_works:
            vm["config"] = {k: v for k, v in vm["config"].items() if k not in vm["pending"]}
        return f"UPID:pve01:{vm_id}"

    def sees_disks(self, vm_id):
        return vm_id in self.vms or vm_id in self.disk_rights

    def check_id(self, vm_id):
        if int(vm_id) in {*self.vms, *self.hidden_vms}:
            self.refused = 400
        return vm_id

    def list_rights(self, path):
        vm_id = int(path.removeprefix("/vms/"))
        return {path: {"VM.Config.Disk": 1} if self.sees_disks(vm_id) else {}}

    def list_interfaces(self):
        others = [
            {"iface": "vmbr9", "address": "192.0.2.1"},
            {"iface": "vmbr10.1", "address": "::"},
        ]
        return [*others, *self.vlan_interfaces, *([self.bridge] if self.bridge else [])]

    def list_volumes(self, _content):
        seen = {volume: vm_id for volume, vm_id in self.disks.items() if self.sees_disks(vm_id)}
        return [{"volid": volume, "vmid": vm_id} for volume, vm_id in seen.items()]

    def list_resources(self, kind):
        if kind == "storage":
            storage = {"storage": "local-lvm", "node": "pve01", "content": "rootdir,images"}
            return [storage, {"storage": "local", "node": "pve01", "content": "iso,vztmpl"}]
        return [
            {
                "id": f"qemu/{vm_id}",
                "node": "pve01",
                "status": vm.get("status", "running"),
                "tags": vm["config"].get("tags"),
            }
            for vm_id, vm in self.vms.items()
        ]


class FakeConnection:
    """An ``http.client`` connection to :class:`FakeProxmox`."""

    def __init__(self, proxmox):
        self._proxmox = proxmox
        self.reason = "Permission check failed"

    @property
    def status(self):
        return self._proxmox.refused or self._proxmox.status

    def request(self, method, path, body, headers):
        self._proxmox.headers = headers
        self._proxmox.refused = None
        form = {key: values[0] for key, values in parse_qs(body or "").items()}
        self._answer = self._proxmox.answer(method, path, form)

    def getresponse(self):
        return self

    def read(self):
        return self._proxmox.body or json.dumps({"data": self._answer}).encode()

    def close(self):
        pass


class ListLog:
    """A phase log kept in memory."""

    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)


def compiled(name, vm_id):
    return CompiledVm(
        name=name,
        role="dc",
        vm_id=vm_id,
        template=ImageTemplate.ws2022_core,
        template_vm_id=9001,
        segment=Segment.identity,
        address=IPv4Interface("10.29.30.10/24"),
        cores=2,
        memory_mb=2048,
        disk_gb=50,
        node="pve01",
    )


DEFINED = ("qemu/1001", "qemu/1002")
OWN_TAGS = frozenset({"adlab", "role-dc", f"run-{RUN_ID}"})
VMS = (compiled("dc01", 1001), compiled("app01", 1002))


@pytest.fixture
def proxmox():
    fake = FakeProxmox()
    for vm in VMS:
        fake.add_vm(vm.vm_id)
    return fake


@pytest.fixture
def provisioner(proxmox, tmp_path):
    api = ProxmoxApi("https://pve.example.test:8006/", TOKEN, lambda: FakeConnection(proxmox))
    return ProxmoxProvisioner(tmp_path, api)


def changes(proxmox):
    return [(method, path, form) for method, path, form in proxmox.requests if method != "GET"]


def test_first_boot_drive_and_password_are_gone_after_a_power_cycle(proxmox, provisioner):
    provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())

    for vm in VMS:
        config = proxmox.vms[vm.vm_id]["config"]
        assert "ide0" not in config
        assert "cipassword" not in config
        assert {"scsi0", "ide2"} <= set(config)  # nothing else is touched


def test_vm_without_the_drive_is_not_restarted(proxmox, provisioner):
    proxmox.add_vm(1001, ide0=None, cipassword=None)

    provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())

    assert {path.split("/")[1] for _, path, _ in changes(proxmox)} == {"1002"}


def test_removal_that_still_waits_for_the_power_cycle_is_finished(proxmox, provisioner):
    # The engine stopped between the deletion and the restart: the running VM has the drive.
    proxmox.vms[1001]["pending"] = {"ide0", "cipassword"}

    provisioner.remove_bootstrap_media(RUN_ID, VMS[:1], ListLog())

    assert "ide0" not in proxmox.vms[1001]["config"]


def test_vm_of_another_run_is_never_changed(proxmox, provisioner):
    # Ownership comes from the tag, never from the id or the name (ADR-0012).
    proxmox.add_vm(1002, tags=f"adlab;run-{RUN_ID}0")

    with pytest.raises(ProviderError, match=f"VM 1002 does not carry the tag run-{RUN_ID}"):
        provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())

    assert changes(proxmox) == []


def test_drive_that_survives_the_power_cycle_is_an_error(proxmox, provisioner):
    proxmox.power_cycle_works = False

    with pytest.raises(ProviderError, match="VM 1001 still has its first-boot drive"):
        provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())


def test_failed_restart_reports_the_task_result(proxmox, provisioner):
    proxmox.task_result = "VM quit/powerdown failed - got timeout"

    with pytest.raises(ProviderError, match="got timeout"):
        provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())


def test_refused_request_names_the_reason_and_never_the_token(proxmox, provisioner):
    proxmox.status = 403

    with pytest.raises(ProviderError, match="403 Permission check failed") as caught:
        provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())

    assert "0000-abcd" not in str(caught.value)


@pytest.mark.parametrize("body", [b"<html>login</html>", b"[]", b'{"data": "text"}'])
def test_unexpected_answer_is_a_provider_error(proxmox, provisioner, body):
    proxmox.body = body

    with pytest.raises(ProviderError, match="unexpected answer"):
        provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())


def test_token_travels_in_the_authorization_header(proxmox, provisioner):
    provisioner.remove_bootstrap_media(RUN_ID, VMS, ListLog())

    assert proxmox.headers["Authorization"] == f"PVEAPIToken={TOKEN}"


@pytest.mark.parametrize("error", [ConnectionRefusedError("refused"), HTTPException("garbled")])
def test_unreachable_api_is_a_provider_error(tmp_path, error):
    def connect():
        raise error

    api = ProxmoxApi("https://pve.example.test:8006/", TOKEN, connect)

    with pytest.raises(ProviderError, match=r"pve\.example\.test"):
        ProxmoxProvisioner(tmp_path, api).remove_bootstrap_media(RUN_ID, VMS, ListLog())


@pytest.mark.parametrize("missing", ["PROXMOX_VE_ENDPOINT", "PROXMOX_VE_API_TOKEN"])
def test_missing_credentials_say_how_to_load_them(tmp_path, monkeypatch, missing):
    monkeypatch.setenv("PROXMOX_VE_ENDPOINT", "https://pve.example.test:8006/")
    monkeypatch.setenv("PROXMOX_VE_API_TOKEN", TOKEN)
    monkeypatch.delenv(missing)

    with pytest.raises(ProviderError, match=f"{missing}.*adlab-secrets env"):
        ProxmoxProvisioner.from_environment(tmp_path)


def test_plain_http_endpoint_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("PROXMOX_VE_ENDPOINT", "http://pve.example.test:8006/")
    monkeypatch.setenv("PROXMOX_VE_API_TOKEN", TOKEN)

    with pytest.raises(ProviderError, match="https"):
        ProxmoxProvisioner.from_environment(tmp_path)


def test_provisioner_knows_its_own_secrets(tmp_path, monkeypatch):
    # Both forms can turn up in an error message: the whole token and its secret half.
    monkeypatch.setenv("PROXMOX_VE_ENDPOINT", "https://pve.example.test:8006/")
    monkeypatch.setenv("PROXMOX_VE_API_TOKEN", TOKEN)

    provisioner = ProxmoxProvisioner.from_environment(tmp_path)

    assert set(provisioner.secrets) == {TOKEN, "0000-abcd"}


def test_inventory_lists_every_vm_with_its_tags(proxmox, provisioner):
    proxmox.add_vm(9001, tags=None)

    assert set(provisioner.take_inventory(DEFINED).items) == {
        InventoryItem("qemu/1001", "qemu/1001", OWN_TAGS),
        InventoryItem("qemu/1002", "qemu/1002", OWN_TAGS),
        InventoryItem("qemu/9001", "qemu/9001", frozenset()),
    }


def test_inventory_lists_the_disks_whose_vm_is_gone(proxmox, provisioner):
    del proxmox.vms[1002]
    proxmox.disk_rights = {1002}
    proxmox.disks = {"local-lvm:vm-1001-disk-0": 1001, "local-lvm:vm-1002-disk-0": 1002}

    inventory = provisioner.take_inventory(DEFINED)

    disks = [item for item in inventory.items if item.ref != item.owner]
    assert disks == [InventoryItem("local-lvm:vm-1002-disk-0", "qemu/1002", frozenset())]
    assert inventory.unseen_disks == ()


def test_inventory_says_which_disks_the_token_may_not_see(proxmox, provisioner):
    # The token's rights come from the pool, and a VM that is gone is in no pool: Proxmox then
    # leaves its disks out of the list, without an error.
    del proxmox.vms[1002]
    proxmox.disks = {"local-lvm:vm-1002-disk-0": 1002}

    inventory = provisioner.take_inventory(DEFINED)

    assert [item.ref for item in inventory.items] == ["qemu/1001"]
    assert inventory.unseen_disks == ("qemu/1002",)


def test_inventory_lists_a_vm_that_the_token_may_not_see(proxmox, provisioner):
    del proxmox.vms[1002]
    proxmox.hidden_vms = {1002}  # outside the pool, as a clone killed half-way may be

    item = InventoryItem("qemu/1002", "qemu/1002", frozenset())
    assert item in provisioner.take_inventory(DEFINED).items


def test_inventory_that_cannot_be_taken_is_an_error(proxmox, provisioner):
    proxmox.status = 500

    with pytest.raises(ProviderError, match="refused"):
        provisioner.take_inventory(DEFINED)


def test_storage_that_holds_no_disks_is_not_asked(proxmox, provisioner):
    # The token may only read the storage the lab uses.
    provisioner.take_inventory(DEFINED)

    asked = [path for _, path, _ in proxmox.requests if path.endswith("content")]
    assert asked == ["storage/local-lvm/content"]


def test_tagged_vms_are_described_as_the_api_shows_them(proxmox, provisioner):
    proxmox.vms.clear()
    hardware = {"cores": 2, "sockets": 1, "memory": "2560", "scsi0": "local-lvm:disk-1,size=60G"}
    proxmox.add_vm(1002, **hardware, net0="virtio=BC:24:11:00:00:01,bridge=vmbr1,firewall=0,tag=20")
    proxmox.add_vm(1003, tags="adlab;run-lab-local-01-0009")

    assert provisioner.list_tagged_vms(RUN_ID) == (
        VmFacts("qemu/1002", True, 2, 2560, 60, ("vmbr1/20",)),
    )


def test_every_nic_of_a_tagged_vm_is_described(proxmox, provisioner):
    proxmox.vms.clear()
    proxmox.add_vm(
        1001, net0="virtio=BC:24:11:00:00:01,bridge=vmbr1,tag=30", net1="e1000,bridge=vmbr0"
    )

    assert provisioner.list_tagged_vms(RUN_ID)[0].networks == ("vmbr1/30", "vmbr0")


@pytest.mark.parametrize(
    ("option", "disk_gb"),
    [("local-lvm:d,size=60G", 60), ("local-lvm:d,size=4M", 4 / 1024), ("none", None), (None, None)],
)
def test_system_disk_is_measured_in_gigabytes(proxmox, provisioner, option, disk_gb):
    proxmox.vms.clear()
    proxmox.add_vm(1001, scsi0=option)

    assert provisioner.list_tagged_vms(RUN_ID)[0].disk_gb == disk_gb


def test_stopped_vm_is_described_as_stopped(proxmox, provisioner):
    proxmox.vms.clear()
    proxmox.add_vm(1001)
    proxmox.vms[1001]["status"] = "stopped"

    assert not provisioner.list_tagged_vms(RUN_ID)[0].running


# ── containment ─────────────────────────────────────────────────────────────────────────


def test_lab_bridge_without_address_or_port(proxmox, provisioner):  # noqa: ARG001
    assert provisioner.get_lab_bridge("pve01") == Bridge(addresses=(), ports=())


def test_lab_bridge_tells_every_address_and_port(proxmox, provisioner):
    proxmox.bridge |= {"cidr": "10.29.0.2/16", "address6": "fd00::2", "bridge_ports": "nic0 nic1"}

    bridge = provisioner.get_lab_bridge("pve01")

    assert bridge == Bridge(addresses=("10.29.0.2/16", "fd00::2"), ports=("nic0", "nic1"))


@pytest.mark.parametrize(
    "interface", [{"iface": "vmbr1.10"}, {"iface": "lab10", "vlan-raw-device": "vmbr1"}]
)
def test_address_on_one_of_the_bridges_vlans_counts(proxmox, provisioner, interface):
    """The hypervisor would be a neighbour of that segment's VMs, past the gateway."""
    proxmox.vlan_interfaces = [{**interface, "cidr": "10.29.10.9/24"}]

    assert provisioner.get_lab_bridge("pve01").addresses == ("10.29.10.9/24",)


def test_lab_bridge_the_token_cannot_see_is_not_an_empty_one(proxmox, provisioner):
    proxmox.bridge = None

    assert provisioner.get_lab_bridge("pve01") is None


def test_only_the_runs_running_vms_are_powered_off(proxmox, provisioner):
    proxmox.add_vm(1001)
    proxmox.add_vm(1002)
    proxmox.add_vm(1003, tags="adlab;run-another-0001")
    proxmox.vms[1002]["status"] = "stopped"

    provisioner.power_off(RUN_ID, ListLog())

    stopped = [path for _method, path, _form in proxmox.requests if path.endswith("status/stop")]
    assert stopped == ["qemu/1001/status/stop"]


def test_vm_that_refuses_to_stop_does_not_spare_the_others(proxmox, provisioner):
    proxmox.add_vm(1001)
    proxmox.add_vm(1002)
    proxmox.unstoppable.add(1001)

    with pytest.raises(ProviderError, match="qemu/1001"):
        provisioner.power_off(RUN_ID, ListLog())

    assert proxmox.vms[1002]["status"] == "stopped"


def test_every_vm_is_told_to_stop_before_any_is_waited_for(proxmox, provisioner):
    """One that hangs would otherwise leave the others running until it times out."""
    proxmox.add_vm(1001)
    proxmox.add_vm(1002)

    provisioner.power_off(RUN_ID, ListLog())

    steps = [path.split("/")[0] for _method, path, _form in proxmox.requests if "status" in path]
    assert steps == ["qemu", "qemu", "tasks", "tasks"]


def test_vm_that_cannot_be_powered_off_is_an_error(proxmox, provisioner):
    proxmox.add_vm(1001)
    proxmox.task_result = "timeout"

    with pytest.raises(ProviderError, match="timeout"):
        provisioner.power_off(RUN_ID, ListLog())
