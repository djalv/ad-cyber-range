"""What a student hands in at the end of an engagement (ADR-0021): the front matter of the report.

It is untrusted data. These fields are all that is ever read from it, and what a program may act on
(identifiers, machines, times) is compared with the run's own facts and never executed.
"""

from __future__ import annotations

from collections import Counter
from enum import StrEnum
from ipaddress import IPv4Network
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

MAX_TEXT = 4000
MAX_ENTRIES = 50

Text = Annotated[str, Field(min_length=1, max_length=MAX_TEXT)]
Name = Annotated[str, Field(min_length=1, max_length=256)]
QuestionId = Annotated[str, Field(pattern=r"^Q[1-9]$")]
AssetId = Annotated[str, Field(pattern=r"^A-[0-9]{2}$")]
EvidenceId = Annotated[str, Field(pattern=r"^E-[0-9]{2}$")]
FindingId = Annotated[str, Field(pattern=r"^F-[0-9]{2}$")]


class AnswerStatus(StrEnum):
    """Whether the student proved the answer within the window."""

    PROVEN = "proven"
    NOT_PROVEN = "not_proven"


class Severity(StrEnum):
    """How much the finding matters to the client, as the student sees it."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class _Section(BaseModel):
    # The report may quote what should not be there; an error message must not repeat it.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Answer(_Section):
    """The answer to one of the client's questions.

    Attributes:
        documents: The reference each document carries that the student reached to prove it.
        attempts: What was tried, one line each. An answer that is not proven needs them.
    """

    question: QuestionId
    status: AnswerStatus
    answer: Text
    evidence: tuple[EvidenceId, ...] = Field(default=(), max_length=MAX_ENTRIES)
    documents: tuple[Name, ...] = Field(default=(), max_length=MAX_ENTRIES)
    attempts: tuple[Text, ...] = Field(default=(), max_length=MAX_ENTRIES)

    @model_validator(mode="after")
    def _say_how(self) -> Answer:
        if self.status is AnswerStatus.NOT_PROVEN and not self.attempts:
            msg = f"{self.question} is not proven: list the attempts"
            raise ValueError(msg)
        if self.status is AnswerStatus.PROVEN and not self.evidence:
            msg = f"{self.question} is proven: name its evidence"
            raise ValueError(msg)
        return self


class Finding(_Section):
    """Something the client should change.

    Attributes:
        host: The machine it is on, by its name in the contract.
        object: What is wrong there, by its name in the system: an account, a group, a computer, a
            share or a policy.
    """

    id: FindingId
    title: Name
    host: Name
    object: Name
    severity: Severity
    impact: Text
    remediation: Text
    evidence: tuple[EvidenceId, ...] = Field(min_length=1, max_length=MAX_ENTRIES)


class ScopeRegister(_Section):
    """What the student may touch, copied from the contract before the first step."""

    machines: tuple[Name, ...] = Field(min_length=1, max_length=MAX_ENTRIES)
    networks: tuple[IPv4Network, ...] = Field(min_length=1, max_length=MAX_ENTRIES)


class AssetKind(StrEnum):
    """What an entry of the asset register is."""

    MACHINE = "machine"
    ACCOUNT = "account"
    GROUP = "group"
    SHARE = "share"
    POLICY = "policy"


class Asset(_Section):
    """One entry of the asset register: something the student came across.

    Attributes:
        name: Its name in the system.
        seen: What was observed about it. What the student makes of it belongs in the text.
    """

    id: AssetId
    kind: AssetKind
    name: Name
    seen: Text


class Evidence(_Section):
    """One entry of the evidence ledger.

    Attributes:
        identity: The account the student was using.
        file: The sanitized capture it refers to; nobody opens it from here.
    """

    id: EvidenceId
    at: AwareDatetime
    host: Name
    identity: Name
    description: Text
    file: Name | None = None


class Report(_Section):
    """The whole front matter."""

    schema_version: Literal[1]
    run_id: Name
    scope: ScopeRegister
    assets: tuple[Asset, ...] = Field(min_length=1, max_length=MAX_ENTRIES)
    answers: tuple[Answer, ...] = Field(min_length=1, max_length=MAX_ENTRIES)
    findings: tuple[Finding, ...] = Field(default=(), max_length=MAX_ENTRIES)
    evidence: tuple[Evidence, ...] = Field(default=(), max_length=MAX_ENTRIES)

    @model_validator(mode="after")
    def _hold_together(self) -> Report:
        named = [answer.question for answer in self.answers]
        named += [asset.id for asset in self.assets]
        named += [finding.id for finding in self.findings]
        named += [entry.id for entry in self.evidence]
        twice = sorted(name for name, count in Counter(named).items() if count > 1)
        if twice:
            msg = f"there twice: {', '.join(twice)}"
            raise ValueError(msg)
        known = {entry.id for entry in self.evidence}
        users = [(answer.question, answer.evidence) for answer in self.answers]
        users += [(finding.id, finding.evidence) for finding in self.findings]
        for user, evidence in users:
            missing = sorted(set(evidence) - known)
            if missing:
                msg = f"{user} names evidence that is not in the list: {', '.join(missing)}"
                raise ValueError(msg)
        return self
