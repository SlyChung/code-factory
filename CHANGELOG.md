# Changelog

Each release is one factory upgrade. A release always has three numbers, `v2.0.0`, and each says what the owner has to do:

- **the first, a big release:** a fresh install, or work of the owner's;
- **the second, a small one:** it adds something, and `factory apply kit` installs it;
- **the third, a patch:** it only fixes.

This file has two parts: v2.0.0 on, and [the first generation](#the-first-generation), v1 to v21.11, as it stood. The first
generation's tags stay and are never walked; nothing is installed over a factory that runs one of them.

| Version | Date | Upgrade | Kind | State |
| --- | --- | --- | --- | --- |
| v2.0.0 | at the tag | The second generation, installed fresh: names by number, tests tagged with the spec's own requirements, inspections that keep up, a phase's work on two lists with a check before it closes, and releases of three numbers | kit | proposed |

## v2.0.0

**v2.0.0: the second generation.** It is installed fresh, in new folders (`factory init`), and never over a factory of the first
generation. **On `v2-dev`: nothing here is installed until the owner says so.** What was built as v22.1, v22.2 and v22.3 was never
released and is part of it.

### The kit's version (part 1, K6)

- **Always three numbers,** everywhere a person or the kit writes one. `factory apply kit v2.0` is refused.
- **Only three-number tags are releases.** `v20`, `v21.10` and the rest of the first generation stay as they are in a repository and are
  never listed, walked or counted as behind.
- **An install over a first-generation factory is refused in one line,** before anything is written: it is a fresh install.
- **The first generation's `upgrades/` files are gone from the tree;** their tags still hold them. So are the parts of the installer that
  brought a running factory from one of its releases to the next.
- **An install sends the vault one letter,** whatever it walks.

### The project's version (part 1, K7)

- **What a factory builds has a version, and it follows the phases:** the owner's signed close of phase 3 makes `0.3.0`. The board records
  it with the commit every crew repository's branch is at, and the kit tags each of them `v0.3.0` there. `method/naming.md` is the page.
- **8b after `0.8.0` makes `0.8.1`,** and so does any phase closed after a later one.
- **`factory board sign 1.0.0`, the owner's:** it shows what `project.version_one` in `factory.toml` asks for, what of that is not proven and
  which phases are open; `--confirm` makes it. From there each closed phase raises the middle number.
- **`project.version`** is the version a project arrives with.
- **A close is refused while a repository has that tag at another commit.** A tag git could not make is made by the watcher's next
  pass, at the commit recorded; Health names it until then.
- **No agent tags:** the fence refuses `git tag` but to read, a `push`, `fetch`, `pull` or `update-ref` that names one, and a write of git's own files for
  them. It reads command text, so a tag made by a program, an alias or a git setting is not seen. **So the kit looks too:** at each pass a
  version's tag that is gone is made again at the commit recorded, and one that was moved is named on Health.
- **The Roadmap** shows the version now, the one each phase made and the one each will make.

### Spaces (part 2, K1)

- **A space is one repository with its settings, in one agent's room:** `[spaces.<name>]` in `factory.toml` says its room,
  folder, branch, test command, how many orders it takes at once and the paths in it that always count as strict
  (`docs/build/factory.toml.md`).
- **Its folder may be at any depth in its room's.** The fence, the merge trigger and its record, the crew and the screens find
  it there. Before, only a repository directly inside an agent's folder was found.
- **The space decides which agent gets an order.** The planner names it (`factory board add task <goal> "<title>" --component
  <space>`), never the agent. A task of a trade's in no space, in one that is not there or in another agent's room is refused.
- **A repository with no entry takes no order,** and a bare `factory check` names it. So with a space whose folder is missing or
  no repository, and with a task whose space has gone, or has moved to another agent's room.
- **`factory repo-new <room> <name>` makes the repository in its room's folder and writes its entry.** `--dir <folder>` puts it
  deeper, `--test "<command>"` gives its test command. `factory new trade` writes an entry for each repository already in the new
  agent's folder; where that folder is a repository and holds others, or holds one deeper in, it asks which are the product's
  (`--repositories itself`, `direct` or `inside`). `factory retire` takes a retired agent's out.
- **A space's folder that is a link takes no order,** and `factory check` says where it leads.
- **A phase does not close while a space's folder cannot be read,** and no work is accepted whose commit no space's repository shows.
- **Refused in `factory.toml` now, each with where it went:** `agents.<stem>.branch` and `board.strict_paths` (both a space's),
  and `ops.trades_dirs` is no setting any more.

**Defaults one edit can undo**

| What | Where | Default |
| --- | --- | --- |
| How many orders a space takes at once | `spaces.<name>.orders_at_once` | 2; one where its orders have no copies |
| The paths that make an order strict | `spaces.<name>.strict`; the vault's, `board.vault_strict` | none |
| The branch a space's merges are seen on | `spaces.<name>.branch` | `main` |
| A space's folder | `spaces.<name>.dir` | its room's folder and its name |

### One set of versions, one environment for each room (part 2, K2)

- **One file lists every library of the project, its own shared ones too, each at one version** (`versions.file`), and which rooms
  have it. Each room's environment is built from it (`bin/versions.py`). The kit writes the file. `factory check` names a repository
  whose own declaration does not allow the list's version, and a list changed by hand; a change is judged by the suites alone.
- **A change of version is an order of its own, and the kit works it:** `factory board add version <library>==<version> ... --why
  "<why>"`, the planner's, or a trade's for its own room. A new environment is built beside the one in use for each room that has
  the library; the suite of every space in those rooms runs on it; all green, the new ones take over in one write. Any red, nothing
  changes, and the order goes back to the planner naming each space that failed. One change at a time; one the kit was stopped in is
  cleared away and made again; with no room on the disk it waits, and Health says so.
- **Work under way is not disturbed.** An order ends on the environment it began on (`env` on the order; the inspector's brief names
  it); one put down goes on on the new one when it is picked again. Its room takes no new order until then, and the kit starts the session again on the new one. An old environment goes once
  nothing uses it and it is not the set before.
- **`factory versions back` puts the set before in use again,** the whole product at once. `factory versions` shows what is in use and
  each library new today, with who asked and why (`<tools_dir>/versions/news.jsonl`, for the front desk's day).
- **No agent installs into an environment** (the fence's INSTALLS): pip, conda, `uv`, poetry and the like are refused, with the order
  to ask for instead, and so is one whose verb the text does not say. The scanner reads the command after `time -p` too (it took `-p`
  for its name), the one `flock` runs, and what `conda run`, `uv run`, `poetry run`, `pdm run`, `pipenv run` and `pixi run` run, which every lane rule now judges (one with an option the fence does not know is refused, as what it runs is not known); its pin moves with it, to `db83cfca2e42272e`.
  A suite or a library's build the kit runs is nobody in the factory (`bin/spacecode.py`): a `factory` command in it is refused, and nothing it starts outlives it.
  **What the fence does not see:** it reads the usual ways to write these commands, not every one, and a script or a tool may install by
  a way its text does not show. So each environment is closed as it is made: nothing in it can be written until the kit takes it away.
  **What it does not stop:** a suite is the owner's user, so one written to break out (it kills the kit's process above it, say) can; on
  macOS one that detaches itself is not seen. The fence reads command text, so a script that installs is not seen; an environment in use is
  also closed to writing, and what a change builds never starts from it. A throwaway environment's own pip, called by its path,
  passes.
- **The project's own shared libraries are installed at a version,** from a commit of their space (`--space <space>`), tagged
  `<library>-<version>` once in use. Never from a working folder.
- **Gone:** `factory env-promote` (`fleet-env-promote`), `ops.rebuild_script`, `ops.rebuild_python`, `launcher.env_stamp`,
  `launcher.env_log_dir`, and `factory envs --repair`: an environment is built whole or not at all.
- **The machine's managed settings do not change,** so an older factory on the same machine still passes its own `factory verify`. An
  agent's `factory versions` is refused by the write fence, and by the command itself however it is run.

**Defaults one edit can undo**

| What | Where | Default |
| --- | --- | --- |
| Where the list is | `versions.file` | `versions.toml` in the project's root |
| What a change leaves free on the disk | `versions.free_gb` | 5 |
| How long one space's suite may take | `versions.test_minutes` | 60 |
| How often a waiting change is tried again | `versions.retry_minutes` | 10 |
| How many earlier sets are kept to go back to | `bin/versions.py`, the state's `before` | 1 |
| Who asks for a change | `board.may`, `add version` | the planner and the trades |

### A space's page (part 2, K3)

- **Each space has a page, its repository's `CLAUDE.md`:** what it does, what others rely on, what is forbidden, how to test it,
  known traps, in 600 words at most. `factory check` names a space with none, one past the cap and one with the template's blanks
  still in it. `factory repo-new` makes it from the template.
- **`factory board brief <wo>` prints what a subagent needs for an order in work:** the order, its requirements with where each
  one's section is, the tests accepted, and the space's page whole. Before, it answered for a reported order only.
- **An order that makes the page untrue changes it in the same commit.** The inspection reads the page as the commit has it, and may
  deny for one left false (`page false`). One that could merely say more is no fault.

**Defaults one edit can undo**

| What | Where | Default |
| --- | --- | --- |
| The words a space's page may run to | `board.page_words` | 600 |

### Each order in its own copy, and the kit merges (part 3, K1 and K2)

Every order in a repository worked in the same folder on the same branch, so the repository was locked from the pick to the verdict,
and work that was denied was already on the branch.

- **An order has its own copy of its space from the pick:** a git work tree on a branch with the order's full name. Its subagents
  work there and nowhere else. `method/merging.md` is the page.
- **The space's own folder is written only by the kit.** The write fence refuses an agent there, `git` that reaches past the copy, and a
  subagent that writes in a second order's copy. **It reads a tool's path and a command's text: what a script writes by itself, and a
  trade's own session that mixes two orders, it does not see. The charter has the rule.**
- **`factory copy test <wo>` proves what a run tested:** each of the space's modules has to have come from the order's copy. A run on an
  installed older version, or on another copy, says that it does not count. It is Python's imports that are seen; for a space in
  another language `source = []` leaves the exit code alone.
- **Two runs do not meet:** a scratch folder, twenty ports no other run on the machine has, and a container name for each.
- **An order is finished when it is merged.** Once it is confirmed the kit brings the space's branch into the copy, scans what would be
  merged, runs the whole suite there, and moves the branch on. So the branch is never red. An order that waits on another waits for its
  merge.
- **A conflict or a red suite sends the order back to its room,** first on its list. It is no denial. The third time it is stuck. The
  inspector then looks only at what was changed to make it fit.
- **The scan** stops an order that would bring a key, a value of the factory's own secret files, a database or a file past 5 MB into git, and
  tells the vault and the owner the place and the kind.
- **The kit's own merges make no merge order.** A commit nobody ruled on (the owner's, a housekeeper's) still does.
- **A trade's housekeeper works in a copy too,** and the kit merges what the trade commits there.
- **A space takes two orders at once,** from pick to merge, where the factory has a place free for the second. The inspector may rule on
  two reports of one space at once, each in a throwaway copy; the planner links two orders of a task that change the same part.
- **Efficiency shows by space** what was merged, what came back and why, the time from confirmed to merged, and how long the space held as
  many orders as it takes, so you can see whether two is right.

### The push (part 3, K3)

- **What is merged goes to the space's remote,** `spaces.<name>.remote`, with the versions' tags. A failed push stops no work; it is tried
  again, and is red on Health after a day.
- **No agent can read or use the key.** A root-owned helper (`fleet-push`) holds it: it takes a space's name and nothing else, never forces, never
  deletes, and refuses a caller with a Claude Code session among its parents. `docs/fleet-ops.md` says what that does not stop.
- **`factory push key` is the one command,** the owner's: the helper, what it may push, one sudoers line, then the key.
- **What no push has carried is scanned first,** the owner's own commits too. What the scan finds is told as a place and a kind.
- **With no remote or no key the factory works,** and Health says so.
- **A space with `own_copies` off is not pushed:** its branch holds what nobody has confirmed. Health says so.

**Defaults one edit can undo**

| What | Where | Default |
| --- | --- | --- |
| Whether orders have their own copies | `board.own_copies`; one space's, `spaces.<name>.own_copies` | true |
| Where the copies are | `layout.copies_dir` | `_copies` |
| How many times back from a merge is stuck | `board.merges_before_stuck` | 3 |
| How long one suite may take before a merge | `board.merge_minutes` | 60 |
| What the scan passes over | `spaces.<name>.scan_allows` | nothing |
| What the scan looks for | `bin/merging.py`, `DATA_NAMES`, `KEY_RE`, `MOST_BYTES` | keys by their shape and name, the factory's own secrets, databases and dumps, 5 MB |
| Whose suites a `contract` order runs too | `spaces.<name>.relies_on` | none |
| How often a merge that waits is tried again | `bin/merging.py`, `RETRY_SECONDS` | 5 minutes |
| How long a push may fail before it is red | `board.push_red_hours` | 24 |
| How often a failed push is tried again | `bin/pushing.py`, `FIRST_RETRY`, `LAST_RETRY` | 5 minutes, doubling to an hour |
| When Health names a key about to end | `bin/pushing.py`, `KEY_DAYS` | its last 7 days |
| The ports of an order's tests | `bin/copies.py`, `FIRST_PORT`, `PORTS` | from 21000, 20 each |

### Rooms (part 4, K1)

The old trades each followed one recipe, whatever the job was: scout, test-maker, implementation, review.

- **The agent type is `room`, in place of `trade`,** everywhere: the settings, the pages, the commands, the screens. Nothing answers to the
  old name, as v2.0.0 is only ever a fresh install. A room holds one space or many.
- **How an order is worked is the room's:** how many subagents, which kinds, in what order, on which model. The kit's seven are tools it may
  use. Its settings allow any kind of subagent and refuse none.
- **Its page is 897 words, from 1,495, with five rules.** `docs/build/v2.0.0/ROOM-RULES.md` lists every rule of the old page and where it
  is now, or why it is gone.
- **A room writes no code itself, and the write fence holds it:** in an order's copy its own session writes the pending list and nothing
  else by hand; git and `factory table install` still work. A list that the option `pending_requirements` moved is a subagent's to write. A subagent is held to one order and one stage of it, so in an order of two
  phases whoever wrote the tests is refused the code. **The fence reads a tool's path and a command's text, not what a script does.** In a
  space with `own_copies` off, the page alone has the rule.

### Short orders (part 4, K2)

- **An order says what must be true when it is done, never how:** its requirements word for word, its space, what it waits on, its risk,
  and the traps known there (`factory board add order --traps`). Its text and traps are 120 words at most, requirements apart.
- **An order whose text or trap names a function or a line is refused, and so is a text that names a file.** The refusal says which word and
  why. A trap may name a file. The words of the requirements it covers pass, whatever they quote.
- **A function is known by its form** (`tick()`, "the function parse_row") **or by the space's code,** where a word written as code is what
  a function there is called. It is a rule for a planner who means to keep it: a function named as an ordinary word is not seen, nor one its
  language writes with no keyword, nor a line under 10, as a receipt and an address have lines too.

### Places (part 4, K3 and K4)

A place used to be an order in work, so an order with one subagent and one with six cost the same.

- **A place is one running subagent** of a room's or the inspector's, a small reader the same as a builder. The kit counts each from its
  start to its end, and **a hook refuses one past the places the factory has,** in one line that says what runs and what the agent may do.
  The kit tells the agent when one is free, and keeps it for that agent a few minutes.
- **A subagent that waits on its helper lends it its place,** so parents that wait can never hold every place. One helper: a second at the
  same time takes a place of its own.
- **No place is lost to a crash.** One is freed when its subagent ends, when its session's process is gone, or when its transcript has been
  silent `places.silent_minutes`.
- **Each room has places of its own, one out of the box, and the inspection two.** What an agent does not need is lent, in the score's
  order; when its owner has work it gets the very next place to free. Nothing running is stopped. A denied order and must-finish work still go first.
- **A room picks an order while it has a place free.** One that waits for its verdict or its merge holds none.
- **When the count cannot be read, or the watcher is silent,** an agent has its own places and no more, and Health says so.
- **The vault's, the planner's, the millwright's and the desk's subagents hold no place.** What they use is part of what a place costs.
- **`places.most` at 0 counts nothing:** each agent has one order in work, as a factory without extra places had.
- **Gone:** `board.extra_places_max`; a `factory.toml` that has it is refused, and told of `places.most`.
- **In a pace hold no new subagent starts,** but a parent's first helper on its parent's place. What runs goes on, and who was refused is told when it lifts.
- **The Places screen** shows each running subagent, its order and since when, and who waits. The days recorded the old way are "not measured".
- **A limit:** the count goes by what Claude Code tells its hooks. A subagent it starts without telling them is not seen.

### How many places (part 4, K5)

- **Places = the burn still wanted, over what one place costs in an hour.** The burn wanted is the points of the week left to the pace's
  ceiling, over the hours left. The cost is measured: the monitor's token ledger over the last 48 place-hours, and a point of the week
  as the last seven days' tokens had it. It holds all the factory used while a subagent ran,
  so the agents that hold no place are paid for too.
- **The number moves by one, at most every `places.move_minutes`,** and only when the answer is more than one away. The old rule read a
  meter of whole points and jumped. Over the same invented week (`bin/tests/test_v2_0_0_supply.py --replay`): 121 moves, up to 4 at once,
  against 36 of one each, and 87 orders left undone against 402.
- **A factory without a week of its own figures estimates, and says so:** its baselines, and one place more at a time while the week runs behind its
  pace line, one less while it does not. It adds none while those it has are not all in use.
- **While the ledger or the week's meter says nothing for an hour,** the number stays as it is. A ledger with nothing new for a day is none: the factory
  estimates again.
- **The limit that holds places back from punch-list work is no move:** as it comes and goes, the places it held back close and open at once, as before.
- **Punch-list work's limit is in places too:** the orders goal work could fill, times the subagents an order has really used at once.
- **The Places screen** says why the number is what it is and what a place costs in an hour.
- **Gone:** `board.place_step` and `board.shortfall_minutes`; `places.move_minutes` is what is left to set. A `factory.toml`
  that has either still loads, and `factory verify` names the line.

### A room that is dead or stuck (part 4, K6)

One session now answers for many repositories, so one that is gone or stands still stops them all.

- **A dead one is started again within 5 minutes,** and never one the owner took down. **A stuck one** (its turn over with an order picked
  and nothing running, or its turn standing still for 15 minutes) is noticed within 2 minutes, told to go on then, and started again within 5. One that stopped less than 45
  seconds before the look is told at the next.
- **It begins with its orders:** the line names each one in work, where it stands and the copy that holds what was done.
- **Its places are lent meanwhile.**
- **One restart that does not take goes to the millwright, and the owner is told, once.** The kit then tries every two hours.
- **It leaves alone** a session somebody has open, one put in the background or with a program of its owner's in it, one with a command of its
  own running, one with a subagent in line for a place, and everything in a halt, under a shut gate and in an update's window.
- **A long call that is no command** (to an MCP server) has four times the 15 minutes.
- **How long a room near its context's cap takes no new order is on record** (`<tools_dir>/watch/near-cap.jsonl`): much of it is the sign that a
  room needs a second session, which is not built.

### The screens (part 4, K7)

- **Lanes** has a chip for each order a room has in work, with the subagents that run on it ("wo41 · picked · store · builder ×2, scout"). A
  subagent's own lane says the task and the order its description names; before, it had its room's first.
- **Efficiency** has three new figures, this week beside the last four: the days for each requirement done, from the first pick to the last
  confirm; the subagents for each order; and how long each room stood near its context's cap.
- Efficiency's headline no longer runs over the line under it.

**Defaults one edit can undo**

| What | Where | Default |
| --- | --- | --- |
| The words an order's text and traps may run to, together | `board.order_words` | 120 |
| What a room's session may write in a copy | `hooks/order_copies.py`, `PENDING` | the pending list |
| The most places there ever are | `places.most` | 24, and never past Claude Code's own limit |
| How soon a stopped room is told to go on, and started again | `watch.room_notice_minutes`, `watch.room_restart_minutes` | 2 and 5 |
| How long a room's turn may stand still | `watch.room_silent_minutes` | 15 |
| How often the number of places may move, by one | `places.move_minutes` | 10 |
| A room's own places | `places.room`; `places` in `[agents.<stem>]` for one | 1 |
| The inspection's own | `places.inspection` | 2 |
| How long a place is kept for the agent told of it | `places.claim_minutes` | 5 |
| How long a silent subagent holds its place | `places.silent_minutes` | 30 |
| How deep a room's subagents may start their own | `[subagents]` `depth` | 2 for a room and the inspector |

### Substantial completion

From the owner's brief of 2026-12-23
(`docs/build/v22/V22.3-BRIEF-SUBSTANTIAL-COMPLETION.md`). In the first factory one goal grew
from 27 tasks to 223; of 41 orders picked after the owner listed what had to finish, 28 were on something else and took
84% of the building time. Nothing in the kit read such a list.

**A phase has lists only once the owner approves them.** The planner puts each unfinished task on one (`factory board lists <phase>
propose`), the owner reads them and approves (`factory board lists <phase> approve`). The rules are one page,
`method/closing-a-phase.md`.

#### Two lists, goal work first

- **Must finish:** a goal's requirement cannot be proven without it, and it names which; or it is one of four exceptions:
  loses data, records something false, stops for good, security hole. **Punch list:** everything else.
- **Whatever a must-finish task waits on must finish too,** worked out by the kit.
- The planner lists (`factory board list`), the owner approves by signing the phase open. A task added later goes on the
  punch list unless it names a requirement or an exception (`add task ... --for`, `--because`). After the approval only
  the owner takes a task off must-finish.
- A goal's requirement with no must-finish task is a row of the unplanned board, and a job of the planner's.
- **A trade with a must-finish order ready is named no punch-list order and cannot pick one.** Within a list the score is
  as it was. The inspector takes must-finish reports first; a punch-list report past `board.verdict_wait_minutes` goes
  with them.
- **Extra places open only for work that must finish,** as many as there are such orders to fill them.
- **Punch-list work stops at the week's pace line,** without the lead must-finish work has.

#### The limit, and what comes back

- **`board.punch_limit`, 10 open tasks for each phase.** A task leaves by being done, `merge`d, `drop`ped or `move`d to a later
  phase's task. A drop of a requirement of the spec waits for the vault (`factory board agree`).
- A punch-list order denied past the setting ends without a replacement, and what came after it with it. A must-finish
  requirement whose order was replaced twice and denied again becomes a question to the vault.
- **When the goals are met and only the list is over its limit, it counts as goal work,** places and all. Not shrunk in 24
  hours of work, the owner is told once, with what was added and by whom.

#### The phase check

- **One order (`kind: phase`), written by the kit** when the goals are met and the list is within its limit. It first waits
  for the phase's orders under way; no punch-list order is picked until it ends.
- An item for each goal, each of five security areas and each join, each a new `phase-checker` subagent's, side by side.
  Security items run on the strongest model the factory uses.
- Each finding blocks (a must-finish task), goes on the punch list, or is dropped with why. A finding that looks like a
  secret or an address is refused.
- **A budget of 10 points of the week.** At it no item starts, and what was not covered is listed. `factory board points
  <phase> <n>` adds points and it goes on from there, once no order of the phase is under way. It does not start, or go on,
  with fewer points left inside the gate than it may still use; `points <phase> 0` ends one that waits, as it was.
- Every answer is on the record as it comes, so a session that dies loses at most the items under way. What the check cost
  is kept (`factory board show`).

#### Closing

- `factory board sign <phase> close` is refused, saying what is left; then shows what is carried, dropped, moved, merged and
  not covered, and `--confirm` signs it. What is left goes to the goal the planner named (`factory board carry`), and
  counts toward the next phase's limit. Carried twice, a task is done or dropped first.
- **Fixed on the way:** a carried task with no orders was never offered to the planner once the goal that gave it closed.
  The planner's jobs, the lists and the screens now all read a carried task as its receiving goal's.

#### Measured and shown

- **The Board and the Roadmap** draw a goal's bar in its parts, the punch list lower, with a line such as "Goal orders 84 of
  96 · Punch list 31 done, 14 left, limit 10". The Roadmap adds each list's tokens, building time and denials.
- **The percentage counts must-finish requirements only** where a phase has lists.
- **An order's list is kept from its first pick.** One picked before the lists reads "not recorded".
- **Efficiency** shows each list's share of the tokens spent on work orders, a week at a time.

### Inspections that keep up

From the owner's brief of 2026-12-23 (`docs/build/v22/V22.2-BRIEF-INSPECTIONS.md`). On the first factory's first day on v21.7 an order was built in 14.5 minutes, waited 14 for an
inspection to start and was ruled on in 15; the inspector's session passed its cap eight times; and 39% of the verdicts
were denials, most for a wrong version somebody had invented.

#### One subagent for each report

- **The `order-inspector`**, new: one for each report, a clean start, briefed with the order's number. It reads
  `factory board brief <wo>`, starts the `test-inspector`, `test-runner` and `code-checker` it needs, and writes a proposed
  verdict to the file the brief names.
- **The inspector files it and reads nothing else:** `factory board rule <wo> --answer <file>`. The kit checks the answer
  before it rules: in the form, for this order, at the commit reported, a confirm with no fault, a denial with each
  fault's requirement, question, place and what, within the word limit. Anything else is refused and rules nothing. The
  command prints the conformance row, and each line for the vault.
- **Each row says what is proved.** A tests order's rows read `pending`, or `passing` for a test marked existing; a
  requirement denied never reads as proved. An `owner run` row carries its command, and the kit prints the run request, which
  the inspector may now file on the order it has just ruled on.
- **The plain `factory board rule <wo> confirm` and `deny` are the owner's only now.**
- **Missing or refused, a new one is briefed once.** A second time the order is reported stuck, still reported work, and
  goes back to reported when the owner frees it.
- **What the rules said, and say now.** In the first generation every subagent returned findings, never a ruling. One returns a
  proposed verdict now; the ruling is still the inspector's. The fence refuses `factory board rule` from any subagent of
  the inspector's, its own or a general one, by the command or by the kit's own script.

#### Every place can be lent

- **No fixed four.** Every place that holds a report is ruled on at once, one report to a repository, the longest waiting
  first. A number written in `board.inspector_rulings` still caps it. A report that comes in while others are inspected is
  told to the inspector at its own prompt, and waits for none of them.
- **Claude Code's own limit is respected, helpers counted:** 64 subagents at once, 32 on a machine of 4 GB or less, so 16
  or 8 reports at the default three helpers each. Past it reports queue, and Lanes, Places and Health's line say whether
  it is the written number or Claude Code's limit.
- **What each fact needs** (Claude Code's changelog, read 2026-12-24): a subagent may start subagents from 2.1.172; the two
  limits' variables are read from 2.1.217; 64 and 32 are the defaults from 2.1.349. An older CLI ignores the variables:
  before 2.1.172 the `order-inspector` is given no Agent tool, and does its helpers' work itself.
- A factory with no extra places rules one report at a time, as before.

#### Light or strict

- **Strict** is an order that touches stored data (`data`), keys, sign-in or permissions (`access`), or a contract other
  repositories depend on (`contract`). Everything else is light. `method/inspection.md` has the table of what each must
  catch, may deny for and may not.
- **The planner marks it:** `factory board add order ... --risk data|access|contract|none`. `spaces.<name>.strict` names paths
  that always count. An order with no mark is judged when it is inspected.
- **An inspection raises, never lowers.** An answer that calls a marked order light is refused. What the tests' inspection
  raised holds for the code order, and for the order that replaces a withdrawn one.

#### Every fault, and the second look

- **A denial lists every fault found.** The checklist is finished.
- **A second look** is given the earlier rulings, and what changed since. A new fault in a part that did not change is filed
  once as a task for the planner, linked to its order (`from_order`), and does not deny. One that is no fault the planner
  closes with its reason: `factory board set <task> state=done why="<why>"`. A fault an earlier denial named, or on a line
  written since, cannot be put off this way.
- **Four faults still deny on any look:** it loses data, records something false, stops for good, or opens a security hole.
- **A denial against an earlier ruling on the order names it and says why it was wrong,** or it is refused.

#### Measured

- **`<tools_dir>/floor/rulings.jsonl`**, new, a line a ruling: the wait, the time taken, light or strict, which look, each fault
  and the question it failed, and the tasks filed.
- **`factory board fault <wo> --requirement <id> --where --what`**, new, for whoever finds a fault in work already confirmed. It
  records it and moves nothing.
- **Efficiency has a section, Inspections:** a row a day, denied of all and of first looks, the middle wait and ruling time,
  the tokens, light beside strict, the tasks filed and the faults found later.

### Names (part 1, K2 and K3)

`method/naming.md` is the one page, and `hooks/names.py` the one file that builds or reads a name; a test finds a name's pattern
anywhere else.

- **A number is what a thing is, its words a label.** Phase `p3` or `p8b`, goal `p3-clock`, task `p3-t212-work_room` (`t212`),
  order `p3-t212-wo27-keep-old-store` (`wo27`), question `p3-t212-q44`, run request `p3-t212-run12`, gap `p3-t212-gap115`,
  an order of no task `wo28-mail`. One counter for each kind, for the whole project, kept on the record: no number is
  given twice, its item withdrawn or its file deleted.
- **Every command takes either form,** finds the item by its number whatever the words say, and answers with the name it has
  now. All the kit shows, sends or files says the full name.
- **`add order <task> <what-it-does>`** takes two to five words; `add task <goal> "<title>" [--owner <agent>]` takes one agent.
  `set <task> owner=<agent>` gives it away, its orders with it, never while one is picked or reported, and to a trade only
  in a repository it keeps (`component=` in the same command).
- **`rename <goal> <new name>`** changes every reference in one commit, until the goal's phase is signed open. Its former name
  finds it. Stopped half way, the next write puts every file back. No goal's name begins another's (`p3-clock`,
  `p3-clock-store`): a letter about the one would read as about the other.
- **Phases sort 8, 8b, 9, 10,** on every screen and in every list. Decimals are gone.
- **A commit's message names its order in full;** the `commit-msg` hook refuses one that names it by number alone.
- **A letter is `<date>-<sender>[-<t212 or wo27>]-<slug>.md`.** The fence refuses a new letter of another shape to another's
  mailbox, and says the right one.
- **Limits.** A commit that names no order is not refused: housekeeping and the vault's own have none, and the charter carries the
  rule. A broadcast, or a letter in an agent's own mailbox, is not checked for its shape. A name in a page outside the vault
  is not changed by `rename`.
- **Fixed on the way:** orders and questions were sorted as text in places (order 10 before order 9); a write that removed many
  files asked git about each in turn, so a goal of 200 tasks took 17 seconds to rename, now half a second.
- The setting `wo_prefix` is gone: an order is `wo<n>` in every factory. `[owner] mailbox` is a stem, like every agent's.

### Tests and the spec (part 1, K4 and K5)

- **A test is tagged with the spec's own requirement,** `@pytest.mark.req("clock-store-commits-r2")`. A task lists the spec's
  requirements by their IDs (`factory board add requirement <task> --spec clock-store-commits-r2`), a bare line of its note, and
  copies no word: `show`, its orders and the screens give the spec's words as they are now. Work with nothing in the spec
  behind it keeps requirements of its own, `t212-r1`.
- **`factory board show <requirement>`** gives its state, its tests, and every task and order that touched it. It is proven only
  when every open task that lists it is confirmed. Nothing is stored for it: it is read from the board and the spec.
- **When the spec changes or drops a requirement,** the task that lists it may change its frozen tests and no others. The kit
  itself refuses a confirm where another frozen Python test changed, where a new test is untagged or its tag names nothing, and
  where a dropped requirement's test is left. A requirement met before is owed again once its words change.
- `replaces:` is for requirements of tasks' own only. `spec::` lines under a task's requirement are gone.
- **`met` takes `--task <task>`** where several list the requirement. `factory board edit <task> "- <ID>" ""` takes
  one of the spec's off a task until an order covers it.
- **Tests from before: `Board/Old tags.md` in the vault** (`| Old tag | Requirement |`, a row a pair) says which requirement each old tag
  proves, and no test is edited. `factory check` names an old tag that is not listed. It refuses the whole list where a tag on it is
  also a requirement's name now, naming the pair, and where a row is malformed. A later part writes the file.
- **Limits.** The kit reads tags and changed tests in Python only. In other languages, and for a helper or a fixture a test uses, the
  inspector's reading holds the rule. A goal's own requirements keep their sentences: a goal lists none of the spec's. What stands
  around a frozen test (a mark on its file, a condition, a `pytest.skip(...)` of the module) counts as part of it, so a new test that needs
  one goes in a file of its own. A frozen test found faulty changes only once the spec's words do, or by the owner's own commit,
  taken when the owner confirms the next order on it by hand; a checked merge accepts no test.
- **A test is frozen once an inspector confirmed an order for a requirement it is tagged with,** and so is one the repository had before the
  factory's first order there. Until then it is anybody's to mend: a denied order's test may be in the branch by then.

### The owner's tracker (part 5, K1)

- **The tracker is a setting.** `factory.toml`'s `[tracker]` says where the owner's is and which of its tools does each of
  six things: post progress, put up a notice, take one down, list the deliveries waiting, fetch one, close one. The kit
  names none. One adapter: an MCP server over HTTP (`docs/tracker.md`). Nothing posts to it yet: the desk will (K2).
- **Nothing waits on it, and nothing is knowingly sent twice.** A process of its own beside the watcher sends what waits. A
  tracker that is down is tried every 5 minutes; a notice waiting past half an hour goes to the owner's mailbox instead; one
  whose answer was lost is looked for, or he is told it may be up. Health says since when. With no tracker, all go to his
  mailbox.
- **`factory tracker key | check | status | afresh`,** the owner's, from his own shell.
- **What leaves is read first** (`bin/outgoing.py`): a secret, a person's or a host's address, a path into this machine or
  rows of data keep a notice in the factory.
- **Limits.** The key's file is refused every agent by the read hook, in what a hook can read: agents run as the owner's
  user, and a program one starts by a way no hook sees could open it. `method/how-the-factory-works.md` carries the
  rule for the rest: the owner's keys and records are never opened. The scan reads shapes and the factory's own secret
  files: a secret in plain words passes. A tracker that only takes a browser sign-in is not supported.

### The MCP server only reads (part 5, K5)

- **`send_letter`, `handled`, `rule` and `propose` are gone.** No tool changes a file, files a letter or answers a question: a
  test runs every tool the server has against a toy factory and compares the whole tree. What it reads stays: the
  factory's mail, spec, board, open questions, goals and plans, figures and listed files.
- **It is named `<project> factory`,** from `[project] name`, wherever a client shows a name, and its instructions say it in
  their first line, with where a change is sent instead.
- **The fence refuses a letter to a folder that is no mailbox of the factory's** (`MAILBOX_NOBODYS`), an old design session's among them.
- **No mailbox belongs to anyone outside the factory.** `factory mailbox new` is gone, and `[mcp] senders` and `poke_skip` are
  read by nothing: a file that names them is told to take them out. Letters still in a design session's old mailbox stay
  where they are, and `factory check mail` names it.
- **A design session's decision reaches the vault through the owner:** his answer on the board (below), his ruling, or a
  change order he sends (`method/change-orders.md`). A decision made provisionally is confirmed or overturned the same way.

### The owner answers on the board (part 5, K3)

- **The dashboard's Board shows each question that waits for him** ("To answer"): one put to him, a gap the vault raised, an
  open question note; with what it holds up, the asker's choices and default. He picks one or writes his own.
- **His answer is written as `factory board answer` writes it,** and the order goes on. A gap's answer (`factory board gap
  answer`, new) makes it the vault's again, his words on it; a note's answer is one ruling letter to the vault.
- **What is settled stays settled.** A second answer, from another window or after a withdrawal, is refused with what stands.
- **The same sign-in and checks as a mail reply,** and no word of an answer in the run log or the monitor's. Run requests are still his to run or
  deny in his terminal: no route runs a command.
- **The vault may reply once to each letter of his that waits in its mailbox** (a change order refused, a ruling it cannot place),
  its digest sent or not: before, the fence took that reply for a second letter that day, and he might not have heard.
- **A dashboard started on a copy of the vault or the mail folder** (`--vault`, `--correspondence`) takes no answers.
- **A new file in the mail folder is made with the Write tool or a plain Bash write,** never by an Edit or a command that changes a
  file: that is how a letter's name says who wrote it. The fence reads a command's text, so a script that writes one is past it, as
  before.
- **An asker offers choices** with `--choices "<one> | <another>"` on `ask` and `gap escalate` (two to six, 200 characters each).

### The desk (part 5, K2)

- **What waits on the owner is a notice on his tracker,** one for each thing, and taken down once it is settled: a run request, a
  question, a gap raised to him, an open question of the vault's that no default settles, a document from someone else. It
  says what is wanted and why, what it holds up, the choices with the asker's default, and where to answer. One settled
  within two minutes never goes up. With no tracker, all of it goes to his mailbox.
- **A line of progress once a day, and when a goal or a phase finishes:** what finished, each library new to the project with who asked and why, what is under way, what is next, and the
  phase's figures from the board. None without a tracker.
- **A new type of agent, `desk`, words them** (`agents/desk/`). A factory has one when its `factory.toml` names it, like the
  millwright. The kit starts it when there is something to word, on the cheapest model, and stops it after; it has no mail
  and no standing session. It sees the board's facts and nothing else (`factory desk jobs`).
- **The kit holds it to that.** The read hook lets it open no file and run only `factory desk jobs | notice | progress | idle`; the
  fence lets it write none, and gives it no tool but Bash, whatever servers its session has. Its words are refused when they hold a number the board does not, or anything `bin/outgoing.py`
  keeps in. What a notice holds up, its choices, where to answer and the phase's figures are the kit's lines, never its.
- **Without a desk the kit's own words go out,** and so they do when it has none within the hour or the usage gate is shut.
- **Limits.** Whether its sentence is a fair account of the facts is its charter's to keep: the kit checks numbers and secrets, not
  meaning. Words that others wrote are among those facts, marked as such; the most a text there could do is spoil one notice's wording.

### A document delivered to the vault (part 5, K4)

- **The owner leaves a document on his tracker, and the vault gets it as he posted it,** byte for byte, its digest in the letter's
  text. The kit does it, not the desk: no agent sees the document before the vault does, and its text gives nobody orders.
- **Who posted it decides.** A name in `tracker.owners` is his; any other, or none, waits for his word on the Board or by `factory
  desk accept | decline`. With no names listed every document waits. One changed after he was asked is asked about again.
- **The vault says it has it** (`factory desk took`, or it files the letter), and the kit closes the task with the day and the change order; or it says what
  is wrong with its form (`refuse`), and its words go back on the task, which stays open. The same text is not delivered twice;
  a text he changed after that is a delivery of its own (`d2`), and its letter names the one before.
- **A change order the vault writes from it counts as the owner's** (`**Delivery:** d1`, `method/change-orders.md`): no limit of
  sections, and it settles what was escalated to him. One already in the form is applied as it came.
- **Whole or not at all.** A document the tracker gives in parts, or over 4 MB, is not taken, and he is told.
- **Limits.** The name is the tracker's word for who posted: whoever can post there as him is him to the factory. Give a tracker
  that shows no names no list, and answer for each.
### Repairs and restarts (part 6, K1)

- **The millwright files a repair of the kit and the kit applies it:** one diff with a test that fails without it, read by a second reader,
  run through the suites and put back when they fail (`factory repair`). What no repair may touch, and how often one fault may be repaired,
  is in `docs/build/OPEN.md` Q45.
- **It asks for a restart instead of doing one** (`factory repair restart`). The millwright and the watcher are started again unasked, by a line
  in the owner's crontab.

### Putting a factory together (part 6, K2)

- **One plan file and one command, from the owner's own shell:** `factory put-together plan.toml` checks the whole plan before it writes
  anything, does all that needs root or a key, starts the millwright and ends. `--example` prints a plan, `--dry-run` says what it would do.
  Run again, it goes on where it stopped.
- **The millwright does the rest by the kit's list** (`factory step`), one step at a time, each read back. The other agents start when the
  owner types `factory up`.
- **Closed paths:** `[reach] closed` in `factory.toml` names folders no agent reads, writes or runs in. So is every other factory on the machine, its
  ports and its sessions, unasked. `factory check reach` looks through each room, its environment, its clones and the crontab for what leads
  there, and lists what it cannot prove. The factory's MCP server serves no file of it, and the settings refuse a file root inside a closed path.
- **Another factory on the machine is left as it was,** the machine-wide settings its own `factory verify` reads included.
- **Limit: the fence reads a command's text.** A path a program works out as it runs is not seen, and a spelling the rule does not know may be judged
  wrongly either way. `method/how-the-factory-works.md`, which every charter has its agent read, carries the rule for the rest.

### Taking in a project under way (part 6, K3)

- **`[take_in] vault` in the plan names an older factory's vault,** and the millwright's list takes it in. It is only ever read, and closed to every
  agent. The spec, its decisions and its glossary come in whole, with their history. Phases and goals get today's names. Finished ones
  stay finished, with their dates; the rest come in with no tasks.
- **Every requirement comes in with its state:** proven or not, by which tests, at which commit. What an unfinished task tells of something
  built is not proven, whatever the older record says. Each old test tag is listed beside the requirement it proves (`Board/Old tags.md`).
- **Everything is counted by what became of it.** One thing with no fate stops the plan before anything is written.
- **Then each space's suite is run once,** on a fresh checkout of its branch, as a merge runs it. What passes with a proving tag is proven; what fails is the planner's to sort. It is a starting line, not a
  gate.
- **`factory board before [<older name>]`** reads what stayed there: tasks, orders, questions, pages.
- **Limits.** Only a vault with a board record (v19.1 to v21) and its own git repository. Tests are told one by one through pytest only. The defaults
  are in `docs/build/OPEN.md` Q45.

### Sorting what is left, and the check before the start (part 6, K4)

- **The planner's first job is the sorting.** `factory board sort` lists what the older factory left unfinished. Each item goes into a task of the new board or is
  closed with a reason; items with one cause name one task. About 20 to a session, then a fresh one goes on.
- **No phase is signed open until nothing is left,** and none is planned before. What is not sorted counts toward no phase and no limit.
- **The owner sees what was closed** in `Board/Sorted.md`, and puts one back: `factory board sort back <item> --why "<why>"`.
- **`factory check start`** says on one page what came in, what is not proven, what stayed, what disagrees, what is red, and what is the owner's to
  do. The millwright's last letter carries it, and the owner's tracker gets the short form. It writes nothing and stops nothing.
- **`board.may`:** the planner's list gained `sort`. A factory that names its own list adds it.

### Caught up with v21.11 (part 1, K1)

- **`main` at v21.11 is merged in.** The two rules on carried tasks are one: a goal of a phase with no lists gives a task on
  once it is accomplished, or its phase is closed; with lists, at once. Approving a phase's lists takes off the older lines that would send its open tasks on, each noted in its
  goal's log; so does moving a goal to a phase with lists.
- **A chore of the owner's whose run an agent must ask for was raised to nobody.** Once all that is left of it is the
  owner's run (`run:: owner`), it is on the planner's list, who writes its orders for a trade. Health says that what to
  run comes as a run request. A run request keeps the task it is for, so one asked for from a letter is not asked for again.
  One written into the queue by hand, not by its form, is on no record and is not counted.
  Its order covers every run of his left, after the steps he takes himself are recorded met. From then on what the chore asks
  for stands: a requirement, a run or another component is refused on it, and on one that is done. What is new is a chore
  of its own.
- The inspector's brief names the runs of a task that ended with exit 0, those from before a denial aside, so none is asked for
  twice. A fault found beside an owner's chore is filed in the repository of its commit, where a trade can be given it.
- A phase closed without lists takes the list off a task it gives on. The planner's jobs about the lists take a turn
  between two spec jobs, as its other jobs do.
- The front door's test failed in a full run on some machines only: it read the settings an earlier test had left in the
  process. A fault of the test's.

### The kit's tests answer in minutes

From the owner's brief of 2026-12-23
([V22.1-BRIEF-FAST-TESTS.md](docs/build/v22/V22.1-BRIEF-FAST-TESTS.md)): "can we rework the tests so it doesnt take forever
to test the repo".

#### The times

One machine: 4 cores (Intel Xeon, 2.30 GHz), 4 workers, an ordinary user, everything run.

| | v21.7 | v2.0.0 |
| --- | --- | --- |
| A full run | 1,827 s (30 min) | 648, 666 and 660 s, three in a row (11 min) |
| Its work, every piece added up | 7,135 s | 2,584 to 2,658 s |
| The longest piece, which no number of workers goes below | 625 s | 177 s |
| On the owner's server, 12 workers, one run | not measured | 661 s |
| One turn of the watcher at rest, on the simulated day's factory | 2.0 to 2.4 s, over 10,000 files of the record opened | 0.30 s, 0 to 31 opened |
| One turn with work to do | 2.0 to 4.3 s | 0.3 to 1.3 s |

#### What reaches a factory

- **The board is read once while nothing has changed (K3).** The live watcher, the board's commands and the monitor's
  readers ask for the record many times a turn, and each time read every file of it. A file is now read again only when
  anything about it changed: its size, its times, its inode. One written in the last two seconds is always read again, so
  two writes in one tick are both seen. A write by another process is seen at the next read, a file that cannot be read
  still raises, and what one caller changes no other sees. A loop that only reads holds one view for its length.

Nothing else here reaches a factory: the rest is the kit's own tests.

#### The tests

- **The write fence's suite runs once, in pieces (K1).** `tests/test_hooks.py` ran all of it again as one test. Its 67
  groups run side by side, and a run of them all fails if their checks do not add up to 3,072.
- **The simulated day stops waiting on programs (K2).** The stand-ins for `tmux` and the session's commands answer inside
  the test's process. They are compared with the programs they stand for, each still has a test through a real one, and
  `KIT_REAL_STANDINS=1` runs them all as programs. The day keeps its length, its steps and what it asserts.
- **A factory is built once and copied (K4).** The first test of a process builds a starting shape, the next ones get a
  copy at the same path, with its times and modes. `KIT_FRESH_SHAPES=1` builds each afresh.
- **No test was removed (K5).** The slowest files wait on real installs, real `factory-up` runs and real terminals.
- **A quick run (K6): `run_tests.py --changed <base>`** runs the files that cover what changed, and a small core. When it
  cannot tell what covers a file, it runs everything and says why. It prints that it is quick and what it left out, and
  its result's `passed` is false: `quick_passed` is its own answer.
- **It stays fast (K7).** `tests/durations.json` has every test file's time (`--record` writes it). A file over 30 seconds
  fails the run unless `LONG` names it with its reason; a busy machine is allowed for. The result shows the total, the
  ten slowest files, and the change since the recorded times.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The open tasks a phase's punch list may hold | `board.punch_limit` | 10 |
| The points a phase check may use | `board.phase_check_points` | 10, or what a week can give where that is less |
| The hours a list may hold a phase without shrinking before the owner is told | `board.punch_stall_hours` | 24 |
| The replacements a must-finish order may have before its requirement is a question | `board.replacements_before_question` | 2 |
| Punch-list work stops at the pace line itself | `bin/closing.py` `over_line` | on, wherever a phase has lists |
| Where a phase check may try the running product | `board.phase_check_where` | none: the system-level tests |
| The `phase-checker`'s model | `agents.<stem>.subagent_models` | `inherit`; a security item, the strongest in use |
| Who may change the lists | `[board.may]` | the planner; the check, the inspector; a drop's agreement, the vault |
| The most reports ruled at once | `board.inspector_rulings` | none: as many as places hold a report, up to Claude Code's limit |
| The `order-inspector`'s model | `agents.<stem>.subagent_models` | `inherit`, the inspector's own |
| Its effort | `[effort.subagents.inspector]` `order-inspector` | the inspector's own |
| The most words in an answer | `board.answer_words` | 500 |
| The new faults that deny on a second look | `board.second_look_denies` | all four |
| How deep the inspector's subagents nest | `[subagents.inspector]` `depth` | 2 |
| Its helpers at once, for each report | `[subagents.inspector]` `concurrent` | 3 |
| Who may record a fault found later | `[board.may]` `fault` | the vault, the planner, the inspector, the trades |
| How long a test file may take | `run_tests.py` `LINE` | 30 s |
| The files allowed longer, each with its reason | `run_tests.py` `LONG` | 15 files |
| What every quick run holds | `run_tests.py` `CORE` | 4 files |
| What covers a folder besides the tests that name its files | `run_tests.py` `COVERS`, `RULES`, `WHOLE_FOR` | by folder |
| A file recorded at this or more runs a class a piece | `run_tests.py` `SPLIT_AT` | 15 s |
| The paths no agent reaches | `[reach] closed` | none, and every other factory on the machine |
| How long a restart waits for the turns under way | `repair.settle_minutes` | 30 |
| The number of workers | `run_tests.py --workers` | the machine's cores |
| How long after its writing a file of the board is read again regardless | `bin/board.py` `SETTLED_NS` | 2 s |
| How often the monitor's cost figures read the picked orders again when the board's log has not moved | `monitor/collector/order_costs.py` `AGAIN` | 2 s |
| What GitHub runs | `.github/workflows/ci.yml` | quick on Python 3.12 for a pull request, with the MCP server's tests on the real server; full on both Pythons on a push to `main` or by hand; history and secrets always |
| A tracker is tried again, and a lost post looked for | `bin/tracker.py` `RETRY`, `LOOK_AFTER` | 5 and 10 minutes |
| The tracker's answer is waited for | `tracker.timeout_seconds` | 90 |
| A notice waiting goes to the owner's mailbox | `tracker.mail_after_minutes` | 30 |
| The day's line of progress, and its hour | `desk.day_line` | `"18:00"`, the project's time; `""` for none but at a finish |
| The desk | `[agents.desk]` | none: the kit's own words go out |
| The desk's model and context | `agents.desk.model`, `.context` | `haiku`, 200,000 |
| A thing waits this long before the owner is told | `desk.settle_minutes` | 2 |
| A notice waits this long for the desk's words | `desk.wait_minutes` | 60 |
| A session of the desk runs at most | `desk.session_minutes` | 15 |
| Who may post a document for the vault without his word | `tracker.owners` | nobody |
| The tracker is looked at for documents | `bin/tracker.py` `LOOKS` | every 5 minutes |
| A close the tracker refuses is tried | `bin/desk.py` `CLOSES` | 5 times, then he is told, and on at every look |
| The owner's answers on the dashboard | `monitor.handled` (the mail replies' switch) | as it is set |
| The choices an asker may offer, and an answer's length | `bin/board.py` `CHOICES_MAX`, `CHOICE_CHARS`; `bin/rulings.py` `MAX_ANSWER` | 6 of 200 characters; 8,000 |

### Limits

- **Some usage may go unspent:** with little goal work ready, extra places stay shut.
- **The budget is a guess.** No one has measured such a check; the first one's cost is kept.
- **The budget is read between items,** so the items under way at the limit finish, and other work's usage in those hours
  counts against it too: the meter does not say whose points are whose.
- **A secret in a finding is refused by its shape** (a key, a token, a password beside its name, an address). One with no
  such shape is the `phase-checker`'s rule to keep.
- **A carried task takes its orders along** to its new goal, one under way included, and their figures with them.
- **A fault filed by the phase check or by a second look is a chore** of its repository: no section of the spec is behind it.
- **Merging a task with no requirement yet** makes one of what was found and where. Of the vault's own, each is given one first.
- **A task built and then sent on by a line** (its owner's run) stays, with its list, where it was built.
- **A task taken to another phase by hand** (a `carried forward::` line, the owner's `set goal=`) leaves the list it was on, and
  what it was to prove is uncovered again. The planner lists it where it goes.
- **A `met::` the inspector denies goes from its requirement,** in a phase with lists or without. One denied before this
  release stays until its replacement order. It goes too when `edit` changes the requirement's
  words (say `met` again if it is); of a task done with it the edit is refused, for a new task to say it.
- Weeks on Efficiency begin on Monday, and an order's tokens count in the week it ended.
- **An answer's file is in the system's temp folder,** so any agent allowed to write there could change one before it is
  filed. The kit checks its order, its commit and its form, not who wrote it.
- **Whether a fault is new, or in a part that changed, is checked by the path it names.** Where the kit cannot read the
  repository it takes the answer's word. A fault counts as named before by its requirement, its question and its file, so
  one in another place of the same file still denies; it is held back from `later` only at the same line. The paths an order touched are those of its commits since its pick; where they, or
  its repository, cannot be told and a `strict` is set, it counts as strict.
- **A ruling's tokens** are found by the run's description, so a run described another way is not counted.
- **The trial is open:** ten reports the first factory has ruled on, ruled on again by these pages. It waits for the
  owner's invented equivalents.
- A quick run finds a file's tests by name and by import, through the tests' own helpers too. A test that reaches the file
  only through another of the kit's modules is left out, and so is the one that installs the whole kit twice
  (`tests/test_two_factories.py`) for a file it does not name. For most files it is under a minute on 12 workers; for the ones nearly everything uses (`bin/board.py`,
  `bin/floor.py`, `bin/fleetwatch.py`) it is most of a full run.
- The five-minute target is not met on 12 workers. On the owner's server (12 cores, one run, `5b2e26c`, V22.2 taken in) a
  full run took 661 s, its work 3.2 times the recorded times, and one simulated day 658 s: a day's turns go one after
  another, so it alone sets the length. The 222 s first given here was worked out from a 4-core machine, and was wrong.

### Installing it

A fresh install, in new folders: `factory init`. There is no `upgrades/` file. In `factory.toml`, set `board.phase_check_where` if there is
a test copy of the product a phase's check may use. A factory with `[board.may]` rows of its own names every verb there: `list`,
`merge`, `drop`, `move` and `carry` for the planner, `check` and `stuck` for the inspector, `agree` for the vault, `fault` for each type
that may record one. A `depth` or `concurrent` of its own in `[subagents]` holds for the inspector too: with `depth = 1` its
`order-inspector` works without helpers.

**The owner's test server** calls `python3 run_tests.py --workers <n> --json <path>` in place of each suite alone; its settings are on
his machine. The result file's fields beside the counts: `quick`, `quick_passed`, `work`, `slowest`, `over_the_line`.

# The first generation

Each release is one factory upgrade. v1 to v8 happened in ELIOT before this repository existed; they come
from the `factory:` lines of ELIOT's Decision Log, which the monitor's Health screen also reads.

| Version | Date | Upgrade | Kind | State |
| --- | --- | --- | --- | --- |
| v21.11 | at the tag | The factory's letters: the planner's list no longer starves on a changing spec and holds the questions put to it, a widened requirement's new tests can be pending, and nine smaller faults | kit | proposed |
| v21.10 | at the tag | `factory down` ends a start still making its environment or waiting for its turn | kit | proposed |
| v21.9 | at the tag | The monitor keeps beating on a large board: the Efficiency screen's pass reads a letter's tasks from its name, looks at each letter once, and runs one at a time | monitor | proposed |
| v21.8 | at the tag | An agent's start is never cut off: the launch goes through a file, however long its first prompt; and a session counts as up only while claude itself runs in it | kit | proposed |
| v21.7 | at the tag | Where every place is, on one screen: which are open, who holds each and on which order, which are lent to the inspector and which could be filled now, with a day's or a fortnight's history from a record that is never trimmed | monitor | proposed |
| v21.6 | at the tag | A quick check of the usage before a hold lifts: one small call asks for the week's figure just before the clock would lift a hold, and the dashboard says when the week was read and by what | kit | proposed |
| v21.5 | at the tag | A trade fills the places it is given: told at its own prompt, its subagents running or not, of every order it has a place for; named no new order past its context's threshold; the places a trade could fill counted and red on Health; a changed factory.toml taken up without a restart | kit | proposed |
| v21.4 | at the tag | A factory that can be read from its files: one status file and one line each pass, who wrote what to the meter, times a person can read, what followed each poke, and no idle clear over an unread letter | kit | proposed |
| v21.3 | at the tag | The newest response wins: the usage meter takes the figure of the session that last got a response, so a mid-week reset is seen at once and an old figure drawn again changes nothing | kit | proposed |
| v21.2 | at the tag | Which order goes next: a score for every ready order, the highest picked first; a report keeps the place its order was picked on, lent to the inspector, who rules up to four at once; the measure says why an agent is idle | kit | proposed |
| v21.1 | at the tag | The monitor takes its sign-in from the owner's front door, by a secret only it and the monitor know and a listed user, and remembered devices survive a restart | monitor | proposed |
| v21 | at the tag | Several orders at once: extra places moved by how the week is landing, inspections first, one order to a repository each through its own subagents; the dashboard answers at once and shows the kit's whole history | kit | proposed |
| v20.6 | at the tag | Every hook runs under the factory's own Python and never fails in silence, so a trade on a 3.10 environment is told its next order and has its mail checked; a stopped collector says what it was stuck on | kit | proposed |
| v20.5 | at the tag | The millwright may repair the installed kit, one proposed fix at a time, inside a window the owner opens; every repair and every hand change is named, and an install replaces them clean | kit | proposed |
| v20.4 | at the tag | The kit finds the input box on the screen the factory makes, judges a line by the session's own sign where it cannot, and never stops in silence | kit | proposed |
| v20.3 | at the tag | A line the kit types goes in or is named: one sender that reads the box back; each board verb moves only its own move on the caller's own order; the caller is the session; the read hook refuses, never fails; an unpicked order can be withdrawn | kit | proposed |
| v20.2 | at the tag | The first day's faults: the collector cannot stop silently, an order's end always leads somewhere, a held task with no order is released, and the test command stops a hang, not a slow machine | kit | proposed |
| v20.1 | at the tag | The test command never reads as passed when nothing passed, and the watcher reads each order once a look | kit | proposed |
| v20 | at the tag | The release the first factory installs, carrying v19.0 to v19.7, with a way back | kit | proposed |
| v19.7 | at the tag | Each agent's rules rewritten from the owner's signed table: a rule the code refuses leaves the words, a rule keeps its reason, and a line that misdescribed the kit says what the kit does | kit | proposed |
| v19.6 | at the tag | The week is paced to its reset, subagents are limited and measured, effort is a setting, and Efficiency shows what each Opus seat costs | kit | proposed |
| v19.5 | at the tag | The dashboard's eight screens show the new board: work orders and what holds them, the unplanned board, phases, and what each order costs | monitor | proposed |
| v19.4 | at the tag | The inspector rules from what its subagents return, a merge is an order, and a trade keeps its repositories tidy | kit | proposed |
| v19.3 | at the tag | A planner plans the board from the spec and keeps the list of what it could not plan; change orders are deltas; the vault keeps only the spec | kit | proposed |
| v19.2 | at the tag | One loop for every agent that works orders: a job list, one order a session, each ending a form, a clean session after | kit | proposed |
| v19.1 | at the tag | The board is one record of phases, goals, tasks and work orders, changed only by board commands, with a ranked job list for every agent | kit | proposed |
| v19.0 | at the tag | Agents run their own commands in their own sessions: the orchestrator's work-order numbers, the millwright's read-back | kit | proposed |
| v19 | at the tag | The release the first factory installs, carrying v18.1 to v18.7 | kit | proposed |
| v18.7 | at the tag | The factory's MCP server: the mailroom renamed, run by the factory, with the dashboard's figures and a design session's tools | kit | proposed |
| v18.6 | at the tag | Ready to be read by strangers: an MIT licence, a README true of the kit, and the pages a public repository needs | docs | proposed |
| v18.5 | at the tag | A question no longer stops a task, quiet failures get loud, and carried work is the kit's | kit | proposed |
| v18.4 | at the tag | Fewer trips to the owner, and more done in each one | console | proposed |
| v18.3 | at the tag | The vault decides, and disposable workers do the reading, writing and filing | roles | proposed |
| v18.2 | at the tag | The kit holds the stages and the board's task states, and the orchestrator runs per task | kit | proposed |
| v18.1 | at the tag | An install the millwright can finish, and the owner never fixes by hand | kit | proposed |
| v18 | at the tag | The release the first factory installs, carrying v17.1 to v17.11 | kit | proposed |
| v17.11 | at the tag | The dashboard reads top to bottom again | monitor | proposed |
| v17.10 | at the tag | Run requests that must run in order say so, and the owner runs the sequence in one go | console | proposed |
| v17.9 | at the tag | The dashboard counts compactions and idle wake-ups, and a run request can replace a waiting one | monitor | proposed |
| v17.8 | at the tag | The long-lived agents carry less context, and the meter counts them | settings | proposed |
| v17.7 | at the tag | A table on a spec page reaches a repository as a generated file | spec | proposed |
| v17.6 | at the tag | Named subagents on the right models, the first two skills, and four open faults | roles | proposed |
| v17.5 | at the tag | The orchestrator writes no other agent's settings, page or rules, and the waiting panel becomes a mail graph | roles | proposed |
| v17.4 | at the tag | The millwright's rules are the kit's to write, it wakes for its mail, and issues has a middle state | roles | proposed |
| v17.3 | at the tag | A watcher that doesn't flood, owed counts that are true, issues that close, old names that deliver, and the inspector's verdict line | mail | proposed |
| v17.2 | at the tag | The Efficiency screen by activity, a table per release, and a Design screen | monitor | proposed |
| v17.1 | at the tag | Count the design gaps a build finds, hunt them before the phase opens, keep inboxes filed, and reply from the dashboard | mail | proposed |
| v17 | at the tag | The release the first factory installs, carrying v16.1 to v16.8 | kit | proposed |
| v16.8 | at the tag | Work never sits unread | mail | proposed |
| v16.7 | at the tag | Smaller windows for the trades, a ledger that counts every call, and a fresh session per task | settings | proposed |
| v16.6 | at the tag | Progress words that agree, and lanes that say what each agent is on | monitor | proposed |
| v16.5 | at the tag | Every run request has a number | console | proposed |
| v16.4 | at the tag | The monitor on your phone, at a fixed private address, remembered per device | monitor | proposed |
| v16.3 | at the tag | The run console you can look at, and invalid requests that deny themselves | console | proposed |
| v16.2 | at the tag | The vault check catches the readiness review's mechanical items before the review | check | proposed |
| v16.1 | at the tag | The waiting graph you can read, and token bars that show how much | monitor | proposed |
| v16 | at the tag | The whole version: v15.1 to v15.4, and an installer that hands over to the release it installs | kit | proposed |
| v15.4 | at the tag | Who writes to whom, by version; and the agents' context window applies | settings | proposed |
| v15.3 | at the tag | The dashboard shows the release installed, from the install itself | monitor | proposed |
| v15.2 | at the tag | A vault you can browse, and the first v15 night's faults | vault | proposed |
| v15.1 | at the tag | The Efficiency source survives a real board | monitor | proposed |
| v15 | at the tag | Token efficiency | monitor | proposed |
| v14.2 | at the tag | Point releases, and two monitor fixes | monitor | proposed |
| v14 | at the tag | The owner designs, the factory builds | mail | proposed |
| v13 | at the tag | The run console you drive with the arrow keys | console | proposed |
| v12 | at the tag | The vault check: `factory check vault` proves a vault chore | check | proposed |
| v11 | at the tag | The monitor for draft 3: the board, the roadmap, the run queue | monitor | proposed |
| v10 | at the tag | Draft 3: the spec and the board, tests before code, the read hook, run requests, the merge trigger | roles | proposed |
| v9 | at the tag | The kit: one repository for every factory, seeded from ELIOT | kit | proposed |
| v8 | 2026-10-23 | Four `fleet-*` commands replace pasted install blocks; nothing runs unless the owner types it | installs | proposed |
| v7 | 2026-10-12 | Work orders only from the orchestrator; the vault sends tasks | mail | in force |
| v6 | 2026-10-10 | The fleet move: one name stem per agent, envs, folders | baseline | in force |
| v5 | 2026-10-07 | Work-order numbers in filenames; supersede instead of resend | mail | in force |
| v4 | 2026-10-06 | No reversible questions to the owner; the done-or-blocked digest | mail | in force |
| v3 | 2026-10-05 | Usage gate at 87% of the weekly limit | usage | in force |
| v2 | 2026-09-29 | Write fence installed | safety | in force |
| v1 | 2026-09-28 | The rebuild: review after merge, page caps, mail only when blocked or done | mail | in force |

## v21.11

**v21.11: the faults the first factory's agents reported on v21, each a small one.** From the letters waiting in its
mailboxes on 2026-12-26. One charter, two skills and the test-runner's page change, so there is an `upgrades/v21.11.toml`
and a window for the millwright.

### The planner's list (K2, K3)

- **What stops work comes first.** Every spec job came before every other, so while the spec kept changing no stuck order
  got its replacement and no task its orders. Now questions and stuck orders come first. After a spec job, the phase and
  orders jobs come before the next one. A task whose requirements a waiting spec job changes is not started before that
  job is done, its stuck order neither; a commit by hand counts as changing every requirement of the pages it touched.
- **A task carried to another goal is that goal's** (`carried forward::`) once its own is accomplished. Its orders were
  asked for by the goal it came from, so once that goal's phase had closed nobody was asked to write them. Its check
  order, when all of it is met already, and a carried chore of the vault's go by the receiving goal too. That goal is ready for review only once the tasks
  carried to it are done as well. They are no plan for it, though: a goal still opens only once it has a task of its own.
  The monitor's Board and Work screens show the task in the same goal.
- **A question put to the planner is a job, and the planner may answer it** (`factory board answer`). It could do neither,
  so the order the question held never moved, unless the owner answered.

### The board's commands (K4, K5, K7, K8)

- **`--help` and `-h` print the usage and do nothing,** for any agent and any of the commands. `factory board rule <order>
  confirm --help` filed the ruling. A word that reads as an option the command does not take is refused, not taken as
  text, and nothing is written.
- **A task moved to another goal takes its record's old file with it in the same commit.** The removal was left in the
  vault's tree. The kit's pass commits the removals older releases left, and touches no other missing file.
- **A run request can be refiled while its order is held on it** (`--refiles`). The order's own hold refused it. A
  request already replaced is not replaced twice.
- **A denial may name a requirement added while the order ran,** when the report or the frozen tests name a test for it.

### Tests, checks and screens

- **The pending list takes the names of tests after an ID** (`clock-t2-r1 tests/test_clock.py::test_new`). Where a
  requirement was built once and is widened, only its new tests are pending. With the ID alone its accepted tests failed as
  passing; without it the new ones failed; so the tests commit was never green. A name with no test tagged with the ID is
  an error. A line with an ID alone means what it did. The inspector is told that such an ID's other tests can still break.
- `factory check vault` takes the callout `factory spec apply` writes, `> [!pending] change order <name>`.
- The mail check no longer reads a run request as a letter with a bad header. Every trade was sent to its inbox for one.
- The Roadmap puts a finished phase with no day of closing by the day its last goal was accomplished, so the kit's upgrades
  no longer all come after such phases.

### An agent's first prompt (K1)

- **`CLAUDE_ARGS` left in a shell is given to no agent.** The tmux server kept the one its first start was given, so every
  later `factory up` typed in one of its windows began its agents on that old prompt. A value the shell already had is
  warned about and dropped; one typed on the command's own line is used; the kit's own starts say `--job`. The same goes
  for `FACTORY_START_MODEL`, and neither reaches the tmux server any more.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| Questions and stuck orders come first, then spec jobs in turn with the rest | `bin/floor.py` `planner_jobs`, `in_turn` | on |
| The planner may `answer` a question put to it | `factory.toml` `[board.may]` | the kit's list |
| A left-over `CLAUDE_ARGS` is dropped with a warning, not refused; one the session's own shell was started with counts as left over, one typed in it, before `factory up` or a wrapper such as `timeout`, does not | `bin/factory-up` `drop_inherited` | on |

### Not in this release

Reported in the same letters, each a new command or a choice of how agents work: retiring a requirement the spec dropped, a
planner job for board work no requirement moved, a done report naming a test that does not exist, a `met` requirement
beside orders, a must-finish order behind higher scores, and an owner's chore no list shows.

### Upgrading

`factory verify`; `factory apply kit forget` when a way back from the last install is kept; `factory apply kit v21.11`; the
millwright makes the four changes in `upgrades/v21.11.toml`; `factory verify`. Then `factory monitor restart`, and `factory
down` and `factory up`: a tmux server started before this release still holds the old `CLAUDE_ARGS`, which the new
`factory up` drops, and the watcher takes its new code there. A factory with its own `[board.may]` adds `answer` to its
planner's list. Pending lists need no change.

## v21.10

**v21.10: `factory down` ends a start that has no session yet.** What v21.9's reviews found and that release left out
(OPEN.md Q41); older than both. No agent's file changes, so no `upgrades/` file and no window for the millwright.

- `factory down <agent>` while its start was making its environment (minutes, the first time), waited for another start of it,
  or had not come to its turn in a longer `factory up`, said "already down", and the agent came up after it. The start ends
  now, with "factory down closed it meanwhile".
- A bare `factory down` during a bare `factory up` ends the agents still to come, the usage check, the watcher and the MCP
  server too. The monitor is started all the same: a down leaves it running, as before.
- Only the owner's down does so. The watcher's restart, the floor pass's stop and the kit's repair close the session they mean,
  as before, and end no start that waits. The owner's `factory up` or `factory restart` after a down undoes it; a start of
  the kit's own does not undo it for a start already going on.

### Upgrading

`factory verify`; `factory apply kit forget` when a way back from the last install is kept; `factory apply kit v21.10`;
`factory verify`. No `factory down` and `factory up` is needed: the next one is the new one. The watcher takes the new code at
`factory down` and `factory up`; until then a stop of its own during a start is read as the owner's. After a way back to
v21.9, `factory down` and `factory up` are needed: v21.10's watcher stops the planner with a word v21.9 does not know.

## v21.9

**v21.9: the monitor's collector no longer stops on a large board.** From three letters of 2026-12-23 and 2026-12-25: the
collector stood stopped about 70% of a day, and no idle agent is told its next order while it does. No agent's file
changes, so no `upgrades/` file and no window for the millwright. It carries v21.8, whose own steps are below.

### The Efficiency pass (K1)

- **What was wrong.** `read_letters` (`monitor/collector/efficiency_records.py`) built a search pattern for every task on
  the board, for every letter. Python keeps 512 compiled patterns. With more tasks than that each was compiled again for
  every letter: some 20 minutes a pass at 607 tasks and 20,000 letters, started again as soon as it ended.
- **Now** a letter's tasks are read from the parts of its name, with no pattern. The same tasks are found, in the order the
  patterns gave (longest first).
- **A second slow spot in the same pass.** For each work package, and for each task whose component is no crew
  repository's, all the letters were gone through again. Each letter is now looked at a fixed number of times. On an
  invented factory of 650 tasks and 20,000 letters, 8,600 of them work packages or inspections, the pass took 61 seconds
  with the first repair alone and 8 with both, and returned the same records.
- **One pass at a time.** The board's loop and every Roadmap and Efficiency request asked for a pass once the records were a
  minute old, and each began a whole one of its own beside those under way. Now one that finds a pass under way goes on with
  the records there are; only while there are none yet does it wait for the first.
  Health keeps a failed pass until one has worked, and names one still under way after ten minutes. Records no longer read,
  and more than three minutes old, make no new figures: Efficiency shows its last document with its age, the Roadmap no
  estimates.
- **A pass that never ends** (a disk that does not answer; git is given a minute a call) keeps the records as they are until
  it ends or the monitor is restarted (`factory monitor restart`): a second one beside it would wait on the same disk.

### Fixed on the way

- `factory up` right after the last tmux session was closed (`factory down`, or an agent's bare shell) could be told by tmux
  that its server had exited, and that agent was not started. Its session is asked for again,
  three times in all, half a second apart (`bin/factory-up` `made`).
- `factory down <agent>` between those tries ends the start. One that comes earlier, while the agent's environment is made,
  still says "already down", and the agent comes up after it, as before (OPEN.md Q41).
- A start and a `factory down <agent>` type and close in that agent's session alone. With the session gone meanwhile, tmux took one whose
  name begins with it (`store`, `store-api`).

### Not changed

- The pass still runs on the board's loop, after the board, the work and the places, and before the lanes' lines.
- Every pass still opens each letter's header lines again; and an event is still written to the history while the fleet's
  lock is held, so a history that answers slowly holds the lanes up.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| A request that finds a pass under way is served from the records before it | `monitor/collector/efficiency_source.py` `poll` | on |
| When a pass still under way is said to be stuck, and a request stops waiting for the first | `monitor/collector/efficiency_source.py` `STUCK_SECONDS` | 10 minutes |
| How old the records are before Efficiency says so, and before a failed read or a stuck pass stops new figures | `monitor/collector/efficiency_source.py` `OLD_SECONDS` | 3 minutes |

### Upgrading

From v21.7 or v21.8: `factory verify`, and once it passes `factory apply kit forget` when a way back from the last install is
kept (the kit takes no other release while one is); `factory apply kit v21.9`; `factory verify`; then `factory down`,
`factory up`, and `factory monitor restart`. A factory already on v21.8 needs no `factory down` and `factory up`: what
changed since is the monitor's code and how `factory up` starts a session.

## v21.8

**v21.8: a long launch is never cut off, and up means claude is running.** From the owner's report of 2026-12-24. No
agent's file changes, so no `upgrades/` file and no window for the millwright.

### The launch goes through a file (K1)

- **What was wrong.** `factory up` typed an agent's whole start, its first prompt included, into the session's shell as
  one line. A terminal hands its program at most 4,095 characters of a line. A long spec job's start lost its end, and
  its closing quote with it, so bash waited for the rest and claude never started.
- **Now** the start is written to `<tools_dir>/launch/<agent>.sh` and the shell is given that file's name. The file is
  closed to other users (0600; an agent runs as the owner's, so it can read one), holds that start's prompt, and is replaced at the agent's next start. The shell still
  outlives claude, so an exit can still be read in the session. One that cannot be written starts nothing, and says so.
- What limits a prompt now is Linux's own bound on one argument, 128 KB.

### Up means claude is running (K2)

- **What was wrong.** A session tmux lists was taken as up, with only bash in it. The planner whose start was cut off
  was waited for, never started again; letters and orders were typed at a shell.
- **Now** the processes under the session's panes are read (`bin/agentup.py`), and an agent is up only while a Claude
  Code process is among them: for the watcher's passes, the job loop, the planner's, pokes, repairs, installs, `factory
  verify`'s boxes, `factory status` and Health. A session whose processes cannot be read counts as up, as before.
- **`factory up` waits until claude is seen** in each session it starts. A launch that ends without it is said to have
  failed (exit 1), as is one whose claude ends within three seconds (a bad login, a bad flag), which names it on Health when the kit was starting it for a job, and the session is left to be read.
  One still going on after two minutes is closed (left open when somebody is attached to it), so claude never comes up later with a job the kit counts as not given.
- **A session left with only its shell is started again** by `factory up`, which said "already up". The old one is
  closed first. One with anything else in it (an editor, a build, a stopped or background job) is left alone and named, and so,
  for a start with a job, is a bare shell somebody is attached to;
  a start with a job exits 4 then, and is tried again without counting toward the planner's hold. What the shell's own
  startup file leaves running (a prompt's helper) is noted as claude comes up, and is not taken for somebody's.
- **One start of an agent at a time.** The watcher's and the owner's wait for each other (a lock beside the launch file).
  A start with a job that finds the agent up already says its job was not given and exits 3. An install's or a repair's
  job goes by letter then, and when the start failed too; the planner's stays on its list.
- **The fleet's alarm counts them.** Two or more sessions left with no claude for `watch.answer_minutes` are agents not
  answering, and the letter names them so, also while the monitor is silent. One alone is named on Health. `factory verify` still fails when no session's input box can be read, those
  with only a shell among them.
- `factory status` says `shell(!)` for any session with no claude in it, whatever else runs there, and for one whose
  claude is stopped (Ctrl-Z). A stopped one still counts as up: nothing takes its session, and nothing is typed there.
- Still by the session's name alone: whether a name is free (`factory agent new`), whether an agent may be retired, and
  the two that need the factory down (the board's conversion, the way back). A shell left open there still counts.

### Fixed on the way

- A context restart whose start failed was recorded as `restarted`. It is recorded as not started again, and on Health.
- The job loop took an order as told whether or not the idle agent's session started with it, and the planner's pass its
  job. Each counts only when it did, and one whose start failed is tried again after 15 minutes; meanwhile a trade keeps
  no extra place from another. A planner that does not start is on Health, and after `floor.planner_restarts` more tries
  the owner has one letter and it is tried every `floor.grounding_hours`, for each job on its list in turn; no job is
  held for it. The planner's job is on record before its start, so
  a watcher ended while it waits for claude leaves no planner at work on a job the kit does not know. A program of the
  owner's in the planner's session, once claude has ended there, is neither typed to nor closed.
- A planner's job registered idle, whose session had ended before the watcher looked, was taken as gone down, parked and
  done again. The registered idle counts, whatever became of the session.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| When the job loop, or the planner's pass, tries an agent's failed start again | `bin/floor.py` `START_AGAIN_MINUTES` | 15 minutes |
| ... and the planner's, once `floor.planner_restarts` more have failed | `[floor] grounding_hours` | 2 hours |
| How long one reading of who runs claude stands | `bin/agentup.py` `KEPT` | 1 s |
| How long a start is waited for before it is said to have failed | `launcher.start_seen_seconds` | 120 s |
| How long a start keeps the watcher from reading as late | `bin/fleetwatch.py` `BEATING_SECONDS` | 15 minutes |
| How long its shell stands at rest before a launch counts as cut short by hand | `bin/factory-up` `RESTS` | 5 s |
| How long claude must stay for its start to count | `bin/factory-up` `STAYS` | 3 s |
| Where the launch files go | `bin/factory_up_settings.py` `LAUNCH_DIR` | `<tools_dir>/launch` |
| A session left with an idle shell is closed and started again by `factory up` | `bin/factory-up` `taken` | on |

### Upgrading

`factory apply kit v21.8`; `factory verify`; then `factory down`, `factory up`, and `factory monitor restart`: a watcher
or a monitor left running goes on with the code it started with, and takes a bare shell as up. No agent's file changes, so
there is no `upgrades/v21.8.toml`.

**After it.** An agent whose session holds only a shell shows `shell(!)` in `factory status`; `factory up <agent>` starts
it. `factory up` takes a few seconds longer for each agent, as it waits to see claude.

## v21.7

**v21.7: where every place is, on one screen.** From the owner's brief of 2026-12-22 ("a Places screen, and the record
behind it"). The places were one line above the lanes and a count on Health; which order sat on which place, what the
inspector held, and what stood empty with work ready had to be worked out from four files.

### The screen (K1)

A tab, **Places**, after Lanes. It only reads.

- **Five counts.** Places open; working; lent to the inspector; could be filled now; free with no work. The last four add
  up to the first.
- **Where every place is.** The extra places as one pool, with the reason for their number in words and what the next
  step waits for; each trade's own place; each trade that holds a place or has an order to pick, an order a row, with its
  repository, its state and since when; and the inspector, a slot for each report it may rule, then the queue. A lent
  place's row and its slot carry the same number. An order's name opens it on the Board. Trades with nothing fold into
  one row.
- **The last 24 hours, or 14 days.** A column an hour (or a day), the holds, ceiling changes, steps and installs of the
  time in order, and five totals: place-hours open, working, lent, lost with work ready, and the middle time from an
  order's tell to its pick.
- **Red only after 10 minutes.** A place that could be filled says so in words at once, and takes the red stripe once it
  has stood that long for the same order.
- **Lanes keeps its places line.** It opens this screen now.
- With no ceiling set, the screen shows the own places and says extra places are off.

### The record (K2)

Written by the watcher, under `<tools_dir>/floor/`. Nothing in it is trimmed, no agent reads it, and nobody is woken
for it.

- **`capacity.jsonl`**: each line also says the places open and by state, each trade's share, the reports being ruled,
  the ceiling, the target, and the week's figure and landing they came from.
- **`place-events.jsonl`**, new: a line each time an order is told to a trade, taken back from it unpicked, picked,
  reported, begun by the inspector, ruled, or gives its place back, with the order, the trade, the repository, and own or
  extra. With no tell to go by, a busy inspector with nothing else in hand is taken to have begun the report that has
  waited longest.
- **`places.jsonl`**: a step's line also names the target.
- **`place-log.json`**, new: what the watcher saw last, so it can tell what changed.
- **For a design session**: the day's export writes `place-events-<day>.csv` and `place-hours-<day>.csv`, the capacity
  file has twelve more columns, and `GET /api/places-record?from=&to=` serves both.

While the factory is halted, or the usage gate is shut, the watcher moves no place and records none: the screen says
which it is, and a halted hour is hatched as on every other screen. The record says when its turns stopped, and the
places are measured up to then. An hour nobody recorded reads "not measured", never zero. What the watcher sees, it sees at its own turn, so a time is
right to about two minutes. A tell given by a session's start, not by the watcher, is not in the record, and that pick
has no time from its tell.

### Fixed on the way

- A reader of the last days' capacity lines read the whole record, which is never trimmed. It reads from the record's end.
- A day's capacity file was last written before its midnight, so the watcher's last turn of the day was not in it. It and
  the two new files are written once more when the watcher has turned in the next day.
- The export's days were 24 hours long on a clock change's day too, so an hour was lost in autumn and counted twice in
  spring. A day ends at its next midnight.
- Efficiency's idle hours counted capacity lines, and a line now comes at every change. They weigh each line by the time
  it stood, and stop at a halt or a shut gate, so past figures there shift a little.
- The monitor went by the settings and the trades of its own start. For the places it goes by the watcher's (`board` and
  `agents` in `places.json`), so a changed `factory.toml` shows without a restart of the monitor.
- An order told to a trade after its clear was put down to the old session while the dashboard still showed that one. It
  is the next session's now, unless the old one makes a call after the clear.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| How long a place stands fillable before it is striped red | `bin/placelog.py` `STRIPE_MINUTES` | 10 min |
| The history's two ranges | `bin/placelog.py` `RANGES` | 24 hours, 14 days |
| How long one capacity line speaks for the time after it | `bin/placelog.py` `LINE_HOLDS` | 20 min |
| The most days whose floor files are written again at the watcher's first turn after a stop | `monitor/collector/efficiency_source.py` `LATE_DAYS` | 31 |
| How many waiting orders a trade shows | `bin/placelog.py` `WAITS_SHOWN` | 6 |
| The tab's place in the bar | `monitor/static/logic.js` `BAR` | second, after Lanes |
| How often the open screen reads again | `monitor/static/places.js` `RELOAD_MS` | 15 s |

### Upgrading

`factory apply kit v21.7`; `factory verify`; then `factory down`, `factory up`, and `factory monitor restart`: the
watcher writes the record, and one left running goes on with the code it started with. No agent's file changes, so there
is no `upgrades/v21.7.toml`.

**A running factory.** The record starts at the new watcher's first turn, and the screen says since when.
An order already in work reads "not measured" until its next event. The owner's mailbox gets nothing new.

## v21.6

**v21.6: a quick check of the usage before a hold lifts.** From the owner's brief of 2026-12-22 ("a quick check of the
usage before a hold lifts"). While a hold is on, no agent asks Claude for anything, so the week's stored figure grows
old, and the clock alone lifted the hold on it. Now one small call asks for the figure just before such a lift, and
the lift is decided on the answer.

### The check (K1)

- **When.** The watcher checks once when a hold would lift on the clock alone and the stored response is older than
  `gate.check_minutes`: the pace's own lift, and the week's reset where the pace or the threshold held. Never on a
  timer, never while the factory is halted, never twice within `gate.check_minutes` (a reset
  that comes sooner after a check waits for its own, 10 minutes at most). While it
  waits for the answer, the watcher does nothing else. `factory usage check` asks for one now.
- **What it decides.** Still over the line: the hold stays, with its new resume time, and nobody is told. Under it:
  work resumes as it does today. No answer within `gate.check_wait_seconds`: work resumes on the stored reading, as in
  v21.5, and Health shows it. A check that fails never keeps the factory held. No agent's pick goes through while a
  lift waits for its check.
- **What asks.** A session of its own, `<launcher.session_prefix>usage-check`, that `factory up` starts, `factory down`
  stops and `factory status` lists. It is no agent: no charter, no mail, no board, no connectors, no tools, no place, and
  its response is no agent's work. It runs in a folder of its own beside the meter, on the cheapest model, reads none of
  the user's or project's settings, and is cleared after each check, so each one costs the same.
- **What it costs.** One line of a prompt, one word back. The whole request the CLI made was about 2.4 KB against a
  stand-in API (CLI 2.1.356, 2026-12-22). `factory usage check` prints the tokens the plan really counted.
- **How the figure comes back.** By the status line, as every agent's does: the kit reads no credential and calls no
  endpoint. The check counts as answered once the meter holds a response later than the check was sent.
- **The meter keeps the week's last reading past its reset** until the next week's comes, so a hold that ended there is
  known to have. It decides nothing by then. An idle session's redraw used to drop it.

### Shown (K2)

- **When the week was read, and by what:** the dashboard's header, Health's pace line and `factory status` say `read
  14:02 (3 min ago) by a check`, or `by an agent's turn`. A reading that names no source is an agent's turn.
- **A check that got no answer** is a red item on Health with its time and why, cleared by the next one answered.
- **The checks' tokens** are in the usage ledger under their own name, `usage-check`: Efficiency and the day's export.
- **v21.4's files know of it:** an unanswered check makes the one-line status say `RED`; a week past its reset reads
  `meter ?%` there; the check's session is not named among the meter's stale writers.
- **The last 500 checks** are kept in `<tools_dir>/usage/check/checks.jsonl`: when, why, what it read, held or not.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| Whether a lift is checked at all | `gate.usage_check` | true |
| How long a check waits for its answer | `gate.check_wait_seconds` | 90 s |
| The least time between two checks, and how old the stored response must be | `gate.check_minutes` | 10 |
| The model asked | `gate.check_model` | `haiku` |
| How old the watcher's last pass may be for a hold to wait for its check | `bin/usagecheck.py` `WATCHER_SECONDS` | 600 s |
| How long a reset waits after an earlier check for its own | `bin/usagecheck.py` `RESET_WAIT` | 600 s |
| How long past its wait a check that never ends still holds a lift | `bin/usagecheck.py` `HANGING` | 60 s |
| How many checks are kept on record | `bin/usagecheck.py` `RECORDS` | 500 |

### Upgrading

`factory apply kit v21.6`; `factory verify`; then `factory down`, `factory up`, `factory monitor restart`, and `factory
usage check` once: it should print the week's figure, read just now by a check. No agent's file changes, so there is no
`upgrades/v21.6.toml`.

**If it prints that no reading came,** the CLI may be asking whether to trust the check's folder, once, as it does for
any new folder outside a trusted one. The kit never answers that for you: `tmux attach -t
<launcher.session_prefix>usage-check`, answer, detach, and run `factory usage check` again.

**A running factory.** A hold in force at the install is checked when it would lift. Until `factory up` has started the
session once, holds lift as before. The owner's mailbox gets nothing new.

## v21.5

**v21.5: a trade fills the places it is given.** From the owner's brief of 2026-12-22 ("a trade fills the places it is
given"), built on v21's places and v21.2's score. When a trade is told, and of what, changes; the rules of a pick do
not, but for a trade past its context's threshold, which takes no new order and has no place kept for it (K2, below). **No charter changes**, so there is no `upgrades/` file; `method/the-loop.md` changes with the kit.

The day's case: eight extra places given and one used for over half an hour, with four orders a trade could have picked
in four free repositories. It was told late, because its background subagents were running, and of one order.

### What a trade is told, and when (K1)

- **As soon as its own turn is over.** A trade works each order through background subagents, and the monitor draws a
  session with live subagents as working, so the tell waited for the last of them. The monitor now also keeps the
  session's own state (`own_state` on the agent and in `lanes_now`), and this one tell goes by it. Every other line, and
  every clear, still waits for the subagents. (A background subagent's result "reach[es] Claude as a completion
  notification in a later turn": code.claude.com/docs/en/sub-agents, read 2026-12-22; also seen on the real CLI.)
- **Every order it has a place for, in the order to pick them,** each with its score in words: one to a repository, a
  denial back on its list first and alone, no more than the free places (`places.fill`: the pick's own rules, walked
  forward). A place offered to one trade is not offered to the next in the same pass.
- **A trade with nothing in work is told the same way**: when idle, at the start of a cleared session, and at its prompt
  after a turn that ended with nothing picked.
- **Only what its pick would allow at that moment,** whichever trade picks first of those told in one pass. An offer is no
  reservation: orders of a higher score that open for another trade before it has picked are offered the places, as v21.2's
  order has it. Whichever trade is slower then has a pick refused, saying why, and is told of the next place it has.
  The same can happen beside a trade whose last line did not go in, or that was told and picked none: it is served after
  the others, but the first order of one with nothing in work needs no extra place and is always named to it. Waiting
  could leave it idle for a quarter of an hour; a refused pick costs a short turn.
- **Once for a set.** A new line goes only when the orders it names change; a new session, a hold that lifted, a halt or
  a shut gate that ended, or a set that was gone and is back is told afresh. A line that did not go in is owed. So is one
  the loop did not see go in, and there the same set may be said twice: its Enter pressed and the box out of sight just
  after, or left in the box and sent by another command's line (`factory poke`, a letter's notice). Said twice costs a
  trade one short turn; taken for told, it could cost it the orders.
- A trade told of orders that picks none in 15 minutes is a red item on Health while that holds. A changed set does not
  start that clock again.
- **The hook at a turn's end agrees.** It asks once a session for an ending of the first picked order; a trade in a
  factory with extra places is now told to file nothing while its subagents run it in the background.
- **A subagent's permission prompt does not hold the tell back.** Lanes draw the session as waiting, as before; the
  monitor's mod now also says what the session's own loop is. Nothing is typed while a prompt is on the screen, and
  a line's Enter waits until the box is seen again: one asked between the two is not answered by it. What is left
  is the moment between that last look and the key, a few milliseconds, which no reading of a screen closes.
- **An order picked and ended between two passes ends its session,** as one the kit saw in work does.

### A fresh session for rolling work (K2)

A trade past its context's threshold with orders in work is named no new order. Those it holds reach their verdicts, it
is cleared, and its new session is told. v21 cleared it there with orders in work, and a trade always holding an order
with subagents running was never cleared; `board.finish_before_clear = false` gives that rule back. A pick of its own is
refused meanwhile, saying why, or a trade that picks after each report would never get there; a new session (a clear, a
restart) picks at once. The inspector's rule is unchanged.

**No free place is kept for a trade that is named no order.** v21 keeps the last free places for the highest orders
across the factory. One kept for a trade past its threshold, or one whose session is down, would stand empty until that
trade is cleared or started, so the next trade may take it. The same for one reworking a denial, which picks nothing
new until it reports again; one whose denial is back on its list keeps one place, for that. Two orders of one trade in one repository now keep one place
between them, not two: they can never be in work together.

### The places a trade could fill (K3)

Each capacity line counts them (`fillable`: free places matched to pickable orders, one to a repository, a trade's own
first place included) and how long that has stood (`fillable_minutes`: the longest any one order in it has been
waiting for its trade, or a trade has been offered some and picked none, so places that open and fill each pass read
none). `factory status` and Lanes say it
("3 places a trade could fill, 40 minutes"), the day's export has both columns, and at 30 minutes it is a red item on
Health until it is none. A hold has none; a trade past its threshold is not counted; time with no watcher turn (a halt, a
shut gate) is not counted, and a watcher that stopped, or whose step failed, leaves no count and no red item.

### A changed setting takes effect (K4)

- **The watcher takes up a changed `factory.toml` on its next pass.** One it cannot read, or with a value of the wrong
  kind, leaves the settings it had and is a red item on Health naming the fault. Lanes go by the ceiling the watcher goes
  by. The monitor's own settings are still read at its start. A file that changes what the running sessions and
  the monitor were started with (`project.root`, a folder in `[layout]`, the `dir` or `type`
  of an agent whose session is up, or that agent gone, `launcher.session_prefix`, `monitor.history_db`,
  `monitor.tmux_session`) is not taken up either, until what it changes was started after the change was seen: for an
  agent's own the item says `factory restart <agent>`; for the rest, to put it back, `factory down` (and, for the
  monitor's, to end its session, which `factory down` leaves), change it, `factory up`. An agent restarted on a changed
  value that is then put back runs on the changed one, unsaid, until it is restarted again. An agent added,
  or retired with its session down, is taken up; the monitor's lanes, which every tell and clear go by, know an added one
  once `factory monitor restart` has run, as before. A watcher started anew reads the file as it stands, as it always has:
  put a file at fault right before restarting it.
- **`factory status` lists the agents whose settings are behind `factory.toml`**, with the commands that bring them up to
  date (a raised ceiling sizes a trade's subagent limit). The raised ceiling itself is in force one pass later with no
  restart, as the brief asks, so until a trade is restarted it may be told of more orders than its session runs
  subagents for at once: the rest wait their turn in that session. `factory apply settings`, then `factory restart
  <trade>`, sizes it to the new ceiling.
- **The places line says what the next place waits for**: "2 more to come, the first in 12 min", or "one a pass".

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| Places a trade could fill, unfilled this long, are red on Health | `board.unfilled_minutes` | 30 |
| A trade told of orders that picks none in this long is red on Health | `board.told_pick_minutes` | 15 |
| Past its threshold a trade finishes its orders before it is cleared | `board.finish_before_clear` | true (false: v21's) |
| The longest stretch between two watcher turns that still counts | `bin/places.py`, `GAP` | 600 s |

### Upgrading

`factory apply kit v21.5`; `factory verify`; `factory down`, `factory up`; then `factory monitor restart`, which the new
tell rests on: until the monitor says a session's own state, a trade is told as in v21.2, once its subagents are done.
Nothing must happen before the agents start.

**A running factory.** Work already open is finished as it was started. The first new tell comes on the first pass after
the install. The owner's mailbox gets nothing new.

## v21.4

**v21.4: a factory that can be read from its files.** The rest of the owner's brief of 2026-12-22 (K2 to K7), on v21.3.
On that day a session outside the factory could not tell which agent was writing the meter or why a low reading lost,
built the picture from five files, converting times by hand, and saw two pokes each wake an agent that was cleared
minutes later with its letter unread.

### What changed

- **One status file each pass (K3),** `<tools_dir>/watch/status.json`: the pace, the places, each agent (working, idle,
  waiting on a verdict, cleared, down, or unknown with no lane to read it from; its orders, its own usage figure, its context, its last turn, its last clear
  and why, whether its Claude Code is older than the one installed), the counts, and every red item on Health with when
  it began. Written whole, about once a minute, halted, shut or not.
- **One line of the same,** `<tools_dir>/watch/status.txt`: `OK 11:49 | pace go 76/78 | working 2 | ready 5 | waiting 0 |
  meter 76% (4 stale) | flags 0`. Its first word is `RED` when anything on Health is red, `UNREAD` when a part could not
  be read (the monitor stopped, tmux not answering, a damaged record, or one of the watcher's own passes failing),
  `HALTED`, `SHUT` (the usage gate), else `OK`. Its time stands still when the watcher has stopped.
- **The meter says who wrote what (K2),** `<tools_dir>/usage/meter-writes.jsonl`: a line when a status line brings a
  figure new to its session, or changes the stored one, and when one is refused: the agent, the figure and reset time it
  brought, what was stored and whose, whether it was taken and why not. The same refusal is written once, so a redraw
  adds nothing. Kept 14 days. `meter.json` names its stale writers (`stale`): the agents whose last response is older
  than the reading it holds.
- **Times a person can read (K4).** Each record's line carries `at`, the same moment as its epoch `t` in the factory's
  time zone: the capacity record, the clears, the board's log, the pace and its holds, the places, the watcher's log, the
  fresh starts, the floor's log; in the meter it stands beside `observed_at`, in `readings.json` beside `read_at`
  (with `responded` beside `responded_at`). Old lines stay as they are, and nothing decides by it.
- **The watcher's lines in a file (K5),** `<tools_dir>/watch/lines-<day>.log`, one a day, kept 14 days: exactly what it
  prints, its failures included.
- **What followed each poke (K6),** in `<tools_dir>/watch/pokes.jsonl`: `poked` for every poke that went in, whoever sent
  it, and `followed` once its agent is cleared, else half an hour later: whether it took a turn, the letters in its
  mailbox before and after, whether it was cleared and why.
- **No idle clear over an unread letter (K6).** An agent that says it is idle is not cleared while a letter at the top of
  its mailbox has no first read by it in the read hook's record. The watcher says so once, and clears it when
  they are read or filed, if it is idle still. Held as long as `board.clear_owed_minutes`, it is an amber line on Health, for
  nothing asks an agent to read a letter that asks nothing. Its own letters, a README and a letter about closed work count for
  nothing. Every other clear is as before.
- **The retired mailbox's warning is printed once a day (K7).** Health's line stands as before.

No letter is sent, no agent is woken, and nothing goes to the owner's mailbox for any of it. The status file, its line and
the watcher's lines are the owner's, as the watcher's records are: the read hook refuses an agent a read that names them,
and a reading command (`cat`, `grep` ...) given a worked-out word beside their folder's name. It reads the command's
text: a variable for the program, a file put in through a shell group, a script that lists the folder, another
program given a worked-out path, or a name spelled to pass is not seen. Nothing in them is a secret. No text from a session or a letter goes in a file.

A letter's first read is recorded when the command that reads it stands beside others (`cd <mailbox> && cat <letter>`), and
no longer when it is only listed or counted beside one. The scanner now says which words are worked out as a command runs;
its pin moves with it, to `1641c1700c3506a6`.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| How long the meter's write record is kept | `hooks/usage_gate/writes.py` `KEEP_SECONDS` | 14 days |
| How long the watcher's lines are kept | `bin/fleetwatch.py` `LINES_DAYS` | 14 days |
| When what followed a poke is written, with no clear before | `bin/fleetwatch.py` `FOLLOW_SECONDS` | 30 minutes |
| The retired mailbox's warning | `bin/floor.py` `retired_pass` | once a day, the factory's |
| An idle agent with an unread letter is not cleared | `bin/theloop.py` `clear`, `unread` | on |

### Upgrading

`factory apply kit v21.4`; `factory verify`; then `factory down`, `factory up`, and `factory monitor restart` (the
collector tells the status file which of its parts keep failing). No agent's file changes, so there is no
`upgrades/v21.4.toml`.

## v21.3

**v21.3: the newest response wins.** The first part (K1) of the owner's brief of 2026-12-22 ("the meter after a
mid-week reset, and a factory that can be read from its files"), shipped alone because the fault costs work now. The
week's reading is the one from the session that last got a response from Claude, not the highest figure and not the
latest write. The rest of the brief is v21.4.

### The fault

On 2026-12-22 the first factory's plan had its usage reset in the middle of its week, its reset time unmoved.
`meter.json` went on reading 76% for over 90 minutes, each time freshly written, then 62%; the one session that asked
Claude for anything read 0%, and that reading was lost. Every session draws its status line again once a minute with
the figures its own last response brought, and the meter kept the higher of two figures for ten minutes: eight sessions
that had asked nothing since the reset wrote their old figure back between them. The places went on from 76% used, a
landing of 82.9 against a ceiling of 87, no extra place, with most of the week free.

### What changed

- **When a response came is read from the status line's input.** `cost.total_api_duration_ms`, "total time spent
  waiting for API responses" (code.claude.com/docs/en/statusline, read 2026-12-22), moves when a response comes back
  and never on a redraw, and starts at 0 again after `/clear`; seen on the real CLI, 2.1.356, against a stand-in API.
- **Each agent's own reading is kept** in `<tools_dir>/usage/readings.json`, beside the meter: its session, its figures,
  when it was read and when its response came (`responded_at`), its last four sessions kept apart. An agent not drawn
  for 14 days leaves it. The meter says whose reading it holds (`agent`).
- **A response is dated by when its request was sent,** as near as the status line tells: the limits come with its first
  bytes and the wait ends with its last, so a long response that began earlier is not the later one.
- **The later response wins inside a week,** lower or higher, at once: `gate.hold_seconds` no longer holds it off. A
  redraw changes neither the figure nor its response time. A later week replaces the earlier one, as before, and a
  reset time that moved by seconds is the same week.
- **A reading whose response time cannot be told is treated as before:** a higher one at once, a lower one after
  `gate.hold_seconds`. That is a status line with no API time. One that has it, and from which no response has been seen
  yet (each session up at the install, until its next response), never replaces a reading whose response was seen, and
  is replaced by one at once.
- **The pace and the places work from the new reading on the same pass.** A factory that gets no response uses nothing,
  so such a reading stands until a later one while any status line is still drawn: the burn falls with the clock, as it
  did when each redraw stamped it afresh. A meter nothing writes any more ages out and gives no place, as before. The
  burn is counted as in v21.2, and after a mid-week reset from the reset. By choice it does not see a reset whose first
  reading is 5 points or more (the burn is v21.2's), nor a second one within `board.burn_hours` (it counts from the
  first). Readings that do not say when their response came (those kept from before the install, an older CLI's) show
  no reset to it.
- **The gate still fails closed.** A missing or malformed meter decides as it did; a response time that does not read is
  no time.

### Fixed on the way

- **Two status lines writing at once** could each undo the other's reading. They now take turns (a lock beside the
  meter, waited for 10 s at most; a drawing that does not get it writes nothing, and the next brings the same reading). A
  folder that takes no locks is written without one, as before.
- **The dashboard** preferred the last figure a session's mod sent, and a mod sends its old one again when it connects
  again. It now shows the meter's, with its response's time, once the meter says when its response came, while that week
  runs, the status lines are still drawn (10 minutes) and no live session reports a later week.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| How long an agent not drawn stays in the readings | `hooks/usage_gate/readings.py` `KEEP_SECONDS` | 14 days |
| How long a status line waits for another's write | `hooks/usage_gate/readings.py` `LOCK_SECONDS` | 10 s |
| How many of an agent's sessions are kept apart | `hooks/usage_gate/readings.py` `SESSIONS_KEPT` | 4 |
| How far the week's figure falls, to one under this, to be a reset to the burn | `bin/places.py` `RESET_DROP` | 5 points |
| How long after the last status line drawn the dashboard shows the live figure instead, unkept | `monitor/collector/usage_source.py` `DRAWN_STALE` | 10 minutes |
| How long a lower reading that cannot be told is held off | `gate.hold_seconds` | 600, as before |

### Upgrading

`factory apply kit v21.3`; `factory verify`; then `factory down`, `factory up`, and `factory monitor restart`. No agent's
file changes, so there is no `upgrades/v21.3.toml`.

**A running factory.** The rule applies to the first drawing after the install. Nothing is replayed, no letter is sent,
and a v21.2 meter is read as it is. A hold in force lifts, or not, on the next response's figure.

## v21.2

**v21.2: which order goes next.** From the owner's brief of 2026-12-20 ("which order goes next: a priority score, and a
place that travels with its order"), built on v21. Every work order that can be picked now has **one total**, worked
out when read and never stored, and the highest is picked first: the job list goes by it, a lower pick is refused (the
kit enforces it; this is not a charter-only rule), and a free extra place is kept for the highest across the factory.
**A report keeps the place its order was picked on**, lent to the inspector until the verdict, so one order never holds
two. The capacity record says **why** each trade is idle. One charter changes, the trade's, through its one import
(`upgrades/v21.2.toml`); `method/the-loop.md`, `method/board.md` and `method/inspection.md` change with the kit. It
carries the first factory's repair p5 and names it in its `closes`.

### What changes for an agent

- **A trade.** It picks the order the kit names: the top of its list. `factory board jobs` lists the orders it can
  take by score, each with the score in words ("score 26: idle agent 20, frees 6"); `factory board show <wo>` gives it
  too. A pick of a ready work order is refused when another ready order on its own list scores higher, in one line
  naming that order and both totals; this holds in a factory with no extra places too. A denied order back on its list
  is not scored and is worked first, as in v21; **a denied order back in work is worked before any new pick**. The
  owner's own pick is never refused. An order in work at the install is finished as it was started.
- **The inspector.** Where the factory gives extra places, it rules up to `board.inspector_rulings` reports at once
  (4), one to a repository, the longest waiting first, with no extra place free: the kit names them (`RULE_SEVERAL_LINE`,
  also to an idle inspector). Past the limit a report queues, its place parked. A factory with no ceiling set rules one
  at a time, as v20.6. Its subagents at once are sized for four rulings (v19.6's limit × 4), never over the CLI's own
  default (20: "at least 20", code.claude.com/docs/en/env-vars, read 2026-12-20).

### The score (K1)

`bin/score.py`. A work order is scored when it is open, waits on nothing unresolved and its repository is free of its
agent's own orders (v21's `places.pickable`), and is not a denial back on its list. What it needs is followed all the
way down, through `after` and order links, a withdrawn order's replacement in its place; an order that waits on an
unanswered question or an unfinished run request, itself or through what it needs, counts for nothing while that
stands (so does one behind a withdrawn order with no replacement, or a loop). The parts, added:

| Part | When | Points |
| --- | --- | --- |
| Kind, exactly one | finishes a chain / continues one / a single order / starts one | 15 / 10 / 5 / 0 |
| Puts an idle agent to work | each idle trade (no work order in work, none it could pick) holding an order this one frees at once | 20 |
| Frees an order at once | each work order that needs this one and no other | 3 |
| Frees an order a step later | each work order that needs exactly two, this one and one other | 1 |

Ties go to the planner's rank, then the lower number. The job list's open orders, with the score on: a denial back
first, then answer and gap orders, then mail, then the ready work orders by score, then any not ready (its repository
taken by its own order in work). `board.score = false` gives v21's job list and refusals line for line. The tell that
offers an extra place (`PLACE_LINE`) names the top order with its score; the idle tell names the top of the list.

### A place travels with its order (K2)

`places.share` no longer reserves places for reports waiting: a ruling takes no place of its own, and every extra place
is the trades'. A trade's two reports in two repositories hold one extra place (v21 read two). `places.holds` speaks
only of trades' second orders. An inspector that is not ruling leaves its lent places lent: Lanes shows them and Health
makes a report past `board.verdict_wait_minutes` a red item.

### Why idle (K3)

Each capacity line puts every trade in exactly one class, the first that fits: working; waiting on a verdict; idle
with an order it could pick; idle, held behind another agent's order; idle, held on a question or a run request; idle
with no work. It also gives the places lent to the inspector, the reports queued past its limit, the longest a report
has waited (minutes; a wait growing alone writes no new line), the ready orders by kind and how many carry idle-agent
points. A line without the new fields reads as not measured, never zero. Lanes shows the places lent and the reports
queued beside the places, and each idle trade's reason in its lane; Efficiency's Places draws the trade-hours in each
idle class over its 14 days with the releases marked; Health names each report past the verdict wait in red; the Board
shows each ready order's score; `factory status` and the day's export (`capacity-<day>.csv`, fourteen new columns)
carry the new figures.

### Fixed on the way

- **`factory monitor restart` did not exist.** v20.6's and v21's upgrade notes named it, and the first factory did not
  have it. It does now (`bin/monitordevices.py`: the collector's session ended and started again, as the watcher
  restarts it), and a test holds every command this release's notes name. It writes its own record
  (`watch/monitor-owner-restart.json`) before it restarts, and the watcher gives that collector its start (120 s)
  before it judges it, neither restarting it nor writing a letter; after that a stale heartbeat is a new stop, told
  once. The owner's restart and the watcher's take one lock beside the record, so neither kills the other's new session;
  the watcher waits 5 s at most for it, and a lock held past the owner's start is a stop, told once. A record that
  cannot be written restarts nothing and says so; a restart that fails takes its record back; a record more than 70 s
  ahead of the clock is ignored and taken away.

### Carried repair (K5)

- **p5** (`bin/provisional.py`, `bin/resolutions.py`): a confirmed decision linked from an interface page failed the
  vault check, and a gap closed by a design session's ruling stayed Open. Its filed diff carried as applied, with its
  test shown failing first (2 of 2).

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The score decides the job list, the pick and the extra places | `board.score` | true (false: v21's order) |
| Points for each idle agent put to work | `board.score_idle_agent` | 20 |
| Points for finishing a chain | `board.score_finishes` | 15 |
| Points for continuing a chain | `board.score_continues` | 10 |
| Points for a single order | `board.score_single` | 5 |
| Points for starting a chain | `board.score_starts` | 0 |
| Points for each order freed at once | `board.score_frees_now` | 3 |
| Points for each order freed a step later | `board.score_frees_later` | 1 |
| Reports the inspector rules at once | `board.inspector_rulings` | 4 (a factory with extra places) |
| Subagents at once for the inspector | `bin/fleetagent.py`, `factory_config.CLI_SUBAGENTS` | v19.6's limit × `board.inspector_rulings`, at most 20 |
| How long the watcher waits for the restart lock | `bin/monitorwatch.py`, `LOCK_WAIT` | 5 s |
| How far ahead of the clock an owner's restart record still counts | `bin/monitorwatch.py`, `OWNER_AHEAD` | 70 s (the dump wait + 60) |

### Upgrading

`factory apply kit v21.2`; the millwright applies its manifest (the trade's first line); `factory verify`; then
restart the agents (`factory down`, `factory up`) and the monitor (`factory monitor restart`). Nothing must happen
before the agents start beyond the manifest.

**A running factory.** An order in work at the install is finished as it was started; the new refusal applies to picks
made after it. Nothing is replayed and no letter is sent. Reports waiting at the install are ruled under the new limit
from the next pass. A tell is sent once for an agent and an order, as v21's is, and not again because the totals moved.
The owner's mailbox gets nothing new from this release.

## v21.1

**v21.1: the monitor takes its sign-in from the owner's front door, and remembered devices survive a restart.** From the
owner's general factory dev session's brief of 2026-12-20, built on v21. **Nothing changes for a running factory until
the owner makes the secret (`factory monitor front-door`) and lists who may come in (`monitor.front_door_users`)**:
until then the token and remembered devices work as in v21. No agent's file changes, so there is no `upgrades/` file.

### The front door (K1)

The owner's other services sit behind one sign-in proxy that signs him in with a security key. The collector is
standard library only and cannot check a key's signature, so it trusts the proxy instead, and a header alone is not
enough: a factory's agents run on the same machine and can send the monitor any header. A request is signed in when
it carries **the secret** (in `monitor.front_door_secret_header`, compared in constant time with
`monitor.front_door_secret_file`) **and** its user header (`monitor.front_door_user_header`) names a user on
`monitor.front_door_users`. Both, on every request; no token and no code.

- **Off unless set.** With the list empty (the default) the monitor behaves as before, and a front door's headers are
  nothing and counted as nothing.
- **Fail closed.** No file, a file anyone else can read or that is not the owner's, a link, an empty or short secret:
  the front door is off, the token and the devices work as before, and Health and `factory status` say why.
- **A header with no secret is nothing.** A user header with no secret, a wrong secret, an unlisted user, or either
  header twice is any unsigned request and counts as a wrong try toward the logins' lock. The lock never shuts out the
  right secret and a listed user: a process sending wrong headers cannot lock the owner out. Its values are never
  logged.
- **The secret is the owner's.** `factory monitor front-door` writes 64 random characters to the secret's file (mode
  0600 in a folder of 0700, written whole and renamed) and prints it once; run again, it makes a new one and the old
  stops at the next request. It refuses a caller with Claude Code among its parents, or one whose parents cannot be
  read. The file must be under `layout.tools_dir`, where no lane reaches, so the write fence keeps it as it keeps the
  devices record; the read fence keeps it from every agent (OWNER_FILE). The install's restore point (`way-back/`)
  keeps no copy of it, nor of the remembered devices or the MCP server's secret (beside factory.toml no fence keeps an
  agent from a copy), and going back leaves the live ones where they are: the folder is cleared around them and its
  copy laid over, so nothing kept is moved or written and no failure part way loses one. Where a record is reached
  through a link, going back refuses before it changes anything, in the dry run too, and says where to put it.
- **The checks that guard a signed-in browser stay:** the host check, the origin check on every write (and a write the
  front door signed in must carry an origin, since the proxy adds its secret to whatever reaches it), the limit on
  wrong tries. The secret and the header names are never written to a log, a record, an export or a page; an action
  done through the front door is logged as `"by": "front door"`, without the user.

### Remembered devices survive a restart (K2)

Each of the three ways the collector starts (`factory up`, the watcher's restart, after an install) keeps a remembered
device on v21 already: tested with the real collector under tmux and the real install, both pass on v21's code. What
was found:

- **The login cookie was dropped behind another app's cookie.** A browser sends the monitor every cookie it holds for
  the host name, whatever the port, so the other apps on the same name send theirs. The collector parsed them with the
  standard library's `SimpleCookie`, which stops at the first cookie it cannot parse (a quote, a space or a backslash in
  the value) and drops every cookie after it, the monitor's own included: the browser was asked to unlock again. The
  cookie is now found by its name whatever else the header holds, each value of that name tried.
- **A record that could not be read was taken for an empty one**, and the next login saved one device over it. Now
  it keeps the devices already read, writes nothing over the file, and Health says the record could not be read; a
  device added meanwhile is written once the record reads again, a revoke or a lifetime change is refused (409, or
  exit 2 from `factory monitor devices`) rather than undone when the record reads again, and a record put right by a
  chmod alone is read again.
- Not established: why the first factory's record went from two devices to one. The record was rewritten at one
  device's size in the minute of the 2026-12-18 install and again two minutes after the monitor came back on 2026-12-20;
  the record is the owner's and was not read.

### Shown (K3)

Health's Devices panel says how this browser is signed in (by the front door, with the user's name, or as a
remembered device, by its name), whether the front door is on and why not, and a devices record that could not be
read. `factory status` has a `front door` line: on, with how many users, or off and why.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| Who the front door lets in | `monitor.front_door_users` | `[]`: off |
| The header naming the signed-in user | `monitor.front_door_user_header` | `X-Forwarded-User` |
| The header carrying the secret | `monitor.front_door_secret_header` | `X-Factory-Front-Door` |
| The secret's file | `monitor.front_door_secret_file` | `<tools_dir>/monitor/front-door.key` |
| The shortest secret taken | `monitor/collector/front_door.py` `MIN_SECRET` | 32 characters |
| The secret's length when made | `bin/monitordevices.py` `front_door` | 48 random bytes, 64 characters |
| A front door write needs an Origin | `monitor/collector/collector.py` `_origin_ok` | on |
| The secret's file is under `layout.tools_dir` | `hooks/factory_config.py` | refused elsewhere |

### Upgrading

`factory apply kit v21.1`; `factory verify`; restart the monitor. Nothing replays. Devices already remembered stay.
**A running factory:** nothing changes until the owner runs `factory monitor front-door`, gives the secret to his
front door and sets `monitor.front_door_users`, then restarts the monitor. The owner's mailbox gets nothing new.

## v21

**v21: several orders at once.** From the owner's brief of 2026-12-19 ("several orders at once"), built on v20.6. A
trade, and the inspector, may have more than one order in work where the factory gives **extra places**, and how many
there are moves with how the week's usage is landing. **Nothing changes for any agent until the owner sets
`board.extra_places_max`**: unset (the default) or 0 is v20.6's one order a session, line for line. Two charters change,
the trade's and the inspector's, through their one import (`upgrades/v21.toml`); `method/the-loop.md` and
`method/board.md` change with the kit. It carries the first factory's four repairs, p1 to p4, and names them in its
`closes`. The monitor's screens are served from documents built off the request (K8).

### What changes for an agent

- **A trade (K3).** With an extra place free, the kit tells a trade the next order it may pick beside what it has in
  work (`PLACE_LINE`). It holds **one order to a repository, from its pick to its verdict**: an order whose task
  names no repository counts as every repository. It dispatches each order to its own background subagents, naming
  the order first in each subagent's description (`wo-<n>: ...`), and **while more than one order is in work the main
  session reads and writes no code**: it dispatches, waits, files forms. A report no longer makes it wait for the
  verdict: it goes on with what else it has in work. It is cleared only when nothing is in work, or when its context
  passes its cap; the new session's start line names every order in work (`RESUME_LINE`), and it takes each up. Tests
  run each in the order's own scratch folder: tests that share a folder, a port or a database across two orders are
  a charter rule (the fence cannot see a test's files), and this entry says so.
- **The inspector (K4).** With reports from more than one repository waiting, the kit tells it to rule up to
  1 + the places it holds at once, one to a repository, each through its own subagents, each verdict filed by itself
  (`RULE_SEVERAL_LINE`). It is not cleared while a report it was told of is still waiting, unless its context passes
  its cap. Its subagents already read each report's commits in a throwaway worktree apart from the trade's tree.
- **What comes first (K2).** Reports waiting for a verdict take the places first; then a trade's order denied and
  come back, then a code order whose tests are confirmed, then a new tests order. A pick refused says, in one line,
  what holds the places (`places.holds`: the places now, how many are held by reports and how many by trades' second
  orders, and whose).
- **Nobody answers.** A session with orders picked whose turn has ended with no subagent running and nothing filed is
  named to its main session after `board.stopped_minutes` (`NOBODY_LINE`, every order it holds), and Health shows it
  as a stopped agent, as before.
- **The owner's run requests stay one at a time;** the vault, the planner and the millwright are untouched; mail,
  issue, answer, gap, merge and check orders take no extra place and stay one a session.
- **Subagents.** A trade's and the inspector's `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` is its v19.6 limit times
  (1 + `extra_places_max`), never over the CLI's own default of 20 (`factory_config.CLI_SUBAGENTS`).

### The moving limit (K1)

The watcher moves the extra places each turn, factory-wide, between 0 and `board.extra_places_max`
(`bin/places.py`, records in `<tools_dir>/floor/`):

- **The landing** is the weekly reading now plus the burn over the last `board.burn_hours` (default 6), carried to the
  reset. No reading, or readings spanning less than an hour: no landing, and no extra place.
- **The target** is one place for each `board.place_step` points (default 10) by which the landing falls short of the
  pace's ceiling (`gate.threshold - gate.owner_reserve`, the same ceiling the pace line climbs to), never over
  `extra_places_max`; none at or over the pace line, and none in a hold.
- **The places** go up by one a turn at most, once the target has stood above them for `board.shortfall_minutes`
  (default 30, a halt left out: `halt.elapsed`); they go down to the target at once. A step that raises leaves none,
  and places not worked out for 10 minutes count as none: enforcement fails closed.
- **Why no I or D term.** A proportional rule with a dead band is all this needs. An integral term remembers: a quiet
  day on an empty list would build a claim to more places tomorrow, which the weekly limit then pays for at the end
  of the week. A derivative term reacts to the burn's slope, which is already in the landing, and to the meter's
  noise, which is not worth reacting to. Up slowly and down at once keeps the loop from hunting.
- **Every change is a line** in `places.jsonl`: when, the places and what they were, the reading, the pace line and
  ceiling, the burn, the landing and the hours left, and why.

### Measured (K5)

- `capacity.jsonl` takes a line at every change and at least every 10 minutes: places allowed and in use, the agents
  with an order in work, idle with work on their list, idle with none, and the reports waiting.
- **Lanes** shows each agent's orders in work and, above, the extra places and the landing that set them;
  `factory status` prints one line (`places: ...`); **Efficiency**'s new Places section draws places allowed against
  places used by the hour over 14 days, with the kit's releases marked, and says in how many hours the limit held work
  back and in how many a lack of work left places unused. The day's export writes `capacity-<day>.csv` beside the
  ledger's.
- **Tokens to the order.** The ledger gave every token an agent spent to its first picked order. A subagent's tokens
  now go to the order its description names (`wo-<n>`), else to the first picked; the main session's stay with the
  first picked, as before (`order_costs.order_of`).

### Carried repairs (K7)

- **p2, the gap orders** (applied on the first factory on 2026-12-19): one unfinished gap order a gap; a gap order
  whose gap left the vault, or an extra one, goes held to done, by the kit. `method/board.md` gains that row.
- **p1, the vault check** (filed the same day): a requirement's `spec:: ^<id>` line is a reference, not a block ID of
  its own, so `factory check vault` no longer counts it twice. **Why the commit hook let such pages through:** the
  vault's pre-commit runs `capcheck.py` and `reqform.py` only, never `factory check vault`'s block rule, and the kit
  itself writes `spec:: ^<id>` under a requirement (`factory board add requirement --spec`): nothing at commit time
  checked it, and the check that did was wrong.
- **p3, the Roadmap's upgrades:** the work document passed Health's upgrades on as they were (`short`, `d`) and the page
  reads `version` and `day`, so every install drew as "kit undefined, day not recorded". They now carry the page's
  names, oldest first, a day's in release order (v20.2 before v20.3), with the releases each install carried.
- **p4, the History timeline:** every History request read the whole usage ledger for the model changes, under the
  history store's lock; they are read once a minute.
- A factory that carries any of them has it replaced by the release, and the install says the release carries it.

### The dashboard (K8)

- **No request waits on a full read of the board.** The board's, the roadmap's, the design's, the work's and each
  Efficiency range's documents are built on a thread of their own (`monitor/collector/kept.py`); the board thread
  keeps the board's and the work's young. A request waits for a build at most 1 second (`kept.REQUEST_WAIT`), then gets the last document
  with its age. Before the first, the answer says how long the read has run. The test board holds 2,000 orders and a
  5,000-line log; each screen answers inside 3 seconds.
- **Late data says how old it is.** Board, Roadmap, Design and Efficiency show "Shown as read at 14:02, 3 minutes ago;
  the collector is reading it again" when what they show is older than the cache.
- **The record dates an install by its day.** `factory apply kit` writes the install's time beside the pending
  install; the read-back that passes takes it into the record's line, with `verified_day` when the verify ran on
  another day. Lines already written keep their day.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The ceiling of extra places | `board.extra_places_max` | unset: none, v20.6 unchanged |
| Points of shortfall a place | `board.place_step` | 10 |
| The stretch the burn is read over | `board.burn_hours` | 6 hours |
| How long a shortfall holds before a place is added | `board.shortfall_minutes` | 30 minutes |
| The bound before a silent order is named | `board.stopped_minutes` (v20.4's) | 10 minutes |
| The least span of readings that gives a burn | `bin/places.py` `BURN_MIN_SPAN` | 1 hour |
| Places the watcher has not worked out lately are none (fails closed) | `bin/places.py` `STATE_STALE` | 10 minutes |
| How often capacity is measured at least | `bin/places.py` `MEASURE_EVERY` | 10 minutes |
| One order to a repository, pick to verdict | `bin/places.py` `clash` | on |
| Subagents at once for a trade or the inspector | `bin/fleetagent.py`, `factory_config.CLI_SUBAGENTS` | v19.6's limit × (1 + ceiling), at most 20 |
| How long a request waits for a build | `monitor/collector/kept.py` `REQUEST_WAIT` | 1 s |
| How long an Efficiency range is kept | `monitor/collector/efficiency_source.py` `KEPT_SECONDS` | 30 s |
| Capacity days on Efficiency | `monitor/collector/work_source.py` `CAPACITY_DAYS` | 14 |

### Upgrading

`factory apply kit v21`; the millwright applies its manifest (the trade's and the inspector's first line);
`factory verify`; then **restart the agents** (`factory down`, `factory up`) and the monitor (`factory monitor
restart`). Then the owner sets the ceiling: `[board] extra_places_max = 3` in `factory.toml` (the first factory starts
at 3). Until then nothing moves.

**A running factory.** An order in work at the install is finished as it was started. Nothing is replayed. The owner's
mailbox gets nothing new from this release.

## v20.6

**v20.6: the hooks run under the factory's Python.** From the millwright's letter of 2026-12-18 ("why agents are not
handed their next order"), built on v20.5. **Every agent type's settings change** (their hook commands), which the
install writes itself (v18.1, K3); `upgrades/v20.6.toml` reads two commands back for every agent. No charter, page or
skill changes.

### What the first factory showed

Five trades run in conda environments whose Python is 3.10 (`naming.python`), activated before the CLI starts, so
every hook ran under 3.10. `record.py` could not import `factory_config` (tomllib is 3.11+), exited 0 and wrote no
`.session-started` stamp: the kit never saw the new session after `/clear`, owed the start line, and the agent sat
until the 10-minute stopped fallback typed to it. One trade: 31 of 31 clears followed by a pick took 14 to 15 minutes.
The Stop hook's settings helper failed the same way, so those trades' mail was not checked at a turn's end; the usage
gate's check in the drain, and the compaction count, failed silently too. The monitor's collector stopped twice and the
owner's letter named a `threads.txt` that was never written.

### What changes

- **Every hook names its interpreter (K1).** The settings templates render `{{python}}`, which is
  `ops.system_python`, the interpreter the fence registry already runs the fence with, for every hook command and the
  status line; the drain is given it as `--python`. Nothing an agent's settings run is a bare `python3`.
- **The drain checks mail when the session's python3 cannot.** `drain-inbox.sh` runs all its helpers under
  `--python`; given none, or one without tomllib (settings from before v20.6), it takes the first of
  `$FACTORY_PYTHON`, `python3`, `/usr/bin/python3`, `python3.13`, `python3.12`, `python3.11` that imports tomllib.
  With none it says why and lets the stop go (exit 1), as an unreadable config always did.
- **A hook that cannot run says so.** `record.py` and `compact_record.py` now report what stopped them (an import,
  the settings, a record they cannot write) in one line on stderr, with the interpreter, and exit 1, which the CLI
  shows as a hook error; never exit 2, never stdout. A payload that is not JSON, an event they do not record, or an
  agent the factory does not have is still exit 0. Before, every failure was exit 0 and silence.
- **The vault's pre-commit picks its Python too.** `hooks/capcheck/pre-commit` runs `capcheck.py` and `reqform.py`
  under the first of the drain's fallbacks that imports tomllib, so an older `python3` on PATH no longer refuses a
  good commit as "caps above are broken"; with none the commit is refused and says why.
- **`factory` hands itself over.** Run by a Python without tomllib (an agent's `factory board ...` inside a 3.10
  environment), `bin/factory` re-runs itself under `$FACTORY_PYTHON`, the registry's `python`, `python3.13` to
  `python3.11`, or `/usr/bin/python3`, with `-E`; with none it says so and exits 2.
- **The lane's new session is the new session (K2).** A start line owed for want of the stamp is typed once the
  monitor's lane names a session other than the one the clear was typed into, begun at or after the pass that typed
  it, as `took()` already judged a clear. Health then names the agent (finding kind `hooks`, red): its hooks are not
  running, so its mail is not checked either; the finding goes on the first pass a stamp comes again (an agent
  restarted on v20.6's settings, no clear needed), and its text names `factory restart <agent>`. While it stands the kit does
  not wait `launcher.clear_seen_seconds` for a stamp that is not coming.
- **An install across older releases reads them back.** A `settings_hook` change from before v20.6 that expected a
  bare `python3 ...` or a drain without `--python` is in place when the command is the same but for the interpreter
  (`fleetkit.hook_forms`), so a walk from an older release passes against the settings v20.6 writes.
- **A stopped collector says what it was stuck on (K3).** The collector registers `faulthandler` on SIGUSR1 (chained
  to its Python handler), which writes every thread's stack to `threads-stuck.txt` beside the history even when the
  interpreter cannot run Python; a start appends, so the restarted collector keeps the stuck one's. The watcher waits
  10 seconds (was 2) for a dump, keeps the collector's pane (`collector-pane.txt`, owner-only, its login line left out)
  before the restart ends it, and the owner's letter names only the files that were written, or says nothing came.

### Checked, not changed

- **v20.5's restart.** `factory repair`'s order restarts the millwright only when its poke did not go in and its turn
  is over; the restart is judged by `factory-up`'s exit, not by a stamp. The poke itself, where no box can be read, is
  judged by v20.4's evidence (the hooks' stamps or the monitor's lane); the millwright has no lane, so that rests on
  its stamps, which K1 makes run under the factory's Python whatever environment it has.
- **The vault's 14 minutes.** Not the Python fault, not fixed here: what was found is in the pull request. The
  candidate that would reach trades now that their stamps come is parked as `OPEN.md` Q35.
- **No `-E` on hook commands.** `bin/factory` re-runs itself with `-E` because it starts under the old interpreter.
  The hooks start under `ops.system_python` itself; a conda activation sets neither `PYTHONPATH` nor `PYTHONHOME`, so
  the hooks and the drain's helpers run without it. An environment that sets them would show as a hook error, now
  loud, not silent.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The interpreter every hook command names | `ops.system_python` (`{{python}}`) | `/usr/bin/python3` |
| The drain's and the vault pre-commit's fallbacks when not given one that can | `hooks/drain_inbox/drain-inbox.sh`, `hooks/capcheck/pre-commit` | `$FACTORY_PYTHON`, `python3`, `/usr/bin/python3`, `python3.13`, `python3.12`, `python3.11` |
| `factory`'s fallbacks under an older Python | `bin/factory` `NAMES`, `REGISTRY` | `$FACTORY_PYTHON`, the registry's, `python3.13` to `python3.11`, `/usr/bin/python3` |
| A start line by the lane's new session; Health's `hooks` finding, red | `bin/theloop.py` `start_after`, `bin/floor.py` `RED_FINDINGS` | on |
| How long the watcher waits for a dump | `bin/monitorwatch.py` `DUMP_WAIT` | 10 s |
| How much of the collector's pane is kept | `bin/monitorwatch.py` `PANE_LINES` | 2,000 lines |
| Stack dumps kept across starts | `monitor/collector/collector.py` `STACKS_KEEP` | 1 MiB |

### Upgrading

`factory apply kit v20.6`; the install writes every agent's settings, and `factory verify` reads the two hook commands
back. **Then restart every agent** (`factory down`, `factory up`): a running session keeps the hooks it started with.
`ops.system_python` must be a 3.11+ (the install already refuses one that cannot import tomllib). The monitor:
`factory monitor restart`, so the collector registers its stack dump. The owner's mailbox gets nothing automatic from
this release.

## v20.5

**v20.5: the owner's repair window.** From the owner's brief of 2026-12-17 (`BRIEF-V20.5-THE-OWNERS-REPAIR-WINDOW.md`),
built on v20.4. **One agent type's files change** (the millwright's charter), so the install opens a window for the
millwright; `upgrades/v20.5.toml` names the type. The charter is 1,493 words of its 1,500 (7 free; it was 1,481).

### What no repair window may hold

`factory repair file` refuses a diff that touches any of these, naming the file, and `factory repair open` checks again
(`bin/repair.py` `NEVER`). They change only by a release:

- `hooks/`: the fence, the read hook, their scanner and every other hook;
- `agents/`: the charters and every agent's rules; `method/`: the method pages and the foundations; `mail/`: the
  protocol and its templates; `upgrades/`: a release's manifests; the kit's `CLAUDE.md`;
- `bin/repair.py` (the code that opens, checks and closes a window), `bin/fleetlib.py` (it tells the owner from an
  agent), `bin/factorycli.py` and `bin/factory`;
- the installer (`bin/fleetkit.py`, `bin/fleet-apply`, `install.sh`), the way back (`bin/wayback.py`), the halt
  (`bin/halt.py`);
- `.git/`, any `factory.toml`, and any file or folder owned by root.

### What the millwright may now do (K1 to K3, K6)

- **Propose.** `factory repair file --fault ... --diff ... --test ... --undo ...` files a proposal with the digest of
  its diff, after running its test on a throwaway copy of the installed kit: it must fail before the diff and pass
  after, or the proposal is refused. `factory repair show <p>` prints the fault, the files, the diff, the tests'
  result and the digest; `factory repair status` lists them.
- **Scout on request.** `factory repair scout "<what is broken>"`, the owner's, puts a letter in `issues` asking the
  millwright why: it is an order on its list. The dashboard has no button for it in this release.
- **The window is the owner's.** `factory repair open <p> [--minutes N]` refuses a caller with Claude Code among its
  parents, names one proposal by its digest and exactly its files, and closes at `[repair] window_minutes` (60). One
  at a time; never beside an update window, never under a halt. The millwright gets its order as an install's
  manifest: its session's first prompt when it is not running, a letter in `issues` and a poke when it is; when the
  poke cannot go in and its turn is over, its session is started again with the order as its first prompt.
- **Apply only the blessed diff.** `factory repair apply <p>`, the millwright's, applies the filed diff only while the
  window is open and only if its digest is the window's; keeps the files it replaces; reads the result back; runs the
  proposal's tests against the installed kit. It restarts nothing.
- **Report.** `factory repair report <p> --seen "..."` files the letter asking `a fix in the kit` in
  `issues/waiting/`, with the diff verbatim, the digest, the tests and what the real factory showed; it goes into the
  next morning summary whatever its age. The window closes then, at its limit, or by `factory repair close`; a window
  that ends with the diff half applied puts the kept files back. The factory still never touches GitHub.
- **The charter:** five jobs; "You never author a change to the kit outside a repair window"; propose before any fix;
  apply only the blessed diff, only by `factory repair apply`, only while its window is open; never ask for a window
  to be widened, never route around a refusal; a fix to a file `factory repair file` refuses is reported, not made.
  "Edit the kit by hand, or push to its repository" and the run request's "the kit outside a repair window" change
  with it. Description cut to fit (the foundations' yardstick sentence, the install's how-it-works sentence, the
  morning summary's "the cause if you found it"); the rules the v19.2 and v19.7 page tests keep are all there, and the
  four the brief changes are listed in them as the repair window's.

### The fence: the installed kit is no agent's to write

- **New rule `KIT`:** any write to the installed kit (the checkout the fence runs from, or `--kit`), by any agent and
  any tool, in an update window or a repair window or out of one, is refused. Before v20.5 the millwright could write
  the kit's files outside `hooks/`. The kit's hooks stay `FENCE_FILES`.
- **New rule `REPAIR`:** `factory repair apply`, `report` and `file` are the millwright's; `show` and `status` are
  anyone's. `open`, `close`, `undo` and `scout` join `OWNER_ONLY`, refused to every agent.
- **The fence reads command text only.** A program or script that writes the kit is past what it reads: the charter
  carries that rule ("Edit the kit by hand"), and `factory repair apply` is the only way in. The scanner
  (`bash_scan.py`) does not change, so its pin does not.

### A repair is never silent (K4)

- `factory status`, Health (a finding per repair and per unrecorded file) and `factory verify` name the installed
  release, every repair on it (proposal, files, when, digest), and every kit file that differs from its release with
  no repair on record, file by file. `factory repair undo <p>`, the owner's, puts the kept files back.
- `factory apply kit vN` says which repairs and which unrecorded differences it replaces, keeps them in the way back,
  and installs the release clean (v20.4 refused a kit with changed files). A repair the release's `closes` does not
  carry (`repair-pN`) is named in the install's last lines: bless it again, or leave it. No install while a repair
  window is open.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| A repair window's time limit | `[repair] window_minutes` | 60 minutes (`--minutes` 1 to 480) |
| What no window may hold | `bin/repair.py` `NEVER` | the list above |
| How long a proposal's tests may run | `bin/repair.py` `TEST_TIMEOUT` | 900 s |
| How the tests run | `bin/repair.py` `run_tests` | `python3 -B -m unittest <paths>`, in the kit's folder |
| A poke that cannot go in, the turn over: the session started again with the order | `bin/repair.py` `give_order` | on |

### Upgrading

`factory apply kit v20.5`; the millwright applies its manifest (its one import line, read back); `factory verify`.
Before the agents start, nothing else. No window is open after the install. A kit copy changed by hand before v20.5 is
replaced by the install and named in its lines, kept in the way back; after it, `factory status` names any. The
owner's mailbox gets nothing automatic from this release.

## v20.4

**v20.4: the box is found on the real screen.** From the owner's brief of 2026-12-17 (urgent: on v20.3 the first
factory typed nothing to any agent). No agent's file changes, so no `upgrades/` file and no window for the millwright.

### The box is found on the screen the factory makes (K1)

- **What was wrong.** `factory up` starts every agent named (`claude -n <name>`), and the CLI draws that name at the
  right end of the box's top rule. v20.3's `typist.box()` took a rule to be a line of `─` and nothing else, so on
  every agent it found no box, typed nothing, and named it on Health only after ten minutes. The bottom of one agent's
  pane on the first factory (rules shortened):

  ```
  ✔ Update installed · /restart to apply
  ──────────────────────────────────────────────── vault ─
  ❯ Try "how do I log an error?"
  ─────────────────────────────────────────────────────────
    <the status line>
    ⏵⏵ auto mode on (shift+tab to cycle)
  ```

  v20.3 read this as `unread`; v20.4 reads an empty box.
- **A rule may carry text.** The box is the prompt line with a rule under it and a line that is mostly rule over it:
  `─` at least `RULE_SHARE` (0.6) of what is drawn on the line, a run of eight or more, at one end or the other. A name
  at either end is read; a heading of words between two short rules is not.
- **Fixtures from the real CLI.** Six captures of the CLI v2.1.352 in a tmux pane, started as `factory up` starts an
  agent (`bin/tests/fixtures/cli-2.1.352/`): an empty box, the hint with a notice above, typed text, a wrapped line, a
  status line below, and the trust dialog (no box: its `❯` has no rule under it). The words are invented; the drawing
  is the CLI's. The brief's own pane is one more.
- **A check against the real CLI** (`bin/tests/test_v20_4_real_cli.py`): where `claude` is installed it is started
  in a tmux pane as `factory up` starts it, with a throwaway config folder (no sign-in, nothing spent), a line is sent
  through the typist, and the box reads empty after and the line stands above it. A named skip with no CLI, or when a
  fresh config shows a sign-in screen. On v20.3's typist it fails (no box in 40 s).
- **Why the build of v20.3 did not meet the named session.** It read the CLI in a tmux pane started without `-n`, so
  its rule was plain, and the suite's stand-in drew a plain rule too. The check above, which starts the CLI as
  `factory up` does, would have shown `─ vault ─` and failed on the first run.

### A line's going in is judged by more than the drawing (K2)

- **The second evidence** is the session's own sign that a turn started, none of it from the screen: a hook's stamp
  after the line was typed (a tool call or a permission prompt, `record.py`; the turn's end, the Stop hook; a new
  session, after `/clear`) or the monitor's lane leaving idle or showing a call.
- **No box found, the turn over and nothing pending** (the lane idle with no subagent, no permission prompt in
  `at-prompt.json`, the lane not `waiting`): the line is typed as v20.3 types it (text, the pause, Enter alone), once,
  and told only when that sign comes within `launcher.turn_seen_seconds`. Not seen: `unseen`, not told, kept in the
  ledger, tried again at the next pass after emptying the kit's own line (Ctrl+U); never typed twice in one pass.
- **No box found and the session working, or a question or a prompt waiting, or no lane at all:** nothing is typed.
  An Enter into a dialog would answer it.
- **Where both exist and disagree** (the box reads empty and no turn starts, or a turn starts and the box still holds
  the line), the line is `disputed`: not told, and Health says which said what at once.
- Where the box is found, v20.3's read-back stands. `launcher.type_without_box = false` turns K2's typing off.

### A screen the kit cannot read is said at once (K3)

- **Health, at the first pass:** one finding per agent whose turn is over and whose box cannot be found (`unreadable`),
  kept while that holds, gone once the box is read.
- **The owner, once a stall:** when no agent's box can be read (two or more sessions up, none read), one letter
  (`screens-unreadable`) once the stall has stood `launcher.unreadable_letter_minutes`: since when, a restart, and the
  way back. It is written past the day's ceiling, as its own kind; one per stall, not per agent or per pass. A box read
  ends the stall; the next gets its own letter.
- **A poke says what happened.** The owner's poke (`factory poke`, the dashboard's button) answers in plain words: sent,
  or not sent and why. The dashboard shows the words beside the button whatever the outcome.

### An install proves it can type before it says yes (K4)

`factory verify`, which the install ends in, reads each running session's box and says how many it read, in its last
lines. None of two or more fails (`FAIL input boxes`), naming a restart and the way back's `back.py`; verify does not
pass. It types nothing.

### A watcher restart does not cost ten idle minutes (K5)

An idle agent first seen by the watcher is counted from when its turn ended (the Stop hook's stamp, within its session),
not from when the watcher started.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| How much of a rule must be `─` (text allowed on it) | `bin/typist.py` `RULE_SHARE` | 0.6 |
| The bound for the second evidence, a line typed with no box | `[launcher] turn_seen_seconds` | 45 s |
| Typing with no box, judged by the session's own sign | `[launcher] type_without_box` | true |
| The time before the owner's letter, when no box can be read | `[launcher] unreadable_letter_minutes` | 5 minutes |
| A line typed with no box, once in a pass (a poke: once in this long) | `bin/typist.py` `BLIND_PASS_SECONDS` | 50 s |
| How many unread boxes fail verify | `bin/fleetkit.py` `boxes_line` | all of two or more |

### Upgrading

`factory apply kit v20.4`, then restart the watcher. Nothing replays: K3's letter counts a stall from the install, and
a line v20.3 left `unread` is sent at the first pass, once (its box is read now). On a running factory nothing open is
stopped; the owner's mailbox gets at most one letter per stall.

## v20.3

**v20.3: typed lines and board faults.** From the typed-lines brief (package 26): what the first factory's agents
showed after v20.2. **One agent type's files change** (the planner's charter: one line, K5), so the install opens a
window for the millwright; `upgrades/v20.3.toml` names the type. The planner's charter is 1,123 words of its 1,500
(377 free); `method/planning.md` 1,300 of 2,000, `method/board.md` 1,862 of 2,000.

### A line the kit types goes in, or the kit knows it did not (K1)

- **What was wrong.** v20.2 sent a line's text and its Enter in two `send-keys` calls with nothing between, and the
  start line straight behind `/clear`. On the CLI (v2.1.351, read in a tmux pane on 2026-12-17) `/clear`, Enter, the
  start line and Enter sent back to back left `/clear` and the start line in the input box, on two lines, unsent; the
  loop recorded the agent told. The CLI's documentation says how keys act (Enter submits; Ctrl+J or `\` and Enter add
  a line; Ctrl+U deletes to the line's start; a long paste collapses) and nothing about timing, so the kit now reads
  the box back instead of trusting a pause.
- **One sender.** `bin/typist.py` is the only place in the kit that runs `tmux send-keys`; a test scans the kit for
  any other. The loop, the fresh-start line, the pokes, the MCP server's poke and `factory up`/`down` all go through
  it, and the halt's door stands in front of it.
- **Text, a pause, Enter alone, read back.** The box is read first. Empty: the text is typed once, then after
  `launcher.enter_pause_seconds` its Enter by itself, then the box is read; if the text is still there, Enter alone
  again, `launcher.enter_tries` Enters in all. The text is never typed twice.
- **`/clear` and the start line are two steps.** The start line is typed only once the new session is seen by the
  kit's own evidence (its SessionStart hook leaves a stamp), within `launcher.clear_seen_seconds`; until then it is
  owed to the next pass. An agent is recorded told only when the box read back says the line went in.
- **An unsent line is recorded and named.** The ledger (`<tools_dir>/typist/<agent>.json`) keeps the agent, the
  line's kind, its time and a hash of its words, never the words. The next pass tries again (its Enter, not its text).
  Past `launcher.unsent_minutes` Health names it in red (`unsent`), and nothing more is typed into that session until
  its box is read empty or the line goes in; the finding goes when that happens. The loop is never silent.
- **A box left holding the kit's own text is put right** at the start of each pass: one kit line alone gets its Enter
  (and counts as that line told, so it is not typed again); anything else of the kit's, such as `/clear` run together
  with a start line, is emptied with Ctrl+U (the CLI's documented key) and the clear is owed again.
- **Someone there, nothing typed.** A client attached and active in the last ten seconds, text in the box that is not
  the kit's, or no box to read (a dialog over it, not a CLI): nothing is typed.
- **A clear that failed is told.** An agent whose clear did not take is told once its turn is over that the kit could
  not clear its session and to pick the top open order; the session goes on.

### Each verb moves only its own move, on the caller's own order (K2)

`_move` checks every verb against the move it names: `pick` moves only an open order, `stuck` only a picked one, and
so on through the table; a wrong pair is refused in one line naming the verb that does move it. `pick`, `done`,
`stuck`, `ask` and `wait` refuse another agent's order, and `idle` another agent's name; the owner is excepted. The
catch-up: an order a `pick` took from reported (before this release refused it) goes back to reported once, at the
watcher's first pass after the install; `factory check` names any order no ruling can reach (`order.unruled`).

### The caller is the session (K3)

`factory board` knows its caller by the nearest Claude Code process among its parents and that process's own folder,
not the shell's folder and not a variable a command can reset. A verb run after `cd` into another agent's folder, or
into a folder in no agent's lane, acts as the session's agent; no session among the parents, or a session whose own
folder is no agent's, is refused in one line. The fence and the command name the same agent. The suites run an agent's command under a
stand-in session (`bin/tests/session.py`).

### The read hook refuses, never fails (K4)

In the inspector's session a `cd` to a folder the text does not fix (`cd "$R" && git status`, `cd -`, `popd`) ended in
a TypeError, shown as a failed hook. It now refuses with the rule's own line: the command runs in a folder the text
does not fix, and a literal path is the way through. `bash_scan.py` is not changed.

### An order a spec change overturned can be withdrawn (K5)

The planner withdraws an order nobody has picked (new, held before any pick, or open) as it withdraws one stuck by
denials: `factory board withdraw <wo> --replaced-by <wo>`, a new order of the same task. The orders after a withdrawn
order follow its replacement, on both paths (before, they stayed held for good). A picked or reported order is refused
("not withdrawn from under its agent"); a replacement that would strand an order (wait, through itself, on the order it
replaces) is refused and names it; a requirement the withdrawn order covered that no live order of the task covers is
printed as a warning, not dropped. An order is issued as two halves (tests, then code), so each half is withdrawn by
its replacement's half.

### The first review (pull request 53)

Twelve findings, each fixed with a test shown failing first (15 tests failed on a42c048).

- **The sender.** A leftover kit line that goes in now ends that call (`waits`): the next line is owed to the next
  pass, never typed into the turn the leftover began. The ledger names the line left in the box, not one never typed.
  A long line the box collapsed to `[Pasted text #N]` is still the kit's own. A bare `/clear` left in the box gets its
  Enter. `factory down`'s `/exit` goes in with the owner attached. The pass puts no box right while the gate is shut,
  the factory holds or the agent's turn runs.
- **The loop.** After a resume, a go-on line that did not go in is tried at the next pass. An idle agent cleared this
  pass is told of new work only once its new session is seen. A clear owed with no line keeps it when its box is
  emptied.
- **The board.** A later change that moves nothing no longer hides an order `pick` took from reported. The strand
  check follows earlier withdrawals as the orders after them do. An order held on what its agent asked is not withdrawn
  though it was picked before v19.3 wrote `picked_at`, and an order open again is refused for what it is. Only a task's
  orders are withdrawn.
- **The read hook.** After an unfixed `cd`, `factory` and `ls` setting any value are refused, fail closed.

The second round: nine more, each with a test shown failing first (9 tests failed on 69c47e1).

- **The sender.** A collapsed paste is the kit's only when the ledger saw the kit's own line collapse, so the owner's
  pasted draft never gets an Enter; the ledger names what the box holds, also when nothing was pending; a named
  leftover that goes in ends the call too; under a shut gate or a hold a line left in the box gets no Enter, from any
  path. A poke and the handoff note's request, which have no next pass, are typed after a leftover that went in. Any
  `/clear` left in the box is emptied and owed, so the loop clears it and knows.
- **The loop.** After a resume only the go-on lines that did not go in are owed (`resume_owed`); no agent is told twice.
- **The board.** The strand check follows every road through earlier withdrawals and names the live order stranded;
  an order the kit held on a letter before any pick is withdrawn.

The third and fourth rounds: eight more, each with a test shown failing first (6 tests failed on 66d2747, 3 on
51b72b8).

- **The sender.** A `/clear` left in the box is never sent or emptied by another line's call, a poke's included: that
  call is owed, and the loop's next pass puts the box right and owes the clear (the fourth round). Every caller, not
  only the loop, reads the gate and the pace: under a shut gate or a hold a kit line left in the box is emptied, never
  sent, and the line asked for is typed, so a clear still goes in; a paste is never emptied, since it may be the
  owner's.
- **The board.** A withdrawn order's open kit question or run request is closed with it, unless another live order
  still waits on it (then only this order leaves it). An order whose pick the board's log records is not withdrawn,
  though it has no `picked_at` and only the kit holds it.

The fifth round: four more, each with a test shown failing first (4 tests failed on a1866e6).

- **The sender.** A `/clear` in the box is left by every other call, whether or not the ledger names it, and a line
  turned away keeps the ledger's own entry. Under a shut gate, a hold or a running turn the loop's pass still empties a
  `/clear` left in the box and owes it; any other kit line waits there for an open gate.
- **The board.** A withdrawn order's kit run or question is closed unless another live order is still linked to it;
  an unrelated order no longer keeps it open.

The sixth round: one more, its test shown failing first. `factory down`'s `/exit` empties a `/clear` left in the box
and goes in, as before the fifth round, so a held clear never keeps a session from stopping.

### Not in this release

- **Every session stopped answering on 2026-12-14.** Not diagnosed: the kit reads no factory's panes or transcripts.
  What K1 reproduced fits it: a pass that clears every list agent at once, typing `/clear` and the start line back to
  back, leaves every box holding both lines unsent, and every session waits on its input at the same moment while the
  loop has recorded them told. The settle step now puts such a box right on the next pass.
- **The inspector's two smaller points** (the monitor's skipped-hook notice naming one more hook; the test runner
  needing its interpreter named) stay for a later release.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The pause between a line's text and its Enter, and an Enter and its read-back | `[launcher] enter_pause_seconds` | 1.0 s |
| Enters sent for one line, the text typed once | `[launcher] enter_tries` | 3 |
| The bound for the new session after `/clear`, before the start line is owed | `[launcher] clear_seen_seconds` | 30 s |
| The bound before Health names an agent whose line has not gone in | `[launcher] unsent_minutes` | 10 minutes |
| Someone typing: a client active this recently | `bin/typist.py` `TYPING_SECONDS` | 10 s |
| Ctrl+U at most, emptying the kit's own text | `bin/typist.py` `EMPTY_TRIES` | 8 |
| A box that cannot be read | `bin/typist.py` `line` | nothing typed (`factory down`'s `/exit` excepted) |
| A failed clear, told | `bin/theloop.py` `FAILED_LINE` | once its turn is over |
| The catch-ups | `bin/theloop.py` `loop_pass` | K2's once, at the watcher's first pass; K1's box settle every pass |
| An unpicked order withdrawn, a requirement left uncovered | `bin/board.py` `withdraw` | a warning, the withdrawal stands |

### Upgrading

`factory apply kit v20.3`, then restart the watcher. The two catch-ups run at its first pass: an order picked from
reported goes back to reported, once (a flag in the loop's state); a box holding the kit's own unsent text is put
right, at that pass and every pass after, and a line it sends is counted told, so no agent is told twice. Run again,
they change nothing. On a running factory nothing open is stopped: K1 types less, never more, and no line is typed twice; K2 and K3
refuse only what was never the caller's to do. The owner's mailbox gets nothing new from this release.

## v20.2

**v20.2: the first day's faults.** From claude_code_dev's first-day faults brief (package 25): what the first factory
did on its first day, each fault fixed where it starts. **Three agent types' files change** (the trade's, the
inspector's and the millwright's run skill: one line, K5), so the install opens a window for the millwright;
`upgrades/v20.2.toml` names the three types. `method/the-loop.md` is 932 words of its 2,000 (1,068 free); no charter
changes.

### The collector cannot stop silently (K1)

- **Nothing outside under its lock.** The history store asks the board's record which order an agent has picked before
  it takes its lock, on a thread of its own, one second at most; a read that does not answer costs that event its
  order, never the tick or the beat.
- **It says what it was doing.** Its process id beside the beat; on SIGUSR1, each thread's frames in `threads.txt`; a
  loop thread that ends says so.
- **The watcher restarts it.** Each turn, with the heartbeat older than five minutes, the watcher asks for the thread
  dump and starts the collector again, at most three times an hour and not within 120 s of the last; one letter to the
  owner a stop, with what it did and where the dump is.

### Without the monitor's lanes the loop still clears and tells (K2)

With no lanes at all (no database, an unreadable one, a stale heartbeat), every list-working agent is read by its pane
and the Stop hook, as the millwright has been: quiet two minutes and its turn over. An agent whose pane cannot be read
is typed nothing and named on Health (red, `no lanes`).

### An order's end always leads somewhere (K3)

An order that ends done, stuck or held is kept until its agent is cleared and told; past ten minutes a red Health line
names it and the owner gets one letter. A clear judged not taken is typed once more, only when the session's turn is
over; a second that does not take is named, with one letter. An agent's record naming an order unknown, withdrawn or
another agent's is dropped. Nothing is named while the usage gate is shut or in a pace hold.

### A held task with no order is released (K4)

Since v19.2 nothing released a task held with no work order in a converted vault (the floor's letter passes no longer
run there). Each pass now reads what holds such a task; once nothing does, it is open, on the unplanned board (rule
`no orders`), or, when everything that held it was run requests that ran with exit 0, proposed done through one check
order the inspector rules. `factory check` names each task stuck that way. A run request the console has claimed
(in `runs/running/`) holds its task until its verdict is written; one there for over 24 hours is named by `factory
check` as possibly left by a run that stopped short. A check order that cannot be written leaves its task held, named
on Health, and the pass goes on to the other tasks.

### The run form takes mail, answer and issue orders (K5)

`factory board run --task <task>` on a mail, answer or issue order names the task the run is for (it must exist);
without it the run is refused in one line, except the millwright's issue order, as before.

### The monitor in `factory up` and `status`, and time to start (K6)

`factory up` starts the collector when its session is gone; `factory status` names it with the heartbeat's age;
`factory down` leaves it running. `factory-monitor.sh` waits up to 120 s (was 8) for the collector to start.

### The alarm tells the truth (K7)

No alarm is raised on a stale heartbeat (the stop is K1's letter). The alarm's times carry their day and offset; a
stamp later than now is never printed, and a red Health line names the clock fault.

### Small (K8)

- **A planner session down with nothing filed** is started again after 15 minutes, three times at most, then Health and
  one letter; once its tries are spent the job lapses as a held job does. The two-hour wait stays for a session that
  is up and has filed nothing.
- **A retired agent's leftovers.** Health counts the letters waiting in a retired agent's mailbox and names
  `factory mail sweep --old-names --apply`, which files them to the vault. The install's plan says when a retired agent
  still has a table in `factory.toml`, with its letters and what to do.
- **The install's letters** say "no agent's file changed" for a release with no manifest, and name only manifests that
  exist.

### The test command (K9)

From the lead's kit items on the test command, folded into this release. In a factory only the mail pass changes
(the last item).

- **A piece is stopped for hanging, not for a slow machine.** A piece with a recorded time may take six times it, and
  never less than five minutes: a six-second piece that hangs is stopped in five minutes, a 500-second one is let run
  to 3,000. A class with no time of its own takes its file's. A piece with none recorded keeps the old 2,400 s;
  `--timeout` still gives every piece one limit. A piece that passes in more than twice its recorded time (and a
  minute or more) is printed slow, and in the result's `slow`; it still passes. CI names no limit any more.
- **The mod suite cannot hang.** Every listen in its tests goes through one helper that rejects on the server's error
  or after five seconds; every request gives up after five; a stub host's real timers never keep a test file alive.
  The suite runs `test/*.test.js` (93 tests), no longer its two helpers (counted 95).
- **A scratch folder too long is refused at the start.** Each piece's scratch folder is now TMPDIR plus 14 bytes
  (was 26), and a TMPDIR longer than 53 bytes is refused in one line with the numbers: a Unix socket path holds 107,
  and the longest a test makes under its folder (monitor's tmux test, its socket name now `fm-XXXXXX`) is 40.
- **The fence suite does not depend on where scratch is.** Its sandbox is made in `/tmp`, where its controls expect
  it, whatever TMPDIR says. The fence is not changed.
- **The day, cheaper where it can be.** The watcher's mail pass lists the tmux sessions once a pass instead of asking
  about each agent (a day class spent 36 s of its 523 there). It already kept each answer for the pass, so nothing it
  decides changes. The loop still asks live, because it asks again after it starts or clears a session.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| Restarts of a stopped collector | `bin/monitorwatch.py` `RESTARTS_PER_HOUR` | 3 an hour |
| Time a started collector has before it is judged | `bin/monitorwatch.py` `START_SECONDS`; `monitor/tools/factory-monitor.sh` | 120 s |
| A heartbeat stale, the alarm and the restart | `bin/fleetfresh.py` `LANES_STALE_SECONDS` | 5 minutes |
| The order read under the collector's lock | `monitor/collector/history_store.py` `ORDER_WAIT` | 1 s |
| An agent read by its pane: quiet for | `bin/theloop.py` `PANE_QUIET_SECONDS` | 120 s |
| Told after an order ends | `[board] told_minutes` | 10 minutes |
| A planner down with nothing filed: started again after | `[floor] planner_restart_minutes` | 15 minutes |
| ... and how many times | `[floor] planner_restarts` | 3 |
| A run on a mail, answer or issue order with no `--task` | `bin/board.py` `request_run` | refused |
| `factory down` and the monitor | `bin/factory-up` | left running |
| A claimed run request named by `factory check` as maybe left | `bin/heldtasks.py` `LEFT_HOURS` | over 24 h in `runs/running/` |
| A piece's limit, with a recorded time | `run_tests.py` `FACTOR`, `FLOOR` | 6 times it, at least 300 s |
| ... with none recorded | `run_tests.py` `LIMIT` (`SERIAL_LIMIT` under `--serial`) | 2,400 s (10,800 s) |
| A piece reported slow | `run_tests.py` `SLOW_FACTOR`, `SLOW_MIN` | over 2 times its recorded time, and 60 s |
| The longest TMPDIR a run allows | `run_tests.py` `TMPDIR_MAX` (`SOCKET_BYTES` less `RUNNER_ADDS` and `TESTS_ADD`) | 53 bytes |
| CI's limit a piece | `.github/workflows/ci.yml` | none named: each piece its own |
| The mod suite's files | `run_tests.py` `SUITES`; `CLAUDE.md` | `test/*.test.js` |

### Upgrading

`factory apply kit v20.2`, then restart the watcher and the monitor. The install's catch-up releases held tasks with no
order once; run again it changes nothing. On a running factory nothing open is stopped: an order already ended is
counted from the install, so its ten minutes run from then; nothing is restarted or alarmed while the install's window
is open; and the owner's mailbox gets at most one letter per monitor stop.

## v20.1

**v20.1: small, after v20.** From claude_code_dev's V20.1 brief (package 23), the findings ruled not to block v20
(R-1 to R-8). **No agent's file changed, and no `upgrades/` entry:** the install of v20.1 copies no file into an
agent's folder and opens no window. Nothing to set, unless the owner's name is not a mailbox name and its letters are in
the old folder (Upgrading, step 1). Three changes reach a running factory: the watcher's reads (K4), which
give the same answers; the owner's letter sender (K3), which changes no one's permission; and, from the first review,
a stop at config load when the owner's mailbox is another box or its letters would be left in an old folder.

### The test command never reads as passed when nothing passed (K1)

- **Nothing selected fails, and says so (exit 2):** no piece planned; a `--file` that matches no test file (each one
  named); `--failed` when the last result failed nothing, or when it says it is still running. A suite that ran 0 tests
  is a failure of its own ("<suite> ran 0 tests").
- **The node suites are held:** the plan stops (exit 1) on a folder whose glob matches no file, or that holds a
  `*.test.*` file the command would not run, at any depth.
- **`--failed` after `--serial`** maps `<suite>:whole` to all of that suite's pieces.
- **The result file is never stale.** A running marker is written before planning; a refusal writes its result; the top
  level gives `state` (running, finished, interrupted, refused), `started`, `finished`, `exit_code`, `passed`, the
  selection (suites, files, `--failed`, `--serial`) and `skips_fail`. A killed run leaves a file that says running, and
  `--failed` refuses to read it as a result. The commit is never "unknown" without git's reason. The printout ends
  "passed: yes" or "passed: no".
- **The fence's count** is read only from its own last line.

### `bin/tests` run once (K2)

`tests/test_bin.py` loaded every `bin/tests` file by path, from when `discover -s tests` was the kit's one command.
Package 22 gave `bin/tests` a suite of its own, so a full run ran all of it twice, the simulated day included. Nothing
depended on the kit suite's copy: it is gone, CLAUDE.md and `tests/README.md` give `python3 -m unittest discover -s
bin/tests`, and `tests/durations.json` drops the 202 `kit:bin/` entries. `tests/test_run_tests.py` now checks that no
test file runs in two suites. Totals of tests run in a full run: before, kit 3,361 and bin 2,409 (the kit's count held
bin's 2,409 again); after, at this head, kit 1,003 and bin 2,426, each `bin/tests` test once (the new tests and the first review's included; the fence's suite still runs twice, by its own command and from `tests/test_hooks.py`). All six suites now run 8,375 tests (8,373 passed, 2 skipped) where package 22's closing runs counted 10,653, and the whole run takes 943 seconds at 4 workers here where it took 1,695 to 1,842. CI's allowed skips were re-read: none names a halt test, a v19.7 guard or an
MCP-log test that must run (K6 narrows the two that were wider).

### A user name with a hyphen (K3)

From the owner's server: 7 kit tests failed when the operating system's user name had a hyphen ("is not a stem"). An
owner's letter is signed by the factory's `[owner] mailbox`; where it is unset, the owner's name in lowercase, and
where that is not a stem (lowercase letters, digits and `_`), the name stemmed by one function (`mailnames.stem`:
`ci-runner` gives `ci_runner`). A mailbox set by hand that is not a stem stops the letter with one line naming
`[owner] mailbox` and a stem that would do, never a traceback. `factory init` proposes a stem and accepts only one.
Who may run an owner's command is unchanged: the operating system's user. Tested with hyphenated, dotted and
capitalised names (`tests/test_v20_1_owner_name.py`).

### The watcher reads each order once a look (K4, `OPEN.md` Q33)

`floor.task_state` and `floor.task_orders`, and every other caller that needs no order, read the record's bookkeeping
alone (`floor.own`). 28 of the 38 lock sites in `floor.py` are light (`Locked(..., orders=False)`): they read no order
into their data, but since the first review (finding 4) they confirm every order file reads, opening only one whose
size, time or inode changed since this process last read it; one that would change an order refuses and writes
nothing. A pending write is still retried. On the day's fixture, with the code as it is, two watcher turns open 2,880
order files where they opened 33,002 (per turn 1,169 and 1,711, where they were 6,669 and 26,333) and stat 1,954 (910
and 1,044), and `floor.read` runs 7 times where it ran 1,184; the two turns take 2.15 and 1.55 seconds where a turn
took about 2.6. The bound is a test (`ORDER_READS_A_TURN = 2500` opens for the two turns), and so is a write between two
calls being seen. The day's 24 tests pass unchanged. The longest piece, a day class, run alone at 4 workers here, as K4
first shipped (before the first review's check): 344 to 347 seconds where it took 596 to 609 (main's code, the same
command); in the full run at this head, at 4 workers, the three day classes took 344.8 to 345.3 seconds, the longest pieces.

### The tags and the carried releases (K5)

- **v20's upgrading step 3** names each tag's commit, says `v19.5` and `v19.6` were first made on `5c726d2` and are
  moved, gives the owner's `git tag -f` and `git push --force` lines, and says the factory's checkout needs
  `git -C <kit> fetch --tags --force`: a plain fetch rejects a moved tag and keeps the old one.
- **The plan's carries line** prints the carrying manifest's whole list, so a walk without the `v19.7` tag still reads
  "upgrades/v20.toml carries v19.1, v19.2, v19.3, v19.4, v19.7". The plan's letter line and the vault's one letter list
  every release the install brings; a release no tag walked is marked "(carried by v20)", its line read from its
  carrier's CHANGELOG. What is installed is unchanged. `installs.jsonl` and `applied.json` still list the walk.

### Small (K6)

- **The fence:** a command that defines a function or an alias named `cat`, anywhere outside a message's body, gets
  no commit-message exemption, since the here-document then goes to what that `cat` runs; a `<<-` message, its
  delimiter indented by tabs, is exempt as `<<` is. `bash_scan.py` is unchanged, so its pin is too. A `cat` defined
  in a file the command sources is past what the fence reads, as the disguised-code limit already says.
- **The way back across v19.7** is tested with each of v19.7's nine copied files holding older text before the
  install, so a way back that took away what the install added but left changed files would fail it (it did, on a
  restore broken that way; the old test passed it).
- **CI's allowed skips:** `test_v19_7_*` and `*_v20_mcp_log.*` named whole files, so `test_v19_7_step2.TheGuard`,
  `test_v19_7_release` and `test_v20_ci_mcp_log` could have skipped unseen. Each is now the classes that skip there
  (nine for the history, two for the MCP log), found by running those files in a shallow clone with no `mcp`;
  `tests/test_v20_1_release.py` holds both lists.

### The first review (pull request 51)

- **Every selected suite runs a test and passes one** (finding 1, blocking; finding 2, ruled). A suite whose discover
  finds nothing fails the run beside a suite that has tests ("kit ran 0 tests"), judged on the suites as selected
  before `--file` and `--failed` narrow the pieces, so a narrowed run still passes. A suite whose every test skipped
  fails ("kit passed no test (2 skipped)"), with `--skips-fail` or without.
- **The old pass stays in the result file in two cases only** (finding 3). A refused argument (`--suite kits`) writes
  a `refused` result; `--help` writes none. The signal handler is set first and the running marker written before
  `git` runs, so a SIGTERM while the commit is read leaves `running` or `interrupted`. What remains: a signal in about
  the first tenth of a second, before the command has set its handler and written its marker; and a `--json` path that
  cannot be written. The exit code is honest in both, and the second ends in a traceback (carried to the next
  release, as are the review's other smalls).
- **A light lock still stops on an unreadable record** (finding 4). `Locked(..., orders=False)` confirms each order
  file reads before its body runs (`board.orders_readable`), opening only a file whose size, time or inode changed
  since this process last read it, and raises `Unreadable` as every lock did on v20; the floor's file is unchanged.
  `board.order_ids` lists the top of the orders folder, as `floor_orders` does (finding 5's tidy).
- **The same answers, shown** (finding 5). Two turns of the day from one installed fixture, run with every lock forced
  to read the orders as v20 did and as shipped, give the same returns, letters, floor file and record files
  (`TheSameAnswers`, which a planted difference fails).
- **The fence** (finding 6). A here-document is a commit's message, and exempt from the halt rule, only when `git`
  starts a command and the scan holds a `git ... commit`; none is exempt when the text outside the bodies holds eval,
  source, `.`, hash, enable, alias, a PATH assignment or any function definition (K6's cat-only check widened).
  `bash_scan.py` is unchanged, so its pin is too. **What it does not refuse:** the words are matched against the
  command as typed, and bash removes quotes and backslashes first, so `e\val` or `"ev""al"` defining a `git` function,
  `h\ash -p <python> cat`, `export GIT_EDITOR=python3` (or `EDITOR`, `VISUAL`) with `git commit -e -F -`, `PATH` set by
  `read`, `printf -v` or a quoted `export`, `BASH_CMDS[cat]` set by `printf -v` or `declare`, and `\.` or `"."` sourcing
  a substitution all keep the exemption, and bash then runs the message. Each is code disguised past the fence. The
  guard behind it holds: the resume command refuses an agent's session itself. The second review carries the rest to
  the next release, where the exemption changes shape: it holds only when every command outside the bodies is on a
  short list.
- **The owner's mailbox at config load** (finding 7). One line and a stop when it is an agent's mailbox, the issues
  box, the broadcast box or the runs box; and, with it unset, when the owner's name lowercased has a folder in the
  mail folder and the stemmed name has none: the line names the rename. Every hook and command that reads the settings
  then fails closed, the install of v20.1 included (Upgrading, step 1). A factory whose name is already a stem is
  unchanged.
- **Small** (finding 8). `--file` on a node test file says node files are not selectable; `test_run_tests` names
  `tests/test_hooks.py` as the one file that runs another suite (the fence's); a test docstring in `bin/tests` names
  the pull request by number alone; v20's step 3 pushes the tags as `refs/tags/<tag>`, and a test confirms in git that
  each named commit is its release's merge (skipped in CI's shallow tests job, which allows that skip by name; the
  history job, with every commit, runs it and is red on a skip).

### Defaults one edit can undo

- **K1:** nothing selected exits 2; a suite with 0 tests run fails the run; the plan stops on a node folder with a
  test file it would not run; the root refusal writes no result file (as root nothing is written). From the first
  review: every selected suite is judged on the suites as selected, and one that passed no test fails the run under
  `--skips-fail` too; a refused argument writes a `refused` result. From the second review: a suite that failed as a
  suite is listed in the result (`suites_failed`) and `--failed` picks it again whole.
- **K3:** the owner's letter sender is `[owner] mailbox`, defaulting to the owner's name stemmed where the lowercase
  name is not a stem. An owner whose name is not a stem and who set no mailbox now has the stem as its mailbox and its
  mail folder's name (before, such a factory failed at its first letter). From the first review: an owner's mailbox
  that is another box, or (unset) an old lowercased folder with no stemmed one, stops the config's load.
- **K4:** `ORDER_READS_A_TURN = 2500` in its test. From the first review: a light lock confirms the order files read,
  keyed by each file's size, time and inode.
- **K5:** the vault's one letter, and the plan's letter line, list every release the install brings, a carried one
  marked "(carried by v20)".
- **K6 and the first review:** the words outside a message's body that end its exemption (`NO_EXEMPTION_RE`), and
  `git` first in its command.

### The second review (pull request 51)

- **A suite that failed as a suite fails again under `--failed`** (finding 1). A suite that passed no test, or ran 0
  tests, failed the run while its pieces read ok, so `--failed` picked nothing of it and the next run passed. The
  result file now lists it (`suites_failed`); `--failed` picks it whole and judges it again, with and without
  `--serial`.
- **The release text** (finding 2): K4's figures are the code's as it is; the two cases where the old pass stays are
  named; the fence says what it does not refuse; Upgrading has the owner-name step; `tests/README.md` says the fence's
  suite runs twice in a full run.
- **Carried to the next release** (the review's ruling): the fence's exemption as a short list of commands (finding
  3), the light lock's key gaining the change time and mode, `reserve_number` and one rule for listing the orders
  (finding 4), a hand-set owner's mailbox checked at load and the frozen box reserved (finding 5), and the smalls
  (finding 6). None makes a running factory worse than v20, and none can turn a full run green wrongly.

### Upgrading

1. **Before the install, only if the owner's name is not a mailbox name** (lowercase letters, digits and `_`; the
   first factory's is one): with `[owner] mailbox` unset and the owner's letters in the folder named for the name
   lowercased (`mail/jane doe`), rename that folder to the stem (`mail/jane_doe`), or set `[owner] mailbox` to the
   folder's name if it is a stem. Otherwise v20.1 reads no settings: the install refuses before its plan, with the
   rename in one line and nothing written ("the factory's settings cannot be read (...); nothing was done"), and on
   a factory moved to v20.1 by other means every hook and command fails closed with that line until it is done.
2. `git -C <kit> fetch --tags --force`, then `factory apply kit v20.1` from v20: the plan names the one release and no
   window; answer `y`.
3. Restart the watcher's session (`factory down`, `factory up`) so it runs the new reads.

## v20

**v20: the release a factory installs, carrying v19.0 to v19.7.** From claude_code_dev's V20 brief, the last of the
series, and its addendum of 2026-12-05 (package 04), which adds v19.6 and v19.7 to what it carries. **v19.7 joined
with `main` (#50, merged as `0778d3f`) in package 19**, and its manifest is folded into `upgrades/v20.toml` (the
addendum's A2, package 21), so installing v20 depends on no tag but v20's. The catch-up walks v19.7 at rest and
mid-flight (A3), the way back is checked across it (A5), and the rehearsal reads its row (A4).
**It adds no feature.** It does for v19.1 to v19.7 what v19 did for v18.1 to v18.7:
- one walk and one window from v18 or v19.0;
- the install run on a toy factory shaped as the first one, at rest and mid-flight, and a day lived through the
  watcher's own `turn()`;
- a pass over the point releases read together;
- a throwaway factory to rehearse on;
- a way back from an install that stops part way;
- one upgrading list.

One feature joined it after 5559872 ("v20 without the halt"): **the owner's halt** (the addendum of 2026-12-10,
package 16), below.

### The releases it carries

- **v19.0:** agents run their own commands in their own sessions.
- **v19.1:** the board is one record of phases, goals, tasks and work orders, changed only by board commands, with a
  ranked job list for every agent.
- **v19.2:** one loop for every agent that works orders: a job list, one order a session, each ending a form, a clean
  session after.
- **v19.3:** a planner plans the board from the spec and keeps the list of what it could not plan; change orders are
  deltas; the vault keeps only the spec.
- **v19.4:** the inspector rules from what its subagents return, a merge is an order, and a trade keeps its
  repositories tidy.
- **v19.5:** the dashboard's eight screens show the new board.
- **v19.6:** the week is paced to its reset, subagents are limited and measured, effort is a setting, and Efficiency
  shows what each Opus seat costs.
- **v19.7:** each agent's rules are rewritten from the owner's signed table (`docs/build/v19.7/table.md`): a rule the
  code holds leaves the words, a rule gains its reason, a line that misdescribed the kit is corrected.

### One release, one walk, one window (K1)

`factory apply kit v20` takes a factory on v18 (17 releases) or on v19.0 (8) to v20:
- it converts the board once and opens one update window;
- agents are never started on a release in between;
- **`upgrades/v20.toml` is the one file for agents.** It carries v19.1 to v19.4 and v19.7: in a walk that holds v20,
  their manifests are not read, and a factory gets v19.7's files even when no tag names v19.7 (package 21, I-1). v19.5
  and v19.6 have none (v19.6's settings and subagent front matter are rendered at the install). It holds 66 changes by
  type, each marked with its point release (where v19.7 changed a file again, its words follow after "v19.7:"). It
  retires the orchestrator and names each crew repository's hooks (post-commit, post-merge, commit-msg). `factory
  verify` reads both back.
- **The walk fails closed.** The walk's releases come from the kit's tags. A release between the installed one and
  v20 that has an upgrade file in v20's tree, but whose manifest the walk does not read (no tag, or a tag on a commit
  without the file) and no manifest in the walk carries, stops the plan, the dry run and the real one, with one line
  naming the release and its tag; nothing has been written.

Before it changes anything, the plan lists, for this factory:
- each agent's new files;
- each order in flight and the status it becomes;
- each task that becomes a gap;
- the orchestrator's waiting letters;
- each repository whose hook path changes;
- the settings a point release retired or reads differently;
- each agent's first job after `factory up`.

A second `apply` of the installed release writes nothing, not even the install record. (`bin/tests/test_v20_install.py`)

### What the catch-up found (K2)

`bin/tests/day.py` builds the first factory's shape on real files and reads it through the kit's own readers:
- a vault, an orchestrator, an inspector, a millwright and six trades (two daemons, two of a memory kind);
- 21 repositories and an empty session prefix;
- letters waiting for the orchestrator, the owner and the millwright.

It has two states:
- **at rest:** nothing picked, no verdict awaited;
- **mid-flight:** seven orders across the stages, a verdict awaited, a question and a run request open, tasks done
  before the conversion, the owner's chores, and a letter in every mailbox.

On each, the test runs `apply kit v20`, `verify`, `down` and `up`. Then it lives a day through `fleetwatch.turn()`,
with every agent type played by a script that does what its charter says. Six tests a shape check the end of the day
(`bin/tests/test_v20_day.py`). The day found three faults:

- **The planner's `add order` was logged as the kit's.** The planner pass read a session that wrote only orders as
  "nothing filed": it parked the job and counted the session empty. Now `floor.issue` carries who issued the order, and
  the record's log names the planner. (`test_v20_day`, the planner told of its first job and not again)
- **The plan still gave the retired orchestrator work.** An order with no stage is now planned as the board takes it:
  new, opened on its trade's list at the kit's first pass. A claimed task with no order is now the planner's `order`
  gap. Each agent's first job is named as the kit gives it: a new order that opens; the vault's chore order before its
  mail; the planner's first job by its own list. (`test_v20_install`, the plan's lines)
- **A task of a goal that is not working said what was wrong and not what to do.** The finding now ends "-> the owner:
  open the goal once it is planned, `factory board set <goal> state=working`", naming each goal.
  (`test_v19_catchup.AfterInstall.test_8_the_accomplished_goal`, `test_v20_day`, every finding names what to do)

**Installed mid-week (the addendum's A3).** A third shape installs with 70 of its week used three days before the
reset, where a full week's line (61.7 with the defaults) would hold. The install takes that reading as the pace's
anchor, so the week's line runs from 82 (the reading and the lead) to the ceiling at the reset. Through the day's
`turn()` nothing holds: no hold is recorded, none is said, and every order open before the upgrade reaches an ending
or is held on a named link, as on the other two shapes. Without the anchor the same day holds from its first pass and
agents sit with work on their lists. (`test_v20_day.MidWeek`) The addendum's other case, the charters replaced under
open work, is the same day: its install walks v19.7 (package 21, I-5), so v19.7's charters replace each agent's under
the orders open at the upgrade, and every one still reaches an ending or a named hold.

### What reading them together found (K3)

- **Retired names were still named.** These still appeared:
  - the orchestrator in `factory`'s and the board's usage text and messages, `fleet-agent-new`'s usage, and the
    `send_letter` tool's description;
  - the readiness review in the `goal` tool's description;
  - "fresh starts" in the `agents` tool.

  A check now fails on any retired name over the charters, subagents, skills, method pages, the protocol, the README,
  both usage texts and the tools' descriptions (`tests/test_v20_names.py`). One page is held: `method/handoff.md`,
  retired with the note in v19.2, and its row in `method/README.md` stay exactly as v19.7 signed them (ruled
  2026-12-12), and the check holds the page to v19.7's signed hash. The page goes in a later release, with its rows
  in v19.7's table.
- **The board's usage text** gave the v19.1 shapes of `done`, `stuck`, `ask` and `wait`, and left out `withdraw` and
  `met`. It now gives each in the form it takes, and `factory`'s usage and the README's table list every command
  (`tests/test_v20_names.py`).
- **A setting of the wrong kind was taken,** such as `board.stopped_minutes = "ten"`, and failed only where it was
  read. Now
  `factory.toml` is refused when it is read, so every command refuses it, naming the setting and the kind it takes.
  Every setting the kit reads with a default is in `docs/build/factory.toml.md` under its table, with its default
  (`tests/test_v20_settings.py`). The one exception is `gate.threshold`: the usage gate falls back to 87 on a value it
  cannot take, so a typo there never stops every write.
- **Health's lines ran in the order found.** The floor's findings are now served most urgent first, each with its kind
  and tone:
  - red: an agent not working (no lanes, stopped, the planner down, a clear that did not take or is owed, the planner
    silent), and a board nothing can move;
  - amber: what waits on someone.

  Health places the red ones with the watcher's lines, near the top (`bin/tests/test_v20_health.py`,
  `monitor/tests/health_v20.test.js`).
- **Two notions of an agent's turn being over.** The loop read the lane: idle, with no subagent running. The watcher's
  other passes (the morning pass, the notices, the roll call) read no tool call for three minutes, which takes a long
  quiet call mid-turn as over. They also gave the millwright a lane from its pane alone. Now there is one notion,
  `fleetwatch.turn_over`, and the millwright's lane comes from `theloop.pane_lanes` for both
  (`bin/tests/test_v20_one_turn.py`).
- **One lock and one caller, confirmed.** The board's record is written under `board.locked` only; the floor's
  `orders.lock` guards its own file, is always taken first, and is never taken under the board's. The caller is
  `board.caller`, and the owner-shell check is `fleetlib.owner_shell_refusal`; no later release added another.
- **Caps:** the word count of every capped page is in the pull request; `tests/test_v20_names.py` checks each.

### A rehearsal on a throwaway factory (K4)

`<clone>/bin/factory rehearsal make [--dir D] [--prefix P] [--port N] [--release vN] [--no-start] [--yes]`, run by
the second clone's path (the `factory` on your PATH is the real factory's checkout, and v18 has no `rehearsal`), builds
a throwaway factory from the kit's sample project. Never run `install.sh` in the clone: it links the one `factory`
command to the clone, and every real agent would then run v20's commands on its v18 factory. It builds the factory:
- in its own folder (`~/factory-rehearsal`);
- with its own tmux prefix (`rehearsal-`) and monitor port (8776, and 8777 for the MCP server);
- on the cheapest model (haiku) for every agent and subagent, and for the planner's two jobs (`[planner]`
  `spec_model` and `orders_model`);
- with a board of one goal, two tasks and four orders;
- run from a second clone of the kit: each agent's start puts that clone's `bin/` first on its path, and `factory up`
  starts no agent whose Bash tool would find another `factory`. Claude Code builds that tool's shell as a login shell
  with your rc file sourced (`~/.bash_profile`, `~/.bash_login` or `~/.profile`, then `~/.bashrc`; `~/.zprofile`
  and `~/.zshrc` for zsh), after the path the kit sets, so a line in any of them that puts `~/.local/bin` first
  (what `install.sh` advises, and what Ubuntu's stock `~/.profile` does when the folder exists) would bring back the
  real factory's checkout. Make refuses it before it makes anything, names the file, and says how to change the
  line: add the folder only when the path lacks it, or at the end.
- with no monitor started: start the rehearsal's own from the clone,
  `FACTORY_TOML=<rehearsal>/factory/factory.toml <clone>/monitor/tools/factory-monitor.sh`, for the rows that need its
  screens.

It installs v20 and starts it. Before writing anything, it refuses any of these:
- a folder that is not empty;
- a prefix another rehearsal's marker names, in the folder beside this one or the default one;
- a prefix one of a registered factory's sessions begins with, or a slug or a port a registered factory uses;
- a port in use;
- tmux sessions already under its prefix.

`factory rehearsal remove [--apply]` lists, then removes, everything it made: its own sessions, by name, its folder,
its state and Claude project folders, and its registry entry. A make stopped before its settings were whole is
removed too: its folder only. Only the root-owned parts go through `sudo`. It refuses a folder
without its marker. `factory rehearsal read` reads the rows its records can answer.

| To see | Seen |
| --- | --- |
| A real `/clear` gives the monitor's lane a new session id | not seen |
| A turn that ends on an error or a usage limit reads idle on the lane | not seen |
| A line typed into a session mid-turn waits for the turn's end | not seen |
| One order goes picked, done, verdict, clear, next order, with no hand on it | not seen |
| A denial reaches the agent once, and a second makes the order stuck | not seen |
| A spec commit gives the planner one job and one start | not seen |
| The inspector rules without reading code in its own session | not seen |
| Each screen draws from the rehearsal's record | not seen |
| At the pace line a new order is not told or picked, a picked one runs to its verdict, and picking resumes without a hand on it | not seen |
| The probe records a start size for every subagent type, and Health names none as unmeasured | not seen |
| Each agent starts on v19.7's charter and reads its upgrade note once | not seen |

**None is seen yet:** this session has no machine to run Claude Code sessions on. Each row is the owner's to see
before installing on the first factory.
- `factory rehearsal read` answers seven rows from the rehearsal's records: the clear, the loop, the denial, the
  planner, the pace, the probe and v19.7's charter (the kit and halt rows, added later, are read too).
- The other four are the owner's to look at, and the command says what to look for.
- The pace row reads a new list in the pace's record (`pace.json`, `holds`: the last 50 starts and lifts, a lift by
  the week's reset included). It is seen when a hold picked no new order, an order picked before it reached its
  verdict, and a pick followed the lift with no owner's move on the board since the hold began.
- The probe row is seen when every subagent definition has a probe's start in the monitor's history and the monitor's
  own Health check names none unmeasured.
- The addendum's third row, v19.7's, is read since v19.7 merged in (package 19). It is seen when:
  - every agent's page imports this clone's charter for its type (the page's first line, as `factory verify` reads an
    import);
  - that charter is the one v19.7 signed (its hash in `docs/build/v19.7/files.sha256`);
  - and every agent has a session in the monitor's history.

  A page that imports another charter, or a charter v19.7 did not sign, is seen to fail, naming the agent. An agent
  with no session yet is named under "not seen". **No upgrade note reaches an agent:** `upgrades/v19.7.toml`'s lines
  go to the millwright and the owner. So the row says so when seen and reads no note; what the kit does about the note
  is open (OPEN.md, Q32).
- The clear is read from a new record, `<floor>/clears.jsonl`: one line for each clear the loop types and each it finds
  did not take.

(`bin/tests/test_v20_rehearsal.py`: the refusals, the removal leaving nothing and touching nothing else, and each row
from a sample record and "not seen" from an empty one.)

### A way back (K5)

**The restore point.** Once the owner says yes, before anything is written, the install keeps a restore point in
`way-back/` beside `factory.toml`. It holds:
- `factory.toml`, the factory's tools, each agent's `CLAUDE.md` and `.claude/`, and the vault if it is not a git
  repository;
- the vault's commit and its untracked files, the mail folders' listing, and each crew repository's hook path;
- the root-owned parts and the sessions up;
- the kit's commit.

**When an install stops part way,** at any step, its output names the one command that goes back:
`python3 <factory>/way-back/back.py --apply`. `back.py` stands alone, because the installer handed over to may be older
than the point. Run with no flag, it says what it would do. With the flag, it puts the factory back as it was:
- the files are restored and the vault's commits since the point are undone by a new commit; a vault page the owner
  had changed or removed and not committed comes back that way, uncommitted (found while testing the addendum's A5);
- the pace's record (`pace.json`, beside the meter), where an install crossing v19.6 takes its anchor, is restored or
  removed;
- every letter the mail did not have at the point moves to `way-back-letters-<date>/`, never deleted; the folders the
  install added go once empty; the hook paths are restored;
- the root-owned parts are restored with `sudo`; the machine's registry gets this factory's own entry back and keeps
  every other factory's as it is;
- the kit is checked out at the old release's tag, detached (the commit it was at when there is no tag), and its HEAD
  is read back.

It refuses while an agent's session is up ("factory down first"). The factory restored is on its old release and
installs again from it. A run again after a stop keeps the first point.

**After an install that finishes,** the point is kept until `factory verify` has passed on the new release. Then the
owner takes it away with `factory apply kit forget`, and `verify` says so. While a point from another release is kept,
a new release is refused, naming both commands.

The board's conversion and the vault's pages are inside the point, and nothing in the monitor's history is rewritten:
`factory ledger repair` stays a command the owner runs. (`bin/tests/test_v20_wayback.py`: the install killed after each
of its 18 steps, on the mid-flight shape; each ends back at the start, or names the command, which restores it. And,
from the addendum's A5: the way back from an install that crossed v19.6 leaves no pace record and no `effort:` in a
subagent definition, and each agent's settings as they were; from one that walked v19.7, its window worked and
`factory verify` passed, each agent's `CLAUDE.md`, every page its imports lead to, the kit's charter among them, and
every copied subagent and skill file are byte for byte as before the install (package 21, I-5).)

### The owner's rulings of 2026-12-05, built

The owner ruled on this pull request's rehearsal and install reviews on 2026-12-05. Each is built here, red first
(`bin/tests/test_v20_rulings48.py`, and the fence's `rulings_48_owner_only`).

1. **The rehearsal runs from a second clone of the kit.** `factory rehearsal make` refuses the checkout a registered
   factory runs on: the registry's `kit`, compared by real path, or a checkout inside a registered factory's folder.
   The refusal names the factory and says to clone the kit elsewhere and rehearse from that clone. Nothing is made.
2. **The way back after v20 work, with a list and an acceptance.**
   - An install that finishes stamps its end: `way-back/installed.json` keeps the mail's listing, the vault's
     commit and a digest of each vault page not committed, as they stood.
   - From then on, the dry run and the real run both list what going back loses since that end: each letter filed
     or moved; each vault page or board record changed, made or removed and not committed; each page or record
     committed since.
   - The list has a token, ten hex figures of its digest, so it changes when the list does. The dry run prints it.
     `--apply` goes back only with `--accept-loss <token>`. Without it, or with another, it refuses, prints the list
     and the token again, and changes nothing.
   - No letter is ever deleted. Before anything else, every letter the mail did not have at the point, those on the
     list and the install's own alike, moves under its mailbox's path to `way-back-letters-<date>/` beside
     `factory.toml`, outside the mailboxes (`-2`, `-3` when that folder exists).
   - A run that stopped part way stamped no end, so v20 work cannot be on a list: `--apply` alone goes back from it,
     as before. A list with nothing on it needs no token.
3. **The rehearsal and the way back join the commands an agent may not run.**
   - The machine's managed settings deny `factory rehearsal` and refuse it in their command hook, with the other
     owner's commands (`FACTORY_SUBCOMMANDS`).
   - A new fence rule, `OWNER_ONLY`, refuses for every agent type `factory rehearsal`, the rehearsal's own file
     (`rehearsal.py`), and any `way-back/back.py`. It reads them as the command word or as a script given to an
     interpreter (python, sh, bash, env and the like). Reading their text is not refused. `bash_scan.py` is
     unchanged, so its pin is too.
   - `rehearsal.py` run by its own file, and `back.py`, refuse a caller with Claude Code among its parents, as
     `factory rehearsal` already did. `back.py` carries its own standard-library copy of the parent walk, and fails
     closed when the parents cannot be read.
   - The charters' lists of commands an agent may not run gain the rehearsal and the way back in v19.7's step 2, as
     a row of its table; until then the fence refuses them and its refusal names the rule. Step 1 holds `agents/`,
     `method/` and `mail/` as they are (`docs/build/v19.7/frozen.sha256`), so no page changes here; the run console's
     list in `bin/fleetruns.py` names both.
4. **Reading every registered factory's `factory.toml`, read only, is accepted.** It was built; it is now pinned:
   `make` opens the registry and each factory's `factory.toml`, for reading, and nothing else of a real factory.
5. **`make` warns and asks.** Before it starts a session, it says the rehearsal spends the account's usage (the same
   weekly and five-hour limits as every factory on it), shows the usage gate's state and the pace line, and asks.
   - `--yes` skips the question; `--no-start` makes it without a session.
   - Anything but `y` makes it and starts nothing, and says how to start it.
   - With no terminal and no `--yes`, it refuses before anything is made.
   - The dry run says the same.
6. **One install letter.** An install to v20 or later files one letter to the vault, `factory upgrade v20`, not one
   per walked release. It lists each release walked, its `factory:` line for the decision note, and where its notes
   are (the kit's `CHANGELOG.md`, under its heading). A run stopped before the letter files it once when run again.
   A walk to a release before v20 keeps one letter a release. **This is claude_code_dev's pick, not a default put to
   the owner: the owner can reverse it** (one edit: `fleetkit.ONE_LETTER`).
7. **An in-flight order the kit cannot place restarts as new on its own trade, named in the plan: accepted as
   built.** (`floor.place` and the plan's line for it are unchanged.)

### Found merging #49 (with #46's and #47's second reviews), each red first

1. **Verdicts wait their turn.** The second review of #46 tells the inspector the top of its job list in rank, and
   in the reported group the rank was the task's priority. With the trades reporting all day, a verdict on a
   low-priority task never reached the top: the simulated day ended with two orders in flight at the install still
   reported. The job list now puts reported orders in one group, linked or free, by how long they have waited, then
   by number; every other group keeps task priority. `method/board.md` gives no order within the reported group, so
   no page changes. (`test_v20_merge49`: 1 of 2 red, then the linked case 1 of 4; the day mid-flight and mid-week,
   1 of 9 each.)
2. **Health's "merge wait" has a place** in its order of findings, after a budget and before housekeeping, and is not
   red. (`test_v20_health.Order` and `test_v20_merge49`: 2 red.)

### Fixed on the way: the second review of #48 (package 10), each red first

`bin/tests/test_v20_review48_second.py`, run as `kit`: each class red on the code before it, with its count.

**The rehearsal half, blocking:**
1. **A factory with an empty session prefix, the first factory's shape, made every `--prefix` refused:** an empty
   prefix begins every name. A rehearsal is now refused only when one of that factory's own sessions (its agents, the
   watcher, the clean starts, the MCP server, the monitor) begins with the rehearsal's prefix, and the refusal names
   them. (`EmptyPrefix`: 2 of 2 red.)
2. **The rehearsal's agents ran the real factory's checkout:** a session took the tmux server's `PATH`, where
   `factory` is the checkout `install.sh` linked. Now:
   - each agent's command puts its own kit's `bin/` first on its `PATH` (`OwnKitFirst`: 1 red);
   - make's "made, not started" line names the clone's own `factory` by its path (`NotStartedLine`: 1 red);
   - `factory apply kit` refuses to move a checkout another registered factory runs on at another release, naming it
     (`AnotherFactorysCheckout`: 1 of 3 red; its own checkout and the same release are let through).

**The rehearsal half, not blocking:**
3. **The way back deleted mail.** With no end stamped, every letter the point did not have was deleted, unlisted. No
   mail file is deleted now: every one moves to `way-back-letters-<date>/`, the install's own included, and the plan
   names each. (`MailNeverDeleted`: 3 of 3 red. `test_v20_wayback`'s state leaves the kept folder out.)
4. **The way back's list.**
   - It names each crew repository's commits since the install, by repository: they stay, but their orders go back
     on the board and are worked again.
   - It leaves out an agent's `.claude/` inside the vault, which the point puts back: the window's own edits.
   - A run again after one that stopped at `sudo` lists from the way back's own vault commit, not from the install.
   (`LossList`: 3 of 3 red. `test_v20_rulings48.Loss` now picks a page outside `.claude/`.)
5. **The kit goes back to the old release's tag,** detached, wherever a branch went since; the commit it was at when
   there is no tag. HEAD is read back, and the last line names it. (`KitBackToItsTag`: 1 red.)
6. **Make's plan says the machine-wide part:** with the machine's dispatch folder, the rehearsal's install makes the
   dispatcher and managed settings v20's for every factory on it, and remove does not put them back.
   (`MakesPlanSaysMachineWide`: 2 red.)
7. **`rehearsal.main()` imported checks its caller** itself, not only when run as a file. (`MainChecksItsCaller`: 1
   red.)
8. **The earlier items still open:**
   - N2: the planner's two job models are haiku in a rehearsal (`PlannerJobsCheapest`: 1 red);
   - N3: the denial row reads "seen to fail" when an order went back past the bound (`DenialRow`: 1 of 2 red);
   - N5: a make stopped before its settings is removed;
   - N6: remove stops the rehearsal's own sessions, by name;
   - N7: remove refuses a marker naming settings outside its folder (`RemoveEdges`: 3 of 3 red);
   - N8: the way back keeps the registry entries of factories registered since (`RegistryKeepsOthers`: 2 of 2 red).
     When the install made the registry and its folder, they stay while another factory is in it: the registry with
     only the others' entries, the install's dispatcher gone, and the plan says so. With nobody else in it, the folder
     goes as before (my default, which one edit undoes; a further 1 of 3 red).
   - N12: this entry's statements on haiku, the kit's checkout and the monitor's session; `CLEAR_SESSION_SECONDS`
     in the defaults; `clears.jsonl` in `docs/build/factory.toml.md`.

**The install half:**
- **2. The pace's anchor at the install is said.** "This week's line runs from N at the install to C at the reset."
  With no weekly reading, or one older than `gate.hold_seconds`, the install says so and takes no anchor. The watcher
  takes it at its first fresh reading, and until then the pace holds nothing. That is the default put to the owner:
  nothing is held, and the factory is not refused. (`InstallAnchor`: 3 of 3 red.)
- **Optional 3,** a mid-week day whose meter rises until a hold, is not built.

**Two factories on one checkout** now upgrade from separate clones: `apply kit` from a shared checkout refuses while
the other factory is at another release.

### Fixed on the way: the third review of #48 (package 11), each red first

`bin/tests/test_v20_review48_third.py`, run as `kit`: 11 of its 14 tests red on the code before it.

1. **(blocking) A rehearsal's agents could still run the real factory's `factory`.** Each agent's start puts its own
   kit's `bin/` first on its path, but Claude Code runs the agent's Bash commands in a shell it rebuilds from the
   owner's rc file (`~/.bashrc`; `~/.zshrc` for zsh), after that path. A line there that puts `~/.local/bin` first,
   which is what `install.sh` advises, brought back the link `install.sh` made: the real factory's v18 checkout, with
   no `board`, and nothing said so. Now `bin/own_factory.py` asks the owner's shell, built both ways that shell may
   be (the rc file sourced, and the shell run interactive), which `factory` it finds with the kit's `bin/` first.
   - `factory up` starts no agent unless both find this kit's own file. Otherwise it says why: the rc file, what it
     found and how to change the line. An alias or a function, no `factory`, or a shell that ends or takes over
     20 s before it answers refuses too (fails closed). It asks once a run. (`UpRefuses`: 1 of 2 red; a guarded line
     starts the agent.)
   - `factory rehearsal make` asks the same before it makes anything, when it is to start the rehearsal; with
     `--no-start` it makes the factory and `up` asks later. (`MakeAsksFirst`: 1 of 2 red.)
   - What it finds, case by case (`Problem`: 7 of 7 red, no module): no rc file, a guarded line and an appended line
     find this kit; install.sh's line, the same line after Ubuntu's "interactive only" guard, an alias and an rc that
     ends the shell are each refused, naming the rc file.
   - This is a check before the start, not a change to the agent's shell: an rc file edited while the factory runs is
     read at the next start. It applies to every factory. A real factory's own checkout is the one its rc file's
     `~/.local/bin` link names, so the check passes there, except for an alias or function named `factory`.
   - The fourth review corrected this: the tool's shell is a login shell, not an interactive one (next section).
2. **The bare command in this entry** was v18's `factory`. The rehearsal's section now names `<clone>/bin/factory`,
   and says never to run `install.sh` in the clone.
3. **The rehearsal's monitor** is not started by make or up. The section says to start it from the clone, with the
   rehearsal's `FACTORY_TOML`.
4. **Two rehearsals with one prefix.** A rehearsal made with `--no-start` is neither registered nor running, so a
   second make with its prefix was let through. Make now refuses a prefix, or a nesting one, that another
   rehearsal's marker names, in the folder beside this one or the default folder. (`MakeAsksFirst`: 1 of 2 red.)
5. **`--dispatch-dir`** is the tests' own and is no longer in make's usage; make still reads it.
   (`MakeAsksFirst`: 1 red.)

Ruled 2026-12-05 and unchanged: the rehearsal's gate reads its own empty meter (ruling 5). The registry the install
made is kept while another factory is in it (N8, my default). Ruled 2026-12-08: `[gate]` settings shorten the pace
row's wait (A4), built in the fifth review below.

### Fixed on the way: the second review of #49 (package 11), each red first

Pull request 49 (v19.6) merged before this review was built, so it is built here, on the next branch up.

**The owner's decisions (accepted 2026-12-05), gate half** (`bin/tests/test_v20_review49_second.py`, run as `kit`;
10 of its 12 tests red on the code before it):
1. **In a pace hold, an answer order and an order made from the owner's own letter go on.** `theloop.goes_on` lets
   through a question order and any order marked `owner`. A mail order is marked `owner` when its letter's `From:` is
   the owner's mailbox. That is the owner's own letters only, not a design session's (`claude_*`). An order made
   before this release has no mark and waits as before. (`OwnerDecisions` and `AnswerInAHold`: 2 red.)
2. **A five-hour shut is one letter to the owner, not one from every working agent.**
   - For a shut by any limit but the week, the fence's text now tells the agent to write nothing, no letter, and
     end its turn.
   - The watcher writes the owner one letter from `factory`, once for each shut: the limit and its window's reset,
     recorded as `shut_letter` in the watch log. It names the reading, the reset and the orders picked when it shut.
   - The week's shut is unchanged: each agent writes its own one letter.
   - (4 red: the text, the watcher's letter, a second window's letter and the weekly case's none.)
3. **Effort:** the `medium` default now cites the CLI's model configuration page (v19.6's entry, Effort).

**The gate half's new findings:**
1. **An agent told before a hold was named "told of X, nothing picked: on Health"** in the pass the hold lifted. A tell
   the hold withholds now drops the agent's told time and session, so the clock starts from the lift's new tell.
   (`LiftNotNamed`: 1 red.)
3. **A week that did not read dropped a valid five-hour window,** and the gate stayed open on the old reading. Each
   window is now judged alone, the week's too. The status line prints `week ??`, and the stored week is kept until
   its reset. (`BadWeekKeepsTheRest`: 1 red.)
4. **The `owner_reserve` refusal said the reserve "is under" the threshold** when it is over it. It now says "must be
   under". (`Words`: 1 red.)
5. **The probe's "hooks off".** v19.6's line said the probe session ran with the write fence off. The CLI's hooks
   page says `disableAllHooks` outside managed settings cannot turn off managed hooks, so the fence and the fleet
   commands' refusal stay on, and judge the probe session as the agent. The line is corrected; nothing in the probe
   changes.
6. **A line at 0** holds nothing only at a reading of 0. `docs/build/factory.toml.md` now says what no lead does at 1
   and 3 points.
7. **Each probe row carries its own session's time,** not the run's start. (`ProbeRowTime`: 1 red.)

**The figures half's new findings** (`monitor/tests/test_v19_6_review49_figures.py` and `work_opus.test.js`; each red
first, with Python 1 and node 1 red where both apply):
1. **A seat partly on Opus names its Opus part:** "the planner's spec and phase jobs 15% (16k: 13.5k on Opus, its
   subagents on Haiku and Sonnet)". It says "the rest on ..." when part of the seat's own session ran off Opus. Each
   seat in the work document carries `opus` and `rest_subagents`.
2. **The owner's own planner session** (no kit job) has a lane of its own. It no longer raises "the planner's model
   moved" against the orders jobs; a move between two of the owner's sessions still does.
3. **A subagent's model takes `subagent_models` from the factory.toml the collector read at its start;** trials are
   read live. After changing `subagent_models`, for any type, restart the monitor, as for effort.
4. **The tests/code line says "a partial estimate"** when an order it sums was not read across. Each kind carries
   `partial`.
5. **"Days the ledger holds incomplete" and Subagents by day say "could not be read: ..."** when the store fails, not
   "none". The work document carries `spend.subagent_days_unavailable`.
6. **From when subagent models are right:** from this install on. Rows written before it keep their parent's model,
   unmarked. A week that spans the install mixes them, and Efficiency's timeline shows one "model change" mark per
   subagent (for example "vault.mail-clerk: Opus → Haiku"). Read the seats from the first full week after the install.
7. **A definition's model named as a full id** (`claude-opus-4-5`) or a quoted alias (`"haiku"`) is recorded as its
   family, as the mod's label gives it. A value naming none is the parent's.
8. **`SampleFigures` runs on a direct run** of its file.

Not ruled, taken by default: a bad `[gate]` value fails every agent closed at once (the kit's convention); "Its tokens on an
order" stands for the brief's "tokens of the orders they served"; a moved model shows a family move only.

### Fixed on the way: the fourth review of #48 (package 12), each red first

Two halves, each red first and run as `kit`:
- the v19.6 follow-ups, in `bin/tests/test_v20_review48_fourth_gate.py` (7 of its 9 tests red on the code before
  it);
- the rehearsal, in `bin/tests/test_v20_review48_fourth_rehearsal.py` (11 of its 13 red).

**The v19.6 follow-ups:**
1. **(blocking) The owner's mark came from the letter's `From:` line,** which anyone writing a letter sets. A mail
   order is now marked `owner` only when the letter's name (`mailnames.parse`, the sender the protocol puts in the
   file name) is the owner's mailbox. A letter whose `From:` says the owner and whose name does not waits in a hold.
   (`OwnerByName`: 2 of 3 red.) A run letter the kit files for the owner is named for the owner, so it is marked and goes
   on in a hold, as before.
2. **(blocking) The hold cleared an agent's told clock on every pass** it withheld a list, so an agent told before a
   hold, and still not picking after it, was never named on Health. The clock is cleared only on the pass a hold
   first withholds that list; a pass withholding the same list keeps it. (`HoldKeepsTheClock`: 1 of 2 red.)
3. **The shut letter past the day's ceiling was never sent,** and was recorded as sent, so no later pass tried
   again. It is now written past `watch.reports_per_day` (it is one a shut), still counted toward the day's letters,
   and recorded only once written. (`ShutLetter`: 2 red.)
4. **The shut letter's words.** It said the agents' letters were refused too; they are not. When the week is also
   over the threshold, it now says so and when the week resets, since the work does not go on at the five-hour
   reset. (`ShutLetter`: 2 red.)
5. **The table's recount ignores hashes** (noted only): nothing changes.

**The rehearsal:**
1. **(blocking) The agent's Bash shell is a login shell.** Claude Code builds it with `-l` and sources the rc file,
   so `~/.bash_profile`, `~/.bash_login` or `~/.profile` runs too, even with no rc file at all. Ubuntu's stock
   `~/.profile` puts `~/.local/bin` first whenever that folder exists. `own_factory` now asks a login shell with the
   rc file sourced, always, and a plain shell with the rc file sourced when there is one. A refusal names the login
   file and the rc file, and gives the owner's own check:
   `PATH=<clone>/bin:$PATH bash -l -c '. ~/.bashrc; command -v factory'`.
   (`LoginShell`: 5 of 7 red, including the stock `/etc/skel/.profile`, skipped on a machine without one.)
2. **Which kit each agent actually ran.** The rehearsal's checklist now has a first row:
   - Each agent's first `factory` command in its own session writes, once, the kit that ran it (its folder and `git
     describe`) to `<floor>/kitseen.json` (`bin/kitseen.py`). A kit before v20 writes nothing.
   - The row is seen only when every agent ran this clone. It is seen to fail naming each agent and the kit it ran,
     and not seen naming the agents with no note.
   - `rehearsal read` says "This rehearsal has not exercised v20" whenever the row is not seen.
   - (`KitRow`: 5 of 5 red, no module.)
3. **A restart `factory up` refused was silent.** The floor's restart ignored factory-up's exit code and its words.
   A refused start is now a red Health finding ("start refused", after "stopped"), naming the agent and the reason,
   until a start goes through. (`StartRefused`: 1 red.)
4. **A line only an interactive shell reaches** (after Ubuntu's `case $- in *i*` guard) was refused, but the
   tool's shell is not interactive. It is no longer refused (`LoginShell`: 1 red, counted above). The third
   review's test of it now holds the reverse.
5. **An alias or function named `factory`** is still refused. The check expands aliases as an interactive shell
   would, so a real factory whose rc file defines one is refused too, and says so. That is the one case where the
   check fails on a real factory's own checkout.
6. **The prefix check sees only the folder beside this one and the default folder.** A `--no-start` rehearsal made
   somewhere else is let through. Left as it is: finding the rest would mean writing a list to the home folder or to
   the dispatch folder, which the rehearsal does not touch. The owner gives each rehearsal its own `--prefix` when
   making one outside those two folders.

Ruled 2026-12-08, from the follow-ups report:
- with `gate.owner_reserve` above 0, the owner's own orders go on up to `gate.threshold`, into the reserve, as built;
- the shut letter does not count toward the day's ceiling: built in the fifth review, below;
- run letters the kit files for the owner go on in a hold, as built.

### Fixed on the way: the fifth review of #48 (package 14), each red first

Built to the rulings of 2026-12-08 (evening). Tests in `bin/tests/test_v20_review48_fifth.py` (14 of its 16 red on
the code before it) and `hooks/read_fence/tests/test_vault_board_commands.py` (`VaultProvisional`: 1 red, 2 subtests),
run as `kit`.

1. **(blocking) The kit row proved one run of the clone, not the agent's shell** (ruling 1). An agent whose shell
   finds the real factory's `factory`, and which once ran the clone by its path, was noted as on the clone. Now every
   `factory` command's note (`bin/kitseen.py`) records, beside the kit that ran it, what a bare `factory` resolves to
   on that process's own PATH (`finds`). The row is seen only when every agent has a note and every note finds this
   clone's `bin/factory`. A note that finds anything else is kept and never overwritten; the row reads "seen to fail:
   <agent>'s shell finds <path>" (or "no `factory`"), and `rehearsal read` says the rehearsal has not exercised v20
   (from the sixth review on: it took "seen to fail" for seen before). An agent with no note, or only a note from
   before this review, is not seen. (`KitRowShell`: 6 of 6 red.)
2. **(blocking) A hold cleared the told clock when its withheld list changed** (ruling 2). It is now cleared only on
   the pass where nothing was withheld for that agent before and something is now; a changed list clears nothing.
   The "not told" line is still written on every change. (`ClockOnTransition`: 1 red.) The sixth review found the
   rule incomplete; it is corrected there.
3. **The pace row is reached within the hour** (ruling 3). `rehearsal make` writes `[gate] pace_lead = 1` and
   `pace_resume = 0.5` (`rehearsal.GATE_LEAD`, `GATE_RESUME`) into the rehearsal's own `factory.toml`, and nowhere
   else. The ceiling is left at its default, which departs from the ruling's "low ceiling": the rehearsal reads the
   account's meter, and a ceiling below the account's week, which make cannot know, would shut the rehearsal until the
   week's reset rather than hold it to its pace. Ruled 2026-12-10: accepted as built. (`RehearsalGate`: 1 red.)
4. **The shut letter is its own kind** (ruling 4): recorded as `shut_report`, which `watch.reports_per_day` does not
   count, so a day's other letters still go out after it. (`ShutNotCounted`: 2 red.)
5. **The owner's mark needs both** (ruling 5): the sender in the letter's file name and its `From:` line must be the
   owner's mailbox. A letter named for the owner from someone else waits in a hold. (`OwnerNameAndFrom`: 1 of 2 red.)
6. **The interactive-only guard** (ruling 6). The fourth review stopped refusing a PATH line only an interactive shell
   reaches, against the earlier ruling that it be refused. Ruled 2026-12-08: accepted, since the kit row (1) now
   proves what each agent's own shell finds and is the backstop. The earlier ruling is overridden.
7. **Two wordings** (ruling 7). The shut letter gives the week's reset with its day ("Monday 2026-12-14 at 08:00",
   `fleetwatch.day_clock_text`). The refusal names the file that holds the PATH line where it can tell
   (`own_factory.holder`: the first file the shell reads with a line setting PATH that names the folder, as written,
   from `$HOME` or `~`), and mentions `~/.bashrc` only when there is one, in its words and in the owner's check.
   (`Words`: 1 red; `RefusalNamesTheFile`: 2 of 3 red.)
8. **`factory check vault --provisional` was refused to the vault** (ruling 8), though a method page tells it to run
   it. The read hook now lets it through alone; a path, another option or a second command after it is still refused,
   and from the sixth review on so is `--json` with it. The scanner is unchanged, so its pin is too.
   (`VaultProvisional`: 1 red, 2 subtests.)

### Fixed on the way: the sixth review of #48 (package 15), each red first

Built to the rulings of 2026-12-10. Tests in `bin/tests/test_v20_review48_sixth.py` (7 of its 10 red on the code
before it; the other three are controls) and `hooks/read_fence/tests/test_vault_board_commands.py` (1 red, 2
subtests), run as `kit`.

1. **(blocking) The hold still lost the told clock of an order that goes on** (ruling 1). On the pass where an
   agent's withheld list went from empty to non-empty, the clock was cleared even when the owner's order, or an
   answer, had been told to that agent and its clock was running. That order is never told again, so a stopped agent
   holding the owner's letter was not named on Health for the rest of the hold. Now, on that transition, the clock is
   kept when an order that goes on has been told to that agent and its clock is running, and cleared otherwise. A
   tell the hold withheld still starts no clock, and the lift's tell still starts a new one. (`OnlyOwnerThenOrdinary`,
   `AfterNamed`, `EmptiesRefills`, `TwoHolds`: 4 red; `Shrinks` and `NoHold` controls.)
2. **`rehearsal read` said nothing of v20 when the kit row read "seen to fail"** (ruling 2): it tested the row's first
   word. It now tests the row's state (`rehearsal.kit_seen`). (`ReadSaysNotExercised`: 1 of 3 red.)
3. **`factory check vault --provisional --json` ran an ordinary check** with `--provisional` read as a path (ruling
   5). `--provisional` runs alone: `fleetcheck` and the read hook both refuse it with anything else, saying so.
   (`ProvisionalAlone`: 1 red, 2 subtests; `VaultProvisional`: 1 red, 2 subtests.)
4. **Starting over** (ruling 6): when the kit row is not seen, `rehearsal read` says to run `rehearsal remove --apply`
   and then `rehearsal make` again once the agents' shells find the clone, since a failing note is kept for the
   rehearsal's life. (Counted in 2.)

Ruled 2026-12-10 and left as they are (known limits):
- **The kit row reads "seen" when `factory` is a shell function or alias, or after a one-off
  `PATH=<clone>/bin:$PATH factory`:** `which` sees neither. `own_factory` refuses the function and the alias it can see
  at every start (ruling 3).
- **A good note followed by a later session whose shell finds a kit before v20,** running only bare commands, stays
  "seen": that kit writes no note. `own_factory` checks every later session at its start.
- **`git describe` runs on every `factory` command** to fill the note, about 12 ms, in real factories too (ruling 6).
- **The note is written without a lock:** two commands at once can drop one agent's note. That fails closed (the agent
  reads not seen), except a failing note lost over an older good one (ruling 6).
- **The rehearsal's ceiling is the default** (ruling 4): see the fifth review's item 3.
- **The lift pass names the wrong order** (the seventh review of #48, ruled 2026-12-10 evening to ride): an agent
  holding an owner's order it has not taken and a withheld ordinary order is named on the lift's pass as told of the
  ordinary order, which the same pass only then tells; the lift's tell restarts its clock, so Health leaves it off for
  ten minutes and names it again under the ordinary order. Nothing is lost: it is named before and after.
- **`rehearsal.kit_seen` reads the row's words** ("seen ", not "seen to fail"), not a separate state: a rewording of
  the row would need it changed too (the seventh review, ruled to ride).

### The owner's halt (the addendum of 2026-12-10, package 16)

Built to the owner's `V20-ADDENDUM-HALT.md` and the rulings of 2026-12-10 (evening), as its own commits after
5559872, in ruling 1's order. Each change red first, counted in its commit and in `docs/build/PROGRESS.md`.

**The two commands, the owner's alone.** Each is refused from an agent's session (CLAUDECODE, Claude Code among its
callers, the managed settings' deny list), and the fence's new rule `HALT` refuses both by name. The functions that
write the record (`halt_factory`, `resume_factory`, `write`, `append_span`) refuse an agent's session themselves, so
importing `halt` from an agent's session is no plain way round them (what still gets past both is under "What no hook
enforces").
- **`factory halt [--now] [--why "..."]`** halts the factory and keeps it up. It says how many sessions are idle,
  how many it lets finish (named), and how many it interrupted: none.
- **`factory resume`** puts it back where it stood.
- **Both are safe to repeat.** A halt while halted says since when and changes nothing; `--now` on a plain halt is
  recorded. A resume while not halted says so.

**The record** is one for each factory, in `<tools_dir>/halt/`, written and removed by the two commands alone:
- `halt.json`, `{"since", "why", "now"}`, there only while halted, written whole. One that cannot be read, or is not
  of its shape, halts: it fails closed.
- `spans.jsonl`, one line for each halt that ended: `{"halted", "resumed", "why", "now"}`.
- `interrupted.json`, `{"sessions": [...]}`: never written, since nothing is interrupted. One left by hand is
  removed at the resume.

`bin/halt.py` reads them: `read` (`halted`), `door`, `spans`, `elapsed`, `last_resumed`, `interrupted`. The monitor
imports it from `bin/`. The fence refuses an agent any write, edit, move or delete there, by any tool, the millwright
in an update window included, and Bash text that names the module's writers (`halt.write`, `halt.append_span`,
`halt.halt_factory`, `halt.resume_factory`, or `halt_factory` and `resume_factory` bare) or imports the module where
the text reaches the kit's `bin/` (a path to it, a directory the command runs in, or one the text cannot fix); a
search's pattern, a commit's message and a log's search are excepted.

**What a halt stops** (H2, the door). Every call that types into a session, starts one for a job, or runs the CLI
headless asks `halt.door` first, and types nothing while the factory is halted:
- `fleetagent.poke` and its callers: the owner's `factory poke` (with `anyway`), `factory here`, a dashboard reply
  and the MCP server's tools, each of which says "halted since <time>";
- the loop's tell and clear;
- the fresh pass;
- `floor.session_start` and the planner's start (a spec commit's job waits, kept);
- the millwright's install and closes jobs (filed as letters, not started);
- housekeeping coming due;
- a pick: `factory board pick` asks the door first and is refused with the halt's line, so a turn under way ends with
  at most the order in hand; `done`, `stuck`, a verdict, a report and a commit are not refused;
- `factory probe`;
- `factory-up`'s start for a job, and the watcher's session.

`bin/tests/test_v20_halt_door.py` finds every such call by scanning the code, and fails for a new one that does not ask
the door. The scan reads every module and shell script under `bin/`, `hooks/`, `factory_mcp/` and `monitor/`, and finds
a list, a command in a string (`shell=True`), `os.system` and `os.popen`, `which("claude")`, `respawn-pane`, a name
bound at module level to any of these, and a script's lines outside any function. A halted watcher's turn runs no pass,
the fresh pass included. A timer that comes due in a halt (the morning pass, the fresh pass, housekeeping, the planner's
daily retry) runs once after the resume, not once for each time it was missed.

**What a halt leaves:**
- the factory up: `factory up` works and types nothing, and it and `factory status` say halted; a model trial that
  has expired has its model written back, and `factory up` says "restart <agent> to finish" instead of restarting it;
- `factory down`, unchanged;
- the write and read fences, which refuse nothing because of a halt (ruling 4);
- the letters: filed, and delivered after;
- every turn's end: the Stop hook lets each turn end and files nothing while halted.

**The resume and the clocks (H4).** Every clock that measures waiting reads elapsed time through one function,
`halt.elapsed`, which leaves the halted spans out. That covers the told clock, the verdict wait, a clear's check and
an owed clear, a stopped lane, a stalled stage, grounding, a held order's limit, "unruled after a day", the
planner's daily retry, the housekeeper's limit and its seven-day turn, the fresh pass, and the watcher's silence, roll
call and stuck letters. `bin/tests/test_v20_halt_clocks.py` names each one, and fails for a new subtraction from the
wall clock in `bin/` that is not listed with why it waits on nothing. The pace hold's own code is unchanged.

A resume moves each housekeeping run's deadline by the halt's time, in its record and its marker, so the fence and
the `commit-msg` hook agree with the kit. The watcher's next turn then tells each agent with an order picked, in
turn, to go on (`launcher.stagger_seconds` between two tells), and then the mail pass tells each agent's waiting
mail, one line each. That tell is the loop's own record of the order told, so the loop's stopped line is not typed
for it as well: one tell for each order (ruling 8). The gate and the pace decide what comes next. A resume under a
shut gate types nothing, says why, and the tells wait for the gate to open. A halt across a weekly reset resumes on
the new week's readings. An install's job waiting on a millwright whose session is down is named at the resume, with
`factory up <millwright>`, and a closed update window with `factory apply kit <release>` again (package 19, M-4).

**The interrupt (H3) is not built.** The CLI's documentation says Escape "stop[s] the current response or tool call
mid-turn" and "Claude keeps the work done so far" (code.claude.com/docs/en/interactive-mode). It also says a
subagent Claude spawns "starts in the background" by default, and that its results "reach Claude as a completion
notification in a later turn" (/sub-agents). Stopping background subagents is a separate key, `Ctrl+X Ctrl+K`, and
the Stop hook "does not run if the stoppage occurred due to a user interrupt" (/hooks). So an interrupt can leave
subagents running, and their results start a new turn. Under ruling 5 the halt is built without it:
- a turn under way when the halt lands runs to its end, with no limit: nothing interrupts it, and its background
  subagents run on. `halt.grace_minutes` only sets when the watcher names the session; it bounds no spend. With picks
  refused while halted, "to its end" means at most the order in hand;
- `--now` is recorded and interrupts nothing, and says so;
- past `halt.grace_minutes` the watcher names each session still working, once for each change.

Whether to send `Ctrl+X Ctrl+K` and Escape is the owner's question.

**The tests run through the watcher's own turn** (ruling 10). The day (`bin/tests/day.py`) halts at noon for a
simulated hour. From the end of the grace to the resume, no line is typed, no session started and no turn worked;
the count takes every form the scan knows (any tmux call that is no read, a start for a job, a run of the CLI). What
the review read from code only is a test through the turn too (`bin/tests/test_v20_halt_after.py`): the planner's job,
its retry and housekeeping each run once after a resume; a halt in a pace hold; halted again within a minute of a
resume; an install's millwright job filed while halted.
The rehearsal's checklist gains one row: a halt of an hour, resumed, with no model call in the ledger from the
grace's end to the resume.

**What shows (H5).** The dashboard reads the halt record (`<tools_dir>/halt/`) at each request through one reader,
`monitor/collector/halt_source.py`, and never writes it. That reader reads `halt.json` through the kit's own
`halt.read` (`halt.parse` for the sample's record in memory), so the dashboard and the door never disagree: nothing at
the record's path is not halted; anything else that fails is a halt, a file where the folder should be and a dangling
link included, its start the record file's own time; a missing reason is no fault. Health's top and Lanes say "Halted
by the owner since <time>", with the reason; Health gives one reason nothing moves (halted, then the gate shut, then the
pace hold) and the other two below it, smaller, and names each session still working past `halt.grace_minutes`, read
from the watcher's own `halt working` entries. An interrupted session is shown only from a record left by hand: the kit
interrupts nothing. Every time axis marks the halted spans, History's per-agent rows and Efficiency's subagent table
included, with one legend key, "halted by the owner", its swatch the same hatch on every screen, wherever a span is in
the window; a daily column is hatched over the day's share, and Efficiency's subagent table hatches and names a halted
day's column, held by a rendered test (package 19, M-7). Overlapping spans merge as the kit merges them. The base
measures gain `halt.minutes`, `halt.halts` and `halt.resumes`, and History the halt and the resume as events. Efficiency
leaves halted time out of the wake-ups and of a release's days live. No alarm fires because of a halt: what a halt
raised is served `held` and shown muted under "held while halted", the banner stays down, and the ages that turn a
letter, a link or a held order red leave halted time out. A stuck order is never held, and what waits on the owner keeps
its wall-clock age, a stuck order's under "Needs you" included (package 19, M-5): he was not halted. A refused Poke says
why beside the button until the next poke, or until the page next reads the halt as lifted (package 19, M-8). Nothing it
shows wakes anyone. `monitor/tools/serve_sample.py --halted` serves a halted factory.

**A running factory** that installs v20 while its agents were stopped by letter is not halted by the install. The
owner halts it.

### Fixed on the way: the first review of the halt (package 18), each red first

- **H-1, an agent could resume the factory by importing `halt`.** The owner check is inside the functions that write
  the record; the fence refuses the import in Bash text. Red: 5 of 6 (`test_v20_halt_review1`), and 60 of the fence's
  123 new checks (six forms of the import, ten agents); a move, a delete, a redirect and Edit on the record and its
  spans were already refused and stay as cases.
- **H-3, a working agent could pick and work a whole order while halted,** and chain orders on a factory whose loop
  never ran. A pick asks the door first. Red: 2 of 4.
- **H-4, `factory up` while halted restarted an agent whose model trial had expired,** typing Escape and `/exit` into
  its session. It writes the model back and says a restart finishes it. Red: 1 of 13 (`test_fleetmodels`).
- **H-5,** the text above no longer reads as if the grace bounds the spend.
- **H-6, the list of typists missed 7 of 12 new forms.** Red: 12 failures and 1 error over 7 tests.
- **H-7, the day's halted check counted only lines typed and starts faked.** It counts every form. Red: 1 failure and
  1 error of 2.
- **H-15,** the record's odd shapes besides the link are under "What no hook enforces".

### Fixed on the way: the second review of the halt (package 19), each red first

- **M-2, disguised code un-halts.** Accepted as the limit every fenced file has (the agents run as the owner's user),
  and said so under "What no hook enforces". The fence now reads an interpreter that takes its code from a pipe
  (`echo <hex> | xxd -r -p | python3`, `cat x.py | python3 -`, `| node`) as unresolved, as it already read a shell, and
  refuses inline code (`-c`, `-e`, a here-document to `python3 -`, a here-string) holding `exec(`, `eval(`, `fromhex` or
  `b64decode`. Code from `-c` or `-m` with data piped in, and a script file named on the command line, pass as before.
  The scanner's pin in `hook.py` is `7529355f419dc6cd`. Red: 33 of the fence's 41 new checks.
- **M-3, the halt rule refused ordinary work:** a commit message or `git log --grep` naming `append_span` or
  `resume_factory`, `import halt` in a trade's own repository, a note naming an import. The four writers are matched
  only qualified by the module, and `halt_factory` and `resume_factory` bare; the import only where the text reaches the
  kit's `bin/`; a commit's `-m` and a log's `--grep`, `-S` and `-G` are exempt, as a grep's pattern was. The six import
  forms of the first review stay refused. Red: 8 of the fence's 29 new checks.
- **M-4 (Q31, ruled option (c)), an install's job waiting on a millwright that is down said nothing at the resume.**
  `factory resume` adds a line when the open update window's install letter waits in the millwright's mailbox and its
  session is down: "the millwright's install job issues/<letter> waits, and its session is down: `factory up
  <millwright>` starts it"; and a second when the window has closed: "its update window closed at <time>: run `factory
  apply kit <release>` again". It still starts nothing and leaves the window as written. M-9: the install test now
  writes the window as `factory apply kit` does, from the simulated clock. Red: 2 of 8 (`test_v20_halt_after`).
- **M-6, a byte that is not UTF-8 in `spans.jsonl` made the kit's span reader raise,** and with it every clock that
  reads elapsed time. `halt.spans` reads each line on its own and skips one it cannot decode or read as a span,
  counting the rest; the record alone still says halted or not. Red: 1 error of 6 (`test_v20_halt_read`).

### Fixed on the way: the third review of #48 (package 21), each red first

- **I-1 (blocking), an install from v18 skipped v19.7 without its tag.** Folded, failing closed and written up under
  K1 and the upgrading list. Red: 5 of 6 (`test_v20_install`), the text 6 of 6 (`tests/test_v20_install_text.py`).
- **I-2 to I-4,** v20's text caught up with v19.7, the dashboard port's paragraph moved to v20's upgrading list, the
  rehearsal first in it. **I-5,** A3 and A5, under K2 and K5.
- **F-1, a commit message given by a here-document was refused** when it named a halt writer: `git commit -m "$(cat
  <<'EOF' ... EOF)"`, Claude Code's usual form, and `git commit -F - <<EOF`. Both are exempt now, as `-m "..."` is,
  when the here-document expands nothing (a quoted delimiter, or no `$` and no backquote in its body) and ends where
  the match ends; any other shape is read as before.
- **F-2, inline code was refused for `m.eval()` (PyTorch) or a regular expression's `.exec()`.** `eval(` and `exec(`
  are refused only as bare calls, not as a method after a dot.
- **F-3, the refusals of M-2 named no way round.** Both say: write the code to a file and run it by name. The
  scanner's pin in `hook.py` is `3701376e4a009e41`. Red: 13 of the fence's 25 new checks (`review_48c_fence`, 29
  with two more refused shapes).

### The MCP server stops writing its secret (the addendum of 2026-12-11, package 18)

The server's only authentication is its secret, the first segment of its URL path (`/<secret>/mcp`). Until v20 the web
server's access log wrote every request's path, and so the secret, wherever the server's output went: a service's
system journal, or the tmux session `factory up` runs it in. **The server now writes no request path, and nothing it
writes says the secret. Nothing to set:** no setting turns either back on.

- **No access log (K1).** `mcp.run()` builds the web server's configuration itself and offers no `access_log=False`
  (checked in the installed mcp 2.3.0 and uvicorn 0.54.0), and the web server applies its own logging configuration
  inside `mcp.run()`, which turns a logger disabled beforehand back on. `main()` puts a filter that drops every record
  on the access logger, `uvicorn.access`: that configuration replaces the logger's handlers but keeps its filters.
  `tests/test_v20_mcp_log.py` holds it with real requests, one to the secret path and one to a wrong path, sent to a
  server started as `factory up` starts it, and reads its stdout, its stderr and every record a logging handler is
  handed, so a later package that renames the logger fails there. Those tests need the `mcp` package for the
  interpreter that runs them, and are skipped, by name, where it is missing.
  CI's tests job installs the pinned `mcp==2.3.0` (`factory_mcp/README.md`) on Python 3.12 and runs them there,
  red if the run fails or says "skipped" (package 19, M-1). `tests/test_factory_mcp.py` (`HiddenBeforeRun`)
  holds the order with the stand-in mcp and the standard library only: when `main()` reaches `mcp.run()`, the
  access logger drops every record and stdout and stderr are the hiding stream.
- **Nothing else (K2).** Once the secret is read, the server writes `<secret>` in place of its value on its stdout and
  stderr, and through every logging handler on either, so an error, a traceback or a log line that carries the path
  says `/<secret>/mcp`. Tested: the start by every name (`FACTORY_MCP_SECRET` and `MAILROOM_SECRET`, from the
  environment and from the secret file, and the old `mailroom.json`), a refused host and a refused origin, a port
  already taken, a tool call's reply and its record (`calls.jsonl` keeps the tool and the time, as before), and an
  error that carries the path. The source interpolates the secret once, in the path handed to `mcp.run()`. No command
  the server starts (a poke) carries it, and `factory up` leaves it in the secret file, off every command line.
- **The short secret (K3)** is refused as before: 24 URL-safe characters or more, from either source by either name.
  The refusal does not say the value.

**What it writes at start:** the old names' lines, if any, each naming the new one; then the web server's own (the
process started, the application started, `Uvicorn running on http://<host>:<port>`: an address, no path) and the
package's "session manager started". A stop writes the matching lines. Each request writes the package's "Terminating
session: None", and a refused one the header it refused (`Invalid Host header: <host>`), with no path.

**The dashboard's own server** (not changed here, checked): its request log writes the method and the status only
(`Handler.log_request` in `monitor/collector/collector.py`), its other request messages are silenced, and the agents'
socket logs nothing. The login token travels in the URL's fragment, which a browser never sends, and the login is a POST
body; neither, nor the login cookie, is logged. The token is printed once on the collector's stdout, which
`factory-monitor.sh` and `start-collector.sh` refuse to start on anything but a terminal. Nothing secret reaches its
access log.

### The dashboard's private address may carry a port (the addendum of 2026-12-12, package 20)

Since v16.4 the dashboard can be opened from another device through Tailscale Serve, at `monitor.public_host`, but
only on port 443. On a server whose 443 on its tailnet name is already used by something else, every request to the
dashboard served on another port was answered 421 and every write 403. **A new setting, `monitor.public_port`, a whole
number from 1 to 65535, 443 by default. On 443 everything is unchanged.** Nothing is written at install.

- **A port for the public address (K1).** With `monitor.public_port` set to another port, the collector answers only
  `Host: <public_host>:<public_port>`, allows only the origin `https://<public_host>:<public_port>` (pairing, revoke,
  Handled, a reply, a poke), and refuses the bare name and `:443` (421 for a request, 403 for a write). The cookie's
  `Secure` flag follows the same rule as before, on that host and port: set when the request came through it with
  `X-Forwarded-Proto: https`. Any other `Host` is still 421, and localhost on the collector's own port still works.
  `GET /api/devices`' route carries `public_port`, and `collector.py --print-serve` prints it. Set without
  `monitor.public_host`, or 0, 65536, a string or a fraction, `factory.toml` is refused, naming the setting.
- **The words follow the setting (K2).** Health's Devices panel, `factory-monitor.sh`'s line and the monitor's README
  give `tailscale serve --bg --https=<public_port> http://127.0.0.1:<port>` and the address with `:<public_port>` on
  any port but 443; on 443 they read as before. The README says when to set a port, that Serve is tailnet-only while
  Funnel is public and the kit's steps never use Funnel, and that the collector stays bound to 127.0.0.1. The panel
  still shows no token.
- **Installing it as an app (K3).** The page links a web manifest (`monitor/static/manifest.json`: `display:
  standalone`, `start_url` "/", no host) and its icon (`monitor/static/icon.svg`), served as the page's other files
  are, without the login cookie. No service worker and no offline cache, so the page never shows stale figures.
  Nothing under `/api` or `/events` opens without the cookie because of it.

**What Serve sends upstream,** read from Tailscale's own source, its documentation host being out of this session's
reach: tailscale/tailscale@9579b9d, `ipn/ipnlocal/serve.go`. The proxied request keeps the browser's `Host`
(`r.Out.Host = r.In.Host`, lines 1028-1033), so on a port other than 443 it carries the port; `X-Forwarded-Host` is
that same `Host`, and `X-Forwarded-Proto: https` is set for a request that came in over TLS
(`addProxyForwardedHeaders`, lines 1173-1177).

**Checked before sending:**
- **A running factory:** with the setting left out, nothing changes. Remembered devices stay remembered
  (`devices.json` is untouched). A browser keeps a cookie by host name, not by port (RFC 6265, section 8.5), so one
  that signed in on the bare name sends the same cookie to the new port and stays signed in while its device is
  remembered; one that has no cookie for the name signs in on the new address. For the same reason the app on 443 of
  that name is sent the dashboard's cookie by the browser that holds it; the cookie opens nothing off the tailnet.
- **The stream behind the proxy:** `/events` answers 200 through the public host and port with the cookie, and sets
  no redirect, no absolute address and no host name; the page opens the stream, and reopens it, at `/events` and
  fetches only paths, so every request goes to the page's own origin, port and all.
- **Nothing public:** the collector listens only on `monitor.bind` (127.0.0.1) and the port; the kit never runs
  `tailscale`, and no code in `monitor/` does.

### The suites in parallel, by one command (the addendum of 2026-12-12, package 22)

Test tooling and CI only: no agent's file, no hook, no command a factory runs, nothing to set and nothing to upgrade.
**No factory behaviour changed.** A full check of one commit was six suites, about 10,600 tests, one test after another
on one core each: two hours here, past a 90-minute limit on the owner's server.

- **One command (K1).** `python3 run_tests.py` at the root runs the kit's tests, `bin/tests`, the write fence's checks,
  the monitor's Python tests and its two node suites, and prints one result. The three Python suites are cut into
  pieces, a test file each, or a test class each where a file is recorded at 60 seconds or more; each piece runs in its
  own process, started through `tests/run_detached.py` as every suite is, with its own temporary folder (`TMPDIR` and
  `TMUX_TMPDIR` point into it), longest first by the durations it records in `.test-run/durations.json` (seeded from
  `tests/durations.json`). The fence and the node suites run whole, one piece each. `--workers` (default: the
  machine's cores), `--max-workers`, `--suite`, `--file`, `--failed`, `--timeout` (2,400 seconds a piece); `--serial`
  runs each suite whole, one after another, as before. Any piece that fails, errors, passes its limit, cannot start or
  cannot load fails the run, and its output is printed once, whole, with its name.
- **The same tests, provably.** The plan is made from `unittest discover`, per test file, and the command refuses to
  run when the pieces' tests differ from discover's own list of the suite, counted with repeats.
  `tests/test_run_tests.py` compares the two lists for every Python suite. `tests/test_bin.py` and
  `tests/test_hooks.py`, which load other folders' tests by path, name those files in `aggregated_files()` and load
  only one when the command asks (`KIT_RUN_TESTS_ONLY`), so each is a piece of its own.
- **Nothing left running.** Every process a piece starts carries a mark in its environment; when the piece ends,
  passes its limit or is interrupted, its process group, every marked process and any tmux server in its folder are
  stopped. Ctrl-C stops every piece and exits 130. A piece starts with SIGINT at its default even when the command was
  started with it ignored.
- **The simulated day (K3).** Its three classes (mid-flight, at rest, mid-week) each live their own day in their own
  folder and share nothing but constants, so each is a piece: the same assertions, the same turns through the
  watcher's `turn()`. The longest piece is now one of them: 542 to 597 seconds in the closing runs here, at 2
  workers and at 4; 688 and 756 seconds on CI's runners (3.11 and 3.12, 4 workers). The day took about 30 minutes
  whole. One day is the floor, since its 144 turns build on each other; about half of it is the watcher re-reading
  the whole order record for each task it looks at, which is factory code and left as it is (`OPEN.md` Q33).
- **A result a machine reads (K4).** `.test-run/result.json` (or `--json`): per suite the tests run, passed, failed,
  errors, skipped and seconds; the workers; every skip with its reason; every failure with its traceback; the pieces
  run alone (none); the commit. The printout ends with the skips and their reasons. `--skips-fail` fails the run on any
  skip but those `--allow-skip "<id pattern>=<reason>"` names.
- **CI (K5).** The `tests` job runs `python run_tests.py --skips-fail`, naming each skip it accepts with its reason, in
  place of the separate discover and node lines; it now runs `bin/tests` and the fence suite on their own too. The
  step that runs the MCP server's real-request tests with the pinned `mcp` is unchanged, red on a skip. `history` and
  `secrets` are untouched. The README gives the command and the serial fallback. A piece's limit was 1,200 seconds
  until one CI runner took longer than that on all three day classes (about 565 seconds each here); it is now 2,400,
  four times the longest piece the seed predicts, and CI's step names 3,600 (`tests/test_run_tests.py`, `TheLimit`).
- **Independence (K2).** One test leaned on another, found by running each piece in its own process with Python 3.12
  and no `mcp`, as CI runs:
  - `bin/tests/test_v20_halt_door.py`, `Poke.test_the_mcp_servers_poke_types_nothing`, loads the MCP server, which
    needs `mcp`. In one serial process it passed only on the stand-in `tests/test_factory_mcp.py` leaves in
    `sys.modules`; alone, without `mcp`, it errored. It now loads that stand-in itself when no `mcp` is importable or
    loaded.

  No test was found sharing a machine-wide thing (a port, a fixed path, home, a tmux server by name, `~/.claude`, the
  process table, an environment variable), and no timing bound was loosened. The full run then passed three times in
  a row at 2 workers and three times at 4, each with the serial run's totals, suite by suite: 10,653 run, 10,651
  passed, 2 skipped. Wall time here: 6,562 seconds serial, 3,517 to 3,725 at 2 workers, 1,695 to 1,842 at 4.
- **Refused as root,** with the suites' own reason: `fleet-seal`'s tests fail by design as root.

### Defaults one edit can undo, across the series

Each is a setting or a constant, and each release's own entry says why it was chosen.

- **v19.1:**
  - `board.text_words = 300`;
  - `board.held_limit_hours = 24`, counted from the install for an order the install converts;
  - `board.denial_note_words = 150`;
  - the record at `Board/record/`, one file an item, the log by month;
  - the kit's record commits skip the vault's pre-commit hook;
  - a hand edit of a rendered note is replaced at the next change;
  - who counts as Claude Code among a command's parents (any user's);
  - the tmux reads an agent may run.
- **v19.2:**
  - `board.tests_and_code = "two"`;
  - `board.verdict_wait_minutes = 30`;
  - `board.where_stopped_words = 150`;
  - `agents.fork_subagents = false`;
  - `board.denials_before_stuck = 1`;
  - `board.clear_owed_minutes = 60`, also the bound for no monitor lanes at all;
  - `board.stopped_minutes = 10`;
  - `monitor.ledger_minute_bound = 50000000`;
  - one order a session;
  - an idle agent told once per order per `since`, and a stopped one once per session;
  - `PANE_QUIET_SECONDS = 120`, `LANES_STALE_SECONDS = 300`;
  - the retired letter types.
- **v19.3:**
  - `planner.spec_model = "opus"`, `planner.orders_model = "sonnet"`, context 400,000;
  - `planner.settle_minutes = 5`;
  - `board.order_budget` unset;
  - `vault.gap_section_limit = 2`;
  - `spec.requirement_form = "refuse"`;
  - `gate.escalate_to` unset (the owner);
  - the planner's row in `[board.may]`;
  - `TURN_SLACK_SECONDS = 30`;
  - `BUDGET_SHOWN_SECONDS = 86400`;
  - two ends before `idle` hold a planner job;
  - the five requirement forms;
  - a built section's change as a callout.
- **v19.4:**
  - the five subagents' models (`test-inspector` opus, `test-runner` haiku, `code-checker` sonnet, `housekeeper`
    sonnet, `log-reader` haiku);
  - `housekeeping.every_days = 7`, `housekeeping.minutes = 20`, `trade.log_lines = 200`;
  - `agents.start_size_warn` unset;
  - the paths housekeeping never changes;
  - a security finding a `task` gap escalated at once;
  - the start-size window of 7 days.
- **v19.5:** none.
- **v19.6** (its own entry's table): `gate.pace` true, `gate.pace_lead` 12, `gate.owner_reserve` 0,
  `gate.pace_resume` 2; `subagents.concurrent` 3 and `subagents.depth` 1; `effort` medium for every type and
  definition; the cache-write weights 1.25 and 2 and `monitor.cache_lifetime`; `SAME_WINDOW_SECONDS` 3,600; 14
  subagent days read, 7 shown; a probe's 600 seconds and 3 turns.
- **v20:**
  - the restore point at `way-back/`, kept until `factory apply kit forget`, with a new release refused while it is
    kept;
  - the rehearsal's folder, prefix, ports, model (haiku) and its four orders;
  - `<floor>/clears.jsonl`;
  - from the addendum: the pace's record keeps its last 50 starts and lifts (`fleetwatch.PACE_HOLDS`); the pace row
    counts any owner's entry in the board's log between a hold and the next pick as a hand; the probe row reads the
    monitor's history database;
  - from the addendum: the restore point keeps the pace's record and each vault page changed and not committed;
  - Health's order of findings (`floor.FINDING_RANK`) and which are red;
  - a turn over only when the lane says so, wherever the monitor gives a state (`fleetwatch.turn_over`); the old three
    minutes with no call stands only for a lane with no state;
  - a setting of the wrong kind refused when `factory.toml` is read, except `gate.threshold`, which falls back to 87
    as before (`factory_config.FALLS_BACK`).
  - from the owner's rulings of 2026-12-05:
    - the way back's flag `--accept-loss <token>`, its token ten hex figures of the list's sha256, and the list
      counted from the install's end (`way-back/installed.json`);
    - the letters filed since kept in `way-back-letters-<date>/` beside `factory.toml` (`wayback.KEPT`);
    - an uncommitted page as the install left it (same digest) not counted as lost;
    - `rehearsal make --yes`, and no terminal without `--yes` refused;
    - the fence's interpreters for `OWNER_ONLY` (`hook.RUNNERS`);
    - one install letter for a walk to v20 or later (`fleetkit.ONE_LETTER`), the notes named by the CHANGELOG's
      heading.
  - from merging #49: reported orders on the inspector's list, linked or free, by how long they have waited
    (`board.jobs`); "merge wait" after "budget" in `floor.FINDING_RANK`.
  - from the second review of #48:
    - a clear counted when its agent's next session began within `rehearsal.CLEAR_SESSION_SECONDS` (600);
    - a rehearsal refused only when a registered factory's own session begins with its prefix;
    - each agent's session with its kit's `bin/` first on its `PATH`;
    - `apply kit` refused on a checkout another factory runs at another release;
    - every letter the mail did not have moved by the way back, never deleted;
    - the way back's list naming crew commits by repository, and leaving out a `.claude/` the point keeps;
    - the kit back at the old release's tag, detached (`wayback.kit_target`);
    - the registry's other entries kept (`wayback.registry_text`), and a registry the install made, with its
      folder, kept while another factory is in it (`wayback._held`);
    - a reading older than `gate.hold_seconds` at the install not anchoring the pace, the watcher's first fresh one
      anchoring it, and the pace holding nothing until then.
  - from the second review of #49:
    - in a pace hold, an answer order and an order made from a letter whose `From:` is the owner's mailbox go on
      (`theloop.goes_on`, the order's `owner` mark);
    - a shut by a limit other than the week: no letter from the agents, one from the watcher a shut, keyed by the
      limit and its reset (`fleetwatch.shut_letter`);
    - a meter window that does not read dropped alone, the week's too, the stored week kept;
    - planner sessions compared in three lanes: spec (spec@, phase@), orders (any other job), owner (no job);
    - a subagent's model reduced to its family (`collector.model_family`); one naming none is the parent's;
    - a seat's words say "its subagents" only when every row of it off Opus is a subagent run under it, else "the
      rest";
    - a kind `partial` when any order it sums is.
  - from the third review of #48:
    - an agent started only when its Bash tool's shell, built from `~/.bashrc` (`~/.zshrc` for zsh) both sourced and
      interactive, finds the kit's own `factory` (`own_factory.problem`), asked once a run, within
      `own_factory.TIMEOUT` (20 s) each way;
    - a make refused on a prefix another rehearsal's marker names, beside it or in the default folder
      (`rehearsal.other_rehearsals`);
    - `--dispatch-dir` left out of make's usage.
  - from the fourth review of #48:
    - the owner's mark read from the letter's name (`theloop.named_sender`), not its `From:` line;
    - a hold clearing an agent's told clock only on the pass it first withholds that list;
    - the shut letter written past `watch.reports_per_day` and counted toward it (`fleetwatch.write_report`'s
      `ceiling`);
    - the agent's shell asked as a login shell with the rc file sourced, always, and as a plain shell with it
      sourced when there is one, aliases expanded (`own_factory.found`); the interactive-only way dropped;
    - each agent's kit noted once, at `<floor>/kitseen.json`;
    - a refused restart a red finding, "start refused", after "stopped" in `floor.FINDING_RANK`.
  - from the fifth review of #48 (ruled 2026-12-08), each replacing the fourth's where they differ:
    - the owner's mark read from both the letter's name and its `From:` line;
    - a hold clearing an agent's told clock only when it goes from withholding nothing to withholding something;
    - the shut letter recorded as `shut_report`, not counted toward `watch.reports_per_day`;
    - each agent's note at `<floor>/kitseen.json` recording what a bare `factory` finds (`finds`), a failing note kept;
    - the rehearsal's `[gate] pace_lead = 1`, `pace_resume = 0.5` (`rehearsal.GATE_LEAD`, `GATE_RESUME`), its
      ceiling the default;
    - the refusal's file found by `own_factory.holder`;
    - `factory check vault --provisional` allowed to the vault, alone.
  - from the sixth review of #48 (ruled 2026-12-10): a hold keeps the told clock of an order that goes on, told, on
    the pass its withheld list first fills; `rehearsal.kit_seen`; `--provisional` refused with any other argument.
- **The halt (package 16):**
  - `halt.grace_minutes = 10`: past it the watcher names each session still working;
  - nothing gets through a halt, the owner's poke included;
  - letters are filed while halted and delivered after;
  - `factory up` works while halted and types nothing;
  - the resume's tells are staggered by `launcher.stagger_seconds` (2), the agents with an order picked first, then
    the mail pass's lines;
  - a timer that starts work by the wall clock (a letter due its poke, notices, the open pass, a silent agent's
    probe, the morning pass) is told once after the resume, while every clock that ends in a finding, an alarm, a
    clear or a restart leaves the halt out;
  - `--now` is recorded and interrupts nothing;
  - the halt's record at `<tools_dir>/halt/`;
  - from the first review of the halt (package 18): the functions that write the record refuse an agent's session,
    and the fence refuses the `halt` module's import in Bash text; a pick is refused while halted (done, stuck, a
    verdict, a report and a commit are not); `factory up` while halted writes an expired trial's model back and
    restarts nothing; an install's millwright job filed during a halt waits for the owner's `factory up` when its
    session is down (Q31).
  - from the second review of the halt (package 19):
    - the fence's halt text rule names the writers only qualified by the module, and `halt_factory` and
      `resume_factory` bare (`hook.HALT_WRITERS_RE`); it refuses the import only where the text reaches the kit's
      `bin/`, a directory the scanner cannot fix counting as reaching it (`Fence.reaches_kit_bin`); a commit's `-m` and
      a log's `--grep`, `--grep-reflog`, `-S` and `-G` are exempt (`hook.GIT_TEXT_OPTIONS`);
    - an interpreter given no inline code, no script and no `-m`, fed from a pipe, is unresolved; inline code holding
      `exec(`, `eval(`, `fromhex` or `b64decode` is unresolved (`bash_scan.BUILT_CODE`), here-strings read as inline
      code; the options read as taking a value (`bash_scan.INTERPRETER_VALUED`);
    - the resume names an install's waiting job only when the millwright's session is down, and the closed window only
      then, past its `expires_at` (`halt.install_words`); with no window, no letter or no tmux it says nothing;
    - a line of `spans.jsonl` that cannot be decoded or read as a span is skipped, the rest counted.
  - what shows (H5):
    - a reason is cut at 240 characters (`halt_source.WHY_MAX`); the last 500 finished halts are read (`SPANS_MAX`);
    - an unreadable `halt.json` is a halt whose start is the record file's own time (a dangling link's own), as the
      kit's clocks take it: shown so, drawn from that time, and only what was raised since it is held; with no time at
      all, nothing is held by its start;
    - a stuck order on the board is never held; what waits on the owner (his question, a run request, a stuck order,
      a letter in his mailbox) keeps its wall-clock age (`work_source.WALL_AGE`);
    - overlapping halted spans merge, a merged span keeping the first one's reason;
    - who still works past the grace: the watcher's last `halt working` entry for the halt under way;
    - the hatch's key, "halted by the owner", in a legend only while its window holds a span, its swatch 16 by 12 px
      wherever it is drawn, Health's daily-mail legend included (package 19, M-7); a daily column hatched over the
      day's share;
    - a refused poke's reason beside its button until the next poke, a reload, or the page's next reading of the halt
      as lifted, from a halt event or a snapshot (package 19, M-8);
    - a held alarm is shown muted, never removed; the pace hold is said once, in the reason, not again in the work line;
    - halted spans are drawn in plain grey hatching, the halt's lines in the plain text colour, not red or amber.
- **The MCP server's log (package 18):**
  - every record of the web server's access logger, `uvicorn.access` (`server.ACCESS_LOG`), dropped;
  - `<secret>` written in place of the secret's value on the server's stdout and stderr, once it is read.
  - the real-server tests held against `mcp==2.3.0` (the README's pin), in CI on Python 3.12 only.
- **The dashboard's port (package 20):**
  - `monitor.public_port = 443`: the bare name and `:443`, as before. A factory that sets another port undoes it by
    one edit: remove the line from `factory.toml`, then restart the monitor.
- **The test command (package 22):** none reaches a factory. In `run_tests.py`: `SPLIT_AT = 60` seconds; a piece's limit
  `LIMIT = 2400` seconds (`SERIAL_LIMIT = 10800` under `--serial`), and 3,600 on CI's step; as many workers as cores; the state in `.test-run/` under the root; `ALONE`
  empty.

### What no hook enforces

The six releases' lists, as they stand in v20.

- **A `factory` command run with its CLAUDECODE dropped.** The fence refuses the spellings it knows (`OWNER_SHELL`),
  and the command refuses a caller with Claude Code among its parents. Past both, these are the page's rule only:
  - a process that clears its environment and leaves its parents (`setsid`, `nohup`, a double fork);
  - `ssh localhost`;
  - `systemctl --user`;
  - Python importing `board` and calling it directly.
- **Some commands have no owner guard:** `factory up`, `down`, `restart`, `status`, `envs`, `attach`, `watch`,
  `fresh`, `check`, `table` and `monitor`.
- **The rehearsal and the way back run by a name the fence cannot read:** a computed path, a copy under another
  name, Python running them by import. Each refuses a caller with Claude Code among its parents itself.
- **What a board command does.** The fence reads the command's name. The command checks its own values, and refuses
  itself when it runs under an agent's session inside a script.
- **That an agent works one order a session, and keeps no note.** The kit refuses a second pick and clears the session
  once its turn ends, but nothing stops an agent working on in the same turn after a form or a ruling.
- **A blocked letter or a question by letter:** the fence refuses a letter's typed lines and the retired stems; the
  charters carry the rest.
- **That the owner runs `factory ledger repair`;** until then the fault's rows count.
- **That the planner never rewords the spec or decides a gap, and files something each session.** An empty session is
  a line, and silence past `floor.grounding_hours` is one Health finding.
- **That a requirement on a task is the spec's words,** that `Replaces:` is copied, that a callout is folded in, and
  that a refusal of a change order reaches its author.
- **`git commit --no-verify`:** it skips the requirement form's pre-commit check and the housekeeping `commit-msg` hook.
- **What a script opens without naming it,** for the read hook; and the files a linter run by Bash writes, for the
  fence.
- **That the inspector rules from what its subagents return,** and quarantines a security finding outside the
  housekeeper's limits.
- **That the owner sees the rehearsal's rows before installing:** v20 installs without them.
- **The halt, where the fence reads only command text** (rule `HALT`): it refuses `factory halt` and `factory resume`
  by name, any write to the record by a path it can read, the module's writers named, and the module imported where
  the text reaches the kit's `bin/`. A trade's own code that calls its own `halt.write` or `halt.append_span` is still
  refused, as is any text that names `halt_factory` or `resume_factory` outside a search or a commit message. A
  program that writes the file itself, or imports the module by a name built at run time, is past it; the two commands
  and the functions that write the record refuse a Claude Code caller themselves, which does not close it: disguised
  code (a name built at run time, hex, code piped into an interpreter, a script file) gets past the fence, and a process
  that drops its CLAUDECODE and leaves its parents gets past the functions' own check, the same limit every fenced file
  has, since the agents run as the owner's user (agents as separate users are a later release).
- **A session in a turn when the halt lands keeps spending until that turn ends, with no limit:** nothing interrupts
  it, and its background subagents run on. The watcher names it after `halt.grace_minutes`, which bounds nothing.
  It picks no new order while halted. Whether to interrupt (Escape, and `Ctrl+X Ctrl+K` for subagents) is the owner's
  question.
- **Odd shapes of the halt's record besides the link,** which only the owner or a fault can make (the fence refuses
  them to an agent): a folder without permission is halted to the door, while the Stop hook's test reads it as not
  halted, the clocks count its time, and `factory resume` fails; a directory in place of `halt.json` is halted, and
  `factory resume` fails after appending a span, one more at each retry. The owner puts the folder right by hand.
- **An install's millwright job filed during a halt** is told once after the resume when the millwright's session is
  up; with its session down nothing starts it, and the update window keeps its wall-clock expiry. `factory resume` names
  the job's letter and `factory up <millwright>`, and, once the window has closed, the time it closed and `factory apply
  kit <release>` to run again; it starts nothing and moves no window. The owner runs them (Q31, ruled option (c)).
- **A housekeeper working through a halt** is held to its run's deadline as written until the resume moves it. The
  fence and the `commit-msg` hook may refuse its late commit inside the grace.
- **Clocks outside `bin/`:** the monitor's own displays of waiting are the dashboard's.
- **That `factory apply kit forget` waits for a factory that runs well.** It needs `factory verify` to have passed;
  how long to run on the new release first is the owner's call.
- **A reverse proxy or a tunnel in front of the MCP server** keeps its own access log, with each request's path and so
  the secret. The kit cannot see it.
- **The MCP server's lines written before v20** stay where they were written until the owner trims them (Upgrading,
  step 10).
- **The server's `<secret>` rewrite reads what is written through `sys.stdout` and `sys.stderr`.** A write to their
  file descriptors or byte buffers, or by a process the server starts, passes it; none of the lines the tests see does.
- **How the dashboard's address is published.** The kit cannot see it: whether it is Serve (tailnet only) or Funnel
  (public) is the owner's command, run by him. The monitor's README says to use Serve, and the kit never runs
  `tailscale`.

### What each agent will notice

Their files change as `upgrades/v20.toml` says, by type, in one window. v19.7's rewritten rules come with them: every
type's charter and the method pages read as the owner's signed table has them (`docs/build/v19.7/table.md`), and
nine copied subagent and skill files (the trade's review, scout, test-maker and triage; the vault's mail clerk, reader,
scribe and gap hunt; the inspector's scout) take v19.7's text:
- **the vault:** its scribe and its mail clerk, the board commands, the gap rules, and the spec's change orders;
  one letter for the whole walk, with each release's decision line;
- **the planner:** it is new, with its subagents and skills;
- **the inspector:** its three subagents and its checklist;
- **a trade:** the loop, its forms, and its housekeeper and log-reader;
- **the millwright:** the window's one list.

The orchestrator is retired: its letters are listed for the owner, and its tasks are the planner's gaps. Each agent is
told of its first job once, after `factory up`.

The fence, for every agent: code piped into an interpreter (`... | python3`) and inline code holding a bare `exec(` or
`eval(`, `fromhex` or `b64decode` are refused as unresolved, and the refusal says to write the code to a file and run it
by name; a method's `.eval()` or `.exec(` passes, as do `-c` and `-m` with data piped in. A commit message, by `-m` or
by a here-document that expands nothing, or a log's search may name the halt's writers, and a trade's own `halt`
module may be imported (packages 19 and 21).

### Upgrading, for a factory on v18 or on v19.0

Each step says what to check before the next.

1. **Rehearse (Recommended).** From a second clone of the kit at the `v20` tag, run `<clone>/bin/factory rehearsal
   make`, by the clone's path, let its agents work its four orders, then run `<clone>/bin/factory rehearsal read` and
   read its rows. Check: every row the records can answer reads `seen`. The rehearsal installs v20 on a fresh
   throwaway factory, so it does not walk from v18, and its v19.7 row checks charters only (each agent's import and
   its charter's signed hash), not the copied subagent and skill files; the install's own plan (step 3) shows the walk.
   Then `<clone>/bin/factory rehearsal remove --apply`.
2. **Bring the factory to rest.** Open no new task, and let the orders in flight finish or be reported. Then run
   `factory down`. Check: `factory status` shows no agent's session up. If `gate.owner_reserve` 0 and `gate.pace_lead`
   12 do not suit (v19.6's pace line), set them in `factory.toml` now: the install renders the settings once.
3. **Read the plan.** The tags `v19.5`, `v19.6`, `v19.7` and `v20` are the owner's, each on its release's merge commit
   on `main`: `v19.5` on `0b1c99d`, `v19.6` on `028e20f`, `v19.7` on `0778d3f` and `v20` on `6f2b1e4` (corrected in
   v20.1). `v19.5` and `v19.6` were first made on `5c726d2` and are moved, so on the kit's own repository the owner
   runs `git tag -f v19.5 0b1c99d`, `git tag -f v19.6 028e20f`, `git tag -f v19.7 0778d3f`, `git tag -f v20 6f2b1e4`,
   then `git push --force origin refs/tags/v19.5 refs/tags/v19.6 refs/tags/v19.7 refs/tags/v20`. The factory's checkout takes a moved tag only with
   `git -C <kit> fetch --tags --force`: a plain fetch says `would clobber existing tag`, exits 1 and keeps the old one.
   Then run `factory apply kit v20`, and answer `n`: the plan prints and nothing is written. Check: the walk lists 17 releases from v18 (8 from
   v19.0), ending v19.5, v19.6, v19.7, v20. v20's manifest carries v19.7's changes, so its files come in even without
   the tag, but the plan's titles and the vault's letter are read at each release's tag. If a release with an upgrade
   file in v20's tree is in neither the walk nor a manifest that carries it, the plan stops: its line names the
   release and its tag. Check too, for this factory: each order in flight and what it becomes, each task that becomes
   a gap, the orchestrator's letters, each repository's hooks, the settings, and each agent's first job.
4. **Back up the factory's folder and the monitor's history** (`monitor.history_db`). The install keeps its own way
   back (step 5); this copy is the owner's.
5. **Install.** Run `factory apply kit v20` again, and answer `y`. It prints the way back it keeps, then walks, and
   the millwright works its one window. Check: the output ends with the window. If it stops part way, run the command
   it names (`python3 <factory>/way-back/back.py --apply`): the factory is back on its old release. Check too the
   pace's line: the install says where this week's line runs from, or that the meter had no fresh reading and the
   watcher takes the anchor at its first.
6. **Repair the ledger.** Run `factory ledger repair` and read it, then `factory ledger repair --apply`. This is the
   owner's alone. Check: the marked rows are those of the fault's days.
7. **Restart the monitor, before the agents start:** `tmux kill-session -t <session prefix>monitor` (the first
   factory's prefix is empty: `monitor`), then `monitor/tools/factory-monitor.sh`. Check: Health reads "kit v20 ·
   latest v20 · 0 behind".
8. **Run `factory verify`,** once the millwright reports. Check: it passes, writes the install's line, and says where
   the way back is kept.
9. **Run `factory up`.** It never starts the orchestrator. Check: after the watcher's first two turns, Health has no
   red line, and each amber line names what to do.
10. **Rotate the MCP server's secret** (package 18), since the old one is in the lines earlier releases wrote. In order,
   v20 being installed (step 5):
    - write a new secret, `openssl rand -hex 24`, as `FACTORY_MCP_SECRET=<it>` in the secret file
      (`<tools_dir>/mcp/secret.env`, 0600, never committed), or in the old `mailroom` service's environment file if that
      service still runs the server;
    - restart the server: `tmux kill-session -t <session prefix>mcp`, then `factory up`, which starts it again; the
      old service by `systemctl restart`;
    - update the connector's URL in claude.ai to `https://<public host>/<the new secret>/mcp`.

    Check: the connector lists the tools, and the old URL answers 404. The release cannot remove lines already written.
    A service's lines stay in the system journal until it trims them: `journalctl --rotate`, then
    `journalctl --vacuum-time=<age>`, as root, deletes the archived journal files older than `<age>`, with every
    service's lines in them, not only the server's. How long the journal keeps is the owner's call. The factory's own
    server wrote its lines to its tmux session, whose scrollback ends with the session.
11. **Run `factory probe` once** (v19.6), and `factory probe --yes` to start its sessions: one short session for each
   subagent definition, recording its start size. Check: Health names no subagent as unmeasured.
12. **Watch the first day.** Check that:
    - an order goes picked, done, verdict and clear with no hand on it;
    - a cleared session takes its next order;
    - the planner takes one job for a spec commit;
    - Health says whether the factory runs under its pace line, and, if it holds, when picking resumes.

    To go back: `factory down`, then `python3 <factory>/way-back/back.py`. Read its list of what is lost since the
    install, then run `python3 <factory>/way-back/back.py --apply --accept-loss <the token it printed>`. Every
    letter the mail did not have before the install moves to `way-back-letters-<date>/`. Once the factory runs well, run `factory apply kit forget`.

**The dashboard's port (package 20): nothing required.** For a server whose 443 on its tailnet name is used by
something else: set `monitor.public_host` and `monitor.public_port` in `factory.toml`, restart the monitor, run the
Serve line it prints yourself (`tailscale serve --bg --https=<public_port> http://127.0.0.1:<port>`), then on Health,
Add a device, and open `https://<public_host>:<public_port>/login` on the phone.

## v19.7

Merge with a merge commit, never a squash: the guard needs `fc8fca9` reachable from `main`.

**v19.7: each agent's rules rewritten from the owner's signed table: a rule the code refuses leaves the words, a
rule keeps its reason, and a line that misdescribed the kit says what the kit does.** From claude_code_dev's V19.7
brief, the last of seven before v20. Step 1 audited `agents/`, `method/` and `mail/` with the CLI's own
`/doctor prompt-audit`, on Claude Code 2.1.337, each run judged on Opus 5.5 (`docs/build/v19.7/README.md`), and set
out a table of every rule (`docs/build/v19.7/table.md`). The owner signed it on pull request 50, ruled 2026-12-10:
"signed as defaulted", table.md at fc8fca9, its sha256 recorded in `docs/build/v19.7/signed.sha256` before step 2
touched it. Step 2 applied it row by row, exact words only, and the rows it stopped as the owner ruled them on
2026-12-11. **After a model change the owner can run
`/doctor prompt-audit <path>` again** (`claude -p "/doctor prompt-audit agents"`, then `method`, then `mail`) and
bring what it finds as a new table.

### What changed, by charter and page

Rows by file: kept (keep and label rows, their words unchanged; a label's bold is below), reasoned (a reason clause
added), to code (the words left; the test SHOWN names in `tests/test_v19_7_step2.py` shows the code refusing, save for
8 rows whose test is static: R0221's subagent half, R0261, R0266, R0392, R0403, R0456, R0567 and R1047, whose tests
read a read-only subagent's `tools:` line, which may name only Read, Grep and Glob and which the CLI enforces, or a
type's settings, which allow its own subagents only), dropped, and corrections written by the table's "Correction
words". A file not listed has only kept rows.

| File | Kept | Reasoned | To code | Dropped | Corrections | Not applied |
| --- | --- | --- | --- | --- | --- | --- |
| `agents/component/CLAUDE.md` | 10 | 1 | 0 | 0 | 0 | |
| `agents/inspector/charter.md` | 44 | 4 | 1 | 0 | 4 | |
| `agents/inspector/code-checker.md` | 13 | 2 | 0 | 0 | 0 | |
| `agents/inspector/test-inspector.md` | 19 | 0 | 0 | 0 | 2 | R0069, R0083, R0085 (ruled: the 500 holds) |
| `agents/inspector/test-runner.md` | 21 | 2 | 0 | 0 | 0 | |
| `agents/millwright/charter.md` | 59 | 2 | 0 | 0 | 1 | |
| `agents/planner/charter.md` | 54 | 2 | 3 | 0 | 6 | |
| `agents/planner/code-scout.md` | 10 | 1 | 0 | 0 | 0 | |
| `agents/planner/order-writer.md` | 9 | 0 | 1 | 0 | 0 | |
| `agents/planner/second-reader.md` | 7 | 1 | 1 | 0 | 0 | |
| `agents/planner/spec-reader.md` | 6 | 1 | 1 | 0 | 0 | |
| `agents/planner/task-drafter.md` | 9 | 1 | 1 | 0 | 0 | |
| `agents/trade/charter.md` | 73 | 0 | 1 | 0 | 4 | 5 reasons (K1) |
| `agents/trade/housekeeper.md` | 12 | 1 | 0 | 0 | 3 | |
| `agents/trade/implementation.md` | 24 | 1 | 0 | 0 | 2 | |
| `agents/trade/log-reader.md` | 10 | 1 | 1 | 0 | 0 | |
| `agents/trade/review.md` | 15 | 0 | 1 | 0 | 0 | |
| `agents/trade/scout.md` | 10 | 1 | 0 | 0 | 0 | |
| `agents/trade/test-maker.md` | 30 | 3 | 0 | 0 | 1 | |
| `agents/trade/triage.md` | 11 | 0 | 1 | 0 | 0 | |
| `agents/vault/charter.md` | 77 | 5 | 8 | 0 | 10 | 3 reasons (K3); R0543 |
| `agents/vault/mail-clerk.md` | 11 | 1 | 1 | 0 | 0 | |
| `agents/vault/reader.md` | 12 | 0 | 2 | 0 | 0 | |
| `agents/vault/scribe.md` | 13 | 0 | 1 | 0 | 0 | |
| `mail/PROTOCOL.md` | 95 | 2 | 0 | 0 | 11 | 7 reasons (K2); C72, C82 |
| `mail/README.md` | 12 | 0 | 0 | 0 | 2 | |
| `method/README.md` | 6 | 0 | 0 | 0 | 1 | |
| `method/board.md` | 36 | 0 | 6 | 1 | 5 | |
| `method/change-orders.md` | 58 | 1 | 3 | 0 | 1 | |
| `method/code-style.md` | 38 | 4 | 0 | 0 | 2 | |
| `method/failure-modes.md` | 33 | 0 | 0 | 0 | 1 | |
| `method/foundations.md` | 11 | 0 | 0 | 0 | 2 | |
| `method/gap-hunt.md` | 28 | 0 | 0 | 0 | 4 | |
| `method/generated-files.md` | 31 | 0 | 0 | 0 | 1 | |
| `method/handoff.md` | 17 | 0 | 0 | 0 | 4 | |
| `method/housekeeping.md` | 14 | 2 | 0 | 0 | 0 | R0912 (amendment 1: R) |
| `method/how-the-factory-works.md` | 85 | 4 | 3 | 0 | 10 | |
| `method/inspection.md` | 42 | 0 | 0 | 0 | 1 | |
| `method/may-do-without-asking.md` | 25 | 0 | 1 | 0 | 4 | |
| `method/naming.md` | 16 | 0 | 0 | 0 | 1 | |
| `method/planning.md` | 44 | 1 | 1 | 0 | 1 | |
| `method/spec-system.md` | 95 | 0 | 2 | 0 | 8 | 3 reasons (K4) |
| `method/testing.md` | 50 | 1 | 0 | 0 | 2 | |
| `method/the-loop.md` | 40 | 2 | 4 | 0 | 4 | |
| `method/vault-layout.md` | 39 | 0 | 0 | 0 | 2 | |
| `method/vault-workers.md` | 48 | 1 | 0 | 0 | 10 | R1323 |
| `method/working-with-the-owner.md` | 67 | 3 | 4 | 0 | 20 | |
| **All 51 files** | **1,522** | **51** | **48** | **1** | **130 edits** | |

Of the table's 245 rows that change something: 51 of 72 reasons added (18 refused by the cap rows K1-K4; the
test-inspector's 3 not added, ruled 2026-12-11); 48 of 49 rules moved to code (10 of them fragments that left with the
rest of their sentence, ruled 2026-12-11; R0912 marked R by amendment 1, its words kept); 1 of 2 drops (R0707; R0543 marked R); 81 corrections, as 130 edits, plus C7
(`agents/README.md`) and C86 (`factory_mcp/server.py`); C72 and C82 marked "no change"; the 9 that change no words.
The 15 skills rendered from a changed page were rendered again (`bin/kitskills.py write`); the rulings' edits change
none of them.

**Labels: the bold off.** As signed (table.md, line 9): "a label row signed A has its bold taken off or kept as its own
row says." Of the 442 label rows, 316 say bold off; 308 have the `**` marks taken off exactly their span, the words
unchanged, the vault's charter and `method/spec-system.md` among them, three of them (R1380, R1397, R1400) on the words
C69 and C70 wrote, by amendment 1; 8 have nothing left to change (below). The 77 that say keep bold, and the 49 with no
bold to change, stay as they are. The 308 by file: agents/: component 1,
inspector charter 2, code-checker 4, test-inspector 2, test-runner 11, millwright charter 9, the millwright's overlay
template 1, the overlay template 1, planner charter 5, code-scout 7, diff-reader 1, order-writer 3, second-reader 2,
spec-reader 4, task-drafter 5, trade charter 6, housekeeper 5, implementation 7, log-reader 2, review 3, scout 2,
test-maker 12, triage 2, vault charter 8, mail-clerk 6, reader 2, scribe 6; mail/: PROTOCOL 11, README 1; method/: board
6, change-orders 8, code-style 2, foundations 1, gap-hunt 6, generated-files 8, handoff 2, housekeeping 4,
how-the-factory-works 5, inspection 3, may-do-without-asking 10, naming 5, planning 13, spec-system 39, testing 10,
the-loop 12, vault-layout 12, vault-workers 18, working-with-the-owner 13.

**The additions.** "No subagent re-checks what you wrote or ruled this order." after the sentence each names: the
trade's charter (A2), `method/vault-workers.md` (A3), the planner's charter and `method/planning.md` (A5), the
inspector's charter (A6). A1's "add nothing that was not asked for" in `agents/trade/implementation.md` only (K1
moved it out of the trade's charter). A4 was not proposed: nothing added to the millwright's. A3 in the vault's
charter too (2026-12-11), at the end of its bullet: R0535's reason now follows "the first thing you act on", so A3
comes after the reason.

**The cap rows (K1-K4).** Refused, as signed and ruled 2026-12-10 (ruling 2: a cap row signed A overrides the A of
each reason it refuses): the trade's R0286, R0288, R0293, R0341, R0306; the protocol's R0592, R0606, R0619, R0621,
R0629, R0642, R0666; the vault's R0533, R0526, R0517; spec-system's R1142, R1129, R1134. Cut: the trade charter's
"A repository's `CLAUDE.md` loads when work happens in it." and the protocol's "It waits; the watcher delivers
notices in one poke." and "It enforces this page and writes nothing to the broadcast folder."

**Words against the caps** (split on white space; a charter under 1,500, a method page or the protocol under 2,000):
inspector 1,044; millwright 1,481; planner 1,117; trade 1,492; vault 1,495; `mail/PROTOCOL.md` 1,991;
`method/how-the-factory-works.md` 1,779; `method/board.md` 1,804; `method/working-with-the-owner.md` 1,698;
`method/spec-system.md` 1,984; every other page further under. Each file is the table's As marked, without the clause a
reason ruled out would add (the test-inspector's definition, 495 of the 500 its test allows), without the rest of a
sentence cut whole and what named only it, and less one "-" for each bullet a to-code row empties (the trade's R0339;
the board's R0701, R0706 and R0697; the scribe's R0583; working-with-the-owner's R1404).

### The owner's rulings of 2026-12-11 on the rows step 2 stopped

Step 2 had stopped 13 rows whose signed words, applied exactly, would leave a broken sentence or a file over its limit.
The owner ruled each; `tests/test_v19_7_step2.py` records them in RULED, "ruled 2026-12-11: ...", and STOPPED_FILES is
empty.

- **The fragment rows: "Cut the whole sentence."** The lead-in and the rest of its sentence leave together (TAILS):
  R0504 (vault charter :72, with "except `planned` to `open`."), R0583 (scribe :29, with "the kit sets those."),
  R0697 (board :57, "by name."), R0759 (change-orders :154, "and is put in the form when it is next changed."), R0953
  (how-the-factory-works :40, "which freezes them."), R0967 (how-the-factory-works :64, to its full stop: "and refuses
  one that cannot run, with the fix; one written by hand with the Write tool is checked by the fence as it is written,
  one by Bash is not checked, and one the console finds invalid is denied with its fix."), R1139 and R1140 (one
  sentence, spec-system :83-84, with "refusing one out of the form (`spec.requirement_form`, or `"warn"`);"), R1403
  (working-with-the-owner :115, with "unless it asks `an emergency`, and a vault letter to the owner dated any day but
  today."), R1404 (:118, "toward the vault, once per letter."). The tests that hold each, as SHOWN in
  `tests/test_v19_7_step2.py` names them:
  - R0504: `bin/tests/test_review43_set.py` `test_a_task_s_kit_fields_are_refused_for_the_vault` and
    `test_planned_to_open_still_goes_through_the_opening_gate`; `hooks/write_fence/tests/run_suite.py` "v18.2 task
    note: the vault never moves the state".
  - R0583, with "The fence refuses them, and the mail folder.": `hooks/write_fence/tests/run_suite.py` "v18.3 nor a
    task note's kit-owned part [vault scribe Edit]" and "v18.3 the scribe never writes in the mail folder".
  - R0697: `bin/tests/test_v19_1_status.py` `test_a_loop_is_refused_as_it_is_filed_by_name`.
  - R0759: `bin/tests/test_v19_3_requirement_form.py` `test_an_existing_unfitting_requirement_stops_nothing` and
    `test_a_change_to_an_existing_unfitting_one_is_checked`.
  - R0953: `bin/tests/test_v19_7_to_code.py` `test_a_code_order_is_not_picked_before_its_tests_order_is_done` (its
    tests order open, then reported and waiting for the inspector).
  - R0967: `bin/tests/test_v19_2_run_form.py` `test_a_request_the_console_would_refuse_writes_nothing`.
  - R1139 and R1140: `bin/tests/test_v19_3_requirement_form.py` `test_an_unfitting_one_is_refused`,
    `test_warn_commits_it_with_the_warning` and `test_an_existing_unfitting_requirement_stops_nothing`.
  - R1403: `hooks/write_fence/tests/run_suite.py` "v14 owner mail: no second letter the same day", "v14 owner mail:
    but an emergency" and "v14 owner mail: a letter dated another day".
  - R1404: `hooks/drain_inbox/tests/test_drain_inbox.py` `test_a_trade_that_writes_to_the_owner_is_nudged_once`.
- **A sentence whose only referent was cut goes too** (WHOLE_SENTENCE): one, the scribe's "The fence refuses them, and
  the mail folder.", whose "them" was the cut sentence's task-note fields. The bullets that empty go whole with their
  "-": the scribe's (R0583), the board's (R0697) and working-with-the-owner's R1404. The sentence after R1403's stays
  ("The vault files its letters to the owner with the Write tool, so the fence can read the `Asking for:` line."): it
  names the fence, not the cut sentence.
- **The vault's charter: R0504's sentence cut whole, every other row applied as signed:** 7 to code (R0472, R0514,
  R0515, R0521-R0524), 5 reasons (R0479, R0489, R0490, R0535, R0536), the corrections C1, C2, C8, C10, C11, C12, C87,
  C88 and C91 (10 edits), and A3. 1,495 words, under 1,500.
- **`method/spec-system.md`: R1139 and R1140's sentence cut whole, its other rows applied:** C52 (two edits), C53 (the
  states table's six rows after the first, from `task_state()`), C54, C55, C56, C57 and C87. 1,984 words, under 2,000.
- **The test-inspector: "Keep 500, no reasons."** R0069, R0083 and R0085 are not added: "ruled 2026-12-11: the v19.4
  limit of 500 holds; reason not added". The definition stays as built, 495 words.
- Still stopped, with nothing to change: 8 label rows whose bold span a correction signed A took off the page, so
  the row's words are not there to take the bold off: R0907 (handoff :27, C19), R0941-R0944 (how-the-factory-works
  :14, C6), R1041 and R1042 (may-do-without-asking :17, C46), R1332 (vault-workers :51, C60). The three whose span a
  correction reworded, R1380, R1397 and R1400, lose the bold on the corrected words by amendment 1 (below).

### Amendment 1, signed 2026-12-11

Package 17 (the review of step 2) proposed marks for the rows step 2 stopped; the owner kept his answers of
2026-12-11, and `docs/build/v19.7/amendment-1.md` records each row's old and new mark with its sentence before and
after. **The owner signed it on pull request 50, 2026-12-11:** "signed amendment 1 as written, sha256 4b1e9328...".
`docs/build/v19.7/signed.sha256` quotes his line word for word with its link, beside his first;
`docs/build/v19.7/amendment-1.sha256` holds the hash he signed, and the guard fails on any edit of the amendment.

- The fragment rows and R1139/R1140: "C: the whole sentence leaves", as applied above. R0504's "except `planned` to
  `open`" is held by code only (`test_planned_to_open_still_goes_through_the_opening_gate`); R0967's "one by Bash is
  not checked" by nothing.
- R0489 stays A; the vault's charter and spec-system's other rows A, as applied; R0069, R0083, R0085 R.
- **R0912 is R:** "one repository a housekeeping." is back in `method/housekeeping.md`, bold, and the sentence before it
  ends "due;" again. No test shows `factory housekeep start` refusing a second start.
- **R1380, R1397, R1400:** "Still waits:", "It is written for a design session to read with the owner:" and "Run
  requests are not mail:" in `method/working-with-the-owner.md` lose their bold.
- The other 8 label rows: nothing to do. `method/housekeeping.md` is 528 words after it; no other count changes.

### Rules no hook enforces yet

The 18 "new hook" rows keep their words; each waits for a hook: R0029 (inspector: a run request by its form),
R0153 and R0159 (millwright: start or direct a project's agent; edit its own rules), R0197 and R0224 (planner: a
requirement word for word; write to the owner), R0325 (trade: a subagent never commits), R0362 (housekeeper: a
file the kit never serves), R0376, R0378, R0381 (implementation: the frozen tests; no tests of its own; the vault
and the mail folder), R0447, R0449 (test-maker: test files only; the vault and the mail folder), R0525 and R0529
(vault: 400 words; a letter it did not write), R0557 (mail clerk: another's mailbox), R0995 (no agent stops or
reconfigures the factory), R1051 (`sudo`, `chattr`), R1324 (one scribe at a time). **496 kept rules and 246 labels
are held by their words alone** (742 of the 1,522 kept rows: Held by begins "prose only" in the table, some with a
test that holds the words); the rest are held, in whole or part, by the code named there.

A program the vault or a scribe runs can write past the write fence, which reads a Bash command by its text: the
board's record file, or a second letter to the owner the same day; the kept words tell each to use `factory board` and
the Write tool. A run request written by Bash is unchecked until the console reads it, which denies an invalid one
with its fix; the kept words tell an agent to file one by its form, `factory board run`, never a script.

**A run's exit status is held only in part.** R1413 and R1659 ("Never end a block by reporting `$?`") left the words
as signed, but the console (`bin/fleetruns.py`) refuses only a literal `$?` or `${?}` on a block's last line: `rc=$?`
on one line and `echo "exit=$rc"` as the last passes, and that run looks green. For a later brief: the console runs a
block so that a failing command fails it whatever its last line prints (`set -e`, or each command's exit kept), or at
least refuses a last line that prints a variable the block set from `$?`.

### Fixed on the way

- `agents/README.md`'s rosters said five trade subagents and the vault's two readers; the code lists seven and three
  (C7, the audit's H2 hunks), and the inspector's context is 200,000.
- `factory_mcp/server.py`'s comment named the retired orchestrator (C86).
- `tests/test_v19_7_table.py` reads the files and the tests the table was made from at the signed commit, so step 2
  does not unmake its own record; CI's history job runs it. Step 1's guard (`tests/test_v19_7_step1.py`) is turned
  into step 2's (`TheGuard` and `TheBase` in `tests/test_v19_7_step2.py`): a file of the three folders differs from
  its hash when step 1 began only where a signed row was applied.
- The enforcement review of step 2 (2026-12-11): the guard holds each skill to the rendering of its page
  (`bin/kitskills.py check`); each keep row's words are in its file, or the correction signed A that rewrote them is
  named (`test_keep_rows_keep_their_words`); the refused rows are checked byte for byte, bold included; a skip for want
  of history says why; `docs/build/v19.7/signed.sha256` quotes the owner's line with its link; and
  `tests/test_v19_7_release.py` walks `upgrades/v19.7.toml` on a fresh factory.
- The second review of step 2 (package 18, 2026-12-11): `docs/build/v19.7/files.sha256` holds every file of the three
  folders as reviewed, and the guard compares the tree with it (a later release changes a file by changing the record
  in the same commit); amendment 1's hash and the owner's line are pinned in the test, anchored to `6165cb7`, and its
  mark tables are held to the test's lists; R0069, R0083 and R0085 are checked byte for byte, bold included; R0953's
  test shows the tests order reported, waiting for the inspector.
- **Not fixed, reported:** `method/planning.md:16` names `factory install`, which is no command; no signed row
  changes it, and ruling 6 adds no word the table does not sign.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| A reason clause's place | each reasoned rule | after the rule, in its sentence; a rule's last mark gives way to ":" (or "," before "since" or "so"), "; " where the sentence has a colon already |
| A label row's bold | each of the 308 label rows whose note says bold off | the `**` around exactly the row's span taken off (for R1380, R1397, R1400, the corrected span, amendment 1); nothing else |
| Labels in the bold lists | `LABEL_OFF` in `tests/test_v19_2_pages.py` and in `test_v19_3_k9_pages.py` and `test_v19_3_planner_pages.py`; the pins in `test_method_mail.py` and `test_v19_3_review45_pages.py` | "label, bold off (v19.7)" with its row; 55 taken out of `tests/fixtures/v19_1_bold.json`; the v18 fixtures as they shipped, found through `LABEL_OFF` while the words are on the page and not bold |
| A capital where a to-code lead-in left | the next word ("A second pick is refused.") | capitalised; no word changed |
| Bold around a corrected rule | C1, C16, C17, C25, C32, C33, C36, C89 and the like | kept |
| A bullet a to-code row empties | R0339, R0701, R0706 with R0707; R0583, R0697, R1404 | removed whole, with its "-" |
| Where a cut sentence ends | the ten fragment rows | at its full stop: R0967's runs past its semicolon to "denied with its fix." |
| A sentence left after a cut one | the scribe's "The fence refuses them, and the mail folder." (only referent cut); working-with-the-owner's "The vault files its letters to the owner with the Write tool, ..." (names the fence) | the first taken out, the second kept |
| A3 beside R0535's reason | the vault's charter, the bullet on a worker's "done" | the reason first, then A3, at the bullet's end |
| C56's bold | `method/spec-system.md`, a goal | the whole corrected sentence bold, where "**A goal is a phase:**" was |
| A quote line a to-code row shortened | the vault's charter, "> A change the kit" | left on its own line, as the table counts it |
| A1's half in implementation.md | after "Distinguish what you verified from what you inferred." | its own sentence, "Add" capitalised |
| A line made longer by a row | the changed paragraph | rewrapped at 120 columns; words unchanged |
| C86's words | `factory_mcp/server.py` comment | "retired stems (v19.2): work and inspections are board orders" |
| Bold rules the table moved to code, or a correction took off | `tests/test_v19_2_pages.py` REMOVED | listed with "to code (v19.7)" (R0042, R1413; the vault's R0472, R0504, R0514, R0515, R0521-R0524; R1403, R1404) or "corrected (v19.7)" (C6's four names; C11's "400"), each with its row |
| Bold rules a correction reworded, or whose reason took their last mark | `tests/fixtures/v19_1_bold.json`, and `REWORDED` in `tests/test_v19_2_pages.py` for the earlier fixtures | the words now, each with its row (36: the vault's seven and spec-system's two on 2026-12-11; spec-system's in v18.1's fixture only); amendment 1 moves C69's and C70's three labels from `REWORDED` and `v19_1_bold.json` to `LABEL_OFF`, in their words now |
| A test that pinned a sentence the table changed | `tests/test_agents.py`, `tests/test_method_mail.py`, `tests/test_v19_4_inspection.py`, `tests/test_v18_3_pages.py`, `bin/tests/test_v19_4_inspector.py`, `bin/tests/test_review27.py`, `bin/tests/test_v18_5_provisional.py`, `bin/tests/test_v17_8_fresh.py`, `bin/tests/test_v17_6_subagents.py`, `tests/test_v19_3_planner_pages.py` | the table's words; a rule moved to code or a line a correction removed is asserted absent |
| The tests that show a to-code rule refused | `bin/tests/test_v19_7_to_code.py` and those named in step 2's SHOWN | five new; the rest the kit's own |
| R0912's words, back by amendment 1 | `method/housekeeping.md` | where they were signed, bold, after "due;" |
| The millwright's upgrade note | `upgrades/v19.7.toml` and "What each agent will notice" | no import clause: C2 leaves its alarm with the owner, `issues` being its own mailbox |
| A keep row a correction rewrote | `REWRITTEN` and `ACROSS_ITEMS` in `tests/test_v19_7_step2.py` | 54 named with the correction that rewrote them; 6 found in the whole file, their words across list items or in a code block |

### What each agent will notice

- **Trade:** picking a code order before its tests order is done is no longer in its charter (the board refuses
  it); an import that names a renamed page, or does not resolve, is a letter to `issues` (C1, C2); no letter is
  edited or deleted, its own included (C76); no subagent re-checks what it wrote. Its implementation subagent adds
  nothing not asked for.
- **Planner:** an order's number, picking an order and ruling are not in its charter (the board refuses each); one
  order in two phases where `board.tests_and_code` is "one"; an import that names a renamed page, or does not
  resolve, is a letter to `issues` (C16, C18); no letter is edited or deleted, its own included (C76); no subagent
  re-checks what it wrote.
- **Inspector:** reasons for what it never does; mail as a mail order; an import that names a renamed page, or does
  not resolve, is a letter to `issues` (C17, C18); no letter is edited or deleted, its own included (C76); no
  subagent re-checks its rulings.
- **Millwright:** two reasons; no letter is edited or deleted, its own included (C76); the protocol allows its two
  letters to the owner, the install report and the morning summary of `issues` (C75). Its own import alarm still goes
  to the owner: `issues` is its own mailbox (C2).
- **Vault:** reading component code, its lanes, the page caps and the kit's task fields are no longer in its charter
  (the read hook, the fence, the page-cap hook and the board hold them); reasons for four rules; its own provisional
  decision under "A gap" is a decision it may write; mail as a mail order; the kit sets a goal ready for review; no
  letter is edited or deleted, its own included (C12, C76); retiring a broadcast or a mailbox is the owner's, not the
  vault's (C77); a design session sends it its gaps and it files them (C39); an import that names a renamed page, or
  does not resolve, is a letter to `issues` (C1, C2); no subagent re-checks what it wrote or ruled (its charter and
  `method/vault-workers.md`, A3); eight labels lose their bold. Its reader loses two lines (R0566, R0567) and its mail
  clerk one (R0558) that the read hook, their tools and the fence hold; its scribe loses the task-note line and the
  mail folder, which the fence holds.
- Every type reads the corrected method pages: a correction says what the kit does today, and a sentence the code
  holds is gone whole (a loop of orders, R0697; a code order's opening, R0953; the form's check, R0967; the
  owner-mail fence, R1403; the drain's nudge, R1404; a requirement's form, R0759, R1139 and R1140).
- **A repository's `CLAUDE.md`:** the template, `agents/component/CLAUDE.md`, gains R0006's reason (a frozen test
  belongs to the inspector's ruling). `factory new` writes one only in a repository that has none, so a repository's
  own keeps its words; no `upgrades/` change rewrites it.

### Upgrading from v19.6, in order

1. Stop the fleet: `factory down`.
2. Apply: `factory apply kit v19.7`; the millwright installs `upgrades/v19.7.toml` in its window, then `factory
   verify`.
3. Start the agents: `factory up`.
4. Each reads its upgrade note once.

## v19.6

**v19.6: the week is paced to its reset, subagents are limited and measured, effort is a setting, and Efficiency
shows what each Opus seat costs.** From claude_code_dev's V19.6 brief, the sixth of seven that end in v20. **It changes
no agent's charter, method page or subagent prose:** settings files and subagent front matter only. **No `upgrades/`
file:** no agent's files change in words, so no agent needs a letter about this release.

### What changed

- **The pace line (K1).** For the weekly limit the factory may have used, at any moment, the share of the week
  elapsed x (`gate.threshold` - `gate.owner_reserve`) + `gate.pace_lead`, never more than `gate.threshold` -
  `gate.owner_reserve`. At or above the line and under the ceiling the factory **holds**:
  - **goes on:** an order picked before the hold, through its verdict, its fix after a denial, its merge and its
    clear; an order waiting for its verdict; letters to the owner; every owner's command;
  - **does not start:** a new work order (none is told to an agent, and a pick is refused with the reason and when
    picking resumes), a planner job, a housekeeping, the morning pass.
  A hold lifts when the reading is `gate.pace_resume` points under the line; each waiting agent is then told once.
  A hold is said once when it starts and once when it lifts. With every agent idle a stale reading under the line
  lifts the hold, as a stale reading under the threshold allows today. **`gate.threshold` stays the ceiling** and
  behaves as before: nothing is started. **The owner is never held:** his mailbox, his commands, his own sessions.
- **Every limit read (K1).** The meter keeps every window the status line reports (`five_hour`, `seven_day`), each
  merged on its own, and the gate shuts on whichever is at `gate.threshold`. **Only the weekly limit has a pace
  line.** A window of another shape (the gateway's `spend_limit`) is skipped. A missing, stale or malformed reading
  decides as before. A reading whose reset moved by seconds is the same window.
- **A mid-week install (K1).** `factory apply kit` takes the week's reading as it crosses v19.6; until the next reset
  the line runs from that reading to the ceiling at the reset, so an install never holds a fleet because the week is
  already ahead of the line.
- **No session resumes by itself (K1).** Every agent's settings carry `autoContinueAtUsageLimit: false`. `factory
  check` names a user or managed settings file that sets it true, since those win over a project's file.
- **Health (K1, K2, K3):** the reading against the line and the ceiling, in points, whether the factory holds and
  when picking resumes; a subagent definition never measured, and a start over `agents.start_size_warn`; once, a type
  whose last session reported another model than the one before it. None of these wakes anybody.
- **Subagent limits (K2).** `[subagents]` `concurrent` (3) and `depth` (1: a subagent starts none), and
  `[subagents.<type>]` per agent type, rendered into each type's settings file as `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`
  and `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` (Claude Code 2.1.217 on).
- **`factory probe [--yes]` (K2),** the owner's: starts each subagent definition once, headless, with a brief that
  asks for nothing, and records what it loaded in v19.4's start-size record, marked as a probe and never an order's
  cost. Without `--yes` it says how many sessions it would start and starts none. It is refused while the gate is
  shut or the factory holds. It never runs on install or upgrade.
- **Subagents by day (K2):** on Efficiency, each subagent type's runs and tokens, seven days, in the factory's time
  zone, and over fourteen the share of its own tokens spent on an order ("Its tokens on an order"; not the tokens of
  the orders it served).
- **Effort (K3).** `[effort]` gives each agent type its level, rendered as the settings file's `effortLevel` (low,
  medium, high, xhigh), and `[effort.subagents.<type>]` each definition's `effort:` front matter (low to max). The
  default is `medium` for each, the level the models the kit names run at today, so nothing changes (the CLI's
  model configuration page, code.claude.com/docs/en/model-config.md, "Adjust effort level": "Fable 5.2, Opus 5.5,
  Sonnet 5.5, and Haiku 5.5 default to `medium`", the Opus seats included); the 19 released
  definitions carry `effort: medium` written out. A level the CLI does not document, `max` for an agent, an unknown
  type or an unknown definition is refused when `factory.toml` is read. A level is rendered at a session's start only
  (`factory init`, `new`, `apply settings`, the install); a definition's from the next delegation. The ledger, the
  sessions, the order rows and each subagent run record the effort beside the model.
- **The Opus figures (K4).** Efficiency's figures, each naming its unit:
  - **Opus's share of all the week's weighted tokens,** order or not. **This changes the headline's base** (data
    decision 3 of #47's review): v19.5 gave Opus's share of order tokens only, and the vault's work is not all on
    orders. With no history store there is no share.
  - **Each Opus seat's share of all the week's weighted tokens,** apart: the vault's own session; the planner's spec
    and phase jobs with their subagents; the `test-inspector`. A seat that ran on another model says so.
  - **An order's cost in points of the weekly limit,** beside its tokens: each rise of the meter between two readings
    of one reset week, shared by the weighted tokens spent in it. **Labelled an estimate** wherever it is shown, and
    when another order shared a rise the label says how many.
  - **Tests orders and code orders apart:** orders, weighted tokens, the middle order, and points.
  - **Denied orders:** the first pass and the second, split at the denial.
  - **A day holding rows `factory ledger repair` marked** reads incomplete, not quiet, here and in the subagent days.
- **Cache-write weights per lifetime (K4).** `monitor.token_weights` gains `cache_write_5m` (1.25) and
  `cache_write_1h` (2), the documented charges, replacing the single stand-in (1.25 for every write);
  `monitor.cache_lifetime` says which a row's writes had: an agent's own session `1h`, a subagent's `5m`. **Weighted
  figures rise** where agents write cache: in the sample, an order of 373.5k weighs 441k. A table with the old single
  `cache_write` still weighs both lifetimes with it.

### What the CLI could not enforce, or the kit does not

- **The lifetime of a cache write** is not in the usage the ledger reads: the split is taken from the documented
  defaults (a subscription within its plan's usage: the main conversation 1h, a subagent 5m), not measured.
- **A user or managed `autoContinueAtUsageLimit: true` wins** over the project file the kit renders. `factory check`
  names such a file; it cannot change it.
- **`CLAUDE_CODE_EFFORT_LEVEL` in an agent's environment** overrides both the settings file and a definition's front
  matter. The kit never sets it; a factory that does loses the per-definition levels.
- **An agent's `max` effort** has no settings key (`effortLevel` takes low to xhigh), so it is refused for an agent;
  a definition can take it.
- **An order's points** are the meter's movement shared by tokens: the owner's own sessions and work outside any order
  move the same meter, and take their part of a rise.
- **A probe session runs with the agent's own hooks off** (`--settings '{"disableAllHooks": true}'`), and with its
  status line off, so it writes no meter reading. The machine's managed hooks stay on: the write fence and the fleet
  commands' refusal judge the probe session as the agent whose folder it runs in. The hooks page
  (code.claude.com/docs/en/hooks.md) says `disableAllHooks` set outside managed settings "can't disable managed hooks";
  the settings reference says it turns off "hooks, a custom status line, and a custom `@` file suggestion command".
  (The second review of #49, gate 5: this line said the fence was off too.)
- **The effort recorded** beside a model is the level `factory.toml` held when the collector started: after a change
  to `[effort]` and its rendering, the ledger, the sessions and the runs record the old level until the collector
  restarts. The level a session ran at is the one rendered; the record is what lags.
- **Some stored figures keep the weights of their time.** Efficiency's figures and an order's cost are weighed from the
  ledger's token kinds when they are drawn, so they rise for the whole history at the install. History's per-minute
  tokens (the store's `usage`) and a subagent run's stored total were weighed when written and keep the weights of
  their time: a span across the install mixes a cache write's 1.25 and 2.

### Fixed on the way: the first review of #49, the gate half, each red first

Tests in `bin/tests/test_v19_6_review49.py` and the fence suite's `review_49_gate` group.

1. **A clear in a hold, with nothing on the agent's list that goes on, is the clear alone.** The loop typed "pick the
   top open order" after it, and the pick was refused; the agent is now `listening` and told once when the hold lifts.
2. **An agent told just before a hold, its pick then refused, is not named "told of X, nothing picked" on Health.**
   During a hold only work that goes on (picked, reported, a merge) counts as told.
3. **`[gate]` values out of their range are refused when `factory.toml` is read**, as effort levels are: `pace` not
   true or false; `pace_lead`, `owner_reserve` or `pace_resume` not a number of 0 or more; `owner_reserve` not under
   `threshold`. **A pace line at 0** (no lead at the week's start, no ceiling) holds nothing.
4. **`pace = false` is described as it is**: the pace off, every limit still read. The CHANGELOG, `factory.toml.md`
   and the settings' comment said it gave the gate as v19.5 had it; a five-hour window at the threshold shuts the gate
   either way. Whether `false` should also leave the five-hour window unread is the owner's to decide.
5. **The fence's refusal names the limit that shut the gate, at its own reading**: "Factory stopped at 95% of its
   five_hour limit", not the week's 40%. A five-hour window alone in the meter refused with "the fence itself failed:
   TypeError"; it is now the usage gate's refusal. The week's shut reads as before; the rule line names every limit.
6. **One bad window no longer throws away the reading.** The status line checks each window alone and drops a bad one
   other than the week's (a null field, an ISO `resets_at`), so the week is still written; only a bad seven-day
   reading prints `week ??`.
7. **`factory probe` runs each session with the agent's hooks off**, in the agent's folder (its CLAUDE.md, so the start
   size is the agent's): the Stop hook no longer hands the probe the agent's letters, and its start and end are not
   stamped as the agent's. The gate and the pace are read before each session; one that shuts mid-run stops the rest,
   refused, with how many were not started.
8. **Small things.** A hold that ends at the weekly reset is said ("the hold lifted: the weekly limit reset"). A pick
   refused in a hold says "refused:" once. The planner's floor line in a hold says the factory holds to its pace, not
   that the gate is shut. "Not told, the factory holds to its pace" is said once a hold for the same orders, not every
   pass.
- **Health's pace line names its unit** (figures finding 7): "60 points of the week used, the line at 21, the ceiling
  87"; at or over the ceiling it says "the gate is shut until <reset>", not "holding to the pace". With an owner's
  reserve the ceiling is under the threshold, and a reading between the two is still a hold to the pace.

### Fixed on the way: the first review of #49, the figures half, each red first

Tests in `monitor/tests/test_v19_6_review49_figures.py`, `work_opus.test.js`, `work_spend.test.js` and `work_health.test.js`.

1. **A subagent's model is recorded for every type,** from its trial, its override or its definition's own `model:`
   line, and only `inherit` takes the parent's. Before, only a trade's subagents were looked up, so the vault's reader
   and scribe and the planner's readers were recorded on their parent's Opus.
2. **A moved model compares each agent with its own last session,** and the planner's spec and phase jobs apart from
   its orders, since they run on two configured models; names are compared without regard to case. Before, two
   trades on two models raised "moved" at every alternation. A move stands on Health for a day from the session that
   moved, and names the agent.
3. **Figures that could not be read say so:** with no history store, or one that fails, the Opus share, the seats,
   tests and code, and the denied passes read "could not be read: <why>", not "no tokens this week".
4. **The subagents-by-day column is "Its tokens on an order":** the share of the type's own tokens spent on an order,
   which is what it counts. The line above says so.
5. **An order whose minutes the meter did not read across is "a partial estimate":** a reading that starts late, or a
   reset in the middle, left part of its cost unpriced under the same label.
6. **A probe's session never reaches the ledger.** The monitor hears a session only through the mod's hooks, loaded
   from the plugin path `factory up` sets in an agent's pane; the probe runs from the owner's shell with every hook off
   (the gate half, 7).
7. **Health's pace line names its unit,** in the gate half: its words are the watcher's.
8. **The recorded effort and the stored weights** are said above, under what the kit does not do.
9. **Small things.** "about 1 point". The seats line adds the rest of the week, so the parts add to the whole. The
   sample has a denied order's two passes, the subagent days, and Health's pace, a moved model and the subagent
   definitions; drawn, it showed those four lines over each other and the order list, and they are now one block
   under it.

### Defaults one edit can undo

| Default | Where | Value |
| --- | --- | --- |
| The pace line in force | `gate.pace` | `true` (`false`: the pace off; every limit is still read, so a five-hour window at the threshold still shuts the gate, which v19.5 did not read) |
| Points the factory may run ahead of the line | `gate.pace_lead` | 12 |
| Points held back for the owner | `gate.owner_reserve` | 0 |
| Points under the line before a hold lifts | `gate.pace_resume` | 2 |
| Subagents at once, per agent type | `subagents.concurrent` | 3 |
| How deep subagents nest | `subagents.depth` | 1 (a subagent starts none) |
| Each agent type's effort | `effort.<type>` | `medium` |
| Each subagent definition's effort | `effort.subagents.<type>.<definition>` | `medium` |
| A five-minute cache write's weight | `monitor.token_weights.cache_write_5m` | 1.25 |
| A one-hour cache write's weight | `monitor.token_weights.cache_write_1h` | 2 |
| Which lifetime a row's writes had | `monitor.cache_lifetime` | `{agent = "1h", subagent = "5m"}` |
| A reset that moved by less than this is the same window | `usage_gate.SAME_WINDOW_SECONDS` | 3,600 seconds |
| Subagent days on Efficiency | `work_source.SUBAGENT_DAYS` | 14 days read, 7 shown |
| A probe session's limits | `fleetprobe.TIMEOUT`, `--max-turns` | 600 seconds, 3 turns |
| A probe session's settings override | `fleetprobe.HOOKS_OFF` | `{"disableAllHooks": true}` (the review of #49) |
| A pace line at or under 0 | `usage_gate.pace` | holds nothing (the review of #49) |
| "Not told" during a hold | `theloop.loop_pass` (`held_untold`) | said once a hold for the same orders (the review of #49) |
| How long a moved model stands on Health | `work_source.MOVED_SHOWN_SECONDS` | a day from the session that moved (the review of #49) |

### What each agent will notice

- An agent told no new order during a hold, then told once when it lifts; a pick in a hold refused with the reason and
  the time picking resumes. An order it already picked goes on. A clear in a hold is the clear alone, with no line
  asking it to pick.
- A refusal of the usage gate names the limit that shut it and its reading.
- No session waits at a usage limit and continues by itself.
- At most three subagents at once, and none nested, unless its type's settings say otherwise.

### Upgrading from v19.5, in order

1. Set `gate.owner_reserve` and `gate.pace_lead` in `factory.toml` if the defaults (0 and 12) do not suit.
2. Render the settings: `factory apply kit` (or `factory apply settings`), before any agent starts.
3. Start the agents.
4. Run `factory probe` once: it says how many sessions it will start; `factory probe --yes` starts them.
5. Read Health: the pace line, the probe's start sizes, any definition never measured.

## v19.5

**v19.5: the dashboard's eight screens show the new board.** From claude_code_dev's V19.5 brief, the fifth of five that
end in v20. The collector reads the board's record once and serves one document, `GET /api/work`; every screen words it
and works out no figure of its own. **Without a board record each screen keeps its old view**, and the look is
unchanged: the same tokens, type and colours, amber the owner's, red stuck, purple moving.

### What changed

- **The data, once (K1).** `monitor/collector/work_source.py`: phases (finished, open, planned, being planned, with the
  four planning steps and their counts), goals, tasks and orders with what holds each (you, a run, the vault, another
  agent, another order, nothing it can name, stuck) and its age, each order's cost with each subagent run's part, each
  agent's job list in the kit's rank, the unplanned board, the resolution doc, change orders, and the orders confirmed.
  The figures file carries it; the data tools `orders` (now by status, agent and what holds them), `gaps`, `phases`,
  `order_cost` and `resolution` read it. A task's orders include v19.3's check order (`kind: met`), so an all-met
  task shows the inspector's order and a denied check is stuck on its goal's bar.
- **Board (K2):** three views behind a switch, remembered in the browser. By goal: the phase's line, each goal's bar of
  orders by status (each status in words), each task's what-holds-it box and its orders in order. By agent: each job
  list in rank, with the week's runs, answers and verdicts. Unplanned: the gaps with you, with the vault and the
  planner's, then what else the planner found. The run-request banner, the queue and the handled list stay.
- **Roadmap (K3):** by phase, oldest first: the finished phases with the kit's upgrades by day, Now, the open phase
  (each goal's orders done and requirements proven, the orders held on you), then the phases planned and being planned
  with their four steps as counts and their open gaps by holder.
- **Design (K4):** gaps found in build per requirement, this phase against the last; the phases as a table; the
  unplanned board in small; open gaps over fourteen days on one scale with each change order marked; the open phase by
  kind; the resolution doc; open questions, oldest first, with the orders each holds; change orders. The defaults
  against rulings and the next goal stay.
- **Efficiency (K5):** each order confirmed in the last four weeks as one mark by its weighted tokens, with the middle
  and the 85th of 100, by agent type; the agents this week, own session beside subagents, tokens per requirement and
  rework; four figures (tokens an order by type, Opus's share, verdicts denied, start sizes). The tables before them
  fold under By release; nothing is removed.
- **Health (K6):** at the top, one line (stuck, held on you past `board.held_limit_hours`, held on others past it);
  the waits by age on one scale, twice the limit, a wait past it drawn at the edge with its age; orders confirmed each
  of fourteen days with the middle day, today fainter; each repository's housekeeping against
  `housekeeping.every_days`, red when older, and what it returned; mail this week by kind, letters and words each day
  (a day with none is zero), the wrong form, what waits unfiled. The mail screen below is as before.
- **Lanes, Mail, History (K7):** a lane names the order its agent has picked and its status; a subagent's lane its
  parent and its own model. Each letter carries its kind (Health's classifier: hands, decision, awareness, none), with
  a filter by kind beside Unhandled and All. History marks the kit's upgrades and counts the orders confirmed in its
  window.
- **Samples (K8):** the dev server serves `samples/fleet-monitor-work/sample-work.json` (`tools/work_sample.py
  --write`, synthetic) with every case the screens draw; the snapshot sample's letters carry a kind.

### What a screen no longer shows, and where it went

- **Board and Roadmap with a record:** the v11 rows of tasks and the v11 spine of goals give way to the views above; a
  task's row still opens its requirements from `/api/board`.
- **Efficiency:** the agents, model changes and trials, design gaps, startup and outside-the-fleet tables fold below
  By release, closed by default; "The vault's work" stays open in By release, above the fold.
- **Board with a record:** the colour key under the summary, the summary's "waiting on a stale agent" and "in a loop"
  counts, and the phase card's week change are gone. A task row's expand opens its requirements only where
  `/api/board` has the same task id.
- **Roadmap with a record:** the "waiting on you" box, the month headers and the targets are gone; the open phase
  says how many orders are held on you and the oldest. The toggles, the key, each goal's bar and % and its expand to
  spec coverage came back by the owner's ruling (below).
- **Design with a record:** the old phases table's catch rate, gap hunt and backfilled columns, and the by-kind chart
  over goals, are gone. The by-kind view is the open (or last) phase's only.
- **Health:** the mail panel's "Unanswered over a day" reads "Unfiled over a day" (a word, not a loss).

### Fixed on the way: the review of #47, each red first

The data half:
- **1:** a run request past the limit is held on the owner on Health's top line, never "on others".
- **2:** "this week" counts an order in the week the record ended it, so orders the cost record never sees end
  (merge, mail, issue, answer, gap) stop counting forever.
- **4:** a cost row picked before the store counted is not a mark, and "counted since" is the store's own start. Where
  the store holds no subagent run, Efficiency says that subagent runs count from v19.4.
- **5:** "By agent" shows the planner's job list (stuck orders, then tasks to order), named as its own list names them.
- **6:** a task the planner will never order (an owner's or the vault's chore) says so, and leaves the planner's table.
- **7:** a change order names its sender from the vault's commit ("From keeper; applied whole").
- **8:** Health's day counts, the phases' opening days and the Design screen's days are the factory's time zone.
- **9:** "each order confirmed" marks come from the inspector's confirms, at the confirm.
- **10a–h:**
  - the record and its log are read under one lock;
  - a document that cannot be built is a 503 with its reason;
  - the fold also drops finished phases' tasks, then confirms over a year old;
  - the data tools say why they have no rows;
  - `order_cost` lists a finished phase's orders too;
  - an order's subagent runs fold into parts that fit;
  - the kit's own answers are not counted answered;
  - an order whose model changed takes the model that spent the most.
- **10i:** the test file's `__main__` block moved to the end.
- **`floor.stuck_jobs`:** it sorts by number. Before, a job-N id raised, and wo-10 sorted before wo-9.

The screens half:
- **2:** Health's top line names each order it counts, with its action and its task.
- **3:** the stuck box's command names the order.
- **4:** a task a gap holds says HELD ON the gap.
- **5:** held on the owner is amber in a goal's bar, and a goal card's edge says its state.
- **6:** the Board's top panel lists what needs the owner.
- **7:** a task in the hash opens By goal.
- **9:** what the planner found is four tiles.
- **10:** the kit's upgrades are marked on Health's and Efficiency's time axes.
- **11:** an outlier day is capped and labelled on Health's letters and words charts.
- **12:** Health's new block has the page margin.
- **13:** no amber where nothing needs the owner.
- **15:** the Roadmap draws the record when `/api/roadmap` fails.
- **17:** the brief's words, and spec links read as words.
- **18:** this section's missing lines, above.

Data decision 3 (Opus's share of all the week's tokens) is settled in v19.6.

### The owner's rulings of 2026-12-05, built

- **`gap escalate <gap-n> --why "<why>"`:** the reason is required, kept on the gap (cut at 400 characters), and
  shown as "why it came" on the Unplanned board, in `factory board unplanned` and in the data tools. A security
  finding the housekeeper escalates gives its own reason. **This is a kit change in a screens release:** `bin/`,
  `method/board.md`, `method/change-orders.md` and `agents/vault/charter.md` change their usage lines. No
  `upgrades/v19.5.toml`: the charter reaches a factory through its import.
- **Kit-made orders** (merge, mail, answer, gap) are counted on Health only, not in the Board's totals. Each screen
  says under its figures what it counts.
- **The Roadmap from the record** has its toggles back (Finished, Open, To come, each with its count, saved as
  before), the key, each goal's bar (as the Board's) with its share of requirements proven, and the expand to its
  spec coverage from `/api/roadmap`.
- Screens 14 ("Next goal") and 19 (stripes) stand as built: the owner's "go with your defaults".

### Fixed on the way: the second review of #47, each red first

The screens half:
- **1 (blocking):** the Board's "Needs you" lists each gap escalated to the owner, with what is missing, its age, a
  link to Unplanned and the action; its count includes them.
- **2:** Design's chart says its days are the factory's, not UTC.
- **3:** a deep link scrolls once both the record's view and `/api/board`'s part are drawn, then after the layout.
- **5:** a capped day's figure is drawn once; the commands on Needs you and Health's list do not break inside; the run
  request's hold box names `factory deny` beside `factory run`.
- **6:** the Roadmap's open gaps "with you" are amber.
- **On the way:** the `--why` hint in the vault's refusal of `done` on a gap order had unescaped quotes, so the
  refusal crashed with NameError instead of naming `gap escalate`; the kit suite caught it.

The data half:
- **1:** a phase opens at the hour of its sign line in the log, else at the start of the UTC day the kit wrote; never
  that day read in the factory's zone.
- **2:** an order picked now is worked now, even when its cost row ended at a denial.
- **3:** the planner's list on By agent carries its phase jobs; a row names its task once; the empty text says what
  the record's list holds (its spec jobs read git and are not shown).
- **5a–c:** the change orders and "counted since" print the factory's days; cost per requirement counts confirmed
  orders' covers only; where v19.4 falls inside the marks' 28 days, Efficiency says subagent runs count from its day.
  The upgrade marks on Efficiency's time axis stay at the UTC day's start.

### Defaults one edit can undo

- An order's subagent runs in `order_cost`: grouped by name and model, and the largest 11 parts shown apart
  (`PARTS_SHOWN` in `factory_mcp/figures_tools.py`).
- The work document's fold, in order: done orders, then finished phases' tasks, then confirms over a year old.
- A goal card's edge: held on you, then stuck, then moving or done, then held on others.
- The Board's "Needs you" panel: run requests, then the rest held on the owner, then the gaps with the owner, then
  stuck orders, oldest first in each (`OWNER_ORDER` in `work-logic.js`).
- Health's charts take Efficiency's outlier rule (scale-logic).
- A task in the address opens By goal for that visit, and the remembered view is unchanged.
- An escalated gap's reason is cut at 400 characters (`unplanned.py`).
- The Roadmap's record toggles are saved under the v11 toggles' key, `fleet.roadmapShow`.
- A deep link scrolls two frames after both parts of the Board are drawn.

### What each agent will notice

Nothing: no agent's files change, and there is no `upgrades/v19.5.toml`.

### Upgrading from v19.4

Restart the monitor. Figures with no data before the upgrade (order costs, housekeeping) say from when they count;
nothing is backfilled. With v19.4 not installed, the housekeeping panel says it waits for the housekeeper's record and
an order's cost shows its own session only.

## v19.4

**v19.4: the inspector rules from what its subagents return, a merge is an order, and a trade keeps its repositories
tidy.** From claude_code_dev's V19.4 brief, the fourth of five that end in v20. **The inspector's own session reads no
code and runs no suite:** three subagents read the tests, run them and read the code, and it rules from what they
return. Every subagent's model is a default the owner can change, and the monitor records what each subagent run costs
on the order it worked.

### What changed

### The inspector's three subagents and its page (K1, K2)

- **`test-inspector` (opus)** reads a tests commit against its requirements, with the checklist moved word for word
  from the charter; **`test-runner` (haiku)** runs a suite in a throwaway copy, with the command and the commit
  recorded; **`code-checker` (sonnet)** reads a code commit against its order, one requirement a brief. The `scout`
  stays (haiku).
- **`method/inspection.md`** is the inspector's procedure, with three skills rendered from it: inspect a tests order,
  inspect a code order, work a merge. The charter keeps what the inspector is and is shorter than before. v19.3's
  check order (`kind: met`, an all-met task's) has its section there, carried by the code-order skill: one
  `code-checker` for each requirement at its `met::` place, confirmed only if each meets.
- **The inspector reads no code and runs no suite in its own session, and the read hook enforces it** (`INSPECTOR_OWN`):
  no file in a trade's crew, no search of a folder holding one, no command run in one or naming a path in one, but a
  listing, `git` that reads what changed and never the code, and the kit's own `factory`. A call made inside a
  subagent carries the CLI's `agent_id` and is read as before.
- **A type's forms are installed with its skills** (`FORMS_BY_TYPE`): an agent made new had none.

### A denial names its requirement (K3)

- **`factory board rule <wo> deny --failed <id>[,...] "<notes>"`:** refused without one, or naming one the order does
  not cover (an order covering none: its task's). An order with no requirement to name (a chore's) is denied without.
  The field leads the agent's line (`failed <id>: <notes>`), the stuck text and the planner's job. An old ruling with
  none still reads. The write fence's verdict hint names `--failed`.

### A merge is an order (K4)

- **The merge trigger records, it no longer types:** one file a repository in `<tools_dir>/merges/`, the commit and the
  repository, written whole; it never fails git and never waits.
- **The loop makes one merge order a repository** on the inspector's list naming the newest commit and the one it last
  checked there (`from`); a merge before it is picked moves its commit; none for a commit already checked.
  `factory board checked <wo> <commit>` (the picked order's own commit only) closes it; it is never reported done and
  never ruled on.
- **The install covers the merges before it:** the commit the inspector last checked in each crew repository is the
  newest commit of its conformance record on that repository's branch, recorded as the repository's baseline
  (`merges/.baseline.json`); the branch's head is recorded as the trigger records a merge. The loop's next pass makes
  one order from the baseline to the head, and none when the head is checked. The plan lists each repository.

### A trade's housekeeper and log-reader (K5)

- **`factory housekeep start`** (a trade's, at housekeeping) names one repository of its crew not tidied within
  `housekeeping.every_days`, never tidied first; one a housekeeping, none while an order is on its list or a tree is
  not clean. **`factory housekeep done`** records the run with what it fixed and files each behaviour finding as a
  work-order gap for the planner and each security finding as a gap escalated to the owner, on Health at once.
- **The housekeeper (sonnet)** changes formatting, comments, documentation and what the linter fixes, never a test or
  behaviour, never a deletion, never a commit. **The write fence holds it** (`HOUSEKEEPER`) to its run's repository and
  time; **the `commit-msg` hook** (beside the merge trigger) refuses a housekeeping commit that stages a test or a file
  that sets behaviour by its path, one past the run's time, and, while a run is open, any commit that does not say
  housekeeping. **A run past `housekeeping.minutes`** is put back by `git stash` (nothing lost, nothing committed),
  with a Health line for a day.
- **The log-reader (haiku)** reads an output longer than `trade.log_lines` and returns the failing lines, each with its
  place and a one-line cause; it is read-only.
- **`method/housekeeping.md`** is the trade's procedure; the housekeeping form names it.

### Every subagent's model and what each costs (K6)

- **One table in `docs/build/factory.toml.md`** lists every subagent, its type and its default model, held to the
  definitions by a test: `scout` and `triage` haiku; `test-maker`, `implementation` and `review` the trade's own
  (`inherit`); the vault's `reader` and `mail-clerk` haiku, `scribe` sonnet; the planner's as v19.3 set them; the five
  above.
- **The monitor records each subagent run against the order its parent had picked as it began:** its name, model,
  start size (its first context reading), calls and tokens by kind, never in the session's own figures. An order's row
  lists them (`orders.subagents`); the daily `orders-<day>.csv` has a `subagents` column (`name:model:tokens:start
  size`); `/api/efficiency` carries the orders table; the data tool `efficiency(group_by="order")` gives them.
- **A bare `factory check`** names each agent whose sessions, and each subagent type whose runs, started larger than
  `agents.start_size_warn` in the last 7 days, with the count and the largest. Unset, nothing.
- **Fixed on the way:** a subagent's first token reading was a dropped baseline, so the ledger missed each subagent's
  first request. A subagent row first seen without tokens began here and counts from nothing; one first seen carrying
  tokens stays a baseline.

### Every rule moved or retired

- **From the inspector's charter, moved:** the tests checklist (`Confirm a tests order only if`, a test able to pass,
  a requirement that can't be tested, tests follow the spec, a frozen test changed, the conformance commit) to
  `test-inspector.md` and `method/inspection.md`; the code order's steps (the pending list, `factory table check`,
  `replaces:` on done, the phase's goal check) and every merge's (a red suite, each requirement's row, tell the vault, a
  test with no tag, drift, `factory check citations`) to `method/inspection.md` and its three skills; running tests in
  a throwaway copy, recording the command and the commit, to each definition and the page.
- **Retired:** the hook that "pokes you on every merge" (a merge is an order); "run that repository's tests at the
  newest", "Run them", "Diff the task's tests against the commit you accepted" (the test-runner's); "Read the code
  against the spec sections" (the code-checker's, one a requirement); "Then rule on the board: confirm, or deny with
  why" and `deny` with reasons only (a denial names its requirement). `tests/test_v19_4_inspection.py` lists each.
- **From the trade's charter:** "Deciding for yourself, parking, mail, refusing a job, coordination rounds." (the line
  naming its other pages) left to make room for its two subagents; each page is still named where it applies.

### Fixed on the way: the review of #46, each red first

- **1. Housekeeping waited for nothing but an open order:** `factory housekeep start` now refuses while an order on
  the trade's list is open or waits for its verdict (`reported`), so a denial never lands in a run.
- **2. The inspector's own session could read code by `git log -p`, `-L` and the other options that print a diff:**
  the read hook allows `git log` and `shortlog` only with options on a list known to print no code (since the
  second review), judged after the subcommand.
- **3. The inspector's subagents could rule:** the write fence (`INSPECTOR_SUBAGENT`) refuses `test-inspector`,
  `test-runner` and `code-checker` any `factory` command that writes, any git command that records (commit, push, tag,
  merge and the like), and any write outside the throwaway copy's temp folder and the scratchpad.
- **4. The page asked the inspector's own session for the pending list,** which the read hook refuses: the
  `test-runner` now reads it and returns its IDs, and each test with no requirement tag at a merge.
- **5. The run's time held only while the run was open:** once the loop stops a run, the marker reads `stopped` until
  the next run; the fence refuses the housekeeper any command but `git` and `factory`, and `commit-msg` refuses a late
  housekeeping commit, while the trade's own commits go through.
- **6. Merge orders ranked above verdicts:** on the owner's ruling, a reported order comes first; an open merge order
  follows.
- **7. The Stop hook told an inspector with a merge order picked to file `done`:** it names
  `factory board checked <wo> <commit>` and the stuck ending.
- **8. The loop could move a merge order the inspector had just picked, and the pass raised:** it skips that one and
  goes on.
- **9. Small things:** `factory verify` reads back the merge trigger's hooks and the merges and housekeeping folders;
  Health says what a stopped run's stash did, and says "not put back" when `git stash` fails; `NEVER_PATHS` gains
  `tests.py`, `test.py`, `testdata/`, `pytest.ini`, `tox.ini`, `tsconfig.json`, `jest.config.*`, `Jenkinsfile`,
  `.circleci/` and `.pre-commit-config.yaml`; the stuck text says "(failed ...)" only when a requirement failed.

### Fixed on the way: the second review of #46, each red first

- **1. The loop told the lowest-numbered order, not the top of the list:** what it types follows the list's rank, so a
  verdict a trade waits for is told before a merge order with a lower number. The inspector's start and open lines say
  "a reported order at the top, rule on it first"; `method/the-loop.md` step 2 says so too.
- **2. The inspector's own session could still print code** by `git log --dd`, `--binary`, `--check`, or a
  `GIT_DIR=<crew>/.git` assignment: `log` and `shortlog` take only options on a list known to print no code, judged
  after the subcommand (so git's own `-c` is no longer read as log's); an assignment (`GIT_DIR`, `GIT_WORK_TREE`,
  `env`, `export`) or an option's value naming a crew is refused.
- **3. An order that came onto a trade's list during its housekeeping run** was told, its commit refused, and its work
  stashed at the deadline: the loop tells no order while the trade's run is open (its pass says so), and a run past its
  time while the trade has an order picked leaves the tree as it is, its Health line naming the order.
- **4. A merge order waiting behind verdicts was named nowhere:** once one has been open `floor.stall_hours`, Health
  names it until it is picked or closed.

### Fixed on the way: package 10, each red first

- **Verdicts wait their turn** (the second review of #48, finding 1: v20 found it first). The second review of #46
  tells the inspector the top of its list, and in the reported group the rank was the task's priority, linked before
  free: while the trades kept reporting, a verdict on a low-priority or a free task never reached the top, and its
  trade's order sat reported. Reported orders are now one group, linked or free, the longest waiting first, then by
  number; every other group keeps task priority, and a reported order still ranks above an open merge order.
  (`test_v19_4_verdict_rank`: 2 of 3 red.)
- **#45's fifth review, after #45 merged:**
  - **One piece of advice** (1): the goal held behind a spec job no longer says `factory up planner` gives the job a
    session, which the planner-down line beside it says such a session does not take; it names `factory board jobs
    planner`. (`test_v19_4_review45_fifth.OneAdvice`: 1 red.)
  - **A met pass refused every time is named** (4): the kit's check orders not written for `floor.stall_hours`, with
    the reason, until the pass runs again. (`MetPassTold`: 1 red.)
  - **The release text** (2): one more early end, not two, holds a lapsed planner job again.
  - Left, both optional: a held spec job started after a later one does not say so (3); the built-change start names
    a `Replaces:` requirement in both of its lists (5).
- **The vault runs the commands its charter names** (#50's table, C45: a live defect since v19.3). The read hook let
  the vault run `factory check vault` and no other `factory` command, so `factory board jobs vault`, `pick`, `done`
  and `gap escalate`, and `factory spec apply`, all of which its charter tells it to run, were refused. It now allows
  `factory board ...` (the board's own `[board.may]` says which the vault may run, and the command opens no file it is
  given) and `factory spec apply <change-order> [--dry-run]`, the change order a bare name or a path inside the mail
  folder. Every other `factory` command stays refused. (`test_vault_board_commands`: 2 of 4 red, 9 subtests.)

### Defaults one edit can undo

- **The five subagents' models:** `test-inspector` opus, `test-runner` haiku, `code-checker` sonnet, `housekeeper`
  sonnet, `log-reader` haiku (`agents.<stem>.subagent_models` changes one).
- **`housekeeping.every_days = 7`**, **`housekeeping.minutes = 20`**, **`trade.log_lines = 200`.**
- **`agents.start_size_warn`** unset: no warning, until the owner sets one from a month of figures.
- **The paths housekeeping never changes** (`hooks/housekeeping_runs.py`, `NEVER_PATHS`, and the hook's patterns): a
  test, the CI's, the build's, a manifest, a lockfile, and since the review of #46 the ten it named.
- **A reported order ranks above an open merge order** on the inspector's list (the owner's ruling on #46).
- **Reported orders, linked or free, the longest waiting first** (`board.jobs`; package 10).
- **A stopped run's marker reads `stopped` until the next run starts,** holding the housekeeper to `git` and
  `factory` and refusing a late housekeeping commit.
- **The inspector's subagents write only in the throwaway copy's temp folder and the scratchpad** (`INSPECTOR_SUBAGENT`).
- **The `test-runner` reads the pending list** for the code order and the merge.
- **A security finding is a gap at level `task`, escalated at once;** a behaviour finding is at level `order`.
- **A run past its time is stashed,** with a Health line for a day; **not while the trade has an order picked**
  (the second review of #46), when the tree is left as it is.
- **No order is told to a trade while its housekeeping run is open;** it is told once the run ends.
- **The options the inspector's own `git log` and `shortlog` may take** (`hooks/read_fence/hook.py`, `LOG_FLAGS`,
  `SHORTLOG_FLAGS`, `LOG_VALUED`): one an inspector needs and the list lacks is refused until it is added.
- **The start-size window is 7 days** (`fleetcheck.START_DAYS`).
- **The install's baseline** is the newest conformance commit on a repository's branch; a repository with none on
  record gets one order from nothing.

### What no hook enforces

- **What a script opens without naming it:** the read hook sees command text only; the inspector's charter carries
  "nothing in a crew in your own session" for that part.
- **A linter run by Bash writes files the fence cannot name.** The `commit-msg` hook refuses a housekeeping commit
  staging a test or a behaviour file by its path, and the trade reads the diff and puts back what is not tidying; what a
  change does inside a file it may change is the housekeeper's charter and the trade's review.
- **The housekeeper itself is not stopped past its time:** the kit puts back what it changed and the fence holds its
  Bash to `git` and `factory`; a subagent still running ends when the trade's session does.
- **`git commit --no-verify`** skips the `commit-msg` hook; the fence refuses the housekeeper's commits, but the trade
  could commit with it.
- **That the inspector rules from what its subagents return,** and not on nothing: `method/inspection.md` says a subagent
  that returns nothing is briefed again once, then the order is reported stuck, naming it.
- **The inspector's subagents' no-ruling rule stops `factory` commands, not the kit's scripts run by path:**
  `python3 <kit>/bin/board.py rule ...` from a subagent is not refused; each subagent's definition says "never a
  ruling", as Python importing `board` is listed in the earlier releases' "What no hook enforces".
- **That a security finding outside the housekeeper's limits is quarantined, not fixed:** its definition says so; the
  fence refuses a deletion.

### What each agent will notice

- **The inspector:** three subagents; its own session cannot read a crew's code or run its suite; merges arrive as
  merge orders on its list, closed with `factory board checked`; a denial names its requirement.
- **A trade:** at housekeeping, `factory housekeep start`, then its housekeeper by `method/housekeeping.md`; a long
  output to its log-reader; a denial's line starts with the requirement that failed.
- **The planner:** a stuck order's job names the requirement; behaviour findings arrive as `order` gaps.
- **The vault and the millwright:** the housekeeping form renumbered; nothing else.
- **The owner:** a security finding from housekeeping on Health at once; `efficiency(group_by="order")`; nothing new
  in the mailbox.

### Upgrading from v19.3

1. `factory down`: the factory is down for the install.
2. `git -C <kit> fetch --tags`, then `factory apply kit v19.4`. The plan lists each repository's merge order (from
   its conformance baseline to its head, or none) and each agent's new files; `y` to go on. The install replaces every
   crew repository's merge trigger and adds its `commit-msg` hook, root-owned, before any agent starts.
3. Restart the monitor before the agents start (its store gains the subagent runs):
   `tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`.
4. `factory verify`.
5. `factory up`.

## v19.3

**v19.3: a planner plans the board from the spec and keeps the list of what it could not plan, a change order is a
list of deltas, and the vault keeps only the spec.** From claude_code_dev's V19.3 brief, the third of five that end in
v20. **The orchestrator retires:** the planner, started fresh for one job a session, writes the goals, tasks,
requirements and work orders the vault and the orchestrator wrote. What it cannot plan is a gap on one list, the
unplanned board, which says who has it.

### What changed

### The planner (K1, K10)

- **`planner` is a type and a core agent; `orchestrator` leaves `TYPES` and `CORE`** (`factory_config.RETIRED_TYPES`).
  A factory whose file names no planner gets one at the kit's default, `<layout.factory>/planner` (as any core agent),
  and `factory apply kit v19.3` makes its folder as `factory new` makes an agent: CLAUDE.md, settings, six subagents,
  three skills, mailbox, overlay, its `[agents.planner]` table, and a letter to the vault to fill in the overlay.
- **An `[agents.<stem>]` table of type `orchestrator` is read as retired,** with a line: the kit never starts it,
  sends it nothing and writes nothing for it; its folder and mailbox stay. `[fresh]`, `[idle_compaction]` and
  `[board.may]` rows that name it are ignored with a line; `floor.orchestrator_idle_minutes` is ignored with a line.
- **The planner works no orders.** It is started on demand, fresh, for one job a session, never while the usage gate is
  shut, and stopped once it registers idle (or its lane reads idle `board.stopped_minutes` since its start). It is
  never typed to and never cleared. `agents.<planner>.standing = true` is refused.
- **Its job list, `factory board jobs <planner>`, in order:**
  - **spec:** commits in the vault's repository that touch `Specs/`, grouped when within `planner.settle_minutes` of
    each other, taken after the last has settled. The job carries each commit's `Moved:` trailer (`none` is none) and,
    for each requirement that moved, the tasks whose requirement carries its spec ID (`spec:: ^<id>`): the start names
    them, so a changed requirement reaches exactly those tasks. The board's own record commits are not spec commits.
    The first look takes the vault as it is: no job for history.
  - **phase:** a phase the v19.3 install found not yet open with no goals (its first jobs), until a goal names it.
  - **stuck:** an order made stuck by denials (`board.denials_before_stuck`), not yet replaced. One stuck by the stuck
    form stays the owner's, as in v19.2.
  - **orders:** a task nearing opening with no work orders: its phase open, not done or proposed done, not a chore of
    the vault's or the owner's, no open gap holding it (the install's own gaps aside), and each task it waits for with
    its last orders (those nothing comes after) picked once. By rank.
- **Models:** `planner.spec_model` (opus) for a spec or phase job, `planner.orders_model` (sonnet) for an orders or
  stuck job, passed to `factory up`'s launcher as `FACTORY_START_MODEL` for that start alone. Context 400,000.
- **Each start and stop is a line in the record's log against its job** (`kind = "job"`), and the monitor's order cost
  rows count a planner session against the job it was started for, as a trade's against its order.
- **Nothing filed:** a session that files nothing is an `empty` line in the floor's log and its job (not a spec job)
  waits `floor.grounding_hours` before it is started again. Started and silent for `floor.grounding_hours`: one Health
  finding and the alarm path, once (v19.2's finding for the orchestrator, kept), standing until the job ends.
- **The planner down:** a task on its `orders` list that has waited `floor.stall_hours` is one Health finding, until
  its orders land or it leaves the list; the kit writes nothing for it.
- **`gate.escalate_to`** is unset by default: the gate's letter goes to the owner (it went to the orchestrator).
- **`factory order`** (the owner's manual order) is the planner's to run besides the owner's.

### Planning a phase (K2)

- **For a phase the owner has set, the planner asks four questions in order** (`method/planning.md`): is the scope
  defined (which spec sections the phase covers); is there enough to write the goals (it writes them, linked); is there
  enough to write each goal's tasks (it writes them, each requirement word for word from the spec with its spec ID,
  linked to the tasks they come after); the work orders wait for the task (K4). **Each "no" is a gap** saying what is
  missing and where it looked.
- **It never rewords the spec, decides a gap, sets a phase or changes a phase's order.** A goal or task that exists
  changes only where the spec changed under it, and the change names the requirement that moved.

### The unplanned board (K3)

- **`factory board unplanned [--phase N] [--closed]`, anyone's, and the data tool `unplanned`:** every open gap with
  its level (`scope`, `goal`, `task`, `order`: a task with no work orders), phase, what is missing, kind (the gap hunt's
  seven, `other` by default), what it holds, who has it and since when. Who has it is worked out: the planner for an
  `order` gap, the vault for one that needs the spec's words, the owner for one the vault escalated.
- **`factory board gap add <phase> <level> "<missing>" [--kind K] [--holds ids]`; `gap close <gap-n> --by <ref>`**
  (the reference is kept and shown); **`gap escalate <gap-n>`,** the vault's or the owner's, refused on an `order` gap.
- **Three rows the kit adds, never stored, each the planner's:** a requirement of a planned task that no order covers
  (`uncovered`), an order that covers no requirement (`covers nothing`), and a requirement reported done with no test
  (`untested`, for orders with a done report). A done task adds none; a `met::` requirement is covered.

### A task's orders (K4)

- **`factory board met <requirement> --where "<where>"`, the planner's:** a requirement already true in the code gets
  no order; `met:: <where>` goes under it on its task.
- **An order denied past `board.denials_before_stuck` is `stuck_by = denials`** and on the planner's list; one stuck by
  the stuck form is `stuck_by = form` and stays the owner's.
- **`factory board withdraw <wo> --replaced-by <wo>`, the planner's:** an order stuck by denials goes to `withdrawn`,
  linked both ways to its replacement, which must be an order of the same task. It leaves both lists. One stuck by the
  form is refused, by name.
- **`board.order_budget`** (unset): tokens by kind of order (`tests`, `code`, `single`). An order that ended over its
  kind's budget is one finding on Health, from the monitor's `orders` table (input, output, cache reads and cache
  writes together). Nothing is refused or stopped.
- **`factory board add requirement <task> "<sentence>" --spec <id>`** writes the requirement with `spec:: ^<id>` under
  it. **`[board.may]`:** the planner runs `add goal`, `add task`, `add requirement`, `edit`, `add order`, `met`, `gap`,
  `set` and `withdraw`; the vault no longer runs `add goal`, `add task` or `add requirement`.

### The planner's subagents and skills (K5)

- **Six subagents:** `spec-reader` (haiku), `second-reader` (sonnet, reads alone when the first found nothing),
  `diff-reader` (haiku), `task-drafter` (sonnet), `code-scout` (sonnet) and `order-writer` (sonnet).
- **Three skills, rendered from `method/planning.md`:** plan a phase, write a task's orders, file a gap.
- **The fence holds the six as read-only subagents** (`SUBAGENT_WRITES`): no Write or Edit, no command that writes,
  and, for every read-only subagent (the scout and the vault's reader too), no `factory` command but reading the board
  (`factory board jobs` and `show`). A search and a test run stay theirs.
- **The vault's `second-reader` moves to the planner;** the file stays in the vault's folder, unread (no check removes
  a file).

### A change order is a list of deltas (K6)

- **A change to the spec arrives as a change order** (`method/change-orders.md`): a letter to the vault whose first
  heading is `# Change order`, one `##` section per spec section (`<page>#^<block>`), each with `Added`, `Changed`
  (`Old:`/`New:`), `Removed` and `Prose` parts. It is an order on the vault's list at once, and may run past a
  letter's word cap.
- **`factory spec apply <change-order> [--dry-run]`, the vault's or the owner's:** every delta is checked against the
  spec and every requirement it adds or changes against the form (K7). **Any delta that does not apply refuses the
  whole change order,** with a reply the vault forwards; otherwise the pages are written and committed alone, through
  the vault's pre-commit hook, the commit's trailers naming what moved (`Moved:`), which the planner's spec job carries.
- **A built section keeps its built text** (the owner's ruling, 2026-12-04): a change order's deltas to a section whose
  state is built or pending go in a `> [!pending]` callout naming the change order, its requirement IDs in plain text
  (a block ID is on one line of the vault), and the state line reads `pending`. The commit's `Replaces:` names each
  built requirement changed or removed, for the planner's task (`replaces:`). A planned section changes in place.
- **The design tool `propose` writes one** from its sections and reads it back before it is filed.

### One requirement form, checked by the kit (K7)

- **A spec requirement reads "When <condition>, the <thing> shall <result>", or begins "While", "Where" or "If ...,
  then", or reads plain "The <thing> shall <result>"** (the owner's ruling, 2026-12-04), a list item ending in its block ID
  `^<section>-r<N>`, with at least one `example:: when <...>, then <...>` line (`method/spec-system.md`).
- **The kit checks every requirement a change adds or changes,** in `factory spec apply` and in the vault's pre-commit
  hook (`hooks/capcheck/reqform.py`, after capcheck). **`spec.requirement_form = "refuse"`;** `"warn"` reports and
  takes it. A requirement that exists unchanged is only ever warned about.

### The vault keeps only the spec (K8)

- **The vault's list is change orders, gaps, questions, chores and built orders.** It writes no goal, task or work
  order; the planner builds the board from the spec it keeps.
- **A gap that needs the spec's words** (level `scope`, `goal` or `task`, not escalated) **is one `gap` order on the
  vault's list,** made by the kit's loop; the planner's `order` gaps make none. The kit marks it done on the pass after
  its gap closes or is escalated; `factory board done` refuses it, naming the two ways out.
- **The vault decides each gap in order** (its charter): no way back from the answer, escalate; more than
  `vault.gap_section_limit` spec sections, escalate; in doubt, escalate; otherwise it resolves it with a change order
  of its own that names the gap (`**Gap:** gap-n`) and a provisional decision whose front matter says `gap: gap-n`.
- **`factory spec apply` enforces the limit:** a change order from the vault that names a gap and touches more than
  `vault.gap_section_limit` sections (2) is refused whole, naming `factory board gap escalate gap-n`; nothing changes.
  A design session's change order has no limit. Every gap it names must be open. Applied, it closes each, by the change
  order (`closed_by`), keeping who settled it (`settled_by`, its From), with a `Gap:` trailer on the commit.
- **The resolution doc, `Board/Resolutions.md`,** generated by the kit on the floor's pass: every gap the vault settled
  itself and every provisional decision (v18.5), each open until a design session confirms or overturns it with
  `rule`. A gap no decision names stays open and says so. It is written under `Board/`, so its commit, like the
  board's own, makes no planner job; the vault's change order, under `Specs/`, makes one.
- **A resolution doc the kit cannot write is one Health finding,** standing until a later pass writes it.
- **An overturned decision that names its gap reopens it, once:** the vault has it again, and the change order that
  overturns it closes it.

### A goal opens when it is planned (K9)

- **A phase opens and closes by the owner's sign, as before. Inside an open phase the kit opens a goal** when the goals
  it comes after are done and no open gap at goal or task level holds it; it stamps `started:`. A goal with no phase or
  no tasks does not open. An open goal- or task-level gap that names nothing holds every goal of its phase; a task an
  open task gap names stays planned. **A goal already open is not closed by a gap filed after it opened.**
- **The readiness review and `factory check vault --ready` retire,** with their page sections and the fence's READY
  gate on a converted vault; the design tools that read readiness read the unplanned board (`plan` reads the goal's
  `## Operations`).

### The install on a running factory (K10)

- **Every task of an open phase with no work orders** (not done or proposed done, not a chore of the vault's or the
  owner's) becomes one `order` gap (a task with no work orders), filed by the kit, holding it. It stays on the planner's list, and the gap
  closes, naming the orders, on the first planner pass after they are written. A second run files none again.
- **Goals, tasks and orders keep their numbers, states and statuses.**
- **A phase not yet open with no goals** is the planner's first job; a phase with goals is planned.
- **The plan lists** the planner's folder steps, every task that becomes a gap, the first jobs, and each letter still
  waiting in the orchestrator's mailbox (they wait for no reader).
- **`{{orchestrator}}` still fills** in an older release's template, with the retired agent's name.

### The owner's review of #45, each red first

Five repro scripts, run through the watcher's own pass as `kit`:

- **A planner job is never lost.** A session that ends before it registers idle no longer takes its job: the session
  is down, or Claude has gone from a session still up and its lane has read offline for `board.stopped_minutes`. A
  spec job is not marked seen, and a phase job stays. A session left up is stopped. One Health finding names the job
  until a later session ends clean. With nothing filed, the job waits `floor.grounding_hours`, as an empty session's
  job does.
- **No job is started for ever.** A task whose every requirement is met (`met::`) needs no orders and is no orders
  job. A task after one that is done, or after one that needs no orders, nears opening.
- **The planner's session up with no job of the kit's while jobs wait** is named on Health after
  `board.stopped_minutes`, with `factory down planner`.
- Red: 6 of 7 (`test_v19_3_review45_planner`).
- **A change order changes only what it says, byte for byte.**
  - A CRLF page keeps its line endings.
  - A refusal at commit puts each page back exactly.
  - Fenced code is code: a `#` line in it is no heading, an item in it is no requirement, an added item lands after
    it, and a new ID skips every ID the page already shows.
- **A change order is applied once.** The same change order again, from the mailbox or `handled/`, is refused,
  naming its commit.
- **These are now refused by name:**
  - a page the order names with an edit not committed (checked before anything is read, so a run killed half way is
    named);
  - a block ID on two sections;
  - a spec page that is a link;
  - an order that changes nothing.
- **The form check sees every requirement item.** An item marked `*`, `+` or `1.`, or nested, that carries a
  requirement ID is checked, and a new one is refused: a requirement is a top-level `- ` item. Fenced items are
  code. `shall` is no thing and no result.
- Red: 12 of 14 (`test_v19_3_review45_spec`); the other two are guards.
- **A form-filed run's `notify:` agent gets its result letter again.** The fourth review of #44 had stopped every list
  type's letter. The requester still gets none, since the board carries its result. The agent named to notify gets
  the letter, a mail order on its list, and nothing is typed to it. Red: 1 of 17.
- **Checked, not changed:** a direct commit with an unfitting requirement is refused by the real hook. The repro's
  `core.hooksPath` was relative, so git looked for the hook inside the vault and ran none.

### The owner's written reviews of #45 (the planner, the spec), each red first

- **A job filed for and still on the list waits** `floor.grounding_hours`, as an empty session's job does; after two
  such sessions in a row it is named on Health (`planner repeat`) until it leaves the list (planner 3).
- **A goal of a phase not closed with no task and no gap holding it** keeps that phase's `phase` job; the jobs line says
  "with no task: plan them" (planner 6).
- **No goal opens mid-plan:** while a spec job runs or waits nothing opens, and while a phase job does, nothing in its
  phase (spec 7). The install's plan lists the planned goals that open at the first pass (spec 7).
- **Retired settings are said, not dropped:** a `[fresh]` row naming a retired agent and a `gate.escalate_to` naming one
  are ignored with a line in the plan and in `factory verify` (planner 9, 10).
- **The retired mailbox is an old name:** a letter to the orchestrator goes to the vault's mailbox (planner 7). **The
  planner is never poked** (`factory poke`, a letter's poke and the MCP send), one job a session (planner 8). **A
  read-only subagent runs no kit script,** by path or by `python` (planner 12; 17 fence checks).
- **The pages say what the kit does:** a gap's level is `order` (planner 11); the charter and `method/planning.md` name
  the `phase` job (planner 15); no page names the orchestrator as live, and the monitor's Core, Health columns and
  fleet measure name the planner, a retired orchestrator still on a roster counting in its column (planner 13);
  `replaces:` is the planner's (spec 9).
- **A budget line stands a day,** once an order (planner 14).
- **An `order` gap that no job reaches** is named on Health after `floor.stall_hours`, until it closes (spec 3).
- **A change order's pages are moved into place whole** (write beside, `os.replace`): a kill leaves each page old or
  new, and the re-run names the uncommitted edit (spec 5).
- **An escalated gap reaches the owner:** the design tool `questions` lists it (`escalated`), and Health carries one
  line for each until it closes (spec 6).
- **A gap the vault settles reaches the resolution doc by any route:** a gap not escalated is the vault's to settle,
  held to `vault.gap_section_limit` and recorded as the vault's whoever's name is on the letter; `gap close` records
  its caller, or the owner for an escalated gap (spec 8).
- **Smaller (spec 9):** a Prose `New:` that carries a requirement is refused, and a letter's fenced `#` line is code,
  not a heading (found on the way); the spec job's start says "change exactly those" only when every commit was a change
  order, names the commits made by hand, and says when a change order moved nothing; removing a requirement a task
  carries is a warning naming the task.
- Red: planner 3 of 10, then 1 of 11, then 1 of 12, then 2 of 15 (`test_v19_3_review45_planner`); config 2 of 11,
  install 1 of 11, catch-up 1 of 1; the fence 17 of 2,422; pages 11 failures in 5 tests (`tests/test_v19_3_review45_pages.py`),
  the monitor's roster 3 of 3; budget 2 of 15; spec 1 of 15, 2 of 17, 1 of 18 (`test_v19_3_review45_spec`); escalated
  2 of 20; resolutions 3 of 21.

### #44's fifth review, carried here (the scripts), each red first

- **A mail or issue order whose letter was filed ends:** the Stop hook lets its agent stop, and the loop closes the
  order from open, picked or stuck.
- **The lane back ends the outage:** a failure stored while the kit read no lane ends, and its clear is owed.
- **A quiet pane is idle only after its turn ended:** the Stop hook stamps `<agent>.turn-ended`, and a pane reads idle
  only once it is quiet and that stamp is within `TURN_SLACK_SECONDS` of its last print.
- **Told once, then nothing:** a stopped agent told in this session, idle again for the bound with the work still on
  its list, is one Health finding naming `factory restart`.
- Red: the endings 1 of 10, then 2 of 17; the fifth review's 4 of 4. The owner's S3 script still shows a `/clear`: it
  subclasses the fourth review's fixture, whose fake pane never stamps a turn's end; `WrightQuiet` is the real case.

### The owner's third review of #45 and its three rulings, each red first

- **A task whose every requirement is met reaches done** (blocking 1; ruling 1: the kit proposes, the inspector
  checks). On the floor's pass the kit writes one check order (`kind: met`, reported) on the inspector's list, covering
  every requirement with its `met::` place: the task is proposed done. Confirmed, it is done and its goal can reach
  review; denied, the order is stuck by denials at once, and the planner writes its replacement.
- **A planner turn that ends without `factory board idle` keeps its job** (blocking 2): its lane idle
  `board.stopped_minutes` with no `idle` is a session gone down. The job stays listed and waits `floor.grounding_hours`
  whether or not anything was filed (the second review's planner 4 too), with one finding; after two such ends in a row
  the kit holds the job and starts it no more until it leaves the list, and the finding says so.
- **A half-filed orders job is resumed** (the second review's planner 3): a task with an order written and a
  requirement neither covered nor met stays on the planner's list.
- **A change order is the same one again by what it says** (spec 3): the commit carries `Digest:`, a hash of the text
  from `# Change order` on; another change order under a name already used is applied, and the same text under
  another name is refused. Older commits are matched by name, as before.
- **A redraw is no turn** (4): record.py stamps `<agent>.turn-worked` beside `.turn-ended` on every tool call and
  permission prompt, and a session's start or end takes it away. The millwright's pane, printing after its turn ended
  with no work since, reads idle, so a new issue is typed to it.
- **A goal held by the planner's job is named** (5): a goal ready to open that a waiting spec or phase job holds is one
  Health finding after `floor.stall_hours`, naming the job; `factory board unplanned` says the same at once.
- **Five requirement forms** (ruling 2) and **a built section's change as a pending callout** (ruling 3), above (K6,
  K7). The deltas themselves are tested where they apply in place, on the same page with its section planned.
- **The pages:** `method/spec-system.md` (the five forms; the callout names its change order; `Replaces:`),
  `method/change-orders.md` (`Digest:`, `Replaces:`, the built section), the inspector's charter (a check order), the
  planner's charter (`Replaces:`). The bold rule that left is listed (`tests/test_v19_3_review45_third_pages.py`).
- Red: blocking 1 and 2, 4 failures and 2 errors of 9; planner 3, 2 of 4; spec 3, 1 failure and 1 error of 2; the
  redraw 1 of 2 and the stamp 1 of 1; the held goal 1 of 2; the forms 2 of 2; the built section 3 failures and 1
  error of 5; the pages 10 failures in 4 tests (`bin/tests/test_v19_3_review45_third.py`, `tests/...third_pages.py`).
- **The planner's own orders count as filed** (the second review's planner 5, ported from v20's simulated day):
  `factory board add order` logs the order under the planner, so a session that wrote only orders is no longer read as
  "nothing filed" and its job parked. Red: 1 of 24 (`bin/tests/test_v19_3_planner.py`).
- **Not done, optional in the review:** the second review's spec 4 (an item added after a requirement with an indented
  fenced example), 6 (a removed requirement's ID given again), 7 (bytes outside the change: mixed line endings, no
  final newline, a form feed) and 9 (an added item inside a comment or past an unclosed fence). Its scripts, run here
  at `0e657eb`, print what each case does and assert no fault; the planner scripts S1, S2, S2b, S3 and S6 no
  longer reproduce; S4 (an all-met task never done) did, and is the fourth review's blocking 1.

### The owner's fourth review of #45, each red first

- **The inspector is told of a check order** (blocking 1). The check order is reported on the inspector's own list, so
  the loop told it nothing and counted it busy waiting for that same verdict. An idle inspector is now typed the rule
  line naming it, once. A check order unruled for `floor.stall_hours` is a Health line (`met wait`) until it is
  ruled; the told-then-idle line may stand beside it.
- **A held planner job has a way out, and is never passed over** (blocking 2). The hold lapses after `HELD_ROUNDS`
  (12) x `floor.grounding_hours`: the job is started once more, the finding kept, and one more early end holds it again.
  The finding no longer says `factory up planner` finishes the job (a session the owner brings up is not the kit's).
  A spec job that ends cleanly while an earlier one is still listed (held, parked or waiting) is noted `taken`; `seen`
  moves only past the taken jobs at the front, so a later change never drops an earlier one. The "planner down"
  finding is one per job, standing while that job's early count does.
- **A pending callout's IDs are taken** (3): a second addition to one built section gets the next ID.
- **`Replaces:` goes with the spec job** (4), and its start says each built requirement's change is a new task carrying
  `replaces:`, never the done task that carries it.
- **A pending change is not amended** (5): `method/change-orders.md` says so.
- **The text** (8): the vault's pre-commit refusal and the `spec` setting's comment name the five forms; PLAN's
  planner 5 line; the S1 to S6 line above.
- **The inspector's charter** (9) has "It must work as they describe." and "or how" back, at 1,492 words.
- **`met_pass` is tried** (10): the vault refusing a check order skips only that, and it is tried on the next pass.
- **Not done:** 6 (stamp the turn on `UserPromptSubmit`: a new hook event in every type's settings and the upgrade, for
  a case the review rates low) and 7 (the plain form's optional tightening). Both are in OPEN.md as Q30.
- Red: blocking 1, 4 of 4; blocking 2, 3 of 3; items 3, 4 and 10, 1, 2 and 1
  (`bin/tests/test_v19_3_review45_fourth.py`). The third review's held test now bounds the starts at one per lapse.

### Every rule retired

- **The orchestrator,** as a type and a core agent: its charter, CLAUDE.md and settings template leave the kit; a table
  of its type is read as retired. Its job list of tasks without orders (v19.2's Q3) is the planner's `orders` jobs;
  `floor.orchestrator_pass` and `orchestrator_jobs` are the planner's (`planner_pass`, `planner_jobs`): started for
  one job, stopped once idle, where the orchestrator was stopped after `floor.orchestrator_idle_minutes`.
- **`floor.orchestrator_idle_minutes`,** and the `[fresh]`, `[idle_compaction]` and `[board.may]` rows that name a
  retired agent (each ignored with a line).
- **The vault's `add goal`, `add task` and `add requirement`;** the vault's `second-reader` subagent (the planner's now).
- **The readiness review and `factory check vault --ready`** with their page sections, and the fence's READY gate on a
  converted vault (K9).
- **The gap hunt as the vault's:** the planner files a gap where its four questions get a "no" (K2), and
  `method/gap-hunt.md` is a design session's, before a goal opens. The vault's `gap-hunt` skill stays installed, unused
  by its charter (one edit to `SKILLS_BY_TYPE` retires it).
- **The vault's board rules** (K8): one note per goal, a task's names, `replaces:` (the planner's now), and a design
  gap as a question note.
- **`board.current` and `review.misses`** (K9).
- **Every bold rule a page lost is listed with what replaced it** (`tests/test_v19_2_pages.py`'s retired pages).

### Defaults one edit can undo

- **The planner's models:** `planner.spec_model = "opus"` for a spec or phase job, `planner.orders_model = "sonnet"` for
  an orders or stuck job; **context 400,000.**
- **`planner.settle_minutes = 5`:** spec commits within it of each other are one job, taken once the last has settled.
- **`board.order_budget`** unset: nothing flagged.
- **`vault.gap_section_limit = 2`:** a change the vault makes itself to close a gap touches at most two sections.
- **`spec.requirement_form = "refuse"`;** `"warn"` reports and takes it.
- **`[board.may]`, the planner's row:** `add goal`, `add task`, `add requirement`, `edit`, `add order`, `met`, `gap`,
  `set`, `withdraw` and `idle`.
- **`gate.escalate_to`** unset: the usage gate's letter goes to the owner.
- **The install's gaps** are filed by `kit`, at level `order`, and close when the planner's orders land.
- **The resolution doc** at `Board/Resolutions.md`, written on the floor's pass only when it changed, and not at all
  while nothing is settled or provisional.
- **A gap's `settled_by`:** the vault for a gap not escalated, whatever the letter's From; for an escalated gap the
  change order's From, or `owner` when closed on the board; only the vault's are on the doc.
- **`TURN_SLACK_SECONDS = 30`** (`bin/theloop.py`): a quiet pane is idle once its turn ended within 30 s of its last print.
- **A job filed for twice and still listed** is named on Health (`planner repeat`).
- **Openings are held** while a spec job runs or waits, and per phase while a phase job does; when the kit cannot
  tell, nothing opens.
- **A retired agent's mailbox and aliases** are old names for the vault's mailbox; **`gate.escalate_to` naming a
  retired agent** goes to the owner.
- **`BUDGET_SHOWN_SECONDS = 86400`** (`bin/floor.py`): a budget line stands a day; the last 5,000 orders reported are
  kept, so each is found once.
- **An `order` gap is named on Health** after `floor.stall_hours`; the kit's coverage rows stay on the unplanned board
  only (every order written before v19.3 covers nothing).
- **Escalated gaps** are in the design tool `questions` and on Health, not in the digest.
- **The monitor's Health column** for the planner is short-named `plan`.
- **Two ends before `idle` in a row** hold a planner job (a constant in `bin/floor.py`); **the hold lapses after
  `HELD_ROUNDS = 12`** x `floor.grounding_hours`, and the job is started once more.
- **A check order unruled** is named after `floor.stall_hours` (`met wait`).
- **A check order** for an all-met task is written on the floor's pass, to the inspector (`config.inspector`).
- **A ready goal held by the planner's job** is named after `floor.stall_hours`.
- **The five requirement forms,** each with a capital first word; "If" takes ", then".
- **A built or pending section's change is a callout** naming the change order's file name; `Replaces:` is every
  built requirement changed or removed.

### What no hook enforces

- **That the planner never rewords the spec or decides a gap:** its charter and `method/planning.md` say it; `[board.may]`
  keeps the phase's sign and `gap escalate` from it, and `factory spec apply` is not its.
- **That a requirement on a task is the spec's words:** `--spec` writes the ID it names; the words are the planner's to
  copy.
- **That the spec changes only by change order:** the vault may still commit a spec page by hand; the requirement form
  is checked in its pre-commit hook all the same, and the planner reads the diff.
- **The vault's first and third questions for a gap** (no way back from the answer; in doubt): its charter says to
  escalate. Only the section count is the command's.
- **That a resolution has its provisional decision:** the doc lists a gap with none, and nothing refuses it.
- **That the planner copies `Replaces:` into the task's `replaces:`,** and that the vault folds a callout in when its
  task is done: the pages say both; nothing checks them.
- **That a refusal of a change order reaches its author:** the command prints the reply; sending it is the vault's.
- **`git commit --no-verify`** skips the requirement form's pre-commit check; the fence has no rule against it, as it
  had none for capcheck.
- **That the planner files something each session:** an empty session is a line, and its job waits
  `floor.grounding_hours`; started and silent that long is one Health finding.

### What each agent will notice

- **The planner (new):** started fresh for one job (a spec change, a phase to plan, an order stuck by denials, a task
  nearing opening), never typed to and never cleared; stopped once it registers idle. Six subagents and three skills.
- **The vault:** no `add goal`, `add task` or `add requirement`; change orders on its list, applied with `factory spec
  apply`; a gap order for each gap that needs the spec's words, decided in its four steps; the limit of two sections;
  the resolution doc; the requirement form checked in its pre-commit hook.
- **A trade:** orders written by the planner; a question goes to the vault, as before; a requirement already true gets
  no order.
- **The inspector:** a check order (`kind: met`) for a task whose every requirement is met: confirm it only if each
  `met::` place meets its requirement. The planner never directs it.
- **The millwright:** a table of type `orchestrator` is read as retired, with a line; the orchestrator's waiting letters
  are listed in the install's plan and wait for no reader.
- **The owner:** `factory board unplanned` shows every gap and who has it; escalated gaps are the owner's; the usage
  gate's letter comes to the owner; a phase is still opened and closed by the owner's sign.

### Upgrading from v19.2

1. `factory down`: the factory is down for the install.
2. `git -C <kit> fetch --tags`, then `factory apply kit v19.3`. The plan lists the planner's folder steps, every task
   that becomes an `order` gap, the phases that are the planner's first jobs, and each letter still waiting in the
   orchestrator's mailbox; `y` to go on.
3. Restart the monitor before the agents start (a planner session's cost counts against its job):
   `tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`.
4. `factory verify`.
5. `factory up`: the planner's first start comes here, for its first job. The orchestrator is not started again.

## v19.2

**v19.2: one loop for every agent that works orders (a trade, the inspector, the vault, the millwright): a job list,
one order a session, each ending a form, and a clean session after.** From claude_code_dev's V19.2 brief, the second of
five that end in v20. **The status commands are the agents' now; no letter carries a status.** The loop and its forms
are one new method page, `method/the-loop.md`, read when a form is needed; each form is also a skill.

### What changed

- **K1 · The loop.** Start clear, read the job list (`factory board jobs <you>`), pick the top open order, work it, end
  it reported done, held on a link filed, or reported stuck; the kit clears the session (`/clear`, then one line naming
  the list) once its turn has ended, and checks the clear took. With nothing open: housekeeping, then `factory board
  idle <you>`, and a second clear, `/clear` alone. The Stop hook tells
  an agent that stops with a picked order and nothing filed the three endings, once a session an order.
- **K2 · Forms, each one board command with named fields:** `done --commit --test <requirement>=<test>`, `stuck --where
  --why`, `ask --to --question --where [--default]`, `wait --on --where`, and `run`, which writes the console's request
  into the run queue itself (checked as the console checks one) and holds the order on it. A field missing is refused
  by name. Each form, send mail and housekeeping is a skill rendered by `bin/kitskills.py` to the types that use it.
- **K3 · Held, stuck and told.** A held order is freed on the pass after its last link resolves (a run request by the
  console's verdict or a withdrawal, a question by its answer). Only an idle agent is told: started, or its line
  typed into its emptied session (never while the usage gate is shut); a working agent reads its list at its next
  clear. Being told is never a letter and never changes the board. A stuck order is on the owner's list at once.
- **K4 · Tests and code are two orders,** the code order after the tests order; the inspector's confirm freezes the
  tests onto the code order. `factory board add order --text` carries the order's text, where the work-order letter
  was. **The stages go:** in a converted vault no letter moves or holds an order, and Health reads a stall and a hold
  from the status and the links.
- **K5 · The inspector rules on the board** (`factory board rule`); a done report is on its list. The reporter's
  session waits `board.verdict_wait_minutes` for the verdict; past it the session is cleared and a later denial returns
  the order open, with its notes.
- **K6 · Clean starts.** No handoff note for a type that works orders; `[fresh]` and `[idle_compaction]` are read,
  ignored for those types, and named by a bare `factory check`. Every type's settings turn Claude Code's fork mode off.
- **K7 · Mail is for what has no status.** Twelve templates retired (below). A letter carrying an order's typed lines,
  or asking for a work package or an inspection, is refused at send by the fence (`STATUS_LETTER`), naming the
  command. A letter that has waited `watch.mail_minutes` at the top of a list-working agent's mailbox is one mail order
  on its list, after its linked orders and before its free ones, done when the letter is filed; the owner's mailbox
  never has one. The Stop hook holds no session for mail during an order.
- **K8 · The worked-out state takes over** for a task with orders and every goal between opening and sign-off; Health's
  disagreement count goes. A task done before the conversion keeps its state.
- **K9 · Every list.** Each letter in `issues` is one order on the millwright's list at once; a question put to an
  agent that works orders is an answer order on its list, answered only by it or the owner; a `component: vault` chore
  of the working goal is an order on the vault's list, and a task worked out done is a `built` order there (the vault
  marks its sections built; its done form closes it with no ruling). The orchestrator's job list is the tasks it has
  to write orders for; it is started for it, told when it changes, and the kit claims nothing: `next_open_task` is gone.

### The review of #44, and the addendum

- **After an idle registration the kit types `/clear` alone;** an idle agent's session is typed into again only with
  an order to name (it was started again every pass).
- **On a single tests-and-code order the inspector's confirm of the tests is told as "tests accepted, code next",**
  read from the order's last ruling, never as a denial.
- **A clear waits for the session's turn to end** (the monitor's lane reads idle) and is checked: a call since it at
  under half the context before. One that does not take in 10 minutes is never typed again, and Health says so once.
  Claude Code queues a command typed during a turn and runs it when the turn ends (its interactive-mode docs); the
  kit waits all the same, so a second form in the same turn is never cut off.
- **A freed order is told only to an idle agent;** a working one reads its list at its next clear.
- **A1: two denials and the order is stuck** (reported → stuck, the owner's, its notes as why).
- **A3: a letter that asks nothing never becomes a mail or issue order,** and so never starts a session.
- **A4: an owner's chore keeps its recorded state** and gets no order (proved; it already held).

### The owner's second review of #44 (F1 to F12, A1, A7), each red first

- **F1 · The watcher runs the loop:** `fleetwatch.turn` runs the runs, floor, loop, mail, open and morning passes in
  that order, in the watch loop and `--once`; nothing runs while the usage gate is shut. Red 3 of 4.
- **F2 · The v19.2 install keeps a task done before the conversion done:** its reported or picked orders go to done, as
  `done accepted` did, each named in the plan, which also prints the worked-out states before anything is written. An
  order reported in its tests phase leaves its task claimed. Red 2 of 2.
- **F3 · Idle agents are told:** an agent registered idle is told once per order on its list (keyed on the order and
  its `since`); `factory board idle` is refused while it has an order open or picked, naming it; a tell for a working
  agent is kept until its next clear or idle. Red 4 of 5.
- **F4 · One order a session:** each form and the loop say to stop (the kit clears the session); `factory board pick`
  refuses a second pick in a session (a clear owed, a verdict awaited, an ending filed, an order already picked). Red
  4 of 4.
- **F5 · An order in flight is one order of two phases,** its phase from its last ruling or its stage; confirming its
  tests is "tests accepted, code next". Red 1 of 3.
- **F6 · No mail pokes for the list types** in a converted vault. Red 1 of 2.
- **F7 / A7 · A clear is judged by the new session** (below). Red 4 of 5.
- **F8 · An owed clear, and no monitor lanes at all, go on Health** past `board.clear_owed_minutes`. Red 3 of 3.
- **F9 · Each ruling ends the inspector's order:** its session is cleared once the turn ends. Red 1 of 1.
- **F10, F11:** the loop reads the board's log only past what it last read (its first run reads none); an idle
  registration never clears a session with an order picked or reported; one clear per agent per pass. Red 3 of 3.
- **F12 / A1 · `board.denials_before_stuck`:** the denials that go back to the agent; the next makes the order stuck.
  Counted again from the owner's `free`. Red 4 of 4.

### The owner's third review of #44, each red first

- **1 · A failed clear no longer stops an agent.** A clear judged "did not take" used to stand for good: a newer
  session seen later was never looked at, a clear owed to it was never typed nor on Health, and `pick` refused while
  it was owed. Now a newer session seen at any later pass ends the failure and the clear owed to the old session.
  While it stands the kit types the agent no clear and a pick is not refused for one; Health keeps one finding naming
  `factory restart <agent>`.
- **2 · The loop goes by the lane and the board, not only by what an agent registers.** An agent whose session is up
  and whose monitor lane has read idle for `board.stopped_minutes` has stopped. With no order picked or awaiting its
  verdict it is told of its list as an agent registered idle is (a freed, mail, answer or reopened order). With an
  order picked it is typed one line naming the order and its three endings, once for that order in that session;
  still picked and stopped the same time again, it is on Health, kept while that holds. A session not up with an
  order picked is on Health after the same time. Nothing is typed while the usage gate is shut.
- Red first, through the watcher's own pass: 8 of 10 (the other two, a working lane and a shut gate, are guards).
- **3 · Not done here: that a real `/clear` gives the monitor's lane a new session id.** It needs a live session
  running the mod, which this build does not touch. Until it is seen, a clear judged wrongly costs one Health finding
  and no agent: item 1.

### The owner's third review of #43, carried here, each red first

- **1 · `component` to or from `vault` is the owner's on a task with orders or holds,** so the vault can no longer
  make such a task its chore and then set its kit fields (2 of 14 red).
- **2 · `method/board.md`: an agent never runs an owner's command, by any route;** what gets past both checks is named
  there and below (2 of 10 red).
- **3 · A Claude Code process of any user among the parents refuses an owner's command,** not only the same user's
  (1 of 9 red). A suite run from inside a Claude Code session therefore runs detached:
  `python3 tests/run_detached.py <the suite's command>` (`tests/README.md`); CI runs as before.
- **4 · `rg` and `git grep` may name the variable as their pattern,** as `grep` may; an option that runs a program
  (`rg --pre`, `git grep -O`) is refused (8 of 2,363 checks red).
- **5 · `tmux send-keys` passes the fence with no target only:** a target, its own session included, is refused, so
  an agent cannot type into a window the owner opened in its tmux session (6 of 2,373 checks red).

### The owner's fourth review of #44, each red first

- **1 · The millwright stopped after each order, and was never told of new issues.** The monitor keeps no lane for it,
  so the loop could not tell its turn had ended: a clear owed was never typed and `pick` refused for good. Now the loop
  reads its tmux pane as its lane: quiet for `PANE_QUIET_SECONDS` (120) is idle. Any agent still read with no lane at
  all, once a clear has been owed `board.clear_owed_minutes`, has the clear failed: no clear typed, no pick held back,
  and one Health finding naming `factory restart <agent>`.
- **2 · A denial or "tests accepted" was followed at once by the "you stopped with an order picked" line.** Whatever
  the kit types an agent in a pass is the only line it types it that pass.
- **3 · A stopped agent told of its list and taking nothing was told again on every stop.** It is told once per
  session; a new session is told again.
- **4 · The new Health findings told the owner to `free` a picked order,** which the board refuses. They name
  `factory board stuck <order> --where ... --why ...`, then `factory board free <order>`.
- **5 · A dead monitor froze the loop's view.** The collector stamps `beat` in its history's `meta` on every tick, with
  nothing to flush too. The loop reads lanes whose beat is older than `LANES_STALE_SECONDS` (300) as no lanes, so
  `board.clear_owed_minutes`' bound applies. A history with no beat (a collector before this release) is read as before.
- **6 · Fence: `git grep --ope=<program>` passed as a search.** `--open-files-in-pager` by any abbreviation, with or
  without `=`, and `-O` in a cluster are refused; `rg --pre-glob` now passes (only `--pre` runs a program).
- **7 · The run console wrote a result letter to a requester that works orders, and poked it.** When the request was
  filed by the form, a list-type requester gets no letter and no poke: the board carries the result and the loop tells
  it.
- **8 · One order a session could slip when a failed clear ended late.** A failure that ends in the session it failed
  in owes that session a clear.
- Red first on 6fa9f66: the loop 12 of 15 (`test_v19_2_review44_fourth`), the monitor 1 of 34, the run form 1 of 16,
  the fence 10 of 16 new checks.
- **Not verified here:** the millwright's pane read against a live tmux; the review's `repro_wright` has no pane in its
  stand-in tmux, so it reaches the no-lane net (the pick allowed after an hour, the finding naming `factory restart`).

### v19.1's second review of #43, carried

All eight findings came in with v19.1 (its entry). Three places where v19.2 had moved on, each red first on the merge:

- **A held order is freed by the loop's pass only,** which tells its agent; v19.1 freed it in the write that resolved
  its last link, which skipped the tell (4 v19.2 tests red on the merge). An order stays held while anything holds it.
- **The run log counts v19.2's form fields too** (`--question`, `--where`, `--why`, a run's `--command` ...), in
  place, with their IDs kept, and caps them at `board.text_words`; they went to the log whole (4 of 8 red).
- **A task with orders has its state worked out,** the owner's `set` included (K8).

### The ledger fault, and each order's cost (the addendum, A5 to A8)

**The fault.** Before v19.2 the ledger kept one running total per agent, and a figure lower than the last was read as a
new session whose whole total was that minute's use. With two sessions of one agent reporting in turn (a restart or a
clear, the old one still sending), every turn added a whole session's total. In the first factory one agent's minute
held 18.5 billion cache reads, and its rows stepped 592 M, 596 M, 598 M, 600 M at successive minutes, from the evening
the watcher restarted the same agents eighty times; Efficiency, the meter's fit and the `usage` and `series` tools read
those rows.

- **A6: the ledger counts each session's own increase.** Totals are kept per session id (the monitor's own; a `/clear`
  starts a new one, and the mod says so). A counter lower than its session's last reading adds nothing and is an anomaly
  on Health, as is one session's minute above the bound; neither wakes anyone. An older session's late report moves
  neither the lane (`lanes_now` names the newest session and its start) nor the count. A session the monitor only
  re-learns (it restarted) starts from its figure, so the upgrade counts no live session's whole total.
- **A5: each order's cost is recorded.** One row per order that reaches a form: its agent and type, the model, each
  session that worked it with its start size (the context at its first call), when it was picked and ended, how it
  ended (done, held, stuck, denied), the calls and the four kinds of token. A token goes to the order its agent has
  picked in the board's record when it arrives, so a reply after the form is no order's; a day's order and no-order
  rows sum to its ledger (main sessions; subagents are outside it). An order picked before the upgrade says it has no
  session on record; one that ended before it has no row. Nothing acts on the figures.
- **A7: a clear is judged on the new session's reading** (the lane's session and start): an old session's reading still
  arriving never makes a clear that took look as if it did not, and with no reading the loop types nothing. **The fresh
  pass judges no kit type:** the list types are cleared by the loop and the orchestrator is on demand. `fresh.enabled`
  still gates the handoff-note restart of a standing agent that is neither a list type nor on demand, which in a kit's
  roster means only an orchestrator the owner set `standing = true` (or any orchestrator with `floor.enabled = false`).
  It plays no part in the loop's clears.
- **A8: `factory ledger repair [--apply]`, the owner's,** marks the rows the fault wrote. The rule is A6's bound applied
  backwards: one agent's (or worker type's) minute, its rows' four kinds together, above `monitor.ledger_minute_bound`.
  With it go that minute's weights, and the wake-ups and runs whose span holds it. A dry run by default, by day and agent
  with each day's total before and after; nothing is deleted, and a second run finds nothing. Every figure leaves a
  marked row out; the meter's fit drops an interval that holds one and is taken again at the next read; the hours that
  hold one are hatched on every timeline, named in `usage` (`incomplete_hours`) and `series` (`incomplete`), and
  flagged in the export. The true use of those minutes is lost and nothing is invented for it; a whole total the fault
  added below the bound is not found.

### Found on the way, each red first

- **An order the v19.1 install converted while held** carried a kit link nothing resolved once the letter passes went:
  the loop resolves it when its letter is filed or its request leaves the queue.
- **The floor pass raised when the vault's repository held its index** while writing the worked-out states: the write
  waits for the next pass, and Health names it after `floor.stall_hours`.
- **Health's held list read only the letter holds,** so it showed nothing held in a converted vault.
- **The vault lost its signal to mark sections built,** and its way to finish a chore, with the mark-built and
  inspection letters: both are orders on its list now.
- **The millwright's run request needs `letter:`;** the form names the issues letter its order came from.

### Every rule retired

- **Templates:** done, blocked, verdict, work order, question, run request (deleted); inspection, code stage, tests
  returned, rejected twice, task inspection, mark built (the kit's own letters, now `bin/letters/`, for a vault not
  converted yet; no agent reads them).
- **Stems:** `a work package` and `an inspection` (the protocol lists them as retired; the fence refuses them).
- **The floor's letter passes in a converted vault:** work-order letters, typed done and verdict letters, holds, stall
  pokes, the free-order pass and the idle pass.
- **The orchestrator's hand-out:** the kit's claim of a task, the hand line, one grounding at a time.
- **The handoff note** for a type that works orders, and the fresh restart and idle compaction for those types.
- **Every bold rule a page lost is listed with what replaced it** (`tests/test_v19_2_pages.py`, against v19.1's pages).

### Defaults one edit can undo

- **`board.tests_and_code = "two"`;** `"one"` keeps a single order that reports tests, then code.
- **`board.verdict_wait_minutes = 30`.** The prompt cache lives an hour on a Claude subscription within its plan, five
  minutes on an API key (Claude Code's `promptCacheTtl`): the wait is the reporter's, not the cache's.
- **`board.where_stopped_words = 150`:** over it, the form warns and accepts.
- **`agents.fork_subagents = false`:** env `CLAUDE_CODE_FORK_SUBAGENT=0` in every type's settings.
- **The retired letter types,** as above.
- **`[board.may]`:** each list-working type picks, goes idle and runs its own forms, and answers what is put to it; the
  inspector rules; the orchestrator adds orders.
- **The three questions put to the owner, at their defaults:** the run form writes the queue file (Q1, A); a question
  to an agent that works orders is an answer order on its list (Q2); the orchestrator has a job list of the tasks without
  orders (Q3, A).
- **A request written by hand is still checked and taken by the fence** (a request by standing approval has no form
  yet); the charters name the form.
- **A `built` order and a chore order are the vault's;** a mail, issue or answer order is closed by the kit, never
  reported done.

- **`board.denials_before_stuck = 1`:** the second denial makes the order stuck.
- **`board.clear_owed_minutes = 60`,** also the bound for no monitor lanes at all: longer than any turn that ends on a
  form should run, short enough that a session held at a prompt, or a monitor not restarted, is seen the same morning.
- **An idle agent is told once per order per `since`;** `factory board idle` is refused with an order open or picked.
- **One order a session:** a second `factory board pick` in a session is refused; the inspector is cleared after each
  ruling.
- **The mail pass and its notice batches skip the list types** once the vault is converted.
- **The v19.2 install moves the reported or picked orders of a task done before the conversion to done.**
- **A clear took when a newer session id is seen;** without one, the old check (under half the context) applies.
- **`monitor.ledger_minute_bound = 50000000`** tokens, the four kinds together, times the minutes since that session's
  last reading. A session at a full one-million-token context making a call every few seconds reads about 20 M a minute.
- **`orders-<day>.csv`** in the daily export; **`marked`** in `ledger-<day>.csv` and `/api/ledger`, which keep every
  row; **`incomplete`** on each row of `base-<day>.csv` for a day that holds a marked row.
- **The repair marks the whole agent-minute,** its activities summed, and the history's weights, wake-ups and runs of it.
- **An agent's `tmux send-keys` with no target only** (v19.1 allowed its own session too); **`rg` and `git grep`** may
  name the variable, as `grep`; **any user's Claude Code** among the parents counts.
- **`board.stopped_minutes = 10`:** the same as the wait before a clear is judged; a turn that has ended waits for
  input, so the wait only covers the monitor's lag.
- **A held order is freed by the loop's pass, not the write** (the merge of #43's second review).
- **`PANE_QUIET_SECONDS = 120`** (in `bin/theloop.py`): the millwright's pane quiet this long reads idle.
- **`LANES_STALE_SECONDS = 300`** (in `bin/fleetfresh.py`): lanes whose collector beat is older read as none.
- **No lane at all past `board.clear_owed_minutes` fails the clear,** holds no pick and is named on Health; the
  millwright's pane read as its lane, not a lane of its own in the monitor.
- **A stopped agent is told of its list once per session.**

### What no hook enforces

- **That an agent works one order a session, and keeps no note:** the charters and the loop say it; the Stop hook
  reminds once.
- **A blocked letter or a question by letter:** the fence refuses a letter's typed lines and the two retired stems, and
  the charters carry the rest.
- **An agent never runs an owner's command, by any route** (the third review of #43; `method/board.md` says so): past
  the fence and the command's parent check, a process that clears its environment and leaves its parents (`setsid`,
  `nohup`, a double fork), `ssh localhost` and `systemctl --user` are the page's rule only; `sudo -u` to another user is
  refused by the parent check, which counts a Claude Code process of any user.
- **"Stop after a form", and after a ruling:** the pages and charters say it; the kit refuses the next pick, and clears
  the session once its turn ends, but nothing stops an agent working on in the same turn.
- **That the owner runs `factory ledger repair`:** until then the fault's rows count, as before.
- **An order's cost is the board's record when each token arrives,** not the session's own claim.

### What each agent will notice

- **A trade:** its job list; two orders a piece; every ending a form; one order a session, cleared after each; `idle`
  refused while an order is open or picked. A turn that ends with an order picked and nothing filed gets one line
  naming its endings; a session that stops without registering idle is still told of new work.
- **The inspector:** done reports on its list; it rules with `factory board rule`, and stops: cleared after each ruling.
- **The vault:** answer, chore and built orders on its list; questions answered by `factory board answer`.
- **The millwright:** each `issues` letter is an order on its list; filing the letter ends it.
- **The orchestrator:** its job list of tasks without orders; `factory board add order --covers --text` writes two.

### Upgrading from v19.1

1. `factory down`: every session starts clear at `factory up`.
2. `git -C <kit> fetch --tags`, then `factory apply kit v19.2` (it renders every type's settings).
3. `factory verify`.
4. Restart the monitor before the agents start (the ledger's new key, the order costs and the session ids the loop's
   clears are judged by): `tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`.
5. `factory ledger repair`: a dry run, by day and agent, with each day's total before and after. Then `factory ledger
   repair --apply` to mark them; a second run finds nothing.
6. `factory up`.

## v19.1

**v19.1: the board is one record of phases, goals, tasks and work orders, changed only by board commands, with a ranked
job list for every agent.** From claude_code_dev's V19.1 brief, the first of five that end in v20 (v19.1 to v19.5).
**It changes no agent's loop:** agents still work by letters, and the kit keeps the record from what it already reads.
The vault and the orchestrator write the board by command; v19.2 hands the status commands to the agents. The rules
are one new method page, `method/board.md`, which is not read at start.

### What changed

- **K1 · One record.** `Board/record/` in the vault's repository: one JSON file an item (phases, goals, tasks, work
  orders, questions, run requests, gaps), a log of every change, and `board.json` with the schema version. A change to
  one task rewrites no other goal's data. Every number that existed (a task's ID, an order's, a run request's) is kept.
  A change is written atomically (a journal in `.git` undoes one that died half way, on the next read) and committed
  alone. `floor/orders.json` keeps the floor's own bookkeeping and no order: nothing is kept twice.
- **K2 · Status is worked out from links.** An order waits only on a question, a run request or another order; it moves
  new → held or open, open → picked, picked → held, held → open, picked → reported, reported → done or back to picked,
  picked → stuck, stuck → open, and no other way. A loop of orders is refused as it is filed, by name. An order held
  past `board.held_limit_hours`, and every stuck order, is on Health for the owner. The kit works out a task's state
  from its orders, and a goal's from its tasks.
- **K3 · One way in: `factory board`.** Every change is one command that sets named fields of one item, checks the
  values (a bad one is refused with its fix) and commits that change alone; reading (`jobs`, `show`) is a command too.
  Who may run which is `[board.may]` by agent type, today's roles by default. An agent runs it in its own session.
  **A kit write never waits on a vault edit:** the dirty-note wait goes, with its Health line, in a converted vault. In
  this release the kit calls the status commands itself from an order's stage, a letter owed and a run request.
- **K4 · A ranked job list for every agent** (`factory board jobs <agent>`): in progress first, then linked orders
  before free ones, by task priority, then held; worked out, never stored.
- **K5 · The notes are rendered** from the record at every change, at their paths and block IDs, each saying it is
  generated. **A rendered note is never read back as the source.** The fence's `BOARD` replaces `TASK_NOTE` and
  `READY` in a converted vault: no agent writes the record or a note by any tool.
- **K6 · A running factory converts in one step,** in `factory apply kit`, with the factory down: every goal note, task
  note and floor order into the record, the notes rendered, the round trip proved. A note it cannot read, or one whose
  values the round trip would change, stops the install before anything is written, by name.
- **K7 · Everything else reads the record:** the vault's one note reader (`vaultnotes.read_note`, under the check, the
  monitor's Board and Roadmap, citations and the data tools), the floor, the watcher, task times and the Health
  document. No screen changes (v19.5), but Health gains the board's lines.

### "Nobody sets a task's state" waits for v19.2

The owner's call (2026-11-29). In this release the record keeps each task's and goal's state, moved by today's events
through board commands (the kit's moves, the vault's planned to open, the owner's sign-off), and the kit also works it
out from the orders. **Only a task with at least one order is compared;** a task with no orders is never a
disagreement, and tasks finished before the conversion keep the state they were recorded with. **Health shows the
disagreements as a count that opens** ("the board: N tasks whose kept state and orders disagree"), never a list on the
page. The worked-out state takes over in v19.2.

### The owner's second review of #43, each red first

- **Only a writer recovers a half-written change,** under the lock; a change that reached git is kept, never undone.
  Readers take the lock shared and never repair.
- **`factory board set` takes a goal or a task,** and refuses an order, a phase, a question or a gap by naming the
  command for it; the kit's fields (state, orders, holds, the log) are the owner's alone, except planned → open and the
  vault's own chores.
- **An owner's command refuses a caller with Claude Code among its parents,** read from `/proc` (or `ps`), failing
  closed when the process cannot be read: a script, `env -i` or a cleared environment no longer lets an agent's
  session run one. The owner's own terminal works as before.
- **The fence reads the owner-shell spellings by command:** quotes, backslashes and line continuations normalised;
  `env -S`, `${!CLAUDE…` and the name itself refused for every agent; an environment dropped beside `factory`,
  `factory-*` or `fleet-*`; and, for agents (`OUTSIDE_SESSION`), a tmux command that starts a process, `at`, `batch`,
  `systemd-run`, `screen` and `crontab` other than `-l`. Reads such as `grep CLAUDECODE` pass.
- **An order that comes after another is held on the live path,** as the board writes it, not only at settle.
- **`ask`, `gap` and `idle` number and write in one locked section:** two at once never take one number.
- **One function says which agent a session is,** for the fence and both commands: the project folder, then the
  transcript, then the working folder, the deepest agent folder winning.
- **Free text is capped at `board.text_words`,** and the run log keeps `<N words>` for it, never the text.
- **Found on the way:** the scanner read `env - rm X` as a command named `-`, which hid the delete; it skips a bare `-`
  now, and its pin in `hook.py` is `897ee37ded5feb67`.

### Defaults one edit can undo

- **`board.text_words = 300`:** every free-text field of a board command; a longer one is refused. The run log's
  summary (`<N words>`) and the tables that say which words are free text.
- **Who counts as Claude Code among a command's parents:** a process whose name, argv0 or argv1 is `claude`, or whose
  first two arguments hold `@anthropic-ai/claude-code`, of the same user (any user when the command runs as root); the
  walk stops at a parent it cannot read, falls back to `ps`, and fails closed only when the command's own process
  cannot be read. No terminal (tty) is required.
- **The tmux reads an agent may run,** by exact name; `send-keys` to its own session or with no `-t`; `crontab -l`.
- **A chore is a task whose component is `vault`** before and after the change; a held order with nothing holding it
  and no stage goes back to open.
- **`board.held_limit_hours = 24`;** for an order the install converts, counted from the install.
- **`board.denial_note_words = 150`:** over it, `rule` warns and accepts.
- **`[board.may]`:** the vault `add goal`, `add task`, `add requirement`, `set`, `edit`, `priority`, `gap`; the orchestrator
  `add order`; the inspector `rule`; reading anyone's; the owner, in their own shell, any. A type left out keeps its row.
- **The layout:** `Board/record/`, one file an item, tasks under their goal's folder, the log by month.
- **A task's front matter keeps its names in the record:** `waits_for` is its link to the tasks it comes after, `rank`
  its priority.
- **One floor order carries tests and code until v19.2,** so `tests accepted` moves an order reported → picked, by
  `rule`; `unplaced` maps to `new`; a withdrawn order is `withdrawn`, out of its task's roll-up.
- **`factory board add order` numbers the order as `factory order new` did** (the floor's issuing); `factory order`
  stays for `place` and `withdraw`.
- **`factory board edit`, the vault's, changes one body line** of a goal or task, found exactly once: a `setup::`
  tick, `reviewed::`, `carried forward::`, prose, a requirement's sentence with its block ID kept. The brief's list had
  no command for a note's body, which the vault edits today by hand.
- **The kit's commits to the record skip the vault repository's pre-commit hook** (`--no-verify`: the page-cap
  check is for the vault's own pages; a rendered note and a JSON record file are the kit's). No merge trigger runs
  there: it is only ever a crew repository's.
- **A hand edit of a rendered note past the fence** is replaced at the next change, and the record's log says so.
- **Efficiency keeps reading the notes' git history,** which every change continues: the kit commits a note with its
  record file.

### What no hook enforces

- **A `factory` command run with its CLAUDECODE dropped:** the fence refuses the spellings above (`OWNER_SHELL`), and
  the command refuses a caller with Claude Code among its parents. Past both: a process that clears its environment
  and leaves its parents (`setsid`, `nohup`, a double fork), `ssh localhost`, `systemctl --user` starting a unit that
  exists, `sudo -u` to another user, and Python importing `board` and calling it directly (the fence's write rules on
  the record stand there).
- **`factory up`, `down`, `restart`, `status`, `envs`, `attach`, `watch`, `fresh`, `check`, `table` and `monitor`**
  have no owner guard, as before this release.
- **What a board command does:** the fence reads the command's name and refuses a type `[board.may]` does not name; the
  command checks the values and the readiness gate itself (a goal to `working`, a task `planned` to `open`, only while
  `factory check vault --ready` passes). A command hidden in a script is past the fence (it reads command text), and is
  refused by the command itself while the script runs under an agent's session.

### What each agent will notice

- **The vault:** the board is a record it changes with `factory board`; its notes are rendered and closed to its hand.
- **The orchestrator:** it takes an order's number with `factory board add order <task> <trade>`.
- **The inspector:** nothing yet; its `rule` comes with v19.2.
- **A trade:** nothing yet.
- **The millwright:** the window lists the vault's and the orchestrator's charters, read through their imports.

### Upgrading from v19

1. `factory down`: the conversion runs with the factory down.
2. `git -C <kit> fetch --tags`, then `factory apply kit v19.1`. The plan lists the conversion: the goals, tasks and
   orders it carries, the orders' statuses, the holds as links, and every note that differs in its front matter's form.
3. `factory verify`.
4. `factory up`.
5. Restart the monitor: `tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`.

## v19.0

**v19.0: agents run their own commands in their own sessions.** A fix to v19, found while building v19.1. Claude Code
sets `CLAUDECODE` in every agent's shell, and the guard every `factory` command shares refused a command run with it
("this runs only from the owner's own shell"). So inside an agent's session:

- **the orchestrator could not take a work order's number** (`factory order new`, v18.2), place an order the install
  could not place, or withdraw one (`factory order place`, `factory order withdraw`);
- **the millwright could not read an update window back** (`factory window check`, v18.1).

No test ran the command as an agent runs it: the order tests called `floor.issue` directly. Now `factory order` and
`factory window` let a session through, and the fence still decides which agent type may run each (`ORDERS`, the
orchestrator's; `WINDOW_CHECK`, the millwright's). Every other command still refuses a session, the owner's
`factory floor` among them. Red first: 2 failures (`bin/tests/test_v19_1_agent_commands.py`).

**Its name.** The kit reads a release as `vN` or `vN.M`, so the fix between v19 and v19.1 is `v19.0`, which sorts after
v19 and before v19.1. `bin/tests/test_v19_0_install.py` proves the install: from v18 on the first factory's shape, the
walk is v18.1 to v18.7, v19 and v19.0, and `factory verify` passes; a factory on v19 applies v19.0 alone.

No agent's file changes, so there is no `upgrades/v19.0.toml` and no update window. Defaults one edit can undo: none.

### Upgrading

- **From v18:** v19's upgrading list, with `v19.0` in place of `v19`: `factory apply kit v19.0` walks v19 too.
- **From v19:** `git -C <kit> fetch --tags`, `factory apply kit v19.0`, `factory verify`. Nothing restarts: an agent
  runs the kit's `factory` from the checkout, so its next command is v19.0's.

## v19

**v19: the release the first factory installs, carrying v18.1 to v18.7.** It adds no feature. It gives the install a
test of the exact catch-up the first factory will run (`bin/tests/test_v19_catchup.py`, on `bin/tests/catchup.py`,
which a later whole version reuses with its own walk), a check of what the point releases left unjoined, and one
upgrading list. No `upgrades/v19.toml`: the catch-up found no agent's file that needs one.

### The point releases it carries

- **v18.1:** an install the millwright can finish, and the owner never fixes by hand.
- **v18.2:** the kit holds the stages and the board's task states, and the orchestrator runs per task.
- **v18.3:** the vault decides, and disposable workers do the reading, writing and filing.
- **v18.4:** fewer trips to the owner, and more done in each one.
- **v18.5:** a question no longer stops a task, quiet failures get loud, and carried work is the kit's.
- **v18.6:** ready to be read by strangers.
- **v18.7:** the factory's MCP server, with the dashboard's figures and a design session's tools.

### What the catch-up test found

A toy factory shaped as the first factory stands on v18 (an accomplished goal with nothing undone and two
`carried forward::` lines naming requirements that exist, a carried task whose `goal:` names the working goal while its
ID keeps the old goal's prefix, a working goal of over a hundred tasks with two of the owner's chores, seven orders in
flight, fifty letters waiting for the orchestrator, a project's script writing to agents, a hand-installed mailroom, a
monitor with its history) runs `factory apply kit v19`, `factory verify`,
`factory down` and `factory up`, then the watcher's first two passes, on real files through the kit's own readers.
What it found, each fixed with a test that failed first:

- **An order whose trade wrote its number in capitals (`**Order:** WO-N`) was left unplaced** by the install, which
  compared the line exactly. The install and the floor pass now read it as every reader does (`floor.order_key`).
- **The install's plan listed as "claimed with no work order" every task whose order it was about to place,** telling
  the owner the orchestrator would ground tasks it never will. The plan now leaves them out.
- **The server named the project by the factory's slug,** where the chats call it by the old service's name in every
  call. `[mcp] name` keeps their name, and `factory mcp settings` prints it.
- **Every trade with a placed order was counted idle with free work on the watcher's first pass,** its session still
  starting. A trade is counted only once its session has made a call since the later of the kit's placing and the
  watcher's own start, which each `factory up` makes afresh (`watch/loop-started.json`).
- **The kit would have handed the orchestrator the owner's chore** (`component: owner`, `orders: []`), ranked before
  the working goal's open tasks and waiting on a task not done. It hands out no chore that is not a trade's (the
  owner's, as the vault's) and no task with a wait not met; such a chore blocks no grounding, and Health lists the
  owner's open chores as his ("your chores"). A wait is read as the check reads it: a task's, met when that task is
  done; `setup:<id>`, met when the owner's step is ticked (the review of #41: a ticked step's task was otherwise never
  handed out). An open task the kit holds back for a wait is on Health with what it waits on.
- **`factory verify` failed the install while the old mailroom held the address** on a factory whose factory.toml
  already had a `[mailroom]` table: its server line is now a WARN naming what to carry and stop.
- **The orchestrator's first start after the install** was for "a letter it left you", with fifty waiting from before
  the install. Its prompt now says those predate the install and their orders' stages are already placed, so it files
  them and acts only on one that still asks something of it.

And, reading the point releases together (K2):

- **The floor pass poked a stall before it decided the holds,** so an order held as of that pass had its trade poked
  once. The holds come first.
- **The Board matched a task note's orders to the record by their text,** so a bare number showed twice, once with no
  stage. It reads each through `floor.order_key`.
- **Health's lines sat where each release put them.** They now run most urgent first: a part failing, the watcher,
  the meter, a session stopped at a permission prompt, stuck letters, the floor (stalled, idle with a free order, what
  it left, held, its counts), the MCP server, provisional decisions, standing approvals, issues, the mailboxes, then
  what only informs.
- **Upgrading steps that named a command to run that is no longer the owner's or never existed** are corrected in
  place: v18.5's `factory apply settings` (the install writes them, v18.1) and the `factory monitor restart` of
  v18.4, v18.5 and v18.7 (there is none: `tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`).
- **The commands the releases added** are in `factory`'s usage text and the README's table (`order withdraw`,
  `check vault --provisional` among them), and `factory.toml.md` gives every setting with its default.

### One loop, one order

The watcher's loop: the fresh pass, then every 2 minutes, in this order:

1. **runs:** the queue kept (`withdrawn/` made, a `refiles:` replacement, a withdrawn request's waiters told), the
   unasked runs (standing templates and open rerun windows), the owner's notice;
2. **floor:** the typed letters (stages moved, inspections asked, verdicts acted on), a withdrawn order's task looked
   at again, **the holds** (each task's, then each order's), **then the stall pokes**, planned tasks opened, a held
   order's trade told of its free one, the idle count, an overturned decision's tasks reopened, the notes written;
   then the orchestrator started, handed a task or stopped;
3. **mail**, then **open**, then **morning**.

The preflight is no pass: it runs wherever a request is read (as it is filed, at the console, by the unasked runs).
`closes` is empty in every manifest of the walk, so the millwright is sent no list.

### Defaults one edit can undo

| Setting | Default | From |
| --- | --- | --- |
| `mcp.name` | the factory's slug: the name the server serves the project under | v19 |
| the idle count | a trade counted once its session has called since the later of the placing and the watcher's start (`floor.idle_pass`) | v19 |
| what the kit hands out | no chore that is not a trade's (`component: vault` or `owner`: `floor.NOT_A_TRADE`), and no task that waits on a task not done or an owner's step not ticked; Health lists the owner's open chores as his, and each open task held back for a wait | v19, the owner's |
| Health's order, and holds before stall pokes | as "One loop, one order" and "What the catch-up test found" give them | v19 |
| `mcp.enabled` | true where an `[mcp]` (or `[mailroom]`) table is, none otherwise | v18.7 |
| the figures tools' caps | 50 rows and 4096 bytes an answer, 20 a page, 400 points and 8192 bytes a series, 92 days of hourly rows; figures older than 180 s say the monitor is down; a source over 1 s taken again after 30 times its cost, at most 900 s | v18.7 |
| the design tools' caps | an answer 8000 characters, a page 32 KB, 20 pages and 256 KB a package; `questions` 20 at a time, 4096 bytes | v18.7 |
| `questions.provisional` | true: a gap with a default and an undo proceeds on it | v18.5 |
| `EXPECT_SECONDS` | 2: an `expect:` pattern's time over a run's output | v18.5 |
| `runs.standing`, `runs.standing_per_day`, `runs.standing_watch`, `runs.suggest_min` | true, 10, 30, 3 | v18.4 |
| `runs.rerun_minutes`, `runs.rerun_max` | 60, 10 | v18.4 |
| `runs.here_minutes`, `runs.here_lengths` | 60, [30, 60, 120] | v18.4 |
| `runs.notice_cmd`, `runs.notice_waiting`, `runs.notice_hours` | unset, 5, 4 | v18.4 |
| `subagent_models`: `scribe`, `mail-clerk`; their `maxTurns` | sonnet, haiku; 40, 30 | v18.3 |
| `floor.enabled`, `floor.stall_hours`, `floor.orchestrator_idle_minutes`, `floor.grounding_hours` | true, 24, 10, 2 | v18.2 |
| `standing` on the orchestrator's `agents.<stem>` | false: on demand; true makes it a standing session again | v18.2 |

v18.1 and v18.6 add none. v18.1's one decision stands: a failed verify keeps the millwright's write access to the
listed files until the window's own time runs out (`ops.update_window_hours`).

### What no hook enforces

- **v18.1:** that the millwright reports what the read-back printed; a shell write of a listed crew `CLAUDE.md` is
  refused, not read.
- **v18.2:** the typed lines are the trade's to write correctly and the verdict line the inspector's (a line the pass
  cannot read is a finding, never a guess); that the orchestrator asks the kit for every number (the pass ignores a
  work order under a number it never issued); `LETTER_SENDER` reads a letter's name, not its lines.
- **v18.3:** one scribe at a time; the vault's words placed unchanged; a mail clerk's poke (it says whether it went).
- **v18.4:** that a block declared read-only writes nothing; that a standing request is never used to read what an
  agent's hooks refuse it, beyond what the kit can judge; several requests of one shape filed first alone, and a live
  change as a script tested with a dry run; what the preflight cannot name (a command built at run time); what a path
  blank's folder holds beneath it.
- **v18.5:** whether a gap is truly reversible; a proof's expectation written from the requirement's own words; a
  rule switched on for every producer lists them; a trade's three rules for a held order.
- **v18.7:** no identity is added (a session signs as a name `[mcp] senders` allows); what a session reads beyond
  its own mail is a rule in the server's instructions, not a check.

### What each agent will notice

- **The vault:** at its restart, two workers it can send (the scribe, the mail clerk), the gap hunt's two sections,
  provisional decisions it writes and a design session confirms, a ruling by letter applied as written where its own
  rules allow; the kit sets the board's task states and opens planned tasks where it can read the wait; one upgrade
  letter per release in the walk.
- **The orchestrator:** it no longer stands. The floor pass starts it fresh, with no handoff note, for the letters
  waiting in its mailbox (its first start after the install says those predate it: it files them and acts only on one
  that still asks) and then for each task; it grounds, takes each number from the kit and dispatches; it is never handed
  the owner's chores; no staging, no holds, no proposing done, no reports.
- **The inspector:** the kit asks it for each inspection and every verdict goes to the orchestrator's mailbox; a
  proof's `expect:` is written from the requirement's words; what it files is preflighted.
- **A trade:** its done letter's typed lines (`Order`, `Stage`, `Commit`); the kit releases its code stage; a hold's
  file name carries its order, and it may be told once of its next free order; a request that cannot run is refused
  as it is filed, with the fix; its implementation subagent.
- **The millwright:** it runs `factory window check` before it reports; settings are the kit's; its window installs
  the vault's two workers and its gap-hunt skill, and each trade's implementation subagent.

### The first day

What the owner will see that is not a fault:

- the vault's eight upgrade letters, one per release in the walk, and its letter asking to commit the pages the kit
  re-rendered;
- the orchestrator absent from `factory status` until the floor pass starts it: once for the letters waiting in its
  mailbox, then for each task;
- the owner's own chores on Health as his ("your chores"), never handed out by the kit; the open task of a planned
  goal that the accomplished goal's line names, counted once, not started;
- held orders on Health (a trade's question to another agent, a rerun waiting on him), and a trade told once of its
  free order;
- no standing approval until he approves one;
- figures that read "none" until there is a day of history: task times, the floor's stages, standing runs, the
  server's calls.

### Upgrading from v18

Each step is one the catch-up test runs, in this order.

1. `git -C <kit> fetch --tags`, then `factory apply kit v19`, and `y`. The plan lists the walk (v18.1 … v18.7, v19,
   each with its line), the orders in flight it places at their stages and any the orchestrator is to place, and the
   claimed tasks with no order. The install writes every agent's settings itself and places the orders; the vault
   gets its eight letters, and the millwright its window (the vault's scribe and mail clerk and its gap-hunt skill,
   each trade's implementation subagent).
2. `factory verify`, once the millwright reports: it passes and writes the install's line (v19, from v18, the walk).
   Where factory.toml already has a `[mailroom]` table, its server line is a WARN while the old service holds the
   address, naming steps 3 and 4; it does not fail the install.
3. The old mailroom's settings and secret, carried into the factory's **before** the old service stops:
   `factory mcp settings --from <its mailroom.json>` prints the `[mcp]` table to paste into factory.toml (with
   `name` when the chats call the project something other than the factory's slug) and the line for the secret file.
   While the old service holds the address, the new server cannot take it, and verify names the next step.
4. The old service stopped, **before** the factory is restarted: `sudo systemctl disable --now mailroom`; then
   `factory down` and `factory up`. It says the server started once it answers, and leaves the orchestrator to the
   floor pass.
5. One call from a chat: `status`. It answers on the same address, under the same public host name, with the same
   secret, under the project's name the chats already use.
6. Restart the monitor (`tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`) and check:
   Health reads "kit v19 · latest v19 · 0 behind"; the MCP server's line is there; a figure with no history reads
   "none". (Step 4's `factory up` already started the vault on the workers the window installed.)
7. Last and optional: `factory standing candidates`, and approve the shapes you agree with; `factory mail sweep` and
   `factory mail sweep --old-names` as dry runs, then `--apply` what you agree with.

**About CI:** the history check stays red on `main` with its 30 pattern-5 hits; this release adds none.

## v18.7

**v18.7: the factory's MCP server.** From claude_code_dev's V18.7 brief. The mailroom shipped in the kit but stood
apart from it: its own settings file, a root-owned service installed by hand, its own copies of the letter-name
rules, the settings reader and the poke, and nothing of it in `factory up`, `verify` or Health. A design session could
read letters, the vault and listed folders, and nothing the dashboard shows; one session pulled 300 lines into its
context from a single search. This reopens M6 (the server's settings in `mailroom.json`): `OPEN.md`'s Closed list
records it superseded, with the date and the owner's words.

### What changed

- **Its name (K1).** The mailroom is the factory's MCP server: the folder `factory_mcp/` (not `mcp/`, which would
  shadow the `mcp` package it is built on), the settings table `[mcp]` in factory.toml, the secret
  `FACTORY_MCP_SECRET`, the server name `factory`, and the pages. **What still answers to the old name, this release,
  each with one line at start saying the new one:** the `[mailroom]` table, `MAILROOM_SECRET` (in the environment or
  the secret file) and the old settings file `mailroom.json` (`MAILROOM_CONFIG`), with which the old service still
  runs the server. Both tables at once is refused. **The address and the secret do not change** (the port stays
  8765, the URL `/<secret>/mcp`), so no connector breaks once the old service's settings are carried over:
  `factory mcp settings` prints them (Upgrading, step 1).
- **The factory runs it (K1).** `[mcp]` holds `enabled`, `host` (loopback), `port`, `public_hosts`, `senders`,
  `poke_skip`, `vault_exclude`, `file_roots`, `secret_file` (`<tools_dir>/mcp/secret.env`, never committed, never
  served), `tmux_session` and `python`. `factory up` starts it in its own tmux session (`<prefix>mcp`) as it starts the
  watcher, `factory down` stops it, `factory status` shows it, and `factory verify` fails while it is down, naming the
  owner's fix. A port already taken is said in one line and nothing starts on it. A factory with no `[mcp]` or
  `[mailroom]` table runs none, as today.
- **One copy of each rule (K1).** It reads factory.toml with the kit's settings reader, names letters by
  `hooks/mailnames.py`, and pokes by the kit's poke, so a poke waits while the usage gate is shut, as every other
  poke does. (A project still described the old explicit way keeps its own poke this release.)
- **A record of calls (K1, K5).** Each call is one line in `<tools_dir>/mcp/calls.jsonl`, an owner file: the tool, the
  time, and for a file tool its root and path. Health has a line: up or down and since when, the last call, calls
  today by tool.
- **A new mailbox by one command (K2):** `factory mailbox new`, the owner's (`<name>`, a dry run until `--apply`),
  makes the mailbox and its `handled/`, allows the name to sign (`[mcp] senders`, unless a pattern there already
  does), and prints what the owner tells a new chat. A name taken, or an agent's, is refused. It is never a tool: a
  session cannot make itself a mailbox. The running server reads factory.toml again when it changes, so the name may
  sign at once, without a restart; a factory.toml that no longer reads is refused until it does, never served from
  the settings it had.
- **The figures, as small tools (K3).** The collector writes `<tools_dir>/monitor/figures.json` each poll, from its own
  sources, stripped of every letter's body, every request's command, and everything of devices, sign-in and pairing.
  Ten tools read it: `status` (where things stand, under 2 KB; its description says to call it first), `usage`,
  `efficiency`, `agents`, `mail_flow`, `tasks`, `orders`, `runs` and `times` (how long things take, as a count, a
  median, a ninth decile and the oldest still open, from the kit's own records: a letter to its first read and to
  its reply, a request to its run, an order in each stage, a question to its ruling, each also by agent or goal,
  every group summing to its kind). `usage` groups by worker too: each agent's workers and the agent's own share.
  And `series` (K3.2): one figure over time, as columns, its total in each hour, day or week of a period the caller
  names (`48h`, `30d`, `13w` or two days), in the factory's zone, split by one of its groups when asked. The figures
  are usage (weighted tokens, by agent, worker, model or activity, from the ledger), letters written, first reads,
  replies, orders entering a stage, requests, runs, rulings and tasks done (counts, from the kit's records). The
  figures file keeps them by the hour for 13 weeks (`usage_hourly`, and `times.hourly`); an answer is at most 400
  points and 8 KB, the smaller groups summed as `other` past that, and a period too long for its bucket is refused
  with the number. Each series sums to its plain figure (tested: usage to usage by agent, runs to `times`' count). Each answer is at most 50 rows and
  4 KB, says when its figures were taken, and when cut says so and names the filter that narrows it. When the monitor
  is down, a tool says so with the time of the last figures. No figures tool writes. Each poll records how long
  each source took (`took`, in seconds) and when each source's figures were taken (`as_of`). A source that took more
  than a second is taken again only after 30 times its cost, at most 15 minutes, its last figures carried between,
  and an answer from carried figures says when they were taken. Measured on an invented factory
  (`monitor/tests/figures_cost.py`: 4,000 letters, a 3 MB poke log, 300,000 ledger rows over 92 days): the first
  poll took 9.5 s (the Efficiency document 6.5 s, the hourly usage 1.9 s), each poll after it 1.1 to 1.5 s.
- **Paging (K3.7).** `list_mail`, `vault_list`, `vault_search`, `files_list` and `files_search` answer 20 at a time,
  take `offset`, and `count_only` gives the total alone.
- **Tools for a design session (K4):** `goal` (one phase's readiness: the check's own result, its open questions, its
  gaps by kind), `plan` (the phase as rows, with the review's operations; a column left for streams), `questions`
  (every open question the calling name has not yet ruled on, of one goal when named, each as one packet, 20 at a
  time and at most 4 KB; and the provisional decisions it is to confirm), `rule`
  (answer one question, confirm a list, or overturn one, as one letter to the vault) and `propose` (changes to the
  vault as one package with its cover letter, whole or not at all). Each sends a letter by the protocol, signed by
  the calling name and poked as any letter is. `mail/templates/ruling.md` gives the ruling's form and
  `method/working-with-the-owner.md` says the vault applies it as written, where its own rules allow (its charter
  is above any letter; the owner's call on the review of #40). A letter `rule` writes is never offered
  back by `questions`. Rulings sent in a row take a number each (the next number counts those promised by letters
  the vault has not yet handled), and a decision note's fence is longer than any in its answer, so a fenced block
  arrives whole. An answer, a page, the pages in a package and a package each have a cap, refused with its number;
  a page name with a control character is refused before anything is filed.
- **The file tools stay (K5):** `files_list`, `files_read`, `files_search` read the listed roots as before, and the
  record says what was read through them.

### What agents will notice

- **Every agent:** `mail/PROTOCOL.md`, `method/handoff.md` and `method/naming.md` say the factory's MCP server, and
  the protocol names `[mcp] senders`; nothing an agent does changes.
- **The vault:** `method/working-with-the-owner.md` gives "A ruling by letter": a ruling, a confirmation, an overturn
  or a package from a design session arrives in the form of `mail/templates/ruling.md`, and it applies it as written,
  where its own rules allow; when one would break a rule of its own, it says which to the sender.

### What no hook enforces

No identity is added: a session signs as a name `[mcp] senders` allows, as before. What a session reads beyond its own
mail is a rule in the server's instructions, not a check: nothing on the server asks who is calling. The owner will
decide from a month of the call record whether the file tools stay.

### Defaults one edit can undo

| Setting | Default | Off |
| --- | --- | --- |
| `mcp.enabled` (`enabled` in `[mcp]`) | true where an `[mcp]` (or `[mailroom]`) table is, none otherwise | `enabled = false`: `factory up` starts no server, verify does not ask for one |
| `MAX_ROWS` (`factory_mcp/figures_tools.py`) | 50 rows a figures answer | raise it |
| `MAX_BYTES` (`factory_mcp/figures_tools.py`) | 4096 bytes a figures answer | raise it |
| a list or search's `limit` (`PAGE`) | 20 | pass `limit` |
| `STALE` (`factory_mcp/figures_tools.py`) | figures older than 180 s say the monitor is down | raise it |
| `SLOW`, `REPEAT`, `MOST` (`monitor/collector/figures.py`) | a source over 1 s is taken again after 30 times its cost, at most 900 s | `SLOW` very large: every source every poll |
| `SERIES_DAYS` (`bin/factorytimes.py`) | 92 days of hourly rows in the figures file | lower or raise it |
| `MAX_POINTS`, `SERIES_BYTES` (`factory_mcp/figures_tools.py`) | 400 points and 8192 bytes a series | raise them |
| `MAX_ANSWER` (`factory_mcp/design_tools.py`) | 8000 characters a ruling's answer | raise it |
| `MAX_PAGE`, `MAX_PAGES`, `MAX_PACKAGE` (`factory_mcp/design_tools.py`) | 32 KB a page, 20 pages, 256 KB a package | raise them |
| `questions` (`PAGE`, `MAX_BYTES`, `MAX_OPTIONS` in `design_tools.py`) | 20 packets, 4096 bytes, 600 characters of one question's options | raise them |

And, each a choice in the kit: `COUNT_CAP` (a count stops at 5000 and says so); the server follows the watcher's
pattern, its own tmux session, because `factory up` does not start the monitor; tools read the figures file rather
than the collector's API, which needs the owner's sign-in; a ruling carries the decision note to place, with the next
D-number past the vault's and those promised by letters still waiting; `times` has no release from tag to tag (the kit keeps no record of when a tag is made);
the old `mailroom.service` template is removed.

### Upgrading

1. `factory apply kit v18.7`, then `factory mcp settings --from <the old service's mailroom.json>`. It writes
   nothing: it prints the `[mcp]` table and what is not a setting there. The old service kept five things outside
   factory.toml, and each must be carried, or the server will not answer as it did:
   - **in place of the `[mailroom]` table, the printed `[mcp]` table:** `host`, `port`, `public_hosts` (without
     them, a call under the tunnel's name is refused `421`) and `file_roots` from mailroom.json, with the old
     table's own keys;
   - **the secret:** the old environment file's `MAILROOM_SECRET=` line, as `FACTORY_MCP_SECRET=` with the same
     value, in the secret file (`<tools_dir>/mcp/secret.env`, 0600, never committed); without it the server exits
     at once;
   - **the timezone:** the server dates letters in `project.timezone`, no longer the old file's;
   - **the project's name:** the factory's slug now, which `list_projects` names; a session that called it by the
     old name is told it is unknown.
2. The owner stops the hand-installed service, with `sudo`: `sudo systemctl disable --now mailroom`. Until then
   `factory up` sees the port taken and says so in one line.
3. `factory up`: it starts the server in `<prefix>mcp` and says it started only once its address answers; if it
   does not, it says so with the last line of the server's log (`<tools_dir>/mcp/server.log`). Restart the monitor
   (`tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`) for the figures file and
   Health's line.
4. `factory verify`: `ok   factory mcp <address>`.
5. The connector keeps its address and secret; the owner renames it in his own account if he wishes.

## v18.6

**v18.6: ready to be read by strangers.** From claude_code_dev's V18.6 brief. The owner is making this repository
public, as it is, with its history and its pull requests, under the MIT licence. **Nothing an agent or a factory does
changes:** no charter, method page, hook, setting or letter shape moves, so there is no `upgrades/v18.6.toml` and no
update window. Built from `main` after v18.3, beside v18.4 and v18.5, which are not merged yet.

### What changed

- **`LICENSE`:** the MIT licence, 2026, SlyChung. The README names it.
- **`README.md`, rewritten for someone who knows Claude Code and nothing of this project,** under 1,200 words: what
  the kit is, a picture (`docs/images/board.png`, the Board served from the monitor's invented sample data), who it
  is for and that it is a personal project whose settings and letters change between releases, who is on site (the
  vault's two workers, the orchestrator started per task), the kit holding each order's stages and the board's task
  states, the run console, a quick start (the toy factory's test walks it; the README says what it leaves out), and
  how the kit is built: briefs, a cloud session's pull request with its real counts, the owner's review and merge,
  most commits written by Claude Code. Standing approvals are not in it: they arrive with v18.4.
- **`docs/field-guide.md`:** the kit, not the orchestrator, releases the code stage and chases stalls (true since
  v18.2); the run console's row; what the monitor and the mailroom listen on, and the settings that change it.
- **`docs/build/README.md`:** the folder is the build record; each file's purpose in a line; why the first factory is
  named there and nowhere in the kit's own folders.
- **`SECURITY.md`:** report a weakness in the fence, the hooks or the dashboard privately, through GitHub's private
  vulnerability reporting. **`CONTRIBUTING.md`:** issues welcome, talk before a pull request, the rules in
  `CLAUDE.md`. `CLAUDE.md` says a fork's pull request checks the committed deny-list shapes only.
- **Held by tests:** every relative link in the README and under `docs/` (outside the build record) resolves; every
  `factory` command the README and the field guide show is one `factory` knows (`factorycli.COMMANDS`; `factory help`
  now lists itself); the monitor binds `monitor.bind` (127.0.0.1) and makes its login token at each start; the
  mailroom binds `host` (127.0.0.1) and will not start without `MAILROOM_SECRET`; the history job and the kit's
  deny-list test pass with `FACTORY_DENYLIST` unset, as a fork's pull request runs them.
- The monitor's READMEs said the collector binds "127.0.0.1 only"; they now name `monitor.bind`.

### Defaults one edit can undo

None: this release adds no setting and changes none.

### Upgrading

`factory apply kit v18.6` installs it as any release. No agent's file changes, so it opens no update window and
wakes no millwright.

## v18.5

**v18.5: a question no longer stops a task, quiet failures get loud, and carried work is the kit's.** From
claude_code_dev's V18.5 brief and its addendum (a held order never idles its trade). The first factory logged 15 stops
in seven days: afternoons held on rulings a design session gave in minutes once it read them, pipes that showed
"exit 0" and delivered nothing, a proof that found nothing and passed, a refused deletion nobody saw until the next
day's digest, a flood of 70 alarm letters, and a goal that closed with work still running. The brief's first commit
(the third review of #35's follow-up, `HANDLED_MOVES`) is already in `main` as v18.3's first commit.

### What changed

- **A reversible gap proceeds on its default (K1).** A question that states its default (`default::`) and what undoes
  it (`undo::`) is settled at once by the vault's marked default carrying `provisional: true`, `confirm_by: <design
  session>` and `made: <time>`; its task goes on. A question with no default, anything only the owner decides, and a
  change to a requirement already built or to an interface page two components share wait as before. The design
  session answers line by line: `provisional: confirmed`, or `provisional: overturned` with `overturned_by:` the
  ordinary decision that replaces it; the kit opens the task it was built on again. `factory check vault
  --provisional` prints each design session's list for the vault's one letter a day, named for no task, so it holds
  none. The Board marks a task built on one; Health counts the unconfirmed and the oldest's age. Nothing proceeds
  because time passed.
- **The record of defaults against rulings (K2):** per goal and question kind, provisional decisions made, confirmed,
  overturned and the median hours to an answer, on the Design screen. Counts and times only.
- **A proof says what proves it (K3):** a run request may carry `expect:`, a fixed string or a pattern written `^...$`.
  A run that exits 0 without it has the verdict "expectation not met (ran, exit 0)", which counts as failed for
  `after:`, a batch, the numbers and Efficiency. A request naming a `requirement:` is a proof and must carry one.
- **A refused or waiting session is on Health at once (K4):** a hook on `PermissionDenied` (auto mode's classifier
  refused a tool call) and on `Notification` for a permission prompt records the agent, the tool's name and the time,
  never the input, and whether a session waits at a prompt and since when. Health has a line per agent; the console
  and the owner's notice count them. The documentation (code.claude.com/docs/en/hooks) does not say whether either
  fires for a session nobody is attached to; it says the same events fire wherever Claude Code runs.
- **The owner's Mail page folds a flood (K5):** letters from one sender with one subject within an hour are one row
  with a count and their newest and oldest ages. Nothing is filed, moved or deleted, and the counts are the letters'.
- **`carried forward::` is read by the kit (K6):** `carried forward:: [[<task>]] - `<requirement>` <why>`, the
  requirement optional and written whole or as its suffix (`[[<task>]]-`r3`, <why>`, the first factory's shape, reads
  the same), `· to [[<goal>]]` when the receiver is not the goal whose `after:` names the giver; a line naming another
  goal's task carries it into that goal, where it already lives, and moves nothing. The
  giver may be accomplished with that task undone or that requirement waiting on the owner's run; the floor treats
  the task as the receiver's, first among its tasks; the receiver is not accomplished until it is done or carried
  again; the Board shows it under the receiver, "CARRIED FROM <goal>"; `--ready` lists what a goal receives.
- **A task's time, by what it waited on (K7):** per task and per goal, the hours waiting to start, grounding, with
  the trade, with the inspector, held on a design session, on the owner, on another agent, from the floor's log; a
  task from before the record counts from its first line and says so.
- **The gap hunt (K8):** a rule switched on for every producer of a record lists the producers, each one's builder
  checked against it.
- **A held order never idles its trade (K9-K12).** An order named by a waiting run request or an owed letter is held,
  on the owner, a design session or an agent; its stage is unchanged, its stall never poked to its trade, its clock
  fresh when the hold lifts; Health lists it. When an order is held and its trade has another free, the trade gets
  one line: "wo-1 (clock-t2) is held on the owner; wo-2 (clock-t2) is free: take it up". Per trade per day, the hours
  idle with a free order and the holds filed in an order's first hour against later; Health has a line for a trade
  idle past `floor.stall_hours` with a free order.

### What agents will notice

- **A trade:** its charter no longer asks it to tell the orchestrator an order is held: it puts the task ID and the
  order's number in the hold's file name and the kit reads it. It may get the kit's line naming its next free order.
  "Park it and move on" gives it three rules (ask first, park clean, never wait on a hold with a free order in hand).
  A proof request carries `expect:`. Its settings carry the permission hook.
- **The inspector:** `method/testing.md` says a proof's `expect:` is written from the requirement's own words before
  the request is filed; its charter is unchanged. Its settings carry the permission hook.
- **The millwright:** its settings carry the permission hook; the two records it writes are the owner's, and its read
  is refused as any agent's.
- **The vault:** its charter's callout says a gap whose default one edit undoes proceeds on it provisionally; the
  procedure is `method/working-with-the-owner.md`'s; it writes `provisional: true` decisions, sends each design session
  its day's list, and records their answers (never its own). `method/vault-layout.md` gives the `carried forward::`
  line. `factory check vault` refuses a goal accomplished with an undone task not carried, or with a decision still
  provisional. Its settings carry the permission hook.
- **The orchestrator:** a carried task of the goal now working is started or handed before the goal's own open tasks.
  Its settings carry the permission hook.

### What the check and the hooks enforce

- `decision.provisional`: a provisional decision with no default or no undo on its question, linked from an interface
  page, answered by the vault or with no time, overturned with nothing replacing it, or written while
  `questions.provisional` is off. `board.provisional`: a goal accomplished while one of its decisions is unconfirmed.
- `board.accomplished`: a goal accomplished while a task of its own, or one it received, is undone and not carried.
  `board.carried`: a line not in the form, a task that does not exist, a requirement not the task's, no receiver.
  `board.owner_run` exempts a carried row.
- A proof with no `expect:` is refused at filing, with the form; a run that misses it is not clean.
- The permission hook's two records are owner files: the read hook refuses every agent (`OWNER_FILE`).

### What no hook enforces

A page's rules, which the check cannot see: whether a gap is truly reversible is the vault's judgement (K1.7); a
proof's expectation is written from the requirement's own words (K3.4); a rule switched on for every producer lists
the producers (K8); and a trade's three rules for a held order, ask first, park clean, never wait on a hold with a
free order in hand (K11).

### Defaults one edit can undo

| Setting | Default | Off |
| --- | --- | --- |
| `questions.provisional = true` | a gap with a default and an undo proceeds on it | every question waits for its answer |

And, each a choice in the kit: an `expect:` pattern is matched in a child process and has `EXPECT_SECONDS` (2) to
finish over the output, or the run is a miss, "expectation not met", with the reason on the console (the review of
#39); the receiver named other than by `after:` is written `· to [[<goal>]]`; a hold counts
the owner first, then a design session, then an agent; a prompt clears on the session's next tool call, the end
of its turn, or the session starting again or ending (`SessionStart`, `SessionEnd`: the review of #39); the hour a
flood folds in is measured from its newest letter.

### Upgrading

1. `factory apply kit v18.5`: the vault's, the trade's and the inspector's pages and charters arrive with the kit
   through their imports; the install writes every type's permission hook itself, as `factory apply settings` would
   (v18.1; corrected at v19: the owner runs no `factory apply settings`), and `upgrades/v18.5.toml` reads it back;
   `factory verify`.
2. Then restart the monitor (`tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`; corrected at
   v19: there is no `factory monitor restart`), for Health's new lines, the Mail page and the Design screen.
3. Then the vault adds the receiving goal to any `carried forward::` line that needs one (`· to [[<goal>]]` where no
   goal's `after:` names the giver), and `factory check vault` lists any goal already accomplished with a task undone
   and not carried, once; its tasks stay where v18.2 leaves them. Questions already waiting on a design session stay
   waiting: K1 applies to gaps filed from now on.

## v18.4

**v18.4: fewer trips to the owner, and more done in each one.** From claude_code_dev's V18.4 brief and its addendum
(standing approvals start from what the owner already approved). The first factory's first working phase sent 159 run
requests to the owner in 25 sittings; 36% of the trips produced nothing, 27 requests waited over 8 hours, and most of
them repeated something he had already approved. Part A cuts the trips; Part B makes his time at the console count.
The first commit carries the review of SlyChung/code-factory#36's three follow-ups.

### What changed

- **From the review of #36, before any factory installs v18.3:**
  - **the scribe's commit is held to its paths:** `git commit` carries `--` and at least one path, never `-a`,
    `--all` or `--amend`; `git add` names paths, never `-A`, `--all`, `-u` or `.`;
  - **the mail clerk's page asks nothing its lane refuses:** a clerk that cannot finish reports what it filed and
    placed, and the vault puts them back;
  - **a letter is never rewritten or forwarded:** `LETTER_KEPT`, no agent (the vault included) writes over, edits or
    `sed -i`s a letter already in the mail folder; `LETTER_MOVES`, only the vault moves a letter into another mailbox,
    any other agent's move leaves its mailbox only for that mailbox's `handled/` (the millwright's `issues/waiting/`
    moves stay inside issues). The scanner is unchanged.
- **Standing approvals (K1, A1-A3).** `factory standing candidates` lists the shapes the owner approved himself that
  ran clean, as his own user, without sudo, at least `runs.suggest_min` times, each blank's values seen as a list, with
  how often each ran clean, failed and was denied; it approves nothing. `factory standing approve C-n` writes the
  template into `<queue>/standing/`, where no agent writes, with each blank's kind (choice, name, or path inside the
  roots it names), the agents it serves and its daily cap. A request by template (`template:`, `value.<blank>:`, no
  block) is built by the kit, each value checked and quoted; a path is resolved, links followed, kept inside its
  roots and judged by the read hook's own decision for that requester, and never a transcript, a never-served name,
  an owner file, another agent's handoff note or mailbox. It runs at the watcher's pass, `after:` honoured; the letter
  says it ran by standing approval; the first non-zero exit suspends it. Health shows a suspended one, and one past
  `runs.standing_watch` runs a day; the console, `factory runs --list` and the Board list each. When the owner runs
  an ordinary request that fits a template but for one value, the console offers to add it.
- **A rerun window (K2):** `factory run <id> --again`, or yes to the console's question after a clean run: until
  `runs.rerun_minutes`, `runs.rerun_max` runs or a non-zero exit, the same block from the same sender in the same
  folder as the same user runs unasked at the next pass. Never with sudo, never as another user.
- **A preflight at filing (K3):** it refuses only what cannot run (the review of #37). A command is judged while nothing
  earlier in the block could have provided it, and a name the block tests for (`command -v`, `which`, `type`, `hash`)
  never is. A bare name must be on the runner's PATH; a path, absolute or relative to the command's own folder (after
  any `cd`), must exist and be runnable. A reinstall's `check:` is read the same way, and a refusal carries its fix.
  A user-service command gets the user's runtime folder and bus address; `mail/README.md` says what the run
  environment holds.
- **From the review of #37:** a request that runs unasked, by standing approval or by a rerun window, never carries a
  `check:` or `kind: reinstall`; a request by template takes only `task`, `wo`, `from`, `purpose`, `batch`,
  `template`, `after`, `refiles`, `notify`, `output` and its `value.<blank>:` lines, and any other field is refused by
  name; a path value that begins with `-` is refused, never read as an option.
- **The first of a kind runs alone (K4):** "N alike from <sender>: run one first" in the console.
- **Operations planned when a goal opens (K5):** the readiness review carries `## Operations` and `## Survey`, and
  `factory check vault --ready` refuses a review without them while its goal is not yet working.
- **"I'm here" and the poke (K6-K8):** `factory here [minutes]` tells every agent with work in flight, once per window,
  to file now what it will need the owner for; `factory poke` gives one agent (`factory poke <agent>`) the kit's line to read its
  mailbox. The dashboard has both, on every page and on each lane, and they are its only actions on the factory:
  a signed-in device, its own origin, a POST, a capped body, fixed choices, each logged; no route runs, denies or
  approves a request or a template.
- **The queue leads with what unblocks most (K9),** a request showing the tasks and requests it holds up.
- **A notice when the queue needs the owner (K10):** `runs.notice_cmd`, run once per crossing with counts only; the
  Board's badge says the same.
- **The numbers (K11, A4):** per week and per goal, requests filed, clean, failed, denied and refused at filing, the
  hours waited, the owner's sittings and requests per sitting, runs by standing approval and by rerun window; per
  template its runs, suspensions and refusals by boundary. Counts and times only.

### What agents will notice

- **A trade:** a request that cannot run as written is refused as it is filed, with the fix; it may file a request by
  template, naming its values; its charter says several requests of one shape go first alone, the rest `after:` it;
  its implementation subagent says a live change is a script tested with a dry run, and that a standing request is
  never used to read what its hooks refuse. A letter in its mailbox cannot be edited, and moves only to its
  `handled/`. The owner's "I'm here" line or poke may arrive in its session.
- **The inspector:** the same preflight and the same letter rules; it may file by template if a template serves it.
- **The millwright:** the same letter rules; its `issues/waiting/` moves are unchanged.
- **The vault:** its gap hunt asks for `## Operations` and `## Survey`, and a goal does not open without them; it
  edits no letter (`LETTER_KEPT`) but still re-delivers one to another mailbox; its scribe's commit names its paths;
  its mail clerk reports what it could not finish.
- **The orchestrator:** the same letter rules; it may be told the owner is here, as any agent with work in flight.

### What no hook enforces

- **That a block declared read-only writes nothing:** the owner reads the block when he approves it.
- **That a standing request is never used to read what an agent's hooks refuse it** beyond what the kit can judge:
  the paths it can see are judged; the rule is on the trade's implementation page (a page's, not the fence's).
- **Several requests of one shape filed first alone,** and **a live change as a script tested with a dry run:** the
  trade's charter and its implementation page.
- **What the preflight reads:** the commands the scanner can name; a command built at run time (`"$TOOL" run`) is
  filed for the owner to read, as before.
- **What a path blank's folder holds:** a folder given is judged as itself; what the command reads beneath it, a link
  included, is not. `factory standing approve` says so for each path blank.

### Defaults one edit can undo

| Setting | Default | What it does |
| --- | --- | --- |
| `runs.standing = true` | true | standing approvals run; false, a request by template waits for the owner |
| `runs.standing_per_day = 10` | 10 | a template approved without a cap runs this many times a day at most |
| `runs.standing_watch = 30` | 30 | Health's line past this many runs of one template in a day |
| `runs.suggest_min = 3` | 3 | a shape is offered as a candidate after this many clean runs |
| `runs.rerun_minutes = 60` | 60 | a rerun window's length |
| `runs.rerun_max = 10` | 10 | a rerun window's runs |
| `runs.here_minutes = 60` | 60 | `factory here` with no minutes |
| `runs.here_lengths = [30, 60, 120]` | [30, 60, 120] | the dashboard's three lengths |
| `runs.notice_cmd` | unset | the owner's notice command; unset, nothing runs and the Board's badge shows the same |
| `runs.notice_waiting = 5` | 5 | the notice at this many requests waiting |
| `runs.notice_hours = 4` | 4 | the notice for a request waiting longer than this |

### Upgrading

1. `factory apply kit v18.4`: the trade's and the vault's pages arrive with the kit and their imports; the window
   installs the implementation subagent, the gap-hunt skill and the mail clerk (`upgrades/v18.4.toml`); `factory verify`.
2. Then restart the monitor (`tmux kill-session -t <slug>-monitor`, then `monitor/tools/factory-monitor.sh`;
   corrected at v19), for the dashboard's two buttons and the numbers.
3. Then list the candidates and approve the first templates: `factory standing candidates`, then `factory standing
   approve C-n` for each you want, naming a path blank's roots. Nothing is approved on install, and no window is open.

## v18.3

**v18.3: the vault decides, and disposable workers do the reading, writing and filing.** From claude_code_dev's V18.3
brief. The vault's cost is its context, re-read on every call on the most expensive model, and every page it writes
and letter it files stays in it. A subagent keeps its tool calls out of its parent's context: only its result comes
back. v17.6 used that for reading; this release uses it for writing and filing. The vault stays one standing session
on its model. Every fact about subagents here was checked against Claude Code's documentation, not memory.

### What changed

- **Two workers ship with the vault's type** (`agents/vault/scribe.md`, `agents/vault/mail-clerk.md`). Each starts
  without the vault's rules page (`omitClaudeMd`), has a fixed model, a turn limit, only the tools its job needs, and
  ends when it reports:
  - **the scribe** (sonnet) writes or edits the pages and board notes its brief names, from the words the brief
    gives; runs `factory check vault` on them; commits those paths when the check passes; ends with the paths it
    changed, the check's own line and the commit;
  - **the mail clerk** (haiku) digests the vault's inbox (one line per letter: sender, what it asks for, the task,
    a gist of two lines at most, no personal-data value), files the letters named, places a letter whose whole text
    the brief gives, and pokes its reader; it says whether the poke went.
  The vault's settings allow both and still deny a fork, a named model and every built-in type; `subagent_models`
  reaches each.
- **The fence gives each worker its own lane** (rule `WORKER_LANE`). Under the vault, the hook input's `agent_type`
  decides: the scribe writes the vault's pages (never the mail folder, never a task note's kit-owned parts) and its
  shell only commits the vault's repository; the mail clerk places a new letter signed as the vault (never the
  owner's mailbox, never a page, never an edit of a letter) and its shell only files a letter to the vault's
  `handled/`; the readers write nothing, as before; **any other subagent of the vault writes nothing** (it was held
  as the vault until now). A trade's subagents keep their crew's lanes. The scanner is unchanged.
- **The vault's charter keeps the words and hands over the rest:** every requirement sentence, decision, ruling and
  letter's text is the vault's, word for word, written into the brief; layout, moving text, links, marking built,
  front matter, filing and long reads go to a worker; a worker's "done" is a claim until its check line is in the
  result. How to brief each worker, with a worked example each and what to do with a dirty tree:
  `method/vault-workers.md` (not read at start). The scribe's commit is the one exception to "The trade commits,
  never a subagent".
- **The vault's work on Efficiency,** beside tokens per task done, per day: its own calls by kind, its context
  (median and largest), weighted tokens by the vault and each worker type, and workers sent, with the scribes that
  ended without a check line. From what the plugin already sends; nothing new leaves it.
- **From the third review of SlyChung/code-factory#35, before any install of v18.2's floor:** nothing is created in a
  `handled/` folder but by the move of a letter already in the mail folder (rule `HANDLED_MOVES`), so a forged letter
  cannot be laid there and moved on; a task handed to a running orchestrator says "The kit hands you …"; OPEN.md's
  v18.2 entry is Q27.

### What the vault will notice

At its next restart: two more workers it can send, and its "Subagents" rules (`method/vault-workers.md` when it sends
one). A subagent of its own it names nowhere is refused every write. Nothing it is doing now breaks: it keeps every
lane it has.

### What no hook enforces

- **One scribe at a time:** the fence cannot see two scribes at once; the vault's charter carries the rule.
- **The vault's words placed unchanged:** the fence sees a page written, not whose words are in it. The scribe's
  definition and the vault's charter carry the rule, and the vault reads the result's check line.
- **A mail clerk's poke** goes by `SendMessage`; the documentation does not say a subagent can reach another session,
  so the clerk says whether the poke went, and the vault sends it if not.

### Defaults one edit can undo

| Setting | Default | What it does |
| --- | --- | --- |
| `subagent_models`, `scribe` | `sonnet` | the scribe's model (the definition's `model:` line) |
| `subagent_models`, `mail-clerk` | `haiku` | the mail clerk's model |
| the scribe's `maxTurns: 40` | 40 | its turn limit, in `agents/vault/scribe.md`; at the limit it returns what it has |
| the mail clerk's `maxTurns: 30` | 30 | its turn limit, in `agents/vault/mail-clerk.md` |

### Upgrading

1. `factory apply kit v18.3`: the vault's charter arrives with the kit; the window installs the two definitions and
   the settings' two allow lines (`upgrades/v18.3.toml`); `factory verify`.
2. Then restart the vault: the workers arrive at its next start.

## v18.2

**v18.2: the kit holds the stages and the board's task states, and the orchestrator runs per task.** From
claude_code_dev's V18.2 brief. On the first factory the orchestrator was the largest spender, much of it on mail:
staging each order through the inspector, and reporting each task's state to the vault, which then edited one field.
Those steps are typed, so the kit takes them: a pass in `factory watch` reads the typed lines, moves each order's
stage, sends the letters, and writes and commits the task note. The orchestrator grounds and dispatches, started per
task.

### What changed

- **Work-order numbers are the kit's** (`factory order new <task> <trade>`, the orchestrator's alone). The record is
  `<tools_dir>/floor/` (`orders.json`, the log `floor.jsonl`, `findings.json`); the owner moves an order by hand with
  `factory floor move`.
- **The floor pass moves the stages:** a work order filed, tests out; a trade's `done` with its `Order`, `Stage` and
  `Commit` lines, the inspector's `an inspection` with the trade's "passes when" lines; `tests accepted`, the code
  stage to the trade; `tests rejected`, back to the trade, and a second rejection to the orchestrator. It fails closed:
  a verdict that names another task or commit, or an order not with the inspector, releases nothing and is a finding.
  What it cannot read stays in the orchestrator's inbox. Nothing about letters before the kit took over.
- **The kit sets a task's state, orders, holds and log** and commits the note alone in the vault's repository: claimed
  when its first work order is filed (or when the orchestrator is handed it), held while a question or run request
  waits (the Board's own reading of holds, one function for both), proposed done when every order is code done (the
  inspector gets `an inspection` for the task), done or reopened on the inspector's verdict. Planned to open where the
  notes say it (its goal working, every wait a done task); the rest stays the vault's (OPEN.md Q27). A note with
  uncommitted changes waits; after `floor.stall_hours` Health says so. The fence (rule `TASK_NOTE`) refuses the vault
  a change to those four parts of an existing task note; a `component: vault` chore stays the vault's own.
- **Stalls:** an order whose stage has not moved in `floor.stall_hours` gets one poke to whoever it waits on, once a
  window; from the second window it is on Health's stuck list. Health counts, per day, the letters the pass acted on,
  the letters it left for the orchestrator and the orders stalled. The Board shows each task's orders with their stage
  and whom each waits on.
- **A running factory's orders in flight** are placed by the install, read from the letters already filed; one it
  cannot read is the orchestrator's to place, once, with `factory order place`. The plan lists them.
- **The orchestrator runs on demand:** the floor pass starts it fresh for the next open task, which the kit marks
  claimed and names in its first prompt, or for a letter the pass left; one at a time; never while the usage gate is
  shut; stopped once idle for `floor.orchestrator_idle_minutes` with its inbox empty and nothing it started
  unfinished. Started and nothing dispatched or filed in `floor.grounding_hours`: a finding on Health and the watcher's
  alarm path. A bare `factory up` leaves it; `factory status` and the monitor show it "on demand".
- **The letters that stop:** every report of a task's state to the vault (`mail/templates/report.md` is gone). **The
  one that starts:** on done, the vault gets one `a vault update` (`mail/templates/mark-built.md`) to mark the
  sections built.
- **From the review of SlyChung/code-factory#35:**
  - **Who wrote it counts.** The pass acts on a verdict only when its file name's sender and its `From` line are both
    the inspector, and on a done report only when both are the order's trade; anything else is left, with a finding.
    The fence's new rule `LETTER_SENDER` refuses a new letter whose name gives a sender that is not the writer
    (its stem or an alias), by Write and by Bash; a move that keeps the name is not a new letter, but only when its
    source is a letter already in the mail folder (a mailbox or its `handled/`).
  - **The working goal only.** The kit hands the orchestrator open tasks of the working goal, by rank. A claimed task
    of the working goal with no work order (claimed before the install, a grounding that stopped, a hold lifted) is
    resumed first, each in turn, by a line that says so; the install's plan lists them. Tasks of other goals, open or
    claimed or held with no work order, are left, and Health says how many.
  - **The next task while it is up.** A grounding is under way only for the orchestrator's task while it is claimed,
    in the working goal, with no work order filed; a held task blocks nothing. An idle orchestrator with none under way
    is handed the next task by the fixed line, whatever waits in its inbox, and the grounding wait runs from the hand.
    An open task of the working goal unstarted for `floor.stall_hours` is on Health.
  - **An order's way out.** `factory order place` also returns an order the kit stopped (rejected twice) at a stage;
    `factory order withdraw` withdraws an order of the orchestrator's, issued or stopped. A withdrawn order waits on no
    one and does not count toward "every order code done". A number issued and not dispatched in `floor.stall_hours`
    is on Health, and the orchestrator is told once. The second rejection, left on purpose, raises no finding, before
    or after the order is placed back.
  - **A note the kit cannot commit** is put back as it was, and the change stays queued until it is committed.
  - **Order numbers** are compared without case; a note keeps its own spelling.
  - **A finding stays until its cause is gone** (the letter filed, the order out of `issued`, the change written),
    not a day; raised again, it is the same line. The served sample shows the floor's lines and each order's stage.

### What agents will notice

- **The orchestrator:** started per task, fresh, with no handoff note; it grounds, takes each number from the kit and
  dispatches. No staging, no holds, no proposing done, no reports. What needs judgment comes to its inbox (a question,
  a second rejection, a letter the kit could not read, an order the install could not place). It can withdraw an
  order of its own with `factory order withdraw`, and return one the kit stopped with `factory order place`.
- **The vault:** no reports to act on, and no state to set but `planned` to `open` where the kit cannot read it, and
  its chores'. It marks sections built on the kit's letter.
- **The inspector:** the kit asks it for each inspection; every verdict goes to the orchestrator's mailbox.
- **A trade:** its `done` letter carries `Order`, `Stage` and `Commit` exactly as the template keeps them; the kit
  releases its code stage.
- **The millwright:** nothing new; it installs the four charters (`upgrades/v18.2.toml`).

### What no hook enforces

- **The typed lines are the trade's to write correctly,** and the verdict line the inspector's. The fence cannot read
  intent: a line the pass cannot read is a finding on Health, never a guess. The charters carry the rule.
- **That the orchestrator asks the kit for every number:** the fence refuses `factory order` to every other agent, and
  the pass ignores a work order under a number it never issued.
- **`LETTER_SENDER` reads a letter's name, not its lines:** a letter whose `From` line names someone else passes the
  fence; the pass then checks name and line together and leaves it.

### Defaults one edit can undo

| Setting | Default | What it does |
| --- | --- | --- |
| `floor.enabled = true` | on | the pass; off, nothing moves a stage or a state, and the orchestrator works as before |
| `floor.stall_hours = 24` | 24 | one window of a stalled order, a dirty task note, a number issued and not dispatched, and an open task unstarted |
| `floor.orchestrator_idle_minutes = 10` | 10 | an on-demand orchestrator's idle time before it is stopped |
| `floor.grounding_hours = 2` | 2 | how long a started orchestrator may do nothing before Health and the alarm say so |
| `standing = true` | off | on `agents.<stem>` for the orchestrator: a standing session again |

### Upgrading

1. `factory apply kit v18.2`: the plan lists the work orders in flight, placed at their stages, and any the
   orchestrator must place (`factory order place`, once), and the working goal's tasks claimed with no work order,
   which the orchestrator is started for or handed first. The install places them before the release line; nothing is sent about them.
2. The window's four charter changes; `factory verify`.
3. `factory down`, then `factory up`: the orchestrator is not started; the floor pass starts it for the next task.

## v18.1

**v18.1: an install the millwright can finish, and the owner never fixes by hand.** From claude_code_dev's V18.1 brief.
The first factory installed v18 from v17 on 2026-11-22: `factory verify` failed six checks, the window closed, and the
owner fixed six lines by hand. v18's rehearsal passed because its toy had nothing the real factory had. This release
fixes the three causes, and its rehearsal now has what the first factory had.

### The three causes

- **The fence refused the millwright's own job (four checks).** Four trades' repositories track a `CLAUDE.md` whose
  import line was relative since the factory was made; the window listed them, and the fence refused each edit with
  `RULES_UPKEEP`. Now a file an open window lists is the window's whole: the millwright changes it with the Write or
  Edit tool, import line included, and commits it alone as before. A shell write stays refused. No other agent changes
  a crew `CLAUDE.md` at or above its import line (a trade could change its own; nothing needed it). And an import is
  read as the file it names (relative to the file that holds it, absolute, through `~` or a link, as Claude Code
  resolves one), one reading for the plan, `factory verify` and the fence: the relative lines were never wrong. The
  fence counts every import the documentation would read, one inside a sentence too ("see @path"), never an address
  or a code span: below the import line nobody adds or removes one.
- **Settings the millwright edited by hand got stuck (two checks).** `factory apply kit` now writes every agent's
  settings itself, as `factory apply settings` does, from the target release's templates (the handed-over installer's
  own, never the old checkout's); the plan shows the diffs first, and the window never lists a settings file the kit
  can write. Nothing is written to a settings file or its record until the checkout and the root parts have
  succeeded: an install that stops earlier leaves every one as it was. An edit toward what `factory.toml` gives is no
  longer a hand edit; a list is one value, so a permission list holding only part of a release's new lines still reads
  as a hand edit (fails closed). A real hand edit is kept, the checks it will fail are named, and `--yes` is not an
  answer to that. A check that would still fail on a file the kit itself writes is the kit's defect: the install
  stops and says to report it to the kit, and never asks the owner to go on.
- **A failed verify closed the window,** so the millwright could not correct what it had found. Now a failed verify
  leaves the window open until it expires; each FAIL line says whose fix it is; `issues`, the millwright's own
  mailbox, gets one letter per set of failing lines (a reply the owner reads) and the millwright is poked; and
  `factory window check` reads the window back for it, changing nothing.

### What agents will notice

- **The millwright:** it runs `factory window check` before it reports, and its report is those lines; it never calls
  a change "in place" on its own reading. Settings are the kit's. A failed verify leaves its window open, with a letter
  in `issues` naming the lines. Its charter changes by one bullet (`upgrades/v18.1.toml`).
- **A trade:** it no longer changes its own repository's import line; the rest of its `CLAUDE.md` is as before.
- **Everyone else:** nothing.

### What no hook enforces

- **That the millwright reports what the read-back printed.** The fence refuses `factory window check` to every other
  agent; it cannot see a report's words. The charter carries the rule.
- **A shell write of a listed crew `CLAUDE.md`** is refused, not read: the fence cannot read its new text.

### Defaults one edit can undo: none

No new setting. One decision for the owner: a failed verify keeps the millwright's write access to the listed files
until the window's own time runs out (`ops.update_window_hours`), where it used to end at once.

### Upgrading

Nothing new for the owner: `factory apply kit v18.1` as always. The changes take effect at the next install, which is
the first one to use them: this install's own plan and verify are v18.1's.

**v18's upgrading list, corrected:** step 3, `factory apply settings` after `factory apply kit` is no longer the
owner's: the install writes the settings itself. A factory installing v18 after this release goes fetch, `factory apply
kit`, `factory verify`, `factory down` and `factory up`, the monitor, the two sweeps.

## v18

**v18: the release the first factory installs, carrying v17.1 to v17.11.** From claude_code_dev's V18 brief. Each brief
is a point release, and the release a factory installs is the next whole version, carrying the point releases since its
last install. v18 adds no feature: a test of the exact catch-up the first factory will run, a check of what the eleven
releases left unjoined, and one upgrading list. **No `upgrades/v18.toml`:** the walk's own manifests (all but v17.2's
and v17.11's) hold every change, and K1 found none missing. The catch-up found three bugs in the walk itself, fixed here.

### What v18 carries

- **v17.1:** design gaps counted and hunted, inboxes kept filed, a reply from the dashboard.
- **v17.2:** Efficiency by activity and by release, and a Design screen.
- **v17.3:** a watcher that does not flood, with a roll call and an alarm.
- **v17.4:** the kit writes the millwright's page and its own block on every agent's.
- **v17.5:** the orchestrator writes no other agent's settings, page or rules; the mail graph.
- **v17.6:** named subagents on cheaper models, the first two skills, steps that wait on the owner.
- **v17.7:** a spec table reaches a repository as a generated file; the meter's cap.
- **v17.8:** fresh starts for the long-lived agents, smaller windows, notices that wait, a meter that says what it
  misses.
- **v17.9:** compactions and idle wake-ups counted; a run request replaces a waiting one.
- **v17.10:** run requests that say what they run after, and sequences run in one go.
- **v17.11:** the dashboard's long lists folded, outliers clipped, run requests in one line.

### What v18 adds

- **K1 · The catch-up as a test** (`bin/tests/test_fleetkit_catchup_v18.py`, `bin/tests/test_v18_first_passes.py`,
  `monitor/tests/test_v18_meter.py`): a toy factory shaped as the first one runs `factory apply kit v18`, the window's
  work, `factory verify`, and the watcher's first two passes on its mail. Three bugs, each shown failing first:
  - **A catch-up checked one release's change per file.** Over v17.6 to v17.9 every agent's `settings.json` kept only
    v17.9's PostCompact hook: the 200,000 windows, the PreCompact hooks, the vault's deny list and subagent default and
    the scouts' permission were never read back. Now a change that holds a whole file (an import line, a file the kit
    ships) gives way to any later change on it; one that adds to a file (a text, a setting's key, a hook) only to a
    later change of the same item.
  - **The vault would have read v17.10's letter before v17.2's:** an inbox is listed by name. Where the plain names
    would not sort in walk order, each letter's name carries its place: `factory-upgrade-01-v17-1` …
    `factory-upgrade-12-v18`.
  - **The plan said nothing of a waiting request whose `refiles:` replaces another;** it now says "run queue: <new>
    replaces <old> on the watcher's first runs pass".
  - And on the first factory's shape, **Lanes scrolled sideways on a phone** with a meter far behind pace: fixed.
- **K2 · Loose ends:** the watcher's passes said in the order they run (below); the commands in `factory`'s usage text
  and the README; `factory fresh` said to restart any long-lived agent, not only a trade; Health's signals most urgent
  first: a part failing, the watcher, the meter, stuck letters, issues, mailboxes, calls without tokens, verdict lines,
  then the compactions, the vault's notes and the idle-compaction settings.
- **#32's follow-ups:** the outlier rule acts on a short series (from four values, the largest judged against the rest
  without it), and a clipped sparkline point carries its number. **Two far days:** in a window of 21 days or more both
  are clipped, each marked; in a shorter one they set the scale. "Show the request" ends the request's line on the
  Board. The sample's sequence is held as the collector holds it.

**One loop, one order.** Every 60 seconds the fresh pass; every 2 minutes after it, the runs pass, the mail pass, the
open pass and the morning pass. The notice batch, the stuck report and the roll call close the mail pass, so a fresh
start is decided before the notice batch, and a restart counts as an agent's notice batch. **Idle compaction (v17.9)**
is Claude Code's own setting, apart from the loop: while `fresh.enabled` is on, the fresh pass restarts a long-lived
agent first, so idle compaction is what happens to one it skipped (mail waiting, a request running, no note, or not in
`fresh.agents`); the millwright, never in it, compacts by its setting alone.

### Defaults one edit can undo

| Release | Default |
| --- | --- |
| **v17.1** | `found:` and `kind:` required in a working goal's folder; a goal's design score freezes at `accomplished`; `--ready` needs `## Gap hunt` only while planned; `drain.notice_days` 1; the sweep's `--days` 7; `monitor.reply_max_chars` 8,000, a reply ticking "Mark handled" |
| **v17.2** | Efficiency opens as lines, the top five agents; two "By release" columns hidden; "keeps getting through" after two phases |
| **v17.3** | the watcher's first-run cutoff; a read letter is not poked; the notice openings; the stem cap of 20 a day; `watch.reports_per_day` 6, `answer_minutes` 10, `silent_minutes` 30, `alarm_share` one half (at least two agents), `alarm_cmd` unset, `log_days` 14 |
| **v17.4** | `watch.morning` 08:00; the waiting ages 7 and 14 days; ten rules edits listed; the block's markers HTML comments, the pages left uncommitted |
| **v17.5** | `monitor.mail_old_hours` 24; the graph on a desktop, the list under 720 px (the orchestrator's removed right is no default) |
| **v17.6** | `reader` and `scout` on Haiku, `second-reader` on Sonnet; the vault's `CLAUDE_CODE_SUBAGENT_MODEL` sonnet, not forced; a skill under 1,200 words |
| **v17.7** | the `generates::` mark and the record's path; JSON only; the vault denies `Agent(model:*)` |
| **v17.8** | `fresh.agents` left out: every trade, the vault, the orchestrator and the inspector; a trade's 5 minutes, 80,000, 150 words, the others' 15 minutes, 120,000, 300 words for the vault and 150; the orchestrator's and the inspector's `context` 200,000; `watch.notice_minutes` 60; the "not counted" hour and its 10-minute grace |
| **v17.9** | 50 minutes make a compaction "idle"; `did`'s list of tools, sends and commits |
| **v17.10** | the record of withdrawals told, `<tools_dir>/watch/held-told.jsonl`; a sequence named by its first member |
| **v17.11** | the fold at 8 rows; the outlier rule's twice and 1.5 × the 95th percentile; the purpose cut at 60 characters; 24 hours for a failed request on the Board's panel; the readout strip and its 720 px |
| **v18** | the outlier rule from four values; a letter's place in its name only where the plain names would not sort; Health's signal order |

### What no hook enforces

- **v17.7:** who runs `factory table make` (the charter carries it); a package made by hand of anything but a generated
  file; git's own writes to an installed file (the inspector's `factory table check` is the proof).
- **v17.8:** a sender's poke of a notice (the protocol carries the rule; the watcher never pokes a notice alone); what a
  handoff note holds (a note a file contradicts loses to the file).
- **v17.9:** the compaction record measures, it enforces nothing; which file an agent writes by Bash (`did` sees the
  tools, sends and commits only).
- **v17.10:** that an order is written down (the fence checks an `after:` it is given, not one that was needed); a
  number the fence cannot look up is checked again by the console before anything runs.

### What each agent will notice

- **The vault:** its charter through its one import (the gap hunt, its two readers on Haiku and Sonnet, a changed
  marked table opens a task, its handoff note); the `gap-hunt` skill; twelve upgrade letters, one per release, and one
  asking it to commit the pages the kit re-rendered; it overlays every agent's page but its own and the millwright's.
- **The orchestrator:** a window of 200,000 and a PreCompact hook; it writes no other agent's settings, page or rules;
  an order whose task names a marked table carries the file; a fresh start when idle, large and clear.
- **The inspector:** a window of 200,000; the Verdict line; a scout that may run a suite; `factory table check` at a
  task proposed done; `refiles:` and `after:` in its run requests.
- **A trade:** a scout and a test-maker with the `tests-stage` skill; a generated file installed with the command,
  never edited; `refiles:` and `after:` in its run requests; a fresh start after 5 idle minutes past 80,000; its
  notices batched.
- **The millwright:** its page is the kit's whole; it is woken for `issues` by the mailroom and the morning pass;
  `issues/waiting/`; a release's `closes` (none in this walk).

### The first day

What the owner will see that is not a fault:
- **The vault's upgrade letters:** twelve, numbered in walk order, and one about the pages. It works through them.
- **One notice batch per idle agent** at most, for notices filed after the watcher's first pass; none for the old ones.
- **Older days marked "undercounted" on Efficiency:** the hours before v17.8's meter, never backfilled.
- **A sweep's suggestions:** `factory mail sweep` lists old notices and finished letters to file, and `--old-names`
  what waits under an old name. Both are dry runs until `--apply`.
- **The morning pass** wakes the millwright with the count in `issues`.
- **"Letters in the wrong format" falls** at the next nightly recompute (run requests and the frozen folder no longer
  counted, v17.11).

### Upgrading from v17

Each step is the one K1 runs.

1. `git -C <kit> fetch --tags`. v17's installer hands over to v18's own by itself.
2. `factory apply kit v18`, and `y`. The plan lists the walk, v17.1 … v17.11, v18, each with its line, the window's
   changes, and any waiting request a `refiles:` will replace. The vault gets its twelve letters, the pages their
   block, the run queue its `withdrawn/`, and the millwright its window.
3. `factory apply settings`, and `y` for each diff: every agent's windows, hooks, permissions and subagent default.
   The millwright puts the subagent definitions and the two skills in place, and reports.
4. `factory verify`: it passes and writes the install's line (v18, from v17, the twelve releases).
5. `factory down`, then `factory up`: every agent on its new charter, and the watcher. Its first pass sets the cutoff:
   nothing older is poked about or reported, v17's stuck letters included.
6. Restart the monitor, and check: Health reads "kit v18", with no "not counted" line for a session whose usage
   arrives; the Board's run requests are one summary line; Lanes fits a phone.
7. `factory mail sweep` and `factory mail sweep --old-names`: dry runs; `--apply` what you agree with.
8. Optional: `watch.alarm_cmd`, a command the alarm runs; the phone, `monitor.public_host` (Health → Devices says how).

**About CI:** the history check stays red on `main` with its 30 pattern-5 hits; this release adds none.

## v17.11

**v17.11: the dashboard reads top to bottom again.** From claude_code_dev's V17.11 brief, after the owner's seven
comments of 11-21 on the dashboard, each a place where a long list or one bad day made a page unreadable. The monitor
only: no agent's file, no hook and no command an agent runs changes, so there is **no `upgrades/v17.11.toml`**. Its
first commits carry #31's follow-ups.

### What v17.11 is

- **First, #31's follow-ups.** A failed run asks as a denial does (a corrected request with `refiles:`, or a letter
  to the orchestrator that it is no longer needed), never "the hold has cleared"; a withdrawal with no replacement is
  told only once it has settled (`AUTO_SETTLE_SECONDS`) and recorded first, so a record that cannot be written sends
  nothing; the replacements index sees a `refiles:` line edited in place.
- **K1 · Health: a summary on top, the long list last.** The signals block shows the urgent lines in full (a part that
  keeps failing, the alarm, "not counted") and one line per other kind, with its count: "stuck: 41 letters, 2 agents,
  the oldest 19 d", each with a link to its full list. The full lists are the page's last section, after Devices: the
  stuck letters by agent, oldest first. Nothing is removed, only moved and folded.
- **K2 · An outlier does not set a chart's scale.** One rule, `static/scale-logic.js`: when a window's largest value
  is more than twice 1.5 × its 95th percentile, the axis tops out at that 1.5 × 95th percentile, rounded up to the
  chart's next step. A value above it is drawn at the top edge with a break mark and its real number; hover and the
  CSV keep the real figures. A **full scale** switch draws the chart as before, for as long as the page is open.
  Health's daily panel and sparklines, and Efficiency's daily chart in both modes, use it; a chart of shares does not.
- **K3 · A long list folds.** Any list shows 8 rows and "show all N"; an open list scrolls inside the same height, so
  no other panel moves. Rows that differ only by date are one row with a count, "from builders to orchestrator · YAML
  front matter · 11-20 × 14", opening to the dates. The lists follow the window chosen at the top.
- **K4 · Run requests are not letters in the wrong format.** Health's letters walk skips the run queue, and the
  frozen folder, which no agent reads (the owner's answer to OPEN.md Q26; a frozen letter still marks its day a
  freeze). Each wrong-format row names the header it found: YAML front matter, no header, or another block.
- **K5 · The dashboard says how to open it on a phone.** Health's Devices panel shows the README's steps with this
  factory's port and the `factory.toml` line to add while `monitor.public_host` is unset, and the phone's address
  beside the pairing code once it is set. `factory-monitor.sh` prints "On a phone: Health, Devices." after the login
  line while it is unset. No secret is printed anywhere new; the kit still never runs `tailscale`.
- **K6 · The usage chart's readout leaves the plot.** The "Highlighted hour" readout sits in a strip of its own above
  the plot, under it below 720 px (where it was hidden before); it never covers the usage line, the pace line or the
  projection, and hovering changes only its text.
- **K7 · The Board: run requests in one line each.** The panel is one summary line until opened, "Run requests
  waiting · 4 (2 root) · oldest 3 h"; opened, each request is one line, its purpose cut to 60 characters, the whole
  of it behind "Show the request". A batch or a sequence (v17.10) is one row that opens, in run order, a held request
  marked. Of the handled, the panel keeps the last 24 hours' failures, denials and refusals; the rest are a count,
  "38 more handled this week", linking to the full list, now always at the foot of the Board. A task's own box cuts
  its purpose the same way.
- **K8 · The sample shows all of it.** `serve_sample.py` lays over its samples a tenfold day, 40 stuck letters for one
  agent, 30 wrong-format rows, a batch of five with one held and a sequence, 40 handled with three failures,
  compactions of each mark and a day of wake-ups that did nothing (#30's follow-up 3), and answers `/api/devices`.
  Screenshots at 1440 and 390 px: `docs/build/screens/v17.11/`.
- **Bugs found on the way.** Efficiency's lines mode, its default, still let one day set the scale (K2 reaches it);
  History's phone layout squeezed the plot once the readout had its strip (fixed before the screenshots).

### Numbers that will change on their own

- **"Letters in the wrong format" falls at the next nightly recompute**, because run requests, which carry front
  matter by design, are no longer counted, and nor is the frozen folder. The days' letter counts fall by what the run
  queue and the frozen folder held: they are read from the files, so past days are corrected too.

### Defaults taken, each reversible

- The fold at **8 rows** (`FOLD_ROWS`); the outlier rule's numbers, **twice** and **1.5 × the 95th percentile**
  (`ScaleLogic.OUTLIER`); the purpose cut at **60 characters** (`CUT`); the **24 hours** a failed request stays on
  the Board's panel (`HANDLED_HOURS`); the readout strip's height and the 720 px phone width (`readoutLayout`).

### Upgrading from v17.10

1. `factory apply kit v17.11` in the update window; then restart the monitor. Nothing an agent does changes.

## v17.10

**v17.10: run requests that must run in order say so, and the owner runs the sequence in one go.** From
claude_code_dev's V17.10 brief and the owner's words of 11-21: do more with the batch system in `factory runs`, so
that steps that must run in sequence are set up that way for him to run a bunch. Until now a batch ran in file-name
order, an order lived only in letters, and a request could be run before the one it depended on. The trade's, the
inspector's and the millwright's charters change by one sentence; the template arrives with the kit:
**`upgrades/v17.10.toml`**, by type, with an empty `closes`.

### What v17.10 is

- **K1 · `after:` names what a request runs after.** A new optional field lists one or more requests by number
  (R-57) or by name, the sender's own or another agent's, in any batch. Each must exist; a request never names
  itself, and no chain of `after:` closes into a loop. As the request is written, each named one must also be
  waiting, running or run with exit 0. A request that fails is invalid, with the fix: refused at the fence, and
  auto-denied by the console as v16.3's are. A named request replaced with `refiles:` (v17.9) is **followed to its
  replacement**, so a corrected step keeps its place without its dependents being refiled. A request with no
  `after:` behaves exactly as before.
- **K2 · Nothing runs before what it is after.** A request is **held** while anything it is after has not run with
  exit 0. `factory run` and the console refuse it by name: "R-59 is held: it runs after R-57, which is waiting;
  nothing ran" (or "which is running", "which ran with exit 1", "which was denied", "which was withdrawn"). The
  console draws it as held, "after R-57", with Deny and Back and never Run. A predecessor that failed, was denied or
  was withdrawn with no replacement keeps its dependents held: they are **never auto-denied**; the requester decides
  (K4). When the replacement runs with exit 0, they are free.
- **K3 · A sequence is run in one go.** Requests joined by `after:` are a sequence, whatever their batch: one row on
  the console, "SEQUENCE R-57 → R-58 → R-59", with its members under it; its preview is every member's file
  verbatim, in the order they will run, and "Run all N" runs them in that order. A batch's "Run all N" runs in
  **dependency order**, keeping the queue's order where nothing says otherwise; a batch with no `after:` runs exactly
  as before. A sequence wholly inside one goal's batch stays in that batch. It stops at the first that fails, is
  refused or is not confirmed; root, another user and `sudo` are still confirmed one by one. The closing line says
  what ran, where it stopped and what is now held: "sequence R-57 → R-58 → R-59: ran 1 of 3; stopped at <R-58's
  name> (exit 1); now held: R-59". A sequence with an invalid or running member cannot be run whole. Off the console, **`factory run
  <id> --chain`** runs a request with everything it is after, in order, and **`factory run --batch <name>`** runs a
  batch, each request shown and confirmed as `factory run` shows and confirms one. The two flags, `--chain` and
  `--batch`, are new to `factory run`.
- **K4 · The agents that waited are told.** When a request fails or is denied, the sender of each waiting request
  held by it, directly or through a chain of `after:`, gets one letter naming its held requests, the request they wait
  for and the verdict, asking "a reply to the orchestrator: whether R-58 waits for R-57's replacement or is
  withdrawn". One letter per sender per failure, never one per pass; the failed request's own result letter names its
  sender's own held requests ("Held by this: R-58, R-59 (yours)") instead of a second letter, and nothing is sent for
  a dependent already withdrawn. None is a notice by `is_notice` (v17.9, K7).
- **Review of #31.** (1) **A replacement frees its dependents, whatever its predecessor's state.** A request's
  replacement is the same sender's request whose own `refiles:` names it (the newest, where several do), followed on:
  a failed, denied or refused request's replacement that runs with exit 0 frees what waits on it, and a request may be
  written `after:` a failed one that has a waiting replacement. The link is read from the `refiles:` field only, never
  from a withdrawn request's reason text, which an agent could write. The held letter says what frees it: "until a
  request that replaces R-57 with `refiles:` runs with exit 0"; R-57 cannot run again. (2) `after:` is read from the
  header only, never from the command block. (3) Dependents further down a chain are told (item K4 above). (4)
  `factory run --chain` and `--batch` exit non-zero when they stop before the end: 2 at a refusal or a "no", 1 at a
  failed run. (5) **A request withdrawn with no replacement:** the watcher's runs pass sends its held dependents'
  senders the held letter once (a record, `<tools_dir>/watch/held-told.jsonl`, keeps it from being sent again).
- **#30's follow-ups.** (1) **A compaction with only notices waiting is "between jobs".** The PostCompact hook counts
  the letters that ask and the notices apart (`inbox`, `notices`); a letter with no `Asking for:` line counts as
  asking. (2) **A verdict's letter names who reads the reply:** "a reply to the orchestrator: the hold has cleared"; a
  denial's "a reply by a corrected request with `refiles:`, or a letter to the orchestrator that it is no longer
  needed".
- **K5 · The agents' rule.** One sentence in each of the three charters and in the template: **steps that must run
  in order are separate requests, each naming the one before it in `after:`;** an order is never left to a letter,
  and two purposes are never one request. The inspector's charter cut description to keep it under its cap (1,496
  words), never a rule. **The fence's note** at filing (v17.9, K8) also says "if it must run after one, add `after:`
  naming it".
- **K6 · The dashboard shows what is held.** The Board's run-request panel marks a held request **HELD**, with what
  it is after and why ("held: R-57, which is waiting"), or "after R-57" once free; its head counts held requests
  **counted apart** from waiting ones ("RUN REQUESTS WAITING · 1 · HELD · 1"), and reads as before when none is held.
- **Bugs found on the way.** The Board's handled list showed the console's **Verdict:** label on every real handled
  request (only the invented sample used the bare line); it now shows the verdict. K5 was first committed with the
  inspector's charter at exactly 1,500 words and fixed in the next commit.

### What no hook enforces

- **That an order is written down.** The fence checks an `after:` it is given; it cannot tell that two requests
  needed one. The charters carry the rule, and the fence's note reminds the sender.
- **The fence checks what it can see.** Without the owner's numbers record, a number the fence cannot look up is
  left to the console, which checks it again before anything runs.

### Defaults taken, each reversible

One, from the review of #31: the record of the withdrawals told, `<tools_dir>/watch/held-told.jsonl`. A sequence's row is named by its first member (`seq:<first id>`), and the letters to dependents go at the
end of the failed request's result, as K4 asks.

### What changed for the owner

**A batch's "Run all N" now follows `after:`** where requests carry it, so it may run in an order other than the
file names'; and **a held request cannot be run by itself**: `factory run` and the console refuse it by name until
what it is after has run with exit 0.

### Upgrading from v17.9

1. `factory apply kit v17.10` in the update window; then `factory verify`.
2. The agents restart. **A running factory:** no waiting request carries `after:`, so every request and batch
   behaves as before until an agent files one that does.

## v17.9

**v17.9: the dashboard counts compactions and idle wake-ups, and a run request can replace a waiting one.** From
claude_code_dev's V17.9 brief and the owner's words of 11-20. Part A only measures what v17.8 changed: how often an
agent is compacted, and when; how many wake-ups end with nothing done, and what they cost; and tokens per task done,
day by day. Part B: a request replaces a waiting one instead of adding to it, the withdrawn folder exists, and a
verdict's letter asks for its next step. Every type's settings gain one hook; the trade's, the inspector's and the
millwright's charters change: **`upgrades/v17.9.toml`**, by type, with an empty `closes` (`OPEN.md`, Q25).

### What v17.9 is

- **K1 · Every compaction is counted.** A **PostCompact** hook in every type's settings (`hooks/compact_record/record.py`)
  appends one line per compaction to `<tools_dir>/watch/compactions.jsonl`, beside the fresh pass's record: the time,
  the agent, its type, the trigger (`manual` or `auto`; idle compaction fires as `auto`) and two counts taken then,
  its letters waiting and its requests running. Never a path, an id, the summary or any text; nothing on stdout. **It is
  not enforcement:** it exits 0 whatever happens to it (no config, a record it cannot write, a payload it cannot
  read), and does not fail closed. The collector marks each one **idle, between jobs or mid-job**: idle after 50
  minutes or more idle (the history's states), between jobs when both counts were 0, else mid-job, with the context
  before and after from the plugin's readings, which the history now keeps. Health lists compactions per agent per
  day, the fresh starts beside them (a fresh start is not a compaction), and names each mid-job one in amber.
  Efficiency shows each agent's compactions and fresh starts beside its row.
- **K2 · Idle compaction is a setting the kit knows.** **`[idle_compaction.<type>]`** or an agent's own
  `[agents.<stem>.idle_compaction]`: `enabled` renders Claude Code's `idleCompaction`, `min_tokens` its
  `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS` (in the settings' env). Left out, nothing is rendered and Claude Code's own
  default applies, as before. A `min_tokens` under the CLI's documented minimum, **100,000**, is refused with its line
  (the CLI would raise it in silence). Health shows each agent's values as its settings render them.
  `docs/build/factory.toml.md` says how it sits with the fresh pass. **No default changes.**
- **K3 · Wake-ups that did nothing.** A **wake-up** is a main session's turn from idle to idle. The plugin adds the
  smallest count that tells one that did nothing: **`did`** (`true` or absent) on a tool event, for a write outside
  `handled/`, a letter or message sent, or a commit, merge or push; the path and the command are compared and
  dropped. A wake-up **did nothing** when none of its calls, its subagents' included, did. Efficiency shows, per agent
  and for the fleet, the wake-ups, how many did nothing and what those cost (weighted tokens, and their share); an
  undercounted row (v17.8) shows the counts and no cost. The "By release" table gains "Did nothing", the CSV
  `did_nothing_share`, and the daily export a third file, **`wakeups-<day>.csv`**. A file written by Bash other than a
  commit (a redirect, a copy) is not seen.
- **K4 · Tokens per task done, by day.** Under the "By release" table, a daily line of weighted tokens per task done,
  with a mark at each release's install. A day with no task done has no point; an undercounted day is drawn hollow.
- **K5 · A request that names a waiting one replaces it.** **`refiles:`** takes a request's number or its name, the
  sender's own; another sender's, a missing one or the request itself makes the new one invalid, with the fix (the
  fence as it is written, the console's auto-deny otherwise). Once the new one is valid and settled, its predecessor,
  if still waiting, moves to `<runs>/withdrawn/` with `withdrawn: superseded by R-58`: **no denial, no letter, no
  poke,** logged as auto-deny's are, in `factory runs`, the console and the watcher's runs pass. A running, run,
  denied or withdrawn predecessor is left alone. The console shows the new one, "replaces R-57 (withdrawn)", and
  `factory run R-57` and `factory deny R-57` say "R-57 is withdrawn (superseded by R-58); nothing ran". The
  charters and the template say it in one sentence; the `mv` withdrawal stays for a request no longer needed at all.
- **K6 · The withdrawn folder exists.** `factory apply kit`, the console and the watcher make `<runs>/withdrawn/`
  when it is missing; `factory kit verify` reports it missing. **Cause:** `factory init` made it since v16.8, but a
  factory made before v16.8 and upgraded never had it.
- **K7 · A verdict's letter asks for what it needs,** in the protocol's stem **`a reply`**: a run with a task, "tell
  the orchestrator the hold has cleared"; a denial or a refused check, "a corrected request with refiles: naming this
  one, or a letter saying it is no longer needed"; the millwright's run, "a reply to the letter the job came from".
  None is a notice, so the watcher's mail pass delivers an owed poke and the hourly batch never holds one.
  Auto-deny's letters ask the same way.
- **K8 · The fence's note:** a request for a task its sender already has waiting requests for is allowed, and the
  fence names them (`additionalContext`, the CLI's way to tell the agent) with "if this replaces one, add `refiles:`".
- **Bugs found on the way.** A denial's letter told its reader the hold had cleared; it now asks for the corrected
  request. `settings_hook` checks learn `PostCompact`.

### What no hook enforces

- **The compaction record is not enforcement.** The hook measures and exits 0 always; a session without it is
  visible on Health (no compactions) and to `factory verify`.
- **Which file an agent writes by Bash.** `did` sees the Write and Edit tools, sends and commits; a redirect or a
  copy is not counted as something done.

### Defaults taken, each reversible

- The **50 minutes** that make a compaction "idle" (`compactions.IDLE_SECONDS`).
- The compaction record's path, `<tools_dir>/watch/compactions.jsonl`, and its sizes looked for 2 hours before and 6
  after (`HistoryStore.CONTEXT_BEFORE`, `CONTEXT_AFTER`).
- `did`'s list: Write, Edit, MultiEdit, NotebookEdit outside `handled/`; SendMessage and a mailroom `send_letter`;
  `git commit`, `merge`, `push`.
- K2 changes no default. Part B adds none: its settle time is auto-deny's 10 seconds.

### What changed for the owner

**A request he was about to run can be withdrawn under him** when its sender files a replacement; the console and
`factory run` then refuse it by name ("R-57 is withdrawn (superseded by R-58); nothing ran").

### Upgrading from v17.8

1. `factory apply kit v17.9` in the update window: it makes the withdrawn folder; then `factory verify`.
2. `factory apply settings`: every type's PostCompact hook.
3. The agents restart, and the monitor's plugin reloads. **A running factory:** compaction and wake-up counts start
   at install; nothing is backfilled. On the first pass, a waiting request that already carries `refiles:` naming
   its sender's own waiting request replaces it: that is the intended effect.

## v17.8

**v17.8: the long-lived agents carry less context, and the meter counts them.** From claude_code_dev's V17.8 brief
and the owner's decisions of 11-20: the vault stays on Opus, and quality comes before saving on it, so its window stays
at 400,000 and it starts fresh between jobs from a note it writes itself. The orchestrator and the inspector compact at
200,000 and start fresh too. Each type says what a compaction keeps. A letter that asks nothing no longer wakes its
reader. The meter, blind to the three longest-lived sessions since their running totals passed 10^8, now counts them
and says when it cannot. Every charter but the millwright's changes by one line, pointing to the new page
**`method/handoff.md`**: **`upgrades/v17.8.toml`**, by type, with an empty `closes`.

### What v17.8 is

- **First, the review of #28's follow-up.** `install` refuses any destination outside a repository, so a file an order
  carried always lives in one: `method/generated-files.md` says so, and the inspector fails a carried file whose
  `factory table check` answer is "installed: not asked". A kept copy outside a repository still reads "not asked".
- **K1 · The meter counts every session, and says when it cannot.** (1) The cap, **carried in v17.7** for its
  install: a session's running totals are bounded at 10^12, as the collector bounds them. (2) **A line the plugin
  cannot send is counted:** the count, cumulative per session, rides the next line it sends as **`dropped`** (on any
  event, and every `context` line after it); the agent carries it and Health says "<agent>: N lines the meter could
  not send this session" (amber). (3) **The collector notices usage that stopped:** an agent (or subagent type) with
  tool calls in the last hour and no token change in it, its first call there at least 10 minutes old, is **not
  counted**; Health lists it in red with when its usage last arrived ("last usage 04:40"), and it clears when a token
  change arrives. (4) **The Efficiency view says what it is missing:** an agent's row, a "By release" row and the agents
  under it are marked **undercounted**, with the share of calls in an hour of that agent's that recorded no tokens.
  (5) **Nothing is backfilled:** the missing hours stay missing and marked.
- **K2 · The vault, the orchestrator and the inspector start fresh between jobs.** **`fresh.agents`** left out now
  means every trade, the vault, the orchestrator and the inspector; the millwright never. Their numbers: idle 15
  minutes, large over 120,000, a note of 300 words for the vault and 150 for the others (a trade's stay 5 minutes,
  80,000 and 150). `[fresh.<type>]` or an agent's own `[agents.<stem>.fresh]` changes `idle_minutes`, `threshold` or
  **`note_words`**, and the watcher's line carries the cap: "Write your handoff note now (at most N words), then stop."
  Clear means what it means for a trade; the inspector is also held by **an inspection in hand** (a letter in its
  inbox asking for "an inspection"). The rule is one page, **`method/handoff.md`**: when the line arrives, what each
  type's note holds (the vault's never what belongs in the vault: a ruling not yet written into `Decisions/` or
  `Questions/` is written there first), where it is, and that a fresh session reads it after its rules and before its
  inbox. The note is in the agent's own **`.factory/`**, a folder that ignores itself: never committed, never served by
  the mailroom (`never_served`), and, for the vault, never listed by `factory check vault`. Three cancelled restarts for
  one agent in a day is one amber line on Health. The record's entry gains the agent's `type`.
- **K3 · Smaller windows for the two on Sonnet, and a compaction that keeps what matters.** The orchestrator and the
  inspector compact at **200,000**; the vault and the millwright stay at 400,000, a trade at 150,000; a factory's own
  `context` still wins. Checked against the CLI's documentation: a **PreCompact** hook runs for automatic compaction
  as for `/compact`, and its output (up to 10,000 characters) is the compaction summary's instructions. So each of four
  types' settings runs `hooks/compact_keep/keep.py <type>`, the kit's text: the vault keeps the job in hand, rulings
  not yet written down and letters read and not yet answered; the orchestrator the orders in flight and what each
  waits on; the inspector the inspection in hand, its commit and what is left to check; a trade the order and stage,
  the failing test and what is uncommitted. It exits 0 always: it never blocks a compaction.
- **K4 · A letter that asks nothing is not poked.** The protocol's rule 2: every letter is followed by a poke
  **unless it is a notice**, and it names the openings so a sender can tell. A letter that releases, opens, unblocks or
  permits anything is not a notice, whatever it opens with (`is_notice`'s ask words). Waiting notices go in one poke:
  the watcher's mail pass pokes an idle agent once, "N notices waiting: read each, then file it", when its oldest unread
  notice is older than **`watch.notice_minutes`**; never a stuck report, never the alarm. The owner's mailbox, `issues`
  and the design sessions' are unchanged.
- **Review of #29: a waiting notice does not block the fresh start.** K2 and K4 worked against each other: K4 leaves a
  notice unpoked in the inbox for up to `watch.notice_minutes`, and K2 stopped a fresh start for any letter there, so
  the vault would rarely have started fresh. Now an inbox holding only notices is clear; a letter that asks anything
  (or has no `Asking for:` line) still stops it, and so does the inspector's inspection in hand. The watcher's fresh
  pass runs before the notice batch, and a fresh start counts as the batch: the agent is not batch-poked about its
  notices for `watch.notice_minutes` after it, since its new session reads its inbox after its note.
  `method/handoff.md` says "no letter that asks anything is waiting".
- **Bugs found on the way.** `factory check vault` would have failed the vault's own `.factory/` as an unknown part of
  its layout; it is one of the agent's own entries now. `note_words` was read and never reached the agent; the line
  carries it. A v16.7 test pinned the orchestrator's and the inspector's 400,000. `settings_hook` checks learn
  `PreCompact`.

### What no hook enforces

- **A sender's poke of a notice.** A poke is a line typed into a session; no hook sees whether the letter behind it
  asks anything. The protocol carries the rule; the watcher's own mail pass never pokes a notice alone.
- **What a handoff note holds.** The kit sees its words, not its content: `method/handoff.md` and the charters carry
  what belongs in it, and a note that a file contradicts loses to the file.

### Defaults taken, each reversible

- `fresh.agents` left out: every trade, the vault, the orchestrator and the inspector.
- The numbers by type: the trade's 5 minutes, 80,000, 150 words; the vault's, the orchestrator's and the inspector's
  15 minutes, 120,000, and a note of 300 words for the vault and 150 for the others.
- The `context` defaults: the orchestrator and the inspector at 200,000.
- `watch.notice_minutes`: 60.
- The "not counted" window, the hour, and its 10-minute grace for a first call (`history_store.NOT_COUNTED_WINDOW`,
  `NOT_COUNTED_GRACE`); "undercounted" by clock hour.
- `dropped` cumulative per session, on the next line sent and every `context` line after it.
- "An inspection in hand": a letter in the inspector's inbox whose `Asking for:` opens with "an inspection".
- The compaction lists' wording in `hooks/compact_keep/keep.py`; the handoff note at `.factory/handoff.md`.
- Health's tones: not counted red, dropped lines amber, three cancelled restarts amber.

### Upgrading from v17.7

1. `factory apply kit v17.8` in the update window: the charters, `method/handoff.md`, the protocol and the hooks arrive
   with it; then `factory verify`.
2. `factory apply settings`: the orchestrator's and the inspector's two windows and the four types' PreCompact hook.
3. The agents restart (`factory down`, then `factory up`) and read their charters, and the monitor's plugin reloads.
   In a running factory every agent restarts at install, so no context is large on the first pass. Nothing open is
   touched.

## v17.7

**v17.7: a table on a spec page reaches a repository as a generated file.** From claude_code_dev's V17.7-BRIEF and the
owner's decisions of 11-19: the orchestrator makes the file while it writes the order, into its own package; the trade
installs it with a kit command and the fence refuses every other write to it; a table is marked on its spec page, and
the vault check tells the vault to open a task when a marked table changes. The whole rule is one new page,
**`method/generated-files.md`** (697 words); each of four charters gets one line pointing to it. Four agent types'
charters change: **`upgrades/v17.7.toml`**, by type, with an empty `closes`.

### What v17.7 is

- **The meter's cap (the V17.8 brief's K1, item 1, carried here for this weekend's install).** The plugin dropped a
  whole `context` line once a session's running cache-read or cache-write total passed 100,000,000
  (`monitor/mod/lib/messages.js`, `MAX_TOKENS`), so the vault, the orchestrator and the inspector went unmetered while
  their tool calls still arrived. A session's totals (`input`, `output`, `cache_read`, `cache_write`) are now bounded
  at 10^12, as the collector bounds them; `MAX_TOKENS` stays the live window's bound. Restart the agents after the
  install so the plugin reloads. Nothing missed is backfilled.
- **First, the review of #27 (v17.6).** (1) A read-only subagent's write to `/dev/null`, `/dev/stdout` or
  `/dev/stderr` is no write: the scout and the readers may run `grep ... 2>/dev/null` and a suite into `/dev/null`,
  as the main judge always allowed. (2) The vault's readers read the vault's pages only: their definitions sent them
  to repositories, which the read hook refuses the vault (`CODE_BLIND`). (3) Sonnet is the vault's default for
  subagents, not a ceiling: the CLI puts a model named at the spawn first, so the vault's settings deny
  `Agent(model:*)` (the CLI's permissions page documents a deny rule on a tool's parameter, `Agent(model:opus)` its
  example, `*` a wildcard) and its charter says never to name one; each reader runs on its definition's model. The
  v17.6 entry now says default.
- **K1 · The mark.** One line directly under a table, `generates:: names.json ^names-table`: the file the table
  becomes (a plain file name ending `.json`, unique in the vault) and a block ID. The table is found by the mark,
  never by a heading or its place (`bin/spectables.py`). A task that needs the file names the mark in its front
  matter, `tables: ["[[Page#^names-table]]"]`. `factory check vault` fails a malformed mark, a mark with no table
  directly above it, a name not a plain `.json` file name, a name used twice, a table `make` would refuse
  (`spec.generates`), and a `tables:` link that reaches no mark (`board.tables`). `method/README.md` lists the page;
  `method/spec-system.md` links it.
- **K2 · `factory table make <page>#^<id> --into <package folder>`.** Reads the page from the vault's repository at its
  head commit (refusing a page with uncommitted changes, one outside `Specs/`, the agents' pages and anything never
  served), and writes one JSON file named by the mark, holding `table`, `source_page`, `source_version` (the commit, in
  full), `source_digest` (sha256 over the canonical form of the table alone) and `generated_at`, into a package folder
  whose cover letter does not exist yet, never over a file. It never defaults: a duplicate or empty header, or a row
  of the wrong size, is refused with its line. Exit 0 made, 1 the table is not usable, 2 refused. The orchestrator's
  charter carries who runs it. **No allow rule** was needed: the orchestrator's settings restrict no Bash. The vault
  is refused every `factory table` command already (its allow-list holds one program); a read-hook test keeps it so.
- **K3 · The order carries it.** An order whose task names a marked table is a package; the work order is its cover
  letter, with a new line, **Generated files:** each file's name, `source_page`, `source_version` and
  `source_digest`, or "none". It travels with the tests stage; the code stage carries nothing again. The protocol's
  package section links the page and adds no rule. The drain, `factory mail sweep` and the mailroom handle such a
  package as any (tested).
- **K4 · `factory table install <file in the package> <destination>`, and the fence.** Copies the file byte for byte
  into the caller's repository, from a delivered package only; refuses a file whose `table` does not hash to its
  `source_digest` or that lacks a field (exit 1), a destination outside a repository, a folder, or an ordinary file
  already there (exit 2). **Each install is recorded** in `<tools_dir>/fleet/generated-files.jsonl`
  (`hooks/generated_record.py`): repository, path, file, `source_page`, `source_version`, `source_digest`, time; a new
  install to the same path adds a row, so the history is kept. **The fence's new rule, GENERATED:** an installed file
  is closed to every agent, by Write, Edit and Bash alike (a redirect, `sed -i`, `mv` either way, `cp` over it, `rm`,
  a delete or move of its folder); the one way to replace it is `factory table install` with a newer file that
  verifies, judged in the caller's lanes as any write. The fence knows one by the record and **fails closed**: when
  the record cannot be read, a `.json` write and a folder's delete are refused. The scanner learns `factory table
  install`; **its pin in `hook.py` is now `481bb7aa0619039d`.** The trade's charter carries the rest.
- **K5 · `factory table check <installed file>`.** Untouched (the file's table hashes to its `source_digest`), from
  the spec (a marked table on `source_page`, read at `source_version`, has that digest), current (that mark's table
  at the vault's head still has it) and, from the review of #28, installed (the record holds this file's install,
  matched by its repository and the path inside it, so a throwaway `git clone` of the repository passes and a copy by
  hand does not; a file outside any repository is not asked). Exit 0 when all but current hold, 1 when one fails
  (named) or the vault does not hold the commit; "not current" is its own line and does not fail. `install` writes
  its record first and adopts a destination already holding the source's bytes, so nothing is stranded. It reads one page at one commit, and the
  page at the head. The inspector runs it at a task proposed done (step 5) and on a tests commit that holds a file;
  "The spec, not its history" names this one exception.
- **K6 · A changed table means a new task.** `factory check vault` compares each marked table with the record: a
  table whose digest differs from an installed copy's fails (`spec.stale`), naming the page, the mark and each stale
  copy's repository, unless a task that is not done names the mark. No record, or no marks: nothing. The vault's
  charter: a change to a marked table opens a task for every repository that holds its file.
- **K7 · The whole channel,** made, sent, installed, refused an edit, gone stale, re-made, replaced and checked, in
  one test on the toy factory.

### What no hook enforces

- **Who runs `make`.** A hook reads command text, not who should be running it; the orchestrator's charter and the
  method page carry the rule. (`make` checks its own destination: an unsent package in the mail folder.)
- **Packages.** The fence refuses the orchestrator a folder in another agent's mailbox, and a file inside one
  (`MAILBOX_LETTER_ONLY`), so a package comes to exist only through `factory table make`; the protocol's package of
  anything else cannot be made by hand by anyone (`OPEN.md`, Q24).
- **Git's own writes to an installed file.** A `git checkout` or a merge can change one without a write the fence
  judges. The trade's charter says never to edit one; **the inspector's `factory table check` is the proof.**

### Defaults taken, each reversible

- The command and field names: `factory table make | install | check`, `generates::`, a task's `tables:`, the rule
  GENERATED, the failures `spec.generates`, `spec.stale`, `board.tables`.
- The mark's syntax: one line directly under the table, `generates:: <name>.json ^<block-id>`.
- The record's path: `<tools_dir>/fleet/generated-files.jsonl`, one JSON line per install.
- The canonical form: cells trimmed, `\|` read as `|`, rows in page order, each row keyed in the header's order,
  JSON with no spaces and no ASCII escaping, UTF-8; the file itself is that table and its four fields, indented.
- JSON only (Q23 in `OPEN.md`).
- `check` finds the mark by digest on `source_page` at `source_version` (the file names no mark).
- Removing a generated file is not built: the fence refuses the delete and the owner removes it (Q22).
- The vault denies `Agent(model:*)`, every model named at a spawn, not only `opus`: it names none.

### Upgrading from v17.6

1. `factory apply kit v17.7` in the update window: the pinned fence, its new rule and the scanner's pin arrive with
   it, and the vault's two reader definitions; then `factory verify`.
2. `factory apply settings`, for the vault's `Agent(model:*)` deny.
3. The agents restart (`factory down`, then `factory up`) and read their charters. Nothing needs doing before they
   start, and no open work is touched: with no mark and no record, nothing new is reported.

## v17.6

**v17.6: named subagents on the right models, the first two skills, and four open faults.** From claude_code_dev's
V17.6-BRIEF and the owner's decisions of 11-16 (the vault delegates read-only work only, to named subagents, never
above Sonnet, and never forks; the trades get a Haiku scout; `test-maker` and `implementation` stay on the trade's
model; the kit starts shipping skills); first, the five follow-ups from the review of #26 (v17.5). Checked against the
CLI's documentation for **Claude Code 2.1.328**, never from memory. The vault's, the trade's and the inspector's files
and settings change: **`upgrades/v17.6.toml`**, by type, with an empty `closes`.

### What v17.6 is

- **First, the review of #26.** (1) Under 720 px a mail-list row's `from → to` takes its own line and wraps whole.
  (2) `method/may-do-without-asking.md` lists every agent's settings as the owner's, through `factory.toml` and
  `factory apply settings`. (3) A `question` or `ruling` counts as answered only by an answered word right after it, and
  a clause with a question mark always asks: "your question answered" stays a notice. (4) The sample server sends five
  sample mail-graph links, in the toy factory's names; the v17.5 screenshots are remade from it. (5) A link's count
  sits beside the middle of its path, on the side away from its bow (`countAt`).
- **K1 · The vault's two readers.** `reader` (Haiku; Read, Grep, Glob) finds what the vault's pages and the
  repositories say about a question; `second-reader` (Sonnet) reads one goal as a trade would before it opens and
  returns its gaps by kind, starting with the `gap-hunt` skill. Both write nothing. The vault's settings allow
  `Agent(reader)` and `Agent(second-reader)` and deny `Agent(fork)` and every built-in subagent by name
  (general-purpose, Explore, Plan, claude, statusline-setup, claude-code-guide): the CLI reads deny before allow ("an
  allow rule can't carve an exception out of a deny rule"), so a bare `Agent` deny would refuse the two readers too.
  Its settings' `env` sets `CLAUDE_CODE_SUBAGENT_MODEL` to sonnet, the vault's default for subagents, not forced
  (forcing would override the reader's Haiku); a model named at the spawn would beat it, so v17.7 denies that. **What it can no longer spawn:** a fork, or any built-in. **What no rule can deny:** a subagent
  defined in the user's own `~/.claude/agents` under another name; the default covers its model. The vault's charter
  gains a Subagents section.
- **K2 · The scout.** `scout` (Haiku; Read, Grep, Glob, Bash) finds, reads and runs, and writes nothing. A trade sends
  it first, before its own reading; the inspector has the trade's file, and may have it run a suite and collect the
  output: **the verdict stays the inspector's.** Each type spawns only its own subagents
  (`factory_config.subagents_of`): install, `factory apply settings`, verify, trials, `subagent_models` (now taken for
  every type that has subagents, refused for one with none) and the upgrade's model in force all read it. **The
  fence:** a new rule, SUBAGENT_WRITES, refuses any Write or Edit, and any Bash command that writes, from the scout,
  the reader or the second reader, named by the hook input's `agent_type`; a test run and a search stay theirs. The
  read hook already held the vault's subagents as the vault (now tested).
- **K3 · Skills.** A skill lives in the kit at `agents/<type>/skills/<name>/SKILL.md` and is installed into that
  type's agents' `.claude/skills/` by the step that writes subagent definitions; verify reports one that differs; no
  agent writes there (the fence refuses `.claude/skills/` as `.claude/agents/`). **One place per fact:** a skill is its
  method page's sections rendered under the skill's frontmatter by `bin/kitskills.py` (`write`, `check`); a test fails
  when a committed skill is not what its page renders. The two: `gap-hunt` (the vault; the second reader starts with
  it), from `method/gap-hunt.md`'s steps; `tests-stage` (the trade; the test-maker starts with it), from
  `method/testing.md`'s new "The tests stage" and its pending list. Limits: a skill under 1,200 words, a description
  under 200 characters that names when to use it.
- **K4 · An owner step, and waiting on the owner.** `setup::` gains a fifth kind, `- owner: <what the owner does> · <a
  short id>`, for a step no command does (a file he writes, an account, a copy of his data); the vault ticks it
  `· done <date>` when he says so. A task's `waits_for` may name one as `setup:<id>`, and stays planned until it is
  ticked. `factory check vault` reports a malformed item with its line, an item ticked with no date, a `waits_for`
  naming no item, and a task past planned while its step is open. **An owner-run test:** a requirement waits on the
  owner (`owner run`) once its run request is in the goal's close batch; a task is done when every requirement passes
  or waits on the owner; a goal is accomplished only when none waits (the check fails an accomplished goal with one
  waiting). The inspector's charter and `method/working-with-the-owner.md` say this in the same words;
  `method/spec-system.md` and `method/how-the-factory-works.md` agree. The digest lists each goal's open owner steps;
  the Roadmap's goal card shows "waiting on you: N", each step on hover, and the requirements waiting on the owner's
  run; the board, the Roadmap and the base measures count the state, and **nothing counts it as proven** (the ledger
  never did: an `owner run` row counts once it reads passing).
- **K5 · A letter to `issues` pokes the millwright.** The mailroom resolves a mailbox to the session of the agent that
  owns it (`config.mailbox()` read backwards), so `issues` reaches the millwright's session; a mailbox no agent owns
  stays "not poked". Found: the poke already reached it end to end in this kit, so the first factory's fault is an
  older mailroom.
- **K6 · The ledger names the task the work was for.** A trade's active-task span ran from its work package to its
  next letter about the task, and nothing else ended it, so a trade that never wrote again held the task for weeks.
  A span now ends at its task's first `done`, and one that starts while its task is done is dropped; a subagent's row
  takes its parent's task; a fresh session has none until a work package. Rows already written stay as they are: **the
  per-task figure is trusted from v17.6.**

### Defaults taken, each reversible

- `reader` on Haiku, `second-reader` on Sonnet, `scout` on Haiku (each its definition's `model:` line;
  `agents.<stem>.subagent_models` overrides it per agent).
- The vault's default subagent model: `CLAUDE_CODE_SUBAGENT_MODEL` sonnet in its settings' `env`, not forced.
- A skill under 1,200 words, its description under 200 characters naming when to use it.
- The Roadmap card's "waiting on you: N" counts open owner steps only; the requirements waiting on a run are a
  separate count beside it.

### Upgrading from v17.5

1. `factory apply kit v17.6`, then `factory verify`.
2. `factory apply settings`, for the vault's and the inspector's rules (and the trades' `Agent(scout)`).
3. `factory down`, then `factory up`, so every agent reads its definitions, skills and charter.
4. Restart the mailroom, for the poke.
5. Restart the monitor, for the Roadmap card and the ledger's task.

## v17.5

**v17.5: the orchestrator writes no other agent's settings, page or rules, and the waiting panel becomes a mail
graph.** From claude_code_dev's V17.5-BRIEF and the owner's decision of 11-15, which replaces the decision of 10-25
that the orchestrator "keeps other agents' settings only"; first, the six follow-ups from the review of #25 (v17.4). The
orchestrator's charter changes: **`upgrades/v17.5.toml`**, by type, with an empty `closes`.

### What v17.5 is

- **First, the review of #25.** (1) "nothing; your question answered" is a notice again: `question` and `ruling` ask
  nothing when their clause says answered, settled, ruled or closed. (2) No agent deletes or moves a page holding the
  kit's block, or the millwright's page (`rm`, a move away, `git rm`, the folder whole): retiring an agent is the
  owner's command. (3) `factory apply kit` and `factory apply settings` file one letter to the vault, from `factory`,
  naming the pages they re-rendered and asking it to commit them as they are; poked, since the watcher never serves
  `factory`'s letters. (4) The millwright's pane says only whether it is idle: the poke's echo is no answer, and its sign
  of life is a first read. (5) A search refused to the millwright says to name the files you need, or search a folder
  that holds no secret. (6) The drill-down's lines are dashed into today, as the main chart's.
- **K1 · The fence has no exception for the orchestrator.** It could write any other agent's `settings.json` and
  `settings.local.json`, any page in the roots folder but its own, and a `CLAUDE.md` in another agent's repository. It
  can't now: a settings file is `FENCE_FILES`, another agent's page and a `CLAUDE.md` in another agent's repository are
  out of its lanes, by the Write tool, the Edit tool and Bash alike, and the refusal says where the change goes instead.
  `OWN_ROOT` stays as it was (its own `CLAUDE.md` and its own page sit in its lanes otherwise, so folding it in would not
  give the same result). **The hook directory:** the comment said the orchestrator might write it; it never could (the
  exception passed only a settings file under another agent's repository), so the comment is corrected and nothing else
  changes there. `orchestrator_exception`, its step and `other_repos` are gone.
- **K2 · Where a change goes.** The orchestrator's Settings row is one rule: it writes no agent's settings, page or
  rules, its own included. A setting (a model, a context window, a tool permission) or an agent's page: a letter to the
  vault asking `a vault update`, which it lists for the owner, naming the agent and the `factory.toml` line; the owner
  changes it and runs `factory apply settings`. A stale line in a repository's `CLAUDE.md`: a letter to `issues` asking
  `a rules edit`. Starting sessions stays its. The sentence telling it to report a restart after changing an agent's
  settings is gone with the right. The method page's row and `factory.toml.md` say the same.
- **K3 · Mail between agents.** The Mail screen's panel "Who is waiting on whom" becomes a graph: every agent a node
  (the owner and the millwright too; a design session only while it has a link, outlined dashed; a node with no link dim
  and on the outside; the owner's node in the accent colour while anything waits on them), and a link from a sender to
  a mailbox's agent while at least one letter between them is **open**: at the top of the mailbox, not answered, not
  about a closed task. A link goes when its last letter is **filed or answered**; nothing is kept by time alone. Its
  width grows with the count, to a cap, the count written beside it; an arrowhead for direction; mail both ways is two
  links, bowed apart. A **dot** travels along a link while it holds an unread letter. **Red** when its oldest letter is
  older than `monitor.mail_old_hours`, and a loop keeps its red. Letters older than `monitor.waiting_stale_days` stay
  behind "show all". **Layout:** a small force simulation from places fixed by the roster's order (the vault, the
  orchestrator and the inspector near the middle); it **settles**, then only a slow **drift** of a few pixels; a new or
  changed link wakes it. A node the owner drags stays, remembered in this browser; "reset layout" forgets. Under
  **reduced motion**, no drift and no dot. Tracing is v16.1's reducer, unchanged. **The strip** under the graph says
  what is traced, each link's counts and ages, a link into the owner's mailbox linking to Mail. Under **720 px** the
  panel shows **the list**, one row per link, the oldest first; a `graph | list` switch offers it on a desktop,
  remembered. The collector's letters scan gains `mail_edges`: per pair the count, unread, read and owed, the oldest's
  time and the oldest unread's, and each letter's time with two flags: **counts and times only**, no name, subject or
  body. Plain SVG and the page's own JavaScript (`static/mailgraph-logic.js`), no library.

### Defaults taken, each reversible

- `monitor.mail_old_hours` 24.
- The graph on a desktop, the list under 720 px; the switch's choice remembered per browser.
- For the orchestrator there is **no default to undo**: the right is removed, not set.
- The pages' letter to the vault comes from `factory`; the kit's own letters are no link in the graph.

### Upgrading from v17.4

1. `factory apply kit v17.5`, then `factory verify`.
2. Restart the orchestrator (`factory restart orchestrator`, or its stem), so it reads its charter.
3. Restart the monitor, for the mail graph.

## v17.4

**v17.4: the millwright's rules are the kit's to write, it wakes for its mail, and `issues` has a middle state.** From
claude_code_dev's V17.4-BRIEF, after a close read of the millwright's rules against the first factory (11-15), and the
review of v17.2's four display items, carried here first. The millwright's and the vault's charters change:
**`upgrades/v17.4.toml`**, by type, with an empty `closes`.

### What v17.4 is

- **First, the review of v17.2's charts.** The lines view is scaled to the largest activity, not the total, which stays
  out of the plot until its legend entry is clicked (its value stays in the hover line). The segment into today's point
  is dashed: a day so far is no cliff. The drill-down's chart and the Design screen's "By kind" chart get the main
  chart's axis, ticks with values, the first and last day or phase labelled. A goal that hasn't opened shows no catch rate.
- **K1 · The kit's block on every page.** An overlay's "This factory" table sits between two marker lines (HTML
  comments: Obsidian keeps them, an import carries them). The block is rendered from `factory.toml` and the installed
  release by the owner's commands only: `factory new` (and init) writes it, `factory apply kit` re-renders every page's
  block after the release moves and prints each page it changed, `factory apply settings` re-renders it. A page from
  before v17.4 gets its markers once, around its table, the rest byte for byte; a page whose table can't be found is
  reported, never guessed at. The pages stay in the vault's repository **uncommitted**, as `factory new` leaves an
  overlay. **The millwright's block** says `issues` is its mailbox, and its lane line is the write fence's own rendering
  (`lane_text`): its folder, its mailbox, an open update window's paths, a crew repository's `CLAUDE.md` below its
  import line. **The millwright's page is the kit's whole:** no project text; refused to every agent, the vault and the
  orchestrator included, outside an update window that lists it. **`ROOT_BLOCK`:** the fence refuses any agent's write
  that changes a line between the markers, or removes, moves or adds one, and a write it cannot apply to the page to
  compare; a Bash write to a page holding the block is refused (found: it wasn't before). The vault's charter: overlays
  are its to write, every agent's but its own and the millwright's. **`factory verify`** warns, and a bare
  **`factory check`** reports, a page whose block differs from the kit's, or that has none.
- **K2 · The millwright wakes for its mail.** The drain already nudges it for letters at the top of `issues` and not
  for `issues/waiting/`, and its owner-mailbox nudge stays off (found already true; now tested). **The morning pass:**
  once a day from `watch.morning`, in the project's time zone, when `issues` holds anything, the watcher pokes the
  millwright with one line, "issues: 2 at the top, 5 waiting on the kit, the oldest 14 d"; under the usage gate, a
  `morning` line in the watcher's log, never twice a day. With no lane in the monitor's history, the millwright is idle
  by its tmux session's **last output** (`#{window_activity}`); tmux not answering leaves it as v17.3 had it.
- **K3 · `issues` has a middle state:** the top (new letters, its own jobs), **`issues/waiting/`** (kit defects it
  diagnosed and reported, which only a release closes), `issues/handled/`. The fence's `ISSUES_WAITING`: only the
  millwright writes there, its own new report or a letter moved from the top under the same name, onto nothing, never an
  edit. `closes` looks at the top and in `waiting/`. The morning summary to the owner lists `waiting/` letters older
  than 2 days, sent only when that list changed since the last. Health: "issues: 2 new · 5 waiting on the kit · oldest
  14 d", the top's ages amber from 2 days and red from 5, waiting's own amber from 7 and red from 14. The sweep never
  touches `issues` (v17.1), tested for `waiting/` too.
- **K4 · One contact, and edits the owner can see.** The charter: never start, stop, poke, order or direct a project's
  agent; a reply by letter to an agent that wrote to `issues` is its only contact, and a letter to the vault is how
  anything else reaches the project ("message" gone). **Rules edits:** a commit in a crew repository whose one path is
  `CLAUDE.md`, the fence's one form for the millwright, read from the logs' names, never a diff. The base measures count
  `millwright.rules edits` a day; Health lists the last ten (repository, short SHA, date, subject).
- **K5 · The read hook holds the millwright to its charter** (the owner's call, on by default): `MILLWRIGHT_READS`
  refuses it a read, a search of a folder holding one, or a command naming anything under `project.data_dir`, session
  transcripts (`~/.claude/projects/`), or a secret by the mailroom's never-served names, now one list
  (`hooks/never_served.py`, which the mailroom imports). It fails closed: an unparsable command naming one is refused,
  and a searched folder too large to check. The refusal says to report the fault as needing that read. **Stays the
  charter's:** letter bodies addressed to others (it reads the mail folder to work) and what a script it runs opens.
  **Off with one line:** `[fence] millwright_read_limits = false`.

### Defaults taken, each reversible

- `watch.morning` 08:00; the waiting ages 7 and 14 days; ten rules edits listed; K5 on.
- The block's markers are HTML comments; the pages are left uncommitted after an apply.
- The millwright is idle by its session's last output when it has no lane.
- A rules edit is known by its commit's form alone (one path, `CLAUDE.md`).
- Health's issues line says "N new" for the top.

### Upgrading from v17.3

1. `factory apply kit v17.4`. It re-renders every page's block; read the report's list of pages, and fix any it could
   not place.
2. `factory verify`.
3. `factory down`, then `factory up`, and restart the monitor.
4. `factory check`, for a page whose block the kit couldn't place.

## v17.3

**v17.3: a watcher that doesn't flood, owed counts that are true, issues that close, old names that deliver, and the
inspector's verdict line.** From claude_code_dev's V17.3-BRIEF and its watch addendum (2026-11-16), from the first
factory's night on v17. The millwright's and the inspector's charters change: **`upgrades/v17.3.toml`**, by type, with
an empty `closes`.

### What v17.3 is

- **K1 · The watcher pokes about unread mail, and reports once.**
  - **What waits:** a letter at a mailbox's top, with no first read on record, not about a closed task, not a notice,
    not the kit's own, and not older than the watcher's first run (`<tools_dir>/watch/started.json`, written on its
    first pass) unless the sweep's old-name rule moved it. A letter the agent has read is its to finish and file. The
    poke says "N unread letters: <slug>".
  - **One letter a pass, from `factory`:** the newly stuck letters, a line per agent and letter (name, age, pokes).
    `factory` is the kit's own sender; `file_letter` signs the owner's commands as before, with a `sender` argument
    for the watcher. Health's counts and the Efficiency records (so the base measures) never count it.
  - **Health's "Mail nobody serves"** already reads the stuck records (v16.8). **The vault's letter stays:** the
    digest's part 5 needs the stuck letters, and the vault cannot read `<tools_dir>`.
- **K2 · A notice owes no reply.** One function, `bin/mailclosed.is_notice`, for the monitor, the watcher, the drain's
  list and the sweep: case and markup ignored, the ask's first clause begins with nothing, none, awareness, no action,
  for the record, for your information or fyi, and no later clause asks (a decision, a reply, a fix, an approval, a
  review, a request, a question, a ruling, something to settle, confirm or still wanted, "by Friday"); a full stop
  ends a clause. `ask_of()` uses it: a notice drops from the owed counts, the chips and the graph at
  the next scan, and its open span closes then. The base measures gain `letters.kind.notice`, `letters.kind.asks` and
  `letters.kind.unclassified`; `letters.stem.*` keeps a day's 20 most common, the rest in `letters.stem.other`.
- **The watch addendum, from the first night:**
  - **A1 · The watcher's own letters are never mail.** The stuck report fed itself: one unread letter in the vault's
    mailbox became about 1,822 letters in seven hours. Now `waiting()` skips every letter from `factory`, and v16.8's
    `*-stuck-letter-*` from the owner's name. A report never goes to the mailbox it is about: the vault's own stuck
    letters go to the owner's mailbox, in one letter. At most `watch.reports_per_day` letters a day, every kind
    counted; past it a red Health line, and nothing written.
  - **A2 · An agent that doesn't answer, and a fleet that doesn't.** The owner's login expired at 23:23 and the
    watcher poked sessions that could not answer for about 20 hours, telling no one. Now a poke with no sign of life (a
    tool call in the agent's lane, or a first read) within `watch.answer_minutes` makes the agent **silent**: none of
    its letters goes stuck, it is probed every `watch.silent_minutes`, mail or none, with "factory watch: list your
    mailbox, so the watcher knows you are here" (its unread count, or the orchestrator's open tasks, after it), and the
    fresh and open passes leave it to the probe. `watch.answer_minutes` above `mail_minutes` × `mail_pokes` is refused:
    letters would go stuck before their agent is known to be silent. A session that is down gets one line, "session
    down", and no stuck record. Only an agent with mail is ever poked, so when two are silent the watcher asks every
    other running session once, a **roll call** (one an incident), and judges the alarm `watch.answer_minutes` later.
    When the silent are then at least `watch.alarm_share` of the running sessions, and at least two, **one alarm per
    incident**: "5 of 9 sessions have not
    answered since 23:31. Check the login, the network and the machine." (counts, names and times only), a red banner
    on every screen until it clears, a letter to the owner from `factory`, and `watch.alarm_cmd` run once: a list, no
    shell, the line as its last argument, 20 seconds, a failure one Health line and never retried. Cleared, Health says
    how long it lasted. **The cause:** checked against the CLI's documentation, `claude auth status` "Exits with code 0
    if logged in, 1 if not" and prints JSON with `authMethod`; the documentation does not say whether it tracks a
    running session's token, or whether an expired login exits 1. So the alarm says "logged out" only on exit 1 with
    that JSON, and otherwise "not answering". The **watcher-down** line: Health says in red when the watcher has not
    turned for three times its interval (`watch/last-pass.json`; v17's signals had none).
  - **A3 · No lane is not "busy".** An agent with no lane in the monitor's history is idle when its session runs, and
    is poked on the normal clock; A2 then tells whether it answers. Health says once per agent: "<agent>: no activity
    record; its plugin may not be reporting". The millwright, outside the monitor's roster, is poked this way and gets
    no such line.
  - **A4 · The log stays small** (1.1 MB in one night). The passes read the last `watch.log_days`; once a day older
    lines move to `pokes-<year>-<month>.jsonl` beside it, nothing deleted, a stuck letter's line kept while the letter
    waits, so it is never reported again.
- **K3 · `issues` closes.** A release names the `issues` letters it fixes by slug, `closes = [...]` in its manifest or,
  without one, in its CHANGELOG entry. `factory apply kit` refuses anything but slugs, shows them in the plan with how
  many wait at the top of `issues`, and hands them to the millwright with its job. Its charter, one line: for each still
  at the top, reply to its sender "fixed in vN: <what changed>", then file it; a letter the release does not name stays.
  Health's `issues` line and `factory status` add "· the millwright is not running" when its tmux session is down
  (asked of tmux, read-only; nothing said when tmux cannot answer). A bare `factory up` starts the millwright (v14), and
  the mail pass pokes it for `issues`: both tested.
- **K4 · A letter to an old name is delivered.** An old name is an agent's `aliases`, or the millwright's stem (its
  mailbox is `issues`). The fence refuses a letter into one (`MAILBOX_OLD_NAME`, naming the mailbox to use), every
  agent and tool; the mailroom's `send_letter` refuses the same way. A folder no setting names is let through by the
  fence as before (only the mailroom refuses it): found while building this, left as it was. **`factory check mail`**,
  and a bare `factory check`, report a folder nobody owns, and an old name's folder still holding letters, with the
  count. **`factory mail sweep --old-names`** moves each such letter to the current mailbox's top, same name, never
  over one, with a record line (rule `old-name`); a dry run unless `--apply`; the watcher's first-run cutoff spares it.
- **K5 · The inspector's verdict line** (closes OPEN Q17). Every ruling letter carries `**Verdict:** tests accepted |
  tests rejected | done accepted | done not accepted`, in the header block (its charter, one line, and
  `mail/templates/verdict.md`). The Efficiency records read it; a letter without it is read by its words as before; a
  value that is none of the four is a Health finding, never a guess. From the first letter carrying it, the measures'
  four inspector counts come from the lines, and the Efficiency screen's Approximate note gives that date.

### Defaults taken, each reversible

- A read letter is not poked about: it is the agent's to finish and file.
- The watcher's first-run cutoff: a letter older than its first run is never poked about or reported (the sweep's and
  Health's).
- The notice openings: nothing, none, awareness, no action, for the record, for your information, fyi; the first clause
  decides.
- The stem cap of 20 a day, the rest as `letters.stem.other`.
- A letter with no verdict line is read by its words.
- `watch.reports_per_day` 6; `watch.answer_minutes` 10; `watch.silent_minutes` 30; `watch.alarm_share` one half, and at
  least two agents; `watch.alarm_cmd` unset; `watch.log_days` 14.
- A bare `factory check` is the mail check.

### Upgrading from v17.2

1. `factory apply kit v17.3`, then `factory verify`.
2. `factory down`, then `factory up` (the watcher and the millwright restart with it), and restart the monitor.
3. `factory mail sweep --old-names`, read the dry run, then add `--apply`.
4. `factory check`, for mail folders nobody owns.
5. If you want the alarm on your phone, set `watch.alarm_cmd` in `factory.toml` (a list), then restart the watcher.

## v17.2

**v17.2: the Efficiency screen by activity, a table per release, and a Design screen.** From claude_code_dev's
V17.2-BRIEF. Monitor only: no agent's files change, so there is **no `upgrades/v17.2.toml`**.

### What v17.2 is

- **K1 · Where the tokens went, as lines.**
  - **The chart:** a `stacked | lines` switch, lines by default and remembered per browser. One line per activity,
    weighted tokens a day, on the bars' own scale and from the same numbers; the total a thin dashed line; today's
    point hollow, "so far". The phases-and-releases strip stays above.
  - **The legend:** a click hides or shows a line; a double-click shows only that one, and a second shows them all.
  - **The hover:** a day's line in words, with every activity's tokens, largest first.
  - **The drill-down, "<activity>, by agent":** opened by a line or the legend's "by agent". A bar per agent with its
    share (they add to 100%) and its subagents behind ▸, and a small line chart of the top five agents, the rest as
    "others". Esc or × closes it. The URL carries it (`#/efficiency?activity=mail`), so a link opens it.
  - **The data:** `figures()` gains `activity_by_agent`, which sums per activity and day to `days`. Computed, never
    stored. On a narrow screen the day labels thin out; today's always shows.
- **K2 · By release**, above Agents: one row per install in the installs record. Each row's window runs from its
  install's timestamp to the next install's (now for the current one), so two installs on one day get two windows. A
  window under a day reads "<1 day", its figures shown. Columns:
  - release (its hover lists the point releases it carried), installed, live;
  - tokens a day, per requirement, per task done;
  - the four largest activities' shares, then other;
  - rework, overhead, gaps per requirement (build-found, not backfilled);
  - the change against the row before, green when lower, withheld when either side proved fewer than `JUDGE_MIN`.

  Every column sorts, newest first by default. ▸ opens the same columns per agent. A column picker keeps overhead and
  gaps per requirement hidden at first. CSV downloads the table as shown, numbers only. Without a record, the vault's
  notes are the fallback, one day's notes in release order.
- **K3 · The Design screen**, a tab after Roadmap. GET `/api/design` is built in the Roadmap's own pass from its goal
  cards and the gap notes already read, never a second walk of the vault. It holds counts, titles, paths and board
  IDs, never a note's body. Its parts:
  - **headline:** the current goal's build gaps per requirement so far against the last finished goal's;
  - **phases:** requirements, found in review and in build, per requirement, the **catch rate** (review ÷ (review +
    build)), whether the review has `## Gap hunt`, backfilled, final once frozen;
  - **by kind:** a line per kind over the phases, and the selected phase's counts; a kind found in build more often
    than in review in two phases running is flagged **"keeps getting through"**, the cue for a step in
    `method/gap-hunt.md`;
  - **open questions:** the current goal's notes not yet settled, with kind, found, age, the task each parks (the task it
    links) and its path;
  - **next goal:** by `after:`, with its review's state, the hunt, its gaps by kind and its `setup::` items.

  The Roadmap card's gap line links to `#/design?goal=<id>`.

### Defaults taken, each reversible

- The chart opens as lines; the drill-down's top five agents, the rest as others.
- Two columns hidden in "By release": overhead and gaps per requirement.
- "Keeps getting through" after two phases running.
- Notes before the installs record start at their day's midnight, in release order.

### Upgrading from v17.1

1. `factory apply kit v17.2`, then `factory verify`.
2. Restart the monitor.

## v17.1

**v17.1: count the design gaps a build finds, hunt them before the phase opens, keep inboxes filed, and reply from the
dashboard.** From claude_code_dev's V17.1-BRIEF. Every agent type's charter changes, so `upgrades/v17.1.toml` names the
five types; each reads its charter through its `CLAUDE.md`'s one import, which every factory already holds, so the
install finds each change already as asked.

### What v17.1 is

- **K1 · A design gap is a question note, and the kit counts them.**
  - **The rule** (`method/vault-layout.md`, the vault's charter): a gap found while a goal is `working` is filed in
    `Questions/<goal>/` before any letter about it, with `found: build` (or `found: review`, found before the goal
    opened) and a `kind:`: silent, contradiction, interface, untestable, prerequisite, ruling, other. The question
    template (`agents/vault/templates/question.md`) carries both. A gap filed after the fact, with the owner's say,
    carries `backfilled: true`.
  - **The checks, findings only** (`factory check vault`), in a working goal's folder: `question.found`,
    `question.kind`, and `review.misses` (a `found: build` note its review's `## Misses` doesn't list).
    `factory check vault --misses <goal>` prints the section built from the notes, one line each with its kind, the
    hand-written items kept; the vault writes it in (the check stays read-only), and the read hook lets it run.
  - **The counts:** the base measures `gaps.build.<kind>.<goal>` and `gaps.review.<kind>.<goal>` per day (and
    `gaps.backfilled.<goal>`); the Roadmap's goal card, "design gaps found in build: N (per requirement: x.xx) · found
    in review: M", the kinds largest first on hover, frozen at `accomplished` as the goal's **design score** (a note
    first committed after that day is left out, unless backfilled, which counts and is marked); the Efficiency screen's
    "Design gaps by phase", build gaps per requirement phase by phase with the change against the phase before.
- **K2 · The gap hunt** (`method/gap-hunt.md`): the seven kinds and nine steps, run before a goal opens. The
  readiness review gains `## Gap hunt` (the steps run, the gaps found per kind), and `factory check vault --ready`
  reports a review without it (`ready.gaphunt`), so the fence's gate holds the goal. The vault's charter cites the
  page, within its 1,500 words, the room taken from description only; a test pins every rule it had.
- **K4 · Inboxes that empty themselves.**
  - **The filing rule,** one sentence in all five types' charters and in the protocol's "Finishing with a letter": a
    letter asking for nothing is filed once read, one acted on once acted on, and when a task or work order closes
    every letter about it, answered one by one or not.
  - **One test of "finished"** (`bin/mailclosed.py`), used by the drain hook, the monitor and the sweep: a letter is
    about a closed task when everything it names (its `**Task:**` header, a board ID or work order in its name or
    subject) is closed on the board (a task done, a goal accomplished, a work order whose task, by `orders:`, is done);
    anything the board doesn't know is not closed. A notice asks for nothing, awareness or none. Headers only.
  - **The drain hook** lists, at every stop, the closed-task letters and the notices older than `drain.notice_days`
    under "Finished, file these", one line each.
  - **`factory mail sweep`** (a dry run unless `--apply`, `--days` 7) moves them into each mailbox's `handled/`, one
    line per move in `<tools_dir>/fleet/mail-sweeps.jsonl` (time, mailbox, letter, rule; never a body). It never moves
    an open task's letter, the owner's mailbox, `issues`, a package folder, or onto a filed name, and reports a
    non-letter such as `.pytest_cache/` without touching it.
  - **The monitor:** Health shows each mailbox's waiting count and how many are finished ("store: 124 waiting · 118
    finished"); the waiting graph's verdict `closed_task` means no letter about a closed task is owed.
- **K5 · Reply from the dashboard.** Under an open letter in Mail: a body, Asking for (the five openings, "awareness, no
  action" chosen), and "Mark handled", ticked. One POST writes the reply into the sender's mailbox with the mailroom's
  own writer (`mailroom/letterfile.py`, standard library, which `send_letter` now calls too), From the owner, `In reply
  to: <owner mailbox>/<name>`, `Subject: Re: <subject>`; pokes the sender; then files the original if ticked. A failed
  write files nothing; a failed poke or filing is reported by name. Only under the Handled switch, from a logged-in
  device, same-origin, never a GET; the body is never logged.

### Defaults taken, each reversible

- `found:` and `kind:` required in a working goal's folder (findings, never failures); `## Misses` built from the
  notes; hand-written misses counted as found in build, kind "by hand"; a kind off the list counted as other.
- A goal's design score freezes at its `accomplished` day; backfilled notes count and are marked.
- `--ready` requires `## Gap hunt` only while the goal is planned: a goal already working needs none, so its tasks
  keep opening after the install, its signed review untouched (the review of #22).
- The drain's finished list in two: a closed task's letters, filed unread or not; a notice: read it, then file it.
- A package is a folder named like a letter (the protocol's), never a stray; its cover letter stays beside it, in the
  sweep and the drain's list alike.
- A letter about a closed task stops being owed in every mailbox but the owner's: the owner's mailbox stays owed, as
  the sweep never touches it.
- `drain.notice_days` 1; the sweep's `--days` 7; the sweep never reads `issues` (v17.4's brief says so already).
- A work order's task is the one whose `orders:` lists it.
- `monitor.reply_max_chars` 8,000; a reply sends a ticked "Mark handled".

### Upgrading from v17

1. `factory apply kit v17.1`, then `factory verify`. Each type's change reads "already as asked".
2. `factory down`.
3. `factory mail sweep`; read the dry run; then `factory mail sweep --apply`, while the agents are down, so none
   starts with its backlog to file a turn at a time.
4. `factory up`, so every agent reads its new charter. Restart the monitor.
5. claude_code_dev sends the vault a letter: backfill `clock-g1`'s gaps if the owner says so (`found: build`,
   `backfilled: true`), and run the gap hunt on the next goal's review.

**About CI:** the history check is still red on `main` from v16.7's commit `4e01440` (a word the deny list's pattern 5
matches); it is not this release's.

## v17

**v17: the release ELIOT installs, carrying v16.1 to v16.8.** From claude_code_dev's V17-BRIEF. Each brief is a point
release, and the release a factory installs is the next whole version, carrying the point releases since its last
install. v17 adds no feature: one upgrading list, a test of the catch-up from v16, and the loose ends the eight
releases left. **No `upgrades/v17.toml`:** v16.7's manifest is the only one in the walk, and a factory whose trades
already hold their windows finds it in place.

### What v17 carries

- **v16.1:** the waiting graph spaced and traced, token bars in tokens.
- **v16.2:** the vault check catches the readiness review's mechanical items, plus `factory check citations`.
- **v16.3:** invalid run requests refused at writing and auto-denied, and the console in colour.
- **v16.4:** the monitor on the phone, remembered per device.
- **v16.5:** numbered run requests.
- **v16.6:** progress words that agree, and lane lines.
- **v16.7:** trades at 150k, the ledger fixed, fresh sessions.
- **v16.8:** work never sits unread.

### What v17 adds

- **K1 · The catch-up from v16, as a test.** A toy factory on v16, shaped as the first one stands (six trades at
  `context = 150000`, settings and records as `factory apply settings` left them, the install record holding v15 and
  v16, the checkout left at v16), runs `factory apply kit v17`. v16's installer hands over to v17's; the walk is
  v16.1 … v16.8, v17; one vault letter per release; `factory verify` records v17 from v16 with the walk;
  `factory status` reads it.
  - **Fixed:** a change already in place was a count in the plan; it is now said per agent, "already as asked", and no
    window opens with nothing to do.
  - **Fixed:** a bare `factory up` started `<prefix>watch` beside a leftover v16.7 `<prefix>fresh`; it stops the old
    session first.
- **K2 · Loose ends.**
  - **One loop:** v16.7's fresh pass and v16.8's mail and open passes are `factory watch`, one tmux session
    (`<prefix>watch`), with its records in one folder, `<tools_dir>/watch/`: `fresh.jsonl` (restarts, moved from
    `<tools_dir>/fresh/`), `pokes.jsonl`, `reads.jsonl`. `[fresh]` holds the restart pass's settings, `[watch]` the
    mail and open passes'; the loop itself has none. `factory watch --once` is one turn of it: fresh, mail, open, none
    while the usage gate is shut.
  - **Health's signals in one place,** most urgent first: a part that keeps failing, stuck letters, `issues` by age,
    calls without tokens, then the vault's decision notes and citations.
  - **Every setting documented:** a test holds every default to its section of the settings page.
  - **Parked:** OPEN.md Q21, the passes waiting on a handoff note.

### Defaults taken, each reversible

- **v16.1:** `monitor.waiting_stale_days` 7; "show all" remembered per browser; one waiter's letters to the millwright
  are one edge.
- **v16.2:** every new vault rule a finding, never a failure, outside `--ready`; `factory check citations` exits 0
  with findings; the fence refuses only a new decision note without `by:` and a write that removes it.
- **v16.3:** `runs.auto_deny_invalid` true; a request is denied on its own only after 10 untouched seconds; the
  corrected name takes the fields' task and work order.
- **v16.4:** `monitor.public_host` unset; `monitor.device_days` 90; a changed lifetime counts from now.
- **v16.5:** a bare number is a request's number, never a part of an id; a request whose check failed reads `refused`.
- **v16.6:** the stage from the work package's letter; a working agent never called idle; the lane lines rebuilt with
  the board, every 10 s.
- **v16.7:** a trade's `context` 150,000 (the core agents 400,000); `fresh.enabled` true, `fresh.agents` every trade,
  `fresh.threshold` 80,000, `fresh.idle_minutes` 5; the watcher acts only on a running session.
- **v16.8:** `watch.mail_minutes = 5`, `watch.mail_pokes = 3`, `watch.open_minutes = 5`, both passes on;
  `drain.resurface_minutes = 30`; a task's open time is its note's file time; a withdrawal is two steps.
- **v17:** the watcher's records in `<tools_dir>/watch/`; Health's signals in the order above.

### Upgrading from v16

1. `git -C <kit> fetch --tags`. The installer hands over to v17's own by itself: no manual checkout.
2. `factory apply kit v17`, and `y`. The plan lists the walk, v16.1 … v16.8, v17. Trades that already hold their
   windows are each "already as asked": no window for the millwright, and the install reads itself back.
3. `factory verify` (it passes; the install is recorded).
4. `factory down`, then `factory up`: every agent with the new charters, and the watcher, `<prefix>watch` (a leftover
   `<prefix>fresh` is stopped).
5. Restart the monitor, and check: Health reads "kit v17"; the lanes carry lines; Runs show numbers.
6. Optional, for the phone: set `monitor.public_host`, run the printed `tailscale serve` command once, then Health →
   Add a device.
7. Open `factory runs` once, so v16.5 numbers the history.

**About CI:** the history check is red on `main` from v16.7's commit `4e01440` (a word the deny list's pattern 5
matches); it is not this release's, and the owner is narrowing the pattern.

## v16.8

Work never sits unread, from claude_code_dev's V16.8-BRIEF. A design session's stall log for the owner (11-06 to 11-13,
23 stalls) found the factory idle, not slow: letters sat unread while their recipients were idle, an opened task sent
no letter, a kit defect waited five days in `issues`, three code stages stopped on frozen tests that could not pass,
a withdrawn run request looked live, and no letter could be aged by eye. It answers the issues letter of 11-07 on the
pending list (K3). No agent's settings change: the hooks arrive with the kit, so there is **no `upgrades/v16.8.toml`**.
The inspector's, the trades', the orchestrator's and the millwright's charters change.

### What v16.8 is

- **K1 · No letter waits on an idle agent.** `factory watch` is the owner-side loop v16.7 began (`factory fresh --watch`
  runs the same loop); `factory up` starts it in its own tmux session, `<prefix>watch`, and a bare `factory down`
  stops it first. Every 2 minutes, while the usage gate is open:
  - **The mail pass:** an agent idle 3 minutes (no tool call, from the monitor's lanes) with a letter waiting longer
    than `watch.mail_minutes` and not poked about in that long gets one line through `fleetagent.poke`, "N letters
    waiting: <slug>", the oldest unread letter named first. Each poke is a line in `<tools_dir>/watch/pokes.jsonl`.
  - **Stuck:** after `watch.mail_pokes` unanswered pokes a letter is stuck, once: a red line on Health while it still
    waits, a letter to the vault for its digest's "Mail nobody serves", and no poke about it again.
  - **The open pass:** a task open on the board longer than `watch.open_minutes`, by its note's file time, pokes an idle
    orchestrator: "open, unclaimed: clock-t45, clock-t46".
  - **The Stop hook** surfaces a letter again when it is still waiting `drain.resurface_minutes` after it last surfaced
    it in the session; each surfacing is a line of the session's ledger, so `drain.max_surfaced` still caps them.
- **K2 · A letter's first read is recorded.** The read hook appends `{agent, letter, first_read}` to
  `<tools_dir>/watch/reads.jsonl` the first time an agent's Read, or a Bash command whose text names the file (cat,
  head, less, grep and the like), opens a letter at the top of its own mailbox. It records and allows; a record it
  cannot write changes nothing. **What a Bash read can't be recorded on:** a script, a variable or a command the hook
  does not count as printing a file (`ls` is no read). The waiting graph and Mail's "Others owe" say "unread 3h 00m"
  apart from "read, not answered 2h 00m". No agent reads or writes `reads.jsonl` or `pokes.jsonl`.
- **K3 · Pending is per test.** Under a listed requirement, a test marked existing runs and passes and the rest are
  strictly expected to fail, so an adoption order (adopted passing tests and new failing ones under one requirement)
  commits. An ID whose every test is marked existing is still refused on the list. `method/testing.md` says so.
- **K4 · `issues` is a mailbox someone sees.** Health shows its count and its oldest letter's age, amber from 2 days and
  red from 5. The digest's new fifth part lists every `issues` letter older than 2 days. Each morning the millwright
  files the kit defects waiting there to the owner as one summary letter for the kit's maintainer, never as a fix, and
  keeps a crew-rules issue to act on (the exception OPEN.md's Q14 already makes for its letters to the owner).
- **K5 · A frozen test is checked for being passable.** The tests stage's done letter carries one "passes when" line per
  new test; the orchestrator sends them with the inspection; the inspector refuses two that cannot both hold, a
  fixture against its own assertion, or setup pinned as outcome, naming the pair.
- **K6 · A run request can be withdrawn.** Its requester, and only it, moves its own waiting request into the queue's
  `withdrawn/` by a plain `mv` and appends `withdrawn: <reason>` with the Edit or Write tool; the fence's RUNS lane
  allows exactly that. A running request or one with a verdict cannot be. The console lists it among the verdicts as
  withdrawn, never as waiting, never runs or denies it, and keeps its number.
- **K7 · A time on every letter.** `**Date:** 2026-11-12 22:25 -05:00`. The protocol and every template carry the time
  with its zone; the monitor reads both forms, and a date alone is no format error; the kit's own letters (`factory`'s,
  the run console's results, the mailroom's) write it in `project.timezone`. Names keep their date alone.

### Defaults taken, each reversible

- `watch.mail_enabled = true`, `watch.open_enabled = true`, `watch.mail_minutes = 5`, `watch.mail_pokes = 3`,
  `watch.open_minutes = 5`; the mail and open passes every 2 minutes; idle is 3 minutes without a tool call.
- `drain.resurface_minutes = 30`. A ledger line written before v16.8 carries no time and is never surfaced again.
- The stuck report is a letter from the owner's mailbox to the vault, `awareness, no action`, once per letter.
- A task's open time is its note's file time: an edit to an open task's note restarts its clock.
- The first read counts only a letter at the top of the agent's own mailbox; a letter read before v16.8 shows unread
  until it is read again.
- A withdrawal is two steps, the move and then the line; between them the console shows "withdrawn" with no reason.
- The millwright's summary is written "for the kit's maintainer": no session's name goes in the kit.

### Upgrading from v16.7

1. `factory apply kit v16.8`, then `factory verify`.
2. Restart every agent and the monitor; `factory up` starts `factory watch` (a v16.7 `<prefix>fresh` session is stopped
   by a bare `factory down`).

## v16.7

Smaller windows for the trades, a ledger that counts every call, and a fresh session per task, from claude_code_dev's
V16.7-BRIEF. The owner's first three days on v16 used about 35 points of his weekly allowance; the trades' own sessions
were about 45% of it, running at 130k to 250k of context a call, mostly on mail and coordination. The trades' settings
change, so it carries **`upgrades/v16.7.toml`**; the trades' charter gains a section.

### What v16.7 is

- **K1 · Trades default to a 150,000-token window.** A trade's main session coordinates and its subagents do the heavy
  reading, so the default `context` for a trade is 150,000; the core agents (vault, orchestrator, inspector,
  millwright) stay at 400,000; an agent's own `context` in `factory.toml` still wins. `upgrades/v16.7.toml` gives each
  trade's settings the window `factory.toml` gives it; a trade that names its own is already in place.
  - **The owner's 11-09 fault, fixed:** v15.4's window turned `"500000"` into `500000`, but the settings record
    (`<tools_dir>/fleet/settings/<stem>.json`) kept the string, so setting `context = 150000` read as a hand edit and
    `factory apply settings` wrote nothing. `factory verify`, closing a window, now folds every settings file the
    window wrote into its record; a later change to `factory.toml` applies as a plain diff.
- **K2 · The ledger counts every call, and `w` is filled.**
  - **Why `w` was 0 on every row:** the live ledger never wrote it. Now each row's `w` is its weighted tokens from the
    price ratios (input 1, output 5, cache read 0.1, cache write 1.25; Opus at 5 to Sonnet's 3), marked estimated
    until the meter's fit covers its time, then fitted. A ledger made before has its `w` filled once. Efficiency's
    footer says how many rows are fitted and how many estimated; the daily CSV carries `w`, `estimated` and `no_usage`.
  - **Why rows carried calls but no tokens (11-08), reproduced on a toy session:** in the monitor's plugin, a main-loop
    request that reported no usage marked the turn's tokens as counted, so the turn's own usage was skipped and every
    request of it reached the ledger as a call with zero tokens. Now such a request is counted apart (`no_usage`),
    never as zero tokens, and Health shows "calls without tokens" per agent per day.
- **K3 · A trade starts fresh when it is idle and its context is large: `factory fresh`.** An owner-side watcher,
  never the agent and never the monitor's collector, which `factory up` starts as `factory fresh --watch` in its own
  tmux session.
  - **When:** a trade's main session is running and idle (no tool call for `fresh.idle_minutes`, 5), its context is
    over `fresh.threshold` (80,000), its inbox is empty, no subagent of it is running and no request it filed is
    running. Each condition alone blocks it.
  - **How:** one line to the session ("Write your handoff note now, then stop."), the note's change awaited for 3
    minutes, the conditions checked again (a letter that arrived cancels the restart; the note stays for next time),
    `factory restart <agent>`, and one line in `<tools_dir>/fresh/fresh.jsonl`: the agent, context before, the note's
    size and the time. A note that never changes times out with no restart, and is logged.
  - **The note:** `.factory/handoff.md` in the agent's directory, at most 150 words of in-flight reasoning, replaced
    each time, never committed (its folder ignores itself). The trades' charter: read it at startup, after the rules
    and before the inbox; write it when asked, then stop. No other agent reads it (the read hook's `HANDOFF`) or
    writes it (the fence's lanes, now held by its suite).
  - **The lanes** come from the monitor's history database, read-only: the history now keeps each lane as it stands
    (`lanes_now`). The Lanes screen marks a lane restarted fresh in the last hour ("fresh 21:52, from 184k"), and the
    ledger counts a fresh session's first tokens as `startup`, as any new session's, so Efficiency shows what restarts
    cost against what they save.
  - `factory fresh --once` runs one pass; `--dry-run` prints what it would do and changes nothing. A bare `factory down`
    stops the watcher first.

### Defaults taken, each reversible

- **A trade's `context`: 150,000** (the core agents: 400,000).
- **`[fresh]`: `enabled` true, `agents` every trade, `threshold` 80,000, `idle_minutes` 5.**
- **The watcher acts only on an agent whose tmux session is up:** after `factory down` the history still holds its
  last lane, idle and large.
- **The watcher reads the lanes from the monitor's history database,** since the collector's login token lives only in
  its memory; the history keeps each lane's state for it.
- **A search of a folder that holds a handoff note is not refused,** only the note itself: refusing it would refuse
  every search of the project.
- **A row is fitted when it lies between the first and the last meter reading the fit read;** every other row stays
  estimated.

### Upgrading from v16.6

1. **`factory apply kit v16.7`,** then **`factory verify`** (the millwright gives each trade's settings its window).
2. **Restart the trades and the monitor.**
3. **`factory up`** starts the watcher, or start it alone with **`factory fresh --watch`**.

## v16.6

Progress words that agree, and lanes that say what each agent is on, from claude_code_dev's V16.6-BRIEF: on 11-09 the
owner found the Roadmap and the Board disagreeing about one phase, the Board's summary saying "17 stuck" beside a bar
showing 1 held in red, a Roadmap estimate of "165 × 0 = 0", and Lanes that read "no active task" for nearly every agent.
**No agent's files change,** so there is **no `upgrades/v16.6.toml`**.

### What v16.6 is

- **K1 · One snapshot, one meaning per word.**
  - **Why the Roadmap lagged:** the collector already built both documents in one pass, but each screen kept its own
    copy and read it again only once a minute, so a Roadmap opened soon after its last read showed that older copy
    beside a Board read just now. Now both documents carry the build's `snapshot` stamp, the collector sends a `board`
    event when a build changes it, and each screen reads again when its copy is not the newest it has heard of: at
    once if it is shown, else when it opens.
  - **"Stuck" said one way:** the summary splits it, "12 waiting on a stale agent (parcels) · 0 in a loop", each
    agent's name a link to its lane (`#/lanes/<agent>`, a new route that marks the lane). The bar has a red segment
    for the same tasks, whatever its state: claimed, planned or held. The held segment counts the held tasks that are
    not stuck, and is never red. One key, on the Board and now the Roadmap, says which is which; "held: loop or
    stale" is gone.
  - **No rate, no estimate:** with no requirement proven since the ledger began, or a rate of 0, a phase's estimate
    reads "estimate: no figure yet (no requirement proven since the ledger began)", never 165 × 0. A requirement proven
    before the ledger's first day no longer prices one. The Efficiency headline's value reads "no figure yet" by the
    same rule. The Board shows no estimate; its "this week" line already said "no figure for this week".
- **K2 · Each lane says what its agent is on,** in a line under its name (on the phone too), built from what the
  collector already reads, most specific first:
  - **The task and its work order:** `clock-t4 · job-12 · tests`, the task linked to its Board row. The task is a
    trade's, the orchestrator's or the vault's active task (the Efficiency source's spans); the inspector's is the
    task of its newest conformance note on a task not done. The order is the task's newest on the board; the stage
    comes from the work package that released it.
  - **The activity:** the ledger's activity for the agent's last active minute, with how long it has run ("writing
    tests for 6 min").
  - **With no task:** the oldest letter waiting in its inbox ("answering `wo-7-tests-ready` from orchestrator"); else
    its newest run request still waiting ("waiting on R-57"); else, idle or offline, "idle since 21:40".
  - **A subagent** shows its parent's task line with its own activity.
  - **Only IDs, words and times:** no path, file or argument reaches it, and the session's own task list shows as before.
  - The collector carries it as `on` on the snapshot's agents and their `agent` events. `serve_sample.py --scenario
    lanes` shows it.

### Defaults taken, each reversible

- **The stage comes from the work package's letter,** "Asking for: a work package: the tests stage" or "the code
  stage", since the board holds no stage.
- **The inspector's "open readings" are its conformance notes on tasks not yet done,** the newest by its time.
- **A working agent is never called idle:** with nothing else to show, its line is its activity.
- **The bar's line adds "· N stuck" only when there are any;** with none it reads as before.
- **The held segment is amber when the goal's first hold is on you,** grey otherwise.
- **The lines are rebuilt with the board** (every 10 s); with `--no-board` there are none.

### Upgrading from v16.5

1. **`factory apply kit v16.6`,** then **`factory verify`.**
2. **Restart the monitor.**

## v16.5

Every run request has a number, from claude_code_dev's V16.5-BRIEF: the owner wants to say which requests to run or
deny, tell a design session what he has done, and name them in letters, none of which a 60-character file name allows.
A charter line arrives with the kit checkout and no agent's settings change, so there is **no `upgrades/v16.5.toml`**.

### What v16.5 is

- **K1 · A number for every request, `R-57`, given once and never reused,** even after a denial. Counted from 1 for
  each factory, no padding, so it can be said aloud.
  - **Given at first sight:** the first owner-side reader to see a request gives it the next number: `factory runs`
    and the console, `factory run`, `factory deny`, and v16.3's auto-denial. (The brief's "dispatcher's poll" does not
    exist: the dispatcher has no poll of the queue, as v16.3 found; the monitor reads the numbers and never gives one.)
  - **The record** is `<tools_dir>/fleet/run-numbers.jsonl`, mode 0600, one line a request (number, id, first seen,
    batch), written under `fcntl.flock`: eight processes racing for one new request give it one number. No agent
    writes it: tools_dir is in no lane, and the fence's suite holds it.
  - **One request, one number:** a rewritten request keeps its number; a refiled one is a new file under a new id and
    gets a new number. **`refiles:`** (`refiles: R-57`), a new optional field, names its predecessor; the console and `factory run`
    show it.
  - **The backfill:** on its first run, every request already in the queue, `running/` or `handled/` is numbered,
    oldest first, by its first verdict's time, else its file's. After that it numbers only what is new: idempotent.
- **K2 · Numbers wherever a request is named:**
  - **The console:** each row leads with its number after its position (the `1-9` keys still pick positions), a batch
    row lists its numbers (`BATCH clock-g1-close  R-57, R-58  2 requests`), the verdicts pane leads with them.
  - **Commands take a number wherever they take an id:** `factory run 57` or `R-57`, `factory deny R-57 "<reason>"`,
    and a new `factory runs show 57` (the request, its state, its verdict, its result letters' names). A number not
    in the record is refused ("no request R-57"); one already run or denied says its verdict. The full id still works.
  - **`factory runs list`:** one line a request, `R-57  waiting|running|run|denied|refused  <batch>  <id>`, newest
    first, with `--state` and `--batch`, to paste to a design session.
  - **`runs --list` (`factory runs --list`) leads each row with its number,** in place of v13's row positions: a position beside
    commands that take numbers would invite the mistake v13 refused numbers to prevent.
  - **Letters:** the result letter's subject leads with the number (`R-57 run: exit 0`, `R-58 denied: <reason>`), and
    so does its first line; the verdict file in `handled/` records it (`**Number:**`) and the letters' names.
  - **The monitor** shows the number on the run-queue panel's waiting and handled rows, and its copied commands use it.
  - **The mail protocol:** a run request is named `R-57` once it has one, as a decision is `D-0042` and a task its ID;
    the trades' charter and the run-request page say so in one line. Neither the monitor nor the mailroom reads such a
    reference into anything else.

### Defaults taken, each reversible

- **A bare number is a request's number, and only that:** never a part of an id (v13's reason: it would match dates
  and work orders).
- **A request that is not run or denied (its check failed) reads `refused`** in `factory runs list`.
- **The protocol was trimmed by a few words** to stay under its cap.

### Upgrading from v16.4

1. **`factory apply kit v16.5`,** then **`factory verify`.**
2. **Open `factory runs` once,** so the backfill numbers the history.
3. **Restart the trades,** so they read the new line in their charter.

## v16.4

The monitor on your phone, at a fixed private address, remembered per device, from claude_code_dev's V16.4-BRIEF: the
owner asked to view the dashboard from his phone, by "a better avenue than a randomly generated link", and to log each
device in once ("an infinite key so I dont have to relog my devices"). **No agent's files change,** so there is no
`upgrades/v16.4.toml`. It closes OPEN.md's Q6, Tailscale in front of the collector, as Q6 framed it.

### What v16.4 is

- **`monitor.public_host`, unset by default:** one more host the collector answers (with no port, or `:443`), and its
  `https://` origin for the Handled route and the device actions. A cookie set on a request that came through it is
  `Secure`: Tailscale Serve sends `X-Forwarded-Proto: https`, believed only on a request whose Host is the public host.
  The collector still binds 127.0.0.1 only. Unset, hosts and origins are exactly as before.
- **Remembered devices.** A login no longer puts the token in the cookie: it makes a device, a random 32-byte secret
  in the cookie (`HttpOnly; SameSite=Strict; Path=/; Max-Age`, and `Secure` as above), and only the secret's SHA-256
  kept, with a name (the form's, or the browser's family), when it was made and last seen, in
  `<tools_dir>/monitor/devices.json`, mode 0600. A restart reads the file, so a device stays logged in; the file is
  read again when it changes, so a revoke from the terminal reaches a running monitor. The start-up token still logs
  in, for the first device and as the way back.
- **A lifetime per device:** 30 days, 90 days, 1 year or never, chosen when it is added (the login form and Add a
  device), changed from Health's list; `monitor.device_days` (90, or `"never"`) is the default, a whole number from 1
  to 3650 or `"never"`, else `factory.toml` refuses. A device past its expiry is dropped. One that never expires has a
  400-day cookie, the most browsers keep, renewed on each visit.
- **Pairing codes:** Health → Add a device shows an 8-character code (Crockford base32: no I, L, O or U), valid 5
  minutes, once, carrying the lifetime chosen; the login page takes it in place of the token. 5 wrong codes void it;
  over 20 wrong tokens and codes a minute, every login answers 429 for a minute.
- **Revoking:** Health lists the devices (name, made, last seen, expiry, this one marked) with Revoke; `factory
  monitor devices` prints the same list and `factory monitor devices --revoke <name|id|all>` revokes from the
  terminal with the monitor stopped. The revoked device's next request answers 401.
- **The fences:** no agent writes the devices file (tools_dir is in no lane) or reads it: the read hook's new
  `OWNER_FILE` holds every agent's read tools, a search of a folder that holds it, and a command that names it.
- **Setup, printed, never run:** with `monitor.public_host` set, `factory-monitor.sh` prints after the login line the
  one command the owner runs once, `tailscale serve --bg --https=443 http://127.0.0.1:<port>`, and that HTTPS and
  MagicDNS must be on in his tailnet and the phone needs the Tailscale app signed in to the same tailnet. The kit never
  runs `tailscale`. `monitor/README.md` has the four steps, "On your phone".
- **The login page is a form now:** the link's token (or a pairing code), the device's name and its lifetime; a
  token pasted into a tab already on `/login` is read too. Screenshots: `docs/build/screens/v16.4/`.

### Defaults taken, each reversible

- **`monitor.public_host` unset; `monitor.device_days` 90.**
- **A changed lifetime counts from now,** not from when the device was made.
- **Last seen is written at most once a minute** per device.
- **The device actions take the public host's origin as well as localhost's;** a missing `Origin` (curl) is let
  through, as the Handled route does.

### Upgrading from v16.3

1. **`factory apply kit v16.4`,** then **`factory verify`.**
2. **Set `monitor.public_host`** in `factory.toml` (the server's tailnet name).
3. **Restart the monitor.**
4. **Run the printed `tailscale serve` command once.**
5. **On the desktop, Health → Add a device.**
6. **On the phone, open the address and enter the code.**

## v16.3

The run console you can look at, and invalid requests that deny themselves, from claude_code_dev's V16.3-BRIEF: the
owner opened `factory runs` and found both of a trade's requests invalid (the file said `wo:`, the name carried
none), with Deny and a reason to type the only thing he could do, on a screen whose selected row was a bright block.
A charter line arrives with the kit checkout and no agent's settings change, so there is **no `upgrades/v16.3.toml`**.

### What v16.3 is

- **K1 · An invalid request is refused when it is written, and denied with its fix if it gets through:**
  - **Every one of fleetruns' 36 invalid cases carries a fix sentence.** For a name that disagrees with `task:` or
    `wo:`, the fix is the corrected name, built with `mailnames.build` from the request's own date, sender and slug
    and its fields' task and work order ("Refile the same body as `<name>`."); a case with no mechanical fix says
    what to change, in words.
  - **The fence:** a run request filed with the Write tool is judged by fleetruns' own validation, on its content and
    the name it is written under, and an invalid one is refused with the problem and its fix, so the trade corrects
    it in the same turn. One the fence cannot judge is refused. **A Bash write cannot be judged on its content:** it
    passes, and the trades' charter and `method/how-the-factory-works.md` say so in one line.
  - **In the queue:** an invalid request is denied on its own when the console's poll or `factory runs --list` reads
    it, with "invalid: <problem>. <fix>", through `fleetruns.deny`, so its result letter reaches the requester as any
    denial's. It is logged as `factory deny (auto)`, its verdict says `By: <owner> (auto)`, and the console marks it
    `auto` among the last verdicts. The dispatcher has no poll of the queue, and the monitor writes nothing, so those
    two are the readers that deny.
  - **`runs.auto_deny_invalid`, on by default.** Off, the console keeps the request and the Deny prompt opens
    pre-filled with the same reason; Enter files it. Either way the owner never types a reason for an invalid request.
  - **Never automatic for a valid request,** for any reason. A request that changed after it was opened stays as
    before: nothing runs, and the owner reopens it.
- **K2 · `factory runs` in colour,** on the terminal's own background. At 256 colours: titles bold purple, a batch's
  name purple and its count warm grey, `new` purple, `invalid:` and its reason red with the request's name in the
  ordinary colour, an auto-denial warm grey and marked `auto`, `ROOT` and `sudo` bold red, the focused button on
  purple with light text and the others warm grey, warnings red, the footer warm grey. **The selected row is a warm
  dark-grey band across the width with a purple bar in its first column, never reverse video.** At 8 colours, purple
  is magenta and red is red, and the selected row keeps its bar, with bold. With no colour, or `NO_COLOR` set, the
  look is exactly the one before. Screenshots: `docs/build/screens/v16.3/`.

### Defaults taken, each reversible

- **`runs.auto_deny_invalid` true.**
- **A request is denied on its own only once it has been untouched for 10 seconds,** so one still being written is
  never denied half-written.
- **The corrected name takes the fields' task and work order,** not the name's: the file is what its writer meant.
- **An auto-denial's mark sits ahead of its verdict,** so a narrow screen still shows it.
- **The selected row's bar is left out** in a locale that cannot write it.

### Upgrading from v16.2

1. **`factory apply kit v16.3`,** then **`factory verify`.**
2. **Restart the trades,** so they read the new line in their charter.

## v16.2

The vault check catches the readiness review's mechanical items before the review, from claude_code_dev's
V16.2-BRIEF and a design session's finding: clearing a goal's readiness review by hand found eleven items, and four
were mechanical (decision notes with no `by:`, owner's calls with no `approved::`, interface pages that were not
contracts, sections linking open questions). They surfaced at the last gate instead of when the notes were written.
The charters arrive with the kit checkout and no agent's settings change, so there is **no `upgrades/v16.2.toml`**.

**Why the check "reported clean":** the everyday `factory check vault` checked none of these (cause 2): on a toy
vault shaped like the project's it says "the vault passes". `--ready` did not say clean, but it reads only the
sections the goal's tasks build (cause 1), so a goal with no tasks yet reported "the goal has no tasks" and nothing
else.

### What v16.2 is

- **K1 · `by:` on every decision note, with a marked default:**
  - **`decision.by`:** the everyday check finds a note in `Decisions/` (any folder) with no non-empty `by:`.
  - **The marked default is `by: vault` with `by_default: true`,** written only where the note's body names no one, so
    the vault can backfill the old notes as the owner asked. The rule accepts it; a `by_default: true` with any other
    `by:` is a finding. A defaulted note never needs `approved::`, which stays for `by: owner`.
  - **The template, `agents/vault/templates/decision.md`,** carries `by:` and says when each value applies: `owner`,
    `vault`, a design session's or an agent's stem. The vault's charter and `method/working-with-the-owner.md` say
    the rule.
  - **The fence (`DECISION_BY`):** the vault's Write of a new decision note with no `by:` in its front matter is
    refused, naming the template; so is a Write or an Edit that removes `by:`, and one the fence cannot apply. An old
    note without `by:` is still edited (the backfill is the vault's). **A Bash write cannot be judged on its
    content:** it passes, and the vault's charter carries the rule.
  - **Health counts them:** the decision notes, those by the marked default and those with no `by:`, so a default
    stays visible and never reads as who decided.
- **K2 · `--ready` reads every section the review lists:** its sections are the goal's tasks' `builds:` and every
  section its readiness review links, as a checkbox item or as an item under a heading that starts "Sections" ("the
  goal builds", "leans on"). A section the goal reads but does not build is held to the same test (`by:`,
  `approved::`, `contracts::`, open questions). `## Misses` is not the goal's list.
- **K3 · Contracts and question links, every day,** as findings:
  - **`interface.contract`:** a page in `Specs/Interfaces/` without sections headed Shapes, Examples and Failure
    behaviour, each with a body (the readiness test's own).
  - **`section.question`:** a spec section linking an open question; the question links the section instead.
  - **`section.contracts`:** a section outside `Specs/Interfaces/` linking an interface page its `contracts::` does
    not name.
- **K4 · `factory check citations`:** every crew repository's tracked files (`git ls-files`; an untracked file is
  never read, a link never followed) are read for citations of the vault. A path into the vault, a section number
  (`§3`), a link to a heading, and a page or block that no longer exists are findings; `[[Page#^block]]` is the one
  accepted form. **The inspector runs it with its readings** and tells the vault each new one; **Health shows the
  count.** The vault never runs it: the read hook keeps it from the crews' code.

### Defaults taken, each reversible

- **Every new rule is a finding,** reported and never failing, as v15.2's: the everyday check still exits 0, so a
  vault mid-backfill is not red. `--ready` still fails on them.
- **A bare `[[Page]]` in a repository is accepted** when the page exists: it names a page, which a move keeps. In
  code, a `[[...]]` with no `#` is not read as a citation (`a[[i]]`).
- **A path into the vault** is the vault's own folder, or `Specs/`, `Decisions/`, `Questions/`, `Board/Goals/`,
  `Board/Tasks/` or `Conformance/` to a `.md` that is no tracked file of the repository itself.
- **`factory check citations` exits 0** with or without findings; 2 only for its usage or unreadable settings.
- **The fence refuses only a new note without `by:` and a write that removes it,** never an edit to an old note that
  has none.

### Upgrading from v16.1

1. **`factory apply kit v16.2`,** then **`factory verify`.**
2. **Restart the vault, the inspector and the monitor,** so the vault and the inspector read their new lines and
   Health gets the counts.
3. **The vault backfills `by:`,** under the owner's instruction: claude_code_dev sends it the letter.

## v16.1

The waiting graph you can read, and token bars that show how much, from claude_code_dev's V16.1-BRIEF: the owner's
first morning on v16 found two of the monitor's panels hard to use. **No agent's files change,** so there is no
`upgrades/v16.1.toml`.

### What v16.1 is

- **K1 · "Who is waiting on whom", spaced:**
  - **Each row is as tall as its edges need,** 56 px or 20 px an edge, whichever is more, so a waiter's labels stay
    18 px apart and never reach the next row; the owers' rows grow the same way. Labels never overlap a node or
    another label, at any width the page allows.
  - **Old letters behind a toggle:** an edge whose oldest letter is older than `monitor.waiting_stale_days` is hidden
    by default; the header says how many letters are hidden ("· 52 older than 7 days hidden") and holds a "show all"
    toggle, remembered in the browser. With everything hidden the panel says so in one line. The phone list follows.
  - **The millwright is an agent:** the collector leaves it out of the fleet's sections, so the page never knew it, and
    its mailbox, `issues`, and its name were drawn as design sessions. The snapshot's factory block now names the
    agents outside the sections with their mailbox; an ower named `issues` or `millwright` is the millwright, drawn
    once.
- **K3 · Trace one agent's lines** (the owner: "when I highlight someone it traces their lines"):
  - **Pointing at a node** (a waiter or an ower) keeps its edges, their labels and the nodes at their other ends at
    full strength, its edges a little thicker; everything else dims to a fifth. Pointing at one edge, or its label,
    keeps that edge and its two ends.
  - **A click or a tap pins it,** so the pointer can move along a wire to its label or its oldest letter's link; the
    same node again, empty space or Escape clears it, and another node moves it. Every node is focusable: focus
    highlights, Enter pins.
  - **The header reads the traced node's totals** ("orchestrator · waiting on 3 · owed by 1 · 28 letters · oldest 5d
    10h"); edges the old-letters toggle hides stay hidden, and the line says how many of its letters are ("· 3 older
    hidden").
  - **The phone list:** tapping a name keeps the rows that touch it, with "show everyone".
- **K2 · "Where the tokens went": how much, and on what:**
  - **Each bar's height is the day's weighted tokens,** on one scale for the span shown, with a y axis of round ticks
    (`1.5M`); the segments are the day's activities.
  - **A line in words** above the chart: "Today so far: 1.2M tokens · 4% building (code, tests, review) · busiest:
    spec", and the same line for the day under the pointer. Today's bar says "so far" under its day and in its hover;
    the hover lists each activity's tokens and share, largest first.
  - **The legend lists only the activities present** in the span, in stacking order.
  - **The colours are told apart:** spec yellow, mail magenta, rework the one red, other a neutral grey; checked
    against each theme's surface, with the light theme's own steps.

### Defaults taken, each reversible

- **`monitor.waiting_stale_days` 7:** an edge older than that is hidden until "show all".
- **"Show all" is remembered per browser,** not per factory; a pinned trace is not remembered.
- **One waiter's letters to the millwright, by mailbox or by name, are one edge,** its oldest letter's age.
- **A narrow screen scrolls the bars inside their box,** opened at today.

### Upgrading from v16

1. **`factory apply kit v16.1`.**
2. **`factory verify`.**
3. **Restart the monitor** (its collector), so the page gets the factory block with the millwright and the setting.

## v16

**v16: the release ELIOT installs, carrying v15.1 to v15.4.** A brief is a point release; the release the owner
installs in a factory is the next whole version, carrying the point releases since its last install (the owner,
2026-11-05). From claude_code_dev's V16-BRIEF. v16 adds no feature of its own, and there is **no `upgrades/v16.toml`**:
v15.4's manifest carries the one settings change.

### What v16 carries

- **v15.1:** the Efficiency source survives a real board.
- **v15.2:** the vault layout (a folder per goal), Handled on the dashboard, the millwright's commit of its rules edit
  and its run requests, and every agent's letters read in the protocol's header block or YAML front matter.
- **v15.3:** the record of installs, `<tools_dir>/fleet/installs.jsonl`, so every screen shows the installed release.
- **v15.4:** the Routes matrices on the Mail screen, and every agent's context window as a number Claude Code takes.

### What v16 adds

- **An older installer never judges a newer release's manifest.** `factory apply kit vN` ran from the checkout as it
  stood, so the release a factory was on validated the manifests of the releases it installed, and refused one that
  used a check new in its own release (v15's installer refuses v15.4's `settings_value`). Now, when the checkout is not
  at vN, the run hands over to vN's own installer: vN is exported from its tag to a temporary folder and its
  `fleet-apply` runs with the same arguments, the real checkout named, and a marker against a second hand-over. The
  plan says so in one line, and the run log says "handed over". Every check still runs before anything changes: the
  checkout moves only once vN's code has passed its checks and the owner has said yes. A downgrade runs the target's
  code too; a target whose installer predates the hand-over (before v16) is installed by the running code, as before.
- **This does not help the install of v16 itself,** because the code that runs is the factory's own (v15.4 or older):
  hence step 2 below, once.

### Defaults taken, each reversible

- **`monitor.handled` on** (v15.2): the dashboard's Handled moves the owner's letter to his `handled/`.
- **`monitor.working_day_files` 20** (v15.4): a working day, for Health and the Routes panel.
- **`settled::` marks a settled question** (v15.2), naming its decision.
- **Goal folders are named by goal ID** (v15.2), not by phase.
- **The record's backfilled first line** (v15.3): the release a factory starts from, dated from the vault's note for it
  or the day of the install, marked `backfilled`; v16's own line follows it, with the walk.

### Upgrading from v15

1. `git -C <kit> fetch --tags`.
2. **Once, for a factory on v15.4 or older:** `git -C <kit> checkout --detach v16`, so v16's installer reads v15.4's
   manifest. It is safe: the fence a factory runs is pinned in `tools_dir`, not read from the checkout, and `apply`
   checks out v16 itself a moment later.
3. **`factory apply kit v16`,** and `y`. The plan lists the walk (v15.1, v15.2, v15.3, v15.4, v16) and an update window
   for the millwright: each agent's `autoCompactWindow`, as a number. The record's first line, the release the
   factory starts from, is written now, marked backfilled.
4. **Wait for the millwright's install report** in the owner's mailbox, then **`factory verify`**. It reads the windows
   back, closes the window, and writes v16's line in `installs.jsonl`, with the walk. A factory made before v14 shows
   its settings as `no record`: reported, not a failure.
5. **Restart every agent** (`factory restart`), so the windows apply and the vault, the inspector and the millwright
   load their new charters.
6. **Restart the monitor's collector:** Handled, the Routes panel and the record of installs. Check that Health reads
   "kit v16", and that the lanes read "/ 400k" (or "/ 500k").
7. **Send the vault and the inspector the reorganization prompt** (from claude_code_dev). The vault proposes its spec
   areas as a decision for the owner before it moves `Specs/`. Until each folder is moved, `factory check vault` lists
   its notes as `layout.ungrouped`, a finding and not a failure.

## v15.4

Who writes to whom, by factory version, on the monitor; and the context window every agent was given now applies,
from claude_code_dev's V15.4-BRIEF. **Every agent's `.claude/settings.json` changes,** so this release carries
`upgrades/v15.4.toml`, and every agent needs a restart to pick it up.

### What v15.4 is

- **K1 · `GET /api/routes?period=<release>|current`:** the letter files filed under one release, sender by mailbox.
  - **Counted:** by the stem in the file name (old stems through the agents' `aliases`; any sender that is no agent,
    not the owner and no retired agent counts in one `design` row) and the mailbox filed in, outstanding and
    `handled/` together. A retired mailbox in `_frozen/` counts; the run queue does not; a package counts once, by its
    cover letter. No letter is opened.
  - **Periods:** one per release installed, from v15.3's record of installs, and before it from the vault's
    `factory:` lines, as the timeline reads them; `current` runs from the last install to now. Each carries its start,
    end and hours, its working days (whole days in it with at least `monitor.working_day_files` letter files) and its
    total.
  - **Counts and stems only:** no subject, no slug, no path.
- **K2 · A Routes panel on the Mail screen,** under the inbox: two matrices side by side, each with a dropdown of
  periods; the left defaults to the version before the current one, the right to current.
  - **Cells** are letters per working day, coloured on one scale shared by both, so they compare by eye; hovering
    shows the raw count.
  - **A period with no whole working day yet** (current, just after an install) shows raw counts and "so far, N hours",
    never a per-day figure.
  - **Below each matrix:** letters per working day, the share filed to the owner, the busiest route. At phone width the
    two stack.
- **K3 · The context window every agent was given never applied.** Since v10 every rendered settings file carried
  `"autoCompactWindow": "400000"`, a string; Claude Code takes the setting only as an integer from 100000 to 1000000
  and ignores any other value without a word, so every session ran on the model's own 1M window (the monitor's
  "/ 1.0M").
  - **A settings template's string that is exactly `{{context}}` renders as an integer.** Text around it, or any other
    placeholder, renders as before.
  - **`factory.toml` refuses a `context`** that is not a whole number from 100000 to 1000000, naming the agent;
    `factory new --context` the same.
  - **`factory verify` reads every agent's rendered `autoCompactWindow` back** and fails on one that is not such an
    integer.
  - **`upgrades/v15.4.toml`** names every agent type, with a new check, `settings_value` (a settings key's JSON value
    and its type, so `"400000"` is not `400000`), and a `{context}` placeholder: the millwright sets each agent's window
    as a number inside the update window.
  - **The monitor's meter is unchanged:** once the setting applies, the engine names a compaction window, and the lanes
    show "/ 400k" on their own.

### Defaults taken, each reversible

- **The working-day rule is `monitor.working_day_files`** (default 20), the setting Health already reads for the
  audit's rule; the brief's `monitor.working_day_min` would have been a second setting for the same number.
- **Old stems come from each agent's `aliases`** in `factory.toml`, where the kit keeps them.
- **A per-working-day figure counts the letters of whole working days only;** the raw count, on hover, counts every
  letter in the period. The install's own day is whole for neither period.
- **A retired agent is its own row and column,** never a design session.
- **The same release installed twice** is `<release>@<day>` the second time.
- **A `context` given as a string is refused,** as one outside the range is.

### Upgrading from v15.3

1. `git -C <kit> fetch --tags`, then **`factory apply kit v15.4`**: the update window lists every agent's
   `.claude/settings.json`, and the millwright sets each `autoCompactWindow` to the agent's context as a number.
2. **`factory verify`** when it reports: it reads every window back.
3. **Restart every agent** (`factory restart`), so each session takes its window, and **restart the monitor's
   collector**, so the Routes panel is served.

## v15.3

The dashboard shows the release installed, from the install itself, from claude_code_dev's V15.3-BRIEF. Until now
every screen learned the factory's release from the `factory:` lines of the vault's decision notes, which the vault
may move, rename or never write. **No agent's files change,** so there is no `upgrades/v15.3.toml`.

### What v15.3 is

- **K1 · The installer keeps a record of every install:** `<tools_dir>/fleet/installs.jsonl`, one JSON line per
  install: the time, the factory's day, the release before, the release installed, the releases its walk applied in
  order, the tag's commit, and whether it was a `--downgrade`.
  - **Appended only once a read-back passes:** `factory verify` closing the update window, or, when no window opens,
    the same read-back `factory apply kit` now runs itself before it says installed. A failed install, one stopped
    before `verify`, or a `verify` that fails writes no line; the next `verify` that passes writes it.
  - **The file is the owner's,** in `tools_dir`: the write fence's rules on `tools_dir` already refuse it to every
    agent, by any tool, the millwright in an open window included (now tested).
  - **Backfill:** a factory with no record gets one line, from `factory.toml`'s `kit_release` and `applied.json`,
    marked `backfilled`, dated from the vault's decision note for that release (`dated: note`) or now (`dated: now`).
    `factory apply kit` backfills the release it starts from; `factory verify` backfills only with no window open.
  - **`factory status`** prints `installed vN on <day>` from the record, and its `kit vM · latest vN · K behind` line
    reads the record too.
- **K2 · Every screen takes the version from the record:** Health's kit line, the Roadmap's release badges, History's
  and Efficiency's release ticks, Efficiency's per-release figures and the base measures' release in force.
  - **One tick per install, labelled with the release installed** (a whole version, for example `v16`). Its hover
    lists the point releases the walk carried, each with its line from the kit checkout's `CHANGELOG.md`.
  - **The decision notes are descriptions only:** a note whose `factory:` line names an installed release gives it its
    name, kind and moves; the record's day wins. A note naming a release never installed is drawn nowhere, and Health
    lists it as "a note for a release not installed".
  - **Releases before the record** (v1 to v8, and v9 to v15.2 in a factory that installed them earlier) still come
    from the decision notes, drawn as before. A factory with no record reads the notes alone.

### Defaults taken, each reversible

- **Backfill on:** the first run writes the backfilled line; nothing else ever edits the record.
- **Notes as descriptions only** where the record speaks; before it, the notes as before.
- **An install with no window reads itself back** before it says installed, so its line is written at once.
- **The hover's lines come from the kit checkout's `CHANGELOG.md`,** the file as checked out, not each tag's.
- **The point releases carried** are the walk's releases before the one installed; a downgrade carries none.

### Upgrading from v15.2

1. `git -C <kit> fetch --tags`, then **`factory apply kit v15.3`**, then **`factory verify`**. v15.2's installer runs
   the apply, so it leaves nothing pending: the `verify`, v15.3's, writes the first line, backfilled from v15.3 and
   `applied.json`, and every install after it writes its own.
2. **Restart the monitor's collector,** so the screens read the record.

## v15.2

A vault you can browse, and the first v15 night's faults, from claude_code_dev's V15.2-BRIEF. **The vault's, the
inspector's and the millwright's charters change; no agent's settings do,** so there is no `upgrades/v15.2.toml`:
the charters are imported from the kit, read at each agent's next start.

### What v15.2 is

- **K1 · `method/vault-layout.md`, the vault's folders, for a person browsing them in Obsidian.** At most one level
  of folders: `Board/Tasks/<goal>/`, `Conformance/<goal>/`, `Questions/<goal>/` (or `Later/`), `Decisions/<goal>/`
  (or `Before phases/`), `Specs/<Area>/`; goals stay flat. A note is filed once and never moves, but for a question a
  goal takes from `Later/`, by `git mv`. Links by name, never by path. A settled question carries a `settled::` line
  naming its decision. The vault's and the inspector's charters, and `spec-system.md`, cite the page.
- **K2 · Every reader follows the layout, and the flat one during the move.**
  - **`factory check vault`:** a board note by its ID, flat or in its goal's folder. New failures: `layout.folder` (a
    folder the layout has no place for, or a second level), `layout.goal` (a task or conformance note under another
    goal), `layout.decision-goal` (a decision under a goal that started after it was first committed, from git),
    `board.duplicate`. New findings, reported but never failing: `layout.ungrouped` (a note not moved yet) and
    `layout.path-link`. `--ready` finds the goal's open questions in `Questions/<goal>/`.
  - **The monitor:** the board source, Health (vault chores; decision notes in every folder under `Decisions/`) and
    the efficiency records read a note flat or one folder deep. The board's history and the notes' history follow a
    `git mv`, so a task's states and a requirement's proven day survive the move, and the conformance history is
    read from `Conformance/`'s own repository (v15 read it from the vault's, which ignores it).
  - **The fences:** `READY` gates a board note at any depth below `Board/`; the vault may file one by `git mv` (same
    name, onto no note), the move alone: any other write to the note in the same command is judged as any Bash
    write, and refused. A move onto the board from outside it, a rename, or over another note stays gated.
    `CONFORMANCE` already covered every folder below `Conformance/`. The millwright's list of vault pages
    (`spec-system.md`) names `Questions/` with its folders; no hook narrows its reading.
- **K3 · The millwright commits its own rules edit, in one form:** `git -C <repo> commit -m "<message>" --
  CLAUDE.md`, alone, the message plain text. v15's fence let every form through when the command ran only git, and
  refused one that ran anything else, such as a message built with `$(cat <<EOF ...)`: likely the first night's
  refusal. Any other git write the millwright makes in a crew repository is refused (`RULES_UPKEEP`, naming the form).
- **K4 · Handled works from the dashboard.** `POST /api/mail/{id}/handled` moves the owner's letter, and its package
  folder, to his `handled/`, as the mailroom's `handled()` does: 404 outside his mailbox, 409 `already handled`.
  `monitor.handled`, on by default; false gives the old 403.
- **K5 · A letter's header block, from every agent.** The Mail screen reads a letter written with YAML front matter;
  Health counts letters not in the protocol's block per day and lists them by sender; the drain shows an agent that
  filed one today the template path, once per letter. A new template, `mail/templates/install-report.md`, which the
  millwright's charter names with `issue.md`.
- **K6 · The millwright may file a run request,** `batch: fix` only, with `letter:` naming the `issues` letter the
  job came from, by the Write tool (the fence reads the request's text there); no task or work order. The console
  lists the letter in the task column; the result letter goes to `issues`. Its charter says when, one line each.

### Defaults taken, each reversible

- **A settled question carries `settled:: [[D-nnnn ...]]`;** one without it is open, and an open question in a
  goal's folder holds that goal's readiness check (a decision for the owner, in `OPEN.md`).
- **Goal folders are named by goal ID,** not by phase (the brief's question for the owner).
- **A decision's day is its first commit in the vault,** following moves; one never committed is not checked.
- **A `check:: vault` line names paths:** the move rewrites it in the same commit (said in the layout page).
- **Un-handling a letter from the dashboard is refused** (400): the mailroom files a letter one way.
- **`monitor.handled` is read by the collector itself,** as v15's retention settings; `factory-monitor.sh` needs no
  change, and `--enable-handled` still turns it on.
- **A run request the millwright files by Bash is refused:** the fence cannot read its batch there.

### Upgrading from v15.1

1. `git -C <kit> fetch --tags`, then **`factory apply kit v15.2`**, then `factory verify`.
2. **Restart the vault, the inspector and the millwright** (`factory restart`), so each reads its charter, and
   restart the monitor's collector, so `monitor.handled` takes effect.
3. **Send the vault and the inspector the reorganization prompt** (claude_code_dev has it). The vault proposes its
   spec areas as a decision for the owner before it moves `Specs/`; the inspector moves `Conformance/` in its own
   repository.
4. Until each folder is moved, `factory check vault` lists its notes as `layout.ungrouped`: findings, not failures.

## v15.1

The Efficiency source survives a real board, from claude_code_dev's V15.1-BRIEF: a fix release, no new behaviour.
**No agent's own files change** and no charter changes, so there is no `upgrades/v15.1.toml`; restart the monitor's
collector.

### What broke, and why

The first factory to take v15 logged a `TypeError` on every Efficiency poll (`'<' not supported between instances of
'NoneType' and 'float'`), at `spans.sort()` in `efficiency_records.read`, and as `board failed: TypeError` on every
board pass, since `poll_board` polled the Efficiency source after the board. `GET /api/efficiency` failed, the
Efficiency tab showed nothing, the Roadmap's estimates were empty, and the ledger lost each row's task and rework.

Each agent's active task is a list of `(start, end, task)` spans, `end` None while a span is open, and the list was
sorted with no key: two spans with the same start were then ordered by their ends, and None cannot be compared with a
time. A real board makes such spans every day: the vault claims several tasks in one commit, so the orchestrator's
spans share a start, and two letters stamped the same minute do the same for a trade's or the inspector's. The tests
had given every span a time of its own.

### What v15.1 changes

- **The spans are sorted by a key that cannot fail:** start, then end (an open span after every closed one), then
  task. A span whose start is unknown is dropped and counted (`spans_dropped`), never guessed. The other sorts,
  `min` and `max` in `efficiency_records.py`, `efficiency.py`, `base_measures.py` and the ledger's
  (`history_store.py`) were read for the same fault: none of the rest can meet a None (the meter's readings are
  `NOT NULL`; the requirement, goal, rerun and acceptance lists hold times and IDs only; the mistakes already sort by a
  key that guards one).
- **One poll's failure no longer takes the other down.** `poll_board` polls the board and the Efficiency source
  apart; a failure is logged under the part that broke, by type only: `efficiency failed: TypeError`, never
  `board failed`.
- **Health names a part that keeps failing,** first on the screen: `efficiency: failing since 2026-11-05 14:02,
  TypeError`, from its first failure, the type only, read when Health is served, not at its nightly compute. It
  clears when the part answers again.
- **A test from a board shaped like the real one:** three tasks claimed in one commit (one still claimed, two proposed
  done at different times) and two work packages to one trade stamped the same minute; red on v15 with the owner's
  `TypeError`, and now `read()` returns, the orchestrator's tokens land on its tasks, and `GET /api/efficiency` answers
  200.

### Upgrading from v15

1. `git -C <kit> fetch --tags`, then **`factory apply kit v15.1`**, then `factory verify`.
2. **Restart the monitor's collector.** No agent restarts: nothing they load changes.

## v15

Token efficiency, from claude_code_dev's V15-BRIEF: the weekly limit is the factory's scarce resource, and the owner
wants one screen that says how much finished work a week buys, where tokens are wasted, whether an upgrade made the
factory cheaper per unit of work, and whether each agent needs its model. **No agent's own files change** and no
charter changes, so there is no `upgrades/v15.toml`; the monitor's plugin is loaded from the kit, so **restart every
agent** to load protocol v1.4.

### What v15 is

- **K1 · Weighted tokens.** The plugin sends `tokens.cache_read` and `tokens.cache_write` apart from input
  (**protocol v1.4**; v1.3 folded them into input), and the main loop's tokens after each request. A weighted token is
  each kind times `monitor.token_weights` (input 1, output 5, cache read 0.1, cache write 1.25) times the model's
  `monitor.model_weights`; weights are applied when a figure is computed, never stored. The collector fits weekly-limit
  points per million weighted tokens to the meter, with r² and the number of readings, and the **residual** (the
  meter less the fleet's share) is its own slice, outside the fleet, never spread over the agents.
- **K2 · Activities.** Inside the session the plugin maps each tool call to one category (`tool.activity`: mail, spec,
  code, tests, review, setup, orientation, startup, other) from the tool and where it lands, using the folders
  `factory up` passes in `FACTORY_ACTIVITY_PATHS`; only the category is sent. Tokens go to the call before them;
  a turn's orientation becomes its edit's; `rework` replaces the activity of a task's tokens after its first rework
  event.
- **K3 · Tokens per requirement proven,** and per task done beside it, per agent and per trade subagent (each with
  the model it ran on), this week and last, per phase and per kit release. A requirement proven counts once, on its
  task's done day, to the agent whose task it was. **The vault, the orchestrator and the inspector serve every task,
  so they are measured against the whole fleet's requirements and tasks done** (their tokens per requirement, weekly
  series and before-and-after; the vault's own chores among them, counted once), and the screen says so.
- **K4 · Mistakes and rework,** counted from the records: tests rejected, done not accepted, run failed, run denied,
  corrections, reverts; design sessions' corrections and the kit's `review:` fixes on their own row.
- **K5 · The Efficiency screen,** a tab after History, from `GET /api/efficiency`: the headline, where the tokens went
  by day, the agents (sortable; a trade opens to its subagents), model changes and trials, startup, outside the fleet.
- **K6 · Choosing models.** `agents.<stem>.subagent_models = { review = "haiku" }` sets a trade's subagent's model
  (`factory apply settings` writes the definition's one line; `factory verify` checks it). `factory trial
  <agent>[.<subagent>] <model> <days>` switches one model for a fixed time, asking first, recorded in
  `<tools_dir>/fleet/trials.json`; the next `up`, `restart` or `status` after its end reverts it; `factory trial end
  ... keep|revert`. factory.toml is never edited.
- **K7 · What a phase will cost:** the Roadmap's planned card reads an estimate (its requirements × the last four weeks'
  tokens per requirement, a range from the weekly spread, a share of the week, weeks at the recent rate); a working
  goal's for those left; a goal with no tasks, not broken down yet.
- **K8 · Base measures.** The ledger keeps the plugin's stream whole (per agent or subagent, minute, model, activity
  and task: each kind of token unweighted, calls by tool name, session starts: only on a hello the plugin marks
  `start`, so a collector restart is none), never pruned by the history's
  retention (`monitor.ledger_retention_days`, 0: kept). `base_days` keeps a daily count of what the records hold
  (K8's whole list: requirements at each day's end and as changes that day, from the vault's history; goals; work
  orders by stage; the inspector's tests accepted and merges rerun; mail words; the kit's release and days on it),
  filled back on the first start. `GET /api/ledger`, `GET /api/base` and a daily CSV in `<tools_dir>/monitor/export/`
  serve a design session. **History is kept**: `monitor.history_retention_days`, default 0, everything; Health shows
  the database's size and its growth.
- **K9 · A timeline:** phases as bands and kit releases, trials and model changes as ticks on History and Efficiency;
  History gains **4 weeks** and **All** at daily bins.

### Defaults taken, each reversible

- **The weights:** `token_weights` the API's price ratios (input 1, output 5, cache read 0.1, cache write 1.25);
  `model_weights` unchanged (Opus 5, Sonnet 3, Haiku 1).
- **The fit** is Δ points = slope × weighted tokens + rate × hours over consecutive meter readings in one week, the rate
  taking the steady use outside the fleet; at least 8 readings, else the screen says how many it has.
- **Activities:** a read of a folder that holds a repository is orientation; a command is tests, setup, mail or spec by
  its words, else other; mail stays mail for the inspector and the review subagent.
- **Records:** done not accepted from the board's history (proposed done -> open); parked and resumed is held ->
  claimed; a sender neither on the roster nor the owner is a design session; work orders issued are the work
  packages sent.
- **A model change's** before and after split at its day; under 10 requirements proven on a side, `not enough to judge
  yet`.
- **The retentions** are read from factory.toml by the collector itself (the flag still wins); 0 keeps everything.
- **A trial's keep** leaves the files on the trial's model and names the line for factory.toml; verify reports the
  difference until the owner adds it.

### What is approximate

Said on the screen, one line each: tokens go to the call before them; a turn's orientation counts as its edit's;
rework starts at a task's first rework event; tests rejected is read from the inspector's letter, whose words say so (a
fixed verdict line would change its charter); an agent's active task runs from the work package or inspection it
received to its next letter about that task (the orchestrator's from a task's claim to the task proposed done, from the
board's history); the meter covers the whole account, so the residual is outside the fleet.
In `base_days`: merges rerun is one per commit the inspector first read conformance rows at (a ruling on a task proposed
done writes rows at a commit too); a work order reported done is the trade's first letter about the task back after its
code stage; mail words come from each letter's size (bytes / 6.3), as Health counts them, so no letter is opened.

### Upgrading from v14.2

1. `git -C <kit> fetch --tags`, then **`factory apply kit v15`** (v14.2 reads the name), then `factory verify`.
2. **Restart every agent** (`factory restart`), so each loads the plugin's protocol v1.4 and `FACTORY_ACTIVITY_PATHS`.
3. **Restart the monitor's collector:** the ledger starts, copying the history's usage it still holds (weighted only),
   and `base_days` fills back as far as the records reach. History now keeps everything; set
   `monitor.history_retention_days` to a number of days to prune it.
4. Read the Efficiency tab; the fit needs about a day of meter readings before it gives a share of the week.

## v14.2

Point releases, and two monitor fixes, from claude_code_dev's V14.2-BRIEF: only what the owner added after v14's
brief went out. **No agent's own files change** and no charter changes, so there is no `upgrades/v14.2.toml`;
`method/spec-system.md` gains the goal's `phase:` line, which the vault reads at its next restart.

### What v14.2 is

- **K1 · Point releases, `vN.M`.** A release is `vN` or `vN.M`, each part 1 to 4 digits; `v14.`, `v14.2.1` and `14.2`
  are refused. The order is numeric by part, v14 < v14.2 < v14.10 < v15, everywhere a release is read or compared:
  `factory apply kit v14.2` and `factory verify`, the catch-up walk (from v13 to v14.2 it walks v14, then v14.2), how
  far behind, `upgrades/vN.M.toml`, the CHANGELOG's table (a test holds it newest first by release), the vault's
  `factory: v14.2 | ...` line, and the monitor's Health and Roadmap upgrade rows (one day's releases in release
  order; Health labels a release by its name). The vault's letter for v14.2 is
  `...-factory-upgrade-v14-2.md`: a letter's file name has no dot; its subject and its `factory:` line keep it.
- **K2 · The Roadmap labels phases.** A goal may carry `phase:` in its front matter, a number, `0.5` allowed
  (`spec-system.md`); `factory check vault` refuses anything else (`board.malformed`). The Roadmap's card reads
  `PHASE <n> · <title>`, the ID small and muted beside it; a goal without `phase:` reads as before. The line
  `NOW · PHASE i OF n` uses the current goal's `phase:`, of the highest `phase:` on the line, and so does the
  Board's summary.
- **K2 · History's This week.** Since reset becomes This week: the whole week, `week_start` to `reset_at`, on a fixed
  axis with a day label from the reset day to the next, so the rest of the week shows and its bins after now are
  empty (the collector ends a segment still open at now). The dashed pace line runs 0 at `week_start` to
  `target_pct` at `reset_at`; the projection, from now's reading to `reset_at` at the week's average rate so far
  (the projects N% at reset figure), is a second dashed line in the used line's colour, its end value labelled. A
  now marker, labelled; the ahead/behind bracket unchanged; ‹ and › step a whole week within the kept history.

### Defaults taken, each reversible

- **`v14.0` is a release,** after v14 and before v14.2; parts are compared as numbers, so `v14.02` is v14.2's place.
- **A phase is a whole number up to three digits, or one decimal place** (`0.5`, `2.5`), kept as written. Two goals
  may share a phase.
- **`PHASE i OF n` with phases:** i is the current goal's `phase:`, n the highest `phase:` on the line (0.5, 1, 2, 3
  ends `PHASE 3 OF 3`); when the current goal has none, i is its place on the line and n the number of goals, as
  before. The Board's `phase i of n` follows the same rule.
- **The projection shows only while following live in the current week;** past 100% it is drawn to the top and
  labelled with its real value. A past week has none.
- **The span keeps its key, `reset`,** so a page that remembered Since reset opens This week.

### Upgrading from v14

1. **Fetch, then `git -C <kit> checkout v14.2`:** v14's own `fleet-apply` knows only whole releases and refuses the
   name `v14.2`, so the checkout moves first and the apply runs v14.2's code.
2. **`factory apply kit v14.2`.** Nothing opens an update window: no agent's files change.
3. **`factory verify`.**
4. **Restart the monitor's collector** (and reload the page) for the Roadmap's phases and History's This week.
5. **`factory restart` the vault** when it suits, so it reads `phase:` in `spec-system.md`; a goal without `phase:`
   reads as before, so nothing needs it.

## v14

The owner designs, the factory builds, from claude_code_dev's V14-BRIEF: in the first day after sign-off the owner
got about a dozen decision letters, most of them reversible calls with a sensible default, and a stream of small run
requests. His direction: *"design, not implementation questions."* **Agents' files change** (the millwright's
settings), so there is an `upgrades/v14.toml`; the charters and method pages change too, and agents read those at
their next restart.

### What v14 is

- **K1 · `method/foundations.md`:** the eight rules no change may break (the owner decides; no agent widens its own
  permissions or edits its own rules; enforcement fails closed; done means proven; the owner's data stays his; one
  place per fact; the kit is generic; every change is recorded and reversible). The millwright judges every job
  against it; the vault tests a question against rule 1. Drafted from the brief, for the owner's wording.
- **K3 · `method/working-with-the-owner.md`:** design is finished before a goal opens, and the build asks nothing.
  - **A section is ready when** every requirement is testable or checkable, every contract it names
    (`contracts::` on its state line) exists in `Specs/Interfaces/` with sections headed `Shapes`, `Examples` and
    `Failure behaviour`, no open question is linked from it, every owner's decision (`by: owner` on the decision note)
    is recorded on it as `approved::`, and its goal states its setup (`setup::`).
  - **The readiness review,** `Design/<goal> readiness review.md`, lists every section and contract as a checkbox;
    the open ones are the agenda for one design session; the owner's sign-off is `reviewed::` in the goal's note.
  - **`factory check vault --ready <goal>`** reports the review's open items and every section or contract that is
    not ready (rules `ready.*`; the vault may run it), and **the write fence refuses the vault's edit that opens the
    goal or one of its tasks while it reports anything** (rule `READY`; board notes are written with the Write and
    Edit tools so the fence can read the state).
  - **One letter a day to the owner: the vault's digest,** `YYYY-MM-DD-vault-daily-digest.md`, in four parts. The
    fence refuses a second vault letter to the owner the same day unless it asks `an emergency` (rule `OWNER_MAIL`),
    and the mailroom refuses it for a vault that signs there. **No agent but the vault writes to the owner;** the drain
    nudges any other that does toward the vault.
  - **Three new stems:** `a rules edit` and `a fix in the kit`, to `issues` only; `an emergency`, the vault's alone, to
    the owner. The protocol has ten.
- **K2 · The millwright keeps the rules current.** It is a standing session whose inbox is the factory's `issues`
  mailbox, one letter one job. Its fourth job, rules upkeep: an edit no agent would behave differently after
  (a re-pointed citation, an obsolete ID, a broken path, a release version) it makes itself, one commit per
  repository, with a reply and a line for the vault's digest; a change of meaning goes to the vault; one that touches
  a foundation, a charter or the kit is refused. **The fence lets it write a crew repository's `CLAUDE.md` below the
  first import line, with the Write and Edit tools, and nothing else new** (rule `RULES_UPKEEP`). The harness proof
  is `docs/build/HARNESS-V14-K2.md`: Claude Code made the edit and the commit; the fence refused the import line.
- **K4 · Setup in two batches per goal.** A goal states its setup in a `setup::` block (`spec-system.md`), checked by
  `factory check vault`. Every run request names its `batch:` (`<goal>-open`, `<goal>-close`, or `fix` for a fault
  fix). The console shows each batch as a row; opening it shows every request in it verbatim, and one press runs
  them in order, stopping at the first failure; root and sudo still ask on their own. A `kind: reinstall` request
  runs its `check:` first and runs nothing if it fails. A block whose last line reports `$?` is refused; a trailing
  `|| true` is flagged.
- **K5 · Settings follow `factory.toml`.** The kit records each agent's settings as it writes them
  (`<tools_dir>/fleet/settings/<stem>.json`). `factory verify` reports every agent whose settings differ from what
  `factory.toml` gives today, as a diff; `factory apply settings` brings them into line, showing each diff and asking
  first. A hand edit `factory.toml` doesn't explain is reported, never overwritten.
- **K6 · Catching up across several releases.** `factory apply kit vN` walks every tagged release since the factory's
  own, in order: their manifests merged into one update window (the later release wins on a path, and the plan
  says what it left out), one letter to the vault per release, a record of how far a stopped run got, and verify
  reading back the merged list. Going backwards needs `--downgrade` and applies only vN, saying what it does not
  undo. `factory status` and the monitor's Health show `kit vM · latest vN · K behind`, with each missed release's
  line, from the kit checkout's tags.
- **The fence:** `READY`, `OWNER_MAIL` and `RULES_UPKEEP` are new; the millwright's own mailbox is `issues`. The
  scanner is unchanged, so its pin is too. The read hook lets the vault run `factory check vault --ready <goal>`.

### What changes for each agent type

- **The vault** keeps the board's gate: it writes a goal's readiness review before the goal opens and opens it only
  when `--ready` passes (the fence holds it to that); it takes reversible calls itself, writing the decision note
  (`by: vault`), and lists them in one daily digest, its only letter to the owner but an emergency; drift and anything
  only the owner decides go into the next readiness review or the digest, not a letter of their own.
- **The orchestrator** sends a refusal and anything for the owner to the vault, and names an agent needing a restart
  to the vault; a stale line of its rules is `a rules edit` to `issues`.
- **A trade** files every run request in a batch (`<goal>-open` when its goal opens, `<goal>-close` when its tasks are
  done, `fix` for a fault), never a comments-only change on its own, never a block ending on `$?`; a question for
  the owner, a disclosure or anything irreversible goes to the vault; a stale line of its rules, or a classifier-denied
  `CLAUDE.md` diff, is `a rules edit`.
- **The inspector** files its owner-run tests in the goal's close batch; anything for the owner goes to the vault.
- **The millwright** is a standing session (`factory up` starts it with the rest), poked by every letter in `issues`;
  its fourth job is rules upkeep; its kit fault reports ask `a fix in the kit`; it never touches GitHub.

### Defaults taken, each reversible

- **The foundations' wording** is the brief's draft, for the owner to rewrite.
- **The `issues` mailbox is the factory's own,** `<mail folder>/issues/`, the inbox of its one millwright (a second
  millwright is a settings error; no agent may be named `issues`); `mail.issues_project` is unchanged.
- **The vault's one letter a day is the write fence's rule,** since the vault files letters with the Write tool, not
  through the mailroom: a letter to the owner in the vault's own name, dated today (the project's time zone), by the
  Write tool only; the mailroom applies the same rule to a vault that signs there.
- **The digest** asks `awareness, no action`, and none is sent on a day with nothing in any part.
- **Exceptions to "no agent but the vault writes to the owner":** run requests, the millwright's report of an install
  the owner started, and an agent's letter that its import did not resolve. The drain does not nudge the vault, the
  millwright or the owner.
- **The readiness formats:** `contracts::` on a section's state line; an interface page's `Shapes`, `Examples` and
  `Failure behaviour` sections, none empty; `by:` on every decision note a section links or that links it (none is
  not ready); `approved:: [[D-nnnn ...]]` lines in the section; review items as `- [ ]`/`- [x]` checkboxes; misses as
  plain items under `## Misses`; `reviewed:: <date>` below the goal's heading; `--ready` also requires the goal's
  `after:` phase accomplished.
- **The gate is the fence's:** a goal written to `working` from anything else, or a task to `open` from `planned` or
  new, runs `fleetcheck.ready` with the note as the write leaves it, from the kit checkout (`--kit`, or the fence's own
  kit), not the pin; a write the fence cannot apply is refused; the vault writes board notes only with Write and Edit.
- **The `setup::` block:** `- environment: <repository>`, `- unit: <name> · <repository>`, `- crontab: <block> ·
  <repository>`, `- promotion: <ENV> · <repository>`; `setup:: none` when there is nothing.
- **Run requests:** a batch's goal part is any board goal ID; the kinds are `environment`, `install`, `reinstall`,
  `test` and `other`; `check:` only on a reinstall; `exit $?` as the last line is allowed; `|| :` is flagged with
  `|| true`; an invalid request keeps the batch its file names, so its batch cannot run without it.
- **The console:** a refused, failed or not-confirmed request stops its batch; a batch is denied request by request;
  the plain `factory runs` list and `--list` are unchanged.
- **Rules upkeep:** crew repositories only (a trade's directory or the repositories in it); a component's
  `CLAUDE.md` with no import line is all below it but gains none; the millwright's `git` writes in a crew repository
  are allowed for its commit; its own `a rules edit` waits for the kit.
- **The standing millwright:** a bare `factory up` starts it; when it runs, `factory apply` files the install job as
  a letter in `issues` and pokes it.
- **Settings:** the record's place; verify warns and never fails on settings (the orchestrator may edit other agents'
  settings); apply writes a whole file from the template, never a merge; with no record, `--yes` is not an answer.
- **Catching up:** the walk comes from the checkout's tags; a factory with no `kit_release` applies only the target;
  `<tools_dir>/fleet/catch-up.json` and `applied.json` are the records; `FACTORY_TEST_FAIL_LETTER` is the tests' way
  to stop a run between two letters.
- **v14's kind is `mail`,** as it changes who writes to the owner and how often.

### Upgrading from v13

1. **Run or deny every request in the queue first** (`factory runs`): a request without `batch:` is refused from v14.
2. **In `factory.toml`:** remove `poke = false` from the millwright's table if it has one; keep one millwright; name
   no agent `issues`.
3. **`factory apply kit v14`.** It pins v14's hooks (the new fence rules), opens the update window for the
   millwright's three settings changes and gives it the job. (`factory apply settings` before it brings them in
   instead, and then no window opens.) The walk across releases is v14's own code: a factory at v12 applies v13
   first, or runs v14's checkout.
4. **`factory init --yes`** makes the `issues/` mailbox with its `handled/` where it is missing; it overwrites nothing.
5. **`factory verify`**, then **`factory apply settings`**: a factory made before v14 has no record of what the kit
   wrote, so every diff is shown and asked.
6. **`factory restart`** every agent, so each reads its new charter and the method pages, and `factory up` starts the
   millwright standing. **Its directory must have been trusted once** in an interactive session: an untrusted
   workspace ignores its settings' directories and allow rules (`docs/build/HARNESS-V14-K2.md`).
7. **Before the next goal opens,** the vault writes its readiness review, the owner signs it off (`reviewed::`), and
   the goal states its `setup::`; a goal already working is not gated. Restart the monitor's collector for Health's
   `behind` line.

## v13

The run console you drive with the arrow keys, from claude_code_dev's V13-BRIEF: the first factory's trades file real
run requests now, and the owner asked for "a bash shell dedicated to this, updating, an interactive command line
interface". **No agent's own files change,** so there is no `upgrades/v13.toml` and `factory apply kit v13` opens no
window: the inspector's charter gains a phrase for the bare `check:: vault`, and a charter is a kit page the agent
imports, read again when it restarts.

### What v13 is

- **`factory runs` on a terminal opens the console** (`bin/fleetconsole.py`, standard library `curses`). When stdin and
  stdout are both terminals and no `--list` is given; otherwise it prints the list as before. It refuses inside an
  agent session, as every owner's command does.
  - **The list:** one row per request, numbered in the queue's order: the number, the task, the sender, `ROOT` (or
    `sudo` when the block calls sudo) and the purpose, cut to the screen. An invalid request shows `invalid:` and the
    reason, and can only be denied.
  - **It stays live:** it polls the queue every 2 s and redraws; the selection follows its request by id; a request
    that arrives while it is open is marked `new` until selected, and the bell rings once for it.
  - **Keys:** Up/Down or `j`/`k`, `1`–`9`, Enter, `d`, `h` (the last ten verdicts), `q` or Esc. A footer names them and
    shows the last action's result.
- **The preview** shows the request exactly as `factory run` shows it (`fleetruns.preview_lines`: the file through
  `visible()`, the fingerprint, the warnings, who it runs as and where), scrolling with Up/Down and PgUp/PgDn, with
  three buttons, Back, Run and Deny. A request that runs as root, as another user, or calls sudo asks once more:
  Back / `Run as root` (`Run as <user>`, `Run, with sudo`). If the file changes while it is open, only Back is offered.
- **One way to run a request.** `run_body` is split into `fleetruns.entries`, `fleetruns.preview_lines`,
  `fleetruns.execute` (the second read and fingerprint check, the run, the log, the output, `handled/`, the letter) and
  `fleetruns.deny`; `factory run`, `factory deny` and the console all call them. Run leaves the full screen and runs in the ordinary terminal, so sudo
  can ask for a password, the output scrolls and Ctrl-C interrupts as before; it prints `exit N; log ...` and waits for
  Enter. Each run and denial from the console goes to the run log as `factory run` and `factory deny` do.
- **A request runs once** (the review of #4). `fleetruns.execute` and `fleetruns.deny` first claim the request by one
  rename into the queue's `running/`, then read the claimed copy for the fingerprint check; `close()` moves it from
  there to `handled/`. A second run or a denial, from another console or another terminal, finds nothing to take and
  refuses ("already being run or denied; nothing ran"). A changed file or Ctrl-C puts it back in the queue. The
  console and `factory runs --list` show a request in `running/` as `running since …`; the vault check counts a hold on
  one as live. Agents cannot write there (the fence's RUNS rule).
- **The monitor's mod loads by default** (the review of #4, found live on the first converted factory). With the
  monitor on and `launcher.plugin_dirs` left out, `factory up` now loads `<kit>/monitor/mod`, as
  `docs/build/factory.toml.md` always said; the code gave none, so every agent read "no heartbeat" while weekly usage,
  read from the meter, still looked right. An explicit `plugin_dirs = []` still loads none, and with the monitor off
  nothing is loaded. `factory verify` warns when the monitor is on and no `plugin_dirs` entry is the kit's mod.
- **A bare `check:: vault` is the whole vault** (the review of #4, from the first factory's `issues` mailbox): a goal
  can now state "the whole vault passes the vault check" as a requirement, proven by `factory check vault` with no
  path. `check:: vault · <path> · ...` is unchanged, and so is the inspector's rule. This supersedes v12's note (K4)
  that a check with no path is malformed: a bare `check:: vault` now names the whole vault, and a `check::` of another
  kind is still malformed.
- **Short ids.** `factory run` and `factory deny` take any part of an id that names exactly one request (`builders`,
  `clock-t2`); several are refused with the matches listed, none is refused. The prompt still shows the full id and
  the file.
- **`factory runs --list`** numbers its rows, for reading.
- **Found on the way:** the console parsed a request again before running it, so a file changed after the preview and
  changed back before the second read would have run bytes never shown; it now runs only when the bytes it parsed carry
  the fingerprint that was shown. Ctrl-C on the list ended in a traceback; it now closes the console. From the review
  of #4: an error that is not a refusal (an `OSError` from a letter or the output file) left the console as a
  traceback with no run-log line; it is now shown and logged as `error: …`, and the console goes on. The verdicts pane
  read every verdict in `handled/` on every poll; it now reads the newest ten, by `lstat`, and only while it is open.

### Defaults taken, each reversible

From the brief: the console polls every 2 s; the bell is on, once per new request; the focus starts on Back, in the
preview and in the second confirmation; root, another user and sudo ask once more; short ids are accepted. From the
build, each logged in `docs/build/PROGRESS.md`:

- **A number is not an id:** a part made only of digits is refused ("a number is not an id"), since the rows of
  `factory runs --list` renumber and a number would match dates and work orders.
- **The plain list is unchanged:** off a terminal, `factory runs` prints today's lines byte for byte; only
  `factory runs --list` adds the numbers.
- **The second confirmation's labels:** `Run as root`, `Run as <user>`, and `Run, with sudo` for a block that calls
  sudo as the owner.
- **Esc in a request** goes back to the list; in the reason line it cancels; on the list it quits.
- **When the selected request goes,** the selection moves to the row that took its place, or the last one.
- **The console's own text is plain ASCII** (a request already is, through `visible()`), so it draws the same in any
  locale.
- **A request a crash leaves in `running/`** (the console or `factory run` killed mid-run) stays there, listed as
  `running since …`; nothing runs or denies it from there, and `factory run` names it. To run it again,
  move it back into the queue by hand; to drop it, move it into `handled/`. Nothing does either by itself, since only
  the owner knows whether the block finished.
- **The plain list** (`factory runs` off a terminal) leaves out requests in `running/`, so it stays v12's, line for
  line; `factory runs --list` shows them.
- **`launcher.plugin_dirs` left out** means `["<kit>/monitor/mod"]` while the monitor is on, `[]` while it is off;
  set it to `[]` to load none with the monitor on.
- **The run log** gets one line for each run and each denial from the console, as `factory run` and `factory deny`,
  besides the line for `factory runs` itself.

### Upgrading from v12

1. **`git -C <kit> checkout v13`, then `factory apply kit v13`.** It sends the vault a letter with v13's `factory:`
   line, to keep as a decision note. No manifest, so no window and no millwright.
2. **Restart the inspector**, so it reads its charter's phrase for a bare `check:: vault`.
3. **If `launcher.plugin_dirs` was left out, `factory restart`** the agents: they now start with the monitor's mod,
   and the monitor sees their heartbeats. `factory verify` warns while no entry is the kit's mod.
4. The console is the owner's command: run `factory runs` in a terminal of its own.

What every factory sees: the inspector proves a bare `check:: vault` on the whole vault, and agents carry the mod
when the setting is left out; for the owner, `factory runs` opens the console, and
`factory runs --list` prints the list.

## v12

One read-only command that checks a vault against `method/spec-system.md`, so a vault chore is proven, not judged by
reading: the inspector runs it to prove one, the vault before reporting one, the owner any time. From claude_code_dev's
V12-BRIEF. The first conversion rebuilds its vault in the kit's layout as chores; v12 is what proves them. No
`upgrades/v12.toml`: no agent's own files change (the charters are kit pages they import), so `factory apply kit v12`
opens no window.

### What v12 is

- **`factory check vault [path ...] [--json]`** (`bin/fleetcheck.py`). With no path, the whole vault; with paths, the
  failures in those notes only, the whole vault still read so their links resolve. One line a failure,
  `path:line: rule: what was found`; `--json` gives the same as a document. exit 0 when everything passes, 1 when
  anything fails, 2 when the settings cannot be read, a path lies outside the vault, or the usage is wrong. It reads the
  vault, the names of the files in the mail folder and the settings; it writes nothing and keeps no run log. It checks:
  - **layout**: `Home.md`, `Rules.md`, `Components.md`, `Glossary.md` and the kit's folders exist; nothing else at the
    top but the roots folder, `.git`, `.obsidian`, `.gitignore`, and the vault agent's own `CLAUDE.md` and `.claude`;
    no folder in `Specs/` but `Interfaces/`, none in `Questions/`;
  - **spec pages**: `type` and `tags`; no `status`, `version` or `source`; a `state::` line directly under every `##`
    heading, ending in a block ID; a pending section's callout names a task on the board, a planned or built one has
    none; a built section's `tasks::` are on the board and done;
  - **block IDs** unique across the vault;
  - **board notes**: each reads as the monitor reads it, with the monitor's reasons; requirement IDs are the note's plus
    `-r<n>`, each on one sentence; `builds` names sections that exist, and a chore has none; `goal`, `waits_for`,
    `replaces`, `after` and `spec` resolve; no `after:` loop; at most one goal working or ready for review;
  - **decisions** named `D-<nnnn> <Title>`, four digits as `spec-system.md` now says, with `type: decision`,
    **questions** with `type: question`;
  - **links**: every wikilink resolves, to a note by title and `#^block` to a block on it; none into `Design/` from
    outside it; a task's `holds:` link names a letter or run request in the mail folder;
  - **caps**: capcheck's, through `capcheck.check(records=...)`; capcheck's own output is unchanged.
- **One parser** (`bin/vaultnotes.py`, standard library only). The parsing the monitor's board source did (front
  matter, links, IDs, goals, tasks, `state::` lines, conformance, the folder walk) moved there unchanged; the collector
  and the check both import it, so a note is never read two ways.
- **`check:: vault`.** A vault chore's requirement names the check in place of a test, `check:: vault · <path> · ...`
  under it. `method/spec-system.md` says so beside `run:: owner`; the inspector's charter says to run
  `factory check vault <paths>` and write the row as for a test, `passing` or `failing`, with the vault's commit; the
  vault's charter says to report a vault chore done only when it passes. The board serves each requirement's `check`,
  and the page shows its row like any other. The pytest plugin is untouched: it never reads the board.
- **The vault does its own chores** (the owner's call of 2026-11-01, on the review of #3). A task with
  `component: vault` changes only the vault, so it has no code to ground and nothing for the orchestrator to
  dispatch. The vault claims it (`open` to `claimed`) and logs the claim; when `factory check vault` passes on its
  paths, it sends the inspector `an inspection`, as the orchestrator does for a trade's task, and the inspector
  rules. The orchestrator never claims one. `mail/PROTOCOL.md`'s stem table, the three charters and
  `spec-system.md` say so (`spec-system.md` stays at 1,998 words by cutting lines another page carries). Health's
  wrong-sender figure allows the vault's `an inspection` only when the letter's task is a `component: vault` task on
  the board, read through `bin/vaultnotes.py`; for any other it is still counted. The Board gives such a task the
  vault as its owner, and no orchestrator.
- **The vault may run it** (the owner's call, 2026-10-31). The read hook lets the vault run `factory check vault`, as
  `factory` or the kit's own `bin/factory`, and no other `factory` command, every path inside the vault.
- **Fixed, older than v12: the vault ran its commands by a path.** The scanner gave a command by its base name, so
  `Specs/cat`, `./ls` or `/bin/ls` passed the vault's allowed list as `cat` and `ls`; the vault could copy a shell
  under an allowed name (`cp` keeps the mode) and run a script with it. The scanner now records the command word as
  written, and the read hook refuses a vault command run by a path, but the kit's own `bin/factory`: the vault runs
  its commands by name. The scanner changed, so its pin moved: `3b6ca4945d64091e` to `13d283324d9527f8`.
- **Fixed, older than v12: a FIFO in the vault hung capcheck** (the review of #3), and so the vault's pre-commit hook
  and the vault check: `words()` used a plain `open()`, which also followed a note linked out of the vault to count
  its words. capcheck now reads a page as `vaultnotes.read_note` does (never through a link, never waiting, a regular
  file only) and names anything else `unreadable`, which fails the cap check.

### Defaults taken, each reversible

From the owner on 2026-10-31: the vault runs the check, through the read hook; a `holds:` link resolves to a file of
that name in the mail folder, by name only, and one in a `handled/` folder is a stale hold. From the brief: `check::
vault` is a requirement kind; a built section whose task isn't done is a failure; an unknown top-level folder is a
failure; the check is not run on every vault commit. From the build, each logged in `docs/build/PROGRESS.md`:

- **The parser** lives in `bin/`, beside `fleetruns.py`, which the collector already imports.
- **The layout.** The vault agent's directory is the vault by default, so its `CLAUDE.md` and `.claude` sit at the top
  and are allowed when it is; so are `vault.rules_page`, `may_do_page` and `index_page` when they name a page there. A
  layout failure is at line 0.
- **Spec pages.** A pending section is checked as built for its `tasks::`, since `spec-system.md` calls it a built
  section with a change on the way; a built or pending section that names no task fails.
- **Board notes.** A task with no `builds` fails: a task with no section behind it is a chore. A requirement is one
  sentence when it ends in `.`, `?` or `!` with no sentence break inside; every top-level item under
  `## Requirements` is a requirement line. A check's paths are separated by ` · `; a `check::` of another kind, or
  with no path, is malformed, and the monitor names that task too.
- **Links.** A link to a heading, not a block ID, fails (`spec-system.md`: links point at block IDs). A title that
  names two notes fails, except a board ID: `Conformance/<id>.md` takes its task's or goal's name by design, so the
  board note is the one named. Text in code (fences and spans) is not read as links, headings or block IDs.
- **Paths.** A relative path is the vault's, wherever the command is run. A path that is no note fails
  (`note.missing`). What was found is written out as the run console writes a field, and cut at 120 characters.

### Upgrading from v11

1. **`factory.toml`.** If it sets `fence.bash_scan_sha256_prefix`, change it to `13d283324d9527f8` or remove it: the
   fence and the read hook refuse a scanner that does not match its pin.
2. **`git -C <kit> checkout v12`, then `factory apply kit v12`.** It pins v12's hooks (the read hook, the scanner) and
   sends the vault a letter with v12's `factory:` line, to keep as a decision note. No manifest, so no window and no
   millwright.
3. **Restart the vault, the orchestrator and the inspector**, so they load the new lines: the vault claims a
   `component: vault` chore and asks the inspector for its verdict once the check passes; the orchestrator never
   claims one; the inspector runs the check for a `check:: vault` requirement.
4. **Restart the monitor** (`tools/factory-monitor.sh`), so the board reads through `bin/vaultnotes.py`.

What every factory sees:

- `factory check vault` in `factory help`. A vault written before the kit's layout fails it, page by page: that is the
  conversion's list of chores.
- The vault's commands run by name: one it ran by a path is refused.

## v11

The monitor brought up to draft 3, before any project converts onto the kit (the first conversion runs on v11), from
claude_code_dev's V11-BRIEF and the approved Projects and Roadmap design of 10-18. Where they disagreed about data, the
kit's `method/spec-system.md` won; about the look, the 10-18 design. No `upgrades/v11.toml`: no agent's own files
change (their charters are kit pages they import), so `factory apply kit v11` opens no window.

### What v11 is

- **The records the screens read** (the owner, 2026-10-30). `method/spec-system.md` fixes three formats:
  - **The conformance record.** One note per task, `Conformance/<task>.md`, with `type: conformance`, `task` and
    `accepted:`, and one row per requirement, `| Requirement | Test | Result | Commit |`. The result is `passing`,
    `failing`, `pending`, `owner run` or `replaced by <ids>`. The inspector writes every row as it stands at each
    merge, `failing` or `passing`, so a break clears when its test passes again; and a goal's own requirements get the
    same note, `Conformance/<goal>.md`, when it checks the phase. Its charter says so.
  - **A goal's dates.** `started:` when it goes working and `accomplished:` when the owner signs it off; the vault's
    charter says so.
  - **A factory upgrade is a decision note** with a `factory:` line. `factory apply kit vN` sends the vault that line in
    a letter (`a vault update`) for each new release, with the title and kind from the release's CHANGELOG row. The
    route is the build's choice, not the owner's: a factory made at v10 may never open a window, so the millwright
    cannot carry it; it means the owner's command writes into the vault's mailbox as the owner and pokes its session.
  - The pending list's rules move to `method/testing.md`, to keep the spec page under its cap.
- **The Board** (`#/board`), in the look of the 10-18 Projects screen.
  - The summary line, and the amber `READY FOR YOUR SIGN-OFF` banner while the phase awaits the owner.
  - The current phase's card: the 14 px bar, the % and the week's change.
  - Its tasks in rank order. Each row has its edge and hold boxes in its first hold's colour, and opens to its
    requirements, results, commits, sections and `replaces:`.
  - Holds: an owed letter to the owner, a run request, the sign-off, a loop, a stale agent, an owed letter to an agent
    or a design session, `waits_for`. A requirement failing after its task was done shows red until it passes again.
- **The Roadmap** (`#/roadmap`): every phase on one spine.
  - Accomplished by the day signed off, with the factory upgrades among them as version badges.
  - The Now line, then the current phase with the Board's own bar and first hold.
  - The planned phases along `after:`.
  - Each phase opens to its spec coverage.
- **The run queue.** While requests wait, a panel on the Board lists them.
  - Opening one reads `GET /api/runs/<id>` and shows it as `factory run <id>` does, every unusual character written out.
  - It offers `factory run <id>` and `factory deny <id> "<reason>"` to copy. Nothing on the page changes state.
  - The page's port of `visible()` and the console's are tested against the same cases, `tests/visible-cases.json`.
- **The collector** serves `GET /api/board`, `GET /api/roadmap` and `GET /api/runs/<id>` (`collector/board_source.py`).
  - It reads the vault's `Board/`, the `state::` lines of `Specs/`, `Conformance/` and `vault.decisions`.
  - It reads the run queue through the console's own parser, and owed letters by file name.
  - It keeps a daily count per goal in the history store (`goal_days`, schema 5).
  - A malformed note is named, never fatal. `--no-board` turns it off.
- **Health and Mail for v10.**
  - Upgrades come from the Decisions notes' `factory:` lines, with the page `vault.decision_log` names merged in only when
    it is set.
  - No vault page is read at a default path any more: the old Decision Log and Moved Paths paths are gone.
  - "Work released by the orchestrator" is gone; v10 makes it true by rule.
  - "Task ID in filename" takes its headline tile and joins the conventions.
  - A new convention, "Stem from the wrong sender" (the owner's call of 18:42, the review of #2): `a work package` from
    anyone but the orchestrator, `an inspection` from anyone but the orchestrator or the owner, `a vault update` to
    anyone but the vault. The collector reads the `Asking for:` line of every letter for it, as item 7 already does,
    keeps the counts, and lists each offending letter by its name's parts under the row; one to the owner links to Mail.
  - A Mail letter whose name carries a task shows it as a chip, and the reader links it to the Board.
  - History says "subagent runs".
- **New setting:** `vault.decisions` (default `Decisions`). The tabs are as the tab bar's entry below says.
- **Fixed, from v10:** a Ctrl-C while `factory run` was starting the block died with a traceback, and the log never
  said `--- interrupted`. The request stayed queued, so nothing was lost. The console now starts the block inside its
  interrupt handler and refuses as for any interrupt (the re-review of #2).
- **Fixed, from v10:** `factory up`, `down` and `status` could read a running agent as down, and an env that exists as
  missing. Under `pipefail`, `grep -q` stopped at its first match and its writer took a `SIGPIPE`. `status` then said
  `down`, `down` said "already down" and left the agent running, and `up` tried a second session. `grep` now reads the
  whole list. Sessions are still matched against tmux's list, not with the `=` prefix (the second re-review of #2).

### Defaults taken, each reversible

From the owner on 2026-10-30: the conformance record a table with fixed result words; the vault writes a goal's dates;
upgrades are decision notes. From the build, each logged in `docs/build/PROGRESS.md`, `factory apply` sending them
among them (the build's choice):

- **Records and the apply letter.**
  - `factory apply` writes the letter when `kit_release` changes, `status: in force`, and before it writes
    `kit_release`: a letter that cannot be filed stops the run, so the next run sends it. A rollback is recorded the
    same way, and a second letter on one day takes the next free name.
- **The vault's layout.**
  - Its folder names are the kit's (`factory_config.VAULT_FOLDERS`); only the vault's root and `vault.decisions` are
    settings.
- **Who a task waits on.**
  - A task's owners are the trade whose crew holds its `component` (the kit's crew walk), and the orchestrator while
    the task is claimed, held or proposed done.
  - Stale is the page's rule: working and silent for 60 s.
  - A hold's age is its file's date. Holds go you, loop, stale, then the rest oldest first; blocked last.
  - The summary counts each task once, by its first hold. "Moving" is in progress with no hold. Its broken count is
    the phase on screen; a break in another phase is listed under the tasks, with a link to the Roadmap.
  - Every hold on a letter says which letter it is (the owner's call of 18:42): its subject, read from the header block
    and written out as the console writes a field, its `wo-<n>`, sender, date and name. One to the owner links to Mail;
    Mail lists only the owner's mailbox, so one to an agent or a design session shows its mailbox and name instead.
- **Goals and phases.**
  - A second current phase, or an `after:` loop, is named in the board's sources; the earliest started stays current.
  - An accomplished goal with no date goes last among them, under DATE UNKNOWN.
  - A goal naming more than 50 phases in `after:` is named, not read; the planned ones are ordered in one pass.
  - The board is built on its own thread, every 10 s, never in the poll that feeds the other screens.
  - A folder the board reads that is, or sits under, a link out of the vault is named and not read.
  - A goal's own requirements read from any conformance row with their ID.
  - A goal's coverage counts the pages it names (`spec:`) and the pages its tasks build.
  - A requirement's sentence is shown: it is the vault's text, not mail.
- **The Board.**
  - Columns Task · State · What's holding it up · Work orders.
  - DONE, NOT STARTED or NOTHING HOLDING IT where nothing holds a row.
  - A fresh visit opens the first row; `#/board/<task>` opens that one.
- **The Roadmap.**
  - No project filter. Upgrades are their own rows, shown and hidden with the accomplished. Planned phases have no month
    headers, since `after:` orders them.
- **The run queue.**
  - A request's text comes from its own endpoint, so `/api/board` carries no command block.
  - The handled requests of the last 7 days sit inside the panel while something waits, under the tasks when nothing
    does.
  - The sign-off banner says what the inspector recorded for the phase's own requirements (`1 of 1 requirements
    passing at 0b1c2d3`), and its text is the largest on the Board.
  - The dev server serves no `/api/runs`.
  - The console reads a request of at most 64 KiB; a larger file is refused unread.
  - The sign-off banner names the phase's own breaks in red, linking to the task, so it never reads as all-clear.
- **The tab bar** (the owner's call of 18:45): `Lanes · Board · Roadmap · Mail · History · Health`. Strips and Wall
  leave the bar but still route; the page starts on Lanes for no hash, an unknown one, or a remembered Strips or Wall.
- **Health.**
  - The collector still serves each day's `woTD` and `woOrch`, which the page no longer reads.
  - "WO in filename" stays beside the task-ID figure.
  - A day recorded before v11 has no task count: "—", not 0%.
- **Mail.**
  - The chip on an item is text, since the item is a button; the reader's task line is the link.

### Upgrading from v10

1. **`factory.toml`.** If the vault keeps its decisions somewhere other than `Decisions/`, set `vault.decisions`. If it
   still keeps the old Decision Log or Moved Paths page, name it in `vault.decision_log` or `vault.moved_paths`. v11
   reads neither at a default path, so an unnamed page drops out of Health. Without Moved Paths an old agent name is
   known only through that agent's `aliases` in `factory.toml`; one with none counts as a design session in Routing.
2. **`git -C <kit> checkout v11`, then `factory apply kit v11`.** `factory apply` runs from the checkout as it stands,
   and v10's has no letter step, so check out v11 first or v11's own letter is not sent. No manifest, so no window and
   no millwright. It sends the vault a letter with v11's `factory:` line, to keep as a decision note.
3. **Restart the vault and the inspector**, so they load the new rules:
   - the inspector writes conformance notes as the table, every row as it stands, and a goal's own note;
   - the vault writes a goal's `started:` and `accomplished:`, and an upgrade's decision note.

   The trades' charter only points at `method/testing.md`.
4. **Restart the monitor** (`tools/factory-monitor.sh`). The history store adds its `goal_days` table by itself.

What every factory sees:

- Two new tabs, Board and Roadmap, on every screen.
- The Board names every note it cannot read: conformance notes, goals and tasks written before v11 in another shape show
  as named in its sources until the inspector and the vault rewrite them. A goal with no dates sits under DATE UNKNOWN.
- Health: no work-released tile, a task-ID one; upgrades from `Decisions/`. A factory that kept only the old page, and
  does not name it, sees no upgrades until its vault has decision notes.
- Every `factory apply kit vN` of a new release now mails the vault.

## v10

Draft 3, a redesign of how the agents relate, settled with the owner on 10-27 and 10-28 and built from the Factory
Agent Map (CO-05 to CO-29). Its manifest, `upgrades/v10.toml`, lists what the millwright installs in each factory
inside the update window; everything else is the kit's, or root-owned and done by `factory apply kit v10`.

### What v10 is

- **The spec is the target and the board is the gap.** The vault writes the spec as the finished system's manual
  (one page per capability; a state line and a block ID per section; changes to built text in `> [!pending]`
  callouts) and the board: goals as phases on one line, each signed off by the owner before the next opens, broken
  into tasks and chores, each carrying requirements, one testable sentence and one ID each. The vault is the board's
  only writer and sets a state only on a report. `method/spec-system.md` says how; `factory init` writes the vault's
  skeleton (`Home`, `Rules`, `Components`, `Glossary`, `Specs/`, `Board/`, `Decisions/`, `Conformance/`,
  `Questions/`, `Design/`).
- **Tests before code.** The orchestrator claims the top-ranked open task in the current phase, carries its
  requirements into work orders word for word, releases each order's tests stage and holds its code stage until the
  inspector accepts the tests. The trade's test-maker writes a test tagged with each requirement's ID, failing on the
  current code; the implementation subagent writes the code until the frozen tests pass. No untagged test; no
  requirement checked by reading alone. Owner-run tests (root, a network, real data) go to the owner as run requests.
- **The pending list.** Accepted tests whose code has not landed are listed in `pending-requirements.txt`; the kit's
  pytest plugin, `testing/factory_req.py`, runs a listed test as strictly expected to fail, so the suite stays green
  and a listed test that starts passing turns it red; a listed ID with no test is an error.
- **Tests follow the spec.** A task that changes built behaviour carries `replaces:`, the requirements whose tests
  prove what changes, which the vault takes from the board and conformance. Its tests stage rewrites those tests to
  the new behaviour, tagged with the task's own requirements, or retires them; the inspector accepts a changed frozen
  test only if every requirement on it is in `replaces:`, and on done closes each as `replaced by` the new IDs. One
  left out of `replaces:` breaks on the next merge, as before.
- **The inspector** has three triggers: a tests commit (it accepts or rejects), every merge (it reruns the tests,
  checking every commit since the last it saw) and a task proposed done (it rules). The orchestrator sends the first
  and the last as `an inspection`, a request for a verdict that never blocks a merge. It alone writes `Conformance/`,
  its own repository in the vault, and alone calls a task done. No sampling, no fix orders; it never blocks a merge,
  and never reads the vault's git history.
- **No daily digest.** The board shows what is done, moving and waiting. Reports to the vault are one letter each.
- **Trades.** A trade's crew is the repositories it answers for; a specialist is a trade with a crew of one, and the
  specialist type is gone. Four subagents replace `crew.md`: `test-maker`, `implementation`, `review` (read-only),
  `triage` (haiku). Done reports go to the orchestrator only; peer questions stay direct.
- **The read hook.** The vault reads no repository in any trade's crew, and its Bash is an allowed list (no scripts);
  a trade reads no overlay but its own. The dispatcher runs it after the fence, from the factory's pin.
- **Run requests.** A command an agent may not run is a request in the mail folder's `runs/`, shown verbatim with odd
  characters written out, fingerprinted, run by the owner with `factory run <id>` or refused with `factory deny`.
- **The merge trigger.** `factory apply` makes a root-owned hooks folder every crew repository's `core.hooksPath`; a
  commit or merge to a repository's tracked branch types its path and SHA into the inspector's session.
- **Names.** A letter or run request about a task carries its ID: `<date>-<sender>[-<task>][-wo-<n>]-<slug>.md`.

### Defaults taken, each reversible

From the V10-BRIEF's open calls: requirement IDs scoped to the task (`clock-t2-r1`); pending changes as inline
callouts; Obsidian core features only, no Dataview; plain folder names; no audience folders (the read hook decides);
retired folders removed, git as the record; `.obsidian/` not committed by the kit; `Design/` in the vault; the run
queue at `<mail folder>/runs/`; mail routes not enforced by the fence (CO-15); the vault's mailbox exemption
unchanged (CO-16); no `design/` mailbox (CO-17).

From the owner on 2026-10-29: the pending list (with strict expected-to-fail and no done while a task's ID is
listed); the vault's Bash an allowed list; the inspector never reads the vault's commits; `Conformance/` its own
repository, committed by the inspector (Q10); the inspector checks every commit since the last it saw (Q12);
`replaces:` (Q11); `an inspection` as the orchestrator's request for a verdict, sent by the orchestrator only and
the owner by hand, still refused by the mailroom (Q1). Parked with its default: OPEN Q9 (the vault runs no scripts).

Taken in building the owner's decisions: the orchestrator copies a task's `replaces:` into the work order whose tests
it changes (a `Replaces:` line in the template); a rewritten test carries the new task's requirement ID, never the
old one, so the pending list and the pytest plugin need no change (a retired test is deleted, and its old ID is in no
test and on no list); the mailroom's stem list and its refusals are unchanged.

Taken in the build, each logged in `docs/build/PROGRESS.md`: the list's file name and the marker forms
(`existing=True`, `run="owner"`); `Rules.md` as the default rules and may-do page; a retired setting refused rather
than ignored; no word of a slug shaped like a task ID (`t3` becomes `t-3`); the vault's allowed commands and git
subcommands; a run request's block fenced, run with `bash -e`, confirmed with no as the default, its verdict beside
it rather than in it, and its result letter carrying the exit code and the log's path, never the output; a trade's
tracked branch `main` unless `agents.<stem>.branch` says otherwise; the merge trigger typing only into a running
session, the inspector's own range check catching what a lost poke misses.

After the owner's review of the pull request (each fix shown failing first): the vault's Bash an allow-list of
commands and of their options, and no read of a folder that holds a crew repository; a trade runs no git against the
vault's repository and gives no reading command a word the hook cannot resolve; every agent refused any git config
write, `git -c`, `--config-env`, `GIT_CONFIG_*`, `GIT_DIR`, `GIT_WORK_TREE` and `GIT_COMMON_DIR`, a hand edit of any
`.git/config*`, and deleting a crew repository's `.git`; `.claude/agents/` kit-owned like settings; a run request's
name carrying its writer; `output:` a file name in the console's own `runs/results/`, opened without following
links; run logs 0600 in a 0700 folder, unique per run; every printed field through `visible()`; the run in a bare
environment with stdin from `/dev/null`, and a block that runs `sudo` flagged; kit files checked by content
(`same_as`); `factory verify` with no window for the owner's schedule; a trade's settings denying every other
subagent; the pending list's missing-ID check strict unless `--req-partial`; the merge trigger bounded by
`timeout 2` and naming a worktree's repository.

### Upgrading from v9

In this order. Every `factory` command reads `factory.toml` with the kit checkout's code, so the file comes first.

1. **`factory.toml`.** `type = "specialist"` is refused: write `type = "trade"` (a one-repository trade takes the
   trade's 500k context unless the file says otherwise). `vault.tiers`, `vault.audiences` and `vault.agent_folders`
   are refused: delete them. No agent may be named `runs`. A trade off `main` sets `branch`.
2. **Crew repositories with git hooks of their own** are refused by `factory apply`; move those hooks into the
   repository's own tooling first.
3. **`factory apply kit v10`.** It pins v10's hooks (the fence, with a new scanner pin and the `CONFORMANCE`,
   `VAULT_GIT`, `RUNS` and `HOOKS_PATH` rules, and the read hook), installs the dispatcher, a registry entry with
   `"read": true`, the managed settings (which now also refuse `factory runs`, `run` and `deny` to agents) and the
   merge trigger, sets every crew repository's hook path, and opens the window for whatever in `upgrades/v10.toml`
   is not already in place (a factory made at v10 has it all, and needs no window or millwright).
4. **The millwright**, inside the window, gives each trade the four subagent definitions (checked byte for byte
   against the release's) and the settings that allow them, deny `crew` and the built-in subagents (an `Agent(...)`
   allow restricts nothing; a deny does), and read the whole vault. The old `.claude/agents/crew.md` is not removed (a
   window never deletes), but it cannot be spawned; the owner may delete it.
5. **`factory verify`**, then restart the agents: the new charters load at a session's start. Run `factory verify` on
   a schedule from your own crontab too: with no window open it checks what the release installed and closes nothing.

What every factory sees, whatever it sets:

- The vault can no longer read code or run scripts; a vault page that needs a fact about the code asks the inspector or
  the owning trade. A trade can no longer read another agent's overlay.
- No agent writes git config by any route, edits a `.git/config*` by hand, or deletes a crew repository's `.git`;
  the vault never writes its own git hooks or config, nor `Conformance/`. An agent that set `git config` values before
  must ask the owner.
- A trade gives no reading command (`cat`, `grep`, `head`...) a variable or a substitution in its operands: name the
  file. It runs no git in the vault's repository: it reads the vault's pages as files.
- Only trades and the inspector write the run queue, only new requests, and only in their own names. `output:` is a
  file name, written in `runs/results/`.
- A trade's run of part of its suite passes `--req-partial`; any other run treats a pending ID with no test as an
  error.
- The orchestrator's tests commits and proposed-done tasks go to the inspector as `an inspection`, not `a reply`.
- A task's tests stage may rewrite or retire a frozen test only when every requirement on it is in the task's
  `replaces:`; the inspector refuses any other change to a frozen test.
- Its vault's content does not move: moving a vault into the new layout is the vault's own work, as chores on the board
  (CO-28).
- The monitor's Projects and Roadmap screens do not show the board yet (a later release).

## v9

The first release from this repository: the kit itself, seeded from ELIOT. It ships no manifest
(`upgrades/v9.toml`): a conversion manifest would have to name ELIOT's files, and the kit stays generic. A
factory takes v9 with `factory apply kit v9`, which installs without an update window. ELIOT's conversion
brings its own change list (PLAN C1).

### What v9 is

- **The kit, seeded from ELIOT.** The kit holds the agent types' bases (`agents/`: charter, settings
  template and `CLAUDE.md` template for the vault, orchestrator, inspector, trade, specialist, crew,
  component and millwright), the method pages (`method/`), the mail protocol and its templates (`mail/`),
  the hooks (`hooks/`: write fence, usage gate, inbox drain, page caps), the owner's commands (`bin/`), the
  mailroom and the monitor. A project's agent is a base plus a short overlay kept in its vault, and
  `CLAUDE.md` is one import line.
- **One `factory.toml` per factory**, read with `tomllib` by every part of the kit. Nothing project-specific
  lives in the kit; a release never overwrites the file.
- **One command.** `install.sh` puts `factory` on the PATH. It runs `init`, `new trade|specialist`,
  `retire`, `up|down|restart|status|envs|attach`, `apply <repo>`, `apply kit vN`, `verify`, `repo-new` and
  `env-promote`, and finds the factory from any folder in the project. `factory init` asks seven questions
  with defaults (`--yes` takes them all). `factory new` takes the folder it is run in. The old `fleet-*` and
  `factory-init` names still work. Every command refuses inside a Claude Code session, and the managed
  settings refuse the owner's commands to every agent under either name.
- **The core agents are implicit.** Every factory has exactly one vault, one orchestrator and one inspector,
  whether or not `factory.toml` names them; a table only overrides their defaults. A new agent joins
  `vault.audiences`, so its own vault folder is in its read folders.
- **Two factories on one machine.** The managed settings hold one fixed entry, a root-owned dispatcher in
  `ops.dispatch_dir`. The registry beside it, `factories.json`, maps each factory's root to its
  `factory.toml` and its **pinned fence**: the release's hooks, copied into `<tools_dir>/hooks` by
  `factory apply kit vN`. The dispatcher finds a session's factory from its project folder, longest root
  first, and runs that factory's own fence. A session under no registered root is let through. A session
  under a root but in no agent's folder may read but not write. An unreadable registry refuses everything.
  `factory apply` changes only its own entry, and refuses a second slug or an overlapping root. Each factory
  has its own seal command, `fleet-seal-<slug>`.
- **Session prefixes.** Each agent's tmux session and `claude -n` name is `launcher.session_prefix` (default
  `<slug>-`) plus its stem. Stems, mailboxes and lanes don't change.
- **The mailroom's file tools.** `files_list`, `files_read` and `files_search` read a project's listed
  `file_roots`, live and read-only. Secrets, keys and `.git` are never served, and a refused path is answered
  as a missing one.
- **Fence: `git rm`** is judged operand by operand as a delete, `--cached` included. Deleting a folder
  judges every settings file, hook folder and factory file inside it, so neither `git rm -r` nor `rm -r`
  can take out a settings file inside a folder.
- **Mailroom and `factory new`: the poke types only the letter's path** (`New mail: <mail folder>/<box>/<file>`),
  never the caller's subject.
- **The update window.** A release with a manifest opens a window in which only the millwright may write
  exactly the listed files; `factory verify` reads each change back and closes it.

### What ELIOT will see at conversion

Settings ELIOT's `factory.toml` must set to keep today's behaviour, because the kit's defaults differ:

| Setting | Kit default | ELIOT sets |
| --- | --- | --- |
| `layout.correspondence` | `mail` | `correspondence` |
| `layout.factory` | the folder holding `factory.toml` | its own layout (the kit's folder is called `factory` in ELIOT) |
| `launcher.session_prefix` | `<slug>-` | `""`: sessions keep their bare names |
| `monitor.tmux_session` | `<session_prefix>monitor` | its current monitor session name |
| `ops.seal_bin` | `/usr/local/sbin/fleet-seal-<slug>` | `/usr/local/sbin/fleet-seal` |
| `fence.hook_dir` | `<tools_dir>/hooks/write_fence` | dropped, to take the default |
| `launcher.env_stamp` | `.factory-env-complete` | `.eliot-env-complete`, or the envs are re-stamped |

Behaviour that changes, whatever the settings:

- **The fence**
  - Today's managed fence entry is replaced by the dispatcher, and ELIOT is registered like any factory.
  - A session started inside ELIOT's root, but in no agent's folder, can no longer write.
  - `factory.toml`, the kit's `hooks/` and the pinned hooks are refused to every agent. The orchestrator
    included: its old right to change the fence is withdrawn.
  - `git rm` of a settings file, and `rm -r` / `git rm -r` of a folder holding one, are refused.
- **The poke** names only the letter's path; the subject is no longer typed.
- **The drain and the status line** take `--config <factory.toml>` from each agent's settings.
- **The monitor**
  - Its default port is 8766, not 8765.
  - Times are in `project.timezone`.
  - `gate.threshold` replaces the threshold file.
  - The millwright is not on its roster.
  - A specialist with no `kind` sits under "other".
  - The kinds and aliases the old code hard-coded come from `factory.toml`.
- **Agents' environment variable.** The agents' mod reads `FACTORY_AGENT`, not the old project-named variable.
- **The mailroom**
  - It reads a factory project from `factory.toml`, so its environment needs Python 3.11+.
  - The explicit form now requires `senders`.
