# hooks

The factory's enforcement: what keeps each agent in its lane, its inbox drained and its usage under the
owner's limit. Every hook reads the factory's `factory.toml` through `factory_config.py` (Python 3.11+,
standard library only), found at `$FACTORY_TOML` or beside the kit. v20.6: an agent's settings name the interpreter for
every hook command (`{{python}}`, `ops.system_python`, the fence registry's), never a bare `python3`, since an agent's
activated environment may be Python 3.10; a session hook that cannot run says so on stderr and exits 1.

| Folder | What it does | Runs as |
| --- | --- | --- |
| `dispatch/` | the managed settings' one fence entry for every factory on the machine: finds the session's factory in the registry by its project directory and runs that factory's pinned fence, then, for a read, its pinned read hook | installed root-owned by `factory apply kit vN`; [docs/upgrade-toml.md](../docs/upgrade-toml.md) |
| `write_fence/` | an agent writes only inside its lane; refuses when it cannot decide | PreToolUse hook: the dispatcher runs a factory's pinned copy (`hook.py --managed --strict --config`); per agent `--agent STEM` |
| `read_fence/` | the vault reads no repository in any trade's crew, and its Bash is an allowed list, run by name, with `factory check vault` its one program; a trade reads no overlay but its own | run by the dispatcher after the fence allows a Read, Grep, Glob, LS or Bash call, when the registry entry says `"read": true` |
| `merge_trigger/` | `hook.sh.in`: on a commit or merge to a crew repository's tracked branch, records the repository and the commit, nothing else, in one file for the repository in `<tools_dir>/merges/` (v19.4: the kit makes the inspector's merge order from it; nothing is typed into a session); `commit-msg.sh.in` (v19.4, K5): refuses a housekeeping commit that stages a test or a file that sets behaviour by its path, one past the run's `housekeeping.minutes`, and, while a run is open, a commit that does not say it is housekeeping; other commits go as before | filled in and installed root-owned by `factory apply` as `<dispatch_dir>/githooks/<slug>/post-commit`, `post-merge` and `commit-msg`, every crew repository's `core.hooksPath`; the write fence refuses any agent's route to `core.hooksPath` (`HOOKS_PATH`) |
| `usage_gate/` | stops new work at the owner's weekly usage threshold; a meter that cannot be read counts as stopped | inside the fence; `statusline_meter.py` writes the meter, the later response's figure (v21.3), and `readings.json`, each agent's own; `writes.py` (v21.4) records in `meter-writes.jsonl` what each brought and why one was refused, 14 days; `check_statusline.py` is the usage check session's status line: the same meter, and what the check itself got (v21.6); `meter_status.py` is the kit's read-only check |
| `drain_inbox/` | an agent with unread mail cannot end its turn; holds the mail while the gate is shut | Stop hook, `drain-inbox.sh --python PYTHON --config FACTORY_TOML STEM` |
| `capcheck/` | word caps on vault pages, specs, session-start files and letters (a change order is not a letter's length); `reqform.py` (v19.3): a new or changed spec requirement in the form | the vault's git pre-commit hook |
| `localtime.py` | v21.4: `at`, the local time beside a record's epoch time, for a person to read; nothing decides by it | imported by whatever writes a record |
| `factory_config.py` | reads `factory.toml` and fills the kit's defaults | imported by all of the above |
| `order_copies.py` | v2.0.0 (part 3, K1): the orders' own copies of their spaces: whose each is, and which spaces only the kit writes | imported by the write fence (`COPIES`) and by `bin/copies.py` |
| `housekeeping_runs.py` | v19.4 (K5): a trade's open housekeeping run, as `bin/housekeep.py` records it, and the paths housekeeping never changes | imported by the write fence (`HOUSEKEEPER`) |

## Settings each one reads

| Hook | `factory.toml` |
| --- | --- |
| fence | `[project]`, `[owner]`, `[layout]`, `[agents.*]` (`dir`, `also_dirs`, `all_correspondence`, `type`), `[fence]`, `[gate]`; the inspector's lane and the vault's refusals in `<vault>/Conformance/` and `<vault>/.git/` |
| read hook | `[layout]`, `[agents.*]` (`type`, `dir`, `also_dirs`), `fence.system_temp`; the write fence's scanner, at its pin |
| gate | `gate.threshold`, `gate.stop_margin`, `gate.hold_seconds`, `gate.meter_file`, `gate.escalate_to` |
| drain | `[layout]`, `[drain]`, `caps.letter`, `vault.rules_page` |
| capcheck | `[layout]`, `vault.index_page`, `[caps]`; the vault layout from `factory_config.VAULT_FOLDERS`; `reqform.py`: `spec.requirement_form` |

## What fails how

| Problem | Fence | Drain | Gate status | Capcheck |
| --- | --- | --- | --- | --- |
| `factory.toml` missing or broken | refuses every call (`FAIL_CLOSED`) | reports it, lets the turn end (exit 1) | `CONFIG`, hold (exit 3) | refuses the commit (exit 2) |
| meter missing or malformed | only new letters may be written | mail surfaces as usual | `MISSING`/`MALFORMED`, hold | — |
| hook crashes or times out | the settings wrapper turns it into a refusal | the stop proceeds | — | refuses the commit |

The fence refuses rather than guess, because a fence that allows on error is no fence. The drain lets the
turn end, because an agent cannot fix the factory's settings and would otherwise be trapped in its turn.

## Tests

`python3 -m unittest discover -s tests` at the kit's root runs all of them but the fence's (`tests/test_hooks.py`
gathers each `hooks/*/tests/`). The fence's own suite is a script: `python3 hooks/write_fence/tests/run_suite.py` runs
it whole, `--group <name>` one group of it, and `python3 run_tests.py` runs both suites, the fence's groups each beside the
others. Every
case builds a throwaway factory under a temporary folder; nothing real is read or written.
