"""Opens and closes the ways into the lab through the OPNsense API (ADR-0029).

The API user can fill and empty two pf tables, change the student's WireGuard peer and cut
connections, and nothing else (networking/opnsense/api-access.php). The gateway's own rules limit
what the tables can open, and forget them when it restarts: closed is the state it falls back to.
"""

from __future__ import annotations

import os
import re
import ssl
from base64 import b64encode
from http.client import HTTPException, HTTPSConnection
from typing import TYPE_CHECKING, TypeVar
from urllib.parse import urlencode, urlsplit

from pydantic import BaseModel, Field, ValidationError

from adlab.engine.ports import TunnelEndpoint
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable
    from http.client import HTTPConnection
    from ipaddress import IPv4Network

URL_VARIABLE = "OPNSENSE_URL"
CERTIFICATE_VARIABLE = "OPNSENSE_CERTIFICATE"
KEY_VARIABLE = "OPNSENSE_API_KEY"
SECRET_VARIABLE = "OPNSENSE_API_SECRET"  # noqa: S105  # a variable's name, not a secret
PEER_VARIABLE = "OPNSENSE_STUDENT_PEER"
REQUEST_TIMEOUT_SECONDS = 30
HTTP_ERROR = 300  # without credentials OPNsense redirects to its login page

# networking/opnsense/policy.php and wireguard.php define them.
ADMIN_TABLE = "ADMIN_OPEN"
STUDENT_TABLE = "RUN_ALLOWED"
ADMIN_ADDRESS = "10.220.0.2"
STUDENT_ADDRESS = "10.220.0.10"
INSTANCE = "adlab"
WIREGUARD_PORT = 51820
PEER_ID = re.compile(r"[0-9a-f-]{36}")  # it becomes part of a URL


class _Row(BaseModel):
    """A row of any of the lists read here; each has some of the fields."""

    ip: str = ""
    name: str = ""
    type: str = ""
    public_key: str = Field(default="", alias="public-key")


class _Rows(BaseModel):
    rows: list[_Row]


class _Option(BaseModel):
    selected: int = 0


class _Peer(BaseModel):
    """A WireGuard peer; ``servers`` offers every instance and marks the ones it belongs to."""

    pubkey: str
    servers: dict[str, _Option]


class _PeerAnswer(BaseModel):
    client: _Peer


class _Result(BaseModel):
    """How a change went: the firewall says it in ``status``, the rest in ``result``."""

    status: str = ""
    result: str = ""


AnswerT = TypeVar("AnswerT", bound=BaseModel)


