"""Use case: take a student's report and compare it with the run (``adlab report``, ADR-0046).

The report is untrusted. It is read once, against a closed schema, and nothing of it reaches the
lab, a command or a template: the run is asked the same questions whatever the report says.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal, TypeVar

import yaml
from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from adlab.engine.disclosure import hides_family
from adlab.engine.logs import SecretMask
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import AdlabError, ReportError, RunError
from adlab.models import Report
from adlab.preflight import Verdict
from adlab.scoring.facts import Fact, Observations, judge_report
from adlab.service.access import admin_path
from adlab.service.backends import build_backend
from adlab.service.definitions import load_definition
from adlab.service.engagements import find_report_due
from adlab.service.files import read_file, write_private
from adlab.service.gates import name_gate_playbook
from adlab.service.identities import list_stations
from adlab.service.instructor import read_answers
from adlab.service.journal import require_settled_platform
from adlab.service.run_secrets import list_secrets
from adlab.service.scenarios import load_engagement
from adlab.service.steps import REPORT_STEP, Steps
from adlab.service.vault import FACTS_FILE, REPORT_FILE, RunVault
from adlab.settings import runs_dir
from adlab.validation.curriculum import check_scenario
from adlab.validation.gates import Gate

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from pydantic_core import ErrorDetails

    from adlab.engine.ports import Log
    from adlab.engine.runs import RunRecord
    from adlab.service.backends import Backend
    from adlab.service.steps import StepListener

T = TypeVar("T")

KIB = 1024
MAX_REPORT_BYTES = 256 * KIB
FENCE = "---\n"
# A private key, a Kerberos ticket or an NT hash. The run's own passwords are looked for by value,
# so that a report may still talk about passwords.
SECRET_SHAPES = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY"
    r"|\$krb5"
    r"|(?-i:\bdo[G-L][A-Za-z0-9+/]{40})"  # a ticket file (KRB-CRED) in base64
    r"|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])",
    re.IGNORECASE,
)
# A Kerberos key is as long as a file's SHA-256, which a report may cite: only its label tells.
KEY_LABEL = re.compile(r"aes[-_ ]?(?:128|256)", re.IGNORECASE)
KEY_DIGITS = re.compile(r"[0-9a-f]{32}", re.IGNORECASE)
UNKNOWN_KEYS = frozenset({"extra_forbidden", "invalid_key"})  # errors whose place ends in the key


class Retest(BaseModel):
    """What the run says about the fix its student applied.

    Attributes:
        opened_at: When the student came back to apply it.
        is_account_deleted: Whether their administrative account is gone. If not, it is of no use:
            the access is closed, and the account expires by itself.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    opened_at: AwareDatetime
    retested_at: AwareDatetime
    is_account_deleted: bool
    facts: tuple[Fact, ...]

    @property
    def has_passed(self) -> bool:
        """Whether the exposure is gone and everything the company uses still works."""
        return all(fact.verdict is Verdict.PASS for fact in self.facts)


class FactSheet(BaseModel):
    """What ``facts.json`` holds: what the run says about the last report it was compared with.

    Attributes:
        report_sha256: Digest of the report, to tell which one it was.
        minutes_allowed: How long the engagement could last.
        retest: What the last retest said; ``None`` if there was none.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    run_id: str
    report_sha256: str
    collected_at: AwareDatetime
    opened_at: AwareDatetime
    closed_at: AwareDatetime
    minutes_allowed: int
    facts: tuple[Fact, ...]
    retest: Retest | None = None


def submit_report(
    run_id: str,
    path: Path,
    backend: Backend | None = None,
    on_step: StepListener | None = None,
    now: datetime | None = None,
) -> FactSheet:
    """Accept a student's report, compare it with the run and keep both.

    It may be done again: the last report counts. In a mode with a deadline for it, the first one
    does, and only that same one is compared again.

    Args:
        run_id: The run; its engagement is over and its machines are still there.
        path: The report, made from ``docs/templates/report.md``.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the step's name when it starts.
        now: The time the report is handed in at; defaults to the clock's.

    Returns:
        What the run says about it. What nobody could tell is UNKNOWN.

    Raises:
        RunError: If the run is in another state, or nobody was let into it.
        ReportError: If the report is refused or late; the lab was not asked anything.
        ProviderError: If the controller could not be shut out of the lab again.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        engagement = _describe_engagement(record)
        text = _read_text(path)
        digest = hashlib.sha256(text.encode()).hexdigest()
        run_dir = registry.root / run_id
        _require_in_time(record, run_dir, digest, now or datetime.now(UTC))
        report = parse_report(text)
        _require_answers(report, record)
        require_settled_platform()
        backend = backend or build_backend()
        with RunVault(backend.sealer).opened(run_dir):
            secrets = list_secrets(run_dir)
            _require_sanitized(text, secrets)
            steps = Steps(run_dir, writer, (*backend.secrets, *secrets), on_step)
            steps.hides_reasons = hides_family(record.mode)
            with steps.step(REPORT_STEP) as log:
                seen = _observe(engagement, run_dir, backend, log)
        sheet = FactSheet(
            run_id=run_id,
            report_sha256=digest,
            collected_at=datetime.now(UTC),
            opened_at=seen.opened_at,
            closed_at=seen.closed_at,
            minutes_allowed=load_engagement(record.scenario).window.duration_minutes,
            facts=judge_report(report, seen),
        )
        write_private(run_dir / REPORT_FILE, text)
        write_private(run_dir / FACTS_FILE, sheet.model_dump_json(indent=2) + "\n")
        return sheet


