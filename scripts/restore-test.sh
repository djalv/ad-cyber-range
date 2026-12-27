#!/usr/bin/env bash
# Prove that the newest copy of the store can be restored (docs/guides/backups.md). It restores
# nothing in place: the copy on pve01 is unpacked in the controller's memory, decrypted through
# pipes and compared with the live files. Only hashes and verdicts are printed.
#   scripts/restore-test.sh      from a machine with the adlab-* SSH aliases
# Exit code: 0 only if everything can be restored and is the same as the live files.
# Values are expanded here on purpose, and each one is checked first.
# shellcheck disable=SC2029
set -euo pipefail

scratch=$(ssh adlab-ctl 'umask 077 && mktemp -d /dev/shm/adlab-restore-XXXXXX')
[[ $scratch =~ ^/dev/shm/adlab-restore-[A-Za-z0-9]{6}$ ]] || { echo "no scratch place: $scratch" >&2; exit 1; }
# shellcheck disable=SC2064  # the path is the one checked above, not whatever it is at the end
trap "ssh adlab-ctl 'rm -r $scratch'" EXIT

# shellcheck disable=SC2016  # expanded on pve01
newest=$(ssh adlab-pve 'ls -t /root/adlab-backups/adlab-store-*.tar | head -n 1')
[[ $newest =~ ^/root/adlab-backups/adlab-store-[0-9a-z-]+\.tar$ ]] || { echo "no copy of the store on pve01" >&2; exit 1; }
echo "copy: $newest"
ssh adlab-pve "cat $newest" | ssh adlab-ctl "tar -xf - -C $scratch"

failed=0
compare() { # NAME RESTORED LIVE
  if [[ -n $2 && $2 == "$3" ]]; then
    echo "  same       $1"
  else
    echo "  DIFFERENT  $1"
    failed=1
  fi
}

# One line per item: NAME RESTORED-HASH LIVE-HASH. A file that cannot be decrypted has no hash.
items=$(ssh adlab-ctl "bash -s $scratch" <<'REMOTE'
set -uo pipefail
live=/root/.config/adlab
cd "$1" || exit 1
decrypt() { age -d -i "$live/age-identity.txt" "$1" 2>/dev/null; }
hash_of() { local sum; sum=$(sha256sum) && echo "${sum%% *}"; }
newest() { find backups -name "$1-*.age" | sort | tail -n 1; }
readable=0
for file in backups/*.age; do decrypt "$file" >/dev/null && readable=$((readable + 1)); done
echo "readable-backups $readable $(find backups -name '*.age' | wc -l)"
echo "secret-store $(decrypt secrets.env.age | hash_of) $(decrypt "$live/secrets.env.age" | hash_of)"
echo "installation $(decrypt "$(newest installation)" | hash_of) $(hash_of <"$live/installation.yaml")"
echo "gateway $(decrypt "$(newest opnsense-config)" | hash_of) -"
decrypt "$(newest pve01-host-config)" |
  tar -xf - --to-command='printf "host:%s %s -\n" "$TAR_FILENAME" "$(sha256sum | cut -d" " -f1)"'
REMOTE
)

while read -r name restored current; do
  case $name in
    gateway) current=$(ssh -n adlab-opn 'sha256 -q /conf/config.xml') ;;
    host:*)
      path=${name#host:} # it comes from the copy, and ends up in a command of pve01's root
      if [[ ! $path =~ ^etc/[A-Za-z0-9._/-]+$ || $path == *..* ]]; then
        echo "  REFUSED    a file of the host's copy has an unexpected name"
        failed=1
        continue
      fi
      current=$(ssh -n adlab-pve "sha256sum /$path")
      current=${current%% *}
      ;;
  esac
  compare "$name" "$restored" "$current"
done <<<"$items"

[[ $items == *"host:"* ]] || { echo "  MISSING    the host's configuration"; failed=1; }
if ((failed)); then
  echo "something cannot be restored, or changed after its last backup: take a new one"
fi
exit "$failed"
