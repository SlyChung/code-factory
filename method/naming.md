# Naming

> **This page names agents, repositories, sessions, environments and mailboxes.** A project names its
> payloads and files on its own pages.

## One stem per agent

**Every name an agent has derives from one stem:** the agent's table name in `factory.toml`.

| Namespace | Form |
| --- | --- |
| repository directory | `<stem>`, under a trade's folder where one exists (`daemons/<stem>`) |
| tmux session · `claude -n` name (the `SendMessage` address) | `<launcher.session_prefix><stem>`; its mailbox `<stem>` |
| **conda environment** | **`<prefix><stem>`**, the factory's `naming.env_prefix`, so every environment says which project it belongs to. **An agent with no code has no environment,** and gets one only when it has code and a declaration |
| fence lane | the agent's directory. **A lane never covers another agent's repository:** the fence matches by prefix, so a shared parent folder takes one lane per repository |

**A stem is short:** lowercase letters, digits and underscores, starting with a letter
(`naming.stem_pattern`). It says what the agent is, not that it is an agent: `inspector`, not `inspector_agent`.

**Code is out of scope.** A package may be named for what it does, and a rename never rewrites data a
store has already recorded.

**New agents get their names from `factory new`,** which refuses a stem already taken in any
namespace: mailboxes, tmux sessions, environments, fence lanes.

## The Python floor for agents' environments

**Every new environment is created at the factory's floor, `naming.python`.** Nothing existing is
migrated to reach it; an environment above the floor stays as it is, and is noted.

**Each repository's declaration states its own Python version beside its dependencies,** and a rebuild
reads it. A rebuild that assumed the factory's floor would downgrade a repository that runs above it.

**The kit's own tools are separate.** Hooks, commands, the collector and the MCP server need Python 3.11 or
later and never run inside an agent's environment.

## Renaming

**A rename is one planned move, not a drift.** Stop the agents it touches; move each name in every
namespace at once; read every one back; record the old-to-new map where the vault keeps moved paths.
**Mailboxes move with their contents, counted on both sides.**
