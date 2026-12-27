# Reference Tables {#tables data-label="Appendix B"}

## B.1 Identifiers

| SID or RID | Principal | Section |
|---|---|---|
| RID 500 | The built-in `Administrator` | 1.3 |
| RID 501 | `Guest` | 1.3 |
| RID 503 | `DefaultAccount` | 1.3 |
| RID 504 | `WDAGUtilityAccount` | 1.3 |
| RID 1000 and above | Accounts and groups created later | 1.3 |
| `S-1-5-32-544` | `Administrators` | 2.1 |
| `S-1-5-32-545` | `Users` | 2.1 |
| `S-1-5-32-546` | `Guests` | 2.1 |
| `S-1-5-32-547` | `Power Users` | 2.1 |
| `S-1-5-32-551` | `Backup Operators` | 2.1 |
| `S-1-5-32-555` | `Remote Desktop Users` | 2.1 |
| `S-1-5-32-573` | `Event Log Readers` | 2.1 |
| `S-1-5-32-580` | `Remote Management Users` | 2.1 |
| `S-1-5-113` | *Local account* | 9.3 |
| `S-1-5-114` | *Local account and member of Administrators group* | 9.3 |

## B.2 Logon types

| Type | Name | Reusable credentials left on the destination |
|---|---|---|
| 2 | Interactive | Yes |
| 3 | Network | No, unless delegated |
| 4 | Batch | Yes |
| 5 | Service | Yes |
| 7 | Unlock | Those of the session that is unlocked |
| 8 | NetworkCleartext | Yes |
| 9 | NewCredentials | Yes |
| 10 | RemoteInteractive | Yes, in the ordinary mode |
| 11 | CachedInteractive | Yes, without Kerberos tickets |

## B.3 Channels of remote administration

| Channel | Ports | Group accepted besides `Administrators` |
|---|---|---|
| Administrative shares | TCP 445 | None |
| RPC interfaces | TCP 445, or 135 and a dynamic port | Depends on the interface |
| WMI | TCP 135 and a dynamic port | Those granted a namespace |
| WinRM | TCP 5985, 5986 | `Remote Management Users` |
| Remote Desktop | TCP and UDP 3389 | `Remote Desktop Users` |

## B.4 Token of a network logon

For a member of the target's `Administrators`, with default settings:

| Account | Token | Changed by |
|---|---|---|
| Domain account | Full | |
| Built-in `Administrator` | Full | `FilterAdministratorToken` = 1 makes it filtered |
| Other local account | Filtered | `LocalAccountTokenFilterPolicy` = 1 makes it full |

Both values are under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System`.

## B.5 Security audit events

| Event | Recorded on | Meaning |
|---|---|---|
| 4624, 4625 | The computer logged on to | Logon succeeded, failed |
| 4634, 4647 | The computer logged on to | Session ended, user logged off |
| 4648 | The computer of the requesting process | Explicit credentials used |
| 4663 | The computer that holds the object | An audited object was accessed |
| 4672 | The computer logged on to | Sensitive privileges in the new session |
| 4697 | The computer concerned | Service installed |
| 4720, 4726 | The authority for the account | Account created, deleted |
| 4724 | The authority for the account | Password reset by someone else |
| 4732, 4733 | The computer that holds the group | Member added to, removed from, a local group |
| 4776 | The authority for the account | NTLM credential checked |
| 5140, 5145 | The file server | Share accessed, file in a share checked |

Selected status codes of events 4625 and 4776:

| Code | Meaning |
|---|---|
| `0xC0000064` | The account name does not exist |
| `0xC000006A` | The password is wrong |
| `0xC0000072` | The account is disabled |
| `0xC000015B` | The logon right for this type is missing or denied |
| `0xC0000234` | The account is locked out |

## B.6 Windows LAPS

| Attribute | Content | Confidential |
|---|---|---|
| `msLAPS-PasswordExpirationTime` | Time of the next change | No |
| `msLAPS-Password` | Password in clear text | Yes |
| `msLAPS-EncryptedPassword` | Password, encrypted | Yes |
| `msLAPS-EncryptedPasswordHistory` | Earlier passwords, encrypted | Yes |
| `msLAPS-EncryptedDSRMPassword` | DSRM password of a domain controller, encrypted | Yes |

| Event in *Microsoft-Windows-LAPS/Operational* | Meaning |
|---|---|
| 10003 | A processing cycle started |
| 10004, 10005 | The cycle succeeded, failed |
| 10018 | The directory was updated with a new password |
| 10020 | The local account was updated |
| 10031 | An attempt by something else to change the managed password was refused |
