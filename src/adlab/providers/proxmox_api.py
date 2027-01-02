"""The few Proxmox API calls Terraform cannot make for the engine.

The client uses the same token as Terraform, whose role on the ``adlab`` pool already covers
these calls (docs/guides/proxmox-automation-account.md). The controller trusts the Proxmox CA, so
certificates are always verified.
"""

from __future__ import annotations

import ssl
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from http.client import HTTPException, HTTPSConnection
from typing import TYPE_CHECKING, NamedTuple, TypeVar, cast
from urllib.parse import quote, urlencode, urlsplit

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from adlab.errors import CredentialsError, ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from datetime import datetime
    from http.client import HTTPConnection

HTTP_ERROR = 400
HTTP_BAD_REQUEST = 400
ACCESS_REFUSED = frozenset({HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN})
REQUEST_TIMEOUT_SECONDS = 30
SHUTDOWN_TIMEOUT_SECONDS = 180  # Windows may still be finishing its first boot
TASK_TIMEOUT_SECONDS = 300
TASK_POLL_SECONDS = 1
SESSION_RENEWAL_SECONDS = 1800  # Proxmox forgets a ticket after two hours
UNEXPECTED_ANSWER = "the Proxmox API gave an unexpected answer"

VmConfig = dict[str, str | int | float]
T = TypeVar("T")


class RefusedError(ProviderError):
    """The API answered with an HTTP error.

    Attributes:
        status: The HTTP status.
    """

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


class _Envelope(BaseModel):
    """Every answer's outer object."""

    data: object = None


class _Task(BaseModel):
    status: str
    exitstatus: str = ""


class VmResource(BaseModel):
    """A VM of the cluster, as the resource list shows it."""

    id: str
    node: str
    name: str = ""
    status: str = ""
    tags: str | None = None
    template: bool = False

    @property
    def vm_id(self) -> int:
        """The number in its reference."""
        return int(self.id.rpartition("/")[2])


class NetworkInterface(BaseModel):
    """A network interface of a node; the fields it does not have are absent."""

    iface: str
    vlan_raw_device: str | None = Field(default=None, alias="vlan-raw-device")
    address: str | None = None
    cidr: str | None = None
    address6: str | None = None
    cidr6: str | None = None
    bridge_ports: str | None = None


class NodeMemoryStatus(BaseModel):
    """A node's memory, in bytes; ``available`` counts what the system can take back."""

    total: int
    available: int


class NodeStorage(BaseModel):
    """A storage as one node sees it, in bytes."""

    storage: str
    content: str = ""
    active: bool = False
    enabled: bool = False
    total: int = 0
    avail: int = 0

    @property
    def holds_disks(self) -> bool:
        """Whether it takes the disks of VMs."""
        return "images" in self.content.split(",")


class _Version(BaseModel):
    version: str


class _NodeStatus(BaseModel):
    memory: NodeMemoryStatus


class _Ticket(BaseModel):
    ticket: str
    csrf_token: str = Field(default="", alias="CSRFPreventionToken")
    needs_second_factor: bool = Field(default=False, alias="NeedTFA")


class _Session(NamedTuple):
    """An administrator's ticket, which is the password of the next one."""

    user: str
    ticket: str
    opened_at: float


class _Node(BaseModel):
    node: str


class _PastTask(BaseModel):
    starttime: int
    status: str


