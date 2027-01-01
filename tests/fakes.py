"""An imaginary lab behind the engine's ports, shared by the tests of its operations."""

import json
import stat
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from adlab.engine.ports import (
    BlockedLog,
    BootstrapCredentials,
    Bridge,
    CheckAnswer,
    DocumentRead,
    HostActivity,
    HostIdentity,
    InventoryItem,
    NodeMemory,
    Pin,
    ProbeReport,
    ScenarioAnswers,
    Stage,
    StorageSpace,
    TunnelEndpoint,
    VmFacts,
)
from adlab.engine.runs import RunRegistry
from adlab.errors import ProviderError
from adlab.service.vault import RunVault
from tests.templates import NAMES, TEMPLATES, describe_windows

STUDENT = "10.220.0.10"
PROBES_DIR = "probes"  # a run's containment probes have a definition and a state of their own

# So long that no time and no digest has these digits by chance: for a test that says "the seed is
# not in here".
SEED = 829_140_517_263


class FakeSealer:
    """An imitation of the controller's key: nothing it seals can be read by looking at it."""

    def __init__(self):
        self.is_broken = False
        self.corrupts = False

    def seal(self, content):
        if self.is_broken:
            raise ProviderError("no key")
        return b"age-encryption.org/v1\n" + bytes(byte ^ 0x5A for byte in content)

    def unseal(self, sealed):
        if self.is_broken:
            raise ProviderError("no key")
        header, _, content = sealed.partition(b"\n")
        assert header == b"age-encryption.org/v1"
        return bytes(byte ^ 0x5A for byte in content) + (b"?" if self.corrupts else b"")


