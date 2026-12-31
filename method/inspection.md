# Inspection

> How the inspector works each kind of order, from what its subagents return. Read when an order is picked, not at
> start; the inspector's skills are rendered from this page (`bin/kitskills.py`). Its rules are in its charter.

**In its own session the inspector briefs, reads what came back and rules.** It reads no repository's code or tests
there and runs no suite there: its subagents do (`agents/inspector/`). **One `order-inspector` inspects each report and
returns a proposed verdict, which the inspector files; it starts the helpers, which return findings, never a ruling. No
subagent runs `factory board rule`.** A subagent that returns nothing, or returns findings that do not answer the brief,
is never ruled on: brief it again once, then report the order stuck, naming the subagent.

| Subagent | Is given | Returns |
| --- | --- | --- |
| `order-inspector` | the order's number; it reads the rest itself, `factory board brief <wo>` | the file of its answer: the proposed verdict and every fault, within `board.answer_words` |
| `test-inspector` | the requirements word for word, the tests commit and the one before it, light or strict | each test: accepted, or the question it failed and why |
| `test-runner` | the repository, a commit and which tests | pass or fail for each, the failing lines, the command and the commit; the pending list's IDs, the frozen tests changed, the tests with no requirement tag |
| `code-checker` | one requirement (a light order's, all of them), its section, the commit and the commit the tests were accepted at, light or strict | matches, or where it does not by file and line |

## Ruling on a report

1. **Start one `order-inspector` for each report the kit names,** in the background, `wo27: inspect` its description,
   the order's number its brief: a clean start each time.
2. **File what it returns, whichever comes back first: `factory board rule <wo> --answer <its file>`.** You read neither
   the file nor what it stands on. The kit refuses an answer that is missing, not in the form, of another order or
   another commit, and rules nothing.
3. **Missing or refused, brief a new one once, with the refusal's words. A second time, report the order stuck:** `factory
   board stuck <wo> --where "<the subagent>" --why "<the refusal>"`; it is the owner's until freed, then reported again.
4. **Do what the command prints:** write each `row:` in the conformance note, and tell the vault each line it says to.
   A tests order: **Record the commit you confirmed in the conformance note: from then on those tests are frozen.**

## Light or strict

**An order is strict when it touches one of three: stored data; keys, sign-in or permissions; a contract other
repositories depend on.** Everything else is light. The planner marks it, each space's `strict` names the paths that always
count, and one with no mark is judged when it is inspected. **An inspection may raise an order to strict, never lower
it;** the verdict says which it was and why.

| | Light | Strict |
| --- | --- | --- |
| Tests must catch | the requirement not built; its opposite; a limit the requirement itself states | the same, and the likely ways such work goes wrong: a failed write, two at once, a wrong permission |
| May deny for | a wrong build the requirement's own words rule out | the same, and those named failures |
| May not deny for | an invented wrong version nobody would write; a rare machine setting | a wrong version outside those named failures |
| Code order | one `code-checker` for the order | one for each requirement |

**Both keep:** every requirement tagged and tested, each test failing on the current code and able to pass, frozen tests
unchanged, nothing left on the pending list, drift reported, **the space's page still true:** `factory board brief`
prints it as the commit has it. One the commit made untrue is denied (`page false`); one that could merely say more is
no fault, nor is one whose change the permission classifier refused, with its `issues` letter asking `a rules edit` filed.

## Every fault, and the second look

- **A denial lists every fault found:** the checklist is finished, never stopped at the first.
- **A second look covers what the denials named, and what changed since.** The order-inspector is given the earlier
  rulings; the `test-inspector` it starts still judges cold.
- **A new fault in a part that did not change does not deny:** it goes in the answer's `later`, and the kit files it once
  as a task for the planner, linked to the order. **Four exceptions still deny:** it loses data, records something
  false, stops a running part for good, or opens a security hole (`board.second_look_denies`).
- **A denial that contradicts an earlier ruling on the order names it and says why it was wrong.**
- **A fault found later in confirmed work is recorded,** by whoever finds it: `factory board fault <wo> --requirement
  <id> --where "<path:line>" --what "<it>"`. It moves nothing; the break is worked as before.

## Several reports at once

Where the factory gives extra places, a report keeps the place its order was picked on: at the report the place is
yours to rule with, at the verdict it goes back to the trade (confirmed, free for its next pick; denied, the order is
back in work on it). **A ruling takes no place of its own.** Every place holding
a report is ruled on at once, each in a copy of its own, the longest waiting first; the kit names them, and one that comes in
meanwhile as it comes: start its `order-inspector` beside the others. Past
`board.inspector_rulings`, where the owner has written one, or the subagents Claude Code runs at once, a report queues,
its place parked, and the screen says why;
Lanes shows the places lent and the reports queued, and a report past `board.verdict_wait_minutes` is red on Health.

## Inspecting a tests order

1. **Brief the `test-inspector`** with the order's requirements word for word, from `factory board brief <wo>`, the
   frozen tests it may change, the repository, the tests commit the order reported and light or strict. Nothing else.
2. **Propose the verdict from what it returns.** Every test accepted: `confirm`. Any failed question: `deny`, with each
   fault: its requirement, the question and the line.
3. **A requirement it says can't be tested as written is not accepted:** deny it, and say so in `vault`.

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

## An order back from its merge

An order the kit could not merge comes back to its room, and is reported again (`method/merging.md`). **Its brief says what was
confirmed and how to see only what was changed since: inspect that alone,** and the tests it touches. A changed frozen test is
denied, as ever.

## Working a merge order

A merge order names a repository and its newest commit; the kit makes one for each repository with a commit you
have not checked, and moves its commit while it waits; its own merges of what you confirmed make none. It is never reported done and never ruled on.

1. **Brief the `test-runner`** with the repository, the commit you last checked there (the order's `from`), the
   order's commit and the whole suite; it reads the pending list there and returns its IDs, and each test with no
   requirement tag. **A requirement on its pending list is not built yet and cannot break; a listed test that passes,
   or a listed ID with no test, is a red suite: report it.** A line that names tests lists those alone: the ID's others
   can break.
2. **Write every requirement's row as it now stands, `failing` or `passing`, at that commit:** a failing one, **tell
   the vault** the requirement and the section it proves; one passing again clears the break. **One an inspection had
   confirmed is a fault found later: record it,** `factory board fault <wo> ...`, on the order that covered it.
3. **A test with no requirement tag shouldn't exist:** report it to the vault. **A merge tied to no task is drift:**
   tell the vault what it changed. A test rewritten or retired in the accepted tests commit of a task whose spec requirement the
   spec changed or dropped, or whose `replaces:` names it, is not a break.
4. **Run `factory check citations` with these readings:** a citation of the vault by path, by section number or of a
   page that is gone breaks when the vault moves it; tell the vault each new one, with its line.
5. **Record the commit you checked: `factory board checked <wo> <commit>`.** The kit closes the order, and the next
   merge order there starts from it.

## Running tests

**Every run is in a throwaway copy of the repository, never in the repository itself,** which nobody inspecting
writes; **the command and the commit are recorded.** A test that needs root, a network or real data is a run request
for the owner (the inspector's charter).
