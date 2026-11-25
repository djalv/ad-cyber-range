"""CI path detector: which changes make a validation job relevant.

`.github/scripts/changed-paths.sh` decides whether IaC and schema jobs run, so
a change it misses is a change that merges unchecked. These tests pin the
cases that once slipped through: quoted file names and renames.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "scripts" / "changed-paths.sh"
GIT = shutil.which("git")
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(GIT is None or BASH is None, reason="needs git and bash")


def _run(argv, cwd, env=None):
    return subprocess.run(  # noqa: S603  # fixed argv built by the test, no shell
        argv, cwd=cwd, env=env, capture_output=True, text=True, check=False
    )


class Repo:
    """A scratch git repository whose first commit is the diff base."""

    def __init__(self, path):
        self.path = path
        self.git("init", "-q")
        self.git("config", "user.email", "ci@example.test")
        self.git("config", "user.name", "ci")
        self.write("terraform/main.tf")
        self.write("docs/guide.md")
        self.base = self.commit("base")

    def git(self, *args):
        result = _run([GIT, *args], self.path)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    def write(self, relative, text="change\n"):
        target = self.path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def detect(self, *patterns, base=None):
        # Inside GitHub Actions GITHUB_OUTPUT is set; drop it so the script
        # prints to stdout instead of writing into the runner's own output file.
        env = {key: value for key, value in os.environ.items() if key != "GITHUB_OUTPUT"}
        env["DIFF_BASE"] = self.base if base is None else base
        return _run([BASH, str(SCRIPT), *patterns], self.path, env)

    def relevant(self, *patterns, base=None):
        result = self.detect(*patterns, base=base)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip() == "relevant=true"


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def test_unrelated_change_is_not_relevant(repo):
    repo.write("docs/guide.md")
    repo.commit("docs only")

    assert not repo.relevant("terraform/*")


def test_nested_change_is_relevant(repo):
    repo.write("terraform/modules/network/main.tf")
    repo.commit("new module")

    assert repo.relevant("terraform/*")


def test_exact_file_pattern_matches_only_that_file(repo):
    repo.write(".yamllint")
    repo.commit("yamllint config")

    assert repo.relevant(".yamllint")
    assert not repo.relevant(".ansible-lint")


@pytest.mark.parametrize(
    "name",
    ["módulo.tf", 'with "quotes".tf', "tab\there.tf", "new\nline.tf", "back\\slash.tf"],
    ids=["non-ascii", "quotes", "tab", "newline", "backslash"],
)
def test_unusual_file_names_are_matched_verbatim(repo, name):
    repo.write(f"terraform/{name}")
    repo.commit("unusual name")

    assert repo.relevant("terraform/*")


def test_moving_a_file_out_of_a_path_counts_as_a_change_there(repo):
    repo.git("mv", "terraform/main.tf", "docs/main.tf")
    repo.commit("move out of terraform")

    assert repo.relevant("terraform/*")


@pytest.mark.parametrize(
    "base",
    ["", "0" * 40, "deadbeef" * 5],
    ids=["unset", "all-zero (new branch)", "unknown commit"],
)
def test_without_a_usable_base_every_job_runs(repo, base):
    repo.write("docs/guide.md")
    repo.commit("docs only")

    assert repo.relevant("terraform/*", base=base)


def test_calling_without_patterns_is_a_usage_error(repo):
    assert repo.detect().returncode == 2
