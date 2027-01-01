"""Use case: present a report to a model that plays the client (``adlab debrief``, ADR-0051).

It is practice, and nothing is judged. It exists when a review does, with the same model.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from adlab.errors import ReviewError
from adlab.scoring.debrief import (
    CLIENT_INSTRUCTIONS,
    DEBRIEF_MINUTES,
    MAX_MESSAGE,
    REPLY_SCHEMA,
    Meeting,
    Speaker,
    Turn,
    describe_meeting,
    parse_reply,
    write_transcript,
)
from adlab.service.files import write_private
from adlab.service.reviews import build_reviewer, load_finished_report
from adlab.service.vault import DEBRIEF_FILE
from adlab.validation.gates import keep_one_line

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from adlab.engine.ports import Reviewer
    from adlab.service.reviews import FinishedReport


def _read_clock() -> datetime:
    return datetime.now(UTC)


class Debrief:
    """A conversation about one report, from the client's greeting to the goodbye."""

    def __init__(
        self, finished: FinishedReport, reviewer: Reviewer, clock: Callable[[], datetime]
    ) -> None:
        self._finished = finished
        self._meeting = Meeting(finished.contract, finished.report, finished.sheet.facts)
        self._reviewer = reviewer
        self._clock = clock
        self._started_at: datetime | None = None
        self._waited = timedelta()  # for the model; a slow one does not take the student's time
        self._turns: tuple[Turn, ...] = ()
        self._models: dict[str, None] = {}  # in order; another one may step in
        self._is_over = False
        self._transcript: Path | None = None

    @property
    def recipient(self) -> str:
        """Who outside the installation will get what is said; empty if nobody will."""
        return self._reviewer.recipient

    @property
    def is_over(self) -> bool:
        """Whether the client said goodbye, or the time is up."""
        return self._is_over

    @property
    def minutes_left(self) -> int:
        """How much of the time is left; waiting for the model takes none of it."""
        return max(0, DEBRIEF_MINUTES - self._count_minutes())

    @property
    def transcript(self) -> Path | None:
        """Where it was written down; ``None`` until the student got an answer."""
        return self._transcript

    def open(self) -> str:
        """Let the client greet the student. The time starts now.

        Returns:
            What the client says.

        Raises:
            ProviderError: If the model cannot be reached or did not finish.
            ReviewError: If its answer leaves the format.
        """
        says = self._hear(())
        self._started_at, self._waited = self._clock(), timedelta()
        return says

    def answer(self, message: str) -> str:
        """Say something to the client. After an error, nothing of it was said.

        Args:
            message: What the student says.

        Returns:
            What the client answers.

        Raises:
            ProviderError: If the model cannot be reached or did not finish.
            ReviewError: If the message is too long, or the answer leaves the format.
        """
        if len(message) > MAX_MESSAGE:
            msg = f"that is more than {MAX_MESSAGE} characters; a client would have interrupted you"
            raise ReviewError(msg)
        text = keep_one_line(message, MAX_MESSAGE)
        says = self._hear((Turn(Speaker.STUDENT, self._count_minutes(), text),))
        path = self._finished.run_dir / DEBRIEF_FILE
        write_private(path, write_transcript(self._describe(), self._turns))
        self._transcript = path
        return says

    def _hear(self, said: tuple[Turn, ...]) -> str:
        turns, minutes_left = self._turns + said, self.minutes_left
        material = describe_meeting(self._meeting, turns, minutes_left)
        asked_at = self._clock()
        try:
            answer = self._reviewer.ask(CLIENT_INSTRUCTIONS, material, REPLY_SCHEMA)
        finally:
            self._waited += self._clock() - asked_at
        reply = parse_reply(answer.text)
        self._models[answer.model] = None
        self._turns = (*turns, Turn(Speaker.CLIENT, self._count_minutes(), reply.says))
        self._is_over = reply.ends or minutes_left == 0
        return reply.says

    def _count_minutes(self) -> int:
        if self._started_at is None:
            return 0
        return (self._clock() - self._started_at - self._waited) // timedelta(minutes=1)

    def _describe(self) -> dict[str, str]:
        return {
            "Run": self._finished.run_dir.name,
            "Report (SHA-256)": self._finished.sheet.report_sha256,
            "Started": f"{self._started_at:%Y-%m-%d %H:%M %Z}",
            "The client was played by": ", ".join(self._models),
            "Sent outside the installation to": self.recipient or "nobody",
        }


def prepare_debrief(
    run_id: str, reviewer: Reviewer | None = None, clock: Callable[[], datetime] = _read_clock
) -> Debrief:
    """Put together what the client knows, and send nothing.

    Args:
        run_id: The run; its engagement is over and it has a report.
        reviewer: The model; the one of the installation file if ``None``.
        clock: Tells the time.

    Returns:
        The debrief, not started yet.

    Raises:
        RunError: If the run is unknown, is in another state or has no report.
        ReportError: If the report changed since it was accepted.
        ReviewError: If the installation has no reviewer.
        ProviderError: If the reviewer cannot be used.
    """
    return Debrief(load_finished_report(run_id), reviewer or build_reviewer(), clock)
