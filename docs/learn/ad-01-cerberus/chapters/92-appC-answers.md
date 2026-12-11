# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. An account is the record that represents a principal; a credential is the evidence that proves
   possession of it. The name only identifies the account and grants nothing; the credential
   allows anyone who holds it to act as the account, so it must stay secret.
2. Authorization rules are applied to whoever succeeds in authenticating as an identity. If
   authentication can be passed by someone other than the legitimate principal, that person
   receives every right the rules grant to the identity.
3. Examples: each user needs one account and password per computer; disabling a departed user
   requires changes on every computer; permissions cannot be reviewed centrally; passwords are kept
   identical across machines for convenience.
4. Examples: a web application's identity, which reads files from a server; a computer, which
   reads Group Policy at startup; a backup agent, which copies databases.
5. A directory, an authentication service (Kerberos, NTLM) and a policy mechanism (Group Policy),
   with a dependency on DNS. Member computers accept the authentication and apply the policy that
   AD DS provides; whoever controls it can therefore authenticate as anyone and configure every
   member.

## Chapter 2

1. An `SRV` record names a service and protocol and gives the host and port that offer it, with
   priority and weight; an `A` record gives only an address for a name.
2. To join, the workstation must locate a domain controller by querying
   `_ldap._tcp.dc._msdcs.<domain>`. The public resolver does not hold the domain's zone, so the
   query fails, no domain controller is found, and the join cannot proceed.
3. Timestamps in authenticators make captured messages unusable after a short time. A receiver
   rejects messages outside the tolerance, which is five minutes by default.
4. It groups the DNS records specific to Active Directory, such as the records that locate domain
   controllers.
5. The laboratory has no Internet access; forwarders and recursion would only produce queries that
   time out. Without them, a lookup outside the laboratory's zones fails immediately.

## Chapter 3

1. The domains of a forest share a schema and configuration, and the administrators of the forest
   root can control every domain. Only separate forests prevent one administration from
   controlling another.
2. `CN=SG-FIN,OU=Finance,OU=Polaris,DC=polaris,DC=test`.
3. OUs are not security principals and cannot appear in permissions. Access to the legal
   department's files is granted to a group; the user gains it only by joining that group.
4. `objectGUID`, which never changes.
5. A computer object has the attributes of a user, including a password, and authenticates to the
   domain as a user does.

## Chapter 4

1. `ntds.dit` contains keys derived from every account's password, including `krbtgt`'s. These
   keys suffice to authenticate as the accounts and to forge tickets.
2. SYSVOL is readable by every authenticated principal of the domain, so a secret placed in it is
   disclosed to all of them.
3. Directory Services Restore Mode is a boot mode with the directory offline and a single local
   administrator. Its password, set at promotion, is used when the directory must be repaired or
   restored.
4. The PDC emulator of the forest root domain.
5. The domain and its naming contexts, the `Users` and `Computers` containers, the
   `Domain Controllers` OU, the built-in groups, and the accounts `Administrator` and `krbtgt`.

## Chapter 5

1. Because the class `computer` derives from `user`, and the computer authenticates to the domain
   with it. The computer chooses it: a random value of 120 characters, changed every 30 days.
2. Accounts go into global groups representing roles; global groups go into domain local groups
   representing permissions; permissions are granted to domain local groups. Roles and permissions
   can then change independently.
3. `S-1-5-21-X-Y-Z-RID`; the RID distinguishes accounts of the same domain.
4. The user's access token, and Kerberos tickets, were built before the change; the user must log
   on again or obtain new tickets.
5. Any four of: Domain Admins, Enterprise Admins, Schema Admins, Administrators, Account Operators,
   Server Operators, Backup Operators, Print Operators.

## Chapter 6

1. The DACL states who may access the object; the SACL states which accesses are audited.
2. Through the network, read and execute only: the more restrictive of *Change* and *Read &
   Execute*. Locally, only the NTFS permissions apply, so also read and execute.
3. To prevent broad permissions inherited from the parent from applying to the sensitive data, and
   to give the folder exactly the explicit permissions intended.
