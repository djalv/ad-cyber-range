"""``adlab install``: the plan, its approval and what is done to a Proxmox host."""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from ipaddress import IPv4Address
from pathlib import Path
from urllib.parse import parse_qsl

import pytest
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.installer import Action, Kind, list_wanted
from adlab.engine.ports import Uplink
from adlab.engine.runs import RunRegistry
from adlab.errors import InstallationError, ProviderError, RunLockedError
from adlab.preflight import Verdict
from adlab.preflight.platform import TESTED_TOOLS, check_rights
from adlab.providers.proxmox_admin import ProxmoxAdministrator
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.secret_store import AgeSecretStore
from adlab.service.scenarios import load_installation
from adlab.settings import REPO_ROOT, installation_path, runs_dir
from tests.fakes import FakeImages
from tests.helpers import flat

FIXTURES = Path(__file__).parents[1] / "fixtures"
NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)
ENDPOINT = "https://pve01.example.test:8006"
PASSWORD = "Admin-Hunter2"  # noqa: S105  # a made-up value
TICKET = "PVE:root@pam:0000::abcd=="
OURS = "[adlab:lab-local-01]"


class FakeHost:
    """A Proxmox host in memory, behind its API: what an installer reads and changes there."""

    def __init__(self, state):
        host = json.loads((FIXTURES / "proxmox-9.3.json").read_text(encoding="utf-8"))
        self.state = {**host, **state}
        self.changes = []  # what was asked for, except the sign-in
        self.fails_at = None  # the path of the change that is refused
        self.needs_second_factor = False
        self.secrets = 0

    def answer(self, method, path, form, headers):
        if path == "/access/ticket":
            return self.sign_in(form)
        signed_in = headers.get("Cookie") == "PVEAuthCookie=PVE%3Aroot%40pam%3A0000%3A%3Aabcd%3D%3D"
        if not signed_in and headers.get("Authorization") != "PVEAPIToken=root@pam!tmp=a-secret":
            return 401, None
        if method == "GET":
            return (200, self.state[path]) if path in self.state else (404, None)
        if "Cookie" in headers and headers.get("CSRFPreventionToken") != "a-csrf-token":
            return 401, None
        if path == self.fails_at:
            return 500, None
        self.changes.append((method, path, form))
        return 200, self.change(method, path, form)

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

    def list_names(self):
        return frozenset(self.secrets)

    def save(self, name, value):
        if self.is_broken:
            raise ProviderError("the store is full")
        self.secrets[name] = value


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


@pytest.fixture
def clean():
    """A host nobody has prepared."""
    return FakeHost(json.loads(json.dumps(CLEAN)))


@pytest.fixture
def adopted():
    """The accounts of pve01 as they were on 2026-12-27, made by hand on day 7."""
    return FakeHost(json.loads((FIXTURES / "pve01-accounts.json").read_text(encoding="utf-8")))


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def images():
    """The templates of a node that the catalog has recorded."""
    return FakeImages()


@pytest.fixture
def tools(lab, store, images):  # noqa: ARG001  # its installation file
    """Build what an installation uses, signed in to a host."""

    def _build(host, user="root@pam", secret=PASSWORD):
        api = ProxmoxApi.sign_in(ENDPOINT, user, secret, lambda: FakeConnection(host))
        return service.InstallerTools(
            administrator=ProxmoxAdministrator(api, now=lambda: NOON),
            discovery=ProxmoxDiscovery(api, now=lambda: NOON),
            controller=FakeController(),
            store=store,
            image_host=images,
            image_builder=images,
        )

    return _build


def install(tools):
    plan = service.plan_installation(tools)
    return service.apply_installation(plan.plan_id, tools)


# ── signing in ──────────────────────────────────────────────────────────────────────────


def test_password_is_exchanged_for_a_ticket(clean, tools):
    assert service.plan_installation(tools(clean)).changes


def test_token_of_an_administrator_needs_no_ticket(clean, tools):
    assert service.plan_installation(tools(clean, "root@pam!tmp", "a-secret")).changes


def test_wrong_password_is_refused_without_quoting_it(clean, tools):
    with pytest.raises(ProviderError, match="401") as refused:
        tools(clean, secret=PASSWORD[::-1])

    assert PASSWORD[::-1] not in str(refused.value)


