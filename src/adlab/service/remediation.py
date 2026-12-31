"""Use cases: let the student apply the fix they recommended, and check it (ADR-0047).

``adlab remediate`` reopens a finished run for a short time, with an administrative account made for
it, and ``adlab retest`` shuts the student out and asks the run whether the exposure is gone and the
services still work.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from adlab.engine.compiler import compile_run
from adlab.engine.contract import REMEDIATION_WINDOW
from adlab.engine.disclosure import hides_family
from adlab.engine.identities import ASSESSOR_ADMIN
from adlab.engine.runs import SECRETS_DIR, RunRegistry
from adlab.engine.states import RunState
from adlab.errors import ContainmentError, RunError
from adlab.networking.wireguard import render_student_config
from adlab.scoring.facts import judge_retest
from adlab.service.access import (
    StudentAccount,
    admin_path,
    ending_at,
    require_public_key,
    shut_out,
)
from adlab.service.backends import build_backend
from adlab.service.definitions import load_definition, require_same_definition
from adlab.service.engagements import find_window
from adlab.service.files import write_private
from adlab.service.gates import (
    GateKeeper,
    name_gate_playbook,
    name_retest_playbook,
    require_pass,
)
from adlab.service.journal import require_settled_platform
from adlab.service.quarantine import quarantine_run
from adlab.service.reports import Retest, ask, load_sheet
from adlab.service.requests import apply_choices, repeat_request
from adlab.service.run_secrets import list_secrets, load_or_create_passwords
from adlab.service.scenarios import load_installation, load_scenario
from adlab.service.steps import REMEDIATION_STEP, RETEST_STEP, Steps
from adlab.service.vault import FACTS_FILE, RunVault
from adlab.settings import installation_path, runs_dir
from adlab.validation.curriculum import check_scenario
from adlab.validation.gates import Gate

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import Log
    from adlab.engine.runs import RunRecord, RunWriter
    from adlab.scoring.facts import Fact
    from adlab.service.backends import Backend
    from adlab.service.steps import StepListener

REMEDIATION_PLAYBOOK = "remediation"
PASSWORDS_FILE = "remediation-passwords.yml"
PASSWORDS_VARIABLE = "adlab_remediation_passwords"
# The account is made before the window starts. It dies soon after the access closes, even if
# nobody can reach the domain any more to delete it.
ACCOUNT_MARGIN = timedelta(minutes=15)


@dataclass(frozen=True)
class Remediation:
    """What the student comes back with.

    Attributes:
        config: The WireGuard configuration, which is no secret.
        account: An administrator of the run's domain, for this window only.
        closes_at: When the access closes by itself.
    """

    config: str
    account: StudentAccount
    closes_at: datetime


def open_remediation(
    run_id: str,
    public_key: str,
    backend: Backend | None = None,
    on_step: StepListener | None = None,
    now: datetime | None = None,
) -> Remediation:
    """Reopen a finished run to its student, once its boundary has been tried again.

    It may be done again while the window lasts, with another key or after a retest; the end does
    not move.

    Args:
        run_id: The run; its report has been accepted.
        public_key: The student's WireGuard public key.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the step's name when it starts.
        now: The current time; defaults to the clock's.

    Returns:
        The WireGuard configuration, the administrative account and the end of the window.

    Raises:
        RunError: If the run is not there yet, its window is over, or the key is not one.
        ContainmentError: If the boundary leaks; the run is QUARANTINED.
        AdlabError: If the boundary could not be judged or something failed; the access is closed.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        run_dir = registry.root / run_id
        until = _find_end(record, run_dir, now or datetime.now(UTC))
        require_public_key(public_key)
        require_settled_platform()
        run = _compile(record)
        backend = backend or build_backend()
        if record.state is RunState.REMEDIATING:
            shut_out(record, writer, backend)
        with RunVault(backend.sealer).opened(run_dir):
            require_same_definition(run, run_dir)
            definition = load_definition(run_dir)
            steps = Steps(run_dir, writer, (*backend.secrets, *list_secrets(run_dir)), on_step)
            password = _prepare(run, record, until, backend, writer, steps)
        if record.state is RunState.FINISHED:
            record = writer.transition(run_id, RunState.REMEDIATING, "access reopened for the fix")
        closes_at = find_window(record).closes_at
        networks = tuple(sorted(definition.scope.networks.values()))
        with ending_at(closes_at, record, writer, backend):
            endpoint = backend.gateway.authorize(public_key, networks)
        account = StudentAccount(ASSESSOR_ADMIN, definition.domain, password)
        return Remediation(render_student_config(endpoint, networks), account, closes_at)


