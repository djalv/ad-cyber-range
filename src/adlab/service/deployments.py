"""Use cases: deploy a run, resume one whose deployment stopped (ADR-0026) and reset one.

A deployment goes PLANNED -> PROVISIONING (Terraform) -> CONFIGURING (one playbook per phase) ->
VALIDATING (the gates) -> READY, and only then may the student's access be opened. Any failure
leaves the run FAILED, and every finished phase is a checkpoint a resumed deployment starts from.
"""

from __future__ import annotations

import secrets
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.compiler import compile_run
from adlab.engine.render import render_inventory, render_tfvars
from adlab.engine.runs import INVENTORY_FILE, LOGS_DIR, SECRETS_DIR, TFVARS_FILE, RunRegistry
from adlab.engine.states import RunState
from adlab.errors import (
    AdlabError,
    CompileError,
    ContainmentError,
    DeploymentError,
    GateError,
    HostsUnreachableError,
    ProviderError,
    RunError,
)
from adlab.models import HARDENED_VARIANT
from adlab.preflight import Verdict
from adlab.service.backends import build_backend
from adlab.service.destructions import destroy_run
from adlab.service.files import write_private
from adlab.service.gates import (
    GATES_FILE,
    HIDDEN_FAMILY_MODES,
    GateKeeper,
    describe_result,
    hide_evidence,
    load_gate_results,
    name_gate_playbook,
)
from adlab.service.identities import create_identities
from adlab.service.run_secrets import (
    load_or_create_artifact_ids,
    load_or_create_passwords,
    write_credentials,
)
from adlab.service.scenarios import load_installation, load_scenario
from adlab.service.steps import Steps
from adlab.settings import ANSIBLE_DIR, installation_path, runs_dir
from adlab.validation.gates import Gate, find_blockers

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import Log
    from adlab.engine.runs import RunRecord, RunWriter
    from adlab.models import FamilyDefinition, Installation, Mode, Placement, ScenarioManifest
    from adlab.service.backends import Backend
    from adlab.service.steps import StepListener
    from adlab.validation.gates import GateResult

CONTAINMENT_STEP = "containment"
PROVISIONING_STEP = "provisioning"
GATES_STEP = "gates"
QUARANTINE_STEP = "quarantine"
BOOTSTRAP_PHASE = "bootstrap"  # before a family's own phases, in every run
ADMIN_PASSWORDS_FILE = "admin-passwords.yml"
RANDOM_SEEDS = 1_000_000_000

# A Windows clone answers about two minutes after it starts, Windows 11 after one more restart.
HOST_ATTEMPTS = 45
HOST_RETRY_SECONDS = 20


@dataclass(frozen=True)
class DeploymentRequest:
    """What the operator chooses about a run (R02); ``None`` leaves it to the scenario.

    Attributes:
        scenario: The family's identifier, e.g. ``AD-01``.
        revision: The revision it must be at.
        seed: Seed of the run's names and people; random if ``None``.
        mode: Disclosure level.
        placement: How the VMs are spread over the nodes.
        variant: The exercise variant; the safe one unless another is chosen (ADR-0025).
    """

    scenario: str
    revision: int | None = None
    seed: int | None = None
    mode: Mode | None = None
    placement: Placement | None = None
    variant: str = HARDENED_VARIANT


@dataclass(frozen=True)
class DeployedRun:
    """What may be shown about a deployed run.

    Attributes:
        scenario: The family's identifier; ``None`` when the mode hides it.
        seed: The seed that repeats the run; ``None`` when the mode hides it.
        logs_dir: Directory with one log per phase.
        gates: The verdicts, without their evidence when the mode hides the scenario.
    """

    run_id: str
    mode: Mode
    scenario: str | None
    seed: int | None
    state: RunState
    logs_dir: Path
    gates: tuple[GateResult, ...]


def deploy_run(
    request: DeploymentRequest,
    backend: Backend | None = None,
    on_step: StepListener | None = None,
) -> DeployedRun:
    """Provision and configure a new run, up to its gates.

    Args:
        request: What the operator chose.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the name of each step that starts.

    Returns:
        The run, READY for its student.

    Raises:
        AdlabError: If the request is refused; nothing was created.
        DeploymentError: If the deployment stopped half-way; the run is FAILED.
    """
    manifest, family, installation = _load_request(request)
    backend = backend or build_backend()
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        run_id = registry.next_run_id(installation.installation_id)
        run = compile_run(run_id, manifest, family, installation, manifest.topology.placement)
        record = writer.create(run_id, manifest, request.variant)
        deployment = _Deployment(run, writer, registry.root / run_id, backend, on_step)
        return _describe(deployment.execute(record, manifest, family.phases), registry.root)


