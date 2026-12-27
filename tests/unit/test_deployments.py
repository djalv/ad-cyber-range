"""Deploying a run: its phases, its checkpoints, how it fails and how it resumes."""

import json
import stat

import pytest
import yaml

from adlab import service
from adlab.engine.ports import BootstrapCredentials
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import (
    CapacityError,
    CatalogError,
    CompileError,
    DeploymentError,
    HostsUnreachableError,
    ProviderError,
    RunError,
    RunLockedError,
)
from adlab.models import Mode
from adlab.service import DeploymentRequest
from adlab.service.deployments import HOST_ATTEMPTS, Backend

RUN_ID = "lab-local-01-0001"
PHASES = [
    "common",
    "ad_ds",
    "synthetic_identities",
    "domain_member",
    "service_accounts",
    "app_iis",
    "target_artifact",
    "scenario_ad01",
]
BOOT_PASSWORD = "Boot-Hunter2"  # noqa: S105  # a made-up value


class FakeLab:
    """Both ports over one imaginary lab; it records what the engine asked, in order."""

    def __init__(self, root):
        self.root = root
        self.calls = []
        self.vms = ()
        self.rebuilt = frozenset({"dc01", "app01", "ws01"})
        self.errors = {}  # the call -> the errors its next calls raise, in order
        self.variables = {}
        self.said = ""

    def _call(self, name, log=None):
        self.calls.append(name)
        if log is not None:
            log.write(f"{name} {self.said}")
        if self.errors.get(name):
            raise self.errors[name].pop(0)

    def plan(self, run_dir, log):
        self.definition = json.loads((run_dir / "run.auto.tfvars.json").read_text())
        self._call("plan", log)
        return self.rebuilt

    def apply(self, run_dir, log):  # noqa: ARG002  # the port's signature
        self.vms = ("app01", "dc01")  # what a failure half-way leaves
        self._call("apply", log)
        self.vms = ("app01", "dc01", "ws01")
        self.rebuilt = frozenset()

    def list_vms(self, run_dir):  # noqa: ARG002
        return self.vms

    def get_credentials(self, run_dir):  # noqa: ARG002
        return BootstrapCredentials(dict.fromkeys(self.vms, BOOT_PASSWORD), "dsrm-Hunter2")

    def remove_bootstrap_media(self, run_id, vms, log):
        assert run_id == RUN_ID
        assert [vm.name for vm in vms] == ["dc01", "app01", "ws01"]
        self._call("remove media", log)

    def run_playbook(self, playbook, run_dir, variables, log):
        self.variables = dict(variables)
        self.secret_files = sorted(path.name for path in (run_dir / "secrets").iterdir())
        self._call(playbook, log)

    @property
    def state(self):
        return self.record.state

    @property
    def record(self):
        return RunRegistry(self.root).get(RUN_ID)


@pytest.fixture
def lab(tmp_path, monkeypatch, valid_installation):
    """An installation with an empty registry and an imaginary lab; waiting takes no time."""
    path = tmp_path / "installation.yaml"
    path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setattr("adlab.service.deployments.time.sleep", lambda _seconds: None)
    return FakeLab(tmp_path / "runs")


@pytest.fixture
def backend(lab):
    return Backend(provisioner=lab, configurator=lab, secrets=("api-Hunter2",))


def deploy(backend, **options):
    return service.deploy_run(DeploymentRequest("AD-01", **options), backend)


# ── a complete deployment ───────────────────────────────────────────────────────────────


def test_deployment_runs_every_phase_in_order_and_stops_before_the_gates(lab, backend):
    run = deploy(backend)

    assert run.run_id == RUN_ID
    assert lab.calls == ["plan", "apply", "bootstrap", "remove media", "bootstrap", *PHASES]
    assert run.state is lab.state is RunState.VALIDATING
    assert [entry.state.value for entry in lab.record.history] == [
        "PLANNED",
        "PROVISIONING",
        "CONFIGURING",
        "VALIDATING",
    ]


def test_deployment_records_what_it_owns_and_what_it_finished(lab, backend):
    deploy(backend)

    assert lab.record.resources == ("qemu/1001", "qemu/1002", "qemu/1003")
    assert lab.record.completed_phases == ("bootstrap", *PHASES)


