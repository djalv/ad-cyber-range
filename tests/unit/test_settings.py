"""Settings: where the platform finds its data."""

from pathlib import Path

import pytest

from adlab.settings import runs_dir


def test_runs_dir_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path))

    assert runs_dir() == tmp_path


@pytest.mark.parametrize("value", [None, ""])
def test_runs_dir_defaults_to_the_directory_run_sh_uses(monkeypatch, value):
    monkeypatch.setenv("HOME", "/home/someone")
    if value is None:
        monkeypatch.delenv("ADLAB_RUNS_DIR", raising=False)
    else:
        monkeypatch.setenv("ADLAB_RUNS_DIR", value)

    assert runs_dir() == Path("/home/someone/.local/share/adlab/runs")
