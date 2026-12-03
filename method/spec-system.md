# The spec and the board

**How a factory's vault writes what it is aiming at and how it gets there.**

| | The spec | The board | The tests |
| --- | --- | --- | --- |
| Says | how the finished system works, and the requirements it meets | what to build, and in what order | that a requirement holds in the code |
| Written as | a manual, in the present tense | one note per goal and per task | tests, tagged with requirement IDs |
| Written by | the vault | the vault | the trade's test-maker |

**Everything marked done is provable by tests or the vault check at any moment.**

## The vault

```
Home.md          the front page and the board's views
Rules.md         this project's rules, added to the kit's
Components.md    which repository belongs to which trade
Glossary.md      the spec's terms
Specs/           one page per capability: the manual
  Interfaces/    one page per contract between components
Board/
  Goals/         one note per goal (a phase)
  Tasks/         one note per task or chore
Decisions/       one note per decision
Conformance/     one note per task: its proof
Questions/       one note per question
Design/          undecided notes; never binding
_roots/          every agent's overlay
```

**Where each note lives: `method/vault-layout.md`.** **Generated files: `method/generated-files.md`.**

- **Only the vault edits the vault, and only on a decision from the owner or a design session.** The one
  exception is `Conformance/`: the inspector's own git repository inside the vault folder, ignored by the vault's.
- **Who reads what:** everyone reads the vault, except `Design/` (the owner and the vault) and the millwright
  (only `Home.md`, `Rules.md`, `Components.md`, `Glossary.md`, `Questions/` and `_roots/`). Each trade reads only
  its own overlay.
- **Git is the history:** no archive folder or version notes; a retired page is deleted.

## Writing the spec

**The spec describes the finished system in the present tense,** like its manual: the target.

**One capability per page, one fact in one place.** A page covers:

**purpose**; **how it works**, one section per mechanism; **interfaces**, linking the interface pages, never
restating them; **operating it**: starting, configuring, checking its health; and **failure
and recovery**.

**Every section carries a state line under its heading, ending in a block ID:**

```markdown
## The store commits each tick
state:: built · tasks:: [[clock-t2]] ^clock-store-commits

The store commits once per tick.

> [!pending] [[clock-t5]]
> The store posts a checkpoint every 30 seconds.
```

- **`state:: planned`** is a section no task has built yet. **It is written exactly as if built.**
- **`state:: built`** is a section the inspector has confirmed. **Built text is always true of the code.**
- **`state:: pending`** is a built section with a change on the way: **the change goes in a `> [!pending]`
  callout naming its task,** and the built text stays as it is until that task is done.
- **Links point at block IDs, not headings:** `[[The Tick Clock#^clock-store-commits]]`.
- **The spec explains how; a decision note in `Decisions/` explains why.**
- **A factory upgrade is a decision note** whose body carries the line `factory apply` sends the vault:
  `2026-10-30 factory: v11 | The monitor for draft 3 | kind: not mail (monitor) | status: in force`.

### Requirements in the spec

**A requirement lives under its section:** a list item, its block ID the section's plus `-r` and a number, reading
**"When <condition>, the <thing> shall <result>"**, with at least one when-and-then example:

```markdown
- When a tick has observations, the store shall make exactly one commit. ^clock-store-commits-r1
  example:: when a tick has three observations, then the store makes one commit holding all three
```

**The kit checks each requirement a change adds or changes,** refusing one out of the form (`spec.requirement_form`,
or `"warn"`); **one that exists is only warned about.** **The spec changes by change order:** `method/change-orders.md`.

**Write for Obsidian's core features,** never a community plugin: wikilinks, block IDs, properties, callouts,
search and Bases. **Filenames are titles;** board notes are named by their ID (`clock-t2`), decisions as
`D-0042 Short Title`, four digits. **Every page has `type` and `tags` properties,** and a property holding a link
is quoted.

## Requirements and tests

**A requirement is one sentence with one ID, testable as written, and names the section it proves.** Its ID
is the task's plus `-r` and a number: `clock-t2-r1`; its `spec::` names the spec's.

**Every requirement becomes a test, tagged with its ID.** In Python, a marker:

```python
@pytest.mark.req("clock-t2-r1")
def test_one_commit_per_tick_with_observations():
    ...
```

- **Tests come first,** each failing on the current code: the tests and the pending list are committed
  alone, before any code.
- **A requirement the code already meets** gets `@pytest.mark.req("clock-t2-r1", existing=True)`; the
  inspector confirms it as already met.
- **A test that needs root, a network or real data** is marked `run:: owner` on the requirement and
  `@pytest.mark.req("clock-t2-r3", run="owner")` on the test.
- **A vault chore's requirement names the vault check, not a test:**
  `check:: vault · <paths>`, or bare: the whole vault. The inspector runs `factory check vault <paths>` and writes its
  row.
- **The inspector accepts the tests commit, and the tests are frozen:** the code is written until they pass,
  never changing them. **Frozen is checked by the inspector's diff** against the commit it accepted.
- **The tests stay** after their task is done, proving its sections, until a later task replaces them.

**The pending list,** `pending-requirements.txt` beside a repository's tests, names the accepted tests whose code
has not landed; rules in `method/testing.md`.

**When a task changes built behaviour, its tests change with it.**

1. **The vault writes the change as a pending callout** and gives the task `replaces: [clock-t2-r1]`: the
   requirements whose tests prove the changed behaviour, from the board and conformance, never the code.
