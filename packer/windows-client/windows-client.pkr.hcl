# Windows 11 Enterprise (evaluation), the lab's workstation, in two builds like windows-server
# (plan day 15), run on the controller (see README.md):
#   base     the ISO, an unattended install and Windows Update -> template 9010, never generalized,
#            cloned only by the release build
#   release  a clone of the base, cloudbase-init and sysprep -> template tpl-win11-ent-rNNN
# The scripts and cloudbase-init's configuration are shared with windows-server (../windows-common).

packer {
  required_version = ">= 1.11.2"
  required_plugins {
    proxmox = {
      source  = "github.com/hashicorp/proxmox"
      version = "= 1.2.4"
    }
    windows-update = {
      source  = "github.com/rgl/windows-update"
      version = "= 0.18.6"
    }
  }
}

locals {
  common             = "${path.root}/../windows-common"
  cloudbase_init_dir = "C:/Program Files/Cloudbase Solutions/Cloudbase-Init"
}

source "proxmox-iso" "win11_ent_base" {
  node                 = var.proxmox_node
  pool                 = var.proxmox_pool
  vm_id                = var.base_vm_id
  vm_name              = "tpl-win11-ent-base"
  template_description = "Windows 11 Enterprise (evaluation), updated base, built by Packer on ${timestamp()}. Not generalized: only the release build clones it."
  # No tags: Proxmox checks tag permissions on /vms/<id> alone (see windows-server).

  os       = "win11"
  bios     = "ovmf"
  machine  = "q35"
  cpu_type = "x86-64-v2-AES"
  cores    = 2
  memory   = 4096 # Windows 11's minimum; below it the system is unstable
  efi_config {
    efi_storage_pool  = "local-lvm"
    efi_type          = "4m"
    pre_enrolled_keys = true # Secure Boot with Microsoft's keys
  }
  tpm_config {
    tpm_storage_pool = "local-lvm"
    tpm_version      = "v2.0"
  }

  scsi_controller = "virtio-scsi-single"
  disks {
    type         = "scsi"
    storage_pool = "local-lvm"
    disk_size    = "64G" # Windows 11's minimum; thin, so only what is written counts
    format       = "raw"
    io_thread    = true
    discard      = true
    ssd          = true
  }
  network_adapters {
    model    = "virtio"
    bridge   = var.build_bridge
    firewall = false
  }
  qemu_agent = true

  boot_iso {
    type     = "sata"
    index    = "0"
    iso_file = var.windows_iso
    unmount  = true
  }
  additional_iso_files {
    type     = "sata"
    index    = "1"
    iso_file = var.virtio_iso
    unmount  = true
  }
  additional_iso_files {
    type             = "sata"
    index            = "2"
    iso_storage_pool = "adlab-build"
    unmount          = true
    cd_label         = "UNATTEND"
    cd_content = {
      "autounattend.xml" = templatefile("${path.root}/autounattend.pkrtpl.xml", {
        image_name = var.image_name
        # Escaped for XML: & and < would break the file.
        password = replace(replace(replace(var.build_password, "&", "&amp;"), "<", "&lt;"), ">", "&gt;")
      })
      "setup-winrm.ps1" = templatefile("${local.common}/setup-winrm.pkrtpl.ps1", {
        allowed_from = var.winrm_allowed_from
      })
    }
  }

  boot         = "order=scsi0;sata0"
  boot_wait    = "2s"
  boot_command = ["<enter><wait><enter><wait><enter><wait><enter><wait><enter><wait><enter>"]

  communicator   = "winrm"
  winrm_username = "Administrator"
  winrm_password = var.build_password
  winrm_use_ssl  = true
  winrm_insecure = true
  winrm_timeout  = "60m"
  task_timeout   = "10m"
}

source "proxmox-clone" "win11_ent" {
  node                 = var.proxmox_node
  pool                 = var.proxmox_pool
  clone_vm_id          = var.base_vm_id
  full_clone           = true
  vm_id                = var.vm_id
  vm_name              = "tpl-win11-ent-${var.image_revision}"
  template_description = "Windows 11 Enterprise (evaluation), ${var.image_revision}: updated, cloudbase-init ${var.cloudbase_init_version}, generalized. Built by Packer on ${timestamp()}; see packer/BUILDS.md."

  # The clone builder applies its own defaults to anything not set here (see windows-server).
  os              = "win11"
  bios            = "ovmf"
  machine         = "q35"
  cpu_type        = "x86-64-v2-AES"
  cores           = 2
  memory          = 4096
  scsi_controller = "virtio-scsi-single"
  network_adapters {
    model    = "virtio"
    bridge   = var.build_bridge
    firewall = false
  }
  qemu_agent = true

  cloud_init              = true
  cloud_init_storage_pool = "local-lvm"
  cloud_init_disk_type    = "ide"

  communicator   = "winrm"
  winrm_username = "Administrator"
  winrm_password = var.build_password
  winrm_use_ssl  = true
  winrm_insecure = true
  winrm_timeout  = "30m"
  task_timeout   = "10m"
}

