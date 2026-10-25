---
title: Testing
tier: 01 Method
status: current — what "tests green" must include. Supersedes the retired Testing Policy
version: 1
source: The owner, 2026-09-28 — done means tests green and merged, and that is the whole proof; three rules restored from the retired Testing Policy on his instruction the same day
updated: 2026-09-28
tags: [method, shared, testing]
---

# Testing

**Done means tests green and merged.** **That is the whole proof: nobody re-verifies it before the
merge.** So "green" has to mean something.

## What a green run must include

- **The whole suite, not a subset.** A filtered run is not a green run.
- **The real exit code.** **Piping through `tail`, `head` or `grep` replaces it with that tool's
  exit code** — capture the status separately.
- **The count.** Report passed, failed, skipped, and expected failures. **A total nobody stated is a
  total nobody can check.**
- **Every skip named.** A skip states what it could not reach. An unexplained skip is a gap
  presented as a pass.

## Demonstrate before you change

**A change that fixes a defect commits the failing test first.** **A red you can construct is
evidence; a red you predict is a guess.** `weather_parser`'s rework did this: a second row differing
only in the redundant column, shown not to raise on the old schema, then closed.

## Break the code before you call a rare path tested

> **Before calling a rare path tested, break the code and watch the suite go red.**

**A suite that stays green when you remove the thing it is meant to check is not testing it.** **A
demonstration against real data tests the paths that data happens to take, and the paths worth guarding
are the rare ones** — the fallback, the tie, the reversal. **A corpus that cannot produce them is not
evidence they work.**

## Never fabricate a sample to fill a gap

> **A sample that did not happen is worse than a gap that is written down.**

**A fabricated sample teaches whatever is written against it to expect something that does not occur.**
**Record the gap and why it resists** — *"this pipe cannot produce `empty` because every live ticker
trades within the window"* is a materially different instruction from *"we have no sample."*

## What a test may not do

- **Write under the real trunk.** No test, tool or build writes there. **That includes a test that
  expects the write to be refused:** aim it at a pretend-live directory under `tmp_path`, marked by
  `ELIOT_TRUNK` or a `witness.log`, so a broken guard writes only there. **A safety test expects
  exactly one exception;** one that accepts two still passes when the guard is gone.
- **Copy more of the trunk than it reads.** **A test copies only what that component's tests read,
  never the whole trunk** — so a weather parser never holds the owner's email bytes in a temporary
  directory. **A copy is a disclosure even when it never reaches git.**
- **Read the owner's data and put it in an assertion.** Fixtures carry shapes, never contents.
- **Assume a clean tree.** **If the working tree is dirty, report it and stop** — a dirty tree is
  reported, not worked around.

## Checking your own checks

**A check that passes on every property its author thought of is not a check.** Verify the
population, not its endpoints: a count, a range and an absence of duplicates can all pass while the
thing itself is wrong.

## Reporting

**One letter to the `orchestrator` with the commit SHA.** Green, merged, and the one-line note of
any reversible choice you made inside your own repository.
