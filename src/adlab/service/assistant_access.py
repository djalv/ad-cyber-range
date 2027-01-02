"""Use cases: turn the assistant on, see who uses it, and turn it off (``adlab assistant``).

The consent is a file, and every request looks for it. Without the file there is no answer, also
for a client that is already connected.
"""

from __future__ import annotations

import json
import re
import shlex
import shutil
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from pydantic import BaseModel, ValidationError

from adlab.engine.runs import PRIVATE_DIR
from adlab.errors import AssistantConfigError, AssistantOffError
from adlab.models.assistant import (
    MAX_CLIENT_NAME,
    AssistantAccess,
    AssistantCall,
    AssistantConsent,
    AssistantStatus,
)
from adlab.models.roles import Role
from adlab.service.approvals import find_pending_request, withdraw_request
from adlab.service.files import read_file, replace_file
from adlab.settings import ASSISTANT_LAUNCHER, assistant_dir

if TYPE_CHECKING:
    from collections.abc import Callable

RecordT = TypeVar("RecordT", bound=BaseModel)

SERVERS = "mcpServers"  # the key that Claude, Cursor, LM Studio and others share
SERVER_NAMES = {Role.OPERATOR: "adlab", Role.STUDENT: "adlab-student"}
# What ssh takes as a destination, and never as an option; the remote shell never sees it.
SSH_HOST = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._@:-]*")
SEEN = {
    Role.OPERATOR: (
        "the version and the catalog; what a family needs and whether it fits; the checks of "
        "adlab doctor; plans; the phases, the gates and the errors of a run; the contract of its "
        "student; and an installation file, if you give it to the client yourself"
    ),
    Role.STUDENT: "the contract of a run: the client, the questions, the scope and the rules",
}
EXPOSURE = """\
An AI client sends what it reads to its model. A hosted model belongs to a company outside this \
installation, which may keep it. A local model keeps it on the machine that runs it.

It can read: {seen}.
Left out: passwords, keys and tokens. Names and addresses become pseudonyms. Of a blind or an exam \
run, neither the family nor a detail of a gate is said.
Everything is sanitized here first, but no filter knows every secret, and what was sent cannot be \
taken back.
{limit} It gets no credential, and nothing is sent unless the client asks for it.
adlab assistant disable ends it."""
ONLY_READS = "It only reads."
MAY_REQUEST = """\
It may also ask for a deployment of the safe variant. That starts nothing: adlab approve shows the \
plan to the person at this terminal, who says yes to exactly that plan, once. An AI client that \
has a shell on this machine could type that command itself, so run it on another one."""


def describe_exposure(role: Role, *, may_request: bool = False) -> str:
    """Say what a client would get, for whoever decides about it.

    Args:
        role: Whom the client would work for.
        may_request: Whether it could also ask for an operation.

    Returns:
        The text, which ends with the way back.
    """
    limit = MAY_REQUEST if may_request else ONLY_READS
    return EXPOSURE.format(seen=SEEN[role], limit=limit)


def limit_key(role: Role) -> str:
    """Say how a key for ssh can start the server and nothing else.

    Args:
        role: Whom the client that has the key works for.

    Returns:
        What goes before the public key in ``authorized_keys``.
    """
    return f'restrict,command="{shlex.join([str(ASSISTANT_LAUNCHER), *_list_options(role)])}"'


def describe_client(role: Role, ssh_host: str | None = None) -> dict[str, Any]:
    """Describe the server the way a client's configuration does.

    Args:
        role: Whom the client works for.
        ssh_host: How the client's machine reaches the controller; ``None`` on the controller.

    Returns:
        The configuration: which program to start, and no credential.

    Raises:
        AssistantConfigError: If the host is not a name that ssh takes.
    """
    options = _list_options(role)
    server = {"command": str(ASSISTANT_LAUNCHER), "args": options}
    if ssh_host is not None:
        if not SSH_HOST.fullmatch(ssh_host):
            msg = "the host for ssh is a name such as operator@controller"
            raise AssistantConfigError(msg)
        remote = shlex.quote(str(ASSISTANT_LAUNCHER))
        server = {
            "command": "ssh",
            "args": ["-T", "-o", "BatchMode=yes", ssh_host, remote, *options],
        }
    return {SERVERS: {SERVER_NAMES[role]: server}}


def enable_assistant(
    role: Role = Role.OPERATOR,
    *,
    config: Path | None = None,
    ssh_host: str | None = None,
    may_request: bool = False,
) -> dict[str, Any]:
    """Let clients ask, after somebody agreed to what ``describe_exposure`` says.

    Args:
        role: Whom the clients work for.
        config: A client's configuration file to add the server to; the rest of it stays.
        ssh_host: How the client's machine reaches the controller; ``None`` on the controller.
        may_request: Whether the clients may ask for an operation. Without it they only read,
            also if they could ask before.

    Returns:
        The configuration of the client.

    Raises:
        AssistantConfigError: If the client's file cannot be read or written, the host is not a
            name that ssh takes, or a student would ask for operations. Nothing was turned on.
    """
    if may_request and role is not Role.OPERATOR:
        msg = "a student's client may only ask for the briefing, and not for an operation"
        raise AssistantConfigError(msg)
    described = describe_client(role, ssh_host)
    if role is Role.OPERATOR and not may_request:
        withdraw_request()
    before = _load(_consent_path(role), AssistantConsent)
    configs = before.configs if before else ()
    if config is not None:
        target = config.expanduser().resolve()  # a link to a file somewhere else stays a link
        _change_servers(target, lambda servers: servers | described[SERVERS])
        configs = tuple(dict.fromkeys([*configs, str(target)]))
    consent = AssistantConsent(
        role=role, enabled_at=datetime.now(UTC), configs=configs, may_request=may_request
    )
    try:
        assistant_dir().mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
        replace_file(_consent_path(role), consent.model_dump_json(indent=2) + "\n")
    except OSError as exc:
        msg = f"cannot write {_consent_path(role)}: {exc}"
        raise AssistantConfigError(msg) from exc
    return described


