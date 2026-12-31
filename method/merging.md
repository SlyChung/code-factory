# Each order in its own copy, and the merge

**An order is finished when it is merged, not when it is confirmed.** The kit makes each order a copy of its space at the
pick, and merges what was confirmed. **Nobody else merges, pushes, opens a pull request or reviews one.** `board.own_copies`,
or `own_copies` of one space, set to false turns this off: the space then takes one order at a time in its own folder.

## The copy

- **The kit makes it when the order is picked:** a git work tree on a branch with the order's full name, begun from the
  space's branch as it is then. `factory copy <wo>` prints the folder and the branch; `factory board brief <wo>` says them too.
- **The order's subagents work there and nowhere else.** The fence refuses an agent's write in a space's own folder, which
  only the kit writes, and one order's work in another's copy where it can tell them apart: a subagent is held to the first
  copy it writes in, so it never works for two orders. **A script's own writes it cannot see: this rule holds there too.**
- **Never switch, merge or rebase another branch into it, and never remove it,** except the space's own branch, where a merge sent the order back
  (below) or the order was picked again and needs what has been merged since (its pick gives the command). **Never `git stash` there:** a space's copies share one stash. Commit on the order's branch.
- It stays while the order is held, stuck or denied, and for the session that takes the order up after yours. The kit
  takes it away once the order is merged or withdrawn; what was not committed is kept in the space's stash. `factory
  check` names a copy nothing owns.

**A submodule.** Once the space's branch is merged into the copy, or the branch moved it, `factory copy submodules <wo>` puts the
copy's submodules at the commits its branch has them at. `git submodule update` cannot: git refuses a folder's address there.

## Its tests

**Run them by `factory copy test <wo>`,** the space's own test command (`spaces.<name>.test`), with any arguments after the
order. It ends with whether the run counts:

- **A run counts only where the space's modules came from the copy.** With a room's shared environment an import can find an
  installed older version, or another order's copy, and pass on that. A run that says it does not count proves nothing:
  read why. For the inspector it makes a throwaway copy at the commit reported. A space whose modules are in an unusual folder names it in `spaces.<name>.source`.
- **Two runs never meet.** Each has a scratch folder (`TMPDIR`), and a test that opens a port, or starts a container, takes it from
  the environment: `COPY_PORT` (the first of its block, `COPY_PORTS`) and `COPY_NAME`. **A test that writes a fixed port,
  socket, store or container name is a fault:** it fails beside another order's.

**The merge runs it on a clean checkout,** without what git ignores but the settings files (a `.env`) of the space's own folder, which take the
place of the copy's: the test command itself installs or builds what it needs.
`git clean -ffdx -e .env` in the copy and then `factory copy test <wo>` shows what the merge will see.

**The done form is refused** where the commit is not on the order's branch, or the copy holds what nobody committed.

## The merge

Once the inspector confirms an order, the kit merges it, one at a time in each space:

1. it brings the space's branch into the order's copy, where the branch has moved;
2. it scans what would be merged, a submodule's new commits too, for keys and for data that must not enter git;
3. it runs the space's whole suite there, on a clean checkout, and for an order marked `contract` the suite of each space that relies on it;
4. it moves the space's branch on to the result.

**So a space's branch is never red.** An order that waits on this one waits for its merge. A tests order merges the same way, its
IDs on the pending list, so the code order starts from it.

**A merge that cannot go on waits, and Health says why:** no test command written, a file in the space's own folder nobody
committed, a halt. Nothing is lost, and the kit tries again by itself.

**A suite that fails on the space's branch without the order too** (a commit made by hand broke it) sends nothing back: what is
confirmed waits, and one more order may be picked, to put the branch right. Nothing goes into a red branch but an order that makes it green,
and tests orders, as the repair's code order begins from its own. The rest merge after it.

**Then the kit pushes** the branch, and the versions' tags, to the space's remote where it has one, with a key no agent can read. Nothing
waits for it. **You push nothing:** the fence and the helper refuse it.

## An order that comes back

**A conflict, or a red suite, sends the order back to its room, first on its list. It is no denial** and counts toward none.
`factory board show <wo>` and the brief say which it was and where: for a suite its log, until the order is merged. The board is in git,
so it never quotes what a program printed.

- **A conflict:** the implementation subagent merges the space's branch into the order's branch, in its copy, and resolves it
  there, keeping what the other order built. A frozen test is never what gives way.
- **A red suite:** the copy already holds the merge, which was clean. Make the suite green there.
- Then the trade commits, and reports the order done again, as before.
- **The inspector looks only at what was changed to make it fit;** the rest was confirmed. A clean merge with a green suite is
  not looked at again.
- **`board.merges_before_stuck` times back (3) and the order is stuck.**

**What the scan finds stops the order at once.** Nothing is merged; the place and the kind, never the value, go to the vault and
the owner, whose decision it is. A key that was real is replaced, wherever it was used.

## Two orders at once in a space

A space takes `orders_at_once` orders (2), counted from the pick to the merge. **The planner links two orders of a task that
change the same part of the code,** one after the other; the kit does not guess. Two that meet all the same end as a conflict,
and one comes back.
