"""What an installation is made of on its provider, and what a host lacks of it (ADR-0034).

Pure rules: an adapter reads what exists, and does only what an approved plan says. The accounts and
their privileges are explained in docs/guides/proxmox-automation-account.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from adlab.preflight.platform import BRIDGE_PATH, POOL_PATH, POOL_RIGHTS
from adlab.validation.gates import LAB_BRIDGE

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

ENGINE_USER, ENGINE_TOKEN = "adlab@pve", "adlab@pve!terraform"
BUILDER_USER, BUILDER_TOKEN = "packer@pve", "packer@pve!packer"
USERS = (ENGINE_USER, BUILDER_USER)
BUILD_STORAGE = "adlab-build"
MARK = re.compile(r"\[adlab:(?P<owner>[a-z0-9-]+)\]")


class Kind(StrEnum):
    """What an item is."""

    POOL = "pool"
    ROLE = "role"
    USER = "user"
    TOKEN = "token"  # noqa: S105  # a kind of item, not a secret
    STORAGE = "storage"
    BRIDGE = "bridge"
    GRANT = "grant"
    IMAGE = "image"  # a release template (ADR-0041)
    RECORD = "record"  # what adlab wrote about the installation
    # On the gateway (ADR-0036).
    SETTING = "setting"
    INTERFACE = "interface"
    VLAN = "vlan"
    PEER = "peer"
    INSTANCE = "instance"
    ALIAS = "alias"
    GROUP = "group"
    RULE = "rule"
    FILTER = "filter"  # what pf has loaded


# The ones Proxmox and OPNsense keep a comment for.
MARKED = frozenset({Kind.POOL, Kind.USER, Kind.TOKEN, Kind.VLAN, Kind.ALIAS, Kind.GROUP, Kind.RULE})
# Other things may be using them as they are.
FIXED = frozenset({Kind.STORAGE, Kind.BRIDGE, Kind.INTERFACE, Kind.VLAN})


class Action(StrEnum):
    """What has to be done about an item."""

    CREATE = "create"
    CHANGE = "change"
    ADOPT = "adopt"  # it is as it should be, and gets the installation's mark
    REMOVE = "remove"  # it has the installation's mark, and is not needed any more
    BY_HAND = "by hand"


@dataclass(frozen=True)
class Item:
    """One object of the provider or of the gateway.

    Attributes:
        values: Its settings, as far as the installation cares.
        comment: Where the installation's mark goes; empty for what has no comment.
        ref: What the gateway calls it, if its name is not enough.
    """

    kind: Kind
    name: str
    values: Mapping[str, str]
    comment: str = ""
    ref: str = ""


@dataclass(frozen=True)
class Change:
    """One line of the plan.

    Attributes:
        found: What exists by that name; ``None`` if nothing does.
    """

    action: Action
    wanted: Item
    found: Item | None

    @property
    def is_new_secret(self) -> bool:
        """Whether a token gets a secret: it is new, it expired, or its secret was lost."""
        if self.wanted.kind is not Kind.TOKEN:
            return False
        return self.found is None or any(
            self.found.values.get(key) != self.wanted.values[key] for key in ("expired", "secret")
        )


@dataclass(frozen=True)
class Comparison:
    """How a host differs from what an installation wants.

    Attributes:
        blockers: Why nothing may be done yet.
        notes: What the operator should know, and nobody will change.
    """

    changes: tuple[Change, ...]
    blockers: tuple[str, ...]
    notes: tuple[str, ...]


def list_wanted(node: str, storage: str) -> tuple[Item, ...]:
    """List what an installation needs on a host, in the order it has to be made.

    Args:
        node: The node the runs are on.
        storage: The storage of the templates and of the runs' disks.

    Returns:
        The items, without the installation's mark.
    """
    return (
        Item(Kind.POOL, "adlab", {}, "AD Cyber Range: every lab VM and template"),
        _role("AdlabTerraform", POOL_RIGHTS),
        _role("AdlabPacker", POOL_RIGHTS | {"VM.Console"}),
        _role("AdlabIsoUser", {"Datastore.Audit", "Datastore.AllocateTemplate"}),
        _role("AdlabNodeAudit", {"Sys.Audit"}),
        _user(ENGINE_USER, "Terraform automation"),
        _user(BUILDER_USER, "Packer template builds"),
        _token(ENGINE_TOKEN, "PROXMOX_VE_API_TOKEN"),
        _token(BUILDER_TOKEN, "PROXMOX_TOKEN"),
        Item(
            Kind.STORAGE,
            BUILD_STORAGE,
            {"content": "iso,snippets", "path": f"/var/lib/{BUILD_STORAGE}", "type": "dir"},
        ),
        Item(Kind.BRIDGE, LAB_BRIDGE, {"addresses": "", "ports": "", "vlan aware": "yes"}),
        _grant("AdlabTerraform", POOL_PATH, ENGINE_TOKEN),
        _grant("PVEDatastoreUser", f"/storage/{storage}", ENGINE_TOKEN),
        _grant("PVESDNUser", BRIDGE_PATH, ENGINE_TOKEN),
        _grant("AdlabNodeAudit", f"/nodes/{node}", ENGINE_TOKEN),
        _grant("AdlabPacker", POOL_PATH, BUILDER_TOKEN),
        _grant("PVEDatastoreUser", f"/storage/{storage}", BUILDER_TOKEN),
        _grant("AdlabIsoUser", "/storage/local", BUILDER_TOKEN),
        _grant("PVEDatastoreAdmin", f"/storage/{BUILD_STORAGE}", BUILDER_TOKEN),
        _grant("PVESDNUser", BRIDGE_PATH, BUILDER_TOKEN),
        _grant("PVESDNUser", "/sdn/zones/localnetwork/vmbr0", BUILDER_TOKEN),
    )


def compare(wanted: Iterable[Item], found: Iterable[Item], installation_id: str) -> Comparison:
    """Compare a host with what an installation wants.

    Args:
        wanted: What it needs, in order.
        found: What exists, whoever it belongs to.
        installation_id: The installation, which marks what is its own.

    Returns:
        The differences; none at all once the installation is complete.
    """
    existing = {(item.kind, item.name): item for item in found}
    changes, blockers = [], []
    names = set()
    for item in wanted:
        names.add((item.kind, item.name))
        old = existing.get((item.kind, item.name))
        blocker = _find_blocker(item, old, installation_id)
        if blocker:
            blockers.append(blocker)
        elif action := _choose_action(item, old, installation_id):
            changes.append(Change(action, mark_item(item, old, installation_id), old))
    notes = tuple(
        f"{item.name} is not part of the installation; remove it by hand if nobody needs it"
        for key, item in existing.items()
        if item.kind is Kind.GRANT and item.values["user"] in USERS and key not in names
    )
    return Comparison(tuple(changes), tuple(blockers), notes)


def get_owner(item: Item) -> str:
    """Tell which installation an object belongs to, by its mark.

    Args:
        item: The object.

    Returns:
        The installation; empty if it has no mark.
    """
    mark = MARK.search(item.comment)
    return mark["owner"] if mark else ""


def make_grant(role: str, path: str, user: str, holders: Iterable[str]) -> Item:
    """Describe a role that somebody has on a path.

    Args:
        role: The role.
        path: What it is on.
        user: The user, for itself or through its tokens.
        holders: Which of the two have it: a token's rights are those that both have.

    Returns:
        The item.
    """
    values = {"path": path, "role": role, "user": user, "holders": ",".join(sorted(holders))}
    return Item(Kind.GRANT, f"{role} on {path} for {user}", values)


def mark_item(item: Item, old: Item | None, installation_id: str) -> Item:
    """Give an item the installation's mark, next to the comment it already has.

    Args:
        item: The item, as the installation wants it.
        old: What exists by its name, if anything does.
        installation_id: The installation.

    Returns:
        The item, or the same one if there is nowhere to put a mark.
    """
    if item.kind not in MARKED:
        return item
    comment = old.comment if old else item.comment
    mark = f"[adlab:{installation_id}]"
    marked = comment if mark in comment else f"{comment} {mark}".strip()
    return replace(item, comment=marked)


def _role(name: str, privileges: Iterable[str]) -> Item:
    return Item(Kind.ROLE, name, {"privs": ",".join(sorted(privileges))})


def _user(name: str, purpose: str) -> Item:
    return Item(Kind.USER, name, {"enabled": "yes"}, f"{purpose} (tokens only, no password)")


def _token(name: str, secret: str) -> Item:
    values = {"privsep": "yes", "expired": "no", "secret": secret}
    return Item(Kind.TOKEN, name, values, "AD Cyber Range")


def _grant(role: str, path: str, token: str) -> Item:
    user = token.partition("!")[0]
    return make_grant(role, path, user, (user, token))


def _find_blocker(item: Item, old: Item | None, installation_id: str) -> str:
    if old is None:
        return ""
    owner = get_owner(old)
    if owner not in {"", installation_id}:
        return f"{item.kind} {item.name} belongs to the installation {owner}"
    if item.kind in FIXED and _differs(item, old):
        settings = ", ".join(f"{key}: {old.values[key] or 'none'}" for key in sorted(item.values))
        return f"{item.kind} {item.name} exists with other settings ({settings})"
    return ""


def _choose_action(item: Item, old: Item | None, installation_id: str) -> Action | None:
    if old is None:
        return Action.BY_HAND if item.kind is Kind.BRIDGE else Action.CREATE
    if _differs(item, old):
        return Action.CHANGE
    is_marked = item.kind not in MARKED or f"[adlab:{installation_id}]" in old.comment
    return None if is_marked else Action.ADOPT


def _differs(item: Item, old: Item) -> bool:
    if item.kind is Kind.GRANT:  # another token of the user may have it too
        return not _split(item.values["holders"]) <= _split(old.values["holders"])
    return any(old.values.get(key) != value for key, value in item.values.items())


def _split(holders: str) -> set[str]:
    return set(holders.split(","))
