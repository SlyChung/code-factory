# Naming

> This page names agents, repositories, sessions, environments and mailboxes. It names the work, its commits and its letters
> too, and every other page points here. A project names its payloads and files on its own pages.

## The work

| Thing | Name | Its identity |
| --- | --- | --- |
| phase | `p3`; one added between two others takes a letter, `p8b` | the same |
| goal | `p3-clock` | its name |
| task | `p3-t212-work_room` | `t212` |
| work order | `p3-t212-wo27-keep-old-store`; with no task, `wo28-mail` | `wo27`, `wo28` |
| question, run request, gap | `p3-t212-q44`, `p3-t212-run12`, `p3-t212-gap115` | `q44`, `run12`, `gap115` |
| requirement | the spec's `clock-store-commits-r1`, a task's own `t212-r1`, a goal's `p3-clock-r1` | the same |

- **The number is the identity, the words are a label.** The kit gives the numbers, one counter for each kind for the whole
  project, and never one twice. You give the words.
- **Every command takes either form,** `wo27` or the full name. An old label still finds its item, and the answer shows the
  name it has now.
- **Write the full name** in a letter, a brief, a report and a commit. A subagent's description starts with the short
  form, `wo27: ...`: the kit reads it back.
- **A task's last part is its owner's stem.** One task has one owner; work for two is two tasks. `factory board set <task>
  owner=<stem>` gives it away, its open orders with it, and is refused while one of them is picked or reported.
- **An order's last part says what it does,** two to five words, by whoever files it.
- **The phase in a task's or an order's name is where it was filed.** Carried to a later phase, it keeps its name; its note
  and the screens show the phase it is in now.
- **A goal is renamed, or moved to another phase, only until its phase is signed open:** `factory board rename <goal> <new
  name>` changes every place that names it at once. The former name still finds it.
  No goal's name begins another's (`p3-clock`, `p3-clock-store`): a letter about the one would read as about the other.
- **Phases sort 8, 8b, 9, 10.** There are no decimals.

## Commits and letters

- **A commit's message names its order in full,** so a repository's history reads without the board. The kit's hook refuses
  one that gives the number alone.
- **A letter, and a run request, is `YYYY-MM-DD-<sender>[-<t212 or wo27>]-<slug>.md`:** the order's number when it is about
  one, which says its task; else the task's; neither when it is about neither, never a made-up one. One about a goal begins
  its slug with the goal's name.
- **No other word of a slug looks like a number,** `t3` or `wo7`: write `t-3`. The fence refuses a letter of another shape.

## A space

**A space is one repository, named once in the factory:** `[spaces.<name>]` in `factory.toml`, a lowercase letter, then
letters, digits, `-` and `_`. `clock-store` and `clock_store` are one name. A task names its space, never the agent: the
space's room says who gets the order.

## The kit's version

**A release of the kit is three numbers, always: `v2.0.0`.** `v2.0` is refused. The first number says a fresh install or work of
the owner's, the second that something was added and `factory apply kit` installs it, the third that it only fixes. They are
counted, not read as decimals: v2.10.0 comes after v2.9.0. The first generation, `v1` to `v21.11`, is no release any more: its tags stay,
and nothing is installed over a factory that runs one.

## The project's version

**What a factory builds has a version of three numbers, and it follows the phases.** The kit makes it; nobody writes one by hand.

- **Closing phase 3 makes `0.3.0`.** On the owner's signed close the kit records it on the board with the commit of every
  repository, and tags each of them there, `v0.3.0`. **No agent tags:** the fence refuses it.
- **A phase with a letter, or one closed after a later one, raises the last number:** 8b after `0.8.0` makes `0.8.1`. A version never goes
  down.
- **Only the owner makes `1.0.0`,** by `factory board sign 1.0.0`. It shows what he wrote down for it (`project.version_one`) and
  which of that is not proven. From there each closed phase raises the middle number; the record says which phase it was.
- **A project that arrives part way** starts at `project.version` in `factory.toml`.
- **No tag is moved.** A close is refused while a repository has that tag at another commit. A tag that could not be made is made later, at
  the commit recorded, and Health names it until then.

## One stem per agent

**Every name an agent has derives from one stem:** the agent's table name in `factory.toml`.

| Namespace | Form |
| --- | --- |
| the agent's directory, its room | `<stem>`; its spaces, one repository each, are at any depth inside it |
| tmux session · `claude -n` name (the `SendMessage` address) | `<launcher.session_prefix><stem>`; its mailbox `<stem>` |
| conda environment | `<prefix><stem>`, the factory's `naming.env_prefix`: the room's one in use, a link to `<prefix><stem>__<n>`. **An agent with no code has no environment,** the vault or the planner |
| fence lane | the agent's directory. **A lane never covers another agent's repository:** the fence matches by prefix, so a shared parent folder takes one lane per repository |

A stem is short: lowercase letters, digits and underscores, starting with a letter
(`naming.stem_pattern`). It says what the agent is, not that it is an agent: `inspector`, not `inspector_agent`.

Code is out of scope. A package may be named for what it does, and a rename never rewrites data a
store has already recorded.

**New agents get their names from `factory new`,** which refuses a stem already taken in any
namespace: mailboxes, tmux sessions, environments, fence lanes.

## One set of versions

**The whole product agrees on its versions.** One list has every library, the project's own shared ones too, each at one version,
and each room's environment is built from it. **Every new environment is created at the factory's floor, `naming.python`.** The kit
writes the list and the environments; no agent installs into one.

**A change of version is an order of its own,** `factory board add version`: the kit tests every space of the rooms that have the
library, and changes all of them or none. An order ends on the environment it began on.

**Each repository's declaration states its own Python version beside its dependencies,** and leaves the libraries' versions to the
list. What it does state has to allow `naming.python` and the list, or `factory check` names it.

**The kit's own tools are separate.** Hooks, commands, the collector and the MCP server need Python 3.11 or
later and never run inside an agent's environment.

## Renaming

**A rename is one planned move, not a drift.** Stop the agents it touches; move each name in every
namespace at once; read every one back; record the old-to-new map where the vault keeps moved paths.
**Mailboxes move with their contents, counted on both sides.**
