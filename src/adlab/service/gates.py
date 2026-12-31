"""Run a run's gates: collect the facts, judge them and record the verdicts (ADR-0011)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from adlab.errors import AdlabError, ContainmentError, GateError, RunError
from adlab.models import Mode
from adlab.preflight import Verdict
from adlab.service.containment import judge_containment
from adlab.service.files import write_private
from adlab.service.identities import IDENTITIES_FILE
from adlab.service.manifests import validate_manifests
from adlab.service.scenarios import find_scenario_dir
from adlab.validation.curriculum import (
    BRIEFING_FILE,
    CONTRACT_FILE,
    check_documents,
    check_scenario,
)
from adlab.validation.gates import (
    Gate,
    GateResult,
    check_contract,
    check_identity,
    check_infrastructure,
    find_blockers,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.logs import SecretMask
    from adlab.engine.ports import Log
    from adlab.engine.probes import Probe
    from adlab.service.backends import Backend

GATES_FILE = "gates.json"
# Whoever runs these modes may know only the run's public identifier (spec §8.1): the family's
# theme alone would give the finding away.
HIDDEN_FAMILY_MODES = frozenset({Mode.blind, Mode.exam})


class GateReport(BaseModel):
    """What ``gates.json`` holds: the verdicts of one judgment, never of several."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    run_id: str
    judged_at: AwareDatetime
    results: tuple[GateResult, ...]


class GateKeeper:
    """Judges one run."""

    def __init__(self, run: CompiledRun, run_dir: Path, backend: Backend, mask: SecretMask) -> None:
        self._run = run
        self._run_dir = run_dir
        self._backend = backend
        self._mask = mask

    def judge(self, variant: str, log: Log) -> tuple[GateResult, ...]:
        """Judge every gate, one's failure not hiding another's, and record the verdicts.

        Args:
            variant: The variant the run was configured with.
            log: Where the tools' output and the verdicts go.

        Returns:
            The verdicts.
        """
        results = (
            *self._judge(Gate.G0, self._judge_contract),
            *self._judge(Gate.G1, self._judge_infrastructure),
            *self._judge(Gate.G2, lambda: self._judge_containment(self._run.probes[:1], log)),
            *self._judge(Gate.G3, lambda: self._judge_identity(log)),
            *self._judge(Gate.G4, lambda: self._judge_scenario(variant, log)),
            *self._judge(Gate.G5, self._judge_documents),
        )
        self._record(results, log)
        return results

    def judge_boundary(self, log: Log) -> tuple[GateResult, ...]:
        """Judge gate G2 alone, from every segment, before the run has a VM.

        Args:
            log: Where the tools' output and the verdicts go.

        Returns:
            The verdicts; they are recorded only if one blocks, because the run is about to change.
        """
        results = self._judge(Gate.G2, lambda: self._judge_containment(self._run.probes, log))
        if find_blockers(results):
            self._record(results, log)
        return results

    def judge_boundary_again(self, log: Log) -> tuple[GateResult, ...]:
        """Judge gate G2 alone, from the student's segment, once the run is built.

        Args:
            log: Where the tools' output and the verdicts go.

        Returns:
            The verdicts; what is recorded stays what the run was opened with.
        """
        results = self._judge(Gate.G2, lambda: self._judge_containment(self._run.probes[:1], log))
        for result in results:
            log.write(describe_result(result))
        return results

    def _record(self, results: tuple[GateResult, ...], log: Log) -> None:
        for result in results:
            log.write(describe_result(result))
        report = GateReport(run_id=self._run.run_id, judged_at=datetime.now(UTC), results=results)
        write_private(self._run_dir / GATES_FILE, report.model_dump_json(indent=2) + "\n")

    def _judge(
        self, gate: Gate, collect: Callable[[], tuple[GateResult, ...]]
    ) -> tuple[GateResult, ...]:
        try:
            results = collect()
        except (AdlabError, OSError) as exc:
            # Facts nobody could collect are not a pass.
            results = (
                GateResult(gate=gate, id="facts", verdict=Verdict.UNKNOWN, evidence=str(exc)),
            )
        return tuple(
            result.model_copy(update={"evidence": self._mask.apply(result.evidence)})
            for result in results
        )

    def _judge_contract(self) -> tuple[GateResult, ...]:
        files = validate_manifests([find_scenario_dir(self._run.scenario)])
        errors = [f"{file.path.name}: {error}" for file in files for error in file.errors]
        pins = (
            *self._backend.provisioner.list_pins(self._run_dir),
            *self._backend.configurator.list_pins(),
        )
        return check_contract(self._run, errors, pins)

    def _judge_infrastructure(self) -> tuple[GateResult, ...]:
        return check_infrastructure(
            self._run, self._backend.provisioner.list_tagged_vms(self._run.run_id)
        )

    def _judge_containment(self, probes: Sequence[Probe], log: Log) -> tuple[GateResult, ...]:
        return judge_containment(self._run, self._run_dir, self._backend, probes, log)

    def _judge_identity(self, log: Log) -> tuple[GateResult, ...]:
        identities = json.loads((self._run_dir / IDENTITIES_FILE).read_text(encoding="utf-8"))
        users = [str(user["sam"]) for user in identities["users"]]
        hosts = self._backend.configurator.collect_identity(self._run_dir, log)
        return check_identity(self._run, users, hosts)

    def _judge_scenario(self, variant: str, log: Log) -> tuple[GateResult, ...]:
        playbook = name_gate_playbook(self._run.scenario)
        variables = {"adlab_variant": variant}
        return check_scenario(
            self._backend.configurator.collect_answers(playbook, self._run_dir, variables, log)
        )

    def _judge_documents(self) -> tuple[GateResult, ...]:
        directory = find_scenario_dir(self._run.scenario)
        documents = {
            name: (directory / name).read_text(encoding="utf-8")
            for name in (BRIEFING_FILE, CONTRACT_FILE)
        }
        return check_documents(self._run, documents, lambda text: self._mask.apply(text) != text)


