"""Containment gates and acceptance tests.

Two layers live here:

* ``manifest_check`` — static validation of scenario manifests against the JSON Schema
  plus the Pydantic cross-field invariants. Runs in CI and pre-commit; no infrastructure.
* containment gates (G0–G6, G2a–G2f) — runtime checks executed by the engine before a run
  is released to a student. See docs/acceptance-gates.md. (engine-side, M1+.)
"""
