# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. Any two of: to install and join the computer before the domain knows it; to administer it when no domain controller can be reached
   or the secure channel is broken; to isolate work done by parts of the system.
2. An administrator can act as the system itself, and the system must be able to read the database in order to verify logons.
3. The built-in `Administrator`, renamed. The RID identifies it.
4. Both are the built-in `Administrator` of a computer. They are different principals, issued by different computers: a permission granted
   to one means nothing for the other.
5. No. Every computer can satisfy the policy with the same password.

## Chapter 2

1. The group exists on every computer with the same SID. Membership on one computer gives nothing on another, so the computer has to be named.
2. Yes. An administrator can take ownership of the folder and restore the permission, or use the backup privilege. The refusal is an obstacle
   and not a boundary.
3. A privilege authorizes an operation once the session exists and appears in the token. A logon right decides whether a session of a given type may be
   created at all.
4. `Domain Admins`.
5. The direct members may include domain groups, whose members, possibly through further groups, are administrators as well. They are found in
   the directory.

## Chapter 3

1. The computer `srv-a`. No other computer recognizes the account.
2. Examples: a permission granted to one does not apply to the other; disabling one leaves the other enabled; changing one password does not
   change the other; one may be an administrator and the other not.
3. No. The SIDs differ, so they are two identities. They share a credential: whoever can prove to be the first can prove to be the second.
4. The dates say when the passwords were set and nothing about their values. Different passwords may be set at the same moment, and the same
   password at different ones.
5. Logons with local accounts on member computers, which are verified and recorded only there.

## Chapter 4

1. An account is a record held by an authority. A session is the presence of an authenticated principal on a computer, with a beginning, an end and an
   identifier.
2. Type 3, network.
3. In an interactive logon the computer keeps the credentials so that the user can reach other resources without typing the password again. In a
   network logon the client proves its identity to the server without handing over anything reusable.
4. The administrator's reusable credentials, held in the memory of the workstation, and therefore the administrator's identity on every computer that accepts it.
5. No. The denial prevails.

## Chapter 5

1. The command window received the filtered token of the interactive logon, in which administrative privileges are absent and `Administrators` serves only to
   deny. The window must be started with elevation.
2. No. Elevation creates a new process. The token of the running one does not change.
3. It is not subject to UAC. It receives a single, full token, and its programs are elevated without a question.
4. A logon; a membership; elevated execution.
5. UAC is not a security boundary. A person who holds the password of an administrator can consent to the elevation, or use an account or channel that UAC does not
   filter.

## Chapter 6

1. TCP 445. Access is restricted by permission to administrators of the computer; the `$` only hides the name.
2. The UAC remote restriction: the network logon of a local account other than the built-in `Administrator` receives a filtered token.
3. Kerberos needs a third party that knows the client's key. Only the account's own computer knows a local account, so there is
   no such party unless Windows provides a local one.
4. It removes the remote restriction for the computer's local accounts, so that every local administrator receives a full token in a network logon.
   Domain accounts and the built-in `Administrator` are not affected.
5. The session is a network logon and leaves on the server nothing with which it could prove the administrator's identity to another computer.

## Chapter 7

1. Nothing that can be obtained on one computer may be usable as an administrator's credential on the other.
2. Equal machine SIDs. The password in the image is unchanged.
3. Guessing the password has become infeasible. Its reuse is unaffected: control of one computer still yields a value that all of them accept.
4. Each computer is a possible starting point, and it is enough for an attacker to control the weakest of them.
5. No. The account leaves reusable credentials on each workstation it visits with ordinary Remote Desktop. Whoever controls one workstation can obtain an identity that
   administers all of them.

## Chapter 8

1. The computer itself. No single system sets, or could disclose while setting, the passwords of all computers.
2. If the directory cannot be reached, the change must not take place. Otherwise the account would have a password that nobody can read.
3. The attribute is encrypted. The technician has the permission to read it and is not the principal, or a member of the group, that can decrypt it.
4. The expiration time on each computer's object. It shows which computers have a managed password and whether it is being rotated.
5. Examples: a second local administrator, which LAPS does not manage, has the same password on both; one of the servers is outside the policy's units and has kept
   the old password; a domain account administers both and has sessions on them.

## Chapter 9

1. An audit record that names it identifies a person. It can be disabled when that person leaves without disturbing the others, and its password does not have
   to be distributed.
2. A privileged account never logs on to a computer of a less trusted tier. An interactive logon leaves reusable credentials on the destination, where whoever controls that
   computer can obtain them.
3. The SID is in the token of every local administrator, including those that nobody has listed. The policy does not depend on an inventory.
4. It grants control of the whole server in order to permit one operation. A permission on the service, or a constrained remote session, is sufficient.
5. When the server cannot reach the domain, and generally at the console, with the password read from LAPS.

## Chapter 10

1. On the file server only: it is both the computer logged on to (4624) and the authority for the account (4776).
2. *Account Domain*, which shows `SRV-A` in one case and `EXAMPLE` in the other. The SID distinguishes them as well.
3. A session was opened and holds administrative privileges: it could administer. That it did is not established until a later event of the same session shows an
   operation.
4. It is a different identity from `SRV-A\localadmin`, issued by another authority. A common row would assert that they are the same.
5. By two successful authentications with the same credential, each recorded by an event on its own computer. The report cites the events and states the method,
   without the value.

## Chapter 11

1. If the new accounts did not work on some computer, and the old ones were already disabled, nobody could administer it to correct the error.
2. An unknown dependency, such as a monthly task, shows itself while the account can still be enabled again in a moment.
3. Not necessarily. A computer keeps the old password until it has processed the policy and rotated. An expiration time on every computer's object shows that each has done
   so.
4. Negative: the old password is refused on every computer where it was valid. Positive: a technician performs a normal task on each kind of computer with the
   new account.
5. The next server installed by the script will have the shared account again.

## Chapter 12

1. Three: those of `files01`, `ledger01` and `ws01`.
2. No. The two servers are in the same segment, and their traffic is delivered directly. Neither the gateway's rules nor its logs concern it; only the servers' own firewall,
   identities and logs do.
3. That its reader refers to the document of that run. The identifier is generated for each run and is valid for no other.
4. On `dc01` it is a group of the domain, shared by the domain controllers, and not a group in a local database.
5. That of the hypervisor, or of the platform's controller, over the virtual machines. They belong to the laboratory, are out of scope, and are not part of the client's
   organization.

## Chapter 13

1. `Domain Admins` is a member of `Administrators`; `Domain Users` is a member of `Users`; the computer has a built-in `Administrator`.
2. The password is stored on the computer's own object in the directory, which the join creates.
3. The expiration time on the member's computer object, together with event 10018 on the member.
4. LAPS replaces the password of the account it manages, so a tool that administers the computers with a stored copy of that password stops working.
5. Any two of: the help desk's administrative membership on several computers; the built-in `Administrator` of each member; the group that can read the stored
   passwords.

## Chapter 14

1. Who can administer which computer, and by what right. A wrong reading would be to deliver a list of everything that departs from a security guide.
2. Repeated failures may lock an account that the help desk uses, which is prohibited and disturbs the client.
3. It creates an access that the client's configuration did not contain. From then on the matrix describes the assessor's change, and the client's system has been altered.
4. The statement that no unintended access was found, the paths that were examined, and the test at which each attempt ended, with evidence.
5. Chapters 8 (Windows LAPS), 9 (separate administrative accounts) and 11 (the order of the changes and their verification).
