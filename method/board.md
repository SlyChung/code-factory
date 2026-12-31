# The board's record

> **The board is one record, kept by the kit in the vault's repository, and changed only by `factory board`.** The goal
> and task notes are rendered from it. Read when a command is needed, not at start.

## The record

`Board/record/` in the vault's repository holds one JSON file an item:

| Part | File | Holds |
| --- | --- | --- |
| phase | `phases/p<n>.json` | a boundary the owner sets and signs |
| goal | `goals/<goal>.json` | its note's front matter and body, its requirements |
| task | `tasks/<goal>/<task>.json` | its note's front matter (`waits_for` is its link to the tasks it comes after, `rank` its priority), its requirements, its log |
| work order | `orders/<order>.json` | one agent's piece of a task, or a kit order: its status, what it comes after, links, covers, report |
| question | `questions/<question>.json` | what was asked, by whom, of whom, the answer; the orders it holds |
| run request | `runs/run<n>.json` | a run request an order waits on, and its result |
| gap | `gaps/<gap>.json` | what could not be planned: phase, level, kind, what is missing, what it holds up; when it was filed, escalated and closed, and by what |
| log | `log/<YYYY-MM>.jsonl` | every change: what, who, when |

`board.json` carries the schema version. A change to one task rewrites no other goal's data. `numbers.json`
holds the highest number given of each kind. Every name: `method/naming.md`.

## The notes are rendered

The kit renders every goal and task note from the record at every change, at its path and with its block IDs, so
every vault link still resolves. Each note says it is generated, after its front matter. **A
rendered note is never read back as the source:** the kit, the check, the monitor and the data tools read the record.
**The fence refuses a hand edit** of a note or the record, by any tool (`BOARD`).

## Status is worked out from links

**A work order waits only on things with a number:** a question, a run request, another order. Its status moves as
below and no other way:

| From | To | When | Set by |
| --- | --- | --- | --- |
| new | held | it comes after an order that is not done | the kit |
| new | open | it waits on nothing | the kit |
| open | picked | its agent takes it | `pick` |
| picked | held | a link is filed against it | `ask`, `run`, `wait` |
| held | open | every link is resolved | the kit, each pass |
| picked | reported | the done form is filed | `done` |
| reported | done | confirmed | `rule` |
| reported | picked | denied, with notes | `rule` |
| reported | open | denied after the reporter's session was cleared, past `board.verdict_wait_minutes` | `rule` |
| reported | stuck | denied once more than `board.denials_before_stuck` (1: the second denial), counted since the owner last freed it: the owner's (A1) | `rule` |
| picked | stuck | the stuck form is filed: nothing can be named | `stuck` |
| reported | stuck | the inspector's: no answer it could file, twice | `stuck` |
| reported | withdrawn | a punch-list denial past that setting | `rule` |
| stuck | open | the owner frees it | `free` |
| stuck | reported | the same, one the inspector could not rule on | `free` |
| stuck | withdrawn | stuck by denials, replaced by an order of the same task, the two linked | `withdraw` |
| new | withdrawn | replaced by an order of the same task, the two linked; the orders after it follow the replacement | `withdraw` |
| held | withdrawn | the same, never picked | `withdraw` |
| open | withdrawn | the same | `withdraw` |
| open | done | a mail, issue or answer order: its letter filed, its question answered | the kit |
| picked | done | the same, once picked | the kit |
| stuck | done | the same, once stuck | the kit |
| held | done | a gap order whose gap left the vault, or an extra order of one gap (one unfinished order a gap) | the kit |
| picked | done | a merge order, checked | `checked` |

- **A question is resolved when it has its answer; a run request when it has its result; an order when it is done.**
- **An order held longer than `board.held_limit_hours`, and every stuck order, is listed for the owner.**
- **A denial whose notes run past `board.denial_note_words`** is accepted, with a warning. Any free text past
  `board.text_words` (300) is refused: put the detail in a letter and name it. The run log keeps its word count only.
- **A task is done when its last order is done, a goal when its last task is:** the kit works both out. A task with no
  orders keeps the state it was recorded with.

## The kit keeps the record from what it reads

For an order converted from the floor, the kit calls the status commands itself:

