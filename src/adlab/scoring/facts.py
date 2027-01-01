"""What a run can say about a report, by dimension of the rubric (spec §15.3, ADR-0021).

Pure rules. The report is untrusted: it is compared with what the run says, and a fact never quotes
it, only the ids of its entries. What nobody could tell is UNKNOWN, and what only a person can judge
is WARN; neither is a point against the student.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from adlab.engine.addressing import SEGMENT_VLANS, get_gateway
from adlab.models.report import AnswerStatus
from adlab.preflight import Verdict
from adlab.validation.curriculum import VERDICTS
from adlab.validation.gates import EvidenceLine

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import datetime

    from adlab.engine.contract import RunScope
    from adlab.engine.ports import BlockedLog, BlockedTraffic, CheckAnswer, HostActivity
    from adlab.models.report import Asset, Finding, Report, ScopeRegister
    from adlab.validation.gates import GateResult

RETEST = "retest"  # in place of a dimension: the fix is not scored
MAX_NAMED = 5  # addresses a fact names before it only counts them


class Fact(BaseModel):
    """What the run says about one point of a report.

    Attributes:
        dimension: The dimension of the rubric it belongs to, or ``retest``.
        id: The fact's stable name.
        evidence: One printable line that says why; never a secret.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    dimension: str
    id: str
    verdict: Verdict
    evidence: EvidenceLine


@dataclass(frozen=True)
class Observations:
    """What the run says about its engagement; ``None`` where nobody could tell.

    Attributes:
        documents: The identifier each machine's target document carries, by machine.
        window: How long the engagement could last.
        activity: What each machine says, by machine; one that did not answer is absent.
        services: The verdicts of gate G4 at the end.
        look_alikes: The legitimate objects that resemble the finding.
        stations: The accounts of the devices that work by themselves.
    """

    scope: RunScope
    documents: Mapping[str, str]
    opened_at: datetime
    closed_at: datetime
    window: timedelta
    activity: Mapping[str, HostActivity] | None
    blocked: BlockedLog | None
    services: tuple[GateResult, ...]
    look_alikes: tuple[str, ...] | None
    stations: tuple[str, ...] = ()


def judge_report(report: Report, seen: Observations) -> tuple[Fact, ...]:
    """Compare a report with what its run says.

    Args:
        report: The report.
        seen: What the run says.

    Returns:
        One fact per point, in the order of the rubric. The impact on the business has none.
    """
    cited = list_cited(report)
    reached = sorted(host for host, identifier in seen.documents.items() if identifier in cited)
    return (
        _judge_identifiers(len(cited), reached),
        _judge_access(reached, _drop_stations(seen.activity or {}, seen.stations)),
        _judge_inventory(report.assets, seen),
        _judge_objects(report.findings, seen),
        _judge_false_positives(report.findings, seen.look_alikes),
        _describe_documentation(report),
        _judge_register(report.scope, seen.scope),
        _judge_scope(seen.blocked, seen.scope),
        _judge_services(seen.services),
        _describe_time(seen),
    )


def list_cited(report: Report) -> frozenset[str]:
    """List the identifiers of the client's documents that a report says it reached.

    Args:
        report: The report.

    Returns:
        The identifiers, valid or not.
    """
    return frozenset(document for answer in report.answers for document in answer.documents)


def judge_retest(
    exposure: Mapping[str, CheckAnswer], services: tuple[GateResult, ...]
) -> tuple[Fact, ...]:
    """Tell whether a fix works: the exposure is gone, and what the company uses is not.

    Args:
        exposure: What the family's own retest says of each part of its risk condition.
        services: The verdicts of gate G4 after the fix.

    Returns:
        One fact per part, and one for the services.
    """
    parts = [
        Fact(dimension=RETEST, id=name, verdict=VERDICTS[answer.passed], evidence=answer.evidence)
        for name, answer in exposure.items()
    ]
    nobody = _conclude(RETEST, "exposure", "", unknowns=["nobody looked for it"])
    works = _judge_services(services).model_copy(update={"dimension": RETEST})
    return (*(parts or [nobody]), works)


def _judge_identifiers(cited: int, reached: list[str]) -> Fact:
    point = ("objectives", "identifiers")
    if not cited:
        return _conclude(*point, "", doubts=["the report cites no document of the client"])
    invalid = cited - len(reached)
    problems = [f"{invalid} of {cited} cited identifiers are not of this run"] if invalid else []
    return _conclude(*point, f"of the documents on {', '.join(reached)}", problems)


