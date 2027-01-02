---
name: write-a-tasks-orders
description: The table each requirement goes through, and how an order is filed. Use for an orders job or a stuck job.
---

<!-- Rendered from method/planning.md by bin/kitskills.py: edit the page, never this file. -->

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
