# Windows 11 Enterprise (evaluation): the workstation

The lab's workstation image (plan day 15). The pipeline is the
[Windows Server one](../windows-server/README.md), with the same two builds and the same shared
files (`../windows-common/`):

| Build | From | Does | Template |
|---|---|---|---|
| `base` | `Win11_26H2_Enterprise_Eval_en-us.iso` (build 26300.9457) | unattended install, Windows Update, component cleanup | 9010 `tpl-win11-ent-base`: **not generalized**, cloned only by `release` |
| `release` | a full clone of 9010 | cloudbase-init, sysprep | `tpl-win11-ent-rNNN` at 9010 + NNN (`r001` = 9011) |

`adlab install` builds and records it ([guide](../../docs/guides/command-line.md#build-the-images)). By hand, run it
from `packer/windows-client` exactly like the server builds (`-only='base.*'`, then `-only='release.*'`,
then `scripts/template-nic-to-lab.sh <vm_id>` as root on `pve01`). The reference installation's releases are in
[`../BUILDS.md`](../BUILDS.md).

## What differs from Windows Server

| Item | Windows 11 | Why |
|---|---|---|
| Firmware | UEFI with Secure Boot **and a TPM 2.0** (`tpm_config`, state on `local-lvm`) | Windows 11's requirements |
| Memory and disk | 4 GB, **64 GB** (thin) | Windows 11's minimums; below 4 GB it is unstable |
| CPU check | `BypassCPUCheck` under `HKLM\SYSTEM\Setup\LabConfig`, set in WinPE | The host's i5-4690 (4th generation) is not on Windows 11's CPU list; every other requirement is met for real |
| Account | the built-in **Administrator**, a local account (no Microsoft account, no user created) | The same automation as the server, and no `LocalAccountTokenFilterPolicy`, which another local account would need for remote administration (it relaxes remote UAC for every local account) |
| WinRM | started by the first-logon script; a delayed-start service, up about two minutes after each boot | Windows client leaves the service stopped; wait for it before the first connection |
| Device encryption | off (`PreventDeviceEncryption`), in the install and in every clone | BitLocker would start by itself with the TPM |
| Consumer features, Store updates | off by policy in the specialize pass, before any network | Store updates leave per-user app versions, and sysprep fails on those |
| Before sysprep | `scripts/remove-user-appx.ps1` removes packages installed for a user but not provisioned | Sysprep's best-known failure on Windows client |
| Clones | `specialize.ps1` re-enables the Administrator before locking it | Sysprep's generalize disables the built-in Administrator on Windows client |
| Windows Update | software only, no previews, **no feature update** | The release stays on 26H2 |
| Host name | set from `SetupComplete.cmd` (cloudbase-init with `cloudbase-init-hostname.conf`), then a restart; Windows 11's own `cloudbase-init/cloudbase-init-unattend.conf` sets only the password | OOBE names a client `DESKTOP-…` after the specialize pass, overwriting a name set there |
| Activation | `SkipRearm` in the answer file | See below |

## Activation

The lab has no Internet. A rearmed Windows 11 evaluation clone has **no grace period**
(`LicenseStatus` 5, "0xC004F009, grace time expired"), unlike WS2022's 10 days. So the answer file
keeps the activation the build got online (`SkipRearm`). Every clone then starts licensed, with the
time left on the base's 90-day evaluation. Build the next revision before it runs out:
`adlab images list` shows the date, and `adlab doctor` warns 21 days before.

## Plan B

If Windows 11 stalls on time or RAM, the workstation becomes Windows Server 2022 with the Desktop
Experience (3 GB), recorded in an ADR (the plan's budget already counts it). Not needed so far.