def test_operator_hears_about_each_step(backend):
    steps = []

    service.deploy_run(DeploymentRequest("AD-01"), backend, lambda *step: steps.append(step))

    assert steps == [(RUN_ID, step) for step in ("provisioning", "bootstrap", *PHASES)]


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_steps_do_not_name_the_theme_in_the_modes_that_hide_it(backend, mode):
    steps = []

    service.deploy_run(
        DeploymentRequest("AD-01", mode=mode), backend, lambda _run_id, step: steps.append(step)
    )

    numbered = [f"phase {number} of {len(PHASES)}" for number in range(1, len(PHASES) + 1)]
    assert steps == ["provisioning", "bootstrap", *numbered]


def test_variant_reaches_ansible_and_is_the_safe_one_by_default(lab, backend):
    deploy(backend)

    assert lab.variables == {"adlab_variant": "hardened"}


def test_chosen_variant_is_applied(lab, backend):
    deploy(backend, variant="default")

    assert lab.variables == {"adlab_variant": "default"}


# ── what the operator chooses ───────────────────────────────────────────────────────────


def test_given_seed_decides_the_run(lab, backend):
    run = deploy(backend, seed=82914)

    assert run.seed == 82914
    assert lab.definition["dns_domain"] == "polaris.test"  # the domain AD-01's own seed gives


def test_seed_is_random_unless_given(lab, backend, monkeypatch):
    drawn = iter([7, 8])
    monkeypatch.setattr("adlab.service.deployments.secrets.randbelow", lambda _limit: next(drawn))

    assert deploy(backend).seed == 7
    assert lab.record.seed == 7


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_seed_and_family_are_never_returned_in_the_modes_that_hide_them(lab, backend, mode):
    run = deploy(backend, mode=mode, seed=82914)

    assert (run.seed, run.scenario) == (None, None)
    assert lab.record.mode is mode


def test_revision_the_repository_does_not_have_is_refused(lab, backend):
    with pytest.raises(CompileError, match="AD-01 is at revision 1, not 2"):
        deploy(backend, revision=2)

    assert lab.calls == []


def test_current_revision_is_accepted(backend):
    assert deploy(backend, revision=1).state is RunState.VALIDATING


def test_unknown_variant_is_refused_with_the_known_ones(lab, backend):
    with pytest.raises(CompileError, match="no variant 'defualt'; it has default, hardened"):
        deploy(backend, variant="defualt")

    assert lab.calls == []


def test_unknown_family_is_refused(backend):
    with pytest.raises(CatalogError, match="AD-99"):
        service.deploy_run(DeploymentRequest("AD-99"), backend)


def test_run_that_does_not_fit_is_never_registered(lab, backend, monkeypatch, tmp_path):
    small = {"name": "pve01", "ram_gb": 8, "reserved_gb": 4}
    small["templates"] = {"ws2022-core": 9001, "win11-ent": 9011}
    path = tmp_path / "small.yaml"
    document = {"installation_id": "lab-local-01", "resources": {"nodes": [small]}}
    path.write_text(yaml.safe_dump(document), encoding="utf-8")
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(path))

    with pytest.raises(CapacityError):
        deploy(backend)

    assert RunRegistry(lab.root).find_active() is None


def test_phase_without_a_playbook_is_refused_before_anything_is_created(
    lab, backend, monkeypatch, tmp_path
):
    monkeypatch.setattr("adlab.service.deployments.ANSIBLE_DIR", tmp_path)

    with pytest.raises(CompileError, match=r"phase 'bootstrap' has no .*bootstrap\.yml"):
        deploy(backend)

    assert lab.calls == []


def test_missing_credentials_are_reported_before_a_run_exists(lab, monkeypatch):
    for name in ("PROXMOX_VE_ENDPOINT", "PROXMOX_VE_API_TOKEN"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ProviderError, match="PROXMOX_VE_ENDPOINT"):
        service.deploy_run(DeploymentRequest("AD-01"))

    assert RunRegistry(lab.root).find_active() is None


