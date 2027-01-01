# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. The permissions of the files and folders can go with them, if the copying tool is told to keep them. Otherwise the
   copies inherit from their new folder. The share and its permissions certainly do not: they are configuration of the
   first server.
2. That a share of that name exists. It says nothing about whether the user can open it, or read anything in it.
3. A wrong password is refused at the session setup. The missing right to a file is noticed when the file is opened, the
   fourth step, unless the share has already refused.
4. Those who had no permission to read no longer see its name. Those who had still have it, and can open the folder by
   its path. No access has been removed.
5. Each share has its own permissions, and a request is checked against those of the share through which it comes.

## Chapter 2

1. The principal it named no longer exists, or cannot be looked up at this moment. It admits nobody, because SIDs are
   not issued twice. It is untidy, and not dangerous.
2. They can list the names in the folder. They cannot read the files by virtue of this entry, because it is not passed
   on to them.
3. It lets every member, and every program that runs as one, change the list and admit others. Working with documents
   requires only *Modify*.
4. They own it. If they can still reach it, they may change its DACL and give themselves access, unless an entry for
   `OWNER RIGHTS` prevents it.
5. Every user of the domain, since the local group contains `Domain Users`, and `Authenticated Users` as well.

## Chapter 3

1. Yes. Explicit entries are read before inherited ones, so the allow settles the request before the deny is reached.
2. Nobody, in either case. Converting keeps the same access. What changes is that later corrections of the folder above
   do not reach it.
3. One of them was moved there from another folder of the same volume and kept its permissions.
4. No. With the privilege to bypass traverse checking, which everybody has by default, only the file's own descriptor is
   consulted. If it admits the person and the path is known, the file opens.
5. Everywhere else the permissions follow from the folder above. The interruptions are the only places where something
   different can be found.

## Chapter 4

1. The deny has to be read before the allow for `Projects-Write`. This is the case if the deny is set explicitly on
   `Projects`, since explicit denies come first. Removing Carla from `Projects-Write` would achieve the same without a
   deny.
2. The person may read and not write. The first program asks for both rights and is refused as a whole. The second asks
   only to read.
3. No. The session was created with a token that still contains the group. The change takes effect with the next logon.
4. That user; the owner, who can change the list; whoever holds the privilege to back up files; and the administrators,
   who can take ownership. The last three by office or by power, and not by an entry.
5. Access is obtained by a person with a token, which contains all the groups of that person. Two members of the same
   group may have different effective access.

## Chapter 5

1. The share gives *Change*, the larger of the two levels. The folder gives *Modify*, through the first group. In
   common: read, write, create and delete. That the two rights come from different groups does not matter.
2. It moves the decision to the files. If their permissions are correct, nobody obtains more than intended.
3. For example: "The folder can be read by every account of the domain, and only the share's permission keeps them out.
   This has no effect today, and would have one as soon as the share were widened or the folder published again."
4. Only the permissions of the files. It opens them by the local path, with the rights of its own account.
5. Any two of: the person's session has older groups; the calculation was made from another computer and omits local
   groups; a group was evaluated and not a person; the access uses a privilege or another path.

## Chapter 6

1. It is right today and will not follow the person. When they change position, nothing reminds anybody of it, and no
   single place shows all such entries.
2. The employee's move changes the membership in role groups. Opening the folder to another department changes the
   members of the resource group. The permission on the folder changes in neither case.
3. No. The members of the groups, and the groups inside them, may have changed without any trace on the file server.
4. What the folder contains, in which class it falls, and what its owner intends.
5. They can reconstruct one from the names of groups, the structure of the folders, the content and the client's
   answers. They must say that it is a reconstruction, and on what it rests.

## Chapter 7

1. Requests to add access are made by those who lack it. Nobody asks for the removal of what they do not miss. Each
   addition is reasonable, and nothing subtracts.
