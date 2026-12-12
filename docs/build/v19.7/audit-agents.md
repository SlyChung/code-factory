# Prompt audit of `agents/`

I audited the files under `agents/` and didn't change any of them. The proposed diff is in `/tmp/claude-0/s/816652563229/scratchpad/prompt-audit-agents.diff`.

**Scope and assumptions**
- **Project root:** the working directory. I read the 79 instruction files under `agents/`: charters, overlays, the `CLAUDE.md` files, subagent definitions, skills, vault templates and `agents/README.md`. Outside that folder I only read a few spots in `hooks/factory_config.py`, `hooks/write_fence/hook.py`, `hooks/capcheck/capcheck.py`, `bin/board.py` and `method/vault-workers.md`, to check facts the files state.
- **Not read:** the five `settings.template.json` files. They are agent settings files, which can hold secrets. .env files, credential files, private keys, and a coding agent's settings and MCP files are outside this audit, so a prompt or model ID kept in one may not have been checked.
- **Git history skipped:** `.git` is a file here, because this is a `git worktree` checkout. Running the audit from the main checkout would include history. Without it, I couldn't tell which of two conflicting lines is newer.
- **Target models:** your request named no model, so the charters are judged against Claude Opus 5.5. The kit's defaults put the vault and planner on `opus` (Opus 5.5) and the trade, inspector and millwright on `sonnet` (Sonnet 5.5), per `hooks/factory_config.py:282-288`. Subagent definitions are judged against the model they pin: `haiku` (Haiku 5.5), `sonnet` (Sonnet 5.5), `opus`, or `inherit` (Opus 5.5).
- **Skills are generated:** each `SKILL.md` is built from a `method/*.md` page by `bin/kitskills.py`. Any change to a skill belongs in that page, not in the `SKILL.md`.

**Summary.** The files have no capitalised `MUST`/`CRITICAL` warnings, no "think step by step" prompts, no word limits and no retired model names. The highest-impact findings:
1. **Stale facts:** the vault charter names a worker the vault no longer has, and `agents/README.md`'s lists of each agent's subagents and default settings disagree with the kit's code.
2. **Bold everywhere:** almost every sentence of the five charters is bold, so the emphasis no longer marks anything.
3. **Two delegation rules that always fire:** they hand work to subagents even when it is small.

Counts:
- Group 1 (dated prompt text): 3 findings to fix and 3 to flag.
- Group 2 (stale or conflicting instructions): 2 to fix and 2 to flag.
- Group 3 (tool descriptions): 0. The subagent descriptions are routing text, and the charters name each subagent explicitly anyway.
- Group 4 (request config): doesn't apply, since there's no request-building code in `agents/`. The check for duplicate subagents produced 1 flag.

## Findings

**H1. The vault charter names a "second reader" the vault no longer has** (high confidence, Group 2, stale fact)
- **Where:** `agents/vault/charter.md:119`, "the reader, the second reader, the scribe and the mail clerk".
- **Why it's wrong:** `hooks/factory_config.py:323` gives the vault only `reader`, `scribe` and `mail-clerk`, with the note "second-reader is the planner's" (since v19.3). There is no `agents/vault/second-reader.md`.
- **Proposed:** rewrite the line to drop the second reader.
- **Same stale text elsewhere:** `method/vault-workers.md:47-58` still has a "The second reader" section. It's outside the scope you named, so I left it out of the diff.

**H2. `agents/README.md` is out of date** (high confidence, Group 2, stale fact)
- **What's stale:**
  - Line 10 and lines 73-75 say the trade has "five subagents"; the code lists seven, including `log-reader` and `housekeeper`.
  - Line 9 lists none of the inspector's three subagents.
  - Lines 85-95 describe "the vault's two readers" (`reader`, `second-reader`).
  - Line 67 gives the inspector's context as 400000; the code says 200000.
- **Contradicted by:** `hooks/factory_config.py:282-288` and `:321-328`.
- **Proposed:** rewrite, in three hunks. No agent loads this file, so this only affects people reading it.

**M1. Bold on nearly every sentence** (medium confidence, Group 1a/1c, emphasis)
- **Where:** all five charters. The trade charter has 70 bold spans in 149 lines; the vault charter has 86 in 159.
- **Why it matters:** when every rule is marked, the marking tells the model nothing, and a prompt's formatting tends to show up in what the model writes (letters, reports).
- **Proposed:** remove the bold everywhere except the closing "A broken import gives you no rules at all" block, which has a stated reason: it's the alarm for a failed import.
- **In the diff:** one sample hunk plus a one-line `sed` command for each charter. Your subagent definitions and the `method/` pages use the same style.

**M2. The vault hands off "a job of three or more tool calls"** (medium confidence, Group 1d, delegation rule)
- **Where:** `agents/vault/charter.md:126-127`.
- **Why it matters:** the vault runs on Opus. The guidance Opus 5.5 builds on (Opus 5's) is to do work of a few tool calls yourself, because each subagent re-reads what it needs and then you read its report.
- **Proposed:** keep the real reason (protecting the vault's context) and drop the count.

**M3. The trade always sends the scout first** (medium confidence, Group 1d, delegation rule)
- **Where:** `agents/trade/charter.md:77-78`.
- **Why it matters:** the rule fires on every order. But the planner's `code-scout` has already read where the task lands, and its findings go into the order's text (`agents/planner/charter.md:64-65`).
- **Proposed:** send the scout only when the order's text doesn't already name the files it touches and the current state of the tests.

**Flagged, no edit proposed:**
- **F1. `agents/trade/charter.md:11`, "You do not edit code yourself"** (Group 1d). The write fence doesn't enforce this; `hook.py` has no rule for the trade's own session. The rule may be deliberate, since it underpins keeping test-writing and code-writing apart and the trade has a 150K context. You decide whether it's a design control.
- **F2. `agents/planner/charter.md:74-75`: a "not found" gap is filed only after `second-reader` agrees.** This is a re-check subagent, but it guards a named failure: `spec-reader` runs on Haiku and can miss sections. To test it, count how often `second-reader` finds what `spec-reader` missed.
- **F3. `agents/millwright/charter.md:31-32`: "read it back" after every change.** The Edit tool already reports each write, and `factory window check` follows. But installs are fragile, so I'm flagging this rather than proposing a removal.
- **F4. `triage.md` and `review.md`** have the same tools and nearly the same prompts; they differ mainly in model (Haiku vs the trade's). This is a low-confidence candidate for merging.
- **F5. `agents/vault/charter.md:105-106`: hardcoded page limits.** They match today's defaults (`factory_config.py:84-88`), but `factory.toml`'s `[caps]` can change them. Low confidence.
- **F6. The vault's `report-done` skill vs its chores** (low confidence, unverified). The skill asks for "the suite green" and one `--test` per requirement, while a vault chore is done when `factory check vault` passes (`vault/charter.md:85-86`).

If removing the emphasis makes the agents' reasoning look shallower, raise `effort` rather than putting the bold back. `effort` is set per type in `factory.toml`, and per subagent through its definition's `effort:` field.

This audit did not run your code or prompts, so it has not measured what any change does on your project. Test each change before you rely on it.