def retest_run(
    run_id: str, backend: Backend | None = None, on_step: StepListener | None = None
) -> Retest:
    """Shut the student out, delete their administrative account and check the fix.

    It may be done again; the last retest counts.

    Args:
        run_id: The run whose fix was applied.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the step's name when it starts.

    Returns:
        What the run says about the fix, which is also kept next to the facts of the report.

    Raises:
        RunError: If nobody was let in to fix it.
        ProviderError: If the student may still be in, or the controller could not leave the lab.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        finished_at = record.entered_at(RunState.FINISHED)
        if record.state is not RunState.REMEDIATING or finished_at is None:
            msg = (
                f"run '{run_id}' is {record.state.value}; a retest checks the fix that was applied "
                f"after: adlab remediate {run_id}"
            )
            raise RunError(msg)
        require_settled_platform()
        run_dir = registry.root / run_id
        sheet = load_sheet(run_dir)
        backend = backend or build_backend()
        shut_out(record, writer, backend)
        with RunVault(backend.sealer).opened(run_dir):
            steps = Steps(run_dir, writer, (*backend.secrets, *list_secrets(run_dir)), on_step)
            steps.hides_reasons = hides_family(record.mode)
            with steps.step(RETEST_STEP) as log:
                is_deleted, facts = _check(record, finished_at, run_dir, backend, log)
        retest = Retest(
            opened_at=find_window(record).opened_at,
            retested_at=datetime.now(UTC),
            is_account_deleted=is_deleted,
            facts=facts,
        )
        updated = sheet.model_copy(update={"retest": retest})
        write_private(run_dir / FACTS_FILE, updated.model_dump_json(indent=2) + "\n")
        return retest


def _find_end(record: RunRecord, run_dir: Path, now: datetime) -> datetime:
    """Find when the window closes, or would if it opened now."""
    run_id = record.run_id
    if record.state is RunState.REMEDIATING:
        closes_at = find_window(record).closes_at
        if closes_at <= now:
            msg = f"run '{run_id}': its window is over; check the fix with: adlab retest {run_id}"
            raise RunError(msg)
        return closes_at
    if record.state is not RunState.FINISHED:
        msg = (
            f"run '{run_id}' is {record.state.value}; the fix comes after the engagement "
            "(adlab finish) and its report"
        )
        raise RunError(msg)
    load_sheet(run_dir)  # what is fixed is what the report recommends
    return now + REMEDIATION_WINDOW


def _compile(record: RunRecord) -> CompiledRun:
    manifest, family = load_scenario(record.scenario)
    manifest = apply_choices(manifest, repeat_request(record))
    installation = load_installation(installation_path())
    return compile_run(record.run_id, manifest, family, installation, record.placement)


def _prepare(  # noqa: PLR0913, PLR0917  # one operation's own state, split off for its length
    run: CompiledRun,
    record: RunRecord,
    until: datetime,
    backend: Backend,
    writer: RunWriter,
    steps: Steps,
) -> str:
    """Try the boundary again and make the account; return its password."""
    run_dir = runs_dir() / run.run_id
    path = run_dir / SECRETS_DIR / PASSWORDS_FILE
    password = load_or_create_passwords(path, PASSWORDS_VARIABLE, [ASSESSOR_ADMIN])[ASSESSOR_ADMIN]
    steps.mask.add([password])
    steps.hides_reasons = hides_family(record.mode)
    try:
        with steps.step(REMEDIATION_STEP) as log, admin_path(backend.gateway):
            gates = GateKeeper(run, run_dir, backend, steps.mask)
            require_pass(gates.judge_boundary_again(log), record.mode)
            _set_account(until + ACCOUNT_MARGIN, run_dir, backend, log)
    except ContainmentError as exc:
        reason = steps.describe_failure(exc)
        advice = quarantine_run(run.run_id, reason, writer, steps, backend.provisioner)
        msg = f"{reason}\n{advice}"
        raise ContainmentError(msg) from exc
    return password


def _set_account(until: datetime | None, run_dir: Path, backend: Backend, log: Log) -> None:
    """Give the student's administrative account until some time, or delete it."""
    variables = {
        "adlab_remediation_account": ASSESSOR_ADMIN,
        "adlab_remediation_until": _format(until) if until else "",
    }
    backend.configurator.run_playbook(REMEDIATION_PLAYBOOK, run_dir, variables, log)


def _check(
    record: RunRecord, finished_at: datetime, run_dir: Path, backend: Backend, log: Log
) -> tuple[bool, tuple[Fact, ...]]:
    """Ask the run about the fix; what one part cannot tell, the others still do."""
    configurator, variant = backend.configurator, {"adlab_variant": record.variant}
    since = {**variant, "adlab_finished_at": _format(finished_at)}

    def _delete_account() -> bool:
        _set_account(None, run_dir, backend, log)
        return True

    with admin_path(backend.gateway):
        is_deleted = ask(log, _delete_account) or False
        playbook = name_retest_playbook(record.scenario)
        found = ask(log, lambda: configurator.collect_answers(playbook, run_dir, since, log))
        gate = name_gate_playbook(record.scenario)
        works = ask(log, lambda: configurator.collect_answers(gate, run_dir, variant, log))
    services = check_scenario(works) if works else ()
    services = tuple(result for result in services if result.gate is Gate.G4)
    return is_deleted, judge_retest(found.exposure if found else {}, services)


def _format(moment: datetime) -> str:
    return f"{moment.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