class OpnsenseGateway:
    """The API client of one gateway."""

    def __init__(
        self,
        url: str,
        credentials: tuple[str, str],
        student_peer: str,
        connect: Callable[[], HTTPConnection],
    ) -> None:
        self._host = urlsplit(url).hostname or ""
        self._student_peer = student_peer
        self._connect = connect
        token = b64encode(":".join(credentials).encode()).decode()
        self._headers = {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    @classmethod
    def from_environment(cls) -> OpnsenseGateway:
        """Build the client from the controller's settings and secret store.

        Returns:
            The client.

        Raises:
            ProviderError: If a setting is missing or unusable.
        """
        url, certificate = _get_variable(URL_VARIABLE), _get_variable(CERTIFICATE_VARIABLE)
        credentials = _get_variable(KEY_VARIABLE), _get_variable(SECRET_VARIABLE)
        student_peer = _get_variable(PEER_VARIABLE)
        if not PEER_ID.fullmatch(student_peer):
            msg = f"{PEER_VARIABLE} must be the identifier api-access.php printed"
            raise ProviderError(msg)
        address = urlsplit(url)
        if address.scheme != "https" or not address.hostname:
            msg = f"{URL_VARIABLE} must be an https:// URL"
            raise ProviderError(msg)
        host, port = address.hostname, address.port
        try:
            context = ssl.create_default_context(cafile=certificate)
        except OSError as exc:
            msg = f"cannot read the gateway's certificate, {certificate}: {exc}"
            raise ProviderError(msg) from exc
        # Only the gateway's own self-signed certificate is trusted, and it names no address: the
        # exact certificate is a stronger check than the name in it.
        context.check_hostname = False
        return cls(
            url,
            credentials,
            student_peer,
            lambda: HTTPSConnection(host, port, timeout=REQUEST_TIMEOUT_SECONDS, context=context),
        )

    def open_admin_path(self) -> None:
        """Let the controller reach SSH, WinRM and ping in the lab.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or did not open it.
        """
        self._fill(ADMIN_TABLE, [ADMIN_ADDRESS])

    def close_admin_path(self) -> None:
        """Shut the controller out of the lab and cut its connections.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or it is still open.
        """
        self._shut(ADMIN_TABLE, ADMIN_ADDRESS)

    def authorize(self, public_key: str, networks: Collection[IPv4Network]) -> TunnelEndpoint:
        """Let the holder of a WireGuard key reach a run's networks.

        Args:
            public_key: The student's key; it replaces the one before.
            networks: What the student may reach; nothing else stays open.

        Returns:
            What the student's own configuration needs to know about the gateway.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or did not do it.
        """
        self._shut(STUDENT_TABLE, STUDENT_ADDRESS)
        # The key first: the previous student must not get in while it is replaced.
        self._change_student(enabled=True, public_key=public_key)
        if public_key not in self._list_peer_keys():
            msg = "the gateway did not take the student's key"
            raise ProviderError(msg)
        self._fill(STUDENT_TABLE, map(str, networks))
        return TunnelEndpoint(self._find_own_key(), f"{self._host}:{WIREGUARD_PORT}")

    def revoke(self) -> None:
        """Shut the student out: the firewall first, then the tunnel, then what was open.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or a way is still open.
        """
        self._shut(STUDENT_TABLE, STUDENT_ADDRESS)
        public_key = self._change_student(enabled=False)
        if public_key in self._list_peer_keys():
            msg = "the student's tunnel is still up"
            raise ProviderError(msg)

    # The tables the firewall's rules read.

    def _fill(self, table: str, addresses: Iterable[str]) -> None:
        wanted = set(addresses)
        for address in sorted(wanted):
            self._change(f"firewall/alias_util/add/{table}", {"address": address})
        if self._list_table(table) != wanted:
            msg = f"the gateway did not open {table}"
            raise ProviderError(msg)

    def _shut(self, table: str, address: str) -> None:
        """Empty a table, cut what its rule had let through, and check both."""
        self._change(f"firewall/alias_util/flush/{table}")
        # pf keeps an open connection alive after its rule stops matching.
        self._change("diagnostics/firewall/kill_states", {"filter": address})
        states = self._request(
            "POST", "diagnostics/firewall/query_states", _Rows, {"searchPhrase": address}
        )
        if self._list_table(table) or states.rows:
            msg = f"{table} is still open on the gateway"
            raise ProviderError(msg)

    def _list_table(self, table: str) -> set[str]:
        rows = self._request("GET", f"firewall/alias_util/list/{table}", _Rows).rows
        return {row.ip for row in rows}

    # The student's WireGuard peer.

    def _change_student(self, *, enabled: bool, public_key: str = "") -> str:
        """Change the student's peer and apply it; return the key it has now."""
        path = f"wireguard/client/get_client/{self._student_peer}"
        peer = self._request("GET", path, _PeerAnswer).client
        servers = [name for name, option in peer.servers.items() if option.selected]
        form = {
            "client[enabled]": "1" if enabled else "0",
            "client[pubkey]": public_key or peer.pubkey,
            # A request without its instances takes the peer out of them.
            "client[servers]": ",".join(servers),
        }
        self._change(f"wireguard/client/set_client/{self._student_peer}", form)
        self._change("wireguard/service/reconfigure")
        return public_key or peer.pubkey

    def _list_peer_keys(self) -> set[str]:
        return {row.public_key for row in self._show_tunnel() if row.type == "peer"}

    def _find_own_key(self) -> str:
        own = (row for row in self._show_tunnel() if row.type == "interface")
        key = next((row.public_key for row in own if row.name == INSTANCE), "")
        if not key:
            msg = f"the gateway has no running WireGuard instance named {INSTANCE}"
            raise ProviderError(msg)
        return key

    def _show_tunnel(self) -> list[_Row]:
        return self._request("GET", "wireguard/service/show", _Rows).rows

    # The API.

    def _change(self, path: str, form: dict[str, str] | None = None) -> None:
        answer = self._request("POST", path, _Result, form or {})
        if (answer.status or answer.result) not in {"done", "ok", "saved"}:
            msg = f"the gateway did not accept {path}: {answer.status or answer.result}"
            raise ProviderError(msg)

    def _request(
        self, method: str, path: str, model: type[AnswerT], form: dict[str, str] | None = None
    ) -> AnswerT:
        body = None if form is None else urlencode(form)
        try:
            connection = self._connect()
            try:
                connection.request(method, f"/api/{path}", body, self._headers)
                response = connection.getresponse()
                status, reason, content = response.status, response.reason, response.read()
            finally:
                connection.close()
        except (OSError, HTTPException) as exc:
            msg = f"cannot reach the gateway's API at {self._host}: {exc}"
            raise ProviderError(msg) from exc
        if status >= HTTP_ERROR:
            msg = f"the gateway refused {method} {path}: {status} {reason}"
            raise ProviderError(msg)
        try:
            return model.model_validate_json(content)
        except ValidationError as exc:
            msg = f"the gateway gave an unexpected answer to {path}"
            raise ProviderError(msg) from exc


def _get_variable(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        msg = f"{name} is not set; see networking/opnsense/README.md, the engine's API user"
        raise ProviderError(msg)
    return value
