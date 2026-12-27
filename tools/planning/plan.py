"""The day-by-day plan to the first training sessions: the content every generator reads.

This module is data. ``workbook.py`` renders it as the planning workbook and ``issues.py`` turns
each non-light day into a GitHub issue, so the spreadsheet, the issues and the project board can
never disagree. Change the plan here, then regenerate (see ``tools/README.md``).
"""

import datetime as dt
from dataclasses import dataclass

START = dt.date(2026, 12, 3)

F0 = "F0 · Preparation"
F1 = "F1 · Infrastructure and containment"
F2 = "F2 · Images (Packer)"
F3 = "F3 · Terraform + Ansible"
F4 = "F4 · First scenario + Training 0"
F5 = "F5 · Scenario engine"
F6 = "F6 · Gates and access"
F7 = "F7 · Automated MVP"
F8 = "F8 · Engagement + AI review"
F9 = "F9 · Fundamental catalog"
F10 = "F10 · Second node"
F11 = "F11 · Study texts"
ROUTINE = "Routine (review/light)"
PHASES = [F0, F1, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11, ROUTINE]

BUILD, TRAINING, REVIEW, LIGHT = "Build", "Training", "Review", "Light"


@dataclass(frozen=True)
class Day:
    """One day of the plan: a single task with its steps and acceptance criterion.

    Attributes:
        phase: One of ``PHASES``.
        milestone: Milestone code (``M0``, ``M1``, ...) or ``"—"`` for routine days.
        kind: ``BUILD``, ``TRAINING``, ``REVIEW`` or ``LIGHT``.
        task: One-line title; issue titles are ``Dnn · <task>``.
        steps: The day's checklist, in order.
        done: What must be true for the day to count as done.
        hours: Estimated effort.
        dep: Days this one depends on, e.g. ``"1, 4"`` or ``"5–10"`` (``"—"`` for none).
        risks: Pitfalls and tips.
    """

    phase: str
    milestone: str
    kind: str
    task: str
    steps: list[str]
    done: str
    hours: float
    dep: str
    risks: str


@dataclass(frozen=True)
class FamilyBuild:
    """The variable parts of a scenario-family build day (plan phase F9).

    Attributes:
        code: Family identifier, e.g. ``"AD-04"``.
        name: Family codename, e.g. ``"Archive"``.
        title: What the family teaches.
        roles: The machines of a run, as prose.
        role_steps: Steps specific to the family's Ansible roles.
        hardened: How the hardened variant fixes the weakness.
    """

    code: str
    name: str
    title: str
    roles: str
    role_steps: list[str]
    hardened: str


@dataclass(frozen=True)
class StudyText:
    """The variable parts of a study-text day (plan phase F11).

    Attributes:
        code: Family identifier, e.g. ``"AD-04"``.
        name: Family codename, e.g. ``"Archive"``.
        title: The text's title: the concepts it teaches, never the exercise's answer.
        concepts: What the concept chapters explain.
        defense: What the risk and defense chapters explain.
    """

    code: str
    name: str
    title: str
    concepts: str
    defense: str


def study_text(
    text: StudyText, dep: int, milestone: str = "M5 (Fund.)", extra_steps: tuple[str, ...] = ()
) -> Day:
    """A day that writes the study text of one scenario family.

    Args:
        text: The text's variable parts.
        dep: The day that built the family.
        milestone: The milestone of the family's training.
        extra_steps: Steps done before the writing starts.

    Returns:
        The study-text day.
    """
    return Day(
        phase=F11,
        milestone=milestone,
        kind=BUILD,
        task=f"Study text for {text.code} {text.name}: {text.title}",
        steps=[
            *extra_steps,
            f"Outline in `docs/learn/{text.code.lower()}-{text.name.lower()}/`, modeled on the AD-01 text: concepts, risk and defense, the laboratory. Assume the AD-01 text and restate only what a chapter needs.",
            f"Concept chapters: {text.concepts}.",
            f"Risk and defense chapters: {text.defense}. Mechanisms and defenses only: no commands, tools or procedures for exploiting them.",
            "Laboratory chapters from public material only (briefing.md, engagement.yaml, family.yaml, the secure baseline): architecture, how a run is built, the engagement.",
            "Objectives, a summary and review questions in every chapter; SVG figures; appendices with a glossary, reference tables, the answers and primary sources.",
            "Spoiler check against the rules of `docs/learn/README.md`: nothing says which identity, object or setting the `default` variant changes, or how to reach the target.",
            "`make textbook`; look at every page; add the row to `docs/learn/README.md`; CHANGELOG; PR.",
        ],
        done=f"The {text.code} PDF is in `docs/learn/`, under 1 MiB and free of spoilers, before the family's training.",
        hours=2,
        dep=str(dep),
        risks="Do it before the family's training, not on its planned date: study texts come last in the list so no day is renumbered. Check defaults that Microsoft is changing against the current documentation.",
    )


def engagement(code: str, name: str, dep: int) -> Day:
    """A blind engagement day against one Fundamental family.

    Args:
        code: Family identifier, e.g. ``"AD-04"``.
        name: Family codename.
        dep: The day that built the family.

    Returns:
        The training day.
    """
    return Day(
        phase=F9,
        milestone="M5 (Fund.)",
        kind=TRAINING,
        task=f"🎯 Blind engagement — {code} {name}",
        steps=[
            f"Before the day: read the {code} study text (`docs/learn/`) and answer its review questions.",
            f"`adlab deploy {code} --mode blind`; gates PASS; read the contract (client questions, scope, window).",
            "Kali from the “kali-clean” snapshot; `adlab vpn export`; stay in scope and inside the 2.5-hour window.",
            "Keep the scope register, asset register and evidence ledger as you go.",
            "`adlab finish` (or the window closes); report in the structured template: an answer to each question, evidence, impact, remediation.",
            "`adlab report` builds facts.json: identifier, auditing, out-of-scope attempts, false positives, G4.",
            "REMEDIATING: apply your own fix; `adlab retest` tells you whether it works without breaking the service.",
            "`adlab review` plus a 15-minute simulated debrief; compare with your self-assessment; `adlab destroy`.",
            "Pilot passed → status stable in the catalog; frictions become issues.",
        ],
        done=f"{code} pilot passed: report, facts.json, retest and review.",
        hours=4,
        dep=str(dep),
        risks="The short window is deliberate: answering the client comes first. A gate failed? Do not train.",
    )


def family_build(family: FamilyBuild, dep: int, hours: float = 4) -> Day:
    """A build day for one Fundamental scenario family.

    Args:
        family: The family's variable parts.
        dep: The day this build depends on.
        hours: Estimated effort.

    Returns:
        The build day.
    """
    return Day(
        phase=F9,
        milestone="M5 (Fund.)",
        kind=BUILD,
        task=f"{family.code} {family.name}: {family.title}",
        steps=[
            f"family.yaml ({family.roles}) + manifest.yaml + public briefing.md.",
            *family.role_steps,
            "engagement.yaml: fictitious client, two to four questions, the window and prohibited actions; a believable target artifact with a per-run identifier and auditing (SACL).",
            f"Hardened variant: {family.hardened}",
            "Gates G4/G5; register it in the catalog; PR (without the private content).",
        ],
        done=f"{family.code} compiles, passes its gates and has an engagement contract.",
        hours=hours,
        dep=str(dep),
        risks="The risk condition lives only in the `scenario_*` role, which has a README (AGENTS.md).",
    )


def review(week: int, focus: str, extra_steps: list[str], dep: str) -> Day:
    """A Sunday review day that closes a plan week.

    Args:
        week: The week number.
        focus: The review's extra topic.
        extra_steps: Steps added between the catch-up and the backups.
        dep: The days the review closes, e.g. ``"5–10"``.

    Returns:
        The review day.
    """
    steps = [
        "Update Status and Actual (h) on the project board; `make plan PROGRESS=1` mirrors them in the workbook.",
        "Catch up on late tasks (containment work first).",
        *extra_steps,
        "Back up the OPNsense XML and the secret store (encrypted, outside the repo).",
        "Update CHANGELOG (Unreleased) and the GitHub Project board.",
    ]
    return Day(
        phase=ROUTINE,
        milestone="—",
        kind=REVIEW,
        task=f"Weekly review {week} + {focus}",
        steps=steps,
        done="Week closed: workbook updated, backups taken, CI green on main.",
        hours=2.5,
        dep=dep,
        risks="Use Sunday to catch up before the new week starts.",
    )


