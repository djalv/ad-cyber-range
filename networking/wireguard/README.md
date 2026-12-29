# WireGuard: the way into the lab

The only path from outside the lab to its segments (ADR-0005, ADR-0020). WireGuard
**authenticates** a peer; the stateful rules on OPNsense **authorize** what it may reach. A
peer's `AllowedIPs` decides what it routes into the tunnel, never what it may reach. Built on
plan day 10; the rules are in [the policy](../opnsense/policy.reference.md#the-tunnel).

## As built

| Item | Value |
|---|---|
| Instance | `adlab` on OPNsense (device `wg0`), UDP **51820** on the WAN address 192.168.1.241 |
| Tunnel | 10.220.0.0/24, the gateway at 10.220.0.1 |
| Who may connect | The home LAN: one WAN rule passes UDP 51820 from the WAN subnet, `reply-to` disabled |
| Gateway key | Generated on the gateway by [`adlab gateway`](../opnsense/README.md#the-policy-and-the-tunnel-day-52); the private key stays in its `config.xml` |
| Preshared keys | None yet |

| Peer | Tunnel address | Key generated on | May reach |
|---|---|---|---|
| `admin-controller` | 10.220.0.2/32 | The controller (`adlab-ctl`) | SSH, WinRM (5985/5986) and ping on `LAB_NETS`, **only while ADMIN_PATH is open** |
| `student` | 10.220.0.10/32 | A throwaway test client on day 10; Kali from day 12 | `RUN_ALLOWED`, any protocol: the segments of the run that is open to them |

A peer never leaves its own `/32`: WireGuard drops any packet whose source is not in the peer's
allowed IPs, so the student cannot claim the admin address (tested on day 10).

## Keys

Each side generates its own key pair, and only public keys travel. `wg show wg0 public-key` prints the
gateway's. Private keys are never typed, copied, displayed or committed.

To replace a peer's key after a suspected leak, generate the new pair on the client. The controller's goes
in with `adlab gateway --controller-key KEY`, the student's with `adlab vpn export RUN_ID --public-key KEY`. The
old key stops working at once. On a new gateway the student's peer is disabled, with a key nobody holds.

## The controller's tunnel

`/etc/wireguard/wg-adlab.conf` on `adlab-ctl`, brought up at boot by `wg-quick@wg-adlab`. It
holds no secret: the private key is `/etc/wireguard/wg-adlab.key` (mode 600).

```ini
[Interface]
Address = 10.220.0.2/32
PostUp = wg set %i private-key /etc/wireguard/wg-adlab.key

[Peer]
# OPNsense, instance adlab (wg0)
PublicKey = <the gateway's public key>
Endpoint = 192.168.1.241:51820
AllowedIPs = 10.29.10.0/24, 10.29.20.0/24, 10.29.30.0/24
PersistentKeepalive = 25
```

The tunnel is always up, but it reaches nothing until **ADMIN_PATH** is opened on the gateway:

```sh
php admin-path.php on      # on OPNsense: SSH, WinRM and ping from 10.220.0.2 to the lab
php admin-path.php off     # closes it and kills the controller's open connections
php admin-path.php status
```

`adlab deploy` does the same through the OPNsense API and closes it however the deployment ends. By
hand, open it only while configuring a run, and close it afterwards. Emptying the table alone would
not be enough: pf keeps the states of open connections, so `off` also kills the controller's.

The controller is an LXC container and uses the host's kernel module. `pve01` loads `wireguard` at
boot (`/etc/modules-load.d/wireguard.conf`); if `wg-quick` fails in the container, check
`lsmod | grep wireguard` on the host.

## The student's tunnel

[`peer.example.conf`](./peer.example.conf) is the shape of a student configuration: split tunnel
to the run's segments, never `0.0.0.0/0`, no DNS until a domain controller exists. Kali takes
over the `student` peer on day 12 with a key pair generated inside it.

Even a client that routes everything into the tunnel gets nothing more: the day 10 test client
used `AllowedIPs = 0.0.0.0/0, ::/0` on purpose, and the gateway still blocked management, the
gateway itself, the other peer, the reserved segments, the Internet and IPv6
([N-01](../../docs/acceptance/2026-11-28-n01-day10-wireguard.md)).
