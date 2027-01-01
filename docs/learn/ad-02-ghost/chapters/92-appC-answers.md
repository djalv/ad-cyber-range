# Answers to the Review Questions {#answers data-label="Appendix C"}

## Chapter 1

1. The answer is encrypted. To somebody without the key it is worth nothing, as long as the key cannot be guessed.
2. The second: that the key cannot be found by trying. A password that a person chose may be among the candidates.
3. To the ticket. The client authenticates before the Key Distribution Center has issued it anything.
4. In the first, the Authentication Service exchange. Only there is material handed out or sent that depends on the
   user's password, apart from the keys of services in the second exchange.
5. The first design was safe for keys that cannot be guessed. Pre-authentication removed the easiest way to obtain
   material for guessing. It did not make weak passwords strong, and an observer of the network can still collect
   material.

## Chapter 2

1. Only the proof in `padata`, after having checked it. Everything else is a claim.
2. That this is the normal first answer. The client asks without a proof, learns what is required, and asks again.
   Microsoft advises to ignore the error.
3. It is encrypted with the key of `krbtgt`, which has nothing to do with the user's password and was generated at
   random.
4. Each type contains a checksum. After decryption with a wrong key, the checksum does not match.
5. Two of these: whether a name exists; whether the account is disabled, expired or locked; whether it has to prove
   itself; which encryption types and which salt belong to it.

## Chapter 3

1. Client and domain controller must calculate the same key without an exchange. The function is therefore part of a
   public standard and of every implementation.
2. Work that serves several accounts: a list of keys prepared in advance, and the recognition of equal passwords.
3. From equal RC4 keys, that the passwords are equal. From the AES keys nothing, since the salts differ.
4. The AES keys. A change of the password generates them, if the domain controllers support AES.
5. AES multiplies the time for each candidate by some thousands. A weak password is among the first candidates and is
   found in either case. The password has to change, or a person must not choose it.

## Chapter 4

1. The time makes the proof worthless later. An encrypted name would be the same each day, and whoever recorded it once
   could use it forever.
2. The error `0x25`. An inexperienced administrator suspects the password and resets it, which changes nothing.
3. It takes away the possibility to obtain material by merely asking. Somebody who observes a logon still obtains
   material and can guess offline.
4. Nothing that an observer records depends on the user's password in a way that could be tested.
5. Lockout counts wrong proofs at the domain controller. For an excused account there is no proof. The guesses happen on
   another computer.

## Chapter 5

1. `NORMAL_ACCOUNT` (512), `DONT_EXPIRE_PASSWORD` (65536) and `DONT_REQ_PREAUTH` (4194304).
2. The attribute is a sum. An account with a further flag has another value, and the search does not find it. The single
   bit has to be tested.
3. Anyone can obtain a reply that is encrypted with a key made from this user's password, and can test passwords against
   it. To log on, they still need the password.
4. For the exception, everybody who can reach a domain controller and knows the name. For service accounts, everybody
   who already has an account of the domain, and, as soon as one account is excused, everybody who knows its name and
   that of a service.
5. No, the domain controller refuses it. Somebody who enables the account brings the exception back to life.

## Chapter 6

1. Compatibility with other implementations of Kerberos that did not know the proof. Today these are devices and
   programs that are no longer maintained.
2. Which of the three was needed, if any. One at a time is set back, and the program is tested after each.
3. How the password was made and how long it is, what the account opens, and whether a managed account could take its
   place. The setting alone says little.
4. They belong to programs and devices, which are not on the staff list. A comparison of people with accounts leaves
   them over, and they are then put aside as "technical".
5. What does it do, and what stops without it? Who looks after it? Which version does it have, and has it been tried
   without the exception? How was the password made? When will it be replaced?

## Chapter 7

1. The reply: end the exception. The password: long and random. The logon: disable the account or limit where it may log
   on. The access: reduce its rights.
2. For the reply, only the name and a way to the domain controller. For the service ticket, a valid account of the
   domain, and in exchange no exception on the account attacked. An excused account anywhere in the domain takes the
   place of the valid one.
3. In the lines for passwords in the middle, of which the third is the best example. For the first two and the last, the
   advice stays the same.
4. Probably the second. One needs to know how the passwords were made, what each account opens, and whether each
   exception has a purpose. The first may be an accepted risk, if its password is really random and the service accounts
   are sound.
5. It acts on attempts that reach the domain controller. Here none does.

## Chapter 8

1. Nobody has mistyped its password with Kerberos in that time, or the account is excused from the proof. A third
   possibility is that failures are not recorded.
2. The address, what the same address asked before and after, and whether the account is on the list of exceptions. The
   encryption type is a fourth.
3. Whoever logs on wants to use a service and asks for a ticket to it. Somebody who cannot open the reply cannot ask.
4. From event 4738, if it was audited and the log reaches back. After three years, at best the last change of the
   attribute from the replication metadata, which may have been a change of another flag.
5. Nobody and no program uses it, it is on the list of exceptions with its purpose, its password cannot be guessed, and
   somebody sees the alarm.

## Chapter 9

1. That the password can be guessed. Nothing in the directory shows its strength.
2. It is a claim by somebody at some time. One looks for its logons and their address, and asks whoever looks after the
   plotter what would stop.
3. It asks about something that the other person knows. The other question asks them to take responsibility for
   something that they do not know.
4. What was tried, with which candidates and for how long, that the password was not found, and that its strength
   remains unknown. The exception is judged by its purpose.
5. With purpose, not compensated. The password changes now, and the exception ends with the device.

## Chapter 10

1. Replies that were given earlier exist elsewhere and can be tested as long as the password stays the same. The
   password has to change too.
2. Everybody could obtain replies encrypted with a key made from the *new* password until Friday.
3. Event 4768 for its account, from its address, with the pre-authentication type `2`.
4. Refused: a request without a proof is answered with `0x19`. Succeeds: the person or device logs on, and opens what it
   needs.
5. Ask for the version and the reason, and try it with a test account that has to prove itself. If it fails, look for an
   update or another way to deliver the data. If nothing helps, compensate, write down, and agree on an end.

## Chapter 11

1. `dc01` for the exceptions and the records, `files01` for what an account opens.
2. That they log on at ordinary workstations and need no exception. It is a measure: an exception on such an account has
   no purpose that the client knows.
3. What is assessed is the account, its settings, its rights and its records. All of them exist.
4. There is one domain controller, and it answers every request. With several, each keeps the record of the requests
   that it answered, and they have to be collected.
5. That the report refers to the run on which it was written, and that the document was opened.

## Chapter 12

1. It sets the time. A proof contains the time, and a wrong clock makes a right password useless.
2. No account.
3. The excused account of the plotter station, and the accounts of programs whose passwords nobody changes by hand. The
   student's own account would be a third.
4. G4, Services.
5. The attribute is a setting. Whether the domain controller answers is a fact that only a request shows.

## Chapter 13

1. No. It presents no password, so none can be wrong.
2. Because the search has no natural end and the window does. A limit that is set during the search is always a little
   later.
3. The accounts with any other exception of Section 6.3, with the purpose of each, and those that are in order, marked
   as such.
4. That it was found, with which kind of candidates and in what time, and what the account could open. Not the password,
   a hash, a ticket or a picture of any of them.
5. Which accounts were examined, at which of the four steps each exception stops and why, what was tried and for how
   long, and what could not be examined.
