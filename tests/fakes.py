"""An imaginary lab behind the engine's ports, shared by the tests of its operations."""

import json
from dataclasses import replace

from adlab.engine.ports import (
    BootstrapCredentials,
    HostIdentity,
    Inventory,
    InventoryItem,
    Pin,
    VmFacts,
)
from adlab.engine.runs import RunRegistry


class FakeLab:
    """Both ports over one imaginary lab; it records what the engine asked, in order."""

    RUN_ID = "lab-local-01-0001"
    BOOT_PASSWORD = "Boot-Hunter2"  # noqa: S105  # a made-up value

    def __init__(self, root):
        self.root = root
        self.calls = []
        self.vms = ()  # what the run's Terraform state holds
        self.others = []  # what else exists at the provider
        self.unseen_disks = ()  # VMs whose left-over disks the engine may not list
        self.owner = None  # the run its VMs are tagged with
        self.rebuilt = frozenset({"dc01", "app01", "ws01"})
        self.errors = {}  # the call -> the errors its next calls raise, in order
        self.changed_vms = {}  # VM name -> what differs from its definition
        self.changed_hosts = {}  # host name -> what differs from a healthy answer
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
        self.definition = json.loads((run_dir / "run.auto.tfvars.json").read_text())
        self.owner = self.definition["run_id"]
        self._destroying = False
        self._call("plan", log)
        return self.rebuilt

    def plan_destruction(self, run_dir, log):  # noqa: ARG002  # the port's signature
        self._destroying = True
        self._call("plan destruction", log)

    def apply(self, run_dir, log):  # noqa: ARG002
        if self._destroying:
            self._call("destroy", log)
            self.vms = ()
            return
        self.vms = ("qemu/1001", "qemu/1002")  # what a failure half-way leaves
        self._call("apply", log)
        self.vms = ("qemu/1001", "qemu/1002", "qemu/1003")
        self.rebuilt = frozenset()

    def list_vms(self, run_dir):  # noqa: ARG002
        return self.vms

    def list_defined_vms(self, run_dir):
        definition = json.loads((run_dir / "run.auto.tfvars.json").read_text())
        return tuple(f"qemu/{vm['vm_id']}" for vm in definition["vms"].values())

    def take_inventory(self, vms):  # noqa: ARG002
        tags = frozenset({"adlab", f"run-{self.owner}"})
        items = (*(InventoryItem(vm, vm, tags) for vm in self.vms), *self.others)
        return Inventory(items, self.unseen_disks)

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
        )
        names = self.definition["vms"]
        return {name: replace(member, **self.changed_hosts.get(name, {})) for name in names}

    def list_pins(self, *_run_dir):
        return (Pin("a-tool", "1.2.3", "1.2.3"),)

    def discard_state(self, run_dir):  # noqa: ARG002
        self._call("discard state")

    def get_credentials(self, run_dir):  # noqa: ARG002
        names = dict.fromkeys(("dc01", "app01", "ws01"), self.BOOT_PASSWORD)
        return BootstrapCredentials(names, "dsrm-Hunter2")

    def remove_bootstrap_media(self, run_id, vms, log):
        assert run_id == self.owner
        assert [vm.name for vm in vms] == ["dc01", "app01", "ws01"]
        self._call("remove media", log)

    def run_playbook(self, playbook, run_dir, variables, log):
        self.variables = dict(variables)
        self.secret_files = sorted(path.name for path in (run_dir / "secrets").iterdir())
        self._call(playbook, log)

    @property
    def state(self):
        return self.record.state

    @property
    def record(self):
        return RunRegistry(self.root).get(self.RUN_ID)
