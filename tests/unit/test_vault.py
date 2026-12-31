"""What a run's directory holds while nobody uses it: nothing that is worth copying."""

import json
import os
from base64 import b64encode

import pytest

from adlab import service
from adlab.engine.states import RunState
from adlab.errors import DeploymentError, DestructionError, ProviderError
from adlab.providers.secret_store import AgeSecretStore
from adlab.service import DeploymentRequest
from adlab.service.vault import SEALED_FILE, RunVault, list_readable_runs
from tests.fakes import FakeLab, FakeSealer

RUN_ID = FakeLab.RUN_ID
PUBLIC = {"run.json", "events.jsonl", "gates.json", "logs", SEALED_FILE, "instructor.age"}
KEY = b64encode(b"student-" * 4).decode()


@pytest.fixture
def sealer():
    return FakeSealer()


@pytest.fixture
def vault(sealer):
    return RunVault(sealer)


@pytest.fixture
def run_dir(tmp_path):
    """Make the directory of a run in the middle of an operation."""
    directory = tmp_path / RUN_ID
    for name, text in {
        "run.json": "{}",
        "logs/gates.log": "masked",
        "terraform.tfstate": "a password",
        "secrets/admin-passwords.yml": "another",
        "ad-01-secrets.yml": "one a role drew",
        "probes/key": "a private key",
        ".terraform/providers/x": "a program",
    }.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_text(text, encoding="utf-8")
    return directory


def read(directory):
    return {
        path.relative_to(directory).as_posix(): path.read_text(encoding="utf-8")
        for path in directory.rglob("*")
        if path.is_file()
    }


# ── sealing ─────────────────────────────────────────────────────────────────────────────


def test_only_the_public_files_can_be_read_at_rest(vault, run_dir):
    before = read(run_dir)

    vault.close(run_dir)

    left = read(run_dir)
    assert set(left) == {"run.json", "logs/gates.log", ".terraform/providers/x", SEALED_FILE}
    assert not any(secret in text for text in left.values() for secret in ("password", "private"))
    assert (run_dir / SEALED_FILE).stat().st_mode & 0o777 == 0o600

    with vault.opened(run_dir):
        assert read(run_dir) == before
        assert (run_dir / "secrets/admin-passwords.yml").stat().st_mode & 0o777 == 0o600
        assert (run_dir / "secrets").stat().st_mode & 0o777 == 0o700
        (run_dir / "terraform.tfstate").write_text("a newer password", encoding="utf-8")
        (run_dir / "probes/key").unlink()

    assert set(read(run_dir)) == set(left)
    with vault.opened(run_dir):
        after = read(run_dir)
        assert after["terraform.tfstate"] == "a newer password"
        assert "probes/key" not in after


def test_nothing_is_deleted_unless_it_can_be_read_back(vault, sealer, run_dir):
    before = read(run_dir)
    sealer.corrupts = True

    with pytest.raises(ProviderError, match="does not open to what was sealed"):
        vault.close(run_dir)

    assert read(run_dir) == before


def test_files_of_an_interrupted_operation_are_what_counts(vault, run_dir):
    # Killed in the middle: the sealed copy is gone, and what Terraform wrote last is there.
    vault.close(run_dir)
    operation = vault.opened(run_dir)
    operation.__enter__()
    (run_dir / "terraform.tfstate").write_text("newer", encoding="utf-8")

    with vault.opened(run_dir):
        assert read(run_dir)["terraform.tfstate"] == "newer"

    assert "terraform.tfstate" not in read(run_dir)


def test_opening_that_was_interrupted_is_done_again(vault, run_dir, monkeypatch):
    before = read(run_dir)
    vault.close(run_dir)

    def _die(*_file):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("adlab.service.vault.write_private_bytes", _die)
        with pytest.raises(KeyboardInterrupt), vault.opened(run_dir):
            pass
    assert (run_dir / SEALED_FILE).exists()

    with vault.opened(run_dir):
        assert read(run_dir) == before


def test_error_of_the_operation_is_not_hidden_by_the_vaults(vault, sealer, run_dir):
    def _operate():
        with vault.opened(run_dir):
            sealer.is_broken = True
            raise DeploymentError("stopped")

    with pytest.raises(DeploymentError, match="stopped") as failed:
        _operate()

    assert "still readable" in failed.value.__notes__[0]


