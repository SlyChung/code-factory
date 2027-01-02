# Progress of v2.0.0's part 6, start-up

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-29 v2.0.0 part 6, K1 on `claude/v2-millwright`, for `v2-dev`: the repair window is gone. The millwright files a repair, its
  subagent `repair-reader` reads it, and the kit's own process applies it (`bin/repair.py`, `bin/restarts.py`); it restarts what is
  down, and reports to kit development (`bin/kitreport.py`). `bin/lookout.py`, the timer's look, starts the watcher. Shown first: 44
  of the 46 new tests, and 20 of the 22 of `test_v20_5_repair.py`, failing on the code before; the fence's group from 37 checks
  to 74 (3,209 in all). Decided: OPEN, Q45. No `upgrades/` manifest yet: v2.0.0 is installed fresh, and its release is K7's.
- 2026-12-29 part 6, K1, review 1: 18 findings, all confirmed and fixed. The ones that mattered most: the millwright could pass its own
  repair by hiding `read` in a variable (the fence now refuses a `factory repair` whose command is not written out, 80 checks in the
  group, 3,215 in all); no repair could have been applied at all, as a test broke the generic-names check and a repair's own new
  test had no recorded time (the throwaway copy carries the release's history and gives it one); a report's diff could carry
  lines that are not the kit's; a restart from before the owner's down closed what they had started since. Shown first: 22 of the
  new or changed tests failing on the commit before, and 4 of the fence's 6 new checks.
- 2026-12-29 part 6, K1, review 2: 11 findings, all confirmed and fixed. A new file or folder under a module's name (`bin/halt/`)
  would have stood in for the halt; half-written words still passed the fence (it now knows `factory`'s commands by name, 3,220
  checks); the monitor's sign-in code is on the list no repair may touch; a report refuses any path or machine's name the
  public kit does not write itself; the watcher is started again after a repair to `monitor/` too, and an owner told when theirs
  runs in a shell; nobody picks an order or is woken by mail while the whole factory is being started again; an install ends a
  restart that a halt holds. Older tests that count the subagents or read the installer's text follow.
- 2026-12-29 part 6, K1, review 3: 7 findings, all fixed: `monitor/mod/` and whatever asks a refusal (`pick_refused` and its like) are
  out of a repair's reach; a millwright that starts and ends again is told to the owner; a restart of the whole factory never
  ends what the owner does in a session; nothing is applied after the owner's down, and the way back holds the kit's own work off
  and keeps what the owner stopped; a decorator is no address; the charter forbids answering for the reader. 9 of the new
  checks failed on the commit before. The new tests are now four files, each under 30 seconds.
- 2026-12-29 part 6, K1, review 4: 9 findings, all fixed. The second reader's answer now needs a note only the write fence leaves,
  for that one command of that one subagent, so an alias, a variable or a script passes nothing; the words the fence compared
  before are gone (3,212 checks in all). A test there already keeps every statement it had, not only its lines. An install mends a
  kit whose half-applied repair cannot be put back; the way back takes off repairs made since the install, first, keeping them
  beside the point. One watcher at a time, wherever it runs. What does not come up after a repair is taken out is told to the
  owner. A report is judged again as it is sent.
- 2026-12-29 (15:52 UTC): K1, the wide quick run (650 pieces): three failures, all tests of ours. Two older tests stood in for `repair_pass`
  without its new `loop`; the new clocks were listed under a function renamed since; the watching test ran the drain hook with the
  real state folder and left a file there, which failed `test_v19_2_told` on any code after it. The three pass now, with clean homes.
- 2026-12-29 part 6, K1, review 5: 6 findings, all fixed, 12 checks failing first. A repair's tests are never the owner of the factory the
  repair is of (`fleetlib.in_repair_tests`), so no owner's command runs from one; the monitor's and the MCP server's own access checks
  are out of a repair's reach; a kit two factories run on is not repaired, and one's install refuses while the other has a repair in
  it; an install ends a restart the owner's down left behind; the MCP server is asked for again after a whole restart; a fault at a
  place told already can be told again on the next release.
- 2026-12-29 part 6, K1, review 6: 4 findings, all fixed, 9 checks failing first. Who may run which command (`board.may`, `run_script`, the four
  owner-only scripts) is out of a repair's reach; a repair's tests are on record while they run, so one that left its parents is no
  owner either; no letter wakes an agent while the whole factory is started again; the diff applied is the text that was tested.
- 2026-12-29 part 6, K1, review 7: 5 findings, all fixed, 9 checks failing first. Tests on record as running are held by a lock, so a
  machine that stopped leaves none behind, and are matched by parents, so the kit's own worker goes on beside them; a repair's test
  that would leave its parents is refused as it is filed; an existing test file gains nothing that runs a call as it is read; what
  writes agents' settings for a model trial is out of reach; the owner's stop is never taken away by the way back, even part way.
- 2026-12-29 part 6, K1, review 8: 8 findings, all fixed, 12 checks failing first. On Linux whatever a repair's tests start stays under the
  kit's process, a double fork too, and is ended with them (a Mac: only by the words of the test); what the hooks import from `bin/` is
  out of reach, held by a test that reads the hooks; a kit half written is put back before anything starts; a factory with no watcher has
  its work begun by the timer; a restart the owner's down ended holds no agent; a down typed during a start is seen by it; the way back
  takes a half-applied repair's new files off; the project's name inside a longer word keeps a report back.
- 2026-12-29 part 6, K1, review 9: 6 findings, all fixed, 7 checks failing first. A hunk whose numbers are not the file's is refused; a
  repair read on one release is not applied on another; two restarts asked for at one moment each get a number; a whole restart costs a
  try once it ends the sessions; the watcher runs no pass before it holds its lock; the Stop hook holds mail by the same rule as `quiet`.
- 2026-12-29 part 6, K1, review 10: 2 findings, both fixed, 4 checks failing first. Nothing is started by the kit while a repair's files are in
  and not tested yet; the Places screen names a whole restart as it names a halt and a shut gate, never a watcher at fault.
- 2026-12-29 part 6, K1, review 11: 6 findings, all fixed, 7 checks failing first. The reader's note is written once its whole command is let
  through (3,215 fence checks); a start that only waits its turn is no try; another user's parent ends the look at who runs a command;
  each start has a bound, and a whole restart that keeps failing is given up and told; a not-fixed repair whose undo was cut short is
  told as put back; the owner's halt or down ends the suites within seconds.
- 2026-12-29 part 6, K1, review 12: 3 findings, all fixed, 8 checks failing first. Every form of an import of the halt or of the repairs' own
  modules is refused; a repair's test is run as its suite runs it, the monitor's from `monitor/` and a page's by node; a report to kit
  development goes under the diff's digest (`repair-<digest>`), as every factory counts its repairs from p1.
- 2026-12-29 part 6, K1, review 13: 3 findings, all fixed, 3 checks failing first. A repair filed again on the next release is reported
  again; the kit ends no watcher in the middle of a turn (a stuck one it does); an install holds the kit from the owner's yes on, not while the
  plan is read, and refuses where the kit's files changed meanwhile.
- 2026-12-29 part 6, K1, review 14: 4 findings, all fixed, 8 checks failing first. A whole restart ends the sessions only between two
  turns of the watcher, looking again at who works; a start another one holds up is no agent up; a repair an install replaced is reported
  no more; a Python script with no ending is read by its functions, any other script whole (a page's `.js` by its lines: Q45).
- 2026-12-29 part 6, K1, review 15: 6 findings, all fixed, 7 checks failing first. A new file ends in a known extension and is no
  program; a test that fails on the kit without the repair too counts against no repair; an install ends a repair's suites; one put back
  is on record as undone before its restarts are tried; a class with a base elsewhere gains nothing; a watcher whose turn does not end
  within 31 minutes is not ended, and that is said.
- 2026-12-29 part 6, K1, review 16: 3 findings, all fixed, 3 tests failing first. No agent is down for its silence while the monitor
  says nothing or its turn runs; a restart that cannot be carried out for a fault of the kit's ends as failed after three looks and
  holds up no other; a repair's files go back whatever became of what was filed.
- 2026-12-29 part 6, K1, review 17: 5 findings, all fixed, 7 tests failing first. The kit without the repair is a clean checkout, or the
  repair is refused; an undo of the owner's ends a repair's suites, as an install does; a `factory down` whose mark cannot be written
  says so and exits 1; a letter that cannot be written holds up no repair and no start; a repair's tests end with the kit that runs
  them, killed or not (Linux). `test_v20_5_repair.py` is three files now, each under 30 s.
- 2026-12-29 part 6, K1, review 18: 3 findings, all fixed, 4 tests failing first. What ran before a repair is on record while it is
  applied, so it is started again on the files put back though the repair ended it; a letter of the kit's that cannot be written is
  kept and written at a later turn, and no work waits for it; the record of what was tried is written whole, and one that cannot be
  read is told to the owner, once.
- 2026-12-29 part 6, K1, review 19: 4 findings, all fixed, 3 tests failing first. A repair the machine stopped with is put back and no
  more: the timer brings back all that ran; an MCP server that hangs is ended before each new try; a repair stopped half way with
  nobody at work on it is named by `factory repair status` and a refused install, with the undo that puts it back, and that undo
  keeps it off.
- 2026-12-29 part 6, K1, review 20: 4 findings, all fixed, 3 tests and 2 fence checks failing first (CHECKS 3217). A session started as
  the repair's reader (`claude --agent`) is no reader; a page's test is read by node's tap reporter, whatever its version's own;
  after a machine's restart what is up is started again on the files put back, and no more; the way back takes off a file that was
  only staged.
- 2026-12-29 part 6, K1, review 21: 4 findings, all fixed, 4 tests failing first. A whole restart starts what the owner started while it
  waited too; a look that a repair broke holds up no undo of it; a folder on a mount that takes no locks stops nothing; a report made
  from an install's exported code reads the checkout.
- 2026-12-29 part 6, K1, review 22: 2 findings, both fixed, 2 tests failing first. What shows the owner a request, their sign-in page and
  `factory init` are out of a repair's reach; an install of the same release over a changed kit keeps what it replaces, also where a
  way back from before the change is there (a third fault, found by the test).
- 2026-12-29 part 6, K1, review 23: 2 findings, both fixed, 2 tests failing first. A repair's test that leaves its process group (a Mac's
  way out of the check) is refused by its words; what an install of the same release replaces is kept beside the way back, not in it.
- 2026-12-29 part 6, K1, review 24: 3 findings, all fixed, 1 test failing first. What a limit's function reads at the top of its file is
  as far out of reach as the function; `bin/places.py` holds a usage limit, so no repair touches it; a new file takes the name of no
  package from elsewhere that the kit imports.
- 2026-12-29 part 6, K1, review 25: 5 findings, all fixed, 4 tests failing first. What a limit reads is out of reach when it is changed in
  place too; who may sign and every `may_` and `refus` function are; a file that is no Python any more can be repaired; the monitor is
  started again after a repair of `factory_mcp/`, whose letter writer it uses; a report names no repository by another sign between its
  words, and no host of one word.
- 2026-12-29 part 6, K1, review 26: 5 findings, all fixed, 5 checks failing first. The MCP server's file and the monitor's guard of its
  folder are out of a repair's reach; an inspector started again in a phase's check is told that check's own ending; a repair's own
  test ends for an install or an undo, as its suites do; an install over files that may be another factory's repairs is refused while
  that factory's settings cannot be read; a report holds no key, and none goes while the factory's own scan cannot be loaded.
- 2026-12-29 part 6, K1, review 27: 1 finding, fixed, its test failing first. A report that cannot be judged now, the scan not
  loading or git not answering, waits and is judged again; before, it was kept back for good.
- 2026-12-29 part 6, K1, review 28: 3 findings, all fixed, their tests failing first (3). What the millwright files, tells or asks to be
  started waits for no scan of its words, which are judged as the report goes; a whole restart that leaves agents down is a letter to
  the owner whoever asked for it; a session that did not end in it is named as the one from before, not counted as started again.
- 2026-12-29 part 6, K1, review 29: 7 findings, all fixed, their tests failing first (7). What was started while a repair's test failed
  on the installed kit is started again on the files put back, by a process that reads them as they are; a whole restart held before
  anything was ended waits for the turns again, and one that ended is finished once, though the kit stops there; an agent whose
  session does not end is not told as up again; no repair goes onto a kit whose install did not end; a report is kept before the
  repair is marked as reported.
- 2026-12-29 part 6, K1, review 30: 3 findings, all fixed, their tests failing first (3). A board that does not load stops neither the
  millwright's report of it nor any agent's start; suites that are stopped end their own pieces, which run in sessions of their own.
- 2026-12-29 part 6, K1, review 31: 3 findings, all fixed, their tests failing first (2 tests, 5 checks). A repair's test that types
  `factory up`, `down`, `restart` or `watch` for the real factory is refused, and the timer's look is refused to an agent; a repair
  that waits for a half installed kit starts no worker each minute, and the owner is told once.
- 2026-12-29 part 6, K1, review 32: 2 findings, both fixed, their tests failing first (2). What a pace hold lets through is out of a
  repair's reach, and a test reads what each usage limit asks in its own file; an agent the monitor has no word of counts as in a
  turn. An early full run beside the reviews: 10,501 of 10,508 passed, 5 skipped, 2 failed, both old tests of what K1 changed (one
  more definition of a subagent; how a start is run), brought up to date.
- 2026-12-29 part 6, K1, review 33: 1 finding, fixed, its test failing first (5 cases). A fault is told with a diff that applies to the
  installed kit, or with none: any other text went out as it was.
- 2026-12-29 part 6, K1, review 34: 1 finding, fixed, its test failing first. A test file that passed and only took too long, on a busy
  machine, fails no repair.
- 2026-12-29 part 6, K1, the full run on the commit to merge: `test_dead_session_is_cleared_before_fresh_start` failed once, "server
  exited unexpectedly". A fault of the kit's, not the test's: `factory-monitor.sh` cleared a dead session and asked for a new one
  while the tmux server was ending. It asks three times now, as `factory-up` does for an agent (2 tests, both failing first).
- 2026-12-29 part 6, K1, a full run at 80564f44: 4 test files failed, all for one reason. Their stand-in for `fleetlib` had no
  `in_repair_tests`, which the watcher now asks as it starts. The stand-ins have it.
- 2026-12-29 part 6, K1: took in `v2-dev` with part 1 whole (PRs 80 and 82), ten conflicts. The fence keeps both changes (3,343 checks); this
  part's tests name their releases by three numbers; `upgrades/` holds no manifest yet, and stays on the list no repair touches.
- 2026-12-30 part 6, K1, the review of that merge: 2 findings, both fixed, each test failing first: no repair touches the code that signs and tags the
  project's versions (`bin/projectversion.py`, and what calls it), and no report names a goal, a task or a requirement of the project's.
  Four reviews after it: 7 more, all fixed, each test failing first. A report is refused for any joined word that holds a phase or an identity
  and a word beside it (`names.labelled`), and every start of a tmux session of the kit's is asked for up to three times.
  The last of them is clear but for a nit, taken as a limit (OPEN Q45).
- 2026-12-29 part 6, K2, putting a factory together: `factory put-together <plan.toml>` (`bin/together.py`) judges the whole plan before it
  writes, does what needs root, a key or the owner's shell, sets the crontab line of the watcher's lookout, starts the millwright and
  ends; run again, it goes on where it stopped. The millwright asks for each step (`factory step next`) and the kit does it by the
  timer and reads it back: ten steps, none skipped. Out of every agent's reach, by path and by where links lead: `[reach] closed`
  and each other factory of the machine (`hooks/reach.py`, the fence's `REACH`); `factory check reach` reads the disk for what leads
  there and lists what it cannot prove. Tested whole beside an older factory with fakes for sudo, tmux, conda and crontab (6 tests in
  3 files), 14 in `test_v2_0_0_together`, 116 more checks of the fence. Changed on the way: `fleetkit.install_release` takes `--first`,
  `fleetagent.plan_init` one agent alone.
- 2026-12-29 part 6, K2, review 1: 16 findings, all fixed, each test failing first (34 checks of the fence, 5 tests and 1 longer). The rule on
  closed paths judges every word, wildcard, glued option, argument with a space, short tmux flag and spelling of this machine's address;
  a plan's folders, rooms, ports and clone sources are judged before anything is written; `from` may be mended later; a half built
  environment is built again; and the timer starts a millwright that is down while the list goes on.
- 2026-12-29 part 6, K2, review 2: 11 findings, all fixed, each test failing first (18 checks of the fence, 4 tests and 2 longer). A folder that
  holds a closed path is refused to what goes down into it; `-C` and `pushd` are followed; a room's `also_dirs`, the vault, the mail
  and the tools folder are judged as its folder is; a plan's `[take_in]` is refused until K3; `factory check reach` follows relative
  paths; and no repair or install changes the kit in the middle of a step.
- 2026-12-29 part 6, K2, review 3: 12 findings, all fixed, each test failing first (14 checks of the fence, 5 tests and 4 longer). The rule on
  closed paths no longer meets a comment's `/**`, prose, or the middle of a longer path, and follows a variable the command sets; a
  room's own `CLAUDE.md` gets its import; what the owner staged is left to them; the kept files of a repair wait for a step.
- 2026-12-29 part 6, K2, review 4: 10 findings, all fixed, each test failing first (11 checks of the fence, 4 tests). The owner's command makes the
  MCP server's secret, and a plan whose Python lacks `mcp` is refused; loops, arrays and variables with several values are followed;
  another factory's data folder, sessions of its own naming and only the ports it serves are closed; a room named as the watcher, a
  tools folder in a room, a space behind a link and a `[tracker]` this kit cannot serve are refused.
- 2026-12-30 part 6, K2, review 5: 13 findings, all fixed, each test failing first (20 checks of the fence, 6 tests and 1 longer). In a command,
  what only the shell can tell counts as any name, and what is too wide to judge is refused, so the rule no longer waits for the next
  spelling. The timer starts a dead millwright also before there is a usage meter; a long step ends with a letter to him; the
  vault, the mail, the tools and the data folder are apart; a folder two factories share is closed to neither.
- 2026-12-30 part 6, K2, review 6: 7 findings, all fixed, each test failing first (6 checks of the fence, 5 tests). What is closed inside a
  room is not opened by `factory check reach`; a folder given by a variable is judged like one written out, and so is git's own
  search; a heredoc's own text sets no variable; a factory keeps its own folders where another names one above them; the kit must
  be at the plan's release, and the owner's shell must find this kit's `factory`, before anything is made. Fence suite 3,441.
- 2026-12-30 part 6, K2, review 7: 8 findings, all fixed, each test failing first (12 checks of the fence, 2 tests). Six were one: a closed
  path put together out of variables and `$(...)`. Decided: a command that names a folder holding something closed, and with it
  what only the shell can tell, is refused, and so is `..` after a part only the shell can tell. A plan is refused for a Python
  too old and for another machine-wide fence before anything is made; `put-together` run again installs a changed hook again.
- 2026-12-30 part 6, K2, review 8: 11 findings, all fixed, each test failing first (18 checks of the fence, 5 tests). Addresses, a script written by
  a heredoc and a project's own `together.py` are no longer refused; a part of `$PWD`, what xargs fills in and a range of ports are
  judged. The millwright is started also where the watcher is off; the way back waits for a step; an environment is where conda says.
  Decided and said in `hooks/reach.py`: the text rule stops a mistake, not somebody set on getting round it; the charters carry the rule.
- 2026-12-30 part 6, K2, review 9: 6 findings, all fixed, each test failing first (6 checks of the fence, 3 tests). `cd ..` is no longer read as two
  folders up; a `~` in a variable, a bare `cd` and a `pushd` are followed. `put-together` undoes the owner's whole `factory down`, and no
  repair starts another agent while the list goes on. `factory check reach` follows a `..` inside a longer path.
- 2026-12-30 part 6, K2, review 10: 7 findings, all fixed, each test failing first (9 checks of the fence, 1 test and 1 longer). The way back from a
  first install goes to its end, and leaves the rooms and what is in them; `//` and a PATH are no longer refused, a loop over the whole
  disk is; a repair an install wrote over leaves the record; no repair may change what asks `together`, `reachcheck` or `reach`.
- 2026-12-30 part 6, K2: K1 with part 1 whole, and part 2's K1, taken in; nine files conflicted. Review 11: 8 findings, all fixed, each test failing
  first (25 checks of the fence, 2 tests). What a $(...) runs is judged for a port and a session, and so is what frees a port; a database's
  address with `?mode=ro` is a path. A commit's message, a pattern and a printed word open nothing and are no longer refused. A link to a folder
  above a closed one fails `factory check reach`. The way back never takes a vault commit that is gone for an empty one.
- 2026-12-30 part 6, K2, review 12: 10 findings, all fixed, each test failing first (22 checks of the fence, 3 tests). `${X:-word}` is read as its word; a
  program written and run in one command is judged; a search that follows links is refused where a link below leads out. Copying into a folder that
  holds a closed path, looking for a port's number and a `*.md` there are no longer refused. A plan's closed paths are read from the plan's own folder,
  and one that is not there is said. No request starts another agent before the owner's first `factory up`, also once the list has ended.
  `factory check reach` names each folder outside a room that something in it leads to.
- 2026-12-30 part 6, K2, review 13: 13 findings, all fixed, each test failing first (36 checks of the fence, 2 tests). Eleven were in how
  `hooks/reach.py` reads a command, so that was rebuilt around one function, `quiet`: messages, patterns, printed words and texts for a file nothing
  runs are left out first, and paths, ports and sessions are all judged on what is left. The scanner reads that text too. A word is read from the
  folders a command goes to, no longer from each it names. A line the millwright's session did not take is typed again each minute; a plan
  whose folder lies in another factory's data is refused.
- 2026-12-30 part 6, K2, review 14: 11 findings, all fixed, each test failing first (22 checks of the fence, 1 test). `quiet` now respects quotes and
  comments, and knows each search's own options, instead of patterns over the raw text. New: `bin/tests/test_v2_0_0_reach.py` puts 65 common commands
  and 7 calls to a port into 24 common settings, each out of reach (refused) and in the room (let through).
- 2026-12-30 part 6, K2, review 15: 11 findings, all in `hooks/reach.py`, all fixed, each test failing first (32 checks of the fence, 1 test). `$(dirname a/b)` and
  `$(realpath a)` are read as the path they are; a list of paths handed on, a test runner after a file written, what xargs fills in and a range of
  ports in a loop are judged. What an agent tells the board opens nothing. In a room with a closed folder in it, a day's work passes: 97 such commands are a test now.
- 2026-12-30 part 6, K2, review 16: 15 findings, all fixed, each test failing first (33 commands, 4 tests). $(...) with brackets or quotes in it is found
  whole; an awk or sed program that names a file is judged; `git rm`, `clean` and `stash` go only where they say. `[reach]` takes no other key than
  `closed`, and `[closed]` in factory.toml is refused. `factory check reach` finds the address of another factory's monitor in a room's files. The
  scanner no longer takes grep's -E, -w and the like for options with a word (its pin moved). What the millwright asks for between the list's end and
  the first start is done. The reviews' commands moved into `bin/tests/test_v2_0_0_reach.py`, which asks the rule itself: 4 s for 1,900.
- 2026-12-30 part 6, K2, review 17: 7 findings, all fixed, each test failing first (16 commands, 2 tests). The way back leaves in the vault what was there
  before the first install, committed since or not. `factory check reach` reads a space's test command as the fence does. A script handed on through
  `cat | bash`, more test runners and a `seq` of ports are judged; a chmod or a grep that goes down nowhere is let through.
- 2026-12-30 part 6, K2, review 18: 13 findings, all fixed, each test failing first (38 commands, 3 tests). A program that globs where it runs no longer
  crashes the rule; what `$(echo ...)` hands on, a search that follows links with no folder named, and a server on another factory's port are judged. A
  command in a container or on another machine is not this machine's. `put-together` run again with the millwright busy has it told later; a monitor port
  out of range is said. Decided: the rule on commands is held to the list in `bin/tests/test_v2_0_0_reach.py` (OPEN Q45).
- 2026-12-30 part 6, K2, review 19: 4 findings, all fixed, each test failing first. The way back of a first install that stopped before the vault's first
  commit no longer fails; three searches that took time by the square of a long line's length (two in the fence's rule, one in `factory check reach`)
  take it by the length: 60 KB in quotes is answered in a fifth of a second, it was 15; the refusal of an install beside a step is tested with a real release.
- 2026-12-30 part 6, K2, review 20: 4 findings, all fixed, each test failing first. A test command only the shell can place is listed as not proved, and
  does not stop the list (with nothing closed it is not looked at); a long text in quotes with paths and stars no longer crashes the fence's rule; the kit's
  letter about a step is signed `factory`; a clone is in its room whole or not at all, on another disk too.
- 2026-12-30 part 6, K2, review 21: 2 findings, both fixed, each test failing first. A test command the rule cannot judge is not proved to lead out, though
  its line names what is closed; a plan whose settings carry `project.kit_release` is refused before anything is made.
- 2026-12-30 part 6, K2, review 22: 6 findings, all fixed, each test failing first. Each room's environment has its own half hour, and its time-out is said;
  a room with a `.claude/settings.json` of its own, and a value that is not words, are refused before anything is made; the owner's git settings
  (a template with hooks, another name for `origin`) change nothing in a space made here; a newer release installed during the list stays.
- 2026-12-30 part 6, K2, review 23: 1 finding, fixed, its test failing first: the plan given again with a space's `from` mended is checked against the
  release that is installed, where a newer one than the plan's is.
- 2026-12-30 part 6, K2, review 24: 2 findings, both fixed, each test failing first. A loop over hundreds of files is judged in under a second (only the
  lines a value changes are looked at again; the fence has 5 seconds); the timer keeps off while `put-together` starts the millwright.
- 2026-12-30 part 6, K2, review 25: 5 findings, all fixed, each test failing first. One value of a variable stands at every place of a word at once; a string
  put together in a dozen steps is judged; 200 lines with a `cd` each are judged in a second (what is on the disk is looked at once); the machine-wide
  settings no longer name `put-together`, so an older factory's `factory verify` still passes beside a new one; conda's `base` is refused for a room.
- 2026-12-30 part 6, K2, review 26: 3 findings, all fixed, each test failing first. A count to millions is refused as too large before the list of its
  numbers is made; an MCP server that answers nothing is started again by its step, not taken as up; a clone borrows no objects from where it came from.
- 2026-12-30 part 6, K2, review 27: 4 findings, all fixed, each test failing first. While no watcher runs, the millwright is told of a letter about a repair
  or a restart too; `factory step next` after the owner's `factory down` says what goes on with the list; `method/how-the-factory-works.md` carries the rule on
  closed paths; the way back of a first install takes nothing out of a room. K1's and K2's CHANGELOG entries written.
- 2026-12-30 part 6, K2, review 28: 2 findings, both fixed, each test failing first. Nothing is typed into the millwright's session while the usage gate is
  shut; in a factory with no watcher the timer goes on telling it of a letter after the list has ended.
- 2026-12-30 part 6, K2, review 29: 3 findings, all fixed, each test failing first. A room's `CLAUDE.md` that is a link stays one (one that leads out of the
  room stops the step); a repository with commits is left as it is, whatever branch it is on; `factory check reach` follows a short path in git's alternates.
