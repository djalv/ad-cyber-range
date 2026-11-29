# Settings of the Windows Server 2022 Core builds. The Proxmox connection is not here: the plugin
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

variable "base_vm_id" {
  type        = number
  default     = 9000
  description = "The updated base. Packer templates use IDs 9000-9099 (docs/network-plan.md)."
}

variable "vm_id" {
  type        = number
  default     = 9001
  description = "The release template: 9000 + the revision number for WS2022 Core."
}

variable "image_revision" {
  type        = string
  default     = "r001"
  description = "Revision in the release template's name; a new revision gets a new VM ID, never a rebuild in place."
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

variable "windows_cu_kb" {
  type        = string
  default     = "KB5131090"
  description = "The cumulative update the base installs from Microsoft's catalog: 2026-11 security update for Server 2022 (21H2), released 2026-11-10."
}

variable "windows_cu_url" {
  type    = string
  default = "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/secu/2026/11/windows10.0-kb5131090-x64_c74a2040dbc01b5eea7404c1b695cb0039fb1d79.msu"
}

variable "windows_cu_sha256" {
  type        = string
  default     = "e37d81101bf6a71faf0e5b630944aec2d87d11ae8af6c6048585e7b6de8b8536"
  description = "Of a download on 2026-11-29 whose SHA-1 matched the one in the catalog's file name."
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
