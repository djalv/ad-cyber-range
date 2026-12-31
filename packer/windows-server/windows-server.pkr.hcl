# Windows Server 2022 Standard Core in two builds, run on the controller (see README.md):
#   base     the ISO, an unattended install and Windows Update -> template 9000, never generalized,
#            cloned only by the release build (slow; rebuilt when updates matter, plan day 14)
#   release  a clone of the base, cloudbase-init and sysprep -> template tpl-ws2022-core-rNNN
#            (fast; one immutable template per revision)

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
  common             = "${path.root}/../windows-common" # shared with windows-client
  cloudbase_init_dir = "C:/Program Files/Cloudbase Solutions/Cloudbase-Init"
}

source "proxmox-iso" "ws2022_core_base" {
  node                 = var.proxmox_node
  pool                 = var.proxmox_pool
  vm_id                = var.base_vm_id
  vm_name              = "tpl-ws2022-core-base"
  template_description = "Windows Server 2022 Standard Core, updated base, built by Packer on ${timestamp()}. Not generalized: only the release build clones it."
  # No tags: Proxmox checks tag permissions on /vms/<id> alone, where a VM being created has none
  # yet; the token's rights come from the pool.

  os       = "win11" # Proxmox's type for Windows 11, Server 2022 and 2025
  bios     = "ovmf"
  machine  = "q35"
  cpu_type = "x86-64-v2-AES"
  cores    = 2
  memory   = 4096
  efi_config {
    efi_storage_pool  = "local-lvm"
    efi_type          = "4m"
    pre_enrolled_keys = true # Secure Boot with Microsoft's keys
  }

  scsi_controller = "virtio-scsi-single"
  disks {
    type         = "scsi"
    storage_pool = "local-lvm"
    disk_size    = "40G"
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
  qemu_agent = true # Packer learns the VM's address from the guest agent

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
  # Generated on the controller (needs xorriso) and uploaded for the build only, to a storage where
  # the Packer token may delete what it uploads (it holds the build password).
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

  # The empty disk fails first, then the DVD asks to "press any key to boot from CD or DVD".
  boot         = "order=scsi0;sata0"
  boot_wait    = "2s"
  boot_command = ["<enter><wait><enter><wait><enter><wait><enter><wait><enter><wait><enter>"]

  communicator   = "winrm"
  winrm_username = "Administrator"
  winrm_password = var.build_password
  winrm_use_ssl  = true
  winrm_insecure = true # the listener's certificate is self-signed and exists only during the build
  winrm_timeout  = "60m"
  task_timeout   = "10m"
}

source "proxmox-clone" "ws2022_core" {
  node                 = var.proxmox_node
  pool                 = var.proxmox_pool
  clone_vm_id          = var.base_vm_id
  full_clone           = true # a release must not depend on the base it came from
  vm_id                = var.vm_id
  vm_name              = "tpl-ws2022-core-${var.image_revision}"
  template_description = "Windows Server 2022 Standard Core, ${var.image_revision}: updated, cloudbase-init ${var.cloudbase_init_version}, generalized. Built by Packer on ${timestamp()}; see packer/BUILDS.md."

  # The clone builder applies its own defaults (512 MB, one core, an LSI controller the image has
  # no driver for) to anything not set here, so the hardware is repeated in full.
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

  # Clones get their host name, address and Administrator password from a configdrive2 drive,
  # which cloudbase-init reads (Proxmox picks configdrive2 for Windows).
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
  sources = ["source.proxmox-iso.ws2022_core_base"]

  provisioner "powershell" {
    inline = [
      "powercfg.exe /hibernate off",
      "Set-TimeZone -Id 'UTC'",
      "Get-CimInstance Win32_OperatingSystem | Format-List Caption, Version, OSArchitecture",
      "Get-TimeZone | Format-List Id",
      "Get-Service QEMU-GA, WinRM | Format-Table -AutoSize Name, Status, StartType",
      # The build VM's exposure on the management network, recorded in the build log
      "Get-NetAdapterBinding -ComponentID ms_tcpip6 | Format-Table -AutoSize Name, ComponentID, Enabled",
      "Get-NetFirewallRule -DisplayGroup 'Windows Remote Management' | Format-Table -AutoSize DisplayName, Enabled",
      "Get-NetFirewallRule -DisplayName 'WinRM over HTTPS from the controller (Packer build)' | Get-NetFirewallAddressFilter | Format-List RemoteAddress",
    ]
  }

  # First the month's cumulative update from Microsoft's catalog (Windows Update offers this image
  # nothing newer than 2023-11); it is cumulative and carries its servicing stack. DISM's 3010 only
  # means a restart is needed.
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

  # Then what Windows Update offers on top: software only (no drivers: the VirtIO ones are pinned),
  # previews left out. The plugin reboots and searches again until nothing is left.
  provisioner "windows-update" {
    search_criteria = "IsInstalled=0 and Type='Software'"
    filters = [
      "exclude:$_.Title -like '*Preview*'",
      "include:$true",
    ]
    update_limit = 25
  }

  provisioner "powershell" {
    inline = [
      "$ProgressPreference = 'SilentlyContinue'",
      # Superseded components out of the image; the updates can no longer be uninstalled.
      "Dism.exe /Online /Cleanup-Image /StartComponentCleanup /ResetBase /Quiet",
      "Get-HotFix | Sort-Object InstalledOn | Format-Table -AutoSize HotFixID, Description, InstalledOn",
      "(Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion') | Format-List CurrentBuild, UBR, DisplayVersion",
    ]
  }
}

build {
  name    = "release"
  sources = ["source.proxmox-clone.ws2022_core"]

  provisioner "powershell" {
    script = "${local.common}/scripts/install-cloudbase-init.ps1"
    environment_vars = [
      "CLOUDBASE_INIT_URL=${var.cloudbase_init_url}",
      "CLOUDBASE_INIT_SHA256=${var.cloudbase_init_sha256}",
    ]
  }

  # cloudbase-init's configuration (shared) and the answer file sysprep runs with (Server's own)
  provisioner "file" {
    source      = "${local.common}/cloudbase-init/"
    destination = "${local.cloudbase_init_dir}/conf/"
  }
  provisioner "file" {
    source      = "${path.root}/sysprep/Unattend.xml"
    destination = "${local.cloudbase_init_dir}/conf/Unattend.xml"
  }

  # What the release contains, for packer/BUILDS.md
  provisioner "powershell" {
    inline = [
      "(Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion') | Format-List ProductName, EditionID, InstallationType, CurrentBuild, UBR",
      "Get-HotFix | Sort-Object InstalledOn | Format-Table -AutoSize HotFixID, Description, InstalledOn",
      "Get-Command Get-LapsADPassword | Format-Table -AutoSize Name, Source, Version",
      "Get-ItemProperty 'HKLM:/SOFTWARE/Microsoft/Windows/CurrentVersion/Uninstall/*' | Where-Object DisplayName -Match 'Cloudbase|QEMU|Virtio' | Format-Table -AutoSize DisplayName, DisplayVersion",
      "Get-Service cloudbase-init | Format-Table -AutoSize Name, Status, StartType",
    ]
  }

  # Stops the release if a password, a key or a credential would stay in it
  provisioner "powershell" {
    script = "${local.common}/scripts/check-secrets.ps1"
  }

  provisioner "powershell" {
    script = "${local.common}/scripts/sysprep.ps1"
  }
}