| The floor | The order's status |
| --- | --- |
| issued | open |
| unplaced (the install could not read it) | new |
| tests out, tests returned, code out | picked |
| tests with the inspector, code done | reported |
| done accepted | done |
| withdrawn | withdrawn (out of the task's roll-up) |

A letter owed a reply about an order is a question link; a waiting run request that names it, a run-request link. When
the letter leaves its mailbox, or the request the queue, the kit resolves the link and the order returns to its stage.
A kit write never waits on a vault edit; one the vault's repository does not take is kept and
tried again, and Health names it after `floor.stall_hours`.

## A ranked job list for every agent

`factory board jobs <agent>` lists the agent's orders in rank, worked out and never stored: in progress first, then
those it can take, by their score (`method/the-loop.md`; with `board.score = false`, linked orders
before free ones, by task priority within each), then held, reported, stuck, new; each with its status and what it
waits on by number, a ready order with its score in words. The inspector's list also holds every order reported to it.

## One way in

Every change is one command that sets named fields of one item, checks the values, writes atomically and commits that
change alone; so is reading.

| Command | What it does | Whose (`board.may`, by agent type) |
| --- | --- | --- |
| `jobs <agent>`, `show <id>`, `brief <wo>`, `unplanned [--phase <n>] [--closed]`, `before <name>` | read | anyone's |
| `add goal p<phase>-<words> "<title>"`, `rename <goal> <new name>` | a goal | the planner |
| `add task <goal> "<title>" [--component <space>] [--owner <stem>] [--rank <n>] [--chore]` | a task, numbered by the kit | the planner |
| `add requirement <task> --spec <id>`, or `<task or goal> "<sentence>"` `[--run-owner]` | the spec's, by its ID; or its own, `t212-r1` | the planner |
| `set <id> <field>=<value> ...` | named fields of a goal or task | the vault and the planner |
| `edit <id> "<line>" "<new line>"` | one body line of a goal or task (a `setup::` tick, `carried forward::`, prose, a requirement's sentence with its block ID kept); the log is the kit's | the vault and the planner |
| `priority <task> <n>` | a task's rank | the vault |
| `gap add <phase> <level> "<what is missing>" [--kind <kind>] [--holds <id>,...]`, `gap close <gap> --by <what filled it>` | a gap | the vault and the planner |
| `gap escalate <gap> --why "<why>"`, `--default`, `--choices` | the owner's gap | the vault |
| `add order <task> <what-it-does> [--after <wo>,...] [--covers <requirement>,...] [--risk <which>] [--text "<text>"]` | a work order, numbered by the kit | the planner |
| `add version <library>==<version> ... --why "<why>" [--space <space>]`; `withdraw <wo> --why "<why>"` | a change of version; given up | the planner; a trade for its room |
| `met <requirement> [--task <task>] --where "<where>"` | a requirement already true in the code: no order, `met::` under it | the planner |
| `withdraw <wo> --replaced-by <wo>` | an order stuck by denials, or never picked, replaced | the planner |
| `rule <wo> --answer <file>` | the ruling on a reported order, from its order-inspector's answer (`method/inspection.md`) | the inspector |
| `fault <wo> --requirement <id> --where --what` | a fault found later in confirmed work | whoever finds it |
| `checked <wo> <commit>` | a merge order's commit, checked | the inspector |
| `pick <wo>`, `idle <agent>`, and the forms `done`, `stuck`, `ask`, `run`, `wait` (`method/the-loop.md`) | an order's status | the order's agent: each type its own forms |
| `answer <question> "<answer>"` | a question put to the caller | the agent asked |
| `gap answer <gap> "<answer>"` | an escalation | the owner |
| `result <run> "<result>"` | a run request's result | the kit, from the console's verdict |
| `lists <phase>`, `list`, `merge`, `drop`, `agree`, `move`, `carry`, `check`, `points` | a phase's lists and check | see `method/closing-a-phase.md` |
| `sort` | an older factory's leavings (`method/planning.md`) | the planner |
| `add phase <n>`, `sign <phase> open` or `close`, `free <wo>` | a phase; a stuck order freed | the owner |

- A rank is a whole number, a state one of the states, a wait a task of
  the board or `setup:<id>`, a goal one of the board's.
- **An agent never runs an owner's command, by any route:** past the fence and the command's parent check, a process
  that clears its environment and leaves its parents, `ssh localhost` or `systemctl --user` is beyond any hook.

## The unplanned board

`factory board unplanned` lists every open gap: its level (`scope`, `goal`, `task`, or `order`: a task with no work
orders), its phase, its kind (`method/gap-hunt.md`'s, `other` when unsaid), what is missing, what it holds up, who
has it and since when, worked out: the owner from its escalation to his answer, the planner at order level, else the vault. **A kit check adds rows of its own, never stored,** each
the planner's: a requirement of a task with orders that no order covers, an order that covers no requirement, and a
requirement reported done that no order names a test for. A done task adds none.

- **A gap closes when the change that fills it lands,** `--by` naming it (a change order, a board part or a commit);
  `--closed` lists them with what closed each.
- **A goal opens when it is planned:** in a phase signed open, once the goals it comes after are accomplished and no
  open gap at goal or task level holds it (one naming it or a task of it; one naming nothing holds its phase). The kit
  works it out at each floor pass; a gap filed later never closes an open goal. A task an open task gap names stays
  planned.

## When the record cannot be read

Nothing moves: the floor pass stops, the notes stay as they were, and Health says which file. A write that died
half way is undone by the next write, under the lock, from a journal in the repository's `.git`; one whose commit
landed is kept. A reader never undoes anything.
