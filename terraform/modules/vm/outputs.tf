output "role" {
  description = "Logical role of this VM."
  value       = var.role
}

output "tags" {
  description = "Effective ownership tags applied to the VM."
  value       = merge(var.tags, { run_id = var.run_id, managed_by = "adlab" })
}