def test_second_factor_asks_for_a_token(clean, tools):
    clean.needs_second_factor = True

    with pytest.raises(ProviderError, match="give an API token"):
        tools(clean)


# ── the plan ────────────────────────────────────────────────────────────────────────────


def test_plan_changes_nothing(clean, tools, store):
    service.plan_installation(tools(clean))

    assert clean.changes == []
    assert store.secrets == {}


def test_clean_host_gets_everything(clean, tools):
    plan = service.plan_installation(tools(clean))

    assert {change.action for change in plan.changes} == {Action.CREATE}
    assert Counter(change.wanted.kind for change in plan.changes) == {
        Kind.POOL: 1,
        Kind.ROLE: 4,
        Kind.USER: 2,
        Kind.TOKEN: 2,
        Kind.STORAGE: 1,
        Kind.GRANT: 10,
    }
    assert plan.blockers == ()


def test_existing_installation_is_adopted_and_each_difference_is_named(adopted, tools, store):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}

    plan = service.plan_installation(tools(adopted))

    assert [(c.action.value, c.wanted.kind.value, c.wanted.name) for c in plan.changes] == [
        ("adopt", "pool", "adlab"),
        ("create", "role", "AdlabNodeAudit"),
        ("adopt", "user", "adlab@pve"),
        ("adopt", "user", "packer@pve"),
        ("adopt", "token", "adlab@pve!terraform"),
        ("adopt", "token", "packer@pve!packer"),
        ("create", "grant", "AdlabNodeAudit on /nodes/pve01 for adlab@pve"),
    ]
    assert plan.notes == ()


def test_changed_role_shows_both_sides(adopted, tools):
    role = next(r for r in adopted.state["/access/roles"] if r["roleid"] == "AdlabIsoUser")
    role["privs"] = "Datastore.Allocate,Datastore.Audit"

    plan = service.plan_installation(tools(adopted))

    (change,) = [c for c in plan.changes if c.wanted.name == "AdlabIsoUser"]
    assert change.action is Action.CHANGE
    assert change.found.values["privs"] == "Datastore.Allocate,Datastore.Audit"
    assert change.wanted.values["privs"] == "Datastore.AllocateTemplate,Datastore.Audit"


def test_right_nobody_planned_is_reported_and_stays(adopted, tools):
    extra = {"path": "/", "roleid": "PVEAdmin", "type": "token", "ugid": "adlab@pve!terraform"}
    adopted.acl.append(extra)

    plan = install(tools(adopted))

    assert plan.notes == (
        "PVEAdmin on / for adlab@pve is not part of the installation; remove it by hand if nobody "
        "needs it",
    )
    assert extra in adopted.acl


def test_rights_of_other_accounts_are_not_our_business(adopted, tools):
    adopted.acl.append({"path": "/", "roleid": "PVEAdmin", "type": "user", "ugid": "me@pam"})

    assert service.plan_installation(tools(adopted)).notes == ()


def test_grant_to_the_user_alone_is_completed(adopted, tools):
    adopted.acl[:] = [e for e in adopted.acl if (e["path"], e["type"]) != ("/pool/adlab", "token")]

    changes = service.plan_installation(tools(adopted)).changes

    assert "AdlabTerraform on /pool/adlab for adlab@pve" in [
        c.wanted.name for c in changes if c.action is Action.CHANGE
    ]


def test_another_token_of_the_user_may_have_the_same_role(adopted, tools):
    entry = {"path": "/pool/adlab", "roleid": "AdlabTerraform", "type": "token"}
    adopted.acl.append({**entry, "ugid": "adlab@pve!spare"})

    changes = service.plan_installation(tools(adopted)).changes

    assert "AdlabTerraform on /pool/adlab for adlab@pve" not in [c.wanted.name for c in changes]


def test_role_that_does_not_reach_the_vms_is_granted_again(adopted, tools):
    for entry in adopted.acl:
        if entry["path"] == "/pool/adlab":
            entry["propagate"] = 0

    changes = service.plan_installation(tools(adopted)).changes

    assert "AdlabTerraform on /pool/adlab for adlab@pve" in [c.wanted.name for c in changes]


def test_disabled_user_is_enabled_again(adopted, tools):
    adopted.state["/access/users"][0]["enable"] = 0

    assert install(tools(adopted)).changes == ()
    assert {u["userid"]: str(u["enable"]) for u in adopted.state["/access/users"]} == {
        "adlab@pve": "1",
        "packer@pve": "1",
        "root@pam": "1",
    }


