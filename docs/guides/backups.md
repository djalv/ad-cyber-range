# Backups

What the lab must not lose, where each copy lives, and the Sunday routine that refreshes them.
The scenario VMs are never backed up: they are rebuilt from code (ADR-0013). Nothing here goes
into the repository.

## What and where

| What | Encrypted copy | Taken |
|---|---|---|
| The secret store (`secrets.env.age`: the Proxmox tokens, the OPNsense root password) | Already age-encrypted, on the controller in `/root/.config/adlab/` | When a secret changes |
| OPNsense `config.xml` (the gateway's whole configuration, its WireGuard key included) | `backups/opnsense-config-<date>-<day>.xml.age` in the store | By `adlab gateway` before each change it makes (`opnsense-config-<time>`); by hand after any other change |
| The host's own configuration: `/etc/network/interfaces`, `/etc/hosts`, the Proxmox firewall, storages, users, roles and ACLs (`user.cfg`: no token secrets, those are in `priv/`), the SSH hardening, the module list, and the configs of LXC 200 and VMs 201, 208 and 209 | `backups/pve01-host-config-<date>-<day>.tar.age` in the store | Weekly, and after a change to the host |
| The installation file (`installation.yaml`: the nodes, their templates and the machines no run may reach), without which no run can be planned | `backups/installation-<date>-<day>.yaml.age` in the store | After a change to it |
| What describes the installation: `installation.yaml`, every `run.json` and the image catalog, in one JSON object of file names and contents | `backups/platform-<time>.json.age` in the store | By `adlab upgrade`, before it changes any of them |
| **The age identity** (`age-identity.txt`) | **Not in any of these**: in the maintainer's password manager | Once |
| The instructor's identity (`instructor-identity.txt`, made by the first `adlab deploy`), which opens the answer keys of the runs | The same. Losing it costs only the answer keys of the runs so far | Once |
| The store as a whole | `pve01:/root/adlab-backups/adlab-store-<date>-<day>.tar` (only ciphertext) | Weekly |

Without the age identity every copy is unreadable, which is the point; that is also why it lives
apart from them. Keys that are cheap to replace are not backed up: the controller's WireGuard key
(`/etc/wireguard/wg-adlab.key`) and the tokens can be regenerated (see
[networking/wireguard](../../networking/wireguard/README.md) and
[the automation accounts](./proxmox-automation-account.md)).

The copy on `pve01` survives the loss of the controller container, not of the host's disk. An
off-host copy (an external drive, another machine) is the maintainer's to keep, and it
should hold ciphertext only.

## The Sunday routine

Run from a machine with the `adlab-*` SSH aliases (the commands move ciphertext only; nothing is
decrypted on the way):

```bash
d=$(date +%Y%m%d)-dNN    # the review's plan day

# 1. The gateway's config.xml, if it changed since the newest backup
ssh adlab-opn 'sha256 -q /conf/config.xml'
ssh adlab-opn 'cat /conf/config.xml' | ssh adlab-ctl "cd /root/.config/adlab && umask 077 &&
  age -r \"\$(age-keygen -y age-identity.txt)\" -o backups/opnsense-config-$d.xml.age"

# 2. The host's configuration
ssh adlab-pve 'tar -C / -cf - etc/network/interfaces etc/hosts etc/pve/firewall etc/pve/storage.cfg etc/pve/user.cfg \
  etc/ssh/sshd_config.d/10-adlab-hardening.conf etc/modules-load.d/wireguard.conf \
  etc/pve/lxc/200.conf etc/pve/qemu-server/201.conf' |
  ssh adlab-ctl "cd /root/.config/adlab && umask 077 &&
  age -r \"\$(age-keygen -y age-identity.txt)\" -o backups/pve01-host-config-$d.tar.age"

# 3. The installation file, if it changed
ssh adlab-ctl "cd /root/.config/adlab && umask 077 &&
  age -r \"\$(age-keygen -y age-identity.txt)\" -o backups/installation-$d.yaml.age installation.yaml"

# 4. The store, out of the container
ssh adlab-ctl 'cd /root/.config/adlab && tar -cf - secrets.env.age backups' |
  ssh adlab-pve "umask 077 && mkdir -p /root/adlab-backups && cat > /root/adlab-backups/adlab-store-$d.tar"
```

Check each copy, never by looking at its contents: compare the SHA-256 of the decrypted `config.xml`
with the gateway's (`age -d -i age-identity.txt FILE | sha256sum`), do the same with the
installation file, list the host tarball (`age -d … | tar -tf -`), and compare the store tarball's
hash on both ends.

## The restore test

A backup nobody restored is not a backup. After the Sunday routine:

```bash
scripts/restore-test.sh
```

It takes the newest store tarball from `pve01`, unpacks it in the controller's memory, decrypts every
backup in it and compares the newest ones with the live files: the secret store, the installation file,
the gateway's `config.xml` and each file of the host's configuration. It prints verdicts, never a
content, writes no plaintext anywhere and removes its scratch place. `DIFFERENT` means that the backup
is damaged or older than the last change: take a new one and run it again.

First run on 2026-12-27 (plan day 46): 14 backups decrypted, and 16 comparisons, all the same. It proves
that the copies are whole, not that the services come up from them; that is the off-host copy and the
rebuild below.

## Restoring

- **After an upgrade that went wrong**: go back to the code you had, decrypt the last `platform-<time>.json.age`,
  and write each file back. `installation.yaml` goes to `~/.config/adlab/`, and the rest to `~/.local/share/adlab/`.

- **The gateway**: *System › Configuration › Backups › Restore* with the decrypted `config.xml`, or
  copy it to `/conf/config.xml` from the console and reboot. Then check the policy (`pfctl -sr`)
  and the tunnel (`wg show`).
- **The host**: compare the saved files with the live ones before copying anything back; the
  network file in particular is applied with `ifreload -a` behind a rollback timer
  ([proxmox-host.md](./proxmox-host.md#changing-access-remotely-without-locking-yourself-out)).
- **The controller**: rebuild the container (day 6 and 7 guides), restore `/root/.config/adlab/`
  from the newest store tarball, and put the age identity back from the password manager.
