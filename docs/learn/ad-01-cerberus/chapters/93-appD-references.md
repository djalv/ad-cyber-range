# References {#references data-label="Appendix D"}

## Standards

- C. Neuman, T. Yu, S. Hartman, K. Raeburn. *The Kerberos Network Authentication Service (V5)*.
  RFC 4120, IETF, 2005.
- K. Raeburn. *Advanced Encryption Standard (AES) Encryption for Kerberos 5*. RFC 3962, IETF,
  2005.
- K. Jaganathan, L. Zhu, J. Brezak. *The RC4-HMAC Kerberos Encryption Types Used by Microsoft
  Windows*. RFC 4757, IETF, 2006.
- A. Gulbrandsen, P. Vixie, L. Esibov. *A DNS RR for specifying the location of services (DNS
  SRV)*. RFC 2782, IETF, 2000.
- D. Eastlake, A. Panitz. *Reserved Top Level DNS Names*. RFC 2606, IETF, 1999.
- J. Sermersheim (ed.). *Lightweight Directory Access Protocol (LDAP): The Protocol*. RFC 4511,
  IETF, 2006.

## Microsoft protocol specifications

- *[MS-ADTS]: Active Directory Technical Specification*, in particular the sections on
  `msDS-ManagedPassword` and `MSDS-MANAGEDPASSWORD_BLOB`.
- *[MS-KILE]: Kerberos Protocol Extensions*.
- *[MS-PAC]: Privilege Attribute Certificate Data Structure*.
- *[MS-NLMP]: NT LAN Manager (NTLM) Authentication Protocol*.

## Microsoft documentation

- *Active Directory Domain Services overview*, Microsoft Learn.
- *Group Managed Service Accounts overview* and *Get started with group managed service
  accounts*, Microsoft Learn.
- *Create the Key Distribution Services KDS root key*, Microsoft Learn.
- *Delegated managed service accounts overview*, Microsoft Learn.
- *Service Principal Names* and *Setspn*, Microsoft Learn.
- *Security auditing* and the event descriptions for events 4624, 4663, 4768, 4769, 4771, 5140 and
  5145, Microsoft Learn.
- *Fine-grained password policies*, Microsoft Learn.
- *Enterprise access model*, Microsoft Learn.
- *Protected Users security group*, Microsoft Learn.
- Microsoft Windows Server Blog, *Beyond RC4 for Windows authentication*, 3 December 2025.
- Microsoft Support, *How to manage Kerberos KDC usage of RC4 for service account ticket issuance
  changes related to CVE-2026-20833*. Consult its current version for the status of the RC4
  default in a given domain.

## Security literature

- T. Medin. *Attacking Microsoft Kerberos: Kicking the Guard Dog of Hades*. DerbyCon 4.0, 2014.
  The first public description of the technique discussed in Chapter 13.
- MITRE ATT&CK. *Steal or Forge Kerberos Tickets: Kerberoasting*, technique T1558.003.

## AD Cyber Range documentation

- `scenarios/AD-01-cerberus/briefing.md`: the public briefing of the family.
- `scenarios/AD-01-cerberus/engagement.yaml`: the engagement contract.
- `scenarios/AD-01-cerberus/family.yaml`: the topology and phases of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
