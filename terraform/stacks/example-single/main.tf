# Minimal single-host example wiring the modules. Illustrative only — not an approved topology.
# Fill example.tfvars (copy to terraform.tfvars, which is git-ignored) and run in a pilot.

module "network" {
  source = "../../modules/network"
  run_id = var.run_id
}

module "dc" {
  source      = "../../modules/vm"
  run_id      = var.run_id
  role        = "dc"
  template_id = var.windows_server_template
  cpu         = 2
  memory_mb   = 4096
  disk_gb     = 60
  networks    = ["LAB-IDENTITY"]
  tags        = { run_id = var.run_id }
}
