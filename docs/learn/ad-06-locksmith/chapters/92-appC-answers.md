# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. A file is a thing. A group is named in the permissions of other things. Whoever changes the group changes the access
   to everything that names it.
2. Nothing. The rights belong to the identity, and the domain controller decides whatever program asks.
3. They own the accounts, unless they worked as members of the administrators' group. An owner may read and change the
   permissions, and so obtain any right. The owner is a field beside the list and not an entry in it.
4. From the class, which gives every user the same explicit entries, and from the unit, whose inheritable entries both
   received.
5. Two of these: the SACL; the permissions of objects that do not admit the account; the reason for an entry, which is
   stored nowhere.

## Chapter 2

1. They have the right to delete children on the unit that contains it.
2. Its holder may write the list, and can therefore add an entry that gives them everything else.
3. Not a new password, which is an operation with a right of its own. They can change every attribute, and so several
   that nobody had in mind.
4. From a deletion by mistake. It does not stop somebody who may modify the permissions: they remove the entry first.
5. For example: "Members of `SG-Marketing` may write the attribute `member` of the groups in the unit `Marketing`, by an
   entry on that unit." It names who, what, over what, and where the right was written.

## Chapter 3

1. The first allows the writing of one attribute, the telephone number. The second allows the writing of all attributes
   of the object.
2. The set contains `pwdLastSet`, which is needed, and with it `userAccountControl`, `accountExpires` and others, which
   are not. The single attribute can be delegated.
3. *Change password*. It requires the old password, so that it is useful only to the holder.
4. No. Membership is written on the group, and they have no right over the group.
5. It was named somewhere else, for example in the permissions of a folder. What it opens has changed.

## Chapter 4

1. No. The entry applies to this unit only and is not passed on.
2. With users: to change all attributes of the accounts. With all descendants: the same for the groups, which includes
   their members, and for the units.
3. On the object that the console names as its origin. The correction affects every other object that inherits the
   entry.
4. The class gives them full control on each user, explicitly. Explicit entries are read before inherited ones, a deny
   included.
5. It was moved into a unit that the help desk looks after. Or an entry was written on the unit, or on one above it.

## Chapter 5

1. The account is protected. Its list is that of the template, and it refuses what the unit would pass on.
2. The process SDProp on the PDC emulator. Within the hour it replaced the list by that of `AdminSDHolder`.
3. For example the account of a service that is an administrator of servers, and a member of a group that the
   organization made for the administration of its computers. Members of the help desk are another good answer.
4. The list of the template remained on the object, with inheritance switched off. Let this one object inherit again,
   and remove the old mark.
5. It contains accounts that *were* protected and no longer are administrators. It also misses a new member until the
   process has run, and all who are powerful in other ways. The groups have to be read.

## Chapter 6

1. The right is worth what the group opens, and this is decided elsewhere.
2. The reset is noticed first, by the holder whose password no longer works, and cannot be undone. A membership can be
   removed again, and is seen only by those who look.
3. The one that nobody needs. From the description it may be the right of the help desk over `SG-Projects`, or that of
   `SG-Projects` over the unit. Ask those who look after the group and the unit what each is for.
4. The session has the token from before the change. A new logon is required.
5. "The help desk may write the members of `SG-Board`, and can therefore decide who reads the folder of the board."
   Whether a path leads on to the domain would have to be shown.

## Chapter 7

1. Read and write `lockoutTime`, on descendant User objects of the unit, for the group of the help desk.
2. An entry that is a little too wide then reaches the group, and with it the folder. If the group is elsewhere, the
   same mistake has no consequence there.
3. It has rights over the accounts and groups of all units, while the help desk looks after some. Its rights include
   creation, deletion and group membership, which are not the work. In addition Microsoft advises against it, and its
   members become protected accounts.
4. By reading the explicit entries of the unit, which are the sum of the three. It cannot be found out which entries
   belong to which occasion, who asked and why. At most the logs show when.
5. Which tasks they do, in examples of last week; for which accounts; who in Marketing does them; until when; and who
   agrees for the department.

## Chapter 8

