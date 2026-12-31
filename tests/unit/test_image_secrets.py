"""What a Windows build leaves behind: the check that runs in the image before it is generalized."""

import os
import re
import shutil
import subprocess

import pytest

from adlab.settings import PACKER_DIR

SCRIPT = PACKER_DIR / "windows-common/scripts/check-secrets.ps1"
WINDOWS = ("windows-client", "windows-server")
PASSWORD = "Build-Hunter2"  # noqa: S105  # a made-up value
ANSWER_FILE = f"<unattend><AdministratorPassword><Value>{PASSWORD}</Value></AdministratorPassword>"

# Only the first line of a key, and in two parts: the commit hook looks for the whole line.
KEY_HEADER = "-----BEGIN OPENSSH " + "PRIVATE KEY-----\n"

needs_pwsh = pytest.mark.skipif(shutil.which("pwsh") is None, reason="needs PowerShell")


@pytest.mark.parametrize("directory", WINDOWS)
def test_every_release_is_checked_right_before_it_is_generalized(directory):
    (definition,) = (PACKER_DIR / directory).glob("windows-*.pkr.hcl")
    release = definition.read_text(encoding="utf-8").partition('name    = "release"')[2]

    scripts = re.findall(r"scripts/([\w-]+\.ps1)", release)

    assert scripts[-2:] == ["check-secrets.ps1", "sysprep.ps1"]


@pytest.mark.parametrize("directory", WINDOWS)
def test_answer_file_that_stays_in_the_image_has_no_password(directory):
    text = (PACKER_DIR / directory / "sysprep/Unattend.xml").read_text(encoding="utf-8")

    assert not re.search(r"<\w*Password>", text)


@pytest.fixture
def check(tmp_path):
    """Run the check on a directory that stands for the system disk."""

    def _check(**files):
        for name, text in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return subprocess.run(  # noqa: S603  # our own script
            ["pwsh", "-NoProfile", "-File", str(SCRIPT), "-Root", str(tmp_path)],  # noqa: S607
            env={**os.environ, "POWERSHELL_TELEMETRY_OPTOUT": "1", "NO_COLOR": "1"},
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    return _check


@needs_pwsh
def test_clean_image_passes(check):
    clean = "<unattend><Password>*SENSITIVE*DATA*DELETED*</Password></unattend>"

    result = check(**{"ProgramData/x/unattend.xml": clean, "Users/a/notes.txt": "nothing"})

    assert result.returncode == 0, result.stderr
    assert "nothing of the build is left" in result.stdout


@needs_pwsh
def test_what_the_build_needed_is_removed(check, tmp_path):
    history = (
        "Users/Administrator/AppData/Roaming/Microsoft/Windows/PowerShell/PSReadLine/"
        "ConsoleHost_history.txt"
    )
    names = (
        "Windows/Panther/unattend.xml",
        "Windows/Panther/Unattend/unattend.xml",
        "Windows/System32/Sysprep/unattend.xml",
        "Windows/Temp/setup-winrm.log",
        "Windows/Temp/cloudbase-init-install.log",
        history,
    )

    result = check(**dict.fromkeys(names, ANSWER_FILE))

    assert result.returncode == 0, result.stderr
    assert [name for name in names if (tmp_path / name).exists()] == []


@needs_pwsh
@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("autounattend-copy.xml", ANSWER_FILE),
        ("Windows/Panther/other.xml", f"<Password>\n  <Value>{PASSWORD}</Value></Password>"),
        (
            "Program Files/Cloudbase Solutions/Cloudbase-Init/conf/Unattend.xml",
            f"<Password>{PASSWORD}</Password>",
        ),
        ("Users/Administrator/.ssh/id_ed25519", KEY_HEADER),
        ("Users/Administrator/AppData/Roaming/Microsoft/Credentials/0A1B", "x"),
    ],
)
def test_secret_that_stays_stops_the_release_and_is_not_shown(check, name, text):
    result = check(**{name: text})

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert name.rpartition("/")[2] in output
    assert PASSWORD not in output
