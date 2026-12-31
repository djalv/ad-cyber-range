# ADR 0037 — Home first, and a cheap cloud for what does not fit

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

pve01 has 16 GB, a laptop with 8 GB is on its way (ADR-0024), and a desktop with 16 GB follows when the
maintainer's new PC is ready (ADR-0040). The three hold about 27 GB of machines. The specification estimates the
Advanced level at 24 to 40 GB and the Specialist level at 32 to 64 GB. With the sizes we measured for controllers,
members and workstations on Server Core and Windows 11, and estimates for SQL Server, MECM and the collector, the
families are smaller: 12 to 26 GB, and only AD-31 (29 GB) and AD-32 (30.5 GB) do not fit on paper.

The plan already had an AWS backend, and left open whether the upper levels would run there or on new
hardware. The maintainer has decided the direction: cloud instances too, as long as they are cheap, and
**never more than US$ 20 a month**.

## Considered alternatives

- **A new machine of 64 GB.** The money is spent before we know how many families need it, and it is idle
  between two engagements. More memory for pve03, if its board takes 32 GB, is a different matter: every family
  would fit at home. The capacity decision compares it.
- **On-Demand instances.** Simple, and more than twice the price per hour of Spot in the cheap regions. Twelve
  machines would cost about US$ 25, above the month's ceiling.
- **A rented bare-metal host with Proxmox.** Same backend as at home and may run Windows 11. The third-party
  comparisons we found start around EUR 35 a month, above the ceiling.
- **Proxmox inside an EC2 instance.** Needs metal instances, the dearest there are.
- **Everything in the cloud.** Pays for the families that already run at home for nothing.

## Decision

1. **Home first.** A family that fits at home runs at home. The cloud is a target for the ones that do not,
   and a home installation without a cloud account stays complete for everything that fits.
2. **Windows machines run on EC2 Spot**, as persistent requests whose interruption behavior is *stop*.
   On-Demand needs an explicit option. The gateway is On-Demand, because it is the boundary (ADR-0011).
3. **An interruption is a containment event.** Access closes, the run waits, and it passes its gates again
   before it reopens (criterion C-02).
4. **Two ceilings.** US$ 20 a month for every cloud bill together, taxes and Azure included, set by the
   maintainer; and one per run, proposed at US$ 15 and confirmed at the capacity decision. The engine refuses a
   plan above either one (C-03), so **one large engagement a month** is the most the cloud does. The account's
   quotas are no larger than the biggest planned run.
5. **Prices are read when the plan is made**, per region and zone. No price in this repository approves a run.
6. **Machines are stopped between sessions**, and a time to live in the account itself removes a forgotten run.
7. **No Windows client there.** It needs dedicated hosts. A family uses a server as its workstation, or stays
   at home.
8. The capacity decision (plan day 155) puts measured numbers on this record and assigns a target to each
   family. If no family needs the cloud, it also decides whether the AWS backend waits.

What we expect, with prices read on 2026-12-31 (`t3a.medium` with Windows: US$ 0.0254 on Spot in us-east-2,
US$ 0.056 On-Demand in us-east-1; 50 GB of gp3 per machine at US$ 0.08 per GB-month; an On-Demand gateway with
its public address at US$ 0.025):

| Run | Per hour, Spot | Per hour, On-Demand | Whole family, Spot | On-Demand |
|---|---|---|---|---|
| 3 machines, a pilot of 8 h | US$ 0.12 | US$ 0.21 | US$ 1 | US$ 2 |
| 8 machines, 24 h on in 5 days | US$ 0.27 | US$ 0.52 | US$ 11 | US$ 17 |
| 12 machines, 24 h on in 5 days | US$ 0.40 | US$ 0.76 | US$ 16 | US$ 25 |

Twelve machines with their real sizes, 2 GB for the controllers, come to about US$ 14.

Taxes, traffic and surplus CPU credits are not in it. Sources:
[Spot prices](https://aws.amazon.com/ec2/spot/pricing/),
[On-Demand prices](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS](https://aws.amazon.com/ebs/pricing/),
[public addresses](https://aws.amazon.com/vpc/pricing/),
[interruptions](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/interruption-behavior.html) and
[Windows licensing](https://aws.amazon.com/windows/faq/).

## Consequences

- (+) The upper levels no longer wait for a purchase, and their cost is known before each run.
- (+) The planning estimate for the whole plan is the two pilots and at most two large engagements: under
  US$ 35.
- (−) AD-31 and AD-32 fall in the same month and cannot both run in the cloud. One of them stays at home with
  smaller workstations, or moves to another month.
- (−) The disks cost the same on Spot and On-Demand, and they are half of a large family's bill. Finishing it
  in fewer days saves real money.
- (−) A domain controller can disappear in mid-session. The engine must treat that as normal.
- (−) Burstable instances in standard mode avoid surplus charges and make a first boot slow. Plan day 160
  measures both modes.
- (−) AWS requires prior approval for command-and-control tooling, and forbids denial of service
  ([policy](https://aws.amazon.com/security/penetration-testing/)). The engagement contract repeats it.
