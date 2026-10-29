# The spec and the board

**How a factory's vault writes what it is aiming at and how it gets there.** The vault writes both; the
orchestrator takes work from the board; the inspector proves it and keeps the conformance record.

| | The spec | The board | The tests |
| --- | --- | --- | --- |
| Says | how the system works when it is finished | what to build, in what order, and the requirements it must meet | that a requirement holds in the code |
| Written as | a manual, in the present tense | one note per goal and per task | tests in the repositories, tagged with requirement IDs |
| Written by | the vault | the vault | the trade's test-maker |
| Ends up as | the manual | crossed off | the proof that the manual is true |

**Everything marked done is provable by tests at any moment.** No untagged test, and no requirement checked
by reading alone.

## The vault

```
Home.md          the front page: what the project is, links into everything, the board's views
Rules.md         this project's rules, added to the kit's
Components.md    which repository belongs to which trade
Glossary.md      the terms the spec relies on
Specs/           one page per capability: the manual
  Interfaces/    one page per contract between components
Board/
  Goals/         one note per goal (a phase)
  Tasks/         one note per task or chore
Decisions/       one note per decision, linked from the sections it shaped
Conformance/     one note per task: requirement, test, result, commit. The inspector's alone
Questions/       one note per open question
Design/          design sessions' notes not yet decided; never binding
_roots/          every agent's overlay
```

- **Only the vault edits the vault, and only on a decision from the owner or a design session.** The one
  exception is `Conformance/`: its own git repository inside the vault folder, written and committed only by
  the inspector, and ignored by the vault's repository.
- **Folder names are plain,** with no numbers. **No audience folders:** the read hook decides who reads what.
- **Who reads what:** everyone reads the vault, except `Design/` (the owner and the vault) and the millwright,
  which reads only `Home.md`, `Rules.md`, `Components.md`, `Glossary.md`, `Questions/` and `_roots/`. Each trade
  reads its own overlay and no other's. The read hook enforces the overlays; the rest is a charter rule.
- **Git is the history.** No archive folder, no version notes on a page; a retired page is deleted.
- **`.obsidian/` is not committed by the kit.** Each machine keeps its own.

## Writing the spec

**The spec describes the finished system in the present tense,** like its manual. **It is the target, not a
description of the code:** the vault never reads code, and learns what exists from the inspector and the trades.

**One capability per page, one fact in one place.** A page covers:

**purpose**; **how it works**, one section per mechanism; **interfaces**, linking the interface pages, never
restating them; **operating it**: how it starts, what configures it, how to see it is healthy; and **failure
and recovery**.

**Every section carries a state line under its heading, ending in a block ID:**

```markdown
## The store commits each tick
state:: built · tasks:: [[clock-t2]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one.

> [!pending] [[clock-t5]]
> The store posts a still checkpoint every 30 seconds instead of every minute.
```

- **`state:: planned`** is a section no task has built yet. **It is written exactly as if built.**
- **`state:: built`** is a section the inspector has confirmed. **Built text is always true of the code.**
- **`state:: pending`** is a built section with a change on the way: **the change goes in a `> [!pending]`
  callout naming its task,** and the built text stays as it is until that task is done.
- **Links point at block IDs, not headings:** `[[The Tick Clock#^clock-store-commits]]`. A heading gets
  reworded; a block ID stays.
- **The spec explains how; a decision note explains why.** Options weighed, who decided and when go in
  `Decisions/`, linked from the section.

**Write for Obsidian's core features:** wikilinks, block IDs, properties, callouts, search and Bases.
**Nothing depends on a community plugin.** Inline fields (`state::`) are found by search. **Filenames are
titles,** in Title Case with spaces; board notes are named by their ID (`clock-t2`), decisions as
`D-0042 Short Title`. **Every page has properties,** at least `type` and `tags`, and **a property holding a
link is quoted:** `builds: ["[[The Tick Clock#^clock-store-commits]]"]`.

## Requirements and tests

**A requirement is one sentence with one ID, testable as written, and names the section it proves.** Its ID
is the task's plus `-r` and a number: `clock-t2-r1`. One that cannot be tested as written goes back to the
vault to be rewritten.

**Every requirement becomes a test, tagged with its ID.** In Python, a marker:

```python
@pytest.mark.req("clock-t2-r1")
def test_one_commit_per_tick_with_observations():
    ...
```

- **Tests come first.** The trade's test-maker writes one test per requirement, and each fails on the
  current code. The tests and the pending list are committed alone, before any code.
- **A requirement the code already meets** gets `@pytest.mark.req("clock-t2-r1", existing=True)`, which
  passes at once; the inspector confirms it as already met.
- **A test that needs root, a network or real data** is marked `run:: owner` on the requirement and
  `@pytest.mark.req("clock-t2-r3", run="owner")` on the test. The inspector files it as a run request; the
  owner runs it and the console writes the results where the request says.
- **The inspector accepts the tests commit, and the tests are frozen.** The implementation subagent writes
  the code until they pass, and never changes them. **Frozen is checked by the inspector's diff** against the
  commit it accepted.
