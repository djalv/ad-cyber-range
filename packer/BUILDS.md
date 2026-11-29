# Image builds

One entry per released template, newest first. A release is immutable: a new build gets a new
revision and a new VM ID. No secret goes here.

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
