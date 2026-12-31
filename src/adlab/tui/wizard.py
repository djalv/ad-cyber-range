"""The wizard: eight steps on the screen, which end in an approved plan (spec §13.6, ADR-0042).

The ninth step, validation, belongs to the command that carries the plan out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeVar

from textual import on, work
from textual.app import App
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import Button, ContentSwitcher, Footer, Input, Label, Static

from adlab import service
from adlab.errors import AdlabError, InstallationError
from adlab.tui.steps import (
    STEPS,
    ApprovalStep,
    DiscoveryStep,
    NetworkStep,
    PlanStep,
    ProviderStep,
    ResourcesStep,
    Step,
)
from adlab.tui.widgets import AnswerError

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import SecretStr
    from textual.app import ComposeResult

    from adlab.tui.steps import Login

T = TypeVar("T")
TOTAL_STEPS = len(STEPS) + 1  # with the validation
STYLE = """
#title { padding: 0 1; background: $primary; color: $text; width: 100%; text-style: bold; }
ContentSwitcher { height: 1fr; }
ContentSwitcher > VerticalScroll { padding: 1 2; }
.field { height: auto; margin-top: 1; }
.hint { color: $text-muted; margin-top: 1; }
#machines { height: auto; margin-top: 1; }
.machine { height: auto; }
.machine .name { width: 2fr; }
.machine .address { width: 2fr; }
.machine .port { width: 1fr; }
#licenses { height: auto; margin-top: 1; }
#message { height: auto; max-height: 6; padding: 0 2; color: $text-error; }
#message.busy { color: $text-muted; }
#buttons { height: auto; padding: 0 1; }
#buttons Button { margin-right: 2; }
#next { width: 29; }
"""


@dataclass(frozen=True)
class WizardResult:
    """How the wizard ended.

    Attributes:
        plan: The last plan it showed.
        tools: The signed-in session the plan was made with.
        is_approved: Whether the operator said yes to it, and to its license terms.
    """

    plan: service.InstallationPlan
    tools: service.InstallerTools
    is_approved: bool


@dataclass(frozen=True)
class Session:
    """What the operator's sign-in opened."""

    endpoint: str
    user: str
    tools: service.InstallerTools
    proposal: service.Proposal
    missing: frozenset[str]