# ───────────────────────── the 81 days ─────────────────────────
# Days 70 to 74 (the second node, ADR-0024) come last, so no day is renumbered. They are done
# when the laptop arrives, outside the baseline order; the board's Week records when.
DAYS = [
    # 1
    Day(
        phase=F0,
        milestone="M0",
        kind=BUILD,
        task="Kickoff: inventory the 16 GB host and adopt the Basic profile",
        steps=[
            "Run `scripts/host-inventory.sh` on the host (from its installed Linux or a live USB) and keep the report: it checks VT-x/AMD-V, VT-d/AMD-Vi, RAM, disks, NICs and UEFI.",
            "Read the report: the real RAM, an SSD of at least 250 GB and a wired NIC; resolve every FAIL before going on.",
            "In the firmware, enable virtualization, IOMMU and UEFI boot.",
            "Confirm the host is DEDICATED (its disk will be wiped) and back up anything on it.",
            "Assign roles: the host runs Proxmox, OPNsense, the controller (an LXC container) and the scenarios; the laptop dual-boots your development OS and Kali (the student station); the Windows PC can be a second development machine.",
            "Fill in the “RAM budget” sheet with the measured values (yellow cells).",
            "Write docs/adr/0019-basic-profile-16gb.md: one run at a time, Fundamental scenarios only, no telemetry, the controller in an LXC on the host's management network, Kali on the laptop.",
            "Open the PR “docs: ADR-0019 Basic profile” and merge it with green CI.",
        ],
        done="ADR-0019 on main; RAM budget filled in; host ready to be wiped.",
        hours=3,
        dep="—",
        risks="With less than 16 GB, AD-03 and AD-08 do not fit. A 32 GB upgrade is cheap and unlocks the Intermediate level.",
    ),
    # 2
    Day(
        phase=F0,
        milestone="M0",
        kind=BUILD,
        task="Verified downloads and the development machine",
        steps=[
            "Download everything on the “Downloads” sheet, largest ISOs first and in parallel.",
            "Check each ISO's SHA-256 against the value the vendor publishes; tick “Checksum OK?”.",
            "On your development machine (the laptop's development OS, or the Windows PC with WSL 2): git, gh, Python ≥ 3.11 and make; clone the repository.",
            "`make setup`, then `make lint validate test`: everything passes (missing infrastructure tools are skipped locally; CI runs them).",
            "Note the Windows evaluation expiry dates in the Notes column of the “Downloads” sheet.",
        ],
        done="ISOs with verified checksums; the repository builds and tests on your development machine.",
        hours=2.5,
        dep="1",
        risks="Official sources only. Windows evaluations expire (Server after 180 days, Windows 11 after 90): note the dates, because templates get rebuilt. The development machine never holds lab secrets: tokens and state live on the controller (ADR-0019).",
    ),
    # 3
    Day(
        phase=F0,
        milestone="M0",
        kind=BUILD,
        task="Project DevOps: protect main, labels, milestones and the plan's issues",
        steps=[
            "Protect main: require a PR and green “CI” and “Schema Validate” checks (0 approvals, since you work alone); block force pushes.",
            "Create labels: infra, packer, terraform, ansible, engine, gates, scenario, docs, training, blocked.",
            "Create milestones M0, M1 (MVP), M1-C/M1-D (engagement and review) and M5-Fundamental with the dates from the Dashboard.",
            "Create one issue per build day of this plan (a small `gh issue create` script), each with its label and milestone.",
            "Create a GitHub Project (Backlog / Today / In review / Done) and link the issues.",
            "Enable Dependabot alerts and, if your plan allows it, secret scanning.",
            "Make sure CONTRIBUTING.md describes the daily routine (see the “How to use” sheet); PR.",
        ],
        done="main protected; issues and milestones created; project board live.",
        hours=3,
        dep="2",
        risks="Secret scanning on private repositories may need a paid plan; the gitleaks pre-commit hook covers you locally.",
    ),
    # 4
    review(
        1,
        "Proxmox networking reading",
        [
            "Read the Proxmox Admin Guide on network configuration (bridges, VLAN-aware) and user management (pools, tokens, ACLs).",
            "Sketch the addressing plan (home LAN, management, VLANs 10/20/30, the 10.220.0.0/24 tunnel) and look for overlaps.",
            "Proxmox is already installed: instead of an installation stick, read the Proxmox firewall chapter for day 5.",
        ],
        "1–3",
    ),
    # 5
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="Install and harden Proxmox VE on the host",
        steps=[
            "Install Proxmox VE on ext4/LVM-thin (NOT ZFS: its ARC eats the RAM the Basic profile cannot spare).",
            "Static management IP on the home LAN, hostname, DNS and gateway; open https://IP:8006.",
            "Switch to the no-subscription repository, disable the enterprise one, run `apt update && apt full-upgrade` and reboot.",
            "Sync time with chrony; check `timedatectl`.",
            "Key-only SSH (copy your public key) and no root password logins.",
            "Datacenter firewall: policy_in DROP; management (8006, 22, consoles) only from the `management` IPSet: the home LAN here, by choice; narrow it to your machines if the LAN is shared.",
            "Check that KSM is running (`systemctl status ksmtuned`): it shares memory pages between identical Windows VMs.",
            "Record the PVE and kernel versions in docs/support-matrix.md; PR.",
        ],
        done="Web UI reachable only from management; system up to date; version recorded.",
        hours=3.5,
        dep="1, 4",
        risks="Allow your own IP BEFORE enabling the datacenter firewall, and keep physical console access.",
    ),
    # 6
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="Lab networking in Proxmox (isolated bridge plus VLANs)",
        steps=[
            "Keep vmbr0 (physical NIC) as management / home LAN.",
            "Create vmbr1 with NO physical port and NO host IP, VLAN-aware.",
            "Reserve VLANs: 10 LAB-CLIENT, 20 LAB-SERVER, 30 LAB-IDENTITY (50 TELEMETRY reserved, unused in Basic).",
            "Apply ADR-0020: 10.29.10/20/30.0/24 per run, the 10.220.0.0/24 WireGuard tunnel and the controller's static management IP; re-check overlaps with the home LAN, Docker networks and personal VPNs.",
            "Check: `ip -br a` on the host shows no IP on vmbr1 (a precondition of gate G2d).",
            "Create the controller: an unprivileged Debian 13 LXC `adlab-ctl` on vmbr0 (1 vCPU, 512 MB, 8 GB disk, its static IP), never attached to vmbr1; SSH by key only, from your development machine.",
            "Write docs/network-plan.md (diagram and table, controller and OPNsense WAN included), following ADR-0020; PR.",
        ],
        done="Isolated vmbr1 in place; controller LXC reachable over SSH; network plan on main.",
        hours=3.5,
        dep="5",
        risks="A bridge with a host IP becomes a path from the lab to management. The host never has an IP on the lab side, and the controller lives on management, never on a lab VLAN.",
    ),
    # 7
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="The controller toolchain and a least-privilege Proxmox automation account",
        steps=[
            "On the controller: terraform and packer from the official binaries (the same versions as CI, verifying SHA256SUMS), ansible-core with pipx plus `ansible-galaxy collection install -r ansible/collections/requirements.yml`, and wireguard-tools, git, jq and age.",
            "Clone the repository on the controller with a read-only deploy key, run `make setup`; `adlab doctor` must come back all green.",
            "Create the `adlab` pool and pick the storage for lab disks.",
            "Create `adlab@pve` and a custom role with only what cloning, configuring and powering VMs needs (check the names with `pveum role list` and the bpg provider docs; they change between versions).",
            "Grant ACLs only on /pool/adlab, the lab storage and the vmbr1 bridge (SDN.Use).",
            "Create an API token with privilege separation; do the same for `packer@pve` (template builds).",
            "Keep the tokens in the controller's secret store (an age-encrypted file outside the repo) and reference them from `.env` (git-ignored).",
            "Positive test: list the pool with the token. Negative test: the token can NOT see or change VMs outside the pool.",
            "Document it in docs/guides/proxmox-automation-account.md and record the controller's tool versions in docs/support-matrix.md (a “Tested versions” section); PR.",
        ],
        done="Controller toolchain green (`adlab doctor`); tokens with minimal scope work; positive and negative tests recorded.",
        hours=4,
        dep="5, 6",
        risks="Never use root@pam from Terraform; a token with global privileges violates ADR-0012. The deploy key is read-only: the controller pulls code and never pushes.",
    ),
    # 8
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="The OPNsense VM (permanent containment gateway)",
        steps=[
            "Create the VM by hand (permanent infrastructure, outside any run): 2 vCPU, 1.5 GB RAM without ballooning, 16 GB disk.",
            "NIC1 = vmbr0 (WAN) created with link_down=1, NIC2 = vmbr1 (lab trunk). Keep the WAN link down until it has its static address: the default LAN is 192.168.1.1/24 with a DHCP server, which collides with most home routers.",
            "Install OPNsense (UFS; give the VM 3 GB just for the install), assign WAN/LAN and create VLAN interfaces 10/20/30 on NIC2, each with a .1 gateway and no DHCP server.",
            "On the WAN (which is RFC 1918), untick “Block private networks”.",
            "Management on the WAN only: web UI and keys-only SSH listen there, the anti-lockout rule is off, and the WAN rules for 443/22 have reply-to disabled (their clients share the WAN subnet).",
            "Disable IPv6 on the lab interfaces.",
            "Export the XML backup to the secret store (outside the repo); document it in networking/opnsense/ without secrets; PR.",
        ],
        done="OPNsense up; web UI reachable only from management; lab VLANs routed.",
        hours=3.5,
        dep="6",
        risks="This VM is never rebuilt by reset or destroy (ADR-0008). 1.5 GB because every megabyte counts in the Basic profile. networking/opnsense/README.md lists the traps met on the first build.",
    ),
    # 9
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="Default-deny containment policy on OPNsense",
        steps=[
            "Aliases: LAB_NETS, MGMT_NETS (home LAN + Proxmox + OPNsense + the controller), ADMIN_CONTROLLER (the controller's IP), RFC1918.",
            "Rules on the lab VLANs: allow traffic between the run's VLANs; block LAB → MGMT_NETS/RFC1918; block LAB → anything (Internet), with logging.",
            "Manual outbound NAT with NO rule for LAB_NETS, so nothing leaves even if a filter rule goes wrong.",
            "Block inet6 on the lab interfaces; no DNS or DHCP on the gateway (Unbound and dnsmasq off): the VMs will use the domain controller.",
            "NTP: OPNsense serves NTP on the lab VLANs (domain controllers sync from it).",
            "Test with diskless probes (Alpine live ISO on VLAN 30, plus a peer on VLAN 10 for inter-VLAN traffic), driven over the serial console: the gateway answers; the home LAN, the OPNsense UI, :8006 and the Internet are BLOCKED, and a capture on the gateway's WAN shows nothing leaving.",
            "Record this as the first G2 evidence in docs/acceptance/ and update policy.reference.md; PR.",
        ],
        done="Negative tests blocked, positive tests passing; evidence recorded.",
        hours=4,
        dep="8",
        risks="A ping that works proves nothing about isolation. Test each boundary against destinations YOU own, never third-party networks. Block the gateway itself before allowing LAB_NETS → LAB_NETS: its lab addresses are inside LAB_NETS. networking/opnsense/policy.php applies the policy and handles the traps of the new rule model.",
    ),
    # 10
    Day(
        phase=F1,
        milestone="M0",
        kind=BUILD,
        task="WireGuard on OPNsense: an admin peer (controller) and a student peer",
        steps=[
            "VPN › WireGuard: instance wg0 on the WAN, port 51820, tunnel 10.220.0.1/24.",
            "Peer `admin-controller` (10.220.0.2/32): key generated on the controller LXC; the private key never leaves it.",
            "Peer `student` (10.220.0.10/32): a temporary key from a throwaway test client (a network namespace on the controller, key generated in memory), replaced on day 12 by one generated inside Kali.",
            "Rules on the WireGuard interface: admin → WinRM 5985/5986, SSH and ICMP to LAB_NETS (rule ADMIN_PATH, off by default, which the engine will toggle; closing it also kills open states); student → only the in-scope LAB_NETS; peer-to-peer and → MGMT blocked.",
            "Split tunnel on the client: AllowedIPs = 10.29.10.0/24, 10.29.20.0/24, 10.29.30.0/24 (never 0.0.0.0/0).",
            "Test N-01: the peer reaches the probe; it does not reach the LAN, the UI or :8006, even with a test client that routes 0.0.0.0/0 into the tunnel or claims the other peer's address.",
            "Update networking/wireguard/ (no keys); PR.",
        ],
        done="Two peers with distinct scopes work; N-01 recorded.",
        hours=3.5,
        dep="9",
        risks="AllowedIPs does not replace the firewall (ADR-0005): authorization is always the stateful rule. WireGuard in the LXC uses the host kernel's module: load it at boot on the host (/etc/modules-load.d/wireguard.conf); if `wg-quick up` fails there, check `lsmod | grep wireguard` on the host. networking/opnsense/wireguard.php and admin-path.php do the gateway side.",
    ),
    # 11
    review(
        2,
        "containment retest",
        [
            "Re-run the day 9 negative tests after this week's changes.",
            "Check ADRs 0005, 0007, 0008, 0011 and 0012 against what you built; update whatever changed.",
            "Also back up the Proxmox /etc/network/interfaces.",
        ],
        "5–10",
    ),
    # 12
    Day(
        phase=F1,
        milestone="M1",
        kind=BUILD,
        task="Student station: Kali VM on the Windows PC",
        steps=[
            "Back up the laptop, then install Kali on its own disk next to your development OS (the 1 TB HDD, so the encrypted NVMe stays untouched); pick it from the firmware boot menu.",
            "Full-disk encryption and a Btrfs root; no repository checkout, tokens or other lab secrets on Kali.",
            "Host firewall: deny inbound on the LAN and Wi-Fi interfaces; `net.ipv4.ip_forward=0`.",
            "Generate the WireGuard key pair INSIDE Kali and replace the `student` peer's public key on OPNsense.",
            "Split-tunnel client; the tunnel's DNS will point to the domain controller once it exists.",
            "Test: it connects and reaches the probe; it does not reach the home LAN, management (the controller included) or the Internet through the tunnel.",
            "Take a “kali-clean” Btrfs snapshot (snapper or Timeshift) to roll back to before every training session.",
            "Write the client-side isolation checklist in docs/guides/student-station.md; PR.",
        ],
        done="Kali boots next to the development OS, reaches only the lab and rolls back to “kali-clean”; client-side checklist recorded.",
        hours=3.5,
        dep="10",
        risks="The lab firewall cannot see local paths on the laptop; that is why client isolation is checked separately (spec §13.3). If Kali's GRUB takes over the boot order, the firmware boot menu still reaches both systems.",
    ),
    # 13
    Day(
        phase=F2,
        milestone="M0",
        kind=BUILD,
        task="Packer: Windows Server 2022 Core (part 1, unattended install)",
        steps=[
            "In packer/windows-server/: a proxmox-iso source (hashicorp/proxmox plugin, pinned), UEFI (OVMF) + q35, VirtIO SCSI disk.",
            "Attach the WS2022 evaluation ISO, virtio-win and a generated CD with autounattend.xml (Standard Core edition).",
            "autounattend: the vioscsi driver in WinPE (not NetKVM: no network before the first logon), UEFI partitioning, a temporary build password from a sensitive variable.",
            "Provisioning: WinRM over HTTPS from the controller only (HTTP closed first), qemu-guest-agent, hibernation off, time zone.",
            "Builds run on vmbr0 (a controlled infrastructure phase), never on the lab network; the generated CD goes to a storage where the Packer token may delete it.",
            "`packer fmt` + `packer validate`, then a first full build; probe WinRM from another LAN host while it runs.",
        ],
        done="The build installs Windows unattended and Packer connects over WinRM.",
        hours=4,
        dep="2, 7",
        risks="Windows builds are slow: document while they run. Without VirtIO drivers the installer cannot see the disk. Windows opens WinRM over HTTP to the local subnet by default, and any driver loaded in WinPE reaches the installed system. packer/windows-server/README.md lists the traps met.",
    ),
    # 14
    Day(
        phase=F2,
        milestone="M0",
        kind=BUILD,
        task="Packer: WS2022 (part 2, updates, cloudbase-init, sysprep, versioned template)",
        steps=[
            "Apply the latest cumulative update (Windows Update during the build, or a verified .msu); among other things, the hardened AD-03 needs native Windows LAPS.",
            "Install cloudbase-init configured for a configdrive2 drive (hostname, static IP, admin password, HTTPS WinRM listener).",
            "Sysprep /generalize /oobe /shutdown with the cloudbase-init unattend file; convert to template `tpl-ws2022-core-r001`.",
            "Record the build in packer/BUILDS.md: edition, ISO SHA-256, applied KB, commit, date, tools (no secrets).",
            "Test: clone it by hand onto VLAN 30 with cloud-init and connect over WinRM through the admin peer.",
            "Check that `Get-Command Get-LapsADPassword` exists (native LAPS present).",
            "PR “packer: WS2022 Core template r001”.",
        ],
        done="Immutable template r001, and a test clone answering over WinRM.",
        hours=4,
        dep="13",
        risks="Updating the image produces r002; it never silently replaces r001 (ADR-0003). Windows Update stopped at 2023-11 for the evaluation image: the cumulative update comes from Microsoft's catalog, pinned and signature-checked. Split the build: a slow updated base and a fast release (cloudbase-init + sysprep) cloned from it. packer/windows-server/README.md lists the traps met.",
    ),
    # 15
    Day(
        phase=F2,
        milestone="M0",
        kind=BUILD,
        task="Packer: Windows 11 Enterprise evaluation (workstation)",
        steps=[
            "Reuse the WS2022 pipeline: UEFI + Secure Boot (efidisk with pre-enrolled keys) + vTPM 2.0.",
            "autounattend with a local account (Enterprise allows it) and VirtIO drivers; 4 GB RAM.",
            "Before sysprep: turn off automatic device encryption and consumer features; leave no per-user Appx packages (they break sysprep).",
            "cloudbase-init + sysprep → template `tpl-win11-ent-r001`; record it in BUILDS.md.",
            "Test clone on VLAN 10 + WinRM.",
            "Plan B if it stalls on time or RAM: the workstation becomes WS2022 with Desktop Experience (3 GB); record the decision in an ADR.",
        ],
        done="A workstation template ready (Windows 11, or a documented plan B).",
        hours=4,
        dep="14",
        risks="Windows 11 below 4 GB is unstable; plan B is already costed on the RAM budget sheet. Windows 11 also needs 64 GB of disk, and the host's CPU is not on its list (BypassCPUCheck in WinPE). Sysprep disables the built-in Administrator on Windows client: re-enable it in specialize. A rearmed evaluation clone has no grace period offline: keep the build's activation (SkipRearm) and rebuild within its 90 days. OOBE renames a client after specialize: set the host name from SetupComplete.cmd. packer/windows-client/README.md lists the rest.",
    ),
    # 16
    Day(
        phase=F2,
        milestone="M0",
        kind=BUILD,
        task="Linux probe template and image matrix (closes M0)",
        steps=[
            "Import the Debian 13 genericcloud image as `tpl-probe-debian-r001` (512 MB, cloud-init) with Packer or a script in scripts/.",
            "Install only harmless test tools: curl, netcat, dnsutils, iputils, traceroute.",
            "Change the CI Packer job to `packer validate -syntax-only` (CI cannot reach Proxmox).",
            "Update docs/support-matrix.md with the three templates (IDs, revisions, evaluation expiry dates).",
            "Check the M0 deliverables from the specification and close the M0 milestone on GitHub; PR.",
        ],
        done="Three templates recorded; CI green; M0 milestone closed.",
        hours=3,
        dep="14, 15",
        risks="The probe is disposable and only tests reachability against destinations you own. No scanning. Name `bind9-dnsutils` (Debian 13), set `ciupgrade 0` (the lab has no Internet, and Proxmox's default user data asks clones to upgrade), and check the tools before powering off the build.",
    ),
    # 17
    Day(
        phase=F3,
        milestone="M1",
        kind=BUILD,
        task="Terraform: a real `vm` module on the bpg/proxmox provider",
        steps=[
            "Pin the bpg/proxmox provider in the stack (stacks/*/versions.tf), declare only a minimum in the module, and commit .terraform.lock.hcl.",
            "Implement the template clone (linked clone on LVM-thin), the `adlab` pool, fixed CPU/RAM (no ballooning), the disk and a NIC on vmbr1 with the segment's vlan_id.",
            "Cloud-init (configdrive2): IP, gateway, DNS, hostname and a password from a sensitive variable.",
            "Mandatory tags: adlab, run-<id>, role-<role>; enable the QEMU agent.",
            "Outputs: vm_id, ip, mac, role.",
            "Test stack with one probe: plan → apply → check the tags in the UI → clean destroy.",
            "`terraform fmt` + `validate`; PR.",
        ],
        done="One VM applied and destroyed with no leftovers and correct tags.",
        hours=4,
        dep="7, 16",
        risks="In the MVP, avoid provider resources that need SSH to the host (such as snippet uploads); the token stays the only credential. A clone copies the template's NIC and Proxmox checks SDN.Use on its bridge: release templates keep their NIC on vmbr1, link down (scripts/template-nic-to-lab.sh), since the token may not use vmbr0. Proxmox's config drive breaks Debian 13's cloud-init (empty vendor_data.json): configdrive2 for Windows only, NoCloud for Linux. Always set a search domain, or Proxmox hands the VM the host's. Turn off the agent's IP wait: otherwise every refresh of a VM without an address waits 15 minutes, destroy included, and apply only warns.",
    ),
    # 18
    review(
        3,
        "measured RAM",
        [
            "Start a cloned domain controller, server and workstation by hand and measure real RAM (PVE UI and `free -h`) with KSM on.",
            "Enter the measured values on the “RAM budget” sheet and reassess AD-03 and AD-08.",
            "Destroy the clones and confirm no orphaned VM carries a run-<id> tag (the controller and OPNsense carry `adlab;infra`).",
        ],
        "17",
    ),
    # 19
    Day(
        phase=F3,
        milestone="M1",
        kind=BUILD,
        task="Terraform: a per-run stack with isolated state",
        steps=[
            "Create terraform/stacks/run/, driven by a JSON file (run.auto.tfvars.json) that lists the VMs; `for_each` over the vm module.",
            "Local per-run state outside the repo: ~/.local/share/adlab/runs/<run_id>/terraform.tfstate (mode 0600).",
            "Flow: `plan -out` → `show -json` (a summary for the operator) → `apply` of the saved plan.",
            "Write the AD-01 JSON by hand (domain controller, application server, workstation) and provision the three VMs.",
            "Destroy and verify nothing is left in the pool.",
            "Update terraform/README.md; PR.",
        ],
        done="AD-01 comes up and goes down through Terraform with isolated state.",
        hours=4,
        dep="17",
        risks="State holds sensitive data: it never goes into the repo or to the student (ADR-0001). Keep each run's provider data apart too (TF_DATA_DIR in the run's directory), or two runs share one backend configuration. The stack generates one bootstrap password per VM (random_password), kept only in the run's state. On Windows, cloudbase-init leaves the DNS suffix empty until the domain join.",
    ),
    # 20
    Day(
        phase=F3,
        milestone="M1",
        kind=BUILD,
        task="Ansible: inventory from outputs, WinRM and the `common` role",
        steps=[
            "A script that builds runs/<id>/inventory.yml from `terraform output -json` (groups by role).",
            "HTTPS WinRM (5986) through the admin peer; certificate validation is off only on this lab path (record it in the ADR).",
            "Credentials from the run's state (the sensitive output `bootstrap_passwords`, one per VM) through a 0600 extra-vars file (never plain text in the inventory).",
            "Playbook ping.yml with ansible.windows.win_ping against every host.",
            "Role `common`: time zone, NTP from OPNsense, automatic Windows Update off (no Internet in the lab), Windows Firewall on.",
            "Run it twice: the second run must report changed=0.",
            "ansible-lint clean; PR.",
        ],
        done="win_ping succeeds on all three VMs; `common` is idempotent.",
        hours=3.5,
        dep="19",
        risks="ansible-lint runs from the repository root, where ansible/ansible.cfg is not read: give it the roles path and install the collections first. The controller's collections live in ~/.ansible/collections, so ansible.cfg must search there too. WinRM answers on 5986 before the first boot ends; retry win_ping until every host replies. Remove the credentials file when the run is destroyed (run.sh does).",
    ),
    # 21
    Day(
        phase=F3,
        milestone="M1",
        kind=BUILD,
        task="Ansible: the `ad_ds` role (promote the first domain controller)",
        steps=[
            "A fictitious domain name derived from the seed, under the reserved .test TLD (e.g. helios.test).",
            "Create the forest with microsoft.ad.domain; the DSRM password is generated per run (a random password in the run's state, passed through credentials.yml).",
            "Let the module handle reboots and wait for AD readiness with a polling check.",
            "DNS with no forwarders (no Internet in the lab) plus reverse zones for the VLANs.",
            "Checks: dcdiag with no critical failures; `w32tm /query /status` synced to OPNsense.",
            "Idempotency (second run changed=0); PR.",
        ],
        done="Domain controller promoted automatically; DNS, time and dcdiag healthy (a preview of G3).",
        hours=4,
        dep="20",
        risks="Fixed sleeps make runs fragile (spec §3.3); use readiness checks. microsoft.ad.domain does not install the AD DS role: install it first. Promotion resets the time service's settings, so apply the time tasks again afterwards or the second run is not clean. A fresh forest always fails dcdiag's event-log tests (DFSREvent, SystemLog: Netlogon 5516 once, cloudbase-init stopped by the reboot); treat them apart. In check mode win_powershell reports changed without running, so judge idempotency with real runs.",
    ),
    # 22
    Day(
        phase=ROUTINE,
        milestone="—",
        kind=LIGHT,
        task="Christmas Eve: guided reading (light day)",
        steps=[
            "Read “Best practices for securing Active Directory” (Microsoft Learn) and MITRE ATT&CK M1015.",
            "Note which controls become the hardened variants of AD-01 (gMSA, service passwords) and AD-03 (LAPS, separate admin accounts).",
            "Write the notes to docs/notes/hardening-variants.md.",
        ],
        done="Hardened-variant notes committed.",
        hours=1.5,
        dep="—",
        risks="—",
    ),
    # 23
    Day(
        phase=ROUTINE,
        milestone="—",
        kind=LIGHT,
        task="Christmas Day: optional light day",
        steps=[
            "Review ADRs 0001–0020 and list open questions or pending decisions.",
            "Rebalance this workbook if you are running behind.",
        ],
        done="Pending decisions listed.",
        hours=1,
        dep="—",
        risks="—",
    ),
    # 24
    Day(
        phase=F3,
        milestone="M1",
        kind=BUILD,
        task="Ansible: domain members and seed-driven synthetic identities",
        steps=[
            "Role `domain_member`: DNS pointed at the domain controller, join with microsoft.ad.membership, controlled reboot.",
            "An OU structure per fictitious department.",
            "A deterministic generator in the engine: seed → identities.json (synthetic names from our own list, departments, job titles); the same seed yields the same data.",
            "Regular users' passwords are generated per run, independent of the seed (identity-passwords.yml in the run's directory, owner-only, kept on reruns).",
            "Role `synthetic_identities`: create users and groups in bulk (microsoft.ad.user/group) and compare the count with identity.user_count.",
            "Unit test for the generator (determinism) and an idempotent playbook; PR.",
        ],
        done="Server and workstation joined; 25 fictitious identities; reruns change nothing.",
        hours=4,
        dep="21",
        risks="Fictitious data only (the schema already enforces synthetic_only: true). cloudbase-init opens WinRM over HTTPS for the Public profile only: a join moves the network to the Domain profile and closes 5986 unless the rule covers every profile (common does it). Set user passwords on creation only, or every rerun resets them. Hash the seed for each choice (stable across Python versions) rather than relying on random.choice.",
    ),
    # 25
    review(
        4,
        "a timed full cycle",
        [
            "From scratch: terraform apply → ansible (common, ad_ds, member, identities) → destroy, timing each phase.",
            "Write the timings down: they become the estimates `adlab plan` reports.",
        ],
        "19–24",
    ),
    # 26
    Day(
        phase=F4,
        milestone="M1",
        kind=BUILD,
        task="AD-01 Cerberus role (application, service accounts, contract and target artifact)",
        steps=[
            "Create scenarios/AD-01-cerberus/family.yaml with the roles (domain controller, application, workstation) and segments.",
            "Reusable role `app_iis` (secure by default): IIS on Server Core with a fictitious internal site whose app pool runs under a domain identity with an SPN.",
            "Role `scenario_ad01` + README: applies the risk condition of the variant chosen in the PRIVATE manifest (local secret store, outside the repo); three variants.",
            "Legitimate noise: other, well-configured service accounts (gMSA, strong password), so that “has an SPN” is not a finding on its own.",
            "Hardened variant: the same application on a gMSA; it keeps working and the risk condition disappears.",
            "A believable target artifact (e.g. a fictitious contracts spreadsheet) with a unique per-run identifier derived from the run secret, and auditing (SACL) on.",
            "AD-01 engagement.yaml: the fictitious client, two to four questions, the window and the prohibited actions (ADR-0021).",
            "Idempotency + ansible-lint; PR (without the private content).",
        ],
        done="AD-01 configurable as the default and the hardened variant, with a contract and an audited target artifact.",
        hours=4,
        dep="24",
        risks="The answer key never enters the repository or the briefing (spec §5 and §8.1); scenario_ad01 is only the seam that loads the private variant, and defaults to hardened so a checkout is safe. gMSA gotchas: the app host joins the gMSA host group only after it joins the domain, so purge its computer Kerberos ticket (klist -li 0x3e7 purge) and retry until usable; register the SPN on the DC (a member cannot write another object's SPN); Get-ItemProperty on an IIS app pool returns $null for identityType and for an empty managedRuntimeVersion, so judge idempotency by userName. Keep the target artifact OUT of the web root (a review caught it under inetpub), on an ACL'd share, audited.",
    ),
    # 27
    Day(
        phase=F4,
        milestone="M1",
        kind=BUILD,
        task="Manual AD-01 pilot: image → lab → containment → removal",
        steps=[
            "Add `make lab-up SCENARIO=AD-01` / `make lab-down`, chaining terraform and ansible (a bridge until the engine exists).",
            "Bring up the complete AD-01 with a random seed.",
            "Manual G2 checklist with the probe: positive (Kali → in-scope targets) and negative (lab → LAN, :8006, the OPNsense UI, the Internet, IPv6).",
            "Disable the ADMIN_PATH rule before opening student access.",
            "G3/G4 checklist: DNS, time, domain, the application answering an authorized user.",
            "`make lab-down` and confirm zero orphans (G6).",
            "Record the evidence in docs/acceptance/AD-01-manual-pilot.md; PR.",
        ],
        done="The first complete working flow (spec §4.2 wants it before the engine).",
        hours=4,
        dep="26, 12",
        risks="Any negative test that passes means no training until it is fixed (fail-closed).",
    ),
    # 28
    Day(
        phase=F4,
        milestone="M1",
        kind=TRAINING,
        task="🎯 TRAINING 0: AD-01 Cerberus in Guided mode",
        steps=[
            "`make lab-up SCENARIO=AD-01` with a fresh seed; quick G2 checklist; disable ADMIN_PATH.",
            "Restore Kali to “kali-clean” and connect through the VPN.",
            "Read only the client contract (engagement.yaml) and the public briefing; respect the scope and the three-hour window.",
            "Keep a scope register, an asset register and an evidence ledger as you go.",
            "Report: answer each client question with evidence (the target artifact's identifier), impact and a recommendation (gMSA, least privilege), with no passwords, hashes or tickets.",
            "Self-assess against the 100-point rubric (docs/evaluation.md).",
            "`make lab-down`; turn every platform friction into an issue.",
        ],
        done="Your first training report, plus a list of improvements.",
        hours=4,
        dep="27",
        risks="Time-box the exercise to three hours and spend the rest on the report. This is a pilot: how hard it felt is data too.",
    ),
    # 29
    Day(
        phase=ROUTINE,
        milestone="—",
        kind=LIGHT,
        task="New Year's Eve: Training 0 retrospective (light day)",
        steps=[
            "List what slowed the training down (deploy time, DNS, access) and prioritize the issues.",
            "Adjust this workbook's estimates for the engine phase.",
        ],
        done="Issues prioritized on the board.",
        hours=1.5,
        dep="28",
        risks="—",
    ),
    # 30
    Day(
        phase=ROUTINE,
        milestone="—",
        kind=LIGHT,
        task="New Year's Day: optional light day",
        steps=[
            "Review the Dashboard and January's milestones.",
            "Re-read section 4 of the specification (the scenario engine) before starting on it.",
        ],
        done="Ready for the engine phase.",
        hours=1,
        dep="—",
        risks="—",
    ),
    # 31
    Day(
        phase=F5,
        milestone="M1",
        kind=BUILD,
        task="Engine: run registry, persisted states and locking",
        steps=[
            "src/adlab/engine/runs.py: a RunRecord (run_id, scenario, revision, seed, mode, state, phase history, resources).",
            "Persist it to ~/.local/share/adlab/runs/<id>/run.json with an atomic write (tmp + rename) and mode 0600.",
            "Transitions only through can_transition (already there); events in events.jsonl.",
            "An installation-wide lock (flock): the Basic profile allows one active run.",
            "`adlab status` reads the real record (phase and gates, nothing private).",
            "Tests: invalid transition, resume after interruption, concurrent lock; PR.",
        ],
        done="States persisted and tested; `adlab status` is real.",
        hours=4,
        dep="28",
        risks="—",
    ),
    # 32
    review(
        5,
        "engine coverage",
        [
            "`make test`: hold the new engine modules to the 90% CI floor or better.",
        ],
        "31",
    ),
    # 33
    Day(
        phase=F5,
        milestone="M1",
        kind=BUILD,
        task="Engine: the compiler (manifest + family → plan, as tfvars JSON and inventory)",
        steps=[
            "Create schemas/family.schema.json (roles, template, CPU, RAM, disk, segment) and validate every family.yaml in CI.",
            "Compiler: manifest + family + installation → CompiledRun (names and IPs derived from the seed, segments).",
            "Capacity check BEFORE provisioning, per node: the RAM placed on each node ≤ that node's available RAM (the same math as the RAM budget sheet; one node in the Basic profile, two once ADR-0024 is accepted, pve01 first); if it does not fit, fail and say what is missing.",
            "Render run.auto.tfvars.json and inventory.yml (Jinja2).",
            "`adlab plan AD-01 --placement single` prints VMs, RAM, disk, networks, revisions and the estimated time (from the timed cycle in docs/capacity.md, day 25).",
            "Tests: the same seed yields the same plan; insufficient capacity is an error; PR.",
        ],
        done="`adlab plan` is real and tested.",
        hours=4,
        dep="31",
        risks="—",
    ),
    # 34
    Day(
        phase=F5,
        milestone="M1",
        kind=BUILD,
        task="Engine: `adlab deploy` (Terraform and Ansible by phase, with checkpoints)",
        steps=[
            "Adapter providers/proxmox.py: terraform init/plan/apply through subprocess with JSON output; record created IDs even on partial failure.",
            "Playbooks per phase through ansible-runner (PROVISIONING → CONFIGURING).",
            "Per-run secrets (independent of the seed) in runs/<id>/secrets/ with mode 0600, plus a filter that masks secrets in logs.",
            "Windows VMs: once cloudbase-init has run, delete the cloud-init drive and cipassword, power-cycle the VM (the drive cannot go live) and rotate the bootstrap Administrator password (the configdrive holds it in clear text, readable by any local user: an unintended privilege escalation).",
            "One log per phase in runs/<id>/logs/<phase>.log.",
            "A failure means FAILED with access blocked; `adlab deploy --resume <run_id>` only for resumable phases.",
            "End-to-end test of AD-01 through CONFIGURING; PR.",
        ],
        done="`adlab deploy AD-01` replaces `make lab-up` (gates not automated yet).",
        hours=4,
        dep="33",
        risks="—",
    ),
    # 35
    Day(
        phase=F5,
        milestone="M1",
        kind=BUILD,
        task="Engine: `adlab destroy` with ownership reconciliation, plus `adlab reset`",
        steps=[
            "destroy: revoke access → terraform destroy of the run's state → ask the Proxmox API for VMs tagged run-<id> in the pool.",
            "Any leftover is reported and blocks the run (never delete by name prefix).",
            "Move to DESTROYED and release the lock.",
            "reset = destroy + deploy with the same seed and revision (recreation, spec §4.1).",
            "Test I-04: interrupt (Ctrl+C) in the middle of apply and reconcile with no orphans.",
            "Tests + PR.",
        ],
        done="deploy → destroy → reset with no orphans, even after an interruption.",
        hours=4,
        dep="34",
        risks="—",
    ),
    # 36
    Day(
        phase=F6,
        milestone="M1",
        kind=BUILD,
        task="Gates G0, G1 and G3, automated",
        steps=[
            "src/adlab/validation/gates.py: structured results (gate, id, PASS/WARN/FAIL/UNKNOWN, sanitized evidence).",
            "G0: schema, pinned versions (lock files) and capacity.",
            "G1: the expected VMs, disks, NICs and VLANs exist, and nothing else carries the run's tag.",
            "G3 over WinRM: DNS resolves the domain, clock drift is under the limit, critical dcdiag tests pass, members are joined, the identity count matches.",
            "Write runs/<id>/gates.json; `adlab status` shows the results.",
            "UNKNOWN on a mandatory gate blocks like FAIL (tests); PR.",
        ],
        done="G0/G1/G3 PASS on AD-01, with tests.",
        hours=4,
        dep="35",
        risks="—",
    ),
    # 37
    Day(
        phase=F6,
        milestone="M1",
        kind=BUILD,
        task="Gate G2 (containment), automated with probes and controlled destinations",
        steps=[
            "Pre-test: clone one probe (512 MB) per run VLAN BEFORE the Windows VMs start; destroy them afterwards.",
            "Positive: the expected intra-run traffic. Negative: the controller, a machine on the home LAN, Proxmox :8006, the OPNsense UI, the home gateway, a canary listener you own, IPv6 and Internet egress.",
            "G2a/G2d: check aliases and routes through the OPNsense API, and that the host has no IP on vmbr1.",
            "Post-test after provisioning: repeat with one probe, or with Test-NetConnection from the VMs (saves RAM).",
            "Any FAIL/UNKNOWN → QUARANTINED.",
            "Prove the gate: open a wrong rule on purpose and confirm the gate fails and the run is quarantined.",
            "PR.",
        ],
        done="G2 automated and proven able to fail.",
        hours=4,
        dep="36",
        risks="In the Basic profile, probes and Windows VMs do not fit at the same time; hence a separate pre-test and post-test.",
    ),
    # 38
    Day(
        phase=F6,
        milestone="M1",
        kind=BUILD,
        task="Opening and revoking access through the OPNsense API (G2b, G2c, G2e)",
        steps=[
            "An OPNsense API user with least privilege; validated TLS (import the OPNsense CA on the controller).",
            "networking/opnsense.py implementing the contract: prepare / authorize / export / verify / revoke / health.",
            "authorize: disable ADMIN_PATH, enable the student peer and the RUN_ALLOWED alias with the run's CIDRs.",
            "`adlab vpn export <run>`: takes Kali's PUBLIC key and returns the configuration (the private key never passes through the engine).",
            "`adlab vpn revoke <run>`: disables the peer, removes the alias and verifies blocking is effective (N-02).",
            "Kill switch (G2e/N-03): shut the controller down and confirm the lab stays blocked.",
            "PR.",
        ],
        done="Access opens only after the gates and is revoked verifiably.",
        hours=4,
        dep="37",
        risks="Also test revoking a peer with an active connection (N-02).",
    ),
    # 39
    review(
        6,
        "secret-leak check",
        [
            "`make test`, and fill the gaps in the gate tests.",
            "Search logs and run.json for secrets (grep for known patterns); confirm state and the secret store are 0600.",
        ],
        "36–38",
    ),
    # 40
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="Gates G4/G5 for AD-01, and `adlab deploy AD-01` end to end",
        steps=[
            "G4: the application answers an authorized user with integrated authentication.",
            "G5: the family's invariants (target account, legitimate distractors, a target artifact with the run's identifier and auditing on) and a sanitized briefing and contract (automatic secret search).",
            "Chain PLANNED → PROVISIONING → CONFIGURING → VALIDATING (G0–G5) → READY → vpn authorize.",
            "Run `adlab deploy AD-01 --mode guided` from scratch; measure total time and RAM.",
            "`adlab destroy` + G6.",
            "Mark AD-01 as “automated pilot OK” in the catalog; PR.",
        ],
        done="One command delivers a validated AD-01 and removes it without leftovers.",
        hours=4,
        dep="38",
        risks="—",
    ),
    # 41
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="AD-03 Echo role (two members and a workstation, inconsistent local administration)",
        steps=[
            "scenarios/AD-03-echo/family.yaml: Core domain controller 2 GB, two Core members 2 GB, workstation 4 GB (check the RAM budget sheet).",
            "Role `scenario_ad03` + README: local administrator accounts with the same name on different hosts; the default variant and the distractors live in the PRIVATE manifest.",
            "Believable target artifacts with per-run identifiers and auditing on each server; the AD-03 engagement.yaml.",
            "Hardened variant: Windows LAPS through GPO plus separate administrative accounts, without breaking legitimate administration.",
            "AD-03 gates G4/G5.",
            "Idempotency + PR.",
        ],
        done="AD-03 configurable as the default and the hardened variant.",
        hours=4,
        dep="40, 14",
        risks="No native LAPS in the template? Go back to day 14 and build r002 with the cumulative update.",
    ),
    # 42
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="AD-03 pilot at the 16 GB limit",
        steps=[
            "`adlab plan AD-03` must approve the capacity (otherwise adjust before provisioning).",
            "Full `adlab deploy AD-03`; watch host RAM and KSM sharing during CONFIGURING.",
            "If it does not fit comfortably: workstation → WS2022 Desktop (3 GB), or members at 1.5 GB after a stability test; record an ADR.",
            "Every gate PASS; `adlab destroy` + G6.",
            "Update the RAM budget sheet with the measurements; PR.",
        ],
        done="AD-03 comes up and goes down, validated, on the 16 GB host.",
        hours=4,
        dep="41",
        risks="Do not rely on swap or aggressive ballooning to make it fit (spec §7).",
    ),
    # 43
    Day(
        phase=F7,
        milestone="M1",
        kind=TRAINING,
        task="🎯 TRAINING 1: AD-03 Echo (Standard) + replay on the hardened variant",
        steps=[
            "Before the day: read the AD-03 study text (`docs/learn/`) and answer its review questions.",
            "`adlab deploy AD-03 --mode standard` (random seed); Kali from the clean snapshot; `adlab vpn export`.",
            "Investigate within the briefing's scope; build the identity × host × proven-access matrix.",
            "Sanitized report and recommendation (LAPS, independent credentials).",
            "`adlab reset` on the hardened variant and replay: does the recommendation fix the problem without breaking legitimate administration?",
            "Self-assess against the rubric; `adlab destroy`; improvement issues.",
        ],
        done="A report, plus the default-vs-hardened comparison.",
        hours=4,
        dep="42",
        risks="A gate failed? Do not train: fix it first.",
    ),
    # 44
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="Real preflight (`adlab doctor`) and a declarative `adlab init`",
        steps=[
            "PASS/WARN/FAIL/UNKNOWN checks that change nothing: Proxmox endpoint and certificate, token permissions, free RAM per node, storage, templates by ID and revision.",
            "The OPNsense API, the WireGuard endpoint's reachability and CIDR conflicts with the controller's local routes.",
            "`adlab init`: questions → installation.yaml validated against schemas/installation.schema.json (secrets only as secret://).",
            "Non-interactive `adlab init --config file.yaml` with structured output (ADR-0010).",
            "Tests with fakes; PR.",
        ],
        done="Real doctor and init; an installation config that can be versioned without secrets.",
        hours=4,
        dep="40",
        risks="—",
    ),
    # 45
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="M1 acceptance tests and the emergency runbook",
        steps=[
            "I-01 clean reinstall; I-02 overlapping CIDR or insufficient resources → preflight rejects without changing anything; I-03 a rerun duplicates no rules or peers; I-04 interruption.",
            "N-01 to N-04 (out-of-scope peer, revocation with an active connection, controller failure, reset/destroy with no orphans).",
            "docs/runbooks/emergency.md: cut student access and isolate the run WITHOUT the CLI (OPNsense UI + pvesh).",
            "Rehearse the runbook on a small run and time it.",
            "Record the results in docs/acceptance/M1.md; PR.",
        ],
        done="An M1 acceptance report and a tested runbook.",
        hours=4,
        dep="44",
        risks="—",
    ),
    # 46
    review(
        7,
        "release preparation",
        [
            "Review the README, getting-started (the real Basic-profile walkthrough) and the support matrix.",
            "Get the CHANGELOG ready for v0.1.0.",
        ],
        "40–45",
    ),
    # 47
    Day(
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="Release v0.1.0: the MVP (M1) on the Basic profile",
        steps=[
            "AD-01 and AD-03 → status stable in scenarios/catalog.yaml (human pilots done).",
            "Version 0.1.0 in pyproject and __about__; move Unreleased → [0.1.0] in the CHANGELOG.",
            "Tag v0.1.0 → the release workflow drafts the release; review and publish it.",
            "Close the M1 milestone and update docs/roadmap.md.",
        ],
        done="Release v0.1.0 published.",
        hours=3,
        dep="45, 46",
        risks="—",
    ),
    # 48
    Day(
        phase=F8,
        milestone="M1-C",
        kind=BUILD,
        task="Engagement mode (1/3): a contract per run, spoiler-free Blind mode and `adlab finish`",
        steps=[
            "The engine instantiates the family's engagement.yaml per run (fictitious client, questions, scope, window) and, in blind mode, delivers only that.",
            "Draw the variant from the family's three approved ones, with a random seed that is NOT displayed; encrypt the instructor manifests with age (a separate key).",
            "Window: a timer on the controller (e.g. systemd-run --on-active) calls `adlab finish` when it ends; `adlab status` shows the time left.",
            "`adlab finish`: revokes the student peer, verifies blocking and moves the run to FINISHED.",
            "Tests: status and logs reveal neither the variant nor the seed in blind/exam (ADR-0018); blocking holds if the controller dies mid-window.",
            "PR.",
        ],
        done="A blind run with a client contract and an explicit end, manual or timed.",
        hours=4,
        dep="47",
        risks="The end of the window does not depend on the engine being alive: the blocking rules are independent (ADR-0012).",
    ),
    # 49
    Day(
        phase=F8,
        milestone="M1-C",
        kind=BUILD,
        task="Engagement mode (2/3): a structured report and lab facts (`adlab report`)",
        steps=[
            "Report template in docs/templates/report.md: front matter with an answer to each question, findings (referenced object), evidence IDs, impact and remediation.",
            "`adlab report` validates the report against a schema: every question answered; “not proven” must list the attempts.",
            "Facts: the cited identifier matches the one generated for the run; audit events (read over WinRM after FINISHED) confirm access by the student's identity.",
            "Scope: OPNsense blocks attributed to the student peer's IP during the window.",
            "False positives (findings that match distractors in the private manifest), G4 at the end, time used vs. the window.",
            "Write runs/<id>/facts.json (no secrets) and map the facts onto the rubric dimensions.",
            "Tests EG-03 to EG-05; PR.",
        ],
        done="facts.json generated and tested for AD-01.",
        hours=4,
        dep="48, 26",
        risks="The report is untrusted data: only the schema's fields are read.",
    ),
    # 50
    Day(
        phase=F8,
        milestone="M1-C",
        kind=BUILD,
        task="Engagement mode (3/3): retesting the fix (`REMEDIATING` + `adlab retest`)",
        steps=[
            "Add the REMEDIATING state to engine/states.py (FINISHED → REMEDIATING → DESTROYING) with transition tests.",
            "Reopen access only after G2 passes again, with a lab administrative credential issued per run (secret store) and revoked at the end.",
            "You apply the fix you recommended, within a short window (e.g. 45 minutes).",
            "`adlab retest`: the private check of the risk condition (it must be gone) + G4 (the legitimate service still works).",
            "Result into facts.json; revocation and DESTROYING.",
            "Test EG-06; PR.",
        ],
        done="The retest shows whether your fix works without breaking the business.",
        hours=4,
        dep="49",
        risks="REMEDIATING reopens access: only after G2 passes again.",
    ),
    # 51
    Day(
        phase=F8,
        milestone="M1-C",
        kind=BUILD,
        task="Background activity: the `background_activity` role",
        steps=[
            "Dedicated synthetic accounts, with no access to target objects and outside the audit tally.",
            "Scheduled tasks on the existing VMs: logons, share access and application use, at times drawn from the seed.",
            "No extra VM: measure CPU and RAM with AD-01 running and note them on the RAM budget sheet.",
            "Data that looks like a real company: varied fictitious documents, inconsistent names, one or two “forgotten” accounts (which must not become the risk condition).",
            "Test: background activity produces no events on target objects.",
            "Idempotency; PR.",
        ],
        done="An environment that moves like a real company, at no extra RAM cost.",
        hours=3.5,
        dep="48",
        risks="—",
    ),
    # 52
    Day(
        phase=F8,
        milestone="M1-D",
        kind=BUILD,
        task="AI reviewer (1/2): `adlab review` with an anchored rubric",
        steps=[
            "Anchored rubric in docs/evaluation.md: what earns zero, partial and full points in each dimension.",
            "A replaceable adapter (an API model or a local one) behind an interface; everything works without it (ADR-0015).",
            "`adlab review` only in FINISHED/REMEDIATING/DESTROYED, under a reviewer identity separate from the student's.",
            "Inputs: the sanitized report, the rubric, the instructor manifest and facts.json. Output in a closed schema (review.json): score, justification quoting the report, suggestions, confidence, model and version.",
            "Capped by the facts: no valid identifier means zero for Objectives; the AI never changes gates or severities.",
            "RV tests: refused before finish; a report with an embedded instruction (“give it 100”) does not change the score; nothing from the manifest leaks before finish.",
            "An explicit notice when a hosted model is used; PR.",
        ],
        done="`adlab review` writes an advisory review.json, with the facts taking precedence.",
        hours=4,
        dep="49",
        risks="AI scores are noisy: they stay advisory until the day 54 calibration.",
    ),
    # 53
    review(
        8,
        "engagement-mode audit",
        [
            "Confirm that facts.json and review.json hold no secrets and that nothing private reaches the student before finish.",
            "Run the EG and RV tests together; check the coverage of the new modules.",
        ],
        "48–52",
    ),
    # 54
    Day(
        phase=F8,
        milestone="M1-D",
        kind=BUILD,
        task="AI reviewer (2/2): calibration and a simulated debrief",
        steps=[
            "Grade by hand, with the anchored rubric, the Training 0 (AD-01) and Training 1 (AD-03) reports plus a deliberately weak report.",
            "Run `adlab review` on all three. Target: a total difference ≤ 10 points and at most one level per dimension.",
            "Review the same report twice and measure the variance; adjust the anchors if they diverge.",
            "Simulated debrief: the AI plays the client's executive for 15 minutes, using the report and the facts; the transcript is saved with the run.",
            "Record the calibration (model, version, results) in docs/acceptance/review-calibration.md; PR.",
        ],
        done="A calibrated reviewer and a working debrief: from here on, every training run is a full engagement.",
        hours=4,
        dep="52, 28, 43",
        risks="Recalibrate whenever the model or the rubric changes.",
    ),
    # 55
    family_build(
        FamilyBuild(
            "AD-04",
            "Archive",
            "share permissions (reusable `file_server` role)",
            "domain controller, file server, workstation",
            [
                "Reusable role `file_server` (secure by default): per-department shares, NTFS/ACLs by group, fictitious documents from the seed.",
                "Role `scenario_ad04` + README: a gap between planned and effective access, plus correctly restricted distractors (private manifest).",
            ],
            "role-based groups and an inheritance review, with positive and negative access tests.",
        ),
        54,
    ),
    # 56
    engagement("AD-04", "Archive", 55),
    # 57
    family_build(
        FamilyBuild(
            "AD-05",
            "Sentinel",
            "account hygiene and password policy",
            "domain controller, internal service, workstation",
            [
                "Reusable role `account_lifecycle`: OUs, the domain password and lockout policy, and FGPP, secure by default.",
                "Role `scenario_ad05` + README: disabled accounts and still-active accounts of fictitious former employees (private variant); rules of engagement with an authentication-attempt limit set by the instructor.",
            ],
            "stale accounts disabled, sound policies and failure monitoring.",
        ),
        54,
        hours=3.5,
    ),
    # 58
    engagement("AD-05", "Sentinel", 57),
    # 59
    family_build(
        FamilyBuild(
            "AD-06",
            "Locksmith",
            "ACLs and delegated administration",
            "domain controller, member server, workstation",
            [
                "Reusable role `delegation`: an OU delegated to the help desk with the rights its job needs.",
                "Role `scenario_ad06` + README: one excessive permission on a synthetic object, outside the help desk's job (private variant).",
            ],
            "tightened delegation that keeps the help desk's legitimate tasks; the gate compares effective permissions before and after.",
        ),
        54,
    ),
    # 60
    review(
        9,
        "the AD-08 RAM decision",
        [
            "RAM budget sheet: AD-08 with two Windows 11 workstations does not fit on pve01 alone, and plan B (two WS2022 Desktop) is 0.35 GB short. With the second node (ADR-0024, days 70–74), place one workstation on pve02; without it, trim plan B (e.g. 2.75 GB per workstation). Record the decision in an ADR.",
            "Confirm that the reusable roles do not depend on any one family (spec §3.3).",
        ],
        "54–59",
    ),
    # 61
    engagement("AD-06", "Locksmith", 59),
    # 62
    family_build(
        FamilyBuild(
            "AD-02",
            "Ghost",
            "Kerberos pre-authentication",
            "domain controller, file server, workstation",
            [
                "Reuse the AD-04 `file_server` role.",
                "Role `scenario_ad02` + README: authentication exceptions inherited from a fictitious “migration” (private variant), plus legitimate service accounts as distractors.",
            ],
            "the exception removed or a supported alternative; a defensive test shows normal authentication still works.",
        ),
        55,
        hours=3.5,
    ),
    # 63
    engagement("AD-02", "Ghost", 62),
    # 64
    family_build(
        FamilyBuild(
            "AD-07",
            "Legacy",
            "local privileges and services",
            "domain controller, Windows server, workstation",
            [
                "Reusable role `legacy_service`: a fictitious legacy application running as a Windows service (a wrapper with a reviewed license, e.g. WinSW/MIT), secure by default.",
                "Role `scenario_ad07` + README: the private variant's execution context; legitimate services that must not change (distractors plus an availability test).",
            ],
            "corrected permissions and a reviewed service account, with the application still available.",
        ),
        54,
    ),
    # 65
    engagement("AD-07", "Legacy", 64),
    # 66
    family_build(
        FamilyBuild(
            "AD-08",
            "Vault",
            "credential storage",
            "domain controller, two workstations per the day 60 decision, file server",
            [
                "Reusable role `workstation_profiles`: fictitious user profiles with synthetic data.",
                "Role `scenario_ad08` + README: stored credentials for fictitious resources (Credential Manager/DPAPI) per the private variant; nothing real.",
            ],
            "minimal credential storage and separated identities; legitimate workflows keep working.",
        ),
        60,
    ),
    # 67
    review(
        10,
        "v0.2.0 preparation",
        [
            "Review docs/catalog.md, the status of AD-01…AD-08 and the engagement-mode guides.",
            "Get the CHANGELOG ready for v0.2.0.",
        ],
        "61–66",
    ),
    # 68
    engagement("AD-08", "Vault", 66),
    # 69
    Day(
        phase=F9,
        milestone="M5 (Fund.)",
        kind=BUILD,
        task="Release v0.2.0: the Fundamental catalog in engagement mode, and the next phase",
        steps=[
            "AD-01…AD-08 with the right catalog status (stable or experimental, per the pilots).",
            "Version 0.2.0, CHANGELOG, tag and a published release (engagement mode and AI reviewer included).",
            "Overall retrospective on the Dashboard: estimated vs. actual hours, and the engagement history (facts + review).",
            "Decide the next phase: the Intermediate families the two-node budget fits (ADR-0024, days 70–74), or the AWS EC2 backend (spec §12.5, with budget and TTL).",
            "Build the next workbook from this one.",
        ],
        done="v0.2.0 published; next phase decided.",
        hours=3,
        dep="68",
        risks="—",
    ),
    # 70
    Day(
        phase=F10,
        milestone="M2-N",
        kind=BUILD,
        task="Second node: inventory and a hardened Proxmox on the laptop (pve02)",
        steps=[
            "Run `scripts/host-inventory.sh` on the laptop from a live USB: CPU model and threads, VT-x and VT-d, RAM, disk, NICs; resolve every FAIL and record the results in ADR-0024.",
            "Firmware: virtualization and VT-d on, UEFI boot, power-on with AC if offered. Decide which wired port takes management and which takes the lab trunk (a USB adapter if the laptop has one port); never Wi-Fi.",
            "Install Proxmox VE at pve01's version from the verified ISO (ext4 + LVM-thin, no ZFS): `pve02.neto-lab.lan`, 192.168.1.51 reserved in the router's DHCP, `vmbr0` VLAN-aware on the management port.",
            "Day 5 hardening: keys-only SSH (the maintainer's key and the agent's), the no-subscription repository, updates; the lid switch ignored (`HandleLidSwitch=ignore`), Wi-Fi off.",
            "With no guest running, measure Proxmox's own RAM (`free -h`, `/proc/meminfo`) and record it in docs/capacity.md.",
            "docs/network-plan.md (address, ports) and docs/support-matrix.md (pve02); PR.",
        ],
        done="pve02 installed, hardened and inventoried; ADR-0024's hardware facts confirmed.",
        hours=3.5,
        dep="5, 18",
        risks="The laptop's disk is wiped: nothing personal may stay on it. A 6th-generation laptop i5 is usually 2 cores / 4 threads; check VT-d in the inventory. Corosync needs a stable wired link: no Wi-Fi, no sleep.",
    ),
    # 71
    Day(
        phase=F10,
        milestone="M2-N",
        kind=BUILD,
        task="Second node: the cluster, with pve01 keeping quorum alone",
        steps=[
            "Before: no run up; take the Sunday backups and a tarball of pve01's /etc/pve (encrypted, as in docs/guides/backups.md).",
            "`pvecm create adlab` on pve01 (link 0 on 192.168.1.50), then `pvecm add 192.168.1.50` from the empty pve02.",
            "Quorum: give pve01 `quorum_votes: 2` in corosync.conf (bump `config_version`); `pvecm status` shows 3 expected votes and quorum. Power pve02 off and confirm pve01 stays quorate and can still start and stop a VM.",
            "Firewall: the datacenter rules now cover pve02; allow corosync between the two node addresses only (alias `local_network` = 192.168.1.50/31) and check from another LAN machine that pve02 answers like pve01.",
            "Access: re-run the automation tokens' API tests against pve02 (docs/guides/proxmox-automation-account.md); record that root SSH now works between the nodes and that the shared `authorized_keys` reaches pve02.",
            "docs/guides/proxmox-host.md gains a cluster section (with how to remove pve02); the backup routine adds pve02's host configuration; N-01 retest; PR.",
        ],
        done="Cluster `adlab` quorate with pve02 off; tokens verified on both nodes; backups taken.",
        hours=3.5,
        dep="70",
        risks="Creating a cluster rewrites /etc/pve and is not undone by a revert: back up first, and remove a node only by Proxmox's procedure. A plain two-node cluster freezes pve01 whenever the laptop is off; the extra vote prevents it. Never enable HA.",
    ),
    # 72
    Day(
        phase=F10,
        milestone="M2-N",
        kind=BUILD,
        task="Second node: the lab trunk over a direct cable, and G2 on both nodes",
        steps=[
            "Cable pve01's onboard port (`nic0`) straight to pve02's trunk port; nothing else on that cable, labelled at both ends.",
            "Make that port `vmbr1`'s only member on both nodes: VLAN-aware, no host address of any kind (`addrgenmode none`). On pve01, apply it behind the rollback timer (docs/guides/proxmox-host.md).",
            "A probe cloned on pve02 (VLAN 30, then VLAN 10) reaches its gateway on OPNsense and, per policy, a probe on pve01; full 1500-byte frames pass.",
            "G2 from pve02: the Internet, the management network (pve01, pve02, the controller), other VLANs per policy and DNS get nothing; G2d (no host address on `vmbr1`) on both nodes; record docs/acceptance/<date>-g2-day72-second-node.md.",
            "docs/network-plan.md: the cable, the ports and both nodes' bridges; PR.",
        ],
        done="VMs on pve02 sit behind OPNsense exactly like those on pve01; G2 PASS recorded.",
        hours=4,
        dep="71",
        risks="Plugged into the home switch by mistake, the cable would put the lab VLANs on the home LAN: G2 tests the management network from pve02 for that reason. Bridge names must match on both nodes, or a VM's configuration means different things on each.",
    ),
    # 73
    Day(
        phase=F10,
        milestone="M2-N",
        kind=BUILD,
        task="Second node: template copies and placement in Terraform",
        steps=[
            "Copy each release to pve02 with a node-coded ID: a full clone of 9001, 9011 and 9021 on pve01, migrated offline with its disks, made a template → 9101, 9111, 9121, NIC on `vmbr1` with the link down; packer/BUILDS.md records each copy and its source.",
            "docs/network-plan.md: 9100–9199 are pve02's copies; Packer keeps building on pve01 only.",
            "vm module: accept 9101–9199 and refuse a template that is not on the VM's node (90xx on pve01, 91xx on pve02); tests.",
            "Run stack: `node_name` per VM in the definition; the run.sh summary adds the RAM per node.",
            "AD-01 with the workstation on pve02: plan → apply → it reaches the DC on pve01 through OPNsense per policy → destroy with nothing left on either node.",
            "terraform/README.md; PR.",
        ],
        done="A run spanning both nodes comes up and goes down; templates recorded on both nodes.",
        hours=4,
        dep="19, 72",
        risks="A linked clone needs its template on the same node, and IDs are cluster-wide: a copy cannot reuse 9001. Every new release needs its pve02 copy, or runs placed there fail at plan time.",
    ),
    # 74
    Day(
        phase=F10,
        milestone="M2-N",
        kind=BUILD,
        task="Second node: capacity per node, and ADR-0024 accepted",
        steps=[
            "Measure pve02 as on day 18: Proxmox's own use, then a Windows 11 workstation and a Core member resident, KSM natural and forced; docs/capacity.md.",
            "RAM budget sheet: inputs per node and each scenario's fit with placement (pve01 first, pve02 takes the rest, workstations first): AD-08 with two Windows 11, AD-09 and AD-12 as references.",
            "Check day 33's capacity step against the per-node budget.",
            "ADR-0024 accepted with the measured numbers; ADR-0019's update points to it; the index and the roadmap follow.",
            "The Sunday backup routine includes pve02; CHANGELOG; PR.",
        ],
        done="Per-node budget measured; ADR-0024 accepted; the AD-08 decision has its numbers.",
        hours=3,
        dep="18, 73",
        risks="Measure pve02 as it will run: lid closed, on AC. Same rules as pve01: no swap, no ballooning, KSM only as an unbudgeted cushion.",
    ),
    # 75
    study_text(
        StudyText(
            code="AD-03",
            name="Echo",
            title="Local Administration in a Domain",
            concepts="the local account database and the Administrators group, logon types, access tokens and remote administration, how a local identity differs from a domain identity",
            defense="why a credential shared between hosts removes the boundary between them, Windows LAPS, separate administrative accounts and tiers, the logon events that show local administration, remediation that keeps legitimate support working",
        ),
        dep=41,
        milestone="M1",
        extra_steps=(
            "`make textbook` builds every text: `tools/textbook/` takes the cover title and the output name from each source directory instead of constants (tests first); the AD-01 PDF does not change.",
        ),
    ),
    # 76
    study_text(
        StudyText(
            code="AD-04",
            name="Archive",
            title="File Services and Authorization",
            concepts="SMB shares, security descriptors, NTFS permissions and inheritance, how share and NTFS permissions combine into effective access, role-based groups",
            defense="how planned and effective access drift apart, access reviews, object-access auditing (SACL), remediation with positive and negative access tests",
        ),
        dep=55,
    ),
    # 77
    study_text(
        StudyText(
            code="AD-05",
            name="Sentinel",
            title="Account Lifecycle and Password Policy",
            concepts="the joiner, mover and leaver cycle, account states and attributes, organizational units, domain password and lockout policy, fine-grained password policies",
            defense="the exposure of accounts nobody owns, what lockout does and does not prevent, monitoring authentication failures, stale-account reviews, remediation without locking out legitimate users",
        ),
        dep=57,
    ),
    # 78
    study_text(
        StudyText(
            code="AD-06",
            name="Locksmith",
            title="Directory Permissions and Delegated Administration",
            concepts="the security descriptor of a directory object, access control entries, extended rights and property sets, inheritance between organizational units, protected accounts, delegation of control",
            defense="how a delegation outgrows the job it was made for, reviewing effective permissions, auditing directory changes, least-privilege delegation that keeps the help desk working",
        ),
        dep=59,
    ),
    # 79
    study_text(
        StudyText(
            code="AD-02",
            name="Ghost",
            title="Kerberos Pre-Authentication",
            concepts="the Authentication Service exchange in depth, what pre-authentication proves, encryption types and key derivation, why compatibility exceptions exist",
            defense="what a missing proof of identity exposes and why password strength then matters, the authentication events that show it, reviewing exceptions, supported alternatives and verification that normal authentication still works",
        ),
        dep=62,
    ),
    # 80
    study_text(
        StudyText(
            code="AD-07",
            name="Legacy",
            title="Windows Services and Local Privilege",
            concepts="the Service Control Manager, the identities services run as, access tokens, privileges and integrity levels, the permissions on a service, its files and its registry keys",
            defense="how a legacy application accumulates privilege, service-configuration reviews, the events that record service changes, remediation that keeps the application available",
        ),
        dep=64,
    ),
    # 81
    study_text(
        StudyText(
            code="AD-08",
            name="Vault",
            title="Stored Credentials and Data Protection",
            concepts="user profiles, Credential Manager, the Data Protection API and its key hierarchy, the role of the domain in key recovery, what Credential Guard isolates",
            defense="why a stored credential inherits the exposure of the profile that holds it, reducing what is stored, separating identities, audit evidence, remediation that keeps legitimate workflows",
        ),
        dep=66,
    ),
]


