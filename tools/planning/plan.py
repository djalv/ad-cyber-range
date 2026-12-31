"""The day-by-day plan, from paper to the stable release: the content every generator reads.

This module is data. ``workbook.py`` renders it as the planning workbook and ``issues.py`` turns
each non-light day into a GitHub issue, so the spreadsheet, the issues and the project board can
never disagree.

Days 1 to 33 are written out: they are done, and their numbers are in issues, pull requests and
documents. Everything after them is ``SEQUENCE``, a list of tasks in the order they are done, from
``backlog.py`` (the platform) and ``families.py`` (the catalog). To change the plan, change that
list; the numbers, the Sunday reviews and the dependencies follow (see ``tools/README.md``).
"""

import datetime as dt

from tools.planning import backlog
from tools.planning.families import (
    ADVANCED,
    ADVANCED_FAMILIES,
    CRTE,
    CRTE_FOREST_FAMILIES,
    ECHO,
    FINAL,
    FUNDAMENTAL,
    FUNDAMENTAL_FAMILIES,
    INTERMEDIATE,
    INTERMEDIATE_FAMILIES,
    LEVIATHAN,
    MECM_SITE,
    MONITORED,
    RAGNAROK,
    SKYBRIDGE,
    SPECIALIST,
    SPECIALIST_FAMILIES,
    VAULT,
    WARDEN,
    WATCHTOWER,
    Family,
    Level,
    family_days,
    lab_days,
    study_day,
    training_days,
    variants_day,
)
from tools.planning.model import (
    BUILD,
    F0,
    F1,
    F2,
    F3,
    F4,
    F5,
    F7,
    LIGHT,
    PHASES,
    REVIEW,
    ROUTINE,
    START,
    TRAINING,
    Day,
    Pace,
    ReviewCheck,
    Task,
    calendar,
    hold_reviews,
    review,
    schedule,
)

__all__ = ["BUILD", "LIGHT", "PHASES", "REVIEW", "ROUTINE", "START", "TRAINING", "Day"]

