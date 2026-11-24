terraform {
  required_version = ">= 1.6.0"
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.60" # pin before publishing an installer; verify in a pilot
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.73"
    }
  }
}
