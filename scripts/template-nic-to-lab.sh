#!/usr/bin/env bash
# Move a release template's NIC from the build network (vmbr0) to the lab bridge (vmbr1), with the
# link down (plan day 17). The last step of every release build.
#
# Run on the Proxmox host as root:  scripts/template-nic-to-lab.sh VMID [VMID...]
# Why: a clone copies the template's NIC, and Proxmox checks SDN.Use on that NIC's bridge before
# cloning. The Terraform token may use vmbr1 only, by design, so it cannot clone a template whose
# NIC is still on vmbr0. A template never runs, so its NIC only matters as what a clone starts
# from: on vmbr1, untagged and down, until Terraform sets the clone's VLAN and link before the
# first boot. Bases (9000 + 10k) keep vmbr0: only Packer clones them, to build a release there.
set -euo pipefail

if [ "$#" -eq 0 ]; then
    echo "usage: $0 VMID [VMID...]" >&2
    exit 2
fi

for vmid in "$@"; do
    conf="$(qm config "$vmid")"
    if ! grep -qx 'template: 1' <<<"$conf"; then
        echo "VM ${vmid} is not a template; nothing changed" >&2
        exit 1
    fi
    if [ $((vmid % 10)) -eq 0 ]; then
        echo "VM ${vmid} is a base: it stays on vmbr0 for Packer; nothing changed" >&2
        exit 1
    fi
    net0="$(sed -n 's/^net0: //p' <<<"$conf")"
    # Keep the model and MAC ("virtio=BC:24:11:..."), drop every other option.
    model_mac="${net0%%,*}"
    if ! [[ "$model_mac" =~ ^[a-z0-9]+=([0-9A-F]{2}:){5}[0-9A-F]{2}$ ]]; then
        echo "VM ${vmid}: unexpected net0 '${net0}'; nothing changed" >&2
        exit 1
    fi
    qm set "$vmid" --net0 "${model_mac},bridge=vmbr1,firewall=0,link_down=1" >/dev/null
    echo "VM ${vmid}: net0 $(qm config "$vmid" | sed -n 's/^net0: //p')"
done
