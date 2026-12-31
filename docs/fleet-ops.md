# Fleet ops commands

`factory apply` and `factory repo-new` run the first two of these under their old
names, which keep working; the managed settings refuse both names to every agent.

Four commands that turn the recurring "needs your hands" install letters into one command each, with
mechanical checks in place of a diff review. Nothing runs unless the owner types the command.

| File | What |
|---|---|
| `bin/fleet-apply` | `fleet-apply <repo> [--commit SHA] [--yes]`: install one registered repo's cron block or units. `fleet-apply kit ...`: install a kit release (`bin/fleetkit.py`) |
| `bin/fleet-repo-new` | `fleet-repo-new <room> <name> [<name> ...] [--dir <folder>] [--test "<command>"]`: make new spaces, each a repository with an empty first commit and its `[spaces.<name>]` |
| `bin/fleet-seal` | `sudo /usr/local/sbin/fleet-seal-<slug> <path>` (`ops.seal_bin`, one per factory): set append-only under the seal root. A template: the installed copy is rendered from it. Imports nothing from the kit |
| `bin/fleetlib.py` | Shared by the first three: the guards, the run log, the registry loader, the settings; `render_seal()` |
| `bin/tests/test_fleet_ops.py` | `python3 -m unittest discover -s bin/tests` (fake `crontab`, `conda`, `systemctl`; a throwaway factory tree; nothing live) |
| `docs/examples/fleet-registry.json` | An example registry with invented repositories |

Exit codes: `0` ok, `2` refused (nothing changed), `1` error. All four refuse when `CLAUDECODE` is set.
Standard library only; `#!/usr/bin/python3`; LF only; no absolute home path in any file.

## Settings

The first three read the factory's `factory.toml` through `hooks/factory_config.py`: `$FACTORY_TOML` if set,
else `factory.toml` beside the kit. **A file that cannot be read, or lacks a required key, stops the
command with exit 1 before any work.** Nothing is logged then, because the log's place is itself a setting.

| Setting | Default | Used by |
|---|---|---|
| `project.root` | required | every relative path below; repo keys in the registry |
| `ops.registry` | `<layout.tools_dir>/fleet/registry.json` | `fleet-apply` |
| `ops.run_log` | `<project.data_dir>/primary/fleet-ops/fleet-ops.log` | all three |
| `[agents.<stem>].dir`, `[spaces.<name>]` | the rooms, and the spaces in them | `fleet-repo-new`, which writes the second |
| `naming.env_prefix`, `[agents.<stem>].env` | `<slug>_`; `auto` for trades | `bin/versions.py`: the environments' names |
| `naming.python` | `3.10` | `bin/versions.py`: the Python of every environment |
| `ops.system_python` | `/usr/bin/python3` | `fleet-apply` runs the crontab installer with it |
| `ops.installer_path` | `tools/install_crontab.py` | `fleet-apply`, inside each repo |
| `ops.conda_envs_dir` | `~/miniconda3/envs` | `fleet-apply`, where a cron interpreter may live |
| `versions.*` | see `docs/build/factory.toml.md` | `bin/versions.py` |
| `ops.seal_root` | `<project.data_dir>/primary` | rendering `fleet-seal` (not read by it) |

Relative paths are relative to `project.root`; `~` and `$VARS` expand.

## Registry

```
{ "format": 1,
  "crontab_installer": { "version": 1, "canonical_repo": "<repo key>",
                         "sha256": "<the canonical installer>", "accepted_variants": [] },
  "repos": { "<path relative to project.root>": <entry>, ... } }
```

An entry is `{"kind": "crontab", "block": "<marker name in deploy_crontab.txt>"}`, or
`{"kind": "unit:<dry-run command>", "apply": ..., "units": [...]}`, or `{"steps": [<entry>, <entry>]}` for a
repo with both (run in order). For a unit step the command runs in the repo with `{ROOT}` and `{HOME}` filled
in; `--apply` is appended to apply it, unless `"apply": "run-printed-until:<line>"`: for an installer that only
prints commands, the printed lines before `<line>` are run with `sh -e` and the rest never are. `units` are the
names `systemctl --user status` shows afterwards.

