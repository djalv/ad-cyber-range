# Reference Tables {#tables data-label="Appendix B"}

## B.1 The first exchange

| Step | Ordinary account | Account with the exception |
|---|---|---|
| First request, without a proof | Error `0x19`, with the accepted proofs and the salt | The reply, with a ticket |
| Second request, with a proof | The reply, or error `0x18` | Not needed |
| Event, if all is well | 4768, type `2` | 4768, type `0` |
| Event, if the password is wrong | 4771 | None |
| Count toward lockout | One for each wrong proof | None |

## B.2 Result codes

| Code | Name | Meaning |
|---|---|---|
| `0x6` | `KDC_ERR_C_PRINCIPAL_UNKNOWN` | The account does not exist |
| `0xE` | `KDC_ERR_ETYPE_NOSUPP` | No common encryption type |
| `0x12` | `KDC_ERR_CLIENT_REVOKED` | The account is disabled, expired or locked |
| `0x17` | `KDC_ERR_KEY_EXPIRED` | The password has expired or must be changed |
| `0x18` | `KDC_ERR_PREAUTH_FAILED` | The proof is wrong |
| `0x19` | `KDC_ERR_PREAUTH_REQUIRED` | A proof is needed |
| `0x25` | `KRB_AP_ERR_SKEW` | The clocks differ too much |

## B.3 Flags that excuse an account from a rule

| Flag in `userAccountControl` | Value | Decimal |
|---|---|---|
| `PASSWD_NOTREQD` | `0x20` | 32 |
| `ENCRYPTED_TEXT_PWD_ALLOWED` | `0x80` | 128 |
| `DONT_EXPIRE_PASSWORD` | `0x10000` | 65536 |
| `USE_DES_KEY_ONLY` | `0x200000` | 2097152 |
| `DONT_REQ_PREAUTH` | `0x400000` | 4194304 |

For comparison: `ACCOUNTDISABLE` is `0x2`, and `NORMAL_ACCOUNT` is `0x200`, or 512. *User cannot change password* is not
a flag that is stored here. It is an entry in the permissions of the account.

## B.4 Encryption types

| Number | In events | Name | Bit in `msDS-SupportedEncryptionTypes` | Derived from the password by |
|---|---|---|---|---|
| 17 | `0x11` | AES128 | `0x8` | PBKDF2, 4,096 iterations, salt |
| 18 | `0x12` | AES256 | `0x10` | PBKDF2, 4,096 iterations, salt |
| 23 | `0x17` | RC4 | `0x4` | One pass of MD4, no salt |
| 1, 3 | `0x1`, `0x3` | DES | `0x1`, `0x2` | Historical |

## B.5 Pre-authentication types in event 4768

| Value | Meaning |
|---|---|
| `0` | No pre-authentication |
| `2` | Encrypted timestamp |
| `15`, `16`, `17` | Certificate (PKINIT) |
| `138` | Encrypted challenge, inside an armored exchange |

## B.6 Events

| Event | Subcategory | Records |
|---|---|---|
| 4768 | Kerberos Authentication Service | A ticket-granting ticket was requested |
| 4771 | Kerberos Authentication Service | Pre-authentication failed |
| 4769 | Kerberos Service Ticket Operations | A service ticket was requested |
| 4738 | User Account Management | An account was changed, its flags included |

## B.7 The laboratory

| Item | Value |
|---|---|
| Family and client | AD-02 Ghost, Hollin Moor Surveyors |
| Domain with the published seed, and machines | `cygnus.test`; `dc01`, `files01`, `ws01` |
| The student | `assessor`, 150 minutes |
| Variants | `hardened`, `default` |
