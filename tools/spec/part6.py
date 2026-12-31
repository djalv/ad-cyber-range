"""Chapter 16 and the version history of the English specification."""

from reportlab.platypus import Flowable, Paragraph

from tools.spec.base import FULL, bullets, code, h1, h2, h3, note, p, refs, table, two_col

# The learning objectives by number, in the project's own words, and who practises them.
OBJECTIVES = [
    [
        "1",
        "Reading a domain: permissions, policies, Restricted Groups",
        "AD-06, AD-13*, AD-16, AD-22",
    ],
    [
        "2",
        "Local privilege: services, inherited handles, administrators",
        "AD-07*, AD-10",
    ],
    ["3", "Windows LAPS: where it is used and who reads it", "AD-03, AD-19"],
    ["4", "Secrets that applications protect with DPAPI", "AD-08*"],
    ["5", "A gMSA, its readers, and a host with application control", "AD-19, AD-41"],
    ["6", "The succession of a dMSA", "AD-40"],
    ["7", "Rights over groups, and acting with a ticket", "AD-06, AD-11, AD-16"],
    [
        "8",
        "Resource-based delegation, and what a browser keeps",
        "AD-08*, AD-12",
    ],
    ["9", "AD CS inside a forest", "AD-17*, AD-18"],
    ["10", "WMI filters, organizational units and key credentials", "AD-13*, AD-21, AD-40"],
    ["11", "Entra Connect and password hash synchronization", "AD-42"],
    ["12", "From a child domain to the root by the trust's key", "AD-33"],
    ["13", "From a child domain to the root by the KRBTGT key", "AD-33"],
    ["14", "Resource-based delegation across a forest trust", "AD-35"],
    ["15", "Sites, and a policy linked to one", "AD-34"],
    ["16", "AD CS across a forest trust", "AD-36"],
    ["17", "SID filtering, SMB and WinRM in another forest", "AD-35"],
    ["18", "SQL Server links to another forest", "AD-14, AD-37"],
    ["19", "Principals of another forest: memberships and permissions", "AD-24"],
    ["20", "The administrative forest and its shadow principals", "AD-39"],
    ["21", "Transitivity: a domain with no direct trust", "AD-38"],
    ["Bonus", "Defender for Endpoint and application control", "AD-30, AD-41"],
]