build {
  name    = "base"
  sources = ["source.proxmox-iso.win11_ent_base"]

  provisioner "powershell" {
    inline = [
      "powercfg.exe /hibernate off",
      "Get-CimInstance Win32_OperatingSystem | Format-List Caption, Version, OSArchitecture",
      "Get-Tpm | Format-List TpmPresent, TpmReady",
      "Confirm-SecureBootUEFI",
      "Get-BitLockerVolume -MountPoint C: | Format-List VolumeStatus, ProtectionStatus",
      "Get-Service QEMU-GA, WinRM | Format-Table -AutoSize Name, Status, StartType",
      "Get-NetAdapterBinding -ComponentID ms_tcpip6 | Format-Table -AutoSize Name, ComponentID, Enabled",
      "Get-NetFirewallRule -DisplayGroup 'Windows Remote Management' | Format-Table -AutoSize DisplayName, Enabled",
    ]
  }

  # Only when the catalog variables are set (the script does nothing otherwise).
  provisioner "powershell" {
    script = "${local.common}/scripts/install-update.ps1"
    environment_vars = [
      "WINDOWS_CU_KB=${var.windows_cu_kb}",
      "WINDOWS_CU_URL=${var.windows_cu_url}",
      "WINDOWS_CU_SHA256=${var.windows_cu_sha256}",
    ]
    valid_exit_codes = [0, 3010]
  }
  provisioner "windows-restart" {
    restart_timeout = "60m"
  }

  # Software only, no previews, and never a feature update: the release stays on 26H2.
  provisioner "windows-update" {
    search_criteria = "IsInstalled=0 and Type='Software'"
    filters = [
      "exclude:$_.Title -like '*Preview*'",
      "exclude:$_.Title -like '*Feature update*'",
      "include:$true",
    ]
    update_limit = 25
  }

  provisioner "powershell" {
    inline = [
      "$ProgressPreference = 'SilentlyContinue'",
      "Dism.exe /Online /Cleanup-Image /StartComponentCleanup /ResetBase /Quiet",
      "Get-HotFix | Sort-Object InstalledOn | Format-Table -AutoSize HotFixID, Description, InstalledOn",
      "(Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion') | Format-List CurrentBuild, UBR, DisplayVersion",
    ]
  }
}

build {
  name    = "release"
  sources = ["source.proxmox-clone.win11_ent"]

  provisioner "powershell" {
    script = "${local.common}/scripts/install-cloudbase-init.ps1"
    environment_vars = [
      "CLOUDBASE_INIT_URL=${var.cloudbase_init_url}",
      "CLOUDBASE_INIT_SHA256=${var.cloudbase_init_sha256}",
    ]
  }

  provisioner "file" {
    source      = "${local.common}/cloudbase-init/"
    destination = "${local.cloudbase_init_dir}/conf/"
  }
  # Windows 11's own: the answer file, a specialize stage without the host name, and the host name
  # set from SetupComplete.cmd, after OOBE has renamed the computer.
  provisioner "file" {
    source      = "${path.root}/sysprep/Unattend.xml"
    destination = "${local.cloudbase_init_dir}/conf/Unattend.xml"
  }
  provisioner "file" {
    source      = "${path.root}/cloudbase-init/"
    destination = "${local.cloudbase_init_dir}/conf/"
  }
  provisioner "powershell" {
    inline = ["New-Item -ItemType Directory -Path C:/Windows/Setup/Scripts -Force | Out-Null"]
  }
  provisioner "file" {
    source      = "${path.root}/SetupComplete.cmd"
    destination = "C:/Windows/Setup/Scripts/SetupComplete.cmd"
  }

  # What the release contains, for packer/BUILDS.md
  provisioner "powershell" {
    inline = [
      "(Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion') | Format-List ProductName, EditionID, DisplayVersion, CurrentBuild, UBR",
      "Get-HotFix | Sort-Object InstalledOn | Format-Table -AutoSize HotFixID, Description, InstalledOn",
      "Get-Command Get-LapsADPassword | Format-Table -AutoSize Name, Source, Version",
      "Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows/CurrentVersion/Uninstall/*' | Where-Object DisplayName -Match 'Cloudbase|QEMU|Virtio' | Format-Table -AutoSize DisplayName, DisplayVersion",
      "Get-BitLockerVolume -MountPoint C: | Format-List VolumeStatus, ProtectionStatus",
      "Get-CimInstance SoftwareLicensingProduct -Filter 'PartialProductKey IS NOT NULL' | Format-List Name, LicenseStatus, GracePeriodRemaining",
    ]
  }

  provisioner "powershell" {
    script = "${path.root}/scripts/remove-user-appx.ps1"
  }

  # Stops the release if a password, a key or a credential would stay in it
  provisioner "powershell" {
    script = "${local.common}/scripts/check-secrets.ps1"
  }

  provisioner "powershell" {
    script = "${local.common}/scripts/sysprep.ps1"
  }
}