def load_sheet(run_dir: Path) -> FactSheet:
    """Read what a run said about its report.

    Args:
        run_dir: The run's directory.

    Returns:
        The facts.

    Raises:
        RunError: If no report was accepted, or the file cannot be used.
    """
    path = run_dir / FACTS_FILE
    try:
        return FactSheet.model_validate_json(path.read_bytes())
    except FileNotFoundError as exc:
        msg = f"run '{run_dir.name}' has no report yet; hand it in with: adlab report"
        raise RunError(msg) from exc
    except (OSError, ValidationError) as exc:
        msg = f"cannot read the run's facts, {path}"
        raise RunError(msg) from exc


def load_accepted(run_dir: Path) -> tuple[str, FactSheet]:
    """Read the report a run's facts are about.

    Args:
        run_dir: The run's directory.

    Returns:
        The report's text and the facts.

    Raises:
        RunError: If no report was accepted, or a file cannot be read.
        ReportError: If the report changed since it was accepted.
    """
    sheet = load_sheet(run_dir)
    path = run_dir / REPORT_FILE
    text = read_file(path, RunError)
    if hashlib.sha256(text.encode()).hexdigest() != sheet.report_sha256:
        msg = f"{path} is not the report that was accepted; hand it in again"
        raise ReportError(msg)
    return text, sheet


@dataclass(frozen=True)
class _Ended:
    """An engagement that is over: its run, and when the student could be in."""

    record: RunRecord
    opened_at: datetime
    closed_at: datetime


def _describe_engagement(record: RunRecord) -> _Ended:
    if record.state is not RunState.FINISHED:
        msg = (
            f"run '{record.run_id}' is {record.state.value}; a report is taken when the engagement "
            "is over (adlab finish), before the fix or the end of the run"
        )
        raise RunError(msg)
    if record.activated_at is None:
        msg = f"nobody was let into run '{record.run_id}': there is no engagement to report"
        raise RunError(msg)
    return _Ended(record, record.activated_at, record.history[-1].at)


def _require_in_time(record: RunRecord, run_dir: Path, digest: str, now: datetime) -> None:
    """Refuse what the mode's deadline refuses: a late report, and a second one."""
    due = find_report_due(record)
    if due is None:
        return
    if (run_dir / FACTS_FILE).exists():
        if load_sheet(run_dir).report_sha256 != digest:
            msg = "the first report counts in this mode, and there is one already"
            raise ReportError(msg)
    elif now > due:
        msg = f"the report was due by {due:%Y-%m-%d %H:%M} UTC, and nothing is extended"
        raise ReportError(msg)


def _observe(engagement: _Ended, run_dir: Path, backend: Backend, log: Log) -> Observations:
    """Ask the run about its engagement; what one part cannot tell, the others still do."""
    record = engagement.record
    window = (engagement.opened_at, engagement.closed_at)
    configurator, gateway = backend.configurator, backend.gateway
    playbook, variables = name_gate_playbook(record.scenario), {"adlab_variant": record.variant}
    documents = read_answers(run_dir, backend.instructor).artifact_ids
    with admin_path(gateway):
        activity = ask(log, lambda: configurator.collect_activity(run_dir, *window, log))
        answers = ask(log, lambda: configurator.collect_answers(playbook, run_dir, variables, log))
    blocked = ask(log, lambda: gateway.list_blocked(*window))
    services = check_scenario(answers) if answers else ()
    return Observations(
        scope=load_definition(run_dir).scope,
        documents=documents,
        opened_at=engagement.opened_at,
        closed_at=engagement.closed_at,
        window=load_engagement(record.scenario).window.duration,
        activity=activity,
        blocked=blocked,
        services=tuple(result for result in services if result.gate is Gate.G4),
        look_alikes=answers.look_alikes if answers else None,
        stations=list_stations(run_dir),
    )