def test_another_node_stops_everything(clean, tools):
    path = installation_path()
    path.write_text(path.read_text(encoding="utf-8").replace("pve01", "pve02"), encoding="utf-8")

    plan = service.plan_installation(tools(clean))

    assert "the installation is on pve02, and this is pve01" in plan.blockers


@pytest.mark.parametrize(
    ("path", "change", "blocker"),
    [
        (
            "/pools",
            {"poolid": "adlab", "comment": "x [adlab:lab-other-02]"},
            "pool adlab belongs to the installation lab-other-02",
        ),
        (
            "/storage",
            {"storage": "adlab-build", "type": "dir", "path": "/srv", "content": "iso"},
            "storage adlab-build exists with other settings (content: iso, path: /srv, type: dir)",
        ),
    ],
)
def test_object_of_somebody_else_stops_everything(clean, tools, path, change, blocker):
    clean.state[path].append(change)
    installer = tools(clean)

    plan = service.plan_installation(installer)

    assert blocker in plan.blockers
    with pytest.raises(InstallationError, match=re.escape(blocker)):
        service.apply_installation(plan.plan_id, installer)
    assert clean.changes == []


def test_host_that_cannot_hold_the_lab_stops_everything(clean, tools):
    clean.state["/nodes/pve01/storage"] = []

    plan = service.plan_installation(tools(clean))

    assert any("local-lvm" in blocker for blocker in plan.blockers)


def test_missing_images_are_only_announced(clean, tools):
    clean.state["/cluster/resources?type=vm"] = []

    plan = service.plan_installation(tools(clean))

    assert plan.blockers == ()
    assert "templates" in [check.name for check in plan.checks]


def test_bridge_is_made_by_hand(clean, tools):
    clean.state["/nodes/pve01/network"].pop()

    left = install(tools(clean))

    (change,) = left.changes
    assert (change.action, change.wanted.name) == (Action.BY_HAND, "vmbr1")
    assert not [path for _, path, _ in clean.changes if "network" in path]


def test_bridge_that_reaches_the_host_stops_everything(clean, tools):
    clean.state["/nodes/pve01/network"][2]["cidr"] = "10.29.10.9/24"

    assert any("vmbr1" in blocker for blocker in service.plan_installation(tools(clean)).blockers)


# ── the approval ────────────────────────────────────────────────────────────────────────


def test_plan_id_follows_the_changes(clean, adopted, tools):
    first, again = (service.plan_installation(tools(clean)).plan_id for _ in range(2))

    assert first == again
    assert re.fullmatch(r"[0-9a-f]{12}", first)
    assert service.plan_installation(tools(adopted)).plan_id != first


def test_plan_id_follows_what_the_operator_was_told(adopted, tools):
    before = service.plan_installation(tools(adopted)).plan_id
    adopted.acl.append({"path": "/", "roleid": "PVEAdmin", "type": "user", "ugid": "adlab@pve"})

    assert service.plan_installation(tools(adopted)).plan_id != before


def test_plan_that_changed_since_is_not_applied(clean, tools):
    installer = tools(clean)
    approved = service.plan_installation(installer).plan_id
    clean.state["/pools"].append({"poolid": "adlab", "comment": "somebody made it"})

    with pytest.raises(InstallationError, match=f"{approved} is not the plan any more"):
        service.apply_installation(approved, installer)

    assert clean.changes == []


def test_nothing_is_installed_while_another_operation_runs(clean, tools):
    installer = tools(clean)
    plan = service.plan_installation(installer)

    with RunRegistry(runs_dir()).writing(), pytest.raises(RunLockedError):
        service.apply_installation(plan.plan_id, installer)


# ── the installation ────────────────────────────────────────────────────────────────────


def test_second_installation_changes_nothing(clean, tools):
    installer = tools(clean)

    assert install(installer).changes == ()
    clean.changes.clear()
    assert install(installer).changes == ()

    assert clean.changes == []


def test_everything_that_can_carry_a_mark_does(clean, tools):
    install(tools(clean))

    marked = [
        *clean.state["/pools"],
        *(user for user in clean.state["/access/users"] if user["userid"] != "root@pam"),
        *clean.state["/access/users/adlab@pve/token"],
        *clean.state["/access/users/packer@pve/token"],
    ]
    assert len(marked) == 5
    assert all(item["comment"].endswith(OURS) for item in marked)


