"""The wizard's steps: each shows what was found about it and asks what only the operator knows."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, NamedTuple

from pydantic import SecretStr
from textual.containers import Vertical, VerticalScroll
from textual.widgets import Button, Checkbox, Static

from adlab.service import (
    ACCESS_WAYS,
    FIREWALL_MODES,
    OPERATOR_SECRETS,
    TOPOLOGIES,
    Proposal,
    ProtectedMachine,
    Suggestion,
    describe_change,
    suggest_answers,
)
from adlab.tui.widgets import (
    AnswerError,
    Checks,
    Choice,
    Field,
    MachineRow,
    describe_plan,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from textual.app import ComposeResult

    from adlab.service import InstallationPlan


class Login(NamedTuple):
    """Where to sign in, and as whom."""

    endpoint: str
    user: str
    secret: SecretStr


class NodeAnswers(NamedTuple):
    """What the runs may use of the node."""

    ram_gb: float
    reserved_gb: float
    templates: Mapping[str, int]
    probe_template: int


class Step(VerticalScroll):
    """One step of the wizard."""

    step_id: ClassVar[str]
    title: ClassVar[str]
    found: ClassVar[tuple[str, ...]] = ()  # the discovery's steps whose checks it shows

    def __init__(self) -> None:
        """Create the step, whose id is its name."""
        super().__init__(id=self.step_id)

    def show(self, proposal: Proposal, suggestion: Suggestion, missing: Collection[str]) -> None:
        """Show what was found, and suggest it as the answers.

        Args:
            proposal: What was found.
            suggestion: The default answers.
            missing: The names of the secrets that are not in the store.
        """
        checks = [
            check for step in proposal.steps if step.name in self.found for check in step.checks
        ]
        for view in self.query(Checks):
            view.show(checks)
        for secret in OPERATOR_SECRETS:
            if secret.step == self.step_id:
                self.get_field(secret.name).display = secret.name in missing
        self.suggest(suggestion)

    def suggest(self, suggestion: Suggestion) -> None:
        """Put the default answers in.

        Args:
            suggestion: The answers.
        """

    def get_field(self, name: str) -> Field:
        """Find a question of this step.

        Args:
            name: The id of its input.

        Returns:
            The question.
        """
        return next(field for field in self.query(Field) if field.name == name)

    def read_secrets(self) -> dict[str, SecretStr]:
        """Read the secrets this step asks for.

        Returns:
            The secrets by name; an empty one was not given.
        """
        return {
            secret.name: self.get_field(secret.name).read_secret()
            for secret in OPERATOR_SECRETS
            if secret.step == self.step_id
        }

    def compose_secrets(self) -> ComposeResult:
        """Lay out the secrets this step asks for, hidden until one is missing."""
        for secret in OPERATOR_SECRETS:
            if secret.step == self.step_id:
                label = f"{secret.label} (it goes to the secret store)"
                field = Field(label, secret.name, is_secret=True)
                field.display = False
                yield field


class ProviderStep(Step):
    """Step 1: where the lab will live, and who prepares it."""

    step_id = "provider"
    title = "Provider"

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Choice("Where will the lab run?", "topology", TOPOLOGIES)
        yield Field("Proxmox address, as https://HOST:8006", "endpoint")
        yield Field(
            "Administrator, or one of its API tokens as USER@REALM!TOKEN", "user", "root@pam"
        )
        yield Field(
            "Its password, or the token's secret (it is not kept)", "secret", is_secret=True
        )

    def read(self) -> Login:
        """Read who signs in.

        Returns:
            The login; its secret may be empty.

        Raises:
            AnswerError: If the address or the account is missing.
        """
        return Login(
            self.get_field("endpoint").read(str),
            self.get_field("user").read(str),
            self.get_field("secret").read_secret(),
        )


class DiscoveryStep(Step):
    """Step 2: the host, its node and the controller's tools."""

    step_id = "discovery"
    title = "Discovery"
    found = ("provider", "discovery")

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Checks()
        yield Field("A name for this installation", "installation_id")
        yield Field("Node name, as Proxmox shows it", "node")

    def suggest(self, suggestion: Suggestion) -> None:
        """Put the default answers in.

        Args:
            suggestion: The answers.
        """
        self.get_field("installation_id").suggest(suggestion.installation_id)
        self.get_field("node").suggest(suggestion.node)

    def read(self) -> tuple[str, str]:
        """Read the names.

        Returns:
            The installation's, and the node's.

        Raises:
            AnswerError: If one is missing.
        """
        return self.get_field("installation_id").read(str), self.get_field("node").read(str)


