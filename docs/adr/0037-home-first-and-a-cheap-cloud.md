# ADR 0037 — Home first, and a cheap cloud for what does not fit

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

pve01 has 16 GB and a second node with 8 GB is on its way (ADR-0019, ADR-0024). The largest run measured so
far has 10 GB. The Advanced level is estimated at 24 to 40 GB and the Specialist level at 32 to 64 GB, so
most of those families fit on neither.

The plan already had an AWS backend, and left open whether the upper levels would run there or on new
hardware. The maintainer has decided the direction: cloud instances too, as long as they are cheap.

## Considered alternatives

- **New hardware.** The best price per hour for daily use, but the money is spent before we know how many
  families need it, and a machine of 64 GB is idle between two engagements.
- **On-Demand instances.** Simple, and about 60% dearer per hour than Spot for the Windows machines we need.
- **A rented bare-metal host with Proxmox.** Same backend as at home and may run Windows 11. It is paid by the
  month, so it wins only when several large families fall in the same month.
- **Proxmox inside an EC2 instance.** Needs metal instances, the dearest there are.
- **Everything in the cloud.** Pays for the families that already run at home for nothing.

## Decision

1. **Home first.** A family that fits at home runs at home. The cloud is a target for the ones that do not,
   and a home installation without a cloud account stays complete for everything that fits.
2. **Windows machines run on EC2 Spot**, as persistent requests whose interruption behavior is *stop*.
   On-Demand needs an explicit option. The gateway is On-Demand, because it is the boundary (ADR-0011).
3. **An interruption is a containment event.** Access closes, the run waits, and it passes its gates again
   before it reopens (criterion C-02).
4. **Two ceilings**, per run and per month, chosen by the maintainer. The engine refuses a plan above either
   one (C-03), and the account's quotas are no larger than the biggest planned run. Proposed: US$ 25 and US$ 60.
5. **Prices are read when the plan is made**, per region and zone. No price in this repository approves a run.
6. **Machines are stopped between sessions**, and a time to live in the account itself removes a forgotten run.
7. **No Windows client there.** It needs dedicated hosts. A family uses a server as its workstation, or stays
   at home.
8. The capacity decision (plan day 155) puts measured numbers on this record, assigns a target to each family,
   and compares the cloud with one month of a rented host.

What we expect, with prices read on 2026-12-31 (us-east-1, `t3a.medium` with Windows: US$ 0.035 on Spot,
US$ 0.056 On-Demand; 50 GB of gp3 per machine at US$ 0.08 per GB-month; an On-Demand gateway with its public
address at US$ 0.025):

| Run | Per hour, Spot | Per hour, On-Demand | Whole family, Spot | On-Demand |
|---|---|---|---|---|
| 3 machines, a pilot of 8 h | US$ 0.15 | US$ 0.21 | US$ 1 | US$ 2 |
| 8 machines, 24 h on in 5 days | US$ 0.35 | US$ 0.52 | US$ 13 | US$ 17 |
| 12 machines, 28 h on in 6 days | US$ 0.51 | US$ 0.76 | US$ 22 | US$ 29 |

Taxes, traffic and surplus CPU credits are not in it. Sources:
[Spot prices](https://aws.amazon.com/ec2/spot/pricing/),
[On-Demand prices](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS](https://aws.amazon.com/ebs/pricing/),
[public addresses](https://aws.amazon.com/vpc/pricing/),
[interruptions](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/interruption-behavior.html) and
[Windows licensing](https://aws.amazon.com/windows/faq/).

## Consequences

- (+) The upper levels no longer wait for a purchase, and their cost is known before each run.
- (+) The planning estimate for all the cloud runs is US$ 60 to 150, spread over the plan.
- (−) The disks cost the same on Spot and On-Demand, so Spot saves about a quarter of a whole family, not of
  an hour. Finishing a family in fewer days saves as much.
- (−) A domain controller can disappear in mid-session. The engine must treat that as normal.
- (−) Burstable instances in standard mode avoid surplus charges and make a first boot slow. Plan day 160
  measures both modes.
- (−) AWS requires prior approval for command-and-control tooling, and forbids denial of service
  ([policy](https://aws.amazon.com/security/penetration-testing/)). The engagement contract repeats it.
