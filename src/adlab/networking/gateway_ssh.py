"""Changes the gateway's base configuration over SSH, with an administrator's key (ADR-0036).

The gateway's side is networking/opnsense/gateway.php, which travels with every request. The engine
never uses this: its own key opens two tables and nothing else (networking/opnsense.py).
"""

from __future__ import annotations

import json
import re
import subprocess
from base64 import b64encode
from typing import TYPE_CHECKING, TypeVar

from pydantic import BaseModel, ValidationError

from adlab.engine.gateway_policy import WAYS
from adlab.engine.gateway_state import OLD_PREFIX, Device, GatewayState, LoadedRule
from adlab.engine.installer import MARK, MARKED, Action, Item, Kind
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from pathlib import Path

    from adlab.engine.installer import Change

USER = "root"
SSH_OPTIONS = ("BatchMode=yes", "ConnectTimeout=5", "StrictHostKeyChecking=yes")
SSH_CONNECTION_FAILED = 255
TIMEOUT_SECONDS = 180  # a reload of everything takes some seconds
CONFIG_FILE = "/conf/config.xml"
CONFIG_END = "</opnsense>"
CONFIG_EMPTY = "<opnsense/>"
NAME_FIELDS = {  # a rule has none: its comment names it
    Kind.ALIAS: "name",
    Kind.GROUP: "ifname",
    Kind.PEER: "name",
    Kind.INSTANCE: "name",
}
LABEL = re.compile(r'(?P<text>.*) label "(?P<label>[^"]*)"')
ADDRESS = re.compile(r"\tinet (?P<address>\S+) ")


class _SavedItem(BaseModel):
    kind: Kind
    ref: str
    name: str
    comment: str
    values: dict[str, str]


class _State(BaseModel):
    """What ``read`` answers."""

    version: str
    items: list[_SavedItem]
    is_filtering: bool
    rules: list[str]
    nat: list[str]
    tables: dict[str, list[str]]
    devices: list[str]
    listeners: list[str]


class _Saved(BaseModel):
    """What every other step answers: the name of the configuration that is saved now."""

    revision: str


AnswerT = TypeVar("AnswerT", bound=BaseModel)


