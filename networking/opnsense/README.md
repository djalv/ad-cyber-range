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
| WAN rules | Pass TCP 443 and 22 from the WAN subnet to the firewall, `reply-to` disabled |
| Lab rules | Default deny on the `LAB` group (VLANs 10, 20, 30), day 9: [policy.reference.md](./policy.reference.md) |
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

## The lab policy (day 9)

8. **[`policy.php`](./policy.php)** (run as root on the gateway, any number of times) applies the
   default-deny policy described in [policy.reference.md](./policy.reference.md): it removes the
   installer's "allow LAN to any" rules, sets outbound NAT to manual with no rules, turns off
   Unbound and dnsmasq, and writes the aliases, the `LAB` interface group and the eight rules.
   Copy it over and run it behind a rollback timer: `daemon -f` (without `-f` the timer holds
   the SSH session open until it fires).

Two traps of the new rule model (*Firewall › Rules [new]*), both handled by the script: an
interface group is not a valid rule interface until it is registered
(`configctl interface invoke registration`), and the rule fields cache the aliases and
interfaces they accept, so the rules are written by a second PHP process after the aliases and
the group are saved. The day 8 management rules on the WAN are still legacy rules.
