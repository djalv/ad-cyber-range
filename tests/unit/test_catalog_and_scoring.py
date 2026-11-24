"""Catalog integrity + scoring rubric tests."""

import pytest

from adlab.engine.catalog import get_family, load_catalog
from adlab.scoring import MAX_SCORE, RUBRIC, Score


def test_catalog_has_32_families():
    assert len(load_catalog()) == 32


def test_catalog_ids_are_contiguous_and_unique():
    ids = [f.id for f in load_catalog()]
    assert ids == [f"AD-{n:02d}" for n in range(1, 33)]


def test_levels_match_id_ranges():
    expected = {
        range(1, 9): "fundamental",
        range(9, 17): "intermediate",
        range(17, 25): "advanced",
        range(25, 33): "specialist",
    }
    for f in load_catalog():
        n = int(f.id.split("-")[1])
        level = next(v for r, v in expected.items() if n in r)
        assert f.level == level, f"{f.id} level mismatch"


def test_get_family():
    f = get_family("AD-01")
    assert f is not None and f.codename == "Cerberus"
    assert get_family("AD-99") is None


def test_rubric_sums_to_100():
    assert MAX_SCORE == 100 == sum(RUBRIC.values())


def test_score_rejects_out_of_range():
    with pytest.raises(ValueError):
        Score({"objectives": 999})


def test_score_rejects_unknown_dimension():
    with pytest.raises(ValueError):
        Score({"charisma": 5})


def test_score_total():
    s = Score({"objectives": 30, "documentation": 15})
    assert s.total == 45