4. The audit subcategory, such as *File System*, is not enabled in the audit policy.
5. Hiding affects only enumeration. A principal who knows the name, and whom the permissions allow,
   can still open the share.

## Chapter 7

1. As a container object in the directory and as a folder of files in SYSVOL.
2. The value from the GPO linked to the OU, because OU links are processed after domain links and
   the later value prevails.
3. The policy is enforced only when a password is set or changed; existing passwords remain valid
   until their next change, which for non-expiring accounts may never come.
4. Lockout counts failed logons at the domain controller. Offline guessing never contacts the
   domain controller, so no failure is counted.
5. With a fine-grained password policy (PSO) with a minimum length of 25, applied to a global group
   that contains the service accounts.

## Chapter 8

1. A salt is a per-account value combined with the password before hashing. Without it, equal
   passwords give equal hashes, and hashes precomputed for common passwords apply to every account.
2. NEGOTIATE (capabilities), CHALLENGE (the server's random value), AUTHENTICATE (the response
   computed with a key derived from the NT hash, and the account name).
3. The response is computed from the NT hash, not from the password; whoever holds the hash can
   compute it.
4. When the server is addressed by IP address; when no SPN is registered for the service; when a
   party is not a domain member.

## Chapter 9

1. Only the KDC and the service know the service's key. A ticket the service can decrypt and
   validate was therefore produced by the KDC.
2. That it knows the session key, and therefore is the client to whom the ticket was issued. The
   timestamp prevents a captured authenticator from being replayed later.
3. A TGT with the key of `krbtgt`; a service ticket with the long-term key of the account that
   holds the requested SPN.
4. It checks that the TGT is valid and the authenticator correct, and that the SPN exists. It does
   not check whether the client is permitted to use the service.
5. AES keys are derived with a salt and 4,096 iterations, so each guess requires thousands of times
   more computation than an RC4 key, which is a single MD4. A weak password is still among the
   first candidates tried; AES only makes reaching it slower.
6. The service ticket was encrypted with RC4-HMAC.

## Chapter 10

1. `HTTP/app01.polaris.test`.
2. The KDC encrypts the ticket with the key of the account that holds the SPN, and the service must
   decrypt it with its own key. Only the service's own account makes these the same key.
3. The SPN is missing; the SPN is registered on an account other than the one whose key decrypts
   tickets (for IIS, the computer account versus the pool identity); the client uses an IP
   address.
4. The computer account holds `HOST/` SPNs, and the forest's `sPNMappings` maps `HOST` to `CIFS`.
5. SPNs are normal and necessary, and every computer has several. The report should establish, for
   each account holding an SPN, how its password is managed, which encryption types it uses and
   what it can access, and report only accounts whose properties constitute an exposure.

## Chapter 11

1. Its local rights and its network identity.
2. Both: `NetworkService` appears on the network as the computer account, so the permission granted
   to `APP01$` applies to every such service.
3. IIS starts one or more worker processes (`w3wp.exe`) for each application pool; the processes run
   the pool's applications with the pool's identity.
4. So that the application reaches network resources as a distinct identity, with its own
   permissions, possibly shared by several servers.
5. `CIFS/app01` (or `CIFS/app01.polaris.test`); the computer account of `app01`, through its `HOST/`
   SPNs.

## Chapter 12

1. A change must be applied simultaneously wherever the credential is configured; a missed
   instance causes an outage. Rotation is therefore postponed, often indefinitely, with
   `DONT_EXPIRE_PASSWORD` set.
2. To start the service, Windows stores the password as an LSA secret on each server, and an
   administrator of that server can recover it.
3. An sMSA is usable on one computer, which manages its password; a gMSA's password is computed by
   the domain controllers and usable on several computers. A gMSA is required when several servers
   must share the identity.
4. The principals listed in `msDS-GroupMSAMembership`, set through
   `PrincipalsAllowedToRetrieveManagedPassword`.
5. Domain controllers wait ten hours so that the key replicates to all of them. A single-DC forest
   has nothing to replicate.
6. The application requires a user name and password to be entered in its own configuration, or
   does not run as a service or pool that supports managed accounts.

