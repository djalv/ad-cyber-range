# Reference stub (M0). Real build defined in M1 (qemu/proxmox builder + sysprep/generalize).
packer {
  required_version = ">= 1.10.0"
  required_plugins {
    proxmox = {
      source  = "github.com/hashicorp/proxmox"
      version = "~> 1.1"
    }
  }
}

# variables, source, and build blocks are intentionally omitted until M1.
# The operator provides the ISO path/checksum via a git-ignored *.auto.pkrvars.hcl file.
