# Working with the owner

**The owner designs; the factory builds.** The owner's rule: *if a design question reaches the owner, not
enough design was done before the build started.* So design is finished, with the owner, before a goal opens; the build
then runs to the end without asking the owner anything; and the owner hears from the factory once a day, in the vault's
digest.

**The escalation test is rule 1 of `foundations.md`.** Anything irreversible, anything touching the owner's data,
money, and whether something is worth building are the owner's. Everything else is decided by whoever holds it.

## A section is ready when

**Each condition a section fails is a gap on the unplanned board** (`method/board.md`), which holds its goal from
opening. A section is ready when:

- **every requirement that proves it is testable or checkable:** each task of the goal that builds it carries at
  least one requirement, and each `check:: vault` names notes of the vault. Whether a sentence can be tested as
  written is settled before the build (an `untestable` gap), never the inspector's surprise during it;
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

## A goal opens when it is planned

**A phase opens and closes by the owner's `sign`. Inside an open phase the kit opens a goal** (`planned` to `working`,
at its floor pass) **when every goal it comes after is accomplished and no open gap at goal or task level holds it.**
A gap holds the goals and tasks it names, a task its goal, and a gap naming none every goal of its phase. Nothing is
signed before a goal opens.

- The unplanned board (`factory board unplanned`, or the factory MCP server's `unplanned`) lists every open gap:
  its level (scope, goal, task, order), phase, kind, what is missing, what it holds up, and who has it since when: the
  planner for a task with no work orders, the vault for a gap that needs words in the spec, the owner for one the
  vault escalated. It is a design session's agenda with the owner.
- **A gap closes when the change that fills it lands,** and keeps what closed it.
- **A goal already open stays open** when a gap is filed after it; a task an open task gap names stays planned.
- The goal's note carries `## Operations` and `## Survey` (`method/gap-hunt.md`, step 6).

## During a build, nothing reaches the owner as a question

- **A gap found mid-build parks that task only,** and the others go on. Whoever finds it writes to the vault; the
  task is held on that letter; the vault files the gap as a question note (`found: build`) and on the unplanned board, and settles it as it would
  have before the build: its own call if reversible, the next design session's if not.
- **Only an emergency reaches the owner at once:** the owner's data at risk, or something irreversible that has already
  happened. It goes to the vault, which sends it to the owner the same hour as `an emergency`.
- **Reversible calls inside the design are the vault's:** it takes the default, writes the decision note
  (`by: vault`), and lists it in the digest. A reply from the owner that overrules a line is an ordinary decision.

## A reversible gap proceeds on its default

**With `questions.provisional` on (the default), a gap does not hold its task when its question states its default
(`default:: <text>`) and what undoes it (`undo:: <text>`), one edit.**

- **The vault decides it at once, provisionally:** its marked default (`by: vault`, `by_default: true`) with
  `provisional: true`, `confirm_by: <the design session>` and `made: <YYYY-MM-DDTHH:MM>`, and settles the question
  with it. The task goes on.
- Still waits: a question with no default, anything only the owner decides, and a change to a
  requirement already built or to an interface page two components share.
- **The digest lists what waits to be confirmed** (`factory check vault --provisional` prints it), and a design session
  reads the same list in the MCP server's `questions`.
- **The design session answers line by line.** Its answer comes in the owner's ruling or change order. Confirmed: `provisional: confirmed`, `answered:` and
  `answered_by:`. Overturned: `provisional: overturned` and `overturned_by:` the ordinary decision that replaces
  it; the kit opens its done task again for the rework. **The vault never answers its own,** since the design session's
  confirmation is the check on it.
- **A goal is not accomplished while one of its decisions is provisional,** since an overturn would reopen its work.
  Nothing proceeds because time passed:
  one nobody answers ages on Health.

## A ruling by letter

**A ruling of the owner's reaches you as one letter,** `a vault update`, in the form of `mail/templates/ruling.md`:
`**Rules:** [[<question>]]` with the decision note to place, `**Confirms:**` one line per provisional decision it
confirms, or `**Overturns:**` with the ruling that replaces it. **You apply it as written, where your own rules allow:**
place the note it carries under the path its `Place:` line names, mark the question settled, set the fields it lists.
Ask again only when what it names is not there, or when it would break a rule of yours (your charter is above any
letter): then say which, to its sender, in reply to that letter and before you file it. A package (a folder beside its cover letter) carries pages' whole new text:
apply each page as the cover letter maps it, or none of them.

## One letter a day: the digest

**`<date>-<vault stem>-daily-digest.md`, from the vault to the owner,** `Asking for: awareness, no action`. It is a
report, not a set of questions, in six parts:

1. **Decided for you:** each reversible call since the last digest, with its decision ID and the section it shaped.
2. **Setup waiting:** each run-request batch filed and not yet run, each goal's open owner steps (its `setup::`'s
   `- owner:` items not ticked done, each with its ID), and anything else only the owner can do (a `factory new`, a
   restart).
3. **Built since yesterday:** the tasks the inspector confirmed done, and the goals ready for the owner's sign-off.
4. **Gaps found in the build:** each miss recorded, the task it parked, and what the vault did.
5. **Mail nobody serves:** each `issues` letter older than 2 days, one line each (its name and age), and each letter
   `factory watch` reports stuck after its pokes (the agent, the letter, its age).
6. **Waiting to be confirmed:** each provisional decision, from `factory check vault --provisional`.

- It is written for a design session to read with the owner: dense, with `path:line` and decision IDs, no prose
  the reader would skip.
- **A day with nothing in any part sends no digest.**

## No agent but the vault writes to the owner

**A question for the owner goes to the vault, which carries it in the digest,** or on the unplanned board when it
is a design question. A refusal of a job, a conflict, a disclosure and a stalled hold all go to the vault.
Run requests are not mail: the queue is not a mailbox. The millwright's report of an install the owner started
goes to the owner directly: it answers the owner's own command; so does the millwright's morning summary of kit defects
waiting in `issues`, for the kit's maintainer.

The mechanics:

- The vault files its letters to the owner with the Write tool, so the fence can read the `Asking for:` line.

## Setup in two batches per goal

**A goal states its setup in its `setup::` block; the trades file it as run requests in two batches** (`--batch` of
`factory board run`):

- When the goal opens, what its tasks need before they start, tagged `batch: <goal>-open`. Environments are none of it: the kit
  builds them, and a library goes on the list by `factory board add version`.
- When the goal's tasks are done, the installs, tagged `batch: <goal>-close`. The inspector's runs of tests
  that need the owner go in the close batch too. **A requirement waits on the owner (`owner run`) once its run request
  is in the goal's close batch; a task is done when every requirement passes or waits on the owner; a goal is
  accomplished only when none waits.**
- An owner step (`- owner:` in `setup::`) is no run request: the digest lists it until the owner says it is
  done, and the vault ticks it `· done <date>` by the same edit it makes to any board note. A task that waits on it
  (`setup:<id>`) stays planned until then.
- **A request outside a batch is a fault fix and says so:** `batch: fix`.
- **A change of comments only never gets its own request:** it waits for the close batch, or is dropped when
  nothing else changes, since each request costs the owner a run.
- **A reinstall promises a refresh, and proves it:** `kind: reinstall` with a `check:` command that exits non-zero
  when the installer would make anything new. The console runs the check first.
- A trailing `|| true` is flagged in the preview.