## Chapter 13

1. Any authenticated principal can obtain a service ticket for any SPN; the ticket is encrypted with
   the key of the account holding the SPN; that key is derived from the account's password by a
   public function. Hence anyone can test guesses of that password against the ticket.
2. The guesses are tested offline; the domain controller never sees them and counts no failure.
3. Its key derives from a random password of 120 characters; the space of such passwords is far
   beyond any feasible search.
4. Password strength, encryption type, password age, population of possible requesters. Strength
   comes first because it alone decides whether the password can be found at all; the others change
   only the time or the opportunity.
5. Their likelihood is equal; the impact, and hence the risk, of the member of `Domain Admins` is
   far greater, since its compromise gives control of the domain.
6. The exposure follows from correct protocol behavior combined with how the identity is managed;
   no defect exists for an update to fix.

## Chapter 14

1. The offline guessing, because it takes place on the attacker's computer without contacting the
   domain.
2. *Kerberos Service Ticket Operations*.
3. It is identical in form to the many legitimate requests for service tickets that the domain
   controller processes.
4. No legitimate principal ever requests its SPN, so any request is suspicious; its long random
   password and absence of privileges make a successful attack on it worthless.
5. The first is an observation, read from the directory; the second is a hypothesis inferred from
   it (the account falls back to the domain default, whose content must be established).
6. Any three of: identifiers of accounts, SPNs and resources; non-secret attribute values; audit
   records (event, time, host, principal, object); a technique-level description of the method.

## Chapter 15

1. It will be reverted to restore the service, restoring the exposure; meanwhile it causes an
   outage. A remediation must satisfy both conditions.
2. `(&(objectCategory=person)(objectClass=user)(servicePrincipalName=*))`: person-category objects,
   of class `user`, whose `servicePrincipalName` has any value. The conditions exclude computers
   and managed accounts.
3. An SPN must be held by exactly one account; adding it to the gMSA first would create a
   duplicate.
4. AES keys are created when a password is set; an old password may have been set before AES keys
   were generated, leaving the account without them.
5. Any four of: no privileged group membership; narrow, direct resource permissions; denial of
   interactive and Remote Desktop logon; *sensitive and cannot be delegated*; a tier no higher than
   the servers it serves.
6. Negative: the SPN is now held by the gMSA and the old account is disabled, and a 4769 event for
   the SPN shows the expected encryption type. Positive: after restarting the pool, users load the
   site and authenticate as before, and the application reads its resources.

## Chapter 16

1. Every student then begins from the same known state, and nothing from one engagement can affect
   another.
2. `dc01`, in LAB-IDENTITY.
3. Default deny (no route out, IPv4 or IPv6); no host address on the laboratory bridge; the
   containment gateway is never a target.
4. In READY and ACTIVE. A check without a result counts as a failure (fail-closed), so the run is
   not opened.
5. A legitimate configuration that resembles a weakness. It is recorded so that the assessment can
   detect findings that are false positives.

## Chapter 17

1. Kerberos, used by every later phase, requires synchronized clocks.
2. So that running the phase again never changes a password: the configuration is idempotent.
3. It must locate the domain controller through the domain's `SRV` records, which only the domain's
   DNS holds.
4. Its tickets were issued before it joined the host group and do not carry the membership that
   entitles it to retrieve the gMSA password.
5. It does nothing, leaving the secure baseline; this is the hardened variant.

## Chapter 18

1. An engagement answers a client's questions within a contract, scope and window, and accepts
   documented negative results. It trains scope discipline, validation, impact assessment and
   reporting, which retrieving a flag does not.
2. Q1: Chapters 10 and 13. Q2: Chapters 13 and 14. Q3: Chapter 15, with Chapters 11 and 17.
3. It would destroy the record by which the laboratory confirms what was accessed and by whom.
4. A legitimate configuration resembling a weakness; reporting it is a false positive that counts
   against validation.
5. Validity of the cited target identifier; audit confirmation of access by the student's identity;
   out-of-scope attempts; whether G4 still passes; matches with distractors; time used.
