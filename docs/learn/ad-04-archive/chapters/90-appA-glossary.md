# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* or *Local Administration in a Domain* are in the glossaries of those texts.

Access-based enumeration
:   An option of a share that leaves out of a listing the files and folders the user may not read. (1.5)

Access control entry (ACE)
:   One line of a list: a type, a trustee, an access mask and inheritance flags. (2.2)

Access mask
:   The number whose bits are the rights an entry allows, denies or audits. (2.3)

Access review
:   A periodic confirmation, by the owner of a folder, of the people who have access to it. (8.7)

AGDLP
:   The chain accounts, global groups, domain local groups, permissions. (6.3)

Apparent fault
:   An unusual configuration whose access is intended. (7.6)

Basic permission
:   A fixed combination of rights with a name, such as *Modify*. (2.4)

Bypass traverse checking
:   The privilege, given to every user by default, by which the folders on the way to a file are not checked. (3.6)

Canonical order
:   The order in which Windows keeps entries: explicit before inherited, near before distant, and within each group deny
    before allow. (3.3)

Classification
:   The assignment of information to a class, with the audience that the class permits. (6.5)

Converted entries
:   Inherited entries that became explicit when inheritance was disabled. (3.4)

Dormant fault
:   A missing protection that has no effect because another one holds. (5.2, 7.6)

Drift
:   The growth, over time, of the distance between the planned and the effective access. (7.1)

Effective access
:   The rights a person would actually obtain on an object, all groups, entries, privileges and doors considered. (4.7)

Explicit entry, inherited entry
:   An entry set on the object itself; an entry copied from a folder above. (3.2)

Handle
:   What a program receives when a file is opened. It carries the rights that were granted at that moment. (4.6)

Hidden share
:   A share whose name ends in `$` and that programs leave out of lists. It is not protected by this. (1.4)

Negative test
:   A test that shows that an access which should not exist does not. (10.4)

Owner
:   The principal that may always read an object's descriptor and change its DACL. (2.5)

Plan of access
:   A table of folders, classes, owners and the roles meant to read and to change each. (6.6)

Positive test
:   A test that shows that an access which should exist exists. (10.4)

Protected folder
:   A folder whose DACL does not accept entries from above. (3.4)

Resource group
:   A group that stands for a right on a resource and contains role groups. (6.2)

Role group
:   A group that stands for what people are or do in the organization, and contains accounts. (6.2)

SDDL
:   The text form of a security descriptor. (2.7)

Share
:   A name under which a server publishes a folder to the network, with permissions of its own. (1.1)

Share permission
:   One of the three levels *Read*, *Change* and *Full Control*, applied to everything under a share. (1.3)

Trustee
:   The principal that an entry concerns, stored as a SID. (2.2)
