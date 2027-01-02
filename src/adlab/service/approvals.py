"""Use cases: a client asks for an operation, and a person allows it (``adlab approve``, ADR-0059).

A request is one file beside the consent. It has no word of the client in it, because whoever
decides reads it. An approval is never read from a file: it is made where the person said yes, and
used there.
"""

from __future__ import annotations

import os
import pwd
import secrets
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING

from pydantic import ValidationError

from adlab.engine.runs import PRIVATE_DIR
from adlab.errors import ApprovalError, PlanBlockedError, PlanChangedError
from adlab.models import HARDENED_VARIANT
from adlab.models.approval import Action, Approval, OperationRequest, RequestReceipt
from adlab.models.roles import Role
from adlab.service.consents import load_consent
from adlab.service.deployments import deploy_run
from adlab.service.files import replace_file
from adlab.service.planning import find_plan, measure_cost, name_plan
from adlab.service.plans import plan_run
from adlab.service.requests import DeploymentRequest
from adlab.service.scenarios import load_scenario
from adlab.settings import approval_journal_path, assistant_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.models import Plan
    from adlab.service.backends import Backend
    from adlab.service.deployments import DeployedRun
    from adlab.service.steps import StepListener

REQUEST_LIFE = timedelta(hours=1)  # somebody has to come to the terminal
APPROVAL_LIFE = timedelta(minutes=5)  # it is used where it is given


@dataclass(frozen=True)
class OpenRequest:
    """A request that could be allowed now.

    Attributes:
        plan: The plan, made again a moment ago.
        run: The same with its real names and addresses, for the person who decides.
    """

    request: OperationRequest
    plan: Plan
    run: CompiledRun


def request_operation(action: Action, plan_id: str) -> RequestReceipt:
    """Register what a client asks for. Nothing is started.

    There is one request at a time. The same plan is the same request, and another plan takes its
    place, so a client cannot bury the person who decides.

    Args:
        action: What it asks for.
        plan_id: The plan of ``create_plan``.

    Returns:
        The request, with what the operator has to type.

    Raises:
        PlanBlockedError: If something is against the plan now.
        PlanChangedError: If it is not the plan any more.
        ApprovalError: If the request cannot be written.
    """
    plan = _require_ready(find_plan(plan_id))
    pending = find_pending_request()
    if pending is not None and (pending.action, pending.plan_id) == (action, plan_id):
        return RequestReceipt(**pending.model_dump())
    manifest, _ = load_scenario(plan.family)
    now = datetime.now(UTC)
    request = OperationRequest(
        request_id=f"req-{secrets.token_hex(6)}",
        action=action,
        plan_id=plan.plan_id,
        family=plan.family,
        revision=plan.revision,
        run_id=plan.run_id,
        variant=HARDENED_VARIANT,
        mode=manifest.mode,
        requested_by=Role.OPERATOR,
        cost=plan.cost,
        requested_at=now,
        expires_at=now + REQUEST_LIFE,
    )
    try:
        # The directory is not made here: it only exists while somebody agreed to the assistant.
        replace_file(_request_path(), request.model_dump_json(indent=2) + "\n")
    except OSError as exc:
        msg = f"cannot write {_request_path()}: {exc}"
        raise ApprovalError(msg) from exc
    return RequestReceipt(**request.model_dump())


def find_pending_request() -> OperationRequest | None:
    """Find the request that waits for a person.

    Returns:
        The request; ``None`` if there is none, or if it expired.
    """
    request = _load_request()
    return None if request is None or request.expires_at <= datetime.now(UTC) else request


def find_request(request_id: str) -> OpenRequest:
    """Look again at what was asked for, before somebody decides.

    Args:
        request_id: The one the client got.

    Returns:
        The request and its plan, which is still the same and has nothing against it.

    Raises:
        ApprovalError: If there is no such request, or it expired.
        PlanBlockedError: If something is against the plan now.
        PlanChangedError: If it is not the plan any more.
    """
    request = _load_request()
    if request is None or request.request_id != request_id:
        msg = (
            "there is no such request: another one took its place, it was used, or adlab assistant "
            "was set up again or turned off"
        )
        raise ApprovalError(msg)
    _require_time_left(request.expires_at, request.request_id)
    plan = _require_ready(find_plan(request.plan_id))
    return OpenRequest(request, plan, plan_run(request.family))


