"""Use cases: close a conversation about a run, and make the bundle of an issue (ADR-0060).

Both only put together what ``diagnostics`` gives, which was cleaned there.
"""

from __future__ import annotations

import os
import platform
from types import MappingProxyType
from typing import TYPE_CHECKING

from adlab import __version__
from adlab.engine.sanitizer import looks_secret
from adlab.engine.states import RunState
from adlab.errors import ContainmentError, RunError
from adlab.models import DiagnosticBundle, Remedy, SessionSummary, Verdict
from adlab.preflight.register import COMMANDS, REGISTER
from adlab.service.approvals import find_pending_request
from adlab.service.diagnostics import collect_diagnostics, find_health
from adlab.service.runs import find_run_status
from adlab.service.sanitizing import build_sanitizer
from adlab.service.vault import AGREEMENT_FILE
from adlab.settings import runs_dir
from adlab.validation.gates import Gate

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.models import Diagnosis
    from adlab.service.runs import RunStatus

GATE_CODES = tuple(f"gate.{gate.value.lower()}" for gate in Gate)
_DEPLOY = Remedy(
    id="deploy-a-family",
    text="adlab catalog says which families fit, and adlab deploy starts one",
    guide=COMMANDS,
    needs_approval=True,
)
_WAIT = Remedy(
    id="look-again",
    text="adlab status says whether it goes on; if its process died, adlab deploy --resume "
    "continues",
    guide=COMMANDS,
)
# What comes next in a run that goes well. The ways out of a failure are in the register.
NEXT_STEPS = MappingProxyType(
    {
        RunState.PLANNED: _WAIT,
        RunState.PROVISIONING: _WAIT,
        RunState.CONFIGURING: _WAIT,
        RunState.VALIDATING: _WAIT,
        RunState.READY: Remedy(
            id="let-the-student-in",
            text="adlab vpn export gives the student the access and the contract",
            guide=COMMANDS,
            needs_approval=True,
        ),
        RunState.ACTIVE: Remedy(
            id="finish-the-engagement",
            text="adlab finish closes the access when the engagement is over",
            guide=COMMANDS,
            needs_approval=True,
        ),
        RunState.FINISHED: Remedy(
            id="hand-the-report-in",
            text="adlab report takes the student's report; adlab destroy removes the run after it",
            guide="docs/evaluation.md",
            needs_approval=True,
        ),
        RunState.REMEDIATING: Remedy(
            id="test-the-correction",
            text="adlab retest judges what the student corrected",
            guide=COMMANDS,
            needs_approval=True,
        ),
        RunState.DESTROYING: Remedy(
            id="destroy-again",
            text="if its process died, adlab destroy continues where it stopped",
            needs_approval=True,
        ),
        RunState.DESTROYED: _DEPLOY,
    }
)


def summarize_session(run_id: str | None = None) -> SessionSummary:
    """Say where a run is and what comes next, to close a conversation about it.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The summary. The environment is not checked again.

    Raises:
        RunError: If the given run is unknown, or the pseudonyms have no key.
    """
    health = find_health(run_id)
    request = find_pending_request()
    unread = [found for found in health.diagnostics if found.code not in GATE_CODES]
    if unread:
        remedies = tuple(remedy for found in unread for remedy in found.remedies)
        pending = tuple(found.code for found in unread)
        return SessionSummary(pending=pending, next_steps=remedies, request=request)
    status = find_run_status(run_id)
    if status is None:
        return SessionSummary(next_steps=(_DEPLOY,), request=request)
    passed = _find_passed(health)
    return SessionSummary(
        run_id=status.run_id,
        profile=status.scenario,
        mode=status.mode,
        state=status.state.value,
        operation=health.operation,
        passed=passed,
        pending=tuple(code for code in GATE_CODES if code not in passed),
        next_steps=_find_next_steps(status),
        request=request,
        briefing=_locate_briefing(status.run_id),
    )


def build_bundle(run_id: str | None = None) -> DiagnosticBundle:
    """Put together what an issue may take along. Nothing is written.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The bundle, sanitized.

    Raises:
        RunError: If the given run is unknown, or the pseudonyms have no key.
    """
    diagnosis = collect_diagnostics(run_id)
    versions = {"adlab": __version__, "python": platform.python_version()}
    profile = None
    if diagnosis.operation is not None and (status := find_run_status(diagnosis.operation.id)):
        sanitizer = build_sanitizer(status.run_id)
        built_with = {name: sanitizer.apply(version) for name, version in status.tools.items()}
        versions = {**built_with, **versions}
        profile = status.scenario
    return DiagnosticBundle(
        versions=versions,
        profile=profile,
        operation=diagnosis.operation,
        diagnostics=diagnosis.diagnostics,
    )


def write_bundle(bundle: DiagnosticBundle, path: Path) -> None:
    """Write a bundle to a file, and send it nowhere.

    Args:
        bundle: What somebody has seen and agreed to.
        path: The file, which must not exist yet.

    Raises:
        RunError: If something in it looks like a secret, or the file cannot be written.
    """
    text = bundle.model_dump_json(indent=2) + "\n"
    if any(looks_secret(line) for line in text.splitlines()):
        msg = "the bundle holds something that looks like a secret; nothing was written"
        raise RunError(msg)
    try:
        # O_EXCL: neither a file that exists nor a link is written through.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
    except OSError as exc:
        msg = f"cannot write {path}: {exc.strerror}"
        raise RunError(msg) from exc


def _find_passed(health: Diagnosis) -> tuple[str, ...]:
    judged = {found.code for found in health.diagnostics}
    wrong = {found.code for found in health.diagnostics if found.verdict is not Verdict.PASS}
    return tuple(code for code in GATE_CODES if code in judged - wrong)


def _find_next_steps(status: RunStatus) -> tuple[Remedy, ...]:
    if status.state is RunState.QUARANTINED:
        return REGISTER[ContainmentError.code].remedies
    last = status.steps[-1] if status.steps else None
    if last is not None and last.failure:
        return REGISTER[last.code or RunError.code].remedies
    step = NEXT_STEPS.get(status.state)
    return (step,) if step else REGISTER[RunError.code].remedies


def _locate_briefing(run_id: str) -> str:
    if (runs_dir() / run_id / AGREEMENT_FILE).exists():
        return f"{run_id}/{AGREEMENT_FILE}, below the directory of the runs"
    return "adlab vpn export writes it, when the student gets in"
