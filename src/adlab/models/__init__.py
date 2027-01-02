"""Declarative contracts (Pydantic) shared by every layer.

This is the lowest layer: it imports nothing else from ``adlab`` except the shared kernel.
"""

from adlab.models.approval import Action, Approval, OperationRequest, RequestReceipt
from adlab.models.assistant import (
    AssistantAccess,
    AssistantCall,
    AssistantConsent,
    AssistantStatus,
)
from adlab.models.capabilities import Capabilities, ListedFamily, Machine, Requirements
from adlab.models.catalog import Catalog, Family, FamilyStatus
from adlab.models.diagnostic import (
    Diagnosis,
    Diagnostic,
    Operation,
    OperationResult,
    Preflight,
    RemediationOptions,
    Remedy,
    Retry,
    Verdict,
)
from adlab.models.engagement import Engagement
from adlab.models.family import (
    HARDENED_VARIANT,
    FamilyDefinition,
    FamilyVm,
    ImageTemplate,
    Segment,
)
from adlab.models.installation import Installation, Node, ProtectedHost
from adlab.models.planning import (
    Briefing,
    ConfigurationCheck,
    Cost,
    Plan,
    Profile,
    Recommendation,
)
from adlab.models.report import Report
from adlab.models.roles import Role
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
from adlab.models.session import DiagnosticBundle, SessionSummary

__all__ = [
    "HARDENED_VARIANT",
    "Action",
    "Approval",
    "Assessment",
    "AssistantAccess",
    "AssistantCall",
    "AssistantConsent",
    "AssistantStatus",
    "Briefing",
    "Capabilities",
    "Catalog",
    "ConfigurationCheck",
    "Cost",
    "Diagnosis",
    "Diagnostic",
    "DiagnosticBundle",
    "Egress",
    "Engagement",
    "Family",
    "FamilyDefinition",
    "FamilyStatus",
    "FamilyVm",
    "Identity",
    "ImageTemplate",
    "Installation",
    "ListedFamily",
    "Machine",
    "ManifestVisibility",
    "Mode",
    "Node",
    "Operation",
    "OperationRequest",
    "OperationResult",
    "Placement",
    "Plan",
    "Policy",
    "Preflight",
    "Profile",
    "ProtectedHost",
    "Recommendation",
    "RemediationOptions",
    "Remedy",
    "Report",
    "RequestReceipt",
    "Requirements",
    "ResetStrategy",
    "Retry",
    "Role",
    "ScenarioManifest",
    "Segment",
    "SessionSummary",
    "Topology",
    "TrainingLevel",
    "Verdict",
    "level_of",
]
