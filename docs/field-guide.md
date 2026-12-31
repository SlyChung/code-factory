# Field guide

A factory is a building site that never closes. You are the **owner**: you decide what gets built and whether
it was worth building. Everyone else on site is a Claude Code session with its own job, its own working
directory and its own mailbox. They coordinate by letters, not by sharing a context window.

## Who is on site

| On a building site | In the factory | What it does |
| --- | --- | --- |
| **Owner** | you | Sets goals. Decides what can't be undone, what touches your data, what costs money. Signs off each phase. Reads the board, in the vault |
| **Architect** | a design session (claude.ai, through the factory's MCP server) | Reads the factory, talks a goal through with you, and writes the change order you send the vault, with what must be true when it's done |
| **Engineer** | the **vault** agent | Writes each decision into the spec, the finished system's manual, and answers the gaps the planner finds. Never reads the code |
| **General contractor** | the **planner** | Started by the kit for one job a session: plans the spec into goals, tasks and requirements on the board, and writes each task's work orders, numbered by the kit, carrying its requirements word for word. What it cannot plan is a gap the vault answers. The kit then moves each order through its statuses, the tests first and the code after, and chases what stalls |
| **Trades** | one agent per crew: the repositories it answers for, one or several | Build what they're sent through four subagents (test-maker, implementation, review, triage), answer each other's questions directly |
| **Subagents** | started by a trade per brief | Write the tests, write the code, read, or triage a notice, and report back to their trade. No mailbox; never commit |
| **Inspector** | the inspector agent | Accepts the tests before any code, reruns them on every merge, and is the only one who can call a task done. **Never blocks a merge** |
| **Maintenance** | the **millwright** | Called in for a job on the factory itself: installs a kit release, diagnoses a fault. Never on the project |
| **Front desk** | the **desk**, where there is one | Tells you, on your own tracker, what waits on you and how it goes. Decides nothing |

The kit's `method/how-the-factory-works.md` is the rulebook every agent loads.

## A goal, end to end

1. You and a design session agree a decision: "the widgets list every part lighter than a given weight".
   You send it to `mail/vault/` as a change order.
2. The vault writes it into the spec as a planned section, its requirements one testable sentence each.
3. The kit starts the planner for the spec change: it puts a task on the board with those requirements and, as
   the task nears opening, reads the code and writes the trade that owns `widgets` numbered work orders
   carrying the requirements word for word.
4. The trade's test-maker writes a tagged test per requirement, failing on today's code. The inspector
   accepts them, and only then does the kit release the code stage.
5. The trade's implementation subagent writes the code until the frozen tests pass; the trade commits and
   reports the SHA.
6. The inspector checks the tests are unchanged and passing, confirms the task done, and the vault marks the
   section built. You see it on the board, unless something needed you.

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
  letter to you, and the kit starts the planner for no new job.
- **The inbox drain.** When an agent finishes a turn, a hook lists its unread mail, so nothing waits for a
  poke that went astray.
- **The page caps.** A pre-commit check keeps every page an agent loads at session start under its word cap.
- **Your data stays yours.** No agent reads your data folder, and `fleet-seal` makes chosen files there
  append-only.
- **The monitor and the MCP server listen on loopback.** The monitor binds `monitor.bind` in `factory.toml`
  (default `127.0.0.1`), and its login token is made at each start and printed once, never stored. The MCP server
  binds `[mcp] host` in `factory.toml` (default `127.0.0.1`) and will not start without your own
  `FACTORY_MCP_SECRET`, 24 or more URL-safe characters; there is no default. Reaching either from another machine
  is your choice and your setting (`monitor.public_host`, `public_hosts`).

## Your controls

| You want to | Run |
| --- | --- |
| Start or stop the agents, or see who's running | `factory up`, `down`, `status`, `attach <agent>` |
| Read and run, or deny, what the agents asked you to run | `factory runs` (the console), `factory run <id>`, `factory deny <id> "<reason>"` |
| Make a whole factory from one plan file | `factory put-together <plan.toml>`; the millwright's list then does the rest, and `factory step` shows how far it is |
| Set up a new factory by hand | `factory init` (it asks; `--yes` takes every default) |
| See what in a room leads to a closed path or another factory | `factory check reach` |
| Read, on one page, what a factory starts with and what is yours to do | `factory check start` |
| Put back what the planner closed of an older factory's | `factory board` with `sort back <item> --why "<why>"`; `Board/Sorted.md` lists them |
| Add or retire a trade | `factory new trade` from its folder, `factory retire <name>` |
| Install a kit release (and the fence) | `factory apply kit vN`, later `factory verify` |
| Install a repository's cron jobs or services | `factory apply <repo>` |
| Make a new space, go back to the versions before, seal data | `factory repo-new`, `factory versions back`, `fleet-seal` |
| Watch the factory | the monitor (`monitor/README.md`) |
| Read it from a chat window | the factory's MCP server (`factory_mcp/README.md`) |

`install.sh` puts `factory` on your PATH. Every one of these refuses to run inside a Claude Code session:
they're yours alone. Every one prints what it will do and changes nothing without `--apply` or a `y`.

## When something goes wrong

- **An agent is stuck or confused:** read its last letters and its pane (`factory attach <agent>`). Restart
  it with `factory restart <agent>`; its overlay and mail bring it back up to speed.
- **An agent says the fence refused something it needs:** the refusal names the rule. If the rule is
  wrong, that's a problem with the kit: a letter to the `issues` mailbox, and the millwright looks at it.
- **The factory stopped:** check the usage meter (`hooks/usage_gate/meter_status.py`). Agents resume when
  it drops under your threshold.
- **Something is wrong with the kit itself:** agents never patch it. They write to `issues`; the fix is a
  new kit release that you install.

`method/failure-modes.md` lists the ways a factory goes wrong and what each one looks like.
