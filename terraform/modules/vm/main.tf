# Reference stub (M0). The real resource is created by the Proxmox adapter in M1 using the
# bpg/proxmox provider (proxmox_virtual_environment_vm) or the AWS adapter (aws_instance).
#
# Design constraints enforced here in M1:
#   - every resource is tagged with var.run_id for safe, ownership-based cleanup;
#   - vulnerable VMs receive NO public IP and NO default route (containment is a gate);
#   - images are referenced by immutable template_id, never rebuilt silently on apply.

locals {
  name = "${var.tags["run_id"]}-${var.role}"
  tags = merge(var.tags, { run_id = var.run_id, managed_by = "adlab" })
}

output "planned_name" {
  description = "Name this VM would receive (stub)."
  value       = local.name
}
