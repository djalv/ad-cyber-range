# Windows Server 2022 Standard Core, unattended (plan day 13). Updates, cloudbase-init and sysprep
# come on day 14. Run on the controller; see README.md.

packer {
  required_version = ">= 1.11.2"
  required_plugins {
    proxmox = {
      source  = "github.com/hashicorp/proxmox"
      version = "= 1.2.4"
    }
  }
}

source "proxmox-iso" "ws2022_core" {
  node                 = var.proxmox_node
  pool                 = var.proxmox_pool
  vm_id                = var.vm_id
  vm_name              = "tpl-ws2022-core-${var.image_revision}"
  template_description = "Windows Server 2022 Standard Core, ${var.image_revision}, built by Packer on ${timestamp()}. Not generalized: do not clone before sysprep (plan day 14)."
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
      "setup-winrm.ps1" = templatefile("${path.root}/setup-winrm.pkrtpl.ps1", {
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

build {
  sources = ["source.proxmox-iso.ws2022_core"]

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
}
