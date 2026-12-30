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
- 2026-12-29 v2.0.0 part 1, K2 and K3, on `claude/v2-names`, on top of K1. Shared files changed: `bin/board.py`, `bin/floor.py`,
  `bin/theloop.py`, `hooks/factory_config.py`, the fence and the method pages. `hooks/names.py` builds and reads every name;
  `method/naming.md` says them; the kit's own tests and samples use the new shapes throughout. Choices: OPEN, Q42.
- 2026-12-29 K2, the tests the brief asks for (`test_v2_0_0_names_board.py`, `test_v2_0_0_names.py` twice), and what they found on
  the way: a goal of 200 tasks took 17 s to rename (git asked once for each path that goes), 0.5 s now; housekeeping stopped on
  a phase with a letter; three lists sorted phases as text; orders, tasks and gaps sorted as text in nine places.
- 2026-12-29 K2 and K3, the first review: 11 findings, all real, each fixed (`test_v2_0_0_names_read.py`, failing on the
  code before, and one of the monitor's): a decision names its gap short; a command's free text was rewritten; a phase with a zero before it;
  a letter that names a requirement, or a goal by its former name; a run filed from an order of no task; a conformance note
  written before its task was given away; `factory floor move` and `factory order` by number; a stem that reads as a number;
  the Roadmap's PHASE i OF n with a letter; a renamed goal's requirements counted twice.
- 2026-12-29 K2 and K3, the second review: 8 findings, all real, each fixed (7 tests failing on the code before): the kit's own check
  orders take their numbers where every order does, and a number taken under other words is refused; `rename` stops at a page
  not committed yet; a run request is found by its number, a list's names bare or linked; an order's floor copy from before a
  task was given away does not hand it back; a task with orders not finished goes to a trade only; its time and its requests are
  under the name it has now; the monitor reads whose a task is from its name.
- 2026-12-29 K2 and K3, the third review: 7 findings, all real, each fixed (9 tests failing on the code before, 1 for speed): a
  specification's row in a conformance note stopped the efficiency figures; the run queue and the mail list looked at the board
  once a request or letter, now once in all; a task said by its number alone made half a name; the server's `goal`, `plan` and
  `questions` take a goal's former name; a note of a task given away is that task's; an order held on a run reads by its number.
  Decided: no goal's name begins another's, since a letter runs the goal's name into its subject (OPEN Q42).
- 2026-12-29 K2 and K3, the fourth review: 5 findings, all real, each fixed (5 tests failing on the code before): `set <goal> phase=`
  passes the begins-alike check too, under the lock; the millwright's held request is asked about to its letter whatever order it is
  of; the server's `order_cost` takes `wo27`; a rename never writes over a page that is there already, it is refused; the efficiency
  figures' notes no longer cost the square of the board (each task's requirements are kept by task).
- 2026-12-29 K2 and K3, the fifth review: 5 findings, all real, each fixed (6 tests failing on the code before): a goal's own
  conformance note stopped `factory check vault`; `carry` of a task whose phase is not added yet; `factory run` finds a request by
  its task or its order in either form; a new name written into a spec's page is no change of the spec (the commit says `Renamed:`);
  the efficiency figures read whose a task is from its name.
- 2026-12-29 K2 and K3, the sixth review: 4 findings, all real, each fixed (5 tests failing on the code before): a task's hours read
  each name of the log once, not once a task; `factory run <part>` takes any part of an ID again, a name the board has first;
  the fence's advice for a work package gives the command as it is now; the Board reads the note under a task's present name last.
- 2026-12-29 K2 and K3, the seventh review: 3 findings, all real, each fixed (3 tests failing on the code before): a rename is refused
  over a page that names the old one too; a task changed with a goal's phase is written though it does not name the goal; a letter to
  the owner under an order's name of before is refused, as any other is. The fence's own count is 3,172.
- 2026-12-29 K2 and K3, the eighth review: 2 findings, both real, each fixed (2 tests failing on the code before): two goals that begin
  alike filed at one moment; a list given as a task's owner. A full run of the tree before them passed.