class SshGateway:
    """One gateway, as its administrator."""

    def __init__(self, host: str, program: Path) -> None:
        self._target = f"{USER}@{host}"
        self._program = program

    def read(self) -> GatewayState:
        """Describe what the gateway has saved and what it is doing, without changing it.

        Returns:
            Its state; no private key is in it.

        Raises:
            ProviderError: If it cannot be reached or gives a strange answer.
        """
        return parse_state(self._request("read"))

    def get_revision(self) -> str:
        """Name the configuration that is saved now, for ``restore``.

        Returns:
            Its name, which is the one of OPNsense's own backup of it.

        Raises:
            ProviderError: If it cannot be reached.
        """
        return self._change("revision")

    def fetch_config(self) -> str:
        """Fetch the whole configuration. It holds secrets: only for an encrypted backup.

        Returns:
            The content of ``config.xml``.

        Raises:
            ProviderError: If it did not arrive whole.
        """
        config = self._run("give its configuration", "", "cat", CONFIG_FILE)
        if not config.rstrip().endswith((CONFIG_END, CONFIG_EMPTY)):
            msg = "the gateway did not give its whole configuration"
            raise ProviderError(msg)
        return config

    def write(self, changes: Iterable[Change]) -> None:
        """Save changes; pf goes on with what it had.

        Args:
            changes: The changes, all of one kind or of kinds that do not name each other.

        Raises:
            ProviderError: If one is not valid, and then none is saved.
        """
        self._change("write", changes=[_describe(change) for change in changes])

    def apply(self, changes: Iterable[Change], savepoint: str = "") -> str:
        """Close both ways into the lab, save changes and load everything.

        Args:
            changes: The changes.
            savepoint: Which rules OPNsense goes back to if nobody confirms within a minute. Without
                one, a rollback that an interrupted change left waiting is called off.

        Returns:
            The revision that is saved now.

        Raises:
            ProviderError: If one is not valid, or the gateway cannot be reached.
        """
        described = [_describe(change) for change in changes]
        return self._change("apply", changes=described, savepoint=savepoint, ways=WAYS)

    def confirm(self, savepoint: str) -> None:
        """Stop the timer of a savepoint: what is loaded stays.

        Args:
            savepoint: The revision that ``apply`` was given.

        Raises:
            ProviderError: If the gateway has already gone back.
        """
        self._change("confirm", savepoint=savepoint)

    def restore(self, revision: str) -> None:
        """Put a whole configuration back, load it, and leave both ways into the lab closed.

        Args:
            revision: Which one; the gateway keeps the last hundred.

        Raises:
            ProviderError: If the gateway does not have it any more.
        """
        self._change("restore", savepoint=revision, ways=WAYS)

    def _change(self, step: str, **request: object) -> str:
        return _parse(_Saved, self._request(step, **request)).revision

    def _request(self, step: str, **request: object) -> str:
        encoded = b64encode(json.dumps({"step": step, **request}).encode()).decode()
        program = self._program.read_text(encoding="utf-8")
        return self._run(step, f"<?php const REQUEST = '{encoded}'; ?>\n{program}", "php")

    def _run(self, purpose: str, text: str, *command: str) -> str:
        options = [part for option in SSH_OPTIONS for part in ("-o", option)]
        arguments = ["ssh", *options, self._target, *command]
        try:
            result = subprocess.run(  # noqa: S603  # fixed arguments, and no shell here
                arguments,
                input=text,
                capture_output=True,
                text=True,
                check=False,
                timeout=TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            msg = f"cannot run ssh to the gateway: {type(exc).__name__}"
            raise ProviderError(msg) from None  # the exception may quote the configuration
        errors = result.stderr.strip()
        if result.returncode == SSH_CONNECTION_FAILED:
            msg = f"cannot sign in to {self._target}: {errors}"
            raise ProviderError(msg)
        if result.returncode:
            msg = f"the gateway refused to {purpose}: {errors}"
            raise ProviderError(msg)
        return result.stdout


def parse_state(answer: str) -> GatewayState:
    """Read what the gateway's program answers to ``read``.

    Args:
        answer: The JSON it printed.

    Returns:
        The state.

    Raises:
        ProviderError: If it is something else.
    """
    state = _parse(_State, answer)
    labelled = ((line, LABEL.fullmatch(line)) for line in state.rules)
    return GatewayState(
        version=state.version,
        items=tuple(_read_item(item) for item in state.items),
        is_filtering=state.is_filtering,
        rules=tuple(
            LoadedRule(match["text"], match["label"]) if match else LoadedRule(line)
            for line, match in labelled
        ),
        nat=tuple(state.nat),
        tables={name: frozenset(entries) for name, entries in state.tables.items()},
        devices=_read_devices(state.devices),
        # USER COMMAND PID FD PROTO LOCAL FOREIGN, under a line with those names.
        listeners=tuple((words[1], words[5]) for words in map(str.split, state.listeners[1:])),
    )


def _parse(model: type[AnswerT], answer: str) -> AnswerT:
    try:
        return model.model_validate_json(answer)
    except ValidationError as exc:
        msg = "the gateway gave an unexpected answer"
        raise ProviderError(msg) from exc


def _read_item(item: _SavedItem) -> Item:
    # A rule has no name but its description.
    name = item.name or MARK.sub("", item.comment).removeprefix(OLD_PREFIX).strip()
    return Item(item.kind, name, item.values, item.comment, item.ref)


def _read_devices(lines: Iterable[str]) -> Mapping[str, Device]:
    """Read what ``ifconfig`` prints: a device at the margin, and its settings after a tab."""
    blocks: dict[str, list[str]] = {}
    name = ""
    for line in lines:
        if not line.startswith(("\t", " ")):
            name = line.partition(":")[0]
        blocks.setdefault(name, []).append(line)
    return {name: _read_device(block) for name, block in blocks.items()}


def _read_device(lines: Iterable[str]) -> Device:
    text = "\n".join(lines)
    groups = re.search(r"\tgroups: (.*)", text)
    return Device(
        addresses=frozenset(ADDRESS.findall(text)),
        groups=frozenset(groups[1].split() if groups else ()),
        has_ipv6="\tinet6 " in text or "IFDISABLED" not in text,
    )


def _describe(change: Change) -> dict[str, object]:
    """Say a change in the words of the gateway's program."""
    wanted = change.wanted
    fields: dict[str, str] | None = dict(wanted.values)
    if change.action is Action.REMOVE:
        fields = None
    elif change.action is Action.ADOPT:
        fields = {}
    elif change.found is None:
        name = {NAME_FIELDS[wanted.kind]: wanted.name} if wanted.kind in NAME_FIELDS else {}
        fields = {**wanted.values, **name}
    return {
        "kind": wanted.kind,
        "ref": change.found.ref if change.found else "",
        "fields": fields,
        "comment": wanted.comment if wanted.kind in MARKED else None,
    }
