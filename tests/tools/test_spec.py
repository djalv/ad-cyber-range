"""The specification PDF builds end to end when its fonts are installed."""

import pytest

pytest.importorskip("reportlab")

from tools.spec import base  # after the optional-dependency check
from tools.spec.build import build_spec


def test_font_dir_honors_the_override(tmp_path, monkeypatch):
    for _, file in base.FONT_FILES:
        (tmp_path / file).write_bytes(b"")
    monkeypatch.setenv("ADLAB_SPEC_FONT_DIR", str(tmp_path))

    assert base.font_dir() == tmp_path


def test_missing_fonts_are_reported(monkeypatch):
    monkeypatch.setenv("ADLAB_SPEC_FONT_DIR", "")
    monkeypatch.setattr(base, "FONT_DIRS", [])

    with pytest.raises(base.FontsNotFoundError, match="Liberation"):
        base.font_dir()


def test_the_specification_builds(tmp_path):
    try:
        base.font_dir()
    except base.FontsNotFoundError:
        pytest.skip("Liberation fonts are not installed")

    assert build_spec(tmp_path / "spec.pdf") == 50
