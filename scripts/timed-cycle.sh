#!/usr/bin/env bash
# Time a full run cycle from scratch, phase by phase (plan day 25): provision, first boot, each
# Ansible phase, an idempotency rerun, destroy. The timings feed the estimates `adlab plan` reports.
#
#   scripts/timed-cycle.sh RUN_ID MANIFEST
#   e.g.  scripts/timed-cycle.sh lab-local-01-ad01-0001 scenarios/AD-01-cerberus/manifest.yaml
#
# On the controller, from the repository clone, with the environment loaded and ADMIN_PATH on;
# the run's directory must exist (terraform/stacks/run/run.sh new) and hold no resource. Each
# phase's full output goes to <run dir>/timed-cycle/<phase>.log; nothing secret is printed.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_SH="$REPO/terraform/stacks/run/run.sh"
PLAYBOOK="$REPO/ansible/run-playbook.sh"
RUNS="${ADLAB_RUNS_DIR:-$HOME/.local/share/adlab/runs}"

[ "$#" -eq 2 ] || {
    sed -n '5,6p' "${BASH_SOURCE[0]}" | sed 's/^#  //' >&2
    exit 2
}
run_id="$1"
manifest="$2"
dir="$RUNS/$run_id"
logs="$dir/timed-cycle"
mkdir -p "$logs"

phase() { # phase NAME COMMAND...: run it, log it, record its duration; stop the cycle on failure
    local name="$1" start
    shift
    start=$(date +%s)
    if ! "$@" >"$logs/$name.log" 2>&1; then
        echo "phase '$name' failed after $(($(date +%s) - start)) s; see $logs/$name.log" >&2
        exit 1
    fi
    printf '%-16s %5d s\n' "$name" "$(($(date +%s) - start))"
}

provision() { "$RUN_SH" plan "$run_id" && "$RUN_SH" apply "$run_id" && "$RUN_SH" inventory "$run_id"; }
first_boot() { # WinRM answers on every host (it opens before the first boot ends: retry)
    local out
    for _ in $(seq 1 60); do
        out=$("$PLAYBOOK" "$run_id" playbooks/ping.yml 2>&1) || true
        echo "$out"
        if grep -q "ok=" <<<"$out" && ! grep -qE "unreachable=[1-9]|failed=[1-9]" <<<"$out"; then
            return 0
        fi
        sleep 10
    done
    return 1
}
playbook() { "$PLAYBOOK" "$run_id" "playbooks/$1.yml"; }
rerun() { # the whole site again must change nothing
    local out
    out=$("$PLAYBOOK" "$run_id" playbooks/site.yml 2>&1) || {
        echo "$out"
        return 1
    }
    echo "$out"
    ! grep "ok=" <<<"$out" | grep -qv "changed=0"
}
destroy() { "$RUN_SH" plan "$run_id" --destroy && "$RUN_SH" apply "$run_id"; }

echo "timed cycle of run '$run_id' from $(date -u +%FT%TZ)"
total=$(date +%s)
phase provision provision
phase first-boot first_boot
phase identities "$REPO/.venv/bin/adlab" identities "$manifest" --out "$dir"
phase common playbook common
phase ad_ds playbook ad_ds
phase org playbook synthetic_identities
phase members playbook domain_member
phase rerun rerun
phase check playbook check-dc
phase destroy destroy
printf '%-16s %5d s\n' total "$(($(date +%s) - total))"
