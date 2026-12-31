"""The structured report: what a student has to write down, and what is refused."""

import copy

import pytest
from pydantic import ValidationError

from adlab.models import Report
from tests.reports import VALID_REPORT


@pytest.fixture
def document():
    return copy.deepcopy(VALID_REPORT)


def problems_of(document):
    with pytest.raises(ValidationError) as caught:
        Report.model_validate(document)
    return str(caught.value)


def test_report_with_every_part_is_accepted(document):
    report = Report.model_validate(document)

    assert [answer.question for answer in report.answers] == ["Q1", "Q2", "Q3"]
    assert report.findings[0].evidence == ("E-01",)


def test_answer_that_is_not_proven_must_say_what_was_tried(document):
    document["answers"][1] = {"question": "Q2", "status": "not_proven", "answer": "It held."}

    assert "Q2 is not proven: list the attempts" in problems_of(document)


def test_answer_that_is_not_proven_is_an_answer(document):
    document["answers"][1] = {
        "question": "Q2",
        "status": "not_proven",
        "answer": "It held.",
        "attempts": ["Opened the share as the account I was given: refused."],
    }

    assert Report.model_validate(document).answers[1].attempts


def test_answer_that_is_proven_must_point_to_its_evidence(document):
    document["answers"][0]["evidence"] = []

    assert "Q1 is proven: name its evidence" in problems_of(document)


def test_evidence_nobody_wrote_down_is_refused(document):
    document["findings"][0]["evidence"] = ["E-09"]

    assert "F-01 names evidence that is not in the list: E-09" in problems_of(document)


@pytest.mark.parametrize("part", ["answers", "findings", "evidence"])
def test_nothing_is_there_twice(document, part):
    document[part].append(document[part][0])

    assert "twice" in problems_of(document)


def test_unknown_field_is_refused(document):
    document["score"] = 100

    assert "score" in problems_of(document)


def test_time_without_a_zone_is_refused(document):
    document["evidence"][0]["at"] = "2026-12-31T10:20:00"

    assert "timezone" in problems_of(document)


def test_refusal_does_not_quote_the_report(document):
    document["findings"][0]["severity"] = "Hunter2"

    assert "Hunter2" not in problems_of(document)
