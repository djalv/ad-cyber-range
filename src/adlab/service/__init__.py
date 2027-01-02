"""Application service: the use cases every interface (CLI, TUI, MCP) calls.

This layer composes domain functions with infrastructure adapters and the repository
defaults from :mod:`adlab.settings`. It owns no presentation: interfaces render its results.
Interfaces must call this layer instead of reaching into the domain (enforced by
import-linter, see ``pyproject.toml``).
"""

from adlab.engine.compiler import CompiledRun
from adlab.engine.installer import Change
from adlab.engine.runs import StepRun
from adlab.preflight import Check
from adlab.scoring.facts import Fact
from adlab.service.access import Handover, StudentAccount, export_access, revoke_access
from adlab.service.admission import Fit, check_room
from adlab.service.approvals import (
    OpenRequest,
    approve_request,
    find_request,
    request_operation,
    run_approved,
)
from adlab.service.assistant_access import (
    describe_exposure,
    disable_assistant,
    enable_assistant,
    find_assistant_status,
    limit_key,
    may_request,
    record_call,
    require_assistant,
)
from adlab.service.briefings import find_briefing
from adlab.service.capabilities import describe_capabilities, describe_requirements
from adlab.service.catalog import check_fit, list_families
from adlab.service.configuration import (
    STUDENT_TUNNEL,
    InstallationAnswers,
    InstallationResult,
    ProtectedMachine,
    draft_configuration,
    install_configuration,
    require_replaceable,
    save_configuration,
)
from adlab.service.debriefs import Debrief, prepare_debrief
from adlab.service.deployments import DeployedRun, deploy_run, reset_run, resume_run
from adlab.service.destructions import DestroyedRun, destroy_run
from adlab.service.diagnostics import (
    collect_diagnostics,
    describe_error,
    find_health,
    find_operation,
    get_remediation_options,
    run_preflight,
)
from adlab.service.engagements import finish_run
from adlab.service.environment import check_environment, environment_ready
from adlab.service.exports import Export, ExportManifest, export_evidence
from adlab.service.gateway import (
    GatewayTools,
    apply_gateway,
    open_gateway,
    plan_gateway,
    restore_gateway,
)
from adlab.service.identities import IdentitiesResult, write_identities
from adlab.service.images import (
    ListedImage,
    get_removable_image,
    list_images,
    remove_image,
)
from adlab.service.installer import (
    InstallationPlan,
    InstallerTools,
    apply_installation,
    describe_change,
    open_installer,
    plan_installation,
)
from adlab.service.manifests import validate_manifests
from adlab.service.operator_secrets import (
    OPERATOR_SECRETS,
    OperatorSecret,
    list_missing_secrets,
    store_secrets,
)
from adlab.service.options import ACCESS_WAYS, FIREWALL_MODES, TOPOLOGIES, Option
from adlab.service.planning import (
    check_configuration,
    create_plan,
    find_plan,
    recommend_profile,
)
from adlab.service.plans import plan_run
from adlab.service.remediation import Remediation, open_remediation, retest_run
from adlab.service.reports import FactSheet, Retest, submit_report
from adlab.service.requests import DeploymentRequest
from adlab.service.reviews import ReviewSheet, prepare_review, send_review
from adlab.service.run_logs import RunLog, list_run_logs, read_run_log
from adlab.service.runs import (
    Outcome,
    PastRun,
    RunStatus,
    StudentAccess,
    find_run_status,
    list_past_runs,
)
from adlab.service.sessions import build_bundle, summarize_session, write_bundle
from adlab.service.switches import next_run
from adlab.service.uninstall import apply_uninstallation, plan_uninstallation
from adlab.service.upgrade import apply_upgrade, plan_upgrade
from adlab.service.wizard import (
    Proposal,
    Step,
    SuggestedMachine,
    Suggestion,
    choose_access,
    choose_firewall,
    choose_network,
    choose_node,
    choose_provider,
    choose_resources,
    propose_installation,
    suggest_answers,
)
from adlab.validation.gates import GateResult
from adlab.validation.manifest_check import ManifestResult

__all__ = [
    "ACCESS_WAYS",
    "FIREWALL_MODES",
    "OPERATOR_SECRETS",
    "STUDENT_TUNNEL",
    "TOPOLOGIES",
    "Change",
    "Check",
    "CompiledRun",
    "Debrief",
    "DeployedRun",
    "DeploymentRequest",
    "DestroyedRun",
    "Export",
    "ExportManifest",
    "Fact",
    "FactSheet",
    "Fit",
    "GateResult",
    "GatewayTools",
    "Handover",
    "IdentitiesResult",
    "InstallationAnswers",
    "InstallationPlan",
    "InstallationResult",
    "InstallerTools",
    "ListedImage",
    "ManifestResult",
    "OpenRequest",
    "OperatorSecret",
    "Option",
    "Outcome",
    "PastRun",
    "Proposal",
    "ProtectedMachine",
    "Remediation",
    "Retest",
    "ReviewSheet",
    "RunLog",
    "RunStatus",
    "Step",
    "StepRun",
    "StudentAccess",
    "StudentAccount",
    "SuggestedMachine",
    "Suggestion",
    "apply_gateway",
    "apply_installation",
    "apply_uninstallation",
    "apply_upgrade",
    "approve_request",
    "build_bundle",
    "check_configuration",
    "check_environment",
    "check_fit",
    "check_room",
    "choose_access",
    "choose_firewall",
    "choose_network",
    "choose_node",
    "choose_provider",
    "choose_resources",
    "collect_diagnostics",
    "create_plan",
    "deploy_run",
    "describe_capabilities",
    "describe_change",
    "describe_error",
    "describe_exposure",
    "describe_requirements",
    "destroy_run",
    "disable_assistant",
    "draft_configuration",
    "enable_assistant",
    "environment_ready",
    "export_access",
    "export_evidence",
    "find_assistant_status",
    "find_briefing",
    "find_health",
    "find_operation",
    "find_plan",
    "find_request",
    "find_run_status",
    "finish_run",
    "get_remediation_options",
    "get_removable_image",
    "install_configuration",
    "limit_key",
    "list_families",
    "list_images",
    "list_missing_secrets",
    "list_past_runs",
    "list_run_logs",
    "may_request",
    "next_run",
    "open_gateway",
    "open_installer",
    "open_remediation",
    "plan_gateway",
    "plan_installation",
    "plan_run",
    "plan_uninstallation",
    "plan_upgrade",
    "prepare_debrief",
    "prepare_review",
    "propose_installation",
    "read_run_log",
    "recommend_profile",
    "record_call",
    "remove_image",
    "request_operation",
    "require_assistant",
    "require_replaceable",
    "reset_run",
    "restore_gateway",
    "resume_run",
    "retest_run",
    "revoke_access",
    "run_approved",
    "run_preflight",
    "save_configuration",
    "send_review",
    "store_secrets",
    "submit_report",
    "suggest_answers",
    "summarize_session",
    "validate_manifests",
    "write_bundle",
    "write_identities",
]
