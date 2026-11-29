# One lab VM on Proxmox: a linked clone of an approved template, in the `adlab` pool, on the lab
# bridge, set up by cloud-init: a config drive (configdrive2) for cloudbase-init on Windows,
# NoCloud on Linux.
#
# Design constraints enforced here:
#   - every VM carries the tags adlab, run-<id> and role-<role>; cleanup reconciles by them, never
#     by a name prefix (ADR-0012);
#   - the only NIC is on vmbr1, in one lab VLAN; the address must sit in that VLAN's /24, and the
#     default route goes only to the segment's OPNsense interface, .1 (ADR-0020). Containment is
#     OPNsense's job (ADR-0007); the module only keeps a VM from being wired anywhere else;
#   - images are referenced by an immutable template VM ID, never rebuilt on apply;
#   - nothing here needs SSH to the host: the API token is the only credential.

locals {
  segment_cidr = "10.29.${var.vlan_id}.0/24"
  gateway      = cidrhost(local.segment_cidr, 1)
  ip           = split("/", var.ipv4_address)[0]
  # Never empty: with neither a name server nor a search domain, Proxmox hands the VM the host's
  # own resolvers, which are on the management network.
  dns_servers = coalesce(var.dns_servers, [local.gateway])
  # Proxmox stores tags sorted; sorting them here keeps plans free of spurious diffs.
  tags = sort(["adlab", "run-${var.run_id}", "role-${var.role}"])
  # cloudbase-init reads only the config drive. cloud-init 25 (Debian 13) rejects Proxmox's config
  # drive, whose vendor_data.json is empty, and falls back to DHCP; NoCloud works.
  cloud_init_type = var.os_family == "windows" ? "configdrive2" : "nocloud"
}

resource "proxmox_virtual_environment_vm" "this" {
  node_name   = var.node_name
  vm_id       = var.vm_id
  name        = var.name
  description = "AD Cyber Range run ${var.run_id}, role ${var.role}, linked clone of template ${var.template_vm_id}. Managed by Terraform."
  pool_id     = var.pool_id
  tags        = local.tags

  clone {
    vm_id = var.template_vm_id
    full  = false # linked: the clone's disk is a thin snapshot of the template's
  }

  # A run starts when the engine starts it, not when the host boots.
  on_boot = false
  # Lab VMs are disposable: destroy stops them at once instead of waiting for a guest shutdown.
  stop_on_destroy = true

  cpu {
    cores   = var.cores
    sockets = 1
    type    = "x86-64-v2-AES" # the templates' own type
  }

  memory {
    dedicated = var.memory_mb
    floating  = 0 # no ballooning: the RAM budget counts what each VM gets
  }

  # The template's system disk, grown to disk_gb when that is larger. Every attribute where the
  # templates differ from the provider's defaults is set, or the provider would reset it.
  disk {
    interface    = "scsi0"
    datastore_id = var.datastore_id
    size         = var.disk_gb
    discard      = "on"
    ssd          = true
    iothread     = true
    replicate    = false
  }

  network_device {
    bridge   = "vmbr1" # the lab trunk behind OPNsense; never vmbr0, the management network
    vlan_id  = var.vlan_id
    model    = "virtio"
    firewall = false # filtering happens on OPNsense
  }

  # Every template runs the QEMU guest agent; apply waits until it reports an address.
  agent {
    enabled = true
  }

  initialization {
    type         = local.cloud_init_type
    datastore_id = var.datastore_id
    # No interface: the provider reuses the template's cloud-init drive (ide0 on the Windows
    # templates, ide2 on the probe).

    ip_config {
      ipv4 {
        address = var.ipv4_address
        gateway = local.gateway
      }
    }

    dns {
      servers = local.dns_servers
      domain  = var.dns_domain
    }

    dynamic "user_account" {
      # Whether a password is set is not secret; the password itself stays sensitive.
      for_each = nonsensitive(var.password != null) || length(var.ssh_public_keys) > 0 ? [1] : []
      content {
        username = var.username
        password = var.password
        keys     = var.ssh_public_keys
      }
    }
  }
}

# The provider only warns when the guest agent never reports a routable address, and apply still
# succeeds; this names the failure. A check, not a postcondition: it warns and never blocks a
# later plan or a destroy, whatever happens inside the VM.
check "guest_has_its_address" {
  assert {
    condition = (
      length(flatten(proxmox_virtual_environment_vm.this.ipv4_addresses)) == 0 ||
      contains(flatten(proxmox_virtual_environment_vm.this.ipv4_addresses), local.ip)
    )
    error_message = "The guest agent of VM ${var.vm_id} reports addresses, but not ${local.ip}: cloud-init did not apply the network configuration."
  }
}
