# ADR 0053 — The directory itself says what an account may change

- **Status:** Accepted
- **Date:** 2027-01-01
- **Deciders:** Platform maintainer

## Context

AD-06 is about rights in the directory. Its gates have to compare what each account can change with a plan of
delegation, over every object of the run, and its retest has to accept any fix that takes an excess away. The list of
permissions of an object does not answer that by itself: what counts is the sum of its own entries and the inherited
ones, for every group the account is in, its nested ones too, and for the class of the object.

## Considered alternatives

- **Read the lists and work out the result.** It needs no request as somebody else. It also repeats in a script the
  rules that the domain controller applies, and a mistake there opens a run that is not what it says.
- **Compare the entries with the ones the plan wrote.** An entry of somebody else's, a nested group or an owner would go
  unseen, and a correct fix that is written differently would fail.
- **Try every change and undo it.** It is the real thing, on objects that belong to the exercise, and an interrupted
  gate would leave them changed.
- **Ask the domain controller, in the name of each account (chosen).** Active Directory computes, for whoever asks, the
  attributes they may write (`allowedAttributesEffective`), the objects they may create (`allowedChildClassesEffective`)
  and whether they may change the permissions (`sDRightsEffective`).

## Decision

1. The gate and the retest read these three attributes of every object, as somebody of each department, as each
   technician of the help desk and as the assessor. Whatever the plan does not give is an excess.
2. The three do not cover the right to give a new password. It is asked for with a password of one letter, which no
   policy accepts: whoever may not is refused, and whoever may is told that it is too weak. No password changes.
   `krbtgt` and accounts marked as needing no password are left out, because Windows would not refuse it for them.
3. The agreed work is done for real, by the gate alone, on an account that it makes in each department's unit and
   deletes in any case. The same account serves to try what is not the work: disabling it, deleting it, putting it into
   a group.
4. A variant says where it gives more than the plan, by the name of an object, and the gate expects exactly that.

## Consequences

- (+) Groups, inheritance, ownership and classes are resolved by the domain controller and not by the lab.
- (+) The retest accepts any fix: a narrower entry, a moved object, an empty group.
- (−) A right to delete one particular object, and nothing else, is not seen. Deleting is only tried on the gate's own
  accounts.
- (−) The gate leaves records of its own in the Security log: refused passwords, and accounts created and deleted.
- (−) Only the people who ask are covered. A right of one person is found if that person is among them, so a variant
  that gives one adds them to `scenario_ad06_people`.