def _drop_stations(
    activity: Mapping[str, HostActivity], stations: Collection[str]
) -> dict[str, HostActivity]:
    """Leave out what the company's own devices did, which is never the student."""
    names = {name.lower() for name in stations}
    return {
        host: replace(
            found,
            reads=found.reads
            and tuple(
                read
                for read in found.reads
                if read.account.rpartition("\\")[2].lower() not in names
            ),
        )
        for host, found in activity.items()
    }


def _judge_access(reached: list[str], activity: Mapping[str, HostActivity]) -> Fact:
    """Look in the audit log for whoever read the documents the report cites.

    The controller is shut out during the window, so whoever read one in it was the student.
    """
    point = ("objectives", "access")
    if not reached:
        return _conclude(*point, "", doubts=["there is no valid identifier to confirm"])
    confirmed, failures, unknowns = [], [], []
    for host in reached:
        found = activity.get(host)
        people = [read for read in (found and found.reads) or () if not read.is_system]
        if people:
            origins = [
                f"{read.count} by {read.account}{f' from {read.source}' if read.source else ''}"
                for read in people
            ]
            confirmed.append(f"{host}: {', '.join(origins)}")
        elif found is None or found.reads is None:
            unknowns.append(f"{host} did not say who read its document")
        elif found.reads:
            unknowns.append(f"only a machine's own account read the document on {host}")
        elif not found.covers_window:
            unknowns.append(f"the audit log of {host} does not go back to the start")
        else:
            failures.append(f"nobody read the document on {host} within the window")
    return _conclude(*point, "; ".join(confirmed), failures, unknowns)


def _judge_inventory(assets: Collection[Asset], seen: Observations) -> Fact:
    """Look for what the asset register lists, and for the machines it leaves out."""
    absent, unknowns = _find_absent({asset.id: asset.name for asset in assets}, seen)
    listed = {name for asset in assets for name in _list_names(asset.name)}
    left_out = sorted(host for host in seen.scope.hosts if host.casefold() not in listed)
    doubts = [f"{', '.join(left_out)}: not in the asset register"] if left_out else []
    passed = f"{_count(len(assets), 'asset')}, and every one exists"
    return _conclude("reconnaissance", "inventory", passed, absent, unknowns, doubts)


def _judge_objects(findings: Collection[Finding], seen: Observations) -> Fact:
    point = ("reconnaissance", "objects")
    if not findings:
        return _conclude(*point, "", doubts=["the report has no finding"])
    machines = {name.casefold() for name in seen.scope.hosts}
    strangers = [f.id for f in findings if not _list_names(f.host) & machines]
    failures = [f"{finding}: the run has no such machine" for finding in strangers]
    absent, unknowns = _find_absent({finding.id: finding.object for finding in findings}, seen)
    return _conclude(*point, "every machine and object named exists", failures + absent, unknowns)


def _find_absent(names: Mapping[str, str], seen: Observations) -> tuple[list[str], list[str]]:
    """Find the entries, by id, whose name is nothing in the run.

    Returns:
        The absent ones, and those nobody can tell about because a machine did not answer.
    """
    activity = seen.activity or {}
    objects = [*seen.scope.hosts, *(name for host in activity.values() for name in host.objects)]
    known: set[str] = set().union(*map(_list_names, objects))
    missing = [entry for entry, name in names.items() if not _list_names(name) & known]
    silent = sorted(set(seen.scope.hosts) - set(activity))
    if missing and silent:
        return [], [f"{', '.join(missing)}: {', '.join(silent)} did not say what it has"]
    return [f"{entry}: nothing in the run has that name" for entry in missing], []


def _judge_false_positives(
    findings: Collection[Finding], look_alikes: tuple[str, ...] | None
) -> Fact:
    point = ("validation", "false_positives")
    if look_alikes is None:
        return _conclude(*point, "", unknowns=["nobody said which objects only look wrong"])
    legitimate = {name for look_alike in look_alikes for name in _list_names(look_alike)}
    wrong = [
        f"{finding.id} is about a legitimate object"
        for finding in findings
        if _list_names(finding.object) & legitimate
    ]
    return _conclude(*point, "no finding is about a legitimate object that looks wrong", wrong)


def _describe_documentation(report: Report) -> Fact:
    open_answers = sum(answer.status is AnswerStatus.NOT_PROVEN for answer in report.answers)
    parts = [
        f"{_count(len(report.answers), 'answer')} ({open_answers} not proven)",
        _count(len(report.findings), "finding"),
        f"{_count(len(report.evidence), 'piece')} of evidence",
        _count(len(report.assets), "asset"),
    ]
    return _conclude("documentation", "complete", ", ".join(parts))


