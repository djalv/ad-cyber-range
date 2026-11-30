output "run_id" {
  description = "The run this state belongs to."
  value       = var.run_id
}

output "dns_domain" {
  description = "The run's domain: every VM's search domain and the Active Directory forest's name."
  value       = var.dns_domain
}

output "vms" {
  description = "The run's VMs by host name: VM ID, role, OS family, node, address and MAC (the source of the Ansible inventory, `run.sh inventory`)."
  value = {
    for name, vm in module.vm : name => {
      vm_id     = vm.vm_id
      role      = vm.role
      os_family = var.vms[name].os_family
      node      = var.vms[name].node_name
      ip        = vm.ip
      mac       = vm.mac
    }
  }
}

output "bootstrap_passwords" {
  description = "Each VM's bootstrap password, for the configuration layer only; `terraform output -json` shows it, nothing else does."
  value       = { for name, p in random_password.bootstrap : name => p.result }
  sensitive   = true
}

output "dsrm_password" {
  description = "The run's Directory Services Restore Mode password, for the configuration layer only."
  value       = random_password.dsrm.result
  sensitive   = true
}
