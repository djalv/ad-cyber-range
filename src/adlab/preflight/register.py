"""Every code a diagnostic can have: what it means, and what can be done about it.

The command line, the service and the assistant read this table and no other. A code is a name that
scripts and issues may cite: one can be added, and none comes to mean something else. Whoever adds a
check or an error adds its entry here.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from adlab.models import Remedy

ACCOUNT = "docs/guides/proxmox-automation-account.md"
ASSISTANT = "docs/guides/assistant.md"
COMMANDS = "docs/guides/command-line.md"
GATEWAY = "networking/opnsense/README.md"
GATES = "docs/acceptance-gates.md"
HOST = "docs/guides/proxmox-host.md"
NETWORK = "docs/network-plan.md"
TUNNEL = "networking/wireguard/README.md"
VERSIONS = "docs/support-matrix.md"


@dataclass(frozen=True)
class Entry:
    """What the register says of one code.

    Attributes:
        title: What an operator calls it.
        impact: What it means if it does not pass, or when it happens.
        remedies: What can be done, the first one first.
    """

    title: str
    impact: str
    remedies: tuple[Remedy, ...]

    @property
    def advice(self) -> str:
        """Where to start, in one line."""
        first = self.remedies[0]
        return f"{first.text} (see {first.guide})" if first.guide else first.text


# What more than one code needs.
_BUILD_IMAGES = Remedy(
    id="build-the-templates",
    text="run adlab install, which builds, checks and records the templates",
    guide=f"{COMMANDS}, Install step by step",
    needs_approval=True,
)
_CHECK_ACCOUNT = Remedy(
    id="check-the-account",
    text="compare the engine's account and its rights with the guide",
    guide=ACCOUNT,
)
_CHECK_GATEWAY_USER = Remedy(
    id="check-the-gateway-user",
    text="check that the gateway is on, and the key of its API user",
    guide=f"{GATEWAY}, The engine's API user",
)
_CHECK_HOST = Remedy(
    id="check-the-host", text="compare the host with the one the guide prepares", guide=HOST
)
_CHECK_NETWORK = Remedy(
    id="check-the-address-plan",
    text="compare the addresses and the bridge with the plan",
    guide=NETWORK,
)
_CHECK_TUNNEL = Remedy(
    id="check-the-tunnel", text="check the controller's own tunnel to the gateway", guide=TUNNEL
)
_DESTROY_RUN = Remedy(
    id="destroy-the-run", text="run adlab destroy and deploy again", needs_approval=True
)
_MEMORY_RIGHT = Remedy(
    id="give-the-right-to-read-memory",
    text="give the account the right to read the node",
    guide=f"{ACCOUNT}, Reading a node's memory",
    needs_approval=True,
)
_READ_LOG = Remedy(
    id="read-the-log", text="read what the step said with adlab logs", guide=COMMANDS
)
_RESUME_RUN = Remedy(
    id="resume-the-run", text="continue with adlab deploy --resume", needs_approval=True
)
_RESTORE_FILES = Remedy(
    id="restore-the-files",
    text="compare the checkout with its branch: git status scenarios/ schemas/",
)
_SEE_RUNS = Remedy(
    id="see-the-runs", text="look at the runs with adlab status and adlab runs", guide=COMMANDS
)
_SETTLE_PLATFORM = Remedy(
    id="finish-the-change",
    text="run again the command that stopped, which continues it",
    guide=f"{COMMANDS}, When a change of the platform stops",
    needs_approval=True,
)
_UPDATE_TOOLS = Remedy(
    id="install-the-tested-versions", text="install the versions that were tested", guide=VERSIONS
)
_WRITE_INSTALLATION = Remedy(
    id="describe-the-installation",
    text="run adlab init on the controller; a machine that only develops needs none",
    guide=f"{COMMANDS}, Describe the installation",
)

REGISTER = MappingProxyType(
    {
        # ── the controller ──────────────────────────────────────────────────────────────
        "check.python-module": Entry(
            "python module",
            "Some commands stop when they need it.",
            (
                Remedy(
                    id="install-the-package",
                    text='run pip install -e ".[dev,tui,assistant,runner]"',
                ),
            ),
        ),
        "check.catalog": Entry("catalog", "No family can be planned.", (_RESTORE_FILES,)),
        "check.installation": Entry(
            "installation", "Nobody knows what this lab runs on.", (_WRITE_INSTALLATION,)
        ),
        "check.platform-changes": Entry(
            "platform changes", "The host or the gateway may be half changed.", (_SETTLE_PLATFORM,)
        ),
        "check.run-files": Entry(
            "files of the runs",
            "The state and the passwords of a run can be read on this machine.",
            (
                Remedy(
                    id="seal-the-files",
                    text="let the operation end, or repeat the one that stopped; both encrypt them",
                    guide=f"{COMMANDS}, What stays of a run",
                    needs_approval=True,
                ),
            ),
        ),
        "check.tools": Entry(
            "tools", "A version nobody tested may build another lab.", (_UPDATE_TOOLS,)
        ),
        "check.tunnel": Entry(
            "tunnel", "The engine cannot reach the machines of a run.", (_CHECK_TUNNEL,)
        ),
        "check.routes": Entry(
            "routes", "Traffic for the lab may take another way out.", (_CHECK_TUNNEL,)
        ),
        "check.dns": Entry("dns", "The host cannot be found by its name.", (_CHECK_HOST,)),
        "check.clock": Entry(
            "clock", "Certificates and the limits of time are judged wrongly.", (_CHECK_HOST,)
        ),
        # ── the host ────────────────────────────────────────────────────────────────────
        "check.proxmox-api": Entry(
            "proxmox api",
            "Nothing can be read or built on the host.",
            (
                Remedy(
                    id="check-the-token",
                    text="check that the host is on, its certificate and the engine's token",
                    guide=f"{ACCOUNT}, The secret store",
                ),
                _UPDATE_TOOLS,
            ),
        ),
        "check.proxmox-rights": Entry(
            "proxmox rights",
            "The engine can do too little to build a run, or more than it should.",
            (_CHECK_ACCOUNT,),
        ),
        "check.proxmox-version": Entry(
            "proxmox version", "The lab was not tested on this version.", (_UPDATE_TOOLS,)
        ),
        "check.topology": Entry(
            "topology", "This version only works on a host with one node.", (_CHECK_HOST,)
        ),
        "check.node": Entry("node", "No run can be built on it.", (_CHECK_HOST,)),
        "check.pool": Entry("pool", "The engine has no place for its machines.", (_CHECK_ACCOUNT,)),
        "check.cpu": Entry("cpu", "Nobody can tell whether a run fits.", (_MEMORY_RIGHT,)),
        "check.node-memory": Entry(
            "memory", "A run may not fit, and is refused.", (_MEMORY_RIGHT, _DESTROY_RUN)
        ),
        "check.node-storage": Entry(
            "storage",
            "The disks of a run may fill the pool.",
            (
                Remedy(
                    id="free-storage",
                    text="free space on the pool, or destroy the run nobody uses",
                    guide="docs/capacity.md",
                    needs_approval=True,
                ),
            ),
        ),
        "check.lab-storage": Entry(
            "storage", "There is no place for the disks of the lab.", (_CHECK_HOST,)
        ),
        "check.node-templates": Entry(
            "templates", "The machines of a run cannot be made.", (_BUILD_IMAGES,)
        ),
        # ── the network ─────────────────────────────────────────────────────────────────
        "check.gateway-api": Entry(
            "gateway api",
            "The access of a student cannot be opened or closed.",
            (_CHECK_GATEWAY_USER,),
        ),
        "check.lab-bridge": Entry(
            "lab bridge", "The lab is not separated from the host's network.", (_CHECK_NETWORK,)
        ),
        "check.address-plan": Entry(
            "address plan", "An address of the lab also exists outside it.", (_CHECK_NETWORK,)
        ),
        # ── the gates of a run ──────────────────────────────────────────────────────────
        "gate.g0": Entry(
            "gate G0", "The run is not the one that was planned.", (_READ_LOG, _DESTROY_RUN)
        ),
        "gate.g1": Entry(
            "gate G1", "The machines or the networks are not as planned.", (_READ_LOG, _DESTROY_RUN)
        ),
        "gate.g2": Entry(
            "gate G2",
            "The lab may reach something outside itself. It stays closed.",
            (
                Remedy(
                    id="find-the-open-way",
                    text="keep the run off and compare the gateway's rules with the plan",
                    guide=GATES,
                ),
                _DESTROY_RUN,
            ),
        ),
        "gate.g3": Entry(
            "gate G3",
            "The domain is not healthy, or the starting account is not an ordinary one.",
            (_READ_LOG, _RESUME_RUN, _DESTROY_RUN),
        ),
        "gate.g4": Entry(
            "gate G4",
            "A service of the client does not work.",
            (_READ_LOG, _RESUME_RUN, _DESTROY_RUN),
        ),
        "gate.g5": Entry(
            "gate G5",
            "The run is not the exercise its variant says.",
            (_READ_LOG, _RESUME_RUN, _DESTROY_RUN),
        ),
        # ── what stops a command or a step ──────────────────────────────────────────────
        "error.unexpected": Entry("error", "The operation stopped.", (_READ_LOG,)),
        "error.system": Entry(
            "file or system error",
            "A file could not be read or written on the controller.",
            (
                Remedy(
                    id="check-the-disk",
                    text="check the free space and who owns the directory of the runs",
                ),
            ),
        ),
        "error.interrupted": Entry(
            "interrupted",
            "A person or the system stopped it half-way.",
            (_RESUME_RUN, _DESTROY_RUN),
        ),
        "error.catalog": Entry("catalog", "No family can be planned.", (_RESTORE_FILES,)),
        "error.schema": Entry("schema", "No document can be checked.", (_RESTORE_FILES,)),
        "error.manifest": Entry(
            "manifest",
            "The family cannot be planned.",
            (Remedy(id="validate-the-manifest", text="run adlab validate, which names the line"),),
        ),
        "error.version": Entry(
            "version",
            "A newer adlab wrote this, and this one does not read it.",
            (Remedy(id="update-the-code", text="update the checkout on the controller"),),
        ),
        "error.installation": Entry(
            "installation", "Nobody knows what this lab runs on.", (_WRITE_INSTALLATION,)
        ),
        "error.run": Entry("run", "The run was not found or not read.", (_SEE_RUNS,)),
        "error.run-state": Entry(
            "state of the run", "The run is not in a state that allows it.", (_SEE_RUNS,)
        ),
        "error.run-locked": Entry(
            "another operation",
            "Nothing was done: another operation is at work.",
            (
                Remedy(
                    id="wait", text="wait for the other operation to end, and repeat the command"
                ),
            ),
        ),
        "error.plan": Entry(
            "plan",
            "The family does not fit this installation as it is described.",
            (
                Remedy(
                    id="see-the-plan",
                    text="run adlab plan, which says what the family needs and changes nothing",
                    guide=COMMANDS,
                ),
            ),
        ),
        "error.assistant-off": Entry(
            "assistant",
            "No AI client gets an answer.",
            (
                Remedy(
                    id="turn-the-assistant-on",
                    text="read what would leave the controller, and agree: adlab assistant setup",
                    guide=ASSISTANT,
                    needs_approval=True,
                ),
            ),
        ),
        "error.assistant-config": Entry(
            "client of the assistant",
            "The client does not know how to start the server, or still does.",
            (
                Remedy(
                    id="edit-the-clients-file",
                    text="change the client's configuration by hand; adlab assistant setup "
                    "without --config prints what belongs in it",
                    guide=ASSISTANT,
                ),
            ),
        ),
        "error.approval": Entry(
            "approval",
            "Nothing was started: no person allowed exactly this, now.",
            (
                Remedy(
                    id="ask-and-approve-again",
                    text="have the client ask again, and look at the plan at the terminal: "
                    "adlab approve, with the new request",
                    guide=ASSISTANT,
                    needs_approval=True,
                ),
            ),
        ),
        "error.plan-blocked": Entry(
            "plan",
            "It cannot be asked for, and not be approved either.",
            (
                Remedy(
                    id="remove-what-blocks-the-plan",
                    text="solve each blocker of get_plan first; adlab doctor shows the same checks",
                    guide=ASSISTANT,
                ),
            ),
        ),
        "error.plan-changed": Entry(
            "plan",
            "What was looked at is not what would be done now.",
            (
                Remedy(
                    id="plan-again",
                    text="make the plan again, and look at what changed before approving it",
                    guide=ASSISTANT,
                ),
            ),
        ),
        "error.capacity": Entry(
            "capacity",
            "The host has no room for the run.",
            (
                Remedy(
                    id="choose-a-smaller-family",
                    text="see in adlab catalog which families fit",
                    guide="docs/capacity.md",
                ),
                _DESTROY_RUN,
            ),
        ),
        "error.image": Entry("image", "The machines of a run cannot be made.", (_BUILD_IMAGES,)),
        "error.report": Entry(
            "report",
            "The report was not taken, and nothing was compared.",
            (
                Remedy(
                    id="correct-the-report",
                    text="correct what the message names, and hand it in again",
                    guide="docs/evaluation.md",
                ),
            ),
        ),
        "error.request": Entry(
            "request",
            "Nothing was asked of the platform.",
            (
                Remedy(
                    id="read-the-contract",
                    text="list the operations again: each one has the schema of its arguments",
                    guide=ASSISTANT,
                ),
            ),
        ),
        "error.review": Entry(
            "review",
            "There is no opinion on the report. Its facts do not change.",
            (
                Remedy(
                    id="review-again",
                    text="check which reviewer is configured, and ask again",
                    guide="docs/evaluation.md",
                ),
            ),
        ),
        "error.provider": Entry(
            "tool or provider",
            "A tool is missing, refused a request or failed.",
            (
                Remedy(id="run-doctor", text="run adlab doctor, which asks each of them"),
                _READ_LOG,
                _RESUME_RUN,
            ),
        ),
        "error.credentials": Entry(
            "account at a provider",
            "Proxmox or the gateway does not accept the engine's account, or a right is missing.",
            (_CHECK_ACCOUNT, _CHECK_GATEWAY_USER),
        ),
        "error.hosts-unreachable": Entry(
            "machines of the run",
            "A machine of the run did not answer.",
            (_RESUME_RUN, _DESTROY_RUN),
        ),
        "error.gate": Entry(
            "gate",
            "A gate did not pass. The run stays closed.",
            (_READ_LOG, _RESUME_RUN, _DESTROY_RUN),
        ),
        "error.containment": Entry(
            "containment",
            "The lab reached something outside itself. It was quarantined.",
            (
                Remedy(
                    id="keep-it-closed",
                    text="find the open way before anything else is deployed",
                    guide=GATES,
                ),
                _DESTROY_RUN,
            ),
        ),
        "error.deployment": Entry(
            "deployment",
            "The run stopped half-way, and its access is closed.",
            (_READ_LOG, _RESUME_RUN, _DESTROY_RUN),
        ),
        "error.destruction": Entry(
            "destruction",
            "Something of the run may still exist, and it still counts as active.",
            (
                Remedy(
                    id="destroy-again",
                    text="run adlab destroy again, which continues where it stopped",
                    needs_approval=True,
                ),
            ),
        ),
    }
)
