"""Chapters 7–11 of the English specification."""

from reportlab.platypus import Flowable

from tools.spec.base import FULL, h1, h2, note, p, refs, table, two_col

GATES = [
    ["G0 — Contract", "Valid schema, pinned versions, dependencies satisfied, capacity reserved."],
    [
        "G1 — Infrastructure",
        "The expected VMs and disks exist; networks are correct; nothing outside the run.",
    ],
    [
        "G2 — Containment",
        "Positive tests of the allowed paths and negative tests of every boundary pass; no stray routes.",
    ],
    [
        "G3 — Identity",
        "DNS, time, domain controller health, domain membership and the expected synthetic identities.",
    ],
    [
        "G4 — Services",
        "Applications and their dependencies work; authorized users can use the test resources.",
    ],
    [
        "G5 — Curriculum",
        "The family's invariants hold; the briefing is sanitized and the rubric defined.",
    ],
    ["G6 — Lifecycle", "Reset and destroy proven; no improper leftovers; reservations released."],
]


def chapters() -> list[Flowable]:
    """Chapters 7–11 of the specification, in reading order."""
    s = []
    # ── 7 ──────────────────────────────────────────────────────────────────────────────
    s += h1("7. Sizing and operations")
    s += [
        p(
            "Capacity is calculated for the active scenario, not for all 42. The catalog itself is code and "
            "metadata; the largest storage volumes are the base images, the disks of active instances and, "
            "when they are used, snapshots. Blue-green mode changes this assumption, because two instances "
            "coexist during the transition."
        ),
        p(
            "The RAM figures in the catalog are planning estimates. Windows Server with a GUI, certificate "
            "services, SQL Server and MECM can need more, depending on the version and the load. Relying on "
            "swap or aggressive ballooning to squeeze a deployment onto the infrastructure is not recommended. "
            "The controller must check capacity before it starts creating VMs."
        ),
    ]
    s += table(
        ["Family", "Estimated VM RAM", "Suggested disk reservation"],
        [
            ["Fundamental", "8–14 GB", "100–180 GB"],
            ["Intermediate", "14–24 GB", "150–300 GB"],
            ["Advanced", "24–40 GB", "250–450 GB"],
            ["Specialist", "32–64 GB or more", "400–800 GB or more"],
            ["CRTE track", "4–10 GB (Server Core)", "50–200 GB"],
        ],
        [130, 160, FULL - 290],
    )
    s += [
        note(
            "Preliminary estimates, not measurements. They exclude Proxmox, the IaC controller, Kali and "
            "other permanent services. MECM and some variants can exceed the range."
        ),
        h2("7.1 An example resource budget"),
        p(
            "Take two hosts with 32 GB of RAM each. If each one reserves 6 GB for the hypervisor and permanent "
            "services, 26 GB per host remain for exercise VMs, before any other operational reserve. A 40 GB "
            "scenario can be split between them as long as no host ends up with more than 26 GB of its VMs. "
            "The same scenario does not fit on one side for blue-green, and the 52 GB of aggregate capacity "
            "does not remove the placement constraint on each VM."
        ),
        p(
            "Storage must be evaluated per cluster and per pool. Linked clones reduce the initial footprint, "
            "but difference disks and snapshots grow with every change made during the exercise. Full clones "
            "cost more space and time, but they are independent of the template. The choice depends on the "
            "storage technology, on what the provider supports and on the recovery procedure. Before admitting "
            "a run, the engine must reserve capacity for the worst case the family defines, not just for the "
            "space currently in use."
        ),
        h2("7.2 Inventory and daily operation"),
        p(
            "The installation inventory records CPUs, available memory, storage pools, bridges, VLANs, the "
            "Proxmox version, template identifiers and administrative endpoints. Deployment compares that "
            "inventory with the family's contract; if they do not match, it refuses the operation with a "
            "message that names the missing resource."
        ),
        p(
            "Daily operation includes checking free space, cluster status, failed jobs, template validity and "
            "orphaned resources. Before starting a new exercise, the operator confirms that the scope is "
            "isolated. Before releasing an instance, the engine checks the health gates. When the exercise "
            "ends, it keeps only the artifacts the rules of engagement allow and proves that the resources were "
            "removed. The operator never relies on cleanup by VM name without verifying ownership."
        ),
    ]
    # ── 8 ──────────────────────────────────────────────────────────────────────────────
    s += h1("8. Evaluation, observability and evidence")
    s += [
        h2("8.1 Training modes"),
        p(
            "The same scenario can be run with different levels of disclosure without changing its topology. "
            "Guided gives the theme and references; Standard describes the context and the goal; Blind hides "
            "the fragile settings; Exam adds deadline and reporting rules; Red Team puts business objectives "
            "and operational discipline first; and Purple Team makes events and countermeasures available for "
            "study. Six modes do not mean six technically distinct families."
        ),
        p(
            "The briefing must state the starting point, the authorized addresses or segments, the prohibited "
            "actions, the limits on authentication tests, the stop criteria and the objective. In Blind and "
            "Exam modes, the operator may know only the instance's public identifier, while a separate service "
            "keeps the instructor manifest. In self-study, this separation avoids accidental spoilers, even "
            "though it cannot stop the homelab's own administrator from reading the repository."
        ),
        h2("8.2 Evaluation rubric"),
    ]
    s += table(
        ["Dimension", "Points", "Evidence of performance"],
        [
            ["Objectives", "30", "The specific objective is proven, within scope."],
            ["Reconnaissance", "15", "A consistent inventory and well-founded hypotheses."],
            ["Validation", "15", "Observation, hypothesis and proof are kept apart."],
            ["Documentation", "15", "Traceable, relevant and sanitized evidence."],
            ["Impact", "10", "The finding is tied to the boundary and to the business."],
            ["Operational discipline", "10", "Limits are respected and availability is preserved."],
            ["Efficiency", "5", "The investigation is prioritized without losing rigor."],
        ],
        [140, 50, FULL - 190],
    )
    s += [
        p(
            "The maximum is 100. The criteria must be published in the briefing in enough detail for the "
            "student to understand how they will be assessed, without revealing the solution. A serious scope "
            "violation voids the session whatever the score. The system can check objective markers, but the "
            "quality of the reasoning, the impact assessment and the clarity of the report need human review "
            "or a carefully designed rubric. Running a tool earns nothing by itself. Chapter 15 defines how lab "
            "facts and an advisory AI review support this assessment."
        ),
        h2("8.3 Evidence and telemetry"),
        p(
            "The recommended artifacts are the scope register, the asset register, the evidence ledger and the "
            "technical report. Each evidence entry states the run ID, the date and time, the fictitious host, "
            "the observed identity, a description and a reference to the sanitized file. Passwords, hashes, "
            "tickets, tokens and keys never appear in captures or in logs meant for the student. Retention is "
            "defined in the session contract."
        ),
        p(
            "In Watchtower and in the monitored variants, agents record authentication, process and network "
            "events according to the supported profile. The collector must be protected from the exercise and "
            "have its own capacity to keep records for the whole session. The telemetry of the provisioning "
            "control plane is not the telemetry handed to the student. Clocks must be synchronized and every "
            "run identified, so that events from consecutive exercises never mix."
        ),
        p(
            "The debriefing compares the stated objective, the proven findings and the rejected hypotheses. In "
            "Purple Team mode, the activity can be repeated on a hardened variant to see which events and "
            "outcomes changed. Repeating it with the countermeasures in place matters: it shows whether the "
            "recommendation really fixes the problem without breaking the legitimate service."
        ),
    ]
    # ── 9 ──────────────────────────────────────────────────────────────────────────────
    s += h1("9. Tests and acceptance criteria")
    s += [
        p(
            "Validation is central to the project. A scenario whose VMs boot but whose DNS, domain join or "
            "application dependencies are broken is not ready for training. Likewise, a scenario that works "
            "but has an unauthorized route to the real network must stay blocked. The tests run before student "
            "access is released and produce a machine-readable result."
        ),
    ]
    s += two_col(["Gate", "Pass criteria"], GATES, first=130)
    s += [
        p(
            "The curriculum gate combines configuration checks with an independent review of the experience. "
            "An automated test can confirm that the intended objects and permissions exist, but it cannot "
            "guarantee that every possible path has been examined. The human pilot records the starting "
            "conditions, the difficulty observed, alternative interpretations and the results. Scenarios that "
            "have not been piloted yet must be marked experimental."
        ),
        p(
            "CI runs schema validation, unit tests of the compiler, linting of the infrastructure code and "
            "dependency checks on every change. Proxmox integration needs a segregated runner and dedicated "
            "test resources, and never runs automatically against production hosts. The regression pipeline "
            "must cover the families a change to a module or template affects, and the isolation gates are "
            "always mandatory. The hardened version must have positive tests for legitimate access and "
            "negative tests for the exposure it is meant to fix."
        ),
        h2("9.1 Failures and recovery"),
        p(
            "If Terraform fails after creating some resources, the engine persists the identifiers it already "
            "knows and reconciles the inventory with the state before trying again. If Ansible fails, student "
            "access stays closed; the operator can fix the dependency and resume only the phases declared "
            "resumable. If a containment gate fails, the run is quarantined and needs intervention before any "
            "release."
        ),
        p(
            "If the controller loses connectivity during an exercise, the external blocking stays in place: an "
            "orchestration failure can never make the lab reachable from the real network. The emergency "
            "procedure must be able to cut student access and disable only the run's resources without "
            "depending on the CLI. That procedure must be rehearsed on a small scenario before regular use."
        ),
    ]
    # ── 10 ─────────────────────────────────────────────────────────────────────────────
    s += h1("10. Roadmap, governance and publication")
    s += [
        p(
            "Implementation proceeds in increments that validate the architecture's assumptions before the "
            "catalog grows. The first goal is not 42 environments; it is proving that one simple environment "
            "can be created, validated, used and removed safely. New families then build on modules that are "
            "already tested."
        ),
    ]
    s += two_col(
        ["Milestone", "Expected result"],
        [
            [
                "M0 — Foundation",
                "Cluster inventory, network plan, a restricted API account, state and an isolation ADR.",
            ],
            [
                "M1 — MVP",
                "Windows and Linux templates; the VM module; AD-01 and AD-03; deploy, reset and destroy proven.",
            ],
            ["M1-C / M1-D", "Engagement mode and the post-engagement AI reviewer (chapter 15)."],
            [
                "M2 — Services",
                "AD-06, AD-09 and AD-14; reusable identity, file and application roles.",
            ],
            [
                "M3 — Advanced identity",
                "AD-17 and AD-24; PKI and multiple domains; inter-site tests.",
            ],
            [
                "M3-C — CRTE track",
                "AD-33 to AD-42 and new variants of four families; the controlled egress and the lab's own tenant (chapter 16).",
            ],
            [
                "M4 — Observability",
                "AD-30; logs, evaluation and defensive repetition of the exercise.",
            ],
            [
                "M5 — Catalog",
                "The remaining 24 families, published in batches with pilots and tests.",
            ],
            [
                "M6 — Optimization",
                "Blue-green, scheduler, quotas, coordinated snapshots and metrics.",
            ],
        ],
        first=140,
    )
    s += [
        h2("10.1 Decisions to record"),
        p(
            "Architectural decisions are recorded in short ADRs: the choice of provider, the state strategy, "
            "the network between clusters, template conventions, the secrets model, how students reach the "
            "lab, the reset strategy and the acceptance criteria. Each ADR explains the context, the "
            "alternatives considered, the decision and its consequences. A decision can be revisited when "
            "capacity measurements or compatibility problems call for it, without retroactively changing what "
            "earlier versions meant."
        ),
        p(
            "The project works with small pull requests, independent review and CI. A scenario's author "
            "defines the experience and the criteria; another reviewer checks consistency, safety and teaching "
            "quality; the infrastructure maintainer answers for isolation and operation. In a personal homelab "
            "one person may hold every role, but the verification steps still apply."
        ),
        h2("10.2 Distribution to the community"),
        p(
            "An open-source release must include installation instructions, minimum requirements, a version "
            "matrix, a licensing policy and recovery procedures. The repository distributes automation code, "
            "schemas, documentation and synthetic data, never proprietary ISOs, Windows images, license keys "
            "or third-party information. The project defines a license for its own code and respects the "
            "licenses of its dependencies. GOAD and Ludus can inform architectural decisions [4, 5], but "
            "reusing their components requires reviewing their licenses."
        ),
        p(
            "The platform's version is independent of each family's revision. A scenario can be planned, "
            "experimental, validated, awaiting regression or retired, and the published catalog must show that "
            "status. The maintainer records the image and dependency versions actually tested and lists the "
            "known limitations. Support for every version of Windows or Proxmox must never be announced "
            "without evidence."
        ),
        p(
            "The project can support study for PNPT, CRTP, CRTO and CRTE, but it uses no private course or exam "
            "content and is not official coverage of those certifications. Its curricular value lies in practicing "
            "investigation, identity analysis, documentation and impact assessment, together with automating "
            "and safely operating the infrastructure itself."
        ),
    ]
    # ── 11 ─────────────────────────────────────────────────────────────────────────────
    s += h1("11. Technical references")
    s += [
        p(
            "The references below are starting points for the implementation and must be checked again when "
            "versions are selected. The catalog and the interfaces described in this document are the "
            "project's own proposals; they are not features attributed to the projects cited."
        ),
    ]
    s += refs(
        [
            (
                "[1] Terraform Provider for Proxmox VE — bpg/proxmox.",
                "https://registry.terraform.io/providers/bpg/proxmox/latest/docs",
            ),
            (
                "[2] Ansible — the microsoft.ad collection.",
                "https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html",
            ),
            (
                "[3] Ansible — the ansible.windows collection.",
                "https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html",
            ),
            (
                "[4] Orange Cyberdefense — Game of Active Directory.",
                "https://github.com/Orange-Cyberdefense/GOAD",
            ),
            ("[5] Ludus — documentation.", "https://docs.ludus.cloud/docs/intro/"),
            (
                "[6] Proxmox — Cluster Manager.",
                "https://github.com/proxmox/pve-docs/blob/master/pvecm.adoc",
            ),
            (
                "[7] Microsoft Learn — Best practices for securing Active Directory.",
                "https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/plan/security-best-practices/best-practices-for-securing-active-directory",
            ),
            (
                "[8] MITRE ATT&amp;CK — Active Directory Configuration (M1015).",
                "https://attack.mitre.org/mitigations/M1015/",
            ),
            (
                "[9] Ludus — GOAD integration.",
                "https://docs.ludus.cloud/docs/environment-guides/goad/",
            ),
        ]
    )
    return s
