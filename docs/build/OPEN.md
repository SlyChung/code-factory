# Open questions

Questions the owner has parked to decide later. One entry each: what is open, what the kit does until he
decides, and what the answer would change. **An answer closes the entry:** move it to Closed with the date
and the answer, and log the change in PROGRESS.

## Open

### Q4 · The live fence refuses some commands whose only "writes" are inside quoted text (raised M2, M4)

**What happens.** Three times the live fence refused a command because text inside a quoted heredoc or a
`python3 -c` string read as a redirect, a command substitution or an `rm`. Nothing ran each time.

**What M4 found.** The live `hook.py` and scanner are byte-identical to the seeded copies. Fed the same
command text in isolation, the kit's scanner reports no write at all. So the cause is outside the text as
I can reconstruct it (the exact payload the harness passes, or the working directory). Not reproduced, so
not fixed.

**M5: a reproducing shape.** A quoted heredoc (`python3 - <<'EOF'`) whose body held a shell script as
Python string text, including `case "$1 $2" in`, was refused `[UNRESOLVED]`: "the command name `$1` is
computed at run time". So the live scanner reads a quoted heredoc's body as commands. The next step is to
feed that shape to the kit's scanner in a test.

**Until decided:** nothing changes; the millwright writes such text with the Write and Edit tools.
**Default:** capture the exact payload of the next live refusal (the hook would need to log it, which is a
change to the live fence and the owner's), then fix in the kit's scanner with a test.

### Q8 · Only the fence is pinned per factory (noted M7c, 2026-10-26)

**What happens.** `factory apply kit vN` pins the release's `hooks/` into each factory's `<tools_dir>/hooks`,
and the dispatcher runs the fence from there. The drain and the status line still run from the kit checkout
(`{{hooks}}` in the settings templates). Two factories that share one checkout and run different releases
therefore run their own fence but the checkout's drain and status line: whichever release was applied last.

**Until decided:** unchanged. Only the fence is pinned, as M7c asked. **The option:** `{{hooks}}` points at
the pin, so every hook a factory runs is its own release's. The cost: a factory that hasn't run
`factory apply` yet would have no drain until it does, so `factory init` would have to pin too. Its
settings would change, so existing agents would get it through a release manifest.

### Q9 · Whether the vault keeps checking scripts under the read hook (raised V0, 2026-10-29)

**The conflict.** The owner chose (2026-10-29) to enforce the vault's code-blindness with an allowed list for its
Bash, since a script can read any file. The vault charter from the design package tells it to check its claims,
"that includes your own checking scripts".

**The options:** drop scripts from the vault, which checks its own pages with the file tools (one charter line
changes); or run its scripts in a sandbox that sees only the vault and the mail folder (it keeps scripts; another
root-owned kit piece, and the machine must support it).

**Until decided (default):** drop scripts; the charter change is listed at V2. **What it touches:** V2's vault
charter, V5's read hook.

**Built at V5 to the default:** the read hook holds the vault's Bash to `VAULT_COMMANDS` in
`hooks/read_fence/hook.py` (file and text commands, `git` with a list of subcommands, no interpreter, shell, `sed`,
`awk`, `xargs` or wrapper). Choosing the sandbox instead would add it to that list behind a root-owned wrapper.

### Q14 · The millwright's install report (raised v14, K3, 2026-11-03)

**The conflict.** "No other agent writes to the owner", but the millwright's job from `factory apply` ends "in one
letter to the owner's mailbox", the report he waits on before `factory verify`. **Until decided (default):** it
stays a letter to him, an exception the page names, and the drain does not nudge the millwright. **The other
option:** the report goes to the vault, for the digest, and the owner runs `factory verify` on the window's clock.

### Q15 · Where the inspector's owner-run tests go (raised v14, K4, 2026-11-03)

**The gap.** A request outside a batch is only a fault fix, so the inspector's runs of `run:: owner` tests must be in a
batch, and the brief names none. **Until decided (default):** the goal's close batch, so a task waiting only on them
is done when the close batch runs. **The other option:** a third batch per goal, or `fix`.

### Q16 · Where the `issues` mailbox lives (raised v14, K2, 2026-11-03)

**What the kit says.** The protocol named "`issues`, in the mailroom project `mail.issues_project`"; v13's CHANGELOG
cites "the first factory's `issues` mailbox". **Until decided (default):** `issues/` in each factory's own mail folder,
the inbox of its one millwright, poked at its session, made by `factory init`; `mail.issues_project` is left as it
is. A design session reads it through the mailroom as any mailbox. **If it lives elsewhere,** the poke map, the drain
and init change.

### Q18 · How a question is settled (raised v15.2, K1, 2026-11-06)

**The gap.** Until v15.2 a note in `Questions/` was an open question, and the readiness check refused any link to
one. The layout keeps a settled question where it is, in its goal's folder, but the brief gives no mark that tells it
from an open one. **Until decided (default):** a settled question carries `settled:: [[D-nnnn <Title>]]`, naming the
decision that settled it; one without the line is open, and holds its goal's readiness check whether it is linked or
sits in `Questions/<goal>/`. **The other option:** a `state: settled` property, or deleting a settled question as
before.

### Q19 · Goal folders by ID or by phase (raised v15.2, K1, 2026-11-06)

**The question.** Obsidian sorts the goal folders by name. **Until decided (default):** by goal ID (`clock-g2/`);
`Home.md` keeps the phase line in order. **The other option:** the phase number first (`2 clock-g2/`), which every
reader of the vault (the check, the monitor, the fences) would have to strip.

### Q20 · One name per component (parked by the V16.2-BRIEF, 2026-11-07)

**The gap.** A design session found a component named one way on `Components` and another in the names its code
derives. A check comparing them can't be written generically: how a repository derives a component's name is the
repository's own. **Until decided (default):** the kit checks nothing; a rename reconciles the component's names in
the same change, which is the vault's and the owning trade's work, not the kit's. **The other option:** a setting in
`factory.toml` naming, per repository, where its component name is declared, for the check to compare.

### Q21 · The watcher's passes wait on a handoff note (raised v17, K2, 2026-11-16)

**The gap.** `factory watch` runs its passes in turn. When the fresh pass asks an agent for its handoff note, it waits
up to 3 minutes for the note, and the mail and open passes wait with it, once per agent restarted. **Until decided
(default):** they wait; a restart is rare and each wait is bounded. **The other option:** run the fresh pass's wait on
its own thread, or let the mail pass run between agents. One change in `bin/fleetwatch.py`'s loop, and a test of the
order.

### Q22 · Removing a generated file (raised v17.7, K4, 2026-11-19)

**The gap.** `factory table install` puts a file a spec table generates into a repository, and the fence refuses every
agent an edit, a move or a delete of it. Nothing removes one when a task stops needing the table. **Until decided
(default):** the fence refuses the delete and the owner removes the file by hand (the record keeps its last row; `factory
check vault` may then name a stale copy that is gone). **The options:** a `factory table remove <file>` that deletes
it and records the removal, or the record's row dropped by the owner's command. Either is one command and a test.

### Q23 · Formats other than JSON (raised v17.7, 2026-11-19)

**The gap.** A generated file is JSON only: the first factory's contract says JSON unless a trade states a reason.
**Until decided (default):** `generates::` names a `.json` file and the vault check refuses any other. **The other
option:** a second serialisation (CSV, say) chosen by the name's extension, with its own canonical form; the digest
stays over the table, so `check` would not change.

### Q24 · Packages that carry anything but a generated file (raised by the review of #28, 2026-11-20)

**The gap.** The protocol allows a letter to be a package (a folder named like a letter, its cover letter beside it),
but the fence refuses every agent but the vault a folder in another agent's mailbox and a file inside one
(`MAILBOX_LETTER_ONLY`). So since v17.7 a package comes to exist only through `factory table make`, which writes one
generated file. **Until decided (default):** the fence refuses any other package, and a letter carries everything
else in its own text or by `path:line`. **The options:** a fence lane for a sender's own unsent package folder
(created by it, closed once its cover letter exists), judged as the protocol words it; or the protocol's package
narrowed to generated files. Either is one rule in the fence and a test.

### Q25 · Which `issues` letter v17.9 closes (raised by the V17.9 brief, 2026-11-21)

**The gap.** The brief asks `upgrades/v17.9.toml`'s `closes` to name the first factory's `issues` letter asking for
`<runs>/withdrawn/` to exist. `closes` takes the letter's exact slug, and the kit can know it only from that factory's
mail, which a kit session never reads. **Until decided (default):** `closes = []`; the millwright closes that letter
by hand once v17.9 is installed. **The options:** the owner gives the slug (a few lower-case words and hyphens, no
project name), and it goes in `closes` before the tag; or it stays empty.

### Q27 · Which `planned` to `open` moves stay the vault's (raised by the V18.2 brief, K3.1, 2026-11-23)

**What the kit reads.** The method's first row: a task opens once its goal's readiness review passes and everything
it waits for is done. The kit reads the goal's readiness from the goal's `state: working` (the fence lets a goal
work only once its review passes) and reads a wait from the note it names. So the floor pass opens a planned task
whose goal is working, that has no `after:`, and whose every `waits_for` entry names a task note in `done`.
**What stays the vault's (until decided):** a task with an `after:` (the v17.10 sequences), one waiting on
`setup:<id>` (the owner's setup, recorded outside the board), and one whose wait names a note the kit cannot find.
The fence still lets the vault move a task from `planned` to `open`, and no other change of `state`. **What would
change it:** a reading of `after:` and of a setup's done state the kit can share with the vault check; then the
row is the kit's alone and the fence refuses it too.

### Q28 · The watcher's lanes in tests (raised by the V19 brief, K2, 2026-11-29)

**What happens.** The watcher reads each agent's lane (its last call, its state, its context) from the monitor's
history. Every test of the passes that need a lane (the fresh pass, the on-demand orchestrator, the idle count, the
first passes, and v19's catch-up) hands it the lanes as rows; none builds the monitor's history and reads them back.
**Until decided:** as is; v19's catch-up feeds the passes the lanes a factory just started has. **What would close it:**
a test that records sessions' calls through the monitor's ingest into a history store and runs the passes on what it
reads back.

### Q29 · The Efficiency document's model changes are quadratic (raised by the review of #40, item 9, 2026-11-29)

**What happens.** The Efficiency document compares each model change's before and after over the whole ledger, so
its cost grows with the square of the number of model changes: a sample that changed model on every row took 107 s on
30,000 rows. A real ledger changes models rarely (one model to each agent's worker: 6 s on 300,000 rows), and the
figures file takes it at most every 15 minutes (v18.7). **Until decided:** as is. **What would change it:** each
change's two sides summed from the rows once, by agent and time, rather than for each change.

### Q30 · Two small items of the fourth review of #45, left (2026-12-06)

- **6, the millwright's first long tool call reads idle.** Only PostToolUse and a permission prompt stamp
  `.turn-worked`, so a turn whose first tool call is still running keeps the last turn's stamp; its quiet pane reads
  idle and Health can say it was told and picked nothing. The fix stamps on `UserPromptSubmit` too: a new hook event
  in every type's settings, the v19.3 upgrade and its catch-up tests. Until decided: as now (the spinner usually
  keeps the pane printing; nothing is typed, as nothing is picked).
- **7, the plain form passes any "The ... shall ..." sentence.** Optional: no comma in `<thing>`, one sentence an item.
  Until decided: as ruled (ruling 2), with the review's six false passes.

### Q32 · No upgrade note reaches an agent (raised by package 19, 2026-12-12)

The first v20 addendum's v19.7 rehearsal row reads "Each agent starts on v19.7's charter and reads its upgrade note
once". The kit has no such note. `upgrades/<release>.toml` gives each type a `what` line, but only the millwright, in
its install job, and the owner, in `factory apply kit`'s output, see it. v20's install files one letter, to the vault.
Options:
- a once-only note per agent at its next session start, built from its type's `what` lines (a new hook output and an
  agent behaviour: a brief);
- or the row loses its second half.

Until decided: the rehearsal reads the first half (each agent's page imports this clone's charter, v19.7's signed one,
and the agent has a session). When that half is seen, its words say that no upgrade note reaches an agent.

### Q34 · What #51's second and third reviews carried past v20.1 (2026-12-14)

Ruled carried: none makes a running factory worse than v20, and none can turn a full run green wrongly. Until each is
done, the kit does as v20.1 ships.

- **The fence's commit-message exemption** is a list of spellings matched on the command as typed (`NO_EXEMPTION_RE`);
  quoted or escaped forms, `GIT_EDITOR` with `git commit -e`, and `PATH` or `BASH_CMDS[cat]` set other ways keep it.
  Asked: the exemption holds only when every command outside the bodies, with quotes and backslashes removed, is on a
  short list (`cd`, `git add`, `git commit` with no `-e` or `-c`, `export` of the author and committer variables).
- **The light lock's check** keys a file by size, time and inode: the change time and the mode join the key.
  `reserve_number` confirms the whole record (or the CHANGELOG says it does not); one rule lists the orders folder
  for the loader, `order_ids` and `floor_orders`.
- **A hand-set `[owner] mailbox`** must be a stem at load, and the frozen box joins the reserved boxes.
- **The test command:** `--json` to a folder or an unwritable path gives one line, not a traceback; an interrupt after
  the pieces finish says so; a run that writes the result carries forward the failures (pieces and `suites_failed`)
  of suites it did not select, so a refused argument, a `--file` run or a narrowed `--failed` no longer forgets them;
  a failed suite whose folder was then emptied is judged, not refused with "no piece failed"; `--file` with
  `--serial` says what it does; one test reads a result of the older shape (no `suites_failed`).
- **The tag test** checks ancestry, not that each commit is a merge on `main`'s first-parent line.
- **v20.1's text, four loose points:** a run as root is a third case where the old pass stays; `BASH_CMDS[cat]` keeps
  the exemption by a plain assignment too; Upgrading's "or set `[owner] mailbox` to the folder's name if it is a stem"
  almost never applies; the install test proves the refusal at config load but does not run v20's hand-over.

### Q35 · A start line typed right after `/clear` may be dropped (raised by the review of #56, 2026-12-19)

The first factory's vault picked 13 seconds after the 10-minute stopped tell, 14 minutes after its clear, while the
kit's state said its start line went in (no `starts_owed`, an empty typist ledger). One candidate: the line is typed
as soon as the SessionStart stamp lands, while `/clear` is still finishing, and is lost; the empty box then reads as
sent. v20.6 makes trades' stamps come too, so their start lines are typed the same way. Not guessed at: what would
settle it is the watcher pane's lines and the agent's pane around one clear.

Until decided: the stopped fallback (`board.stopped_minutes`, 10) tells the agent again, so a dropped line is a wait,
never a lost order.

### Q36 · Which header the owner's front door names the user in (raised by v21.1's brief, 2026-12-20)

The brief's note to the homecloud session asks which header its security-key sign-in passes for the signed-in user,
and in what form (a login name, an email); the answer had not come when v21.1 was built. The kit takes any header name
(`monitor.front_door_user_header`) and any user names (`monitor.front_door_users`), so nothing waits on it but the
default and the examples.

Until decided: `X-Forwarded-User`, a common proxy's name, and an email-shaped example in the README; one edit undoes it.

### Q37 · Two recursive reads the scanner does not see as such (raised by the ninth review of v21.4, 2026-12-22)

Older than v21.4, and so left out of it: `scan_searcher` knows grep's `-r`, `--recursive` and `--directories=recurse`, not
the shortened forms (`--recurs`) nor a pattern attached to `-e` (`grep -r -eo <folder>`), and `diff -r <folder>` is not taken
as a read of what the folder holds. So a trade that writes one of these can read another agent's overlay, which
`grep -r o <folder>` refuses it. Until it is decided: the charter carries the rule, as for other text the hook cannot read.
Proposed: grep's options parsed there as grep parses them, `diff -r` recorded as a search, the scanner's pin moved, in a
release of its own.

### Q38 · The choices V22.1 made overnight (2026-12-24)

Built on the brief's defaults, for the owner to check. Each is one edit to undo.

- **A quick run finds what covers a file by name:** the tests that name the file or import it, and those that build on
  them. A test that reaches a file only through another module is left out, which is why a quick run is never a pass.
- **A pull request on GitHub gets the quick run at every push, ready or not.** GitHub's full run is a push to `main` or by
  hand; the full run when a pull request is marked ready is the owner's server's, or the builder's.
- **15 files are named over the 30-second line,** each with its reason. 475 others are under it.
- **No test was removed** (K5). The slowest files wait on real installs and terminals, and a proof would have cost more
  than it saved.
- **A starting shape is built once a process, not once a run:** its files hold their own path, so two processes cannot
  share one.
- **A file of the board written in the last 2 seconds is always read again,** so two writes in one tick are never missed.
- **The five-minute target is missed on the owner's server.** The 222 s for 12 workers was worked out from a 4-core machine.
  Measured there on 2026-12-24 (12 workers, `5b2e26c`, V22.2 taken in): 661 s, and 7,826 s of work where 2,414 s is
  recorded. One simulated day took 658 s, so it alone sets the length; no number of workers goes below it.

Until decided: as built.

### Q39 · Choices made building v22.2's inspections (2026-12-24, for the owner to check)

The brief's three:

1. **The subagent proposes the verdict and the inspector files it** without reading the evidence.
2. **A new fault on a second look becomes a task,** apart from the four exceptions.
3. **Three things are strict, and nothing else:** stored data; keys, sign-in or permissions; a contract others depend on.

Made on the way, each undone by one edit until agents work by it:

- **The answer is a file the kit checks,** and the plain `rule <wo> confirm|deny` is refused to every agent.
- **Too long an answer is refused** (500 words), not cut: a cut one could lose a fault.
- **The inspector may report an order stuck** where no answer can be filed; freed, it goes back to reported.
- **Where the paths an order touched cannot be told, it is strict.** Where what changed since the last look cannot be told,
  the answer's word is taken.
- **What an inspection raised to strict holds** for the code order and for a replacement.
- **A task filed from a second look** goes under the same goal and component, as its next task, and names its order.
- **An answer's row the owner has to run** carries the command, its folder and its user, and the kit prints the run request
  for the inspector to file.
- **Trades keep the 20 subagents the kit assumed;** only the inspector is sized by Claude Code's 64 (32 on 4 GB or less).
- **Any type that works orders may record a fault found later,** the millwright apart.

**The trial** (ten rulings made again by the new pages) waits for the owner's invented reports. Until then nobody has
measured whether light inspection misses a real fault; "faults found later" is the only sign of it.

Until decided: as built.

### Q40 · Choices made building v22.3's substantial completion (2026-12-24, for the owner to check)

The brief's four:

1. **Extra places stop at the must-finish orders that could use them.** Some usage may go unspent.
2. **Dropping a task that holds a requirement of the spec** waits for the vault's agreement.
3. **The phase check runs last,** once the list is within its limit, and nothing on the punch list is picked meanwhile.
4. **Its budget is 10 points,** a guess; the first check's cost is kept.

Made on the way, each undone by one edit until a phase works by it:

- **Opening a phase that has lists approves them;** a phase nobody listed opens as before, with none.
- **A must-finish task's own waits are followed across phases** only for a phase that is open.
- **The check waits for the phase's orders under way,** and no new one starts, before it is written.
- **No more than the four exceptions or a goal's requirement can block,** and the kit refuses any other.
- **Points added go to a new order** that goes on from what is recorded; the ended one stays done.
- **The points used are the week's rise while the check is open,** whoever spent them.
- **After the check an order is inspected as any is,** light or strict by V22.2's rules; nothing new was added for "only the
  fixes".
- **A punch-list order denied past the setting takes the unfinished orders after it along;** the task keeps what was done.
- **On the screens the punch list is counted in tasks,** as its limit is, and goal work in orders.
- **The limit is on the phase's line,** not on each goal's, as it is the phase's.
- **An order picked before the lists is a part of its own in the bar,** and counts as neither kind.
- **Weeks on Efficiency begin on Monday.**
- **A phase may be signed open with a goal's requirement that no must-finish task names:** it is a row and a job, as the brief
  has it, and the phase does not close with one.
- **What is carried into a phase nobody listed sets no lists there.** `lists <phase> propose` asks the planner for them.
- **`set` moves nothing out of a phase with lists,** a task's goal or a goal's phase: only the owner may.

Until decided: as built.

### Q42 · Choices made building v2.0.0's part 1 (2026-12-28, for the owner to check)

K1, the catch up:

- **`v2-dev` was cut from `v22-dev` as it stood,** and `main` is merged into it by K1's pull request, so `v22-dev` takes nothing
  more, that merge included.
- **When a task moves by a `carried forward::` line.** v21.11 and V22.3 differed. In a phase with no lists a goal gives it on
  once it is accomplished or its phase is closed (v21.11). With lists it goes at once (V22.3): only a close, or the owner,
  writes such a line there. Approving the lists takes off an older line that sends an open task on: listed
  here, it is worked here.
- **A chore of the owner's with a `run:: owner` requirement goes to the planner,** who writes its orders for the trade that asks
  for the run. One with no run to ask for stays the owner's, on Health. The trade is the planner's choice: the board names none.
  One that also holds a step of his own waits until he records that met.
- **What such a chore asks for stands once its order is out, or it is done.** A new requirement, a `met::` taken back or another
  component is refused; its words can be put right. What is new is a chore of its own. An
  order covers every run of his left. One given out before this release is read as V22.3 read it.

K2 and K3, the names:

- **The commands' forms:** `add order <task> <what-it-does>`, `add task <goal> "<title>" --owner <agent>`, `rename <goal> <new name>`,
  `set <task> owner=<agent>`. `set <goal> phase=<n>` is a rename.
- **A task's agent is only in its name,** kept nowhere else. Its orders not finished go to the new agent with it.
- **Once its phase is signed open nobody renames a goal,** the owner included.
- **No goal's name begins another's,** `p3-clock` and `p3-clock-store`, as a letter's name runs the goal's into its subject.
- **A phase check's finding is a task of the agent that keeps that repository,** or of the last who had a task in it.
- **The kit names its own orders:** `mail`, `issue`, `change`, `answer`, `gap`, `merge`, `phase-check` and the like.
- **The commit hook refuses an order's number alone, and lets a message with no order pass.** The fence checks a new letter's name
  only in another agent's mailbox, not in a broadcast.
- **`wo_prefix` is no setting any more:** an order is `wo<n>` in every factory.
- **The code that turns a board of notes into a record stays,** though no install meets a first-generation board now (K6): a new
  factory's first install makes its empty record by it, and part 6's take-in may read an older board with it.

K4 and K5, tests and the spec:

- **A task holds a spec requirement's ID and no words.** A change of the spec reaches its orders and the screens by itself; each order
  keeps which words its tests were accepted on, and one met on other words is owed again.
- **A requirement's record is read, never stored:** `factory board show <requirement>`.
- **It is proven for each task that lists it,** and the newest task's row is the one the screens count.
- **The kit refuses the confirm itself** for a Python test. A helper, a fixture or another language stays the inspector's reading.
- **A commit of the owner's own that changes a frozen test** is taken when the owner confirms, by hand (`factory board rule <wo> confirm`), the
  next order that stands on it: until then the kit refuses each. A merge order's check accepts no test, for a crew's branch holds denied work.
- **A frozen test found faulty, its requirement's words unchanged, has no order that may change it,** as the brief lets a test change only with
  the spec. The vault changes the words, or the owner commits the repair. The task the kit files for such a fault says so. The other way: let
  an order for a fault the inspector filed change the tests of the requirement it names.
- **A test is frozen from the first confirm of an order for a requirement it is tagged with** (or if the repository had it before its first
  order), not from any confirm whose commit holds it. And while one order may rewrite a requirement's tests, an order that stands on its
  work is not refused for them: the first one's own inspection reads what they became. A withdrawn order has none, so what it did to a frozen test is taken out again.
- **A branch that holds accepted tests is never rebased or squashed.** The kit refuses a code order that does not stand on its own accepted tests;
  after such a rewrite it cannot name what became of another order's. Part 3's own merges keep every commit.
- **What stands around a frozen test counts as part of it:** a mark on its class or file, a condition or a `try` it is under, and a
  statement that can stop the file's tests (`pytest.skip(...)`, `raise`, `__test__`, the test's name given to something else). A new test
  that needs one goes in a file of its own. A file that holds a frozen test and no longer reads as Python is refused too, where v2.0.0's
  second review only had it named.
- **A requirement met, then changed by the spec, needs an order written after the change,** though an order already open names it.
- **The kit reads a test's text; it does not run pytest.** It sees a changed or missing test, its tags and marks, a skip, a name given
  twice and the conditions around it. Any other way in Python to keep a test from running is for the inspector to find, who runs them.
- **A class has every test it runs, those it takes from a class of its file too, as pytest runs them.** A taken test may change with the
  requirement it is tagged with where it is written, as long as the class that takes it adds what it did (a tag of its own, a skip).
- **A frozen test stays in a file pytest looks in:** one moved to a file named neither `test_*.py`, `*_test.py` nor as the file it was in
  counts as taken away. A `.py` file of any other name holds tests while a test in it is tagged.
- **`add task` refuses a component that is no crew's repository,** `vault` or `owner`: a name of no repository would hide a task's frozen tests.
- **The old tags are in `Board/Old tags.md`,** a row a pair, and one bad row or one clash refuses the whole list.
- **A test from before this factory may change once the spec's words did** since it was last known to prove them: when a check was confirmed or
  the requirement was said met, else when the vault's history first has its row of the list. Where nothing tells, it stays frozen until the
  owner confirms the order by hand.
- **A spec requirement comes off a task only while no order covers it.** A goal lists none of the spec's.

K6, the kit's version:

- **No zero before a number:** `v2.01.0` is no release.
- **A factory whose `kit_release` is anything but three numbers is refused every install,** `--downgrade` too, before anything is written.
  The refusal is the new kit's. A first-generation kit asked for `v2.0.0` answers with its own usage line: it knows no such name.
- **An install sends the vault one letter,** whatever it walks; the one-a-release letters served installs to a release before v20.
- **What an installer did once at v19.2, v19.3, v19.4 is gone** (orders done before the conversion, the planner's folder, gaps and first
  jobs, the merges before the install), with `bin/plannerinstall.py` and `bin/mergeinstall.py`. The pace's anchor, once taken at v19.6, is
  taken at a factory's first install.
- **The installer's tests keep their walks** under three-number names (v18.2 as v2.18.2), with the manifests they walk as fixtures.
  The tests of the catch-ups from v15 and v16, and of those one-time steps, went with what they tested.

K7, the project's version:

- **The tag is `v0.3.0`,** an annotated one, in every repository of the crews. The vault is not tagged: its own history holds the record.
- **A repository that already has the tag at another commit refuses the close,** as the kit moves and deletes no tag. The other way: close, and
  leave that one untagged.
- **From `1.0.0` on a phase with a letter raises the middle number too,** as "each closed phase" does: no version can go down there.
- **What `1.0.0` needs is a list in `factory.toml`** (`project.version_one`), a requirement's ID or a sentence each. A sentence is his to judge,
  and what was not proven when he signed is kept with the version.
- **`factory board sign 1.0.0` may be signed with a phase still open;** it says which.
- **A repository a crew no longer has owes no tag.**
- **The fence refuses the commands that name a tag or take all of them;** what goes past it by a program or a setting, the watcher's pass
  puts right.

### Q43 · Choices made building v2.0.0's part 5 (2026-12-29, for the owner to check)

K1, the tracker:

- **A tracker down sends the notices to his factory mailbox** (the brief's choice 3), half an hour after each was wanted, in
  one letter. What was mailed is not posted as well when the tracker is back.
- **A post whose answer was lost is never just sent again.** It is looked for if the settings say how; else he is told
  it may be up.
- **A changed notice is the old one taken down and a new one put up,** as every tracker can do both and few edit alike.
- **A text the scan refuses goes to his mailbox,** which says what kind of thing was found.
- **The read hook closes the tracker's folder to every agent,** so a command that names it, or a pattern like `_tools/*`
  that takes it in, is refused; and the page every agent reads gained one rule: the owner's keys and records are never opened.
- **Nothing is posted during a halt.** While only the usage gate is shut it is: it uses no tokens.

K5 and K3, the server that only reads and the answers on the board:

- **The mail tools that read stay,** for the factory's own mailboxes only. A design session's old mailbox is served no more;
  its letters are left where they are, and `factory check mail` says so.
- **A provisional decision is confirmed through the owner** (his ruling, a change order, and from K4 a delivered document), as
  the tool `rule` is gone. The digest's list takes the place of the vault's daily letter to each design session.
- **An answer stands.** Until now `factory board answer` wrote over an earlier one; it now refuses, for the agents too.
- **A gap he answered goes back to the vault,** which writes it into the spec; it can raise the gap to him again.
- **The vault may send the owner a reply besides its one letter a day,** to a letter of his still in its mailbox, one for each:
  a change order now comes from him, so its refusal has nowhere else to go.
- **Answering on the board is under the switch the mail replies have** (`monitor.handled`), not one of its own.

K2 and K4, the desk and a document delivered:

- **Another agent's document waits for his word** (the brief's choice 1), and so does every document until `tracker.owners` names him.
- **The task closes when the vault says it has the document** (choice 2), not when the change order is applied.
- **The desk is optional,** as the millwright is: `[agents.desk]` in `factory.toml` makes one. Without it the notices go out in the
  kit's own words, so nothing he is owed waits on an agent.
- **The desk never sees a delivered document,** its title included. The brief has the desk deliver; filing, closing and sending back
  need no words, so the kit does them, in the desk's name. A text in a document that gives orders then reaches no agent but
  the vault, and a delivery goes on while the usage gate is shut.
- **An open question of the vault's with a default is not on his tracker** while `questions.provisional` is on: the vault settles it.
- **With no tracker there is no line of progress,** which would be a letter a day to a mailbox; the notices do go there.
- **A change order the vault writes from a delivered document counts as his,** with no limit of sections.

Until decided: as built.

### Q44 · Choices made building v2.0.0's part 2 (2026-12-29, for the owner to check)

K1, a space's settings:

- **A task still calls its space `component`,** the field it has had since the first board, so no page or record changes its form.
- **`--owner` stays on `factory board add task`,** for the vault's own work and the owner's, which are in no space. For a trade's
  task it is not needed, and one that is not the space's room is refused.
- **A space moved to another room does not move its tasks.** `factory check` names each open task of it, with the command that gives it
  to the new room, and its orders wait until then.
- **`orders_at_once` is read and checked, but a space takes one order at a time** until part 3's K1 gives each order a copy of
  its own.
- **A space's folder may be the room's own folder,** for a room that is one repository. Part 4 may end that.
- **No upgrade writes the entries:** v2.0.0 is a fresh install.

K2, one set of versions:

- **A trade may ask for a library too, for its own room only.** The brief says "who asked"; a change to a library another room has is
  still tested there.
- **A room waits for the new environment with nothing new in hand:** once the versions change it takes no new order until what it
  began is done. The other way, two environments in one session, would let an order change its own under way.
- **"Work under way" is an order picked and not yet done with.** One put down to wait, or sent back to its list, goes on on the versions
  of the day it is picked again. Holding the old ones for it stopped its agent for as long as it waited, and two that waited on each
  other for good.
- **What only conda has** (a database, a video tool) is no part of the list, which holds what pip installs: `factory check` names it,
  the owner installs it on the machine, and it stops no change.
- **A space with files and no `test` makes a change red:** nothing would show that it still works. An empty one is passed over.
- **A declaration names a library and leaves its version to the list.** A pinned version makes each change need two steps.
- **One Python for the product,** `naming.python`. A repository still declares the one it needs, and `factory check` names it where
  that is another.
- **A library new to the list is told of in the day's line of progress** (part 5, on the owner's tracker), with who asked and why, and
  `factory versions` shows what is new today; with no tracker that is the one place.
