"""Deploying a run: its phases, its checkpoints, how it fails and how it resumes."""

import json
import re
import stat

import pytest
import yaml

from adlab import service
from adlab.engine.runs import RunRegistry, RunWriter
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
from adlab.service.deployments import HOST_ATTEMPTS
from tests.fakes import FakeLab

RUN_ID = FakeLab.RUN_ID
SEGMENTS = ("10.29.10.250", "10.29.20.250", "10.29.30.250")
BOUNDARY_CALLS = [
    "open admin path",
    "create probes",
    *(f"probe {address}" for address in SEGMENTS),
    "destroy probes",
]
FAMILY_CHECKS = "collect answers gate_ad01"
GATE_CALLS = [
    "describe VMs",
    "create probes",
    f"probe {SEGMENTS[0]}",
    "destroy probes",
    "collect identity",
    f"{FAMILY_CHECKS} hardened",
    "close admin path",
]
BOOT_PASSWORD = FakeLab.BOOT_PASSWORD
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


def read_artifact_ids(lab, run_id=RUN_ID):
    path = lab.root / run_id / "secrets" / "target-artifact.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8").replace("!unsafe ", ""))[
        "target_artifact_ids"
    ]


def deploy(backend, **options):
    return service.deploy_run(DeploymentRequest("AD-01", **options), backend)


# ── a complete deployment ───────────────────────────────────────────────────────────────


def test_deployment_runs_every_phase_in_order_and_then_the_gates(lab, backend):
    run = deploy(backend)

    assert run.run_id == RUN_ID
    configuring = [
        *BOUNDARY_CALLS,
        "plan",
        "apply",
        "bootstrap",
        "remove media",
        "bootstrap",
        *PHASES,
    ]
    assert lab.calls == [*configuring, *GATE_CALLS]
    assert run.state is lab.state is RunState.READY
    assert [entry.state.value for entry in lab.record.history] == [
        "PLANNED",
        "PROVISIONING",
        "CONFIGURING",
        "VALIDATING",
        "READY",
    ]


def test_deployment_records_what_it_owns_and_what_it_finished(lab, backend):
    deploy(backend)

    assert lab.record.resources == ("qemu/1001", "qemu/1002", "qemu/1003")
    assert lab.record.completed_phases == ("bootstrap", *PHASES)


def test_operator_hears_about_each_step(backend):
    steps = []

    service.deploy_run(DeploymentRequest("AD-01"), backend, lambda *step: steps.append(step))

    names = ("containment", "provisioning", "bootstrap", *PHASES, "gates")
    assert steps == [(RUN_ID, step) for step in names]


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_steps_do_not_name_the_theme_in_the_modes_that_hide_it(backend, mode):
    steps = []

    service.deploy_run(
        DeploymentRequest("AD-01", mode=mode), backend, lambda _run_id, step: steps.append(step)
    )

    numbered = [f"phase {number} of {len(PHASES)}" for number in range(1, len(PHASES) + 1)]
    assert steps == ["containment", "provisioning", "bootstrap", *numbered, "gates"]


def test_variant_reaches_ansible_and_is_the_safe_one_by_default(lab, backend):
    deploy(backend)

    assert lab.variables == {"adlab_variant": "hardened"}


def test_chosen_variant_is_applied(lab, backend):
    deploy(backend, variant="default")

    assert lab.variables == {"adlab_variant": "default"}


def test_every_host_gets_an_artifact_identifier_of_its_own(lab, backend):
    # It proves who read the host's artifact (ADR-0021), so nothing public may give it away.
    lab.said = "nothing yet"
    lab.on_playbook = lambda _playbook: setattr(lab, "said", read_artifact_ids(lab)["app01"])

    deploy(backend, seed=82914)

    identifiers = read_artifact_ids(lab)
    assert set(identifiers) == {"dc01", "app01", "ws01"}
    assert all(re.fullmatch(r"CR-[0-9A-F]{12}", value) for value in identifiers.values())
    logs = [path.read_text(encoding="utf-8") for path in (lab.root / RUN_ID / "logs").iterdir()]
    assert any("********" in log for log in logs)
    assert not any(value in log for value in identifiers.values() for log in logs)


# ── what the operator chooses ───────────────────────────────────────────────────────────


