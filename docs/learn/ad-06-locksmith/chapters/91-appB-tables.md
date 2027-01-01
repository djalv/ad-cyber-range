# Reference Tables {#tables data-label="Appendix B"}

## B.1 The rights of a directory object

| Letters | Value | Right | Without an object type |
|---|---|---|---|
| `CC` | `0x1` | Create child | Every class |
| `DC` | `0x2` | Delete child | Every class |
| `LC` | `0x4` | List children | |
| `SW` | `0x8` | Validated write | Every validated write |
| `RP` | `0x10` | Read property | Every attribute |
| `WP` | `0x20` | Write property | Every attribute |
| `DT` | `0x40` | Delete tree | |
| `LO` | `0x80` | List object | |
| `CR` | `0x100` | Control access | Every extended right |
| `SD` | `0x10000` | Delete | |
| `RC` | `0x20000` | Read permissions | |
| `WD` | `0x40000` | Modify permissions | |
| `WO` | `0x80000` | Modify owner | |

All of them together are `0xF01FF`, which consoles show as *Full control*.

## B.2 An entry in text form

```text
(type ; flags ; rights ; object type ; inherited object type ; trustee)
```

| Field | Values met most often |
|---|---|
| Type | `A` allow, `D` deny; `OA`, `OD` the same with an object type or an inherited object type; `AU`, `OU` audit |
| Flags | `CI` passed on; `IO` does not apply here; `NP` one level only; `ID` inherited |
| Rights | Letters of Table B.1, without spaces, or one number |
| Object type | A GUID, or empty for everything |
| Inherited object type | The GUID of a class, or empty for every class |
| Trustee | A SID, or two letters for a well-known one |

| Letters | Trustee |
|---|---|
| `DA` | `Domain Admins` |
| `BA` | The built-in group `Administrators` |
| `SY` | The system |
| `AO` | `Account Operators` |
| `AU` | All authenticated users |
| `WD` | `Everyone` |
| `PS` | The object itself (`SELF`) |
| `RU` | `Pre-Windows 2000 Compatible Access` |

`WD` occurs twice in this appendix. In the field of the rights it means *Modify permissions*, and in the field of the
trustee it means `Everyone`. The same is true of `AU`, which is a type and a trustee.

## B.3 Identifiers for the tasks of a help desk

| Name | Kind | GUID |
|---|---|---|
| Reset Password | Extended right | <span class="nb">`00299570-246d-11d0-a768-00aa006e0529`</span> |
| Change Password | Extended right | <span class="nb">`ab721a53-1e2f-11d0-9819-00aa0040529b`</span> |
| `pwdLastSet` | Attribute | <span class="nb">`bf967a0a-0de6-11d0-a285-00aa003049e2`</span> |
| `lockoutTime` | Attribute | <span class="nb">`28630ebf-41d5-11d1-a9c1-0000f80367c1`</span> |
| <span class="nb">`userAccountControl`</span> | Attribute | <span class="nb">`bf967a68-0de6-11d0-a285-00aa003049e2`</span> |
| `member` | Attribute, and the validated write *Add/remove self as member* | <span class="nb">`bf9679c0-0de6-11d0-a285-00aa003049e2`</span> |
| `user` | Class | <span class="nb">`bf967aba-0de6-11d0-a285-00aa003049e2`</span> |
| `group` | Class | <span class="nb">`bf967a9c-0de6-11d0-a285-00aa003049e2`</span> |

The GUID of `member` serves for two things. The right in the entry tells which is meant: `WP` is the writing of the
attribute, and `SW` the validated write.

## B.4 From the task to the entries

| Task | Right | Object type | Applies to |
|---|---|---|---|
| New password | `CR` | Reset Password | Descendant User objects |
| Change at the next logon | `RP`, `WP` | `pwdLastSet` | Descendant User objects |
| Unlock | `RP`, `WP` | `lockoutTime` | Descendant User objects |

## B.5 Events

| Event | Meaning | Subcategory | Needs a SACL |
|---|---|---|---|
| 4662 | Operation on an object | Directory Service Access | Yes |
| 4724 | Attempt to reset a password | User Account Management | No |
| 4728, 4729 | Member added to, removed from a global group | Security Group Management | No |
| 4732, 4733 | The same, domain local group | Security Group Management | No |
| 4756, 4757 | The same, universal group | Security Group Management | No |
| 4738 | Account changed | User Account Management | No |
| 4767 | Account unlocked | User Account Management | No |
| 4780 | List of a protected account replaced | User Account Management | No |
| 5136 | Object modified | Directory Service Changes | Yes |
| 5137 | Object created | Directory Service Changes | Yes |
| 5138 | Object undeleted | Directory Service Changes | Yes |
| 5139 | Object moved | Directory Service Changes | Yes |
| 5141 | Object deleted | Directory Service Changes | Yes |

## B.6 When a change takes effect

| Change | On the domain controller where it was made | For a person who is logged on |
|---|---|---|
| Permissions of an object | At once | At the next request |
| Permissions of a unit | At once on the unit; the objects below follow as the copy proceeds | At the next request |
| Membership | At once in the directory | After a new logon |
| Password | At once | Open sessions continue |
| Permissions of a protected account | Until the next comparison with the template | |