- **No untagged test.** One is a finding, reported to the vault.
- **The tests stay** after their task is crossed off, so every built section keeps the tests that prove it.

**The pending list.** A repository keeps `pending-requirements.txt` beside its tests: one requirement ID a
line, for each accepted test whose code has not landed. **The list is never in a test,** so a frozen test is
never touched to change it.

- **A listed test runs as strictly expected to fail.** The suite stays green while the code is unwritten, and
  **a listed test that starts passing turns the suite red,** so the code cannot land without its ID coming off.
- **A listed ID with no test behind it is an error.** The list cannot outlive its tests.
- **The trade adds the IDs with the tests commit and takes them off with the code.** The inspector refuses a
  task done while any of its IDs is listed.
- **On a merge, only a requirement that is not listed can break.**
- **The kit's pytest plugin enforces all of this:** `testing/factory_req.py`, loaded with `-p factory_req`.

## The board

**The board is the gap between the spec and the code, organised as work.** **Only the vault writes it, and it
changes a state only on a report.**

### Goals

**A goal is a phase:** an outcome that later work builds on. Phases run on one line for the whole project.
**Goals group the work; there are no projects.**

```markdown
---
type: goal
id: clock-g1
spec: ["[[The Tick Clock]]"]
target: 2026-11
after: ["[[store-g1]]"]
state: working
tags: [goal]
---

# clock-g1 · The system runs off one clock

## Requirements

- No scheduled job remains outside the clock. ^clock-g1-r1

## Tasks

- [[clock-t1]] · [[clock-t2]]
```

- **`after`** names the phase that must be accomplished first. **`target`** is a date, a month or `later`.
- **A goal's requirements are system-level** and become integration tests.
- **States:** `planned` until the phase before it is signed off; `working` while any task is open;
  `ready for review` when the inspector reports, after its last task, that the goal's own requirements pass;
  `accomplished` when the owner signs it off.
- **The owner signs off every phase.** When a goal is ready for review the vault writes to the owner, and **the
  next phase's tasks stay planned until the owner signs.** What the owner adjusts first goes into the spec and
  the board as decisions.

### Tasks and chores

**A task is what the orchestrator claims,** one note in `Board/Tasks/` (goals are in `Board/Goals/`).

```markdown
---
type: task
id: clock-t2
goal: "[[clock-g1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: ["[[clock-t1]]"]
rank: 2
state: held
orders: [job-7, job-8]
holds: ["[[2026-10-30-store-clock-t2-job-7-lock-timeout]]"]
tags: [task]
---

# clock-t2 · The store commits each tick

## Requirements

- The store makes exactly one commit for each tick that has observations. ^clock-t2-r1
- The store makes no commit on a tick with no observations. ^clock-t2-r2
- A crash between ticks loses at most one tick's observations. ^clock-t2-r3
  run:: owner · the test kills the store mid-batch, which needs root

## Log

- 10-29 claimed; orders job-7, job-8 · 10-30 tests accepted · 10-30 held on the owner
```

- **`builds`** links the exact sections. **`component`** names the repository, never the trade: the
  orchestrator routes by `Components.md`.
- **`rank`** orders tasks within their phase, and the vault sets it; **the orchestrator takes the top-ranked
  open task in the current phase,** the one with the lowest rank number.
- **`orders`** and **`holds`** come from the orchestrator's reports. **The log** is one line per change of state.
- **Done tasks stay** in `Board/Tasks/`, linked from conformance and the spec.

**A chore** is a task with no section behind it, such as tagging old tests: `type: chore`, requirements like
any task, no `builds`, the same ranks, phases and states.

### States and the reports that move them

| Event | From | To | Reported by |
| --- | --- | --- | --- |
| its phase is current and everything it waits for is done | planned | open | the vault sees it |
| claimed, with its order numbers | open | claimed | orchestrator |
| a question or a run request blocks it | claimed | held | orchestrator |
| the block is answered | held | claimed | orchestrator |
| all its orders finished | claimed | proposed done | orchestrator |
| every requirement proven | proposed done | done | inspector |
| not proven, with the reasons | proposed done | open | inspector |

**Every report is one letter to the vault.** On `done`, the vault marks the sections built and folds in their
pending callouts: that is how the manual grows. **A requirement that breaks after done** becomes a task to
restore it; **an untagged test** becomes a task to tag or remove it; **drift**, code doing something the spec
doesn't explain, goes to the owner with the vault's default: write it into the spec, or a task to remove it.

### Holds

**Every hold is a file:** a letter or a run request with the task's ID in its filename. **Whom it waits on** is
where the file sits: the owner's mailbox or the run queue, or another agent's mailbox. **Blocked by another
task is not a hold:** it comes from `waits_for`, and the task stays planned.

### Breaking the gap into tasks

**Start from what isn't built** under the current goal: planned sections and pending callouts. **One task per
piece one component can build,** with requirements that prove those sections and nothing beyond them; order
by `waits_for` and rank. **Every planned section and pending callout under the goal is built by some task.**

## Views

**`Home.md`** carries a Bases table of open and held tasks by goal, and a list of what waits on the owner:
every hold whose file sits in the owner's mailbox or the run queue. **Each goal note** lists its tasks.
