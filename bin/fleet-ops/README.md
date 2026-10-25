# WO-160: fleet ops scripts (Roadmap goal 17)

Four commands that turn the recurring "needs your hands" install letters into one command each, with mechanical checks in place of the diff review. **Built, tested on throwaway trees, installed nowhere.** Spec: `correspondence/vault/handled/2026-10-23-claude_code_dev-goal-fleet-ops-scripts.md` (sha256 `30b5a3e4...5c5215`, Order 1). In v1 nothing runs unless the owner types the command.

| File | What |
|---|---|
| `fleet-apply` | `fleet-apply <repo> [--commit SHA] [--yes]`: install one registered repo's cron block or units |
| `fleet-repo-new` | `fleet-repo-new <trade> <name> [<name> ...]`: make repositories with an empty first commit |
| `fleet-env-promote` | `fleet-env-promote <env> [--rollback] [--allow-missing-editables]`: replace a live conda env with a rebuilt one |
| `fleet-seal` | `sudo /usr/local/sbin/fleet-seal <path>`: set append-only under `data/primary/`. Self-contained; imports nothing from the repo |
| `fleetlib.py` | Shared by the first three: the guards, the run log, the registry loader |
| `registry.json` | Which repos `fleet-apply` accepts, and the canonical installer hash |
| `managed-settings.json` | Draft for `/etc/claude-code/managed-settings.json`: the WO-60 fence hook plus the `fleet-*` refusal |
| `tests/test_fleet_ops.py` | `python3 tests/test_fleet_ops.py` (64 tests; fake `crontab`, `conda`, `systemctl`; nothing live) |

Exit codes: `0` ok, `2` refused (nothing changed), `1` error. All four refuse when `CLAUDECODE` is set. Standard library only; `#!/usr/bin/python3`; LF only; no absolute home path in any file (`~` and `$HOME` are resolved at run time). `rebuild_envs.py` is called with `/usr/bin/python3.12` (it needs `tomllib`).

## Root and test hooks

The ELIOT root is `$HOME/Projects/ELIOT`, or `$FLEET_ROOT` when set; `FLEET_PYTHON312` replaces `/usr/bin/python3.12`. These exist for the tests. `fleet-seal` has **no** environment hook: it derives everything from `SUDO_USER`.

## Registry (`registry.json`)

```
{ "format": 1,
  "crontab_installer": { "version": 1, "canonical_repo": "pipelines/weather_pipeline",
                         "sha256": "<canonical v1 install_crontab.py>", "accepted_variants": [] },
  "trades": ["daemons", "pipelines", "parsers"],
  "repos": { "<path relative to the ELIOT root>": <entry>, ... } }
```
An entry is `{"kind": "crontab", "block": "<marker name in deploy_crontab.txt>"}` or `{"kind": "unit:<dry-run command>", "apply": ..., "units": [...]}`, or `{"steps": [<entry>, <entry>]}` for a repo with both (run in order; `trunk` and `drop_pipeline`). For a unit step the command runs in the repo with `{ROOT}` and `{HOME}` filled in; `--apply` is appended to apply it, unless `"apply": "run-printed-until:<line>"` (the trunk printer only prints: the printed lines before `# Check.` are run with `sh -e`, the rest, which include the removal lines, never). `units` are the names `systemctl --user status` shows afterwards. `accepted_variants` is a list of extra sha256 values to treat as canonical; the global one is empty. A `crontab` entry may carry its own `accepted_variants`, which applies to that repo only: vault's ruling of 2026-10-23 accepts `afa0ec5f…95a1` (the copy whose only difference is a longer "block file not found" message naming the example file) for `trunk`, `pipelines/price_pipeline` and `pipelines/run_watcher` and no other repo. `trades` is what `fleet-repo-new` accepts as a trade folder.

## fleet-apply: the checks, in order

1. The repo is in the registry. 2. Clean tree (untracked files count), HEAD on `main` and not detached, HEAD equals `--commit` (a 7 to 40 digit prefix) when given. **All before anything runs.**
3. `crontab`: `tools/install_crontab.py` has the canonical sha256. The deploy block is named for the registered pipe. The dry run's `installing` lines equal `deploy_crontab.txt`'s block, its `removing` lines equal the installed block exactly, its `preserved` lines equal every other job line of `crontab -l`: a dry run that touches another pipe's block is refused. Every added or changed job line must have an interpreter under `~/miniconda3/envs/` or inside the repo, a script or `-m` module inside the repo, and stdout and stderr sent to files inside the repo (`2>&1` is fine). Pipes, `;` after non-assignments, `&`, `<`, command substitution, `%`, `cd` out of the repo, bare interpreter names and unset variables are refused. Allowed around the command: `cd`, `NAME=value`, `set -a`, `. ./file`, and `flock`/`timeout`/`nice`/`nohup`. Each failing line is printed; the log carries the reason, not the line. Then `--apply`, then it checks the lines outside the block are unchanged, and prints the block from `crontab -l`. A block already installed is reported and not rewritten.
4. `unit:`: runs the dry-run or print step, shows it, prints `NOT VERIFIED: repo-specific installer`, waits for `y` (or `--yes`), applies, prints `systemctl --user status`.