def test_second_operation_is_refused_while_one_runs(lab, backend):
    with RunRegistry(lab.root).writing(), pytest.raises(RunLockedError):
        deploy(backend)


# ── secrets ─────────────────────────────────────────────────────────────────────────────


def test_secrets_are_owner_only_and_ready_before_the_first_playbook(lab, backend):
    lab.errors["bootstrap"] = [ProviderError("stop here")]
    with pytest.raises(DeploymentError):
        deploy(backend)

    secrets = lab.root / RUN_ID / "secrets"
    assert lab.secret_files == ["admin-passwords.yml", "credentials.yml", "identity-passwords.yml"]
    assert stat.S_IMODE(secrets.stat().st_mode) == 0o700
    assert {stat.S_IMODE(path.stat().st_mode) for path in secrets.iterdir()} == {0o600}


def test_two_runs_of_one_seed_never_share_a_password(tmp_path, monkeypatch, lab, backend):
    deploy(backend, seed=1)
    monkeypatch.setenv("ADLAB_RUNS_DIR", str(tmp_path / "other"))
    deploy(backend, seed=1)

    for name in ("admin-passwords.yml", "identity-passwords.yml"):
        first, second = (
            (root / RUN_ID / "secrets" / name).read_text(encoding="utf-8")
            for root in (lab.root, tmp_path / "other")
        )
        assert first != second


def test_every_phase_has_its_log_and_no_log_holds_a_secret(lab, backend):
    lab.said = f"{BOOT_PASSWORD} dsrm-Hunter2 api-Hunter2"

    run = deploy(backend)

    logs = {path.name: path.read_text(encoding="utf-8") for path in run.logs_dir.iterdir()}
    assert set(logs) == {f"{name}.log" for name in ("provisioning", "bootstrap", *PHASES)}
    assert "common" in logs["common.log"]
    # The VMs' passwords exist only after Terraform has made them.
    assert "api-Hunter2" not in "".join(logs.values())
    assert all("Hunter2" not in text for name, text in logs.items() if name != "provisioning.log")


# ── failures ────────────────────────────────────────────────────────────────────────────


def test_failed_apply_records_what_was_created(lab, backend):
    lab.errors["apply"] = [ProviderError("terraform apply failed: no space")]

    with pytest.raises(DeploymentError) as caught:
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert lab.record.resources == ("qemu/1001", "qemu/1002")
    message = str(caught.value)
    assert "provisioning: terraform apply failed: no space" in message
    assert str(lab.root / RUN_ID / "logs" / "provisioning.log") in message
    assert f"adlab deploy --resume {RUN_ID}" in message


def test_failed_phase_fails_the_run_and_says_why_in_the_events(lab, backend):
    lab.errors["ad_ds"] = [ProviderError(f"refused {BOOT_PASSWORD}")]

    with pytest.raises(DeploymentError) as caught:
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert lab.record.completed_phases == ("bootstrap", "common")
    event = (lab.root / RUN_ID / "events.jsonl").read_text(encoding="utf-8").splitlines()[-1]
    assert json.loads(event)["detail"] == "ad_ds: refused ********"
    assert BOOT_PASSWORD not in str(caught.value)


def test_interrupted_deployment_fails_the_run(lab, backend):
    lab.errors["common"] = [KeyboardInterrupt()]

    with pytest.raises(DeploymentError, match="common: interrupted"):
        deploy(backend)

    assert lab.state is RunState.FAILED


def test_full_disk_fails_the_run_instead_of_leaving_it_half_way(lab, backend):
    lab.errors["common"] = [OSError(28, "No space left on device")]

    with pytest.raises(DeploymentError, match=r"common: .*No space left"):
        deploy(backend)

    assert lab.state is RunState.FAILED


def test_hosts_that_are_still_booting_are_waited_for(lab, backend):
    lab.errors["bootstrap"] = [HostsUnreachableError("no answer from ws01")] * 3

    assert deploy(backend).state is RunState.VALIDATING
    assert lab.calls.count("bootstrap") == 5


