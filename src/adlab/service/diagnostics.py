"""Use case: say what is wrong, fit to leave the controller (``adlab diagnostics``, ADR-0055).

The command line, the bundle of an issue and the assistant get the same answer, which was cleaned
here. What came from outside is evidence, one sanitized line of it. What it means, and what can be
done about it, was written beforehand.
"""

from __future__ import annotations

import os
import re
import secrets
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from adlab.engine.disclosure import hides_family
from adlab.engine.logs import LOG_SUFFIX
from adlab.engine.runs import LOGS_DIR, PRIVATE_DIR, RunRegistry
from adlab.engine.sanitizer import Sanitizer
from adlab.errors import AdlabError, InstallationError, RunError, SchemaError
from adlab.models import Diagnostic, Operation, OperationResult, Verdict
from adlab.networking.opnsense import URL_VARIABLE
from adlab.preflight import BLOCKING
from adlab.preflight.register import REGISTER
from adlab.providers.proxmox import ENDPOINT_VARIABLE
from adlab.service.environment import check_environment
from adlab.service.files import write_private_bytes
from adlab.service.run_secrets import list_secrets
from adlab.service.runs import find_run_status
from adlab.service.scenarios import load_installation
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Iterator

    from adlab.preflight import Check
    from adlab.service.runs import RunStatus
    from adlab.validation.gates import GateResult

HOST_VARIABLES = {ENDPOINT_VARIABLE: "provider", URL_VARIABLE: "gateway"}
KEY_FILE = ".pseudonyms.key"
KEY_BYTES = 32
MAX_SUBJECT = 200
MAX_PER_GATE = 20  # a gate that finds everything wrong has one cause, not a hundred
SECRET_VARIABLE = re.compile(r"TOKEN|PASSW|PASSPHRASE|SECRET|CREDENTIAL|KEY", re.IGNORECASE)
MIN_SECRET = 8  # a variable like KEYTIMEOUT=1 would mask every 1
SEVERITY = (Verdict.PASS, Verdict.WARN, Verdict.UNKNOWN, Verdict.FAIL)


@dataclass(frozen=True)
class Diagnosis:
    """What is known, sanitized.

    Attributes:
        operation: The last operation on the run; ``None`` if there is no run, or no step yet.
        diagnostics: The environment first, then the run's gates and what stopped it.
    """

    operation: Operation | None
    diagnostics: tuple[Diagnostic, ...]


def collect_diagnostics(run_id: str | None = None) -> Diagnosis:
    """Check the environment and describe a run, without changing either.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        What was found. A mode that hides the family hides it here as well: a phase has a number,
        and a gate only its verdict.

    Raises:
        RunError: If the given run is unknown or unusable, or the pseudonyms have no key.
    """
    if run_id is not None:
        RunRegistry(runs_dir()).get(run_id)  # a wrong id is the caller's mistake, and is named
    status, trouble = None, None
    try:
        status = find_run_status(run_id)
    except AdlabError as exc:
        trouble = exc
    sanitizer = _build_sanitizer(status)
    found = [_describe_check(check, sanitizer) for check in check_environment()]
    if trouble is not None:
        # The message may name the family, and nobody can tell now whether the mode hides it.
        found.append(_diagnose(trouble.code, Verdict.UNKNOWN, "adlab status says more"))
    if status is None:
        return Diagnosis(None, tuple(found))
    found += _describe_gates(status, sanitizer)
    found += _describe_stop(status, sanitizer)
    return Diagnosis(_describe_operation(status), tuple(found))


def _diagnose(code: str, verdict: Verdict, evidence: str, subject: str = "") -> Diagnostic:
    entry = REGISTER[code]
    return Diagnostic(
        code=code,
        verdict=verdict,
        subject=subject[:MAX_SUBJECT],
        blocks_release=verdict in BLOCKING,
        evidence=evidence,
        impact=entry.impact,
        remedies=() if verdict is Verdict.PASS else entry.remedies,
    )


