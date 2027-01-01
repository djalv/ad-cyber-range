# References {#references data-label="Appendix D"}

## Microsoft documentation

- *CryptProtectData function* and *CryptUnprotectData function*, Microsoft Learn. The source for Sections 4.2 to 4.4.
- *Windows Data Protection*, NAI Labs for Microsoft, October 2001. It describes the chain of keys, the recovery through
  the domain and the consequences of a change or reset. The source for Chapters 5 and 6. The numbers in it are those of
  Windows XP.
- *CNG DPAPI backup keys on AD domain controllers*, Microsoft Learn. The source for Section 6.4.
- *DPAPI MasterKey backup failures when RWDC isn't available*, Microsoft Learn. The source for the last paragraph of
  Section 6.2.
- *Credentials processes in Windows authentication*, Microsoft Learn. The source for Section 2.3.
- *CREDENTIAL structure*, Microsoft Learn. The source for Sections 3.2 to 3.4.
- *Credential Guard overview* and *How Credential Guard works*, Microsoft Learn. The source for Chapter 8.
- *Network access: Do not allow storage of passwords and credentials for network authentication* and *Interactive logon:
  Number of previous logons to cache*, security policy settings, Microsoft Learn. The source for Sections 10.4 and 2.4.
- *Microsoft Edge password manager security*, Microsoft Learn. The source for Section 7.2.
- The descriptions of the events 4624, 4648, 4692 to 4695, 5140, 5145, 5376 and 5377, Microsoft Learn. The source for
  Chapter 11. Event 5379 has no reference page there. What the text says about it comes from reports of administrators.
- Security bulletin MS14-025, *Vulnerability in Group Policy Preferences could allow elevation of privilege*, May 2014.

## Security literature

- MITRE ATT&CK, *Credentials from Password Stores*, technique T1555, with its sub-techniques on web browsers and on
  Windows Credential Manager.
- MITRE ATT&CK, *Unsecured Credentials: Credentials In Files*, technique T1552.001.
- Google Security Blog, *Improving the security of Chrome cookies on Windows*, July 2024. The source for Section 7.3.
- KeePass, *Composite Master Key*, help pages. The source for Section 7.4.
- CIS Critical Security Controls, version 8, controls 5 and 6, on accounts and on access.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *Local Administration in a Domain*, cited here as *Local Administration*.
- *Windows Services and Local Privilege*, cited here as *Services*.
- *File Services and Authorization: Shares, Permissions and Effective Access*, cited here as *File Services*.
- *Account Lifecycle* and *Pre-Authentication*, the texts of the families AD-05 and AD-02.
- `scenarios/AD-08-vault/briefing.md`: the public briefing of the family.
- `scenarios/AD-08-vault/engagement.yaml`: the engagement contract.
- `scenarios/AD-08-vault/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
- ADR-0035, *The student starts as the client's external assessor*, and ADR-0052, *A question about one computer starts
  with a session on it*.
