# ADR 0026 — A deployment checkpoints each phase, and takes its hosts over from cloud-init

- **Status:** Accepted
- **Date:** 2026-12-26
- **Deciders:** Platform maintainer

## Context

`adlab deploy` (plan day 34) chains Terraform and one Ansible playbook per phase. Two questions
had no answer yet.

**What happens after a failure.** AD-01 takes about half an hour, and most failures are a host that
rebooted too slowly or a mistake in one role. The lifecycle (spec §4) sends any failure to FAILED,
from which a run could only be destroyed: every attempt would start from nothing.

**The first Administrator password.** cloudbase-init reads it from the configuration drive, a CD
that stays attached to the VM and that any local user of the guest can read. The password is also
the one Ansible used until now. A student with an ordinary account on a host would become its
Administrator: a privilege escalation that no scenario intends, on every host of every run.

## Considered alternatives

For failures:

- **Destroy and start again.** The simplest rule, and it wastes half an hour per mistake.
- **Resume from any state, gates included.** A gate's verdict describes the run at one moment;
  carrying one over could open access to a run that no longer passes.
- **Resume a deployment from its last finished phase, up to the gates (chosen).**

For the first password:

- **Leave it, and forbid the drive in the scenario's rules.** A rule is not a control.
- **Change the password only.** The drive keeps a password that no longer opens anything, but also
  the rest of the VM's cloud-init data, and cloudbase-init may apply it again.
- **Set it through the QEMU guest agent.** The Terraform token would need a broader
  privilege, over the inside of every guest.
- **Rotate it over WinRM, then remove the drive and the stored password (chosen).**

## Decision

1. Every phase of a family's `family.yaml` is one playbook, `ansible/playbooks/<phase>.yml`, which
   applies the role of the same name. A phase that finished is recorded in `run.json`.
2. Any error or interruption leaves the run FAILED with access closed.
   `adlab deploy --resume RUN_ID` continues a run whose deployment stopped in PLANNED, PROVISIONING
   or CONFIGURING. It always goes through PROVISIONING again, where Terraform converges, and then
   skips the finished phases. From VALIDATING on, nothing is resumed.
3. A resumed deployment is refused when the run's definition changed, or when Terraform would
   build a VM again after a phase had finished: the new VM would lack the phases that are skipped.
4. Before the first phase, `bootstrap.yml` waits for cloudbase-init to finish on each host and gives
   its Administrator a random password that never travelled through cloud-init. The engine writes
   that password to the run's directory *before* it uses it. Then it deletes the cloud-init drive
   and `cipassword` through the Proxmox API and restarts the VM, since a CD drive cannot be removed
   from a running one. Terraform ignores `initialization` from then on.
5. The run's secrets are files in `runs/<id>/secrets/` (0700, files 0600), independent of the seed.
   Each phase logs to `runs/<id>/logs/<phase>.log`, with every known secret masked.
   ansible-runner's own artifacts, which hold the environment and every event, are deleted when
   the playbook ends.
6. A deployment ends in VALIDATING. The student's access opens only after the gates.

## Consequences

- (+) A failure costs the failed phase, not the run.
- (+) The configuration drive gives nothing away: no drive, and a password that was replaced.
- (+) No new privilege on Proxmox: the token already manages the VM's CD drive and power.
- (−) Each deployment restarts every VM once more: 3 min 18 s for AD-01, measured on plan day 34.
- (−) A phase must be safe to run again. ansible-lint and the idempotency rerun of
  `scripts/timed-cycle.sh` check that.
- (−) `terraform.tfstate` still holds the first passwords, which open nothing any more, and the
  DSRM password, which does: it stays owner-only and is removed with the run.
- (−) Linux guests keep their cloud-init drive: they are given SSH keys, not a password.

## Update — 2026-12-27 (plan day 36)

`adlab deploy` now judges gates G0, G1 and G3 in VALIDATING. Point 2 changes: a run whose gates
failed, were interrupted or have to be judged again **is** resumable. The reason for excluding it
was that a verdict must not be carried over, and it never is: resuming deletes the recorded
verdicts, goes through PROVISIONING again, skips the finished phases and judges every gate from the
start. A clock that had not settled no longer costs a 40-minute deployment.

A QUARANTINED run and one that reached READY are still never resumed.
