# Reference stub (M0). Run networks map to Proxmox bridges/VLANs or AWS VPC/subnets.
# Invariants enforced in M1:
#   - default policy is deny; only scoped CIDRs/services are permitted;
#   - no route from run networks to management, other runs, or the Internet;
#   - the external firewall (OPNsense) is the last barrier and is not a target.

variable "run_id" {
  type = string
}

variable "segments" {
  description = "Logical lab segments to create (e.g. LAB-CLIENT, LAB-SERVER, LAB-IDENTITY)."
  type        = map(string) # name => CIDR (illustrative; real addressing comes from inventory)
  default = {
    LAB-CLIENT   = "172.29.10.0/24"
    LAB-SERVER   = "172.29.20.0/24"
    LAB-IDENTITY = "172.29.30.0/24"
    LAB-DMZ      = "172.29.40.0/24"
    LAB-TELEMETRY = "172.29.50.0/24"
  }
}

output "segments" {
  value = var.segments
}
