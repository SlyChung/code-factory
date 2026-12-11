# v19.7, amendment 1 to the signed table: the marks of the rows step 2 stopped

The owner signed `table.md` at fc8fca9 on pull request 50 ("signed as defaulted", `signed.sha256`). Step 2 stopped
the rows whose signed words, applied exactly, would leave a broken sentence or a file over its limit. The owner ruled
on them on 2026-12-11; package 17 (the review of step 2, 2026-12-10) proposed marks for the same rows, and where the
two differ the owner decided on 2026-12-11 to keep his answers. This file gives each row its old mark (the one
signed), its new mark, and its sentence in full as it stood at fc8fca9 and as it stands after this amendment. **It is
not signed yet:** the owner signs it with one line, as he signed the table; `docs/build/v19.7/amendment-1.sha256` holds
its hash until then, so a later edit of this file fails the guard.

Sentences are quoted from the files with their bold; a line break inside a sentence is a space here. "Now" is the
branch after this amendment is applied.

## 1. The fragment rows: "C: the whole sentence leaves"

Ruled by the owner on 2026-12-11. Each row's signed words were the lead-in of a sentence; taken out alone they left
a fragment. The whole sentence leaves: the row's words and the rest of the sentence after them (TAILS in
`tests/test_v19_7_step2.py`). **These were applied before this file was written, in a27222b.** The test that shows the
code refusing each is named in SHOWN.

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R0504 | `agents/vault/charter.md`:72 | A (to code) | C: the whole sentence leaves |
| R0583 | `agents/vault/scribe.md`:29 | A (to code) | C: the whole sentence leaves, and the sentence after it |
| R0697 | `method/board.md`:57 | A (to code) | C: the whole sentence leaves; its bullet goes |
| R0759 | `method/change-orders.md`:154 | A (to code) | C: the whole sentence leaves |
| R0953 | `method/how-the-factory-works.md`:40 | A (to code) | C: the whole sentence leaves |
| R0967 | `method/how-the-factory-works.md`:64 | A (to code) | C: the whole sentence leaves, to its full stop |
| R1403 | `method/working-with-the-owner.md`:115 | A (to code) | C: the whole sentence leaves |
| R1404 | `method/working-with-the-owner.md`:118 | A (to code) | C: the whole sentence leaves; its bullet goes |

**R0504.** At fc8fca9: "- **The board is the kit's record:** the planner writes its goals, tasks and requirements
(`method/planning.md`), and you `set`, `edit` and rank them with `factory board`. **The kit sets a task's state,
orders, holds and log,** except `planned` to `open`." Now: "- **The board is the kit's record:** the planner writes its
goals, tasks and requirements (`method/planning.md`), and you `set`, `edit` and rank them with `factory board`."
The tail "except `planned` to `open`" is held by code only: `bin/tests/test_review43_set.py`
`test_planned_to_open_still_goes_through_the_opening_gate` (the vault's `set <task> state=open` is not refused as a
state the kit moves; it goes through the kit's opening gate); no word says it now.

**R0583.** At fc8fca9: "- **You never change a task note's `state`, `orders`, `holds` or log:** the kit sets those. The
fence refuses them, and the mail folder." Now: the bullet is gone whole, with its "-". The second sentence leaves too
(WHOLE_SENTENCE): its "them" was the cut sentence's fields.

**R0697.** At fc8fca9: "- **A loop of orders waiting on each other is refused as it is filed,** by name." Now: the
bullet is gone whole, with its "-".

**R0759.** At fc8fca9: "**A requirement that exists unchanged is only warned about,** and is put in the form when it is
next changed." Now: gone; the paragraph reads "... reports it and lets the commit through. Pages outside `Specs/` are
not checked."

**R0953.** At fc8fca9: "**The code order opens only when the inspector has confirmed the tests order,** which freezes
them." Now: gone; the paragraph reads "... and the requirement IDs go on the repository's pending list. Tests follow
the spec: a task that changes built behaviour names the requirements it changes in `replaces:`, ..."

**R0967.** At fc8fca9: "**The form checks it as the console does** and refuses one that cannot run, with the fix; one
written by hand with the Write tool is checked by the fence as it is written, one by Bash is not checked, and one the
console finds invalid is denied with its fix." Now: gone, to its full stop; the paragraph reads "... comes back as a
letter, with the output's log path, never the output. **Every request gets a number, `R-57`, the first time the
owner's console sees it:** name it so in letters." The clause "one by Bash is not checked" is held nowhere now: no
word says it and no code makes it so or otherwise.

**R1403.** At fc8fca9: "- **The write fence refuses a second vault letter to the owner on the same day** unless it asks
`an emergency`, and a vault letter to the owner dated any day but today. The vault files its letters to him with the
Write tool, so the fence can read the `Asking for:` line." Now: "- The vault files its letters to the owner with the
Write tool, so the fence can read the `Asking for:` line." (C69 put "the owner" for "him"; the second sentence stays,
since it names the fence, not the cut sentence.)