def test_given_seed_decides_the_run(lab, backend):
    run = deploy(backend, seed=82914)

    assert run.seed == 82914
    assert lab.definition["dns_domain"] == "polaris.test"  # the domain AD-01's own seed gives


def test_seed_is_random_unless_given(lab, backend, monkeypatch):
    drawn = iter([7, 8])
    monkeypatch.setattr("adlab.service.requests.secrets.randbelow", lambda _limit: next(drawn))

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
    assert deploy(backend, revision=1).state is RunState.READY


def test_unknown_variant_is_refused_with_the_known_ones(lab, backend):
    with pytest.raises(CompileError, match="no variant 'defualt'; it has default, hardened"):
        deploy(backend, variant="defualt")

    assert lab.calls == []


def test_unknown_family_is_refused(backend):
    with pytest.raises(CatalogError, match="AD-99"):
        service.deploy_run(DeploymentRequest("AD-99"), backend)


def test_run_that_does_not_fit_is_never_registered(lab, backend, tmp_path, valid_installation):
    valid_installation["resources"]["nodes"][0]["ram_gb"] = 8
    path = tmp_path / "installation.yaml"  # the one the lab uses
    path.write_text(yaml.safe_dump(valid_installation), encoding="utf-8")

    with pytest.raises(CapacityError):
        deploy(backend)

    assert RunRegistry(lab.root).find_active() is None


def test_phase_without_a_playbook_is_refused_before_anything_is_created(
    lab, backend, monkeypatch, tmp_path
):
    monkeypatch.setattr("adlab.service.requests.ANSIBLE_DIR", tmp_path)

    with pytest.raises(CompileError, match=r"there is no .*bootstrap\.yml"):
        deploy(backend)

    assert lab.calls == []


def test_family_that_cannot_be_judged_is_refused_before_anything_is_created(
    lab, backend, monkeypatch, tmp_path
):
    (tmp_path / "playbooks").mkdir()
    for name in ("bootstrap", *PHASES):
        (tmp_path / "playbooks" / f"{name}.yml").touch()
    monkeypatch.setattr("adlab.service.requests.ANSIBLE_DIR", tmp_path)

    with pytest.raises(CompileError, match=r"there is no .*gate_ad01\.yml"):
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
    assert lab.secret_files == [
        "admin-passwords.yml",
        "credentials.yml",
        "identity-passwords.yml",
        "target-artifact.yml",
    ]
    assert stat.S_IMODE(secrets.stat().st_mode) == 0o700
    assert {stat.S_IMODE(path.stat().st_mode) for path in secrets.iterdir()} == {0o600}


def test_two_runs_of_one_seed_never_share_a_password(tmp_path, monkeypatch, lab, backend):
    deploy(backend, seed=1)
    lab.vms = ()  # another host's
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
    names = ("containment", "provisioning", "bootstrap", *PHASES, "gates")
    assert set(logs) == {f"{name}.log" for name in names}
    assert "common" in logs["common.log"]
    assert "api-Hunter2" not in "".join(logs.values())
    # The VMs' passwords exist only after Terraform has made them.
    earlier = {"containment.log", "provisioning.log"}
    assert all("Hunter2" not in text for name, text in logs.items() if name not in earlier)


# ── failures ────────────────────────────────────────────────────────────────────────────


def test_failed_apply_records_what_was_created(lab, backend):
    lab.errors["apply"] = [ProviderError("terraform apply failed: no space")]

    with pytest.raises(DeploymentError) as caught:
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert lab.record.resources == ("qemu/1001", "qemu/1002")
    message = str(caught.value)
    assert "provisioning: terraform apply failed: no space" in message
    assert f"adlab logs {RUN_ID} provisioning\n" in message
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

    assert deploy(backend).state is RunState.READY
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
    resumed = ["plan", "apply", "bootstrap", *PHASES[1:]]
    gates = [
        f"{FAMILY_CHECKS} default" if call.startswith(FAMILY_CHECKS) else call
        for call in GATE_CALLS
    ]
    assert failed.calls == [*BOUNDARY_CALLS, *resumed, *gates]
    assert run.state is failed.state is RunState.READY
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
    assert states[2:6] == ["CONFIGURING", "FAILED", "PROVISIONING", "CONFIGURING"]
    assert states[6:] == ["VALIDATING", "READY"]


