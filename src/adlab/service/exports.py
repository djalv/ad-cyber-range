"""Use case: copy what the contract lets outlive a run (``adlab report --export``, ADR-0049)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

from adlab.engine.contract import find_retention_end
from adlab.engine.runs import RunRegistry
from adlab.errors import ReportError, RunError
from adlab.service.files import read_file, write_private
from adlab.service.reports import load_sheet, looks_secret
from adlab.service.scenarios import load_engagement
from adlab.service.vault import AGREEMENT_FILE, FACTS_FILE, REPORT_FILE
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path

EXPORTED = (AGREEMENT_FILE, REPORT_FILE, FACTS_FILE)
MANIFEST_FILE = "export.json"


class ExportManifest(BaseModel):
    """What ``export.json`` says about the files next to it.

    Attributes:
        retained_until: The last day the contract lets anybody keep them.
        files: The SHA-256 digest of each, by name.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    run_id: str
    exported_at: AwareDatetime
    retained_until: date
    files: dict[str, str]


@dataclass(frozen=True)
class Export:
    """Where the files are, and until when they may be kept."""

    directory: Path
    manifest: ExportManifest


def export_evidence(run_id: str, directory: Path, now: datetime | None = None) -> Export:
    """Copy a run's contract, its report and its facts out of the installation.

    Nothing else is copied. The run may be destroyed already.

    Args:
        run_id: The run; its report was accepted.
        directory: Where to; it must not exist yet.
        now: The time of the export; defaults to the clock's.

    Returns:
        Where they are.

    Raises:
        RunError: If the run is unknown or has no report, or the directory cannot be used.
        ReportError: If a file changed since the report was accepted, or looks like it holds a
            secret; nothing was copied.
    """
    registry = RunRegistry(runs_dir())
    record = registry.get(run_id)
    run_dir = registry.root / run_id
    sheet = load_sheet(run_dir)
    texts = {name: read_file(run_dir / name, RunError) for name in EXPORTED}
    digests = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in texts.items()}
    if digests[REPORT_FILE] != sheet.report_sha256:
        msg = f"{run_dir / REPORT_FILE} is not the report that was accepted; hand it in again"
        raise ReportError(msg)
    _require_clean(texts)
    terms = load_engagement(record.scenario)
    manifest = ExportManifest(
        run_id=run_id,
        exported_at=now or datetime.now(UTC),
        retained_until=find_retention_end(terms, sheet.opened_at + terms.window.duration),
        files=digests,
    )
    try:
        directory.mkdir(mode=0o700, parents=True)
    except OSError as exc:
        msg = f"cannot export to {directory}: it must be a directory that does not exist yet"
        raise RunError(msg) from exc
    for name, text in texts.items():
        write_private(directory / name, text)
    write_private(directory / MANIFEST_FILE, manifest.model_dump_json(indent=2) + "\n")
    return Export(directory, manifest)


def _require_clean(texts: dict[str, str]) -> None:
    found = [
        f"{name}, line {number}"
        for name, text in texts.items()
        for number, line in enumerate(text.splitlines(), start=1)
        if looks_secret(line)
    ]
    if found:
        msg = f"nothing was exported: {'; '.join(found)} looks like a hash, a ticket or a key"
        raise ReportError(msg)