def test_adopting_keeps_the_comment_and_the_token(adopted, tools, store):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}

    left = install(tools(adopted))

    assert left.changes == ()
    (token,) = adopted.state["/access/users/adlab@pve/token"]
    assert token["comment"] == f"Terraform, plan day 7 {OURS}"
    assert token["expire"] == 1814410799
    assert store.secrets == {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}


def test_tokens_go_to_the_store_as_their_tools_read_them(clean, tools, store):
    install(tools(clean))

    assert store.secrets == {
        "PROXMOX_VE_API_TOKEN": "adlab@pve!terraform=secret-1",
        "PROXMOX_TOKEN": "secret-2",
    }
    (token,) = clean.state["/access/users/adlab@pve/token"]
    assert (token["privsep"], token["expire"]) == ("1", str(1798372800 + 180 * 86400))


def test_token_whose_secret_is_lost_gets_another(adopted, tools, store):
    store.secrets = {"PROXMOX_TOKEN": "y"}

    install(tools(adopted))

    assert store.secrets == {
        "PROXMOX_TOKEN": "y",
        "PROXMOX_VE_API_TOKEN": "adlab@pve!terraform=secret-1",
    }


def test_expired_token_gets_another_secret(adopted, tools, store):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    adopted.state["/access/users/packer@pve/token"][0]["expire"] = int(NOON.timestamp())

    install(tools(adopted))

    assert store.secrets == {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "secret-1"}


def test_token_that_never_expires_is_left_as_it_is(adopted, tools, store):
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    adopted.state["/access/users/packer@pve/token"][0]["expire"] = 0

    install(tools(adopted))

    assert adopted.secrets == 0


def test_secret_the_store_refuses_is_asked_for_again(clean, tools, store):
    installer = tools(clean)
    store.is_broken = True
    with pytest.raises(ProviderError, match="the store is full"):
        install(installer)
    store.is_broken = False

    assert install(installer).changes == ()
    assert "adlab@pve!terraform=secret-2" in store.secrets.values()


def test_interrupted_installation_goes_on_where_it_stopped(clean, tools):
    installer = tools(clean)
    clean.fails_at = "/access/acl"
    with pytest.raises(ProviderError, match="500"):
        install(installer)
    clean.fails_at = None
    done = len(clean.changes)

    assert install(installer).changes == ()
    assert {path for _, path, _ in clean.changes[done:]} == {"/access/acl"}


def test_change_that_did_not_stick_is_an_error(clean, tools, monkeypatch):
    monkeypatch.setattr(clean, "grant", lambda _form: None)

    with pytest.raises(ProviderError, match="still missing: AdlabTerraform on /pool/adlab"):
        install(tools(clean))


def test_engines_account_ends_with_exactly_what_the_doctor_asks_for(clean, tools):
    install(tools(clean))

    roles = {role["roleid"]: role["privs"].split(",") for role in clean.state["/access/roles"]}
    roles["PVEDatastoreUser"] = ["Datastore.AllocateSpace", "Datastore.Audit"]
    rights = {e["path"]: roles[e["roleid"]] for e in clean.acl if e["ugid"] == "adlab@pve"}
    target = load_installation(installation_path()).deployment.targets[0]
    assert check_rights(target, rights).verdict is Verdict.PASS


# ── the images ──────────────────────────────────────────────────────────────────────────

TERMS = "Microsoft's evaluation license terms for Windows 11 Enterprise"


