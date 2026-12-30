# The spec and the board

How a factory's vault writes what it is aiming at and how it gets there.

| | The spec | The board | The tests |
| --- | --- | --- | --- |
| Says | how the finished system works, and the requirements it meets | what to build, and in what order | that a requirement holds in the code |
| Written as | a manual, in the present tense | one note per goal and per task | tests, tagged with requirement IDs |
| Written by | the vault | the planner | the trade's test-maker |

**Everything marked done is provable by tests or the vault check at any moment.**

## The vault

```
Home.md          the front page and the board's views
Rules.md         this project's rules, added to the kit's
Components.md    which repository belongs to which trade
Glossary.md      the spec's terms
Specs/           one page per capability: the manual
  Interfaces/    the contracts between components
Board/
  Goals/         one note per goal
  Tasks/         one note per task or chore
Decisions/       one note per decision
Conformance/     each task's proof
Questions/       one note per question
Design/          undecided notes; never binding
_roots/          every agent's overlay
```

Where each note lives: `method/vault-layout.md`. Generated files: `method/generated-files.md`.

- **Only the vault edits the vault, and only on a decision from the owner or a design session.** The exceptions
  are `factory board`'s writes and `Conformance/`: the inspector's own git repository inside the vault folder, ignored
  by the vault's.
- Who reads what: everyone reads the vault, except `Design/` (the owner and the vault) and the millwright
  (only `Home.md`, `Rules.md`, `Components.md`, `Glossary.md`, `Questions/` and `_roots/`). Each trade reads only
  its own overlay.
- Git is the history: a retired page is deleted.

## Writing the spec

**The spec describes the finished system in the present tense,** like its manual.

**One capability per page, one fact in one place.** A page covers:

purpose; how it works, one section per mechanism; interfaces, linking the interface pages, never
restating them; operating it: starting, configuring, checking its health; and failure
and recovery.

**Every section carries a state line under its heading, ending in a block ID:**

```markdown
## The store commits each tick
state:: built · tasks:: [[p1-t2-builders]] ^clock-store-commits

The store commits once per tick.

> [!pending] change order 2026-12-03-claude_design-checkpoints
> The store posts a checkpoint every 30 seconds.
```

- `state:: planned` is a section no task has built yet. **It is written exactly as if built.**
- `state:: built` is a section the inspector has confirmed. **Built text is always true of the code.**
- `state:: pending` is a built section with a change on the way: **the change goes in a `> [!pending]`
  callout naming its change order,** and the built text stays as it is until its task is done.
- **Links point at block IDs, not headings:** `[[The Tick Clock#^clock-store-commits]]`.
- **The spec explains how; a decision note in `Decisions/` explains why.**
- **A factory upgrade is a decision note** whose body carries the line `factory apply` sends the vault:
  `2026-10-30 factory: v11 | The monitor for draft 3 | kind: not mail (monitor) | status: in force`.

### Requirements in the spec

