"""``adlab wizard``: its screens, and its parity with the command line."""

import asyncio
import copy
import sys
from ipaddress import IPv4Address, IPv4Network
from types import SimpleNamespace

import pytest
import yaml
from textual.widgets import Button, Checkbox, ContentSwitcher, Input, RadioButton, Static
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import EXIT_ERROR, EXIT_FAILED, app
from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.ports import Route
from adlab.errors import ProviderError
from adlab.providers.proxmox_admin import ProxmoxAdministrator
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.service.scenarios import INSTALLATION_SCHEMA
from adlab.settings import installation_path
from adlab.tui.widgets import Checks
from adlab.tui.wizard import STEPS, Wizard, open_wizard
from adlab.validation.installation_check import find_installation_errors
from adlab.validation.manifest_check import load_schema_validator
from tests.fakes import FakeImages
from tests.helpers import flat
from tests.hosts import (
    ENDPOINT,
    NOON,
    PASSWORD,
    FakeConnection,
    FakeController,
    FakeStore,
    make_adopted_host,
    make_clean_host,
)

SIZE = (110, 60)
BUILD_PASSWORD = "Build-Hunter2"  # noqa: S105  # a made-up value
API_KEY = "an-api-key"
STORED = {"WINDOWS_BUILD_PASSWORD": "a", "OPNSENSE_API_KEY": "b", "OPNSENSE_API_SECRET": "c"}


class Controller(FakeController):
    """A controller whose tunnel and names work."""

    def list_routes(self):
        return (Route(IPv4Network("0.0.0.0/0"), "eth0"),)

    def get_gateway_address(self):
        return IPv4Address("192.0.2.241")

    def get_handshake_age(self):
        return 30.0

    def resolve(self, _host_name):
        return IPv4Address("192.0.2.50")

    def list_resolvers(self):
        return ("192.0.2.1",)


@pytest.fixture
def host():
    return make_clean_host()


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def images():
    return FakeImages()


@pytest.fixture
def signed_in(host, store, images, monkeypatch):
    """Sign in to the imitation of a host, and tell who asked."""
    asked = []

    def _open(user, secret, endpoint=""):
        asked.append((user, secret, endpoint))
        api = ProxmoxApi.sign_in(ENDPOINT, user, secret, lambda: FakeConnection(host))
        return service.InstallerTools(
            administrator=ProxmoxAdministrator(api, now=lambda: NOON),
            discovery=ProxmoxDiscovery(api, now=lambda: NOON),
            controller=Controller(),
            store=store,
            image_host=images,
            image_builder=images,
        )

    monkeypatch.setattr("adlab.service.open_installer", _open)
    return asked


def play(scenario, *, replace=False):
    """Run the wizard without a terminal, and return how it ended."""
    wizard = Wizard(replace=replace)

    async def _run():
        async with wizard.run_test(size=SIZE) as pilot:
            await scenario(Player(wizard, pilot))
        return wizard.return_value

    return asyncio.run(_run())


class Player:
    """A person at the keyboard."""

    def __init__(self, wizard, pilot):
        self.app = wizard
        self.pilot = pilot

    @property
    def step(self):
        return self.app.query_one(ContentSwitcher).current

    @property
    def message(self):
        return str(self.app.query_one("#message", Static).content)

    @property
    def screen_text(self):
        """What the current step shows, without the answers."""
        step = self.app.query_one(f"#{self.step}")
        return "\n".join(str(widget.content) for widget in step.query(Static))

    def write(self, **answers):
        for name, value in answers.items():
            self.app.query_one(f"#{name}", Input).value = str(value)

    async def go_on(self):
        await self.pilot.press("ctrl+n")
        await self.app.workers.wait_for_complete()
        await self.pilot.pause()

    async def go_back(self):
        await self.pilot.press("ctrl+p")
        await self.pilot.pause()

    async def connect(self, password=PASSWORD):
        self.write(endpoint=ENDPOINT, secret=password)
        await self.go_on()

    async def reach(self, name):
        """Connect and accept every default answer until a step."""
        await self.connect()
        while self.step != name:
            await self.go_on()  # twice on the plan: it is made, then it is approved
            assert not self.message


