---
name: tests-stage
description: How a tests order is written: tagging, adopting, retiring, the pending list, and what the inspector refuses. Use when writing a tests order's tests.
---

<!-- Rendered from method/testing.md by bin/kitskills.py: edit the page, never this file. -->

## The tests order

**Every test proves one requirement, and says which:** it is tagged with the requirement's ID (in Python,
`@pytest.mark.req("clock-t2-r1")`), and the requirement names the spec section it proves. **An untagged test is
refused,** and a test the trade did not mean to keep is deleted, never left untagged.

- **A new test fails on the current code.** It is the proof the code isn't there yet.
- **A requirement the code already meets gets a test marked as covering existing behaviour,** which passes. That is
  how an existing test is adopted: tagged with the ID and marked, never copied.
- **A test that needs root, a network or real data: its requirement is marked `run:: owner` and the test
  `run="owner"`;** the trade doesn't run it.
- A task's `replaces:` (`method/spec-system.md`) names the requirements whose behaviour changes. A test tagged only
  with replaced IDs is rewritten to the new behaviour, tagged with the task's own ID and failing on the current
  code, or retired where the behaviour goes away. **No other frozen test is touched.**
- **Each new test comes with one line, "passes when …":** what makes it pass.

What the inspector refuses at the tests commit, naming the test or the pair: an untagged test; a test that pins
more than its requirement (setup asserted as outcome); a fixture that contradicts its own assertion; two tests that
cannot both pass; a changed frozen test whose requirements are not all in `replaces:`; a new test that already passes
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
  `clock-t2-r1 tests/test_clock.py::test_new`, several apart by spaces. Its accepted tests still run and pass, untouched.
- **A frozen test must be one that can pass:** its tests commit says, per new test, what it passes when, and the
  inspector refuses two that cannot both hold before freezing them.
- **The trade adds the IDs with the tests commit and takes them off with the code.** The inspector refuses a
  task done while any of its IDs is listed.
- **On a merge, only a requirement that is not listed can break.** A line that names tests lists those alone: the ID's
  others can break.
- **The kit's pytest plugin enforces all of this:** `testing/factory_req.py`, loaded with `-p factory_req`.
- A rewritten test (a task's `replaces:`, `method/spec-system.md`) carries its new ID, listed like any other.