**R1404.** At fc8fca9: "- **The drain hook nudges any other agent that files in the owner's mailbox** toward the vault,
once per letter." Now: the bullet is gone whole, with its "-".

## 2. R1139 and R1140: "C: the whole sentence leaves"

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R1139 | `method/spec-system.md`:83 | A (to code) | C: the whole sentence leaves, with R1140 |
| R1140 | `method/spec-system.md`:84 | A (to code) | C: the whole sentence leaves (R1139's) |

Package 17's condition is met: `bin/tests/test_v19_3_requirement_form.py` `test_an_unfitting_one_is_refused` shows the
kit refusing a requirement out of its form (and `test_an_existing_unfitting_requirement_stops_nothing` the warning
only). At fc8fca9: "**The kit checks each requirement a change adds or changes,** refusing one out of the form
(`spec.requirement_form`, or `"warn"`); **one that exists is only warned about.** **The spec changes by change
order:** `method/change-orders.md`." Now: "**The spec changes by change order:** `method/change-orders.md`." Applied
in a27222b.

## 3. R0489: A stays

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R0489 | `agents/vault/charter.md`:49 | A (reason) | A, unchanged |

Package 17 proposed refusing it by K3, to make room for R0504's words; the owner ruled R0504's sentence out whole, and
R0489's reason stays applied. At fc8fca9: "2. **Does it change more than `vault.gap_section_limit` spec sections?
Escalate.**" Now: "2. **Does it change more than `vault.gap_section_limit` spec sections? Escalate:** `factory spec
apply` refuses a gap's change order wider than that." Applied in a27222b.

## 4. The vault's charter and spec-system's other rows: A, as signed

Their marks do not change; they had waited only on the rows above, and were applied in a27222b, each in the table's
words. The vault's charter: R0472, R0514, R0515, R0521, R0522, R0523, R0524 (to code: the words left); R0479, R0490,
R0535, R0536 (reasons, with R0489 above); C1, C2, C8, C10, C11, C12, C87, C88, C91 (two edits); and A3, after R0535's
reason. `method/spec-system.md`: C52 (two edits), C53, C54, C55, C56, C57, C87. The K3 and K4 reasons stay refused
(R0517, R0526, R0533; R1129, R1134, R1142).

## 5. R0069, R0083, R0085: R

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R0069 | `agents/inspector/test-inspector.md`:22 | A (reason) | R |
| R0083 | `agents/inspector/test-inspector.md`:50 | A (reason) | R |
| R0085 | `agents/inspector/test-inspector.md`:51 | A (reason) | R |

A test holds the subagent definition to 500 words, and each reason passes it alone, not all three. As built: the
sentences are as they were at fc8fca9 and now, word for word: "**In a throwaway copy of the repository, never in the
repository itself** (`git worktree add --detach`, removed when you end).", "**Distinguish what you ran from what you
inferred.**" and "**Never quote a personal-data value:** say what kind it is and where."

## 6. R0912: R, its four words go back

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R0912 | `method/housekeeping.md`:11 | A (to code) | R |

No test shows `factory housekeep start` refusing a second start once the first repository is done, and the brief lets
a rule leave the prose only where one does. At fc8fca9 and now, after this amendment: "The kit names one repository of
yours not tidied within `housekeeping.every_days`, never tidied first, or says none is due; **one repository a
housekeeping.**" Before the amendment the branch had "..., or says none is due." with the four words gone. Applied
after this file.

## 7. R1380, R1397, R1400: bold off on the corrected span

| Row | File | Old mark | New mark |
| --- | --- | --- | --- |
| R1380 | `method/working-with-the-owner.md`:67 | A (label, bold off) | bold off on C70's words |
| R1397 | `method/working-with-the-owner.md`:101 | A (label, bold off) | bold off on C69's words |
| R1400 | `method/working-with-the-owner.md`:109 | A (label, bold off) | bold off on C70's words |

C69 and C70 reworded each span, so the row's own words were not on the page to take the bold off; the label still
applies to the corrected words. At fc8fca9: "- **Still waits as before:** a question with no default, ...", "-
**It is written for a design session to read with him:** dense, ..." and "**Run requests are unchanged:** the queue
is not a mailbox." Before this amendment: "- **Still waits:** ...", "- **It is written for a design session to read
with the owner:** ..." and "**Run requests are not mail:** the queue is not a mailbox." Now: "- Still waits: ...", "- It
is written for a design session to read with the owner: ..." and "Run requests are not mail: the queue is not a
mailbox." Applied after this file.

## 8. The other 8 label rows: nothing to do

R0907 (`method/handoff.md`:27, C19 took the bullet), R0941, R0942, R0943, R0944
(`method/how-the-factory-works.md`:14, C6 put "its subagents (its charter names them)" for the four names), R1041 and
R1042 (`method/may-do-without-asking.md`:17, C46 took the table row) and R1332 (`method/vault-workers.md`:51, C60 took
the section): the correction removed the span, so nothing is left to change. Their marks stay A.

## Words after the amendment

Split on white space. Only `method/housekeeping.md` changes in count (+4, R0912's words back); bold off changes none.
A charter under 1,500; a method page or the protocol under 2,000.

| File | Words | Cap | Margin |
| --- | --- | --- | --- |
| `agents/inspector/charter.md` | 1,044 | 1,500 | 456 |
| `agents/millwright/charter.md` | 1,481 | 1,500 | 19 |
| `agents/planner/charter.md` | 1,117 | 1,500 | 383 |
| `agents/trade/charter.md` | 1,492 | 1,500 | 8 |
| `agents/vault/charter.md` | 1,495 | 1,500 | 5 |
| `mail/PROTOCOL.md` | 1,991 | 2,000 | 9 |
| `method/README.md` | 359 | 2,000 | 1,641 |
| `method/board.md` | 1,804 | 2,000 | 196 |
| `method/change-orders.md` | 1,475 | 2,000 | 525 |
| `method/code-style.md` | 906 | 2,000 | 1,094 |
| `method/failure-modes.md` | 617 | 2,000 | 1,383 |
| `method/foundations.md` | 329 | 2,000 | 1,671 |
| `method/gap-hunt.md` | 1,091 | 2,000 | 909 |
| `method/generated-files.md` | 697 | 2,000 | 1,303 |
| `method/handoff.md` | 405 | 2,000 | 1,595 |
| `method/housekeeping.md` | 528 | 2,000 | 1,472 |
| `method/how-the-factory-works.md` | 1,779 | 2,000 | 221 |
| `method/inspection.md` | 963 | 2,000 | 1,037 |
| `method/may-do-without-asking.md` | 541 | 2,000 | 1,459 |
| `method/naming.md` | 368 | 2,000 | 1,632 |
| `method/planning.md` | 1,242 | 2,000 | 758 |
| `method/spec-system.md` | 1,984 | 2,000 | 16 |
| `method/testing.md` | 1,137 | 2,000 | 863 |
| `method/the-loop.md` | 898 | 2,000 | 1,102 |
| `method/vault-layout.md` | 1,040 | 2,000 | 960 |
| `method/vault-workers.md` | 1,157 | 2,000 | 843 |
| `method/working-with-the-owner.md` | 1,698 | 2,000 | 302 |

The test-inspector's definition, held by its own test to 500, is 495 (margin 5).