# ── what an unsupported choice looks like ───────────────────────────────────────────────


def test_only_what_is_implemented_can_be_chosen():
    async def _look(player):
        buttons = list(player.app.query(RadioButton))
        assert [b.disabled for b in buttons if "(not supported" in str(b.label)] == [True] * 5
        assert [b.value for b in buttons if "(supported" in str(b.label)] == [True] * 3

    play(_look)


def test_keyboard_cannot_choose_what_is_not_supported():
    async def _try(player):
        player.app.query_one("#topology").focus()
        await player.pilot.press("down", "enter", "down", "space")
        assert [b.value for b in player.app.query("#topology RadioButton")] == [
            True,
            False,
            False,
            False,
        ]

    play(_try)


@pytest.mark.parametrize(
    ("options", "place"),
    [
        (service.TOPOLOGIES, ("deployment", "topology")),
        (service.ACCESS_WAYS, ("network", "access")),
        (service.FIREWALL_MODES, ("network", "firewall", "mode")),
    ],
)
def test_the_file_accepts_exactly_what_the_wizard_offers(valid_installation, options, place):
    validator = load_schema_validator(INSTALLATION_SCHEMA)
    for option in options:
        document = copy.deepcopy(valid_installation)
        *path, key = place
        section = document
        for name in path:
            section = section[name]
        section[key] = option.name

        errors = find_installation_errors(yaml.safe_dump(document), validator)

        assert (errors == ()) is option.is_supported, option.name
        assert not any("enum" in error for error in errors), "the schema does not know it"


# ── signing in ──────────────────────────────────────────────────────────────────────────


def test_wrong_password_stays_on_the_first_step(signed_in):
    async def _connect(player):
        await player.connect("wrong")
        assert player.step == "provider"
        assert "wrong" not in player.message
        assert player.message
        assert not player.app.query_one("#next", Button).disabled

    assert play(_connect) is None
    assert signed_in == [("root@pam", "wrong", ENDPOINT)]


@pytest.mark.parametrize("missing", ["endpoint", "secret"])
def test_nobody_signs_in_with_half_a_login(signed_in, missing):
    async def _connect(player):
        player.write(**{"endpoint": ENDPOINT, "secret": PASSWORD, missing: ""})
        await player.go_on()
        assert player.step == "provider"
        assert player.message

    play(_connect)
    assert signed_in == []


@pytest.mark.usefixtures("signed_in")
def test_password_is_forgotten_as_soon_as_it_was_used():
    async def _connect(player):
        await player.connect()
        assert player.step == "discovery"
        assert player.app.query_one("#secret", Input).value == ""

    play(_connect)


def test_going_back_does_not_ask_for_the_password_again(signed_in):
    async def _return(player):
        await player.connect()
        await player.go_back()
        assert player.step == "provider"
        await player.go_on()
        assert player.step == "discovery"

    play(_return)
    assert len(signed_in) == 1


@pytest.mark.usefixtures("signed_in")
def test_another_host_needs_the_password_again():
    async def _change(player):
        await player.connect()
        await player.go_back()
        player.write(endpoint="https://another.example.test:8006")
        await player.go_on()
        assert player.step == "provider"
        assert "password" in player.message

    play(_change)


def test_unexpected_error_never_prints_the_password(monkeypatch, capsys):
    """Textual prints local variables with a traceback, so the error is raised outside it."""

    def _break(_user, secret, _endpoint=""):
        raise RuntimeError(f"a bug, with {len(secret)} characters at hand")

    monkeypatch.setattr("adlab.service.open_installer", _break)

    def _run(wizard):
        async def _connect():
            async with wizard.run_test(size=SIZE) as pilot:
                player = Player(wizard, pilot)
                player.write(endpoint=ENDPOINT, secret=PASSWORD)
                await pilot.press("ctrl+n")
                await pilot.pause()

        asyncio.run(_connect())

    monkeypatch.setattr(Wizard, "run", _run)

    with pytest.raises(RuntimeError, match="a bug"):
        open_wizard()

    output = capsys.readouterr()
    assert PASSWORD not in output.out + output.err


