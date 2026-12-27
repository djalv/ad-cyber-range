"""The student's access: it opens after the gates, for one key, and closes for certain."""

from base64 import b64encode

import pytest

from adlab import service
from adlab.engine.states import RunState
from adlab.errors import ProviderError, RunError
from adlab.service import DeploymentRequest
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
KEY = b64encode(b"student-" * 4).decode()
OTHER_KEY = b64encode(b"another-" * 4).decode()


@pytest.fixture
def ready(lab, backend):
    """A run whose gates all passed; the calls start again from none."""
    service.deploy_run(DeploymentRequest("AD-01", seed=82914), backend)
    lab.set_state("READY")
    lab.calls.clear()
    return lab


def test_exported_access_reaches_the_runs_networks_only(ready, backend):
    config = service.export_access(RUN_ID, KEY, backend)

    networks = ["10.29.10.0/24", "10.29.20.0/24", "10.29.30.0/24"]
    assert ready.student == (KEY, networks)
    assert f"AllowedIPs = {', '.join(networks)}\n" in config
    assert "Address = 10.220.0.10/32\n" in config
    assert "PublicKey = the-gateways-key\n" in config
    assert "Endpoint = 192.0.2.241:51820\n" in config
    assert ready.state is RunState.ACTIVE


@pytest.mark.usefixtures("ready")
def test_private_key_is_only_a_file_on_the_students_machine(backend):
    config = service.export_access(RUN_ID, KEY, backend)

    assert "PrivateKey" not in config
    assert "private-key /etc/wireguard/" in config


def test_controller_is_shut_out_before_the_student_gets_in(ready, backend):
    service.export_access(RUN_ID, KEY, backend)

    assert ready.calls == ["close admin path", "authorize"]


@pytest.mark.parametrize("state", ["VALIDATING", "FAILED", "QUARANTINED", "FINISHED"])
def test_access_never_opens_outside_a_run_that_passed(lab, backend, state):
    service.deploy_run(DeploymentRequest("AD-01"), backend)
    lab.calls.clear()
    lab.set_state(state)

    with pytest.raises(RunError, match=f"{state}.*gates"):
        service.export_access(RUN_ID, KEY, backend)

    assert lab.calls == []


def test_student_may_change_their_key(ready, backend):
    service.export_access(RUN_ID, KEY, backend)

    service.export_access(RUN_ID, OTHER_KEY, backend)

    assert ready.student[0] == OTHER_KEY
    assert ready.state is RunState.ACTIVE


@pytest.mark.parametrize(
    "key", ["", "short", KEY[:-1], f"{KEY}\nEndpoint = 192.0.2.9:1", KEY[:-2] + "!="]
)
def test_text_that_is_not_a_key_is_refused(ready, backend, key):
    with pytest.raises(RunError, match="WireGuard public key"):
        service.export_access(RUN_ID, key, backend)

    assert ready.calls == []


def test_access_that_opened_half_way_is_closed_again(ready, backend):
    ready.errors["authorize"] = [ProviderError("no answer")]

    with pytest.raises(ProviderError, match="no answer"):
        service.export_access(RUN_ID, KEY, backend)

    assert ready.student is None
    assert ready.state is RunState.READY


def test_student_does_not_get_in_while_the_admin_path_is_open(ready, backend):
    ready.errors["close admin path"] = [ProviderError("ADMIN_OPEN is still open")]

    with pytest.raises(ProviderError, match="still open"):
        service.export_access(RUN_ID, KEY, backend)

    assert ready.student is None
    assert "authorize" not in ready.calls


@pytest.mark.parametrize("state", ["ACTIVE", "FAILED", "QUARANTINED"])
def test_access_can_be_revoked_in_any_state(ready, backend, state):
    service.export_access(RUN_ID, KEY, backend)
    ready.set_state(state)

    service.revoke_access(RUN_ID, backend)

    assert ready.student is None


def test_revocation_that_is_not_certain_is_an_error(ready, backend):
    service.export_access(RUN_ID, KEY, backend)
    ready.errors["revoke"] = [ProviderError("RUN_ALLOWED is still open on the gateway")]

    with pytest.raises(ProviderError, match="still open"):
        service.revoke_access(RUN_ID, backend)


def test_unknown_run_has_no_access_to_revoke(lab, backend):
    with pytest.raises(RunError, match="no run"):
        service.revoke_access("lab-local-01-0404", backend)

    assert lab.calls == []
