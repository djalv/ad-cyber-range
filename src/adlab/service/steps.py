"""The steps of a long operation on a run: each has its log, and a failure names the one it hit."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from adlab.engine.logs import PhaseLogs, SecretMask
from adlab.engine.runs import LOGS_DIR
from adlab.errors import AdlabError, GateError, find_code

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from pathlib import Path

    from adlab.engine.ports import Log
    from adlab.engine.runs import RunWriter

    StepListener = Callable[[str, str], None]


CONTAINMENT_STEP = "containment"
PROVISIONING_STEP = "provisioning"
BOOTSTRAP_PHASE = "bootstrap"  # before a family's own phases, in every run
GATES_STEP = "gates"
QUARANTINE_STEP = "quarantine"
DESTRUCTION_STEP = "destruction"
REPORT_STEP = "report"
REMEDIATION_STEP = "remediation"
RETEST_STEP = "retest"
# Every run has these; the name of any other step gives the family's theme away.
COMMON_STEPS = frozenset(
    {
        CONTAINMENT_STEP,
        PROVISIONING_STEP,
        BOOTSTRAP_PHASE,
        GATES_STEP,
        QUARANTINE_STEP,
        DESTRUCTION_STEP,
        REPORT_STEP,
        REMEDIATION_STEP,
        RETEST_STEP,
    }
)


class Steps:
    """Runs one operation's steps, and writes down how each went.

    Attributes:
        mask: The secrets that no log, record or message may show.
        labels: What the operator hears instead of a step's name.
        hides_reasons: Whether only the log says why a step failed. A tool's message names hosts and
            roles, which give a hidden family away; a gate's has been cleaned already.
    """

    def __init__(
        self,
        run_dir: Path,
        writer: RunWriter,
        secrets: tuple[str, ...],
        on_step: StepListener | None,
    ) -> None:
        self.mask = SecretMask(secrets)
        self.labels: Mapping[str, str] = {}
        self.hides_reasons = False
        self._run_id = run_dir.name
        self._writer = writer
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
        self._writer.start_step(self._run_id, name)
        with self._logs.open(name) as log:
            try:
                yield log
            except (AdlabError, OSError, KeyboardInterrupt) as exc:
                reason = str(exc) or "interrupted"
                log.write(f"stopped: {reason}")
                self._writer.end_step(self._run_id, self.mask.apply(reason), find_code(exc))
                raise
        self._writer.end_step(self._run_id)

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
