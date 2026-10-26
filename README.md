# code-factory

A kit for running a fleet of persistent Claude Code agents that build a software project together. Each
agent is a long-running Claude Code session in tmux with one job, its own working directory and its own
mailbox:

- a **vault** that plans and keeps the specs,
- an **orchestrator** that turns plans into work orders,
- **trades** and **specialists** that build, each in its own repositories,
- an **inspector** that samples what merged.

They coordinate by letters in a shared folder, not by sharing a context. You, the owner, set the goals and
decide what can't be undone. A write fence keeps every agent in its own lane, and a usage gate stops the
fleet before it runs through your weekly limit.

It grew out of running one such factory for a month, and is cut from it: the roles, the mail protocol, the
fence and the commands are the ones that held up.

**Start here:** [examples/toy-factory/](examples/toy-factory/) builds a four-agent factory around two tiny
repositories, step by step. Then the [field guide](docs/field-guide.md) for what happens on site, and the
[architecture](docs/architecture.md) for how the parts fit.

## Requirements

- Linux or macOS with **Python 3.11 or later** for the kit's own tools. They read `factory.toml` with the
  standard library's `tomllib`, and need nothing else. The agents' own project environments can be any
  version; the kit never runs inside them.
- [Claude Code](https://docs.claude.com/en/docs/claude-code), git and tmux on the machine that runs the
  fleet; conda if your agents use environments.
- Node 20 only to run the monitor's tests; the `mcp` package only for the mailroom.
- `sudo`, once per release, to install the fence in Claude Code's managed settings.

## Layout

| Folder | What it holds |
| --- | --- |
| `agents/` | one folder per agent type: its charter, its `CLAUDE.md` and settings templates; the overlay template |
| `method/` | the rules every agent loads: roles, done, testing, failure modes, naming, what agents decide alone |
| `mail/` | the mail protocol and letter templates |
| `hooks/` | the write fence, the usage gate, the inbox drain, the page-size check, and the settings reader |
| `bin/` | `factory-up` (the launcher), `factory-init`, and the owner's `fleet-*` commands |
| `mailroom/` | an MCP server, so a chat session can read and send the fleet's mail |
| `monitor/` | a live dashboard: a collector, a page, and a mod in every session |
| `examples/` | the toy factory |
| `docs/` | the field guide, the architecture, the commands; `docs/build/` is the record of building v1 |
| `skills/` | the design-session skills that drive a factory (not included yet) |

## A factory

A factory is a folder beside the kit with one `factory.toml`: the project's name and root, the owner, where
the vault and the mail live, and one `[agents.<name>]` table per agent with its type and directory. Every
part of the kit reads it; nothing project-specific lives in the kit. The settings reference is
[docs/build/factory.toml.md](docs/build/factory.toml.md).

## How it changes

- **The kit changes only here.** A project takes release `vN` with `fleet-apply kit vN`; `CHANGELOG.md`
  numbers the releases.
- **Agents never edit the kit.** They write to an `issues` mailbox; the **millwright**, an agent started
  for the job, diagnoses faults and installs releases.
- **Project-specific behaviour is the project's contract**, kept in its vault, not here.

## Tests

```
python3 -m unittest discover -s tests          # the kit: hooks, commands, mailroom, the toy factory, the deny-list
(cd monitor && python3 -m unittest discover -s tests && node --test tests/ && cd mod && node --test test/)
python3 tests/check_history.py                 # no personal value in any commit
```

CI runs all three, and a secret scan, on every pull request.

## License

Private for now. A public copy, under MIT, comes later.
