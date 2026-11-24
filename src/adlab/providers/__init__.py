"""Infrastructure adapters. Terraform/Packer do the work; these wrap plan/apply/destroy
per backend and never expose arbitrary shell execution (spec §14.2).

* ``proxmox`` — single host, cluster, or multi-cluster via the bpg/proxmox provider.
* ``aws`` — native EC2 backend (VPC, subnets, routes, security groups, EBS).
"""