- 2026-12-29 K2 and K3, the ninth review: 6 findings, all real, each fixed (6 tests failing on the code before): changes queued for a
  task keep their order under either name; a task is not given away while an order of it is before the inspector; an order's cost
  is the agent's that picked it; a list's names are each read by themselves; the vault's and the owner's own work is named for no
  other; the component charter and the board page say a requirement's ID as it is.
- 2026-12-29 K2 and K3, the tenth review: 6 findings, all real, each fixed (7 tests failing on the code before): a subject's `T1` is no
  task; a requirement in a list follows its goal's name; an overturned decision opens a task named by the label it had; a trade's
  task is in a repository it keeps; a phase check's finding in a repository two keep goes to one of them; the owner's mailbox and
  a chat's are refused where they are set when no letter or task could carry the name.
- 2026-12-29 K2 and K3, the eleventh review: 2 findings, both real, each fixed (2 tests failing on the code before): a renamed goal's
  emptied folder goes with its last file, or the vault's check found a folder git does not show; a subject's `WO7` is an order again.
- 2026-12-29 K2 and K3, the twelfth review: 3 findings, all real, each fixed (3 tests failing on the code before): a repository's task is
  named for one that keeps it, never for the inspector or the planner; only a task has an owner; a closed phase takes no goal, but
  from the owner. A goal moved into an open phase stays there, as the brief says of every goal once its phase is signed open.
- 2026-12-29 K2 and K3, the thirteenth review: 2 findings of one cause, fixed in one place (1 test failing on the code before): an
  owner's mailbox that is no stem, `ci-runner`, is refused in the settings, with the stem it could be; no letter or task carries it.
