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
- 2027-01-02 part 6, K2: GitHub's check, on Python 3.12, failed one test of the closed paths that passes on 3.13. The fault was the test's: it held the kit's answer to what Python says of a path that goes on past a link to itself,
  which 3.11 and 3.12 name in another way than 3.13, and which nothing can open. Such paths are left out of it; it failed on 3.11 and 3.12 before, and passes on all three.
