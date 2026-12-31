"""The end of an engagement, kept by the controller's systemd (ADR-0045).

The timer is a file and not a transient unit, so that it survives a restart. If the controller was
off when the window closed, systemd rings it as soon as the machine is back.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from adlab.errors import ProviderError
from adlab.settings import REPO_ROOT, runs_dir

if TYPE_CHECKING:
    from datetime import datetime

COMMAND = "systemctl"
TIMEOUT_SECONDS = 60
UNITS = Path("/etc/systemd/system")

TIMER = """\
# Made by adlab: the engagement of {run_id} ends here, also if nobody types `adlab finish`.
[Unit]
Description=End of the engagement of {run_id}

[Timer]
OnCalendar={at:%Y-%m-%d %H:%M:%S} UTC
AccuracySec=1s
Persistent=true

[Install]
WantedBy=timers.target
"""
# The gateway may start after the controller, and another operation may hold the lock: try again.
# The credentials come from the secret store when it runs; none is in this file.
SERVICE = """\
# Made by adlab: see {name}.timer.
[Unit]
Description=Finish the engagement of {run_id}
After=network-online.target
StartLimitIntervalSec=0

[Service]
Type=oneshot
User=root
WorkingDirectory={checkout}
Environment="ADLAB_RUNS_DIR={runs}"
ExecStart=/bin/bash -c 'set -a; . ./.env; set +a; eval "$$(adlab-secrets env)"; exec "$$@"' \
adlab-finish {adlab} finish {run_id}
Restart=on-failure
RestartSec=60
TimeoutStartSec=300
"""


class SystemdAlarm:
    """Runs ``adlab finish`` when an engagement's window closes."""

    def __init__(self, units: Path = UNITS) -> None:
        self._units = units

    def set(self, run_id: str, at: datetime) -> None:
        """Set, or move, the end of a run's engagement.

        Args:
            run_id: The run.
            at: When it ends, in UTC.

        Raises:
            ProviderError: If nothing would end it; no unit is left.
        """
        name = _name_unit(run_id)
        service = SERVICE.format(
            name=name,
            run_id=run_id,
            checkout=REPO_ROOT,
            runs=runs_dir(),
            adlab=Path(sys.prefix) / "bin/adlab",
        )
        try:
            self._service(name).write_text(service, encoding="utf-8")
            self._timer(name).write_text(TIMER.format(run_id=run_id, at=at), encoding="utf-8")
            _run("daemon-reload")
            _run("enable", "--quiet", f"{name}.timer")
            _run("restart", f"{name}.timer")  # one that is waiting already gets the new time
        except OSError as exc:
            msg = f"cannot write the timer that ends the engagement: {exc}"
            raise ProviderError(msg) from exc
        except ProviderError:
            self._delete(name)
            raise

    def cancel(self, run_id: str) -> None:
        """Forget the end of a run's engagement, if it has one.

        Args:
            run_id: The run.

        Raises:
            ProviderError: If the timer cannot be removed.
        """
        name = _name_unit(run_id)
        if not self._timer(name).exists():
            return
        _run("disable", "--quiet", "--now", f"{name}.timer")
        _run("clean", "--what=state", f"{name}.timer")  # when it last rang, which systemd keeps
        self._delete(name)
        _run("daemon-reload")

    def _service(self, name: str) -> Path:
        return self._units / f"{name}.service"

    def _timer(self, name: str) -> Path:
        return self._units / f"{name}.timer"

    def _delete(self, name: str) -> None:
        for path in (self._timer(name), self._service(name)):
            path.unlink(missing_ok=True)


def _name_unit(run_id: str) -> str:
    return f"adlab-finish-{run_id}"


def _run(*arguments: str) -> None:
    try:
        result = subprocess.run(  # noqa: S603  # fixed arguments and a checked run id, no shell
            [COMMAND, *arguments],
            capture_output=True,
            text=True,
            check=False,
            timeout=TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        msg = f"cannot run {COMMAND} {arguments[0]}: {exc}"
        raise ProviderError(msg) from exc
    if result.returncode:
        msg = f"{COMMAND} {' '.join(arguments)} failed: {result.stderr.strip()}"
        raise ProviderError(msg)
