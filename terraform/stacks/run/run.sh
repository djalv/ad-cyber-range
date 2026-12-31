#!/usr/bin/env bash
# Drive one run's Terraform (plan day 19). Each run has its own directory outside the repository,
# ~/.local/share/adlab/runs/<run_id>/ (mode 0700): its definition, state, saved plan and provider
# data. Every change goes plan -> summary -> apply of that saved plan, never a bare apply.
#
#   run.sh new     RUN_ID DEFINITION.json   create the run's directory, copy the definition in
#   run.sh plan    RUN_ID [--destroy]       save a plan (or a destruction plan), print a summary
#   run.sh apply   RUN_ID                   apply the saved plan, then delete it
#   run.sh output  RUN_ID                   the run's VMs (no secret)
#   run.sh inventory RUN_ID                 write the run's Ansible inventory and credentials files
#
# On the controller, with the environment loaded first:
#   set -a; . /root/ad-cyber-range/.env; set +a; eval "$(adlab-secrets env)"
set -euo pipefail

STACK="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNS="${ADLAB_RUNS_DIR:-$HOME/.local/share/adlab/runs}"
PLUGIN_CACHE="$HOME/.cache/terraform-plugins"
umask 077 # the state, the plan and the definition are readable by their owner only

die() {
    echo "run.sh: $*" >&2
    exit 1
}
usage() {
    sed -n '6,10p' "${BASH_SOURCE[0]}" | sed 's/^#  //' >&2
    exit 2
}

[ "$#" -ge 2 ] || usage
cmd="$1"
run_id="$2"
[[ "$run_id" =~ ^[a-z0-9][a-z0-9-]{2,62}$ ]] || die "invalid run id '$run_id'"
dir="$RUNS/$run_id"
definition="$dir/run.auto.tfvars.json"
plan="$dir/plan.tfplan"

tf() {
    TF_DATA_DIR="$dir/.terraform" TF_PLUGIN_CACHE_DIR="$PLUGIN_CACHE" TF_IN_AUTOMATION=1 \
        terraform -chdir="$STACK" "$@"
}

need_run() {
    [ ! -f "$dir/confidential.age" ] ||
        die "adlab sealed the files of '$run_id'; see docs/guides/command-line.md, What stays of a run"
    [ -f "$definition" ] || die "no run '$run_id' (run.sh new $run_id DEFINITION.json)"
    : "${PROXMOX_VE_ENDPOINT:?load the controller .env}"
    : "${PROXMOX_VE_API_TOKEN:?load the secret store: eval \"\$(adlab-secrets env)\"}"
    mkdir -p "$PLUGIN_CACHE"
    tf init -input=false -no-color -backend-config="path=$dir/terraform.tfstate" >"$dir/init.log" ||
        die "terraform init failed; see $dir/init.log"
}

# The operator's summary of a saved plan, from `terraform show -json`: one line per VM it touches.
summary() {
    tf show -json "$plan" | python3 -c '
import json, sys

plan = json.load(sys.stdin)
rows, others, ram = [], {}, 0
for rc in plan.get("resource_changes", []):
    acts = rc["change"]["actions"]
    act = "REPLACE" if set(acts) == {"create", "delete"} else acts[0]
    vm = rc["type"] == "proxmox_virtual_environment_vm"
    if vm and act != "delete":
        ram += rc["change"]["after"]["memory"][0]["dedicated"]
    if act in ("no-op", "read"):
        continue
    if not vm:
        others[act] = others.get(act, 0) + 1
        continue
    v = rc["change"]["before"] if act == "delete" else rc["change"]["after"]
    role = next((t[5:] for t in v.get("tags") or [] if t.startswith("role-")), "?")
    # No cloud-init settings: the engine takes the drive out once the VM is configured.
    boot = (v.get("initialization") or [{}])[0].get("ip_config")
    addr = boot[0]["ipv4"][0]["address"] if boot else "-"
    rows.append((act, v["vm_id"], v["name"], role, v["node_name"], v["network_device"][0]["vlan_id"],
                 addr, v["cpu"][0]["cores"], v["memory"][0]["dedicated"]))
head = ("action", "vm_id", "name", "role", "node", "vlan", "address", "vCPU", "RAM MiB")
fmt = "{:<8} {:>5}  {:<15} {:<12} {:<6} {:>4}  {:<16} {:>4} {:>7}"
print(fmt.format(*head))
for r in sorted(rows, key=lambda r: r[1]):
    print(fmt.format(*r))
counts = {}
for r in rows:
    counts[r[0]] = counts.get(r[0], 0) + 1
print("VMs: " + (", ".join(f"{n} to {a}" for a, n in sorted(counts.items())) or "no change"))
print(f"RAM of the run after this plan: {ram} MiB ({ram / 1024:.2f} GiB)")
if others:
    print("Other resources: " + ", ".join(f"{n} to {a}" for a, n in sorted(others.items())))
if "REPLACE" in counts:
    print("WARNING: REPLACE destroys a VM and creates it again.")
'
}

case "$cmd" in
new)
    source_file="${3:-}"
    [ -f "$source_file" ] || usage
    [ ! -e "$dir" ] || die "run '$run_id' already exists in $dir"
    python3 -c 'import json, sys; sys.exit(json.load(open(sys.argv[1])).get("run_id") != sys.argv[2])' \
        "$source_file" "$run_id" || die "the definition's run_id is not '$run_id'"
    mkdir -p "$dir"
    install -m 600 "$source_file" "$definition"
    echo "run '$run_id' created in $dir"
    ;;
plan)
    need_run
    mode=()
    [ "${3:-}" = "--destroy" ] && mode=(-destroy)
    # The readable plan goes to a file: sensitive values are masked in it.
    tf plan -input=false -no-color "${mode[@]}" -var-file="$definition" -out="$plan" >"$dir/plan.txt" ||
        die "terraform plan failed; see $dir/plan.txt"
    summary
    echo "Saved plan: $plan (full text: $dir/plan.txt). Apply it with: run.sh apply $run_id"
    ;;
apply)
    need_run
    [ -f "$plan" ] || die "no saved plan: run.sh plan $run_id first"
    tf apply -input=false -no-color "$plan"
    rm -f "$plan" "$dir/plan.txt"
    # After a destruction the state is empty, but its backup and the Ansible files still hold the
    # run's passwords. A scenario role keeps what it draws for the run in <scenario>-secrets.yml;
    # a file left here would give the next run the same secret.
    if [ -z "$(tf state list)" ]; then
        rm -rf "$dir/secrets"
        rm -f "$dir/terraform.tfstate.backup" "$dir/inventory.yml" "$dir"/*-secrets.yml
        echo "run '$run_id' holds no resource; its state backup, Ansible files and passwords were removed"
    fi
    ;;
output)
    need_run
    tf output -no-color vms
    ;;
inventory)
    need_run
    # The outputs, passwords included, go straight from Terraform to the two files; nothing is
    # printed. inventory.yml holds no secret; secrets/credentials.yml (0600) holds the passwords.
    tf output -json | python3 "$STACK/inventory.py" "$dir"
    ;;
*)
    usage
    ;;
esac
