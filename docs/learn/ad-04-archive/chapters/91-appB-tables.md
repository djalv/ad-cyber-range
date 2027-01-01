# Reference Tables {#tables data-label="Appendix B"}

## B.1 Rights on files and folders

| Bit | On a file | On a folder | SDDL |
|---|---|---|---|
| `0x1` | Read data | List the folder | `CC` |
| `0x2` | Write data | Create files | `DC` |
| `0x4` | Append data | Create subfolders | `LC` |
| `0x8` | Read extended attributes | The same | `SW` |
| `0x10` | Write extended attributes | The same | `RP` |
| `0x20` | Execute | Traverse | `WP` |
| `0x40` | — | Delete what is inside | `DT` |
| `0x80` | Read attributes | The same | `LO` |
| `0x100` | Write attributes | The same | `CR` |
| `0x10000` | Delete | The same | `SD` |
| `0x20000` | Read permissions | The same | `RC` |
| `0x40000` | Change permissions | The same | `WD` |
| `0x80000` | Take ownership | The same | `WO` |
| `0x100000` | Synchronize | The same | |

## B.2 Basic permissions

| Permission | Mask | SDDL |
|---|---|---|
| *Read* | `0x120089` | `FR` |
| *Read & Execute* | `0x1200A9` | `0x1200a9` |
| *Modify* | `0x1301BF` | `0x1301bf` |
| *Full Control* | `0x1F01FF` | `FA` |

## B.3 Inheritance flags

| Flag | Meaning | Applies to |
|---|---|---|
| none | | This folder only |
| `OI` `CI` | Files and subfolders inherit | This folder, subfolders and files |
| `CI` | Subfolders inherit | This folder and subfolders |
| `OI` | Files inherit | This folder and files |
| `OI` `CI` `IO` | Passed on, not applied here | Subfolders and files only |
| `NP` | Added to the above: one level only | The direct content |
| `ID` in SDDL, `I` in the tools | The entry was inherited | |

## B.4 Principals

| SID | Principal | SDDL | Section |
|---|---|---|---|
| `S-1-1-0` | `Everyone` | `WD` | 2.6 |
| `S-1-3-0` | `CREATOR OWNER` | `CO` | 2.6 |
| `S-1-3-4` | `OWNER RIGHTS` | `OW` | 2.5 |
| `S-1-5-2` | `NETWORK` | `NU` | 2.6 |
| `S-1-5-11` | `Authenticated Users` | `AU` | 2.6 |
| `S-1-5-18` | `SYSTEM` | `SY` | 2.7 |
| `S-1-5-32-544` | `Administrators` | `BA` | 2.7 |
| `S-1-5-32-545` | `Users` | `BU` | 2.6 |
| `S-1-5-32-551` | `Backup Operators` | `BO` | 4.5 |
| domain, RID 513 | `Domain Users` | `DU` | 2.6 |

The letters `WD` name the principal `Everyone` in the last field of an entry, and the right *change permissions* in the
third.

## B.5 What happens to a file's permissions

| Operation | Result |
|---|---|
| Created in a folder | Inherits from the folder |
| Copied, on any volume | Inherits from the destination |
| Moved to another volume | Inherits from the destination |
| Moved within a volume | Keeps the permissions it had |
| Copied with a tool told to keep permissions | Depends on the tool and its options |

## B.6 Events

| Event | Recorded on | Meaning | Needs |
|---|---|---|---|
| 4656 | File server | Handle requested, success or failure | *File System*, SACL |
| 4660 | File server | Object deleted | *File System*, SACL |
| 4663 | File server | Right used on an object | *File System*, SACL |
| 4670 | File server | Permissions changed, with both descriptors | SACL for *change permissions* or *take ownership* |
| 5140 | File server | Share accessed | *File Share* |
| 5142, 5143, 5144 | File server | Share added, modified, deleted | *File Share* |
| 5145 | File server | Share checked for a request on a file | *Detailed File Share* |
| 4728, 4729 | Domain controller | Member added to, removed from, a global group | *Security Group Management* |
| 4732, 4733 | Where the group is | The same, for a domain local or local group | *Security Group Management* |
| 4756, 4757 | Domain controller | The same, for a universal group | *Security Group Management* |

## B.7 The questions of an access review

| Question | Answered by |
|---|---|
| Where can the tree be entered? | The shares and their permissions |
| Where do permissions change? | Protected folders, explicit entries, files unlike their folder |
| Who is behind each entry? | The groups, expanded to people |
| Who should it be? | The owner, and the class of the information |
| Does the calculation hold? | A request, and the server's record of it |
