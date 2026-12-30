# Progress of v2.0.0's part 2, spaces

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-29 v2.0.0 part 2, K1: `[spaces.<name>]` in `factory.toml` (`spaces_table`), read by `bin/spaces.py`; the crew, the merge
  record, the fence, the inspections, the citations and the screens go by it; `factory repo-new`, `new` and `retire` write it;
  `factory check` names what no entry lists. 24 of 25 new tests failing on the code before (32 failures and 7 errors with their
  cases), then all passing. Decided: a task keeps the field `component`; a space moved to another room moves no task, `factory
  check` gives the command; `orders_at_once` is read, and used from part 3; the choices are in OPEN.md, Q44.
- 2026-12-29 K1, the older tests: their toy factories have spaces now (`test_fleetwatch.Watch.SPACES`, `catchup.SPACES`), as an order
  of a space that is not there waits.
- 2026-12-29, K1, review 1: 8 findings, all real, each with a test that failed before its fix (9 failures over 8 tests, counts by
  subtest). A task whose agent is retired, or that names no space, takes no order; `factory new trade` is refused by
  factory.toml's own reader before it writes a file, takes `main` where there is one, and gives a nested repository its page;
  an order whose space is gone counts as strict; the vault's strict paths are `board.vault_strict` (decided here: a space cannot be
  the vault); the monitor reads the spaces the watcher goes by.
- 2026-12-29, K1, review 2: 6 findings, all real, 7 tests failing before the fixes. `factory retire` is refused by factory.toml's own
  reader before a step; `repo-new --dir` refuses a path the merge trigger cannot carry; a room kept in git gives the repositories
  inside it; a repository on no branch with no `main` is refused, and `factory check` names a space without its branch
  (space.no-branch); the owner's task with no component is in no space; the planner is started for no order its space would refuse.
- 2026-12-29, K1, review 3: 6 findings, all real, 6 tests failing before the fixes. `factory new trade` says when the room's folder is
  a repository that is made no space, as it holds others, and makes a linked worktree none; an order whose space takes none is
  listed after those that can be picked, and says it waits for its space; its replacement is no job of the planner's while it does;
  the Work screen says what such a task waits for; a task that names no space is on the planner's list, to be given one.
- 2026-12-29, K1, review 4: 3 findings, all real, 4 tests failing before the fixes. Decided: in a folder that is a repository and
  holds others, `factory new trade` asks which are the product's (`--repositories itself|inside`), as no rule of the kit's can tell
  a vendored clone from a room; a space's folder that is a link stops that space, never the reading of `factory.toml`; a path no
  install would take is refused when the trade is made.
- 2026-12-29, K1, review 5: 5 findings, all real, 5 tests failing before the fixes. `--repositories inside` makes no space of the room's
  own folder; the Work screen goes by the spaces the watcher does; the vault's order for a built task waits for no space; the
  words for a task with no space say its owner too; `factory repo-new` asks about a room that is itself a repository
  (`--room-in-git`), as `factory new trade` does.
- 2026-12-29, K1, review 6: 1 finding, real, 4 cases failing before the fix: a space's name that starts as a name of the board's
  does (`t2-store`, `wo7-parts`, `p1-store`) is refused, as the board's commands read it as that.
- 2026-12-29, K1, review 7: 2 findings, both real, 2 tests failing before the fixes. The Work screen keeps to the watcher's spaces in a
  halt too; what the planner can put right about a task's space (none named, or moved to another room) stays its job, for an
  order stuck as for one to write, and its first words say the command (`spaces.to_put_right`).
- 2026-12-29, K1, review 8: 3 findings, all real, 2 tests failing before the fixes. An order of no known repository is strict where
  only `board.vault_strict` is set too; Health names a task its space holds, after `floor.stall_hours`, with why; one whose order
  is in hand is no job of the planner's until that ends, as a task is given away only then.
- 2026-12-29, K1, review 9: 1 finding, real, its test failing before the fix: `factory new trade` in a folder that is a worktree of
  another repository is refused.
- 2026-12-29, K1, review 10: clear. The first whole run after it found older tests failing with the fixes of reviews 5 to 8 (a reader's
  settings with no spaces table; a met task whose space has no repository in its fixture); both put right.
- 2026-12-29, K1, review 11: 2 findings, both real, one test failing before the fix: Health names a task with an open order its space
  holds, with why. That is also what a phase check waiting on such an order is waiting for, so the check itself stays as it was.
