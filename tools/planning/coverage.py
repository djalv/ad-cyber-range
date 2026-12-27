"""Where the plan covers the specification: every section, gate, criterion, command and family.

The workbook prints this table as its "Spec coverage" sheet, and ``tests/tools/test_plan.py`` reads
the specification's own sources to prove that no section or numbered criterion is missing here.
Days before the open plan are given by number, the others by key.
"""

from dataclasses import dataclass

from tools.planning import plan
from tools.planning.families import (
    ADVANCED_FAMILIES,
    ECHO,
    FUNDAMENTAL_FAMILIES,
    INTERMEDIATE_FAMILIES,
    LEVIATHAN,
    RAGNAROK,
    SPECIALIST_FAMILIES,
    VAULT,
    WATCHTOWER,
)


@dataclass(frozen=True)
class Requirement:
    """One thing the specification asks for, and the days that deliver it.

    Attributes:
        ref: Its reference in the specification: ``"§13.6"``, ``"N-02"``, ``"adlab deploy"``.
        text: What it asks for, in a few words.
        days: The days that deliver it, by key or by number; empty when none has to.
        note: Why no day is needed, or what the reader should know.
    """

    ref: str
    text: str
    days: tuple[str | int, ...] = ()
    note: str = ""

    def numbers(self) -> list[int]:
        """The days as plan day numbers, in order.

        Returns:
            Day numbers.
        """
        return sorted(plan.day_number(d) if isinstance(d, str) else d for d in self.days)


_ALL_FAMILIES = [
    ECHO,
    *FUNDAMENTAL_FAMILIES,
    VAULT,
    *INTERMEDIATE_FAMILIES,
    *ADVANCED_FAMILIES,
    LEVIATHAN,
    WATCHTOWER,
    *SPECIALIST_FAMILIES,
    RAGNAROK,
]
_INSTALLER = (
    "installer-discovery",
    "installer-proxmox",
    "installer-gateway",
    "installer-policy",
    "installer-images",
    "installer-tui",
    "installer-resume",
)
_AWS = (
    "aws-account",
    "aws-preflight",
    "aws-network",
    "aws-gateway",
    "aws-images",
    "aws-provider",
    "aws-ttl",
    "aws-containment",
    "aws-pilots",
)
_ASSISTANT = (
    "mcp-contracts",
    "mcp-server",
    "mcp-planning",
    "mcp-setup",
    "mcp-operations",
    "mcp-acceptance",
)

