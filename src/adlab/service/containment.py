"""Gate G2 in practice: create a run's containment probes, ask them, and always remove them."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

from adlab.engine.ownership import find_foreign
from adlab.engine.render import render_probe_tfvars
from adlab.engine.runs import PRIVATE_DIR, TFVARS_FILE
from adlab.errors import AdlabError, ProviderError
from adlab.service.files import write_private
from adlab.validation.containment import check_containment, plan_packets

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import Log, ProbeReport, Provisioner
    from adlab.engine.probes import Probe
    from adlab.service.backends import Backend
    from adlab.validation.gates import GateResult

PROBES_DIR = "probes"  # their own definition, state and key, apart from the run's


def judge_containment(
    run: CompiledRun, run_dir: Path, backend: Backend, probes: Sequence[Probe], log: Log
) -> tuple[GateResult, ...]:
    """Judge gate G2 from some of the run's segments.

    Args:
        run: The compiled run.
        run_dir: The run's directory.
        backend: The adapters.
        probes: The probes to use; at least one.
        log: Where the tools' output goes.

    Returns:
        The verdicts. A test that broke half-way blocks, and an open way it had found still counts.
    """
    reports: dict[int, ProbeReport] = {}
    bridge, problems = None, []
    try:
        try:
            directory = _create_probes(run, run_dir, backend, probes, log)
            for probe in probes:
                planned = plan_packets(run, probe.vlan_id).values()
                packets = [packet for check in planned for packet in check]
                reports[probe.vlan_id] = backend.prober.probe(probe.address.ip, directory, packets)
            bridge = backend.provisioner.get_lab_bridge(probes[0].node)
        finally:
            remove_probes(run.run_id, run_dir, backend.provisioner, log)
    except (AdlabError, OSError) as exc:
        problems.append(str(exc))
    return check_containment(run, reports, bridge, problems)


def _create_probes(
    run: CompiledRun, run_dir: Path, backend: Backend, probes: Sequence[Probe], log: Log
) -> Path:
    """Create the probes, once the ones of an interrupted test are gone; return their directory."""
    remove_probes(run.run_id, run_dir, backend.provisioner, log)
    directory = run_dir / PROBES_DIR
    directory.mkdir(mode=PRIVATE_DIR)
    public_key = backend.prober.create_key(directory)
    write_private(directory / TFVARS_FILE, render_probe_tfvars(run, probes, public_key))
    backend.provisioner.plan(directory, log)
    backend.provisioner.apply(directory, log)
    return directory


def remove_probes(run_id: str, run_dir: Path, provisioner: Provisioner, log: Log) -> None:
    """Destroy the probes a run still has, with their key.

    Args:
        run_id: The run's identifier.
        run_dir: The run's directory.
        provisioner: What created them.
        log: Where the tools' output goes.

    Raises:
        ProviderError: If they cannot be destroyed or are not the run's any more.
    """
    directory = run_dir / PROBES_DIR
    if not directory.exists():
        return
    if (directory / TFVARS_FILE).exists():
        destroy_own_vms(run_id, directory, provisioner, log)
    try:
        shutil.rmtree(directory)
    except OSError as exc:
        msg = f"cannot delete {directory}: {exc}"
        raise ProviderError(msg) from exc


def destroy_own_vms(run_id: str, state_dir: Path, provisioner: Provisioner, log: Log) -> None:
    """Destroy every VM of a state, unless one of them belongs to somebody else by now.

    Args:
        run_id: The run whose tag every VM must carry.
        state_dir: Directory of the definition and the state.
        provisioner: What created them.
        log: Where the tools' output goes.

    Raises:
        ProviderError: If one is not the run's any more, and then nothing is touched, or if the
            destruction fails.
    """
    provisioner.plan_destruction(state_dir, log)
    held = provisioner.list_vms(state_dir)
    foreign = find_foreign(held, provisioner.take_inventory(held).items, run_id)
    if foreign:
        msg = f"{', '.join(foreign)} in its state: not this run's any more, nothing touched"
        raise ProviderError(msg)
    provisioner.apply(state_dir, log)