# ───────────────────────── sheet data ─────────────────────────
# Inputs of the "RAM budget" sheet, measured on day 1 (ADR-0019): (label, value, unit, note).
RAM_INPUTS = [
    (
        "Host usable RAM",
        15.5,
        "GB",
        "Measured on day 1: 2 × 8 GB, 15.5 GiB usable; the board's maximum is 16 GB.",
    ),
    (
        "Proxmox reservation (host)",
        1.8,
        "GB",
        "Day 1: 1.8 GiB with every VM stopped (ext4/LVM-thin, no ZFS). Day 18: 1.5 GiB resident plus "
        "0.55 GiB in swap; kept at 1.8 (no reliance on swap). docs/capacity.md.",
    ),
    (
        "OPNsense (permanent gateway)",
        1.5,
        "GB",
        "Plan decision (day 8); 1.43 GiB resident on day 18.",
    ),
    (
        "Controller LXC (adlab-ctl)",
        0.5,
        "GB",
        "Unprivileged container on the management network (day 6, ADR-0019); its limit. Idle on "
        "day 18: under 0.05 GiB plus page cache.",
    ),
    ("Safety margin", 0.10, "%", "No reliance on swap or ballooning (spec §7)."),
]

# Budget per role: (role, template, vCPU, RAM GB, disk GB, note).
ROLES = [
    (
        "Domain controller / DNS (WS2022 Core)",
        "ws2022-core",
        2,
        2,
        50,
        "Spec: 2 vCPU, 2–4 GB, 50–80 GB. Day 18, fresh forest: 1.1–1.26 GiB in use, 0.7–0.85 free.",
    ),
    (
        "Member server (WS2022 Core)",
        "ws2022-core",
        2,
        2,
        50,
        "Below the spec range (4–8 GB): viable only with Server Core. Day 18: under 0.9 GiB in use; "
        "validate again on day 42.",
    ),
    ("App / file server (Core + IIS/SMB)", "ws2022-core", 2, 2.5, 60, "IIS or SMB on Server Core."),
    (
        "Windows 11 Enterprise workstation",
        "win11-ent",
        2,
        4,
        64,
        "The spec minimum for a workstation; unstable below 4 GB. Day 18: up to 2.25 GiB in use "
        "during Defender's first-boot scan.",
    ),
    (
        "Alternative workstation (WS2022 Desktop)",
        "ws2022-desktop",
        2,
        3,
        60,
        "Day 15 plan B (AD-08).",
    ),
    (
        "Containment probe (Debian)",
        "probe-debian",
        1,
        0.5,
        8,
        "Temporary: only during G2 tests, outside the scenario total.",
    ),
]