- 2026-12-30 part 6, K2, review 30: 2 findings, both fixed, each test failing first. A plan whose folder is another registered factory's own is refused before
  anything is written; a first install is put on the record once, when it is read back.
- 2026-12-30 part 6, K2, review 31: 2 findings, both fixed, each test failing first. Folders that `find` prints for `xargs` are judged in a room with nothing
  closed in it too (the whole list of refused commands is now run in both kinds of room); a slice, `s[0:9471]`, is no call to a port in `factory check reach`.
- 2026-12-30 part 6, K2, review 32: 1 finding, fixed, its test failing first (6 commands). What a command in a container or on another machine names is not
  this machine's; what is mounted or copied into it is.
- 2026-12-30 part 6, K2, review 33: 1 finding, fixed, its test failing first. A step that passed is not asked for again while one before it fails.
- 2026-12-30 part 6, K2, review 34: 2 findings, both fixed, each test failing first. `factory check reach` reads each submodule's own settings and alternates;
  why a room's environment was not made is kept in the step's line.
- 2026-12-30 part 6, K2, review 35: 2 findings, both fixed, each test failing first. A file where one of the plan's folders must go is refused before anything
  is written; a letter that could not be written is written by the timer while no watcher runs.
- 2026-12-30 part 6, K2, review 36: 3 findings, all fixed, each test failing first. The letter that a step has ended is kept when it cannot be written;
  `factory check reach` follows each `@path` a room's pages load; a `deny` rule that names a closed path is no way into it.