2. **In the tests stage the test-maker rewrites each replaced requirement's tests** to the new behaviour,
   tagged with the task's own requirement and failing on the current code, **or retires** (deletes) them
   where the behaviour goes away.
3. **The inspector accepts a change to a frozen test only if every requirement tagged on it is in
   `replaces:`;** any other changed frozen test fails acceptance. The accepted commit freezes the new versions.
4. **When the task is done,** each replaced requirement closes in conformance as `replaced`
   (`replaced by clock-t5-r1`), no longer checked; the vault folds the callout in.
5. **A requirement left out of `replaces:`** keeps its old test, which fails on the next merge and is
   reported broken.

**The conformance record** is one note per task, and one per goal for its own requirements, `Conformance/<id>.md`, with `type: conformance`, `task` and
`accepted:` (the tests commit) as properties and one row per requirement:

```markdown
| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
| clock-t2-r1 | tests/test_store.py::test_one_commit_per_tick | passing | 3f2a9c1 |
| clock-t2-r3 | tests/test_crash.py::test_loses_one_tick | owner run | |
```

- **A result is one of** `passing`, `failing`, `pending` (on the pending list), `owner run` (waiting on the
  owner's run: its task may be done, its goal not accomplished) and `replaced by clock-t5-r1`. **The commit** is the one the result was read at.

## The board

**The board is the gap between the spec and the code, organised as work.** **The vault writes it; the kit moves a task's
state.**

### Goals

**A goal is a phase:** an outcome that later work builds on.

```markdown
---
type: goal
id: clock-g1
phase: 1
spec: ["[[The Tick Clock]]"]
target: 2026-11
after: ["[[store-g1]]"]
state: working
started: 2026-10-20
tags: [goal]
---

# clock-g1 · The system runs off one clock

reviewed:: 2026-10-19

setup::
  - environment: store

## Requirements

- No scheduled job remains outside the clock. ^clock-g1-r1
```

- **`after`** names the phase that must be accomplished first. **`target`** is a date, a month or `later`.
- **`phase`**, optional, is the number the Roadmap shows, `PHASE 1`: whole, or `0.5` for a step between, one decimal
  at most. `factory check vault` refuses anything else.
- **`started:`** and **`accomplished:`** are the days it went working and was signed off.
- **A goal's requirements are system-level** and become integration tests.
- **States:** `planned` until the phase before is signed off; `working` while any task is open;
  `ready for review` when the inspector reports its own requirements pass; `accomplished` when the owner signs it off.
- **`reviewed::`** is the day the owner signed off the goal's readiness review; **a goal opens only when its review
  passes** (`factory check vault --ready`, `method/working-with-the-owner.md`).
- **`setup::`** lists what the goal's repositories need on the machine, one item each: `- environment: <repository>`
  (from its own pins), `- unit: <name> · <repository>`, `- crontab: <block> · <repository>`,
  `- promotion: <ENV> · <repository>`, and `- owner: <what the owner does> · <a short id>` for a step no command does,
  ticked `· done <date>`; `setup:: none` when there is nothing. The trades file the rest in two
  batches of run requests. **A task's `waits_for` may name one as `setup:<id>`:** the task stays planned until
  it is ticked.

### Tasks and chores

**A task is the board's unit of work,** one note in `Board/Tasks/` (goals: `Board/Goals/`), kept there when done.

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
replaces: []
holds: ["[[2026-10-30-store-clock-t2-job-7-lock-timeout]]"]
tags: [task]
---

# clock-t2 · The store commits each tick

## Requirements

- When a tick has observations, the store shall make exactly one commit. ^clock-t2-r1
  spec:: ^clock-store-commits-r1
- A crash between ticks loses at most one tick's observations. ^clock-t2-r3
  run:: owner · it needs root
```

- **`builds`** links the exact sections. **`component`** names the repository, never the trade.
- **`rank`** orders tasks within their phase, and the vault sets it; **the orchestrator takes the open task with
  the lowest rank in the current phase.** **A `component: vault` chore is the vault's:** an order on its list;
  the inspector rules.
- **`orders`** and **`holds`** come from the kit's record. **The log** is one line per change of state.
- **`replaces`** lists done requirements whose behaviour this task changes, as above.

**A chore** is a task with no section behind it: `type: chore`, no `builds`.

### States

| Event | From | To | What the kit reads |
| --- | --- | --- | --- |
| its goal's readiness review passes and everything it waits for is done | planned | open | goal working, waits done |
| claimed, with its order numbers | open | claimed | handed over or dispatched |
| a question or a run request blocks it | claimed | held | a hold |
| the block is answered | held | claimed | no hold |
| all its orders finished | claimed | proposed done | orders code done |
| every requirement passes or waits on the owner | proposed done | done | `done accepted` |
| not proven, with the reasons | proposed done | open | `done not accepted` |

On `done`, the kit asks the vault to mark the sections built and fold in their
callouts. **A requirement that breaks after done,** and was not
replaced, becomes a task to restore it; **an untagged test**, a task to tag or remove it; **drift**, code doing
something the spec doesn't explain, goes in the vault's digest with its default: spec it, or remove it.

**Every hold is a file:** a letter or a run request with the task's ID in its filename; where it sits says whom
it waits on. **Blocked by another task is not a hold:** that is `waits_for`, and the task stays planned.

**Every planned section and pending callout under the current goal is built by some task:** one per piece one
component can build, with requirements that prove those sections and nothing more.

## Views

**`Home.md`** carries a Bases table of open and held tasks by goal, and every hold whose file sits in the
owner's mailbox or the run queue.
