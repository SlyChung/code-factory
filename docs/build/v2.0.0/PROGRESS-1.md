# Progress of v2.0.0's part 1, names and versions

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-28 v2.0.0 part 1, K1: `main` at v21.11 (3ad03c71) merged into the v2 line, on `claude/v2-catch-up`, for `v2-dev`. Decided:
  one carrying rule (`vaultnotes.carried_ways`), v21.11's for a phase with no lists and V22.3's for one with them; `stays`
  set when the lists are approved. main's fixes for the starving list and the leftover CLAUDE_ARGS kept as they are.
- 2026-12-28 K1, the owner's chore raised to nobody: 3 of 5 new tests failing on the code before, then all passing. Decided: it
  goes to the planner's list, not to a trade by name, as the board names none.
- 2026-12-28 K1, `test_v21_1_front_door_cmd` in full runs: `fleetlib._CONFIG` is read once a process, so in a suite run as one
  process it kept another test's settings. Shown failing with a stale one in place; the test clears it now.
- 2026-12-28 K1, the first review: 8 findings, all real, each fixed (9 tests failing on the commit before). The monitor and the
  kit agree on where a task stays; the owner's newer line moves it; a phase closed without lists; `owner` is no repository;
  Health and a request already filed; a chore with a step of the owner's own; a run asked for twice; the list jobs' turn.
  The first full run (5817925e) found v21.8's `tmux list-panes` missing from the forms the simulated day's stand-in is
  compared on: added to both.
- 2026-12-28 K1, the second review: 5 findings; 4 fixed (4 tests failing on the commit before): a fault found beside an owner's
  chore, runs older than the code, a chore with two runs, and `factory check vault` on a task that stays. The fifth (a
  must-finish order ahead of every spec job) is v21.11's choice, kept as the owner said (OPEN, Q42).
- 2026-12-28 K1, the full run of 5817925e: 4 things left by the merge, each put right: the day's `list-panes`, the fence's count
  (3,158), the Work screen's sample, and the times of v21.8's and v21.11's test files. `test_v21_8_launch.py` takes about 415 s
  here, real starts in a real tmux, so `LONG` names it.
- 2026-12-28 K1, the third review: 6 findings, all real, each fixed (6 tests failing on the commit before): a line of another goal
  edited moved a task that stays; a goal moved into a phase with lists sent its tasks away; an order denied and replaced left its
  old run on offer; Health counts one request for one run, and none from before a denial (`board.runs_ended_well`, which the
  brief shares); the inspector's waiting run request is replaced once, as a trade's.
- 2026-12-28 K1, the fourth review: 8 findings, all real, all in two rules of the rounds before, so both were replaced by simpler
  ones (8 tests failing on the commit before). Approving the lists takes the older line off, in place of a mark each reader had
  to know (`stays` is again for what is built, and the changes to the monitor's Board and `factory check vault` are gone). Health says
  that a run comes as a run request, true at any time, in place of counting requests. A run request keeps its task.
- 2026-12-28 K1, the fifth review: 5 findings, all real, each fixed (5 tests failing on the commit before): a chore held on its
  request with no order is `heldtasks`' to settle; a run request from before this release names its task in its file's name; a
  run ended when its verdict says, not when the kit read it; a goal moved into a closed phase gives on what its lines carry; and
  a move that would bring a task back is refused, with what to do first. A second full run found two tests of this work's own at
  fault (an order number spelled out, a chore's new field), put right.
- 2026-12-28 The owner's whole package replaces part 1's: only K1 changed, to what was built, and a line in K4. Notes moved here.
- 2026-12-28 K1, the sixth review: 2 findings, both real, each fixed (2 tests failing on the commit before): a goal moved and signed
  off in one command; and a run that passed, asked for from a letter, is named in the planner's job. `LONG`'s limit goes from 15 to
  16 files, for v21.8's.
- 2026-12-28 K1, the seventh review: 3 findings; 2 fixed (2 tests failing on the commit before): the monitor's Board shows a built
  task where it stays; an owner's chore was done while a step of his own was left (see the next). The third, a run request written into the queue by
  hand, is a limit (CHANGELOG): requests are filed by their form.
- 2026-12-28 K1, the eighth review: 4 findings, all real (3 tests failing on the commit before). Three came of the seventh's fix,
  an owner's chore reopened for a step of his own; it is gone, and such a step is refused on a chore an agent has an order of: it
  is a chore of its own. The fourth: a run recorded met is not asked for again at the check.
- 2026-12-28 K1, the ninth review: 4 findings, all real, on the same kind of chore (3 tests failing on the commit before). One check,
  `board.no_step_of_his`, now stands in the four commands that could leave a step of the owner's on a chore given out; and
  the planner's list counts what a chore's orders cover, a vault's chore never on it.
- 2026-12-28 K1, the tenth review: 4 findings, all real, each fixed (3 tests failing on the commit before): what an order says it covers
  makes no step of the owner's an agent's, until it is done; `set component=owner` is checked too; a run request goes along with a
  chore merged into another.
- 2026-12-28 K1, the eleventh review: 2 findings, both real, each fixed (2 tests failing on the commit before): a denial of a task
  merged away hid the runs of the one it went to; and tests done alone counted a step as built.
- 2026-12-28 K1, the twelfth review: 1 finding, real, fixed (1 test failing on the commit before): a denial after a merge puts a run
  brought along aside too.
- 2026-12-28 K1, the thirteenth review: 1 finding, real, fixed (1 test failing on the commit before): an owner's chore with two runs
  of his was done after the first; it is open until each is covered or met.
- 2026-12-28 K1, the fourteenth review: 1 finding, real, fixed (1 test failing on the commit before): the fix before it reopened a
  chore of his finished before this release.
- 2026-12-28 K1, the fifteenth review: 5 findings, all of the fix before it (what a chore owes was written down, and four commands did
  not write it). Taken back for one rule read live: a chore not recorded done owes each run of his that no order covers; one recorded
  done stays done, and a run added to it is refused.
- 2026-12-28 K1, the sixteenth review: 2 findings, both real, fixed (2 tests failing on the commit before): a done chore with no order
  took another run; and a step of his there before stopped every other edit of the chore.
- 2026-12-28 K1, the seventeenth review: 1 finding, real, fixed (1 test failing on the commit before): a step of his recorded met could
  not be put right; now it can, and the chore is open until he records it.
- 2026-12-28 K1, the eighteenth review: 2 findings, both real, fixed (2 tests failing on the commit before): an order that covered a
  step of his hid it once it was put back to not met; and Efficiency took a chore open again for another run as a refused report.
- 2026-12-28 K1, the nineteenth review: 2 findings, both real, fixed (2 tests failing on the commit before): what is still the owner's
  to do himself on a chore is worked out in one place (floor.steps_of_his), read by the planner's list and by every refusal.
- 2026-12-28 K1, the twentieth review: 4 findings, all real, and like the ten before them all about an owner's chore changed after its
  order was out. The marks and counts of rounds 13 to 19 are taken out for one rule (`board.stands`, OPEN Q42): what it asks for stands
  once an order is out or it is done, and an order covers every run of his left (`covers_his_runs`). `owed`, Efficiency and `_built`
  are V22.3's again.
- 2026-12-28 K1, the twenty-first review: 2 findings, both real, fixed (1 test failing on the commit before): the rule holds while the
  inspector has the chore's check, too; and its refusal no longer names `withdraw`, which always leaves an order in its place.
