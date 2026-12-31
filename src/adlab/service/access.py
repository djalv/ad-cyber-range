"""Use cases: open a run's lab to its student, and close it (ADR-0029)."""

from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from adlab.engine.contract import render_contract
from adlab.engine.identities import ASSESSOR
from adlab.engine.runs import SECRETS_DIR, RunRegistry
from adlab.engine.states import ENGAGEMENT_STATES, RunState
from adlab.errors import RunError
from adlab.networking.wireguard import render_student_config
from adlab.service.backends import build_backend
from adlab.service.definitions import load_definition
from adlab.service.files import write_private
from adlab.service.gates import HIDDEN_FAMILY_MODES
from adlab.service.identities import PASSWORDS_FILE, PASSWORDS_VARIABLE
from adlab.service.journal import require_settled_platform
from adlab.service.run_secrets import load_passwords
from adlab.service.scenarios import load_engagement
from adlab.service.vault import AGREEMENT_FILE, RunVault
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from adlab.engine.contract import RunScope
    from adlab.engine.ports import AccessGateway
    from adlab.engine.runs import RunRecord, RunWriter
    from adlab.service.backends import Backend

# 32 bytes in base64: the last of the 43 characters carries only four bits.
PUBLIC_KEY = re.compile(r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=")


@dataclass(frozen=True)
class StudentAccount:
    """The ordinary domain account the run's client gives its assessor (ADR-0035)."""

    user: str
    domain: str
    password: str = field(repr=False)


@dataclass(frozen=True)
class Handover:
    """What a student starts with.

    Attributes:
        config: The WireGuard configuration, which is no secret.
        contract: The engagement's contract, in Markdown.
        contract_path: Where a copy of it stays, with the run's record.
    """

    config: str
    account: StudentAccount
    contract: str
    contract_path: Path


def export_access(
    run_id: str, public_key: str, backend: Backend | None = None, now: datetime | None = None
) -> Handover:
    """Open a run to the holder of a key, and hand over what that student starts with.

    The first time starts the engagement. Its end is set before anything opens, and another key
    does not move it.

    Args:
        run_id: The run; its gates have passed.
        public_key: The student's WireGuard public key. The private one never leaves their machine.
        backend: The adapters; the installation's own if ``None``.
        now: The time the engagement starts at; defaults to the clock's.

    Returns:
        The student's WireGuard configuration, domain account and contract.

    Raises:
        RunError: If the run is not open to students or has no account for one, its window is
            over, or the key is not one.
        ProviderError: If a change of the gateway is unfinished, nothing would end the engagement,
            or the gateway did not do it; the access is closed again.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        if record.state not in ENGAGEMENT_STATES:
            msg = f"run '{run_id}' is {record.state.value}; access opens only after its gates pass"
            raise RunError(msg)
        require_public_key(public_key)
        now = now or datetime.now(UTC)
        terms = load_engagement(record.scenario)
        closes_at = (record.activated_at or now) + terms.window.duration
        if closes_at <= now:
            msg = f"run '{run_id}': its window is over; close it with: adlab finish {run_id}"
            raise RunError(msg)
        require_settled_platform()
        backend = backend or build_backend()
        run_dir = registry.root / run_id
        with RunVault(backend.sealer).opened(run_dir):
            scope, account = _read_start(run_dir)
        hides_family = record.mode in HIDDEN_FAMILY_MODES
        contract = render_contract(terms, run_id, scope, closes_at, hides_family=hides_family)
        write_private(run_dir / AGREEMENT_FILE, contract)
        networks = tuple(sorted(scope.networks.values()))
        backend.gateway.close_admin_path()  # the student and the controller are never in together
        with ending_at(closes_at, record, writer, backend):
            endpoint = backend.gateway.authorize(public_key, networks)
        if record.state is RunState.READY:
            writer.transition(run_id, RunState.ACTIVE, "access opened")
        config = render_student_config(endpoint, networks)
        return Handover(config, account, contract, run_dir / AGREEMENT_FILE)


def revoke_access(run_id: str, backend: Backend | None = None) -> None:
    """Shut the student out of a run and check that they are out; any state will do.

    Args:
        run_id: The run.
        backend: The adapters; the installation's own if ``None``.

    Raises:
        RunError: If the run is unknown.
        ProviderError: If the gateway did not confirm it: the access may still be open.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        registry.get(run_id)
        (backend or build_backend()).gateway.revoke()
        writer.record_access(run_id, is_open=False)


def require_public_key(public_key: str) -> None:
    """Refuse what is not a WireGuard public key.

    Args:
        public_key: What the student gave.

    Raises:
        RunError: If it is not one.
    """
    if not PUBLIC_KEY.fullmatch(public_key):
        msg = "that is not a WireGuard public key (44 characters, from `wg pubkey`)"
        raise RunError(msg)


def shut_out(record: RunRecord, writer: RunWriter, backend: Backend) -> None:
    """Shut the student out before their time is over, and forget its end.

    Args:
        record: The run.
        writer: The registry's writer, with the lock held.
        backend: The adapters.

    Raises:
        ProviderError: If the gateway did not confirm it: the access may still be open, and the
            alarm still rings.
    """
    backend.gateway.revoke()
    writer.record_access(record.run_id, is_open=False)
    backend.alarm.cancel(record.run_id)


@contextmanager
def admin_path(gateway: AccessGateway) -> Iterator[None]:
    """Let the controller into the lab for one operation, and shut it out whatever happens.

    Args:
        gateway: The gateway.

    Raises:
        ProviderError: If it could not go in, or may still be in.
    """
    try:
        gateway.open_admin_path()
        yield
    finally:
        gateway.close_admin_path()


@contextmanager
def ending_at(
    closes_at: datetime, record: RunRecord, writer: RunWriter, backend: Backend
) -> Iterator[None]:
    """Set the end of a window before its access opens, and close what opened half-way.

    Args:
        closes_at: When the access closes by itself.
        record: The run.
        writer: The registry's writer, with the lock held.
        backend: The adapters.

    Raises:
        ProviderError: If nothing would end the window, or the access did not open.
    """
    backend.alarm.set(record.run_id, closes_at)
    writer.record_access(record.run_id, is_open=True)  # first: a killed process may leave it open
    try:
        yield
    except BaseException:
        backend.gateway.revoke()
        writer.record_access(record.run_id, is_open=False)
        if record.state is RunState.READY:  # the engagement has not started
            backend.alarm.cancel(record.run_id)
        raise


def _read_start(run_dir: Path) -> tuple[RunScope, StudentAccount]:
    """Read what a run was deployed as and the account it was built with."""
    definition = load_definition(run_dir)
    password = load_passwords(run_dir / SECRETS_DIR / PASSWORDS_FILE, PASSWORDS_VARIABLE).get(
        ASSESSOR
    )
    if password is None:
        msg = f"run '{run_dir.name}' has no account for a student; `adlab reset` makes one that has"
        raise RunError(msg)
    return definition.scope, StudentAccount(ASSESSOR, definition.domain, password)
