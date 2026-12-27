"""``scripts/opnsense-image.sh``: keeps the image only if both of its signatures are OPNsense's."""

import bz2
import hashlib
import subprocess

import pytest

from adlab.settings import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts/opnsense-image.sh"
IMAGE = "OPNsense-26.1.6-nano-amd64.img"
SUMS = "OPNsense-26.1.6-checksums-amd64.sha256"


def openssl(*arguments):
    subprocess.run(["openssl", *map(str, arguments)], capture_output=True, check=True)  # noqa: S603, S607


def sign(file, key):
    raw = file.with_name("raw")
    openssl("dgst", "-sha256", "-sign", key, "-out", raw, file)
    openssl("base64", "-in", raw, "-out", f"{file}.sig")
    raw.unlink()


def publish(mirror, key, image=b"the image", sums_for=None):
    """Write the four files of a release; the list may be for another archive."""
    archive = bz2.compress(image)
    (mirror / IMAGE).write_bytes(image)
    sign(mirror / IMAGE, key)
    (mirror / f"{IMAGE}.bz2").write_bytes(archive)
    digest = hashlib.sha256(archive if sums_for is None else sums_for).hexdigest()
    (mirror / SUMS).write_text(f"SHA256 ({IMAGE}.bz2) = {digest}\n")
    sign(mirror / SUMS, key)


@pytest.fixture
def release(tmp_path):
    for name in ("ours", "another"):
        openssl("genrsa", "-out", tmp_path / f"{name}.key", "2048")
    openssl("rsa", "-in", tmp_path / "ours.key", "-pubout", "-out", tmp_path / "ours.pub")
    (tmp_path / "mirror").mkdir()
    publish(tmp_path / "mirror", tmp_path / "ours.key")
    return tmp_path


def download(release):
    environment = {
        "PATH": "/usr/bin:/bin",
        "MIRROR": (release / "mirror").as_uri(),
        "KEY": str(release / "ours.pub"),
    }
    command = ["bash", str(SCRIPT), str(release / "import")]
    return subprocess.run(  # noqa: S603
        command, env=environment, capture_output=True, text=True, check=False
    )


def test_verified_image_is_kept_unpacked(release):
    result = download(release)

    assert result.returncode == 0, result.stderr
    assert [path.name for path in (release / "import").iterdir()] == ["opnsense-26.1.6.raw"]
    assert (release / "import/opnsense-26.1.6.raw").read_bytes() == b"the image"


def test_image_that_is_already_there_is_not_downloaded_again(release):
    download(release)
    (release / "mirror" / SUMS).unlink()

    assert download(release).returncode == 0


def alter_list(release):
    publish(release / "mirror", release / "another.key")
    sign(release / "mirror" / IMAGE, release / "ours.key")


def alter_archive(release):
    publish(release / "mirror", release / "ours.key", sums_for=b"another archive")


def alter_image(release):
    sign(release / "mirror" / IMAGE, release / "another.key")


def forget_the_archive(release):
    (release / "mirror" / SUMS).write_text(f"SHA256 (OPNsense-dvd.iso.bz2) = {'0' * 64}\n")
    sign(release / "mirror" / SUMS, release / "ours.key")


@pytest.mark.parametrize(
    ("alter", "reason"),
    [
        (alter_list, f"{SUMS}: the signature is not OPNsense's"),
        (alter_archive, "and the release says"),
        (alter_image, f"{IMAGE}: the signature is not OPNsense's"),
        (forget_the_archive, "the release says nothing"),
    ],
)
def test_release_that_fails_a_check_leaves_nothing(release, alter, reason):
    alter(release)

    result = download(release)

    assert result.returncode == 1
    assert reason in result.stderr
    assert not list((release / "import").iterdir())


def test_public_key_in_the_repository_is_opnsense_26_1():
    key = REPO_ROOT / "networking/opnsense/OPNsense-26.1.pub"

    text = subprocess.run(  # noqa: S603
        ["openssl", "rsa", "-pubin", "-in", str(key), "-noout", "-text"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert "4096 bit" in text
