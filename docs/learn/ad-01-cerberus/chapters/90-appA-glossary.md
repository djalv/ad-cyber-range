# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced.

Access control entry (ACE)
:   An entry of an access control list that allows, denies or audits specified rights for one
    trustee SID. (6.2)

Access token
:   The structure, built at logon, that holds a principal's SID, its group SIDs and its
    privileges, and against which access checks are made. (5.6)

Account
:   The record that represents a principal in a system: its names, identifiers, credential
    verification data and attributes. (1.2)

Active Directory Domain Services (AD DS)
:   Microsoft's directory service for Windows domains, combining an LDAP directory, Kerberos and
    NTLM authentication, and Group Policy. (1.6)

AGDLP
:   The practice of placing accounts in global groups, global groups in domain local groups, and
    granting permissions to domain local groups. (5.3)

Application pool
:   In IIS, a set of applications served by the same worker processes and running under the same
    identity. (11.4)

Attribute
:   A named property of a directory object, holding one or more values. (3.4)

Authentication
:   The verification that a requester is the account it claims to be. (1.3)

Authenticator
:   In Kerberos, a message encrypted with a session key that contains the client's name and a
    timestamp, proving possession of the session key and freshness. (9.2)

Authorization
:   The decision whether an authenticated identity may perform an operation on a resource. (1.3)

Class
:   The definition of a type of directory object, stating its mandatory and optional attributes.
    (3.5)

Computer account
:   The account of a domain-joined computer, of class `computer`, with a random password of 120
    characters rotated automatically. (5.2)

Container
:   A system-created directory object, of class `container`, that holds other objects; Group Policy
    cannot be linked to it. (3.6)

Credential
:   The evidence a principal presents to prove that it is an account, such as a password or a key.
    (1.2)

DACL (discretionary access control list)
:   The part of a security descriptor that states which access is allowed or denied to whom. (6.1)

Decoy account
:   An account created only to be observed, holding an SPN that no legitimate client uses, so that
    any request for it indicates suspicious activity. (14.4)

Directory service
:   A network service storing an organization's objects in a structured, hierarchical, replicated
    database, accessible through a standard protocol. (1.5)

Distinguished name (DN)
:   The name of a directory object, giving its full path from the object to the root of the
    domain. (3.7)

Distractor
:   A legitimate configuration, recorded in the private instructor manifest, that resembles a
    weakness and must not be reported as one. (16.6)

Domain
:   A partition of the directory with a common database, authentication and policy for its
    principals. (3.2)

Domain controller (DC)
:   A server running AD DS that holds a writable copy of its domain's directory. (4.1)

DSRM (Directory Services Restore Mode)
:   A boot mode of a domain controller with the directory offline, used for repair and restore.
    (4.4)

Encryption type (etype)
:   A Kerberos combination of encryption algorithm and key derivation function, such as RC4-HMAC or
    AES256-CTS-HMAC-SHA1-96. (9.3)

Engagement
:   An assessment carried out for a client under a contract stating questions, scope, window and
    prohibited actions. (18.1)

Fine-grained password policy
:   A Password Settings Object applying password and lockout settings to selected users and global
    groups. (7.4)

Forest
:   A set of domains sharing a schema, configuration and global catalog; the security boundary of
    Active Directory. (3.3)

Gate
:   A verification the platform performs before opening a run, such as G2 (containment) or G4
    (services). (16.5)

Global catalog (GC)
:   A domain controller holding a partial copy of every object of every domain in the forest.
    (4.5)

Group managed service account (gMSA)
:   A service account whose password the domain controllers compute and rotate, retrievable only by
    authorized principals, usable on several computers. (12.3)

Group Policy object (GPO)
:   A named set of configuration settings applied to the computers and users of the sites, domains
    or OUs to which it is linked. (7.1)

Hardened variant
:   The variant of a scenario family in which the risk condition is corrected and the legitimate
    service still works. (16.1)

