# References {#references data-label="Appendix D"}

## Microsoft documentation

- *New-SmbShare* and *Set-SmbShare*, Microsoft Learn. The source for the options of a share and their defaults.
- *Overview of Server Message Block signing* and *Control SMB signing behavior*, Microsoft Learn. Consult the current
  version: the defaults depend on the release of Windows.
- *SMB security enhancements*, Microsoft Learn, for the encryption of shares.
- *Order of ACEs in a DACL* and *How DACLs Control Access to an Object*, Microsoft Learn.
- *File Security and Access Rights* and *File Access Rights Constants*, Microsoft Learn. The source for the bits of
  Appendix B.
- *Security Descriptor String Format*, *ACE Strings* and *SID Strings*, Microsoft Learn, for the text form.
- *Security identifiers*, Microsoft Learn.
- *Permissions when you copy and move files*, Microsoft Learn. The source for Section 3.5.
- *Bypass traverse checking* and the other pages of *User Rights Assignment*, Microsoft Learn.
- *icacls*, Microsoft Learn, for the notation of inheritance.
- *Active Directory security groups*, Microsoft Learn.
- *Audit File System*, *Audit File Share* and *Audit Detailed File Share*, and the descriptions of events 4656, 4663,
  4670, 5140 and 5145, Microsoft Learn.

## Microsoft protocol specifications

- *[MS-SMB2]: Server Message Block (SMB) Protocol Versions 2 and 3*.
- *[MS-DTYP]: Windows Data Types*, the sections on security descriptors, on the access check algorithm and on SDDL.

## Security literature

- MITRE ATT&CK. *Network Share Discovery*, technique T1135, and *Data from Network Shared Drive*, technique T1039.
- NIST Special Publication 800-53, revision 5, controls AC-2, *Account Management*, AC-3, *Access Enforcement*, and
  AC-6, *Least Privilege*.
- ISO/IEC 27002:2022, controls 5.12, *Classification of information*, 5.15, *Access control*, and 5.18, *Access rights*.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *Local Administration in a Domain: Local Identities, Access Tokens and Windows LAPS*, cited here as *Local
  Administration*.
- `scenarios/AD-04-archive/briefing.md`: the public briefing of the family.
- `scenarios/AD-04-archive/engagement.yaml`: the engagement contract.
- `scenarios/AD-04-archive/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
