#!/usr/bin/env bash
# Inventory a candidate Proxmox host against the Basic profile (plan day 1).
#
# Usage: bash host-inventory.sh > host-inventory.md
#        sudo bash host-inventory.sh > host-inventory.md   # adds memory slots
#
# Run it on the host itself, from its installed Linux or a live USB, before the
# disk is wiped. It only reads /proc, /sys and standard tools and never changes
# the machine. The report leaves out serial numbers, MAC and IP addresses, so it
# can be pasted into an issue.
#
# Exit status: 0 when no requirement fails, 1 otherwise.
set -euo pipefail

# Basic profile thresholds (ADR-0019 and the "RAM budget" sheet). A 16 GB
# machine reports about 15.3-15.6 GiB: firmware and the kernel keep the rest.
# Below 15 GiB AD-03 no longer fits; below 13 GiB not even AD-01 does.
readonly RAM_PASS_GIB=15
readonly RAM_WARN_GIB=13
readonly MIN_DISK_GB=250 # the whole disk becomes Proxmox storage
readonly MIN_THREADS=4

failures=0

# Print one report row and count failures.
# Arguments: status (PASS, WARN, FAIL or INFO), check name, detail.
row() {
  printf '| %s | %s | %s |\n' "$1" "$2" "$3"
  if [[ "$1" == "FAIL" ]]; then
    failures=$((failures + 1))
  fi
}

# Compare two decimals; awk because bash arithmetic is integer only.
at_least() {
  awk -v value="$1" -v floor="$2" 'BEGIN { exit !(value >= floor) }'
}

trim() {
  sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

check_platform() {
  local vendor model virt
  vendor="$(trim </sys/class/dmi/id/sys_vendor 2>/dev/null || echo unknown)"
  model="$(trim </sys/class/dmi/id/product_name 2>/dev/null || echo unknown)"
  row INFO "Machine" "${vendor} ${model}"

  if ! command -v systemd-detect-virt >/dev/null; then
    row WARN "Bare metal" "systemd-detect-virt is missing; make sure this is not a VM"
    return
  fi
  # It prints "none" and exits non-zero on bare metal.
  virt="$(systemd-detect-virt 2>/dev/null || true)"
  if [[ "${virt}" == "none" ]]; then
    row PASS "Bare metal" "not running inside a virtual machine"
  else
    row FAIL "Bare metal" "running inside '${virt}'; run this on the host itself"
  fi
}

check_cpu() {
  local model threads
  model="$(awk -F': ' '/^model name/ { print $2; exit }' /proc/cpuinfo)"
  threads="$(grep -c '^processor' /proc/cpuinfo)"
  row INFO "CPU" "${model:-unknown}"

  if grep -q -w vmx /proc/cpuinfo; then
    row PASS "CPU virtualization" "Intel VT-x"
  elif grep -q -w svm /proc/cpuinfo; then
    row PASS "CPU virtualization" "AMD-V"
  else
    row FAIL "CPU virtualization" "no vmx/svm flag: enable VT-x/AMD-V in the firmware"
  fi

  if ((threads >= MIN_THREADS)); then
    row PASS "CPU threads" "${threads}"
  else
    row WARN "CPU threads" "${threads}; a scenario runs 3-4 VMs with 2 vCPU each"
  fi
}

check_iommu() {
  # The firmware publishes these ACPI tables only when VT-d/AMD-Vi is enabled.
  if [[ -e /sys/firmware/acpi/tables/DMAR ]]; then
    row PASS "IOMMU" "Intel VT-d enabled in the firmware (DMAR table)"
  elif [[ -e /sys/firmware/acpi/tables/IVRS ]]; then
    row PASS "IOMMU" "AMD-Vi enabled in the firmware (IVRS table)"
  else
    row WARN "IOMMU" "no DMAR/IVRS table: enable VT-d/AMD-Vi (needed only for PCI passthrough)"
  fi
}

memory_slots() {
  local dmidecode=(dmidecode -t memory)
  if ((EUID != 0)); then
    dmidecode=(sudo -n "${dmidecode[@]}")
  fi
  if ! command -v dmidecode >/dev/null || ! "${dmidecode[@]}" >/dev/null 2>&1; then
    row INFO "Memory slots" "unknown: run with sudo, with dmidecode installed, to list them"
    return
  fi
  # Count populated and empty slots; "Size:" at one tab is the module size.
  "${dmidecode[@]}" | awk -F': ' '
    /Maximum Capacity/ { max = $2 }
    /^\tSize:/ {
      slots++
      if ($2 ~ /No Module/) next
      used++
      sizes = sizes (sizes ? " + " : "") $2
    }
    END { printf "| INFO | Memory slots | %d of %d used (%s), board maximum %s |\n",
                 used, slots, sizes ? sizes : "none", max ? max : "unknown" }'
}

check_memory() {
  local kib gib
  kib="$(awk '/^MemTotal:/ { print $2 }' /proc/meminfo)"
  gib="$(awk -v kib="${kib}" 'BEGIN { printf "%.1f", kib / 1048576 }')"
  if at_least "${gib}" "${RAM_PASS_GIB}"; then
    row PASS "RAM" "${gib} GiB usable: the whole Fundamental catalog fits"
  elif at_least "${gib}" "${RAM_WARN_GIB}"; then
    row WARN "RAM" "${gib} GiB usable: AD-01 fits, AD-03 and AD-08 do not"
  else
    row FAIL "RAM" "${gib} GiB usable: below the Basic profile, not even AD-01 fits"
  fi
  memory_slots
}

check_disks() {
  local name bytes rota removable type model tran kind size_gb
  local ssd_gb=0 ssd_kind="" hdd_gb=0
  while read -r name bytes rota removable type; do
    [[ "${type}" == "disk" ]] || continue
    case "${name}" in loop* | zram* | ram* | sr*) continue ;; esac
    model="$(lsblk -dno MODEL "/dev/${name}" 2>/dev/null | trim)"
    tran="$(lsblk -dno TRAN "/dev/${name}" 2>/dev/null | trim)"
    size_gb=$((bytes / 1000000000)) # decimal GB, as disks are sold
    if [[ "${tran}" == "nvme" ]]; then
      kind="NVMe SSD"
    elif ((rota == 1)); then
      kind="HDD"
    else
      kind="SSD"
    fi
    if ((removable == 1)); then
      row INFO "Disk ${name}" "${model:-unknown}, ${size_gb} GB, removable (the live USB?)"
      continue
    fi
    row INFO "Disk ${name}" "${model:-unknown}, ${size_gb} GB, ${kind}, ${tran:-unknown bus}"
    if [[ "${kind}" == "HDD" ]]; then
      if ((size_gb > hdd_gb)); then
        hdd_gb=${size_gb}
      fi
    elif ((size_gb > ssd_gb)); then
      ssd_gb=${size_gb}
      ssd_kind=${kind}
    fi
  done < <(lsblk -n -d -b -o NAME,SIZE,ROTA,RM,TYPE)

  # Windows VMs need solid-state storage; an HDD is only a fallback.
  if ((ssd_gb >= MIN_DISK_GB)); then
    row PASS "Proxmox disk" "${ssd_gb} GB ${ssd_kind}"
  elif ((hdd_gb >= MIN_DISK_GB)); then
    row WARN "Proxmox disk" "only an HDD is large enough (${hdd_gb} GB): Windows VMs will be very slow"
  else
    row FAIL "Proxmox disk" "no fixed disk of at least ${MIN_DISK_GB} GB"
  fi
}

