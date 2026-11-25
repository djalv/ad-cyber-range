# Root module: pins the Terraform version here. Provider versions are pinned here too, with a
# committed .terraform.lock.hcl, when the first real resource lands (plan day 17).
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
