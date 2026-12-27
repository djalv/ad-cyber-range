"""Phase logs: one owner-only file per phase, with the run's secrets masked."""

import stat

from adlab.engine.logs import MASK, PhaseLogs, SecretMask


def test_known_secrets_are_masked():
    mask = SecretMask(["Hunter2!x"])

    assert mask.apply("password=Hunter2!x;") == f"password={MASK};"


def test_secret_learned_later_is_masked_from_then_on():
    mask = SecretMask()
    mask.add(["Hunter2!x"])

    assert "Hunter2!x" not in mask.apply("Hunter2!x")


def test_secret_that_contains_another_leaves_no_remainder():
    # The API token's own secret is part of the whole token.
    mask = SecretMask(["0000-abcd", "adlab@pve!terraform=0000-abcd"])

    assert mask.apply("adlab@pve!terraform=0000-abcd") == MASK


def test_empty_secret_masks_nothing():
    assert SecretMask([""]).apply("text") == "text"


def test_each_phase_has_its_own_masked_log(tmp_path):
    logs = PhaseLogs(tmp_path / "logs", SecretMask(["Hunter2!x"]))
    with logs.open("common") as log:
        log.write("set Hunter2!x")
        log.write("done\n")
    with logs.open("ad_ds") as log:
        log.write("promoted")

    assert (tmp_path / "logs" / "common.log").read_text() == f"set {MASK}\ndone\n"
    assert (tmp_path / "logs" / "ad_ds.log").read_text() == "promoted\n"


def test_reopened_phase_keeps_the_earlier_attempt(tmp_path):
    logs = PhaseLogs(tmp_path, SecretMask())
    for text in ("first", "second"):
        with logs.open("common") as log:
            log.write(text)

    assert (tmp_path / "common.log").read_text() == "first\nsecond\n"


def test_log_is_written_as_it_happens(tmp_path):
    with PhaseLogs(tmp_path, SecretMask()).open("common") as log:
        log.write("still running")

        assert (tmp_path / "common.log").read_text() == "still running\n"


def test_logs_are_readable_by_their_owner_only(tmp_path):
    directory = tmp_path / "logs"
    with PhaseLogs(directory, SecretMask()).open("common"):
        pass

    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert stat.S_IMODE((directory / "common.log").stat().st_mode) == 0o600
