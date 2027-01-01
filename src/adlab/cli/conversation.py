"""The debrief in a terminal: the client speaks, and the student answers in one or more lines."""

from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape

from adlab.cli.output import console, display_path, errors
from adlab.errors import AdlabError

if TYPE_CHECKING:
    from adlab.service import Debrief


def hold_debrief(debrief: Debrief) -> None:
    """Take a debrief from the client's greeting to its end.

    Args:
        debrief: The debrief, not started yet.

    Raises:
        AdlabError: If the client cannot open it. A later failure is shown, and the student may say
            the same again.
    """
    _print_client(debrief.open(), debrief.minutes_left)
    while not debrief.is_over and (message := _read_message()):
        try:
            says = debrief.answer(message)
        except AdlabError as exc:
            errors.print(
                f"[red]error:[/] {escape(str(exc))}. The client did not hear that: say it again, "
                "or leave with an empty line.",
                soft_wrap=True,
            )
        else:
            _print_client(says, debrief.minutes_left)
    if debrief.transcript:
        path = escape(display_path(debrief.transcript))
        console.print(f"What was said is in {path}", soft_wrap=True)
    else:
        console.print("The client heard nothing from you, so nothing was written down.")


def _print_client(says: str, minutes_left: int) -> None:
    console.print(
        f"\n[bold]Client[/] [dim]({minutes_left} min left)[/] {escape(says)}\n", soft_wrap=True
    )


def _read_message() -> str:
    """Read lines until an empty one; the message is empty if the first one is."""
    lines: list[str] = []
    try:
        while line := input("> ").strip():
            lines.append(line)
    except EOFError:
        console.print()
    return "\n".join(lines)
