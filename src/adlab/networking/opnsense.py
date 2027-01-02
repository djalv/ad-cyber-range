"""Opens and closes the ways into the lab through the OPNsense API (ADR-0029).

The API user can fill and empty two pf tables, change the student's WireGuard peer, cut connections
and count what was blocked from the student, and nothing else (networking/opnsense/api-access.php).
The gateway's own rules limit what the tables can open, and forget them when it restarts: closed is
the state it falls back to.
"""

from __future__ import annotations

import os
import ssl
from base64 import b64encode
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from ipaddress import IPv4Address
from typing import TYPE_CHECKING, TypeVar
from urllib.parse import urlencode, urlsplit

from pydantic import BaseModel, ValidationError

from adlab.engine.gateway_policy import (
    ADMIN_ADDRESS,
    ADMIN_TABLE,
    STUDENT_ADDRESS,
    STUDENT_TABLE,
    WIREGUARD_PORT,
)
from adlab.engine.ports import BlockedLog, BlockedTraffic, TunnelEndpoint
from adlab.errors import CredentialsError, ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable
    from datetime import datetime
    from http.client import HTTPConnection
    from ipaddress import IPv4Network

URL_VARIABLE = "OPNSENSE_URL"
CERTIFICATE_VARIABLE = "OPNSENSE_CERTIFICATE"
KEY_VARIABLE = "OPNSENSE_API_KEY"
SECRET_VARIABLE = "OPNSENSE_API_SECRET"  # noqa: S105  # a variable's name, not a secret
REQUEST_TIMEOUT_SECONDS = 30
HTTP_ERROR = 300  # without credentials OPNsense redirects to its login page
ACCESS_REFUSED = frozenset({HTTPStatus.FOUND, HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN})


class _Row(BaseModel):
    """A table's entry, or an open connection; only the entry's address matters here."""

    ip: str = ""


class _Rows(BaseModel):
    rows: list[_Row]


class _Tunnel(BaseModel):
    """What WireGuard is using now; no student's key when nobody may use their address."""

    gateway_key: str
    student_key: str


class _Result(BaseModel):
    """How a change went: the firewall says it in ``status``, the rest in ``result``."""

    status: str = ""
    result: str = ""


class _BlockedRow(BaseModel):
    address: IPv4Address
    protocol: str
    ports: int
    packets: int


class _Blocked(BaseModel):
    is_complete: bool
    blocked: list[_BlockedRow]


AnswerT = TypeVar("AnswerT", bound=BaseModel)


class OpnsenseGateway:
    """The API client of one gateway."""

    def __init__(
        self, url: str, key: str, secret: str, connect: Callable[[], HTTPConnection]
    ) -> None:
        self._host = urlsplit(url).hostname or ""
        self._connect = connect
        token = b64encode(f"{key}:{secret}".encode()).decode()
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
        url, host = _get_variable(URL_VARIABLE), get_gateway_host()
        certificate, port = _get_variable(CERTIFICATE_VARIABLE), urlsplit(url).port
        key, secret = _get_variable(KEY_VARIABLE), _get_variable(SECRET_VARIABLE)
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
            key,
            secret,
            lambda: HTTPSConnection(host, port, timeout=REQUEST_TIMEOUT_SECONDS, context=context),
        )

    def list_open_ways(self) -> tuple[str, ...]:
        """Name the tables that let something into the lab now.

        Returns:
            The tables that are not empty.

        Raises:
            ProviderError: If the gateway cannot be reached or refuses.
        """
        return tuple(name for name in (ADMIN_TABLE, STUDENT_TABLE) if self._list_table(name))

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
        self._change("adlab/student/authorize", {"public_key": public_key})
        tunnel = self._show_tunnel()
        if tunnel.student_key != public_key:
            msg = "the gateway did not take the student's key"
            raise ProviderError(msg)
        self._fill(STUDENT_TABLE, map(str, networks))
        return TunnelEndpoint(tunnel.gateway_key, f"{self._host}:{WIREGUARD_PORT}")

    def revoke(self) -> None:
        """Shut the student out: the firewall first, then the tunnel, then what was open.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or a way is still open.
        """
        self._shut(STUDENT_TABLE, STUDENT_ADDRESS)
        self._change("adlab/student/revoke")
        if self._show_tunnel().student_key:
            msg = "the student's tunnel is still up"
            raise ProviderError(msg)

    def list_blocked(self, since: datetime, until: datetime) -> BlockedLog:
        """List what the firewall blocked from the student's address between two moments.

        Args:
            since: The first moment.
            until: The last one.

        Returns:
            The blocked traffic, by destination, and whether the log goes back that far.

        Raises:
            ProviderError: If the gateway cannot be reached, refuses, or cannot read its log.
        """
        # A POST although it changes nothing: OPNsense matches a user's rights with the whole
        # address of the request, and a query would make each one a different address.
        form = {"since": f"{since.timestamp():.0f}", "until": f"{until.timestamp():.0f}"}
        answer = self._request("POST", "adlab/student/blocked", _Blocked, form)
        return BlockedLog(
            answer.is_complete, tuple(BlockedTraffic(**dict(row)) for row in answer.blocked)
        )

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

    def _show_tunnel(self) -> _Tunnel:
        return self._request("GET", "adlab/student/status", _Tunnel)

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
            raise CredentialsError(msg) if status in ACCESS_REFUSED else ProviderError(msg)
        try:
            return model.model_validate_json(content)
        except ValidationError as exc:
            msg = f"the gateway gave an unexpected answer to {path}"
            raise ProviderError(msg) from exc


def get_gateway_host() -> str:
    """Read which machine the gateway is, from the controller's settings.

    Returns:
        Its name or address.

    Raises:
        ProviderError: If the setting is missing or is no such URL.
    """
    address = urlsplit(_get_variable(URL_VARIABLE))
    if address.scheme != "https" or not address.hostname:
        msg = f"{URL_VARIABLE} must be an https:// URL"
        raise ProviderError(msg)
    return address.hostname


def _get_variable(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        msg = f"{name} is not set; see networking/opnsense/README.md, the engine's API user"
        raise ProviderError(msg)
    return value
