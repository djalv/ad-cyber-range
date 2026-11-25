"""Evaluation rubric: totals and range validation."""

import pytest

from adlab.scoring import MAX_SCORE, RUBRIC, Score


def test_rubric_sums_to_100():
    assert MAX_SCORE == 100


def test_score_total_adds_awarded_points():
    assert Score({"objectives": 30, "documentation": 15}).total == 45


def test_score_rejects_points_above_the_dimension_maximum():
    with pytest.raises(ValueError, match="outside"):
        Score({"objectives": 31})


def test_score_rejects_unknown_dimension():
    with pytest.raises(ValueError, match="unknown rubric dimensions"):
        Score({"charisma": 5})


def test_rubric_is_read_only():
    with pytest.raises(TypeError):
        RUBRIC["objectives"] = 100
