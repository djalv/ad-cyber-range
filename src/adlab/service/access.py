"""Use cases: open a run's lab to its student, and close it (ADR-0029)."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from ipaddress import IPv4Interface
from typing import TYPE_CHECKING

from adlab.engine.addressing import SEGMENT_VLANS
from adlab.engine.contract import RunScope, render_contract
from adlab.engine.identities import ASSESSOR
from adlab.engine.runs import SECRETS_DIR, TFVARS_FILE, RunRegistry
from adlab.engine.states import RunState, access_allowed
from adlab.errors import RunError
from adlab.networking.wireguard import render_student_config
from adlab.service.backends import build_backend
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
        if not access_allowed(record.state):
            msg = f"run '{run_id}' is {record.state.value}; access opens only after its gates pass"
            raise RunError(msg)
        if not PUBLIC_KEY.fullmatch(public_key):
            msg = "that is not a WireGuard public key (44 characters, from `wg pubkey`)"
            raise RunError(msg)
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
        with _ending_at(closes_at, record, writer, backend):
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


@contextmanager
def _ending_at(
    closes_at: datetime, record: RunRecord, writer: RunWriter, backend: Backend
) -> Iterator[None]:
    """Set the end of the engagement before its access opens, and close what opened half-way."""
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
    path = run_dir / TFVARS_FILE
    try:
        definition = json.loads(path.read_text(encoding="utf-8"))
        addresses = {
            name: IPv4Interface(vm["ipv4_address"]) for name, vm in definition["vms"].items()
        }
        vlans = {vm["vlan_id"]: addresses[name].network for name, vm in definition["vms"].items()}
        domain = str(definition["dns_domain"])
    except (OSError, ValueError, KeyError) as exc:
        msg = f"cannot read the run's definition, {path}"
        raise RunError(msg) from exc
    password = load_passwords(run_dir / SECRETS_DIR / PASSWORDS_FILE, PASSWORDS_VARIABLE).get(
        ASSESSOR
    )
    if password is None:
        msg = f"run '{run_dir.name}' has no account for a student; `adlab reset` makes one that has"
        raise RunError(msg)
    scope = RunScope(
        hosts={name: address.ip for name, address in addresses.items()},
        networks={
            segment.value: vlans[vlan] for segment, vlan in SEGMENT_VLANS.items() if vlan in vlans
        },
    )
    return scope, StudentAccount(ASSESSOR, domain, password)