@pytest.fixture
def new_image(lab, store):  # noqa: ARG001  # its installation file
    """Declare a release that nobody built, on a host whose tokens are in the store."""
    store.secrets = {"PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    path = installation_path()
    path.write_text(path.read_text(encoding="utf-8").replace("9011", "9012"), encoding="utf-8")


@pytest.mark.usefixtures("new_image")
def test_image_is_built_after_the_host_is_ready(adopted, tools, images):
    installer, told = tools(adopted), []
    plan = service.plan_installation(installer)

    left = service.apply_installation(
        plan.plan_id, installer, accepts_licenses=True, on_step=lambda *step: told.append(step)
    )

    assert [change.wanted.kind for change in plan.changes][-1] is Kind.IMAGE
    assert left.changes == ()
    assert 9012 in images.templates
    assert told[-1] == ("win11-ent-r002", "checking and recording")


@pytest.mark.usefixtures("new_image")
def test_nothing_is_done_before_the_license_terms_are_accepted(adopted, tools, images):
    installer = tools(adopted)
    plan = service.plan_installation(installer)

    with pytest.raises(InstallationError, match=re.escape(TERMS)):
        service.apply_installation(plan.plan_id, installer)

    assert (len(plan.licenses), adopted.changes, images.calls) == (1, [], [])


@pytest.mark.usefixtures("new_image")
def test_image_left_to_the_operator_does_not_hold_the_rest(clean, tools):
    """A clean host gets its tokens first; the images come with the next plan."""
    left = install(tools(clean))

    assert clean.changes
    assert [(c.action, c.wanted.name) for c in left.changes] == [(Action.BY_HAND, "win11-ent-r002")]
    assert left.licenses == ()


@pytest.mark.usefixtures("new_image")
def test_image_that_fits_only_now_is_left_for_the_next_plan(adopted, tools, images):
    """Nobody approved its build, and a base that turned out smaller is not an error."""
    path = installation_path()
    path.write_text(path.read_text(encoding="utf-8").replace("9001", "9002"), encoding="utf-8")
    installer = tools(adopted)
    plan = service.plan_installation(installer)

    left = service.apply_installation(plan.plan_id, installer, accepts_licenses=True)

    planned = {c.wanted.name: c.action for c in plan.changes if c.wanted.kind is Kind.IMAGE}
    assert planned == {"ws2022-core-r002": Action.CREATE, "win11-ent-r002": Action.BY_HAND}
    assert [change.wanted.name for change in left.changes] == ["win11-ent-r002"]
    assert 9012 not in images.templates


@pytest.mark.usefixtures("new_image")
def test_images_wait_for_a_host_that_can_hold_them(clean, tools):
    clean.state["/nodes/pve01/storage"] = []

    plan = service.plan_installation(tools(clean))

    assert Kind.IMAGE not in {change.wanted.kind for change in plan.changes}


@pytest.mark.usefixtures("new_image")
def test_command_shows_what_a_build_uses_and_asks_about_the_terms(ready_command, images):
    result = ready_command(lines=(PASSWORD, "y", "y"))

    assert result.exit_code == 0, result.output
    text = flat(result.output)
    assert "create image win11-ent-r002" in text
    assert "Win11_26H2_Enterprise_Eval_en-us.iso" in text
    assert f"Do you accept {TERMS}" in text
    assert "win11-ent-r002: checking and recording" in text
    assert "/images/logs/win11-ent-r002-base.log\n" in result.output  # whole, to be copied
    assert 9012 in images.templates


@pytest.mark.usefixtures("new_image")
def test_command_builds_nothing_if_the_terms_are_not_accepted(ready_command, adopted, images):
    assert ready_command(lines=(PASSWORD, "n")).exit_code == EXIT_FAILED
    assert (adopted.changes, images.calls) == ([], [])


@pytest.mark.usefixtures("new_image")
@pytest.mark.parametrize(("option", "code"), [([], EXIT_ERROR), (["--accept-licenses"], 0)])
def test_approved_plan_needs_the_terms_accepted_in_words(ready_command, images, option, code):
    plan_id = json.loads(ready_command("--plan", "--json").stdout)["plan_id"]

    result = ready_command("--approve", plan_id, *option)

    assert result.exit_code == code, result.output
    assert (9012 in images.templates) is (code == 0)


# ── the secret store ────────────────────────────────────────────────────────────────────

FAKE_SECRETS = """#!/bin/sh
cat > "$FAKE/stdin"
echo "$*" >> "$FAKE/calls"
[ "$1" = list ] && printf 'ONE\\nTWO\\n'
exit $(cat "$FAKE/rc")
"""


@pytest.fixture
def fake_secrets(tmp_path, monkeypatch):
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "adlab-secrets").write_text(FAKE_SECRETS)
    (fake / "adlab-secrets").chmod(0o755)
    (fake / "rc").write_text("0")
    monkeypatch.setenv("FAKE", str(fake))
    monkeypatch.setenv("PATH", str(fake), prepend=":")
    return fake


def test_store_lists_names(fake_secrets):  # noqa: ARG001
    assert AgeSecretStore().list_names() == {"ONE", "TWO"}


