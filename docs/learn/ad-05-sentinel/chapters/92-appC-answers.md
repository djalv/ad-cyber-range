# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. Creation is demanded by somebody who cannot work without it. Nobody demands a closure. Accounts are therefore added
   by request and removed by memory.
2. Everything the colleague had accumulated from earlier roles, which the new person does not need.
3. It never belonged to one person, so that no departure ends it. Its password has to be changed, because the person who
   left still knows it.
4. Alone, that no logon was verified for about five months. Whether the person left, is on leave or works with something
   else has to be asked of the organization.
5. Here it is the person who can say why the account exists. In the security descriptor it is the principal that may
   change the permissions of the object, usually the group of whoever created it.

## Chapter 2

1. It is an ordinary account (512) that is disabled (2). Enabled, it shows 512.
2. The flag for a locked account is not maintained there. The state depends on the time and is computed on request, in
   `msDS-User-Account-Control-Computed`.
3. The session was opened before. The file server was given a ticket or a logon that was valid then, and does not ask
   again. The session has to be closed on the server, and others as well if they exist.
4. Accounts whose date in `accountExpires` has passed are enabled and cannot log on. Locked accounts too, for the
   moment.
5. Whoever knows or guesses the first password can log on and choose the next one, and is then its only holder. The
   disabled account refuses everybody.

## Chapter 3

1. Ask each of the three for `lastLogon` and take the latest.
2. The attribute may be up to 14 days behind for an account that was used this morning. The report contains people who
   work every day.
3. The password was never changed since the creation. Somebody other than the holder chose it, and knew it.
4. For example: parental leave; a task that runs twice a year; work only with a cloud service. An emergency account is
   another.
5. If the holder is known to have left, somebody else has used the account. An old logon shows only neglect.

## Chapter 4

1. To the local accounts of the computers in the unit *Sales*. To none of the accounts of people there.
2. In the attribute `minPwdLength` of the domain object.
3. Accounts that were created without naming a place are there. Nobody decided where they belong, and the habits that
   follow the tree do not reach them.
4. Whether the account is disabled, and which groups it still has. The move changed neither.
5. With a fine-grained password policy for a global group that contains its accounts.

## Chapter 5

1. None. The policy acts when a password is set.
2. In a change, the holder presents the old password, and every setting applies. In a reset, somebody else sets the
   password without the old one, and neither history nor minimum age applies.
3. The name of the company with a capital letter, the year and an exclamation mark. It has four classes of characters,
   and is among the first that anyone would try.
4. A greater length, a comparison of new passwords with a list of known ones, and a way to learn of a disclosed password
   and to force a change. In addition, a process that closes accounts, since the list of expired passwords no longer
   shows the forgotten ones.
5. The password was chosen and transmitted by others, perhaps according to a custom, and nobody has replaced it since.

## Chapter 6

1. One. The errors at 10:00, 10:08 and 10:16 follow each other within 10 minutes and give 3. The next comes 14 minutes
   after the last, and begins a new series.
2. The one with the PDC emulator role, if it is one of them, because all refusals are sent there. Otherwise neither: each
   shows only what passed through it.
3. If it were accepted, the one who guesses would learn that the guess was right, and the lock would have no effect.
4. A program or device that presents an old password at fixed times, such as a scheduled task or a script at logon. The
   event 4740 names the computer.
5. With a threshold of 3, people lock themselves out, and anybody can lock them out with three errors. Against a good
   password, ten attempts are as hopeless as three. Against a bad one, one attempt may be enough.

## Chapter 7

1. The one with precedence 50. A policy that names the user directly comes first, and the number decides only among
   policies of the same step.
2. None. The winning policy brings all its settings, and a threshold of 0 means no lockout. The domain's value is not
   added.
3. By a global group with the accounts of the unit, to which the policy applies. An account that is created later and not
   added to the group has the domain's policy, and nothing reports it.
4. That the domain's threshold is 10, that service accounts may have a policy of their own, that an ordinary account
   cannot read such policies, and who can supply the information.
5. The resulting policy of each account, and a `pwdLastSet` later than the introduction of the policy.

## Chapter 8

