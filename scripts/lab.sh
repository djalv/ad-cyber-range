#!/usr/bin/env bash
# Destroy a run — a bridge until `adlab destroy` exists (plan day 35). `adlab deploy` creates one.
#
#   scripts/lab.sh down RUN_ID     destroy every VM of the run and record it
#   (Makefile: `make lab-down RUN=<run id>`; `adlab status` shows the id.)
#
# Run ON THE CONTROLLER, where .env and the secret store live. It needs no ADMIN_PATH: only the
# Proxmox API is used.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_SH="$REPO/terraform/stacks/run/run.sh"
RUNS="${ADLAB_RUNS_DIR:-$HOME/.local/share/adlab/runs}"
PYTHON="${PYTHON:-$REPO/.venv/bin/python}"

die() {
    echo "lab.sh: $*" >&2
    exit 1
}
usage() {
    sed -n '4,5p' "${BASH_SOURCE[0]}" | sed 's/^#  //' >&2
    exit 2
}

[ "$#" -eq 2 ] && [ "$1" = down ] || usage
run_id="$2"
[ -d "$RUNS/$run_id" ] || die "no run '$run_id' in $RUNS"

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

record() { # record STATE...: enter, in order, each state the lifecycle allows from the run's own
    [ -f "$RUNS/$run_id/run.json" ] || return 0 # a run made by hand with run.sh has no record
    "$PYTHON" - "$run_id" "$@" <<'PY'
import sys

from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState, can_transition
from adlab.settings import runs_dir

run_id, *states = sys.argv[1:]
registry = RunRegistry(runs_dir())
with registry.writing() as writer:
    for state in map(RunState, states):
        if can_transition(registry.get(run_id).state, state):
            writer.transition(run_id, state, "scripts/lab.sh down")
PY
}

[ -n "${PROXMOX_VE_API_TOKEN:-}" ] || load_env
record FAILED DESTROYING # a deployed run stops being usable before its VMs go
"$RUN_SH" plan "$run_id" --destroy
"$RUN_SH" apply "$run_id"
record DESTROYED
echo "lab.sh: run '$run_id' destroyed"
