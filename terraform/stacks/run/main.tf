# One run: every VM of its definition, through the vm module, with its own state (run.sh).

# A bootstrap password per VM, for the account cloud-init sets (the local Administrator on
# Windows). Unique, so one dumped hash opens no other machine; never shown; kept only in the run's
# state, which is already sensitive. `adlab deploy` replaces them right after the first boot, with
# passwords that never travel through cloud-init (ADR-0026).
resource "random_password" "bootstrap" {
  for_each = var.vms

  length      = 24
  min_lower   = 2
  min_upper   = 2
  min_numeric = 2
  min_special = 2
  # No quote, backslash, dollar, ampersand or space: the value travels through the Proxmox API,
  # cloud-init and PowerShell.
  override_special = "!#%*+-=?@^_"
}

# The run's Directory Services Restore Mode password, for its domain controllers (plan day 21).
# Same rules and same home as the bootstrap passwords: generated here, kept only in the state.
resource "random_password" "dsrm" {
  length           = 24
  min_lower        = 2
  min_upper        = 2
  min_numeric      = 2
  min_special      = 2
  override_special = "!#%*+-=?@^_"
}

module "vm" {
  source   = "../../modules/vm"
  for_each = var.vms

  run_id         = var.run_id
  role           = each.value.role
  name           = each.key
  vm_id          = each.value.vm_id
  template_vm_id = each.value.template_vm_id
  os_family      = each.value.os_family
  node_name      = each.value.node_name
  cores          = each.value.cores
  memory_mb      = each.value.memory_mb
  disk_gb        = each.value.disk_gb
  vlan_id        = each.value.vlan_id
  ipv4_address   = each.value.ipv4_address
  dns_servers    = var.dns_servers
  dns_domain     = var.dns_domain
  password       = random_password.bootstrap[each.key].result

  ssh_public_keys = each.value.os_family == "linux" ? var.ssh_public_keys : []
}
