# The loop

> **Every agent that works orders (a room, the inspector, the vault, the millwright) works one order at a time from
> its job list, ends each order on a form, and starts the next with a clear session.** Where the factory counts
> places, a room or the inspector holds more (below). This page is read when a form is needed; each form below is
> also a skill, which loads only when it is used.

## The loop

1. Read your job list: `factory board jobs <you>`.
2. **Pick the top open order:** `factory board pick <wo>`. A second pick is refused, but where there is a place for it (below). The
   inspector: a reported order at the top of its list is ruled on first (`method/inspection.md`).
3. Work it. It ends one of three ways: reported done, held on a link you filed (a question, a run request,
   another order), or reported stuck. File the form; never stop with an order picked and nothing filed, since the
   order stays picked and holds your list until a form ends it.
4. **Then stop: the kit clears your session** once your turn ends (`/clear`, then a line naming your job list), and
   your next session takes the next order. After a done report it waits for the inspector's verdict first:
   confirmed, it clears; denied within `board.verdict_wait_minutes`, the notes come to this session and you work on;
   past it, the kit clears you and a denial returns the order open.
5. Nothing open on your list: your housekeeping, then `factory board idle <you>`. The kit clears you again.

## Several orders at once

**A place is one running subagent.** The factory has so many, moved by one at a time from what a place costs of the week, `places.most`
(24) at most; each room has one of its own and the inspection two (`places.room`, `places.inspection`), and what an agent does not need
is lent. So a room or the inspector may hold more than one order in work:

- **A start past the places is refused, in one line.** Do not try again: work on with what runs, or end your turn. You stand in line, and
  the kit tells you when a place is free; it is kept for you for `places.claim_minutes` (5). One of your own that was lent comes
  back to you as soon as any frees. A subagent that waits for its helper lends it its place.

- **As many orders to a space as its `orders_at_once` (2), from pick to merge,** each in its own copy (`method/merging.md`); one,
  where copies are off. A further pick there is refused, by name.
- **An order holds a place only while a subagent works on it:** none while it waits for its verdict or its merge. Pick the next at once; a
  pick there is no place for is refused, naming who holds them. A denial comes back first.
- **Pick every order the kit names, in the order named,** hand each to its own background subagents, then end your
  turn. A result coming back is a new turn: file that order's form in it.
- **You dispatch, your subagents work.** Each order runs through its own subagents, in the background, each
  subagent's description starting with its order (`wo27: ...`) and its brief with `factory board brief wo27`, which prints
  the order, its requirements and its space's page. **While more than one order is in work you read no
  code and write none:** you start subagents, read what they return, and file each order's form by itself.
- **Tests do not share.** Each order's run in its copy, by `factory copy test <wo>`, and touch no store, port or file outside it.
- The kit clears your session only once nothing is in work. A room past its context's threshold is named no new order
  until then, and a pick is refused. An inspector past its cap, or a room whose reports wait too long, is cleared before; the new session is
  told each order in work and takes each up from `factory board show <wo>`.
- **A room that stops with an order picked and nothing running is told to go on, and then started again** (within 5 minutes). So is one whose
  session died. The new session is told each order in work and its copy: read the copy as it stands, and give out the rest.

## Which order goes next

**Pick the order the kit names: the top of your list.** Every work order you could pick now has a score, worked out
when read (`bin/score.py`), and `factory board jobs` lists them by it; a pick of a lower one is refused, naming the
higher and both totals, and a free place past a room's own is kept for the highest across the factory. A denied order back on your
list is worked first, unscored; in a phase with two lists a must-finish order comes before any on the punch list; the owner's own pick is never refused. The score adds:

- its kind, exactly one: it **finishes a chain** (it comes after another order and nothing waits on it, 15), it
  **continues one** (it comes after one and something waits on it, 10), it is **a single order** (5), or it **starts a
  chain** (0);
- **20 for each idle room** (nothing in work, nothing it could pick) holding an order this one frees at once;
- **3 for each order it frees at once** (that order needs it and no other) and **1 for each it frees a step later**
  (that order needs exactly it and one other), whoever's that order is.

