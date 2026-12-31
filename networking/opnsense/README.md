# OPNsense: the containment gateway

The permanent boundary between the lab and everything else (ADR-0007, ADR-0008). It is never
rebuilt by a run. Built on plan day 8; its addresses follow
[ADR-0020](../../docs/adr/0020-lab-addressing-plan.md) and the
[network plan](../../docs/network-plan.md). The filtering policy is
[policy.reference.md](./policy.reference.md) (day 9).

## As built

| Item | Value |
|---|---|
| VM | 201 `opnsense` on `pve01`: 2 vCPU, 1.5 GB without ballooning, 16 GB, UFS, onboot first |
| Version | OPNsense 26.1.6_2 (FreeBSD 14.3) |
| Hostname | `opnsense.neto-lab.lan` |
| WAN | `vtnet0` on `vmbr0`, 192.168.1.241/24, gateway 192.168.1.1, IPv4 only |
| LAB_CLIENT | `vtnet1_vlan10` on `vmbr1`, 10.29.10.1/24, no DHCP server |
| LAB_SERVER | `vtnet1_vlan20` on `vmbr1`, 10.29.20.1/24, no DHCP server |
| LAB_IDENTITY | `vtnet1_vlan30` on `vmbr1`, 10.29.30.1/24, no DHCP server |
| IPv6 | Not allowed anywhere |
| Management | Web UI (443) and SSH (22, keys only) listen on the WAN address only; anti-lockout off |
| WAN rules | Pass TCP 443 and 22 from the WAN subnet to the firewall, and UDP 51820 (WireGuard, day 10), all with `reply-to` disabled |
| Lab rules | Default deny on the `LAB` group (VLANs 10, 20, 30), day 9: [policy.reference.md](./policy.reference.md) |
| WireGuard | Instance `adlab` (`wg0`), 10.220.0.1/24, peers `admin-controller` and `student`, day 10: [networking/wireguard](../wireguard/README.md) |
| Tunnel rules | On the `wireguard` group; both ways in are closed until the engine opens one ([ADR-0029](../../docs/adr/0029-the-engine-opens-access-through-two-tables.md)) |
| API | User `adlab-engine`, no password, twelve URLs ([`api-access.php`](./api-access.php)) |
| Outbound NAT | Manual, with no rules |
| DNS and DHCP | None: Unbound and dnsmasq are off; the gateway resolves through the home router |
| NTP | `ntpd` syncs from the OPNsense pool and serves the lab gateways |
| Root password | Generated on the controller, stored as `OPNSENSE_ROOT_PASSWORD` in its secret store |
| Configuration backup | `config.xml`, age-encrypted, in the controller's secret store (`backups/`), taken after every change |

The WAN rules admit the whole home LAN, as the maintainer chose for Proxmox; narrow the source to
specific hosts on a shared network.

## How it was built (and the traps on the way)

1. **Create the VM with the WAN NIC's link down** (`qm set 201 --net0 …,link_down=1`). The
   installer's live system assigns interfaces on its own, and its default LAN is
   **192.168.1.1/24 with a DHCP server**. On day 8 it put that LAN on the home network: the
   server's and the controller's ARP entries for the router were overwritten until the link was
   cut. Bring the link up only once the WAN has its static address.
2. **Give the VM 3 GB for the install, then return it to 1.5 GB.** Copying the live system to
   disk needs about 3000 MB; the installer warns below that.
3. **Install (UFS)**: ZFS's cache would compete for the budgeted RAM.
4. **Console menu, option 1:** VLANs 10, 20 and 30 on `vtnet1`; WAN `vtnet0`; LAN, OPT1 and OPT2
   on the three VLANs. **Option 2:** the WAN static address with the router as gateway and DNS,
   no DHCP or IPv6 on any interface, no DHCP server on the lab VLANs.
5. **[`bootstrap.php`](./bootstrap.php)** (run once from the console, with the root keys filled
   in) sets the hostname and interface names, unticks "Block private/bogon networks" on the WAN
   (the WAN *is* an RFC 1918 network), makes the web UI and SSH listen on the WAN only, turns off
   the anti-lockout rule (the LAN is a lab VLAN), enables keys-only SSH and adds the two WAN
   rules. It was delivered as a small ISO attached to the VM, so nothing needed the network.
