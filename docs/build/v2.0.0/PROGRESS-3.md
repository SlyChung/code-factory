# Progress of v2.0.0's part 3, own copies and merging

One line per finished step, newest last, as in [the shared file](../PROGRESS.md).

- 2026-12-30, K1, an order's own copy: `bin/copies.py`, `hooks/order_copies.py`, the write fence's COPIES, `factory copy`. Tests first: 19 of 19
  in `test_v2_0_0_copies.py` failed on the code before; of the fence's 45 new checks 44 did. Green after: 19, and 3,817 checks. The
  copy is a git work tree, made at the pick; everything goes by the order's `copy` field, so an order already begun ends as it began.
  What a run tested is proved by a witness of where each module came from.
- 2026-12-30, K2, the merge: `bin/merging.py`, begun by the watcher, one process for a space. Tests first: 22 of 22 in
  `test_v2_0_0_merging.py` failed on the code before, 1 of the inspector's read fence and 1 of the Work pages. A new status, `confirmed`,
  stands between reported and done; done is merged. A trade's housekeeping has a copy too, and its merge gives the inspector a merge
  order, as no one ruled on it.
- 2026-12-30, K1 and K2, older tests: the toy factories whose agents write in a space's own folder say `own_copies = false`, five files.
  None of their checks changed.
- 2026-12-30, K1 and K2, review 1: eighteen findings, all fixed. The ones that lose work or let a secret by: what nobody committed is stashed
  before a copy goes; the scan looks at every name a file has, not one, and what it cannot read is no pass; `git fetch` into the
  space's branch is refused. A session is free once its order is confirmed; two picks at once have two blocks of ports; a space
  with submodules merges. Tests first: 17 of the 18 in `test_v2_0_0_copies_reviews.py` failed, and 5 of the fence's 6. The rehearsal's
  sample day now merges as a factory does.
- 2026-12-30, K1 and K2, review 2: eleven findings, all fixed. In a copy the fence also refuses to make, move or take away a branch and to
  touch the stash, which all of a space's copies share, and refuses none of it where a space has no copies. A suite no module was found
  for proves nothing. A run takes a block of ports no other on the machine has. An order that waits on its own account holds up no
  other. The scan reads the commits' messages. An order back from its merge is told why. Tests first: 8 of 8 new ones failed, and 9
  of the fence's 14.
- 2026-12-30, K1 and K2, review 3: six findings, fixed. A space with nothing of its own to import (its first tests, another language)
  counts by its suite's end; one whose modules are not found waits for the owner's `spaces.<name>.source` and never goes Back. A
  generated file installed in a copy is recorded where the merge puts it, and it and the page's import line are kept in every copy. The
  scan passes over what the branch holds already, and takes a secret's value as a whole word, no plain short one. An inspection counts no
  commit the branch brought in. Tests first: 7 of 9 failed (6 of 8 in the reviews' file, the install's one) and 4 of the fence's 6. A
  whole run beside it found two of the older tests' lists without the copies: put right.
- 2026-12-30, K1 and K2, review 4: eight findings, fixed. The scan takes a file in a folder's place, and stops one the branch holds that
  becomes data or grows past 5 MB. An order the scan stopped has its tests accepted again once its branch is written anew, and one of tests
  back from its merge may put its own right. `factory copy submodules <wo>` has a copy's submodules as its branch has them (git refuses
  `git submodule update` there). Trouble in a space that relies on another holds up that one order alone. An installed table stands in the
  space's record once it is merged. A ports folder of another user's is named. Tests first: 9 of 9 new or changed ones failed, and the
  install's one.