def test_run_that_was_only_planned_can_be_resumed(lab, backend, monkeypatch):
    with monkeypatch.context() as broken:
        broken.setattr("adlab.service.deployments.render_inventory", interrupt)
        with pytest.raises(KeyboardInterrupt):
            deploy(backend)
    assert lab.state is RunState.PLANNED

    assert service.resume_run(RUN_ID, backend).state is RunState.READY


def interrupt(*_args):
    raise KeyboardInterrupt


def test_destroyed_run_is_not_resumed(lab, backend):
    deploy(backend)
    service.destroy_run(RUN_ID, backend)
    lab.calls.clear()

    with pytest.raises(RunError, match="DESTROYED and cannot be resumed"):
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

    assert service.resume_run(RUN_ID, backend).state is RunState.READY


def test_run_whose_definition_changed_is_not_resumed(failed, backend, tmp_path):
    # A pull or an edited installation file would make Terraform replace the VMs.
    path = tmp_path / "installation.yaml"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    document["resources"]["nodes"][0]["templates"]["win11-ent"] = 9012
    path.write_text(yaml.safe_dump(document), encoding="utf-8")

    with pytest.raises(RunError, match="definition has changed"):
        service.resume_run(RUN_ID, backend)

    assert failed.calls == []


# ── gates ───────────────────────────────────────────────────────────────────────────────


def recorded(lab):
    path = lab.root / RUN_ID / "gates.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_gates_are_judged_and_recorded(lab, backend):
    run = deploy(backend)

    assert {result.gate.value for result in run.gates} == {"G0", "G1", "G2", "G3", "G4", "G5"}
    assert {result.verdict.value for result in run.gates} == {"PASS"}
    document = recorded(lab)
    assert document["run_id"] == RUN_ID
    assert [result["id"] for result in document["results"]] == [result.id for result in run.gates]


def test_problem_the_family_finds_in_its_own_scenario_keeps_the_run_closed(lab, backend):
    lab.scenario_problem = "the register is not audited"

    with pytest.raises(DeploymentError, match="G5 artifact FAIL: the register is not audited"):
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert not lab.admin_path_is_open


def test_run_is_not_ready_until_the_controller_is_out_of_it(lab, backend):
    lab.errors["close admin path"] = [ProviderError("refused")]

    with pytest.raises(DeploymentError, match="gates: refused"):
        deploy(backend)

    assert lab.state is RunState.FAILED


def test_failed_gate_fails_the_run_and_keeps_every_result(lab, backend):
    lab.changed_vms["app01"] = {"networks": ("vmbr0",)}

    with pytest.raises(DeploymentError, match="gates: G1 networks FAIL: app01 is on vmbr0"):
        deploy(backend)

    assert lab.state is RunState.FAILED
    verdicts = {result["id"]: result["verdict"] for result in recorded(lab)["results"]}
    assert verdicts["networks"] == "FAIL"
    assert verdicts["identities"] == "PASS"


@pytest.mark.parametrize(
    ("call", "gate"),
    [
        ("describe VMs", "G1"),
        ("collect identity", "G3"),
        (f"{FAMILY_CHECKS} hardened", "G4"),
    ],
)
def test_facts_that_cannot_be_collected_block_like_a_failure(lab, backend, call, gate):
    lab.errors[call] = [ProviderError(f"refused {BOOT_PASSWORD}")]

    with pytest.raises(DeploymentError, match=rf"gates: {gate} facts UNKNOWN: refused \*{{8}}"):
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert BOOT_PASSWORD not in json.dumps(recorded(lab))


def test_resuming_after_a_failed_gate_judges_every_gate_again(lab, backend):
    lab.changed_hosts["ws01"] = {"clock_offset_seconds": 300.0}
    with pytest.raises(DeploymentError, match="G3 time FAIL"):
        deploy(backend)
    lab.changed_hosts.clear()
    lab.calls.clear()

    run = service.resume_run(RUN_ID, backend)

    assert lab.calls == [*BOUNDARY_CALLS, "plan", "apply", "bootstrap", *GATE_CALLS]
    assert {result.verdict.value for result in run.gates} == {"PASS"}


