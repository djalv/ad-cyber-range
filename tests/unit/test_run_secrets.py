"""Per-run secrets: drawn once, owner-only, and readable by Ansible without templating."""

import stat
import string

import pytest

from adlab.engine.ports import BootstrapCredentials
from adlab.engine.runs import SECRETS_DIR
from adlab.errors import RunError
from adlab.service.run_secrets import (
    CREDENTIALS_FILE,
    SYMBOLS,
    list_secrets,
    load_or_create_artifact_ids,
    load_or_create_passwords,
    write_credentials,
)

VARIABLE = "adlab_admin_passwords"


@pytest.fixture
def path(tmp_path):
    return tmp_path / SECRETS_DIR / "admin-passwords.yml"


def test_every_name_gets_its_own_password(path):
    passwords = load_or_create_passwords(path, VARIABLE, ["dc01", "app01"])

    assert set(passwords) == {"dc01", "app01"}
    assert passwords["dc01"] != passwords["app01"]


def test_password_meets_the_windows_complexity_rule(path):
    password = load_or_create_passwords(path, VARIABLE, ["dc01"])["dc01"]

    assert len(password) == 20
    for characters in (string.ascii_lowercase, string.ascii_uppercase, string.digits, SYMBOLS):
        assert set(password) & set(characters)


def test_second_call_keeps_the_passwords_and_adds_the_missing_ones(path):
    # A host may already have its password: drawing another one would lock the engine out.
    first = load_or_create_passwords(path, VARIABLE, ["dc01"])
    second = load_or_create_passwords(path, VARIABLE, ["dc01", "app01"])

    assert second["dc01"] == first["dc01"]
    assert load_or_create_passwords(path, VARIABLE, ["dc01", "app01"]) == second


def test_secret_files_are_readable_by_their_owner_only(path):
    load_or_create_passwords(path, VARIABLE, ["dc01"])

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_ansible_never_templates_a_password(path):
    load_or_create_passwords(path, VARIABLE, ["dc01"])

    assert "  dc01: !unsafe " in path.read_text(encoding="utf-8")


def test_damaged_password_file_is_reported_without_quoting_it(path):
    path.parent.mkdir()
    path.write_text("adlab_admin_passwords: {dc01: [Hunter2", encoding="utf-8")

    with pytest.raises(RunError, match=r"admin-passwords\.yml") as caught:
        load_or_create_passwords(path, VARIABLE, ["dc01"])

    assert "Hunter2" not in str(caught.value)


def test_credentials_file_holds_the_bootstrap_and_dsrm_passwords(tmp_path):
    credentials = BootstrapCredentials({"dc01": "boot-1", "app01": "boot-2"}, "dsrm-1")

    write_credentials(tmp_path, credentials)

    path = tmp_path / SECRETS_DIR / CREDENTIALS_FILE
    text = path.read_text(encoding="utf-8")
    assert '  app01: !unsafe "boot-2"\n  dc01: !unsafe "boot-1"\n' in text
    assert 'adlab_dsrm_password: !unsafe "dsrm-1"\n' in text
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_credentials_never_show_in_a_traceback():
    text = repr(BootstrapCredentials({"dc01": "boot-1"}, "dsrm-1"))

    assert "boot-1" not in text
    assert "dsrm-1" not in text


def test_artifact_identifiers_are_drawn_once_for_each_host_of_each_run(tmp_path):
    runs = [tmp_path / "one", tmp_path / "two"]
    for run in runs:
        run.mkdir()

    first, other = (load_or_create_artifact_ids(run, ["files01", "ledger01"]) for run in runs)

    assert len({*first.values(), *other.values()}) == 4
    assert load_or_create_artifact_ids(runs[0], ["files01", "ledger01"]) == first


def test_damaged_artifact_file_is_reported_without_quoting_it(tmp_path):
    path = tmp_path / "secrets" / "target-artifact.yml"
    path.parent.mkdir()
    path.write_text("target_artifact_ids: [CR-Hunter2", encoding="utf-8")

    with pytest.raises(RunError, match=r"target-artifact\.yml") as caught:
        load_or_create_artifact_ids(tmp_path, ["app01"])

    assert "Hunter2" not in str(caught.value)


def test_secrets_of_every_role_are_listed_and_nothing_else(tmp_path):
    secrets = tmp_path / SECRETS_DIR
    drawn = load_or_create_passwords(secrets / "admin-passwords.yml", VARIABLE, ["dc01"])
    load_or_create_artifact_ids(tmp_path, ["app01"])  # what a report has to cite
    (secrets / "domain-managed.yml").write_text("hosts: [file01]\n", encoding="utf-8")
    (secrets / "help-desk").mkdir()
    (secrets / "help-desk/ADM-Servers").write_text("Lookup-Hunter2 salt=abc\n", encoding="utf-8")
    (secrets / "extra.yml").write_text("list: [Listed-Hunter2, 7]\nnone:\n", encoding="utf-8")
    (tmp_path / "ad-01-secrets.yml").write_text("a_password: Role-Hunter2\n", encoding="utf-8")

    assert set(list_secrets(tmp_path)) == {
        drawn["dc01"],
        "Lookup-Hunter2",
        "Listed-Hunter2",
        "Role-Hunter2",
    }