def name_gate_playbook(scenario: str) -> str:
    """Name the playbook with a family's own checks.

    Args:
        scenario: The family's identifier, such as ``AD-01``.

    Returns:
        The playbook, without ``.yml``: ``gate_ad01``.
    """
    return f"gate_{scenario.lower().replace('-', '')}"


def name_retest_playbook(scenario: str) -> str:
    """Name the playbook that tells whether a family's risk condition is gone.

    Args:
        scenario: The family's identifier, such as ``AD-01``.

    Returns:
        The playbook, without ``.yml``: ``retest_ad01``.
    """
    return name_gate_playbook(scenario).replace("gate", "retest", 1)


def require_pass(results: tuple[GateResult, ...], mode: Mode) -> None:
    """Stop unless every verdict lets the run open.

    Args:
        results: The verdicts.
        mode: The run's disclosure level, which may hide their evidence.

    Raises:
        ContainmentError: If the lab reaches something outside itself.
        GateError: If another check failed or nobody could tell.
    """
    blockers = find_blockers(results)
    if not blockers:
        return
    message = "; ".join(map(describe_result, hide_evidence(blockers, mode)))
    leaks = any(result.gate is Gate.G2 and result.verdict is Verdict.FAIL for result in blockers)
    raise ContainmentError(message) if leaks else GateError(message)


def load_gate_results(run_dir: Path, mode: Mode) -> tuple[GateResult, ...]:
    """Read a run's recorded verdicts, as its mode allows showing them.

    Args:
        run_dir: The run's directory.
        mode: The run's disclosure level.

    Returns:
        The verdicts; none if the gates have not been judged since the run last changed.

    Raises:
        RunError: If the record exists and is unusable.
    """
    path = run_dir / GATES_FILE
    try:
        report = GateReport.model_validate_json(path.read_bytes())
    except FileNotFoundError:
        return ()
    except (OSError, ValidationError) as exc:
        msg = f"cannot read the gates' verdicts, {path}"
        raise RunError(msg) from exc
    return hide_evidence(report.results, mode)


def hide_evidence(results: tuple[GateResult, ...], mode: Mode) -> tuple[GateResult, ...]:
    """Drop the evidence in the modes that hide the family, whose machines it names.

    Args:
        results: The verdicts.
        mode: The run's disclosure level.

    Returns:
        The verdicts as they may be shown.
    """
    if mode not in HIDDEN_FAMILY_MODES:
        return results
    return tuple(result.model_copy(update={"evidence": ""}) for result in results)


def describe_result(result: GateResult) -> str:
    """Say a verdict in one line.

    Args:
        result: The verdict.

    Returns:
        For example ``G1 networks FAIL: app01 is on vmbr0``.
    """
    line = f"{result.gate.value} {result.id} {result.verdict.value}"
    return f"{line}: {result.evidence}" if result.evidence else line
