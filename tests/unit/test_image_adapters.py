"""The adapters behind the images: Proxmox's API and Packer."""

import json
import os
import shutil
from urllib.parse import parse_qsl

import pytest

from adlab.engine.ports import ImageBuild, Stage
from adlab.errors import ProviderError
from adlab.models.image import Source
from adlab.providers import proxmox_api
from adlab.providers.packer import Packer
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.proxmox_images import ProxmoxImages
from tests.templates import TEMPLATES

ENDPOINT = "https://pve01.example.test:8006"
ISO = Source(name="windows.iso", digest=f"sha256:{'a' * 64}")
TASK = "UPID:pve01:0:0:0:task:x:root@pam:"
NODE = "/nodes/pve01"

# ── Proxmox ─────────────────────────────────────────────────────────────────────────────


class FakeNode:
    """A node's API: its templates, its ISO images and the tasks it was asked for."""

    def __init__(self):
        self.configs = {vm_id: dict(settings) for vm_id, settings in TEMPLATES.items()}
        self.requests = []
        self.exit_status = "OK"

    def answer(self, method, path, form):
        self.requests.append((method, path, form))
        if path == "/cluster/resources?type=vm":
            return [
                {"id": f"qemu/{i}", "node": "pve01", "name": c["name"], "template": 1}
                for i, c in self.configs.items()
            ]
        if path == f"{NODE}/storage/local/content?content=iso":
            return [{"volid": "local:iso/windows.iso", "size": 1, "content": "iso"}]
        if path.startswith(f"{NODE}/tasks/"):
            return {"status": "stopped", "exitstatus": self.exit_status}
        if path.endswith("/config?current=1"):
            # Proxmox answers numbers as numbers.
            settings = self.configs[int(path.split("/")[4])]
            return {k: int(v) if len(v) < 6 and v.isdigit() else v for k, v in settings.items()}
        if method == "PUT":
            self.configs[int(path.split("/")[4])].update(form)
            return None
        return TASK


class FakeConnection:
    reason = ""
    status = 200

    def __init__(self, node):
        self._node = node

    def request(self, method, path, body, _headers):
        form = dict(parse_qsl(body, keep_blank_values=True)) if body else {}
        self._data = self._node.answer(method, path.removeprefix("/api2/json"), form)

    def getresponse(self):
        return self

    def read(self):
        return json.dumps({"data": self._data}).encode()

    def close(self):
        pass


@pytest.fixture
def node():
    return FakeNode()


@pytest.fixture
def images(node):
    return ProxmoxImages(ProxmoxApi(ENDPOINT, "a-token", lambda: FakeConnection(node)))


def test_template_is_described_with_every_setting_as_text(images):
    assert images.find_template("pve01", 9001) == TEMPLATES[9001]


@pytest.mark.parametrize(("name", "vm_id"), [("pve01", 9012), ("pve02", 9001)])
def test_template_that_is_not_on_the_node_is_not_found(images, name, vm_id):
    assert images.find_template(name, vm_id) is None


def test_media_are_listed_by_name(images):
    assert images.list_media("pve01") == {"windows.iso"}


def test_medium_is_verified_where_it_is_without_a_download(images, node):
    images.verify_medium("pve01", ISO)

    method, path, form = node.requests[0]
    assert (method, path) == ("POST", f"{NODE}/storage/local/download-url")
    assert form == {
        "content": "iso",
        "filename": "windows.iso",
        "checksum": "a" * 64,
        "checksum-algorithm": "sha256",
        # Proxmox wants a URL, and asks for it only if the file is not there.
        "url": "https://media.invalid/windows.iso",
    }


def test_medium_with_another_checksum_is_an_error(images, node):
    node.exit_status = "checksum mismatch: got 'b' != expect 'a', aborting"

    with pytest.raises(ProviderError, match=r"windows.iso.*checksum mismatch"):
        images.verify_medium("pve01", ISO)


def test_nic_moves_to_the_lab_and_keeps_its_address(images, node):
    node.configs[9001]["net0"] = "virtio=02:00:00:00:90:01,bridge=vmbr0,firewall=0"

    images.attach_to_lab("pve01", 9001)

    assert node.requests[-1] == (
        "PUT",
        f"{NODE}/qemu/9001/config",
        {"net0": "virtio=02:00:00:00:90:01,bridge=vmbr1,firewall=0,link_down=1"},
    )


@pytest.mark.parametrize("nic", ["", "bridge=vmbr0", "virtio,bridge=vmbr0"])
def test_nic_nobody_understands_is_left_alone(images, node, nic):
    node.configs[9001]["net0"] = nic

    with pytest.raises(ProviderError, match="net0"):
        images.attach_to_lab("pve01", 9001)

    assert {method for method, *_ in node.requests} == {"GET"}


def test_template_is_destroyed_with_its_disks(images, node):
    images.destroy_template("pve01", 9001)

    assert node.requests[0][:2] == (
        "DELETE",
        f"{NODE}/qemu/9001?purge=1&destroy-unreferenced-disks=1",
    )


def test_destruction_that_fails_is_an_error(images, node):
    node.exit_status = "base volume is still in use by linked clones"

    with pytest.raises(ProviderError, match="linked clones"):
        images.destroy_template("pve01", 9001)


# ── the administrator's session ─────────────────────────────────────────────────────────


