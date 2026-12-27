#!/usr/bin/env bash
# Download the official OPNsense image and check it before anything boots it (plan day 51).
#
# Run on the Proxmox host:  scripts/opnsense-image.sh [DIRECTORY]
# The image ends up as DIRECTORY/opnsense-VERSION.raw, by default where Proxmox keeps the disks it
# can import. Nothing is left there under that name unless both checks passed:
#   1. the archive's SHA-256 is the one in the release's list, and the list carries a valid signature;
#   2. the image itself, unpacked, carries a valid signature.
# The key is the one in this repository (networking/opnsense/), never the mirror's copy.
set -euo pipefail

version="26.1.6" # docs/support-matrix.md
mirror="${MIRROR:-https://pkg.opnsense.org/releases/26.1}"
key="${KEY:-$(dirname "$0")/../networking/opnsense/OPNsense-26.1.pub}"
directory="${1:-/var/lib/vz/import}"
image="OPNsense-${version}-nano-amd64.img"
sums="OPNsense-${version}-checksums-amd64.sha256"
result="${directory}/opnsense-${version}.raw"

check_signature() { # FILE: against FILE.sig, which is in base64
    openssl base64 -d -in "$1.sig" -out "$1.sig.bin"
    openssl dgst -sha256 -verify "$key" -signature "$1.sig.bin" "$1" >/dev/null || {
        echo "$1: the signature is not OPNsense's; nothing was kept" >&2
        exit 1
    }
}

[ -r "$key" ] || { echo "no public key at $key" >&2 && exit 2; }
if [ -e "$result" ]; then
    echo "$result exists already"
    exit 0
fi
mkdir -p "$directory"
key="$(realpath "$key")"
work="$(mktemp -d "${directory}/.opnsense.XXXXXX")"
trap 'rm -rf -- "$work"' EXIT
result="$(realpath "$directory")/$(basename "$result")"
cd "$work"

for file in "$sums" "$sums.sig" "$image.sig" "$image.bz2"; do
    curl -fsS --retry 3 -o "$file" "$mirror/$file"
done
check_signature "$sums"
wanted="$(sed -n "s/^SHA256 (${image}.bz2) = //p" "$sums")"
found="$(sha256sum "$image.bz2" | cut -d' ' -f1)"
if [ "$wanted" != "$found" ]; then
    echo "$image.bz2: SHA-256 $found, and the release says ${wanted:-nothing}; nothing was kept" >&2
    exit 1
fi
bunzip2 "$image.bz2"
check_signature "$image"
mv "$image" "$result"
echo "$result: OPNsense ${version}, signature verified"
