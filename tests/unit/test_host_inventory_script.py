"""Host inventory script: runs anywhere, reports consistently and leaks no identifiers.

`scripts/host-inventory.sh` reads the machine it runs on, so these tests check
invariants that hold on any Linux box (a laptop, a CI runner) rather than exact
values.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "host-inventory.sh"
BASH = shutil.which("bash")
STATUSES = {"PASS", "WARN", "FAIL", "INFO"}
MAC = re.compile(r"\b[0-9a-f]{2}(:[0-9a-f]{2}){5}\b", re.IGNORECASE)
IPV4 = re.compile(r"\b\d{1,3}(\.\d{1,3}){3}\b")

pytestmark = pytest.mark.skipif(
    BASH is None or not Path("/proc/cpuinfo").exists(), reason="needs bash on Linux"
)


@pytest.fixture(scope="module")
def report():
    return subprocess.run(  # noqa: S603  # fixed argv, no shell
        [BASH, str(SCRIPT)], capture_output=True, text=True, check=False
    )


def _column(stdout, index):
    """One column of the report table, header row included."""
    rows = (line for line in stdout.splitlines() if line.startswith("| "))
    return [row.split("|")[index].strip() for row in rows]


def _rows(stdout):
    return _column(stdout, 1)


def test_it_runs_without_shell_errors(report):
    assert report.returncode in {0, 1}, report.stderr
    assert "unbound variable" not in report.stderr
    assert "syntax error" not in report.stderr


def test_every_row_has_a_known_status(report):
    statuses = _rows(report.stdout)[1:]  # skip the header row

    assert statuses
    assert set(statuses) <= STATUSES


def test_exit_status_matches_the_failed_rows(report):
    failed = "FAIL" in _rows(report.stdout)

    assert report.returncode == (1 if failed else 0)


def test_every_requirement_is_checked(report):
    checks = set(_column(report.stdout, 2))

    assert {"CPU virtualization", "IOMMU", "RAM", "Proxmox disk", "Wired NIC"} <= checks


def test_report_leaks_no_mac_or_ip_address(report):
    assert not MAC.search(report.stdout)
    assert not IPV4.search(report.stdout)
