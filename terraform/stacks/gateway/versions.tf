# The permanent gateway has its own state, so no operation on a run can reach it:
#   terraform init -backend-config="path=$HOME/.local/share/adlab/gateway/terraform.tfstate"
terraform {
  required_version = ">= 1.9.0, < 2.0.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "0.124.0"
    }
  }

  backend "local" {}
}

# An administrator's credentials, from the environment and for this apply only (PROXMOX_VE_ENDPOINT,
# PROXMOX_VE_USERNAME and PROXMOX_VE_PASSWORD). The engine's token has no rights on the management
# bridge nor on this VM, and must not get them.
provider "proxmox" {}
