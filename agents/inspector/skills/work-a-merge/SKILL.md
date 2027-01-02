---
name: work-a-merge
description: The test-runner from the commit last checked to the newest, the rows, the citations, then `checked`. Use when you pick a merge order.
---

<!-- Rendered from method/inspection.md by bin/kitskills.py: edit the page, never this file. -->

## Working a merge order

A merge order names a repository and its newest commit; the kit makes one for each repository with a commit you
have not checked, and moves its commit while it waits; its own merges of what you confirmed make none. It is never reported done and never ruled on.

1. **Brief the `test-runner`** with the repository, the commit you last checked there (the order's `from`), the
   order's commit and the whole suite; it reads the pending list there and returns its IDs, and each test with no
   requirement tag. **A requirement on its pending list is not built yet and cannot break; a listed test that passes,
   or a listed ID with no test, is a red suite: report it.** A line that names tests lists those alone: the ID's others
   can break.
2. **Write every requirement's row as it now stands, `failing` or `passing`, at that commit:** a failing one, **tell
   the vault** the requirement and the section it proves; one passing again clears the break. **One an inspection had
   confirmed is a fault found later: record it,** `factory board fault <wo> ...`, on the order that covered it.
3. **A test with no requirement tag shouldn't exist:** report it to the vault. **A merge tied to no task is drift:**
   tell the vault what it changed. A test rewritten or retired in the accepted tests commit of a task whose spec requirement the
   spec changed or dropped, or whose `replaces:` names it, is not a break.
4. **Run `factory check citations` with these readings:** a citation of the vault by path, by section number or of a
   page that is gone breaks when the vault moves it; tell the vault each new one, with its line.
5. **Record the commit you checked: `factory board checked <wo> <commit>`.** The kit closes the order, and the next
   merge order there starts from it.
