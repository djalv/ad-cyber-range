# Reference Tables {#tables data-label="Appendix B"}

## B.1 Network ports

| Port | Protocol | Service | Section |
|---|---|---|---|
| 53 | TCP, UDP | DNS | 2.1 |
| 80, 443 | TCP | HTTP, HTTPS | 11.4 |
| 88 | TCP, UDP | Kerberos | 9.2 |
| 123 | UDP | NTP | 2.6 |
| 135 | TCP | RPC endpoint mapper | 2.7 |
| 389 | TCP, UDP | LDAP | 1.5 |
| 445 | TCP | SMB | 6.5, 11.6 |
| 464 | TCP, UDP | Kerberos password change | 2.7 |
| 636 | TCP | LDAPS | 2.7 |
| 3268, 3269 | TCP | Global catalog | 4.5 |
| 5985, 5986 | TCP | WinRM | 2.7 |
| 49152–65535 | TCP | Dynamic RPC | 2.7 |

## B.2 Security audit events

| Event | Recorded on | Meaning | Section |
|---|---|---|---|
| 4624 | Any computer | Successful logon | 6.7, 14.3 |
| 4625 | Any computer | Failed logon | 6.7 |
| 4656 | Audited computer | Handle to an object requested | 6.7 |
| 4662 | Domain controller | Operation on a directory object | 6.7 |
| 4663 | Audited computer | Attempt to access an object | 6.7, 14.1 |
| 4768 | Domain controller | TGT requested | 9.10 |
| 4769 | Domain controller | Service ticket requested | 9.10, 14.3 |
| 4770 | Domain controller | Service ticket renewed | 9.10 |
| 4771 | Domain controller | Kerberos pre-authentication failed | 9.10 |
| 5140 | File server | Network share accessed | 6.7 |
| 5145 | File server | Detailed share access check | 6.7 |

Logon types recorded in 4624 include 2 (interactive, at the console), 3 (network), 4 (batch), 5
(service) and 10 (remote interactive, through Remote Desktop).

## B.3 Kerberos encryption types

| Name | Number | Hex in events | Bit in `msDS-SupportedEncryptionTypes` |
|---|---|---|---|
| DES-CBC-CRC | 1 | `0x1` | `0x1` |
| DES-CBC-MD5 | 3 | `0x3` | `0x2` |
| RC4-HMAC | 23 | `0x17` | `0x4` |
| AES128-CTS-HMAC-SHA1-96 | 17 | `0x11` | `0x8` |
| AES256-CTS-HMAC-SHA1-96 | 18 | `0x12` | `0x10` |

## B.4 Selected Kerberos result codes

| Code | Name | Usual cause |
|---|---|---|
| `0x6` | `KDC_ERR_C_PRINCIPAL_UNKNOWN` | The client account does not exist |
| `0x7` | `KDC_ERR_S_PRINCIPAL_UNKNOWN` | No account holds the requested SPN |
| `0x12` | `KDC_ERR_CLIENT_REVOKED` | The account is disabled, locked or expired |
| `0x17` | `KDC_ERR_KEY_EXPIRED` | The password has expired |
| `0x18` | `KDC_ERR_PREAUTH_FAILED` | Wrong password |
| `0x25` | `KRB_AP_ERR_SKEW` | Clocks differ by more than the tolerance |

## B.5 Selected userAccountControl flags

| Flag | Value | Effect |
|---|---|---|
| `ACCOUNTDISABLE` | `0x2` | The account cannot log on |
| `PASSWD_NOTREQD` | `0x20` | The account may have an empty password |
| `NORMAL_ACCOUNT` | `0x200` | An ordinary user account |
| `WORKSTATION_TRUST_ACCOUNT` | `0x1000` | A member computer's account |
| `SERVER_TRUST_ACCOUNT` | `0x2000` | A domain controller's account |
| `DONT_EXPIRE_PASSWORD` | `0x10000` | The password never expires |
| `TRUSTED_FOR_DELEGATION` | `0x80000` | Unconstrained delegation |
| `NOT_DELEGATED` | `0x100000` | The account's credentials cannot be delegated |
| `DONT_REQ_PREAUTH` | `0x400000` | Kerberos pre-authentication not required |

## B.6 Laboratory objects named in this text

| Object | Kind | Where | Section |
|---|---|---|---|
| `dc01` | Domain controller | LAB-IDENTITY | 16.2 |
| `app01` | Member server | LAB-SERVER | 16.2 |
| `ws01` | Workstation | LAB-CLIENT | 16.2 |
| `SG-FIN`, `SG-HR`, `SG-IT`, `SG-OPS`, `SG-SALES`, `SG-LEGAL` | Global security groups | Department OUs | 5.3 |
| `gmsa-webapp` | Group managed service account | `CN=Managed Service Accounts` | 12.5 |
| `gmsa-webapp-hosts` | Global security group | Company OU | 12.5 |
| `HTTP/app01`, `HTTP/app01.<domain>` | SPNs of the application | On `gmsa-webapp` | 10.4 |
| Helios Intranet, `HeliosAppPool` | IIS site and pool | `app01` | 11.5 |
| `Contracts` | SMB share of the target resource | `app01` | 11.6 |
