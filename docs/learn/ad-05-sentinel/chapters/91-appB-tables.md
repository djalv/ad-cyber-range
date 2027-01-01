# Reference Tables {#tables data-label="Appendix B"}

## B.1 States of an account

| State | Recorded in | An enabled account? | New logon | Ends by |
|---|---|---|---|---|
| Disabled | `userAccountControl`, bit `0x2` | No | Refused | An administrator |
| Expired | `accountExpires` in the past | Yes | Refused | A new date |
| Locked | `lockoutTime` and the duration; computed | Yes | Refused, whatever the password | Time, or an administrator |
| Password expired | `pwdLastSet` and the maximum age; computed | Yes | After a change, with the old password | The holder |
| Password to be changed | `pwdLastSet` is `0` | Yes | After a change, with the old password | The holder |
| Deleted | The object is gone or in the Recycle Bin | | Refused | Restoration, within limits |

## B.2 Values of `userAccountControl`

| Value | Hexadecimal | Meaning |
|---|---|---|
| 512 | `0x200` | Ordinary account, enabled |
| 514 | `0x202` | Ordinary account, disabled |
| 544 | `0x220` | Enabled, minimum length not required |
| 66048 | `0x10200` | Enabled, password does not expire |
| 66050 | `0x10202` | Disabled, password does not expire |

## B.3 Attributes of use

| Attribute | Replicated | Special values | Section |
|---|---|---|---|
| `whenCreated` | Yes | | 3.1 |
| `pwdLastSet` | Yes | `0`: must be changed | 2.5, 3.4 |
| `lastLogon` | No | `0`: never at this domain controller | 3.2 |
| `lastLogonTimestamp` | Yes, 9 to 14 days late | Absent: never | 3.2 |
| `logonCount` | No | | 3.1 |
| `badPwdCount`, `badPasswordTime` | No | The PDC emulator has the domain's count | 6.2, 6.4 |
| `lockoutTime` | Yes, urgently | `0`: not locked | 2.6 |
| `accountExpires` | Yes | `0` or `0x7FFFFFFFFFFFFFFF`: never | 2.4 |

## B.4 Password and lockout settings

| Setting | New domain | Attribute of the domain | Attribute of a PSO |
|---|---|---|---|
| Minimum length | 7 | `minPwdLength` | `msDS-MinimumPasswordLength` |
| Complexity | Enabled | `pwdProperties`, bit 1 | `msDS-PasswordComplexityEnabled` |
| History | 24 | `pwdHistoryLength` | `msDS-PasswordHistoryLength` |
| Minimum age | 1 day | `minPwdAge` | `msDS-MinimumPasswordAge` |
| Maximum age | 42 days | `maxPwdAge` | `msDS-MaximumPasswordAge` |
| Lockout threshold | 0 | `lockoutThreshold` | `msDS-LockoutThreshold` |
| Observation window | Not defined | `lockOutObservationWindow` | `msDS-LockoutObservationWindow` |
| Lockout duration | Not defined | `lockoutDuration` | `msDS-LockoutDuration` |

Ages and durations are stored as negative numbers of 100-nanosecond intervals: one minute is `-600000000`, and one day
`-864000000000`.

## B.5 When a change of policy takes effect

| Change | Effect |
|---|---|
| Length, complexity, history | At the next change of each password |
| Maximum age | At once, for every password that is older |
| Lockout threshold, window, duration | At once |
| A fine-grained policy on a group | At once for age and lockout; at the next change for length |

## B.6 Events

| Event | Recorded on | Meaning |
|---|---|---|
| 4624, 4625 | The computer of the logon | Logon; failed logon |
| 4720, 4726 | Domain controller | Account created; deleted |
| 4722, 4725 | Domain controller | Account enabled; disabled |
| 4723, 4724 | Domain controller | Change of one's own password; reset of another's |
| 4738, 4781 | Domain controller | Account changed; renamed |
| 4740, 4767 | Domain controller | Account locked; unlocked |
| 4768 | Domain controller | Ticket-granting ticket requested, with the result |
| 4771 | Domain controller | Kerberos pre-authentication failed |
| 4776 | Domain controller, for domain accounts | Password checked with NTLM |

## B.7 Reasons of a failed logon

| NTLM, 4625 | Kerberos | Reason |
|---|---|---|
| `0xC0000064` | `0x6` | No such account |
| `0xC000006A` | `0x18` | Wrong password |
| `0xC000006F` | `0x12` | Outside the permitted hours |
| `0xC0000070` | `0xC` | Not from this computer |
| `0xC0000071` | `0x17` | Password expired |
| `0xC0000072` | `0x12` | Account disabled |
| `0xC0000193` | `0x12` | Account expired |
| `0xC0000224` | `0x17` | Password must be changed |
| `0xC0000234` | `0x12` | Account locked |

## B.8 The questions of a review

| Question | Answered by |
|---|---|
| Whom does the account serve? | A source outside the directory, or the owner |
| Can it log on today? | The flag *and* the date *and* the lock |
| Which rules protect it? | The policy that results for it, and the date of its password |
| Would its misuse be noticed? | The holder, or the monitoring |
| How do we know? | A named source for each line |