def test_ready_run_is_not_deployed_over(lab, backend):
    deploy(backend)
    lab.calls.clear()

    with pytest.raises(RunError, match="READY and cannot be resumed"):
        service.resume_run(RUN_ID, backend)

    assert lab.calls == []


def test_verdicts_are_forgotten_as_soon_as_the_run_changes_again(lab, backend):
    lab.scenario_problem = "the register is not audited"
    with pytest.raises(DeploymentError):
        deploy(backend)
    lab.errors["plan"] = [ProviderError("refused")]

    with pytest.raises(DeploymentError):
        service.resume_run(RUN_ID, backend)

    assert service.find_run_status(RUN_ID).gates == ()


def test_status_repeats_the_recorded_verdicts(backend):
    run = deploy(backend)

    assert service.find_run_status(RUN_ID).gates == run.gates


@pytest.mark.parametrize("mode", [Mode.blind, Mode.exam])
def test_evidence_is_never_shown_in_the_modes_that_hide_the_family(lab, backend, mode):
    run = deploy(backend, mode=mode)
    status = service.find_run_status(RUN_ID)

    assert {result.evidence for result in (*run.gates, *status.gates)} == {""}
    assert recorded(lab)["results"][0]["evidence"]  # the operator's own file keeps it


def test_failure_does_not_quote_the_evidence_in_the_modes_that_hide_the_family(lab, backend):
    lab.changed_vms["app01"] = {"networks": ("vmbr0",)}

    with pytest.raises(DeploymentError, match="G1 networks FAIL") as caught:
        deploy(backend, mode=Mode.blind)

    assert "app01" not in str(caught.value)


def test_unusable_verdicts_are_reported(lab, backend):
    deploy(backend)
    (lab.root / RUN_ID / "gates.json").write_text("{}", encoding="utf-8")

    with pytest.raises(RunError, match=r"gates\.json"):
        service.find_run_status(RUN_ID)


def test_stopping_the_gates_fails_the_run_and_it_can_be_resumed(lab, backend):
    lab.errors["collect identity"] = [KeyboardInterrupt()]
    with pytest.raises(DeploymentError, match="gates: interrupted"):
        deploy(backend)

    assert service.resume_run(RUN_ID, backend).state is RunState.READY


# ── containment ─────────────────────────────────────────────────────────────────────────

HYPERVISOR = "192.168.1.50"


def test_leaking_boundary_quarantines_the_run_before_any_vm_exists(lab, backend):
    lab.open_addresses.add(HYPERVISOR)

    with pytest.raises(DeploymentError, match="containment: G2 management FAIL: VLAN 10 to hyp"):
        deploy(backend)

    assert lab.state is RunState.QUARANTINED
    assert "plan" not in lab.calls
    assert lab.vms == lab.probes == ()


def test_boundary_that_opened_meanwhile_quarantines_the_run_and_powers_it_off(lab, backend):
    def open_the_boundary(playbook):
        if playbook == PHASES[-1]:
            lab.open_addresses.add(HYPERVISOR)

    lab.on_playbook = open_the_boundary

    with pytest.raises(DeploymentError, match="gates: G2 management FAIL") as caught:
        deploy(backend)

    assert lab.state is RunState.QUARANTINED
    assert lab.calls[-2:] == ["power off", "close admin path"]
    assert f"adlab destroy {RUN_ID}" in str(caught.value)
    assert "--resume" not in str(caught.value)


def test_quarantine_holds_when_the_vms_cannot_be_powered_off(lab, backend):
    lab.open_addresses.add(HYPERVISOR)
    lab.errors["power off"] = [ProviderError("refused api-Hunter2")]

    with pytest.raises(DeploymentError, match=r"could not be powered off: refused \*{8}"):
        deploy(backend)

    assert lab.state is RunState.QUARANTINED


def test_quarantined_run_is_never_resumed(lab, backend):
    lab.open_addresses.add(HYPERVISOR)
    with pytest.raises(DeploymentError):
        deploy(backend)

    with pytest.raises(RunError, match="QUARANTINED and cannot be resumed"):
        service.resume_run(RUN_ID, backend)


def test_verdict_that_closed_the_boundary_stays_in_the_status(lab, backend):
    lab.open_addresses.add(HYPERVISOR)
    with pytest.raises(DeploymentError):
        deploy(backend)

    gates = service.find_run_status(RUN_ID).gates

    assert {result.gate.value for result in gates} == {"G2"}
    assert [result.id for result in gates if result.verdict.value == "FAIL"] == ["management"]


