"""The steps of a long operation on a run: each has its log, and a failure names the one it hit."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from adlab.engine.logs import PhaseLogs, SecretMask
from adlab.engine.runs import LOGS_DIR
from adlab.errors import AdlabError, GateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from pathlib import Path

    from adlab.engine.ports import Log

    StepListener = Callable[[str, str], None]


class Steps:
    """Runs one operation's steps.

    Attributes:
        mask: The secrets that no log, record or message may show.
        labels: What the operator hears instead of a step's name.
        hides_reasons: Whether only the log says why a step failed. A tool's message names hosts and
            roles, which give a hidden family away; a gate's has been cleaned already.
    """

    def __init__(
        self, run_dir: Path, secrets: tuple[str, ...], on_step: StepListener | None
    ) -> None:
        self.mask = SecretMask(secrets)
        self.labels: Mapping[str, str] = {}
        self.hides_reasons = False
        self._run_id = run_dir.name
        self._logs = PhaseLogs(run_dir / LOGS_DIR, self.mask)
        self._on_step = on_step
        self._current = ""

    @contextmanager
    def step(self, name: str) -> Iterator[Log]:
        """Announce a step and open its log.

        Args:
            name: The step's name, which also names its log.

        Yields:
            The log.
        """
        self._current = name
        if self._on_step is not None:
            self._on_step(self._run_id, self.labels.get(name, name))
        with self._logs.open(name) as log:
            try:
                yield log
            except (AdlabError, OSError) as exc:
                log.write(f"stopped: {exc}")
                raise

    def describe_failure(self, cause: BaseException) -> str:
        """Say, without secrets, which step stopped and why.

        Args:
            cause: What stopped it.

        Returns:
            ``<step>: <reason>``.
        """
        if isinstance(cause, KeyboardInterrupt):
            reason = "interrupted"
        elif self.hides_reasons and not isinstance(cause, GateError):
            reason = "failed"
        else:
            reason = self.mask.apply(str(cause))
        return f"{self.labels.get(self._current, self._current)}: {reason}"

    @property
    def log_command(self) -> str:
        """What the operator types to read the log of the step that started last."""
        step = "--reveal (it gives the family away)" if self.hides_reasons else self._current
        return f"adlab logs {self._run_id} {step}"