- 2026-12-29 K2 and K3, the fourteenth review: 2 findings, both real, each fixed (2 tests failing on the code before): the lists of
  tasks and orders still sorted as text go by number (the planner's, the board's, the design tools'); an order's name takes five
  words, as its page says, where its work is a tests order and a code order too. A full run of the tree the thirteenth read passed.
- 2026-12-29 K2 and K3, the fifteenth review: 2 findings, both real, each fixed (2 tests failing on the code before): a letter or a
  request whose name carries a number is about that, never the goal its words begin with; a task that is over stays its agent's.
- 2026-12-29 K2 and K3, the sixteenth review: 4 findings, all real, each fixed (4 checks failing on the code before): a five-word
  order's tests order is filed; `init` offers and takes only a mailbox the settings take, and `new` refuses an agent named like
  `r1` before it makes anything; a finished letter named for a task is not held open by a goal in its words.
- 2026-12-29 K2 and K3, the seventeenth review: 2 findings, both real, each fixed (2 tests failing on the code before): a phase check's
  finding goes to an agent that keeps its repository now; only the kit's own rename commit is no change of a spec.
- 2026-12-29 K2 and K3, the eighteenth review: 1 finding, real, fixed (1 test failing on the code before): `factory order new` gives a
  task's order to its own agent only, as `factory board add order` does. A full run of the sixteenth's commit passed.
- 2026-12-29 K2 and K3, the nineteenth review: clear. The test of the eighteenth's fix, which could not run as committed, is mended, and
  shown failing on the code before.
- 2026-12-29 K4 and K5 built (before the reviews): a task lists the spec's requirements by their IDs, `bin/specreqs.py` reads their words and
  the old tags, `bin/testtags.py` the tests' tags at a commit; the confirm is refused where a frozen test changed that may not.
  `test_v2_0_0_spec_tests.py`: 27 tests, all 27 failing on the code before; the monitor's 2, likewise. Signed rules of v19.7 that these replace are
  named in `tests/test_v19_7_step2.py` with the words that say them now. Choices: OPEN Q42.
- 2026-12-29 K4 and K5, the first review: 18 findings, all real, each fixed (17 tests failing on the code before): the record of a
  dropped requirement; the words kept are those the tests were reported on; a case through another class, a file in another coding and the
  first order of a repository are read; what another order not ruled on did is that order's; lines under a requirement go with it; an order
  says which frozen tests it may change; a merge keeps `removed::` and takes no old tag's name; a section's ID never reads as a goal's.
- 2026-12-29 K4 and K5, the second review: 12 findings, all real, each fixed (11 tests failing on the code before, one of them for two): two
  classes sharing a base, a tag by a name, a file too deep to walk or that cannot be read; an order reported at an accepted commit; one built
  here and dropped since is owed an order; a code order keeps the words its tests were accepted on; what was said met follows its words, a
  merge and a move between pages; no requirement leaves a task while any order is judged by it.
- 2026-12-29 K4 and K5, the third review: 13 findings, all real, each fixed (12 tests failing on the code before): a tag more that could keep a
  frozen test from running, a condition put around one, a test in a handler; new words only tested are not proven; the check of one said met
  accepts no tests; an order that names none is held to what it was judged by; a change order gives no old tag's name; a merge brings nothing
  retired; one closed with its goal goes on a new task. A faulty frozen test changes with the spec's words or by the owner (OPEN Q42).
- 2026-12-29 K4 and K5, the fourth review: 10 findings, all real, each fixed (10 tests failing on the code before); the full run on the third
  review's commit had passed. An order settles only what was owed before it was written; only an order for tests retires a dropped
  requirement's; one dropped before it had tests is only said so; nothing waits on the owner's run of one retired; of two tests of one name
  the last counts; a tag worked out as it runs is no tag; a statement that stops a file's tests changes the frozen ones in it; an old tag
  gives way to what it proves.
- 2026-12-29 K4 and K5, the fifth review: 9 findings, all real, each fixed (9 tests failing on the code before): a dropped requirement with no
  test settles at once; one changed since its check is not built by it; a mark by a name, or one under a condition, is part of the frozen
  test, and one made for another test is not; no new requirement takes a dropped one's ID; one retired neither fails nor waits on a screen.
- 2026-12-29 K4 and K5, the sixth review: 7 findings, all real, each fixed (8 tests failing on the code before): a new requirement's name is
  the same in the page as in the answer; one dropped with no test asks for no order, on any list; a merge says so on the task that takes it; a
  mark put on by a call changes a frozen test; an old tag alone lets its dropped requirement be retired, and holds its name; the owner is
  asked for nothing the spec dropped.
- 2026-12-29 K4 and K5, the seventh review: 5 findings, all real, each fixed (4 tests failing on the code before): whether a dropped
  requirement has tests left is read from what was accepted and retired in each repository, for every task and merge; an order reported at a
  commit the repository does not hold is not accepted; a constructor in a test class, or an inherited test's name given away, changes its
  frozen tests.
- 2026-12-29 K4 and K5, the eighth review: 5 findings, all real, each fixed (6 tests failing on the code before). Four were one rule, now read
  one way: an order keeps the requirements whose tests it retired (`retired`), apart from the words tests were accepted on (`says`), and a
  dropped one owes a retirement while the newest of the two in the task's repository is an acceptance. The task's line says which it is
  (`removed:: ... it had no test to retire`), so the screens and the record say the same. A check order keeps the words it was judged on.
- 2026-12-29 K4 and K5, the ninth review: 7 findings, all real, each fixed (5 tests failing on the code before). The eighth's commit held two test
  files a bad split had broken, so their tests did not run there; they are whole again, and a commit now waits for the files it changes to pass.
  A dropped requirement reads removed once every repository that held its tests retired them; a drop taken back is owed again; an order
  whose repository the kit cannot tell is not accepted; no row and no run is asked for a dropped one; three pages still named `replaces:`
  alone.
- 2026-12-29 K4 and K5, the tenth review: 6 findings, all real, each fixed (3 tests failing on the code before, 1 more for a rule kept). An order
  that stands on another's commit is not accepted while that one changed a frozen test it may not change; the screens and the check read
  what is retired from the board's record, one rule; a requirement whose words change between its tests and its code is owed again; a
  task's component is a crew's repository, `vault` or `owner`, or `add task` refuses it, as the frozen tests are read there.
- 2026-12-29 K4 and K5, the eleventh review: 5 findings, all real, each fixed (6 tests failing on the code before): a change to a frozen test
  is the order's that made it, whoever stands on it, and judged as its own would be; a task owes changed words after any kind of order; the
  vault's check survives a record it cannot read; a task that retires tests after it was built is marked built again.
- 2026-12-29 K4 and K5, the twelfth review: 4 findings, all real, each fixed (7 tests failing on the code before), all about work that stands
  on another order's denied commit: an order mends its own new test after one on top was confirmed, and so does its replacement; a denied
  change is its order's to answer for however that order ended, judged by what it was asked there and then; a repository's first tests, never
  taken, are frozen for nobody.
- 2026-12-29 K4 and K5, the thirteenth review: 4 findings, all real and all in the twelfth's fix, replaced by one rule (4 tests failing on the
  code before): a test is an order's to mend while no inspector confirmed an order for its requirement with it there; a moved test is the same.
