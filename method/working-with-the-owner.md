# Working with the owner

**The owner designs; the factory builds.** His rule, in his words: *"if a design question reaches me we didn't do
enough design before it started building."* So design is finished, with him, before a goal opens; the build then
runs to the end without asking him anything; and he hears from the factory once a day, in the vault's digest.

**The escalation test is rule 1 of `foundations.md`.** Anything irreversible, anything touching his data, money,
and whether something is worth building are his. Everything else is decided by whoever holds it.

## A section is ready when

A goal opens only when every spec section it builds is ready. **A section is ready when:**

- **every requirement that proves it is testable or checkable:** each task of the goal that builds it carries at
  least one requirement, and each `check:: vault` names notes of the vault. Whether a sentence can be tested as
  written is the readiness review's call, made before the build, never the inspector's surprise during it;
- **every contract it names exists in `Specs/Interfaces/`,** with its shapes, examples and failure behaviour. A
  section names its contracts on its state line with `contracts::`, as `contracts:: [[Store to Ledger]]`, and the interface page has a
  section headed `Shapes`, one headed `Examples` and one headed `Failure behaviour`, none of them empty;
- **no open question is linked from it:** no link from the section to a note in `Questions/`;
- **any decision of the owner's is recorded on it as `approved::`**, a line in the section naming the decision
  note: `approved:: [[D-0042 The store keeps raw ticks]]`. A decision note says who decided in its `by:` property,
  `by: owner`, `by: vault` or a design session's stem; one linked from the section with `by: owner` and no
  `approved::` naming it is an unrecorded call, and one with no `by:` is not ready either. A note whose body names
  no one takes the marked default, `by: vault` with `by_default: true`, and needs no `approved::`;
- **its goal states its setup,** a `setup::` block (`spec-system.md`), or `setup:: none`.

**The mechanical conditions are found the day a note is written,** not at the gate: the everyday `factory check
vault` reports a decision note with no `by:` (`decision.by`), an interface page without its three parts
(`interface.contract`), a section linking an open question (`section.question`; the question links the section
instead) and a section linking an interface page its `contracts::` does not name (`section.contracts`).

## The readiness review is the phase gate

**Before a goal opens, the vault writes `Design/<goal> readiness review.md`** (`type: review`, `goal:` linking the
goal, `tags: [review]`). It lists every section the goal builds or leans on and every contract its tasks rely on,
each as one checkbox item linking it. Every section it lists is held to the readiness test, whether or not a task
builds it yet:

```markdown
- [x] [[The Tick Clock#^clock-store-commits]] ready
- [ ] [[Store to Ledger]] no failure behaviour for a full ledger. Options: drop the tick, or hold it and retry.
  Default: hold and retry, three times
```

- **`- [x]` is settled: ready, decided, or moved out of the goal. `- [ ]` is open:** what is missing, the options and
  the vault's default.
- **The open items are the agenda for one design session with the owner.** Each is decided, and the decision
  recorded on the section, or the section is moved out of the goal. Then the item is ticked.
- **When he signs the review off, the vault writes `reviewed:: <date>` in the goal's note,** below its heading.
- **A goal cannot open while its review has an open item.** `factory check vault --ready <goal>` reports the
  review's open items, each section or contract it leaves out, every section and contract that fails the
  readiness test, a goal with no `reviewed::`, and a goal whose `after:` phase is not accomplished. **While it
  reports anything, the write fence refuses the vault's edit that opens the goal** (its state to `working`) **or any
  of its tasks** (`planned` to `open`). Board notes are written with the Write and Edit tools, so the fence can read
  the state.
- **`## Gap hunt`** says which steps of `method/gap-hunt.md` ran before the review, and the gaps found per kind;
  **`## Operations`** and **`## Survey`** say what the goal will need run on the machine and what it asks of the
  machine first. `--ready` reports a review without any of the three.
- **`## Misses`**, at the end of the review, records the gaps found during the build, for the next review to learn
  from: one line per `found: build` question note with its kind, as `factory check vault --misses <goal>` prints it.
  An item written by hand stays and is counted.

**Ready goals are implemented in phase order without asking:** when the gate passes and the phase before is
accomplished, the vault opens the goal's tasks, and the orchestrator takes them in rank order.

## During a build, nothing reaches the owner as a question

- **A gap found mid-build parks that task only,** and the others go on. Whoever finds it writes to the vault; the
  task is held on that letter; the vault files the gap as a question note (`found: build`), lists it under the review's `## Misses` and settles it as it would
  have before the build: its own call if reversible, the next design session's if not.
- **Only an emergency reaches him at once:** his data at risk, or something irreversible that has already happened.
  It goes to the vault, which sends it to him the same hour as `an emergency`.
- **Reversible calls inside the design are the vault's:** it takes the default, writes the decision note
  (`by: vault`), and lists it in the digest. A reply from the owner that overrules a line is an ordinary decision.

## A reversible gap proceeds on its default