`accepted_variants` lists extra sha256 values to treat as canonical. The global list applies to every repo;
a `crontab` entry may carry its own list, which applies to that repo only. Which repositories there are is not
in the registry: it is `[spaces.<name>]` in `factory.toml`. See `docs/examples/fleet-registry.json`.

## fleet-apply: the checks, in order

1. The repo is in the registry.
2. Clean tree (untracked files count), HEAD on `main` and not detached, HEAD equal to `--commit` (a 7 to 40
   digit prefix) when given. **All before anything runs.**
3. `crontab`: the installer at `ops.installer_path` has the canonical sha256. The deploy block is named for the
   registered pipe. The dry run's `installing` lines equal `deploy_crontab.txt`'s block, its `removing` lines
   equal the installed block exactly, and its `preserved` lines equal every other job line of `crontab -l`: a
   dry run that touches another pipe's block is refused. Every added or changed job line must have an
   interpreter under `ops.conda_envs_dir` or inside the repo, a script or `-m` module inside the repo, and
   stdout and stderr sent to files inside the repo (`2>&1` is fine). Refused: pipes, `;` after
   non-assignments, `&`, `<`, command substitution, `%`, `cd` out of the repo, bare interpreter names and
   unset variables. Allowed around the command: `cd`, `NAME=value`, `set -a`, `. ./file`, and
   `flock`/`timeout`/`nice`/`nohup`. Each failing line is printed; the log carries the reason, not the line.
   Then `--apply`, then a check that the lines outside the block are unchanged, then the block as `crontab -l`
   shows it. A block already installed is reported and not rewritten.
4. `unit:`: runs the dry-run or print step, shows it, prints `NOT VERIFIED: repo-specific installer`, waits
   for `y` (or `--yes`), applies, prints `systemctl --user status`.

