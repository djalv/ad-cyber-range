# Curriculum catalog — 42 families

Codenames label families; they are not the names of the generated domains. In Blind mode the
student never sees the line that names a family's technical theme. Topologies are minimum
references and may grow as long as the family's teaching invariants hold. VM counts **exclude**
the student's workstation and the IaC controller.

Machine-readable index: [`scenarios/catalog.yaml`](../scenarios/catalog.yaml), with each family's status:

| Status | Meaning |
|---|---|
| `planned` | Reserved in the catalog; its lab is not written |
| `experimental` | Its lab is written or being written; nobody has piloted it yet |
| `validated` | Piloted, and it passed its gates on the current images |
| `awaiting regression` | It was validated, and an image or a role it uses has changed since |
| `retired` | Kept for its history; `adlab next` never chooses it |

## Fundamental — 1 domain; 15–40 identities; 3–4 VMs

| ID | Codename | VMs | Theme |
|---|---|---|---|
| AD-01 | Cerberus | 3 | Service accounts and Kerberoasting; exposure from weak service-password management; gMSA |
| AD-02 | Ghost | 3 | Kerberos pre-authentication; authentication exceptions nobody reviewed |
| AD-03 | Echo | 4 | Local credential reuse; LAPS; separate administrative accounts |
| AD-04 | Archive | 3 | Share permissions; SMB, ACLs, NTFS, inheritance |
| AD-05 | Sentinel | 3 | Account hygiene and password policy; stale accounts |
| AD-06 | Locksmith | 3 | ACLs and delegated administration; holding a permission vs. holding authority |
| AD-07 | Legacy | 3 | Local privileges and services; the local privilege boundary |
| AD-08 | Vault | 4 | Credential storage; Credential Manager, DPAPI |

## Intermediate — 1 domain; 40–100 identities; 4–5 VMs

| ID | Codename | VMs | Theme |
|---|---|---|---|
| AD-09 | Mirror | 4 | NTLM and channel protection; SMB signing |
| AD-10 | Phantom | 4 | NTLM authentication and pass-the-hash; identity × host × access matrix |
| AD-11 | Chimera | 4 | Kerberos sessions and tickets; the ticket lifecycle |
| AD-12 | Hydra | 5 | Kerberos delegation (unconstrained, constrained, RBCD) |
| AD-13 | Monarch | 4 | GPO administration; links, scope, filtering |
| AD-14 | Oracle | 5 | Domain-joined SQL Server; service accounts |
| AD-15 | Bastion | 5 | IIS and application identities; application pools |
| AD-16 | Bloodline | 5 | Nested groups and transitive relationships; graph analysis (BloodHound) |

## Advanced — 1–3 domains; 100–250 identities; 5–7 VMs

| ID | Codename | VMs | Theme |
|---|---|---|---|
| AD-17 | Crown | 5 | AD CS certificate templates; the PKI trust model |
| AD-18 | Authority | 5 | CA administration and security; separation of roles |
| AD-19 | Blacksmith | 5 | LAPS and gMSA; authorized readers, administrators and hosts |
| AD-20 | Leviathan | 6 | Endpoint management with MECM; RBAC and administrative separation |
| AD-21 | Doppelganger | 5 | Shadow Credentials and identity; key-credential attributes |
| AD-22 | Dominion | 5 | Replication and critical privileges; replication rights |
| AD-23 | Pandora | 5 | Ticket trust and KRBTGT; Golden/Silver Ticket concepts, recovery |
| AD-24 | Janus | 7 | Trusts between domains; direction, transitivity, SID filtering |

## Specialist — multiple sites; 200–1,000 identities; 7–12 VMs

| ID | Codename | VMs | Theme |
|---|---|---|---|
| AD-25 | Citadel | 7 | Perimeter and internal network; a fictitious DMZ, segmentation |
| AD-26 | Nexus | 8 | Headquarters and branches; sites, DNS, trust, access between units |
| AD-27 | Ouroboros | 8 | Post-acquisition integration; duplicate identities, trusts |
| AD-28 | Titan | 8 | Simulated IT/OT separation; zones, conduits, remote administration |
| AD-29 | Eclipse | 7 | Windows/Linux integration; name resolution, mixed authentication |
| AD-30 | Watchtower | 8 | A monitored environment; Sysmon, Defender, a collector (Purple Team) |
| AD-31 | Fort Knox | 10 | Segregated administration; tiering, PAWs, jump servers |
| AD-32 | Ragnarok | 12 | A full corporate simulation; multiple sites, executive and technical reporting |

## CRTE track — one technique per lab; 1–3 domains; 2–4 VMs

Done after the Advanced level. [crte-track.md](./crte-track.md) maps each learning objective to its families.

| ID | Codename | VMs | Theme |
|---|---|---|---|
| AD-33 | Lineage | 3 | Child domains, trust keys and the forest root |
| AD-34 | Compass | 3 | Sites, the configuration partition, a policy linked to a site |
| AD-35 | Embassy | 4 | SID filtering and delegation across forests |
| AD-36 | Notary | 4 | One certificate authority for two forests |
| AD-37 | Conduit | 4 | SQL Server links across forests |
| AD-38 | Detour | 4 | External trusts and transitivity |
| AD-39 | Sanctum | 3 | Administrative forests, shadow principals, memberships that expire |
| AD-40 | Heir | 2 | Delegated managed service accounts in Windows Server 2025 |
| AD-41 | Warden | 3 | Application control and endpoint detection |
| AD-42 | Skybridge | 2 | Hybrid identity with Microsoft Entra ID; needs the lab's own tenant |

> **Domain Admin is not the universal goal.** Each family asks the student to prove a limited
> exposure, find a misplaced trust boundary or show that a countermeasure works. A network with
> more machines is not necessarily harder.
