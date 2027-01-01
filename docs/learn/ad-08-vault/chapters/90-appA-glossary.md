# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* are in the glossary of that text.

Additional entropy
:   A secret of the program's own that goes into the key with which DPAPI protects its data. (4.4)

App-bound encryption
:   Protection in which a service checks which program asks for a key, and not only which user. (7.3)

Blob
:   The result of protecting data with DPAPI: the encrypted data with everything that is needed to decrypt it, except
    the key. (4.2)

Cached logon
:   A verifier with which a computer can check a domain user's password if no domain controller can be reached. (2.4)

Credential Guard
:   A function of Windows that holds the secrets of the logon in an isolated environment beside Windows. (8.2)

Credential Manager
:   The store for credentials that Windows offers to each user and their programs. (3.1)

Data Protection API (DPAPI)
:   The interface with which a program has data encrypted for a user or a computer, without handling a key. (4.1)

Decoy
:   An entry or account that nobody has a reason to use, so that its use is an alarm. (11.4)

Entry for Windows
:   An entry of Credential Manager that the authentication of Windows uses by itself, and whose secret is not returned
    to programs. (3.3)

Generic entry
:   An entry of Credential Manager that belongs to a program. Every program of the same user can read it with its
    secret. (3.3)

Master key
:   A random value from which the keys of the blobs are derived. It is stored in the profile, protected by the user's
    password. (5.1)

Persistence
:   How long an entry of Credential Manager lasts, and whether it can follow the user. (3.4)

Prepared profile
:   A profile into which an organization puts settings or entries before its user begins to work. (1.5)

Recovery key of the domain
:   The private key with which domain controllers open the second lock on the master keys of the domain's users. (6.2)

Reusable secret
:   Something with which one can log on until it is changed: a password, a hash or a private key. (2.2)

Roaming profile
:   A profile that is kept on a server and follows the user from computer to computer. (1.2)

Surplus
:   What a stored identity reaches and the owner of the profile does not. (9.3)

User profile
:   The files and registry settings that Windows keeps for one user on one computer. (1.1)

Verifier
:   A value with which a typed password can be checked and nobody can log on. (2.2)
