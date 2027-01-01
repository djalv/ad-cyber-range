# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. Nobody is there to type a name and a password when it starts. Windows has to know beforehand as whom to start it.
2. The service runs as `LocalSystem`, which is the default.
3. The entry may have been changed while the service was running. The process keeps its token until the next start.
4. Requests to the service and its code. Both depend on the program and not on a list.
5. The program was chosen by whoever wrote or installed it, and the account by whoever configured the service, perhaps
   years later. Nobody compared the two.

## Chapter 2

1. Every service that runs as `NetworkService` can then read the contracts. A virtual account has an SID of its own, to
   which the folder can be opened alone.
2. Nothing is ever refused, so no failure tells what is needed.
3. Every service of `STAGE01` that appears on the network as the computer: those of `LocalSystem`, `NetworkService` and
   the virtual accounts.
4. Domain user accounts and local user accounts.
5. A group managed service account with the right to read the share, and an entry on the local folder. An identity of
   its own lets the share be opened to this program and not to the whole computer.

## Chapter 3

1. User Account Control splits the token of a person who logs on interactively. A service receives the full token of its
   account.
2. Examples: `SeBackupPrivilege` reads any file and `SeRestorePrivilege` writes any file, both past the lists.
   `SeTakeOwnershipPrivilege` makes its holder the owner, who may then change the list.
3. Services act for clients. With the client's token they are allowed what the client is allowed, and need not decide it
   themselves.
4. Access for one service alone, without an account of its own and without opening the object to other services of the
   same account.
5. It is right that an ordinary process cannot write into the process of a service. Missing are the program file, its
   folder and the configuration, which are protected only by their lists.

## Chapter 4

1. As the same virtual account. A child receives a copy of its parent's token.
2. The check took place when the object was opened. The handle is the result, and it says nothing about who holds it.
3. The handle was marked as inheritable, and the parent asked for inheritance when it started the child.
4. An inherited handle. It exists only in running processes, and every list can be correct.
5. The converter runs with the rights of the service. Whoever can change it decides what these rights are used for.

## Chapter 5

1. The configuration may be open to them: with the right to change it they name another program.
2. Start, stop and query. Not the change of the configuration, of the permissions or of the owner.
3. By default, a service grants reading to users who are logged on locally, and nothing to those who come over the
   network.
4. As an exposure whose effect waits for the next start. The restart will come, so the missing right is a delay. The
   report names the start type and the usual interval between restarts.
5. `0x30` is start and stop, which concern availability. `0xF01FF` is full control and includes the choice of the
   program and the account.

## Chapter 6

1. The list of the folder and those of the folders above it, and the owner. Somebody who may delete and create there can
   replace the file.
2. A library is sought in the folder of the program first. A new file with the right name is loaded without any existing
   file being changed.
3. Whether anybody but an administrator can create a file at one of the places that Windows tries earlier.
4. The data, because it usually affects the result and not what runs. This has to be checked, since some programs treat
   data as instructions.
5. The service, and perhaps its users, then need the right to write in the folder of the program. This same right
   decides what runs.

## Chapter 7

1. The registry key of the service has a list of its own. Whoever may set values there changes the path without asking
   the Service Control Manager.
2. The key of every service of the computer, unless a key protects itself from inheritance.
3. Those that name instructions: a library to load, a program or script to start.
4. Everybody who can log on can act as that account, on every computer where it is valid.
5. Whether the files with their folders and the registry keys were reviewed as well.

## Chapter 8

1. There is no boundary between the two. An administrator may do this by design and has gained nothing.
2. More rights, a say in what the service does, and an effect. Without the first nothing is gained, without the second
   nothing can be done, and without the third it is postponed.
3. The people differ who can log on and use the entry, and so can the identity of the service and what the server holds.
4. For example: a share on the other server that grants access to the computer account, and one access with it. Or a
   stored credential that is valid there, and one logon.
5. Set apart those that came with Windows and compare them with the original. For the others, find out who decides about
   them and whether they need this identity.

## Chapter 9

1. The gain is invisible, and a mistake would be visible and theirs.
2. Only that `LocalSystem` suffices, which is true for nearly every program.
3. Files with the permissions of a folder in a new place, and an entry or an account from the day of the move.
4. It was made in the same way, nobody uses it, and so nobody looks at it. It usually has no owner and no end.
5. First at the list of the service, for more than start and stop. Then at the files and folders, the keys and the
   identity, as for every other service.

## Chapter 10

1. The logon in which it happened, and so the session and the computer from which somebody came.
2. The installation of 2019, if the log reaches that far. Nothing about the exchange.
3. That somebody wrote to the key directly and did not use the Service Control Manager.
4. Some programs receive a password as an argument. It would then be readable for everybody who may read the log.
5. For example: "Since 3 May, changes to the keys and folders of the nine services have been recorded, and none was.
   About the time before, the log says nothing."

## Chapter 11

1. An administrator can put any file there. The signature and the comparison with a fresh installation say more.
2. First: who is in `Users` here, and who has the right to log on. Then, for example: "The 30 people of the company,
   eight of whom log on to this server daily, can replace the program."
3. What is missing shows itself there as a refusal, and no work depends on the copy.
4. Too much. Nobody with fewer rights decides what it does, and its identity has more than it needs.
5. "Not readable with the account provided", and whom to ask. Not "in order".

## Chapter 12

1. Correct lists end the exposure at once and hardly touch the service. A new identity can stop it, and then everything
   is often undone.
2. The process still has the old identity. The change is tested only at the next start, which may come on a night when
   nobody is watching.
3. An ordinary account tries to create a file there and is refused. The service runs its next cycle and its result is
   complete.
4. Examples: a server of its own, logon for administrators only, application control, auditing of folder and key, an
   owner and a date for the replacement.
5. When there are signs that somebody used the exposure, or when this cannot be excluded for an important computer.
   Other ways back may have been prepared.

## Chapter 13

1. By default, the configuration of a service can be read only by those who are logged on locally. The question cannot
   be answered from the network.
2. The wrapper, its configuration, and the program that it starts.
3. It may be changed without harming the work of the night. The briefing says that it is installed in the same way as
   the planner.
4. `dc01`, which knows the members of the group.
5. That the reader had more rights on `app01` than they were given, on this run.

## Chapter 14

1. The freshly installed server, which exists after phase 4, before the family's own services are added.
2. Examples: services of Windows that run as `LocalSystem`; the sessions of Operations and of `assessor` on the server;
   the right of an operator to restart one service, if it was decided.
3. A service can be running and do nothing. The plan is the work that the client needs.
4. G4, which is evaluated again at the end of the engagement.
5. That no ordinary account can decide what one of the services runs, by which examination this was found, and what
   could not be examined.

## Chapter 15

1. No. Only the test copy may be touched.
2. Its entry, its files and their lists, the list of the service and of its key, and whether it was running.
3. The briefing says that both are installed in the same way. Whether this is true has to be checked by comparing them,
   which is reading.
4. Only what was shown. Without evidence of a way out, the sentence ends at `app01`.
5. That no ordinary account can make a program run with more rights than its own, for which services and by which of the
   three ways this was examined, and what the account could not read.