- 2026-12-30 part 6, K2, review 37: 2 findings, both fixed, each test failing first. A name that is partly a variable is judged by how it begins, so
  `~/part-$i.csv` beside another factory passes and `~/$X.csv` does not; a script of 200 lines with a variable each is judged in two seconds.
- 2026-12-30 part 6, K2, review 38: 2 findings, both fixed, each test failing first. A room whose folder brings a subagent or a skill of one of the kit's names, or
  a `settings.local.json`, is refused before anything is written, and stops the step `agents` when it came with a clone.
- 2026-12-30 part 6, K2, review 39: 2 findings, both fixed, the test failing first. A space's `from` changed after its repository was made is refused, not
  passed over, and the branch asked for on a run again is the one in `factory.toml`. Every suite was run once on db3a060b: 3 old tests failed, all on the wording of
  a page (the charter's line, one page's word count, `step` in the README's table), mended.
- 2026-12-30 part 6, K2, review 40: 2 findings, both fixed, each test failing first. The millwright's own `settings.local.json` (an owner's "don't ask again") no
  longer stops the step `agents`, and a list that lies still while its session is up is gone on with by the timer (`together.go_on`).
- 2026-12-30 part 6, K2, review 41: 2 findings, both fixed, each test failing first. A list that lies still is gone on with after an early `factory up` too, and the
  scanner knows which options of `rg`, `ag`, `ack` and `fd` take a word, also in letters that stand together (`rg -nA 3 x`), so it finds the folder searched.
- 2026-12-30 part 6, K2, review 42: 3 findings, all fixed, each test failing first. A type written on to its option (`rg -tvue x`) is no pattern option, and how long
  the list lies still is counted from the millwright's last start, whoever started it.
- 2026-12-30 part 6, K2, review 43: 2 findings, both fixed, each test failing first. The owner hears of a list that lies still also where the millwright's session
  takes no line, and whether the MCP server's Python has its package is asked away from the folder the owner is in.
- 2026-12-31 part 6, K1: `v2-dev` taken in with parts 1 (whole), 2 (spaces, versions) and 5's K1 (the tracker). The watcher's tracker pass stands in the turn a restart waits for.
  `bin/versions.py` and `bin/trackermcp.py` are on the list no repair may touch, in the place of the promote command, which is gone. A report to kit development now meets
  the real scan of what leaves the factory: as code, where a slice is no address and arguments no rows of data; and the tracker reads it as the report's own reading does, so that
  the kit's own public lines in a diff do not hold it back.
- 2026-12-31 part 6, K1: the merge's first review, 6 findings where the parts meet, all fixed, each with its test: `bin/spacecode.py` is on the list no repair may touch; a
  repair's tests are not the owner to the tracker's commands; a report's own reading alone judges addresses and paths, so 127.0.0.1 in a repair's line passes; a space's name
  leaves in no report; an agent whose room has no environment is started once it is built, its session left open until then; the worker is not told of the session tmux's server began in.
- 2026-12-31 part 6, K1: the merge's second review, 6 findings, all fixed, each with its test: paths into another's home folder and the project's own libraries leave in no
  report; a repair names none of the modules parts 2 and 5 brought that no repair may touch; an agent with an order under way starts on the environment it began on; one whose
  environment is still being built as the whole factory starts comes up by the kit's own request after it; a start that had nothing to start on costs no try.
- 2026-12-31 part 6, K1: the merge's third review, 5 findings, all fixed, each with its test. A restart that has nothing to start on waits, whether the build goes on or failed: the
  build is tried again by itself, the owner is told once, no try is counted. A board that cannot be read keeps no agent down. A report's rows of data are looked for outside hunks of code.
- 2026-12-31 part 6, K1: the merge's fourth review, 5 findings, all fixed, each with its test: after a whole restart every agent with no environment is waited for, whether its build
  goes on or failed, and one that then does not start is told to the owner; a report names no path after `file://` or a colon, no user with a hyphen, and no library
  asked for from a space, built or not; only a file of data (`kitreport.DATA`) is read for rows.
