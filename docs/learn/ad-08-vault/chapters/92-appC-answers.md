# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. Nothing. The profile is created at the first logon on this computer.
2. To Windows, a program runs as the user who started it. Everything that is open to the user is open to the program.
3. The system and the administrators of the computer.
4. `Roaming` belongs to the person and can follow them to other computers, `Local` belongs to this computer. What lies
   in the first may exist in several places.
5. It exists in every profile that was prepared in this way, on every computer, and reaches everybody who ever gets one.
   Its correction has to start with the preparation.

## Chapter 2

1. Kerberos authenticates them with the logon of the morning. Access is then decided by their groups.
2. Only the hash, and only where the same local account has the same password. A cached logon is a verifier, and an
   expired ticket is refused.
3. They belong to the user. Nobody has to cross a boundary of the system in order to reach them from the user's session.
4. Whose they are, with what the identities may do, and whether they work.
5. That whoever acts as them in their ordinary session may also act as the administrator.

## Chapter 3

1. Target, type, user, persistence and date. Never the secret.
2. To Windows both are programs of the same user. It checks who is asking and does not know for which program an entry
   was made.
3. It can be used. A connection to its target succeeds for whoever acts as the user, and what the identity may do there
   is what counts.
4. The account does not exist, is disabled or has expired, or its password was changed after the entry was written. All
   of this is in the directory.
5. Examples: an administrator connects from the user's computer with their own account and the box is ticked; a tool
   takes the entries along to a new computer.

## Chapter 4

1. Everybody who has the program has the key. It is the same for all users and cannot be changed without a new program.
2. Nowhere. It returns the blob, and the program stores it.
3. Only the list of permissions of the file or key in which the blob lies. Every program on the computer could unprotect
   it.
4. Nothing with the blob alone. They need the master key from the same disk and, in order to open it, the user's
   password or the recovery key of the domain. They will therefore test guesses.
5. DPAPI protects data for an identity. The program runs with this identity, so the answer is the intended one. The
   defect lies in the fact that the program runs.

## Chapter 5

1. Each change of the password would require all protected data to be found and encrypted anew, wherever programs have
   put it.
2. Which master key is needed. Not what the data is, and not the key itself.
3. They are lost, because nobody can open the master keys. Otherwise every administrator could read what users have
   stored by resetting a password.
4. Those that were stored in the profile. The change of the user's password does not affect the copy.
5. There may be data that was protected with them, and the computer does not know where.

## Chapter 6

1. Each master key of a domain user has a second lock. After a reset a domain controller opens it for the user.
2. The copy of the master key that was protected with the domain's public key is sent, and the master key comes back, if
   it belongs to the user who asks.
3. Nothing. They also need files with master keys and protected data.
4. The second lock on old master keys can still be opened with the same private key, which cannot be exchanged.
5. In one sentence about the design: as in every domain, its administrators can recover what users have protected. It is
   no finding.

## Chapter 7

1. The database is encrypted with this key. Whoever obtains it has everything in the database.
2. Without a password manager people use few passwords, and the same ones in several places. For most, this is the
   greater risk.
3. Little. An administrator can get around the check. It is aimed at other programs of the same user.
4. Security: every program in the session can open it. Availability: after a reset of the account's password it may be
   lost.
5. The people need another place for their passwords, and the passwords in the file have to be changed.

## Chapter 8

1. The administrator and the system can read everything inside of Windows, its kernel included. Better protection would
   be in their hands too.
2. Use it: connect to the file server as the stored identity. It cannot extract the secret.
3. Examples: generic entries, passwords in browsers and password managers, text files, local accounts.
4. "The version has it on by default if the requirements are met. Its state was not read yet." It is a hypothesis.
5. It isolates the secrets of the logon and entries for Windows. It decides nothing about which entries exist and what
   they open.

## Chapter 9

1. No. Whoever is in the profile of the administrator could do more without the entry. It is how separation should look.
2. The refusal for the owner of the profile, and the success with the stored identity, for the same object.
3. Identity, and much of validity. The directory shows groups, state and the date of the password.
4. All three: the number of profiles, of computers, and of people who can come to one of them. The last is 40 or more.
5. The log shows the same name for everybody, so an action cannot be attributed to a person.

## Chapter 10

1. Each access appears under the person's own name.
2. Whether the rights of an account are small enough for its password to be stored. They are if its publication would be
   acceptable.
3. Examples: connections that relied on a stored entry ask for a password or fail; some people write their passwords
   into a file.
4. The separation of the two accounts. Whoever reaches the ordinary profile now has both.
5. Removing the entry and granting a group access; a password manager; a shorter timeout.

## Chapter 11

1. Programs read entries all the time as part of their work. Real cases drown in ordinary ones.
2. The account that was logged on and the one that was used. Together they say who acted with somebody else's identity.
3. Whether the user's password was reset after all, and if not, on which computer and by which process the recovery was
   requested.
4. One task has the same computers, target and hours, so everything else stands out. Five tasks together look like
   anything.
5. An owner and a note that says what it is, and no rights.

## Chapter 12

1. By collecting secrets. Notes, screenshots and reports are then further places where they are stored.
2. It is one change in one place and affects every copy of the entry, known or unknown. Removal has to reach every
   profile.
3. That somebody or some program still uses it and was overlooked when the new way was made.
4. A logon with an account that has no profile yet. The new profile must not contain the entry.
5. For example: "The entry for `srv-hall` names the account `m.ostrow`, which was disabled in March; it cannot be used
   and should be removed."

## Chapter 13

1. Everybody at the counter received the same entries, `assessor` included. The own profile shows what the others have.
2. `dc01`. The directory shows whether the account exists, whether it is enabled and when its password was set.
3. It is listed, with its target and user. The site is not part of the network, and nothing may be tried there.
4. `files01`. The record contains the account that read, the time and the document, and can be connected with the
   address.
5. The machines, their addresses and the network are the same. The distribution is a matter of the platform.

## Chapter 14

1. The preparation takes place at the first logon. Only a new profile shows what it does.
2. Examples: an entry that no longer works; an entry for an identity that the work needs; a password for a supplier's
   site; the keys in the profile.
3. A list shows that an entry exists. What the file server answers depends on groups and permissions, and only the use
   shows it.
4. The records, which is the auditing of logons with other credentials and of access to files.
5. That no entry of the counter opens more than the work requires, which entries were examined in which places, and what
   could not be examined. It can recommend that useless entries be removed.

## Chapter 15

1. No. The contract forbids the deletion of anything that belongs to the client, and the prepared profile does. What the
   counter needs is answered by asking, and by the description of the work.
2. The state of the account and the date of its password, compared with the date of the entry. A failed attempt counts
   against the limits and proves less than the dates.
3. The refusal of the document to `assessor`, and its opening with the identity of the entry.
4. The entry with target, user and place, and that the program reveals the secret to its user. Not the secret, and no
   picture of it.
5. Each entry, its identity, whether it works, and the step at which it left the list. It says that no exposure was
   found by this examination, and what was not examined.
