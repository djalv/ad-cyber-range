# Child module: declare only the minimum Terraform version. Provider constraints are added
# (as minimums) with the first resource; root stacks pin exact provider versions.
terraform {
  required_version = ">= 1.6.0"
}
