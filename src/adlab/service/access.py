"""Use cases: open a run's lab to its student, and close it (ADR-0029)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from ipaddress import IPv4Interface
from typing import TYPE_CHECKING

from adlab.engine.identities import ASSESSOR
from adlab.engine.runs import SECRETS_DIR, TFVARS_FILE, RunRegistry
from adlab.engine.states import RunState, access_allowed
from adlab.errors import RunError
from adlab.networking.wireguard import render_student_config
from adlab.service.backends import build_backend
from adlab.service.identities import PASSWORDS_FILE, PASSWORDS_VARIABLE
from adlab.service.journal import require_settled_platform
from adlab.service.run_secrets import load_passwords
from adlab.service.vault import RunVault
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from ipaddress import IPv4Network
    from pathlib import Path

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
    """What a student starts with: a WireGuard configuration, which is no secret, and an account."""

    config: str
    account: StudentAccount


def export_access(run_id: str, public_key: str, backend: Backend | None = None) -> Handover:
    """Open a run to the holder of a key, and hand over what that student starts with.

    Args:
        run_id: The run; its gates have passed.
        public_key: The student's WireGuard public key. The private one never leaves their machine.
        backend: The adapters; the installation's own if ``None``.

    Returns:
        The student's WireGuard configuration and domain account.

    Raises:
        RunError: If the run is not open to students or has no account for one, or the key is not
            one.
        ProviderError: If a change of the gateway is unfinished, or the gateway did not do it; the
            access is closed again.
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
        require_settled_platform()
        backend = backend or build_backend()
        run_dir = registry.root / run_id
        with RunVault(backend.sealer).opened(run_dir):
            networks, account = _read_start(run_dir)
        gateway = backend.gateway
        gateway.close_admin_path()  # the student and the controller are never in at the same time
        writer.record_access(run_id, is_open=True)  # first: a killed process may leave it open
        try:
            endpoint = gateway.authorize(public_key, networks)
        except BaseException:
            gateway.revoke()
            writer.record_access(run_id, is_open=False)
            raise
        if record.state is RunState.READY:
            writer.transition(run_id, RunState.ACTIVE, "access opened")
        return Handover(render_student_config(endpoint, networks), account)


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


def _read_start(run_dir: Path) -> tuple[tuple[IPv4Network, ...], StudentAccount]:
    """Read the networks a run was deployed on and the account it was built with."""
    path = run_dir / TFVARS_FILE
    try:
        definition = json.loads(path.read_text(encoding="utf-8"))
        addresses = [IPv4Interface(vm["ipv4_address"]) for vm in definition["vms"].values()]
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
    networks = tuple(sorted({address.network for address in addresses}))
    return networks, StudentAccount(ASSESSOR, domain, password)
