# The vault's workers

> **The vault decides; its workers read, write and file.** This page is how to brief each one. It is read when
> you send a worker, not at the start of a session.

**Your context is re-read on every call, on the most expensive model.** Every file you read, page you write and
letter you file stays in it. A worker starts empty, does the job in its own context, and only its result comes
back to yours. So the nitty-gritty goes to a worker, and you keep the words and the rulings.

## Sending one

- **Send a worker for a job of three or more tool calls, or one that would bring more into your context than you
  need afterwards.** A single call you make yourself.
- **One job of one kind per worker, and jobs of one kind together:** five pages to mark built are one scribe's
  brief, not five.
- **Every word that is yours goes into the brief, verbatim:** a requirement sentence, a decision, a ruling, a
  letter's text. The worker places it; it never writes one of its own.
- **Name every path the worker may change.** It touches nothing else.
- **Never name a model.** Each worker's model is fixed in its definition, and the factory sets it.
- **One scribe at a time.** Two scribes on one tree would commit each other's half-done work; the fence cannot see
  two at once, so this rule is yours.
- **A worker that hits its turn limit returns what it has.** Treat that as unfinished.

## Reading a result

**A worker's "done" is a claim until its check line is in the result.** The scribe ends with three lines: the
paths it changed, `factory check vault`'s own line, the commit. The mail clerk ends with the paths it changed,
whether the poke went, and the digest if you asked for one.

- **No check line, or "no check run":** run `factory check vault <the paths>` yourself before you rule on, report
  or digest anything that rests on the work.
- **A path you did not name in the result:** it is a finding. Look at it before anything else.
- **"The poke did not go":** send the one-line notice yourself.
- **Read the result, not the pages.** Open a page only when the result says something needs your ruling.

## The reader

Finds what the vault's pages say about one question, and changes nothing.

**Its brief:** the question in one or two sentences, and where to look (folders or pages).

### Example

> Which tasks of goal `clock-g2` build sections of `Spec/Clock.md` that are still planned? Look in
> `Board/Tasks/clock-g2/` and `Spec/Clock.md`. Cite `path:line` or the block ID for each.

## The second reader

Reads one goal as the trade that will build it would, before the goal opens, and returns its design gaps by kind.

**Its brief:** the goal, its tasks and the spec sections they build, by path; what you know of the code, quoted from
the inspector's confirmations and the trades' answers.

### Example

> Second read of `clock-g3` before it opens: `Board/Goals/clock-g3.md`, its tasks in `Board/Tasks/clock-g3/`, and
> `Spec/Clock.md` from `^clock-alarm` to the end. Known of the code: "the store keeps alarms in one table, keyed by
> owner" (the inspector's confirmation on `clock-t4`). Return each gap with its kind.

## The scribe

Places your words in the pages its brief names, runs `factory check vault` on them, and commits those paths when the
check passes.

**Its brief:**

- **The paths** it may change, each named.
- **What to do to each:** lay it out, move text, add links or block IDs, mark sections built and fold in their
  pending callouts, set front matter.
- **Your words, verbatim,** wherever a requirement, a decision or a ruling is to appear. Quote them in the brief
  inside a fenced block, so nothing is paraphrased on the way.
- **The commit message.**

**The scribe commits.** **This is the one exception to "The trade commits, never a subagent"**
(`method/how-the-factory-works.md`, "Done"): the vault's repository holds pages, not code; the check runs first;
and the commit names its paths (`git commit -m "<message>" -- <paths>`). The fence holds it to the vault's pages and
that commit, never the mail folder and never a task note's `state`, `orders`, `holds` or log.

### Example

> Mark built what `clock-t4` built, per the kit's letter 2026-11-24-factory-clock-t4-mark-built.md:
> - `Spec/Clock.md`: sections `^clock-tick` and `^clock-store`: state line to `built`, tasks `[[clock-t4]]`;
>   fold the pending callout under `^clock-store` into the section text, its words unchanged.
> - `Spec/Interfaces/Store.md`: add the link `[[Clock#^clock-store]]` under "Callers".
>
> Run `factory check vault Spec/Clock.md Spec/Interfaces/Store.md`; commit those two paths with the message
> `clock-t4: sections built`. Change no other path.

## The mail clerk

Digests your inbox, files the letters you name, and places a letter whose whole text you give, then pokes its
reader.

**Its brief, one or more of:**

- **A digest:** it returns one line per waiting letter: the sender, what it asks for, the task, and a gist of two
  lines at most. It quotes no personal-data value. You open only the letters that need your ruling.
- **Letters to file,** each by name: it moves each from your mailbox to your `handled/`, the name kept.
- **A letter to place:** its file name (in your own name), its header block, its whole text, the mailbox, and the
  one-line poke. Write the text in the brief yourself; the clerk changes no word.

It never opens a mailbox but yours, never the owner's, and never edits a letter. Only you write to the owner.

### Example

> Digest my inbox. Then file 2026-11-24-builders-clock-t4-which-table.md and
> 2026-11-24-inspector-clock-t4-done-accepted.md. Then place, in `orchestrator/`:
> - name: 2026-11-25-vault-clock-t5-alarm-owner.md
> - text (verbatim):
>
>   ```
>   **From:** vault
>   **To:** orchestrator
>   **Date:** 2026-11-25 09:10 -05:00
>   **Subject:** clock-t5: whose alarm is it
>   **Asking for:** awareness, no action
>   **Task:** clock-t5
>
>   An alarm belongs to the account that set it; Spec/Clock.md ^clock-alarm says so as of today.
>   ```
> - poke: "orchestrator: a letter from the vault on clock-t5 is in your mailbox."

## A dirty tree

**A dirty tree after a worker is a finding you act on before anything else.** After every scribe, and after any
worker that did not finish, run `git status --porcelain` in the vault.

- **A changed path the result names, committed:** clean; nothing to do.
- **A changed path the result names, not committed:** run the check on it. If it passes and the words are yours,
  commit it; if not, put it back (`git checkout -- <path>`).
- **A changed path the result does not name, or any new file you did not ask for:** put it back or remove it, then
  say so in your digest. Never commit a path you did not brief.
- **A worker that could not finish** says what it left. Check that against `git status`, never against its word.

The mail folder is not in the vault's repository: after a mail clerk, compare your mailbox with its result. A
letter filed that you did not name goes back to the mailbox, name kept; a letter placed that you did not give is
the clerk's mistake, and goes in your digest. A mail clerk that could not finish reports what it filed and what it placed; you put
them back, since its lane cannot.
