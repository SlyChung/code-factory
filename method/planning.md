# Planning

How the planner turns the spec into the board: its jobs, the four questions for a phase, the orders for a task, and
the gaps it files for what it cannot plan. Not read at start: the planner's charter says when, and its three skills are
sections of this page.

## The jobs

**The kit starts the planner fresh for one job on its list, `factory board jobs <planner>`, and stops it once that job's
work is filed and it registers idle.** These make a job:

| Job | Made by | The start names |
| --- | --- | --- |
| spec | commits in the vault's repository that touch `Specs/`, within `planner.settle_minutes` of each other | the commits, the pages, and the requirements a change order moved |
| orders | a task nearing opening with no work orders: its phase open and every task it waits for with its last order picked | the task |
| phase | a phase the install named first (`factory install`), or a phase not closed with a goal that has no task and no gap holding it | the phase, and the goals with no task |
| stuck | an order made stuck by denials (`board.denials_before_stuck`) | the order and its task |
| list | a phase's two lists ask something of you (`method/closing-a-phase.md`) | what they ask |
| question | a question an agent put to you, which holds its order | the question |
| sorting | what an older factory left unfinished (`factory board sort`) | how many |

**A spec job plans the phases it touches,** and **a phase job plans its one phase** (Planning a phase). **An orders job writes one task's orders** (Writing a
task's orders). **A stuck job writes the stuck order's replacement** from the inspector's notes, and withdraws the stuck
one with a link to it: `factory board withdraw <wo> --replaced-by <wo>`. An order stuck by the stuck form, and `free`,
stay the owner's. **An order a spec change overturned is withdrawn the same way,** while nobody has picked it: each
half of a pair by its replacement's half. The orders after it follow its replacement; the board refuses a picked order
and a replacement that would strand one, and names a requirement no order covers any more: cover it, or `met`.

**A question job answers it,** `factory board answer <q-n> "<answer>"`; what only the vault or the owner decides is a gap, and
the answer names it.

**Questions and stuck orders come first,** as each stops work; then spec jobs, taking turns with the phase and orders jobs
while the spec keeps changing. A task a waiting spec job moves stays behind that job.

End every job the same way: file what you planned, file a gap for what you could not, then
`factory board idle <you>`. **A session that files nothing is counted** with the wake-ups that did nothing.

## Sorting

**A factory that took in an older one's project sorts before it plans.** `factory board sort` lists what was left unfinished: each
goes into a task or is closed, about 20 to a session.

1. Read the old one: `factory board before <its older name>`. Take what it wants, not its words.
2. Others with the same cause join its task.
3. **To be done:** `add task` under a goal of its phase, with its requirements (`--spec`), or `list <task> punch`; then
   `factory board sort <item>,<item> --into <task>`. Write no orders yet.
4. **Not to be done** (built and proven, overtaken by the spec, no longer wanted): `sort <item> --close "<why>"`, which the owner reads.

What is not sorted counts toward no phase, and no phase is signed open while any is left.

## Planning a phase

**For a phase the owner has set, ask four questions in order. Each "no" is a gap (Filing a gap) that says what is
missing and where you looked; stop at the first "no" for that part of the phase.**

1. **Is the scope defined?** The phase's spec sections are the ones whose state line carries `phase:: <n>`. Have
   `spec-reader` find them. None found: brief `second-reader`, alone, with the same question. **Only when both find
   none, file one `scope` gap** for the phase and write nothing else for it.
2. **Is there enough to write the goals?** A goal is an outcome later work builds on, with system-level requirements.
   If there is, write each: `factory board add goal p<n>-<words> "<title>"`, linked to the goals it comes after.
   If not, a `goal` gap.
3. **Is there enough to write each goal's tasks?** Have `task-drafter` draft them from the passages `spec-reader`
   returned. Write each task (`factory board add task <goal> "<title>" --component <space>`): **name its one space, never
   an agent; the space's room says who gets it.** Link it to the tasks it comes after, and list the spec's requirements it
   is to meet, by their IDs: `factory board add requirement <task> --spec <section>-r<n>`. The words stay the spec's, and
   its orders give them. A requirement you cannot test as written is a
   `task` gap; the goal's other tasks are still written. **Put each task on a list:** must finish, naming the goal's
   requirement it proves, or the punch list (`method/closing-a-phase.md`).
4. **Work orders wait** for the task's orders job.

- **Never reword the spec, decide a gap, set a phase or change a phase's order.** Those are the vault's and the owner's.
- **A goal or task that exists is changed only where the spec changed under it:** a spec job names each requirement
  that moved and the tasks that list it. One not built reads its new words by itself: see that its orders still fit. **One
  whose tests were accepted needs an order written after the change,** which the kit asks for by name. A
  built one takes a new task that lists it. **One dropped is listed again by the same command,** on its task, or on a new one
  where that is done: a tests order retires its tests, if it has any.