6. **`reply-to` must be off on the WAN management rules** (`disablereplyto`, which the script now
   sets). OPNsense routes replies to traffic arriving on a WAN back through the WAN gateway; here
   the clients share the WAN subnet, so the replies went to the home router, which dropped them,
   and connections hung after the handshake. On day 8 a capture on `vmbr0` showed the replies
   addressed to the router's MAC, and the flag was added afterwards.
7. **Reboot after changing the WAN from DHCP to static** if the box booted in DHCP mode: a
   leftover `dhclient` replaced 192.168.1.241 with a leased address once the link came up.

Check the result from the LAN: `https://192.168.1.241` answers, `ssh root@192.168.1.241` works
with a key and refuses passwords, `sockstat -4l` shows 22 and 443 only on 192.168.1.241 and
127.0.0.1, and the router's MAC is still the one behind 192.168.1.1. Verify the SSH host key
against the console (`ssh-keygen -lf /conf/sshd/ssh_host_ed25519_key.pub`) before trusting it.

This is how VM 201 was made. A new gateway needs none of it: see the next section.

## A new gateway from the image

The official image, verified; one CD with everything that differs between two installations; and
no configuration typed by hand (plan day 51). Terraform keeps the VM in a stack and a state of its
own ([`terraform/stacks/gateway`](../../terraform/stacks/gateway)), which no run command reads.

**It is for a host without a gateway.** With VM 201 in place, `terraform apply` fails because the ID
is taken, and `build_media.py` refuses because the store already has a root password.

1. **On the Proxmox host: the image.** `scripts/opnsense-image.sh` downloads it and checks its
   SHA-256 and OPNsense's signature against [the public key in this directory](./OPNsense-26.1.pub).
2. **On the controller: the CD.** It has a random root password (only its hash; the password goes to
   the secret store), a new certificate and new SSH host keys.

   ```bash
   networking/opnsense/build_media.py --address 192.168.1.241/24 --router 192.168.1.1 \
     --hostname opnsense --domain neto-lab.lan --admin-key ~/.ssh/id_ed25519.pub ~/gateway
   scp ~/gateway/gateway-config.iso root@pve01:/var/lib/vz/template/iso/
   ```

3. **The VM, off and unplugged.** The credentials are an administrator's, in the environment and for
   this only: the engine's token has no rights on the management bridge.

   ```bash
   cd terraform/stacks/gateway
   terraform init -backend-config="path=$HOME/.local/share/adlab/gateway/terraform.tfstate"
   terraform apply -var node_name=pve01 -var wan_mac=BC:24:11:xx:xx:xx -var lab_mac=BC:24:11:xx:xx:xx
   ```

4. **On the host: the first boot.** Start the script right after the VM. It answers OPNsense's
   importer on the serial console, and says so if the configuration did not get in. It is one file and
   needs only Python: copy it to the host.

   ```bash
   qm start 201 && python3 first_boot.py /var/run/qemu-server/201.serial0
   ```

   **If it fails, stop the VM and do not plug it in**: it may be running the image's configuration,
   with a known password and a DHCP server on 192.168.1.1. Start again from step 3.
5. **Plug it in:** the same `terraform apply` with `-var is_configured=true`. It also takes the CD
   out.
6. **From the controller:** `~/gateway/known_hosts` has the host keys, so the first connection is
   already verified. Check that `ifconfig` shows the two MAC addresses on `vtnet0` and `vtnet1`. Then
   run `adlab gateway` and `api-access.php`, as the sections below say.
   A new gateway has not written its configuration to the disk yet. Run `sync` on it and wait a minute
   before anything may cut its power: without that it comes back with the image's own configuration, whose
   LAN is 192.168.1.1.
7. **Back up** `config.xml` ([backups](../../docs/guides/backups.md)), install `gateway.pem` as
   `OPNSENSE_CERTIFICATE`, and delete both copies of the ISO: it holds private keys.
8. **Run G2** before any lab.

If the network path is ever lost, the way in is `qm terminal 201` on the host, with the root password
from the store. The student never reaches the host.

Steps 1, 2, 4 and 6 were rehearsed on 2026-12-27 with a disposable gateway on `pve01`
([record](../../docs/acceptance/2026-12-27-gateway-from-image.md)). The stack of steps 3 and 5 was only
tested against an imitation of Proxmox.

## The policy and the tunnel (day 52)