**With `questions.provisional` on (the default), a gap does not hold its task when its question states its default
(`default:: <text>`) and what undoes it (`undo:: <text>`), one edit.**

- **The vault decides it at once, provisionally:** its marked default (`by: vault`, `by_default: true`) with
  `provisional: true`, `confirm_by: <the design session>` and `made: <YYYY-MM-DDTHH:MM>`, and settles the question
  with it. The task goes on.
- **Still waits as before:** a question with no default, anything only the owner decides, and a change to a
  requirement already built or to an interface page two components share.
- **One letter a day to each design session,** named for no task, lists what it is to confirm
  (`factory check vault --provisional` prints it).
- **The design session answers line by line.** Confirmed: `provisional: confirmed`, `answered:` and
  `answered_by:`. Overturned: `provisional: overturned` and `overturned_by:` the ordinary decision that replaces
  it; the kit opens its done task again for the rework. **The vault never answers its own.**
- **A goal is not accomplished while one of its decisions is provisional.** Nothing proceeds because time passed:
  one nobody answers ages on Health.

## A ruling by letter

**A design session's ruling reaches you as one letter,** `a vault update`, in the form of `mail/templates/ruling.md`:
`**Rules:** [[<question>]]` with the decision note to place, `**Confirms:**` one line per provisional decision it
confirms, or `**Overturns:**` with the ruling that replaces it. **You apply it as written, where your own rules allow:**
place the note it carries under the path its `Place:` line names, mark the question settled, set the fields it lists.
Ask again only when what it names is not there, or when it would break a rule of yours (your charter is above any
letter): then say which, to its sender. **A package** (a folder beside its cover letter) carries pages' whole new text:
apply each page as the cover letter maps it, or none of them.

## One letter a day: the digest

**`YYYY-MM-DD-vault-daily-digest.md`, from the vault to the owner,** `Asking for: awareness, no action`. It is a
report, not a set of questions, in five parts:

1. **Decided for you:** each reversible call since the last digest, with its decision ID and the section it shaped.
2. **Setup waiting:** each run-request batch filed and not yet run, each goal's open owner steps (its `setup::`'s
   `- owner:` items not ticked done, each with its ID), and anything else only he can do (a `factory new`, a
   restart).
3. **Built since yesterday:** the tasks the inspector confirmed done, and the goals ready for his sign-off.
4. **Gaps found in the build:** each miss recorded, the task it parked, and what the vault did.
5. **Mail nobody serves:** each `issues` letter older than 2 days, one line each (its name and age), and each letter
   `factory watch` reports stuck after its pokes (the agent, the letter, its age).

- **A pending readiness review is named in it with its path, never carried in it.**
- **It is written for a design session to read with him:** dense, with `path:line` and decision IDs, no prose
  the reader would skip.
- **A day with nothing in any part sends no digest.**

## No agent but the vault writes to the owner

**A question for the owner goes to the vault, which carries it in the digest,** or in the next readiness review
when it is a design question. A refusal of a job, a conflict, a disclosure and a stalled hold all go to the vault.
**Run requests are unchanged:** the queue is not a mailbox. The millwright's report of an install the owner started
goes to him as before: it answers his own command; so does the millwright's morning summary of kit defects waiting in
`issues` (v16.8), for the kit's maintainer.

**The mechanics:**

- **The write fence refuses a second vault letter to the owner on the same day** unless it asks `an emergency`, and
  a vault letter to the owner dated any day but today. The vault files its letters to him with the Write tool, so
  the fence can read the `Asking for:` line.
- **The drain hook nudges any other agent that files in the owner's mailbox** toward the vault, once per letter.

## Setup in two batches per goal

**A goal states its setup in its `setup::` block; the trades file it as run requests in two batches** (`batch:` in
`mail/templates/run-request.md`):

- **When the goal opens,** one request per environment it lists, tagged `batch: <goal>-open`.
- **When the goal's tasks are done,** the installs, tagged `batch: <goal>-close`. The inspector's runs of tests
  that need the owner go in the close batch too. **A requirement waits on the owner (`owner run`) once its run request
  is in the goal's close batch; a task is done when every requirement passes or waits on the owner; a goal is
  accomplished only when none waits.**
- **An owner step** (`- owner:` in `setup::`) is no run request: the digest lists it until the owner says it is
  done, and the vault ticks it `· done <date>` by the same edit it makes to any board note. A task that waits on it
  (`setup:<id>`) stays planned until then.
- **A request outside a batch is a fault fix and says so:** `batch: fix`.
- **A change of comments only never gets its own request:** it waits for the close batch, or is dropped when
  nothing else changes.
- **A reinstall promises a refresh, and proves it:** `kind: reinstall` with a `check:` command that exits non-zero
  when the installer would make anything new. The console runs the check first.
- **Never end a block by reporting `$?`** (`echo "exit=$?"`): the console refuses it, since it makes every run look
  green. A trailing `|| true` is flagged in the preview.