def test_secret_is_never_on_a_command_line(fake_secrets):
    AgeSecretStore().save("ONE", "a-secret")

    assert (fake_secrets / "stdin").read_text() == "a-secret\n"
    assert (fake_secrets / "calls").read_text() == "set ONE\n"


def test_store_that_fails_is_an_error_without_the_secret(fake_secrets):
    (fake_secrets / "rc").write_text("1")

    with pytest.raises(ProviderError, match="adlab-secrets set failed") as failed:
        AgeSecretStore().save("ONE", "a-secret")

    assert "a-secret" not in str(failed.value)


def test_missing_store_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="cannot run adlab-secrets"):
        AgeSecretStore().list_names()


# ── the command ─────────────────────────────────────────────────────────────────────────

runner = CliRunner()


@pytest.fixture
def command(clean, tools, monkeypatch):
    return _build_command(clean, tools, monkeypatch)


@pytest.fixture
def ready_command(adopted, tools, monkeypatch):
    """The same command, on a host that has everything but an image."""
    return _build_command(adopted, tools, monkeypatch)


def _build_command(host, tools, monkeypatch):
    asked = []

    def _open(user, secret):
        asked.append((user, secret))
        return tools(host, user, secret)

    monkeypatch.setattr("adlab.service.open_installer", _open)

    def _run(*args, lines=(PASSWORD,)):
        return runner.invoke(app, ["install", *args], input="".join(f"{x}\n" for x in lines))

    _run.asked = asked
    return _run


def test_command_shows_the_plan_and_changes_nothing(command, clean):
    result = command("--plan")

    assert result.exit_code == 0, result.output
    text = flat(result.output)
    assert "create pool adlab" in text
    assert re.search(r"Plan [0-9a-f]{12}", text)
    assert PASSWORD not in result.output
    assert clean.changes == []


def test_command_installs_once_confirmed(command, clean, store):
    result = command(lines=(PASSWORD, "y"))

    assert result.exit_code == 0, result.output
    assert clean.changes
    assert "installed" in result.output
    assert "nothing to change" in result.output
    assert command.asked == [("root@pam", PASSWORD)]
    assert not any(secret in result.output for secret in [PASSWORD, *store.secrets.values()])


def test_command_changes_nothing_without_a_yes(command, clean):
    assert command(lines=(PASSWORD, "n")).exit_code == EXIT_FAILED
    assert clean.changes == []


def test_command_takes_an_approved_plan_without_asking(command, clean):
    plan_id = json.loads(command("--plan", "--json").stdout)["plan_id"]

    result = command("--approve", plan_id)

    assert result.exit_code == 0, result.output
    assert clean.changes


def test_command_refuses_another_plan(command, clean):
    result = command("--approve", "0123456789ab")

    assert result.exit_code == EXIT_ERROR
    assert clean.changes == []


def test_command_says_what_is_left_to_do_by_hand(command, clean):
    clean.state["/nodes/pve01/network"].pop()

    result = command(lines=(PASSWORD, "y"))

    assert result.exit_code == EXIT_FAILED
    assert "by hand bridge vmbr1" in flat(result.output)
    assert "docs/guides/proxmox-host.md" in flat(result.output)


def test_command_with_nothing_to_do_asks_nothing(command):
    command(lines=(PASSWORD, "y"))

    result = command()

    assert result.exit_code == 0
    assert "nothing to change" in result.output


def test_command_does_not_offer_a_blocked_plan(command, clean):
    clean.state["/nodes/pve01/storage"] = []

    result = command()

    assert result.exit_code == EXIT_FAILED
    assert "local-lvm" in result.output
    assert clean.changes == []


@pytest.mark.parametrize("args", [["--json"], ["--plan", "--approve", "0123456789ab"]])
def test_command_refuses_options_that_do_not_go_together(command, args):
    assert command(*args).exit_code == EXIT_ERROR
    assert command.asked == []


def test_guide_lists_every_role_and_path():
    guide = (REPO_ROOT / "docs/guides/proxmox-automation-account.md").read_text(encoding="utf-8")

    for item in list_wanted("pve01", "local-lvm"):
        if item.kind is Kind.ROLE:
            assert item.name in guide
        if item.kind is Kind.GRANT:
            assert item.values["path"] in guide
