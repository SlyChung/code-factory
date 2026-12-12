I audited the 21 pages in `method/` against Claude Opus 5.5. The main problems are facts that the kit's own code and CHANGELOG now contradict, not dated prompting style. I wrote a report and a patch; nothing in the repo was changed, and I couldn't dry-run the patch (the command needed approval), so it hasn't been checked to apply cleanly.

**What's wrong (high confidence):**
1. **`vault-workers.md:47-58`** tells the vault how to brief a "second reader" worker it no longer has. That worker moved to the planner in v19.3 (CHANGELOG.md:463, 662), and `agents/vault/second-reader.md` doesn't exist.
2. **`spec-system.md`** still says the vault writes the board. Since v19.3 the planner writes goals and tasks. Its task-state table also describes old events, while `bin/board.py:1285` now works a task's state out from its orders.
3. **`board.md:61-63`** describes an "Until v19.2" period with two task states and a Health count of disagreements. v19.2 ended both.
4. **`vault-workers.md` examples** use `Spec/Clock.md`, but the vault's folder is `Specs/`. A vault that copies the scribe example would run `factory check vault` on a path that doesn't exist.

**Medium:**
- **Version history in the rules:** tags like "(v19.3)", "since v17.5", "as before", "retired in v19.3" are spread across 7 pages.
- **One owner's pronouns:** the pages call the owner "his" and quote "his words", in a kit that `foundations.md` rule 7 says must name no person.
- **`gap-hunt.md`:** "Run them in order" is applied to steps that are a coverage checklist; only the last two have a real order.

**Flagged without an edit (you decide):**
- **Which page wins a conflict:** `README.md`, `how-the-factory-works.md` and `foundations.md` each claim to rank highest.
- **What "done" means for an order:** `how-the-factory-works.md:33` says committed green; `board.md` says only when the inspector confirms.
- **Tests for unbuilt work:** `code-style.md:60` says they fail loudly; the pytest plugin marks them as expected failures and skips owner-run tests.
- **The vault's three-tool-call rule for sending a worker:** it also appears in the vault charter, so the page and charter need changing together.
- **Two smaller items:** whether `failure-modes.md` is a pile of one-off incidents, and bold on nearly every sentence.

**About the patch:**
- It updates the tests and the rendered `gap-hunt` skill that pinned the text it changes: `test_v18_3_pages.py`, `test_method_mail.py` and `agents/vault/skills/gap-hunt/SKILL.md`.
- It deliberately leaves four bold sentences unchanged ("Still waits as before:", "Run requests are unchanged:", and two "him" lines), because `tests/fixtures/v19_1_bold.json` pins them word for word. Changing them needs an entry in the kit's list of removed bold rules.
- `agents/vault/charter.md:119`, outside the `method/` scope, still lists the second reader. Change it along with finding 1.
- Git history was skipped because this worktree's `.git` is a file. Running the audit on the main checkout would let blame show which of the conflicting passages is newer.

This audit didn't run your code or prompts, so it hasn't measured what any change does. Run the kit suite before you commit, especially the bold-rule fixture tests.

Files are in /tmp/claude-0/s/166104152217/scratchpad:
- method-prompt-audit.md
- method-prompt-audit.patch