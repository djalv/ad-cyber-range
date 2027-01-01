# References {#references data-label="Appendix D"}

## Microsoft documentation

- *Service Control Manager*, *Database of Installed Services*, *Service Startup* and *Service Record List*, Microsoft
  Learn. The source for Chapter 1.
- *Service Security and Access Rights*, Microsoft Learn. The source for Sections 5.2 to 5.5, including the sentence on
  *Change configuration*.
- *LocalSystem Account*, *LocalService Account*, *NetworkService Account* and *Service User Accounts*, Microsoft Learn.
  The source for Chapter 2.
- *SERVICE_SID_INFO* and *SERVICE_REQUIRED_PRIVILEGES_INFO*, Microsoft Learn. The source for Section 3.4.
- *Impersonate a client after authentication*, security policy setting, Microsoft Learn. The source for Section 3.3.
- *Mandatory Integrity Control*, Microsoft Learn. The source for Section 3.5.
- *Inheritance (Processes and Threads)* and *Handle Inheritance*, Microsoft Learn. The source for Sections 4.3 and 4.4.
- *CreateProcessW function*, Microsoft Learn. The source for Section 6.4.
- *Dynamic-link library search order*, Microsoft Learn. The source for Section 6.5.
- *Registry Key Security and Access Rights*, Microsoft Learn. The source for Section 7.2.
- The descriptions of the events 4657, 4663, 4670, 4688 and 4697, Microsoft Learn. The source for Chapter 10.
- *Troubleshoot unexpected reboots using system event logs*, Microsoft Learn. It describes event 7045.
- *App Control for Business*, Microsoft Learn.
- *Microsoft Security Servicing Criteria for Windows*, Microsoft Security Response Center. The source for Section 8.1.

## Security literature

- MITRE ATT&CK, *Create or Modify System Process: Windows Service*, technique T1543.003.
- MITRE ATT&CK, *Hijack Execution Flow*, technique T1574, with its sub-techniques on the permissions of service files,
  on those of service registry keys and on unquoted paths.
- MITRE CWE-428, *Unquoted Search Path or Element*.
- CIS Critical Security Controls, version 8, controls 4 and 5, on secure configuration and on accounts.

## AD Cyber Range documentation

- *Active Directory Fundamentals: Identity, Kerberos and Service Accounts*, the platform's first study text, cited here
  as *Fundamentals*.
- *Local Administration in a Domain*, cited here as *Local Administration*.
- *File Services and Authorization: Shares, Permissions and Effective Access*, cited here as *File Services*.
- `scenarios/AD-07-legacy/briefing.md`: the public briefing of the family.
- `scenarios/AD-07-legacy/engagement.yaml`: the engagement contract.
- `scenarios/AD-07-legacy/family.yaml`: the topology of the family.
- `docs/acceptance-gates.md`: the gates G0 to G6.
- `docs/evaluation.md`: training modes, rubric, engagement mode and evidence.
- ADR-0021, *Engagement mode: realistic objectives and evidence instead of flags*.
- ADR-0035, *The student starts as the client's external assessor*, and ADR-0052, *A question about one computer starts
  with a session on it*.
