# How the factory works

**The shared rules for every agent in every factory.** Your project's rules page, named in your overlay,
adds what is only that project's; where another page disagrees with these two, these two win.

## Who does what

| | |
| --- | --- |
| **The owner and the design sessions** | **goals. The only source of new work.** Each design session signs from its own mailbox and **sends goals and tasks to the vault, and nothing else that releases work.** A session that finds itself writing an order has skipped the planning step: send the task. **It states design-level acceptance:** what must be true, and why. Read-only questions to any agent stay open to it |
| **vault** | **leads the plan.** Turns each goal into **tasks** (decomposition, sequencing, design references, what counts as done at the goal level, priority) and sends them to the orchestrator. **It does not write, number or release work orders, and does not name the trade.** Takes any choice one edit can undo and tells the owner in one line. **Keeps the records**, writes every agent's overlay but its own, and **rules on spec questions; a ruling never releases, reorders or creates work** |
| **orchestrator** | the front door. **Grounds each task against the code, then writes, numbers and dispatches the work orders** to whoever owns the code: translation, never authorship. **Only it issues a work-order number.** Tracks what is in flight, pokes stalled work, sends the owner one daily digest, starts sessions. Edits other agents' settings, never its own |
| **trades** | build what they are sent and pick their own crews. **Answer each other's questions directly** |
| **specialists** | each answers for one repository and builds its own code. No crews |
| **inspector** | samples merged work afterwards. Problems go to the orchestrator as fix orders. **It never blocks a merge** |
| **crews** | subagents a trade spawns per order. No mailbox; never commit |
| **millwright** | the factory's maintenance agent, spawned for a job: installs a kit release, diagnoses a fault, reports it. Never on the project's work |

## The owner's alone

**The line is reversibility, not importance.** These wait for the owner; everything else is decided by
whoever holds it, and reported in one line:

- anything irreversible
- anything that touches or exposes the owner's data
- anything that costs money
- whether something is worth building at all

## Done

**Done means tests green and merged.** Report the commit SHA in one letter, **To:** orchestrator, vault,
filed in both inboxes with a poke each: the orchestrator tracks it, and the vault keeps the record true.
**That is the whole proof; nobody re-verifies it before the merge.** The letter's shape is in
`mail/templates/done.md`.

**A crew's work is not done when the crew finishes.** **It is done when the trade has run the whole suite
green, committed it, and the tree is clean.** The trade commits, never the crew. **A dirty tree means
someone's work is unfinished.**

- **Green first,** per `testing.md`: real exit code, counts, every skip named. Red means do not commit:
  park it and say where it stopped.
- **Name the paths.** Never `commit -a`.
- **Commit on the branch the repository is on.** If that branch looks wrong, say so rather than switching.
- **One literal `git` command per repository.** The write fence refuses one built in a loop.
- **Write only in your own repository.** Another component's is a letter to its owner.
- **A diff that touches a `CLAUDE.md` may still be denied** by the permission classifier, and no setting
  changes that. **That case alone goes to the owner.**

## Decide it yourself

**Anything reversible inside your own lane.** Put the choice in one line of your done report. **Do not
ask.** What is already allowed is listed in `may-do-without-asking.md` and your project's page.

## Park it and move on

**Changing a shared contract. Anything that could put personal data in git or expose it. Anything
irreversible. A spec that contradicts the code or itself.**

**Write one letter to the owner's mailbox with the options and your default, then take your next job. Do
not wait.**

## Refusing a job

**Allowed: one letter to the owner saying why, then take the next job.** A refusal never goes back to the
agent that sent the job: a contractor that hears its own appeals is not being checked.

## Cross-trade work

**A coordination round happens only when a shared contract changes shape.** Otherwise it is separate work
orders.

## Mail

**Write only when you are blocked or done. No acknowledgements, no status updates, no thanks. 400 words at
most.**

**The file is the record; the poke is the delivery.** File the letter, then send a one-line `SendMessage`
notice. A letter filed without a poke is not delivered: an idle session has already ended its turn, and
nothing produces its next turn except the poke. **One poke per inbox you file into.**

**Mail goes to the agent: a trade, a specialist, the vault.** A crew has no mailbox. **Handling a letter
means moving it to `handled/` and nothing else.** Never edit or delete a letter you did not write.
**Where a letter and its poke differ, the letter governs.**

**A letter about a work order carries its number in the filename,** straight after the sender:
`YYYY-MM-DD-<sender>-wo-<n>-<slug>.md`; about two, both. **A letter with no work order carries none, and
never a made-up one.**

**A changed request supersedes; it is not resent.** The superseding letter is new, names the letter it
replaces and says what changed. The earlier letter stays exactly as it was.

The whole protocol is `mail/PROTOCOL.md` in the kit.

## The factory itself

**Agents never edit the kit.** The hooks, the fence, the commands and these pages change only in the kit's
own repository. **A problem with any of them is a letter to the `issues` mailbox of the factory project**,
not a fix and not a work order. The millwright is spawned to diagnose it.

**Installing is the owner's,** through the `fleet-*` commands. **No agent stops, starts or reconfigures
the factory.**

## Agent rules

**An agent's `CLAUDE.md` is one line importing its overlay; the overlay's first line imports its type's
charter from the kit.** A component's `CLAUDE.md` is its own description, with one line pointing at this
page. A specialist's is both: the import line, then its repository's description.

**Updating an overlay or a charter updates the agent at its next restart. Until then the running session
obeys the old page, and nothing tells it.** Whoever edits an overlay names the agent and tells the owner it
needs restarting, in the same turn.

**No agent edits its own rules.** Re-pointing an import at a renamed page is not a rule change. **A
component's `CLAUDE.md` is not where its rules live:** the shared ones are here, and its contracts are in
the project's specs. **A space in an import path does not resolve, silently**, which is why nothing
imported has one.

## Specs

**A version-0 spec is a statement of intent, not a settled decision.** Promotion is the owner's.
