"""Use case: make the gateway converge to its policy, as a transaction (``adlab gateway``).

Specification §13.5 and ADR-0036. From the second phase to the last one the rules that let somebody
into the lab are disabled on the gateway itself, so whatever interrupts it leaves them so.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import groupby
from typing import TYPE_CHECKING

from adlab.engine.gateway_policy import (
    ADMIN_PEER,
    STUDENT_PEER,
    WAY_RULES,
    hold_closed,
    list_policy,
)
from adlab.engine.gateway_state import (
    compare_policy,
    find_wan,
    list_drift,
    list_open_ways,
    list_openings,
)
from adlab.engine.installer import Action, Change, Item, Kind, mark_item
from adlab.engine.runs import RunRegistry
from adlab.errors import AdlabError, InstallationError, ProviderError
from adlab.networking.gateway_ssh import SshGateway
from adlab.networking.opnsense import get_gateway_host
from adlab.providers.secret_store import AgeSecretStore
from adlab.service.access import PUBLIC_KEY
from adlab.service.gateway_journal import (
    Entry,
    Outcome,
    Phase,
    find_unfinished,
    make_entry,
    record,
)
from adlab.service.installer import InstallationPlan, make_plan, require_approved
from adlab.service.scenarios import load_installation
from adlab.settings import GATEWAY_PROGRAM, installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from adlab.engine.gateway_state import GatewayState
    from adlab.engine.ports import GatewayAdministrator, SecretStore
    from adlab.models import Installation

TESTED_SERIES, TESTED_VERSION = "26.1.", "26.1.6_2"  # docs/support-matrix.md


@dataclass(frozen=True)
class GatewayTools:
    """What a change reads and writes."""

    gateway: GatewayAdministrator
    store: SecretStore


def open_gateway() -> GatewayTools:
    """Prepare to sign in to the gateway with the administrator's SSH key.

    Returns:
        What the use cases need.

    Raises:
        ProviderError: If the settings do not say where the gateway is.
    """
    return GatewayTools(SshGateway(get_gateway_host(), GATEWAY_PROGRAM), AgeSecretStore())


def plan_gateway(tools: GatewayTools, controller_key: str = "") -> InstallationPlan:
    """Compare the gateway with its policy; change nothing.

    Args:
        tools: What to read it with.
        controller_key: The controller's WireGuard public key, for a gateway that does not have it
            or to replace the one it has.

    Returns:
        The plan; without changes, the gateway is as it should be.

    Raises:
        InstallationError: If there is no valid installation file, or the key is not one.
        ProviderError: If the gateway cannot be read.
    """
    return _make_plan(tools, load_installation(installation_path()), controller_key)


def apply_gateway(plan_id: str, tools: GatewayTools, controller_key: str = "") -> InstallationPlan:
    """Do what an approved plan says, with the lab closed until the result is verified.

    Args:
        plan_id: The plan somebody approved.
        tools: What to change the gateway with.
        controller_key: The one the plan was made with.

    Returns:
        What is left: nothing.

    Raises:
        InstallationError: If the plan is another one now, something forbids it, or it stopped
            half-way. Then nobody is let into the lab until another attempt ends or it is undone.
        ProviderError: If the gateway cannot be read.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing():
        installation = load_installation(installation_path())
        plan = _make_plan(tools, installation, controller_key)  # phase 1, discovery
        require_approved(plan, plan_id, "adlab gateway")
        _Transaction(tools, installation, plan, controller_key).run()
        return _make_plan(tools, installation, controller_key)


def restore_gateway(tools: GatewayTools) -> None:
    """Undo a change that did not end: put back what the gateway had before it.

    Args:
        tools: What to change the gateway with.

    Raises:
        InstallationError: If the last change ended.
        ProviderError: If the gateway does not have that configuration any more, or a way into the
            lab is open afterwards.
        RunLockedError: If another operation is under way.
    """
    with RunRegistry(runs_dir()).writing():
        unfinished = find_unfinished()
        if not unfinished:
            msg = "the last change of the gateway ended: there is nothing to undo"
            raise InstallationError(msg)
        first = unfinished[0]
        with _record_phase(make_entry(first.plan_id, Phase.RESTORE, first.revision)):
            tools.gateway.restore(first.revision)
            ways = list_open_ways(tools.gateway.read())
            if ways:
                msg = f"{', '.join(ways)} is still open on the gateway"
                raise ProviderError(msg)


