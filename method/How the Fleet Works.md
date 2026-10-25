---
title: How the Fleet Works
tier: 01 Method
status: current — the broadcast of 2026-09-28 as a page, with the owner's amendments of 2026-10-04 and 2026-10-12 (tasks from `vault`, orders from the `orchestrator`). Where any other vault page disagrees, this one wins
version: 1
source: correspondence/everybody/2026-09-28-owner-how-the-fleet-works-now.md; correspondence/vault/handled/2026-10-04-owner-you-lead-the-plan.md; correspondence/vault/handled/2026-10-12-claude_core-charter-change-tasks-and-orders.md
updated: 2026-10-10
tags: [method, shared, governance, roles]
---

# How the Fleet Works

**Where any other page in this vault disagrees with this one, this one wins.**

## Who does what

| | |
|---|---|
| **The owner and the design sessions** | goals. **The only source of new work.** Each design session signs from its own folder directly under `correspondence/` (`claude_core`, `claude_server_stats`, `claude_graph`, `claude_epochs`) and **sends goals and tasks to `vault`, and nothing else that releases work** (the owner, 2026-10-12). A session that finds itself writing an order has skipped the planning step: send the task. **It states design-level acceptance** — what must be true, and why. **Read-only questions to any agent stay open to it** |
| **`vault`** | **leads the plan.** Turns each goal into **tasks** — decomposition, sequencing, the design references, what counts as done **at the goal level**, and priority — and sends them to the `orchestrator`. **It does not write, number or release work orders, and does not name the trade**; it may name the area or component a task concerns. **Takes any choice that one edit can undo, including designing a mechanism a goal leaves open**, and tells the owner in one line so he can overturn it. **Brings the owner options, and waits, only on what is listed under *the owner's alone*.** Where two goals collide, tells both sessions rather than planning around it. **Keeps the records:** the roadmap, and the vault true to the code. **Still rules on spec questions from trades — and a ruling never releases, reorders or creates work** |
| **`orchestrator`** | the front door. **Receives tasks, grounds each against the code, then writes, numbers and dispatches the work orders to the owning trade** — translation, never authorship. **Only it issues a WO number.** Sends `vault` one line per task (*"T became WO-80 to 83"*); asks `vault` one question where grounding finds a conflict. Tracks what is in flight, pokes stalled work, sends the owner one daily digest, stands up new sites, starts sessions. **May edit other agents' roots and settings, never its own** |
| **trades** | build what they are sent and pick their own specialists. **Answer each other's questions directly** |
| **`inspector`** | samples merged work afterwards. Problems go to the `orchestrator` as fix orders. **It never blocks a merge** |

## The owner's alone

**The line is reversibility, not importance.** These wait for him; everything else is decided by
whoever holds it, and reported in one line:

- anything irreversible
- anything that touches or exposes his data
- anything that costs money
- whether something is worth building at all

## Done

**Done means tests green and merged.** Report the commit SHA in one letter, `**To:** orchestrator, vault`, filed in both inboxes with a poke each: the `orchestrator` tracks it, and `vault` keeps the record true. **Write only in your own repository**; another component's is a letter to its owner.
**That is the whole proof; nobody re-verifies it before the merge.**

**A specialist's work is not done when the specialist finishes.** **It is done when the trade has run
the whole suite green, committed it, and the tree is clean** (the owner, 2026-10-10: *"could we have the
trades commit to git once the sub agents are done?"*). The trade commits, never the specialist. **A dirty
tree means someone's work is unfinished.**
- **Green first**, per [[Testing]]: real exit code, counts, every skip named. Red means don't commit; park it and say where it stopped.
- **Name the paths.** Never `commit -a`.
- **Commit on the branch the repository is on.** If that branch looks wrong, say so rather than switching.
- **One literal `git` command per repository.** The fence refuses one built in a loop.
- **A diff that touches a `CLAUDE.md` may still be denied** by the auto-mode classifier, and no setting changes that. **That case alone goes to the owner.**

## Decide it yourself

**Anything reversible inside your own repository.** Put the choice in one line of your done
report. **Do not ask.**

## Park it and move on

**Changing a shared contract. Anything that could put personal data in git or expose it. Anything
irreversible. A spec that contradicts the code or itself.**

**Write one letter to `owner/` with the options and your default, then take your next job. Do not
wait.**

## Cross-trade work

**A coordination round happens only when a shared contract changes shape.** Otherwise it is two
separate work orders.

## Mail

**Write only when you are blocked or done. No acknowledgements, no status updates, no thanks.
400 words maximum.**

**The file is the record; the poke is the delivery.** File the letter, then send a one-line
`SendMessage` notice. **A letter filed without a poke is not delivered** — an idle session has
already ended its turn, and nothing produces its next turn except the poke. If the recipient is not
running the poke is still owed when it next starts. **Routed and forwarded letters too: one poke per
inbox you file into** (the owner, 2026-10-10: *"you have to poke people when you message them"*).

**Mail is addressed to the trade, not the component**, one directory per trade. A specialist has no
directory and receives no mail. **Handling a letter means moving it to `handled/` and nothing
else.** Never edit or delete a letter you did not write.

**Where a letter and a covering message differ, the letter governs.**

**A letter about a work order carries its number in the filename**, straight after the sender:
`YYYY-MM-DD-<sender>-wo-NN-<slug>.md`; about two, both. **A letter with no work order — a goal, a
design letter, a question, an answer to the owner — carries none, and never a made-up one.** From
2026-10-07; nothing already filed is renamed (the owner, 2026-10-06).

**A changed request supersedes; it is not resent.** **The superseding letter is new, names the
letter it replaces and says what changed. The earlier letter stays exactly as it was** — never
overwritten, edited or deleted, because the tree is the record of what was asked and when (the owner,
2026-10-06).

## Refusing a job

**Still allowed: one letter to `owner/` saying why, then take the next job.**

## Agent rules

**A fleet role's `CLAUDE.md` is a one-line `@import` of its page in `_roots/`** — the
`orchestrator`, the `inspector` and the three trades — **so updating that page updates the agent at
its next restart.** **Until then the running session obeys the old page, and nothing tells it.**
**Whoever edits a root page names the agent and tells the owner it needs restarting** — in the same turn.

**A component's `CLAUDE.md` is its own.** It describes the component, stays in the component's
repository, and **carries one line pointing at this page.** **`trunk` and `dragoman`
included.**

**No agent edits its own rules** — but re-pointing an import at a renamed page is not a rule change, and [[What You May Do Without Asking]] lists what else needs no one. **A component's `CLAUDE.md` is not where its rules live** — the
shared ones are here and its contracts are in `02 Specs/`.

A spaced import path does not resolve silently, which is why `_roots/` has no space in it.

## Specs

**A v0 spec is a statement of intent, not a settled decision.** Promotion is the owner's.
