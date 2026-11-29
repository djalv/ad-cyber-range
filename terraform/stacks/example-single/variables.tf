variable "run_id" {
  description = "Run identifier, tagged run-<id> on the VM."
  type        = string
}

variable "name" {
  description = "VM and host name."
  type        = string
  default     = "probe-01"
}

variable "vm_id" {
  description = "Proxmox VM ID of the probe (1000-8999)."
  type        = number
}

variable "ipv4_address" {
  description = "Probe address on VLAN 30, in CIDR notation."
  type        = string
}

variable "password" {
  description = "Password of the probe's debian user. Set it through TF_VAR_password, never in a file."
  type        = string
  default     = null
  sensitive   = true
}
