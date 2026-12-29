# code-factory

A kit for running a fleet of Claude Code agents that build a software project together. Each agent is a Claude
Code session in tmux with one job and its own working directory. They coordinate through a board of work orders and
letters in a shared folder, not a shared context. You, the owner, set the goals and decide what can't be undone.

![The dashboard's Board screen, from the monitor's sample data](docs/images/board.png)

*The monitor's Board, from its invented sample data: a goal's tasks, what holds each up, and its work orders.*

## Is it for you

It is for someone who uses Claude Code and wants several agents on one project for weeks: a spec that outlives
any session, work handed over in writing, tests accepted before code.

It is **a personal project that one factory runs on**, published as is. Settings, letter shapes and commands
change between releases; [CHANGELOG.md](CHANGELOG.md) is the record. It runs on one Linux or macOS machine, under
your own Claude Code account, with no hosted service.

## Who is on site

- a **vault** keeps the spec, and never reads the code. It decides; two disposable workers, a
  **scribe** and a **mail clerk**, write its pages and file its letters ([method/vault-workers.md](method/vault-workers.md)).
- a **planner**, started by the kit for one job a session, plans the board from the spec and writes each task's work
  orders, carrying its requirements word for word; what it cannot plan is a gap
  ([agents/planner/charter.md](agents/planner/charter.md), [method/planning.md](method/planning.md)).
- **trades** build, one per crew of repositories, through their own subagents.
- an **inspector** accepts the tests before any code, reruns them on every merge, and alone calls a task done.
- a **millwright**, idle until needed, installs releases, mends faults and restarts what is down.

**The kit holds the floor.** It moves each order through its statuses on the agents' board commands, sets each
task's state, and clears each agent for the next job on its list
([method/board.md](method/board.md), [method/the-loop.md](method/the-loop.md)).

**You decide what runs.** An agent never runs an install or anything as root: it files a run request, and you
read it in `factory runs` as it will run, then run or deny it; a shape you approved before can stand approved
(`factory standing`) ([method/how-the-factory-works.md](method/how-the-factory-works.md)).

**What keeps it safe:** a write fence in Claude Code's managed settings keeps each agent in its lane, a read hook
keeps the vault out of the code, and a usage gate stops the fleet before your weekly limit.

## Try it

```sh
git clone https://github.com/SlyChung/code-factory
cd code-factory
./install.sh
```

`install.sh` puts one command, `factory`, on your PATH. Then
[examples/toy-factory/](examples/toy-factory/) builds a four-agent factory around two tiny repositories, the steps
`tests/test_toy_factory.py` runs (not the clone, real sessions (`factory up`), or the fence's `sudo` install). Then the [field guide](docs/field-guide.md) says what
happens on site, and the [architecture](docs/architecture.md) how the parts fit.

## Requirements

- Linux or macOS, **Python 3.11+** (standard library only), [Claude Code](https://docs.claude.com/en/docs/claude-code),
  git and tmux; conda if your agents use environments.
- Node 20 only for the monitor's tests; the `mcp` package only for the MCP server.
- `sudo`, once per release, to install the fence in Claude Code's managed settings.

## A factory

A factory lives in your project, never in the kit. `factory put-together <plan.toml>` makes a whole one from a plan file
(`factory put-together --example` prints one to fill in): it does what needs root or a key, starts the millwright, and the
millwright does the rest. Or by hand: `factory init` asks seven questions and writes
`factory/factory.toml`, the whole configuration, and the core agents; `factory new trade` adds the rest. The settings reference is [docs/build/factory.toml.md](docs/build/factory.toml.md).

| `factory ...` | What it does |
| --- | --- |
| `put-together <plan.toml>` | make a whole factory from one plan; `--dry-run` says what it would do |
| `init` | set up a factory: the questions, `factory.toml`, the core agents |
| `new trade` | add a trade for the folder you're in: one repository or several |
| `retire <name>` | retire one, deleting nothing |
| `up`, `down`, `restart`, `status`, `envs`, `attach <agent>` | the agents' tmux sessions |
| `apply kit vN`, `verify`, `window check` | install a kit release and the fence; read it back |
| `repair` | the millwright's fixes and restarts |
| `runs`, `run <id>`, `deny <id> "<reason>"` | commands agents asked you to run: read one as it will run, then run it or say no |
| `run <number> --chain`, `run --batch <name>` | a request and what follows it, or a batch, in one go |
| `watch`, `fresh` | the loop `factory up` starts: the floor, each agent's list, mail |
| `board <command>` | the board: read it; each change is one command |
| `check vault` | check the spec and the board; read-only |
| `order`, `floor`, `standing`, `here`, `poke`, `trial`, `repo-new`, `env-promote`, `spec apply`, `housekeep`, `ledger repair`, `rehearsal`, `probe`, `halt`, `resume`, `monitor devices`, `monitor front-door`, `mailbox new`, `mcp settings`, `usage check`, `help` | the rest: `factory help` |
| `mail sweep`, `mail sweep --old-names` | file finished letters; deliver those left under an old name |
| `table make`, `table install`, `table check` | a marked spec table as a generated file |

Each prints what it will do first, and refuses inside a Claude Code session.

Two parts are optional: the **monitor**, a live dashboard ([monitor/](monitor/)), and the factory's **MCP
server**, so a chat session can read and send its mail ([factory_mcp/](factory_mcp/)). Both listen on `127.0.0.1`
unless a setting says otherwise, with no default password: the
[field guide](docs/field-guide.md#what-keeps-it-safe) names the settings.

## Layout

| Folder | What it holds |
| --- | --- |
| `agents/` | one folder per agent type: charter, settings templates, subagents, skills |
| `method/` | the rules every agent loads |
| `mail/` | the mail protocol and letter templates |
| `hooks/` | the write fence, the read hook, the usage gate, the inbox drain, the page-size check |
| `bin/` | `factory` and the scripts behind it |
| `testing/` | the pytest plugin that ties each test to the requirement it proves |
| `upgrades/` | each release's changes to agents' files |
| `docs/` | the field guide, the architecture; `docs/build/`, the build record |

## How it is built

The kit changes only here; a factory takes release `vN` with `factory apply kit vN`. Agents never edit the kit:
they report to their factory's `issues` mailbox, and a fix is a new release or a repair.

A release starts as a brief written in a design chat. A Claude Code cloud session builds it, tests first, and
opens a pull request with real test counts; the owner reviews and merges. The plan, the progress log and the questions parked for later are in [docs/build/](docs/build/README.md).

The kit grew out of one factory, "the first factory" in the record. It is named in `docs/build/`, the CHANGELOG
and the history, never in the kit's own folders; a test keeps it so.

## Tests

```
python3 run_tests.py                           # all six suites in parallel, one result (.test-run/result.json)
python3 run_tests.py --changed origin/main     # quick: what changed
python3 run_tests.py --serial                  # each suite whole, one after another
python3 tests/check_history.py                 # no personal value in any commit
```

Run it as an ordinary user, not root. CI does the quick run on a pull request, the full one on
`main`. See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change, [SECURITY.md](SECURITY.md) to report a weakness.

## License

MIT: see [LICENSE](LICENSE).