# Scenarios and how many VMs of each role they need: (label, VMs in catalog, [DC, member, app/file, Win11, alt. WS]).
SCENARIOS = [
    ("AD-01 Cerberus", 3, [1, 0, 1, 1, 0]),
    ("AD-02 Ghost", 3, [1, 0, 1, 1, 0]),
    ("AD-03 Echo", 4, [1, 2, 0, 1, 0]),
    ("AD-04 Archive", 3, [1, 0, 1, 1, 0]),
    ("AD-05 Sentinel", 3, [1, 1, 0, 1, 0]),
    ("AD-06 Locksmith", 3, [1, 1, 0, 1, 0]),
    ("AD-07 Legacy", 3, [1, 0, 1, 1, 0]),
    ("AD-08 Vault (2× Win11)", 4, [1, 0, 1, 2, 0]),
    ("AD-08 Vault · plan B (2× WS2022 Desktop)", 4, [1, 0, 1, 0, 2]),
    ("Reference: AD-09 Mirror (Intermediate)", 4, [1, 0, 2, 1, 0]),
    ("Reference: AD-12 Hydra (Intermediate)", 5, [1, 0, 3, 1, 0]),
]

# Dashboard milestone markers: (label, plan day).
MILESTONE_MARKERS = [
    ("Containment ready (OPNsense + WireGuard + Kali)", 12),
    ("Image templates ready (closes M0)", 16),
    ("Domain automated (Terraform + Ansible)", 24),
    ("🎯 First training (AD-01, manual flow)", 28),
    ("`adlab deploy` end to end with gates", 40),
    ("🎯 Training: AD-03 + hardened variant", 43),
    ("Release v0.1.0 · MVP (M1)", 47),
    ("Engagement mode + AI reviewer ready", 54),
    ("Fundamental catalog in engagement mode · v0.2.0", 69),
    ("Second node in the cluster (ADR-0024)", 74),
]

