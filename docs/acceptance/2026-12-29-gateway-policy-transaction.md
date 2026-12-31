# The gateway's policy as a transaction (day 52)

**Result: PASS**, on a disposable gateway (2026-12-29) and on the [live one](#the-live-gateway) (2026-12-31).

**Where:** on `pve01`, a disposable QEMU process with the verified image and a generated configuration, as on
[day 51](./2026-12-27-gateway-from-image.md). Its WAN card was on a private network inside QEMU that reaches
nothing, its lab card on a hub with nobody else. The secret store was an imitation. VM 201, the bridges and the
real store were not touched. Everything was deleted at the end.

**What:** `adlab gateway` from the laptop, over SSH with the host key verified, against OPNsense 26.1.6_2. The
gateway in use was imitated with the scripts of days 9 and 10, which made the same objects and the same plan.

| Check | Observed |
|---|---|
| A new gateway | Everything made in 13 s; the student's peer is not in WireGuard; a second run changes nothing |
| The gateway in use | 31 objects adopted in 13 s; the loaded rules are the same before and after, labels included |
| A second run (I-03) | `nothing to change`; `config.xml` has the same SHA-256 |
| 26 interruptions | See below: no way in opened again, and one more run finished each of them |
| Nobody comes back | OPNsense went back to the closed rules by itself after its minute; still closed after 75 s |
| `--restore`, with that rollback still waiting | Same configuration and rules as before the change, and still so 70 s later |
| An unmarked alias with other settings | The plan was blocked, and the alias not touched |
| A marked rule changed to let the lab out, and a leftover alias | Both in the plan; repaired and removed |
| pf turned off by hand | In the plan; on again afterwards |
| A restart | Same rules; both tables empty; nothing to change |
| The power fails right after the command ends | The new policy is there; nothing to change |

## The interruptions

Before each one the rules and both tables let a student and the controller in. A watcher on the gateway read
the rules and tables about three times a second. The connection was cut, the program killed with `kill -9`, or
the machine reset, at these moments:

| Phase | Lost | Cases |
|---|---|---|
| Protection | connection, program and power, 0.3 to 1.3 s into it | 7 |
| Configuration | connection or program, at each kind of object | 4 |
| Application | connection, program and power, 0.5 to 2.2 s into it | 6 |
| Verification | connection, before reading back and around the confirmation | 3 |
| Release | connection, program and power, 0.4 to 1.2 s into it, and before the last reading | 6 |

In the release the rules may already be loaded again. The tables are empty then, and the engine refuses to fill
them until the change is settled.

## What it found

Four things that no imitation had shown. The first three are fixed, and all 26 cases were run again with the
final program.

1. **The aliases' tables are filled after the reload answers.** The verification read them too early and
   stopped, with the lab closed.
2. **A rollback left waiting by one attempt got in the way of the next** for up to a minute, and could have
   undone a `--restore`. Each attempt now calls it off first.
3. **A finished change was not on the disk yet.** A power cut in the next half minute brought the old policy
   back without a word. A step now answers only once the configuration is on the disk.
4. **A new gateway that loses power in its first minute comes back with the image's own configuration**, whose
   LAN is 192.168.1.1. The [guide](../../networking/opnsense/README.md) says what to do.

## The live gateway

VM 201, on 2026-12-31, from the controller with the maintainer's key lent by `ssh -A`. No run was active, and the
plan was the one the maintainer had seen two days before, with the same id.

| Check | Observed |
|---|---|
| The gateway's host key | The same fingerprint on the gateway, on the laptop that checked it on day 8, and as offered to the controller |
| Plan `fb04f4321ee2` | 31 objects adopted in 10 s; nothing created, changed or removed |
| Loaded rules, NAT and interfaces | Identical before and after, and again once OPNsense's rollback minute was over |
| A second run (I-03) | `nothing to change`; `config.xml` has the same SHA-256 |
| The backup | It decrypts to the SHA-256 that `config.xml` had before the change |
| Ways in | Both tables empty; only the controller's peer is in WireGuard, until the next `adlab vpn export` |
| `adlab doctor` | Everything passes |

`policy.php` and `wireguard.php` were deleted from the gateway; they matched the versions in this repository's
history. Three aliases of an older policy (ADMIN_CONTROLLER, VPN_ADMIN and RUN_SCOPE) are only noted by the plan.

**Not covered:** traffic between the lab's segments and from a real peer. Gate G2 tests that in the next
deployment, before anyone is let in.
