# Testing

**Done means tests green and merged.** **Green and merged is what the trade reports; the inspector's run at
that commit confirms it.** An order in its own copy is reported green there, and the kit merges it once confirmed (`method/merging.md`). So "green" has to mean something.

## What a green run must include

- **The whole suite, not a subset.** A filtered run is not a green run.
- **The real exit code.** **Piping through `tail`, `head` or `grep` replaces it with that tool's exit
  code:** capture the status separately.
- **The count.** Report passed, failed, skipped, and expected failures. A total nobody stated is a total
  nobody can check.
- **Every skip named.** A skip states what it could not reach. An unexplained skip is a gap presented as a
  pass.

## Demonstrate before you change

**A change that fixes a defect commits the failing test first.** A red you can construct is evidence; a
red you predict is a guess.

## Break the code before you call a rare path tested

> **Before calling a rare path tested, break the code and watch the suite go red.**

A suite that stays green when you remove the thing it is meant to check is not testing it. A
demonstration against real data tests the paths that data happens to take, and the paths worth guarding are
the rare ones: the fallback, the tie, the reversal. A corpus that cannot produce them is not evidence
they work.

## Never fabricate a sample to fill a gap

> **A sample that did not happen is worse than a gap that is written down.**

A fabricated sample teaches whatever is written against it to expect something that does not occur.
**Record the gap and why it resists:** *"this source cannot produce an empty result, because every live
item updates within the window"* is a different instruction from *"we have no sample."*

## What a test may not do

- **Write to a real store.** No test, tool or build writes to the project's live data, its append-only
  records or anything production reads. **That includes a test that expects the write to be refused:** aim
  it at a pretend-live directory under the test's temporary folder, marked as such, so a broken guard
  writes only there. **A safety test expects exactly one exception;** one that accepts two still passes when
  the guard is gone.
- **Copy more of a real store than it reads.** A test copies only what its component reads. A copy is a
  disclosure even when it never reaches git.
- **Put the owner's data in an assertion.** Fixtures carry shapes, never contents.
- **Assume a clean tree.** **If the working tree is dirty, report it and stop,** since a run on it proves no commit.

## The tests order

**Every test proves one requirement, and says which:** it is tagged with the requirement's ID (in Python,
`@pytest.mark.req("clock-store-commits-r1")`). **An untagged test is
refused,** and so is a tag that is in neither the spec, nor a task, nor the old tags; a test the trade did not mean to keep is deleted, never left untagged.

- **A test from before this factory keeps its old tag,** and counts for the requirement `Board/Old tags.md` lists beside it
  (`| Old tag | Requirement |`, a row a pair). `factory check` names one not listed, and refuses the list where an old
  tag is also a requirement's name today.
- **A new test fails on the current code.** It is the proof the code isn't there yet.
- **A requirement the code already meets gets a test marked as covering existing behaviour,** which passes. That is
  how an existing test is adopted: tagged with the ID and marked, never copied.
- **A test that needs root, a network or real data: its requirement is marked `run:: owner` and the test
  `run="owner"`;** the trade doesn't run it.
- An order may change the frozen tests of a requirement it covers that the spec changed or dropped since they were accepted
  (`method/spec-system.md`). A task's `replaces:` adds those of other tasks' own that it names. Each is rewritten to the
  new words, failing on the current code, or retired where the behaviour goes away. Its tag stays, but one of a replaced
  requirement takes the task's own ID. **No other frozen test is touched.**
- **Each new test comes with one line, "passes when …":** what makes it pass.

What the inspector refuses at the tests commit, naming the test or the pair: an untagged test; a test that pins
more than its requirement (setup asserted as outcome); a fixture that contradicts its own assertion; two tests that
cannot both pass; a changed frozen test the order may not change; a new test that already passes
and is not marked existing.

## The pending list

**A repository keeps `pending-requirements.txt` beside its tests:** one requirement ID a line, for each accepted
test whose code has not landed. **The list is never in a test,** so a frozen test is never touched to change it.

- **A listed test runs as strictly expected to fail.** The suite stays green while the code is unwritten, and
  **a listed test that starts passing turns the suite red,** so the code cannot land without its ID coming off.
- **A listed ID with no test behind it is an error.**
- **Pending is per test:** under a listed ID, a test marked existing still runs and passes, so one requirement may
  carry adopted tests and new ones (an adoption order); an ID whose every test is marked existing is never listed.
- **A requirement built once, and since widened, lists only its new tests,** named after its ID:
  `clock-store-commits-r1 tests/test_clock.py::test_new`, several apart by spaces. Its accepted tests still run and pass, untouched.
- **A frozen test must be one that can pass:** its tests commit says, per new test, what it passes when, and the
  inspector refuses two that cannot both hold before freezing them.
- **The trade adds the IDs with the tests commit and takes them off with the code.** The inspector refuses a
  task done while any of its IDs is listed.
- **On a merge, only a requirement that is not listed can break.** A line that names tests lists those alone: the ID's
  others can break.
- **The kit's pytest plugin enforces all of this:** `testing/factory_req.py`, loaded with `-p factory_req`.
- A rewritten test is listed like any other: by its name, where the requirement's other tests stay as they are.

## Write the exclusion into the command

**A test that must not run goes in the command as an exclusion, not in prose.** A brief that said "do not
run X" was obeyed as written and violated in effect when the runner discovered X.

## Checking your own checks

**A check that passes on every property its author thought of is not a check.** Verify the population, not
its endpoints: a count, a range and an absence of duplicates can all pass while the thing itself is wrong.

## A proof says what proves it

**A run request that reads a requirement's result names it (`requirement:`) and says what proves it (`expect:`).**
A proof's `expect:` is written from the requirement's own words before the request is filed: the line or the count
the output must show, never what the last run happened to print. A run that exits 0 without it is not a clean run.

## Reporting

**One done form per order, with the commit SHA** (`factory board done`, `method/the-loop.md`): green,
merged, a test for each requirement; the counts and any reversible choice you made go in the commit message.
