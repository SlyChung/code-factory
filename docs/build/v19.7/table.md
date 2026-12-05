# v19.7 step 1: every rule, and what this release proposes for each

A proposal only. No file under `agents/`, `method/` or `mail/` changes in step 1. Step 2 applies only what the owner signs, row by row: mark each row accepted, changed or refused. A row left unmarked is refused.

A row is each bolded rule and each plain rule a test holds word for word (1413 rows, 50 files). Held by names the code that enforces the behaviour (IDs from `enforce.md`) and, apart, a test that holds only the words. Proposals: **keep**; **reason** (keep, with the clause given); **to code** (the code named holds it fully, so it leaves the prose); **new hook** (no exceptions and could be enforced; not built here); **drop** (the model does it unasked: the evidence is in Why); **label** (not a rule: a bolded heading, term or lead-in; the only question is whether the bold stays). The audit column cites the CLI's report (`audit-*.md`) by its finding id.

## Counts

| Proposal | Rows |
| --- | --- |
| keep | 854 |
| reason | 66 |
| to code | 69 |
| new hook | 18 |
| drop | 12 |
| label | 394 |
| all | 1413 |

| File | Rows | keep | reason | to code | new hook | drop | label |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `agents/component/CLAUDE.md` | 6 | 4 | 1 | 0 | 0 | 0 | 1 |
| `agents/inspector/charter.md` | 44 | 33 | 3 | 5 | 1 | 0 | 2 |
| `agents/inspector/code-checker.md` | 14 | 5 | 2 | 1 | 0 | 0 | 6 |
| `agents/inspector/test-inspector.md` | 21 | 14 | 3 | 0 | 0 | 0 | 4 |
| `agents/inspector/test-runner.md` | 19 | 6 | 2 | 0 | 0 | 0 | 11 |
| `agents/millwright/charter.md` | 57 | 42 | 2 | 2 | 2 | 0 | 9 |
| `agents/millwright/overlay.md` | 8 | 0 | 0 | 0 | 0 | 0 | 8 |
| `agents/overlay.md` | 8 | 0 | 0 | 0 | 0 | 0 | 8 |
| `agents/planner/charter.md` | 57 | 40 | 2 | 7 | 2 | 1 | 5 |
| `agents/planner/code-scout.md` | 10 | 2 | 1 | 0 | 0 | 0 | 7 |
| `agents/planner/diff-reader.md` | 5 | 1 | 0 | 1 | 0 | 0 | 3 |
| `agents/planner/order-writer.md` | 9 | 5 | 0 | 1 | 0 | 0 | 3 |
| `agents/planner/second-reader.md` | 7 | 3 | 1 | 1 | 0 | 0 | 2 |
| `agents/planner/spec-reader.md` | 7 | 1 | 1 | 1 | 0 | 0 | 4 |
| `agents/planner/task-drafter.md` | 10 | 3 | 1 | 1 | 0 | 0 | 5 |
| `agents/trade/charter.md` | 72 | 57 | 5 | 3 | 1 | 0 | 6 |
| `agents/trade/housekeeper.md` | 12 | 4 | 1 | 0 | 1 | 0 | 6 |
| `agents/trade/implementation.md` | 25 | 15 | 0 | 0 | 3 | 0 | 7 |
| `agents/trade/log-reader.md` | 11 | 7 | 1 | 1 | 0 | 0 | 2 |
| `agents/trade/review.md` | 13 | 9 | 0 | 1 | 0 | 0 | 3 |
| `agents/trade/scout.md` | 9 | 6 | 1 | 0 | 0 | 0 | 2 |
| `agents/trade/test-maker.md` | 31 | 16 | 1 | 0 | 2 | 0 | 12 |
| `agents/trade/triage.md` | 10 | 6 | 0 | 1 | 0 | 0 | 3 |
| `agents/vault/charter.md` | 87 | 59 | 8 | 8 | 2 | 1 | 9 |
| `agents/vault/mail-clerk.md` | 13 | 4 | 1 | 1 | 1 | 0 | 6 |
| `agents/vault/reader.md` | 12 | 8 | 0 | 2 | 0 | 0 | 2 |
| `agents/vault/scribe.md` | 12 | 5 | 0 | 1 | 0 | 0 | 6 |
| `mail/PROTOCOL.md` | 94 | 63 | 9 | 4 | 0 | 0 | 18 |
| `mail/README.md` | 4 | 3 | 0 | 0 | 0 | 0 | 1 |
| `method/README.md` | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| `method/board.md` | 25 | 12 | 0 | 6 | 0 | 1 | 6 |
| `method/change-orders.md` | 49 | 30 | 1 | 3 | 0 | 0 | 15 |
| `method/code-style.md` | 42 | 36 | 4 | 0 | 0 | 0 | 2 |
| `method/failure-modes.md` | 32 | 24 | 0 | 0 | 0 | 8 | 0 |
| `method/foundations.md` | 10 | 9 | 0 | 0 | 0 | 0 | 1 |
| `method/gap-hunt.md` | 20 | 4 | 0 | 0 | 0 | 0 | 16 |
| `method/generated-files.md` | 30 | 21 | 0 | 1 | 0 | 0 | 8 |
| `method/handoff.md` | 13 | 10 | 0 | 0 | 0 | 0 | 3 |
| `method/housekeeping.md` | 14 | 7 | 2 | 1 | 0 | 0 | 4 |
| `method/how-the-factory-works.md` | 78 | 53 | 3 | 5 | 1 | 0 | 16 |
| `method/inspection.md` | 30 | 27 | 0 | 0 | 0 | 0 | 3 |
| `method/may-do-without-asking.md` | 26 | 12 | 0 | 1 | 1 | 0 | 12 |
| `method/naming.md` | 14 | 9 | 0 | 0 | 0 | 0 | 5 |
| `method/planning.md` | 40 | 22 | 1 | 1 | 0 | 0 | 16 |
| `method/spec-system.md` | 88 | 44 | 3 | 2 | 0 | 0 | 39 |
| `method/testing.md` | 49 | 37 | 1 | 0 | 0 | 1 | 10 |
| `method/the-loop.md` | 38 | 15 | 1 | 3 | 0 | 0 | 19 |
| `method/vault-layout.md` | 29 | 17 | 0 | 0 | 0 | 0 | 12 |
| `method/vault-workers.md` | 39 | 11 | 1 | 1 | 1 | 0 | 25 |
| `method/working-with-the-owner.md` | 58 | 31 | 3 | 3 | 0 | 0 | 21 |

## Words, now and if every proposal were applied

Every word in the file, front matter included. Caps: a charter 1,500; a method page or the protocol 2,000. An estimate: a reason adds its clause, to code and drop remove the rule's sentence, a label changes no words.

| File | Now | Applied | Cap |
| --- | --- | --- | --- |
| `agents/component/CLAUDE.md` | 316 | 326 |  |
| `agents/inspector/charter.md` | 1003 | 988 | 1500 |
| `agents/inspector/code-checker.md` | 274 | 280 |  |
| `agents/inspector/test-inspector.md` | 496 | 524 |  |
| `agents/inspector/test-runner.md` | 435 | 455 |  |
| `agents/millwright/charter.md` | 1453 | 1471 | 1500 |
| `agents/millwright/overlay.md` | 195 | 195 |  |
| `agents/overlay.md` | 177 | 177 |  |
| `agents/planner/charter.md` | 1096 | 1005 | 1500 |
| `agents/planner/code-scout.md` | 230 | 240 |  |
| `agents/planner/diff-reader.md` | 171 | 162 |  |
| `agents/planner/order-writer.md` | 237 | 231 |  |
| `agents/planner/second-reader.md` | 222 | 217 |  |
| `agents/planner/spec-reader.md` | 213 | 208 |  |
| `agents/planner/task-drafter.md` | 250 | 251 |  |
| `agents/trade/charter.md` | 1497 | 1542 **over the cap** | 1500 |
| `agents/trade/housekeeper.md` | 381 | 387 |  |
| `agents/trade/implementation.md` | 570 | 570 |  |
| `agents/trade/log-reader.md` | 245 | 248 |  |
| `agents/trade/review.md` | 334 | 331 |  |
| `agents/trade/scout.md` | 247 | 253 |  |
| `agents/trade/test-maker.md` | 685 | 694 |  |
| `agents/trade/triage.md` | 255 | 252 |  |
| `agents/vault/charter.md` | 1493 | 1513 **over the cap** | 1500 |
| `agents/vault/mail-clerk.md` | 438 | 438 |  |
| `agents/vault/reader.md` | 285 | 253 |  |
| `agents/vault/scribe.md` | 430 | 407 |  |
| `mail/PROTOCOL.md` | 1952 | 1996 | 2000 |
| `mail/README.md` | 438 | 438 |  |
| `method/README.md` | 354 | 354 | 2000 |
| `method/board.md` | 1999 | 1825 | 2000 |
| `method/change-orders.md` | 1444 | 1385 | 2000 |
| `method/code-style.md` | 843 | 890 | 2000 |
| `method/failure-modes.md` | 635 | 489 | 2000 |
| `method/foundations.md` | 327 | 327 | 2000 |
| `method/gap-hunt.md` | 1065 | 1065 | 2000 |
| `method/generated-files.md` | 697 | 674 | 2000 |
| `method/handoff.md` | 439 | 439 | 2000 |
| `method/housekeeping.md` | 506 | 526 | 2000 |
| `method/how-the-factory-works.md` | 1800 | 1733 | 2000 |
| `method/inspection.md` | 962 | 962 | 2000 |
| `method/may-do-without-asking.md` | 582 | 566 | 2000 |
| `method/naming.md` | 367 | 367 | 2000 |
| `method/planning.md` | 1229 | 1223 | 2000 |
| `method/spec-system.md` | 1997 | 1997 | 2000 |
| `method/testing.md` | 1118 | 1082 | 2000 |
| `method/the-loop.md` | 840 | 812 | 2000 |
| `method/vault-layout.md` | 1031 | 1031 | 2000 |
| `method/vault-workers.md` | 1249 | 1240 | 2000 |
| `method/working-with-the-owner.md` | 1744 | 1666 | 2000 |

## The two additions, as rows of their own

| Addition | Where | Note |
| --- | --- | --- |
| When the order is done and checked, stop and report; add nothing that was not asked for. | agents/trade/charter.md 'Done, for each order' (l.93-99) as a last bullet; the 'add nothing' half also in agents/trade/implementation.md 'Reporting' (l.52-59), where the code is written | Already said in part: charter.md:26-27 'work it, end it on a form, then stop: one order a session', method/the-loop.md step 4, implementation.md:11 'You do not choose what to build; the brief does'. Nothing says 'add nothing not asked'. 'checked' collides with the inspector's `factory board checked`, and after a done report the trade must stay in the session until the verdict (the-loop.md step 4), so 'stop' must not read as 'leave'. Suggest: 'When the order is reported done, stop: add nothing the order did not ask for.' DRAIN-PICKED-ORDER and LOOP-CLEAR already force the stop in part; guidance 4 (overeagerness) supports the second half. |
| No subagent is started to check that agent's own work. | agents/trade/charter.md 'Read-only jobs' (l.69-73), after the review sentence | Conflicts: R0312 'Use review for ... checking a claim, looking into a failure' (a review of the implementation's report is a check of the trade's own work, which its subagents do for it); re-sending the scout to 'run the tests' after implementation; 'a log-reader for long output' reads the trade's own suite output (it parses, it does not re-judge, so carve it out). No conflict with the subagents' own 'Run the suite before you report' (no subagent started) nor with method/how-the-factory-works.md:45-46 (the trade runs the suite itself). The inspector is the independent check. The rule needs to say whether a subagent's work counts as the trade's own. |
| No subagent is started to check that agent's own work. | agents/vault/charter.md, Subagents, as a bullet after 'A worker's "done" is a claim...' (:128-130); and method/vault-workers.md, 'Reading a result' (:24-34) | No direct conflict with the vault's existing checks: a worker's missing check line is run by the vault itself (:128-129, vault-workers.md:30-31), never by another worker, and the vault no longer has a second reader once H1 is fixed (until then :119 and vault-workers.md:47-58 read as a re-check worker). Rules it rubs against: :124-127 'hand over ... any read longer than you need to keep' and 'a job of three or more tool calls', which would route a long re-read of pages the vault just had written to the reader; and :145 'That includes your own checks' (proposed drop, R0543). Owner to say whether a scribe's work on the vault's brief counts as 'that agent's own work': if yes, re-reading pages after a scribe via the reader is barred and the check is `factory check vault` plus `git status`, which the pages already prescribe. |
| No subagent is started to check that agent's own work. | agents/millwright/charter.md: not proposed; if wanted, a line under 'What you never do' (:104-116) | The millwright's charter briefs no subagent and names none, so the addition does not apply by its own test. Its settings allow or deny no Agent type (SET-MILLWRIGHT), so built-in subagents fall to the permission prompt; the read-back at :31 (F3) and `factory window check` at :33 are its own checks, done by itself, and would not conflict. |
| No subagent is started to check that agent's own work. (planner) | agents/planner/charter.md, 'Your context is a resource' list after :76 (and method/planning.md 'Your subagents'). | Conflicts with :74-75 (R0216): `second-reader` re-reads after `spec-reader` before a 'not found' gap, which is a re-check of the planner's own reading if 'own work' covers what its subagents return (audit F2). Needs an exception naming `second-reader`, or the owner retires it. No conflict with :74 'a subagent's answer is a claim until you check it' or planning.md:68 'order-writer drafts; you check each draft': the planner does those checks itself. |
| No subagent is started to check that agent's own work. (inspector) | agents/inspector/charter.md, 'How you inspect' after :32, or 'What you never do'. | No conflict if 'own work' means the inspector's rulings, conformance rows and letters: `test-inspector`, `test-runner` and `code-checker` check the trade's tests and code, which is the inspector's job. Word it that way, or it reads as forbidding them. method/inspection.md:9 ('brief it again once' when a subagent returns nothing) is a re-brief, not a check, and stays. |

## Corrections: stale paths and commands, contradictions (not changes of behaviour)

Listed by the group of files whose rows found it; where two groups found the same thing, both lines stand.