def resume_run(
    run_id: str, backend: Backend | None = None, on_step: StepListener | None = None
) -> DeployedRun:
    """Continue a deployment that failed or was interrupted, from its last finished phase.

    Args:
        run_id: The run to continue.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with the run's id and the name of each step that starts.

    Returns:
        The run, READY for its student.

    Raises:
        AdlabError: If the run cannot be resumed; nothing was changed.
        DeploymentError: If the deployment stopped again; the run is FAILED.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        if not record.is_resumable:
            msg = f"run '{run_id}' is {record.state.value} and cannot be resumed"
            raise RunError(msg)
        manifest, family = load_scenario(record.scenario)
        manifest = _apply_choices(manifest, _build_request(record))
        _require_playbooks(family)
        installation = load_installation(installation_path())
        run = compile_run(run_id, manifest, family, installation, record.placement)
        _require_same_definition(run, registry.root / run_id)
        backend = backend or build_backend()
        if record.state in {RunState.PROVISIONING, RunState.CONFIGURING}:
            # Its process died without a word: say so before starting over.
            record = writer.transition(run_id, RunState.FAILED, "interrupted")
        deployment = _Deployment(run, writer, registry.root / run_id, backend, on_step)
        return _describe(deployment.execute(record, manifest, family.phases), registry.root)


def reset_run(
    run_id: str, backend: Backend | None = None, on_step: StepListener | None = None
) -> DeployedRun:
    """Destroy a run and deploy the same exercise again (spec §4.1, "recreate").

    It is a new run, with its own id and passwords: the names, the people and the variant are the
    same, because the seed is.

    Args:
        run_id: The run to replace; one that is destroyed already is only deployed again.
        backend: The adapters; the installation's own if ``None``.
        on_step: Called with a run's id and the name of each step that starts.

    Returns:
        The new run, READY for its student.

    Raises:
        AdlabError: If the run could not be deployed again; nothing was destroyed.
        DestructionError: If the old run could not be destroyed; nothing was deployed.
        DeploymentError: If the deployment stopped half-way; the new run is FAILED.
    """
    record = RunRegistry(runs_dir()).get(run_id)
    request = _build_request(record)
    manifest, family, installation = _load_request(request)
    compile_run(run_id, manifest, family, installation, record.placement)  # does it still fit?
    backend = backend or build_backend()
    if record.state is not RunState.DESTROYED:
        destroy_run(run_id, backend, on_step)
    return deploy_run(request, backend, on_step)


class _Deployment:
    """One deployment in progress, with the installation lock held."""

    def __init__(
        self,
        run: CompiledRun,
        writer: RunWriter,
        run_dir: Path,
        backend: Backend,
        on_step: StepListener | None,
    ) -> None:
        self._run = run
        self._writer = writer
        self._run_dir = run_dir
        self._backend = backend
        self._steps = Steps(run_dir, backend.secrets, on_step)
        self._gates = GateKeeper(run, run_dir, backend, self._steps.mask)

    def execute(
        self, record: RunRecord, manifest: ScenarioManifest, phases: tuple[str, ...]
    ) -> RunRecord:
        """Take the run from where its record says it is to READY."""
        (self._run_dir / GATES_FILE).unlink(missing_ok=True)  # they described the run as it was
        write_private(self._run_dir / TFVARS_FILE, render_tfvars(self._run))
        write_private(self._run_dir / INVENTORY_FILE, render_inventory(self._run, self._run_dir))
        done = frozenset(record.completed_phases)
        if record.mode in HIDDEN_FAMILY_MODES:
            # A phase's name gives the theme away as much as the family's (spec §8.1).
            numbered = enumerate(phases, start=1)
            self._steps.labels = {name: f"phase {n} of {len(phases)}" for n, name in numbered}
        with self._closing_admin_path_on_failure():
            try:
                return self._advance(record, manifest, phases, done)
            except (AdlabError, OSError, KeyboardInterrupt) as exc:
                raise self._fail(exc) from exc

    def _advance(
        self,
        record: RunRecord,
        manifest: ScenarioManifest,
        phases: tuple[str, ...],
        done: frozenset[str],
    ) -> RunRecord:
        self._writer.transition(self._run.run_id, RunState.PROVISIONING)
        with self._steps.step(CONTAINMENT_STEP) as log:
            self._backend.gateway.open_admin_path()
            _require_pass(self._gates.judge_boundary(log), record.mode)
        self._provision(done)
        self._writer.transition(self._run.run_id, RunState.CONFIGURING)
        self._bootstrap(done, manifest)
        for phase in phases:
            if phase not in done:
                self._configure(phase, record.variant)
        self._writer.transition(self._run.run_id, RunState.VALIDATING)
        with self._steps.step(GATES_STEP) as log:
            _require_pass(self._gates.judge(record.variant, log), record.mode)
            self._backend.gateway.close_admin_path()
        return self._writer.transition(self._run.run_id, RunState.READY)

    @contextmanager
    def _closing_admin_path_on_failure(self) -> Iterator[None]:
        """Shut the controller out of the lab whatever stopped it, a bug or a full disk included."""
        try:
            yield
        except BaseException as exc:
            try:
                self._backend.gateway.close_admin_path()
            except AdlabError as left_open:
                exc.add_note(f"ADMIN_PATH may be open: {left_open}")
            raise

    def _provision(self, done: frozenset[str]) -> None:
        provisioner = self._backend.provisioner
        with self._steps.step(PROVISIONING_STEP) as log:
            rebuilt = provisioner.plan(self._run_dir, log)
            if done and rebuilt:
                # A new, empty VM would skip the phases its predecessor had finished.
                msg = (
                    f"{', '.join(sorted(rebuilt))} would be built again after the run was "
                    "configured; destroy the run and deploy it again"
                )
                raise ProviderError(msg)
            try:
                provisioner.apply(self._run_dir, log)
            finally:
                self._record_resources()

    def _record_resources(self) -> None:
        vms = self._backend.provisioner.list_vms(self._run_dir)
        self._writer.record_resources(self._run.run_id, vms)

    def _bootstrap(self, done: frozenset[str], manifest: ScenarioManifest) -> None:
        with self._steps.step(BOOTSTRAP_PHASE) as log:
            self._write_secrets(manifest)
            # Also when it is done already: the hosts may have been off since.
            self._wait_for_hosts(log)
            if BOOTSTRAP_PHASE in done:
                return
            self._backend.provisioner.remove_bootstrap_media(self._run.run_id, self._run.vms, log)
            self._wait_for_hosts(log)
            self._writer.complete_phase(self._run.run_id, BOOTSTRAP_PHASE)

    def _write_secrets(self, manifest: ScenarioManifest) -> None:
        credentials = self._backend.provisioner.get_credentials(self._run_dir)
        path = self._run_dir / SECRETS_DIR / ADMIN_PASSWORDS_FILE
        names = [vm.name for vm in self._run.vms]
        # On disk before any host gets one: a host whose password was lost could not be reached.
        admins = load_or_create_passwords(path, "adlab_admin_passwords", names)
        users = create_identities(manifest, self._run_dir)
        artifacts = load_or_create_artifact_ids(self._run_dir, names)
        write_credentials(self._run_dir, credentials)
        for values in (credentials.passwords, admins, users, artifacts):
            self._steps.mask.add(values.values())
        self._steps.mask.add([credentials.dsrm_password])

    def _wait_for_hosts(self, log: Log) -> None:
        """Repeat the bootstrap playbook until every host answers with its own password."""
        for attempt in range(1, HOST_ATTEMPTS + 1):
            try:
                self._backend.configurator.run_playbook(BOOTSTRAP_PHASE, self._run_dir, {}, log)
            except HostsUnreachableError as exc:
                if attempt == HOST_ATTEMPTS:
                    msg = f"{exc} after {attempt} attempts; is ADMIN_PATH on?"
                    raise HostsUnreachableError(msg) from exc
                time.sleep(HOST_RETRY_SECONDS)
            else:
                return

    def _configure(self, phase: str, variant: str) -> None:
        with self._steps.step(phase) as log:
            variables = {"adlab_variant": variant}
            self._backend.configurator.run_playbook(phase, self._run_dir, variables, log)
        self._writer.complete_phase(self._run.run_id, phase)

    def _fail(self, cause: BaseException) -> DeploymentError:
        # fail-closed (ADR-0012): access stays shut until the run is resumed or destroyed.
        detail = self._steps.describe_failure(cause)
        log_path = self._steps.log_path
        run_id = self._run.run_id
        if isinstance(cause, ContainmentError):
            self._writer.transition(run_id, RunState.QUARANTINED, detail)
            advice = f"{self._isolate()}\nclose the boundary, then: adlab destroy {run_id}"
        else:
            self._writer.transition(run_id, RunState.FAILED, detail)
            advice = f"continue with: adlab deploy --resume {run_id}"
        return DeploymentError(f"{detail}\nlog: {log_path}\n{advice}")

    def _isolate(self) -> str:
        """Power the run off: it can only be destroyed now, and something outside is exposed."""
        try:
            with self._steps.step(QUARANTINE_STEP) as log:
                self._backend.provisioner.power_off(self._run.run_id, log)
        except (AdlabError, OSError) as exc:
            reason = self._steps.mask.apply(str(exc))
            return f"QUARANTINED, but its VMs could not be powered off: {reason}"
        return "QUARANTINED, with its VMs powered off"


def _require_pass(results: tuple[GateResult, ...], mode: Mode) -> None:
    blockers = find_blockers(results)
    if not blockers:
        return
    message = "; ".join(map(describe_result, hide_evidence(blockers, mode)))
    leaks = any(result.gate is Gate.G2 and result.verdict is Verdict.FAIL for result in blockers)
    raise ContainmentError(message) if leaks else GateError(message)


def _load_request(
    request: DeploymentRequest,
) -> tuple[ScenarioManifest, FamilyDefinition, Installation]:
    """Load what a new run is made from, refusing a request that cannot be deployed."""
    manifest, family = load_scenario(request.scenario)
    manifest = _apply_choices(manifest, request)
    _require_variant(family, request.variant)
    _require_playbooks(family)
    return manifest, family, load_installation(installation_path())


def _build_request(record: RunRecord) -> DeploymentRequest:
    return DeploymentRequest(
        scenario=record.scenario,
        revision=record.revision,
        seed=record.seed,
        mode=record.mode,
        placement=record.placement,
        variant=record.variant,
    )


def _apply_choices(manifest: ScenarioManifest, request: DeploymentRequest) -> ScenarioManifest:
    if request.revision not in {None, manifest.revision}:
        msg = f"{manifest.scenario} is at revision {manifest.revision}, not {request.revision}"
        raise CompileError(msg)
    placement = request.placement or manifest.topology.placement
    return manifest.model_copy(
        update={
            "seed": secrets.randbelow(RANDOM_SEEDS) if request.seed is None else request.seed,
            "mode": request.mode or manifest.mode,
            "topology": manifest.topology.model_copy(update={"placement": placement}),
        }
    )


def _require_variant(family: FamilyDefinition, variant: str) -> None:
    if variant not in family.variants:
        known = ", ".join(family.variants)
        msg = f"{family.family} has no variant {variant!r}; it has {known}"
        raise CompileError(msg)


def _require_playbooks(family: FamilyDefinition) -> None:
    for name in (BOOTSTRAP_PHASE, *family.phases, name_gate_playbook(family.family)):
        path = ANSIBLE_DIR / "playbooks" / f"{name}.yml"
        if not path.exists():
            msg = f"{family.family}: there is no {path}"
            raise CompileError(msg)


def _require_same_definition(run: CompiledRun, run_dir: Path) -> None:
    path = run_dir / TFVARS_FILE
    if path.exists() and path.read_text(encoding="utf-8") != render_tfvars(run):
        msg = (
            f"run '{run.run_id}': its definition has changed since it was deployed (the "
            "repository or the installation file); destroy it and deploy it again"
        )
        raise RunError(msg)


def _describe(record: RunRecord, root: Path) -> DeployedRun:
    hidden = record.mode in HIDDEN_FAMILY_MODES  # spec §8.1
    return DeployedRun(
        run_id=record.run_id,
        mode=record.mode,
        scenario=None if hidden else record.scenario,
        seed=None if hidden else record.seed,
        state=record.state,
        logs_dir=root / record.run_id / LOGS_DIR,
        gates=load_gate_results(root / record.run_id, record.mode),
    )