Hypothesis
:   An inference from observations that has not been demonstrated. (14.5)

KDS root key
:   The forest-wide secret from which domain controllers compute gMSA passwords. (12.4)

Kerberoasting
:   The technique of requesting service tickets for SPNs held by accounts with passwords in order
    to guess those passwords offline. (13.2)

Key Distribution Center (KDC)
:   The Kerberos service, composed of the Authentication Service and the Ticket-Granting Service,
    that runs on every domain controller. (9.2)

krbtgt
:   The account whose key encrypts every ticket-granting ticket of a domain. (9.4)

LDAP (Lightweight Directory Access Protocol)
:   The standard protocol for querying and modifying a directory. (1.5)

Least privilege
:   The principle that every principal should hold only the rights its function requires. (6.6)

Long-term key
:   The secret a principal shares with the KDC, derived from its password for accounts with
    passwords. (9.2)

LSA secrets
:   A protected registry area in which Windows stores credentials such as the passwords of services
    running under user accounts. (12.2)

NT hash
:   The MD4 hash of a password encoded in UTF-16LE; unsalted. (8.2)

Observation
:   A fact recorded directly from the system, with its source. (14.5)

Offline guessing
:   Testing candidate passwords against captured material on one's own computer, without contacting
    the authenticating server for each guess. (13.2)

Organizational unit (OU)
:   An administrator-created container for organizing objects, delegating administration and
    linking Group Policy; not a security principal. (3.6)

PAC (Privilege Attribute Certificate)
:   The structure in a Kerberos ticket's authorization data that carries the client's SID and group
    SIDs, signed by the KDC. (9.6)

Pre-authentication
:   The Kerberos requirement that a client prove knowledge of its key, by an encrypted timestamp,
    before the KDC issues a TGT. (9.5)

Principal (security principal)
:   An entity that can be authenticated and to which access can be granted. (1.2)

Proof
:   A demonstration, within scope, that a hypothesis holds, supported by verifiable evidence.
    (14.5)

Realm
:   The set of principals served by one KDC database; in Active Directory, a domain, written in
    capitals. (9.2)

Relative identifier (RID)
:   The final component of a SID, identifying a principal within its domain. (5.4)

Run
:   One disposable instance of a laboratory, built for a single engagement and then destroyed.
    (16.1)

SACL (system access control list)
:   The part of a security descriptor that states which accesses are recorded in the audit log.
    (6.1)

Sanitized evidence
:   Evidence that contains no password, hash, ticket, key or token. (14.6)

Schema
:   The definitions of every class and attribute in a forest. (3.5)

Secure channel
:   The authenticated connection between a member computer and its domain's controllers,
    established with the computer account's password. (5.7)

Security identifier (SID)
:   A unique, never-reused value identifying a security principal in authorization decisions.
    (5.4)

Service account
:   A domain account that provides an identity to software rather than to a person. (12.1)

Service Principal Name (SPN)
:   The name by which Kerberos identifies a service instance, stored on the account under which the
    service runs. (10.1)

Service ticket
:   A Kerberos ticket for a specific service, encrypted with the long-term key of the account that
    holds the service's SPN. (9.5)

Session key
:   A temporary key generated by the KDC for one client and one service. (9.2)

Site
:   A set of well-connected IP subnets, used to optimize replication and client location. (4.5)

SRV record
:   A DNS record stating the host and port that provide a named service. (2.2)

SYSVOL
:   The replicated, domain-wide readable share holding Group Policy files and logon scripts. (4.2)

Ticket-granting ticket (TGT)
:   The ticket issued by the Authentication Service, encrypted with the `krbtgt` key, with which a
    client requests service tickets. (9.5)

userAccountControl
:   A bit-field attribute of user and computer accounts holding flags such as `ACCOUNTDISABLE` and
    `DONT_EXPIRE_PASSWORD`. (5.1)

Virtual account
:   A per-service local identity, `NT SERVICE\<name>`, that appears on the network as the computer.
    (11.2)
