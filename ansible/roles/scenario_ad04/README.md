# Role `scenario_ad04` — AD-04 Archive exercise variants

This role applies AD-04's **variant** on top of a well-kept file server. As in every family, the risk
condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run secrets never enter
the repository.

## Family at a high level

- **Theme.** Permissions on a file server: what was decided about each folder, and what people can really
  do. The briefing asks who can open each department's documents, where that access comes from, and which
  folders look open and are not.
- **Secure baseline (public, in this repo).** `file_server` follows one plan of access: a group of the
  directory for each right on each folder, folders that inherit nothing from the volume, and shares that
  name the same groups. `target_artifact` publishes the audited document in the folder `Returns`, for
  Finance.
- **Distractors (every variant).** Two folders look open, and one door of each holds. The share of
  `Transition` admits every account of the domain, and its folder admits only Operations. The folder
  `Board` still has what the volume gave it, which lets every user read, and its share admits only Legal:
  nobody reaches it through the network, but the gap is there for the day somebody shares it another way.
  `Common`, which every employee reads on purpose, is normal too.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the plan is the fix |

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Writing the `default` variant

The maintainer writes it. Three files change together, and `adlab deploy` refuses the variant until the
first two do:

1. `tasks/default.yml`, which runs on `files01` after the distractors. A task that needs the directory
   delegates to `groups['dc'][0]`.
2. `scenarios/AD-04-archive/family.yaml`: add `default` to `variants`.
3. `defaults/main.yml` of this role: say in `scenario_ad04_variants` what the variant leaves. `opens` is
   what people can do that the plan does not give them, by their group; `folders` is where the variant
   changes permissions. Until then gate G5 answers UNKNOWN for it, and the run does not open.

It has to leave alone what gate G4 checks: each department reads all its documents and changes its own.
It also leaves the distractors alone, and adds to a folder's permissions instead of setting them again:
`file_server` would put them back on the next run of the phases, and the two would take turns.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-04/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-04/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course). It has to leave what
`scenario_ad04_variants` says of that variant, or gate G5 blocks the run.

## Gate

[`playbooks/gate_ad04.yml`](../../playbooks/gate_ad04.yml) answers G4 and G5 for this family, and
[`playbooks/retest_ad04.yml`](../../playbooks/retest_ad04.yml) says whether the exposure is gone after a
student's fix. Neither reads permissions to guess what they give. Both share two task files:

1. [`tasks/ways.yml`](tasks/ways.yml) lists, on the file server, every document of the plan and every
   share through which there is a path to it.
2. [`tasks/requests.yml`](tasks/requests.yml) asks for each of them, from the workstation, as somebody of
   each department and as the assessor, who stands for any other account. It opens each document and
   creates a file in each folder, which Windows deletes as it closes.

G4 fails when somebody lacks a right that the plan gives. G5 fails when somebody has one that neither the
plan nor the variant gives, or lacks one that the variant says it opens. It also checks that the target
document is audited, that the distractors look open, and that permissions change only where the plan or
the variant says. A passing line says only that.
