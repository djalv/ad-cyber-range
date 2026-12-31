"""Declarative contracts (Pydantic) shared by every layer.

This is the lowest layer: it imports nothing else from ``adlab`` except the shared kernel.
"""

from adlab.models.catalog import Catalog, Family, FamilyStatus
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
    "Placement",
    "Policy",
    "ProtectedHost",
    "Report",
    "ResetStrategy",
    "ScenarioManifest",
    "Segment",
    "Topology",
    "TrainingLevel",
    "level_of",
]
