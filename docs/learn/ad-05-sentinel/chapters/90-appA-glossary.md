# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* are in the glossary of that text.

Account lockout
:   The refusal of every password for an account, for a time, after a number of consecutive wrong ones. (6.1)

Accumulated access
:   The access that a person keeps from earlier roles. (1.3)

Authoritative source
:   The part of an organization that can say who works there, in which role and until when. (1.7)

Blocklist
:   A list of common, expected or disclosed passwords with which a new password is compared. (5.4)

Change of a password
:   The replacement of a password by its holder, who presents the old one. (5.2)

Deleted object lifetime
:   The time for which the Recycle Bin keeps a deleted object whole. (2.7)

Disabled account
:   An account whose flag `ACCOUNTDISABLE` is set. New logons are refused. (2.3)

Emergency account
:   An administrative account that is kept for the case in which the ordinary ones fail. (8.6)

Expired account
:   An account whose date in `accountExpires` has passed. (2.4)

Fine-grained password policy
:   A complete password and lockout policy for selected users and global groups, held in a Password Settings Object. (7.1)

Inactive account
:   An account without a logon for a period that the organization has chosen. (11.4)

Initial password
:   The first password of an account, chosen by somebody other than its holder. (5.6)

Joiner, mover, leaver
:   A person who begins to work, changes role or stops, as the cause of a change of the account. (1.1)

`lastLogon`
:   The last logon that one domain controller verified. Exact and not replicated. (3.2)

`lastLogonTimestamp`
:   The last logon as all domain controllers know it, 9 to 14 days late. (3.2)

Life cycle
:   The sequence of changes that an account should undergo because the work of its holder changes. (1.1)

Locked account
:   An account that the lockout policy refuses at present. (2.6)

Lockout duration
:   The time for which an account stays locked. (6.3)

Lockout threshold
:   The count of wrong passwords at which an account is locked. `0` means never. (6.3)

Observation window
:   The time after the last wrong password at which the count starts again. (6.2)

Owner of an account
:   The person who can say why the account exists and must be asked before it is changed or closed. (1.6)

Password filter
:   A program on a domain controller that examines every new password and can refuse it. (5.4)

Password guessing
:   Trying passwords against one account at a live service. (9.1)

Password Settings Object (PSO)
:   The directory object that holds a fine-grained password policy. (7.2)

Password spraying
:   Trying few passwords against each of many accounts at a live service. (9.1)

PDC emulator
:   The operations master role whose holder keeps the domain's count of wrong passwords and applies its account policies.
    (4.4, 6.4)

Precedence
:   The number that ranks fine-grained policies. The lowest prevails. (7.4)

Recycle Bin
:   An option of a forest that keeps deleted objects with all their attributes for a time. (2.7)

Reset of a password
:   The replacement of a password by somebody with the right to do so, without the old one. (5.2)

Resulting policy
:   The one password policy that applies to an account. (7.4)

Shadow group
:   A global group whose members are kept equal to the accounts of an organizational unit. (7.3)

Shared account
:   An account whose password several people know. (1.5)

Unowned account
:   An account for which nobody can say why it exists. (8.1)

Unresolved account
:   In a review, an account for which no owner was found and nobody could be asked. (11.5)
