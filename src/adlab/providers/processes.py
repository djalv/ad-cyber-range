"""Runs a tool that works for minutes or hours: what it says is told as it says it.

Interrupting it halfway would leave VMs nobody knows about, so it is asked to stop and waited for.
"""

from __future__ import annotations

import signal
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import IO, TYPE_CHECKING

from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence


def run_long(
    command: Sequence[str],
    environment: Mapping[str, str],
    on_line: Callable[[str], None],
    timeout_seconds: float,
    directory: Path | None = None,
) -> int:
    """Run a command to its end, handing out each line of its output.

    Args:
        command: The program and its arguments; no shell is involved.
        environment: Its whole environment.
        on_line: Called with each line, without its line break.
        timeout_seconds: When to ask it to stop.
        directory: Where to run it; here if ``None``.

    Returns:
        Its exit code.

    Raises:
        ProviderError: If it had to be stopped, once it has cleaned up after itself.
    """
    with subprocess.Popen(  # noqa: S603  # fixed arguments, no shell
        command,
        env=environment,
        cwd=directory,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        # Ctrl+C reaches the whole terminal group; a second signal would make these tools quit
        # without cleaning up, so only _stopping sends one.
        start_new_session=True,
        umask=0o077,  # what they write may hold passwords
    ) as process:
        with _stopping(process, on_line, timeout_seconds) as output:
            for line in output:
                on_line(line.rstrip("\n"))
        return process.wait()


@contextmanager
def _stopping(
    process: subprocess.Popen[str], on_line: Callable[[str], None], timeout_seconds: float
) -> Iterator[IO[str]]:
    """Hand out a process's output; when interrupted or late, let it clean up and stop."""
    if process.stdout is None:
        msg = "the process has no output pipe"
        raise ProviderError(msg)
    timer = threading.Timer(timeout_seconds, process.send_signal, [signal.SIGINT])
    timer.start()
    try:
        yield process.stdout
        timed_out = timer.finished.is_set()
    except KeyboardInterrupt:
        process.send_signal(signal.SIGINT)
        for line in process.stdout:
            on_line(line.rstrip("\n"))
        raise
    finally:
        timer.cancel()
    if timed_out:
        name = Path(str(process.args[0])).name  # type: ignore[index]  # always a list here
        msg = f"{name} took longer than {timeout_seconds / 60:g} min and was stopped"
        raise ProviderError(msg)