- 2026-12-29, K1, review 12: 1 finding, real, its test failing before the fix: the owner too is refused a space that is not there, or
  is another room's, with `factory board set <task> component=`.
- 2026-12-29, K1, review 13: 1 finding, real, its test failing before the fix. One rule now for all of them: a space is a repository
  whose `.git` is its own folder; a worktree or a submodule takes no order, is named by `factory check`, and nothing is made in one.
- 2026-12-29, K1, review 14: 2 findings, both real, 3 tests failing before the fixes. A task's wait on Health is counted from when its
  reason began, and goes with it; `factory new trade` asks about every repository that may be somebody else's: one deeper in, or
  one inside another (`--repositories itself|direct|inside`).
- 2026-12-29 v2.0.0 part 2, K2: one list of versions (`versions.file`), one environment for each room, built and changed by the kit
  (`bin/versions.py`). A change is an order (`factory board add version`), built beside the ones in use, tested by the suites of every
  space it touches, and taken over in one write, or nothing changes; an order in work ends on the environment it began on;
  `factory versions back` undoes the last. The fence refuses an agent's install (INSTALLS). `fleet-env-promote` is gone. 23 new tests,
  for a module that was not there; the fence's lines are 3,204, from 3,172. The choices are in OPEN.md, Q44.
- 2026-12-29 v2.0.0 part 2, K3: a space's page. `spaces.page` reads it, `spaces.check_page` names one missing, past `board.page_words`
  (600) or with the template's blanks in it; `factory board brief <wo>` answers for an order in work, with the page whole
  (`inspections.work_brief`), and an inspection reads it as the commit has it and may deny for one left false (`page false`).
  8 new tests, for a function and a command answer that were not there. Decided: the import line of a room whose folder is the
  repository is no word of the page; `factory repo-new` commits the template, for the owner or the trade to fill in.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the first review (13 findings, all real, each with a test that failed first): a room that has a
  library only because another brings it moves with the change; a space that cannot be tested makes a change red, and one with nothing
  but its page does not; what is declared for another Python or machine alone is left out; a new room leaves the set before as it is; the
  kit stopped before it tagged or told does both; a change that waits for room on the disk can be given up; an environment an order
  names stays; an agent whose order waits on another of its own is not locked; `factory board show` says why a change failed; the fence
  reads `conda run` and options with values; `env = "auto"` is a trade's alone. The fence's lines are 3,224.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the second review (14 findings, all real, each with a test that failed first but `conda create
  --copy`, which needs a real conda): a change of no room is refused and one of a room that is gone passes; a stuck change is replaced only
  by one that asks all it asked, never one that waits on it; a disk that fills up under conda or pip waits; a session is started again on
  the environment its order began on, and never in the middle of a turn; `environment.yml` is read as people write it; the fence reads
  `-mpip`, `--prefix`, `--root` and `--user`; the monitor gives a failed change to the planner. A rehearsal's environments go with it.
  The fence's lines are 3,240.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the third review (10 findings, all real, each with a test that failed first): an agent with no
  session is on no versions; who has no environment of the kit's asks for none; a loop through a change replaced before is seen; a library
  taken off the list stays at its version where another brings it; what a room that is gone had goes; a halt stops the next change; a
  Python declared to its last number is read; the fence reads `uv` past its options, `uv add` and `sync`, and what `conda run` runs. The
  versions' tests are four files, each under 30 seconds. The fence's lines are 3,248.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the fourth review (9 findings, all real, 10 tests failing before the fixes). One simple rule in place
  of three patches: only an order picked or reported keeps an old environment, and one put down goes on on the new one, so no two
  orders lock their agents (OPEN.md, Q44). A room's environment is only ever one the kit built; the parts of a library a space
  declares are installed; what only conda has stops no change; a package that names itself is no library; an error nobody expected is
  told and tried later; the planner's list says what a failed change is; another Python is for every room together.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the fifth review (7 findings, all real, 6 tests and 8 fence lines failing before the fixes): parts asked
  for in a `setup.cfg`; what conda has after pip's own; `file:` lists followed, and a link or path with no library's name told apart; an
  index that does not answer is waited for; a library of the project's own that moves to another space; a throwaway pip told where by
  a variable or an option cut short; an environment is no setup of a goal's any more, on the pages and in the check. The fence's
  lines are 3,258.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the sixth review (8 findings, all real, 7 tests and 18 fence lines failing before the fixes): no session
  is started again while the monitor says nothing (Health says so), and each is looked at just before it is; the fence refuses an
  installer whose verb the text does not say, and poetry and the like; a disk that fills while a space is copied is waited for; a room's
  missing environment moves no other room; a list whose parts are no tables is said to be so; a repository whose path has a blank is
  installed from; a rehearsal is not removed under a change of version. The fence's lines are 3,280.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the seventh review (11 findings, all real, 7 tests and 14 fence lines failing before the fixes). A
  suite the kit runs outside every session was the owner to a `factory` command: `bin/spacecode.py` stands above it, and who asks
  there cannot be told. INSTALLS is one plain rule now in place of its patches: an installer's writing word is refused wherever it
  stands, and only a throwaway environment's own pip with plain options passes. A build that hangs, and what a stopped change left
  that cannot be cleared, wait and are told; each wait is a line of its own on Health; Poetry's and the groups' declarations are read; the
  brief for an order in work says its requirements' marks; the environment of a report the inspector is stuck on stays. The fence's
  lines are 3,300.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the eighth review (8 findings, all real, 8 tests failing before the fixes). One simple rule more: a
  declaration that disagrees is `factory check`'s to say, as the brief has it, and stops no change; the suites alone judge one. Poetry's
  `python` and `platform`, and the implementation, are read as marks; a list that names pip or setuptools is said to be wrong; macOS has
  no `/proc`; with the monitor silent a session's pane says whether it is at rest; half a line of news, or news that cannot be written,
  stops nothing for good; a space's submodules are in the copy its suite runs in; a service goes by the link only at its start.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the ninth review (7 findings, all real, 5 tests and 4 fence lines failing before the fixes): the parts of
  a library recorded are those pip was given; an agent the monitor has no lane of is judged by its pane; a declaration of the wrong kind
  is named and stops nothing; the watcher's own start stands still for no build, which the kit's own process makes; who uses an
  environment is seen by whatever link; the fence follows a link to another's pip, and leaves `uv venv` and `conda activate` be. The
  fence's lines are 3,308.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the tenth review (5 findings, all real, 5 tests failing before the fixes): the first work of all makes
  its folder; an environment is closed before a suite runs on it; a first environment that waited is tried again, and said no more once it
  is there; `factory versions back` is not undone by an order made and not yet closed; the project's own library, asked for again, is
  still built from its space.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the eleventh review (6 findings, all real, 5 tests and a fence line failing before the fixes): the floor's
  older copy of an order keeps its `env`; a session finds no library of the user's own (PYTHONNOUSERSITE), as the kit's suites do not; a
  versions pass that a halt keeps from running is not failing; an environment being built is no failed start, and one that fails says
  why; claude started by hand in the shell its session was left with is known by its process; `--dry-run` counts as an option alone. The
  fence's lines are 3,310.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the twelfth review (5 findings, all real, 4 tests and a fence line failing before the fixes): a room newer
  than the set gone back to is built before its session is restarted, and no session is closed with nothing to start it on; an environment
  factory.toml names is never taken away; a housekeeping run is not cut short; pip's own file run by python is pip. The fence's lines
  are 3,312.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the thirteenth review (5 findings, all real, 5 tests failing before the fixes): an environment's own
  Python, which runs what its libraries say at its start, is nobody in the factory; the link of a room that is gone is not made again; one
  room whose libraries do not install keeps no other from starting; what failed is tried again after `versions.retry_minutes`, not at every
  pass; a template's blank in the middle of a line is seen.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the fourteenth review (4 findings, all real, 4 tests failing before the fixes): a room that cannot be
  built stops no change that is not about it; the same list built again leaves the set to go back to; a change that comes after an order
  that ended with no replacement is the planner's again; a dry run of `factory fresh` builds nothing.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the fifteenth review (3 findings, all real, 4 tests failing before the fixes): a room's first
  environment is built whether or not a change of others' libraries waits; nothing is begun in a halt, and `versions.py work` is refused
  to a session; the inspector's and the trades' briefs run the tests without the user's own libraries, as the kit's suites do.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the sixteenth review (4 findings, all real, 3 tests failing before the fixes): a space's own code,
  run by the kit, is refused every agent's command whatever folder it says it stands in, and is not taken for the owner at the way back;
  a library of a space that is gone stops only the rooms that have it; the trade's charter, the loop's page and the shared rules say a
  library is `factory board add version`, no run request (the charter's "two jobs are two requests", said twice there, made the room).
- 2026-12-29 v2.0.0 part 2, K2 and K3, the seventeenth review (5 findings, all real, 5 tests failing before the fixes): a room built while
  it waited starts though another cannot be; a build named with a version (`2.1.0+cu121`) is that build in every room; `factory check` names
  a folder that stands where a room's link belongs; `factory repo-new` for an owner whose git ignores CLAUDE.md; `versions.py env` is
  refused to a session as `work` is.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the eighteenth review (5 findings, all real, 4 tests and 10 fence checks failing before the fixes):
  no agent sets what pip or conda is told for good (`pip config set`, `conda config --add`; the fence's count is 3,328); a room asked for
  is started whatever another waits for; an environment that cannot be made at all waits and is Health's, no fault of the versions;
  conda's brackets are no parts of a library; an order picked again forgets the environment of its earlier pick.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the nineteenth review (2 findings, both real, 2 tests failing before the fixes): what a suite the kit
  runs detaches ends with it, so it is never read as the owner's; a session the kit typed into less than a minute ago is not started again.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the twentieth review (3 findings, all real, 2 tests and 8 fence checks failing before the fixes): a
  process of another user's that a suite leaves ends no suite red; a change of version that is stuck is the planner's, and no longer a line
  to the owner on Health; `parallel pip`, `ipython -m pip`, `pixi add` and `ensurepip` are refused (the fence's count is 3,336).
- 2026-12-29 v2.0.0 part 2, K2 and K3, the twenty-first review (3 findings, all real, 3 tests failing before the fixes): a restart asked
  for in a session finds the environment that is there, and only a build is refused it; one of the project's own libraries with no commit
  stops only the rooms that have it; every `factory` command is refused to a space's own code, `down` and `restart` too.
- 2026-12-29 v2.0.0 part 2, K2 and K3, the twenty-second review (5 findings, all real, one of them older than this branch; 3 tests and 8
  fence checks failing before the fixes): a suite that fills the disk waits, and so does a submodule whose host does not answer; a version
  of the project's own is tagged where the owner signs every tag, and a tag that fails is said; `pip-sync` and `piptools` are refused; the
  fence reads the command after `time -p` (the count is 3,344, and the scanner's pin moved).
- 2026-12-29 v2.0.0 part 2, K2 and K3: full run on `e6e14909`: 1 failed (`test_v17_10_rule`: a sentence of the trade's charter it holds to,
  cut in the sixteenth review's fixes; put back, and another repeated one cut instead).
- 2026-12-30 v2.0.0 part 2, K2 and K3, the twenty-third review (2 findings, both real, 2 tests failing before the fixes): what the kit runs
  ends when the kit is stopped; of what the owner told pip in their shell only where packages come from reaches a build.
- 2026-12-30 v2.0.0 part 2, K2 and K3, the twenty-fourth review (6 findings, all real, 4 tests and 4 fence checks failing before the fixes):
  a session somebody writes in is not started again; a change just begun finds the lock free; the inspector and the millwright are told to
  write to the planner for a library; libraries that conflict are named, with the log; an environment whose Python hangs is said; `run` as
  an option's value hides no install from the fence (the count is 3,348).
- 2026-12-30 v2.0.0 part 2, K2 and K3, the twenty-fifth review (3 findings, all real, 1 test and 4 fence checks failing before the fixes):
  an environment whose Python hangs is ended on macOS too; a page whose change the permission classifier refused is no `page false` fault
  once its letter is filed; the fence reads what `flock` runs (the count is 3,352).
- 2026-12-30 v2.0.0 part 2, K2 and K3, the twenty-sixth review (2 findings, both real, 1 test and 4 fence checks failing before the fixes):
  a line that did not go in keeps no session on the versions of before; the fence reads every option of `flock` that it knows, and
  refuses one it does not (the count is 3,358).
- 2026-12-30 v2.0.0 part 2, K2 and K3, the twenty-seventh review (4 findings, all real, 2 tests and 18 fence checks failing before the
  fixes): a throwaway pip's words that a variable or a command says are refused; a library new to the list with a space's name is asked
  for with `--space`, never of an index; one whose rooms are gone is asked for with a room; what `conda run`, `uv run` and the like run is
  judged by every lane rule (the count is 3,376).
- 2026-12-29, K1, review 15: clear. Full run on 5014ce00: 10,364 run, 10,359 passed, 0 failed, 5 skipped.
- 2026-12-30, K1, `v2-dev` taken in with part 1 finished (PRs 80 and 82), 16 files in conflict. Decided: `_its_own` refuses a component
  that is no space for every agent (part 1 K4 asked it of a crew's repository); a repository goes by its space's name wherever part 1's
  K4 went by its folder's (`inspections.tests_wrong`, `fleetcheck.check_tags`; 1 test failing before the fix); a report whose task names
  no space there is any more is read in the one that holds its commit. `board.strict_paths` is gone from the v2.0.0 notes for
  `spaces.<name>.strict`. The toy factories of fifteen test files name spaces, or commits that are there.
- 2026-12-30, K1, the first full run on that merge (10,672 run, 34 failed and 2 errors in 17 test files, their toy factories' for all but
  the names above) and review 16: 2 findings, both real, 2 tests failing before the fixes. An order whose commit no space's repository can
  show is not accepted, whatever became of the folder; and a phase's close, or 1.0.0, is refused while a space's folder cannot be read,
  so that no version leaves one out in silence.
- 2026-12-30, K1, review 17: 1 finding, real, its test failing before the fix. A repository in an agent's folder that is no space is named to
  the owner as he signs a phase closed or 1.0.0: it is in no version. Decided: named, not refused, for it may be no part of the project.
- 2026-12-30: PR 79, review 18 on `1dde3d3b`: clear; its full run passed, 796 pieces, 5 skipped. PR 81 (the tracker) went into `v2-dev` as it
  ended, so `v2-dev` was taken in again: the plan, the signed pages' record and their hashes kept both sides.
- 2026-12-30: reviews 19, 20 and 21, of that join: `outgoing.secret_files` looked for `.env` files in an agent's folder and one below it,
  and a space may be deeper, so a secret of its own could be sent to the tracker. Two fixes that named more places each left some out
  (a folder between, a worktree, a repository in another). Decided: every `.env` file anywhere in an agent's folder is read, but for
  installed packages'; `docs/tracker.md` says so (1 test, failed on the code before). Review 22: 4 findings on that; one further down
  that is no text held back every notice, and is now passed over (1 test, failed on the code before); links, folders nobody can list and
  what a retired agent left are limits, written in `docs/tracker.md`.
  Review 23: 2 findings, both fixed (1 test, failed on the code before): a space's own `.env`, one in a hidden folder and one in
  capitals hold back a text too when they cannot be read. Review 24: 3 findings, all fixed (3 tests, failed on the code before): an odd
  link hid the folders beside it, a sample named in capitals was read, and a file in a folder nobody may enter was left out.
- 2026-12-30: PR 79, review 25: clear; full run on `f3710de3`: 10,936 run, 10,931 passed, 0 failed, 5 skipped.
- 2026-12-30, K2 and K3, PR 79 taken in twice, with part 1 and the tracker. A brief reads each requirement's words in the spec as it is now.
  Review 28: 2 findings, both from the join, 3 tests failing before the fixes. What a session runs on was a `.env` file, which the tracker's
  reading takes for a secret: it is `<stem>.runs-on`. A new environment's number is above every one that is there.
- 2026-12-30, K2, review 29: 4 findings, all fixed (2 tests, and 6 fence checks of which 3 failed, for two agents, before the fixes). The
  way back takes the list of versions, its record and the board back together, instead of leaving the record as it is, which review 28 had
  brought; an environment that something runs from is never taken for a half-made one. The fence kept a table of which options of
  `uv run` and the like take a value, which was wrong for some: it now reads the word after an option both ways.
- 2026-12-30, K2, review 30: 6 findings, all fixed (3 tests, and 4 fence checks for each of two agents, failing before the fixes). The fence
  reads the word after an option of `uv run` and the like one way where the option is a known one, and both ways only where it is not;
  a folder joined on to `-C` is seen. The way back waits for no change of version to be under way, takes away no list written by hand
  since, and keeps a changed one as `versions.toml.undone`. A space whose newest commit git cannot read is not green.
- 2026-12-30, K2, review 31: 9 findings, all fixed (2 tests, and 15 fence checks for each of two agents, failing before the fixes). Decided:
  the fence no longer guesses which options of `uv run` and the like take a value. It reads what they run where it knows every option
  before it, and refuses the command where it does not; pixi's short names, a program on `uv run -`'s input and `xargs` of any of them
  are read. A point to go back to is made, and gone back to, with no change of version under way.
- 2026-12-30, K2, review 32: 6 findings, all fixed (2 tests, and 8 fence checks for each of two agents, failing before the fixes). The fence
  reads a runner's words as the shell leaves them, quotes gone; `xargs` that takes the command itself from its input is refused; pixi's
  short names are read under `global` too. A library of the project's own taken off the list is never taken from an index instead: the
  change is refused while another library brings it. The list set aside on the way back is beside the point, not in the vault. Fixed on
  the way: going back failed at the vault's commit where the vault had an untracked page and nothing else to commit.
- 2026-12-30, K2, review 33: 9 findings, three of them older than K2, all fixed (3 tests, and 17 fence checks for each of two agents,
  failing before the fixes). `xargs` is judged by what it runs in the end, so a search for the word pip is no install; a command, a runner's
  or an installer's word that is a brace list is refused; `uvx`, `uv tool run` and `pipx run` are read as `uv run` is. A library of the
  project's own taken off the list is remembered in the record, for every change after. A task waits on what the change of version it waits
  on does, on the phase's lists; and one given up blocks nothing in the score.
  Decided: no further forms of installing or of `uv run` are chased in the fence. What keeps an environment as it is made is that its files
  are closed to writing (`versions.close`); the CHANGELOG says what the fence does not see.
- 2026-12-30, K2, review 34: 5 findings, all fixed (1 test, and 8 fence checks for each of two agents, failing before the fixes): four
  ordinary commands the last round's rules refused, and the libraries taken off the list go back with their list.
- 2026-12-30, K2, review 35: 7 findings, all ordinary commands that the fence refused, all fixed (10 fence checks for each of two agents
  failing before the fixes). `xargs` of an installer is refused only where nothing says what it runs; a string in inline code that starts
  no process is text, and no install; an installer's help is no install.
- 2026-12-30, K2, review 36: 1 finding, fixed (1 fence check for each of two agents, failing before the fix): whether Python starts a process
  is read from its calls, not from any word in its text.
- 2026-12-30, K2, review 37: 5 findings, all fixed (9 fence checks for each of two agents, failing before the fixes). Whether inline code
  starts a process decides only whether an install in one of its strings is one, never what the lane rules read. A throwaway environment's
  own `python -m pip`, its uninstall, and `uv pip` that names its python pass as its pip does.
- 2026-12-30, K2 and K3, review 38: clear.
- 2026-12-30, K2 and K3, the full run after it: 11,474 run, 11,468 passed, 1 failed, 5 skipped. `method/spec-system.md` had lost the command
  a library is asked for with, when it was cut to its cap; it is back, in four words.
- 2026-12-30, K2 and K3, review 39: clear. The full run after it: 11,474 run, 11,469 passed, 0 failed, 5 skipped.
- 2026-12-30, K2 and K3, the machine's one settings file: `factory verify` of an older factory reads it back against its own release's text, and
  this release had changed two names in it. It is v21.11's text again, held by its hash, and `factory versions` is refused by the
  fence's OWNER_ONLY instead. Tests first: 1 of 1 and 10 of 10 checks failed on the code before.
- 2026-12-30, K2 and K3, review 40, two findings, both fixed: the fence let `factory versions` pass when it was run by its path or as the kit's
  file, and in a session that is no agent's. Tests first: 21 of the 33 new checks failed.
- 2026-12-30, K2 and K3, review 41, three findings, one cure: the fence had begun to chase the forms of a command that refuses an agent
  itself in every one of them. It refuses
  the text `factory versions`, word for word the pattern the machine's settings use for the older commands, and no more, so
  reading the file passes again. That `python3 <kit>/bin/factory` gets past the fence's older rules on `factory` commands is from
  before this release, and each of those commands refuses an agent itself.
- 2026-12-30, K2 and K3, review 42, three findings of the same kind on the form before that one: the text pattern answers them. A session outside
  every factory meets no fence; there the command's own refusal stands.
- 2026-12-30, K2 and K3, reviews 43 to 49, seven findings, fixed (an eighth, the watcher's own start, was tried and taken out: it can only begin a
  change the board holds): the functions that move the versions, on or back, refuse an agent's
  session themselves, as the halt's do, so importing them is no way round the command; the tests drop CLAUDECODE. Test first: 1 of 1 failed.
- 2026-12-30, K2 and K3, review 50: clear. The full run after it, on `515c9f34`: 11,508 run, 11,503 passed, 0 failed, 5 skipped. PR 85.