class FakeSessions:
    """An API that gives numbered tickets and takes the last one as a password."""

    def __init__(self):
        self.passwords = []
        self.cookies = []

    def connect(self):
        return self

    status, reason = 200, ""

    def request(self, _method, path, body, headers):
        self._data = {"version": "9.3.1"}
        if path.endswith("/access/ticket"):
            self.passwords.append(dict(parse_qsl(body))["password"])
            number = len(self.passwords)
            self._data = {"ticket": f"ticket-{number}", "CSRFPreventionToken": f"csrf-{number}"}
        else:
            self.cookies.append(headers["Cookie"])

    def getresponse(self):
        return self

    def read(self):
        return json.dumps({"data": self._data}).encode()

    def close(self):
        pass


def test_session_is_renewed_before_proxmox_forgets_it(monkeypatch):
    """A build takes longer than half a ticket's two hours, and the host is asked again after it."""
    clock = [1000.0]
    monkeypatch.setattr(proxmox_api.time, "monotonic", lambda: clock[0])
    sessions = FakeSessions()
    api = ProxmoxApi.sign_in(ENDPOINT, "root@pam", "a-password", sessions.connect)

    api.get_version()
    clock[0] += 75 * 60
    api.get_version()
    api.get_version()

    assert sessions.passwords == ["a-password", "ticket-1"]
    assert sessions.cookies == [f"PVEAuthCookie=ticket-{n}" for n in (1, 2, 2)]


# ── Packer ──────────────────────────────────────────────────────────────────────────────

FAKE_PACKER = """#!/bin/sh
echo "$(basename "$PWD"): $*" >>"$FAKE/calls"
echo "$PROXMOX_URL|$PROXMOX_USERNAME|$PROXMOX_TOKEN|$PKR_VAR_build_password" >"$FAKE/environment"
echo "building with $PKR_VAR_build_password"
[ "$1" = "$(cat "$FAKE/fails" 2>/dev/null)" ] && { echo "Error: no space left"; exit 1; }
exit 0
"""
BUILD = ImageBuild("windows-client", Stage.RELEASE, {"vm_id": "9012", "image_revision": "r002"})

needs_sh = pytest.mark.skipif(shutil.which("sh") is None, reason="needs sh")


class ListLog:
    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    directory = tmp_path / "fake"
    directory.mkdir()
    for name in ("packer", "xorriso"):
        (directory / name).write_text(FAKE_PACKER)
        (directory / name).chmod(0o755)
    (tmp_path / "packer/windows-client").mkdir(parents=True)
    monkeypatch.setenv("FAKE", str(directory))
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("PROXMOX_TOKEN", "token-Hunter2")
    monkeypatch.setenv("WINDOWS_BUILD_PASSWORD", "Build-Hunter2")
    return directory


@pytest.fixture
def packer(tmp_path):
    return Packer(tmp_path / "packer", ENDPOINT)


@needs_sh
def test_release_is_built_in_its_directory(fake, packer):
    packer.build(BUILD, ListLog())

    assert (fake / "calls").read_text().splitlines() == [
        "windows-client: init .",
        "windows-client: build -color=false -timestamp-ui -only=release.* "
        "-var=vm_id=9012 -var=image_revision=r002 .",
    ]


@needs_sh
def test_only_a_base_replaces_the_one_there_is(fake, packer):
    packer.build(ImageBuild("windows-client", Stage.BASE, {}), ListLog())

    assert (fake / "calls").read_text().splitlines()[1] == (
        "windows-client: build -color=false -timestamp-ui -only=base.* -force ."
    )


@needs_sh
def test_secrets_go_through_the_environment_and_are_known(fake, packer):
    packer.build(BUILD, ListLog())

    assert (fake / "environment").read_text().strip() == (
        f"{ENDPOINT}/api2/json|packer@pve!packer|token-Hunter2|Build-Hunter2"
    )
    assert "Hunter2" not in (fake / "calls").read_text()
    assert packer.list_secrets() == ("token-Hunter2", "Build-Hunter2")


@needs_sh
def test_failed_build_is_an_error_and_the_log_says_why(fake, packer):
    (fake / "fails").write_text("build")
    log = ListLog()

    with pytest.raises(ProviderError, match="packer build failed"):
        packer.build(BUILD, log)

    assert "Error: no space left" in log.lines


def test_packer_is_ready_only_with_its_tools_and_credentials(fake, packer, monkeypatch):
    assert packer.list_obstacles() == ()

    monkeypatch.delenv("PROXMOX_TOKEN")
    monkeypatch.setenv("WINDOWS_BUILD_PASSWORD", "")
    (fake / "packer").unlink()
    monkeypatch.setenv("PATH", str(fake))

    assert packer.list_obstacles() == (
        "packer is not installed",
        "PROXMOX_TOKEN is not set",
        "WINDOWS_BUILD_PASSWORD is not set",
    )


@needs_sh
def test_commit_of_the_definitions_is_known(packer, tmp_path, monkeypatch):
    git = tmp_path / "packer"
    git.mkdir()
    (git / "git").write_text("#!/bin/sh\necho 'e3abf3b-dirty'\n")
    (git / "git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{git}{os.pathsep}{os.environ['PATH']}")

    assert packer.get_commit() == "e3abf3b-dirty"


def test_checkout_without_git_has_no_commit(packer, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    assert packer.get_commit() == ""
