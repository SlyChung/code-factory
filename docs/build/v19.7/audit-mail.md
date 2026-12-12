# Prompt audit: `mail/`

I didn't change any project files. The proposed diff is saved at `/tmp/claude-0/s/389796876393/scratchpad/mail-prompt-audit.patch`. I tried to dry-run it with `patch --dry-run`, but the command needed approval and I didn't wait for it, so the patch hasn't been tested. Every hunk copies its lines exactly from the files as they are now.

**What I assumed**
- **Project root:** the working directory, `…/scratchpad/v197`.
- **Scope:** the `mail/` directory, which has 5 files: `PROTOCOL.md`, `README.md`, and three templates (`install-report.md`, `issue.md`, `ruling.md`). I read nothing outside `mail/` except to check facts: `hooks/drain_inbox/drain-inbox.sh`, `agents/README.md`, `method/working-with-the-owner.md`, `tests/test_method_mail.py`, `tests/fixtures/v19_1_bold.json`, and search results. There are no symbolic links in the project.
- **Target model: Claude Opus 5.5.** These files are read by Claude Code agents. `bin/fleetmodels.py` only uses unversioned names like `opus` or `sonnet`. I didn't read the agents' `settings.json` files (see below), so I couldn't see a versioned model pin. Opus 5.5 is the model running this audit.
- **No git history.** `.git` here is a file because this is a `git worktree` checkout. Running the audit on the main checkout would show which lines are older when two rules disagree.
- .env files, credential files, private keys, and a coding agent's settings and MCP files are outside this audit, so a prompt or model ID kept in one may not have been checked.

**Summary.** The surface is mostly clean. It's a tight protocol where nearly every "never" comes with a reason or a real constraint. The two most useful findings are factual:
- `PROTOCOL.md:166` says the drain hook "only runs at the first stop", but the hook runs at every stop.
- `README.md:25-27` tells senders to delete a `Component:` line and fill `{{component}}`, but no current template has either.

Two places where the protocol disagrees with itself involve prohibitions, so they're flagged for you to decide, not rewritten.

**Findings by group:**
- **Group 1 (prompt wording):** 1, flag only.
- **Group 2 (configuration files):** 6. That's 3 stale facts, 1 history-narrative finding, and 2 conflicts.
- **Group 3 (tool descriptions):** not applicable.
- **Group 4 (request code):** not applicable.

This audit did not run your code or prompts, so it has not measured what any change does on your project. Test each change before you rely on it.

## Findings

**1. `mail/PROTOCOL.md:166`**: stale fact (Group 2, out-of-date details). High confidence, rewrite.
- **Text:** "the hook only runs at the first stop."
- **Why:** The same page says the hook "runs when a session tries to end its turn" (line 160) and that a finished item is shown "at every stop" (line 169). The hook agrees: `hooks/drain_inbox/drain-inbox.sh:174` lists finished items "at EVERY stop". The point of the line is that nothing runs before the first stop.
- **Replacement:** "the hook first runs at your first stop." The changed words aren't bold, so the bold-sentence test is unaffected.

**2. `mail/README.md:25-27`**: stale fact. High confidence, rewrite.
- **Text:** "`{{component}}` and `{{release}}` are filled by the sender. Delete the `Component:` line when there is none…"
- **Why:** The only templates with a header block are `issue.md` and `install-report.md` (`tests/test_method_mail.py:39`), and neither has a `Component:` line or `{{component}}`. `agents/README.md:44-51` doesn't list `{{component}}`.
- **Replacement:** name `{{stem}}` and `{{release}}`, and keep the instruction to delete the closing comment.

**3. `mail/README.md:6`**: stale fact. High confidence, rewrite.
- **Text:** "one letter per occasion, with the header block in place."
- **Why:** `ruling.md` has no header block. It describes the body that the MCP server's `rule` tool writes, which is why it's left out of the header test.

