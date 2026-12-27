variable "node_name" {
  description = "Proxmox node."
  type        = string
}

variable "vm_id" {
  description = "Id of the gateway's VM, in the range of the permanent infrastructure."
  type        = number
  default     = 201

  validation {
    condition     = var.vm_id >= 200 && var.vm_id <= 209
    error_message = "The permanent infrastructure has the ids 200 to 209 (docs/network-plan.md)."
  }
}

variable "is_configured" {
  description = "Whether first_boot.py succeeded. Until then the VM is off and its cards are unplugged."
  type        = bool
  default     = false
}

variable "image" {
  description = "The image that scripts/opnsense-image.sh verified."
  type        = string
  default     = "local:import/opnsense-26.1.6.raw"
}

variable "configuration_cd" {
  description = "The CD that build_media.py made. It is taken out once the gateway is configured."
  type        = string
  default     = "local:iso/gateway-config.iso"
}

variable "wan_mac" {
  description = "Address of the card on the management bridge, which OPNsense calls vtnet0."
  type        = string
}

variable "lab_mac" {
  description = "Address of the card on the lab bridge, which OPNsense calls vtnet1."
  type        = string

  validation {
    condition     = upper(var.lab_mac) != upper(var.wan_mac)
    error_message = "The two cards need different addresses."
  }
}
