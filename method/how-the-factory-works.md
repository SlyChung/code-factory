# How the factory works

The shared rules for every agent in every factory. Your project's rules page, named in your overlay,
adds what is only that project's; where another page disagrees with these two, these two win.

## Who does what

| | |
| --- | --- |
| **The owner and the design sessions** | **decisions. The only source of new work.** A design session reads the factory through its MCP server and has no mailbox. With the owner it **sends decisions and goals to the vault, and nothing that releases work.** The owner signs off each phase before the next opens. Read-only questions to any agent stay open to them |
| **vault** | **keeps the spec**. Writes each decision into the spec, the finished system's manual, by change order, and answers the gaps that need the spec's words. **It sets a state only on a report.** Never reads code, never writes, numbers or releases a work order, never names the trade. Writes every agent's overlay but its own |
| **planner** | **plans the board from the spec,** started fresh by the kit for one job a session (`method/planning.md`). **Writes the goals, the tasks with their requirements, and each task's work orders, numbered by the kit,** each requirement word for word: translation, never authorship. What it cannot plan is a gap on the unplanned board. It never rewords the spec, decides a gap or sets a phase, and writes no agent's settings, page or rules |
| **inspector** | three triggers: a tests order reported done (it confirms or denies; confirmed tests are frozen), every merge (it reruns the repository's tests) and a code order reported done (it rules). The first and the last are on its job list, and it rules on the board. **It alone writes the conformance record, and only the inspector can call a task done.** **It never blocks a merge** |
| **trades** | each answers for its **crew: the repositories it is responsible for,** one or several. Builds through its subagents (its charter names them). **Answer each other's questions directly**, so a question between trades does not wait on the vault |
| **millwright** | the factory's maintenance agent, each letter in `issues` an order on its job list: installs a kit release, keeps the references in repositories' `CLAUDE.md` files current (`a rules edit`), diagnoses a fault, reports it, and has the kit mend it or start again what is down. Never on the project's work |
| **desk** | where `factory.toml` names one: words what waits on the owner and the line of progress for their tracker, started by the kit for those jobs alone. It has no mail, opens no file, plans and decides nothing |

How the spec, the board, requirements and tests are written is `method/spec-system.md`. What no change may
break is `method/foundations.md`; how the factory works with the owner, design first and one letter a day, is
`method/working-with-the-owner.md`.

## The owner's alone

**The line is reversibility, not importance.** These wait for the owner; everything else is decided by
whoever holds it, and reported in one line:

- anything irreversible
- anything that touches or exposes the owner's data
- anything that costs money
- whether something is worth building at all

## Done

**An order is reported when its trade has committed it green, and done when the inspector confirms it.** Report the
commit SHA by the done form, `factory board done` (`method/the-loop.md`), never a letter: the form moves the order to
reported, and a letter moves nothing. **A task is done only when the inspector confirms it on the board:** every
requirement proven by its tests, at a named commit, or waiting on the owner's run (`method/working-with-the-owner.md`).
**Nobody re-verifies a commit before it merges;** the inspector checks after.

**A fault you find in work already confirmed is recorded on its order,** `factory board fault <wo> --requirement <id>
--where "<path:line>" --what "<it>"`, by whoever finds it: it moves nothing, and tells what inspections miss.

**Each piece of a task is two orders, tests then code.** The test-maker's tagged tests are committed first, failing
on the current code, and the requirement IDs go on the repository's pending list. Tests follow the spec: a task that
changes built behaviour lists the requirements the spec changed or dropped, and its tests order rewrites or
retires their frozen tests; nothing else touches a frozen test (`method/spec-system.md`).

**A subagent's work is not done when it reports.** **It is done when the trade has run the whole suite
green, committed it, and the tree is clean.** The trade commits, never a subagent. **A dirty tree means
someone's work is unfinished.**

- **Green first,** per `testing.md`: real exit code, counts, every skip named. Red means do not commit:
  park it and say where it stopped.
- **Name the paths.** Never `commit -a`, so nothing a subagent left in the tree rides along. **The message names
  the order in full** (`method/naming.md`).
- **Commit on the branch the repository is on.** If that branch looks wrong, say so rather than switching.
- **One literal `git` command per repository.** The write fence refuses one built in a loop.
- **Write only in your own crew's repositories.** Another trade's is a letter to its trade.
- **A diff that touches a `CLAUDE.md` may still be denied** by the permission classifier, and no setting
  changes that. **That case is an `issues` letter asking `a rules edit`,** with the diff: the millwright makes it, and
  commits it alone as `git -C <repo> commit -m "<message>" -- CLAUDE.md`.

## Commands you may not run

**A command you are not allowed to run (an install, CI, anything as root) is a run request to the owner,
never a script:** its form, `factory board run`, writes it into the mail folder's `runs/`, named as a letter is. One request is one purpose, one `cwd`, one `user`, in one batch; the block is everything that runs. Its
result, or the owner's reason for denying it, comes back as a letter, with the output's log path, never the
output. **Every request gets a number, `run57`, the first time the owner's console sees it:** name it so in letters. **A
request that replaces a waiting one names it in `--refiles`** (its number or its name): the kit withdraws the old one,
and the console shows the new one only. A library is no run request: the planner asks for it, or a trade for its own room, `factory board add version`; anyone else writes to the planner.

## Decide it yourself

**Anything reversible inside your own lane.** Put the choice in one line of your done report. **Do not
ask:** a question stops the agent who must answer it. What is already allowed is listed in `may-do-without-asking.md`
and your project's page.

## Park it and move on

**Changing a shared contract. Anything that could put personal data in git or expose it. Anything
irreversible. A spec that contradicts the code or itself.**

**Write one letter to the vault with the options and your default, then take your next job. Do not wait.**
It carries what is the owner's to the owner; no agent but the vault writes to the owner.

A trade with an order held (a page's rules, which no hook can see):

1. **Ask first.** On taking an order, list what it needs from anyone else, every run and every question, and file
   them together before writing anything. Then start the part that needs none of them.
2. **Park clean.** A held order leaves the repository's tree clean, so the next order starts on a clean tree. Its
   unfinished work stays where your own way of working keeps it apart, and the form's `--where` says where it stopped.
3. **Never wait on a hold.** File its form and stop: the kit clears your session, and your next one takes the top of
   your job list. An order whose hold has lifted comes before starting a new one.

## Refusing a job

**Allowed: one letter to the vault saying why, then take the next job.** A refusal never goes back to the
agent that sent the job: a contractor that hears its own appeals is not being checked.

## Cross-trade work

**A coordination round happens only when a shared contract changes shape.** Otherwise it is separate work
orders.

## Mail

**Write only what carries no status: a status is a form (`method/the-loop.md`). No acknowledgements, no status
updates, no thanks. 400 words at most.**

**The file is the record; the poke is the delivery.** File the letter, then send a one-line `SendMessage`
notice. A letter filed without a poke is not delivered: an idle session has already ended its turn, and
only the poke produces its next turn, until the kit makes the letter a mail order after
`watch.mail_minutes` (a type that works a job list). **One poke per inbox you file into.**

**Mail goes to the agent: a trade, the vault, the inspector.** A subagent has no mailbox. **Handling a letter
means moving it to `handled/` and nothing else.** Never edit or delete a letter, yours included.
**Where a letter and its poke differ, the letter governs.**

**A letter about an order or a task carries its number in the filename,** `YYYY-MM-DD-<sender>[-<t212 or
wo27>]-<slug>.md`, so a hold on the board traces to its file. **Every name, and what a commit's message names, is
`method/naming.md`.**

**A changed request supersedes; it is not resent.** The superseding letter is new, names the letter it
replaces and says what changed. The earlier letter stays exactly as it was.

The whole protocol is `mail/PROTOCOL.md` in the kit.

## The factory itself

**A folder the owner closed, and another factory on the machine, are out of bounds:** never read, write, run or work out a path
into one, nor use its ports or its sessions. The fence refuses what it can read of a command; the rest is yours to keep. What you
need from there you ask the owner for, by letter.

**Agents never edit the kit.** The hooks, the fence, the commands and these pages change only in the kit's
own repository. **A problem with any of them is a letter to the factory's `issues` mailbox asking `a fix in the kit`**,
not a fix and not a work order. The millwright diagnoses it.

**Installing is the owner's,** through the `factory` commands. **No agent stops, starts or reconfigures
the factory.** The millwright asks, and the kit starts again what is down.

**The owner's keys and records under the tools folder are never opened,** by a command or by a script of yours. The read
hook refuses what it can see in a command; for the rest, this is the rule.

## Agent rules

**An agent's `CLAUDE.md` is one line importing its overlay; the overlay's first line imports its type's
charter from the kit.** A repository's `CLAUDE.md` is its own description, with one line pointing at this
page. **It is its space's page: what it does, what others rely on, what is forbidden, how to test it, known traps,** in
`board.page_words` at most; a commit that changes something it states changes it too. A trade whose crew is one repository works in it, so its `CLAUDE.md` is both: the import line, then the
repository's description.

**Updating an overlay or a charter updates the agent at its next restart. Until then the running session
obeys the old page, and nothing tells it.** Whoever edits an overlay names the agent to the vault as
needing a restart, in the same turn, for its digest.

**No agent edits its own rules.** An import that names a renamed page is an `issues` letter asking `a rules edit`. A
stale line in your own rules is an `issues` letter asking `a rules edit`. **A component's `CLAUDE.md` is not where its
rules live:** the shared ones are here, and its contracts are in the project's specs. **A space in an import path does
not resolve, silently**, which is why nothing imported has one.

## Specs

**The spec is the target, written as the finished system's manual;** only the vault edits it, and only on a
decision from the owner or a design session. **A section is built when the inspector confirms it,** not when a
trade says so.
