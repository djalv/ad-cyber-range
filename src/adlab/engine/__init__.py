"""Scenario Engine: manifest compilation, placement, and run lifecycle.

Terraform and Ansible remain responsible for their layers; the engine does not
reimplement them. It turns an operator selection into a traceable run with an explicit,
persisted state machine (see :mod:`adlab.engine.states`).
"""

from adlab.engine.states import RunState

__all__ = ["RunState"]
