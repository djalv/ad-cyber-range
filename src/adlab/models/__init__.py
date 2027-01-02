"""Declarative contracts (Pydantic) shared by every layer.

This is the lowest layer: it imports nothing else from ``adlab`` except the shared kernel.
"""

from adlab.models.catalog import Catalog, Family, FamilyStatus
from adlab.models.diagnostic import Diagnostic, Operation, OperationResult, Remedy, Verdict
from adlab.models.engagement import Engagement
from adlab.models.family import (
    HARDENED_VARIANT,
    FamilyDefinition,
    FamilyVm,
    ImageTemplate,
    Segment,
)
from adlab.models.installation import Installation, Node, ProtectedHost
from adlab.models.report import Report
from adlab.models.scenario import (
    Assessment,
    Egress,
    Identity,
    ManifestVisibility,
    Mode,
    Placement,
    Policy,
    ResetStrategy,
    ScenarioManifest,
    Topology,
    TrainingLevel,
    level_of,
)

__all__ = [
    "HARDENED_VARIANT",
    "Assessment",
    "Catalog",
    "Diagnostic",
    "Egress",
    "Engagement",
    "Family",
    "FamilyDefinition",
    "FamilyStatus",
    "FamilyVm",
    "Identity",
    "ImageTemplate",
    "Installation",
    "ManifestVisibility",
    "Mode",
    "Node",
    "Operation",
    "OperationResult",
    "Placement",
    "Policy",
    "ProtectedHost",
    "Remedy",
    "Report",
    "ResetStrategy",
    "ScenarioManifest",
    "Segment",
    "Topology",
    "TrainingLevel",
    "Verdict",
    "level_of",
]
