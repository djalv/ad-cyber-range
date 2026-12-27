# A new gateway from the official image (day 51)

**Result: PASS**, for the image, the generated configuration, the first boot and the base scripts. The
Terraform stack was not applied to a real Proxmox.

**Where:** on `pve01`, a disposable QEMU process, not a Proxmox VM. Its WAN card was on a private network
inside QEMU that reaches nothing, its lab card on a hub with nobody else, and its secrets went to an
imitation of the store. VM 201, the bridges and the real store were not touched. Everything was deleted at
the end.

**What:** OPNsense 26.1.6 nano, from `scripts/opnsense-image.sh`; a CD from `build_media.py`.

| Check | Observed |
|---|---|
| The image | Checksum in the signed list; both signatures valid with the key in the repository |
| First boot with the CD | `Restoring config.xml...done`, `Restoring sshd...done`; came up as 26.1.6_2 with the generated host name, addresses and VLANs |
| First boot with no CD | `first_boot.py` failed and said to keep the cards unplugged; OPNsense stayed in its importer |
| SSH | The host key was the one generated beforehand; the key got in, passwords are not offered |
| Web UI | `root` with the password `opnsense`: refused; with the generated password: accepted |
| Certificate | Valid for the address and the name in `gateway.pem`; refused for another name |
| Cards | `vtnet0` and `vtnet1` have the MAC addresses of the first and the second card |
| Rules before `policy.php` | SSH and HTTPS from the WAN subnet to the gateway; nothing for the lab; no NAT |
| `wireguard.php`, `policy.php` | Exit 0, twice; `LAB_NETS` is the three segments; both ways in closed; Unbound and dnsmasq stopped |
| `api-access.php` | **Failed the first time**: it called `posix_isatty`, which OPNsense's PHP does not have. Fixed; it refuses a terminal and makes a new key each time |
| The engine's adapter | `networking/opnsense.py` opened and closed ADMIN_PATH, authorized and revoked a student; the replaced key got 401 |
| Reboot | Same rules, tables and configuration; both ways in closed |

**Not covered:** `terraform apply`, a second machine on the lab's side (G2 does that on a real gateway), and
an administrator following the guide from the start.