- **Until the first environments are built the list may be written by hand,** for a project that starts with libraries.

K3, a space's page:

- **The page is the repository's `CLAUDE.md`,** and a missing or long one stops nothing: `factory check` names it.
- **A trade changes its own repositories' pages itself,** in the commit that makes the change; the millwright's upkeep of references stays.

Until decided: as built.

### Q45 · Choices made building v2.0.0's part 6 (2026-12-29, for the owner to check)

K1, what the millwright may do:

- **What one fault is.** For a repair, the function its diff changes (`bin/x.py:name`), or the file where it changes none; for a
  restart, what is started again. Twice in 7 days for one, repairs that were taken back included; then the kit stops and the
  owner has one letter. `factory repair again <cause>`, his alone, starts the count again. `[repair]` holds both numbers.
- **What no repair may touch, past the brief's list:** the watcher's whole file, as it holds the usage limits and runs the
  millwright's requests; whatever starts an agent or says who the owner is; the installer; the tracker's way out; what judges a
  repair (`run_tests.py`). In any other file a change is refused inside a function that asks the limits, the halt or who
  the owner is, one that acts in the owner's name (it says "owner", or writes a letter by itself)
  included. So are the dashboard's pages, whole, as they run in the owner's own browser, signed in as them,
  and what takes the owner's word there (`monitor/collector/collector.py`). A fault there is told to kit development. A repair takes no line out of a test there already.
