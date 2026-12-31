"""The parts the wizard's steps are made of."""

from __future__ import annotations

from ipaddress import IPv4Address
from typing import TYPE_CHECKING, TypeVar

from pydantic import SecretStr
from textual.containers import Horizontal, Vertical
from textual.content import Content
from textual.widgets import Input, Label, RadioButton, RadioSet, Static

from adlab.service import ProtectedMachine

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from textual.app import ComposeResult

    from adlab.service import Change, Check, InstallationPlan, Option

T = TypeVar("T")
VERDICT_STYLE = {
    "PASS": "$text-success",
    "WARN": "$text-warning",
    "FAIL": "$text-error",
    "UNKNOWN": "$text-error",
}
EXPECTED: dict[object, str] = {
    int: "a whole number",
    float: "a number",
}


class AnswerError(ValueError):
    """An answer that cannot be used; the message names the question and never quotes the answer."""


class Field(Vertical):
    """A question with one line for the answer."""

    def __init__(self, label: str, name: str, value: str = "", *, is_secret: bool = False) -> None:
        """Create the question.

        Args:
            label: The question.
            name: Its name, and the id of its input.
            value: The default answer.
            is_secret: Whether the answer is hidden.
        """
        super().__init__(name=name, classes="field")
        self._label = label
        self._input = Input(value, id=name, password=is_secret, compact=True)

    def compose(self) -> ComposeResult:
        """Lay out the question above its answer."""
        yield Label(self._label, markup=False)
        yield self._input

    def suggest(self, value: object) -> None:
        """Put a default answer in, unless there is none.

        Args:
            value: The answer.
        """
        if value is not None:
            self._input.value = str(value)

    def clear(self) -> None:
        """Forget the answer."""
        self._input.value = ""

    def read(self, convert: Callable[[str], T]) -> T:
        """Read the answer.

        Args:
            convert: The type it has to be.

        Returns:
            The answer.

        Raises:
            AnswerError: If there is none, or it is of another type.
        """
        text = self._input.value.strip()
        if not text:
            msg = f"{self._label}: an answer is needed"
            raise AnswerError(msg)
        try:
            return convert(text)
        except ValueError:
            msg = f"{self._label}: this has to be {EXPECTED[convert]}"
            raise AnswerError(msg) from None

    def read_secret(self) -> SecretStr:
        """Read a secret, which may be missing.

        Returns:
            The secret, exactly as it was typed, in a wrapper that never prints it.
        """
        return SecretStr(self._input.value)


class Choice(Vertical):
    """A question with fixed answers; one that is not supported is shown and cannot be chosen."""

    def __init__(self, label: str, name: str, options: Sequence[Option]) -> None:
        """Create the question.

        Args:
            label: The question.
            name: The id of its set of buttons.
            options: The answers.
        """
        super().__init__(classes="field")
        self._label = label
        self._id = name
        self._options = options

    def compose(self) -> ComposeResult:
        """Lay out one button for each answer."""
        yield Label(self._label, markup=False)
        first = next(option for option in self._options if option.is_supported)
        with RadioSet(id=self._id, compact=True):
            for option in self._options:
                status = "supported" if option.is_supported else "not supported"
                yield RadioButton(
                    Content(f"{option.label} ({status}: {option.note})"),
                    value=option is first,
                    disabled=not option.is_supported,
                )

    @property
    def value(self) -> str:
        """The name of the chosen answer."""
        return self._options[self.query_one(RadioSet).pressed_index].name


class Checks(Static):
    """What was found, one line for each check, and what to do about the bad ones."""

    def show(self, checks: Iterable[Check]) -> None:
        """Replace what is shown.

        Args:
            checks: The checks.
        """
        self.update(describe_checks(checks))


class MachineRow(Horizontal):
    """A machine no run may reach: its name, its address and a port it answers on."""

    def __init__(
        self, name: str = "", port: int | None = None, address: IPv4Address | None = None
    ) -> None:
        """Create the row.

        Args:
            name: The machine's name; the operator writes it if empty.
            port: A TCP port it answers on.
            address: Its address, if it is known.
        """
        super().__init__(classes="machine")
        self._known_name = name
        self._inputs = tuple(
            Input("" if value is None else str(value), placeholder=hint, compact=True, classes=hint)
            for hint, value in (("name", name), ("address", address), ("port", port))
        )
        self._inputs[0].disabled = bool(name)

    def compose(self) -> ComposeResult:
        """Lay out the three values side by side."""
        yield from self._inputs

    def suggest(self, address: IPv4Address | None) -> None:
        """Put the address in, if it was found.

        Args:
            address: The address.
        """
        if address is not None:
            self._inputs[1].value = str(address)

    @property
    def known_name(self) -> str:
        """The name of a machine every installation has; empty for one the operator added."""
        return self._known_name

    def read(self) -> ProtectedMachine | None:
        """Read the machine.

        Returns:
            The machine; ``None`` for an added row that was left empty.

        Raises:
            AnswerError: If a value is missing or wrong.
        """
        name, address, port = (item.value.strip() for item in self._inputs)
        if not self._known_name and not (name or address or port):
            return None
        try:
            machine = ProtectedMachine(name, IPv4Address(address), int(port))
        except ValueError:
            machine = None
        if machine is None or not name:
            msg = f"{name or 'a machine you added'}: it needs a name, an IPv4 address and a port"
            raise AnswerError(msg)
        return machine


def describe_checks(checks: Iterable[Check]) -> Content:
    """Describe checks, with what to do about the ones that did not pass.

    Args:
        checks: The checks.

    Returns:
        One paragraph for each.
    """
    return Content("\n").join(
        Content.assemble(
            (f"{check.verdict.value:8}", VERDICT_STYLE[check.verdict.value]),
            f"{check.name}: {check.detail}",
            (f"\n        -> {check.fix}" if check.fix else "", "dim"),
        )
        for check in checks
    )


def describe_plan(plan: InstallationPlan, describe: Callable[[Change], Iterable[str]]) -> Content:
    """Describe a plan as the command line does.

    Args:
        plan: The plan.
        describe: Says what a change means.

    Returns:
        The checks that did not pass, the changes, the notes, and what blocks it.
    """
    parts = [Content.assemble((plan.installation_id, "bold"), f" on {plan.endpoint}")]
    failed = [check for check in plan.checks if check.verdict.value != "PASS"]
    if failed:
        parts.append(describe_checks(failed))
    for change in plan.changes:
        parts.append(
            Content(f"{change.action.value:9}{change.wanted.kind.value:10}{change.wanted.name}")
        )
        parts += [Content.assemble((f"{'':19}{line}", "dim")) for line in describe(change)]
    parts += [Content.assemble(("note: ", "$text-warning"), note) for note in plan.notes]
    parts += [Content.assemble(("blocked: ", "$text-error"), text) for text in plan.blockers]
    count = len(plan.changes)
    parts.append(Content(f"Plan {plan.plan_id}: {count} changes" if count else "nothing to change"))
    return Content("\n").join(parts)
