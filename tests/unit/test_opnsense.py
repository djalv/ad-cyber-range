"""The OPNsense adapter: what opens, what closes, and that closing is checked."""

import json
import ssl
import subprocess
import threading
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Network
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from adlab.engine.ports import TunnelEndpoint
from adlab.errors import ProviderError
from adlab.networking.opnsense import OpnsenseGateway

URL = "https://gateway.example.test"
KEY, SECRET = "an-api-key", "api-Hunter2"
STUDENT_KEY, OLD_KEY, GATEWAY_KEY = (
    b64encode(name * 4).decode() for name in (b"student-", b"earlier-", b"gateway-")
)
RUN_NETWORKS = [IPv4Network("10.29.10.0/24"), IPv4Network("10.29.30.0/24")]
OPEN = {"10.29.10.0/24", "10.29.30.0/24"}


class FakeGateway:
    """The parts of the API the adapter uses, as OPNsense 26.1's own controllers behave."""

    def __init__(self):
        self.tables = {"ADMIN_OPEN": set(), "RUN_ALLOWED": set()}
        self.saved = {"enabled": "1", "pubkey": OLD_KEY, "servers": "server-1"}
        self.running = dict(self.saved)  # what WireGuard uses until it is reconfigured
        self.states = []  # the address of the peer behind each open connection
        self.stubborn = set()  # calls that say yes and do nothing
        self.status = 200
        self.headers = {}
        self.requests = []

    def answer(self, method, path, form):
        self.requests.append((method, path))
        parts = path.removeprefix("/api/").split("/")
        handler = getattr(self, "_".join(parts[1:3]).replace("alias_util", "alias"))
        if parts[2] in self.stubborn:
            return {"status": "done", "result": "ok"}
        return handler(*parts[3:], **({"form": form} if method == "POST" else {}))

    def alias_list(self, name):
        return {"total": len(self.tables[name]), "rows": [{"ip": ip} for ip in self.tables[name]]}

    def alias_add(self, name, form):
        self.tables[name].add(form["address"])
        return {"status": "done"}

    def alias_flush(self, name, form):  # noqa: ARG002
        self.tables[name].clear()
        return {"status": "done"}

    def client_get_client(self, uuid):
        assert uuid == "peer-1"
        servers = {"server-1": {"value": "adlab", "selected": 1}, "server-2": {"selected": 0}}
        return {"client": {**self.saved, "name": "student", "servers": servers}}

    def client_set_client(self, uuid, form):
        assert uuid == "peer-1"
        # Without its server in the request, OPNsense takes the peer out of the instance.
        self.saved = {**self.saved, "servers": "", **{k[7:-1]: v for k, v in form.items()}}
        return {"result": "saved"}

    def service_reconfigure(self, form):  # noqa: ARG002
        self.running = dict(self.saved)
        return {"result": "ok"}

    def service_show(self):
        rows = [{"type": "interface", "name": "adlab", "public-key": GATEWAY_KEY}]
        if self.running["enabled"] == "1" and self.running["servers"]:
            rows.append({"type": "peer", "public-key": self.running["pubkey"]})
        return {"rows": rows}

    def firewall_query_states(self, form):
        rows = [{"src_addr": address} for address in self.states if address == form["searchPhrase"]]
        return {"rows": rows, "total": len(rows)}

    def firewall_kill_states(self, form):
        self.states = [address for address in self.states if address != form["filter"]]
        return {"result": "ok", "dropped_states": 1}


class FakeConnection:
    """An ``http.client`` connection to :class:`FakeGateway`."""

    reason = "Forbidden"

    def __init__(self, gateway):
        self._gateway = gateway

    @property
    def status(self):
        return self._gateway.status

    def request(self, method, path, body, headers):
        self._gateway.headers = headers
        form = {key: values[0] for key, values in parse_qs(body or "").items()}
        self._answer = self._gateway.answer(method, urlsplit(path).path, form)

    def getresponse(self):
        return self

    def read(self):
        return json.dumps(self._answer).encode()

    def close(self):
        pass


