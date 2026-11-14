# Testing

**Done means tests green and merged.** **That is the whole proof: nobody re-verifies it before the
merge.** So "green" has to mean something.

## What a green run must include

- **The whole suite, not a subset.** A filtered run is not a green run.
- **The real exit code.** **Piping through `tail`, `head` or `grep` replaces it with that tool's exit
  code:** capture the status separately.
- **The count.** Report passed, failed, skipped, and expected failures. **A total nobody stated is a total
  nobody can check.**
- **Every skip named.** A skip states what it could not reach. An unexplained skip is a gap presented as a
  pass.

## Demonstrate before you change

**A change that fixes a defect commits the failing test first.** **A red you can construct is evidence; a
red you predict is a guess.**

## Break the code before you call a rare path tested

> **Before calling a rare path tested, break the code and watch the suite go red.**

**A suite that stays green when you remove the thing it is meant to check is not testing it.** **A
demonstration against real data tests the paths that data happens to take, and the paths worth guarding are
the rare ones:** the fallback, the tie, the reversal. **A corpus that cannot produce them is not evidence
they work.**

## Never fabricate a sample to fill a gap

> **A sample that did not happen is worse than a gap that is written down.**

**A fabricated sample teaches whatever is written against it to expect something that does not occur.**
**Record the gap and why it resists:** *"this source cannot produce an empty result, because every live
item updates within the window"* is a different instruction from *"we have no sample."*

## What a test may not do

- **Write to a real store.** No test, tool or build writes to the project's live data, its append-only
  records or anything production reads. **That includes a test that expects the write to be refused:** aim
  it at a pretend-live directory under the test's temporary folder, marked as such, so a broken guard
  writes only there. **A safety test expects exactly one exception;** one that accepts two still passes when
  the guard is gone.
- **Copy more of a real store than it reads.** A test copies only what its component reads. **A copy is a
  disclosure even when it never reaches git.**
- **Put the owner's data in an assertion.** Fixtures carry shapes, never contents.
- **Assume a clean tree.** **If the working tree is dirty, report it and stop.**

## The pending list

**A repository keeps `pending-requirements.txt` beside its tests:** one requirement ID a line, for each accepted
test whose code has not landed. **The list is never in a test,** so a frozen test is never touched to change it.

- **A listed test runs as strictly expected to fail.** The suite stays green while the code is unwritten, and
  **a listed test that starts passing turns the suite red,** so the code cannot land without its ID coming off.
- **A listed ID with no test behind it is an error.**
- **Pending is per test:** under a listed ID, a test marked existing still runs and passes, so one requirement may
  carry adopted tests and new ones (an adoption order); an ID whose every test is marked existing is never listed.
- **A frozen test must be one that can pass:** its tests commit says, per new test, what it passes when, and the
  inspector refuses two that cannot both hold before freezing them.
- **The trade adds the IDs with the tests commit and takes them off with the code.** The inspector refuses a
  task done while any of its IDs is listed.
- **On a merge, only a requirement that is not listed can break.**
- **The kit's pytest plugin enforces all of this:** `testing/factory_req.py`, loaded with `-p factory_req`.
- **A rewritten test** (a task's `replaces:`, `method/spec-system.md`) carries its new ID, listed like any other.

## Write the exclusion into the command

**A test that must not run goes in the command as an exclusion, not in prose.** A brief that said "do not
run X" was obeyed as written and violated in effect when the runner discovered X.

## Checking your own checks

**A check that passes on every property its author thought of is not a check.** Verify the population, not
its endpoints: a count, a range and an absence of duplicates can all pass while the thing itself is wrong.

## Reporting

**One done letter, To: orchestrator, with the commit SHA** (`mail/templates/done.md`): green,
merged, the counts, and one line for any reversible choice you made inside your own repository.