- 2026-12-30, K1 and K2, review 5: seven findings, fixed, with the ten older test files a whole run on eecda9da found behind (the moves'
  table in `method/board.md`, now 1,996 words, the README's commands, the Health order, names and lists). A green suite that loads none of
  the space's modules waits for the owner, where the order changed no test. The scan looks for the values of settings named like a secret
  alone, in the copies' `.env` files too, and no host, port or folder. A second look asks for no line the branch brought. A change of
  version stands before the next merge, and says what it waits for. No session makes a merge. The merge's suite runs on a clean checkout,
  which `method/merging.md` and `spaces.<name>.test` now say; an ignored `.env` stays. An agent whose folder is the factory's root may have
  the copies in it. Tests first: 6 of 6 failed, and 3 of the fence's 4.
- 2026-12-30, K1 and K2, review 6: five findings, fixed. A key file of one line is looked for however its key reads; a `.env` deeper in a
  copy is a test's own. What housekeeping committed in its time is merged, though its run ends late. On a git before 2.35 a merge's own
  changes are read with `-c`. `git branch` options cut short are read as whole ones. Tests first: 4 of 4 failed, and 2 of the fence's 3.
- 2026-12-30, K1 and K2, review 7: three findings, fixed. A relying space's suite that loads nothing, or is red without the order too, waits
  for its own people and sends nobody back. A process killed while it moved a space's branch leaves its files there: the next one takes
  back what is the kit's own, and nothing else. Tests first: 2 of 3 failed (the third keeps what somebody wrote). A whole run on
  152a22d7: 11,670 run, 11,664 passed, 1 failed (the README, a line too long: cut), 5 skipped.
- 2026-12-30, K1 and K2, review 8: four findings, fixed. The inspector's brief gives `factory copy test <wo>`, which for the inspector runs
  in a throwaway copy at the commit reported (out of K4's draft). A pick stopped half way begins anew. A reported order counts toward
  `orders_at_once` where a trade has one order a session. The merge cleans a copy's submodules too. Tests first: 4 of 4 failed. The
  reviews' tests are two files now, one for the merge's.
- 2026-12-30, K1 and K2, review 9: five findings, fixed. The fence lets the inspector's subagents run `factory copy test`. A relying
  space's comparison run has what the space's own suite builds. A lock a killed merge left in a copy goes, and trouble in one copy holds up
  that order alone. The planner does not withdraw what a merge or the scan made stuck. `factory table check` in a clone of the space knows
  what stands in its copies. Tests first: 4 of 4 failed, and 2 of the fence's 4. A whole run on fa0870c1: 11,679 run, 11,673 passed, 1
  failed (a new clock in no list: listed), 5 skipped.
- 2026-12-30, K1 and K2, review 10: five findings, fixed. `housekeep done` is refused over what is not committed in its copy, and what was
  committed is merged though the rest cannot be stashed. A confirmed order's copy is the kit's alone: no test runs there, and the merge waits
  for one that does. An order back from its merge between two passes is told so. A space whose entry is gone is on Health. Tests first: 4 of
  4 failed.
- 2026-12-30, K1 and K2, review 11: eight findings, fixed. A suite that fails on the space's branch without the order blames no order: it
  waits, and one that puts the branch right is merged. A denial since the merge is what the brief says. With `own_copies` switched off, no
  order starts in a space's folder while another is in a copy of it. A housekeeping run begins at the branch, not at what the folder is on.
  A reason holds none of a terminal's commands. What the branch holds already is no secret of the factory's. A halt keeps the record of a
  merge that was cut off. Tests first: 9 of 9 failed.
- 2026-12-30, K1 and K2, review 12: seven findings, fixed. Where the space's branch is red, what waits leaves a place for the order that puts
  it right; a suite that never ends there blames no order either; the comparison is made in the order's own copy, so what git ignores is
  there for both. `--remerge-diff` is asked of git 2.36 on. The merge log holds the last merge tried. A copy is on its branch before the
  board says what the scan found. The record of tables takes a copy's row over only where the merged file is that one. Tests first: 8 of 8 failed.
- 2026-12-30, K1 and K2, review 13: four findings, fixed. On a red branch a tests order is merged all the same, so the code order that puts
  the branch right can begin. An order git cannot merge holds up no other, and one whose branch shares no commit with the space's goes back
  to its room. `git switch -Cname` and `checkout -Bname`, glued, are refused in a copy. `board.own_copies = false` is enough where the copies
  would lie in a space's folder. Tests first: 3 of 3 failed, and 2 of the fence's 3 (3,857 checks).
- 2026-12-30, K1 and K2, review 14: six findings, fixed. The shared page and the two implementers' pages say which branch and which git status
  an order in its own copy goes by. A board or a run's record that cannot be written makes a merge wait, on Health, and is tried again after
  the pause. A suite that does not count on the space's branch either blames no order. A space the inspector never checked is checked from the
  kit's first merge there. `git remote -v add` is refused in a copy. Tests first: 3 of 3 failed, and the fence's one (3,858 checks).
- 2026-12-30, K1 and K2, review 15: three findings, fixed. The owner's run of a requirement waits until its order is merged, and is refused in
  the order's copy. A room with an environment of its own (`agents.<room>.env`) has its space's suites run there. The done form's lines and the
  charter say what holds where an order has no copy. Tests first: 2 of 2 failed. The whole run on e0b9dbc6: 11,712 run, 11,707 passed, 0
  failed, 5 skipped.
- 2026-12-30, K1 and K2, review 16: three findings, fixed. `scan_allows` is matched as `strict` is, folders at any depth too. Each order that
  waits for its merge is on Health, not the last alone. With copies switched off while an order is in one, its trade is told of the next only
  once that is merged. Tests first: 3 of 3 failed.
- 2026-12-30, K1 and K2, review 17: six findings, fixed. A merge killed before it brought a submodule in brings it in when it goes on. Commits
  a copy held on no branch are kept at refs/copies/<name>. A file nobody committed in the space's folder, where an order adds one of that
  name, holds up that order alone and no suite runs for it. Health says nothing waits once nothing does, and the watcher alone writes there of
  housekeeping not merged. The owner's run follows an order's replacement. Tests first: 6 of 6 failed. The whole run on feaca465: 11,718 run, 1
  failed (test_vaultnotes' list of imports, put right).
- 2026-12-30, K1 and K2, review 18: six findings, fixed. A merge writes over no file git ignores in the space's folder, and one that stands
  where an order adds a folder is seen before the suite. `git reflog expire` and `delete` are refused in a copy: the stash is one of them. A
  package with no `__init__.py` counts as a module. A secret no encoding takes stops no merge. What housekeeping left unmerged is said though
  its copy cannot go. Tests first: 4 of 4 failed, and the fence's one line (3,860 checks).
- 2026-12-30, K1 and K2, review 19: six findings, fixed. A folder with no `__init__.py` whose name an installed library has is no module of the
  space; one of packages alone is, and one with parts elsewhere counts where the copy's part is searched first. What an order's failed run
  built is not there for the branch's. The kit names as many orders of a space at once as it takes. Housekeeping whose space's entry is gone
  is on Health. Tests first: 4 of 4 failed. The whole run on 2de8a82a (review 17): 11,722 run, 11,717 passed, 0 failed, 5 skipped.
- 2026-12-30, K1 and K2, review 20: five findings, fixed. A file only moved is nothing new to the scan, unless its new name says otherwise. A
  run told to end takes its folders away, and the watcher takes away what a killed one left. What waits on a red branch comes after the
  others, and its suites run again only once something changed, or after an hour. A `.env` goes along wherever a space's suite runs. A place
  the scan names holds nothing a terminal acts on. Tests first: 5 of 5 failed.
- 2026-12-30, K1 and K2, review 21: three findings, fixed. The kit's git in a space runs as a space's own code does, with nobody's rights,
  since the repository's settings can name programs. A new copy has the space's ignored `.env`. What a suite said is not asked again within an
  hour where nothing it stands on changed, housekeeping and every wait included. Tests first: 3 of 3 failed. The merge reviews' tests are three
  files now, each under its 30 seconds. The whole run on 507e485f (review 19): 11,732 run, 11,727 passed, 0 failed, 5 skipped.
- 2026-12-30, K1 and K2, review 22: four findings, fixed. A run going on holds its folder's lock, so the watcher takes only a dead one's, with
  or without /proc. A copy whose state git cannot say is no clean one, and its folder stays. The user's own `status.showUntrackedFiles`,
  `merge.verifySignatures` and `submodule.recurse` change nothing the kit does. Tests first: 3 of 3 failed.
- 2026-12-30, K1 and K2, review 23: five findings, fixed. A change git was told to say nothing of (`update-index --skip-worktree`) is seen, and
  is not there for the merge's suite. The scan sees the first commit of a history whatever `log.showRoot` says. More `board.merge_minutes`, or
  another environment for the room, has a suite asked again at once. What housekeeping committed is merged though its copy is gone. `git
  reflog drop` is refused in a copy. Tests first: 4 of 4 failed, and the fence's one word (3,861 checks).
- 2026-12-30, the runner: a built version of an environment is read-only, so `run_tests.py` could not remove what a run's tests left, and each
  full run left 5 GB. Eleven of mine filled the disk, and five files failed for it (`its environment could not be built: ... has 2.3 GB free`).
  The runner opens its own scratch folders before it removes them, and follows no link. Test first: failed on the runner before.
- 2026-12-30, K1 and K2, review 24: five findings, fixed. The hour before a suite is asked again begins when it answered, not when it was
  asked. A read-only folder a suite left stops no merge, and goes with the copy or the run's own folder (`copies.opened`, `copies.clear`). The
  suites of the spaces that rely on one run in a folder `copies.sweep` takes where the run was killed, and a merge told to end cleans up
  first. An extra place is kept for no more orders than a space takes beside those it has in work, and `closing.demand` counts the same.
  Tests first: 4 of 4 failed.
- 2026-12-30, K1 and K2, review 25: one finding, fixed. An order whose commit is in the space's branch already is done as it is, with no
  empty merge commit and no suite run. Test first: 1 of 1 failed.
- 2026-12-30, K1 and K2, the whole suite on `ba9f2a09`: one failure, `test_v20_halt_clocks`, which wants each new clock named: that of `copies.sweep` is.
- 2026-12-30, K1 and K2, review 26: three findings, fixed. git fetches an object it lacks by itself, with the program a repository's settings
  name: no git of the kit's is spared the check of those settings now, a lookup neither (`copies.raw`). A repository added in a copy with no
  `.gitmodules` counts as one with settings of its own. `git subtree push`, `git lfs push`, `http-push`, `svn` and `p4` are refused in a copy.
  The older reads of a space in `versions.py`, `testtags.py` and `projectversion.py` go the same way. Tests first: 2 of 2 failed, and the
  fence's two words (3,863 checks).
- 2026-12-30, K1 and K2, review 27: two findings, fixed. What an inspection, a version's tag and `factory citations` read of a space goes
  through the check of its settings too. An order is not reported while its copy has a merge, a cherry-pick, a revert or a rebase begun and
  not ended: git's status says nothing of a conflict put right as the order had it. Tests first: 2 of 2 failed.
- 2026-12-30, K1 and K2, review 28: four findings, fixed. The process a space's code runs under starts Python with `-I`, so no module a copy
  holds is loaded into it. A trade's git from its note's folder, `<space>/.factory`, is refused as from the space's own. An order the scan
  stopped, once freed, keeps nothing of the wording its tests were accepted on. A pick of an order that has a copy says where the space's
  branch has moved on since, with the command that brings it in. Tests first: 4 of 4 failed, and three words of the fence (3,867 checks).
- 2026-12-30, K1 and K2, review 29: one finding, fixed. The brief of an order with a copy shows the space's page as that copy has it, not
  as the space's own folder does. Test first: 1 of 1 failed.
- 2026-12-31, K1 and K2: `v2-dev` with part 2's pull requests (79 and 85) taken in. Review 30: one finding, fixed. On a second look a line
  counts as the order's own only where it differs from what the space's branch holds too, so a fault on a line another order wrote can be filed
  for later. Test first: 1 of 1 failed.
- 2026-12-31, K1 and K2, review 31: three findings, fixed. The orders of an owner's chore name the space their tests and code go in (`repo`):
  the trade's only one, or `--space`, so they have a copy as any other. The scan reads what a commit says and no longer whose it is, so a
  setting that holds the domain of a committer's address stops nothing. A space may be called `before`. Tests first: 3 of 3 failed.
- 2026-12-31, K1 and K2, review 32: four findings, fixed. An order of an owner's chore begun before copies were on ends in its space's
  folder. A code order whose tests pass as the code is may be reported at the commit its copy began from. The suite of a library's change has
  the ports, the names and the scratch folder a copy's has. A `.env` deep in a copy counts among the factory's secret files. Tests first: 4 of 4 failed.
- 2026-12-31, K1 and K2, review 33: two findings, fixed. The vault's letter of what a scan found is owed on the order until it is written, and a
  later pass writes one that could not be. The suite of a library's change runs with no folder of the checkout on its path, as before: what it tries
  is the environment's build. Tests first: 2 of 2 failed.
- 2026-12-31, K1 and K2, review 34: four findings, fixed. An order of an owner's chore begun before copies were on is picked again where it was.
  The inspector's run needs no folder of the room's. One lock is held while the vault is told of a scan, so it gets one letter. `factory check`
  names a space's page that is not on its branch as it stands (`space.page-uncommitted`), since an order's copy is made from the branch: the page
  is the owner's to commit, once its blanks are filled in, so the kit does not commit it for them. Tests first: 4 of 4 failed.
- 2026-12-31, K1 and K2, review 35: two findings, fixed. An order that covers requirements may be reported at the commit its copy began from when
  each test it names is in that commit already. Housekeeping starts whatever stands in a space's own folder, where the run has its own copy.
  Tests first: 2 of 2 failed.
- 2026-12-31, K1 and K2, review 36: four findings, fixed. The suite command the kit's pages give is one whose run counts: `testing/` is on the path of
  every run in a copy, the pages keep the PYTHONPATH that is there, and a run no Python of which told what it loaded says so, with the reason. The
  inspector's copy has a submodule where the order has it, and a copy given back has its submodules at its branch's. The rehearsal and the toy
  factory test with pytest and the kit's plugin (pytest 8.4.2 on their first list of versions), so that a test waiting for its code is merged.
- 2026-12-31, K1 and K2, review 37: three findings, fixed. The suite of a library's change finds the kit's plugin. What a moved submodule brings
  that no remote of its own has is scanned as the space's own commits are. Two orders at once that both change the pending list are merged: the
  kit makes the one list of the two, and sends back only where both changed one requirement's line.
- 2026-12-31, K1 and K2, review 38: four findings, fixed. A submodule that moved is seen whatever `.gitmodules` has git ignore, by the scan and by
  what is asked of a clean copy. A repository committed inside the space's that is no submodule is refused at the report, and sent back at the
  merge. Where a process's words come from `ps`, three of them are read, so a space's own code is known there too. The link of a housekeeping
  run's copy to its repository is closed to writes, as an order's is.
- 2026-12-31, K1 and K2, review 39: four findings, fixed. A repository committed as no submodule is the order's only where the order brought it: what
  the branch holds or took out, and what a library holds upstream, sends nothing back. Work left in a submodule is seen whatever git is told to
  ignore. Why an order came back is typed into a session with no key in it. The kit takes a space's submodules one by one, and theirs, as git does none where one stray repository is
  committed. The submodules' tests are files of their own.
- 2026-12-31, K1 and K2, review 40: four findings, fixed. A library inside a library comes along with a merge, and its commits are kept when a copy
  goes; a merge whose submodules cannot be brought in is not over, and Health says so. A submodule may have a space in its name. A file nobody
  added in a submodule is seen at the report.
- 2026-12-31, K1 and K2, review 41: two findings, fixed. A submodule is checked out at the commit its space has it at, whatever `.gitmodules` says of
  its updates, and one left elsewhere is said. A merge killed while it moved the branch is taken back in files whose line ends git writes itself.
  Tests first: 2 of 2 failed.
- 2026-12-31, K1 and K2, review 42: three findings, fixed. On a red branch an order whose suite names a failing test the branch's does not is sent
  back, naming it: until now a tests order went in and a code order waited. The clone a contract order's suites run in is made as the kit makes
  every other. A merge's suites run with the space's own settings files as they are now; the copy's are put back. Tests first: 3 of 3 failed.
- 2026-12-31, K1 and K2, review 43: four findings, fixed, each in the round before's own fixes. On a red branch an order whose run ends otherwise than
  the branch's and names no test is sent back; where the branch's run did not come to every test, only a failing test in a file the order changed
  is its own. node's, jest's and go's words for a failing test are read too. While a merge's suites run the copy has the space's settings files and
  no others, and its own are kept under the factory's tools, from where the next merge puts them back if this one is killed.
- 2026-12-31, K1 and K2, review 44: eight findings, seven of them in what rounds 42 and 43 added. So both additions are taken out again for one plain
  rule each. **A red branch blames no order:** where the branch fails without the order, the order waits, whatever either run says, and is judged once
  the branch is green. Nothing goes into a red branch but what makes it green, so an order of tests alone waits too (round 13 had it merged): the
  repair is one order of a chore. **A merge's suites run in a copy as a new one is:** what git ignores is gone, a folder named `.env` too, and the
  settings files are those of the space's own folder as they are now. Nothing is put back; what a copy's own
  settings files held is only kept for later scans, under the factory's tools, until the order is over. 2 tests failed on the code before.
- 2026-12-31, K1 and K2, review 45: three findings, fixed, all in round 44's change. An order of tests goes into a red branch again, as round 13 had
  it: the board writes a repair as a tests order and a code order, and the code order would have waited for ever; the spaces that rely on its own are
  asked too. Only the settings files at the top of a copy are kept for later scans, as those further down may be any test's own. One in a folder git
  holds nothing of is brought into a copy with its folder. 4 tests failed on the code before.
- 2026-12-31, K1 and K2, review 46: two findings, fixed. A space that relies on a red branch and fails with it holds up no tests order of the repair,
  and sends back no code order. The copy is put at a commit by one function, before the scan and before each suite, which looks whether git did it:
  after a lock a stopped suite left, the order's own commit was tested in the branch's place. 2 tests failed on the code before.
- 2026-12-31, K1 and K2, review 47: three findings, fixed. A tests order on a red branch is built before the spaces that rely on its own are asked. A
  run with none of the space's modules found makes that order wait, never the ones after it. Whether the disk is full is asked while a run's scratch
  folder stands, in a merge and in a change of version. 4 tests failed on the code before.
- 2026-12-31, K1 and K2, review 48: four findings, fixed. The branch's own suite, for the comparison, runs in a clone again and not in the order's
  copy (round 12 had moved it there for the `.env`, which a clone is given now): what the order built, a submodule it added and a lock its suite
  left are none of the branch's. A copy git cannot clean, as it holds another user's files, is set aside and made again, three times at most. A
  suite may take its own scratch folder away. 4 tests failed on the code before.
- 2026-12-31, K1 and K2, review 49: three findings, fixed. What another user's files in a copy keep git from cleaning is in the space's stash once,
  not again at each pass; such a copy is set aside whole, only its commits kept first. The branch's clone has the settings files the order's copy
  was given, no others. 3 tests failed on the code before.
- 2026-12-31, K1 and K2, review 50: five findings, fixed. A repository of its own that nobody committed keeps a copy from being taken away: git stashes
  none and says nothing. Each commit kept from a copy has a ref of its own, `refs/copies/<order>/<commit>`. Files hidden from git are shown in a
  submodule too. What a copy's settings files hold is noted before the scan, so one clean, with no exception, does for the scan and the suites. The
  branch's clone has what the branch itself ignores too, so an order that stops ignoring a settings file is told so. 5 tests failed on the code before.
- 2026-12-31, K1 and K2, review 51: five findings, fixed. An order that comes back has the space's settings files in its copy, whatever sent it back;
  the inspector's copy has them where the room's is gone. What the branch holds of a settings file is no secret. A repository in a copy that was
  added or committed, and is no submodule, keeps the copy as an uncommitted one does. A read-only subagent may run an order's tests by `factory copy
  test`. 4 tests and 2 of 3 new fence cases failed on the code before (3,872 cases).
- 2026-12-31, K1 and K2, review 52: three findings, fixed. What is set aside as `.broken-<time>` is no work tree any more, as git run in it would
  change the copy made in its place. A merge of a contract order is tried again where a space that relies on its own moved while its suite ran.
  `factory board show` says why an order came back and where its copy is. 3 tests failed on the code before.
- 2026-12-31, K1 and K2, review 53: one finding, fixed. What a suite's last lines say goes onto the board, which the vault keeps in git: the values
  of the factory's files of secrets, and what has a key's shape, are left out of them (`outgoing.hidden`), for a merge and for a change of version.
  1 test failed on the code before.
- 2026-12-31, K1 and K2, review 54: one finding, in part 2's code, fixed. What a failing build of a library prints goes onto the board without
  secrets as well, a password in an address too. `test_v2_0_0_submodules.py` is cut in two and the times are recorded. 1 test failed on the code before.
- 2026-12-31, K1 and K2, review 55: four findings, all in rounds 53 and 54's masking of secrets in what a program printed. It is taken out for one
  rule: **the board, which is in git, never quotes what a program printed; it says how the program ended and where its log is.** Each order's merge
  has a log of its own, gone with its copy. Pip's own words of which library asks for what stay. 3 tests changed with it, 2 failed on the code before.
- 2026-12-31, K1 and K2, review 56: three findings, fixed, all of round 55's logs. An order's merge log is beside its copy, where its room may read;
  it goes with the merge, and that of one not merged stays a week after the copy. What an environment's Python prints as it fails to start is in the
  log of the change that built it. 2 tests failed on the code before.
- 2026-12-31, K1 and K2, review 57: nothing found. The full run on that commit: 11,825 passed, 1 failed, 5 skipped. The one is a test of
  `factory up` that looked for conda's own words in what is said; since round 55 they are in the log it names, and the test reads them there.
- 2026-12-31, v2-dev taken in, with part 5 (the front desk). Eleven files where both lines had written, each side kept. `held_for_good` (part 5)
  does not count an order on its way to its merge (part 3) as over.
- 2026-12-31, review 58, of how the two parts fit: three findings, fixed. An order its merge stopped is a notice to the owner as well, in the kit's own
  words; a run held behind one is not one that runs by itself; the MCP server serves nothing of the orders' own copies, nor of the merges' logs beside them.
  2 new tests and one longer, all failed on the code before.
- 2026-12-31, review 59: three findings, fixed. That notice names no path of this machine, which would have kept it in; the MCP server also leaves out
  the logs of a build or a merge under the tools folder, for a project of the old form too. 2 tests longer, both failed on the code before.
- 2026-12-31, review 60: two findings. The notice says how often an order came back and names the command that shows why, as a suite's reason
  names folders of this machine; 1 test failed on the code before. Left as it is: a project of the MCP server's old form, which has no settings to
  read, is protected by the folders' default names only; a factory's own entry goes by its settings.
- 2026-12-31, K3, the push. `bin/pushing.py` sends each space's branch and version tags after a merge, from the watcher's turn; `bin/fleet-push` is
  the root-owned helper, which takes a space's name and nothing else, never forces and never deletes. The owner puts the key in with
  `factory push key`; the fence refuses `factory push` and the helper to every agent. Before a push, everything it would send is scanned.
- 2026-12-31, K4, two at once. A space's orders count from pick to merge, those waiting for their merge too; Efficiency shows by space what
  merged, conflicted and went back, the time from confirmed to merged, and the time a space stood full. The real run the brief asks for, two orders
  with a planted conflict from pick to push against a local bare remote, is `test_v2_0_0_pick_to_push.py`. K3 and K4: 28 of 29 new tests
  failed on the code before (the other says a thing that must stay so).
- 2026-12-31, K3 and K4, review 1: thirteen findings, fixed. The helper pushes the commit that was scanned (`refs/push/<branch>` in the space,
  which its branch has to hold), not what the branch has by then. `origin` counts as what a remote has only where it is that remote. The helper
  refuses where it cannot tell who calls it. Its name starts with `fleet-push-`, is of letters, digits, `_` and `-` whatever the project's
  name, and is no other factory's. A branch put back has no failure to show; a tag made during a push goes with the next; the vault has
  one letter for each thing found, tried again where it could not be written; a setup keeps the key; a submodule's own commits, which no
  push of the space sends, are not scanned for one. 10 new tests, all failed on the code before.
- 2026-12-31, K3 and K4, review 2: ten findings, fixed. Each space is pushed by its own entry: one not set up, with no key, or in trouble, keeps no
  other back. What the owner changed is tried at once, not after the wait. A version tag's own message is scanned. The helper refuses a call from
  root's own account, takes a space's folder of any name, and keeps no ref named after a branch. Two projects whose names differ in their signs
  alone never share a key, and a rehearsal removed takes its helper, its sudoers line and its key with it. 8 new tests and 2 longer, all failed on
  the code before.
- 2026-12-31, K3 and K4, review 3: ten findings, fixed, most by one simpler rule: the kit writes what it scanned as refs of its own
  (`refs/push/scanned/`, the branch and each tag's object), and the helper sends those from root's repository, to a folder as to an address, so no
  setting of the space's is obeyed. The far end in a folder runs as the owner, with his groups and an ordinary file mode. A message can be allowed by its
  name (`commit/...`, `tag/...`); the sudoers line is looked at before it is put in; with no remote left, `factory push setup` takes the key, the helper
  and the line away; Efficiency counts what came back for any other reason. Tried once as real root, with a remote only a group may write. 6 new tests and
  3 longer, all failed on the code before. The owner's setup has a test file of its own.
- 2026-12-31, K3 and K4, review 4: nine findings, fixed. The key is for one host and is shown to no other. A version the remote has on something else is
  said, and nothing is forced. A tag that stands on a tag is scanned to its end. The sudoers line is taken away where only root sees it too. A halt
  is no time a push failed or an order waited; what the scan stops is in the figures; `factory push` speaks of the remote named now, and of what waits. 5 new
  tests and 6 longer, all failed on the code before. The scan's tests have a file of their own.
- 2026-12-31, K1 and K2, the whole suite on 94b89e1b: 12,141 passed, 1 failed, 5 skipped. The one: the recorded times still named a test file the
  front desk took away, kept by the merge. Its line is gone.
- 2026-12-31, K3 and K4, review 5: seven findings, fixed. A version the remote has on something else goes red like any failure; a branch that cannot be
  read is said; a key no remote uses is taken away and no longer spoken of; a key typed with the command is in no log; the helper refuses a
  space's own code; a space with `own_copies` off is not pushed, and one with an order begun there waits for it; a space may be named `full`.
  7 new tests and 1 longer, all failed on the code before.
- 2026-12-31, K3 and K4, review 6: seven findings, fixed. The kit's git reads objects as they are, past any replacement or graft; the first push
  scans the whole history, as no local record of the remote is believed; a tag git cannot read waits; an order begun in the space's folder holds the
  push until it, or what replaces it, is done; `factory push setup` takes no key away while a space only has its copies off; a folder may have
  a `~`. 3 new tests and 3 longer, all failed on the code before.
- 2026-12-31, K3 and K4, review 7: three findings, fixed. A version the remote has already holds up no later push; what another space holds but never
  pushed still counts as a secret; messages git cannot list are no pass. 2 new tests and 1 longer, all failed on the code before.
- 2026-12-31, K3 and K4, review 8: four findings and two small ones. A version's tag made again on the same commit is the same; a letter names
  fifty places and the next the rest; a user's name may have a dot; a key is hidden before git's words are cut. The old places after a change of
  `ops.` settings are told in the docs. Left as decided (Q46): what an order denied for good left on the branch. 4 new tests, all failed before.
- 2026-12-31, K3 and K4, review 9: three findings, fixed. Setup refuses a helper or a key folder that anyone but root could change; an order that names
  no space holds each space of its room; a lock git left when it was killed stops no later push. 2 new tests and 1 longer, all failed before.
- 2026-12-31, K3 and K4, review 10: two findings, fixed. The helper's place is looked at as it is written, each link on the way too; a halt said while a push
  is scanned stops it before it goes. 2 tests longer, both failed before.
- 2026-12-31, K3 and K4, review 11: four findings and a small one, fixed. What setup gives root goes over a pipe, never by a file an agent could change on
  the way; a folder that is a remote runs none of its hooks; a push goes on while the usage gate is shut; the registry is looked at before anything
  is taken away; a tag pushed that nobody scanned is said. 3 new tests and 2 longer, all failed before.
- 2026-12-31, K3 and K4, review 12: two findings and a small one, fixed. The watcher's own loop pushes under a shut gate too (its turn never ran then); the
  inspector's pages no longer say one report to a repository; going back to a release with no pushes names the key and what else stays. 2 new tests,
  one of them for review 11's that never went through the loop, both failed before. The first whole run showed five failures, all in what tests list or
  stand on: the poke's callers, the clocks, the registry's entry, and folders a group may write in.
- 2026-12-31, K3 and K4, review 13: three findings and a small one, fixed. Under a shut gate Health and the status file follow the pushes. The check for a
  tag nobody scanned is out again: who can write that ref can call the helper himself, so it guarded nothing; the docs say what such a caller can do.
  1 new test, failed before.
- 2026-12-31, K3 and K4, review 14: three findings, fixed. A folder that is a remote checks nothing out at a push, which could run a filter; the vault is
  written to but not woken under a shut gate; the sudoers file has the factory's name. 1 new test and 2 longer, all failed before.
- 2026-12-31, K3 and K4, review 15: four findings, fixed. "Stood full" goes by what the picks go by; a failure belongs to the remote it was at; an install that
  only renews the push helper is one; the scan reads a signed tag kept in a merge commit. 3 new tests and 1 longer, all failed before.
- 2026-12-31, K3 and K4, review 16: six findings, fixed. A history found clean is scanned once, and one with something in it not again at each commit; a
  first push may take six hours, and a dead line ends in ten minutes; the merge asks of a secret as the push will; two spaces have two remotes; a
  vault with no record holds nothing up; what setup refuses it says how to put right. 4 new tests and 1 longer, each failed on the code before.
- 2026-12-31, K3 and K4, review 17: four findings and a small one, fixed. A history cut short is refused before the scan; what the owner allows is tried at
  once; a try that was killed counts as a failed one; the copy to root's repository has the push's six hours; the fence refuses `pushing.py` as it does
  `merging.py`. 2 new tests, 1 longer and 1 check of the fence's (3,936), all failed before.
- 2026-12-31, K3 and K4, review 18: three findings, fixed. Each space has a push of its own, so a slow one holds no other back; the wait after a long try is
  from its end; a space that uses Git LFS is said not to be pushed. 3 new tests, all failed before. The tries' tests have a file of their own.
- 2026-12-31, K3 and K4, review 19: four findings, fixed. The clock list names the wait as it is now (the commit before was red there); what was found clean is
  scanned again under other rules; the line typed to the inspector no longer says one to a repository; one killed after hours waits from when it is
  found. 2 new tests, both failed before.
- 2026-12-31, K3 and K4, review 20: three findings, fixed. The helper judges process 1 as any caller; what went to a folder on this machine has not left it;
  the sudoers line names the helper alone, as sudo-rs takes no other. 1 new test and 2 longer, all failed before.
- 2026-12-31, K3 and K4, review 21: three findings. Fixed: the merge asks of the space's own secrets as the push will; a remote changed while a push is
  scanned gets nothing. Told, not built: the helper takes no proxy (Q46). 1 new test and 1 longer, both failed before.
- 2026-12-31, K3 and K4, review 22: one finding, fixed. A remote refused for the key in it is not said back. 1 new test, failed before.
- 2026-12-31, K3 and K4, review 23: two findings, fixed. A remote that takes the branch and refuses a version's tag has the branch all the same, and the record says so; what was found clean under an older release's rules is scanned again. `push` is in the README's list of commands (a full run found it missing). The tests' invented key is put together from words, and the branch's history was rewritten without the old one, which GitHub's secrets check took for a real key. 2 new tests, both failed before.
