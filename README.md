# code-factory

A kit for running a fleet of persistent Claude Code agents that build a project together: a vault that
plans, an orchestrator that turns plans into work orders, an inspector that samples what merged, and
trades that build, each in its own repositories, coordinating by file mail.

**Status: seeding.** This folder is being filled with the factory's parts as they run today in ELIOT, its
first project. Names, paths and ELIOT-specific rules are still in the files. Cloud sessions turn them into
settings after the first push.

## Layout

| Folder | What it holds |
| --- | --- |
| `agents/` | one base per agent type: vault, orchestrator, inspector, trade, specialist, component |
| `method/` | how a factory works: roles, mail, testing, failure modes, what agents decide alone |
| `mail/` | the mail protocol |
| `hooks/` | the write fence, the inbox drain, the usage gate, the page-size check |
| `bin/` | the launcher and the `fleet-*` commands |
| `mailroom/` | the MCP server that lets chat sessions read and send fleet mail |
| `monitor/` | the dashboard: a collector and the state mod |
| `skills/` | the design-session skills that drive a factory |
| `examples/` | a toy factory with invented data |
| `docs/` | the field guide and architecture |

## Requirements

- **Python 3.11 or later for the kit's own tools** (hooks, commands, collector, mailroom): they read
  `factory.toml` with the standard library's `tomllib`. Agents' project environments stay on Python 3.10;
  the kit never runs inside them.
- Claude Code, git and tmux on the machine that runs the fleet; conda for agents' environments.

## How it changes

- **The kit changes only in Claude Code cloud sessions.** You merge; a project pulls the release with
  `fleet-apply kit vN`.
- **Agents in a factory never edit the kit.** They raise issues by letter to the `issues` mailbox in the
  mailroom's `factory` project. The **millwright**, spawned when needed, installs releases, diagnoses
  problems and writes the bug reports.
- **Project-specific behaviour is the project's contract**, kept in its vault, not here.
- **A release is a factory upgrade.** `CHANGELOG.md` numbers them; v1 to v8 predate this repository.

## Seeding

`seed.sh` copies each part in from where it runs today, scans for secrets, commits, then brings in the
mailroom and the monitor with their histories. Run it on the server: dry run first, then `--apply`. It
never pushes.
