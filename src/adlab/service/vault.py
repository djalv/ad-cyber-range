"""A run's confidential files: encrypted at rest, readable only while an operation uses them.

The state, the definition, the inventory and the passwords become one encrypted archive when an
operation ends. At any moment either the archive or the files are the truth, never both: opening
deletes the archive once every file is in place, and closing deletes the files once the archive is.
So whatever interrupts an operation, the next one finds what was written last (ADR-0044).
"""

from __future__ import annotations

import io
import shutil
import tarfile
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from adlab.engine.runs import EVENTS_FILE, LOGS_DIR, PRIVATE_DIR, RECORD_FILE, TEMPORARY_SUFFIX
from adlab.errors import AdlabError, ProviderError
from adlab.service.files import write_private_bytes
from adlab.service.gates import GATES_FILE
from adlab.service.instructor import INSTRUCTOR_FILE

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from adlab.engine.ports import Sealer

SEALED_FILE = "confidential.age"
AGREEMENT_FILE = "engagement.md"  # the run's contract, as the student got it
REPORT_FILE = "report.md"  # the student's report, once it was accepted
FACTS_FILE = "facts.json"  # what the run says about it
REVIEW_FILE = "review.json"  # what the reviewer says about it
DEBRIEF_FILE = "debrief.md"  # what the student and the simulated client said
PROVIDER_DATA = ".terraform"  # programs and the path of the state, nothing about the run
# What anybody who can read the directory may read, and what stays of a destroyed run. Whatever
# else an operation or a role leaves there is confidential until somebody adds it here.
RETAINED = frozenset(
    {
        RECORD_FILE,
        EVENTS_FILE,
        GATES_FILE,
        LOGS_DIR,
        AGREEMENT_FILE,
        INSTRUCTOR_FILE,
        REPORT_FILE,
        FACTS_FILE,
        REVIEW_FILE,
        DEBRIEF_FILE,
    }
)
PROBE = b"adlab"


class RunVault:
    """Seals and opens the confidential files of the runs."""

    def __init__(self, sealer: Sealer) -> None:
        self._sealer = sealer

    def require_key(self) -> None:
        """Check that what is sealed can be opened, before a run has anything to seal.

        Raises:
            ProviderError: If it cannot.
        """
        self._seal(PROBE)

    @contextmanager
    def opened(self, run_dir: Path) -> Iterator[None]:
        """Make a run's files readable for one operation.

        Args:
            run_dir: The run's directory; the caller holds the installation lock.

        Raises:
            ProviderError: If they cannot be opened, or be sealed again.
        """
        self._open(run_dir)
        try:
            yield
        except BaseException as exc:
            try:
                self.close(run_dir)
            except (AdlabError, OSError) as left:
                exc.add_note(f"the run's confidential files are still readable: {left}")
            raise
        self.close(run_dir)

    def close(self, run_dir: Path) -> None:
        """Seal what is readable, and delete it once the sealed copy was read back.

        Args:
            run_dir: The run's directory.

        Raises:
            ProviderError: If it cannot be sealed; then nothing was deleted.
        """
        paths = _list_confidential(run_dir)
        if not paths:
            return
        try:
            files = {path.relative_to(run_dir).as_posix(): path.read_bytes() for path in paths}
            self._write(run_dir, files)
            _delete_confidential(run_dir)
        except OSError as exc:
            msg = f"cannot seal the files of {run_dir}: {exc}"
            raise ProviderError(msg) from exc

    def _write(self, run_dir: Path, files: Mapping[str, bytes]) -> None:
        sealed = self._seal(_pack(files))
        draft = run_dir / (SEALED_FILE + TEMPORARY_SUFFIX)
        write_private_bytes(draft, sealed)
        draft.replace(run_dir / SEALED_FILE)

    def _seal(self, content: bytes) -> bytes:
        sealed = self._sealer.seal(content)
        if self._sealer.unseal(sealed) != content:
            msg = "the sealed copy does not open to what was sealed"
            raise ProviderError(msg)
        return sealed

    def _open(self, run_dir: Path) -> None:
        path = run_dir / SEALED_FILE
        if not path.exists():
            return  # a new run, or one whose operation was interrupted
        try:
            files = _unpack(self._sealer.unseal(path.read_bytes()))
            for name, content in files.items():
                target = run_dir / name
                target.parent.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
                write_private_bytes(target, content)
            path.unlink()
        except OSError as exc:
            msg = f"cannot open the files of {run_dir}: {exc}"
            raise ProviderError(msg) from exc


def discard_confidential(run_dir: Path) -> None:
    """Delete everything of a destroyed run but its record and the evidence.

    Args:
        run_dir: The run's directory.

    Raises:
        ProviderError: If something cannot be deleted.
    """
    try:
        _delete_confidential(run_dir)
        (run_dir / SEALED_FILE).unlink(missing_ok=True)
        if (run_dir / PROVIDER_DATA).exists():
            shutil.rmtree(run_dir / PROVIDER_DATA)
    except OSError as exc:
        msg = f"cannot delete the confidential files of {run_dir}: {exc}"
        raise ProviderError(msg) from exc


def list_readable_runs(root: Path) -> tuple[str, ...]:
    """List the runs whose confidential files can be read now.

    Args:
        root: The directory that holds the runs.

    Returns:
        Their names: an operation is using them, or was interrupted.
    """
    return tuple(
        path.name for path in sorted(root.glob("*/")) if path.is_dir() and _list_confidential(path)
    )


def _list_confidential(run_dir: Path) -> list[Path]:
    kept = {*RETAINED, SEALED_FILE, SEALED_FILE + TEMPORARY_SUFFIX, RECORD_FILE + TEMPORARY_SUFFIX}
    found = []
    for path in sorted(run_dir.rglob("*")):
        parts = path.relative_to(run_dir).parts
        if parts[0] not in kept and PROVIDER_DATA not in parts and path.is_file():
            found.append(path)
    return found


def _delete_confidential(run_dir: Path) -> None:
    directories = {
        run_dir / path.relative_to(run_dir).parts[0]
        for path in _list_confidential(run_dir)
        if path.parent != run_dir
    }
    for path in _list_confidential(run_dir):
        path.unlink()
    for directory in directories:
        shutil.rmtree(directory)


def _pack(files: Mapping[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def _unpack(content: bytes) -> dict[str, bytes]:
    """Read an archive; whoever knows the public key could have made it, so no name is trusted."""
    files = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:") as archive:
            for member in archive:
                data = archive.extractfile(member)
                if data is None or not _is_confidential_name(member.name):
                    msg = f"{member.name!r} does not belong in a run's sealed files"
                    raise ProviderError(msg)
                files[member.name] = data.read()
    except tarfile.TarError as exc:
        msg = f"the sealed files of a run cannot be read: {exc}"
        raise ProviderError(msg) from exc
    return files


def _is_confidential_name(name: str) -> bool:
    path = PurePosixPath(name)
    return not path.is_absolute() and ".." not in path.parts and path.parts[0] not in RETAINED
