# Root module: pins Terraform and the provider; .terraform.lock.hcl is committed with it.
terraform {
  required_version = ">= 1.9.0, < 2.0.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "0.124.0"
    }
  }

  # The state holds the VM's cloud-init password. Keep it outside the repository and off disk:
  #   terraform init -backend-config="path=/run/adlab/tf/example-single.tfstate"
  backend "local" {}
}

# The endpoint and the token come from the environment: PROXMOX_VE_ENDPOINT (the controller's
# .env) and PROXMOX_VE_API_TOKEN (its secret store, `adlab@pve!terraform`). The token is the only
# credential: no SSH to the host, no root ticket.
provider "proxmox" {}
