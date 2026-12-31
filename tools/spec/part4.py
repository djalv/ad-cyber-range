"""Chapters 12–13 of the English specification."""

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

from tools.spec.base import (
    CAPTION,
    CELL,
    FULL,
    GRID,
    HEAD_BG,
    SMALL,
    code,
    h1,
    h2,
    h3,
    p,
    pre,
    refs,
    table,
    two_col,
)

RELEASE_GATES = [
    [
        "G2a — Routes",
        "No overlapping CIDRs; no path from the run to the LAN, management or the Internet.",
    ],
    [
        "G2b — VPN",
        "An authorized student reaches only their own run; a revoked identity cannot connect.",
    ],
    [
        "G2c — Egress",
        "Attempts to controlled test destinations outside the scope are blocked, IPv4 and IPv6.",
    ],
    [
        "G2d — Edge",
        "No gateway, hypervisor or cloud API administration is reachable by the student.",
    ],
    [
        "G2e — Failure",
        "Losing the controller or the tunnel keeps traffic blocked; the kill switch works.",
    ],
    [
        "G2f — Cleanup",
        "Routes, rules, keys, disks and ephemeral resources are reconciled after destroy.",
    ],
    [
        "G2g — Controlled egress",
        "Only where a run declares it (section 16.4): the declared machine reaches the listed names, and nothing else changed.",
    ],
]


CENTERED = ParagraphStyle("Box", parent=CELL, alignment=1)


def _box(text: str) -> Paragraph:
    return Paragraph(text, CENTERED)


def _boundary_diagram() -> list[Flowable]:
    box = _box
    t = Table(
        [
            [
                box("Student / training VM"),
                "→",
                box("VPN + external firewall"),
                "→",
                box("Run networks"),
            ]
        ],
        colWidths=[120, 40, FULL - 320, 40, 120],
        rowHeights=[30],
    )
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (0, 0), 0.8, colors.Color(0.45, 0.45, 0.45)),
                ("BOX", (2, 0), (2, 0), 0.8, colors.Color(0.45, 0.45, 0.45)),
                ("BOX", (4, 0), (4, 0), 0.8, colors.Color(0.45, 0.45, 0.45)),
                ("BACKGROUND", (0, 0), (0, 0), HEAD_BG),
                ("BACKGROUND", (2, 0), (2, 0), HEAD_BG),
                ("BACKGROUND", (4, 0), (4, 0), HEAD_BG),
                ("FONTNAME", (1, 0), (3, 0), "Sans-Bold"),
                ("FONTSIZE", (1, 0), (3, 0), 14),
                ("TEXTCOLOR", (1, 0), (3, 0), GRID),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return [
        Spacer(1, 4),
        t,
        Spacer(1, 4),
        Paragraph(
            "Separate control plane; the student's LAN and the Internet are blocked for the run.",
            CAPTION,
        ),
        Spacer(1, 6),
    ]


