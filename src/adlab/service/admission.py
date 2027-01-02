"""Whether a run can be made now, which is asked before anything is created."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.capacity import (
    Demand,
    NodeCapacity,
    Reservation,
    add_released,
    find_shortages,
    get_disk_reserve,
)
from adlab.engine.runs import RunRegistry
from adlab.errors import CapacityError, ImageError, ProviderError
from adlab.preflight import Verdict
from adlab.preflight.platform import PROBE_IMAGE
from adlab.providers.proxmox import build_api
from adlab.providers.proxmox_survey import ProxmoxSurvey
from adlab.service.image_catalog import check_images
from adlab.service.scenarios import load_installation
from adlab.settings import installation_path, runs_dir

if TYPE_CHECKING:
    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import RunSurvey
    from adlab.engine.runs import RunRecord
    from adlab.models import Installation

GUIDE = "docs/guides/proxmox-automation-account.md, Reading a node's memory"


@dataclass(frozen=True)
class Fit:
    """Whether a run fits this installation.

    Attributes:
        fits: ``None`` when nobody can tell.
        note: Why it does not, or why nobody can tell.
    """

    fits: bool | None
    note: str = ""


class Room:
    """What the nodes can give now, each one measured once, and the templates runs are made from.

    What the active run holds counts as free: a new run only ever takes its place.
    """

    def __init__(
        self, installation: Installation, survey: RunSurvey, active: RunRecord | None
    ) -> None:
        self._storage = installation.deployment.targets[0].storage
        self._policy = installation.resources.storage_policy
        self._probes = {node.name: node.probe_template for node in installation.resources.nodes}
        self._survey = survey
        self._held = {held.before.node: held for held in active.reservations} if active else {}
        self._measured: dict[str, NodeCapacity] = {}

    def reserve(self, run: CompiledRun) -> tuple[Reservation, ...]:
        """Set aside what a run needs on each node it uses.

        Args:
            run: The compiled run.

        Returns:
            The reservations, for the run's record.

        Raises:
            CapacityError: If a node lacks memory or storage for the run.
            ImageError: If a template it is made from is missing, altered or expired.
            ProviderError: If nobody can tell what a node has.
        """
        self._require_images(run)
        reservations: list[Reservation] = []
        problems: list[str] = []
        for load in run.loads:
            disks = tuple(vm.disk_gb for vm in run.vms if vm.node == load.node)
            demand = Demand(load.node, load.needed_mb, disks)
            capacity = self._measure(load.node)
            problems += find_shortages(demand, capacity, self._policy)
            disk = get_disk_reserve(demand, self._policy)
            reservations.append(
                Reservation(before=capacity, memory_mb=load.needed_mb, disk_gb=disk)
            )
        if problems:
            raise CapacityError("; ".join(problems))
        return tuple(reservations)

    def _require_images(self, run: CompiledRun) -> None:
        for load in run.loads:
            images = {
                vm.template.value: vm.template_vm_id for vm in run.vms if vm.node == load.node
            }
            images[PROBE_IMAGE] = self._probes[load.node]  # gate G2 clones it
            finding = check_images(images, load.node, self._survey)
            if finding.verdict is Verdict.FAIL:
                raise ImageError(finding.detail)

    def _measure(self, node: str) -> NodeCapacity:
        if node not in self._measured:
            self._measured[node] = self._ask(node)
        return self._measured[node]

    def _ask(self, node: str) -> NodeCapacity:
        try:
            memory = self._survey.get_memory(node)
            space = self._survey.get_storage(node, self._storage)
        except ProviderError as exc:
            msg = f"cannot measure {node}: {exc}; see {GUIDE}"
            raise ProviderError(msg) from exc
        if space is None or not space.accepts_disks:
            msg = f"{self._storage} on {node} is not an active storage for VM disks"
            raise ProviderError(msg)
        now = NodeCapacity(
            node=node,
            total_memory_mb=memory.total_mb,
            free_memory_mb=memory.available_mb,
            total_disk_gb=space.total_gb,
            free_disk_gb=space.free_gb,
        )
        held = self._held.get(node)
        if held is None:
            return now
        return add_released(now, before=held.before, memory_mb=held.memory_mb, disk_gb=held.disk_gb)


def require_room(run: CompiledRun, survey: RunSurvey | None = None) -> None:
    """Refuse a planned run that could not be deployed now.

    Args:
        run: The run, which fits the installation file already.
        survey: What measures the nodes; the installation's own if ``None``.

    Raises:
        CapacityError: If a node lacks memory or storage for the run.
        ImageError: If a template it is made from is missing, altered or expired.
        ProviderError: If nobody can tell what a node has.
        InstallationError: If the installation file is missing or invalid.
        RunError: If the active run's record is unusable.
    """
    installation = load_installation(installation_path())
    active = RunRegistry(runs_dir()).find_active()
    Room(installation, survey or ProxmoxSurvey(build_api()), active).reserve(run)


def check_room(run: CompiledRun, survey: RunSurvey | None = None) -> Fit:
    """Tell whether a planned run could be deployed now.

    Args:
        run: The run, which fits the installation file already.
        survey: What measures the nodes; the installation's own if ``None``.

    Returns:
        The answer, unknown where the nodes cannot be asked.

    Raises:
        InstallationError: If the installation file is missing or invalid.
        RunError: If the active run's record is unusable.
    """
    try:
        require_room(run, survey)
    except (CapacityError, ImageError) as exc:
        return Fit(fits=False, note=str(exc))
    except ProviderError as exc:
        return Fit(None, str(exc))
    return Fit(fits=True)
