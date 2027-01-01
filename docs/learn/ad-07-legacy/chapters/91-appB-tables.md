# Reference Tables {#tables data-label="Appendix B"}

## B.1 Identities

| Identity | Token contains | Network | Typical use |
|---|---|---|---|
| `LocalSystem` | `Administrators`, nearly all privileges | The computer | Managing the system itself |
| `NetworkService` | Little; may impersonate | The computer | Services of Windows |
| `LocalService` | Little; may impersonate | Anonymous | Services of Windows |
| `NT SERVICE\`*name* | Little, and an SID of its own | The computer | A program that works on one computer |
| Group managed service account | What it was granted | Itself | A program that works with other computers |
| Domain user | What it was granted | Itself | Only if nothing else is possible |

## B.2 Rights over a service

| Value | Right | Decides what runs |
|---|---|---|
| `0x1` | Query configuration | No |
| `0x2` | Change configuration | **Yes** |
| `0x4` | Query status | No |
| `0x8` | Enumerate dependents | No |
| `0x10`, `0x20`, `0x40` | Start, stop, pause and continue | No; availability |
| `0x80`, `0x100` | Interrogate, user-defined control | No; the second depends on the program |
| `0x10000` | Delete | No; availability |
| `0x20000` | Read permissions | No |
| `0x40000`, `0x80000` | Modify permissions, modify owner | **Yes**, with one step more |
| `0xF01FF` | Full control | **Yes** |

## B.3 Rights over a registry key

| Value | Right |
|---|---|
| `0x1` | Query value |
| `0x2` | Set value |
| `0x4` | Create subkey |
| `0x20019` | Read |
| `0x20006` | Write: set value and create subkey |
| `0xF003F` | Full control |

## B.4 Integrity levels

| SID | Level | Typical holder |
|---|---|---|
| `S-1-16-4096` | Low | Programs that handle untrusted content |
| `S-1-16-8192` | Medium | Ordinary programs; objects without a label |
| `S-1-16-12288` | High | Elevated programs |
| `S-1-16-16384` | System | Services |

## B.5 Events

| Event | Log | Says | Needs |
|---|---|---|---|
| 7045 | System | A service was installed | Nothing |
| 7040 | System | A start type was changed | Nothing |
| 4697 | Security | A service was installed, and in which logon | *Audit Security System Extension* |
| 4657 | Security | A registry value was changed, old and new | *Audit Registry* and an audit entry on the key |
| 4663 | Security | A right over an object was used | The policy for its kind and an audit entry |
| 4670 | Security | The permissions of an object were changed | The policy for its kind and an audit entry |
| 4688 | Security | A process was created, by which other | *Audit Process Creation* |

## B.6 The questions of a review

1. Which services are not original, or differ from the original?
2. What does each consist of: program, libraries, wrapper, scripts, settings, children?
3. As whom does it run, and what is this identity allowed here and elsewhere?
4. Who may change the service, its files and its settings? Which people are they?
5. When would a change take effect?
6. What does the service need, and how do we know?
7. Who owns it, and who would notice if it stopped?
