# Prompt audit: `method/`

## Assumptions and coverage

- **Project root:** the working directory (the `v197` worktree of code-factory). **Scope:** the request named `method`, so only the 21 pages in `method/` were audited. To check facts, I also read the root `CLAUDE.md`, `CHANGELOG.md` (v19.2 and v19.3 sections), `bin/board.py` (`task_state`), `testing/factory_req.py`, `bin/kitskills.py` and the tests that assert page text. Nothing else outside `method/` was audited.
- **Target model:** Claude Opus 5.5, the model running this audit. The request named no model, and these pages are instruction text that the factory's Claude Code agents read. The kit fixes the subagents' models (haiku/sonnet/opus in `agents/*/*.md`), but no method page pins one.
- **Git history: skipped.** `.git` here is a file, because this is a `git worktree` checkout. Run the audit on the main checkout to get blame-based provenance. Without history, no conflict below could be ordered by date.
- **Searches:** I searched with the shell's `grep`, which on some builds skips files listed in `.gitignore`. One search for the changed strings across `tests/` needed approval and was re-run in a narrower form. No symbolic links were found in the project.
- **Patch check:** I could not run `patch --dry-run` (it needed approval), so the patch has not been checked mechanically. Every hunk was written from the files' exact text.
- .env files, credential files, private keys, and a coding agent's settings and MCP files are outside this audit, so a prompt or model ID kept in one may not have been checked.

## Summary

The biggest problems are **stale facts that the kit's own code and CHANGELOG contradict**, not dated prompting style:

1. `vault-workers.md` still briefs a **"second reader" worker that the vault no longer has**. It moved to the planner in v19.3 (CHANGELOG.md:463, 662), and `agents/vault/second-reader.md` no longer exists.
2. `spec-system.md` still says **the vault writes the board**, and its task-states table reads floor events. Since v19.2/v19.3, the planner writes goals and tasks, and `bin/board.py:1285 task_state()` works the state out from order statuses.
3. `board.md:61-63` describes a **"Until v19.2" dual-state period** that v19.2 ended.

Next come version-tag and "as before" narrative (Group 1d/2) and, in a kit that rule 7 requires to be generic, **one particular owner's pronouns and quoted words**.

| Group | Findings |
|---|---|
| 1 – Dated prompt text | 2 (1 medium, 1 low flag) |
| 2 – Brittle skill/config files | 10 (5 high, 2 medium, 3 flags) |
| 3 – Tool descriptions | not applicable (no tool definitions in `method/`) |
| 4 – Request config and architecture | not applicable (no request-building code in `method/`) |

This audit did not run your code or prompts, so it has not measured what any change does on your project. Test each change before you rely on it.

---

## Findings

### 1. The vault's "second reader" worker no longer exists — High · `remove`
- **Location:** `method/vault-workers.md:47-58`
- **Evidence:** `## The second reader` … "Reads one goal as the trade that will build it would, before the goal opens, and returns its design gaps by kind."
- **Pattern:** Group 2, Volatile specifics.
- **Why it's stale:** CHANGELOG.md:463 says "The vault's `second-reader` moves to the planner", and :662 lists it as retired. `agents/vault/` has only `reader`, `scribe` and `mail-clerk`. The gap hunt also moved from the vault to design sessions (CHANGELOG v19.3, "The gap hunt as the vault's"). A vault that follows this page would brief a subagent it cannot start.
- **Action:** remove the section. The patch also updates `tests/test_v18_3_pages.py:71,74`, which asserts the heading and four examples. **Out of scope, edit together:** `agents/vault/charter.md:119` still lists "the second reader".

### 2. The board is "written by the vault" — High · `rewrite`
- **Location:** `method/spec-system.md:9`, `:149-150`
- **Evidence:** "| Written by | the vault | the vault | …"; "**The vault writes it; the kit moves a task's state.**"
- **Pattern:** Group 2, Volatile specifics / contradicting instructions.
- **Why it's stale:** `board.md:99-101` and CHANGELOG.md:452-453 give `add goal`, `add task` and `add requirement` to the planner ("the vault no longer runs…"). `how-the-factory-works.md:12` agrees with them. The vault keeps `priority` and `set`.
- **Action:** rewrite to "the planner, through `factory board`; the vault ranks its tasks; the kit works out a task's state from its orders."

### 3. "Until v19.2" dual task state — High · `remove`
- **Location:** `method/board.md:61-63`
- **Evidence:** "Until v19.2 the record also keeps each task's and goal's state, moved by today's events; Health counts the tasks … whose two states disagree."
- **Pattern:** Group 2, Volatile specifics / History narratives.
- **Why it's stale:** the CHANGELOG v19.2 entry, "K8 · The worked-out state takes over… Health's disagreement count goes", and `bin/board.py:1285`.
- **Action:** remove the sentence. Keep "A task with no orders keeps the state it was recorded with" (`task_state` returns `None` for such a task).