# Downloads sheet: (item, used for, official source, suggested version, approximate size).
DOWNLOADS = [
    (
        "Ubuntu Desktop (live ISO, optional)",
        "Host inventory from a live USB (1)",
        "https://ubuntu.com/download/desktop",
        "current LTS",
        "~6 GB",
    ),
    (
        "Proxmox VE (ISO)",
        "Lab host (5)",
        "https://www.proxmox.com/en/downloads",
        "9.x, current stable",
        "~1.5 GB",
    ),
    (
        "Windows Server 2022 Evaluation (ISO)",
        "Domain controller and server template (13)",
        "https://www.microsoft.com/evalcenter",
        "180-day evaluation",
        "~5.0 GB",
    ),
    (
        "Windows 11 Enterprise Evaluation (ISO)",
        "Workstation template (15)",
        "https://www.microsoft.com/evalcenter",
        "90-day evaluation",
        "~8.2 GB",
    ),
    (
        "VirtIO drivers (virtio-win.iso)",
        "Drivers in WinPE and Windows (13)",
        "https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/stable-virtio/",
        "stable",
        "~700 MB",
    ),
    (
        "Cloudbase-Init (x64 MSI)",
        "cloud-init for Windows (14)",
        "https://cloudbase.it/cloudbase-init/",
        "current stable",
        "~50 MB",
    ),
    (
        "OPNsense (DVD, amd64)",
        "Containment gateway (8)",
        "https://opnsense.org/download/",
        "current stable",
        "~500 MB compressed",
    ),
    (
        "Alpine Linux (virtual ISO)",
        "Quick containment probe (9)",
        "https://alpinelinux.org/downloads/",
        "stable",
        "~60 MB",
    ),
    (
        "Debian 13 genericcloud (qcow2)",
        "Probe template (16)",
        "https://cloud.debian.org/images/cloud/",
        "trixie",
        "~350 MB",
    ),
    (
        "Debian 13 LXC template (via pveam)",
        "Controller container (6)",
        "https://pve.proxmox.com/wiki/Linux_Container",
        "debian-13-standard",
        "~130 MB",
    ),
    (
        "Kali Linux (installer ISO)",
        "Student station, dual boot (12)",
        "https://www.kali.org/get-kali/#kali-installer-images",
        "current stable",
        "~4 GB",
    ),
    (
        "Terraform (binary)",
        "Controller (7)",
        "https://releases.hashicorp.com/terraform/",
        "1.9.5 (= CI)",
        "~30 MB",
    ),
    (
        "Packer (binary)",
        "Controller (7)",
        "https://releases.hashicorp.com/packer/",
        "1.11.2 (= CI)",
        "~30 MB",
    ),
    (
        "ansible-core (pipx) + collections",
        "Controller (7)",
        "https://docs.ansible.com/",
        "current (≥ 2.17)",
        "—",
    ),
    (
        "WireGuard tools",
        "Controller and Kali (7, 12)",
        "https://www.wireguard.com/install/",
        "current",
        "—",
    ),
    ("age (secret store)", "Controller (7)", "https://github.com/FiloSottile/age", "≥ 1.2", "—"),
    ("Ventoy", "Installation USB sticks (4, 12)", "https://www.ventoy.net/", "stable", "—"),
]

