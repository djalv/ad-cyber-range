# ADR 0042 — The wizard ends with an approved plan, and the command line carries it out

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

The specification (§13.6) wants a terminal wizard of nine steps, for somebody who never wrote Terraform, and
the same result from a script. `adlab init` and `adlab install` already ask, plan and apply. Two things make a
full-screen program a poor place for the last part. An installation may build images for hours, and Ctrl+C has
to reach Packer, which then removes its half-built VM. And a full screen leaves nothing behind when it closes,
while the log of an installation is worth keeping in the terminal.

## Considered alternatives

- **Apply the plan inside the wizard, in a thread.** Python delivers Ctrl+C to the main thread only, so a
  build could not be stopped without a second mechanism.
- **Suspend the wizard while the plan is applied.** Textual hands the terminal back, but its event loop keeps
  the first Ctrl+C for itself.
- **Questions one after the other, as `adlab init` does.** Nobody can go back to an answer, and the plan comes
  from another command.

## Decision

1. `adlab wizard` shows steps 1 to 8 with Textual, the optional `tui` extra, in one pinned version. Each step
   is a view over the functions of `adlab.service` that the command line uses, default answers included.
2. It ends in an approved plan. The command then applies it exactly as `adlab install --approve` does, in the
   plain terminal, and shows step 9, the validation, as `adlab doctor` does.
3. An option that nobody implemented is shown with its status and is disabled. The list is in the service, and
   a test checks that the installation file accepts exactly the options that are offered.
4. The administrator signs in at step 1, before there is an installation file. The password leaves the screen
   as soon as it was used. The other secrets that only the operator has go to the secret store when the file
   is written, never into the file.
5. `adlab.cli` may import `adlab.tui`, because the command line is where every interface starts. The other
   interfaces stay independent of each other.

## Consequences

- (+) The same answers give the same file and the same plan as the command line; a test compares them.
- (+) A build is stopped the same way, wherever it was approved.
- (−) The wizard cannot show progress on its own screen.
- (−) Textual prints local variables when it crashes, which could show a password. Errors from the service are
  therefore raised again after it has closed. An error in the drawing code itself is still printed its way,
  and the wizard keeps secrets there in a type that hides its value.