def approve_request(opened: OpenRequest) -> Approval:
    """Write down that the person at the terminal said yes. Only an interface to a person calls it.

    Args:
        opened: What that person was shown.

    Returns:
        The approval, for :func:`run_approved`.

    Raises:
        ApprovalError: If it cannot be written down, and then it is none.
    """
    request, now = opened.request, datetime.now(UTC)
    approval = Approval(
        **request.model_dump(exclude={"cost", "requested_at", "expires_at"}),
        approved_by=pwd.getpwuid(os.getuid()).pw_name,
        approved_at=now,
        expires_at=min(now + APPROVAL_LIFE, request.expires_at),
        limit=request.cost,
    )
    path = approval_journal_path()
    try:
        path.parent.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(approval.model_dump_json() + "\n")
            handle.flush()
            os.fsync(fd)
    except OSError as exc:
        msg = f"cannot write {path}: {exc}"
        raise ApprovalError(msg) from exc
    return approval


def run_approved(
    approval: Approval, backend: Backend | None = None, on_step: StepListener | None = None
) -> DeployedRun:
    """Carry out what was approved, once, and nothing else.

    The plan is compared again after the registry of the runs is locked and before anything is
    created. Every gate applies as to any other run.

    Args:
        approval: What :func:`approve_request` gave.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the name of each step that starts.

    Returns:
        The run, READY for its student.

    Raises:
        ApprovalError: If the approval expired, was used, or allows less than the run takes.
        PlanChangedError: If the run would be another one.
        AdlabError: If the deployment is refused; nothing was created.
        DeploymentError: If it stopped half-way; the run is FAILED, or QUARANTINED.
    """
    _require_time_left(approval.expires_at, approval.request_id)
    _use_up(approval)
    manifest, _ = load_scenario(approval.family)
    request = DeploymentRequest(
        scenario=approval.family,
        revision=approval.revision,
        seed=manifest.seed,  # the plan's: another one would give other names and addresses
        mode=approval.mode,
        variant=approval.variant,
    )
    return deploy_run(request, backend, on_step, partial(_require_same, approval))


def _require_same(approval: Approval, run: CompiledRun) -> None:
    if (run.run_id, name_plan(run)) != (approval.run_id, approval.plan_id):
        msg = f"{approval.plan_id} is not what would be built any more"
        raise PlanChangedError(msg)
    cost, limit = measure_cost(run).model_dump(), approval.limit.model_dump()
    above = [f"{name} {cost[name]} > {limit[name]}" for name in cost if cost[name] > limit[name]]
    if above:
        msg = f"the run is over the limit that was approved: {', '.join(above)}"
        raise ApprovalError(msg)


def _require_time_left(expires_at: datetime, request_id: str) -> None:
    if expires_at <= datetime.now(UTC):
        msg = f"{request_id} expired at {expires_at:%Y-%m-%d %H:%M} UTC"
        raise ApprovalError(msg)


def _require_ready(plan: Plan) -> Plan:
    if not plan.ready:
        causes = "; ".join(f"{blocker.code}: {blocker.evidence}" for blocker in plan.blockers)
        msg = f"{plan.plan_id} is blocked by {causes}"
        raise PlanBlockedError(msg)
    return plan


def _use_up(approval: Approval) -> None:
    request = _load_request()
    if request is not None and request.request_id == approval.request_id:
        with suppress(FileNotFoundError):
            _request_path().unlink()
            return
    msg = f"{approval.request_id} was used already, or taken back"
    raise ApprovalError(msg)


def _load_request() -> OperationRequest | None:
    """Read the request, if it was made under the consent of this moment.

    A client's process can write while somebody changes the consent, so the file alone says nothing.
    """
    consent = load_consent(Role.OPERATOR)
    if consent is None or not consent.may_request:
        return None
    try:
        request = OperationRequest.model_validate_json(_request_path().read_bytes())
    except (OSError, ValidationError):
        return None  # a request that cannot be read was never made
    return request if request.requested_at >= consent.enabled_at else None


def _request_path() -> Path:
    return assistant_dir() / "request.json"