# ── the questions ───────────────────────────────────────────────────────────────────────


@pytest.mark.usefixtures("signed_in")
def test_each_step_shows_what_was_found_about_it():
    async def _look(player):
        await player.connect()
        shown = {"discovery": "topology", "resources": "memory", "network": "lab bridge"}
        shown |= {"access": "tunnel", "firewall": "gateway api"}
        for name, check in shown.items():
            assert player.step == name
            text = str(player.app.query_one(f"#{name}").query_one(Checks).content)
            assert f"{check}: " in text
            await player.go_on()

    play(_look)


@pytest.mark.usefixtures("signed_in")
def test_bad_check_says_how_to_fix_it():
    async def _look(player):
        await player.reach("firewall")
        assert "UNKNOWN gateway api: " in player.screen_text
        assert "-> check that the gateway is on" in player.screen_text

    play(_look)


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize(
    ("step", "field", "value", "message"),
    [
        ("discovery", "node", "", "Node name"),
        ("resources", "ram_gb", "a lot", "a number"),
        ("resources", "probe", "9021.5", "a whole number"),
    ],
)
def test_answer_that_cannot_be_used_stays_on_its_step(step, field, value, message):
    async def _answer(player):
        await player.reach(step)
        player.write(**{field: value})
        await player.go_on()
        assert player.step == step
        assert message in player.message
        assert not value or value not in player.message

    play(_answer)


@pytest.mark.usefixtures("signed_in")
def test_added_machine_needs_all_of_its_values():
    async def _add(player):
        await player.reach("network")
        await player.pilot.click("#add")
        row = player.app.query(".machine").last()
        await player.go_on()
        assert player.step == "access", "an empty row is no machine"
        await player.go_back()
        row.query_one(".name", Input).value = "a home computer"
        await player.go_on()
        assert player.step == "network"
        assert "a home computer" in player.message

    play(_add)


# ── the file and the plan ───────────────────────────────────────────────────────────────

runner = CliRunner()


def answer_command_line(monkeypatch, tmp_path, tools):
    """Give ``adlab init`` the answers of the wizard, and return the file and the plan."""
    path = tmp_path / "from-the-command-line.yaml"
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    proposal = service.propose_installation(tools.discovery, tools.controller)
    monkeypatch.setattr("adlab.service.propose_installation", lambda: proposal)
    # Every default, one more machine, no other, and yes.
    lines = "\n" * 18 + "a home computer\n192.0.2.77\n445\n\ny\n"
    result = runner.invoke(app, ["init"], input=lines)
    assert result.exit_code == 0, result.output
    return path.read_text(encoding="utf-8"), service.plan_installation(tools)


def test_same_answers_give_the_same_file_and_plan_as_the_command_line(
    signed_in, monkeypatch, tmp_path, host
):
    async def _answer(player):
        await player.reach("network")
        await player.pilot.click("#add")
        row = player.app.query(".machine").last()
        for name, value in (("name", "a home computer"), ("address", "192.0.2.77"), ("port", 445)):
            row.query_one(f".{name}", Input).value = str(value)
        while player.step != "approval":
            await player.go_on()
            assert not player.message
        await player.go_on()

    result = play(_answer)
    text = installation_path().read_text(encoding="utf-8")

    expected_text, expected_plan = answer_command_line(
        monkeypatch, tmp_path, service.open_installer("root@pam", PASSWORD)
    )

    assert text == expected_text
    assert "192.0.2.77" in text
    assert result.is_approved
    assert result.plan.changes
    assert result.plan.plan_id == expected_plan.plan_id
    assert host.changes == [], "the wizard only plans"
    assert signed_in[0] == ("root@pam", PASSWORD, ENDPOINT)


@pytest.mark.usefixtures("signed_in")
def test_file_is_shown_before_it_is_written():
    async def _look(player):
        await player.reach("plan")
        assert "installation_id: lab-local-01" in player.screen_text
        assert not installation_path().exists()
        await player.go_on()
        assert installation_path().exists()
        assert "create   pool" in player.screen_text

    play(_look)