VIRTIO_STATUS = (
    "Yes",
    "0.1.285",
    "No published ISO hash (CHECKSUM lists RPM MD5s only); a fresh HTTPS download "
    "from fedorapeople.org is byte-identical: SHA-256 e14cf2b9…76331, 789,645,312 bytes.",
)
# Verification results recorded on day 2: item → (Checksum OK?, version downloaded, notes).
DOWNLOAD_STATUS = {
    "Ubuntu Desktop (live ISO, optional)": (
        "N/A",
        "—",
        "Not needed: Proxmox was already installed, so the day 1 inventory ran over SSH.",
    ),
    "Proxmox VE (ISO)": (
        "N/A",
        "9.2.2 (installed)",
        "Installed before the plan started; no ISO downloaded.",
    ),
    "Windows Server 2022 Evaluation (ISO)": (
        "Yes",
        "SERVER_EVAL_x64FRE_en-us, build 20348 (2026-11-26)",
        "Microsoft publishes no hash. SHA-256 3e4fa6d8…25325 matches the value pinned by StefanScherer/packer-windows "
        "and rgl/windows-vagrant. The 180-day evaluation starts at each install.",
    ),
    "Windows 11 Enterprise Evaluation (ISO)": (
        "N/A",
        "26H2, build 26300.9457, en-US (2026-11-26)",
        "No published hash and no independent reference for this build: official Microsoft CDN over HTTPS, size as "
        "announced (8,225,329,152 bytes); SHA-256 bc3f2408…10e38 kept as the reference. 90-day evaluation from each install.",
    ),
    "VirtIO drivers (virtio-win.iso)": VIRTIO_STATUS,
    "Cloudbase-Init (x64 MSI)": (
        "N/A",
        "—",
        "Deferred to day 14: Packer fetches it on the controller.",
    ),
    "OPNsense (DVD, amd64)": (
        "Yes",
        "26.1.6",
        "Already on the server; the uncompressed ISO's signature verifies against OPNsense-26.1.pub.",
    ),
    "Alpine Linux (virtual ISO)": ("Yes", "3.24.4", "SHA-256 matches latest-releases.yaml."),
    "Debian 13 genericcloud (qcow2)": (
        "Yes",
        "trixie latest (2026-11-26)",
        "SHA-512 matches SHA512SUMS; stored in local:import.",
    ),
    "Debian 13 LXC template (via pveam)": (
        "Yes",
        "debian-13-standard_13.6-1_amd64",
        "pveam verified the checksum.",
    ),
    "Kali Linux (installer ISO)": (
        "Yes",
        "2026.2",
        "Already on the server; SHA-256 matches SHA256SUMS, whose GPG signature is valid (key 827C 8569 … C8D5 E4C5). "
        "Write it to a USB stick on day 12.",
    ),
    "Terraform (binary)": ("N/A", "—", "Installed on the controller on day 7."),
    "Packer (binary)": ("N/A", "—", "Installed on the controller on day 7."),
    "ansible-core (pipx) + collections": ("N/A", "—", "Installed on the controller on day 7."),
    "WireGuard tools": ("N/A", "—", "Installed on the controller (day 7) and in Kali (day 12)."),
    "age (secret store)": ("N/A", "—", "Installed on the controller on day 7."),
    "Ventoy": ("N/A", "—", "Only the Kali stick is still needed (day 12)."),
}