- 2026-12-31 part 6, K1: the merge's fifth review, 5 findings, all fixed, each with its test: a damaged record of the versions keeps nobody else down; where the packages come from
  (pip's index, a proxy, certificates) outlives the machine's start, in a file for the owner alone (`repair/watcher.env`); a report shows no path after a `>`, no path on a Windows
  drive and no row of somebody's data in a test's long string; no repair touches what the scan reads a secret with.
- 2026-12-31 part 6, K1: the merge's sixth review, 6 findings. `watcher.env` of the fifth is out again: a password in one more place was four of the six, and pip's own settings file does
  it (a limit in OPEN Q45). An agent whose record of versions cannot be read waits, its session open. The rest are limits of a scan that reads text: the second reader is now told
  to look for what the public may not see.
- 2026-12-31 part 6, K1: the merge's seventh review, 4 findings, all fixed, each with its test: a restart of the whole factory ends nothing while an agent at work could not be started
  again; the owner is told when a record is theirs to put right; a damaged board or record of versions holds no report back, and the status says why one waits; a
  data file is known by its name though a diff puts the time after it.
- 2026-12-31 part 6, K1: the merge's eighth review, 5 findings, all fixed, each with its test: whether each agent at work could be started again is asked before anybody waits, and
  again of all that are up before the first is ended; with a board that cannot be read an agent starts on what it ran on; a library's name with a dot is the same name; a report
  whose answer was lost says so.
- 2026-12-31 part 6, K1: the merge's ninth review, 3 findings, all fixed, each with its test: neither a `board.py` nor a `fleetfresh.py` that does not load keeps anybody down, and a
  restart that waits for an environment is looked at every 5 minutes, not at each turn.
- 2026-12-31 part 6, K1: the merge's tenth review, 2 findings, both fixed with a test: where `bin/versions.py` or `bin/spaces.py` does not load, a report waits to be judged and the
  millwright's commands go on.
- 2026-12-31 part 6, K1: the merge's eleventh review, 3 findings, all fixed, each with its test: a restart of the whole factory waits for an environment as an agent's does and the
  owner is told, a build that is not done after 12 looks (an hour) is told to the owner, and lines of a stylesheet are no rows of data.
- 2026-12-31 part 6, K1: the merge's twelfth review, 1 finding, fixed with its test: a restart that waits for an environment is not dropped because somebody types at one of its looks.
- 2026-12-31 part 6, K1: the merge's thirteenth review, 4 findings, all fixed, each with its test: a silent monitor drops no restart that waits, only a record that cannot be read is
  blamed on the record, an environment that factory.toml names is looked for before a session is ended, and no repair touches `bin/spaces.py`.
- 2026-12-31 part 6, K1: the merge's fourteenth review, 4 findings, all fixed, each with its test: conda alone says whether an environment that factory.toml names is there, the
  owner hears of each agent and reason once, a repair neither uses `config.tracker` or `config.versions` nor sets a name of `bin/spaces.py`, and the whole factory can be started
  again while `bin/fleetfresh.py` does not load.
- 2026-12-31 part 6, K1: the merge's fifteenth review, 3 findings, all fixed, each with its test: a report is refused for a Windows path or a share as code writes them and for the
  project's own environments and prefixes, and a restart of the whole factory whose agent lacks an environment once the turns have ended waits, as at the first look.
- 2026-12-31 part 6, K1: the merge's sixteenth review, 5 findings, all fixed, each with its test: a prefix is looked for as its word alone, a time's pattern is no Windows path, a
  report is refused for an agent's old names, and neither a `theloop.py` nor a `fleetfresh.py` that does not load keeps the factory or the monitor from being started again.
- 2026-12-31 part 6, K1: the merge's seventeenth review, 3 findings, all fixed, each with its test: a report is read once more with its strings' escapes taken as spaces, it is
  refused for the agents and repositories that only the board or a frozen mailbox still names, and a host is harmless whole or not at all.
- 2026-12-31 part 6, K1: the merge's eighteenth review, 4 findings, all fixed, each with its test: an inspector with a phase check comes up again though `bin/theloop.py` does not
  load, a diff whose headers hold a time is judged as any other, and a report is refused for a retired agent's mailbox and for a space that only the versions still name.
- 2026-12-31 part 6, K1: the merge's nineteenth review, 3 findings, all fixed, each with its test: a report is refused for the host of the owner's tracker and for every folder on
  the way to a repository, and an owner's `factory down` typed while a restart of the whole factory is looked at ends it.
- 2026-12-31 part 6, K1: the merge's twentieth review, 5 findings, all fixed, each with its test: a report is held against every key and text of `factory.toml`, not a list of some,
  and against each folder outside the project's own too; a server's address is matched as written, a script's line ends are no share, and conda's own failure is told as that.
- 2026-12-31 part 6, K1: the merge's twenty-first review, 3 findings, all fixed, each with its test: a report is refused for a server's name of one word, for each word of a name
  whatever sign stands beside it, and for a repository that only a signed version still names.
- 2026-12-31 part 6, K1: the merge's twenty-second review, 1 finding, fixed with its test: a server's name of one word is looked for as a word, not inside another.
- 2026-12-31 part 6, K1: the merge's twenty-third review, 3 findings, all fixed, each with its test: with the monitor switched off no restart waits for its word, every name of the
  project's is looked for inside a longer word too, and why a whole restart waits is on record with its end or not at all.
- 2026-12-31 part 6, K1: the merge's twenty-fourth review, 1 finding: `mcp.name` and the senders were looked for already, as every text of the settings is; each word of the
  monitor's title and a sender's name before its `*` are now too, with their test.
- 2026-12-31 part 6, K1: the merge's twenty-fifth review, 4 findings, all fixed, each with its test: each word of a text in the settings is looked for, and the tasks where the board
  keeps them; no session is ended while conda does not answer; a whole restart that waited for an environment is not dropped because somebody types once the turns have ended.
- 2026-12-31 part 6, K1: the merge's twenty-sixth review, 2 findings, both fixed, each with its test: an agent the owner stops while it is started again is no failure and no letter,
  and the variables that a path of `factory.toml` begins with are kept for the start after the machine's.
- 2026-12-31 part 6, K1: the merge's twenty-seventh review, 3 findings, all fixed, each with its test: an owner's down met at any step of a restart ends it with no letter, and the
  timer has the kept variables before it reads the settings, one that is a path by itself (`$VAULT`) too.
- 2026-12-31 part 6, K1: the merge's twenty-eighth review, 3 findings, all fixed, each with its test: a restart of the whole factory that waited is done once the machine's start
  brought it all back, every table of paths has its variables kept, and a monitor that fails to start is told as that whatever the owner stops meanwhile.
- 2026-12-31 part 6, K1: the merge's twenty-ninth review, 4 findings, all fixed, each with its test: the timer has its variables before it asks who calls it, a request that waited
  ends as the machine's start did, an agent the owner stops in a whole restart is no failure whatever its start says, and the monitor's socket is a path too.
- 2026-12-31 part 6, K1: `v2-dev` taken in with part 5 (pull requests 83 and 86). No desk is started while the kit starts the whole factory again; the desk, the owner's
  answers and the rulings (bin/desk.py, bin/owneranswers.py, bin/rulings.py) are off limits to a repair; a repair in factory_mcp/ starts the MCP server alone again, as the
  monitor reads nothing there now; a notice's uncut text is read beside a report's own, stricter reading. The full run on the commit before (277312ef): 11,738 run, 1 error
  (a start of an agent the settings do not name), 5 skipped; the error is mended.
- 2026-12-31 part 6, K1: the first review of that merge, 2 findings, both fixed, each with its test: while the whole factory is started again a desk that has said it is idle is
  still ended (none is started), so the wait for the turns under way ends; and the functions that write down the owner's answers (the board's, a gap's, a change order's, the
  dashboard's) and the letters' writer are off limits to a repair.
- 2026-12-31 part 6, K1: the second review of that merge, 5 findings, all fixed, each with its test: no repair changes code that acts in the owner's name (that says "owner",
  writes a letter by itself, or is what the owner's browser sends), and a page's script is judged by the whole function a change is in; a restart of the whole factory knows the
  desk's turn is over by its quiet pane.
- 2026-12-31 part 6, K1: the third review of that merge, 3 findings, all fixed by one simpler rule in place of the second review's reading of a script by its functions: the
  dashboard's files that take or send the owner's own word, and bin/presence.py, are off limits to a repair whole.
- 2026-12-31 part 6, K1: the fourth review of that merge, 3 findings, all fixed: the dashboard's pages are off limits to a repair whole, the drawing ones too, as every script of
  a page can send what the owner's browser may send; and so is code that says a change order is the owner's.
- 2026-12-31 part 6, K1: the fifth review of that merge, 2 findings, both fixed, each with its test: no other file is made to call a module that acts for the owner (one list, held
  to `NEVER` by its test); an agent the kit starts for one job is never kept up, the floor pass on or off.
- 2026-12-31 part 6, K1: the sixth review of that merge, 4 findings, all fixed, each with its test: code that files a letter by the kit's own filer, calls what signs a device in or
  files the owner's letters, and what starts the monitor (monitor/tools/) are off limits to a repair; with the floor pass off a trade that does not stand is kept up as before.
- 2026-12-31 part 6, K1: the seventh review of that merge, 1 finding, fixed with its test: what a bare `factory up` starts is what a restart brings back, by one rule for both; with
  the floor pass off that is every agent but the desk, which `factory up` no longer starts with nothing to do.
- 2026-12-31 part 6, K1: the eighth review of that merge, 2 findings, both fixed, each with its test: bin/monitorwatch.py, which starts the monitor, is off limits to a repair; and
  an ordinary function is no longer refused for a word it shares with the list (the monitor's history, a file named in a comment).
- 2026-12-31 part 6, K1: the ninth review of that merge, 1 small finding, fixed with its test: what writes down the owner's approval of a phase's lists, and their signature of a
  phase, is off limits to a repair.
- 2026-12-31 part 6, K1: the full run on that merge failed one test: the desk's quiet pane (`restarts.with_desk`) is a clock the list of clocks a halt does not stretch had no word of. It
  is listed, with why: it tells whether a turn is over now, and waits for nothing. No code changed.
- 2026-12-31 part 6, K1: PRs 87 (own copies and merging) and 88 (the push) taken in from `v2-dev`. A repair touches neither the merges, the copies, the pushes nor the helper that runs as root (3 tests failing
  before); under a shut gate the watcher pushes what was merged inside its turn's lock; `how-the-factory-works.md` says the millwright's part in 6 words fewer, to stay under its cap. The fence's suite: 3,981 checks.
- 2026-12-31 part 6, K1: the first review of that merge, 5 findings, all fixed, 13 checks of 7 tests failing on the code before. The push helper refuses a repair's tests, which it tells by their callers' environment, and a
  repair's test names neither `sudo` nor the helper. No merge and no push begins while the kit's files change, and each reads every module it can come to as it begins (`restarts.read_whole`), so none runs on a file still
  under test, nor half on older ones. What the merges and pushes go by is off limits to a repair, `inspections.py` and `housekeep.py` too, as is setting anything in `copies`. The timer that brings the factory back after
  the machine stopped keeps the proxy and the certificates the owner's shell had, except a proxy with a password in it: that one is the owner's to set where the machine starts.
- 2026-12-31 part 6, K1: the second review of that merge, 7 findings, all fixed, 12 checks of 7 tests failing on the code before. Off limits to a repair too: what makes an order confirmed (`board.MOVES` and what asks it) and
  `testing/`, which says of every suite whether it passed. The push helper tells a repair's tests by the process that runs them, which what a test leaves behind comes back to, and goes on where root may not read another's
  environment. A kit that cannot be made whole is on Health as what the merges and pushes wait for. No proxy with an `@` in it is kept. A merge and a push read the hooks' and the monitor's modules as they begin too.
- 2026-12-31 part 6, K1: the third review of that merge, 2 findings, both fixed, 2 tests failing on the code before. That no merge and no push can begin on a kit that cannot be read is one red finding of its own on Health, no
  push that failed: each goes at once when the kit is whole again. `testtags.py` and `specreqs.py`, which say whether an order took out tests it may not, are off limits to a repair.
- 2026-12-31 part 6, K1: the fourth review of that merge, 4 findings, all fixed, 5 checks of 4 tests failing on the code before. An error with no words is no leave to begin a merge; its finding is cleared under a shut gate too;
  a file dated in the future (a clock put back) keeps no merge waiting; the list of the spec's pages (`changeorder.spec_pages`) is off limits to a repair.
- 2026-12-31 part 6, K1: the fifth review of that merge, 1 finding, fixed, its test failing on the code before: whether a file of the kit changed is asked from when the merge's process began, before it read any.
- 2027-01-01 part 6, K1: `v2-dev` taken in with the whole of part 4 (pull requests 89 to 92), 12 files in conflict, each side's rules kept. A room that is down is the watcher's own (`bin/roomwatch.py`), so the millwright has no letter of it from
  `restarts.tell_down`; `seats.py`, `supply.py` and `roomwatch.py`, which hold the places' limit and start a room again, are off limits to a repair.
- 2027-01-01 part 6, K1: the first review of the merge with part 4, 5 findings, all fixed, 11 checks of 6 tests failing on the code before. No subagent starts while the kit waits to start the whole factory again; a room started again by the kit is told where each order's
  copy is; one the watcher could not bring back may be asked for again, and one the watcher cannot start is the millwright's to hear of; the places' count and settings are off limits to a repair in any file.
- 2027-01-01 part 6, K1: the second review of the merge with part 4, 5 findings, all fixed, 7 checks of 5 tests failing on the code before. A whole restart waits for a subagent the monitor forgot; a room given up on that works again, or that its owner reads, is not
  restarted by a request; the millwright hears of a room that is down when the watcher's rooms' pass does not run or fails at it; no housekeeping starts in a whole restart; the places' files cannot be taken in under another name by a repair. 380 tests of 12 files pass.
- 2027-01-01 part 6, K1: the third review of the merge with part 4, 5 findings, all fixed, 4 checks of 3 tests failing on the code before. That a room works after all is told by a subagent that runs or a tool used since, not by a server it left running or a count
  nobody can read; a whole restart waits for a command an agent's own session runs, up to `repair.settle_minutes`, and not for a subagent that is over; the places' count cannot be taken in under another name by a repair, wherever it stands in the line.
- 2027-01-01 part 6, K1: the fourth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. A room given up on that waits at a permission prompt, or whose call is under way, is not restarted by a request; a whole restart waits
  for the second reader of a repair filed within `repair.settle_minutes`. 219 tests of 6 files pass.
- 2027-01-01 part 6, K1: the fifth review of the merge with part 4, 3 findings, all fixed, 2 tests failing on the code before. Whether a room given up on works after all is now read by the rooms' pass's own rules (`roomwatch.goes_on`): a subagent in a long command and a
  call the monitor has forgotten count. A room that is down with a terminal left open on it is the millwright's to hear of after five minutes. 222 tests of 7 files pass.
- 2027-01-01 part 6, K1: the sixth review of the merge with part 4, 1 finding, fixed, 1 test failing on the code before. An agent whose claude has ended while a terminal is attached to its session is not restarted by a request until that is closed, as `factory-up` has
  it: its owner may be reading why it ended. 220 tests of 6 files pass.
- 2027-01-01 part 6, K1: the seventh review of the merge with part 4, 4 findings, all fixed, 2 tests failing on the code before. That a terminal open on a session whose claude has ended holds a restart up is kept to rooms, which the watcher starts once it is closed, and
  holds for a restart of the whole factory too; an agent told of an order whose pick the restart refused is told of it in its new session. 222 tests of 6 files pass.
- 2027-01-01 part 6, K1: the eighth review of the merge with part 4, 4 findings, all fixed, 3 tests failing on the code before. A room in line for a place and an inspector whose checker runs are not down; an agent whose pick a whole restart refused is told of it again
  however that restart ended, by a mark the loop's pass takes up; where the places' count cannot be read, a whole restart waits for every room and inspector, up to `repair.settle_minutes`. 315 tests of 10 files pass.
- 2027-01-01 part 6, K1: the ninth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. What a session ended by a whole restart had been told, its new one is told, an inspector's report too; standing in line for a place speaks for
  a room given up on only when it ended its turn since and is not silent. 316 tests of 10 files pass.
- 2027-01-01 part 6, K1: the tenth review of the merge with part 4, 1 finding, fixed, 1 test failing on the code before. Every session the kit's own worker starts, one agent alone or after a reboot too, is told what the one before it was told. 316 tests of 10 files pass.
- 2027-01-01 part 6, K1: the eleventh review of the merge with part 4, 1 finding, fixed, 1 test failing on the code before. After a long halt or shut gate, a room that is down is the millwright's to hear of within 20 minutes of the rooms' pass's last run. 316 tests of 10 files pass.
- 2027-01-01 part 6, K1: the twelfth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. No room is restarted by a request while its owner has it open, whatever is wrong with it; one failed look at an idle room that is down is
  forgotten at the next. 317 tests of 10 files pass.
- 2027-01-01 part 6, K1: the thirteenth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. The rooms' pass does not end a session just started for what the one before it did; a subagent whose start was not heard is looked at
  again once it is known, so a whole restart does not wait for one that is over. 318 tests of 10 files pass.
- 2027-01-01 part 6, K1: the fourteenth review of the merge with part 4, 1 finding, fixed, 1 test failing on the code before. How long a room's session stood still is forgotten with that session, so a new one the millwright had started is not ended for it. 319 tests of 10 files pass.
- 2027-01-01 part 6, K1: the fifteenth review of the merge with part 4, 1 finding, fixed, 1 test failing on the code before. An agent its owner took down while a whole restart waited is told again only once its owner has started it, so the loop does not start it for an order it
  knew of. 319 tests of 10 files pass.
- 2027-01-01 part 6, K1: the sixteenth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. A room given up on that a later try brought up has ten minutes to show what it does before a request may restart it; where subagents are not
  counted (`places.most = 0`) or the count is not read, a whole restart waits for the rooms with an order picked and for an inspector with a report to rule on. 319 tests of 10 files pass.
- 2027-01-01 part 6, K1: the seventeenth review of the merge with part 4, 2 findings, both fixed, 2 tests failing on the code before. With `places.most = 0` no subagent starts either while a whole restart waits; where there is no count to go by, a room or an inspector under
  whose session a command runs is not taken for one that stopped. 319 tests of 10 files and the count's 85 pass.
- 2027-01-01 part 6, K1: the eighteenth review of the merge with part 4, 2 findings, both fixed, 1 test failing on the code before. An agent whose subagent was refused for a whole restart is told of its work again once that is over, as one whose pick was; with
  `places.most = 0` a subagent that has ended is not set to work again meanwhile either. The count's 85 tests pass.
- 2027-01-01 part 6, K1: the nineteenth review of the merge with part 4 came back clear. The full run on that commit: 12,753 run, 12,747 passed, 1 failed, 5 skipped: three waits of the eighteen rounds (a room's ten minutes, its last tool, a repair's second reader) went by the
  wall clock; they leave a halt out now, as every wait of the kit's does.
- 2026-12-31 part 6, K2: K1 as it now stands taken in, with parts 1 (whole), 2 (spaces, versions) and 5; sixteen files conflicted. A room's environment is made by `factory-up envs
  --create` alone, which builds a half made one again, and read back by `versions.py built`; one the owner names needs a Python in it, no longer a mark. `together`, `reach` and `reachcheck`
  are among the modules no repair may call. A first install's restore point is made under the versions' lock. The example plan names `[tracker]` again. Fence suite 4,143.
- 2026-12-31 part 6, K2: `method/how-the-factory-works.md` was 55 words over its limit with every part in it: the rule on closed paths is shorter, and four lines beside it. 1,994 words.
- 2026-12-30 part 6, K3 built: `bin/takein.py` reads an older factory's vault from its last commit, takes in its spec with its history, renames phases and goals, records
  every requirement and old tag, counts everything there by what became of it, and runs each space's suite once (`testing/factory_outcomes.py`).
  `factory board before` reads what stayed. The plan's `[take_in]` and two steps of the list, `intake` and `suites`. 29 new tests, a module that was not there before.
- 2026-12-30 part 6, K3, review 1: 15 findings, all fixed, 13 new tests, 5 new fence checks. `factory board before` is anyone's to read through the fence too; a task whose orders
  are over and which is not done goes to the planner; a shallow clone, a vault with no Conformance folder and a page that is no text stop the plan; what a merged
  task builds counts; the pictures the pages show come in; a goal renamed later takes its old tags along; suites are read right under
  pytest-xdist, in several folders, past a limit, and where a test starts pytest itself.
- 2026-12-30 part 6, K3, review 2: 13 findings, all fixed, 13 new tests. A suite is run only on its branch as committed, in the room's environment as `factory-up` makes
  it, and says each test as it ends; a halt ends the suites; a waiting change of the spec, a requirement that was failing and a task that only speaks of a merge
  go to the planner; what the vault's check proved stays proven; pictures of pages changed by hand come in or are named; `before` finds a page by its title and
  shows no agent's own page.
- 2026-12-30 part 6, K3, review 3: 13 findings, all fixed, 9 new tests. The kit's plugin is found past a `PYTHONPATH` of the project's own; code in no commit holds a suite and
  the kit's own line on a `CLAUDE.md` does not; what a suite leaves running is ended; a run that breaks off is one thing to sort; punch-list tasks, and those that
  name a built section's requirement, go to the planner; a question a provisional decision settles comes in with it; a page of the new vault is never written over.
- 2026-12-30 part 6, K3, review 4: 15 findings, all fixed, 7 new tests and more checks in others. The older factory's own commits make no spec job; a goal signed off there keeps its state, and what its tests say here
  counts; an unfinished goal keeps its setup steps and its prose; a requirement sent on from a done task, and one reworded by hand, go to the planner; a suite that was held is
  run once it is mended; a list with no space at all ends; the command says what is taken in, and refuses an empty `[take_in]`.
- 2026-12-30 part 6, K3, review 5: 7 findings, all fixed, each with its test. An order that went back to open or ended withdrawn counts as begun; a task carried on with no requirement
  named goes to the planner; the vault's own check that was failing is the vault's to settle; tags are read as each test runs; the older factory's change orders
  are not this one's; the older tests keep what they proved where a hand reworded it; a pytest that a test starts on files of its own counts for nothing.
- 2026-12-30 part 6, K3, review 6: 7 findings, all fixed, each with its test. Questions and decisions in no commit come in together; a goal signed off there is not undone by a test
  that is skipped; any suite that did not run to its end is run when the step is asked for again; the kit's own files in a space hold nothing; a task that says
  itself that it had begun, and a change of the spec written as prose, go to the planner; an order only held behind another had not begun.
- 2026-12-30 part 6, K3, review 7: 6 findings, all fixed, each with its test. An intake stopped as git writes its list goes on whole; a file's name that is no text stops nothing; a goal's
  requirement keeps its `check::` line; a page moved by hand comes in once; a picture in a table is found; the owner's `factory down` ends the suites.
- 2026-12-30 part 6, K3, review 8: 8 findings, all fixed, each with its test. A deleted page is taken for a moved one only by its name or most of its blocks; a page written in part is
  written again; a section a finished task built and the vault had not marked goes to the vault's list; what a finished task left failing or waiting on the owner's run
  goes to the planner; a picture changed by hand is named; a halt ends the suite that runs.
- 2026-12-30 part 6, K3, review 9: 6 findings, all fixed, each with its test. A requirement is proven only once every test of it was run; a requirement's line written by hand is read,
  and a result of nothing on the board goes to the vault's list; `[take_in]` added past its step is refused; files a page links to at a page, and ignored ones, are found
  or named; a page moved and reworded by hand keeps what its tests proved.
- 2026-12-30 part 6, K3, review 10: 6 findings, all fixed, each with its test. Whether a run came to its end is what pytest says, not the command around it (`make` ends with 2); a tagged
  test that was not run, for whatever reason, keeps its requirement not proven; `[take_in]` may be added until its step; a requirement that names two of the
  spec's, one of them gone, is the vault's too; a goal's own requirement proves the spec's it names; setup steps below a goal's requirements come in.
- 2026-12-30 part 6, K3, review 11: 3 findings, all fixed, each with its test. A test is named by its file from the space's folder, whatever pytest takes for its root, and by where it is
  written, a base class's file too; a section is said to be built only once every task its line names is done.
- 2026-12-30 part 6, K3, review 12: 8 findings, all fixed, each with its test. The run itself says which tagged tests it found and left out, so no class, no inherited test and no computed
  tag is taken for one that ran; every requirement with a test left out is named under its suite; a task about two sections touches both; `[take_in]` reaches the list
  before the plan is kept; an unfinished goal comes in unreviewed. The suites' tests stand in a file of their own.
- 2026-12-31 part 6, K3, review 13: 5 findings, all fixed, each with its test. A change that a finished task built and the page still keeps in its callout goes to the vault to fold in,
  where the callout names that task (one that names a change order does not say: the planner's item names the finished tasks on its line); a test may patch `open` without
  breaking the run; an `@` in a folder's name is no group; `[take_in] vault` may be put right until the project is taken in; a task left under a goal signed off is the planner's.
- 2026-12-31 part 6, K4: the sorting (`bin/sorting.py`, `factory board sort`, `Board/record/sorted.json`, `Board/Sorted.md`), the planner's first job of it (`floor.sorting_jobs`), `sign`
  refusing to open a phase while anything is left, and `factory check start` (`bin/startcheck.py`), whose page the millwright's last letter carries and whose short form the tracker gets.
  The choices are in OPEN.md, Q45. 15 tests, none of which loads on the code before. Shared files: `bin/board.py` (its command, `sign`), `bin/floor.py` (the planner's jobs), `bin/closing.py`
  (`planned_goals`), `hooks/factory_config.py` (`board.may`).
- 2026-12-31 part 6, K2: the merge's first review, 5 findings where the parts meet, all fixed, each test failing first: the desk is asked its own command by the step `fences`, as it may open
  no file; the timer is given the variables that a plan's paths begin with; an environment a room names is read back where conda has it; the first room asked for has the time of all that
  lack an environment, as they are built together; a tools folder behind a variable is refused.
- 2026-12-31 part 6, K2: the merge's second review, 5 findings, all fixed, each test failing first: a closed path, or a neighbouring factory's folder, behind a variable that is not
  set here is an error and no folder of that name, and a plan is refused beside such a neighbour; an environment another factory built is known by its number too; one that a room names is
  asked for as a start asks for it; the timer keeps the variables of `[reach]`.
- 2026-12-31 part 6, K2: the merge's third review, 2 findings and a limit. A plan writes out every folder of its own, since no neighbour's fence could tell where one behind a variable is; a room's
  environment has the time `bin/versions.py` gives it. The limit, now said in OPEN Q45: of a neighbour whose `factory.toml` does not parse only the folder is closed.
- 2026-12-31 part 6, K2: the merge's fourth review, 5 findings. A repair asks whether a step is at work before its suites, not only after; a report is held against the names of the machine's
  other factories; a room whose environment a later room's ask built is asked once more before the step fails; the MCP server serves nothing that `[reach] closed` holds, in a file root or the
  vault, and a root inside one is refused; a closed path with a wildcard is refused, unless a folder has that very name.
- 2026-12-31 part 6, K2: the merge's fifth review, 9 findings. The MCP server asks `hooks/reach.py` at each call what is closed to the project it is asked about, other factories included, and serves
  no file while that cannot be told; nothing in the mail folder can be closed; `*` and `?` are refused in a closed path, brackets are letters. A report is held against every text of a neighbour's
  settings, and waits while they cannot be read. `$'...'` is read as the path in it. Of two environments of one name the one conda would take is looked at. A plan is asked what the installer refuses
  in the settings (`fleetkit.settings_refusals`, `same_seal`).
- 2026-12-31 part 6, K2: the merge's sixth review, 8 findings. A closed folder with a blank, a bracket or a brace in its name is looked for as that name, wherever a variable or a loop gives it
  (`reach.odd_name`); `$'...'` in the middle of a word is read too; the Glob tool's pattern is followed through a link before its `**`; a pattern in `[reach] closed` that matches something on the
  disk is refused, and one that names a folder not there is a name; a neighbour whose settings file is gone holds no report up; a room the kit made an environment for is looked at in that folder.
- 2026-12-31 part 6, K2: the merge's seventh review, 5 findings. One rule in place of the sixth's for odd names: a text is judged once more with each closed folder's odd name written as one plain word
  (`reach.Plainly`), in the fence and in `factory check reach`, and a test holds every such name to the answer a plain name gets. A folder with brackets that a search starts from is no pattern; a
  range, `{1..3}`, in `[reach] closed` that matches something is refused as a pattern is.
- 2026-12-31 part 6, K2: the merge's eighth review, 3 findings. While a text with odd names in it is judged, the disk is asked by the real ones (`reach.Disk`), so a search down, a link and a
  wildcard there are seen as beside a plain name; a folder with brackets that a command runs in is no pattern (`reach.pattern_from`); the owner's cron lines are read by the same rule.
- 2026-12-31 part 6, K2: the merge's ninth review, 5 findings. The text is judged by plain words too where only the home folder or the one it runs in has an odd name; a cron line that names a room is
  judged as a command run there, ports and relative paths included; `$(HOME)` of a Makefile and a `%20` in an address are read.
- 2026-12-31 part 6, K2: the merge's tenth review, 5 findings. A cron line is read from the home folder, where cron starts it, and names a room by a link or a relative path too; the plain words take in
  the names of the home folder and of where a command runs; a `file://` address of a plan is read as git reads it; git's name and its address are each filled in where the owner has none.
- 2026-12-31 part 6, K2: the merge's eleventh review, 1 finding. A cron line that begins with a `cd` is judged from the folder it goes to alone (`reachcheck.started_in`), not from the home folder too.
- 2026-12-31 part 6, K3 and K4 together, review 1: 10 findings, all fixed, 11 new tests failing on the code before and 2 fence checks. A goal a job planned stays planned when more is sorted into it
  (`sorted.json` keeps those goals), also where that job had nothing to file; nothing goes into a goal signed off or a phase closed; a task merged, moved, renamed or dropped takes what it took up with it, and
  Board/Sorted.md says so; that page's rows are outside the cap; `factory board sort` alone is anyone's to read; `factory step suites` runs after the list is done; requirements of goals signed off there with
  no test are counted apart; the tracker's "ready to start" is sent from the list's last step and comes down once the watcher runs.
- 2026-12-31 part 6, K3 and K4 together, review 2: 6 findings, all fixed, 8 new tests failing on the code before. A goal that a spec job, or a session cut short, planned stays planned when something is sorted
  into its task, and a task carried in from a closed phase counts for the phase it is in; nothing goes into a task the vault is asked to drop; once every older task that held a requirement is closed, its tests
  here say whether it is proven (put back, it is held again); `Board/Sorted.md` holds no links of older titles; a suite whose folder went to another commit, or was changed while the factory runs, proves nothing.
- 2026-12-31 part 6, K3 and K4 together, review 3: 3 findings, all fixed, 3 new tests failing on the code before. A test that fails here is told beside the older task that names its requirement too, and the
  requirement joins the list by itself once that task is closed; a task dropped holds no requirement of what it took up; a requirement proven at the take-in stays so when the only task that listed it is dropped.
- 2026-12-31 part 6, K3 and K4 together, review 4: 4 findings, all fixed, 4 tests failing on the code before. What a failing test says goes on its own item whatever leaves the list meanwhile (it stopped the
  step); a suite held the next time keeps what it proved; a requirement of a task moved is still to be built; nothing is sorted into a task done with no order.
- 2026-12-31 part 6, K3 and K4 together, review 5: 4 findings, all fixed, 5 tests failing on the code before. A suite sorted once is asked of again only where its run ends another way, not where its last lines
  differ; a change closed frees its requirements as an older task does; an item whose task was closed with no order is shown as closed; the vault has one letter of what only it can settle, and
  `factory board before` lists it.
- 2026-12-31 part 6, K3 and K4 together, review 6: 4 findings, all fixed, 4 tests failing on the code before. One rule for what a closed item leaves: a requirement is proven by its tests here only where the spec
  keeps no unbuilt change of it, and else is on the list by itself if the older factory had it proven, a test here says why not, or its change went with the task; a task closed with no order proves and
  disproves nothing; a task taken up again is shown so.
- 2026-12-31 part 6, K3 and K4 together, review 7: 7 findings, all fixed, 9 tests failing on the code before. Four were of one kind, so the patches of reviews 2 to 6 there gave way to one shape: a requirement an
  unfinished older task names keeps how it stands without that task (`free`), judged as any other's is, and shows that once the task is closed (a test holds the two to the same answer, both ways). A suite waits
  again when a later run leaves another requirement unproven; no spec job plans a phase before the sorting; the sorting counts with the planner's spec model on the monitor; a computed tag is read from the run.
- 2026-12-31 part 6, K3 and K4 together, review 8: 7 findings, all fixed, 7 tests failing on the code before. A test that fails anew asks again of a change, or a task taken up, that was sorted; what a held
  suite did not come to is that suite's one item also once an older task is closed; an older task says nothing more once what took it up is done; a change in prose is of its whole section; a row taken off the
  page of old tags counts no more; an intake that goes on with the commit it joined reads nothing later.
- 2026-12-31 part 6, K3 and K4 together, review 9: 5 findings, all fixed, 7 tests failing on the code before (one of them the older test of the job's name). What a sorted suite was about is written down as it was then; the sorting job's name says which are left,
  not only how many; an intake that goes on with the commit it joined leaves out, and names, what was proven there later; a test left out beside one that passed is that suite's one item beside an older task
  too; a phase whose goals were all signed off there is not the one the owner is told to open.
- 2026-12-31 part 6, K3 and K4 together, review 10: 3 findings, all fixed, 3 tests failing on the code before. An intake that goes on with the commit it joined keeps what the inspector wrote after that commit of a task that was done by
  then; a task closed with no order and given one after all holds what it took up again; the monitor counts a goal signed off in the older factory as planned, and a phase of such goals alone as finished.
- 2026-12-31 part 6, K3 and K4 together, review 11: 5 findings, all fixed, 5 tests failing on the code before. Whether an older task's work was done is asked in one place (`Intake.over`: a merged one's by the task it went into), for a note
  written later and for the page of the spec that names it, and a note of later work that is half written stops nothing. Why nobody did a task's work is a field of the task that goes with its state (`nobody`), no line of its log. The page
  of what was sorted follows a suite that is run again.
- 2026-12-31 part 6, K3 and K4 together, review 12: 3 findings, all fixed, 3 tests failing on the code before. The starting line's suites run as a space's own code (`bin/spacecode.py`): nobody in the factory, and nothing they detach outlives them; a
  section is built by the task a merged one went into; an order the planner adds to a task closed with no order says on the page of what was sorted that it is worked again.
- 2026-12-31 part 6, K4: the watcher's turn at rest opened `before.json` in a factory that took no project in (`test_v20_1_floor_reads` failed on this branch); it looks whether the file is there first.
- 2026-12-31 part 6, K3 and K4 together, review 13: 3 findings, all fixed, tests failing on the code before. `bin/spacecode.py` lets go of what a suite detached as soon as it ends, so a test that waits for it to be gone sees it go; a dropped older
  task, or one merged into it, built nothing, though its record reads done; a task closed in the command that gives it to another agent changes the page of what was sorted, and what it held, as any other does.
- 2026-12-31 part 6, K3, joint review 14: 3 findings, all fixed, tests failing on the code before. All of the last round's `dropped`: a section waits for the task one on its line was merged into; a dropped task's own requirements ask nothing of the
  vault or the planner; what it had proven is kept when an intake goes on after a later commit.
- 2026-12-31 part 6, K3, joint review 15: 2 findings, both fixed, a test failing on the code before: a dropped older task's failure, and what a goal carried on from it, say nothing against what another task proved, and put nothing on the planner's list.
- 2026-12-31 part 6, K3, joint review 16: 3 findings, all fixed, tests failing on the code before. What a goal carried on from a task merged into a finished one goes to the planner; a built change is proven by the note of a task merged into the one
  that built it; a dropped task's failure is silent only where another task proved the requirement (the round before silenced it everywhere).
- 2027-01-01 part 6, K3, joint review 17: 3 findings, all fixed, tests failing on the code before. What was carried from a task and proven by another asks for nothing; an old failure of words that a built change replaced, or took out, is no reason
  any more; a change in prose waits for its whole section where one of its requirements was reworded by hand too.
- 2027-01-01 part 6, K3, joint review 18: 5 findings, all fixed, tests failing on the code before. One rule each for the two questions the last rounds answered case by case. `took_over`: an old failure, or what was carried on, is settled by the
  task it was merged into or one of the goal it was sent to, and by no older proof. `of_new_words`: a built change is judged by the tasks of its own callout, by later ones of their list, and, where it added the requirement, by all; a failure
  that cannot be placed counts, a proof that cannot be placed does not. An item gives each reason of its requirements.
- 2027-01-01 part 6, K3, joint review 19: 5 findings, all fixed, tests failing on the code before. What came first is read from the orders' times (`began`, `ended`) and the day a goal was signed off, no longer from a goal's name or a task's number;
  where the board does not say, it goes to the planner. Any task on the way of its merges may have proven it, and the last of two callouts that change one requirement gives it its words.
- 2027-01-01 part 6, K3, joint review 20: 4 findings, all fixed, tests failing on the code before. The times count for merged tasks too: a proof that ended before the failure settles nothing, and one that ended before a change was begun is of the old
  words; a task that went on beside the builder proves nothing of the new ones; the vault's own mark after a task (`built`) is none of its orders.
- 2027-01-01 part 6, K3 and K4, joint review 21: 4 findings, all fixed, tests failing on the code before. An order withdrawn with no pick written down dates nothing; a merged task's failure is settled only where both times are known; each task a
  change's builder was merged into built the change too; the planner's charter has the sorting job and `sort`.
- 2027-01-01 part 6, K3, joint review 22: 5 findings, all of what four rounds had added to tell which older result came first. That is one rule now, which can only err towards the planner: a proof is as old as its task's first pick, a failure and a
  builder as young as their last end, and a merge settles nothing by itself. Tests failing on the code before.
- 2027-01-01 part 6, K3, joint review 23: 3 findings, all fixed, tests failing on the code before. A change is built by each task its builders went into, so a proof from before the last of them ended is of the old words; two older tasks merged into
  each other no longer end the intake in an error; a test with subtests is as good as the worst of them, and passes only when it has ended.
- 2027-01-01 part 6, K3, joint review 24: 3 findings, all fixed, tests failing on the code before. A requirement that a hand moved to another page is held against its committed words wherever they stood, and one whose callout a hand folded in waits as
  a reworded one does; a built change is proven by a task its callout does not name only where every other builder had ended first.
- 2027-01-01 part 6, K3, joint review 25: 5 findings, all fixed, tests failing on the code before. A requirement on two pages is read as the hand left it; a change folded in by hand waits still, one in prose too; what a built change took out is
  proven by no test, and its tests left behind are the planner's; a proof that a finished task replaced counts for nothing; and the older words of a moved or folded requirement are found, so a tests order may change its older test.
- 2027-01-01 part 6, K3, joint review 26: 5 findings, all fixed, tests failing on the code before. A test of words that were changed or replaced since proves nothing here either (`stale`); an older task's `builds` finds a section that a hand took to
  another page; a change in prose holds its section beside one of a requirement; a test left behind of what a change took out is named though it did not run.
- 2027-01-01 part 6, K3, joint review 27: 9 findings, all fixed, tests failing on the code before. One rule for a change in prose: it holds its section, by the section's name on whatever page, until the tasks of its own callout built it, and a hand
  that folds it in, copies the page or writes another state builds nothing. An older task holds its section's requirements on every page; a pass here settles no failure of another older task; a tag that is another requirement's name now proves
  nothing; a `builds` with no section is no error; and the older words of a built change are found once it is folded in.
- 2027-01-01 part 6, K3, joint review 28: 5 findings, all fixed, tests failing on the code before. A change in prose holds a section that a hand called planned too; two committed pages with one section's name are two sections, and only what a hand
  took to another page is one on both; every older tag that is another requirement's name now proves nothing; an unfinished task's failure goes with it; the words of a requirement that a callout added are found.
- 2027-01-01 part 6, K3, joint review 29: 5 findings, all fixed, tests failing on the code before. What an unfinished task failed is no part of how its requirement stands without it; a section is one on two pages only where a hand took it there; an
  item names each page with a change that waits; the older words of a built change are looked for only where a test of them is left; and a result whose line is off the older board keeps its tag from proving another requirement.
- 2027-01-01 part 6, K3, joint review 30: 7 findings, all fixed, tests failing on the code before. Five were about a spec arranged anew by hand in no commit, which the last rounds had patched case by case: one rule stands in their place (OPEN Q45).
  New words of a requirement still come in as they read; a section, a requirement or a pending change that a hand moved, added or took away stops the plan, which names the page. A spec page that is a link stops it too. A task about a page
  with another name now holds each section of that name; a line in a block of code begins no section; an older requirement to be sorted has a kind of its own, so it never shares a name with one of the spec's.
- 2027-01-01 part 6, K3 and K4, joint review 31: 7 findings, all fixed, tests failing on the code before. Whether a hand arranged the spec anew is read as the spec itself is read, headings too; every link among the spec's pages and decisions stops the plan; a
  task about one of several sections settles the change of none; what was carried on is settled by finished work alone; a requirement on a page without its section is of that section everywhere; a line with a path of this machine stays off the
  owner's tracker and the rest of the notice goes up.
- 2027-01-01 part 6, K3 and K4, joint review 32: 5 findings, all fixed, tests failing on the code before. A pending change counts for the section of each requirement it names, and one in prose under a heading with no state line for each section of its page; a change in
  prose is always on the planner's list unless a task builds its section; a `Specs` or `Decisions` folder that is a link or a repository of its own stops the plan; what a suite printed stays off the owner's tracker; and a test is told from
  one of the same name in another class.
- 2027-01-01 part 6, K3, joint review 33: 3 findings, all fixed, tests failing on the code before. A pending change is of the section it stands in and of each requirement it names, on whatever page; one that stands in no section builds nothing of its page's
  sections, holds them back while it is not built, and is on the planner's list by its page's name where the page has none to hold.
- 2027-01-01 part 6, K3, joint review 34: 5 findings, all fixed, tests failing on the code before. A change kept on another page than its requirement stops the plan, as no reader of the spec puts the two together (three of the five came of trying to); a change in
  no section holds its page's built changes back too; and the item of a task that builds a section's change names every requirement it holds.
- 2027-01-01 part 6, K3, joint review 35: 7 findings, all fixed, tests failing on the code before. Each older test that proved a requirement is asked for here; what fails there is settled by no later proof, as when it began to fail nobody wrote down; an order written
  after its task was done keeps the task unfinished; a finished task with no result of a requirement is asked about; a requirement in no section is held back by a change in none, and a built one of those is the vault's to fold in; a link in no
  commit stops the plan.
- 2027-01-01 part 6, K3, joint review 36: 6 findings, all fixed, tests failing on the code before. A later finished task with no result of a requirement is asked about beside an older proof too; a change holds back what stands beside it, whatever its name; a task
  with an order that goes on is not merged yet; a link on the disk in the place of a committed page, or of the glossary, stops the plan; a goal not signed off keeps every line under its requirements but `met::`; an item's name has single spaces.
- 2027-01-01 part 6, K3, joint review 37: 7 findings, all fixed, tests failing on the code before. What a goal's own test proved counts as proven for the tasks about it; a result in another task's note counts for its requirement, the worst one; a finished task
  with no result that was replaced since is asked about; a task that names no requirement of a planned section holds what is proven of it; a change of a section with no requirement is always on the list; a goal's kept lines break no link and
  name no block twice.
- 2027-01-01 part 6, K3, joint review 38: 4 findings, all fixed, tests failing on the code before. An unfinished task holds what is proven of each section that it builds or whose line names it, unless it names a requirement there; one that replaces a goal's own
  requirement holds that and the spec's; a goal's `spec::` line keeps its links whole.
- 2027-01-01 part 6, K3, joint review 39: 2 findings, both fixed, tests failing on the code before. A task that replaces a goal's own requirement no longer breaks the plan; two conformance notes of one task, or two rows of one requirement, that differ
  stop it and are named.
- 2027-01-01 part 6, K3, joint review 40: 5 findings, all fixed, tests failing on the code before. A row `replaced by` another is settled only for the requirements that one, or what replaced it, proved; one that stands in another task's note outweighs a passing row, and
  no proof settles a result from such a note by its time; a conformance note put away deeper than one folder is not read, as the older factory read none; a test counts as passed once its clean-up is over.
- 2027-01-01 part 6, K3, joint review 41: 4 findings, all fixed, tests failing on the code before. One rule for a result in another task's note: it holds the requirement back, whatever its own note says, and proves nothing of it. What was replaced is settled by the
  very requirement that replaced it, not by its task; and where nothing proved it since, no older test that passes here settles it.
- 2027-01-01 part 6, K3, joint review 42: 2 findings, both fixed, tests failing on the code before. An unfinished task about a requirement that a finished one worked on, proven or not, goes to the planner; a suite whose folder holds any file in no commit is not run, and
  Python its repository ignores is named.
- 2027-01-01 part 6, K3, joint review 43: 6 findings, all fixed, tests failing on the code before. A suite sees what its room sees: none of the user's packages where the room has an environment, and the kit's own environment by its folder; a file name that is no text stops
  no suite; a repository or a linked folder that is ignored is named; a test left out counts against the vault's own check too; an unfinished task of a section that a finished one worked on, and does not say of which requirement, goes to the planner.
- 2027-01-01 part 6, K3, joint review 44: 4 findings, all fixed, tests failing on the code before. A finished task says what it built of a section only where it names a requirement of it, and a task that names one of a section so worked on goes to the planner wherever it
  builds; a suite is held for a change inside a submodule, and for one that git was told not to look at.
- 2027-01-01 part 6, K3, joint review 45: 4 findings, all fixed, tests failing on the code before. Four ways in which git keeps quiet about a changed folder: one rule in their place. The disk is held against the commit with a list of git's made for it, in the folder and in
  each submodule, and a suite is held where git cannot say.
- 2027-01-01 part 6, K3, joint review 46: 3 findings, all fixed, tests failing on the code before. A test that one process ran twice counts by its worst run, and the process came to its end only where each run did; what this clone or this user alone ignores holds a suite,
  as does a file made executable in no commit.
- 2027-01-01 part 6, K3, joint review 47: 5 findings, all fixed, tests failing on the code before. A test that one run holds twice counts by its worst; each pytest run writes that it began, so that one that broke off unheard is told of; what a `.gitignore` of no commit
  hides is in no commit either (past what a tool marked as its own); a plan whose words name what is built goes to the planner, and holds that; git reads a space's folder as the space's own code, for its settings may name commands.
- 2027-01-01 part 6, K3, joint review 48: 3 findings, all fixed, tests failing on the code before. A plan whose words name an older requirement, task or goal that is done goes to the planner and holds what that built (a line that gives an order of work alone aside);
  git's reading of a space's folder has a limit of 10 minutes, and a halt or the owner's down ends it. The tests of a space's folder are a file of their own (bin/tests/test_v2_0_0_takein_folders.py).
- 2027-01-01 part 6, K3, joint review 49: 5 findings in one spot, replaced by one rule (`meant`, OPEN Q45): a name in an unfinished task's words, or in its `replaces`, stands for a requirement, a section, or an older requirement, task or goal with all its tasks built, and
  where an older requirement names nothing of the spec's, for the sections its task built. Tests failing on the code before.
- 2027-01-01 part 6, K3 and K4, joint review 50: 7 findings, all fixed, tests failing on the code before. What a name stands for takes in what was merged with a task and what was carried into a goal; an unfinished task's words are also its orders' text and the tables it
  names, and an order of work names tasks and goals alone. Of a project taken in, the planner has one phase to plan at a time, the next once the one before it is signed open (bin/floor.py, `one_phase`).
- 2027-01-01 part 6, K3 and K4, joint review 51: 4 findings, all fixed, tests failing on the code before. A phase with every goal signed off holds no later one back; an unfinished task's words are every text of its orders, and of the questions, runs and gaps beside it;
  a finished task's name stands for each section it built and names no requirement of, by its marked tables too.
- 2027-01-01 part 6, K3, joint review 52: 3 findings, all fixed, tests failing on the code before. An older order's ID, or a question's, a run's or a gap's, stands for its task; what is written on an order withdrawn counts; a section worked on by its marked table alone is worked on.
- 2027-01-01 part 6, K3, joint review 53: 3 findings, all fixed, tests failing on the code before. A section built with no requirement line counts when an unfinished task's words name it; a name counts in capitals too; a goal's questions come in under the folder of its
  new name, so that a decision on it that is still provisional holds its sign-off.
- 2027-01-01 part 6, K3 and K4, joint review 54: 6 findings, all fixed, tests failing on the code before. What is no task and speaks of built work has an item of its own, which holds that: an open gap, question or run request of the older board, and a decision still
  provisional (an overturn opens the task that takes it up, once that is linked in its question). A name counts with a hyphen beside it; a picture among a goal's questions stays where it came; the start page names the phase the planner plans.
- 2027-01-01 part 6, K3 and K4, joint review 55: 3 findings, all fixed, tests failing on the code before. What only speaks of a requirement leaves its failure, or its unbuilt change, on the planner's list by itself; an overturned decision opens the task that took up what was
  built on it (`Board/record/sorted.json` says which); a report to the public kit is refused for an older goal's name (`<words>-g<n>`).
- 2027-01-01 part 6, K3 and K4, joint review 56: 4 findings, all fixed, tests failing on the code before. A requirement that something open only speaks of has an item of its own, and the suites judge it as if nothing spoke of it; a decision overturned after the intake is
  back on the planner's list, whatever became of the task that took it up (`sorting.overturned`, in place of opening that task again).
- 2027-01-01 part 6, K3 and K4, joint review 57: 2 findings, both fixed, tests failing on the code before. A failure comes on the list once each unfinished task that is for its requirement is closed, whatever still speaks of it; an overturned decision goes back once, also
  where the suites are judged anew.
- 2027-01-01 part 6, K3, joint review 58: 2 findings, both fixed, tests failing on the code before. A provisional decision in a goal's folder is of that goal, wherever its question stands; a plan that stays behind is no task for a requirement, so it keeps none off the list.
- 2027-01-01 part 6, K4, joint review 59: 1 finding, fixed, its test failing on the code before. The start page names as red a suite whose command ends badly with no test failing, one that ran beside ignored code, and files whose tags nobody could read.
- 2027-01-01 part 6, K3 and K4, joint review 60: 3 findings, all fixed, tests failing on the code before. An older order of no task (a letter's) and a goal not signed off are items where their words name built work; a goal signed off there stays so once what spoke of it
  was worked.
- 2027-01-01 part 6, K3, joint review 61: 2 findings, both fixed, tests failing on the code before. An older order of a goal, or of a task the board has not, is read as one of no task; a goal's title and the lines under its requirements are words of it too.
- 2027-01-01 part 6, K3 and K4, joint review 62: 2 findings, both fixed, tests failing on the code before. What an older gap holds by the ID of a requirement or a section counts as its words; no goal is remembered as planned at another job's end while something is left to
  sort (a goal a spec job planned in that time may be planned once more).
- 2027-01-01 part 6, K3 and K4, joint review 63: 5 findings, all fixed, tests failing on the code before. A goal stands for the tasks carried to it; a decision overturned before the intake and a task opened again after its orders ended go to the planner; a task added while
  something is left to sort is no plan of its goal; a requirement is not proven while an older task that held it is still to be done.
- 2027-01-01 part 6, K3, joint review 64: 2 findings, both fixed, tests failing on the code before. A task opened again and then claimed or held is unfinished too; the vault's check takes a built section whose older task was not done, as that is sorted.
- 2027-01-01 part 6, K3 and K4, joint review 65: 3 findings, all fixed, tests failing on the code before. A task whose log says it was done, and whose state does not, is unfinished (set open by hand, or proposed done again); a change still to be built holds what a new task
  proved of its requirements.
- 2027-01-01 part 6, K4, joint review 66: 2 findings, both fixed, tests failing on the code before. A requirement's own item (it failed, or waits on a run) holds what a new task proved of it too; an older task back on the list with a new failure is not worked any more.
- 2027-01-01 part 6, K3 and K4: joint review 67 clear (281 findings in all). How a suite ends moved from test_v2_0_0_takein_suites.py to test_v2_0_0_takein_folders.py, no test changed, both under 30 seconds; times recorded.
- 2027-01-02 part 6, K2: K1 as merged and parts 3 and 4 taken in from `v2-dev`. The folder of the orders' own copies is one of the factory's own parts: no closed path and no other factory's folder may
  hold it. A plan's space may say all a space in `factory.toml` may (`own_copies`, `source`, `relies_on`, `scan_allows`, `remote`), and a test holds the two lists together (3 tests shown failing first).
  The fence's suite: 4,275 checks.
- 2027-01-02 part 6, K2: the first review of that merge, 7 findings, all where K2 meets parts 3 and 4. A page the list writes in a space is committed there, that page alone; a clone brings its
  submodules (`together.submodules`), and nothing of them leads back to a closed path; a repository whose folder is not on its branch, or holds changes nobody committed, is refused in the plan and in
  the step `spaces` (`merging.not_as_committed`); the owner's command sets up the push of a space with a `remote` and asks for its key, and the list reads it back; a remote in a closed path or in
  another factory is refused and reported, and two hosts are; `factory check reach` reads the orders' copies, and the test command from one; no proxy with a password is kept (`restarts.env_now`).
  14 tests, each shown failing first (11 failures and 5 errors, subtests counted).
- 2027-01-02 part 6, K2: the merge's second review, 4 findings, all in the fixes of the first. A `CLAUDE.md` of the owner's that nobody committed is never committed by the kit: the plan names it, and is
  refused; a source that is itself a clone has its submodules looked for where it came from, and a submodule nobody can be given is named with the command that mends it; the owner's own name for a
  remote is set aside; a proxy left out for its password is said, by the command and by the step `environments` that fails without it. 3 tests and a longer one, each shown failing first.
- 2027-01-02 part 6, K2: the merge's third review, 3 findings. No password or token in an address is kept where an agent reads it: a `from` with one is refused, and a submodule's address is written
  without (`together.bare`); an existing repository whose submodules are not checked out is refused in the plan and in the step `spaces`, where its orders have copies; so is one with a `remote` that
  no push takes, its history cut short or its files in Git LFS (`pushing.not_carried`, the push's own rule). 3 tests, each shown failing first.
- 2027-01-02 part 6, K2: the merge's fourth review, 7 findings, about repositories the owner has already. A submodule in a folder of this machine that only the repository's own `.gitmodules` names is not
  taken; the settings of a repository that is there, and of its submodules, are read for a closed path and for a password in an address before anything is written (`together.settings_refusals`); what in
  a clone names a closed path is said as it is cloned; a branch with no commit beside others that have some is refused (`together.unborn`), and the kit's page is never a first commit; a link that is
  the page is asked about too; a space without copies is cloned without the submodules nobody can be given; the command that mends one works with `update = none`. 5 tests and two longer ones.
- 2027-01-02 part 6, K2: the merge's fifth review, 2 findings. The command a refusal names for a submodule is the one that works (a folder of this machine, a bare source), and a test runs it as the owner
  would; a space without copies gets every submodule that can be had, and each that cannot is named.
- 2027-01-02 part 6, K2: the merge's sixth review, 1 finding. The command for a missing submodule works for a repository cloned from a `file://` address too (1 test, shown failing first).
- 2027-01-02 part 6, K2: the merge's seventh review is clear: 24 findings over the six before it. The full run on `d8b85dd1`: 13,188 run, 13,182 passed, 1 failed (`README.md` was over its 1,200 words), 5
  skipped. `README.md` is cut, and the choices of these reviews are in OPEN Q45. The next full run's counts are in the pull request.
- 2027-01-02 part 6, K3 and K4: K2 as it stands in its pull request taken in, and with it parts 1, 3 and 4. One rule says which `factory` command only reads (`reads_only`), `method/planning.md` is cut back
  under its cap, and an older task's name is read by `hooks/names.py` (`OLDER_TASK`).  No repair may touch what is taken in or sorted (`bin/takein.py`, `bin/sorting.py`). The fence's suite: 4,291 checks. A run of every suite: 13,482 run, 1 failed (a list of the modules `bin/board.py` may ask, which lacked these two; mended), 5 skipped.
- 2027-01-02 part 6, K3 and K4, first review since K2 was taken in: 3 findings, all in how a space's suite is run once, all fixed; 6 new tests, each failing on the code before. A suite now runs as a merge
  runs it (`copies.tests`, in a clone of the branch's newest commit), so a `src/` layout is found, an installed copy of the space proves nothing, and a suite that writes over a file leaves the space's folder
  as it was. That made what held the folder against its commit needless, and it is gone (11 tests of it too). The plugin that writes down each test is loaded by the witness of a run, whatever plugins the command
  names. A space that holds only its page is no item. An environment of the owner's own is found where conda keeps it, for a merge too.
- 2027-01-02 part 6, K3 and K4, second review since K2 was taken in: 5 findings, all fixed, tests failing on the code before. The plugin's name is set only where pytest itself is loaded, and is gone again
  once it is, so a pytest begun with a `PYTHONPATH` of its own runs as it does at a merge. A run that left no outcomes is told as one whose tests could not be told apart. A space that held only its page is
  run once its code is there. A reason names no folder of one run, so an item that was sorted stays sorted. A full disk is told only where the suite speaks of one, as at a merge.
- 2027-01-02 part 6, K3 and K4, third review since K2 was taken in: 1 finding, fixed, its test failing on the code before. Which tests carry a tag is read at the commit whose suite ran, as the branch may move on meanwhile.
- 2027-01-02 part 6, K3 and K4, fourth review since K2 was taken in: 1 finding, fixed, its test failing on the code before. What a suite printed is in a log beside the orders' copies, and the board, in git, says where:
  a failing test may print a password. The check before the start names the log too, in place of its last words.
- 2027-01-02 part 6, K3 and K4, fifth review since K2 was taken in: 2 findings, both fixed, tests failing on the code before. What a parametrized test was given is a number in its name on the board, as it may be a password.
  The witness adds the kit's plugin to those pytest has by itself, in the one process: no variable names it, so no pytest that is begun from there asks for it.
- 2027-01-02 part 6, K3 and K4, sixth review since K2 was taken in: 1 finding, fixed, its test failing on the code before. The check before the start says of a suite whose tests could not be told apart what the planner's item says.
- 2027-01-02 part 6, K3 and K4: the seventh review since K2 was taken in is clear (13 findings in the six before it, all fixed). The full run on the commit to merge is told in the pull request.
- 2027-01-02 part 6, K2: GitHub's check, on Python 3.12, failed one test of the closed paths that passes on 3.13. The fault was the test's: it held the kit's answer to what Python says of a path that goes on past a link to itself,
  which 3.11 and 3.12 name in another way than 3.13, and which nothing can open. Such paths are left out of it; it failed on 3.11 and 3.12 before, and passes on all three.
- 2027-01-02 part 6, K3 and K4: GitHub's check once failed the time limit of a long command in `test_v2_0_0_reach.py`, on a machine twice as slow as usual (6.4 s by the clock, 4 allowed). The test now counts the processor's time,
  which stayed at 1.8 to 2.0 s with eight of them at once on 4 cores, where the clock said up to 3.9.
- 2027-01-02 part 6, K3 and K4: the same test failed again on a GitHub machine three times as slow (6.2 s of the processor's time), so the check itself is faster: a line of a long script is judged once for each value
  its variables take, not once for each loop that gives them (200 loops: 1.9 s before, 0.4 now). The test's limits are the fence's own 5 seconds, and it counts the calls. One other test failed there once with a vault that
  had no record: a folder's kept copy (`bin/tests/shapes.py`) lands inside the folder where a process of the test before made it again meanwhile, which gives that very error. It is copied into it now.