def test_hosts_that_never_answer_point_at_the_admin_path(lab, backend):
    lab.errors["bootstrap"] = [HostsUnreachableError("no answer from ws01")] * HOST_ATTEMPTS

    with pytest.raises(DeploymentError, match=r"no answer from ws01.*ADMIN_PATH"):
        deploy(backend)

    assert lab.calls.count("bootstrap") == HOST_ATTEMPTS


def test_host_lost_after_the_bootstrap_is_a_failure(lab, backend):
    lab.errors["common"] = [HostsUnreachableError("no answer from ws01")]

    with pytest.raises(DeploymentError, match="common: no answer from ws01"):
        deploy(backend)


# ── resuming ────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def failed(lab, backend):
    """A run that failed in ``ad_ds``; the calls start again from none."""
    lab.errors["ad_ds"] = [ProviderError("refused")]
    with pytest.raises(DeploymentError):
        deploy(backend, seed=82914, variant="default")
    lab.calls.clear()
    return lab


def test_resumed_deployment_skips_the_phases_already_applied(failed, backend):
    run = service.resume_run(RUN_ID, backend)

    # The hosts may have been restarted, so they are waited for again; their drive is gone.
    assert failed.calls == ["plan", "apply", "bootstrap", *PHASES[1:]]
    assert run.state is failed.state is RunState.VALIDATING
    assert failed.variables == {"adlab_variant": "default"}


def test_resumed_deployment_keeps_the_seed_and_the_passwords(failed, backend):
    secrets = failed.root / RUN_ID / "secrets"
    before = {path.name: path.read_text(encoding="utf-8") for path in secrets.iterdir()}

    run = service.resume_run(RUN_ID, backend)

    assert run.seed == 82914
    assert {path.name: path.read_text(encoding="utf-8") for path in secrets.iterdir()} == before


def test_deployment_killed_half_way_can_be_resumed(failed, backend):
    # No code ran at the end: the record still says CONFIGURING.
    path = failed.root / RUN_ID / "run.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document["history"].pop()
    document["state"] = "CONFIGURING"
    path.write_text(json.dumps(document), encoding="utf-8")

    service.resume_run(RUN_ID, backend)

    states = [entry.state.value for entry in failed.record.history]
    assert states[2:] == ["CONFIGURING", "FAILED", "PROVISIONING", "CONFIGURING", "VALIDATING"]


def test_run_that_was_only_planned_can_be_resumed(lab, backend, monkeypatch):
    with monkeypatch.context() as broken:
        broken.setattr("adlab.service.deployments.render_inventory", interrupt)
        with pytest.raises(KeyboardInterrupt):
            deploy(backend)
    assert lab.state is RunState.PLANNED

    assert service.resume_run(RUN_ID, backend).state is RunState.VALIDATING


def interrupt(*_args):
    raise KeyboardInterrupt


def test_finished_deployment_is_not_resumed(lab, backend):
    deploy(backend)
    lab.calls.clear()

    with pytest.raises(RunError, match="VALIDATING and cannot be resumed"):
        service.resume_run(RUN_ID, backend)

    assert lab.calls == []


def test_configured_vm_that_vanished_is_never_silently_rebuilt(failed, backend):
    # A new, empty VM would skip the phases its predecessor had completed.
    failed.rebuilt = frozenset({"ws01", "app01"})

    with pytest.raises(DeploymentError, match=r"app01, ws01 .*destroy the run"):
        service.resume_run(RUN_ID, backend)

    assert "apply" not in failed.calls
    assert failed.state is RunState.FAILED


def test_vm_that_failed_to_be_created_is_rebuilt(lab, backend):
    lab.errors["apply"] = [ProviderError("no space")]
    with pytest.raises(DeploymentError):
        deploy(backend)

    assert service.resume_run(RUN_ID, backend).state is RunState.VALIDATING


def test_run_whose_definition_changed_is_not_resumed(failed, backend, tmp_path):
    # A pull or an edited installation file would make Terraform replace the VMs.
    path = tmp_path / "installation.yaml"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    document["resources"]["nodes"][0]["templates"]["win11-ent"] = 9012
    path.write_text(yaml.safe_dump(document), encoding="utf-8")

    with pytest.raises(RunError, match="definition has changed"):
        service.resume_run(RUN_ID, backend)

    assert failed.calls == []