- 2026-12-29 K4 and K5, the fourteenth review: 2 findings, both real and fixed (2 tests failing on the code before): a replacement that was
  denied too mends its test, however many were confirmed between; the owner's own ruling keeps the commit it is on, as an answer's does.
- 2026-12-29 K4 and K5, the fifteenth review: 3 findings, all real, and like the 13 before them about who wrote a test nobody took yet. That
  reading is gone (some 100 lines), for one rule: a test is frozen once an inspector confirmed an order for its requirement with it there, or
  if it is older than the repository's first order; what an open order may change, one on top of it is not refused for (3 tests failing on the
  code before).
- 2026-12-29 K4 and K5, the sixteenth review: 5 findings, all real and fixed (5 tests failing on the code before): an open order's rewrite
  is let be whatever else of its task was confirmed, a withdrawn one's is not; a letter's order is no work in a repository; a frozen test
  the owner renamed is frozen once a merge with it was checked; a done task is not "broken" by the row of a newer one still in work.
- 2026-12-29 K4 and K5, the seventeenth review: 5 findings, all real and fixed (5 tests failing on the code before): a merge only checked
  takes no test, wrong or denied (decided: the owner's own change of a frozen test is taken by his own confirm of the next order on it); a
  goal's card draws again and says what a task in work waits for; a requirement the spec changed since is counted as proven on no screen.
- 2026-12-29 K4 and K5, the eighteenth review: 3 findings, all real and fixed (3 tests failing on the code before): a phase's check is no work
  in a repository; the owner's confirm of one order takes no test another order at work still owes; `met` refuses a requirement the spec drops.
- 2026-12-29 K4 and K5, the nineteenth review: 3 findings, all real and fixed (2 tests failing on the code before; the third is a page): an
  order of a task that names no repository counts among a repository's; `met` reads the spec for a dropped requirement, not the task's line;
  method/planning.md says how a dropped one is listed again on a task not done.
- 2026-12-29 K4 and K5, the twentieth review: 2 findings, both real and fixed (3 tests failing on the code before): an owner's chore counts
  its own pick; an accepted test on a branch that was rebased or squashed since.
- 2026-12-29 K4 and K5, the twenty-first review: 5 findings, all real, 4 of them in the twentieth's reading of rewritten branches, which is gone
  for one refusal (1 test failing on the code before): a code order stands on the commit its tests were accepted at. Decided, in OPEN Q42.
- 2026-12-29 K4 and K5, the twenty-second review: 3 findings, all real and fixed (3 tests failing on the code before): accepted tests the
  repository lost refuse the code; a second look can deny what the kit itself refuses, wherever it is; `show` reads a task given away by its
  note under the name it has now.
- 2026-12-29 K4 and K5, the twenty-third review: 2 findings, both real and fixed (2 tests failing on the code before): git's colours hide no
  tagged test, and a list git cannot give refuses the confirm; an owner's chore that owes a dropped requirement's tests is the planner's job.
  The full run showed the simulated day's invented tests commits refused: each is a real one now.
- 2026-12-29 K4 and K5, the twenty-fourth review: 3 findings, all real and fixed (3 tests failing on the code before): an owner's chore that
  owes a retiring waits for his own step first; an order of a task that names no repository keeps the one it was read in; what a task that
  left its list did not build is kept by task and requirement.
- 2026-12-29 K4 and K5, the twenty-fifth review: 4 findings, all real and fixed (5 tests failing on the code before): a file of any name that
  holds a tag holds tests; a code order keeps the repository its tests order was read in; a task in work shows no other's result; a
  requirement built again after a merge counts for the task that built it.
- 2026-12-29 K4 and K5, the twenty-sixth review: 3 findings, all real and fixed (3 tests failing on the code before): a frozen test moved to a
  file not named as a test file is refused, since pytest does not look there; a file of another name holds tests only while a test in
  it is tagged, not when it calls something `req`; a task given away keeps the result under its old name.
- 2026-12-29 K4 and K5, the twenty-seventh review: 3 findings, all real and fixed (3 tests failing on the code before): a frozen test moves
  only to a file named as a test file is or as the one it was in; a tagged file of another name that cannot be read is named; the
  dashboard counts a requirement the spec dropped as finished as the kit does.
- 2026-12-29 K4 and K5, the twenty-eighth review: 2 findings, both real and fixed (2 tests failing on the code before): the tagged tests of a
  class that only another file's class runs are read, under its own name; `replaces` drops the `^` the kit prints an ID with. The full
  run on the commit before: 0 failed, 5 usual skips.
- 2026-12-29 K4 and K5, the twenty-ninth review: 2 findings, both real and fixed (2 tests failing on the code before): a test or a class
  given again under a condition counts as a change of the frozen test it takes the place of. Decided and in OPEN: the kit reads a
  test's text, and what only a run shows is the inspector's.
- 2026-12-29 K4 and K5, the thirtieth review: 3 findings, all real and fixed (3 tests failing on the code before), all in how a class given
  twice is read: only one that holds tests counts, inside a block too, and a class inside a test is not the file's.
- 2026-12-29 K4 and K5, the thirty-first review: 3 findings, all real and fixed (3 tests failing on the code before): a class given twice
  changes its own tests and those that take from it, no other's; a fixture is no test, whatever its name.
- 2026-12-29 K4 and K5, the thirty-second review: 1 finding, real and fixed (1 test failing on the code before): a fixture that takes a
  frozen test's name counts as a change of it.
- 2026-12-29 K4 and K5, the thirty-third review: 2 findings, both real and fixed by one rule (1 test failing on the code before): each class
  that runs the tests of another in its file has them under its own name.
- 2026-12-29 K4 and K5, the thirty-fourth review: 2 findings, both real and fixed (2 tests failing on the code before). The reading of tests one
  class takes from another is one rule now: what a test does is read where it is written, and the class that takes it says only what
  it adds or gives again.
- 2026-12-29 K4 and K5, the thirty-fifth review: 4 findings, all real and fixed (2 tests failing on the code before): a test one class takes
  from another is read whole under each, and where only the requirement of the class it is written in changed, it may change under
  the others too. The tests of the reviews from the twenty-sixth are in `test_v2_0_0_spec_reading.py`, to keep each file under 30 s.
- 2026-12-29 K4 and K5, the thirty-sixth and thirty-seventh reviews: 11 findings, all about a test that two classes run (4 tests failing on
  the code before). A class has every test it runs, as pytest runs them; a taken one follows the requirement it is tagged with where
  it is written. Reading each test once, which the thirty-seventh review judged, was tried and dropped: it hid a changed base.
- 2026-12-29 K4: `test_v2_0_0_spec_runs.py` holds the kit's reading of tests against what Python makes of them: 3,000 invented files with an
  edit each, every edit that changes what a tagged test does must be seen. A longer run by hand, 21,217 pairs, found none unseen.
- 2026-12-29 K4 and K5, the thirty-eighth review: 4 findings, all real and fixed (4 tests failing on the code before): the planner's job, the
  task and the unplanned board name a requirement that needs another order since the spec changed it; a task is not done with one
  met on the old words; `run:: owner` goes under one of the spec's with `edit`; a mark given again under a condition is a change.
- 2026-12-29 K4 and K5, the thirty-ninth review: 4 findings, all real and fixed (4 tests failing on the code before): one met that the spec
  drops asks for no order; one whose check was denied reads its new words by itself; a job names every requirement owed; a built
  section may name a task open again to retire tests.
- 2026-12-29 K4 and K5, the fortieth review: 1 finding, real and fixed (1 test failing on the code before): a confirmed order keeps the
  repository it was read in, whatever component its task is given later.
- 2026-12-29 K4 and K5, the forty-first review: 4 findings, all real and fixed (3 tests failing on the code before, and one page): one only
  said met is not proven until it is confirmed; one built in two repositories is proven on the new words in each; the spec job says
  which tasks are done; the test-inspector takes a frozen test that only lost a changed one's tag. PRs 77 and 78 merged; v2-dev in.
- 2026-12-29 K4 and K5, the forty-second review: 4 findings, all real and fixed (3 tests failing on the code before, and two pages): an
  acceptance in no known repository gives way to a newer one anywhere; the spec job says apart which requirements the spec dropped and
  that each is listed again; `show` says which ID replaced a task's own; the test-inspector takes a frozen test given an `existing=True` tag.
- 2026-12-29 K4 and K5, the forty-third review: 2 findings, both real and fixed (1 test failing on the code before, and four pages): a
  dropped requirement no task lists and no test proved asks the planner for nothing; a test rewritten under `replaces:` takes the new ID.
- 2026-12-29 K4 and K5, the forty-fourth review: 1 finding, real and fixed (1 test failing on the code before): the conformance row of a
  task merged or dropped before it built a requirement counts in none of its four readers.
- 2026-12-29 K4 and K5, the forty-fifth review: 2 findings, both real and fixed (2 tests failing on the code before): a task closed with no
  order leaves its requirement proven; a requirement the spec drops lets no order change its tests before a task lists it as dropped.
- 2026-12-29 K4 and K5, the forty-sixth review: 4 findings, all real and fixed (4 tests failing on the code before, and a page): an order that
  retires tests is asked for none; a dropped requirement only done tasks had and no test proved asks the planner for nothing;
  `factory check` says nothing of tests an open task is to retire, nor of a repository with no commit yet.
- 2026-12-29 K4 and K5, the forty-seventh review: 2 findings, both real and fixed (2 tests failing on the code before): a code order whose
  requirement the spec changed since its tests says to build to those tests; the spec job says one thing of a dropped requirement whose
  callout waits.
- 2026-12-29 K4 and K5, the forty-eighth review: 2 findings, both real and fixed (2 tests failing on the code before): an order at work is
  confirmed though the spec's page lost what it covers, until its task is told; an order with tests of its own coming, and a done one,
  say nothing of older tests.
- 2026-12-29 K4 and K5, the forty-ninth review: 1 finding, real and fixed (1 test failing on the code before): an order written after the
  spec's change that names no requirement covers its task's, and is not asked for again.
- 2026-12-29 K4 and K5, the fiftieth review: 1 finding, real and fixed (1 test failing on the code before): what an order was written for
  is worked out in one place (`board.written_for`), for the task, the planner's list and the board of gaps.
- 2026-12-29 K4 and K5, the fifty-first review: 1 finding, real and fixed (2 tests failing on the code before): a test from before the
  factory may change when the spec changed its requirement in place: since it was checked or said met, or since the list of old tags
  named it, which the vault's history tells. Where nothing tells, it stays as it is.
- 2026-12-29 K4 and K5, the fifty-second review: 3 findings, all real and fixed (3 tests failing on the code before): what a requirement was
  said met on is read from whichever task it was on, and an edit of the task keeps it; the rows of the list of old tags count towards no
  page's word cap.
- 2026-12-29 K4 and K5, the fifty-third review: 3 findings, all real and fixed (4 tests failing on the code before): a met claim denied or
  taken back says nothing of the older tests, nor does a check in another repository; a letter that names one of the spec's requirements
  is kept while a task that lists it is open. The tests of the old tags have a file of their own.
- 2026-12-29 K4 and K5, the fifty-fourth review: 1 finding, real and fixed (1 test failing on the code before): a letter that names a task's
  requirement with its phase in front is closed with the task, as before.
- 2026-12-29 K4 and K5, the fifty-fifth review: 2 findings, both real and fixed (2 tests failing on the code before): a check confirmed
  after the spec changed keeps the words its claim was made on; `met` is refused for a requirement whose tests the task had accepted on
  other words, as nobody would read the claim.
- 2026-12-29 K4 and K5, the fifty-sixth review: 2 findings, both real and fixed (2 tests failing on the code before): a check filed on the
  owner's run keeps what the spec said then; a check's brief names the place its task names now.
- 2026-12-29 K4 and K5, the fifty-seventh review: 1 finding, real and fixed (1 test failing on the code before): a task checked on the
  owner's run owes a requirement the spec changed before the ruling.
- 2026-12-29 K4 and K5, the fifty-eighth review: 1 finding, real and fixed (1 test failing on the code before): what a check proved keeps
  the spec's words through a merge.
- 2026-12-29 K4 and K5, the fifty-ninth review: clear. The full run on 305cead3 then failed one test of 10,000-odd: a name's pattern
  stood in `bin/mailclosed.py`, from an earlier round's fix. It is asked of `hooks/names.py` now (`names.begins_with_a_task`).
- 2026-12-29 K6: the kit's version is three numbers. One pattern in `bin/fleetkit.py`, the same in the three readers of the monitor's
  collector and its three screens. A first-generation factory is refused every install in one line, before anything is written; old
  tags are never listed or walked. The 34 `upgrades/` files are gone, and the installer's one-time steps for v19.2 to v19.4; an install
  sends one letter. The CHANGELOG is in two parts, with one entry for v2.0.0. 7 of 7 new tests failing on the code before.
- 2026-12-29 K7: the project's version, `bin/projectversion.py`, a new kind of the board's record (`versions`). `sign <phase> close` writes it
  with the phase, `sign 1.0.0` is the owner's own; tags still owed are the watcher's; NO_TAG in the fence (25 checks, 3,197 in all);
  the Roadmap's version now and to come. 20 new tests, each failing on the code before, which has none of it.
- 2026-12-29 K6 and K7, the first review: 7 findings, all real and fixed. Three in the code: a tag made past NO_TAG by a list's options or by
  `fetch`, `push` or `update-ref --stdin`; a vault that takes no write stopped every pass after the tags'; a repository whose work is on
  another branch was left out of a version unsaid (it refuses the close now). Four in the installer's tests, which still asked for steps
  that are gone; the way back's test of what crossing v19.6 leaves went, as no install crosses it. The fence: 57 checks for it, 3,229 in all.
- 2026-12-29 K6 and K7, the second review: 4 findings, all real and fixed (the new checks and test fail on the code before): more ways past
  NO_TAG (`pull`, `symbolic-ref`, shortened and bundled options, `--tags`, `--mirror`, and git's own files for tags), so the rule is now one:
  a command of those that names a tag, or takes all of them, is refused; and a goal renamed since the owner wrote it down for 1.0.0. The
  fence: 100 checks for it, 3,272 in all. The first full run found the simulated days and one installer test still asking for what the
  installer no longer does (the orchestrator's letters listed, the order gaps, an anchor at a later install): put right.
- 2026-12-29 K6 and K7, the third review: 6 findings, all real and fixed (each failing on the code before): four more ways past NO_TAG, one
  refusal of an ordinary pull (`-Xtheirs`), and a task's own requirement asked for of 1.0.0. Decided: reading a command cannot see every way
  a tag is made or lost, so the watcher's pass compares the tags with the record and puts a lost one back. The fence: 122 checks for it,
  3,294 in all. The first full run's other failures were tests that still used first-generation names: put right.
- 2026-12-29 K6 and K7, the fourth review: 3 findings, all real and fixed, 5 checks failing on the code before: an old tag named in other
  bytes stopped the watcher's pass; `git tag -ln1` and an ordinary `git pull -rtrue` were refused; a rehearsal's repositories started on
  whatever branch git defaults to, so its close was refused. The fence: 126 checks for it, 3,298 in all.
- 2026-12-29 K6 and K7, the fifth review: 1 finding, real and fixed: the toy factory's README made its repositories on git's default
  branch, so its first close was refused. It and the rehearsal now have a test each with git's default set to something else; both failed before.
