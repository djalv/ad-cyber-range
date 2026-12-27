# The permanent OPNsense gateway (ADR-0007, ADR-0023): one VM, made once, from the official image.
# How to use it: networking/opnsense/README.md, "A new gateway from the image".

resource "proxmox_virtual_environment_vm" "gateway" {
  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = "opnsense"
  description = "AD Cyber Range: the containment gateway. Never rebuilt by a run."
  # No run-<id> tag and no pool: a run's cleanup looks for both.
  tags = ["adlab", "infra"]

  on_boot = true
  startup {
    order = 1
  }
  # The operator starts it for the first boot, with first_boot.py on the serial console.
  started = var.is_configured

  machine       = "q35"
  bios          = "seabios"
  scsi_hardware = "virtio-scsi-single"
  boot_order    = ["scsi0"]
  operating_system {
    type = "other"
  }

  cpu {
    cores = 2
  }
  memory {
    dedicated = 1536
  }

  disk {
    interface    = "scsi0"
    datastore_id = "local-lvm"
    import_from  = var.image
    size         = 16
    discard      = "on"
    iothread     = true
  }

  # It holds the gateway's private keys.
  cdrom {
    interface = "ide2"
    file_id   = var.is_configured ? "none" : var.configuration_cd
  }

  # FreeBSD numbers the cards in this order. Unplugged until the gateway has its own configuration:
  # the image's has a DHCP server on 192.168.1.1, which took over the home network on plan day 8.
  network_device {
    bridge       = "vmbr0"
    mac_address  = var.wan_mac
    disconnected = !var.is_configured
  }
  network_device {
    bridge       = "vmbr1"
    mac_address  = var.lab_mac
    disconnected = !var.is_configured
  }

  serial_device {}

  lifecycle {
    prevent_destroy = true
  }
}