class ProxmoxApi:
    """A Proxmox API client for one endpoint and token.

    Attributes:
        endpoint: The API's address, as ``https://HOST:PORT``.
    """

    def __init__(
        self, endpoint: str, token: str, connect: Callable[[], HTTPConnection] | None = None
    ) -> None:
        url = urlsplit(endpoint)
        if url.scheme != "https" or not url.hostname:
            msg = "PROXMOX_VE_ENDPOINT must be an https:// URL"
            raise ProviderError(msg)
        host, port = url.hostname, url.port
        self._host = host
        self.endpoint = f"https://{host}:{port}" if port else f"https://{host}"
        self._headers = {"Authorization": f"PVEAPIToken={token}"}
        self._session: _Session | None = None
        self._connect = connect or (
            lambda: HTTPSConnection(host, port, timeout=REQUEST_TIMEOUT_SECONDS)
        )

    @classmethod
    def sign_in(
        cls,
        endpoint: str,
        user: str,
        secret: str,
        connect: Callable[[], HTTPConnection] | None = None,
    ) -> ProxmoxApi:
        """Open the API with an administrator's credentials, for the installer.

        Args:
            endpoint: The API's address.
            user: An account such as ``root@pam``, or an API token as ``USER@REALM!TOKEN``.
            secret: Its password, or the token's secret. A password is exchanged for a ticket
                and not kept; the ticket is renewed while the client is used.
            connect: Opens a connection; over HTTPS if omitted.

        Returns:
            The client.

        Raises:
            ProviderError: If the API cannot be reached or does not accept them.
        """
        api = cls(endpoint, f"{user}={secret}", connect)
        if "!" not in user:
            api._open_session(user, secret)
        return api

    def read(self, path: str) -> object:
        """Read a resource, whatever it is: discovery has no use for the other methods.

        Args:
            path: The resource, e.g. ``/nodes``.

        Returns:
            Its data.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return self._request("GET", path)

    def write(self, method: str, path: str, form: dict[str, str]) -> object:
        """Change a resource, whatever it is: only the installer has a use for it.

        Args:
            method: ``POST`` to create, ``PUT`` to change.
            path: The resource.
            form: Its new settings.

        Returns:
            What the API answers.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return self._request(method, path, form)

    def remove(self, path: str) -> None:
        """Delete a resource, whatever it is: only the uninstaller has a use for it.

        Args:
            path: The resource, with its options after a question mark: Proxmox refuses a body.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        self._request("DELETE", path)

    def get_time(self) -> datetime:
        """Read the host's clock, which every answer carries.

        Returns:
            The time, to the second.

        Raises:
            ProviderError: If the API cannot be reached.
        """
        try:
            connection = self._connect()
            try:
                connection.request("GET", "/api2/json/version", None, self._headers)
                response = connection.getresponse()
                date = response.getheader("Date") or ""
                response.read()
            finally:
                connection.close()
            return parsedate_to_datetime(date)
        except (OSError, HTTPException) as exc:
            msg = f"cannot reach the Proxmox API at {self._host}: {exc}"
            raise ProviderError(msg) from exc
        except ValueError as exc:
            raise ProviderError(UNEXPECTED_ANSWER) from exc

    def get_version(self) -> str:
        """Read the version of Proxmox VE.

        Returns:
            The version, e.g. ``9.3.1``.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return _parse(TypeAdapter(_Version), self._request("GET", "/version")).version

    def get_certificate_end(self) -> datetime:
        """Read when the API's certificate expires.

        Returns:
            The time, in UTC.

        Raises:
            ProviderError: If the API cannot be reached, or its certificate is not trusted.
        """
        connection = self._connect()
        try:
            connection.connect()
            certificate = cast("ssl.SSLSocket", connection.sock).getpeercert() or {}
        except (OSError, HTTPException) as exc:
            msg = f"cannot reach the Proxmox API at {self._host}: {exc}"
            raise ProviderError(msg) from exc
        finally:
            connection.close()
        end = ssl.cert_time_to_seconds(str(certificate["notAfter"]))
        return datetime.fromtimestamp(end, UTC)

    def list_rights(self) -> dict[str, frozenset[str]]:
        """List the token's privileges.

        Returns:
            The privileges, by path; a path without any is left out by Proxmox.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", "/access/permissions")
        # Each value only says whether the privilege also covers what is below the path.
        rights = _parse(TypeAdapter(dict[str, dict[str, int]]), data)
        return {path: frozenset(held) for path, held in rights.items()}

    def get_node_memory(self, node: str) -> NodeMemoryStatus:
        """Read a node's memory.

        Args:
            node: The node's name.

        Returns:
            The memory.

        Raises:
            ProviderError: If the API cannot be reached, or the token lacks Sys.Audit on the node.
        """
        data = self._request("GET", f"/nodes/{node}/status")
        return _parse(TypeAdapter(_NodeStatus), data).memory

    def list_storages(self, node: str) -> list[NodeStorage]:
        """List a node's storages.

        Args:
            node: The node's name.

        Returns:
            The storages the token can see.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", f"/nodes/{node}/storage")
        return _parse(TypeAdapter(list[NodeStorage]), data)

    def get_vm_config(self, node: str, vm_id: int) -> VmConfig:
        """Read the configuration a VM is running with.

        Args:
            node: The VM's node.
            vm_id: The VM's identifier.

        Returns:
            The options in effect; a change that waits for a power cycle is not among them.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", f"{_vm_path(node, vm_id)}/config?current=1")
        return _parse(TypeAdapter(VmConfig), data)

    def list_vms(self) -> list[VmResource]:
        """List every VM of the cluster the token can see.

        Returns:
            The VMs, templates included.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", "/cluster/resources?type=vm")
        return _parse(TypeAdapter(list[VmResource]), data)

    def list_interfaces(self, node: str) -> list[NetworkInterface]:
        """List the network interfaces of a node.

        Args:
            node: The node's name.

        Returns:
            The interfaces, as configured; of the bridges, only the ones the token may use.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", f"/nodes/{node}/network")
        return _parse(TypeAdapter(list[NetworkInterface]), data)

    def is_vm_id_free(self, vm_id: int) -> bool:
        """Tell whether no guest has an id, one the token has no rights on included.

        Args:
            vm_id: The identifier.

        Returns:
            Whether it is free.

        Raises:
            ProviderError: If the API cannot be reached or refuses for another reason.
        """
        try:
            self._request("GET", f"/cluster/nextid?vmid={vm_id}")
        except RefusedError as exc:
            if exc.status == HTTP_BAD_REQUEST:  # "guest ID ... is already in use"
                return False
            raise
        return True

    def says_disks_are_gone(self, vm_id: int, since: datetime) -> bool:
        """Tell whether Proxmox reports that it deleted a VM and every disk of it.

        The disks themselves cannot be looked for: Proxmox lists a disk only to those with rights on
        its VM, and it deletes those rights together with the VM.

        Args:
            vm_id: The identifier of a VM that is gone.
            since: The moment before which a destruction was another VM's.

        Returns:
            Whether its last destruction ended without a warning; a disk that stays is one.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        data = self._request("GET", "/cluster/resources?type=node")
        tasks: list[_PastTask] = []
        for node in _parse(TypeAdapter(list[_Node]), data):
            # "all" includes a task that has just ended and is not archived yet.
            path = f"/nodes/{node.node}/tasks?vmid={vm_id}&typefilter=qmdestroy&source=all"
            path += f"&since={int(since.timestamp())}"
            tasks += _parse(TypeAdapter(list[_PastTask]), self._request("GET", path))
        last = max(tasks, key=lambda task: task.starttime, default=None)
        return last is not None and last.status == "OK"

    def delete_vm_options(self, node: str, vm_id: int, options: Iterable[str]) -> None:
        """Delete options from a VM's configuration; a deleted cloud-init drive is destroyed.

        Args:
            node: The VM's node.
            vm_id: The VM's identifier.
            options: Names such as ``ide0``.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        form = {"delete": ",".join(options)}
        self._request("PUT", f"{_vm_path(node, vm_id)}/config", form)

    def reboot_vm(self, node: str, vm_id: int) -> str:
        """Shut a VM down and start it again, which applies its pending changes.

        Args:
            node: The VM's node.
            vm_id: The VM's identifier.

        Returns:
            The task to pass to :meth:`wait_for_task`.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        form = {"timeout": str(SHUTDOWN_TIMEOUT_SECONDS)}
        data = self._request("POST", f"{_vm_path(node, vm_id)}/status/reboot", form)
        return _parse(TypeAdapter(str), data)

    def stop_vm(self, node: str, vm_id: int) -> str:
        """Pull a VM's power, as it were: its guest is not asked.

        Args:
            node: The VM's node.
            vm_id: The VM's identifier.

        Returns:
            The task that does it.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return _parse(
            TypeAdapter(str), self._request("POST", f"{_vm_path(node, vm_id)}/status/stop", {})
        )

    def destroy_vm(self, node: str, vm_id: int) -> str:
        """Destroy a VM that is off, with every disk of it.

        Args:
            node: The VM's node.
            vm_id: The VM's identifier.

        Returns:
            The task that does it.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        path = f"{_vm_path(node, vm_id)}?purge=1&destroy-unreferenced-disks=1"
        return _parse(TypeAdapter(str), self._request("DELETE", path))

    def wait_for_task(
        self, node: str, task: str, timeout_seconds: float = TASK_TIMEOUT_SECONDS
    ) -> None:
        """Wait until a task ends.

        Args:
            node: The node that runs it.
            task: The task's identifier.
            timeout_seconds: How long to wait.

        Raises:
            ProviderError: If the task fails or does not end in time.
        """
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            data = self._request("GET", f"/nodes/{node}/tasks/{task}/status")
            result = _parse(TypeAdapter(_Task), data)
            if result.status == "stopped":
                if result.exitstatus == "OK":
                    return
                msg = f"Proxmox task failed: {result.exitstatus}"
                raise ProviderError(msg)
            time.sleep(TASK_POLL_SECONDS)
        msg = f"a Proxmox task did not end in {timeout_seconds:g} s"
        raise ProviderError(msg)

    def _open_session(self, user: str, password: str) -> None:
        self._headers, self._session = {}, None
        form = {"username": user, "password": password}
        ticket = _parse(TypeAdapter(_Ticket), self._request("POST", "/access/ticket", form))
        if ticket.needs_second_factor:
            msg = f"{user} has a second factor: give an API token of an administrator instead"
            raise ProviderError(msg)
        self._headers = {
            "Cookie": f"PVEAuthCookie={quote(ticket.ticket, safe='')}",
            "CSRFPreventionToken": ticket.csrf_token,
        }
        self._session = _Session(user, ticket.ticket, time.monotonic())

    def _request(self, method: str, path: str, form: dict[str, str] | None = None) -> object:
        session = self._session
        if session and time.monotonic() - session.opened_at > SESSION_RENEWAL_SECONDS:
            self._open_session(session.user, session.ticket)
        headers = dict(self._headers)
        if form is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form) if form is not None else None
        try:
            connection = self._connect()
            try:
                connection.request(method, f"/api2/json{path}", body, headers)
                response = connection.getresponse()
                status, reason, content = response.status, response.reason, response.read()
            finally:
                connection.close()
        except (OSError, HTTPException) as exc:
            msg = f"cannot reach the Proxmox API at {self._host}: {exc}"
            raise ProviderError(msg) from exc
        if status >= HTTP_ERROR:
            msg = f"Proxmox refused {method} {path.partition('?')[0]}: {status} {reason}"
            if status in ACCESS_REFUSED:
                raise CredentialsError(msg)
            raise RefusedError(msg, status)
        try:
            return _Envelope.model_validate_json(content).data
        except ValidationError as exc:
            raise ProviderError(UNEXPECTED_ANSWER) from exc


def _vm_path(node: str, vm_id: int) -> str:
    return f"/nodes/{node}/qemu/{vm_id}"


def _parse(adapter: TypeAdapter[T], data: object) -> T:
    try:
        return adapter.validate_python(data)
    except ValidationError as exc:
        raise ProviderError(UNEXPECTED_ANSWER) from exc