1. What is missing is reported by those who cannot work, and what is too much is reported by nobody. Each request adds a
   right, and none removes one.
2. Two of these: other objects were moved into the unit; a group under it was used to open something; the role group
   received new members; the work was given to somebody else.
3. Those that are overtaken or overdue, because their entries look modest: one attribute of a group that opens something
   valuable, or a right of somebody who has left the role. It also misses the right to modify permissions or owner, and
   ownership.
4. No finding of access, since nobody can use it. Write a remark: the entry can be removed, it shows that an account or
   group was deleted while its rights remained, and the process for closing should include this step.
5. That of the help desk. Twelve accounts are more than three, and they are used all day on ordinary workstations by
   people who open attachments and answer strangers.

## Chapter 9

1. From the object: who can change the groups that open the personnel files, and who can become one of those people?
   Then see whether the help desk is among them.
2. It was inherited by three hundred objects. In the table it appears once, at its origin.
3. When the question concerns a valuable object and somebody does hold the right of the class, for example because
   `Account Operators` has members.
4. Two of these: they may delete the children of the unit; they own the account; they belong to a group that the tool
   did not consider; they can add themselves to a group that has the right.
5. The entry with its origin, that nobody could say what it is for, and that no consequence was found. It is a
   recommendation to remove it after a check, and not a finding of impact.

## Chapter 10

1. The subcategory was not active; the SACL of the unit does not ask for it; the change was made on another domain
   controller. Another: the log no longer reaches back so far.
2. One records the value that was deleted, and the other the value that was added. The *Correlation ID* connects them.
3. Those of the unit: one change of the attribute `nTSecurityDescriptor`, with the old and the new value. The two
   hundred users have none.
4. An event of the management of groups, such as 4728, with a member of the help desk as the one who made the change. It
   does not show the person at the keyboard, nor the entry that made the change possible.
5. Its list differed from the template and was replaced. Somebody had changed it. Ask who, when and for which purpose,
   and look for the same change in other places.

## Chapter 11

1. So that the work never stops. If the new entry is wrong, the old one still carries the help desk while it is being
   repaired.
2. The entry remains on the unit, and reaches every other group there and each one created later.
3. The members of those groups, their permissions and their owners. What was added with the right stays when the right
   is removed.
4. Refused: a member of the help desk changes the description of a test account. Succeeds: the same person unlocks a
   locked test account.
5. By a membership in the role group, with the date of its end agreed and noted at the beginning. No entry is written.
   The membership is removed on that day, and the removal is verified after a new logon.

## Chapter 12

1. `dc01` for who can change the group, and `files01` for what it opens.
2. In the unit of the department, below the top unit of the company. It inherits from both, and from the domain.
3. The agreed work of the help desk, and what is not its work.
4. Replication, since there is one domain controller. The new token is still needed.
5. That the report refers to this run, and that the document was opened in it.

## Chapter 13

1. The entries of the classes and those that Windows writes on the domain and its containers. None that the organization
   added.
2. The plan is the reference, and the gates can compare the directory with it. The same plan gives the same entries each
   time.
3. Two of these: the help desk can set new passwords for staff; `Account Operators` has full control on each user;
   `Everyone` may change passwords; accounts may write some of their own details.
4. G4, because a member of the help desk can no longer do a part of the agreed work.
5. Each refusal is the answer to a request that was made with an account that could log on. It is a measured limit.
   Together with the positive tests of G4, it describes the delegation from both sides.

## Chapter 14

1. Because the subject is a right to change, and reading may leave a doubt about it. One is enough to prove the
   consequence, and every further one burdens the client.
2. The object, the attribute, its value before, the time, the purpose, and how it will be undone.
3. Do not use it. Report it as read: the entry, its origin, who holds it, which account it reaches and what this account
   can do. Say that it was not tried, because the contract forbids it and the service would stop.
4. Almost all entries say nothing about the organization, and the few that do have to be found without losing one. The
   comparison of a page with three tasks is short.
5. That no right was found to reach further than its work. What was examined, with which account and by which method;
   what could not be read; and the entries that look suspicious, each with the reason why it is in order.
