# Reference Tables {#tables data-label="Appendix B"}

## B.1 Where credentials lie

| Place | Belongs to | Kind | Protected by |
|---|---|---|---|
| Account database (SAM) | The system | Hashes of local accounts | A key of the computer |
| Cached logons | The system | Verifiers | A key of the computer, and a slow derivation |
| LSA secrets | The system | Passwords of services, tasks and the computer | A key of the computer |
| Memory of the LSA process | The system | Hashes and tickets | The boundary of the system, or Credential Guard |
| Credential Manager | The user | Passwords | DPAPI, for the user |
| Browser | The user | Passwords, cookies | DPAPI, in some with a check of the program |
| Password manager | The user | Passwords | A master password, the Windows account or both |
| Text files, scripts | Whoever can read them | Passwords | The list of the file |

## B.2 Types of entry in Credential Manager

| Type | Used by | Secret returned to programs |
|---|---|---|
| Generic | The program that created it | Yes |
| Domain password | NTLM, Kerberos and Negotiate, by themselves | No |
| Domain certificate | The same, with a certificate | No |

| Persistence | Lasts | Seen on other computers |
|---|---|---|
| Session | Until the logoff | No |
| Local computer | Until it is deleted | No |
| Enterprise | Until it is deleted | With a roaming profile |

## B.3 DPAPI: who can unprotect

| Somebody has | Data for the user | Data for the computer |
|---|---|---|
| A program in the user's session | Yes | Yes |
| A logon as another user of the computer | No | Yes, if the blob can be read |
| The files alone | No | With the system files |
| The files and the user's password | Yes | The same |
| The files and the domain's recovery key | Yes, for domain users | The same |

## B.4 Change and reset of a password

| | Change | Reset, local | Reset, domain |
|---|---|---|---|
| Master keys | Protected anew | Cannot be opened | Recovered through the domain |
| Protected data | Remains | Is lost | Remains |
| Copies of the profile made before | Keep their value | Keep their value | Keep their value |

## B.5 Events

| Event | Recorded on | Says | Needs |
|---|---|---|---|
| 4624 | The target | A logon succeeded | *Audit Logon* |
| 4648 | The source | Explicit credentials were used | *Audit Logon* |
| 5140, 5145 | The file server | A share, or a file in it, was accessed | *Audit (Detailed) File Share* |
| 4663 | The file server | A right over a file was used | *Audit File System*, audit entry |
| 5376, 5377 | The computer | The store was backed up or restored | *Audit User Account Management* |
| 5379 | The computer | Entries of the store were read | The same; very frequent |
| 4692, 4693 | The computer | Backup or recovery of a master key | *Audit DPAPI Activity* |

## B.6 The questions of a review

1. Which entries exist, in which places, and how did they come there?
2. Whose identity is each, and is it that of the owner?
3. Does it work? What do the dates and the directory say before anybody tries?
4. What does it reach that the owner does not?
5. In how many profiles, on how many computers and for how many people does it exist?
6. Which work would stop without it?
7. Who owns it, and when does the password change?