- **The second reader is a subagent of the millwright's,** `repair-reader`, on opus. It is given the repair's number and nothing
  else, and files its own answer: the fence lets nobody else file it, the session that wrote the repair least of all.
- **A repair's `undo` command is the owner's.** The millwright's way back is `factory repair report --not-fixed`, for a repair just
  applied.
- **A restart of the whole factory waits 30 minutes at most** (`repair.settle_minutes`) for the turns under way, telling nobody a new
  order meanwhile. A session still in a turn then is ended, and named. The monitor is left running, unless it is down.
  With the monitor down nobody can say whose turn is over, so every session gets the whole 30 minutes.
- **A request asked for before the owner's `factory down` ends with it,** also when they have started the factory again since. One
  a halt meets waits for the resume, and costs one try in all.
- **Only the millwright and the watcher are started again unasked.** Any other agent down for 5 minutes is a letter to the
  millwright, who asks for the restart.
- **The timer is a line of the owner's crontab,** not a unit of systemd: it runs as him, needs no root and works on a Mac too. K2's
  one command puts it in. It never acts before the owner first started the factory.
- **A report to kit development waits on the disk** until the tracker has a place for it (part 5's `[tracker.kit]`); a word the
  public kit itself uses is not taken for a name.
- **A repair makes no new folder,** and no file under the name of a module there already. A new test, or a new file beside others, it
  may.
- **Limits:** the kit's checks read a diff's text, so a repair could still reach a limit, or act in the owner's name, by a
  road no name on its list shows: the list stops the plain ways, and the second reader looks for the rest. The fence reads command text, so a program of the millwright's own that wrote the kit's files would be
  named on Health as a change with no record, not stopped. On a Mac a repair's test that leaves its parents is found only by its
  own words. The second reader's
  answer rests on a note the write fence leaves in the factory's own folder: a program that forged the note would pass too.
- **A report to kit development is refused for the project's own names for its work** (a goal's, a task's, an order's, a requirement's, a letter's
  file). One written with no hyphen (`wo27/pelts`, `ledger_r2`) is not seen; the second reader and part 5's own scan stand behind it.
  Nor is a row of somebody's data written as code, a path glued to a flag (`-I/opt/x`), or a file told by its name alone: the second reader reads the diff for what the public may not see.
  The names looked for are those that the settings, the list of versions, the board and the frozen mailboxes hold; one that stands nowhere there (a customer's,
  a person's) the kit cannot know, and the second reader is what stops it.
- **After the machine's start the kit builds an environment with pip's and conda's own settings files,** not with what a shell's variables said
  (`PIP_INDEX_URL`), which may hold a password and so are kept nowhere: say them in `pip.conf` and `.condarc`. A proxy and the certificates' files are
  kept, as the spaces' suites need them, but for a proxy with a password in it: set that one where the machine starts.
- **No merge and no push begins while the kit's files change** (a repair being tested, an install, a restart), and each reads all of the kit it could use as it begins. One under way goes on as it began: neither a repair nor an
  install waits for it.
- **`bin/inspections.py` and `bin/housekeep.py` are off limits to a repair whole,** as part of what lets a commit into a space's branch with no inspection is in them.
- **What brings the factory back after the machine's start keeps the variables that a path of `factory.toml` begins with, or is** (`$WORK/envs`, `$VAULT`), and no other of
  the settings': one in a command may be a password. `layout.tools_dir`, where they are kept, has to be written out: the timer's log says so if not.
- **An agent whose room has no environment is not started, and its session is not ended:** its restart waits for the build, the owner is told once
  when that fails, and no try is counted.

K2, putting a factory together:

- **The owner's command makes more than root and keys ask for:** the vault, the mail, the millwright's folder and each space's
  repository too, since the release's install writes into them. The millwright's list reads all of it back.
- **The kit does the millwright's steps, by the timer,** as it does his repairs: he asks, waits, and reads what came. So no agent
  gets a right it lacks once the factory runs.
- **Every other factory on the machine is closed,** unlisted: its folder, mail, ports and sessions. One whose settings cannot be
  read refuses a new factory beside it, and, once there, closes its folder whole. Only its folder: what it has outside, its
  ports and its sessions are not known until the file can be read again.
- **A step that does not pass twice is one letter to the owner.** The list waits; `factory step` shows it.
- **A list that lies still 15 minutes is a letter to the millwright,** its line typed again each hour, eight times in all, so one that ran into
  a usage limit goes on after it. The second time the owner is told too.
- **A clone of a closed path keeps no way back to it:** its `origin` is taken out.
- **The owner's command sets up the push of a space with a `remote`** and asks for its key; the plan is refused where two hosts would need one.
- **A repository no order could be merged in, or copied from, is refused in the plan:** one not on its branch, with changes or a `CLAUDE.md` nobody committed, with a
  submodule not checked out. So is an address with a password in it, in a `from` or in a repository's own settings: the room's agent could read it.
- **A page the list writes in a space is committed there, unasked, that page alone:** no order's copy would have it otherwise.
- **A proxy with a password in it is written down nowhere.** The command says so, and a step that needs the network is then run from the owner's own terminal.
- **The plan is fixed once its command has begun,** except where a space is cloned from; `factory.toml` is what is edited then.
- **The first install opens no update window** (`factory apply kit <release> --first`): there is nothing yet to change over.
- **A desk is made only where the plan has a tracker.**
- **The rule for closed paths reads a command's text.** It stops a mistake, not a program that works a path out as it runs; the charters carry
  the rule for the rest, and `factory check reach` reads what is on the disk.
- **The fence refuses a command that names a folder above something closed, and a variable or `$(...)` with it.** It cannot tell where the
  two lead together. An agent writes the path out, or starts from a folder with nothing closed in it.
- **A closed path may hold no folder an agent works in,** the orders' own copies (`layout.copies_dir`) among them. The folders only the kit's own hand uses (the push helper's,
  its key's and the sudoers folder) are not looked at: no agent's command goes there, and a closed path above one stops nothing the kit does.
- **A closed path is written out, with no variable an agent's session may lack.** So is a neighbouring factory's folder: a new factory is not put beside one whose
  `factory.toml` names a folder by a variable, and the fence lets nothing through where it meets one.
- **A folder two factories both name in their settings is closed to neither.** Listing it in `[reach] closed` closes it.
- **The MCP server's secret is made by the owner's command,** in a file only they read (`[mcp] secret_file`), where there is none.
- **A `CLAUDE.md` that came with a room's folder is kept,** with the line that loads the agent's rules put on top, unasked: without it the
  agent would work with no rules. The step says so.
- **What the fence's rule on a command is held to:** the commands in `bin/tests/test_v2_0_0_reach.py`, some 2,000 of them (common commands in common
  settings, and each one a review found). One it does not know may be judged wrongly either way: a refused one says why and how to write it, and one let
  through is the charter's rule to stop. A wrong one goes on that list with its fix, rather than the rule growing by guesses.
- **Limits:** the fence reads command text, and `factory check reach` reads files: a path a program works out as it runs, or a variable set
  elsewhere holds, is seen by neither, and compiled files are counted, not read. The check says so in its list.

K3, taking in a project under way:

- **Only a vault that kept a board record (v19.1 to v21) and has a git repository of its own is taken in.** Any other stops the plan before anything
  is written.
- **It is read from the vault's last commit.** A page of the spec, a decision or the glossary that was changed by hand and is in no commit comes in as it
  reads, and is named; one deleted and not committed comes in as committed, and is named. That holds for the words of the spec alone: where a hand moved, added or
  took away a section, a requirement or a pending change in no commit, the plan stops and names the page, as which change was built cannot be told from two texts.
  A spec page or a decision that is a link stops it too, and a pending change kept on another page than the requirement it changes.
- **History comes in as git's own:** the older vault's last commit becomes a parent of the new vault's, so `git log` of a page reads on. The new vault's repository
  holds the older one's objects from then on.
- **What stays, past the brief's list:** the owner's rules page, components, design, and every question but those a provisional decision settles. `factory board before <name>` reads any of
  them from the new vault. Letters, conformance notes and old figures stay in the older factory's own folders.
- **An unfinished task stays behind only when it clearly plans something not built,** and nothing of it had begun: its goal is planned anew. Every other goes to
  the planner. A task merged into another stays, and its requirements count under the one it went into.
- **A phase not closed comes in unopened, and a goal not signed off comes in planned, with no tasks.** One left open in a closed phase
  goes to the planner too.
- **A goal that says no phase stops the plan** until `[take_in.phases]` says it. 8.5 becomes 8b, 0.5 becomes 0b.
- **A requirement with no spec requirement goes to the vault's list,** except one the vault's own check proved, or one that was replaced.
- **Each suite has an hour,** and runs in its room's environment once nothing in the rooms leads to a closed path. A test that is skipped, or on
  the pending list, proves nothing here. A suite that did not run is one thing for the planner, not one for each requirement.
- **A suite runs as a merge runs it:** in a fresh checkout of the branch's newest commit, in the room's environment, with the modules found where
  `spaces.<name>.source` says. So what stands in the space's folder in no commit proves nothing and changes nothing, and a run that no merge would count (it loaded
  none of the space's modules, or another copy of them) proves nothing here either: the planner's line says which setting mends it. A space that holds only its page is no item.
- **A requirement of a goal signed off there counts as met here,** unless a test of it fails or its record says otherwise.
- **Each older test that proved a requirement is asked for here,** in whatever language: one whose tag no test that ran here carries leaves it not proven, for the planner. A failure of a
  finished task is settled by no other task's proof, however late; and one that finished with no result of a requirement is asked about.
- **A suite that was not run, or could not be read, is run when the millwright asks for the step again** (`factory step suites`), until the list is done.
- **A requirement is proven here only once every test tagged with it was run and passed.** One the command leaves out (`-m "not slow"`) is named under its
  suite, for the planner.
- **A run that breaks off is one thing for the planner too,** with every requirement whose tests it did not come to.
- **A command that sets `PYTHONPATH` and drops what is there** hides the kit's plugin, as it hides the witness of a merge. Its tests cannot be told apart, so it
  proves nothing, and the planner's line says how to mend it.
- **A change of the spec that waits to be built,** with no unfinished task about it, goes to the planner, and what it touches comes in not proven.
- **`factory board before` shows the record's items and the vault's pages, never an agent's own page** (a folder whose name begins with `_`).
- **An unfinished task whose words name what is built** (a requirement, a section, or an older requirement, task or goal, by its ID) goes to the planner,
  and all that the name stands for waits for it. A line that gives an order of work alone ("after clock-t2") does not count, and neither do words that
  give no ID: a link to a whole page is in nearly every plan.
- **An open gap, question or run request of the older board, an order of no task that was not done, a goal not signed off, and a decision that is still provisional,** is an item for the planner where it speaks of built work
  in the same way, and holds that. A goal's `spec::` lines do not count: they say what it is to prove, and it comes in unfinished. The older tasks a provisional decision parked are not on the new board, so an overturn puts the
  item back on the planner's list.
- **Limit:** only what pytest runs is told test by test. A suite in another language proves nothing here, and is one thing for the planner.
- **Which of two older results counts goes by the orders' own times:** a proof settles a failure only where its task began after the failing one had ended, and what a goal carried on only
  where it began after that goal was signed off; a built change is proven by the tasks of its callout, or by one that began once those had ended. A merge settles nothing by itself. Where two went on at
  once, or the older board does not say when (an order withdrawn with no pick written down), the planner sorts it: a little more to sort, and nothing lost.

K4, the sorting and the check:

- **"Into a phase, or onto the punch list" is a task of the new board:** the planner adds the task (or names one), and `factory board sort` says which older
  items it takes up. The task carries that, so nothing is lost when it is renamed or merged.
- **An item whose task is dropped later is shown as closed,** with the reason of the drop, and holds no phase. The owner may put it back.
- **Closing an older task lets its requirements go by their tests here:** proven where they pass, held again once the owner puts the
  task back. One whose change the spec still holds unbuilt is not: its tests are of the words before, so a task of the new
  board records it, also where the vault takes the change out.
- **A phase job that ends has planned what was sorted into that phase,** also where it filed nothing.
- **The planner may close an item by itself, with a reason.** `Board/Sorted.md` lists what was closed first, and only the owner puts one back.
- **Nothing of this is asked of a phase that is open already.** While none is open, no phase is planned and none is signed open until nothing is left.
- **The phases of a project taken in are planned one at a time:** the next once you signed the one before it open. All its unfinished goals come in
  with no task, and the planner would otherwise plan every phase at once.
- **About 20 a session is said to the planner, not enforced.** The next session's job begins with what is left.
- **A suite or a requirement whose later run says something new waits to be sorted again,** also after it was closed.
- **A goal that holds only sorted tasks still gets its phase planned.** While anything is left to sort, no goal is remembered as planned but by its phase's own job, and a task added to a phase not open counts as no plan of its goal, so one may be planned once more.
- **A requirement one new task proves is not proven** while what took up another older task that held it is still to be done.
- **A decision overturned before the intake is an item as a provisional one is,** also where the work was done again since: the board does not say. So is a task that says it was opened again
  after its orders ended.
- **The check stops nothing.** `factory check start` ends 0 whatever is red: the suites are a starting line. The millwright's last letter carries the page, and the
  tracker its short form.

Until decided: as built.

### Q46 · Choices made building v2.0.0's part 3 (2026-12-30, for the owner to check)

K1 and K2, own copies and the merge:

- **A tests order merges before its code order,** and a clean merge with a green suite is not inspected again (the brief's own two).
- **An order picked before this release ends as it began:** in its space's folder. Everything goes by the order's own `copy` field.
- **The millwright still writes a space's `CLAUDE.md` in its own folder,** the one agent's write there, as its rules-edit job needs it.
- **A merge with nothing to test waits.** A space with no test command keeps its confirmed orders waiting, and Health says so; the
  brief says the branch is never red, and nothing would show it.
- **What the scan finds makes the order stuck, not sent back:** whether a found key is real is the owner's to say.
- **The scan reads every commit of the order's branch,** not only the end: what one adds and the next takes out is pushed too.
- **A trade's housekeeper has a copy as well,** though the brief speaks of orders: the space's folder is written only by the kit.
- **A housekeeping commit that conflicts or is red is not put back to the trade.** It stays on its branch, Health names it, and the
  next housekeeping starts afresh: it is tidying, and nobody waits for it.
- **The witness of what a run loaded is for Python.** Another language's suite counts by its exit code (`source = []`).

K3 and K4, the push and two at once:

- **The push helper is a new root-owned piece** (the brief's own third choice), with one sudoers line that asks for no password. It is not
  installed by `factory apply kit`: only `factory push key`, or `setup`, puts it there, and later installs renew it.
- **The key is a fine-grained token,** not a deploy key (one repository each) nor a GitHub App (an hour's tokens, and a key to mint them
  with). You say its last day, as the kit cannot read it.
- **Remotes are https addresses or folders.** An ssh address is refused: the key would be another kind.
- **A remote that is a folder needs no key,** and is written as you, not as root.
- **A halt stops the pushes too.**
- **The first push of a space scans its whole history.** An old key in it stops the push until you allow its place, once.
- **What an ended order left on a branch before copies were on is pushed with it.** A punch-list order denied for good has no order after it
  to wait for, and all later work stands on what it left.
- **The push helper connects directly,** with no proxy and only the system's own certificates.
- **A space that uses Git LFS is not pushed by the kit;** Health says so.
- **A space with `own_copies` off is not pushed by the kit.** Its trades commit on its branch itself, so what is there may be unconfirmed;
  Health says so and you push it yourself.
- **A submodule's own commits are not pushed to its own remote.** The push sends the space's branch; what a submodule points at has to be on
  its remote by its own space's push.
- **The board never quotes what a program printed,** as it is in git and a failing test may print a password: it says how a suite or a
  build ended and where its log is. Part 2's reasons, which quoted the last lines, changed with it. So is a suite's first run at the intake: its log is
  `<layout.copies_dir>/<space>/take-in.log`, and stays.
- **A red branch blames no order, and takes in only what makes it green.** Where a commit made by hand broke the branch, what is confirmed
  waits. An order of tests alone does go in: the code order that repairs the branch begins from its tests.

### Q47 · Choices made building v2.0.0's part 4 (2026-12-31, for the owner to check)

K1 and K2, the room and short orders:

- **An order that names a function or a line is refused,** not only discouraged (the brief's own choice). A trap that names one is refused
  too; a trap may name a file, and a text may not.
- **An order of a chore of the owner's may name files in its text:** it says what he is to run.
- **A generated file in an order's package is named in its traps,** as its room has to install it unchanged.
- **The room's own session writes one file in a copy, the pending list,** which its page has it keep. Everything else is a subagent's.
- **Which subagent wrote the tests is held by the fence only within an order of two phases** (`board.tests_and_code = "one"`). A tests order and a
  code order are two copies already, and a subagent is held to one.
- **A room may start any kind of subagent,** Claude Code's own among them. The fence holds each as it holds the kit's.
- **The signed table's rows for the old page are answered by `ROOM-RULES.md`,** rule by rule, not row by row: the page is written anew.

K3 and K4, places:

- **A subagent lends its place to one helper,** one it started in the background too: the hook cannot tell whether it waits.
- **A place is free again** when Claude Code says the subagent ended, when its session's process is gone, when its transcript has been silent
  30 minutes, or when it never began within a minute of being let through.
- **A place told as free is kept 5 minutes** for the agent it was told to, then goes to the next in line. One lent is kept from other borrowers of
  its list only: must-finish work, and an agent whose own place it is, still go before it, and it is told again.
- **A room is in line once for an order and a type of subagent,** however often it asks: a second try is mostly the first in other words. Two of
  one type for one order, refused together, are told of one place; the room asks again for the other. The inspector's checkers count by item.
- **Must-finish work goes before the punch list even where the place is another room's own** (the brief: "wherever the place came from"); within one
  list the owner goes first. The inspection's own places are for its reports of either list.
- **The places may be fewer than all the baselines together only where `places.most` is set lower.**
- **With the watcher silent nothing is lent:** each agent has its own places, as when the count cannot be read.
- **A message that starts an ended subagent again asks for a place,** as a new one does.
- **A room's subagents may start their own, one level down,** as the inspector's could; Claude Code's own limit in a session is twice `places.most`, as it counts a waiting parent too.
- **The old record of which order sat on which place is not carried over:** a day recorded before is "not measured".
- **In a pace hold no new subagent starts, an order's in work neither** (the brief: "no new subagent starts past a hold"). What runs goes on, and so
  does a parent's first helper, on its parent's place. An order picked before the hold therefore waits where its next subagent would start, and is told
  when the hold lifts. The other way, orders in work go on to their end, is `may_start` in `hooks/place_count/count.py`.
- **With two lists, a place past the baselines opens for must-finish work only when no other agent's own place stands unused:** those are lent first.
- **Where neither the count nor a note of a start can be written** (a full disk), an agent still has its own places, by what Claude Code says has
  started: several asked for in one message may then pass it by a few.
- **A `/clear` ends no background subagent:** Claude Code lets them run on, so they keep their places until they end or fall silent.

K5, how many places:

- **The replay is of an invented week,** made hour by hour with the shapes a real one has: no real factory's figures belong in this repository.
- **A place's cost takes seven days of the factory's own record,** five points of the week used in them, and is read over the newest 48 place-hours.
- **An estimate moves by one each 10 minutes,** up behind the pace line and down when not; with the pace off, an even week is its line. Up only while all it has are in use.
- **A silent ledger, or a week's meter an hour old, keeps the number as it is** rather than fall to the baselines; a ledger silent for a day is none, and a meter silent for a day is no reading.
- **With no weekly reading the places go down to the baselines one each 10 minutes,** as every move does; the old rule went there at once.
- **What the sessions use while no subagent runs is in no place's cost:** it would halve the places after a quiet weekend.
- **A cost is read over the hours the ledger covers alone.** An hour or more without a row, and a minute marked as wrong, count for neither side.

K6, a room that is down:

- **Only a room is started again this way.** The inspector's and the vault's sessions are as before: Health, and part 6's letter to the millwright.
- **"Stuck" is the kit's to see from outside:** the turn over with an order picked and nothing running, or for 15 minutes inside a turn no tool call,
  command or subagent seen. With the monitor down nothing is taken as stuck. A room that works on the wrong thing is not seen.
- **A call under way that is no command,** to an MCP server say, has an hour: four times the 15 minutes. So has a room whose claude hangs in such a call.
- **A shell that began within ten seconds of its claude is taken for an MCP server's,** not a command: a command begun that soon may be cut short after
  the 15 minutes. A server connected again later is taken for a command: a room with one is told after `board.stopped_minutes`, as before, and not
  started again while it lives.
- **A subagent freed as silent (`places.silent_minutes`) is waited for half an hour more** before its room counts as having nothing running.
- **Words waiting unsent in a room's box keep it from a restart:** they are the owner's, as at a new version's restart.
- **With `places.most` 0 only a dead room is started again:** no subagent is counted then, so a live one may still have work running.
- **A room with a subagent in line is not started again,** even with another order of its standing still: it is told after `board.stopped_minutes`, as before.
- **A second fault within an hour of a restart counts as one that did not take.** A room up for ten minutes after it was given up has come back.
- **One that goes on when told and stops again is told again,** three times at most in a row, before it is started again.
- **Rooms that fail in one way are one letter and one alarm:** their starts fail, or they stand still again, or their sessions go again; the others
  within the hour are on Health alone. An outage that ended sooner is found at the next try, two hours on at most.
- **A room that takes no line is started again too,** unless the words in its box are the owner's.
- **A room that had registered idle and had nothing in work is left down:** the loop starts it when something comes, as before.

## Closed

- **Q41 · A `factory down` during a long start** (raised by the reviews of v21.9 → closed v21.10, 2026-12-26): built, in a
  release of its own. The owner's down ends it; the kit's own stops and restarts do not.
- **Q33 · The watcher re-reads every order for each task it looks at** (raised by package 22, K3, 2026-12-13 → ruled
  2026-12-13 (package 23, R-3): option B, a separate change after v20; done in v20.1, K4). Corrected figures: a
  simulated day took 542 to 623 seconds here (not 542 to 588) and 688 to 756 on CI's runners, and the pieces' limit is
  now 2,400 seconds (not 1,200). The task reads (`floor.task_state`, `floor.task_orders`) and every caller that needs no
  order read the record's bookkeeping alone (`floor.own`), and 28 of the 38 locks take no order file; on the day's
  fixture, two watcher turns open 2,828 order files where they opened 33,002, and `floor.read` runs 4 times where it ran
  1,184. A day piece, run alone at 4 workers here, takes 344 to 347 seconds where it took 596 to 609, under the
  10 minutes K3 asked for. The answers are the same: the day's 24 tests pass unchanged, and a write between two calls is
  seen (`bin/tests/test_v20_1_floor_reads.py`).

- **Q31 · An install's millwright job filed during a halt, its session down** (the review of #48, package 18 → ruled
  2026-12-12 (package 19): option (c)): `factory resume` names the job and the window in its lines. When the open
  update window's install letter waits in the millwright's mailbox and its session is down, it adds "the millwright's
  install job <letter> waits, and its session is down: `factory up <millwright>` starts it"; when the window has closed
  as well, "its update window closed at <time>: run `factory apply kit <release>` again" (`halt.install_words`). The
  resume still starts nothing and moves no window; the CHANGELOG's known limit stays and says what it names. Tested on
  the simulated clock, the session down (`test_v20_halt_after.Install`).
- **Q13 · Whether every readiness review needs the owner's sign-off** (raised v14, K3 → closed 2026-12-03, retired by
  v19.3's K9): the readiness review, `reviewed::` and `factory check vault --ready` (with its `ready.reviewed`) are
  gone. A goal opens when it is planned: in a phase the owner signed open, once the goals it comes after are
  accomplished and no open gap at goal or task level holds it, worked out by the kit; nothing is signed per goal.
- **M6's mailroom settings in `mailroom.json`** (decided M6, "because one mailroom serves several factories" →
  superseded 2026-11-26 by the owner, built in v18.7): "i think its time we bring the mcp server into the factory ...
  we can rename it from the mailroom as well, probably just factory mcp." Each factory runs its own server, the factory's
  MCP server (`factory_mcp/`), from `[mcp]` in its factory.toml, started by `factory up` and checked by `factory verify`;
  the old table, the old secret's name and `mailroom.json` are still read for v18.7, each with one line.
- **Q26 · Which folders Health's letters walk skips** (raised v17.11, K4 → closed 2026-11-21 by the owner, built in
  v17.11): the run queue and the frozen folder, which no agent reads; the broadcast folder stays counted, since every
  agent reads it. A frozen letter is never opened, but its name still marks its day a freeze, so the freeze bands stay.
- **Q17 · A fixed verdict line in the inspector's letters** (raised v15, K4 → closed 2026-11-17, built in v17.3, K5):
  the owner's yes of 11-04, for a later release. Every inspector letter that judges a commit carries
  `**Verdict:** tests accepted | tests rejected | done accepted | done not accepted` (its charter, one line, and
  `mail/templates/verdict.md`); `efficiency_records.read_letters` reads it, and a letter without it by its words as
  before; a value that is none of the four is a Health finding, never a guess; the Efficiency screen's Approximate
  note dates the switch.
- **Q6 · Serving the monitor over Tailscale** (M6 → closed 2026-11-07, v16.4): the owner's call ("can we make it
  possible for me to view the dashboard from my phone? perhaps a better avenue than a randomly generated link"). Tailscale
  Serve in front of the collector, which still binds 127.0.0.1; the tailnet's name is `monitor.public_host`, instance
  config, never in the kit; the kit prints the one `tailscale serve` command and never runs it. A login is remembered
  per device, each for its own lifetime or for good, and a phone is added with a pairing code.
- **Who moves a vault chore** (the review of #3 → closed 2026-11-01): the owner's call, relayed on #3. A task with
  `component: vault` is the vault's own: it claims it and logs the claim, then asks the inspector for the verdict with
  `an inspection`, which Health allows from the vault only for its own chores. The orchestrator never claims one.
- **How the vault runs the vault check** (V12-BRIEF → closed 2026-10-31): the owner, in the session. The read hook
  lets the vault run `factory check vault [path ...] [--json]`, as `factory` or the kit's own `bin/factory`, and no
  other `factory` command, every path inside the vault; the vault's charter says to run it before reporting a vault
  chore. The other option, that only the inspector and the owner run it, was not taken.
- **What a `holds:` link resolves to** (V12-BRIEF → closed 2026-10-31): the owner, in the session. The brief says
  every wikilink resolves, but a hold names a letter or a run request, which lives in the mail folder: the check
  resolves it to a file of that name there, by name only, and one in a `handled/` folder is a stale hold.
- **A conventions figure for a stem from the wrong sender** (the review of #2 → closed 2026-10-30): the owner's call
  of 18:42. Health counts `a work package` from anyone but the orchestrator, `an inspection` from anyone but the
  orchestrator or the owner, and `a vault update` to anyone but the vault, from the `Asking for:` line of every letter
  (header block only, which item 7 already reads), and lists each offending letter by its name's parts (sender,
  mailbox, task, `wo-<n>`, date; never a body or an ask line), a letter to the owner linking to it in Mail.
- **Which letter holds a task** (the review of #2 → closed 2026-10-30): the owner's call of 18:42, and his answer in
  the session that it wins over an earlier reading recorded here as "no". Every hold on a letter, to the owner, an
  agent or a design session, says which letter it is: the subject (read from the header block, written out as the
  run console writes a field), the `wo-<n>` when the name carries one, the sender, the date and the letter's name. A
  letter to the owner links to it in Mail; Mail lists only the owner's mailbox, so the others carry their mailbox and
  name instead of a link (the owner, in the session). Run-request holds are unchanged.
- **The tab bar** (closed 2026-10-30): the owner's call of 18:45. `Lanes · Board · Roadmap · Mail · History · Health`
  on every screen; Strips and Wall leave the bar but still route at `#/strips` and `#/wall`; the page starts on Lanes
  for no hash, an unknown one, or a remembered Strips or Wall.
- **Q1 · What the `an inspection` stem means** (M3 → closed 2026-10-29): the owner, option 2 with the orchestrator
  as the sender. It is the orchestrator's request to the inspector for a verdict, "accept these tests" (a tests
  commit) and "judge this task" (a task proposed done): check this against its spec and requirements and return a
  verdict; it never blocks a merge. Sent by the orchestrator only, and the owner by hand; the mailroom still refuses
  it, so its stem list is unchanged. `mail/PROTOCOL.md`, the orchestrator's and inspector's charters and
  `method/how-the-factory-works.md` say so; nothing goes as `a reply` any more.
- **Q10 · Who commits the vault's `Conformance/` folder** (V0 → closed 2026-10-29): the owner confirms the
  default as built. Its own repository inside the vault folder, ignored by the vault's, written and committed only
  by the inspector. No code change.
- **Q11 · How a later task changes a frozen requirement** (the v10 review → closed 2026-10-29): the owner adopts
  `replaces:`. Tests follow the spec: a test is frozen against the code meant to pass it, never against a
  deliberate change to the spec. The vault writes the change as a pending callout and gives the task `replaces:`,
  from the board and conformance, never the code; the tests stage rewrites each replaced requirement's tests to the
  new behaviour (failing on the current code) or retires them; the inspector accepts a changed frozen test only if
  every requirement tagged on it is in `replaces:`; on done each closes in conformance as `replaced by` the new IDs
  and is no longer checked. One left out breaks on the next merge, as before. The pytest plugin needs no change: a
  rewritten test carries the new task's ID, which is listed like any other, and a retired test is deleted.
- **Q12 · Whether the inspector checks every commit since the last one it saw** (the v10 review → closed
  2026-10-29): the owner confirms the default as built. No code change.
- **The inspector and the vault's commits** (2026-10-29): the owner. The inspector never reads the vault's git
  history and is never poked by a vault commit; it reads a spec section's current text when it judges a task. The
  merge trigger (V7) is set on crew repositories only, and `factory apply` refuses the vault's.
- **Red suites between a tests commit and its code** (2026-10-29): the owner, option A, with the guards the
  millwright proposed. Not-yet-built requirement IDs live in a pending list beside the tests; a listed test runs as
  strictly expected to fail, so it turns red the moment it passes; a listed ID with no test is an error; the
  inspector refuses done while any of a task's IDs is listed. Built at V3 and V7.
- **How the vault's code-blindness is enforced** (2026-10-29): the owner, option A. The read hook refuses `Read`,
  `Grep` and `Glob` on crew repositories, and the vault's Bash is an allowed list; anything else is refused. Built at V5.

- **Q3 · `git rm` of a settings file passed the fence** (M2 → closed 2026-10-27, before M8): the default, on
  claude_code_dev's word for the owner. The scanner reports `git rm`'s operands as deletes (`--cached` too; with
  `-r` a folder), so the fence judges each one; a pathspec git matches itself (a quoted wildcard, `:` magic,
  `--pathspec-from-file`) is refused as unresolved, and `-n` changes nothing. Deleting a folder now judges every
  settings file, hook folder and factory file inside it first, so `git rm -r` and plain `rm -r` of a folder that
  holds a settings file are both refused. Fence suite +21 cases, 12 of them failing on the old code first.
- **Q5 · The mailroom's poke typed the caller's text into a terminal** (F4; M6 → closed 2026-10-27, before M8):
  the default, on claude_code_dev's word for the owner. The poke types `New mail: <mail folder>/<box>/<file>`
  and nothing else: the folder is the server's, the box a checked mailbox name, the file a slug. The subject stays
  in the letter. Changed in `mailroom/mailroom.py` and in `factory new`'s poke; a test for each, with shell text
  and a newline in the subject, failed on the old code first. The live `~/mailroom` is the owner's to update.
- **Fix orders' stem** (M3, 2026-10-25): the inspector's fix order to the orchestrator is `a work package`,
  beside the vault's tasks and the orchestrator's work orders. The owner.
- **Q2 · Who may write the fence's policy** (M4 → closed M5, 2026-10-25): settled by the BRIEF, which
  withdraws the orchestrator's old right to change the fence. Nobody writes `factory.toml`, the kit's
  `hooks/`, the installed `fence.hook_dir` or the update window; the orchestrator keeps only other agents'
  settings and roots. Changes to the fence arrive as kit releases, installed by the owner (`fleet-apply kit`).
- **Q7 · The monitor's design package** (M6 → closed M7, 2026-10-25): The owner chose to remove
  `monitor/design/` from the kit. The tests and the sample server read invented samples in
  `monitor/samples/` (35 files, 0 deny-list hits); the 53 renders that showed real names are deleted and
  made on demand; the deny-list scan covers all of `monitor/`; the history sweep drops both from every commit.