# ───────────────────────── days 1 to 33, done ─────────────────────────
FIRST_DAYS = [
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
        [
            ReviewCheck(
                "Proxmox networking reading",
                (
                    "Read the Proxmox Admin Guide on network configuration (bridges, VLAN-aware) and user management (pools, tokens, ACLs).",
                    "Sketch the addressing plan (home LAN, management, VLANs 10/20/30, the 10.220.0.0/24 tunnel) and look for overlaps.",
                    "Proxmox is already installed: instead of an installation stick, read the Proxmox firewall chapter for day 5.",
                ),
            )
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
        [
            ReviewCheck(
                "containment retest",
                (
                    "Re-run the day 9 negative tests after this week's changes.",
                    "Check ADRs 0005, 0007, 0008, 0011 and 0012 against what you built; update whatever changed.",
                    "Also back up the Proxmox /etc/network/interfaces.",
                ),
            )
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
        [
            ReviewCheck(
                "measured RAM",
                (
                    "Start a cloned domain controller, server and workstation by hand and measure real RAM (PVE UI and `free -h`) with KSM on.",
                    "Enter the measured values on the “RAM budget” sheet and reassess AD-03 and AD-08.",
                    "Destroy the clones and confirm no orphaned VM carries a run-<id> tag (the controller and OPNsense carry `adlab;infra`).",
                ),
            )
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
        [
            ReviewCheck(
                "a timed full cycle",
                (
                    "From scratch: terraform apply → ansible (common, ad_ds, member, identities) → destroy, timing each phase.",
                    "Write the timings down: they become the estimates `adlab plan` reports.",
                ),
            )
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
        [
            ReviewCheck(
                "engine coverage",
                ("`make test`: hold the new engine modules to the 90% CI floor or better.",),
            )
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
]

# ───────────────────────── the open plan ─────────────────────────
# The MVP's second family: its text and its design come first, then the lab, the capacity pilot and
# a training in Standard mode with a replay on the hardened variant.
MVP = Level("Fundamental", F7, "M1", 2.5, 1, report_day=False, lab_days=1, ready=("ad01-e2e",))
ECHO_DAYS = [
    study_day(
        ECHO,
        MVP,
        (
            "`make textbook` builds every text: `tools/textbook/` takes the cover title and the output name from each source directory instead of constants (tests first); the AD-01 PDF does not change.",
        ),
    ),
    Task(
        key="AD-03-lab",
        phase=F7,
        milestone="M1",
        kind=BUILD,
        task="AD-03 Echo role (two members and a workstation, inconsistent local administration)",
        steps=[
            "Start from the public design written with the study text; check it against the RAM budget sheet (Core domain controller 2 GB, two Core members 2 GB each, workstation 4 GB).",
            "Role `scenario_ad03` + README: local administrator accounts with the same name on different hosts, and legitimate accounts as distractors.",
            "Believable target artifacts with per-run identifiers and auditing on each server; the private values in the instructor manifest.",
            "Hardened variant: Windows LAPS through GPO plus separate administrative accounts, without breaking legitimate administration.",
            "AD-03 gates G4/G5.",
            "Idempotency + PR.",
        ],
        done="AD-03 configurable as the default and the hardened variant.",
        hours=4,
        needs=(14, "AD-03-text"),
        risks="No native LAPS in the template? Go back to day 14 and build r002 with the cumulative update. The maintainer writes the `default` variant.",
        areas=("ansible", "scenario"),
    ),
    Task(
        key="AD-03-pilot",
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
        needs=("AD-03-lab",),
        risks="Do not rely on swap or aggressive ballooning to make it fit (spec §7).",
        areas=("scenario",),
    ),
    Task(
        key="AD-03-training",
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
        needs=("AD-03-pilot",),
        risks="A gate failed? Do not train: fix it first.",
        areas=("scenario",),
    ),
]


def _days_of(families: list[Family], level: Level) -> list[Task]:
    return [task for family in families for task in family_days(family, level)]


# The CRTE track joined the plan when its issues already existed: its tasks are done after the
# Advanced level, and numbered after all the others.
CRTE_AT_HOME = [
    *backlog.CRTE_START,
    *_days_of(CRTE_FOREST_FAMILIES, CRTE),
    *backlog.CRTE_EXTENSIONS,
]
CRTE_HYBRID = [
    *backlog.HYBRID,
    *family_days(WARDEN, CRTE),
    *family_days(SKYBRIDGE, CRTE),
    variants_day(CRTE, 1, "AD-33 to AD-37", ("AD-36-training", "AD-37-training")),
    variants_day(CRTE, 2, "AD-38 to AD-42", ("AD-42-training", "variants-crte-1")),
    *backlog.CRTE_END,
]
# In the order they joined the plan: a later addition goes at the end.
ADDED = [task.key for task in (*CRTE_AT_HOME, *CRTE_HYBRID, *backlog.THIRD_NODE)]

# The order the work is done in. A family is always its study text, then its lab, then its training.
SEQUENCE = [
    *backlog.ENGINE,
    *backlog.GATES,
    *backlog.FIRST_RUN,
    *ECHO_DAYS,
    *backlog.OPERATION,
    *backlog.INSTALLER,
    *backlog.ENGAGEMENT,
    *_days_of(FUNDAMENTAL_FAMILIES[:4], FUNDAMENTAL),
    backlog.IMAGE_REFRESH_1,
    *_days_of(FUNDAMENTAL_FAMILIES[4:], FUNDAMENTAL),
    *backlog.SECOND_NODE,
    *family_days(VAULT, FUNDAMENTAL),
    variants_day(FUNDAMENTAL, 1, "AD-01 to AD-04", ("AD-02-training", "AD-04-training")),
    variants_day(FUNDAMENTAL, 2, "AD-05 to AD-08", ("AD-08-training", "variants-fundamental-1")),
    *backlog.FUNDAMENTAL_RELEASE,
    *backlog.ASSISTANT,
    *backlog.TARGETS,
    *backlog.INTERMEDIATE_START,
    *_days_of(INTERMEDIATE_FAMILIES, INTERMEDIATE),
    variants_day(INTERMEDIATE, 1, "AD-09 to AD-12", ("AD-09-report", "AD-12-report")),
    variants_day(INTERMEDIATE, 2, "AD-13 to AD-16", ("AD-16-report", "variants-intermediate-1")),
    *backlog.THIRD_NODE,
    *backlog.INTERMEDIATE_END,
    *backlog.AWS,
    *backlog.ADVANCED_START,
    *_days_of(ADVANCED_FAMILIES, ADVANCED),
    study_day(LEVIATHAN, ADVANCED),
    MECM_SITE,
    *lab_days(LEVIATHAN, ADVANCED),
    *training_days(LEVIATHAN, ADVANCED),
    variants_day(ADVANCED, 1, "AD-17 to AD-20", ("AD-17-report", "AD-20-report")),
    variants_day(ADVANCED, 2, "AD-21 to AD-24", ("AD-24-report", "variants-advanced-1")),
    *backlog.ADVANCED_END,
    *CRTE_AT_HOME,
    *backlog.OBSERVABILITY,
    *CRTE_HYBRID,
    *family_days(WATCHTOWER, MONITORED),
    *backlog.VPN_ALTERNATIVES,
    *backlog.SPECIALIST_START,
    *_days_of(SPECIALIST_FAMILIES, SPECIALIST),
    *family_days(RAGNAROK, FINAL),
    variants_day(SPECIALIST, 1, "AD-25 to AD-28", ("AD-28-report",)),
    variants_day(SPECIALIST, 2, "AD-29 to AD-32", ("AD-32-report", "variants-specialist-1")),
    *backlog.SPECIALIST_END,
    *backlog.CONCURRENCY,
    *backlog.STABLE,
]
_later, NUMBERS = schedule(SEQUENCE, first=len(FIRST_DAYS) + 1, added=ADDED)
_numbered = [*FIRST_DAYS, *_later]

# The pace. The first four full days closed 23 tasks (November 26 to 30, 2026: 32.5 hours, about
# 1.4 each). Two trainings, because an engagement's window lasts up to four hours by the clock.
PACE = Pace(
    start=dt.date(2026, 12, 28),
    tasks=5,
    trainings=2,
    holidays=(dt.date(2026, 12, 31), dt.date(2027, 1, 1)),
)
FIRST_TRAINING = 28
OPEN = [
    FIRST_TRAINING,
    *NUMBERS.values(),
    *(n for n, day in enumerate(_numbered, start=1) if n > len(FIRST_DAYS) and day.kind == LIGHT),
]
_coming = calendar(_numbered, OPEN, PACE)
DAYS = hold_reviews(
    _numbered,
    _coming,
    backlog.REVIEW_CHECKS,
    week=1 + sum(day.kind == REVIEW for day in FIRST_DAYS),
)
DATES = {n: START + dt.timedelta(days=n - 1) for n in range(1, len(FIRST_DAYS) + 1)} | _coming
ORDER = sorted(DATES, key=lambda number: (DATES[number], number))
TASKS = [number for number in ORDER if DAYS[number - 1].kind != LIGHT]
END = max(DATES.values())


def day_number(key: str) -> int:
    """The number of a task of ``SEQUENCE``.

    Args:
        key: The task's key, e.g. ``"AD-04-lab"``.

    Returns:
        The plan day number.
    """
    return NUMBERS[key]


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
        "Plan decision (day 8); 1.43 GiB resident on day 18, 1.45 on day 43.",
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
        "Spec: 2 vCPU, 2–4 GB, 50–80 GB. Days 18 and 43: 1.1–1.26 GiB in use, 0.7–0.85 free.",
    ),
    (
        "Member server (WS2022 Core)",
        "ws2022-core",
        2,
        2,
        50,
        "Below the spec range (4–8 GB): viable only with Server Core. Days 18 and 43: about 0.9 GiB "
        "in use, 1 free.",
    ),
    ("App / file server (Core + IIS/SMB)", "ws2022-core", 2, 2.5, 60, "IIS or SMB on Server Core."),
    (
        "Windows 11 Enterprise workstation",
        "win11-ent",
        2,
        4,
        64,
        "The spec minimum for a workstation; unstable below 4 GB. Day 18: up to 2.25 GiB in use "
        "during Defender's first-boot scan; day 43, settled: 1.45.",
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
    ("Reference: AD-33 Lineage (CRTE track)", 3, [2, 1, 0, 0, 0]),
    ("Reference: AD-35 Embassy (CRTE track)", 4, [2, 2, 0, 0, 0]),
    ("Reference: AD-38 Detour (CRTE track)", 4, [3, 1, 0, 0, 0]),
    ("Reference: AD-41 Warden (CRTE track)", 3, [1, 1, 0, 1, 0]),
]

# Dashboard milestone markers: (label, plan day).
MILESTONE_MARKERS = [
    ("Containment ready (OPNsense + WireGuard + Kali)", 12),
    ("Image templates ready (closes M0)", 16),
    ("Domain automated (Terraform + Ansible)", 24),
    ("🎯 First training (AD-01, manual flow)", 28),
    ("`adlab deploy` end to end with gates", day_number("ad01-e2e")),
    ("🎯 Training: AD-03 + hardened variant", day_number("AD-03-training")),
    ("Release v0.1.0 · MVP and installer (M1)", day_number("release-0.1.0")),
    ("Engagement mode + AI reviewer ready", day_number("calibration")),
    ("Windows 11 image rebuilt (before 2027-02-26)", day_number("image-refresh-1")),
    ("Second node in the cluster (ADR-0024)", day_number("node-capacity")),
    ("Third node in the cluster (ADR-0040)", day_number("third-node-capacity")),
    ("Fundamental catalog in engagement mode · v0.2.0", day_number("release-0.2.0")),
    ("AI assistant over MCP (M1-A/B)", day_number("mcp-acceptance")),
    ("Intermediate catalog, several targets · v0.3.0", day_number("release-0.3.0")),
    ("AWS backend certified with two pilots", day_number("aws-pilots")),
    ("Advanced catalog · v0.4.0", day_number("release-0.4.0")),
    ("CRTE track: every learning objective practised", day_number("crte-coverage")),
    ("Observability and Purple Team, with AD-30", day_number("AD-30-report")),
    ("Tailscale, Headscale and the remote station", day_number("remote-station")),
    ("The 42 families · v0.5.0", day_number("release-0.5.0")),
    ("Stable release · v1.0.0", day_number("release-1.0.0")),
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
        f"A day-by-day plan, {START} to {END}, that takes AD Cyber Range (repository "
        "djalv/ad-cyber-range, specification v1.3) from paper to the stable release: the platform, "
        f"the 42 families and your training on each one. Up to {PACE.tasks} tasks a day.",
    ),
    (
        "Numbers and dates",
        "D47 names a task and never changes; its date does. The dates come from the pace (`PACE` in "
        f"tools/planning/plan.py): up to {PACE.tasks} tasks a day, {PACE.trainings} of them "
        "trainings, because an engagement's window lasts up to four hours by the clock. The first "
        "four full days (November 26 to 30, 2026) closed 23 tasks at about 1.4 hours each. The "
        "numbers missing from the Schedule are holidays, and reviews that this pace made "
        "unnecessary. A task that joined the plan later has a number after the last one, wherever it "
        "falls in the order: the CRTE track starts at "
        f"D{day_number('crte-level')} and is done after the Advanced level.",
    ),
    (
        "The order",
        "The Schedule is in the order of the work. A family is always the same three things: the "
        "study text with the public design, then the lab, then your blind engagement. Upper "
        "levels split the lab and the engagement into several tasks. A training that waits for its "
        "turn does not hold back the builds after it.",
    ),
    (
        "Spec coverage",
        "Every section, gate, acceptance criterion, command and family of the specification, with "
        "the tasks that deliver it. A test fails when the specification gains something the plan "
        "does not cover.",
    ),
    (
        "Engagement mode",
        f"From day {day_number('calibration')} on, every training run is a flag-free engagement (ADR-0021): a client "
        "contract with questions, a time window, `adlab finish`, a report the lab verifies "
        "(facts.json), a retest of your fix and an advisory AI review (ADR-0022).",
    ),
    (
        "Assumptions",
        "A dedicated host with up to 16 GB (Basic profile: one run at a time, Fundamental scenarios "
        "only) that also runs the controller in an LXC container, and two capacity nodes when they arrive. "
        "What does not fit at home runs on cheap EC2 Spot instances, and all of them "
        "together cost at most US$ 20 a month (ADR-0037). The student station is a Kali VM on another computer. The host holds one run: test a lab before a training starts or after its "
        "report, never beside it. Sundays are review days; Dec 24, Dec 25, Dec 31 and Jan 1 are "
        "holidays.",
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
        "Light blue = a TRAINING day. Gray = a review day. A blue border marks today's row.",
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
        " · ".join(
            f"day {number} {label.removeprefix('🎯 ')}" for label, number in MILESTONE_MARKERS
        )
        + ".",
    ),
    (
        "Where it runs",
        "This 16 GB host holds the Fundamental level. The second node (ADR-0024, days "
        f"{day_number('node-inventory')}–{day_number('node-capacity')}, when it arrives) opens part of "
        f"the Intermediate one. Day {day_number('capacity-decision')} decides, with measured numbers, "
        "where the Advanced and Specialist levels run. The third node (ADR-0040, days "
        f"{day_number('third-node-base')}–{day_number('third-node-capacity')}) should hold all but the two largest. "
        "Nothing is bought and no cloud account is opened before that. The RAM budget sheet shows why.",
    ),
]