SECTIONS = [
    Requirement("§1.1", "Project requirements R01 to R08", ("release-1.0.0",), "Row by row below."),
    Requirement(
        "§1.2",
        "Limits of the first version",
        (),
        "Public multi-tenant service, hybrid identity and real credentials stay out of scope.",
    ),
    Requirement("§2.1", "Components and responsibility boundaries", (5, 7, 17, 20, 33, "deploy")),
    Requirement(
        "§2.2",
        "Two clusters, two nodes, and the single, distributed and blue-green modes",
        (
            "node-inventory",
            "node-cluster",
            "node-trunk",
            "targets-contract",
            "targets-distributed",
            "blue-green-switch",
        ),
    ),
    Requirement(
        "§2.3",
        "Address block per instance, lab segments and containment, IPv6 included",
        (8, 9, 33, "gate-containment", "telemetry-collector", "level-specialist"),
    ),
    Requirement(
        "§2.4",
        "Protected administrative layer, state and ownership before destroying",
        (6, 7, "destroy", "state-protection"),
    ),
    Requirement(
        "§3.1",
        "Base images: verified, generalized, versioned and never replaced in silence",
        (13, 14, 15, 16, "installer-images", "image-refresh-1", "linux-image"),
    ),
    Requirement(
        "§3.2",
        "Provisioning: a plan before the apply, and state per run",
        (17, 19, "deploy", "targets-state"),
    ),
    Requirement(
        "§3.3",
        "Configuration: ordered roles, readiness checks, reusable capabilities",
        (20, 21, 24, "level-intermediate", "role-pki", "level-advanced"),
    ),
    Requirement(
        "§4.1",
        "The operator's interface: plan, status, failures, reset and next",
        ("deploy", "destroy", "commands"),
    ),
    Requirement(
        "§4", "The run's states, from PLANNED to DESTROYED", (31, "deploy", "destroy", "retest")
    ),
    Requirement("§4.2", "Repository organization", (2, 3)),
    Requirement(
        "§5.1",
        "Declarative contract, seed and three approved variants per family",
        (
            33,
            "engagement",
            "variants-fundamental-1",
            "variants-fundamental-2",
            "variants-intermediate-1",
            "variants-intermediate-2",
            "variants-advanced-1",
            "variants-advanced-2",
            "variants-specialist-1",
            "variants-specialist-2",
        ),
    ),
    Requirement(
        "§5.2",
        "Four levels with their own size and duration",
        ("level-intermediate", "level-advanced", "level-specialist", "level-specialist-data"),
    ),
    Requirement("§6.1", "Fundamental catalog, AD-01 to AD-08", ("release-0.2.0",)),
    Requirement("§6.2", "Intermediate catalog, AD-09 to AD-16", ("release-0.3.0",)),
    Requirement("§6.3", "Advanced catalog, AD-17 to AD-24", ("mecm-site", "release-0.4.0")),
    Requirement("§6.4", "Specialist catalog, AD-25 to AD-32", ("AD-30-report", "release-0.5.0")),
    Requirement(
        "§7.1",
        "Capacity per node and per pool, with the worst case reserved",
        (18, 33, "admission", "node-capacity", "capacity-decision"),
    ),
    Requirement(
        "§7.2",
        "Installation inventory and daily operation",
        ("installer-discovery", "doctor", "metrics"),
        "The Sunday reviews rotate the operation's checks.",
    ),
    Requirement("§8.1", "The six training modes", ("engagement", "modes", "purple-mode")),
    Requirement("§8.2", "Evaluation rubric", ("report", "reviewer", "calibration")),
    Requirement(
        "§8.3",
        "Evidence registers, retention, telemetry and the replay",
        ("modes", "telemetry-collector", "telemetry-agents", "purple-mode"),
    ),
    Requirement(
        "§9",
        "Gates as machine-readable results, CI, human pilots and regression by affected family",
        (3, "gates-core", "ad01-e2e", "regression"),
        "Each family is piloted by its own training.",
    ),
    Requirement(
        "§9.1",
        "Failures, recovery and the emergency procedure",
        ("deploy", "destroy", "gate-containment", "m1-acceptance"),
    ),
    Requirement(
        "§10.1",
        "Decision records and small, reviewed changes",
        (2, 3, "final-acceptance"),
        "Each day that decides something writes its ADR.",
    ),
    Requirement(
        "§10.2",
        "Distribution: instructions, matrix, licenses and honest status",
        ("beginner-guide", "instructor-guide", "licensing", "release-pipeline"),
    ),
    Requirement("§12.1", "Minimum and recommended hardware", (1, "beginner-guide")),
    Requirement(
        "§12.2",
        "Support criterion: only what was tested",
        (16, "targets-acceptance", "release-pipeline"),
    ),
    Requirement(
        "§12.3",
        "Sizing by level and role, and a resource manifest per scenario",
        (18, "admission", "level-intermediate", "capacity-decision"),
    ),
    Requirement(
        "§12.4",
        "Proxmox targets: single, distributed, blue-green and several runs",
        (
            "node-templates",
            "targets-contract",
            "targets-state",
            "targets-images",
            "targets-routing",
            "targets-distributed",
            "scheduler",
        ),
    ),
    Requirement("§12.5", "Native deployment on AWS", _AWS),
    Requirement(
        "§12.6",
        "VPN and firewall as a mandatory boundary, and a remote station",
        (8, 9, 10, 12, "access", "remote-station"),
    ),
    Requirement(
        "§12.7",
        "One identity per student, the order of opening and closing, incidents",
        ("access", "engagement", "m1-acceptance", "vpn-backends"),
    ),
    Requirement(
        "§12.8",
        "AWS costs, licenses and certification per backend",
        ("aws-account", "aws-preflight", "aws-ttl", "aws-pilots", "licensing"),
    ),
    Requirement("§12.9", "References", (), "Reading list."),
    Requirement(
        "§13.1",
        "Default choices and the status of each combination",
        ("installer-tui", "aws-pilots", "vpn-backends", "release-pipeline"),
    ),
    Requirement("§13.2", "WireGuard: addressing, issue, expiry and revocation", (10, "access")),
    Requirement(
        "§13.3",
        "Access backends behind one contract: Tailscale and Headscale",
        ("vpn-backends", "tailscale", "tailscale-acceptance", "headscale"),
    ),
    Requirement(
        "§13.4", "OPNsense automation and its bootstrap", ("installer-gateway", "gateway-update")
    ),
    Requirement("§13.5", "Policies applied in six phases, with recovery", ("installer-policy",)),
    Requirement("§13.6", "Interactive installer and discovery", _INSTALLER),
    Requirement(
        "§13.7",
        "Declarative installation contract, targets and profiles",
        (33, "doctor", "targets-contract", "beginner-guide"),
    ),
    Requirement(
        "§13.8",
        "The full command set, structured output, locks and resumption",
        (31, "commands", "installer-resume", "blue-green"),
    ),
    Requirement(
        "§13.9",
        "The consolidated roadmap, M0 to M6",
        (
            16,
            "release-0.1.0",
            "targets-acceptance",
            "aws-pilots",
            "headscale",
            "release-0.5.0",
            "release-1.0.0",
        ),
    ),
    Requirement(
        "§13.10",
        "Installation and network criteria, and publication",
        ("m1-acceptance", "beginner-guide", "release-pipeline"),
    ),
    Requirement("§13.11", "References", (), "Reading list."),
    Requirement(
        "§14.1",
        "A local MCP server as the first integration",
        ("mcp-server",),
        "The remote plugin and an embedded assistant are later options, never a release condition.",
    ),
    Requirement(
        "§14.2",
        "One-way authority: client, adapter, service, engine",
        ("mcp-contracts", "mcp-server"),
    ),
    Requirement("§14.3", "Assistant setup, status and disable", ("mcp-setup",)),
    Requirement(
        "§14.4",
        "The assistant's operations and the approval outside the model",
        ("mcp-server", "mcp-planning", "mcp-operations"),
    ),
    Requirement(
        "§14.5",
        "Preflight with stable identifiers that nothing can reclassify",
        ("doctor", "admission", "mcp-contracts"),
    ),
    Requirement("§14.6", "Checkpoints, bounded retries and recovery", ("deploy", "mcp-acceptance")),
    Requirement(
        "§14.7",
        "Sanitized data and the separation of Blind and Exam content",
        ("mcp-contracts", "mcp-planning", "modes"),
    ),
    Requirement("§14.8", "The operating model of a session", ("mcp-acceptance",)),
    Requirement("§14.9", "Diagnostic bundle and community support", ("mcp-acceptance", "metrics")),
    Requirement("§14.10", "The assistant's delivery and acceptance", _ASSISTANT),
    Requirement("§14.11", "References", (), "Reading list."),
    Requirement("§15.1", "An engagement contract per run", (26, "engagement")),
    Requirement("§15.2", "Ending the engagement", ("engagement",)),
    Requirement("§15.3", "Evidence the lab can verify", ("report",)),
    Requirement("§15.4", "Retesting the fix", ("retest",)),
    Requirement("§15.5", "Background activity", ("background",)),
    Requirement("§15.6", "The AI reviewer and the simulated debrief", ("reviewer", "calibration")),
    Requirement("§15.7", "Securing the reviewer", ("reviewer",)),
    Requirement("§15.8", "Calibration", ("calibration",)),
    Requirement("§15.9", "ADRs 0019 to 0022", (1, 6), "Accepted and in docs/adr/."),
    Requirement("§15.10", "Engagement and reviewer criteria", ("report", "retest", "reviewer")),
    Requirement("§15.11", "Increments M1-C and M1-D", ("calibration",)),
]

