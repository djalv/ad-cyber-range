# Architecture Decision Records (ADRs)

Every architectural decision is recorded as a short ADR with its **context, the alternatives
considered, the rationale, the consequences and a status**. An accepted ADR does **not** mean
the component is implemented; it means the direction is settled. Decisions can be revisited
without retroactively changing what earlier versions meant.

The format is inspired by [MADR](https://adr.github.io/madr/). To add a decision, copy
[`0000-template.md`](./0000-template.md) and use the next number.

## Index

| # | Decision | Status |
|---|---|---|
| [0001](./0001-terraform-for-resources.md) | Terraform for infrastructure resources | Accepted |
| [0002](./0002-ansible-for-configuration.md) | Ansible for system configuration | Accepted |
| [0003](./0003-packer-for-images.md) | Packer for base images | Accepted |
| [0004](./0004-proxmox-first-aws-second.md) | Proxmox as the first backend, AWS EC2 as the second | Accepted |
| [0005](./0005-wireguard-default-vpn.md) | WireGuard as the default VPN | Accepted |
| [0006](./0006-tailscale-headscale-optional.md) | Tailscale and Headscale as optional backends | Accepted |
| [0007](./0007-opnsense-dedicated-firewall.md) | A dedicated OPNsense firewall on premises | Accepted; automation superseded by 0023 |
| [0008](./0008-containment-separate-from-scenario.md) | Permanent containment, separate from the scenario | Accepted |
| [0009](./0009-python-cli-tui-installer.md) | A Python installer with a CLI and a TUI | Accepted |
| [0010](./0010-declarative-non-interactive-interface.md) | A declarative, non-interactive interface | Accepted |
| [0011](./0011-mandatory-isolation-validation.md) | Isolation validation is mandatory | Accepted |
| [0012](./0012-fail-closed-verifiable-revocation.md) | Fail closed, with verifiable revocation | Accepted |
| [0013](./0013-disposable-scenarios.md) | Disposable scenarios | Accepted |
| [0014](./0014-curriculum-independent-of-provider.md) | A curriculum contract independent of the provider | Accepted |
| [0015](./0015-ai-optional-vendor-independent.md) | AI assistance is optional and vendor-independent | Accepted |
| [0016](./0016-local-mcp-first.md) | A local MCP server as the first integration | Accepted |
| [0017](./0017-typed-actions-min-privilege.md) | Typed actions, least privilege and plan-bound approval | Accepted |
| [0018](./0018-deterministic-sanitized-diagnostics.md) | Deterministic, sanitized diagnostics | Accepted |
| [0019](./0019-basic-profile-16gb.md) | The Basic profile (16 GB host) | Accepted; a second node proposed in 0024 |
| [0020](./0020-lab-addressing-plan.md) | The lab addressing plan | Accepted |
| [0021](./0021-engagement-mode-realistic-evidence.md) | Engagement mode: realistic objectives and evidence instead of flags | Accepted |
| [0022](./0022-post-engagement-ai-reviewer.md) | Post-engagement AI reviewer (assisted review) | Accepted |
| [0023](./0023-opnsense-automation-scripts-and-api.md) | Automating OPNsense: scripts on the gateway for the base, the API for each run | Accepted |
| [0024](./0024-second-node-capacity-cluster.md) | A second Proxmox node, for capacity only | Proposed; a third node in 0040 |
| [0025](./0025-exercise-variants-in-the-repository.md) | Exercise variants live in the repository, with an optional private override | Accepted |
| [0026](./0026-deployment-checkpoints-and-host-takeover.md) | A deployment checkpoints each phase, and takes its hosts over from cloud-init | Accepted |
| [0027](./0027-destroy-by-state-prove-by-tag.md) | A run is destroyed through its state and proven gone by its tag | Accepted |
| [0028](./0028-containment-probes-expire-at-the-gateway.md) | Containment is tested with packets that expire at the gateway | Accepted |
| [0029](./0029-the-engine-opens-access-through-two-tables.md) | The engine opens access by filling two firewall tables | Accepted |
| [0030](./0030-a-family-checks-its-own-exercise.md) | A family checks its own exercise with a playbook | Accepted |
| [0031](./0031-a-member-under-laps-is-administered-by-the-domain.md) | A member under Windows LAPS is administered by the domain | Accepted |
| [0032](./0032-next-draws-from-the-untrained-families.md) | `adlab next` draws from the untrained families | Accepted |
| [0033](./0033-a-run-is-admitted-against-what-is-free-now.md) | A run is admitted against what is free now | Accepted |
| [0034](./0034-the-installer-applies-an-approved-plan.md) | The installer applies only a plan somebody approved | Accepted |
| [0035](./0035-the-student-starts-as-the-clients-assessor.md) | The student starts as the client's external assessor | Accepted |
| [0036](./0036-the-gateways-policy-is-a-transaction.md) | The gateway's policy is applied as a transaction that fails closed | Accepted |
| [0037](./0037-home-first-and-a-cheap-cloud.md) | Home first, and a cheap cloud for what does not fit | Accepted |
| [0038](./0038-the-crte-track.md) | A CRTE track after the four levels, and a run's own keys | Accepted |
| [0039](./0039-controlled-egress-tenant-and-sensor.md) | One controlled egress, the lab's own Entra ID tenant, and the real Defender sensor | Proposed |
| [0040](./0040-a-third-node.md) | A third node, and three votes for pve01 | Proposed |
| [0041](./0041-an-image-catalog-for-each-installation.md) | An image catalog for each installation | Accepted |
| [0042](./0042-the-wizard-ends-with-an-approved-plan.md) | The wizard ends with an approved plan, and the command line carries it out | Accepted |
| [0043](./0043-changes-of-the-platform-are-written-down.md) | Changes of the platform are written down, and uninstalling removes only what is marked | Accepted |
| [0044](./0044-a-runs-confidential-files-are-sealed-at-rest.md) | A run's confidential files are sealed at rest, and its record outlives it | Accepted |
| [0045](./0045-an-engagement-ends-by-itself.md) | An engagement ends by itself, and what it was is not told before that | Accepted |
| [0046](./0046-the-run-answers-and-the-report-is-only-compared.md) | The run answers, and the report is only compared with it | Accepted |
| [0047](./0047-the-student-applies-the-fix-they-recommended.md) | The student applies the fix they recommended, and the lab checks it | Accepted |
| [0048](./0048-the-company-moves-without-reaching-the-exercise.md) | The company moves by itself, and never reaches the exercise | Accepted |
| [0049](./0049-one-table-says-what-each-mode-tells.md) | One table says what each training mode tells | Accepted |
| [0050](./0050-the-reviewer-gives-an-opinion-and-the-facts-limit-it.md) | The reviewer gives an opinion, and the facts limit it | Accepted |
| [0051](./0051-the-client-of-a-debrief-knows-no-answer.md) | The client of a debrief knows no answer | Accepted |
| [0052](./0052-a-local-question-starts-with-a-session.md) | A question about one computer starts with a session on it | Accepted |
| [0053](./0053-the-directory-says-what-an-account-may-change.md) | The directory itself says what an account may change | Accepted |
| [0054](./0054-a-third-party-program-comes-once-by-its-digest.md) | A third-party program comes once, by its digest | Accepted |
| [0055](./0055-a-diagnostic-has-a-code-and-leaves-clean.md) | A diagnostic has a code, and leaves the controller clean | Accepted |
| [0056](./0056-the-assistants-server-is-a-table-of-questions.md) | The assistant's server is a table of questions | Accepted |
| [0057](./0057-a-plan-is-made-again-and-not-stored.md) | A plan is made again, and not stored | Accepted |
| [0058](./0058-the-assistants-consent-is-a-file-every-request-looks-for.md) | The assistant's consent is a file that every request looks for | Accepted |
| [0059](./0059-a-client-asks-and-a-person-at-the-terminal-allows.md) | A client asks, and a person at the terminal allows exactly that | Accepted |
| [0060](./0060-the-engine-says-whether-to-try-again.md) | The engine says whether to try again, and nobody guesses | Accepted |