2. Any three of: an explicit entry or an interrupted inheritance deeper in the tree; files that were moved and kept old
   permissions; a second share; membership and nesting; content that changed.
3. For example: "Any account of the domain can read the firm's tenders. One document in `Tenders`, with prices not yet
   submitted, was opened with an ordinary account. The access comes from an entry for `Users` that the folder inherits
   from the root of the volume."
4. It proves no more, since the same entry admits to all, and it creates a second copy of the client's data, for which
   the assessor is now responsible.
5. The permissions of the folders behind the share, above all for the wide principals, and whether the content is meant
   for everybody.

## Chapter 8

1. The plan. Without it, the others say who *can* read, and nothing says who *should*.
2. Four, one at each place, together with the folder at the top if it is not one of them.
3. It represents everybody whom no list names, including a newly created or compromised account. An access by this row
   is the widest possible, and no folder's list shows it under that name.
4. A calculated cell follows from both lists and the groups. An observed one records what happened to one account on one
   path. The first covers everybody and may contain an error in reasoning. The second cannot be wrong about its case,
   and says nothing about others.
5. Owners know people, and can judge whether a person still needs access. The name of a group does not tell them who is
   in it today.

## Chapter 9

1. An entry in the SACL of the file, or one that it inherits, for the accounts and the kind of access concerned.
2. It records that a right was *used*. An access that was refused did not take place, so there is nothing to record. The
   failed request appears in 4656.
3. Successful 5145 events, because the share admitted the requests, and nothing about the refusals.
4. The *Logon ID* of the event leads to the 4624 with which the session began, and to its source address. The 5140 of
   the same session contains the address as well.
5. The person was added to a group that already had the access, or that group was put into another. The evidence is an
   event of group management, on the domain controller if the group belongs to the domain.

## Chapter 10

1. It leaves the wrong allow in place and adds a second entry to explain. It may also be read after an explicit allow
   and have no effect. Removing the allow is enough.
2. Between adding the new groups and removing the wide entry. The people concerned have to log on again, so that their
   tokens contain the groups.
3. No. It has only been shown that the unintended access is gone. The intended one has to be tested as well.
4. A folder that cannot be listed may contain a file that can be opened. A test that stops at the list does not notice.
5. The observation of who uses the folder, which would have shown the account that runs the report.

## Chapter 11

1. `files01` for the permissions of the folder, and `dc01` for the members of the domain's groups.
2. It is a local group that contains, by default, the domain's users as a whole. Nobody has to add them one by one.
3. That the report refers to this run, and that its author reached the document. It is generated for the run, so it
   cannot be known otherwise, and the rest of the document adds nothing to the proof.
4. Because a real client seldom has one. To reconstruct it, and to state how certain the reconstruction is, is part of
   the work.
5. None. The gateway, the hypervisor and the controller are out of scope, and the client does not own them.

## Chapter 12

1. The entries of the folders name the groups, and an entry can only name a principal that exists.
2. The documents would keep what they received from the volume when they were created, which commonly lets every user
   read. The folder would look closed while the documents in it were open to anybody who knows the path.
3. Accesses that precede it are not recorded, and the record could not be trusted to be complete.
4. Any two of: a folder that the whole staff reads; the administrative shares; the entries of the administrators and the
   system; protected folders; the account `assessor`.
5. G4 of positive tests. G5, in the `hardened` variant, of negative ones.

## Chapter 13

1. To say who can read its files, to its own clients and at any time, and not only to close one gap.
2. It shows the client what already works and must not be broken, prevents false alarms, and proves that the assessor
   examined more than the one finding.
3. By reporting the permission itself: the identity, the entry and the folder. The report states that no document was
   changed to prove it, and why.
4. A difference has two sides. Without the intended access, a wide permission cannot be told from a mistaken one.
5. The statement that no unintended reading was found, the folders, shares, groups and identities that were examined,
   the requests that were refused, and what could not be examined.
