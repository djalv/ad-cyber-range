#!/usr/bin/env bash
# Create the lab's bridge on a Proxmox host, behind a rollback timer (plan day 50).
#
# Run on the Proxmox host as root:
#   scripts/lab-bridge.sh           show what would be added, and change nothing
#   scripts/lab-bridge.sh --apply   add it; it is undone after 3 minutes, unless you
#   scripts/lab-bridge.sh --keep    keep it, from a NEW session: that shows you can still get in
# Why not through the API, like the rest of `adlab install`: the API has no `ipv6-addrgen off`, so
# the host would get an IPv6 address in the lab (gate G2d), and it cannot arm a rollback.
# Only vmbr1 is brought up: the management bridge is never reloaded.
set -euo pipefail

interfaces="${INTERFACES:-/etc/network/interfaces}" # another file for the tests
backup="${interfaces}.before-adlab"
stanza="auto vmbr1
iface vmbr1 inet manual
	bridge-ports none
	bridge-stp off
	bridge-fd 0
	bridge-vlan-aware yes
	bridge-vids 2-4094
	ipv6-addrgen off
#Lab trunk (ADR-0020): no physical port, no host IP"

refuse() {
    echo "$1; nothing changed" >&2
    exit 1
}

apply() {
    if ip link show vmbr1 >/dev/null 2>&1 || grep -q 'vmbr1' "$interfaces"; then
        refuse "vmbr1 exists already"
    fi
    # Proxmox would replace the file with this one at the next "Apply Configuration".
    [ ! -e "${interfaces}.new" ] || refuse "the host has network changes that nobody applied yet"
    cp -a "$interfaces" "$backup"
    systemd-run --quiet --unit=adlab-rollback --on-active=180 \
        /bin/sh -c "ifdown vmbr1; cp -a '$backup' '$interfaces'"
    printf '\n%s\n' "$stanza" >>"$interfaces"
    ifup vmbr1
    addresses="$(ip -brief address show vmbr1)"
    link="$(ip -d link show vmbr1)"
    if [[ "$addresses" == */* || "$link" != *"addrgenmode none"* ]]; then
        echo "vmbr1 has an address, or would get one; it will be undone in 3 minutes" >&2
        exit 1
    fi
    echo "vmbr1 is up. Open a NEW session within 3 minutes and run: $0 --keep"
}

keep() {
    if ! systemctl is-active --quiet adlab-rollback.timer || ! ip link show vmbr1 >/dev/null; then
        echo "there is nothing to keep: no rollback is waiting. Run $0 --apply again" >&2
        exit 1
    fi
    systemctl stop adlab-rollback.timer
    echo "vmbr1 stays; the file as it was is $backup"
}

case "${1:-}" in
    "") echo "This would be added to $interfaces (run $0 --apply):" && echo "$stanza" ;;
    --apply) apply ;;
    --keep) keep ;;
    *) echo "usage: $0 [--apply | --keep]" >&2 && exit 2 ;;
esac