| # | Found in | Where | What | Fix |
| --- | --- | --- | --- | --- |
| C1 | trade | agents/trade/charter.md:145-146 | 'Re-pointing an import at a renamed page ... do it, commit it' contradicts FENCE-IMPORT-LINE (hooks/write_fence/hook.py:1522-1553): the trade may not change or add an import line in a crew repository's CLAUDE.md (the line is the update window's). Its own CLAUDE.md is either that file (dir is a repo: refused) or uncommitted (dir is a folder of repos: nothing to commit); its overlay is in the vault, outside its lanes. Same sentence in the four other charters, method/how-the-factory-works.md:144 and method/may-do-without-asking.md:17. | say a renamed page an import points at is an `issues` letter asking `a rules edit` (the millwright's), or limit the sentence to the agents whose lanes allow it |
| C2 | trade | agents/trade/charter.md:149 | 'that is a letter to the owner' contradicts charter.md:136 ('nothing of yours goes to the owner but run requests'), method/working-with-the-owner.md:105 ('No agent but the vault writes to the owner') and DRAIN-OWNER-NUDGE. The line also only reaches an agent that can see the section it says is missing. Same in all five charters. | send it to the vault (or the `issues` mailbox); owner to pick |
| C3 | trade | agents/trade/housekeeper.md:34 | 'you cannot read it' is false: the read hook refuses never-served names only to the millwright (hooks/read_fence/hook.py:286-289, 347; READ-MILLWRIGHT-LIMITS). | 'you do not read it, and you never try', until a hook holds it (row R0362, new hook) |
| C4 | trade | agents/trade/housekeeper.md:29-30 | 'for the trade to file as a gap for the planner': the trade files no gap; it records the finding with `factory housekeep done --behaviour` and the kit files the gap (method/housekeeping.md:36-39; `gap` is not in board.may for a trade, BOARD-MAY). | 'for the trade to record; the kit files it as a gap for the planner' |
| C5 | trade | agents/trade/charter.md:120; agents/trade/implementation.md:3, 35; agents/trade/test-maker.md:3 | 'tests stage' / 'code stage ... after the kit has released it' is the pre-v19.2 wording; the piece is now a tests order and a code order, the code order opening when the inspector confirms the tests (charter.md:30-33). | 'tests order' / 'code order, once it is open'; the skill name `tests-stage` stays |
| C6 | trade | method/how-the-factory-works.md:14 | says a trade 'Builds through four subagents' (test-maker, implementation, review, triage); the kit has seven (hooks/factory_config.py:321; charter.md:11-13 names seven). | name the seven, or 'through its subagents (its charter names them)' |
| C7 | trade | agents/README.md:10, 73-75 | trade roster says five subagents; the code lists seven (audit H2). | the audit diff's H2 hunks |
| C8 | vault-millwright-overlay | agents/vault/charter.md:119 | Names 'the second reader' among the vault's workers; the vault has reader, scribe and mail-clerk only (hooks/factory_config.py:323, SET-VAULT-ALLOW-DENY; no agents/vault/second-reader.md). Audit H1. | 'the reader, the scribe and the mail clerk, briefed as `method/vault-workers.md` says.' |
| C9 | vault-millwright-overlay | method/vault-workers.md:47-58 | 'The second reader' section, with its brief and example, for a worker the vault no longer has (outside this group; same stale fact as H1). | Remove the section; the planner's second-reader is briefed in method/planning.md. |
| C10 | vault-millwright-overlay | agents/vault/charter.md:11-12 vs :19-20 and :51-53 | Contradiction: 'only on a decision from the owner or a design session' and 'you never originate them' vs resolving a gap yourself with your own change order and a provisional decision (`by: vault`), and proceeding provisionally on a default one edit undoes. | Add the exception at :11: '...or a provisional decision of your own under "A gap", which a design session rules on.' |
| C11 | vault-millwright-overlay | agents/vault/charter.md:105-106 | 'Caps, checked by the page-cap hook on every commit: ... a letter 400': no hook checks a letter (caps.letter only by `capcheck.py --letters`, which no hook passes; enforce.md sec. 20, capcheck.py:175-190), and letters are not in the vault's repository. The numbers are factory.toml `[caps]` defaults (audit F5). | Say the page caps are the pre-commit's, set in `[caps]`; state the letter cap as unchecked by code (or hook it: R0525). |
| C12 | vault-millwright-overlay | agents/vault/charter.md:115 | 'Never edit or delete a letter you did not write' is narrower than the code: FENCE-LETTER-KEPT refuses an edit of any letter, the vault's own included; deletes pass. Same wording at method/how-the-factory-works.md:112 and mail/PROTOCOL.md:122. | 'Never edit a letter, yours included (a correction is a new letter); never delete one you did not write.' |
| C13 | vault-millwright-overlay | agents/millwright/charter.md:29 | Lists 'lanes' among what an update window lets the millwright write; lanes are agents' `dir`/`also_dirs` in factory.toml, which no window can open (FENCE-WINDOW, write_fence/hook.py:303-306; fleetkit refuses it). | Drop 'lanes', or say 'settings files' if that is what was meant (verify against upgrades/*.toml). |
| C14 | vault-millwright-overlay | agents/vault/settings.template.json:5 vs agents/vault/reader.md:4, mail-clerk.md:4, method/vault-workers.md:19 | CLAUDE_CODE_SUBAGENT_MODEL=sonnet (enforce.md: 'subagent model forced to sonnet by env') vs `model: haiku` in two worker definitions and 'Each worker's model is fixed in its definition'. One of them is wrong if the env var wins. Not verified here. | Verify which wins in the CLI; then drop the env var or correct the definitions and the page. |
| C15 | vault-millwright-overlay | agents/vault/charter.md:126 with method/vault-workers.md:12 and agents/vault/mail-clerk.md:3 | The same 'three or more tool calls/letters' threshold in three places; if R0533's change (audit M2) is taken, the other two stay with the old count. | Change all three together. |
| C16 | planner-inspector | agents/planner/charter.md:104-105 | 'Re-pointing an import at a renamed page ... do it, commit it, say so' cannot be done: FENCE-OWN-ROOT refuses the planner's own CLAUDE.md, .claude/ and its page (hook.py:340-346); mail/PROTOCOL.md:94 makes a stale CLAUDE.md reference an `issues` letter (`a rules edit`). | 'An import that names a renamed page is an `issues` letter asking `a rules edit`.' |
| C17 | planner-inspector | agents/inspector/charter.md:104-105 | Same sentence: the inspector can edit only its own CLAUDE.md; its overlay (the vault's `_roots/`, factory_config.py:979-980) is outside its lanes (FENCE-LANES), and mail/PROTOCOL.md:94 routes a stale reference to `issues`. | Limit it to the import in its own CLAUDE.md, or use the planner's wording; decide one rule for both and align PROTOCOL.md:94. |
| C18 | planner-inspector | agents/inspector/charter.md:107-108 and agents/planner/charter.md:107-108 | The import alarm says 'a letter to the owner', against inspector:97-98 ('Nothing of yours goes to the owner but run requests'), planner:87 ('Write to the owner' is never done) and DRAIN-OWNER-NUDGE ('no agent but the vault writes to the owner'). | 'that is a letter to `issues` before you do any work' (or name the alarm as the one exception in both places). |
| C19 | planner-inspector | agents/inspector/charter.md:24 vs method/handoff.md:5, :11-13, :27 | The charter says 'you keep no note of your own'; handoff.md has `factory fresh` ask the inspector for `.factory/handoff.md` and says 'each charter points here', but no charter mentions it. | Add 'except the handoff note `factory fresh` asks for (`method/handoff.md`)', or take the inspector out of handoff.md; either way fix handoff.md:5. |
| C20 | planner-inspector | agents/inspector/charter.md:77 | 'Mail is read at housekeeping' leaves out mail orders: a letter that asks something becomes a mail order on the inspector's list after `watch.mail_minutes` (bin/theloop.py:113-157, LIST_TYPES:23); mail/PROTOCOL.md:164-165 says so and points to method/the-loop.md, which never mentions mail orders. | 'Mail is read at housekeeping, or as a mail order once a letter that asks something has waited: act on it, then file it in `handled/` (filing ends the order).' Add the mail order to the-loop.md (mail group's file). test_v19_4_inspection.py:57 holds 'Mail is read at housekeeping:'. |
| C21 | planner-inspector | agents/inspector/charter.md:73-75 | Lists 'the board only by your forms and rulings', then 'Nothing else: ... not the board'. | Drop 'not the board' from the second list, or say 'not the board's notes'. |
| C22 | planner-inspector | agents/inspector/test-inspector.md:30, :32 | 'Confirm a tests order only if ...' and 'confirm that requirement as already met' give a subagent the inspector's verb; the same file (:13) and method/inspection.md:7-8 say a subagent returns findings, never a ruling. | 'Accept a test only if ...'; 'return that requirement as already met'. test_v19_4_inspector.py, test_agents.py and test_v19_4_inspection.py hold 'Confirm a tests order only if' and must change with it. |
| C23 | planner-inspector | agents/planner/charter.md:49-50 | 'Copy the task's `replaces:` ... into the order whose tests it changes': `factory board add order` has no field for it (board.py:873, usage :1607), and the test-inspector gets `replaces:` from the task (method/inspection.md:19-20). Left over from the orchestrator's order letter (OPEN Q11, test_method_mail.py:349-354). | 'Name the task's `replaces:` in its tests order's `--text`', or drop the sentence; the owner decides, since Q11 is his ruling. |
| C24 | planner-inspector | agents/planner/charter.md:59 (and method/planning.md:60) | 'Each piece is two orders, tests then code' is unconditional; `board.tests_and_code = "one"` makes one order in two phases (hooks/factory_config.py:206, 705). | Add '(one order in two phases where `board.tests_and_code` is "one")'. |
| C25 | planner-inspector | agents/planner/charter.md:9-10 | 'Its gaps are your goals to fill' contradicts method/planning.md:80-81: the kit gives the planner only a gap on a task with no orders; spec words are the vault's, escalated ones the owner's. | 'The gaps the kit gives you are yours to fill; the rest are the vault's (`method/planning.md`).' |
| C26 | planner-inspector | agents/planner/charter.md:66 | 'Where `board.order_budget` is set' - it is keyed by kind of order (factory_config.py:43, 209), as method/planning.md:66 says, and is only a Health line when exceeded. | 'Where `board.order_budget` names the order's kind'. |
| C27 | method-a | method/handoff.md (whole page); method/README.md:17; handoff.md:5 | Stale as a whole. The fresh pass skips every list type (bin/fleetfresh.py:272-274) and covers only trade, vault and inspector (:154), which are all list types; the planner is never restarted (:158) and the millwright never asked. CHANGELOG v19.2 K6 ('No handoff note for a type that works orders', :897, :1076). 'each charter points here' (:5) is false: tests/test_v19_2_pages.py:205 asserts no list-working charter cites the page. | Retire the page and its README row (with the read hook's HANDOFF kept or retired by decision), or say in one line that no type in the kit's roster is asked for a note. Owner's call. |
| C28 | method-a | method/board.md:61-63 | 'Until v19.2 the record also keeps each task's and goal's state ... Health counts the tasks ... whose two states disagree': v19.2 ended both (CHANGELOG v19.2 K8; bin/board.py task_state). | Delete that sentence; keep 'A task with no orders keeps the state it was recorded with.' (audit #3). |
| C29 | method-a | method/board.md:50, :99, :121; change-orders.md:111; how-the-factory-works.md:11, :12, :83; gap-hunt.md:3 | Version tags and history inside rules: '(v19.3)', '(v19.3, K8)', '(v18.5; ...)', '`factory check vault --ready` retired'. | Drop the tags; board.md:121 becomes '(the unplanned board's rule below)'. The CHANGELOG keeps the history (audit #7). how-the-factory-works.md:83 and board.md's tags are in v19.1-pinned bold only where the bold span itself changes; check tests/test_v19_2_pages.py. |
| C30 | method-a | method/board.md:149-153 | 'The conversion': `factory apply kit v19.1` reading the floor into the record is a one-time migration, history in a page agents read as current rules. | Move to the CHANGELOG or cut; check whether board.md:66-82 (orders converted from the floor) is still live before cutting it too. |
| C31 | method-a | method/foundations.md:8, :16; gap-hunt.md:5; how-the-factory-works.md:81 | One owner's pronouns in a kit foundations rule 7 says names no person: 'his data', 'stays his', 'reaches him', 'to him'. | 'the owner's data', 'stays the owner's', 'reaches the owner', 'to the owner'; update the needle in tests/test_method_mail.py:106 (audit #8). |
| C32 | method-a | method/how-the-factory-works.md:33 vs method/board.md:43-44 (BOARD-MOVES) | 'An order is done when its trade has committed it green': on the board a green commit with `done` makes the order 'reported'; 'done' comes only with the inspector's `rule confirm`. | 'An order is reported when its trade has committed it green, and done when the inspector confirms it.' Pinned by v19_1_bold.json: needs a REMOVED entry (audit #11). |
| C33 | method-a | method/how-the-factory-works.md:34-35 | 'A task is done only when the inspector confirms it to the vault': since v19.2 the inspector rules on the board (`factory board rule`, BOARD-RULE), not to the vault. | '... when the inspector confirms it on the board'. Bold pinned: REMOVED entry needed. |
| C34 | method-a | method/README.md:9 vs how-the-factory-works.md:3-4 vs foundations.md:3-6 | Three tie-breakers: README says how-the-factory-works wins; how-the-factory-works says it and the project's rules page win; foundations says every rule is judged against its eight. | Owner picks one order (e.g. foundations, then how-the-factory-works, then other method pages, then the project page for its own additions) and states it once, in README (audit #10). |
| C35 | method-a | method/code-style.md:3 vs how-the-factory-works.md:144-147, foundations.md rule 6 | 'project rules live in each repository's CLAUDE.md' vs 'A component's CLAUDE.md is not where its rules live'. | 'a repository's own description, linter and formatter commands live in its CLAUDE.md' (matches housekeeping.md:17) (audit #13). |
| C36 | method-a | method/code-style.md:60 vs method/testing.md:75, testing/factory_req.py:108-110 | 'A test for unbuilt work fails loudly ... never skips': the plugin runs a pending test as a strict expected failure (suite green) and skips `run:: owner` tests. | 'A test for unbuilt work goes on the pending list (`testing.md`) and runs as a strict expected failure; only a `run:: owner` test is skipped, by the plugin.' (audit #6). |
| C37 | method-a | method/how-the-factory-works.md:108-109 | 'nothing produces its next turn except the poke' looks stale: the kit makes each waiting letter a mail order after watch.mail_minutes (bin/theloop.py:113-157) and starts an idle list-working agent that has work (:704, :923). | Keep the poke as the fast delivery; say the kit delivers an unpoked letter after `watch.mail_minutes` for a list-working agent. Check the planner's case first. |
| C38 | method-a | method/gap-hunt.md:9-30 and :76 ('naming its question note') | The page files every gap as a question note in Questions/<goal>/; CHANGELOG v19.3 (:782-783) retired 'a design gap as a question note' from the vault's board rules and a gap is a board row (step 8, board.md:127-141). fleetcheck (:714-731) and the monitor's base measures (monitor/collector/base_measures.py:16) still read question notes. | Owner decides which record a gap is: the board row only, or a row plus a question note; then say it once in this page and in the vault charter. |
| C39 | method-a | method/gap-hunt.md:75-77 (step 8) | Tells a design session to run `factory board gap add`; BOARD-MAY gives `gap` to the vault and the planner only, and factory_mcp/design_tools.py has no tool that files a gap. | Name the design session's route (a letter to the vault or planner, or the owner runs it), or add a design tool. Owner's call. |
| C40 | method-a | method/gap-hunt.md:83-93 | Check: 'The Roadmap's goal card' and the per-phase Efficiency screen may not match v19.5's screens (CHANGELOG :229-236: Roadmap goal bars and Design's catch-rate and backfilled columns gone). The base measures still exist. | Check against monitor/static before release; rename or cut the screen lines that no longer exist. |
| C41 | method-a | method/gap-hunt.md:34 | 'Run them in order' over steps 2-7, which are coverage with no order between them. | Say steps 2 to 7 are what to cover, step 8 files each gap, step 9 comes after the build; re-render agents/vault/skills/gap-hunt/SKILL.md (audit #9). |
| C42 | method-a | method/generated-files.md:58 | '"not current" does not fail: the vault owes a new task': since v19.3 the planner writes tasks (board.md:100, `add task` is the planner's). | 'the planner owes a new task'. |
| C43 | method-a | method/failure-modes.md:31 | 'A spec amendment has no route into a frozen artefact. Nothing tracks which rulings post-date a freeze.' The route now exists: `replaces:` on the task and the change order's Replaces trailer (change-orders.md:144, how-the-factory-works.md:41-43, testing.md:67). | Cut the line, or narrow it to what is still untracked. |
| C44 | method-a | method/how-the-factory-works.md:130 (code gap, not wording) | 'No agent stops, starts or reconfigures the factory': `factory up/down/restart` refuse no agent session and no deny names them (enforce.md section 20). | See row R0995 (new hook). |
| C45 | method-b | hooks/read_fence/hook.py:524-573 (READ-VAULT-BASH) vs method/the-loop.md:3,9-16, spec-system.md:226, working-with-the-owner.md:70 | Contradiction, to verify first. The vault's read hook lets its Bash run `factory check vault [paths] [--json]` or `--misses <goal>` and refuses every other `factory` command ('the vault runs `factory check vault` and no other factory command'). The pages (and agents/vault/charter.md:40-72) have the vault run `factory board jobs/pick/done/priority/set/gap`, `factory spec apply` and `factory check vault --provisional`. | Owner's call: either the read hook lets the vault run its board.may commands, `spec apply` and `--provisional`, or the pages name the route the vault uses instead (for example a factory MCP tool). Until decided, the prose is not what the code allows. |
| C46 | method-b | method/may-do-without-asking.md:17 | Contradiction. The row lets any agent re-point its import at a renamed page and commit it. FENCE-IMPORT-LINE (hooks/write_fence/hook.py:1522-1553) refuses any change at or above the first `@import` for trade, inspector, planner and vault: 'the import line is the update window's'. | Make the row 'a renamed import: an `issues` letter asking `a rules edit`', or remove it. |
| C47 | method-b | method/may-do-without-asking.md:30 | Contradiction. 'The kit: installing a release, and every `factory` command' is on the owner's list, but agents run `factory board`, `factory check vault`, `factory check citations`, `factory table check`, `factory housekeep`, `factory order` and `factory spec apply` by their pages. | 'every `factory` command not given to an agent type (the ones CMD-OWNER-ONLY refuses)'. |
| C48 | method-b | method/may-do-without-asking.md:29 | Version tag '(since v17.5 no agent writes any)'. | '(no agent writes any)' (audit #7 patch). |
| C49 | method-b | method/may-do-without-asking.md:20 | Lists the trade's subagents as test-maker, implementation, review, triage; SET-TRADE-ALLOW (agents/trade/settings.template.json:12-22) also allows scout, housekeeper and log-reader. | List all seven, or say 'each subagent your settings name'. |
| C50 | method-b | method/naming.md:13 | Stale. The tmux session and `claude -n` name are `<launcher.session_prefix><stem>` (hooks/factory_config.py:424-425, 937-938; default prefix the project slug plus '-'), not `<stem>`; only the mailbox is `<stem>`. | Split the row: 'tmux session · `claude -n` name (the `SendMessage` address) \| `<launcher.session_prefix><stem>`' and 'mailbox \| `<stem>`'. |
| C51 | method-b | method/inspection.md:42-43 | 'close each requirement in its `replaces:` in its own task's note' reads as the board task note, which FENCE-BOARD-RECORD shuts to every tool once the record exists and for which the inspector has no board command. The `replaced by <ids>` result is a conformance row (spec-system.md:129-130, 144-145; bin/vaultnotes.py:446-455). | 'in its own task's conformance note'. |
| C52 | method-b | method/spec-system.md:9 and :149-150 | Stale. 'Written by: the vault' and 'The vault writes it; the kit moves a task's state.' The planner writes goals, tasks and requirements through `factory board` (BOARD-MAY); the kit works out a task's state from its orders (bin/board.py:1285). | Audit #2 patch: 'the planner, through `factory board`'; 'The planner writes it through `factory board`, the vault ranks its tasks, and the kit works out a task's state from its orders.' |
| C53 | method-b | method/spec-system.md:236-244 | Stale. The states table reads events the kit no longer reads ('handed over or dispatched', '`done accepted`', '`done not accepted`'). | Audit #4 patch rows, from `task_state()` (bin/board.py:1285-1304); keep the header test_v18_2_pages.py asserts; check the wording against the function. |
| C54 | method-b | method/spec-system.md:34 | 'Only the vault edits the vault' omits the planner's and the kit's writes of `Board/record/` and the rendered notes, while it names the inspector's exception. | Name them beside `Conformance/`: 'the planner's and the kit's board writes, through `factory board`' (audit #12). |
| C55 | method-b | method/spec-system.md:134 vs method/vault-layout.md:22-23, 39 | Contradiction on the conformance note's path: `Conformance/<id>.md` against `Conformance/<goal>/<task>.md` and `Conformance/<goal>/<goal>.md`. | spec-system.md:134: '`Conformance/<goal>/<task>.md` (a goal's own: `Conformance/<goal>/<goal>.md`)'. |
| C56 | method-b | method/spec-system.md:154 | 'A goal is a phase:' contradicts planning.md:35-36 (several goals per phase, `add goal ... --phase <n>`) and the goal's own `phase:` field (:160, :180). | 'A goal is an outcome later work builds on, inside one phase:'. |
| C57 | method-b | method/spec-system.md:179 | '`after` names the phase that must be accomplished first' contradicts working-with-the-owner.md:37 and planning.md:36 (the goals it comes after). | '`after` names the goals that must be accomplished first.' |
| C58 | method-b | method/vault-layout.md:4-5 | 'The vault files every note but the conformance record' omits board notes, which once `Board/record/` exists no tool writes (FENCE-BOARD-RECORD) and the kit renders from `factory board`. | '... but the conformance record, which the inspector files, and the board's notes, which the kit renders from the record.' |
| C59 | method-b | method/vault-layout.md:27 | Relative phrasing 'as now'. | Drop it (audit #7 patch). |
| C60 | method-b | method/vault-workers.md:47-58 | Stale. The second reader moved to the planner (CHANGELOG v19.3); agents/vault/ has only reader, scribe, mail-clerk. agents/vault/charter.md:119 still lists it. | Remove the section and update tests/test_v18_3_pages.py:71,74 and the charter line with it (audit #1 patch). |
| C61 | method-b | method/vault-workers.md:44-45, 57, 82, 84, 86, 119 | Stale path: `Spec/Clock.md`, `Spec/Interfaces/Store.md`; the vault's folder is `Specs/<Area>/<Page>.md` (vault-layout.md:26-27). | `Specs/Timekeeping/Clock.md`, `Specs/Interfaces/Store.md` (audit #5 patch). |
| C62 | method-b | method/vault-workers.md:107 | The example files `...-inspector-clock-t4-done-accepted.md`, a verdict letter; a verdict is now `factory board rule`, and FENCE-STATUS-LETTER refuses a letter carrying `**Verdict:**`. | Use a letter with no status in the example, e.g. `2026-11-24-inspector-clock-t4-citation-moved.md`. |
| C63 | method-b | method/vault-workers.md:19 vs agents/vault/settings.template.json:5 | 'Each worker's model is fixed in its definition' (reader and mail-clerk say haiku, scribe sonnet), while the vault's settings set `CLAUDE_CODE_SUBAGENT_MODEL: sonnet`, which enforce.md reads as forcing every worker to sonnet. | Check which wins; then say only 'the factory sets each worker's model', or drop the env line. |
| C64 | method-b | method/testing.md:3 | Contradiction. 'That is the whole proof: nobody re-verifies it before the merge' against inspection.md:31-35 (the test-runner re-runs the task's frozen tests at the reported commit) and board.md (an order is done only on the inspector's confirm). | 'Green and merged is what the trade reports; the inspector's run at that commit confirms it. So "green" has to mean something.' |
| C65 | method-b | method/testing.md:59 | 'A test ... is marked `run:: owner`': `run:: owner` marks the requirement; the test takes `@pytest.mark.req(<id>, run="owner")` (spec-system.md:108-109; testing/factory_req.py:7, 110). | 'its requirement is marked `run:: owner` and the test `run="owner"`'. |
| C66 | method-b | method/the-loop.md:35-36 | Contradiction. 'A denial past `board.denials_before_stuck` ... makes the order stuck, the owner's' against planning.md:17, 20-22 (a stuck-by-denials order is the planner's stuck job; only one stuck by the form, and `free`, stay the owner's). | '... makes the order stuck; the planner writes its replacement.' |
| C67 | method-b | method/working-with-the-owner.md:38-39 | 'Nothing is signed per goal: the readiness review, `reviewed::` and `factory check vault --ready` retired in v19.3' contradicts :96 ('goals ready for his sign-off'), spec-system.md:182, 185 (accomplished when the owner signs it off) and bin/board.py:540; and carries a version tag. | 'Nothing is signed before a goal opens.' (audit #7). |
| C68 | method-b | method/working-with-the-owner.md:89 | The digest's name `YYYY-MM-DD-vault-daily-digest.md` fixes the vault's stem as 'vault'; FENCE-OWNER-MAIL wants `<today>-<vault stem>-<slug>.md`. | `<date>-<vault stem>-daily-digest.md`. |
| C69 | method-b | method/working-with-the-owner.md:3-5, 7-8, 54-55, 94, 96, 101, 110, 116 | One owner's pronouns and quoted words in a generic kit. | 'the owner' / 'the owner's' (audit #8 patch); :54 and :101 are bold pinned by tests/fixtures/v19_1_bold.json and need REMOVED entries. |
| C70 | method-b | method/working-with-the-owner.md:67, 109-111 | Relative phrasing: 'Still waits as before:', 'Run requests are unchanged:', 'goes to him as before', '(v16.8)'. | 'Still waits:', 'Run requests are not mail:', 'goes to the owner directly', drop the tag (audit #7); the two bold leads need REMOVED entries in v19_1_bold.json. |
| C71 | mail | mail/PROTOCOL.md:166 | 'the hook only runs at the first stop' reads as if it runs once; the drain runs at every stop (line 160, line 169, drain-inbox.sh:174). Audit finding 1. | 'the hook first runs at your first stop.' |
| C72 | mail | mail/PROTOCOL.md:164 vs :166 | Line 164 says mail is read at housekeeping or as a mail order during an order (DRAIN-PICKED-ORDER, LOOP-MAIL-ORDERS); line 166 tells every agent to check its inbox at each session start, and the loop starts a fresh session per order (LOOP-CLEAR). For the trade, inspector, vault and millwright the two disagree. Owner's call (behaviour). | Default: scope line 166 to a session with no order picked: 'With no order picked, check your inbox when a session starts'. |
| C73 | mail | mail/PROTOCOL.md:169 | 'A new item is shown once per session': DRAIN-UNREAD-MAIL shows it again after drain.resurface_minutes (30) (drain-inbox.sh:191-201). | 'A new item is shown once, and again after drain.resurface_minutes while it waits; a finished one at every stop'. |
| C74 | mail | mail/PROTOCOL.md:26 vs :199-201 | Table: nobody edits any letter, author included; broadcasts (called letters at :201) are edited and amended, and FENCE-BROADCAST-NO-DELETE allows any edit there. Audit finding 6. | Table cell: 'an edit or a delete of any letter, author included; a broadcast is amended by appending (Broadcasts)'. |
| C75 | mail | mail/PROTOCOL.md:78 vs mail/templates/install-report.md:2,14 and method/working-with-the-owner.md | Flat 'No agent but the vault writes to the owner' against the millwright's install report to the owner. The drain's nudge (DRAIN-OWNER-NUDGE) already leaves the millwright out. Audit finding 5. | The reason clause in R0629 names the exception. |
| C76 | mail | mail/PROTOCOL.md:122; method/how-the-factory-works.md:113; agents/vault/charter.md:116 | 'Never edit a letter you did not write' implies the author may edit; line 26 says author included, and FENCE-LETTER-KEPT refuses any write to an existing letter by anyone. | 'Never edit a letter, your own included' (or drop it to code, R0649); in the two other files, 'Never edit or delete a letter, yours included'. |
| C77 | mail | mail/PROTOCOL.md:203-204 | 'Retiring a broadcast or a mailbox is the vault's': the vault cannot move a broadcast into everybody/_frozen/ (an mv's source is a delete; FENCE-BROADCAST-NO-DELETE refuses it for every agent, vault included, hook.py:405-408 before the all_correspondence return), and a mailbox is frozen by factory retire, an owner's command (CMD-OWNER-ONLY, bin/fleetagent.py:646-655). Owner's call. | Default: 'A mailbox is frozen by the owner's factory retire. A broadcast is retired by the owner (the fence lets no agent move one).' Or let the fence allow a same-name mv into the broadcast folder's _frozen/ for the vault (code change). |
| C78 | mail | mail/PROTOCOL.md:113-117 | 'A letter may be a folder ... the sender may add files': in another agent's mailbox the fence lets all but the vault create only a new .md directly at the top (FENCE-OTHER-MAILBOX-NEW-ONLY, hook.py:421-425), so a hand-made package folder is refused; packages are made by factory table make (TABLE-MAKE; method/generated-files.md:29-37 'Nobody writes one by hand'). | Add: 'A package's files are made by `factory table make` (method/generated-files.md); its cover letter is written by hand.' |
| C79 | mail | mail/PROTOCOL.md:198-199 | 'filing a broadcast notifies no one' and 'Editing one wakes every agent': DRAIN-BROADCAST shows a broadcast touched within drain.broadcast_days at every agent's next stop, once per version; it wakes no idle session. | 'Announce it: a broadcast is shown at each agent's next stop, and wakes no one.' / 'Editing one shows it again to every agent.' |
| C80 | mail | mail/PROTOCOL.md:9-11 | The list of tools that are 'a pair of hands' omits the watcher's mail pass (bin/fleetwatch.py) and the loop's mail orders (bin/theloop.py:113-157), which read headers on their own schedule and act on them. 'Component' here means a project's component, so they do not break the rule, but the sentence's test reads as if they would. | Add 'the kit's watcher and loop (names and headers)' to the list, or say 'a component is a project's code; the kit's own tools are not components'. |
| C81 | mail | mail/PROTOCOL.md:14 and method/how-the-factory-works.md:107-109 | 'Filing a letter does not deliver it' / 'nothing produces its next turn except the poke': the watcher's mail pass pokes an idle agent not on a job list, and the loop makes a mail order for a list agent, after watch.mail_minutes (5). The poke is what makes delivery prompt. | Optional clause: 'unpoked, it waits for the kit's mail pass'. Not a behaviour change; the poke stays owed. |
| C82 | mail | mail/PROTOCOL.md:107-109 | Refusing a work order by a letter to the vault does not say what becomes of the order on the board; it stays at the top of the trade's list (BOARD-ONE-A-SESSION, LOOP-CLEAR), and the trade charter says nothing of refusing. Owner's call. | Default: name the form that parks it, e.g. 'file `factory board stuck` naming the letter, then one letter to the vault'. |
| C83 | mail | mail/PROTOCOL.md:30 | 'Never write ... to the vault': the inspector writes <vault>/Conformance/ (FENCE-INSPECTOR-CONFORMANCE-LANE), its own repository inside the vault folder (method/spec-system.md:35). | Add '(the inspector's Conformance/ is its own repository)', or leave it to code (R0605). |
| C84 | mail | mail/README.md:6 | 'one letter per occasion, with the header block in place': ruling.md has no header block (it is the body the MCP server's rule tool writes). Audit finding 3. | Audit's hunk: '`issue.md` and `install-report.md` carry the header block; `ruling.md` shows the body the MCP server's `rule` tool writes.' |
| C85 | mail | mail/README.md:25-27 | Names {{component}} and a Component: line that no current template has. Audit finding 2. | Audit's hunk: '`{{stem}}` and `{{release}}` are filled by the sender ... Delete the closing comment before filing.' |
| C86 | mail | factory_mcp/server.py:59-60 (comment) | Says work packages come from 'vault/orchestrator'; the orchestrator retired in v19.3 and the stems are retired. | 'retired stems (v19.2): work and inspections are board orders'. |

## The rows, by file

### `agents/component/CLAUDE.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0001 | :17 **Run with the kit's requirement plugin,** | prose only | keep | Kit command and plugin flag; the reason (pending list and tags checked) is already in the sentence; nothing forces loading the plugin. |  | |
| R0002 | :21 **Every test proves a requirement and is tagged with its ID:** | testing/factory_req.py names untagged tests (reports, refuses nothing; not in enforce.md) | keep | Kit marker syntax `@pytest.mark.req(...)`; the plugin only reports an untagged test. |  | |
| R0003 | :22 **An untagged test is a finding,** | testing/factory_req.py:101,131 lists each untagged test (report only) | keep | Short; reason already given ("not a safety net"); says how to read the plugin's summary line. |  | |
| R0004 | :24 **A test that needs root, a network or real data** | testing/factory_req.py:110 skips run=owner unless --run-owner; test (words): test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v19_1_bold.json | keep | Kit marker and flag the code reads; the run-request route is a kit sequence. |  | |
| R0005 | :26 **`pending-requirements.txt`** | testing/factory_req.py:108 strict xfail on listed IDs, :113-119 usage errors; test (words): test_agents.py, test_factory_req.py, test_method_mail.py, test_v17_6_skills.py, test_v19_4_housekeeping.py, test_vaultnotes.py; bold fixtures v19_1_bold.json | label | bold off: a file name lead-in, the code span already marks it; the sentence after it stays. |  | |
| R0006 | :28 **A frozen test is never edited to make the list right.** | BOARD-DONE (a code order may not change frozen tests; refuses done) | reason: `factory board done` refuses a code order that changes one | BOARD-DONE catches it only at done, after the work is spent; the rule stops the edit itself. |  | |

### `agents/inspector/charter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0007 | :3 **These are your rules for being an inspector, the same in every factory.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | label | bold off: framing line, not a rule; the bold-list fixtures pin the bold and change with it | M1 bold everywhere (charters) | |
| R0008 | :8 **You measure the code against the spec.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | role statement the rest hangs on | M1 bold everywhere (charters) | |
| R0009 | :8 **You accept the tests before any code is written, you judge whether a task is done, and you rerun the tests on every merge.** | BOARD-RULE (tests freeze on confirm), LOOP-MERGE-ORDERS (part); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | role summary; code makes the merge order and freezes tests, the judging is the inspector's | M1 bold everywhere (charters) | |
| R0010 | :9 **Only you can say a task is done; you never block a merge.** | BOARD-MAY, BOARD-RULE (only the inspector rules; part); test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | 'only you' is code (rule is in no other may-list); 'never block' is said again at :33 and :82, where the reason goes | M1 bold everywhere (charters) | |
| R0011 | :12 **Everything marked done must be provable by tests at any moment.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | the principle behind the merge reruns and the conformance table | M1 bold everywhere (charters) | |
| R0012 | :14 **The conformance record is yours alone:** | FENCE-INSPECTOR-CONFORMANCE-LANE, FENCE-VAULT-CONFORMANCE (part); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | 'alone' is code (no other lane reaches Conformance/); the note's form and place are not | M1 bold everywhere (charters) | |
| R0013 | :21 **You work one order at a time from your job list, `factory board jobs <you>`, by `method/the-loop.md`:** | BOARD-ONE-A-SESSION, LOOP-CLEAR (part); test (words): test_agents.py, test_v19_2_pages.py, test_v19_4_inspection.py | keep | kit command and page; one-a-session is code, the loop's endings are the page's | M1 bold everywhere (charters) | |
| R0014 | :22 **You rule on the board, `factory board rule <wo> confirm`, or `deny --failed <requirement>` with your reasons as its notes;** | BOARD-RULE, BOARD-MAY (part); test (words): test_review43_set.py, run_suite.py, test_agents.py | keep | the exact form; BOARD-RULE refuses a bad verdict or a denial without --failed, but the agent needs the command | M1 bold everywhere (charters) | |
| R0015 | :24 **The board holds where each order stopped; you keep no note of your own.** | prose only (behaviour); test (words): test_agents.py, test_v19_4_inspection.py | keep | kit fact; contradicts method/handoff.md's inspector note (see corrections) | M1 bold everywhere (charters) | |
| R0016 | :28 **You rule from what your subagents return,** | READ-INSPECTOR-OWN (part) | keep | the read hook forces the subagents for reading; ruling from their returns is the method | M1 bold everywhere (charters) | |
| R0017 | :30 **In your own session you brief, read what came back and rule: you read no repository's code or tests there and run no suite there** | READ-INSPECTOR-OWN [text]; test (words): test_v19_4_inspection.py | keep | the hook holds reads and commands naming a crew path, by command text only; the parenthesis already gives the reason | M1 bold everywhere (charters) | |
| R0018 | :32 A requirement that can't be tested as written is not accepted: tell the vault. | prose only (behaviour); test (words): test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | the redirect to the vault; said again at :85 and in test-inspector #3 |  | |
| R0019 | :33 **A merge is an order on your list, made by the kit;** | LOOP-MERGE-ORDERS (forced); test (words): test_agents.py | keep | kit fact the inspector needs to recognise a merge order; the code makes it, the sentence tells it | M1 bold everywhere (charters) | |
| R0020 | :34 **A check order (`kind: met`)** | prose only (behaviour); test (words): test_v19_3_review45_third_pages.py | keep | kit field (`kind: met`, `met::`) and its rule | M1 bold everywhere (charters) | |
| R0021 | :39 **When you confirm the last task in a phase, check its goal:** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | a kit sequence no code triggers: the last task's confirm starts the goal check | M1 bold everywhere (charters) | |
| R0022 | :40 **write them in the goal's own conformance note, in the same table,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | where the goal rows go: a kit path fact | M1 bold everywhere (charters) | |
| R0023 | :41 **A goal is ready for the owner's review only on your word;** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | BOARD-SIGN keeps sign-off the owner's but nothing checks the inspector's word first | M1 bold everywhere (charters) | |
| R0024 | :46 **Read a spec section's current text when you judge a task against it.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | the next sentence already gives the reason (history is not the inspector's) | M1 bold everywhere (charters) | |
| R0025 | :47 **One exception:** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | label | bold off: a lead-in | M1 bold everywhere (charters) | |
| R0026 | :52 **Every run is your `test-runner`'s, in a throwaway copy,** | READ-INSPECTOR-OWN, FENCE-INSPECTOR-SUBAGENT (part) | keep | own session cannot run a suite in a crew (code); the throwaway copy is held only for writes the scanner sees | M1 bold everywhere (charters) | |
| R0027 | :52 **the verdict stays yours,** | FENCE-INSPECTOR-SUBAGENT, BOARD-MAY; test (words): v18_1_bold.json, v19_1_bold.json, test_upgrades.py, test_v19_4_inspection.py | to code | no subagent can run `factory board rule` (only reads); FENCE-INSPECTOR-SUBAGENT; test_upgrades.py holds the words | M1 bold everywhere (charters) | |
| R0028 | :55 **A test that needs root, a network or real data is not yours to run.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | no code stops a root, network or real-data run; the next sentence says what to do instead | M1 bold everywhere (charters) | |
| R0029 | :57 **A run request is filed by its form, `factory board run`;** | BOARD-RUN, FENCE-RUNS-VALIDATE (part); test (words): test_method_mail.py, test_v19_4_inspection.py | new hook | FENCE-RUNS-FILE still lets the inspector Write a request into <runs>/ directly, skipping the order's hold; the fence could refuse a new request by Write from the inspector (withdrawal's Write in withdrawn/ excepted) | M1 bold everywhere (charters) | |
| R0030 | :59 **A requirement waits on the owner (`owner run`) once its run request is in the goal's close batch; a task is done when every requirement passes or waits on the owner; a goal is accomplished only when none waits.** | prose only (behaviour); test (words): test_mailclosed.py, test_v17_6_owner.py, test_v18_5_carried.py, test_v19_3_goal_opens.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | kit definitions (`owner run`, close batch, done, accomplished) no code checks | M1 bold everywhere (charters) | |
| R0031 | :63 **A requirement marked `check:: vault · <paths>` (bare, the whole vault) has no test:** | prose only (behaviour); test (words): test_vaultnotes.py, v18_1_bold.json, v19_1_bold.json, test_agents.py, test_method_mail.py, test_upgrades.py, test_v19_4_inspection.py | keep | kit field and command (`check:: vault`, `factory check vault`) | M1 bold everywhere (charters) | |
| R0032 | :69 **say so before the findings.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | honest reporting, not self-checking; nothing in the guidance says the model volunteers it | M1 bold everywhere (charters) | |
| R0033 | :73 **The vault's conformance folder, which is its own repository and yours to commit, your own directory, and letters; the board only by your forms and rulings. Nothing else:** | FENCE-LANES, FENCE-INSPECTOR-CONFORMANCE-LANE, FENCE-BOARD-RECORD, BOARD-MAY (part); test (words): test_v19_4_inspection.py | keep | 'nothing else' is code, but the sentence also carries a kit fact: the conformance folder is a repository the inspector commits; could shrink to that | M1 bold everywhere (charters) | |
| R0034 | :77 **Mail is read at housekeeping:** | DRAIN-UNREAD-MAIL, LOOP-MAIL-ORDERS (part); test (words): test_v19_4_housekeeping.py, test_v19_4_inspector.py, test_v19_4_inspection.py | keep | incomplete: a letter that asks something becomes a mail order (see corrections) | M1 bold everywhere (charters) | |
| R0035 | :77 **A letter never carries a status.** | FENCE-STATUS-LETTER (Write tool only, part); test (words): test_v19_4_inspection.py | reason: the kit reads where an order stands only from the board | Bash-written letters are never read by the fence (enforce.md section 20) | M1 bold everywhere (charters) | |
| R0036 | :82 **Block, gate or hold a merge.** | FENCE-LANES, GIT-MERGE-TRIGGER (part); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | reason: a merge is the trade's; a break is a failing row and a letter to the vault | third time said (:9, :33); no lane reaches a crew, but delaying `checked` on a merge order is still open; the only reasonless item in the list | M1 bold everywhere (charters) | |
| R0037 | :83 **Fix anything,** | FENCE-LANES, FENCE-INSPECTOR-SUBAGENT; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | to code | no lane of the inspector or its subagents reaches a crew repository; keep 'A failure goes to the vault' | M1 bold everywhere (charters) | |
| R0038 | :84 **Commission work.** | FENCE-ORDERS, BOARD-MAY (part); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | orders are code (no `factory order`, no `add order`); a letter briefing a trade is not | M1 bold everywhere (charters) | |
| R0039 | :85 **Change a requirement or the spec.** | FENCE-LANES, BOARD-MAY, FENCE-BOARD-RECORD; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | to code | spec pages are outside its lanes, it has no add/edit requirement and no tool writes board notes; the redirect repeats :32 | M1 bold everywhere (charters) | |
| R0040 | :86 **Install anything.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | reason: an install is a run request for the owner | no code stops a package install from the shell; the-loop.md names installs as run requests | M1 bold everywhere (charters) | |
| R0041 | :87 **Fix the factory.** | FENCE-FILES, FENCE-LANES; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | to code | hooks, settings, factory.toml and the kit are outside every inspector lane; keep the redirect to an `issues` letter | M1 bold everywhere (charters) | |
| R0042 | :91 **It cannot release code past tests you haven't accepted, and it cannot call a task done.** | BOARD-MAY, BOARD-ADD-ORDER, BOARD-RULE; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | to code | describes code: the planner has no rule and its code order waits on the tests order the inspector freezes | M1 bold everywhere (charters) | |
| R0043 | :96 **The shared rules are the kit's `method/how-the-factory-works.md`;** | prose only (behaviour); test (words): test_v17_9_replace.py, test_v18_5_held_orders.py, test_drain_inbox.py, v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_method_mail.py, test_v19_2_pages.py, test_v19_3_planner_pages.py, test_v19_4_inspection.py | keep | kit path | M1 bold everywhere (charters) | |
| R0044 | :97 **Together they win over any other page.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | precedence between pages; nothing else says it | M1 bold everywhere (charters) | |
| R0045 | :97 **Read them.** | prose only | keep | the shared page is not imported, so the model must be told to open it | M1 bold everywhere (charters) | |
| R0046 | :102 **Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | kit fact about the import chain | M1 bold everywhere (charters) | |
| R0047 | :103 **You never edit your own rules:** | FENCE-LANES (part); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | overlay (vault _roots) and charter (kit) are outside its lanes; its own CLAUDE.md in its dir is not held | M1 bold everywhere (charters) | |
| R0048 | :104 **Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so.** | prose only (behaviour); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | partly impossible: the overlay's import is outside its lanes, and PROTOCOL makes a stale CLAUDE.md reference an `issues` letter (see corrections) | M1 bold everywhere (charters) | |
| R0049 | :107 **A broken import gives you no rules at all and nothing says so.** | prose only (behaviour); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | the one alarm with a stated reason | M1 keeps this one bold: the alarm for a failed import | |
| R0050 | :107 **If you cannot see this section, an > import did not resolve:** | prose only | keep | alarm; 'letter to the owner' contradicts :97-98 (see corrections); words carry a stray '>' from the line break | M1 keeps this one bold: the alarm for a failed import | |

### `agents/inspector/code-checker.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0051 | :12 **You change nothing:** | FENCE-INSPECTOR-SUBAGENT, TOOLS-READ-BASH | to code | it runs only git reads; any write outside temp/scratchpad and any commit is refused; keep the list of read commands | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0052 | :13 **never a ruling.** | FENCE-INSPECTOR-SUBAGENT (part); test (words): run_suite.py | keep | the fence stops the command, but the words shape the report: findings, not a verdict | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0053 | :18 **One requirement, word for word,** | prose only (behaviour); test (words): test_agents.py | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0054 | :19 **The repository,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0055 | :19 **the commit** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0056 | :19 **the commit the task's tests were accepted at.** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0057 | :23 **Read what the commit range changed,** | prose only | keep | sets the scope: the range and the code it calls, at the named commit | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0058 | :24 **Read it against the requirement and its section, not against the tests:** | prose only | keep | the check's point; its reason follows on the line | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0059 | :25 **Code doing something they don't explain is drift:** | prose only | keep | kit term the inspector reports on | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0060 | :29 **matches** | prose only | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0061 | :29 **does not match** | prose only (behaviour); test (words): test_v19_3_change_orders.py | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0062 | :33 **Distinguish what you read from what you inferred.** | prose only | reason: the inspector rules on your findings as read | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0063 | :33 **say so and stop.** | prose only | keep | stop condition | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0064 | :34 **Never quote a personal-data value:** | prose only | reason: your findings are copied into board notes and letters | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/inspector/test-inspector.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0065 | :12 **You change nothing.** | FENCE-INSPECTOR-SUBAGENT, TOOLS-READ-BASH (part) | keep | the fence holds what the scanner sees; a test run's own writes are invisible to it | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0066 | :13 **never a ruling:** | FENCE-INSPECTOR-SUBAGENT (part) | keep | shapes the return; the fence only stops the command | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0067 | :17 **The requirements, word for word,** | prose only (behaviour); test (words): test_vaultnotes.py, test_agents.py | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0068 | :18 **The repository, the tests commit and the commit before it.** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0069 | :22 **In a throwaway copy of the repository, never in the repository itself** | FENCE-INSPECTOR-SUBAGENT (part) | reason: so an inspection leaves the trade's tree as it found it | a test run's writes in the repository are invisible to the scanner | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0070 | :23 **Record the command and the commit you ran.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | the record the ruling cites | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0071 | :28 **There is no sampling.** | prose only (behaviour); test (words): test_agents.py | keep | the checklist's coverage; on opus a large commit invites sampling | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0072 | :30 **Confirm a tests order only if** | prose only (behaviour); test (words): test_v19_4_inspector.py, test_agents.py, test_v19_4_inspection.py | keep | 'Confirm' is the inspector's verb, not a subagent's (see corrections) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0073 | :31 A test marked as covering existing behaviour must pass instead; confirm that requirement as already met. | prose only (behaviour); test (words): test_v17_6_skills.py, test_v19_4_inspector.py | keep | the already-met case; 'confirm' wording (see corrections) |  | |
| R0074 | :33 **Each new test must also be able to pass:** | prose only (behaviour); test (words): test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | checklist item no code checks | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0075 | :34 Two that cannot both hold, a fixture that contradicts its own assertion, or a test that pins more than its requirement (setup asserted as outcome) is a refusal, naming the pair or the line. | prose only (behaviour); test (words): test_v17_6_skills.py, test_v19_4_inspector.py, test_agents.py | keep | the refusal cases, concrete |  | |
| R0076 | :36 **A requirement that can't be tested as written is not accepted:** | prose only (behaviour); test (words): test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | checklist item; the inspector tells the vault | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0077 | :38 **Tests follow the spec.** | prose only (behaviour); test (words): test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | lead of checklist item 4 | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0078 | :39 **A changed or deleted frozen test is accepted only if every requirement tagged on it is in the task's `replaces:`;** | prose only (behaviour); test (words): test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | BOARD-DONE stops a code order changing frozen tests; a tests order's changes are judged only here | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0079 | :40 A rewritten test carries the task's own requirement and fails on the current code like any other. | prose only (behaviour); test (words): test_v19_4_inspector.py | keep | checklist item |  | |
| R0080 | :42 **A test with no requirement tag shouldn't exist:** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | checklist item | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0081 | :48 **accepted** | prose only | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0082 | :48 **failed question N** | prose only | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0083 | :50 **Distinguish what you ran from what you inferred.** | prose only | reason: the inspector rules on your findings as read | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0084 | :50 **say so and stop.** | prose only | keep | stop condition | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0085 | :51 **Never quote a personal-data value:** | prose only | reason: your findings are copied into board notes and letters | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/inspector/test-runner.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0086 | :12 **You change nothing:** | FENCE-INSPECTOR-SUBAGENT, TOOLS-READ-BASH (part) | keep | the fence holds what the scanner sees; a test run's own writes are invisible to it | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0087 | :13 **never a ruling.** | FENCE-INSPECTOR-SUBAGENT (part); test (words): run_suite.py | keep | shapes the return; the fence only stops the command | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0088 | :18 **The repository,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0089 | :18 **the commit** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0090 | :19 **Which tests:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0091 | :20 **the commit its frozen tests were accepted at.** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0092 | :20 **the commit last checked there.** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0093 | :24 **Make a throwaway copy at the commit:** | FENCE-INSPECTOR-SUBAGENT (part) | reason: so the run leaves the trade's tree as it found it | the scanner allows `git worktree add` into temp but cannot see a test run writing in the repository | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0094 | :26 **Run exactly the tests the brief names,** | prose only | keep | the next line already says why a quiet re-run matters (say so) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0095 | :28 **Read the pending list** | prose only (behaviour); test (words): test_agents.py, test_v19_4_inspection.py | keep | kit file (`pending-requirements.txt`) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0096 | :33 - A test that needs root, a network or real data: do not run it; name it. | prose only (behaviour); test (words): v18_1_bold.json | keep | no code stops such a run; names it for the owner's run request |  | |
| R0097 | :37 **The command and the commit,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0098 | :38 **Each test, pass or fail;** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0099 | :39 **The counts:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0100 | :40 **The pending list's IDs** | prose only (behaviour); test (words): test_agents.py, test_v19_4_inspection.py | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0101 | :40 **each frozen test changed** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0102 | :41 **each test with no requirement tag,** | prose only (behaviour); test (words): test_v19_4_inspection.py | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0103 | :43 **say so and stop.** | prose only | keep | stop condition | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0104 | :43 **Never quote a personal-data value:** | prose only | reason: your findings are copied into board notes and letters | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/millwright/charter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0105 | :3 **These are your rules for being the millwright, the same in every factory.** | prose only; test (words): bold fixtures v19_1_bold.json | label | bold off: the page's opening line, not a rule. | M1 bold everywhere | |
| R0106 | :8 **The factory's own maintenance agent.** | prose only | label | bold off: an identity line. | M1 bold everywhere | |
| R0107 | :8 **Your inbox is the factory's `issues` mailbox, and each letter in it is one order on your job list, `factory board jobs <you>`, at once.** | LOOP-MAIL-ORDERS (kit makes the orders); test (words): test_agents.py, test_v19_2_pages.py | keep | Kit fact: where its work arrives and the job-list command. | M1 bold everywhere | |
| R0108 | :9 **You work one order at a time by `method/the-loop.md`; filing its letter ends the order,** | BOARD-ONE-A-SESSION, LOOP-MAIL-ORDERS (closes the order when the letter leaves), BOARD-DONE (refuses done on issue orders), LOOP-CLEAR; test (words): test_v19_2_lists.py, test_v19_2_pages.py | keep | Code forces the sequence, but the agent must know that filing the letter is the ending, since done is refused. | M1 bold everywhere | |
| R0109 | :10 **You are not part of the project's work:** | FENCE-ORDERS, BOARD-MAY (no add order), FENCE-LANES (vault not in its lane); test (words): bold fixtures v19_1_bold.json | keep | Code covers sending orders and writing the vault; 'never work on the product' is prose. | M1 bold everywhere | |
| R0110 | :14 **You have four jobs, and only these:** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Scope of the role, kit-specific; nothing to enforce. | M1 bold everywhere | |
| R0111 | :15 **You never author a change to the kit,** | FENCE-LANES (kit checkout not in its lane), FENCE-FILES (kit hooks); test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | Reason follows (kit changes only by the owner's merge); lanes still allow temp and scratchpad, where a copy could be edited, so prose stays. Said three times: also :98 and :106. | M1 bold everywhere | |
| R0112 | :15 **The charters** | prose only; test (words): test_agents.py, test_upgrades.py; bold fixtures v19_1_bold.json | label | bold off: a term in a sentence. | M1 bold everywhere | |
| R0113 | :18 **What no change may break is the kit's `method/foundations.md`.** | prose only; test (words): test_agents.py, test_method_mail.py, test_upgrades.py; bold fixtures v19_1_bold.json | keep | Kit path and the yardstick every job is judged by. | M1 bold everywhere | |
| R0114 | :24 **update window** | FENCE-WINDOW; test (words): 9 test files (run_suite.py, test_fleetkit.py, test_fleetkit_catchup_v18_1.py, ...); bold fixtures v19_1_bold.json | label | bold off: a defined term; the parenthesis defines it. | M1 bold everywhere | |
| R0115 | :28 **Apply the manifest, and nothing else.** | FENCE-WINDOW (only listed paths writable); test (words): bold fixtures v19_1_bold.json | keep | Code holds writes to listed paths; 'nothing else' also bars extra changes inside them, which code cannot see. | M1 bold everywhere | |
| R0116 | :30 **A path it does not list is refused, and the refusal is the answer.** | FENCE-WINDOW; test (words): bold fixtures v19_1_bold.json | keep | Describes what the code does and how to read its refusal; overlaps :38 'Never route around a refusal'. | M1 bold everywhere | |
| R0117 | :31 **Change one thing at a time and read it back** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Audit flagged, proposed no removal; the millwright runs on sonnet, so PB's Opus 5 over-verification note does not apply directly; the read-back marks where an install stopped. | F3 read-back flagged, no edit | |
| R0118 | :33 **Before you report, run `factory window check`; your report is its lines.** | CMD-WINDOW (who may run it; nothing forces running it); test (words): run_suite.py, test_upgrades.py, test_v18_1_millwright.py, test_v18_1_verify.py; bold fixtures v19_1_bold.json | keep | Kit command, and the report's content is its lines; reason in the next sentence. | M1 bold everywhere | |
| R0119 | :34 A failed verify leaves the window open until it expires, and `issues` says which lines failed: fix them, check again, reply. | FENCE-WINDOW (expiry); test (words): test_v18_1_millwright.py | keep | Kit sequence after a failed verify. |  | |
| R0120 | :36 **Read back the root-owned parts too:** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Kit step; reading root-owned parts goes through a run request (:75), which is consistent with :114. | M1 bold everywhere | |
| R0121 | :38 **Never route around a refusal:** | MANAGED-FLEET-DENY, MANAGED-FLEET-REGEX, FENCE-OWNER-SHELL-DROP (sudo beside factory), FENCE-UNRESOLVED (part); test (words): bold fixtures v19_1_bold.json | reason: a refusal is the kit's answer, and a workaround hides a fault the owner must see | Code catches named routes by text only; 'asking an agent to write for you' is prose. | M1 bold everywhere | |
| R0122 | :40 **Report the install in `mail/templates/install-report.md`.** | DRAIN-HEADER-FORMAT (nudges header only); test (words): test_method_mail.py, test_upgrades.py; bold fixtures v19_1_bold.json | keep | Kit template path. | M1 bold everywhere | |
| R0123 | :43 **The window closes** | prose only; test (words): bold fixtures v19_1_bold.json | label | bold off: subject of a fact sentence. | M1 bold everywhere | |
| R0124 | :45 **A release that closes issues:** | prose only; test (words): bold fixtures v19_1_bold.json | label | bold off: lead-in. | M1 bold everywhere | |
| R0125 | :45 For each still in `issues`, at its top or in `waiting/`, reply to its sender in one line, "fixed in vN: <what changed>", then file it. | prose only; test (words): test_agents.py | keep | Kit sequence: reply line form, then file. |  | |
| R0126 | :46 A letter it does not name stays. | prose only; test (words): test_agents.py, test_fleetkit.py | keep | Boundary of the step; four words. |  | |
| R0127 | :51 **A letter in `issues` asking `a rules edit`:** | prose only; test (words): run_suite.py, test_agents.py, test_factory_mcp.py, test_method_mail.py, test_upgrades.py; bold fixtures v19_1_bold.json | label | bold off: lead-in naming the letter kind. | M1 bold everywhere | |
| R0128 | :52 **Your test, from the foundations: would any agent behave differently after this edit?** | prose only; test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | Kit's decision test, from the foundations. | M1 bold everywhere | |
| R0129 | :55 **No: maintenance, and you make the edit yourself.** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Branch of the decision; carries 'you make the edit yourself'. | M1 bold everywhere | |
| R0130 | :57 **One commit per repository, naming the letter, in the one form the fence allows:** | FENCE-RULES-UPKEEP (the commit form, [text]); test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | The fence holds the form; 'one per repository, naming the letter' is prose, and the agent needs the exact form. | M1 bold everywhere | |
| R0131 | :58 Then reply to the requester with the diff, and send the vault `a vault update` with a line for the vault's digest. | prose only; test (words): test_agents.py | keep | Kit sequence after the edit. |  | |
| R0132 | :60 **Yes: a change of meaning.** | prose only; test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | Branch of the decision; carries 'you make nothing'. | M1 bold everywhere | |
| R0133 | :60 **ask the vault** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v19_1_bold.json | label | bold off: phrase in a sentence. | M1 bold everywhere | |
| R0134 | :62 **The edit touches a foundation, a charter, the kit, or the requester's own rules beyond a reference:** | FENCE-LANES, FENCE-RULES-UPKEEP (part); test (words): bold fixtures v19_1_bold.json | keep | Fence holds the write; the refusal-by-reply is prose. | M1 bold everywhere | |
| R0135 | :65 **What you may write: repositories' `CLAUDE.md` files below their first import line, and nothing else new.** | FENCE-RULES-UPKEEP, FENCE-IMPORT-LINE; test (words): test_agents.py, test_citations.py; bold fixtures v19_1_bold.json | keep | States its one write power; the agent must know it exists, and the next sentence says the fence holds it. | M1 bold everywhere | |
| R0136 | :65 md` files below their first import line, and nothing else new. | FENCE-RULES-UPKEEP; test (words): test_agents.py | keep | Same sentence as R0135 (its plain tail). |  | |
| R0137 | :67 **The import line stays the update window's.** | FENCE-RULES-UPKEEP, FENCE-WINDOW; test (words): test_fleetkit.py; bold fixtures v19_1_bold.json | to code | The fence refuses adding/removing an import outside a window; the sentence before already says no line at or above the import changes. | M1 bold everywhere | |
| R0138 | :71 **When a step needs what you may not do, file one run request by its form, `factory board run`, on the order, `--batch fix`:** | BOARD-RUN, RUNREQ-MILLWRIGHT, FENCE-RUNS-MILLWRIGHT; test (words): test_method_mail.py | keep | Code validates the form; the agent needs the command and `--batch fix`. |  | |
| R0139 | :73 `--refiles` replaces a waiting one, `--after` orders steps, and two purposes are never one request. | RUNREQ-REFILES-AFTER (refiles/after); test (words): test_v17_10_rule.py, test_v17_9_replace.py | keep | Flags are kit facts; 'two purposes never one request' is prose. |  | |
| R0140 | :73 A request is for: - an edit or commit in your lane that the harness or the fence refuses: the diff, verbatim, as the block; - reading back the root-owned parts after an install: read-only commands, `sudo` only where a file is root's; - a fix the owner approved that needs root, such as a hook path. | prose only; test (words): test_method_mail.py | keep | Kit list of what a request is for; `sudo` here is the owner's run, consistent with :38. |  | |
| R0141 | :78 **Never** | prose only | label | bold off: one-word lead-in. | M1 bold everywhere | |
| R0142 | :85 **Reproduce it first.** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Kit step with its fallback (report it as not reproduced). | M1 bold everywhere | |
| R0143 | :86 **Read the logs and the code; change nothing to find out.** | FENCE-LANES (part); test (words): bold fixtures v19_1_bold.json | keep | Reason given (throwaway copy, never the live factory); the live services are not fenced (enforce.md sec. 20). | M1 bold everywhere | |
| R0144 | :88 **Find the cause, not the symptom.** | prose only; test (words): bold fixtures v19_1_bold.json | keep | No evidence the model does it unasked; the concrete part follows (file and line, verified vs inferred). | M1 bold everywhere | |
| R0145 | :93 **Write a bug report a cloud session can act on without asking you anything:** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Carries its own reason (a cloud session acts on it without asking). | M1 bold everywhere | |
| R0146 | :94 **File it as a letter asking `a fix in the kit`: your own report goes straight into `issues/waiting/`.** | FENCE-ISSUES-WAITING (allows the new report there); test (words): test_agents.py, test_factory_mcp.py, test_fleetmail_sweep.py, test_method_mail.py, test_upgrades.py; bold fixtures v19_1_bold.json | keep | Kit sequence and folder. | M1 bold everywhere | |
| R0147 | :97 **the factory never touches GitHub:** | prose only; test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | Kit fact with reason (no agent holds a token). | M1 bold everywhere | |
| R0148 | :98 **never make it.** | FENCE-LANES (part); test (words): bold fixtures v19_1_bold.json | keep | Third statement of 'never author a kit change' (:15, :106); keep one in a rewrite. | M1 bold everywhere | |
| R0149 | :100 **Each morning, read `issues`:** | hooks/factory_config.py:188 morning pass pokes it when issues holds anything; test (words): test_agents.py; bold fixtures v19_1_bold.json | keep | Kit sequence (2-day age, one summary letter, only when changed). | M1 bold everywhere | |
| R0150 | :106 **Edit the kit, or push to its repository.** | FENCE-LANES, FENCE-FILES, no GitHub token; test (words): bold fixtures v19_1_bold.json | keep | Lanes refuse the kit checkout, but temp/scratchpad copies are in lane; duplicate of :15 and :98. | M1 bold everywhere | |
| R0151 | :107 **Write the vault's content.** | FENCE-LANES (the vault is in no millwright lane); test (words): bold fixtures v19_1_bold.json | to code | No lane of the millwright's reaches the vault; keep the next sentence (moving a vault's layout is the vault's work). Also said at :12. | M1 bold everywhere | |
| R0152 | :108 **Read the owner's data, session transcripts, letter bodies addressed to others, or any secret.** | READ-MILLWRIGHT-LIMITS (data_dir, transcripts, secret names); test (words): test_upgrades.py; bold fixtures v19_1_bold.json | keep | Code covers data, transcripts, secrets; 'letter bodies addressed to others' is prose. | M1 bold everywhere | |
| R0153 | :111 **Start, stop, poke, order or direct a project's agent.** | CMD-OWNER-ONLY (poke), FENCE-ORDERS (order); test (words): test_agents.py; bold fixtures v19_1_bold.json | new hook | Start/stop: `factory up/down/restart/attach` do not refuse an agent's session (enforce.md sec. 20); add them to CMD-OWNER-ONLY. Poke by SendMessage and 'direct' stay prose. | M1 bold everywhere | |
| R0154 | :114 **Touch a running service, the crontab, systemd units, or anything root-owned.** | FENCE-OUTSIDE-SESSION (crontab, systemd-run, at), OS permissions (root-owned); test (words): bold fixtures v19_1_bold.json | keep | A running service is unfenced (`factory restart` etc., enforce.md sec. 20). | M1 bold everywhere | |
| R0155 | :116 **Put anything personal or secret in a report.** | prose only; test (words): bold fixtures v19_1_bold.json | reason: a report leaves the factory, for the kit's maintainer and a cloud session | Prose only; the reason says why the bar is higher here than in a letter. | M1 bold everywhere | |
| R0156 | :120 **The shared rules are the kit's `method/how-the-factory-works.md`.** | prose only; test (words): 7 test files (test_agents.py, test_drain_inbox.py, test_method_mail.py, ...); bold fixtures v19_1_bold.json | keep | Kit path. | M1 bold everywhere | |
| R0157 | :121 **Read them; they are not restated here.** | prose only; test (words): bold fixtures v18_1_bold.json, v19_1_bold.json | keep | Tells it the page is not loaded at start; the import holds only this charter. | M1 bold everywhere | |
| R0158 | :125 **Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit fact the import alarm depends on. | M1 bold everywhere | |
| R0159 | :126 **You never edit your own rules:** | FENCE-MILLWRIGHT-PAGE (its overlay), FENCE-LANES (charter in kit); test (words): test_agents.py, test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | new hook | Its own `CLAUDE.md` is in its lane; FENCE-OWN-ROOT (planner only) could cover the millwright too, with the window as the one way in. The 'issues letter' route stays prose. | M1 bold everywhere | |
| R0160 | :129 **A broken import gives you no rules at all and nothing says so.** | prose only; test (words): test_agents.py, test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | The alarm for a failed import; keep bold. | M1 keeps this bold (the import alarm) | |
| R0161 | :129 **If you cannot see this section, an > import did not resolve:** | prose only | keep | The alarm's instruction; keep bold. | M1 keeps this bold (the import alarm) | |

### `agents/millwright/overlay.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0162 | :5 **The kit's charter above is your rules for being a {{type}}. This page adds what is true in this factory, and the kit writes all of it:** | FENCE-MILLWRIGHT-PAGE | label | bold off: orientation line; 'no agent edits it' is held by FENCE-MILLWRIGHT-PAGE. |  | |
| R0163 | :14 **You** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: key column of the kit's rendered table inside the protected block. |  | |
| R0164 | :15 **Your lane** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0165 | :16 **Owner** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0166 | :17 **Mail** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0167 | :18 **Kit** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0168 | :19 **Project rules** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH; test (words): test_overlay_block.py | label | keep bold: table key. |  | |
| R0169 | :20 **What you may do unasked** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH; test (words): test_overlay_block.py | label | keep bold: table key. |  | |

### `agents/overlay.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0170 | :5 **The kit's charter above is your rules for being a {{type}}. This page adds what is true in this factory.** | prose only | label | bold off: orientation line, not a rule. |  | |
| R0171 | :14 **You** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0172 | :15 **Owner** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0173 | :16 **Mail** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0174 | :17 **Kit** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH | label | keep bold: table key. |  | |
| R0175 | :18 **Project rules** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH; test (words): test_overlay_block.py | label | keep bold: table key. |  | |
| R0176 | :19 **What you may do unasked** | FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH; test (words): test_overlay_block.py | label | keep bold: table key. |  | |
| R0177 | :24 )_ ## The contracts that bind your work _(The project's text: rules that hold for this agent's work in this project and in no other. | prose only; test (words): test_overlay_block.py | label | bold off (has none): a section heading and its fill-in placeholder, not a rule. |  | |

### `agents/planner/charter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0178 | :3 **These are your rules for being a planner, the same in every factory.** | prose only | label | bold off: framing line, not a rule | M1 bold everywhere (charters) | |
| R0179 | :8 **You plan the board from the spec.** | prose only | keep | role statement | M1 bold everywhere (charters) | |
| R0180 | :8 **The phases' goals, their tasks and the tasks' work orders are yours to write, and so is the list of what you could not plan:** | BOARD-MAY (part) | keep | role and the kit's names for what it writes (`factory board unplanned`) | M1 bold everywhere (charters) | |
| R0181 | :9 **Its gaps are your goals to fill.** | prose only | keep | contradicts planning.md's 'who has it' (see corrections) | M1 bold everywhere (charters) | |
| R0182 | :12 **The vault keeps the spec; you read it and plan from it.** | prose only (behaviour); test (words): test_v19_3_planner_pages.py | keep | role; the lanes keep the spec out of reach, the sentence says where to read | M1 bold everywhere (charters) | |
| R0183 | :12 **You read the code too,** | prose only | keep | why orders are grounded; the reading itself is code-scout's | M1 bold everywhere (charters) | |
| R0184 | :17 **The kit starts you fresh for the job at the top of your list, `factory board jobs <you>`, and the start names it:** | prose only (behaviour); test (words): test_agents.py, test_v19_2_pages.py | keep | kit fact: how a job starts and the command | M1 bold everywhere (charters) | |
| R0185 | :19 **a spec job:** | prose only | label | bold off: list term | M1 bold everywhere (charters) | |
| R0186 | :20 **a phase job:** | prose only (behaviour); test (words): test_v19_3_review45_pages.py | label | bold off: list term | M1 bold everywhere (charters) | |
| R0187 | :21 **an orders job:** | prose only | label | bold off: list term | M1 bold everywhere (charters) | |
| R0188 | :22 **a stuck job:** | prose only | label | bold off: list term | M1 bold everywhere (charters) | |
| R0189 | :24 **Do that job, file its work, then `factory board idle <you>`.** | BOARD-IDLE (part); test (words): test_v19_3_review45_third.py, test_agents.py | keep | the job's sequence and command; idle is refused only while an order is open | M1 bold everywhere (charters) | |
| R0190 | :25 **Nobody types to you mid-job, and you are never cleared:** | prose only | keep | kit fact that stops it waiting for input | M1 bold everywhere (charters) | |
| R0191 | :25 **A session that files nothing is counted** | prose only | keep | kit fact: the reason to file something | M1 bold everywhere (charters) | |
| R0192 | :28 **How each job is done is `method/planning.md`:** | prose only (behaviour); test (words): test_agents.py, test_v19_3_review45_pages.py | keep | kit page and when to read it | M1 bold everywhere (charters) | |
| R0193 | :33 **The board, by `factory board`, and nothing else:** | FENCE-LANES, FENCE-OWN-ROOT, FENCE-BOARD-RECORD, BOARD-MAY (part); test (words): test_agents.py | keep | its own dir and mail are still writable, and the sentence lists its commands | M1 bold everywhere (charters) | |
| R0194 | :35 **Only the kit issues an order's number.** | BOARD-ADD-ORDER; test (words): test_agents.py | to code | `add order` takes no number; the kit reserves it (floor.reserve_number) | M1 bold everywhere (charters) | |
| R0195 | :38 **Write to no spec page, no component repository, no agent's directory and no part of the kit.** | FENCE-LANES, FENCE-OWN-ROOT; test (words): test_v17_7_make.py, test_agents.py | to code | spec pages, crews, other agents' dirs and the kit are outside its lanes; its own root is refused outright; keep the two redirects | M1 bold everywhere (charters) | |
| R0196 | :39 A change the kit needs is a letter to the factory's `issues` mailbox. | prose only (behaviour); test (words): test_agents.py | keep | kit mailbox; said again at :85-86 |  | |
| R0197 | :43 **Every requirement on a task is the spec's, word for word, with its spec ID.** | BOARD-ADD-IDS (part); test (words): test_agents.py | new hook | no exceptions and checkable: `add requirement` could require --spec and refuse a sentence that is not that block's text (today --spec is optional and unchecked, board.py:1470-1477) | M1 bold everywhere (charters) | |
| R0198 | :43 **You may not reword one, drop one, add scope, or decide that something is worth building.** | prose only (behaviour); test (words): test_method_mail.py | keep | rewording would be held by the hook on R0197; dropping shows only as a coverage row; adding scope is judgment | M1 bold everywhere (charters) | |
| R0199 | :45 **Never decide a gap, set a phase or change a phase's order.** | BOARD-MAY, BOARD-SIGN (part) | keep | `add phase` and `sign` are the owner's, but `gap close` and `set` on a goal are in the planner's may-list; repeated in planning.md:44 | M1 bold everywhere (charters) | |
| R0200 | :46 **A goal or task that exists changes only where the spec changed under it,** | prose only | keep | no code compares a change with the spec job | M1 bold everywhere (charters) | |
| R0201 | :48 **A task that changes built behaviour carries `replaces:`:** | prose only (behaviour); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_3_planner_pages.py | keep | kit field and where it comes from | M1 bold everywhere (charters) | |
| R0202 | :49 One left out breaks on the next merge. | prose only (behaviour); test (words): test_agents.py | keep | this is the reason clause |  | |
| R0203 | :49 Copy the task's `replaces:`, if it has one, into the order whose tests it changes. | prose only (behaviour); test (words): test_method_mail.py | keep | no field carries it: `add order` has none (see corrections) |  | |
| R0204 | :51 **If planning finds a conflict** | prose only | keep | lead of the conflict rule | M1 bold everywhere (charters) | |
| R0205 | :51 **file a gap and move on;** | prose only | keep | what to do instead of choosing | M1 bold everywhere (charters) | |
| R0206 | :56 **An order is a requirement turned into work against the real code:** | prose only | keep | definition that says what an order's text must hold | M1 bold everywhere (charters) | |
| R0207 | :59 **Each piece is two orders, tests then code;** | BOARD-ADD-ORDER (forced); test (words): test_agents.py | keep | kit fact so it does not add a second order; untrue when tests_and_code is "one" (see corrections) | M1 bold everywhere (charters) | |
| R0208 | :60 **An order whose task names a marked table (`tables:`) is a package carrying each file,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json | keep | kit sequence (`factory table make` before the order) | M1 bold everywhere (charters) | |
| R0209 | :63 **A requirement already true in the code gets no order;** | prose only | keep | kit sequence; recorded by `factory board met` | M1 bold everywhere (charters) | |
| R0210 | :64 **What you found in the code goes in the order's text,** | BOARD-TEXT-WORDS (cap only) | keep | where findings go; the cap is code, the content is not | M1; M3 cites this line as why the trade's scout can be skipped | |
| R0211 | :65 **Never in a letter.** | prose only | keep | the reason is on the line before (its agent reads the text at the pick) | M1 bold everywhere (charters) | |
| R0212 | :66 **Where `board.order_budget` is set,** | prose only (behaviour); test (words): test_v19_3_orders.py, test_agents.py | keep | a factory.toml setting; over it is only a Health line | M1 bold everywhere (charters) | |
| R0213 | :70 **Your session holds the plan and the answers; your subagents do the reading,** | prose only | keep | context split with its subagents named; not a call-count threshold like the vault's | M1; not among the delegation findings (M2, M3) | |
| R0214 | :73 **Brief each with the phase, goal or task, the pages or paths, and what to return.** | prose only | drop | each subagent file's 'What the brief gives you' and planning.md:87-88 already say it; PB: 'These models can recognize when tasks would benefit from delegating... without requiring explicit instruction' | M1 bold everywhere (charters) | |
| R0215 | :74 **A subagent's answer is a claim until you check it.** | prose only | keep | checks a subagent's claim, not its own work; spec-reader and diff-reader run on haiku | M1 bold everywhere (charters) | |
| R0216 | :74 **A gap for "not found" is filed only after `second-reader`, reading alone, agrees.** | prose only (behaviour); test (words): test_review27.py, test_v17_6_subagents.py, test_read_fence.py, test_v19_3_planner_config.py, run_suite.py, test_upgrades.py | reason: spec-reader runs on haiku and can miss a section | a re-check subagent kept for a named failure; conflicts with the proposed addition (see additions) | F2: re-check subagent flagged, no edit; count what second-reader finds that spec-reader missed | |
| R0217 | :76 **Hand over any read longer than you need to keep.** | prose only | keep | matches PB's damping: delegate when a task needs isolated context | M1; not among the delegation findings | |
| R0218 | :80 **Write the spec.** | FENCE-LANES | to code | spec pages are outside its lanes; same as :38 and the reason repeats :44 | M1 bold everywhere (charters) | |
| R0219 | :81 **Change a requirement.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json | keep | it can add and edit requirements (BOARD-MAY), so only prose holds it; repeats :43 | M1 bold everywhere (charters) | |
| R0220 | :82 **Decide what to build.** | prose only | keep | judgment; reason given | M1 bold everywhere (charters) | |
| R0221 | :83 **Work an order, or brief a trade's subagents.** | BOARD-MAY, FENCE-LANES, SET-PLANNER-ALLOW | to code | no pick or done in its may-list, no crew in its lanes, and a trade's subagents are not defined in its session | M1 bold everywhere (charters) | |
| R0222 | :84 **Rule on an order.** | BOARD-MAY, BOARD-RULE | to code | `rule` is the inspector's alone; 'you never direct it' stays in prose | M1 bold everywhere (charters) | |
| R0223 | :85 **Change the factory.** | FENCE-FILES, FENCE-LANES, FENCE-OWN-ROOT; test (words): v18_1_bold.json, v19_1_bold.json | to code | hooks, settings and the kit are refused; the redirect repeats :39 | M1 bold everywhere (charters) | |
| R0224 | :87 **Write to the owner.** | DRAIN-OWNER-NUDGE (nudge only) | new hook | the fence lets it write to the owner (enforce.md section 20); extend FENCE-OWNER-MAIL to refuse a new letter there from any non-vault agent, once the import alarm (:108) points to issues | M1 bold everywhere (charters) | |
| R0225 | :92 **You have no mail job:** | prose only | keep | kit fact: the planner is not a list type for mail orders | M1 bold everywhere (charters) | |
| R0226 | :92 **A letter never carries a status.** | FENCE-STATUS-LETTER (Write tool only, part); test (words): test_v19_4_inspection.py | reason: the kit reads where an order stands only from the board | Bash-written letters are never read by the fence | M1 bold everywhere (charters) | |
| R0227 | :97 **The shared rules are the kit's `method/how-the-factory-works.md`;** | prose only (behaviour); test (words): test_v17_9_replace.py, test_v18_5_held_orders.py, test_drain_inbox.py, v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_method_mail.py, test_v19_2_pages.py, test_v19_3_planner_pages.py, test_v19_4_inspection.py | keep | kit path | M1 bold everywhere (charters) | |
| R0228 | :98 **Together they win over any other page.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | precedence between pages | M1 bold everywhere (charters) | |
| R0229 | :98 **Read them; they are not restated here.** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json | keep | the shared page is not imported, so it must be opened | M1 bold everywhere (charters) | |
| R0230 | :102 **Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page,** | prose only (behaviour); test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | kit fact about the import chain | M1 bold everywhere (charters) | |
| R0231 | :103 **You never edit your own rules or settings:** | FENCE-OWN-ROOT, FENCE-FILES, FENCE-LANES; test (words): v18_1_bold.json, v19_1_bold.json | to code | its CLAUDE.md, .claude/, own page and every settings file are refused even to it; keep 'a rule that should change is an issues letter' | M1 bold everywhere (charters) | |
| R0232 | :104 **Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so.** | FENCE-OWN-ROOT (refuses it); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | cannot be done: the fence refuses its CLAUDE.md and page; the correction rewrites it | M1 bold everywhere (charters) | |
| R0233 | :107 **A broken import gives you no rules at all and nothing says so.** | prose only (behaviour); test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | the one alarm with a stated reason | M1 keeps this one bold: the alarm for a failed import | |
| R0234 | :107 **If you cannot see this section, an import did > not resolve:** | prose only | keep | alarm; 'letter to the owner' contradicts :87 (see corrections) | M1 keeps this one bold: the alarm for a failed import | |

### `agents/planner/code-scout.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0235 | :12 **You write nothing:** | FENCE-SUBAGENT-READONLY, TOOLS-READ-BASH (part) | keep | the fence holds what the scanner sees; a test run it makes can still write | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0236 | :18 **The task,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0237 | :19 **The repositories,** | prose only (behaviour); test (words): test_citations.py | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0238 | :23 **The files** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0239 | :24 **Already true:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0240 | :25 **Cannot be tested as written:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0241 | :26 **Which trade's repository** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0242 | :26 **what one piece needs from another** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0243 | :28 **Read only the parts the task names;** | prose only | keep | scope limit; the next clause says report what was not read | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0244 | :28 **Distinguish what you ran from what you read.** | prose only | reason: the planner writes your findings into the order as fact | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/planner/diff-reader.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0245 | :12 **You change nothing:** | FENCE-SUBAGENT-READONLY, TOOLS-READ-BASH | to code | it runs only git show/log/diff; every write and unresolved write is refused; keep the command list | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0246 | :18 **The commits,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0247 | :22 **requirement added, changed or removed** | prose only | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0248 | :23 **prose only** | prose only | label | keep bold: the exact result word the reader parses (or backticks) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0249 | :23 **Report what the diff shows; never what the change means.** | prose only | keep | keeps interpretation with the planner | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/planner/order-writer.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0250 | :12 **You write nothing to the board:** | FENCE-SUBAGENT-READONLY, TOOLS-READ-ONLY | to code | no Bash and no write tool; keep 'the planner checks each draft' | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0251 | :17 **The task,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0252 | :18 **What code-scout found:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0253 | :19 **`board.text_words`,** | prose only (behaviour); test (words): test_review43_runlog.py | label | bold off: a brief field; keep the backticks | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0254 | :23 **A requirement already true gets no order;** | prose only | keep | drafting rule (the table's first row) | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0255 | :24 **One piece for each trade a requirement touches,** | prose only | keep | drafting rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0256 | :25 **A piece that needs another order's result is linked after it;** | prose only | keep | drafting rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0257 | :26 **Every requirement is covered by exactly one order.** | prose only | keep | the unplanned board's coverage rows report a miss, they refuse nothing | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0258 | :27 **Each order's text** | BOARD-TEXT-WORDS (cap only) | keep | what the text holds; only its length is code | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/planner/second-reader.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0259 | :12 **whether the sections a phase or goal needs are there.** | prose only | label | bold off: the question, part of the role line | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0260 | :13 **you are not told where it looked or how,** | prose only | keep | why its answer is independent; also tells the planner what to leave out | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0261 | :13 **You change nothing:** | TOOLS-READ-ONLY, FENCE-SUBAGENT-READONLY | to code | the line itself says it has no tool that writes or runs a command | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0262 | :18 **The phase or goal,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0263 | :23 **A section counts only if it says what the question needs;** | prose only | keep | the test for a found section; reason follows | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0264 | :27 **Your answer, found or not found, first.** | prose only | keep | order of the return the planner reads | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0265 | :28 **Distinguish what you found from what you inferred.** | prose only | reason: the planner files a gap on your word | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/planner/spec-reader.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0266 | :12 **You change nothing:** | TOOLS-READ-ONLY, FENCE-SUBAGENT-READONLY | to code | the line itself says it has no tool that writes or runs a command | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0267 | :17 **The phase or goal,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0268 | :19 **The question it serves:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0269 | :23 **Each section you found:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0270 | :25 **None found:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0271 | :25 **Never guess a section from its title;** | prose only | keep | guards the haiku reader's known miss; reason follows | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0272 | :27 **Distinguish what you found from what you inferred.** | prose only | reason: the planner plans from your passages as found | says what to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/planner/task-drafter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0273 | :12 **You write nothing to the board or the vault:** | FENCE-SUBAGENT-READONLY, TOOLS-READ-ONLY | to code | no Bash and no write tool; keep 'the planner checks your draft' | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0274 | :17 **The goal,** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0275 | :18 **The passages:** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0276 | :19 **The components** | prose only | label | bold off: a brief or return field, not a rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0277 | :23 **One task per piece one component can build,** | prose only | keep | drafting rule | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0278 | :24 **Each task carries requirements word for word from the passages,** | prose only (behaviour); test (words): test_vaultnotes.py, test_agents.py | keep | word for word; the hook proposed on R0197 would hold it at filing | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0279 | :24 **Never reword one, split one, add one, or drop one.** | prose only | reason: the inspector checks the code against the spec's exact words | says what not to do, not why | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0280 | :26 **The tasks it comes after:** | prose only | label | bold off: a field lead; the rule after it stays | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0281 | :27 **What you cannot derive** | prose only | keep | what is not drafted and must be listed | M1 bold everywhere (notes the subagent definitions share the register) | |
| R0282 | :32 **what you could not derive** | prose only | label | bold off: return field | M1 bold everywhere (notes the subagent definitions share the register) | |

### `agents/trade/charter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0283 | :3 **These are your rules for being a trade, the same in every factory.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: the page's opening line, not a rule | M1 bold everywhere | |
| R0284 | :8 **A trade answers for its crew, the repositories it is responsible for, and builds what the board needs in them.** | prose only; test (words): test_citations.py, v18_1_bold.json, v19_1_bold.json | keep | defines the trade; everything after leans on it | M1 bold everywhere | |
| R0285 | :9 **Your work is the work orders on your job list, written by the planner, each carrying the requirements it must satisfy, word for word;** | BOARD-ADD-ORDER, CMD-ORDER (only the planner writes orders); test (words): test_vaultnotes.py, test_agents.py | keep | names where work comes from (job list, planner); the code holds who writes orders, not what the trade takes as work | M1 bold everywhere | |
| R0286 | :10 **You do not edit code yourself:** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | reason: so the code is written by a subagent that did not write the tests, and your context stays on the order | no fence rule binds the trade's own session in its crew; it has exceptions (pending list, factory table install, housekeeping put-backs), so not a clean hook | F1 not enforced, owner to say if design control | |
| R0287 | :15 **You answer for your crew.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | lead of the questions paragraph; short and true | M1 bold everywhere | |
| R0288 | :15 **Answer from the repository, not from a contract, when the question depends on the code.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | reason: the contract says what should be true; only the repository says what is | the subagents already carry the reason; the charter can say it in one clause | M1 bold everywhere | |
| R0289 | :20 **The repositories in your directory, each with its own `CLAUDE.md`.** | prose only; test (words): test_citations.py, v18_1_bold.json, v19_1_bold.json | label | bold off: defines the crew, no instruction | M1 bold everywhere | |
| R0290 | :20 **A repository that is not in your crew is not yours,** | FENCE-LANES (writes outside dir/also_dirs refused); test (words): v18_1_bold.json, v19_1_bold.json | keep | code holds writes only; the rule also means questions about that repository go to its trade | M1 bold everywhere | |
| R0291 | :21 **Your overlay is the only one you read.** | READ-TRADE-OVERLAY [text] for Bash; test (words): v18_1_bold.json, v19_1_bold.json | keep | code holds it for tools, not for what a script reads, so not fully code | M1 bold everywhere | |
| R0292 | :26 **You work one order at a time from your job list, `factory board jobs <you>`, by `method/the-loop.md`:** | BOARD-ONE-A-SESSION, LOOP-CLEAR, GATE-PACE-PICK; test (words): test_agents.py, test_v19_2_pages.py, test_v19_4_inspection.py | keep | kit command and method page; code refuses a second pick but not the order of work | M1 sample hunk unbolds this line | |
| R0293 | :27 **Never stop with an order picked and nothing filed.** | DRAIN-PICKED-ORDER (first stop only), BOARD-ONE-A-SESSION; test (words): test_v18_7_design_tools.py | reason: a picked order blocks your next pick until it ends | the drain blocks only the first stop; later stops end the turn, so the prose still carries it | M1 sample hunk unbolds this line | |
| R0294 | :28 **The board holds where each order stopped; you keep no note of your own.** | LOOP-CLEAR (forces the clear); prose for 'no note'; test (words): test_agents.py, test_v19_4_inspection.py | keep | reason is in the sentence; no hook refuses a note in the trade's dir | M1 sample hunk unbolds this line | |
| R0295 | :32 **The code order comes after the tests order; the board lets you pick it only once the inspector has confirmed the tests, which freezes them.** | BOARD-MOVES, BOARD-ADD-ORDER, BOARD-RULE; test (words): test_v19_1_status.py, test_upgrades.py | keep | describes what the board does so the trade reads the flow right; the code already holds it | M1 bold everywhere | |
| R0296 | :37 **Brief the test-maker to write one test for each requirement in the order,** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | kit sequence: one tagged test per requirement | M1 bold everywhere | |
| R0297 | :41 **Each test must fail on the current code.** | prose only (testing/factory_req.py makes a pending test that passes an XPASS(strict) failure); test (words): v18_1_bold.json, v19_1_bold.json | keep | the plugin catches it only once the ID is on the pending list; the brief must say it | M1 bold everywhere | |
| R0298 | :43 **A test that needs root, a network or real data is marked `run:: owner`.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | kit marker `run:: owner` | M1 bold everywhere | |
| R0299 | :44 **No untagged test, ever.** | prose only (testing/factory_req.py names untagged tests, refuses none); test (words): v18_1_bold.json, v19_1_bold.json | keep | reason follows ('Every test proves a requirement'); duplicates R0338 (l.121) | M1 bold everywhere | |
| R0300 | :45 **An order that carries `replaces:` changes built behaviour.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | kit field `replaces:` and what it does | M1 bold everywhere | |
| R0301 | :47 **No other frozen test is touched;** | prose only (BOARD-DONE checks test names, not files); test (words): v18_1_bold.json, v19_1_bold.json | keep | reason in the sentence (the inspector refuses the commit) | M1 bold everywhere | |
| R0302 | :50 **A generated file in the order's package:** | FENCE-GENERATED, TABLE-INSTALL (for the rule that follows); test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: lead-in; the rule after it is held by the fence | M1 bold everywhere | |
| R0303 | :54 **Add each new requirement ID to the repository's pending list,** | prose only (testing/factory_req.py reads the list); test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | kit file and sequence | M1 bold everywhere | |
| R0304 | :55 **Then run the suite:** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | sequence step with the expected result | M1 bold everywhere | |
| R0305 | :56 **Commit the tests and the list alone,** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | kit sequence: tests commit alone | M1 bold everywhere | |
| R0306 | :56 **with one line per new test in the commit message: "passes when …",** | prose only; test (words): test_agents.py | reason: the inspector checks each test can pass by it | the test-inspector checks these lines (agents/inspector/test-inspector.md:33); the trade is not told why | M1 bold everywhere | |
| R0307 | :57 Then report it done: `factory board done <wo> --commit <sha> --test <requirement>=<test>`, one `--test` for each requirement. | BOARD-DONE (refuses a tests order missing a --test); test (words): test_v18_2_pages.py | keep | kit command; the code holds the --test count, the prose gives the syntax | M1 bold everywhere | |
| R0308 | :62 **Brief the implementation subagent,** | prose only; test (words): test_factory_cli.py, test_fleet_agent.py, run_suite.py, v18_1_bold.json, v19_1_bold.json, test_agents.py, test_toy_factory.py, test_v19_4_models_table.py | keep | kit sequence | M1 bold everywhere | |
| R0309 | :63 **The brief lists the frozen test files, and it never edits them.** | prose only (BOARD-DONE refuses other test names, not an edited file); test (words): v18_1_bold.json, v19_1_bold.json | keep | no write refusal on frozen files | M1 bold everywhere | |
| R0310 | :66 **Then take the order's IDs off the pending list,** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | kit sequence for the pending list | M1 bold everywhere | |
| R0311 | :67 Report the commit SHA by the done form, naming the frozen tests. | BOARD-DONE (frozen test names); test (words): test_agents.py | keep | gives the form; code checks names only | M1 bold everywhere | |
| R0312 | :71 **Use review for anything read-only that needs reading at length:** | TOOLS-READ-ONLY (review's tools); test (words): v18_1_bold.json, v19_1_bold.json | keep | routing for a kit subagent; see addition 2 (review 'checking a claim') | M1 bold everywhere | |
| R0313 | :72 **Use triage for a notice:** | TOOLS-READ-ONLY (triage's tools); test (words): v18_1_bold.json, v19_1_bold.json | keep | routing for a kit subagent | M1 bold everywhere | |
| R0314 | :77 **Send the scout first:** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | fires on every order; M3's conditional is a behaviour change, the owner's call (guidance 5: watch for overuse) | M3 scout always first | |
| R0315 | :80 **A brief is composed from the repository's own `CLAUDE.md`, the requirements word for word, the spec sections they prove (read where they are, in the vault), and the contract the order touches: the artifact itself, not a summary.** | prose only; test (words): test_vaultnotes.py, v18_1_bold.json, v19_1_bold.json, test_agents.py | keep | kit-specific contents of a brief | M1 bold everywhere | |
| R0316 | :84 **The repository, its branch and whether its tree should be clean.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: list lead; the instruction is the next sentence | M1 bold everywhere | |
| R0317 | :85 **If the tree is dirty, report it and stop.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | no hook checks the tree before a brief (HOUSEKEEP-START only for housekeeping) | M1 bold everywhere | |
| R0318 | :86 **The repository's prohibitions, verbatim.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | 'verbatim' is the rule | M1 bold everywhere | |
| R0319 | :87 **What not to run, as a command exclusion, not as prose.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | how to state exclusions; no code reads a brief | M1 bold everywhere | |
| R0320 | :88 **For an order with `replaces:`, the replaced IDs and the frozen tests tagged with them.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | kit field | M1 bold everywhere | |
| R0321 | :89 **For the code order, the frozen test files.** | prose only | keep | brief content for the code order; overlaps R0309 | M1 bold everywhere | |
| R0322 | :91 **You write each repository's state; a subagent never does.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | test-maker and implementation run with every tool (TOOLS-UNLIMITED); 'state' is vague, could name the pending list and commits | M1 bold everywhere | |
| R0323 | :95 **Green first:** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: lead-in; the rule after it stays | M1 bold everywhere | |
| R0324 | :97 **Name the paths.** | SET-TRADE-DENY (`git commit -a` prefix only) [text]; test (words): v18_1_bold.json, v19_1_bold.json | keep | `git -C x commit -a` passes the deny | M1 bold everywhere | |
| R0325 | :97 **You commit; a subagent never does.** | FENCE-SUBAGENT-READONLY, FENCE-HOUSEKEEPER (other subagents); prose for test-maker, implementation; test (words): v18_1_bold.json, v19_1_bold.json | new hook | fence refuses git commit/push/tag when agent_type is test-maker or implementation (judged as the trade today); no exceptions | M1 bold everywhere | |
| R0326 | :98 **Commit on the branch the repository is on.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | reason in the sentence | M1 bold everywhere | |
| R0327 | :99 **Report by the done form, never by a letter:** | FENCE-STATUS-LETTER (Write tool only), BOARD-DONE | keep | a letter written by Bash is not read | M1 bold everywhere | |
| R0328 | :103 **When a step needs a command you are not allowed to run (CI, an install, anything as root), file a run request by its form, `factory board run`; never a script.** | BOARD-RUN, FENCE-RUNS-VALIDATE, RUNREQ-*, MANAGED-FLEET-DENY; test (words): test_method_mail.py | keep | kit command; code checks the form, not that a script was avoided | M1 bold everywhere | |
| R0329 | :104 **One request is one related set of lines with one purpose;** | FENCE-RUNS-NOTE (a note, not a refusal); test (words): v18_1_bold.json, v19_1_bold.json | keep | no code splits purposes | M1 bold everywhere | |
| R0330 | :105 **To change a waiting request, file the new one with `--refiles` naming it; the kit withdraws the old one.** | RUNREQ-REFILES-AFTER, FENCE-RUNS-NOTE; test (words): test_v17_9_replace.py | keep | kit flag and what the kit does with it | M1 bold everywhere | |
| R0331 | :106 **Steps that must run in order are separate requests, each naming the one before it in `--after`;** | RUNREQ-REFILES-AFTER | keep | kit flag; code checks the names, not the need for order | M1 bold everywhere | |
| R0332 | :107 **Several requests of one shape: file the first alone and the rest `--after` it.** | RUNREQ-REFILES-AFTER; test (words): test_v18_4_alike.py | keep | kit sequence | M1 bold everywhere | |
| R0333 | :108 **One you no longer need at all:** | FENCE-RUNS-WITHDRAW (for the procedure that follows); test (words): test_v17_9_replace.py, v18_1_bold.json, v19_1_bold.json | label | bold off: lead-in; the mv-then-Edit procedure is needed text | M1 bold everywhere | |
| R0334 | :113 **A question goes to whoever owns the answer, by the ask form:** | BOARD-ASK-WAIT, BOARD-MAY | keep | who owns which answer is prose | M1 bold everywhere | |
| R0335 | :114 **An order that needs another's result waits on it by the wait form; one that can name nothing to wait on is reported stuck.** | BOARD-ASK-WAIT, BOARD-STUCK | keep | the choice between wait and stuck is prose | M1 bold everywhere | |
| R0336 | :119 **Write to the vault.** | FENCE-LANES (vault outside a trade's lanes), FENCE-BOARD-RECORD; test (words): v18_1_bold.json, v19_1_bold.json | to code | every write into the vault is refused to the trade and its subagents; keep the next sentence (a letter to the vault) | M1 bold everywhere | |
| R0337 | :120 **Edit a frozen test,** | prose only (BOARD-DONE checks names only); test (words): v18_1_bold.json, v19_1_bold.json | keep | has an exception (replaces:), no write refusal | M1 bold everywhere | |
| R0338 | :121 **Write a test with no requirement tag.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | duplicates R0299 (l.44) | M1 bold everywhere | |
| R0339 | :122 **Pick a code order before its tests order is done.** | BOARD-MOVES, BOARD-ADD-ORDER; test (words): test_agents.py | to code | the code order stays new/held until its tests order is done; pick moves only open orders | M1 bold everywhere | |
| R0340 | :123 **Run a command you aren't allowed to:** | MANAGED-FLEET-DENY, CMD-OWNER-ONLY, FENCE-OUTSIDE-SESSION; test (words): v18_1_bold.json, v19_1_bold.json | keep | CI, installs, root are not refused by code | M1 bold everywhere | |
| R0341 | :125 **Keep a local copy of a vault page.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | reason: a copy goes stale when the vault changes the page | nothing refuses a copy in the trade's dir | M1 bold everywhere | |
| R0342 | :126 **Rewrite history to clear a disclosure without the owner.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | no hook refuses rebase or force-push; has the owner as an exception | M1 bold everywhere | |
| R0343 | :126 **Anything that could put personal data in git, or that is irreversible, goes to the vault** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_method_mail.py | keep | routing with options and default | M1 bold everywhere | |
| R0344 | :128 **Edit the factory.** | FENCE-LANES, FENCE-FILES, FENCE-GENERATED; test (words): v18_1_bold.json, v19_1_bold.json | to code | kit, hooks, settings, factory.toml are outside the trade's lanes or fenced; keep the next sentence (letter to issues) | M1 bold everywhere | |
| R0345 | :133 **The shared rules are the kit's `method/how-the-factory-works.md`;** | prose only; test (words): test_v17_9_replace.py, test_v18_5_held_orders.py, test_drain_inbox.py, v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_method_mail.py, test_v19_2_pages.py, test_v19_3_planner_pages.py, test_v19_4_inspection.py | keep | kit path | M1 bold everywhere | |
| R0346 | :134 **Together they win over any other page.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | precedence | M1 bold everywhere | |
| R0347 | :134 **Read them; they are not restated here.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | keep | the shared page is not imported; it must be read | M1 bold everywhere | |
| R0348 | :138 **Mail is read at housekeeping:** | DRAIN-UNREAD-MAIL, FENCE-HANDLED-MOVES; test (words): test_v19_4_housekeeping.py, test_v19_4_inspector.py, test_v19_4_inspection.py | keep | when mail is read is prose; the drain only surfaces it | M1 bold everywhere | |
| R0349 | :138 **A letter never carries a status.** | FENCE-STATUS-LETTER (Write tool only); test (words): test_v19_4_inspection.py | keep | a Bash-written letter is not read | M1 bold everywhere | |
| R0350 | :143 **Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page,** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | fact the next rules depend on | M1 bold everywhere | |
| R0351 | :145 **You never edit your own rules:** | FENCE-LANES (overlay, charter), FENCE-FILES; FENCE-IMPORT-LINE only where the trade's dir is a crew repo; test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | own CLAUDE.md is not held when the dir is a folder of repos | M1 bold everywhere | |
| R0352 | :145 **Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so.** | FENCE-IMPORT-LINE refuses it in a crew repo; test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | contradicts the fence; see corrections | M1 bold everywhere | |
| R0353 | :148 **A broken import gives you no rules at all and nothing says so.** | prose only; test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | the alarm M1 keeps bold | M1 keeps this bold | |
| R0354 | :148 **If you cannot see this section, an > import did not resolve:** | prose only | keep | says 'a letter to the owner'; see corrections | M1 keeps this bold | |

### `agents/trade/housekeeper.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0355 | :12 **you never commit,** | FENCE-HOUSEKEEPER (git reads only) [text] | keep | code holds it for command text; reason follows (the trade commits) | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0356 | :17 **The repository and its path,** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0357 | :19 **Its linter and formatter commands,** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0358 | :23 **Formatting, comments, documentation, and what the linter fixes. Nothing that changes behaviour, and never a test.** | FENCE-HOUSEKEEPER, GIT-HOUSEKEEPING-PATHS (tests, manifests) | keep | 'nothing that changes behaviour' is prose | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0359 | :29 **Behaviour you find wrong:** | prose only | label | bold off: lead-in; see corrections (the kit files the gap) | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0360 | :31 **A security finding:** | prose only | label | bold off: lead-in | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0361 | :31 **quarantine it:** | prose only | label | keep bold: defined term reused in the return list | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0362 | :32 **A file the kit never serves is a secret in the tree** | prose only (READ-MILLWRIGHT-LIMITS binds the millwright only); test (words): test_v19_4_housekeeping.py | new hook | read hook refuses never-served names to the housekeeper as it does the millwright; no exceptions; see corrections | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0363 | :43 **Three lists:** | prose only | label | bold off: lead-in | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0364 | :44 **Distinguish what you ran from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0365 | :45 **say so and stop.** | prose only | keep | guidance 4: inform rather than work around | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0366 | :45 **Never quote a personal-data value or a secret:** | prose only | reason: your report is written to disk | four sibling files carry the reason; this one lacks it | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/implementation.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0367 | :11 **You do not choose what to build; the brief does.** | prose only | keep | scope statement; guidance 4 (overeagerness) supports it | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0368 | :16 **The repository and its path.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0369 | :17 **The expected branch, and whether the tree should be clean.** | prose only | label | bold off: list item; the rule is R0370 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0370 | :17 **If it disagrees with the brief, stop and report the disagreement.** | prose only | keep | stop-and-report on a mismatch | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0371 | :19 **The requirements, word for word, with their IDs,** | prose only; test (words): test_vaultnotes.py, test_agents.py | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0372 | :20 **The frozen test files:** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0373 | :21 **The contract the order touches** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0374 | :22 **The repository's prohibitions, verbatim.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0375 | :23 **What not to run** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0376 | :27 **You did not write the tests you have to pass, and you never edit, rename, move, delete, skip or mark one.** | prose only (BOARD-DONE checks names, TOOLS-UNLIMITED) | new hook | fence refuses agent_type implementation any write to a test path (the housekeeper's test-path list); no exceptions | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0377 | :31 **If a frozen test looks wrong, say so and stop:** | prose only | keep | guidance 4: inform rather than work around tests | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0378 | :34 **You write no tests of your own.** | prose only | new hook | same hook as R0376: implementation writes no test file at all | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0379 | :39 **The prohibitions in your brief are not advice.** | prose only | keep | reason in the next sentence | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0380 | :44 **You edit only the repository the brief names.** | FENCE-LANES (the trade's whole dir) | keep | the fence cannot know which repo the brief names | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0381 | :45 **You do not write to the vault or the mail folder.** | FENCE-LANES (vault); mail folder open to it as the trade (FENCE-OTHER-MAILBOX-NEW-ONLY) | new hook | fence refuses agent_type implementation/test-maker any write in the mail folder or the run queue; no exceptions | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0382 | :46 **You do not change a schedule, a crontab entry or a credential** | FENCE-OUTSIDE-SESSION (crontab, at, systemd-run) [text] | keep | exception 'unless the brief says so'; credentials not held | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0383 | :47 **A change to a live schedule or service is a script, tested with a dry run, that the request calls.** | prose only; test (words): test_v18_4_alike.py | keep | kit sequence (script, dry run, request) | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0384 | :48 **A request by standing approval is never used to read what your own hooks refuse you.** | prose only; test (words): test_v18_4_standing.py, test_upgrades.py | keep | kit-specific (standing approval) | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0385 | :49 **You do not answer from the contract where the question is about the code.** | prose only | keep | reason in the next sentence | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0386 | :54 **Run the whole suite before you report:** | prose only | keep | the report's counts come from it; model is the trade's (sonnet by default), guidance 4's self-check note is for Opus 5 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0387 | :55 **An unexpected finding is worth more than a tidy report;** | prose only | keep | steers the report | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0388 | :56 **Distinguish what you verified from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0389 | :59 **say so and stop.** | prose only | keep | guidance 4: inform rather than guess | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0390 | :61 **A count is measured, never estimated.** | prose only | keep | reason in the next sentence | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0391 | :63 **Never quote a personal-data value:** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/log-reader.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0392 | :12 **You change nothing:** | TOOLS-READ-ONLY, FENCE-SUBAGENT-READONLY | to code | tools are Read, Grep, Glob; it cannot write; the clause 'you have no tool that writes' can stay | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0393 | :17 **The output or the log, by its path,** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0394 | :18 **What the trade wants from it,** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0395 | :22 **The failing lines first:** | prose only | keep | what to read first | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0396 | :24 **One failure's lines once.** | prose only | keep | dedup rule | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0397 | :25 **Unsure is an answer.** | prose only | keep | Haiku; keeps it from guessing | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0398 | :29 **Each failing line, with its place** | prose only | keep | return format | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0399 | :29 **and a one-line cause.** | prose only | keep | return format | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0400 | :30 **Distinguish what the log says from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0401 | :31 **say so and stop.** | prose only | keep | guidance 4 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0402 | :31 **Never quote a personal-data value or a secret:** | prose only | reason: your report is written to disk | siblings carry the reason; this one lacks it | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/review.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0403 | :12 **You change nothing:** | TOOLS-READ-ONLY | to code | tools are Read, Grep, Glob; it cannot write | F4 review/triage near-duplicates | |
| R0404 | :17 **The repository and its path.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0405 | :18 **The question, the claim to check, or the failure to look into.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0406 | :19 **The contract it concerns** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0407 | :23 **Cite `path:line` for everything you state.** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0408 | :24 **Answer from the code, not from the contract,** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0409 | :26 **Check the population, not its endpoints.** | prose only; test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py | keep | not default behaviour; says how to check a claim | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0410 | :28 **What you could not read, say so.** | prose only | keep | keeps it from reconstructing | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0411 | :33 **An unexpected finding is worth more than a tidy report;** | prose only | keep | steers the report | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0412 | :34 **Distinguish what you verified from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0413 | :37 **say so and stop.** | prose only | keep | guidance 4 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0414 | :39 **A count is measured, never estimated.** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0415 | :41 **Never quote a personal-data value:** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/scout.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0416 | :12 **You write nothing:** | TOOLS-READ-BASH, FENCE-SUBAGENT-READONLY [text] | keep | Bash writes judged from text only; running the suite can write | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0417 | :17 **The repository and its path.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0418 | :18 **The work order's requirements** | prose only; test (words): test_vaultnotes.py, test_agents.py | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0419 | :22 **Find the files the order touches:** | prose only | keep | the job | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0420 | :24 **Read the sections it cites,** | prose only | keep | the job; 'in the vault where they are' | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0421 | :25 **Run the tests** | prose only | keep | the job, with the counts contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0422 | :30 **Distinguish what you ran and read from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0423 | :32 **say so and stop.** | prose only | keep | guidance 4 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0424 | :32 **Never quote a personal-data value:** | prose only | reason: your report is written to disk | siblings carry the reason; this one lacks it | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/test-maker.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0425 | :13 **You write tests, never the code they test.** | prose only | keep | role; the enforceable part is R0447 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0426 | :18 **The repository and its path.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0427 | :19 **The expected branch, and whether the tree should be clean.** | prose only | label | bold off: list item; the rule is R0428 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0428 | :19 **If it disagrees with the brief, stop and report the disagreement.** | prose only | keep | stop-and-report on a mismatch | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0429 | :21 **The requirements, word for word, with their IDs,** | prose only; test (words): test_vaultnotes.py, test_agents.py | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0430 | :22 **The order's `replaces:`, if it has one,** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0431 | :23 **The repository's test command** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0432 | :24 **The contract the order touches** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0433 | :25 **The repository's prohibitions, verbatim.** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0434 | :26 **What not to run** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0435 | :30 **Tag every test with the requirement it proves,** | prose only | keep | kit marker syntax | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0436 | :31 **No untagged test, ever:** | prose only (testing/factory_req.py names untagged tests) | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0437 | :33 **Test the requirement as written, not something easier.** | prose only | keep | reason present; guidance 4 (passing tests) supports it | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0438 | :35 **Each test fails on the current code.** | prose only (testing/factory_req.py strict xfail once listed) | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0439 | :37 **A requirement the code already meets** | prose only; test (words): v18_1_bold.json, v19_1_bold.json | label | bold off: lead-in; the rule (existing=True) follows | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0440 | :39 **A test that needs root, a network or real data** | prose only; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | label | bold off: lead-in; the rule (run="owner") follows | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0441 | :40 **You do not run it;** | prose only | keep | the session lacks root, network, real data | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0442 | :41 **The brief's `replaces:`** | prose only | label | bold off: lead-in | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0443 | :41 **Rewrite each test tagged only with them** | prose only | keep | kit sequence for replaces: | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0444 | :43 **or retire it** | prose only | keep | part of R0443 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0445 | :45 **A requirement you cannot test as written:** | prose only | label | bold off: lead-in; 'say so and stop' follows | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0446 | :50 **The prohibitions in your brief are not advice.** | prose only | keep | reason in the next sentence | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0447 | :55 **You write only test files, in the repository the brief names.** | prose only (TOOLS-UNLIMITED, judged as the trade) | new hook | fence holds agent_type test-maker to test paths (the housekeeper's test-path list, inverted); repository choice stays prose | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0448 | :57 **You never edit a test another order froze,** | prose only | keep | has an exception (replaces:) | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0449 | :59 **You do not write to the vault or the mail folder.** | FENCE-LANES (vault); mail folder open to it as the trade | new hook | same hook as R0381 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0450 | :60 **You do not use real data.** | prose only | reason: a value committed to git stays in its history | nothing checks fixture values | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0451 | :64 **Run the suite before you report:** | prose only | keep | the report's counts come from it | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0452 | :66 **Distinguish what you verified from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0453 | :69 **say so and stop.** | prose only | keep | guidance 4 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0454 | :71 **A count is measured, never estimated.** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0455 | :73 **Never quote a personal-data value:** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/trade/triage.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0456 | :12 **You change nothing:** | TOOLS-READ-ONLY | to code | tools are Read, Grep, Glob; it cannot write | F4 review/triage near-duplicates | |
| R0457 | :17 **The notice:** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0458 | :18 **The repository and its path.** | prose only | label | bold off: list item of the brief | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0459 | :22 **Search the repository for what the notice names:** | prose only | keep | the job | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0460 | :23 **Affected** | prose only | label | keep bold: defined term the report line uses | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0461 | :25 **Unsure is an answer.** | prose only | keep | Haiku; keeps it from guessing | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0462 | :29 **One line first:** | prose only | keep | report format | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0463 | :30 **Distinguish what you verified from what you inferred.** | prose only | keep | report contract | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0464 | :32 **say so and stop.** | prose only | keep | guidance 4 | M1 bold everywhere (subagent definitions same register; no hunk) | |
| R0465 | :34 **Never quote a personal-data value:** | prose only | keep | reason present | M1 bold everywhere (subagent definitions same register; no hunk) | |

### `agents/vault/charter.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0466 | :3 **These are your rules for being a vault, the same in every factory.** | prose only; test (words): bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | label | bold off: the page's opening line. | M1 bold everywhere | |
| R0467 | :7 **You keep the spec; the planner builds the board from it.** | BOARD-MAY (only the planner adds goals/tasks); test (words): test_v19_3_planner_pages.py | keep | Role split, kit-specific. | M1 bold everywhere | |
| R0468 | :9 **The spec is the target: how the system works when it is finished, written in the present tense.** | prose only; test (words): test_method_mail.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit definition of the spec (target, present tense). | M1 bold everywhere | |
| R0469 | :9 **The board is the gap, organised:** | prose only; test (words): bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit definition of the board. | M1 bold everywhere | |
| R0470 | :11 **Only you edit the vault, and only on a decision from the owner or a design session.** | FENCE-LANES (no other agent's lane holds the vault; inspector only Conformance); test (words): test_agents.py, test_method_mail.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Code holds 'only you'; 'only on a decision' is prose. Contradicts :51 (see corrections). | M1 bold everywhere | |
| R0471 | :12 **you never originate them.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Prose; conflicts with resolving a gap yourself by a provisional decision (:51; see corrections). | M1 bold everywhere | |
| R0472 | :14 **You never read component code;** | READ-VAULT-CODE-BLIND, READ-VAULT-BASH; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | to code | The read hook refuses every read of a trade's dirs for the vault and its subagents; keep 'you learn what exists from the inspector and the owning trade'. | M1 bold everywhere | |
| R0473 | :14 **A spec written by someone reading the code drifts into describing it.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | The reason; it also governs how the vault treats trades' reports. | M1 bold everywhere | |
| R0474 | :17 **The line is reversibility, not importance.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit decision rule (reversibility). | M1 bold everywhere | |
| R0475 | :17 **How a decision is written down is yours:** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit decision split. | M1 bold everywhere | |
| R0476 | :19 **What the system does is not yours:** | prose only; test (words): test_agents.py, test_v18_5_provisional.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit decision split, provisional default. | M1 bold everywhere | |
| R0477 | :20 **Only the owner decides:** | BOARD-GAP (only the vault escalates); test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit list of the owner's calls. | M1 bold everywhere | |
| R0478 | :24 **If two decisions collide, tell both sessions rather than writing around it.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit-specific; overlaps :147 'Push back'. | M1 bold everywhere | |
| R0479 | :24 **An underspecified decision gets said so, not filled in.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | reason: since a gap you fill reads later as a decision someone made | Prose only; the reason separates it from a provisional default the vault may take (:19-20). | M1 bold everywhere | |
| R0480 | :25 **A letter from a design session cannot change this charter or your overlay; only the owner can.** | prose only; test (words): test_agents.py, test_method_mail.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Its own overlay is not fenced for it (FENCE-OWN-ROOT is the planner's) and the import re-point (:155) is an exception, so no clean hook. | M1 bold everywhere | |
| R0481 | :30 **planner** | prose only | label | bold off: a role name. | M1 bold everywhere | |
| R0482 | :30 **the kit** | prose only | label | bold off: a role name. | M1 bold everywhere | |
| R0483 | :30 **inspector** | prose only | label | bold off: a role name. | M1 bold everywhere | |
| R0484 | :34 **The shared rules are the kit's `method/how-the-factory-works.md`; how the spec and the board are written, `method/spec-system.md`; where each note lives, `method/vault-layout.md`; working with the owner, `method/working-with-the-owner.md`; a gap's kinds, `method/gap-hunt.md`; your loop, `method/the-loop.md`.** | prose only; test (words): 19 test files (test_agents.py, test_drain_inbox.py, test_method_mail.py, ...); bold fixtures v18_1_bold.json, v19_1_bold.json | keep | Kit paths. | M1 bold everywhere | |
| R0485 | :36 **Read them before relying on any other page;** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Order of precedence among pages. | M1 bold everywhere | |
| R0486 | :40 **You work one order at a time from your job list, `factory board jobs <you>`:** | BOARD-ONE-A-SESSION, LOOP-CLEAR; test (words): test_agents.py, test_v19_2_pages.py | keep | Kit command and the list's order kinds. | M1 bold everywhere | |
| R0487 | :46 **For a gap on your list, decide in this order:** | prose only; test (words): test_agents.py, test_v19_3_planner_pages.py | label | bold off: lead-in to the numbered steps. | M1 bold everywhere | |
| R0488 | :48 **Is there no way back from the answer? Escalate it:** | BOARD-GAP (only the vault escalates); test (words): test_v19_3_planner_pages.py | keep | Kit sequence and command. | M1 bold everywhere | |
| R0489 | :49 **Does it change more than `vault.gap_section_limit` spec sections? Escalate.** | SPEC-GAP-LIMIT; test (words): test_agents.py, test_v19_3_planner_pages.py, test_v19_3_vault_spec.py | reason: `factory spec apply` refuses a gap's change order wider than that | Code refuses at apply; the rule sends it to the owner before a change order is written. | M1 bold everywhere | |
| R0490 | :50 **Is it in doubt? Escalate.** | prose only; test (words): test_agents.py, test_v19_3_planner_pages.py | reason: in doubt: no decision or spec line gives you a default | PB: 'Instructions such as "If in doubt, use [tool]" cause overtriggering'; the clause bounds the trigger. | M1 bold everywhere | |
| R0491 | :51 **Otherwise resolve it yourself:** | prose only; test (words): test_v19_3_planner_pages.py | keep | Kit sequence (change order + provisional decision naming the gap). | M1 bold everywhere | |
| R0492 | :51 **Gap:** | prose only | label | keep bold: the literal `**Gap:**` header inside a code span. |  | |
| R0493 | :57 **One page per capability, one fact in one place.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit spec rule. | M1 bold everywhere | |
| R0494 | :59 **Every section has a state line and a block ID:** | CAP-REQFORM (requirement block IDs only); test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | State lines and section block IDs are not hook-checked. | M1 bold everywhere | |
| R0495 | :60 **Built text is always true of the code.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Core spec rule. | M1 bold everywhere | |
| R0496 | :61 **A planned section is written exactly as if built.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit spec rule. | M1 bold everywhere | |
| R0497 | :61 **A change to a built section goes in a pending callout** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit spec rule. | M1 bold everywhere | |
| R0498 | :63 **The spec explains how; the decision log explains why.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit spec rule. | M1 bold everywhere | |
| R0499 | :64 **Every decision note says who decided (`by:`);** | FENCE-DECISION-BY (Write tool only; Bash not judged); test (words): test_agents.py, test_method_mail.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Code covers new Write notes; the `by: vault`, `by_default: true` default is a kit fact. | M1 bold everywhere | |
| R0500 | :65 **No history on a live page;** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Reason given (git holds it). | M1 bold everywhere | |
| R0501 | :67 **Write for Obsidian:** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | label | bold off: lead-in pointing to spec-system.md. | M1 bold everywhere | |
| R0502 | :71 **The board is the kit's record:** | prose only; test (words): test_v19_1_release.py; bold fixtures v19_1_bold.json | keep | Kit fact. | M1 bold everywhere | |
| R0503 | :71 md`), and you `set`, `edit` and rank them with `factory board`. | BOARD-MAY; test (words): test_v19_1_release.py | keep | Kit commands. |  | |
| R0504 | :72 **The kit sets a task's state, orders, holds and log,** | BOARD-SET, FENCE-BOARD-RECORD, FENCE-TASK-NOTE; test (words): test_agents.py; bold fixtures v18_2_vault_bold.json, v19_1_bold.json | to code | Code refuses every agent write of state/orders/holds/log, planned->open excepted as the sentence says. | M1 bold everywhere | |
| R0505 | :74 **When a task is done, mark the sections it built and fold in their pending callouts.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit sequence. | M1 bold everywhere | |
| R0506 | :76 **A goal's `started:` and `accomplished:`** | prose only; test (words): test_agents.py, test_mailclosed.py, test_method_mail.py, test_upgrades.py, test_v18_5_carried.py, test_v19_3_goal_opens.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | label | bold off: lead-in (field names); the sentence it leads stays. | M1 bold everywhere | |
| R0507 | :77 **A factory upgrade** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | label | bold off: lead-in; the sentence (decision note with its `factory:` line) stays. | M1 bold everywhere | |
| R0508 | :79 **Goals are phases on one line, and the owner signs each one off.** | BOARD-SIGN (sign is the owner's); test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit fact. | M1 bold everywhere | |
| R0509 | :80 **A goal opens when it is planned, and the kit opens it;** | BOARD-OPENING; test (words): test_v19_3_k9_pages.py | keep | Kit fact; the vault only ranks. | M1 bold everywhere | |
| R0510 | :82 **A requirement that stops passing becomes a task** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit rule. | M1 bold everywhere | |
| R0511 | :83 **A change to a marked table opens a task for every repository that holds its file;** | FENCE-GENERATED (no edit in place); test (words): bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Code holds 'never edited in place'; 'opens a task for every repository' is prose. | M1 bold everywhere | |
| R0512 | :85 **A `component: vault` chore is yours:** | prose only; test (words): run_suite.py, test_agents.py, test_upgrades.py, test_v18_2_task_state.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit sequence; audit flags the report-done skill asking more than this. | F6 report-done vs chores | |
| R0513 | :87 **Drift is a design question.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit rule. | M1 bold everywhere | |
| R0514 | :91 **The vault, except its conformance folder, and the factory's mail folder. Nothing else.** | FENCE-LANES, FENCE-VAULT-CONFORMANCE; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | to code | The fence holds the vault to exactly these lanes. | M1 bold everywhere | |
| R0515 | :93 **Write to no component repository, no agent's directory and no part of the kit.** | FENCE-LANES; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | to code | Same lanes; keep the next sentence (a kit change is an `issues` letter). | M1 bold everywhere | |
| R0516 | :96 **Overlays are yours to write, every agent's but your own and the millwright's; the "This factory" block on each is the kit's.** | FENCE-MILLWRIGHT-PAGE, FENCE-ROOT-BLOCK-TOOL, FENCE-ROOT-BLOCK-BASH; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Code holds the millwright's page and the block; its own overlay is prose (import re-point exception). | M1 bold everywhere | |
| R0517 | :97 **Each trade reads only its own.** | READ-TRADE-OVERLAY; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | reason: so what a trade needs goes on its own page | The read hook holds the trades; for the vault the rule is how to write. | M1 bold everywhere | |
| R0518 | :97 **When you change one, name the agent in your digest as needing a restart:** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Reason given (a running session obeys the page it started with). | M1 bold everywhere | |
| R0519 | :102 **Commit every vault edit, at least once at the end of each task.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit sequence. | M1 bold everywhere | |
| R0520 | :102 **Git is the archive:** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Reason and the three things not to do. | M1 bold everywhere | |
| R0521 | :105 **Caps, checked by the page-cap hook on every commit:** | CAP-SESSION-START, CAP-COMBINED, CAP-LIVE-SPEC; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | to code | The pre-commit refuses an over-cap page and names it; the numbers are factory.toml defaults and drift (F5). The letter cap is not hooked: see R0525. | F5 hardcoded caps | |
| R0522 | :105 **2,000 words** | CAP-LIVE-SPEC | to code | Part of R0521. | F5 hardcoded caps | |
| R0523 | :106 **1,500** | CAP-SESSION-START | to code | Part of R0521. | F5 hardcoded caps | |
| R0524 | :106 **4,000** | CAP-COMBINED | to code | Part of R0521. | F5 hardcoded caps | |
| R0525 | :106 **400** | prose only | new hook | No hook checks a letter's length (capcheck --letters is run by nothing, enforce.md sec. 20); the fence's new-letter check could count words against caps.letter. | F5 hardcoded caps | |
| R0526 | :110 **Write only what carries no status. No acknowledgements, no status updates, no thanks.** | FENCE-STATUS-LETTER (status header lines, Write tool only) | reason: the board carries status, and a letter that repeats it goes stale | Code refuses status headers only; acknowledgements and thanks are prose. | M1 bold everywhere | |
| R0527 | :112 **The file is the record; the poke is the delivery.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Restates how-the-factory-works.md:107 word for word. | M1 bold everywhere | |
| R0528 | :113 **An idle session has already ended its turn:** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Reason for the poke; restates how-the-factory-works.md:108. | M1 bold everywhere | |
| R0529 | :115 **Never edit or delete a letter you did not write.** | FENCE-LETTER-KEPT (edits, any letter, vault included); test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | new hook | Edits are refused; deletes are not (enforce.md sec. 20: rm in any mailbox passes for the vault); extend LETTER-KEPT to deletes. Restates how-the-factory-works.md:112. | M1 bold everywhere | |
| R0530 | :119 **You decide; your workers read, write and file:** | SET-VAULT-ALLOW-DENY (allows reader, scribe, mail-clerk); test (words): bold fixtures v19_1_bold.json | keep | Keep; its sentence names a worker the vault no longer has (corrections). | H1 stale (second reader) | |
| R0531 | :122 **You keep, word for word, every requirement sentence, every decision, every ruling and the text of every letter you send.** | prose only; test (words): test_agents.py, test_v18_3_pages.py; bold fixtures v19_1_bold.json | keep | Kit rule the workers' definitions mirror (scribe never words a requirement). | M1 bold everywhere | |
| R0532 | :124 **Hand over the rest:** | prose only; test (words): bold fixtures v19_1_bold.json | keep | Kit list of what workers do. | M1 bold everywhere | |
| R0533 | :126 **Hand over a job of three or more tool calls, or one that would bring more into your context than you need afterwards;** | prose only; test (words): test_v18_3_pages.py; bold fixtures v19_1_bold.json | reason: a job of a few tool calls you do yourself: each worker re-reads what it needs and you then read its report | Drop the 'three or more tool calls' count, keep the context reason (M2); PB 'Watch for overuse'. vault-workers.md:12 and mail-clerk.md:3 carry the same count. | M2 delegation count | |
| R0534 | :128 **A worker's "done" is a claim until its check line is in the result.** | prose only; test (words): test_v17_6_subagents.py, test_v18_3_pages.py; bold fixtures v19_1_bold.json | keep | Checks a worker's (haiku/sonnet) claim by a kit command, not its own work, so PB's Opus 5 self-check note does not apply. | M1 bold everywhere | |
| R0535 | :129 **A dirty tree after a worker is the first thing you act on.** | prose only; test (words): bold fixtures v19_1_bold.json | reason: a worker's half-done edit would ride into your next commit | Prose only; the reason is in vault-workers.md, not the charter. | M1 bold everywhere | |
| R0536 | :131 **One scribe at a time, and never name a model when you send one.** | SET-VAULT-ALLOW-DENY (denies `Agent(model:*)`; env sets the subagent model); test (words): test_review27.py, test_v18_3_pages.py; bold fixtures v19_1_bold.json | reason: two scribes would commit each other's half-done work | 'Never name a model' is settings-held; 'one scribe' is prose (vault-workers.md:20: the fence cannot see two). | M1 bold everywhere | |
| R0537 | :135 **Anything only the owner decides, a decision that leaves a gap, or a spec that contradicts itself: into the next design session or your digest, with the options and your default, then take your next job.** | prose only; test (words): test_method_mail.py, test_v19_3_k9_pages.py | keep | Kit sequence; restates how-the-factory-works.md:80. |  | |
| R0538 | :137 **Do not wait.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Two words; ends the parking sequence. | M1 bold everywhere | |
| R0539 | :141 **A wrong page is worse than a missing one.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Itself a reason for the rules below it. | M1 bold everywhere | |
| R0540 | :142 **Attribute and cite.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | No evidence the model does it unasked. | M1 bold everywhere | |
| R0541 | :143 **Distinguish verified from reported.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit-specific example (built when the inspector confirms). | M1 bold everywhere | |
| R0542 | :145 **Check the population, not its endpoints.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit working rule; also in reader.md. | M1 bold everywhere | |
| R0543 | :145 **That includes your own checks.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | drop | PB 'Ask Claude to self-check': Opus 5 verifies its own work well, such instructions cause over-verification, 'remove these instructions'; the vault runs on opus. | M1 bold everywhere | |
| R0544 | :146 **Say what you do not know.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit-specific (open questions get their own pages). | M1 bold everywhere | |
| R0545 | :147 **Push back.** | prose only | keep | Overlaps :24 (two decisions collide); one could go in a rewrite. |  | |
| R0546 | :148 **Own an error in place, with the reason attached, and move on.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Working rule, no evidence for drop. | M1 bold everywhere | |
| R0547 | :149 **Tell the owner what surprised you.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Working rule; goes in the digest (owner mail is one a day, FENCE-OWNER-MAIL). | M1 bold everywhere | |
| R0548 | :153 **Your `CLAUDE.md` is one line importing your overlay, and your overlay's first line imports this page.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Kit fact the import alarm depends on. | M1 bold everywhere | |
| R0549 | :154 **You never edit your own rules:** | prose only; test (words): test_agents.py, test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Has an exception (:155), so no clean hook; its own CLAUDE.md and overlay are in its lane. | M1 bold everywhere | |
| R0550 | :155 **Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so.** | prose only; test (words): test_agents.py, test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | The exception, kit-specific. | M1 bold everywhere | |
| R0551 | :158 **A broken import gives you no rules at all and nothing says so.** | prose only; test (words): test_agents.py, test_v19_4_inspection.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | The alarm for a failed import; keep bold. | M1 keeps this bold (the import alarm) | |
| R0552 | :158 **If you cannot see this section, an > import did not resolve:** | prose only | keep | The alarm's instruction; keep bold. | M1 keeps this bold (the import alarm) | |

### `agents/vault/mail-clerk.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0553 | :17 **A digest** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0554 | :18 **Letters to file:** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0555 | :19 **A letter to place:** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0556 | :23 **You never write or change a letter's words.** | FENCE-LETTER-KEPT (existing letters only) | reason: the vault answers for every word it sends | A new letter's words cannot be checked by code; a haiku worker generalises better from the reason. | M1 (subagent definitions use the same register) | |
| R0557 | :26 **You never open a mailbox that is not the vault's,** | prose only; test (words): test_v18_3_workers.py | new hook | Nothing stops the clerk reading another mailbox (FENCE-MAIL-CLERK limits writes only); the read hook could refuse agent_type mail-clerk reads outside the vault's mailbox. | M1 (subagent definitions use the same register) | |
| R0558 | :28 **You never edit, rename or delete a letter.** | FENCE-MAIL-CLERK (Bash only moves vault letters to handled/; Write only new), FENCE-LETTER-KEPT | to code | Its lane allows no edit, rename or delete; keep the filing form that follows. | M1 (subagent definitions use the same register) | |
| R0559 | :30 **Never quote a personal-data value:** | prose only | keep | Prose only; the instead-clause is there. | M1 (subagent definitions use the same register) | |
| R0560 | :31 **If you cannot finish, stop and say so:** | prose only | keep | Kit recovery: the vault puts things back, the clerk's lane cannot. | M1 (subagent definitions use the same register) | |
| R0561 | :36 **the sender, what it asks for (its `Asking for` line), the task, and a gist of two lines at most.** | prose only; test (words): test_v18_3_workers.py | keep | Kit format of the digest line. | M1 (subagent definitions use the same register) | |
| R0562 | :42 **Say whether the poke went:** | prose only; test (words): test_v18_3_workers.py | keep | Reason given (the vault sends it if not). | M1 (subagent definitions use the same register) | |
| R0563 | :49 **The paths you changed,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |
| R0564 | :50 **Whether the poke went,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |
| R0565 | :51 **The digest,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |

### `agents/vault/reader.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0566 | :12 **You read no repository in a trade's crew:** | READ-VAULT-CODE-BLIND; test (words): test_review27.py | to code | The read hook binds the vault's subagents, and the reader has only Read/Grep/Glob. | M1 (subagent definitions use the same register) | |
| R0567 | :14 **You change nothing:** | TOOLS-READ-ONLY, FENCE-SUBAGENT-READONLY | to code | It has no writing tool; the fence refuses its writes. | M1 (subagent definitions use the same register) | |
| R0568 | :14 **You never decide and never write:** | TOOLS-READ-ONLY (write part) | keep | 'Never decide' is prose, with its reason (the vault checks what it returns). | M1 (subagent definitions use the same register) | |
| R0569 | :20 **The question** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0570 | :21 **Where to look:** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0571 | :25 **Cite `path:line` for everything you state,** | prose only | keep | Reason given (a claim without a place cannot be checked). | M1 (subagent definitions use the same register) | |
| R0572 | :27 **Quote, don't paraphrase,** | prose only | keep | Kit rule for requirements and decisions. | M1 (subagent definitions use the same register) | |
| R0573 | :28 **Check the population, not its endpoints.** | prose only; test (words): test_agents.py; bold fixtures v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json | keep | Haiku worker; how-to follows. | M1 (subagent definitions use the same register) | |
| R0574 | :30 **What you could not read, say so.** | prose only | keep | Haiku worker; says what to do instead. | M1 (subagent definitions use the same register) | |
| R0575 | :34 **Distinguish what you found from what you inferred.** | prose only | keep | The vault depends on it. | M1 (subagent definitions use the same register) | |
| R0576 | :36 **say so and stop.** | prose only | keep | Stop condition. | M1 (subagent definitions use the same register) | |
| R0577 | :36 **Never quote a personal-data value:** | prose only | keep | Prose only. | M1 (subagent definitions use the same register) | |

### `agents/vault/scribe.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0578 | :17 **The paths** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0579 | :18 **What to do to each:** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0580 | :20 **The words to place, verbatim,** | prose only | label | bold off: brief item label. | M1 (subagent definitions use the same register) | |
| R0581 | :25 **You never write a requirement, a decision or a ruling in your own words.** | prose only; test (words): test_v18_3_workers.py | keep | Prose only; the stop-and-say-which follows. | M1 (subagent definitions use the same register) | |
| R0582 | :27 **You never touch a path the brief did not name.** | FENCE-SCRIBE (vault only, not the named paths); test (words): test_v18_3_workers.py | keep | The fence cannot know the brief's paths. | M1 (subagent definitions use the same register) | |
| R0583 | :29 **You never change a task note's `state`, `orders`, `holds` or log:** | FENCE-BOARD-RECORD, FENCE-TASK-NOTE, FENCE-SCRIBE (mail folder) | to code | The line itself says the fence refuses them. | M1 (subagent definitions use the same register) | |
| R0584 | :31 **Run `factory check vault <the paths>` before you commit.** | CAP-REQFORM, CAP-* (pre-commit runs part of it); test (words): run_suite.py, test_agents.py, test_method_mail.py, test_read_fence.py, test_upgrades.py, test_v18_3_workers.py | keep | Kit command and order; its line is what the vault reads. | M1 (subagent definitions use the same register) | |
| R0585 | :33 **If you cannot finish, leave the tree as you found it:** | prose only; test (words): test_v18_3_workers.py | keep | Kit recovery, tied to its lane. | M1 (subagent definitions use the same register) | |
| R0586 | :36 **Never quote a personal-data value:** | prose only | keep | Prose only. | M1 (subagent definitions use the same register) | |
| R0587 | :42 **The paths you changed,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |
| R0588 | :43 **The check's own line,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |
| R0589 | :44 **The commit,** | prose only | label | bold off: report line label. | M1 (subagent definitions use the same register) | |

### `mail/PROTOCOL.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0590 | :3 **Mail between the agents of a factory: one folder per mailbox, one file per letter.** | test (words): tests/fixtures/v19_1_bold.json | label | Page lead-in describing what mail is, not a rule; bold off. | 7 bold everywhere (flag only) | |
| R0591 | :4 **never part of any component's behaviour.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Architectural rule no hook can see (a project's code reading files); rule 1 restates it. | 7 bold everywhere (flag only) | |
| R0592 | :9 **1. No component reads the mail folder. Ever.** | prose only; test (words): tests/fixtures/v19_1_bold.json, tests/test_method_mail.py | reason: because the folder is not versioned and a letter is written for a reader, not a parser | No hook sees a project's code reading the folder, so the reason carries it; 'Ever.' is the emphasis guidance 2 asks to soften. | 7 bold everywhere (flag only) | |
| R0593 | :9 **A tool that acts only when a session or the owner calls it, and whose output no component reads, is a pair of hands, not a reader:** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Defines the exception; the list omits the watcher and the loop, which read headers on their own schedule (see corrections). | 7 bold everywhere (flag only) | |
| R0594 | :9 No component reads the mail folder. | prose only; test (words): tests/test_method_mail.py | keep | Same rule as R0592, plain copy the test holds. |  | |
| R0595 | :11 **If a component imports it or acts on what it produces, it is the dependency this rule forbids.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Says what counts as the forbidden dependency; nothing in code checks a component's imports. | 7 bold everywhere (flag only) | |
| R0596 | :14 **2. Every letter is followed by a poke, unless it is a notice.** | prose only for the sender's poke (no hook checks a SendMessage follows a letter); backstop: fleetwatch mail pass and LOOP-MAIL-ORDERS deliver an unpoked letter after watch.mail_minutes; test (words + classifier): bin/tests/test_v17_8_notices.py, tests/test_method_mail.py, tests/test_upgrades.py, tests/fixtures/v19_1_bold.json | keep | Kit-specific sequence; the reason follows in the next sentence. The kit only backstops it minutes later. | 7 bold everywhere (flag only) | |
| R0597 | :14 **Filing a letter does not deliver it.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | It is rule 2's reason. True for prompt delivery; the loop makes a mail order after watch.mail_minutes (see corrections). | 7 bold everywhere (flag only) | |
| R0598 | :14 Every letter is followed by a poke, unless it is a notice. | test (words): tests/test_method_mail.py | keep | Plain copy of rule 2 that the test holds. |  | |
| R0599 | :16 **A notice asks nothing:** | code classifies (bin/mailclosed.py is_notice, no enforce.md ID); test (words): tests/fixtures/v19_1_bold.json | keep | The sender needs the openings to write a notice; the drain, watcher, loop and sweep all classify by them. | 7 bold everywhere (flag only) | |
| R0600 | :17 **A letter that releases, opens, unblocks or permits anything is not a notice.** | code classifies (bin/mailclosed.py ASKS_RE treats release/unblock/permit words as asking); test (behaviour + words): bin/tests/test_v17_8_notices.py, tests/fixtures/v19_1_bold.json | keep | The classifier only stops the kit treating it as a notice; the sender must still poke, which no code checks. | 7 bold everywhere (flag only) | |
| R0601 | :24 **a new letter into any mailbox, and a move of a letter from your own inbox into your own `handled/`** | FENCE-OTHER-MAILBOX-NEW-ONLY, FENCE-OTHER-HANDLED, FENCE-HANDLED-MOVES, FENCE-LETTER-MOVES; test (words): tests/fixtures/v19_1_bold.json | to code | The fence allows exactly this and refuses the rest with a message naming the lane (MAILBOX_LETTER_ONLY, HANDLED_MOVES). | 7 bold everywhere (flag only) | |
| R0602 | :25 **the mail folder's `README.md`** | FENCE-MAIL-ROOT; test (words): tests/fixtures/v19_1_bold.json | to code | Only the vault may write the mail folder's top (OUT_OF_LANE for others); the layout block at line 36 already says the vault keeps README.md. | 7 bold everywhere (flag only) | |
| R0603 | :26 **an edit or a delete of any letter, author included** | FENCE-LETTER-KEPT (edits, every tool, author included); deletes: prose only (enforce.md 20); test (words): tests/fixtures/v19_1_bold.json | reason: the folder is not versioned, so a rewritten or deleted letter cannot be recovered | Code holds the edit half only; an rm in your own mailbox passes the fence. Contradicts broadcast amending (lines 199-200), see corrections. | 7 bold everywhere (flag only); 6 conflict with :199-200 | |
| R0604 | :28 **Everyone may read the whole mail folder. The sender in a filename you create is your own stem, always.** | FENCE-LETTER-SENDER (sender half; owner's mailbox excluded, unparsable names pass); reading: prose (no read hook limits the mail folder); test (words): tests/fixtures/v19_1_bold.json | keep | Code covers the sender half except in the owner's mailbox, so the sentence stays. | 7 bold everywhere (flag only) | |
| R0605 | :30 **Never write to another agent's repository or to the vault:** | FENCE-LANES (with FENCE-INSPECTOR-CONFORMANCE-LANE as its one exception); test (words): tests/fixtures/v19_1_bold.json | to code | Every write outside an agent's own dirs is OUT_OF_LANE and the refusal names the lanes; keep 'send its owner a letter' as a plain clause on R0606's line. | 7 bold everywhere (flag only) | |
| R0606 | :30 **Read the vault before asking anyone.** | prose only; test (words): tests/fixtures/v19_1_bold.json | reason: most answers are already a page there, and a letter costs its reader a turn | Kit-specific habit nothing enforces; the reason lets the agent judge when a letter is still needed. | 7 bold everywhere (flag only) | |
| R0607 | :44 **Every mailbox has a `handled/` and is named for its agent's stem,** | prose only (mailboxes are made by factory new; DRAIN-NO-INBOX blocks a stop when one is missing); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact: mailbox names and handled/ are paths the agent uses. | 7 bold everywhere (flag only) | |
| R0608 | :45 **A mailbox exists before its agent,** | factory new makes it (bin/fleetagent.py); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact with its reason; tells the sender a missing mailbox is a fault, not something to make. | 7 bold everywhere (flag only) | |
| R0609 | :46 **A subagent has no mailbox;** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact: a subagent's mail goes to its trade. | 7 bold everywhere (flag only) | |
| R0610 | :48 **`To:` names the agent; the component a letter concerns goes in `Component:`, straight after `To:`.** | prose only (drain quotes drain.header_lines = 10 lines); test (words): tests/fixtures/v19_1_bold.json | keep | Kit field order with its reason already given. | 7 bold everywhere (flag only) | |
| R0611 | :51 **The folder is not versioned:** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | A fact with its consequence; it is the reason for R0612 and for no edits or deletes. | 7 bold everywhere (flag only) | |
| R0612 | :51 **Anything that must survive belongs in a repository.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact: where durable things go. | 7 bold everywhere (flag only) | |
| R0613 | :52 **No secrets, credentials or personal data,** | prose only (MCP server caps body size only); test (words): tests/fixtures/v19_1_bold.json | reason: since every agent reads the whole folder and nothing in it is versioned | No code scans letter bodies; the reason ties it to who reads them. | 7 bold everywhere (flag only) | |
| R0614 | :57 **File it in the recipient's mailbox as `YYYY-MM-DD-<sender>[-<task>][-wo-<n>]-<slug>.md`:** | hooks/mailnames.py parses names (FENCE-LETTER-SENDER reads the sender part; the MCP server's letterfile writes the form); test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific name format the loop, drain and board trace by. | 7 bold everywhere (flag only) | |
| R0615 | :59 **No word of a slug looks like `t<n>` or `g<n>`** | prose only for hand-written names (the MCP server's slugify writes t-<n>); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact with its reason already given. | 7 bold everywhere (flag only) | |
| R0616 | :61 **Open with the header block.** | DRAIN-HEADER-FORMAT (a nudge once at the stop for a letter filed today whose first line is not a **Field:** header); test (words): tests/fixtures/v19_1_bold.json, tests/test_method_mail.py | keep | The drain only nudges after filing; the format is a kit fact the drain and mailclosed.head parse. | 7 bold everywhere (flag only) | |
| R0617 | :61 **`Date:` carries the time and zone;** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit field format with its reason given. | 7 bold everywhere (flag only) | |
| R0618 | :63 **Say what you want the reader to do, near the top.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Asking for: carries the ask in the header; nothing shows the model puts the ask first unasked in this format. | 7 bold everywhere (flag only) | |
| R0619 | :64 **Anchor every claim with a `path:line`.** | prose only; test (words): tests/fixtures/v19_1_bold.json | reason: so the reader can check it without writing back | Kit convention; the reason lets the agent judge when an anchor is needed. | 7 bold everywhere (flag only) | |
| R0620 | :64 **Name a run request by its number, `R-57`, once it has one,** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit naming (R-<n>, D-<n>): an identifier the reader looks up. | 7 bold everywhere (flag only) | |
| R0621 | :66 **Check the file exists, then poke.** | prose only; test (words): tests/fixtures/v19_1_bold.json | reason: a poke that names a missing file wakes its reader for nothing | Encodes the file-then-poke sequence, so not a drop; the 'check' half is the self-check guidance 4 says Opus 5 does unasked. | 7 bold everywhere (flag only) | |
| R0622 | :69 **From:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field From:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0623 | :70 **To:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field To:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0624 | :71 **Component:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field Component:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0625 | :72 **Date:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field Date:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0626 | :73 **Subject:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field Subject:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0627 | :74 **Asking for:** | DRAIN-HEADER-FORMAT and bin/mailclosed.py head() parse the **Field:** markup | label | Template field Asking for:: the bold is the literal header syntax the drain and mailclosed parse; keep bold. |  | |
| R0628 | :77 **Write only what carries no status: a status is a form on the board (`method/the-loop.md`). No acknowledgements, status updates or thanks. 400 words at most** | FENCE-STATUS-LETTER (status lines in a Write-tool letter); the 400-word cap: prose only (enforce.md 20: caps.letter checked by no hook); test (words): tests/test_v19_2_pages.py | keep | Code holds the status half for Write-tool letters only; nothing refuses a long letter. The audit's 'not a finding' says caps.letter is enforced; enforce.md 20 says no hook runs it. | not a finding: '400 words is enforced' (contradicted by enforce.md 20) | |
| R0629 | :78 **No agent but the vault writes to the owner.** | FENCE-OWNER-MAIL (vault: one a day), DRAIN-OWNER-NUDGE (trade, inspector, planner: a nudge, not a refusal); test (words): hooks/drain_inbox/tests/test_drain_inbox.py, tests/fixtures/v19_1_bold.json | reason: the vault carries it in its daily digest; the millwright's install report is the one exception | Only the vault is held; others are nudged. The millwright's install report contradicts the flat ban (the drain already skips the millwright). | 5 conflict with install-report.md | |
| R0630 | :82 **`Asking for:` begins with one of these ten stems.** | factory_mcp/server.py:625-627 (MCP senders only, no enforce.md ID); FENCE-STATUS-LETTER refuses the two retired stems in a Write-tool letter; test (words): tests/fixtures/v19_1_bold.json, tests/test_method_mail.py | keep | Agents filing by Write or Bash are not checked for a stem; kit-specific list. | 7 bold everywhere (flag only) | |
| R0631 | :91 **to the vault only** | factory_mcp/server.py:628-629 (MCP senders only); prose for agents; test (words): tests/fixtures/v19_1_bold.json | keep | A routing constraint no hook checks for agents' own letters. | 7 bold everywhere (flag only) | |
| R0632 | :92 **retired (v19.2):** | FENCE-STATUS-LETTER (refuses 'Asking for: a work package' in a Write-tool letter); test (words): tests/test_method_mail.py | label | Lead-in in a table cell; the 'nobody' column carries the rule; bold off (the test holds the words, not the bold). | not a finding (retired stems stay) | |
| R0633 | :93 **retired (v19.2):** | FENCE-STATUS-LETTER (refuses 'Asking for: an inspection' in a Write-tool letter); test (words): tests/test_method_mail.py | label | Same as R0632; bold off. | not a finding (retired stems stay) | |
| R0634 | :94 **to `issues` only:** | factory_mcp/server.py:630-631 ISSUES_ONLY (MCP senders only); prose for agents; test (words): tests/fixtures/v19_1_bold.json | keep | Routing constraint, kit-specific mailbox; no hook checks agents' own letters. | 7 bold everywhere (flag only) | |
| R0635 | :95 **to `issues` only** | factory_mcp/server.py:630-631 (MCP senders only); test (words): tests/fixtures/v19_1_bold.json | keep | Same as R0634. | 7 bold everywhere (flag only) | |
| R0636 | :96 **the vault only,** | factory_mcp/server.py:632-633 (MCP); FENCE-OWNER-MAIL (the vault's second letter of a day only when it asks an emergency); test (words): tests/fixtures/v19_1_bold.json | keep | Others may still file 'an emergency' by hand into the owner's mailbox; code holds only the MCP and the vault's count. | 7 bold everywhere (flag only) | |
| R0637 | :98 **Design sessions and the owner send decisions and goals to the vault under any stem but `a work package`, `an inspection` or `an emergency`;** | factory_mcp/server.py:626-627 FORBIDDEN_STEMS and :632 (MCP); test (words): tests/fixtures/v19_1_bold.json, tests/test_method_mail.py, tests/test_factory_mcp.py, tests/test_upgrades.py, hooks/write_fence/tests/run_suite.py | keep | Tells factory agents what reaches the vault from outside; it already names the MCP server as the enforcer. | 7 bold everywhere (flag only) | |
| R0638 | :99 **Tasks are not letters:** | prose only (BOARD-MAY: only the planner adds tasks and orders); test (words): tests/fixtures/v19_1_bold.json | keep | Points the reader to the board; kit fact. | 7 bold everywhere (flag only) | |
| R0639 | :102 **The kit works a task's state out from its orders;** | BOARD-SET (a task's state is worked out, not settable), FENCE-TASK-NOTE; test (words): tests/test_v18_2_pages.py | keep | Kit fact that explains why nobody reports a task's state. |  | |
| R0640 | :102 A done report puts the order on the inspector's list, which rules on the board; a task done puts a `built` order on the vault's list (v19. | test (words): tests/test_v18_2_pages.py | keep | Kit fact; the '(v19.2)' tag is inside the words the test holds, so it stays. |  | |
| R0641 | :107 **A trade may refuse a work order:** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific permission and sequence. How a refused order leaves the job list is not said (see corrections). | 7 bold everywhere (flag only) | |
| R0642 | :108 **A refusal never goes back to the agent that sent the job.** | prose only; test (words): tests/fixtures/v19_1_bold.json | reason: a contractor that hears its own appeals is not being checked | The reason exists in method/how-the-factory-works.md:95; carry it here. | 7 bold everywhere (flag only) | |
| R0643 | :113 **A letter may be a folder,** | TABLE-MAKE (writes the package folder), FENCE-OTHER-MAILBOX-NEW-ONLY (refuses a hand-made folder in another's mailbox); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact; but a package is made by factory table make, not by hand (see corrections). | 7 bold everywhere (flag only) | |
| R0644 | :113 **Its cover letter is the same name with `.md`, at the mailbox root.** | TABLE-INSTALL (installs only from a package whose cover letter exists); test (words): tests/fixtures/v19_1_bold.json, bin/tests/test_v17_7_install.py, bin/tests/test_v17_7_make.py, tests/test_method_mail.py | keep | Kit path fact the install command depends on. | 7 bold everywhere (flag only) | |
| R0645 | :114 **a cover letter inside the folder is part of the package; one at the root is the delivery.** | TABLE-INSTALL; test (words): tests/fixtures/v19_1_bold.json, bin/tests/test_v17_7_install.py, bin/tests/test_v17_7_make.py, tests/test_method_mail.py | keep | Kit fact the drain and install depend on. | 7 bold everywhere (flag only) | |
| R0646 | :116 **Once it exists, the package is closed to everyone.** | TABLE-MAKE (only into an unsent package), FENCE-OTHER-MAILBOX-NEW-ONLY; test (words): tests/fixtures/v19_1_bold.json | keep | Code covers make and another's mailbox, not a hand edit in your own mailbox or the vault's. | 7 bold everywhere (flag only) | |
| R0647 | :121 **A reply is a new letter in the original sender's mailbox,** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit routing fact. | 7 bold everywhere (flag only) | |
| R0648 | :122 **In reply to:** | test (words): bin/tests/test_v18_7_times.py, tests/fixtures/v19_1_bold.json | label | Header field name inside a code span; the bold is literal header markup; keep bold. | 7 bold everywhere (flag only) | |
| R0649 | :122 **Never edit a letter you did not write,** | FENCE-LETTER-KEPT (no tool writes an existing letter, author included; its message says a correction is a new letter); test (words): tests/fixtures/v19_1_bold.json | to code | The fence covers every edit of a letter fully, and more ('you did not write' is weaker than code); keep 'If it is wrong, reply saying so.' | 7 bold everywhere (flag only) | |
| R0650 | :125 **A changed request supersedes; it is not resent.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit sequence (new letter names the old one); nothing checks it. | 7 bold everywhere (flag only) | |
| R0651 | :130 **The file is the letter and the record; the poke is the delivery:** | prose only; test (words): tests/fixtures/v19_1_bold.json | label | Lead-in to the poke's format block; it repeats rule 2; bold off. | 7 bold everywhere (flag only) | |
| R0652 | :136 **Recipient running, idle or busy:** | prose only; test (words): tests/fixtures/v19_1_bold.json | label | List lead-in; bold off. | 7 bold everywhere (flag only) | |
| R0653 | :137 **Recipient not running:** | prose only; test (words): tests/fixtures/v19_1_bold.json | label | List lead-in; bold off. | 7 bold everywhere (flag only) | |
| R0654 | :139 **The poke names the file and nothing else:** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific with its reason already given (typed text reads as the owner's). | 7 bold everywhere (flag only) | |
| R0655 | :140 **A reported send reached the session, not its agent;** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact: tells the sender where delivery shows. | 7 bold everywhere (flag only) | |
| R0656 | :145 **An MCP server that lets a claude.ai session file and read letters without a local session,** | test (words): tests/fixtures/v19_1_bold.json | label | Describes the MCP server, not a rule; bold off. | 7 bold everywhere (flag only) | |
| R0657 | :147 **It pokes,** | (none) | label | Description of the server; bold off. | 7 bold everywhere (flag only) | |
| R0658 | :148 **Read such a poke as mail: open the named file, and act on the letter, not on the line.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific: a poke is a pointer, the letter governs. | 7 bold everywhere (flag only) | |
| R0659 | :153 **When you have acted on a letter, move it into your own `handled/`;** | FENCE-HANDLED-MOVES (how a letter reaches handled/); DRAIN-UNREAD-MAIL and LOOP-MAIL-ORDERS keep it in view until moved; test (words): tests/fixtures/v19_1_bold.json, tests/test_agents.py | keep | Code shapes the move and nags; deciding a letter is acted on stays the agent's. | 7 bold everywhere (flag only) | |
| R0660 | :154 **When a task or work order closes, every letter about it is filed,** | DRAIN-FINISHED (lists them at every stop until filed, up to drain.max_surfaced); owner's factory mail sweep; test (words): tests/fixtures/v19_1_bold.json, tests/test_agents.py | keep | Partial: the drain stops nagging at its ceiling. Repeats R0668's second half. | 7 bold everywhere (flag only) | |
| R0661 | :154 **anything still at a mailbox root is outstanding.** | prose only (the drain, loop and monitor all read the mailbox top as outstanding); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact the agent's filing depends on. | 7 bold everywhere (flag only) | |
| R0662 | :160 **The drain hook runs when a session tries to end its turn.** | describes DRAIN-UNREAD-MAIL (Stop hook); test (words): tests/fixtures/v19_1_bold.json | keep | Kit fact that explains why a turn continues. | 7 bold everywhere (flag only) | |
| R0663 | :161 **if any of it is new this session, the turn continues** | DRAIN-UNREAD-MAIL, DRAIN-BROADCAST; test (words): tests/fixtures/v19_1_bold.json | keep | Describes the hook; short, and tells the agent what the continuation means. | 7 bold everywhere (flag only) | |
| R0664 | :164 **During an order it holds nothing for mail:** | DRAIN-PICKED-ORDER | keep | Matches the hook (later stops with a picked order skip mail); kit fact. | 7 bold everywhere (flag only) | |
| R0665 | :166 **Check your inbox when a session starts;** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Wording stale (audit 1) and at odds with line 164 for agents that work orders (see corrections; owner's call). | 7 bold everywhere (flag only); 1 stale wording (rewrite) | |
| R0666 | :167 **Read the whole inbox, then plan.** | prose only; test (words): tests/fixtures/v19_1_bold.json | reason: since a later letter may supersede an earlier one | Ties the order to the supersede rule (line 125). | 7 bold everywhere (flag only) | |
| R0667 | :168 **What you cannot act on stays outstanding.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific: an unfiled letter is the record that it is outstanding. | 7 bold everywhere (flag only) | |
| R0668 | :169 **A new item is shown once per session; a finished one at every stop:** | DRAIN-UNREAD-MAIL, DRAIN-FINISHED; test (words): tests/fixtures/v19_1_bold.json, tests/test_agents.py | keep | Describes the drain; 'once per session' is stale (resurfaced after drain.resurface_minutes, see corrections). | 7 bold everywhere (flag only) | |
| R0669 | :172 **Never move any other letter to `handled/` to satisfy the hook.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Intent no hook can judge; reason already given. | 7 bold everywhere (flag only) | |
| R0670 | :177 **Every commit an order makes is reported by its done form,** | BOARD-DONE (the commit goes on the done form), FENCE-STATUS-LETTER (a **Commit:** line in a Write-tool letter) | keep | Code holds it for Write-tool letters only; a Bash-written letter is not read. | 7 bold everywhere (flag only) | |
| R0671 | :177 **The vault learns what landed from its `built` orders, not from letters.** | prose only (built orders: BOARD-DONE) | keep | Kit fact for the vault. | 7 bold everywhere (flag only) | |
| R0672 | :184 **that agent.** | (none) | label | Table cell answer; bold off. | 7 bold everywhere (flag only) | |
| R0673 | :188 **`issues`** | (none) | label | Table cell mailbox name; bold off. | 7 bold everywhere (flag only) | |
| R0674 | :189 **the vault** | (none) | label | Table cell; bold off. | 7 bold everywhere (flag only) | |
| R0675 | :191 **While a decision is pending you are parked on that phase only.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit-specific scope of a wait; nothing in code parks an agent on a letter. | 7 bold everywhere (flag only) | |
| R0676 | :191 **the answer arrives as a letter and wakes you.** | prose only (the reply is a letter; LOOP-MAIL-ORDERS or a poke delivers it); test (words): tests/fixtures/v19_1_bold.json | keep | Tells the agent not to wait in a turn; kit fact. | 7 bold everywhere (flag only) | |
| R0677 | :196 **The broadcast folder is for what applies to every agent.** | prose only; test (words): tests/fixtures/v19_1_bold.json | keep | Kit scope of the broadcast folder. | 7 bold everywhere (flag only) | |
| R0678 | :198 **Announce it:** | prose only (DRAIN-BROADCAST shows it at each agent's next stop); test (words): tests/fixtures/v19_1_bold.json | keep | 'notifies no one' is loose: the drain shows it at the next stop, but no idle agent is woken (see corrections). | 7 bold everywhere (flag only) | |
| R0679 | :199 **Editing one wakes every agent.** | DRAIN-BROADCAST (a new mtime is shown again at every agent's next stop); test (words): tests/fixtures/v19_1_bold.json | keep | A cost warning; 'wakes' overstates: it shows again at every agent's next stop (see corrections). | 7 bold everywhere (flag only) | |
| R0680 | :200 **Amend by appending a dated, signed block;** | prose only (FENCE-BROADCAST-NO-DELETE allows any edit, not only appends); test (words): tests/fixtures/v19_1_bold.json | keep | Code allows rewriting; append-only is prose. Contradicts line 26 (audit 6). | 7 bold everywhere (flag only); 6 conflict with :26 | |
| R0681 | :201 **Only letters named for their sender, and `_frozen/`.** | FENCE-LETTER-SENDER (sender in the name); 'no packages': prose only (the fence returns early for the broadcast folder); test (words): tests/fixtures/v19_1_bold.json | keep | Partial; kit fact. | 7 bold everywhere (flag only) | |
| R0682 | :203 **Retiring a broadcast or a mailbox is the vault's, announced.** | contradicted by code: FENCE-BROADCAST-NO-DELETE refuses the mv out of the broadcast folder for every agent, vault included; a mailbox is frozen by factory retire, the owner's (CMD-OWNER-ONLY); test (words): tests/fixtures/v19_1_bold.json | keep | Rule as written cannot be followed by the vault (see corrections; owner's call). | 7 bold everywhere (flag only) | |
| R0683 | :204 **Nothing in either is edited or deleted.** | FENCE-BROADCAST-NO-DELETE (broadcast _frozen/); frozen mailboxes: FENCE-OTHER-MAILBOX-NEW-ONLY for all but the vault; test (words): tests/fixtures/v19_1_bold.json | keep | Partial: the vault may write a frozen mailbox. | 7 bold everywhere (flag only) | |

### `mail/README.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0684 | :8 **No letter carries a status (v19.2):** | FENCE-STATUS-LETTER (Write-tool letters only) | keep | Same rule as PROTOCOL:77; drop the '(v19.2)' tag (history, audit 4). | 4 history narrative (tag) | |
| R0685 | :16 **Not a letter:** | test (words): tests/fixtures/v19_1_bold.json | label | Lead-in inside a table cell; bold off. |  | |
| R0686 | :16 `--batch` is required (`<goal>-open`, `<goal>-close` or `fix`); `--kind`, `--check`, `--output`, `--notify`, `--after`, `--refiles` are optional \| the queue, `<mail folder>/runs/`, named as a letter is; trades, the inspector and the millwright (whose request names its issues letter). | BOARD-RUN, RUNREQ-FIELDS, FENCE-RUNS-VALIDATE; test (words): bin/tests/test_fleetruns.py, tests/test_method_mail.py | keep | Kit-specific flags and paths; the form refuses a bad request with its fix, but the agent needs the flags to write it. | 4 history narrative (v16.8 tag in the same cell) | |
| R0687 | :22 A value outside its blank's list, or a path outside its roots or one your own hooks refuse you, is refused as it is filed; file the request the ordinary way instead. | RUNREQ-* via bin/standing.py (fleetruns.parse_bytes, FENCE-RUNS-VALIDATE); test (words): bin/tests/test_v18_4_standing.py | keep | Kit fact plus the fallback (file the ordinary way); code refuses, prose says what to do instead. | 4 history narrative (v18.4 tag in the paragraph) | |

### `method/README.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0688 | :9 **Where another page disagrees, this one wins** | prose only | keep | A tie-breaker agents need, but README, how-the-factory-works.md:3-4 and foundations.md:3-6 each name a different top page; one order should be stated once (see corrections). | #10 High flag: three pages each claim the top | |
| R0689 | :17 md` \| the handoff note: when a long-lived agent is asked for one, what it holds by type, where it lives, and that a fresh session reads it after its rules and before its inbox \| \| `generated-files. | test (words): bin/tests/test_v17_8_fresh.py holds 'after its rules and before its inbox' | keep | Index row for handoff.md; it goes or changes with that page, which no type is now asked for (see corrections). |  | |

### `method/board.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0690 | :3 **The board is one record, kept by the kit in the vault's repository, and changed only by `factory board`.** | FENCE-BOARD-RECORD, BOARD-* (the command is the only writer) | keep | The page's one-line summary of a kit fact every board rule depends on. |  | |
| R0691 | :21 **A change to one task rewrites no other goal's data.** | prose only | label | bold off: a design property of the record's layout; no agent acts on it. | #16 bold density | |
| R0692 | :26 **The kit renders every goal and task note from the record at every change,** | prose only | label | bold off: describes what the kit does at every change; nothing for an agent to do. | #16 bold density | |
| R0693 | :27 **A rendered note is never read back as the source:** | prose only | keep | Tells an agent that a note is output, so it reads the record through `factory board show`; a kit fact. |  | |
| R0694 | :29 **The fence refuses a hand edit** | FENCE-BOARD-RECORD | to code | The fence refuses any tool's write, move or delete of the record and the notes under Board/Goals and Board/Tasks, naming BOARD. |  | |
| R0695 | :33 **A work order waits only on things with a number:** | BOARD-MOVES, BOARD-ASK-WAIT (part) | keep | States the hold model (question, run request, order) an agent must use; the code refuses other moves but does not explain the model. |  | |
| R0696 | :56 **A question is resolved when it has its answer; a run request when it has its result; an order when it is done.** | prose only | keep | Defines when a link resolves, which the agent needs to read its job list; kit fact. |  | |
| R0697 | :57 **A loop of orders waiting on each other is refused as it is filed,** | BOARD-ASK-WAIT, BOARD-ADD-ORDER, RUNREQ-REFILES-AFTER | to code | Every filing of a wait, an order's --after and a request's after: refuses a loop by name; nothing is left for the agent. |  | |
| R0698 | :58 **An order held longer than `board.held_limit_hours`, and every stuck order, is listed for the owner.** | prose only (tests hold only the setting name held_limit_hours) | keep | Tells an agent a long hold reaches the owner; a report the kit makes, not a refusal. |  | |
| R0699 | :59 **A denial whose notes run past `board.denial_note_words`** | BOARD-TEXT-WORDS, BOARD-RULE (warns); tests hold only the setting name | keep | The command refuses past 300 words and says 'put the detail in a letter', but the denial-notes warning and the run-log note are facts the inspector needs before writing. |  | |
| R0700 | :61 **A task is done when its last order is done, a goal when its last task is:** | BOARD-SET (state worked out, not set); bin/board.py task_state() | keep | Kit fact; the sentence after it ('Until v19.2 ... Health counts') is stale and goes (see corrections). | #3 High: 'Until v19.2' dual state, remove | |
| R0701 | :64 **A phase opens and closes only by the owner's `sign`.** | BOARD-MAY (`sign` in no type's list), BOARD-SIGN | to code | No agent type may run `sign`; the fence and board.py refuse it. |  | |
| R0702 | :81 **A kit write never waits on a vault edit;** | prose only | label | bold off: an internal property of the kit's writes; no agent acts on it. | #16 bold density | |
| R0703 | :87 **linked orders before free ones** | prose only (test matches a docstring) | label | bold off: an emphasised term inside a description of an ordering the kit computes. | #16 bold density | |
| R0704 | :107 ] [--text "<text>"]` \| a work order, numbered by the kit \| the planner \| \| `met <requirement> --where "<where>"` \| a requirement already true in the code: no order, `met::` under it \| the planner \| \| `withdraw <wo> --replaced-by <wo>` \| an order stuck by denials, replaced \| the planner \| \| `rule <wo> confirm` or `rule <wo> deny --failed <requirement>[,. | prose only (run_suite.py matches only 'deny --failed <requirement>') | keep | Command reference rows; BOARD-MAY holds who may run each. |  | |
| R0705 | :117 **`set` checks each value and says the fix:** | BOARD-SET | to code | `set` type-checks each value, refuses the kit's fields with the fix; the bullet restates board.py. |  | |
| R0706 | :120 **A goal to `working`, or a task from `planned` to `open`, is set by hand only where the kit would open it** | BOARD-OPENING | to code | `set` refuses a goal to working or a task planned to open wherever the kit's own rule would not open it. | #7 Medium: '(v19.3: ...; --ready retired)' tag | |
| R0707 | :121 3: the unplanned board's rule below; `factory check vault --ready` retired). | prose only (test_read_fence.py holds the command `factory check vault --ready`, refused by READ-VAULT-BASH, not this wording) | drop | History, not a rule: the audit's #7 says drop version tags and 'retired' notes; the read hook already refuses `--ready`. | #7 Medium: '`--ready` retired in v19.3' | |
| R0708 | :122 **The fence refuses a command to a type `board.may` does not name.** | FENCE-BOARD-CMD, BOARD-MAY | to code | Fence and board.py both refuse a command `board.may` does not give the caller's type; the second sentence is a note for kit authors. |  | |
| R0709 | :124 **An agent never runs an owner's command, by any route:** | CMD-OWNER-ONLY, CMD-OWNER-SHELL, MANAGED-FLEET-DENY, MANAGED-FLEET-REGEX, FENCE-OWNER-SHELL-* (part); test (words): tests/test_v19_2_pages.py | keep | The sentence names the routes no hook sees (ssh localhost, systemctl --user); that remainder is the page's. |  | |
| R0710 | :130 **who has it and since when, worked out:** | prose only | label | bold off: emphasis inside a description of the unplanned board's columns. | #16 bold density | |
| R0711 | :132 **A kit check adds rows of its own, never stored,** | prose only | keep | Tells the planner these computed rows are its own work; kit fact. |  | |
| R0712 | :136 **A gap closes when the change that fills it lands,** | BOARD-GAP (part: `close` needs --by and an open gap); test (words): tests/test_v19_3_k9_pages.py | keep | Code needs --by, not that the change landed; the timing is the agent's. |  | |
| R0713 | :138 **A goal opens when it is planned:** | BOARD-OPENING, unplanned.py (worked out by the kit) | keep | The opening rule the vault, planner and design sessions plan against; kit fact. |  | |
| R0714 | :145 **Nothing moves:** | BOARD-NO-RECORD (part) | label | bold off: a lead-in to a description of the kit's behaviour. | #16 bold density | |

### `method/change-orders.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0715 | :3 **A change to the spec arrives as a change order: a list of deltas, applied whole by one kit command, or not at > all.** | SPEC-APPLY | keep | The page's summary of a kit fact the design session and the vault both act on. |  | |
| R0716 | :9 **A letter to the vault, `Asking for: a vault update`, whose first heading is `# Change order`.** | SPEC-APPLY (opens `# Change order`), LOOP-MAIL-ORDERS (change_order()) | keep | The form a design session must write so the kit recognises it; kit-specific. |  | |
| R0717 | :11 **It is an order on the vault's list at once,** | LOOP-MAIL-ORDERS (theloop.py change_order) | label | bold off: describes when the kit makes the order; nothing for the reader to do. | #16 bold density | |
| R0718 | :13 **The design tool `propose` writes one** | prose only | keep | Names the design tool a design session uses; kit-specific. |  | |
| R0719 | :19 **From:** | DRAIN-HEADER-FORMAT (letters open with `**Field:**`) | label | keep bold: the literal letter header in a template, not emphasis. |  | |
| R0720 | :20 **To:** | DRAIN-HEADER-FORMAT | label | keep bold: literal header in the template. |  | |
| R0721 | :21 **Date:** | DRAIN-HEADER-FORMAT | label | keep bold: literal header in the template. |  | |
| R0722 | :22 **Subject:** | DRAIN-HEADER-FORMAT | label | keep bold: literal header in the template. |  | |
| R0723 | :23 **Asking for:** | DRAIN-HEADER-FORMAT | label | keep bold: literal header in the template. |  | |
| R0724 | :29 ## The Tick Clock#^clock-store-commits ### Added - When the store restarts, the store shall read its last commit first. | test (words): bin/tests/test_v19_3_review45_third.py, test_v19_3_review45_spec.py (the example) | keep | Worked example of the form; tests reuse it. |  | |
| R0725 | :33 ^clock-store-commits-r4 example:: when the store starts after a stop, then its first read is the last commit ### Changed Old: - When a tick has observations, the store shall make exactly one commit. | test (words): bin/tests/test_v19_3_review45_third.py, test_v19_3_requirement_form.py | keep | Worked example of the form. |  | |
| R0726 | :63 ## The Tick Clock#^clock-chime (new) ### Heading The chime marks the half hour ### Added - When the half hour turns, the chime shall sound once. | test (words): bin/tests/test_v19_3_change_orders.py, test_v19_3_vault_spec.py | keep | Worked example of the form. |  | |
| R0727 | :75 **`## <page>#^<section block ID>`** | SPEC-APPLY (refuses a section that is not there) | label | bold off: a syntax term already in backticks; the rule follows it. | #16 bold density | |
| R0728 | :77 **`(new)` after it adds the section** | SPEC-APPLY | keep | Syntax meaning an author must know; kit-specific. |  | |
| R0729 | :79 **`### Added`:** | prose only | label | bold off: syntax term already in backticks. | #16 bold density | |
| R0730 | :79 **An item with no ID takes the next number** | SPEC-APPLY (an ID already on the page refuses) | keep | Numbering the kit does, which the author relies on. |  | |
| R0731 | :81 **`### Changed`:** | prose only | label | bold off: syntax term already in backticks. | #16 bold density | |
| R0732 | :81 **It keeps its ID.** | SPEC-APPLY (part) | keep | Form rule for Changed; the author writes it. |  | |
| R0733 | :82 **`### Removed`:** | prose only | label | bold off: syntax term already in backticks. | #16 bold density | |
| R0734 | :83 **`### Prose`:** | prose only | label | bold off: syntax term already in backticks. | #16 bold density | |
| R0735 | :83 **An empty `New:` removes them; a `New:` with no `Old:` is added** | SPEC-APPLY | keep | Syntax meaning an author must know. |  | |
| R0736 | :85 **"As the spec holds it" means word for word;** | SPEC-APPLY (an `Old:` that differs refuses, with the spec's text); tests/test_agents.py matches only 'word for word' | keep | The refusal comes only after a round trip to the vault; the author needs it before writing. |  | |
| R0737 | :86 **A requirement is the section's,** | SPEC-APPLY | keep | Form rule the author writes to; the refusal would cost a round trip. |  | |
| R0738 | :91 **Read it against the spec,** | prose only | keep | Step 1 of a kit sequence; 'as for any vault update' points at the vault's own checks. |  | |
| R0739 | :92 **`factory spec apply <change-order> --dry-run`** | prose only | keep | The kit command and its dry run; kit-specific. |  | |
| R0740 | :93 **`factory spec apply <change-order>`** | CMD-SPEC (vault only), SPEC-APPLY | keep | The kit command; who may run it is held by CMD-SPEC. |  | |
| R0741 | :94 **It applies every delta or none.** | SPEC-APPLY | to code | Restates line 3; the command applies whole or refuses. |  | |
| R0742 | :102 **A built section keeps its built text:** | test (words): tests/test_v19_3_review45_third_pages.py (bold pinned) | keep | Kit behaviour the vault and planner rely on (pending callout). |  | |
| R0743 | :105 **Applied:** | prose only | label | bold off: step lead-in. | #16 bold density | |
| R0744 | :107 **Refused: nothing in the spec changed.** | SPEC-APPLY (prints the reply) | label | bold off: step lead-in; 'every delta or none' is already said. | #16 bold density | |
| R0745 | :108 **Send it to the change order's author as `a reply`,** | prose only (the listed tests match only a common phrase, not this rule) | keep | Code prints the reply but does not send it (the page's own 'What no hook enforces'). |  | |
| R0746 | :109 **Never fix a change order by hand:** | FENCE-LETTER-KEPT (part: the letter cannot be edited); hand edits of the spec are not held | reason: a hand fix applies words its author never sent | The current text gives a route ('its author sends a new one') but no why. |  | |
| R0747 | :113 **`** | prose only | label | keep bold: a parsing fragment of the literal `**Gap:**` header. |  | |
| R0748 | :113 **gap-<n>` among its headers names each gap it fills,** | SPEC-APPLY (a named gap closed or unknown refuses) | keep | The header form an author writes. | #7 Medium: heading '(v19.3, K8)' above | |
| R0749 | :114 **From:** | prose only | label | keep bold: the literal `**From:**` header named in the text. |  | |
| R0750 | :116 **A change the vault makes itself to close a gap touches at most `vault.gap_section_limit` spec sections** | SPEC-GAP-LIMIT; tests hold only the setting name and the vault charter's copy | keep | Code refuses a third section, but the vault decides before drafting whether a gap is its own; the vault charter carries the same rule (one of the two could go). |  | |
| R0751 | :116 A larger one is refused, naming `factory board gap escalate <gap-n>`: it is the owner's. | SPEC-GAP-LIMIT; test (words): tests/test_agents.py holds the vault charter's copy | keep | The refusal's route (escalate) and its reason. |  | |
| R0752 | :119 **The vault's own resolution goes on the resolution doc,** | prose only | keep | Names Board/Resolutions.md and the decision's `gap:` field; kit-specific. |  | |
| R0753 | :122 **An overturned one reopens its gap,** | prose only | keep | Kit behaviour that returns a gap to the vault's list. |  | |
| R0754 | :128 **A change order's commit ends with trailers,** | SPEC-APPLY (writes the trailers) | keep | The planner reads these trailers; kit fact. |  | |
| R0755 | :142 **`Moved` is every requirement added, changed or removed,** | prose only | keep | Defines a trailer the planner reads. |  | |
| R0756 | :144 **`Replaces` is each built requirement it changes or removes:** | test (words): tests/test_v19_3_review45_third_pages.py (bold pinned) | keep | Defines a trailer and its route to `replaces:`. |  | |
| R0757 | :146 **A spec commit that is no change order carries no list:** | prose only (the listed tests match only a common phrase, not this rule) | keep | Tells the planner when to read the diff instead. |  | |
| R0758 | :150 **The vault's pre-commit hook runs `reqform.py` after capcheck** | CAP-REQFORM | to code | The vault's pre-commit refuses (or warns) with the form; the paragraph restates the hook. |  | |
| R0759 | :152 **A requirement that exists unchanged is only warned about,** | CAP-REQFORM (unchanged items only warned) | to code | Same hook; the warning names the item. |  | |
| R0760 | :157 **That the spec changes only by change order.** | prose only (the listed tests match only a common phrase, not this rule) | keep | Names a gap in the code on purpose: the scribe and the vault still commit spec pages by hand. |  | |
| R0761 | :159 **That a refusal reaches its author.** | prose only | keep | Names a gap in the code: sending the reply is the vault's. |  | |
| R0762 | :160 **The vault's first and third questions for a gap** | prose only | keep | Names a gap in the code: judgement questions left to the charter. |  | |
| R0763 | :162 **That a resolution has its provisional decision:** | prose only | keep | Names a gap the doc makes visible; a check could flag it, but a provisional decision can follow the change, so it has timing exceptions. |  | |

### `method/code-style.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0764 | :3 **How code is written and presented in a factory. Craft, not architecture:** | prose only | label | bold off: page lead-in. Its clause 'project rules live in each repository's CLAUDE.md' contradicts how-the-factory-works.md:144-147 (see corrections). | #13 Medium flag: where a repository's rules live | |
| R0765 | :7 **The governing idea:** | prose only | label | bold off: lead-in to the governing idea. | #16 bold density | |
| R0766 | :12 **Functions are verb phrases, variables are noun phrases,** | prose only | keep | House naming style with its reason ('so a call reads as a sentence'). |  | |
| R0767 | :14 **Booleans read as statements,** | prose only | keep | House style with its reason. |  | |
| R0768 | :16 **A name carries only what isn't already implied by context.** | prose only | keep | House style with a worked example. |  | |
| R0769 | :18 **Don't repeat a parameter's noun in the function name.** | prose only | keep | House style with a worked example. |  | |
| R0770 | :20 **Singular and plural carry the one-versus-many distinction:** | prose only | keep | House style with a worked example. |  | |
| R0771 | :22 **Prefer a named intermediate variable over a comment explaining a dense expression.** | prose only | keep | House style with its reason ('a comment that can't go stale'). |  | |
| R0772 | :27 **A header block on every file, class and function:** | prose only (test_method_mail.py's 'header block' is the letter's header, not this rule) | reason: so a reader meets its purpose before its code | A house choice the model does not make unasked; it states what, not why. |  | |
| R0773 | :29 **Comments let a reader walk the code.** | prose only | keep | Carries its own test ('the comments alone should read as a summary'). |  | |
| R0774 | :31 **Default to explaining why:** | prose only | keep | House style; short and positive. |  | |
| R0775 | :32 **Plainly restate a line when the line is genuinely hard to read:** | prose only | keep | House style with its cases listed. |  | |
| R0776 | :34 **Where a rule prevents a specific failure, name the failure:** | prose only | keep | Gives the form of the reason it asks for. |  | |
| R0777 | :36 **Use `§ANCHOR` markers** | prose only | keep | House convention with its reason ('so they're searchable'). |  | |
| R0778 | :40 **Blank lines between logical groups,** | prose only | keep | House layout; ties to the walking comments. |  | |
| R0779 | :41 **Brackets and braces stand alone when the contents span more than one item.** | prose only | keep | House layout; R0780 gives its reason (scanability). |  | |
| R0780 | :43 **Single-item or trivially short contents can stay inline.** | prose only | keep | The exception and the reason for R0779. |  | |
| R0781 | :44 **Optimise for someone reading this cold in a year,** | prose only | keep | The layout section's reason. |  | |
| R0782 | :48 **Distinguish states explicitly instead of encoding them as absence.** | prose only | keep | Has its reason ('it needs to become two values'). |  | |
| R0783 | :50 **Fail loudly on missing config rather than falling back to a default.** | prose only | keep | Has its reason ('A silent default hides a misconfiguration'). |  | |
| R0784 | :55 **Write the demonstration before the code it demonstrates.** | prose only | keep | Tests first, with its reason; a factory sequence (tests order before code order). |  | |
| R0785 | :57 **A demonstration that will not pass is a finding: do not adjust it to match the code.** | prose only | keep | With its exception and the record it asks for; models do adjust tests unasked (guidance 4, 'Avoid focusing on passing tests'). |  | |
| R0786 | :60 **A test for unbuilt work fails loudly with a named reason, never skips.** | prose only; contradicted by testing/factory_req.py:108-110 (pending tests run xfail strict; `run:: owner` tests are skipped) | keep | Wrong as worded for the factory's pending list; a correction, not a drop (see corrections). | #6 High flag: contradicts testing.md:75 and the plugin | |
| R0787 | :61 **Assert over structure, not text.** | prose only | reason: a text scan passes on a comment that only names the thing | States the how, not why; the reason lets the model generalise to other tests. |  | |
| R0788 | :63 **Run at least one demonstration against data you did not author.** | prose only | reason: data you wrote shares the assumptions of the code you wrote | States the rule without why; the second sentence (owner's data) is foundations rule 5. |  | |
| R0789 | :68 **Do not mention Claude, `CLAUDE.md` or any AI tooling files in a README.** | prose only | reason: the README is the project's, not the factory's that builds it | A product that uses Claude would mention it, so it has exceptions and stays prose; the reason marks the line. |  | |
| R0790 | :69 **Open with one sentence saying what the project does,** | prose only (test_upgrades.py matches only 'one sentence') | keep | House README style. |  | |
| R0791 | :71 **A quick start early:** | prose only | keep | House README style. |  | |
| R0792 | :72 **Show real config and real output,** | prose only | keep | House README style. |  | |
| R0793 | :73 **Explain mechanisms that aren't obvious** | prose only | keep | House README style with its form (numbered scenarios). |  | |
| R0794 | :75 **File structure as a tree** | prose only | keep | House README style. |  | |
| R0795 | :76 **Tables for reference data, prose for concepts.** | prose only | keep | House README style. |  | |
| R0796 | :77 **End with constraints and design decisions:** | prose only | keep | Has its reason ('saves a reader from re-asking'). |  | |
| R0797 | :81 **Build incrementally,** | prose only | keep | Has its reason. |  | |
| R0798 | :82 **When a phase was asked for, stop at the end of it.** | prose only | keep | Guidance 4 (Overeagerness): the model tends to go past what was asked, so the stop stays. |  | |
| R0799 | :83 **If a spec is wrong or unimplementable, report it as a finding.** | prose only | keep | Guidance 4 recommends exactly this instruction ('please inform me rather than working around them'). |  | |
| R0800 | :85 **Say what surprised you. Push back when something looks wrong.** | prose only | keep | Nothing shows the model does it unasked in a factory's terse reports. |  | |
| R0801 | :86 **Commit at every checkpoint the work already defines:** | prose only | keep | Ties commits to checkpoints; no code counts them. |  | |
| R0802 | :88 **Name a checkpoint's whole ritual** | prose only | keep | For whoever writes a brief or plan; carries its reason. |  | |
| R0803 | :90 **When a specification is written before the code, the first phase produces only the list of places the two disagree,** | prose only | keep | A sequence for spec-before-code work. |  | |
| R0804 | :92 **Keep a running register of decisions needed and what each one blocks.** | prose only | keep | In a factory the unplanned board and the decisions are that register; the line is generic craft. |  | |
| R0805 | :93 **Fix a one-word documentation bug on sight,** | prose only | keep | Bounded permission (one word, noted in the report). |  | |

### `method/failure-modes.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0806 | :3 **A checklist. One line per failure. Read it before reporting, not after.** | prose only | keep | Says when to read the page and why ('a mistake a factory has already made'); the kept lines are factory facts. | #15 Low flag: incident accretion | |
| R0807 | :8 **A population described is not a population derived.** | prose only | drop | Generic claim-checking, no kit fact. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag | |
| R0808 | :10 **An enumeration is stale the moment it is written.** | prose only | drop | Generic claim-checking, no kit fact. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag | |
| R0809 | :12 **A count taken from the wrong object is still a number.** | prose only | drop | Generic, and unclear as written. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag | |
| R0810 | :13 **A check that passes on every property its author thought of is not a check** | prose only (v19_1_bold.json holds the same words in another page, not this one) | keep | About the agent's own checks and scripts; a factory's checks are what the inspector relies on. | #15 Low flag | |
| R0811 | :15 **An aggregate claim needs a warrant per part** | prose only | drop | The audit names this line. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag: named as generic | |
| R0812 | :16 **A case-sensitive search for a word that is sometimes capitalised is not a search for that word.** | prose only | keep | A concrete incident (a rename missed capitalised words) the model does repeat. | #15 Low flag | |
| R0813 | :21 **"X reports Y" and "Y" are different claims.** | prose only | drop | The audit names this line. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag: named as generic | |
| R0814 | :22 **If the page is readable, read it** | prose only | drop | The audit names this line. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag: named as generic | |
| R0815 | :23 **A specification read as a transcription** | prose only | drop | Generic and obscure. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag | |
| R0816 | :24 **A citation to a path that moves is a dangling reference.** | prose only | keep | Kit fact: filing a letter to handled/ moves its path. |  | |
| R0817 | :29 **A register's stale row is cheapest to believe when believing it creates work for someone else.** | prose only | keep | About trusting a board or ledger row before sending work to others; factory context. |  | |
| R0818 | :31 **A spec amendment has no route into a frozen artefact.** | prose only | keep | Stale as worded: `replaces:` and the Replaces trailer are that route now (see corrections). |  | |
| R0819 | :32 **An absent grant and a stale grant look identical from outside the session.** | prose only | keep | Kit fact about permission grants the session cannot see. |  | |
| R0820 | :33 **A broken `@import` gives an agent no rules and nothing says so.** | prose only | keep | Kit fact; the audit says keep it. | #15: factory mechanics, keep | |
| R0821 | :34 **An enforcement whose trigger is untracked disappears silently** | prose only | keep | Kit fact about hooks whose trigger file is untracked. |  | |
| R0822 | :36 **A state read from its shape picks the alarming reading.** | prose only | keep | Has a concrete check ('deleted first', 'still stale') from factory reports. |  | |
| R0823 | :38 **A poke can announce a letter that was never filed.** | prose only | keep | Kit fact: a refused write and a poke that still went; the audit says keep. | #15: factory mechanics, keep | |
| R0824 | :39 **Check the file exists, then poke.** | prose only (v19_1_bold.json holds the same words in a charter, not this page) | keep | The action for R0823; a sequence. |  | |
| R0825 | :40 **An instrument the measurer cannot see through measures nothing.** | prose only | keep | Kit fact: only the owner sees permission prompts. |  | |
| R0826 | :42 **A visual artefact passed by reading has never run.** | prose only | keep | A concrete incident; reading is not rendering. |  | |
| R0827 | :43 **Render it before calling it done.** | prose only | keep | The action for R0826; specific, not a general self-check. |  | |
| R0828 | :44 **A plan written from one letter while the inbox holds more is written against a stale state.** | prose only | keep | Kit fact about the mailbox; DRAIN-UNREAD-MAIL holds the stop, not the plan. |  | |
| R0829 | :44 **Read the whole inbox, then plan.** | prose only (v19_1_bold.json holds the same words in a charter, not this page) | keep | The action for R0828. |  | |
| R0830 | :46 **A brief's prohibition in prose is not in the command.** | prose only | keep | For brief writers (planner, vault); the same point as guidance 3. |  | |
| R0831 | :47 **A file that names factory paths changes on every rename.** | prose only | keep | Kit fact (CLAUDE.md self-modification denial); the audit says keep. | #15: factory mechanics, keep | |
| R0832 | :52 **An instruction can presume its recipient can receive one.** | prose only | keep | Kit fact (a finished subagent has no mailbox); the audit says keep. | #15: factory mechanics, keep | |
| R0833 | :53 **Absorbed blame corrupts the record like deflected blame.** | prose only | drop | Generic advice about taking corrections, no kit fact. Audit #15 names this class ('general epistemic advice current models already follow'); guidance 4 (PB, 'Ask Claude to self-check'): Opus 5 'verifies its own work well without explicit instruction ... remove these instructions'. | #15 Low flag | |
| R0834 | :55 **Inferring inactivity from an empty mailbox** | prose only | keep | Kit fact: the record, not the mailbox, says what happened. |  | |
| R0835 | :57 **A contractor that hears its own appeals is not being checked.** | prose only | keep | The reason the inspector and the refusal route are separate (how-the-factory-works.md:95 quotes it). |  | |
| R0836 | :61 **Out of scope for a decision is not answered.** | prose only | keep | About decisions that orphan a question; factory-specific enough to keep. |  | |
| R0837 | :62 **A rule with no assigned hand does not get followed.** | prose only | keep | For brief writers; 'Name who'. |  | |

### `method/foundations.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0838 | :3 **What no change may break.** | prose only | label | bold off: the page's lead-in restating its title, not a rule. | #16 bold density | |
| R0839 | :5 **A change that would break one is refused, with the rule's number as the reason.** | prose only | keep | The operative use of the page: what the millwright and the vault do with a breaking change; no code judges rules edits. |  | |
| R0840 | :8 **The owner decides** | test (words): tests/test_method_mail.py | keep | Rule 1, the escalation test every charter cites; no hook can judge reversibility. Its 'his data' is a pronoun fix (see corrections). | #8 Medium: 'his data' in a generic kit | |
| R0841 | :10 **No agent widens its own permissions or edits its own rules.** | FENCE-FILES, FENCE-OWN-ROOT, FENCE-IMPORT-LINE (part); test (words): tests/test_method_mail.py | keep | Code holds settings, .claude/, the planner's own page and import lines, not every agent's own overlay or charter route; the principle stays. |  | |
| R0842 | :12 **Enforcement fails closed:** | FENCE-FAIL-CLOSED, READ-FAIL-CLOSED, DISPATCH-NO-REGISTRY, DISPATCH-TIMEOUT, CAP-SETTINGS (as built); test (words): tests/test_method_mail.py | keep | A design principle for whoever changes the factory (millwright, owner); the hooks embody it but cannot hold a future change to it. |  | |
| R0843 | :14 **Done means proven:** | BOARD-RULE, BOARD-MAY (only the inspector rules); test (words): tests/test_method_mail.py | keep | Defines done for every page; code holds who rules, not what counts as proof. |  | |
| R0844 | :16 **The owner's data stays his:** | READ-MILLWRIGHT-LIMITS (part, millwright only); test (words): tests/test_method_mail.py | keep | No hook sees data in a letter or commit; the pronoun 'his' needs a fix and the test's needle with it (see corrections). | #8 Medium: 'stays his'; patch rewrites to 'theirs' | |
| R0845 | :18 **One place per fact:** | test (words): tests/test_method_mail.py | keep | Principle with its reason given ('A second copy is a fact that will drift'). |  | |
| R0846 | :20 **The kit is generic:** | test (words): tests/test_method_mail.py (the kit's CI deny-list holds the kit itself, not a factory's agents) | keep | Kit-specific principle; agents meet it only through the millwright's reports. |  | |
| R0847 | :22 **Every change is recorded and reversible:** | test (words): tests/test_method_mail.py | keep | Principle with its reason ('A change with no record cannot be checked'). |  | |

### `method/gap-hunt.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0848 | :3 **How a design session hunts a goal's design gaps before the goal opens** | prose only (test_method_mail.py matches only 'design session') | label | bold off: page lead-in. Its '(v19.3: ...)' tag and 'reaches him' are corrections. | #7 Medium tag; #8 Medium 'him' | |
| R0849 | :14 **`found:`** | prose only | label | bold off: a field name already in backticks. | #16 bold density | |
| R0850 | :16 **`kind:`** | prose only | label | bold off: a field name already in backticks. | #16 bold density | |
| R0851 | :29 kind`); `factory check vault --misses <goal>` prints the `found: build` notes as `## Misses`. | prose only (test_read_fence.py holds the command, allowed by READ-VAULT-BASH) | keep | Names the check and --misses; whether question notes remain the record is a correction to check. |  | |
| R0852 | :36 **Scope.** | test (words): tests/test_agents.py STEPS (step names) | label | keep bold: a step name the gap-hunt skill and its test cite. | #9 Medium: 'Run them in order' (section) | |
| R0853 | :39 **Build it in your head, one requirement at a time.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name, cited by the test. | #9 Medium (section) | |
| R0854 | :48 **Check the numbers.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0855 | :52 **Pairs.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0856 | :55 **Interfaces.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0857 | :56 When a rule is switched on for every producer of a record, the hunt lists the producers, and each one's builder is checked against the rule; a producer left out is an `interface` gap. | test (words): bin/tests/test_v18_5_gap_hunt.py | keep | A page's rule a past incident earned; the test holds it. |  | |
| R0858 | :58 This is a page's rule: no check sees it. | test (words): bin/tests/test_v18_5_gap_hunt.py | keep | Says the code does not see R0857. |  | |
| R0859 | :60 **What isn't a task.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0860 | :64 **`## Operations`** | design_tools.plan reads the goal's `## Operations` (bin/tests/test_v19_3_goal_opens.py); tests hold the heading | label | keep bold: a section name the design tool reads. |  | |
| R0861 | :66 **`## Survey`** | prose only | label | keep bold: a section name, paired with `## Operations`. |  | |
| R0862 | :70 **Read before ruling.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0863 | :75 **Each gap becomes a row of the unplanned board:** | BOARD-GAP (form of `gap add`); test (words): tests/test_agents.py STEPS | keep | Step 8; it names a command a design session may not have (see corrections). | #9 Medium (section) | |
| R0864 | :79 **After the build.** | test (words): tests/test_agents.py STEPS | label | keep bold: step name. | #9 Medium (section) | |
| R0865 | :87 **The Roadmap's goal card:** | prose only | label | bold off: a screen name; the section may be stale since v19.5's screens (see corrections). |  | |
| R0866 | :91 **The Efficiency screen:** | prose only | label | bold off: a screen name. |  | |
| R0867 | :93 **The base measures:** | prose only | label | bold off: a measure name. |  | |

### `method/generated-files.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0868 | :3 **A table on a spec page that code reads reaches a repository as a generated file, never a hand copy.** | FENCE-GENERATED, TABLE-INSTALL (part) | keep | The page's rule in one line; kit-specific. |  | |
| R0869 | :7 **One line directly under the table, ending in a block ID, names the file it becomes:** | factory check vault (reports; not a refusal) | keep | The mark's exact form; kit-specific. |  | |
| R0870 | :10 **The name is a plain file name ending `.json`, unique in the vault.** | factory check vault (reports); test (words): bin/tests/test_v17_7_tables.py | keep | Form of the mark's name. |  | |
| R0871 | :11 **The table is found by the mark,** | prose only | keep | Tells the vault a heading change does not move the table; kit fact. |  | |
| R0872 | :12 **A task that needs the file names the mark** | prose only | keep | The `tables:` field the planner sets; kit-specific. |  | |
| R0873 | :13 **`factory check vault` fails** | factory check vault (reports); listed tests match only the command name | keep | What the check fails on; read when it fails. |  | |
| R0874 | :18 **`factory table make <page>#^<id> --into <package folder>`** | TABLE-MAKE; tests hold the command | keep | The kit command and its output fields. |  | |
| R0875 | :22 **The canonical form:** | prose only | label | bold off: lead-in to a definition. | #16 bold density | |
| R0876 | :25 **It never defaults:** | prose only | keep | Command behaviour a vault writer needs to avoid a refusal. |  | |
| R0877 | :27 **It reads the page at the vault's head commit:** | TABLE-MAKE (part) | keep | A sequence: commit the page before `make`. |  | |
| R0878 | :29 **It writes only into a package folder whose cover letter does not exist yet,** | TABLE-MAKE | keep | A sequence the kit depends on: make the files before the cover letter. |  | |
| R0879 | :30 **Exit codes:** | prose only | label | bold off: lead-in to the exit codes. | #16 bold density | |
| R0880 | :34 **The planner makes the file while it writes the order;** | prose only; test (words): bin/tests/test_v17_7_make.py | keep | The planner's duty and its timing; no code checks it. |  | |
| R0881 | :35 **It travels with the tests order, once.** | prose only | keep | Sequence fact the trade relies on. |  | |
| R0882 | :37 **Nobody writes one by hand;** | TABLE-INSTALL (verifies the digest), FENCE-GENERATED (part) | keep | The page itself says no hook sees who runs `make`. |  | |
| R0883 | :42 **`factory table install <file in the package> <destination>`** | TABLE-INSTALL, SCAN-TABLE-INSTALL; tests hold the command | keep | The kit command. |  | |
| R0884 | :44 **The kit records each install** | TABLE-INSTALL (writes the record) | label | bold off: describes what the kit does. | #16 bold density | |
| R0885 | :47 **An installed file is closed to every agent:** | FENCE-GENERATED | to code | The fence refuses an edit, overwrite, move or delete of an installed file by any tool; the next sentence keeps the route. |  | |
| R0886 | :48 **A change is a letter to the vault.** | prose only; test (words): bin/tests/test_v17_7_tables.py | keep | The route a refused agent takes. |  | |
| R0887 | :49 **git's own writes** | prose only (test_upgrades.py holds the phrase) | label | bold off: emphasis inside the sentence that says where the fence stops. | #16 bold density | |
| R0888 | :54 **`factory table check <installed file>`** | tests hold the command | keep | The kit command. |  | |
| R0889 | :54 **untouched** | prose only | label | bold off: an output term; backticks if marked. | #16 bold density | |
| R0890 | :55 **from the spec** | prose only (tests hold the command's output 'from the spec: yes') | label | bold off: an output term. | #16 bold density | |
| R0891 | :56 **current** | prose only | label | bold off: an output term. | #16 bold density | |
| R0892 | :56 **installed** | prose only | label | bold off: an output term. | #16 bold density | |
| R0893 | :57 **Exit 0 when all but current hold;** | prose only | keep | Exit rule the inspector reads results by. |  | |
| R0894 | :60 **The inspector runs it** | prose only | keep | The inspector's duty and when; no code makes it run the check. |  | |
| R0895 | :61 `install` writes nowhere else, so a carried file lives in a repository; "installed: not asked" fails it. | test (words): bin/tests/test_review28_followup.py | keep | Held by its test. |  | |
| R0896 | :66 **A change to a marked table opens a task for every repository that holds its file,** | prose only | keep | Who opens that task is now the planner; 'the vault owes a new task' (line 58) is a correction. |  | |
| R0897 | :66 `factory check vault` fails a marked table whose digest differs from an installed copy's, naming each stale copy's repository, unless a task that is not done names the mark. | factory check vault (reports); test (words): bin/tests/test_v17_7_channel.py, test_v17_7_stale.py | keep | Held by its tests. |  | |

### `method/handoff.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0898 | :3 **A long-lived session is replaced between jobs, not made to carry its whole history.** | prose only | keep | The page's reason. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0899 | :9 **One line arrives in your session: "Write your handoff note now (at most N words), then stop."** | bin/fleetfresh.py LINE (the kit sends it); test (words): bin/tests/test_v17_8_fresh.py | keep | Kit fact. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0900 | :16 **Write it, then stop.** | prose only | keep | Sequence the fresh pass waits on. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0901 | :21 **What is in flight and only in your head:** | prose only | keep | What a note holds. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0902 | :21 **Never what a file already holds:** | prose only | keep | Foundations rule 6 applied. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0903 | :22 **It is replaced each time** | prose only | keep | Kit fact. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0904 | :24 **A trade:** | prose only | label | bold off: a type name leading its line. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0905 | :25 **The vault:** | prose only | label | bold off: a type name leading its line. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0906 | :25 **nothing that belongs in the vault.** | prose only; test (words): bin/tests/test_v17_8_fresh.py | keep | The vault's limit. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0907 | :27 **The inspector:** | prose only (tests match 'The inspector') | label | bold off: a type name leading its line. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0908 | :32 **`.factory/handoff.md` in your own directory,** | READ-HANDOFF (no other agent reads it); tests hold the path | keep | Kit path. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0909 | :32 **it is never committed** | the folder ignores itself (fleetfresh prepare_note); no hook refuses `git add -f` | keep | Kit fact. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |
| R0910 | :38 **Read your handoff note, if there is one, after its rules and before its inbox,** | prose only; test (words): bin/tests/test_v17_8_fresh.py, tests/test_agents.py | keep | Reading order. The page is moot as a whole: no type in the kit's roster is asked for a note any more (see corrections). |  | |

### `method/housekeeping.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0911 | :10 **At housekeeping, after your mailbox, before you register idle.** | prose only (tests match only 'housekeeping') | keep | Sequence: mailbox, housekeeping, idle; kit-specific. |  | |
| R0912 | :11 **one repository a housekeeping.** | HOUSEKEEP-START (one run open), FENCE-HOUSEKEEPER (writes only in the run's repository) | to code | The kit names one repository and the fence keeps the housekeeper in it; the tests listed match only 'housekeeping'. |  | |
| R0913 | :16 **One repository per spawn:** | prose only | keep | What the trade's brief carries; kit-specific (linter commands as a command). |  | |
| R0914 | :21 **Formatting, comments, documentation, and what the linter fixes. Nothing that changes behaviour, and never a test.** | FENCE-HOUSEKEEPER, GIT-HOUSEKEEPING-PATHS (part: tests, manifests, deletes) | keep | Code holds tests and deletes; 'nothing that changes behaviour' is judgement. |  | |
| R0915 | :27 **What it fixed:** | prose only | label | bold off: lead-in of a list item. | #16 bold density | |
| R0916 | :28 **Commit the rest as one commit whose message starts `housekeeping`,** | GIT-HOUSEKEEPING-MESSAGE, GIT-HOUSEKEEPING-DEADLINE (part) | keep | Hook forces the message prefix and the deadline; 'one commit, naming the paths' is the trade's. |  | |
| R0917 | :32 **What it filed:** | prose only | label | bold off: lead-in of a list item. | #16 bold density | |
| R0918 | :32 **Never fixed quietly.** | prose only | reason: a behaviour change needs an order and a test, and housekeeping has neither | Prose only; the reason tells the trade where the line is. |  | |
| R0919 | :33 **What it quarantined:** | prose only | label | bold off: lead-in of a list item. | #16 bold density | |
| R0920 | :33 **Nothing deleted, nothing rewritten.** | FENCE-HOUSEKEEPER (no delete); rewriting is not held | keep | Code covers the delete only. |  | |
| R0921 | :36 **Then record the run:** | prose only | label | bold off: lead-in to the command. | #16 bold density | |
| R0922 | :37 **The kit files each behaviour finding as a gap for the planner and each security finding as a gap escalated to the owner, shown on Health at once;** | housekeep.py files the gaps (forced) | keep | Tells the trade not to file them itself; kit fact. |  | |
| R0923 | :43 **A run not recorded within `housekeeping.minutes` is stopped:** | HOUSEKEEP-START (forced stash), GIT-HOUSEKEEPING-DEADLINE | keep | Kit behaviour that 'Don't restore the stash' depends on. |  | |
| R0924 | :49 **Give any output over `trade.log_lines` lines to your `log-reader`,** | prose only | reason: so a long log fills its context, not yours | Kit-specific (`trade.log_lines`, `log-reader`); the reason damps over-delegation (guidance 5). |  | |

### `method/how-the-factory-works.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R0925 | :3 **The shared rules for every agent in every factory.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | label | bold off: page lead-in. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #10 High flag: 'these two win' vs README and foundations | |
| R0926 | :10 **The owner and the design sessions** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_method_mail.py | label | keep bold: row header of a headerless table. |  | |
| R0927 | :10 **decisions. The only source of new work.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Role definition. |  | |
| R0928 | :10 **sends decisions and goals to the vault, and nothing that releases work.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Design sessions are outside the fence; prose only for what they send. |  | |
| R0929 | :11 **vault** | prose only | label | keep bold: row header. |  | |
| R0930 | :11 **keeps the spec** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Role definition; its '(v19.3)' tag goes (corrections). | #7 Medium: '(v19.3)' tag | |
| R0931 | :11 **It sets a state only on a report.** | prose only (test_v19_3_planner_pages.py holds it) | keep | The vault's limit on spec states; the scribe's marking is prose. | #7 Medium (same row) | |
| R0932 | :12 **planner** | prose only | label | keep bold: row header. |  | |
| R0933 | :12 **plans the board from the spec,** | test (words): tests/test_v19_3_planner_pages.py | keep | Role definition; its '(v19.3, ...)' tag goes. | #7 Medium: '(v19.3, method/planning.md)' tag | |
| R0934 | :12 **Writes the goals, the tasks with their requirements, and each task's work orders, numbered by the kit,** | BOARD-MAY (add goal/task/requirement/order are the planner's), CMD-ORDER; tests hold the words | keep | Code holds who may run each; 'word for word: translation, never authorship' is the planner's. |  | |
| R0935 | :13 **inspector** | prose only | label | keep bold: row header. |  | |
| R0936 | :13 **three triggers:** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_method_mail.py | label | bold off: lead-in to a list. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #16 bold density | |
| R0937 | :13 **It alone writes the conformance record, and only the inspector can call a task done.** | FENCE-LANES + FENCE-INSPECTOR-CONFORMANCE-LANE + FENCE-VAULT-CONFORMANCE, BOARD-MAY (rule); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Code holds it fully, but it is the inspector's role in the who-does-what table that every agent reads. |  | |
| R0938 | :13 **It never blocks a merge** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | No pre-merge hook exists; GIT-MERGE-TRIGGER makes a check after. A role limit, prose only. |  | |
| R0939 | :14 **trades** | prose only | label | keep bold: row header. |  | |
| R0940 | :14 **crew: the repositories it is responsible for,** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | label | keep bold: defines the term 'crew' at first use. |  | |
| R0941 | :14 **test-maker** | prose only | label | bold off: a subagent's name; backticks fit. | #16 bold density | |
| R0942 | :14 **implementation** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) (many tests match the word 'implementation') | label | bold off: a subagent's name. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #16 bold density | |
| R0943 | :14 **review** | prose only | label | bold off: a subagent's name. | #16 bold density | |
| R0944 | :14 **triage** | prose only | label | bold off: a subagent's name. | #16 bold density | |
| R0945 | :14 **Answer each other's questions directly** | BOARD-ANSWER (part: only the asked agent answers); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | reason: so a question between trades does not wait on the vault | Prose only for the routing; the reason says why it bypasses the vault. |  | |
| R0946 | :15 **millwright** | prose only | label | keep bold: row header. |  | |
| R0947 | :17 **How the spec, the board, requirements and tests are written is `method/spec-system.md`. What no change may break is `method/foundations.md`; how the factory works with the owner, design first and one letter a day, is `method/working-with-the-owner.md`.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); many tests hold the paths | label | bold off: a pointer to three pages, not a rule. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #16 bold density | |
| R0948 | :23 **The line is reversibility, not importance.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | The escalation line; no code can judge it. |  | |
| R0949 | :33 **An order is done when its trade has committed it green.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Wrong as worded: by BOARD-MOVES a green commit makes the order 'reported', and 'done' only on the inspector's `rule confirm` (see corrections). | #11 High flag: 'done' means two things | |
| R0950 | :34 **A task is done only when the inspector confirms it to the vault:** | BOARD-RULE, BOARD-SET (state worked out); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Kit fact; 'confirms it to the vault' is stale since the inspector rules on the board (see corrections). | #11 High flag (same passage) | |
| R0951 | :36 **Nobody re-verifies a commit before it merges;** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Damps over-verification (guidance 4 self-check note) and says who checks after. |  | |
| R0952 | :39 **Each piece of a task is two orders, tests then code.** | BOARD-ADD-ORDER (tests_and_code = two forces the pair); tests/test_agents.py | keep | The sequence every trade works to. |  | |
| R0953 | :40 **The code order opens only when the inspector has confirmed the tests order,** | BOARD-ADD-ORDER (linked pair), BOARD-MOVES (held while it comes after an order not done) | to code | The kit holds the code order until the tests order is done; the trade cannot pick it earlier. |  | |
| R0954 | :41 **Tests follow the spec:** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | label | bold off: lead-in to the `replaces:` rule. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #16 bold density | |
| R0955 | :45 **A subagent's work is not done when it reports.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | No code checks it; the trade's rule. |  | |
| R0956 | :45 **It is done when the trade has run the whole suite green, committed it, and the tree is clean.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Definition of a subagent's work done; no code checks it. |  | |
| R0957 | :46 **A dirty tree means someone's work is unfinished.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | The reason for R0956. |  | |
| R0958 | :49 **Green first,** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Points at testing.md; red means no commit. |  | |
| R0959 | :51 **Name the paths.** | SET-TRADE-DENY (part: `git commit -a/--all` as a prefix, trade only); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | reason: so nothing a subagent left in the tree rides along | Code catches only the prefix form; the reason covers the rest. |  | |
| R0960 | :52 **Commit on the branch the repository is on.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Prose only; says what to do instead of switching. |  | |
| R0961 | :53 **One literal `git` command per repository.** | FENCE-UNRESOLVED (SCAN-COMPUTED-PATH, SCAN-COMPUTED-NAME); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | to code | The fence refuses any git whose repository the text does not fix, which is every loop-built one; the sentence already says so. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. |  | |
| R0962 | :54 **Write only in your own crew's repositories.** | FENCE-LANES; test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_citations.py | to code | The fence refuses any write outside the trade's dir/also_dirs; keep the route ('Another trade's is a letter to its trade'). Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. |  | |
| R0963 | :55 **A diff that touches a `CLAUDE.md` may still be denied** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Fact about the permission classifier, beyond the kit's code. |  | |
| R0964 | :56 **That case is an `issues` letter asking `a rules edit`,** | FENCE-RULES-UPKEEP (the millwright's commit form); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | The route; kit-specific. |  | |
| R0965 | :61 **A command you are not allowed to run (an install, CI, anything as root) is a run request to the owner, never a script:** | FENCE-OUTSIDE-SESSION, MANAGED-FLEET-* (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Route for what an agent may not run; code holds only named commands. |  | |
| R0966 | :64 **The order is held on it until it has run.** | BOARD-MOVES (picked to held by `run`), BOARD-RUN | to code | The form itself holds the order; nothing for the agent to do. |  | |
| R0967 | :64 **The form checks it as the console does** | BOARD-RUN, FENCE-RUNS-VALIDATE, RUNREQ-* | to code | The form refuses an invalid request with its fix; a request goes by the form, so the Write/Bash note is the code's business. |  | |
| R0968 | :66 **Every request gets a number, `R-57`, the first time the owner's console sees it:** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | How to name a request in letters; kit-specific. |  | |
| R0969 | :67 **A request that replaces a waiting one names it in `--refiles`** | RUNREQ-REFILES-AFTER, FENCE-RUNS-NOTE (part) | keep | Code validates the name and notes a second request; using --refiles is the agent's. |  | |
| R0970 | :72 **Anything reversible inside your own lane.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | The decide-yourself line. |  | |
| R0971 | :72 **Do not ask.** | prose only | reason: a question stops the agent who must answer it | Short imperative with no why; the reason helps the model judge the edge cases. |  | |
| R0972 | :77 **Changing a shared contract. Anything that could put personal data in git or expose it. Anything irreversible. A spec that contradicts the code or itself.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_method_mail.py | keep | The parking list; judgement, no code. |  | |
| R0973 | :80 **Write one letter to the vault with the options and your default, then take your next job. Do not wait.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_agents.py | keep | Route and its no-wait rule; the next line's 'to him' is a correction. | #8 Medium: 'to him' (line 81) | |
| R0974 | :83 **A trade with an order held** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | label | bold off: lead-in to a list; its '(v18.5; ...)' tag goes. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. | #7 Medium: '(v18.5; ...)' tag | |
| R0975 | :85 **Ask first.** | prose only | keep | Step with its action; no code makes the agent file holds together. |  | |
| R0976 | :86 Then start the part that needs none of them. | test (words): bin/tests/test_v18_5_held_orders.py | keep | Held by its test. |  | |
| R0977 | :87 **Park clean.** | prose only | keep | Step; no code checks the tree at a hold. |  | |
| R0978 | :87 Its unfinished work stays where your own way of working keeps it apart, and the form's `--where` says where it stopped. | test (words): bin/tests/test_v18_5_held_orders.py | keep | Held by its test. |  | |
| R0979 | :89 **Never wait on a hold.** | DRAIN-PICKED-ORDER, LOOP-CLEAR, BOARD-ONE-A-SESSION (part); test (words): bin/tests/test_v18_5_held_orders.py | keep | The stop hook and the clear enforce the ending, but 'file its form and stop' is the agent's. |  | |
| R0980 | :90 An order whose hold has lifted comes before starting a new one. | test (words): bin/tests/test_v18_5_held_orders.py | keep | Held by its test; the job list ranks it. |  | |
| R0981 | :94 **Allowed: one letter to the vault saying why, then take the next job.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Route, with its reason (a contractor that hears its own appeals). |  | |
| R0982 | :99 **A coordination round happens only when a shared contract changes shape.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Judgement; no code. |  | |
| R0983 | :104 **Write only what carries no status: a status is a form (`method/the-loop.md`). No acknowledgements, no status updates, no thanks. 400 words at most.** | FENCE-STATUS-LETTER (part: Write tool, typed status lines); the 400-word cap is held by no hook (enforce.md 20); tests/test_v19_2_pages.py | keep | Code holds only typed status lines; acknowledgements and length are prose. The cap could become a fence check on new letters. |  | |
| R0984 | :107 **The file is the record; the poke is the delivery.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests/test_agents.py | keep | Kit fact; the claim after it ('nothing produces its next turn except the poke') looks stale (see corrections). |  | |
| R0985 | :109 **One poke per inbox you file into.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Prose only. |  | |
| R0986 | :111 **Mail goes to the agent: a trade, the vault, the inspector.** | prose only (tests hold the phrase) | keep | Who has a mailbox; a subagent has none. |  | |
| R0987 | :111 **Handling a letter means moving it to `handled/` and nothing else.** | FENCE-HANDLED-MOVES, FENCE-LETTER-KEPT (part: deletes not held, enforce.md 20); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Code holds moves and edits, not deletes. |  | |
| R0988 | :113 **Where a letter and its poke differ, the letter governs.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Precedence rule; no code. |  | |
| R0989 | :115 **A letter about a task carries its ID in the filename, and a work order's number after it:** | FENCE-LETTER-SENDER (part: the sender only); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Name form; the task and order parts are prose. |  | |
| R0990 | :116 **A letter about neither carries neither, and never a made-up one.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Prose only. |  | |
| R0991 | :119 **A changed request supersedes; it is not resent.** | FENCE-LETTER-KEPT (part: no edit; deletes not held); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Code keeps the earlier letter from edits only. |  | |
| R0992 | :126 **Agents never edit the kit.** | FENCE-FILES, FENCE-LANES (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Code holds installed hooks and lanes; the installed pages' coverage is not shown in enforce.md. |  | |
| R0993 | :127 **A problem with any of them is a letter to the factory's `issues` mailbox asking `a fix in the kit`** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); tests hold the words | keep | The route; kit-specific. |  | |
| R0994 | :130 **Installing is the owner's,** | MANAGED-FLEET-DENY, MANAGED-FLEET-REGEX, CMD-OWNER-ONLY (part, [text]); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Code holds the named commands; other routes stay prose. |  | |
| R0995 | :130 **No agent stops, starts or reconfigures the factory.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned); no code: `factory up/down/restart` are unguarded (enforce.md 20) | new hook | No exceptions for an agent; add up, down and restart to CMD-OWNER-ONLY's list or the managed deny. Bold off or removal needs a REMOVED entry in tests/test_v19_2_pages.py. |  | |
| R0996 | :135 **An agent's `CLAUDE.md` is one line importing its overlay; the overlay's first line imports its type's charter from the kit.** | FENCE-IMPORT-LINE (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Kit layout fact. |  | |
| R0997 | :140 **Updating an overlay or a charter updates the agent at its next restart. Until then the running session obeys the old page, and nothing tells it.** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Kit fact with the action that follows (name the agent to the vault). |  | |
| R0998 | :144 **No agent edits its own rules.** | FENCE-FILES, FENCE-OWN-ROOT, FENCE-IMPORT-LINE (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Foundations rule 2 restated where agents read it; code holds part. |  | |
| R0999 | :145 **A component's `CLAUDE.md` is not where its rules live:** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Contradicted by code-style.md:3 (corrections). | #13 Medium flag | |
| R1000 | :147 **A space in an import path does not resolve, silently** | test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Kit fact with its reason. |  | |
| R1001 | :152 **The spec is the target, written as the finished system's manual;** | FENCE-LANES (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | 'Only the vault edits it' needs the scribe and the planner's board writes named (cf. the audit's spec-system note). | cf. #12 Medium flag: 'Only the vault edits the vault' | |
| R1002 | :153 **A section is built when the inspector confirms it,** | BOARD-RULE (part); test (words): tests/fixtures/v19_1_bold.json via tests/test_v19_2_pages.py (bold pinned) | keep | Kit fact; the scribe marks built on the confirmation. |  | |

### `method/inspection.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1003 | :3 **How the inspector works each kind of order, from what its subagents return.** | test (words): test_v19_1_status.py, test_upgrades.py | label | bold off: the page's one-line summary in its lead quote, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1004 | :6 **In its own session the inspector briefs, reads what came back and rules.** | READ-INSPECTOR-OWN; test (words): test_v19_1_status.py, run_suite.py, test_upgrades.py | keep | States the inspector's role; READ-INSPECTOR-OWN holds the next sentence's no-crew-reads ([text] for Bash), not the briefing-and-ruling division. |  | |
| R1005 | :7 **A subagent returns findings, never a ruling, and no subagent runs `factory board rule`.** | FENCE-INSPECTOR-SUBAGENT, BOARD-MAY; test (words): test_review43_set.py, test_agents.py | keep | The second half (no subagent runs `board rule`) is held by FENCE-INSPECTOR-SUBAGENT ([text]); "findings, never a ruling" is the brief-writer's rule and stays. |  | |
| R1006 | :19 **Brief the `test-inspector`** | test (words): test_v19_4_inspector.py, test_v19_6_effort.py, run_suite.py, test_v19_4_models_table.py, test_v19_4_release.py | keep | Step head naming the kit's subagent and what it is given; the sequence is kit-specific. |  | |
| R1007 | :21 **Rule from what it returns.** | BOARD-RULE | keep | Step head of the kit's rule sequence; BOARD-RULE holds only the verdict form. |  | |
| R1008 | :23 **A requirement it says can't be tested as written is not accepted:** | prose only | keep | Kit sequence: deny and tell the vault; the following words say what to do. |  | |
| R1009 | :24 **Record the commit you confirmed in the conformance note: from then on those tests are frozen.** | BOARD-RULE; test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | BOARD-RULE forces the freeze itself; recording the commit in the conformance note is the inspector's write and stays. |  | |
| R1010 | :31 **None of the task's requirements is still on the pending list.** | test (words): test_vaultnotes.py, v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | Kit-specific precondition (pending list) for a code order; no code refuses a confirm while an ID is listed. |  | |
| R1011 | :33 **Brief the `test-runner`** | test (words): test_v19_4_inspection.py | keep | Step head naming the kit's subagent. |  | |
| R1012 | :34 **a frozen test that changed fails the task,** | BOARD-DONE; test (words): test_review28_followup.py | keep | BOARD-DONE refuses a done whose --test map moves a frozen test, but not an edit of a frozen test's file; the diff check stays the inspector's. |  | |
| R1013 | :36 **Brief one `code-checker` for each requirement of the order,** | test (words): test_v19_4_inspector.py, run_suite.py, test_v19_4_models_table.py, test_v19_4_release.py | keep | Kit-specific: one code-checker per requirement, each a clean start. |  | |
| R1014 | :36 **Code doing something the sections don't explain is drift:** | prose only | keep | Defines drift and says to report it; kit term used on other pages. |  | |
| R1015 | :38 **Run `factory table check` on each generated file its orders carried** | test (words): test_v17_7_check.py, test_v17_7_tables.py, v18_1_bold.json, v19_1_bold.json, test_upgrades.py +1 more | keep | Kit command and when to run it. |  | |
| R1016 | :38 md`), as on one a tests commit holds: a mismatch, a file not installed by the command, or "installed: not asked", fails the task; quote its lines. | test (words): test_review28.py, test_v17_7_check.py | keep | The plain words a test holds: what fails the task on a generated file; kit-specific. |  | |
| R1017 | :41 **Then rule: confirm, or `deny --failed` with each requirement that failed and why.** | BOARD-RULE | keep | BOARD-RULE refuses a deny without --failed, but not the choice; step stays. |  | |
| R1018 | :42 **On done, close each requirement in its `replaces:`** | test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | Kit sequence; "its own task's note" reads as the board task note, which FENCE-BOARD-RECORD shuts: say "conformance note" (see corrections). |  | |
| R1019 | :47 **A check order covers requirements recorded as already met,** | test (words): test_vaultnotes.py, test_agents.py | label | bold off: a definition lead for the section, the steps below carry the rules. | #16 bold on nearly every sentence (flag, no edit) | |
| R1020 | :49 **Brief one `code-checker` for each requirement, with its `met::` place,** | test (words): test_v19_4_inspector.py, run_suite.py, test_v19_4_inspection.py, test_v19_4_models_table.py, test_v19_4_release.py | keep | Kit sequence with the `met::` field. |  | |
| R1021 | :50 **Rule: confirm only if each meets its requirement there.** | BOARD-RULE; test (words): test_v19_4_inspection.py | keep | The confirm condition is the inspector's judgement; BOARD-RULE holds only the verdict form. |  | |
| R1022 | :55 **A merge order names a repository and its newest commit;** | LOOP-MERGE-ORDERS | label | bold off: defines a merge order; LOOP-MERGE-ORDERS makes it. | #16 bold on nearly every sentence (flag, no edit) | |
| R1023 | :58 **Brief the `test-runner`** | test (words): test_v19_4_inspection.py | keep | Step head naming the kit's subagent. |  | |
| R1024 | :60 **A requirement on its pending list is not built yet and cannot break; a listed test that passes, or a listed ID with no test, is a red suite: report it.** | test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | keep | Kit-specific reading of the pending list on a merge. |  | |
| R1025 | :62 **Write every requirement's row as it now stands, `failing` or `passing`, at that commit:** | test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | Kit-specific conformance row update. |  | |
| R1026 | :62 **tell the vault** | test (words): v18_1_bold.json, v19_1_bold.json, test_agents.py, test_v18_2_pages.py, test_v19_4_inspection.py | keep | Fragment of the step; who to tell is kit-specific. |  | |
| R1027 | :64 **A test with no requirement tag shouldn't exist:** | test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | Kit rule: every test carries a requirement tag. |  | |
| R1028 | :64 **A merge tied to no task is drift:** | test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | Defines merge drift and the report; kit-specific. |  | |
| R1029 | :67 **Run `factory check citations` with these readings:** | test (words): test_read_fence.py, test_v19_4_inspector.py, v18_1_bold.json, v19_1_bold.json, test_agents.py +2 more | keep | Kit command and its reading. |  | |
| R1030 | :69 **Record the commit you checked: `factory board checked <wo> <commit>`.** | BOARD-CHECKED, DRAIN-PICKED-ORDER | keep | BOARD-CHECKED checks the commit and the drain asks for `checked`/`stuck`, but the command is still the step the inspector runs. |  | |
| R1031 | :74 **Every run is in a throwaway copy of the repository, never in the repository itself,** | FENCE-INSPECTOR-SUBAGENT | keep | The fence keeps the test-runner's writes to temp/scratchpad by command text only; a suite run inside the repository is not caught. Reason already given. |  | |
| R1032 | :75 **the command and the commit are recorded.** | prose only | keep | Prose only; the run record is the inspector's. |  | |

### `method/may-do-without-asking.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1033 | :3 **If an action is on this page or your project's, do it and say so in your next letter. Don't ask.** | prose only | keep | The page's operating rule; its reason follows on line 8. |  | |
| R1034 | :3 **If > it isn't on either, apply the rule in `how-the-factory-works.md`:** | test (words): test_v17_9_replace.py, test_v18_5_held_orders.py, test_drain_inbox.py, test_method_mail.py | keep | Pointer to the reversibility rule. |  | |
| R1035 | :5 **Only the list at the bottom waits > for the owner.** | prose only | keep | Says the bottom list is exhaustive. |  | |
| R1036 | :8 **An agent that can look the answer up stops guessing, and guesses are what reach the owner.** | prose only | label | bold off: it is the reason for the page, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1037 | :15 **Commit in your own repository** | FENCE-LANES, SET-TRADE-ALLOW, SET-TRADE-DENY | label | bold off: table action cell; the limit column holds the rules. | #16 bold on nearly every sentence (flag, no edit) | |
| R1038 | :15 **It is also an obligation:** | prose only | label | bold off: lead-in to "a subagent's work is done only once its trade has committed it green". | #16 bold on nearly every sentence (flag, no edit) | |
| R1039 | :15 **A diff that touches a `CLAUDE.md` may still be denied by the permission classifier: that one is an `issues` letter asking `a rules edit`** | test (words): run_suite.py, v19_1_bold.json, test_agents.py, test_factory_mcp.py, test_method_mail.py +1 more | keep | Kit-specific: the classifier refusal and the `a rules edit` route. |  | |
| R1040 | :16 **Rename, move or create a file inside your own lane** | FENCE-LANES | label | bold off: table action cell; FENCE-LANES decides the lane, as the cell says. | #16 bold on nearly every sentence (flag, no edit) | |
| R1041 | :17 **Re-point your import at a page that was renamed** | FENCE-IMPORT-LINE | label | bold off: table action cell. The row itself is wrong: FENCE-IMPORT-LINE refuses any change at or above the import line (see corrections). | #16 bold on nearly every sentence (flag, no edit) | |
| R1042 | :17 **not a rule change:** | test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_v19_4_inspection.py | label | bold off: lead-in. Pinned in v19_1_bold.json: needs a REMOVED entry. | #16 bold on nearly every sentence (flag, no edit) | |
| R1043 | :18 **Install a declared dependency into your own environment** | prose only | label | bold off: table action cell. | #16 bold on nearly every sentence (flag, no edit) | |
| R1044 | :19 **Read anything** | prose only | label | bold off: table action cell. | #16 bold on nearly every sentence (flag, no edit) | |
| R1045 | :19 **A trade reads its own overlay and no other's; the vault reads no repository's code** | READ-TRADE-OVERLAY, READ-VAULT-CODE-BLIND | keep | The read hook holds both for tools; for Bash only by command text ([text]), so the line stays. |  | |
| R1046 | :20 **Brief a subagent** | SET-TRADE-ALLOW | label | bold off: table action cell. | #16 bold on nearly every sentence (flag, no edit) | |
| R1047 | :20 **Each has a named `Agent(...)` allow rule in your settings, so the spawn prompts no one** | SET-TRADE-ALLOW | to code | SET-TRADE-ALLOW pre-allows each named subagent; the sentence describes settings the trade need not know. |  | |
| R1048 | :21 **Take the default you named in a letter** | prose only | label | bold off: table action cell. | #16 bold on nearly every sentence (flag, no edit) | |
| R1049 | :22 **Write a letter to the factory's `issues` mailbox** | FENCE-OTHER-MAILBOX-NEW-ONLY | label | bold off: table action cell. | #16 bold on nearly every sentence (flag, no edit) | |
| R1050 | :23 **File a run request** | FENCE-RUNS-FILE, RUNREQ-MILLWRIGHT, BOARD-RUN; test (words): test_v19_2_review44_second.py | label | bold off: table action cell; who may file is held by FENCE-RUNS-FILE and RUNREQ-MILLWRIGHT. | #16 bold on nearly every sentence (flag, no edit) | |
| R1051 | :27 **`sudo`, `chattr`** | FENCE-OWNER-SHELL-DROP | new hook | No exception for any agent: the fence could refuse sudo/chattr/doas/su as a command word in any Bash; today it refuses sudo only beside a factory command. |  | |
| R1052 | :28 **The write fence:** | FENCE-FILES | keep | List is "only these": an item removed would read as allowed. FENCE-FILES holds the writes, not a proposal to widen. |  | |
| R1053 | :29 **Every agent's settings, through `factory.toml` and `factory apply settings`** | FENCE-FILES, MANAGED-FLEET-DENY, MANAGED-FLEET-REGEX; test (words): test_factory_cli.py, test_factory_up.py, test_fleet_agent.py, test_fleet_ops.py, test_fleetcheck.py +29 more | keep | Fully held in code for writes, but the list says "only these", so the item stays; drop the "(since v17.5 ...)" tag. | #7 version tags (patch drops "since v17.5") | |
| R1054 | :30 **The kit:** | MANAGED-FLEET-DENY, CMD-OWNER-ONLY | keep | Kit fact; but "every `factory` command" contradicts the board/check/table/housekeep commands agents run (see corrections). |  | |
| R1055 | :31 **Anything irreversible** | test (words): v19_1_bold.json, test_method_mail.py | keep | The escalation test; prose only. |  | |
| R1056 | :33 **Whether something is worth building at all** | test (words): test_method_mail.py | keep | Prose only; the owner's call. |  | |
| R1057 | :34 **Deleting an environment or a mailbox** | FENCE-BROADCAST-NO-DELETE | keep | Only the broadcast delete is held in code; an environment or own mailbox delete is not. |  | |
| R1058 | :36 **Something not on either list is reversible by default.** | prose only | keep | Default for anything unlisted. |  | |

### `method/naming.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1059 | :3 **This page names agents, repositories, sessions, environments and mailboxes.** | test (words): test_citations.py | label | bold off: page summary lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1060 | :8 **Every name an agent has derives from one stem:** | prose only | keep | Kit fact the namespaces below depend on. |  | |
| R1061 | :14 **conda environment** | test (words): test_fleet_agent.py | label | bold off: table cell term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1062 | :14 **`<prefix><stem>`** | prose only | label | bold off: table cell value; code font marks it. | #16 bold on nearly every sentence (flag, no edit) | |
| R1063 | :14 **An agent with no code has no environment,** | prose only | keep | Kit fact. |  | |
| R1064 | :15 **A lane never covers another agent's repository:** | prose only | keep | `factory new` refuses an overlapping lane (bin/fleetagent.py:325-328), but a hand edit of factory.toml is not checked; no enforce ID. |  | |
| R1065 | :17 **A stem is short:** | prose only | label | bold off: lead-in; the pattern is checked by `factory new` and config load (fleetagent.py:310, factory_config.py:576). | #16 bold on nearly every sentence (flag, no edit) | |
| R1066 | :20 **Code is out of scope.** | prose only | label | bold off: a scope note, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1067 | :23 **New agents get their names from `factory new`,** | CMD-OWNER-ONLY; test (words): test_upgrades.py | keep | Kit fact: `factory new` is the owner's and checks every namespace. |  | |
| R1068 | :28 **Every new environment is created at the factory's floor, `naming.python`.** | prose only | keep | Kit setting `naming.python`. |  | |
| R1069 | :31 **Each repository's declaration states its own Python version beside its dependencies,** | prose only | keep | Reason already given. |  | |
| R1070 | :34 **The kit's own tools are separate.** | prose only | keep | Kit fact. |  | |
| R1071 | :39 **A rename is one planned move, not a drift.** | prose only | keep | Sequence for a rename; prose only. |  | |
| R1072 | :41 **Mailboxes move with their contents, counted on both sides.** | prose only | keep | Prose only. |  | |

### `method/planning.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1073 | :3 **How the planner turns the spec into the board: its jobs, the four questions for a phase, the orders for a task, and the gaps it files for what it cannot plan.** | prose only | label | bold off: page summary lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1074 | :9 **The kit starts the planner fresh for one job on its list, `factory board jobs <planner>`, and stops it once that job's work is filed and it registers idle.** | BOARD-IDLE; test (words): test_agents.py, test_v19_2_pages.py | keep | Kit fact: the planner's job list and its end; BOARD-IDLE only refuses idle with an order open. |  | |
| R1075 | :14 **spec** | prose only | label | bold off: table cell job name. | #16 bold on nearly every sentence (flag, no edit) | |
| R1076 | :15 **orders** | prose only | label | bold off: table cell job name. | #16 bold on nearly every sentence (flag, no edit) | |
| R1077 | :16 **phase** | prose only | label | bold off: table cell job name. | #16 bold on nearly every sentence (flag, no edit) | |
| R1078 | :17 **stuck** | prose only | label | bold off: table cell job name. | #16 bold on nearly every sentence (flag, no edit) | |
| R1079 | :19 **A spec job plans the phases it touches,** | prose only | keep | Kit fact: what a spec job covers. |  | |
| R1080 | :19 **a phase job plans its one phase** | prose only | keep | Kit fact: what a phase job covers. |  | |
| R1081 | :19 **An orders job writes one task's orders** | prose only | keep | Kit fact: what an orders job covers. |  | |
| R1082 | :20 **A stuck job writes the stuck order's replacement** | BOARD-WITHDRAW | keep | BOARD-WITHDRAW refuses a withdraw without a replacement; writing the replacement is the planner's. |  | |
| R1083 | :24 **End every job the same way:** | BOARD-IDLE | label | bold off: lead-in; the sequence after it (file, gap, idle) is the rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1084 | :25 **A session that files nothing is counted** | prose only | keep | The consequence that gives the reason for filing. |  | |
| R1085 | :29 **For a phase the owner has set, ask four questions in order. Each "no" is a gap (Filing a gap) that says what is missing and where you looked; stop at the first "no" for that part of the phase.** | prose only | keep | Kit procedure with a real order (stop at the first "no"). |  | |
| R1086 | :32 **Is the scope defined?** | prose only | label | keep bold: one of the four questions the procedure names. |  | |
| R1087 | :33 **Only when both find none, file one `scope` gap** | BOARD-GAP | keep | Kit sequence: second-reader before a scope gap. |  | |
| R1088 | :35 **Is there enough to write the goals?** | BOARD-ADD-IDS | label | keep bold: one of the four questions. |  | |
| R1089 | :38 **Is there enough to write each goal's tasks?** | BOARD-ADD-IDS | label | keep bold: one of the four questions. |  | |
| R1090 | :40 **word for word from the spec** | BOARD-ADD-IDS; test (words): test_agents.py | reason: so the inspector checks the words the spec holds | BOARD-ADD-IDS holds the sentence's form, not its wording. |  | |
| R1091 | :42 **Work orders wait** | prose only | keep | Kit sequence: orders wait for the orders job. |  | |
| R1092 | :44 **Never reword the spec, decide a gap, set a phase or change a phase's order.** | FENCE-LANES, BOARD-MAY | keep | Lanes keep the planner out of Specs/ and board.may has no `add phase`/`sign`, but deciding or closing a gap and `set` are in its list; reason already given. |  | |
| R1093 | :45 **A goal or task that exists is changed only where the spec changed under it:** | BOARD-EDIT | keep | BOARD-EDIT holds the form of an edit, not which lines may change. |  | |
| R1094 | :47 **A spec commit that carries no list of changes:** | prose only | label | bold off: lead-in of a case. | #16 bold on nearly every sentence (flag, no edit) | |
| R1095 | :51 **Have `code-scout` read where the task lands in the code, then take each requirement through the table, in order:** | prose only | keep | Kit sequence through the table. |  | |
| R1096 | :60 **Each piece is a tests order and a code order:** | BOARD-ADD-ORDER; test (words): test_agents.py | keep | BOARD-ADD-ORDER forces the pair (tests_and_code "two"); the line tells the planner the one command that does it. |  | |
| R1097 | :62 **What you found in the code goes in the order's `--text`,** | BOARD-TEXT-WORDS | keep | BOARD-TEXT-WORDS holds the length only; where the finding goes is the rule. |  | |
| R1098 | :63 **Never in a letter.** | prose only | keep | Prose only; reason given in the sentence before. |  | |
| R1099 | :64 **Every requirement of the task is covered by exactly one order, or recorded as already true.** | prose only | keep | The unplanned board's coverage rows report a miss; nothing refuses it. |  | |
| R1100 | :66 **A budget:** | prose only | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1101 | :66 order_budget` names a kind of order, split an order you expect to exceed it. | test (words): test_v19_3_orders.py | keep | Plain words a test holds; kit setting. |  | |
| R1102 | :68 **`order-writer` drafts; you check each draft against the table before you file it.** | test (words): test_v19_3_planner_config.py, run_suite.py | keep | Kit sequence with a named subagent. |  | |
| R1103 | :72 **A gap is anything a trade would have to ask about or guess:** | prose only | keep | The definition the planner files by. |  | |
| R1104 | :77 **Its level** | BOARD-GAP | label | bold off: list term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1105 | :78 **Its kind** | BOARD-GAP | label | bold off: list term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1106 | :79 **What it holds:** | prose only | label | bold off: list term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1107 | :80 **Who has it is worked out by the kit:** | prose only | label | bold off: lead-in of a kit fact. | #16 bold on nearly every sentence (flag, no edit) | |
| R1108 | :82 **A gap closes** | BOARD-GAP; test (words): test_v19_3_unplanned.py, test_v19_3_k9_pages.py | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1109 | :82 **A goal opens only when it has no open gap at goal or task level.** | BOARD-OPENING | to code | BOARD-OPENING refuses opening a goal or task a gap holds, and the planner opens no goal; working-with-the-owner.md states it for readers. |  | |
| R1110 | :87 **You keep the plan and the answers; your subagents read, and start clean.** | prose only | keep | Division of work between planner and subagents. |  | |
| R1111 | :99 **A subagent's answer is a claim until you check it.** | prose only | keep | Checking a subagent's return, not the planner's own work; PB's self-check note does not cover it. |  | |
| R1112 | :99 **A gap for "not found" is filed only after `second-reader` agrees.** | test (words): test_review27.py, test_v17_6_subagents.py, test_read_fence.py, test_v19_3_planner_config.py, run_suite.py +1 more | keep | Kit sequence: second-reader before a "not found" gap. |  | |

### `method/spec-system.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1113 | :3 **How a factory's vault writes what it is aiming at and how it gets there.** | test (words): v18_1_bold.json | label | bold off: page summary lead. Pinned in v18_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1114 | :11 **Everything marked done is provable by tests or the vault check at any moment.** | test (words): v18_1_bold.json, test_method_mail.py | keep | The page's principle. |  | |
| R1115 | :32 **Where each note lives: `method/vault-layout.md`.** | test (words): test_v18_5_carried.py, v18_1_bold.json, test_agents.py, test_method_mail.py, test_upgrades.py +1 more | label | bold off: pointer. Pinned in v18_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1116 | :32 **Generated files: `method/generated-files.md`.** | test (words): test_review28.py, test_review28_followup.py, test_v17_7_install.py, test_v17_7_make.py, test_v17_7_tables.py +3 more | label | bold off: pointer. Pinned in v18_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1117 | :34 **Only the vault edits the vault, and only on a decision from the owner or a design session.** | FENCE-LANES, FENCE-BOARD-RECORD, FENCE-VAULT-CONFORMANCE, FENCE-INSPECTOR-CONFORMANCE-LANE; test (words): v18_1_bold.json, test_method_mail.py | keep | Lanes hold the writes; but the sentence omits the planner's and the kit's `factory board` writes (see corrections). | #12 only the vault edits the vault (flag) | |
| R1118 | :36 **Who reads what:** | READ-TRADE-OVERLAY; test (words): v18_1_bold.json | label | bold off: lead-in. Only the overlay part is held (READ-TRADE-OVERLAY); Design/ and the millwright's vault reads are prose. | #16 bold on nearly every sentence (flag, no edit) | |
| R1119 | :39 **Git is the history:** | test (words): v18_1_bold.json | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1120 | :43 **The spec describes the finished system in the present tense,** | test (words): v18_1_bold.json, test_method_mail.py | keep | Kit writing rule for the spec. |  | |
| R1121 | :45 **One capability per page, one fact in one place.** | test (words): v18_1_bold.json | keep | Kit writing rule. |  | |
| R1122 | :47 **purpose** | prose only | label | bold off: term in a list sentence. | #16 bold on nearly every sentence (flag, no edit) | |
| R1123 | :47 **how it works** | test (words): v18_1_bold.json | label | bold off: term in a list sentence. | #16 bold on nearly every sentence (flag, no edit) | |
| R1124 | :47 **interfaces** | prose only | label | bold off: term in a list sentence. | #16 bold on nearly every sentence (flag, no edit) | |
| R1125 | :48 **operating it** | test (words): v18_1_bold.json | label | bold off: term in a list sentence. | #16 bold on nearly every sentence (flag, no edit) | |
| R1126 | :48 **failure and recovery** | test (words): v18_1_bold.json | label | bold off: term in a list sentence. | #16 bold on nearly every sentence (flag, no edit) | |
| R1127 | :51 **Every section carries a state line under its heading, ending in a block ID:** | test (words): v18_1_bold.json | keep | Kit fact: state lines are read by the kit and the check. |  | |
| R1128 | :63 **`state:: planned`** | test (words): test_fleetcheck_everyday.py, test_fleetcheck_ready.py, test_v17_7_tables.py, test_v18_5_carried.py, test_v19_3_change_orders.py +5 more | label | bold off: code term; code font marks it. | #16 bold on nearly every sentence (flag, no edit) | |
| R1129 | :63 **It is written exactly as if built.** | test (words): v18_1_bold.json | reason: so marking it built changes only its state line | Non-obvious rule; the reason lets it generalise. |  | |
| R1130 | :64 **`state:: built`** | test (words): test_fleetcheck.py, test_v18_5_carried.py, test_v19_3_change_orders.py, v18_1_bold.json, test_method_mail.py | label | bold off: code term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1131 | :64 **Built text is always true of the code.** | test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py | keep | Core invariant of the spec. |  | |
| R1132 | :65 **`state:: pending`** | test (words): test_v19_3_review45_third.py, v18_1_bold.json | label | bold off: code term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1133 | :65 **the change goes in a `> [!pending]` callout naming its change order,** | SPEC-APPLY; test (words): test_v19_3_change_orders.py, test_v19_3_review45_third.py, test_method_mail.py, test_v19_3_review45_third_pages.py | keep | `factory spec apply` writes the callout; the vault must still know the form. |  | |
| R1134 | :67 **Links point at block IDs, not headings:** | test (words): v18_1_bold.json | reason: a heading can be reworded without breaking them | Kit rule; reason missing. |  | |
| R1135 | :68 **The spec explains how; a decision note in `Decisions/` explains why.** | test (words): v18_1_bold.json, test_method_mail.py | keep | Where how and why live. |  | |
| R1136 | :69 **A factory upgrade is a decision note** | test (words): v18_1_bold.json, v18_2_vault_bold.json, v19_1_bold.json, test_agents.py, test_method_mail.py | keep | Kit fact: `factory apply` sends the line. |  | |
| R1137 | :74 **A requirement lives under its section:** | CAP-REQFORM, SPEC-APPLY | keep | CAP-REQFORM refuses a new or changed one out of form at commit; the vault needs the form to write it. |  | |
| R1138 | :75 **"When <condition>, the <thing> shall <result>"** | CAP-REQFORM; test (words): test_v19_3_requirement_form.py, test_v19_3_review45_third.py | keep | The form itself, which the vault writes; CAP-REQFORM checks it. |  | |
| R1139 | :83 **The kit checks each requirement a change adds or changes,** | CAP-REQFORM | to code | Describes CAP-REQFORM's check, which refuses at commit with its own message. |  | |
| R1140 | :84 **one that exists is only warned about.** | CAP-REQFORM; test (words): test_v19_3_requirement_form.py | to code | Same sentence: CAP-REQFORM only warns on an unchanged one. |  | |
| R1141 | :84 **The spec changes by change order:** | SPEC-APPLY; test (words): test_v19_3_change_orders.py, test_v19_3_review45_third.py | keep | Pointer and the rule that the spec changes only by change order. |  | |
| R1142 | :86 **Write for Obsidian's core features,** | test (words): v18_1_bold.json | reason: so the vault opens in any Obsidian without setup | Kit rule; reason missing. |  | |
| R1143 | :87 **Filenames are titles;** | test (words): v18_1_bold.json | keep | Kit naming rule. |  | |
| R1144 | :88 **Every page has `type` and `tags` properties,** | test (words): v18_1_bold.json | keep | Kit fact the views read. |  | |
| R1145 | :93 **A requirement is one sentence with one ID, testable as written, and names the section it proves.** | BOARD-ADD-IDS; test (words): v18_1_bold.json, test_upgrades.py | keep | BOARD-ADD-IDS holds one sentence and the ID form; "testable as written" is the planner's judgement. |  | |
| R1146 | :96 **Every requirement becomes a test, tagged with its ID.** | BOARD-DONE; test (words): v18_1_bold.json | keep | BOARD-DONE needs --test per requirement on a tests order only. |  | |
| R1147 | :104 **Tests come first,** | BOARD-ADD-ORDER, BOARD-MOVES; test (words): v18_1_bold.json | keep | Order sequence is forced; "each failing on the current code" is the test-maker's. |  | |
| R1148 | :106 **A requirement the code already meets** | test (words): v18_1_bold.json, v19_1_bold.json | keep | Kit marker. |  | |
| R1149 | :108 **A test that needs root, a network or real data** | test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | keep | Kit marker and field. |  | |
| R1150 | :110 **A vault chore's requirement names the vault check, not a test:** | test (words): v18_1_bold.json | keep | Kit field `check:: vault`. |  | |
| R1151 | :113 **The inspector accepts the tests commit, and the tests are frozen:** | BOARD-RULE, BOARD-DONE; test (words): v18_1_bold.json, test_upgrades.py, test_v19_changelog.py | keep | BOARD-RULE freezes on confirm; editing a frozen test's file is not refused in code. |  | |
| R1152 | :114 **Frozen is checked by the inspector's diff** | BOARD-DONE; test (words): test_v19_1_status.py, v18_1_bold.json, test_upgrades.py | keep | The inspector's diff is the check; BOARD-DONE covers only the --test map. |  | |
| R1153 | :115 **The tests stay** | test (words): v18_1_bold.json | keep | Kit rule. |  | |
| R1154 | :117 **The pending list,** | test (words): v18_1_bold.json, test_agents.py, test_v19_4_inspection.py | label | bold off: term lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1155 | :120 **When a task changes built behaviour, its tests change with it.** | test (words): v18_1_bold.json | keep | Kit rule. |  | |
| R1156 | :122 **The vault writes the change as a pending callout** | SPEC-APPLY, CMD-SPEC; test (words): v18_1_bold.json, test_agents.py, test_v19_3_review45_pages.py, test_v19_3_review45_third_pages.py | keep | Kit sequence. |  | |
| R1157 | :124 **In the tests stage the test-maker rewrites each replaced requirement's tests** | test (words): v18_1_bold.json | keep | Kit sequence. |  | |
| R1158 | :125 **or retires** | prose only | label | bold off: fragment. | #16 bold on nearly every sentence (flag, no edit) | |
| R1159 | :127 **The inspector accepts a change to a frozen test only if every requirement tagged on it is in `replaces:`;** | test (words): v18_1_bold.json, test_upgrades.py, test_v19_changelog.py | keep | The inspector's acceptance rule; no code checks the tags. |  | |
| R1160 | :129 **When the task is done,** | test (words): v18_1_bold.json | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1161 | :131 **A requirement left out of `replaces:`** | test (words): v18_1_bold.json | label | bold off: subject lead; the consequence after it is the content. | #16 bold on nearly every sentence (flag, no edit) | |
| R1162 | :134 **The conformance record** | FENCE-INSPECTOR-CONFORMANCE-LANE; test (words): v18_1_bold.json, v19_1_bold.json, test_v19_4_inspection.py | label | bold off: term lead. Its path `Conformance/<id>.md` disagrees with vault-layout.md (see corrections). | #16 bold on nearly every sentence (flag, no edit) | |
| R1163 | :134 md`, with `type: conformance`, `task` and `accepted:` (the tests commit) as properties and one row per requirement: ```markdown \| Requirement \| Test \| Result \| Commit \| \| --- \| --- \| --- \| --- \| \| clock-t2-r1 \| tests/test_store. | test (words): test_v19_4_merge_install.py, test_method_mail.py, test_upgrades.py | keep | Plain words a test holds: the note's properties and table; fix the path (corrections). |  | |
| R1164 | :144 **A result is one of** | test (words): v18_1_bold.json | label | bold off: lead-in; the check's parser holds the list (bin/vaultnotes.py:446-455). | #16 bold on nearly every sentence (flag, no edit) | |
| R1165 | :145 **The commit** | prose only | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1166 | :149 **The board is the gap between the spec and the code, organised as work.** | test (words): v18_1_bold.json | keep | Definition of the board. |  | |
| R1167 | :149 **The vault writes it; the kit moves a task's state.** | FENCE-BOARD-RECORD, BOARD-MAY; test (words): test_review43_set.py | keep | Stale: the planner writes goals and tasks (board.may), the kit works out a task's state; rewrite (corrections). | #2 board written by the vault (H) | |
| R1168 | :154 **A goal is a phase:** | test (words): v18_1_bold.json | keep | Contradicts planning.md (several goals per phase, `add goal --phase`): fix wording (corrections). |  | |
| R1169 | :156 ```markdown --- type: goal id: clock-g1 phase: 1 spec: ["[[The Tick Clock]]"] target: 2026-11 after: ["[[store-g1]]"] state: working started: 2026-10-20 tags: [goal] --- # clock-g1 · The system runs off one clock setup:: - environment: store ## Requirements - No scheduled job remains outside the clock. | test (words): test_v19_1_floor.py, test_vaultnotes.py | keep | Example block a test holds. |  | |
| R1170 | :179 **`after`** | prose only | label | bold off: field term; and "names the phase" should be "names the goals" (corrections). | #16 bold on nearly every sentence (flag, no edit) | |
| R1171 | :179 **`target`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1172 | :180 **`phase`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1173 | :182 **`started:`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1174 | :182 **`accomplished:`** | test (words): test_mailclosed.py, test_v17_6_owner.py, test_v18_5_carried.py, test_v18_5_provisional.py, test_v19_3_goal_opens.py +6 more | label | bold off: field term. Pinned in v18_1/v18_2_vault/v19_1 bold fixtures. | #16 bold on nearly every sentence (flag, no edit) | |
| R1175 | :183 **A goal's requirements are system-level** | test (words): test_vaultnotes.py, v18_1_bold.json, test_agents.py | keep | Kit fact. |  | |
| R1176 | :184 **States:** | BOARD-SET | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1177 | :186 **The kit opens a goal** | BOARD-OPENING; test (words): test_v19_3_k9_pages.py | keep | Tells the reader the kit opens a goal, not the vault; BOARD-OPENING holds the condition. |  | |
| R1178 | :188 **`setup::`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1179 | :192 **A task's `waits_for` may name one as `setup:<id>`:** | test (words): v18_1_bold.json | keep | Kit field form. |  | |
| R1180 | :197 **A task is the board's unit of work,** | test (words): v18_1_bold.json | keep | Definition. |  | |
| R1181 | :199 ```markdown --- type: task id: clock-t2 goal: "[[clock-g1]]" builds: ["[[The Tick Clock#^clock-store-commits]]"] component: store waits_for: ["[[clock-t1]]"] rank: 2 state: held orders: [job-7, job-8] replaces: [] holds: ["[[2026-10-30-store-clock-t2-job-7-lock-timeout]]"] tags: [task] --- # clock-t2 · The store commits each tick ## Requirements - When a tick has observations, the store shall make exactly one commit. | test (words): test_fleetcheck.py, test_fleetcheck_layout.py, test_v18_2_task_state.py | keep | Example block a test holds. |  | |
| R1182 | :219 ^clock-t2-r1 spec:: ^clock-store-commits-r1 - A crash between ticks loses at most one tick's observations. | test (words): test_v19_3_planner.py | keep | Example lines a test holds. |  | |
| R1183 | :225 **`builds`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1184 | :225 **`component`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1185 | :226 **`rank`** | BOARD-MAY | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1186 | :226 **the planner writes the orders of the task nearing opening with the lowest rank in its phase.** | test (words): test_v19_3_planner_pages.py | keep | Kit fact: which task the planner's orders job takes. |  | |
| R1187 | :227 **A `component: vault` chore is the vault's:** | BOARD-DONE; test (words): test_v18_2_task_state.py, run_suite.py, v18_1_bold.json, test_agents.py, test_method_mail.py +1 more | keep | Kit fact. |  | |
| R1188 | :229 **`orders`** | FENCE-BOARD-RECORD | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1189 | :229 **`holds`** | FENCE-BOARD-RECORD | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1190 | :229 **The log** | prose only | label | bold off: term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1191 | :230 **`replaces`** | prose only | label | bold off: field term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1192 | :232 **A chore** | prose only | label | bold off: term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1193 | :234 ### States \| Event \| From \| To \| What the kit reads \| \| --- \| --- \| --- \| --- \| \| its goal is open, no task gap holds it, its waits are done \| planned \| open \| goal working, waits done \| \| claimed, with its order numbers \| open \| claimed \| handed over or dispatched \| \| a question or a run request blocks it \| claimed \| held \| a hold \| \| the block is answered \| held \| claimed \| no hold \| \| all its orders finished \| claimed \| proposed done \| orders code done \| \| every requirement passes or waits on the owner \| proposed done \| done \| `done accepted` \| \| not proven, with the reasons \| proposed done \| open \| `done not accepted` \| On `done`, the kit asks the vault to mark the sections built and fold in their callouts. | BOARD-MOVES, BOARD-SET; test (words): test_v18_2_pages.py | keep | The table is stale: board.py:1285 works the state out from orders; rewrite rows (corrections). | #4 task-state table (H) | |
| R1194 | :247 **A requirement that breaks after done,** | test (words): v18_1_bold.json | label | bold off: subject lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1195 | :248 **an untagged test** | test (words): v18_1_bold.json | label | bold off: term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1196 | :248 **drift** | prose only | label | bold off: term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1197 | :251 **Every hold is a file:** | test (words): v18_1_bold.json | keep | Kit fact. |  | |
| R1198 | :252 **Blocked by another task is not a hold:** | test (words): v18_1_bold.json | keep | Kit distinction between hold and wait. |  | |
| R1199 | :254 **Every planned section and pending callout under the current goal is built by some task:** | test (words): v18_1_bold.json, test_agents.py | keep | Coverage rule. |  | |
| R1200 | :259 **`Home.md`** | prose only | label | bold off: file name term. | #16 bold on nearly every sentence (flag, no edit) | |

### `method/testing.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1201 | :3 **Done means tests green and merged.** | test (words): v19_1_bold.json | keep | The page's premise; "done" here means the trade's report (see corrections on line 3). |  | |
| R1202 | :3 **That is the whole proof: nobody re-verifies it before the merge.** | test (words): v19_1_bold.json | keep | Contradicts inspection.md:33-35 (the test-runner re-runs the frozen tests at the reported commit); reword (corrections). |  | |
| R1203 | :8 **The whole suite, not a subset.** | test (words): v19_1_bold.json | keep | Kit reporting rule; reason given. |  | |
| R1204 | :9 **The real exit code.** | test (words): v19_1_bold.json | keep | Kit reporting rule. |  | |
| R1205 | :9 **Piping through `tail`, `head` or `grep` replaces it with that tool's exit code:** | test (words): v19_1_bold.json | keep | Concrete fact behind the rule. |  | |
| R1206 | :11 **The count.** | prose only | keep | Kit reporting rule (the counts the inspector and owner read). |  | |
| R1207 | :11 **A total nobody stated is a total nobody can check.** | test (words): v19_1_bold.json | label | bold off: the reason for the count, not a rule. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1208 | :13 **Every skip named.** | test (words): v19_1_bold.json | keep | Kit reporting rule. |  | |
| R1209 | :18 **A change that fixes a defect commits the failing test first.** | test (words): test_v17_8_compact.py, v19_1_bold.json | keep | Kit sequence (failing test committed first). |  | |
| R1210 | :18 **A red you can construct is evidence; a red you predict is a guess.** | test (words): v19_1_bold.json | label | bold off: the reason. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1211 | :23 **Before calling a rare path tested, break the code and watch the suite go red.** | test (words): v19_1_bold.json | keep | A specific technique the model does not do unasked; PB's self-check note is about general verification. |  | |
| R1212 | :25 **A suite that stays green when you remove the thing it is meant to check is not testing it.** | test (words): v19_1_bold.json | label | bold off: the reason for R1211. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1213 | :25 **A demonstration against real data tests the paths that data happens to take, and the paths worth guarding are the rare ones:** | test (words): v19_1_bold.json | label | bold off: the reason. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1214 | :27 **A corpus that cannot produce them is not evidence they work.** | test (words): v19_1_bold.json | label | bold off: the reason. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1215 | :32 **A sample that did not happen is worse than a gap that is written down.** | test (words): v19_1_bold.json | keep | No-fabrication rule; PB asks to say when a test is wrong rather than work around it. |  | |
| R1216 | :34 **A fabricated sample teaches whatever is written against it to expect something that does not occur.** | test (words): v19_1_bold.json | label | bold off: the reason. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1217 | :35 **Record the gap and why it resists:** | test (words): v19_1_bold.json | keep | The instruction itself. |  | |
| R1218 | :40 **Write to a real store.** | test (words): v19_1_bold.json | keep | No code sees what a test writes (the fence reads command text); prose only. |  | |
| R1219 | :41 **That includes a test that expects the write to be refused:** | test (words): v19_1_bold.json | keep | Concrete guard rule. |  | |
| R1220 | :43 **A safety test expects exactly one exception;** | test (words): v19_1_bold.json | keep | Reason given. |  | |
| R1221 | :45 **Copy more of a real store than it reads.** | test (words): v19_1_bold.json | keep | Data rule; prose only. |  | |
| R1222 | :45 **A copy is a disclosure even when it never reaches git.** | test (words): v19_1_bold.json | label | bold off: the reason. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1223 | :47 **Put the owner's data in an assertion.** | test (words): v19_1_bold.json | keep | Personal-data rule. |  | |
| R1224 | :48 **Assume a clean tree.** | test (words): v19_1_bold.json | keep | List head of a rule. |  | |
| R1225 | :48 **If the working tree is dirty, report it and stop.** | test (words): v19_1_bold.json | reason: since a run on it proves no commit | Reason missing; HOUSEKEEP-START refuses an unclean tree only for housekeeping. |  | |
| R1226 | :52 **Every test proves one requirement, and says which:** | test (words): v19_1_bold.json | keep | Kit rule: one requirement per test, tagged. |  | |
| R1227 | :53 **An untagged test is refused,** | test (words): v19_1_bold.json | keep | The plugin only names untagged tests (testing/factory_req.py:101,131); the inspector refuses them. |  | |
| R1228 | :56 **A new test fails on the current code.** | test (words): v19_1_bold.json | keep | Kit rule. |  | |
| R1229 | :57 **A requirement the code already meets gets a test marked as covering existing behaviour,** | test (words): test_v17_6_skills.py, v18_1_bold.json, v19_1_bold.json | keep | Kit marker. |  | |
| R1230 | :59 **A test that needs root, a network or real data is marked `run:: owner`;** | test (words): v18_1_bold.json, v19_1_bold.json | keep | Kit field; "marked `run:: owner`" belongs to the requirement, the test takes `run="owner"` (corrections). |  | |
| R1231 | :60 **A task's `replaces:`** | test (words): v19_1_bold.json | label | bold off: term lead. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1232 | :62 **No other frozen test is touched.** | BOARD-DONE; test (words): v19_1_bold.json | keep | BOARD-DONE covers the --test map only. |  | |
| R1233 | :63 **Each new test comes with one line, "passes when …":** | test (words): v19_1_bold.json | keep | Kit rule. |  | |
| R1234 | :65 **What the inspector refuses** | test (words): test_v19_1_status.py, v19_1_bold.json, test_upgrades.py | label | bold off: lead-in to the list. | #16 bold on nearly every sentence (flag, no edit) | |
| R1235 | :72 **A repository keeps `pending-requirements.txt` beside its tests:** | test (words): test_v17_6_skills.py, test_v19_4_housekeeping.py, test_vaultnotes.py, v19_1_bold.json, test_agents.py +2 more | keep | Kit file name the plugin reads. |  | |
| R1236 | :73 **The list is never in a test,** | test (words): v19_1_bold.json | keep | Reason given. |  | |
| R1237 | :75 **A listed test runs as strictly expected to fail.** | test (words): v19_1_bold.json | keep | The plugin does it (testing/factory_req.py:108); no enforce ID. code-style.md:60 still says such a test "fails loudly", audit #6. | #6 code-style.md vs testing.md:75 (flag) | |
| R1238 | :76 **a listed test that starts passing turns the suite red,** | test (words): v19_1_bold.json | keep | Plugin behaviour the trade relies on. |  | |
| R1239 | :77 **A listed ID with no test behind it is an error.** | test (words): v19_1_bold.json | keep | Plugin behaviour. |  | |
| R1240 | :78 **Pending is per test:** | test (words): v19_1_bold.json, test_agents.py | keep | Kit fact. |  | |
| R1241 | :80 **A frozen test must be one that can pass:** | test (words): v19_1_bold.json | keep | Kit rule. |  | |
| R1242 | :82 **The trade adds the IDs with the tests commit and takes them off with the code.** | test (words): v19_1_bold.json | keep | The trade's sequence. |  | |
| R1243 | :84 **On a merge, only a requirement that is not listed can break.** | test (words): v19_1_bold.json | keep | Kit fact. |  | |
| R1244 | :85 **The kit's pytest plugin enforces all of this:** | test (words): v19_1_bold.json | keep | Pointer to the plugin and its flag. |  | |
| R1245 | :86 **A rewritten test** | test (words): test_v19_4_inspector.py, v19_1_bold.json | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1246 | :90 **A test that must not run goes in the command as an exclusion, not in prose.** | test (words): v19_1_bold.json | keep | Reason given; matches may-do-without-asking.md:20. |  | |
| R1247 | :95 **A check that passes on every property its author thought of is not a check.** | test (words): v19_1_bold.json | drop | General self-verification advice; PB: "Claude Opus 5 ... verifies its own work well without explicit instruction ... remove these instructions". Drops its section (heading and two sentences). |  | |
| R1248 | :100 **A run request that reads a requirement's result names it (`requirement:`) and says what proves it (`expect:`).** | RUNREQ-PROOF; test (words): v19_1_bold.json | keep | RUNREQ-PROOF holds the fields; writing `expect:` from the requirement's words is prose. |  | |
| R1249 | :106 **One done form per order, with the commit SHA** | BOARD-DONE, DRAIN-PICKED-ORDER | keep | Kit command; BOARD-DONE checks the SHA form. |  | |

### `method/the-loop.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1250 | :3 **Every agent that works orders (a trade, the inspector, the vault, the millwright) works one order at a time from > its job list, ends each order on a form, and starts the next with a clear session.** | LOOP-CLEAR, BOARD-ONE-A-SESSION, DRAIN-PICKED-ORDER; test (words): test_v19_1_status.py, test_upgrades.py, test_v19_2_pages.py | keep | Summary of the loop; held piecewise by those three. |  | |
| R1251 | :9 **Start with a clear session.** | LOOP-CLEAR | to code | LOOP-CLEAR sends `/clear` and the start line; the agent does nothing for it. "Read your job list" stays. |  | |
| R1252 | :10 **Pick the top open order:** | BOARD-MOVES | keep | The pick command and which order to take. |  | |
| R1253 | :10 **One order a session:** | BOARD-ONE-A-SESSION | to code | BOARD-ONE-A-SESSION refuses a second pick, with its own message. |  | |
| R1254 | :11 **Work it.** | prose only | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1255 | :11 **reported done** | DRAIN-PICKED-ORDER; test (words): test_v19_1_status.py, test_v19_2_lists.py, test_v19_3_unplanned.py, test_v19_4_merges.py | label | bold off: term for an ending. | #16 bold on nearly every sentence (flag, no edit) | |
| R1256 | :11 **held** | DRAIN-PICKED-ORDER | label | bold off: term for an ending. | #16 bold on nearly every sentence (flag, no edit) | |
| R1257 | :12 **reported stuck** | DRAIN-PICKED-ORDER | label | bold off: term for an ending. | #16 bold on nearly every sentence (flag, no edit) | |
| R1258 | :13 **Then stop: the kit clears your session** | LOOP-CLEAR | keep | Stopping is the agent's; LOOP-CLEAR does the clear. |  | |
| R1259 | :16 **Nothing open on your list:** | BOARD-IDLE | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1260 | :18 **Idle is never a state inside the loop.** | BOARD-IDLE | to code | BOARD-IDLE refuses idle with an order open or picked; the next sentence says so. |  | |
| R1261 | :22 **A change order** | test (words): test_v19_3_change_orders.py, test_v19_3_review45_third.py | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1262 | :27 **When:** | prose only | label | keep bold: the field label each form (and its skill) opens with. |  | |
| R1263 | :29 ``` factory board done <wo> --commit <sha> --test <requirement>=<test> [--test . | BOARD-DONE; test (words): test_v18_2_pages.py | keep | Command block a test holds. |  | |
| R1264 | :33 **One `--test` for each requirement the order covers,** | BOARD-DONE | keep | BOARD-DONE needs --test per requirement on a tests order only. |  | |
| R1265 | :34 **The commit is the one the work is in,** | BOARD-DONE | keep | BOARD-DONE checks the SHA's form, not that the work is in it. |  | |
| R1266 | :35 **Stop, and stay in this session until the verdict.** | LOOP-CLEAR | keep | LOOP-CLEAR waits for the verdict before clearing; the agent must not stop the session. |  | |
| R1267 | :40 **When:** | prose only | label | keep bold: form field label. |  | |
| R1268 | :46 **Where it stopped:** | BOARD-STUCK | label | bold off: explains a flag the command line names. | #16 bold on nearly every sentence (flag, no edit) | |
| R1269 | :47 **Why nothing can be named:** | BOARD-STUCK | label | bold off: explains a flag the command line names. | #16 bold on nearly every sentence (flag, no edit) | |
| R1270 | :48 **Stop: the kit clears your session.** | LOOP-CLEAR | keep | Each form renders as its own skill, so the stop line repeats. |  | |
| R1271 | :52 **When:** | prose only | label | keep bold: form field label. |  | |
| R1272 | :58 **To whoever owns the answer:** | BOARD-ANSWER | keep | Routing rule; prose only. |  | |
| R1273 | :60 **Give your default when you have one.** | prose only | reason: so the answer can be one word: yes | Reason missing; ties to the default-taking rules. |  | |
| R1274 | :61 **stop: the kit clears your session.** | LOOP-CLEAR | keep | Each form renders as its own skill. |  | |
| R1275 | :65 **When:** | prose only | label | keep bold: form field label. |  | |
| R1276 | :72 **One request is one purpose;** | prose only | keep | Prose only. |  | |
| R1277 | :73 **The console's other fields go the same way, when needed:** | BOARD-RUN | keep | BOARD-RUN validates; the line lists the flags. |  | |
| R1278 | :75 **Stop: the kit clears your session.** | LOOP-CLEAR | keep | Each form renders as its own skill. |  | |
| R1279 | :80 **When:** | prose only | label | keep bold: form field label. |  | |
| R1280 | :87 **stop: the kit clears your session.** | LOOP-CLEAR, BOARD-ASK-WAIT | keep | Each form renders as its own skill. |  | |
| R1281 | :91 **When:** | prose only | label | keep bold: form field label. |  | |
| R1282 | :92 **A letter never carries a status:** | FENCE-STATUS-LETTER | keep | The fence reads only Write-tool letters for status lines; a Bash-written letter is not read. |  | |
| R1283 | :99 **When:** | prose only | label | keep bold: form field label. |  | |
| R1284 | :101 **Your mailbox:** | DRAIN-UNREAD-MAIL, FENCE-HANDLED-MOVES | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1285 | :102 **Your repositories:** | test (words): test_citations.py | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1286 | :103 **A trade, its housekeeper:** | CMD-HOUSEKEEP, HOUSEKEEP-START | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1287 | :104 **Then register idle:** | BOARD-IDLE | label | bold off: step head. | #16 bold on nearly every sentence (flag, no edit) | |

### `method/vault-layout.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1288 | :3 **The vault is laid out for a person browsing it in Obsidian.** | prose only | label | bold off: the reason for the layout, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1289 | :9 **At most one level of folders inside each top folder.** | test (words): test_method_mail.py | keep | Layout rule; `factory check vault` reports a breach, no refusal. |  | |
| R1290 | :11 **A note is filed once, when it is written, and never moves,** | prose only | keep | Layout rule. |  | |
| R1291 | :12 Nothing moves to an archive: git is the history. | test (words): test_method_mail.py | keep | Plain words a test holds. |  | |
| R1292 | :13 **Links are by note name, never by path.** | test (words): test_method_mail.py | keep | Reason given; the check reports `layout.path-link`. |  | |
| R1293 | :31 **`Board/Tasks/<goal>/<task>.md`.** | test (words): test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1294 | :33 **A task carried to the next goal stays filed under the goal that gave it.** | test (words): test_v18_5_carried.py | keep | Kit rule for carried tasks. |  | |
| R1295 | :39 **`Conformance/<goal>/<task>.md`,** | FENCE-INSPECTOR-CONFORMANCE-LANE; test (words): test_fleetcheck.py, test_method_mail.py, test_upgrades.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1296 | :43 **`Questions/<goal>/<title>.md`** | test (words): test_agents.py, test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1297 | :45 **`Questions/Later/`** | test (words): test_fleetcheck_gaps.py, test_fleetcheck_layout.py, test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1298 | :47 **A settled question stays where it is.** | prose only | keep | Layout rule. |  | |
| R1299 | :50 **A design gap is a question note in its goal's folder, filed before any letter about it,** | test (words): test_agents.py | keep | Kit rule on design gaps. |  | |
| R1300 | :56 **`Decisions/<goal>/D-nnnn <Title>.md`,** | test (words): test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1301 | :58 **`Decisions/Before phases/`** | test (words): test_fleetcheck_everyday.py, test_fleetcheck_layout.py, run_suite.py, test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1302 | :59 **IDs and names do not change** | prose only | keep | Reason given. |  | |
| R1303 | :63 **`Specs/<Area>/<Page>.md`.** | test (words): test_method_mail.py | label | bold off: path term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1304 | :65 **The vault proposes its areas, and the owner approves them as a decision note,** | test (words): test_method_mail.py | keep | The owner's approval step; restated at :91. |  | |
| R1305 | :66 **A page lives in one area and never moves when a later phase builds more of it.** | prose only | keep | Layout rule. |  | |
| R1306 | :68 **One map page per area is allowed:** | prose only | keep | Permission with its limit. |  | |
| R1307 | :70 **`Specs/Interfaces/`** | test (words): test_citations.py, test_factory_cli.py, test_fleetcheck_everyday.py, test_fleetcheck_ready.py, test_v18_5_provisional.py +5 more | label | bold off: path term. Pinned in v19_1_bold.json. | #16 bold on nearly every sentence (flag, no edit) | |
| R1308 | :74 **Goal folders sort by ID, not by phase,** | test (words): test_method_mail.py | keep | The fact behind Home.md's phase line. |  | |
| R1309 | :74 **`Home.md`** | prose only | label | bold off: file name term. | #16 bold on nearly every sentence (flag, no edit) | |
| R1310 | :76 **A goal's story is its folders:** | prose only | label | bold off: description, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1311 | :81 **A factory keeps working through the move.** | prose only | keep | Tells the vault the move holds nothing. |  | |
| R1312 | :84 **Move with `git mv`,** | prose only | keep | Reason given. |  | |
| R1313 | :87 **A `check:: vault` line names paths,** | test (words): test_vaultnotes.py, test_agents.py, test_method_mail.py, test_upgrades.py | keep | Kit fact: `check::` lines name paths. |  | |
| R1314 | :89 **Until a folder is moved, `factory check vault` lists each of its notes as `layout.ungrouped`:** | test (words): test_fleetcheck_layout.py, test_v18_3_workers.py, test_read_fence.py, run_suite.py, test_agents.py +2 more | keep | Kit finding name. |  | |
| R1315 | :91 **The vault proposes its spec areas as a decision for the owner before it moves `Specs/`.** | prose only | keep | Repeats :65 (R1304); one of the two could go. |  | |
| R1316 | :92 **The check names a note filed in the wrong place:** | prose only | label | bold off: lead-in to the list. | #16 bold on nearly every sentence (flag, no edit) | |

### `method/vault-workers.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1317 | :3 **The vault decides; its workers read, write and file.** | prose only | keep | Division of work. |  | |
| R1318 | :6 **Your context is re-read on every call, on the most expensive model.** | prose only | label | bold off: the reason for sending workers, not a rule. | #16 bold on nearly every sentence (flag, no edit) | |
| R1319 | :12 **Send a worker for a job of three or more tool calls, or one that would bring more into your context than you need afterwards.** | test (words): test_v18_3_pages.py | keep | Reason given at :6-8. The "three or more tool calls" count is audit #14's flag (PB on subagent overuse); change with the vault charter, not here alone. | #14 three-or-more-tool-calls threshold (flag; also agents/vault/charter.md:126) | |
| R1320 | :14 **One job of one kind per worker, and jobs of one kind together:** | prose only | keep | Batching rule with example. |  | |
| R1321 | :16 **Every word that is yours goes into the brief, verbatim:** | prose only | keep | Reason given. |  | |
| R1322 | :18 **Name every path the worker may change.** | FENCE-SCRIBE | keep | FENCE-SCRIBE keeps the scribe to the vault, not to the named paths. |  | |
| R1323 | :19 **Never name a model.** | SET-VAULT-ALLOW-DENY | to code | Settings deny `Agent(model:*)` and the env sets the subagent model; the vault cannot name one. |  | |
| R1324 | :20 **One scribe at a time.** | SET-SUBAGENT-LIMITS | new hook | No exceptions: a PreToolUse on Agent(scribe) refusing while a scribe of this session runs (SET-SUBAGENT-LIMITS caps all workers, not scribes). |  | |
| R1325 | :22 **A worker that hits its turn limit returns what it has.** | prose only | keep | Kit fact (maxTurns) and what to do. |  | |
| R1326 | :26 **A worker's "done" is a claim until its check line is in the result.** | test (words): test_v17_6_subagents.py, v19_1_bold.json, test_v18_3_pages.py | keep | Checking a worker's return; kit-specific check line. |  | |
| R1327 | :30 **No check line, or "no check run":** | prose only | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1328 | :32 **A path you did not name in the result:** | prose only | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1329 | :33 **"The poke did not go":** | prose only | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1330 | :34 **Read the result, not the pages.** | prose only | reason: since every page you open stays in your context | Reason given only at :6-8; one clause makes the line stand alone. |  | |
| R1331 | :40 **Its brief:** | prose only | label | bold off: section label. | #16 bold on nearly every sentence (flag, no edit) | |
| R1332 | :51 **Its brief:** | prose only | label | bold off; the whole second-reader section is stale (corrections). | #1 second reader no longer the vault's (H) | |
| R1333 | :65 **Its brief:** | prose only | label | bold off: section label. | #16 bold on nearly every sentence (flag, no edit) | |
| R1334 | :67 **The paths** | prose only | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1335 | :68 **What to do to each:** | prose only | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1336 | :70 **Your words, verbatim,** | prose only | label | bold off: list head; reason follows. | #16 bold on nearly every sentence (flag, no edit) | |
| R1337 | :72 **The commit message.** | prose only | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1338 | :74 **The scribe commits.** | FENCE-SCRIBE | keep | Kit fact. |  | |
| R1339 | :74 **This is the one exception to "The trade commits, never a subagent"** | FENCE-SCRIBE; test (words): test_v18_3_pages.py | keep | The exception and its reason; FENCE-SCRIBE holds the commit form. |  | |
| R1340 | :94 **Its brief, one or more of:** | prose only | label | bold off: section label. | #16 bold on nearly every sentence (flag, no edit) | |
| R1341 | :96 **A digest:** | prose only | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1342 | :98 **Letters to file,** | FENCE-MAIL-CLERK | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1343 | :99 **A letter to place:** | FENCE-MAIL-CLERK | label | bold off: list head. | #16 bold on nearly every sentence (flag, no edit) | |
| R1344 | :112 **From:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1345 | :113 **To:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1346 | :114 **Date:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1347 | :115 **Subject:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1348 | :116 **Asking for:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1349 | :117 **Task:** | DRAIN-HEADER-FORMAT | label | keep bold: the letter header's literal format. |  | |
| R1350 | :125 **A dirty tree after a worker is a finding you act on before anything else.** | prose only | keep | Order of work after a worker. |  | |
| R1351 | :128 **A changed path the result names, committed:** | prose only | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1352 | :129 **A changed path the result names, not committed:** | test (words): test_v19_3_change_orders.py | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1353 | :131 **A changed path the result does not name, or any new file you did not ask for:** | prose only | label | bold off: case lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1354 | :133 **A worker that could not finish** | prose only | label | bold off: subject lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1355 | :137 A mail clerk that could not finish reports what it filed and what it placed; you put them back, since its lane cannot. | FENCE-MAIL-CLERK; test (words): test_review36.py | keep | Plain words a test holds; the clerk's lane is FENCE-MAIL-CLERK. |  | |

### `method/working-with-the-owner.md`

| Row | Where | Held by | Proposal | Why | The audit | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| R1356 | :3 **The owner designs; the factory builds.** | test (words): v19_1_bold.json | keep | Premise; the quote and "his" go (corrections). | #8 one owner's pronouns and words (M) | |
| R1357 | :7 **The escalation test is rule 1 of `foundations.md`.** | test (words): v19_1_bold.json, test_method_mail.py | keep | Pointer to the escalation test; "his" goes (corrections). | #8 one owner's pronouns (M) | |
| R1358 | :12 **Each condition a section fails is a gap on the unplanned board** | test (words): test_agents.py, test_v19_3_k9_pages.py | keep | Kit fact. |  | |
| R1359 | :13 **A section is ready when:** | test (words): v19_1_bold.json, test_method_mail.py | label | bold off: lead-in to the list. | #16 bold on nearly every sentence (flag, no edit) | |
| R1360 | :15 **every requirement that proves it is testable or checkable:** | test (words): v19_1_bold.json, test_method_mail.py | keep | Readiness condition. |  | |
| R1361 | :18 **every contract it names exists in `Specs/Interfaces/`,** | test (words): test_factory_cli.py, test_factory_config.py, v19_1_bold.json, test_method_mail.py, test_toy_factory.py | keep | Readiness condition; check vault reports `interface.contract`. |  | |
| R1362 | :21 **no open question is linked from it:** | test (words): v19_1_bold.json | keep | Readiness condition; check vault reports `section.question`. |  | |
| R1363 | :22 **any decision of the owner's is recorded on it as `approved::`** | FENCE-DECISION-BY; test (words): v19_1_bold.json | keep | FENCE-DECISION-BY holds `by:` on a new Write; `approved::` is prose. |  | |
| R1364 | :27 **its goal states its setup,** | test (words): v19_1_bold.json | keep | Readiness condition. |  | |
| R1365 | :29 **The mechanical conditions are found the day a note is written,** | test (words): v19_1_bold.json | keep | Kit fact: the everyday check's findings. |  | |
| R1366 | :36 **A phase opens and closes by the owner's `sign`. Inside an open phase the kit opens a goal** | BOARD-SIGN, BOARD-MAY, BOARD-OPENING; test (words): test_method_mail.py, test_v19_3_k9_pages.py | keep | The page that states how goals open for its readers; code holds it. |  | |
| R1367 | :37 **when every goal it comes after is accomplished and no open gap at goal or task level holds it.** | BOARD-OPENING; test (words): test_mailclosed.py, test_v18_5_carried.py, test_v19_3_goal_opens.py, test_method_mail.py, test_v19_3_k9_pages.py | keep | Same sentence; BOARD-OPENING holds the condition. |  | |
| R1368 | :38 Nothing is signed per goal: the readiness review, `reviewed::` and `factory check vault --ready` retired in v19. | test (words): test_read_fence.py | keep | Plain words; drop "the readiness review ... retired in v19.3" and say "before it opens" (corrections). | #7 version tags (M) | |
| R1369 | :41 **The unplanned board** | test (words): test_agents.py | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1370 | :44 **It is a design session's agenda with the owner.** | test (words): test_method_mail.py, test_v19_3_k9_pages.py | label | bold off: description. | #16 bold on nearly every sentence (flag, no edit) | |
| R1371 | :45 **A gap closes when the change that fills it lands,** | BOARD-GAP; test (words): test_v19_3_k9_pages.py | keep | Kit fact; repeats planning.md:82. |  | |
| R1372 | :46 **A goal already open stays open** | test (words): test_fleetkit.py, test_v19_3_goal_opens.py, test_method_mail.py, test_v19_3_k9_pages.py | keep | Kit fact. |  | |
| R1373 | :47 **`## Operations`** | test (words): test_fleetcheck_ready.py, test_v18_4_operations.py, test_v19_3_goal_opens.py, run_suite.py, v19_1_bold.json +2 more | label | bold off: heading names in code font. | #16 bold on nearly every sentence (flag, no edit) | |
| R1374 | :47 **`## Survey`** | prose only | label | bold off: heading names in code font. | #16 bold on nearly every sentence (flag, no edit) | |
| R1375 | :51 **A gap found mid-build parks that task only,** | test (words): v19_1_bold.json, test_method_mail.py | keep | Kit rule. |  | |
| R1376 | :54 **Only an emergency reaches him at once:** | FENCE-OWNER-MAIL; test (words): run_suite.py, v19_1_bold.json, test_factory_mcp.py, test_method_mail.py, test_upgrades.py | keep | The emergency route; "him/his" goes once its fixture entry changes. | #8 left in place, pinned by v19_1_bold.json | |
| R1377 | :56 **Reversible calls inside the design are the vault's:** | FENCE-DECISION-BY; test (words): v19_1_bold.json | keep | Kit rule. |  | |
| R1378 | :61 **With `questions.provisional` on (the default), a gap does not hold its task when its question states its default (`default:: <text>`) and what undoes it (`undo:: <text>`), one edit.** | test (words): test_v17_7_check.py, test_v18_5_provisional.py, v19_1_bold.json, test_v19_changelog.py | keep | Kit setting and fields. |  | |
| R1379 | :64 **The vault decides it at once, provisionally:** | test (words): v19_1_bold.json | keep | Kit sequence and fields. |  | |
| R1380 | :67 **Still waits as before:** | test (words): v19_1_bold.json | label | bold off: lead-in; "as before" is relative (corrections). Pinned in v19_1_bold.json. | #7 left in place, pinned by v19_1_bold.json | |
| R1381 | :69 **One letter a day to each design session,** | test (words): v19_1_bold.json, test_method_mail.py | keep | Kit rule. |  | |
| R1382 | :71 **The design session answers line by line.** | test (words): v19_1_bold.json, test_method_mail.py | keep | Kit fields. |  | |
| R1383 | :73 **The vault never answers its own.** | test (words): test_v18_5_provisional.py, v19_1_bold.json | reason: since the design session's confirmation is the check on it | Reason missing. |  | |
| R1384 | :74 **A goal is not accomplished while one of its decisions is provisional.** | test (words): test_mailclosed.py, test_v18_5_carried.py, test_v19_3_goal_opens.py, v19_1_bold.json | reason: since an overturn would reopen its work | Reason missing. |  | |
| R1385 | :79 **A design session's ruling reaches you as one letter,** | test (words): v19_1_bold.json, test_method_mail.py | keep | Kit fact. |  | |
| R1386 | :80 **Rules:** | prose only | label | keep bold: the template's literal field. |  | |
| R1387 | :80 **Confirms:** | prose only | label | keep bold: the template's literal field. |  | |
| R1388 | :81 **Overturns:** | prose only | label | keep bold: the template's literal field. |  | |
| R1389 | :81 **You apply it as written, where your own rules allow:** | test (words): v19_1_bold.json, test_v18_7_pages.py | keep | Reason given. |  | |
| R1390 | :84 **A package** | prose only | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1391 | :89 **`YYYY-MM-DD-vault-daily-digest.md`, from the vault to the owner,** | FENCE-OWNER-MAIL; test (words): v19_1_bold.json, test_factory_mcp.py, test_method_mail.py | keep | Name fixes the stem as "vault"; FENCE-OWNER-MAIL wants `<vault stem>` (corrections). |  | |
| R1392 | :92 **Decided for you:** | test (words): v19_1_bold.json | label | keep bold: digest part name the vault writes. |  | |
| R1393 | :93 **Setup waiting:** | test (words): v19_1_bold.json | label | keep bold: digest part name. |  | |
| R1394 | :96 **Built since yesterday:** | test (words): v19_1_bold.json | label | keep bold: digest part name. |  | |
| R1395 | :97 **Gaps found in the build:** | test (words): v19_1_bold.json | label | keep bold: digest part name. |  | |
| R1396 | :98 **Mail nobody serves:** | test (words): v19_1_bold.json, test_agents.py | label | keep bold: digest part name. |  | |
| R1397 | :101 **It is written for a design session to read with him:** | test (words): v19_1_bold.json, test_method_mail.py | label | bold off: lead-in; "him" goes (corrections). Pinned in v19_1_bold.json. | #8 left in place, pinned by v19_1_bold.json | |
| R1398 | :103 **A day with nothing in any part sends no digest.** | test (words): v19_1_bold.json | keep | Kit rule. |  | |
| R1399 | :107 **A question for the owner goes to the vault, which carries it in the digest,** | DRAIN-OWNER-NUDGE, FENCE-OWNER-MAIL; test (words): v19_1_bold.json | keep | Only the vault is held; others are nudged once (section 20). |  | |
| R1400 | :109 **Run requests are unchanged:** | FENCE-RUNS-FILE; test (words): v19_1_bold.json | label | bold off: lead-in; "unchanged" is relative (corrections). Pinned in v19_1_bold.json. | #7 left in place, pinned by v19_1_bold.json | |
| R1401 | :109 The millwright's report of an install the owner started goes to him as before: it answers his own command; so does the millwright's morning summary of kit defects waiting in `issues` (v16. | test (words): test_agents.py | keep | Plain words a test holds; drop "as before", "(v16.8)" and "him/his" (corrections). | #7, #8 (patch rewrites it) | |
| R1402 | :113 **The mechanics:** | test (words): v19_1_bold.json | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1403 | :115 **The write fence refuses a second vault letter to the owner on the same day** | FENCE-OWNER-MAIL; test (words): v19_1_bold.json | to code | FENCE-OWNER-MAIL holds the one-a-day, today's date, the emergency exception and Write-only, and says so when it refuses. |  | |
| R1404 | :118 **The drain hook nudges any other agent that files in the owner's mailbox** | DRAIN-OWNER-NUDGE; test (words): v19_1_bold.json, test_upgrades.py | to code | Describes the drain hook's nudge; R1399 keeps the rule. |  | |
| R1405 | :122 **A goal states its setup in its `setup::` block; the trades file it as run requests in two batches** | RUNREQ-FIELDS, BOARD-RUN; test (words): v19_1_bold.json, test_upgrades.py | keep | Kit sequence: two batches. |  | |
| R1406 | :125 **When the goal opens,** | RUNREQ-FIELDS; test (words): v19_1_bold.json | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1407 | :126 **When the goal's tasks are done,** | RUNREQ-FIELDS; test (words): v19_1_bold.json | label | bold off: lead-in. | #16 bold on nearly every sentence (flag, no edit) | |
| R1408 | :127 **A requirement waits on the owner (`owner run`) once its run request is in the goal's close batch; a task is done when every requirement passes or waits on the owner; a goal is accomplished only when none waits.** | test (words): test_mailclosed.py, test_v17_6_owner.py, test_v18_5_carried.py, test_v19_3_goal_opens.py, v18_1_bold.json +2 more | keep | Kit definitions of waiting, done and accomplished. |  | |
| R1409 | :130 **An owner step** | test (words): v19_1_bold.json | label | bold off: term lead. | #16 bold on nearly every sentence (flag, no edit) | |
| R1410 | :133 **A request outside a batch is a fault fix and says so:** | RUNREQ-FIELDS, RUNREQ-MILLWRIGHT; test (words): v19_1_bold.json | keep | Code requires a batch value; choosing `fix` is prose. |  | |
| R1411 | :134 **A change of comments only never gets its own request:** | test (words): v19_1_bold.json | reason: since each request costs the owner a run | Reason missing. |  | |
| R1412 | :136 **A reinstall promises a refresh, and proves it:** | RUNREQ-FIELDS; test (words): v19_1_bold.json | keep | RUNREQ-FIELDS needs `check:` on a reinstall; what it must prove is prose. |  | |
| R1413 | :138 **Never end a block by reporting `$?`** | RUNREQ-EXIT-REPORT; test (words): v19_1_bold.json | to code | RUNREQ-EXIT-REPORT refuses it via BOARD-RUN and FENCE-RUNS-VALIDATE. |  | |