**4. `mail/README.md:8, 13, 14, 16, 18, 20`**: history narratives (Group 2). Medium confidence, remove.
- **Text:** the version tags `(v19.2)`, `(v18.7)`, `(v15.2)`, `(v18.4)` ×2, and `(v16.8)`.
- **Why:** These tags record when each rule arrived, but the agents need only the rule. No test checks these strings. `test_method_mail.py:616` splits the text on "`factory board run`", and that still works without the tag.

**5. `mail/PROTOCOL.md:78` and `:189` vs `mail/templates/install-report.md:2,14`**: two rules disagree (Group 2). Flag only, because it's a prohibition.
- **The conflict:** The protocol says "No agent but the vault writes to the owner." The install report goes from the millwright `To: the owner` and calls itself "The one letter the millwright files in the owner's mailbox". `method/working-with-the-owner.md:109-110` confirms that exception. An agent that reads only the protocol sees a flat ban.
- **Suggestion:** add a plain, non-bold sentence after line 78, for example: "The millwright's install report (`templates/install-report.md`) is the one exception: it answers the owner's own `factory apply`." The bold sentence itself is pinned by `tests/fixtures/v19_1_bold.json`.
- **Your call:** whether the exception belongs in the protocol.

**6. `mail/PROTOCOL.md:26` vs `:199-200`**: two rules disagree (Group 2). Flag only, because it's a prohibition.
- **The conflict:** "nobody: an edit or a delete of any letter, author included" against "Editing one wakes every agent" and "Amend by appending a dated, signed block" for broadcasts, which line 201 also calls letters.
- **Your call:** either make the table say broadcasts may be amended by appending, or drop the amend rule.

**7. `mail/PROTOCOL.md`, whole page**: pressure language (Group 1, emphasis). Low confidence, flag only.
- **What:** most sentences are in bold, so bold no longer tells the model which rules matter most. Current models follow plainly stated rules.
- **Why only a flag:** bold is how this kit marks a rule, and `tests/test_v19_2_pages.py:166` requires every bold sentence from v19.1 to stay. Toning it down is a decision for the whole kit, not a line edit.

**Not a finding:**
- The two retired stems, `a work package` and `an inspection`, stay in the stems table. `test_stems_match_the_mailroom` and the "retired (v19.2)" checks (`test_method_mail.py:336,345`) tie the table to what the MCP server accepts.
- `400 words at most` is a limit the kit enforces (`caps.letter` in `hooks/capcheck/`), so it's real.

## Proposed diff

This covers findings 1 to 4. Findings 5 to 7 are flags, so they have no edits. Each finding below is its own hunk, so you can take them separately.

```diff
--- a/mail/PROTOCOL.md
+++ b/mail/PROTOCOL.md
@@ -166,1 +166,1 @@   # finding 1
-- **Check your inbox when a session starts;** the hook only runs at the first stop.
+- **Check your inbox when a session starts;** the hook first runs at your first stop.
--- a/mail/README.md
+++ b/mail/README.md
@@ -6,1 +6,1 @@   # finding 3
-- `templates/`: one letter per occasion, with the header block in place.
+- `templates/`: one letter per occasion. `issue.md` and `install-report.md` carry the header block; `ruling.md` shows the body the MCP server's `rule` tool writes.
@@ -25,3 +25,2 @@   # finding 2
-`{{...}}` placeholders are the ones listed in `agents/README.md`; `{{component}}` and `{{release}}` are
-filled by the sender. Delete the `Component:` line when there is none, and the closing comment before
-filing.
+`{{stem}}` and `{{release}}` are filled by the sender: your stem, and the kit release. Delete the closing comment
+before filing.
```

Finding 4 removes the ` (vN.N)` tag on README lines 8, 13, 14, 16, 18 and 20 and changes nothing else. All six hunks are written out in full in the patch file.

None of the edited phrases appear in any test (I searched `tests`, `bin`, `hooks`, `factory_mcp` and `monitor`). Still, run `tests/test_method_mail.py` and `tests/test_v19_2_pages.py` after applying.