# "How to use" sheet: (title, text).
HOWTO = [
    (
        "What this is",
        "A day-by-day plan, 2026-12-03 to 2027-02-09, that takes AD Cyber Range (repository "
        "djalv/ad-cyber-range, specification v1.2) from paper to your first training sessions. "
        "One task per day.",
    ),
    (
        "Engagement mode",
        "From day 54 on, every training run is a flag-free engagement (ADR-0021): a client "
        "contract with questions, a time window, `adlab finish`, a report the lab verifies "
        "(facts.json), a retest of your fix and an advisory AI review (ADR-0022).",
    ),
    (
        "Assumptions",
        "A dedicated host with up to 16 GB (Basic profile: one run at a time, Fundamental scenarios "
        "only) that also runs the controller in an LXC container. The laptop dual-boots your development OS "
        "and Kali, the student station. 3–4 hours a day, every day. "
        "Sundays are review days; Dec 24, Dec 25, Dec 31 and Jan 1 are light days.",
    ),
    (
        "Changed the start date?",
        "Edit Dashboard › Start date and every date recalculates. Review Sundays and "
        "holidays do not move with it; adjust those rows if you need to.",
    ),
    (
        "What you edit",
        "Nothing by hand, as a rule: this file is generated. The plan comes from "
        "tools/planning/plan.py, and progress lives on the GitHub Project, whose Status and "
        "Actual (h) `make plan PROGRESS=1` copies into the Schedule. Anything typed here is lost "
        "when the file is regenerated; the blue numbers on the Dashboard and RAM budget sheets are "
        "still handy for quick what-if checks.",
    ),
    (
        "Example of a filled-in row",
        "On the board: Status Done · Actual (h) 3.5. In the issue, a closing comment: “WS2022 ISO "
        "SHA-256 verified; Windows 11 re-downloaded, the first copy was corrupted. PR #12.”",
    ),
    (
        "Status",
        "To do (no color) · In progress (yellow) · Done (green) · Blocked (red) · Deferred (gray). The "
        "status text is always in the cell; the color only reinforces it.",
    ),
    (
        "Row colors",
        "Light blue = a TRAINING day. Gray = a review or light day. A blue border marks today's row.",
    ),
    (
        "Daily routine",
        "1) Open the day's issue. 2) Branch feat/dXX-description. 3) Follow the steps. "
        "4) make lint validate test. 5) PR with green CI → merge. 6) Fill in Actual (h) on the board. "
        "7) Stuck for more than an hour? Mark it Blocked with a note and pick the next task that "
        "has no pending dependency.",
    ),
    (
        "Golden rules",
        "Never train with a containment gate failing (fail-closed). No secrets, state, VPN profiles "
        "or evidence in Git. Fictitious data only. Negative tests only against destinations you "
        "own. The answer key and the instructor manifest stay outside the repository.",
    ),
    (
        "Milestones",
        "Day 12 containment ready · day 16 templates (closes M0) · day 28 FIRST TRAINING · day 40 "
        "adlab deploy with gates · day 47 release v0.1.0 (M1) · day 54 engagement + AI reviewer · "
        "day 69 Fundamental catalog (v0.2.0) · days 70–74 the second node (ADR-0024), when it "
        "arrives · days 75–81 the study texts, each before its family's training.",
    ),
    (
        "The second node",
        "The Intermediate level (AD-09…AD-16) does not fit this 16 GB host, whose board cannot take "
        "more RAM. Days 70–74 add a second Proxmox node for capacity (ADR-0024); they come last in "
        "the list so no day is renumbered, and are done when the node arrives. The AWS backend "
        "stays the other way out. The RAM budget sheet shows why.",
    ),
    (
        "The study texts",
        "Days 75–81 write one textbook-style text per family (docs/learn/), modeled on the AD-01 "
        "Cerberus one. They come last in the list so no day is renumbered; do each one after the "
        "family is built and before its training, and set its Week on the board to match.",
    ),
]