### 4. Task-state table reads floor events the kit no longer reads — High · `rewrite`
- **Location:** `method/spec-system.md:239-244`
- **Evidence:** "| … | handed over or dispatched |", "`done accepted`", "| not proven … | proposed done | open | `done not accepted` |"
- **Pattern:** Group 2, Volatile specifics.
- **Why it's stale:** `bin/board.py:1285-1304` derives a task's state from its orders' statuses. A picked order makes the task claimed, held or stuck makes it held, all reported or done makes it proposed done, and all done makes it done. A denial sends the order back to picked (claimed) or open, not straight to open.
- **Action:** rewrite the rows from `task_state()`, keeping the header that `tests/test_v18_2_pages.py:106` asserts. The proposed wording is mine, so check it against `task_state` before you take it.

### 5. Example briefs use `Spec/` where the vault uses `Specs/` — High · `rewrite`
- **Location:** `method/vault-workers.md:44-45, 82, 84, 86, 119`
- **Evidence:** "`Spec/Clock.md`", "`Spec/Interfaces/Store.md`", "factory check vault Spec/Clock.md …"
- **Pattern:** Group 2, Volatile specifics. Worked examples are the strongest signal in a prompt and get copied.
- **Why it's stale:** `spec-system.md:20`, `vault-layout.md:26-27` and `generated-files.md:27` all name `Specs/<Area>/<Page>.md`. Copying the scribe example gives `factory check vault` a path that doesn't exist.
- **Action:** use `Specs/Timekeeping/Clock.md` and `Specs/Interfaces/Store.md`. This is merged into finding 1's hunk because the lines are adjacent.

### 6. `code-style.md` says unbuilt-work tests fail; the plugin marks them strict expected failures — High · `flag`
- **Location:** `method/code-style.md:60` vs `method/testing.md:75`, `testing/factory_req.py:108,110`
- **Evidence:** "A test for unbuilt work fails loudly with a named reason, never skips."
- **Pattern:** Group 2, Instructions that contradict each other.
- **Why it's stale:** the plugin adds `xfail(strict=True)` to pending tests, which keeps the suite green, and **skips** `run:: owner` tests. An agent following code-style.md would turn the suite red or fight the plugin.
- **Why it's a flag:** the passage that would change is a prohibition ("never skips"). A suggested replacement: "A test for unbuilt work goes on the pending list (`testing.md`) and runs as an expected failure; only a `run:: owner` test is skipped, by the plugin."

### 7. Version tags and "as before" narrative — Medium · `rewrite`
- **Location:** `board.md:50, 99, 121`; `change-orders.md:111`; `gap-hunt.md:3`; `how-the-factory-works.md:11, 12, 83`; `may-do-without-asking.md:29`; `vault-layout.md:27`; `working-with-the-owner.md:39, 110-111`
- **Evidence:** "(v19.3)", "(v18.5; …)", "(since v17.5 no agent writes any)", "`--ready` retired in v19.3", "goes to him as before", "(v16.8)", "as now"
- **Pattern:** Group 2, History narratives; 1d, Migration-relative phrasing.
- **Why it's obsolete:** an agent reads these pages as the current rules, and version tags and "as before" make it read each rule as a diff against a past it never saw. The authority is the rule, not the release that introduced it, and the CHANGELOG already keeps the history.
- **Action:** drop the tags and the relative phrasing and keep the rule. The patch updates `tests/test_method_mail.py:247`, which asserts "`--ready` retired in v19.3". **Left in place on purpose:** "**Still waits as before:**" (`working-with-the-owner.md:67`) and "**Run requests are unchanged:**" (:109), because `tests/fixtures/v19_1_bold.json` pins them word for word. Changing them needs a `REMOVED` entry under the kit's bold-rule convention.

### 8. A generic kit fixes one owner's pronouns and words — Medium · `rewrite`
- **Location:** `foundations.md:8, 16`; `gap-hunt.md:5`; `how-the-factory-works.md:81`; `working-with-the-owner.md:3-5, 7-8, 54-55, 94, 96, 110, 116`
- **Evidence:** "His rule, in his words: *"if a design question reaches me…"*", "anything touching his data", "The owner's data stays his"
- **Pattern:** Group 2, Instructions that contradict each other (`foundations.md` rule 7, "The kit is generic: no project's name, path or person in it", and CLAUDE.md "Generic means generic"). Every factory installs these pages.
- **Action:** say "the owner" / "the owner's", and give the quoted rule as the rule. The patch updates the needle in `tests/test_method_mail.py:106`. **Left in place on purpose:** the bold "**Only an emergency reaches him at once:**" (:54) and "**It is written for a design session to read with him:**" (:101), which are pinned by `tests/fixtures/v19_1_bold.json`. Note that `foundations.md` says only the owner changes it.

### 9. "Run them in order" for a coverage checklist — Medium · `rewrite`
- **Location:** `method/gap-hunt.md:34`, rendered into `agents/vault/skills/gap-hunt/SKILL.md:10`
- **Evidence:** "Run them in order, for a goal before it opens."
- **Pattern:** 1c, Step-by-step choreography for judgment tasks.
- **Why it's obsolete:** steps 2-7 are kinds of reading to cover, and none depends on another. Only step 8 (file what you found) and step 9 (after the build) have a real order. A forced order over-constrains the current models' own plan.
- **Action:** say which steps are coverage and which are ordered. The rendered SKILL.md copy is updated in the same patch, as `bin/kitskills.py` would render it.

