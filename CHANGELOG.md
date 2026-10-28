# Changelog

Each release is one factory upgrade. v1 to v8 happened in ELIOT before this repository existed; they come
from the `factory:` lines of ELIOT's Decision Log, which the monitor's Health screen also reads.

| Version | Date | Upgrade | Kind | State |
| --- | --- | --- | --- | --- |
| v9 | at the tag | The kit: one repository for every factory, seeded from ELIOT | kit | proposed |
| v8 | 2026-10-23 | Four `fleet-*` commands replace pasted install blocks; nothing runs unless the owner types it | installs | proposed |
| v7 | 2026-10-12 | Work orders only from the orchestrator; the vault sends tasks | mail | in force |
| v6 | 2026-10-10 | The fleet move: one name stem per agent, envs, folders | baseline | in force |
| v5 | 2026-10-07 | Work-order numbers in filenames; supersede instead of resend | mail | in force |
| v4 | 2026-10-06 | No reversible questions to the owner; the done-or-blocked digest | mail | in force |
| v3 | 2026-10-05 | Usage gate at 87% of the weekly limit | usage | in force |
| v2 | 2026-09-29 | Write fence installed | safety | in force |
| v1 | 2026-09-28 | The rebuild: review after merge, page caps, mail only when blocked or done | mail | in force |

## v9

The first release from this repository: the kit itself, seeded from ELIOT. It ships no manifest
(`upgrades/v9.toml`): a conversion manifest would have to name ELIOT's files, and the kit stays generic. A
factory takes v9 with `factory apply kit v9`, which installs without an update window. ELIOT's conversion
brings its own change list (PLAN C1).

### What v9 is

- **The kit, seeded from ELIOT.** The kit holds the agent types' bases (`agents/`: charter, settings
  template and `CLAUDE.md` template for the vault, orchestrator, inspector, trade, specialist, crew,
  component and millwright), the method pages (`method/`), the mail protocol and its templates (`mail/`),
  the hooks (`hooks/`: write fence, usage gate, inbox drain, page caps), the owner's commands (`bin/`), the
  mailroom and the monitor. A project's agent is a base plus a short overlay kept in its vault, and
  `CLAUDE.md` is one import line.
- **One `factory.toml` per factory**, read with `tomllib` by every part of the kit. Nothing project-specific
  lives in the kit; a release never overwrites the file.
- **One command.** `install.sh` puts `factory` on the PATH. It runs `init`, `new trade|specialist`,
  `retire`, `up|down|restart|status|envs|attach`, `apply <repo>`, `apply kit vN`, `verify`, `repo-new` and
  `env-promote`, and finds the factory from any folder in the project. `factory init` asks seven questions
  with defaults (`--yes` takes them all). `factory new` takes the folder it is run in. The old `fleet-*` and
  `factory-init` names still work. Every command refuses inside a Claude Code session, and the managed
  settings refuse the owner's commands to every agent under either name.
- **The core agents are implicit.** Every factory has exactly one vault, one orchestrator and one inspector,
  whether or not `factory.toml` names them; a table only overrides their defaults. A new agent joins
  `vault.audiences`, so its own vault folder is in its read folders.
- **Two factories on one machine.** The managed settings hold one fixed entry, a root-owned dispatcher in
  `ops.dispatch_dir`. The registry beside it, `factories.json`, maps each factory's root to its
  `factory.toml` and its **pinned fence**: the release's hooks, copied into `<tools_dir>/hooks` by
  `factory apply kit vN`. The dispatcher finds a session's factory from its project folder, longest root
  first, and runs that factory's own fence. A session under no registered root is let through. A session
  under a root but in no agent's folder may read but not write. An unreadable registry refuses everything.
  `factory apply` changes only its own entry, and refuses a second slug or an overlapping root. Each factory
  has its own seal command, `fleet-seal-<slug>`.
- **Session prefixes.** Each agent's tmux session and `claude -n` name is `launcher.session_prefix` (default
  `<slug>-`) plus its stem. Stems, mailboxes and lanes don't change.
- **The mailroom's file tools.** `files_list`, `files_read` and `files_search` read a project's listed
  `file_roots`, live and read-only. Secrets, keys and `.git` are never served, and a refused path is answered
  as a missing one.
- **Fence: `git rm`** is judged operand by operand as a delete, `--cached` included. Deleting a folder
  judges every settings file, hook folder and factory file inside it, so neither `git rm -r` nor `rm -r`
  can take out a settings file inside a folder.
- **Mailroom and `factory new`: the poke types only the letter's path** (`New mail: <mail folder>/<box>/<file>`),
  never the caller's subject.
- **The update window.** A release with a manifest opens a window in which only the millwright may write
  exactly the listed files; `factory verify` reads each change back and closes it.

### What ELIOT will see at conversion

Settings ELIOT's `factory.toml` must set to keep today's behaviour, because the kit's defaults differ:

| Setting | Kit default | ELIOT sets |
| --- | --- | --- |
| `layout.correspondence` | `mail` | `correspondence` |
| `layout.factory` | the folder holding `factory.toml` | its own layout (the kit's folder is called `factory` in ELIOT) |
| `launcher.session_prefix` | `<slug>-` | `""`: sessions keep their bare names |
| `monitor.tmux_session` | `<session_prefix>monitor` | its current monitor session name |
| `ops.seal_bin` | `/usr/local/sbin/fleet-seal-<slug>` | `/usr/local/sbin/fleet-seal` |
| `fence.hook_dir` | `<tools_dir>/hooks/write_fence` | dropped, to take the default |
| `launcher.env_stamp` | `.factory-env-complete` | `.eliot-env-complete`, or the envs are re-stamped |

Behaviour that changes, whatever the settings:

- **The fence**
  - Today's managed fence entry is replaced by the dispatcher, and ELIOT is registered like any factory.
  - A session started inside ELIOT's root, but in no agent's folder, can no longer write.
  - `factory.toml`, the kit's `hooks/` and the pinned hooks are refused to every agent. The orchestrator
    included: its old right to change the fence is withdrawn.
  - `git rm` of a settings file, and `rm -r` / `git rm -r` of a folder holding one, are refused.
- **The poke** names only the letter's path; the subject is no longer typed.
- **The drain and the status line** take `--config <factory.toml>` from each agent's settings.
- **The monitor**
  - Its default port is 8766, not 8765.
  - Times are in `project.timezone`.
  - `gate.threshold` replaces the threshold file.
  - The millwright is not on its roster.
  - A specialist with no `kind` sits under "other".
  - The kinds and aliases the old code hard-coded come from `factory.toml`.
- **Agents' environment variable.** The agents' mod reads `FACTORY_AGENT`, not the old project-named variable.
- **The mailroom**
  - It reads a factory project from `factory.toml`, so its environment needs Python 3.11+.
  - The explicit form now requires `senders`.