class Wizard(App[WizardResult]):
    """Asks for an installation, shows its plan, and ends when somebody approves it."""

    TITLE = "adlab wizard"
    CSS = STYLE
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [  # noqa: RUF012  # Textual declares it as a class variable already
        Binding("ctrl+n", "go_on", "Next", priority=True),
        Binding("ctrl+p", "go_back", "Back", priority=True),
        Binding("ctrl+q", "quit", "Leave", priority=True),
    ]

    def __init__(self, *, replace: bool = False) -> None:
        """Create the wizard.

        Args:
            replace: Whether it may replace the installation file there is.
        """
        super().__init__()
        self.crash: Exception | None = None  # told outside: see _ask
        self._may_replace = replace
        self._session: Session | None = None
        self._plan: service.InstallationPlan | None = None
        self._is_busy = False

    def compose(self) -> ComposeResult:
        """Lay out the title, the steps, the message and the buttons."""
        yield Label(id="title")
        with ContentSwitcher(initial=STEPS[0].step_id):
            for step in STEPS:
                yield step()
        yield Static(id="message", markup=False)
        with Horizontal(id="buttons"):
            yield Button("Back", id="back")
            yield Button("Next", id="next", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        """Start at the first step."""
        self._show(ProviderStep)

    # ── moving between the steps ────────────────────────────────────────────────────────

    @on(Button.Pressed, "#next")
    async def action_go_on(self) -> None:
        """Take this step's answers and go to the next one, or say what is wrong with them."""
        if self._is_busy:
            return
        self._say("")
        step = self._get_current()
        try:
            await self._finish(step)
        except AnswerError as exc:
            self._say(str(exc))

    @on(Button.Pressed, "#back")
    def action_go_back(self) -> None:
        """Go to the step before this one; the answers stay."""
        index = STEPS.index(type(self._get_current()))
        if index and not self._is_busy:
            self._say("")
            self._show(STEPS[index - 1])

    @on(Input.Submitted)
    def _leave_field(self) -> None:
        self.screen.focus_next()

    async def _finish(self, step: Step) -> None:
        if isinstance(step, ProviderStep):
            self._connect(step.read())
        elif isinstance(step, PlanStep):
            await self._leave_plan()
        elif isinstance(step, ApprovalStep):
            step.read()
            self._end(is_approved=True)
        else:
            if isinstance(step, (DiscoveryStep, ResourcesStep, NetworkStep)):
                step.read()
            self._show(STEPS[STEPS.index(type(step)) + 1])

    def _show(self, step: type[Step]) -> None:
        number = STEPS.index(step) + 1
        self.query_one("#title", Label).update(f"Step {number} of {TOTAL_STEPS}: {step.title}")
        self.query_one(ContentSwitcher).current = step.step_id
        self._plan = None if step is PlanStep else self._plan
        if step is PlanStep:
            self.query_one(PlanStep).show_file(service.draft_configuration(self._read_answers()))
        label = {ProviderStep: "Connect", PlanStep: "Write the file and plan"}.get(step, "Next")
        if step is ApprovalStep and self._plan:
            label = f"Apply plan {self._plan.plan_id}"
        self.query_one("#next", Button).label = label
        self.query_one("#back", Button).disabled = number == 1
        questions = self.query_one(step).query("RadioSet, Input, Checkbox")
        ready = [widget for widget in questions if widget.focusable]
        (ready[0] if ready else self.query_one("#next")).focus()

    def _get_current(self) -> Step:
        return self.query_one(f"#{self.query_one(ContentSwitcher).current}", Step)

    def _end(self, *, is_approved: bool) -> None:
        if self._plan and self._session:
            self.exit(WizardResult(self._plan, self._session.tools, is_approved))

    # ── what the steps do ───────────────────────────────────────────────────────────────

    def _connect(self, login: Login) -> None:
        old = self._session
        if old and not login.secret and (old.endpoint, old.user) == (login.endpoint, login.user):
            self._show(DiscoveryStep)  # nothing changed, and the secret was not kept
            return
        if not login.secret:
            msg = "the password, or the token's secret, is needed to sign in"
            raise AnswerError(msg)

        def discover() -> Session:
            secret = login.secret.get_secret_value()
            tools = service.open_installer(login.user, secret, login.endpoint)
            proposal = service.propose_installation(tools.discovery, tools.controller)
            missing = service.list_missing_secrets(tools.store)
            names = frozenset(secret.name for secret in missing)
            return Session(login.endpoint, login.user, tools, proposal, names)

        self.query_one(ProviderStep).get_field("secret").clear()
        self._ask("signing in and looking at the host", discover, self._start_session)

    def _start_session(self, session: Session) -> None:
        self._session = session
        suggestion = service.suggest_answers(session.proposal)
        for step in self.query(Step):
            step.show(session.proposal, suggestion, session.missing)
        self._show(DiscoveryStep)

    def _read_answers(self) -> service.InstallationAnswers:
        installation_id, node = self.query_one(DiscoveryStep).read()
        resources = self.query_one(ResourcesStep).read()
        return service.InstallationAnswers(
            installation_id=installation_id,
            endpoint=self._session.endpoint if self._session else "",
            node=node,
            ram_gb=resources.ram_gb,
            reserved_gb=resources.reserved_gb,
            templates=resources.templates,
            probe_template=resources.probe_template,
            protected=self.query_one(NetworkStep).read(),
        )

    async def _leave_plan(self) -> None:
        plan = self._plan
        if plan is None:
            self._write_and_plan()
        elif plan.is_applicable:
            await self.query_one(ApprovalStep).ask(plan)
            self._show(ApprovalStep)
        else:
            self._end(is_approved=False)

    def _write_and_plan(self) -> None:
        if self._session is None:
            return
        tools = self._session.tools
        text = service.draft_configuration(self._read_answers())
        secrets: dict[str, SecretStr] = {}
        for step in self.query(Step):
            secrets |= step.read_secrets()

        def write() -> service.InstallationPlan:
            result = service.save_configuration(text, replace=self._may_replace)
            if result.errors:
                msg = f"the file was not written: {'; '.join(result.errors)}"
                raise InstallationError(msg)
            self._may_replace = True  # from here on it is this wizard's own file
            values = {name: secret.get_secret_value() for name, secret in secrets.items()}
            service.store_secrets(tools.store, values)
            return service.plan_installation(tools)

        self._ask("writing the file and comparing the host with it", write, self._show_plan)

    def _show_plan(self, plan: service.InstallationPlan) -> None:
        self._plan = plan
        self.query_one(PlanStep).show_plan(plan)
        label = "Next" if plan.is_applicable else "Finish"
        button = self.query_one("#next", Button)
        button.label = label
        button.focus()

    # ── questions that take a while ─────────────────────────────────────────────────────

    def _say(self, text: str, *, is_busy: bool = False) -> None:
        self._is_busy = is_busy
        message = self.query_one("#message", Static)
        message.set_class(is_busy, "busy")
        message.update(text)
        self.query_one("#next", Button).disabled = is_busy

    def _ask(self, what: str, question: Callable[[], T], then: Callable[[T], None]) -> None:
        self._say(f"{what} …", is_busy=True)
        self._answer(question, then)

    @work(thread=True)
    def _answer(self, question: Callable[[], T], then: Callable[[T], None]) -> None:
        try:
            answer = question()
        except AdlabError as exc:
            self.call_from_thread(self._say, str(exc))
        except Exception as exc:  # noqa: BLE001  # raised again by open_wizard
            # Textual would print every local variable with the traceback, the password included.
            self.crash = exc
            self.call_from_thread(self.exit)
        else:
            self.call_from_thread(self._say, "")
            self.call_from_thread(then, answer)


def open_wizard(*, replace: bool = False) -> WizardResult | None:
    """Run the wizard in this terminal.

    Args:
        replace: Whether it may replace the installation file there is.

    Returns:
        How it ended; ``None`` if the operator left before there was a plan to end with.
    """
    wizard = Wizard(replace=replace)
    result = wizard.run()
    if wizard.crash:
        raise wizard.crash
    return result
