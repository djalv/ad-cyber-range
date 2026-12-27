# References {#references data-label="Appendix D"}

## Microsoft documentation

- *Windows LAPS overview*, *Windows LAPS concepts and architecture*, *Configure policy settings for Windows LAPS*, *Get started with Windows LAPS and
  Windows Server Active Directory*, *Windows LAPS technical reference* and *Use Windows LAPS event logs*, Microsoft Learn.
- *Local accounts* and *Security identifiers*, Microsoft Learn.
- *How User Account Control works* and *User Account Control settings and configuration*, Microsoft Learn.
- *Description of User Account Control and remote restrictions in Windows*, Microsoft Learn. The source for
  `LocalAccountTokenFilterPolicy`.
- *Administrator protection*, Microsoft Learn. Consult its current version for the availability of the feature.
- *Administrative tools and logon types*, Microsoft Learn. The source for the table of Section 4.3.
- *Enterprise access model*, Microsoft Learn.
- *Deny access to this computer from the network* and the other pages of *User Rights Assignment*, Microsoft Learn.
- *Protect Remote Desktop credentials with Remote Credential Guard*, Microsoft Learn.
- The event descriptions for events 4624, 4648, 4672, 4732 and 4776, Microsoft Learn.
- Microsoft Support, *KB5020282: Account lockout available for built-in local administrators*.
- Microsoft Security Bulletin MS14-025, *Vulnerability in Group Policy Preferences could allow elevation of privilege*, 2014.
- Windows IT Pro Blog, *The evolution of Windows authentication* and *Advancing Windows security: Disabling NTLM by default*. Consult the blog
  for the status of the local KDC.

## Microsoft protocol specifications

- *[MS-SAMR]: Security Account Manager (SAM) Remote Protocol*.
- *[MS-NLMP]: NT LAN Manager (NTLM) Authentication Protocol*.
- *[MS-DTYP]: Windows Data Types*, the section on well-known SIDs.

## Security literature

- MITRE ATT&CK. *Valid Accounts: Local Accounts*, technique T1078.003, and *Use Alternate Authentication Material: Pass the Hash*, technique
  T1550.002.
- Microsoft. *Mitigating Pass-the-Hash (PtH) Attacks and Other Credential Theft*, versions 1 and 2, 2012 and 2014. The origin of the tier model and of the
  local account SIDs of Section 9.3.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here as *Fundamentals*.
- `scenarios/AD-03-echo/briefing.md`: the public briefing of the family.
- `scenarios/AD-03-echo/engagement.yaml`: the engagement contract.
- `scenarios/AD-03-echo/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
