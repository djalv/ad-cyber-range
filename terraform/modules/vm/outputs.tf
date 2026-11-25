output "planned_name" {
  description = "Name this VM would receive (stub until the M1 resource exists)."
  value       = local.name
}

output "role" {
  description = "Logical role of this VM."
  value       = var.role
}

output "tags" {
  description = "Effective ownership tags applied to the VM."
  value       = local.tags
}