What an order needs is followed all the way down, a withdrawn order's replacement in its place; an order that waits on
an unanswered question or an unfinished run request counts for nothing. Ties go to the task's rank, then the lower
number. Each value is a `board.score_*` setting; `board.score = false` gives v21's order.

`factory board idle` is refused while an order of yours is open or
picked. Once you are idle, each order that comes onto your list (a new one, one freed, a denial, a ruling to make) is
told to you once: the kit starts you, or types one line naming it.

A change order (a letter to the vault whose first heading is `# Change order`) is on the vault's list at once:
`method/change-orders.md`.

A letter that asks something, once it has waited `watch.mail_minutes`, is a mail order on your list: act on it, then
file it in `handled/`, which ends the order.

## Report done

**When:** your work on the order is finished: committed, the suite green, every skip named.

```
factory board done <wo> --commit <sha> --test <requirement>=<test> [--test ...]
```

- **One `--test` for each requirement the order covers,** naming the test that proves it.
- **The commit is the one the work is in,** on the order's own branch where the order has its own copy.
- The order goes to the inspector's list; the kit merges what it confirms, and sends back what does not fit (`method/merging.md`). **Stop, and stay in this session until the verdict, or
  `board.verdict_wait_minutes`.** A denial past `board.denials_before_stuck` (the second, by default) makes the order
  stuck; the planner writes its replacement.

## Report stuck

**When:** you cannot go on, and there is nothing you can name to wait on: no question, run request or order.

```
factory board stuck <wo> --where "<where it stopped>" --why "<why nothing can be named>"
```

- Where it stopped: what is done, what is not, the last thing tried.
- Why nothing can be named: what you would wait on if you could.
- The owner sees it at once. **Stop: the kit clears your session.**

## Ask a question

**When:** the order needs an answer you do not have.

```
factory board ask <wo> --to <who> --question "<the question>" --where "<where it stopped>" [--default "<yours>"] [--choices "<one> | <another>"]
```

- **To whoever owns the answer:** the vault for the spec, another room for its code, the vault for anything only
  the owner decides.
- **Give your default when you have one,** so the answer can be one word: yes.
- The order is held; **stop: the kit clears your session.** You are told when it is free.

## File a run request

**When:** the order needs a command you may not run (CI, a machine install, anything as root). A library is
none: the planner asks for it, or a room for itself, `factory board add version`; anyone else writes to the planner.

```
factory board run <wo> --command "<the exact command>" --why "<why>" --where "<where it stopped>"
    --cwd <dir> --user <user> --changes "<what it changes>" --undo "<how it is undone>" --batch <batch>
```

- **One request is one purpose;** two jobs are two requests. Several of one shape: file the first alone and the rest
  `--after` it.
- **One you no longer need:** `mv` it into the queue's `withdrawn/`, then append `withdrawn: <reason>` with the Edit tool.
- **On a mail, answer or issue order, add `--task <task>`:** the task the run is for, which must exist. The
  millwright's issue order may leave it out: its request names the issues letter.
- **The console's other fields go the same way, when needed:** `--kind`, `--check`, `--output`, `--notify`, `--refiles`,
  `--after`, `--expect`, `--requirement`.
- The kit files the request in the run queue for the owner, and the order is held. **Stop: the kit clears your
  session.**

## Wait on an order

**When:** the order needs another order's result first.

```
factory board wait <wo> --on <the other wo> --where "<where it stopped>"
```

- A wait that would close a loop is refused, by name.
- The order is held; **stop: the kit clears your session.**

## Send mail

**When:** something has no status to carry: a note to another room, an issue for the millwright, a change a design
session asked for, an install report. **A letter never carries a status:** done, stuck, a question, a run request
and a verdict are forms.

- Write the letter by `mail/PROTOCOL.md`, then poke its reader.

## Housekeeping

**When:** your list has nothing open.

1. Your mailbox: read each letter, act on it, file it in `handled/`. Leave nothing at the top.
2. Your repositories: each tree clean, on its branch; anything else is an order to file, never a quiet fix.
3. A room, its housekeeper: `factory housekeep start`, then by `method/housekeeping.md`.
4. Then register idle: `factory board idle <you>`.