### 10. Rule precedence: three pages each claim the top — High · `flag`
- **Location:** `method/README.md:9` ("Where another page disagrees, this one wins", about how-the-factory-works); `how-the-factory-works.md:3-4` ("where another page disagrees with these two, these two win", meaning itself and the project's rules page); `foundations.md:3-6` ("Every other rule … is judged against these eight")
- **Pattern:** Group 2, Instructions that contradict each other.
- **Why:** an agent that finds a conflict gets three different tie-breakers, and the project rules page is ranked above or level with the method pages depending on which page it reads. Neither history nor code settles it, and the change would rank rules, so this is a flag. You decide one order, for example foundations > how-the-factory-works > other method pages > the project's page for its own additions, and state it once.

### 11. Order "done" means two things — High · `flag`
- **Location:** `how-the-factory-works.md:33` vs `board.md:43-44`, `foundations.md:14`
- **Evidence:** "**An order is done when its trade has committed it green.**" Under `board.md`, an order committed green is `reported`, and becomes `done` only on the inspector's `rule confirm`.
- **Why it's a flag:** the wording is a definition the other rules depend on, and the bold sentence may be pinned by the bold-rule fixtures (not checked). Suggested wording: "**An order is reported when its trade has committed it green,** and done when the inspector confirms it."

### 12. "Only the vault edits the vault" — Medium · `flag`
- **Location:** `spec-system.md:34`
- **Why:** the kit and the planner write `Board/record/` and the rendered notes in the vault's repository (`board.md:8, 26`), and the inspector's exception is already named. This is a restriction, so rewriting it would loosen it. Name the planner's and the kit's `factory board` writes as exceptions, as the inspector's is.

### 13. `code-style.md` says project rules live in each repository's `CLAUDE.md` — Medium · `flag`
- **Location:** `code-style.md:3` vs `how-the-factory-works.md:144-147` ("A component's `CLAUDE.md` is not where its rules live") and `foundations.md` rule 6.
- **Why:** these conflict on where a repository's rules live, and the repository can't say which is meant. Probably meant: "a repository's own description, linter and formatter live in its `CLAUDE.md`".

### 14. Vault delegation threshold "three or more tool calls" — Medium · `flag`
- **Location:** `vault-workers.md:12-13`, and the same rule in `agents/vault/charter.md:126` (out of scope, pinned by `tests/test_v18_3_pages.py:51`)
- **Pattern:** 1d, Standing delegation mandates. The target's guidance (Claude Opus 5 → Opus 5.5) is that work you could finish in a handful of tool calls stays in the main loop.
- **Why it's a flag:** the rule's real reason, cheaper worker models keeping the expensive context small, is sound and should stay. Rewriting only the page would contradict the charter. Rewrite both together to drop the call count and keep the reason. For example: "Send a worker when a job would bring more into your context than you need afterwards: several pages to read or edit, or an inbox to digest. Its reading happens on a cheaper model and only its result comes back. A few reads or a single edit you make yourself." Then re-test the vault's token spend.

### 15. `failure-modes.md` reads as incident accretion — Low · `flag`
- **Pattern:** Group 2, Recency trap; 1d, Patch accretion.
- Several lines are general epistemic advice that current models already follow ("If the page is readable, read it", "'X reports Y' and 'Y' are different claims", "An aggregate claim needs a warrant per part"). Others are factory mechanics only this kit knows (file before poke, a broken `@import`, a finished subagent has no mailbox, `CLAUDE.md` self-modification), and those should stay. With no history, I can't tell which failures still reproduce. Test removing the generic ones on real tasks before cutting them.

### 16. A bold rule in nearly every sentence — Low · `flag`
- **Pattern:** 1a, Pressure language (emphasis density).
- Bold marks almost every rule sentence, so bold no longer marks priority. It is a house convention that the kit's bold-rule fixture tests depend on, not caps-lock urgency, so the audit proposes no change. If you thin it out, keep bold for the few rules agents actually miss.

---

## Proposed diff

**File:** `/tmp/claude-0/s/166104152217/scratchpad/method-prompt-audit.patch` (apply from the repo root with `git apply` or `patch -p1`).

It covers findings 1, 2, 3, 4, 5, 7, 8 and 9. The test and rendered-skill updates those removals need are included:
- `tests/test_v18_3_pages.py` (three worker briefs, three examples)
- `tests/test_method_mail.py` (the foundations needle and the `--ready` needle)
- `agents/vault/skills/gap-hunt/SKILL.md`

The Group 2 hunks (1-5, 7, 8) are proposed for you to confirm; none is applied. Before committing:
- Run the kit suite, especially the bold-rule fixture tests (`tests/test_v19_2_pages.py` and the related tests).
- Run `bin/kitskills.py`'s rendered-skill check.
- Change `agents/vault/charter.md:119` with finding 1.