1. Attention. The holder notices locks, changed passwords and documents that they did not write, and reports them.
2. They have accumulated groups over many years, and few people still know what the accounts are for.
3. For example: "The account `jmarch` belonged to a bookbinder who left in June, according to the personnel office. It
   is enabled, has no expiry, and belongs to the group that reads the customers' price agreements. Its password was
   assigned at creation and never changed. One agreement was opened with it, reference 2231, as the server's record
   confirms."
4. `krbtgt` and `Guest`.
5. As open: a recommendation or a finding of low weight, with the statement of what was examined and that no way to use
   it was shown.

## Chapter 9

1. (6 − 1) × 1440 / 20 = 360.
2. One or two errors per account stay below the threshold, and the counts start again after the window. The mechanism
   counts per account and not per source.
3. Each account adds a password that might be an obvious one. Fewer accounts are fewer chances, and the unneeded ones are
   those whose use nobody would notice.
4. A fine-grained policy with a lower threshold may apply to the account, and the count may already contain errors of the
   holder or of a device.
5. For example: "The domain has no account lockout. Attempts against one account at a live service are not limited. The
   minimum length is 8 and new passwords are not compared with a list, so that obvious passwords are possible, and
   failed logons are not examined. We recommend a length of 14 and a list first, and then a threshold of 10."

## Chapter 10

1. A 4771 with the code `0x18` on the domain controller, and a 4625 on the workstation.
2. The first names an existing account with a wrong password, the second a name that does not exist. Many different
   unknown names show somebody who works with a list and does not know the company.
3. Count, for each source and hour, the number of *different* accounts with a failure, and look at the sources with more
   than a few.
4. Failures are not recorded, because the audit policy does not ask for them. Or the log is too small and has been
   overwritten. That nobody ever mistyped a password is not a credible third.
5. It shows that one of the attempts was right, and which account is concerned.

## Chapter 11

1. Disuse does not say whether an account is needed, and use does not say that it is legitimate. Without the comparison
   with the people, the list has to be interpreted by somebody else.
2. The current roster, the telephone list or organization chart, and the authors of recent documents.
3. Not to use the silence as the criterion. Seasonal accounts should have an end date from the contract. For the others,
   60 days may start a question to the manager, and not an automatic closure.
4. Its state, what the directory shows, what was tried to find an owner, the suspicion if there is one, and the class
   *unresolved*.
5. How many passwords were set before the policy came into force, and therefore need not have 14 characters.

## Chapter 12

1. Disabling protects as well and can be undone at once. If a forgotten task or person depends on the account, it shows
   in these weeks. A deleted account loses its identity.
2. Everybody whose password is older than a year is asked to change it at the first logon, all on the same morning. The
   services among them cannot, and their applications stop.
3. Which accounts already fail regularly, and from which computers. These programs and devices would lock accounts from
   the first day.
4. The passwords of the shared accounts that the person knew, such as that of the desk, and credentials outside the
   domain.
5. Refused: a logon as `tbrandt`, with the code for a disabled account. Successful: a colleague from the same department
   logs on and opens the price agreements.

## Chapter 13

1. `app01`, with the roster, and `dc01`.
2. Nothing. It is the day on which the laboratory was built.
3. There is only one, and its value is exact.
4. That the report refers to this run and that its author reached the record. The identifier is unique to the run, and
   the server recorded the reading, so that the rest of the record is not needed.
5. That the roster does not mention the person. They may have left, be on leave, or work in a function that the roster
   does not cover. It is a question and not yet an answer.

## Chapter 14

1. Those of a new domain: 7 characters, complexity, 42 days, a history of 24, and no lockout.
2. A policy acts only when a password is set, and these were set earlier. It is acceptable because a program chose them,
   long and at random.
3. For example, disabled accounts of people who left, and an emergency account that was never used.
4. An account that is refused because of a wrong password is not closed. Only the reason shows that the state is the
   intended one.
5. G4, which is evaluated again at the end and lets people of the company log on.

## Chapter 15

1. Which accounts it has and whom they serve. Age says nothing about that, and the accounts that are in order belong to
   the answer too.
2. All failures of a domain account arrive at the same count. Three errors on each of three machines are nine.
3. Nothing at the logon screen. You write that the account waits for a change of password, what that means, and that you
   did not carry it out because the account belongs to the client.
4. The roster explains most accounts in a short time. What remains is small enough to be examined closely.
5. That no account was found that serves nobody and can be used; which accounts were examined, against which source, with
   which result; and what could not be examined.
