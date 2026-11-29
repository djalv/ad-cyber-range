# Child module: minimum versions only; root stacks pin exact ones and commit the lock file.
terraform {
  # 1.9: a variable's validation may refer to another variable (ipv4_address checks vlan_id).
  required_version = ">= 1.9.0"

  required_providers {
    proxmox = {
      source = "bpg/proxmox"
      # The version this module was written and tested against (plan day 17).
      version = ">= 0.124.0"
    }
  }
}
