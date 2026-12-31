# Architecture

The kit is one repository. A factory is a folder beside it with a `factory.toml`; every part of the kit
reads that file, and nothing else, for what differs between projects.

```mermaid
flowchart LR
  owner([owner]):::person
  design([design session<br/>claude.ai]):::person

  subgraph machine[the owner's machine]
    direction LR
    mcp[factory's<br/>MCP server]
    subgraph factory[a factory: factory.toml]
      direction TB
      mail[(mail/<br/>one mailbox per agent)]
      vaultdir[(vault/<br/>specs, records, overlays)]
      vault[vault]
      plan[planner]
      insp[inspector]
      trades[trades<br/>each answering for its crew of repositories]
      crews[subagents<br/>test-maker, implementation, review, triage]
    end
    subgraph kit[the kit]
      direction TB
      charters[agents/ charters<br/>method/ rules]
      hooks[hooks/<br/>fence · gate · drain · caps]
      bin[bin/factory<br/>init · new · up · apply]
      monitor[monitor<br/>collector · page · mod]
    end
    managed[[managed settings<br/>root-owned]]
  end

  design -- reads --> mcp
  owner -- runs --> bin
  owner -- watches --> monitor
  mail <--> vault & plan & insp & trades
  vault -- the spec --> plan -- the board and work orders --> trades --> crews
  trades -- done reports, on the board --> insp
  insp -- done or not --> vault
  vault --- vaultdir
  charters -. imported by every agent's overlay .-> vaultdir
  managed -- the fence on every write --> factory
  bin -- installs --> managed
  monitor -. reads .-> mail
  classDef person fill:#fff,stroke:#888
```

## How an agent is assembled

Each agent's working directory holds a one-line `CLAUDE.md`:

```text
<agent>/CLAUDE.md           @<vault>/_roots/<agent>.md        the overlay: this project's facts, kept by the vault
  └ overlay, first line     @<kit>/agents/<type>/charter.md   the type's charter: the kit's rules for the role
```

and a `.claude/settings.json` rendered from `agents/<type>/settings.template.json`: the model, the context
size, the inbox drain on Stop, the usage meter on the status line, and the folders the agent may read.
`factory init` and `factory new` render both, and the settings name the factory's `factory.toml`
(`FACTORY_TOML`), so every hook reads the same file. The fence is not in these files: it is in the managed
settings, which no agent can edit, so it binds every session on the machine.

## The parts

| Part | Where | Runs when | Reads |
| --- | --- | --- | --- |
| Write fence | `hooks/write_fence/` | before every write or shell command, every session | `factory.toml`, the usage meter, the update window |
| Read hook | `hooks/read_fence/` | after the fence, before every read or shell command | `factory.toml` |
| Usage gate | `hooks/usage_gate/` | inside the fence; the status line writes the meter | the meter |
| Inbox drain | `hooks/drain_inbox/` | after every turn (Stop hook) | the agent's mailbox |
| Page caps | `hooks/capcheck/` | the vault's pre-commit | the vault's pages |
| The owner's command | `bin/factory` (`install.sh` links it onto PATH); the scripts behind it in `bin/` | when the owner runs it; never inside a session | `factory.toml`, the registry |
| Launcher | `bin/factory-up`, as `factory up`, `down`, `status` | when the owner runs it | `[agents.*]`, `[launcher]` |
| The factory's MCP server | `factory_mcp/` | in tmux, started by `factory up` | `[mcp]` in `factory.toml`, the figures the collector writes |
| The owner's tracker | `bin/desk.py`, `bin/tracker.py`, in a process of its own beside the watcher | when something waits on the owner, and every five minutes for his documents | `[tracker]` and `[desk]` in `factory.toml`, the board ([tracker.md](tracker.md)) |
| Monitor | `monitor/` | a collector in tmux, a page in a browser, a mod in each session | `factory.toml`, the mail, the meter, the mod's events |

## A kit release

The kit changes only in its own repository. A project takes release `vN` with `factory apply kit vN`: the kit
checks out the tag, the managed settings and the seal command are reinstalled if they changed, and if the
release lists changes to agents' files (`upgrades/vN.toml`, see `upgrade-toml.md`), the fence opens an
**update window**: for two hours the millwright may write exactly those files. It makes the changes and
reports; `factory verify` reads each one back and closes the window.

## Settings

`docs/build/factory.toml.md` lists every key, its default and what reads it. Paths are relative to
`project.root`; the root itself, if relative, to the folder holding the file. Secrets never go in it: the
MCP server's comes from its environment or its secret file.
