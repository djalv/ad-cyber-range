"""AD Cyber Range — orchestrator for disposable Active Directory training instances.

This package is the *control plane* (`adlab`). It compiles scenario manifests into
Terraform/Ansible plans, reserves capacity, coordinates the run lifecycle, enforces
containment gates, and never runs on a vulnerable exercise machine.

Status: M0 (foundation). Most commands are interface stubs — see docs/roadmap.md.
"""

from adlab.__about__ import __version__

__all__ = ["__version__"]