def ask(log: Log, question: Callable[[], T]) -> T | None:
    """Ask a run something, and go on without the answer if there is none.

    Args:
        log: Where the reason goes.
        question: What to call.

    Returns:
        The answer; ``None`` if nobody could tell.
    """
    try:
        return question()
    except (AdlabError, OSError) as exc:
        log.write(f"no answer: {exc}")
        return None


# ── the report ──────────────────────────────────────────────────────────────────────────


def _read_text(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_REPORT_BYTES:
            msg = f"{path} is longer than {MAX_REPORT_BYTES // KIB} KiB"
            raise ReportError(msg)
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"cannot read the report, {path}"
        raise ReportError(msg) from exc


def parse_report(text: str) -> Report:
    """Read a report's front matter, which is all that a program ever reads from one.

    Args:
        text: The whole report.

    Returns:
        The front matter.

    Raises:
        ReportError: If it does not follow the template. The error does not quote it.
    """
    header, end, _ = text.removeprefix(FENCE).partition(f"\n{FENCE}")
    if not text.startswith(FENCE) or not end:
        msg = "the report has no front matter between two lines of ---; start from the template"
        raise ReportError(msg)
    try:
        # A few aliases of aliases become millions of values when somebody walks through them.
        if any(isinstance(token, yaml.AliasToken) for token in yaml.scan(header)):
            msg = "the report's front matter uses a YAML alias; write the value out"
            raise ReportError(msg)
        return Report.model_validate(yaml.safe_load(header))
    except (yaml.YAMLError, RecursionError) as exc:
        # The parser's own message quotes the line it stopped at.
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 2})" if mark else ""
        msg = f"the report's front matter is not valid YAML{where}"
        raise ReportError(msg) from exc
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_context=False, include_input=False)
        problems = "\n".join(map(_describe_error, errors))
        msg = f"the report does not follow its template:\n{problems}"
        raise ReportError(msg) from exc


def _describe_error(error: ErrorDetails) -> str:
    """Say where a report breaks its template, in the template's words and never in the report's."""
    place, message = error["loc"], error["msg"]
    if error["type"] in UNKNOWN_KEYS:
        place, message = place[:-1], "a field the template does not have"
    return f"  {'.'.join(map(str, place)) or 'report'}: {message}"


def _require_answers(report: Report, record: RunRecord) -> None:
    if report.run_id != record.run_id:
        msg = f"the report is about another run, not '{record.run_id}'"
        raise ReportError(msg)
    terms = load_engagement(record.scenario)
    hidden = terms.blind if hides_family(record.mode) else None
    asked = {question.id for question in (hidden or terms).questions}
    answered = {answer.question for answer in report.answers}
    problems = [f"{question} has no answer" for question in sorted(asked - answered)]
    problems += [f"the client did not ask {question}" for question in sorted(answered - asked)]
    if problems:
        raise ReportError("; ".join(problems))


def _require_sanitized(text: str, secrets: tuple[str, ...]) -> None:
    """Refuse a report that holds a secret, which would stay on disk and go to a reviewer."""
    mask = SecretMask(secrets)
    lines = [
        str(number)
        for number, line in enumerate(text.splitlines(), start=1)
        if looks_secret(line) or mask.apply(line) != line
    ]
    if lines:
        msg = (
            f"the report holds what looks like a password, a hash, a ticket or a key (line "
            f"{', '.join(lines)}); take it out and hand it in again"
        )
        raise ReportError(msg)


def looks_secret(line: str) -> bool:
    """Tell whether a line looks like it holds a hash, a ticket or a key.

    Args:
        line: The line.

    Returns:
        Whether it does. A password has no shape: the run's own are looked for by value.
    """
    label = KEY_LABEL.search(line)
    has_key = label is not None and KEY_DIGITS.search(line, label.end()) is not None
    return has_key or SECRET_SHAPES.search(line) is not None
