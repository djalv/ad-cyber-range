# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* are in the glossary of that text.

Change configuration
:   The right over a service that includes the choice of its program and its account. (5.3)

Consequence
:   What the identity of a service can do, on its computer and, if it was shown, elsewhere. (8.3, 8.5)

Database of services
:   The part of the registry in which the Service Control Manager keeps one key for each service. (1.3)

Exposed
:   Said of a service if somebody with fewer rights decides what it does. (11.7)

Handle
:   A number that stands for an object that was opened, with the rights that were granted at that moment. (4.4)

Impersonation
:   Acting with the token of a client for the time of one request. (3.3)

Inherited handle
:   A handle that a child process received from its parent, with the rights that the parent was granted. (4.4)

Integrity level
:   A label that prevents a process from writing to objects of a higher level. (3.5)

Legacy application
:   An application on which an organization depends and that nobody there can change or explain any more. (9.1)

Local boundary
:   The boundary between an ordinary user and the administrator or the system of one computer. (8.1)

`LocalSystem`
:   The identity of the operating system, and the default identity of a service. (2.3)

Privilege
:   An authority in the token that concerns the system as a whole and no single object. (3.2)

Required privileges
:   A list in the configuration of a service. Privileges that are not on it are removed from the token at the start.
    (3.4)

Restricted service SID
:   A setting with which a service can write only to objects that name it, or a few others, expressly. (3.4)

Search order
:   The order of the folders in which a program looks for a library. (6.5)

Security boundary
:   A separation between parties with different levels of trust that only a rule can open. (8.1)

Service
:   A program that Windows starts and supervises according to a stored configuration, without a logged-on person. (1.1)

Service Control Manager (SCM)
:   The component of Windows that keeps the database of services, starts them, and decides who may change what. (1.2)

Service SID
:   An SID that belongs to one service, whatever its account. (3.1)

Session 0
:   The session in which services run and no person works. (1.1)

Unquoted path
:   A path with spaces and without quotation marks, which can be read in more than one way. (6.4)

Virtual account
:   An identity that Windows creates and manages for one service, under the name `NT SERVICE\` and that of the service.
    (2.5)

Wrapper
:   A program that answers the Service Control Manager on behalf of an ordinary program. (6.1)
