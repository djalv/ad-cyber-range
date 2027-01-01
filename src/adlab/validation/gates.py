"""The acceptance gates a run passes before its access opens (docs/acceptance-gates.md).

Pure rules: they judge facts that the service collected, and say why. A fact nobody could collect
is UNKNOWN, which blocks like FAIL.
"""

from __future__ import annotations

from enum import Enum
from functools import partial
from typing import TYPE_CHECKING, Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

from adlab.engine.identities import ASSESSOR_GROUP
from adlab.preflight import BLOCKING, Verdict

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import HostIdentity, Pin, VmFacts

    _Rule = Callable[[HostIdentity], str | None]

LAB_BRIDGE = "vmbr1"
MIB_PER_GIB = 1024
MAX_EVIDENCE = 500
# Kerberos refuses 5 minutes (the default of every domain); a healthy host stays within a second.
MAX_CLOCK_DRIFT_SECONDS = 60
# They report the last 24 hours of the event log, where a fresh forest always has some errors
# (ansible/playbooks/check-dc.yml), not the directory's health.
EVENT_LOG_TESTS = frozenset({"DFSREvent", "SystemLog"})


class Gate(str, Enum):
    """The gates this version can run."""

    G0 = "G0"
    G1 = "G1"
    G2 = "G2"
    G3 = "G3"
    G4 = "G4"
    G5 = "G5"


def keep_one_line(value: str, limit: int = MAX_EVIDENCE) -> str:
    """Make a text that comes from outside safe for the operator's terminal.

    Args:
        value: The text.
        limit: The most characters it may have.

    Returns:
        One printable line, cut where it is too long.
    """
    line = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return line if len(line) <= limit else f"{line[: limit - 1]}…"


EvidenceLine = Annotated[str, AfterValidator(keep_one_line)]


