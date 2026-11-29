output "vm_id" {
  description = "Proxmox VM ID."
  value       = proxmox_virtual_environment_vm.this.vm_id
}

output "name" {
  description = "VM name, which is also its host name."
  value       = proxmox_virtual_environment_vm.this.name
}

output "ip" {
  description = "Static IPv4 address given through cloud-init, without the prefix length."
  value       = split("/", var.ipv4_address)[0]
}

output "mac" {
  description = "MAC address of the lab NIC."
  value       = proxmox_virtual_environment_vm.this.network_device[0].mac_address
}

output "role" {
  description = "Logical role of this VM."
  value       = var.role
}

output "tags" {
  description = "Tags on the VM: adlab, run-<id>, role-<role>."
  value       = proxmox_virtual_environment_vm.this.tags
}
