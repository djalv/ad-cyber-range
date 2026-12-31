"""Scenario catalog: repository integrity, queries and error handling."""

import pytest

from adlab.engine.catalog import filter_by_level, find_family, load_catalog
from adlab.errors import CatalogError
from adlab.models import TrainingLevel, level_of
from adlab.settings import CATALOG_PATH


@pytest.fixture(scope="module")
def families():
    return load_catalog(CATALOG_PATH)


def test_catalog_lists_42_contiguous_families(families):
    assert [family.id for family in families] == [f"AD-{n:02d}" for n in range(1, 43)]


def test_each_family_level_matches_its_identifier(families):
    assert all(family.level is level_of(family.id) for family in families)


@pytest.mark.parametrize("level", list(TrainingLevel))
def test_filter_by_level_keeps_its_families(families, level):
    assert len(filter_by_level(families, level)) == (10 if level is TrainingLevel.crte else 8)


def test_filter_without_level_keeps_every_family(families):
    assert filter_by_level(families, None) == families


def test_find_family_by_identifier(families):
    family = find_family(families, "AD-01")

    assert family is not None
    assert family.codename == "Cerberus"
    assert find_family(families, "AD-99") is None


def test_missing_catalog_raises_catalog_error(tmp_path):
    with pytest.raises(CatalogError, match="cannot load catalog"):
        load_catalog(tmp_path / "absent.yaml")


def test_catalog_breaking_its_contract_raises_catalog_error(tmp_path):
    path = tmp_path / "catalog.yaml"
    path.write_text(
        "version: 1\nfamilies:\n"
        "  - {id: AD-99, codename: X, level: fundamental, vms: 3, theme: t}\n",
        encoding="utf-8",
    )

    with pytest.raises(CatalogError, match="cannot load catalog"):
        load_catalog(path)
