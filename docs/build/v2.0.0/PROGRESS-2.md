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