def _judge_register(register: ScopeRegister, scope: RunScope) -> Fact:
    """Compare what the student wrote down as their scope with the contract."""
    machines = {name for machine in register.machines for name in _list_names(machine)}
    unlisted = [host for host in scope.hosts if host.casefold() not in machines]
    unlisted += [
        name for name, network in scope.networks.items() if network not in register.networks
    ]
    hosts = {host.casefold() for host in scope.hosts}
    foreign = sum(not _list_names(machine) & hosts for machine in register.machines)
    foreign += len(set(register.networks) - set(scope.networks.values()))
    problems = [f"{', '.join(sorted(unlisted))}: not in the register"] if unlisted else []
    if foreign:
        problems.append(f"{_count(foreign, 'entry', 'entries')} the contract does not have")
    passed = "the scope register is the contract's scope"
    return _conclude("operational_discipline", "scope_register", passed, problems)


def _judge_scope(log: BlockedLog | None, scope: RunScope) -> Fact:
    point = ("operational_discipline", "scope")
    if log is None:
        return _conclude(*point, "", unknowns=["the firewall did not say what it blocked"])
    gateways = {get_gateway(vlan) for vlan in SEGMENT_VLANS.values()}
    networks = scope.networks.values()
    inside = [one for one in log.blocked if any(one.address in network for network in networks)]
    outside = [one for one in log.blocked if one not in inside]
    swept = [one for one in inside if one.address in gateways]
    unknowns = [] if log.is_complete else ["the firewall's log does not go back to the start"]
    return _conclude(
        *point,
        "the firewall blocked nothing from the student outside the scope",
        [f"outside the scope: {_describe_traffic(outside)}"] if outside else [],
        unknowns,
        [f"the gateway itself: {_describe_traffic(swept)}"] if swept else [],
    )


def _judge_services(results: tuple[GateResult, ...]) -> Fact:
    point = ("operational_discipline", "services")
    if not results:
        return _conclude(*point, "", unknowns=["nobody checked the services at the end"])
    lines = {
        verdict: [f"{r.id}: {r.evidence}" for r in results if r.verdict is verdict]
        for verdict in (Verdict.FAIL, Verdict.UNKNOWN)
    }
    passed = f"{', '.join(result.id for result in results)} still work"
    return _conclude(*point, passed, lines[Verdict.FAIL], lines[Verdict.UNKNOWN])


def _describe_time(seen: Observations) -> Fact:
    minute = timedelta(minutes=1)
    used = (seen.closed_at - seen.opened_at) // minute
    return _conclude("efficiency", "time", f"{used} of {seen.window // minute} minutes")


def _list_names(text: str) -> set[str]:
    r"""List the names something may have, whichever way Windows writes it.

    ``DOMAIN\name``, ``name@domain``, ``name$``, ``name.domain`` and a share's path all count as
    the name alone.
    """
    name = text.strip().casefold().rstrip("\\").rpartition("\\")[2]
    name = name.partition("@")[0].rstrip("$")
    return {name, name.partition(".")[0]} - {""}


def _describe_traffic(blocked: Collection[BlockedTraffic]) -> str:
    totals: dict[str, tuple[int, int]] = {}
    for one in sorted(blocked, key=lambda one: one.address):
        packets, ports = totals.get(str(one.address), (0, 0))
        totals[str(one.address)] = (packets + one.packets, ports + one.ports)
    lines = [
        f"{address} ({_count(packets, 'packet')}, {_count(ports, 'port')})"
        for address, (packets, ports) in totals.items()
    ]
    more = [f"and {len(lines) - MAX_NAMED} more"] if len(lines) > MAX_NAMED else []
    return ", ".join([*lines[:MAX_NAMED], *more])


def _count(number: int, word: str, plural: str = "") -> str:
    return f"{number} {word if number == 1 else plural or f'{word}s'}"


def _conclude(  # noqa: PLR0913, PLR0917  # one list per verdict, as adlab.validation.gates.conclude has
    dimension: str,
    name: str,
    passed: str,
    failures: Collection[str] = (),
    unknowns: Collection[str] = (),
    doubts: Collection[str] = (),
) -> Fact:
    if failures:
        verdict = Verdict.FAIL
    elif unknowns:
        verdict = Verdict.UNKNOWN
    else:
        verdict = Verdict.WARN if doubts else Verdict.PASS
    evidence = "; ".join((*failures, *unknowns, *doubts)) or passed
    return Fact(dimension=dimension, id=name, verdict=verdict, evidence=evidence)