@pytest.mark.parametrize("name", ["/etc/passwd", "../other/run.json", "run.json"])
def test_sealed_file_somebody_made_cannot_write_elsewhere(vault, run_dir, name):
    vault._write(run_dir, {name: b"x"})  # as somebody with the public key could

    with pytest.raises(ProviderError, match="does not belong"), vault.opened(run_dir):
        pass

    assert (run_dir / "run.json").read_text(encoding="utf-8") == "{}"


def test_the_controllers_key_seals_and_opens(tmp_path, monkeypatch):
    # An imitation of adlab-secrets, which takes and gives bytes that are no text.
    command = tmp_path / "adlab-secrets"
    command.write_text(
        '#!/bin/sh\n[ -e "$(dirname "$0")/broken" ] && { echo "no key" >&2; exit 1; }\n'
        'case "$1" in seal) base64 ;; unseal) base64 -d ;; esac\n'
    )
    command.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    content = bytes(range(256))

    sealed = AgeSecretStore().seal(content)

    assert sealed != content
    assert AgeSecretStore().unseal(sealed) == content
    (tmp_path / "broken").touch()
    with pytest.raises(ProviderError, match="seal failed: no key"):
        AgeSecretStore().seal(content)


# ── the operations ──────────────────────────────────────────────────────────────────────


@pytest.fixture
def deploy(backend):
    return lambda **choices: service.deploy_run(
        DeploymentRequest("AD-01", seed=82914, **choices), backend
    )


def list_names(lab):
    return {path.name for path in (lab.root / RUN_ID).iterdir()}


def list_text(lab):
    files = (path for path in (lab.root / RUN_ID).rglob("*") if path.is_file())
    return " ".join(path.read_text(encoding="utf-8", errors="replace") for path in files)


def test_deployed_run_keeps_nothing_readable(lab, deploy):
    deploy()

    assert list_names(lab) == PUBLIC
    for secret in (lab.BOOT_PASSWORD, "dsrm-Hunter2", "sam", "ipv4_address"):
        assert secret not in list_text(lab)
    assert list_readable_runs(lab.root) == ()


def test_failed_deployment_is_sealed_and_can_go_on(lab, deploy, backend):
    lab.errors["ad_ds"] = [ProviderError("the role failed")]
    with pytest.raises(DeploymentError):
        deploy()
    assert list_names(lab) <= PUBLIC

    assert service.resume_run(RUN_ID, backend).state is RunState.READY

    assert list_names(lab) == PUBLIC


def test_access_is_exported_from_a_sealed_run(lab, deploy, backend):
    deploy()

    handover = service.export_access(RUN_ID, KEY, backend)

    assert handover.account.password
    assert handover.account.password not in list_text(lab)


def test_run_is_destroyed_after_a_restart_in_the_middle_of_it(lab, deploy, backend):
    # Killed with everything readable, as when nothing can be sealed any more: the state has to be
    # found as it was left.
    lab.errors["ad_ds"] = [SystemExit("the power went off")]
    lab.on_playbook = lambda playbook: setattr(lab.sealer, "is_broken", playbook == "ad_ds")
    with pytest.raises(SystemExit):
        deploy()
    lab.sealer.is_broken = False
    assert "run.auto.tfvars.json" in list_names(lab)
    assert list_readable_runs(lab.root) == (RUN_ID,)

    service.destroy_run(RUN_ID, backend)

    assert lab.state is RunState.DESTROYED


def test_destroyed_run_keeps_its_record_and_the_evidence_only(lab, deploy, backend):
    deploy()

    service.destroy_run(RUN_ID, backend)

    assert list_names(lab) == PUBLIC - {SEALED_FILE}
    assert json.loads((lab.root / RUN_ID / "run.json").read_text())["state"] == "DESTROYED"


def test_run_that_could_not_be_destroyed_keeps_its_state_sealed(lab, deploy, backend):
    deploy()
    lab.errors["destroy"] = [ProviderError("the host refused")]

    with pytest.raises(DestructionError):
        service.destroy_run(RUN_ID, backend)

    assert list_names(lab) == PUBLIC
    service.destroy_run(RUN_ID, backend)
    assert lab.state is RunState.DESTROYED


def test_nothing_is_created_if_it_could_not_be_sealed_afterwards(lab, deploy):
    lab.sealer.is_broken = True

    with pytest.raises(ProviderError, match="no key"):
        deploy()

    assert lab.calls == []
    assert not (lab.root / RUN_ID).exists()
