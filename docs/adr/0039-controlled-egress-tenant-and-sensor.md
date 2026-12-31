# ADR 0039 — One controlled egress, the lab's own Entra ID tenant, and the real Defender sensor

- **Status:** Proposed; accepted when gate G2g passes (plan days 355 to 358)
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

AD-42 is about synchronizing a directory with Microsoft Entra ID, and AD-41 about a host watched by an endpoint
sensor. Both services exist only on the Internet, and the lab's first rule is that its machines have no way there
(ADR-0008, `policy.egress: deny`).

The maintainer wants the real services wherever possible, and the closest approximation where it is not.

## Considered alternatives

For the way out:

- **A general exception for those runs.** One wrong rule, and a vulnerable machine is on the Internet.
- **Firewall rules by address.** Microsoft's services share large ranges that change, and that anybody can rent
  a machine in.
- **A proxy that decrypts.** The Defender sensor does not support it, and it would put a private key that opens
  everything next to the lab.

For the tenant:

- **A new tenant from the admin center** is offered to customers who already pay for a license.
- **A Microsoft 365 trial** ends after a month, and an exercise must be repeatable.
- **A tenant that already exists**, personal or from work, mixes real identities with a target. Refused.

For the sensor:

- **The trial of Defender for Endpoint** covers workstations too, and ends.
- **Only the local profile** teaches the controls Windows has, and not what a company's analysts see.

## Decision

1. **`policy.egress: deny` stays the only value a manifest accepts.** The exception is a separate contract,
   `cloud_access`: one machine role, a list of names on port 443, a reason and an expiry. It is reviewed as a
   firewall change.
2. **A filtering proxy outside the run** compares the name each connection asks for with the list, and does not
   decrypt. The machine gets no default route, and external names are resolved by the proxy only. The gateway
   gains that single flow, applied through an approved plan (ADR-0036).
3. **It fails closed.** The engine opens it after the containment gates and closes it on finish, expiry, failure
   and destroy. Gate G2g tests both sides, and G2a to G2f run again with it open.
4. **The tenant is born with an Azure free account opened only for the lab.** Entra ID Free includes directory
   synchronization, and the same subscription holds the sensor's plan. The maintainer opens it; the platform
   never creates an account.
5. **Rules of the tenant:** administration by a cloud-only account with MFA, one break-glass account, security
   defaults on, the default domain, synthetic people only. Its identifier is in the installation file, and the
   engine refuses any other (HY-01). `adlab destroy` removes what the run created there (HY-04).
6. **The real sensor first:** Defender for Servers Plan 1 on the servers of AD-41, onboarded directly and
   offboarded by destroy. It costs US$ 0.00672 per server and hour after a trial of 30 days.
7. **The local profile when there is no tenant, and always on workstations**, which that plan does not cover:
   Defender Antivirus, attack surface reduction rules, AMSI, PowerShell logging, Sysmon and the run's collector.
   The run's record says which profile it had.
8. **Rules of engagement:** Microsoft's own apply. Tests stay inside the lab's tenant, deny no service, and stop
   at identification in what belongs to Microsoft.

## Consequences

- (+) AD-41 and AD-42 train on what companies run, for a few cents per run.
- (+) An installation without a tenant still has AD-41, and says what it lacks. AD-42 needs the tenant.
- (−) It is the first way out of the lab. A machine of the exercise can send data to the listed services; the
  lists are short, the data is synthetic, and the engagement contract puts that path out of scope.
- (−) A name in a request is what the client says it is. The proxy also checks that the address it connects to
  comes from its own answer for that name, and G2g tries to cheat it.
- (−) Microsoft Entra Connect Sync needs the full desktop, 6 GB of memory and the current version, so AD-42 takes
  about 8 GB for two machines.
- (−) A new machine may take up to a day to appear in the Defender portal. AD-41 is deployed the day before.

Sources, read on 2026-12-31:
[Entra Connect prerequisites](https://learn.microsoft.com/en-us/entra/identity/hybrid/connect/how-to-connect-install-prerequisites),
[Entra ID Free](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/microsoft-entra-id-free),
[Defender for Cloud prices](https://azure.microsoft.com/en-us/pricing/details/defender-for-cloud/) and
[Microsoft's rules of engagement](https://www.microsoft.com/en-us/msrc/pentest-rules-of-engagement).