class FakeLab:
    """Every port over one imaginary lab; it records what the engine asked, in order."""

    RUN_ID = "lab-local-01-0001"
    BOOT_PASSWORD = "Boot-Hunter2"  # noqa: S105  # a made-up value

    def __init__(self, root):
        self.root = root
        self.calls = []
        self.sealer = FakeSealer()
        self.instructor = FakeSealer()
        self.alarms = {}  # when each run's engagement ends by itself
        self.windows = {}  # what was asked about -> between which moments
        self.vms = ()  # what the run's Terraform state holds
        self.probes = ()  # what the state of its containment probes holds
        self.open_addresses = set()  # what the lab reaches and should not
        self.others = []  # what else exists at the provider
        self.unseen_disks = ()  # VMs whose disks the provider does not say it deleted
        self.owner = None  # the run its VMs are tagged with
        self.templates = {vm_id: dict(settings) for vm_id, settings in TEMPLATES.items()}
        self.rebuilt = frozenset({"dc01", "app01", "ws01"})
        self.errors = {}  # the call -> the errors its next calls raise, in order
        self.changed_vms = {}  # VM name -> what differs from its definition
        self.changed_hosts = {}  # host name -> what differs from a healthy answer
        self.scenario_problem = ""  # what its family's own checks find wrong
        self.application = CheckAnswer(passed=True, evidence="it works")
        self.exposure = CheckAnswer(passed=True, evidence="gone")  # what the retest finds
        self.asked = {}  # playbook -> the variables it got the last time
        self.used_by_others = (0, 0)  # MiB of memory and GiB of disk that are not the run's
        self.storage_works = True
        self.admin_path_is_open = False
        self.student = None  # whose key the gateway lets in, and where to
        self.on_playbook = lambda _playbook: None  # what else happens while a playbook runs
        self.variables = {}
        self.said = ""
        self._destroying = False

    def _call(self, name, log=None):
        self.calls.append(name)
        if log is not None:
            log.write(f"{name} {self.said}")
        if self.errors.get(name):
            raise self.errors[name].pop(0)

    def plan(self, run_dir, log):
        self._destroying = False
        if run_dir.name == PROBES_DIR:
            self.owner = self._read_definition(run_dir)["run_id"]
            return frozenset()
        self.definition = self._read_definition(run_dir)
        self.owner = self.definition["run_id"]
        self._call("plan", log)
        return self.rebuilt

    def plan_destruction(self, run_dir, log):
        self._destroying = True
        if run_dir.name != PROBES_DIR:
            self._call("plan destruction", log)

    def apply(self, run_dir, log):
        if run_dir.name == PROBES_DIR:
            self._apply_probes(run_dir, log)
            return
        if self._destroying:
            self._call("destroy", log)
            self.vms = ()
            return
        self.vms = ("qemu/1001", "qemu/1002")  # what a failure half-way leaves
        self._call("apply", log)
        self.vms = ("qemu/1001", "qemu/1002", "qemu/1003")
        self.rebuilt = frozenset()

    def _apply_probes(self, run_dir, log):
        if self._destroying:
            self._call("destroy probes", log)
            self.probes = ()
            return
        self.probes = self.list_defined_vms(run_dir)
        self._call("create probes", log)

    def _read_definition(self, run_dir):
        return json.loads((run_dir / "run.auto.tfvars.json").read_text())

    def list_vms(self, run_dir):
        return self.probes if run_dir.name == PROBES_DIR else self.vms

    def list_defined_vms(self, run_dir):
        vms = self._read_definition(run_dir)["vms"].values()
        return tuple(f"qemu/{vm['vm_id']}" for vm in vms)

    def take_inventory(self, vms):  # noqa: ARG002
        tags = frozenset({"adlab", f"run-{self.owner}"})
        return (*(InventoryItem(vm, vm, tags) for vm in (*self.vms, *self.probes)), *self.others)

    def list_unseen_disks(self, vms, since):  # noqa: ARG002
        self.asked_since = since
        return self.unseen_disks

    def list_tagged_vms(self, run_id):
        self._call("describe VMs")
        assert run_id == self.owner
        return tuple(
            replace(
                VmFacts(
                    ref=f"qemu/{vm['vm_id']}",
                    running=True,
                    cores=vm["cores"],
                    memory_mb=vm["memory_mb"],
                    disk_gb=vm["disk_gb"],
                    networks=(f"vmbr1/{vm['vlan_id']}",),
                ),
                **self.changed_vms.get(name, {}),
            )
            for name, vm in self.definition["vms"].items()
        )

    def get_memory(self, node):
        """Answer like pve01 on 2026-12-27: a run's VMs hold all their memory."""
        assert node == "pve01"
        if self.errors.get("measure memory"):
            raise self.errors["measure memory"].pop(0)
        return NodeMemory(15914, 12046 - self.used_by_others[0] - (8704 if self.vms else 0))

    def get_storage(self, node, storage):
        assert (node, storage) == ("pve01", "local-lvm")
        free = 70.1 - self.used_by_others[1] - (13.2 if self.vms else 0)
        return StorageSpace(130.3, free, accepts_disks=self.storage_works)

    def find_template(self, node, vm_id):
        return self.templates.get(vm_id) if node == "pve01" else None

    def get_lab_bridge(self, node):
        assert node == "pve01"
        if self.errors.get("describe bridge"):
            raise self.errors["describe bridge"].pop(0)
        return Bridge(addresses=(), ports=())

    def power_off(self, run_id, log):
        assert run_id == self.owner
        self._call("power off", log)

    def create_key(self, directory):
        (directory / "key").write_text("a private key")
        return "ssh-ed25519 AAAA"

    def probe(self, address, directory, packets):
        """Answer like a gateway that lets the lab reach itself, and what the test opened."""
        assert (directory / "key").exists()
        self._call(f"probe {address}")
        inside = {f"10.29.{vlan}" for vlan in (10, 20, 30)}
        answers = {}
        for packet in packets:
            segment, _, host = str(packet.address).rpartition(".")
            allowed = segment in inside and (host != "1" or packet.protocol == "icmp")
            answers[packet] = allowed or str(packet.address) in self.open_addresses
        return ProbeReport(answers, ())

    def collect_identity(self, run_dir, log):
        self._call("collect identity", log)
        users = json.loads((run_dir / "identities.json").read_text(encoding="utf-8"))["users"]
        domain = self.definition["dns_domain"]
        member = HostIdentity(
            domain=domain,
            domain_addresses=tuple(self.definition["dns_servers"]),
            domain_controllers=(f"dc01.{domain}",),
            clock_offset_seconds=0.0,
            secure_channel=True,
            failed_dcdiag=(),
            users=tuple(user["sam"] for user in users),
            assessor_logs_on=True,
            assessor_groups=("SG-EXTERNAL",),
        )
        names = self.definition["vms"]
        return {name: replace(member, **self.changed_hosts.get(name, {})) for name in names}

    def collect_answers(self, playbook, run_dir, variables, log):  # noqa: ARG002
        self.asked[playbook] = dict(variables)
        self._call(f"collect answers {playbook} {variables['adlab_variant']}", log)
        if playbook.startswith("retest"):
            assert self.admin_path_is_open
            return ScenarioAnswers({}, {}, exposure={"exposure": self.exposure})
        artifact = CheckAnswer(passed=not self.scenario_problem, evidence=self.scenario_problem)
        return ScenarioAnswers(
            {"application": self.application}, {"artifact": artifact}, ("gmsa-web",)
        )

    def collect_activity(self, run_dir, opened_at, closed_at, log):  # noqa: ARG002
        assert self.admin_path_is_open
        self.windows["activity"] = (opened_at, closed_at)
        self._call("collect activity", log)
        read = DocumentRead("POLARIS\\svc-example", is_system=False, source=STUDENT, count=3)
        names = ("svc-example", "gmsa-web$", "Contracts")
        hosts = {name: HostActivity(names) for name in self.definition["vms"]}
        return hosts | {"app01": HostActivity(names, reads=(read,), covers_window=True)}

    def list_pins(self, *_run_dir):
        return (Pin("a-tool", "1.2.3", "1.2.3"),)

    def open_admin_path(self):
        self.admin_path_is_open = True  # half-way is open too
        self._call("open admin path")

    def close_admin_path(self):
        self._call("close admin path")
        self.admin_path_is_open = False

    def authorize(self, public_key, networks):
        assert not self.admin_path_is_open
        self.student = (public_key, sorted(map(str, networks)))  # half-way is open too
        self._call("authorize")
        return TunnelEndpoint(public_key="the-gateways-key", address="192.0.2.241:51820")

    def revoke(self):
        self._call("revoke")
        self.student = None

    def list_blocked(self, since, until):
        self.windows["blocked"] = (since, until)
        self._call("list blocked")
        return BlockedLog(is_complete=True, blocked=())

    def set(self, run_id, at):
        self._call("set alarm")
        self.alarms[run_id] = at

    def cancel(self, run_id):
        self.alarms.pop(run_id, None)

    def discard_state(self, run_dir):
        if run_dir.name != PROBES_DIR:
            self._call("discard state")

    def get_credentials(self, run_dir):  # noqa: ARG002
        names = dict.fromkeys(("dc01", "app01", "ws01"), self.BOOT_PASSWORD)
        return BootstrapCredentials(names, "dsrm-Hunter2")

    def remove_bootstrap_media(self, run_id, vms, log):
        assert run_id == self.owner
        assert [vm.name for vm in vms] == ["dc01", "app01", "ws01"]
        self._call("remove media", log)

    def run_playbook(self, playbook, run_dir, variables, log):
        self.variables = self.asked[playbook] = dict(variables)
        self.on_playbook(playbook)
        secrets = sorted((run_dir / "secrets").iterdir())
        self.secret_files = {path.name: stat.S_IMODE(path.stat().st_mode) for path in secrets}
        self.secret_directory = stat.S_IMODE((run_dir / "secrets").stat().st_mode)
        self._call(playbook, log)

    def set_state(self, *states):
        """Move the record through some states, or leave it as a killed process would."""
        path = self.root / self.RUN_ID / "run.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["history"] += [{**document["history"][-1], "state": state} for state in states]
        document["state"] = states[-1]
        path.write_text(json.dumps(document), encoding="utf-8")

    def read_confidential(self, name, run_id=RUN_ID, root=None):
        """Read a file of a run that is sealed at rest, or ``None`` if there is none."""
        run_dir = (root or self.root) / run_id
        path = run_dir / name
        if path.exists():  # an operation is using it
            return path.read_text(encoding="utf-8")
        with RunVault(self.sealer).opened(run_dir):
            return path.read_text(encoding="utf-8") if path.exists() else None

    @property
    def state(self):
        return self.record.state

    @property
    def record(self):
        return RunRegistry(self.root).get(self.RUN_ID)


