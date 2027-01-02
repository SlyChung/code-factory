# bin

The owner's commands. Nothing here runs unless the owner types it, and every command that changes a factory
refuses when `CLAUDECODE` is set, or when a Claude Code process is among its parents (or they cannot be read), so no
agent session can run one, its variable dropped or not. They read the factory's `factory.toml`
through `hooks/factory_config.py`: `$FACTORY_TOML` if set, else `factory.toml` beside the kit. `factory`
sets `$FACTORY_TOML` first when it is unset: the folder it is run in, or the nearest parent, holding a
`factory.toml` or a subfolder whose `factory.toml` names that folder as its root. Exit codes: `0` ok, `2`
refused (nothing changed), `1` error. Python 3.11+, standard library only.

## `factory`

The one command on the owner's PATH: `install.sh` links it there. Each subcommand is one of the scripts
below; their old names keep working as aliases until a factory is converted.

| `factory ...` | Old name | What |
|---|---|---|
| `runs` | — | On a terminal, the console: the run requests waiting, live, driven with the arrow keys (the keys are below). `fleetconsole.py` |
| `runs --list` | — | The run requests waiting, numbered for reading: id, task, sender, ROOT when it runs as root, purpose; an invalid one says why. Off a terminal, `runs` prints the same without the numbers |
| `run <id>` | — | `<id>` is any part of an id that names one request (`builders`, `p1-t2-builders`); several are refused with the matches listed, and a number is never an id. Shows the request verbatim (every character that is not plain printable ASCII written out by code point) with its fingerprint, asks, checks the fingerprint again, runs it as its `user` (sudo for root or another user) in its `cwd` with `bash -e`, logs the output beside the run log, writes `output:` if named, mails the exit code and the log's path to the sender and `notify:`, and moves the request to `runs/handled/` with its verdict. `fleetruns.py` |
| `deny <id> "<reason>"` | — | Mails `denied: <reason>` to the sender and moves the request to `runs/handled/` |
| `check vault [path ...] [--json]` | — | Checks the vault, or those notes, against `method/spec-system.md`: layout, spec pages, board notes, decisions and questions, links, caps. One line a failure (`path:line: rule: what was found`); exit 0 passes, 1 fails, 2 refused (the settings, a path outside the vault). Read-only, and no run log; the vault may run it. `fleetcheck.py` |
| `init [--yes] [--dry-run]` | `factory-init [--apply]` | Seven questions, each with its default in brackets (Enter takes it): project name, owner name, owner mailbox, vault folder, factory folder, mail folder, timezone. Writes `<factory folder>/factory.toml`, then the vault's skeleton (`Home.md`, `Rules.md`, `Components.md`, `Glossary.md`, the folders of `method/spec-system.md`, and `Conformance/` as the inspector's own repository, ignored by the vault's) and every agent's files; prints the whole plan and asks `Create? [Y/n]`. `--yes` takes every default without asking. A folder that already has a factory is set up from its file, asking nothing. Never overwrites; no run log. `fleetagent.py` |
| `put-together <plan.toml> [--yes] [--dry-run]`, `put-together --example` | — | v2.0.0: a whole factory from one plan file, whose every fault is said at once, before anything is written (a space in two rooms, a port, session, environment or folder in use, a path in another factory or a closed one). Then `factory.toml`, the folders the install writes into, each space's repository (the one there, a clone, or a new one), the release with its root parts, the tracker's key, what pushes a space with a `remote` and its key, one line of your crontab that looks at the watcher each minute, and the millwright, started. Run again, it goes on where it stopped. `together.py` |
| `step`, `step next`, `step <name>` | — | v2.0.0: the list the millwright goes on with, a step at a time: folders, agents, fences, environments, spaces, the monitor, the MCP server, the tracker, what leads out, the release. The kit does each, by the timer, and reads it back; a step that does not pass stops the list with one line, and after the second time you have a letter. The millwright's; `step` alone only reads. No other agent is started: `factory up` is yours |
| `check reach` | — | v2.0.0: what in a room's folders, environments, test commands, programs, links and cron lines leads to a path `[reach] closed` names or to another factory of the machine, and what cannot be proved. Read-only. `reachcheck.py` |
| `new room [name] [--dir D]` | `fleet-agent-new` | Add a room, of one repository or several: directory, CLAUDE.md (with the repository's description when the folder is one), settings, the four subagents, component pages, mailbox, overlay, its `factory.toml` table, environment, letters. The directory defaults to the current one and the name to its last part; when either was taken by default, both are shown for a yes (`--yes` skips it). A dry run unless `--apply`; every step read back |
| `retire <name>` | `fleet-agent-retire` | The session must be down; the mailbox moves to the frozen folder; its table is commented out, dated; letters to the vault and the orchestrator. Deletes nothing |
| `up`, `down`, `restart`, `status`, `envs`, `attach` | `factory-up <same>` | The agents' tmux sessions, each `<launcher.session_prefix><stem>` (`toyworks-vault`). The roster is the agents in `factory.toml`; a bare `up` starts the millwright too (v14: a standing session). An agent is up while claude itself runs in its session (`agentup.py`, v21.8); its launch goes through `<tools_dir>/launch/<stem>.sh`. `factory_up_settings.py` hands it the settings |
| `apply <repo>` | `fleet-apply <repo>` | Install one registered repository's cron block or units, after mechanical checks. [docs/fleet-ops.md](../docs/fleet-ops.md) |
| `trial <agent>[.<subagent>] <model> <days>`, `trial end ... keep\|revert` | — | v15: switch one agent's model (its `.claude/settings.json`) or one room subagent's (its definition) for a fixed time, showing what changes and asking first, and restart the agent, asking first. Recorded in `<tools_dir>/fleet/trials.json`; `factory.toml` is never edited; one trial per agent. `verify` expects the trial's model and says a trial is on; `status` and Health show it with its days left. The next `up`, `restart` or `status` after its end reverts it (up and restart restart the agent on its own model; status says a restart finishes it). `end ... keep` names the line for `factory.toml` and edits nothing; `end ... revert` puts the agent's own model back. `fleetmodels.py` |
| `apply settings [--yes]` | `fleet-apply settings` | v14: every agent's `.claude/settings.json` as `factory.toml` gives it today, from its type's template, and (v15) a room's subagent definitions with the model `subagent_models` or a trial names. Each diff is shown and asked first; `--yes` answers for an agent whose file is what the kit last wrote (the record in `<tools_dir>/fleet/settings/<stem>.json`, written by `init`, `new` and this command), never for one with no record (a factory made before v14). A file edited since the kit wrote it, and not explained by `factory.toml`, is reported with the edit and never overwritten. `verify` reports the same, as a diff, and changes nothing. `fleetsettings.py` |
| `apply kit vN`, `verify` | `fleet-apply kit vN`, `fleet-apply kit verify` | Install a kit release (`vN` or `vN.M`, ordered by part: v14 < v14.2 < v14.10; v14.2), and every tagged release between this factory's and it, in order (v14: their manifests merged into one window, one letter to the vault per release; `--downgrade` to go back, applying only vN; [docs/upgrade-toml.md](../docs/upgrade-toml.md)): check out the tag, pin its hooks into the factory's `<tools_dir>/hooks`, install by sudo whatever changed of the dispatcher, the registry of factories (this factory's entry only), the managed settings (one entry for every factory on the machine), the seal command and the merge trigger (post-commit and post-merge in `<dispatch_dir>/githooks/<slug>/`, made `core.hooksPath` of every crew repository, never the vault's, and read back; a repository with git hooks of its own is refused), set `project.kit_release` (for a new release, a letter to the vault carrying the upgrade's `factory:` line, from the release's CHANGELOG, for its decision note), and open an update window for the millwright when the release's manifest lists changes. `verify` reads every change and every crew repository's hook path back and closes the window. A repository added after `apply` gets the trigger at the next `apply`. `fleetkit.py`; [docs/upgrade-toml.md](../docs/upgrade-toml.md) |
| `usage check` | — | v21.6: one usage check now, by the small session `factory up` starts (`<launcher.session_prefix>usage-check`): prints the week's figure, when it was read, and the tokens the check used. Refused (`2`) while the factory is halted; `1` when no reading came within `gate.check_wait_seconds`. The watcher runs the same check by itself before a hold lifts on the clock. `usagecheck.py` |
| `repo-new` | `fleet-repo-new` | Make new spaces in a room: a repository with an empty first commit, and its `[spaces.<name>]` |
| `copy <wo>`, `copy test <wo> [arguments]`, `copy submodules <wo>` | `copies.py` | Where an order's own copy is; its space's tests there, and whether the run counts; its submodules as its branch has them. An agent's to run |
| `push`, `push setup`, `push key` | `pushing.py`, `fleet-push` | What goes to each space's remote; the root-owned helper that pushes and its sudoers line, by sudo; its key, asked for and never shown |
| `versions` | `versions.py` | Every library's one version and each room's environment; `versions back` puts the set before in use again |

The managed settings refuse `factory apply`, `verify` and `repo-new` to every agent, as they refuse the old names;
the write fence refuses `versions` and `push`.

### The run console's keys

`factory runs` on a terminal polls the queue every 2 s; the selection follows its request, and a new one is marked
`new` and rings the bell once. Run and Deny go the way `factory run` and `factory deny` go (`fleetruns.execute`,
`fleetruns.deny`).

| Key | On the list | In a request |
|---|---|---|
| Up/Down or `j`/`k` | move | scroll; PgUp/PgDn a page |
| `1`–`9` | jump to that row | — |
| Enter | open the request, shown as `factory run` shows it | press the button in focus: Back, Run or Deny. The focus starts on Back; root, another user or sudo asks once more |
| Left/Right | — | move between the buttons |
| `d` | deny the selected request: a reason on one line, Enter files it, Esc cancels | — |
| `h` | show or hide the last ten verdicts | — |
| `q` or Esc | quit | back to the list |

Run leaves the full screen and runs in the ordinary terminal, so sudo can ask for a password and Ctrl-C interrupts;
it prints `exit N; log …` and waits for Enter.

**Batches (v14).** Every request names its `batch:`: `<goal>-open` (what its tasks need before they start,
filed when it opens), `<goal>-close` (the installs, once its tasks are done) or `fix`. The list shows each goal's batch as a
row of its own, `BATCH <name>  N requests`, its requests straight after it; a `fix` request stands alone. Enter on a
batch row shows every request in it, one after another, verbatim with its fingerprint; `Run all N` runs them in
order, out of the full screen, and stops at the first that exits non-zero or is refused. A request that runs as
root, as another user or calls sudo still asks on its own, at the terminal, and a no stops the batch there. A batch
holding an invalid request, or one being run, offers only Back; a batch is denied request by request. Before
anything runs, the console refuses a block whose last line reports `$?`, flags a line ending `|| true`, and runs a
`kind: reinstall` request's `check:` first: non-zero, and nothing in the request runs.

A request is claimed into the queue's `running/` while it runs or is denied, so it runs once however many consoles
or terminals reach for it. One a crash leaves there is listed as `running since …`; move it back into the queue to run
it again.

## The rest

| File | What |
|---|---|
| `factorycli.py` | `factory`'s dispatch and the search for `factory.toml` |
| `fleet-seal` | A template: the installed root-owned copy sets files append-only under the seal root |
| `fleetlib.py` | Shared by the `fleet-*` commands: the guards, the run log, the registry, `render_seal()` |
| `vaultnotes.py` | The one parser of the vault's formats, shared by `factory check vault` and the monitor's board source |

Tests: `python3 -m unittest discover -s bin/tests`, also run by the repository's one test command. They use a
throwaway factory tree and fake `tmux`, `conda`, `crontab`, `systemctl` and `sudo`; nothing live is touched.
