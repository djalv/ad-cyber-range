#!/usr/bin/env bash
# Bring a scenario's lab up or down by chaining Terraform and Ansible — a bridge until the engine
# (`adlab deploy`, plan day 34) exists (plan day 27, spec §4.2).
#
#   scripts/lab.sh up   SCENARIO [VARIANT]   provision + configure (VARIANT default: hardened)
#   scripts/lab.sh down SCENARIO             destroy and remove the run
#   (Makefile: `make lab-up SCENARIO=AD-01 [VARIANT=default]`, `make lab-down SCENARIO=AD-01`.)
#
# Run ON THE CONTROLLER, where .env and the secret store live. Open ADMIN_PATH first FROM THE
# LAPTOP (`ssh adlab-opn 'php /root/admin-path.php on'`): the controller cannot toggle OPNsense,
# and without it the configure step cannot reach the VMs. Close it again before student access.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_SH="$REPO/terraform/stacks/run/run.sh"
PLAYBOOK_SH="$REPO/ansible/run-playbook.sh"
RUNS="${ADLAB_RUNS_DIR:-$HOME/.local/share/adlab/runs}"

die() {
    echo "lab.sh: $*" >&2
    exit 1
}
usage() {
    sed -n '5,7p' "${BASH_SOURCE[0]}" | sed 's/^#  //' >&2
    exit 2
}

[ "$#" -ge 2 ] || usage
action="$1"
scenario="$2"
variant="${3:-hardened}"

# Each supported scenario maps to its run definition, manifest and family playbook. Add a row per
# family as it lands; `adlab deploy` replaces this table on plan day 34.
case "$scenario" in
AD-01)
    def="$REPO/terraform/stacks/run/examples/ad-01.tfvars.json"
    manifest="$REPO/scenarios/AD-01-cerberus/manifest.yaml"
    play="playbooks/ad-01.yml"
    ;;
*)
    die "unknown scenario '$scenario' (known: AD-01)"
    ;;
esac
[ -f "$def" ] || die "run definition not found: $def"
run_id="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["run_id"])' "$def")"
dir="$RUNS/$run_id"

load_env() {
    # The token and endpoint live only on the controller; never on the laptop.
    [ -f "$REPO/.env" ] || die "no $REPO/.env — run this on the controller"
    set -a
    # shellcheck disable=SC1091
    . "$REPO/.env"
    set +a
    command -v adlab-secrets >/dev/null || die "adlab-secrets not found — run this on the controller"
    eval "$(adlab-secrets env)"
}

wait_winrm() {
    local out
    for _ in $(seq 1 45); do
        out="$("$PLAYBOOK_SH" "$run_id" playbooks/ping.yml 2>&1 || true)"
        [ "$(grep -c 'unreachable=0    failed=0' <<<"$out")" -ge 1 ] &&
            ! grep -qE 'unreachable=[1-9]|failed=[1-9]' <<<"$out" && return 0
        sleep 20
    done
    die "hosts did not answer WinRM in time (is ADMIN_PATH open from the laptop?)"
}

case "$action" in
up)
    load_env
    [ -d "$dir" ] || "$RUN_SH" new "$run_id" "$def"
    "$RUN_SH" plan "$run_id"
    "$RUN_SH" apply "$run_id"
    "$RUN_SH" inventory "$run_id"
    "$REPO/.venv/bin/adlab" identities "$manifest" --out "$dir"
    echo "lab.sh: waiting for WinRM (first boot can take minutes)"
    wait_winrm
    "$PLAYBOOK_SH" "$run_id" "$play" -e "adlab_variant=$variant"
    echo "lab.sh: $scenario up as run '$run_id' (variant: $variant)"
    ;;
down)
    load_env
    [ -d "$dir" ] || die "no run '$run_id' to tear down"
    "$RUN_SH" plan "$run_id" --destroy
    "$RUN_SH" apply "$run_id"
    echo "lab.sh: $scenario down; run '$run_id' removed"
    ;;
*)
    usage
    ;;
esac