class _Transaction:
    """The phases after the plan."""

    def __init__(
        self,
        tools: GatewayTools,
        installation: Installation,
        plan: InstallationPlan,
        controller_key: str,
    ) -> None:
        self._gateway, self._store = tools.gateway, tools.store
        self._installation = installation
        self._plan = plan
        self._key = controller_key
        self._revision = ""

    def run(self) -> None:
        state = self._gateway.read()
        policy = _write_policy(self._installation, state, self._key)
        closed = hold_closed(policy)
        self._revision = self._gateway.get_revision()
        changes = ", ".join(map(_name_change, self._plan.changes))
        with self._phase(Phase.PROTECTION, f"OPNsense {state.version}: {changes}"):
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            self._store.back_up(f"opnsense-config-{stamp}", self._gateway.fetch_config())
            savepoint = self._gateway.apply(self._list_closing_changes(state))
        with self._phase(Phase.CONFIGURATION):
            for batch in self._list_batches(closed):
                self._gateway.write(batch)
        with self._phase(Phase.APPLICATION):
            self._gateway.apply((), savepoint)
        with self._phase(Phase.VERIFICATION):
            state = self._verify(closed)
            self._gateway.confirm(savepoint)
        with self._phase(Phase.RELEASE):
            # Only the rules that were held: the tables they read stay empty until the engine has a
            # run whose gates passed.
            self._gateway.apply(self._compare(policy, state))
            self._verify(policy)

    @contextmanager
    def _phase(self, phase: Phase, detail: str = "") -> Iterator[None]:
        entry = make_entry(self._plan.plan_id, phase, self._revision)
        with _record_phase(entry.model_copy(update={"detail": detail})):
            yield

    def _list_closing_changes(self, state: GatewayState) -> list[Change]:
        """Disable whatever lets somebody in, and mark it: it is the installation's from now on."""
        owner = self._installation.installation_id
        return [
            Change(
                Action.CHANGE,
                mark_item(replace(old, values={"enabled": "0"}), old, owner),
                old,
            )
            for old in state.items
            if (old.kind is Kind.RULE and old.name in WAY_RULES)
            or (old.kind is Kind.PEER and old.name == STUDENT_PEER)
        ]

    def _list_batches(self, policy: Sequence[Item]) -> Iterator[tuple[Change, ...]]:
        """Split the changes by kind: a rule may only name an alias that is saved already."""
        changes = self._compare(policy, self._gateway.read())
        approved = {(change.wanted.kind, change.wanted.name) for change in self._plan.changes}
        others = [
            _name_change(change)
            for change in changes
            if (change.wanted.kind, change.wanted.name) not in approved
        ]
        if others:
            msg = f"somebody else changed it, and nobody approved: {', '.join(others)}"
            raise ProviderError(msg)
        for _, batch in groupby(changes, lambda c: (c.action is Action.REMOVE, c.wanted.kind)):
            yield tuple(batch)

    def _compare(self, policy: Iterable[Item], state: GatewayState) -> tuple[Change, ...]:
        result = compare_policy(policy, state, self._installation.installation_id)
        if result.blockers:
            raise ProviderError("; ".join(result.blockers))
        return result.changes

    def _verify(self, policy: Sequence[Item]) -> GatewayState:
        """Read everything back: what is saved, what is loaded, and in which order."""
        state = self._gateway.read()
        wrong = [f"still to do: {_name_change(c)}" for c in self._compare(policy, state)]
        wrong += [*list_drift(policy, state), *list_openings(policy, state)]
        wrong += [f"{table} is open" for table in list_open_ways(state)]
        if wrong:
            raise ProviderError("; ".join(wrong))
        return state


def _make_plan(
    tools: GatewayTools, installation: Installation, controller_key: str
) -> InstallationPlan:
    state = tools.gateway.read()
    policy = _write_policy(installation, state, controller_key)
    result = compare_policy(policy, state, installation.installation_id)
    blockers, notes = list(result.blockers), list(result.notes)
    if not state.version.startswith(TESTED_SERIES):
        blockers.append(f"OPNsense {state.version} was never tested; {TESTED_VERSION} was")
    elif state.version != TESTED_VERSION:
        notes.append(f"OPNsense {state.version} was never tested; {TESTED_VERSION} was")
    run = RunRegistry(runs_dir()).find_active()
    if run:
        blockers.append(
            f"run {run.run_id} is {run.state.value}, and its gates passed with the policy as it "
            "is: destroy it first"
        )
    blockers += list_openings(policy, state)
    result = replace(
        result,
        changes=(*result.changes, *_list_unsaved_changes(policy, state, result.changes)),
        blockers=tuple(blockers),
        notes=tuple(notes),
    )
    return make_plan(
        installation.installation_id, f"the gateway, {find_wan(state).address.ip}", result
    )


@contextmanager
def _record_phase(entry: Entry) -> Iterator[None]:
    record(entry)
    try:
        yield
    except AdlabError as exc:
        failed = {"at": datetime.now(UTC), "outcome": Outcome.FAILED, "detail": str(exc)}
        record(entry.model_copy(update=failed))
        msg = (
            f"stopped in {entry.phase.value}: {exc}\n"
            "The engine lets nobody into the lab until this is settled: run `adlab gateway` again "
            "to finish it, or `adlab gateway --restore` to undo it"
        )
        raise InstallationError(msg) from exc
    record(entry.model_copy(update={"at": datetime.now(UTC), "outcome": Outcome.DONE}))


def _write_policy(
    installation: Installation, state: GatewayState, controller_key: str
) -> tuple[Item, ...]:
    if controller_key and not PUBLIC_KEY.fullmatch(controller_key):
        msg = "--controller-key is not a WireGuard public key (44 characters, from `wg pubkey`)"
        raise InstallationError(msg)
    protected = [host.address for host in installation.network.protected]
    policy = list_policy(find_wan(state).address, protected)
    if not controller_key:
        return policy
    return tuple(
        replace(item, values={**item.values, "pubkey": controller_key})
        if (item.kind, item.name) == (Kind.PEER, ADMIN_PEER)
        else item
        for item in policy
    )


def _list_unsaved_changes(
    policy: Sequence[Item], state: GatewayState, changes: Sequence[Change]
) -> Iterator[Change]:
    """Say what a plan has to do beyond the saved objects: finish, or load what is saved."""
    reasons = [
        f"the last change stopped in {entry.phase.value}" for entry in find_unfinished()[-1:]
    ]
    if all(change.action is Action.ADOPT for change in changes):
        reasons += list_drift(policy, state)  # with other changes to load, it says nothing new
    if reasons:
        wanted = Item(Kind.FILTER, "loaded rules", {"state": "as the policy says"})
        yield Change(Action.CHANGE, wanted, replace(wanted, values={"state": "; ".join(reasons)}))


def _name_change(change: Change) -> str:
    return f"{change.action.value} {change.wanted.kind.value} {change.wanted.name}"
