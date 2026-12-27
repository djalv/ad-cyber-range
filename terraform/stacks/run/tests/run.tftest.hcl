# The run stack against mocked providers, with the hand-written AD-01 definition:
#   cd terraform/stacks/run && terraform init -backend=false && terraform test -var-file=examples/ad-01.tfvars.json

mock_provider "proxmox" {}
mock_provider "random" {}

run "ad01_plans_three_vms" {
  command = plan

  assert {
    condition     = length(module.vm) == 3
    error_message = "AD-01 has three VMs."
  }

  assert {
    condition     = alltrue([for vm in module.vm : contains(vm.tags, "run-lab-local-01-ad01-0001")])
    error_message = "Every VM carries the run's tag."
  }

  assert {
    condition     = output.vms["dc01"].ip == "10.29.30.10" && output.vms["dc01"].role == "dc"
    error_message = "The domain controller is dc01 at 10.29.30.10."
  }

  assert {
    condition     = length(random_password.bootstrap) == 3
    error_message = "Every VM gets its own bootstrap password."
  }

  assert {
    condition     = output.dns_domain == "polaris.test"
    error_message = "The run's domain comes from its definition (AD-01's seed gives polaris.test)."
  }
}

run "duplicate_vm_id_is_refused" {
  command = plan

  variables {
    vms = {
      a01 = { role = "dc", vm_id = 1001, template_vm_id = 9001, os_family = "windows", vlan_id = 30, ipv4_address = "10.29.30.10/24", memory_mb = 2048, disk_gb = 40 }
      a02 = { role = "app", vm_id = 1001, template_vm_id = 9001, os_family = "windows", vlan_id = 20, ipv4_address = "10.29.20.10/24", memory_mb = 2048, disk_gb = 40 }
    }
  }

  expect_failures = [var.vms]
}

run "duplicate_address_is_refused" {
  command = plan

  variables {
    vms = {
      a01 = { role = "dc", vm_id = 1001, template_vm_id = 9001, os_family = "windows", vlan_id = 30, ipv4_address = "10.29.30.10/24", memory_mb = 2048, disk_gb = 40 }
      a02 = { role = "app", vm_id = 1002, template_vm_id = 9001, os_family = "windows", vlan_id = 30, ipv4_address = "10.29.30.10/24", memory_mb = 2048, disk_gb = 40 }
    }
  }

  expect_failures = [var.vms]
}

run "empty_run_is_refused" {
  command = plan

  variables {
    vms = {}
  }

  expect_failures = [var.vms]
}

run "containment_probes_are_linux_vms_of_the_run" {
  command = plan

  variables {
    dns_servers     = null
    ssh_public_keys = ["ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleExampleExampleExampleExampleExampleExam adlab-probe"]
    vms = {
      probe10 = { role = "probe", vm_id = 1010, template_vm_id = 9021, os_family = "linux", vlan_id = 10, ipv4_address = "10.29.10.250/24", cores = 1, memory_mb = 512, disk_gb = 3 }
    }
  }

  assert {
    condition     = output.vms["probe10"].ip == "10.29.10.250" && contains(module.vm["probe10"].tags, "role-probe")
    error_message = "The probe sits on .250 of its segment and carries its role's tag."
  }
}
