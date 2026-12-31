# The CRTE track

Ten families, AD-33 to AD-42, and new variants of four others. Together with the four levels they practise the
21 learning objectives of the CRTE, and its bonus topics. [ADR-0038](./adr/0038-the-crte-track.md) records why
the track exists and its rules.

The project uses no material of the course or its exam. The objectives below are described in our own words, the
scenarios and study texts are our own, and none of this is official coverage of the certification.

## When an objective counts

An objective is **practised** when one of its families has been trained on, with a report and an
`adlab retest` that passed. A study text or a finished lab is not enough. Today no family of the track is written,
so every row is *planned*; the last task of the track (plan day 369) audits this table against the evidence.

## Objectives and families

`+` marks a family that gains a new variant for the objective.

| LO | What it practises | Families | Status |
|---|---|---|---|
| 1 | Reading a domain: permissions, replication rights, policies, Restricted Groups | AD-06, AD-13+, AD-16, AD-22 | planned |
| 2 | Local privilege through a service or an inherited handle; where one is an administrator | AD-07+, AD-10 | planned |
| 3 | Windows LAPS: where it is used and who reads it | AD-03, AD-19 | planned; AD-03's lab is written |
| 4 | Secrets that applications protect with DPAPI | AD-08+ | planned |
| 5 | A gMSA, its readers, and a host with application control | AD-19, AD-41 | planned |
| 6 | The succession of a dMSA | AD-40 | planned |
| 7 | Rights over groups, and acting with a ticket | AD-06, AD-11, AD-16 | planned |
| 8 | Resource-based constrained delegation, and what a browser keeps | AD-08+, AD-12 | planned |
| 9 | AD CS inside a forest | AD-17+, AD-18 | planned |
| 10 | WMI filters, organizational units and key credentials | AD-13+, AD-21, AD-40 | planned |
| 11 | Entra Connect and password hash synchronization | AD-42 | planned |
| 12 | From a child domain to the root by the trust's key | AD-33 | planned |
| 13 | From a child domain to the root by the KRBTGT key | AD-33 | planned |
| 14 | Resource-based delegation across a forest trust | AD-35 | planned |
| 15 | Sites, and a policy linked to one | AD-34 | planned |
| 16 | AD CS across a forest trust | AD-36 | planned |
| 17 | SID filtering, SMB and WinRM in another forest | AD-35 | planned |
| 18 | SQL Server links to another forest | AD-14, AD-37 | planned |
| 19 | Principals of another forest: memberships and permissions | AD-24 | planned |
| 20 | The administrative forest and its shadow principals | AD-39 | planned |
| 21 | Transitivity: a domain with no direct trust | AD-38 | planned |
| Bonus | Defender for Endpoint and application control | AD-30, AD-41 | planned |

## Order and size

One technique per lab, on Server Core where the product allows it. The RAM is a planning estimate until the first
deployment of each family measures it.

| Order | Family | Machines | RAM | Needs |
|---|---|---|---|---|
| 1 | AD-33 Lineage | root and child controllers, 1 server | 6 GB | AD-23, AD-24 |
| 2 | AD-34 Compass | root and child controllers, 1 server | 6 GB | AD-13, AD-33 |
| 3 | AD-35 Embassy | 2 controllers, 2 servers | 8 GB | AD-12, AD-24 |
| 4 | AD-38 Detour | 3 controllers, 1 server | 8 GB | AD-24 |
| 5 | AD-36 Notary | 2 controllers, CA, 1 server | 8 GB | AD-17, AD-24 |
| 6 | AD-37 Conduit | 2 controllers, 2 SQL Servers | 10 GB or more | AD-14, AD-24 |
| 7 | AD-39 Sanctum | 2 controllers, 1 jump server | 6 GB | AD-24 |
| 8 | AD-40 Heir | Windows Server 2025 controller, 1 server | 4 GB | AD-19, its image |
| 9 | AD-41 Warden | controller, 1 server, workstation | 8 GB | AD-19, the sensor or the local profile |
| 10 | AD-42 Skybridge | controller, synchronization server with a desktop | 8 GB | AD-22, the tenant, the controlled egress |

## Rules of the track

- **A run's own keys** may be used only where the engagement contract says so, only inside the run and only until
  its end. They never enter a report, an issue or the repository.
- **No control is turned off.** AD-41 is about reading application control and an endpoint sensor, not about
  defeating them.
- **The tenant is the lab's own**, with synthetic people only, and Microsoft's
  [rules of engagement](https://www.microsoft.com/en-us/msrc/pentest-rules-of-engagement) apply to it
  ([ADR-0039](./adr/0039-controlled-egress-tenant-and-sensor.md)).
- **Home first.** What does not fit goes to a cheap cloud, under a ceiling per run and per month
  ([ADR-0037](./adr/0037-home-first-and-a-cheap-cloud.md)).