def require_assistant(role: Role) -> None:
    """Refuse a client nobody agreed to.

    Args:
        role: Whom it works for.

    Raises:
        AssistantOffError: If the assistant is off for this identity.
    """
    if _load(_consent_path(role), AssistantConsent) is None:
        msg = (
            f"the assistant is off for the {role.value}; adlab assistant setup says what would "
            "leave, and turns it on"
        )
        raise AssistantOffError(msg)


def may_request(role: Role) -> bool:
    """Say whether clients may ask for an operation.

    Args:
        role: Whom they work for.

    Returns:
        Whether the operator agreed to that as well.
    """
    consent = _load(_consent_path(role), AssistantConsent)
    return consent is not None and consent.may_request


def record_call(role: Role, client: str, operation: str, *, is_error: bool) -> None:
    """Remember the last request, for ``adlab assistant status``.

    Nothing is kept of a client nobody agreed to. A record that cannot be written is no reason to
    refuse an answer. The directory is not made here: a request that was on its way while the
    assistant was turned off would bring it back.

    Args:
        role: Whom the client works for.
        client: What it calls itself.
        operation: What it asked; empty if there is no such operation.
        is_error: Whether it got an error.
    """
    if _load(_consent_path(role), AssistantConsent) is None:
        return
    name = "".join(character for character in client if character.isprintable())
    call = AssistantCall(
        at=datetime.now(UTC),
        client=name[:MAX_CLIENT_NAME],
        operation=operation,
        is_error=is_error,
    )
    with suppress(OSError):
        replace_file(_call_path(role), call.model_dump_json() + "\n")


def find_assistant_status() -> AssistantStatus:
    """Say who may ask, who asked last, and what waits for a person.

    Returns:
        One entry for each identity, and the request.
    """
    return AssistantStatus(
        roles=tuple(_find_access(role) for role in Role), request=find_pending_request()
    )


def disable_assistant() -> tuple[str, ...]:
    """Take the consent back from every identity, and remove what ``enable_assistant`` wrote.

    Nothing else is touched: a run goes on, and so does a deployment.

    Returns:
        The clients' files that still name the server, because they cannot be read or written.

    Raises:
        AssistantConfigError: If the consent itself cannot be removed.
    """
    consents = [_load(_consent_path(role), AssistantConsent) for role in Role]
    try:
        # First: whatever happens to the clients' files, nobody gets an answer any more.
        shutil.rmtree(assistant_dir())
    except FileNotFoundError:
        pass
    except OSError as exc:
        msg = f"cannot remove {assistant_dir()}: {exc}"
        raise AssistantConfigError(msg) from exc
    left = []
    for consent in filter(None, consents):
        name = SERVER_NAMES[consent.role]
        for config in consent.configs:
            try:
                _remove_server(Path(config), name)
            except AssistantConfigError:
                left.append(config)
    return tuple(dict.fromkeys(left))


def _list_options(role: Role) -> list[str]:
    return ["--student"] if role is Role.STUDENT else []


def _find_access(role: Role) -> AssistantAccess:
    consent = _load(_consent_path(role), AssistantConsent)
    if consent is None:
        return AssistantAccess(role=role, enabled=False)
    return AssistantAccess(
        role=role,
        enabled=True,
        mode="requests" if consent.may_request else "read-only",
        enabled_at=consent.enabled_at,
        configs=consent.configs,
        last_call=_load(_call_path(role), AssistantCall),
    )


def _consent_path(role: Role) -> Path:
    return assistant_dir() / f"{role.value}.json"


def _call_path(role: Role) -> Path:
    return assistant_dir() / f"{role.value}-last-call.json"


def _load(path: Path, model: type[RecordT]) -> RecordT | None:
    """Read a record; one that cannot be read is none, which for a consent means no."""
    try:
        return model.model_validate_json(path.read_bytes())
    except (OSError, ValidationError):
        return None


def _remove_server(path: Path, name: str) -> None:
    if path.exists():
        _change_servers(
            path, lambda servers: {key: value for key, value in servers.items() if key != name}
        )


def _change_servers(path: Path, change: Callable[[dict[str, Any]], dict[str, Any]]) -> None:
    """Change the servers of a client's file, and nothing else in it."""
    document = _read_config(path)
    servers = document.get(SERVERS, {})
    if not isinstance(servers, dict):
        msg = f"{path}: {SERVERS} is not an object"
        raise AssistantConfigError(msg)
    changed = change(servers)
    if changed == servers:
        return
    text = json.dumps(document | {SERVERS: changed}, indent=2, ensure_ascii=False) + "\n"
    try:
        replace_file(path, text)
    except OSError as exc:
        msg = f"cannot write {path}: {exc}"
        raise AssistantConfigError(msg) from exc


def _read_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        document = json.loads(read_file(path, AssistantConfigError))
    except (ValueError, RecursionError):
        document = None  # the parser's message would quote the file, which may hold a token
    if not isinstance(document, dict):
        msg = f"{path} is not a JSON object; add the server to it by hand"
        raise AssistantConfigError(msg)
    return document
