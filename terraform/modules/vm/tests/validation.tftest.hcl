# The module's guard rails, checked with a mocked provider: no Proxmox needed, so CI runs them.
#   terraform -chdir=terraform/modules/vm init -backend=false && terraform -chdir=terraform/modules/vm test

mock_provider "proxmox" {}

variables {
  run_id         = "test-0001"
  role           = "probe"
  name           = "probe-01"
  vm_id          = 1001
  template_vm_id = 9021
  os_family      = "linux"
  cores          = 1
  memory_mb      = 512
  disk_gb        = 3
  vlan_id        = 30
  ipv4_address   = "10.29.30.25/24"
  dns_domain     = "smoke.test"
}

run "valid_probe" {
  command = plan

  assert {
    condition     = proxmox_virtual_environment_vm.this.tags == tolist(["adlab", "role-probe", "run-test-0001"])
    error_message = "The VM must carry exactly adlab, run-<id> and role-<role>, sorted."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.network_device[0].bridge == "vmbr1" && proxmox_virtual_environment_vm.this.network_device[0].vlan_id == 30
    error_message = "The NIC must be on vmbr1, in the requested VLAN."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.initialization[0].ip_config[0].ipv4[0].gateway == "10.29.30.1"
    error_message = "The gateway must be the segment's .1."
  }

  assert {
    condition     = tolist(proxmox_virtual_environment_vm.this.initialization[0].dns[0].servers) == tolist(["10.29.30.1"])
    error_message = "With no DNS servers given, the VM must get the gateway, never the host's resolvers."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.initialization[0].dns[0].domain == "smoke.test"
    error_message = "The search domain must be the run's, never the host's."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.clone[0].full == false && proxmox_virtual_environment_vm.this.pool_id == "adlab"
    error_message = "The VM must be a linked clone in the adlab pool."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.initialization[0].type == "nocloud"
    error_message = "Linux templates must get NoCloud: cloud-init 25 rejects Proxmox's config drive."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.agent[0].enabled && proxmox_virtual_environment_vm.this.agent[0].wait_for_ip[0].disabled
    error_message = "The agent must be on, without Terraform waiting for its addresses."
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.memory[0].floating == 0
    error_message = "Ballooning must be off."
  }

  assert {
    condition     = length(proxmox_virtual_environment_vm.this.initialization[0].user_account) == 0
    error_message = "With no password and no key, no user account is set."
  }

  assert {
    condition     = output.ip == "10.29.30.25"
    error_message = "The ip output is the address without its prefix length."
  }
}

run "password_sets_an_account" {
  command = plan

  variables {
    password = "not-a-real-password" # gitleaks:allow (a test fixture against a mocked provider)
  }

  assert {
    condition     = length(proxmox_virtual_environment_vm.this.initialization[0].user_account) == 1
    error_message = "A password must produce a cloud-init user account."
  }
}

run "windows_gets_a_config_drive" {
  command = plan

  variables {
    template_vm_id = 9001
    os_family      = "windows"
    cores          = 2
    memory_mb      = 4096
    disk_gb        = 40
  }

  assert {
    condition     = proxmox_virtual_environment_vm.this.initialization[0].type == "configdrive2"
    error_message = "Windows templates must get a config drive, the only source cloudbase-init reads."
  }
}

run "address_outside_the_vlan" {
  command = plan

  variables {
    ipv4_address = "10.29.10.25/24" # VLAN 10's range on VLAN 30
  }

  expect_failures = [var.ipv4_address]
}

run "address_is_the_gateway" {
  command = plan

  variables {
    ipv4_address = "10.29.30.1/24"
  }

  expect_failures = [var.ipv4_address]
}

run "address_outside_the_lab" {
  command = plan

  variables {
    ipv4_address = "192.168.1.50/24"
  }

  expect_failures = [var.ipv4_address]
}

run "vlan_not_in_the_plan" {
  command = plan

  variables {
    vlan_id      = 1
    ipv4_address = "10.29.1.25/24"
  }

  expect_failures = [var.vlan_id]
}

run "base_template_is_refused" {
  command = plan

  variables {
    template_vm_id = 9000
  }

  expect_failures = [var.template_vm_id]
}

run "infrastructure_vm_id_is_refused" {
  command = plan

  variables {
    vm_id = 201 # OPNsense
  }

  expect_failures = [var.vm_id]
}

run "dns_outside_the_lab_is_refused" {
  command = plan

  variables {
    dns_servers = ["192.168.1.1"]
  }

  expect_failures = [var.dns_servers]
}

run "long_name_is_refused" {
  command = plan

  variables {
    name = "a-name-longer-than-15"
  }

  expect_failures = [var.name]
}

run "management_domain_is_refused" {
  command = plan

  variables {
    dns_domain = "neto-lab.lan" # the management network's domain
  }

  expect_failures = [var.dns_domain]
}
