# Fleet ops commands

`factory apply`, `factory repo-new` and `factory env-promote` run the first three of these under their old
names, which keep working; the managed settings refuse both names to every agent.

Four commands that turn the recurring "needs your hands" install letters into one command each, with
mechanical checks in place of a diff review. Nothing runs unless the owner types the command.

| File | What |
|---|---|
| `bin/fleet-apply` | `fleet-apply <repo> [--commit SHA] [--yes]`: install one registered repo's cron block or units. `fleet-apply kit ...`: install a kit release (`bin/fleetkit.py`) |
| `bin/fleet-repo-new` | `fleet-repo-new <room> <name> [<name> ...] [--dir <folder>] [--test "<command>"]`: make new spaces, each a repository with an empty first commit and its `[spaces.<name>]` |
| `bin/fleet-env-promote` | `fleet-env-promote <env> [--rollback] [--allow-missing-editables]`: replace a live conda env with a rebuilt one |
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
| `naming.env_prefix`, `[agents.<stem>].env` | `<slug>_`; `auto` for trades | `fleet-env-promote` |
| `naming.python` | `3.10` | `fleet-env-promote` |
| `ops.system_python` | `/usr/bin/python3` | `fleet-apply` runs the crontab installer with it |
| `ops.installer_path` | `tools/install_crontab.py` | `fleet-apply`, inside each repo |
| `ops.conda_envs_dir` | `~/miniconda3/envs` | `fleet-apply`, where a cron interpreter may live |
| `ops.rebuild_script` | none: `fleet-env-promote` refuses until it is set | `fleet-env-promote` |
| `ops.rebuild_python` | `/usr/bin/python3` | `fleet-env-promote` runs the rehearsal with it |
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
`mkdir`, `git init -b main`, `git commit --allow-empty -m "<name>: empty first commit"`, with your git identity, and
`[spaces.<name>]` at the end of `factory.toml`. If git or the entry fails, the directory it just made is removed. The
merge trigger is on it from the next `factory apply kit`.

## fleet-env-promote

Refuses a name that is not the env of some `[agents.<stem>]` table (`<naming.env_prefix><stem>` for `env =
"auto"`, or the name an agent sets outright; never one with `__` in it). Refuses while any process's
`/proc/<pid>/exe` or argv[0] is under the live env, naming the PIDs; checked before the rehearsal and again
before the swap. Runs `<ops.rebuild_python> <ops.rebuild_script> build --only <env> --keep` and refuses
unless it exits 0, so the rebuilt `<env>__rebuild` has passed every repository suite. Refuses unless that
env runs `naming.python`. **Refuses if the live env has editable installs the rebuilt one lacks**
(`--allow-missing-editables` overrides): a rebuild installs pins, not the repositories, and a cron line may
run `-m <package>` from an editable install.

The swap is by `conda rename`: live to `<env>__prev` (an older `__prev` is removed first), rebuilt to
`<env>`; if the second rename fails the first is undone. `--rollback`: live to `<env>__rolledback`, `__prev`
back to `<env>`. A rename is a copy, so each takes as long as copying the env.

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
on a temp file. The fake `conda rename` stands in for the real one.