class GateResult(BaseModel):
    """What one check of a gate concluded.

    Attributes:
        id: The check's stable name within its gate.
        evidence: One printable line that says why; never a secret.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    gate: Gate
    id: str
    verdict: Verdict
    evidence: EvidenceLine


def find_blockers(results: Iterable[GateResult]) -> tuple[GateResult, ...]:
    """Find the results that keep a run closed.

    Args:
        results: What the gates concluded.

    Returns:
        Every FAIL and UNKNOWN.
    """
    return tuple(result for result in results if result.verdict in BLOCKING)


def conclude(
    gate: Gate,
    check: str,
    passed: str,
    failures: Collection[str] = (),
    unknowns: Collection[str] = (),
) -> GateResult:
    """Conclude a check: one failure is enough to fail, and only a complete answer passes.

    Args:
        gate: The gate it belongs to.
        check: The check's stable name.
        passed: The evidence if nothing is wrong.
        failures: What is wrong.
        unknowns: What nobody could tell.

    Returns:
        The verdict.
    """
    verdict = Verdict.FAIL if failures else Verdict.UNKNOWN if unknowns else Verdict.PASS
    evidence = "; ".join((*failures, *unknowns)) or passed
    return GateResult(gate=gate, id=check, verdict=verdict, evidence=evidence)


def check_contract(
    run: CompiledRun, file_errors: Collection[str], pins: Collection[Pin]
) -> tuple[GateResult, ...]:
    """Judge gate G0: valid files, the pinned versions installed, and enough RAM.

    Args:
        run: The compiled run; one that does not fit its nodes cannot be compiled.
        file_errors: What is wrong in the scenario's files.
        pins: The versions the run is built with.

    Returns:
        One result per check.
    """
    wrong = [problem for problem in map(_describe_pin, pins) if problem]
    versions = ", ".join(f"{pin.name} {pin.required}" for pin in pins)
    capacity = ", ".join(
        f"{load.needed_mb / MIB_PER_GIB:g} of {load.available_mb / MIB_PER_GIB:.1f} GB on "
        f"{load.node}"
        for load in run.loads
    )
    return (
        conclude(Gate.G0, "schema", f"{run.scenario} revision {run.revision}", file_errors),
        conclude(Gate.G0, "versions", versions, wrong, [] if pins else ["no pinned version found"]),
        conclude(Gate.G0, "capacity", capacity),
    )


def check_infrastructure(run: CompiledRun, tagged: Collection[VmFacts]) -> tuple[GateResult, ...]:
    """Judge gate G1: the run's VMs exist as defined, and nothing else carries its tag.

    Args:
        run: The compiled run.
        tagged: Every VM that carries the run's tag.

    Returns:
        One result per check.
    """
    found = {vm.ref: vm for vm in tagged}
    expected = {f"qemu/{vm.vm_id}": vm for vm in run.vms}
    presence = [f"{vm.name} ({ref}) is missing" for ref, vm in expected.items() if ref not in found]
    presence += [
        f"{expected[ref].name} ({ref}) is not running"
        for ref, vm in found.items()
        if ref in expected and not vm.running
    ]
    presence += [f"{ref} carries the run's tag" for ref in found if ref not in expected]
    hardware, networks = [], []
    for ref, vm in expected.items():
        facts = found.get(ref)
        if facts is None:
            continue
        actual = (facts.cores, facts.memory_mb, facts.disk_gb or 0)
        defined = (vm.cores, vm.memory_mb, vm.disk_gb)
        # A linked clone keeps its template's disk when that is the larger one.
        if actual[:2] != defined[:2] or actual[2] < defined[2]:
            hardware.append(
                f"{vm.name} has {_describe_size(actual)}, not {_describe_size(defined)}"
            )
        wanted = f"{LAB_BRIDGE}/{vm.vlan_id}"
        if facts.networks != (wanted,):
            wired = ", ".join(facts.networks) or "nothing"
            networks.append(f"{vm.name} is on {wired}, not only on {wanted}")
    absent = ["not every VM was seen"] if expected.keys() - found.keys() else []
    vlans = ", ".join(f"{vm.name} in VLAN {vm.vlan_id}" for vm in run.vms)
    return (
        conclude(Gate.G1, "vms", f"{len(expected)} VMs, all running", presence),
        conclude(Gate.G1, "hardware", "cores, memory and disks as defined", hardware, absent),
        conclude(Gate.G1, "networks", vlans, networks, absent),
    )


def check_identity(
    run: CompiledRun, users: Collection[str], hosts: Mapping[str, HostIdentity]
) -> tuple[GateResult, ...]:
    """Judge gate G3: DNS, clocks, the directory's health, membership and the run's people.

    Args:
        run: The compiled run.
        users: The account names the run's directory must hold.
        hosts: What each host answered, by VM name.

    Returns:
        One result per check.
    """
    names = [vm.name for vm in run.vms]
    controllers = [vm.name for vm in run.vms if vm.address.ip in run.dns_servers]
    members = [name for name in names if name not in controllers]
    addresses = ", ".join(map(str, run.dns_servers))

    def judge(check: str, passed: str, about: Iterable[str], rule: _Rule) -> GateResult:
        failures, unknowns = _ask(hosts, about, rule)
        return conclude(Gate.G3, check, passed, failures, unknowns)

    domain = run.dns_domain
    return (
        judge("dns", f"{domain} resolves to {addresses}", names, partial(_find_dns_problem, run)),
        judge("time", f"within {MAX_CLOCK_DRIFT_SECONDS} s of the gateway", names, _find_drift),
        judge("directory", "no critical dcdiag failure", controllers, _find_failed_tests),
        judge("membership", f"{', '.join(members)} joined", members, partial(_find_outsider, run)),
        judge("identities", f"{len(users)} users", controllers[:1], partial(_find_absent, users)),
        judge("assessor", "an account of no department", controllers[:1], _find_privilege),
    )


def _ask(
    hosts: Mapping[str, HostIdentity], names: Iterable[str], rule: _Rule
) -> tuple[list[str], list[str]]:
    """Apply a rule to each named host; split what is wrong from what is not known."""
    failures, unknowns = [], []
    for name in names:
        host = hosts.get(name)
        problem = rule(host) if host else None
        if problem is None:
            unknowns.append(f"{name} did not {'say' if host else 'answer'}")
        elif problem:
            failures.append(f"{name}: {problem}")
    return failures, unknowns


# The rules of G3: what is wrong with a host, "" if nothing, or None if it did not say.


def _find_dns_problem(run: CompiledRun, host: HostIdentity) -> str:
    expected = {str(address) for address in run.dns_servers}
    if set(host.domain_addresses) == expected and host.domain_controllers:
        return ""
    answer = ", ".join(host.domain_addresses) or "nothing"
    return f"{run.dns_domain} resolves to {answer}, {len(host.domain_controllers)} DC records"


def _find_drift(host: HostIdentity) -> str | None:
    offset = host.clock_offset_seconds
    if offset is None:
        return None
    return "" if abs(offset) <= MAX_CLOCK_DRIFT_SECONDS else f"{offset:+.1f} s"


def _find_failed_tests(host: HostIdentity) -> str | None:
    if host.failed_dcdiag is None:
        return None
    failed = sorted(set(host.failed_dcdiag) - EVENT_LOG_TESTS)
    return f"dcdiag failed {', '.join(failed)}" if failed else ""


def _find_outsider(run: CompiledRun, host: HostIdentity) -> str | None:
    if host.domain.lower() != run.dns_domain.lower():
        return f"belongs to {host.domain or 'no domain'}"
    if host.secure_channel is None:
        return None
    return "" if host.secure_channel else "its secure channel is broken"


def _find_absent(users: Collection[str], host: HostIdentity) -> str | None:
    if host.users is None:
        return None
    missing = len(set(users) - set(host.users))
    return f"{missing} of {len(users)} users are missing" if missing else ""


def _find_privilege(host: HostIdentity) -> str | None:
    if host.assessor_logs_on is None or host.assessor_groups is None:
        return None
    if not host.assessor_logs_on:
        return "the student's account cannot log on"
    if host.assessor_groups != (ASSESSOR_GROUP,):
        groups = ", ".join(host.assessor_groups) or "no group"
        return f"the student's account is in {groups}, not only in {ASSESSOR_GROUP}"
    return ""


def _describe_pin(pin: Pin) -> str:
    if not pin.required[:1].isdigit():
        return f"{pin.name} is not pinned ({pin.required})"
    if pin.installed is None:
        return f"{pin.name} {pin.required} is not installed"
    if pin.installed != pin.required:
        return f"{pin.name} {pin.installed}, not {pin.required}"
    return ""


def _describe_size(size: tuple[int, int, float]) -> str:
    cores, memory_mb, disk_gb = size
    return f"{cores} cores, {memory_mb} MiB and a {disk_gb:g} GB disk"
