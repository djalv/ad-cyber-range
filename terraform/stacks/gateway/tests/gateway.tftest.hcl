# What must hold about the gateway's VM before anything boots it. The provider is an imitation.

mock_provider "proxmox" {}

variables {
  node_name = "pve01"
  wan_mac   = "BC:24:11:00:00:01"
  lab_mac   = "BC:24:11:00:00:02"
}

run "first_boot_is_off_and_unplugged" {
  command = plan

  assert {
    condition     = !proxmox_virtual_environment_vm.gateway.started
    error_message = "The operator starts it, with the console driver listening."
  }
  assert {
    condition     = alltrue([for card in proxmox_virtual_environment_vm.gateway.network_device : card.disconnected])
    error_message = "No card may be plugged in while the image's own configuration could come up."
  }
  assert {
    condition     = proxmox_virtual_environment_vm.gateway.cdrom[0].file_id == "local:iso/gateway-config.iso"
    error_message = "The first boot needs the configuration CD."
  }
}

run "configured_gateway_is_plugged_in_without_the_cd" {
  command = plan

  variables {
    is_configured = true
  }

  assert {
    condition     = proxmox_virtual_environment_vm.gateway.started
    error_message = "A configured gateway runs."
  }
  assert {
    condition     = !anytrue([for card in proxmox_virtual_environment_vm.gateway.network_device : card.disconnected])
    error_message = "Both cards must be plugged in."
  }
  assert {
    condition     = proxmox_virtual_environment_vm.gateway.cdrom[0].file_id == "none"
    error_message = "The CD holds private keys: it must come out."
  }
}

run "wan_card_comes_first" {
  command = plan

  assert {
    condition = [for card in proxmox_virtual_environment_vm.gateway.network_device : "${card.bridge} ${card.mac_address}"] == [
      "vmbr0 BC:24:11:00:00:01", "vmbr1 BC:24:11:00:00:02",
    ]
    error_message = "OPNsense calls the first card vtnet0, and its configuration puts the WAN there."
  }
}

run "no_run_can_claim_it" {
  command = plan

  assert {
    condition     = !anytrue([for tag in proxmox_virtual_environment_vm.gateway.tags : startswith(tag, "run-")])
    error_message = "A run's cleanup looks for its tag."
  }
  assert {
    condition     = proxmox_virtual_environment_vm.gateway.pool_id == null
    error_message = "The engine may touch everything in the pool."
  }
}

run "id_of_a_runs_vm_is_refused" {
  command = plan

  variables {
    vm_id = 1001
  }

  expect_failures = [var.vm_id]
}

run "cards_with_one_address_are_refused" {
  command = plan

  variables {
    lab_mac = "bc:24:11:00:00:01"
  }

  expect_failures = [var.lab_mac]
}
