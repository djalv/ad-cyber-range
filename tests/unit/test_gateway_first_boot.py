"""``networking/opnsense/first_boot.py``: answers OPNsense's importer on the serial console."""

import socket
import subprocess
import sys
import threading

import pytest

from adlab.settings import REPO_ROOT

SCRIPT = REPO_ROOT / "networking/opnsense/first_boot.py"
PROMPT = "Press any key to start the configuration importer: "
SELECT = "Select device to import from (e.g. ada0) or leave blank to exit: "
BANNER = "*** gw.example.test: OPNsense 26.1.6_2 (amd64) ***\r\n WAN (vtnet0) -> v4\r\n"
IMPORTED = "Starting import for partition '/dev/cd0'.\r\n\r\nRestoring config.xml...done.\r\n"


class Console:
    """The other end of the serial line: says each text, then waits for the answer to it."""

    def __init__(self, path, dialogue):
        self.answers = []
        self._dialogue = dialogue
        self._server = socket.socket(socket.AF_UNIX)
        self._server.bind(str(path))
        self._server.listen()
        self._thread = threading.Thread(target=self._talk, daemon=True)
        self._thread.start()

    def _talk(self):
        line, _ = self._server.accept()
        line.settimeout(10)
        with line, self._server:
            for text, wants_answer in self._dialogue:
                # In two parts: a prompt may arrive cut in half.
                middle = len(text) // 2
                line.sendall(text[:middle].encode())
                line.sendall(text[middle:].encode())
                if wants_answer:
                    self.answers.append(line.recv(100).decode())

    def join(self):
        self._thread.join(timeout=10)


def boot(tmp_path, *dialogue, timeout="5"):
    console = Console(tmp_path / "serial0", dialogue)
    command = [sys.executable, str(SCRIPT), "--timeout", timeout, str(tmp_path / "serial0")]
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    console.join()
    return result, console.answers


def test_configuration_is_imported_from_the_cd(tmp_path):
    result, answers = boot(
        tmp_path,
        ("Loading kernel...\r\n", False),
        (PROMPT + ". . ", True),
        (SELECT, True),
        (IMPORTED, False),
        (BANNER, False),
    )

    assert result.returncode == 0, result.stderr
    assert answers == [" ", "cd0\r"]
    assert "imported" in result.stdout


@pytest.mark.parametrize(
    "answer",
    [
        "The file /conf/config.xml could not be found.",
        "No known partition layout was found for 'cd0'.",
        "The device could not be mounted.",
    ],
)
def test_cd_that_cannot_be_read_is_an_error(tmp_path, answer):
    result, _ = boot(tmp_path, (PROMPT, True), (SELECT, True), (f"{answer}\r\n", False))

    assert result.returncode == 1
    assert "the CD cannot be used" in result.stderr
    assert "keep its network cards unplugged" in result.stderr


def test_gateway_that_is_up_after_an_import_that_did_nothing_is_an_error(tmp_path):
    result, _ = boot(tmp_path, (PROMPT, True), (SELECT, True), (BANNER, False), timeout="1")

    assert result.returncode == 1


def test_gateway_with_the_factory_configuration_is_an_error(tmp_path):
    result, _ = boot(tmp_path, (BANNER, False))

    assert result.returncode == 1
    assert "without importing anything" in result.stderr


def test_silent_console_is_an_error(tmp_path):
    result, _ = boot(tmp_path, ("Loading kernel...\r\n", True), timeout="1")

    assert result.returncode == 1
    assert "nothing" in result.stderr


def test_console_that_is_not_there_is_an_error(tmp_path):
    command = [sys.executable, str(SCRIPT), "--timeout", "1", str(tmp_path / "missing")]

    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603

    assert result.returncode == 1
    assert "Traceback" not in result.stderr