def _describe_check(check: Check, sanitizer: Sanitizer) -> Diagnostic:
    evidence, subject = sanitizer.apply(check.detail), sanitizer.apply(check.subject)
    found = _diagnose(check.code, check.verdict, evidence, subject)
    return found.model_copy(update={"blocks_release": check.blocks_release})


def _describe_gates(status: RunStatus, sanitizer: Sanitizer) -> Iterator[Diagnostic]:
    by_gate: dict[str, list[GateResult]] = {}
    for result in status.gates:
        by_gate.setdefault(f"gate.{result.gate.value.lower()}", []).append(result)
    for code, results in by_gate.items():
        if hides_family(status.mode):
            # Which checks there are, and how many, belongs to the family.
            yield _diagnose(code, max((r.verdict for r in results), key=SEVERITY.index), "")
            continue
        wrong = [result for result in results if result.verdict is not Verdict.PASS]
        if not wrong:
            yield _diagnose(code, Verdict.PASS, f"{len(results)} checks passed")
        for result in wrong[:MAX_PER_GATE]:
            evidence, subject = sanitizer.apply(result.evidence), sanitizer.apply(result.id)
            yield _diagnose(code, result.verdict, evidence, subject)
        if len(wrong) > MAX_PER_GATE:
            left = len(wrong) - MAX_PER_GATE
            yield _diagnose(code, Verdict.FAIL, f"{left} more checks did not pass")


def _describe_stop(status: RunStatus, sanitizer: Sanitizer) -> Iterator[Diagnostic]:
    last = status.steps[-1] if status.steps else None
    if last is not None and last.failure:
        code = last.code or AdlabError.code
        yield _diagnose(code, Verdict.FAIL, sanitizer.apply(last.failure), last.name)


def _describe_operation(status: RunStatus) -> Operation | None:
    if not status.steps:
        return None
    last = status.steps[-1]
    if last.ended_at is None:
        result = OperationResult.NOT_ENDED
    else:
        result = OperationResult.FAILED if last.failure else OperationResult.DONE
    is_hidden = hides_family(status.mode)
    return Operation(
        id=status.run_id,
        state=status.state.value,
        phase=last.name,
        result=result,
        error=last.code,
        report="" if is_hidden else f"{status.run_id}/{LOGS_DIR}/{last.name}{LOG_SUFFIX}",
    )


def _build_sanitizer(status: RunStatus | None) -> Sanitizer:
    """Gather what is known by value: the secrets of the operator and of the run, and the names."""
    known = [
        value
        for name, value in os.environ.items()
        if SECRET_VARIABLE.search(name) and len(value) >= MIN_SECRET
    ]
    root = runs_dir()
    if status is not None:
        known += list_secrets(root / status.run_id)  # none while they are sealed
    return Sanitizer(_load_key(root / KEY_FILE), known, _list_aliases())


def _list_aliases() -> dict[str, str]:
    user = Path.home().name
    aliases = {} if user == "root" else {user: "operator"}
    for variable, alias in HOST_VARIABLES.items():
        aliases[_find_host(os.environ.get(variable, ""))] = alias
    try:
        installation = load_installation(installation_path())
    except (InstallationError, SchemaError):
        return aliases  # a check says so; addresses are still found by their shape
    for number, node in enumerate(installation.resources.nodes, start=1):
        aliases[node.name] = f"node-{number}"
    for number, host in enumerate(installation.network.protected, start=1):
        aliases[str(host.address)] = f"protected-{number}"
    for target in installation.deployment.targets:
        aliases[_find_host(target.endpoint)] = "provider"
    return aliases


def _find_host(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""  # its own check says that it is no address


def _load_key(path: Path) -> bytes:
    """Read what the pseudonyms are made with, and draw it the first time."""
    try:
        if not path.exists():
            path.parent.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
            draft = path.with_name(f"{path.name}.{os.getpid()}")
            write_private_bytes(draft, secrets.token_bytes(KEY_BYTES))
            with suppress(FileExistsError):  # another command was faster, and its key counts
                path.hardlink_to(draft)
            draft.unlink()
        return path.read_bytes()
    except OSError as exc:
        msg = f"cannot read or write the key of the pseudonyms, {path}: {exc.strerror}"
        raise RunError(msg) from exc