def test_secrets_go_to_the_store_and_never_to_the_file(signed_in, store):  # noqa: ARG001
    async def _answer(player):
        await player.reach("plan")
        player.write(WINDOWS_BUILD_PASSWORD=BUILD_PASSWORD, OPNSENSE_API_KEY=API_KEY)
        assert store.secrets == {}
        await player.go_on()
        assert BUILD_PASSWORD not in player.screen_text

    play(_answer)

    assert store.secrets == {
        "WINDOWS_BUILD_PASSWORD": BUILD_PASSWORD,
        "OPNSENSE_API_KEY": API_KEY,
    }, "the empty one was not given"
    text = installation_path().read_text(encoding="utf-8")
    assert not [secret for secret in (PASSWORD, BUILD_PASSWORD, API_KEY) if secret in text]


def test_secret_that_is_stored_already_is_not_asked_for(signed_in, store):  # noqa: ARG001
    store.secrets = {**STORED}
    del store.secrets["OPNSENSE_API_SECRET"]

    async def _look(player):
        await player.connect()
        shown = {name: player.app.query_one(f"#{name}").parent.display for name in STORED}
        assert shown == {
            "WINDOWS_BUILD_PASSWORD": False,
            "OPNSENSE_API_KEY": False,
            "OPNSENSE_API_SECRET": True,
        }

    play(_look)


def test_invalid_file_is_not_written_and_no_secret_is_stored(signed_in, store):  # noqa: ARG001
    async def _answer(player):
        await player.connect()
        player.write(installation_id="Not An Id", WINDOWS_BUILD_PASSWORD=BUILD_PASSWORD)
        while player.step != "plan":
            await player.go_on()
        await player.go_on()
        assert "installation_id" in player.message
        assert player.step == "plan"

    assert play(_answer) is None
    assert not installation_path().exists()
    assert store.secrets == {}


@pytest.mark.usefixtures("signed_in")
def test_answer_can_be_corrected_after_the_plan():
    """The file it wrote is its own: it may write it again, and nobody else's."""

    async def _correct(player):
        await player.reach("plan")
        await player.go_on()
        for _ in range(5):
            await player.go_back()
        player.write(installation_id="lab-home-02")
        while player.step != "approval":
            await player.go_on()
            assert not player.message

    play(_correct)

    assert "installation_id: lab-home-02" in installation_path().read_text(encoding="utf-8")


@pytest.mark.usefixtures("signed_in")
def test_file_of_somebody_else_is_never_replaced():
    async def _write(player):
        await player.reach("plan")
        installation_path().write_text("another: file\n", encoding="utf-8")
        await player.go_on()
        assert "--replace" in player.message

    play(_write)

    assert installation_path().read_text(encoding="utf-8") == "another: file\n"


def test_blocker_is_explained_and_cannot_be_approved(signed_in, host):  # noqa: ARG001
    async def _plan(player):
        await player.connect()
        player.write(node="pve09")
        while player.step != "plan":
            await player.go_on()
        await player.go_on()
        assert "blocked: the installation is on pve09" in player.screen_text
        assert str(player.app.query_one("#next", Button).label) == "Finish"
        await player.go_on()

    result = play(_plan)

    assert not result.is_approved
    assert result.plan.blockers
    assert host.changes == []


def test_license_terms_are_accepted_one_by_one(signed_in, store, host):  # noqa: ARG001
    store.secrets = {**STORED, "PROXMOX_VE_API_TOKEN": "x", "PROXMOX_TOKEN": "y"}
    host.state = make_adopted_host().state

    async def _approve(player):
        await player.reach("resources")
        player.write(**{"win11-ent": 9012})
        while player.step != "approval":
            await player.go_on()
            assert not player.message
        boxes = list(player.app.query(Checkbox))
        assert boxes
        await player.go_on()
        assert "license" in player.message
        for box in boxes:
            box.value = True
        await player.go_on()

    assert play(_approve).is_approved
    assert host.changes == []


# ── the command ─────────────────────────────────────────────────────────────────────────