CRITERIA = [
    Requirement(
        "R01", "Provision and remove an instance from one interface", ("deploy", "destroy")
    ),
    Requirement(
        "R02",
        "Choose family, revision, seed, mode and target",
        ("deploy", "engagement", "targets-contract"),
    ),
    Requirement("R03", "No student access until everything is validated", ("access", "ad01-e2e")),
    Requirement("R04", "Exercise traffic away from real networks", (9, "gate-containment")),
    Requirement(
        "R05", "A known state by recreation or a validated snapshot", ("destroy", "snapshots")
    ),
    Requirement(
        "R06",
        "Briefing, manifest, secrets and evidence kept apart",
        (26, "engagement", "modes"),
    ),
    Requirement("R07", "A record of every run", (31, "state-protection", "metrics")),
    Requirement(
        "R08",
        "One host, one or more clusters, and AWS EC2",
        ("node-cluster", "targets-acceptance", "aws-pilots"),
    ),
    Requirement("G0", "Contract", ("gates-core", "admission")),
    Requirement("G1", "Infrastructure", ("gates-core",)),
    Requirement("G2", "Containment", ("gate-containment",)),
    Requirement("G2a", "Routes", ("gate-containment", "aws-containment")),
    Requirement("G2b", "VPN", (12, "access", "vpn-backends")),
    Requirement("G2c", "Egress", ("gate-containment", "access", "aws-containment")),
    Requirement("G2d", "Edge", ("gate-containment", "aws-containment")),
    Requirement("G2e", "Failure and kill switch", ("access", "aws-containment")),
    Requirement("G2f", "Cleanup", ("destroy", "aws-ttl", "aws-containment")),
    Requirement("G3", "Identity", ("gates-core", "level-advanced")),
    Requirement("G4", "Services", ("ad01-e2e",)),
    Requirement("G5", "Curriculum", ("ad01-e2e",), "Every lab day runs it for its family."),
    Requirement("G6", "Lifecycle", ("destroy", "ad01-e2e")),
    Requirement("I-01", "Install on a clean environment", (*_INSTALLER, "m1-acceptance")),
    Requirement("I-02", "Bad CIDR or short resources", ("doctor", "m1-acceptance")),
    Requirement(
        "I-03", "Install twice", ("installer-proxmox", "installer-policy", "m1-acceptance")
    ),
    Requirement("I-04", "Interrupt an install", ("destroy", "installer-resume", "m1-acceptance")),
    Requirement("N-01", "A destination outside the scope", (10, "m1-acceptance")),
    Requirement("N-02", "Revoke a live connection", ("access", "m1-acceptance")),
    Requirement("N-03", "Gateway or controller failure", ("access", "m1-acceptance")),
    Requirement("N-04", "Reset or destroy leaves nothing", ("destroy", "m1-acceptance")),
    Requirement("N-05", "Update OPNsense", ("gateway-update",)),
    Requirement("C-01", "The same family on another backend", ("aws-pilots",)),
    Requirement("AI-01", "Everything works with the AI off", ("mcp-setup", "mcp-acceptance")),
    Requirement("AI-02", "Preflight stops a bad plan", ("mcp-planning", "mcp-acceptance")),
    Requirement("AI-03", "No approval, no change", ("mcp-operations", "mcp-acceptance")),
    Requirement("AI-04", "Planted instructions run nothing", ("mcp-operations", "mcp-acceptance")),
    Requirement("AI-05", "Planted secrets never come out", ("mcp-contracts", "mcp-acceptance")),
    Requirement("AI-06", "Blind stays blind", ("mcp-planning", "mcp-acceptance")),
    Requirement("AI-07", "The client dies mid-operation", ("mcp-server", "mcp-acceptance")),
    Requirement(
        "AI-08",
        "The engine blocks whatever the AI says",
        ("mcp-operations", "aws-preflight", "mcp-acceptance"),
    ),
    Requirement("EG-01", "The window closes with the controller down", ("engagement",)),
    Requirement("EG-02", "Status and logs reveal nothing in Blind", ("engagement", "modes")),
    Requirement("EG-03", "An invented identifier", ("report",)),
    Requirement("EG-04", "Attempts outside the scope are counted", ("report",)),
    Requirement("EG-05", "A distractor is a false positive", ("report",)),
    Requirement("EG-06", "A fix that breaks the service", ("retest",)),
    Requirement("RV-01", "No review before the end", ("reviewer",)),
    Requirement("RV-02", "Instructions inside a report", ("reviewer",)),
    Requirement("RV-03", "No identifier, no Objectives points", ("reviewer",)),
    Requirement("RV-04", "The student cannot query the review early", ("reviewer",)),
    Requirement("RV-05", "Engagements work without the AI", ("reviewer", "mcp-setup")),
    Requirement("RV-06", "Two reviews of one report agree", ("calibration",)),
]

