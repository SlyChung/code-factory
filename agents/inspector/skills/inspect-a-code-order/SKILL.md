---
name: inspect-a-code-order
description: The order-inspector's: the test-runner, the code-checker, the table check, then the verdict. Use when the brief names a code or check order.
---

<!-- Rendered from method/inspection.md by bin/kitskills.py: edit the page, never this file. -->

## Inspecting a code order, and a task's last

A code order's done report puts it on the inspector's list, as the vault's report does for a `component: vault` chore;
both are inspected the same way.

1. **None of the task's requirements is still on the pending list.** The `test-runner` reads the list and returns
   its IDs, as step 2 briefs it: you read neither the list nor the tests yourself.
2. **Brief the `test-runner`** on the task's frozen tests at the reported commit, the pending list there, and the
   diff of those tests against the commit you accepted: **a frozen test that changed fails the task,** unless the
   change came back through you. Every test passes, at a named commit. **A requirement the brief marks the owner's
   to run is run by nobody here:** its row is `owner run`, with the command, the space's folder and the user. **One it gives
   `factory check vault` has no test:** run that, and its row is what it says.
3. **Brief one `code-checker` for the order where it is light, one for each requirement of the order where it is
   strict,** each a clean start, told light or strict, with each section as text (the brief says where). **Code doing something the
   sections don't explain is drift:** report it.
4. **Run `factory table check` on each generated file its orders carried** (`method/generated-files.md`), as on one a
   tests commit holds: a mismatch, a file not installed by the command, or "installed: not asked", fails the task;
   quote its lines.
5. **Then propose: `confirm`, or `deny` with every fault.** What follows is the inspector's, from what the
   kit prints. Update the conformance note either way. **On done, close each requirement in its `replaces:`** in its own task's conformance note as
   `replaced by` the new IDs; a replaced requirement is no longer checked.

## Inspecting a check order (`kind: met`)

A check order covers requirements recorded as already met, each with the `met::` place the planner gave.

1. **Brief one `code-checker` for each requirement, with its `met::` place,** each a clean start.
2. **Propose: confirm only if each meets its requirement there.** Otherwise `deny` with each requirement that does
   not and where; the task is not met as it stands, and the planner replaces it with orders.