What text cannot check: a symlink inside the repo that leads out is caught for scripts and redirect targets,
not for the interpreter (a venv's python is one). A line can still do harm from inside a repo script; the
check is that it stays in the repo, not that the repo is trusted.

`fleet-apply kit <args>` hands `<args>` to `fleetkit.body(args, ctx, config)` inside the same guards: the
`CLAUDECODE` refusal, the settings check, the run log. Its own checks are in the kit-release docs.

## fleet-repo-new

v2.0.0 (part 2, K1). The room is the stem of the agent that works there, and its folder must exist. A name is a
lowercase letter, then letters, digits, `-` and `_`, 64 at most. Refused, with nothing created for any name in the
call: a bad name, a duplicate, a name that is a space's or an agent's already, a folder that is there, a `--dir`
outside the room's folder or inside a repository, a room's folder that is a repository itself and holds no space
yet (`--room-in-git` says it is only the folder they are in), and an entry `factory.toml`'s own reader refuses. Then per name:
`mkdir`, `git init -b main`, `git commit --allow-empty -m "<name>: empty first commit"`, its page (`CLAUDE.md`, from the
kit's template, for you to fill in) in a second commit, with your git identity, and
`[spaces.<name>]` at the end of `factory.toml`. If git or the entry fails, the directory it just made is removed. The
merge trigger is on it from the next `factory apply kit`.

## Each order's copy, and the merge

`bin/copies.py` and `bin/merging.py` (v2.0.0). `method/merging.md` is the agents' page; this is what the owner sees.

- **Where things are:** a copy is `<layout.copies_dir>/<space>/<the order's full name>`, a git work tree of the space on a branch of that
  name. `factory copy <wo>` prints it. `factory check` names one nothing owns (`copy.unowned`).
- **`factory watch` starts `merging.py work <space>`** when a space has a confirmed order, one process a space, one order at a time. A
  halt stops it at the next step; begun again, it goes on where it was. `<tools_dir>/merging/<space>.log` holds what each suite said,
  and `merged.jsonl` beside it a line for each merge.
- **A space's own folder is the kit's to write:** keep it on its branch with nothing uncommitted, or its merges wait and Health says so.
  A change of yours: commit it there, on its branch; the next merge takes it in, and the inspector gets a merge order for it.
- **A space needs `spaces.<name>.test`.** With none its merges wait.
- **When the scan stops an order,** the letter to the vault says the place and the kind. `spaces.<name>.scan_allows` passes a path over
  (a message: `commit/<its number in the letter>`);
  `factory board free <wo>` gives the order back to its room.

## The push, and its key

`bin/pushing.py` and `bin/fleet-push` (v2.0.0). After a merge the watcher pushes the space's branch, and the versions' tags, to
`spaces.<name>.remote`. A failed push stops no work: it is tried again after 5 minutes, then 10, up to an hour, and is red on Health after
`board.push_red_hours`. With no remote set nothing is pushed, and Health says so once.

- **`factory push key --expires <YYYY-MM-DD>`** is the one command, from your own shell: it installs the helper, what it may push and one
  sudoers line, by sudo, then asks for the key and never shows it. Run it again for a new key. `factory push setup` does the first part alone,
  after a change of a remote or for remotes that are folders. `factory push` shows how each space stands.
- **The key is a fine-grained personal access token of GitHub's:** owner of the repositories, only the repositories you choose, Contents read
  and write, and Workflows read and write if a space has files in `.github/workflows`. GitHub's deploy keys open one repository each and never
  expire; a token opens many and lasts up to a year, or for as long as you say. The kit cannot read its last day, so you tell it; its last
  week is on Health.
- **No agent can read or use it.** Agents run as your own user, so the key is root's (`<ops.dispatch_dir>/push/<slug>/key.json`, mode 0600). The
  helper takes a space's name and nothing else: the branch, the tags (`v1.2.3` only) and the remote are in a file of root's beside it. It refuses a
  call with a Claude Code session among its callers, never forces and never deletes. git never opens a space as root, as a repository's own
  settings can name a program to run: it reads the space as you, and pushes from a bare repository of root's.
- **A space whose orders have no copies (`own_copies` off) is not pushed:** what is on its branch may be unconfirmed. Push it yourself.
- **What a caller with no session among its parents could still do** is what the watcher does: push what the branch holds, a version's tag
  it wrote itself among it, unscanned. No agent's session can, and a space's own code run by the kit cannot. So the kit scans
  again what no push has carried, your own commits there too, before it asks for a push.
- **The first push scans the whole history,** as the kit believes no local record of what a remote has. What an old commit holds, and is long
  known or dead, you allow by its place in `spaces.<name>.scan_allows`; take it out again once the first push is through.
- **Before you change `ops.dispatch_dir`, `ops.push_bin` or `ops.sudoers_dir`,** take the remotes out and run `factory push setup`: it takes the key,
  the helper and its line away from where they are. After the change nothing knows the old places.
- **A space that keeps files in Git LFS is not pushed by the kit,** as its push would carry their names only. Health says so: push it yourself.
- **The helper connects directly:** it takes no proxy and no certificate of your own from your settings, as whoever runs as you could set them. Behind a
  proxy, use a folder as the remote and send it on yourself.
- **A remote that is a folder runs none of its hooks at a push:** any agent could write one there, and it would run as you, outside every session.
- **A remote that has moved on** (somebody pushed there) refuses the push. Bring its commits into the space's own folder yourself, on its branch.
- **GitHub runs no tests for the factory:** switch Actions off for these repositories, or leave them without workflows on a push.

## The versions, and each room's environment

`bin/versions.py` (v2.0.0). One file, `versions.file`, lists every library of the project at one version and which rooms have it.
Each room's environment is built from it. The kit writes the file; nobody edits it.

- **A change is an order:** `factory board add version <library>==<version> --why "<why>"` (the planner's, or a trade's for its own
  room). `factory watch` starts `versions.py work`, one change at a time: a new environment beside the one in use for each room
  that has the library, then the suite of every space in those rooms on it (`spaces.<name>.test`, in a copy of its branch; the environment is
  closed to writing by then, so a test command that installs fails). All
  green, the new ones take over in one write. Any red, nothing changes and the order goes back to the planner with each space
  that failed. `<tools_dir>/versions/logs/<n>.log` holds all of it.
- **`factory versions`** shows the list, each room's environment and the libraries new today. **`factory versions back`** puts the set
  before this one in use again, the whole product at once.
- **Where things are:** environments are `<ops.conda_envs_dir>/<naming.env_prefix><room>__<n>`, never changed once built.
  `<naming.env_prefix><room>` beside them is a link to the one in use: write that name in a cron line. A service that
  runs on goes by it only at its start, or its later imports come from the next one: `ExecStart=/bin/sh -c 'exec "$(readlink -f
  <the link>)/bin/python" -m <it>'`, and a restart takes it to the new one. What is in use is
  in `<tools_dir>/versions/state.json`.
- **A session keeps the environment it started on.** Its room takes no new order until the one in its hand is done or put down; then
  the kit starts it again on the new one, and an order put down goes on there. An old environment goes once no process, session or order uses it and it is not the set before.
- **The parts of a library a space declares** (`uvicorn[standard]`) are installed with it. One declared later is named by `factory check`;
  asking for the version the library has builds the room again with it.
- **Another `naming.python`** builds every room again with the next change of version, all together; `factory check` says so until then.
- **No room on the disk, or an error nobody expected:** nothing changes, Health says so, and it is tried again every `versions.retry_minutes`.
- **At the start of a project** the file may be written by hand, before the first `factory up` builds the first environments from it.

## fleet-seal

`bin/fleet-seal` is a **template**. Its `SEAL_ROOT` and `LOG_PATH` lines hold placeholders, and while they do,
every call is refused. It runs as root, so it must not import code or read a file an agent can write: the
installer renders a copy with `fleetlib.render_seal(template, seal_root, log_path)`, which fills in both
paths and refuses (renders nothing) unless each is absolute and normalised, has no quote, backslash, newline,
NUL or `@`, and the log lies below the seal root. Pass it `ops.seal_root` and `ops.run_log`, both resolved.

Install the rendered copy **root-owned, mode 0755, in `/usr/local/sbin/`**, outside every agent's write
reach (`install -o root -g root -m 0755`), never as a symlink into the kit, with one sudoers line for that
absolute path.

It accepts exactly one path. It refuses `..`, anything not under the seal root, anything that does not exist,
the seal root itself, anything that is neither a regular file nor a directory, and any symlink at or above the
path below the seal root. It also refuses unless it runs as root with `SUDO_USER` naming a known user. The
path is walked with `O_NOFOLLOW` descriptors and the flag is set on the descriptor of the inode that was
checked, so a swap after the check changes nothing.

It does not call `chattr`: chattr refuses a `/proc/self/fd` path, so a call would re-open the path after the
check and leave a swap window. It ORs `FS_APPEND_FL` into the flags with the ioctl chattr itself uses
(`FS_IOC_GETFLAGS`/`SETFLAGS`), then prints `lsattr -d`. The effect is `chattr +a`. **No code path clears a
flag**; a test reads the source for that.

## Run log

One file, `ops.run_log`. Tab separated, LF, one line per run:

`<UTC time, ...Z>\t<script>\t<arguments as a JSON list>\t<repo commit or ->\t<ok | refused: reason | error: reason>`

A collector reads it with `split("\t")` and `json.loads(field[2])`. It holds no file contents; a refusal's
reason names the rule, not the offending cron line. The log is checked appendable before any work (if it is
not, exit 1 and nothing is done) and appended once at the end. Usage errors are logged as refusals; `--help`
is not logged.

Seal the log with `sudo fleet-seal <that file>` once it exists: appends still work (`O_APPEND`), and nothing
can be rewritten. `fleet-seal` writes its own line in the same shape, as root, without following symlinks,
and hands any file or directory it creates to the sudo user. It logs only once rendered and with a known
`SUDO_USER`, so its `CLAUDECODE` refusal outside sudo is not logged; the other three log theirs.

## Keeping agents out

The scripts refuse when `CLAUDECODE` is set. The managed settings, which `fleet-apply kit` generates from the
config, add a `Bash` hook that refuses any command whose text names one of the four. A text rule cannot see a
script that calls one; the scripts' own refusal is the second control.

## Not verified by the tests

The suite does not run a real `crontab`, `systemctl`, `conda`, `sudo` or the set ioctl. The get ioctl runs
on a temp file. 