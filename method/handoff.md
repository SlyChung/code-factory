# Your handoff note

**A long-lived session is replaced between jobs, not made to carry its whole history.** When an agent has gone idle
with a large context and nothing in hand, the owner's watcher (`factory fresh`, run by `factory watch`) asks it for a
note, waits, and starts a fresh session that reads the note. This page is the whole rule; each charter points here.

## When it is asked for

**One line arrives in your session: "Write your handoff note now (at most N words), then stop."** It comes only when you are idle, your
context is large, and nothing is in hand: no letter that asks anything is waiting (a notice waits for your next
session), no subagent of yours is running and no request you filed is running; for the inspector, no inspection it
has started and not ruled. The numbers are by type (a trade's
5 minutes and 80,000 tokens; the vault's, the orchestrator's and the inspector's 15 minutes and 120,000), set in
`factory.toml`. The millwright is never asked.

**Write it, then stop.** A letter that arrives while you write cancels the restart; the note stays for next time. No
note in time cancels it too.

## What it holds

**What is in flight and only in your head:** what you wait on and what comes next. **Never what a file already holds:**
the board, a letter, the vault, a commit. **It is replaced each time**, never appended.

- **A trade:** at most 150 words: the order and stage in hand, what you wait on, what comes next.
- **The vault:** at most 300 words: the job in hand and where it stands, and **nothing that belongs in the vault.** A
  ruling made and not yet written into `Decisions/` or `Questions/` is written there first, then the note.
- **The orchestrator:** at most 150 words: what you were about to dispatch or were waiting to read; never what the
  board or a letter holds.
- **The inspector:** at most 150 words, and nothing but what it waits on: an inspection in hand is finished first,
  so the line never comes while one is open.

## Where it is

**`.factory/handoff.md` in your own directory,** in a folder that ignores itself, so **it is never committed**, whatever
the repository's own rules say. It is yours: no other agent reads it (the read hook refuses), the vault check never
lists it and the factory's MCP server never serves it. For the vault, whose directory is the vault, it is still outside its notes.

## When a fresh session starts

**Read your handoff note, if there is one, after its rules and before its inbox,** then act on what it says is in
flight. A note that names something a file contradicts loses to the file.
