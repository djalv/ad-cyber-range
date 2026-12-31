"""A Proxmox host in memory, as an administrator sees it, and the controller next to it."""

import json
from datetime import UTC, datetime
from ipaddress import IPv4Address
from pathlib import Path
from urllib.parse import parse_qsl

from adlab.engine.ports import Uplink
from adlab.errors import ProviderError
from adlab.preflight.platform import TESTED_TOOLS

FIXTURES = Path(__file__).parent / "fixtures"
NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)
ENDPOINT = "https://pve01.example.test:8006"
PASSWORD = "Admin-Hunter2"  # noqa: S105  # a made-up value
TICKET = "PVE:root@pam:0000::abcd=="


class FakeHost:
    """A Proxmox host in memory, behind its API: what an installer reads and changes there."""

    def __init__(self, state):
        host = json.loads((FIXTURES / "proxmox-9.3.json").read_text(encoding="utf-8"))
        self.state = {**host, **state}
        self.changes = []  # what was asked for, except the sign-in
        self.fails_at = None  # the path of the change that is refused
        self.dies_at = None  # the change during which the installer is killed, counted from 1
        self.dies_late = False  # whether the host had made that change already
        self.guests = []  # what is in the pool, as Proxmox lists it
        self.issued = {}  # the last secret of each token
        self.needs_second_factor = False
        self.secrets = 0

    def answer(self, method, path, form, headers):
        if path == "/access/ticket":
            return self.sign_in(form)
        signed_in = headers.get("Cookie") == "PVEAuthCookie=PVE%3Aroot%40pam%3A0000%3A%3Aabcd%3D%3D"
        if not signed_in and headers.get("Authorization") != "PVEAPIToken=root@pam!tmp=a-secret":
            return 401, None
        if method == "GET":
            return self.show(path)
        if "Cookie" in headers and headers.get("CSRFPreventionToken") != "a-csrf-token":
            return 401, None
        if path == self.fails_at:
            return 500, None
        self.changes.append((method, path, form))
        is_last = len(self.changes) == self.dies_at
        if is_last and not self.dies_late:
            raise KeyboardInterrupt
        answer = self.remove(path) if method == "DELETE" else self.change(method, path, form)
        if is_last:
            raise KeyboardInterrupt
        return 200, answer

    def remove(self, path):
        """Delete a pool, a user or a token, with the permissions that go with them."""
        if path == "/pools?poolid=adlab":
            assert not self.guests  # Proxmox refuses
            self.state["/pools"] = [p for p in self.state["/pools"] if p["poolid"] != "adlab"]
            return
        listing, _, name = path.rpartition("/")
        key = "tokenid" if listing.endswith("/token") else "userid"
        assert name in [item[key] for item in self.state[listing]]
        self.state[listing] = [item for item in self.state[listing] if item[key] != name]
        account = f"{listing.split('/')[3]}!{name}" if key == "tokenid" else name
        self.state["/access/acl"] = [e for e in self.acl if e["ugid"] != account]

    def show(self, path):
        if path == "/pools?poolid=adlab":
            pools = [pool for pool in self.state["/pools"] if pool["poolid"] == "adlab"]
            return 200, [{**pool, "members": self.guests} for pool in pools]
        return (200, self.state[path]) if path in self.state else (404, None)

    def sign_in(self, form):
        if form != {"username": "root@pam", "password": PASSWORD}:
            return 401, None
        ticket = {"ticket": TICKET, "CSRFPreventionToken": "a-csrf-token"}
        return 200, {**ticket, **({"NeedTFA": 1} if self.needs_second_factor else {})}

    def change(self, method, path, form):
        if path == "/access/acl":
            return self.grant(form)
        if "/token/" in path:
            return self.change_token(path, form)
        name = {"/pools": "poolid", "/access/roles": "roleid", "/access/users": "userid"}
        kind = "/" + "/".join(path.split("/")[1:3]) if path.startswith("/access") else "/pools"
        if path.startswith("/storage"):
            self.state["/storage"].append({**form})
            return None
        key = name[kind]
        item = {**form, key: form.get(key) or path.rpartition("/")[2]}
        others = [old for old in self.state[kind] if old[key] != item[key]]
        old = [old for old in self.state[kind] if old[key] == item[key]]
        assert bool(old) is (method == "PUT")
        self.state[kind] = [*others, {**(old[0] if old else {}), **item}]
        if kind == "/access/users" and method == "POST":
            self.state[f"/access/users/{item[key]}/token"] = []
        return None

    def change_token(self, path, form):
        listing, _, name = path.rpartition("/")
        old = next((t for t in self.state[listing] if t["tokenid"] == name), {})
        self.state[listing] = [t for t in self.state[listing] if t is not old]
        self.state[listing].append({**old, **form, "tokenid": name})
        if old and "regenerate" not in form:
            return {}
        self.secrets += 1
        self.issued[f"{listing.split('/')[3]}!{name}"] = f"secret-{self.secrets}"
        return {"value": f"secret-{self.secrets}"}

    def grant(self, form):
        accounts = [("user", form["users"]), ("token", form["tokens"])]
        for kind, account in accounts:
            entry = {"path": form["path"], "roleid": form["roles"], "type": kind, "ugid": account}
            if entry not in [{k: v for k, v in e.items() if k in entry} for e in self.acl]:
                self.acl.append(entry)

    @property
    def acl(self):
        return self.state["/access/acl"]


class FakeConnection:
    reason = "refused"

    def __init__(self, host):
        self._host = host

    def request(self, method, path, body, headers):
        form = dict(parse_qsl(body, keep_blank_values=True)) if body else {}
        path = path.removeprefix("/api2/json")
        self.status, self._data = self._host.answer(method, path, form, headers)

    def getresponse(self):
        return self

    def getheader(self, _name):
        return "Sun, 27 Dec 2026 12:00:00 GMT"

    def read(self):
        return json.dumps({"data": self._data}).encode()

    def close(self):
        pass


class FakeStore:
    def __init__(self, **secrets):
        self.secrets = secrets
        self.is_broken = False
        self.backups = {}

    def list_names(self):
        return frozenset(self.secrets)

    def save(self, name, value):
        if self.is_broken:
            raise ProviderError("the store is full")
        self.secrets[name] = value

    def back_up(self, name, content):
        assert name not in self.backups
        if self.is_broken:
            raise ProviderError("the store is full")
        self.backups[name] = content


class FakeController:
    tools = TESTED_TOOLS
    uplink = Uplink(IPv4Address("192.168.1.240"), IPv4Address("192.168.1.1"))

    def list_tools(self, names):
        return {name: self.tools[name] for name in names}

    def get_uplink(self):
        return self.uplink


CLEAN = {
    "/pools": [],
    "/access/roles": [{"roleid": "PVESDNUser", "privs": "SDN.Audit,SDN.Use", "special": 1}],
    "/access/users": [{"userid": "root@pam", "enable": 1}],
    "/access/acl": [],
    "/storage": [{"storage": "local-lvm", "type": "lvmthin", "content": "images,rootdir"}],
}


def make_clean_host():
    """Make a host nobody has prepared."""
    return FakeHost(json.loads(json.dumps(CLEAN)))


def make_adopted_host():
    """Make one with the accounts of pve01 as they were on 2026-12-27, made by hand on day 7."""
    return FakeHost(json.loads((FIXTURES / "pve01-accounts.json").read_text(encoding="utf-8")))
