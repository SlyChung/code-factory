# Closing a phase

How a phase ends: its work on two lists, goal work first, a limit on what is left over, one check of the whole, and what
is left rolled into the next phase. Not read at start: a charter, a job or an order says when.

**A phase has lists once the owner has approved them.** Until then every task of it counts as must-finish and nothing on
this page applies.

## The two lists

| List | Holds |
| --- | --- |
| must finish | a task without which a goal's requirement cannot be proven: it names which |
| punch list | everything else |

- **Whatever a must-finish task waits on must finish too.** The kit works it out; nobody lists it.
- **A task added after the phase opened goes on the punch list,** unless a goal's requirement needs it, or it does one of
  four things: loses data, records something false, stops for good, security hole.
- **The owner signs the lists when they open the phase.** After that only the owner takes a task off must-finish.
- `factory board lists <phase>` shows both lists, the limit, and what stands between the phase and its close.

**Goal work goes first.** A trade with a must-finish order ready is named that, and its pick of a punch-list one is
refused. The inspector takes must-finish reports first; a punch-list report that has waited past
`board.verdict_wait_minutes` goes with them. Extra places open only for work that must finish, and punch-list work stops
at the week's pace line. An order under way is never stopped to make room.

## Keeping the lists: the planner

**As you plan a phase, put every task on a list:** `factory board list <task> must --for <goal requirement>,...`, or
`factory board list <task> punch`. The owner cannot sign the phase open with a task on neither. A goal's
requirement that no must-finish task names is a row on the unplanned board, and the phase does not close with one. A task you add later: `factory board add task ... --for <goal
requirement>,...` or `--because "<one of the four>"`, else it is on the punch list.

**A list job names what it asks:**

| It asks | Do |
| --- | --- |
| put each task on a list | the owner wants lists for a phase already open: list every task not done, from the goals' requirements; one done already is named only for a requirement it proves |
| a requirement with no must-finish task | name the task that proves it, a done one too, or write one |
| the phase is held by its punch list | bring it within the limit: merge, drop or move what the phase does not need, and write the orders of what stays |
| a task carried twice and set aside | write the orders that end it, or drop it |
| name the goal that receives | `factory board carry <phase> --to <goal of a later phase>`; `carry <task> --to` for one that goes elsewhere |

**A task leaves the punch list four ways:** done, or

- **merged,** one cause with another task: `factory board merge <task> --into <task> --why "<why>"`. The other carries
  both tasks' requirements; write orders for what it gained: it is not done until they are.
- **dropped:** `factory board drop <task> --why "<why>"`. One that holds a requirement of the spec waits for the vault.
- **moved,** where a later phase's task covers it already: `factory board move <task> --to <that task> --why "<why>"`.

Each is refused while an order of the task is picked or reported. **The owner reads every drop and move before the phase
closes:** write the reason for someone who does not know the code.

**A punch-list order denied past the setting ends and is not replaced.** Its task is set aside, and is yours again when
the list alone holds the phase.

## What the vault is asked

- **May a task be dropped?** It holds a requirement, so the spec would say something nobody builds. Agree with `factory
  board agree <task>`, and take the requirement out of the spec by a change order; or answer the question with why it
  stays.
- **Is this requirement right?** An order for it was denied again after its replacements. Read the requirement, not the
  code: answer with what it means, change it by a change order, or escalate as for any gap.

## When the list alone holds the phase

The goals are met and the punch list is over `board.punch_limit`. Punch-list work then counts as goal work does, places
and all, until the list is within the limit. If it has not shrunk in `board.punch_stall_hours` of work, the owner is
told once.

## The phase check: the inspector

**One order, `kind: phase`, written by the kit when every must-finish task is confirmed and the list is within its
limit.** While it runs no punch-list order of the phase is picked, so the code holds still. It checks what no single
inspection could: **do not inspect a finished order again, or read all the code.**

1. **Pick it and run `factory board brief <wo>`.** The kit has written the goals and the security areas, an item each.
2. **Name the joins:** each place where one part of the phase hands something to another. `factory board check plan <wo>
   --join "<part> -> <part>: <what is handed over>" ...`, or `--no-joins "<why>"`.
3. **Start one `phase-checker` for each item the brief offers now,** as many at once as it says, on the model it names,
   each briefed with the order's number and the item. Goals and security go first, then the joins.
4. **Record each answer as it comes:** `factory board check record <wo> <item> --answer <file>`. The kit checks its form
   and files its findings. You read no code and add nothing.
5. **When the brief offers nothing more, `factory board check end <wo>`.**

**Each finding is one of three:**

| Finding | Is | Becomes |
| --- | --- | --- |
| blocks | a goal's requirement does not hold, or one of the four exceptions | a must-finish task |
| punch | a real fault the phase can close with | a punch-list task |
| dropped | not worth the work | a line in the check, with why |

**A finding never quotes a secret or a personal value:** it says where it is and what kind it is.

**It has a budget,** `board.phase_check_points` of the week. At the limit no further item starts: record what is under
way and end it. What was not covered is listed for the owner, who may add points; it then goes on, once it may start
again, as a new order from there. A report that comes in meanwhile is ruled on beside the check, through its own
order-inspector (method/inspection.md). A session that dies is picked up from what is recorded: run the brief again.

**It runs once.** Afterwards the fixes are inspected as any order is, and nothing else is checked again.

## The close

**Only the owner closes a phase:** `factory board sign <phase> close`. It is refused, saying what is left, until every
must-finish task is confirmed, the check has ended with nothing blocking, the list is within its limit, and a goal of a
later phase is named to receive each task left. An order under way goes on with the task it is carried with. It then shows what is carried, dropped, moved, merged and not covered,
and `--confirm` signs it. The close makes the project's next version, and the kit tags every repository with it
(`method/naming.md`).

**What is carried is its new goal's everywhere,** and counts toward the next phase's limit. **A task carried twice is
done or dropped before the next close.**