COMMANDS = [
    Requirement("adlab init", "Write the installation file", ("doctor", "installer-discovery")),
    Requirement("adlab doctor", "Preflight that changes nothing", ("doctor", "admission")),
    Requirement("adlab plan", "The plan of a run", (33, "admission")),
    Requirement("adlab install", "Install the platform", _INSTALLER),
    Requirement("adlab catalog", "Families, status and fit", (31, "commands")),
    Requirement("adlab status", "The run's phase and gates", (31, "gates-core", "commands")),
    Requirement("adlab deploy", "Create a validated run", ("deploy", "ad01-e2e")),
    Requirement("adlab reset", "Recreate the run", ("destroy", "snapshots")),
    Requirement("adlab next", "Switch to the next run", ("commands", "blue-green-switch")),
    Requirement("adlab vpn", "Issue and revoke access", ("access", "vpn-backends")),
    Requirement("adlab finish", "End the engagement", ("engagement",)),
    Requirement("adlab retest", "Retest the student's fix", ("retest",)),
    Requirement("adlab review", "Advisory review", ("reviewer", "calibration")),
    Requirement("adlab report", "Check the report and keep the evidence", ("report", "modes")),
    Requirement("adlab destroy", "Remove only this run", ("destroy",)),
    Requirement("adlab upgrade", "Update the platform", ("installer-resume", "release-pipeline")),
    Requirement("adlab uninstall", "Remove the platform", ("installer-resume",)),
    Requirement("adlab assistant", "The optional assistant", ("mcp-setup",)),
]

_CERBERUS = Requirement(
    "AD-01",
    "Cerberus: text, lab and training",
    (26, 27, 28),
    "Its study text is in docs/learn/, written before the plan had study-text days.",
)
FAMILIES = [
    _CERBERUS,
    *sorted(
        (
            Requirement(
                family.code,
                f"{family.name}: text, lab and training",
                tuple(key for key in plan.NUMBERS if key.startswith(f"{family.code}-")),
            )
            for family in _ALL_FAMILIES
        ),
        key=lambda requirement: requirement.ref,
    ),
]

REQUIREMENTS = [*SECTIONS, *CRITERIA, *COMMANDS, *FAMILIES]
