#!/usr/bin/env bash
# Run a playbook against one run (plan day 20), with the inventory and credentials that
# `terraform/stacks/run/run.sh inventory RUN_ID` wrote into the run's directory.
#
#   ansible/run-playbook.sh RUN_ID PLAYBOOK [ansible-playbook options]
#   e.g.  ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/ping.yml
#
# The lab answers only through the controller's WireGuard admin peer, and only while ADMIN_PATH
# is on (networking/wireguard/README.md). Never add -vvv: it prints connection variables.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNS="${ADLAB_RUNS_DIR:-$HOME/.local/share/adlab/runs}"

die() {
    echo "run-playbook.sh: $*" >&2
    exit 1
}

if [ "$#" -lt 2 ]; then
    sed -n '5,6p' "${BASH_SOURCE[0]}" | sed 's/^#  //' >&2
    exit 2
fi
run_id="$1"
playbook="$2"
shift 2
[[ "$run_id" =~ ^[a-z0-9][a-z0-9-]{2,62}$ ]] || die "invalid run id '$run_id'"
dir="$RUNS/$run_id"
for f in inventory.yml credentials.yml; do
    [ -f "$dir/$f" ] || die "no $dir/$f: run terraform/stacks/run/run.sh inventory $run_id"
done

# The synthetic users' passwords exist once `adlab identities` has run for the run (plan day 24).
extra=(-e "@$dir/credentials.yml")
[ -f "$dir/identity-passwords.yml" ] && extra+=(-e "@$dir/identity-passwords.yml")

cd "$HERE" # ansible.cfg lives here
exec ansible-playbook -i "$dir/inventory.yml" "${extra[@]}" "$playbook" "$@"