def chapters(version_heading: Paragraph) -> list[Flowable]:
    """Chapter 16 and the version history, which opens with ``version_heading``."""
    s = []
    s += h1("16. CRTE track, cheap cloud and hybrid identity")
    s += [
        p(
            "This chapter adds a track of ten families that practises the learning objectives of the CRTE, and "
            "decides three things the track needs: how a lab may use the keys of its own domains, when a run "
            "goes to the cloud and what it may cost, and how a machine of the lab may talk to Microsoft's "
            "services without weakening the containment of every other one. Where it differs from an earlier "
            "chapter, this one prevails for the families of the track."
        ),
        h2("16.1 Learning objectives and families"),
        p(
            "The objectives are identified by their number and described in the project's own words. An asterisk "
            "marks a family of the four levels that gains a new variant for the objective. An objective counts "
            "as covered when at least one of its families has been trained on, with a report and a retest that "
            "passed; having a lab, or a study text, is not enough."
        ),
    ]
    s += table(["LO", "What it practises", "Families"], OBJECTIVES, [44, FULL - 190, 146])
    s += [
        h2("16.2 Lean topologies and a run's own keys"),
        p(
            "A family of the track uses the smallest topology that holds its objective: Server Core controllers "
            "of 2 GB, one or two servers, and a workstation only where the objective needs one. The planning "
            "estimate is 4 to 10 GB per run, and the largest run measured on the 16 GB host has 10 GB; each "
            "family is measured before it is called supported. A topology that does not fit goes to the cloud "
            "before it loses a machine its objective needs."
        ),
        p(
            "Until now no family handed out cryptographic material. AD-33 cannot be practised that way, because "
            "the key of a trust and the key of the KRBTGT account are its subject. The rule for the track is "
            "therefore narrower:"
        ),
        bullets(
            [
                "The engagement contract says that the family allows it; for every other family the old rule stands.",
                "Only keys of the run itself may be used, only inside the run, and only until its end. A key of "
                "another run, of the platform or of the tenant is out of scope.",
                "A key never enters a report, an issue or the repository. The evidence names the account and "
                "the kind of key; the report check refuses a document that contains one.",
                "Gate G6 proves that the domains whose keys they were no longer exist.",
            ]
        ),
        h2("16.3 Home first, and a cheap cloud for the rest"),
        p(
            "The home hosts run everything that fits in them, including the whole track except the tenant of "
            "AD-42. The reference lab has three: 16 GB with the gateway and the controller, a laptop of 8 GB and "
            "a desktop of 16 GB. They hold about 27 GB of machines, and by the current estimates every "
            "family fits except AD-31 (29 GB) and AD-32 (30.5 GB). The cloud takes what does not fit, for "
            "the hours of an engagement, at the lowest price that keeps the containment of chapter 12. It is "
            "never the default, and a home installation without a cloud account stays complete for every family "
            "that fits."
        ),
    ]
    s += two_col(
        ["Rule", "How it is enforced"],
        [
            [
                "Spot first",
                "Windows machines run on Spot, with persistent requests that stop when AWS takes the capacity back. On-Demand needs an explicit option. The gateway is On-Demand: the boundary is never the machine that disappears.",
            ],
            [
                "The cheapest place",
                "The plan reads the current prices per region and zone, and proposes the cheapest one the latency allows. A price in a document is never used to approve a run.",
            ],
            [
                "Two ceilings",
                "US$ 20 a month for every cloud bill together, taxes included, and one per run (proposed: US$ 15). Above either, the engine refuses: one large engagement a month is the most it allows. Quotas in the account are no larger than the biggest planned run.",
            ],
            [
                "Pay only while training",
                "Machines are stopped between sessions, and a time to live in the account itself stops and then removes a forgotten run. The bill is compared with the estimate after every destroy.",
            ],
            [
                "No Windows client",
                "Windows 10 and 11 need dedicated hosts on AWS, which is not cheap. A family uses a server as its workstation there, or stays at home.",
            ],
        ],
        first=120,
    )
    s += [h3("What it is expected to cost")]
    s += table(
        ["Run", "Per hour, Spot", "Per hour, On-Demand", "Whole family, Spot", "On-Demand"],
        [
            ["3 machines (a pilot of 8 h)", "US$ 0.12", "US$ 0.21", "US$ 1", "US$ 2"],
            ["8 machines, 24 h on", "US$ 0.27", "US$ 0.52", "US$ 11", "US$ 17"],
            ["12 machines, 24 h on", "US$ 0.40", "US$ 0.76", "US$ 16", "US$ 25"],
        ],
        [150, 72, 82, FULL - 374, 70],
    )
    s += [
        note(
            "Planning estimate with prices read on 31 December 2026: Windows t3a.medium (2 vCPU, 4 GB) at US$ "
            "0.0254 on Spot in us-east-2 and US$ 0.056 On-Demand in us-east-1, 50 GB of gp3 per machine at US$ "
            "0.08 per GB-month, and an On-Demand gateway with one public address at US$ 0.025. A whole family "
            "includes its disks for five days. It excludes taxes, traffic and surplus CPU credits, which the "
            "pilots measure."
        ),
        p(
            "The disks cost the same on Spot and On-Demand and are half of a large family's bill, so a family done "
            "in fewer days costs less. More memory at home is the alternative: with 32 GB in the desktop, every "
            "family fits on the three hosts. The capacity decision compares both with the prices of that day, and "
            "decides whether the cloud backend is needed yet."
        ),
        h2("16.4 The controlled egress"),
        p(
            f"The rule does not change: {code('policy.egress: deny')} is the only value a manifest accepts, and "
            "vulnerable machines have no route to the Internet. Two families need Microsoft's services, and they "
            "get a contract of their own, reviewed as a firewall change:"
        ),
        bullets(
            [
                "It names one machine role, a list of names on port 443, the reason and an expiry. The "
                "synchronization server of AD-42 uses one list, and the monitored servers of AD-41 another.",
                "A filtering proxy outside the run compares the name each connection asks for with the list. It "
                "does not decrypt the traffic. The machine still has no default route, and external names are "
                "resolved by the proxy only.",
                "The engine opens it after the containment gates, and closes it on finish, expiry, failure and "
                "destroy. If the proxy, the gateway or the controller fails, it stays closed.",
                "Gate G2g tests it from both sides, and the other containment gates run again with it open.",
            ]
        ),
        p(
            "What the rule accepts must be said plainly. A machine of the exercise can send data to the listed "
            "services, so the lists are short, the data is synthetic, and the student is told in the rules of "
            "engagement that this path is not part of the scope."
        ),
        h2("16.5 The lab's own Entra ID tenant"),
        p(
            "AD-42 uses a real tenant, because the behavior under study belongs to the service and cannot be "
            "simulated honestly. The recommended form is an Azure free account opened only for the lab: its "
            "sign-up creates the tenant, Entra ID Free includes directory synchronization, and the same "
            "subscription later holds the endpoint sensor of section 16.6. The maintainer opens it; the "
            "platform never creates an account."
        ),
    ]
    s += two_col(
        ["Alternative", "Why it is not the first choice"],
        [
            [
                "A new tenant from the admin center",
                "Microsoft offers it to customers who already pay for a license.",
            ],
            [
                "A Microsoft 365 trial",
                "It ends after a month, and an exercise must be repeatable.",
            ],
            [
                "An existing tenant, personal or from work",
                "Refused. Real identities never share a tenant with the lab.",
            ],
            [
                "A simulated tenant",
                "It would test the simulator. It remains the last resort for the study of the lab's side only.",
            ],
        ],
        first=170,
    )
    s += [
        bullets(
            [
                "Administration by a cloud-only account with MFA, plus one break-glass account; security defaults "
                "on; the default domain, with no mailbox, guest or company in it.",
                "Synthetic people only, from one organizational unit, removed with the run. The engine refuses a "
                "tenant whose identifier is not the registered one.",
                "Microsoft's rules of engagement for penetration tests apply: tests stay inside this tenant, never "
                "deny a service, and stop at identification in what belongs to Microsoft. The engagement contract "
                "repeats them.",
                "Microsoft Entra Connect Sync needs a server with the full desktop and 6 GB of memory. With the "
                "domain controller, AD-42 takes about 8 GB at home.",
            ]
        ),
        h2("16.6 Microsoft Defender for Endpoint, real or approximated"),
        p(
            "AD-41 is worth more with the sensor companies use, so the real one is the first choice. Defender "
            "for Servers Plan 1, in the lab's subscription, licenses the servers by the hour: after a trial of 30 "
            "days, less than one US cent per server and hour. The servers are onboarded directly, without Azure "
            "Arc, through the controlled egress, and they are offboarded when the run is destroyed. A new "
            "machine may take up to a day to appear in the portal, which the deployment plan must allow for."
        ),
    ]
    s += table(
        ["What is observed", "With the real sensor", "Local profile"],
        [
            [
                "Files and scripts",
                "Defender Antivirus and AMSI",
                "The same: they are part of Windows",
            ],
            [
                "Attack surface reduction",
                "Rules, reported in the portal",
                "The same rules, reported in the event log",
            ],
            [
                "Behavior",
                "Cloud detections, alerts and incidents",
                "Sysmon and the run's collector, with the detections of AD-30. No equivalent to the vendor's models",
            ],
            [
                "Timeline and hunting",
                "The device's timeline and queries",
                "The collector's events, correlated by identity, host and time",
            ],
            [
                "Workstation",
                "Not covered by Defender for Servers",
                "The local profile in every run",
            ],
        ],
        [110, 160, FULL - 270],
    )
    s += [
        p(
            "The run's record says which of the two it had, and a report is judged by what that profile could "
            "show. The exercise is about reading controls, not about defeating them: turning one off is out of "
            "scope, and a gate watches that they stay on."
        ),
        h2("16.7 Architectural decisions"),
    ]
    s += two_col(
        ["ADR", "Decision"],
        [
            [
                "037",
                "Home first, and a cheap cloud for what does not fit, within US$ 20 a month. Accepted; the capacity decision confirms the numbers.",
            ],
            [
                "038",
                "The CRTE track: ten families after the four levels, one technique each, and the rule on a run's own keys. Accepted.",
            ],
            [
                "039",
                "The controlled egress, the lab's own tenant and the real endpoint sensor. Proposed until they are built.",
            ],
            [
                "040",
                "A third home host for capacity: three of five votes for the first one, a second lab cable, and a run packed over the three. Proposed until it is measured.",
            ],
        ],
        first=60,
    )
    s += [h2("16.8 Acceptance criteria")]
    s += table(
        ["ID", "Test", "Expected result"],
        [
            [
                "C-02",
                "AWS takes back a Spot machine, a domain controller included, in the middle of a session.",
                "Student access closes; the run waits, and reopens only after its gates pass again; the window's clock is recorded.",
            ],
            [
                "C-03",
                "Plan a run above the ceiling per run, and one that would exceed the month's.",
                "The engine refuses both before it creates anything, whoever approves them.",
            ],
            [
                "HY-01",
                "Deploy AD-42 with the credentials of another tenant.",
                "Refused by the tenant's identifier; nothing is written to it.",
            ],
            [
                "HY-02",
                "With a list open, try everything outside it: other machines, names, ports, bare addresses, IPv6 and external DNS.",
                "Blocked and counted; the listed names still answer.",
            ],
            [
                "HY-03",
                "Stop the proxy, let the contract expire, turn the controller off.",
                "The path is closed each time, and the rest of the run keeps working.",
            ],
            [
                "HY-04",
                "Destroy a run that used the tenant or the sensor.",
                "No synchronized person, application or onboarded machine of the run remains, and the subscription bills nothing for it.",
            ],
        ],
        [48, 200, FULL - 248],
    )
    s += [
        h2("16.9 Roadmap and changes to earlier chapters"),
        p(
            "Milestone M3-C follows the Advanced catalog (M3) and ships with it in the next release. Its forest "
            "families need only the home hosts; the hybrid ones wait for the event collector of M4, for the "
            "tenant and for the controlled egress. Version 1.3 writes these changes into the chapters they "
            "affect:"
        ),
        bullets(
            [
                "§1.2: a production tenant is out of scope, and hybrid identity is limited to AD-42.",
                "§6.5: the ten families of the track.",
                "§7 and §12.3: sizing of the track.",
                "§10 and §13.9: milestone M3-C and ADRs 037 to 040.",
                "§12.5 and §12.7: the cloud runs on Spot, for what does not fit at home; gate G2g.",
            ]
        ),
        h2("16.10 References"),
        p("Prices, terms and versions must be read again on the day they are used."),
    ]
    s += refs(
        [
            (
                "[39] Amazon EC2 — Spot Instances pricing.",
                "https://aws.amazon.com/ec2/spot/pricing/",
            ),
            (
                "[40] Amazon EC2 — Behavior of Spot Instance interruptions.",
                "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/interruption-behavior.html",
            ),
            (
                "[41] AWS — Windows on AWS, licensing questions.",
                "https://aws.amazon.com/windows/faq/",
            ),
            (
                "[42] Microsoft Learn — Microsoft Entra Connect: prerequisites and hardware.",
                "https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/how-to-connect-install-prerequisites",
            ),
            (
                "[43] Microsoft Learn — Microsoft Entra ID Free.",
                "https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/microsoft-entra-id-free",
            ),
            (
                "[44] Microsoft — Penetration Testing Rules of Engagement.",
                "https://www.microsoft.com/en-us/msrc/pentest-rules-of-engagement",
            ),
            (
                "[45] Microsoft Azure — Defender for Cloud pricing.",
                "https://azure.microsoft.com/en-us/pricing/details/defender-for-cloud/",
            ),
            (
                "[46] Microsoft Learn — Privileged Access Management for AD DS.",
                "https://learn.microsoft.com/en-us/microsoft-identity-manager/pam/privileged-identity-management-for-active-directory-domain-services",
            ),
        ]
    )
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
            [
                "1.3",
                "December 2026",
                "Section 6.5 and chapter 16: the CRTE track (AD-33 to AD-42), a cheap cloud for what does not fit at home, the controlled egress, the lab's own tenant, the endpoint sensor and a third home host (ADR-037 to ADR-040). New gate G2g and criteria C-02, C-03 and HY-01 to HY-04. The first 32 families and the earlier requirements are unchanged, except for §1.2 as listed in §16.9.",
            ],
        ],
        [50, 95, FULL - 145],
    )
    return s[:-1]  # without the last table's space, which would open an empty page
