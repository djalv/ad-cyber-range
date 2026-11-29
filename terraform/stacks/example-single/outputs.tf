output "probe" {
  description = "The probe: VM ID, name, address, MAC, role and tags."
  value = {
    vm_id = module.probe.vm_id
    name  = module.probe.name
    ip    = module.probe.ip
    mac   = module.probe.mac
    role  = module.probe.role
    tags  = module.probe.tags
  }
}
