"""The steps of a long operation on a run: each has its log, and a failure names the one it hit."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from adlab.engine.logs import PhaseLogs, SecretMask
from adlab.engine.runs import LOGS_DIR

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
    """

    def __init__(
        self, run_dir: Path, secrets: tuple[str, ...], on_step: StepListener | None
    ) -> None:
        self.mask = SecretMask(secrets)
        self.labels: Mapping[str, str] = {}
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
            yield log

    def describe_failure(self, cause: BaseException) -> str:
        """Say, without secrets, which step stopped and why.

        Args:
            cause: What stopped it.

        Returns:
            ``<step>: <reason>``.
        """
        interrupted = isinstance(cause, KeyboardInterrupt)
        return f"{self._current}: {'interrupted' if interrupted else self.mask.apply(str(cause))}"

    @property
    def log_path(self) -> Path:
        """The log of the step that started last."""
        return self._logs.directory / f"{self._current}.log"