MEDIA = {
    "SERVER_EVAL_x64FRE_en-us_ws2022.iso",
    "Win11_26H2_Enterprise_Eval_en-us.iso",
    "virtio-win-0.1.285.iso",
}


class FakeImages:
    """A node's media and templates, and the Packer that makes them; it notes what it was asked."""

    NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)

    def __init__(self):
        self.templates = {vm_id: dict(settings) for vm_id, settings in TEMPLATES.items()}
        self.media = set(MEDIA)
        self.calls = []
        self.builds = []
        self.obstacles = ()
        self.errors = {}  # the call -> the error it raises
        self.leftover = {}  # what a release build forgets in the template
        self.loses_the_base = False

    def _call(self, name):
        self.calls.append(name)
        if name in self.errors:
            raise self.errors[name]

    def find_template(self, node, vm_id):
        return dict(self.templates[vm_id]) if node == "pve01" and vm_id in self.templates else None

    def list_media(self, node):
        assert node == "pve01"
        return frozenset(self.media)

    def verify_medium(self, node, medium):
        assert node == "pve01"
        self._call(f"verify {medium.name}")

    def attach_to_lab(self, node, vm_id):
        assert node == "pve01"
        self._call(f"attach {vm_id}")
        nic = self.templates[vm_id]["net0"].partition(",")[0]
        self.templates[vm_id]["net0"] = f"{nic},bridge=vmbr1,firewall=0,link_down=1"

    def destroy_template(self, node, vm_id):
        assert node == "pve01"
        self._call(f"destroy {vm_id}")
        del self.templates[vm_id]

    def list_obstacles(self):
        return self.obstacles

    def list_secrets(self):
        return ("Build-Hunter2",)

    def get_commit(self):
        return "e3abf3b"

    def build(self, build, log):
        self.builds.append(build)
        log.write("the password is Build-Hunter2")
        self._call(f"build {build.directory} {build.stage}")
        is_base = build.stage is Stage.BASE
        if is_base and self.loses_the_base:
            return
        vm_id = int(build.variables["base_vm_id" if is_base else "vm_id"])
        image = NAMES[vm_id - vm_id % 10 + 1]
        name = f"tpl-{image}-{'base' if is_base else build.variables['image_revision']}"
        settings = describe_windows(vm_id, name, 64)
        built = self.NOW if is_base else self.NOW + timedelta(hours=1)
        settings["description"] = f"Built by Packer on {built:%Y-%m-%dT%H:%M:%SZ}"
        nic = settings["net0"].partition(",")[0]
        settings["net0"] = f"{nic},bridge=vmbr0,firewall=0"
        self.templates[vm_id] = {**settings, **({} if is_base else self.leftover)}