class ResourcesStep(Step):
    """Step 3: the memory and the images."""

    step_id = "resources"
    title = "Resources"
    found = ("resources",)

    def __init__(self) -> None:
        """Create the step, whose images are those every installation has."""
        super().__init__()
        self._images = tuple(suggest_answers().templates)

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Checks()
        yield Field("RAM the node's system sees, in GiB (free -g)", "ram_gb")
        yield Field("RAM kept for Proxmox, the gateway and the controller, in GiB", "reserved_gb")
        for image in self._images:
            yield Field(f"VM ID of the {image} template", image)
        yield Field("VM ID of the containment probe's template", "probe")
        yield from self.compose_secrets()

    def suggest(self, suggestion: Suggestion) -> None:
        """Put the default answers in.

        Args:
            suggestion: The answers.
        """
        self.get_field("ram_gb").suggest(suggestion.ram_gb)
        self.get_field("reserved_gb").suggest(suggestion.reserved_gb)
        for image in self._images:
            self.get_field(image).suggest(suggestion.templates[image])
        self.get_field("probe").suggest(suggestion.probe_template)

    def read(self) -> NodeAnswers:
        """Read what the runs may use.

        Returns:
            The answers.

        Raises:
            AnswerError: If one is missing or is not a number.
        """
        return NodeAnswers(
            self.get_field("ram_gb").read(float),
            self.get_field("reserved_gb").read(float),
            {image: self.get_field(image).read(int) for image in self._images},
            self.get_field("probe").read(int),
        )


class NetworkStep(Step):
    """Step 4: the machines no run may ever reach."""

    step_id = "network"
    title = "Network"
    found = ("network",)

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Checks()
        yield Static(
            "Machines no run may ever reach, each with a TCP port it answers on. Nobody can guess "
            "your personal ones: add each of them.",
            classes="hint",
        )
        with Vertical(id="machines"):
            for machine in suggest_answers().machines:
                yield MachineRow(machine.name, machine.port)
        yield Button("Add a machine", id="add", compact=True)

    def suggest(self, suggestion: Suggestion) -> None:
        """Put the addresses that were found in.

        Args:
            suggestion: The answers.
        """
        addresses = {machine.name: machine.address for machine in suggestion.machines}
        for row in self.query(MachineRow):
            row.suggest(addresses.get(row.known_name))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Add an empty row.

        Args:
            event: The button.
        """
        event.stop()
        self.query_one("#machines").mount(MachineRow())

    def read(self) -> tuple[ProtectedMachine, ...]:
        """Read the machines.

        Returns:
            The machines.

        Raises:
            AnswerError: If one is incomplete.
        """
        rows = (row.read() for row in self.query(MachineRow))
        return tuple(machine for machine in rows if machine is not None)


class AccessStep(Step):
    """Step 5: how a student gets in."""

    step_id = "access"
    title = "Access"
    found = ("access",)

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Checks()
        yield Choice("Where do students connect from?", "way", ACCESS_WAYS)
        yield Static(
            "A student's identity is not asked for here: adlab vpn export takes their public key "
            "when a run is ready.",
            classes="hint",
        )


class FirewallStep(Step):
    """Step 6: the gateway that contains the lab."""

    step_id = "firewall"
    title = "Firewall"
    found = ("firewall",)

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Checks()
        yield Choice("What contains the lab?", "mode", FIREWALL_MODES)
        yield Static(
            "This wizard does not touch the gateway. Once it exists, adlab gateway shows its own "
            "plan and applies it.",
            classes="hint",
        )
        yield from self.compose_secrets()


class PlanStep(Step):
    """Step 7: the installation file, then what would be done to the host."""

    step_id = "plan"
    title = "Plan"

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Static(id="document", markup=False)

    def show_file(self, text: str) -> None:
        """Show the file before it is written.

        Args:
            text: Its content.
        """
        self.query_one("#document", Static).update(
            f"This will be the installation file. It is written before the host is compared "
            f"with it.\n\n{text}"
        )

    def show_plan(self, plan: InstallationPlan) -> None:
        """Show what would be done.

        Args:
            plan: The plan.
        """
        self.query_one("#document", Static).update(describe_plan(plan, describe_change))


class ApprovalStep(Step):
    """Step 8: an explicit yes to one plan, and to the license terms of what it builds."""

    step_id = "approval"
    title = "Approval"

    def compose(self) -> ComposeResult:
        """Lay out the step."""
        yield Static(id="summary", markup=False)
        yield Vertical(id="licenses")

    async def ask(self, plan: InstallationPlan) -> None:
        """Ask about a plan.

        Args:
            plan: The plan.
        """
        self.query_one("#summary", Static).update(
            f"Plan {plan.plan_id} makes {len(plan.changes)} changes on {plan.endpoint}.\n"
            "The host is compared again first: if anything changed since, nothing is done. The "
            "wizard closes, and the installation goes on in this terminal; Ctrl+C stops it and "
            "adlab install goes on from there."
        )
        licenses = self.query_one("#licenses")
        await licenses.remove_children()
        for terms in plan.licenses:
            await licenses.mount(
                Static(terms, classes="hint", markup=False),
                Checkbox("I accept these", compact=True),
            )

    def read(self) -> None:
        """Check that every license was accepted.

        Raises:
            AnswerError: If one was not.
        """
        if not all(box.value for box in self.query(Checkbox)):
            msg = "accept the license terms, or go back"
            raise AnswerError(msg)


STEPS: tuple[type[Step], ...] = (
    ProviderStep,
    DiscoveryStep,
    ResourcesStep,
    NetworkStep,
    AccessStep,
    FirewallStep,
    PlanStep,
    ApprovalStep,
)
