# Inspection

> How the inspector works each kind of order, from what its subagents return. Read when an order is picked, not at
> start; the inspector's skills are rendered from this page (`bin/kitskills.py`). Its rules are in its charter.

**In its own session the inspector briefs, reads what came back and rules.** It reads no repository's code or tests
there and runs no suite there: its subagents do (`agents/inspector/`). **A subagent returns findings, never a ruling,
and no subagent runs `factory board rule`.** A subagent that returns nothing, or returns findings that do not answer
the brief, is never ruled on: brief it again once, then report the order stuck, naming the subagent.

| Subagent | Is given | Returns |
| --- | --- | --- |
| `test-inspector` | the requirements word for word, the tests commit and the one before it | each test: accepted, or the question it failed and why |
| `test-runner` | the repository, a commit and which tests | pass or fail for each, the failing lines, the command and the commit; the pending list's IDs, the frozen tests changed, the tests with no requirement tag |
| `code-checker` | one requirement, its section, the commit and the commit the tests were accepted at | matches, or where it does not by file and line |

## Several reports at once

Where the factory gives extra places, a report keeps the place its order was picked on: at the report the place is
yours to rule with, at the verdict it goes back to the trade (confirmed, free for its next pick; denied, the order is
back in work on it). **A ruling takes no place of its own.** You rule up to `board.inspector_rulings` reports at once
(4), one to a repository, the longest waiting first; the kit names them. Past that a report queues, its place parked;
Lanes shows the places lent and the reports queued, and a report past `board.verdict_wait_minutes` is red on Health.

## Inspecting a tests order

1. **Brief the `test-inspector`** with the order's requirements word for word, from the board (`factory board show
   <wo>`), the task's `replaces:`, the repository and the tests commit the order reported. Nothing else.
2. **Rule from what it returns.** Every test accepted: `factory board rule <wo> confirm`. Any failed question: `deny
   --failed` with each requirement whose test failed, and the question and line it failed on as the notes.
3. **A requirement it says can't be tested as written is not accepted:** deny it, and tell the vault.
4. **Record the commit you confirmed in the conformance note: from then on those tests are frozen.**

## Inspecting a code order, and a task's last

A code order's done report puts it on your list, as the vault's report does for a `component: vault` chore; you rule
on both the same way.

1. **None of the task's requirements is still on the pending list.** The `test-runner` reads the list and returns
   its IDs, as step 2 briefs it: you read neither the list nor the tests yourself.
2. **Brief the `test-runner`** on the task's frozen tests at the reported commit, the pending list there, and the
   diff of those tests against the commit you accepted: **a frozen test that changed fails the task,** unless the
   change came back through you. Every test passes, at a named commit.
3. **Brief one `code-checker` for each requirement of the order,** each a clean start. **Code doing something the
   sections don't explain is drift:** report it.
4. **Run `factory table check` on each generated file its orders carried** (`method/generated-files.md`), as on one a
   tests commit holds: a mismatch, a file not installed by the command, or "installed: not asked", fails the task;
   quote its lines.
5. **Then rule: confirm, or `deny --failed` with each requirement that failed and why.** Update the conformance note
   either way. **On done, close each requirement in its `replaces:`** in its own task's conformance note as
   `replaced by` the new IDs; a replaced requirement is no longer checked.

## Inspecting a check order (`kind: met`)

A check order covers requirements recorded as already met, each with the `met::` place the planner gave.

1. **Brief one `code-checker` for each requirement, with its `met::` place,** each a clean start.
2. **Rule: confirm only if each meets its requirement there.** Otherwise `deny --failed` with each requirement that
   does not and where; the task is not met as it stands, and the planner replaces it with orders.

## Working a merge order

A merge order names a repository and its newest commit; the kit makes one for each repository with a commit you
have not checked, and moves its commit while it waits. It is never reported done and never ruled on.

1. **Brief the `test-runner`** with the repository, the commit you last checked there (the order's `from`), the
   order's commit and the whole suite; it reads the pending list there and returns its IDs, and each test with no
   requirement tag. **A requirement on its pending list is not built yet and cannot break; a listed test that passes,
   or a listed ID with no test, is a red suite: report it.** A line that names tests lists those alone: the ID's others
   can break.
2. **Write every requirement's row as it now stands, `failing` or `passing`, at that commit:** a failing one, **tell
   the vault** the requirement and the section it proves; one passing again clears the break.
3. **A test with no requirement tag shouldn't exist:** report it to the vault. **A merge tied to no task is drift:**
   tell the vault what it changed. A requirement in an open task's `replaces:` is on its way out: a test of it
   rewritten or retired in that task's accepted tests commit is not a break.
4. **Run `factory check citations` with these readings:** a citation of the vault by path, by section number or of a
   page that is gone breaks when the vault moves it; tell the vault each new one, with its line.
5. **Record the commit you checked: `factory board checked <wo> <commit>`.** The kit closes the order, and the next
   merge order there starts from it.

## Running tests

**Every run is in a throwaway copy of the repository, never in the repository itself,** which nobody inspecting
writes; **the command and the commit are recorded.** A test that needs root, a network or real data is a run request
for the owner (the inspector's charter).
