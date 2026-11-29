#!/usr/bin/env bash
# Build the Linux probe template tpl-probe-debian-rNNN (plan day 16): Debian 13 "genericcloud" with
# only harmless test tools (curl, netcat, dig, ping, traceroute) and the QEMU guest agent.
#
# Run on the Proxmox host as root:  scripts/build-probe-template.sh
# Root, not the Packer token: importing a cloud image (import-from) is reserved to root@pam. The VM
# boots once on vmbr0 (a build, never the lab bridge) with a cloud-init user-data snippet that
# installs the packages, clears cloud-init's state and powers off; it has no password and no SSH
# key, so nobody can log in during the build. Clones get `ciupgrade 0`: the lab has no Internet,
# and Proxmox's default user data would have them retry an upgrade forever. The template's NIC
# then moves to vmbr1, link down, so the Terraform token can clone it. A revision is immutable:
# the script refuses an existing VM ID.
set -euo pipefail

REVISION="${REVISION:-r001}"
VMID="${VMID:-9021}" # 9020 + the revision number
IMAGE_VERSION="20261123-2671"
IMAGE="debian-13-genericcloud-amd64-${IMAGE_VERSION}.qcow2"
IMAGE_URL="https://cloud.debian.org/images/cloud/trixie/${IMAGE_VERSION}/${IMAGE}"
# From SHA512SUMS in the same directory of cloud.debian.org, read on 2026-11-29.
IMAGE_SHA512="76488ba3bea2349cc595fedad7748b8ba98d6b36da398eaf2bbbae3db896ba1017d4ff41cd277926784cef2c1c11145a0d600f9b4afde9b8f174d698db0cda03"
BUILD_STORAGE="adlab-build" # directory storage /var/lib/adlab-build, content iso and snippets
BUILD_DIR="/var/lib/adlab-build"
SNIPPET="probe-build-user-data.yaml"
BUILD_TIMEOUT=900 # seconds for the one boot: packages, cleanup, power off

log() { printf '%s %s\n' "$(date -u +%H:%M:%SZ)" "$*"; }

if qm status "$VMID" >/dev/null 2>&1; then
    echo "VM $VMID already exists: a revision is immutable, bump REVISION and VMID" >&2
    exit 1
fi

work="$(mktemp -d "${BUILD_DIR}/probe.XXXXXX")"
cleanup() { rm -rf -- "$work" "${BUILD_DIR}/snippets/${SNIPPET}"; }
trap cleanup EXIT

log "downloading ${IMAGE}"
curl -fsSL --retry 3 -o "${work}/${IMAGE}" "$IMAGE_URL"
echo "${IMAGE_SHA512}  ${work}/${IMAGE}" | sha512sum --check --quiet
log "SHA-512 verified"

mkdir -p "${BUILD_DIR}/snippets"
cat >"${BUILD_DIR}/snippets/${SNIPPET}" <<'EOF'
#cloud-config
# AD Cyber Range, plan day 16: the probe template's only build boot, on vmbr0. No password, no key.
package_update: true
package_upgrade: true
packages:
  - curl
  - netcat-openbsd
  - bind9-dnsutils # dig; Debian 13 no longer installs it through "dnsutils"
  - iputils-ping
  - traceroute
  - qemu-guest-agent
runcmd:
  - [apt-get, clean]
  # Clones run cloud-init afresh, with their own machine ID and SSH host keys.
  - [cloud-init, clean, --logs, --machine-id]
# Power off only if every tool is there: otherwise the VM stays up, the wait below times out and
# the script fails instead of making an incomplete template.
power_state:
  mode: poweroff
  message: probe template build done
  condition: "for t in dig nc ping traceroute curl qemu-ga; do command -v $t >/dev/null || exit 1; done"
EOF

log "creating VM ${VMID} tpl-probe-debian-${REVISION}"
qm create "$VMID" \
    --name "tpl-probe-debian-${REVISION}" \
    --description "Linux probe, Debian 13 genericcloud ${IMAGE_VERSION} + curl, netcat, dig, ping, traceroute, qemu-guest-agent. ${REVISION}, built $(date -u +%FT%TZ) by scripts/build-probe-template.sh; see packer/BUILDS.md." \
    --pool adlab \
    --ostype l26 --cpu x86-64-v2-AES --cores 1 --memory 512 \
    --scsihw virtio-scsi-single \
    --scsi0 "local-lvm:0,import-from=${work}/${IMAGE},discard=on,ssd=1" \
    --ide2 local-lvm:cloudinit \
    --boot order=scsi0 \
    --serial0 socket --vga serial0 \
    --agent enabled=1 \
    --net0 virtio,bridge=vmbr0,firewall=0 \
    --ipconfig0 ip=dhcp \
    --ciupgrade 0 \
    --cicustom "user=${BUILD_STORAGE}:snippets/${SNIPPET}" >/dev/null

log "first boot: packages, cleanup, power off (up to ${BUILD_TIMEOUT} s)"
qm start "$VMID"
if ! qm wait "$VMID" --timeout "$BUILD_TIMEOUT"; then
    echo "the build boot did not power off in time; VM ${VMID} left as is for inspection" >&2
    exit 1
fi

log "converting to a template"
qm set "$VMID" --delete cicustom >/dev/null
qm template "$VMID"
# Clones start from the lab bridge with the link down: the Terraform token may not use vmbr0.
# scripts/template-nic-to-lab.sh does the same for Packer's releases.
mac="$(qm config "$VMID" | sed -n 's/^net0: virtio=\([0-9A-F:]*\),.*/\1/p')"
qm set "$VMID" --net0 "virtio=${mac},bridge=vmbr1,firewall=0,link_down=1" >/dev/null
log "template ${VMID} tpl-probe-debian-${REVISION} ready, NIC on vmbr1 with the link down"