@pytest.fixture
def fake():
    return FakeGateway()


@pytest.fixture
def gateway(fake):
    return OpnsenseGateway(URL, (KEY, SECRET), "peer-1", lambda: FakeConnection(fake))


@pytest.fixture
def tls_gateway(fake, tmp_path):
    """Serve the fake API over HTTPS with a self-signed certificate, like OPNsense's own."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
            answer = fake.answer(self.command, self.path, {k: v[0] for k, v in form.items()})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        do_POST = do_GET  # noqa: N815  # the name http.server looks up

        def log_message(self, *_args):
            pass

    for name in ("gateway", "other"):
        command = ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt"]
        command += ["ec_paramgen_curve:prime256v1", "-nodes", "-days", "1"]
        command += ["-subj", "/CN=OPNsense.internal", "-keyout", f"{name}.key"]
        command += ["-out", f"{name}.pem"]
        subprocess.run(command, cwd=tmp_path, check=True, capture_output=True)  # noqa: S603
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(tmp_path / "gateway.pem", tmp_path / "gateway.key")
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield SimpleNamespace(
        url=f"https://127.0.0.1:{server.server_port}",
        certificate=tmp_path / "gateway.pem",
        other_certificate=tmp_path / "other.pem",
    )
    server.shutdown()
    server.server_close()


# ── the controller's way in ─────────────────────────────────────────────────────────────


def test_admin_path_opens_for_the_controller_only(fake, gateway):
    gateway.open_admin_path()

    assert fake.tables == {"ADMIN_OPEN": {"10.220.0.2"}, "RUN_ALLOWED": set()}


def test_closing_the_admin_path_cuts_the_open_connections(fake, gateway):
    gateway.open_admin_path()
    fake.states = ["10.220.0.2", "10.220.0.10"]

    gateway.close_admin_path()

    assert fake.tables["ADMIN_OPEN"] == set()
    assert fake.states == ["10.220.0.10"]


@pytest.mark.parametrize("call", ["flush", "kill_states"])
def test_admin_path_that_stayed_open_is_an_error(fake, gateway, call):
    gateway.open_admin_path()
    fake.states = ["10.220.0.2"]
    fake.stubborn.add(call)

    with pytest.raises(ProviderError, match="still open"):
        gateway.close_admin_path()


def test_path_that_did_not_open_is_an_error(fake, gateway):
    fake.stubborn.add("add")

    with pytest.raises(ProviderError, match="ADMIN_OPEN"):
        gateway.open_admin_path()


# ── the student's access ────────────────────────────────────────────────────────────────


def test_authorized_student_gets_the_runs_networks_with_their_own_key(fake, gateway):
    endpoint = gateway.authorize(STUDENT_KEY, RUN_NETWORKS)

    assert fake.tables["RUN_ALLOWED"] == OPEN
    assert fake.running == {"enabled": "1", "pubkey": STUDENT_KEY, "servers": "server-1"}
    assert endpoint == TunnelEndpoint(public_key=GATEWAY_KEY, address="gateway.example.test:51820")


def test_networks_of_an_earlier_run_do_not_stay_open(fake, gateway):
    fake.tables["RUN_ALLOWED"] = {"10.29.20.0/24"}

    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)

    assert fake.tables["RUN_ALLOWED"] == OPEN


def test_nothing_opens_before_the_new_key_is_in_use(fake, gateway):
    """The previous student would get in for a moment."""
    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)

    calls = [path.removeprefix("/api/") for _method, path in fake.requests]
    opened = calls.index("firewall/alias_util/add/RUN_ALLOWED")
    assert calls.index("wireguard/service/reconfigure") < opened


def test_revoked_student_is_out_even_with_an_open_connection(fake, gateway):
    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)
    fake.states = ["10.220.0.10", "10.220.0.2"]

    gateway.revoke()

    assert fake.tables["RUN_ALLOWED"] == set()
    assert fake.running["enabled"] == "0"
    assert fake.running["servers"] == "server-1"
    assert fake.states == ["10.220.0.2"]


@pytest.mark.parametrize("call", ["flush", "kill_states", "reconfigure"])
def test_revocation_that_did_not_work_is_an_error(fake, gateway, call):
    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)
    fake.states = ["10.220.0.10"]
    fake.stubborn.add(call)

    with pytest.raises(ProviderError, match="still"):
        gateway.revoke()


def test_student_is_out_even_if_the_tunnel_cannot_be_changed(fake, gateway, monkeypatch):
    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)
    fake.states = ["10.220.0.10"]
    monkeypatch.setattr(fake, "client_set_client", lambda *_args, **_form: {"result": "failed"})

    with pytest.raises(ProviderError, match="did not accept"):
        gateway.revoke()

    assert fake.tables["RUN_ALLOWED"] == set()
    assert fake.states == []


def test_connections_of_the_previous_student_end_with_their_access(fake, gateway):
    fake.states = ["10.220.0.10"]

    gateway.authorize(STUDENT_KEY, RUN_NETWORKS)

    assert fake.states == []


# ── the API ─────────────────────────────────────────────────────────────────────────────


def test_refusal_names_the_request_and_never_the_secret(fake, gateway):
    fake.status = 403

    with pytest.raises(ProviderError, match=r"refused POST .*ADMIN_OPEN: 403") as caught:
        gateway.open_admin_path()

    assert SECRET not in str(caught.value)


def test_credentials_travel_in_the_authorization_header(fake, gateway):
    gateway.open_admin_path()

    assert fake.headers["Authorization"].startswith("Basic ")


def test_unreachable_gateway_is_an_error():
    def fail():
        msg = "no route to host"
        raise OSError(msg)

    with pytest.raises(ProviderError, match="cannot reach the gateway"):
        OpnsenseGateway(URL, (KEY, SECRET), "peer-1", fail).open_admin_path()


def test_unexpected_answer_is_an_error(fake, gateway, monkeypatch):
    monkeypatch.setattr(fake, "alias_list", lambda _name: ["not", "an", "object"])

    with pytest.raises(ProviderError, match="unexpected"):
        gateway.open_admin_path()


SETTINGS = {
    "OPNSENSE_URL": URL,
    "OPNSENSE_CERTIFICATE": "/absent.pem",
    "OPNSENSE_STUDENT_PEER": "0f3c1c1e-7a55-4a0a-9d59-3c1f6a1f7a10",
    "OPNSENSE_API_KEY": KEY,
    "OPNSENSE_API_SECRET": SECRET,
}


@pytest.fixture
def settings(monkeypatch):
    for name, value in SETTINGS.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


@pytest.mark.parametrize("missing", SETTINGS)
def test_missing_settings_are_named(settings, missing):
    settings.delenv(missing)

    with pytest.raises(ProviderError, match=missing):
        OpnsenseGateway.from_environment()


@pytest.mark.parametrize(
    ("name", "value", "reason"),
    [
        ("OPNSENSE_URL", "http://gateway.example.test", "https"),
        ("OPNSENSE_STUDENT_PEER", "../../server/get", "OPNSENSE_STUDENT_PEER"),
        ("OPNSENSE_CERTIFICATE", "/absent.pem", "certificate"),
    ],
)
def test_settings_that_cannot_be_right_are_refused(settings, name, value, reason):
    settings.setenv(name, value)

    with pytest.raises(ProviderError, match=reason):
        OpnsenseGateway.from_environment()


def test_only_the_gateways_own_certificate_is_trusted(settings, tls_gateway):
    """A real TLS server: the right certificate is accepted, another one is not."""
    settings.setenv("OPNSENSE_URL", tls_gateway.url)
    settings.setenv("OPNSENSE_CERTIFICATE", str(tls_gateway.certificate))
    OpnsenseGateway.from_environment().open_admin_path()

    settings.setenv("OPNSENSE_CERTIFICATE", str(tls_gateway.other_certificate))
    with pytest.raises(ProviderError, match="certificate verify failed"):
        OpnsenseGateway.from_environment().open_admin_path()