**A requirement lives under its section:** a list item ending in the section's block ID plus `-r<N>`, reading
**"When <condition>, the <thing> shall <result>"** (or "While", "Where", "If ..., then", or plain "The <thing>
shall"), with at least one when-and-then example:

```markdown
- When a tick has observations, the store shall make exactly one commit. ^clock-store-commits-r1
  example:: when a tick has three observations, then the store makes one commit holding all three
```

**The spec changes by change order:** `method/change-orders.md`.

**Write for Obsidian's core features,** never a community plugin: wikilinks, block IDs, properties, callouts
and Bases. **Filenames are titles;** board notes are named by their ID (`p1-t2-builders`), decisions as
`D-0042 Short Title`, four digits. **Every page has `type` and `tags` properties,** and a property holding a link
is quoted.

## Requirements and tests

**A requirement is one sentence with one ID, testable as written.** **A task lists the spec's by the spec's own ID,**
`clock-store-commits-r1`; its order gives the words. Work with nothing in the spec behind it keeps its own:
`t212-r1`.

**Every requirement becomes a test, tagged with its ID.** In Python, a marker:

```python
@pytest.mark.req("clock-store-commits-r1")
def test_one_commit_per_tick_with_observations():
    ...
```

- **Tests come first,** each failing on the current code: the tests and the pending list are committed
  alone, before any code.
- **A requirement the code already meets** gets `existing=True`; the
  inspector confirms it.
- **A test that needs root, a network or real data** is marked `run:: owner` on the requirement and
  `run="owner"` in the test's marker.
- **A vault chore's requirement names the vault check, not a test:**
  `check:: vault · <paths>`, or bare: the whole vault. The inspector runs `factory check vault <paths>` and writes its
  row.
- **The inspector accepts the tests commit, and the tests are frozen:** the code is written until they pass,
  never changing them. **Frozen is checked by the inspector's diff** against the commit it accepted.
- **The tests stay** after their task is done, until the spec changes what they prove.
- **`factory board show <requirement>`** gives its state, tests, tasks and orders. **It is
  proven only when every open task that lists it is confirmed.**

The pending list, `pending-requirements.txt` beside a repository's tests, names the accepted tests whose code
has not landed; rules in `method/testing.md`.

**When the spec changes a requirement, its tests change with it.**

1. **The vault writes the change as a pending callout** (`factory spec apply`), and a new task lists the requirement
   (the commit's `Replaces:`), a dropped one too.
2. **In the tests stage the test-maker rewrites that requirement's tests** to the new words, the tag kept, failing on
   the current code, or retires (deletes) a dropped one's.
3. **A frozen test changes only if the order covers every requirement tagged on it, and the spec changed each since its
   tests were accepted;** any other fails, but losing such a tag or gaining an `existing=True` one. The accepted commit freezes them.
4. When the task is done, the vault folds the callout in.
5. **A task's own requirement is changed by `replaces: [t212-r1]`:** its tests take the new task's ID, and it closes as
   `replaced by t215-r1`. A requirement left out of `replaces:`, or not listed, keeps its old test, which fails on the
   next merge.

The conformance record is one note per task, and one per goal for its own requirements, `Conformance/<goal>/<task>.md`
(or `<goal>.md`), with `type: conformance`, `task` and `accepted:` (the tests commit) as properties and one row per
requirement:

```markdown
| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
| clock-store-commits-r1 | tests/test_store.py::test_one_commit_per_tick | passing | 3f2a9c1 |
| clock-store-commits-r3 | tests/test_crash.py::test_loses_one_tick | owner run | |
```

- **Where several tasks list one, the newest's row counts.**
- A result is one of `passing`, `failing`, `pending` (on the pending list), `owner run` (waiting on the
  owner's run: its task may be done, its goal not accomplished) and `replaced by t215-r1`. The commit is the one the result was read at.

## The board

**The board is the gap between the spec and the code, organised as work.** **The planner writes it; the kit works out a
task's state.**

### Goals

**A goal is an outcome later work builds on, inside one phase.**

```markdown
---
type: goal
id: p1-clock1
phase: 1
spec: ["[[The Tick Clock]]"]
target: 2026-11
after: ["[[p1-store1]]"]
state: working
started: 2026-10-20
tags: [goal]
---

# p1-clock1 · The system runs off one clock

setup::
  - environment: store

## Requirements

- No scheduled job remains outside the clock. ^p1-clock1-r1
```

- `after` names the goals that must be accomplished first. `target` is a date, a month or `later`.
- `phase` is the one its name begins with, `PHASE 1` on the Roadmap; one added between two takes a letter, `8b`
  (`method/naming.md`). `factory check vault` refuses anything else.
- `started:` and `accomplished:` are the days it went working and was signed off.
- **A goal's requirements are system-level** and become integration tests.
- States: `planned` until it opens; `working` while any task is open; `ready for review` when its last
  task is done; `accomplished` when the owner signs it off.
- **The kit opens a goal** in an open phase once the goals it comes after are accomplished and no gap at goal or
  task level holds it (`method/working-with-the-owner.md`).
- `setup::` lists what the goal's repositories need on the machine, one item each: `- environment: <repository>`
  (from its own pins), `- unit: <name> · <repository>`, `- crontab: <block> · <repository>`,
  `- promotion: <ENV> · <repository>`, and `- owner: <what the owner does> · <a short id>` for a step no command does,
  ticked `· done <date>`; else `setup:: none`. The trades file the rest in two
  batches of run requests. **A task's `waits_for` may name one as `setup:<id>`:** the task stays planned until
  it is ticked.

### Tasks and chores

**A task is the board's unit of work,** one note in `Board/Tasks/` (goals: `Board/Goals/`), kept there when done.

```markdown
---
type: task
id: p1-t2-builders
goal: "[[p1-clock1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
waits_for: ["[[p1-t1-builders]]"]
rank: 2
state: held
orders: [p1-t2-wo7-store-each-tick, p1-t2-wo8-crash-loses-one]
replaces: []
holds: ["[[2026-10-30-store-wo7-lock-timeout]]"]
tags: [task]
---

# p1-t2-builders · The store commits each tick

## Requirements

- clock-store-commits-r1
- clock-store-commits-r3
  run:: owner · it needs root
```

- `builds` links the exact sections. `component` names the repository, never the trade.
- `rank` orders tasks within their phase, and the vault sets it; **the planner writes the orders of the task
  nearing opening with the lowest rank in its phase.** **A `component: vault` chore is the vault's:** an order on its list;
  the inspector rules.
- `orders` and `holds` come from the kit's record. The log is one line per change of state.
- `replaces` lists done tasks' own requirements that this one changes.

A chore is a task with no section behind it: `type: chore`, no `builds`.

### States

| Event | From | To | What the kit reads |
| --- | --- | --- | --- |
| its goal is open, no task gap holds it, its waits are done | planned | open | goal working, waits done |
| an order of it is picked | open | claimed | an order `picked` |
| an order is held or stuck, none picked | claimed | held | `held` or `stuck` |
| an order is picked again | held | claimed | an order `picked` |
| every order reported or done | claimed | proposed done | each `reported` (a code order) or `done` |
| the inspector confirms the last order | proposed done | done | every order `done` |
| an order denied | proposed done | claimed or open | the order `picked` or `open` |

On `done`, the kit asks the vault to mark the sections built and fold in their
callouts. A requirement that breaks after done, and was not
replaced, becomes a task to restore it; an untagged test, a task to tag or remove it; drift, code doing
something the spec doesn't explain, goes in the vault's digest with its default: spec it, or remove it.

**Every hold is a file:** a letter or a run request with the task's ID in its filename; where it sits says whom
it waits on. **Blocked by another task is not a hold:** that is `waits_for`, and the task stays planned.

**Every planned section and pending callout under the current goal is built by some task:** one per piece one
component can build, with requirements that prove those sections and nothing more.

## Views

`Home.md` carries a Bases table of open and held tasks by goal, and every hold whose file sits in the
owner's mailbox or the run queue.
