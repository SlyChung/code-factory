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