`adlab gateway` makes the policy of [policy.reference.md](./policy.reference.md) and the
[tunnel](../wireguard/README.md), or shows how the gateway differs from them. It replaces the scripts of days 9
and 10, and [ADR-0036](../../docs/adr/0036-the-gateways-policy-is-a-transaction.md) has the reasons.

It runs on the controller, with your own SSH key: sign in with `ssh -A`, so the key stays on your machine. The
controller needs the gateway's host key once. Compare its fingerprint with the one on the gateway's console
(`ssh-keygen -lf /conf/sshd/ssh_host_ed25519_key.pub`) before you accept it.

```sh
ssh -A adlab-ctl
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"    # in the repository's directory
adlab gateway --plan               # shows the plan and its id, changes nothing
adlab gateway                      # shows it, asks, and applies it
adlab gateway --approve PLAN_ID    # applies that plan, and refuses if the gateway changed since
adlab gateway --controller-key KEY # a new gateway: the output of `wg pubkey` on the controller
adlab gateway --restore            # undoes a change that stopped half-way
```

- **Destroy the active run first.** Its containment was tested with the policy as it is.
- **Keep the console open** (`qm terminal 201` on the host) while a plan is applied. It touches neither the
  interfaces nor the two management rules of the WAN, but it reloads everything.
- From the first change until the result has been read back, the rules that let somebody into the lab are
  disabled on the gateway. If anything stops, they stay so, and `adlab deploy` refuses until you run
  `adlab gateway` again or `--restore`.
- `blocked:` with "other settings" means that somebody changed an object by hand that this installation never
  marked. It is not corrected: look at it in the web UI, then delete it or make it right.
- `note:` is something the policy does not know. Remove it by hand if nobody needs it.
- Every change leaves an encrypted copy of the `config.xml` before it in the store's `backups/`, and a line for
  each phase in `gateway/changes.jsonl`, next to the runs.

Traps of the new rule model (*Firewall › Rules [new]*), which [`gateway.php`](./gateway.php) handles: an
interface group is not a valid rule interface until it is registered (`configctl interface invoke
registration`), and the models remember which aliases, peers and interfaces they accept, so each kind of
object is saved by a process of its own. The day 8 management rules on the WAN are still legacy rules.

**[`admin-path.php`](./admin-path.php)** `on|off|status` opens and closes ADMIN_PATH by hand; it lives in
`/root` on the gateway.

## The engine's API user

[`api-access.php`](./api-access.php) creates the user `adlab-engine`, its privilege and the small
endpoint it uses for the student's peer ([`StudentController.php`](./StudentController.php)). It needs
the policy, so run `adlab gateway` first. The key and its secret go straight into the
controller's secret store and are never displayed. From a machine that reaches both:

```sh
scp networking/opnsense/{api-access,StudentController,admin-path}.php adlab-opn:/root/
ssh adlab-opn 'php /root/api-access.php' | ssh adlab-ctl '
  for name in OPNSENSE_API_KEY OPNSENSE_API_SECRET; do
    IFS= read -r value; printf "%s\n" "$value" | adlab-secrets set "$name"
  done'
```

On the controller, save the gateway's certificate, compare its fingerprint with the one in the web
interface (*System › Trust › Certificates*), and add both settings to `.env`:

```sh
openssl s_client -connect 192.168.1.241:443 </dev/null 2>/dev/null |
  openssl x509 -out /root/.config/adlab/opnsense.pem
openssl x509 -in /root/.config/adlab/opnsense.pem -noout -fingerprint -sha256 -enddate
```

```ini
OPNSENSE_URL=https://192.168.1.241
OPNSENSE_CERTIFICATE=/root/.config/adlab/opnsense.pem
```

A gateway installed before plan day 62 lacks the call that counts what was blocked from the student, and
`adlab report` then says that the scope is UNKNOWN. Copy the files and run the script again.

Run the script again to replace the key. To take the access away, delete the user in *System › Access
› Users*. An upgrade of OPNsense keeps both files, which belong to no package; if a deployment cannot
open ADMIN_PATH after one, look at the endpoint first.

To let a student into a lab the engine did not deploy, fill the table by hand and empty it afterwards:

```sh
pfctl -t RUN_ALLOWED -T add 10.29.10.0/24 10.29.20.0/24 10.29.30.0/24
pfctl -t RUN_ALLOWED -T flush && pfctl -k 10.220.0.10
```
