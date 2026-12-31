"""Chapter 6 of the English specification: the 42-family catalog."""

from reportlab.platypus import Flowable

from tools.spec.base import family, h1, h2, p


def chapters() -> list[Flowable]:
    """Chapter 6 of the specification: the 42-family catalog."""
    s = []
    s += h1("6. Curriculum catalog: 42 environments")
    s += [
        p(
            "The catalog's names are family codenames, not mandatory names for the generated domains. Each "
            "family's description is written for the maintainer and the instructor; in blind mode the student "
            "must not receive the section that names the technical theme. The topologies are minimum "
            "references and can grow as long as the teaching invariants hold."
        ),
        h2("6.1 Fundamental"),
        p(
            "The first level offers experiences focused on a single security boundary. The investigation must "
            "produce a technically justified finding with the least demonstration of impact needed. Accounts "
            "and documents are fictitious, and the initial access is usually an ordinary account or a "
            "workstation that is already provided."
        ),
    ]
    s += family(
        "AD-01 — Cerberus — service accounts and Kerberoasting",
        "3 VMs: domain controller, application server and workstation.",
        "A services company runs an internal application that depends on service identities. The exercise "
        "introduces SPNs, service tickets and the difference between a user account and an identity that "
        "runs an application. The student must assess the exposure that comes from poor password management "
        "and understand why the existence of an SPN is not, on its own, a finding.",
        "The conclusion requires identifying the relevant identity, justifying the exposure in the context "
        "of the application and demonstrating the authorized impact on a synthetic resource. The report must "
        "cover adopting gMSA where compatible, reducing privileges and the service-password policy. The "
        "hardened variant keeps the application working and removes the expected risk condition.",
    )
    s += family(
        "AD-02 — Ghost — Kerberos pre-authentication",
        "3 VMs: domain controller, file server and workstation.",
        "During the migration of an old application, some identities received authentication exceptions "
        "that nobody reviewed. The student studies Kerberos pre-authentication, the effective properties of "
        "accounts and how compatibility exceptions relate to the exposure of authentication material. The "
        "organization also has legitimate service accounts, so that no unusual setting is treated as "
        "vulnerable by default.",
        "The student is expected to find and contextualize the relevant exception, prove the risk as the "
        "exercise contract defines it and propose removing it or a supported alternative. The evidence must "
        "keep the observed attributes apart from any inference about credentials. The defensive test "
        "confirms that normal authentication still works after the fix.",
    )
    s += family(
        "AD-03 — Echo — local credential reuse",
        "4 VMs: domain controller, two member servers and a workstation.",
        "A small company's help desk runs machines with inconsistent local administration practices. The "
        "scenario covers the differences between local and domain accounts, group membership, UAC and "
        "authorization limits. Similar names on different hosts do not mean the accounts are the same "
        "identity.",
        "The student documents which fictitious resources are actually reachable and tells apart a logon, "
        "administrative membership and elevated execution. The fix should consider Windows LAPS, independent "
        "credentials and separate administrative accounts. The instructor confirms that the fixed version "
        "stops the unintended access without disrupting legitimate administration.",
    )
    s += family(
        "AD-04 — Archive — share permissions",
        "3 VMs: domain controller, file server and workstation.",
        "An accounting firm organizes fictitious documents by department. The way groups and share "
        "permissions combine creates gaps between planned and effective access. The student studies SMB, "
        "share and NTFS ACLs, inheritance and information classification, without mistaking the visibility "
        "of a share for authorized read access to its content.",
        "The result is identifying a marker document that is improperly reachable and explaining the "
        "authorization decision behind it. The evidence records the fictitious path, the identity and the "
        "relevant permission, without copying unnecessary files. The fix includes role-based groups, an "
        "inheritance review and positive and negative access tests.",
    )
    s += family(
        "AD-05 — Sentinel — account hygiene and password policies",
        "3 VMs: domain controller, internal service and workstation.",
        "The organization grew without reviewing how people join, move and leave. The directory holds "
        "disabled accounts, active accounts nobody can justify and policies that have to be read together. "
        "The theme covers passwords, lockout, credential age and authentication; the exercise does not "
        "assume indiscriminate login attempts.",
        "The assessment requires a risk inventory, an interpretation of the effective policy and validation "
        "limited by the rules of engagement. Authentication attempts, when authorized, follow the limits and "
        "stop conditions the instructor sets. Remediation covers disabling stale accounts, sound policies "
        "and monitoring for failures.",
    )
    s += family(
        "AD-06 — Locksmith — ACLs and delegated administration",
        "3 VMs: domain controller, member server and workstation.",
        "The help desk was granted permissions to manage objects in an organizational unit, but structural "
        "changes left behind rights that no longer match its role. The exercise introduces ACEs, "
        "inheritance, delegation scope and effective identity. The student must understand the difference "
        "between holding a permission and having administrative authority over the whole domain.",
        "The conclusion requires showing the gap on an expressly authorized synthetic object and describing "
        "the boundary it affects. The remediation must explain how to review delegations and restrict rights "
        "without taking away the help desk's legitimate functions. Validation compares effective "
        "permissions before and after the fix.",
    )
    s += family(
        "AD-07 — Legacy — local privileges and services",
        "3 VMs: domain controller, Windows server and workstation.",
        "An internal server runs a legacy application whose administration model never kept up with current "
        "practice. The student investigates execution contexts, permissions on services and files, and the "
        "difference between a local weakness and a compromise of the domain identity. The environment "
        "includes legitimate services that must not be changed.",
        "The goal is to prove an inadequate local privilege boundary on a test component, without assuming "
        "impact on other machines. The defensive analysis must explain how to correct the permissions, "
        "review the service account and update the legacy component. The hardened version keeps the "
        "application available.",
    )
    s += family(
        "AD-08 — Vault — credential storage",
        "4 VMs: domain controller, two workstations and a file server.",
        "Fictitious users work with internal applications and workstation profiles that hold authentication "
        "records. The scenario introduces Credential Manager, DPAPI and profile protection, with attention "
        "to the difference between a record existing, the identity it belongs to and whether an "
        "authentication is valid. No real sensitive data enters the environment.",
        "The conclusion is an exposure assessment with sanitized evidence and a precise scope. No secret "
        "material may be recorded in the report. The recommendations should consider credential protection, "
        "storing as little as possible and separating identities. The fix test confirms that legitimate "
        "workflows keep running.",
    )
    s += [
        h2("6.2 Intermediate"),
        p(
            "The second level asks the student to connect observations from different hosts and services. The "
            "mere presence of a protocol or a legacy setting is not enough to conclude that there is an "
            "exploitable problem. The exercise requires telling a successful authentication apart from "
            "effective privilege."
        ),
    ]
    s += family(
        "AD-09 — Mirror — NTLM and channel protection",
        "4 VMs: domain controller, SMB server, application server and workstation.",
        "An organization uses integrated authentication across services with different protection policies. "
        "The student compares NTLM, message signing and the mechanisms that bind an authentication to a "
        "service. The goal is to understand the risk of authentication being relayed where it should not "
        "be, without concluding that a missing control always means compromise.",
        "The result must explain how the services differ, document the controls actually in effect and prove "
        "only the impact the lab defines. The fixed profile must verify SMB signing, the additional "
        "protections that apply and a gradual reduction of NTLM, keeping compatibility with the applications "
        "that still need it.",
    )
    s += family(
        "AD-10 — Phantom — NTLM authentication and pass-the-hash",
        "4 VMs: domain controller, two member servers and a workstation.",
        "An operations team administers hosts with different policies for local and domain identities. The "
        "curriculum covers alternative authentication material, sessions, local authorization and "
        "administrative rights. The same identity can have network access to one server and no "
        "administrative right on another.",
        "The student presents a matrix of identity, host and proven access, without disclosing hashes. The "
        "result separates authentication from privilege and limits proof to marker resources. The "
        "remediation considers account isolation, protecting authentication material and reducing the "
        "exposure of services.",
    )
    s += family(
        "AD-11 — Chimera — Kerberos sessions and tickets",
        "4 VMs: domain controller, two service servers and a workstation.",
        "An applications team runs several domain-integrated services. The exercise covers the lifecycle of "
        "Kerberos tickets, the role of the target service and the separation between the session's identity "
        "and effective authorization. The investigation has to account for clocks, DNS and authentication "
        "dependencies, because infrastructure failures can be mistaken for security controls.",
        "The conclusion explains how far a lab session reaches into the intended services, correlating "
        "authentication and authorization evidence. The defense covers session protection, a review of "
        "privileged identities and service configuration. The delivered material needs no copies of "
        "tickets.",
    )
    s += family(
        "AD-12 — Hydra — Kerberos delegation",
        "5 VMs: domain controller, three service servers and a workstation.",
        "A multi-tier application relies on delegated identities to query internal services. The curriculum "
        "compares unconstrained, constrained and resource-based constrained delegation, weighing the limits "
        "of trust against each model's legitimate purpose. Variants can cover different models without "
        "requiring all of them in the same instance.",
        "The student must produce a map of trust relationships and identify the gap between the business "
        "need and the authorization actually configured. The conclusion demonstrates the intended synthetic "
        "impact and tells the analyzed mechanisms apart. The defensive profile restricts delegation and "
        "confirms that the legitimate application keeps working.",
    )
    s += family(
        "AD-13 — Monarch — GPO administration",
        "4 VMs: domain controller, two members and a workstation.",
        "Administration of workstations and servers was delegated to different teams. The exercise covers GPO "
        "links, scope, filtering and edit permissions, along with a policy's effect on its targets. What "
        "matters is telling apart the ability to administer a policy and the policy actually applying on a "
        "machine.",
        "The student explains how a delegation relates to the objects it can affect. The evidence must show "
        "the policy's real scope without changing settings outside the marker resource. The remediation "
        "reviews edit and link permissions, administrative responsibilities and change monitoring.",
    )
    s += family(
        "AD-14 — Oracle — domain-integrated SQL Server",
        "5 VMs: domain controller, SQL Server, application, file server and workstation.",
        "A management application depends on a database integrated with the corporate identity. The "
        "scenario covers Windows authentication, SQL Server roles, service accounts and how privileges are "
        "separated between the application, the database, the host and the domain. The number of databases "
        "and fictitious objects can vary with the seed.",
        "The goal is to document excessive authorization on a test resource, describing the identity chain "
        "and the limits of the impact. The fix should cover minimal roles, service-account management and "
        "database auditing. The application must keep performing its authorized operations after the "
        "review.",
    )
    s += family(
        "AD-15 — Bastion — IIS and application identities",
        "5 VMs: domain controller, IIS, application server, file server and workstation.",
        "An internal portal uses different application pools, service accounts and backend resources. The "
        "exercise investigates how the execution identity relates to the user's identity and to local or "
        "domain permissions. The presence of configuration files does not, by itself, prove access to "
        "protected resources.",
        "The conclusion requires mapping the execution identities and an inadequate authorization boundary, "
        "validating the effect only on the associated synthetic resource. The defense must review pool "
        "separation, file permissions, authentication configuration and secrets management.",
    )
    s += family(
        "AD-16 — Bloodline — nested groups and transitive relationships",
        "5 VMs: domain controller, two member servers and two workstations.",
        "The company organizes hundreds of permissions by role, department and service, and nested groups "
        "make effective rights hard to see. The student learns to read identity graphs, to use analysis "
        "tools such as BloodHound and to check whether the relationships they show still match the real "
        "directory.",
        "The expected product is a graph explained in technical language, with each relevant relationship "
        "backed by evidence. Finding a path in the graph earns nothing on its own: the student must separate "
        "a hypothesis of access from proven access. The remediation simplifies groups, restricts delegations "
        "and reviews transitive memberships.",
    )
    s += [
        h2("6.3 Advanced"),
        p(
            "At this level the problems involve directory administration components, certificate "
            "infrastructure, boundaries between identities and trust relationships. The instructor must "
            "carefully validate the version prerequisites, the compensating controls and how far the objective "
            "reaches."
        ),
    ]
    s += family(
        "AD-17 — Crown — AD CS certificate templates",
        "5 VMs: domain controller, enterprise CA, application server and two workstations.",
        "A company issues certificates to users and applications. The scenario explores the PKI trust model, "
        "issuance requirements, certificate purposes and enrollment authorization. The instructor must pick "
        "variants compatible with the version and with the certificate-mapping controls in use.",
        "The student identifies the gap between the issuance policy and the business purpose, bounds the "
        "authorized impact and proposes changes to the template. Comparing with the hardened variant "
        "confirms that legitimate enrollment works and unauthorized requests are rejected. Private "
        "certificates and keys never go into the report.",
    )
    s += family(
        "AD-18 — Authority — CA administration and security",
        "5 VMs: domain controller, CA, administrative server, application and workstation.",
        "The infrastructure team runs a certificate authority whose responsibilities are split between "
        "operators. The focus is on CA permissions, separation of roles, chain trust and issuance governance. "
        "This is distinct from Crown: the main subject is administering the certificate infrastructure, not "
        "just its templates.",
        "The deliverable shows how an administrative role relates to the intended issuance or trust risk, "
        "without compromising any external CA. The defensive proposal covers separation of duties, a review "
        "of permissions, auditing and protecting the cryptographic material. The instructor verifies the "
        "chain and the legitimate services.",
    )
    s += family(
        "AD-19 — Blacksmith — LAPS and gMSA",
        "5 VMs: domain controller, two members, application server and workstation.",
        "The organization adopted credential-management mechanisms but now needs to review who can read or "
        "administer those identities. The exercise distinguishes Windows LAPS, equivalent legacy solutions "
        "and gMSA, and shows that installing a protection technology does not guarantee a correct "
        "delegation.",
        "The student analyzes access and administration rights and documents a concrete gap without copying "
        "managed passwords. The defense restricts readers, administrators and authorized hosts while "
        "keeping rotation and the applications running. Testing the fixed variant covers both authorized "
        "and unauthorized identities.",
    )
    s += family(
        "AD-20 — Leviathan — endpoint management with MECM",
        "6 VMs: domain controller, management server, database, two clients and an administrative "
        "workstation.",
        "A company centralizes inventory and software distribution in Microsoft Configuration Manager. The "
        "scenario studies the trust placed in the management plane, the administration roles and how far "
        "they reach into endpoints. This family is expensive to run: version support, dependencies and "
        "licensing requirements must be confirmed before deployment.",
        "The assessment proves an authorization inconsistency in a fictitious collection or resource, with "
        "documented impact limits. The fix considers RBAC, administrative separation, a review of service "
        "identities and auditing. The MVP is not assumed to support every MECM feature.",
    )
    s += family(
        "AD-21 — Doppelganger — Shadow Credentials and identity",
        "5 VMs: domain controller, two member servers and two workstations.",
        "An organization uses key-based authentication and directory identities. The curriculum covers the "
        "integrity of key-credential attributes, delegated administration and the dependencies on Kerberos "
        "and certificates. The variant must match the features actually available on the selected "
        "infrastructure.",
        "The student must explain which identities hold authority over the object under analysis and which "
        "authentication boundary is at risk. Proof is limited to a synthetic identity. The defense reviews "
        "write permissions, attribute changes and auditing; the report contains no private keys or "
        "authentication material.",
    )
    s += family(
        "AD-22 — Dominion — replication and critical privileges",
        "5 VMs: two domain controllers, administrative server, member server and workstation.",
        "The directory has replication and administrative delegations tied to identity services. The "
        "exercise covers replication rights, domain scope, privileged administration and the difference "
        "between running a legitimate synchronization service and holding excessive authority over "
        "sensitive information.",
        "The conclusion must explain the intended exposure through sanitized evidence, without exporting "
        "credential databases. The defense analyzes the rights granted, the accounts that use them and the "
        "relevant events. The test confirms that legitimate replication and directory health survive the "
        "fix.",
    )
    s += family(
        "AD-23 — Pandora — ticket trust and KRBTGT",
        "5 VMs: two domain controllers, two service servers and a workstation.",
        "A simulated investigation examines the trust placed in the cryptographic material of the domain and "
        "its services. The content includes the concepts behind Golden and Silver Tickets, the differences "
        "in scope, the impact of a compromise and how trust is restored. The family favors understanding the "
        "architecture and the incident response over handling sensitive cryptographic material.",
        "The student bounds the impact of a simulated incident and proposes a recovery plan consistent with "
        "the authentication dependencies. The instructor evaluates service continuity, observability and "
        "recovery from a clean base. The exercise never reuses cryptographic material from other runs.",
    )
    s += family(
        "AD-24 — Janus — trusts between domains",
        "7 VMs: three domain controllers, two member servers and two workstations; up to two forests.",
        "After a reorganization, two administrative units keep trust relationships so they can share "
        "services. The curriculum covers the direction and transitivity of trusts, selective "
        "authentication, SID filtering and authorization boundaries. The configuration is judged by the kind "
        "of relationship actually in place; no trust is assumed to grant administrative access.",
        "The result requires a map of the boundaries and an analysis of access to the authorized fictitious "
        "resource, keeping trust and authorization apart. The fixed profile restricts cross access while "
        "keeping the intended business services. DNS, time and connectivity between sites are acceptance "
        "prerequisites.",
    )
    s += [
        h2("6.4 Specialist"),
        p(
            "The last eight scenarios represent fictitious organizations with business problems, segmented "
            "networks and interdependent services. The briefing does not reveal the technical theme. The "
            "difficulty comes from the investigation itself, from interpreting contradictory evidence and from "
            "reaching authorized objectives without widening the scope."
        ),
    ]
    s += family(
        "AD-25 — Citadel — perimeter and internal network",
        "7 VMs: virtual firewall, DMZ server, domain controller, application, file server and two "
        "workstations.",
        "A consulting firm exposes a simulated external portal and keeps its identity services on the "
        "internal network. The student receives a perimeter briefing, a scope and business objectives, and "
        "must discover the organization, understand the network's limits and assess the dependencies "
        "between services. The DMZ is not reachable from the real Internet.",
        "The assessment weighs the inventory, the quality of the hypotheses, evidence of access to the marker "
        "resource and respect for segmentation. The report should rank perimeter and identity fixes by the "
        "impact demonstrated. A containment test ensures that the simulated routes and services never reach "
        "external networks.",
    )
    s += family(
        "AD-26 — Nexus — headquarters and branches",
        "8 VMs: lab router, three domain controllers, two branch servers and two workstations.",
        "A regional company runs services at its headquarters and at two branches, each with its own "
        "administrative policies. The scenario calls for analyzing sites, DNS, trust relationships, "
        "connectivity and the access rights between units. It can be spread across clusters without an "
        "unrestricted layer-2 extension.",
        "The student presents a map of sites and identity relationships, proves the business objective and "
        "separates configuration problems from connectivity problems. The debriefing discusses "
        "administrative separation, access between branches and reducing dependencies. The fixed variant "
        "keeps the inter-site flows that are actually needed.",
    )
    s += family(
        "AD-27 — Ouroboros — post-acquisition integration",
        "8 VMs: domain controllers for two forests, legacy servers, application, file server and two "
        "workstations.",
        "Two fictitious companies were merged before their policies were harmonized. Duplicate identities, "
        "inherited services and operational exceptions create governance problems. The student assesses the "
        "boundaries between the two organizations and identifies which dependencies justify cross access, "
        "without assuming that an account with a similar name is the same identity.",
        "The report must present prioritized findings and explain their impact on the integration. The "
        "conclusion requires proof limited to the defined business resource. The defense proposes an "
        "inventory, a review of trusts, account rationalization and a gradual migration plan.",
    )
    s += family(
        "AD-28 — Titan — simulated IT/OT separation",
        "8 VMs: router, domain controller, jump server, IT services, OT simulators and workstations.",
        "A fictitious manufacturer keeps office networks and a simulated operations area. The scenario holds "
        "no physical processes, no real industrial equipment and no access to production networks. The "
        "learning focuses on remote administration, identity dependencies, segmentation and assessing the "
        "impact on availability.",
        "The conclusion requires mapping the IT/OT limits and demonstrating authorized access to a simulated "
        "resource without interrupting processes. The remediation considers zones, conduits, independent "
        "accounts and controlled administrative access. Validation includes proving that no route reaches "
        "external equipment.",
    )
    s += family(
        "AD-29 — Eclipse — Windows/Linux integration",
        "7 VMs: domain controller, two Linux servers, two Windows servers and two workstations.",
        "An organization uses Active Directory as the identity reference for mixed systems. The student "
        "investigates identity integration, name resolution, groups and local permissions, and the "
        "differences between authentication and authorization on Windows and on Linux. Variants can use any "
        "supported integration technology, with a documented compatibility matrix.",
        "The result shows an inconsistent identity boundary in a synthetic service and identifies which "
        "controls are specific to each system. The defense covers group mapping, local privileges, "
        "service-account management and centralized logs.",
    )
    s += family(
        "AD-30 — Watchtower — a monitored environment",
        "8 VMs: domain controller, application and file servers, workstations, a gateway and an event "
        "collector.",
        "A company collects authentication, process and network telemetry with Sysmon, Windows Defender and "
        "a collector such as Wazuh. The student must not disable controls to make the exercise easier. The "
        "purpose is to relate authorized actions to events and to work out which observations support or "
        "refute an incident hypothesis.",
        "The assessment combines reaching the objective, the timeline, the quality of the evidence and "
        "detection. In Purple Team mode the instructor gives controlled access to the records; in blind mode "
        "the defensive telemetry stays separate. The fix includes improvements to policies and event "
        "coverage, verified by running the exercise again.",
    )
    s += family(
        "AD-31 — Fort Knox — segregated administration",
        "10 VMs: domain controllers, business servers, PAWs, jump servers, workstations and telemetry.",
        "A simulated financial institution organizes administration by trust boundaries. The exercise "
        "considers privileged access workstations, operations groups, access to business resources and "
        "maintenance exceptions. Having a PAW, or formal segmentation, is no proof that the model is applied "
        "correctly.",
        "The conclusion describes the affected boundary and the business impact of the authorized objective, "
        "with attention to availability and data. The defense reviews administrative access, the tiering or "
        "enterprise access model in use and how exceptions are monitored. The exercise preserves legitimate "
        "services and uses no real financial data.",
    )
    s += family(
        "AD-32 — Ragnarok — a full corporate simulation",
        "12 VMs: a combination of domain controllers, business servers, workstations, firewalls and "
        "telemetry.",
        "The final scenario combines approved identity, application and administration modules in a "
        "fictitious multi-site organization. The briefing presents business objectives and a scope, not a "
        "list of themes. Procedural generation must keep the dependencies and the selected controls "
        "coherent; it is not a simple concatenation of the earlier scenarios.",
        "The conclusion requires an executive report and a technical report, sanitized evidence and an "
        "analysis of the rejected hypotheses. The student must explain impact, limitations and remediation "
        "priorities. The instructor compares the run with the private rubric and leads a debriefing that "
        "covers defense, recovery and validating the fixes.",
    )
    s += [
        h2("6.5 CRTE track"),
        p(
            "Ten more families practise the learning objectives of the CRTE that the four levels only touch in "
            "theory or leave out. Each one isolates a single technique on the smallest topology that holds it, "
            "with one three-hour engagement and its report on the same day. They assume the Advanced level, and "
            "they come after it. Every scenario is the project's own, built on public documentation; none copies "
            "the course's laboratory. Chapter 16 maps the objectives to the families and sets the rules that "
            "only this track needs."
        ),
    ]
    s += family(
        "AD-33 — Lineage — from a child domain to the forest root",
        "3 VMs: two domain controllers, root and child, and one server of the root.",
        "A group keeps a branch in a child domain, with its own administrators, and believes that this is a "
        "limit. The client asks what one of those administrators can reach in the root, and the student "
        "starts with that role by contract. The curriculum covers the trust inside a forest, its key, the "
        "KRBTGT key and the additional identifiers a ticket can carry.",
        "The result compares the two paths and names the key each one depends on, without showing it. The "
        "defense is architectural: the forest, and not the domain, is the security boundary. The hardened "
        "variant moves the branch to a forest of its own behind a filtered trust, where the shared service "
        "works and the branch's administration ends at its boundary.",
    )
    s += family(
        "AD-34 — Compass — a policy linked to a site",
        "3 VMs: two domain controllers, root and child, and one server of the root.",
        "Sites describe the network, so their policies ignore the limits of a domain. The student studies the "
        "configuration partition, which controllers can write in it, and which computers and controllers a "
        "site policy reaches. A policy linked to an empty site stays as a distractor.",
        "The report lists every computer the policy reaches and the domain each one belongs to. The fix "
        "returns the rights over sites to the forest's administrators and audits every change of a link, "
        "while the legitimate site policy still applies. The replication topology is kept apart from the "
        "right to replicate.",
    )
    s += family(
        "AD-35 — Embassy — SID filtering and delegation across forests",
        "4 VMs: two domain controllers, one per forest, and two member servers.",
        "Two companies share a service through a forest trust that dates from a migration. The scenario "
        "separates what the trust lets through from what a permission allows, and covers SID history, "
        "resource-based constrained delegation between forests, and SMB and WinRM as two uses of one right.",
        "The student states, for each identifier of the identity used, whether it crossed the trust and why. "
        "The fix closes SID history and removes the delegation. Positive and negative tests from both forests "
        "prove that the shared service is still reachable and that nothing else is.",
    )
    s += family(
        "AD-36 — Notary — one certificate authority for two forests",
        "4 VMs: two domain controllers, one per forest, an enterprise CA and one server.",
        "One forest issues certificates for both. The curriculum covers enrollment across a trust, the PKI "
        "objects each forest needs, the authorities a domain accepts for sign-in, and how each controller "
        "maps a certificate to an account. The result depends on the update level of the controllers, which "
        "the family records.",
        "The conclusion says which forest accepted the certificate and through which mapping, with no key or "
        "certificate attached. The defense asks first whether the two forests should share an authority at "
        "all. After the fix, both forests still receive their legitimate certificates.",
    )
    s += family(
        "AD-37 — Conduit — linked SQL Servers in two forests",
        "4 VMs: two domain controllers, one per forest, and two SQL Servers.",
        "A report needs data from the other company, and a linked server fetches it. The student follows the "
        "identity from instance to instance, across a path that does not depend on the direction of any "
        "trust. A second link that leads nowhere stays as a distractor.",
        "The evidence is the chain of identities up to a marker resource, without copying data. The fix maps "
        "the link to a read-only identity and turns off the remote procedures nobody uses; the report must "
        "still be produced. The two instances run at their measured minimum, or one forest moves to a second "
        "node.",
    )
    s += family(
        "AD-38 — Detour — a domain with no direct trust",
        "4 VMs: three domain controllers in three domains, and one server.",
        "Two organizations believe they are unrelated, because no trust joins them; a third one trusts both. "
        "The scenario covers forest and external trusts, where transitivity ends, and how a client finds a "
        "path through referrals. The documentation also names a path that does not exist.",
        "The student delivers a map with three layers: what the trusts allow, what the permissions allow and "
        "what was proven. The fix retires the obsolete trust, or limits it with selective authentication, and "
        "the direct partners keep working together.",
    )
    s += family(
        "AD-39 — Sanctum — the administrative forest",
        "3 VMs: two domain controllers, production and administrative forest, and one jump server.",
        "Production is administered from another forest, through shadow principals and memberships that "
        "expire. The student learns to recognize the privileged access management trust and to say who holds "
        "production's privileges now, until when and by whose approval. Microsoft recommends this design only "
        "for isolated environments, and the study text explains why.",
        "The finding is a membership that no request explains, among approved and expired ones. The fix "
        "allows memberships only through approved requests with an expiry, and audits their changes. The test "
        "confirms that planned maintenance is still possible and that both forests agree on the time.",
    )
    s += family(
        "AD-40 — Heir — delegated managed service accounts",
        "2 VMs: a Windows Server 2025 domain controller and one server.",
        "Windows Server 2025 lets a managed account succeed an old service account. The scenario studies that "
        "migration, the links between the two accounts and the one the controller believes. The update for "
        "CVE-2025-53779 changed the conditions, so the family records the update level it runs at and the "
        "study text teaches both states.",
        "The student draws the succession as the controller reads it, before and after the update, next to a "
        "genuine migration in progress. The fix narrows a team's right over an organizational unit to its job "
        "and brings the controller up to date. The genuine migration must still complete.",
    )
    s += family(
        "AD-41 — Warden — application control and endpoint detection",
        "3 VMs: domain controller, one server under application control and a workstation.",
        "A managed account runs an application on a host that is watched. The curriculum covers application "
        "control policies, PowerShell's language modes, AMSI, antivirus and an endpoint sensor. The servers "
        "report to the real Microsoft Defender for Endpoint, or to the local approximation of section 16.6. "
        "No control may be turned off, and a gate watches that.",
        "For each action, the report says what stopped it, what recorded it and what nobody saw. The fix "
        "restricts who can read the managed password, closes the policy's exception and raises the event "
        "that went unseen as an alert. The application keeps running.",
    )
    s += family(
        "AD-42 — Skybridge — hybrid identity with Microsoft Entra ID",
        "2 VMs: a domain controller and a synchronization server with Desktop Experience; and the lab's own "
        "tenant.",
        "A company synchronizes its directory with Microsoft Entra ID through Entra Connect Sync and password "
        "hash synchronization. The student studies the two directories, the identities of the synchronization "
        "server on each side, and which one holds authority over the other. People and passwords are synthetic, "
        "and the tenant holds nothing else.",
        "The condition is on the lab's side: who administers the synchronization server does not match what it "
        "is worth. The defense treats that server as tier 0 and keeps the tenant's administrators out of its "
        "reach. The engagement stays inside Microsoft's rules for penetration tests, and removing the run "
        "removes its people and its application from the tenant.",
    )
    return s
