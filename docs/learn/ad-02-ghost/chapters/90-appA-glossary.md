# Glossary {#glossary data-label="Appendix A"}

The number in parentheses after each entry gives the section where the term is introduced. Terms that this text takes
from *Active Directory Fundamentals* are in the glossary of that text.

Armoring
:   Carrying the first exchange inside a tunnel whose key comes from the computer's ticket. In the specification, FAST.
    (4.3)

AS-REP, AS-REQ
:   The reply and the request of the Authentication Service exchange. (2.1, 2.3)

AS-REP Roasting
:   Collecting replies for accounts without pre-authentication and guessing their passwords offline. (7.1)

Claim
:   An identity that somebody states without having shown anything. (1.1)

Client's part
:   The part of the reply that is encrypted with the long-term key of the account. (2.3)

Compensation
:   Measures that make the consequence of a necessary exception small. (6.5, 10.6)

Decoy
:   An account that nobody uses and whose every use is therefore an alarm. (8.5)

`DONT_REQ_PREAUTH`
:   The flag `0x400000` of `userAccountControl`, which excuses an account from pre-authentication. (5.1)

Encrypted timestamp
:   The usual proof: the current time, encrypted with the long-term key of the account. (4.1)

Exception
:   A rule that applies to everybody, and an account that is excused from it. (1.4)

Iterations
:   The number of times a calculation is repeated to make each guess slower. (3.3)

Nonce
:   A random number in the request that the reply has to repeat. (2.1)

Offline guess
:   The comparison of a captured value with a key calculated from a candidate password, away from the domain controller.
    (3.1)

PBKDF2
:   The construction that derives the AES keys of Kerberos from a password, a salt and a number of iterations. (3.3)

PKINIT
:   The extension in which a certificate takes the place of the password in the first exchange. (4.3)

`PRE-AUTHENT`
:   The flag in a ticket which states that the client proved itself before the ticket was issued. (4.5)

Pre-authentication
:   A proof of identity in the first request, before the Key Distribution Center issues anything. (1.4)

Pre-authentication type
:   The number in event 4768 that names the kind of proof, `0` if there was none. (8.2)

Salt
:   A value, different for each account and not secret, that enters the calculation of a key. (3.2)

String-to-key
:   The public function that turns a password into a key. (3.1)
