# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* are in the glossary of that text.

Access mask
:   The number whose bits are the rights that an entry allows or denies. (2.1)

`adminCount`
:   An attribute that has the value 1 on an object that is, or once was, protected by the template. (5.2)

`AdminSDHolder`
:   The object in the container `System` whose list of permissions is the template for protected accounts. (5.2)

Applies to
:   The phrase in which a console states how far an entry is inherited and to which classes. (4.2)

Boundary
:   The set of things that a role is meant to be able to do. (6.5)

Canonical order
:   Explicit before inherited, near before distant, and within each group deny before allow. (4.4)

Chain
:   A sequence of memberships and rights that leads from an identity to an object none of its own entries names. (6.3)

Change password
:   The extended right to replace a password by presenting the old one. (3.4)

Control access
:   The right to carry out an operation that has a right of its own. (2.1)

Default security descriptor
:   The descriptor that the schema prescribes for every new object of a class. (1.5)

Delegation
:   The gift of certain rights over certain objects to a role, so that it can do a piece of administration. (7.1)

Delegation of Control Wizard
:   The assistant of the console that writes the entries of common tasks on a unit. (7.5)

Dormant entry
:   An entry that is wrong and has no effect at present. (8.6)

Effective access
:   The result of the comparison of an account's token with an object's list. (9.5)

Extended right
:   A right over an operation, named by a GUID, for example *Reset password*. (3.4)

Inherited object type
:   The GUID in an entry that names the class of object on which the inherited entry takes effect. (4.2)

Object type
:   The GUID in an entry that names the attribute, set, operation or class to which the right applies. (3.1)

Origin
:   The object on which an inherited entry was written. (4.3)

Overdue, overtaken
:   Said of a right whose end was forgotten, or whose surroundings changed. (8.2)

Owner
:   The principal that may read and change the permissions of an object without any entry. (1.4)

Owner Rights
:   The special identity `S-1-3-4`. An entry for it replaces the implicit rights of the owner. (1.4)

Property set
:   Several attributes with a common GUID, which an entry can name together. (3.3)

Protected account
:   An account or group whose list is kept equal to that of the template. (5.3)

Protected DACL
:   A list that refuses inheritable entries from above. (4.6)

Reset password
:   The extended right to set a new password without knowing the old one. (3.4)

SDProp
:   The process that compares protected objects with the template, every 60 minutes by default. (5.2)

Trustee
:   The principal that an entry names. (4.3)

Validated write
:   A right to write an attribute if the value passes a check. (3.5)