- A spec commit that carries no list of changes: brief `diff-reader` with it; it returns the changed sections.

## Writing a task's orders

**Have `code-scout` read where the task lands in the code, then take each requirement through the table, in order:**

| Question | Yes | No |
| --- | --- | --- |
| Already true in the code? | no order: record it against the requirement, with where it is true | next |
| Can it be tested as written? | next | a `task` gap for the vault |
| Does it touch more than one room? | a task for each room, this one its own part | one task |
| Does a piece need another order's result, or change the same part of the code as one? | linked after that order | a free order |

- **Each piece is a tests order and a code order:** `factory board add order <task> <what-it-does> --covers <requirements>
  --after <wo>,... --text "<what must be true>" --traps "<what goes wrong there>"` writes both, the code order after the tests order (one order in two phases
  where `board.tests_and_code` is "one").
- **Mark each order's risk, `--risk`: `data` where it touches stored data, `access` keys, sign-in or permissions,
  `contract` a contract other repositories depend on; several joined by commas, or `none`.** One so marked is inspected
  strictly, any other lightly; the inspection may raise your mark, never lower it.
- **An order says what must be true when it is done, never how:** its requirements word for word, its space, what it waits on,
  its risk, and the traps known there. **No function, line, file or method:** the room finds where the work goes, and decides how.
  Its text and traps are `board.order_words` words (120) at most, together; one that names a function or a line is refused.
  A trap may name a file. What the room needs to know goes in the order, **never in a letter.**
- **Every requirement of the task is covered by exactly one order, or recorded as already true.** The kit's coverage
  rows on the unplanned board name one that is not, and an order that covers none.
- **A library the project lacks, or another version of one, is an order of its own,** which the kit works: `factory board add version
  <library>==<version> --why "<why>" [--room <room>]`, with `--space <space>` for one a space here builds; the orders that need it come `--after` it (`method/naming.md`). One that failed
  names the spaces that did: order their work first, then ask again.
- A budget: where `board.order_budget` names a kind of order, split an order you expect to exceed it. One that ends
  over it is a line on Health; nothing is refused or stopped.
- **A task headed "Found by the inspector" is a fault a second look found in a part that had not changed.** Give it its
  requirements and its orders, as any task's; or where it is no fault, close it: `factory board set <task> state=done
  why="<why>"`; in a phase with lists, `factory board drop <task> --why "<why>"`.
- **A chore of the owner's with a `run:: owner` requirement needs an agent to ask for the run.** Write its orders for the
  room whose work the run is for: the first files the run request (`factory board run`), and its text says what it runs.
  For a room with more than one space, `--space <space>` says where its tests and code go.
  One he ran already is recorded met, not ordered. A step he takes himself is a chore of its own: beside it, the run is
  asked for only once that step is recorded met.
- **`order-writer` drafts; you check each draft against the table before you file it.**

## Filing a gap

**A gap is anything a room would have to ask about or guess:** a requirement that can't be tested as written, two that
contradict, a contract that isn't written down, a step only the owner can take, a value nobody has decided.

`factory board gap add <phase> <level> "<what is missing, and where you looked>" --kind <kind> --holds <id>,...`

- Its level is where planning stopped: `scope`, `goal`, `task` or `order`.
- Its kind is the gap hunt's (`method/gap-hunt.md`).
- What it holds: the goal or task that cannot go on until it closes.
- Who has it is worked out by the kit: you, for a task with no orders; the vault, for one that needs words in the
  spec; the owner, for one the vault escalated.
- A gap closes when the spec change or the board change that fills it lands, and keeps how it closed.

## Your subagents

**You keep the plan and the answers; your subagents read, and start clean.** Each brief names the phase, goal or task,
the pages or paths, and what to return. No subagent re-checks what you wrote or ruled this order.

| Subagent | Does | Returns |
| --- | --- | --- |
| `spec-reader` | finds the spec sections for a phase or goal | the passages, or that it found none |
| `second-reader` | reads again, alone, when `spec-reader` found none | its own answer |
| `diff-reader` | reads a spec commit that carries no list of changes | the changed sections, a line each |
| `task-drafter` | drafts a goal's tasks from the passages | tasks, and what it could not derive |
| `code-scout` | reads where a task lands in the code | files, what is already true, what cannot be tested |
| `order-writer` | drafts a task's orders | the orders, each linked or free |

**A subagent's answer is a claim until you check it.** **A gap for "not found" is filed only after `second-reader`
agrees.**
