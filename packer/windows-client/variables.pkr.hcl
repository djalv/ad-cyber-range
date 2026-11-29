# Settings of the Windows 11 Enterprise builds. The Proxmox connection is not here: the plugin reads
# PROXMOX_URL and PROXMOX_USERNAME (the controller's .env) and PROXMOX_TOKEN (its secret store).

variable "proxmox_node" {
  type    = string
  default = "pve01"
}

variable "proxmox_pool" {
  type        = string
  default     = "adlab"
  description = "The pool the Packer token may create VMs in."
}

variable "base_vm_id" {
  type        = number
  default     = 9010
  description = "The updated base. Windows 11 templates use 9010-9019 (docs/network-plan.md)."
}

variable "vm_id" {
  type        = number
  default     = 9011
  description = "The release template: 9010 + the revision number."
}

variable "image_revision" {
  type        = string
  default     = "r001"
  description = "Revision in the release template's name; a new revision gets a new VM ID, never a rebuild in place."
}

variable "image_name" {
  type        = string
  default     = "Windows 11 Enterprise Evaluation"
  description = "Image NAME in the ISO's install.wim (its only image, build 26300.9457)."
}

variable "windows_iso" {
  type    = string
  default = "local:iso/Win11_26H2_Enterprise_Eval_en-us.iso"
}

variable "virtio_iso" {
  type    = string
  default = "local:iso/virtio-win-0.1.285.iso"
}

# A cumulative update from Microsoft's catalog, for when Windows Update does not keep the image
# current (as with the WS2022 evaluation). Empty: Windows Update alone.
variable "windows_cu_kb" {
  type    = string
  default = ""
}

variable "windows_cu_url" {
  type    = string
  default = ""
}

variable "windows_cu_sha256" {
  type    = string
  default = ""
}

variable "cloudbase_init_version" {
  type    = string
  default = "1.1.9"
}

variable "cloudbase_init_url" {
  type    = string
  default = "https://github.com/cloudbase/cloudbase-init/releases/download/1.1.9/CloudbaseInitSetup_1_1_9_x64.msi"
}

variable "cloudbase_init_sha256" {
  type        = string
  default     = "ffbf80515a7311ed00800276a6af7aab23b41d7acf13e79ce3d2d56844f638f7"
  description = "GitHub's published digest of the MSI, matched by a download on 2026-11-29."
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
