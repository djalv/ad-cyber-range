# Settings of the Windows Server 2022 Core build. The Proxmox connection is not here: the plugin
# reads PROXMOX_URL and PROXMOX_USERNAME (the controller's .env) and PROXMOX_TOKEN (its secret store).

variable "proxmox_node" {
  type    = string
  default = "pve01"
}

variable "proxmox_pool" {
  type        = string
  default     = "adlab"
  description = "The pool the Packer token may create VMs in."
}

variable "vm_id" {
  type        = number
  default     = 9000
  description = "Packer templates use IDs 9000-9099 (docs/network-plan.md)."
}

variable "image_revision" {
  type        = string
  default     = "r000"
  description = "Revision in the template name. r000 is the day 13 build test; releases start at r001."
}

variable "image_name" {
  type        = string
  default     = "Windows Server 2022 SERVERSTANDARDCORE"
  description = "Image NAME in the ISO's install.wim (index 1 of the evaluation ISO)."
}

variable "windows_iso" {
  type    = string
  default = "local:iso/SERVER_EVAL_x64FRE_en-us_ws2022.iso"
}

variable "virtio_iso" {
  type    = string
  default = "local:iso/virtio-win-0.1.285.iso"
}

variable "build_bridge" {
  type        = string
  default     = "vmbr0"
  description = "Builds run on the management network, a controlled infrastructure phase."

  validation {
    condition     = var.build_bridge != "vmbr1"
    error_message = "Never build on the lab bridge (vmbr1)."
  }
}

variable "winrm_allowed_from" {
  type        = string
  default     = "192.168.1.240"
  description = "The only address the build VM accepts WinRM from: the controller."
}

variable "build_password" {
  type        = string
  sensitive   = true
  description = "Temporary password of the local Administrator during the build (WINDOWS_BUILD_PASSWORD in the secret store)."
}