def chapters() -> list[Flowable]:
    """Chapters 12–13 of the specification, in reading order."""
    s = []
    # ── 12 ─────────────────────────────────────────────────────────────────────────────
    s += h1("12. Deployment profiles and public requirements")
    s += [
        p(
            "This chapter details the architecture of sections 2, 3 and 7. The project supports a standalone "
            "Proxmox host, one or more Proxmox clusters, or Amazon EC2 instances directly. Where they differ, "
            "the requirements and controls in this chapter take precedence over earlier estimates. The "
            "platform is still at the specification stage; no profile counts as certified before integration "
            "and containment tests."
        ),
        h2("12.1 What you need to get started"),
        p(
            "The minimum requirement corresponds to a small fundamental scenario, one student and a single "
            "active instance. It does not mean that all 42 scenarios can run on that hardware. The recommended "
            "values include headroom for the access and management services. The catalog never needs to be "
            "fully materialized on disk."
        ),
    ]
    s += table(
        ["Resource", "Local minimum (MVP)", "Local recommended"],
        [
            ["x86-64 CPU", "4 cores / 8 threads; VT-x or AMD-V", "8–16 cores / 16–32 threads"],
            [
                "Physical RAM",
                "16 GB (32 GB preferred)",
                "64 GB; 96–128 GB for specialist scenarios",
            ],
            ["Usable storage", "250 GB SSD; linked clones", "1 TB SSD/NVMe; 2 TB for blue-green"],
            [
                "Physical network",
                "1 GbE, an isolated VLAN or bridge",
                "1 GbE or more; separate management",
            ],
            [
                "Student workstation",
                "VPN client and a Linux VM; 8 GB RAM if local",
                "16 GB RAM; an isolated Linux VM or a remote Kali",
            ],
            [
                "Software",
                "A supported Proxmox VE, Terraform, Ansible, Packer",
                "The same, with pinned versions, Git, CI and backups",
            ],
        ],
        [110, 180, FULL - 290],
    )
    s += [
        p(
            "The CPU must support hardware virtualization, with the features enabled in the firmware. The RAM "
            "of the controller (2–4 GB), the gateway (1–2 GB) and the remote workstation (2–4 GB) counts when "
            "those components run on the same host. At the 16 GB minimum, the controller and the workstation "
            "can live elsewhere as long as they stay segregated; whether a run fits depends on its manifest and "
            "on the preflight. Memory and storage mean free capacity after existing services, not nominal "
            "values.",
            SMALL,
        ),
        h2("12.2 Support criterion"),
        p(
            "The public documentation must list the systems, provider versions, images and scenarios actually "
            "tested. Installations below the minimum, ARM hosts for x86-64 Windows guests and uncertified "
            "nested virtualization are outside the initial support. A single-host installation needs no "
            "quorum, HA or shared storage."
        ),
        h2("12.3 Sizing by level and by role"),
        p(
            "The table gives planning budgets for one active run. The VM ranges are the catalog's and include "
            "the internal components described in each scenario. The recommended local total adds headroom for "
            "the hypervisor, the external gateway, the controller and the remote workstation, without "
            "promising that every variant will fit."
        ),
    ]
    s += table(
        ["Level / catalog", "VMs", "Scenario RAM", "Suggested host RAM", "Suggested usable disk"],
        [
            ["Fundamental AD-01–08", "3–4", "8–14 GB", "24–32 GB", "250–400 GB"],
            ["Intermediate AD-09–16", "4–5", "14–24 GB", "32–48 GB", "400–600 GB"],
            ["Advanced AD-17–24", "5–7", "24–40 GB", "48–64 GB", "600 GB–1 TB"],
            ["Specialist AD-25–32", "7–12", "32–64+ GB", "96–128 GB", "1–2 TB"],
            ["CRTE track AD-33–42", "2–4", "4–10 GB", "16 GB", "250 GB"],
        ],
        [130, 50, 90, 100, FULL - 370],
    )
    s += [h3("Starting budget per machine")]
    s += table(
        ["Role", "vCPU", "RAM", "Initial disk"],
        [
            ["Domain controller / DNS (Windows Server)", "2", "2–4 GB", "50–80 GB"],
            ["Member server or Windows workstation", "2–4", "4–8 GB", "60–100 GB"],
            ["SQL Server / MECM / heavy application", "4–8", "8–16+ GB", "100–200+ GB"],
            ["Linux / external gateway", "1–2", "1–4 GB", "16–40 GB"],
            ["IaC controller / exercise workstation", "2–4", "2–4 GB each", "30–80 GB each"],
            ["Telemetry collector", "4", "8–16+ GB", "100–250+ GB"],
        ],
        [FULL - 250, 60, 90, 100],
    )
    s += [
        p(
            "These values are starting points, not official vendor minimums; the requirements of the specific "
            "edition and service take precedence. MECM, SQL Server or telemetry profiles can exceed the range "
            "by a wide margin. RAM is reserved per VM, and relying on swap is not acceptable. CPU can be "
            "moderately overcommitted, depending on the measured load. Storage must hold images, disks, clone "
            "growth and logs while keeping 20% free as the initial, configurable policy."
        ),
        p(
            "For blue-green, add up both simultaneous manifests and the infrastructure overhead. The scheduler "
            "must reject the plan when any VM does not fit on an individual node, even if the aggregate "
            "capacity would be enough. Each scenario will publish a resource manifest calculated from its real "
            "roles, distinguishing the tested minimum from the recommended configuration."
        ),
        h2("12.4 Proxmox: single or distributed installation"),
        p(
            "A standalone host is enough for the MVP. A cluster can hold several nodes, and several clusters "
            "are independent administrative domains; the installation must not hard-code how many clusters "
            "exist. The inventory declares a list of targets, each with an endpoint, an automation identity, "
            "nodes, storage, network capabilities and available images. The CLI picks the target explicitly or "
            "through a placement policy."
        ),
    ]
    s += table(
        ["Mode", "Deployment model", "Admission condition"],
        [
            [
                "Single",
                "One run on one host or cluster.",
                "Per-node capacity and an available lab network.",
            ],
            [
                "Distributed",
                "One run spread over N clusters or nodes.",
                "Per-VM capacity and proven private connectivity between sites.",
            ],
            [
                "Blue-green",
                "Two independent runs coexist.",
                "Resources for both, with separate networks and states.",
            ],
            [
                "Multi-run",
                "Several independent exercises.",
                "Quotas, isolation between runs and concurrency control; a pilot is mandatory.",
            ],
        ],
        [90, 170, FULL - 260],
    )
    s += [
        p(
            "In Terraform, providers with different endpoints are bound to modules through static "
            "configuration. The engine must generate the alias configuration, or keep a separate stack per "
            "target, instead of assuming aliases can be chosen dynamically in a loop. When a run has several "
            "states, a global registry ties each resource to its backend and coordinates rollback and destroy. "
            "Images must be versioned logically and mapped to the templates available in each cluster."
        ),
        p(
            "At a single site, use bridges with no physical interface for purely local networks, or dedicated "
            "VLANs on authorized trunks. Across sites, prefer routed connectivity through site-to-site tunnels "
            "between infrastructure gateways. Never connect management networks, Corosync or storage through "
            "the vulnerable segment. Latency, MTU, DNS resolution and time synchronization must be tested. The "
            "lab never depends on stretching a layer-2 network across the Internet."
        ),
        h3("Permissions and dependencies"),
        p(
            "The operator provides an API account scoped to the lab's resources, separate administrative access "
            "to the firewall, and the authorized pools. The engine receives no global administration rights "
            "when it does not need them. Two-node clusters need an explicit decision about quorum and an "
            "optional QDevice; high availability is optional. Losing quorum must block changes without opening "
            "the exercise network."
        ),
        h2("12.5 Native deployment on AWS"),
        p(
            "The cloud backend creates EC2 instances directly, without installing Proxmox inside them. Packer "
            "produces the project's own AMIs when needed; Terraform creates the VPC, subnets, routes, security "
            "groups, instances and EBS volumes; Ansible keeps the same compatible configuration roles. The "
            "choice of backend does not change the curriculum contract. Scenarios that depend on features of "
            "the local network need a validated cloud variant, or must be declared unavailable on this backend. "
            "The cloud is used for what does not fit at home, on the cheapest instances that keep containment; "
            "section 16.3 sets that rule."
        ),
    ]
    s += table(
        ["Component", "Minimum / pilot profile", "Recommended profile"],
        [
            [
                "EC2 Windows, on Spot",
                "2 vCPU / 4 GB per domain controller or light member",
                "2–4 vCPU / 4–8 GB; 8–16+ GB for heavy services",
            ],
            ["EC2 Linux", "1–2 vCPU / 1–2 GB gateway", "2–4 vCPU / 4 GB, depending on the load"],
            [
                "EBS",
                "gp3; 50–80 GB per Windows instance",
                "60–120 GB per Windows instance; more for data",
            ],
            [
                "Topology",
                "One VPC per run; one AZ",
                "One VPC per run; multi-AZ only if the curriculum needs it",
            ],
            [
                "Account and control",
                "A dedicated AWS account; restricted IAM",
                "An account isolated from production, with quotas and an audit trail",
            ],
        ],
        [110, 180, FULL - 290],
    )
    s += [
        p(
            "As a starting point, a fundamental exercise with three Windows instances of 2 vCPU and 4 GB adds "
            "up to 6 vCPU and 12 GB of RAM, and the gateway and the exercise workstation add their own "
            "capacity. General-purpose x86-64 families are candidates, including burstable instances for light "
            "sessions once CPU credits, AMI compatibility and performance are checked. The regional "
            "availability of a specific instance type is not guaranteed."
        ),
        p(
            "Vulnerable machines live in private or isolated subnets, with no public IP and no default route "
            "to the Internet. RDP, SMB, LDAP and WinRM are never opened to the public. The VPN endpoint or "
            "gateway is the only way in for the student; the control plane uses a separate private path, "
            "authorized temporarily for configuration. Security groups and routes are mandatory controls, with "
            "NACLs or a dedicated firewall when needed. AWS Network Firewall is optional and requires symmetric "
            "routing and validation of the inspection paths [10–12]."
        ),
        p(
            "IMDS access is disabled where bootstrap and licensing allow it; where it is needed, require "
            "IMDSv2 and attach no privileged IAM profile to vulnerable instances. IMDSv2 does not stop a local "
            "administrator from reaching the metadata. The controller and its state stay outside the exercise "
            "VPC, or on an administrative network the students cannot reach [13]."
        ),
        h2("12.6 VPN and firewall: a mandatory boundary"),
        p(
            "The VPN gives the student an authenticated channel; the firewall enforces the trust boundary. The "
            "tunnel does not turn the student's machine into a trusted device, nor does it replace the lab's "
            "egress blocking. The containment gateway belongs to the infrastructure plane and is never part of "
            "the target set, even when a scenario includes a fictitious firewall for teaching purposes."
        ),
    ]
    s += _boundary_diagram()
    s += [
        p(
            "On Proxmox, the reference implementation uses a dedicated OPNsense with WireGuard. On AWS, the "
            "backend combines a gateway with native VPC controls; AWS Client VPN is a future alternative. "
            "Tailscale and Headscale are planned optional backends. The gateway sits on a separate edge network "
            "and offers no administration to the student. Decisions and certification are detailed in "
            "chapter 13."
        ),
    ]
    s += two_col(
        ["Source → destination", "Policy while ACTIVE"],
        [
            ["Student VPN → run networks", "Allow only the CIDRs and services in scope."],
            [
                "Run → student VPN / personal LAN",
                "Deny new connections; allow only authorized stateful return traffic.",
            ],
            [
                "Run → Internet / other runs / management",
                "Deny by default, IPv6 and alternative paths included.",
            ],
            ["Run → internal DNS and NTP", "Allow only the approved resolvers and time sources."],
            ["Control plane → run", "Deny, or limit to the flows strictly needed after bootstrap."],
            [
                "Run → external collector",
                "Authenticated ingestion to an approved destination only; no reverse console.",
            ],
        ],
        first=200,
    )
    s += [
        p(
            "The default configuration uses a split tunnel limited to the exercise's CIDRs, with collision "
            "checks and DNS restricted to the fictitious domain. Never announce the student's home network, "
            "default routes or administrative networks. For self-study, the VPN should preferably terminate "
            "inside an isolated Kali VM, with no bridge to the personal LAN, no shared folders and no IP "
            "forwarding. Alternatively, offer a remote training workstation reachable through the VPN. The most "
            "restrictive mode avoids any direct connection between the personal machine and the vulnerable "
            "VMs.",
            SMALL,
        ),
        h2("12.7 Access security and the operational cycle"),
        p(
            "Each student receives their own VPN identity, whose expiry and revocation are tied to the run. "
            "Keys, certificates and tokens are never reused between students or scenarios. WireGuard "
            "authenticates peers by key; when MFA is required, it must be implemented in the layer that issues "
            "access or in a compatible solution. In a shared environment, tie permissions to the student's "
            "identity and to the run, and prevent communication between VPN peers. Never use the vulnerable AD "
            "as the gateway's identity source."
        ),
        p(
            "The network is built before the vulnerable machines, with a deny policy active from the first "
            "boot. During PROVISIONING and CONFIGURING, only the designated administrative source reaches the "
            "services it needs. After VALIDATING, the temporary configuration is removed and student access is "
            "released. At the end, or on a critical error, the order is: revoke access, block the run, keep the "
            "authorized evidence and destroy the resources. If the controller fails, independent rules keep "
            "blocking traffic."
        ),
        h3("Additional release gates"),
    ]
    s += two_col(["Gate", "Required outcome"], RELEASE_GATES, first=110)
    s += [
        p(
            "Negative tests use the project's own control destinations, never scans of third-party networks. "
            "Communication between students, CIDR overlap, IPv6 routes, DNS, discovery services and resources "
            "missing from the inventory must also be tested. An egress policy based only on private addresses "
            "is not enough: production and home networks often use RFC 1918 ranges too. Blocking must be "
            "explicit for each boundary and each allowed destination."
        ),
        p(
            "During an incident, the maintainer must be able to revoke the VPN and isolate networks through the "
            "trusted administrative interface, without logging into compromised machines. The incident record "
            "contains the run ID, the time, the rule applied and the containment result. Reopening requires "
            "passing gate G2 again."
        ),
        h2("12.8 Distribution, costs and certification"),
        p(
            "On AWS, installation happens in a dedicated account, with administrative MFA and resource and "
            "budget limits in place before deployment. The manifest estimates costs by region, duration, number "
            "of instances, Windows and SQL licenses, EBS volumes, snapshots, traffic, VPN and firewall. Never "
            "promise that anything is free: stopped instances can still incur costs for disks, addresses and "
            "other services. Budget alerts do not block anything instantly; quotas and automatic expiry "
            "complete the control [14–15]."
        ),
        p(
            "The reference cost is the sum of compute hours per instance type, volumes and snapshots over the "
            "retention period, connectivity and edge services, plus applicable taxes. The operator approves the "
            "budget before anything is created. A TTL per run, ownership tags and a reconciliation routine are "
            "mandatory, and removal must cover every network, storage or billed service that is not explicitly "
            "permanent. AWS use must follow the current security-testing policy, including its restrictions on "
            "denial of service and on third-party assets [16]."
        ),
        h3("Licensing and compatibility"),
        p(
            "The project distributes code and synthetic data, not commercial images or keys. The operator uses "
            "valid Windows media and licenses, or evaluations under the applicable terms. On AWS, prefer "
            "licensed AMIs for Windows Server; Windows client, SQL Server and MECM need their own licensing, "
            "edition and support assessment. A scenario that depends on a system with no legally available "
            "image must not be advertised as compatible."
        ),
        h3("Complementary roadmap (consolidated in chapter 13)"),
    ]
    s += two_col(
        ["Milestone", "Verifiable delivery"],
        [
            [
                "M0 / M1",
                "Single Proxmox, external firewall and VPN; AD-01 and AD-03 with gates G2a–f.",
            ],
            [
                "M2",
                "Inventory of N clusters and distributed mode; connectivity and inter-site failure tests.",
            ],
            ["M3", "EC2 backend: private VPC, images, IAM, costs, VPN and two pilot scenarios."],
            [
                "M4–M6",
                "A matrix per scenario and backend, blue-green, quotas, telemetry and installation guides.",
            ],
        ],
        first=90,
    )
    s += [
        p(
            "A community release must keep the self-hosted installation, where each user runs their own "
            "environment, apart from a hosted multi-tenant service. The latter needs independent "
            "authentication, strong isolation per run and per student, abuse limits, legal and operational "
            "review and incident response; it is not part of the MVP. The public release records the tested "
            "versions, the limitations and the status of each scenario per backend."
        ),
        h2("12.9 Complementary references"),
        p(
            "Official references for implementing and validating the deployment profiles in this chapter. "
            "Versions, prices, licensing terms and usage policies must be confirmed again at deployment time."
        ),
    ]
    s += refs(
        [
            (
                "[10] Amazon VPC — Subnets for your VPC.",
                "https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html",
            ),
            (
                "[11] Amazon VPC — Infrastructure security.",
                "https://docs.aws.amazon.com/vpc/latest/userguide/infrastructure-security.html",
            ),
            (
                "[12] AWS Client VPN — How it works; authorization rules.",
                "https://docs.aws.amazon.com/vpn/latest/clientvpn-admin/how-it-works.html",
            ),
            (
                "[13] Amazon EC2 — Configure the Instance Metadata Service options.",
                "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html",
            ),
            (
                "[14] Amazon EC2 — On-Demand Pricing.",
                "https://aws.amazon.com/ec2/pricing/on-demand/",
            ),
            (
                "[15] Amazon EC2 — Instance state changes.",
                "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html",
            ),
            (
                "[16] AWS — Penetration Testing Policy.",
                "https://aws.amazon.com/security/penetration-testing/",
            ),
            ("[17] Proxmox VE — Administration Guide.", "https://pve.proxmox.com/pve-docs/"),
            ("[18] WireGuard — Quick Start.", "https://www.wireguard.com/quickstart/"),
            ("[19] OPNsense — Documentation.", "https://docs.opnsense.org/"),
        ]
    )
    # ── 13 ─────────────────────────────────────────────────────────────────────────────
    s += h1("13. Automated installation and access architecture")
    s += [
        p(
            "This chapter sets out the reference implementation of the access plane and the installer. It is "
            "normative for the VPN, firewall, bootstrap and operation-interface components: where it differs "
            "from alternatives mentioned in earlier sections, the decisions recorded here prevail. The "
            "curriculum requirements and the scenario families are unchanged."
        ),
        p(
            "The first public version must let someone with a single Proxmox server install the platform "
            "without writing Terraform configuration or playbooks. The operator describes the resources and "
            "authorizes the changes; the tool discovers capabilities, produces a plan and carries out the steps "
            "after approval. The same configuration contract must allow growing into independent clusters and "
            "AWS EC2 without making the student relearn the CLI."
        ),
        h2("13.1 Scope of support and default choices"),
    ]
    s += table(
        ["Component", "MVP (priority P0)", "Planned evolution"],
        [
            [
                "Infrastructure",
                "Standalone Proxmox; one node as the target",
                "A single multi-node cluster, multi-cluster and AWS EC2",
            ],
            ["Access", "WireGuard, one peer per exercise", "Tailscale (P1), Headscale (P2)"],
            [
                "Containment",
                "A dedicated, automated OPNsense",
                "A certified existing firewall; the AWS backend",
            ],
            [
                "Installation",
                "CLI/TUI and a declarative file",
                "Additional profiles and non-interactive CI",
            ],
            [
                "Images",
                "Validated local Windows/Linux templates",
                "AMIs and an image catalog per provider",
            ],
            [
                "Operation",
                "One active run per installation",
                "Distributed, blue-green and multiple runs after certification",
            ],
        ],
        [100, 185, FULL - 285],
    )
    s += [
        p(
            "P0 marks a requirement of the initial foundation, not something available today. The status of "
            "each combination of scenario, hypervisor version, operating system, VPN and firewall must be "
            "published as planned, experimental or certified. By default the installer accepts only certified "
            "combinations; experimental features need an explicit option and never disable the containment "
            "gates."
        ),
        h3("Permanent and disposable boundaries"),
        p(
            "The IaC controller, the containment gateway, Terraform state, credentials and audit records stay "
            "outside the vulnerable networks. An exercise's internal firewall, when it has one, is a different "
            "resource: disposable, and in scope only if the briefing says so. The external firewall must never "
            f"be recreated by {code('adlab reset')} or by {code('adlab destroy')} for a scenario. Uninstalling "
            "the platform is a separate operation with a much larger impact."
        ),
        h2("13.2 VPN: WireGuard as the reference"),
        p(
            "WireGuard is the default because it can run without a third-party coordination service, on a home "
            "network as well as on hosted infrastructure. Its job is to authenticate peers and carry encrypted "
            "packets; authorizing access to a specific destination is still the firewall's job. The student "
            "receives the access configuration only after the run is validated, and no VPN client is ever "
            "installed on an intentionally vulnerable system."
        ),
    ]
    s += table(
        ["Criterion", "WireGuard (P0)", "Tailscale (P1)", "Headscale (P2)"],
        [
            [
                "Coordination",
                "Configured by the operator",
                "The Tailscale service",
                "A self-managed server",
            ],
            [
                "Connectivity",
                "A reachable endpoint; NAT must be handled",
                "NAT traversal and relays when needed",
                "Depends on the deployment and the available relays",
            ],
            [
                "Identity",
                "A public key per peer",
                "Tailnet identity and policies",
                "Identity per the configured backend",
            ],
            [
                "Authorization",
                "Routes and firewall; issuance outside WireGuard",
                "Grants/ACLs and firewall",
                "The supported policies and firewall",
            ],
            [
                "Dependencies",
                "Gateway and clients",
                "An account, a plan and the coordination service",
                "A server, a domain/TLS and maintenance",
            ],
        ],
        [90, (FULL - 90) / 3, (FULL - 90) / 3, (FULL - 90) / 3],
    )
    s += [
        h3("Addressing, issuance and revocation"),
        p(
            "Each peer's address is unique on the VPN network and tied to the student's and the run's "
            "identifiers. The client profile announces only the exercise's authorized prefixes, never a home "
            "LAN, administrative networks or a default route. On the gateway, the address accepted from each "
            "peer is restricted to the one assigned, with separate rules limiting the destinations. AllowedIPs "
            "is part of routing and of the cryptographic association; it is not a substitute for the stateful "
            "policy [18, 20]."
        ),
        p(
            "The client's private key should be created on the device itself. The controller receives the "
            "public key and records the issue, expiry and revocation dates. If the profile has to be generated "
            "on the controller, the file needs restricted permissions, protected transport, a single delivery "
            "and removal afterwards. WireGuard has no native per-peer expiry or MFA, so the lifecycle service "
            "must remove the authorization, revoke the association and end any active state when the exercise "
            "finishes."
        ),
        p(
            "For remote access, preflight must confirm that the UDP endpoint is reachable; a public address or "
            "an authorized port forward may be needed. Behind CGNAT, the installation never opens "
            "administrative interfaces or reaches for improvised workarounds: it offers local access, or points "
            "to the alternative backend once that is certified."
        ),
        h2("13.3 Access backends and containment policy"),
        p(
            "Tailscale can serve installations where direct WireGuard remote access is impractical. The "
            "proposed integration is a dedicated subnet router in the trusted plane that announces only the "
            "run's prefixes. Routes must be approved, grants or ACLs restricted, the router's identity "
            "controlled and the SNAT behavior confirmed. When SNAT hides the source addresses, individual "
            "authorization must happen before the translation, and the firewall still enforces the boundary "
            "between the lab and every other network [21–22]."
        ),
        p(
            "Headscale comes later. It needs a coordination server, TLS, an identity policy and a connectivity "
            "solution compatible with the clients, and it must not be treated as a drop-in replacement for "
            "every Tailscale feature. The compatibility matrix must cover routing, authentication, revocation "
            "and what happens when the control server is unavailable."
        ),
        h3("Common backend contract"),
    ]
    s += two_col(
        ["Operation", "Expected result"],
        [
            [
                "prepare",
                "Prepare the gateway on a trusted network and register its capacity, without exposing the run's networks.",
            ],
            [
                "authorize",
                "Bind an identity to the run, to the allowed destinations and to an expiry.",
            ],
            [
                "export",
                "Deliver the configuration or access instructions without writing secrets to logs.",
            ],
            [
                "verify",
                "Confirm authorized access, the blocking of undue destinations and isolation between peers.",
            ],
            [
                "revoke",
                "Remove the authorization and any relevant sessions and state; verify that blocking is effective.",
            ],
            ["health", "Report availability and discrepancies without changing rules implicitly."],
        ],
        first=90,
    )
    s += [
        p(
            "The firewall must deny new connections started by the run toward the VPN and the personal "
            "network, allow only the return traffic of authorized flows, and stop the gateway from becoming a "
            "route to the Internet for the targets. The policy covers IPv6, DNS, management networks, other runs "
            "and layer-2 paths. A scenario's internal services may talk to each other as the manifest allows, "
            "but their traffic never crosses the external boundary."
        ),
        p(
            "On the student's device, the recommendation is a training VM with no bridge to the LAN, no shared "
            "folders and no IP forwarding. Client-side isolation must be checked separately, because the lab "
            "firewall cannot control the local paths of the student's system. A dedicated remote training "
            "workstation is an alternative, especially in more restrictive environments. On AWS, only the VPN "
            "endpoint may have the strictly necessary public ingress; vulnerable machines never get a public "
            "IP."
        ),
        h2("13.4 Automating OPNsense with Ansible"),
        p(
            "OPNsense is the on-premises reference firewall. Terraform creates the VM and attaches its networks "
            "and interfaces; the logical configuration is Ansible's job, through the official REST API and the "
            "community oxlorg.opnsense collection [23–25]. The collection must be certified per version, "
            "because not every setting in the web interface has an equivalent API operation, and a module "
            "existing does not guarantee compatibility with every edition of the firewall."
        ),
        h3("Bootstrap and administrative separation"),
        p(
            "The installer starts from a verified official image or from a template the operator built and "
            "validated. The first boot happens on isolated management and containment networks. A bootstrap "
            "mechanism supported by the version installs the initial configuration, sets up the administrative "
            "interface, configures TLS and enables an API identity with the least privilege possible. If a step "
            "cannot be automated reliably, the wizard shows the manual intervention required, validates its "
            "result and then resumes. A default API key embedded in the image is never used."
        ),
    ]
    s += two_col(
        ["Configuration", "Method and validation"],
        [
            [
                "Interfaces, VLANs, routes",
                "An interface inventory by MAC or identifier; check the binding to the right bridge.",
            ],
            [
                "Aliases and rules",
                "Collection or API; the project's own object set, a default-deny policy and a test of the effective order.",
            ],
            [
                "NAT, DNS, DHCP",
                "Modules compatible with the backend and version; tests of the strictly necessary flows.",
            ],
            [
                "WireGuard",
                "Server/instance, peers and service state; positive and negative validation.",
            ],
            [
                "Backup and recovery",
                "A protected backup before every change; rollback where supported; a separate administrative console.",
            ],
            [
                "Plugins and updates",
                "Pinned versions and dependencies; a dedicated window, outside active runs.",
            ],
        ],
        first=140,
    )
    s += [
        p(
            "API access uses TLS with a validated certificate and a secret kept in protected storage. The "
            "operator keeps a recovery path through the console or out-of-band management that the student "
            "cannot reach. Automation never replaces rules that do not belong to the project: managed objects "
            "carry an ownership marker and a namespace per installation or run. A shared firewall needs extra "
            "validation; a dedicated one is the simpler and safer default."
        ),
        h2("13.5 Applying policies and recovery"),
        p(
            "Network automation is an operational transaction, even when the API cannot make every change "
            "atomic. Before changing a firewall, the controller retrieves its inventory, version, effective "
            "state and a protected backup, and compares the intent with what it observes. The plan "
            "distinguishes adding, changing and removing objects; discrepancies that do not belong to the "
            "project are reported, never corrected automatically."
        ),
        h3("Convergence sequence"),
    ]
    s += two_col(
        ["Phase", "Required behavior"],
        [
            [
                "1. Discovery",
                "Validate the API, certificate, interfaces, routes, versions and administrative connectivity.",
            ],
            [
                "2. Protection",
                "Keep traffic denied and guarantee administrative access for recovery.",
            ],
            [
                "3. Configuration",
                "Create the managed interfaces, aliases and policies; prepare the VPN without authorizing the student.",
            ],
            [
                "4. Application",
                "Apply the changes per backend; use savepoints or rollback where supported.",
            ],
            [
                "5. Verification",
                "Read back the effective configuration and state; run gates G2a–f before authorizing anyone.",
            ],
            [
                "6. Release",
                "Authorize only the validated run; record the version and the result, without secrets.",
            ],
        ],
        first=110,
    )
    s += [
        p(
            "A second run with the same configuration must not duplicate interfaces, aliases, rules or peers. "
            "Idempotency is verified by comparing resources and behavior, not just by counting Ansible's "
            "changed tasks. Check mode is useful where supported, but it is no proof of isolation. On a partial "
            "error, student authorization stays blocked while the controller records the step and the affected "
            "resources and offers reconciliation or a safe rollback."
        ),
        h3("AWS backend"),
        p(
            "The same containment interface is implemented with native AWS resources, plus a dedicated gateway "
            "when needed. Terraform manages the VPC, subnets, routes, security groups, EBS and instances; "
            "Ansible manages the gateway and the system configuration. OPNsense is not an EC2 requirement. A "
            "routing gateway, when used, must meet AWS's requirements for traffic forwarding, route symmetry "
            "and filtering. AWS Client VPN remains a future alternative subject to the same certification "
            "[10–13]."
        ),
        p(
            "The containment test happens before any vulnerable machine boots connected, using disposable, "
            "benign probes in each segment. After the scenario is provisioned, the network tests run again, and "
            "only then is access issued to the student. A controller failure, a lost VPN or a gateway restart "
            "can never produce implicit permission."
        ),
        h2("13.6 Interactive installer and infrastructure discovery"),
        p(
            f"The installer is part of the {code('adlab')} CLI, with an interactive terminal interface and an "
            "equivalent declarative mode. Its goal is to turn what the operator provides into a validated, "
            "versionable configuration, keeping the choice of infrastructure separate from its execution. The "
            "TUI is never a web application exposed on the exercise network. Installation runs on the trusted "
            "Linux controller or an equivalent supported environment."
        ),
    ]
    s += two_col(
        ["Wizard step", "Data collected / decision"],
        [
            [
                "1. Provider",
                "Standalone Proxmox, a single cluster, multiple clusters or AWS; shows the support status.",
            ],
            [
                "2. Discovery",
                "Endpoints, nodes, storage, pools and authorized networks; the account, region and quotas on AWS.",
            ],
            [
                "3. Resources",
                "Free CPU, RAM and space, images and capacity per node; the desired profile.",
            ],
            [
                "4. Network",
                "The run's prefixes, protected networks, bridge or VLAN, management plan, DNS and NTP.",
            ],
            [
                "5. Access",
                "Local or remote; WireGuard by default, endpoint reachability, the student's identity.",
            ],
            [
                "6. Firewall",
                "A dedicated, managed OPNsense; an existing firewall only after certification and testing.",
            ],
            [
                "7. Plan",
                "Resources, changes, dependencies, the estimated AWS cost and capacity alerts.",
            ],
            [
                "8. Approval",
                "Explicit confirmation; execution with logs, checkpoints and resumption.",
            ],
            [
                "9. Validation",
                "Containment and image gates; records a ready installation without releasing a run automatically.",
            ],
        ],
        first=110,
    )
    s += [
        p(
            "Preflight never mutates anything: it checks capacity, credentials, versions, CIDR conflicts, "
            "template availability, connectivity and resource support. Local verification includes the "
            "controller's routes and, when available, the protected networks the student declares. Missing "
            "information is a blocker, never an assumed authorization, and profiles that are not implemented "
            "cannot be selected as if they were."
        ),
        h3("Implementation technologies"),
        p(
            "Python is the integration language: Typer defines the CLI, Textual provides the TUI, Rich renders "
            "logs and tables, Pydantic validates the configuration models, Jinja2 helps generate artifacts and "
            "Ansible Runner executes the playbooks. Pytest covers models, planning and contracts. The "
            "interactive and non-interactive interfaces call the same domain functions. The versions of "
            "dependencies, collections, images and providers are pinned in lock files or versioned manifests."
        ),
        h2("13.7 Declarative contract and operational commands"),
        p(
            "The file below illustrates the public configuration the wizard produces for a Proxmox host. It is "
            "a proposed contract, not a file the current revision can run. Endpoints and prefixes are "
            "illustrative, and secrets do not belong in the YAML: the installer accepts references to a "
            "credential store and validates the schema before producing a plan."
        ),
        pre("""
schema_version: 1
installation_id: lab-local-01
deployment:
  provider: proxmox
  topology: standalone
  targets:
    - id: pve-local
      endpoint: https://pve.example.invalid:8006
      credentials_ref: secret://proxmox/lab
      node: pve
      storage: lab-storage
network:
  access: local
  vpn: {backend: wireguard}
  firewall: {backend: opnsense, mode: managed}
  run_pool: 10.220.0.0/16
  default_policy: deny
  internet_egress: false
resources:
  profile: standard
security:
  containment_validation: required
  fail_closed: true
"""),
        p(
            "The schema must represent N Proxmox targets, or one AWS target with a region, an authorized "
            "account, quotas and identity references. Selecting resources generates backend-specific "
            "Terraform configuration and an Ansible inventory. The engine never writes credentials to "
            "unprotected temporary files, exposes them in plans or records them in state when it can avoid it. "
            "State that holds sensitive data is encrypted at rest, isolated and access-controlled."
        ),
        h3("Capacity profiles"),
    ]
    s += table(
        ["Profile", "Reference local physical RAM", "Admission"],
        [
            ["Basic", "16 GB", "Only the fundamental variants that fit."],
            ["Standard", "32 GB", "Fundamental and light intermediate scenarios."],
            ["Advanced", "64 GB", "Advanced scenarios, according to their manifest."],
            [
                "Enterprise",
                "128 GB or more",
                "Specialist scenarios, telemetry and/or blue-green, according to capacity.",
            ],
        ],
        [100, 150, FULL - 250],
    )
    s += [
        p(
            "A configuration does not reserve capacity by itself. The scheduler must consider free RAM per "
            "node, overhead, usable storage, clone growth and external load, and the tables in chapter 12 "
            "still apply. On AWS, the profiles stand for the instances' resource budget, not for the physical "
            "memory of the student's computer."
        ),
        h2("13.8 CLI, states and project organization"),
    ]
    s += two_col(
        ["Proposed command", "Effect"],
        [
            [
                "adlab init / doctor",
                "Generate a configuration interactively, or check dependencies and capacity without mutation.",
            ],
            [
                "adlab plan / install",
                "Show the plan; install the platform only after explicit approval.",
            ],
            [
                "adlab catalog / status",
                "Query the catalog, compatibility, capacity and the installation's state.",
            ],
            [
                "adlab deploy / reset / next",
                "Create, rebuild or switch runs; access is released only after validation.",
            ],
            [
                "adlab vpn export / revoke",
                "Issue authorized access, or revoke it and verify the blocking.",
            ],
            [
                "adlab finish / retest / review",
                "End the engagement window; retest the student's fix; advisory post-engagement review (chapter 15).",
            ],
            [
                "adlab report",
                "Verify the report against the lab facts and preserve the authorized evidence.",
            ],
            ["adlab destroy", "Revoke access and destroy only the selected run."],
            [
                "adlab upgrade / uninstall",
                "Update or remove the platform with a plan, confirmation and reconciliation.",
            ],
        ],
        first=170,
    )
    s += [
        p(
            "The CLI accepts a configuration file for non-interactive runs, with structured output for CI and "
            "stable exit codes. An explicit plan-approval mode is offered for pipelines; it is never equivalent "
            "to switching preflight off. The persisted state holds the installation, run, revision, backend, "
            "phase, resources and events. Locks per installation and per run prevent incompatible concurrent "
            "changes. An interrupted run resumes from the observed state, not merely from an earlier marker."
        ),
        pre("""
ad-cyber-range/
  installer/    # CLI, TUI, discovery, preflight
  providers/    # proxmox, aws
  networking/   # firewall and VPN adapters
  packer/       # images and templates
  terraform/    # stacks and modules
  ansible/      # roles and playbooks
  scenarios/    # families and manifests
  engine/       # compilation, placement, lifecycle
  validation/   # gates and containment tests
  telemetry/    # records and observability
  scoring/      # criteria and results
  schemas/      # declarative contracts
  tests/        # unit, integration and acceptance
  docs/         # guides, ADRs, support matrix
"""),
        p(
            "The repository keeps the interface layer, the engine and the adapters decoupled. The TUI never "
            "calls infrastructure commands on its own; it uses the same application interface as the CLI. "
            "Continuous integration tests manifest generation without real credentials, and infrastructure "
            "tests run on their own isolated resources."
        ),
        h2("13.9 Architectural decisions and delivery order"),
        p(
            "The ADRs below record the choices approved for the project's design. Each individual record "
            "includes its context, alternatives, rationale, consequences and status. Accepting an architecture "
            "decision does not mean the component is implemented."
        ),
    ]
    s += two_col(
        ["ADR", "Decision"],
        [
            ["001–003", "Terraform for resources; Ansible for configuration; Packer for images."],
            ["004", "Proxmox as the first backend; AWS EC2 as the second deployment family."],
            ["005–006", "WireGuard by default; Tailscale and Headscale optional in later phases."],
            [
                "007–008",
                "A dedicated OPNsense on premises; permanent containment kept separate from the scenario.",
            ],
            [
                "009–010",
                "A Python installer with a CLI/TUI, and a declarative, non-interactive interface.",
            ],
            ["011–012", "Mandatory isolation validation; fail closed, with verifiable revocation."],
            ["013–014", "Disposable scenarios; a curriculum contract independent of the provider."],
            ["015–018", "AI assistance (chapter 14)."],
            ["021–022", "Engagement mode and the post-engagement AI reviewer (chapter 15)."],
            [
                "037–040",
                "Home first and a cheap cloud, the CRTE track, the controlled egress and a third home host (chapter 16).",
            ],
        ],
        first=80,
    )
    s += [h3("Consolidated platform roadmap")]
    s += two_col(
        ["Milestone", "Delivery and exit condition"],
        [
            ["M0", "Schemas, CLI init/doctor/plan, a pilot lab and the version matrix."],
            [
                "M1 (MVP)",
                "Standalone Proxmox, OPNsense, WireGuard, AD-01 and AD-03; install, reset and destroy approved.",
            ],
            ["M1-C / M1-D", "Engagement mode and the post-engagement AI reviewer (chapter 15)."],
            [
                "M2",
                "A single multi-node cluster and multiple clusters; placement, inter-site routes and recovery tested.",
            ],
            [
                "M3",
                "AWS EC2 with a gateway and native containment, budget and TTL controls, and certified pilots.",
            ],
            [
                "M4",
                "Tailscale, then Headscale; compatibility, revocation, isolation and failure tested.",
            ],
            [
                "M3-C",
                "The CRTE track, the controlled egress and the hybrid families (chapter 16).",
            ],
            ["M5", "Incremental growth of the catalog to 42 families, blue-green and telemetry."],
            ["M6", "A stable self-hosted release, documentation, updates and a support policy."],
        ],
        first=90,
    )
    s += [
        p(
            "The catalog can grow in parallel with the portability milestones, as long as every scenario "
            "passes the curriculum, consumption and isolation tests. The first functional release does not need "
            "every environment, but it must state exactly which ones are available. A hosted multi-tenant "
            "service is not part of the MVP and needs its own architectural and operational review."
        ),
        h2("13.10 Additional acceptance criteria"),
        p(
            "The tests in this chapter complement gates G2a–f, the scenario tests and the general "
            "requirements. Each run records the software version, the infrastructure revision, the "
            "configuration without secrets, the result and sanitized evidence. A security failure blocks "
            "release even when every functional test passed."
        ),
    ]
    s += table(
        ["ID", "Acceptance test", "Expected result"],
        [
            [
                "I-01",
                "Install on a clean, supported environment.",
                "An explicit plan; a reproducible installation; no vulnerable VM reachable before the gates.",
            ],
            [
                "I-02",
                "Provide an overlapping CIDR or insufficient resources.",
                "Preflight rejects it; no change is made.",
            ],
            [
                "I-03",
                "Re-run the installation with no change of intent.",
                "No duplicated rules, peers or resources; any difference is justified.",
            ],
            [
                "I-04",
                "Interrupt an installation phase.",
                "A safe resumption or rollback; access stays blocked.",
            ],
            [
                "N-01",
                "An authorized peer and a destination outside the scope.",
                "Access only to the authorized run; protected networks denied, IPv4 and IPv6.",
            ],
            [
                "N-02",
                "Revoke a peer with an active connection.",
                "New flows blocked; the relevant state ended and verified.",
            ],
            [
                "N-03",
                "Gateway or controller failure and restart.",
                "No containment bypass; resuming requires validation.",
            ],
            [
                "N-04",
                "Reset or destroy a run.",
                "The trusted gateway is preserved; no orphaned rules, keys or routes from the run.",
            ],
            [
                "N-05",
                "Update OPNsense in a test environment.",
                "Certified API and modules; validated recovery; effective rules without regression.",
            ],
            [
                "C-01",
                "Run the same family on a certified backend.",
                "Equivalent curriculum criteria; resources accounted for and differences documented.",
            ],
        ],
        [48, 200, FULL - 248],
    )
    s += [
        h3("Publication and maintenance"),
        p(
            "The public documentation must offer a beginner's installation guide, instructions for preparing "
            "the hypervisor, requirements per profile, a secure VPN client configuration and an emergency "
            "procedure. Each release ships checksums, supported versions, incompatibility notes, update and "
            "recovery instructions and a private channel for reporting containment failures. Exercise evidence "
            "is never included automatically in public issues."
        ),
        h2("13.11 Complementary references"),
        p(
            "The references below underpin the implementation of the backends and the installer. "
            "Compatibility between versions and editions must be reassessed during certification; these "
            "documents do not guarantee that specific features are available."
        ),
    ]
    s += refs(
        [
            (
                "[20] WireGuard — documentation and initial configuration.",
                "https://www.wireguard.com/quickstart/",
            ),
            (
                "[21] Tailscale — Subnet routers.",
                "https://tailscale.com/docs/features/subnet-routers",
            ),
            (
                "[22] Tailscale — Grants explained.",
                "https://tailscale.com/docs/features/access-control/grants/grants-explained",
            ),
            ("[23] OPNsense — API reference.", "https://docs.opnsense.org/development/api.html"),
            (
                "[24] OPNsense — Firewall API.",
                "https://docs.opnsense.org/development/api/core/firewall.html",
            ),
            (
                "[25] O-X-L — OPNsense Ansible collection (community).",
                "https://ansible-opnsense.oxl.app/",
            ),
            (
                "[26] O-X-L — WireGuard modules.",
                "https://ansible-opnsense.oxl.app/modules/wireguard.html",
            ),
            (
                "[27] Terraform provider bpg/proxmox — documentation.",
                "https://registry.terraform.io/providers/bpg/proxmox/latest/docs",
            ),
            ("[28] Headscale — documentation.", "https://headscale.net/"),
            (
                "[29] Ansible Runner — documentation.",
                "https://ansible.readthedocs.io/projects/runner/",
            ),
            ("[30] Typer — documentation.", "https://typer.tiangolo.com/"),
            ("[31] Textual — documentation.", "https://textual.textualize.io/"),
            ("[32] Pydantic — documentation.", "https://docs.pydantic.dev/"),
        ]
    )
    return s
