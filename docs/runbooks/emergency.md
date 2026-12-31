# Emergency: close the lab without adlab

Use it when something in the lab reaches what it should not, or a student has to be out now, and the controller or
`adlab` does not answer. If `adlab` works, `adlab vpn revoke <run-id>` and `adlab destroy <run-id>` do the same
and check it.

> **Not rehearsed yet.** The commands and pages were checked against Proxmox 9.3 and the source of OPNsense 26.1.6,
> not on a run. [M1.md](../acceptance/M1.md) says what the rehearsal has to show.

You need one of these, and neither goes through the controller or the tunnel:

- a root shell on the Proxmox node: SSH, *Shell* in its web interface, or its own keyboard;
- the gateway's web interface, on its management address, signed in as `root`.

The examples use the reference lab: node `pve01`, gateway VM 201, controller container 200.

## 1. Cut everything: one command

On the node:

```bash
pvesh create /nodes/pve01/qemu/201/status/stop
```

The gateway is the only way in or out of the lab. The lab's bridge has no network card and gives the node no
address, and gate G2 checks both before every run. With the gateway off, the student's tunnel ends, nothing can
get from one lab segment to another, and nothing in the lab reaches the management network or the Internet. The
lab's machines keep running, and those of one segment still see each other, so go on with step 3.

Nothing else in the house depends on this VM: your own network keeps working.

## 2. Or cut only the student, with the gateway on

In the gateway's web interface, in this order:

1. ***Firewall › Diagnostics › Aliases***: choose `RUN_ALLOWED` and press **Flush**. No new connection gets in.
2. ***Firewall › Diagnostics › States***: search for `10.220.0.10` and press **kill all matched states**. A
   connection that is already open outlives its rule until you do this.
3. Do both again with `ADMIN_OPEN` and `10.220.0.2` if a deployment was under way: that is the controller's way in.

If the pages do not load, the gateway's console does the same. On the node, `qm terminal 201` (Ctrl+O to leave), sign
in, option 8:

```sh
pfctl -t RUN_ALLOWED -T flush; pfctl -k 10.220.0.10
pfctl -t ADMIN_OPEN -T flush; pfctl -k 10.220.0.2
```

To close the tunnel itself, untick ***VPN › WireGuard › Instances › Enable WireGuard*** and press **Apply**.

## 3. Power the run off

Every machine of a run has a tag that starts with `run-`; the gateway, the controller and the templates have none.
On any node:

```bash
list_run_vms() {
  pvesh get /cluster/resources --type vm --output-format json | python3 -c '
import json, sys
for vm in json.load(sys.stdin):
    tags = vm.get("tags", "").split(";")
    if vm["status"] == "running" and any(tag.startswith("run-") for tag in tags):
        print("/nodes/{node}/{id}/status/stop".format(**vm))'
}
list_run_vms                                    # look first
list_run_vms | xargs -r -n 1 pvesh create       # then stop them
```

This is the power button, not a shutdown: a machine that misbehaves is not asked. **Do not delete anything.** The
disks are the evidence, and `adlab destroy` removes them later with its own checks.

## 4. See that it is closed

| Check | How | Closed when |
|---|---|---|
| No machine of a run is on | `list_run_vms` | it prints nothing |
| The gateway is off (step 1) | `pvesh get /nodes/pve01/qemu/201/status/current` | `status` is `stopped` |
| The student's table is empty (step 2) | *Aliases*, `RUN_ALLOWED`, or `pfctl -t RUN_ALLOWED -T show` | no entry |
| No connection of theirs is left (step 2) | *States*, `10.220.0.10`, or `pfctl -s states \| grep 10.220.0.10` | no line |
| The lab has no other way out | `bridge link \| grep vmbr1` and `ip -br addr show vmbr1` | only `tap…` ports, and no IPv4 address |

If the last one fails, the lab was connected to something by hand. Unplug the node from the network and find out what
before you go on.

## 5. Afterwards

1. Write down what you saw and when, before you change anything. Keep the logs: `adlab logs <run-id>` on the
   controller, and *Firewall › Log Files › Plain View* on the gateway.
2. Turn the gateway on if you stopped it: `pvesh create /nodes/pve01/qemu/201/status/start`. It comes up closed: the
   tables that let somebody in live in memory and are empty after a restart.
3. When the controller works again, run `adlab vpn revoke <run-id>`, so that the record says closed too, and
   `adlab status`.
4. `adlab destroy <run-id>`. Never let anybody into that run again, whatever its state says.
5. `adlab doctor`, and `adlab gateway --plan` if somebody touched the gateway. A containment failure is not over
   until gate G2 passes in a new run ([acceptance gates](../acceptance-gates.md)).
6. If the lab reached something it should not have, report it as [SECURITY.md](../../SECURITY.md) says.
