# One lab VM. The engine fills these from a compiled run manifest (plan day 19); scenario
# definitions name roles and segments, never VM IDs.

variable "run_id" {
  description = "Unique run identifier; becomes the run-<id> tag that cleanup reconciles by."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,62}$", var.run_id))
    error_message = "run_id: 3 to 63 lowercase letters, digits and hyphens, starting with a letter or digit."
  }
}

variable "role" {
  description = "Logical role (e.g. dc, member, sql, iis, workstation, probe); becomes the role-<role> tag."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9_]{0,30}$", var.role))
    error_message = "role: up to 31 lowercase letters, digits and underscores, starting with a letter."
  }
}

variable "name" {
  description = "VM name, which cloud-init and cloudbase-init make the host name."
  type        = string

  validation {
    # 15 characters: the NetBIOS limit, which Windows enforces by cutting the name.
    condition     = can(regex("^[a-z][a-z0-9-]{0,13}[a-z0-9]$", var.name))
    error_message = "name: 2 to 15 lowercase letters, digits and hyphens, starting with a letter."
  }
}

variable "vm_id" {
  description = "Proxmox VM ID. Scenario VMs use 1000-8999 (docs/network-plan.md)."
  type        = number

  validation {
    condition     = var.vm_id >= 1000 && var.vm_id <= 8999 && floor(var.vm_id) == var.vm_id
    error_message = "vm_id must be an integer in 1000-8999: lower IDs are infrastructure, 9000-9099 templates."
  }
}

variable "template_vm_id" {
  description = "VM ID of an approved release template (packer/BUILDS.md), e.g. 9001 tpl-ws2022-core-r001."
  type        = number

  validation {
    # 9000 + 10k is a family's updated base, which runs never clone.
    condition     = var.template_vm_id > 9000 && var.template_vm_id <= 9099 && var.template_vm_id % 10 != 0
    error_message = "template_vm_id must be a release template in 9001-9099, never a family's base (9000, 9010, ...)."
  }
}

variable "os_family" {
  description = "The template's OS family: windows (cloudbase-init, config drive) or linux (cloud-init, NoCloud)."
  type        = string

  validation {
    condition     = contains(["windows", "linux"], var.os_family)
    error_message = "os_family must be windows or linux."
  }
}

variable "node_name" {
  description = "Proxmox node that holds the template and the VM."
  type        = string
  default     = "pve01"
}

variable "pool_id" {
  description = "Resource pool; the Terraform token's rights come only from it."
  type        = string
  default     = "adlab"
}

variable "datastore_id" {
  description = "LVM-thin datastore for the disk and the cloud-init drive (the template's own, for a linked clone)."
  type        = string
  default     = "local-lvm"
}

variable "cores" {
  description = "vCPU cores (one socket)."
  type        = number
  default     = 2

  validation {
    condition     = var.cores >= 1 && var.cores <= 4 && floor(var.cores) == var.cores
    error_message = "cores: an integer from 1 to 4 (the host has 4)."
  }
}

variable "memory_mb" {
  description = "Dedicated RAM in MiB, with no ballooning."
  type        = number
  default     = 4096

  validation {
    condition     = var.memory_mb >= 512 && var.memory_mb % 256 == 0
    error_message = "memory_mb: at least 512, in steps of 256."
  }
}

variable "disk_gb" {
  description = "System disk size in GiB: at least the template's (3 probe, 40 WS2022, 64 Windows 11); a disk can only grow."
  type        = number

  validation {
    condition     = var.disk_gb >= 1 && floor(var.disk_gb) == var.disk_gb
    error_message = "disk_gb must be a positive integer."
  }
}

variable "vlan_id" {
  description = "Lab VLAN of the segment (ADR-0020): 10 client, 20 server, 30 identity, 40 DMZ, 50 telemetry."
  type        = number

  validation {
    condition     = contains([10, 20, 30, 40, 50], var.vlan_id)
    error_message = "vlan_id must be a lab VLAN from ADR-0020: 10, 20, 30, 40 or 50."
  }
}

variable "ipv4_address" {
  description = "Static address in CIDR notation, inside the VLAN's 10.29.<vlan>.0/24 (e.g. 10.29.30.25/24)."
  type        = string

  validation {
    condition = (
      can(cidrhost(var.ipv4_address, 0)) &&
      endswith(var.ipv4_address, "/24") &&
      try(cidrsubnet(var.ipv4_address, 0, 0) == "10.29.${var.vlan_id}.0/24", false) &&
      !contains(["0", "1", "255"], try(split(".", split("/", var.ipv4_address)[0])[3], "0"))
    )
    error_message = "ipv4_address must be a host in 10.29.<vlan_id>.0/24, with /24, other than .0, .1 (the gateway) and .255."
  }
}

variable "dns_servers" {
  description = "Name servers inside the lab (a run's domain controller, usually); null means the segment's gateway."
  type        = list(string)
  default     = null

  validation {
    condition = var.dns_servers == null ? true : (
      length(var.dns_servers) > 0 &&
      alltrue([for s in var.dns_servers : can(cidrhost("${s}/32", 0)) && startswith(s, "10.29.")])
    )
    error_message = "dns_servers must be addresses inside the lab (10.29.0.0/16), and at least one."
  }
}

variable "dns_domain" {
  description = "DNS search domain: the run's domain under the reserved .test TLD (e.g. helios.test). Required: without one, Proxmox hands the VM the host's own search domain."
  type        = string

  validation {
    condition     = can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+test$", var.dns_domain))
    error_message = "dns_domain must be a lowercase name under the reserved .test TLD (e.g. helios.test)."
  }
}

variable "username" {
  description = "Account the password and keys go to on Linux; null keeps the image's default (debian on the probe). cloudbase-init always sets the local Administrator."
  type        = string
  default     = null
}

variable "password" {
  description = "Password for that account through cloud-init, or null for none. It lands in the Terraform state and the VM's config: detach the cloud-init drive after deployment and rotate it (plan day 34)."
  type        = string
  default     = null
  sensitive   = true
}

variable "ssh_public_keys" {
  description = "SSH public keys for that account (Linux)."
  type        = list(string)
  default     = []
}
