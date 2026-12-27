"""The Proxmox adapter: taking the first-boot drive, which holds a password, out of the VMs."""

import json
from http.client import HTTPException
from ipaddress import IPv4Interface
from urllib.parse import parse_qs, urlsplit

import pytest

from adlab.engine.compiler import CompiledVm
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
        self.requests = []
        self.task_result = "OK"
        self.power_cycle_works = True
        self.status = 200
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
        if "tasks" in parts:
            return {"status": "stopped", "exitstatus": self.task_result}
        vm = self.vms[int(parts[6])]
        if parts[-1] == "reboot":
            if self.power_cycle_works:
                vm["config"] = {k: v for k, v in vm["config"].items() if k not in vm["pending"]}
            return f"UPID:pve01:{parts[6]}"
        if method == "PUT":
            vm["pending"] |= {*form["delete"].split(",")}
            return None
        running = parse_qs(url.query).get("current") == ["1"]
        hidden = set() if running else vm["pending"]
        return {k: v for k, v in vm["config"].items() if k not in hidden}


class FakeConnection:
    """An ``http.client`` connection to :class:`FakeProxmox`."""

    def __init__(self, proxmox):
        self._proxmox = proxmox
        self.reason = "Permission check failed"

    @property
    def status(self):
        return self._proxmox.status

    def request(self, method, path, body, headers):
        self._proxmox.headers = headers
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
