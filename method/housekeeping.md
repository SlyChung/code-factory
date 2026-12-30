# Housekeeping a repository

A trade's housekeeper tidies one of its repositories while the trade has nothing open or waiting for its verdict,
within limits the kit holds. This page is the trade's procedure; the housekeeper's own definition
(`agents/trade/housekeeper.md`) is what it is told.
The settings are `housekeeping.every_days` and `housekeeping.minutes` (`docs/build/factory.toml.md`).

## When

**At housekeeping, after your mailbox, before you register idle.** Run `factory housekeep start`. The kit names one
repository of yours not tidied within `housekeeping.every_days`, never tidied first, or says none is due; **one
repository a housekeeping.** It starts none while an order is on your list or a tree is not clean.

## The brief

**One repository per spawn:** the one the kit named, the folder it printed (the run's own copy, where the space has them:
`method/merging.md`), the time the run has (`housekeeping.minutes`), and its
linter and formatter commands from the repository's own `CLAUDE.md`, as a command, not as prose.

## What it may change

**Formatting, comments, documentation, and what the linter fixes. Nothing that changes behaviour, and never a test.**
The fence refuses its write to a test, outside the run's repository, a deletion, and any write with no run open or
past its time; it never commits.

## What it returns, and what you do with it

- What it fixed: read the diff, in that folder. A change that is not tidying is put back (`git checkout -- <path>`), not committed.
  **Commit the rest as one commit whose message starts `housekeeping`,** naming the paths, before the run's time is
  up. The kit's commit-msg hook refuses a housekeeping commit that touches a test or a file that sets behaviour by its
  path (a manifest, a lockfile, the CI's), one past the run's time, and, while the run is open, any commit that does
  not say it is housekeeping. From a copy the kit merges it once the run is recorded, and says so on Health where it does not fit;
  the inspector's merge order checks it.
- What it filed: each behaviour finding, with `path:line` and why. **Never fixed quietly:** a behaviour change
  needs an order and a test, and housekeeping has neither.
- What it quarantined: each security finding outside its limits, with its path. **Nothing deleted, nothing
  rewritten.** A file the kit never serves (a `.env`, a key) in the tree is one.

Then record the run: `factory housekeep done`, with `--fixed "<file: what>"` for each fix, `--behaviour
"<path:line why>"` for each behaviour finding and `--security "<path: what>"` for each security finding. **The kit
files each behaviour finding as a gap for the planner and each security finding as a gap escalated to the owner, shown
on Health at once;** you file neither yourself, and neither changes a file.

## Past its time

**A run not recorded within `housekeeping.minutes` is stopped:** the kit puts back what it changed (`git stash`, with
a message saying housekeeping; nothing lost, nothing committed) and Health says so. Recording it late does the same.
Don't restore the stash: the next housekeeping starts again from a clean tree.

## A long output

**Give any output over `trade.log_lines` lines to your `log-reader`,** with the command that wrote it, so a long log
fills its context, not yours, and read what it returns: the failing lines, each with its place and a one-line cause. It
changes nothing.
