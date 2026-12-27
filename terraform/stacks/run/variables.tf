# A run's definition, read from <run dir>/run.auto.tfvars.json (examples/ has a hand-written one).
# `adlab plan SCENARIO --out DIR` compiles it from the scenario's manifest and family.yaml.

variable "run_id" {
  description = "Run identifier: the run-<id> tag on every VM and the name of the run's directory."
  type        = string
}

variable "dns_domain" {
  description = "The run's domain under the reserved .test TLD, derived from the scenario's seed (adlab.engine.naming): every VM's search domain and the AD forest's name."
  type        = string
}

variable "dns_servers" {
  description = "Name servers for every VM (the run's domain controller); null means each segment's gateway."
  type        = list(string)
  default     = null
}

variable "ssh_public_keys" {
  description = "SSH public keys for the Linux VMs' own account: the containment probes' (gate G2). Windows ignores them."
  type        = list(string)
  default     = []
}

variable "vms" {
  description = "The run's VMs, keyed by host name. See the vm module for each attribute's rules."
  type = map(object({
    role           = string
    vm_id          = number
    template_vm_id = number
    os_family      = string
    vlan_id        = number
    ipv4_address   = string
    cores          = optional(number, 2)
    memory_mb      = number
    disk_gb        = number
    node_name      = optional(string, "pve01")
  }))

  validation {
    # The largest family in the catalog has five VMs (docs/catalog.md).
    condition     = length(var.vms) >= 1 && length(var.vms) <= 5
    error_message = "A run has 1 to 5 VMs."
  }

  validation {
    condition     = length(distinct([for v in values(var.vms) : v.vm_id])) == length(var.vms)
    error_message = "Every VM needs its own vm_id."
  }

  validation {
    condition     = length(distinct([for v in values(var.vms) : split("/", v.ipv4_address)[0]])) == length(var.vms)
    error_message = "Every VM needs its own address."
  }
}
