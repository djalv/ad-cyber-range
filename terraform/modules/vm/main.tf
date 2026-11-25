# Reference stub (M0). The real resource is created by the Proxmox adapter in M1 using the
# bpg/proxmox provider (proxmox_virtual_environment_vm) or the AWS adapter (aws_instance).
#
# Design constraints enforced here in M1:
#   - every resource is tagged with var.run_id for safe, ownership-based cleanup (ADR-0012);
#   - vulnerable VMs receive NO public IP and NO default route (containment is a gate);
#   - images are referenced by immutable template_id, never rebuilt silently on apply.

locals {
  name = "${var.run_id}-${var.role}"
  # Ownership tags always win over caller-supplied ones: cleanup reconciles by these keys.
  tags = merge(var.tags, { run_id = var.run_id, managed_by = "adlab" })
}
