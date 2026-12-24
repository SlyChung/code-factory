# Start here: the v22 rework

From the owner's rework chat, 2026-12-23. For the orchestrator of the code factory project.
Repository: `SlyChung/code-factory`. The owner is handing you this at night: **get the work started and do not wait for him.**

## What this is

A rework of the kit, built on its own branch so `main` stays free for fixes to the running factory. These are the first three briefs of seven. The later ones (a room for each agent, work trees, bug lanes, releases) are not written yet: do not start on them.

| Brief | What it does | When |
| --- | --- | --- |
| `V22.1-BRIEF-FAST-TESTS.md` | The kit's tests answer in 5 minutes, not 2 hours | Now |
| `V22.2-BRIEF-INSPECTIONS.md` | One subagent for each inspection, every place lendable, light or strict by risk | Now, beside V22.1, in its own session |
| `V22.3-BRIEF-SUBSTANTIAL-COMPLETION.md` | Goal work first, a punch list with a limit, one big check before a phase closes | After V22.2 is built; not tonight unless V22.2 is done |

## 1. Make the branch

The long-lived branch is `v22-dev`, cut from `main` at v21.7. It is a branch, not a GitHub fork: the owner's test server skips pull requests from forks.

In a clean clone of your own (never the checkout a running factory uses):

```
git fetch origin --tags
git ls-remote --heads origin v22-dev        # must print nothing
git push origin 99c76957687291ead6a949442b33df8add5670f7:refs/heads/v22-dev
git ls-remote --heads origin v22-dev        # must print 99c7695...
```

- If `v22-dev` already exists, stop and look at it. Never force it.
- If `main` has moved past `99c7695`, still cut from `99c7695`, then merge `main` in.

## 2. Put the briefs on it

First commit, on a branch of your own from `v22-dev`: the four files of this package under `docs/build/v22/`, a "v22" section in `docs/build/PLAN.md` with a box for each brief's K items, and a line in `PROGRESS.md`. Work branches start from that commit, so nobody waits for a merge.

## 3. Hand out the work

One session for each brief:

| Session | Branch | Pull request into |
| --- | --- | --- |
| V22.1 | `v22.1-fast-tests` | `v22-dev` |
| V22.2 | `v22.2-inspections` | `v22-dev`, after taking V22.1's work in |

(If your setup names branches itself, keep its names.)

**They meet in few places.** V22.1 owns `run_tests.py`, the test helpers, the CI file and the board's loading code. V22.2 owns `bin/places.py`, `agents/`, `method/inspection.md` and the Efficiency screen. If one needs the other's file, it says so to you first.

## Rules for the night

- **The repository's `CLAUDE.md` applies in full:** tests first and shown failing, an ordinary user, real counts, nothing of a project's in the repository.
- **Do not stop to ask.** Where a brief leaves something open, take its default or the choice one edit can undo, and write it in `docs/build/OPEN.md` with what you did. Stop only for something that cannot be undone, and carry on with other work meanwhile.
- **Open a pull request only when a brief is ready.** Each push to an open one starts a run on GitHub and one on the owner's server, and cancels the run before it. That is how 28 of the last 30 server runs were lost. Work on the branch, run the test files you touched, then open it once. After that, push fixes in batches.
- **Run the full suite once, at the end,** with `run_tests.py`, not suite by suite.
- **Never touch:** `main`, tags, releases, a running factory, or the owner's server.
- **The owner merges,** into `v22-dev` too. If V22.1 is ready before he is up, V22.2 takes in V22.1's branch and goes on.
- **Nothing here is installed** in a factory until the whole rework has been rehearsed.

## Already decided by the owner

Don't reopen these:

- Every place can be lent to inspection. There is no limit of four.
- Inspections are lighter while building, strict by risk, with one big check before a phase completes.
- The punch list has a limit of 10 for each phase, and he can raise it. A phase does not close until the list is within it.
- Goal work first; punch-list work when an agent is not busy. It counts toward places only when it is what holds the phase up.
- The phase check is a big inspection: 10 points of the week's usage to start.

## What he wants to see in the morning

One short message from you:

1. The link to `v22-dev`, and each brief's K items: done, under way, not started.
2. The full test run's time, before and now.
3. The pull requests ready for him.
4. Choices you made that he should check, each in a line.
