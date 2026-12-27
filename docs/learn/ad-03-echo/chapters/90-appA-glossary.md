# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes from *Active
Directory Fundamentals* are in the glossary of that text.

Administrative share
:   A share, such as `C$` or `ADMIN$`, that Windows creates for administration and to which only administrators of the computer may
    connect. (6.1)

Administrator protection
:   A mechanism of Windows 11 that runs elevated programs under a separate, system-managed account, in place of the split token. (5.6)

Authority
:   The system that holds an account's record, verifies its credential and issues its SID: the domain, or one computer. (3.1)

Built-in Administrator
:   The local account whose RID is 500. It cannot be deleted, and is exempt from User Account Control by default. (1.3)

Cached logon verifier
:   A slow, salted value derived from a domain password, kept so that a user can log on while no domain controller is reachable. (4.4)

Confidential attribute
:   A directory attribute that the general permission to read an object's properties does not cover. (8.4)

Credential reuse
:   The use of the same secret as the credential of more than one account. (3.4)

Direct member, effective member
:   A principal listed in a group; a principal that belongs to it through any chain of groups. (2.5)

Directory Services Restore Mode (DSRM)
:   A start mode of a domain controller in which the directory is offline and a local administrator, with a password of its own, can log
    on. (1.6)

Double hop
:   The attempt to use, from inside a network logon on one computer, the same identity towards a third. It fails unless the identity is
    delegated. (6.5)

Elevation
:   The creation of a process with the full token of an administrator, after the person's consent. (5.3)

Emergency access account
:   An account kept for the loss of the ordinary means of administration, whose every use raises an alert. (9.5)

Enterprise access model
:   Microsoft's current model for privileged access, with control, management, and data and workload planes. It extends the tier model. (9.2)

Filtered token
:   The token of an administrator from which administrative privileges have been removed and in which administrative SIDs serve only to
    deny. (5.3)

Full token
:   The token of an administrator in which administrative SIDs and privileges are active. (5.3)

Generalization
:   The removal from an installed system of what is unique to it, so that its image can be copied. It does not change passwords. (1.4)

Integrity level
:   A label on processes and objects that prevents a less trusted process from modifying a more trusted object. (5.2)

Lateral movement
:   The movement from one computer to another with credentials obtained on the way. (7.3)

Local administrator
:   Any principal that is an effective member of a computer's `Administrators` group. (2.2)

Local group
:   A group held in one computer's database and usable in permissions only there. Its members may be local or domain principals. (2.1)

Logon ID
:   The identifier of a logon session, unique on one computer until it restarts, that links the events of the session. (4.1)

Logon right
:   The authority to log on to a computer in a particular way. (2.3)

Logon session
:   The period during which a computer treats an authenticated principal as present. (4.1)

Logon type
:   The number that records how a logon session arose. (4.2)

Machine SID
:   The identifier that a Windows installation generates for itself, and with which the SIDs of its local accounts begin. (1.4)

Pass the hash
:   The use of an NT hash, in place of the password, to authenticate through NTLM. (7.3)

Post-authentication action
:   What Windows LAPS does some time after the managed account has been used: normally, change the password and end the session. (8.7)

Privilege
:   The authority to perform a system-wide operation that no object's permissions govern. (2.3)

Restricted Groups
:   A Group Policy setting that fixes the complete membership of a local group. (2.4)

Reusable credentials
:   Material held in memory during a session, such as an NT hash or Kerberos keys and tickets, with which the identity can be used
    elsewhere. (4.3)

Security Accounts Manager (SAM)
:   The component that maintains a computer's local accounts and groups, and the database in which it keeps them. (1.2)

Security boundary
:   A line that cannot be crossed without an authorization given on the other side. (7.1)

Separate administrative account
:   An account that a person uses only for administrative tasks. (9.1)

Tier model
:   The division of an organization's computers by what their control implies, with the rule that a privileged account never logs on to a less
    trusted tier. (9.2)

UAC remote restriction
:   The rule by which a local administrator, other than the built-in one, receives a filtered token in a network logon. (6.3)

User Account Control (UAC)
:   The mechanism that gives an administrator who logs on interactively a filtered and a full token. (5.3)

Windows Local Administrator Password Solution (Windows LAPS)
:   The feature by which a computer generates, rotates and stores in a directory the password of one of its local administrators. (8.1)
