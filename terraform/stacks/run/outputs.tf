output "run_id" {
  description = "The run this state belongs to."
  value       = var.run_id
}

output "vms" {
  description = "The run's VMs by host name: VM ID, role, node, address and MAC (the configuration layer's inventory, plan day 20)."
  value = {
    for name, vm in module.vm : name => {
      vm_id = vm.vm_id
      role  = vm.role
      node  = var.vms[name].node_name
      ip    = vm.ip
      mac   = vm.mac
    }
  }
}

output "bootstrap_passwords" {
  description = "Each VM's bootstrap password, for the configuration layer only; `terraform output -json` shows it, nothing else does."
  value       = { for name, p in random_password.bootstrap : name => p.result }
  sensitive   = true
}
