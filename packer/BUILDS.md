# Image builds

One entry per released template, newest first. A release is immutable: a new build gets a new
revision and a new VM ID. No secret goes here.

Every release's NIC is on `vmbr1`, untagged, with the link down. The build runs on `vmbr0`, and
the last step moves the NIC with [`scripts/template-nic-to-lab.sh`](../scripts/template-nic-to-lab.sh).
A clone copies the template's NIC, and the Terraform token may not use `vmbr0`, so it could not
clone a template left there. The three releases below were moved on 2026-11-29 (plan day 17); only
`net0` changed, and the bases stay on `vmbr0` for Packer.

## `tpl-probe-debian-r001` (VM 9021)

| Item | Value |
|---|---|
| Image | Debian 13 `genericcloud` **20261123-2671**, `debian-13-genericcloud-amd64-20261123-2671.qcow2`, SHA-512 `76488ba3…b0cda03` (from cloud.debian.org's `SHA512SUMS` for that build) |
| Released | 2026-11-29, plan day 16 |
| Built by | [`scripts/build-probe-template.sh`](../scripts/build-probe-template.sh), as root on `pve01` (importing a cloud image is reserved to root), from the day 16 pull request (closes #21) |
| Added | `curl` 8.14.1, `netcat-openbsd` 1.229, `bind9-dnsutils` 9.20.30 (`dig`), `iputils-ping`, `traceroute` 2.1.6, `qemu-guest-agent` 10.0.13; `apt-get dist-upgrade` during the build |
| Build | one boot on `vmbr0` with a cloud-init user-data snippet, no password and no SSH key; it powers off only when every tool is present; `cloud-init clean --logs --machine-id` before |
| Hardware | 1 core, **512 MB**, 3 GB disk (VirtIO SCSI), VirtIO network, serial console, guest agent, cloud-init drive (`ide2`) with `ciupgrade 0` |
| Expiry | none |

A clone takes its address and SSH key from cloud-init (`ipconfig0`, `sshkeys`, user `debian`), in
the NoCloud format. Its cloud-init (25.x) rejects Proxmox's config drive (`configdrive2`), whose
empty `vendor_data.json` is not valid JSON, and falls back to DHCP (found on day 17).

### Verified on day 16

A linked clone (VM 1099) on VLAN 30 at 10.29.30.24, with a throwaway SSH key generated on the
controller in memory (`/run`) and deleted afterwards. It was reached over SSH through the admin
tunnel with ADMIN_PATH open:

- cloud-init `done`, with no upgrade attempt;
- its own host name and machine ID;
- the five tools present;
- it pings its gateway, while the Internet (203.0.113.10:80) and DNS on the gateway get no answer;
- 464 MB of memory.

The first build of r001 had no `dig`: cloud-init dropped `dnsutils` from its install without an
error. Its clones also hung retrying an upgrade without Internet, because Proxmox's default user
data asks for one. That build was destroyed; this one names `bind9-dnsutils`, sets `ciupgrade 0`,
and checks the tools before powering off.

## `tpl-win11-ent-r001` (VM 9011)

| Item | Value |
|---|---|
| Edition | Windows 11 Enterprise **Evaluation** (`EnterpriseEval`; the registry's `ProductName` still says "Windows 10", as on every Windows 11) |
| Build | 10.0.26300.**9974** (26H2) |
| Released | 2026-11-29, plan day 15; template built 2026-11-29T17:17:55Z |
| Base | VM 9010 `tpl-win11-ent-base`, built 2026-11-29T15:14:55Z (1 h 15 min, not generalized) |
| Code | `packer/windows-client/` and `packer/windows-common/` from the day 15 pull request (closes #20): base built at branch commit `8e3ea97`, release at `7bedff2` |
| Media | `Win11_26H2_Enterprise_Eval_en-us.iso`, SHA-256 `bc3f24086ebadc94489066b5ad78089e2cf5c3491e90e790bb81a2b199c10e38` (build 26300.9457) |
| VirtIO | `virtio-win-0.1.285.iso` (see r001 of WS2022 below), `w11` drivers |
| From Windows Update | **KB5132061** (2026-11 security update, 26300.9974), KB5127694 (2026-10 .NET Framework), Windows Security platform KB5007651, MSRT KB890830, Defender intelligence; Windows Update kept this image current, so no catalog update |
| `Get-HotFix` | KB5121794, KB5127694, KB5132061, KB5132688 |
| cloudbase-init | 1.1.9, same MSI and checks as WS2022 r001 |
| Native LAPS | `Get-LapsADPassword` present |
| Activation | Activated online during the build and kept by sysprep (`SkipRearm`): a clone starts licensed with **90 days** left, counted from the base's build. **Rebuild before 2027-02-26**, or clones stop being licensed |
| Hardware | UEFI with Secure Boot, **vTPM 2.0**, `q35`, 2 cores, 4 GB, 64 GB VirtIO SCSI, VirtIO network, empty cloud-init drive (`ide0`); Windows 11's CPU check bypassed (the host's i5-4690 is not on its list) |
| Size | 14.6 GB written on `local-lvm` (the base: 17.8 GB) |

### Verified on day 15

A linked clone (VM 1099) on VLAN 10 with `ipconfig0` 10.29.10.21/24 and a `cipassword`, reached
from the controller through the admin tunnel with ADMIN_PATH open:

| Check | Result |
|---|---|
| Host name | `win11-r001-test`, set by `SetupComplete.cmd` after OOBE's own name (`DESKTOP-…`) |
| Static address and gateway | 10.29.10.21, gateway 10.29.10.1 |
| WinRM over HTTPS (5986) with the `cipassword` | connected as `win11-r001-test\administrator`, about two minutes after each boot (WinRM is a delayed-start service) |
| WinRM with the build password; over HTTP (5985) | rejected; dropped |
| License | `LicenseStatus` 1, 90 days left |
| TPM, Secure Boot, BitLocker, LAPS | ready, on, fully decrypted, present |
| Build rule and certificate, consumer features | gone, off |
| Time zone, system volume, IPv6 | UTC, extended to 62.9 GB, unbound |
| Cloud-init drive and `cipassword` deleted, then a power cycle | no CD-ROM left |

The first build of this release, without `SkipRearm` and with the host name in the specialize
pass, was also cloned twice. That build found two defects: clones came up unlicensed, with grace
time expired, and named `DESKTOP-…`. The same build's clone **without** `cipassword` accepted
neither the build password nor the test password. The password path did not change afterwards.
All test clones were destroyed.

## `tpl-ws2022-core-r001` (VM 9001)

| Item | Value |
|---|---|
| Edition | Windows Server 2022 Standard **Evaluation**, Server Core (`ServerStandardEval`, image index 1) |
| Build | 10.0.20348.**5870** |
| Released | 2026-11-29, plan day 14; template built 2026-11-29T06:25:54Z |
| Base | VM 9000 `tpl-ws2022-core-base`, built 2026-11-29T05:18:54Z (not generalized, never cloned by runs) |
| Code | `packer/windows-server/` from the day 14 pull request (closes #19): base built at branch commit `0690f25`, release at `e0fc47f` |
| Media | `SERVER_EVAL_x64FRE_en-us_ws2022.iso`, SHA-256 `3e4fa6d8507b554856fc9ca6079cc402df11a8b79344871669f0251535255325` (build 20348.587) |
| VirtIO | `virtio-win-0.1.285.iso`, SHA-256 `e14cf2b94492c3e925f0070ba7fdfedeb2048c91eea9c5a5afb30232a3976331` (drivers and guest agent 110.0.2) |
| Cumulative update | **KB5131090** (2026-11 security update), from Microsoft's catalog, `.msu` SHA-256 `e37d81101bf6a71faf0e5b630944aec2d87d11ae8af6c6048585e7b6de8b8536`, signed by Microsoft; it carries servicing stack 20348.5859 |
| From Windows Update | KB5128928 (2026-10 cumulative update for .NET Framework 3.5, 4.8 and 4.8.1), Defender platform KB4052623 (4.18.26100.4) and security intelligence |
| `Get-HotFix` | KB5127687, KB5131089, KB5131090 |
| cloudbase-init | 1.1.9, MSI SHA-256 `ffbf80515a7311ed00800276a6af7aab23b41d7acf13e79ce3d2d56844f638f7`, signed by Cloudbase Solutions Srl |
| Native LAPS | `Get-LapsADPassword` present (module `LAPS` 1.0.0.0) |
| Tools | Packer 1.11.2, `hashicorp/proxmox` 1.2.4, `rgl/windows-update` 0.18.6, xorriso 1.5.6 |
| Hardware | UEFI with Secure Boot (Microsoft 2023 keys), `q35`, 2 cores, 4 GB, 40 GB VirtIO SCSI, VirtIO network, empty cloud-init drive (`ide0`) |
| Size | 9.1 GB written on `local-lvm` (the base: 9.5 GB) |

Windows Update offered nothing newer than the 2023-11 update (KB5032198) to this image, which is
why the cumulative update comes from the catalog (see [windows-server/README.md](windows-server/README.md)).
The base was built while its definition still had an `Optimize-Volume -ReTrim` step. It failed as
"Not Supported", the build carried on, and the step was removed before this release.

### Verified on day 14

A linked clone (VM 1099) on VLAN 30 with `ipconfig0` 10.29.30.21/24 and a `cipassword`, reached
from the controller through the admin tunnel with ADMIN_PATH open:

| Check | Result |
|---|---|
| Host name from the cloud-config user data | `WS2022-R001-TES` (the VM name cut to 15 characters) |
| Static address and gateway | 10.29.30.21, gateway 10.29.30.1 |
| WinRM over HTTPS (5986) with the `cipassword` | connected as `ws2022-r001-tes\administrator` |
| WinRM with the build password | **rejected** |
| WinRM over HTTP (5985) | dropped by the Windows firewall (no HTTP rule enabled) |
| The build's WinRM firewall rule and certificate | gone |
| Time zone, system volume, IPv6 | UTC, extended to 39.7 GB, unbound |
| `Get-LapsADPassword` | present |
| Cloud-init drive detached and `cipassword` deleted, then a power cycle | no CD-ROM left in Windows, address kept |

A second clone (VM 1098) **without** `cipassword` booted with its address and host name, and
neither the build password nor the test password opened WinRM: the Administrator kept the random
password set in specialize (fail closed). Both clones were destroyed afterwards.
