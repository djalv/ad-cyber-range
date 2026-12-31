"""Makes the objects an installation needs on a Proxmox host, with an administrator's credentials.

Only ``adlab install`` uses it, and only for what an approved plan says: the engine's own token
could not do any of this.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, TypeVar

from pydantic import BaseModel, TypeAdapter, ValidationError

from adlab.engine.installer import Action, Change, Item, Kind, make_grant
from adlab.errors import ProviderError
from adlab.providers.proxmox_api import UNEXPECTED_ANSWER

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

    from adlab.providers.proxmox_api import ProxmoxApi

TOKEN_LIFETIME = timedelta(days=180)

T = TypeVar("T")
Form = dict[str, str]


class _Pool(BaseModel):
    poolid: str
    comment: str = ""


class _Member(BaseModel):
    id: str
    name: str = ""


class _PoolContent(BaseModel):
    members: list[_Member] = []


class _Role(BaseModel):
    roleid: str
    privs: str = ""


class _User(BaseModel):
    userid: str
    enable: bool = True
    comment: str = ""


class _Token(BaseModel):
    tokenid: str
    privsep: bool = True
    expire: int = 0
    comment: str = ""


class _Storage(BaseModel):
    storage: str
    type: str
    path: str = ""
    content: str = ""


class _AclEntry(BaseModel):
    path: str
    roleid: str
    ugid: str  # a user, a token of theirs, or a group
    propagate: bool = True


class _NewSecret(BaseModel):
    value: str


class ProxmoxAdministrator:
    """Reads and makes a host's accounts, roles, pool and build storage."""

    def __init__(
        self, api: ProxmoxApi, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._api = api
        self._now = now

    def list_items(self, users: Collection[str]) -> tuple[Item, ...]:
        """Describe what exists, whoever it belongs to.

        Args:
            users: The users whose tokens matter.

        Returns:
            The items.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        pools = self._read(TypeAdapter(list[_Pool]), "/pools")
        roles = self._read(TypeAdapter(list[_Role]), "/access/roles")
        accounts = self._read(TypeAdapter(list[_User]), "/access/users")
        storages = self._read(TypeAdapter(list[_Storage]), "/storage")
        return (
            *(Item(Kind.POOL, pool.poolid, {}, pool.comment) for pool in pools),
            *(Item(Kind.ROLE, role.roleid, {"privs": _sort(role.privs)}) for role in roles),
            *(
                Item(Kind.USER, user.userid, {"enabled": _say(user.enable)}, user.comment)
                for user in accounts
            ),
            *(
                token
                for user in accounts
                if user.userid in users
                for token in self._list_tokens(user.userid)
            ),
            *(
                Item(
                    Kind.STORAGE,
                    item.storage,
                    {"content": _sort(item.content), "path": item.path, "type": item.type},
                )
                for item in storages
            ),
            *self._list_grants(),
        )

    def list_guests(self, pool: str) -> dict[str, str]:
        """List what is in a pool.

        Args:
            pool: The pool's name.

        Returns:
            The name of each VM, container or storage by its reference, e.g. ``qemu/9001``; nothing
            if there is no such pool.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        pools = self._read(TypeAdapter(list[_Pool]), "/pools")
        if pool not in {item.poolid for item in pools}:
            return {}
        content = self._read(TypeAdapter(list[_PoolContent]), f"/pools?poolid={pool}")
        return {member.id: member.name or member.id for item in content for member in item.members}

    def apply(self, change: Change) -> str | None:
        """Make one change of an approved plan.

        Args:
            change: The change.

        Returns:
            A token's new secret, which Proxmox shows only once; ``None`` for the rest.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        item = change.wanted
        if change.action is Action.REMOVE:
            self._remove(item)
            return None
        is_new = change.action is Action.CREATE
        if item.kind is Kind.TOKEN:
            return self._apply_token(change)
        if item.kind is Kind.POOL:
            self._api.write("POST" if is_new else "PUT", "/pools", _name("poolid", item))
        elif item.kind is Kind.ROLE:
            self._save("/access/roles", "roleid", item, {**item.values}, is_new=is_new)
        elif item.kind is Kind.USER:
            form = {"enable": "1", "comment": item.comment}
            self._save("/access/users", "userid", item, form, is_new=is_new)
        elif item.kind is Kind.STORAGE:
            form = {"storage": item.name, **item.values, "create-base-path": "1"}
            self._api.write("POST", "/storage", form)
        else:
            self._grant(item)
        return None

    def _remove(self, item: Item) -> None:
        user, _, token = item.name.partition("!")
        paths = {
            Kind.TOKEN: f"/access/users/{user}/token/{token}",
            Kind.USER: f"/access/users/{user}",
            Kind.POOL: f"/pools?poolid={item.name}",
        }
        self._api.remove(paths[item.kind])

    def _save(self, path: str, key: str, item: Item, form: Form, *, is_new: bool) -> None:
        if is_new:
            self._api.write("POST", path, {key: item.name, **form})
        else:
            self._api.write("PUT", f"{path}/{item.name}", form)

    def _apply_token(self, change: Change) -> str | None:
        user, _, name = change.wanted.name.partition("!")
        form = {"comment": change.wanted.comment, "privsep": "1"}
        if change.is_new_secret:
            form["expire"] = str(int((self._now() + TOKEN_LIFETIME).timestamp()))
            if change.found:
                form["regenerate"] = "1"
        method = "PUT" if change.found else "POST"
        data = self._api.write(method, f"/access/users/{user}/token/{name}", form)
        if not change.is_new_secret:
            return None
        return _parse(TypeAdapter(_NewSecret), data).value

    def _grant(self, item: Item) -> None:
        holders = item.values["holders"].split(",")
        form = {
            "path": item.values["path"],
            "roles": item.values["role"],
            "users": item.values["user"],
            "tokens": ",".join(holder for holder in holders if "!" in holder),
        }
        self._api.write("PUT", "/access/acl", form)

    def _list_tokens(self, user: str) -> list[Item]:
        tokens = self._read(TypeAdapter(list[_Token]), f"/access/users/{user}/token")
        now = self._now().timestamp()
        return [
            Item(
                Kind.TOKEN,
                f"{user}!{token.tokenid}",
                {
                    "privsep": _say(token.privsep),
                    "expired": _say(0 < token.expire <= now),
                },
                token.comment,
            )
            for token in tokens
        ]

    def _list_grants(self) -> list[Item]:
        holders: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        for entry in self._read(TypeAdapter(list[_AclEntry]), "/access/acl"):
            if entry.propagate:
                user = entry.ugid.partition("!")[0]
                holders[entry.roleid, entry.path, user].add(entry.ugid)
        return [make_grant(*key, accounts) for key, accounts in holders.items()]

    def _read(self, adapter: TypeAdapter[T], path: str) -> T:
        return _parse(adapter, self._api.read(path))


def _name(key: str, item: Item) -> Form:
    return {key: item.name, "comment": item.comment}


def _sort(names: str) -> str:
    return ",".join(sorted(names.split(",")))


def _say(value: bool) -> str:  # a formatter of one value
    return "yes" if value else "no"


def _parse(adapter: TypeAdapter[T], data: object) -> T:
    try:
        return adapter.validate_python(data)
    except ValidationError as exc:
        raise ProviderError(UNEXPECTED_ANSWER) from exc