@pytest.fixture
def terminal(monkeypatch):
    """Pretend that the command runs in a terminal."""

    class _Terminal:
        def __getattr__(self, name):
            return getattr(sys.__stdin__, name)

        def isatty(self):
            return True

    streams = SimpleNamespace(stdin=_Terminal(), stdout=_Terminal())
    monkeypatch.setattr("adlab.cli.main.sys", streams)


def test_command_needs_a_terminal():
    result = runner.invoke(app, ["wizard"])

    assert result.exit_code == EXIT_ERROR
    assert "adlab install --approve" in flat(result.output)


@pytest.mark.usefixtures("terminal")
def test_command_says_how_to_get_textual(monkeypatch):
    monkeypatch.setitem(sys.modules, "adlab.tui.wizard", None)

    result = runner.invoke(app, ["wizard"])

    assert result.exit_code == EXIT_ERROR
    assert "pip install -e '.[tui]'" in result.output


@pytest.mark.usefixtures("terminal")
def test_command_refuses_before_asking_when_there_is_an_installation(monkeypatch):
    installation_path().write_text("another: file\n", encoding="utf-8")
    monkeypatch.setattr("adlab.tui.wizard.open_wizard", lambda **_: pytest.fail("it asked"))

    result = runner.invoke(app, ["wizard"])

    assert result.exit_code == EXIT_ERROR
    assert "--replace" in flat(result.output)


@pytest.mark.usefixtures("terminal")
def test_leaving_changes_nothing_on_the_host(monkeypatch):
    monkeypatch.setattr("adlab.tui.wizard.open_wizard", lambda **_: None)

    result = runner.invoke(app, ["wizard"])

    assert result.exit_code == EXIT_FAILED
    assert "nothing was changed on the host" in result.output


@pytest.mark.parametrize(
    ("answer", "is_on"), [("n\n", False), ("\n", False), ("y\nn\n", False), ("y\ny\n", True)]
)
@pytest.mark.usefixtures("terminal", "signed_in")
def test_approved_plan_is_applied_and_validated(host, monkeypatch, answer, is_on):
    async def _approve(player):
        await player.reach("approval")
        await player.go_on()

    monkeypatch.setattr("adlab.tui.wizard.open_wizard", lambda **_: play(_approve))

    result = runner.invoke(app, ["wizard"], input=answer)

    assert result.exit_code == EXIT_FAILED, "this process has no environment loaded"
    text = flat(result.output)
    assert "installed; what is left" in text
    assert "nothing to change" in text
    assert "Step 9 of 9: Validation" in text
    assert "proxmox api" in text
    assert host.changes
    assert text.index("Step 9 of 9") < text.index("Optional: an AI assistant")
    assert service.find_assistant_status().roles[0].enabled is is_on
    assert ("Left off" in text) is not is_on
    assert "Aborted" not in text


@pytest.mark.usefixtures("terminal")
def test_plan_nobody_approved_is_only_shown(signed_in, host, monkeypatch):  # noqa: ARG001
    async def _finish(player):
        await player.connect()
        player.write(node="pve09")
        while player.step != "plan":
            await player.go_on()
        await player.go_on()
        await player.go_on()

    monkeypatch.setattr("adlab.tui.wizard.open_wizard", lambda **_: play(_finish))

    result = runner.invoke(app, ["wizard"])

    assert result.exit_code == EXIT_FAILED
    assert "blocked: the installation is on pve09" in flat(result.output)
    assert "assistant" not in result.output
    assert host.changes == []


def test_the_steps_are_those_of_the_specification():
    assert [step.title for step in STEPS] == [
        "Provider",
        "Discovery",
        "Resources",
        "Network",
        "Access",
        "Firewall",
        "Plan",
        "Approval",
    ]


def test_store_that_cannot_be_read_is_said_at_the_start(signed_in, store, monkeypatch):  # noqa: ARG001
    def _fail():
        raise ProviderError("cannot run adlab-secrets list: FileNotFoundError")

    monkeypatch.setattr(store, "list_names", _fail)

    async def _connect(player):
        await player.connect()
        assert player.step == "provider"
        assert "adlab-secrets" in player.message

    play(_connect)
