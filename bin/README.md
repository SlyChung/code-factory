# bin

The owner's commands. Nothing here runs unless the owner types it, and every `fleet-*` command refuses when
`CLAUDECODE` is set, so no agent session can run one. They read the factory's `factory.toml` through
`hooks/factory_config.py`: `$FACTORY_TOML` if set, else `factory.toml` beside the kit. Exit codes: `0` ok,
`2` refused (nothing changed), `1` error. Python 3.11+, standard library only.

| Command | What |
|---|---|
| `factory-up` | Start, stop and inspect the agents' tmux sessions: `up`, `down`, `restart`, `status`, `envs`, `attach`. The roster is `[agents.*]`; a bare `up` leaves out the millwright. `factory_up_settings.py` hands it the settings |
| `fleet-apply <repo>` | Install one registered repository's cron block or units, after mechanical checks. [docs/fleet-ops.md](../docs/fleet-ops.md) |
| `fleet-apply kit vN` / `kit verify` | Install a kit release: check out the tag, install the managed settings and the seal command if they changed (sudo), set `project.kit_release`, and open an update window for the millwright when the release's manifest lists changes. `verify` reads every change back and closes the window. `fleetkit.py`; the manifest is [docs/upgrade-toml.md](../docs/upgrade-toml.md) |
| `fleet-repo-new` | Make repositories with an empty first commit under a trade |
| `fleet-env-promote` | Replace a live conda environment with a rebuilt one, or roll back |
| `fleet-seal` | A template: the installed root-owned copy sets files append-only under the seal root |
| `fleet-agent-new` | Add a trade or specialist: directory, CLAUDE.md, settings, crew, component pages, mailbox, overlay, vault folders, its `factory.toml` table, environment, letters. A dry run unless `--apply`; every step read back. `fleetagent.py` |
| `fleet-agent-retire` | Retire one: the session must be down; the mailbox moves to the frozen folder; its table is commented out, dated; letters to the vault and the orchestrator. Deletes nothing |
| `fleetlib.py` | Shared by the `fleet-*` commands: the guards, the run log, the registry, `render_seal()` |

Tests: `python3 -m unittest discover -s bin/tests`, also run by the repository's one test command. They use a
throwaway factory tree and fake `tmux`, `conda`, `crontab`, `systemctl` and `sudo`; nothing live is touched.
