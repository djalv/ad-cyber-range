# The smallest real stack: one Linux probe (template 9021, tpl-probe-debian-r001) on VLAN 30.
# It proves the vm module end to end (plan day 17): plan, apply, tags, destroy with no leftovers.
# Runs are built by stacks/run/ from plan day 19; this one stays as the module's smoke test.

module "probe" {
  source = "../../modules/vm"

  run_id         = var.run_id
  role           = "probe"
  name           = var.name
  vm_id          = var.vm_id
  template_vm_id = 9021
  os_family      = "linux"
  cores          = 1
  memory_mb      = 512
  disk_gb        = 3
  vlan_id        = 30
  ipv4_address   = var.ipv4_address
  dns_domain     = "smoke.test"
  password       = var.password
}
