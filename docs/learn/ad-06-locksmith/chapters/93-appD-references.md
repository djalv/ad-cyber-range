# References {#references data-label="Appendix D"}

## Microsoft documentation

- *How Access Control Works in Active Directory Domain Services* and *Access Rights for Active Directory Domain Services
  Objects*, Microsoft Learn. The source for Chapters 1 and 2.
- The *Active Directory Schema* reference, Microsoft Learn: the classes `user` and `group` with their default security
  descriptors, the attributes, the property sets and the extended rights. The source for the identifiers of Appendix B.
- *Appendix C: Protected Accounts and Groups in Active Directory*, Microsoft Learn. The source for Chapter 5.
- *Five common questions about AdminSdHolder and SDProp*, Ask the Directory Services Team, Microsoft.
- *Delegated permissions are not available and inheritance is automatically disabled*, Microsoft Support, KB 817433.
- *Active Directory permissions updates*, Microsoft Support, KB 5008383, CVE-2021-42291. The source for the limits of
  ownership in Section 1.4.
- *Delegating Administration by Using OU Objects* and *Creating an Organizational Unit Design*, Microsoft Learn.
- *Active Directory Security Groups*, Microsoft Learn. The source for `Account Operators` and `Pre-Windows 2000
  Compatible Access`.
- *Audit Directory Service Changes*, *Audit Directory Service Access*, *Audit Security Group Management* and *Audit User
  Account Management*, and the descriptions of the events of Appendix B, Microsoft Learn.
- *Security Descriptor Definition Language*, Microsoft Learn.

## Microsoft protocol specifications

- *[MS-ADTS]: Active Directory Technical Specification*, the sections on access rights, on `AdminSDHolder` and on the
  owner of an object.
- *[MS-DTYP]: Windows Data Types*, the sections on the security descriptor and on the access check.

## Security literature

- J. Dunagan, A. X. Zheng, D. R. Simon, *Heat-ray: Combating Identity Snowball Attacks Using Machine Learning,
  Combinatorial Optimization and Attack Graphs*, SOSP 2009. The source for the term in Section 6.3.
- NIST Special Publication 800-53, revision 5, controls AC-2, *Account Management*, AC-5, *Separation of Duties*, and
  AC-6, *Least Privilege*.
- CIS Critical Security Controls, version 8, control 6, *Access Control Management*.
- ISO/IEC 27002:2022, controls 5.15, *Access control*, 5.18, *Access rights*, and 8.2, *Privileged access rights*.
- MITRE ATT&CK. *Account Manipulation*, technique T1098, and *Permission Groups Discovery: Domain Groups*, technique
  T1069.002.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *Local Administration in a Domain: Local Identities, Access Tokens and Windows LAPS*, cited here as *Local
  Administration*.
- *File Services and Authorization: Shares, Permissions and Effective Access*, cited here as *File Services*.
- *Account Lifecycle and Password Policy: Owners, States and Rules*, cited here as *Account Lifecycle*.
- `scenarios/AD-06-locksmith/briefing.md`: the public briefing of the family.
- `scenarios/AD-06-locksmith/engagement.yaml`: the engagement contract.
- `scenarios/AD-06-locksmith/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
