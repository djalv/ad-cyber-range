# References {#references data-label="Appendix D"}

## Microsoft documentation

- *Password Policy* and *Account Lockout Policy*, with the page of each setting, Microsoft Learn. The source for the
  defaults of Chapters 5 and 6.
- *Minimum Password Length auditing and enforcement on certain versions of Windows*, Microsoft Support, KB 4557232.
- *Account lockout available for built-in local administrators*, Microsoft Support, KB 5020282.
- *Account Lockout and Password Concepts* and *Details of Account Lockout Settings and Processes*, Microsoft Learn,
  archived. The source for the counter, the PDC emulator and the two previous passwords.
- *Fine-grained password policies* and *Active Directory Recycle Bin*, Microsoft Learn.
- *Appendix A: Fine-Grained Password and Account Lockout Policy Review*, Microsoft Learn, archived. The source for the
  resulting policy.
- *The LastLogonTimeStamp Attribute: What it was designed for and how it works*, Ask the Directory Services Team,
  Microsoft.
- The pages of the attributes `accountExpires`, `badPwdCount`, `lastLogon`, `lastLogonTimestamp`, `lockoutTime`,
  `pwdLastSet` and `userAccountControl` in the *Active Directory Schema* reference, Microsoft Learn.
- *Audit Kerberos Authentication Service*, *Audit Credential Validation*, *Audit User Account Management* and *Audit
  Account Lockout*, and the descriptions of the events of Appendix B, Microsoft Learn.
- *Security baseline (FINAL) for Windows 10 v1903 and Windows Server v1903*, Microsoft Security Baselines Blog, 2019.
  The source for the quotation in Section 5.5.

## Microsoft protocol specifications

- *[MS-KILE]: Kerberos Protocol Extensions*, the sections on account revocation and on the check of the account at every
  request for a service ticket.
- *[MS-ADTS]: Active Directory Technical Specification*, the sections on `msDS-ResultantPSO`,
  `msDS-User-Account-Control-Computed` and the lifetime of deleted objects.

## Security literature

- NIST Special Publication 800-63B-4, *Digital Identity Guidelines: Authentication and Authenticator Management*, 2025,
  the sections on passwords and on rate limiting.
- NIST Special Publication 800-53, revision 5, controls AC-2, *Account Management*, in particular AC-2 (3), *Disable
  Accounts*, and AC-7, *Unsuccessful Logon Attempts*.
- CIS Critical Security Controls, version 8, control 5, *Account Management*.
- ISO/IEC 27002:2022, controls 5.16, *Identity management*, 5.17, *Authentication information*, 5.18, *Access rights*,
  and 6.5, *Responsibilities after termination or change of employment*.
- MITRE ATT&CK. *Valid Accounts: Domain Accounts*, technique T1078.002; *Brute Force*, technique T1110, with *Password
  Guessing* and *Password Spraying*.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *Local Administration in a Domain: Local Identities, Access Tokens and Windows LAPS*, cited here as *Local
  Administration*.
- *File Services and Authorization: Shares, Permissions and Effective Access*, cited here as *File Services*.
- `scenarios/AD-05-sentinel/briefing.md`: the public briefing of the family.
- `scenarios/AD-05-sentinel/engagement.yaml`: the engagement contract.
- `scenarios/AD-05-sentinel/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
