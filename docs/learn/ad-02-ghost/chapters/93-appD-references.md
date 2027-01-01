# References {#references data-label="Appendix D"}

## Protocol specifications

- RFC 4120, *The Kerberos Network Authentication Service (V5)*, 2005. Section 3.1 is the source for Chapter 2, and
  Section 10 for the statements on pre-authentication and guessing in Sections 1.3 and 4.2.
- RFC 3961, *Encryption and Checksum Specifications for Kerberos 5*, 2005, and RFC 3962, *Advanced Encryption Standard
  (AES) Encryption for Kerberos 5*, 2005. The source for Sections 3.1 to 3.4.
- RFC 4757, *The RC4-HMAC Kerberos Encryption Types Used by Microsoft Windows*, 2006.
- RFC 4556, *Public Key Cryptography for Initial Authentication in Kerberos (PKINIT)*, 2006.
- RFC 6113, *A Generalized Framework for Kerberos Pre-Authentication*, 2011. It defines FAST.
- *[MS-KILE]: Kerberos Protocol Extensions*, Microsoft. The source for the salts of Section 3.2.

## Microsoft documentation

- *Kerberos preauthentication*, Windows 2000 Resource Kit documentation, Microsoft Learn. The source for the original
  purpose of the setting in Section 6.1.
- *UserAccountControl property flags*, Microsoft Learn.
- The descriptions of the events 4768, 4771 and 4738, Microsoft Learn. The source for Chapter 8.
- *Enable Kerberos event logging*, Microsoft Learn. It contains the advice on error `0x19`.
- *Detect and Remediate RC4 Usage in Kerberos*, Microsoft Learn, and Microsoft Support, KB 5073381, CVE-2026-20833. The
  source for Section 3.5.
- *Protected Users Security Group*, and the policy settings for Kerberos armoring, Microsoft Learn.
- *Group Managed Service Accounts Overview*, Microsoft Learn.

## Security literature

- S. M. Bellovin, M. Merritt, *Limitations of the Kerberos Authentication System*, Computer Communications Review,
  October 1990, and USENIX Winter Conference, 1991. The early description of the guessing of passwords from replies.
- T. Wu, *A Real-World Analysis of Kerberos Password Security*, NDSS 1999.
- C. Clark, *New Attack Paths? AS Requested Service Tickets*, Semperis, September 2022. The source for Section 5.4.
- MITRE ATT&CK, *Steal or Forge Kerberos Tickets: AS-REP Roasting*, technique T1558.004.
- NIST Special Publication 800-63B, *Digital Identity Guidelines: Authentication and Authenticator Management*.
- CIS Critical Security Controls, version 8, control 5, *Account Management*.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *File Services and Authorization: Shares, Permissions and Effective Access*, cited here as *File Services*.
- *Account Lifecycle and Password Policy: Owners, States and Rules*, cited here as *Account Lifecycle*.
- *Directory Permissions and Delegated Administration: Rights, Scope and Work*, cited here as *Directory Permissions*.
- `scenarios/AD-02-ghost/briefing.md`: the public briefing of the family.
- `scenarios/AD-02-ghost/engagement.yaml`: the engagement contract.
- `scenarios/AD-02-ghost/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
