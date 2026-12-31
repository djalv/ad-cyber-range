"""Chapters 1–5 of the English specification."""

from reportlab.platypus import Flowable

from tools.spec.base import FULL, code, h1, h2, note, p, pre, table, two_col


def chapters() -> list[Flowable]:
    """Chapters 1–5 of the specification, in reading order."""
    s = []
    # ── 1 ──────────────────────────────────────────────────────────────────────────────
    s += h1("1. Goals, scope and principles")
    s += [
        p(
            "A conventional Active Directory lab is built once: install the domain controller, create "
            "users, add servers and then set up whatever conditions a training session needs. That works "
            "for studying one technique, but it falls short when the same person needs to practice "
            "reconnaissance, decision-making and investigation without knowing the infrastructure in "
            "advance. After the first run the topology and the results are familiar, and every change made "
            "during the exercise stays on the machines."
        ),
        p(
            "This project treats each exercise as a disposable instance. The permanent infrastructure holds "
            "only what provisioning needs; the domain, servers, workstations and fictitious business data "
            "belong to the instance. When it ends, the operator can keep the authorized evidence, destroy the "
            "environment and start another. Rebuilding starts from trusted images, never from machines that "
            "were just compromised."
        ),
        p(
            "The catalog has 42 families: 32 on four levels, and a track of ten that practises the CRTE's "
            "learning objectives (section 6.5 and chapter 16). A family defines the skills an exercise "
            "builds and the conditions that never change; a concrete instance has its own names, addresses, "
            "directory objects and resources. Variety is only worth something when it changes the analytical "
            "problem: renaming accounts does not create a new security challenge."
        ),
        p(
            "The platform offers themed exercises, full simulations and defense and investigation activities. "
            "Domain Admin is not a universal goal. Sometimes the goal is to prove a limited data exposure, to "
            "find a misplaced trust boundary or to show that a countermeasure works. The result is measured "
            "against the objective stated in the briefing."
        ),
        h2("1.1 Project requirements"),
    ]
    s += table(
        ["ID", "Verifiable requirement"],
        [
            [
                "R01",
                "Provision and remove an instance through a single interface, without configuring VMs by hand.",
            ],
            ["R02", "Select the family, revision, seed, training mode and execution target."],
            ["R03", "Block student access until networks, services and objectives are validated."],
            ["R04", "Keep exercise traffic away from real networks and administrative interfaces."],
            [
                "R05",
                "Restore a known state by recreating it or through a consistent, validated snapshot.",
            ],
            [
                "R06",
                "Keep the public briefing, the private manifest, secrets and evidence separate.",
            ],
            ["R07", "Record the revision, artifacts, duration, failures and outcome of every run."],
            ["R08", "Support a single host, one or more Proxmox clusters and an AWS EC2 backend."],
        ],
        [56, FULL - 56],
    )
    s += [
        h2("1.2 Limits of the first version"),
        p(
            "The first release serves a single operator or a small group of trusted users. A public "
            "multi-tenant deployment, with self-service for third parties, would need additional "
            "authentication, authorization, quotas, isolation and incident-response controls. Internet access "
            "from vulnerable systems, integration with a production AD or a production tenant, and real "
            "credentials are all out of scope. Hybrid identity is limited to one family, AD-42, in a tenant "
            "that belongs to the lab alone; its synchronization server and the endpoint sensors of AD-41 use "
            "the only exception to the rule on Internet access, the controlled egress of section 16.4. AWS as "
            "a backend is specified in chapter 12, and when it is used in section 16.3."
        ),
        p(
            "Third-party components are implementation references, not a guarantee that their current "
            "versions work together. The support matrix must be built before an installer is published."
        ),
    ]
    # ── 2 ──────────────────────────────────────────────────────────────────────────────
    s += h1("2. Infrastructure and network architecture")
    s += [
        p(
            "The architecture separates a control plane, a virtualization plane and an exercise plane. The "
            "first holds the repository, the infrastructure-as-code tooling and the run metadata. The second "
            "is made of the Proxmox hosts, their storage and their administrative interfaces. The third "
            "contains only disposable machines and networks. The split is more than conceptual: each plane "
            "must have its own communication rules and identities."
        ),
        p(
            "A Linux controller outside the vulnerable environment runs Terraform and Ansible and reaches the "
            "Proxmox APIs over an administrative network. VMs are configured through a controlled "
            "provisioning interface or a temporary management path that is closed or restricted before the "
            "exercise starts. The student reaches only the networks listed in the rules of engagement, "
            "through a training workstation or a dedicated gateway."
        ),
        h2("2.1 Components and responsibility boundaries"),
    ]
    s += two_col(
        ["Component", "Responsibility and limit"],
        [
            [
                "Proxmox VE",
                "Runs the machines and provides pools, storage, bridges and permissions on resources. It does not decide scenario logic.",
            ],
            [
                "Packer",
                "Produces versioned, generalized base images ready for bootstrap. It never embeds instance secrets.",
            ],
            [
                "Terraform",
                "Creates and removes the declared VMs, disks and network resources. It does not control changes the student makes.",
            ],
            [
                "Ansible",
                "Converges system configuration, AD DS, services, synthetic identities and telemetry.",
            ],
            [
                "Scenario engine",
                "Compiles manifests, reserves capacity, coordinates phases, records states and releases the exercise.",
            ],
            [
                "Git and CI",
                "Version code, schemas, documentation and tests. They never store credentials or sensitive evidence.",
            ],
        ],
    )
    s += [
        h2("2.2 Running on two clusters"),
        p(
            "Two independent clusters are two separate administrative domains, even when they share a "
            "physical network. Terraform must keep a separate provider configuration for each, with its own "
            "endpoint, token, node inventory, storage and template mapping. Lab definitions must reference "
            "roles and capabilities, never VM identifiers that exist in only one installation."
        ),
        p(
            "Two nodes in the same cluster are a different topology: there is one management domain, and the "
            "provider configuration can direct machines to the corresponding nodes. Quorum, storage "
            "availability and capacity after losing a node need separate treatment. An external QDevice can "
            "help with quorum in a two-node cluster, but it neither replaces physical redundancy nor "
            "guarantees VM availability [6]."
        ),
        p(
            "Single mode is the starting point: the whole exercise fits in one cluster. In distributed mode, "
            "the machines belong to the same logical instance but are spread across A and B, and the network "
            "must allow the connectivity the exercise's services need. Blue-green mode keeps two independent "
            "exercises with their own networks, identities, states and resource reservations; the next "
            "scenario is offered only after it passes validation. None of these modes implies live migration "
            "between clusters."
        ),
    ]
    s += table(
        ["Mode", "Use", "Condition"],
        [
            [
                "Single",
                "MVP, small scenarios and diagnostics.",
                "The scenario fits in one cluster.",
            ],
            [
                "Distributed",
                "Large or multi-site scenarios.",
                "Connectivity validated and capacity aggregated.",
            ],
            [
                "Blue-green",
                "Prepare B while A is in use.",
                "Each side holds its scenario, with isolation between instances.",
            ],
        ],
        [90, 170, FULL - 260],
    )
    s += [
        h2("2.3 Addressing and containment"),
        p(
            "Each instance receives an address block reserved by the controller and a network identifier that "
            "collides with no other instance or existing network. The example below only illustrates the "
            "organization; the range actually adopted must come from the homelab inventory, its routing and "
            "the VPNs in use. A block can be reused after a confirmed destroy, never during concurrent runs."
        ),
        p(
            "For two clusters at the same site, dedicated VLANs can be carried over explicitly authorized "
            "trunks. For different sites, the alternative is routed lab networks with filtering between them. "
            "Stretching layer 2 between sites is not an Active Directory requirement and should be done only "
            "when the activity calls for it. In every case, the firewall outside the lab is the last barrier "
            "against a mistaken internal configuration."
        ),
    ]
    s += table(
        ["Logical segment", "Example CIDR", "Purpose"],
        [
            ["LAB-CLIENT", "172.29.10.0/24", "Workstations and authorized initial access."],
            ["LAB-SERVER", "172.29.20.0/24", "Member servers and applications."],
            ["LAB-IDENTITY", "172.29.30.0/24", "AD DS, DNS and identity services."],
            ["LAB-DMZ", "172.29.40.0/24", "Fictitious services exposed to the student."],
            ["LAB-TELEMETRY", "172.29.50.0/24", "Event collection, when the scenario includes it."],
        ],
        [118, 118, FULL - 236],
    )
    s += [
        note("Illustrative table; every real management network lies outside this addressing."),
        p(
            "The outer policy must deny traffic to corporate networks, management interfaces, other exercises "
            "and the Internet by default. Provisioning exceptions need an explicit source, destination, "
            "purpose and duration. Maintenance access must not depend on a broad rule between the lab and the "
            "controller. DNS and NTP can come from trusted internal services; updates and dependency "
            "installation must happen in a controlled phase or from artifacts verified in advance."
        ),
        p(
            "Containment must cover IPv6, alternative DNS, default routes, extra interfaces and discovery "
            "services. A successful ping, or a single open port, proves nothing about isolation. Acceptance "
            "must combine inspecting the policy, verifying routes and attempting connections to controlled "
            "test destinations that stand for each boundary. Any failure blocks the exercise's release."
        ),
        h2("2.4 Protecting the administrative layer"),
        p(
            "Proxmox tokens must belong to automation accounts restricted to the pools, templates and storage "
            "they need. The agent that runs configuration tasks must not share the identity students use. "
            "Terraform state can hold confidential information even when values are marked sensitive; it must "
            "be protected at rest, access-controlled and never handed out as part of a briefing."
        ),
        p(
            "The controller needs its own inventory of instances, keyed by a run identifier. Before destroying "
            "resources, the platform reconciles that inventory with the provider's real identifiers and the "
            "ownership tags. Removing VMs through a generic name-prefix search, on a host that also runs "
            "permanent services, is not acceptable."
        ),
    ]
    # ── 3 ──────────────────────────────────────────────────────────────────────────────
    s += h1("3. Image building and configuration")
    s += [
        h2("3.1 Base images with Packer"),
        p(
            "The image pipeline builds Windows Server, Windows client and Linux templates from legally "
            "obtained media. For each image it records the edition, the version, where the media came from, "
            "the checksum when available, the code revision and the tools installed. Virtualization drivers, "
            "the QEMU agent and the bootstrap mechanism are prepared before conversion to a template. The "
            "Windows image must be generalized with the procedure supported for the chosen edition."
        ),
        p(
            "The base must work and be reasonably hardened. Teaching differences belong to the scenario "
            "profile, not to a collection of permanently fragile images. Legacy versions, when they are needed "
            "to study historical risks, must be labeled explicitly, have no Internet access and have their "
            "dependency described in the exercise contract. Publishing the Packer code does not authorize "
            "redistributing proprietary images or license keys."
        ),
        p(
            "Every approved template receives an immutable identifier. Updating an image creates a new "
            "revision instead of silently replacing the previous one. With two clusters, an image's logical "
            "origin can be the same, but its local identifiers and storage locations must be recorded "
            "separately."
        ),
        h2("3.2 Provisioning with Terraform"),
        p(
            "The virtualization module receives a VM description: role, image, CPU, RAM, disk, networks, "
            "target and instance identifier. It must know nothing about the exercise's story or its expected "
            "answers. For each run, the plan is produced before it is applied, so the resources to be created, "
            "changed or destroyed can be checked. The bpg/proxmox provider is one integration option [1]; "
            "specific resources, such as clones and network configuration, must be tested on the version the "
            "project pins."
        ),
        p(
            "State is kept separately per run. A backend with locking and access control is preferable when "
            "there is more than one operator; for a local MVP, on-disk state can be enough if it is protected "
            "and backed up. Switching scenarios needs an explicit recreation strategy: changing a variable and "
            "running apply does not, by itself, restore the registry, groups, files or settings changed inside "
            "a VM."
        ),
        h2("3.3 Configuration with Ansible"),
        p(
            "The inventory is derived from the provisioning outputs. Playbooks must reflect the dependencies "
            "between services: network and DNS, time synchronization, domain controller installation, domain "
            "joins, application configuration, fictitious business data and validation. Creating a domain "
            "controller and joining members require reboots and readiness checks; fixed sleeps make the "
            "process fragile and hard to diagnose."
        ),
        p(
            f"The {code('microsoft.ad')} and {code('ansible.windows')} collections are implementation "
            "references [2, 3]. Automation must tell idempotent tasks apart from operations that can only "
            "happen while an instance is being created. The point of idempotency is recovering an interrupted "
            "deployment, not automatically recomposing an environment the student is already working in. "
            "After release, the controller must never undo the exercise's legitimate changes."
        ),
        p(
            "Reusable roles represent services and capabilities: AD DS and DNS, domain members, files, "
            "applications, PKI, databases, telemetry, users and test data. Validating a role must cover both "
            "the functional result and the absence of any undue dependency on a specific family."
        ),
    ]
    # ── 4 ──────────────────────────────────────────────────────────────────────────────
    s += h1("4. Orchestration and lifecycle")
    s += [
        p(
            "The scenario engine is a control application, initially a Python CLI. Its job is to turn an "
            "operator's selection into a traceable run. Terraform and Ansible stay responsible for their "
            "layers; the engine does not reimplement them. A single interface matters because the operator "
            "should not have to memorize the order of dozens of playbooks and commands."
        ),
        p(
            "Each run has a run ID tied to the family, revision, seed, version matrix and target. The engine "
            "also keeps the phase history, validation results, resource references, estimated capacity costs "
            "and the state of the student's access. Locking prevents concurrent operations on the same run. "
            "Transitions must be explicit and persisted, including when a process is interrupted."
        ),
    ]
    s += two_col(
        ["State", "Meaning and next action"],
        [
            ["PLANNED", "Manifest compiled and capacity reserved; no student access."],
            ["PROVISIONING", "Networks and VMs being created; resources recorded as they appear."],
            ["CONFIGURING", "Bootstrap and service configuration; intermediate checks run."],
            ["VALIDATING", "Isolation, service and exercise-contract tests."],
            ["READY / ACTIVE", "Environment approved; access open during the session."],
            ["FINISHED", "Access closed; evaluation and export of the permitted evidence."],
            [
                "REMEDIATING",
                "Optional (chapter 15): access reopens after G2 passes again so the student can apply and retest their own fix.",
            ],
            ["DESTROYING / DESTROYED", "Resources removed and cleanup proven."],
            [
                "FAILED / QUARANTINED",
                "Access blocked; diagnosis, reconciliation or controlled removal.",
            ],
        ],
        first=140,
    )
    s += [
        h2("4.1 Proposed interface"),
        p(
            "The commands below are interface specifications, not commands of a program that already exists. "
            "The operator chooses the scenario and the mode; in blind training, the student receives only the "
            f"run's identifier and its briefing. The {code('next')} option must not destroy an active session "
            "without authorization, nor start another scenario when there is not enough capacity."
        ),
        pre("""
adlab plan AD-01 --placement single
adlab deploy AD-01 --mode blind --seed 82914
adlab status
adlab finish
adlab retest
adlab review
adlab reset
adlab next --mode blind
adlab destroy
"""),
        p(
            f"The output of {code('plan')} must include the number of VMs, memory, storage, target, "
            f"networks, revisions and expected effects. {code('status')} must show the current phase and each "
            "gate's result without revealing the scenario's private content. On failure, the operator must be "
            "able to find the log for that phase, confirm the provider's state and decide between resuming "
            f"the deployment and destroying the partial resources. {code('finish')}, {code('retest')} and "
            f"{code('review')} belong to the engagement flow described in chapter 15."
        ),
        p(
            f"In the first version, {code('reset')} recreates the machines from the approved images and "
            "reapplies the same logical configuration. Snapshot restore is a later optimization. With several "
            "domain controllers, directory consistency, member relationships, VM-Generation ID support and "
            "service states all have to be considered. Rolling back a single domain controller is never "
            "assumed to restore the whole instance."
        ),
        h2("4.2 Repository organization"),
        pre("""
ad-cyber-range/
  packer/              # base image definitions
  terraform/modules/   # resources and placement
  ansible/roles/       # reusable configuration
  ansible/playbooks/   # composition by phase
  scenarios/           # families and revisions
  schemas/             # declarative contracts
  engine/              # CLI, states and compiler
  validation/          # gates and acceptance tests
  scoring/             # rubrics and evaluation
  docs/                # installation and operation
  tests/               # unit and integration tests
"""),
        p(
            "This layout is not a demand to implement every directory in the first commit. The first working "
            "flow, from an image to the VM's removal, must come before the complete engine. Keeping the "
            "modules separate lets a change to a file or telemetry role be tested in the families that use "
            "it, without copying configuration logic into 42 directories."
        ),
    ]
    # ── 5 ──────────────────────────────────────────────────────────────────────────────
    s += h1("5. Defining and generating scenarios")
    s += [
        p(
            "A family manifest describes the minimum topology, the identity profile, the services, the "
            "learning objectives, the constraints and the recovery strategy. The compiler resolves these "
            "abstractions into a concrete description for Terraform and Ansible. The instructor's private part "
            "holds the expected conditions and the rubric; the student briefing holds only the context, the "
            "scope, the constraints and an objective consistent with the selected mode."
        ),
        p(
            "The seed controls the reproducible logical content: departments, synthetic names, the "
            "distribution of services and the permitted choices. Exact reproduction also depends on the "
            "revisions of the generator, the family, the modules and the templates. Infrastructure secrets "
            "must be generated independently of the public seed, so that reproducing a design never means "
            "reusing operational credentials."
        ),
        h2("5.1 An illustrative declarative contract"),
        pre("""
schema_version: 1
scenario: AD-24
revision: 1
mode: blind
seed: 82914
topology:
  forests: 2
  domains: 3
  vm_budget: 7
  placement: distributed
identity:
  user_count: 150
  synthetic_only: true
policy:
  network_profile: isolated_multisite
  reset_strategy: recreate
  egress: deny
assessment:
  profile: identity_boundaries
  instructor_manifest: private
"""),
        p(
            "The schema must validate types, ranges, allowed values and incompatibilities. A family that needs "
            "two domains, for example, cannot be compiled with a single domain controller unless there is a "
            "valid representation of both domains. The compiler must fail before provisioning anything when it "
            "cannot satisfy the topology or capacity constraints."
        ),
        p(
            "Randomness does not replace curriculum design. The first version can offer three approved variants "
            "per family, drawn from a finite set. New variants go through functional tests and a teaching "
            "review before they enter the draw, and an unseen seed is released only if it meets the contract's "
            "verifiable conditions. This lowers the risk of generating exercises that are unsolvable, trivial "
            "or far harder than advertised."
        ),
        h2("5.2 Levels and composition"),
    ]
    s += table(
        ["Level", "Typical topology", "Reference duration"],
        [
            ["Fundamental", "1 domain; 15–40 identities; 3–4 VMs.", "1–3 h"],
            ["Intermediate", "1 domain; 40–100 identities; 4–5 VMs.", "3–6 h"],
            ["Advanced", "1–3 domains; 100–250 identities; 5–7 VMs.", "6–12 h"],
            ["Specialist", "Multiple sites; 200–1,000 identities; 7–12 VMs.", "12–48 h"],
        ],
        [110, 250, FULL - 360],
    )
    s += [
        p(
            "These numbers are curriculum targets, not production requirements. Unless stated otherwise, the "
            "VM counts in the catalog exclude the attack workstation and the IaC controller. Difficulty also "
            "depends on the initial access point, the quality of the available evidence, the number of "
            "authorization boundaries and how ambiguous the problem is. A network with more machines is not "
            "necessarily harder."
        ),
    ]
    return s
