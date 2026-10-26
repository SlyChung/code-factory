# Field guide

A factory is a building site that never closes. You are the **owner**: you decide what gets built and whether
it was worth building. Everyone else on site is a Claude Code session with its own job, its own working
directory and its own mailbox. They coordinate by letters, not by sharing a context window.

## Who is on site

| On a building site | In the factory | What it does |
| --- | --- | --- |
| **Owner** | you | Sets goals. Decides what can't be undone, what touches your data, what costs money. Reads one digest a day |
| **Architect** | a design session (claude.ai, through the mailroom) | Talks a goal through with you, then sends it to the vault with what must be true when it's done |
| **Engineer** | the **vault** agent | Turns each goal into tasks, keeps the specs and the decision record, rules on what a spec means |
| **General contractor** | the **orchestrator** | Grounds each task against the code, writes numbered work orders, sends each to the trade that owns the code, chases what stalls |
| **Trades** | one agent per group of repositories | Build what they're sent, answer each other's questions directly, hire crews |
| **Specialists** | one agent per single repository | Like a trade, for one repository, without crews |
| **Crews** | subagents a trade starts per order | Do a piece of an order and report back to their trade. No mailbox; never commit |
| **Inspector** | the inspector agent | Walks the finished work afterwards, samples what merged, sends fix orders. **Never blocks a merge** |
| **Maintenance** | the **millwright** | Called in for a job on the factory itself: installs a kit release, diagnoses a fault. Never on the project |

The kit's `method/how-the-factory-works.md` is the rulebook every agent loads.

## A goal, end to end

1. You and a design session agree a goal: "a function that lists every part lighter than a given weight,
   with tests". The session sends it to `mail/vault/` as a letter asking for a vault update.
2. The vault splits it into tasks, decides the order, records the decision, and sends the tasks to the
   orchestrator.
3. The orchestrator reads the code, writes a numbered work order for the trade that owns `widgets`, and
   sends it.
4. The trade builds it on a branch, with crews if it likes, runs the tests, merges, and writes `done`.
5. The inspector samples the merge later. If something's wrong, a fix order goes to the orchestrator.
6. You read about it in the orchestrator's daily digest, unless something needed you.

Every step is a file in a mailbox. A letter has a header (from, to, date, subject, what it asks for) and a
short body; `mail/PROTOCOL.md` has the rules and `mail/templates/` the shapes. After filing a letter the
sender **pokes** the recipient: one line typed into its tmux session, so it reads its mail now.

## What keeps it safe

- **The write fence.** A hook in Claude Code's managed settings judges every write before it happens: each
  agent writes only in its own directory and its own mailbox's `handled/`, plus a new letter in any
  mailbox. Settings files, the fence itself and `factory.toml` are written by no agent. A refusal names the
  rule and says what to do instead. The fence reads commands as text and refuses what it can't see through
  (a computed path, `eval`).
- **The usage gate.** When the week's usage passes your threshold, the fence lets agents write only a
  letter to you, and the orchestrator stops sending work a few points earlier.
- **The inbox drain.** When an agent finishes a turn, a hook lists its unread mail, so nothing waits for a
  poke that went astray.
- **The page caps.** A pre-commit check keeps every page an agent loads at session start under its word cap.
- **Your data stays yours.** No agent reads your data folder, and `fleet-seal` makes chosen files there
  append-only.

## Your controls

| You want to | Run |
| --- | --- |
| Start or stop the agents, or see who's running | `factory up`, `down`, `status`, `attach <agent>` |
| Set up a new factory | `factory init` (it asks; `--yes` takes every default) |
| Add or retire a trade or specialist | `factory new trade` from its folder, `factory retire <name>` |
| Install a kit release (and the fence) | `factory apply kit vN`, later `factory verify` |
| Install a repository's cron jobs or services | `factory apply <repo>` |
| Make repositories, swap a rebuilt environment, seal data | `factory repo-new`, `factory env-promote`, `fleet-seal` |
| Watch the factory | the monitor (`monitor/README.md`) |
| Talk to it from a chat window | the mailroom (`mailroom/README.md`) |

`install.sh` puts `factory` on your PATH. Every one of these refuses to run inside a Claude Code session:
they're yours alone. Every one prints what it will do and changes nothing without `--apply` or a `y`.

## When something goes wrong

- **An agent is stuck or confused:** read its last letters and its pane (`tmux attach -t <agent>`). Restart
  it with `factory restart <agent>`; its overlay and mail bring it back up to speed.
- **An agent says the fence refused something it needs:** the refusal names the rule. If the rule is
  wrong, that's a problem with the kit: a letter to the `issues` mailbox, and the millwright looks at it.
- **The factory stopped:** check the usage meter (`hooks/usage_gate/meter_status.py`). Agents resume when
  it drops under your threshold.
- **Something is wrong with the kit itself:** agents never patch it. They write to `issues`; the fix is a
  new kit release that you install.

`method/failure-modes.md` lists the ways a factory goes wrong and what each one looks like.
