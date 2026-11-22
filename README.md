# code-factory

A kit for running a fleet of persistent Claude Code agents that build a software project together. Each
agent is a long-running Claude Code session in tmux with one job, its own working directory and its own
mailbox:

- a **vault** that keeps the spec and the board of work,
- an **orchestrator** that turns the board's tasks into work orders,
- **trades** that build, each answering for its crew: one repository or several,
- an **inspector** that accepts the tests, reruns them on every merge, and alone calls a task done.

They coordinate by letters in a shared folder, not by sharing a context. You, the owner, set the goals and
decide what can't be undone. A write fence keeps every agent in its own lane, and a usage gate stops the
fleet before it runs through your weekly limit.

It grew out of running one such factory for a month, and is cut from it: the roles, the mail protocol, the
fence and the commands are the ones that held up.

**Start here:** `./install.sh` puts one command, `factory`, on your PATH. Then
[examples/toy-factory/](examples/toy-factory/) builds a four-agent factory around two tiny repositories, step
by step. Then the [field guide](docs/field-guide.md) for what happens on site, and the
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
| `bin/` | `factory`, the owner's one command, and the scripts behind it |
| `mailroom/` | an MCP server, so a chat session can read and send the fleet's mail |
| `monitor/` | a live dashboard: a collector, a page, and a mod in every session |
| `examples/` | the toy factory |
| `docs/` | the field guide, the architecture, the commands; `docs/build/` is the record of building v1 |
| `skills/` | the design-session skills that drive a factory (not included yet) |

## A factory

A factory lives in your project, never in the kit. `factory init`, run in the project's folder, asks seven
questions (each with a default: Enter takes it) and writes `factory/factory.toml`: the project's name, the
owner, where the vault, the factory's own agents and the mail live, and the timezone. Every factory has a
vault, an orchestrator and an inspector; `factory new trade` adds the rest, one
`[agents.<name>]` table each. Every part of the kit reads that one file; nothing project-specific lives in
the kit. The settings reference is [docs/build/factory.toml.md](docs/build/factory.toml.md).

| `factory ...` | What it does |
| --- | --- |
| `init` | set up a factory: the questions, `factory.toml`, the three core agents |
| `new trade` | add a trade for the folder you're in: one repository, or a folder of them |
| `retire <name>` | retire one; nothing is deleted |
| `up`, `down`, `status`, `attach <agent>` | the agents' tmux sessions |
| `apply kit vN`, `verify` | install a kit release and the fence; read it back |
| `runs`, `run <id>`, `deny <id> "<reason>"` | the commands agents asked you to run: read one exactly as it will run, then run it or say no |
| `run R-n --chain`, `run --batch <name>` | run a request and what runs after it, or a whole batch, in run order, in one go |
| `apply settings` | bring every agent's settings into line with `factory.toml`, each diff shown and asked |
| `watch`, `fresh` | the owner-side loop `factory up` starts: fresh starts for the long-lived agents, pokes about waiting mail |
| `mail sweep`, `mail sweep --old-names` | file finished letters and old notices; deliver letters left under an old name (a dry run unless `--apply`) |
| `table make`, `table install`, `table check` | a marked spec table as a generated file: made, installed byte for byte, checked |

Every command finds the factory from any folder inside the project. Each prints what it will do first, and
none runs inside a Claude Code session.

## How it changes

- **The kit changes only here.** A project takes release `vN` with `factory apply kit vN`; `CHANGELOG.md`
  numbers the releases.
- **Agents never edit the kit.** They write to the factory's `issues` mailbox; the **millwright**, a standing
  agent idle until a letter arrives there, installs releases, keeps the references in repositories' `CLAUDE.md`
  files current, and diagnoses and reports faults.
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
