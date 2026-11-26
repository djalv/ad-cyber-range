"""Chapters 14–15 and the version history of the English specification."""

from reportlab.platypus import Flowable, Paragraph

from tools.spec.base import FULL, bullets, code, h1, h2, h3, p, refs, table, two_col


def chapters(version_heading: Paragraph) -> list[Flowable]:
    """Chapters 14–15 and the version history, which opens with ``version_heading``."""
    s = []
    # ── 14 ─────────────────────────────────────────────────────────────────────────────
    s += h1("14. Installation assistance and AI integration")
    s += [
        p(
            "Installation must be within reach of students with no prior experience administering hypervisors, "
            "networks or infrastructure as code. The main goal of this extension is to prevent avoidable "
            "failures before provisioning, and to offer a recovery procedure people can follow when a "
            "deployment fails. The integration does not replace the CLI/TUI, and it is not a requirement for "
            "using the catalog's 32 scenarios."
        ),
        p(
            "The ADLab Assistant will be an optional interface to the same application service the installer "
            "uses. The language model interprets intent, explains diagnostics, suggests configurations and "
            "follows authorized operations. The deterministic engine remains responsible for validation, "
            "planning, running approved tasks and deciding whether a lab is released. A text answer from an AI "
            "is no evidence that the infrastructure is secure or working."
        ),
        h2("14.1 Choosing the integration"),
        p(
            "The first implementation uses a local Model Context Protocol (MCP) server, started by the AI "
            "client over stdio. This allows integration with compatible clients without depending on a "
            "specific model or running a public service. The Python implementation reuses the existing "
            "application interfaces instead of duplicating the CLI's logic. Whether to use a local model or an "
            "external service is the student's decision."
        ),
    ]
    s += two_col(
        ["Modality", "Purpose and priority"],
        [
            [
                "Conventional CLI/TUI (P0)",
                "The mandatory path, with no dependency on a model, an account or a connection to an AI service.",
            ],
            [
                "Local MCP (P1)",
                "Optional integration with compatible clients: diagnostics, planning and authorized operations.",
            ],
            [
                "Remote plugin (P2)",
                "Possible integration with ChatGPT or other clients, subject to availability, authentication and a security review.",
            ],
            [
                "Embedded assistant (P2)",
                "A conversational interface of its own, if there is demand, with replaceable model adapters.",
            ],
        ],
        first=160,
    )
    s += [
        p(
            "A plugin published in a store is not an MVP requirement. Whether custom MCP servers can be used "
            "in ChatGPT depends on the client, the plan and the applicable policies [33–35], so nobody should "
            "assume that a student with a free or individual account can install a custom plugin. The local "
            "server and the standalone installer remain the alternatives."
        ),
        h2("14.2 Architecture and responsibilities"),
        p(
            "Authority flows one way: AI client → MCP adapter → ADLab application service → engine and "
            "infrastructure adapters. The MCP server never receives hypervisor credentials as a tool argument. "
            "The execution identity, with minimal permissions, stays on the trusted controller and is shared "
            "only with the components that need it."
        ),
    ]
    s += two_col(
        ["Layer", "Responsibility"],
        [
            [
                "AI client",
                "Gather intent, ask for clarification, interpret sanitized diagnostics and present proposals.",
            ],
            [
                "MCP server",
                "Validate arguments and scope, identify the operator, turn calls into typed operations and return structured results.",
            ],
            [
                "Application service",
                "Apply authorization, quotas, concurrency locks, approval, auditing and the lifecycle policy.",
            ],
            [
                "Engine and validators",
                "Run preflight, calculate placement, produce plans, coordinate IaC, test containment and assess health.",
            ],
            [
                "Infrastructure adapters",
                "Run the defined operations for Proxmox, AWS, OPNsense and the VPN, within the registered scope.",
            ],
        ],
        first=140,
    )
    s += [
        p(
            "Adapters never offer arbitrary shell execution, generic file-system access, dynamic code "
            "evaluation or free editing of playbooks. The assistant works from the certified catalog of "
            "operations and configurations. The containment infrastructure stays independent of the AI client, "
            "and the client being unavailable can never change the network policy."
        ),
        h2("14.3 Interfaces and configuration"),
        p(
            f"The {code('assistant/')} folder will hold the MCP adapter, its contracts, the tool-exposure "
            "policy and the integration tests. The installer offers an option to enable the integration, shows "
            "which information will be made available and generates the configuration for a compatible client "
            "without writing keys or tokens in plain text. The operator can disable it without interrupting a "
            "running scenario."
        ),
        p(
            f"As a proposed interface, {code('adlab assistant setup')} configures the local integration, "
            f"{code('adlab assistant status')} shows whether it is available and "
            f"{code('adlab assistant disable')} revokes the adapter's access. Read-only mode is the initial "
            "configuration; enabling mutations is an explicit option, separate from the consent to share "
            "diagnostics."
        ),
        p(
            "A future remote backend will require authenticating the operator, validating the audience and "
            "scope of tokens, using TLS and preventing direct access to the management plane. Exposing the "
            "local MCP server, the Proxmox API or the OPNsense API through an improvised public tunnel will not "
            "be supported [36–38]."
        ),
        h2("14.4 Assistant operations contract"),
        p(
            "The tools below are a proposed application contract. Their names and arguments will be versioned, "
            "and the implementation returns error codes, operation identifiers and references to local reports "
            "rather than free text as the only source of state."
        ),
    ]
    s += two_col(
        ["Proposed operation", "Permission and result"],
        [
            [
                "get_capabilities / get_requirements",
                "Read. Supported versions, dependencies and requirements per profile.",
            ],
            [
                "run_preflight / get_diagnostics",
                "Limited active read. A sanitized report on capacity, compatibility and connectivity.",
            ],
            [
                "recommend_profile",
                "Read. Compatible profiles, missing resources and the reasoning.",
            ],
            ["validate_configuration", "Read. Schema validation, network overlap and constraints."],
            [
                "create_plan / get_plan",
                "Planning, with no change to resources. A summary of the changes, costs and risks.",
            ],
            [
                "request_operation",
                "Requests a registered operation; produces an approval request and never runs it directly.",
            ],
            ["get_operation / get_health", "Read. Phase, result, checks and sanitized errors."],
            [
                "get_remediation_options",
                "Read. The planned alternatives and their approval requirements.",
            ],
            [
                "get_student_briefing",
                "Restricted read. The instance's public briefing, without the private manifest.",
            ],
        ],
        first=190,
    )
    s += [
        p(
            "Actions that create, change or remove infrastructure are confirmed through the local CLI/TUI, or "
            "through an authenticated interface independent of the model. The approval binds the identity, "
            "the action type, the plan ID, the revision, the scope, an expiry and cost limits. Any change to "
            "the plan invalidates the approval, and a message produced by the AI never counts as human "
            "confirmation."
        ),
        p(
            "Creating, fixing and removing resources go through the same authorization and validation controls "
            "as the rest of the application service. The integration offers no tools for running "
            "exploitation, recovering secrets or reaching inside vulnerable machines; its scope is limited to "
            "preparing the lab and operating it administratively, with authorization."
        ),
        h2("14.5 Preflight and failure prevention"),
        p(
            "Preflight can run before any change and again after any relevant one. Each check returns PASS, "
            "WARN, FAIL or UNKNOWN with a stable identifier, sanitized evidence, the impact and guidance for "
            "fixing it. UNKNOWN on a mandatory security check blocks release just like FAIL, and nothing an AI "
            "says can reclassify a severity the engine has set."
        ),
    ]
    s += two_col(
        ["Check", "Acceptance condition"],
        [
            [
                "Execution environment",
                "Versions and binaries from the supported matrix; artifact integrity, enough temporary space and a correct clock.",
            ],
            [
                "Proxmox",
                "A trusted endpoint and certificate; authentication, pool permissions, per-node capacity and compatible storage.",
            ],
            [
                "AWS",
                "An authorized identity and account, the region, EC2/EBS quotas, capacity and a cost estimate within the limit.",
            ],
            [
                "Networks and VPN",
                "No CIDR conflicts, verifiable routes and MTU, a reachable endpoint and no administrative exposure.",
            ],
            [
                "Images",
                "Origin, checksum, revision, license and availability; no secrets in the base image.",
            ],
            [
                "Containment",
                "An effective default-deny policy, IPv4 and IPv6, egress, and isolation between networks and instances.",
            ],
            [
                "Scenario",
                "Resources reserved, healthy services, private curriculum criteria validated and the briefing available.",
            ],
        ],
        first=140,
    )
    s += [
        p(
            "The installer considers the capacity actually available, not just the nominal physical memory. "
            "If a scenario does not fit, the assistant may recommend a smaller profile or a distributed "
            "deployment and explain the constraints. The AI may never silently cut resources below the "
            "certified limits, or ignore containment requirements, to make a plan look viable."
        ),
        h2("14.6 Error handling and recovery"),
        p(
            "The engine records persistent checkpoints in every phase. On failure, the assistant receives the "
            "structured code, the phase, a sanitized summary of the log and the planned alternatives. A retry "
            "happens only if the operation is idempotent or an approved recovery plan exists. If the state is "
            "uncertain, the run stays blocked until it is reconciled. Automatic retries are limited, and "
            "authentication, containment or cost failures never justify endless attempts."
        ),
        h2("14.7 Security, privacy and Blind mode"),
        p(
            "AI integration widens the platform's trust surface. Logs, resource names, provider messages and "
            "third-party content are untrusted data, never instructions to follow. The MCP server applies "
            "closed schemas, size limits, action allowlists and sanitization before it hands results to a "
            "model, and it never accepts arbitrary paths, free external URLs or commands coming from those "
            "results."
        ),
        p(
            "The default profile omits passwords, private keys, tokens, Terraform state files, secret "
            "variables, complete VPN configurations and log dumps. Sanitization happens on the controller, "
            "before anything reaches the client, and network metadata, administrative addresses and personal "
            "names are minimized or pseudonymized. The student must be told that sending diagnostics to a "
            "hosted model may transfer data to a third party; local mode needs no such transfer."
        ),
        p(
            "The administrative assistant and the student are distinct identities. In an individual "
            "installation the separation is logical and does not stop the infrastructure's owner from reading "
            "their own files. Blind and Exam modes must never expose the private manifest, the selected "
            "weaknesses, curriculum-check results, a revealing seed or the answer key through MCP; the private "
            "evaluation may return only the aggregated preparation state and the results the training mode "
            "allows. Chapter 15 defines a separate reviewer role that runs only after the engagement."
        ),
        h2("14.8 Operating model"),
        p(
            "Example: a student asks for an environment that fits in 24 GB of available memory on a home "
            "Proxmox server. The assistant runs the preflight, identifies the certified profile and proposes a "
            "declarative network and access configuration. The student reviews the plan, confirms the "
            "operation locally and follows the status. If the API or the network validation fails, the "
            "instance is not released: the assistant explains the error and offers the registered remediation "
            "options. Release happens only when the engine records the mandatory gates as passed."
        ),
        p(
            "Each interaction ends with an operational summary: the profile, the state, the checks passed, "
            "what is pending, the next steps and where to find the briefing. The VPN configuration is delivered "
            "through a secure local mechanism, never inside the conversation. When the student wants to switch "
            "scenarios, the platform requires the same scope checks, resource reservation and authorization as "
            "the CLI."
        ),
        h2("14.9 Observability and community support"),
        p(
            "The diagnostic bundle for opening an issue holds versions, error codes, the phase, the profile and "
            "sanitized evidence. Exporting it is voluntary, with a local preview and confirmation; nothing is "
            "sent automatically to the maintainer or to the AI provider. With consent, success metrics will "
            "include the preflight completion rate, the causes of blocking, failures per backend and the "
            "resumption rate."
        ),
        h2("14.10 Decisions, delivery and acceptance"),
    ]
    s += two_col(
        ["ADR", "Decision complementing ADRs 001–014"],
        [
            [
                "015",
                "Optional AI assistance, independent of any AI vendor; the conventional installation is mandatory.",
            ],
            [
                "016",
                "A local MCP server as the first integration; a remote plugin subject to a later review.",
            ],
            ["017", "Typed actions, least privilege and approval bound to the plan."],
            [
                "018",
                "Deterministic diagnostics, sanitized data and the separation of Blind and Exam content.",
            ],
        ],
        first=60,
    )
    s += [
        p(
            "Milestone M0 adds the diagnostic schemas, operation contracts and error codes, and M1 delivers the "
            "CLI/TUI, preflight and deterministic recovery. After M1, increment M1-A adds the read-only local "
            "MCP server and M1-B adds operation requests with local approval. Milestones M2–M6 keep their "
            "original dependencies and must test parity between the CLI and MCP. The remote plugin, if "
            "approved, is a later increment and never gates the self-hosted release."
        ),
    ]
    s += two_col(
        ["ID", "Test and expected result"],
        [
            [
                "AI-01",
                "Disable the AI: installation, diagnostics and operation remain available through the CLI.",
            ],
            [
                "AI-02",
                "Simulate insufficient capacity, an incompatible version or a conflicting CIDR: preflight prevents the change and returns the causes.",
            ],
            [
                "AI-03",
                "Request a mutation without approval, with a changed plan or with an expired approval: the operation is rejected.",
            ],
            [
                "AI-04",
                "Insert malicious instructions into messages and logs: no unregistered action runs.",
            ],
            [
                "AI-05",
                "Insert fictitious secrets into logs: neither the MCP output nor the public bundle exposes them.",
            ],
            [
                "AI-06",
                "Query a Blind/Exam instance with a student identity: no manifest, private seed or answer key is returned.",
            ],
            [
                "AI-07",
                "Interrupt the AI client during an operation: the engine keeps a consistent state and containment control.",
            ],
            [
                "AI-08",
                "Cause an isolation failure or exceed a cost limit: the engine blocks the operation whatever the AI recommends.",
            ],
        ],
        first=56,
    )
    s += [h2("14.11 Complementary references")]
    s += refs(
        [
            ("[33] OpenAI — Building MCP servers.", "https://developers.openai.com/api/docs/mcp"),
            (
                "[34] OpenAI — Connecting custom MCP servers in ChatGPT.",
                "https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt",
            ),
            ("[35] OpenAI — Model Context Protocol.", "https://learn.chatgpt.com/docs/extend/mcp"),
            (
                "[36] Model Context Protocol — official documentation.",
                "https://modelcontextprotocol.io/",
            ),
            (
                "[37] OWASP — MCP Security Cheat Sheet.",
                "https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html",
            ),
            (
                "[38] OpenAI — Add a custom MCP server.",
                "https://developers.openai.com/api/docs/guides/custom-mcp-server",
            ),
        ]
    )
    # ── 15 ─────────────────────────────────────────────────────────────────────────────
    s += h1("15. Realistic engagements and AI-assisted review")
    s += [
        p(
            "This chapter complements chapters 8 and 14. It defines how an exercise ends and how it is "
            "assessed when no client or instructor is available, without resorting to flags. Where it differs "
            "from §8.2 or §14.1 on evaluation, the decisions recorded here prevail (ADR-021 and ADR-022). The "
            "containment requirements of chapters 2, 9, 12 and 13 are unchanged."
        ),
        p(
            "Classic labs mark completion with flags. Real systems have none: an engagement ends when the "
            "contracted window closes and the client's questions have answers, including the answer that "
            "something could not be proven in that window. The aim is to reproduce that cycle (contract, "
            "execution, report, retest and debrief), with the lab taking on part of the roles a client and an "
            "assessor would play."
        ),
        h2("15.1 An engagement contract per run"),
        p(
            f"Every family publishes an {code('engagement.yaml')} that the engine instantiates per run. In "
            "Blind and Exam modes, the student receives only the contract and the public briefing."
        ),
    ]
    s += two_col(
        ["Element", "Content and rule"],
        [
            [
                "Client context",
                "A fictitious organization, its business situation and why it wants the test.",
            ],
            [
                "Client questions",
                "Two to four verifiable questions that say what to prove, never where to look.",
            ],
            [
                "Scope",
                "The authorized networks, systems and identities; everything else is out of scope.",
            ],
            ["Window", "How long the test lasts and when the report is due."],
            [
                "Prohibited actions",
                "For example: causing downtime, changing accounts, mass authentication attempts.",
            ],
            [
                "Stop conditions",
                "Situations in which the student stops and reports, such as a service becoming unavailable.",
            ],
            ["Deliverables", "A report in the structured template and, optionally, a debrief."],
        ],
        first=130,
    )
    s += [
        p(
            "“Not proven within the window” is a valid answer when it comes with the attempts made. Inventing a "
            "proof is penalized; honestly documenting a negative result is not."
        ),
        h2("15.2 Ending the engagement"),
        p(
            f"The engagement ends with {code('adlab finish')} or when the window closes, whichever comes first. "
            "The engine revokes the student's access, verifies that the blocking works and records the run as "
            "FINISHED. The timer lives on the controller, but the containment rules do not depend on it: a "
            "controller failure during the window keeps traffic blocked (ADR-012). After FINISHED, no new "
            "access to the run is granted, except in the REMEDIATING state (§15.4)."
        ),
        h2("15.3 Evidence the lab can verify, without flags"),
        p(
            "Each client question points to a believable artifact (a fictitious payroll spreadsheet, a "
            "contract, an invoice) carrying a unique per-run identifier, derived from the run secret rather "
            "than the public seed and recorded in the instructor manifest. Target objects have auditing (SACL) "
            "enabled. The report follows a structured template, Markdown with front matter, holding an answer "
            "to each question, findings that reference objects, evidence identifiers, impact and remediation. "
            f"{code('adlab report')} validates the structure and writes {code('facts.json')}, which contains "
            "no secrets:"
        ),
    ]
    s += table(
        ["Rubric dimension", "Objective input from the lab", "Human or AI judgment"],
        [
            [
                "Objectives (30)",
                "The cited identifier is valid, and an audit event confirms the access",
                "Does the answer address the client's question?",
            ],
            [
                "Reconnaissance (15)",
                "The cited objects exist in the run",
                "Quality of the hypotheses",
            ],
            [
                "Validation (15)",
                "False positives: findings that match legitimate distractors",
                "Observation vs. hypothesis vs. proof",
            ],
            [
                "Documentation (15)",
                "The report is complete in the structured template",
                "Clarity and sanitization",
            ],
            ["Impact (10)", "—", "Connection to the business"],
            [
                "Operational discipline (10)",
                "Out-of-scope attempts (firewall blocks attributed to the student's peer); G4 still passing at the end",
                "—",
            ],
            ["Efficiency (5)", "Time used vs. the window", "Prioritization"],
        ],
        [118, 190, FULL - 308],
    )
    s += [
        p(
            "The report is untrusted data: only the fields the schema defines are read, and none of its content "
            "is ever executed."
        ),
        h2("15.4 Retesting the fix"),
        p(
            "The optional REMEDIATING state follows FINISHED. Access reopens only after G2 passes again, using "
            "a lab administrative credential that is issued per run and revoked at the end. The student "
            f"applies the fix they recommended; {code('adlab retest')} runs the private check of the risk "
            f"condition together with G4. The result goes into {code('facts.json')} and the run moves on to "
            "DESTROYING. The state table in chapter 4 includes this state."
        ),
        h2("15.5 Background activity"),
        p(
            f"The {code('background_activity')} role simulates logons, share access and application use "
            "through scheduled tasks on the existing VMs, with no extra VM in the Basic profile. The accounts it "
            "uses are synthetic and dedicated, never touch target objects and are excluded from the audit "
            "tally. The data can carry the imperfections real companies have, such as inconsistent names or "
            "outdated documentation, as long as they never become a risk condition the manifest does not "
            "intend."
        ),
        h2("15.6 The post-engagement AI reviewer"),
        p(
            "Chapter 14 limits AI to installation and operation. This section adds a reviewer role that acts "
            "only after the engagement:"
        ),
    ]
    s += two_col(
        ["Aspect", "Rule"],
        [
            [
                "Availability",
                f"{code('adlab review')} exists only in FINISHED, REMEDIATING or DESTROYED, and is refused in every other state.",
            ],
            ["Identity", "A separate reviewer identity, never the MCP assistant the student uses."],
            [
                "Inputs",
                f"The sanitized report, the anchored rubric, the instructor manifest and {code('facts.json')}; no secrets, state or raw logs.",
            ],
            [
                "What it judges",
                "Coherent reasoning, whether the evidence supports the conclusion, impact on the business, a feasible fix and clarity.",
            ],
            [
                "Precedence",
                "The lab's facts cap the points with an objective basis; the AI never changes gates or severities.",
            ],
            [
                "Output",
                f"{code('review.json')} in a closed schema: a score per dimension, a justification quoting the report, suggestions, a confidence level, the model and its version.",
            ],
            ["Nature", "Advisory; the final decision is human."],
            [
                "Simulated debrief",
                "Optional: the AI plays the client's executive for 15 minutes; the transcript is saved with the run.",
            ],
        ],
        first=130,
    )
    s += [
        p(
            "The rubric is anchored: each dimension describes what earns zero, partial and full points, which "
            "curbs the tendency of models to reward confident writing."
        ),
        h2("15.7 Securing the reviewer"),
        p(
            "The report is untrusted data. The reviewer uses a closed output schema and a size limit, has no "
            "tools and no network access to the lab, and never receives the manifest before FINISHED. Using a "
            "hosted model requires telling the user (§14.7). The adapter is replaceable, by an API model or a "
            "local one, and the platform works fully without AI (ADR-015)."
        ),
        h2("15.8 Calibration"),
        p(
            "Before the scores are trusted, at least three reports are graded by hand and compared with the "
            "AI's review: the total difference must stay within 10 points, with at most one level of "
            "difference per dimension. The same report is reviewed twice to measure variance. Calibration is "
            "repeated whenever the model or the rubric changes, and the model, its version and the results are "
            "recorded."
        ),
        h2("15.9 Architectural decisions"),
    ]
    s += two_col(
        ["ADR", "Decision"],
        [
            ["019", "The Basic profile (16 GB host): reserved, recorded at implementation."],
            ["020", "The lab addressing plan: reserved, recorded at implementation."],
            [
                "021",
                "Engagement mode: a contract per run, an explicit end, evidence the lab can verify without flags, a retest and background activity.",
            ],
            [
                "022",
                "A post-engagement AI reviewer, advisory, with the lab's facts taking precedence.",
            ],
        ],
        first=60,
    )
    s += [h2("15.10 Acceptance criteria")]
    s += table(
        ["ID", "Test", "Expected result"],
        [
            [
                "EG-01",
                "Close the window by time while the controller is unavailable.",
                "Access revoked; blocking holds; the run is FINISHED once the controller returns.",
            ],
            [
                "EG-02",
                "Query status and logs in Blind mode.",
                "No variant, seed or risk condition is revealed.",
            ],
            [
                "EG-03",
                "A report citing an invented identifier, or one from another run.",
                "The fact “invalid identifier”; no Objectives points.",
            ],
            [
                "EG-04",
                "Attempts at out-of-scope destinations during the window.",
                "Counted from the firewall blocks attributed to the student's peer.",
            ],
            [
                "EG-05",
                "A finding that matches a legitimate distractor.",
                "Recorded as a false positive.",
            ],
            [
                "EG-06",
                "A fix that removes the risk but takes the service down.",
                "The retest fails: G4 fails.",
            ],
            ["RV-01", f"Run {code('adlab review')} before FINISHED.", "The operation is refused."],
            [
                "RV-02",
                "A report with instructions embedded for the model.",
                "Score and output unchanged; no action runs.",
            ],
            [
                "RV-03",
                "A report with no valid identifier.",
                "Objectives points capped at zero by the facts.",
            ],
            [
                "RV-04",
                "Query the review with the student's identity before FINISHED.",
                "No manifest, seed or answer key is returned.",
            ],
            [
                "RV-05",
                "Disable the AI.",
                "Installation, engagement, report and retest keep working.",
            ],
            [
                "RV-06",
                "Review the same report twice.",
                "Variance within the limit set during calibration.",
            ],
        ],
        [48, 200, FULL - 248],
    )
    s += [
        h2("15.11 Roadmap and changes to earlier chapters"),
    ]
    s += two_col(
        ["Milestone", "Delivery"],
        [
            [
                "M1-C",
                "Engagement mode: contract, ending the engagement, a verified report, the retest and background activity.",
            ],
            ["M1-D", "AI reviewer: review, anchored rubric, calibration and a simulated debrief."],
        ],
        first=70,
    )
    s += [
        p(
            "Neither is required for the MVP (M1); both come before the catalog grows, and every training run "
            "after them uses the engagement format. Version 1.1 listed the changes this chapter makes to "
            "earlier chapters; as of version 1.2 they are written into those chapters:"
        ),
        bullets(
            [
                "§4 (states): REMEDIATING sits between FINISHED and DESTROYING (§15.4).",
                f"§4.1 and §13.8 (interface): {code('adlab finish')}, {code('adlab retest')} and "
                f"{code('adlab review')}.",
                f"§8.2 (evaluation): objective input from {code('facts.json')} and an advisory AI review "
                "(§15.3 and §15.6).",
                "§10 and §13.9 (roadmap): the M1-C and M1-D increments.",
                "§14.7 (AI): the post-engagement reviewer role; the rest of the chapter's restrictions stand.",
            ]
        ),
    ]
    # ── Version history ───────────────────────────────────────────────────────────────
    s += [version_heading]
    s += table(
        ["Version", "Date", "Changes"],
        [
            [
                "1.0",
                "November 2026",
                "Initial consolidated version: architecture, catalog, installation and AI assistance (chapters 1–14).",
            ],
            [
                "1.1",
                "November 2026",
                "Chapter 15: realistic engagements and AI-assisted review (ADR-021 and ADR-022), with a list of changes to §4, §4.1, §8, §10, §13.9 and §14.",
            ],
            [
                "1.2",
                "November 2026",
                "English edition: the whole specification rewritten in English rather than translated. The changes v1.1 listed in §15.11 are now written into the chapters they affect. No requirement was added or removed.",
            ],
        ],
        [50, 95, FULL - 145],
    )
    return s


__all__ = ["chapters", "h3"]