check_network() {
  local iface name driver speed wired=0
  for iface in /sys/class/net/*; do
    name="${iface##*/}"
    # Bridges, tunnels and container links have no backing device.
    [[ -e "${iface}/device" ]] || continue
    driver="$(readlink -f "${iface}/device/driver" 2>/dev/null || true)"
    driver="${driver##*/}"
    if [[ -d "${iface}/wireless" ]]; then
      row INFO "NIC ${name}" "wireless (${driver:-unknown}): Proxmox cannot bridge VMs over Wi-Fi"
      continue
    fi
    wired=$((wired + 1))
    speed="$(cat "${iface}/speed" 2>/dev/null || echo -1)"
    if ((speed > 0)); then
      row INFO "NIC ${name}" "wired, ${driver:-unknown}, ${speed} Mb/s"
    else
      row INFO "NIC ${name}" "wired, ${driver:-unknown}, no link"
    fi
  done
  if ((wired > 0)); then
    row PASS "Wired NIC" "${wired} found"
  else
    row FAIL "Wired NIC" "none: the Proxmox bridge needs an Ethernet port (a USB adapter works)"
  fi
}

check_firmware() {
  local efivar=/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c
  if [[ ! -d /sys/firmware/efi ]]; then
    row WARN "UEFI boot" "booted in legacy/CSM mode: switch the firmware to UEFI before installing"
    return
  fi
  row PASS "UEFI boot" "booted in UEFI mode"
  # The variable's last byte is 1 when Secure Boot is on.
  if [[ -r "${efivar}" ]] && [[ "$(od -An -t u1 "${efivar}" | awk '{ print $NF }')" == "1" ]]; then
    row INFO "Secure Boot" "enabled (Proxmox VE 8.1 and later boot with it)"
  else
    row INFO "Secure Boot" "disabled or unknown"
  fi
}

main() {
  echo "# Host inventory"
  echo
  echo "Generated on $(date -u +%Y-%m-%d) by \`scripts/host-inventory.sh\` (Basic profile, plan day 1)."
  echo "Serial numbers, MAC and IP addresses are deliberately left out."
  echo
  echo "| Result | Check | Detail |"
  echo "|---|---|---|"
  check_platform
  check_cpu
  check_iommu
  check_memory
  check_disks
  check_network
  check_firmware
  echo
  if ((failures == 0)); then
    echo "**No requirement failed.** Review any WARN row before wiping the disk."
  else
    echo "**${failures} requirement(s) failed.** Fix them before installing Proxmox."
  fi
  ((failures == 0))
}

main "$@"
