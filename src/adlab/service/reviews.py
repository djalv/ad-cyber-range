"""Use case: ask a language model for its opinion on a report (``adlab review``, ADR-0050).

It exists only once the engagement is over, and nothing else of the platform needs it. The model
gets the contract, the report, the facts and what the exercise was about. What it answers is advice:
the facts limit it, and it changes neither them nor a gate.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import ReviewError, RunError
from adlab.providers.reviewers import ClaudeReviewer, OllamaReviewer
from adlab.providers.secret_store import INSTRUCTOR_KEY, AgeSecretStore
from adlab.scoring.facts import list_cited
from adlab.scoring.review import (
    INSTRUCTIONS,
    MAX_SUGGESTIONS,
    OPINION_SCHEMA,
    Assessment,
    Cap,
    Confidence,
    Exercise,
    describe_material,
    find_caps,
    parse_opinion,
    weigh_opinion,
)
from adlab.service.files import read_file, write_private
from adlab.service.instructor import read_answers
from adlab.service.reports import load_accepted, parse_report
from adlab.service.scenarios import load_engagement, load_installation
from adlab.service.vault import AGREEMENT_FILE, REVIEW_FILE
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from adlab.engine.ports import Reviewer, Sealer
    from adlab.engine.runs import RunRecord
    from adlab.service.reports import FactSheet

REVIEWABLE_STATES = frozenset({RunState.FINISHED, RunState.REMEDIATING, RunState.DESTROYED})
RUBRIC_DIGEST = hashlib.sha256(INSTRUCTIONS.encode()).hexdigest()


@dataclass(frozen=True)
class FinishedReport:
    """A report whose engagement is over, with what the student had and what the lab measured."""

    record: RunRecord
    run_dir: Path
    contract: str = field(repr=False)
    report: str = field(repr=False)
    sheet: FactSheet = field(repr=False)


class ReviewSheet(BaseModel):
    """What ``review.json`` holds. It is advice, and a person decides.

    Attributes:
        report_sha256: Digest of the report, to tell which one it was.
        model: The model that wrote it.
        rubric_sha256: Digest of what the model was told, the anchors included: a calibration
            counts for one model and one digest.
        sent_to: Who outside the installation got the report; empty if nobody did.
        total: The points of all the dimensions, after the facts.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    run_id: str
    report_sha256: str
    reviewed_at: AwareDatetime
    model: str
    rubric_sha256: str
    sent_to: str
    confidence: Confidence
    total: int
    assessments: tuple[Assessment, ...]
    suggestions: tuple[str, ...]


@dataclass(frozen=True)
class ReviewRequest:
    """A review nobody was asked for yet.

    Attributes:
        report: The report's text.
        material: Everything the model will get besides the rubric.
        caps: What the facts allow, by dimension.
    """

    run_dir: Path
    report_sha256: str
    report: str = field(repr=False)
    material: str = field(repr=False)
    caps: Mapping[str, Cap] = field(repr=False)
    reviewer: Reviewer = field(repr=False)

    @property
    def recipient(self) -> str:
        """Who outside the installation will get it; empty if nobody will."""
        return self.reviewer.recipient


def prepare_review(
    run_id: str, reviewer: Reviewer | None = None, sealer: Sealer | None = None
) -> ReviewRequest:
    """Put together what a review needs, and send nothing.

    Args:
        run_id: The run; its engagement is over and it has a report.
        reviewer: The model; the one of the installation file if ``None``.
        sealer: The instructor's key; the controller's own if ``None``.

    Returns:
        The request, for :func:`send_review`.

    Raises:
        RunError: If the run is unknown, is in another state or has no report. In another state,
            neither the report nor the answer key was opened.
        ReportError: If the report changed since it was accepted.
        ReviewError: If the installation has no reviewer.
        ProviderError: If the reviewer or the answer key cannot be used.
    """
    finished = load_finished_report(run_id)
    report, facts = finished.report, finished.sheet.facts
    reviewer = reviewer or build_reviewer()
    answers = read_answers(finished.run_dir, sealer or AgeSecretStore(INSTRUCTOR_KEY))
    theme = load_engagement(finished.record.scenario).guidance.theme
    exercise = Exercise(theme, answers.variant)
    return ReviewRequest(
        run_dir=finished.run_dir,
        report_sha256=finished.sheet.report_sha256,
        report=report,
        material=describe_material(finished.contract, exercise, facts, report),
        caps=find_caps(
            facts,
            list_cited(parse_report(report)),
            answers.artifact_ids,
            has_weakness=exercise.has_weakness,
        ),
        reviewer=reviewer,
    )


def send_review(request: ReviewRequest, now: datetime | None = None) -> ReviewSheet:
    """Ask the model, and keep what the facts allow of its answer.

    It may be done again: the last review replaces the one before.

    Args:
        request: What to send.
        now: The time of the review; defaults to the clock's.

    Returns:
        The review.

    Raises:
        ProviderError: If the model cannot be reached or did not finish; the last review stays.
        ReviewError: If its answer is no review; the last one stays too.
    """
    answer = request.reviewer.ask(INSTRUCTIONS, request.material, OPINION_SCHEMA)
    opinion = parse_opinion(answer.text)
    assessments = weigh_opinion(opinion, request.caps, request.report)
    sheet = ReviewSheet(
        run_id=request.run_dir.name,
        report_sha256=request.report_sha256,
        reviewed_at=now or datetime.now(UTC),
        model=answer.model,
        rubric_sha256=RUBRIC_DIGEST,
        sent_to=request.recipient,
        confidence=opinion.confidence,
        total=sum(one.points for one in assessments),
        assessments=assessments,
        suggestions=opinion.suggestions[:MAX_SUGGESTIONS],
    )
    write_private(request.run_dir / REVIEW_FILE, sheet.model_dump_json(indent=2) + "\n")
    return sheet


def load_finished_report(run_id: str) -> FinishedReport:
    """Read what a model may be told once an engagement is over. None of it is the answer key.

    Args:
        run_id: The run.

    Returns:
        The report and what belongs to it.

    Raises:
        RunError: If the run is unknown, is in another state or has no report. In another state,
            the report was not opened.
        ReportError: If the report changed since it was accepted.
    """
    registry = RunRegistry(runs_dir())
    record = registry.get(run_id)
    if record.state not in REVIEWABLE_STATES:
        msg = (
            f"run '{run_id}' is {record.state.value}; a report is reviewed when the engagement is "
            "over (adlab finish)"
        )
        raise RunError(msg)
    run_dir = registry.root / run_id
    report, sheet = load_accepted(run_dir)
    contract = read_file(run_dir / AGREEMENT_FILE, RunError)
    return FinishedReport(record, run_dir, contract, report, sheet)


def build_reviewer() -> Reviewer:
    """Build the model the installation file names.

    Returns:
        The model.

    Raises:
        InstallationError: If the file cannot be used.
        ReviewError: If it names none.
        ProviderError: If its key is not in the environment.
    """
    choice = load_installation(installation_path()).reviewer
    if choice is None:
        msg = (
            "the installation has no reviewer; everything else works without one. To add one, see "
            "docs/guides/command-line.md, the review"
        )
        raise ReviewError(msg)
    if choice.provider == "claude":
        return ClaudeReviewer.from_environment(choice.model)
    return OllamaReviewer(choice.model, choice.url)