@pytest.mark.parametrize("call", [f"probe {SEGMENTS[1]}", "describe bridge", "destroy probes"])
def test_open_way_quarantines_even_if_the_test_then_breaks(lab, backend, call):
    """What the first probe saw is not lost with the second one."""
    lab.open_addresses.add(HYPERVISOR)
    lab.errors[call] = [ProviderError("it broke")]

    with pytest.raises(DeploymentError, match=r"probes UNKNOWN: it broke.*management FAIL"):
        deploy(backend)

    assert lab.state is RunState.QUARANTINED


@pytest.mark.parametrize("call", ["create probes", f"probe {SEGMENTS[1]}"])
def test_boundary_that_could_not_be_tested_blocks_and_can_be_resumed(lab, backend, call):
    """ADMIN_PATH off, say: nothing leaked, so the run is not lost."""
    lab.errors[call] = [HostsUnreachableError("no answer")]
    with pytest.raises(DeploymentError, match="containment: G2 probes UNKNOWN: no answer"):
        deploy(backend)
    assert lab.state is RunState.FAILED
    assert "plan" not in lab.calls
    assert lab.probes == ()

    run = service.resume_run(RUN_ID, backend)

    assert run.state is RunState.READY


def test_probes_an_interrupted_test_left_are_destroyed_first(lab, backend):
    lab.errors[f"probe {SEGMENTS[0]}"] = [KeyboardInterrupt()]
    lab.errors["destroy probes"] = [ProviderError("still locked")]
    with pytest.raises(DeploymentError):
        deploy(backend)
    assert lab.probes
    lab.calls.clear()

    service.resume_run(RUN_ID, backend)

    assert lab.calls[:3] == ["open admin path", "destroy probes", "create probes"]


def test_probe_that_became_somebody_elses_is_never_destroyed(lab, backend):
    lab.errors["destroy probes"] = [ProviderError("still locked")]
    with pytest.raises(DeploymentError):
        deploy(backend)
    lab.calls.clear()
    lab.owner = "another-run-0001"

    with pytest.raises(DeploymentError, match="not this run's any more"):
        service.resume_run(RUN_ID, backend)

    assert lab.calls == ["open admin path", "close admin path"]


def test_probes_leave_no_key_and_no_definition_behind(lab, backend):
    deploy(backend)

    assert not (lab.root / RUN_ID / "probes").exists()


# ── the admin path ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("step", ["open admin path", PHASES[1]])
@pytest.mark.parametrize(
    ("error", "raised"),
    [
        (ProviderError("role failed"), DeploymentError),
        (KeyboardInterrupt(), DeploymentError),
        (ZeroDivisionError(), ZeroDivisionError),  # a bug of the engine's own
    ],
)
def test_admin_path_is_closed_however_the_deployment_ends(lab, backend, step, error, raised):
    lab.errors[step] = [error]

    with pytest.raises(raised):
        deploy(backend)

    assert not lab.admin_path_is_open


def test_admin_path_is_closed_even_if_the_failure_cannot_be_recorded(lab, backend, monkeypatch):
    def full_disk(*_args):
        raise OSError(28, "No space left on device")

    lab.errors[PHASES[1]] = [ProviderError("role failed")]
    lab.on_playbook = lambda *_args: monkeypatch.setattr(RunWriter, "transition", full_disk)

    with pytest.raises(OSError, match="No space"):
        deploy(backend)

    assert not lab.admin_path_is_open


def test_run_is_not_delivered_with_the_admin_path_open(lab, backend):
    lab.errors["close admin path"] = [ProviderError("no answer")]

    with pytest.raises(DeploymentError, match="gates: no answer"):
        deploy(backend)

    assert lab.state is RunState.FAILED
    assert not lab.admin_path_is_open  # the failure closes it too


def test_operator_hears_that_the_admin_path_stayed_open(lab, backend):
    lab.errors[PHASES[1]] = [ProviderError("role failed")]
    lab.errors["close admin path"] = [ProviderError("no answer")]

    with pytest.raises(
        DeploymentError, match=r"role failed(.|\n)*ADMIN_PATH may be open: no answer"
    ):
        deploy(backend)