Not checkable by text: a symlink inside the repo that leads out is caught for scripts and redirect targets, not for the interpreter (a venv's python is one). A line can still do harm from inside a repo script; the check is that it stays in the repo, not that the repo is trusted.

## fleet-repo-new

Trade must be in `trades` and exist. A name is a Fleet Naming stem: `[a-z][a-z0-9_]{0,63}`. Refused, with nothing created for any name in the call: a bad name, a duplicate, or a name that already exists at the root or in any trade folder (stricter than the spec, which says its own directory; a stem is one name fleet-wide). Then per name: `mkdir`, `git init -b main`, `git commit --allow-empty -m "<name>: empty first commit"`. It uses your git identity. If git fails, the directory it just made is removed.

## fleet-env-promote

Refuses a name that is not `eliot_<stem>`; refuses while any process's `/proc/<pid>/exe` or argv[0] is under the live env (names the PIDs; checked before the rehearsal and again before the swap). Runs `rebuild_envs.py build --only <env> --keep` and refuses unless it exits 0, so the rebuilt `<env>__rebuild` has passed every repository suite. Refuses unless that env is Python 3.10. **Refuses if the live env has editable installs the rebuilt one lacks** (`--allow-missing-editables` overrides): `rebuild_envs.py` installs pins, not the repositories, and several cron lines run `-m <package>` from an editable install. Swap, by `conda rename`: live to `<env>__prev` (an older `__prev` is removed first), rebuilt to `<env>`; if the second rename fails the first is undone. `--rollback`: live to `<env>__rolledback`, `__prev` back to `<env>`. A rename is a copy, so each takes as long as copying the env.

## fleet-seal

Installed copy: **root-owned, mode 0755, in `/usr/local/sbin/`, outside every agent's write reach**, installed by `install -o root -g root -m 0755`, never a symlink into the repo (a root process must not run code an agent can edit). Accepts exactly one path. Refuses `..`, anything not under the `data/primary/` of the user in `SUDO_USER`, anything that does not exist, `data/primary` itself, anything that is not a regular file or directory, and any symlink at or above the path below `data/primary`. The path is walked with `O_NOFOLLOW` descriptors and the flag set on the descriptor of the inode that was checked.

**Deviation from the spec's wording:** it does not call `/usr/bin/chattr`. chattr refuses a `/proc/self/fd` path, so a chattr call would re-open the path after the check and leave a swap window. It ORs `FS_APPEND_FL` into the flags with the ioctl chattr itself uses (`FS_IOC_GETFLAGS`/`SETFLAGS`), then prints `lsattr -d`. The effect is `chattr +a`. **No code path clears a flag**; a test reads the source for that. The set ioctl was not run (it needs root); the get ioctl was run on a temp file in the tests.

## Run log

One file: `$ROOT/data/primary/fleet-ops/fleet-ops.log` (`ROOT` as above). Tab separated, LF, one line per run:

`<UTC time, ...Z>\t<script>\t<arguments as a JSON list>\t<repo commit or ->\t<ok | refused: reason | error: reason>`

A collector reads it with `split("\t")` and `json.loads(field[2])`. No file contents; a refusal's reason names the rule, not the offending cron line. The log is checked appendable before any work (if not, exit 1 and nothing is done) and appended once at the end. Usage errors are logged as refusals; `--help` is not logged. Seal it with `sudo fleet-seal <that file>` once it exists: appends still work (`O_APPEND`), nothing can be rewritten. `fleet-seal` writes its own line by the same shape, as root, without following symlinks, and hands any file or directory it creates to the sudo user. A `CLAUDECODE` refusal by `fleet-seal` cannot be logged (it has no user to log under outside sudo); the other three log it.

## Managed settings, and how it composes with WO-60

`managed-settings.json` here is **a superset of `../managed-fence/managed-settings.json`**: the same fence hook, byte for byte (a test pins that), then a `Bash`-matcher hook that exits 2 when the command text contains `fleet-apply`, `fleet-repo-new`, `fleet-env-promote` or `fleet-seal`, plus `permissions.deny` for the plain and `sudo` forms. There is one managed file, so install this one **in place of** WO-60's, not both. **The WO-60 file is already installed at `/etc/claude-code/managed-settings.json`; it was byte-identical to the draft on 2026-10-23 (`cmp`).** Order against WO-60's other steps does not matter, because the fence entry is unchanged. Do not merge by hand. If WO-60's draft changes, the pinning test fails and this file is updated to match.

It also refuses any Bash command that merely mentions those names (`git add work/fleet-ops/fleet-apply` is refused; `git add work/fleet-ops` is not). That is the price of a text rule. It cannot see a script that calls one; the scripts' own `CLAUDECODE` refusal is the second control. An unreadable hook payload is refused (fails closed). Agents see it from their next session.

## Install

See the letter `correspondence/owner/2026-10-23-orchestrator-fleet-ops-scripts-install.md`. Undo: remove the three symlinks; `sudo rm /usr/local/sbin/fleet-seal /etc/sudoers.d/fleet-seal`; `sudo cp ../managed-fence/managed-settings.json /etc/claude-code/managed-settings.json`.

## Not verified here

Nothing was run against the live system. Not run: any real `crontab`, `systemctl`, `conda`, `chattr`/ioctl set, `sudo`. The four unit installers were read (dry-run and print steps confirmed in source), not run. The fake `conda rename` stands in for the real one, whose behaviour on a 3.10 env with editable installs is untested.
