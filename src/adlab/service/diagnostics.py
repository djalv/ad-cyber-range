"""Use case: say what is wrong, fit to leave the controller (``adlab diagnostics``, ADR-0055).

The command line, the bundle of an issue and the assistant get the same answer, which was cleaned
here. What came from outside is evidence, one sanitized line of it. What it means, and what can be
done about it, was written beforehand.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.disclosure import hides_family
from adlab.engine.logs import LOG_SUFFIX
from adlab.engine.recovery import judge_retry
from adlab.engine.runs import LOGS_DIR
from adlab.errors import AdlabError, RequestError, find_code
from adlab.models import (
    Diagnosis,
    Diagnostic,
    Operation,
    OperationResult,
    Preflight,
    RemediationOptions,
    Verdict,
)
from adlab.preflight import BLOCKING
from adlab.preflight.register import REGISTER
from adlab.service.environment import check_environment, environment_ready
from adlab.service.runs import find_record, find_run_status
from adlab.service.sanitizing import build_sanitizer

if TYPE_CHECKING:
    from collections.abc import Iterator

    from adlab.engine.sanitizer import Sanitizer
    from adlab.preflight import Check
    from adlab.service.runs import RunStatus
    from adlab.validation.gates import GateResult

MAX_SUBJECT = 200
MAX_PER_GATE = 20  # a gate that finds everything wrong has one cause, not a hundred
SEVERITY = (Verdict.PASS, Verdict.WARN, Verdict.UNKNOWN, Verdict.FAIL)


def collect_diagnostics(run_id: str | None = None) -> Diagnosis:
    """Check the environment and describe a run, without changing either.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        What was found: the environment first, then the run's gates and what stopped it. A mode
        that hides the family hides it here as well: a phase has a number, and a gate only its
        verdict.

    Raises:
        RunError: If the given run is unknown or unusable, or the pseudonyms have no key.
    """
    status, sanitizer, trouble = _open_run(run_id)
    found = [describe_check(check, sanitizer) for check in check_environment()]
    if status is None:
        return Diagnosis(diagnostics=(*found, *trouble))
    found += _describe_gates(status, sanitizer)
    found += _describe_stop(status, sanitizer)
    return Diagnosis(operation=_describe_operation(status), diagnostics=tuple(found))


def run_preflight() -> Preflight:
    """Check the environment without changing it.

    Returns:
        What ``adlab doctor`` finds, sanitized.

    Raises:
        RunError: If the pseudonyms have no key.
    """
    sanitizer, checks = build_sanitizer(), check_environment()
    return Preflight(
        ready=environment_ready(checks),
        diagnostics=tuple(describe_check(check, sanitizer) for check in checks),
    )


def find_operation(run_id: str | None = None) -> Diagnosis:
    """Find the last operation on a run, and what stopped it.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The operation, with a diagnostic only if it failed; empty if there is no run.

    Raises:
        RunError: If the given run is unknown or unusable, or the pseudonyms have no key.
    """
    status, sanitizer, trouble = _open_run(run_id)
    if status is None:
        return Diagnosis(diagnostics=trouble)
    stop = tuple(_describe_stop(status, sanitizer))
    return Diagnosis(operation=_describe_operation(status), diagnostics=stop)


def find_health(run_id: str | None = None) -> Diagnosis:
    """Find the recorded verdict of each gate of a run; nothing is asked of the run itself.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The last operation and the gates; empty if there is no run.

    Raises:
        RunError: If the given run is unknown or unusable, or the pseudonyms have no key.
    """
    status, sanitizer, trouble = _open_run(run_id)
    if status is None:
        return Diagnosis(diagnostics=trouble)
    gates = tuple(_describe_gates(status, sanitizer))
    return Diagnosis(operation=_describe_operation(status), diagnostics=gates)


def describe_error(cause: Exception) -> Diagnostic:
    """Say why a request got no answer.

    Args:
        cause: What stopped it.

    Returns:
        Its code, its sanitized message and the way out. A defect of adlab only leaves its type:
        nobody can tell what its message holds.
    """
    if not isinstance(cause, AdlabError | OSError):
        return diagnose(AdlabError.code, Verdict.FAIL, type(cause).__name__)
    try:
        evidence = build_sanitizer().apply(str(cause))
    except (AdlabError, OSError):
        evidence = ""  # what cannot be sanitized stays here
    return diagnose(find_code(cause), Verdict.FAIL, evidence)


def get_remediation_options(code: str) -> RemediationOptions:
    """Say what can be done about a problem.

    Args:
        code: The code of a diagnostic.

    Returns:
        What the register has on it, which is all there is.

    Raises:
        RequestError: If no diagnostic has the code.
    """
    entry = REGISTER.get(code)
    if entry is None:
        msg = "no diagnostic has this code; get_diagnostics gives the ones there are now"
        raise RequestError(msg)
    return RemediationOptions(code=code, impact=entry.impact, remedies=entry.remedies)


def diagnose(code: str, verdict: Verdict, evidence: str, subject: str = "") -> Diagnostic:
    """Put one finding in the words of the register.

    Args:
        code: The code of the register.
        verdict: What was concluded.
        evidence: Why, sanitized already.
        subject: Which one, if there are several; sanitized already.

    Returns:
        The diagnostic.
    """
    entry = REGISTER[code]
    return Diagnostic(
        code=code,
        verdict=verdict,
        subject=subject[:MAX_SUBJECT],
        blocks_release=verdict in BLOCKING,
        evidence=evidence,
        impact=entry.impact,
        remedies=() if verdict is Verdict.PASS else entry.remedies,
    )


def describe_check(check: Check, sanitizer: Sanitizer) -> Diagnostic:
    """Describe a check of the environment.

    Args:
        check: The check.
        sanitizer: What cleans its texts.

    Returns:
        The diagnostic.
    """
    evidence, subject = sanitizer.apply(check.detail), sanitizer.apply(check.subject)
    found = diagnose(check.code, check.verdict, evidence, subject)
    return found.model_copy(update={"blocks_release": check.blocks_release})


def _open_run(
    run_id: str | None,
) -> tuple[RunStatus | None, Sanitizer, tuple[Diagnostic, ...]]:
    """Read a run, and get what cleans its texts; or say why it was not read."""
    if run_id is not None:
        find_record(run_id)  # a wrong id is the caller's mistake, and is named
    try:
        status = find_run_status(run_id)
    except AdlabError as exc:
        # The message may name the family, and nobody can tell now whether the mode hides it.
        trouble = diagnose(exc.code, Verdict.UNKNOWN, "adlab status says more")
        return None, build_sanitizer(), (trouble,)
    return status, build_sanitizer(status.run_id if status else None), ()


def _describe_gates(status: RunStatus, sanitizer: Sanitizer) -> Iterator[Diagnostic]:
    by_gate: dict[str, list[GateResult]] = {}
    for result in status.gates:
        by_gate.setdefault(f"gate.{result.gate.value.lower()}", []).append(result)
    for code, results in by_gate.items():
        if hides_family(status.mode):
            # Which checks there are, and how many, belongs to the family.
            yield diagnose(code, max((r.verdict for r in results), key=SEVERITY.index), "")
            continue
        wrong = [result for result in results if result.verdict is not Verdict.PASS]
        if not wrong:
            yield diagnose(code, Verdict.PASS, f"{len(results)} checks passed")
        for result in wrong[:MAX_PER_GATE]:
            evidence, subject = sanitizer.apply(result.evidence), sanitizer.apply(result.id)
            yield diagnose(code, result.verdict, evidence, subject)
        if len(wrong) > MAX_PER_GATE:
            left = len(wrong) - MAX_PER_GATE
            yield diagnose(code, Verdict.FAIL, f"{left} more checks did not pass")


def _describe_stop(status: RunStatus, sanitizer: Sanitizer) -> Iterator[Diagnostic]:
    last = status.steps[-1] if status.steps else None
    if last is not None and last.failure:
        code = last.code or AdlabError.code
        yield diagnose(code, Verdict.FAIL, sanitizer.apply(last.failure), last.name)


def _describe_operation(status: RunStatus) -> Operation | None:
    if not status.steps:
        return None
    last = status.steps[-1]
    if last.ended_at is None:
        result = OperationResult.NOT_ENDED
    else:
        result = OperationResult.FAILED if last.failure else OperationResult.DONE
    is_hidden = hides_family(status.mode)
    return Operation(
        id=status.run_id,
        state=status.state.value,
        phase=last.name,
        result=result,
        error=last.code,
        retry=judge_retry(status.state, status.steps),
        report="" if is_hidden else f"{status.run_id}/{LOGS_DIR}/{last.name}{LOG_SUFFIX}",
    )
