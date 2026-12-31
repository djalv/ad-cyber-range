# The Proxmox host: installation state and hardening

How the lab host was prepared on plan day 5, so it can be rebuilt the same way. The hardware and
the Basic profile are in [ADR-0019](../adr/0019-basic-profile-16gb.md); the installed versions are
in [the support matrix](../support-matrix.md#tested-versions).

## Base installation

- Proxmox VE on **ext4 + LVM-thin** (no ZFS: its ARC competes with the VMs for RAM).
- Static management address on the home LAN (`vmbr0`, VLAN-aware), FQDN in `/etc/hosts`.
- Repositories: `debian.sources` and `pve-no-subscription.sources`; the enterprise ones are
  renamed to `*.sources.disabled`, which apt ignores.
- Time: chrony (the default) must report `System clock synchronized: yes`.
- KSM: `ksmtuned` active; it starts sharing pages when memory gets tight.
- Kernel module `wireguard` loaded at boot (`/etc/modules-load.d/wireguard.conf`, day 10): the
  controller's container uses the host's kernel and cannot load modules itself.

Upgrade with `apt update && apt full-upgrade`, then reboot when `/run/reboot-required` exists and
check `uname -r` against `proxmox-boot-tool kernel list`.

## Turning the host off

Ask it to stop, and cut the power only when it has:

```bash
adlab status              # on the controller: no operation under way
ssh adlab-pve poweroff    # or press the power button once, without holding it
```

Proxmox then stops its guests, the gateway last because it starts first, and may wait up to three minutes for each. The
host is off when its light goes out. After the next start, this says whether the last stop was a clean one:

```bash
journalctl -b -1 -n 1     # "Journal stopped", or whatever the host was doing when the power went away
```

A cut can lose what the last seconds wrote: Terraform's state in the middle of a deployment, the gateway's
configuration, or the thin pool that holds every disk. If the power goes out by itself, the host needs a UPS.

## Changing access remotely without locking yourself out

Every change that can cut off SSH or the web UI is applied with a **rollback timer armed first**,
then tested from a new connection, and only then made permanent:

```bash
systemd-run --unit=adlab-rollback --on-active=180 <command that undoes the change>
# apply the change, then test from a NEW session (and from the web UI)
systemctl stop adlab-rollback.timer   # only after every test passed
```

If the change locks you out, the timer undoes it three minutes later. Keep physical console
access available regardless.

## The lab bridge

`adlab install` prepares the rest of the host through the API, but not the lab's bridge: the API cannot say
`ipv6-addrgen off`, nor arm a rollback ([ADR-0034](../adr/0034-the-installer-applies-an-approved-plan.md)).
Copy the script to the Proxmox host and run it there as root:

```bash
bash lab-bridge.sh           # shows what it would add
bash lab-bridge.sh --apply   # adds vmbr1, with the 3-minute rollback armed first
bash lab-bridge.sh --keep    # from a NEW session: keeps it
```

It adds `vmbr1` to `/etc/network/interfaces` and brings up that interface alone: the management bridge is not
reloaded. If the bridge has an address, or would get one, the script says so and the rollback takes it away.
It refuses to start if `vmbr1` exists, or if the host has network changes that nobody applied yet.

## SSH: keys only

`/etc/ssh/sshd_config.d/10-adlab-hardening.conf` (the main file includes this directory before its
own `PermitRootLogin yes`, and OpenSSH keeps the first value it reads):

```text
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
```

Apply with `sshd -t && systemctl reload ssh` (a reload keeps open sessions). Install your public
key **before** this, and check that a password attempt fails with
`Permission denied (publickey)`. The web UI still signs in through PAM.

## Datacenter firewall

`/etc/pve/firewall/cluster.fw`:

```text
[OPTIONS]
enable: 1
policy_in: DROP
policy_out: ACCEPT

[IPSET management]
192.168.1.0/24

[RULES]
IN ACCEPT -source +management -p icmp -log nolog
```

The `management` IPSet gets the web UI (8006), SSH (22) and the console ports automatically;
everything else inbound is dropped. Here it is the whole home LAN, by the maintainer's choice;
on a shared network, list only your own machines. Write it with `enable: 0`, run
`pve-firewall compile` to catch mistakes, then arm the rollback with `pve-firewall stop` and
switch to `enable: 1`.

Verification from another machine on the LAN: 22, 8006 and 3128 answer, ping replies, and a port
that listens but is not management, such as rpcbind (111), no longer answers.
